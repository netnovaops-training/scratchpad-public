"""Corporate panel props 91-130, real 3D renders in Blender (2026-12-07).

Replaces the earlier corporate drafts. Jason liked the machined honeycomb renders but asked for more than honeycombs:
"circles and squares, dots, lines ... make it look weird but polished". Every prop is one machined panel, matte black,
graphite or titanium, tilted off the Z axis with shallow depth of field and coloured rim lights. The tile shape changes
(round wells, square waffle, pills, pins, domes, diamonds, triangles, rings, bent slats); what glows, sinks or rises
tells the ticket story (down, up, work, finish, sky, extra).

Run: "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b -P corp40.py -- OUT_DIR [NUMBERS, e.g. 91,95]
Writes OUT_DIR/<number>.png at 1200x800 and OUT_DIR/manifest.json (number, role, name).
Tested 2026-12-07 on the RTX 4070 (OptiX): roughly 3 s a frame.
"""
import json
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "."
ONLY = {int(x) for x in ARGS[1].split(",")} if len(ARGS) > 1 and ARGS[1] else set()

COL = {"blue": (0.047, 0.20, 1.0), "red": (1.0, 0.045, 0.077), "yellow": (1.0, 0.56, 0.047),
       "purple": (0.33, 0.107, 1.0), "ice": (0.55, 0.75, 1.0)}
FINISH = {"black": ((0.018, 0.019, 0.024), 0.55, 0.36), "graphite": ((0.07, 0.075, 0.088), 0.85, 0.30),
          "titanium": ((0.42, 0.43, 0.46), 1.0, 0.24)}
XW, YW = 10.5, 8.5          # half extents of every panel
S3 = math.sqrt(3)


# ---------------------------------------------------------------- shapes (convex, counter-clockwise)
def circle(r, n=40):
    return [(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n)) for k in range(n)]


def ngon(n, r, rot=0.0):
    return [(r * math.cos(rot + 2 * math.pi * k / n), r * math.sin(rot + 2 * math.pi * k / n)) for k in range(n)]


def square(s, rot=0.0):
    return ngon(4, s / math.sqrt(2), math.pi / 4 + rot)


def rect(w, h):
    return [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]


def pill(length, width, vertical=False, n=10):
    r = width / 2
    a = length / 2 - r
    pts = [(a + r * math.cos(-math.pi / 2 + math.pi * k / n), r * math.sin(-math.pi / 2 + math.pi * k / n)) for k in range(n + 1)]
    pts += [(-a + r * math.cos(math.pi / 2 + math.pi * k / n), r * math.sin(math.pi / 2 + math.pi * k / n)) for k in range(n + 1)]
    return [(-y, x) for x, y in pts] if vertical else pts


def inradius(poly):
    best = 9e9
    for i in range(len(poly)):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % len(poly)]
        L = math.hypot(x2 - x1, y2 - y1) or 1
        best = min(best, abs((x2 - x1) * y1 - (y2 - y1) * x1) / L)
    return best


def inset(poly, d):
    n = len(poly)
    lines = []
    for i in range(n):
        (px, py), (qx, qy) = poly[i], poly[(i + 1) % n]
        dx, dy = qx - px, qy - py
        L = math.hypot(dx, dy) or 1
        lines.append((px - dy / L * d, py + dx / L * d, dx, dy))
    out = []
    for i in range(n):
        x1, y1, a1, b1 = lines[i - 1]
        x2, y2, a2, b2 = lines[i]
        den = a1 * b2 - b1 * a2
        if abs(den) < 1e-9:
            out.append((x2, y2))
            continue
        t = ((x2 - x1) * b2 - (y2 - y1) * a2) / den
        out.append((x1 + a1 * t, y1 + b1 * t))
    return out


# ---------------------------------------------------------------- profiles: (inset, z) from the rim down to the floor
POCKET = [(0, 0), (.05, 0), (.11, -.06), (.11, -.14), (.19, -.22), (.19, -.36)]
SHALLOW = [(0, 0), (.05, 0), (.1, -.05), (.1, -.13)]
CAP = [(0, -.1), (.07, 0)]


def dome(r, h=0.75):
    return [(r * (1 - math.cos(math.radians(a))), h * r * (math.sin(math.radians(a)) - 1)) for a in (0, 25, 48, 68, 84)]


