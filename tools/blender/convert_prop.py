"""Generated prop GLB -> SM_<Name>.fbx for UE: decimated, 1 m tall, standing on the origin, textures embedded.

blender -b -P tools/blender/convert_prop.py -- <in.glb> <out dir> <name>
The arena builder scales the prop to height_cm of the arena file. Last line: PROP OK <name> faces=N
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

src, out, name = sys.argv[sys.argv.index("--") + 1:]
MAX_FACES = 12000
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in meshes:
    o.select_set(True)
bpy.context.view_layer.objects.active = meshes[0]
if len(meshes) > 1:
    bpy.ops.object.join()
ob = bpy.context.view_layer.objects.active
ob.parent = None
ob.data.transform(ob.matrix_world)
ob.matrix_world = Matrix.Identity(4)
# the GLB splits vertices along UV seams: weld them so decimation and smooth normals work across the seams
bm = bmesh.new()
bm.from_mesh(ob.data)
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
bm.to_mesh(ob.data)
bm.free()
if len(ob.data.polygons) > MAX_FACES:
    mod = ob.modifiers.new("dec", "DECIMATE")
    mod.ratio = MAX_FACES / len(ob.data.polygons)
    bpy.ops.object.modifier_apply(modifier=mod.name)
if ob.data.has_custom_normals:
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
ob.data.shade_smooth()
ob.data.set_sharp_from_angle(angle=math.radians(40))
co = [v.co for v in ob.data.vertices]
lo = Vector(min(c[i] for c in co) for i in range(3))
hi = Vector(max(c[i] for c in co) for i in range(3))
s = 1.0 / (hi.z - lo.z)
ob.data.transform(Matrix.Scale(s, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))))
title = name.capitalize()
ob.name = ob.data.name = f"SM_{title}"
for i, m in enumerate(ob.data.materials):
    m.name = f"M_{title}{i or ''}"
for i, img in enumerate(im for im in bpy.data.images if im.size[0]):
    img.name = f"T_{title}{i or ''}"
bpy.ops.object.select_all(action="DESELECT")
ob.select_set(True)
bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"SM_{title}.fbx"), use_selection=True, axis_forward="-Z", axis_up="Y",
                         apply_unit_scale=False, apply_scale_options="FBX_SCALE_NONE", global_scale=1.0,
                         path_mode="COPY", embed_textures=True, mesh_smooth_type="FACE", bake_anim=False)
print(f"PROP OK {name} faces={len(ob.data.polygons)}")
