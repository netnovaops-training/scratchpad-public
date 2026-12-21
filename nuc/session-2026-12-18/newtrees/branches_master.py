"""12-18 key the Gemini-cleaned overhanging branches (out2-bl / out2-br) off the green and place them in a full-width
RGBA master (1536 x 396 = strip 256 + photo rows 140) for make_layers2.py. Usage: py -3.12 -I branches_master.py"""
import numpy as np
from PIL import Image
def key(im):
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    al = 1 - np.clip((g - np.maximum(r, b) - .12) / .25, 0, 1)
    im = im.copy(); im[..., 1] = np.where(al < .999, np.minimum(g, np.maximum(r, b) * 1.08 + .02), g)
    return im, al
RAW = "D:/scratchpad/nuc/session-2026-12-17/garden-scenes20/pond/layers/branches-sky-trees2-raw.png"
M = np.zeros((396, 1536, 4))
for name, (x0, x1) in {"bl": (0, 560), "br": (880, 1536)}.items():
    w = x1 - x0; h = round(w * 9 / 16)
    im = np.asarray(Image.open(f"out2-{name}.png").convert("RGB").resize((w, h), Image.LANCZOS), float) / 255
    im, al = key(im); h = min(h, 396)
    # 12-18: near the box edge only (60 px), Gemini's leaves are kept inside the original outline (grown round 10 px):
    # it paints leaves out to the box edge (a streaky vertical block at x 880). Clipping everywhere cut blocks / smooth
    # curves into the leaves; the x 800 box brought the white speckles back.
    from PIL import ImageFilter
    raw = Image.open(RAW).crop((x0, 0, x1, h)).split()[3].point(lambda v: 255 if v > 60 else 0).filter(ImageFilter.GaussianBlur(6)).point(lambda v: 255 if v > 24 else 0).filter(ImageFilter.GaussianBlur(1))
    lim = np.asarray(raw, float)[:al.shape[0]] / 255; xs = np.arange(w)
    near = np.clip(1 - (xs if name == "br" else (w - 1 - xs)) / 60, 0, 1)[None]
    al = al * (1 - near + near * lim)
    cur = M[:h, x0:x1]; a2 = al[:h, :, None]
    cur[..., :3] = im[:h] * a2 + cur[..., :3] * (1 - a2); cur[..., 3] = np.maximum(cur[..., 3], al[:h]); M[:h, x0:x1] = cur
Image.fromarray((M * 255).astype(np.uint8), "RGBA").save("branches-sky-trees2.png"); print("ok")
