#!/usr/bin/env bash
# One-line check of a finished move: joints, reach, boundary and the in-game contact sheet.
#   tools/check/move_check.sh front_kick
# -> front_kick OK joints=0 reach=ok boundary=ok sheet=generated/review/front_kick/sheet.png
# The sheet is composed from Saved/Shots/<move>_*.png (8 in-game frames, taken on the UE host by the M2 step 4
# demo script); without them the line says sheet=pending and the result is PARTIAL (exit 2).
set -uo pipefail
cd "$(dirname "$0")/../.."
move=${1:?usage: move_check.sh <move>}
PY=run/venv/bin/python; [ -x "$PY" ] || PY=python3
j=$($PY tools/check/joints.py --move "$move"); jr=$?
n=$(sed -n 's/.*violations=\([0-9]*\).*/\1/p' <<<"$j"); n=${n:-?}
$PY tools/check/reach.py --move "$move" >"run/move_check_reach.txt"; rr=$?
$PY tools/check/boundary.py --move "$move" >"run/move_check_boundary.txt"; br=$?
reach=$([ $rr -eq 0 ] && echo ok || echo bad); boundary=$([ $br -eq 0 ] && echo ok || echo bad)
shots=$(ls Saved/Shots/"$move"_*.png 2>/dev/null | head -8)
sheet=pending
if [ -n "$shots" ]; then
  out=generated/review/$move/sheet.png; mkdir -p "$(dirname "$out")"
  # shellcheck disable=SC2086
  $PY tools/check/contact_sheet.py "$out" $shots --cell 240 --cols 4 >/dev/null && sheet=$out
fi
status=OK; rc=0
if [ $jr -ne 0 ] || [ $rr -ne 0 ] || [ $br -ne 0 ]; then status=BAD; rc=1
elif [ "$sheet" = pending ]; then status=PARTIAL; rc=2; fi
echo "$move $status joints=$n reach=$reach boundary=$boundary sheet=$sheet"
[ $rc -ne 0 ] && [ $rr -ne 0 ] && cat run/move_check_reach.txt
exit $rc
