#!/usr/bin/env python3
"""First and last frame of a move must be the guard pose (hard cuts between clips).

boundary.py --move front_kick [--tol-cm 2.0]
Compares joint positions relative to the pelvis with generated/work/hero/guard.npz.
Line: BOUNDARY OK|BAD <move> first=<cm> last=<cm> tol=<cm>; exit 1 if BAD.
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import rig_lib as R  # noqa: E402


def rel(path):
    m, sk = R.load_hero_motion(path)
    G, P = R.fk(m["L"], m["root"], m["pelvis"], sk)
    return P - P[:, 1:2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--src")
    ap.add_argument("--guard", default=os.path.join(R.ROOT, "generated", "work", "hero", "guard.npz"))
    ap.add_argument("--tol-cm", type=float, default=2.0)
    a = ap.parse_args()
    src = a.src or os.path.join(R.ROOT, "generated", "work", a.move, "final.npz")
    for p in (src, a.guard):
        if not os.path.exists(p):
            print(f"BOUNDARY BAD {a.move} missing {os.path.relpath(p, R.ROOT)}")
            sys.exit(1)
    P, g = rel(src), rel(a.guard)[0]
    d0 = np.linalg.norm(P[0] - g, axis=1).max()
    d1 = np.linalg.norm(P[-1] - g, axis=1).max()
    ok = d0 <= a.tol_cm and d1 <= a.tol_cm
    print(f"BOUNDARY {'OK' if ok else 'BAD'} {a.move} first={d0:.2f} last={d1:.2f} tol={a.tol_cm:g}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
