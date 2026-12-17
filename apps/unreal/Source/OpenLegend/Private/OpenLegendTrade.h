#pragma once

#include "OpenLegendJson.h"
#include "Templates/Function.h"

class SWidget;
class UOpenLegendSession;

struct FOpenLegendTradeActions
{
    TFunction<OpenLegend::FObject()> SelectedContact;
    TFunction<bool()> CanSubmit;
    TFunction<bool(TSharedPtr<FJsonObject>)> Submit;
    TFunction<void()> Opened;
    TFunction<void()> Negotiate;
    TFunction<bool()> CanEnd;
    TFunction<bool()> BrowseInventory;
    TFunction<void()> BackToInspection;
};

/** Reads terms only while open for the currently permitted contact. Submissions use the player's receipt owner. */
TSharedRef<SWidget> MakeOpenLegendTrade(UOpenLegendSession& Session, FOpenLegendTradeActions Actions);

void OpenOpenLegendTrade(SWidget& Widget, OpenLegend::FObject InventorySource = {});

/** Whether Trade owns the inspector body for the current contact. */
bool IsOpenLegendTradeOpen(const SWidget& Widget);

/** Lets Trade drop stale contact reads when the inspector selects another person. */
void SetOpenLegendTradeContact(SWidget& Widget, const FString& Contact);

void ReportOpenLegendTradeWrite(SWidget& Widget, const OpenLegend::FObject& Command, bool bAccepted, const FString& Message);
