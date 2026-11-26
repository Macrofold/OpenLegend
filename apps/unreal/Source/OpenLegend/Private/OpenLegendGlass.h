#pragma once

#include "Widgets/SCompoundWidget.h"

class IToolTip;

namespace OpenLegend
{
// The decoration sits behind the child. Focus, ticking gameplay, scrolling and
// click handling remain with the original content. Filigree is reserved for narration.
class SJadePane final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SJadePane) : _Padding(0), _Filigree(false) {}
        SLATE_DEFAULT_SLOT(FArguments, Content)
        SLATE_ATTRIBUTE(FMargin, Padding)
        SLATE_ARGUMENT(bool, Filigree)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args);
};

TSharedRef<IToolTip> MakeJadeToolTip(TSharedRef<SWidget> Content);
TSharedRef<IToolTip> MakeJadeToolTip(TAttribute<FText> Words);
void SetGlassNight(bool bNight);
void SetGlassMotionReduced(bool bReduced);
bool IsGlassMotionReduced();
void RefreshSystemGlassMotion();
}
