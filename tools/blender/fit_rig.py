"""Fit SK_Hero to the generated hero mesh: orient, scale to 175 cm, clean, decimate (<= 30k tris), place joints
by Data/rig/hero_fit.json, skin with automatic weights (fallback 1: weights from a voxel-remeshed copy transferred
back; fallback 2: rigid segments), save .blend and render a contact sheet (front/side, rest + test pose).

blender -b -P tools/blender/fit_rig.py -- --mesh generated/m2_hero/<mesh>.glb
    [--out generated/work/hero/hero.blend] [--sheet generated/review/hero/sheet.png]
    [--pose generated/g0/g0_video_t0.npz] [--pose-forward strike:foot_r] [--front -Y] [--weights auto|voxel|rigid]
Last stdout line: FIT OK tris=N weights=<method> unweighted=<ratio> height_cm=H sheet=<png>
"""
import argparse
import json
import os
import subprocess
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(__file__))
import bl_rig  # noqa: E402
import rig_lib as R  # noqa: E402

FIT = os.path.join(R.ROOT, "Data", "rig", "hero_fit.json")


def args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mesh", required=True)
    ap.add_argument("--out", default=os.path.join(R.ROOT, "generated/work/hero/hero.blend"))
    ap.add_argument("--sheet", default=os.path.join(R.ROOT, "generated/review/hero/sheet.png"))
    ap.add_argument("--pose", default=os.path.join(R.ROOT, "generated/g0/g0_video_t0.npz"))
    ap.add_argument("--pose-forward", default="strike:foot_r")
    ap.add_argument("--front", default=None, help="mesh axis the face looks along after import (default hero_fit.json)")
    ap.add_argument("--weights", default="auto", choices=["auto", "voxel", "rigid"])
    return ap.parse_args(bl_rig.script_args())


# ---------------------------------------------------------------- mesh preparation

def import_mesh(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ext = os.path.splitext(path)[1].lower()
    if ext in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    elif ext == ".ply":
        bpy.ops.wm.ply_import(filepath=path)
    else:
        raise SystemExit(f"FIT FAIL unsupported mesh {ext}")
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in list(bpy.context.scene.objects):
        if o.type != "MESH":
            bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.parent = None
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.name = "Hero"
    return ob


def verts(ob):
    a = np.zeros(len(ob.data.vertices) * 3)
    ob.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def orient_and_scale(ob, front, height_cm):
    ax = {"+X": (1, 0, 0), "-X": (-1, 0, 0), "+Y": (0, 1, 0), "-Y": (0, -1, 0)}[front.upper()]
    yaw = -np.arctan2(ax[1], ax[0])
    ob.data.transform(Matrix.Rotation(yaw, 4, "Z"))
    v = verts(ob)
    lo, hi = v.min(0), v.max(0)
    s = height_cm * bl_rig.CM / (hi[2] - lo[2])
    ob.data.transform(Matrix.Diagonal((s, s, s, 1)))
    v = verts(ob)
    lo, hi = v.min(0), v.max(0)
    c = (lo + hi) / 2
    ob.data.transform(Matrix.Translation((-c[0], -c[1], -lo[2])))
    ob.data.update()


def remove_hidden(ob, rays=24, keep_ratio=0.8):
    """Delete faces whose vertices cannot see outside (Trellis puts a body inside the wide gi trousers/sleeves;
    skinning it separately makes trousers stay behind when the leg moves). A vertex is hidden if every ray of a
    fixed hemisphere-covering set hits the mesh again."""
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    k = np.arange(rays) + 0.5
    phi, th = np.arccos(1 - 2 * k / rays), np.pi * (1 + 5 ** 0.5) * k
    dirs = [Vector(d) for d in np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1).tolist()]
    hidden = np.zeros(len(bm.verts), bool)
    for v in bm.verts:
        hidden[v.index] = all(tree.ray_cast(v.co + d * 0.001, d, 5.0)[0] is not None for d in dirs)
    faces = [f for f in bm.faces if all(hidden[v.index] for v in f.verts)]
    if faces and len(faces) < keep_ratio * len(bm.faces):
        bmesh.ops.delete(bm, geom=faces, context="FACES_ONLY")
        loose = [v for v in bm.verts if not v.link_faces]
        bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    return len(faces)


