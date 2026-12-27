#!/usr/bin/env python3
"""Runs on the L40S (CPU only) inside the karateka GEM-X venv, from the GEM-X repo root.
Converts a GEM-X `gem-infer motion-video --task body` result (*.pt, format gem_body_video_predictions_v1)
to the neutral intermediate format read by tools/blender/import_motion.py.

.pt keys used (verified on G0, GEM-X with SOMA 0.3.3, 77 joints, 30 fps):
  pred_soma_params_global.{body_pose (1,F,228), global_orient (1,F,3), transl (1,F,3),
                           identity_coeffs (1,F,128), scale_params (1,F,57)}  world, Y up, metres, after contact IK
  sampling_fps (float)
Joint positions come from the SOMA body model (FK on CPU), hierarchy from its public77 rig.

npz: positions float32 (F,J,3) world joint positions (Z up, metres; converted from Y up),
     rotations float32 (F,J,3) local axis-angle (joint 0 = global_orient, rest = body_pose),
     transl float32 (F,3), parents int32 (J,), offsets float32 (J,3) rest offset to parent (Z up),
     names (J,), fps float
Usage: CUDA_VISIBLE_DEVICES= python gem_to_npz.py <in.pt> <out.npz> [--soma-assets assets/soma]"""
import argparse

import numpy as np
import torch
from gem.common.soma import SomaFixedGs1BodyAdapter, SomaRuntimeConfig

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst"); ap.add_argument("--soma-assets", default="assets/soma")
a = ap.parse_args()

data = torch.load(a.src, map_location="cpu", weights_only=False)
p = {k: v.float() for k, v in data["pred_soma_params_global"].items()}
fps = float(data.get("sampling_fps", 30.0))
body = SomaFixedGs1BodyAdapter(SomaRuntimeConfig(
    data_root=a.soma_assets, device="cpu", lod="xlo", mode="warp", apply_correctives=False,
    enable_procedural_transforms=True, procedural_reference="runtime"))
rt = body.runtime
parents = np.array([int(x) - 1 for x in rt.output_joint_parent_ids.cpu().tolist()][1:], np.int32)  # drop virtual Root
names = np.array([str(n) for n in rt.public_joint_names])
if len(names) == len(parents) + 1:
    names = names[1:]  # virtual Root listed first
with torch.no_grad():
    joints = body(**p, return_joints_only=True)["joints"][0].numpy()  # (F,J,3) Y up
    rest = {**p, "body_pose": torch.zeros_like(p["body_pose"]), "global_orient": torch.zeros_like(p["global_orient"]),
            "transl": torch.zeros_like(p["transl"])}
    rest_j = body(**rest, return_joints_only=True)["joints"][0, 0].numpy()
y2z = lambda x: np.stack([x[..., 0], -x[..., 2], x[..., 1]], -1)  # Y-up -> Z-up (Blender)
pos, rest_j = y2z(joints), y2z(rest_j)
J = pos.shape[1]
assert len(parents) == J == len(names), (len(parents), J, len(names))
offsets = np.where(parents[:, None] >= 0, rest_j - rest_j[np.maximum(parents, 0)], rest_j)
rot = torch.cat([p["global_orient"][0, :, None], p["body_pose"][0].reshape(pos.shape[0], -1, 3)], 1).numpy()
np.savez(a.dst, positions=pos.astype(np.float32), rotations=rot.astype(np.float32),
         transl=y2z(p["transl"][0].numpy()).astype(np.float32), parents=parents, offsets=offsets.astype(np.float32),
         names=names, fps=fps)
print(f"OK {a.dst} frames={pos.shape[0]} joints={J} fps={fps} rot={rot.shape}")
