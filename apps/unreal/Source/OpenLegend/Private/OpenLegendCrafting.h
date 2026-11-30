#pragma once

#include "Delegates/Delegate.h"
#include "Templates/Function.h"
#include "Templates/SharedPointer.h"

class FJsonObject;
class SWidget;
class UOpenLegendSession;

// Renders the player's disclosed recipes. Fetches the selected recipe's current
// offer while open and sends the exact command through the player receipt owner.
TSharedRef<SWidget> MakeOpenLegendCrafting(UOpenLegendSession& Session, TFunction<bool()> CanSubmit,
    TFunction<void(TSharedPtr<FJsonObject>)> Submit, FSimpleDelegate Close);
void SetOpenLegendCraftingOpen(SWidget& Widget, bool bOpen);
void FocusOpenLegendCraftingSearch(SWidget& Widget);