class Tile:
    def __init__(self, poly, x, y, prof=POCKET, lift=0.0, sink=0.0, glow=None, cap_body=False):
        self.poly, self.x, self.y, self.prof, self.lift, self.sink, self.glow = poly, x, y, prof, lift, sink, glow
        self.cap_body = cap_body


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = kind
            break
        except TypeError:
            continue
    try:
        prefs.refresh_devices()
    except AttributeError:
        prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    sc.cycles.device = "GPU"
    sc.cycles.samples = 160
    sc.cycles.use_denoising = True
    sc.render.resolution_x, sc.render.resolution_y = 1200, 800
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.009, 1)
    sc.world = w
    return sc


def material(name, base, metallic, rough, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*base, 1)
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    return m


def place(obj, loc, target):
    obj.location = tuple(loc)
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, target, size, color, energy, shape="SQUARE", size_y=None):
    d = bpy.data.lights.new(name, "AREA")
    d.shape, d.size, d.color, d.energy = shape, size, color, energy
    if size_y:
        d.size_y = size_y
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    place(o, loc, target)


def lights(rim1, rim2, key=260):
    area("key", (-5, -4, 6), (0, 0, 0), 5, (0.92, 0.95, 1.0), key)
    area("rim1", (6, 3, 2.2), (0, 0, 0), 3, COL[rim1], 900)
    area("rim2", (-6, 4, 1.5), (0, 0, 0), 3, COL[rim2], 600)
    area("strip", (0, -1, 7), (0, 0, 0), 9, (1, 1, 1), 90, "RECTANGLE", 0.4)


CAMS = {   # loc, target, lens, focus point, f-stop
    "macro": ((0.9, -7.0, 4.6), (0.2, 0.3, 0), 55, (-0.9, -0.4, 0), 1.6),
    "low": ((0.4, -8.5, 2.2), (0, 0.5, 0.2), 70, (-0.6, -1.6, 0.2), 1.8),
    "top": ((0.6, -3.2, 8.5), (0.1, 0.2, 0), 50, (0, 0, 0), 2.4),
    "close": ((0.5, -4.2, 3.0), (0.1, 0.2, 0.1), 85, (-0.3, -0.6, 0.1), 1.4),
}


def camera(kind):
    loc, tgt, lens, sharp, fstop = CAMS[kind]
    c = bpy.data.cameras.new("cam")
    c.lens = lens
    c.dof.use_dof = True
    c.dof.focus_distance = (Vector(sharp) - Vector(loc)).length
    c.dof.aperture_fstop = fstop
    o = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(o)
    place(o, loc, tgt)
    bpy.context.scene.camera = o


def build(tiles, finish, tilt=(4, -9, 24), plate=False, bend=0.0):
    me = bpy.data.meshes.new("panel")
    obj = bpy.data.objects.new("panel", me)
    bpy.context.scene.collection.objects.link(obj)
    base, met, rough = FINISH[finish]
    obj.data.materials.append(material("body", base, met, rough, coat=0.25))
    obj.data.materials.append(material("floor", tuple(c * 0.5 for c in base), met, 0.5))
    glow_idx = {}
    bm = bmesh.new()
    for t in tiles:
        k = min(1.0, inradius(t.poly) / 0.42) if t.prof in (POCKET, SHALLOW) else 1.0
        rings = []
        for i, (d, z) in enumerate(t.prof):
            zz = t.lift + z * (k if t.prof in (POCKET, SHALLOW) else 1) - (t.sink if i == len(t.prof) - 1 else 0)
            pts = inset(t.poly, d * k)
            rings.append([bm.verts.new((t.x + px, t.y + py, zz)) for px, py in pts])
        n = len(t.poly)
        for a, b in zip(rings, rings[1:]):
            for j in range(n):
                bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))
        mi = 0 if t.cap_body else 1
        if t.glow:
            if t.glow not in glow_idx:
                col, s = t.glow
                glow_idx[t.glow] = len(obj.data.materials)
                obj.data.materials.append(material(f"g{col}{s}", tuple(c * .35 for c in COL[col]), 0, .3, COL[col], s * .4))
            mi = glow_idx[t.glow]
        bm.faces.new(rings[-1]).material_index = mi
        skirt = [bm.verts.new((t.x + px, t.y + py, -0.7)) for px, py in t.poly]
        for j in range(n):
            bm.faces.new((skirt[j], skirt[(j + 1) % n], rings[0][(j + 1) % n], rings[0][j]))
    if plate is not False:       # True: floor at z=0 for pins; a number: a floor that low, so pocket tiles stand as bosses
        pz = 0.0 if plate is True else float(plate)
        v = [bm.verts.new(p) for p in ((-XW - 3, -YW - 3, pz), (XW + 3, -YW - 3, pz), (XW + 3, YW + 3, pz), (-XW - 3, YW + 3, pz))]
        bm.faces.new(v)
    bm.to_mesh(me)
    bm.free()
    if bend:
        m = obj.modifiers.new("bend", "SIMPLE_DEFORM")
        m.deform_method = "BEND"
        m.deform_axis = "Y"
        m.angle = math.radians(bend)
    obj.rotation_euler = tuple(math.radians(a) for a in tilt)


