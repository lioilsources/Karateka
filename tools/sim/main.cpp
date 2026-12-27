// karateka_sim: headless driver of the fight simulation (bots, scripts, reach check).
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <regex>
#include <sstream>
#include <string>
#include <vector>

#include "Bot.h"
#include "MoveTable.h"
#include "Sim.h"

using namespace ksim;

namespace {

struct ScriptEntry { uint32_t frame; int side; Input in; };

bool ParseLevel(const std::string& s, BotLevel& out) {
    if (s == "easy") out = kBotEasy;
    else if (s == "normal") out = kBotNormal;
    else if (s == "hard") out = kBotHard;
    else return false;
    return true;
}

bool SplitPair(const char* arg, std::string& a, std::string& b) {
    const char* comma = std::strchr(arg, ',');
    if (!comma) return false;
    a.assign(arg, comma);
    b.assign(comma + 1);
    return true;
}

Input ParseKeys(const std::string& keys) {
    Input in{};
    for (char c : keys) {
        if (c == 'F') in.move = 1;
        else if (c == 'B') in.move = -1;
        else if (c == 'D') in.down = true;
        else if (c == 'L') in.block = true;
        else if (c == 'P') in.punch = true;
        else if (c == 'K') in.kick = true;
    }
    return in;
}

// Script: [{"frame": 0, "side": 0, "in": "FP"}, ...]. An entry holds until the next one for
// that side. Keys: F forward, B back, D down, L block, P punch, K kick. Frames count from the
// first Fight frame of each round. Scripted sides ignore the bot.
bool LoadScript(const char* path, std::vector<ScriptEntry>& out) {
    std::ifstream f(path);
    if (!f) return false;
    std::stringstream ss;
    ss << f.rdbuf();
    const std::string text = ss.str();
    const std::regex obj("\\{[^}]*\\}"), fr("\"frame\"\\s*:\\s*(\\d+)"), sd("\"side\"\\s*:\\s*([01])"),
        in("\"in\"\\s*:\\s*\"([A-Z]*)\"");
    for (auto it = std::sregex_iterator(text.begin(), text.end(), obj); it != std::sregex_iterator(); ++it) {
        const std::string o = it->str();
        std::smatch a, b, c;
        if (!std::regex_search(o, a, fr) || !std::regex_search(o, b, sd) || !std::regex_search(o, c, in)) return false;
        out.push_back({uint32_t(std::stoul(a[1])), std::stoi(b[1]), ParseKeys(c[1])});
    }
    return true;
}

struct MoveStats { int used = 0, hit = 0, blocked = 0, whiff = 0; };

// Reach test: a standing opponent at range-50 is hit, at range+100 it is not.
int CheckReach() {
    int failures = 0;
    for (int i = 0; i < kMoveCount; ++i) {
        const MoveDef& mv = kMoves[i];
        bool result[2];
        const int dists[2] = {mv.range_mm - 50, mv.range_mm + 100};
        for (int k = 0; k < 2; ++k) {
            Match m;
            Init(m, kHeroRules, 1);
            m.phase = EPhase::Fight;
            m.f[0].x_mm = -1000;
            m.f[1].x_mm = -1000 + dists[k];
            Input in[2] = {};
            in[0].punch = mv.button == EButton::Punch;
            in[0].kick = mv.button == EButton::Kick;
            in[0].down = mv.dir == EDir::Down;
            in[0].move = int8_t(mv.dir == EDir::Forward ? 1 : (mv.dir == EDir::Back ? -1 : 0));
            result[k] = false;
            EventBuf ev{};
            for (int s = 0; s < mv.Total() + 12; ++s) {
                Step(m, in, ev);
                in[0] = Input{};
                for (int e = 0; e < ev.n; ++e)
                    if (ev.e[e].type == EEvent::Hit && ev.e[e].actor == 0) result[k] = true;
            }
        }
        const bool ok = result[0] && !result[1];
        if (!ok) ++failures;
        std::printf("reach %-16s range %4d: hit@%d=%s miss@%d=%s %s\n", mv.id, mv.range_mm, dists[0],
                    result[0] ? "yes" : "no", dists[1], result[1] ? "yes" : "no", ok ? "OK" : "FAIL");
    }
    std::printf("check-reach: %d/%d moves OK\n", kMoveCount - failures, kMoveCount);
    return failures ? 3 : 0;
}

void Usage() {
    std::fprintf(stderr,
                 "usage: karateka_sim [--matches N] [--bots a,b] [--seed S] [--script f.json] [--balance p,q]\n"
                 "                    [--json] [--require-all-hits] | --check-reach\n"
                 "  bots: easy|normal|hard; balance: damage percent per side (default 100,100)\n");
}

}  // namespace

