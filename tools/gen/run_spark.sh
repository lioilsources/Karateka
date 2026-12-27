#!/usr/bin/env bash
# Run ComfyUI jobs on Spark. Must run inside the Spark queue, e.g.:
#   sparkctl exec karateka comfyui 30 "karateka g0 keypose" --dir "$PWD" -- tools/gen/run_spark.sh g0_stance g0_keypose
# Outputs go to generated/<group>/ (group from the job file). Ends with one summary line.
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f tools/local.conf ] && . tools/local.conf
SPARK_SSH=${SPARK_SSH:-spark}
if [ -z "${SPARK_COMFY_URL:-}" ]; then
  host=$(ssh -G "$SPARK_SSH" | awk '/^hostname /{print $2}')
  SPARK_COMFY_URL="http://$host:8188"
fi
PY=run/venv/bin/python; [ -x "$PY" ] || PY=python3
[ $# -ge 1 ] || { echo "usage: run_spark.sh <job> [job...]"; exit 2; }

# wait until ComfyUI answers (the queue may still be bringing the service up)
for _ in $(seq 60); do curl -sf -m5 "$SPARK_COMFY_URL/system_stats" >/dev/null && break; sleep 5; done
curl -sf -m5 "$SPARK_COMFY_URL/system_stats" >/dev/null || { echo "FAIL comfyui not reachable"; exit 1; }

ok=0; fail=0
for job in "$@"; do
  f=tools/gen/jobs/$job.json
  group=$($PY -c 'import json,sys;print(json.load(open(sys.argv[1])).get("group","misc"))' "$f")
  if $PY tools/gen/comfy_job.py "$f" --url "$SPARK_COMFY_URL" --out "generated/$group" --input-dir .; then
    ok=$((ok+1))
    # files ComfyUI does not report in history (e.g. Trellis2ExportMesh GLB): "fetch_glob" relative to output/,
    # newest match copied over ssh from $SPARK_COMFY_OUT
    glob=$($PY -c 'import json,sys;j=json.load(open(sys.argv[1]));print(j.get("fetch_glob","").replace("{name}",j["name"]))' "$f")
    if [ -n "$glob" ]; then
      if [ -z "${SPARK_COMFY_OUT:-}" ]; then echo "WARN fetch_glob needs SPARK_COMFY_OUT in tools/local.conf"
      else
        src=$(ssh "$SPARK_SSH" "ls -t $SPARK_COMFY_OUT/$glob 2>/dev/null | head -1" 2>/dev/null)
        name=$($PY -c 'import json,sys;print(json.load(open(sys.argv[1]))["name"])' "$f")
        if [ -n "$src" ]; then scp -q "$SPARK_SSH:$src" "generated/$group/${name}_00.${src##*.}" && echo "fetched ${name}_00.${src##*.}"
        else echo "WARN no file for $glob"; fi
      fi
    fi
  else fail=$((fail+1)); fi
done
echo "run_spark done ok=$ok failed=$fail"
[ "$fail" -eq 0 ]
