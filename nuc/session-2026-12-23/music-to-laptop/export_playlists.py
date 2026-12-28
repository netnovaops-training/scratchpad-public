"""Export Navidrome playlists as .m3u8 for the laptop copy of NAS Music/Library (12-23).

Reads a read-only snapshot of navidrome.db (DIR/navidrome.db). Writes DIR/playlists/<name>.m3u8 with
paths relative to Music\\Playlists (..\\Artist\\Album\\file), so they work wherever the Music folder is
(VLC, foobar2000, MusicBee, Windows Media Player). Only songs under Library/ (what is copied);
empty playlists are skipped. Order kept as in Navidrome.
"""
import pathlib, re, sqlite3, sys
d = pathlib.Path(sys.argv[1]); out = d / "playlists"; out.mkdir(exist_ok=True)
c = sqlite3.connect(d / "navidrome.db")
for pid, name in c.execute("select id, name from playlist order by name"):
    rows = c.execute("""select m.path, m.title, m.artist, m.duration from playlist_tracks t
                        join media_file m on m.id = t.media_file_id
                        where t.playlist_id = ? and m.missing = 0 and m.path like 'Library/%'
                        order by t.id""", (pid,)).fetchall()
    if not rows:
        continue
    safe = re.sub(r'[<>:"/\\|?*]', "-", name).strip(" .") or "playlist"
    lines = ["#EXTM3U"]
    for path, title, artist, dur in rows:
        lines.append(f"#EXTINF:{int(dur or 0)},{artist} - {title}")
        lines.append("..\\" + path[len("Library/"):].replace("/", "\\"))
    (out / f"{safe}.m3u8").write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    print(len(rows), safe)