int main(int argc, char** argv) {
    int matches = 1;
    uint32_t seed = 1;
    bool json = false, require_hits = false;
    std::string bot_names[2] = {"hard", "hard"};
    BotLevel levels[2] = {kBotHard, kBotHard};
    Rules rules = kHeroRules;
    std::vector<ScriptEntry> script;
    bool scripted[2] = {false, false};

    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        const bool has_val = i + 1 < argc;
        if (a == "--check-reach") return CheckReach();
        if (a == "--json") json = true;
        else if (a == "--require-all-hits") require_hits = true;
        else if (a == "--matches" && has_val) matches = std::atoi(argv[++i]);
        else if (a == "--seed" && has_val) seed = uint32_t(std::strtoul(argv[++i], nullptr, 10));
        else if (a == "--bots" && has_val) {
            if (!SplitPair(argv[++i], bot_names[0], bot_names[1]) || !ParseLevel(bot_names[0], levels[0]) ||
                !ParseLevel(bot_names[1], levels[1])) { Usage(); return 64; }
        } else if (a == "--balance" && has_val) {
            std::string p, q;
            if (!SplitPair(argv[++i], p, q)) { Usage(); return 64; }
            rules.damage_pct[0] = int16_t(std::atoi(p.c_str()));
            rules.damage_pct[1] = int16_t(std::atoi(q.c_str()));
        } else if (a == "--script" && has_val) {
            if (!LoadScript(argv[++i], script)) { std::fprintf(stderr, "bad script %s\n", argv[i]); return 64; }
            for (const ScriptEntry& e : script) scripted[e.side] = true;
        } else { Usage(); return 64; }
    }
    if (matches < 1) { Usage(); return 64; }

    int wins[2] = {0, 0}, draws = 0, violations = 0, hung = 0;
    long long total_frames = 0;
    MoveStats stats[kMoveCount];
    std::vector<uint32_t> hashes;

    for (int n = 0; n < matches; ++n) {
        const uint32_t ms = seed + uint32_t(n);
        Match m;
        Init(m, rules, ms);
        BotMemory mem[2];
        BotInit(mem[0], ms * 2654435761u + 1);
        BotInit(mem[1], ms * 2654435761u + 2);
        Input held[2] = {};
        size_t next = 0;
        uint32_t fight_start = 0;
        EPhase prev_phase = m.phase;
        EventBuf ev{};
        while (m.phase != EPhase::MatchEnd && m.frame < uint32_t(kMaxMatchFrames)) {
            if (m.phase == EPhase::Fight && prev_phase != EPhase::Fight) { fight_start = m.frame; next = 0; held[0] = held[1] = Input{}; }
            prev_phase = m.phase;
            Input in[2];
            for (int s = 0; s < 2; ++s) in[s] = BotThink(m, s, mem[s], levels[s]);
            if (m.phase == EPhase::Fight) {
                while (next < script.size() && script[next].frame <= m.frame - fight_start) {
                    held[script[next].side] = script[next].in;
                    ++next;
                }
            }
            for (int s = 0; s < 2; ++s) if (scripted[s]) in[s] = held[s];
            const bool was_first[2] = {m.f[0].state == EState::Attack && m.f[0].state_frame == 1,
                                       m.f[1].state == EState::Attack && m.f[1].state_frame == 1};
            Step(m, in, ev);
            for (int s = 0; s < 2; ++s)   // count each attack once, also across hitstop
                if (m.f[s].state == EState::Attack && m.f[s].state_frame == 1 && !was_first[s])
                    ++stats[m.f[s].move_id].used;
            for (int e = 0; e < ev.n; ++e) {
                const Event& x = ev.e[e];
                if (x.type == EEvent::Hit) ++stats[x.move_id].hit;
                else if (x.type == EEvent::Blocked) ++stats[x.move_id].blocked;
                else if (x.type == EEvent::Whiff) ++stats[x.move_id].whiff;
            }
        }
        if (m.phase != EPhase::MatchEnd) ++hung;
        violations += m.violations;
        total_frames += m.frame;
        if (m.winner == 2) ++draws; else ++wins[m.winner];
        hashes.push_back(Hash(m));
    }
    violations += hung;   // a match that does not end within 5 rounds is a violation

    int moves_hit = 0;
    for (const MoveStats& s : stats) moves_hit += s.hit > 0;
    if (json) {
        std::printf("{\"matches\": %d, \"bots\": [\"%s\", \"%s\"], \"seed\": %u, \"wins\": [%d, %d], \"draws\": %d,\n",
                    matches, bot_names[0].c_str(), bot_names[1].c_str(), seed, wins[0], wins[1], draws);
        std::printf(" \"avg_frames\": %.1f, \"violations\": %d, \"moves_hit\": %d, \"moves\": {\n",
                    double(total_frames) / matches, violations, moves_hit);
        for (int i = 0; i < kMoveCount; ++i)
            std::printf("  \"%s\": {\"used\": %d, \"hit\": %d, \"blocked\": %d, \"whiff\": %d}%s\n", kMoves[i].id,
                        stats[i].used, stats[i].hit, stats[i].blocked, stats[i].whiff, i + 1 < kMoveCount ? "," : "");
        std::printf(" },\n \"hashes\": [");
        for (size_t i = 0; i < hashes.size(); ++i) std::printf("%s\"%08x\"", i ? ", " : "", hashes[i]);
        std::printf("]}\n");
    } else {
        std::printf("matches %d (%s vs %s, seed %u): wins %d/%d, draws %d, avg %.0f frames, violations %d, moves hit %d/%d\n",
                    matches, bot_names[0].c_str(), bot_names[1].c_str(), seed, wins[0], wins[1], draws,
                    double(total_frames) / matches, violations, moves_hit, kMoveCount);
        for (int i = 0; i < kMoveCount; ++i)
            std::printf("  %-16s used %5d hit %5d blocked %5d whiff %5d\n", kMoves[i].id, stats[i].used,
                        stats[i].hit, stats[i].blocked, stats[i].whiff);
    }
    if (violations) { std::fprintf(stderr, "karateka_sim: %d invariant violations\n", violations); return 1; }
    if (require_hits && moves_hit < kMoveCount) {
        std::fprintf(stderr, "karateka_sim: only %d/%d moves hit\n", moves_hit, kMoveCount);
        return 2;
    }
    return 0;
}
