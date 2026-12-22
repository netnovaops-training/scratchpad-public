# index_phone_after.ps1 (2026-12-22): wait for the running Phototag indexer batch to finish (one indexer at a time:
# data/index.lock), then index the phone backup folders, newest first, so Robin Lee's photos get faces.
# Jason 12-22 sent IMG_20261126_222752 (Pixel, 2026/11) as Robin's picture; Phototag had 0 MobileBackup photos.
$ErrorActionPreference = 'Continue'
$log = 'M:\phototag\data\logs\index-phone-after.log'
while (docker ps --format '{{.Names}}' | Select-String 'phototag-indexer-run-') { Start-Sleep 60 }
Set-Location 'C:\Jasons New Site\www\phototag'
foreach ($f in 'MobileBackup/Pixel 10 Pro XL/DCIM/Camera/2026', 'MobileBackup', '') {      # '' = whole library last (Jason 12-22 "What about everyone else")
    "$(Get-Date -Format s) start $f" | Add-Content $log
    cmd /c ".\pt-compose.cmd run --rm indexer --folder `"$f`"" 2>&1 | Select-String -NotMatch 'FutureWarning|tform.estimate' | Select-Object -Last 5 | Add-Content $log
    "$(Get-Date -Format s) end $f" | Add-Content $log
}
