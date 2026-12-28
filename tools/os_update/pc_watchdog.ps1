<#
.SYNOPSIS
  Self-rescue for SuperNova: restart the PC when it is choking, so a freeze fixes itself while Jason is away.

.DESCRIPTION
  Jason 2026-12-22 (away from home, PC frozen, could not restart it): "yes" to a watchdog. Runs as SYSTEM every 5
  minutes from C:\ProgramData\pc-update (admin-only). Triggers, any one of:
    - more than 150 powershell.exe processes (246 were stuck on 12-22 and froze the PC)
    - less than 2 GB of free memory
    - sshd on port 850 does not send its SSH- greeting for 3 checks in a row (15 minutes)
  On a trigger: writes C:\ProgramData\pc-update\watchdog-reboot.txt (reason, counts, the biggest processes) and runs
  shutdown /r /t 600 with an on-screen message (cancel: shutdown /a). The email comes after the restart, from the
  user task "PC watchdog notice" (pc_watchdog_notice.ps1, Jason's NUC ssh key; SYSTEM has none).
  Guards: never in the first 30 minutes after boot (no restart loop), at most 3 watchdog restarts a day, and none
  while a restart is already pending. No WMI/CIM anywhere: WMI hung during the 12-22 freeze.
  Log: C:\ProgramData\pc-update\watchdog.log (one line per check that finds a problem, plus each trigger).
#>
$ErrorActionPreference = "Continue"
$dir = "C:\ProgramData\pc-update"
$log = Join-Path $dir "watchdog.log"
$stateFile = Join-Path $dir "watchdog-state.json"
$flag = Join-Path $dir "watchdog-reboot.txt"
function Write-Line([string]$m) { Add-Content $log ("{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m) }

$state = @{ sshFails = 0; vramHigh = 0; restarts = @() }
try { $j = Get-Content $stateFile -Raw | ConvertFrom-Json; $state.sshFails = [int]$j.sshFails; $state.vramHigh = [int]$j.vramHigh; $state.restarts = @($j.restarts) } catch {}

# uptime without WMI: the high-resolution timer counts from boot. ([Environment]::TickCount64 is .NET Core only, and
# this runs in Windows PowerShell 5.1; plain TickCount wraps after 24.9 days.)
$upMin = [Diagnostics.Stopwatch]::GetTimestamp() / [Diagnostics.Stopwatch]::Frequency / 60
$ps = @(Get-Process -Name powershell -ErrorAction SilentlyContinue).Count
Add-Type -AssemblyName Microsoft.VisualBasic
$freeGB = (New-Object Microsoft.VisualBasic.Devices.ComputerInfo).AvailablePhysicalMemory / 1GB

$sshOk = $false
try {
  $c = New-Object System.Net.Sockets.TcpClient
  if ($c.ConnectAsync("127.0.0.1", 850).Wait(5000)) {
    $s = $c.GetStream(); $buf = New-Object byte[] 8; $s.ReadTimeout = 10000
    $n = $s.Read($buf, 0, 8)
    $sshOk = ($n -ge 4 -and [Text.Encoding]::ASCII.GetString($buf, 0, 4) -eq "SSH-")
  }
  $c.Close()
} catch { $sshOk = $false }
$state.sshFails = if ($sshOk) { 0 } else { $state.sshFails + 1 }

# 2026-12-23 (Jason: "keep a lock on vram and memory"): GPU memory over 11 GB of 12 for 3 checks (15 min) ->
# a WARNING mail only (watchdog-warn.txt, mailed by pc_watchdog_notice.ps1), never a restart. Ollama keeps 1 model.
$vramMiB = 0
try { $vramMiB = [int]((& "C:\Windows\System32\nvidia-smi.exe" --query-gpu=memory.used --format=csv,noheader,nounits) | Select-Object -First 1).Trim() } catch {}
$state.vramHigh = if ($vramMiB -gt 11264) { [int]$state.vramHigh + 1 } else { 0 }
if ($state.vramHigh -eq 3) {
  $apps = (& "C:\Windows\System32\nvidia-smi.exe" --query-compute-apps=process_name,used_memory --format=csv,noheader 2>$null) -join "`n  "
  Set-Content -Path (Join-Path $dir "watchdog-warn.txt") -Encoding utf8 -Value ("GPU memory warning at {0}: {1} MiB of 12282 used for 15 minutes (limit 11264). No restart.`nGPU users:`n  {2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm"), $vramMiB, $apps)
  icacls (Join-Path $dir "watchdog-warn.txt") /grant "Users:R" | Out-Null
  Write-Line "WARN: GPU memory $vramMiB MiB for 15 min"
}

$why = @()
if ($ps -gt 150) { $why += "$ps powershell.exe processes (limit 150)" }
if ($freeGB -lt 2) { $why += ("{0:N1} GB free memory (limit 2)" -f $freeGB) }
if ($state.sshFails -ge 3) { $why += "sshd silent for $($state.sshFails) checks (15 min)" }
if (-not $sshOk -or $ps -gt 100 -or $freeGB -lt 4) { Write-Line ("check: ps {0}, free {1:N1} GB, ssh {2} (fails {3})" -f $ps, $freeGB, $sshOk, $state.sshFails) }

$today = (Get-Date).ToString("yyyy-MM-dd")
$state.restarts = @($state.restarts | Where-Object { $_ -like "$today*" })
if ($why) {
  if ($upMin -lt 30) { Write-Line "trigger ($($why -join '; ')) ignored: up only $([int]$upMin) min" }
  elseif ($state.restarts.Count -ge 3) { Write-Line "trigger ($($why -join '; ')) ignored: already 3 watchdog restarts today" }
  elseif ((Test-Path $flag) -and ((Get-Item $flag).LastWriteTime -gt (Get-Date).AddMinutes(-15))) { Write-Line "trigger ignored: a watchdog restart is already pending" }
  else {
    $top = Get-Process | Group-Object ProcessName | ForEach-Object { [pscustomobject]@{ n = $_.Name; c = $_.Count; mb = [int](($_.Group | Measure-Object WorkingSet64 -Sum).Sum / 1MB) } } |
           Sort-Object mb -Descending | Select-Object -First 8 | ForEach-Object { "  $($_.n) x$($_.c): $($_.mb) MB" }
    $body = @("SuperNova watchdog restart at $(Get-Date -Format 'yyyy-MM-dd HH:mm') (restart 10 minutes later).", "Why: $($why -join '; ')",
              ("powershell.exe {0}; free memory {1:N1} GB; sshd answering: {2}" -f $ps, $freeGB, $sshOk), "Biggest processes:") + $top
    Set-Content -Path $flag -Value ($body -join "`n") -Encoding utf8
    icacls $flag /grant "Users:R" | Out-Null
    $state.restarts += (Get-Date).ToString("yyyy-MM-dd HH:mm")
    Write-Line "TRIGGER: $($why -join '; ') -> restart in 10 min"
    & shutdown.exe /r /t 600 /d p:4:1 /c "The PC is struggling ($($why -join '; ')). It restarts in 10 minutes to fix itself. Save your work. To cancel: shutdown /a"
  }
}
$state | ConvertTo-Json | Set-Content $stateFile -Encoding utf8
