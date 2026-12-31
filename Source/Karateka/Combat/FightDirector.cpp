#include "Combat/FightDirector.h"

#include "Karateka.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Combat/FighterActor.h"
#include "Combat/HitEffect.h"
#include "Dev/ShotSubsystem.h"
#include "Dom/JsonObject.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
constexpr double StepSeconds = 1.0 / ksim::kFps;
constexpr int32 MaxStepsPerTick = 5;
constexpr int32 RestartTicks = 180;
// Camera (docs/IMPLEMENTATION.md, Kamera): side view, horizontal FOV 35, target 100 cm, eye 110 cm.
constexpr float CameraFov = 35.0f;
constexpr double TargetZ = 100.0;
constexpr double EyeZ = 110.0;
constexpr double EffectY = 35.0;   // in front of the bodies, towards the camera

bool ParseLevel(const FString& S, ksim::BotLevel& Out)
{
	if (S == TEXT("easy")) { Out = ksim::kBotEasy; }
	else if (S == TEXT("normal")) { Out = ksim::kBotNormal; }
	else if (S == TEXT("hard")) { Out = ksim::kBotHard; }
	else { return false; }
	return true;
}

ksim::Input ParseKeys(const FString& Keys)
{
	ksim::Input In{};
	for (const TCHAR C : Keys)
	{
		if (C == 'F') { In.move = 1; }
		else if (C == 'B') { In.move = -1; }
		else if (C == 'D') { In.down = true; }
		else if (C == 'L') { In.block = true; }
		else if (C == 'P') { In.punch = true; }
		else if (C == 'K') { In.kick = true; }
	}
	return In;
}
} // namespace

AFightDirector::AFightDirector()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	Levels[0] = ksim::kBotNormal;
	Levels[1] = ksim::kBotNormal;
}

bool AFightDirector::LoadScript(const FString& Path)
{
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		return false;
	}
	TArray<TSharedPtr<FJsonValue>> Items;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Items))
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& V : Items)
	{
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		if (!V->TryGetObject(Obj))
		{
			return false;
		}
		ksim::ScriptEntry E{};
		E.frame = uint32((*Obj)->GetIntegerField(TEXT("frame")));
		E.side = uint8((*Obj)->GetIntegerField(TEXT("side")) & 1);
		E.in = ParseKeys((*Obj)->GetStringField(TEXT("in")));
		Script.Add(E);
	}
	return true;
}

void AFightDirector::BeginPlay()
{
	Super::BeginPlay();
	const TCHAR* Cmd = FCommandLine::Get();
	FString BotArg;
	if (FParse::Value(Cmd, TEXT("-Bots="), BotArg, false))
	{
		FString A, B;
		if (BotArg.Split(TEXT(","), &A, &B) && ParseLevel(A, Levels[0]) && ParseLevel(B, Levels[1]))
		{
			Bots[0] = Bots[1] = true;
			BotNames[0] = A;
			BotNames[1] = B;
		}
		else
		{
			UE_LOG(LogKarateka, Error, TEXT("FIGHT bad -Bots=%s"), *BotArg);
		}
	}
	FParse::Value(Cmd, TEXT("-Seed="), Seed);
	FParse::Value(Cmd, TEXT("-SimSteps="), SimSteps);
	FParse::Value(Cmd, TEXT("-Matches="), Matches);
	FString ScriptPath;
	if (FParse::Value(Cmd, TEXT("-Script="), ScriptPath) && !LoadScript(ScriptPath))
	{
		UE_LOG(LogKarateka, Error, TEXT("FIGHT bad script %s"), *ScriptPath);
	}

	if (Matches > 0)
	{
		Bots[0] = Bots[1] = true;   // a bot match never reads the player
		if (BotArg.IsEmpty())
		{
			Levels[0] = Levels[1] = ksim::kBotHard;
			BotNames[0] = BotNames[1] = TEXT("hard");
		}
		SimSteps = FMath::Max(SimSteps, 1);
		UE_LOG(LogKarateka, Display, TEXT("BOTMATCH start matches=%d bots=%s,%s seed=%u steps=%d"), Matches, *BotNames[0], *BotNames[1], Seed, SimSteps);
		StartMatch(Seed);
		return;
	}

	const FLinearColor Colors[2] = {FLinearColor(0.02f, 0.08f, 0.9f), FLinearColor(0.9f, 0.03f, 0.02f)};
	for (int32 S = 0; S < 2; ++S)
	{
		Fighters[S] = GetWorld()->SpawnActor<AFighterActor>(FVector::ZeroVector, FRotator::ZeroRotator);
		if (Fighters[S])
		{
			Fighters[S]->SetColor(Colors[S]);
			Effects[S] = GetWorld()->SpawnActor<AHitEffect>(FVector::ZeroVector, FRotator::ZeroRotator);
			OnSimEvent.AddLambda([F = Fighters[S], S](const ksim::Event& E) { if (IsValid(F)) { F->OnSimEvent(E, S); } });
		}
	}
	StartMatch(Seed);
	UpdateView(0.0f, true);
	UE_LOG(LogKarateka, Display, TEXT("FIGHT start %s vs %s seed=%u steps=%d script=%d"), *BotNames[0], *BotNames[1], Seed, SimSteps, Script.Num());
}

