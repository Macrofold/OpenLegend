#pragma once

#include "CoreMinimal.h"

class SWidget;
class UOpenLegendSession;

float OpenLegendHudScale(FVector2D ViewportSize);
bool OpenLegendCaptionTimersPaused();
bool OpenLegendShowFrameRate();
float OpenLegendCaptionReadingScale();
TSharedRef<SWidget> MakeOpenLegendSettings(UOpenLegendSession& Session, TSharedRef<SWidget> CameraControls);
