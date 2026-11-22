"""blender --background --python glb_probe.py -- in.glb out_prefix : bbox + 4 quick eevee/workbench-ish renders (front, side, top, 3/4)"""
import bpy, sys, math
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a[0])
ms = [o for o in bpy.data.objects if o.type == 'MESH']
pts = [o.matrix_world @ Vector(c) for o in ms for c in o.bound_box]
lo = Vector([min(p[i] for p in pts) for i in range(3)]); hi = Vector([max(p[i] for p in pts) for i in range(3)])
print("BBOX", [round(x, 3) for x in lo], [round(x, 3) for x in hi], "size", [round(hi[i] - lo[i], 3) for i in range(3)])
c = (lo + hi) / 2; r = (hi - lo).length
sc = bpy.context.scene; sc.render.engine = 'BLENDER_WORKBENCH'
sc.display.shading.light = 'FLAT'; sc.display.shading.color_type = 'TEXTURE'
sc.render.resolution_x = sc.render.resolution_y = 800
sc.world = bpy.data.worlds.new("w"); sc.world.color = (0.25, 0.25, 0.25)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = r * 1.05
for name, d in (("x", (1, 0, 0)), ("y", (0, -1, 0)), ("z", (0, 0, 1)), ("q", (1, -1, 0.6))):
    d = Vector(d).normalized(); cam.location = c + d * r * 3
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y' if name != 'z' else 'Y').to_euler()
    sc.render.filepath = f"{a[1]}_{name}.png"; bpy.ops.render.render(write_still=True)
