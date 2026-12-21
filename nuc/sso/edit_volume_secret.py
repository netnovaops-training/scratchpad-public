#!/usr/bin/env python3
"""edit_volume_secret.py - swap one OIDC client secret inside an app's own store (2026-11-24).

Runs INSIDE a throwaway python:3.12-slim container that mounts the app's volume at /v and
the archived old env at /old.env (read-only). In-place edit, so file owner and mode stay.
The new value comes from env NEW (passed by name with `-e NEW`, value from `pass run`),
never from argv. Prints counts only.

  kind=text  path  : replace old with new in a text file (appsettings.json, SSO-Auth.xml)
  kind=sqlite path table keycol keyval valcol : replace inside one row's text column

Each target must contain the old value exactly once, or nothing is written.
Used 2026-11-24 for Kavita (appsettings.json + kavita.db ServerSetting Key 40),
Jellyfin (plugins/configurations/SSO-Auth.xml) and Audiobookshelf (absdatabase.sqlite).
"""
import json
import os
import sqlite3
import sys


def old_secret(cid):
    if os.environ.get("OLD"):  # PC runs pass the old value by env name too (no old.env on the PC)
        return os.environ["OLD"].strip()
    env = dict(l.split("=", 1) for l in open("/old.env").read().splitlines()
               if "=" in l and not l.lstrip().startswith("#"))
    return [c["secret"] for c in json.loads(env["OIDC_CLIENTS"]) if c["id"] == cid][0]


def main():
    cid, kind, path = sys.argv[1], sys.argv[2], sys.argv[3]
    old, new = old_secret(cid), os.environ["NEW"].strip()
    if len(new) < 32:
        sys.exit("NEW missing or short; nothing written")
    if kind == "text":
        t = open(path, encoding="utf-8").read()
        n = t.count(old)
        if n != 1:
            sys.exit(f"{path}: old found {n} times, expected 1; nothing written")
        with open(path, "r+", encoding="utf-8") as f:
            f.seek(0)
            f.write(t.replace(old, new))
            f.truncate()
        print(f"{cid} {path}: replaced 1, old now {open(path).read().count(old)}, new {open(path).read().count(new)}")
    elif kind == "sqlite":
        table, keycol, keyval, valcol = sys.argv[4:8]
        db = sqlite3.connect(path)
        q = f'SELECT count(*) FROM "{table}" WHERE "{keycol}" = ? AND instr("{valcol}", ?) > 0'
        n = db.execute(q, (keyval, old)).fetchone()[0]
        if n != 1:
            sys.exit(f"{path}: matching rows {n}, expected 1; nothing written")
        db.execute(f'UPDATE "{table}" SET "{valcol}" = replace("{valcol}", ?, ?) WHERE "{keycol}" = ?',
                   (old, new, keyval))
        db.commit()
        o = db.execute(f'SELECT count(*) FROM "{table}" WHERE instr("{valcol}", ?) > 0', (old,)).fetchone()[0]
        w = db.execute(q, (keyval, new)).fetchone()[0]
        db.close()
        print(f"{cid} {path}: row updated, rows with old {o}, rows with new {w}")
    else:
        sys.exit("unknown kind")


if __name__ == "__main__":
    main()
