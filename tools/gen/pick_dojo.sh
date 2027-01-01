#!/usr/bin/env bash
# Chosen variants of the m4_* pictures and meshes -> generated/work/dojo (input of tools/ue/make_arena.py).
#   tools/gen/pick_dojo.sh images   textures and the pick_*.png inputs of the m4_mesh_* jobs
#   tools/gen/pick_dojo.sh meshes   m4_mesh_*_00.glb -> SM_*.fbx (Blender)
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f tools/local.conf ] && . tools/local.conf
BLENDER=${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}
G=generated/m4_dojo; W=generated/work/dojo; mkdir -p "$W"
case "${1:-}" in
  images)
    # variant per picture; floor: planks turned along the fight line, colour toned down so the fighters stand out
    BACKDROP=03 FLOOR=01 python3 - "$G" "$W" <<'PY'
import os, sys
from PIL import Image, ImageEnhance
g, w = sys.argv[1:]
Image.open(f"{g}/m4_backdrop_{os.environ['BACKDROP']}.png").convert("RGB").save(f"{w}/T_DojoBackdrop.png")
f = Image.open(f"{g}/m4_floor_{os.environ['FLOOR']}.png").convert("RGB").rotate(90, expand=True).resize((1024, 1024))
f = ImageEnhance.Brightness(ImageEnhance.Color(f).enhance(0.45)).enhance(0.8)
f.save(f"{w}/T_DojoFloor.png")
PY
    for p in drum:00 lantern:00 rack:00 bonsai:00; do cp "$G/m4_prop_${p%:*}_${p#*:}.png" "$G/pick_${p%:*}.png"; done
    echo "PICK OK images" ;;
  meshes)
    for n in drum lantern rack bonsai; do
      # a mesh the job runner did not copy (SPARK_COMFY_OUT unset at that time)
      if [ ! -f "$G/m4_mesh_${n}_00.glb" ] && [ -n "${SPARK_COMFY_OUT:-}" ]; then
        src=$(ssh "${SPARK_SSH:-spark}" "ls -t $SPARK_COMFY_OUT/karateka/m4_mesh_${n}_*.glb 2>/dev/null | head -1" </dev/null 2>/dev/null) || true
        [ -n "$src" ] && scp -q "${SPARK_SSH:-spark}:$src" "$G/m4_mesh_${n}_00.glb" || true
      fi
      [ -f "$G/m4_mesh_${n}_00.glb" ] || { echo "skip $n (no mesh)"; continue; }
      "$BLENDER" -b -P tools/blender/convert_prop.py -- "$G/m4_mesh_${n}_00.glb" "$W" "$n" 2>&1 | grep -E "PROP |Error"
    done ;;
  *) sed -n '2,5p' "$0"; exit 2 ;;
esac
