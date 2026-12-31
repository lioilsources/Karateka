"""Retime a polished move to game frames (60 fps): start..impact -> startup frames, impact held for `active` frames,
impact..end -> recovery frames; first and last frame are the guard pose.

blender -b -P tools/blender/retime.py -- --move front_kick   (or plain python3)

Reads generated/work/<move>/polish.npz (impact in its meta) and Data/moves/<move>.json. start/end: source.start/end if > 0,
else start = last calm frame of the strike bone before impact, but at most `--max-speedup` x the game duration of startup
before impact (path B videos move slowly; M2 auto start 18 vs. real chamber ~55), end = frame after impact closest to the start
pose, at most `--max-speedup` x the recovery duration after impact; both at least `--min-speedup` (default 1x, no slow motion).
Guard pose: generated/work/hero/guard.npz (created from this move's start frame if missing, `--set-guard` overwrites).
polish.active_sweep (optional, source frames): the active frames keep moving from impact to impact+sweep (a cut).
polish.anchor (optional, a foot bone): that foot keeps its x up to the first active frame, the root travels (lunge).
polish.chamber (optional): wind-up to the hip and straight shot into the first active frame, see chamber().
Writes generated/work/<move>/final.npz and stores start/impact/end in the move json "source".
Last line: RETIME OK frames=N start=S impact=I end=E guard=<path>
"""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_lib as R  # noqa: E402

GUARD = os.path.join(R.ROOT, "generated", "work", "hero", "guard.npz")


def parse():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--move", required=True)
    ap.add_argument("--set-guard", action="store_true")
    ap.add_argument("--blend", type=int, default=6, help="game frames at each end blended into the guard pose")
    ap.add_argument("--max-speedup", type=float, default=4.0,
                    help="auto range: source span start..impact (impact..end) at most this x the game startup (recovery) time")
    ap.add_argument("--min-speedup", type=float, default=1.0,
                    help="auto range: start..impact (impact..end) spans at least this x the game startup (recovery) time")
    return ap.parse_args(argv)


def pose_dist(P, a, b):
    return np.linalg.norm((P[a] - P[a, 1]) - (P[b] - P[b, 1]), axis=-1).mean()


def auto_range(P, sk, bone, impact, fps=30.0, startup=0, recovery=0, max_speedup=4.0, hold=6, min_speedup=1.0):
    """Source start/end around impact. Speeds within `hold` frames of impact are ignored (polish IK/hold spikes).
    start/end keep at least `min_speedup` x the game time from impact (no slow motion; M3 jab picked end = impact + 1)."""
    v = np.linalg.norm(np.diff(P[:, sk.idx[bone]], axis=0), axis=1)
    pre = v[:max(impact - hold, 1)]
    calm = np.median(v) * 0.5 + 1e-3
    start = 0
    for f in range(min(impact - 1, len(pre)), 0, -1):
        if v[f - 1] < max(calm, 0.25 * pre.max()) and v[f - 1] < 1.0:
            start = f
            break
    if startup and max_speedup > 0:
        start = max(start, impact - int(round(max_speedup * startup / 60.0 * fps)))
    last = len(P) - 1
    if recovery and max_speedup > 0:
        last = min(last, impact + int(round(max_speedup * recovery / 60.0 * fps)))
    if startup and min_speedup > 0:
        start = max(0, min(start, impact - int(round(min_speedup * startup / 60.0 * fps))))
    first = impact + 1
    if recovery and min_speedup > 0:
        first = min(last, impact + int(round(min_speedup * recovery / 60.0 * fps)))
    after = range(first, last + 1)
    end = min(after, key=lambda f: pose_dist(P, f, start) + 0.002 * (f - impact)) if len(after) else last
    return start, end


def sample(L, root, pelvis, x):
    """Interpolate motion at fractional source frames x."""
    i0 = np.clip(np.floor(x).astype(int), 0, len(L) - 1)
    i1 = np.clip(i0 + 1, 0, len(L) - 1)
    t = (x - i0)
    q = R.continuous(R.mat_to_quat(L))
    qo = R.slerp(q[i0], q[i1], np.broadcast_to(t[:, None], q[i0].shape[:-1]))
    lerp = lambda a: a[i0] * (1 - t[:, None]) + a[i1] * t[:, None]
    return R.quat_to_mat(qo), lerp(root), lerp(pelvis)


