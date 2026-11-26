#include "OpenLegendMenuStyle.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Styling/CoreStyle.h"

namespace OpenLegend
{
const FMenuStyle& FMenuStyle::Get()
{
    static const FMenuStyle Style;
    return Style;
}

FMenuStyle::FMenuStyle()
{
    const auto Color = [](const TCHAR* Hex) { return FLinearColor::FromSRGBColor(FColor::FromHex(Hex)); };
    Ink = Color(TEXT("EFE8D2"));
    Gold = Color(TEXT("DBBE7C"));
    const auto Edge = Color(TEXT("C4C9BE38"));
    const auto HoverEdge = Color(TEXT("D0BA85B8"));
    const auto Well = Color(TEXT("0A0F09"));
    Panel = FSlateRoundedBoxBrush(Color(TEXT("141C11DB")), 16.f, Edge, 1.f);

    Button = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
    Button.SetNormal(FSlateRoundedBoxBrush(Color(TEXT("172014")), 5.f, Edge, 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("1F2A1A")), 5.f, HoverEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 5.f, Gold, 1.f))
        .SetDisabled(FSlateRoundedBoxBrush(Color(TEXT("141C11")), 5.f, Edge, 1.f))
        .SetNormalForeground(Ink).SetHoveredForeground(Ink).SetPressedForeground(Gold)
        .SetDisabledForeground(Color(TEXT("9A967E")))
        .SetNormalPadding(FMargin(4, 3)).SetPressedPadding(FMargin(4, 3));

    Field = FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
    Field.SetBackgroundImageNormal(FSlateRoundedBoxBrush(Well, 5.f, Edge, 1.f))
        .SetBackgroundImageHovered(FSlateRoundedBoxBrush(Well, 5.f, HoverEdge, 1.f))
        .SetBackgroundImageFocused(FSlateRoundedBoxBrush(Well, 5.f, Gold, 1.f))
        .SetForegroundColor(Ink).SetFocusedForegroundColor(Ink);
}
}
