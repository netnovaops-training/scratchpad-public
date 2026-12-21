"""make_props.py - 12-18 Jason: "What about a swing in it for the day and a treehouse in the night" (meadow oak).
- treehouse: cut from a plain-white painting (stem and ladder cut off at the platform), toned to the scene, baked into
  base.webp in the oak's branches; the sky mask loses those pixels.
- treehouse-glow.webp: full-frame RGBA warm light in its three windows + a soft halo; shown at evening / night by a
  resident with blend "screen" (living-story.js), so it lights the scene instead of being darkened by the night tint.
- swing.webp: full-frame RGBA rope swing hanging from a low branch; a day resident that swings from "pivot".
Prints the pivot and boxes for scene.json. Usage: python make_props.py SCENE_DIR TREEHOUSE.png SWING.png"""
import sys, json, pathlib, numpy as np
from PIL import Image, ImageFilter, ImageEnhance

d, thp, swp = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
base = np.array(Image.open(d / "base.webp").convert("RGB")).astype(np.float32)
sp = np.array(Image.open(d / "skypack.png").convert("RGB")).astype(np.float32)
H, W = base.shape[:2]
gl = int(np.percentile([np.argmax(sp[:, x, 0] < 128) for x in range(W)], 90))
tree = (sp[..., 0] < 128) & (np.arange(H)[:, None] < gl - 2) & (np.abs(np.arange(W)[None, :] - 801) < 300)
ys, xs = np.nonzero(tree)
tx0, tx1, ty0, ty1 = xs.min(), xs.max(), ys.min(), ys.max()
tw, th = tx1 - tx0, ty1 - ty0

def key(path, box):
    """Plain-white painting -> RGBA (alpha from distance to white, white spill taken back), cropped to box."""
    pl = np.array(Image.open(path).convert("RGB")).astype(np.float32)
    # background = this row's colour at the picture's left/right edges (the "white" is often a grey studio gradient)
    bg = np.median(np.concatenate([pl[:, :24], pl[:, -24:]], axis=1), axis=1)[:, None, :]
    a = np.clip((np.abs(pl - bg).max(axis=2) - 16) / 36, 0, 1)
    a = np.array(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3))).astype(np.float32) / 255
    col = np.where(a[..., None] > .02, (pl - (1 - a[..., None]) * bg) / np.maximum(a[..., None], .02), 0).clip(0, 255)
    return Image.fromarray(np.dstack([col, a * 255]).astype(np.uint8)).crop(box)

def paste(dst, im, x, y):
    """Alpha-composite an RGBA image onto a float RGB array at (x, y); returns the full-frame alpha."""
    A = np.zeros((H, W)); t = np.array(im).astype(np.float32)
    h, w = t.shape[:2]
    A[y:y + h, x:x + w] = t[..., 3] / 255
    C = np.zeros((H, W, 3)); C[y:y + h, x:x + w] = t[..., :3]
    dst[:] = dst * (1 - A[..., None]) + C * A[..., None]
    return A

# --- treehouse (crop: house + platform only; windows in the painting's px) ---
BOX = (415, 10, 940, 512)
WINDOWS = [(765, 340, 830, 405), (598, 175, 634, 255), (600, 320, 642, 392)]
house = key(thp, BOX)
k = 64 / house.width
house = house.resize((64, round(house.height * k)), Image.LANCZOS)
rgb = ImageEnhance.Color(ImageEnhance.Brightness(Image.fromarray(np.array(house)[..., :3])).enhance(.78)).enhance(.85)
house = Image.fromarray(np.dstack([np.array(rgb), np.array(house)[..., 3]]))
hx = int(tx0 + tw * .38 - house.width / 2); hy = int(ty0 + th * .59 - house.height)   # on the big left limb
A = paste(base, house, hx, hy)
sp[..., 0] = np.where(A > .3, 0, sp[..., 0])
Image.fromarray(base.clip(0, 255).astype(np.uint8)).save(d / "base.webp", quality=92)
Image.fromarray(sp.clip(0, 255).astype(np.uint8)).save(d / "skypack.png")

# --- window glow (full frame) ---
g = np.zeros((H, W)); yy, xx = np.mgrid[0:H, 0:W]
for (x0, y0, x1, y1) in WINDOWS:
    sx0, sy0 = hx + (x0 - BOX[0]) * k, hy + (y0 - BOX[1]) * k
    sx1, sy1 = hx + (x1 - BOX[0]) * k, hy + (y1 - BOX[1]) * k
    cx, cy, r = (sx0 + sx1) / 2, (sy0 + sy1) / 2, max(sx1 - sx0, sy1 - sy0) / 2
    core = ((xx >= sx0) & (xx <= sx1) & (yy >= sy0) & (yy <= sy1)).astype(float) * .95
    halo = .38 * np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * (r * 3.2) ** 2))
    g = np.maximum(g, np.maximum(core, halo))
g = np.array(Image.fromarray((g * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8))).astype(np.float32) / 255
warm = np.dstack([np.full((H, W), 255.), np.full((H, W), 196.), np.full((H, W), 118.), g * 255])
Image.fromarray(warm.astype(np.uint8)).save(d / "treehouse-glow.webp", lossless=True)

# --- swing: hang from the lowest crown pixel at ~74 % across, seat above the grass ---
sw = key(swp, (0, 0, 768, 1152))
bb = sw.getbbox(); sw = sw.crop(bb)
trunkx = int(np.median(np.nonzero(tree[gl - 12])[0]))      # the trunk, just above the grass
col = trunkx + 92                                          # under the lower right limb
under = np.nonzero(tree[:gl - 30, col])[0]   # crown only, not the grass line
top = int(under.max()) - 2 if len(under) else int(ty0 + th * .8)
hgt = max(18, gl - 5 - top)
k2 = hgt / sw.height
sw = sw.resize((max(6, round(sw.width * k2)), hgt), Image.LANCZOS)
swrgb = ImageEnhance.Brightness(Image.fromarray(np.array(sw)[..., :3])).enhance(.8)
sw = Image.fromarray(np.dstack([np.array(swrgb), np.array(sw)[..., 3]]))
frame = Image.new("RGBA", (W, H)); frame.paste(sw, (col - sw.width // 2, top), sw)
frame.save(d / "swing.webp", lossless=True)
print(json.dumps({"tree_box": [int(tx0), int(ty0), int(tx1), int(ty1)], "treehouse_at": [hx, hy, house.width, house.height],
                  "swing_pivot": [col, top], "swing_size": [sw.width, hgt]}))
