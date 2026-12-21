<#
2026-12-13 (Jason, ticket P1-SEC-ssh-port-850-tailscale-only-nuc): PC (supernova) SSH port switch with undo.
Installed as C:\ProgramData\ssh\ssh-port.ps1. Run in an admin PowerShell:
  ssh-port.ps1 both   -> 22 + 850 (switch-over)
  ssh-port.ps1 new    -> 850 only (normal state)
  ssh-port.ps1 undo   -> 22 only (back to how it was)
  ssh-port.ps1 show   -> live SSH ports + firewall rules
Ports are the "Port" lines in sshd_config (marked "# ssh-port"); every change keeps sshd_config.bak and runs
sshd -t first; a bad config puts the .bak back. Firewall: "SSH 850 (Tailscale + home)" allows 850 from
100.64.0.0/10 and 192.168.1.0/24 only (Jason 12-13); the two old port-22 rules (Tailscale only) are switched
off by "new" and back on by "undo". No router ports.
#>
param([ValidateSet('both','new','undo','show')][string]$Mode = 'show')
$ErrorActionPreference = 'Stop'
$cfg = 'C:\ProgramData\ssh\sshd_config'; $sshd = 'C:\Windows\System32\OpenSSH\sshd.exe'
$old22 = 'OpenSSH SSH Server (sshd)', 'SSH over Tailscale'; $r850 = 'SSH 850 (Tailscale + home)'
function Set-Ports([int[]]$ports) {
  Copy-Item $cfg "$cfg.bak" -Force
  $lines = Get-Content $cfg | Where-Object { $_ -notmatch '# ssh-port$' }
  $i = [array]::IndexOf($lines, '#Port 22'); if ($i -lt 0) { throw "'#Port 22' line not found in $cfg" }
  $new = $lines[0..$i] + ($ports | ForEach-Object { "Port $_ # ssh-port" }) + $lines[($i+1)..($lines.Count-1)]
  Set-Content -Path $cfg -Value $new -Encoding ascii
  & $sshd -t; if ($LASTEXITCODE -ne 0) { Copy-Item "$cfg.bak" $cfg -Force; throw 'sshd -t failed, old config put back' }
  Restart-Service sshd
}
function Set-Fw850 {
  if (-not (Get-NetFirewallRule -DisplayName $r850 -ErrorAction SilentlyContinue)) {
    New-NetFirewallRule -DisplayName $r850 -Direction Inbound -Protocol TCP -LocalPort 850 -Action Allow -Profile Any `
      -RemoteAddress 100.64.0.0/10, 192.168.1.0/24 -Program "$sshd" | Out-Null }
  Enable-NetFirewallRule -DisplayName $r850
}
switch ($Mode) {
  'both' { Set-Fw850; Set-Ports 22, 850; 'SSH on 22 and 850' }
  'new'  { Set-Fw850; Set-Ports 850; $old22 | % { Disable-NetFirewallRule -DisplayName $_ }; 'SSH on 850 only. Undo: ssh-port.ps1 undo' }
  'undo' { Set-Ports 22; $old22 | % { Enable-NetFirewallRule -DisplayName $_ }; 'SSH back on 22 only. Redo: ssh-port.ps1 new' }
}
Get-NetTCPConnection -State Listen -LocalPort 22, 850 -ErrorAction SilentlyContinue | % { "listen $($_.LocalAddress):$($_.LocalPort)" } | Sort-Object -Unique
Get-NetFirewallRule -DisplayName ($old22 + $r850) -ErrorAction SilentlyContinue | % { "fw $($_.DisplayName) enabled=$($_.Enabled)" }
