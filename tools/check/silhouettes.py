#!/usr/bin/env python3
"""Silhouette overlap of the moves at impact (CLAUDE.md criterion: pairs overlap at most 1/3).

silhouettes.py <move>=<png>[,<png>...] ... [--max 0.333] [--sheet out.png] [--px 256]
  png: (suffix @flip = figure faces left, mirror it) key pose photo (plain background) or render_silhouette.py output (black on white). The figure is the largest
  component that differs from the border colour. Several candidates per move: the combination with the lowest worst
  pair is chosen (and printed).
Normalisation (works for photos with unknown framing): facing right (@flip, or --auto-flip guesses from the far extent),
scaled to a fixed sqrt(area), anchored at the head/torso column (x centroid of the top 40 % of the figure) and the ground
(lowest pixel). As in IMPLEMENTATION M3: the core common to all silhouettes is subtracted, IoU of the residues per pair.
Prints the matrix, the raw IoU of the worst pair, then: SILHOUETTES OK|FAIL worst=<a>/<b> 0.xx raw=0.xx picks=...
"""
import argparse
import itertools
import os
from collections import deque

import numpy as np
from PIL import Image

WORK = 160  # px, longest side for segmentation


def segment(path, thr=48):
    im = Image.open(path).convert("RGB")
    im.thumbnail((WORK, WORK))
    a = np.asarray(im).astype(np.int16)
    border = np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]])
    bg = np.median(border, axis=0)
    m = np.abs(a - bg).max(-1) > thr
    # largest 4-connected component
    lab = np.zeros(m.shape, np.int32)
    best, best_n, cur = 0, 0, 0
    H, W = m.shape
    for y, x in zip(*np.nonzero(m)):
        if lab[y, x]:
            continue
        cur += 1
        lab[y, x] = cur
        q, n = deque([(y, x)]), 0
        while q:
            cy, cx = q.popleft()
            n += 1
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not lab[ny, nx]:
                    lab[ny, nx] = cur
                    q.append((ny, nx))
        if n > best_n:
            best, best_n = cur, n
    fig = lab == best
    # fill holes: background reachable from the border stays background
    out = np.zeros_like(fig)
    q = deque([(y, x) for y in range(H) for x in (0, W - 1)] + [(y, x) for x in range(W) for y in (0, H - 1)])
    for y, x in q:
        out[y, x] = not fig[y, x]
    q = deque((y, x) for y, x in q if out[y, x])
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
            if 0 <= ny < H and 0 <= nx < W and not out[ny, nx] and not fig[ny, nx]:
                out[ny, nx] = True
                q.append((ny, nx))
    return ~out


def normalise(mask, px, flip=None):
    ys, xs = np.nonzero(mask)
    top, bot = ys.min(), ys.max()
    head = ys < top + 0.4 * (bot - top + 1)
    ax = xs[head].mean()
    if flip is None:  # guess: far extent = strike side (wrong when the rear arm reaches back)
        flip = (ax - xs.min()) > (xs.max() - ax)
    if flip:
        xs = 2 * ax - xs
    s = (0.42 * px) / np.sqrt(len(xs))  # standing figure ~0.8 px tall
    X = np.round((xs - ax) * s + px / 2).astype(int)
    Y = np.round((ys - bot) * s + px - 2).astype(int)
    out = np.zeros((px, px), bool)
    ok = (X >= 0) & (X < px) & (Y >= 0) & (Y < px)
    # splat with the scale so upscaled masks stay solid
    r = max(int(np.ceil(s / 2)), 0)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            xx, yy = np.clip(X[ok] + dx, 0, px - 1), np.clip(Y[ok] + dy, 0, px - 1)
            out[yy, xx] = True
    return out, bool(flip)


def iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 0.0


def evaluate(masks):
    core = np.logical_and.reduce(masks)
    res = [m & ~core for m in masks]
    n = len(masks)
    M = np.zeros((n, n))
    for i, j in itertools.combinations(range(n), 2):
        M[i, j] = M[j, i] = iou(res[i], res[j])
    return M


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items", nargs="+")
    ap.add_argument("--max", type=float, default=1 / 3)
    ap.add_argument("--px", type=int, default=256)
    ap.add_argument("--sheet")
    ap.add_argument("--auto-flip", action="store_true", help="guess the facing instead of <png>@flip")
    a = ap.parse_args()
    names, cands = [], []
    for it in a.items:
        name, _, paths = it.partition("=")
        if not paths:
            paths, name = name, os.path.splitext(os.path.basename(name))[0]
        names.append(name)
        c = []
        for p in paths.split(","):
            f = p.endswith("@flip")
            p = p.removesuffix("@flip")
            c.append((p,) + normalise(segment(p), a.px, None if a.auto_flip else f))
        cands.append(c)
    best = None
    for combo in itertools.product(*[range(len(c)) for c in cands]):
        M = evaluate([cands[k][i][1] for k, i in enumerate(combo)])
        w = M.max()
        if best is None or w < best[0]:
            best = (w, combo, M)
    w, combo, M = best
    masks = [cands[k][i][1] for k, i in enumerate(combo)]
    i, j = np.unravel_index(np.argmax(M), M.shape)
    w_ = max(len(n) for n in names)
    print(" " * w_ + " " + " ".join(f"{n[:6]:>6}" for n in names))
    for k, n in enumerate(names):
        print(f"{n:>{w_}} " + " ".join("     -" if k == l else f"{M[k, l]:6.2f}" for l in range(len(names))))
    raw = iou(masks[i], masks[j])
    picks = ",".join(f"{n}:{cands[k][combo[k]][0]}{'(flip)' if cands[k][combo[k]][2] else ''}"
                     for k, n in enumerate(names))
    if a.sheet:
        cell = a.px
        sheet = Image.new("L", (cell * min(len(masks), 4), cell * ((len(masks) + 3) // 4)), 255)
        for k, m in enumerate(masks):
            sheet.paste(Image.fromarray(np.where(m, 0, 255).astype(np.uint8)), ((k % 4) * cell, (k // 4) * cell))
        sheet.save(a.sheet)
    status = "OK" if w <= a.max else "FAIL"
    print(f"SILHOUETTES {status} worst={names[i]}/{names[j]} {w:.2f} raw={raw:.2f} picks={picks}")
    raise SystemExit(0 if status == "OK" else 1)


if __name__ == "__main__":
    main()
