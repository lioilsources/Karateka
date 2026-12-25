#!/usr/bin/env python3
"""Runs on the L40S inside the karateka GEM-X venv. Converts a GEM-X output dir (*.pt) to the neutral
intermediate format read by tools/blender/import_motion.py:
  npz: positions float32 (F, J, 3) world joint positions in metres, parents int32 (J,), names (J,), fps float
The exact keys inside GEM-X .pt files are "k ověření" on the first run; this script searches for the first
(F, J, 3) tensor whose key mentions joints/kp3d and prints the keys it saw.
Usage: gem_to_npz.py <gem_out_dir> <out.npz> [--fps 16]"""
import argparse, glob, os
import numpy as np
import torch

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--fps", type=float, default=16.0)
a = ap.parse_args()

def walk(obj, prefix=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{prefix}{k}.")
    elif torch.is_tensor(obj):
        yield prefix[:-1], obj

found, seen, parents, fps = None, [], None, a.fps
for pt in sorted(glob.glob(os.path.join(a.src, "**", "*.pt"), recursive=True)):
    data = torch.load(pt, map_location="cpu", weights_only=False)
    for key, t in walk(data):
        seen.append(f"{os.path.basename(pt)}:{key}{tuple(t.shape)}")
        k = key.lower()
        if "parent" in k:
            parents = t.numpy().astype(np.int32).reshape(-1)
        if found is None and t.ndim >= 3 and t.shape[-1] == 3 and any(s in k for s in ("joint", "kp3d", "keypoints3d")):
            found = t.reshape(-1, t.shape[-2], 3).float().numpy()
    if isinstance(data, dict) and "fps" in data:
        fps = float(data["fps"])
if found is None:
    raise SystemExit("no (F,J,3) joint tensor; keys: " + ", ".join(seen[:40]))
J = found.shape[1]
if parents is None or len(parents) != J:
    parents = np.full(J, -1, np.int32)  # unknown hierarchy: import_motion draws joints only
np.savez(a.dst, positions=found.astype(np.float32), parents=parents, names=np.array([f"j{i}" for i in range(J)]), fps=fps)
print(f"OK {a.dst} frames={found.shape[0]} joints={J} fps={fps}")
