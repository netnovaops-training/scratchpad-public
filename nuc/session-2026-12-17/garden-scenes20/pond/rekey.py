"""rekey.py - 12-17: re-key the cloud photos (clouds/raw-*.png) against a LOCAL sky estimate.
First key (sky_assets.py, one border-median colour) left faint rectangles (the generated skies are gradients) and blue
fringes on the rain clouds. Here: sky pixels are guessed (close to the border colour), the sky is filled in under the
cloud by normalised convolution (blur of sky-only pixels / blur of the sky mask), refined twice, then alpha = distance
from that local sky, and the colour is un-mixed from it. Writes clouds/<name>.webp (WebP with alpha, q82)."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageFilter
def _box(a, r, ax):                   # running mean of width 2r+1 along one axis (edges clamped)
    p = np.pad(a, [(r + 1, r) if i == ax else (0, 0) for i in range(2)], mode="edge")
    c = np.cumsum(p, axis=ax, dtype=np.float64)
    hi = np.take(c, np.arange(2 * r + 1, c.shape[ax]), axis=ax); lo = np.take(c, np.arange(0, c.shape[ax] - 2 * r - 1), axis=ax)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)
def blur(a, r):                       # ~gaussian: 3 box passes each way (no scipy on the PC; PIL refuses mode "F")
    b = max(1, int(r / 1.7))
    for _ in range(3): a = _box(_box(a, b, 0), b, 1)
    return a
out = {}
for f in sorted(Path("clouds").glob("raw-*.png")):
    if f.stem.startswith("raw-rain"): continue   # rain / overcast = drawn by the shader (photos too messy to key)
    name = f.stem[4:]; a = np.asarray(Image.open(f).convert("RGB"), np.float32)
    if name.startswith("moon"):
        al = np.clip((a.max(2) - 18) / 50, 0, 1); bg = np.zeros_like(a)
    else:
        # 12-17 v2: local normalised-convolution sky ate the grey cloud bases (holes). Now: fit a smooth quadratic
        # gradient to SURE sky pixels only (clearly blue: b - r > 45) and key against it (blue-screen style).
        H, W = a.shape[:2]; yy, xx = np.mgrid[0:H, 0:W]; X, Y = xx / W, yy / H
        sure = (a[..., 2] - a[..., 0] > 45) & (a[..., 2] > a[..., 1])
        idx = np.flatnonzero(sure)[::37]
        A = np.stack([np.ones_like(X), X, Y, X * X, Y * Y, X * Y], -1).reshape(-1, 6)
        bg = np.dstack([(A @ np.linalg.lstsq(A[idx], a[..., k].reshape(-1)[idx], rcond=None)[0]).reshape(H, W) for k in range(3)])
        d = np.linalg.norm(a - bg, axis=2)
        al = np.clip((d - 12) / 60, 0, 1)
        # v3: a cloud is white / grey / sunset-warm, never sky-blue: kill alpha where blue clearly leads red (fringes,
        # leftover sky patches that showed as dark blotches and paper edges on the page, 12-17 check)
        bl = a[..., 2] - a[..., 0]
        al *= 1 - np.clip((bl - 18) / 40, 0, 1)
        bg = None
    al = blur(al, 1.0).clip(0, 1)
    if bg is None:                    # clouds: photo colour, blue pulled down to the red/green level (no blue rim)
        fg = a.copy(); fg[..., 2] = np.minimum(fg[..., 2], np.maximum(fg[..., 0], fg[..., 1]) + 12)
    else:
        fg = np.clip((a - (1 - al[..., None]) * bg) / np.maximum(al[..., None], 0.06), 0, 255)
    rgba = Image.fromarray(np.dstack([fg, al * 255]).astype(np.uint8), "RGBA")
    bb = rgba.getchannel("A").point(lambda v: 255 if v > 10 else 0).getbbox()
    if bb: rgba = rgba.crop(bb)
    if not name.startswith("moon"):   # v4: fade to 0 over the outer 7 % so no cut-out can show a straight edge
        A = np.asarray(rgba.getchannel("A"), np.float32); hh, ww = A.shape
        fy = np.clip(np.minimum(np.arange(hh), hh - 1 - np.arange(hh)) / (hh * .07), 0, 1)
        fx = np.clip(np.minimum(np.arange(ww), ww - 1 - np.arange(ww)) / (ww * .07), 0, 1)
        rgba.putalpha(Image.fromarray((A * np.outer(fy, fx) ** .8).astype(np.uint8)))
    rgba.thumbnail((1024, 1024)); rgba.save(f"clouds/{name}.webp", quality=82, method=6)
    out[name] = {"w": rgba.width, "h": rgba.height, "cover": round(float(al.mean()), 3)}
    print(name, out[name])
Path("clouds/clouds.json").write_text(json.dumps(out, indent=1))
