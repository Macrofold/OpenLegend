#pragma once

#include "CoreMinimal.h"

class SWidget;
class UOpenLegendSession;

TSharedRef<SWidget> MakeOpenLegendMapCorner(UOpenLegendSession& Session, FSimpleDelegate OpenMap);
TSharedRef<SWidget> MakeOpenLegendWorldNotices(UOpenLegendSession& Session, FSimpleDelegate OpenStory,
    TFunction<FVector2D()> WorkspaceSize, TSharedPtr<SWidget> Hotbar);
TSharedRef<SWidget> MakeOpenLegendQuickSlots(UOpenLegendSession& Session, TFunction<void(const FString&, const FString&)> OpenItemActions);
bool ActivateOpenLegendQuickSlot(SWidget& Widget, int32 Index);
TSharedRef<SWidget> MakeOpenLegendEventQuickView(UOpenLegendSession& Session, FSimpleDelegate OpenEvents, TSharedPtr<SWidget> Hotbar = {});
