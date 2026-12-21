"""Corporate honeycomb panels, real 3D renders (2026-12-07).

Jason's reference: a macro close-up of a honeycomb panel, deep hex cells with stepped chamfered walls, the panel
tilted away from the camera with shallow depth of field. His brief: matte black or spacecraft titanium, lit edges in
blue, red, yellow and purple, CNC look. Each prop is the same panel system; which cells glow, sink or rise tells the
story (down, up, work, finish, sky, extra).

Run: "C:/Program Files/Blender Foundation/Blender 5.3/blender.exe" -b -P corp_render.py -- OUT_DIR [ONLY_LETTERS]
Writes OUT_DIR/<letter>.png at 1200x800 (3:2, the same shape as a prop slot). bloom.py adds the glow afterwards.
"""
import math
import random
import sys

import bmesh
import bpy
from mathutils import Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else "."
ONLY = ARGS[1] if len(ARGS) > 1 else ""

COL = {"blue": (0.047, 0.20, 1.0), "red": (1.0, 0.045, 0.077), "yellow": (1.0, 0.56, 0.047),
       "purple": (0.33, 0.107, 1.0), "white": (0.9, 0.93, 1.0)}
R = 0.5                     # cell circumradius (grid spacing)
S3 = math.sqrt(3)


# ---------------------------------------------------------------- scene setup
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
    sc.render.film_transparent = False
    sc.view_settings.exposure = 0.0
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.004, 0.005, 0.009, 1)
    bg.inputs[1].default_value = 1.0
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


FINISH = {   # body, floor of an unlit cell
    "black": ((0.018, 0.019, 0.024), 0.55, 0.36),
    "graphite": ((0.07, 0.075, 0.088), 0.85, 0.30),
    "titanium": ((0.45, 0.46, 0.49), 1.0, 0.24),
}


def area(name, loc, target, size, color, energy, shape="SQUARE", size_y=None):
    d = bpy.data.lights.new(name, "AREA")
    d.shape = shape
    d.size = size
    if size_y:
        d.size_y = size_y
    d.color = color
    d.energy = energy
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def camera(loc, target, lens, focus, fstop):
    c = bpy.data.cameras.new("cam")
    c.lens = lens
    c.dof.use_dof = True
    c.dof.focus_distance = float(focus)
    c.dof.aperture_fstop = fstop
    o = bpy.data.objects.new("cam", c)
    bpy.context.scene.collection.objects.link(o)
    o.location = tuple(loc)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = o


# ---------------------------------------------------------------- the panel
def ring(bm, cx, cy, r, z):
    return [bm.verts.new((cx + r * math.cos(math.pi / 3 * k), cy + r * math.sin(math.pi / 3 * k), z)) for k in range(6)]


def bridge(bm, a, b, mi):
    for k in range(6):
        f = bm.faces.new((a[k], a[(k + 1) % 6], b[(k + 1) % 6], b[k]))
        f.material_index = mi


def cell(bm, cx, cy, lift, sink, floor_mi):
    """One machined cell: rim, chamfer, wall, second chamfer, deep wall, floor. Stepped like the reference.
    lift raises the whole cell into a column; sink pushes its floor deeper."""
    r0 = R * 0.955                      # leaves a groove between neighbours
    top = lift
    prof = [(r0, top), (r0 * 0.86, top - 0.05), (r0 * 0.86, top - 0.13), (r0 * 0.70, top - 0.2),
            (r0 * 0.70, top - 0.34 - sink), (r0 * 0.66, top - 0.37 - sink)]
    rings = [ring(bm, cx, cy, r, z) for r, z in prof]
    for a, b in zip(rings, rings[1:]):
        bridge(bm, a, b, 0)
    f = bm.faces.new(rings[-1])
    f.material_index = floor_mi
    skirt = ring(bm, cx, cy, r0, -0.45)       # outer wall, visible on raised cells and in the grooves
    bridge(bm, skirt, rings[0], 0)


def panel(state, finish, extent=13, tilt=(4, -9, 24)):
    """state(q, r, x, y) -> (glow_key or None, lift, sink). Materials: 0 body, 1 dark floor, 2.. glows."""
    me = bpy.data.meshes.new("panel")
    obj = bpy.data.objects.new("panel", me)
    bpy.context.scene.collection.objects.link(obj)
    base, met, rough = FINISH[finish]
    obj.data.materials.append(material("body", base, met, rough, coat=0.25))
    obj.data.materials.append(material("floor", tuple(c * 0.5 for c in base), met, 0.5))
    glow_idx = {}
    bm = bmesh.new()
    for q in range(-extent, extent + 1):
        for r in range(-extent, extent + 1):
            x, y = 1.5 * R * q, S3 * R * (r + q / 2)
            if abs(x) > extent * 0.75 or abs(y) > extent * 0.6:
                continue
            glow, lift, sink = state(q, r, x, y)
            mi = 1
            if glow:
                if glow not in glow_idx:
                    col, k = glow
                    glow_idx[glow] = len(obj.data.materials)
                    obj.data.materials.append(material(f"g{col}{k}", tuple(c * 0.35 for c in COL[col]), 0, 0.3, COL[col], k * 0.4))
                mi = glow_idx[glow]
            cell(bm, x, y, lift, sink, mi)
    bm.to_mesh(me)
    bm.free()
    obj.rotation_euler = tuple(math.radians(a) for a in tilt)
    return obj


