"""12-18 Jason "keep them uniform: pink and lilac shades, one purple, white, green": turns the blue blooms in a
cut-out layer purple (hue 185-250 deg, saturated, bright) and leaves every other colour alone.
python recolor.py in.webp out.webp [target_hue_deg]"""
import sys, numpy as np
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGBA"); a = im.getchannel("A")
hsv = np.asarray(im.convert("RGB").convert("HSV")).astype(np.int32)
h, s, v = hsv[..., 0] * 360 / 255, hsv[..., 1], hsv[..., 2]
blue = (h > 168) & (h < 255) & (s > 30) & (v > 90)
hsv[..., 0] = np.where(blue, round(float(sys.argv[3] if len(sys.argv) > 3 else 278) * 255 / 360), hsv[..., 0])
out = Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB").convert("RGBA"); out.putalpha(a)
out.save(sys.argv[2], quality=86, method=6); print("blue px recoloured:", int(blue.sum()))
