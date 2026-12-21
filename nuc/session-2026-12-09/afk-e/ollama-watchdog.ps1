<#
  ollama-watchdog.ps1 (2026-12-09 afk e) -- start the PC's Docker Ollama again when a GPU job left it stopped.
  Why: art chains run `docker stop ollama` and a chain that dies early leaves it off for hours; the NUC gateway's
  private AI tier then failed 129 times in 24 h (12-08/09, "ollama ... Name or service not known").
  Rule, every run (scheduled task every 10 min, see setup-ollama-watchdog.ps1):
    - C:\Logs\ollama-watchdog.pause exists  -> do nothing (long GPU work: create it; delete it after)
    - the ollama container is running        -> do nothing
    - stopped for less than 30 min           -> do nothing (a GPU job between steps)
    - GPU memory in use over 3000 MiB        -> do nothing (something else holds the card; idle desktop ~400 MiB)
    - otherwise                              -> docker start ollama, one log line
  Log: C:\Logs\ollama-watchdog.log (only when it acts or something is wrong).
  Test: -DryRun (says what it would do), -FakeStoppedMin N (pretend it stopped N minutes ago), -FakeGpuMiB N.
  Status: tested 12-09 with -DryRun and -FakeStoppedMin (running / 10 / 45 min / pause file / GPU 6000 MiB). Not registered.
#>
param([switch]$DryRun, [int]$FakeStoppedMin = -1, [int]$FakeGpuMiB = -1)
$log = 'C:\Logs\ollama-watchdog.log'; $pause = 'C:\Logs\ollama-watchdog.pause'
$minOff = 30; $gpuBusyMiB = 3000
New-Item -ItemType Directory -Force C:\Logs | Out-Null
function Say($m) {
  $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m
  if ($DryRun) { $line } else { Add-Content $log $line -Encoding utf8 }
}

if (Test-Path $pause) { if ($DryRun) { Say 'paused (ollama-watchdog.pause exists): nothing to do' }; return }

if ($FakeStoppedMin -ge 0) { $status = 'exited'; $off = [double]$FakeStoppedMin }
else {
  $info = docker inspect ollama --format '{{.State.Status}}|{{.State.FinishedAt}}' 2>$null
  if ($LASTEXITCODE -ne 0 -or -not $info) { if ($DryRun) { Say 'docker or the ollama container not answering: nothing to do' }; return }
  $status, $finished = $info -split '\|', 2
  $off = ((Get-Date).ToUniversalTime() - [datetime]::Parse($finished).ToUniversalTime()).TotalMinutes
}
if ($status -eq 'running') { if ($DryRun) { Say 'ollama running: nothing to do' }; return }
if ($off -lt $minOff) { if ($DryRun) { Say ("ollama {0} for {1:N0} min (< {2}): wait" -f $status, $off, $minOff) }; return }

$used = if ($FakeGpuMiB -ge 0) { $FakeGpuMiB } else { [int](nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null | Select-Object -First 1) }
if ($used -gt $gpuBusyMiB) { if ($DryRun) { Say ("ollama off {0:N0} min but the GPU holds {1} MiB: a job is running, left alone" -f $off, $used) }; return }

if ($DryRun) { Say ("would start ollama (off {0:N0} min, GPU {1} MiB)" -f $off, $used); return }
docker start ollama *> $null
Say ("started ollama (off {0:N0} min, GPU {1} MiB): exit {2}" -f $off, $used, $LASTEXITCODE)
