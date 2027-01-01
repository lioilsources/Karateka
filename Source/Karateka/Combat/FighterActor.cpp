#include "Combat/FighterActor.h"

#include "Combat/Sim/MoveTable.h"
#include "Karateka.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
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
const TCHAR* HeroMesh = TEXT("/Game/Karateka/Characters/Hero/SK_Hero.SK_Hero");
constexpr double SimFps = 60.0;
// Light of the mega_sword hand: comes up during the wind-up, trails the cut, fades in the recovery.
const FLinearColor GlowColor(0.03f, 0.3f, 1.0f);
constexpr double GlowHeadCm = 62.0;
constexpr double GlowTailCm = 30.0;
constexpr double TrailFrames = 5.0;
constexpr int32 GlowFadeFrames = 8;

const TCHAR* StrikeBone(const ksim::MoveDef& Mv)
{
	return Mv.button == ksim::EButton::Punch ? TEXT("hand_r") : TEXT("foot_r");
}

// "front_kick" -> "FrontKick"
FString Camel(const char* Id)
{
	FString Out;
	bool bUp = true;
	for (const char* C = Id; *C; ++C)
	{
		if (*C == '_') { bUp = true; continue; }
		Out.AppendChar(bUp ? FChar::ToUpper(TCHAR(*C)) : TCHAR(*C));
		bUp = false;
	}
	return Out;
}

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
	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
	Mesh->SetVisibility(false);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Plane(TEXT("/Engine/BasicShapes/Plane.Plane"));
	for (int32 K = 0; K < TrailQuads; ++K)
	{
		UStaticMeshComponent* Q = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Glow%d"), K));
		Q->SetupAttachment(RootComponent);
		Q->SetMobility(EComponentMobility::Movable);
		Q->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Q->SetCastShadow(false);
		Q->SetVisibility(false);
		Q->SetRelativeRotation(FRotationMatrix::MakeFromZ(FVector::YAxisVector).Rotator());   // faces the side camera
		if (Plane.Succeeded())
		{
			Q->SetStaticMesh(Plane.Object);
		}
		Glow.Add(Q);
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
	if (UMaterialInterface* Light = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Karateka/Effects/M_Glow.M_Glow"), nullptr, LOAD_NoWarn | LOAD_Quiet))
	{
		for (UStaticMeshComponent* Q : Glow)
		{
			UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Light, this);
			M->SetVectorParameterValue(TEXT("Color"), GlowColor);
			Q->SetMaterial(0, M);
			GlowMat.Add(M);
		}
	}
}

void AFighterActor::OnSimEvent(const ksim::Event& E, int32 Side)
{
	// Flash the fighter that was hit (the opponent of the actor of the event).
	if ((E.type == ksim::EEvent::Hit || E.type == ksim::EEvent::Knockdown) && E.actor != Side)
	{
		FlashTicks = 8;
	}
}

TArray<FVector, TInlineAllocator<3>> AFighterActor::VisibilityPoints() const
{
	if (Mesh->GetSkeletalMeshAsset() && Mesh->IsVisible())
	{
		return {Mesh->GetBoneLocation(TEXT("head")), Mesh->GetBoneLocation(TEXT("foot_l")), Mesh->GetBoneLocation(TEXT("foot_r"))};
	}
	return {GetActorLocation() + FVector(0, 0, 20.0)};
}

double AFighterActor::StrikeZ(uint8 MoveId) const
{
	const ksim::MoveDef& Mv = ksim::kMoves[MoveId];
	const double Z0 = Mv.hb_z0 * MmToCm, Z1 = Mv.hb_z1 * MmToCm;
	if (!Mesh->GetSkeletalMeshAsset() || !Clips.IsValidIndex(MoveId) || !Clips[MoveId])
	{
		return 0.5 * (Z0 + Z1);
	}
	return FMath::Clamp(Mesh->GetBoneLocation(FName(StrikeBone(Mv))).Z - GetActorLocation().Z, Z0, Z1);
}

