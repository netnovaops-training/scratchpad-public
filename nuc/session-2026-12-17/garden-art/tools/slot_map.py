"""Slot maps for Garden scenes (Jason 12-17: "like a hitbox ... known dots ... tested with 4 or 5 generic shapes").
1. Ground: SegFormer (ADE20K) labels each pixel; ground = grass, earth, field, sand, road, path, floor, land, dirt.
   Snowy or odd pictures where the model finds little ground at the bottom fall back to the colour model of
   ground_spots.py (never on pixels it called sky).
2. Ground line g = where a row drops under 40% ground (3 rows running); horizon hz = max(.2, g - .06);
   size from distance s = (y - hz) / (1 - hz) (0 at the horizon, 1 at the bottom edge).
3. Slots: a grid of base points below g. Each gets a hitbox test with 5 plain shapes, size from metres:
   height = m * s * 0.31 * picture height, width = height * aspect. A shape fits when its whole footprint (a thin band
   at the base, full width) is >= 85% ground, the ground also carries on just below it, and the box stays inside the
   picture and under 42% of its height. Each slot stores maxH (metres, tallest that fits) and maxW (widest free base,
   0..1 of the picture width) so the page can test any real item the same way, plus ph=1 when it sits in the phone
   strip (the middle 26% the phone shows of a cover-fitted picture).
4. Pass: >= 3 slots, >= 1 phone slot, >= 1 slot that fits "medium". Failing scenes are listed, kept out of the site.
Out: JSON {scene: {"g", "p": [[x, y, s, maxH, maxW, ph, clearH], ...], "ok": bool}} (clearH: room before things already drawn) + a check sheet with the shapes drawn.
Usage: slot_map.py IN_DIR OUT.json SHEET.jpg"""
import json, sys, pathlib
import numpy as np, torch
from PIL import Image, ImageDraw, ImageFilter
from transformers import SegformerForSemanticSegmentation, SegformerImageProcessor

MPX, IMG_W, IMG_H, CAP = .31, 1344, 768, .42
GROUND_IDS = [3, 6, 9, 11, 13, 29, 46, 52, 91, 94]
SKY_ID = 2
# 12-17 crowding (Jason: "detect height and objects that are already there"): things already in the picture
OBJ_NAMES = {"tree", "plant", "flower", "house", "building", "fence", "rock", "palm", "bench", "flowerpot", "pot", "hut", "shed", "wall", "sculpture", "fountain", "streetlight"}
# name, metres tall, width / height
SHAPES = [("tiny", .3, 1.0), ("small", .6, 1.0), ("medium", 1.0, .8), ("tall", 1.8, .45), ("wide", 1.0, 2.5)]
PHONE = (.368, .632)
src, out, sheet = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
dev = "cuda" if torch.cuda.is_available() else "cpu"
NAME = "nvidia/segformer-b2-finetuned-ade-512-512"
proc = SegformerImageProcessor.from_pretrained(NAME); model = SegformerForSemanticSegmentation.from_pretrained(NAME).to(dev).eval()
OBJ_IDS = [i for i, n in model.config.id2label.items() if n.split(",")[0].strip() in OBJ_NAMES]
W0 = 400                                                        # working width in pixels


def labels(im):
    """Class id per pixel at W0 wide."""
    with torch.no_grad():
        lg = model(**proc(images=im, return_tensors="pt").to(dev)).logits
    h = round(W0 * im.size[1] / im.size[0])
    return torch.nn.functional.interpolate(lg, size=(h, W0), mode="bilinear").argmax(1)[0].cpu().numpy()


def colour_ground(im, h):
    """ground_spots.py colour model: like the bottom 12% in colour and texture."""
    a = np.asarray(im.resize((W0, h)).filter(ImageFilter.GaussianBlur(1)), dtype=np.float32)
    gray = a.mean(axis=2); tex = np.zeros_like(gray)
    tex[1:-1, 1:-1] = np.abs(gray[2:, 1:-1] - gray[:-2, 1:-1]) + np.abs(gray[1:-1, 2:] - gray[1:-1, :-2])
    base = a[int(h * .88):].reshape(-1, 3); med = np.median(base, axis=0); mad = np.median(np.abs(base - med), axis=0)
    return (np.abs(a - med) < np.maximum(mad * 3.2, 14)).all(axis=2) & (tex < max(18, np.percentile(tex[int(h * .88):], 90) * 1.3))


def fits(ground, x, y, hgt, wid):
    """Hitbox test in 0..1 picture units: footprint on ground, ground below, inside the frame, not too tall."""
    h, w = ground.shape
    if hgt > CAP or y - hgt < .02 or x - wid / 2 < .01 or x + wid / 2 > .99: return False
    c0, c1 = int((x - wid / 2) * w), max(int((x + wid / 2) * w), int((x - wid / 2) * w) + 1)
    band = ground[max(0, int((y - max(.012, hgt * .06)) * h)): int(y * h) + 1, c0:c1]
    below = ground[int(y * h): min(h, int((y + .015) * h) + 1), c0:c1]
    return band.size > 0 and band.mean() >= .85 and (below.size == 0 or below.mean() >= .7)


