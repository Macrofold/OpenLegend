#pragma once

#include "Templates/Function.h"
#include "Templates/SharedPointer.h"

class FJsonObject;
class SWidget;
class UOpenLegendSession;
namespace OpenLegend { struct FInitialKnownPlaces; }

/** Opens the current character's private place reader. Movement uses the supplied command receipt owner. */
TSharedRef<SWidget> MakeOpenLegendPlaces(
    UOpenLegendSession& Session,
    TSharedRef<OpenLegend::FInitialKnownPlaces> InitialPlaces,
    TFunction<void()> OnOpen,
    TFunction<bool()> CanSubmitCommand,
    TFunction<void(TSharedPtr<FJsonObject>)> SubmitCommand);

bool SetOpenLegendPlacesOpen(SWidget& Widget, bool bOpen, bool bMap = true);
/** Handles Escape while a marker draft owns the active map layer. */
bool DismissOpenLegendPlacesLayer(SWidget& Widget);
