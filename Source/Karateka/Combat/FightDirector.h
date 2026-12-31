#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "AI/Runner.h"
#include "FightDirector.generated.h"

class ACameraActor;
class AFighterActor;
class AHitEffect;

DECLARE_MULTICAST_DELEGATE_OneParam(FOnSimEvent, const ksim::Event&);

// Owns the ksim::Match and steps it at a fixed 60 Hz (or -SimSteps=<n> steps per tick in tests).
// Collects player and bot input, drives the fighter actors and the camera, broadcasts sim events.
// Switches: -Bots=a,b (both sides bots; default: player vs normal) -Seed=<n> -SimSteps=<n>
//           -Script=<json> (same format as karateka_sim) -Matches=<n> (bot match, writes Saved/botmatch.json, quits)
UCLASS()
class KARATEKA_API AFightDirector : public AActor
{
	GENERATED_BODY()

public:
	AFightDirector();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	void SetCamera(ACameraActor* InCamera) { Camera = InCamera; UpdateView(0.0f, true); }
	const ksim::Match& GetMatch() const { return Run.m; }
	bool IsBot(int32 Side) const { return Run.bot[Side]; }
	const FString& GetBotName(int32 Side) const { return BotNames[Side]; }

	FOnSimEvent OnSimEvent;

private:
	void StartMatch(uint32 MatchSeed);
	void StepOnce();
	void ShowEffects();
	ksim::Input ReadPlayer() const;
	void UpdateView(float DeltaSeconds, bool bSnap);
	void TickBotMatch();
	void FinishBotMatch();
	bool LoadScript(const FString& Path);

	ksim::Runner Run;
	ksim::BotLevel Levels[2];
	bool Bots[2] = {false, true};
	FString BotNames[2] = {TEXT("player"), TEXT("normal")};
	TArray<ksim::ScriptEntry> Script;
	uint32 Seed = 1;
	int32 SimSteps = 0;
	double Accum = 0.0;
	int32 MatchEndTicks = 0;
	int64 StepCount = 0;                 // sim steps since start, hitstop included (clock of the hit effects)
	TArray<ksim::Event> PendingHits;     // Hit / Blocked of this tick, shown once the fighters have their pose

	// Bot match (-Matches=N): totals over all matches, same fields as karateka_sim --json.
	int32 Matches = 0;
	int32 MatchIndex = 0;
	int32 Wins[2] = {0, 0};
	int32 Draws = 0;
	int32 Violations = 0;
	int32 Hung = 0;
	int64 TotalFrames = 0;
	ksim::MoveStats Stats[ksim::kMoveCount] = {};
	TArray<uint32> Hashes;

	UPROPERTY() TObjectPtr<AFighterActor> Fighters[2];
	UPROPERTY() TObjectPtr<AHitEffect> Effects[2];   // per attacker
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
};
