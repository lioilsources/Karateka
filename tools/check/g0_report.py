#!/usr/bin/env python3
"""Summarise G0 results in one line.
Usage: g0_report.py generated/g0
Expects: g0_keypose_*.png (Spark), g0_video_t*.mp4 (L40S), *.json from import_motion.py (joints/frames),
timing.json (comfy_job) and optional skeleton_timing.json {"<take>": seconds} written by hand/run_l40s.
Prints: G0 OK keypose=K videos=V joints=N frames=F attempt_s=T   (or G0 PARTIAL ... missing=...)"""
import glob
import json
import os
import sys

d = sys.argv[1] if len(sys.argv) > 1 else "generated/g0"
keypose = len(glob.glob(os.path.join(d, "g0_keypose_*.png")))
videos = sorted(v for v in glob.glob(os.path.join(d, "g0_video_t*.mp4")) if "_render" not in v)
timing = json.load(open(os.path.join(d, "timing.json"))) if os.path.exists(os.path.join(d, "timing.json")) else {}
skel_t_path = os.path.join(d, "skeleton_timing.json")
skel_t = json.load(open(skel_t_path)) if os.path.exists(skel_t_path) else {}
motions = []
for p in glob.glob(os.path.join(d, "*.json")):
    if os.path.basename(p) in ("timing.json", "skeleton_timing.json"):
        continue
    try:
        m = json.load(open(p))
    except ValueError:
        continue
    if "joints" in m and "frames" in m:
        motions.append(m)
video_s = [v.get("exec_s") or v["wall_s"] for k, v in timing.items() if k.startswith("g0_video")]
skel_s = list(skel_t.values())
attempt = None
if video_s:
    attempt = round(sum(video_s) / len(video_s) + (sum(skel_s) / len(skel_s) if skel_s else 0))
joints = max((m["joints"] for m in motions), default=0)
frames = max((m["frames"] for m in motions), default=0)
missing = [n for n, ok in (("keypose", keypose), ("videos", len(videos) >= 2), ("skeleton", motions),
                           ("skeleton_timing", skel_s)) if not ok]
status = "OK" if not missing else "PARTIAL"
line = f"G0 {status} keypose={keypose} videos={len(videos)} joints={joints} frames={frames} attempt_s={attempt}"
spark = {k: v.get("exec_s") or v["wall_s"] for k, v in timing.items() if k in ("g0_stance", "g0_keypose")}
if spark:
    line += " spark_s=" + ",".join(f"{k}:{v}" for k, v in spark.items())
if missing:
    line += " missing=" + ",".join(missing)
print(line)
sys.exit(0 if status == "OK" else 1)
