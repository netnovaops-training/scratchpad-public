# kopia_add_media_source.ps1 - add D:\Media (the media store made by media_manifest.py) to the PC's
# KopiaUI repo (NAS \\192.168.1.68\Computer backup), with a 24h schedule and 21 daily versions,
# and take its first snapshot.
#
# Why (P2-BAK-media-out-repos-d-working-copy, Plan step 2 "NAS master", 2026-12-09 autopilot):
# the folder layout rule (~/nuc-homelab/docs/projects/folder-layout.md) says every copy besides the
# master is made by a tool, never by hand, and the NAS 'Computer backup' share holds the Kopia repo
# and nothing new. So the NAS copy of D:\Media is a Kopia snapshot, not a robocopy into a new share.
# Jason 2026-11-19 (ticket Q&A): keep at least 3 weeks of versions -> --keep-daily=21 on this source
# only. The global policy (keep-daily 7, weekly 4, monthly 24) is NOT changed here.
#
# Copied from kopia_add_d_sources.ps1 (same kopia.exe, same saved repo password in
# %APPDATA%\kopia\repository.config, so nothing secret is typed or printed). Additive only:
# a new source + policy, nothing in the repo is changed or deleted.
# Undo: kopia policy delete D:\Media ; old snapshots expire by their own retention.
#
# Run: powershell -NoProfile -ExecutionPolicy Bypass -File D:\scratchpad\tools\kopia_add_media_source.ps1 [-NoSnapshot]
param([switch]$NoSnapshot)

$ErrorActionPreference = 'Continue'
$env:KOPIA_CHECK_FOR_UPDATES = 'false'
$kopia = "$env:LOCALAPPDATA\Programs\KopiaUI\resources\server\kopia.exe"
$log = 'D:\scratchpad\audit\kopia-add-media-source.log'
$p = 'D:\Media'
New-Item -ItemType Directory -Force (Split-Path $log) | Out-Null

function Write-Log($msg) { $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $msg"; Add-Content $log $line; $line }

if (-not (Test-Path $p)) { Write-Log "$p missing, nothing done"; exit 1 }

& $kopia policy set $p --snapshot-interval=24h --keep-daily=21 2>&1 | Out-Null
$pol = if ($LASTEXITCODE -eq 0) { 'policy ok' } else { "policy FAILED ($LASTEXITCODE)" }
if ($NoSnapshot) { Write-Log "$p $pol"; exit 0 }

$t = Get-Date
$out = & $kopia snapshot create $p 2>&1 | Select-Object -Last 1
$res = if ($LASTEXITCODE -eq 0) { 'snapshot ok' } else { "snapshot FAILED ($LASTEXITCODE): $out" }
Write-Log ("$p $pol, $res in {0:N0}s" -f ((Get-Date) - $t).TotalSeconds)
