#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "KaratekaGameMode.generated.h"

// Builds the whole scene at run time in the empty map L_Arena: arena (Data/arenas/dojo.json), camera and the AFightDirector (fight and fighters).
UCLASS()
class KARATEKA_API AKaratekaGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AKaratekaGameMode();
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void StartPlay() override;
};
