"""Finger bones for a fist: adds finger1_<s> (first segments of the 4 fingers), finger2_<s> (the rest of the fingers)
and thumb1_<s> under hand_<s> on both hands of hero.blend and moves the finger / thumb weights onto them. Existing
bones and the rest pose stay as they are; fingers_<s> stays in the skeleton without weights.

blender -b --python tools/blender/hand_bones.py -- [--hero generated/work/hero/hero.blend] [--preview <png prefix>]
  Region thresholds (cm along the hand / across the palm towards the thumb) and fist angles: Data/rig/hands.json
  ("setup"). Writes the bones' rest (head, tail, z axis; cm, fitted rig) and the fist rotations (local quaternions
  w,x,y,z) back into Data/rig/hands.json, for export_fbx.py. Idempotent: starts again from hero_pre_hands.blend if
  present. --preview renders close-ups of both hands, open and as a fist.
Last line: HANDS OK bones=6 moved=<verts> preview=<png|->
"""
import argparse
import json
import math
import os
import shutil
import sys

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_rig  # noqa: E402
import rig_lib as R  # noqa: E402

HANDS = os.path.join(R.ROOT, "Data", "rig", "hands.json")


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hero", default=os.path.join(R.ROOT, "generated/work/hero/hero.blend"))
    ap.add_argument("--preview")
    return ap.parse_args(bl_rig.script_args())


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def hand_frame(arm, s):
    """Wrist point and axes: a along the hand, c across the palm towards the thumb, n out of the palm (medial)."""
    hb, fb = arm.data.bones[f"hand_{s}"], arm.data.bones[f"fingers_{s}"]
    w = np.array(hb.head_local)
    a = R.norm(np.array(fb.tail_local) - w)
    c = R.norm(np.array([1.0, 0, 0]) - a * a[0])  # the thumb points forward in the rest pose
    n = R.norm(np.cross(a, c))
    if n[1] * np.sign(w[1]) > 0:  # palm faces the body
        n = -n
    return w, a, c, n


def main():
    a = parse()
    cfg = json.load(open(HANDS))
    st = cfg["setup"]
    pre = a.hero.replace(".blend", "_pre_hands.blend")
    if os.path.exists(pre):
        shutil.copyfile(pre, a.hero)
    else:
        shutil.copyfile(a.hero, pre)
    bpy.ops.wm.open_mainfile(filepath=a.hero)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    ob = next(o for o in bpy.data.objects if o.type == "MESH")
    V = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    cm = bl_rig.CM
    k1, k2, tip = st["knuckle_cm"] * cm, st["middle_cm"] * cm, st["tip_cm"] * cm
    bones, moved = {}, 0
    for s in ("r", "l"):
        w, ax, c, n = hand_frame(arm, s)
        X = V - w
        S, C, H = X @ ax, X @ c, X @ n
        radial = np.linalg.norm(X - np.outer(S, ax), axis=1)
        g = {nm: ob.vertex_groups[nm] for nm in (f"lowerarm_{s}", f"hand_{s}", f"fingers_{s}")}
        gidx = {v.index: k for k, v in g.items()}
        for nm in (f"finger1_{s}", f"finger2_{s}", f"thumb1_{s}"):
            if ob.vertex_groups.get(nm):
                ob.vertex_groups.remove(ob.vertex_groups[nm])
        new = {nm: ob.vertex_groups.new(name=nm) for nm in (f"finger1_{s}", f"finger2_{s}", f"thumb1_{s}")}
        region = np.nonzero((S > -0.01) & (S < tip + 0.02) & (radial < 0.12))[0]
        wt = smooth(C, st["thumb_from_cm"] * cm, st["thumb_to_cm"] * cm) * (1 - smooth(S, st["thumb_max_cm"] * cm - 0.01, st["thumb_max_cm"] * cm))
        f1 = smooth(S, k1 - 0.008, k1 + 0.008) * (1 - smooth(S, k2 - 0.006, k2 + 0.006))
        f2 = smooth(S, k2 - 0.006, k2 + 0.006)
        thumb_pts, f_pts = [], []
        for i in map(int, region):
            v = ob.data.vertices[i]
            old = {gidx[e.group]: e.weight for e in v.groups if e.group in gidx}
            if not old:
                continue  # sleeve or body, not this hand
            other = sum(e.weight for e in v.groups if e.group not in gidx and e.group not in [x.index for x in new.values()])
            if other > sum(old.values()):
                continue
            B = sum(old.values())
            t, a1, a2 = float(wt[i]), float(f1[i]), float(f2[i])
            keep = max(0.0, 1 - t - a1 - a2)
            lo = old.get(f"lowerarm_{s}", 0.0) * keep
            hd = (old.get(f"hand_{s}", 0.0) + old.get(f"fingers_{s}", 0.0)) * keep
            g[f"lowerarm_{s}"].add([i], lo, "REPLACE") if lo > 1e-4 else g[f"lowerarm_{s}"].remove([i])
            g[f"hand_{s}"].add([i], hd, "REPLACE") if hd > 1e-4 else g[f"hand_{s}"].remove([i])
            g[f"fingers_{s}"].remove([i])
            for nm, val in ((f"thumb1_{s}", t), (f"finger1_{s}", a1), (f"finger2_{s}", a2)):
                if val * B > 1e-4:
                    new[nm].add([i], val * B, "REPLACE")
            moved += 1
            if t > 0.9:
                thumb_pts.append(V[i])
            if a1 + a2 > 0.5:
                f_pts.append(i)
        # bone placement from the mesh
        fp = np.array(f_pts)
        mid_c = float(np.median(C[fp])) * c
        mid_h = float(np.median(H[fp])) * n
        bones[f"finger1_{s}"] = (w + ax * k1 + mid_c + mid_h, w + ax * k2 + mid_c + mid_h)
        bones[f"finger2_{s}"] = (w + ax * k2 + mid_c + mid_h, w + ax * tip + mid_c + mid_h)
        tp = np.array(thumb_pts)
        root = tp[np.argmin((tp - w) @ ax)]
        root = w + ax * float((root - w) @ ax) + c * float(np.median((tp - w) @ c) * 0.8) + mid_h
        tip_pt = tp[np.argmax(np.linalg.norm(tp - root, axis=1))]
        bones[f"thumb1_{s}"] = (root, tip_pt)
        cfg.setdefault("axes", {})[s] = {"a": ax.round(4).tolist(), "c": c.round(4).tolist(), "n": n.round(4).tolist()}
    ob.vertex_groups.active_index = 0
    # bones
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    out = {}
    for nm, (h, t) in bones.items():
        s = nm[-1]
        n = np.array(cfg["axes"][s]["n"])
        b = eb.get(nm) or eb.new(nm)
        b.head, b.tail = Vector(h.tolist()), Vector(t.tolist())
        b.align_roll(Vector(n.tolist()))  # local Z towards the palm: +X rotation curls
        par = f"finger1_{s}" if nm.startswith("finger2") else f"hand_{s}"
        b.parent = eb[par]
        b.use_connect = False
        b.use_deform = True
        out[nm] = {"parent": par, "head": (h / cm).round(2).tolist(), "tail": (t / cm).round(2).tolist(),
                   "z": n.round(4).tolist()}
    bpy.ops.object.mode_set(mode="OBJECT")
    for s in ("r", "l"):
        arm.data.bones[f"fingers_{s}"].use_deform = True  # keep it in the FBX skeleton (no weights)
    cfg["bones"] = out
    cfg["fist"] = fist_quats(st, arm, cfg)
    bpy.ops.wm.save_mainfile(filepath=a.hero)
    open(HANDS, "w").write(json.dumps(cfg, indent=2) + "\n")
    prev = "-"
    if a.preview:
        prev = preview(arm, ob, cfg, a.preview)
    print(f"HANDS OK bones={len(out)} moved={moved} preview={prev}")


