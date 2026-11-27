#include "OpenLegendMenuStyle.h"

#include "Brushes/SlateRoundedBoxBrush.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateBoxBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/SlateStyle.h"
#include "Brushes/SlateImageBrush.h"
#include "Fonts/CompositeFont.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Styling/StyleDefaults.h"
#include "Styling/CoreStyle.h"

namespace OpenLegend
{
const FMenuStyle& FMenuStyle::Get()
{
    static const FMenuStyle Style;
    return Style;
}

const FSlateBrush* FMenuStyle::Icon(const TCHAR* Id, bool bGold) const
{
    const auto* Brush = Icons.Find(FString(bGold ? TEXT("gold/") : TEXT("silver/")) + Id);
    return Brush ? Brush : FStyleDefaults::GetNoBrush();
}

FSlateFontInfo FMenuStyle::Title(float Size) const
{
    return TitleFamily ? FSlateFontInfo(TitleFamily, Size) : FCoreStyle::GetDefaultFontStyle("Bold", Size);
}

FSlateFontInfo FMenuStyle::Body(float Size) const
{
    return BodyFamily ? FSlateFontInfo(BodyFamily, Size) : FCoreStyle::GetDefaultFontStyle("Regular", Size);
}

FSlateFontInfo FMenuStyle::Narration(float Size) const
{
    return NarrationFamily ? FSlateFontInfo(NarrationFamily, Size) : FCoreStyle::GetDefaultFontStyle("Italic", Size);
}

FMenuStyle::FMenuStyle()
{
    const auto Color = [](const TCHAR* Hex) { return FLinearColor::FromSRGBColor(FColor::FromHex(Hex)); };
    const FString Art = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss");
    TArray<FString> Ids;
    GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("MenuIcon"), Ids, GGameIni);
    for (const auto& Id : Ids)
    {
        for (const auto* Tone : {TEXT("silver/"), TEXT("gold/")})
        {
            const FString Key = FString(Tone) + Id;
            Icons.Add(Key, FSlateVectorImageBrush(Art / (Key + TEXT(".svg")), FVector2f(22, 22)));
        }
    }
    if (!Ids.IsEmpty())
    {
        TitleFamily = MakeShared<FCompositeFont>(NAME_None, Art / TEXT("gelasio.ttf"),
            EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
        NarrationFamily = MakeShared<FCompositeFont>(NAME_None, Art / TEXT("gelasio-italic.ttf"),
            EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
        BodyFamily = MakeShared<FCompositeFont>(NAME_None, Art / TEXT("figtree.ttf"),
            EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
    }
    Ink = Color(TEXT("EFE8D2"));
    Gold = Color(TEXT("DBBE7C"));
    Muted = Color(TEXT("C3BDA5"));
    // Native keyboard focus is painted by Slate outside each button style.
    // Keep the editor and any other installed app style in charge of their own focus.
    if (!GIsEditor && FAppStyle::GetAppStyleSetName() == FCoreStyle::GetCoreStyle().GetStyleSetName())
        FCoreStyle::SetFocusBrush(new FSlateRoundedBoxBrush(FLinearColor::Transparent, 5.f, Ink, 2.f));
    Label = FCoreStyle::Get().GetWidgetStyle<FTextBlockStyle>("NormalText");
    Label.SetFont(Body(12)).SetColorAndOpacity(FSlateColor::UseForeground());
    const auto Edge = Color(TEXT("C4C9BE38"));
    const auto HoverEdge = Color(TEXT("D0BA85B8"));
    const auto WellColor = Color(TEXT("0A0F09"));
    Panel = FSlateRoundedBoxBrush(Color(TEXT("141C11DB")), 10.f, Color(TEXT("828A76CC")), 2.f);

    Hud = FSlateRoundedBoxBrush(Color(TEXT("0C110BD6")), 8.f, Edge, 1.f);
    Divider = FSlateColorBrush(Edge);
    Button = FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("Button");
    Button.SetNormal(FSlateRoundedBoxBrush(Color(TEXT("172014")), 5.f, Edge, 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("1F2A1A")), 5.f, HoverEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 5.f, Gold, 1.f))
        .SetDisabled(FSlateRoundedBoxBrush(Color(TEXT("141C11")), 5.f, Edge, 1.f))
        .SetNormalForeground(Ink).SetHoveredForeground(Ink).SetPressedForeground(Gold)
        .SetDisabledForeground(Color(TEXT("9A967E")))
        .SetNormalPadding(FMargin(7, 4)).SetPressedPadding(FMargin(7, 4));

    Tile = Button;
    Quiet = Tile;
    Quiet.SetNormal(*FStyleDefaults::GetNoBrush())
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("EFE8D20F")), 6.f));
    SelectedTile = Tile;
    SelectedTile.SetNormal(Tile.Pressed).SetNormalForeground(Gold);
    Primary = Button;
    const auto DarkInk = Color(TEXT("211A0B"));
    const auto PrimaryEdge = Color(TEXT("BE933A"));
    Primary.SetNormal(FSlateRoundedBoxBrush(Color(TEXT("E9C264")), 5.f, PrimaryEdge, 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("F0CD77")), 5.f, PrimaryEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("D8AA46")), 5.f, PrimaryEdge, 1.f))
        .SetNormalForeground(DarkInk).SetHoveredForeground(DarkInk).SetPressedForeground(DarkInk);

    TArray<FString> States;
    GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("MenuCrest"), States, GGameIni);
    if (!States.IsEmpty())
    {
        for (const auto& Entry : States)
        {
            TArray<FString> Values;
            Entry.ParseIntoArray(Values, TEXT("|"));
            if (Values.Num() != 7) continue;
            const auto& State = Values[0];
            const FVector2f Size(FCString::Atof(*Values[1]), FCString::Atof(*Values[2]));
            const FMargin Slice(FCString::Atof(*Values[3]), FCString::Atof(*Values[4]),
                FCString::Atof(*Values[5]), FCString::Atof(*Values[6]));
            const FSlateBoxBrush Brush(Art / (TEXT("crest-") + State + TEXT(".png")), Size, Slice);
            if (State == TEXT("normal")) Button.SetNormal(Brush);
            else if (State == TEXT("hover")) Button.SetHovered(Brush);
            else if (State == TEXT("pressed")) Button.SetPressed(Brush);
            else if (State == TEXT("unavailable")) Button.SetDisabled(Brush);
        }
        // Slate loads the four static images into its texture atlas in a single pass.
        FSlateStyleSet Resources(TEXT("OpenLegend.Gildmoss.Crest"));
        Resources.Set(TEXT("Button"), Button);
        FSlateApplication::Get().GetRenderer()->LoadStyleResources(Resources);
        Button.SetNormalPadding(FMargin(14, 8)).SetPressedPadding(FMargin(14, 8));
    }

    Field = FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
    Well = FSlateRoundedBoxBrush(WellColor, 6.f, Edge, 1.f);
    EmptySlot = FSlateRoundedBoxBrush(Color(TEXT("0C120BC4")), 6.f, Color(TEXT("C4C9BE17")), 1.f);
    Field.SetTextStyle(Label).SetPadding(FMargin(8, 5)).SetBackgroundImageNormal(Well)
        .SetBackgroundImageReadOnly(Well)
        .SetBackgroundImageHovered(FSlateRoundedBoxBrush(WellColor, 6.f, HoverEdge, 1.f))
        .SetBackgroundImageFocused(FSlateRoundedBoxBrush(WellColor, 6.f, Gold, 1.f))
        .SetForegroundColor(Ink).SetFocusedForegroundColor(Ink);

    Combo = FCoreStyle::Get().GetWidgetStyle<FComboBoxStyle>("ComboBox");
    Combo.ComboButtonStyle.SetButtonStyle(Tile)
        .SetMenuBorderBrush(FSlateRoundedBoxBrush(Color(TEXT("151C12")), 6.f, Edge, 1.f))
        .SetMenuBorderPadding(FMargin(4));
    ChoiceRow.SetTextColor(Ink).SetSelectedTextColor(Gold).SetSelectorFocusedBrush(Tile.Hovered)
        .SetActiveBrush(SelectedTile.Normal).SetInactiveBrush(SelectedTile.Normal)
        .SetActiveHoveredBrush(SelectedTile.Hovered).SetInactiveHoveredBrush(SelectedTile.Hovered)
        .SetEvenRowBackgroundHoveredBrush(Quiet.Hovered).SetOddRowBackgroundHoveredBrush(Quiet.Hovered);
    ScrollBar.SetNormalThumbImage(FSlateRoundedBoxBrush(Color(TEXT("85887588")), 4.f))
        .SetHoveredThumbImage(FSlateRoundedBoxBrush(Muted, 4.f))
        .SetDraggedThumbImage(FSlateRoundedBoxBrush(Gold, 4.f));
    Field.SetScrollBarStyle(ScrollBar);
    NumberField = FCoreStyle::Get().GetWidgetStyle<FSpinBoxStyle>("SpinBox");
    NumberField.SetBackgroundBrush(Well).SetHoveredBackgroundBrush(Field.BackgroundImageHovered)
        .SetActiveBackgroundBrush(Field.BackgroundImageFocused).SetActiveFillBrush(Tile.Pressed)
        .SetInactiveFillBrush(*FStyleDefaults::GetNoBrush()).SetHoveredFillBrush(Tile.Hovered)
        .SetForegroundColor(Ink).SetTextPadding(FMargin(7, 4));
    auto SmallIcon = [&](const TCHAR* Name, float Size, const FSlateBrush& Default) {
        auto Brush = *Icon(Name);
        if (Brush.DrawAs == ESlateBrushDrawType::NoDrawType) return Default;
        Brush.SetImageSize(FVector2f(Size, Size));
        return Brush;
    };
    Disclosure = FCoreStyle::Get().GetWidgetStyle<FExpandableAreaStyle>("ExpandableArea");
    Disclosure.SetCollapsedImage(SmallIcon(TEXT("ui-plus"), 14, Disclosure.CollapsedImage))
        .SetExpandedImage(SmallIcon(TEXT("ui-minus"), 14, Disclosure.ExpandedImage));
    Check = FCoreStyle::Get().GetWidgetStyle<FCheckBoxStyle>("Checkbox");
    const auto Off = FSlateRoundedBoxBrush(WellColor, 4.f, Muted, 1.f, FVector2f(17, 17));
    const auto Over = FSlateRoundedBoxBrush(WellColor, 4.f, Gold, 1.f, FVector2f(17, 17));
    const auto On = SmallIcon(TEXT("ui-check"), 17, Check.CheckedImage);
    Check.SetUncheckedImage(Off).SetUncheckedHoveredImage(Over).SetUncheckedPressedImage(Over)
        .SetCheckedImage(On).SetCheckedHoveredImage(On).SetCheckedPressedImage(On)
        .SetPadding(FMargin(6,0,0,0)).SetForegroundColor(Ink).SetHoveredForegroundColor(Gold)
        .SetPressedForegroundColor(Gold).SetCheckedForegroundColor(Ink)
        .SetCheckedHoveredForegroundColor(Gold).SetCheckedPressedForegroundColor(Gold);
}
}
