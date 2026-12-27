#include "Bot.h"
#include "../Combat/Sim/MoveTable.h"
#include "../Combat/Sim/Rng.h"
#include "../Combat/Sim/Sim.h"
#include <cstring>

namespace ksim {
namespace {

constexpr uint32_t kStallFrames = 240;
constexpr int kBlockMarginMm = 150;
constexpr int kAttackMarginMm = 40;

bool IsFree(EState s) {
    return s == EState::Idle || s == EState::Walk || s == EState::Crouch ||
           s == EState::BlockHigh || s == EState::BlockLow;
}

}  // namespace

void BotInit(BotMemory& mem, uint32_t seed) {
    std::memset(&mem, 0, sizeof(mem));
    Rng r; r.Seed(seed); r.Next();
    mem.rng = r.s;
}

Input BotThink(const Match& m, int side, BotMemory& mem, const BotLevel& lvl) {
    Rng rng{mem.rng};
    const Fighter& me = m.f[side];
    const Fighter& live = m.f[1 - side];
    mem.hist[m.frame % BotMemory::kHistory] = {live.x_mm, live.state, live.state_frame, live.move_id};
    const uint32_t lag = m.frame >= lvl.reaction_frames ? lvl.reaction_frames : m.frame;
    const BotMemory::Snap opp = mem.hist[(m.frame - lag) % BotMemory::kHistory];

    Input out{};
    if (me.state == EState::Attack || live.state == EState::Attack || m.phase != EPhase::Fight)
        mem.last_attack_frame = m.frame;

    if (m.phase == EPhase::Fight && m.ko_timer == 0) {
        const int dist = opp.x_mm > me.x_mm ? opp.x_mm - me.x_mm : me.x_mm - opp.x_mm;
        bool decided = false;

        // Defence: decide once per seen attack whether to block it.
        if (opp.state == EState::Attack) {
            const MoveDef& om = kMoves[opp.move_id];
            const uint32_t start = m.frame - lag - opp.state_frame;
            if (start != mem.seen_attack) {
                mem.seen_attack = start;
                mem.will_block = rng.Chance(lvl.block_pct);
            }
            if (mem.will_block && opp.state_frame <= om.startup + om.active &&
                dist <= om.range_mm + kBlockMarginMm && IsFree(me.state)) {
                out.block = true;
                out.down = om.level == ELevel::Low;
                decided = true;
            }
        }

        // Offence: pick a move that reaches.
        const uint32_t round_frame = uint32_t(kRoundFrames - m.timer);
        const bool stall = m.frame - mem.last_attack_frame > kStallFrames;
        const bool opp_open = opp.state == EState::Attack &&
                              opp.state_frame > kMoves[opp.move_id].startup + kMoves[opp.move_id].active;
        const bool pressed_last = mem.last.punch || mem.last.kick;
        if (!decided && IsFree(me.state) && !pressed_last && round_frame >= lvl.passive_frames &&
            (stall || opp_open || rng.Chance(lvl.attack_pct))) {
            int cand[kMoveCount], n = 0;
            for (int i = 0; i < kMoveCount; ++i)
                if (dist <= kMoves[i].range_mm - kAttackMarginMm) cand[n++] = i;
            if (n > 0) {
                const MoveDef& mv = kMoves[cand[rng.Range(uint32_t(n))]];
                out.punch = mv.button == EButton::Punch;
                out.kick = mv.button == EButton::Kick;
                out.down = mv.dir == EDir::Down;
                out.move = int8_t(mv.dir == EDir::Forward ? 1 : (mv.dir == EDir::Back ? -1 : 0));
                decided = true;
            }
        }

        // Movement: commit to a direction for a while.
        if (!decided) {
            if (stall) {
                mem.walk_dir = 1;
                mem.walk_left = 1;
            } else if (mem.walk_left == 0) {
                const uint32_t r = rng.Range(100);
                if (dist > 1400) mem.walk_dir = r < 80 ? 1 : 0;
                else if (dist < 800) mem.walk_dir = int8_t(r < 50 ? -1 : (r < 75 ? 0 : 1));
                else mem.walk_dir = int8_t(r < 40 ? 1 : (r < 70 ? 0 : -1));
                mem.walk_left = uint16_t(8 + rng.Range(30));
            }
            if (mem.walk_left > 0) --mem.walk_left;
            out.move = mem.walk_dir;
        }
    }
    mem.last = out;
    mem.rng = rng.s;
    return out;
}

}  // namespace ksim
