#!/bin/bash
# AFK 12-21 (1412/1413): tickets for what could not finish this run. Run on the NUC in ~/nuc-homelab.
set -e
T="python3 bin/tickets.py new"
$T P2 OPS "Hermes Agent v1.0.8 beside old Hermes + pd-mcp bridge for Mom" --area hermes --effort L \
 --issue "1413 Part 1+7b not started. Upstream Nous Hermes Agent built-in memory is tiny (MEMORY.md 2,200 chars, USER.md 1,375), so migrating every MemoryStore fact won't fit." \
 --plan "DECIDE FIRST (Jason): wrap shared/memory.py MemoryStore as an MCP server Hermes Agent reads (recommended) vs. external provider (Honcho/Mem0). Then: image nousresearch/hermes-agent:stable pinned by digest, own volume, provider custom -> PC LiteLLM private tier, agent.disabled_toolsets [terminal] for Mom's profile, API server :8642 bound localhost only. 10-question parity test old vs new. STOP for Jason OK before cutover. Then pd-mcp on msdee (systemd socket-activated, 5-min idle exit, Tailscale from PC only, own token in Pass; tools list_new_pages/get_page_text/put_details/put_note/put_related/search) added to Mom's profile only." \
 --accept "parity 10/10 on Mom facts; pd-mcp inactive when idle; msdee >=500 MB free during a run; rollback image tagged before-agent-<date>"
$T P3 OPS "Print Dammit: edit papers in Word or Google Docs, PDF to Word" --area printdammit --effort M \
 --issue "1413 Part 7c needs things only Jason/Mom can do: Google OAuth consent on Mom's Gmail (scope drive.file), her OneDrive, and a Stirling API key for msdee (ticket 114)." \
 --plan "Word in: keep .docx + PDF via Gotenberg (versions table already exists). Change this paper: Office web (OneDrive) / Google Docs (Drive API, refresh token in Pass 'Print Dammit Google Drive (Mom)'), Bring my changes back -> new version. PDF->Word via NUC Stirling API. Her Gmail goes in Pass/config, never code. Download always offered (works now)." \
 --accept "a PDF round-trips Docs -> edited -> new version in Find; undo goes back"
$T P3 OPS "MsDee printer: admin password + firmware update card" --area printdammit --effort S \
 --issue "Label password failed twice on the Brother web admin page (stopped to avoid lockout). Reset steps emailed 12-21." \
 --plan "Jason: panel Menu > Network > Network Reset (Cat 6 in first), or print the network config report. Then login test from msdee, save in Pass 'Brother printer MsDee admin'. Then Jason-only Printer update card: firmware MAIN ZC2403082049 / SUB1 1.13 / SUB5 2.04 vs Brother's latest; if the printer can't self-update, the card shows the PC tool steps." \
 --accept "web admin login works from msdee; card shows current vs latest"
$T P3 OPS "1412 stage 2: shrink NUC Paperless docs by re-import (keep tags, owner)" --area paperless --effort M \
 --issue "Library shrink is running (pdf_shrink.py); Paperless 6,917 docs not started. Waits for Jason's spot-check of the first batch at example.com/shrink/." \
 --plan "Per doc: download original, shrink (same hybrid engine), upload new FIRST, wait for task success, copy tags/correspondent/type/title/created/owner, API diff, THEN delete old (only after Jason approves the batch). History is not kept (Jason OK 12-21)." \
 --accept "tags/owner/correspondent identical before vs after on a 20-doc sample; space saved reported"
$T P3 OPS "Library PDFs: ~600 duplicate copies across user folders + broken files" --area documents --effort S \
 --issue "pdf_shrink scan found 1,449 unique PDFs but ~600 extra duplicate paths; a few files are broken (Griffin catalog bad flate streams) or fail Stirling with HTTP 500." \
 --plan "List duplicates by sha256 from ~/shrink/state.db, Jason picks which folder keeps each, the rest go to trash (14-day). Broken: try qpdf --recover / ocrmypdf, else leave and mark." \
 --accept "one copy per sha256 unless Jason wants both"
$T P3 API "Prettier PDF MCP: remake documents in the original's style" --area studio --effort L \
 --issue "Jason 12-21 (later): make papers in the style of the original (layout, fonts, images), pipeline PC -> Mom's Hermes -> her USB." \
 --plan "Build on studio MCP md_to_pdf + Gotenberg; depends on the Hermes Agent ticket." --accept "a flyer remade in its own style prints right on Mom's Brother"
