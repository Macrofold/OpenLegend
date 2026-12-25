#include "OpenLegendCharacterFrame.h"
#include "OpenLegendArt.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendGlass.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SMenuAnchor.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Notifications/SProgressBar.h"
#include "Net/OpenLegendSession.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/AssetManager.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "OpenLegendPreferences.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Input/SComboBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
using namespace OpenLegend;

// Gildmoss uses coral for critical readings. Only the world's projection declares one critical.
const FLinearColor ConditionDanger = FLinearColor::FromSRGBColor(FColor(240, 138, 118));

// The Character panel lists every quality. The world keeps the ones its statuses speak for, such
// as being cold, out of this small display.
TArray<FObject> HudAttributes(const FObject& Player)
{
    TArray<FObject> Shown;
    for (const auto& Entry : Array(Player, TEXT("attributes")))
    {
        const auto Attribute = Record(Entry);
        bool bShown = true;
        if (const auto Look = Object(Attribute, TEXT("presentation"))) Look->TryGetBoolField(TEXT("hud"), bShown);
        if (bShown) Shown.Add(Attribute);
    }
    return Shown;
}

struct FFrameCatalog
{
    TArray<FObject> Choices;
    FObject Current, Colors;
    FSimpleMulticastDelegate Changed;

    FFrameCatalog()
    {
        FString Json;
        TSharedPtr<FJsonObject> Catalog;
        if (!FFileHelper::LoadFileToString(Json, *(FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss/CharacterFrames.json")))
            || !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Json), Catalog) || !Catalog) return;
        Colors = Object(Catalog, TEXT("colors"));
        const FString Preferred = OpenLegendPreferences::String(TEXT("Interface.CharacterFrame"));
        for (const auto& Entry : Array(Catalog, TEXT("styles")))
        {
            const auto Frame = Record(Entry);
            Choices.Add(Frame);
            const auto Id = String(Frame, TEXT("id"));
            if (Id == Preferred || (!Current && Id == String(Catalog, TEXT("default")))) Current = Frame;
        }
        OpenLegendPreferences::Loaded().AddRaw(this, &FFrameCatalog::RestorePreference);
    }

    void RestorePreference()
    {
        const FString Preferred = OpenLegendPreferences::String(TEXT("Interface.CharacterFrame"));
        for (const auto& Choice : Choices)
            if (String(Choice, TEXT("id")) == Preferred && Choice != Current)
            {
                Current = Choice;
                Changed.Broadcast();
                break;
            }
    }

    static FFrameCatalog& Get() { static FFrameCatalog Catalog; return Catalog; }

    void Select(const FObject& Choice)
    {
        if (!Choice) return;
        OpenLegendPreferences::Set(TEXT("Interface.CharacterFrame"), String(Choice, TEXT("id")));
        if (Choice == Current) return;
        Current = Choice;
        Changed.Broadcast();
    }
};

FVector2D Pair(const FObject& Parent, const TCHAR* Key, int32 Offset = 0)
{
    const auto& Values = Array(Parent, Key);
    return Values.IsValidIndex(Offset + 1)
        ? FVector2D(Values[Offset]->AsNumber(), Values[Offset + 1]->AsNumber()) : FVector2D::ZeroVector;
}

struct FArtImage
{
    FString Path;
    TSharedPtr<FStreamableHandle> Handle;
    FSlateBrush Brush;
};

struct FCharacterPlateGeometry
{
    explicit FCharacterPlateGeometry(const FObject& Frame)
    {
        Size = Pair(Frame, TEXT("size"));
        StatusAt = Pair(Frame, TEXT("statuses"));
        StatusSize = Pair(Frame, TEXT("statuses"), 2);
        const auto NeedAt = Pair(Frame, TEXT("needs"));
        const auto NeedSize = Pair(Frame, TEXT("needs"), 2);
        const auto Portrait = Object(Frame, TEXT("portrait"));
        PortraitCentre = Pair(Portrait, TEXT("centre"));
        PortraitRadius = Pair(Portrait, TEXT("drawRadius"));
        const auto Lock = Object(Frame, TEXT("lockButton"));
        LockSource = LockCentre = Pair(Lock, TEXT("centre"));
        LockRim = NumberOr(Lock, TEXT("rimRadius"), 16);
        LockFace = NumberOr(Lock, TEXT("faceRadius"), 13);
        Header = FMath::Min(StatusAt.Y, FMath::CeilToDouble(FMath::Max(
            NeedAt.Y + NeedSize.Y + 4, PortraitCentre.Y + PortraitRadius.Y + 2)));
        HeaderArt = FMath::Max(Header, PortraitCentre.Y + PortraitRadius.Y + 16);
        bMovedLock = LockCentre.Y + LockRim > Header;
        if (bMovedLock) LockCentre = {NeedAt.X + NeedSize.X + LockRim + 8, NeedAt.Y + NeedSize.Y * .5};
        Width = FMath::Max(Size.X, FMath::CeilToDouble(LockCentre.X + LockRim + 2));
        BottomPadding = Size.Y - StatusAt.Y - StatusSize.Y;
    }

    FVector2D Size, StatusAt, StatusSize, PortraitCentre, PortraitRadius, LockSource, LockCentre;
    double Width, Header, HeaderArt, LockRim, LockFace, BottomPadding;
    bool bMovedLock;
};

