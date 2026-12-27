#!/usr/bin/env python3
"""Rank the takes of one move (path B): drop takes without skeleton or with joints out of limits, find the impact
frame in each, score the rest and draw one contact sheet for the visual pick.

rank_takes.py <group> --move front_kick [--takes 6] [--keypose <npz>] [--tol 0]
  takes: generated/<group>/<group>_video_t<N>.npz (N = 0..takes-1; missing file = "no skeleton")
  impact: frame nearest to the key pose skeleton if --keypose is given, else the frame of greatest limb extension
          with strike_bone in front of the pelvis (rig_lib.extension_frame). Score (lower = better): bent strike limb at impact, strike height outside the hitbox
          band, jitter (mean joint acceleration).
Writes generated/review/<move>/takes.png (6 side-view frames around impact per kept take) and takes.json.
Line: RANK OK <move> takes=T kept=K rejected=<t:reason,...> best=t<N> sheet=<png>   (RANK NONE if nothing kept, exit 1)
"""
import argparse
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import rig_lib as R  # noqa: E402

LIMB = {"foot": ("thigh", "calf"), "ball": ("thigh", "calf"), "hand": ("upperarm", "lowerarm"), "fingers": ("upperarm", "lowerarm")}


def take_data(path, bone):
    sk = R.Skeleton()
    t = R.source_targets(R.load_motion(path), sk, forward=f"strike:{bone}")
    P = R.targets_to_positions(t, sk)
    return P, sk, t["_meta"]["fps"]


def impact_of(P, sk, bone, key=None):
    if key is not None:
        rel = P - P[:, 1:2]
        return int(np.argmin(np.linalg.norm(rel - key[None], axis=-1).mean(1)))
    return R.extension_frame(P, sk, bone)


def score(P, sk, mv, f):
    bone = mv["strike_bone"]
    side = bone[-1]
    up, lo = LIMB[bone.rsplit("_", 1)[0]]
    a, b, c = sk.idx[f"{up}_{side}"], sk.idx[f"{lo}_{side}"], sk.idx[bone]
    v1, v2 = P[f, b] - P[f, a], P[f, c] - P[f, b]
    bend = np.degrees(np.arccos(np.clip(np.dot(v1, v2) / np.linalg.norm(v1) / np.linalg.norm(v2), -1, 1)))
    z = P[f, c, 2] * 10
    hb = mv["hitbox"]
    off = max(hb["z0"] - z, z - hb["z1"], 0) / 10.0
    jitter = float(np.linalg.norm(np.diff(P, 2, axis=0), axis=-1).mean())
    return {"bend_deg": round(float(bend), 1), "height_off_cm": round(float(off), 1), "jitter": round(jitter, 3),
            "score": round(float(bend + 2 * off + 20 * jitter), 2)}


def draw(P, sk, frames, cell=150):
    lo = P[frames][..., [0, 2]].reshape(-1, 2).min(0)
    hi = P[frames][..., [0, 2]].reshape(-1, 2).max(0)
    s = (cell - 16) / max(hi - lo)
    im = Image.new("RGB", (cell * len(frames), cell), "white")
    d = ImageDraw.Draw(im)
    for k, f in enumerate(frames):
        xy = lambda p: (k * cell + 8 + (p[0] - lo[0]) * s, cell - 8 - (p[2] - lo[1]) * s)
        for j, p in enumerate(sk.parents):
            if p > 0:  # skip root
                col = (200, 30, 30) if sk.names[j].endswith("_r") else (30, 30, 30)
                d.line([xy(P[f, p]), xy(P[f, j])], fill=col, width=2)
        d.line([(k * cell, 0), (k * cell, cell)], fill=(210, 210, 210))
        d.text((k * cell + 3, 2), str(f), fill="black")
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("group")
    ap.add_argument("--move", required=True)
    ap.add_argument("--takes", type=int, default=6)
    ap.add_argument("--keypose")
    ap.add_argument("--tol", type=float, default=0.0)
    a = ap.parse_args()
    mv = json.load(open(os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")))
    bone = mv["strike_bone"]
    gdir = os.path.join(R.ROOT, "generated", a.group)
    key = None
    if a.keypose:
        Pk, _, _ = take_data(a.keypose, bone)
        key = (Pk - Pk[:, 1:2])[0]
    rows, res, rejected = [], [], []
    for n in range(a.takes):
        path = os.path.join(gdir, f"{a.group}_video_t{n}.npz")
        if a.group == "g0":
            path = os.path.join(gdir, f"g0_video_t{n}.npz")
        if not os.path.exists(path):
            rejected.append(f"t{n}:no_skeleton")
            continue
        P, sk, fps = take_data(path, bone)
        bad = R.limit_violations(R.joint_angles(P, sk), sk, tol=a.tol)
        if bad:
            rejected.append(f"t{n}:joints={len(bad)}")
            continue
        f = impact_of(P, sk, bone, key)
        sc = dict(take=n, impact=f, frames=len(P), fps=fps, **score(P, sk, mv, f))
        res.append(sc)
        step = max(1, int(round(fps / 6)))
        frames = [int(np.clip(f + k * step, 0, len(P) - 1)) for k in (-4, -2, -1, 0, 1, 3)]
        rows.append((n, draw(P, sk, frames)))
    res.sort(key=lambda r: r["score"])
    out_dir = os.path.join(R.ROOT, "generated", "review", a.move)
    os.makedirs(out_dir, exist_ok=True)
    json.dump({"move": a.move, "group": a.group, "ranked": res, "rejected": rejected},
              open(os.path.join(out_dir, "takes.json"), "w"), indent=1)
    if not res:
        print(f"RANK NONE {a.move} takes={a.takes} rejected={','.join(rejected)}")
        sys.exit(1)
    order = {r["take"]: i for i, r in enumerate(res)}
    rows.sort(key=lambda r: order[r[0]])
    lab = 22
    W = max(im.width for _, im in rows)
    sheet = Image.new("RGB", (W, sum(im.height + lab for _, im in rows)), "white")
    d = ImageDraw.Draw(sheet)
    y = 0
    for n, im in rows:
        r = res[order[n]]
        d.text((4, y + 5), f"t{n}  impact={r['impact']}  bend={r['bend_deg']}  z_off={r['height_off_cm']}cm  "
                           f"jitter={r['jitter']}  score={r['score']}", fill="black")
        sheet.paste(im, (0, y + lab))
        y += im.height + lab
    png = os.path.join(out_dir, "takes.png")
    sheet.save(png)
    print(f"RANK OK {a.move} takes={a.takes} kept={len(res)} rejected={','.join(rejected) or '-'} "
          f"best=t{res[0]['take']} sheet={os.path.relpath(png, R.ROOT)}")


if __name__ == "__main__":
    main()
