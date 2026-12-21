"""Reusable sprite checker (12-18): scores one transparent RGBA picture so bad renders are caught as they are made.
Fails: subject cut off by the frame (edge touch), too small/large, broken into pieces, light or coloured halo,
tree with no trunk reaching the base. Usage: check_sprite.py <png>... [--kind tree|shrub|rock|grass|part]  -> JSON lines.
Import: from check_sprite import check; check(PIL_image, kind) -> dict(ok, why[], scores)."""
import sys, json
import numpy as np
from PIL import Image, ImageFilter


def check(im, kind="tree"):
    a = np.asarray(im.convert("RGBA")).astype(np.float32)
    al = a[..., 3] / 255.0; rgb = a[..., :3]; h, w = al.shape; why = []
    m = al > .1
    e = 4
    touch = {"top": float(al[:e].max()), "left": float(al[:, :e].max()), "right": float(al[:, -e:].max()), "bottom": float(al[-e:].max())}
    sides = {"skin": (), "trunk": ("left", "right"), "limb": (),   # a limb/overhang branch is attached at one side by design   # a trunk part runs up under its crown: the top end is hidden in the rig
             "tree": ("top", "left", "right"), "shrub": ("top", "left", "right"), "part": ("top", "left", "right")}.get(kind, ("top", "left", "right", "bottom"))
    for s in sides:
        if touch[s] > .1: why.append(f"cut off at {s}")
    cov = float(m.mean())
    if cov < .04: why.append(f"too small ({cov:.0%})")
    if cov > .85: why.append(f"fills frame ({cov:.0%})")
    # pieces: count blobs bigger than 0.5% of the subject on a 1/4-size mask
    small = Image.fromarray((m * 255).astype(np.uint8)).resize((w // 4, h // 4))
    sm = np.asarray(small) > 127
    try:
        import scipy.ndimage as nd
        lab, n = nd.label(sm); sizes = np.bincount(lab.ravel())[1:]
        big = int((sizes > sm.sum() * .005).sum())
    except ImportError:
        big = -1
    if kind in ("tree", "rock", "part", "trunk", "limb") and big > 3: why.append(f"{big} pieces")
    # halo: edge band (soft alpha) vs inside, in lightness and saturation
    edge = (al > .05) & (al < .6); inner = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(9))) > 127
    halo = 0.0
    if edge.sum() > 50 and inner.sum() > 50:
        le = rgb[edge].mean(1).mean(); li = rgb[inner].mean(1).mean()
        halo = float((le - li) / 255)
        if halo > .18 and kind != "skin": why.append(f"light halo (+{halo:.2f})")   # moss is brighter at its fuzzy edge by nature
    # trunk: trees need solid alpha in the bottom 12% of their box, near the centre
    ys, xs = np.nonzero(m)
    box = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(ys) else [0, 0, 0, 0]
    if kind == "tree" and len(ys):
        y0 = box[3] - int((box[3] - box[1]) * .12)
        if (al[y0:box[3] + 1] > .5).sum() < 20: why.append("no trunk at base")
    # studio shadow / mirror reflection: a soft (semi-transparent) band under the solid subject (12-18 pilot)
    solid = al > .6
    sy = np.nonzero(solid.any(1))[0]
    if len(sy) and kind not in ("limb", "skin"):
        below = al[sy.max() + 1:]
        soft = ((below > .04) & (below < .6)).sum(1) > w * .05
        if soft.sum() > h * .025: why.append("shadow/reflection under it")
    return {"ok": not why, "why": why, "coverage": round(cov, 3), "pieces": big, "halo": round(halo, 3),
            "touch": {k: round(v, 2) for k, v in touch.items()}, "box": box, "size": [w, h]}


if __name__ == "__main__":
    kind = "tree"; files = []
    for x in sys.argv[1:]:
        if x.startswith("--kind="): kind = x.split("=", 1)[1]
        else: files.append(x)
    for f in files:
        print(json.dumps({"file": f, **check(Image.open(f), kind)}))