res, thumbs = {}, []
for f in sorted(src.glob("*.webp")):
    im = Image.open(f).convert("RGB"); lab = labels(im); h, w = lab.shape
    ground = np.isin(lab, GROUND_IDS); objs = np.isin(lab, OBJ_IDS)
    if ground[int(h * .88):].mean() < .5:                       # snow, gravel, odd light: add the colour model
        ground |= colour_ground(im, h) & (lab != SKY_ID)
    frac = np.convolve(ground.mean(axis=1), np.ones(3) / 3, mode="same")
    line, run = h - 1, 0
    for r in range(h - 1, int(h * .25), -1):
        run = run + 1 if frac[r] < .4 else 0
        if run >= 3: line = r + 3; break
        line = r
    g = line / h
    if g < .45: g = .62                                          # a "line" up in the sky = missed
    hz = max(.2, g - .06)
    # crowding counts only things standing on our lawn (below its line); the far tree line and hills are behind
    objs = objs.copy(); objs[: int(g * h)] = False
    slots = []
    for y in np.arange(g + .03, .975, .035):
        s = (y - hz) / (1 - hz)
        for x in np.arange(.05, .951, .03):
            if not fits(ground, x, y, .3 * s * MPX, .3 * s * MPX * IMG_H / IMG_W): continue
            maxH = 0
            for m in (.3, .6, 1.0, 1.4, 1.8, 2.5, 3.5, 5, 7, 9):
                if fits(ground, x, y, m * s * MPX, m * s * MPX * .6 * IMG_H / IMG_W): maxH = m
                else: break
            base = .3 * s * MPX * IMG_H / IMG_W; maxW = base
            while maxW < .6 and fits(ground, x, y, .3 * s * MPX, maxW * 1.25): maxW *= 1.25
            # clearH: tallest box (metres, medium width) before more than 30% of it covers something already drawn
            clearH = 0
            for m in (.3, .6, 1.0, 1.4, 1.8, 2.5, 3.5, 5, 7, 9):
                hh = m * s * MPX; ww = max(.02, hh * .6 * IMG_H / IMG_W)
                r0, r1 = max(0, int((y - hh) * h)), max(int(y * h), int((y - hh) * h) + 1)
                c0, c1 = max(0, int((x - ww / 2) * w)), max(int((x + ww / 2) * w), int((x - ww / 2) * w) + 1)
                if r0 < 0 or objs[r0:r1, c0:c1].mean() > .3: break
                clearH = m
            # 12-17 labels (Jason: "test a variety and label the spots that can fit each"): F flowers/decor, B bush,
            # T tree, H shed/building - each tested as a real shape: fits the ground, the frame and the room above
            def ok(m, asp): return m <= maxH and m <= max(clearH, .6 if m < .7 else 0) and m * s * MPX * asp * IMG_H / IMG_W <= maxW
            lbl = ("F" if ok(.3, 1) else "") + ("B" if ok(1.0, 1.2) else "") + ("T" if ok(3.5, .7) else "") + ("H" if s < .5 and ok(2.5, 1.3) else "")
            slots.append([round(x, 3), round(y, 3), round(s, 2), maxH, round(maxW, 3), int(PHONE[0] < x < PHONE[1]), clearH, lbl])
    # keep them apart: nearest first, a slot blocks others within its own width
    keep = []
    for sl in sorted(slots, key=lambda q: (-q[1], -q[4])):
        x, y, s = sl[:3]
        if all(abs(x - k[0]) > max(.05, .1 * (s + .3)) or abs(y - k[1]) > .05 for k in keep): keep.append(sl)
        if len(keep) >= 14: break
    ok = len(keep) >= 3 and any(k[5] for k in keep) and any(k[3] >= 1.0 for k in keep)
    res[f.stem] = {"g": round(g, 3), "p": keep, "ok": ok}
    # check sheet: ground tinted, line red, phone strip, each slot's biggest passing shape
    t = im.resize((360, round(360 * im.size[1] / im.size[0]))); T = t.size
    tint = Image.fromarray((ground * 90).astype(np.uint8)).resize(T)
    t = Image.composite(Image.new("RGB", T, (0, 160, 60)), t, tint); d = ImageDraw.Draw(t)
    d.line([(0, g * T[1]), (T[0], g * T[1])], fill=(255, 0, 80), width=2)
    for px in PHONE: d.line([(px * T[0], 0), (px * T[0], T[1])], fill=(80, 160, 255), width=1)
    for x, y, s, mh, mw, ph, ch, lb in keep:
        for name, m, a in SHAPES:
            hh = m * s * MPX; ww = hh * a * IMG_H / IMG_W
            if m <= min(mh, max(ch, .6)) and ww <= mw:
                col = {"tiny": (255, 255, 255), "small": (255, 230, 0), "medium": (255, 140, 0), "tall": (255, 0, 200), "wide": (0, 220, 255)}[name]
                d.rectangle([(x - ww / 2) * T[0], (y - hh) * T[1], (x + ww / 2) * T[0], y * T[1]], outline=col, width=1)
        d.text((x * T[0] - 6, y * T[1] + 1), lb, fill=(255, 255, 255))
    d.rectangle([0, 0, T[0], 12], fill=(0, 0, 0))
    d.text((3, 0), f"{f.stem} n={len(keep)} {'OK' if ok else 'FAIL'}", fill=(0, 255, 0) if ok else (255, 60, 60))
    thumbs.append(t)
json.dump(res, open(out, "w"), separators=(",", ":"))
cols = 5; tw, th = thumbs[0].size; rows = (len(thumbs) + cols - 1) // cols
S = Image.new("RGB", (cols * tw, rows * th), "white")
for i, t in enumerate(thumbs): S.paste(t, ((i % cols) * tw, (i // cols) * th))
S.save(sheet, quality=78)
bad = [k for k, v in res.items() if not v["ok"]]
print(len(res), "scenes;", len(bad), "fail:", bad)