def fist_quats(st, arm, cfg):
    """Local rotations (w, x, y, z) of the fist. Fingers curl about local X (towards the palm); the thumb turns so its
    tip points at setup.thumb_aim_cm = [along the hand, across towards the thumb, out of the palm] from the wrist."""
    q = {}
    for s in ("r", "l"):
        q[f"finger1_{s}"] = list(Quaternion((1, 0, 0), math.radians(st["finger1_deg"])))
        q[f"finger2_{s}"] = list(Quaternion((1, 0, 0), math.radians(st["finger2_deg"])))
        ax = {k: np.array(v) for k, v in cfg["axes"][s].items()}
        w = np.array(arm.data.bones[f"hand_{s}"].head_local)
        b = arm.data.bones[f"thumb1_{s}"]
        sa, sc_, sn = (x * bl_rig.CM for x in st["thumb_aim_cm"])
        tgt = w + ax["a"] * sa + ax["c"] * sc_ + ax["n"] * sn
        rot = R.rot_between(R.norm(np.array(b.tail_local) - np.array(b.head_local)), R.norm(tgt - np.array(b.head_local)))
        rest = np.array(b.matrix_local.to_3x3())
        q[f"thumb1_{s}"] = list(Matrix((rest.T @ rot @ rest).tolist()).to_quaternion())
    return {k: [round(x, 5) for x in v] for k, v in q.items()}


def set_fist(arm, cfg, amount):
    for nm, qv in cfg["fist"].items():
        pb = arm.pose.bones[nm]
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = Quaternion().slerp(Quaternion(qv), amount)


def preview(arm, ob, cfg, prefix):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = 300
    cam = bpy.data.objects.new("hcam", bpy.data.cameras.new("hcam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.type, cam.data.ortho_scale = "ORTHO", 0.2
    arm.hide_render = True
    paths = []
    for amount in (0.0, 1.0):
        set_fist(arm, cfg, amount)
        bpy.context.view_layer.update()
        for s in ("r", "l"):
            cen = Vector(arm.data.bones[f"hand_{s}"].tail_local)
            n = Vector(cfg["axes"][s]["n"])
            c = Vector(cfg["axes"][s]["c"])
            for k, d in enumerate((-n, c, -c, Vector((0, 0, -1)))):
                cam.location = cen + d * 1.0
                cam.rotation_euler = (-d).to_track_quat("-Z", "Z" if abs(d.z) < 0.9 else "X").to_euler()
                p = f"{prefix}_{int(amount)}{s}{k}.png"
                sc.render.filepath = p
                bpy.ops.render.render(write_still=True)
                paths.append(p)
    return f"{prefix}_*.png"


if __name__ == "__main__":
    main()