void AFightDirector::StartMatch(uint32 MatchSeed)
{
	RunnerInit(Run, ksim::kHeroRules, MatchSeed, Levels, Bots, Script.GetData(), uint32(Script.Num()));
	MatchEndTicks = 0;
}

ksim::Input AFightDirector::ReadPlayer() const
{
	ksim::Input In{};
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (!PC)
	{
		return In;
	}
	// Screen right is world +X (camera on +Y looking at -Y); the sim wants move relative to facing.
	const float StickX = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftX);
	const float StickY = PC->GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
	int32 Dir = 0;
	if (PC->IsInputKeyDown(EKeys::A) || StickX < -0.5f) { Dir -= 1; }
	if (PC->IsInputKeyDown(EKeys::D) || StickX > 0.5f) { Dir += 1; }
	In.move = int8(Dir * Run.m.f[0].facing);
	In.down = PC->IsInputKeyDown(EKeys::S) || StickY < -0.5f;
	In.punch = PC->IsInputKeyDown(EKeys::J) || PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Left);
	In.kick = PC->IsInputKeyDown(EKeys::K) || PC->IsInputKeyDown(EKeys::Gamepad_FaceButton_Bottom);
	In.block = PC->IsInputKeyDown(EKeys::L) || PC->IsInputKeyDown(EKeys::Gamepad_RightShoulder);
	return In;
}

void AFightDirector::StepOnce()
{
	ksim::Input Human[2] = {ReadPlayer(), ksim::Input{}};
	ksim::EventBuf Ev{};
	RunnerStep(Run, Human, Ev);
	++StepCount;
	for (int32 I = 0; I < Ev.n; ++I)
	{
		if (Ev.e[I].type == ksim::EEvent::Violation)
		{
			UE_LOG(LogKarateka, Error, TEXT("FIGHT invariant violation frame=%u actor=%d"), Ev.e[I].frame, Ev.e[I].actor);
		}
		if (Ev.e[I].type == ksim::EEvent::Hit || Ev.e[I].type == ksim::EEvent::Blocked)
		{
			PendingHits.Add(Ev.e[I]);
		}
		OnSimEvent.Broadcast(Ev.e[I]);
	}
}

void AFightDirector::ShowEffects()
{
	for (const ksim::Event& E : PendingHits)
	{
		const int32 A = E.actor & 1;
		const ksim::Fighter& D = Run.m.f[1 - A];
		if (!Effects[A] || !Fighters[A])
		{
			continue;
		}
		// On the defender, halfway between the hurtbox front edge and the body axis (the edge itself is in front of the
		// body and reads as a hit on the attacker's arm), at the height of the striking hand or foot.
		const FVector At((D.x_mm + D.facing * Run.m.rules->hurt_x1 / 2) * 0.1, EffectY, Fighters[A]->StrikeZ(E.move_id));
		const bool bBlocked = E.type == ksim::EEvent::Blocked;
		Effects[A]->Play(At, bBlocked, StepCount);
		UE_LOG(LogKarateka, Display, TEXT("HITFX move=%hs %s x=%.1f z=%.1f"), ksim::kMoves[E.move_id].id, bBlocked ? TEXT("blocked") : TEXT("hit"), At.X, At.Z);
	}
	PendingHits.Reset();
	for (AHitEffect* Fx : {Effects[0].Get(), Effects[1].Get()})
	{
		if (Fx)
		{
			Fx->ShowStep(StepCount);
		}
	}
}

void AFightDirector::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (Matches > 0)
	{
		TickBotMatch();
		return;
	}
	if (ksim::RunnerDone(Run))
	{
		if (++MatchEndTicks > RestartTicks)
		{
			StartMatch(Run.m.rng + 1);
		}
	}
	else if (UShotSubsystem* Shots = GetGameInstance()->GetSubsystem<UShotSubsystem>(); Shots && FParse::Param(FCommandLine::Get(), TEXT("ShotSim")))
	{
		// Review shots: one sim frame per tick, held while a shot is pending (deterministic pictures, see ShotSubsystem).
		if (!Shots->HoldsSim())
		{
			StepOnce();
			const ksim::Fighter& F = Run.m.f[0];
			UE_LOG(LogKarateka, Display, TEXT("SIMFRAME frame=%u s0_state=%d s0_move=%d s0_sf=%d s1_state=%d gap_mm=%d"), Run.m.frame,
				int32(F.state), int32(F.move_id), int32(F.state_frame), int32(Run.m.f[1].state), FMath::Abs(Run.m.f[1].x_mm - F.x_mm));
		}
	}
	else if (SimSteps > 0)
	{
		for (int32 I = 0; I < SimSteps && !ksim::RunnerDone(Run); ++I)
		{
			StepOnce();
		}
	}
	else
	{
		Accum = FMath::Min(Accum + DeltaSeconds, MaxStepsPerTick * StepSeconds);
		while (Accum >= StepSeconds && !ksim::RunnerDone(Run))
		{
			Accum -= StepSeconds;
			StepOnce();
		}
	}
	for (int32 S = 0; S < 2; ++S)
	{
		if (Fighters[S])
		{
			Fighters[S]->ShowState(Run.m.f[S]);
		}
	}
	ShowEffects();
	UpdateView(DeltaSeconds, false);
}

