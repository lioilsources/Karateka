#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Combat/Sim/Types.h"
#include "FighterActor.generated.h"

class UStaticMeshComponent;
class USkeletalMeshComponent;
class UAnimSequence;
class UMaterialInstanceDynamic;

// Visual of one ksim::Fighter on the fight line. The simulation drives it; the actor has no logic of its own.
// M2: the SK_Hero mesh (when imported) replaces the box body. A move with a clip AS_Hero_<Move> shows the clip at
// time (state_frame - 1) / 60 (AnimationSingleNode, paused, pose refreshed in ShowState); every other state holds
// the guard pose (frame 0 of any clip). Moves without a clip keep the M1 limb box, block keeps the shield box.
UCLASS()
class KARATEKA_API AFighterActor : public AActor
{
	GENERATED_BODY()

public:
	AFighterActor();
	void SetColor(const FLinearColor& InColor);
	// Called every game tick with the current simulation state.
	void ShowState(const ksim::Fighter& F);
	void OnSimEvent(const ksim::Event& E, int32 Side);
	// Height (cm above the floor) at which the move strikes: the striking bone in the shown pose, kept inside the hitbox.
	double StrikeZ(uint8 MoveId) const;
	// Head and both feet in world space, for the occlusion check of the camera.
	TArray<FVector, TInlineAllocator<3>> VisibilityPoints() const;

private:
	void ShowMesh(const ksim::Fighter& F, bool bDown);
	// Light around the striking hand of mega_sword with a short trail of its last positions.
	void ShowHandLight(const ksim::Fighter& F);
	void LogCheck(const ksim::Fighter& F, const TCHAR* Tag);

	UPROPERTY() TObjectPtr<USkeletalMeshComponent> Mesh;
	UPROPERTY() TArray<TObjectPtr<UAnimSequence>> Clips;   // per move id, may be null
	UPROPERTY() TObjectPtr<UAnimSequence> GuardClip;
	bool bChecked = false;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Limb;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> BodyMat;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> LimbMat;
	static constexpr int32 TrailQuads = 28;   // dense enough to read as one streak in a fast cut
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Glow;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> GlowMat;
	TArray<FVector> HandPath;    // hand per state_frame of the current mega_sword, relative to the actor
	FLinearColor Color = FLinearColor::White;
	int32 FlashTicks = 0;
};
