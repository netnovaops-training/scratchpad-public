# 12-18: key trees drawn on a flat backdrop colour (KEY env, default orange 255,120,0; magenta/blue tested) into RGBA masters with no halo.
# alpha from how far each pixel is from the backdrop's colour (in a chroma space, so shade does not matter);
# edge pixels are un-mixed (colour minus the orange share), so no orange fringe is left on leaves.
# Usage: orangekey.py OUT_DIR IN.png...  -> OUT/<name>-master.png (lossless RGBA) + <name>.webp (web copy, max 512 px)
import sys, pathlib
import numpy as np
from PIL import Image, ImageFilter
import os
O = np.array([int(v) for v in os.getenv("KEY", "255,120,0").split(",")], np.float32)   # backdrop colour (KEY=r,g,b)
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for f in (p for p in map(pathlib.Path, sys.argv[2:]) if not p.stem.endswith("-white")):
    a = np.asarray(Image.open(f).convert("RGB")).astype(np.float32)
    bg = np.median(a[np.r_[0:6, -6:0]].reshape(-1, 3), 0)        # the actual backdrop shade (top/bottom rows)
    if abs(bg - O).max() > 60: bg = O
    if os.getenv("BGMAP"):   # 12-18 opposite-colour backdrop: a known backdrop colour per pixel (complement_init.py)
        bg = np.asarray(Image.open(os.getenv("BGMAP")).convert("RGB").resize(a.shape[1::-1])).astype(np.float32)
    s = a.sum(2, keepdims=True) + 1e-3; c = a / s; cb = bg / (bg.sum(-1, keepdims=True) + 1e-3)   # chromaticity
    d = np.sqrt(((c - cb) ** 2).sum(-1))
    al = np.clip((d - .08) / (.2 - .08), 0, 1)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    hue = lambda x, y, z: np.degrees(np.arctan2(np.sqrt(3) * (y - z), 2 * x - y - z)) % 360
    hb = hue(*np.moveaxis(bg, -1, 0)) if bg.ndim == 3 else hue(*bg); hp = hue(r, g, b); sat = (a.max(2) - a.min(2)) / (a.max(2) + 1)
    orangey = (np.minimum(abs(hp - hb), 360 - abs(hp - hb)) < 18) & (sat > .45)   # strongly key-coloured edge pixels: cut
    al[orangey] = 0
    al = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.8))).astype(np.float32) / 255
    # 12-18: the grey ground shadow under a trunk (left from the white backdrop): light, colourless pixels in the
    # lowest 15% of the subject are cut; dark bark and coloured roots stay
    ys = np.where(al.max(1) > .5)[0]
    if len(ys):
        y0 = int(ys[-1] - (ys[-1] - ys[0]) * .15); sat2 = (a.max(2) - a.min(2)) / (a.max(2) + 1)
        sh = np.zeros_like(al, bool); sh[y0:] = True
        al[sh & (sat2 < .14) & (a.mean(2) > 95)] = 0
    k = al[..., None]
    col = np.where(k > .02, (a - (1 - k) * bg) / np.maximum(k, .02), a)    # un-mix the orange from edge pixels
    band = (np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(13))) < 250) & (al > 0)
    cr, cg, cb2 = col[..., 0], col[..., 1], col[..., 2]
    bgv = bg.reshape(-1, 3).mean(0) if bg.ndim == 3 else bg
    ch = [cr, cg, cb2]; hi = int(np.argmax(bgv)); lo = [i for i in range(3) if i != hi]
    ch[hi][band] = np.minimum(ch[hi][band], np.maximum(ch[lo[0]][band], ch[lo[1]][band]) * .98)   # spill: the key's strongest channel capped
    if bgv[lo[0]] > 180 or bgv[lo[1]] > 180:   # two-channel keys (magenta = red+blue): cap the second strong channel too
        j = lo[0] if bgv[lo[0]] > 180 else lo[1]; k2 = [i for i in range(3) if i not in (hi, j)][0]
        ch[j][band] = np.minimum(ch[j][band], ch[k2][band] * 1.02)
    col = np.dstack(ch)
    wf = f.with_name(f.stem + "-white.png")   # 12-18 detail: inside the tree use the original (un-repainted) drawing,
    if wf.exists():                           # the repainted pixels only along the edge where the backdrop was
        wa = np.asarray(Image.open(wf).convert("RGB").resize(a.shape[1::-1])).astype(np.float32)
        inner = np.asarray(Image.fromarray((al * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(2))).astype(np.float32)[..., None] / 255
        col = wa * inner + col * (1 - inner)
    rgba = np.dstack([np.clip(col, 0, 255), al * 255]).astype(np.uint8)
    im = Image.fromarray(rgba, "RGBA"); im = im.crop(im.getbbox())
    name = f.stem.replace("v3-", "").replace("-s11-s11", "-s11").replace("-s37-s11", "-s37").replace("-s51-s11", "-s51")
    im.save(out / f"{name}-master.png")
    web = im.copy(); web.thumbnail((512, 512)); web.save(out / f"{name}.webp", quality=78, method=6)
    print(name, im.size, (out / f"{name}.webp").stat().st_size // 1024, "KB web")
