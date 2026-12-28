# resume_photo_tagging.ps1 (2026-12-22): Jason paused photo tagging so the home AI has room. Run this when he says to resume.
# Tagged photos are skipped by both programs, so nothing is lost or done twice.
schtasks /change /tn "Photos nightly convert" /enable | Out-Null
$c = (Start-Process cmd -ArgumentList '/c', 'M:\tools\stag-run-library.cmd' -WindowStyle Hidden -PassThru).Id
Start-Process pwsh -ArgumentList '-NoProfile','-File','D:\scratchpad\nuc\session-2026-12-19\photos\stag_watchdog.ps1','-CmdPid',$c -WindowStyle Hidden
Start-Process powershell -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','D:\scratchpad\nuc\session-2026-12-22\phototag\index_phone_after.ps1' -WindowStyle Hidden   # phone folders, then the whole library; done ones are skipped
Start-Process pwsh -ArgumentList '-NoProfile','-File','D:\scratchpad\nuc\session-2026-12-21\phototag\index_all.ps1' -WindowStyle Hidden   # batches, rescreen
"$(Get-Date -Format s) resumed: nightly task on, STAG cmd $c, indexers started" | Add-Content "$PSScriptRoot\pause.log"
