"""composite.py - lay animated patch clips (top layer) over the sharp still (bottom layer).
Why: Jason 12-17: animate only small crops (faster + the rest stays sharp), then put them back.
Each patch clip was made from the still's own pixels, so its edges already match; a feathered
mask (soft border FEATHER px) hides any drift at the rectangle edge.
Usage: python composite.py STILL OUT.mp4 FPS clip.mp4:X:Y[:mask.png] [clip2.mp4:X:Y[:mask.png] ...]
Optional mask.png (patch size, white = animated) gives an irregular cut that follows plant outlines
(Jason 12-17: "zig-zag the cut", seams hide better than straight lines); it is softened by FEATHER/2 px.
Writes OUT.mp4 (full scene preview, length = longest clip, shorter clips loop) and, per clip,
<clip>-web.mp4 = the patch already blended with the still at its edges (what the page would lay on top).
Runs on CPU inside ai-stack/animate-pilot (numpy, PIL, imageio from diffusers).
Ends: last FADE frames ease back to the still so a clip stops or loops with no jump.
Outcome: written 2026-12-17, first run pending (rose patch test).
"""
import sys
import numpy as np, imageio.v2 as iio
from PIL import Image, ImageFilter

FEATHER = 24
FADE = 12       # last 12 frames (0.5 s at 24 fps) ease back to the exact still (Jason 12-17: "fade back into place")


def feather_mask(w, h, f=FEATHER):
    """Return an HxWx1 float mask: 1 in the middle, fading to 0 over f px at each edge."""
    x = np.minimum(np.arange(w), np.arange(w)[::-1]) / f
    y = np.minimum(np.arange(h), np.arange(h)[::-1]) / f
    m = np.clip(np.minimum(y[:, None], x[None, :]), 0, 1)
    return (m * m * (3 - 2 * m))[..., None]          # smoothstep: no visible ring


def shape_mask(path, w, h, f=FEATHER):
    """Return an HxWx1 mask from a drawn/segmented PNG, blurred for a soft irregular edge, kept 0 at the box edge."""
    m = Image.open(path).convert("L").resize((w, h)).filter(ImageFilter.GaussianBlur(f / 2))
    return (np.asarray(m, dtype=np.float32) / 255)[..., None] * feather_mask(w, h, f)


def read_clip(path, w, h):
    """Read a clip's frames as float arrays resized to the patch box (w x h)."""
    out = []
    for f in iio.get_reader(path):
        im = Image.fromarray(f)
        if im.size != (w, h):
            im = im.resize((w, h), Image.LANCZOS)
        out.append(np.asarray(im, dtype=np.float32))
    return out


still_path, out_path, fps = sys.argv[1], sys.argv[2], int(sys.argv[3])
still = np.asarray(Image.open(still_path).convert("RGB"), dtype=np.float32)
layers = []
for spec in sys.argv[4:]:
    parts = spec.split(":")
    if len(parts) > 3 and len(parts[0]) == 1:          # Windows drive letter "C:..."
        parts = [parts[0] + ":" + parts[1]] + parts[2:]
    path, x, y = parts[0], int(parts[1]), int(parts[2])
    mpath = parts[3] if len(parts) > 3 else None
    first = iio.get_reader(path).get_data(0)
    h, w = first.shape[:2]
    frames = read_clip(path, w, h)
    m = shape_mask(mpath, w, h) if mpath else feather_mask(w, h)
    base = still[y:y + h, x:x + w]
    blended = [f * m + base * (1 - m) for f in frames]
    k = min(FADE, len(blended) - 1)
    for j in range(k):                                  # j=0 is the last frame -> fully the still
        a = (j / k) ** 2                                 # ease-in toward the still
        i = len(blended) - 1 - j
        blended[i] = blended[i] * a + base * (1 - a)
    iio.mimwrite(path.rsplit(".", 1)[0] + "-web.mp4", [b.clip(0, 255).astype(np.uint8) for b in blended],
                 fps=fps, quality=8, macro_block_size=16)
    layers.append((x, y, w, h, blended))

n = max(len(l[4]) for l in layers)
with iio.get_writer(out_path, fps=fps, quality=8, macro_block_size=16) as wr:
    for i in range(n):
        fr = still.copy()
        for x, y, w, h, bl in layers:
            fr[y:y + h, x:x + w] = bl[i % len(bl)]
        wr.append_data(fr.clip(0, 255).astype(np.uint8))
print(f"{out_path}: {n} frames, {len(layers)} patch(es)")