// Only the chosen plate and permitted portrait are requested. Each handle
// keeps its loaded texture alive while this widget presents it.
class SCharacterPlate final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SCharacterPlate) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(FObject, Frame)
        SLATE_ARGUMENT(TSharedPtr<FStreamableHandle>, PreparedPlate)
        SLATE_ATTRIBUTE(bool, ShowStatus)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Frame = Args._Frame;
        Layout = FCharacterPlateGeometry(Frame);
        ShowStatus = Args._ShowStatus;
        Face.Brush = FSlateRoundedBoxBrush(FLinearColor::White);
        Plate.Brush.DrawAs = ESlateBrushDrawType::Image;
        Plate.Handle = Args._PreparedPlate;
        Plate.Brush.SetResourceObject(Cast<UTexture2D>(Plate.Handle->GetLoadedAsset()));
        ViewChanged = Args._Session->OnViewChanged.AddSP(SharedThis(this), &SCharacterPlate::Refresh);
        Refresh();
    }

    ~SCharacterPlate()
    {
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

    FVector2D ComputeDesiredSize(float) const override
    {
        return FVector2D(Layout.Width, Layout.HeaderArt);
    }

private:
    void LoadFace(const FString& Path)
    {
        if (Face.Path == Path) return;
        Face.Path = Path;
        Face.Brush.SetResourceObject(nullptr);
        Invalidate(EInvalidateWidgetReason::Paint);
        if (Face.Handle) Face.Handle->CancelHandle();
        Face.Handle.Reset();
        if (!Path.IsEmpty())
            Face.Handle = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Path),
                FStreamableDelegate::CreateSP(SharedThis(this), &SCharacterPlate::FaceReady));
    }

    void FaceReady()
    {
        if (Face.Handle) Face.Brush.SetResourceObject(Cast<UTexture2D>(Face.Handle->GetLoadedAsset()));
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    void Refresh()
    {
        const auto* Owner = Session.Get();
        const auto View = Owner ? Owner->GetView() : nullptr;
        const auto Player = Object(View, TEXT("player"));
        if (!Player)
        {
            Rows.Reset();
            LastPortrait.Reset();
            LastRelease.Reset();
            LastAttributes.Reset();
            LoadFace({});
            return;
        }
        const auto Portrait = Object(Player, TEXT("portrait"));
        const auto Release = Object(View, TEXT("presentationRelease"));
        if (LastPortrait != Portrait || LastRelease != Release)
        {
            LastPortrait = Portrait;
            LastRelease = Release;
            LoadFace(InstalledIllustrationPath(String(Portrait, TEXT("path")), Release));
        }
        const auto AttributesField = Player->TryGetField(TEXT("attributes"));
        if (LastAttributes == AttributesField) return;
        LastAttributes = AttributesField;
        const auto& Needs = Array(Frame, TEXT("rows"));
        const auto Attributes = HudAttributes(Player);
        Rows.Reset();
        // Fill the authored slots in projected order. The HUD tray owns the rest.
        for (int32 Index = 0; Index < FMath::Min(Needs.Num(), Attributes.Num()); ++Index)
            Rows.Emplace(Record(Needs[Index]), Attributes[Index]);
        Invalidate(EInvalidateWidgetReason::Paint);
    }

    int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out,
        int32 Layer, const FWidgetStyle& WidgetStyle, bool) const override
    {
        if (Layout.Size.GetMin() <= 0) return Layer;
        const double Height = Geometry.GetLocalSize().Y;
        const auto& Theme = FMenuStyle::Get();
        const auto* White = FCoreStyle::Get().GetBrush(TEXT("WhiteBrush"));
        const auto Area = [&](FVector2D At, FVector2D Size) {
            return Geometry.ToPaintGeometry(Size, FSlateLayoutTransform(At));
        };
        const auto Box = [&](int32 Depth, FVector2D At, FVector2D Size, const FSlateBrush* Brush, FLinearColor Tint) {
            FSlateDrawElement::MakeBox(Out, Layer + Depth, Area(At, Size), Brush, ESlateDrawEffect::None, Tint);
        };
        const auto Text = [&](int32 Depth, FVector2D At, const FString& Label, float Size, bool bCritical = false) {
            FSlateDrawElement::MakeText(Out, Layer + Depth, Area(At, FVector2D(300, 30)),
                Label, Theme.Body(Size), ESlateDrawEffect::None, OpenLegendConditionInk(bCritical));
        };
        const auto Slice = [&](FVector2D Source, FVector2D SourceSize, FVector2D At, FVector2D Size, bool bRound = false) {
            if (SourceSize.GetMin() <= 0 || Size.GetMin() <= 0) return;
            FSlateBrush Section = Plate.Brush;
            Section.SetUVRegion(FBox2d(Source / Layout.Size, (Source + SourceSize) / Layout.Size));
            if (bRound)
            {
                Section.DrawAs = ESlateBrushDrawType::RoundedBox;
                Section.OutlineSettings = FSlateBrushOutlineSettings(float(Size.GetMin() * .5));
            }
            Box(3, At, Size, &Section, FLinearColor::White);
        };
        Out.PushClip(FSlateClippingZone(Area(FVector2D::ZeroVector, FVector2D(Layout.Width, Height))));
        const auto Glass = [&](FVector2D At, FVector2D Size, const FSlateBrush* Backing, FLinearColor Tint) {
            Box(0, At, Size, Backing, Tint);
            PaintJadeNightLamp(Geometry.MakeChild(Size, FSlateLayoutTransform(At)), Out, Layer + 1, WidgetStyle);
        };
        Glass(Pair(Frame, TEXT("needs")), Pair(Frame, TEXT("needs"), 2), White, FLinearColor(0.018, 0.03, 0.022));
        const auto Portrait = Object(Frame, TEXT("portrait"));
        const auto Radius = Layout.PortraitRadius;
        const auto TopLeft = Layout.PortraitCentre - Radius;
        const auto* Brush = Face.Brush.GetResourceObject() ? &Face.Brush : Theme.Icon(TEXT("ui-character"));
        if (const auto Window = Object(Portrait, TEXT("windowClip")); Window && Radius.Y > 0
            && Brush && Brush->DrawAs != ESlateBrushDrawType::NoDrawType)
        {
            const double MinY = NumberOr(Window, TEXT("minY"), TopLeft.Y);
            const double MaxY = NumberOr(Window, TEXT("maxY"), TopLeft.Y + 2 * Radius.Y);
            const double MaxX = NumberOr(Window, TEXT("maxX"), TopLeft.X + 2 * Radius.X);
            Out.PushClip(FSlateClippingZone(Area({0, MinY}, {MaxX, MaxY - MinY})));
            // This window joins the left half of an ellipse to a square right half.
            // Stretch the square after rounding so the art's two radii stay independent.
            FSlateBrush Masked = *Brush;
            Masked.DrawAs = ESlateBrushDrawType::RoundedBox;
            Masked.OutlineSettings = FSlateBrushOutlineSettings(FVector4(Radius.Y, 0, 0, Radius.Y));
            const auto Shape = Geometry.ToPaintGeometry(FVector2f(2 * Radius.Y, 2 * Radius.Y),
                FSlateLayoutTransform(TopLeft), FSlateRenderTransform(FScale2D(Radius.X / Radius.Y, 1)),
                FVector2f::ZeroVector);
            FSlateDrawElement::MakeBox(Out, Layer + 2, Shape, &Masked, ESlateDrawEffect::None, FLinearColor::White);
            Out.PopClip();
        }
        else if (Brush) Box(2, TopLeft, Radius * 2., Brush, FLinearColor::White);
        const double PlateWidth = Layout.Size.X;
        const bool bStatusVisible = ShowStatus.Get();
        const double StripTop = bStatusVisible ? Layout.StatusAt.Y : Layout.Header;
        const FVector2D HeaderSize(PlateWidth, StripTop);
        Slice(FVector2D::ZeroVector, HeaderSize, FVector2D::ZeroVector, HeaderSize);
        if (Layout.HeaderArt > StripTop)
        {
            const auto CollarRadius = Radius + FVector2D(12);
            const auto Collar = Layout.PortraitCentre - CollarRadius;
            Out.PushClip(FSlateClippingZone(Area({0, StripTop}, {PlateWidth, Layout.HeaderArt - StripTop})));
            Slice(Collar.ComponentMax(FVector2D::ZeroVector), CollarRadius * 2., Collar, CollarRadius * 2., true);
            Out.PopClip();
        }
        if (bStatusVisible)
        {
            const double BottomCut = Layout.StatusAt.Y + Layout.StatusSize.Y - 8;
            const double BottomHeight = Layout.Size.Y - BottomCut;
            const double BottomAt = Height - BottomHeight;
            const double TrayHeight = FMath::Max(0., BottomAt - Layout.StatusAt.Y);
            const double LeftWidth = Layout.StatusAt.X;
            const double RightAt = LeftWidth + Layout.StatusSize.X;
            const bool bLockOutside = Layout.bMovedLock && Layout.LockSource.X > RightAt;
            const double CapWidth = bLockOutside ? FMath::Min(PlateWidth, RightAt + 4) : PlateWidth;
            Glass(Layout.StatusAt, {Layout.StatusSize.X, FMath::Max(0., Height - Layout.StatusAt.Y - Layout.BottomPadding)},
                &Theme.Hud, Theme.Hud.GetTint(WidgetStyle) * WidgetStyle.GetColorAndOpacityTint());
            // Only the quiet rails change height. The backing cap and portrait
            // use their original heights from the approved plate.
            const double SourceHeight = BottomCut - Layout.StatusAt.Y;
            Slice({0, Layout.StatusAt.Y}, {LeftWidth, SourceHeight}, {0, Layout.StatusAt.Y}, {LeftWidth, TrayHeight});
            if (bLockOutside)
                Slice({RightAt - 1, Layout.StatusAt.Y + 8}, {6, 4}, {RightAt - 1, Layout.StatusAt.Y}, {6, TrayHeight});
            else
                Slice({RightAt, Layout.StatusAt.Y}, {PlateWidth - RightAt, SourceHeight},
                    {RightAt, Layout.StatusAt.Y}, {PlateWidth - RightAt, TrayHeight});
            Slice({0, BottomCut}, {CapWidth, BottomHeight}, {0, BottomAt}, {CapWidth, BottomHeight});
        }
        if (Layout.bMovedLock)
        {
            const FVector2D LockRadius(Layout.LockRim);
            Slice(Layout.LockSource - LockRadius, LockRadius * 2., Layout.LockCentre - LockRadius, LockRadius * 2., true);
        }
        for (const auto& Row : Rows)
        {
            const auto& MeterLayout = Row.Key;
            const auto& Attribute = Row.Value;
            const auto Look = Object(Attribute, TEXT("presentation"));
            FString Icon = String(Look, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            if (const auto* Symbol = Theme.Icon(*Icon))
                Box(4, Pair(MeterLayout, TEXT("icon")), Pair(MeterLayout, TEXT("icon"), 2), Symbol, FLinearColor::White);
            const auto Track = Pair(MeterLayout, TEXT("track"));
            const auto Extent = Pair(MeterLayout, TEXT("track"), 2);
            double Value, Min, Max;
            if (Number(Attribute, TEXT("value"), Value) && Number(Attribute, TEXT("min"), Min)
                && Number(Attribute, TEXT("max"), Max) && Max > Min)
            {
                const bool bCritical = Bool(Attribute, TEXT("critical"));
                const auto ColorRole = String(Look, TEXT("color"));
                Box(4, Track, FVector2D(Extent.X * FMath::Clamp((Value - Min) / (Max - Min), 0., 1.), Extent.Y),
                    White, OpenLegendConditionMeterColor(ColorRole, bCritical));
                const auto ValueBox = Object(MeterLayout, TEXT("value"));
                Text(5, FVector2D(NumberOr(ValueBox, TEXT("x"), Track.X), NumberOr(ValueBox, TEXT("y"), Track.Y) - 3),
                    FText::AsNumber(FMath::RoundToInt(Value)).ToString(), 10, bCritical);
            }
            else Text(5, Track, String(Attribute, TEXT("name")), 10);
        }
        Out.PopClip();
        return Layer + 5;
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FDelegateHandle ViewChanged;
    FArtImage Plate, Face;
    FObject Frame, LastPortrait, LastRelease;
    FCharacterPlateGeometry Layout{nullptr};
    TAttribute<bool> ShowStatus;
    TSharedPtr<FJsonValue> LastAttributes;
    TArray<TPair<FObject, FObject>> Rows;
};

class SStatusTime final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SStatusTime) : _Tone(FLinearColor::White), _Size(32.f) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(FObject, Timing)
        SLATE_ARGUMENT(FLinearColor, Tone)
        SLATE_ARGUMENT(float, Size)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Expires = NumberOr(Args._Timing, TEXT("expiresAt"), 0);
        Duration = NumberOr(Args._Timing, TEXT("durationSeconds"), 0);
        Tone = Args._Tone;
        Size = Args._Size;
        SetVisibility(EVisibility::HitTestInvisible);
        ViewChanged = Args._Session->OnViewChanged.AddSP(SharedThis(this), &SStatusTime::Refresh);
        Refresh();
    }

    ~SStatusTime()
    {
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

private:
    FVector2D ComputeDesiredSize(float) const override { return FVector2D(Size); }

    void Refresh()
    {
        const auto Clock = Object(Session.IsValid() ? Session->GetView() : nullptr, TEXT("clock"));
        const double Seconds = NumberOr(Clock, TEXT("seconds"), Expires);
        const double Next = Duration > 0 ? FMath::Clamp((Expires - Seconds) / Duration, 0., 1.) : 0.;
        if (!FMath::IsNearlyEqual(Next, Fraction))
        {
            Fraction = Next;
            Invalidate(EInvalidateWidgetReason::Paint);
        }
    }

    int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Out,
        int32 Layer, const FWidgetStyle& Style, bool) const override
    {
        const float Centre = Size * .5f;
        const float Radius = Centre - 1;
        const auto Draw = [&](double Sweep, int32 Depth, float Width, float Opacity)
        {
            const int32 M = FMath::Max(1, FMath::CeilToInt(40 * Sweep));
            TArray<FVector2f> Points;
            Points.Reserve(M + 1);
            for (int32 I = 0; I <= M; ++I)
            {
                const double Angle = -PI / 2 - 2 * PI * Sweep * I / M;
                Points.Emplace(Centre + Radius * FMath::Cos(Angle), Centre + Radius * FMath::Sin(Angle));
            }
            FSlateDrawElement::MakeLines(Out, Layer + Depth, Geometry.ToPaintGeometry(), MoveTemp(Points),
                ESlateDrawEffect::None, Tone.CopyWithNewOpacity(Opacity) * Style.GetColorAndOpacityTint(), true, Width);
        };
        Draw(1., 0, 1.f, .3f);
        if (Fraction > 0.) Draw(Fraction, 1, 2.f, 1.f);
        return Layer + 1;
    }

    TWeakObjectPtr<UOpenLegendSession> Session;
    FDelegateHandle ViewChanged;
    FLinearColor Tone;
    double Expires = 0., Duration = 0., Fraction = 0.;
    float Size = 32.f;
};

