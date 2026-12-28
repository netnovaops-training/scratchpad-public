"""portfolio_card.py (2026-12-22): render a graded "paper" card for one photo from its judgement JSON.

Jason 12-22: "pre-rendered graded images like A, B, C, D, F with pluses, minuses, with gold colors, red colors, like
trophies ... and the stars"; "a repeatable script that outputs the same image" from JSON/MD. Same JSON in = same image
out (no randomness, no clock). Two styles: "teacher" (red pen on paper) and "clean" (portfolio side panel).
Badges (A+ .. F-, gold/silver/bronze/red) are drawn once into BADGES and reused.
Judgement JSON: {sha, rel, title, subject, score, letter, grade ("A-"), parts {sharp, light, aesthetic, subject, camera},
notes [{"text", "x", "y"}] (margin notes, x/y = 0..1 on the photo), comment, assignment}
Usage: python portfolio_card.py JUDGEMENT.json OUTDIR      (writes <sha12>-teacher.jpg and <sha12>-clean.jpg)
"""
import json, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

PHOTOS = os.environ.get("PORTFOLIO_PHOTOS", r"\\192.168.1.68\home\Photos")
BADGES = os.environ.get("PORTFOLIO_BADGES", r"M:\photo-convert\portfolio\badges")
F = r"C:\Windows\Fonts"
INK, PAPER, RED, LINE = (34, 34, 40), (250, 247, 238), (200, 30, 36), (196, 214, 236)
METAL = {"A": [(255, 236, 140), (212, 160, 23), (150, 100, 0)],      # gold trophy
         "B": [(245, 245, 250), (176, 182, 194), (110, 116, 128)],    # silver
         "C": [(244, 196, 150), (184, 115, 51), (120, 70, 25)],       # bronze
         "D": [(255, 160, 150), (205, 60, 50), (130, 20, 20)],        # red
         "F": [(255, 130, 130), (180, 20, 30), (100, 0, 10)]}
STARS = {"A": 5, "B": 4, "C": 3, "D": 2, "F": 1}


def font(name, size):
    return ImageFont.truetype(os.path.join(F, name), size)


def grade_of(j):
    """Letter with +/-: thirds of the band between this letter's floor and the next one (library thresholds)."""
    return j.get("grade") or j["letter"]


