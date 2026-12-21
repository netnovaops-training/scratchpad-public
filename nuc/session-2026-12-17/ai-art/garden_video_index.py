"""garden_video_index.py - the players page inside ai-art/web/garden-video/ (2026-12-17).
Pairs <stem>-h265.mp4 with <stem>-h264.mp4 in one player: H.265 first, H.264 fallback (no blank players).
Run on the NUC after new clips: python3 garden_video_index.py
"""
import html
import pathlib

d = pathlib.Path("/mnt/vault/media/ai-art/web/garden-video")
stems = sorted({f.name[:-9] for f in d.glob("*-h26[45].mp4")})
cards = ""
for st in stems:
    src = "".join(f'<source src="{html.escape(st)}-{c}.mp4" type="{t}">'
                  for c, t in (("h265", "video/mp4; codecs=&quot;hvc1&quot;"), ("h264", "video/mp4"))
                  if (d / f"{st}-{c}.mp4").exists())
    kb = (d / f"{st}-h265.mp4").stat().st_size // 1024 if (d / f"{st}-h265.mp4").exists() else 0
    cards += (f'<figure><video controls loop muted playsinline preload="metadata">{src}</video>'
              f'<figcaption>{html.escape(st)} (H.265 {kb} KB)</figcaption></figure>')
(d / "index.html").write_text(f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<title>Garden video previews</title>
<style>:root{{color-scheme:light dark;font:16px/1.4 system-ui,sans-serif}}body{{margin:1rem}}
main{{display:grid;gap:1rem;grid-template-columns:repeat(auto-fill,minmax(min(100%,24rem),1fr))}}
video{{width:100%;border-radius:.5rem;background:#000}}figure{{margin:0}}figcaption{{opacity:.75;font-size:.9rem}}</style>
<h1>Garden video previews</h1>
<p>Animated garden tests. Plays H.265 where the device supports it, H.264 otherwise. <a href="../">All AI art</a></p>
<main>{cards}</main></html>""")
print("index:", len(stems), "videos")
