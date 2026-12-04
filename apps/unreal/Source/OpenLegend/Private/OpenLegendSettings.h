#pragma once

#include "CoreMinimal.h"

class SWidget;
class UOpenLegendSession;

struct FOpenLegendReveal
{
    FString Mode = TEXT("off");
    float Radius = 6;
    float Strength = .7f;
};

float OpenLegendHudScale(FVector2D ViewportSize);
bool OpenLegendCaptionTimersPaused();
bool OpenLegendShowFrameRate();
float OpenLegendCaptionReadingScale();
bool OpenLegendHighLumenTier();
void SetOpenLegendGraphicsTier(bool bHighLumen);
void ApplyOpenLegendGraphicsTier();
FSimpleMulticastDelegate& OnOpenLegendGraphicsTierChanged();
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, TSharedRef<SWidget> CameraControls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal = {});
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls);
