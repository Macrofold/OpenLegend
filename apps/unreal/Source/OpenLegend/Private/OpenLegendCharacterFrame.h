#pragma once

#include "CoreMinimal.h"

class SWidget;
class UOpenLegendSession;

FLinearColor OpenLegendMeterColor(const FString& Role);

// The HUD uses the frame selected in Appearance and the current player’s projected condition.
TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter);

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector();
