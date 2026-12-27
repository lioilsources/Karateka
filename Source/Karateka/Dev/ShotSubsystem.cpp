#include "Dev/ShotSubsystem.h"

#include "Karateka.h"
#include "Engine/Engine.h"
#include "HAL/FileManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"

namespace
{
constexpr int32 MaxWaitTicks = 600; // after the last request, give the file this many ticks to appear
}

void UShotSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	if (!FParse::Value(FCommandLine::Get(), TEXT("-Shot="), Name) || Name.IsEmpty())
	{
		return;
	}
	FString Csv = TEXT("60");
	FParse::Value(FCommandLine::Get(), TEXT("-ShotFrames="), Csv, false);
	TArray<FString> Parts;
	Csv.ParseIntoArray(Parts, TEXT(","));
	for (const FString& Part : Parts)
	{
		const int32 F = FCString::Atoi(*Part);
		if (F > 0)
		{
			Frames.Add(F);
		}
	}
	Frames.Sort();
	if (Frames.IsEmpty())
	{
		UE_LOG(LogKarateka, Error, TEXT("SHOT no valid frames in '%s'"), *Csv);
		return;
	}
	for (const int32 F : Frames)
	{
		IFileManager::Get().Delete(*ShotPath(F), false, true, true);
	}
	bActive = true;
	// Shots include the HUD; keep engine on-screen warnings out of them.
	if (GEngine)
	{
		GEngine->bEnableOnScreenDebugMessages = false;
	}
	UE_LOG(LogKarateka, Display, TEXT("SHOT armed name=%s frames=%s"), *Name, *Csv);
}

FString UShotSubsystem::ShotPath(int32 F) const
{
	return FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("Shots") / FString::Printf(TEXT("%s_%d.png"), *Name, F));
}

void UShotSubsystem::Tick(float DeltaTime)
{
	if (GShaderCompilingManager && GShaderCompilingManager->GetNumRemainingJobs() > 0)
	{
		return;
	}
	if (NextIndex < Frames.Num())
	{
		++Frame;
		if (Frame == Frames[NextIndex])
		{
			FScreenshotRequest::RequestScreenshot(ShotPath(Frame), true, false); // with the HUD
			UE_LOG(LogKarateka, Display, TEXT("SHOT requested %s"), *ShotPath(Frame));
			++NextIndex;
		}
		return;
	}
	// All requested: wait until every file exists, then quit.
	++WaitTicks;
	bool bAll = true;
	for (const int32 F : Frames)
	{
		bAll &= IFileManager::Get().FileSize(*ShotPath(F)) > 0;
	}
	if (bAll && WaitTicks > 10)
	{
		UE_LOG(LogKarateka, Display, TEXT("SHOT DONE %d"), Frames.Num());
		bActive = false;
		FPlatformMisc::RequestExit(false, TEXT("ShotSubsystem"));
	}
	else if (WaitTicks > MaxWaitTicks)
	{
		UE_LOG(LogKarateka, Error, TEXT("SHOT FAIL files missing"));
		bActive = false;
		FPlatformMisc::RequestExitWithStatus(false, 1, TEXT("ShotSubsystem"));
	}
}