const FSlateRoundedBoxBrush& StatusFace(const FString& Tone, bool bTimed, bool bInjury = false)
{
    const auto Color = [](const TCHAR* Hex) { return FLinearColor::FromSRGBColor(FColor::FromHex(Hex)); };
    static const auto Ground = Color(TEXT("0D130B"));
    static const FSlateRoundedBoxBrush Round(Ground);
    static const FSlateRoundedBoxBrush Good(Ground, 6.f, Color(TEXT("50915E")), 2.f);
    static const FSlateRoundedBoxBrush Bad(Ground, 6.f, Color(TEXT("B0564C")), 2.f);
    static const FSlateRoundedBoxBrush Special(Ground, 6.f, Color(TEXT("A68E5B")), 2.f);
    static const FSlateRoundedBoxBrush Neutral(Ground, 6.f, Color(TEXT("4E74B5")), 2.f);
    static const FSlateRoundedBoxBrush Injury(Ground, 6.f, ConditionDanger, 1.f);
    if (bTimed) return Round;
    if (bInjury) return Injury;
    if (Tone == TEXT("good")) return Good;
    if (Tone == TEXT("bad")) return Bad;
    if (Tone == TEXT("special")) return Special;
    return Neutral;
}

TSharedRef<SWidget> StatusButton(const TAttribute<FText>& Tip, const FString& Glyph, const FString& Tone,
    FSimpleDelegate Activate, FObject Timing = {}, UOpenLegendSession* Session = nullptr,
    float Size = 32.f, bool bInjury = false)
{
    const auto& Style = FMenuStyle::Get();
    const auto Anchor = SNew(SMenuAnchor).Method(EPopupMethod::UseCurrentWindow).ShowMenuBackground(false).OnGetMenuContent_Lambda([Tip, &Style] {
        return SNew(SJadePane).Padding(12)[SNew(STextBlock).Font(Style.Body(10.5f))
            .ColorAndOpacity(Style.Ink).WrapTextAt(260).Text(Tip)];
    });
    const auto Layers = SNew(SOverlay)
        + SOverlay::Slot()[SNew(SImage).Image(&StatusFace(Tone, Timing.IsValid(), bInjury))
            .Visibility(EVisibility::HitTestInvisible)]
        + SOverlay::Slot()[SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(0)
            .HAlign(HAlign_Center).VAlign(VAlign_Center).NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
            .AccessibleText(Tip).ToolTip(MakeJadeToolTip(Tip))
            .OnClicked_Lambda([Activate, Weak = TWeakPtr<SMenuAnchor>(Anchor)] {
                if (Activate.IsBound()) Activate.Execute();
                else if (const auto Menu = Weak.Pin()) Menu->SetIsOpen(Menu->ShouldOpenDueToClick());
                return FReply::Handled();
            })[SNew(SBox).WidthOverride(18).HeightOverride(18)[SNew(SImage).Image(Style.Icon(*Glyph))]]];
    if (Timing && Session)
        Layers->AddSlot()[SNew(SStatusTime).Session(Session).Timing(Timing).Size(Size)
            .Tone(StatusFace(Tone, false).OutlineSettings.Color.GetSpecifiedColor())];
    Anchor->SetContent(Layers);
    return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[Anchor];
}