# ---------------------------------------------------------------- layouts
def inside(x, y, m=0.0):
    return abs(x) <= XW - m and abs(y) <= YW - m


def sq_grid(pitch):
    n = int(XW / pitch) + 2
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i * pitch, j * pitch
            if inside(x, y):
                yield i, j, x, y


def hex_grid(pitch):
    n = int(XW / pitch) + 3
    for q in range(-n, n + 1):
        for r in range(-n, n + 1):
            x, y = pitch * 1.5 * q / S3 * 1.0, pitch * (r + q / 2)
            if inside(x, y):
                yield q, r, x, y


def tri_grid(pitch):
    h = pitch * S3 / 2
    n = int(XW / pitch) + 3
    for j in range(-n, n + 1):
        for i in range(-2 * n, 2 * n + 1):
            x, y = i * pitch / 2, j * h
            up = (i + j) % 2 == 0
            if inside(x, y):
                yield i, j, x, (y - h / 6 if up else y + h / 6), up


def scatter(seed, n, rmin, rmax):
    rng = random.Random(seed)
    out = []
    tries = 0
    while len(out) < n and tries < n * 60:
        tries += 1
        r = rng.uniform(rmin, rmax)
        x, y = rng.uniform(-XW, XW), rng.uniform(-YW, YW)
        if all(math.hypot(x - a, y - b) > r + c + 0.12 for a, b, c in out):
            out.append((x, y, r))
    return out


def G(col, s):
    return (col, max(1, round(s)))


def ramp(t, cols):
    t = max(0.0, min(0.999, t)) * (len(cols) - 1)
    return cols[int(t)]


def lerp_lift(t):
    return max(0.0, t)


# ---------------------------------------------------------------- the forty
P = {}


def prop(num, role, name, finish="black", rims=("blue", "purple"), cam="macro", tilt=(4, -9, 24), plate=False, bend=0.0):
    def deco(fn):
        P[num] = dict(role=role, name=name, finish=finish, rims=rims, cam=cam, tilt=tilt, plate=plate, bend=bend, fn=fn)
        return fn
    return deco


# --- down
@prop(91, "down", "Dimming dots", rims=("red", "purple"))
def _():
    for i, j, x, y in sq_grid(1.0):
        t = (x + 4) / 8
        on = -4 <= x <= 4 and abs(y) <= 1.2
        yield Tile(circle(.42), x, y, sink=.3 * max(0, t) if on else 0, glow=G("red", 12 * (1 - t)) if on and t < .95 else None)


@prop(92, "down", "Sunk waffle", finish="graphite", rims=("red", "blue"))
def _():
    for i, j, x, y in sq_grid(1.0):
        d = math.hypot(x - .3, y)
        yield Tile(square(.9), x, y, lift=-.5 * max(0, 1.8 - d), sink=.3 * max(0, 1.8 - d),
                   glow=G("red", 10 - 4 * d) if d < 1.8 else None)


@prop(93, "down", "Broken line", rims=("red", "purple"), cam="low")
def _():
    for j in range(-9, 10):
        y = j * .7
        for k in range(-4, 5):
            x = k * 2.5 + (0.6 if j % 2 else 0)
            if not inside(x, y):
                continue
            hit = j == 0
            if hit and k in (1, 2):
                continue                                    # the missing segments
            yield Tile(pill(2.2, .5), x, y, prof=SHALLOW, glow=G("red", 10 - 2 * abs(k)) if hit else None)


