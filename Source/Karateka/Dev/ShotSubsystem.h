#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "ShotSubsystem.generated.h"

// Command-line screenshots: -Shot=<name> -ShotFrames=<csv>. Saves Saved/Shots/<name>_<frame>.png and quits after the last one.
// Frames are counted only once shader compilation has finished, so the picture shows final materials.
UCLASS()
class KARATEKA_API UShotSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return bActive; }
	virtual TStatId GetStatId() const override { RETURN_QUICK_DECLARE_CYCLE_STAT(UShotSubsystem, STATGROUP_Tickables); }
	virtual bool IsTickableWhenPaused() const override { return true; }

private:
	FString ShotPath(int32 Frame) const;

	bool bActive = false;
	FString Name;
	TArray<int32> Frames;
	int32 NextIndex = 0;
	int32 Frame = 0;
	int32 WaitTicks = 0;
};
