# afk-best-shots.ps1 (2026-12-21): one-shot launcher for the unattended "Best shots" build.
# Started by the Windows task "AFK best shots (one-shot)" 24 h after Jason asked for it (12-21): opens a terminal in
# D:\scratchpad and starts a NEW Claude Code session running /afk on ticket P2-UI-best-shots-photo-grades-f-look.
# The ticket on the NUC holds Jason's decisions, the blueprint and the skills list; this file only starts the session.
$prompt = @'
/afk Focus: NUC ticket P2-UI-best-shots-photo-grades-f-look (read it first: ssh server@100.64.0.10 "~/nuc-homelab/bin/tickets.py show P2-UI-best-shots-photo-grades-f-look"). It holds Jason's decisions, the full blueprint, the build order with gates and STOP conditions, and the skills to load. Code: D:\scratchpad\nuc\session-2026-12-21\jellyfin-tags\. Never delete or move photos yourself; only Jason does that from the review page. Grades go into the files only after the 50-photo test passes. Finish with the report checklist, a DONE-LOG line, a scratchpad commit, and close or update the ticket.
'@
$file = Join-Path $env:TEMP "afk-best-shots-prompt.txt"
Set-Content -Path $file -Value $prompt -Encoding utf8
Start-Process powershell.exe -WorkingDirectory "D:\scratchpad" -ArgumentList @(
    "-NoExit", "-Command",
    "Set-Location 'D:\scratchpad'; claude --permission-mode auto -n 'AFK best shots' (Get-Content -Raw '$file')"
)
