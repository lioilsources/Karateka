#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Tickable.h"
#include "ShotSubsystem.generated.h"

// Command-line screenshots: -Shot=<name> -ShotFrames=<csv>. Saves Saved/Shots/<name>_<frame>.png and quits after the last one.
// Frames are counted only once shader compilation has finished, so the picture shows final materials.
// -ShotSim: frames are match frames of the simulation instead of ticks. The fight director then steps one sim frame
// per tick, only after shaders are ready, and holds while a requested shot is not on disk (HoldsSim), so each picture
// shows exactly its sim frame.
UCLASS()
class KARATEKA_API UShotSubsystem : public UGameInstanceSubsystem, public FTickableGameObject
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	virtual void Tick(float DeltaTime) override;
	virtual bool IsTickable() const override { return bActive; }
	bool HoldsSim() const;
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
	bool bSim = false;
	FString Pending;
};
