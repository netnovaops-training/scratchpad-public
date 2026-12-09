<#
.SYNOPSIS
  Read-only: which containers' images have a newer version in their registry (PC, 2026-12-07).

.DESCRIPTION
  Ticket P1-SEC-patch-cve-watch-every-machine-container (Jason 12-07: "see if there are any docker updates").
  For every container: image reference, local repo digest, registry digest (docker buildx imagetools inspect,
  manifest only, nothing pulled). Locally built images (no repo digest, e.g. ai-stack/*) are listed as "built here":
  they update by rebuilding (their base image is what moves). Images pinned by @sha256 never "update" by design.
  Also shows which containers watchtower may update (label com.centurylinklabs.watchtower.enable=true).
  Changes nothing. OUTCOME 12-07: first version used Go templates with inner quotes, which PowerShell strips, so
  every image looked "built here"; now the labels and digests are read as JSON.
#>
$rows = foreach ($n in (docker ps -a --format '{{.Names}}')) {
  $c = docker inspect $n | ConvertFrom-Json
  $img = $c[0].Config.Image
  $wt = $c[0].Config.Labels.'com.centurylinklabs.watchtower.enable' -eq 'true'
  $local = @((docker image inspect $img | ConvertFrom-Json)[0].RepoDigests)
  $state = "?"
  if ($img -match '@sha256:') { $state = "pinned by digest" }
  elseif (-not $local -or -not $local[0]) { $state = "built here" }
  else {
    $j = docker buildx imagetools inspect $img --format '{{json .Manifest}}' 2>$null
    $remote = if ($j) { ($j | ConvertFrom-Json).digest } else { $null }
    if (-not $remote) { $state = "registry check failed" }
    elseif (($local -join ' ') -match [regex]::Escape($remote)) { $state = "current" }
    else { $state = "UPDATE AVAILABLE" }
  }
  [pscustomobject]@{ container = $n; image = $img; state = $state; watchtower = $wt }
}
$rows | Sort-Object state, container | Format-Table -AutoSize | Out-String -Width 170
$rows | Group-Object state | ForEach-Object { "{0,-22} {1}" -f $_.Name, $_.Count }
