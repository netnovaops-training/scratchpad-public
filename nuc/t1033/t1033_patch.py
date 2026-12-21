#!/usr/bin/env python3
"""t1033_patch.py (T1033 part B9, 2026-11-27 autopilot): album link pruning keeps live views and drops index files.

Usage: python3 t1033_patch.py <abyss folder>   (patches album.py + test_album.py there; idempotent)
Before: when an album had MAX_GRANTS rows, the oldest row that was not _live() was dropped. A once link that is
being viewed right now is not _live() (opened_at is set) but still has a session, so pruning could cut a view in
progress. The dropped row's index file (GRANT_IX/<sha of token>) stayed on disk forever: the sweep only cleans
index files of rows it can still see.
After: prune only ended rows with no session; drop their index file too; if every ended row is still being viewed,
answer 429 (sessions end within SESSION_TTL, 30 min). Tests added to test_album.py.
OUTCOME: see the T1033 Review line in TODO-ALL.md for the sandbox run result.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

OLD = '''        while len(a["grants"]) >= MAX_GRANTS:                  # drop the oldest ENDED row (live ones stay)
            old = next(g for g in a["grants"] if not _live(g, now))
            a["grants"].remove(old)
'''
NEW = '''        # T1033 B9 (2026-11-27): drop the oldest ENDED row with no view in progress, and its index file. Before,
        # a once link being viewed (opened_at set, session live) counted as ended and could be cut mid-view, and
        # the dropped row's index file stayed forever (the sweep only sees rows still in the album).
        while len(a["grants"]) >= MAX_GRANTS:
            old = next((g for g in a["grants"] if not _live(g, now) and not g.get("session")), None)
            if old is None:
                return _err(429, "Older links are still being viewed. Try again in a few minutes.")
            a["grants"].remove(old)
            _ix_drop(old.get("th") or "")
'''

TEST_ANCHOR = "    # ------------------------------------------------ delete album: every link dies\n"
TEST = '''    # ------------------------------------------------ T1033 B9: pruning keeps live views, drops index files
    keep_max = album.MAX_GRANTS
    album.MAX_GRANTS = 3
    try:
        _, paid, pkey, _ = new_album(c, "Prune album")
        add_item(c, paid, pkey, b"prune-bytes", b"image/png", "image")
        r1, pg1, pk1, _ = new_grant(c, paid, pkey, "viewer", "once")
        r2, pg2, _, _ = new_grant(c, paid, pkey, "revoked", "open")
        r3, _, _, _ = new_grant(c, paid, pkey, "still live", "open")
        pt1, pt2 = r1.json()["token"], r2.json()["token"]
        st, pj, _ = view(c, pt1, pk1)                       # once link: view in progress (session live)
        c.post("/api/album/%s/grants/%s/revoke" % (paid, pg2), headers=ADMIN_H)
        ix2 = os.path.join(album.GRANT_IX, album._sha(pt2))
        # Revoke already drops its own index file; an "until" row that expired keeps it until the sweep. Put it
        # back to stand for that case (the prune must drop it, or it is orphaned for good).
        album._ix_write(album._sha(pt2), paid, pg2)
        check("B9 setup: view open, ended row has its index file", st == 200 and os.path.exists(ix2), str(st))
        r4, _, _, _ = new_grant(c, paid, pkey, "fourth", "open")
        gids = [g["id"] for g in album.read_album(paid)["grants"]]
        check("B9: 4th link at MAX 3 -> 201, revoked row pruned, viewing row kept",
              r4.status_code == 201 and pg2 not in gids and pg1 in gids, str(r4.status_code))
        check("B9: pruned row's index file is gone", not os.path.exists(ix2))
        r5, _, _, _ = new_grant(c, paid, pkey, "fifth", "open")
        check("B9: only a viewing row is ended -> 429, nothing cut", r5.status_code == 429
              and pg1 in [g["id"] for g in album.read_album(paid)["grants"]], str(r5.status_code))
    finally:
        album.MAX_GRANTS = keep_max

'''


def main() -> int:
    """Apply both edits once; report what changed."""
    ap = root / "album.py"
    s = ap.read_text(encoding="utf-8")
    if "T1033 B9" in s:
        print("album.py: already patched")
    elif OLD in s:
        ap.write_text(s.replace(OLD, NEW, 1), encoding="utf-8")
        print("album.py: patched")
    else:
        print("album.py: anchor NOT found, nothing changed")
        return 1
    tp = root / "test_album.py"
    t = tp.read_text(encoding="utf-8")
    if "T1033 B9" in t:
        print("test_album.py: already patched")
    elif TEST_ANCHOR in t:
        tp.write_text(t.replace(TEST_ANCHOR, TEST + TEST_ANCHOR, 1), encoding="utf-8")
        print("test_album.py: patched")
    else:
        print("test_album.py: anchor NOT found")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
