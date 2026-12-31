"""Export SK_Hero animation (and once the mesh) to FBX for Unreal; root motion goes to advance_mm, the clip stays in place.

blender -b -P tools/blender/export_fbx.py -- --move front_kick          -> generated/work/front_kick/AS_Hero_FrontKick.fbx
blender -b -P tools/blender/export_fbx.py -- --mesh                     -> generated/work/hero/SK_Hero.fbx (from hero.blend)

Move export: reads generated/work/<move>/final.npz (60 fps), writes advance_mm (per-frame root x deltas in mm, ints) into
Data/moves/<move>.json and shifts hitbox x0/x1 so that range_mm = sum(advance[:startup+1]) + x1 + 250 still holds
(range_mm is the intent; run tools/data/build_moves.py afterwards). FBX axes/scale for UE *(to verify in M2 import)*:
metres scene, apply_unit_scale, forward -Z, up Y, no leaf bones, deform bones only.
Finger bones (Data/rig/hands.json) are added to every clip; "fist" in the move json = [open_until, closed_from,
closed_until, open_from] game frames keys the fist (hand_bones.py), otherwise the hands stay at rest (open).
Last line: EXPORT OK fbx=<path> frames=N advance_mm=<sum>
"""
import argparse
import json
import os
import sys

import bpy
import numpy as np
from mathutils import Quaternion, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_rig  # noqa: E402
import rig_lib as R  # noqa: E402

FBX_OPTS = dict(apply_unit_scale=True, apply_scale_options="FBX_SCALE_ALL", axis_forward="-Z", axis_up="Y",
                add_leaf_bones=False, primary_bone_axis="Y", secondary_bone_axis="X", use_armature_deform_only=True,
                armature_nodetype="NULL", bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False,
                bake_anim_force_startend_keying=True, bake_anim_simplify_factor=0.0)


def parse():
    ap = argparse.ArgumentParser()
    ap.add_argument("--move")
    ap.add_argument("--mesh", action="store_true")
    ap.add_argument("--hero", default=os.path.join(R.ROOT, "generated/work/hero/hero.blend"))
    return ap.parse_args(bl_rig.script_args())


def camel(move):
    return "".join(p.capitalize() for p in move.split("_"))


def export_mesh(a):
    if not os.path.exists(a.hero):
        print(f"EXPORT FAIL missing {a.hero} (run fit_rig.py)")
        sys.exit(1)
    bpy.ops.wm.open_mainfile(filepath=a.hero)
    for o in bpy.data.objects:
        o.select_set(o.type in ("MESH", "ARMATURE"))
    out = os.path.join(os.path.dirname(a.hero), "SK_Hero.fbx")
    bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"ARMATURE", "MESH"},
                             bake_anim=False, path_mode="COPY", embed_textures=True, mesh_smooth_type="FACE", **FBX_OPTS)
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    print(f"EXPORT OK fbx={os.path.relpath(out, R.ROOT)} tris={tris}")


HANDS = os.path.join(R.ROOT, "Data", "rig", "hands.json")


def add_hand_bones(arm):
    """Finger bones of Data/rig/hands.json (tools/blender/hand_bones.py), same rest as in hero.blend / SK_Hero.fbx."""
    if not os.path.exists(HANDS) or "bones" not in json.load(open(HANDS)):
        return {}
    cfg = json.load(open(HANDS))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    for nm, b in cfg["bones"].items():
        e = eb.new(nm)
        e.head = Vector((np.array(b["head"]) * bl_rig.CM).tolist())
        e.tail = Vector((np.array(b["tail"]) * bl_rig.CM).tolist())
        e.align_roll(Vector(b["z"]))
    for nm, b in cfg["bones"].items():
        eb[nm].parent = eb[b["parent"]]
        eb[nm].use_connect = False
        eb[nm].use_deform = True
    bpy.ops.object.mode_set(mode="OBJECT")
    return cfg["fist"]


def fist_amount(keys, f):
    """keys = [open_until, closed_from, closed_until, open_from] in game frames (0 = open, 1 = fist)."""
    if not keys:
        return 0.0
    a, b, c, d = keys
    if f <= a or f >= d:
        return 0.0
    if f < b:
        t = (f - a) / (b - a)
    elif f <= c:
        return 1.0
    else:
        t = (d - f) / (d - c)
    return t * t * (3 - 2 * t)


def export_move(a):
    mv_path = os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")
    mv = json.load(open(mv_path))
    work = os.path.join(R.ROOT, "generated", "work", a.move)
    m, sk = R.load_hero_motion(os.path.join(work, "final.npz"))
    L, root, pelvis = m["L"], m["root"].copy(), m["pelvis"].copy()
    F = len(L)
    # root motion -> advance_mm, clip in place
    dx_mm = np.round(np.diff(np.concatenate([[0.0], root[:, 0] - root[0, 0]])) * 10).astype(int)
    advance = [int(v) for v in dx_mm]
    if not any(advance):
        advance = []
    pelvis[:, :2] -= root[:, :2] - root[0, :2]
    root[:] = root[0]
    G, P = R.fk(L, root, pelvis, sk)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    arm = bl_rig.build_armature(sk)
    fist = add_hand_bones(arm)
    sc = bpy.context.scene
    sc.render.fps = 60
    sc.frame_start, sc.frame_end = 1, F
    for f in range(F):
        bl_rig.apply_pose(arm, sk, G[f], P[f], frame=f + 1)
        k = fist_amount(mv.get("fist"), f)
        for nm, q in fist.items():
            pb = arm.pose.bones[nm]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = Quaternion().slerp(Quaternion(q), k)
            pb.keyframe_insert("rotation_quaternion", frame=f + 1)
    arm.animation_data.action.name = f"AS_Hero_{camel(a.move)}"
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    out = os.path.join(work, f"AS_Hero_{camel(a.move)}.fbx")
    bpy.ops.export_scene.fbx(filepath=out, use_selection=True, object_types={"ARMATURE"}, bake_anim=True, **FBX_OPTS)
    # data: keep the range invariant
    su = mv["startup"]
    shift = sum(advance[: su + 1]) - sum(mv.get("advance_mm", [])[: su + 1])
    mv["advance_mm"] = advance
    if shift:
        mv["hitbox"]["x0"] -= shift
        mv["hitbox"]["x1"] -= shift
    open(mv_path, "w").write(json.dumps(mv, indent=2) + "\n")
    print(f"EXPORT OK fbx={os.path.relpath(out, R.ROOT)} frames={F} advance_mm={sum(advance)} hitbox_shift_mm={-shift}")


a = parse()
if a.mesh:
    export_mesh(a)
elif a.move:
    export_move(a)
else:
    print("usage: export_fbx.py -- --move <move> | --mesh")
    sys.exit(2)
