#!/usr/bin/env bash
# Run jobs on the L40S. Only inside an open qctl window (requested by the user via the L40S session;
# this script never calls qctl and never starts containers).
#   tools/gen/run_l40s.sh g0_video        # ComfyUI job (Wan 2.2 i2v) through the tunnel
#   tools/gen/run_l40s.sh g0_skeleton     # "kind": "ssh" job: command run on the box in $L40S_SRV
# ComfyUI outputs land in generated/<group>/ directly; ssh jobs write to $L40S_OUT/<group>/ -> tools/gen/fetch.sh.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f tools/local.conf ] && . tools/local.conf
L40S_SSH=${L40S_SSH:-tcloud}; L40S_COMFY_URL=${L40S_COMFY_URL:-http://localhost:8188}
L40S_OUT=${L40S_OUT:-/cold/karateka}; L40S_SRV=${L40S_SRV:-/srv/karateka}
PY=run/venv/bin/python; [ -x "$PY" ] || PY=python3
[ $# -ge 1 ] || { echo "usage: run_l40s.sh <job> [job...]"; exit 2; }

ok=0; fail=0
for job in "$@"; do
  f=tools/gen/jobs/$job.json
  read -r kind group < <($PY -c 'import json,sys;j=json.load(open(sys.argv[1]));print(j.get("kind","comfy"),j.get("group","misc"))' "$f")
  if [ "$kind" = comfy ]; then
    if ! curl -sf -m5 "$L40S_COMFY_URL/system_stats" >/dev/null; then
      echo "FAIL no qctl window: ComfyUI on L40S not reachable ($job)"; exit 3
    fi
    if $PY tools/gen/comfy_job.py "$f" --url "$L40S_COMFY_URL" --out "generated/$group" --input-dir .; then
      ok=$((ok+1)); else fail=$((fail+1)); fi
  else
    cmd=$($PY -c 'import json,sys;print(json.load(open(sys.argv[1]))["command"])' "$f")
    # "expect": file glob in $GEMX that the job must (re)write; zero new matches = FAIL even if the command exited 0
    expect=$($PY -c 'import json,sys;print(json.load(open(sys.argv[1])).get("expect",""))' "$f")
    gemx=${L40S_GEMX_DIR:-$L40S_OUT/gemx}
    t0=$(date +%s); rt0=$(ssh "$L40S_SSH" date +%s)
    if ssh "$L40S_SSH" "cd '$L40S_SRV' && OUT='$L40S_OUT/$group' SRV='$L40S_SRV' GEMX='$gemx' VIDEOS='${L40S_COMFY_OUT:-}' bash -lc $(printf %q "$cmd")" > "run/$job.log" 2>&1 \
      && { [ -z "$expect" ] || { n=$(ssh "$L40S_SSH" "find '$gemx' -maxdepth 1 -name '$expect' -newermt @$rt0 | wc -l") && [ "$n" -gt 0 ]; } \
           || { echo "no new $expect in $gemx" >> "run/$job.log"; false; }; }; then
      ok=$((ok+1)); echo "OK $job seconds=$(( $(date +%s) - t0 ))${expect:+ new=$n}"
    else
      fail=$((fail+1)); echo "FAIL $job seconds=$(( $(date +%s) - t0 )) log=run/$job.log: $(tail -1 "run/$job.log")"
    fi
  fi
done
echo "run_l40s done ok=$ok failed=$fail"
[ "$fail" -eq 0 ]
