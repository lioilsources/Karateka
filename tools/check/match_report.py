#!/usr/bin/env python3
"""Check one whole match shot by `ue.sh run --bots a,b --shots auto` (M4).

Reads Saved/report.json and Saved/Shots/match_<moment>.png, writes generated/review/m4/match.png (8 pictures).
Last line: MATCH OK shots=8 occluded_frames=0, or MATCH FAIL <reasons>, exit 1.
"""
import json
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MOMENTS = ["title", "round", "hit", "block", "knockdown", "ko", "winner", "result"]

bad = []
try:
    rep = json.load(open(os.path.join(ROOT, "Saved", "report.json")))
except OSError:
    sys.exit("MATCH FAIL no Saved/report.json")
if not rep["match_end"]:
    bad.append("no match end")
if rep["violations"]:
    bad.append(f"violations={rep['violations']}")
if not rep["view_trace"]:
    bad.append("view trace never hit the backdrop, occlusion unknown")
if rep["occluded_frames"]:
    bad.append(f"occluded_frames={rep['occluded_frames']}")

w, h = 640, 360
sheet = Image.new("RGB", (w * 2, h * 4))
draw = ImageDraw.Draw(sheet)
found = 0
for i, m in enumerate(MOMENTS):
    p = os.path.join(ROOT, "Saved", "Shots", f"match_{m}.png")
    at = (i % 2 * w, i // 2 * h)
    if os.path.isfile(p):
        sheet.paste(Image.open(p).convert("RGB").resize((w, h)), at)
        found += 1
    else:
        bad.append(f"no shot {m}")
    draw.text((at[0] + 6, at[1] + h - 16), m, fill="yellow")
out = os.path.join(ROOT, "generated", "review", "m4")
os.makedirs(out, exist_ok=True)
sheet.save(os.path.join(out, "match.png"))
print("sheet generated/review/m4/match.png")
print(f"MATCH FAIL {'; '.join(bad)}" if bad else f"MATCH OK shots={found} occluded_frames=0")
sys.exit(1 if bad else 0)
