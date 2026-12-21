<#
task_health.ps1 - which of Jason's PC scheduled tasks failed on their last run (AFK h, 2026-12-09).

WHY. On 12-09 four PC tasks were found failing by hand, each silently for days or weeks:
"PC hardware SMART" (no permissions on its script, every minute 11-24..12-09), "Homelab security scan"
(script moved, 0x8007010B), "Config export pull" (gate false positive 12-04..12-09) and "DocsToPaperless"
(load_all.sh missing on the NUC, exit 127 11-16..12-09). Task Scheduler records each failure; nothing read it.

WHAT. Lists enabled tasks outside \Microsoft\ whose last result is a failure, with the code in words.
Skips vendor tasks (CCleaner, OneDrive, NVIDIA, AMD, PowerToys, SoftLanding) and the codes that are not
failures: 0 ok, 0x41301 still running, 0x41303 not run yet, 0x41325 queued.

    powershell -NoProfile -ExecutionPolicy Bypass -File D:\scratchpad\tools\task_health.ps1
    ... -Out C:\Logs\task-health.txt     also write the list to a file (empty file = all good)
Exit code: number of failing tasks (0 = all good). Reads only; changes nothing.
OUTCOME 2026-12-09: first run listed Config export pull, DocsToPaperless, PC maintenance (1 problem, already
emailed), Python version check, and the scan task (fixed today, next run 12-10 00:30).
#>
param([string]$Out = '')

$notFailure = @(0, 0x41301, 0x41303, 0x41325)
$vendor = '^(\\Piriform\\|\\SoftLanding\\|\\PowerToys\\|\\Mozilla\\|\\GoogleSystem\\)'
$vendorName = '^(OneDrive|NVIDIA|AMD|PowerENGAGE|PowerEngage|StartCN|StartDVR|CreateExplorerShell|MicrosoftEdge|GoogleUpdate)'
# String keys: PowerShell reads 0x80070002 as a negative Int32, so numeric keys never matched.
$words = @{
    '0x1' = 'the script returned 1 (its own log says why)'
    '0x7F' = 'command not found (exit 127): a script it calls is missing'
    '0x80070002' = 'file not found: the program or script path is gone'
    '0x80070003' = 'folder not found'
    '0x8007010B' = 'start-in folder not found: the script moved'
    '0x80070005' = 'access denied'
    '0x800710E0' = 'refused to start (operator or administrator refused the request)'
    '0x41306' = 'stopped by Task Scheduler (ran too long?)'
}

$bad = foreach ($t in Get-ScheduledTask) {
    if ($t.TaskPath -like '\Microsoft\*' -or $t.State -eq 'Disabled') { continue }
    if ($t.TaskPath -match $vendor -or $t.TaskName -match $vendorName) { continue }
    $i = $t | Get-ScheduledTaskInfo
    $code = [int64][uint32]$i.LastTaskResult
    if ($notFailure -contains $code) { continue }
    $hex = '0x{0:X}' -f $code
    $what = $words[$hex]
    if (-not $what) { $what = 'failed' }
    [pscustomobject]@{
        Task   = ($t.TaskPath.TrimStart('\') + $t.TaskName)
        Last   = $i.LastRunTime.ToString('yyyy-MM-dd HH:mm')
        Code   = $hex
        Means  = $what
    }
}

if ($bad) {
    $text = $bad | Sort-Object Last -Descending | Format-Table -AutoSize | Out-String -Width 220
} else {
    $text = ''
}
if ($Out) { Set-Content -Path $Out -Value $text.Trim() -Encoding UTF8 }
if ($bad) { $text.TrimEnd(); "$(@($bad).Count) task(s) failed on their last run." } else { 'All homelab tasks OK on their last run.' }
exit @($bad).Count
