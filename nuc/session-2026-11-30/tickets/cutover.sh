#!/bin/bash
# cutover.sh - switch the NUC from TODO-ALL.md (T numbers) to the ticket system (2026-12-01). Run on the NUC from
# the folder holding migrate.py, tickets.py, tickets_lib.py, page_block.py, patch_pages.py, SNAPSHOT.md.
# Order: back up -> migrate -> rename todo-code files -> install CLI -> index -> retire old files (git rm, copies in
# the archive) -> patch the pages -> commit. Stops at the first error (set -e). Restarting the page is a separate
# step (pkill must not run in the same ssh line that names todo_api.py: see todo_api.py OUTCOME 2026-11-21).
# Undo: git -C ~/nuc-homelab revert HEAD, and copy ~/archive/2026-12-01/tickets-cutover/{todo_api,done_page}.py back.
# OUTCOME: see the session README, "Ticket system".
set -euo pipefail
H=/home/user
R=$H/nuc-homelab
A=$H/archive/2026-12-01/tickets-cutover
HERE="$(cd "$(dirname "$0")" && pwd)"
[ -e "$R/tickets" ] && { echo "tickets/ exists already; nothing done"; exit 1; }
mkdir -p "$A"
cp -p "$R/TODO-ALL.md" "$R/TODO.md" "$R/QUESTIONS-OPEN.md" "$A/"
cp -p "$H/learning-src/todo_api.py" "$H/learning-src/done_page.py" "$A/"
cp -a "$R/todo-code" "$A/todo-code"
echo "backed up to $A"

python3 "$HERE/migrate.py" "$R/TODO-ALL.md" "$R/tickets"
mv "$R/migration-map.tsv" "$A/migration-map.tsv"       # the one-time record; not part of the new system

# suggested-code files follow their ticket's new name
n=0
while IFS=$'\t' read -r old new; do
  [ "$old" = old ] && continue
  if [ -f "$R/todo-code/$old.md" ] && [ ! -e "$R/todo-code/$new.md" ]; then
    git -C "$R" mv "todo-code/$old.md" "todo-code/$new.md" 2>/dev/null || mv "$R/todo-code/$old.md" "$R/todo-code/$new.md"
    n=$((n+1))
  fi
done < "$A/migration-map.tsv"
echo "todo-code files renamed: $n"

mkdir -p "$R/bin"
install -m 755 "$HERE/tickets.py" "$R/bin/tickets.py"
install -m 644 "$HERE/tickets_lib.py" "$R/bin/tickets_lib.py"
install -m 644 "$HERE/SNAPSHOT.md" "$R/tickets/SNAPSHOT.md"

git -C "$R" rm -q --cached TODO.md
rm -f "$R/TODO.md"
python3 "$R/bin/tickets.py" index
python3 "$R/bin/tickets.py" check | tail -1
git -C "$R" rm -q TODO-ALL.md QUESTIONS-OPEN.md

python3 "$HERE/patch_pages.py" "$HERE/page_block.py"
python3 -c "import ast,sys; [ast.parse(open(f).read()) for f in sys.argv[1:]]; print('pages parse ok')" \
  "$H/learning-src/todo_api.py" "$H/learning-src/done_page.py"

git -C "$R" add -A tickets TODO.md bin/tickets.py bin/tickets_lib.py todo-code
git -C "$R" commit -q -m "Ticket system: one file per ticket (P0-P3-CATEGORY-slug), index TODO.md, CLI bin/tickets.py

Jason 2026-12-01: redo the ticket system with Priority + Category + slug names and the fields Target Device/Env,
Affected Files, Reproduction Steps, Acceptance Criteria, Verification Gate, checklist. Folder + generated index,
8 categories (SEC DB API OPS UI NET BAK DOC), new names only. TODO-ALL.md, the old retired TODO.md and
QUESTIONS-OPEN.md retired (copies in ~/archive/2026-12-01/tickets-cutover/). /todo and /done read the tickets.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01U2CK8ssvWizpNMdumRdRWi"
git -C "$R" log --oneline -1