TSharedRef<SWidget> EffectButton(UOpenLegendSession& Session, const FObject& Effect, FSimpleDelegate Activate, float Size)
{
    const auto Name = String(Effect, TEXT("label"));
    const auto Explanation = String(Effect, TEXT("explanation"));
    FString Icon = String(Effect, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
    if (Icon.IsEmpty()) Icon = TEXT("ui-condition");
    const auto Timing = Object(Effect, TEXT("timing"));
    const auto Tip = TAttribute<FText>::CreateLambda([Owner = TWeakObjectPtr<UOpenLegendSession>(&Session), Timing, Name, Explanation] {
        FString Words = Explanation.IsEmpty() ? Name : Name + TEXT("\n") + Explanation;
        if (const auto Clock = Object(Owner.IsValid() ? Owner->GetView() : nullptr, TEXT("clock")); Clock && Timing)
        {
            const double Rate = NumberOr(Clock, TEXT("baseRatio"), 1) * NumberOr(Clock, TEXT("speed"), 1);
            const double Left = FMath::Max(0., NumberOr(Timing, TEXT("expiresAt"), 0) - NumberOr(Clock, TEXT("seconds"), 0));
            if (Rate > 0) Words += FString::Printf(TEXT("\n%s%lld seconds at the current speed"),
                Bool(Clock, TEXT("paused")) ? TEXT("Paused; ") : TEXT(""), FMath::CeilToInt(Left / Rate));
        }
        return FText::FromString(Words);
    });
    return StatusButton(Tip, Icon, String(Effect, TEXT("tone")), Activate, Timing, &Session, Size);
}

class SCharacterPlateScaleBox final : public SScaleBox
{
    float GetRelativeLayoutScale(int32 ChildIndex, float LayoutScaleMultiplier) const override
    {
        // A newly mounted plate can inherit zero width for one pass. Slate skips
        // painting it then, but still needs a positive scale to measure its text.
        const float Scale = SScaleBox::GetRelativeLayoutScale(ChildIndex, LayoutScaleMultiplier);
        return FMath::IsNearlyZero(Scale) ? 1.f : Scale;
    }
};

class SConditionHud final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SConditionHud) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenCharacter)
        SLATE_EVENT(FSimpleDelegate, TogglePerspective)
        SLATE_ATTRIBUTE(bool, Locked)
        SLATE_ATTRIBUTE(bool, Narrow)
        SLATE_ATTRIBUTE(float, PlainWidth)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Open = Args._OpenCharacter;
        Toggle = Args._TogglePerspective;
        Locked = Args._Locked;
        Narrow = Args._Narrow;
        PlainWidth = Args._PlainWidth;
        ChildSlot[SAssignNew(Content, SBox)];
        ViewChanged = Args._Session->OnViewChanged.AddSP(SharedThis(this), &SConditionHud::Refresh);
        FrameChanged = FFrameCatalog::Get().Changed.AddSP(SharedThis(this), &SConditionHud::Refresh);
        Refresh();
    }

    ~SConditionHud()
    {
        StopPreparingFrame();
        FFrameCatalog::Get().Changed.Remove(FrameChanged);
        if (auto* Owner = Session.Get()) Owner->OnViewChanged.Remove(ViewChanged);
    }

    FVector2D FittedSize() const
    {
        if (LastHudFrame) return GetDesiredSize();
        return FVector2D::ZeroVector;
    }

