// Fight bot for the pure simulation. No UE, no heap.
#pragma once
#include <cstdint>
#include "../Combat/Sim/Types.h"

namespace ksim {

struct BotLevel {
    uint8_t  reaction_frames;   // how old the bot's view of the opponent is
    uint8_t  block_pct;         // chance to block a seen attack
    uint8_t  attack_pct;        // chance per frame to attack when in range
    uint16_t passive_frames;    // no attacks in the first N frames of a round
};

inline constexpr BotLevel kBotEasy   {20, 20, 3, 180};
inline constexpr BotLevel kBotNormal {12, 50, 5, 0};
inline constexpr BotLevel kBotHard   {6, 80, 8, 0};

struct BotMemory {
    static constexpr int kHistory = 32;
    struct Snap { int32_t x_mm; EState state; uint16_t state_frame; uint8_t move_id; };
    Snap     hist[kHistory];
    uint32_t rng;
    uint32_t seen_attack;       // start frame of the last opponent attack decided on
    bool     will_block;
    uint32_t last_attack_frame; // last frame any fighter was attacking
    int8_t   walk_dir;
    uint16_t walk_left;
    Input    last;
};

void  BotInit(BotMemory&, uint32_t seed);
// Call once per Step, for every frame including Intro and RoundEnd.
Input BotThink(const Match&, int side, BotMemory&, const BotLevel&);

}  // namespace ksim
