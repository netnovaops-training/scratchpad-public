"""12-18 bake the new treeline + reflection into the summer picture (base-v4) and pad the winter sky assets to 140 photo
rows (winter keeps its own trees for now).
  base: photo rows 0..128 = new trees over a sky colour (hidden under the tree layer / sky painter anyway); water band
        rows 205..375 = Gemini's reflection, only on water (water.png alpha), fading out over rows 335..375.
Usage: py -3.12 -I bake.py"""
import numpy as np
from PIL import Image
P = "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond/"
UP, PH = 80, 140
base = np.asarray(Image.open(P + "base-1217.webp").convert("RGB"), float) / 255
full = np.asarray(Image.open("full-aligned.png").convert("RGBA"), float) / 255
wat = np.asarray(Image.open("water-live.png").convert("RGBA"), float)[..., 3] / 255
# 12-18: the old water mask left the old tree reflection out (dark = "not water"), so neither the bake nor the shader's
# ripples reached it. New water: the old one plus the band from the ivy line down to row 380, x 300..1420.
from PIL import ImageFilter
kx = [300, 600, 900, 1150, 1300, 1420]; ky = [215, 212, 214, 220, 235, 255]      # water edge under the ivy line
edge = np.interp(np.arange(1536), kx, ky); rr = np.arange(832)[:, None]
band = (rr >= edge[None]) & (rr <= 380) & (np.arange(1536)[None] >= 300) & (np.arange(1536)[None] <= 1420)
wat = np.maximum(wat, np.asarray(Image.fromarray((band * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(2)), float) / 255)
wm = np.asarray(Image.open("water-live.png").convert("RGBA")).copy(); wm[..., 3] = (wat * 255).astype(np.uint8)
Image.fromarray(wm, "RGBA").save("water-v4.png")
new = full[UP:, :, :3]; nal = full[UP:, :, 3]; R = new.shape[0]
out = base.copy()
# trees (rows 0..128): new over the old where the key has trees, sky colour elsewhere
sky = np.array([.62, .66, .72]); t = nal[:128, :, None]
out[:128] = new[:128] * t + sky * (1 - t)
# reflection band: water pixels only, fade in 205..215, out 335..375
r = np.arange(R)[:, None]
fade = np.clip((r - 205) / 10, 0, 1) * np.clip((375 - r) / 40, 0, 1)
w = np.clip((wat[:R] - .3) / .4, 0, 1) * fade * (nal > .5)
out[:R] = new * w[..., None] + out[:R] * (1 - w[..., None])
Image.fromarray((out * 255).astype(np.uint8)).save("base-v4.webp", quality=92, method=6)
Image.fromarray((out * 255).astype(np.uint8)).crop((0, 0, 1536, 420)).save("check-base-v4.png")
# winter assets padded to PH 140 rows (layer / mask: 256 + 140; rim: 140)
for f, h in (("old-sky-trees-winter-v17.webp", 396), ("old-sky-mask-v17.png", 396), ("old-sky-rim-v17.png", 140)):
    im = Image.open(f).convert("RGBA"); pad = Image.new("RGBA", (1536, h), (255, 255, 255, 0)); pad.paste(im, (0, 0)); pad.save(f.replace("old-", "pad-").replace(".webp", ".png"))
print("ok")