def drop_small_parts(bm, frac=0.02):
    """Delete connected parts with fewer than frac x the vertices of the biggest part (floaters, inner leftovers)."""
    seen, parts = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, comp = [v], []
        seen.add(v.index)
        while stack:
            x = stack.pop()
            comp.append(x)
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen:
                    seen.add(y.index)
                    stack.append(y)
        parts.append(comp)
    big = max(len(p) for p in parts)
    drop = [x for p in parts if len(p) < frac * big for x in p]
    if drop:
        bmesh.ops.delete(bm, geom=drop, context="VERTS")
    return len(drop)


def clean_and_decimate(ob, max_tris, hidden_first=True):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    drop = drop_small_parts(bm)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    hidden = remove_hidden(ob) if hidden_first else 0
    if hidden:
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.verts.ensure_lookup_table()
        drop_small_parts(bm)
        bm.to_mesh(ob.data)
        bm.free()
    tris = len(ob.data.polygons)
    if tris > max_tris:
        mod = ob.modifiers.new("dec", "DECIMATE")
        mod.ratio = (max_tris * 0.97) / tris
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=mod.name)
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.to_mesh(ob.data)
        bm.free()
    return len(ob.data.polygons), drop, hidden


# ---------------------------------------------------------------- joint fitting (cm)

def slab(v, z, w):
    return v[np.abs(v[:, 2] - z) < w]


def central_cluster(s, gap=2.0):
    """Vertices of the contiguous run (in y) that contains y=0: the trunk without arms."""
    if len(s) == 0:
        return s
    ys = np.sort(s[:, 1])
    k = np.searchsorted(ys, 0.0)
    lo = hi = min(k, len(ys) - 1)
    while lo > 0 and ys[lo] - ys[lo - 1] < gap:
        lo -= 1
    while hi < len(ys) - 1 and ys[hi + 1] - ys[hi] < gap:
        hi += 1
    return s[(s[:, 1] >= ys[lo]) & (s[:, 1] <= ys[hi])]


def fit_joints(v, sk, fit):
    H = fit["height_cm"]
    w = fit["slab_cm"]
    T, L, A = fit["trunk"], fit["legs"], fit["arms"]
    J = {}
    trunk_x = lambda z: (central_cluster(slab(v, z, w))[:, 0].mean() if len(slab(v, z, w)) else 0.0)
    for n in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01", "head"):
        z = T[n] * H
        J[n] = np.array([trunk_x(z), 0.0, z])
    J["root"] = np.array([J["pelvis"][0], 0.0, 0.0])
    head_tail = np.array([J["head"][0], 0.0, T["head_tail"] * H])
    hip = central_cluster(slab(v, L["thigh"] * H, w))
    hip_half = (hip[:, 1].max() - hip[:, 1].min()) / 2 if len(hip) else 0.1 * H
    chest = central_cluster(slab(v, A["shoulder"]["height"] * H - 0.06 * H, w))
    chest_half = (chest[:, 1].max() - chest[:, 1].min()) / 2 if len(chest) else 0.1 * H
    tails = {}
    for side, sg in (("l", 1), ("r", -1)):
        hv = v[v[:, 1] * sg > 0]
        J["thigh_" + side] = np.array([trunk_x(L["thigh"] * H), sg * hip_half * L["thigh_inset"], L["thigh"] * H])
        for n in ("calf", "foot"):
            s = slab(hv, L[n] * H, w)
            s = s[np.abs(s[:, 1]) < 0.25 * H]  # ignore hands hanging at knee height
            J[f"{n}_{side}"] = s.mean(0) if len(s) else J["thigh_" + side] * [1, 1, 0] + [0, 0, L[n] * H]
        foot = hv[(hv[:, 2] < 0.06 * H) & (np.abs(hv[:, 1]) < 0.25 * H)]
        toe = foot[np.argmax(foot[:, 0])] if len(foot) else J["foot_" + side] + [20, 0, 0]
        ank = J["foot_" + side]
        ball = ank + (toe - ank) * L["ball_along_foot"]
        ball[2] = L["ball_height"] * H
        J["ball_" + side] = ball
        tails["ball_" + side] = np.array([toe[0], ball[1], ball[2]])
        # arms: fingertip = farthest vertex sideways above hip height
        upper = hv[hv[:, 2] > 0.35 * H]
        tip = upper[np.argmax(np.abs(upper[:, 1]))]
        sh = np.array([J["spine_03"][0], sg * (chest_half + A["shoulder"]["side_from_trunk_edge"] * H), A["shoulder"]["height"] * H])
        J["clavicle_" + side] = np.array([J["spine_03"][0], sg * A["clavicle"]["side"] * H, A["clavicle"]["height"] * H])
        J["upperarm_" + side] = sh
        d = tip - sh
        for n, f in (("lowerarm", A["elbow"]), ("hand", A["wrist"]), ("fingers", A["fingers"])):
            p = sh + d * f
            # recentre inside the arm: vertices within a thin slab perpendicular to the arm line near p
            u = d / np.linalg.norm(d)
            rel = upper - p
            along = rel @ u
            near = upper[(np.abs(along) < w) & (np.linalg.norm(rel - np.outer(along, u), axis=1) < 0.06 * H)]
            J[f"{n}_{side}"] = near.mean(0) if len(near) > 5 else p
        tails["fingers_" + side] = tip
    heads = np.array([J[n] for n in sk.names])
    tl = []
    for i, n in enumerate(sk.names):
        c = sk.primary_child(i)
        if n in tails:
            tl.append(tails[n])
        elif n == "head":
            tl.append(head_tail)
        elif n == "root":
            tl.append(heads[i] + [0, 0, 20])
        elif c is not None:
            tl.append(heads[c])
        else:
            tl.append(heads[i] + (sk.tails[i] - sk.heads[i]))
    return heads, np.array(tl)


