#include "Runner.h"
#include <cstring>

namespace ksim {

void RunnerInit(Runner& r, const Rules& rules, uint32_t ms, const BotLevel lv[2], const bool bot[2],
                const ScriptEntry* script, uint32_t script_n) {
    std::memset(&r, 0, sizeof(r));
    Init(r.m, rules, ms);
    BotInit(r.mem[0], ms * 2654435761u + 1);
    BotInit(r.mem[1], ms * 2654435761u + 2);
    for (int s = 0; s < 2; ++s) { r.level[s] = lv[s]; r.bot[s] = bot[s]; }
    r.script = script;
    r.script_n = script ? script_n : 0;
    for (uint32_t i = 0; i < r.script_n; ++i) r.scripted[script[i].side & 1] = true;
    r.prev_phase = r.m.phase;
}

void RunnerStep(Runner& r, const Input* human, EventBuf& ev) {
    Match& m = r.m;
    if (m.phase == EPhase::Fight && r.prev_phase != EPhase::Fight) {
        r.fight_start = m.frame;
        r.next = 0;
        r.held[0] = r.held[1] = Input{};
    }
    r.prev_phase = m.phase;
    Input in[2];
    // Bots think every frame, also when overridden, so their memory matches the CLI.
    for (int s = 0; s < 2; ++s) in[s] = BotThink(m, s, r.mem[s], r.level[s]);
    for (int s = 0; s < 2; ++s)
        if (!r.bot[s]) in[s] = human ? human[s] : Input{};
    if (m.phase == EPhase::Fight) {
        while (r.next < r.script_n && r.script[r.next].frame <= m.frame - r.fight_start) {
            r.held[r.script[r.next].side & 1] = r.script[r.next].in;
            ++r.next;
        }
    }
    for (int s = 0; s < 2; ++s)
        if (r.scripted[s]) in[s] = r.held[s];
    const bool was_first[2] = {m.f[0].state == EState::Attack && m.f[0].state_frame == 1,
                               m.f[1].state == EState::Attack && m.f[1].state_frame == 1};
    Step(m, in, ev);
    for (int s = 0; s < 2; ++s)   // count each attack once, also across hitstop
        if (m.f[s].state == EState::Attack && m.f[s].state_frame == 1 && !was_first[s])
            ++r.stats[m.f[s].move_id].used;
    for (int e = 0; e < ev.n; ++e) {
        const Event& x = ev.e[e];
        if (x.type == EEvent::Hit) ++r.stats[x.move_id].hit;
        else if (x.type == EEvent::Blocked) ++r.stats[x.move_id].blocked;
        else if (x.type == EEvent::Whiff) ++r.stats[x.move_id].whiff;
    }
}

}  // namespace ksim
