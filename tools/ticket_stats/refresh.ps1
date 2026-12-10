<#
refresh.ps1 - rebuild the ticket work stats + work notes from this PC's Claude Code session logs and copy them to the
NUC (P2-UI-one-ticket-app-beta round 6, 2026-12-08). Nightly at 19:40 (scheduled task "Ticket work stats refresh"),
before the NUC's 8 PM pull; safe to run by hand any time.

1. legacy_recover.py   -> out/tickets.json (work counters), out/notes.json (short scrubbed work notes), sessions.json
2. gitleaks + secret_scan.py on a copy of those files; ANY hit stops here and nothing is copied
3. scp to NUC ~/ticket-stats/legacy/ (files 600, folder 700). work_stats.py and ticket_brief.py read them there.
Session text never goes to git, GitHub or a cloud model: out/ is gitignored, the NUC copy is owner-only, and
ticket_brief.py sends notes to the local "private" model tier only.
Log: out/refresh.log (one line per run).
OUTCOME 2026-12-08: first run: see D:\scratchpad\nuc\session-2026-12-08\round6\README.md.
#>
# Continue, not Stop: gitleaks writes its INF progress line to stderr, and under Stop PowerShell 5 turns that into a
# terminating NativeCommandError (first run 12-08 aborted there). Every native step checks $LASTEXITCODE instead.
$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$out = Join-Path $here "out"
$log = Join-Path $out "refresh.log"
function Write-Log($msg) { Add-Content -Path $log -Value ("{0:yyyy-MM-dd HH:mm} {1}" -f (Get-Date), $msg) }

& py -3.14 -I (Join-Path $here "legacy_recover.py") | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Log "legacy_recover failed ($LASTEXITCODE)"; exit 1 }

$scan = Join-Path $env:TEMP ("ticketstats-scan-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $scan | Out-Null
try {
    foreach ($f in "tickets.json", "notes.json", "sessions.json") { Copy-Item (Join-Path $out $f) $scan }
    $gl = Join-Path $env:USERPROFILE ".local\share\checks\bin\gitleaks.exe"
    & $gl dir $scan --no-banner --redact *> $null
    $glExit = $LASTEXITCODE
    $ss = & py -3.14 -I (Join-Path $here "..\secret_scan.py") $scan 2>&1 | Select-Object -Last 1
    if ($glExit -ne 0 -or "$ss" -notmatch "^PASS") {
        Write-Log "STOPPED: secret check failed (gitleaks exit $glExit; $ss); nothing copied"
        exit 2
    }
} finally {
    Remove-Item -LiteralPath $scan -Recurse -Force
}

$dest = "server@100.64.0.10:ticket-stats/legacy/"
& scp -q (Join-Path $out "tickets.json") (Join-Path $out "notes.json") (Join-Path $out "sessions.json") (Join-Path $out "summary.txt") $dest
if ($LASTEXITCODE -ne 0) { Write-Log "scp to NUC failed ($LASTEXITCODE)"; exit 3 }
& ssh server@100.64.0.10 "chmod 700 ~/ticket-stats/legacy && chmod 600 ~/ticket-stats/legacy/*.json ~/ticket-stats/legacy/summary.txt"
Write-Log ("ok: " + ((Get-Content (Join-Path $out "summary.txt") -TotalCount 4) -join "; "))
exit 0
