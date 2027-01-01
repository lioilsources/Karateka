#include "Arena/ArenaBuilder.h"

#include "Karateka.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/DirectionalLight.h"
#include "Engine/SkyLight.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
// Props closer to the fight line than this could cover a fighter in the winner shot.
constexpr double MaxPropY = -120.0;

double Num(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, double Default)
{
	double V = Default;
	return O.IsValid() && O->TryGetNumberField(Key, V) ? V : Default;
}

TSharedPtr<FJsonObject> Obj(const TSharedPtr<FJsonObject>& O, const TCHAR* Key)
{
	const TSharedPtr<FJsonObject>* Out = nullptr;
	return O->TryGetObjectField(Key, Out) ? *Out : MakeShared<FJsonObject>();
}

FVector Vec(const TSharedPtr<FJsonObject>& O, const TCHAR* Key, const FVector& Default)
{
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (!O->TryGetArrayField(Key, A) || A->Num() < 2)
	{
		return Default;
	}
	return FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), A->Num() > 2 ? (*A)[2]->AsNumber() : 0.0);
}

template <class T>
T* Load(const FString& Path)
{
	return LoadObject<T>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
}

AStaticMeshActor* SpawnMesh(UWorld* World, UStaticMesh* Mesh, const FTransform& At, bool bBlocksView)
{
	AStaticMeshActor* Actor = World->SpawnActor<AStaticMeshActor>(At.GetLocation(), At.Rotator());
	if (!Actor)
	{
		return nullptr;
	}
	UStaticMeshComponent* Comp = Actor->GetStaticMeshComponent();
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetStaticMesh(Mesh);
	Actor->SetActorScale3D(At.GetScale3D());
	Comp->SetCollisionEnabled(bBlocksView ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	Comp->SetCollisionResponseToAllChannels(ECR_Ignore);
	Comp->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	return Actor;
}

void Paint(AStaticMeshActor* Actor, const FString& MaterialPath, const FLinearColor& Fallback, TFunctionRef<void(UMaterialInstanceDynamic&)> Setup)
{
	UMaterialInterface* Base = Load<UMaterialInterface>(MaterialPath);
	const bool bFallback = !Base;
	if (bFallback)
	{
		Base = Load<UMaterialInterface>(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	}
	if (!Actor || !Base)
	{
		return;
	}
	UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Actor);
	if (bFallback)
	{
		Mid->SetVectorParameterValue(TEXT("Color"), Fallback);
	}
	else
	{
		Setup(*Mid);
	}
	Actor->GetStaticMeshComponent()->SetMaterial(0, Mid);
}

void SpawnLight(UWorld* World, const TSharedPtr<FJsonObject>& L, bool bKey)
{
	ADirectionalLight* Light = World->SpawnActor<ADirectionalLight>(FVector(0, 0, 500), FRotator(Num(L, TEXT("pitch"), -40.0), Num(L, TEXT("yaw"), -70.0), 0.0));
	if (!Light)
	{
		return;
	}
	const FVector C = Vec(L, TEXT("color"), FVector::OneVector);
	Light->GetLightComponent()->SetMobility(EComponentMobility::Movable);
	Light->GetLightComponent()->SetIntensity(float(Num(L, TEXT("intensity"), 6.0)));
	Light->GetLightComponent()->SetLightColor(FLinearColor(C.X, C.Y, C.Z));
	Light->GetLightComponent()->SetCastShadows(bKey);
	// Translucent effects take one directional light only; without a priority the engine prints a warning on screen.
	if (UDirectionalLightComponent* Dir = Cast<UDirectionalLightComponent>(Light->GetLightComponent()))
	{
		Dir->SetForwardShadingPriority(bKey ? 1 : 0);
	}
}
} // namespace

