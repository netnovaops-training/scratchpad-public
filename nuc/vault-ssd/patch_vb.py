"""Make vault-backup.sh.new2 = pending vault-backup.sh.new + skip Jellyfin Live TV guide art in the jellyfin_config tar.

Ticket P1-BAK-vault-ssd-free-space-falling-fast (2026-12-19 autopilot). Reads ~/nuc-homelab/vault/vault-backup.sh.new
(the still-uninstalled P2-BAK-vault-backup-root-leftovers patch) and never touches it or the live root script.
"""
import sys

src, dst = sys.argv[1], sys.argv[2]
s = open(src).read()

old = '''    out="$DOCKER_DEST/$STAMP/vol-$v.tar"
    # A throwaway container that can see the volume; the host cannot reliably
    # reach volume contents itself.
    docker run --rm -v "$v":/src:ro -v "$DOCKER_DEST/$STAMP":/dst alpine \\
        sh -c "tar cf /dst/vol-$v.tar -C /src . 2>/dev/null" 2>>"$LOG" \\'''

new = '''    out="$DOCKER_DEST/$STAMP/vol-$v.tar"
    # SKIP RE-DOWNLOADABLE GUIDE ART (2026-12-19, ticket P1-BAK-vault-ssd-free-space-falling-fast). Jellyfin keeps
    # a poster folder per Live TV guide program under metadata/livetv and never trims it: 51 of the 51 GB volume on
    # 12-19, 63,378 program folders, 255 copies of the SAME 12.3 MB image, +2.4 GB a day. This tar was 46 GB every
    # night (3 copies on the SSD) and Kopia stored the changed part again each night (repo 378 GB, +18-35 GB/day),
    # so free space fell 309 GB -> 168 GB in 5 days. Jellyfin re-fetches guide art by itself; the library posters
    # (metadata/library, People, ...) and the database are still archived.
    # Tested 12-19 in a throwaway alpine container: busybox tar `--exclude=./metadata/livetv` before -C dropped
    # metadata/livetv and kept metadata/library and data/ (the path starts with ./ because the tar is of ".").
    excl=""
    case "$v" in
        nuc-homelab_jellyfin_config) excl="--exclude=./metadata/livetv"; say "archiving $v without metadata/livetv (guide art)" ;;
    esac
    # A throwaway container that can see the volume; the host cannot reliably
    # reach volume contents itself.
    docker run --rm -v "$v":/src:ro -v "$DOCKER_DEST/$STAMP":/dst alpine \\
        sh -c "tar cf /dst/vol-$v.tar $excl -C /src . 2>/dev/null" 2>>"$LOG" \\'''

assert s.count(old) == 1, "anchor not found exactly once"
open(dst, "w").write(s.replace(old, new))
print("written", dst)