private:
    struct FMeter
    {
        TSharedPtr<SHorizontalBox> Row;
        TSharedPtr<SImage> Icon;
        TSharedPtr<SBox> Track;
        TSharedPtr<SProgressBar> Bar;
        TSharedPtr<STextBlock> Name, Value;
        FObject Data;
    };

    TSharedRef<SWidget> Plain(FOnClicked Click)
    {
        const auto& Style = FMenuStyle::Get();
        return SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[
                SNew(SBox).WidthOverride_Lambda([this] { return FOptionalSize(PlainWidth.Get()); })[
                    SNew(SJadePane).Padding(12)[SNew(SVerticalBox)
                        + SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[
                                SNew(SMenuToggleButton).ButtonStyle(&Style.Quiet).ContentPadding(0).OnClicked(Click)
                                .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
                                .AccessibleText(FText::FromString(TEXT("Character (C)")))
                                .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Character (C)"))))[
                                    SAssignNew(Portrait, SBox).WidthOverride(64).HeightOverride(64)]]
                            + SHorizontalBox::Slot().FillWidth(1).Padding(12, 0, 0, 0)[SAssignNew(Meters, SVerticalBox)]]
                        + SVerticalBox::Slot().AutoHeight()[SAssignNew(Effects, SBox)]]]]
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this] { return FMargin(Narrow.Get() ? 8.f : 16.f, 0, 0, 0); }))[
                    LockButton(32)];
    }

    TSharedRef<SWidget> Artwork(const FObject& Frame, FOnClicked Click, TSharedPtr<FStreamableHandle> PreparedPlate)
    {
        const FCharacterPlateGeometry Shape(Frame);
        const auto At = Shape.PortraitCentre - Shape.PortraitRadius;
        const TWeakPtr<SConditionHud> Weak = SharedThis(this);
        const auto HasTray = TAttribute<bool>::CreateLambda([Weak] {
            const auto Owner = Weak.Pin();
            return Owner && (Owner->bHasEffects || Owner->bHasExtraMeters);
        });
        const auto ExtraMeterVisibility = TAttribute<EVisibility>::CreateLambda([Weak] {
            const auto Owner = Weak.Pin();
            return Owner && Owner->bHasExtraMeters ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        });
        const auto EffectVisibility = TAttribute<EVisibility>::CreateLambda([Weak] {
            const auto Owner = Weak.Pin();
            return Owner && Owner->bHasEffects ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
        });
        const auto CharacterLabel = FText::FromString(TEXT("Character (C)"));
        const auto Plate = SNew(SOverlay)
            + SOverlay::Slot()[SNew(SCharacterPlate).Session(Session.Get()).Frame(Frame)
                .PreparedPlate(MoveTemp(PreparedPlate)).ShowStatus(HasTray).Visibility(EVisibility::HitTestInvisible)]
            + SOverlay::Slot()[SNew(SVerticalBox).Visibility(EVisibility::SelfHitTestInvisible)
                + SVerticalBox::Slot().AutoHeight()[SNew(SBox).HeightOverride_Lambda([HasTray, Shape] {
                    return FOptionalSize(HasTray.Get() ? Shape.StatusAt.Y : Shape.HeaderArt);
                }).Visibility(EVisibility::HitTestInvisible)]
                + SVerticalBox::Slot().AutoHeight().Padding(Shape.StatusAt.X, 0, 0, Shape.BottomPadding)
                    .HAlign(HAlign_Left)[SNew(SBox).WidthOverride(Shape.StatusSize.X)
                        .Visibility_Lambda([HasTray] {
                            return HasTray.Get() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;
                        })[SNew(SVerticalBox).Visibility(EVisibility::SelfHitTestInvisible)
                        + SVerticalBox::Slot().AutoHeight()[SNew(SBox).Padding(FMargin(14, 8))
                            .Visibility(ExtraMeterVisibility)[SAssignNew(Meters, SVerticalBox)]]
                        + SVerticalBox::Slot().AutoHeight()[SAssignNew(Effects, SBox).Visibility(EffectVisibility)]]]]
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(At.X, At.Y, 0, 0)[
                SNew(SBox).WidthOverride(Shape.PortraitRadius.X * 2).HeightOverride(Shape.PortraitRadius.Y * 2)[
                    SNew(SMenuToggleButton).ButtonStyle(&FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder")).ContentPadding(0)
                    .AccessibleText(CharacterLabel).ToolTip(MakeJadeToolTip(CharacterLabel)).OnClicked(Click)]]
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(Shape.LockCentre.X - Shape.LockFace, Shape.LockCentre.Y - Shape.LockFace, 0, 0)[
                LockButton(Shape.LockFace * 2)];
        for (const auto& Entry : Array(Frame, TEXT("rows")))
        {
            const auto Row = Record(Entry);
            const auto Icon = Pair(Row, TEXT("icon"));
            const auto IconSize = Pair(Row, TEXT("icon"), 2);
            const auto Track = Pair(Row, TEXT("track"));
            const auto TrackSize = Pair(Row, TEXT("track"), 2);
            const auto Value = Object(Row, TEXT("value"));
            const FVector2D ValueAt(NumberOr(Value, TEXT("x"), 0), NumberOr(Value, TEXT("y"), 0));
            const FVector2D ValueSize(NumberOr(Value, TEXT("w"), 0), NumberOr(Value, TEXT("h"), 0));
            const auto Start = Icon.ComponentMin(Track).ComponentMin(ValueAt);
            const auto End = (Icon + IconSize).ComponentMax(Track + TrackSize).ComponentMax(ValueAt + ValueSize);
            auto Hit = SNew(SBox).WidthOverride(End.X - Start.X).HeightOverride(End.Y - Start.Y);
            Plate->AddSlot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(Start.X, Start.Y, 0, 0)[Hit];
            ArtworkNeeds.Emplace(Hit, nullptr);
        }
        // The HUD supplies the regular scale. Only squeeze the whole fitted
        // piece further when a compact viewport is narrower than the plate.
        return SNew(SCharacterPlateScaleBox).HAlign(HAlign_Left).VAlign(VAlign_Top)
            .Stretch(EStretch::ScaleToFitX).StretchDirection(EStretchDirection::DownOnly)
            [SNew(SBox).WidthOverride(Shape.Width)[Plate]];
    }

    void StopPreparingFrame()
    {
        if (PendingPlate) PendingPlate->CancelHandle();
        PendingPlate.Reset();
    }

    void Mount(const FObject& Frame, TSharedPtr<FStreamableHandle> Texture = {})
    {
        LastHudFrame = Frame;
        bReady = true;
        bHasEffects = false;
        bHasExtraMeters = false;
        LastAttributes.Reset();
        LastEffects.Reset();
        LastScars.Reset();
        LastPortrait.Reset();
        LastRelease.Reset();
        bPortraitPresented = false;
        NeedRows.Reset();
        ArtworkNeeds.Reset();
        Portrait.Reset();
        Meters.Reset();
        Effects.Reset();
        const auto Click = FOnClicked::CreateLambda([Go = Open] { Go.ExecuteIfBound(); return FReply::Handled(); });
        Content->SetContent(Frame ? Artwork(Frame, Click, MoveTemp(Texture)) : Plain(Click));
    }

    void FramePrepared(FObject Frame)
    {
        if (RequestedFrame != Frame || !PendingPlate) return;
        auto Texture = MoveTemp(PendingPlate);
        if (!Cast<UTexture2D>(Texture->GetLoadedAsset())) return;
        Mount(Frame, MoveTemp(Texture));
        Refresh();
    }

    void PrepareFrame(const FObject& Frame)
    {
        if (Frame == RequestedFrame) return;
        StopPreparingFrame();
        RequestedFrame = Frame;
        if (Frame == LastHudFrame) return;
        if (!Frame)
        {
            Mount(nullptr);
            return;
        }
        const auto Path = String(Frame, TEXT("texture"));
        if (!Path.IsEmpty()) PendingPlate = UAssetManager::GetStreamableManager().RequestAsyncLoad(FSoftObjectPath(Path),
            FStreamableDelegate::CreateSP(SharedThis(this), &SConditionHud::FramePrepared, Frame));
    }

    void Refresh()
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Player = Object(View, TEXT("player"));
        const auto Scope = String(Object(View, TEXT("access")), TEXT("scope"));
        const auto ActorId = String(Player, TEXT("id"));
        const auto World = String(View, TEXT("worldId"));
        const auto Timeline = String(View, TEXT("saveTimeline"));
        const bool bNewOwner = !SameWireText(LastScope, Scope) || !SameWireText(LastActor, ActorId)
            || !SameWireText(LastWorld, World) || !SameWireText(LastTimeline, Timeline);
        if (bNewOwner || !Player)
        {
            StopPreparingFrame();
            RequestedFrame.Reset();
            LastHudFrame.Reset();
            Content->SetContent(SNullWidget::NullWidget);
            Portrait.Reset();
            Meters.Reset();
            Effects.Reset();
            NeedRows.Reset();
            ArtworkNeeds.Reset();
            LastPortrait.Reset();
            LastRelease.Reset();
            LastScope = Scope;
            LastActor = ActorId;
            LastWorld = World;
            LastTimeline = Timeline;
            bReady = false;
        }
        if (!Player || Scope.IsEmpty()) return;
        if (!bReady) Mount(nullptr);
        PrepareFrame(FFrameCatalog::Get().Current);
        if (!LastHudFrame)
        {
            const auto PortraitData = Object(Player, TEXT("portrait"));
            const auto Release = Object(View, TEXT("presentationRelease"));
            if (!bPortraitPresented || LastPortrait != PortraitData || LastRelease != Release)
            {
                bPortraitPresented = true;
                LastPortrait = PortraitData;
                LastRelease = Release;
                const auto Picture = MakePlayerPortrait(PortraitData, Release, 64);
                Portrait->SetContent(Picture == SNullWidget::NullWidget
                    ? StaticCastSharedRef<SWidget>(SNew(SBox).HAlign(HAlign_Center).VAlign(VAlign_Center)[
                        SNew(SBox).WidthOverride(30).HeightOverride(30)[SNew(SImage).Image(FMenuStyle::Get().Icon(TEXT("ui-character")))]])
                    : Picture);
            }
        }
        if (const auto Attributes = Player->TryGetField(TEXT("attributes")); LastAttributes != Attributes)
        {
            LastAttributes = Attributes;
            if (LastHudFrame) RefreshArtworkTips(Player);
            RefreshMeters(Player, LastHudFrame ? ArtworkNeeds.Num() : 0);
        }
        const auto States = Player->TryGetField(TEXT("statusEffects"));
        const auto Scars = Player->TryGetField(TEXT("scars"));
        if (States == LastEffects && Scars == LastScars) return;
        LastEffects = States;
        LastScars = Scars;
        const auto Tray = MakeOpenLegendStatusTray(*Session.Get(), Player, Open, true,
            Object(LastHudFrame, TEXT("statusLayout")), Pair(LastHudFrame, TEXT("statuses"), 2).X);
        bHasEffects = Tray != SNullWidget::NullWidget;
        if (!bHasEffects || LastHudFrame) Effects->SetContent(Tray);
        else Effects->SetContent(SNew(SVerticalBox)
            + SVerticalBox::Slot().AutoHeight().Padding(0, 8)[SNew(SBox).HeightOverride(1)[
                SNew(SImage).Image(&FMenuStyle::Get().Divider)]]
            + SVerticalBox::Slot().AutoHeight()[Tray]);
    }

    void RefreshMeters(const FObject& Player, int32 FirstRow)
    {
        const auto Entries = HudAttributes(Player);
        const int32 Count = FMath::Max(0, Entries.Num() - FirstRow);
        bHasExtraMeters = LastHudFrame.IsValid() && Count > 0;
        const auto& Style = FMenuStyle::Get();
        if (Count != NeedRows.Num())
        {
            Meters->ClearChildren();
            NeedRows.Reset(Count);
            for (int32 I = 0; I < Count; ++I)
            {
                auto& Meter = NeedRows.AddDefaulted_GetRef();
                Meter.Bar = MakeOpenLegendConditionBar();
                Meters->AddSlot().AutoHeight()[SNew(SBox).MinDesiredHeight(16)[SAssignNew(Meter.Row, SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).WidthOverride(14).HeightOverride(14)[
                        SAssignNew(Meter.Icon, SImage)]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8, 0)[
                        SAssignNew(Meter.Track, SBox).HeightOverride(6)[Meter.Bar.ToSharedRef()]]
                    + SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center).Padding(8, 0)[
                        SAssignNew(Meter.Name, STextBlock).Font(Style.Body(9.75f)).OverflowPolicy(ETextOverflowPolicy::Ellipsis)]
                    + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(SBox).MinDesiredWidth(24)[
                        SAssignNew(Meter.Value, STextBlock).Font(Style.Action(9.75f)).Justification(ETextJustify::Right)]]]];
            }
        }
        for (int32 I = 0; I < Count; ++I)
        {
            auto& Meter = NeedRows[I];
            const auto Data = Entries[FirstRow + I];
            if (Data == Meter.Data) continue;
            Meter.Data = Data;
            const auto Look = Object(Data, TEXT("presentation"));
            const FString Name = String(Data, TEXT("name"));
            const FString Symbol = String(Look, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
            double Value, Min, Max;
            const bool bHasTrack = SameWireText(String(Data, TEXT("display")), TEXT("meter"))
                && Number(Data, TEXT("value"), Value) && Number(Data, TEXT("min"), Min)
                && Number(Data, TEXT("max"), Max) && Max > Min;
            FString Display = bHasTrack ? FText::AsNumber(FMath::RoundToInt(Value)).ToString() : String(Data, TEXT("value"));
            const FString Unit = String(Data, TEXT("unit"));
            if (!Unit.IsEmpty() && !Display.IsEmpty()) Display += TEXT(" ") + Unit;
            if (Display.IsEmpty()) Display = TEXT("Unknown");
            const bool bCritical = Bool(Data, TEXT("critical"));
            Meter.Icon->SetImage(Style.Icon(*Symbol));
            Meter.Track->SetVisibility(bHasTrack ? EVisibility::HitTestInvisible : EVisibility::Collapsed);
            Meter.Name->SetVisibility(bHasTrack ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
            if (bHasTrack) UpdateOpenLegendConditionBar(*Meter.Bar, (Value - Min) / (Max - Min), String(Look, TEXT("color")), bCritical);
            else Meter.Name->SetText(FText::FromString(Name));
            Meter.Value->SetColorAndOpacity(OpenLegendConditionInk(bCritical));
            Meter.Value->SetText(FText::FromString(Display));
            Meter.Row->SetToolTip(MakeOpenLegendConditionTip(Data, Display));
        }
    }

    void RefreshArtworkTips(const FObject& Player)
    {
        const auto Entries = HudAttributes(Player);
        for (int32 Index = 0; Index < ArtworkNeeds.Num(); ++Index)
        {
            auto& Need = ArtworkNeeds[Index];
            const auto Data = Entries.IsValidIndex(Index) ? Entries[Index] : nullptr;
            if (Need.Value == Data) continue;
            Need.Value = Data;
            if (!Data)
            {
                Need.Key->SetToolTip(nullptr);
                continue;
            }
            double NumberValue;
            FString Display = Number(Data, TEXT("value"), NumberValue)
                ? FText::AsNumber(FMath::RoundToInt(NumberValue)).ToString() : String(Data, TEXT("value"));
            if (const auto Unit = String(Data, TEXT("unit")); !Unit.IsEmpty()) Display += TEXT(" ") + Unit;
            Need.Key->SetToolTip(MakeOpenLegendConditionTip(Data, Display));
        }
    }
    TSharedRef<SWidget> LockButton(float Size)
    {
        const auto& S=FMenuStyle::Get();
        const auto Hint=TAttribute<FText>::CreateLambda([Value=Locked]{return FText::FromString(
            Value.Get()?TEXT("Unlock camera angle"):TEXT("Lock camera angle"));});
        const auto Button = SNew(SMenuToggleButton).ButtonStyle(&S.Tile)
            .AccessibleText(Hint).ToolTip(MakeJadeToolTip(Hint)).ContentPadding(5)
            .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
            .OnClicked_Lambda([Go=Toggle]{Go.ExecuteIfBound();return FReply::Handled();})
            [SNew(SImage).Image_Lambda([Value=Locked]{return FMenuStyle::Get().Icon(TEXT("ui-lock-perspective"),Value.Get());})];
        Button->SetAppearPressed(Locked);
        return SNew(SBox).WidthOverride(Size).HeightOverride(Size)[Button];
    }
    FSimpleDelegate Toggle;
    TAttribute<bool> Locked, Narrow;
    TAttribute<float> PlainWidth;
    FObject LastHudFrame, RequestedFrame;
    TSharedPtr<FStreamableHandle> PendingPlate;
    FString LastScope, LastActor, LastWorld, LastTimeline;
    FDelegateHandle ViewChanged, FrameChanged;
    TWeakObjectPtr<UOpenLegendSession> Session;
    FSimpleDelegate Open;
    TSharedPtr<SBox> Content, Portrait, Effects;
    TSharedPtr<SVerticalBox> Meters;
    TArray<FMeter> NeedRows;
    TArray<TPair<TSharedPtr<SBox>, FObject>> ArtworkNeeds;
    FObject LastPortrait,LastRelease;
    TSharedPtr<FJsonValue> LastAttributes,LastEffects,LastScars;
    bool bReady=false,bHasEffects=false,bPortraitPresented=false;
    bool bHasExtraMeters = false;
};