void AFighterActor::ShowState(const ksim::Fighter& F)
{
	using ksim::EState;
	SetActorLocation(FVector(F.x_mm * MmToCm, 0.0, 0.0));
	if (!Mesh->GetSkeletalMeshAsset())
	{
		// First call: load the hero and its clips once (soft paths, the game runs without them as boxes).
		if (USkeletalMesh* Sk = LoadObject<USkeletalMesh>(nullptr, HeroMesh, nullptr, LOAD_NoWarn | LOAD_Quiet))
		{
			Mesh->SetSkeletalMeshAsset(Sk);
			Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
			Clips.SetNum(ksim::kMoveCount);
			for (int32 K = 0; K < ksim::kMoveCount; ++K)
			{
				const FString Name = Camel(ksim::kMoves[K].id);
				const FString Path = FString::Printf(TEXT("/Game/Karateka/Animations/Hero/%s/AS_Hero_%s.AS_Hero_%s"), *Name, *Name, *Name);
				Clips[K] = LoadObject<UAnimSequence>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
				GuardClip = GuardClip ? GuardClip : Clips[K];
			}
			UE_LOG(LogKarateka, Display, TEXT("FIGHTER mesh=%s guard=%s"), *Sk->GetName(), GuardClip ? *GuardClip->GetName() : TEXT("none"));
		}
	}

	const bool bCrouch = F.state == EState::Crouch || F.state == EState::BlockLow || F.state == EState::GetUp
		|| (F.state == EState::BlockStun && F.block_low);
	const bool bDown = F.state == EState::Knockdown || F.state == EState::KO;
	const bool bHero = Mesh->GetSkeletalMeshAsset() && GuardClip;
	if (bHero)
	{
		ShowMesh(F, bDown);
		ShowHandLight(F);
	}
	Body->SetVisibility(!bHero || bDown);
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
	const bool bClip = bHero && F.state == EState::Attack && F.move_id < ksim::kMoveCount && Clips[F.move_id];
	if (F.state == EState::Attack && F.move_id < ksim::kMoveCount && !bClip)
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

void AFighterActor::ShowMesh(const ksim::Fighter& F, bool bDown)
{
	using ksim::EState;
	// Knockdown has no clip yet (M3): the lying box stands in for the body.
	Mesh->SetVisibility(!bDown);
	Mesh->SetRelativeRotation(FRotator(0.0, F.facing > 0 ? 0.0 : 180.0, 0.0));
	UAnimSequence* Clip = GuardClip;
	double Time = 0.0;
	if (F.state == EState::Attack && F.move_id < ksim::kMoveCount && Clips[F.move_id])
	{
		Clip = Clips[F.move_id];
		Time = FMath::Clamp((double(F.state_frame) - 1.0) / SimFps, 0.0, double(Clip->GetPlayLength()));
	}
	if (Mesh->AnimationData.AnimToPlay != Clip)
	{
		Mesh->SetAnimation(Clip);
		Mesh->Stop();
	}
	// The sim owns time: set the position and refresh the bones now, so this frame's picture shows this sim frame.
	Mesh->SetPosition(float(Time), false);
	Mesh->TickAnimation(0.0f, false);
	Mesh->RefreshBoneTransforms();
	if (!bChecked && !bDown)
	{
		bChecked = true;
		LogCheck(F, TEXT("CHECK"));
	}
	if (F.state == EState::Attack && F.move_id < ksim::kMoveCount)
	{
		const ksim::MoveDef& Mv = ksim::kMoves[F.move_id];
		if (F.state_frame > Mv.startup && F.state_frame <= Mv.startup + Mv.active)
		{
			LogCheck(F, TEXT("REACH"));
		}
	}
}

void AFighterActor::ShowHandLight(const ksim::Fighter& F)
{
	const bool bSword = F.state == ksim::EState::Attack && F.move_id < ksim::kMoveCount && Clips[F.move_id]
		&& FCStringAnsi::Strcmp(ksim::kMoves[F.move_id].id, "mega_sword") == 0 && GlowMat.Num() == Glow.Num();
	double Power = 0.0;
	if (bSword)
	{
		const ksim::MoveDef& Mv = ksim::kMoves[F.move_id];
		const int32 T = F.state_frame, End = Mv.startup + Mv.active;
		Power = T <= Mv.startup ? double(T) / FMath::Max<int32>(1, Mv.startup) : T <= End ? 1.0 : 1.0 - double(T - End) / GlowFadeFrames;
		if (T <= 1)
		{
			HandPath.Reset();
		}
		const FVector Hand = Mesh->GetBoneLocation(TEXT("hand_r")) - GetActorLocation();
		while (HandPath.Num() < T)   // state_frame counts from 1; hitstop repeats a frame and overwrites it
		{
			HandPath.Add(Hand);
		}
		HandPath[FMath::Max(0, T - 1)] = Hand;
	}
	for (int32 K = 0; K < Glow.Num(); ++K)
	{
		const bool bShow = bSword && Power > 0.0;
		Glow[K]->SetVisibility(bShow);
		if (!bShow)
		{
			continue;
		}
		// Quad 0 sits on the hand, the others on its path up to TrailFrames back.
		const double Age = double(K) / (Glow.Num() - 1);
		const double At = FMath::Max(0.0, double(F.state_frame - 1) - Age * TrailFrames);
		const int32 I = FMath::Min(int32(At), HandPath.Num() - 1), J = FMath::Min(I + 1, HandPath.Num() - 1);
		const FVector P = FMath::Lerp(HandPath[I], HandPath[J], FMath::Clamp(At - I, 0.0, 1.0));
		Glow[K]->SetRelativeLocation(P + FVector(0.0, 30.0, 0.0));
		Glow[K]->SetRelativeScale3D(FVector(FMath::Lerp(GlowHeadCm, GlowTailCm, Age) / 100.0));
		GlowMat[K]->SetScalarParameterValue(TEXT("Strength"), float(Power * (K == 0 ? 1.0 : 0.24 * (1.0 - Age))));
	}
}

void AFighterActor::LogCheck(const ksim::Fighter& F, const TCHAR* Tag)
{
	// Numbers for the import check: heights in cm above the floor, x relative to the fighter along its facing.
	const FVector O = GetActorLocation();
	auto Rel = [&](const TCHAR* Bone) { const FVector P = Mesh->GetBoneLocation(FName(Bone)) - O; return FVector(P.X * F.facing, P.Y, P.Z); };
	if (FCString::Strcmp(Tag, TEXT("CHECK")) == 0)
	{
		const FBoxSphereBounds Ref = Mesh->GetSkeletalMeshAsset()->GetBounds();
		const FBox Pose = Mesh->Bounds.GetBox();
		UE_LOG(LogKarateka, Display,
			TEXT("FIGHTER_CHECK facing=%d bones=%d ref_height=%.1f ref_zmin=%.1f pose_zmin=%.1f pose_zmax=%.1f head_z=%.1f head_x=%.1f toe_dx_l=%.1f toe_dx_r=%.1f"),
			F.facing, Mesh->GetNumBones(), 2.0 * Ref.BoxExtent.Z, Ref.Origin.Z - Ref.BoxExtent.Z, Pose.Min.Z - O.Z, Pose.Max.Z - O.Z,
			Rel(TEXT("head")).Z, Rel(TEXT("head")).X, (Rel(TEXT("ball_l")) - Rel(TEXT("foot_l"))).X, (Rel(TEXT("ball_r")) - Rel(TEXT("foot_r"))).X);
	}
	else
	{
		const ksim::MoveDef& Mv = ksim::kMoves[F.move_id];
		const TCHAR* Bone = StrikeBone(Mv);
		const FVector Strike = Rel(Bone);
		UE_LOG(LogKarateka, Display, TEXT("FIGHTER_REACH move=%hs sf=%d %s_x=%.1f %s_z=%.1f hitbox_x=%d..%d hitbox_z=%d..%d (cm)"),
			Mv.id, F.state_frame, Bone, Strike.X, Bone, Strike.Z, Mv.hb_x0 / 10, Mv.hb_x1 / 10, Mv.hb_z0 / 10, Mv.hb_z1 / 10);
	}
}
