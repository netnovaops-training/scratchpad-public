"""2026-12-17 Jason: "Don't download yt song" / "Give me a list of songs instead under /yt".
Song links (mp3) are no longer sent to MeTube; they are appended to /srv/yt/wanted.jsonl (the /yt list).
Videos (mp4, private) still go to MeTube."""
import pathlib, sys
root = pathlib.Path(sys.argv[1])
lr = root / "link_route.py"; s = lr.read_text()
anchor = "async def send_to_metube("
assert "def add_song(" not in s and s.count(anchor) == 1
s = s.replace(anchor, '''YT_LIST = os.environ.get("YT_LIST", "/srv/yt/wanted.jsonl")


def add_song(url: str, title: str, email: str) -> dict:
    """2026-12-17 (Jason: "Don't download yt song", list under /yt instead): save a song link, never download.

    One JSON line per link in YT_LIST; the /yt page reads it. Same link twice = kept once.
    """
    import json, time
    p = pathlib.Path(YT_LIST)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists() and any(json.loads(l).get("url") == url for l in p.read_text().splitlines() if l.strip()):
        return {"name": url, "status": "kept", "why": "this song is already on your song list (/yt)"}
    with p.open("a") as f:
        f.write(json.dumps({"url": url, "title": title or "", "by": email, "at": int(time.time())}) + "\\n")
    return {"name": url, "status": "ok", "why": "songs are not downloaded; added to your song list (/yt)"}


''' + anchor, 1)
if "\nimport pathlib" not in s:
    s = s.replace("\nimport os", "\nimport os\nimport pathlib", 1)
lr.write_text(s)

sh = root / "share.py"; t = sh.read_text()
old = "                else:\n                    row = await link_route.send_to_metube(safe, fmt, private=priv)"
assert t.count(old) == 1
t = t.replace(old, "                elif fmt == \"mp3\":   # 2026-12-17 Jason: songs go on the /yt list, never downloaded\n"
              "                    row = link_route.add_song(safe, title, email)\n" + old.replace("                else:\n", "                else:\n", 1), 1)
sh.write_text(t)
print("ok")
