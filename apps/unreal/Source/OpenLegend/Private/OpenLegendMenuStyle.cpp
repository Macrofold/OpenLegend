#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"

#include "Algo/AllOf.h"
#include "Algo/IndexOf.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Brushes/SlateColorBrush.h"
#include "Brushes/SlateBoxBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/SlateStyle.h"
#include "Brushes/SlateImageBrush.h"
#include "Fonts/CompositeFont.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Styling/StyleDefaults.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Text/STextBlock.h"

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

FSlateFontInfo FMenuStyle::Action(float Size) const
{
    return BodyFamily ? FSlateFontInfo(BodyFamily, Size, TEXT("Semibold"))
        : FCoreStyle::GetDefaultFontStyle("Bold", Size);
}

FSlateFontInfo FMenuStyle::Eyebrow(float Size) const
{
    auto Font = BodyFamily ? FSlateFontInfo(BodyFamily, Size, TEXT("Bold"))
        : FCoreStyle::GetDefaultFontStyle("Bold", Size);
    Font.LetterSpacing = 112;
    return Font;
}

const FButtonStyle& FMenuStyle::ItemSlot(bool bOccupied, bool bSelected) const
{
    if (bSelected) return ChosenSlot;
    return bOccupied ? OccupiedSlot : VacantSlot;
}

void SMenuCrestButton::Construct(const FArguments& Args)
{
    const auto& MenuStyle = FMenuStyle::Get();
    SButton::Construct(SButton::FArguments()
        .ButtonStyle(MenuStyle.CrestDesignHeight > 0 ? &MenuStyle.CrestContent : &MenuStyle.Button)
        .ContentPadding(FMargin(12, 4)).HAlign(HAlign_Center).VAlign(VAlign_Center)
        .OnClicked(Args._OnClicked)[
            SAssignNew(Caption, STextBlock).TextStyle(&MenuStyle.ControlLabel).Text(Args._Text)
                .AutoWrapText(true).Justification(ETextJustify::Center)]);
    SetCanTick(false);
}

FVector2D SMenuCrestButton::ComputeDesiredSize(float LayoutScaleMultiplier) const
{
    const FVector2D Size = SButton::ComputeDesiredSize(LayoutScaleMultiplier);
    return FVector2D(FMath::Max(28., Size.X), FMath::Max(32., Size.Y));
}

void SMenuToggleButton::Construct(const FArguments& Args)
{
    const auto& MenuStyle = FMenuStyle::Get();
    bPrimary = Args._ButtonStyle == &MenuStyle.Primary;
    bSelectionGlow = Args._ButtonStyle == &MenuStyle.Tile || Args._ButtonStyle == &MenuStyle.SelectedTile;
    SButton::Construct(Args);
    SetCanTick(false);
}

void SMenuToggleButton::SetAppearPressed(TAttribute<bool> Selected)
{
    bSelectionGlow = true;
    SButton::SetAppearPressed(MoveTemp(Selected));
}

int32 SMenuToggleButton::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
    FSlateWindowElementList& Draws, int32 Layer, const FWidgetStyle& WidgetStyle, bool bParentEnabled) const
{
    if ((bPrimary || (bSelectionGlow && IsPressed())) && ShouldBeEnabled(bParentEnabled)
        && PaintMenuNightGlow(Geometry, Draws, Layer, WidgetStyle, bPrimary))
        ++Layer;
    return SButton::OnPaint(Args, Geometry, CullingRect, Draws, Layer, WidgetStyle, bParentEnabled);
}

const FSlateBrush* SMenuToggleButton::GetFocusBrush() const
{
    return &FMenuStyle::Get().ControlFocus;
}

