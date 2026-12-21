"""12-18 Jason: the "objects" at the back "put in by the ducks ... look ugly". The duck cut-outs carried chunks of the
old water/reflection (grey-green patches below them, green fringe). Keep only duck pixels: brownish (red over green)
or dark (heads), drop greenish ones, drop specks, soften the edge 1 px. Masters duck-N.webp kept as duck-N-orig.webp."""
from PIL import Image, ImageFilter
import numpy as np
from scipy import ndimage
for i in range(1, 7):
    m = Image.open(f"duck-{i}.webp").convert("RGBA"); a = np.asarray(m).astype(float)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    lum = .3 * r + .59 * g + .11 * b
    brown = (al > 40) & (r > g * 1.04) & (lum > 60)
    body = ndimage.binary_dilation(ndimage.binary_opening(brown), iterations=4)
    keep = (al > 40) & (brown | ((lum < 55) & body))   # dark = head/shadow only when it touches a duck body
    keep = ndimage.binary_opening(keep, iterations=1)
    lab, n = ndimage.label(keep); sz = ndimage.sum(keep, lab, range(1, n + 1))
    keep = np.isin(lab, [k + 1 for k, s in enumerate(sz) if s >= 60])
    keep = ndimage.binary_closing(keep, iterations=2) & (al > 40)
    soft = np.asarray(Image.fromarray((keep * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(.8))).astype(float)
    out = a.copy(); out[..., 3] = np.minimum(al, soft)
    Image.fromarray(out.astype(np.uint8)).save(f"clean-duck-{i}.webp", lossless=True)
c = Image.new("RGBA", (400, 90), (255, 0, 255, 255))
for i in range(1, 7): c.alpha_composite(Image.open(f"clean-duck-{i}.webp").crop((450, 185, 850, 275)))
c.resize((1200, 270)).save("ducks-clean.png")
