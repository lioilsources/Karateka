"""Polish a retargeted move (numpy; runs under Blender or plain python).

blender -b -P tools/blender/polish.py -- --move front_kick      (or: python3 tools/blender/polish.py --move front_kick)

Reads generated/work/<move>/retarget.npz and Data/moves/<move>.json ("polish" and "source" blocks), writes polish.npz:
  1. lateral: remove sideways drift of the body (camera-depth noise of video->skeleton; the fight is 2D)
  2. root: "fixed" keeps root at the origin (moves without step), "pelvis" follows the pelvis on the ground
  3. smooth: gaussian (sigma = polish.smooth source frames) on rotations and pelvis, faded out around impact
  4. extend: at impact pull strike_bone to the hitbox centre with a straight limb (>= polish.min_extension_deg,
     default 170), blended over +-4 frames; with polish.fit_hitbox the target moves to the nearest point the
     limb reaches at that extension that lies inside the hitbox shrunk by polish.fit_pad_mm (default 50), the
     strike point drawn towards the body midline and the joint bent down to polish.fit_min_extension_deg if needed;
     polish.aim_deg instead points the straight limb at a fixed elevation (deg, negative = down); polish.aim_lead
     source frames before impact (and polish.aim_tail after the hold, default aim_lead) the limb moves along that
     line with the source extension
  5. ground: stance foot anchored (lowest stance-foot joint at its rest height while planted)
  6. clamp hinge joints (knees, elbows) into the limits of Data/rig/skeleton.json
Impact frame: source.impact if set (> 0), else the frame of greatest limb extension in front of the pelvis.
Last line: POLISH OK frames=F impact=I reach_cm=x,z joint_violations=N
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_lib as R  # noqa: E402

LIMBS = {"foot_r": ("thigh_r", "calf_r", "foot_r"), "foot_l": ("thigh_l", "calf_l", "foot_l"),
         "hand_r": ("upperarm_r", "lowerarm_r", "hand_r"), "hand_l": ("upperarm_l", "lowerarm_l", "hand_l"),
         "fingers_r": ("upperarm_r", "lowerarm_r", "hand_r"), "fingers_l": ("upperarm_l", "lowerarm_l", "hand_l"),
         "ball_r": ("thigh_r", "calf_r", "foot_r"), "ball_l": ("thigh_l", "calf_l", "foot_l")}


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--src", help="default generated/work/<move>/retarget.npz")
    ap.add_argument("--out", help="default generated/work/<move>/polish.npz")
    return ap.parse_args(argv)


def gauss(x, sigma, axis=0):
    if sigma <= 0:
        return x
    r = int(3 * sigma + 0.5)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    xp = np.concatenate([np.repeat(x[:1], r, axis), x, np.repeat(x[-1:], r, axis)], axis)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode="valid"), axis, xp)


def find_impact(P, sk, bone):
    return R.extension_frame(P, sk, bone)


def window(F, impact, hold, ramp):
    """1 on [impact, impact+hold), cosine ramps of `ramp` frames on both sides."""
    w = np.zeros(F)
    for f in range(F):
        if impact <= f < impact + hold:
            w[f] = 1
        elif impact - ramp <= f < impact:
            w[f] = 0.5 - 0.5 * np.cos(np.pi * (f - impact + ramp) / ramp)
        elif impact + hold <= f < impact + hold + ramp:
            w[f] = 0.5 + 0.5 * np.cos(np.pi * (f - impact - hold + 1) / ramp)
    return w


def two_bone(G, P, T, sk, chain, target, min_ext):
    """Global rotations of the chain's upper and lower bone so the lower bone's tail (strike point = head of the
    3rd bone) heads to target with the joint opened to at least min_ext degrees (bend kept in the current plane)."""
    a, b, c = (sk.idx[n] for n in chain)
    hip, knee, ank = P[a], P[b], P[c]
    l1, l2 = np.linalg.norm(knee - hip), np.linalg.norm(ank - knee)
    d = target - hip
    dist = np.linalg.norm(d)
    max_bend = 180 - min_ext
    # interior angle needed to reach dist, but never more bent than max_bend
    cos_k = np.clip((l1 ** 2 + l2 ** 2 - dist ** 2) / (2 * l1 * l2), -1, 1)
    bend = min(180 - np.degrees(np.arccos(cos_k)), max_bend)
    reach = np.sqrt(l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * np.cos(np.radians(bend)))
    plane = np.cross(knee - hip, ank - knee)
    if np.linalg.norm(plane) < 1e-6:
        plane = np.cross(d, [0, 0, 1.0])
    n = R.norm(plane)
    u = R.norm(d)
    # angle at hip between hip->target and hip->knee
    cos_h = np.clip((l1 ** 2 + reach ** 2 - l2 ** 2) / (2 * l1 * reach), -1, 1)
    h = np.arccos(cos_h)
    # rotate u around n by -h (knee bends on the side given by the current plane)
    k_dir = u * np.cos(h) + np.cross(n, u) * np.sin(-h) + n * np.dot(n, u) * (1 - np.cos(h))
    new_knee = hip + k_dir * l1
    new_ank = hip + u * reach
    G = G.copy()
    delta = R.rot_between(R.norm(knee - hip), k_dir)
    G[a] = delta @ G[a]
    carried = delta @ R.norm(ank - knee)
    G[b] = R.rot_between(carried, R.norm(new_ank - new_knee)) @ delta @ G[b]
    return G


def fit_target(P, sk, chain, tgt, hb, min_ext, pad, floor_ext, mid_y):
    """If the hitbox centre is closer than the limb reaches at min_ext, return (point, ext): a point on the reach
    circle inside the hitbox shrunk by pad, nearest the centre. Tries the lateral offset from the strike point's
    towards the body midline (mid_y), then less extension down to floor_ext; else (tgt, min_ext)."""
    a, b, c = (sk.idx[n] for n in chain)
    l1, l2 = np.linalg.norm(P[b] - P[a]), np.linalg.norm(P[c] - P[b])
    s = P[a]
    x0, x1, z0, z1 = (hb["x0"] + pad) / 10.0, (hb["x1"] - pad) / 10.0, (hb["z0"] + pad) / 10.0, (hb["z1"] - pad) / 10.0
    t = np.radians(np.arange(-90, 90.5, 0.5))
    for ext in np.arange(min_ext, floor_ext - 0.01, -2.5):
        reach = np.sqrt(l1 ** 2 + l2 ** 2 + 2 * l1 * l2 * np.cos(np.radians(180 - ext)))
        if np.linalg.norm(tgt - s) >= reach:
            return tgt, min_ext
        for y in np.linspace(tgt[1], mid_y, 5):
            r = np.sqrt(max(reach ** 2 - (y - s[1]) ** 2, 0.0))
            x, z = s[0] + r * np.cos(t), s[2] + r * np.sin(t)
            rx = x - P[0, 0]
            ok = (rx >= x0) & (rx <= x1) & (z >= z0) & (z <= z1)
            if ok.any():
                d = np.where(ok, (x - tgt[0]) ** 2 + (z - tgt[2]) ** 2, np.inf)
                k = int(np.argmin(d))
                return np.array([x[k], y, z[k]]), float(ext)
    return tgt, min_ext


def main():
    a = parse()
    mv_path = os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")
    mv = json.load(open(mv_path))
    pol = mv.get("polish", {})
    work = os.path.join(R.ROOT, "generated", "work", a.move)
    m, sk = R.load_hero_motion(a.src or os.path.join(work, "retarget.npz"))
    L, root, pelvis, fps = m["L"], m["root"].copy(), m["pelvis"].copy(), m["fps"]
    F = len(L)
    bone = mv["strike_bone"]

    # 1. lateral drift
    if pol.get("lateral", "lock") == "lock":
        pelvis[:, 1] -= pelvis[:, 1] - pelvis[0, 1]
    # 2. root
    if pol.get("root", "fixed") == "fixed":
        root[:] = 0
    else:
        root = pelvis * [1, 1, 0]
    G, P = R.fk(L, root, pelvis, sk)
    impact = mv["source"].get("impact") or find_impact(P, sk, bone)
    hold = max(1, int(round(mv["active"] * fps / 60.0)))

    # 3. smoothing away from impact
    sigma = float(pol.get("smooth", 1.5))
    q = R.continuous(R.mat_to_quat(L))
    keep = window(F, impact, hold, 4)[:, None, None]
    qs = R.norm(gauss(q, sigma))
    q = R.norm(q * keep + qs * (1 - keep))
    pelvis = pelvis * keep[:, :, 0] + gauss(pelvis, sigma) * (1 - keep[:, :, 0])
    L = R.quat_to_mat(q)

    # 4. extend strike limb to the hitbox centre
    reach = (0.0, 0.0)
    if pol.get("extend", True) and bone in LIMBS:
        hb = mv["hitbox"]
        min_ext = float(pol.get("min_extension_deg", 170))
        aim = "aim_deg" in pol
        lead = int(pol.get("aim_lead", 0)) if aim else 0  # source frames before impact already on the aim line
        tail = int(pol.get("aim_tail", lead)) if aim else 0  # and after the hold, on the way back
        w = window(F, impact - lead, hold + lead + tail, 4)
        G, P = R.fk(L, root, pelvis, sk)
        T = R.tails_of(G, P, sk)
        chain = LIMBS[bone]
        fit = []
        for f in np.nonzero(w > 0)[0]:
            tgt = np.array([root[f, 0] + (hb["x0"] + hb["x1"]) / 20.0, P[f, sk.idx[bone], 1], (hb["z0"] + hb["z1"]) / 20.0])
            ext = min_ext
            if aim:  # fixed elevation of the limb (deg, negative = down), not the hitbox centre
                el = np.radians(float(pol["aim_deg"]))
                u = np.array([np.cos(el), 0.0, np.sin(el)])
                sh = P[f, sk.idx[chain[0]]]
                tgt = sh + u * 10.0
                if f < impact or f >= impact + hold:  # wind-up / return: source extension, along the final line
                    tgt = sh + u * np.linalg.norm(P[f, sk.idx[bone]] - sh)
                    ext = 0.0
            elif pol.get("fit_hitbox"):
                tgt, ext = fit_target(P[f], sk, chain, tgt, hb, min_ext, float(pol.get("fit_pad_mm", 50)),
                                      float(pol.get("fit_min_extension_deg", min_ext)), P[f, sk.idx["pelvis"], 1])
                fit.append(ext)
            Gn = two_bone(G[f], P[f], T[f], sk, chain, tgt, ext)
            Lf = R.local_rotations(Gn[None], sk)[0]
            for n in chain[:2]:  # only the two chain bones change locally; the rest follows
                j = sk.idx[n]
                L[f, j] = R.quat_to_mat(R.slerp(R.mat_to_quat(L[f, j]), R.mat_to_quat(Lf[j]), w[f]))
        G, P = R.fk(L, root, pelvis, sk)
        rel = P[impact, sk.idx[bone]] - root[impact]
        reach = (round(float(rel[0]), 1), round(float(rel[2]), 1))
        if fit:
            print(f"FIT ext_deg={min(fit):g}..{max(fit):g}")

    # 5. stance foot on the ground
    G, P = R.fk(L, root, pelvis, sk)
    stance = "l" if bone.endswith("_r") else "r"
    sj = [sk.idx[f"foot_{stance}"], sk.idx[f"ball_{stance}"]]
    rest_low = min(sk.heads[j, 2] for j in sj)
    low = P[:, sj, 2].min(1)
    pelvis[:, 2] -= gauss(low - rest_low, 1.0)

    # 6. clamp knees / elbows
    G, P = R.fk(L, root, pelvis, sk)
    ang = R.joint_angles(P, sk, R.tails_of(G, P, sk))
    for n, lim in sk.limits.items():
        if lim["measure"] not in ("knee", "hinge"):
            continue
        b, p = sk.idx[n], sk.parents[sk.idx[n]]
        lo, hi = lim.get("min", 0), lim["max"]
        for f in np.nonzero((ang[n] < lo) | (ang[n] > hi))[0]:
            want = np.clip(ang[n][f], lo, hi)
            axis = R.norm(np.cross(G[f, p][:, 1], G[f, b][:, 1]))
            if np.linalg.norm(axis) < 0.5:
                continue
            th = np.radians(want - ang[n][f]) * (1 if lim["measure"] == "hinge" else np.sign(ang[n][f] or 1))
            K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
            Rm = np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K
            Gf = G[f].copy()
            Gf[b] = Rm @ Gf[b]
            L[f, b] = R.local_rotations(Gf[None], sk)[0, b]
    G, P = R.fk(L, root, pelvis, sk)
    bad = R.limit_violations(R.joint_angles(P, sk, R.tails_of(G, P, sk)), sk)
    meta = dict(m["meta"], stage="polish", impact=int(impact), hold_src_frames=hold)
    R.save_motion(a.out or os.path.join(work, "polish.npz"), L, root, pelvis, fps, sk, **meta)
    print(f"POLISH OK frames={F} impact={impact} reach_cm={reach[0]},{reach[1]} joint_violations={len(bad)}")


if __name__ == "__main__":
    main()