# ---------------------------------------------------------------- skinning

def unweighted_ratio(ob):
    n = sum(1 for v in ob.data.vertices if not any(g.weight > 1e-4 for g in v.groups))
    return n / max(1, len(ob.data.vertices))


def parent_auto(ob, arm):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")


def weights_voxel(ob, arm, voxel_m):
    proxy = ob.copy()
    proxy.data = ob.data.copy()
    proxy.name = "HeroVoxel"
    bpy.context.scene.collection.objects.link(proxy)
    proxy.vertex_groups.clear()
    proxy.modifiers.clear()
    proxy.parent = None
    m = proxy.modifiers.new("vox", "REMESH")
    m.mode, m.voxel_size = "VOXEL", voxel_m
    bpy.context.view_layer.objects.active = proxy
    bpy.ops.object.modifier_apply(modifier=m.name)
    parent_auto(proxy, arm)
    print(f"voxel proxy: verts={len(proxy.data.vertices)} groups={len(proxy.vertex_groups)} unweighted={unweighted_ratio(proxy):.4f}")
    ob.vertex_groups.clear()
    for g in proxy.vertex_groups:
        ob.vertex_groups.new(name=g.name)
    dt = ob.modifiers.new("dt", "DATA_TRANSFER")
    dt.object = proxy
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "NAME"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=dt.name)
    r = unweighted_ratio(proxy)
    bpy.data.objects.remove(proxy)
    return r


def weights_rigid(ob, arm, sk, only_unweighted=False):
    """Every vertex (or only the unweighted ones) 100 % to the nearest bone segment (deforming bones only)."""
    sel = None
    if only_unweighted:
        sel = np.array([not any(g.weight > 1e-4 for g in v.groups) for v in ob.data.vertices])
        if not sel.any():
            return
    else:
        ob.vertex_groups.clear()
    v = verts(ob) / bl_rig.CM
    names = [n for n in sk.names if n != "root"]
    hs = np.array([sk.heads[sk.idx[n]] for n in names])
    ts = np.array([sk.tails[sk.idx[n]] for n in names])
    seg = ts - hs
    t = np.clip(np.einsum("vbk,bk->vb", v[:, None] - hs[None], seg) / np.maximum((seg ** 2).sum(1), 1e-9), 0, 1)
    d = np.linalg.norm(v[:, None] - (hs[None] + t[..., None] * seg[None]), axis=2)
    best = d.argmin(1)
    for b, n in enumerate(names):
        g = ob.vertex_groups.get(n) or ob.vertex_groups.new(name=n)
        idx = np.nonzero((best == b) & (sel if sel is not None else True))[0].tolist()
        if idx:
            g.add(idx, 1.0, "REPLACE")


