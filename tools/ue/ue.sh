#!/usr/bin/env bash
# Unreal wrapper. Runs on the UE host itself (UE_HOST=local, the MacBook); paths come from tools/local.conf.
#   ue.sh build                       compile KaratekaEditor, create L_Arena if missing
#   ue.sh map                         (re)create Content/Karateka/Arenas/L_Arena.umap
#   ue.sh fx                          (re)create Content/Karateka/Effects/M_HitEffect (make_fx.py)
#   ue.sh arena                       (re)create Content/Karateka/Arenas/Dojo from generated/work/dojo (make_arena.py)
#   ue.sh shot <name> [--frame N]     run the game offscreen, save Saved/Shots/<name>_<N>.png (default N=60)
#   ue.sh run [--script f.json] [--bots a,b] [--shots f1,f2] [--sim]   run the game offscreen with test
#                                     switches (--sim: one sim frame per shot tick, exact frames;
#                                     --shots auto: whole match with title and result, then match_report.py)
#   ue.sh import [move...]            import generated/work FBX (SK_Hero, AS_Hero_*) into Content/Karateka (import_assets.py)
#   ue.sh review <move>               demo script Data/scripts/<move>_demo.json, one shot per sim frame of the move
#                                     (Saved/Shots/<move>_<frame>.png), then tools/check/move_review.py -> sheet + loop.gif
#   ue.sh botmatch [N]                N bot matches hard,hard without rendering, Saved/botmatch.json must equal karateka_sim
#   ue.sh bg <command> [args]         same command under nohup (log and PID in run/), returns at once
#   ue.sh wait <command>              wait for a bg command, print its result
# Prints only errors and the last 20 log lines. Full logs: run/ue-<command>.log.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck disable=SC1091
[[ -f "$ROOT/tools/local.conf" ]] && source "$ROOT/tools/local.conf"
: "${UE_ROOT:?set UE_ROOT in tools/local.conf}"
UE_HOST="${UE_HOST:-local}"
[[ "$UE_HOST" == local ]] || { echo "ue.sh: run this on the UE host (UE_HOST=local), not $UE_HOST" >&2; exit 2; }

PROJECT="$ROOT/Karateka.uproject"
EDITOR="$UE_ROOT/Engine/Binaries/Mac/UnrealEditor"
RUN="$ROOT/run"
mkdir -p "$RUN"
ENGINE_PATTERN="UnrealBuildTool|AutomationTool|UnrealEditor|ShaderCompileWorker"

# The engine tree is shared with other projects: one engine process at a time, never kill foreign ones.
wait_engine() {
  local said=0 rc
  while :; do
    # C locale: pgrep fails (exit 3) on a foreign process with invalid UTF-8 in its arguments. Only exit 1 means "none".
    rc=0; LC_ALL=C pgrep -f "$ENGINE_PATTERN" >/dev/null || rc=$?
    [[ $rc != 1 ]] || break
    [[ $said == 1 ]] || { echo "ue.sh: waiting for another engine process to finish"; said=1; }
    sleep 5   # short poll: other projects take the engine in longer gaps
  done
}

# run_logged <name> <cmd...>: run, keep the full log, print errors and the tail.
run_logged() {
  local name="$1"; shift
  local log="$RUN/ue-$name.log" rc=0 start=$SECONDS
  wait_engine
  "$@" >"$log" 2>&1 || rc=$?
  grep -E "(^|[^a-z])(Error|error:|Fatal)" "$log" | grep -vE "Errors?: 0|0 error|ErrorCount=0" | head -20 || true
  echo "--- tail $log"; tail -20 "$log"
  echo "ue.sh $name: exit $rc, $((SECONDS - start)) s"
  return $rc
}

make_map() {
  run_logged map "$EDITOR-Cmd" "$PROJECT" -run=pythonscript -script="$ROOT/tools/ue/make_map.py" \
    -unattended -nullrhi -nosplash -stdout -FullStdOutLogOutput || true
  # the commandlet exits 1 on unrelated engine log errors (missing fx.* cvars with plugins off): trust the marker
  grep -q "MAKE_MAP OK" "$RUN/ue-map.log" || { echo "ue.sh map: no MAKE_MAP OK" >&2; return 1; }
}

# run_game <logname> <extra switches...>: the game offscreen (-AgentMode renders without a window).
run_game() {
  local name="$1"; shift
  run_logged "$name" "$EDITOR" "$PROJECT" /Game/Karateka/Arenas/L_Arena -game -AgentMode -AgentModeTextStdOut \
    -windowed -ResX=1280 -ResY=720 -nosound -stdout -unattended -ExitTimeout=1800 -NoProgressTimeout=900 "$@"
}

make_arena() {
  run_logged arena "$EDITOR-Cmd" "$PROJECT" -run=pythonscript -script="$ROOT/tools/ue/make_arena.py" \
    -unattended -AllowCommandletRendering -nosplash -stdout -FullStdOutLogOutput || true
  grep -h "MAKE_ARENA " "$RUN/ue-arena.log" | sed 's/^.*MAKE_ARENA /MAKE_ARENA /' | sort -u
  grep -q "MAKE_ARENA OK" "$RUN/ue-arena.log" || { echo "ue.sh arena: no MAKE_ARENA OK" >&2; return 1; }
}

make_fx() {
  run_logged fx "$EDITOR-Cmd" "$PROJECT" -run=pythonscript -script="$ROOT/tools/ue/make_fx.py" \
    -unattended -AllowCommandletRendering -nosplash -stdout -FullStdOutLogOutput || true
  grep -q "MAKE_FX OK" "$RUN/ue-fx.log" || { echo "ue.sh fx: no MAKE_FX OK" >&2; return 1; }
}

