#include "Combat/HitEffect.h"

#include "Karateka.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
const TCHAR* EffectMaterial = TEXT("/Game/Karateka/Effects/M_HitEffect.M_HitEffect");
const FLinearColor HitColor(1.0f, 0.22f, 0.02f);
const FLinearColor BlockColor(0.05f, 0.35f, 1.0f);
constexpr double BlockScale = 0.7;   // a blocked strike reads as the smaller one
constexpr double StartScale = 0.55;  // grows to full size over its life
} // namespace

AHitEffect::AHitEffect()
{
	PrimaryActorTick.bCanEverTick = false;
	Quad = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Quad"));
	RootComponent = Quad;
	Quad->SetMobility(EComponentMobility::Movable);
	Quad->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Quad->SetCastShadow(false);
	Quad->SetVisibility(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	if (Plane.Succeeded())
	{
		Quad->SetStaticMesh(Plane.Object);
	}
}

void AHitEffect::BeginPlay()
{
	Super::BeginPlay();
	// Loaded here so the first hit does not load an asset. The effect still appears one frame after contact (seen in
	// review shots, cause unknown); hitstop holds the pose for 6 frames, so it does not show in play.
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, EffectMaterial, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (!Base)
	{
		UE_LOG(LogKarateka, Warning, TEXT("HITFX no material, run tools/ue/ue.sh fx"));
		return;
	}
	Mat = UMaterialInstanceDynamic::Create(Base, this);
	Quad->SetMaterial(0, Mat);
}

void AHitEffect::Play(const FVector& Location, bool bBlocked, int64 Step)
{
	if (!Mat)
	{
		return;
	}
	Mat->SetVectorParameterValue(TEXT("Color"), bBlocked ? BlockColor : HitColor);
	Scale = bBlocked ? BlockScale : 1.0;
	StartStep = Step;
	// The camera looks along -Y: turn the plane's normal (+Z) to +Y.
	SetActorLocationAndRotation(Location, FRotationMatrix::MakeFromZ(FVector::YAxisVector).Rotator());
}

void AHitEffect::ShowStep(int64 Step)
{
	const int64 Age = Step - StartStep;
	const bool bShow = StartStep >= 0 && Age >= 0 && Age < LifeSteps;
	Quad->SetVisibility(bShow);
	if (!bShow)
	{
		return;
	}
	const double T = double(Age) / (LifeSteps - 1);
	Mat->SetScalarParameterValue(TEXT("Age"), float(T));
	SetActorScale3D(FVector(Scale * FMath::Lerp(StartScale, 1.0, FMath::Sqrt(T)) * SizeCm / 100.0));
}
