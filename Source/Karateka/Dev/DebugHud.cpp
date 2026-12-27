#include "Dev/DebugHud.h"

#include "Combat/FightDirector.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "EngineUtils.h"

namespace
{
const TCHAR* StateName(ksim::EState S)
{
	static const TCHAR* Names[] = {TEXT("Idle"), TEXT("Walk"), TEXT("Crouch"), TEXT("Attack"), TEXT("BlockHigh"), TEXT("BlockLow"),
		TEXT("BlockStun"), TEXT("HitStun"), TEXT("Knockdown"), TEXT("GetUp"), TEXT("KO"), TEXT("Win")};
	const int32 I = int32(S);
	return I < UE_ARRAY_COUNT(Names) ? Names[I] : TEXT("?");
}
// Bars are green/grey/black on purpose: blue and red are reserved for the fighters (shot_stats.py).
const FLinearColor BarBack(0.05f, 0.05f, 0.05f, 0.8f);
const FLinearColor BarFill(0.1f, 0.85f, 0.2f);
const FLinearColor BarLost(0.45f, 0.45f, 0.4f);
} // namespace

void ADebugHud::DrawHUD()
{
	Super::DrawHUD();
	if (!Director)
	{
		TActorIterator<AFightDirector> It(GetWorld());
		Director = It ? *It : nullptr;
		if (!Director)
		{
			return;
		}
	}
	const ksim::Match& M = Director->GetMatch();
	const float W = Canvas->ClipX, H = Canvas->ClipY;
	const float Scale = H / 720.0f;
	const float BarW = W * 0.38f, BarH = 22.0f * Scale, Top = 24.0f * Scale, Margin = W * 0.04f;
	UFont* Font = GEngine->GetMediumFont();
	const int16 MaxHealth = M.rules ? M.rules->health : 100;

	for (int32 S = 0; S < 2; ++S)
	{
		const ksim::Fighter& F = M.f[S];
		const float X = S == 0 ? Margin : W - Margin - BarW;
		const float Fill = BarW * FMath::Clamp(float(F.health) / FMath::Max<int16>(1, MaxHealth), 0.0f, 1.0f);
		DrawRect(BarBack, X - 3, Top - 3, BarW + 6, BarH + 6);
		DrawRect(BarLost, X, Top, BarW, BarH);
		// Side 0 drains towards the centre from the left, side 1 from the right.
		DrawRect(BarFill, S == 0 ? X + BarW - Fill : X, Top, Fill, BarH);
		const FString Label = FString::Printf(TEXT("P%d %s  %d  wins %d  %s"), S + 1, *Director->GetBotName(S), F.health, M.wins[S], StateName(F.state));
		DrawText(Label, FLinearColor::White, X, Top + BarH + 6 * Scale, Font, Scale);
	}

	const int32 Seconds = (M.timer + ksim::kFps - 1) / ksim::kFps;
	DrawText(FString::Printf(TEXT("%d"), Seconds), FLinearColor::White, W * 0.5f - 14 * Scale, Top - 4 * Scale, Font, 1.6f * Scale);
	FString Phase;
	switch (M.phase)
	{
	case ksim::EPhase::Intro: Phase = FString::Printf(TEXT("ROUND %d"), M.round); break;
	case ksim::EPhase::RoundEnd: Phase = TEXT("ROUND OVER"); break;
	case ksim::EPhase::MatchEnd: Phase = M.winner == 2 ? TEXT("DRAW") : FString::Printf(TEXT("P%d WINS"), M.winner + 1); break;
	default: break;
	}
	if (!Phase.IsEmpty())
	{
		DrawText(Phase, FLinearColor::Yellow, W * 0.5f - 60 * Scale, H * 0.22f, Font, 2.0f * Scale);
	}
	DrawText(FString::Printf(TEXT("frame %u  round %d"), M.frame, M.round), FLinearColor(0.8f, 0.8f, 0.8f), Margin, H - 30 * Scale, Font, 0.8f * Scale);
}
