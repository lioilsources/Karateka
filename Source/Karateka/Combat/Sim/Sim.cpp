#include "Sim.h"
#include "MoveTable.h"
#include <cstring>

namespace ksim {
namespace {

constexpr int kPushFrames = 6;
constexpr int kHitstop = 6;
constexpr int kBlockHitstop = 3;
constexpr int kBlockPushMm = 250;
constexpr uint16_t kFreeCap = 4000;

int Abs(int v) { return v < 0 ? -v : v; }
int Min(int a, int b) { return a < b ? a : b; }
int Max(int a, int b) { return a > b ? a : b; }
int Clamp(int v, int lo, int hi) { return v < lo ? lo : (v > hi ? hi : v); }

bool IsFree(EState s) {
    return s == EState::Idle || s == EState::Walk || s == EState::Crouch ||
           s == EState::BlockHigh || s == EState::BlockLow;
}

void Enter(Fighter& f, EState s) {
    f.state = s;
    f.state_frame = 0;
}

void SetState(Fighter& f, EState s) {   // keeps state_frame when the state does not change
    if (f.state != s) Enter(f, s);
}

EDir DirOf(const Input& in) {
    if (in.down) return EDir::Down;
    if (in.move > 0) return EDir::Forward;
    if (in.move < 0) return EDir::Back;
    return EDir::Neutral;
}

bool IsCrouched(const Fighter& f) {
    if (f.state == EState::Crouch || f.state == EState::BlockLow) return true;
    if (f.state == EState::BlockStun) return f.block_low;
    if (f.state == EState::Attack) return kMoves[f.move_id].dir == EDir::Down;
    return false;
}

bool HasHurtbox(const Fighter& f) {
    return f.state != EState::Knockdown && f.state != EState::GetUp &&
           f.state != EState::KO && f.state != EState::Win;
}

int Distance(const Match& m) { return Abs(m.f[1].x_mm - m.f[0].x_mm); }

void StartAttack(Match& m, int i, int move) {
    Fighter& f = m.f[i];
    const MoveDef& d = kMoves[move];
    Enter(f, EState::Attack);
    f.move_id = uint8_t(move);
    f.has_hit = false;
    const int dist = Distance(m);
    f.retreat_mm = int16_t(dist < d.min_range_mm ? d.min_range_mm - dist : 0);
}

// (2) inputs and transitions
void Transition(Match& m, int i, const Input& in, EventBuf& out) {
    Fighter& f = m.f[i];
    const bool pp = in.punch && !f.prev_punch;
    const bool kp = in.kick && !f.prev_kick;
    f.prev_punch = in.punch;
    f.prev_kick = in.kick;
    if (pp || kp) {
        f.buf_button = kp ? EButton::Kick : EButton::Punch;
        f.buf_dir = DirOf(in);
        f.buf_frames = kInputMemoryFrames;
    } else if (f.buf_frames > 0 && --f.buf_frames == 0) {
        f.buf_button = EButton::None;
    }

    switch (f.state) {
        case EState::Attack:
            if (f.state_frame >= kMoves[f.move_id].Total()) {
                if (!f.has_hit) out.Push(m.frame, EEvent::Whiff, uint8_t(i), f.move_id);
                Enter(f, EState::Idle);
            }
            break;
        case EState::HitStun:
        case EState::BlockStun:
            if (f.state_frame >= f.stun_frames) Enter(f, EState::Idle);
            break;
        case EState::Knockdown:
            if (f.state_frame >= kKnockdownFrames) Enter(f, EState::GetUp);
            break;
        case EState::GetUp:
            if (f.state_frame >= kGetUpFrames) Enter(f, EState::Idle);
            break;
        default:
            break;
    }
    if (!IsFree(f.state)) return;

    if (f.buf_frames > 0 && f.buf_button != EButton::None) {
        const int move = FindMove(f.buf_button, f.buf_dir);
        f.buf_button = EButton::None;
        f.buf_frames = 0;
        if (move >= 0) { StartAttack(m, i, move); return; }
    }
    if (in.block) {
        SetState(f, in.down ? EState::BlockLow : EState::BlockHigh);
        f.block_low = in.down;
    } else if (in.down) {
        SetState(f, EState::Crouch);
    } else if (in.move != 0) {
        SetState(f, EState::Walk);
    } else {
        SetState(f, EState::Idle);
    }
}

// (3) advance the state frame, return the wanted world displacement
int Advance(Match& m, int i, const Input& in) {
    Fighter& f = m.f[i];
    if (f.state_frame < 0xFFFF) ++f.state_frame;
    int local = 0;   // along facing
    if (f.state == EState::Walk)
        local = in.move > 0 ? m.rules->walk_fwd_mm : -m.rules->walk_back_mm;
    if (f.state == EState::Attack) {
        const MoveDef& d = kMoves[f.move_id];
        const int k = f.state_frame - 1;
        if (k < d.advance_n) local += d.advance[k];
        if (f.retreat_mm > 0 && f.state_frame <= d.startup) {
            int part = f.retreat_mm / d.startup;
            if (f.state_frame == d.startup) part += f.retreat_mm % d.startup;
            local -= part;
        }
    }
    if (f.push_frames > 0) {
        const int part = f.push_mm / f.push_frames;
        f.push_mm = int16_t(f.push_mm - part);
        --f.push_frames;
        local -= part;
    }
    return local * f.facing;
}

// Shrink displacements a and b (both >= 0) by need in total, proportionally.
void Cut(int need, int& a, int& b, int& cut_a, int& cut_b) {
    const int avail = a + b;
    if (avail <= 0) { cut_a = cut_b = 0; return; }
    if (need >= avail) { cut_a = a; cut_b = b; return; }
    cut_a = int(int64_t(need) * a / avail);
    cut_b = need - cut_a;
}

// (4) spacing and walls
void Resolve(Match& m, const int dx[2]) {
    const int o = m.f[0].x_mm <= m.f[1].x_mm ? 1 : -1;   // direction from fighter 0 to fighter 1
    int n0 = Clamp(m.f[0].x_mm + dx[0], -kArenaMm, kArenaMm);
    int n1 = Clamp(m.f[1].x_mm + dx[1], -kArenaMm, kArenaMm);
    const int t0 = (n0 - m.f[0].x_mm) * o;   // movement towards the other fighter
    const int t1 = (m.f[1].x_mm - n1) * o;
    const int d = (n1 - n0) * o;
    if (d < kMinSpacingMm) {
        int a = Max(t0, 0), b = Max(t1, 0), ca, cb;
        Cut(kMinSpacingMm - d, a, b, ca, cb);
        n0 -= ca * o;
        n1 += cb * o;
    } else if (d > kMaxSpacingMm) {
        int a = Max(-t0, 0), b = Max(-t1, 0), ca, cb;
        Cut(d - kMaxSpacingMm, a, b, ca, cb);
        n0 += ca * o;
        n1 -= cb * o;
    }
    m.f[0].x_mm = n0;
    m.f[1].x_mm = n1;
}

bool Blocks(const Fighter& d, ELevel level) {
    const bool high = d.state == EState::BlockHigh || (d.state == EState::BlockStun && !d.block_low);
    const bool low = d.state == EState::BlockLow || (d.state == EState::BlockStun && d.block_low);
    return level == ELevel::Low ? low : high;
}

void SetPush(Match& m, int attacker, int amount) {
    Fighter& a = m.f[attacker];
    Fighter& d = m.f[1 - attacker];
    const int wall = -d.facing * kArenaMm;   // wall behind the defender
    const int room = Abs(wall - d.x_mm);
    const int own = Min(room, amount);
    d.push_mm = int16_t(own);
    d.push_frames = kPushFrames;
    if (amount > own) {   // defender at the wall: push the attacker instead
        a.push_mm = int16_t(amount - own);
        a.push_frames = kPushFrames;
    }
}

// (6) hits of both sides at once, from positions after movement
void Hits(Match& m, EventBuf& out) {
    bool hit[2] = {false, false}, blocked[2] = {false, false};
    for (int a = 0; a < 2; ++a) {
        const Fighter& A = m.f[a];
        const Fighter& D = m.f[1 - a];
        if (A.state != EState::Attack || A.has_hit) continue;
        const MoveDef& mv = kMoves[A.move_id];
        if (A.state_frame <= mv.startup || A.state_frame > mv.startup + mv.active) continue;
        if (!HasHurtbox(D)) continue;
        const int hx0 = Min(A.x_mm + A.facing * mv.hb_x0, A.x_mm + A.facing * mv.hb_x1);
        const int hx1 = Max(A.x_mm + A.facing * mv.hb_x0, A.x_mm + A.facing * mv.hb_x1);
        const int ux0 = Min(D.x_mm + D.facing * m.rules->hurt_x0, D.x_mm + D.facing * m.rules->hurt_x1);
        const int ux1 = Max(D.x_mm + D.facing * m.rules->hurt_x0, D.x_mm + D.facing * m.rules->hurt_x1);
        const int uz1 = IsCrouched(D) ? m.rules->hurt_crouch_z1 : m.rules->hurt_stand_z1;
        if (!(hx0 < ux1 && ux0 < hx1 && mv.hb_z0 < uz1 && 0 < mv.hb_z1)) continue;
        hit[a] = true;
        blocked[a] = Blocks(D, mv.level);
    }
    for (int a = 0; a < 2; ++a) {
        if (!hit[a]) continue;
        Fighter& A = m.f[a];
        Fighter& D = m.f[1 - a];
        const MoveDef& mv = kMoves[A.move_id];
        A.has_hit = true;
        if (blocked[a]) {
            Enter(D, EState::BlockStun);
            D.stun_frames = mv.blockstun;
            SetPush(m, a, kBlockPushMm);
            m.hitstop = uint8_t(Max(m.hitstop, kBlockHitstop));
            out.Push(m.frame, EEvent::Blocked, uint8_t(a), A.move_id);
            continue;
        }
        const int dmg = mv.damage * m.rules->damage_pct[a] / 100;
        D.health = int16_t(Max(0, D.health - dmg));
        out.Push(m.frame, EEvent::Hit, uint8_t(a), A.move_id);
        if (D.health == 0) {
            Enter(D, EState::KO);
            if (m.ko_timer == 0) m.ko_timer = kKoDelayFrames;
            out.Push(m.frame, EEvent::KO, uint8_t(1 - a), A.move_id);
        } else if (mv.knockdown) {
            Enter(D, EState::Knockdown);
            out.Push(m.frame, EEvent::Knockdown, uint8_t(1 - a), A.move_id);
        } else {
            Enter(D, EState::HitStun);
            D.stun_frames = mv.hitstun;
        }
        D.buf_button = EButton::None;
        D.buf_frames = 0;
        SetPush(m, a, mv.pushback_mm);
        m.hitstop = uint8_t(Max(m.hitstop, kHitstop));
    }
}

void EndRound(Match& m, int winner, EventBuf& out) {
    if (winner < 2) {
        ++m.wins[winner];
        if (m.f[winner].state != EState::KO) Enter(m.f[winner], EState::Win);
    }
    m.phase = EPhase::RoundEnd;
    m.phase_frame = 0;
    out.Push(m.frame, EEvent::RoundEnd, uint8_t(winner), 0);
}

// (7) time, round, match
void Clock(Match& m, EventBuf& out) {
    switch (m.phase) {
        case EPhase::Intro:
            if (++m.phase_frame >= kIntroFrames) { m.phase = EPhase::Fight; m.phase_frame = 0; }
            break;
        case EPhase::Fight:
            if (m.ko_timer > 0) {
                if (--m.ko_timer == 0) {
                    const bool ko0 = m.f[0].state == EState::KO, ko1 = m.f[1].state == EState::KO;
                    EndRound(m, ko0 && ko1 ? 2 : (ko0 ? 1 : 0), out);
                }
            } else if (m.timer > 0 && --m.timer == 0) {
                const int h0 = m.f[0].health, h1 = m.f[1].health;
                EndRound(m, h0 == h1 ? 2 : (h0 > h1 ? 0 : 1), out);
            }
            break;
        case EPhase::RoundEnd:
            if (++m.phase_frame >= kRoundEndFrames) {
                if (m.wins[0] >= kWinsToMatch || m.wins[1] >= kWinsToMatch || m.round >= kMaxRounds) {
                    m.phase = EPhase::MatchEnd;
                    m.winner = m.wins[0] == m.wins[1] ? 2 : (m.wins[0] > m.wins[1] ? 0 : 1);
                    out.Push(m.frame, EEvent::MatchEnd, m.winner, 0);
                } else {
                    ++m.round;
                    ResetRound(m);
                }
            }
            break;
        case EPhase::MatchEnd:
            break;
    }
}

void CheckInvariants(Match& m, EventBuf& out) {
    bool bad = m.round < 1 || m.round > kMaxRounds;
    for (int i = 0; i < 2; ++i) {
        const Fighter& f = m.f[i];
        bad |= f.health < 0 || f.health > m.rules->health;
        bad |= Abs(f.x_mm) > kArenaMm;
        bad |= f.state_frame > StateCap(f);
    }
    const int d = Distance(m);
    bad |= d < kMinSpacingMm || d > kMaxSpacingMm;
    if (bad) {
        if (m.violations < 0xFFFF) ++m.violations;
        out.Push(m.frame, EEvent::Violation, 0, 0);
    }
}

}  // namespace

uint16_t StateCap(const Fighter& f) {
    switch (f.state) {
        case EState::Attack: return kMoves[f.move_id].Total();
        case EState::HitStun:
        case EState::BlockStun: return f.stun_frames;
        case EState::Knockdown: return kKnockdownFrames;
        case EState::GetUp: return kGetUpFrames;
        case EState::KO: return kKoDelayFrames + kRoundEndFrames + 1;
        case EState::Win: return kRoundEndFrames + 1;
        default: return kFreeCap;
    }
}

void ResetRound(Match& m) {
    for (int i = 0; i < 2; ++i) {
        Fighter& f = m.f[i];
        std::memset(&f, 0, sizeof(f));
        f.facing = int8_t(i == 0 ? 1 : -1);
        f.x_mm = -f.facing * (kStartGapMm / 2);
        f.state = EState::Idle;
        f.health = m.rules->health;
    }
    m.phase = EPhase::Intro;
    m.phase_frame = 0;
    m.timer = kRoundFrames;
    m.hitstop = 0;
    m.ko_timer = 0;
}

void Init(Match& m, const Rules& rules, uint32_t seed) {
    std::memset(&m, 0, sizeof(m));
    m.rules = &rules;
    m.rng = seed;
    m.round = 1;
    m.winner = 2;
    ResetRound(m);
}

void Step(Match& m, const Input in[2], EventBuf& out) {
    out.n = 0;
    if (m.phase == EPhase::MatchEnd) return;
    ++m.frame;
    if (m.hitstop > 0) {   // (1)
        --m.hitstop;
        return;
    }
    const bool control = m.phase == EPhase::Fight && m.ko_timer == 0;
    Input eff[2] = {};
    if (control) { eff[0] = in[0]; eff[1] = in[1]; }

    for (int i = 0; i < 2; ++i) Transition(m, i, eff[i], out);    // (2)
    int dx[2];
    for (int i = 0; i < 2; ++i) dx[i] = Advance(m, i, eff[i]);    // (3)
    Resolve(m, dx);                                                // (4)
    for (int i = 0; i < 2; ++i) {                                  // (5)
        Fighter& f = m.f[i];
        if (f.state == EState::Idle || f.state == EState::Walk)
            f.facing = int8_t(m.f[1 - i].x_mm > f.x_mm ? 1 : -1);
    }
    if (m.phase == EPhase::Fight) Hits(m, out);                    // (6)
    Clock(m, out);                                                 // (7)
    CheckInvariants(m, out);                                       // (8) events are pushed inline
}

uint32_t Hash(const Match& m) {
    uint32_t h = 2166136261u;
    auto mix = [&h](uint32_t v) {
        for (int b = 0; b < 4; ++b) { h ^= (v >> (8 * b)) & 0xFFu; h *= 16777619u; }
    };
    for (const Fighter& f : m.f) {
        mix(uint32_t(f.x_mm)); mix(uint32_t(f.facing)); mix(uint32_t(f.state)); mix(f.state_frame);
        mix(uint32_t(f.health)); mix(f.move_id); mix(f.has_hit); mix(f.stun_frames); mix(f.block_low);
        mix(uint32_t(f.push_mm)); mix(f.push_frames); mix(uint32_t(f.retreat_mm));
        mix(uint32_t(f.buf_button)); mix(uint32_t(f.buf_dir)); mix(f.buf_frames);
        mix(f.prev_punch); mix(f.prev_kick);
    }
    mix(uint32_t(m.phase)); mix(m.frame); mix(m.timer); mix(m.round); mix(m.wins[0]); mix(m.wins[1]);
    mix(m.hitstop); mix(m.rng); mix(m.phase_frame); mix(m.ko_timer); mix(m.winner); mix(m.violations);
    return h;
}

}  // namespace ksim
