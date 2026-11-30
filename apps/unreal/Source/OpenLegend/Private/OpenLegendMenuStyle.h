#pragma once

#include "Styling/SlateTypes.h"
#include "Widgets/Input/SButton.h"

namespace OpenLegend
{
// A native button can show a selected state independently of an active press.
class SMenuToggleButton final : public SButton
{
public:
    using SButton::SetAppearPressed;
};

// Native controls share the Gildmoss surface, text and interaction roles from
// apps/client/src/design-system/gildmoss/tokens.json.
struct FMenuStyle
{
    static const FMenuStyle& Get();

    // Brushes refer only to the icon names selected in the installed public art recipe.
    const FSlateBrush* Icon(const TCHAR* Id, bool bGold = false) const;
    FSlateFontInfo Title(float Size) const;
    FSlateFontInfo Narration(float Size) const;
    FSlateFontInfo Body(float Size) const;

    FSlateBrush Panel, Hud, Divider, Well, EmptySlot;
    FTextBlockStyle Label;
    FButtonStyle Button, Quiet, Tile, SelectedTile, Primary;
    FEditableTextBoxStyle Field;
    FComboBoxStyle Combo;
    FTableRowStyle ChoiceRow;
    FSpinBoxStyle NumberField;
    FCheckBoxStyle Check;
    FExpandableAreaStyle Disclosure;
    FScrollBarStyle ScrollBar;
    FLinearColor Ink, Gold, Muted;

private:
    FMenuStyle();
    TMap<FString, FSlateBrush> Icons;
    TSharedPtr<FCompositeFont> TitleFamily, NarrationFamily, BodyFamily;
};
}
