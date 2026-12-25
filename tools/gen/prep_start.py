#!/usr/bin/env python3
"""Letterbox an image onto a plain background of the video size (default 832x480), so i2v sees the whole body.
Usage: prep_start.py <in.png> <out.png> [--size 832x480] [--bg 200]"""
import argparse
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("src"); ap.add_argument("dst")
ap.add_argument("--size", default="832x480"); ap.add_argument("--bg", type=int, default=None)
a = ap.parse_args()
w, h = map(int, a.size.split("x"))
im = Image.open(a.src).convert("RGB")
bg = a.bg if a.bg is not None else im.getpixel((2, 2))  # sample the generated background
bg = (bg, bg, bg) if isinstance(bg, int) else bg
s = min(w / im.width, h / im.height)
im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
out = Image.new("RGB", (w, h), bg)
out.paste(im, ((w - im.width) // 2, (h - im.height) // 2))
out.save(a.dst)
print(f"OK {a.dst} {w}x{h}")
