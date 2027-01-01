#pragma once

#include "CoreMinimal.h"
#include "Widgets/SLeafWidget.h"

class AFightDirector;

// The whole game UI in one painted Slate widget: title with the difficulty choice, fight HUD (health, rounds, time,
// messages, key legend) and result. It only reads AFightDirector, which owns the screen flow and the input.
// All sizes are in units of 1/720 of the picture height.
class SFightUi : public SLeafWidget
{
public:
	SLATE_BEGIN_ARGS(SFightUi) {}
	SLATE_END_ARGS()

	void Construct(const FArguments& InArgs, AFightDirector* InDirector);
	virtual int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geo, const FSlateRect& Culling, FSlateWindowElementList& Out,
		int32 Layer, const FWidgetStyle& Style, bool bParentEnabled) const override;
	virtual FVector2D ComputeDesiredSize(float) const override { return FVector2D(1280.0, 720.0); }

private:
	struct FPainter;
	void PaintHud(FPainter& P, const AFightDirector& D, float DeltaTime) const;
	void PaintTitle(FPainter& P, const AFightDirector& D) const;
	void PaintResult(FPainter& P, const AFightDirector& D) const;

	TWeakObjectPtr<AFightDirector> Director;
	mutable float Trail[2] = {1.0f, 1.0f};   // health share shown by the slow "damage taken" bar
};
