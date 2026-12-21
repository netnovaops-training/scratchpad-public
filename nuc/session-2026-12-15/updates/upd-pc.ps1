# upd-pc.ps1 (2026-12-15): update ai-stack services one at a time with rollback (PC, Docker Desktop).
# Usage: upd-pc.ps1 svc1 svc2 ...   Uses ai-compose.cmd (Pass-resolved .env) with --profile '*' so profiled
# services resolve. Tags the running image <repo>:rb-1215, pull, up -d --no-deps, waits up to 120 s for healthy
# (or running with no restarts for 30 s if no healthcheck). On failure: re-tag old id, recreate, ROLLED-BACK.
param([Parameter(ValueFromRemainingArguments)][string[]]$Services)
$d = "C:\Jasons New Site\www\ai-stack"
function C { & "$d\ai-compose.cmd" --profile '*' @args 2>&1 | Out-Null }
foreach ($s in $Services) {
  $ref = docker inspect -f '{{.Config.Image}}' $s
  $old = docker inspect -f '{{.Image}}' $s
  $repo = if ($ref -match '^(.+):[^:/]+$') { $Matches[1] } else { $ref }
  docker tag $old "${repo}:rb-1215"
  C pull -q $s
  $new = docker image inspect -f '{{.Id}}' $ref
  if ($new -eq $old) { "${s}: already newest"; continue }
  C up -d --no-deps $s
  # compose can keep the old container after a pull (seen 12-15 on the NUC): force it, then insist
  if ((docker inspect -f '{{.Image}}' $s) -ne $new) { C up -d --no-deps --force-recreate $s }
  if ((docker inspect -f '{{.Image}}' $s) -ne $new) { "${s}: NOT RECREATED (still old image)"; continue }
  $ok = $false; $st = ''
  foreach ($i in 1..24) {
    Start-Sleep 5
    $st = docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} {{.RestartCount}}' $s
    $p = $st -split ' '
    if ($p[0] -eq 'running' -and $p[1] -eq 'healthy') { $ok = $true; break }
    if ($p[0] -eq 'running' -and $p[1] -eq 'none' -and $i -ge 6 -and $p[2] -eq '0') { $ok = $true; break }
    if ($p[1] -eq 'unhealthy') { break }
  }
  if ($ok) { "${s}: UPDATED $($old.Substring(7,12)) -> $($new.Substring(7,12)) ($st)"; continue }
  docker logs --tail 15 $s *> "$env:TEMP\upd-$s.log"
  docker tag $old $ref; C up -d --no-deps $s
  "${s}: ROLLED-BACK to $($old.Substring(7,12)) (was: $st; logs $env:TEMP\upd-$s.log)"
}
