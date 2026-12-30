#!/usr/bin/env python3
"""Does strike_bone lie inside the move's hitbox in every active frame?

reach.py --move front_kick [--src <final.npz>] [--margin 0]
Positions are relative to the root in fighter coordinates (x forward, z up, mm), matching Data/moves hitbox and the
in-game FIGHTER_REACH log (same bone head, no margin; the game logs hand_r for punches, foot_r for kicks).
Line: REACH OK|BAD <move> frames=<a..b> x=<min..max> z=<min..max> hitbox=<x0..x1,z0..z1>; exit 1 if BAD.
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import rig_lib as R  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--src")
    ap.add_argument("--margin", type=float, default=0)
    a = ap.parse_args()
    mv = json.load(open(os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")))
    src = a.src or os.path.join(R.ROOT, "generated", "work", a.move, "final.npz")
    if not os.path.exists(src):
        print(f"REACH BAD {a.move} missing {os.path.relpath(src, R.ROOT)}")
        sys.exit(1)
    m, sk = R.load_hero_motion(src)
    G, P = R.fk(m["L"], m["root"], m["pelvis"], sk)
    su, ac = mv["startup"], mv["active"]
    fr = np.arange(su, min(su + ac, len(P)))
    rel = (P[fr, sk.idx[mv["strike_bone"]]] - P[fr, 0]) * 10.0  # cm -> mm, relative to root
    x, z = rel[:, 0], rel[:, 2]
    hb, g = mv["hitbox"], a.margin
    ok = bool(len(fr)) and (x >= hb["x0"] - g).all() and (x <= hb["x1"] + g).all() \
        and (z >= hb["z0"] - g).all() and (z <= hb["z1"] + g).all()
    print(f"REACH {'OK' if ok else 'BAD'} {a.move} frames={fr[0] if len(fr) else '-'}..{fr[-1] if len(fr) else '-'} "
          f"x={x.min():.0f}..{x.max():.0f} z={z.min():.0f}..{z.max():.0f} "
          f"hitbox={hb['x0']}..{hb['x1']},{hb['z0']}..{hb['z1']} margin={g:g}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
