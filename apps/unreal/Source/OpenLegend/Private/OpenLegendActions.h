#pragma once

#include "OpenLegendJson.h"
#include "Logging/LogMacros.h"
#include "Templates/Function.h"

class SWidget;

DECLARE_LOG_CATEGORY_EXTERN(LogOpenLegendPointer, Log, All);

// The complete list reuses the same permitted choices as the contextual menu.
// Searches only the disclosed rows. Activation rechecks the current scope/offer.
TSharedRef<SWidget> MakeOpenLegendActionList(TArray<OpenLegend::FObject> Choices,
    TFunction<bool()> Current, TFunction<void(OpenLegend::FObject)> Execute, bool bAwaitRows = false,
    const FText& InitialQuery = FText::GetEmpty(), TFunction<bool()> ReadCurrent = {});
void SetOpenLegendActionListResult(SWidget& Widget, TArray<OpenLegend::FObject> Choices, FString Error = {});
void FocusOpenLegendActionSearch(SWidget& Widget);

FText OpenLegendActionListQuery(const SWidget& Widget);
