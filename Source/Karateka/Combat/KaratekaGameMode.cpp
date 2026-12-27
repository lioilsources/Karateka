#include "Combat/KaratekaGameMode.h"

#include "Combat/FightDirector.h"
#include "Dev/DebugHud.h"

#include "Karateka.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpectatorPawn.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

AKaratekaGameMode::AKaratekaGameMode()
{
	DefaultPawnClass = ASpectatorPawn::StaticClass();
	HUDClass = ADebugHud::StaticClass();
}

void AKaratekaGameMode::StartPlay()
{
	Super::StartPlay();

	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (!Plane)
	{
		UE_LOG(LogKarateka, Error, TEXT("Basic shapes missing"));
		return;
	}

	UWorld* World = GetWorld();
	SpawnShape(Plane, FVector::ZeroVector, FVector(30.0, 30.0, 1.0), FLinearColor(0.35f, 0.35f, 0.33f));

	// -RefCube: a 180 cm tall, 20 cm wide reference post behind the left fighter (import scale check, M2).
	if (FParse::Param(FCommandLine::Get(), TEXT("RefCube")))
	{
		if (UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")))
		{
			SpawnShape(Cube, FVector(-150.0, -60.0, 90.0), FVector(0.2, 0.2, 1.8), FLinearColor(0.9f, 0.6f, 0.1f));
		}
	}

	// Sun from behind the camera so the faces it sees are lit, plus a flat sky fill.
	ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector(0, 0, 500), FRotator(-40.0, -70.0, 0.0));
	if (Sun)
	{
		Sun->GetLightComponent()->SetMobility(EComponentMobility::Movable);
		Sun->GetLightComponent()->SetIntensity(6.0f);
	}
	ASkyLight* Sky = World->SpawnActor<ASkyLight>(FVector(0, 0, 400), FRotator::ZeroRotator);
	if (Sky)
	{
		USkyLightComponent* SkyComp = Sky->GetLightComponent();
		SkyComp->SetMobility(EComponentMobility::Movable);
		SkyComp->bLowerHemisphereIsBlack = false;
		SkyComp->SetLowerHemisphereColor(FLinearColor(0.5f, 0.5f, 0.5f));
		SkyComp->SetIntensity(1.0f);
		SkyComp->RecaptureSky();
	}

	// Side view of the fight line from +Y, so world +X is screen right (side 0, blue, starts left).
	// AFightDirector moves it after the fighters every tick.
	ACameraActor* Camera = World->SpawnActor<ACameraActor>(FVector(0.0, 650.0, 110.0), FRotator(0.0, -90.0, 0.0));
	if (Camera)
	{
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get())
			{
				PC->bAutoManageActiveCameraTarget = false;
				PC->SetViewTarget(Camera);
			}
		}
	}
	// The fight: simulation, fighter boxes (spawned by the director) and camera follow.
	if (AFightDirector* Director = World->SpawnActor<AFightDirector>())
	{
		Director->SetCamera(Camera);
	}
	UE_LOG(LogKarateka, Display, TEXT("KARATEKA SCENE READY"));
}

AStaticMeshActor* AKaratekaGameMode::SpawnShape(UStaticMesh* Mesh, const FVector& Location, const FVector& Scale, const FLinearColor& Color)
{
	AStaticMeshActor* Actor = GetWorld()->SpawnActor<AStaticMeshActor>(Location, FRotator::ZeroRotator);
	if (!Actor)
	{
		return nullptr;
	}
	UStaticMeshComponent* Comp = Actor->GetStaticMeshComponent();
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetStaticMesh(Mesh);
	Actor->SetActorScale3D(Scale);
	if (UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial")))
	{
		UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Actor);
		Mid->SetVectorParameterValue(TEXT("Color"), Color);
		Comp->SetMaterial(0, Mid);
	}
	return Actor;
}