@prop(94, "down", "Collapsed rings", finish="titanium", rims=("red", "purple"), cam="top")
def _():
    for ring in range(0, 7):
        r = ring * 1.15
        n = max(1, int(2 * math.pi * r / 1.15))
        for k in range(n):
            a = 2 * math.pi * k / n + ring * .3
            x, y = r * math.cos(a), r * math.sin(a)
            if inside(x, y):
                yield Tile(circle(.45), x, y, lift=-.12 * max(0, 3 - ring), sink=.15 * max(0, 3 - ring),
                           glow=G("red", 10 - 3 * ring) if ring < 3 else None)


@prop(95, "down", "Falling pins", rims=("red", "blue"), cam="low", plate=True)
def _():
    for i, j, x, y in sq_grid(.8):
        h = 1.6 - (x + XW) / (2 * XW) * 1.4 + .15 * math.sin(y * 1.3)
        yield Tile(circle(.26, 24), x, y, prof=CAP, lift=max(.15, h), cap_body=True,
                   glow=G("red", 8) if x > 5 and abs(y) < 2 else None)


@prop(96, "down", "Red static", finish="graphite", rims=("red", "purple"), cam="macro", plate=-.42)
def _():
    rng = random.Random(96)
    for x, y, r in scatter(96, 520, .12, .34):
        yield Tile(circle(r, 24), x, y, prof=SHALLOW, glow=G("red", rng.choice((3, 6, 12))) if rng.random() < .1 else None)


@prop(97, "down", "Cracked bricks", rims=("red", "blue"))
def _():
    for j in range(-12, 13):
        y = j * .62
        for i in range(-9, 10):
            x = i * 1.32 + (.66 if j % 2 else 0)
            if not inside(x, y):
                continue
            crack = abs(y - (-.7 * x + .5)) < .5
            yield Tile(rect(1.2, .52), x, y, prof=SHALLOW, lift=-.18 if crack else 0, sink=.1 if crack else 0,
                       glow=G("red", 9) if crack and abs(x) < 4 else None)


# --- up
@prop(98, "up", "Rising pins", rims=("blue", "purple"), cam="low", plate=True)
def _():
    for i, j, x, y in sq_grid(.8):
        h = .25 + (x + XW) / (2 * XW) * 1.8
        yield Tile(circle(.26, 24), x, y, prof=CAP, lift=h, cap_body=True, glow=G("blue", 9) if h > 1.1 and abs(y) < 3 else None)


@prop(99, "up", "Stairway squares", finish="titanium", rims=("yellow", "red"), plate=True)
def _():
    for i, j, x, y in sq_grid(1.05):
        step = max(0, min(7, i + 4))
        yield Tile(square(.92), x, y, prof=CAP, lift=.15 + .22 * step if abs(y) < 1.6 else .15, cap_body=True,
                   glow=G("yellow", 4 + step) if abs(y) < 1.6 and step >= 5 else None)


@prop(100, "up", "Line chart", rims=("blue", "purple"), cam="top")
def _():
    for i in range(-8, 9):
        x = i * 1.2
        lit = 1 + max(0, i + 8) // 2
        for j in range(-6, 7):
            y = j * 1.3
            if inside(x, y):
                yield Tile(pill(1.1, .42, vertical=True), x, y, prof=SHALLOW,
                           glow=G("blue", 4 + (j + 6)) if (j + 6) < lit and -6 <= i <= 6 else None)


@prop(101, "up", "Terraced dome", finish="titanium", rims=("yellow", "purple"), cam="macro", plate=True)
def _():
    for k in range(9):
        r = 3.6 - k * .38
        yield Tile(circle(r, 72), .3, .2, prof=CAP, lift=.15 + k * .16, cap_body=k < 8, glow=G("yellow", 10) if k == 8 else None)
    for i, j, x, y in sq_grid(1.0):
        if math.hypot(x - .3, y - .2) > 4.2:
            yield Tile(circle(.4), x, y, prof=SHALLOW)


