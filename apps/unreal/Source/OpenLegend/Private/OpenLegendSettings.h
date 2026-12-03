#pragma once

#include "CoreMinimal.h"

class SWidget;
class UGameViewportClient;
class UOpenLegendSession;

struct FOpenLegendReveal
{
    FString Mode = TEXT("off");
    float Radius = 6;
    float Strength = .7f;
};

// Convert the engine's viewport backing pixels to Slate units before layout.
FVector2D OpenLegendHudViewportSize(const UGameViewportClient& Viewport);
float OpenLegendHudScale(FVector2D ViewportSize);
// Slate's game layer normalizes platform DPI to the fixed Unreal UI curve.
float OpenLegendViewportUiScale(const UGameViewportClient& Viewport);
bool OpenLegendCaptionTimersPaused();
bool OpenLegendShowFrameRate();
float OpenLegendCaptionReadingScale();
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, TSharedRef<SWidget> CameraControls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal, FSimpleDelegate OpenActions);
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls);
