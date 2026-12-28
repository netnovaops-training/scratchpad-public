# afk-best-shots-watch.ps1 (2026-12-21): start the "Best shots" AFK run as soon as the GPU is free.
# Jason 12-21: "When the gpu is free your job starts". Run every 30 min by the task "AFK best shots (when GPU free)".
# Starts afk-best-shots.ps1 ONCE when (1) no phototag-indexer-run-* container is running and (2) >= 3 GB VRAM is free.
# Marker M:\photo-convert\afk-best-shots.started stops any second start; the task then unregisters itself.
$marker = "M:\photo-convert\afk-best-shots.started"
$log = "M:\photo-convert\afk-best-shots-watch.log"
function Write-Log($m) { Add-Content -Path $log -Value ("{0} {1}" -f (Get-Date -Format s), $m) }
if (Test-Path $marker) { Write-Log "already started"; Unregister-ScheduledTask -TaskName "AFK best shots (when GPU free)" -Confirm:$false; return }
$indexer = docker ps --filter "name=phototag-indexer-run" --format "{{.Names}}" 2>$null
$mem = (nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader,nounits) -split ","
$free = [int]$mem[1] - [int]$mem[0]
if ($indexer) { Write-Log "wait: phototag indexer running ($indexer), free ${free} MiB"; return }
if ($free -lt 3072) { Write-Log "wait: free ${free} MiB < 3072"; return }
Set-Content -Path $marker -Value (Get-Date -Format s)
Write-Log "GPU free (${free} MiB), starting AFK run"
& "D:\scratchpad\tools\afk-best-shots.ps1"
Unregister-ScheduledTask -TaskName "AFK best shots (when GPU free)" -Confirm:$false