@prop(102, "up", "Rising wave", finish="graphite", rims=("purple", "blue"), plate=True)
def _():
    for i, j, x, y in sq_grid(.9):
        h = .2 + (x + XW) / (2 * XW) * 1.0 + .35 * math.sin(x * .9 + y * .5)
        yield Tile(square(.8), x, y, prof=CAP, lift=max(.12, h), cap_body=True,
                   glow=G("purple", 6 + 6 * h) if math.sin(x * .9 + y * .5) > .8 else None)


@prop(103, "up", "Sunrise", rims=("yellow", "red"), cam="top")
def _():
    for ring in range(1, 9):
        r = 1.2 + ring * .95
        n = 36
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = r * math.cos(a), r * math.sin(a) - 3
            if not inside(x, y) or y < -3.2:
                continue
            ang = a
            poly = [(px * math.cos(ang) - py * math.sin(ang), px * math.sin(ang) + py * math.cos(ang)) for px, py in pill(.8, .22)]
            yield Tile(poly, x, y, prof=SHALLOW, glow=G("yellow" if ring < 4 else "red", 12 - ring) if ring < 6 else None)


@prop(104, "up", "Growing dots", rims=("blue", "purple"), cam="macro", plate=-.42)
def _():
    for i, j, x, y in sq_grid(.75):
        r = .06 + .3 * (x + XW) / (2 * XW)
        yield Tile(circle(r, 28), x, y, prof=SHALLOW, glow=G("blue", 3 + 10 * r) if r > .26 else None)


# --- work
@prop(105, "work", "Progress dots", rims=("yellow", "blue"))
def _():
    for i, j, x, y in sq_grid(1.0):
        on = j == 0 and -5 <= i <= 4
        yield Tile(circle(.42), x, y, glow=G("yellow", 10) if on and i <= 0 else (G("ice", 2) if on else None))


@prop(106, "work", "Busy waffle", finish="titanium", rims=("yellow", "blue"))
def _():
    busy = {(0, 0): ("yellow", 10), (1, 0): ("yellow", 5), (0, 1): ("yellow", 3), (-1, -1): ("blue", 7), (2, 1): ("yellow", 7)}
    for i, j, x, y in sq_grid(1.0):
        yield Tile(square(.9), x, y, glow=busy.get((i, j)))


@prop(107, "work", "Scan line", finish="graphite", rims=("blue", "purple"), cam="low")
def _():
    for j in range(-12, 13):
        y = j * .55
        if inside(0, y):
            yield Tile(rect(2 * XW, .3), 0, y, prof=SHALLOW, glow=G("blue", 10) if j == -1 else None)


@prop(108, "work", "Loading ring", finish="graphite", rims=("yellow", "purple"), cam="top", plate=-.42)
def _():
    for k in range(12):
        a = math.pi / 2 - 2 * math.pi * k / 12
        yield Tile(circle(.55), 2.6 * math.cos(a), 2.6 * math.sin(a), glow=G("yellow", 3 + k) if k < 8 else None)
    yield Tile(circle(1.3, 64), 0, 0, prof=SHALLOW)
    for i, j, x, y in sq_grid(1.0):
        if math.hypot(x, y) > 3.7:
            yield Tile(circle(.3), x, y, prof=SHALLOW)


@prop(109, "work", "Circuit", rims=("blue", "yellow"), plate=-.42)
def _():
    rng = random.Random(109)
    for i, j, x, y in sq_grid(1.4):
        v = (i + j) % 2 == 0
        yield Tile(pill(1.2, .36, vertical=v), x, y, prof=SHALLOW, glow=G("blue", 9) if rng.random() < .09 else None)
        yield Tile(circle(.16, 20), x + .7, y + .7, prof=SHALLOW)


@prop(110, "work", "Octagon wells", finish="graphite", rims=("yellow", "red"), plate=-.42)
def _():
    for i, j, x, y in sq_grid(1.0):
        yield Tile(ngon(8, .48, math.pi / 8), x, y, glow=G("yellow", 9) if (i, j) in ((0, 0), (1, 1), (-1, 0)) else None)
        yield Tile(square(.22, math.pi / 4), x + .5, y + .5, prof=SHALLOW)


@prop(111, "work", "Pin board", finish="titanium", rims=("yellow", "blue"), cam="close", plate=True)
def _():
    for i, j, x, y in sq_grid(.7):
        lit = (i, j) in ((0, 0), (1, 0), (2, 0))
        yield Tile(circle(.22, 24), x, y, prof=CAP, lift=.5 if lit else .25, cap_body=True, glow=G("yellow", 10) if lit else None)


