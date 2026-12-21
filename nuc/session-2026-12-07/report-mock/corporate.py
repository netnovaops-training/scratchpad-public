"""Corporate space props (2026-12-07, Jason: "business designs that imagine space with that corporate design:
dramatic light edges, soft and sharp colours of the universe, mostly blue red yellow purple; honeycombs and geometric
designs in matte black or spacecraft titanium with colour; like CNC parts, heavy but not too thick, at an acute angle
and tilted off the z axis; portfolio quality").

Not drawn by a language model: each prop is a real 3D solid (bevelled prisms, frustums, bipyramids) built here,
tilted, projected orthographically and flat-shaded from a key light at the upper left. Silhouette edges that face the
coloured rim light get a two-layer glow stroke (wide faint + thin bright), the same trick the neon pack uses, so the
output stays inside the prop allow-list (no gradients or filters) and the black-and-white print view still works.

Usage: py corporate.py OUT.json   (writes the pack; the gallery is built by build_all.py)
"""
import json
import math
import sys

ACC = {"blue": "#3d7bff", "red": "#ff3b4e", "yellow": "#ffc53d", "purple": "#9b5cff"}
MAT = {"black": (34, 36, 46), "graphite": (70, 75, 90), "titanium": (168, 175, 190)}
AZ, EL = math.radians(-38), math.radians(28)          # camera azimuth / elevation


def norm(v):
    m = math.sqrt(sum(c * c for c in v)) or 1
    return tuple(c / m for c in v)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


F = norm((math.cos(EL) * math.cos(AZ), math.cos(EL) * math.sin(AZ), math.sin(EL)))   # towards the viewer
R = norm((-math.sin(AZ), math.cos(AZ), 0))
U = norm(cross(F, R))
if U[2] < 0:
    U = tuple(-c for c in U)
KEY = norm(tuple(-0.55 * r + 0.85 * u + 0.45 * f for r, u, f in zip(R, U, F)))    # upper left, front
RIM = norm(tuple(0.8 * r + 0.25 * u - 0.55 * f for r, u, f in zip(R, U, F)))      # behind, right


def rot(p, rx=0, ry=0, rz=0):
    x, y, z = p
    for ax, a in (("x", rx), ("y", ry), ("z", rz)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        if ax == "x":
            y, z = y * c - z * s, y * s + z * c
        elif ax == "y":
            x, z = x * c + z * s, -x * s + z * c
        else:
            x, y = x * c - y * s, x * s + y * c
    return (x, y, z)


def ngon(n, r, a0=0.0):
    return [(r * math.cos(a0 + 2 * math.pi * k / n), r * math.sin(a0 + 2 * math.pi * k / n)) for k in range(n)]


def scale2(poly, k):
    cx = sum(p[0] for p in poly) / len(poly)
    cy = sum(p[1] for p in poly) / len(poly)
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in poly]


class Mesh:
    """Convex solid: vertices + faces; faces are re-oriented outward from the centroid, so winding never matters."""

    def __init__(self, verts, faces, mat="black", acc="blue", inlay=None):
        self.v, self.f, self.mat, self.acc, self.inlay = list(verts), [list(f) for f in faces], mat, acc, inlay

    def transformed(self, rx=0, ry=0, rz=0, t=(0, 0, 0)):
        v = [tuple(a + b for a, b in zip(rot(p, rx, ry, rz), t)) for p in self.v]
        return Mesh(v, self.f, self.mat, self.acc, self.inlay)


