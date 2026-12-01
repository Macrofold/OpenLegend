#pragma once

#include "OpenLegendJson.h"

class SWidget;

namespace OpenLegend
{
// Match the scoped view to the five identity fields in the installed art manifest.
bool IsInstalledArtRelease(const FObject& Release);

// Loads only the figure/portrait explicitly supplied by the current player projection.
TSharedRef<SWidget> MakePlayerFigure(const FObject& Portrait, bool bInstalledRelease, float Size);

TSharedRef<SWidget> MakePlayerPortrait(const FObject& Portrait, const FObject& Release, float Size);

FString InstalledIllustrationPath(const FString& Source, const FObject& Release);

// Request this visible inventory item's cooked texture on first display. The widget
// retains the stream handle while mounted and releases it when its page closes.
TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail = false);
// Recipe cards use their shared category icon if the item has no installed icon or illustration.
TSharedRef<SWidget> MakeItemArt(const FObject& Item, bool bInstalledRelease, float Size, bool bDetail, const TCHAR* FallbackIcon);
}
