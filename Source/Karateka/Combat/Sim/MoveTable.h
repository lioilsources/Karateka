// Move definitions. Data lives in Data/moves/*.json, table in MoveTable.gen.h.
#pragma once
#include <cstdint>
#include "Types.h"

namespace ksim {

struct MoveDef {
    const char* id;
    EButton button;
    EDir dir;
    ELevel level;
    uint8_t startup, active, recovery;
    int16_t damage;
    uint8_t hitstun, blockstun;
    bool knockdown;
    int16_t pushback_mm, range_mm, min_range_mm;
    int16_t hb_x0, hb_x1, hb_z0, hb_z1;   // hitbox relative to fighter, facing +X
    const int16_t* advance;               // root advance per frame (mm), may be null
    uint8_t advance_n;
    constexpr uint16_t Total() const { return uint16_t(startup + active + recovery); }
};

}  // namespace ksim

#include "MoveTable.gen.h"

namespace ksim {
inline int FindMove(EButton b, EDir d) {
    for (int i = 0; i < kMoveCount; ++i)
        if (kMoves[i].button == b && kMoves[i].dir == d) return i;
    return -1;
}
}  // namespace ksim
