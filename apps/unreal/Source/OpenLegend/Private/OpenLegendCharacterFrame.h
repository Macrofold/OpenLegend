#pragma once

#include "CoreMinimal.h"
#include "Misc/Attribute.h"

class SWidget;
class UOpenLegendSession;

FLinearColor OpenLegendConditionInk(bool bCritical);
TSharedRef<SWidget> MakeOpenLegendConditionMeter(double Fraction, const FString& ColorRole, bool bCritical);

// The HUD uses the frame selected in Appearance and the current player’s projected condition.
TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter,
    FSimpleDelegate TogglePerspective = {}, TAttribute<bool> Locked = false);

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector();
