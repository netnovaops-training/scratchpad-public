<#
apply_home_labels_pc.ps1 - apply the draft home.* labels (ai-stack\docker-compose.labels.yml) to the
PC's ai-stack compose project, safely, at a quiet time. PC twin of NUC bin/apply_home_labels.sh and
Pi ~/bin/apply_home_labels_pi.sh.

Ticket: P2-OPS-give-container-home-labels-list-services (plan step 3, "apply at a quiet time").
Usage:  powershell -File D:\scratchpad\tools\apply_home_labels_pc.ps1           dry run: checks only
        powershell -File D:\scratchpad\tools\apply_home_labels_pc.ps1 -Mode apply   recreate with labels (22:00-06:00)
        powershell -File D:\scratchpad\tools\apply_home_labels_pc.ps1 -Mode undo    recreate without the labels file

How it differs from the NUC script (written 2026-12-19 08:20 by the autopilot):
- Secrets: compose runs through `pass-cli run --env-file .env` exactly like ai-compose.cmd (the .env
  holds pass:// references, not values). Hashes are written to files INSIDE pass-cli run, because on
  the NUC `pass run` masked one line of compose output on 12-18. Nothing printed holds a secret: only
  service names, counts and health states.
- Profiles: instead of working out which profiles to pass, `up -d --no-deps` names every RUNNING
  ai-stack service. Compose turns on the profile of a service named on the command line, so the
  "retired" mom + homepage (running, labelled since 12-18 20:35) get their labels, and no stopped
  service (peewee-studio, other retired ones) is started. --no-deps keeps compose from starting a
  stopped dependency.
- network_mode: the PC compose files have no `network_mode: service:` lines (checked 12-19 with grep),
  so the NUC/Pi hashing override is not needed here.
- Drift check (same idea as the NUC): `up -d` would also roll out any compose edit never applied, so
  --apply refuses unless the base config hash equals the live config-hash on every running service.
  12-18 20:35 check: 49 of 49 matched.
- Look-alike guard (same as the NUC, found there 12-18 22:10): a container with the ai-stack project
  label but no config-hash was made by plain `docker run` from a compose-built image; --apply refuses
  while one exists.
#>
param([ValidateSet('dry', 'apply', 'undo')][string]$Mode = 'dry')
$ErrorActionPreference = 'Stop'
Set-Location 'C:\Jasons New Site\www\ai-stack'
$env:PROTON_PASS_KEY_PROVIDER = 'fs'
$tmp = Join-Path $env:TEMP ("home-labels-" + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $tmp | Out-Null
$base = "$tmp\base.txt"; $lab = "$tmp\lab.txt"
$F = '-f docker-compose.yml -f docker-compose.web.yml'

# Hashes of every service (all profiles), with and without the labels file, written inside pass-cli run.
# FIRST TRY 12-19 08:15 FAILED: one `cmd /c "... > \"$base\""` string through pass-cli run lost its
# quotes ("The filename, directory name, or volume label syntax is incorrect", no files written).
# Fix: the two commands go in a small .cmd file in $tmp (a path with no spaces) and pass-cli runs that.
$helper = "$tmp\hash.cmd"
Set-Content -Encoding ascii $helper @(
  "@echo off",
  "docker compose $F --profile * config --hash * > $base 2>nul",
  "docker compose $F -f docker-compose.labels.yml --profile * config --hash * > $lab 2>nul")
pass-cli run --env-file .env -- cmd /c $helper
$baseH = @{}; Get-Content $base | ForEach-Object { $a = -split $_; if ($a.Count -eq 2) { $baseH[$a[0]] = $a[1] } }
$labH = @{}; Get-Content $lab | ForEach-Object { $a = -split $_; if ($a.Count -eq 2) { $labH[$a[0]] = $a[1] } }
if ($baseH.Count -eq 0) { Write-Output "REFUSED: compose config gave no hashes (pass-cli or .env problem)"; exit 5 }

$live = docker ps -a --filter label=com.docker.compose.project=ai-stack --format '{{.Names}}|{{.Label "com.docker.compose.service"}}|{{.Label "com.docker.compose.config-hash"}}|{{.State}}'
$rows = $live | ForEach-Object { $p = $_ -split '\|'; [pscustomobject]@{Name = $p[0]; Svc = $p[1]; Hash = $p[2]; State = $p[3] } }
$lookalike = @($rows | Where-Object { -not $_.Hash } | ForEach-Object Name)
$running = @($rows | Where-Object { $_.Hash -and $_.State -eq 'running' } | Sort-Object Svc -Unique)
$drift = @($running | Where-Object { $baseH[$_.Svc] -and $baseH[$_.Svc] -ne $_.Hash } | ForEach-Object Svc)
$unknown = @($running | Where-Object { -not $baseH[$_.Svc] } | ForEach-Object Svc)
$changes = @($running | Where-Object { $labH[$_.Svc] -and $labH[$_.Svc] -ne $baseH[$_.Svc] }).Count
if ($Mode -eq 'undo') { $drift = @() }

Write-Output "services in config: $($baseH.Count); running ai-stack services: $($running.Count)"
Write-Output "drift (would change beyond labels): $(if ($drift) { $drift -join ' ' } else { 'none' })"
Write-Output "running but not in config: $(if ($unknown) { $unknown -join ' ' } else { 'none' })"
Write-Output "look-alike containers (project label, no config-hash): $(if ($lookalike) { $lookalike -join ' ' } else { 'none' })"
Write-Output "labels change hash on: $changes running services"
Remove-Item -Recurse $tmp   # holds only hashes and the helper, never secrets

if ($Mode -eq 'dry') { Write-Output 'dry run: nothing changed'; exit 0 }
if ($drift) { Write-Output "REFUSED: drift on $($drift -join ' '); apply or revert those compose edits first"; exit 2 }
if ($lookalike) { Write-Output "REFUSED: look-alike containers $($lookalike -join ' '); wait until they are gone"; exit 4 }
if ($unknown) { Write-Output "REFUSED: running services missing from config: $($unknown -join ' ')"; exit 6 }
$h = (Get-Date).Hour
if ($h -lt 22 -and $h -gt 5) { Write-Output 'REFUSED: run between 22:00 and 06:00'; exit 3 }

# Passed as an argument array (no cmd /c string), so nothing depends on quoting (see the 08:15 failure).
$svcs = @($running | ForEach-Object Svc)
$files = @('-f', 'docker-compose.yml', '-f', 'docker-compose.web.yml')
if ($Mode -eq 'apply') { $files += @('-f', 'docker-compose.labels.yml') }
pass-cli run --env-file .env -- docker compose @files up -d --no-deps @svcs
Start-Sleep 60
$unhealthy = docker ps --filter health=unhealthy --format '{{.Names}}'
$noRoute = docker ps --filter label=com.docker.compose.project=ai-stack --format '{{.Names}}|{{.Label "home.route"}}' | Where-Object { $_ -match '\|$' }
Write-Output "unhealthy after: $(if ($unhealthy) { $unhealthy -join ' ' } else { 'none' })"
Write-Output "empty home.route: $(if ($noRoute) { ($noRoute -replace '\|$', '') -join ' ' } else { 'none' })"
