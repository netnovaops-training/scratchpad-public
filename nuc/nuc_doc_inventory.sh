#!/usr/bin/env bash
# nuc_doc_inventory.sh - T0936 step 1c (2026-11-24 autopilot). READ-ONLY inventory of document files on the NUC.
# For each root: every .pdf .doc .docx .odt .txt .md .epub file -> TSV row: sha256, bytes, mtime (UTC), root, path.
# Output: ~/nuc-homelab/audit/doc-gather/nuc-docs-<date>.tsv plus a .done line with counts.
# It never moves, writes into or deletes anything under the roots. Runs at low CPU/IO priority.
# Usage: nohup nice -n 19 ionice -c3 bash nuc_doc_inventory.sh ROOT [ROOT...] &
set -u
OUTDIR=/home/user/nuc-homelab/audit/doc-gather
STAMP=$(date +%Y%m%d)
OUT="$OUTDIR/nuc-docs-$STAMP.tsv"
mkdir -p "$OUTDIR"
printf 'sha256\tbytes\tmtime_utc\troot\tpath\n' > "$OUT.part"
for root in "$@"; do
  find "$root" -type f \( -iname '*.pdf' -o -iname '*.doc' -o -iname '*.docx' -o -iname '*.odt' \
       -o -iname '*.txt' -o -iname '*.md' -o -iname '*.epub' \) -print0 |
  while IFS= read -r -d '' f; do
    h=$(sha256sum -- "$f" 2>/dev/null | cut -d' ' -f1)
    [ -n "$h" ] || h=UNREADABLE
    printf '%s\t%s\t%s\t%s\t%s\n' "$h" "$(stat -c %s -- "$f")" "$(date -u -r "$f" +%FT%TZ)" "$root" "$f" >> "$OUT.part"
  done
done
mv "$OUT.part" "$OUT"
rows=$(($(wc -l < "$OUT") - 1)); uniq=$(tail -n +2 "$OUT" | cut -f1 | sort -u | wc -l)
echo "$(date '+%F %T') rows=$rows unique_sha=$uniq out=$OUT" > "$OUT.done"
