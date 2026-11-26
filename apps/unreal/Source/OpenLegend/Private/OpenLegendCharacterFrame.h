#pragma once

#include "CoreMinimal.h"

class SWidget;
class UOpenLegendSession;

FLinearColor OpenLegendMeterColor(const FString& Role);

// The HUD and Character page share the installed frame choice. Each displays
// only the current player's projected portrait, attribute rows and effects.
TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter);
TSharedRef<SWidget> MakeOpenLegendCharacterFrame(UOpenLegendSession& Session, TSharedRef<SWidget> Content);
