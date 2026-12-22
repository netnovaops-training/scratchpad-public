"""WAND-12-21: fake panning camera for the wand-scan tests.

Makes a Letter test page (1700x2200, 200 dpi: words, a table, 20 round target marks, a blank patch), lays it on a
wood table, then films it like a phone held over the paper: 6 stops in the wand order (top-left, top-right,
middle-right, middle-left, bottom-left, bottom-right), each stop = focus ramp (blurry -> sharp) then steady sharp
frames, moves between stops with motion blur. Every stop has its own slight tilt (perspective) and rotation, plus a
vignette and uneven room light, so the pieces really differ like a real phone's.

Out (next to this file): wandcam.mjpeg (portrait 720x1280 JPEG frames, Chrome plays .mjpeg at 30 fps and loops),
wandpage.png (the source page), wandcam.json (per-frame blur, stop list, landmark positions, sharp reference frames).
Run: python make_wandcam.py   (needs numpy, opencv-python, pillow)
Outcome 12-21: see README "WAND" section for the numbers this video produced.
"""
import json, math, os, random
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
PW, PH, DPI = 1700, 2200, 200
FW, FH = 720, 1280                     # portrait phone frame
VIEW_IN = 5.4                          # the frame shows 5.4 in of paper across (phone ~ a hand above it)
RAMP, STILL, MOVE = 18, 36, 24         # frames: focus ramp, sharp hold, move (30 fps)
STOPS = [("TL", 2.1, 4.3), ("TR", 6.4, 4.3), ("MR", 6.4, 5.5), ("ML", 2.1, 5.5), ("BL", 2.1, 6.7), ("BR", 6.4, 6.7)]
WORDS = ("paper bill county office water rent payment notice account balance date total amount street phone "
         "appointment doctor clinic print copy family mom letter form please return signed due monday tuesday "
         "friday january march april review check number service village city state program benefit card").split()


def landmarks():
    xs, ys = [230, 640, 1060, 1470], [330, 740, 1150, 1560, 1970]
    return [(x + (17 * i) % 40 - 20, y + (29 * i) % 50 - 25) for i, (y, x) in enumerate((y, x) for y in ys for x in xs)]


def make_page():
    rnd = random.Random(7)
    im = Image.new("L", (PW, PH), 246)
    dr = ImageDraw.Draw(im)
    f_t = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 64)
    f_b = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 30)
    f_s = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 34)
    dr.text((150, 130), "Wand Scan Test Page", font=f_t, fill=20)
    dr.text((150, 215), "County Water Office  -  Account 48-2219-7  -  Dec 21", font=f_s, fill=40)
    y = 290
    while y < 2050:
        if 1180 <= y < 1420:               # a table
            for r in range(5):
                for c in range(4):
                    x0, y0 = 150 + c * 350, y + r * 46
                    dr.rectangle([x0, y0, x0 + 350, y0 + 46], outline=60, width=2)
                    dr.text((x0 + 12, y0 + 8), f"{rnd.choice(WORDS)} {rnd.randint(10, 990)}", font=f_b, fill=30)
            y += 5 * 46 + 30
            continue
        x = 150
        right = 1000 if 1560 <= y < 1820 else 1550  # blank patch on the lower right
        while True:
            w = rnd.choice(WORDS) + (str(rnd.randint(1, 99)) if rnd.random() < .12 else "")
            tw = dr.textlength(w + " ", font=f_b)
            if x + tw > right:
                break
            dr.text((x, y), w, font=f_b, fill=25)
            x += tw
        y += 46 if rnd.random() > .15 else 80
    for (x, y) in landmarks():               # round target marks on a clear patch
        dr.rectangle([x - 34, y - 34, x + 34, y + 34], fill=246)
        dr.ellipse([x - 24, y - 24, x + 24, y + 24], outline=0, width=5)
        dr.line([x - 30, y, x + 30, y], fill=0, width=3)
        dr.line([x, y - 30, x, y + 30], fill=0, width=3)
        dr.ellipse([x - 5, y - 5, x + 5, y + 5], fill=0)
    return np.array(im)


