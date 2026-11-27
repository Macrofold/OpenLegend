#pragma once

#include "CoreMinimal.h"
#include "Misc/Attribute.h"
#include "OpenLegendJson.h"

class IToolTip;
class SWidget;
class UOpenLegendSession;

TSharedRef<IToolTip> MakeOpenLegendConditionTip(const OpenLegend::FObject& Attribute, const FString& DisplayValue);
FLinearColor OpenLegendConditionInk(bool bCritical);
TSharedRef<SWidget> MakeOpenLegendInjuryIcon(const OpenLegend::FObject& Injury, FSimpleDelegate OpenCharacter = {});
TSharedRef<SWidget> MakeOpenLegendConditionMeter(double Fraction, const FString& ColorRole, bool bCritical);

// The HUD uses the frame selected in Appearance and the current player’s projected condition.
TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter,
    FSimpleDelegate TogglePerspective = {}, TAttribute<bool> Locked = false);

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector();
