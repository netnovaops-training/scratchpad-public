# index_all.ps1 (2026-12-21, fixed 12-22): index every people/animal photo in batches of 2,000 so look-alike groups
# refresh after each batch (cluster runs at the end of each indexer run). Stops when a batch indexes nothing.
# 12-22 fix: a batch whose container outlived its "run" call held index.lock; the old loop counted every
# "another indexer is running" answer as a batch and used up all 60 tries in 4 minutes. Now: locked = wait 5 min.
# Then the safety-gate backfill (--rescreen) for rows indexed before nsfw_max existed.
$log = "M:\phototag\data\logs\index-all.log"
$pt = "C:\Jasons New Site\www\phototag\pt-compose.cmd"
for ($i = 1; $i -le 200; $i++) {
  $out = (& $pt --profile jobs run --rm indexer --limit 2000 2>&1 |
          Select-String 'index\.done|index\.locked|Traceback' | % Line) -join ' '
  "$(Get-Date -Format s) try $i $($out.Substring(0, [Math]::Min(300, $out.Length)))" | Add-Content $log
  if ($out -match '"indexed": 0,') { break }
  if ($out -notmatch 'index\.done') { Start-Sleep 300 }
}
$out = (& $pt --profile jobs run --rm indexer --rescreen 2>&1 | Select-String 'rescreen\.done|Traceback' | % Line) -join ' '
"$(Get-Date -Format s) rescreen $out" | Add-Content $log
"$(Get-Date -Format s) finished" | Add-Content $log
