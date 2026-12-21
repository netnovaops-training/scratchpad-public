<#
.SYNOPSIS
  Tuesday 19:00 PC maintenance: NVIDIA driver, Docker Desktop, container images, Hermes, Ollama; then an email.

.DESCRIPTION
  Jason 2026-12-07: "Tues we update docker, all the docker, Hermes and Ollama ... then come online and say hello in
  my email, that will let me know it went well." Runs as Jason, elevated (task "PC maintenance (Tue 19h)"): it needs
  his Proton Pass session (ai-compose.cmd), his NUC ssh key (the email) and admin rights (driver, Docker Desktop).
  Finishes before the 21:00 Windows Update task. Every step is independent: one failing does not stop the others.

  1. NVIDIA driver: C:\ProgramData\pc-update\pc_nvidia_driver.ps1 (newer + GPU idle only)
  2. Docker Desktop: winget upgrade when newer (it is pinned in winget, so --force), then wait for Docker (10 min)
  3. Container images (registry images only; ai-stack/* are built here): pull; when the digest changed, tag the old
     image <repo>:before-<date>, database images first get a dump in C:\ProgramData\pc-update\backups (no dump = no
     update), recreate with ai-compose.cmd up -d --no-deps <service>, wait for running/healthy (3 min); not healthy
     -> the old image is tagged back and the service recreated (rolled back). ollama is skipped while the GPU is
     busy or the container is paused (Jason pauses it; never un-paused here).
  4. Hermes (unpinned 12-07): old image tagged ai-stack/hermes:before-<date>; ai-compose build --pull hermes; every
     app module must import in the new image; pass -> recreate hermes + hermes-http; fail -> old image back.
  5. Ollama Windows app (winget, pinned): upgrade when newer (it is not running; the container serves models).
  6. Check: containers that were running before must be running now.
  7. Email through the NUC (ssh server@100.64.0.10, ~/learning-src/pc_mail.py):
     "Hello from the PC: maintenance went well" (all fine) or "PC maintenance: <n> step(s) need a look".
  Log: C:\ProgramData\pc-update\pc-update.log. -DryRun: says what it would do, changes nothing, sends no email
  unless -MailTest.
#>
param([switch]$DryRun, [switch]$MailTest)
$ErrorActionPreference = "Continue"
$Stack = "C:\Jasons New Site\www\ai-stack"
$Data = Join-Path $env:ProgramData "pc-update"
$Log = Join-Path $Data "pc-update.log"
$Day = Get-Date -Format "yyyyMMdd"
$Smi = "C:\Windows\System32\nvidia-smi.exe"
$summary = [System.Collections.Generic.List[string]]::new()
$problems = 0
function Write-Step([string]$m) {
  $line = "{0}  maint {1}{2}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $(if ($DryRun) { "[dry] " } else { "" }), $m
  Add-Content -Path $Log -Value $line -ErrorAction SilentlyContinue
  Write-Output $line
}
function Add-Result([string]$m, [switch]$Bad) { $summary.Add($(if ($Bad) { "NEEDS A LOOK: $m" } else { "ok: $m" })); if ($Bad) { $script:problems++ } ; Write-Step $m }
function Invoke-Compose([string[]]$a) { Push-Location $Stack; try { & cmd /c ("ai-compose.cmd " + ($a -join " ")) 2>&1 | Out-String } finally { Pop-Location } }
function Test-GpuBusy { $n = 0; foreach ($i in 1..3) { if ([int]((& $Smi --query-gpu=utilization.gpu --format=csv,noheader,nounits).Trim()) -gt 20) { $n++ }; if ($i -lt 3) { Start-Sleep 30 } }; return ($n -ge 2) }
function Wait-Healthy([string]$name, [int]$seconds = 180) {
  $end = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $end) {
    $c = (docker inspect $name 2>$null | ConvertFrom-Json)
    if ($c -and $c[0].State.Running -and -not $c[0].State.Restarting) {
      if (-not $c[0].State.Health -or $c[0].State.Health.Status -eq "healthy") { return $true }
    }
    Start-Sleep 5
  }
  return $false
}
# "installed available" for a winget id, or $null when up to date. Pinned apps (Docker Desktop, Ollama, CUDA...) never
# show in `winget upgrade`, so read the Available column of `winget list` (12-07 dry run: both looked "up to date").
function Get-WingetUpdate([string]$id) {
  $line = (winget list --id $id -e --accept-source-agreements 2>$null | Select-String ([regex]::Escape($id))) -as [string]
  if (-not $line) { return $null }
  $after = ($line -split [regex]::Escape($id), 2)[1].Trim() -split '\s+'
  if ($after.Count -ge 3) { return "$($after[0]) -> $($after[1])" }    # version, available, source
  return $null
}
# A container made by plain `docker run` (no compose service, e.g. jg-db, Garden for All's old MariaDB). Jason 12-07:
# "I can't manually update", so it is recreated on the new image with the same env, binds, volumes, ports, restart
# policy and network. The old container is kept, renamed <name>-before-<date>, until next week. A running one is
# started and must get healthy, else the new one is removed and the old one renamed back and started. A stopped one
# stays stopped. Env (it holds the root password) goes through a temp --env-file only admins can read, deleted at
# once; never printed or put on a command line.
function Update-Standalone([string]$name, [string]$img, $c) {
  $was = [bool]$c.State.Running
  $keep = "$name-before-$Day"
  # final audit 12-07: the file used to be written in $Data (Users may read) and locked down after, a short window;
  # now the folder itself is admin-only BEFORE anything is written to it
  $secDir = Join-Path $Data "secure"
  New-Item -ItemType Directory -Force $secDir | Out-Null
  icacls $secDir /inheritance:r /grant:r "SYSTEM:(OI)(CI)F" "Administrators:(OI)(CI)F" | Out-Null
  $envFile = Join-Path $secDir ".env-$name"
  try {
    Set-Content -Path $envFile -Value ($c.Config.Env -join "`n") -Encoding ascii -NoNewline
    $dargs = @("create", "--name", $name, "--env-file", $envFile)
    foreach ($b in @($c.HostConfig.Binds)) { if ($b) { $dargs += @("-v", $b) } }
    foreach ($m in @($c.Mounts | Where-Object Type -eq "volume")) { $dargs += @("-v", "$($m.Name):$($m.Destination)") }
    foreach ($p in @($c.HostConfig.PortBindings.PSObject.Properties)) { foreach ($v in $p.Value) { $dargs += @("-p", "$(if ($v.HostIp) { "$($v.HostIp):" })$($v.HostPort):$($p.Name)") } }
    if ($c.HostConfig.RestartPolicy.Name -and $c.HostConfig.RestartPolicy.Name -ne "no") { $dargs += @("--restart", $c.HostConfig.RestartPolicy.Name) }
    if ($c.HostConfig.NetworkMode -and $c.HostConfig.NetworkMode -notin "default", "bridge") { $dargs += @("--network", $c.HostConfig.NetworkMode) }
    $dargs += $img
    if ($was) { docker stop $name | Out-Null }
    docker rename $name $keep | Out-Null
    docker pull -q $img | Out-Null
    docker @dargs | Out-Null
    if ($LASTEXITCODE -ne 0) { docker rename $keep $name | Out-Null; if ($was) { docker start $name | Out-Null }; return "could not create the new container; old one kept" }
  } finally { Remove-Item $envFile -Force -ErrorAction SilentlyContinue }
  if (-not $was) { return "ok: recreated on the new image, left stopped like before (old container kept as $keep)" }
  docker start $name | Out-Null
  if (Wait-Healthy $name) { return "ok: recreated on the new image and running (old container kept as $keep)" }
  docker rm -f $name | Out-Null; docker rename $keep $name | Out-Null; docker start $name | Out-Null
  return "new container did not get healthy; rolled back to the old one"
}
function Wait-Docker([int]$seconds = 600) { $end = (Get-Date).AddSeconds($seconds); while ((Get-Date) -lt $end) { docker info *> $null; if ($LASTEXITCODE -eq 0) { return $true }; Start-Sleep 10 }; return $false }

Write-Step "start"
$runningBefore = @(docker ps --format '{{.Names}}')

# 1. NVIDIA driver -------------------------------------------------------------------------------------------------
$nv = "C:\ProgramData\pc-update\pc_nvidia_driver.ps1"
$out = & powershell -NoProfile -ExecutionPolicy Bypass -File $nv $(if ($DryRun) { "-DryRun" }) 2>&1 | Select-Object -Last 1
switch ($LASTEXITCODE) { 0 { Add-Result "NVIDIA driver: $($out -replace '^.*nvidia (\[dry\] )?','')" } 2 { Add-Result "NVIDIA driver: skipped, GPU busy (tries again next Tuesday)" } default { Add-Result "NVIDIA driver: $out" -Bad } }

# 2. Docker Desktop -------------------------------------------------------------------------------------------------
$dd = Get-WingetUpdate "Docker.DockerDesktop"
if ($dd) {
  if ($DryRun) { Add-Result "Docker Desktop: would update ($dd)" }
  else {
    winget upgrade --id Docker.DockerDesktop -e --force --silent --accept-package-agreements --accept-source-agreements --disable-interactivity *> $null
    if (-not (Get-Process "Docker Desktop" -ErrorAction SilentlyContinue)) { Start-Process "C:\Program Files\Docker\Docker\Docker Desktop.exe" }
    if (Wait-Docker) { Add-Result "Docker Desktop: updated ($dd)" } else { Add-Result "Docker Desktop: updated but Docker did not come back within 10 min" -Bad }
  }
} else { Add-Result "Docker Desktop: up to date" }

# 3. Container images ------------------------------------------------------------------------------------------------
$gpuBusy = Test-GpuBusy
foreach ($name in @(docker ps -a --format '{{.Names}}')) {
  # kept copies from Update-Standalone: removed (never their bind-mounted data) when stopped and over 14 days old
  if ($name -match '-before-(\d{8})$') {
    $age = ((Get-Date) - [datetime]::ParseExact($Matches[1], "yyyyMMdd", $null)).Days
    if ($age -gt 14 -and -not $DryRun -and -not (docker inspect $name --format '{{.State.Running}}' | Select-String true)) { docker rm $name | Out-Null; Write-Step "removed old kept container $name ($age days)" }
    continue
  }
  $c = (docker inspect $name | ConvertFrom-Json)[0]
  $img = $c.Config.Image
  $svc = $c.Config.Labels.'com.docker.compose.service'
  if ($img -match '@sha256:' -or $img -match '^(ai-stack|kev-patch)/') { continue }
  $local = @((docker image inspect $img | ConvertFrom-Json)[0].RepoDigests)
  if (-not $local -or -not $local[0]) { continue }
  $remote = (docker buildx imagetools inspect $img --format '{{json .Manifest}}' 2>$null | ConvertFrom-Json).digest
  if (-not $remote -or (($local -join ' ') -match [regex]::Escape($remote))) { continue }
  if (-not $svc) {
    if ($name -match '-before-\d{8}$') { continue }                     # last week's kept copy: never updated
    if ($DryRun) { Add-Result "$name ($img): would recreate on the new image (plain docker run container, $(if ($c.State.Running) {'running'} else {'stopped'}))"; continue }
    docker tag (docker image inspect $img | ConvertFrom-Json)[0].Id "$(($img -split ':')[0]):before-$Day" | Out-Null
    $r = Update-Standalone $name $img $c
    if ($r -like "ok:*") { Add-Result "$name ($img): $($r.Substring(4))" } else { Add-Result "$name ($img): $r" -Bad }
    continue
  }
  if ($name -eq "ollama" -and ($gpuBusy -or $c.State.Paused)) { Add-Result "ollama image: update waiting (GPU busy or container paused)"; continue }
  if ($DryRun) { Add-Result "$name ($img): would update"; continue }
  $repo = ($img -split ':')[0]
  $oldId = (docker image inspect $img | ConvertFrom-Json)[0].Id
  docker tag $oldId "${repo}:before-$Day" | Out-Null
  if ($img -match '(^|/)(mariadb|mysql|postgres)') {
    $bk = Join-Path $Data "backups"; New-Item -ItemType Directory -Force $bk | Out-Null
    $dump = Join-Path $bk "$name-$Day.sql.gz"
    $cmd = if ($img -match 'postgres') { 'pg_dumpall -U "${POSTGRES_USER:-postgres}" | gzip' } else { 'mariadb-dump --all-databases --single-transaction -uroot -p"$MARIADB_ROOT_PASSWORD" | gzip' }
    cmd /c "docker exec $name sh -c `"$cmd`" > `"$dump`""
    if ($LASTEXITCODE -ne 0 -or (Get-Item $dump).Length -lt 1000) { Add-Result "${name}: database dump failed, image NOT updated" -Bad; continue }
  }
  docker pull -q $img | Out-Null
  $null = Invoke-Compose @("up", "-d", "--no-deps", $svc)
  if (Wait-Healthy $name) { Add-Result "$name ($img): updated, healthy (old image kept as ${repo}:before-$Day)" }
  else {
    docker tag "${repo}:before-$Day" $img | Out-Null
    $null = Invoke-Compose @("up", "-d", "--no-deps", $svc)
    $back = Wait-Healthy $name
    Add-Result "$name ($img): new image unhealthy, rolled back to the old one ($(if ($back) {'running again'} else {'STILL NOT HEALTHY'}))" -Bad
  }
}

# 4. Hermes (unpinned 12-07) -------------------------------------------------------------------------------------------
if ($DryRun) { Add-Result "Hermes: would rebuild with --pull, check imports, recreate hermes + hermes-http" }
else {
  $oldH = (docker image inspect ai-stack/hermes:latest | ConvertFrom-Json)[0].Id
  docker tag $oldH "ai-stack/hermes:before-$Day" | Out-Null
  $null = Invoke-Compose @("build", "--pull", "hermes")
  $newH = (docker image inspect ai-stack/hermes:latest | ConvertFrom-Json)[0].Id
  $check = docker run --rm --entrypoint python ai-stack/hermes:latest -c "import importlib,pkgutil,app; m=[x.name for x in pkgutil.iter_modules(app.__path__)]; [importlib.import_module('app.'+n) for n in m]; print('ok', len(m))" 2>&1 | Select-Object -Last 1
  if ($newH -eq $oldH) { Add-Result "Hermes: rebuilt, nothing new upstream" }
  elseif ($check -match '^ok \d+') {
    $null = Invoke-Compose @("up", "-d", "--no-deps", "hermes", "hermes-http")
    if ((Wait-Healthy "hermes") -and (Wait-Healthy "hermes-http")) { Add-Result "Hermes: updated ($check modules import), running" }
    else { docker tag "ai-stack/hermes:before-$Day" ai-stack/hermes:latest | Out-Null; $null = Invoke-Compose @("up", "-d", "--no-deps", "hermes", "hermes-http"); Add-Result "Hermes: new image did not start; rolled back" -Bad }
  } else {
    docker tag "ai-stack/hermes:before-$Day" ai-stack/hermes:latest | Out-Null
    Add-Result "Hermes: new image failed the import check ($check); old image kept" -Bad
  }
}

# 5. Ollama Windows app --------------------------------------------------------------------------------------------------
$ol = Get-WingetUpdate "Ollama.Ollama"
if (-not $ol) { Add-Result "Ollama app: up to date" }
elseif ($DryRun) { Add-Result "Ollama app: would update ($ol)" }
else {
  winget upgrade --id Ollama.Ollama -e --force --silent --accept-package-agreements --accept-source-agreements --disable-interactivity *> $null
  if ($LASTEXITCODE -eq 0) { Add-Result "Ollama app: updated ($ol)" } else { Add-Result "Ollama app: winget exit $LASTEXITCODE" -Bad }
}

# 6. Everything that ran before still runs --------------------------------------------------------------------------------
$down = @($runningBefore | Where-Object { -not (docker inspect $_ --format '{{.State.Running}}' 2>$null | Select-String true) })
if ($down) { Add-Result ("not running any more: " + ($down -join ", ")) -Bad } else { Add-Result "all $($runningBefore.Count) containers that were running are running" }

# 7. Email ----------------------------------------------------------------------------------------------------------------
$subject = if ($problems -eq 0) { "Hello from the PC: maintenance went well" } else { "PC maintenance: $problems step(s) need a look" }
if ($DryRun) { $subject = "[TEST] $subject" }
$body = (@("Tuesday maintenance on SUPERNOVA, $(Get-Date -Format 'yyyy-MM-dd HH:mm').", "") + $summary + @("", "Log on the PC: $Log", "Windows Update runs at 21:00 (you get a separate email if it restarts the PC).")) -join "`n"
Write-Step "done: $problems problem(s)"
if (-not $DryRun -or $MailTest) {
  $body | & ssh -o BatchMode=yes -o ConnectTimeout=15 server@100.64.0.10 "cd ~/learning-src && python3 pc_mail.py '$subject'"
  if ($LASTEXITCODE -eq 0) { Write-Step "email sent: $subject" } else { Write-Step "EMAIL FAILED (ssh exit $LASTEXITCODE)" }
}
if ($problems) { exit 1 } else { exit 0 }
