#!/usr/bin/env bash
# M3 batch on the L40S (only inside an open qctl window): all videos first (Wan stays loaded), then GEM-X skeletons
# (moves before reactions, so a short window still yields the strikes), then fetch + rank_takes for the strikes.
#   nohup tools/gen/run_m3_l40s.sh [all|moves] > run/m3_l40s.log 2>&1 & disown
# Estimate (M2 timing): videos 63 takes x ~43 s = 45 min, skeletons 42 x ~4 min = 2.8 h (moves) + 21 x ~4 min = 1.4 h.
set -uo pipefail
cd "$(dirname "$0")/../.."
MOVES="jab lunge_punch knife_hand crouch_punch side_kick roundhouse_kick low_sweep"
REACT="block_high block_low hit_high hit_mid hit_low knockdown ko"
[ "${1:-all}" = moves ] && REACT=""
v=(); s=()
for m in $MOVES $REACT; do v+=("m3_${m}_video"); done
for m in $MOVES $REACT; do s+=("m3_${m}_skeleton"); done
tools/gen/run_l40s.sh "${v[@]}"; rc=$?
[ "$rc" -eq 3 ] && { echo "M3 FAIL no qctl window"; exit 3; }  # other failures: skeletons use whatever takes exist
tools/gen/run_l40s.sh "${s[@]}"; rc=$?
PY=run/venv/bin/python; [ -x "$PY" ] || PY=python3
for m in $MOVES $REACT; do tools/gen/fetch.sh "m3_$m" >/dev/null 2>&1 || echo "WARN fetch m3_$m"; done
for m in $MOVES; do $PY tools/check/rank_takes.py "m3_$m" --move "$m" | tail -1; done
echo "M3 L40S done skeleton_rc=$rc"