def ik_pole(G, P, sk, chain, target, pole):
    """Global rotations of a two-bone chain so its end reaches target (clamped to the chain length), the middle joint
    bending towards the pole direction."""
    a, b, c = (sk.idx[n] for n in chain)
    S, E, H = P[a], P[b], P[c]
    l1, l2 = np.linalg.norm(E - S), np.linalg.norm(H - E)
    d = target - S
    dist = np.clip(np.linalg.norm(d), abs(l1 - l2) + 1e-3, l1 + l2 - 1e-3)
    u = R.norm(d)
    v = R.norm(pole - u * np.dot(pole, u))
    h = np.arccos(np.clip((l1 ** 2 + dist ** 2 - l2 ** 2) / (2 * l1 * dist), -1, 1))
    elbow = S + l1 * (np.cos(h) * u + np.sin(h) * v)
    hand = S + u * dist
    G = G.copy()
    delta = R.rot_between(R.norm(E - S), R.norm(elbow - S))
    G[a] = delta @ G[a]
    carried = delta @ R.norm(H - E)
    G[b] = R.rot_between(carried, R.norm(hand - elbow)) @ delta @ G[b]
    return G


def ease(t):
    return t * t * (3 - 2 * t)


def chamber(L, root, pelvis, sk, mv, ch, guard_L):
    """polish.chamber (game frames): pull the striking hand back to the hip, shoot it along a straight line to the
    pose of the first active frame, pull it back after the active frames, then release to the clip.
    frames = [in0, in1, shoot0, active0, back0, back1, rel0, rel1]: weight 0->1 over in0..in1, chamber pose up to shoot0,
    straight line to the active pose at active0 (frames active0 .. back0-1 untouched), back to the chamber over
    back0..back1, held to rel0, weight 1->0 over rel0..rel1. Chamber: hand at elbow_deg (interior angle) from the
    shoulder towards the hip point hip_cm = [forward, outward, up] from the pelvis; the elbow bends towards pole.
    Shot and pull-back interpolate distance and direction about the shoulder (the elbow opens steadily); the release
    blends into the guard pose."""
    bone = mv["strike_bone"]
    chain = {"hand_r": ("upperarm_r", "lowerarm_r", "hand_r"), "hand_l": ("upperarm_l", "lowerarm_l", "hand_l")}[bone]
    side = -1.0 if bone.endswith("_r") else 1.0
    in0, in1, sh0, ac0, bk0, bk1, rl0, rl1 = ch["frames"]
    hx, hy, hz = ch.get("hip_cm", [0, 12, 10])
    pole = np.array(ch.get("pole", [-1.0, 0.0, -0.3]), float)
    F = len(L)
    G, P = R.fk(L, root, pelvis, sk)
    sa, sb, sc = (sk.idx[n] for n in chain)
    l1 = np.linalg.norm(P[0, sb] - P[0, sa])
    l2 = np.linalg.norm(P[0, sc] - P[0, sb])
    r90 = np.sqrt(l1 ** 2 + l2 ** 2 - 2 * l1 * l2 * np.cos(np.radians(ch.get("elbow_deg", 90))))

    def cham(f):
        hip = pelvis[f] + np.array([hx, side * hy, hz])
        return P[f, sa] + R.norm(hip - P[f, sa]) * r90

    def interior(r):
        return np.degrees(np.arccos(np.clip((l1 ** 2 + l2 ** 2 - r ** 2) / (2 * l1 * l2), -1, 1)))

    def polar(S, d0, d1, t):  # elbow angle and direction interpolated linearly
        e = interior(np.linalg.norm(d0)) + (interior(np.linalg.norm(d1)) - interior(np.linalg.norm(d0))) * t
        r = np.sqrt(l1 ** 2 + l2 ** 2 - 2 * l1 * l2 * np.cos(np.radians(e)))
        u = R.norm(d0 * (1 - t) + d1 * t) if np.dot(R.norm(d0), R.norm(d1)) > -0.9 else R.norm(d1)
        return S + u * r

    E = P[ac0, sc].copy()
    Lo = L.copy()
    angles = []
    for f in range(F):
        if ac0 <= f < bk0:
            continue
        if f < in0 or f >= rl1:
            continue
        w = ease((f - in0) / max(in1 - in0, 1)) if f < in1 else (1 - ease((f - rl0) / max(rl1 - rl0, 1)) if f >= rl0 else 1.0)
        if f <= sh0:
            tgt = cham(f)
        elif f < ac0:  # elbow opens steadily: distance and angle about the shoulder, not a straight line
            tgt = polar(P[f, sa], cham(sh0) - P[sh0, sa], E - P[ac0, sa], (f - sh0) / (ac0 - sh0))
        elif f < bk1:
            tgt = polar(P[f, sa], E - P[ac0, sa], cham(f) - P[f, sa], (f - bk0 + 1) / (bk1 - bk0 + 1))
        else:
            tgt = cham(f)
        Gn = ik_pole(G[f], P[f], sk, chain, tgt, pole)
        Lf = R.local_rotations(Gn[None], sk)[0]
        for n in chain[:2]:
            j = sk.idx[n]
            base = guard_L[j] if f >= rl0 else L[f, j]  # release into the guard, not back into the clip
            Lo[f, j] = R.quat_to_mat(R.slerp(R.mat_to_quat(base), R.mat_to_quat(Lf[j]), w))
    return Lo


