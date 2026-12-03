#pragma once

#include "Brushes/SlateRoundedBoxBrush.h"
#include "OpenLegendMenuStyle.h"

namespace OpenLegend
{
// The shared hotbar and Events tiles keep the world visible through the face.
// Each owner supplies its own hit target and optical icon size.
inline const FButtonStyle& HotbarTile(bool bEmpty = false)
{
    const auto Color = [](const TCHAR* Hex) { return FLinearColor::FromSRGBColor(FColor::FromHex(Hex)); };
    const auto& Style = FMenuStyle::Get();
    static const FButtonStyle Normal = FButtonStyle(Style.Tile)
        .SetNormal(FSlateRoundedBoxBrush(Color(TEXT("0A0F09D1")), 6.f, Color(TEXT("D0BA854D")), 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("1F2A1A")), 6.f, Color(TEXT("D0BA85B8")), 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 6.f, Style.Gold, 1.f))
        .SetDisabled(FSlateRoundedBoxBrush(Color(TEXT("0A0F09D1")), 6.f, Color(TEXT("D0BA8529")), 1.f))
        .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
    static const FButtonStyle Empty = FButtonStyle(Normal)
        .SetNormal(FSlateRoundedBoxBrush(Color(TEXT("0A0F099E")), 6.f, Color(TEXT("D0BA8529")), 1.f));
    return bEmpty ? Empty : Normal;
}
}
