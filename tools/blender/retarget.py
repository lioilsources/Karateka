"""Retarget a source take (GEM-X/SOMA npz from tools/gen/l40s/gem_to_npz.py) onto SK_Hero.

blender -b -P tools/blender/retarget.py -- --move front_kick [--take N] [--src <npz>] [--forward strike:foot_r]
python3 tools/blender/retarget.py --move front_kick --src generated/g0/g0_video_t0.npz     # numpy only, no .blend

Source default: generated/{m2,m3}_<move>/<m2|m3>_<move>_video_t<take>.npz (source.group, e.g. "m3b", picks the batch). Without Data/moves/<move>.json (reactions) the
forward axis is the hips. Rig: the fitted hero rig (generated/work/hero/hero_fit.json)
if present, else Data/rig/skeleton.json. Writes generated/work/<move>/retarget.npz (hero motion, source fps) and, under
Blender, retarget.blend with the keyed SK_Hero armature. Last line: RETARGET OK frames=F fps=X rig=fitted|skeleton src=...
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_lib as R  # noqa: E402

try:
    import bpy  # noqa: F401
    IN_BLENDER = True
except ImportError:
    IN_BLENDER = False


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--take", type=int)
    ap.add_argument("--src")
    ap.add_argument("--forward", help="hips | feet | strike:<bone> (default polish.forward or strike:<strike_bone>)")
    ap.add_argument("--out-dir")
    return ap.parse_args(argv)


def main():
    a = parse()
    mv_path = os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")
    # Reactions (block_*, hit_*, knockdown, ko) have no move data: forward from the hips, M3 batch source.
    move = json.load(open(mv_path)) if os.path.exists(mv_path) else {"source": {}, "polish": {"forward": "hips"}}
    take = a.take if a.take is not None else move["source"].get("take", 0)
    src = a.src or next((p for p in (os.path.join(R.ROOT, "generated", f"{g}_{a.move}", f"{g}_{a.move}_video_t{take}.npz")
                                     for g in ([move["source"]["group"]] if move["source"].get("group") else ["m2", "m3"]))
                 if os.path.exists(p)),
                        os.path.join(R.ROOT, "generated", f"m2_{a.move}", f"m2_{a.move}_video_t{take}.npz"))
    if not os.path.exists(src):
        print(f"RETARGET FAIL missing {src}")
        sys.exit(1)
    forward = a.forward or move.get("polish", {}).get("forward") or f"strike:{move['strike_bone']}"
    out = a.out_dir or os.path.join(R.ROOT, "generated", "work", a.move)
    os.makedirs(out, exist_ok=True)
    sk = R.hero_skeleton()
    t = R.source_targets(R.load_motion(src), sk, forward=forward)
    G, P = R.retarget(t, sk)
    L = R.local_rotations(G, sk)
    fps = t["_meta"]["fps"]
    meta = {"move": a.move, "take": take, "src": os.path.relpath(src, R.ROOT), "forward": forward,
            "scale": float(t["_meta"]["scale"]), "yaw_deg": t["_meta"]["yaw_deg"], "stage": "retarget"}
    R.save_motion(os.path.join(out, "retarget.npz"), L, P[:, 0], P[:, 1], fps, sk, **meta)
    bad = R.limit_violations(R.joint_angles(P, sk, R.tails_of(G, P, sk)), sk)
    if IN_BLENDER:
        import bpy
        import bl_rig
        bpy.ops.wm.read_factory_settings(use_empty=True)
        arm = bl_rig.build_armature(sk)
        sc = bpy.context.scene
        sc.render.fps = max(1, round(fps))
        sc.frame_start, sc.frame_end = 1, len(G)
        for f in range(len(G)):
            bl_rig.apply_pose(arm, sk, G[f], P[f], frame=f + 1)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "retarget.blend"))
    print(f"RETARGET OK frames={len(G)} fps={fps:g} rig={'fitted' if sk.fitted else 'skeleton'} "
          f"joint_violations={len(bad)} src={meta['src']}")


if __name__ == "__main__":
    main()
