#!/bin/bash
# Loads the top folders of ~/documents/jason/All-Documents into Paperless (tag = folder name:
# PDF, Word, Text, Markdown, Projects, Budget). Files Paperless already has are skipped by title,
# so this is safe to run every night.
#
# CHANGED 2026-11-12: the source was ~/paperless-feed/pc-documents/*/ (copies made on the PC by
# collect_documents.py). The PC now syncs its single All-Documents folder here instead, with no
# second copy (scripts/sync_documents.py). Previous version: ~/load_all.sh.bak-20261112.
# CHANGED 2026-11-12 (later): Jason: "small doc and pdf into paperless and ebooks into the library".
#   Books/ is skipped (Kavita reads it through its /books/jason mount); pdf/docx over 25 MB are
#   skipped by paperless_load.py. --people: each upload gets its person tag (Jason/Casey/Mom), and
#   personal ones go up with the admin token as "private" (owner Jason only) so Hermes's account
#   never sees them; paperless_people.py then re-checks every document and prints PASS/FAIL.
#   Slides/ and Spreadsheets/ hold no types paperless_load.py sends, so they are skipped too.
#   Previous version: ~/load_all.sh.bak-20261112b.
# RESTORED 2026-12-09 (afk g): lost in the 11-15 home wipe (sync.log: loader exit 127 every night 11-16..12-09).
#   Rebuilt word for word from the 11-12 session that wrote it (last Write + its 3 later Edits), plus
#   PAPERLESS_BASE: since T1115 Paperless answers only on localhost (the old 192.168.1.86 default fails).
# 2026-12-09 (Jason): Robin/, Family/, Casey/ load as private (paperless_people.PRIVATE), admin-owned from upload.
export PATH=$HOME/.local/bin:$PATH PROTON_PASS_KEY_PROVIDER=fs
export PAPERLESS_BASE="${PAPERLESS_BASE:-http://localhost:8000/paperless}"
for d in "$HOME"/documents/jason/All-Documents/*/; do
  # Photos, Software and Games, Other Files came from ai-stack\temp (2026-11-12): not documents.
  case "$(basename "$d")" in Books|Slides|Spreadsheets|Photos|"Software and Games"|"Other Files") continue ;; esac
  python3 "$HOME/paperless_load.py" "$d" "$(basename "$d")" --people
done
python3 "$HOME/paperless_people.py"
