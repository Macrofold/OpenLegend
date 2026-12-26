#pragma once

#include "Delegates/Delegate.h"
#include "Templates/Function.h"
#include "Templates/SharedPointer.h"
#include "OpenLegendJson.h"

class SWidget;
class UOpenLegendSession;

// Renders the player's disclosed recipes. Fetches the selected recipe's current
// offer while open and sends the exact command through the player receipt owner.
// WalkToPiece takes the kind of workshop piece and where one stands.
TSharedRef<SWidget> MakeOpenLegendCrafting(UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
    TFunction<bool(TSharedPtr<FJsonObject>)> Submit, TFunction<void(const FString&, const OpenLegend::FObject&)> WalkToPiece,
    FSimpleDelegate Close);
// The player gave an order that starts or stops work, from any screen. A walk has no command.
void ReportOpenLegendCraftingOrder(SWidget& Widget, const OpenLegend::FObject& Command);
void ReportOpenLegendCraftingAnswer(SWidget& Widget, const OpenLegend::FObject& Command, bool bAccepted);
void SetOpenLegendCraftingOpen(SWidget& Widget, bool bOpen);
void FocusOpenLegendCraftingSearch(SWidget& Widget);
