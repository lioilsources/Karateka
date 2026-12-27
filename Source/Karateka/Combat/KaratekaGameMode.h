#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "KaratekaGameMode.generated.h"

class AStaticMeshActor;
class UStaticMesh;

// Builds the whole scene at run time in the empty map L_Arena: floor, lights, camera and the AFightDirector (fight and fighters).
UCLASS()
class KARATEKA_API AKaratekaGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AKaratekaGameMode();
	virtual void StartPlay() override;

private:
	AStaticMeshActor* SpawnShape(UStaticMesh* Mesh, const FVector& Location, const FVector& Scale, const FLinearColor& Color);
};
