#!/usr/bin/env python3
"""One review sheet of the picked key poses + their normalised silhouettes.
keypose_sheet.py <silhouettes.py last line file> <silhouettes.png> <out.png> [name=png ...]  (extra cells, e.g. blocks)"""
import re
import sys

from PIL import Image, ImageDraw

line = open(sys.argv[1]).read().strip()
picks = [(p.split(":", 1)[0], p.split(":", 1)[1].replace("(flip)", "")) for p in re.search(r"picks=(\S+)", line).group(1).split(",")]
picks += [tuple(a.split("=", 1)) for a in sys.argv[4:]]
c, lab, cols = 180, 16, 5
rows = (len(picks) + cols - 1) // cols
sil = Image.open(sys.argv[2]).convert("RGB")
sil = sil.resize((c * cols, int(sil.height * c * cols / sil.width)))
S = Image.new("RGB", (c * cols, rows * (c + lab) + sil.height + lab), "white")
d = ImageDraw.Draw(S)
for i, (n, p) in enumerate(picks):
    im = Image.open(p).convert("RGB")
    im.thumbnail((c, c))
    x, y = (i % cols) * c, (i // cols) * (c + lab)
    S.paste(im, (x + (c - im.width) // 2, y + lab))
    d.text((x + 4, y + 2), n, fill="black")
y = rows * (c + lab)
d.text((4, y + 2), line.split(" picks")[0], fill="black")
S.paste(sil, (0, y + lab))
S.save(sys.argv[3])
print(f"OK {sys.argv[3]} {len(picks)} poses")
