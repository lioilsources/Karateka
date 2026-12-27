"""Black side silhouette of a move at impact: orthographic from the side (camera on -Y, character faces screen right),
256 px for 2.5 m, root at the horizontal centre, ground on the bottom edge.

blender -b -P tools/blender/render_silhouette.py -- --move front_kick [--frame N] [--px 256]
Pose: generated/work/<move>/final.npz at game frame `startup` (first active frame) unless --frame. Uses the posed hero
mesh from generated/work/hero/hero.blend when present, else capsules around the bones.
Writes generated/review/<move>/silhouette.png. Last line: SILHOUETTE OK png=<path> fill=<ratio> mode=mesh|capsules
"""
import argparse
import os
import struct
import sys
import zlib

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_lib as R  # noqa: E402

SPAN_CM = 250.0
RADIUS_CM = {"pelvis": 13, "spine_01": 13, "spine_02": 14, "spine_03": 15, "neck_01": 6, "head": 10,
             "clavicle": 5, "upperarm": 5.5, "lowerarm": 4.5, "hand": 4, "fingers": 3,
             "thigh": 8, "calf": 6, "foot": 4.5, "ball": 3.5}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--frame", type=int)
    ap.add_argument("--px", type=int, default=256)
    ap.add_argument("--src", help="default generated/work/<move>/final.npz")
    ap.add_argument("--out")
    ap.add_argument("--capsules", action="store_true", help="ignore the hero mesh")
    return ap.parse_args(argv)


def write_png(path, gray):
    h, w = gray.shape
    raw = b"".join(b"\x00" + gray[y].tobytes() for y in range(h))
    ch = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + ch(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 0, 0, 0, 0))
                + ch(b"IDAT", zlib.compress(raw, 6)) + ch(b"IEND", b""))


def capsules(P, T, sk, root_x, px):
    """Rasterise bone capsules in the x/z plane -> uint8 image (0 = body)."""
    s = px / SPAN_CM
    xs = (np.arange(px) + 0.5) / s - SPAN_CM / 2 + root_x
    zs = SPAN_CM - (np.arange(px) + 0.5) / s
    X, Z = np.meshgrid(xs, zs)
    pts = np.stack([X, Z], -1)
    body = np.zeros((px, px), bool)
    for i, n in enumerate(sk.names):
        if n == "root":
            continue
        r = RADIUS_CM.get(n.rsplit("_", 1)[0] if n[-2:] in ("_l", "_r") else n, 5)
        a, b = P[i][[0, 2]], T[i][[0, 2]]
        ab = b - a
        t = np.clip(((pts - a) @ ab) / max(ab @ ab, 1e-9), 0, 1)
        d = np.linalg.norm(pts - (a + t[..., None] * ab), axis=-1)
        body |= d < r
    return np.where(body, 0, 255).astype(np.uint8)


def render_mesh(G, P, sk, root_x, px, out):
    import bpy
    import bl_rig
    bpy.ops.wm.open_mainfile(filepath=os.path.join(R.ROOT, "generated/work/hero/hero.blend"))
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    bl_rig.apply_pose(arm, sk, G, P)
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.display.shading.light = "FLAT"
    sc.display.shading.color_type = "SINGLE"
    sc.display.shading.single_color = (0, 0, 0)
    sc.display.shading.show_object_outline = False
    sc.view_settings.view_transform = "Standard"
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.color = (1, 1, 1)
    sc.render.film_transparent = False
    sc.render.resolution_x = sc.render.resolution_y = px
    cam = bpy.data.objects.new("silcam", bpy.data.cameras.new("silcam"))
    sc.collection.objects.link(cam)
    cam.data.type, cam.data.ortho_scale = "ORTHO", SPAN_CM * bl_rig.CM
    cam.location = (root_x * bl_rig.CM, -5.0, SPAN_CM / 2 * bl_rig.CM)
    cam.rotation_euler = (np.pi / 2, 0, 0)
    sc.camera = cam
    for o in bpy.data.objects:
        if o.type not in ("MESH", "ARMATURE", "CAMERA"):
            o.hide_render = True
    sc.render.filepath = out
    sc.render.image_settings.color_mode = "BW"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(out)
    a = np.array(img.pixels[:]).reshape(px, px, 4)[::-1, :, 0]
    return np.where(a < 0.5, 0, 255).astype(np.uint8)


def main():
    a = parse()
    mv = __import__("json").load(open(os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")))
    m, sk = R.load_hero_motion(a.src or os.path.join(R.ROOT, "generated", "work", a.move, "final.npz"))
    G, P = R.fk(m["L"], m["root"], m["pelvis"], sk)
    T = R.tails_of(G, P, sk)
    f = a.frame if a.frame is not None else min(mv["startup"], len(G) - 1)
    out = a.out or os.path.join(R.ROOT, "generated", "review", a.move, "silhouette.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    root_x = float(P[f, 0, 0])
    mode = "capsules"
    img = None
    if not a.capsules and os.path.exists(os.path.join(R.ROOT, "generated/work/hero/hero.blend")):
        try:
            img = render_mesh(G[f], P[f], sk, root_x, a.px, out)
            mode = "mesh"
        except ImportError:
            img = None
    if img is None:
        img = capsules(P[f], T[f], sk, root_x, a.px)
    write_png(out, img)
    print(f"SILHOUETTE OK png={os.path.relpath(out, R.ROOT)} fill={(img == 0).mean():.3f} mode={mode} frame={f}")


if __name__ == "__main__":
    main()
