#!/usr/bin/env bash
# sync_kitchen_art.sh - copy the kitchen's AI drawings to the NUC AI library (2026-12-17).
# Jason 12-17: "Can the kitchen steps be saved to ai-images and any ai generated artwork I make be saved there".
# Only AI pictures: recipe step drawings (photos/<id>/drawn-step-N.webp) and drawn food pictures (food-photos/*/drawn*).
# Internet photos stay out. Names flattened (<id>-drawn-step-N.webp) because every recipe folder reuses the same names.
# Incremental: only files newer than the last successful run (stamp file next to this script). The NUC builder
# (build_ai_art.py) turns ~/ai-art-src/<folder>/ into a set on /ai-art and in the gallery.
# Run: bash sync_kitchen_art.sh   (PC scheduled task "AI art kitchen sync", hourly)
set -euo pipefail
export MSYS_NO_PATHCONV=1
HERE="$(cd "$(dirname "$0")" && pwd)"
STAMP="$HERE/.kitchen-sync-stamp"
SINCE="1970-01-01"
[ -f "$STAMP" ] && SINCE="$(cat "$STAMP")"
NOW="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
for SET in steps:photos foods:food-photos; do
  name="${SET%%:*}"; dir="${SET#*:}"
  docker exec kitchen sh -c "cd /data/$dir && find . -type f -name 'drawn*' -newermt '$SINCE' | sed 's#^\./##' | tar cf - --transform 's#/#-#g' -T -" \
    | ssh server@100.64.0.10 "mkdir -p ~/ai-art-src/kitchen-$name && tar xf - -C ~/ai-art-src/kitchen-$name && ls ~/ai-art-src/kitchen-$name | wc -l | sed 's/^/kitchen-$name total: /'"
done
echo "$NOW" > "$STAMP"
