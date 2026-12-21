"""Cut a drawing made on a plain white background: white connected to the picture's edge becomes transparent, so
leaves, limbs and white blossom inside the tree stay (rembg isnet dropped whole crowns, 2026-12-17).
--all-white (added 12-17 recheck): also clear white gaps INSIDE the outline (sky seen through a crown or between
bed plants left white holes). Only for subjects with no white parts of their own (not dogwood or white blossom).
usage: whitekey.py [--all-white] OUT_DIR IN.webp...   prints the share of edge pixels that were white (low = not on white, redraw)."""
import sys, pathlib
import numpy as np
from PIL import Image, ImageFilter
from collections import deque
args = sys.argv[1:]
SOFT = args[0] == "--soft"   # 12-17: grey vignette of the backdrop, edge-connected only
if SOFT: args = args[1:]
ALL = args[0] == "--all-white"
if ALL: args = args[1:]
out = pathlib.Path(args[0]); out.mkdir(parents=True, exist_ok=True)
for f in map(pathlib.Path, args[1:]):
    im = Image.open(f).convert("RGB"); a = np.asarray(im).astype(np.int16)
    mn, mx = a.min(2), a.max(2)
    white = (mn > 214) & (mx - mn < 26)
    soft = (mn > 168) & (mx - mn < 18) if SOFT else white
    h, w = white.shape
    edge = np.concatenate([white[0], white[-1], white[:, 0], white[:, -1]])
    bg = np.zeros_like(white); q = deque()
    for y in range(h):
        for x in (0, w - 1):
            if soft[y, x] and not bg[y, x]: bg[y, x] = True; q.append((y, x))
    for x in range(w):
        for y in (0, h - 1):
            if soft[y, x] and not bg[y, x]: bg[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
            if 0 <= yy < h and 0 <= xx < w and soft[yy, xx] and not bg[yy, xx]: bg[yy, xx] = True; q.append((yy, xx))
    if ALL: bg = bg | white
    alpha = Image.fromarray(np.where(bg, 0, 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.8))
    rgba = im.copy(); rgba.putalpha(alpha)
    bb = alpha.point(lambda v: 255 if v > 20 else 0).getbbox()
    if bb: rgba = rgba.crop(bb)
    rgba.save(out / f.name, "WEBP", quality=72, method=6)
    print(f"{f.stem} edge-white {edge.mean():.2f} {rgba.size} {(out / f.name).stat().st_size // 1024}KB", flush=True)
