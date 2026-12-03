#pragma once

#include "Styling/SlateTypes.h"
#include "Widgets/Input/SButton.h"

class STextBlock;

namespace OpenLegend
{
// A native button can show a selected state independently of an active press.
class SMenuToggleButton : public SButton
{
public:
    void Construct(const FArguments& Args);
    void SetAppearPressed(TAttribute<bool> Selected);

protected:
    const FSlateBrush* GetFocusBrush() const override;
    int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
        FSlateWindowElementList& Draws, int32 Layer, const FWidgetStyle& WidgetStyle, bool bParentEnabled) const override;

private:
    bool bPrimary = false;
    bool bSelectionGlow = false;
};

// A decorated secondary action. Slate still owns input, accessibility and focus;
// the drawing preserves the released frame's geometry at the allotted height.
class SMenuCrestButton final : public SMenuToggleButton
{
public:
    SLATE_BEGIN_ARGS(SMenuCrestButton) {}
        SLATE_ATTRIBUTE(FText, Text)
        SLATE_EVENT(FOnClicked, OnClicked)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args);

protected:
    FVector2D ComputeDesiredSize(float LayoutScaleMultiplier) const override;
    int32 OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
        FSlateWindowElementList& Draws, int32 Layer, const FWidgetStyle& WidgetStyle, bool bParentEnabled) const override;

private:
    TSharedPtr<STextBlock> Caption;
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
    FSlateFontInfo Action(float Size) const;
    FSlateFontInfo Eyebrow(float Size) const;
    const FButtonStyle& ItemSlot(bool bOccupied = true, bool bSelected = false) const;

    FSlateBrush Panel, Hud, Divider, Well, BrandRing, LauncherRing, EntryBackdrop;
    FTextBlockStyle Label, ControlLabel;
    FButtonStyle Button, Quiet, MenuRow, Tile, SelectedTile, Primary;
    FEditableTextBoxStyle Field;
    FComboBoxStyle Combo;
    FTableRowStyle ChoiceRow;
    FSpinBoxStyle NumberField;
    FCheckBoxStyle Check;
    FExpandableAreaStyle Disclosure;
    FScrollBarStyle ScrollBar;
    FProgressBarStyle Progress;
    FLinearColor Ink, Gold, Muted;

private:
    friend class SMenuCrestButton;
    friend class SMenuToggleButton;

    struct FCrestFace
    {
        FSlateBrush Brush;
        FMargin Outset;
    };

    FMenuStyle();
    FButtonStyle CrestContent, OccupiedSlot, VacantSlot, ChosenSlot;
    FSlateBrush CrestOrnament, ControlFocus;
    FCrestFace CrestFaces[4];
    float CrestDesignHeight = 0.f;
    TMap<FString, FSlateBrush> Icons;
    TSharedPtr<FCompositeFont> TitleFamily, NarrationFamily, BodyFamily;
};
}