def main():
    a = parse()
    mv_path = os.path.join(R.ROOT, "Data", "moves", f"{a.move}.json")
    mv = json.load(open(mv_path))
    work = os.path.join(R.ROOT, "generated", "work", a.move)
    m, sk = R.load_hero_motion(os.path.join(work, "polish.npz"))
    L, root, pelvis, fps = m["L"], m["root"], m["pelvis"], m["fps"]
    G, P = R.fk(L, root, pelvis, sk)
    impact = int(m["meta"].get("impact") or mv["source"].get("impact"))
    start, end = mv["source"].get("start") or 0, mv["source"].get("end") or 0
    if not start or not end or not (start < impact < end):
        start, end = auto_range(P, sk, mv["strike_bone"], impact, fps, mv["startup"], mv["recovery"], a.max_speedup,
                                min_speedup=a.min_speedup)
    su, ac, rc = mv["startup"], mv["active"], mv["recovery"]
    sweep = float(mv.get("polish", {}).get("active_sweep", 0))  # source frames the active frames move on (no hold)
    x = np.concatenate([np.linspace(start, impact, su, endpoint=False),
                        np.linspace(impact, impact + sweep, ac) if sweep else np.full(ac, float(impact)),
                        np.linspace(impact + sweep, end, rc + 1)[1:]])
    Lo, ro, po = sample(L, root, pelvis, x)
    # guard pose
    if a.set_guard or not os.path.exists(GUARD):
        os.makedirs(os.path.dirname(GUARD), exist_ok=True)
        R.save_motion(GUARD, Lo[:1], ro[:1], po[:1], 60.0, sk, stage="guard", move=a.move, src_frame=int(start))
    g, _ = R.load_hero_motion(GUARD)
    qg = R.mat_to_quat(g["L"][0])
    q = R.continuous(R.mat_to_quat(Lo))
    n = len(x)
    for f in range(n):
        k = min(f, n - 1 - f)
        if k < a.blend:
            w = 0.5 + 0.5 * np.cos(np.pi * k / a.blend)  # 1 at the ends
            q[f] = R.slerp(q[f], np.broadcast_to(qg, q[f].shape), w)
            po[f] = po[f] * (1 - w) + g["pelvis"][0] * w
    Lo = R.quat_to_mat(q)
    anc = mv.get("polish", {}).get("anchor")
    if anc:  # the rear foot stays planted during startup: the body travels instead (videos keep the fighter centred)
        _, Pa = R.fk(Lo, ro, po, sk)
        j = sk.idx[anc]
        shift = np.zeros(n)
        for f in range(1, min(su + 1, n)):
            shift[f] = shift[f - 1] - (Pa[f, j, 0] - Pa[f - 1, j, 0])
        shift[su + 1:] = shift[min(su, n - 1)]
        ro = ro.copy(); po = po.copy()
        ro[:, 0] += shift
        po[:, 0] += shift
    if mv.get("polish", {}).get("chamber"):
        Lo = chamber(Lo, ro, po, sk, mv, mv["polish"]["chamber"], g["L"][0])
    meta = dict(m["meta"], stage="final", start=int(start), impact=int(impact), end=int(end), fps_src=fps,
                startup=su, active=ac, recovery=rc)
    R.save_motion(os.path.join(work, "final.npz"), Lo, ro, po, 60.0, sk, **meta)
    mv["source"].update({"start": int(start), "impact": int(impact), "end": int(end)})
    if m["meta"].get("take") is not None:
        mv["source"]["take"] = int(m["meta"]["take"])
    open(mv_path, "w").write(json.dumps(mv, indent=2) + "\n")
    print(f"RETIME OK frames={n} start={start} impact={impact} end={end} guard={os.path.relpath(GUARD, R.ROOT)}")


if __name__ == "__main__":
    main()
