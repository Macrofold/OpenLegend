#pragma once

#include "CoreMinimal.h"

class SWidget;
class UGameViewportClient;
class UOpenLegendSession;
namespace OpenLegendSpeech { class FVoices; }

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
float OpenLegendVoiceVolume();
// Lightning glows gently instead of brightening the whole screen.
bool OpenLegendSoftFlashes();
float OpenLegendWeatherVolume();
bool OpenLegendHighLumenTier();
void SetOpenLegendGraphicsTier(bool bHighLumen);
void ApplyOpenLegendGraphicsTier();
FSimpleMulticastDelegate& OnOpenLegendGraphicsTierChanged();
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, OpenLegendSpeech::FVoices& Voices, TSharedRef<SWidget> CameraControls,
    TFunction<void(const FOpenLegendReveal&)> ApplyReveal, FSimpleDelegate OpenActions);
void SetOpenLegendSettingsPage(SWidget& Settings, bool bControls);
