#!/usr/bin/env python3
"""In-game review of one move: contact sheet and loop for the user's approval (M2 step 4).

  move_review.py <move> --frames        csv of match frames to shoot (for ue.sh review)
  move_review.py <move> --log <ue log>  build generated/review/<move>/{sheet.png,loop.gif} from Saved/Shots/<move>_<frame>.png

The demo Data/scripts/<move>_demo.json presses the move for side 0 once; script frames count from the first Fight frame
(match frame kIntroFrames + 1). The game logs one SIMFRAME line per sim frame in -ShotSim mode; the sheet picks 8 frames
by the move's state_frame (first frame of each), plus the Blender silhouette at impact when present. Last line:
REVIEW OK sheet=<path> loop=<path> frames=N
"""
import argparse
import json
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
INTRO_FRAMES = 90  # Source/Karateka/Combat/Sim/Sim.h kIntroFrames
ATTACK = 3         # ksim::EState::Attack
CROP = (240, 40, 1040, 700)  # centre of the 1280x720 shot, where the fight line is

ap = argparse.ArgumentParser()
ap.add_argument("move")
ap.add_argument("--frames", action="store_true")
ap.add_argument("--log")
a = ap.parse_args()

mv = json.load(open(os.path.join(ROOT, "Data", "moves", f"{a.move}.json")))
L = mv["startup"] + mv["active"] + mv["recovery"]
demo = json.load(open(os.path.join(ROOT, "Data", "scripts", f"{a.move}_demo.json")))
press = min(e["frame"] for e in demo if e["side"] == 0 and any(c in e["in"] for c in "PK"))
start = INTRO_FRAMES + 1 + press  # match frame of state_frame 1

if a.frames:
    # one guard frame before, the clip, hitstop slack and one frame after
    print(",".join(str(f) for f in range(start - 1, start + L + 12)))
    sys.exit(0)

from PIL import Image, ImageDraw  # noqa: E402

sim = {}
for line in open(a.log, errors="replace"):
    m = re.search(r"SIMFRAME frame=(\d+) s0_state=(\d+) s0_move=(\d+) s0_sf=(\d+)", line)
    if m:
        sim[int(m[1])] = (int(m[2]), int(m[3]), int(m[4]))
shots = {}
for f in os.listdir(os.path.join(ROOT, "Saved", "Shots")):
    m = re.fullmatch(re.escape(a.move) + r"_(\d+)\.png", f)
    if m:
        shots[int(m[1])] = os.path.join(ROOT, "Saved", "Shots", f)
if not shots or not sim:
    sys.exit(f"REVIEW FAIL shots={len(shots)} simframes={len(sim)}")

frames = sorted(shots)
attack = [f for f in frames if sim.get(f, (0,))[0] == ATTACK]
first_by_sf = {}
for f in attack:
    first_by_sf.setdefault(sim[f][2], f)
su, ac = mv["startup"], mv["active"]
want = [1, su // 2, su, su + 1, su + ac, su + ac + mv["recovery"] // 3, su + ac + 2 * mv["recovery"] // 3, L]
picks = [(sf, first_by_sf[sf]) for sf in want if sf in first_by_sf]

out = os.path.join(ROOT, "generated", "review", a.move)
os.makedirs(out, exist_ok=True)
cell, lab = 300, 18
cells = [(f"sf {sf}/{L}" + (" impact" if su < sf <= su + ac else ""), Image.open(shots[f]).convert("RGB").crop(CROP))
         for sf, f in picks]
sil = os.path.join(out, "silhouette.png")
if os.path.isfile(sil):
    cells.append(("silhouette impact", Image.open(sil).convert("RGB")))
cols = 5
rows = (len(cells) + cols - 1) // cols
sheet = Image.new("RGB", (cols * cell, rows * (cell + lab)), "white")
draw = ImageDraw.Draw(sheet)
for i, (name, im) in enumerate(cells):
    im.thumbnail((cell, cell))
    x, y = (i % cols) * cell, (i // cols) * (cell + lab)
    sheet.paste(im, (x + (cell - im.width) // 2, y + lab))
    draw.text((x + 4, y + 3), name, fill="black")
sheet_path = os.path.join(out, "sheet.png")
sheet.save(sheet_path)

# Loop: guard hold, then every sim frame of the move at 50 fps (GIF delays are centiseconds), guard hold again.
last = max(attack) + 1 if attack else frames[-1]
seq = [f for f in frames if f <= last]
imgs = [Image.open(shots[f]).convert("RGB").crop(CROP).resize((400, 330)) for f in seq]
imgs = [imgs[0]] * 15 + imgs + [imgs[-1]] * 15
pal = imgs[len(imgs) // 2].quantize(colors=128)
loop_path = os.path.join(out, "loop.gif")
imgs[0].quantize(palette=pal).save(loop_path, save_all=True, loop=0, duration=20,
                                   append_images=[im.quantize(palette=pal) for im in imgs[1:]])
print(f"REVIEW OK sheet={os.path.relpath(sheet_path, ROOT)} loop={os.path.relpath(loop_path, ROOT)} "
      f"frames={len(seq)} picks={[sf for sf, _ in picks]}")
