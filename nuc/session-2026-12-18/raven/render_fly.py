# 12-18 raven (CC0, OpenGameArt node 45471 "raven_0.blend", rigged, "fly" action 0-34 @24 fps): render one flap loop as
# transparent PNG frames for the Living Scenes sky. Run headless:
#   blender -b src/raven_0.blend --python render_fly.py -- <out dir> [view: side|below] [size px]
# Each run writes into a new folder (frames/v01, v02 ...) so an earlier good step is never overwritten.
import bpy, sys, math, os
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
out, view, size = a[0], (a[1] if len(a) > 1 else "side"), int(a[2]) if len(a) > 2 else 256
sc = bpy.context.scene
arm = bpy.data.objects["raven_armature"]; mesh = bpy.data.objects["raven_mesh"]
act = bpy.data.actions["fly"]
arm.animation_data_create(); arm.animation_data.action = act
try:
    if not arm.animation_data.action_slot and act.slots: arm.animation_data.action_slot = act.slots[0]   # Blender 4.4+ action slots
except AttributeError: pass
if mesh.animation_data: mesh.animation_data.action = None
sc.frame_start, sc.frame_end = 0, 33            # 34 frames: frame 34 == frame 0, so the loop has no double frame
for o in list(bpy.data.objects):
    if o.type in ("CAMERA", "LIGHT"): bpy.data.objects.remove(o)
sc.frame_set(8)
pts = [mesh.matrix_world @ Vector(c) for c in mesh.bound_box]
ctr = sum(pts, Vector()) / 8
cam_d = bpy.data.cameras.new("cam"); cam_d.type = "ORTHO"; cam_d.ortho_scale = 5.2
cam = bpy.data.objects.new("cam", cam_d); sc.collection.objects.link(cam); sc.camera = cam
# side: looking across the flight path, a little from below (birds overhead); below: straight up at the belly
d = Vector((-8, -6, -3.5)) if view == "side" else Vector((0, -2, -10))   # side = three-quarter from below-left
cam.location = ctr + d
cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
# the 2.74 material came over without its texture: rebuild it from the packed raven.png (dark, slightly glossy feathers)
img = bpy.data.images.get("raven"); mat = bpy.data.materials["raven_mat"]; mat.use_nodes = True
nt = mat.node_tree; nt.nodes.clear()
outn = nt.nodes.new("ShaderNodeOutputMaterial"); bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); nt.links.new(bsdf.outputs[0], outn.inputs[0])
bsdf.inputs["Roughness"].default_value = 0.55
if img:
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img; nt.links.new(tx.outputs[0], bsdf.inputs["Base Color"])
else: bsdf.inputs["Base Color"].default_value = (0.03, 0.03, 0.035, 1)
sun_d = bpy.data.lights.new("sun", "SUN"); sun_d.energy = 3.0
sun = bpy.data.objects.new("sun", sun_d); sc.collection.objects.link(sun); sun.rotation_euler = (math.radians(30), 0, math.radians(40))
w = sc.world or bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg: bg.inputs[0].default_value = (0.55, 0.6, 0.68, 1); bg.inputs[1].default_value = 0.6   # soft sky fill (not seen: film is transparent)
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
    try: sc.render.engine = eng; break
    except TypeError: pass
sc.render.film_transparent = True
sc.render.resolution_x = sc.render.resolution_y = size; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
n = 1
while os.path.exists(os.path.join(out, f"v{n:02d}")): n += 1
dst = os.path.join(out, f"v{n:02d}"); os.makedirs(dst)
sc.render.filepath = os.path.join(dst, f"{view}_")
bpy.ops.render.render(animation=True)
print("RENDERED", dst, sc.render.engine)
