#pragma once

#include "CoreMinimal.h"

class UWorld;

// Builds the arena from Data/arenas/<name>.json at run time: floor, backdrop picture, lights and props.
// Everything but the floor stands behind the fight line and blocks the Visibility channel, so AFightCamera can
// count frames in which something hides a fighter. Missing assets fall back to plain grey shapes.
namespace ArenaBuilder
{
bool Build(UWorld* World, const FString& Name);
}
