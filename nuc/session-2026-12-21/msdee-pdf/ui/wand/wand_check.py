"""WAND-12-21: checks a stitched wand page against the test page (used by wand_dev_test.py and wand_test.py).

landmarks(): the 20 round target marks, found by template matching near where they belong -> pixel errors.
seams(): misfit inside the overlaps vs single-piece areas (ghosting), and paper-light steps across piece borders.
sharp(): each caught piece vs the sharp reference frame of the stop it came from (Laplacian variance ratio).
"""
import base64, json, os
import numpy as np, cv2

HERE = os.path.dirname(os.path.abspath(__file__))
INFO = json.load(open(os.path.join(HERE, "wandcam.json")))


def from_url(url):
    b = base64.b64decode(url.split(",", 1)[1])
    return cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_GRAYSCALE)


def landmarks(st):
    src = cv2.imread(os.path.join(HERE, "wandpage.png"), cv2.IMREAD_GRAYSCALE)
    if st.shape != src.shape:
        st = cv2.resize(st, (src.shape[1], src.shape[0]), interpolation=cv2.INTER_AREA)
    errs = []
    for (x, y) in INFO["landmarks"]:
        t = src[y - 40:y + 40, x - 40:x + 40]
        R = 45
        win = st[max(0, y - 40 - R):y + 40 + R, max(0, x - 40 - R):x + 40 + R]
        if win.shape[0] < 80 or win.shape[1] < 80:
            errs.append(99.0); continue
        r = cv2.matchTemplate(win, t, cv2.TM_CCOEFF_NORMED)
        _, mv, _, ml = cv2.minMaxLoc(r)
        px, py = float(ml[0]), float(ml[1])
        if 0 < ml[0] < r.shape[1] - 1:   # sub-pixel peak
            a, b, c = r[ml[1], ml[0] - 1], r[ml[1], ml[0]], r[ml[1], ml[0] + 1]; px += .5 * (a - c) / (a - 2 * b + c + 1e-9)
        if 0 < ml[1] < r.shape[0] - 1:
            a, b, c = r[ml[1] - 1, ml[0]], r[ml[1], ml[0]], r[ml[1] + 1, ml[0]]; py += .5 * (a - c) / (a - 2 * b + c + 1e-9)
        fx = px + max(0, x - 40 - R) + 40; fy = py + max(0, y - 40 - R) + 40
        errs.append(round(float(np.hypot(fx - x, fy - y)), 2) if mv > 0.5 else 99.0)
    return errs


def seams(st, foot):
    src = cv2.imread(os.path.join(HERE, "wandpage.png"), cv2.IMREAD_GRAYSCALE).astype(np.float32)
    st = st.astype(np.float32)
    A = np.vstack([src.ravel(), np.ones(src.size)]).T
    a, b = np.linalg.lstsq(A[::7], st.ravel()[::7], rcond=None)[0]
    diff = np.abs(st - (a * src + b))
    cnt = np.zeros(src.shape, np.uint8)
    for q in foot:
        m = np.zeros(src.shape, np.uint8)
        cv2.fillPoly(m, [np.array([[p["x"], p["y"]] for p in q], np.int32)], 1)
        cnt += m
    one, many = diff[cnt == 1], diff[cnt >= 2]
    ghost = float(many.mean() / max(one.mean(), 1e-6)) if many.size and one.size else 1.0
    steps = []   # paper light just inside vs just outside each piece border
    paper = src > 200
    for q in foot:
        m = np.zeros(src.shape, np.uint8)
        cv2.fillPoly(m, [np.array([[p["x"], p["y"]] for p in q], np.int32)], 1)
        inn = cv2.erode(m, np.ones((15, 15))) ^ cv2.erode(m, np.ones((45, 45)))
        out = cv2.dilate(m, np.ones((45, 45))) ^ cv2.dilate(m, np.ones((15, 15)))
        i, o = (inn > 0) & paper & (cnt >= 1), (out > 0) & paper & (cnt >= 1)
        if i.sum() > 500 and o.sum() > 500:
            steps.append(round(float(abs(np.median(st[i]) - np.median(st[o]))), 1))
    return round(ghost, 2), steps, round(float(diff.mean()), 2)


