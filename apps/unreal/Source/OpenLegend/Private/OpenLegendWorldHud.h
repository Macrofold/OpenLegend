#pragma once

#include "CoreMinimal.h"
#include "Layout/Margin.h"
#include "Misc/Attribute.h"

class SWidget;
class SBox;
class UOpenLegendSession;
class AOpenLegendScene;
class APlayerController;
namespace OpenLegend { struct FInitialKnownPlaces; }

TSharedRef<SWidget> MakeOpenLegendBodyHealthHud(APlayerController& Player, AOpenLegendScene& Scene);
TSharedRef<SWidget> MakeOpenLegendMapCorner(UOpenLegendSession& Session, AOpenLegendScene* Scene, FSimpleDelegate OpenMap,
    TSharedRef<OpenLegend::FInitialKnownPlaces> InitialPlaces, TAttribute<bool> Narrow, TAttribute<bool> Tight);
TSharedRef<SWidget> MakeOpenLegendHudOverview(TSharedRef<SWidget> Character, TSharedRef<SWidget> Map,
    TSharedRef<SBox> Introduction, TAttribute<bool> Tight, TAttribute<FMargin> Insets,
    TFunction<double()> FooterClearance);
TSharedRef<SWidget> MakeOpenLegendWorldNotices(UOpenLegendSession& Session, FSimpleDelegate OpenStory,
    TFunction<FVector2D()> WorkspaceSize, TFunction<double()> HotbarClearance, TAttribute<bool> ShowCaption,
    TAttribute<bool> ShowOpening, TSharedRef<SBox> TightIntroduction, TFunction<FVector2D()> FittedConditionCorner);
void VisitOpenLegendNotices(const SWidget& Widget, TFunctionRef<void(const TSharedPtr<SWidget>&)> Visit);
// Dismisses the floating "Arriving here" introduction panel without mouse input (used by non-shipping showcase runs).
void DismissOpenLegendIntroduction(SWidget& Widget);
TSharedRef<SWidget> MakeOpenLegendQuickSlots(UOpenLegendSession& Session, TFunction<void(const FString&, const FString&)> OpenItemActions);
bool ActivateOpenLegendQuickSlot(SWidget& Widget, int32 Index);
// Removes only this quick bar's hosted picker before its owning HUD detaches.
void DismissOpenLegendQuickSlotPicker(SWidget& Widget);
TSharedRef<SWidget> MakeOpenLegendEventQuickView(UOpenLegendSession& Session, FSimpleDelegate OpenEvents, FSimpleDelegate OnExpand,
    TSharedRef<SWidget> Hotbar, TFunction<FVector2D()> WorkspaceSize, TFunction<double()> HotbarClearance);
