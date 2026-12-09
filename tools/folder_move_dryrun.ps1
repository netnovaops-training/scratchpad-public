# folder_move_dryrun.ps1 - read-only dry run for P1-DOC-unified-folder-structure-code-documents-data (step 3/4).
# Autopilot 2026-12-08. For every top folder on D:\ it records size, file count, newest change, whether it is a git
# repo, and how many Windows scheduled-task actions name its path (Program/Arguments/WorkingDirectory). A folder with
# 0 task references is a candidate first move to D:\Code\<project>; one with references is not moved by autopilot
# (Jason 2026-12-07: D:\scratchpad stays for good; changing scheduled tasks is his).
# Moves nothing, changes nothing. Output CSV: D:\scratchpad\audit\folder-layout\d-drive-dryrun-<date>.csv
# Usage: powershell -NoProfile -File D:\scratchpad\tools\folder_move_dryrun.ps1
$ErrorActionPreference = 'SilentlyContinue'
$date = Get-Date -Format 'yyyy-MM-dd'
$outDir = 'D:\scratchpad\audit\folder-layout'
New-Item -ItemType Directory -Force $outDir | Out-Null
# all scheduled-task action text, lower-case, one string per task
$taskText = Get-ScheduledTask | ForEach-Object {
    $t = $_
    ($t.Actions | ForEach-Object { "$($_.Execute) $($_.Arguments) $($_.WorkingDirectory)" }) -join ' '
} | ForEach-Object { $_.ToLower().Replace('/', '\') }
$rows = foreach ($d in Get-ChildItem -Directory -Force 'D:\' | Where-Object { $_.Name -notmatch '^\$|^System Volume' }) {
    $files = Get-ChildItem -File -Recurse -Force $d.FullName -ErrorAction SilentlyContinue
    $newest = ($files | Measure-Object LastWriteTime -Maximum).Maximum
    $p = $d.FullName.ToLower().TrimEnd('\') + '\'
    $refs = @($taskText | Where-Object { $_.Contains($p) -or $_.EndsWith($p.TrimEnd('\')) }).Count
    [pscustomobject]@{
        folder   = $d.FullName
        size_mb  = [math]::Round((($files | Measure-Object Length -Sum).Sum) / 1MB, 1)
        files    = $files.Count
        newest   = if ($newest) { $newest.ToString('yyyy-MM-dd') } else { '' }
        git      = [bool](Test-Path (Join-Path $d.FullName '.git'))
        task_refs = $refs
        link     = [string]$d.LinkType
    }
}
$csv = Join-Path $outDir "d-drive-dryrun-$date.csv"
$rows | Sort-Object task_refs, size_mb | Export-Csv -NoTypeInformation -Encoding utf8 $csv
$rows | Sort-Object task_refs, size_mb | Format-Table -AutoSize | Out-String -Width 200
"written: $csv"
