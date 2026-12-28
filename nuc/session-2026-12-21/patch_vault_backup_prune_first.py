"""patch_vault_backup_prune_first.py BEFORE AFTER - add a pre-dump prune of old docker dumps to vault-backup.

Ticket P1-OPS-nuc-mnt-vault-full-12-21 (2026-12-21). WAS: old dumps were only removed at the END of
/usr/local/sbin/vault-backup; on 12-21 the SSD filled during the dump, the end was never reached, and 4 dumps
(85-93 GB each) piled up. NOW: the same by-name rule also runs before tonight's dump.
Tested 12-21 on a scratch tree (see test_vault_prune.sh): 12-17/12-18 removed, 12-19/12-20 and non-date names kept.
"""
import sys

BLOCK = '''# --- prune old docker dumps FIRST (2026-12-21, ticket P1-OPS-nuc-mnt-vault-full-12-21) ------------------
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

'''
ANCHOR = 'mkdir -p "$DOCKER_DEST/$STAMP"\n'


def main() -> None:
    src, dst = sys.argv[1], sys.argv[2]
    s = open(src, newline="\n").read()
    assert s.count(ANCHOR) == 1, "anchor not found exactly once"
    assert "pre-dump prune" not in s, "already patched"
    s = s.replace(ANCHOR, BLOCK + ANCHOR)
    open(dst, "w", newline="\n").write(s)
    if len(sys.argv) > 3:  # write just the block, for the scratch-tree test
        open(sys.argv[3], "w", newline="\n").write('say(){ echo "$*"; }\n' + BLOCK)


if __name__ == "__main__":
    main()
