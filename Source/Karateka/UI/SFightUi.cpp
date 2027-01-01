#include "UI/SFightUi.h"

#include "Combat/FightDirector.h"
#include "Fonts/FontMeasure.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Styling/CoreStyle.h"

namespace
{
const FLinearColor Ink(0.01f, 0.01f, 0.015f, 0.72f);
const FLinearColor Paper(0.95f, 0.91f, 0.82f);
const FLinearColor Dim(0.95f, 0.91f, 0.82f, 0.55f);
const FLinearColor Gold(1.0f, 0.62f, 0.12f);
const FLinearColor Loss(0.55f, 0.05f, 0.02f);
const FLinearColor SideColor[2] = {FLinearColor(0.05f, 0.25f, 0.9f), FLinearColor(0.85f, 0.05f, 0.04f)};
constexpr float LegendSize = 30.0f;    // at least 4 % of the picture height (docs/IMPLEMENTATION.md, M4)
constexpr int32 FightMessageFrames = 45;
const TCHAR* Legend = TEXT("A D  walk     S  crouch     J  punch     K  kick     L  block");
} // namespace

struct SFightUi::FPainter
{
	const FGeometry& Geo;
	FSlateWindowElementList& Out;
	int32 Layer;
	float U;     // one unit in local pixels
	float W;     // picture width in units

	void Box(float X, float Y, float SizeX, float SizeY, const FLinearColor& C) const
	{
		FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(FVector2f(SizeX * U, SizeY * U), FSlateLayoutTransform(FVector2f(X * U, Y * U))),
			FCoreStyle::Get().GetBrush("WhiteBrush"), ESlateDrawEffect::None, C);
	}
	// Align: 0 left, 0.5 centre, 1 right of X. Y is the top. Height is the line height in units.
	void Text(const FString& S, float X, float Y, float Height, const FLinearColor& C, float Align = 0.5f, bool bShadow = true) const
	{
		// Line height of the default font is about 1.6 of its point size on a 96 dpi canvas.
		const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", FMath::Max(6, FMath::RoundToInt32(Height * U / 1.6f)));
		const FVector2f Size(FSlateApplication::Get().GetRenderer()->GetFontMeasureService()->Measure(S, Font));
		const FVector2f At(X * U - Size.X * Align, Y * U);
		if (bShadow)
		{
			const float O = FMath::Max(1.0f, Height * U * 0.05f);
			FSlateDrawElement::MakeText(Out, Layer + 1, Geo.ToPaintGeometry(Size, FSlateLayoutTransform(At + FVector2f(O, O))), S, Font,
				ESlateDrawEffect::None, FLinearColor(0, 0, 0, 0.8f * C.A));
		}
		FSlateDrawElement::MakeText(Out, Layer + 2, Geo.ToPaintGeometry(Size, FSlateLayoutTransform(At)), S, Font, ESlateDrawEffect::None, C);
	}
};

void SFightUi::Construct(const FArguments&, AFightDirector* InDirector)
{
	Director = InDirector;
	ForceVolatile(true);
	SetVisibility(EVisibility::HitTestInvisible);
}

int32 SFightUi::OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out, int32 Layer,
	const FWidgetStyle&, bool) const
{
	const AFightDirector* D = Director.Get();
	const FVector2f Size(Geo.GetLocalSize());
	if (!D || Size.Y < 1.0f)
	{
		return Layer;
	}
	FPainter P{Geo, Out, Layer, Size.Y / 720.0f, Size.X / Size.Y * 720.0f};
	switch (D->GetScreen())
	{
	case EFightScreen::Title: PaintTitle(P, *D); break;
	case EFightScreen::Match: PaintHud(P, *D, Args.GetDeltaTime()); break;
	case EFightScreen::Result: PaintResult(P, *D); break;
	}
	return P.Layer + 3;
}

