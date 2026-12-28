# STAG watchdog (12-22, Jason: "clear the memory in between to keep it from crashing").
# Why: STAG runs the whole library in one process; on 12-22 it hung 2 h on one normal WebP while
# burning CPU. Every 10 min: if the STAG cmd window (-CmdPid) is alive and its log has not grown for
# 30 min, kill that process tree and start stag-run-library.cmd again (fresh memory; tagged photos
# are skipped). Max 6 restarts a day. Exits when STAG finishes on its own.
# No WMI on purpose: Get-CimInstance hung on this PC on 12-22, so the tree is tracked by the cmd pid.
# The log length is read through an open stream (NTFS directory metadata lags for an open file).
param([Parameter(Mandatory)][int]$CmdPid)
$log = "M:\tools\stag-library.log"; $wlog = "M:\tools\stag-watchdog.log"
function Get-LogLength { try { $f = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite'); $n = $f.Length; $f.Close(); $n } catch { -1 } }
"$(Get-Date -Format s) watching STAG cmd $CmdPid" | Add-Content $wlog
$last = Get-LogLength; $since = Get-Date; $restarts = @{}
while (Get-Process -Id $CmdPid -ErrorAction SilentlyContinue) {
  Start-Sleep 600
  $n = Get-LogLength
  if ($n -ne $last) { $last = $n; $since = Get-Date; continue }
  if (((Get-Date) - $since).TotalMinutes -lt 30) { continue }
  $day = (Get-Date).ToString('yyyy-MM-dd')
  if ($restarts[$day] -ge 6) { continue }
  $restarts[$day] = 1 + [int]$restarts[$day]
  "$(Get-Date -Format s) log idle 30 min, restarting STAG (cmd $CmdPid)" | Add-Content $wlog
  taskkill /T /F /PID $CmdPid | Out-Null
  Start-Sleep 5
  $CmdPid = (Start-Process cmd -ArgumentList '/c', 'M:\tools\stag-run-library.cmd' -WindowStyle Hidden -PassThru).Id
  $since = Get-Date
}
"$(Get-Date -Format s) STAG cmd $CmdPid ended, watchdog stops" | Add-Content $wlog