TSharedRef<SWidget> FrameName(const FObject& Frame)
{
    return SNew(STextBlock).Font(FMenuStyle::Get().Body(14)).ColorAndOpacity(FMenuStyle::Get().Ink)
        .Text(FText::FromString(String(Frame, TEXT("name"))));
}
}

FLinearColor OpenLegendConditionMeterColor(const FString& Role, bool bCritical)
{
    if (bCritical) return ConditionDanger;
    const auto Color = String(FFrameCatalog::Get().Colors, *Role);
    return Color.IsEmpty() ? FMenuStyle::Get().Gold : FLinearColor::FromSRGBColor(FColor::FromHex(Color));
}

TSharedRef<SWidget> MakeOpenLegendInjuryIcon(const OpenLegend::FObject& Injury, FSimpleDelegate OpenCharacter, float Size)
{
    const FString Name = String(Injury, TEXT("name"));
    if (Name.IsEmpty()) return SNullWidget::NullWidget;
    TArray<FString> Details{ Name };
    const FString Description = String(Injury, TEXT("description"));
    if (!Description.IsEmpty()) Details.Add(Description);
    double Remaining;
    if (Number(Injury, TEXT("treatmentsRemaining"), Remaining))
        Details.Add(FString::Printf(TEXT("Treatments remaining: %s"), *FText::AsNumber(Remaining).ToString()));
    const FText Words = FText::FromString(FString::Join(Details, TEXT("\n")));
    FString Icon = String(Injury, TEXT("icon")).Replace(TEXT("."), TEXT("-"));
    if (Icon.IsEmpty()) Icon = TEXT("ui-condition");
    return StatusButton(Words, Icon, {}, OpenCharacter, {}, nullptr, Size, true);
}