void SFightUi::PaintHud(FPainter& P, const AFightDirector& D, float DeltaTime) const
{
	const ksim::Match& M = D.GetMatch();
	if (M.phase == ksim::EPhase::MatchEnd)
	{
		return;   // the winner shot stays clean, the result screen follows
	}
	const float Max = M.rules ? FMath::Max<float>(1.0f, M.rules->health) : 100.0f;
	const float Mid = P.W * 0.5f, Margin = 44.0f, Clock = 62.0f, Top = 30.0f, BarH = 24.0f;
	const float BarW = Mid - Margin - Clock;
	for (int32 S = 0; S < 2; ++S)
	{
		const float Share = FMath::Clamp(float(M.f[S].health) / Max, 0.0f, 1.0f);
		// The slow bar follows down, and jumps up when a new round refills the health.
		Trail[S] = Share >= Trail[S] ? Share : FMath::Max(Share, Trail[S] - 0.45f * DeltaTime);
		const float X = S == 0 ? Margin : Mid + Clock;
		// Both bars drain away from the clock: the remaining health stays next to it.
		auto Fill = [&](float Part, const FLinearColor& C) { P.Box(S == 0 ? X + BarW * (1.0f - Part) : X, Top, BarW * Part, BarH, C); };
		P.Box(X - 3, Top - 3, BarW + 6, BarH + 6, Ink);
		++P.Layer;
		Fill(Trail[S], Loss);
		++P.Layer;
		Fill(Share, Gold);
		P.Box(S == 0 ? X - 3 : X + BarW - 5, Top - 3, 8, BarH + 6, SideColor[S]);
		P.Text(D.GetSideName(S), S == 0 ? X + 4 : X + BarW - 4, Top + BarH + 6, 24, Paper, S == 0 ? 0.0f : 1.0f);
		for (int32 K = 0; K < ksim::kWinsToMatch; ++K)
		{
			const float Bx = S == 0 ? X + BarW - 16 - K * 24 : X + K * 24;
			P.Box(Bx, Top + BarH + 9, 16, 16, Ink);
			if (K < M.wins[S])
			{
				++P.Layer;
				P.Box(Bx + 3, Top + BarH + 12, 10, 10, Gold);
			}
		}
	}
	P.Text(FString::FromInt((M.timer + ksim::kFps - 1) / ksim::kFps), Mid, Top - 12, 52, Paper);

	FString Message;
	switch (M.phase)
	{
	case ksim::EPhase::Intro: Message = FString::Printf(TEXT("ROUND %d"), M.round); break;
	case ksim::EPhase::Fight:
		if (M.f[0].health <= 0 || M.f[1].health <= 0) { Message = TEXT("KO"); }
		else if (ksim::kRoundFrames - int32(M.timer) < FightMessageFrames) { Message = TEXT("FIGHT"); }
		break;
	case ksim::EPhase::RoundEnd: Message = M.f[0].health <= 0 || M.f[1].health <= 0 ? TEXT("KO") : TEXT("TIME"); break;
	default: break;
	}
	if (!Message.IsEmpty())
	{
		P.Text(Message, Mid, 84, 66, Paper);   // between the clock and the heads at the closest camera
	}
	if (!D.IsBot(0))
	{
		P.Text(Legend, Mid, 720 - 24 - LegendSize, LegendSize, Dim);
	}
}

void SFightUi::PaintTitle(FPainter& P, const AFightDirector& D) const
{
	const float Mid = P.W * 0.5f;
	P.Box(0, 0, P.W, 720, FLinearColor(0.0f, 0.0f, 0.0f, 0.62f));
	P.Text(TEXT("KARATEKA"), Mid, 110, 150, Paper);
	P.Box(Mid - 230, 282, 460, 4, Gold);
	P.Text(TEXT("OPPONENT"), Mid, 330, 28, Dim);
	static const TCHAR* Names[] = {TEXT("EASY"), TEXT("NORMAL"), TEXT("HARD")};
	for (int32 I = 0; I < 3; ++I)
	{
		const bool bOn = I == D.GetDifficulty();
		const float X = Mid + (I - 1) * 210.0f;
		if (bOn)
		{
			P.Box(X - 92, 366, 184, 54, SideColor[1]);
		}
		P.Text(Names[I], X, 372, 42, bOn ? Paper : Dim);
	}
	P.Text(TEXT("A D  choose     ENTER  fight"), Mid, 480, 36, Paper);
	P.Text(Legend, Mid, 720 - 24 - LegendSize, LegendSize, Dim);
}

void SFightUi::PaintResult(FPainter& P, const AFightDirector& D) const
{
	const ksim::Match& M = D.GetMatch();
	const float Mid = P.W * 0.5f;
	// Texts keep to the top and bottom so the winner stays free in the middle.
	P.Box(0, 0, P.W, 118, Ink);
	P.Text(M.winner < 2 ? D.GetSideName(M.winner) + TEXT(" WINS") : FString(TEXT("DRAW")), Mid, 14, 84, Paper);
	P.Box(0, 640, P.W, 80, Ink);
	P.Text(FString::Printf(TEXT("%d : %d"), M.wins[0], M.wins[1]), 60, 654, 48, Gold, 0.0f);
	P.Text(TEXT("ENTER  rematch     ESC  title"), P.W - 60, 662, 34, Paper, 1.0f);
}
