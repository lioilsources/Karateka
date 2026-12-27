"""Import a motion (BVH or npz from tools/gen/l40s/gem_to_npz.py) into an armature, save .blend,
print joint/frame counts and render a stick-figure contact sheet (pure numpy + zlib, no extra deps).

blender -b -P tools/blender/import_motion.py -- <in.bvh|in.npz> --out <file.blend> --sheet <file.png>
    [--axes y,z] [--cols 8] [--cells 16]

Writes <out>.json: {"joints": J, "frames": F, "fps": fps, "source": in}. Last stdout line:
  IMPORT OK joints=J frames=F fps=X
"""
import argparse
import json
import struct
import sys
import zlib

import bpy
import numpy as np
from mathutils import Vector


def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet")
    ap.add_argument("--axes", default="y,z", help="world axes for the sheet: horizontal,vertical; prefix - to flip (y,z = side view of GEM-X npz)")
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--cells", type=int, default=16)
    return ap.parse_args(argv)


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def from_bvh(path):
    bpy.ops.import_anim.bvh(filepath=path, axis_forward="-Z", axis_up="Y", update_scene_fps=True)
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    sc = bpy.context.scene
    names = [b.name for b in arm.pose.bones]
    parents = np.array([names.index(b.parent.name) if b.parent else -1 for b in arm.pose.bones], np.int32)
    frames = []
    for f in range(sc.frame_start, sc.frame_end + 1):
        sc.frame_set(f)
        frames.append([list(arm.matrix_world @ b.head) for b in arm.pose.bones])
    return np.array(frames, np.float32), parents, float(sc.render.fps)


def from_npz(path):
    d = np.load(path, allow_pickle=False)
    pos, parents, fps = d["positions"].astype(np.float32), d["parents"].astype(np.int32), float(d["fps"])
    F, J, _ = pos.shape
    sc = bpy.context.scene
    sc.render.fps = max(1, round(fps))
    sc.frame_start, sc.frame_end = 1, F
    empties = []
    for j in range(J):
        e = bpy.data.objects.new(f"j{j:02d}", None)
        e.empty_display_size = 0.03
        sc.collection.objects.link(e)
        for f in range(F):
            e.location = Vector(pos[f, j].tolist())
            e.keyframe_insert("location", frame=f + 1)
        empties.append(e)
    # armature: one bone per child joint, driven by constraints, then baked to an action
    arm_data = bpy.data.armatures.new("motion")
    arm = bpy.data.objects.new("motion", arm_data)
    sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for j in range(J):
        p = parents[j]
        if p < 0:
            continue
        b = arm_data.edit_bones.new(f"b{j:02d}")
        b.head, b.tail = Vector(pos[0, p].tolist()), Vector(pos[0, j].tolist())
        if (b.tail - b.head).length < 1e-4:
            b.tail = b.head + Vector((0, 0, 0.01))
    bpy.ops.object.mode_set(mode="POSE")
    for pb in arm.pose.bones:
        j = int(pb.name[1:])
        c = pb.constraints.new("COPY_LOCATION"); c.target = empties[parents[j]]
        c = pb.constraints.new("STRETCH_TO"); c.target = empties[j]
    if arm.pose.bones:
        bpy.ops.pose.select_all(action="SELECT")
        bpy.ops.nla.bake(frame_start=1, frame_end=F, only_selected=True, visual_keying=True,
                         clear_constraints=True, bake_types={"POSE"})
    bpy.ops.object.mode_set(mode="OBJECT")
    return pos, parents, fps


def png(path, img):
    h, w = img.shape[:2]
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def line(img, p0, p1, col):
    n = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 1
    for t in np.linspace(0, 1, n):
        x, y = int(round(p0[0] + (p1[0] - p0[0]) * t)), int(round(p0[1] + (p1[1] - p0[1]) * t))
        img[max(0, y - 1):y + 2, max(0, x - 1):x + 2] = col


def sheet(path, pos, parents, axes, cols, cells, cell=160):
    ax = [(1 if not a.startswith("-") else -1, "xyz".index(a.strip("-"))) for a in axes.split(",")]
    F = pos.shape[0]
    idx = np.linspace(0, F - 1, min(cells, F)).round().astype(int)
    pts = np.stack([pos[..., ax[0][1]] * ax[0][0], pos[..., ax[1][1]] * ax[1][0]], -1)
    lo, hi = pts.reshape(-1, 2).min(0), pts.reshape(-1, 2).max(0)
    scale = (cell - 20) / max(hi - lo)
    rows = (len(idx) + cols - 1) // cols
    img = np.full((rows * cell, cols * cell, 3), 255, np.uint8)
    for k, f in enumerate(idx):
        ox, oy = (k % cols) * cell + 10, (k // cols) * cell + 10
        img[oy - 10:oy - 9 + cell, ox - 10] = 200
        xy = [(ox + (p[0] - lo[0]) * scale, oy + (cell - 20) - (p[1] - lo[1]) * scale) for p in pts[f]]
        for j, p in enumerate(parents):
            if p >= 0:
                line(img, xy[p], xy[j], (20, 20, 20))
        for x, y in xy:
            img[int(y) - 2:int(y) + 3, int(x) - 2:int(x) + 3] = (200, 30, 30)
    png(path, img)


def main():
    a = args()
    clear_scene()
    pos, parents, fps = from_bvh(a.src) if a.src.lower().endswith(".bvh") else from_npz(a.src)
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    F, J = pos.shape[:2]
    if a.sheet:
        sheet(a.sheet, pos, parents, a.axes, a.cols, a.cells)
    json.dump({"joints": int(J), "frames": int(F), "fps": fps, "source": a.src},
              open(a.out.rsplit(".", 1)[0] + ".json", "w"))
    print(f"IMPORT OK joints={J} frames={F} fps={fps}")


main()
