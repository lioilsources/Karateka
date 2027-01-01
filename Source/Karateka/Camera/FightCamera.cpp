#include "Camera/FightCamera.h"

#include "Camera/CameraComponent.h"
#include "Combat/FighterActor.h"
#include "Engine/World.h"

namespace
{
constexpr float Fov = 35.0f;
constexpr double TargetZ = 100.0;
constexpr double EyeZ = 110.0;
constexpr float FollowSpeed = 4.0f;
constexpr double WinnerDist = 820.0;   // 175 cm fighter fills about 60 % of the picture height, clear of the result bars
constexpr double WinnerTargetZ = 85.0;
constexpr float WinnerSpeed = 2.5f;
} // namespace

AFightCamera::AFightCamera(const FObjectInitializer& Init) : Super(Init)
{
	GetCameraComponent()->SetFieldOfView(Fov);
	GetCameraComponent()->bConstrainAspectRatio = false;
}

void AFightCamera::Update(const ksim::Match& M, float DeltaSeconds, bool bSnap)
{
	FVector Goal, Target;
	float Speed = FollowSpeed;
	if (M.phase == ksim::EPhase::MatchEnd && M.winner < 2)
	{
		const ksim::Fighter& W = M.f[M.winner];
		const FVector Feet(W.x_mm * 0.1, 0.0, 0.0);
		Goal = Feet + FVector(W.facing, 1.0, 0.0).GetSafeNormal() * WinnerDist + FVector(0, 0, EyeZ);
		Target = Feet + FVector(0, 0, WinnerTargetZ);
		Speed = WinnerSpeed;
	}
	else
	{
		const double X0 = M.f[0].x_mm * 0.1, X1 = M.f[1].x_mm * 0.1;
		const double Dist = FMath::Clamp(1.2 * (FMath::Abs(X1 - X0) * 0.5 + 150.0) / FMath::Tan(FMath::DegreesToRadians(Fov * 0.5)), 650.0, 1550.0);
		Goal = FVector(0.5 * (X0 + X1), Dist, EyeZ);
		Target = FVector(Goal.X, 0.0, TargetZ);
	}
	// Location and direction glide together, so the turn to the winner has no jump either.
	const FVector Loc = bSnap ? Goal : FMath::VInterpTo(GetActorLocation(), Goal, DeltaSeconds, Speed);
	const FRotator Want = (Target - Goal).Rotation();
	const FRotator Rot = bSnap ? Want : FMath::RInterpTo(GetActorRotation(), Want, DeltaSeconds, Speed);
	SetActorLocationAndRotation(Loc, Rot);
}

bool AFightCamera::IsOccluded(const AFighterActor& Fighter) const
{
	for (const FVector& P : Fighter.VisibilityPoints())
	{
		FHitResult Hit;
		if (GetWorld()->LineTraceSingleByChannel(Hit, GetActorLocation(), P, ECC_Visibility))
		{
			return true;
		}
	}
	return false;
}