def bind(ob, arm, sk, method, fit):
    maxr = fit["weights"]["max_unweighted_ratio"]
    order = {"auto": ["auto", "voxel", "rigid"], "voxel": ["voxel", "rigid"], "rigid": ["rigid"]}[method]
    for m in order:
        if m == "auto":
            parent_auto(ob, arm)
        elif m == "voxel":
            for vs in fit["weights"]["voxel_sizes_cm"]:  # finer first; heat weighting fails on thin voxel shells
                if weights_voxel(ob, arm, vs * bl_rig.CM) <= maxr:
                    break
        else:
            weights_rigid(ob, arm, sk)
        r = unweighted_ratio(ob)
        print(f"weights {m}: unweighted={r:.4f}")
        if r <= maxr or m == "rigid":
            if r > 0:
                weights_rigid(ob, arm, sk, only_unweighted=True)  # stragglers follow the nearest bone
            break
    ob.parent = arm
    mod = next((x for x in ob.modifiers if x.type == "ARMATURE"), None) or ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm
    return m, r


# ---------------------------------------------------------------- render

def setup_render(px=360):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "STUDIO"
    sc.display.shading.color_type = "TEXTURE"
    sc.display.shading.show_object_outline = True
    sc.render.resolution_x, sc.render.resolution_y = px, px
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("w")
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 2.2
    sc.camera = cam
    return cam


def shoot(cam, view, path):
    # front: camera on +X looking at the face (-X); side: camera on -Y looking +Y (character faces screen right)
    if view == "front":
        cam.location, cam.rotation_euler = (4, 0, 0.92), (np.pi / 2, 0, np.pi / 2)
    else:
        cam.location, cam.rotation_euler = (0, -4, 0.92), (np.pi / 2, 0, 0)
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def test_pose(arm, sk_fit, npz, forward):
    """Impact-like frame of a G0 take retargeted on the fitted skeleton; falls back to a hand-made guard pose."""
    if npz and os.path.exists(npz):
        t = R.source_targets(R.load_motion(npz), sk_fit, forward=forward)
        G, P = R.retarget(t, sk_fit)
        T = R.tails_of(G, P, sk_fit)
        f = int(np.argmax(T[:, sk_fit.idx["foot_r"], 2]))
        bl_rig.apply_pose(arm, sk_fit, G[f], P[f])
        return f"{os.path.basename(npz)}#{f}"
    return "rest"


def main():
    a = args()
    fit = json.load(open(FIT))
    sk = R.Skeleton()
    ob = import_mesh(a.mesh)
    orient_and_scale(ob, a.front or fit["front_axis"], fit["height_cm"])
    tris, dropped, hidden = clean_and_decimate(ob, fit["max_triangles"], fit.get("remove_hidden", True))
    v = verts(ob) / bl_rig.CM
    heads, tails = fit_joints(v, sk, fit)
    sk_fit = sk.with_joints(heads, tails)
    arm = bl_rig.build_armature(sk_fit)
    method, ratio = bind(ob, arm, sk_fit, a.weights, fit)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump({"bones": [{"name": n, "head": heads[i].round(2).tolist(), "tail": tails[i].round(2).tolist()}
                         for i, n in enumerate(sk.names)], "triangles": tris, "weights": method,
               "unweighted": round(ratio, 4), "mesh": os.path.relpath(a.mesh, R.ROOT)},
              open(os.path.splitext(a.out)[0] + "_fit.json", "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=a.out)
    # contact sheet
    shots = []
    if a.sheet:
        d = os.path.dirname(a.sheet)
        os.makedirs(d, exist_ok=True)
        cam = setup_render()
        for v_ in ("front", "side"):
            p = os.path.join(d, f"rest_{v_}.png"); shoot(cam, v_, p); shots.append(p)
        label = test_pose(arm, sk_fit, a.pose, a.pose_forward)
        for v_ in ("front", "side"):
            p = os.path.join(d, f"pose_{v_}.png"); shoot(cam, v_, p); shots.append(p)
        py = os.path.join(R.ROOT, "run/venv/bin/python")
        subprocess.run([py if os.path.exists(py) else "python3", os.path.join(R.ROOT, "tools/check/contact_sheet.py"),
                        a.sheet, *shots, "--cell", "360", "--cols", "4"], check=False)
        print(f"test pose: {label}")
    h = (v[:, 2].max() - v[:, 2].min())
    print(f"FIT OK tris={tris} dropped_verts={dropped} hidden_faces={hidden} weights={method} unweighted={ratio:.4f} height_cm={h:.1f} sheet={a.sheet}")


main()
