#pragma once

#include "OpenLegendMenuStyle.h"
#include "Styling/StyleDefaults.h"
#include "Widgets/Layout/SExpandableArea.h"

namespace OpenLegend
{
class SMenuDisclosure final : public SExpandableArea
{
public:
    void Construct(const FArguments& Args)
    {
        auto Styled = Args;
        Styled.Style(&FMenuStyle::Get().Disclosure).BorderImage(FStyleDefaults::GetNoBrush())
            .BodyBorderImage(FStyleDefaults::GetNoBrush()).HeaderPadding(FMargin(2, 6))
            .Padding(FMargin(16, 2, 2, 6));
        SExpandableArea::Construct(Styled);
    }
};
}
