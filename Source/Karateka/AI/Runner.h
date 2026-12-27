// Match runner shared by the CLI (tools/sim) and the game (AFightDirector): bots, input script,
// per-move stats. Same seed and inputs give the same Hash in both. No UE, no heap.
#pragma once
#include <cstdint>
#include "Bot.h"
#include "../Combat/Sim/MoveTable.h"
#include "../Combat/Sim/Sim.h"

namespace ksim {

// One script entry holds until the next one for that side. Frames count from the first Fight
// frame of each round. A scripted side ignores its bot and the human input.
struct ScriptEntry { uint32_t frame; uint8_t side; Input in; };

struct MoveStats { int32_t used, hit, blocked, whiff; };

struct Runner {
    Match     m;
    BotMemory mem[2];
    BotLevel  level[2];
    bool      bot[2];          // false: input comes from the caller (human)
    const ScriptEntry* script; // sorted by frame, may be null
    uint32_t  script_n;
    bool      scripted[2];
    Input     held[2];
    uint32_t  next, fight_start;
    EPhase    prev_phase;
    MoveStats stats[kMoveCount];
};

// Bot seeds and match seed exactly as the CLI uses them for match number n: seed + n.
void RunnerInit(Runner&, const Rules&, uint32_t match_seed, const BotLevel lv[2], const bool bot[2],
                const ScriptEntry* script, uint32_t script_n);
// One simulation frame. human[s] is used for sides that are neither bot nor scripted (may be null).
void RunnerStep(Runner&, const Input* human, EventBuf& ev);
inline bool RunnerDone(const Runner& r) {
    return r.m.phase == EPhase::MatchEnd || r.m.frame >= uint32_t(kMaxMatchFrames);
}

}  // namespace ksim
