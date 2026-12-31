#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "HitEffect.generated.h"

class UMaterialInstanceDynamic;
class UStaticMeshComponent;

// One camera-facing square with M_HitEffect (tools/ue/make_fx.py), shown where a strike lands. Reused for every
// strike of one side. Age is counted in sim steps, so the picture is the same at any frame rate and runs during hitstop.
// At most SizeCm wide and LifeSteps long, so it never hides who was hit (docs/IMPLEMENTATION.md, M3).
UCLASS()
class KARATEKA_API AHitEffect : public AActor
{
	GENERATED_BODY()

public:
	static constexpr double SizeCm = 40.0;
	static constexpr int32 LifeSteps = 8;

	AHitEffect();
	virtual void BeginPlay() override;
	void Play(const FVector& Location, bool bBlocked, int64 Step);
	void ShowStep(int64 Step);

private:
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Quad;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Mat;
	int64 StartStep = -1;
	double Scale = 1.0;
};
