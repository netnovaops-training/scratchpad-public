"""12-19 Jason: "a video of what it looks like so that it can be saved instead of having to render it ourselves ... a
transparent layer ... public domain". Source: NASA SVS 5472 (March 13-14 2025 total lunar eclipse, telescopic view,
plain), credit NASA's Scientific Visualization Studio. Finds where the eclipse starts / ends (disc brightness),
takes 32 frames across it, cuts the moon disc with a round alpha mask, 256 px cells, one 8x4 WebP sheet + json.
Usage: python build_lunar_strip.py <video.mp4> <out-dir>"""
import json, os, subprocess, sys
import numpy as np
from PIL import Image

src, out = sys.argv[1], sys.argv[2]
os.makedirs(out, exist_ok=True)
W, H = 1920, 1080


def frames(vf, size):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-vf", vf, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.uint8).reshape(-1, size[1], size[0], 3)


small = frames("scale=192:108", (192, 108)).astype(np.float32)
lum = small.mean((1, 2, 3))
full = lum[:30].mean()
ecl = np.nonzero(lum < full * .97)[0]
a, b = int(ecl[0]), int(ecl[-1])
print("frames", len(lum), "eclipse", a, b)
f0 = frames("select=eq(n\\,0)", (W, H))[0].astype(np.float32).mean(-1)
ys, xs = np.nonzero(f0 > 30)
cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
r = max(xs.max() - xs.min(), ys.max() - ys.min()) / 2 + 2
print("disc", cx, cy, r)
N, C = 32, 256
idx = [round(a + (b - a) * i / (N - 1)) for i in range(N)]
sel = "+".join(f"eq(n\\,{i})" for i in idx)
fr = frames(f"select='{sel}'", (W, H))
assert len(fr) == N, len(fr)
sheet = Image.new("RGBA", (8 * C, 4 * C))
yy, xx = np.mgrid[0:2 * int(r), 0:2 * int(r)]
d = np.hypot(xx - r + .5, yy - r + .5)
mask = np.clip(r - d, 0, 1) * 255
for i, im in enumerate(fr):
    crop = im[int(cy - r):int(cy - r) + 2 * int(r), int(cx - r):int(cx - r) + 2 * int(r)]
    rgba = np.dstack([crop, mask.astype(np.uint8)])
    cell = Image.fromarray(rgba, "RGBA").resize((C, C), Image.Resampling.LANCZOS)
    sheet.paste(cell, ((i % 8) * C, (i // 8) * C))
sheet.save(os.path.join(out, "lunar-eclipse-strip.webp"), quality=86, method=6)
json.dump({"file": "lunar-eclipse-strip.webp", "cols": 8, "rows": 4, "cell": C, "frames": N,
           "covers": "whole eclipse, first contact to last; frame 0 and 31 = full moon",
           "source": "NASA Scientific Visualization Studio 5472, March 13-14 2025 total lunar eclipse, telescopic view (plain)",
           "credit": "NASA's Scientific Visualization Studio", "license": "NASA media, public domain (credit asked)"},
          open(os.path.join(out, "lunar-eclipse-strip.json"), "w"), indent=1)
print("saved", os.path.getsize(os.path.join(out, "lunar-eclipse-strip.webp")) // 1024, "KB")
