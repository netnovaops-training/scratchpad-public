say(){ echo "$*"; }
# --- prune old docker dumps FIRST (2026-12-21, ticket P1-OPS-nuc-mnt-vault-full-12-21) ------------------
# WAS: old dumps were only removed at the END of this script. On 12-21 the SSD filled during the dump, the
# script never reached the end, so nothing was pruned and the next night started fuller (4 dumps of 85-93 GB).
# NOW: the same by-name rule runs before tonight's dump too, so a failed night cannot pile up extra days.
# The end-of-script retention below still runs (it also covers the photo history).
if [[ -d "$DOCKER_DEST" ]]; then
    precut="$(date -d "-$DOCKER_KEEP_DAYS days" +%Y-%m-%d)"
    for d in "$DOCKER_DEST"/20*; do
        [[ -d "$d" ]] || continue
        name="$(basename "$d")"
        [[ "$name" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || continue
        if [[ "$name" < "$precut" ]]; then
            say "pre-dump prune: removing $d (older than $DOCKER_KEEP_DAYS days)"
            rm -rf "$d"
        fi
    done
fi

