"""Print sayings on the blank sign cut-outs (Jason 12-17: inspirational, pet warnings, camera / no trespassing).
Finds the sign face from the cut-out's alpha: the rows where the object is at least 60% of its widest, the columns it
covers there, inset 13%. Text colour from the face's brightness (light face: dark brown; dark or red face: cream).
Font: handwritten for the friendly signs, bold block letters for warnings. Each saying goes on the sign styles that
suit it. Usage: sign_text.py CUT_DIR OUT_DIR  ->  sign-<saying-slug>~<style>.webp"""
import sys, pathlib, re
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageStat
FRIENDLY = ["sign-wood-stake", "sign-wood-arrow", "sign-slate", "sign-oval-cream"]
WARN = ["sign-metal-yard", "sign-metal-red", "sign-wood-stake"]
SAY = {  # saying: (font kind, styles)
 "Bloom where you are planted": ("hand", FRIENDLY), "Grow with love": ("hand", FRIENDLY), "Bees welcome": ("hand", FRIENDLY),
 "Garden for All": ("hand", FRIENDLY), "Dig in": ("hand", FRIENDLY), "Home grown happiness": ("hand", FRIENDLY),
 "Beware of dog": ("block", WARN), "Please keep pets off the lawn": ("block", WARN), "Slow: kids and pets at play": ("block", WARN),
 "Smile, you are on camera": ("block", WARN), "No trespassing": ("block", WARN), "Video surveillance": ("block", WARN),
}
FONTS = {"hand": "C:/Windows/Fonts/segoeprb.ttf", "block": "C:/Windows/Fonts/arialbd.ttf"}
src, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)


def face(im):
    a = np.asarray(im.split()[-1]) > 128; w = a.sum(axis=1)
    rows = np.where(w >= .6 * w.max())[0]; r0, r1 = rows.min(), rows.max()
    cols = np.where(a[r0:r1 + 1].mean(axis=0) > .6)[0]; c0, c1 = cols.min(), cols.max()
    dx, dy = (c1 - c0) * .13, (r1 - r0) * .13
    return int(c0 + dx), int(r0 + dy), int(c1 - dx), int(r1 - dy)


def fit(d, text, box, path):
    """Largest size where the text, wrapped to 1-3 lines, fits the box."""
    x0, y0, x1, y1 = box; W, H = x1 - x0, y1 - y0
    words = text.split()
    for size in range(int(H * .5), 10, -2):
        f = ImageFont.truetype(path, size)
        for n in (1, 2, 3):
            per = -(-len(words) // n); lines = [" ".join(words[i:i + per]) for i in range(0, len(words), per)]
            ws = [d.textlength(l, font=f) for l in lines]; lh = size * 1.15
            if max(ws) <= W and lh * len(lines) <= H: return f, lines, lh
    return None


made = 0
for say, (kind, styles) in SAY.items():
    slug = re.sub(r"[^a-z0-9]+", "-", say.lower()).strip("-")
    for st in styles:
        for f in sorted(src.glob(st + "~*.webp")):
            im = Image.open(f).convert("RGBA"); box = face(im)
            if box[2] - box[0] < 60 or box[3] - box[1] < 30: continue
            lum = ImageStat.Stat(im.convert("L").crop(box)).mean[0]; red = st.endswith("red")
            col = (250, 244, 228) if lum < 120 or red else (58, 40, 26)
            d = ImageDraw.Draw(im); r = fit(d, say.upper() if kind == "block" else say, box, FONTS[kind])
            if not r: continue
            fnt, lines, lh = r; y = (box[1] + box[3]) / 2 - lh * len(lines) / 2
            for l in lines:
                d.text(((box[0] + box[2]) / 2, y + lh / 2), l, font=fnt, fill=col, anchor="mm"); y += lh
            im.save(out / f"sign-{slug}~{f.stem.replace('sign-', '')}.webp", "WEBP", quality=82); made += 1
print(made, "signs")
