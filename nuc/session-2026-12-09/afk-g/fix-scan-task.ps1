<#
  fix-scan-task.ps1 (2026-12-09 afk g) -- repair the PC task "Homelab security scan (Tue Thu Sat)".
  Found: its action was registered with broken quoting: Arguments = `-lc \` and the script path landed in
  "Start in" (`D:/scratchpad/tools/scan/scan_cycle.sh\`), so every run since 12-07 failed at once with
  0x8007010B (directory name invalid). The PC half of the scan never ran (no ~/scans on the PC); the NUC half works.
  This only replaces the action (same schedule, same account): bash -lc "D:/scratchpad/tools/scan/scan_cycle.sh",
  Start in D:\scratchpad\tools\scan. Run in an ADMIN PowerShell if it says access denied.
  Undo: the old action is printed first; nothing else changes.
#>
$ErrorActionPreference = 'Stop'
$name = 'Homelab security scan (Tue Thu Sat)'
$t = Get-ScheduledTask -TaskName $name
"before: exe=$($t.Actions[0].Execute) args=$($t.Actions[0].Arguments) dir=$($t.Actions[0].WorkingDirectory)"
$a = New-ScheduledTaskAction -Execute 'C:\Program Files\Git\bin\bash.exe' `
     -Argument '-lc "D:/scratchpad/tools/scan/scan_cycle.sh"' -WorkingDirectory 'D:\scratchpad\tools\scan'
Set-ScheduledTask -TaskName $name -Action $a | Out-Null
$t = Get-ScheduledTask -TaskName $name
"after:  exe=$($t.Actions[0].Execute) args=$($t.Actions[0].Arguments) dir=$($t.Actions[0].WorkingDirectory)"
"next run: $((Get-ScheduledTaskInfo -TaskName $name).NextRunTime)"
