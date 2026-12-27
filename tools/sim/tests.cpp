// Unit tests of the fight simulation (no framework, exit code = failures).
#include <cstdio>
#include <cstring>

#include "Bot.h"
#include "MoveTable.h"
#include "Sim.h"

using namespace ksim;

namespace {

int g_fail = 0, g_pass = 0;

#define CHECK(cond)                                                              \
    do {                                                                         \
        if (cond) ++g_pass;                                                      \
        else { ++g_fail; std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); } \
    } while (0)

void Fight(Match& m, int x0, int x1) {
    Init(m, kHeroRules, 7);
    m.phase = EPhase::Fight;
    m.f[0].x_mm = x0;
    m.f[1].x_mm = x1;
    m.f[0].facing = int8_t(x1 > x0 ? 1 : -1);
    m.f[1].facing = int8_t(-m.f[0].facing);
}

Input Press(int move) {
    const MoveDef& mv = kMoves[move];
    Input in{};
    in.punch = mv.button == EButton::Punch;
    in.kick = mv.button == EButton::Kick;
    in.down = mv.dir == EDir::Down;
    in.move = int8_t(mv.dir == EDir::Forward ? 1 : (mv.dir == EDir::Back ? -1 : 0));
    return in;
}

enum Outcome { kMiss, kHit, kBlocked };

// Fighter 0 presses `move` once; fighter 1 holds `def` all the time.
Outcome Attack(int move, Input def, int dist) {
    Match m;
    Fight(m, -1000, -1000 + dist);
    Input in[2] = {Press(move), def};
    EventBuf ev{};
    Outcome r = kMiss;
    for (int s = 0; s < 60; ++s) {
        Step(m, in, ev);
        in[0] = Input{};
        for (int e = 0; e < ev.n; ++e) {
            if (ev.e[e].actor != 0) continue;
            if (ev.e[e].type == EEvent::Hit) r = kHit;
            if (ev.e[e].type == EEvent::Blocked) r = kBlocked;
        }
    }
    return r;
}

void TestLevels() {
    const int jab = FindMove(EButton::Punch, EDir::Neutral);          // high
    const int kick = FindMove(EButton::Kick, EDir::Neutral);          // mid
    const int low = FindMove(EButton::Punch, EDir::Down);             // low
    Input stand{}, crouch{}, bhigh{}, blow{};
    crouch.down = true;
    bhigh.block = true;
    blow.block = true;
    blow.down = true;
    CHECK(kMoves[jab].level == ELevel::High && kMoves[kick].level == ELevel::Mid && kMoves[low].level == ELevel::Low);
    // high: blockable standing, misses crouching
    CHECK(Attack(jab, stand, 700) == kHit);
    CHECK(Attack(jab, crouch, 700) == kMiss);
    CHECK(Attack(jab, bhigh, 700) == kBlocked);
    CHECK(Attack(jab, blow, 700) == kMiss);
    // mid: blockable standing, hits crouching and low block
    CHECK(Attack(kick, stand, 700) == kHit);
    CHECK(Attack(kick, crouch, 700) == kHit);
    CHECK(Attack(kick, bhigh, 700) == kBlocked);
    CHECK(Attack(kick, blow, 700) == kHit);
    // low: only the low block stops it
    CHECK(Attack(low, stand, 700) == kHit);
    CHECK(Attack(low, crouch, 700) == kHit);
    CHECK(Attack(low, bhigh, 700) == kHit);
    CHECK(Attack(low, blow, 700) == kBlocked);
}

void TestTrade() {
    Match m;
    Fight(m, -400, 400);
    const int jab = FindMove(EButton::Punch, EDir::Neutral);
    Input in[2] = {Press(jab), Press(jab)};
    EventBuf ev{};
    int hits[2] = {0, 0};
    uint32_t frame[2] = {0, 0};
    for (int s = 0; s < 30; ++s) {
        Step(m, in, ev);
        in[0] = in[1] = Input{};
        for (int e = 0; e < ev.n; ++e)
            if (ev.e[e].type == EEvent::Hit) { ++hits[ev.e[e].actor]; frame[ev.e[e].actor] = ev.e[e].frame; }
    }
    CHECK(hits[0] == 1 && hits[1] == 1);
    CHECK(frame[0] == frame[1]);
    CHECK(m.f[0].health == m.f[1].health && m.f[0].health < kHeroRules.health);
}

void TestWallPush() {
    Match m;
    Fight(m, kArenaMm - 700, kArenaMm);   // defender with its back to the +X wall
    const int jab = FindMove(EButton::Punch, EDir::Neutral);
    Input in[2] = {Press(jab), Input{}};
    EventBuf ev{};
    for (int s = 0; s < 40; ++s) { Step(m, in, ev); in[0] = Input{}; }
    CHECK(m.f[1].x_mm == kArenaMm);
    CHECK(m.f[0].x_mm == kArenaMm - 700 - kMoves[jab].pushback_mm);
    CHECK(m.violations == 0);
}

