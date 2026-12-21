# Read-only look at pat's SD boot partition (D: on laptop jasons-1). 2026-12-10.
$d = 'D:\'
Get-ChildItem $d -Recurse -File | Where-Object { $_.DirectoryName -notmatch 'overlays|dtbs|firmware' } |
  Sort-Object LastWriteTime | Format-Table @{n='Name';e={$_.FullName.Substring(3)}},Length,LastWriteTime -Auto | Out-String -Width 200
'== cmdline'; Get-Content "${d}cmdline.txt"
'== config (no comments)'; Get-Content "${d}config.txt" | Where-Object { $_ -notmatch '^\s*#' -and $_ -ne '' }
'== zero-byte files'; Get-ChildItem $d -Recurse -File | Where-Object Length -eq 0 | ForEach-Object FullName
'== newest 15 anywhere'; Get-ChildItem $d -Recurse -File | Sort-Object LastWriteTime -Descending | Select-Object -First 15 | Format-Table @{n='Name';e={$_.FullName.Substring(3)}},Length,LastWriteTime -Auto | Out-String -Width 200
'== partitions'; Get-Partition -DiskNumber 1 | Format-Table PartitionNumber,Type,Size,DriveLetter -Auto
