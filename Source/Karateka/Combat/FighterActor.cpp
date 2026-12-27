#include "Combat/FighterActor.h"

#include "Combat/Sim/MoveTable.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
constexpr double MmToCm = 0.1;
constexpr double BodyDepth = 50.0;
constexpr double LimbThick = 12.0;
const FLinearColor LimbIdle(0.55f, 0.55f, 0.5f);
const FLinearColor LimbActive(1.0f, 0.85f, 0.0f);
const FLinearColor LimbBlock(0.9f, 0.9f, 0.9f);

// Box of the engine cube (100 cm, centred) between x0..x1, z0..z1 in cm of the fighter, facing +X.
void PlaceBox(UStaticMeshComponent* C, double X0, double X1, double Z0, double Z1, double Depth, int8 Facing)
{
	const double Cx = 0.5 * (X0 + X1) * Facing;
	C->SetRelativeLocation(FVector(Cx, 0.0, 0.5 * (Z0 + Z1)));
	C->SetRelativeScale3D(FVector(FMath::Max(1.0, X1 - X0), Depth, FMath::Max(1.0, Z1 - Z0)) / 100.0);
}
} // namespace

AFighterActor::AFighterActor()
{
	PrimaryActorTick.bCanEverTick = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);
	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Limb = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Limb"));
	for (UStaticMeshComponent* C : {Body.Get(), Limb.Get()})
	{
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (Cube.Succeeded())
	{
		Body->SetStaticMesh(Cube.Object);
		Limb->SetStaticMesh(Cube.Object);
	}
}

void AFighterActor::SetColor(const FLinearColor& InColor)
{
	Color = InColor;
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (!Base)
	{
		return;
	}
	BodyMat = UMaterialInstanceDynamic::Create(Base, this);
	LimbMat = UMaterialInstanceDynamic::Create(Base, this);
	BodyMat->SetVectorParameterValue(TEXT("Color"), Color);
	LimbMat->SetVectorParameterValue(TEXT("Color"), LimbIdle);
	Body->SetMaterial(0, BodyMat);
	Limb->SetMaterial(0, LimbMat);
}

void AFighterActor::OnSimEvent(const ksim::Event& E, int32 Side)
{
	// Flash the fighter that was hit (the opponent of the actor of the event).
	if ((E.type == ksim::EEvent::Hit || E.type == ksim::EEvent::Knockdown) && E.actor != Side)
	{
		FlashTicks = 8;
	}
}

void AFighterActor::ShowState(const ksim::Fighter& F)
{
	using ksim::EState;
	SetActorLocation(FVector(F.x_mm * MmToCm, 0.0, 0.0));

	const bool bCrouch = F.state == EState::Crouch || F.state == EState::BlockLow || F.state == EState::GetUp
		|| (F.state == EState::BlockStun && F.block_low);
	const bool bDown = F.state == EState::Knockdown || F.state == EState::KO;
	if (bDown)
	{
		PlaceBox(Body, -87.5, 87.5, 0.0, 40.0, BodyDepth, F.facing);
	}
	else
	{
		PlaceBox(Body, -25.0, 25.0, 0.0, bCrouch ? 115.0 : 175.0, BodyDepth, F.facing);
	}

	bool bLimb = false;
	FLinearColor LimbColor = LimbIdle;
	if (F.state == EState::Attack && F.move_id < ksim::kMoveCount)
	{
		const ksim::MoveDef& Mv = ksim::kMoves[F.move_id];
		const int32 T = F.state_frame;
		// Extend through startup, full length while active, retract during recovery.
		double Alpha = 1.0;
		if (T <= Mv.startup)
		{
			Alpha = double(T) / FMath::Max(1, int32(Mv.startup));
		}
		else if (T > Mv.startup + Mv.active)
		{
			Alpha = 1.0 - double(T - Mv.startup - Mv.active) / FMath::Max(1, int32(Mv.recovery));
		}
		const bool bActive = T > Mv.startup && T <= Mv.startup + Mv.active;
		const double Zc = 0.5 * (Mv.hb_z0 + Mv.hb_z1) * MmToCm;
		const double X1 = FMath::Lerp(25.0, Mv.hb_x1 * MmToCm, FMath::Clamp(Alpha, 0.0, 1.0));
		PlaceBox(Limb, 20.0, FMath::Max(26.0, X1), Zc - LimbThick * 0.5, Zc + LimbThick * 0.5, LimbThick, F.facing);
		LimbColor = bActive ? LimbActive : LimbIdle;
		bLimb = true;
	}
	else if (F.state == EState::BlockHigh || F.state == EState::BlockLow || F.state == EState::BlockStun)
	{
		const bool bLow = F.state == EState::BlockLow || F.block_low;
		PlaceBox(Limb, 26.0, 36.0, bLow ? 10.0 : 90.0, bLow ? 105.0 : 170.0, 40.0, F.facing);
		LimbColor = LimbBlock;
		bLimb = true;
	}
	Limb->SetVisibility(bLimb);
	if (LimbMat && bLimb)
	{
		LimbMat->SetVectorParameterValue(TEXT("Color"), LimbColor);
	}
	if (BodyMat)
	{
		const bool bFlash = FlashTicks > 0 || F.state == EState::HitStun;
		BodyMat->SetVectorParameterValue(TEXT("Color"), bFlash ? FMath::Lerp(Color, FLinearColor::White, 0.45f) : Color);
	}
	FlashTicks = FMath::Max(0, FlashTicks - 1);
}
