#!/usr/bin/env python3
"""music_versions_move.py - turn the versions review list into a NAS move script (12-11, Jason: "Yes" = move all 18,106).
Input: versions.tsv from music_versions_plan.py (action, group, suffix, kbps, MB, path under /volume1/Music).
Only "move" rows move, never anything in Jason's Music or #recycle. Target: Music/#recycle/versions-2026-12-11/<path>
(an empty .ndignore there keeps Navidrome out). Writes music-versions-undo.tsv (held, original, kept-path-of-group).
Usage on the NUC: python3 music_versions_move.py versions.tsv > move-versions.sh"""
import collections, os, shlex, sys

ROOT, HOLD = "/volume1/Music", "/volume1/Music/#recycle/versions-2026-12-11"
rows = [l.rstrip("\n").split("\t") for l in open(sys.argv[1], encoding="utf-8", errors="surrogateescape")][1:]
keeper = {}
for act, g, *_rest, p in rows:
    if act in ("keep", "upgrade") and g not in keeper:
        keeper[g] = p
out = ["set -u", "n=0", f"mkdir -p {shlex.quote(HOLD)} && touch {shlex.quote(HOLD + '/.ndignore')}"]
undo, gb = [], 0.0
for act, g, suffix, kbps, mb, p in rows:
    if act != "move" or p.startswith(("Jason's Music/", "#recycle/")):
        continue
    a, b = f"{ROOT}/{p}", f"{HOLD}/{p}"
    out.append(f"mkdir -p {shlex.quote(os.path.dirname(b))}")
    out.append(f"[ -f {shlex.quote(a)} ] && [ ! -e {shlex.quote(b)} ] && mv -n {shlex.quote(a)} {shlex.quote(b)} && n=$((n+1))")
    undo.append(f"{b}\t{a}\tkept={keeper.get(g, '?')}")
    gb += float(mb) / 1e3
out.append('echo "moved $n"')
with open("music-versions-undo.tsv", "w", encoding="utf-8", errors="surrogateescape") as fh:
    fh.write("\n".join(undo) + "\n")
print("\n".join(out))
print(f"to move: {len(undo)} files, {gb:.1f} GB", file=sys.stderr)