def make_scene(page):
    rng = np.random.default_rng(3)
    SW, SH = 4200, 4800
    yy, xx = np.mgrid[0:SH, 0:SW].astype(np.float32)
    grain = np.sin(xx / 23.0 + 3 * np.sin(yy / 310.0)) * 14 + np.sin(xx / 7.3 + yy / 900.0) * 6
    wood = np.clip(96 + grain + rng.normal(0, 6, (SH, SW)), 40, 150).astype(np.float32)
    ang, ox, oy = 1.2, 1250.0, 1300.0
    A = cv2.getRotationMatrix2D((PW / 2, PH / 2), ang, 1.0)
    A[0, 2] += ox; A[1, 2] += oy
    sh = cv2.warpAffine(np.full((PH, PW), 255, np.uint8), A, (SW, SH))
    sh = cv2.GaussianBlur(np.roll(np.roll(sh, 14, 0), 10, 1), (0, 0), 12).astype(np.float32) / 255
    wood *= 1 - .45 * sh
    pm = cv2.warpAffine(np.full((PH, PW), 255, np.uint8), A, (SW, SH), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
    pg = cv2.warpAffine(page, A, (SW, SH), flags=cv2.INTER_LINEAR).astype(np.float32)
    scene = wood * (1 - pm) + pg * pm
    return scene, A


def pose_quad(A, cx_in, cy_in, rot, tilt):
    """Scene quad seen by the frame: centre (page inches), rotation (deg), tilt = 4 corner nudges (fraction)."""
    c = A @ np.array([cx_in * DPI, cy_in * DPI, 1.0])
    w = VIEW_IN * DPI; h = w * FH / FW
    pts = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    pts = pts + np.array(tilt).reshape(4, 2) * np.array([w, h])
    r = math.radians(rot + 1.2)
    R = np.array([[math.cos(r), -math.sin(r)], [math.sin(r), math.cos(r)]])
    return (pts @ R.T + c).astype(np.float32)


def render(scene, quad, light, sigma, motion, rng):
    H = cv2.getPerspectiveTransform(quad, np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]))
    f = cv2.warpPerspective(scene, H, (FW, FH), flags=cv2.INTER_LINEAR, borderValue=90)
    yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float32)
    r2 = ((xx - FW / 2) / (FW / 2)) ** 2 + ((yy - FH / 2) / (FH / 2)) ** 2
    f = f * (1 - .16 * r2) * light
    if motion[0] > 1.5:
        L = int(round(motion[0])); k = np.zeros((L * 2 + 1, L * 2 + 1), np.float32)
        dx, dy = math.cos(motion[1]), math.sin(motion[1])
        for t in np.linspace(-L / 2, L / 2, L * 3):
            k[int(round(L + t * dy)), int(round(L + t * dx))] = 1
        f = cv2.filter2D(f, -1, k / k.sum())
    if sigma > .05:
        f = cv2.GaussianBlur(f, (0, 0), sigma)
    f = f + rng.normal(0, 2.2, f.shape)
    g = np.clip(f, 0, 255).astype(np.uint8)
    return cv2.cvtColor(cv2.merge([g, g, g]), cv2.COLOR_RGB2BGR) * np.array([1.0, 0.98, 0.93])  # warm room light


def main():
    page = make_page()
    cv2.imwrite(os.path.join(HERE, "wandpage.png"), page)
    scene, A = make_scene(page)
    globals()['A'] = A
    rng = np.random.default_rng(11)
    prand = random.Random(5)
    poses = []
    for name, cx, cy in STOPS:
        tilt = [prand.uniform(-.025, .025) for _ in range(8)]
        poses.append(dict(name=name, cx=cx, cy=cy, rot=prand.uniform(-2.2, 2.2), tilt=tilt,
                          light=prand.uniform(.88, 1.04)))
    frames, meta = [], []
    out = open(os.path.join(HERE, "wandcam.mjpeg"), "wb")
    sharp_ref = {}

    def emit(p, sigma, motion, kind, stop):
        q = pose_quad(A, p["cx"], p["cy"], p["rot"], p["tilt"])
        img = render(scene, q, p["light"], sigma, motion, rng).astype(np.uint8)
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 84])
        out.write(buf.tobytes())
        i = len(meta)
        blur = max(sigma, motion[0] / 3)
        meta.append(dict(i=i, kind=kind, stop=stop, sigma=round(sigma, 2), motion=round(motion[0], 1), blur=round(blur, 2), q=[round(float(v), 3) for v in q.ravel()]))
        if kind == "still" and stop not in sharp_ref:
            sharp_ref[stop] = i
            with open(os.path.join(HERE, f"wandref_{stop}.jpg"), "wb") as fh:
                fh.write(buf.tobytes())

    for s, p in enumerate(poses):
        ramp = RAMP + (24 if s == 0 else 0)
        for k in range(ramp):
            emit(p, 4.5 * (1 - k / ramp), (0, 0), "ramp", s)
        for k in range(STILL):
            j = dict(p, cx=p["cx"] + rng.normal(0, .004), cy=p["cy"] + rng.normal(0, .004))
            emit(j, 0.0, (0, 0), "still", s)
        if s + 1 < len(poses):
            n = poses[s + 1]
            prev = None
            for k in range(1, MOVE + 1):
                t = k / (MOVE + 1); e = t * t * (3 - 2 * t)
                mid = {key: (p[key] * (1 - e) + n[key] * e) for key in ("cx", "cy", "rot", "light")}
                mid["tilt"] = [a * (1 - e) + b * e for a, b in zip(p["tilt"], n["tilt"])]
                cpt = np.array([mid["cx"], mid["cy"]])
                spd = 0 if prev is None else np.linalg.norm(cpt - prev) * FW / VIEW_IN
                ang = 0 if prev is None else math.atan2(cpt[1] - prev[1], cpt[0] - prev[0])
                prev = cpt
                emit(mid, 0.0, (spd * .7, ang), "move", s)
    out.close()
    info = dict(fw=FW, fh=FH, fps=30, frames=len(meta), stops=[p["name"] for p in poses], landmarks=landmarks(),
                page=[PW, PH], sharp_ref=sharp_ref, A=A.tolist(), meta=meta)
    json.dump(info, open(os.path.join(HERE, "wandcam.json"), "w"))
    print("frames", len(meta), "seconds", round(len(meta) / 30, 1),
          "MB", round(os.path.getsize(os.path.join(HERE, "wandcam.mjpeg")) / 1e6, 1))
    # how well a Laplacian score separates blurry from sharp (the test relies on this)
    def lv(img): return cv2.Laplacian(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var()
    for sg in (0, .8, 1.5, 3):
        p = poses[0]
        print("sigma", sg, "lapvar", round(lv(render(scene, pose_quad(A, p["cx"], p["cy"], p["rot"], p["tilt"]),
                                                     p["light"], sg, (0, 0), rng).astype(np.uint8)), 1))


if __name__ == "__main__":
    main()
