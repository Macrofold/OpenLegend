#pragma once

#include "CoreMinimal.h"
#include "Misc/Attribute.h"

class SWidget;
class UOpenLegendSession;
namespace OpenLegend { struct FInitialKnownPlaces; }

TSharedRef<SWidget> MakeOpenLegendMapCorner(UOpenLegendSession& Session, FSimpleDelegate OpenMap,
    TSharedRef<OpenLegend::FInitialKnownPlaces> InitialPlaces);
TSharedRef<SWidget> MakeOpenLegendWorldNotices(UOpenLegendSession& Session, FSimpleDelegate OpenStory,
    TFunction<FVector2D()> WorkspaceSize, TSharedPtr<SWidget> Hotbar, TAttribute<bool> ShowOpening);
TSharedRef<SWidget> MakeOpenLegendQuickSlots(UOpenLegendSession& Session, TFunction<void(const FString&, const FString&)> OpenItemActions);
bool ActivateOpenLegendQuickSlot(SWidget& Widget, int32 Index);
TSharedRef<SWidget> MakeOpenLegendEventQuickView(UOpenLegendSession& Session, FSimpleDelegate OpenEvents, TSharedPtr<SWidget> Hotbar = {});
