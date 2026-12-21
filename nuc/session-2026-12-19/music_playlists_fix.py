"""music_playlists_fix.py (2026-12-19): repair Navidrome playlists after the music moves.

Problem (measured 12-19): Navidrome listed 40,012 songs, 26,825 "missing" (moved into beets Library/ or
deleted with #recycle). Playlist "drum and bass" (4,675 entries) had 2,855 entries on missing songs. The 63
.m3u playlists all showed 0 songs: their lines are Windows paths (G:\\USER\\Music\\...) or files since gone.

What it does (run on the NUC; Navidrome trusts the NUC's X-Auth-Email header):
  1. Index every PRESENT song from a read-only snapshot of navidrome.db (DIR/navidrome.db).
     Several copies of one song -> the copy the duplicate pass will KEEP (FLAC, then bitrate, then a path
     without ".1"), so these playlists survive part 3.
  2. "drum and bass": each missing entry -> the present song with the same title + artist (+-3 s if both
     known). Order kept. Unmatched entries are listed, not guessed.
  3. Each .m3u under DIR/m3u (copied from the share): match by #EXTINF text and file name, both orders
     (Artist - Title / Title - Artist). Same-named files are merged (case-conflict copies). Creates or
     replaces a normal Navidrome playlist "<name>" (not file-synced, so a rescan never empties it again).
  4. --apply also deletes Navidrome's empty FILE-synced playlists (DB rows only; files untouched).
Writes DIR/report.json + DIR/unmatched-<playlist>.txt. Dry run by default.

python3 -I music_playlists_fix.py DIR [--apply] [--relink-only]
"""
import collections
import json
import pathlib
import re
import sqlite3
import sys
import unicodedata
import urllib.parse
import urllib.request

ND = "http://100.64.0.11:4533/rest/"
USER = "user1@example.com"
DIR = pathlib.Path(sys.argv[1])
APPLY = "--apply" in sys.argv
# nightly tidy: only re-point broken entries of normal playlists; never rebuild from .m3u, never delete playlists
RELINK_ONLY = "--relink-only" in sys.argv


