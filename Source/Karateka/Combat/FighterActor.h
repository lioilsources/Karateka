#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Combat/Sim/Types.h"
#include "FighterActor.generated.h"

class UStaticMeshComponent;
class UMaterialInstanceDynamic;

// Visual of one ksim::Fighter on the fight line. M1: a box body and a limb box (attack, block).
// The simulation drives it; the actor has no logic of its own.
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

private:
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Body;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Limb;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> BodyMat;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> LimbMat;
	FLinearColor Color = FLinearColor::White;
	int32 FlashTicks = 0;
};
