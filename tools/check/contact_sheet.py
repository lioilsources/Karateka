#!/usr/bin/env python3
"""Compose images into one small labelled contact sheet.
Usage: contact_sheet.py <out.png> <img> [img...] [--cell 320] [--cols 4]"""
import argparse
import os

from PIL import Image, ImageDraw

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("images", nargs="+")
ap.add_argument("--cell", type=int, default=320)
ap.add_argument("--cols", type=int, default=4)
a = ap.parse_args()

n = len(a.images)
cols = min(a.cols, n)
rows = (n + cols - 1) // cols
lab = 18
sheet = Image.new("RGB", (cols * a.cell, rows * (a.cell + lab)), "white")
draw = ImageDraw.Draw(sheet)
for i, p in enumerate(a.images):
    im = Image.open(p).convert("RGB")
    im.thumbnail((a.cell, a.cell))
    x, y = (i % cols) * a.cell, (i // cols) * (a.cell + lab)
    sheet.paste(im, (x + (a.cell - im.width) // 2, y + lab))
    draw.text((x + 4, y + 3), os.path.basename(p), fill="black")
sheet.save(a.out)
print(f"OK {a.out} {n} images")
