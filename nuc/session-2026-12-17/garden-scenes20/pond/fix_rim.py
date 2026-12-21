"""fix_rim.py - 12-18 pale rim on the photo treeline (old bright sky in the leaf-edge pixels; glows once the sky is
repainted dark). Only pixels within ~4 px of the sky that are brighter than the leaves beside them are swapped for
the darker neighbour (3x3 min); no blur (the first try, fix_fringe.py, blurred the trees: Jason "disgusting").
Usage: python fix_rim.py IN OUT"""
import sys
import numpy as np
from PIL import Image, ImageFilter
src, dst = sys.argv[1:3]
im = Image.open(src).convert("RGB"); a = np.asarray(im, float)
sky = np.asarray(Image.open("skypack-1217.png").convert("RGB"), float)[..., 0] > 110
near = np.asarray(Image.fromarray((sky * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9)), float) > 0
dark = np.asarray(im.filter(ImageFilter.MinFilter(3)), float)
bright = a.mean(-1) - dark.mean(-1) > 18
sel = near & ~sky & bright
out = a.copy(); out[sel] = dark[sel]
Image.fromarray(out.astype(np.uint8)).save(dst, lossless=True) if dst.endswith(".webp") else Image.fromarray(out.astype(np.uint8)).save(dst)
print("ok", int(sel.sum()))
