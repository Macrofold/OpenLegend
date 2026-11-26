#pragma once

#include "Styling/SlateTypes.h"

namespace OpenLegend
{
// Native controls share the Gildmoss surface, text and interaction roles from
// apps/client/src/design-system/gildmoss/tokens.json.
struct FMenuStyle
{
    static const FMenuStyle& Get();

    // Brushes refer only to the icon names selected in the installed public art recipe.
    const FSlateBrush* Icon(const TCHAR* Id, bool bGold = false) const;
    FSlateFontInfo Title(float Size) const;
    FSlateFontInfo Body(float Size) const;

    FSlateBrush Panel, Hud, Divider;
    FTextBlockStyle Label;
    FButtonStyle Button, Tile, SelectedTile, Primary;
    FEditableTextBoxStyle Field;
    FLinearColor Ink, Gold, Muted;

private:
    FMenuStyle();
    TMap<FString, FSlateBrush> Icons;
    TSharedPtr<FCompositeFont> TitleFamily, BodyFamily;
};
}