void TestKnockdownInvulnerable() {
    Match m;
    Fight(m, -1000, -300);
    m.f[1].state = EState::Knockdown;
    m.f[1].state_frame = 0;
    const int jab = FindMove(EButton::Punch, EDir::Neutral);
    const int sweep = FindMove(EButton::Kick, EDir::Down);
    Input in[2] = {Press(jab), Input{}};
    EventBuf ev{};
    int hits = 0;
    for (int s = 0; s < 30; ++s) {
        Step(m, in, ev);
        in[0] = Input{};
        for (int e = 0; e < ev.n; ++e) hits += ev.e[e].type == EEvent::Hit;
    }
    CHECK(hits == 0);
    CHECK(m.f[1].health == kHeroRules.health);
    // a knockdown move really knocks down, and the fighter gets up after 50 + 24 frames
    CHECK(Attack(sweep, Input{}, 700) == kHit);
    Match k;
    Fight(k, -1000, -300);
    Input in2[2] = {Press(sweep), Input{}};
    bool down = false;
    for (int s = 0; s < 200; ++s) {
        Step(k, in2, ev);
        in2[0] = Input{};
        down |= k.f[1].state == EState::Knockdown;
    }
    CHECK(down);
    CHECK(k.f[1].state == EState::Idle);
}

void TestTimeOut() {
    Match m;
    Fight(m, -1000, 1000);
    m.timer = 1;
    m.f[0].health = 50;
    m.f[1].health = 60;
    Input in[2] = {};
    EventBuf ev{};
    Step(m, in, ev);
    CHECK(m.phase == EPhase::RoundEnd);
    CHECK(m.wins[0] == 0 && m.wins[1] == 1);
    CHECK(ev.n >= 1 && ev.e[ev.n - 1].type == EEvent::RoundEnd && ev.e[ev.n - 1].actor == 1);
}

void TestDrawRounds() {
    Match m;
    Fight(m, -1000, 1000);
    m.timer = 1;
    Input in[2] = {};
    EventBuf ev{};
    Step(m, in, ev);
    CHECK(m.phase == EPhase::RoundEnd && m.wins[0] == 0 && m.wins[1] == 0);
    for (int s = 0; s < kRoundEndFrames; ++s) Step(m, in, ev);
    CHECK(m.round == 2 && m.phase == EPhase::Intro);
    // nobody acts: every round is a draw, the match ends after 5 rounds as a draw
    int frames = 0;
    while (m.phase != EPhase::MatchEnd && frames < kMaxMatchFrames) { Step(m, in, ev); ++frames; }
    CHECK(m.phase == EPhase::MatchEnd);
    CHECK(m.round == kMaxRounds && m.winner == 2);
    CHECK(m.violations == 0);
}

// Fighter 0 is in hitstun for 20 frames; it presses kick `before` frames before the stun ends.
bool BufferedAttackStarts(int before) {
    Match m;
    Fight(m, -2000, 1000);
    m.f[0].state = EState::HitStun;
    m.f[0].stun_frames = 20;
    m.f[0].state_frame = 0;
    EventBuf ev{};
    const int end_step = 21;   // Transition sees state_frame 20 on step 21
    for (int s = 1; s <= end_step; ++s) {
        Input in[2] = {};
        in[0].kick = s == end_step - before;
        Step(m, in, ev);
    }
    return m.f[0].state == EState::Attack;
}

void TestInputMemory() {
    CHECK(BufferedAttackStarts(0));
    CHECK(BufferedAttackStarts(kInputMemoryFrames - 1));
    CHECK(!BufferedAttackStarts(kInputMemoryFrames));
}

void TestMovement() {
    // lunge punch advances by the sum of advance_mm
    const int lunge = FindMove(EButton::Punch, EDir::Forward);
    Match m;
    Fight(m, -3000, 0);
    Input in[2] = {Press(lunge), Input{}};
    EventBuf ev{};
    for (int s = 0; s < kMoves[lunge].Total(); ++s) { Step(m, in, ev); in[0] = Input{}; }
    int adv = 0;
    for (int i = 0; i < kMoves[lunge].advance_n; ++i) adv += kMoves[lunge].advance[i];
    CHECK(m.f[0].x_mm == -3000 + adv);
    // a kick started closer than min_range backs off during startup
    const int kick = FindMove(EButton::Kick, EDir::Neutral);
    Fight(m, -1000, -500);
    in[0] = Press(kick);
    for (int s = 0; s < kMoves[kick].startup; ++s) { Step(m, in, ev); in[0] = Input{}; }
    CHECK(m.f[0].x_mm == -1000 - (kMoves[kick].min_range_mm - 500));
    // walking cannot close below the minimum spacing
    Fight(m, -300, 300);
    Input walk{};
    walk.move = 1;
    Input both[2] = {walk, walk};
    for (int s = 0; s < 20; ++s) Step(m, both, ev);
    CHECK(m.f[1].x_mm - m.f[0].x_mm == kMinSpacingMm);
    CHECK(m.violations == 0);
}

uint32_t BotMatch(uint32_t seed) {
    Match m;
    Init(m, kHeroRules, seed);
    BotMemory mem[2];
    BotInit(mem[0], seed * 2 + 1);
    BotInit(mem[1], seed * 2 + 2);
    EventBuf ev{};
    while (m.phase != EPhase::MatchEnd && m.frame < uint32_t(kMaxMatchFrames)) {
        Input in[2] = {BotThink(m, 0, mem[0], kBotNormal), BotThink(m, 1, mem[1], kBotHard)};
        Step(m, in, ev);
    }
    return Hash(m);
}

void TestDeterminism() {
    CHECK(BotMatch(42) == BotMatch(42));
    CHECK(BotMatch(42) != BotMatch(43));
}

}  // namespace

int main() {
    TestLevels();
    TestTrade();
    TestWallPush();
    TestKnockdownInvulnerable();
    TestTimeOut();
    TestDrawRounds();
    TestInputMemory();
    TestMovement();
    TestDeterminism();
    std::printf("tests: %d passed, %d failed\n", g_pass, g_fail);
    return g_fail ? 1 : 0;
}
