"""Keep only the main subject of a cut-out: the biggest opaque blob plus blobs touching it after a small grow;
drops grey backdrop corners the white key left behind (12-17 recheck), then crops to what is left.
usage: keepmain.py OUT_DIR IN.webp..."""
import sys, pathlib
import numpy as np
from PIL import Image
from scipy import ndimage
out = pathlib.Path(sys.argv[1]); out.mkdir(parents=True, exist_ok=True)
for f in map(pathlib.Path, sys.argv[2:]):
    im = Image.open(f).convert("RGBA"); a = np.asarray(im).copy()
    solid = a[..., 3] > 40
    grown = ndimage.binary_dilation(solid, iterations=6)      # join leaves and twigs to their tree
    lab, n = ndimage.label(grown)
    if n == 0: continue
    sizes = ndimage.sum(solid, lab, range(1, n + 1)); keep = lab == (int(np.argmax(sizes)) + 1)
    a[..., 3] = np.where(keep, a[..., 3], 0)
    res = Image.fromarray(a); bb = res.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
    if bb: res = res.crop(bb)
    res.save(out / f.name, "WEBP", quality=72, method=6)
    print(f"{f.stem} {n} blobs -> {res.size}", flush=True)
