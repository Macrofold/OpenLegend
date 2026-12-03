#pragma once

#include "Containers/UnrealString.h"
#include "Math/Vector2D.h"
#include "Templates/Function.h"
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
bool OpenOpenLegendStorage(SWidget& Widget, const FString& Contact);

/** Open the existing trade panel for an item recipient after the controller rechecks the contact. */
void SetOpenLegendReaderTrade(SWidget& Widget, TFunction<void(const FString&)> OpenTrade);