int32 SMenuCrestButton::OnPaint(const FPaintArgs& Args, const FGeometry& Geometry, const FSlateRect& CullingRect,
    FSlateWindowElementList& Draws, int32 Layer, const FWidgetStyle& WidgetStyle, bool bParentEnabled) const
{
    const auto& MenuStyle = FMenuStyle::Get();
    const FVector2f Size(Geometry.GetLocalSize());
    if (MenuStyle.CrestDesignHeight > 0 && Size.X > 0 && Size.Y > 0)
    {
        const auto& Face = MenuStyle.CrestFaces[!ShouldBeEnabled(bParentEnabled) ? 3 : IsPressed() ? 2 : IsHovered() ? 1 : 0];
        const float FaceScale = Size.Y / MenuStyle.CrestDesignHeight;
        const FVector2f Origin(Face.Outset.Left, Face.Outset.Top);
        const FVector2f Outsets = Face.Outset.GetDesiredSize2f();
        const auto Tint = WidgetStyle.GetColorAndOpacityTint();

        // A Slate box uses the texture's physical pixels for its fixed slices.
        // Paint in @2x source units, including the transparent outward margin,
        // then scale to the logical button. This leaves the hit target unchanged.
        FSlateDrawElement::MakeBox(Draws, Layer++, Geometry.ToPaintGeometry(
            2.f * (Size / FaceScale + Outsets), FSlateLayoutTransform(FaceScale * .5f, -Origin * FaceScale)),
            &Face.Brush, ESlateDrawEffect::None, Tint);

        const FVector2f OrnamentSize = FVector2f(MenuStyle.CrestOrnament.GetImageSize()) * FaceScale;
        const float HalfCaption = Caption->GetDesiredSize().X * .5f;
        const float Side = HalfCaption + 6.f;
        if (Side + OrnamentSize.X + 2.f <= Size.X * .5f)
        {
            const float Top = (Size.Y - OrnamentSize.Y) * .5f;
            for (float Left : {Size.X * .5f - Side - OrnamentSize.X, Size.X * .5f + Side})
            {
                FSlateDrawElement::MakeBox(Draws, Layer, Geometry.ToPaintGeometry(
                    OrnamentSize, FSlateLayoutTransform(FVector2f(Left, Top))),
                    &MenuStyle.CrestOrnament, ESlateDrawEffect::None, Tint);
            }
            ++Layer;
        }
    }
    return SButton::OnPaint(Args, Geometry, CullingRect, Draws, Layer, WidgetStyle, bParentEnabled);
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
        BodyFamily->DefaultTypeface
            .AppendFont(TEXT("Semibold"), Art / TEXT("figtree-semibold.ttf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad)
            .AppendFont(TEXT("Bold"), Art / TEXT("figtree-bold.ttf"), EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
    }
    Ink = Color(TEXT("EFE8D2"));
    Gold = Color(TEXT("DBBE7C"));
    Muted = Color(TEXT("C3BDA5"));
    Label = FCoreStyle::Get().GetWidgetStyle<FTextBlockStyle>("NormalText");
    Label.SetFont(Body(12)).SetColorAndOpacity(FSlateColor::UseForeground());
    // Slate renders at 96 dpi. 10.5 points give the browser's 14 logical pixels.
    ControlLabel = Label;
    ControlLabel.SetFont(Action(10.5f));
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
    // Slate blends an outline over the panel. Gildmoss composites its 16%
    // and 9% slot edges over the fill. Use those combined rim colors here.
    OccupiedSlot = FButtonStyle(Tile)
        .SetNormal(FSlateRoundedBoxBrush(Color(TEXT("182014")), 6.f, Color(TEXT("343B2F")), 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("212B18")), 6.f, HoverEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 6.f, Gold, 2.f))
        .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
    VacantSlot = FButtonStyle(OccupiedSlot)
        .SetNormal(FSlateRoundedBoxBrush(Color(TEXT("0E140C")), 6.f, Color(TEXT("1E241C")), 1.f));
    ChosenSlot = FButtonStyle(OccupiedSlot).SetNormal(OccupiedSlot.Pressed);
    Quiet = Tile;
    const auto& None = *FStyleDefaults::GetNoBrush();
    Quiet.SetNormal(None).SetDisabled(None)
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("EFE8D20F")), 6.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("EFE8D21F")), 6.f))
        .SetNormalPadding(FMargin(4, 2)).SetPressedPadding(FMargin(4, 2));
    MenuRow = Quiet;
    MenuRow.SetHovered(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 4.f, HoverEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("2C2E1D")), 4.f, Gold, 1.f))
        .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
    EntryBackdrop = FSlateColorBrush(Color(TEXT("0C110B")));
    if (!Ids.IsEmpty())
    {
        EntryBackdrop = FSlateImageBrush(Art / TEXT("entry-backdrop.png"), FVector2f(256, 160));
        BrandRing = FSlateImageBrush(Art / TEXT("seal-rim.png"), FVector2f(40));
        LauncherRing = FSlateImageBrush(Art / TEXT("hud-seal-rim.png"), FVector2f(32));
    }
    ControlFocus = FSlateRoundedBoxBrush(FLinearColor::Transparent, 6.f, Color(TEXT("F4EAD1")), 2.f);
    SelectedTile = Tile;
    SelectedTile.SetNormal(Tile.Pressed).SetNormalForeground(Gold);
    Primary = Button;
    const auto DarkInk = Color(TEXT("211A0B"));
    const auto PrimaryEdge = Color(TEXT("BE933A"));
    Primary.SetNormal(FSlateRoundedBoxBrush(Color(TEXT("E9C264")), 6.f, PrimaryEdge, 1.f))
        .SetHovered(FSlateRoundedBoxBrush(Color(TEXT("F0CD77")), 6.f, PrimaryEdge, 1.f))
        .SetPressed(FSlateRoundedBoxBrush(Color(TEXT("D8AA46")), 6.f, PrimaryEdge, 1.f))
        .SetNormalForeground(DarkInk).SetHoveredForeground(DarkInk).SetPressedForeground(DarkInk);

    CrestContent = Button;
    CrestContent.SetNormal(None).SetHovered(None).SetPressed(None).SetDisabled(None)
        .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
    TArray<FString> States;
    FString Geometry;
    GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("MenuCrest"), States, GGameIni);
    GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("MenuCrestGeometry"), Geometry, GGameIni);
    TArray<FString> Dimensions;
    Geometry.ParseIntoArray(Dimensions, TEXT("|"));
    if (States.Num() == 4 && Dimensions.Num() == 3)
    {
        FSlateStyleSet Resources(TEXT("OpenLegend.Gildmoss.Controls"));
        const TCHAR* Names[] = {TEXT("normal"), TEXT("hover"), TEXT("pressed"), TEXT("unavailable")};
        for (const auto& Entry : States)
        {
            TArray<FString> Values;
            Entry.ParseIntoArray(Values, TEXT("|"));
            if (Values.Num() != 11) continue;
            const int32 Index = Algo::IndexOfByPredicate(Names, [&Values](const TCHAR* Name) { return Values[0] == Name; });
            if (Index == INDEX_NONE) continue;
            const FVector2f Size(FCString::Atof(*Values[1]), FCString::Atof(*Values[2]));
            const FMargin Slice(FCString::Atof(*Values[3]), FCString::Atof(*Values[4]),
                FCString::Atof(*Values[5]), FCString::Atof(*Values[6]));
            auto& Face = CrestFaces[Index];
            Face.Brush = FSlateBoxBrush(Art / (TEXT("crest-") + Values[0] + TEXT(".png")), Size, Slice);
            Face.Outset = FMargin(FCString::Atof(*Values[7]), FCString::Atof(*Values[8]),
                FCString::Atof(*Values[9]), FCString::Atof(*Values[10]));
            Resources.Set(FName(*Values[0]), new FSlateBrush(Face.Brush));
        }
        if (Algo::AllOf(CrestFaces, [](const FCrestFace& Face)
            { return Face.Brush.DrawAs == ESlateBrushDrawType::Box; }))
        {
            CrestDesignHeight = FCString::Atof(*Dimensions[0]);
            CrestOrnament = FSlateImageBrush(Art / TEXT("crest-ornament.png"),
                FVector2f(FCString::Atof(*Dimensions[1]), FCString::Atof(*Dimensions[2])));
            Resources.Set(TEXT("Ornament"), new FSlateBrush(CrestOrnament));
            Resources.Set(TEXT("SealRim"), new FSlateBrush(BrandRing));
            Resources.Set(TEXT("LauncherRim"), new FSlateBrush(LauncherRing));
            Resources.Set(TEXT("EntryBackdrop"), new FSlateBrush(EntryBackdrop));
            FSlateApplication::Get().GetRenderer()->LoadStyleResources(Resources);
        }
    }

    Field = FCoreStyle::Get().GetWidgetStyle<FEditableTextBoxStyle>("NormalEditableTextBox");
    Well = FSlateRoundedBoxBrush(WellColor, 6.f, Edge, 1.f);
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
    Progress.SetBackgroundImage(FSlateRoundedBoxBrush(Color(TEXT("0A0F09")), 3.f, Edge, 1.f))
        .SetFillImage(FSlateRoundedBoxBrush(FLinearColor::White, 3.f))
        .SetMarqueeImage(FSlateRoundedBoxBrush(Gold, 3.f));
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
