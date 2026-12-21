<#
set_browser_doh.ps1 - Chrome + Brave secure DNS through Control D, by per-user policy (2026-11-28).

What was done on the PC (supernova) that night: HKCU policies DnsOverHttpsMode=automatic and
DnsOverHttpsTemplates=https://dns.controld.com/<resolver id> for Chrome and Brave. No admin rights needed.
"automatic" = encrypted DNS to Control D, falls back to the OS resolver (the PC's own ctrld, also Control D).
The browsers then show "Managed by your organization" and the secure DNS switch is greyed out.
Takes effect when each browser restarts. The resolver id is NOT stored here (pass it as -ResolverId).

  .\set_browser_doh.ps1 -ResolverId <id>     set
  .\set_browser_doh.ps1 -Undo                remove both values (then restart the browsers)
#>
param([string]$ResolverId, [switch]$Undo)
$keys = 'HKCU:\Software\Policies\Google\Chrome', 'HKCU:\Software\Policies\BraveSoftware\Brave'
foreach ($k in $keys) {
    if ($Undo) {
        Remove-ItemProperty -Path $k -Name DnsOverHttpsMode, DnsOverHttpsTemplates -ErrorAction SilentlyContinue
        "removed: $k"
        continue
    }
    if (-not $ResolverId) { throw 'give -ResolverId (from the Control D endpoint) or -Undo' }
    New-Item -Path $k -Force | Out-Null
    Set-ItemProperty -Path $k -Name DnsOverHttpsMode -Value 'automatic' -Type String
    Set-ItemProperty -Path $k -Name DnsOverHttpsTemplates -Value "https://dns.controld.com/$ResolverId" -Type String
    "set: $k"
}
