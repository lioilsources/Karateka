#!/usr/bin/env bash
# Pull results of an L40S job group into generated/<group>/ (incl. timing.json if present).
#   tools/gen/fetch.sh g0
set -euo pipefail
cd "$(dirname "$0")/../.."
[ -f tools/local.conf ] && . tools/local.conf
L40S_SSH=${L40S_SSH:-tcloud}; L40S_OUT=${L40S_OUT:-/cold/karateka}
group=${1:?usage: fetch.sh <group>}
mkdir -p "generated/$group"
rsync -a --stats "$L40S_SSH:$L40S_OUT/$group/" "generated/$group/" | grep -E 'Number of regular files transferred|Total transferred file size'
