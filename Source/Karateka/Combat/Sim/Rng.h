// Deterministic xorshift32 generator.
#pragma once
#include <cstdint>

namespace ksim {

struct Rng {
    uint32_t s;
    void Seed(uint32_t seed) { s = seed ? seed : 0x9E3779B9u; }
    uint32_t Next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    uint32_t Range(uint32_t n) { return n ? Next() % n : 0; }   // 0..n-1
    bool Chance(uint32_t pct) { return Range(100) < pct; }
};

}  // namespace ksim
