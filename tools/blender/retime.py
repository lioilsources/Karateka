"""Retime a polished move to game frames (60 fps): start..impact -> startup frames, impact held for `active` frames,
impact..end -> recovery frames; first and last frame are the guard pose.

blender -b -P tools/blender/retime.py -- --move front_kick   (or plain python3)

Reads generated/work/<move>/polish.npz (impact in its meta) and Data/moves/<move>.json. start/end: source.start/end if > 0,
else start = last calm frame of the strike bone before impact, but at most `--max-speedup` x the game duration of startup
before impact (path B videos move slowly; M2 auto start 18 vs. real chamber ~55), end = frame after impact closest to the start
pose, at most `--max-speedup` x the recovery duration after impact; both at least `--min-speedup` (default 1x, no slow motion).
Guard pose: generated/work/hero/guard.npz (created from this move's start frame if missing, `--set-guard` overwrites).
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
    x = np.concatenate([np.linspace(start, impact, su, endpoint=False), np.full(ac, float(impact)),
                        np.linspace(impact, end, rc + 1)[1:]])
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