# --- finish
@prop(112, "finish", "Every dot lit", rims=("purple", "blue"))
def _():
    for i, j, x, y in sq_grid(1.0):
        yield Tile(circle(.42), x, y, glow=G("purple", 9 - .8 * math.hypot(x, y)))


@prop(113, "finish", "Full bars", rims=("purple", "blue"), cam="low")
def _():
    for j in range(-12, 13):
        y = j * .7
        if inside(0, y):
            yield Tile(pill(2 * XW - 1, .4), 0, y, prof=SHALLOW, glow=G("purple" if j % 3 else "blue", 8))


@prop(114, "finish", "Square bloom", rims=("purple", "blue"))
def _():
    for i, j, x, y in sq_grid(1.0):
        d = max(abs(x), abs(y))
        yield Tile(square(.9), x, y, glow=G("purple" if d < 3 else "blue", 10 - 1.2 * d))


@prop(115, "finish", "Medal", finish="titanium", rims=("purple", "yellow"), plate=True)
def _():
    for k in range(6):
        r = 3.2 - k * .45
        yield Tile(circle(r, 72), .2, .2, prof=CAP, lift=.15 + k * .12, cap_body=True)
    yield Tile(circle(.9, 72), .2, .2, prof=POCKET, lift=1.15, glow=G("purple", 12))


@prop(116, "finish", "Complete ring", rims=("purple", "blue"), cam="top", plate=-.42)
def _():
    for k in range(16):
        a = 2 * math.pi * k / 16
        yield Tile(circle(.5), 3.1 * math.cos(a), 3.1 * math.sin(a), glow=G("purple", 10))
    for i, j, x, y in sq_grid(1.0):
        if math.hypot(x, y) > 4.0 or math.hypot(x, y) < 2.2:
            yield Tile(circle(.28), x, y, prof=SHALLOW, glow=G("blue", 4) if math.hypot(x, y) < 1 else None)


@prop(117, "finish", "Slat skyline", rims=("purple", "blue"), cam="low", plate=True)
def _():
    for i in range(-14, 15):
        x = i * .72
        for j in range(-5, 6):
            y = j * 1.6
            if inside(x, y):
                yield Tile(rect(.5, 1.3), x, y, prof=CAP, lift=1.0, cap_body=False, glow=G("purple", 7))


# --- sky
@prop(118, "sky", "Star dots", rims=("blue", "purple"), cam="macro", plate=-.42)
def _():
    rng = random.Random(118)
    for x, y, r in scatter(118, 420, .08, .3):
        v = rng.random()
        yield Tile(circle(r, 24), x, y, prof=SHALLOW, glow=G("blue" if v < .06 else "purple", rng.choice((3, 7, 13))) if v < .1 else None)


@prop(119, "sky", "Orbit rings", finish="graphite", rims=("blue", "purple"), cam="top", plate=-.42)
def _():
    rng = random.Random(119)
    for ring in range(1, 9):
        r = ring * .95
        n = int(2 * math.pi * r / .75)
        for k in range(n):
            a = 2 * math.pi * k / n
            x, y = r * math.cos(a), r * math.sin(a)
            if inside(x, y):
                yield Tile(circle(.24, 24), x, y, prof=SHALLOW, glow=G("blue", 9) if rng.random() < .07 else None)
    yield Tile(circle(.5), 0, 0, glow=G("purple", 12))


@prop(120, "sky", "Triangle field", rims=("purple", "blue"))
def _():
    rng = random.Random(120)
    for i, j, x, y, up in tri_grid(1.15):
        poly = ngon(3, .52, math.pi / 2 if up else -math.pi / 2)
        yield Tile(poly, x, y, prof=SHALLOW, glow=G(rng.choice(("blue", "purple")), 8) if rng.random() < .06 else None)


@prop(121, "sky", "Nebula squares", rims=("blue", "purple"))
def _():
    for i, j, x, y in sq_grid(.8):
        n = math.sin(x * .7) * math.cos(y * .9) + .5 * math.sin(x * 1.7 + y)
        yield Tile(square(.7), x, y, prof=SHALLOW, glow=G("blue" if n > 0 else "purple", 3 + 6 * abs(n)) if abs(n) > .7 else None)