TSharedRef<SWidget> MakeOpenLegendStatusTray(UOpenLegendSession& Session, const FObject& Player,
    FSimpleDelegate OpenCharacter, bool bIncludeInjuries, const FObject& Layout, float Width)
{
    TArray<FObject> Lasting, Timed, Injuries;
    for (const auto& Entry : Array(Player, TEXT("statusEffects")))
    {
        const auto Effect = Record(Entry);
        if (!String(Effect, TEXT("label")).IsEmpty())
            (Object(Effect, TEXT("timing")) ? Timed : Lasting).Add(Effect);
    }
    if (bIncludeInjuries)
        for (const auto& Entry : Array(Player, TEXT("scars")))
        {
            const auto Injury = Record(Entry);
            if (!String(Injury, TEXT("name")).IsEmpty()) Injuries.Add(Injury);
        }
    const int32 LastingCount = Lasting.Num() + Injuries.Num();
    const int32 Total = LastingCount + Timed.Num();
    if (!Total) return SNullWidget::NullWidget;
    const int32 Capacity = FMath::Clamp(FMath::RoundToInt(NumberOr(Layout, TEXT("capacity"), Total)), 1, Total);
    const int32 LastingLimit = FMath::Min(LastingCount, Capacity - (Timed.IsEmpty() ? 0 : 1));
    const int32 TimedLimit = FMath::Min(Timed.Num(), Capacity - LastingLimit);
    const float Cell = NumberOr(Layout, TEXT("cell"), 32);
    const auto& Style = FMenuStyle::Get();
    auto Groups = SNew(SVerticalBox);
    if (LastingLimit)
    {
        auto Group = SNew(SWrapBox).PreferredSize(Width > 0 ? Width : 240).UseAllottedSize(true).InnerSlotPadding(FVector2D(4));
        const int32 Effects = FMath::Min(Lasting.Num(), LastingLimit);
        for (int32 Index = 0; Index < Effects; ++Index)
            Group->AddSlot()[EffectButton(Session, Lasting[Index], OpenCharacter, Cell)];
        for (int32 Index = 0; Index < LastingLimit - Effects; ++Index)
            Group->AddSlot()[MakeOpenLegendInjuryIcon(Injuries[Index], OpenCharacter, Cell)];
        Groups->AddSlot().AutoHeight()[Group];
    }
    if (TimedLimit)
    {
        if (LastingLimit) Groups->AddSlot().AutoHeight().Padding(0, 6)[SNew(SBox).HeightOverride(1)[SNew(SImage).Image(&Style.Divider)]];
        auto Group = SNew(SWrapBox).PreferredSize(Width > 0 ? Width : 240).UseAllottedSize(true).InnerSlotPadding(FVector2D(4));
        for (int32 Index = 0; Index < TimedLimit; ++Index)
            Group->AddSlot()[EffectButton(Session, Timed[Index], OpenCharacter, Cell)];
        Groups->AddSlot().AutoHeight()[Group];
    }
    if (const int32 Hidden = Total - LastingLimit - TimedLimit; Hidden > 0)
        Groups->AddSlot().AutoHeight().HAlign(HAlign_Left).Padding(0, 4, 0, 0)[SNew(SButton).ButtonStyle(&Style.Quiet)
            .TextStyle(&Style.ControlLabel).Text(FText::Format(
                FText::FromString(Hidden == 1 ? TEXT("{0} more condition") : TEXT("{0} more conditions")), FText::AsNumber(Hidden)))
            .OnClicked_Lambda([OpenCharacter] { OpenCharacter.ExecuteIfBound(); return FReply::Handled(); })];
    return Groups;
}

