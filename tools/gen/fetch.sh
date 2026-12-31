#!/usr/bin/env bash
# Pull results of an L40S job group into generated/<group>/ (incl. timing.json if present).
#   tools/gen/fetch.sh g0
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f tools/local.conf ] && . tools/local.conf
L40S_SSH=${L40S_SSH:-tcloud}; L40S_OUT=${L40S_OUT:-/cold/karateka}
group=${1:?usage: fetch.sh <group>}
mkdir -p "generated/$group"
rsync -a --stats "$L40S_SSH:$L40S_OUT/$group/" "generated/$group/" | grep -E 'Number of regular files transferred|Total transferred file size' || echo "no $L40S_OUT/$group (skipped)"
# GEM-X skeleton results (gem_to_npz.py output + gem-render videos) live in $L40S_GEMX_DIR
L40S_GEMX_DIR=${L40S_GEMX_DIR:-$L40S_OUT/gemx}
if ssh "$L40S_SSH" "ls $L40S_GEMX_DIR/${group}_*.npz" >/dev/null 2>&1; then
  rsync -a "$L40S_SSH:$L40S_GEMX_DIR/${group}_*.npz" "generated/$group/"
  for r in $(ssh "$L40S_SSH" "cd $L40S_GEMX_DIR && ls -d ${group}_*_render 2>/dev/null"); do  # gem-render is optional
    for v in overlay world; do rsync -a "$L40S_SSH:$L40S_GEMX_DIR/$r/$v.mp4" "generated/$group/${r}_$v.mp4"; done
    rsync -a "$L40S_SSH:$L40S_GEMX_DIR/$r/render.json" "generated/$group/${r}.render.json"
  done
fi
