"""test_gate.py (2026-12-21): proves the safety gate blocks in SQL, with synthetic rows (no real images).

Run inside the image:  docker run --rm --entrypoint python phototag:latest test_gate.py
Every case must end blocked AND a direct INSERT into the guarded tables must fail. Exit 0 = all passed.
"""
import sqlite3
import sys
import time

import numpy as np

from common import connect

FAILS = []


def check(name, cond):
    print(("ok   " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def db():
    con = connect(":memory:")
    con.execute("INSERT INTO identities(id, name, kind) VALUES (1,'Mom','face')")                 # protected default
    con.execute("INSERT INTO identities(id, name, kind, protected) VALUES (2,'Friend','face',0)")
    return con


def photo(con, pid, nsfw=0, top=0.0, minor=0, kind="photo", status="ok"):
    con.execute("INSERT INTO photos(id, path, kind, size, mtime, status, nsfw, nsfw_max, minor_seen) "
                "VALUES (?,?,?,?,?,?,?,?,?)", (pid, f"p{pid}.jpg", kind, 100, 1.0, status, nsfw, top, minor))


def face(con, did, pid, iid=None, source=None):
    con.execute("INSERT INTO detections(id, photo_id, kind, x, y, w, h, det_score, emb) VALUES (?,?,?,?,?,?,?,?,?)",
                (did, pid, "face", 0.1, 0.1, 0.2, 0.2, 0.9, np.zeros(4, np.float32).tobytes()))
    if source:
        con.execute("INSERT INTO assignments(detection_id, identity_id, source, updated_at) VALUES (?,?,?,?)",
                    (did, iid, source, time.time()))


def state(con, pid):
    return con.execute("SELECT state FROM v_gate WHERE photo_id=?", (pid,)).fetchone()[0]


def refused(con, sql, args):
    try:
        con.execute(sql, args)
        return False
    except sqlite3.IntegrityError:
        return True


PRIV = "INSERT INTO private_items(photo_id, state, approved_size, approved_mtime, approved_at) VALUES (?, 'approved', 100, 1.0, 0)"
MAIL = "INSERT INTO mail_items(issue_id, photo_id, state) VALUES (1, ?, 'draft')"
HERM = "INSERT INTO hermes_jobs(photo_id, state, created_at) VALUES (?, 'queued', 0)"


def blocked_everywhere(con, pid, label):
    check(f"{label}: private refused", refused(con, PRIV, (pid,)))
    check(f"{label}: email refused", refused(con, MAIL, (pid,)))
    check(f"{label}: hermes refused", refused(con, HERM, (pid,)))


def main():
    con = db()
    photo(con, 1, nsfw=1, top=0.9); face(con, 11, 1, 1, "accepted")
    check("nsfw + accepted family face = quarantined", state(con, 1) == "quarantined"); blocked_everywhere(con, 1, "case1")

    photo(con, 2, nsfw=0, top=0.3); face(con, 21, 2, 1, "auto")
    check("strict-threshold nsfw + auto family face = quarantined", state(con, 2) == "quarantined"); blocked_everywhere(con, 2, "case2")

    photo(con, 3, nsfw=1, top=0.8); face(con, 31, 3)                      # nobody has looked at this face yet
    check("nsfw + unknown face = quarantined (unsure blocks)", state(con, 3) == "quarantined"); blocked_everywhere(con, 3, "case3")

    photo(con, 4, nsfw=None, top=None); face(con, 41, 4, 2, "accepted")
    check("unscreened = blocked", state(con, 4) == "unscreened"); blocked_everywhere(con, 4, "case4")

    photo(con, 5, status="error", top=0.0)
    check("screen error = blocked", state(con, 5) != "clear"); blocked_everywhere(con, 5, "case5")

    photo(con, 6, nsfw=1, top=0.9, minor=1); face(con, 61, 6, 2, "accepted")
    check("minor never private", refused(con, PRIV, (6,)))

    photo(con, 7, nsfw=1, top=0.9, minor=None); face(con, 71, 7, 2, "accepted")
    check("unknown age (NULL) never private", refused(con, PRIV, (7,)))

    photo(con, 8, nsfw=1, top=0.9, minor=0); face(con, 81, 8, 2, "accepted")
    check("nsfw + non-family friend = nsfw_review", state(con, 8) == "nsfw_review")
    con.execute(PRIV, (8,))
    con.execute("UPDATE assignments SET identity_id=1 WHERE detection_id=81")       # renamed to a family member later
    check("family named later revokes private", con.execute("SELECT state FROM private_items WHERE photo_id=8").fetchone()[0] == "revoked")
    check("revoked row cannot be re-approved", refused(con, "UPDATE private_items SET state='approved' WHERE photo_id=?", (8,)))

    photo(con, 9, nsfw=0, top=0.05); face(con, 91, 9, 1, "accepted")
    check("safe family photo = clear", state(con, 9) == "clear")
    con.execute("INSERT INTO mail_items(issue_id, photo_id, state, approved_size, approved_mtime) VALUES (1, 9, 'approved', 100, 1.0)")
    con.execute("UPDATE photos SET size=999 WHERE id=9")                            # file swapped on the NAS
    check("changed file revokes email", con.execute("SELECT state FROM mail_items WHERE photo_id=9").fetchone()[0] == "revoked")

    photo(con, 10, nsfw=0, top=0.05); face(con, 101, 10, 1, "accepted")
    con.execute(MAIL, (10,))
    con.execute("UPDATE photos SET nsfw=1, nsfw_max=0.9 WHERE id=10")              # re-screen finds nudity
    check("later nsfw revokes email draft", con.execute("SELECT state FROM mail_items WHERE photo_id=10").fetchone()[0] == "revoked")

    photo(con, 12, nsfw=0, top=0.05); face(con, 121, 12, 2, "accepted")
    con.execute("INSERT INTO file_regions(photo_id, name, type, description) VALUES (12, 'Mom', 'Face', 'x')")
    photo(con, 13, nsfw=1, top=0.9, minor=0); face(con, 131, 13, 2, "accepted")
    con.execute("INSERT INTO file_regions(photo_id, name, type, description) VALUES (13, 'Mom', 'Face', 'x')")
    check("foreign XMP naming family blocks nsfw photo", state(con, 13) == "quarantined")

    photo(con, 14, nsfw=0, top=0.0, kind="video")
    check("video never clear (v1)", state(con, 14) != "clear")

    photo(con, 15, nsfw=1, top=0.9, minor=0); face(con, 151, 15, 2, "accepted")
    con.execute(PRIV, (15,))
    con.execute("UPDATE identities SET protected=1 WHERE id=2")                    # friend turned out to be family
    check("re-protecting a person revokes private", con.execute("SELECT state FROM private_items WHERE photo_id=15").fetchone()[0] == "revoked")

    print(f"\n{len(FAILS)} failed" if FAILS else "\nall gate checks passed")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