TSharedRef<IToolTip> MakeOpenLegendConditionTip(const OpenLegend::FObject& Attribute, const FString& DisplayValue)
{
    using namespace OpenLegend;
    const auto& Style = FMenuStyle::Get();
    auto Rows = SNew(SVerticalBox);
    Rows->AddSlot().AutoHeight()[SNew(SHorizontalBox)
        + SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(Style.Body(13)).Text(FText::FromString(String(Attribute, TEXT("name"))))]
        + SHorizontalBox::Slot().AutoWidth().Padding(8, 0)[SNew(STextBlock).TextStyle(&Style.Label).Text(FText::FromString(DisplayValue))]];
    const auto Detail = [&](const FString& Text, FLinearColor Ink)
    {
        if (!Text.IsEmpty()) Rows->AddSlot().AutoHeight().Padding(0, 4, 0, 0)[SNew(STextBlock)
            .TextStyle(&Style.Label).ColorAndOpacity(Ink).AutoWrapText(true).Text(FText::FromString(Text))];
    };
    double Min, Max;
    if (Number(Attribute, TEXT("min"), Min) && Number(Attribute, TEXT("max"), Max))
    {
        const auto Unit = String(Attribute, TEXT("unit"));
        const auto Suffix = Unit.IsEmpty() ? FString() : TEXT(" ") + Unit;
        Detail(FString::Printf(TEXT("Range: %s%s to %s%s"), *FText::AsNumber(Min).ToString(), *Suffix,
            *FText::AsNumber(Max).ToString(), *Suffix), Style.Muted);
    }
    Detail(String(Attribute, TEXT("condition")), OpenLegendConditionInk(Bool(Attribute, TEXT("critical"))));
    Detail(String(Attribute, TEXT("meaning")), Style.Muted);
    return WrapJadeToolTip(SNew(SBox).WidthOverride(268)[Rows]);
}

FLinearColor OpenLegendConditionInk(bool bCritical)
{
    return bCritical ? ConditionDanger : OpenLegend::FMenuStyle::Get().Ink;
}

TSharedRef<SWidget> MakeOpenLegendConditionMeter(double Fraction, const FString& ColorRole, bool bCritical)
{
    const auto Bar = MakeOpenLegendConditionBar();
    UpdateOpenLegendConditionBar(*Bar, Fraction, ColorRole, bCritical);
    return SNew(SBox).HeightOverride(6)[Bar];
}

TSharedRef<SProgressBar> MakeOpenLegendConditionBar()
{
    static const FSlateRoundedBoxBrush Fill(FLinearColor::White, 3.f);
    return SNew(SProgressBar).Percent(0.f).BarFillStyle(EProgressBarFillStyle::Scale)
        .FillImage(&Fill).BorderPadding(FVector2D::ZeroVector);
}

void UpdateOpenLegendConditionBar(SProgressBar& Bar, double Fraction, const FString& ColorRole, bool bCritical)
{
    static const auto Base = FLinearColor::FromSRGBColor(FColor(12, 16, 13));
    static const FSlateRoundedBoxBrush Track(Base, 3.f);
    static const FSlateRoundedBoxBrush WarningTrack(Base, 3.f, ConditionDanger, 1.f);
    Bar.SetPercent(TOptional<float>(FMath::Clamp(float(Fraction), 0.f, 1.f)));
    Bar.SetBackgroundImage(bCritical ? &WarningTrack : &Track);
    Bar.SetFillColorAndOpacity(OpenLegendConditionMeterColor(ColorRole, bCritical));
}

TSharedRef<SWidget> MakeOpenLegendCharacterHud(UOpenLegendSession& Session, FSimpleDelegate OpenCharacter,
    FSimpleDelegate TogglePerspective, TAttribute<bool> Locked, TAttribute<bool> Narrow, TAttribute<float> PlainWidth)
{
    return SNew(SConditionHud).Session(&Session).OpenCharacter(OpenCharacter)
        .TogglePerspective(TogglePerspective).Locked(Locked).Narrow(Narrow).PlainWidth(PlainWidth);
}

FVector2D OpenLegendFittedCharacterHudSize(const SWidget& CharacterHud)
{
    return static_cast<const SConditionHud&>(CharacterHud).FittedSize();
}

TSharedRef<SWidget> MakeOpenLegendCharacterFrameSelector()
{
    using namespace OpenLegend;
    auto& Catalog = FFrameCatalog::Get();
    return SNew(SHorizontalBox)
        + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0, 0, 12, 0)
            [SNew(STextBlock).Text(FText::FromString(TEXT("Character frame"))).TextStyle(&FMenuStyle::Get().Label)]
        + SHorizontalBox::Slot().AutoWidth()[SNew(SComboBox<FObject>).ComboBoxStyle(&FMenuStyle::Get().Combo)
            .ItemStyle(&FMenuStyle::Get().ChoiceRow).ScrollBarStyle(&FMenuStyle::Get().ScrollBar).OptionsSource(&Catalog.Choices)
            .InitiallySelectedItem(Catalog.Current).OnGenerateWidget_Lambda([](FObject Choice) { return FrameName(Choice); })
            .OnSelectionChanged_Lambda([](FObject Choice, ESelectInfo::Type) { FFrameCatalog::Get().Select(Choice); })
            [SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text_Lambda([] {
                return FText::FromString(String(FFrameCatalog::Get().Current, TEXT("name")));
            })]];
}
