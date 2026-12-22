"""gen_icons_bh.py - Novashare icon + favicon from the raytraced black-hole video (2026-12-21).

Jason 12-21: "update the favicon too", picked "New black hole". Takes one frame of blackhole-360x360.mp4 (the clip
the Drop page mark and /sending play), tints it purple like the page CSS (hue-rotate(-120deg) saturate(1.15), done
here by ffmpeg's hue filter), fades the edge (the page's radial mask, 80%) and centres it on the theme colour
#07050d. The disk fills ~80% so Android's maskable crop keeps it whole.
Writes icons_png_horizon.py (ICON_SVG, ICON_192, ICON_512 - same names share.py reads) and preview PNGs.
Usage: python gen_icons_bh.py <blackhole-360x360.mp4> <out_dir>
"""
import base64
import io
import pathlib
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

src, out = sys.argv[1], pathlib.Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
frame = out / "frame.png"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "2", "-i", src, "-frames:v", "1",
                "-vf", "hue=h=-120:s=1.15", str(frame)], check=True)
disk = Image.open(frame).convert("RGB")


def icon(size):
    big = size * 4
    img = Image.new("RGB", (big, big), "#07050d")
    d = int(big * 0.80)
    clip = disk.resize((d, d), Image.LANCZOS)
    mask = Image.new("L", (d, d), 0)
    ImageDraw.Draw(mask).ellipse((d * 0.06, d * 0.06, d * 0.94, d * 0.94), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(d * 0.05))
    img.paste(clip, ((big - d) // 2, (big - d) // 2), mask)
    return img.resize((size, size), Image.LANCZOS)


pngs = {}
for size in (32, 192, 512):
    buf = io.BytesIO()
    icon(size).save(buf, "PNG", optimize=True)
    pngs[size] = buf.getvalue()
    (out / f"icon-{size}.png").write_bytes(pngs[size])

b192 = base64.b64encode(pngs[192]).decode()
svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 192 192">'
       f'<image width="192" height="192" href="data:image/png;base64,{b192}"/></svg>')
(out / "icons_png_horizon.py").write_text(
    '"""icons_png_horizon.py - the Novashare icon (SVG + PNG): one frame of the raytraced black-hole video, purple,\n'
    'made by gen_icons_bh.py (2026-12-21; the 11-23 drawn version is in git history). Do not edit."""\n'
    "import base64\n\n"
    f"ICON_SVG = {svg!r}\n"
    f"ICON_192 = base64.b64decode({base64.b64encode(pngs[192]).decode()!r})\n"
    f"ICON_512 = base64.b64decode({base64.b64encode(pngs[512]).decode()!r})\n"
    f"ICON_32 = base64.b64decode({base64.b64encode(pngs[32]).decode()!r})\n", encoding="utf-8")
print({k: len(v) for k, v in pngs.items()})