def norm(s):
    """Loose key: lower, accents off, '&'->'and', drop feat./brackets noise and punctuation."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"\b(feat|ft|featuring)\b\.?.*?(?=[\(\[\-]|$)", " ", s)
    s = re.sub(r"\.(mp3|flac|m4a|wav|ogg|aac|wma)$", "", s)
    s = re.sub(r"^\d{1,3}[\s.\-_]+", "", s)           # leading track numbers
    s = re.sub(r"\(\s*(original mix|radio edit|album version)\s*\)", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def rank(r):
    """Higher = keep. Same rule as the duplicate pass: FLAC, bitrate, no '.1' copy, shorter path."""
    return (r["suffix"] == "flac", r["bit_rate"] or 0, not re.search(r"\.\d+\.\w+$", r["path"]), -len(r["path"]))


db = sqlite3.connect(f"file:{DIR / 'navidrome.db'}?mode=ro&immutable=1", uri=True)
db.row_factory = sqlite3.Row
present = [dict(r) for r in db.execute(
    "select id,title,artist,album_artist,duration,path,suffix,bit_rate from media_file where missing=0")]
by_ta = collections.defaultdict(list)
by_t = collections.defaultdict(list)
for r in present:
    t = norm(r["title"])
    for a in {norm(r["artist"]), norm(r["album_artist"])}:
        by_ta[(t, a)].append(r)
    by_t[t].append(r)
    stem = norm(pathlib.PurePosixPath(r["path"]).name)
    by_t[stem].append(r)


def best(cands, dur=None):
    if dur:
        near = [c for c in cands if not c["duration"] or abs(c["duration"] - dur) <= 3]
        cands = near or cands
    return max(cands, key=rank) if cands else None


def match(title, artist, dur=None, extra=()):
    """title+artist first; then 'Artist - Title' strings in either order; never title alone."""
    t, a = norm(title), norm(artist)
    if t and a and (t, a) in by_ta:
        return best(by_ta[(t, a)], dur)
    for s in extra:
        parts = [p for p in re.split(r"\s+-\s+", s) if p.strip()]
        if len(parts) >= 2:
            for x, y in ((parts[0], " - ".join(parts[1:])), (" - ".join(parts[1:]), parts[0]),
                         (parts[-1], " - ".join(parts[:-1])), (" - ".join(parts[:-1]), parts[-1])):
                k = (norm(y), norm(x))
                if k in by_ta:
                    return best(by_ta[k], dur)
    return None


def api(view, params, post=False):
    q = urllib.parse.urlencode([("v", "1.16.1"), ("c", "music-fix"), ("f", "json")] + params)
    url = ND + view + ".view"
    req = urllib.request.Request(url if post else url + "?" + q, data=q.encode() if post else None,
                                 headers={"X-Auth-Email": USER})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.load(r)["subsonic-response"]
    if d["status"] != "ok":
        raise RuntimeError(f"{view}: {d.get('error')}")
    return d


report = {"apply": APPLY, "playlists": []}
existing = {p["name"]: p for p in api("getPlaylists", [])["playlists"]["playlist"]}
app_ids = {r[0] for r in db.execute("select id from playlist where path='' or path is null")}

# 2) DB playlists that are not file-synced (drum and bass)
for p in db.execute("select id,name from playlist where path='' and (rules is null or rules='')"):
    rows = db.execute("select m.id,m.title,m.artist,m.duration,m.missing,m.path from playlist_tracks t "
                      "join media_file m on m.id=t.media_file_id where t.playlist_id=? order by t.id", (p["id"],)).fetchall()
    out, miss, fixed, dup = [], [], 0, 0
    seen = set()
    for r in rows:
        sid = r["id"]
        if r["missing"]:
            m = match(r["title"], r["artist"], r["duration"], (pathlib.PurePosixPath(r["path"]).stem,))
            if not m:
                miss.append(f"{r['artist']} - {r['title']}")
                continue
            sid, fixed = m["id"], fixed + 1
        if sid in seen:
            dup += 1
            continue
        seen.add(sid)
        out.append(sid)
    report["playlists"].append({"name": p["name"], "kind": "app", "entries": len(rows), "kept": len(out),
                                "relinked": fixed, "unmatched": len(miss), "dupes_dropped": dup})
    (DIR / f"unmatched-{p['name']}.txt").write_text("\n".join(miss))
    # Only touch it when something changed (12-19: updating unchanged "dnb" answered error 50).
    # Unmatched entries are only dropped on a manual run, never by the nightly relink.
    if APPLY and (fixed or dup or (miss and not RELINK_ONLY)):
        api("createPlaylist", [("playlistId", p["id"])] + [("songId", s) for s in out], post=True)

# 3) .m3u files -> normal playlists (same-named files merged)
groups = collections.defaultdict(list)
for f in ([] if RELINK_ONLY else sorted((DIR / "m3u").rglob("*.m3u*"))):
    groups[re.sub(r"\.m3u8?$", "", f.name)].append(f)
for name, files in sorted(groups.items()):
    out, miss, total = [], [], 0
    seen = set()
    for f in files:
        info, dur = None, None
        for ln in f.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            ln = ln.strip()
            if ln.startswith("#EXTINF"):
                info = ln.split(",", 1)[1] if "," in ln else ""
                mdur = re.match(r"#EXTINF:(-?\d+)", ln)
                dur = int(mdur.group(1)) if mdur and int(mdur.group(1)) > 0 else None
                continue
            if not ln or ln.startswith("#"):
                continue
            total += 1
            stem = re.split(r"[\\/]", ln)[-1]
            stem = re.sub(r"\.\w{2,4}$", "", stem)
            m = match("", "", dur if info else None, tuple(x for x in (info, stem) if x))
            if not m and stem:
                cands = by_t.get(norm(stem))
                m = best(cands, dur) if cands and len({norm(c["artist"]) for c in cands}) == 1 else None
            if not m:
                miss.append(info or stem)
            elif m["id"] not in seen:
                seen.add(m["id"])
                out.append(m["id"])
            info, dur = None, None
    pname = name if name not in ("Best",) else "Best (old iTunes)"
    report["playlists"].append({"name": pname, "kind": "m3u", "files": len(files), "entries": total,
                                "kept": len(out), "unmatched": len(miss)})
    (DIR / f"unmatched-{pname}.txt").write_text("\n".join(miss))
    if APPLY and out:
        # The API does not say which playlists are file-synced (read-only, error 50 on update);
        # the DB snapshot does. Only a plain app playlist of that name is updated; else a new one is made.
        old = existing.get(pname)
        if old and old["id"] in app_ids:
            api("createPlaylist", [("playlistId", old["id"])] + [("songId", s) for s in out], post=True)
        else:
            api("createPlaylist", [("name", pname)] + [("songId", s) for s in out], post=True)

# 4) empty file-synced playlists
dead = [] if RELINK_ONLY else [dict(r) for r in db.execute("select id,name from playlist where path!='' and sync=1")]
report["file_playlists_to_delete"] = len(dead)
if APPLY:
    for d in dead:
        api("deletePlaylist", [("id", d["id"])])

(DIR / "report.json").write_text(json.dumps(report, indent=1))
for p in report["playlists"]:
    print(p)
print("file-synced playlists", "deleted:" if APPLY else "to delete:", len(dead))