# ---------------------------------------------------------------- the eight samples
def lights(rim1, rim2, key=260):
    area("key", (-5, -4, 6), (0, 0, 0), 5, (0.92, 0.95, 1.0), key)
    area("rim1", (6, 3, 2.2), (0, 0, 0), 3, COL[rim1], 900)
    area("rim2", (-6, 4, 1.5), (0, 0, 0), 3, COL[rim2], 600)
    area("strip", (0, -1, 7), (0, 0, 0), 9, (1, 1, 1), 90, "RECTANGLE", 0.4)


def shoot():
    loc, tgt = Vector((0.9, -7.0, 4.6)), Vector((0.2, 0.3, 0))
    sharp = Vector((-0.9, -0.4, 0))          # focus on a cell left of centre; the far right falls out of focus
    camera(loc, tgt, 55, (sharp - loc).length, 1.6)


def rnd(seed):
    random.seed(seed)
    return random


def A():   # down: a crater of failed cells, sunk deep, red light leaking from the deepest
    def st(q, r, x, y):
        d = math.hypot(x - 0.3, y - 0.2)
        if d < 1.6:
            return (("red", 14 - d * 6), -0.5 * (1.6 - d), 0.4 * (1.6 - d))
        return (None, 0, 0)
    panel(lambda q, r, x, y: (lambda g: ((g[0][0], round(g[0][1])) if g[0] else None, g[1], g[2]))(st(q, r, x, y)), "black")
    lights("red", "purple")


def B():   # down: a falling trend, a diagonal line of cells stepping down, dimming red
    def st(q, r, x, y):
        on = abs(y - (-0.55 * x + 0.4)) < 0.45 and -3.2 < x < 3.2
        if on:
            k = max(1, round(10 - (x + 3.2) * 1.4))
            return (("red", k), -0.08 * (x + 3.2), 0)
        return (None, 0, 0)
    panel(st, "graphite")
    lights("red", "blue")


def C():   # up: glowing cells climb as bars of a chart, blue
    def st(q, r, x, y):
        if -3.0 <= x <= 3.0 and q % 2 == 0:
            height = 0.9 + (x + 3.0) * 0.55
            if -1.6 <= y <= -1.6 + height:
                return (("blue", 9), 0, 0)
        return (None, 0, 0)
    panel(st, "black")
    lights("blue", "purple")


def D():   # up: hex columns rising out of the panel, tallest at the right, yellow floors
    def st(q, r, x, y):
        d = math.hypot(x - 0.6, y)
        if d < 2.2 and q >= -2:
            lift = max(0, (2.2 - d) * 0.55 + 0.12 * q)
            return (("yellow", 8) if lift > 0.5 else None, lift, 0)
        return (None, 0, 0)
    panel(st, "titanium", tilt=(4, -6, 18))
    lights("yellow", "red", key=200)


def E():   # work: a titanium panel, a few cells busy (yellow), one blue
    busy = {(0, 0): ("yellow", 10), (1, 0): ("yellow", 6), (0, 1): ("yellow", 3), (-1, 1): ("blue", 7)}
    panel(lambda q, r, x, y: (busy.get((q, r)), 0, 0), "titanium")
    lights("yellow", "blue", key=200)


def F():   # finish: every cell lit, purple, brightest at the centre
    def st(q, r, x, y):
        return (("purple", max(2, round(9 - math.hypot(x, y) * 1.1))), 0, 0)
    panel(st, "black")
    lights("purple", "blue")


def G():   # sky: dark panel with a scatter of lit cells like stars, blue and purple
    rng = rnd(7)
    pick = {}
    for q in range(-13, 14):
        for r in range(-13, 14):
            v = rng.random()
            if v < 0.08:
                pick[(q, r)] = ("blue" if rng.random() < 0.6 else "purple", rng.choice((3, 6, 12)))
    panel(lambda q, r, x, y: (pick.get((q, r)), 0, 0), "black")
    lights("blue", "purple", key=150)


def H():   # extra: four cells, four colours of the brand, slightly raised
    four = {(-1, 0): "blue", (0, 0): "red", (1, -1): "yellow", (0, 1): "purple"}
    panel(lambda q, r, x, y: ((four[(q, r)], 10), 0.18, 0) if (q, r) in four else (None, 0, 0), "graphite")
    lights("purple", "yellow")


PROPS = [("A", A), ("B", B), ("C", C), ("D", D), ("E", E), ("F", F), ("G", G), ("H", H)]
for letter, fn in PROPS:
    if ONLY and letter not in ONLY:
        continue
    sc = reset()
    fn()
    shoot()
    sc.render.filepath = f"{OUT}/{letter}.png"
    bpy.ops.render.render(write_still=True)
    print("RENDERED", letter)
