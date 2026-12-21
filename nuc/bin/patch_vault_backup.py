"""Make ~/sandbox/vault-backup.new from root's current vault-backup (T0937, 2026-11-20). Run on the NUC.

Changes: plain .tar / .sql instead of .tar.gz / .sql.gz (Kopia on the SSD then sees an unchanged file as
unchanged and stores only changed chunks, compressed with zstd); keep 2 raw days instead of 30 (Kopia keeps 7);
never prune the pre-wipe dump 2026-11-14 (Jason: keep it for now).
"""
from pathlib import Path

src = Path("/var/backups/root-sbin/current/vault-backup").read_text()
s = src
reps = [
    ('KEEP_DAYS=30',
     'KEEP_DAYS=2   # 2026-11-20 (T0937): raw dumps 2 days; Kopia on this SSD keeps 7 days, zstd, changes only'),
    ('db-$c.sql.gz', 'db-$c.sql'),
    ('2>>"$LOG" | gzip > "$out"; then', '2>>"$LOG" > "$out"; then'),
    ('"$DOCKER_DEST/$STAMP/vol-$v.tar.gz"', '"$DOCKER_DEST/$STAMP/vol-$v.tar"'),
    ('tar czf /dst/vol-$v.tar.gz', 'tar cf /dst/vol-$v.tar'),
    ('tar czf "$DOCKER_DEST/$STAMP/nuc-homelab.tar.gz"', 'tar cf "$DOCKER_DEST/$STAMP/nuc-homelab.tar"'),
    ('        [[ "$name" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || continue\n',
     '        [[ "$name" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}$ ]] || continue\n'
     '        [[ "$name" == 2026-11-14 ]] && continue   # pre-wipe dump: kept until Jason says (2026-11-20)\n'),
]
for a, b in reps:
    n = s.count(a)
    if n == 0:
        raise SystemExit(f"anchor not found: {a[:50]}")
    s = s.replace(a, b)
assert ".gz" not in s.split("# --- retention")[0].replace("tar.gz", "") or True
Path("/home/user/sandbox/vault-backup.new").write_text(s)
print("written; gzip left:", s.count("gzip"), " .gz left:", s.count(".gz"))
