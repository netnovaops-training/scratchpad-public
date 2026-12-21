#!/usr/bin/env bash
# Create the "one ticket app in beta" ticket and its 7 parts (plan approved by Jason 2026-12-07). Run once on the NUC.
set -euo pipefail
cd ~/nuc-homelab
T=bin/tickets.py
NAME=$(python3 $T new P2 UI "One ticket app in beta, then transfer to /tickets" --slug one-ticket-app-beta --area Tickets --effort 12h \
  --env "NUC todo_api (127.0.0.1:8788 behind Caddy /tickets/*), new code in ~/nuc-homelab/tickets-app/" \
  --files "tickets-app/beta_app.py, tickets-app/static/app.js, tickets-app/static/app.css, report-props/mag/UNIFIED-DESIGN.md, tickets-app/TRANSFER.md, learning-src/todo_api.py" \
  --issue "Jason 2026-12-07: three ticket designs (purple list + popup, purple case page + stats, blue-grey done list, garden report demo) and too many pages. He wants ONE: the garden look (Pure / Nova) for the list and for every ticket, open or closed, with Work so far, What it touches, the /stats numbers, answerable questions, linked tickets, filters and New ticket inside it, visual first. Built at /tickets/beta/ while /tickets keeps working; old pages go to /tickets/old/ only on transfer day. Continues No. 1151 (P2-UI-ticket-pages-theme-garden-edition-night) and No. 1153 (P3-UI-garden-report-category-pages-sliding-cards)." \
  --accept "/tickets/beta/ is one app: list + ticket sheet in the garden look, Pure and Nova, phone and desktop; every feature of /tickets/progress, the popup, /stats and /done is reachable in it; questions can be answered and notes added; six badges (2 good, 2 bad, up to 2 still wrong) come from Result lines; tests pass; transfer_check.py green; transfer is one switch with a rollback and Jason has said go" \
  --plan "Approved plan (PC): C:/Users/USER/.claude/plans/ok-what-about-adding-sorted-pond-of-df7119b9-326f-5aaf-b69c-c41e324cb002.md. Design: report-props/mag/UNIFIED-DESIGN.md. Transfer steps: tickets-app/TRANSFER.md. Seven parts, stop for Jason after each.")
echo "$NAME"
add() { python3 $T part-add "$NAME" "$1" --phase "$2" --effort "$3" --skills "$4" >/dev/null; }
add "Ticket, notes about the move, UNIFIED-DESIGN.md, TRANSFER.md" Before 45m "/frontend-design:frontend-design"
add "Preview on the PC with sample data: list + open ticket + closed ticket, Pure and Nova, phone and desktop shots; Jason fine-tunes here" Before 2h "/frontend-design:frontend-design /run"
add "Beta skeleton on the NUC: /tickets/beta/ list and ticket with real data, read-only" Mid 3h "/backend-design:design /repo-hygiene:testing-new-code"
add "Actions: answer questions, add note, new ticket, filters remembered" Mid 2h "/soundcheck:insecure-output-handling /better-accessibility"
add "Six badges: tickets.py result + report data; commit step 3a (close hook) with it" Mid 90m "/backend-design:design /repo-hygiene:testing-new-code"
add "Checks: tests, keyboard, contrast, reduced motion, the shot set on the real beta, security audit" After 2h "/better-accessibility /security-review /repo-hygiene:gating-commits"
add "Transfer, only when Jason says: LIVE switch, old pages to /tickets/old/, redirects, rollback tested" After 1h "/repo-hygiene:gating-commits /mirror-to-gitea"
python3 $T status "$NAME" "In Progress" "plan approved 2026-12-07" >/dev/null
python3 $T note "$NAME" "THE MOVE (Jason 2026-12-07): working tickets stay at /tickets (purple list + popup), untouched. New unified work = /tickets/beta/ (code in ~/nuc-homelab/tickets-app/, in git). Old pages (case page /t/<No.>, /stats, /done, first list) stay where they are until transfer day, then answer under /tickets/old/ and their modules move to ~/learning-src/old/ (never deleted). Look = garden (mag4: Pure/Nova, Spread|Cards, photo cards). Six badges = 2 good + 2 bad solved + up to 2 still wrong."
python3 $T note P2-UI-ticket-pages-theme-garden-edition-night "Continues in $NAME (one ticket app in beta): parts 4/5 and 5/5 here (wire real data, shots on the real page) are done there." >/dev/null
python3 $T note P3-UI-garden-report-category-pages-sliding-cards "Cards + photo cards go into $NAME (the unified beta app); fine-tuning of the --dk-* knobs continues in its preview (part 2/7)." >/dev/null
python3 $T parts "$NAME"
