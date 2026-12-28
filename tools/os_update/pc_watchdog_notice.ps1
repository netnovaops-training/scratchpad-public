<#
.SYNOPSIS
  After a watchdog restart, email Jason why it happened (pc_watchdog.ps1 writes the reason; SYSTEM cannot email).

.DESCRIPTION
  2026-12-22. Runs as Jason at sign-in and every 30 minutes (task "PC watchdog notice"). When
  C:\ProgramData\pc-update\watchdog-reboot.txt is newer than the last one mailed, it sends it through the NUC
  (~/learning-src/pc_mail.py, subject "SuperNova restarted itself (watchdog)") and remembers it in
  %LOCALAPPDATA%\pc-update\watchdog-mailed.txt. Nothing new: silent. Mail fails: tries again next run.
#>
$me = Join-Path $env:LOCALAPPDATA "pc-update"; New-Item -ItemType Directory -Force $me | Out-Null
# 2026-12-23: also mails watchdog-warn.txt (GPU memory over 11 GB for 15 min), subject "SuperNova GPU memory warning"
foreach ($pair in @(@("watchdog-reboot.txt", "SuperNova restarted itself (watchdog)", "watchdog-mailed.txt"),
                    @("watchdog-warn.txt", "SuperNova GPU memory warning", "watchdog-warn-mailed.txt"))) {
  $flag = Join-Path "C:\ProgramData\pc-update" $pair[0]
  if (-not (Test-Path $flag)) { continue }
  $mark = Join-Path $me $pair[2]
  $stamp = (Get-Item $flag).LastWriteTime.ToString("yyyy-MM-dd HH:mm:ss")
  if ((Test-Path $mark) -and ((Get-Content $mark -TotalCount 1).Trim() -eq $stamp)) { continue }
  $body = (Get-Content $flag -Raw) + "`nLog on the PC: C:\ProgramData\pc-update\watchdog.log"
  $body | & ssh -o BatchMode=yes -o ConnectTimeout=15 server@100.64.0.10 "cd ~/learning-src && python3 pc_mail.py '$($pair[1])'"
  if ($LASTEXITCODE -eq 0) { Set-Content $mark $stamp }
}
