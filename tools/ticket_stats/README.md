# ticket_stats

`legacy_recover.py` rebuilds per-session and per-ticket work stats (active time, tokens, tools, script runs, lines +/- per language, files made/read, links, searches) from the PC Claude Code logs. Output in `out/` stays on the PC (gitignored: paths and links are private).

First run 2026-12-06: 251 sessions (2026-08-27..12-07), 209 named a ticket, 362 tickets got work, 251 legacy buckets; 290 active hours; 4619 links; 4454 files made (2333 still on the PC). Cost needs `prices.json` ({"model": {"input_tokens": usd_per_M, ...}}); none guessed.

2026-12-06 21:05: legacy_report.py builds out/legacy-work-recovery.pdf (gitleaks dir scan: no leaks). Copied with sessions.json + tickets.json to NUC ~/ticket-stats/legacy/ (700/600) and filed in Paperless as "Legacy work recovery 2026-12-06 (251 Claude sessions)", tags Ticket stats, #legacy, Hermes training.