def sharp(pieces):
    """pieces: {n: (grey array)} -> {n: (stop, ratio)}; ratio = Laplacian var of piece / sharp frame of that stop."""
    refs = [cv2.imread(os.path.join(HERE, f"wandref_{i}.jpg"), cv2.IMREAD_GRAYSCALE) for i in range(6)]
    lv = lambda g: cv2.Laplacian(g, cv2.CV_64F).var()
    out = {}
    for n, g in pieces.items():
        small = cv2.resize(g, (180, 320), interpolation=cv2.INTER_AREA).astype(np.float32)
        d = [float(np.mean((cv2.resize(r, (180, 320), interpolation=cv2.INTER_AREA).astype(np.float32) - small) ** 2)) for r in refs]
        s = int(np.argmin(d))
        out[n] = (s, round(lv(g) / lv(refs[s]), 2))
    return out


def truth(pieces_grey, page_info):
    """Ground truth from the generator: where each caught piece really sits. Splits the error into
    registration (piece -> page-so-far) and page outline (the 4 corners). Returns printable lines."""
    data = open(os.path.join(HERE, "wandcam.mjpeg"), "rb").read()
    thumbs, i = [], 0
    while True:
        s = data.find(b"\xff\xd8", i)
        if s < 0: break
        e = data.find(b"\xff\xd9", s)
        thumbs.append(cv2.resize(cv2.imdecode(np.frombuffer(data[s:e + 2], np.uint8), 0), (72, 128), interpolation=cv2.INTER_AREA).astype(np.float32))
        i = e + 2
    Tm = np.stack(thumbs)
    A3 = np.vstack([np.array(INFO["A"]), [0, 0, 1]])
    FW, FH = INFO["fw"], INFO["fh"]

    def T(fi, w):   # frame (w px wide) -> page px
        q = np.array(INFO["meta"][fi]["q"], np.float32).reshape(4, 2)
        Hs = cv2.getPerspectiveTransform(q, np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]))
        return np.linalg.inv(A3) @ np.linalg.inv(Hs) @ np.diag([FW / w, FW / w, 1])

    def apply(H, pts):
        p = np.c_[pts, np.ones(len(pts))] @ H.T; return p[:, :2] / p[:, 2:]
    out, Ts = [], []
    for n in sorted(pieces_grey, key=int):
        g = cv2.resize(pieces_grey[n], (72, 128), interpolation=cv2.INTER_AREA).astype(np.float32)
        fi = int(((Tm - g) ** 2).mean((1, 2)).argmin())
        Ts.append((n, fi))
    P = page_info["pieces"]; w, h = P[0]["w"], P[0]["h"]
    T1 = T(Ts[0][1], w)
    grid = np.array([[x, y] for x in np.linspace(0, w, 5) for y in np.linspace(0, h, 5)])
    for (n, fi), p in zip(Ts, P):
        Happ = np.array(p["H"]).reshape(3, 3)
        Htrue = np.linalg.inv(T1) @ T(fi, w)
        err = np.linalg.norm(apply(Happ, grid) - apply(Htrue, grid), axis=1)
        out.append(f"piece {n} frame {fi} ({INFO['meta'][fi]['kind']} blur {INFO['meta'][fi]['blur']}) how {p['how']}: "
                   f"registration err mosaic px mean {err.mean():.2f} max {err.max():.2f}")
    if page_info.get("q"):
        tq = apply(np.linalg.inv(T1), np.array([[0, 0], [1700, 0], [1700, 2200], [0, 2200]]))
        aq = np.array([[c["x"], c["y"]] for c in page_info["q"]])
        out.append("page corners app vs true (mosaic px): " + ", ".join(f"{np.linalg.norm(a - t):.1f}" for a, t in zip(aq, tq)))
        out.append("mosaic px per page px: %.3f" % (np.linalg.norm(tq[1] - tq[0]) / 1700))
    return out
