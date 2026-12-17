#pragma once

#include "Templates/Function.h"
#include "Templates/SharedPointer.h"

class FJsonObject;
class SWidget;
class UOpenLegendSession;
namespace OpenLegend { struct FInitialKnownPlaces; }

/** Opens the current character's private place reader. Walking and speech have independent submission owners. */
TSharedRef<SWidget> MakeOpenLegendPlaces(
    UOpenLegendSession& Session,
    TSharedRef<OpenLegend::FInitialKnownPlaces> InitialPlaces,
    TFunction<void()> OnOpen,
    TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand,
    TFunction<void(const TSharedPtr<const FJsonObject>&)> WalkTo,
    TFunction<void(const TSharedPtr<const FJsonObject>&)> Compare);

void FocusOpenLegendReport(SWidget& Widget, const TSharedPtr<const FJsonObject>& Report);
bool SetOpenLegendPlacesOpen(SWidget& Widget, bool bOpen, bool bMap = true);
/** Handles Escape while a marker draft owns the active map layer. */
bool DismissOpenLegendPlacesLayer(SWidget& Widget);
