# after_phone_tag.ps1 (2026-12-22): follow index_phone_after.ps1. After each indexing pass (Pixel 2026 folder, all of
# MobileBackup, whole library): tag Robin Lee and Ezryn (EZ) from Jason's reference pictures, then, after the bigger
# passes, name the leftover faces "Unknown person". tag_person.py keeps look-alikes (Roman/Ezryn) apart by margin.
$log = 'M:\phototag\data\logs\index-phone-after.log'
$dir = 'D:\scratchpad\nuc\session-2026-12-22\phototag'
function Wait-Line($pat) { while (-not ((Get-Content $log -ErrorAction SilentlyContinue) -match $pat)) { Start-Sleep 60 } }
function Run-Person($who, $ref) {
    "$(Get-Date -Format s) run tag_person $who" | Add-Content $log
    Get-Content "$dir\tag_person.py" -Raw | docker exec -i -e "WHO=$who" -e "REF=$ref" -e DO=1 phototag-web python - 2>&1 | Add-Content $log
}
function Run-People { Run-Person 'Robin Lee' 'robin-ref.npy'; Run-Person 'EZ' 'ez-ref.npy' }
function Run-Unknown {
    "$(Get-Date -Format s) run tag_unknown_people" | Add-Content $log
    Get-Content "$dir\tag_unknown_people.py" -Raw | docker exec -i -e DO=1 phototag-web python - 2>&1 | Add-Content $log
}
Wait-Line 'end MobileBackup/Pixel 10 Pro XL/DCIM/Camera/2026$'
Run-People
Wait-Line 'end MobileBackup$'
Run-People
Run-Unknown
Wait-Line 'end $'
Run-People
Run-Unknown
