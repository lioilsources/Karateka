#include "Combat/KaratekaGameMode.h"

#include "Arena/ArenaBuilder.h"
#include "Camera/FightCamera.h"
#include "Combat/FightDirector.h"
#include "Dev/DebugHud.h"
#include "Karateka.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpectatorPawn.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

AKaratekaGameMode::AKaratekaGameMode()
{
	DefaultPawnClass = ASpectatorPawn::StaticClass();
	HUDClass = nullptr;   // the game UI is Slate (UI/SFightUi)
}

void AKaratekaGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);
	if (FParse::Param(FCommandLine::Get(), TEXT("DebugHud")))
	{
		HUDClass = ADebugHud::StaticClass();
	}
}

void AKaratekaGameMode::StartPlay()
{
	Super::StartPlay();
	UWorld* World = GetWorld();
	FString Arena = TEXT("dojo");
	FParse::Value(FCommandLine::Get(), TEXT("-Arena="), Arena);
	ArenaBuilder::Build(World, Arena);

	// -RefCube: a 180 cm tall, 20 cm wide reference post behind the left fighter (import scale check, M2).
	if (FParse::Param(FCommandLine::Get(), TEXT("RefCube")))
	{
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		if (AStaticMeshActor* Post = Cube ? World->SpawnActor<AStaticMeshActor>(FVector(-150.0, -60.0, 90.0), FRotator::ZeroRotator) : nullptr)
		{
			Post->GetStaticMeshComponent()->SetMobility(EComponentMobility::Movable);
			Post->GetStaticMeshComponent()->SetStaticMesh(Cube);
			Post->GetStaticMeshComponent()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Post->SetActorScale3D(FVector(0.2, 0.2, 1.8));
		}
	}

	// Side view of the fight line from +Y, so world +X is screen right (side 0 starts left).
	AFightCamera* Camera = World->SpawnActor<AFightCamera>(FVector(0.0, 650.0, 110.0), FRotator(0.0, -90.0, 0.0));
	for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); Camera && It; ++It)
	{
		if (APlayerController* PC = It->Get())
		{
			PC->bAutoManageActiveCameraTarget = false;
			PC->SetViewTarget(Camera);
		}
	}
	if (AFightDirector* Director = World->SpawnActor<AFightDirector>())
	{
		Director->SetCamera(Camera);
	}
	UE_LOG(LogKarateka, Display, TEXT("KARATEKA SCENE READY"));
}
