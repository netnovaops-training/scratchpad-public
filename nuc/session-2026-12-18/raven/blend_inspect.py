import bpy
s = bpy.context.scene
print("FRAMES", s.frame_start, s.frame_end, s.render.fps)
for o in bpy.data.objects: print("OBJ", o.name, o.type, tuple(round(v,2) for v in o.dimensions), o.animation_data.action.name if o.animation_data and o.animation_data.action else None)
for a in bpy.data.actions: print("ACT", a.name, tuple(a.frame_range))
for m in bpy.data.materials: print("MAT", m.name)
for i in bpy.data.images: print("IMG", i.name, i.filepath, i.size[:], i.packed_file is not None)