void AFightDirector::UpdateView(float DeltaSeconds, bool bSnap)
{
	if (!Camera)
	{
		return;
	}
	const double X0 = Run.m.f[0].x_mm * 0.1, X1 = Run.m.f[1].x_mm * 0.1;
	const double Gap = FMath::Abs(X1 - X0);
	const double Dist = FMath::Clamp(1.2 * (Gap * 0.5 + 150.0) / FMath::Tan(FMath::DegreesToRadians(CameraFov * 0.5)), 650.0, 1550.0);
	const FVector Goal(0.5 * (X0 + X1), Dist, EyeZ);
	const FVector Loc = bSnap ? Goal : FMath::VInterpTo(Camera->GetActorLocation(), Goal, DeltaSeconds, 4.0f);
	const FVector Target(Loc.X, 0.0, TargetZ);
	Camera->SetActorLocationAndRotation(Loc, (Target - Loc).Rotation());
	Camera->GetCameraComponent()->SetFieldOfView(CameraFov);
}

void AFightDirector::TickBotMatch()
{
	for (int32 I = 0; I < SimSteps; ++I)
	{
		if (ksim::RunnerDone(Run))
		{
			const ksim::Match& M = Run.m;
			if (M.phase != ksim::EPhase::MatchEnd) { ++Hung; }
			Violations += M.violations;
			TotalFrames += M.frame;
			if (M.winner == 2) { ++Draws; } else { ++Wins[M.winner]; }
			Hashes.Add(ksim::Hash(M));
			for (int32 K = 0; K < ksim::kMoveCount; ++K)
			{
				Stats[K].used += Run.stats[K].used;
				Stats[K].hit += Run.stats[K].hit;
				Stats[K].blocked += Run.stats[K].blocked;
				Stats[K].whiff += Run.stats[K].whiff;
			}
			if (++MatchIndex >= Matches)
			{
				FinishBotMatch();
				return;
			}
			StartMatch(Seed + uint32(MatchIndex));
		}
		ksim::EventBuf Ev{};
		RunnerStep(Run, nullptr, Ev);
	}
}

void AFightDirector::FinishBotMatch()
{
	const int32 AllViolations = Violations + Hung;
	int32 MovesHit = 0;
	for (const ksim::MoveStats& S : Stats) { MovesHit += S.hit > 0; }
	// Same layout as karateka_sim --json, so tools can compare both.
	FString J = FString::Printf(TEXT("{\"matches\": %d, \"bots\": [\"%s\", \"%s\"], \"seed\": %u, \"wins\": [%d, %d], \"draws\": %d,\n"),
		Matches, *BotNames[0], *BotNames[1], Seed, Wins[0], Wins[1], Draws);
	J += FString::Printf(TEXT(" \"avg_frames\": %.1f, \"violations\": %d, \"moves_hit\": %d, \"moves\": {\n"),
		double(TotalFrames) / Matches, AllViolations, MovesHit);
	for (int32 K = 0; K < ksim::kMoveCount; ++K)
	{
		J += FString::Printf(TEXT("  \"%s\": {\"used\": %d, \"hit\": %d, \"blocked\": %d, \"whiff\": %d}%s\n"), ANSI_TO_TCHAR(ksim::kMoves[K].id),
			Stats[K].used, Stats[K].hit, Stats[K].blocked, Stats[K].whiff, K + 1 < ksim::kMoveCount ? TEXT(",") : TEXT(""));
	}
	J += TEXT(" },\n \"hashes\": [");
	for (int32 I = 0; I < Hashes.Num(); ++I)
	{
		J += FString::Printf(TEXT("%s\"%08x\""), I ? TEXT(", ") : TEXT(""), Hashes[I]);
	}
	J += TEXT("]}\n");
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir() / TEXT("botmatch.json"));
	FFileHelper::SaveStringToFile(J, *Path);
	UE_LOG(LogKarateka, Display, TEXT("BOTMATCH DONE matches=%d wins=%d/%d draws=%d violations=%d moves_hit=%d file=%s"),
		Matches, Wins[0], Wins[1], Draws, AllViolations, MovesHit, *Path);
	Matches = 0;
	SetActorTickEnabled(false);
	FPlatformMisc::RequestExitWithStatus(false, AllViolations ? 1 : 0, TEXT("FightDirector"));
}
