"""Build the /yt song list: YouTube Music library songs Jason does NOT already own (2026-12-17).

Jason: "Give me a list of songs instead under /yt ... That are unique and I'll add them".
Inputs: data/songs.csv (Google Takeout "music library songs.csv", 1,361 rows) and data/owned.csv
(title, artist, album_artist, album, path from Navidrome's media_file, read-only).
A song counts as owned when its normalized title matches an owned title AND one of its artists
appears in that owned file's artist/album artist. Remix/edit/version words stay in the title
(a remix is a different track); feat/official/remaster/explicit noise is dropped.
Output: data/yt.json  [{id, title, album, artists}]  plus a count line.
"""
import csv, json, pathlib, re, sys, unicodedata

HERE = pathlib.Path(__file__).parent / "data"
NOISE = re.compile(r"[\(\[][^\)\]]*\b(feat|ft|with|official|video|audio|lyric|lyrics|remaster(ed)?|explicit|clean|"
                   r"visuali[sz]er|hd|hq|4k|mv)\b[^\)\]]*[\)\]]", re.I)
TAIL = re.compile(r"\s+-\s+(\d{4}\s+)?remaster(ed)?.*$|\s+(feat|ft)\.?\s.*$", re.I)


def norm(s: str) -> str:
    """Lowercase ASCII words only, so 'Señorita (Official Video)' == 'senorita'."""
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = TAIL.sub("", NOISE.sub("", s))
    s = re.sub(r"&", " and ", s.lower())
    return " ".join(re.findall(r"[a-z0-9]+", s))


def artist_words(*names: str) -> set:
    """Each artist split on & , feat x / ; into normalized names."""
    out = set()
    for n in names:
        for part in re.split(r"\s*(?:&|,|;|/|\bx\b|\bfeat\.?|\bft\.?|\band\b|\bvs\.?)\s*", n or "", flags=re.I):
            p = norm(part)
            if p:
                out.add(p)
    return out


def main() -> None:
    owned: dict[str, list[set]] = {}
    with open(HERE / "owned.csv", newline="", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            if len(row) < 5:
                continue
            title, artist, aartist, _album, _path = row[:5]
            owned.setdefault(norm(title), []).append(artist_words(artist, aartist))

    seen_ids, seen_keys, keep, have = set(), set(), [], 0
    with open(HERE / "songs.csv", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            vid = r["Video ID"].strip()
            artists = [r[k].strip() for k in r if k.startswith("Artist Name") and r[k].strip()]
            t = norm(r["Song Title"])
            a = artist_words(*artists)
            key = (t, frozenset(a))
            if vid in seen_ids or key in seen_keys:
                continue
            seen_ids.add(vid); seen_keys.add(key)
            if any(a & o or not a for o in owned.get(t, [])):
                have += 1
                continue
            keep.append({"id": vid, "title": r["Song Title"].strip(), "album": r["Album Title"].strip(),
                         "artists": artists})
    keep.sort(key=lambda s: ((s["artists"] or [""])[0].lower(), s["title"].lower()))
    (HERE / "yt.json").write_text(json.dumps(keep, ensure_ascii=False, indent=0), encoding="utf-8")
    print(f"rows unique={len(seen_ids)} already-owned={have} to-add={len(keep)}", file=sys.stderr)


if __name__ == "__main__":
    main()
