#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "DebugHud.generated.h"

class AFightDirector;

// M1 debug HUD drawn on the canvas: health bars, round timer, round wins, phase and fighter states.
UCLASS()
class KARATEKA_API ADebugHud : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	UPROPERTY() TObjectPtr<AFightDirector> Director;
};
