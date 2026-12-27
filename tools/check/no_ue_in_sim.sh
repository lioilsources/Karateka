#!/bin/sh
# Fails if the pure simulation (Combat/Sim, AI/Bot.*, AI/Runner.*) includes anything outside the allowed
# standard headers or its own files, uses UE macros, or allocates on the heap.
cd "$(dirname "$0")/../.." || exit 1
files="$(ls Source/Karateka/Combat/Sim/*.h Source/Karateka/Combat/Sim/*.cpp Source/Karateka/AI/Bot.h Source/Karateka/AI/Bot.cpp Source/Karateka/AI/Runner.h Source/Karateka/AI/Runner.cpp 2>/dev/null)"
[ -n "$files" ] || { echo "no_ue_in_sim: no sources found"; exit 1; }
bad=0
for f in $files; do
    dir="$(dirname "$f")"
    grep -n '^[[:space:]]*#[[:space:]]*include' "$f" | while IFS= read -r line; do
        inc="$(printf '%s' "$line" | sed -E 's/.*#[[:space:]]*include[[:space:]]*//')"
        case "$inc" in
            '<cstdint>'|'<array>'|'<cstring>') ;;
            \"*\")
                rel="$(printf '%s' "$inc" | tr -d '"')"
                case "$dir/$rel" in
                    Source/Karateka/Combat/Sim/*|Source/Karateka/AI/../Combat/Sim/*|Source/Karateka/AI/Bot.h|Source/Karateka/AI/Runner.h) ;;
                    *) echo "$f: forbidden include $inc"; echo x >&3 ;;
                esac
                [ -f "$dir/$rel" ] || { echo "$f: missing include $inc"; echo x >&3; } ;;
            *) echo "$f: forbidden include $inc"; echo x >&3 ;;
        esac
    done 3>>"${TMPDIR:-/tmp}/no_ue_in_sim.$$"
    if grep -nE 'UCLASS|USTRUCT|UPROPERTY|UFUNCTION|GENERATED_BODY|CoreMinimal|\bnew\b|malloc|std::vector|std::string' "$f"; then
        echo "$f: UE macro or heap use"
        bad=1
    fi
done
if [ -s "${TMPDIR:-/tmp}/no_ue_in_sim.$$" ]; then bad=1; fi
rm -f "${TMPDIR:-/tmp}/no_ue_in_sim.$$"
[ "$bad" -eq 0 ] && echo "no_ue_in_sim: OK ($(echo "$files" | wc -l | tr -d ' ') files)"
exit "$bad"