def bevel_prism(poly, h, c, **kw):
    """CNC-style block: straight walls to h-c, then a chamfer up to an inset top face."""
    n = len(poly)
    top = scale2(poly, 1 - c / max(0.2, max(math.hypot(x, y) for x, y in poly)))
    v = [(x, y, 0) for x, y in poly] + [(x, y, h - c) for x, y in poly] + [(x, y, h) for x, y in top]
    f = [list(range(n)), list(range(2 * n, 3 * n))]
    f += [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    f += [[n + i, n + (i + 1) % n, 2 * n + (i + 1) % n, 2 * n + i] for i in range(n)]
    m = Mesh(v, f, **kw)
    m.top = 1
    return m


def frustum_spire(poly, h, k, tip, **kw):
    """Tapered column (top scaled by k) finished with a pyramid point: the obelisk."""
    n = len(poly)
    v = [(x, y, 0) for x, y in poly] + [(x, y, h) for x, y in scale2(poly, k)] + [(0, 0, h + tip)]
    f = [list(range(n))] + [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
    f += [[n + i, n + (i + 1) % n, 2 * n] for i in range(n)]
    return Mesh(v, f, **kw)


def bipyramid(n, r, up, down, **kw):
    ring = [(x, y, 0) for x, y in ngon(n, r, math.pi / n)]
    v = ring + [(0, 0, up), (0, 0, -down)]
    f = [[i, (i + 1) % n, n] for i in range(n)] + [[i, (i + 1) % n, n + 1] for i in range(n)]
    return Mesh(v, f, **kw)


def hexcell(q, r, h, size=1.0, gap=0.12, **kw):
    """One honeycomb cell at axial coords (q, r)."""
    x = size * 1.5 * q
    y = size * math.sqrt(3) * (r + q / 2)
    m = bevel_prism(ngon(6, size - gap), h, 0.16, **kw)
    return m.transformed(t=(x, y, 0))


# ---------------------------------------------------------------- rendering
def proj(p, s, ox, oy):
    return (ox + s * dot(p, R), oy - s * dot(p, U))


def shade(mat, n, acc):
    base = MAT[mat]
    lam = max(0.0, dot(n, KEY))
    up = max(0.0, n[2])
    k = 0.3 + 0.85 * lam ** 1.2
    rim = max(0.0, dot(n, RIM)) ** 2
    hv = norm(tuple(KEY[i] + F[i] for i in range(3)))
    spec = max(0.0, dot(n, hv)) ** 24 * 110          # machined sheen on faces that catch the key light
    a = tuple(int(acc[i:i + 2], 16) for i in (1, 3, 5))
    c = [min(255, base[i] * k * 1.15 + 18 * up + spec + a[i] * 0.6 * rim) for i in range(3)]
    return "#%02x%02x%02x" % tuple(int(x) for x in c)


def face_normal(m, f):
    a, b, c = (m.v[i] for i in f[:3])
    n = norm(cross(tuple(b[i] - a[i] for i in range(3)), tuple(c[i] - a[i] for i in range(3))))
    cen = [sum(m.v[i][k] for i in f) / len(f) for k in range(3)]
    mc = [sum(p[k] for p in m.v) / len(m.v) for k in range(3)]
    if dot(n, tuple(cen[k] - mc[k] for k in range(3))) < 0:
        n = tuple(-x for x in n)
    return n


def hull(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out
    lo, hi = half(pts), half(pts[::-1])
    return lo[:-1] + hi[:-1]


def fmt(pts):
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)


def render(meshes, s=14, ox=60, oy=60, shadow=True, glow=1.0):
    g = []
    if shadow:   # cast onto z=0 away from the key light, then project
        L = KEY
        sh = []
        for m in meshes:
            for p in m.v:
                t = p[2] / max(0.25, L[2])
                sh.append(proj((p[0] - L[0] * t, p[1] - L[1] * t, 0), s, ox, oy))
        g.append(f'<polygon points="{fmt(hull([(round(x, 1), round(y, 1)) for x, y in sh]))}" fill="#000000" opacity=".42"/>')
    order = sorted(meshes, key=lambda m: dot((sum(p[0] for p in m.v) / len(m.v), sum(p[1] for p in m.v) / len(m.v), 0), F))
    for m in order:
        acc = ACC[m.acc]
        normals = [face_normal(m, f) for f in m.f]
        vis = [dot(n, F) > 1e-6 for n in normals]
        for f, n, ok in zip(m.f, normals, vis):
            if not ok:
                continue
            pts = [proj(m.v[i], s, ox, oy) for i in f]
            col = shade(m.mat, n, acc)
            hl = "#ffffff" if m.mat != "black" else "#8a90a6"
            g.append(f'<polygon points="{fmt(pts)}" fill="{col}" stroke="{hl}" stroke-width=".5" stroke-opacity=".35" stroke-linejoin="round"/>')
        # glowing silhouette edges on the rim-lit side
        edges = {}
        for fi, f in enumerate(m.f):
            for i in range(len(f)):
                e = tuple(sorted((f[i], f[(i + 1) % len(f)])))
                edges.setdefault(e, []).append(fi)
        segs = []
        for (a, b), fs in edges.items():
            if len(fs) != 2 or vis[fs[0]] == vis[fs[1]]:
                continue
            hidden = normals[fs[0]] if not vis[fs[0]] else normals[fs[1]]
            if dot(hidden, RIM) > 0.3:
                (x1, y1), (x2, y2) = proj(m.v[a], s, ox, oy), proj(m.v[b], s, ox, oy)
                segs.append(f"M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}")
        if segs:
            d = "".join(segs)
            g.append(f'<path d="{d}" fill="none" stroke="{acc}" stroke-width="{3.6 * glow:.1f}" opacity=".16" stroke-linecap="round"/>')
            g.append(f'<path d="{d}" fill="none" stroke="{acc}" stroke-width="1.1" stroke-linecap="round"/>')
        if m.inlay is not None and getattr(m, "top", 0):
            topf = m.f[1]
            pts = [proj(m.v[i], s, ox, oy) for i in topf]
            cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
            ins = [(cx + (x - cx) * m.inlay, cy + (y - cy) * m.inlay) for x, y in pts]
            g.append(f'<polygon points="{fmt(ins)}" fill="none" stroke="{acc}" stroke-width="3.5" opacity=".25" stroke-linejoin="round"/>')
            g.append(f'<polygon points="{fmt(ins)}" fill="none" stroke="{acc}" stroke-width="1" stroke-linejoin="round"/>')
    return "<g>" + "".join(g) + "</g>"


# ---------------------------------------------------------------- the props (first review batch)
def props():
    out = []

    # A down: fractured hex plate, two halves tipping into the ground, red light from the crack
    hexp = ngon(6, 1.6)
    half1 = [hexp[0], hexp[1], hexp[2], hexp[3]]
    half2 = [hexp[3], hexp[4], hexp[5], hexp[0]]
    a = bevel_prism(half1, 0.45, 0.1, mat="black", acc="red").transformed(rx=-14, ry=9, t=(0.15, 0.3, 0))
    b = bevel_prism(half2, 0.45, 0.1, mat="black", acc="red").transformed(rx=16, ry=-7, t=(-0.15, -0.35, -0.2))
    out.append(("down", "Fractured hex plate", render([a, b], s=16, oy=56)))

    # B down: crystal shard driven into the ground at an acute angle
    sh = bipyramid(6, 0.55, 2.6, 0.9, mat="graphite", acc="red").transformed(ry=38, rz=20, t=(0, 0, 0.35))
    chip = bipyramid(5, 0.25, 0.6, 0.3, mat="black", acc="red").transformed(rx=50, ry=-30, t=(1.2, 0.9, 0.15))
    chip2 = bipyramid(5, 0.2, 0.45, 0.25, mat="black", acc="red").transformed(rx=-40, ry=60, t=(-1.0, -0.6, 0.1))
    out.append(("down", "Impact shard", render([chip2, sh, chip], s=15, oy=60)))

    # C up: ascending honeycomb columns
    cols = [hexcell(q, 0, h, size=0.62, mat="titanium", acc="blue") for q, h in zip(range(-2, 3), (0.5, 0.9, 1.4, 2.0, 2.7))]
    out.append(("up", "Ascending columns", render(cols, s=15, oy=63)))

    # D up: chevron, CNC plate tilted off the z axis, rising
    # stepped dais: three machined hex tiers, titanium, yellow inlay on the crown
    tiers = [bevel_prism(ngon(6, r, math.pi / 6), h, 0.14, mat=m, acc="yellow", inlay=il).transformed(t=(0, 0, z))
             for r, h, z, m, il in ((2.0, 0.5, 0, "black", None), (1.45, 0.5, 0.5, "graphite", None),
                                    (0.9, 0.55, 1.0, "titanium", 0.5))]
    out.append(("up", "Stepped dais", render(tiers, s=14, oy=62)))

    # E work: small machined node with a yellow inlay
    node = bevel_prism(ngon(6, 1.0, math.pi / 6), 0.55, 0.16, mat="black", acc="yellow", inlay=0.55)
    out.append(("work", "Machined node", render([node], s=12, oy=58)))

    # F finish: titanium obelisk with a purple rim
    ob = frustum_spire(ngon(4, 0.75, math.pi / 4), 3.2, 0.62, 0.7, mat="titanium", acc="purple").transformed(rz=8)
    out.append(("finish", "Titanium obelisk", render([ob], s=13, oy=62)))

    # G sky: floating octahedron, tilted
    octa = bipyramid(4, 1.25, 1.35, 1.35, mat="graphite", acc="purple").transformed(rx=34, ry=-26, rz=32)
    out.append(("sky", "Orbital octahedron", render([octa], s=14, oy=28, shadow=False)))

    # H extra: honeycomb cluster, varied heights, blue edges, yellow inlay on the tallest
    cells = []
    for (q, r), h in zip([(0, 0), (1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1)], (1.5, 0.7, 1.0, 0.5, 0.85, 1.2, 0.6)):
        cells.append(hexcell(q, r, h, size=0.8, mat="graphite", acc="blue", inlay=0.5 if h >= 1.5 else None))
    out.append(("extra", "Honeycomb array", render(cells, s=13, oy=60)))
    return out


if __name__ == "__main__":
    items = []
    for i, (role, name, svg) in enumerate(props()):
        letter = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"[i]
        items.append({"letter": letter, "role": role, "name": name, "svg": svg})
    json.dump(items, open(sys.argv[1], "w", encoding="utf-8"), indent=1)
    print(len(items), "props")
