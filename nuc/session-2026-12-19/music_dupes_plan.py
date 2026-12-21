"""music_dupes_plan.py (2026-12-19): find duplicate songs in the beets library and pick the one to keep.

Read-only on library.db. Writes a plan TSV: keep_id, drop_id, reason, keep_path, drop_path.
A duplicate = same normalised title + artist, lengths within 10 s (album vs single rips differ by a few s of silence; bigger gaps = different versions, kept).
Keep rule (Jason 12-13/12-19): FLAC first, then higher bitrate, then a PC original over a YouTube upload,
then the copy WITHOUT a ".1"/".2" suffix, then the shorter path. Every drop is MOVED (not deleted) by
music_dupes_apply.sh into Music/Originals-archive/dupes-2026-12-19 (.ndignore, never #recycle).

python3 -I music_dupes_plan.py library.db plan.tsv
"""
import collections
import re
import sqlite3
import sys
import unicodedata


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


db = sqlite3.connect(f"file:{sys.argv[1]}?mode=ro&immutable=1", uri=True)
db.row_factory = sqlite3.Row
flex = collections.defaultdict(dict)
for r in db.execute("select entity_id, key, value from item_attributes"):
    flex[r[0]][r[1]] = r[2]
items = [dict(r) for r in db.execute("select id, title, artist, albumartist, length, bitrate, format, path, album_id from items")]
for it in items:
    it["path"] = it["path"].decode(errors="replace") if isinstance(it["path"], bytes) else it["path"]
    it["yt"] = flex[it["id"]].get("source", "") == "youtube" or "youtube" in (flex[it["id"]].get("comment", "") or "").lower()


def rank(it):
    # 12-19: FLAC bitrate varies with the music, so it never decides between two FLACs; a copy that
    # belongs to a beets album beats a loose single so albums stay whole.
    flac = it["format"] == "FLAC"
    return (flac, 0 if flac else (it["bitrate"] or 0), bool(it["album_id"]), not it["yt"],
            not re.search(r"\.\d+\.\w+$", it["path"]), -len(it["path"]))


groups = collections.defaultdict(list)
for it in items:
    if norm(it["title"]):
        groups[(norm(it["title"]), norm(it["artist"]))].append(it)

plan, versions = [], 0
for key, g in groups.items():
    if len(g) < 2:
        continue
    g.sort(key=lambda x: x["length"] or 0)
    clusters, cur = [], [g[0]]
    for it in g[1:]:
        if abs((it["length"] or 0) - (cur[0]["length"] or 0)) <= 10:
            cur.append(it)
        else:
            clusters.append(cur)
            cur = [it]
    clusters.append(cur)
    versions += len(clusters) > 1
    for c in clusters:
        if len(c) < 2:
            continue
        keep = max(c, key=rank)
        for d in c:
            if d is not keep:
                # 12-19 bug: paths differing only in case are ONE file on the NAS (SMB is case-insensitive);
                # moving the "copy" moved the keeper's file too (46 songs had to be fetched back from #recycle)
                if d["path"].casefold() == keep["path"].casefold():
                    plan.append((keep["id"], d["id"], "same-file", keep["path"], d["path"]))
                    continue
                why = ("flac" if keep["format"] == "FLAC" and d["format"] != "FLAC" else
                       "bitrate" if keep["format"] != "FLAC" and (keep["bitrate"] or 0) > (d["bitrate"] or 0) else
                       "album-copy" if keep["album_id"] and not d["album_id"] else
                       "pc-over-youtube" if d["yt"] and not keep["yt"] else
                       "numbered-copy" if re.search(r"\.\d+\.\w+$", d["path"]) else "path")
                plan.append((keep["id"], d["id"], why, keep["path"], d["path"]))

with open(sys.argv[2], "w") as f:
    for row in plan:
        f.write("\t".join(map(str, row)) + "\n")
print("items", len(items), "| drops", len(plan), "| keepers", len({p[0] for p in plan}),
      "| groups with real different versions kept", versions)
print("reasons", collections.Counter(p[2] for p in plan).most_common())
for p in plan[:5]:
    print("  keep", p[3][-70:], "\n  drop", p[4][-70:], p[2])
