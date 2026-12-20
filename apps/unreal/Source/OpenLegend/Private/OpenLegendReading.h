#pragma once

#include "Containers/UnrealString.h"
#include "Delegates/Delegate.h"
#include "Math/Vector2D.h"
#include "Templates/Function.h"
#include "OpenLegendJson.h"
#include "OpenLegendMenuPage.h"
#include "Templates/SharedPointer.h"

class FJsonObject;
class SWidget;
class UOpenLegendSession;

/** Reads permitted pages on demand and sends inventory choices through the caller's recoverable command owner. */
TSharedRef<SWidget> MakeOpenLegendReading(UOpenLegendSession& Session, TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand, TSharedRef<SWidget> Notes, TSharedRef<SWidget> Places, FSimpleDelegate Escape);

bool SetOpenLegendReadingPage(SWidget& Widget, EOpenLegendMenuPage Page);

/** Returns the viewport layer that keeps admitted bag readers beside the main workspace. */
TSharedRef<SWidget> MakeOpenLegendInventoryWindows(SWidget& Reading, TFunction<FVector2D()> WorkspaceSize,
    TFunction<double()> TopInset, TFunction<double()> BottomInset);
bool OpenLegendInventoryWindowOwnsFocus(const SWidget& Reading);
bool DismissOpenLegendInventoryLayer(SWidget& Reading);

/** Opens only a named, currently disclosed container alongside the character’s belongings. */
bool OpenOpenLegendStorage(SWidget& Widget, const FString& Contact, OpenLegend::FObject Page);
// The last callback receives whether inspection has already been sent.
// A successful nested inspection retires the parent page before its reply.
using FOpenLegendInspectStorage = TFunction<void(const FString&, const FString&, TFunction<bool(bool)>)>;
void SetOpenLegendReaderStorage(SWidget& Widget, FOpenLegendInspectStorage Inspect);

/** Open Trade with the chosen carried portion after the controller rechecks the recipient. */
void SetOpenLegendReaderTrade(SWidget& Widget,
    TFunction<void(const FString&, TSharedPtr<const FJsonObject>)> OpenTrade);
void SetOpenLegendReaderTradeEnding(SWidget& Widget, TFunction<bool()> CanEndTrade);
void SetOpenLegendJournalWriting(SWidget& Widget, TFunction<bool()> CanWrite,
    TFunction<TSharedPtr<const FJsonObject>()> RetainedCommand);
void SetOpenLegendInventoryWriting(SWidget& Widget, TFunction<OpenLegend::FObject()> Pending);
void ReportOpenLegendInventoryWrite(SWidget& Widget, const OpenLegend::FObject& Command, bool bAccepted, const FString& Message);
void ReportOpenLegendInventoryChanged(SWidget& Widget);
void ReportOpenLegendJournalWrite(SWidget& Widget, const TSharedPtr<const FJsonObject>& Command, bool bSaved);
bool OpenLegendShowingEvents(const SWidget& Widget);
void OpenLegendFilterSpeech(SWidget& Widget);
void OpenOpenLegendPlans(SWidget& Widget, bool bReviewReminder = false);
