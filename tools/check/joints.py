#!/usr/bin/env python3
"""Joint limits of Data/rig/skeleton.json over every frame of a motion.

joints.py <npz> [<npz>...] [--forward hips] [--verbose]     source takes (GEM-X/SOMA npz) or hero motions (L/root/pelvis)
joints.py --move front_kick                                   = generated/work/front_kick/final.npz
One line per file: JOINTS OK|BAD <file> frames=F violations=N [worst=<joint>@<frame>:<deg> (lo..hi)]. Exit 1 if any BAD.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import rig_lib as R  # noqa: E402


def check(path, forward="hips", verbose=False, tol=0.0):
    P, T, sk, fps = R.motion_positions(path, forward=forward)
    bad = R.limit_violations(R.joint_angles(P, sk, T), sk, tol=tol)
    line = f"frames={len(P)} violations={len(bad)}"
    if bad:
        def excess(b):
            lo, hi = b[3]
            return max(lo - b[2], b[2] - hi)
        w = max(bad, key=excess)
        line += f" worst={w[0]}@{w[1]}:{w[2]:.0f} ({w[3][0]}..{w[3][1]})"
        if verbose:
            for b in bad:
                print(f"  {b[0]} frame={b[1]} value={b[2]:.1f} allowed={b[3]}")
    return len(bad), line


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--move")
    ap.add_argument("--forward", default="hips")
    ap.add_argument("--tol", type=float, default=0.0)
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    files = list(a.files)
    if a.move:
        files.append(os.path.join(R.ROOT, "generated", "work", a.move, "final.npz"))
    if not files:
        ap.error("no input")
    rc = 0
    for f in files:
        if not os.path.exists(f):
            print(f"JOINTS BAD {f} missing")
            rc = 1
            continue
        n, line = check(f, a.forward, a.verbose, a.tol)
        print(f"JOINTS {'OK' if n == 0 else 'BAD'} {os.path.relpath(f)} {line}")
        rc |= n > 0
    sys.exit(rc)


if __name__ == "__main__":
    main()