def badge(grade, size=360):
    """Round medal with ribbon, metal gradient by letter, big grade text. Cached as PNG (RGBA)."""
    os.makedirs(BADGES, exist_ok=True)
    p = os.path.join(BADGES, f"{grade.replace('+', 'plus').replace('-', 'minus')}-{size}.png")
    if os.path.exists(p):
        return Image.open(p).convert("RGBA")
    L = grade[0]
    hi, mid, lo = METAL[L]
    S = size * 2                                            # draw at 2x, shrink for smooth edges
    im = Image.new("RGBA", (S, int(S * 1.25)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    rib = (RED if L in "DF" else (30, 70, 160))
    d.polygon([(S * .30, S * .80), (S * .18, S * 1.22), (S * .33, S * 1.12), (S * .42, S * 1.25), (S * .50, S * .85)], fill=rib)
    d.polygon([(S * .70, S * .80), (S * .82, S * 1.22), (S * .67, S * 1.12), (S * .58, S * 1.25), (S * .50, S * .85)], fill=rib)
    for k in range(60):                                     # radial metal gradient
        t = k / 59
        col = tuple(int(lo[i] + (hi[i] - lo[i]) * t) if t < .5 else int(mid[i] + (hi[i] - mid[i]) * (t - .5) * 2) for i in range(3))
        r = S * .48 * (1 - t * .55)
        d.ellipse([S / 2 - r, S / 2 - r - t * S * .04, S / 2 + r, S / 2 + r - t * S * .04], fill=col)
    d.ellipse([S * .06, S * .06, S * .94, S * .94], outline=lo, width=int(S * .025))
    d.ellipse([S * .12, S * .12, S * .88, S * .88], outline=hi, width=int(S * .012))
    g = font("georgiab.ttf", int(S * (.46 if len(grade) == 1 else .40)))
    tw = d.textlength(grade, font=g)
    d.text((S / 2 - tw / 2 + S * .012, S * .23 + S * .012), grade, font=g, fill=(0, 0, 0, 90))
    d.text((S / 2 - tw / 2, S * .23), grade, font=g, fill=(255, 255, 255) if L in "DF" else lo)
    im = im.resize((size, int(size * 1.25)), Image.LANCZOS)
    im.save(p)
    return im


def stars(d, x, y, n, size, on=(232, 170, 20), off=(210, 205, 195)):
    import math
    for k in range(5):
        cx, cy, pts = x + k * size * 1.15 + size / 2, y + size / 2, []
        for i in range(10):
            r = size / 2 if i % 2 == 0 else size / 4.6
            a = -math.pi / 2 + i * math.pi / 5
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        d.polygon(pts, fill=on if k < n else off)


def load_photo(j, w, h):
    im = ImageOps.exif_transpose(Image.open(os.path.join(PHOTOS, j["rel"].replace("/", os.sep)))).convert("RGB")
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def wrap(d, text, f, width):
    out, line = [], ""
    for w_ in text.split():
        t = (line + " " + w_).strip()
        if d.textlength(t, font=f) > width and line:
            out.append(line); line = w_
        else:
            line = t
    return out + ([line] if line else [])


def fit(d, text, face, size, width, height, step=1.1):
    """Largest font (down from size) whose wrapped text fits the box, so a comment is never cut mid-sentence."""
    while True:
        f = font(face, size)
        lines = wrap(d, text, f, width)
        if len(lines) * size * (1.25 if "georgia" in face else step) <= height or size <= 22:
            return f, lines
        size -= 2


def teacher(j, out):
    W, H = 1600, 2000
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    for y in range(260, H, 56):                              # ruled paper + margin line
        d.line([(0, y), (W, y)], fill=LINE, width=2)
    d.line([(150, 0), (150, H)], fill=(235, 150, 150), width=3)
    hand, title = font("Inkfree.ttf", 54), font("georgiab.ttf", 64)
    d.text((190, 70), j.get("assignment", "Photo assignment"), font=title, fill=INK)
    sub, fs = f"{j['subject'].capitalize()}  ·  {j.get('taken', '')}", font("georgia.ttf", 40)
    d.text((190, 160), sub, font=fs, fill=(90, 90, 100))
    for k, line in enumerate(wrap(d, j.get("title", ""), font("georgiai.ttf", 46), W - 190 - 440)[:2]):
        d.text((190, 215 + k * 52), line, font=font("georgiai.ttf", 46), fill=INK)
    ph = load_photo(j, 960, 1080)
    px, py = 190, 300
    shadow = Image.new("RGBA", (ph.width + 40, ph.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rectangle([20, 20, ph.width + 20, ph.height + 20], fill=(0, 0, 0, 110))
    im.paste(shadow.filter(ImageFilter.GaussianBlur(14)), (px - 6, py + 4), shadow.filter(ImageFilter.GaussianBlur(14)))
    d.rectangle([px - 14, py - 14, px + ph.width + 14, py + ph.height + 14], fill=(255, 255, 255))
    im.paste(ph, (px, py))
    d.rectangle([px + ph.width / 2 - 70, py - 34, px + ph.width / 2 + 70, py + 6], fill=(240, 228, 170))   # tape
    note_x, hand_n = px + ph.width + 60, font("Inkfree.ttf", 46)
    ny = py + 160                                            # first note sits below the medal + ribbon
    # sorted top-to-bottom by the spot they point at, so the red arrows never cross
    for n in sorted(j.get("notes", [])[:4], key=lambda n: n.get("y", .5)):
        tx, ty = px + n.get("x", .8) * ph.width, py + n.get("y", .5) * ph.height
        ny = max(ny, min(ty - 25, H - 900))
        lines = wrap(d, n["text"], hand_n, W - note_x - 30)[:4]
        for line_k, line in enumerate(lines):
            d.text((note_x, ny + line_k * 50), line, font=hand_n, fill=RED)
        d.line([(note_x - 12, ny + 28), (tx, ty)], fill=RED, width=5)
        d.ellipse([tx - 10, ty - 10, tx + 10, ty + 10], outline=RED, width=5)
        ny += len(lines) * 50 + 40
    g = grade_of(j)
    b = badge(g, 330)
    im.paste(b, (W - b.width - 40, 20), b)
    d.ellipse([W - 400, 10, W - 20, 400], outline=RED, width=7)    # red-pen circle around the medal
    y0 = py + ph.height + 60
    parts = j["parts"]
    row = "   ".join(f"{k.capitalize()} {round(parts[k] * 10)}/10" for k in ("sharp", "light", "aesthetic", "subject") if k in parts)
    d.text((190, y0), row.replace("Aesthetic", "Look"), font=font("Inkfree.ttf", 58), fill=RED)
    stars(d, 190, y0 + 95, STARS[j["letter"]], 70)
    d.text((620, y0 + 95), f"{j['score']}/100", font=font("georgiab.ttf", 70), fill=INK)
    f, lines = fit(d, "“" + j["comment"] + "”", "Inkfree.ttf", 60, W - 260, H - (y0 + 210) - 40)
    for k, line in enumerate(lines):
        d.text((190, y0 + 210 + k * f.size * 1.1), line, font=f, fill=RED)
    im.save(os.path.join(out, f"{j['sha'][:12]}-teacher.jpg"), quality=90)


def clean(j, out):
    W, H = 2400, 1350
    ph = load_photo(j, 1700, 1350)
    im = Image.new("RGB", (W, H), (18, 18, 22))
    bg = ph.resize((W, H)).filter(ImageFilter.GaussianBlur(40)).point(lambda v: v * .35)
    im.paste(bg)
    im.paste(ph, ((1700 - ph.width) // 2, (H - ph.height) // 2))
    d = ImageDraw.Draw(im, "RGBA")
    d.rectangle([1700, 0, W, H], fill=(14, 14, 18, 235))
    b = badge(grade_of(j), 300)
    im.paste(b, (1700 + (700 - b.width) // 2, 60), b)
    stars(d, 1795, 470, STARS[j["letter"]], 82, off=(70, 70, 78))
    d.text((1780, 580), f"{j['score']} / 100   ·   {j['subject']}", font=font("arialbd.ttf", 44), fill=(235, 235, 240))
    y = 670
    for k in ("sharp", "light", "aesthetic", "subject"):
        if k not in j["parts"]:
            continue
        v = j["parts"][k]
        d.text((1780, y), k.replace("aesthetic", "look").capitalize(), font=font("arial.ttf", 36), fill=(190, 190, 200))
        d.rounded_rectangle([1990, y + 8, 2320, y + 34], 12, fill=(60, 60, 68))
        d.rounded_rectangle([1990, y + 8, 1990 + 330 * v, y + 34], 12, fill=METAL[j["letter"]][1])
        y += 62
    f, lines = fit(d, j["comment"], "georgiai.ttf", 40, 580, H - (y + 30) - 50)
    for k, line in enumerate(lines):
        d.text((1780, y + 30 + k * f.size * 1.25), line, font=f, fill=(225, 225, 230))
    im.convert("RGB").save(os.path.join(out, f"{j['sha'][:12]}-clean.jpg"), quality=90)


if __name__ == "__main__":
    j = json.load(open(sys.argv[1], encoding="utf-8"))
    os.makedirs(sys.argv[2], exist_ok=True)
    teacher(j, sys.argv[2]); clean(j, sys.argv[2])
    print("ok", j["sha"][:12])
