#!/usr/bin/env python3
"""Review sheet of animations: one row per clip, side silhouettes (capsules) at evenly spaced frames.

anim_sheet.py --moves front_kick jab ... [--clips label=<npz> ...] [--frames 8] [--px 112] --out generated/review/m3/animations.png
  moves: generated/work/<move>/final.npz (60 fps); the first active frame (startup) is always one of the frames and is drawn red;
         the mesh silhouette generated/review/<move>/silhouette.png (render_silhouette.py) is the first cell when present.
  clips: any hero motion or source take npz (e.g. retargeted reactions generated/work/<name>/t<N>/retarget.npz).
Last line: ANIM_SHEET OK png=<path> rows=N
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender"))
import rig_lib as R  # noqa: E402
from render_silhouette import capsules  # noqa: E402

LABEL_W = 150


def frames_of(n, k, must=None):
    f = sorted(set(np.linspace(0, n - 1, k).round().astype(int).tolist()))
    if must is not None and must not in f:
        f[int(np.argmin([abs(x - must) for x in f]))] = must
    return sorted(set(f))


def cell(P, T, sk, f, px, red=False):
    img = capsules(P[f], T[f], sk, float(P[f, 0, 0]), 256)
    rgb = np.stack([img] * 3, -1)
    if red:
        rgb[img == 0] = (200, 30, 30)
    return Image.fromarray(rgb).resize((px, px), Image.LANCZOS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", nargs="*", default=[])
    ap.add_argument("--clips", nargs="*", default=[])
    ap.add_argument("--frames", type=int, default=8)
    ap.add_argument("--px", type=int, default=112)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for m in a.moves:
        mv = __import__("json").load(open(os.path.join(R.ROOT, "Data", "moves", f"{m}.json")))
        P, T, sk, _ = R.motion_positions(os.path.join(R.ROOT, "generated", "work", m, "final.npz"))
        imp = min(mv["startup"], len(P) - 1)
        cells = []
        sil = os.path.join(R.ROOT, "generated", "review", m, "silhouette.png")
        if os.path.exists(sil):
            cells.append(Image.open(sil).convert("RGB").resize((a.px, a.px), Image.LANCZOS))
        cells += [cell(P, T, sk, f, a.px, f == imp) for f in frames_of(len(P), a.frames, imp)]
        s = mv["source"]
        rows.append((f"{m}\nt{s['take']} {s['start']}/{s['impact']}/{s['end']}\n{len(P)} fr @60", cells))
    for c in a.clips:
        label, path = c.split("=", 1)
        P, T, sk, fps = R.motion_positions(path)
        rows.append((f"{label}\n{len(P)} fr @{fps:g}", [cell(P, T, sk, f, a.px) for f in frames_of(len(P), a.frames)]))
    width = LABEL_W + a.px * max(len(c) for _, c in rows)
    sheet = Image.new("RGB", (width, a.px * len(rows)), "white")
    d = ImageDraw.Draw(sheet)
    for i, (label, cells) in enumerate(rows):
        y = i * a.px
        d.multiline_text((4, y + 8), label, fill="black")
        for k, im in enumerate(cells):
            sheet.paste(im, (LABEL_W + k * a.px, y))
        d.line([(0, y), (width, y)], fill=(180, 180, 180))
    out = a.out if os.path.isabs(a.out) else os.path.join(R.ROOT, a.out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out)
    print(f"ANIM_SHEET OK png={os.path.relpath(out, R.ROOT)} rows={len(rows)}")


if __name__ == "__main__":
    main()
