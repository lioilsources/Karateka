#!/usr/bin/env python3
"""Checks M0 screenshots: size and one blue and one red box.

Usage: shot_stats.py <png>... ; prints SHOT OK <w>x<h> blue=<n> red=<n> per file, exit 1 if any fails.
"""
import sys

import numpy as np
from PIL import Image

MIN_AREA = 0.002  # blob share of the (downscaled) image


def blobs(mask: np.ndarray) -> int:
    """Counts 4-connected blobs larger than MIN_AREA of the image."""
    h, w = mask.shape
    seen = np.zeros_like(mask, dtype=bool)
    count = 0
    for y, x in zip(*np.nonzero(mask)):
        if seen[y, x]:
            continue
        stack, area = [(y, x)], 0
        seen[y, x] = True
        while stack:
            cy, cx = stack.pop()
            area += 1
            for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    stack.append((ny, nx))
        if area >= MIN_AREA * h * w:
            count += 1
    return count


def check(path: str) -> bool:
    img = Image.open(path).convert("RGB")
    w, h = img.size
    a = np.asarray(img.resize((w // 4, h // 4)), dtype=np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    blue = blobs((b > r + 40) & (b > g + 30))
    red = blobs((r > g + 40) & (r > b + 40))
    ok = (w, h) == (1280, 720) and blue == 1 and red == 1
    print(f"SHOT {'OK' if ok else 'FAIL'} {w}x{h} blue={blue} red={red} {path if not ok else ''}".rstrip())
    return ok


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: shot_stats.py <png>...")
    results = [check(p) for p in sys.argv[1:]]
    sys.exit(0 if all(results) else 1)
