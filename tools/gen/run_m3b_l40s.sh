#!/usr/bin/env bash
# M3b retakes on the L40S (only inside an open qctl window, never starts qctl or containers): lunge_punch with a real
# step, low_sweep low to the floor, mega_sword (replaces knife_hand). Videos first (Wan stays loaded), then GEM-X
# skeletons, then fetch + rank_takes. Exit 0 only if every move ended with at least one kept take.
#   nohup tools/gen/run_m3b_l40s.sh > run/m3b_l40s.log 2>&1 & disown
# Estimate (M3 timing): videos 18 x ~43 s = 13 min (+2 min model load), skeletons 18 x ~4 min = 72 min => ~1.5 h,
# window ~2 h with margin.
set -uo pipefail
cd "$(dirname "$0")/../.."
MOVES="${M3B_MOVES:-lunge_punch low_sweep mega_sword}"
v=(); s=()
for m in $MOVES; do v+=("m3b_${m}_video"); s+=("m3b_${m}_skeleton"); done
tools/gen/run_l40s.sh "${v[@]}"; vrc=$?
[ "$vrc" -eq 3 ] && { echo "M3B FAIL no qctl window"; exit 3; }
tools/gen/run_l40s.sh "${s[@]}"; src=$?
PY=run/venv/bin/python; [ -x "$PY" ] || PY=python3
bad=0
for m in $MOVES; do
  tools/gen/fetch.sh "m3b_$m" >/dev/null 2>&1 || { echo "FAIL fetch m3b_$m"; bad=$((bad+1)); continue; }
  n=$(ls generated/m3b_$m/m3b_${m}_video_t*.npz 2>/dev/null | wc -l | tr -d ' ')
  [ "$n" -gt 0 ] || { echo "FAIL m3b_$m no skeleton npz"; bad=$((bad+1)); continue; }
  r=$($PY tools/check/rank_takes.py "m3b_$m" --move "$m" | tail -1); echo "$r"
  grep -q "^RANK OK" <<<"$r" || bad=$((bad+1))
done
echo "M3B L40S done video_rc=$vrc skeleton_rc=$src failed_moves=$bad"
[ "$bad" -eq 0 ]