cmd="${1:-}"; shift || true
case "$cmd" in
  build)
    run_logged build "$UE_ROOT/Engine/Build/BatchFiles/Mac/Build.sh" KaratekaEditor Mac Development \
      -project="$PROJECT" -UBADisableRemote
    grep -q "Result: Succeeded" "$RUN/ue-build.log" || { echo "ue.sh build: no 'Result: Succeeded'" >&2; exit 1; }
    [[ -f "$ROOT/Content/Karateka/Arenas/L_Arena.umap" ]] || make_map
    ;;
  map) make_map ;;
  fx) make_fx ;;
  arena) make_arena ;;
  import)
    export KARATEKA_IMPORT="$(IFS=,; echo "$*")"
    run_logged import "$EDITOR-Cmd" "$PROJECT" -run=pythonscript -script="$ROOT/tools/ue/import_assets.py" \
      -unattended -nullrhi -nosplash -stdout -FullStdOutLogOutput || true
    grep -h "IMPORT " "$RUN/ue-import.log" | grep -v "^LogPython: Error" | sed 's/^.*IMPORT /IMPORT /' | tail -4
    grep -q "IMPORT OK" "$RUN/ue-import.log" || { echo "ue.sh import: no IMPORT OK" >&2; exit 1; }
    ;;
  review)
    move="${1:?ue.sh review <move>}"
    # frames of the move's sim run: the demo starts the move at a fixed match frame (tools/check/move_review.py --frames)
    frames="$(python3 "$ROOT/tools/check/move_review.py" "$move" --frames)"
    rm -f "$ROOT"/Saved/Shots/"$move"_*.png
    run_game "review-$move" -Script="$ROOT/Data/scripts/${move}_demo.json" -Shot="$move" -ShotSim -ShotFrames="$frames" -RefCube
    grep -q "SHOT DONE" "$RUN/ue-review-$move.log" || { echo "ue.sh review: no SHOT DONE" >&2; exit 1; }
    # sort -u after the timestamps are cut; sed -n prints 12 lines but reads all, head would break the pipe (exit 141)
    grep -h "FIGHTER_CHECK\|FIGHTER_REACH\|HITFX" "$RUN/ue-review-$move.log" | sed 's/^.*\(FIGHTER_\|HITFX\)/\1/' | sort -u | sed -n '1,12p'
    python3 "$ROOT/tools/check/move_review.py" "$move" --log "$RUN/ue-review-$move.log"
    ;;
  shot)
    name="${1:?ue.sh shot <name> [--frame N]}"; shift
    frame=60
    [[ "${1:-}" == --frame ]] && frame="${2:?--frame N}"
    run_game "shot-$name" -Shot="$name" -ShotFrames="$frame"
    grep -q "SHOT DONE" "$RUN/ue-shot-$name.log" || { echo "ue.sh shot: no SHOT DONE" >&2; exit 1; }
    ls "$ROOT/Saved/Shots/${name}_${frame}.png"
    ;;
  run)
    extra=(); auto=0
    while [[ $# -gt 0 ]]; do
      case "$1" in
        --script) extra+=(-Script="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")"); shift 2 ;;
        --bots) extra+=(-Bots="$2"); shift 2 ;;
        --sim) extra+=(-ShotSim); shift ;;
        --shots)
          if [[ "$2" == auto ]]; then auto=1; extra+=(-Shot=match -ShotFrames=auto -ShotSim -Flow)
          else extra+=(-Shot=run -ShotFrames="$2"); fi
          shift 2 ;;
        *) echo "ue.sh run: unknown $1" >&2; exit 2 ;;
      esac
    done
    if [[ $auto == 1 ]]; then rm -f "$ROOT"/Saved/Shots/match_*.png "$ROOT/Saved/report.json"; fi
    run_game run "${extra[@]}"
    if [[ $auto == 1 ]]; then python3 "$ROOT/tools/check/match_report.py"; fi
    ;;
  botmatch)
    n="${1:-100}"
    rm -f "$ROOT/Saved/botmatch.json"
    rc=0
    run_logged botmatch "$EDITOR" "$PROJECT" /Game/Karateka/Arenas/L_Arena -game -nullrhi -nosound -stdout -unattended \
      -Bots=hard,hard -Matches="$n" -SimSteps=600 -Seed=1 || rc=$?
    grep -h "BOTMATCH DONE" "$RUN/ue-botmatch.log" | tail -1 || { echo "ue.sh botmatch: no BOTMATCH DONE" >&2; exit 1; }
    make -s -C "$ROOT/tools/sim" karateka_sim
    "$ROOT/tools/sim/karateka_sim" --matches "$n" --bots hard,hard --seed 1 --json >"$RUN/botmatch_cli.json" || true
    # Same seed, same bots: the game must reproduce the CLI byte for byte (wins, move stats, every hash).
    cmp "$ROOT/Saved/botmatch.json" "$RUN/botmatch_cli.json" || { echo "ue.sh botmatch: game differs from CLI" >&2; exit 1; }
    echo "BOTMATCH OK: game == karateka_sim, $n matches, game exit $rc"
    exit $rc
    ;;
  bg)
    sub="${1:?ue.sh bg <command> [args]}"
    nohup "$0" "$@" >"$RUN/bg-$sub.log" 2>&1 &
    echo $! >"$RUN/bg-$sub.pid"; disown
    echo "ue.sh bg $sub: pid $(cat "$RUN/bg-$sub.pid"), log run/bg-$sub.log"
    ;;
  wait)
    sub="${1:?ue.sh wait <command>}"
    pid="$(cat "$RUN/bg-$sub.pid")"
    while kill -0 "$pid" 2>/dev/null; do sleep 30; done
    tail -30 "$RUN/bg-$sub.log"
    ;;
  *) sed -n '2,17p' "$0"; exit 2 ;;
esac
