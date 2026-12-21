# 12-18 Jason: backdrop = the OPPOSITE colour of the nearest part of the tree (magenta beside leaves, blue beside
# bark), so every gap between leaves and every branch edge sits on its own strongest contrast.
# Usage: complement_init.py IN.png OUT_init.png OUT_bgmap.png   (IN = tree drawn on white)
import sys
import numpy as np
from PIL import Image, ImageFilter
im = Image.open(sys.argv[1]).convert("RGB"); a = np.asarray(im).astype(np.float32)
mn, mx = a.min(2), a.max(2)
bg = (mn > 200) & (mx - mn < 30)
m = np.asarray(Image.fromarray((bg * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))) > 0
# spread the subject's colours out into the background (normalised blur), then take the complement at full strength
w = (~m).astype(np.float32); acc = a * w[..., None]; ws = w.copy()
blur = lambda x: np.asarray(Image.fromarray(x.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(24))).astype(np.float32)
num = np.dstack([blur(acc[..., i]) for i in range(3)])
den = blur(ws * 255)[..., None] / 255 + 1e-3
near = num / den
comp = near.max(2, keepdims=True) + near.min(2, keepdims=True) - near          # hue complement
lo, hi = comp.min(2, keepdims=True), comp.max(2, keepdims=True)
vivid = (comp - lo) / np.maximum(hi - lo, 1) * 255                           # push to full saturation, full brightness
vivid = np.nan_to_num(vivid); vivid[(hi - lo)[..., 0] < 8] = (255, 0, 255)  # grey/unknown -> magenta
bgmap = Image.fromarray(vivid.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(6))
mask = Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
Image.composite(bgmap, im, mask).save(sys.argv[2]); bgmap.save(sys.argv[3])
print("ok", sys.argv[2])
