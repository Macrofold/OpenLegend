#pragma once

#include "CoreMinimal.h"
#include "Misc/Attribute.h"
#include "OpenLegendJson.h"

class IToolTip;
class SProgressBar;
class SWidget;
class UOpenLegendSession;

TSharedRef<IToolTip> MakeOpenLegendConditionTip(const OpenLegend::FObject& Attribute, const FString& DisplayValue);
FLinearColor OpenLegendConditionInk(bool bCritical);
FLinearColor OpenLegendConditionMeterColor(const FString& Role, bool bCritical);
TSharedRef<SWidget> MakeOpenLegendInjuryIcon(const OpenLegend::FObject& Injury, FSimpleDelegate OpenCharacter = {},
    float Size = 32.f);
// Builds the currently visible groups from one permitted player view. Each
// timed cell samples the session's projected clock while the tray is mounted.
TSharedRef<SWidget> MakeOpenLegendStatusTray(UOpenLegendSession& Session, const OpenLegend::FObject& Player,
    FSimpleDelegate OpenCharacter = {}, bool bIncludeInjuries = false, const OpenLegend::FObject& Layout = {}, float Width = 0);
TSharedRef<SWidget> MakeOpenLegendConditionMeter(double Fraction, const FString& ColorRole, bool bCritical);
TSharedRef<SProgressBar> MakeOpenLegendConditionBar();
void UpdateOpenLegendConditionBar(SProgressBar& Bar, double Fraction, const FString& ColorRole, bool bCritical);

// The HUD uses the frame selected in Appearance and the current player’s projected condition.
TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter,
    FSimpleDelegate TogglePerspective, TAttribute<bool> Locked, TAttribute<bool> Narrow, TAttribute<float> PlainWidth);
// Reads the cached layout size of a HUD made by the factory above. The plain HUD has no fitted extent.
FVector2D OpenLegendFittedCharacterHudSize(const SWidget& CharacterHud);

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector();
