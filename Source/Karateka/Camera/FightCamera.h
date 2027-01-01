#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "Combat/Sim/Types.h"
#include "FightCamera.generated.h"

class AFighterActor;

// Side view of the fight line (docs/IMPLEMENTATION.md, Kamera). The world stands still, the camera glides after the middle
// of the fighters. After the match it moves to the winner: whole body, 45 degrees from the front.
UCLASS()
class KARATEKA_API AFightCamera : public ACameraActor
{
	GENERATED_BODY()

public:
	AFightCamera(const FObjectInitializer& Init);
	void Update(const ksim::Match& M, float DeltaSeconds, bool bSnap);
	// True when something stands between the camera and the head or a foot of the fighter.
	bool IsOccluded(const AFighterActor& Fighter) const;
};
