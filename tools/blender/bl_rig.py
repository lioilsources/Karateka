"""Blender helpers shared by fit_rig / retarget / polish / export (run inside `blender -b`).
Blender scenes are in metres; Data/rig/skeleton.json and rig_lib are in cm (factor 0.01 here)."""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import rig_lib as R  # noqa: E402

CM = 0.01


def script_args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def build_armature(sk, name="SK_Hero", coll=None):
    """Armature whose bone rest matrices equal rig_lib rest matrices (Y = aim, Z = rest Z)."""
    data = bpy.data.armatures.new(name)
    arm = bpy.data.objects.new(name, data)
    (coll or bpy.context.scene.collection).objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    ebs = {}
    for i, n in enumerate(sk.names):
        eb = data.edit_bones.new(n)
        eb.head = Vector((sk.heads[i] * CM).tolist())
        eb.tail = Vector((sk.tails[i] * CM).tolist())
        eb.align_roll(Vector(sk.rest[i][:, 2].tolist()))
        ebs[n] = eb
    for i, n in enumerate(sk.names):
        p = sk.parents[i]
        if p >= 0:
            ebs[n].parent = ebs[sk.names[p]]
            ebs[n].use_connect = False
        ebs[n].use_deform = n != "root"
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def m4(rot, pos):
    m = Matrix(np.asarray(rot).tolist()).to_4x4()
    m.translation = Vector((np.asarray(pos) * CM).tolist())
    return m


def apply_pose(arm, sk, G, P, frame=None):
    """Set pose bones so armature-space bone matrices are [G | P]; keyframe if frame is given.
    matrix_basis = (M_parent @ Rest_parent^-1 @ Rest_bone)^-1 @ M_bone (what Blender inverts internally)."""
    bones = arm.data.bones
    M = {}
    for i, n in enumerate(sk.names):
        M[n] = m4(G[i], P[i])
        rest = bones[n].matrix_local
        p = sk.parents[i]
        if p < 0:
            basis = rest.inverted() @ M[n]
        else:
            pn = sk.names[p]
            basis = (M[pn] @ bones[pn].matrix_local.inverted() @ rest).inverted() @ M[n]
        pb = arm.pose.bones[n]
        pb.rotation_mode = "QUATERNION"
        pb.matrix_basis = basis
        if frame is not None:
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if n in ("root", "pelvis"):
                pb.keyframe_insert("location", frame=frame)


def armature_skeleton(arm, sk):
    """rig_lib.Skeleton with this armature's rest joints (cm)."""
    b = arm.data.bones
    heads = [np.array(b[n].head_local) / CM for n in sk.names]
    tails = [np.array(b[n].tail_local) / CM for n in sk.names]
    return sk.with_joints(heads, tails)


def bake_positions(arm, sk, f0, f1):
    """Evaluated hero joint heads/tails (cm) and global rotations per frame from the armature's action."""
    sc = bpy.context.scene
    P, T, G = [], [], []
    for f in range(f0, f1 + 1):
        sc.frame_set(f)
        P.append([np.array(arm.pose.bones[n].head) / CM for n in sk.names])
        T.append([np.array(arm.pose.bones[n].tail) / CM for n in sk.names])
        G.append([np.array(arm.pose.bones[n].matrix.to_3x3()) for n in sk.names])
    return np.array(P), np.array(T), np.array(G)
