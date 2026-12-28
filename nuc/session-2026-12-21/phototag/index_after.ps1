# Runs after index_all.ps1 (pid given as arg) ends: finish photos, rescreen, then videos.
# Why: index_all.ps1 gives up after 200 tries, while another session's full-library indexer
# (old image) can hold index.lock longer than that. Each batch here ends with the new kNN
# auto_assign, which restores automatic names the old image may have overwritten.
param([int]$WaitPid = 0)
$log = "M:\phototag\data\logs\index-all.log"
$pt = "C:\Jasons New Site\www\phototag\pt-compose.cmd"
function Write-Log($m) { "$(Get-Date -Format s) after $m" | Add-Content $log }
function Invoke-Indexer([string[]]$a) {
  while ($true) {
    $out = (& $pt --profile jobs run --rm indexer @a 2>&1 |
            Select-String 'index\.done|rescreen\.done|index\.locked|Traceback' | % Line) -join ' '
    Write-Log "$($a -join ' ') $($out.Substring(0, [Math]::Min(300, $out.Length)))"
    if ($out -match 'index\.locked') { Start-Sleep 300; continue }
    return $out
  }
}
if ($WaitPid) { while (Get-Process -Id $WaitPid -ErrorAction SilentlyContinue) { Start-Sleep 300 } }
Write-Log "start"
for ($i = 1; $i -le 100; $i++) {
  $out = Invoke-Indexer @('--limit', '2000')
  if ($out -match '"indexed": 0,') { break }
  if ($out -notmatch 'index\.done') { Start-Sleep 300 }
}
Invoke-Indexer @('--rescreen') | Out-Null
Invoke-Indexer @('--videos') | Out-Null
Write-Log "finished"
