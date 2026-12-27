// Core types of the fight simulation. Pure C++, no UE, no heap.
#pragma once
#include <cstdint>

namespace ksim {

enum class EState : uint8_t { Idle, Walk, Crouch, Attack, BlockHigh, BlockLow, BlockStun, HitStun, Knockdown, GetUp, KO, Win };
enum class EPhase : uint8_t { Intro, Fight, RoundEnd, MatchEnd };
enum class ELevel : uint8_t { High, Mid, Low };
enum class EButton : uint8_t { None, Punch, Kick };
enum class EDir : uint8_t { Neutral, Forward, Back, Down };
enum class EEvent : uint8_t { Hit, Blocked, Whiff, Knockdown, KO, RoundEnd, MatchEnd, Violation };

// move: -1 back, +1 forward, relative to facing.
struct Input { int8_t move; bool down, block, punch, kick; };

// Per-match constants, generated from Data/fighters/<name>.json.
struct Rules {
    int16_t health;
    int16_t walk_fwd_mm, walk_back_mm;
    int16_t hurt_x0, hurt_x1;            // hurtbox x relative to fighter, facing +X
    int16_t hurt_stand_z1, hurt_crouch_z1;
    int16_t damage_pct[2];               // per side, 100 = table value
};

struct Fighter {
    int32_t  x_mm;
    int8_t   facing;          // +1 faces +X, -1 faces -X
    EState   state;
    uint16_t state_frame;     // frames spent in state, 1 on the first simulated frame
    int16_t  health;
    uint8_t  move_id;
    bool     has_hit;
    uint8_t  stun_frames;     // length of the current HitStun / BlockStun
    bool     block_low;       // height of the current block (also during BlockStun)
    int16_t  push_mm;         // remaining pushback, spread over push_frames
    uint8_t  push_frames;
    int16_t  retreat_mm;      // min_range back-off spread over startup
    EButton  buf_button;      // buffered press (input memory)
    EDir     buf_dir;
    uint8_t  buf_frames;
    bool     prev_punch, prev_kick;
};

struct Match {
    Fighter  f[2];
    EPhase   phase;
    uint32_t frame;
    uint16_t timer;           // frames left in the round
    uint8_t  round;           // 1-based
    uint8_t  wins[2];
    uint8_t  hitstop;
    uint32_t rng;             // match seed, used to seed bots
    uint16_t phase_frame;
    uint8_t  ko_timer;        // frames until the winner of a KO is declared
    uint8_t  winner;          // 0, 1, or 2 = draw (valid in MatchEnd)
    uint16_t violations;      // invariant violations seen by Step
    const Rules* rules;       // not part of the hash
};

struct Event { uint32_t frame; EEvent type; uint8_t actor, move_id; };

struct EventBuf {
    static constexpr int kCap = 32;
    Event e[kCap];
    uint8_t n;
    void Push(uint32_t frame, EEvent type, uint8_t actor, uint8_t move_id) {
        if (n < kCap) e[n++] = Event{frame, type, actor, move_id};
    }
};

}  // namespace ksim
