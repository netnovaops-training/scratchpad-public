<#
.SYNOPSIS
  Email Jason 30 minutes before a Windows Update restart (through the NUC's alert mailer).

.DESCRIPTION
  2026-12-07, Jason: "send me email 30 minutes ahead". Part of ticket P1-SEC-patch-cve-watch-every-machine-container
  part 6/9. The SYSTEM task "PC Windows Update (Tue 21h)" (pc_update_restart.ps1) installs updates at 21:00 and, only
  when a restart is needed, schedules it 35 minutes later and writes C:\ProgramData\pc-update\restart-pending.txt
  (the restart time). This runs as Jason at 21:05 (task "PC restart notice (Tue 21h05)"): SYSTEM has no NUC ssh key.
  It writes ~/pc-restart.alert on the NUC and runs nuc_alert_mail.py, which mails every ~/*.alert at once
  (subject "linux: pc-restart needs a look") and moves the note to the trash.
  Sends once per restart time (marker in %LOCALAPPDATA%\pc-update\notified.txt). No pending restart: silent.
  Mail fails: logged here; the restart still happens on time. Log: %LOCALAPPDATA%\pc-update\notice.log.

.EXAMPLE
  pc_restart_notice.ps1            # what the task runs
  pc_restart_notice.ps1 -Test      # sends one mail marked TEST, whatever the flag says
#>
param([switch]$Test)
$ErrorActionPreference = "Stop"
$flag = "C:\ProgramData\pc-update\restart-pending.txt"
$me = Join-Path $env:LOCALAPPDATA "pc-update"
New-Item -ItemType Directory -Force -Path $me | Out-Null
$log = Join-Path $me "notice.log"
$sent = Join-Path $me "notified.txt"
function Write-Step([string]$m) { $l = "{0}  {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $m; Add-Content $log $l; Write-Output $l }

if ($Test) {
  $when = "TEST (no restart scheduled)"
} else {
  if (-not (Test-Path $flag)) { exit 0 }
  $when = (Get-Content $flag -TotalCount 1).Trim()
  $at = [datetime]::ParseExact($when, "yyyy-MM-dd HH:mm", $null)
  if ($at -lt (Get-Date)) { exit 0 }                                    # old flag: that restart already happened
  if ((Test-Path $sent) -and ((Get-Content $sent -TotalCount 1).Trim() -eq $when)) { exit 0 }   # already mailed
}
$body = @"
The PC (SUPERNOVA) restarts at $when for Windows updates.
Save your work before then. To cancel: open a terminal on the PC and run  shutdown /a
Log on the PC: C:\ProgramData\pc-update\pc-update.log
"@
$body | & ssh -o BatchMode=yes -o ConnectTimeout=15 server@100.64.0.10 "cat > ~/pc-restart.alert && cd ~/learning-src && python3 nuc_alert_mail.py"
if ($LASTEXITCODE -eq 0) {
  if (-not $Test) { Set-Content $sent $when }
  Write-Step "mailed: restart at $when"
} else {
  Write-Step "MAIL FAILED (ssh exit $LASTEXITCODE): restart at $when still happens"
  exit 1
}
