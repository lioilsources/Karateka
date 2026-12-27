#include "Combat/KaratekaGameMode.h"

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

namespace
{
// Fighter box 50x50x175 cm; the engine cube is 100 cm. Centres 2 m apart on the fight line (X).
const FVector BoxScale(0.5, 0.5, 1.75);
constexpr double BoxHalfGap = 100.0;
} // namespace

AKaratekaGameMode::AKaratekaGameMode()
{
	DefaultPawnClass = ASpectatorPawn::StaticClass();
}

void AKaratekaGameMode::StartPlay()
{
	Super::StartPlay();

	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Plane = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (!Cube || !Plane)
	{
		UE_LOG(LogKarateka, Error, TEXT("Basic shapes missing"));
		return;
	}

	UWorld* World = GetWorld();
	SpawnShape(Plane, FVector::ZeroVector, FVector(30.0, 30.0, 1.0), FLinearColor(0.35f, 0.35f, 0.33f));
	SpawnShape(Cube, FVector(-BoxHalfGap, 0.0, 87.5), BoxScale, FLinearColor(0.02f, 0.08f, 0.9f));
	SpawnShape(Cube, FVector(BoxHalfGap, 0.0, 87.5), BoxScale, FLinearColor(0.9f, 0.03f, 0.02f));

	// Sun from behind the camera so the faces it sees are lit, plus a flat sky fill.
	ADirectionalLight* Sun = World->SpawnActor<ADirectionalLight>(FVector(0, 0, 500), FRotator(-40.0, 70.0, 0.0));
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

	// Side view of the fight line.
	ACameraActor* Camera = World->SpawnActor<ACameraActor>(FVector(0.0, -650.0, 160.0), FRotator(-5.0, 90.0, 0.0));
	if (Camera)
	{
		Camera->GetCameraComponent()->bConstrainAspectRatio = false;
		Camera->GetCameraComponent()->SetFieldOfView(60.0f);
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APlayerController* PC = It->Get())
			{
				PC->bAutoManageActiveCameraTarget = false;
				PC->SetViewTarget(Camera);
			}
		}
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