@prop(122, "sky", "Night city", finish="graphite", rims=("blue", "purple"), cam="macro", plate=True)
def _():
    rng = random.Random(122)
    for i, j, x, y in sq_grid(.9):
        h = .2 + rng.random() ** 2.5 * 2.2
        yield Tile(square(.78), x, y, prof=CAP, lift=h, cap_body=True, glow=G("blue", 8) if h > 1.4 and rng.random() < .5 else None)


@prop(123, "sky", "Diamond sky", rims=("purple", "blue"))
def _():
    rng = random.Random(123)
    for i, j, x, y in sq_grid(1.0):
        yield Tile(square(.72, math.pi / 4), x + (.5 if j % 2 else 0), y, glow=G("purple", rng.choice((4, 9))) if rng.random() < .08 else None)


# --- extra
@prop(124, "extra", "Four colours", finish="graphite", rims=("purple", "yellow"))
def _():
    four = {(-1, 0): "blue", (0, 0): "red", (1, 0): "yellow", (2, 0): "purple"}
    for i, j, x, y in sq_grid(1.0):
        yield Tile(square(.9), x, y, lift=.15 if (i, j) in four else 0, glow=G(four[(i, j)], 10) if (i, j) in four else None)


@prop(125, "extra", "Odd one out", finish="titanium", rims=("yellow", "blue"))
def _():
    for i, j, x, y in sq_grid(1.0):
        if (i, j) == (0, 0):
            yield Tile(square(.82), x, y, lift=.2, glow=G("yellow", 12))
        else:
            yield Tile(circle(.42), x, y)


@prop(126, "extra", "Bent slats", rims=("blue", "purple"), bend=35)
def _():
    for j in range(-12, 13):
        y = j * .62
        if inside(0, y):
            for i in range(-10, 11):     # short links, not one long slat: the bend needs vertices along the length
                yield Tile(pill(.92, .36), i * 1.0, y, prof=SHALLOW, glow=G("blue", 9) if j % 4 == 0 else None)


@prop(127, "extra", "Bent waffle", finish="graphite", rims=("purple", "yellow"), bend=30)
def _():
    cols = ["blue", "purple", "red", "yellow"]
    for i, j, x, y in sq_grid(.9):
        yield Tile(square(.8), x, y, glow=G(ramp((x + XW) / (2 * XW), cols), 8) if j == 0 else None)


@prop(128, "extra", "Triangle mosaic", rims=("red", "blue"), cam="top")
def _():
    cols = ["blue", "red", "yellow", "purple"]
    rng = random.Random(128)
    for i, j, x, y, up in tri_grid(1.3):
        yield Tile(ngon(3, .6, math.pi / 2 if up else -math.pi / 2), x, y, prof=SHALLOW,
                   glow=G(rng.choice(cols), 8) if rng.random() < .12 else None)


@prop(129, "extra", "Honeycomb accent", rims=("blue", "yellow"))
def _():
    cols = ["blue", "red", "yellow", "purple"]
    for q, r, x, y in hex_grid(.98):
        yield Tile(ngon(6, .53), x, y, glow=G(cols[(q + 2 * r) % 4], 9) if (q, r) in ((0, 0), (1, 0), (0, 1), (-1, 1)) else None)


@prop(130, "extra", "Ripple pins", rims=("purple", "blue"), cam="macro", plate=True)
def _():
    cols = ["blue", "purple", "red", "yellow"]
    for i, j, x, y in sq_grid(.6):
        d = math.hypot(x, y)
        h = .55 + .4 * math.cos(d * 1.6)
        yield Tile(circle(.2, 20), x, y, prof=dome(.2), lift=h, cap_body=False, glow=G(ramp(h / .95, cols), 7) if d < 6 else None)


# ---------------------------------------------------------------- render
manifest = []
for num in sorted(P):
    p = P[num]
    manifest.append({"num": num, "role": p["role"], "name": p["name"]})
    if ONLY and num not in ONLY:
        continue
    sc = reset()
    build(list(p["fn"]()), p["finish"], tilt=p["tilt"], plate=p["plate"], bend=p["bend"])
    lights(*p["rims"])
    camera(p["cam"])
    sc.render.filepath = f"{OUT}/{num}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", num)
json.dump(manifest, open(f"{OUT}/manifest.json", "w"), indent=1)
