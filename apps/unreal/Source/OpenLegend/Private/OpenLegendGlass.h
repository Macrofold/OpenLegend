#pragma once

#include "Widgets/SCompoundWidget.h"

class IToolTip;
class IMenu;
class SBox;
class UGameViewportClient;
struct FPopupTransitionEffect;

namespace OpenLegend
{
class SMenuReadRegion final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SMenuReadRegion) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_ATTRIBUTE(double, WaitingSince)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args);

    void SetContent(TSharedRef<SWidget> Content);
    // Only call after a current, previously empty read supplies its first rows.
    void Reveal(double Started);
    void ShowImmediately();

private:
    EActiveTimerReturnType AdvanceReveal(double Now, float Delta);

    TSharedPtr<SBox> Body;
    double RevealAt = 0;
    bool bAnimating = false;
};

// The decoration sits behind the child. Focus, ticking gameplay, scrolling and
// click handling remain with the original content. Filigree is reserved for narration.
class SJadePane final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SJadePane) : _Padding(0), _Filigree(false), _Tooltip(false) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_ATTRIBUTE(FMargin, Padding)
        SLATE_ARGUMENT(bool, Filigree)
        SLATE_ARGUMENT(bool, Tooltip)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args);
};

TSharedRef<IToolTip> WrapJadeToolTip(TSharedRef<SWidget> Content);
TSharedRef<IToolTip> MakeJadeToolTip(TAttribute<FText> Words);
// Hosts a DPI-scaled Slate menu in the existing viewport and removes it on
// dismissal. A screen-space point anchors it; no point centers it.
TSharedPtr<IMenu> PushHostedGlassMenu(UGameViewportClient& Client, TSharedRef<SWidget> Anchor,
    TSharedRef<SWidget> Content, const FPopupTransitionEffect& Transition, TOptional<FVector2D> Point = {});
// Paint the shared night lantern inside an existing glass region.
bool PaintJadeNightLamp(const FGeometry& Geometry, FSlateWindowElementList& Draws,
    int32 Layer, const FWidgetStyle& Style);
// Draw the selected night highlight using the already prepared Slate brush.
bool PaintMenuNightGlow(const FGeometry& Geometry, FSlateWindowElementList& Draws,
    int32 Layer, const FWidgetStyle& Style, bool bPrimary);
void SetGlassNight(bool bNight);
void SetGlassMotionReduced(bool bReduced);
bool IsGlassMotionReduced();
void RefreshSystemGlassMotion();
}
