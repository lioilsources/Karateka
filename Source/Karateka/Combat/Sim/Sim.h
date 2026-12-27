// Fight simulation: fixed 60 Hz step, integer mm and frames, deterministic.
#pragma once
#include <cstdint>
#include "Types.h"

namespace ksim {

constexpr int kFps = 60;
constexpr int kArenaMm = 6000;
constexpr int kMinSpacingMm = 500;
constexpr int kMaxSpacingMm = 5000;
constexpr int kStartGapMm = 2000;
constexpr int kIntroFrames = 90;
constexpr int kRoundFrames = 3600;
constexpr int kRoundEndFrames = 120;
constexpr int kKoDelayFrames = 40;
constexpr int kKnockdownFrames = 50;
constexpr int kGetUpFrames = 24;
constexpr int kInputMemoryFrames = 6;
constexpr int kMaxRounds = 5;
constexpr int kWinsToMatch = 2;
// Upper bound of a whole match in frames (used by drivers to detect a hang).
constexpr int kMaxMatchFrames = kMaxRounds * (kIntroFrames + kRoundFrames + kKoDelayFrames + kRoundEndFrames + 64);

void     Init(Match&, const Rules&, uint32_t seed);
void     ResetRound(Match&);
void     Step(Match&, const Input in[2], EventBuf& out);   // clears out first
uint32_t Hash(const Match&);
uint16_t StateCap(const Fighter&);

}  // namespace ksim