bool ArenaBuilder::Build(UWorld* World, const FString& Name)
{
	const FString File = FPaths::ProjectDir() / TEXT("Data/arenas") / Name + TEXT(".json");
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *File) || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
	{
		UE_LOG(LogKarateka, Error, TEXT("ARENA cannot read %s"), *File);
		return false;
	}
	UStaticMesh* Plane = Load<UStaticMesh>(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (!Plane)
	{
		UE_LOG(LogKarateka, Error, TEXT("ARENA basic shapes missing"));
		return false;
	}
	const FString Assets = Root->GetStringField(TEXT("assets"));

	const TSharedPtr<FJsonObject> Floor = Obj(Root, TEXT("floor"));
	const FVector Size = Vec(Floor, TEXT("size_cm"), FVector(3000, 3000, 0));
	AStaticMeshActor* FloorActor = SpawnMesh(World, Plane, FTransform(FQuat::Identity, FVector::ZeroVector, FVector(Size.X / 100.0, Size.Y / 100.0, 1.0)), false);
	const double Tile = FMath::Max(1.0, Num(Floor, TEXT("tile_cm"), 200.0));
	Paint(FloorActor, Assets / TEXT("M_DojoFloor.M_DojoFloor"), FLinearColor(0.35f, 0.35f, 0.33f), [&](UMaterialInstanceDynamic& M)
	{
		M.SetScalarParameterValue(TEXT("TileU"), float(Size.X / Tile));
		M.SetScalarParameterValue(TEXT("TileV"), float(Size.Y / Tile));
	});

	// The picture repeats mirrored to both sides of the centre; its painted floor line sits on the real floor and the
	// part below it is hidden under the floor plane, which ends at the backdrop.
	const TSharedPtr<FJsonObject> Back = Obj(Root, TEXT("backdrop"));
	const double BackY = Num(Back, TEXT("y_cm"), -450.0), BackW = Num(Back, TEXT("width_cm"), 3600.0), ImgW = Num(Back, TEXT("image_width_cm"), 1200.0);
	const double ImgH = ImgW / FMath::Max(0.1, Num(Back, TEXT("image_aspect"), 1.79));
	const double Zc = ImgH * (0.5 - Num(Back, TEXT("floor_line"), 0.2));
	// Plane X -> world -X (screen left to right seen from +Y), plane Y -> down, normal +Z -> +Y towards the camera.
	const FRotator Facing = FRotationMatrix::MakeFromXZ(-FVector::XAxisVector, FVector::YAxisVector).Rotator();
	AStaticMeshActor* BackActor = SpawnMesh(World, Plane, FTransform(Facing, FVector(0, BackY, Zc), FVector(BackW / 100.0, ImgH / 100.0, 1.0)), true);
	Paint(BackActor, Assets / TEXT("M_DojoBackdrop.M_DojoBackdrop"), FLinearColor(0.08f, 0.07f, 0.06f), [&](UMaterialInstanceDynamic& M)
	{
		M.SetScalarParameterValue(TEXT("TileU"), float(BackW / ImgW));
		M.SetScalarParameterValue(TEXT("Brightness"), float(Num(Back, TEXT("brightness"), 1.0)));
	});
	if (BackActor)
	{
		BackActor->GetStaticMeshComponent()->SetCastShadow(false);
	}

	SpawnLight(World, Obj(Root, TEXT("key_light")), true);
	SpawnLight(World, Obj(Root, TEXT("rim_light")), false);
	if (ASkyLight* Sky = World->SpawnActor<ASkyLight>(FVector(0, 0, 400), FRotator::ZeroRotator))
	{
		USkyLightComponent* Comp = Sky->GetLightComponent();
		Comp->SetMobility(EComponentMobility::Movable);
		Comp->bLowerHemisphereIsBlack = false;
		Comp->SetLowerHemisphereColor(FLinearColor(0.5f, 0.5f, 0.5f));
		Comp->SetIntensity(float(Num(Root, TEXT("sky_intensity"), 1.0)));
		Comp->RecaptureSky();
	}

	int32 Props = 0;
	const TArray<TSharedPtr<FJsonValue>>* List = nullptr;
	if (Root->TryGetArrayField(TEXT("props"), List))
	{
		for (const TSharedPtr<FJsonValue>& V : *List)
		{
			const TSharedPtr<FJsonObject> P = V->AsObject();
			const FString MeshName = P->GetStringField(TEXT("mesh"));
			const FVector At = Vec(P, TEXT("at_cm"), FVector(0, -300, 0));
			if (At.Y > MaxPropY)
			{
				UE_LOG(LogKarateka, Error, TEXT("ARENA prop %s at y=%.0f is too close to the fight line (max %.0f), skipped"), *MeshName, At.Y, MaxPropY);
				continue;
			}
			UStaticMesh* Mesh = Load<UStaticMesh>(FString::Printf(TEXT("%s/%s.%s"), *Assets, *MeshName, *MeshName));
			if (!Mesh)
			{
				UE_LOG(LogKarateka, Warning, TEXT("ARENA prop %s missing"), *MeshName);
				continue;
			}
			// Scale to the wanted height and put the lowest point on the floor.
			const FBox B = Mesh->GetBoundingBox();
			const double S = Num(P, TEXT("height_cm"), 100.0) / FMath::Max(1.0, B.GetSize().Z);
			SpawnMesh(World, Mesh, FTransform(FRotator(0, Num(P, TEXT("yaw"), 0.0), 0), At - FVector(0, 0, B.Min.Z * S), FVector(S)), true);
			++Props;
		}
	}
	UE_LOG(LogKarateka, Display, TEXT("ARENA %s props=%d"), *Name, Props);
	return true;
}
