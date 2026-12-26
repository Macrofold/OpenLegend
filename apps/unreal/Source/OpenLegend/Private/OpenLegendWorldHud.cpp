#include "OpenLegendWorldHud.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMap.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendScene.h"
#include "OpenLegendSettings.h"
#include "OpenLegendWeather.h"
#include "Net/OpenLegendSession.h"
#include "Brushes/SlateImageBrush.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "Math/TransformCalculus2D.h"
#include "Misc/App.h"
#include "Styling/SlateStyle.h"
#include "Rendering/SlateRenderer.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Slate/SceneViewport.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/Layout/SScaleBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;
namespace
{
class SBodyHealthHud final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SBodyHealthHud) {} SLATE_END_ARGS()

    void Construct(const FArguments&, APlayerController* InPlayer, AOpenLegendScene* InScene)
    {
        Player = InPlayer;
        Scene = InScene;
        SetVisibility(EVisibility::HitTestInvisible);
        // The live camera and rendered pose can move without any new health data.
        ForceVolatile(true);
    }

private:
    TWeakObjectPtr<APlayerController> Player;
    TWeakObjectPtr<AOpenLegendScene> Scene;

    FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    int32 OnPaint(const FPaintArgs&, const FGeometry& Geometry, const FSlateRect&, FSlateWindowElementList& Elements,
        int32 Layer, const FWidgetStyle& WidgetStyle, bool) const override
    {
        const auto* Owner = Player.Get();
        const auto* WorldScene = Scene.Get();
        if (!WorldScene || !WorldScene->HasBodyHealthBars()) return Layer;
        const auto* World = Owner ? Owner->GetWorld() : nullptr;
        const auto* Client = World ? World->GetGameViewport() : nullptr;
        const auto* Viewport = Client ? Client->GetGameViewport() : nullptr;
        if (!Viewport || Viewport->GetSizeXY().GetMin() <= 0) return Layer;

        const FGeometry& ViewportGeometry = Viewport->GetCachedGeometry();
        const auto Scale = UE::Slate::Viewport::GetViewportLocalToPixelScale(ViewportGeometry, FVector2D(Viewport->GetSizeXY()));
        const FVector2D Size(54, 4);
        const FVector2D Bounds = Geometry.GetLocalSize();
        static const FSlateRoundedBoxBrush Track(FLinearColor(0.02f, 0.025f, 0.02f, 0.9f), 2.f);
        static const FSlateRoundedBoxBrush Fill(OpenLegendConditionMeterColor(TEXT("meter.health"), false), 2.f);
        WorldScene->VisitBodyHealthBars([&](const FVector& Anchor, float Fraction)
        {
            FVector2D Pixel;
            if (!Owner->ProjectWorldLocationToScreen(Anchor, Pixel)) return;
            const auto Point = Geometry.AbsoluteToLocal(ViewportGeometry.LocalToAbsolute(Pixel / Scale));
            if (Point.X < 0 || Point.Y < 0 || Point.X >= Bounds.X || Point.Y >= Bounds.Y) return;
            const FSlateLayoutTransform At(Point - FVector2D(Size.X * .5, Size.Y));
            FSlateDrawElement::MakeBox(Elements, Layer, Geometry.ToPaintGeometry(Size, At),
                &Track, ESlateDrawEffect::None, Track.GetTint(WidgetStyle));
            if (Fraction > 0)
                FSlateDrawElement::MakeBox(Elements, Layer + 1,
                    Geometry.ToPaintGeometry(FVector2D(Size.X * Fraction, Size.Y), At),
                    &Fill, ESlateDrawEffect::None, Fill.GetTint(WidgetStyle));
        });
        return Layer + 1;
    }
};

TSharedRef<SButton> IconButton(const TCHAR* Icon, const TCHAR* Label, FSimpleDelegate Click, float IconSize = 16)
{
    const auto& Style = FMenuStyle::Get();
    const auto Name = FText::FromString(Label);
    return SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(2).HAlign(HAlign_Center).VAlign(VAlign_Center)
        .AccessibleText(Name).ToolTip(MakeJadeToolTip(Name)).OnClicked_Lambda([Click]{ Click.ExecuteIfBound(); return FReply::Handled(); })[
            SNew(SBox).WidthOverride(IconSize).HeightOverride(IconSize)[
                SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[SNew(SImage).Image(Style.Icon(Icon))]]];
}
class SDaylight final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SDaylight) {} SLATE_END_ARGS()
    void Construct(const FArguments&) { SetVisibility(EVisibility::HitTestInvisible); }
    void SetClock(const FObject& Clock, const TOptional<double>& Hour)
    {
        double Start, End;
        const auto Daylight = Object(Clock,TEXT("daylight"));
        if (!Hour || !Number(Daylight,TEXT("startHour"),Start) || !Number(Daylight,TEXT("endHour"),End) || Start == End)
        { SetVisibility(EVisibility::Collapsed); return; }
        const double Day = FMath::Fmod(End - Start + 24.,24.);
        const double Elapsed = FMath::Fmod(*Hour - Start + 24.,24.);
        const bool NewDay = Elapsed < Day;
        const double NewAngle = NewDay ? PI * (1. + Elapsed / Day) : PI * (Elapsed - Day) / (24. - Day);
        SetVisibility(EVisibility::HitTestInvisible);
        if (NewDay != bDay || !FMath::IsNearlyEqual(NewAngle,Angle,0.001))
        { bDay = NewDay; Angle = NewAngle; Invalidate(EInvalidateWidgetReason::Paint); }
    }
    bool IsNight() const { return GetVisibility() != EVisibility::Collapsed && !bDay; }
private:
    bool bDay = false;
    double Angle = 0;
    FVector2D ComputeDesiredSize(float) const override { return FVector2D(72); }
    int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&, FSlateWindowElementList& Out,
        int32 L,const FWidgetStyle& Style,bool) const override
    {
        const auto Draw = [&](int32 Z,const FSlateBrush& Brush,FVector2D At,FVector2D Size){
            FSlateDrawElement::MakeBox(Out,L+Z,G.ToPaintGeometry(Size,FSlateLayoutTransform(At)),
                &Brush,ESlateDrawEffect::None,Brush.GetTint(Style));
        };
        static const FString Root = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss");
        // A dial is a single visual set. Use geometry when any of its layers was omitted.
        static const bool bHasArt = FPaths::FileExists(Root / TEXT("daylight-face.png"))
            && FPaths::FileExists(Root / TEXT("hud/hud-sun.svg"))
            && FPaths::FileExists(Root / TEXT("hud/hud-moon.svg"))
            && FPaths::FileExists(Root / TEXT("hud/hud-horizon-sunrise.svg"))
            && FPaths::FileExists(Root / TEXT("hud/hud-horizon-sunset.svg"));
        const auto Phase = FVector2D(36 + 28 * FMath::Cos(Angle),36 + 28 * FMath::Sin(Angle));
        if (!bHasArt)
        {
            const auto& Menu = FMenuStyle::Get();
            static const FSlateRoundedBoxBrush Face(Menu.Well.TintColor, Menu.Divider.TintColor, 1.f);
            static const FSlateRoundedBoxBrush SunDot(Menu.Gold);
            static const FSlateRoundedBoxBrush MoonDot(Menu.Ink);
            Draw(0,Face,FVector2D::ZeroVector,FVector2D(72));
            Draw(2,Menu.Divider,FVector2D(8,35),FVector2D(56,2));
            Draw(3,bDay ? SunDot : MoonDot,Phase - FVector2D(4),FVector2D(8));
            return L+3;
        }
        static const FSlateVectorImageBrush Sun(Root / TEXT("hud/hud-sun.svg"),FVector2f(10));
        static const FSlateVectorImageBrush Moon(Root / TEXT("hud/hud-moon.svg"),FVector2f(10));
        static const FSlateVectorImageBrush Rise(Root / TEXT("hud/hud-horizon-sunrise.svg"),FVector2f(10,7));
        static const FSlateVectorImageBrush Set(Root / TEXT("hud/hud-horizon-sunset.svg"),FVector2f(10,7));
        // Rasterized once during packaging from the browser's selected three gradient tokens.
        static const FSlateStyleSet& DaylightFace = []() -> const FSlateStyleSet& {
            static FSlateStyleSet Art(TEXT("OpenLegend.Gildmoss.Daylight"));
            Art.Set(TEXT("Face"),new FSlateImageBrush(Root / TEXT("daylight-face.png"),FVector2f(72)));
            FSlateApplication::Get().GetRenderer()->LoadStyleResources(Art);
            return Art;
        }();
        Draw(0,*DaylightFace.GetBrush(TEXT("Face")),FVector2D::ZeroVector,FVector2D(72));
        Draw(2,Rise,FVector2D(13.5,30.5),FVector2D(10,7));
        Draw(2,Set,FVector2D(48.5,30.5),FVector2D(10,7));
        Draw(3,bDay ? Sun : Moon,Phase - FVector2D(5),FVector2D(10));
        return L+3;
    }
};

class SMapCorner final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SMapCorner) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_ARGUMENT(AOpenLegendScene*, Scene)
        SLATE_EVENT(FSimpleDelegate, OpenMap)
        SLATE_ARGUMENT(TSharedPtr<FInitialKnownPlaces>, InitialPlaces)
        SLATE_ATTRIBUTE(bool, Narrow)
        SLATE_ATTRIBUTE(bool, Tight)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        Scene = Args._Scene;
        InitialPlaces = Args._InitialPlaces;
        const auto Narrow = Args._Narrow;
        const auto Tight = Args._Tight;
        const auto& S = FMenuStyle::Get();
        const auto Text = [](TSharedPtr<STextBlock>& Widget, const FSlateFontInfo& Font, FLinearColor Ink) {
            return SAssignNew(Widget, STextBlock).Font(Font).ColorAndOpacity(Ink).Justification(ETextJustify::Center)
                .ShadowColorAndOpacity(FLinearColor(0, 0, 0, .9f)).ShadowOffset(FVector2D(0, 1));
        };
        const auto Zoom = [this, &S](const TCHAR* Id, const TCHAR* Label, double Factor) {
            const auto Name = FText::FromString(Label);
            static const FButtonStyle ZoomStyle = FButtonStyle(S.Quiet)
                .SetNormal(FSlateRoundedBoxBrush(FLinearColor::FromSRGBColor(FColor(10, 15, 9, 219))))
                .SetHovered(FSlateRoundedBoxBrush(FLinearColor::FromSRGBColor(FColor(31, 42, 26)), 14.f, S.Gold, 1.f))
                .SetPressed(FSlateRoundedBoxBrush(FLinearColor::FromSRGBColor(FColor(44, 46, 29)), 14.f, S.Gold, 1.f))
                .SetNormalPadding(FMargin(0)).SetPressedPadding(FMargin(0));
            return SNew(SBox).WidthOverride(28).HeightOverride(28)[SNew(SButton).ButtonStyle(&ZoomStyle)
                .ContentPadding(0).HAlign(HAlign_Center).VAlign(VAlign_Center).AccessibleText(Name)
                .ToolTip(MakeJadeToolTip(Name)).OnClicked_Lambda([this, Factor] {
                    Map->ZoomBy(Factor);
                    return FReply::Handled();
                })[SNew(SBox).WidthOverride(16).HeightOverride(16)[SNew(SImage).Image(S.Icon(Id))]]];
        };
        const auto Locked = TAttribute<bool>::CreateLambda([this] { return bDaylightLocked; });
        const auto LockName = TAttribute<FText>::CreateLambda([Locked] {
            return FText::FromString(Locked.Get() ? TEXT("Unlock daylight") : TEXT("Lock daylight"));
        });
        const auto Lock = SNew(SMenuToggleButton).ButtonStyle(&S.Tile).ContentPadding(3)
            .NormalPaddingOverride(FMargin(0)).PressedPaddingOverride(FMargin(0))
            .AccessibleText(LockName).ToolTip(MakeJadeToolTip(LockName))
            .OnClicked(this, &SMapCorner::ChangeDaylight, 0)
            [SNew(SImage).Image_Lambda([Locked] {
                return FMenuStyle::Get().Icon(TEXT("ui-lock"), Locked.Get());
            })];
        Lock->SetAppearPressed(Locked);
        const auto Arrow = [this, &S](int32 Step, const TCHAR* Label) {
            const auto Name = FText::FromString(Label);
            return SNew(SBox).WidthOverride(22).HeightOverride(22)[
                SNew(SButton).ButtonStyle(&S.Tile).ContentPadding(4).HAlign(HAlign_Center).VAlign(VAlign_Center)
                .AccessibleText(Name).ToolTip(MakeJadeToolTip(Name)).OnClicked(this, &SMapCorner::ChangeDaylight, Step)
                [SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(S.Icon(TEXT("ui-next")))
                    .RenderTransformPivot(FVector2D(.5, .5))
                    .RenderTransform(FSlateRenderTransform(FQuat2D(-Step * UE_HALF_PI)))]]];
        };
        ChildSlot[SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0,0,6,0)[SNew(SBox)
                .WidthOverride_Lambda([this, Narrow] {
                    // Weather needs room for its longest label on one line, or on two in a small window.
                    return FOptionalSize(ShowsWeather() ? (Narrow.Get() ? 80.f : 112.f) : Narrow.Get() ? 64.f : 80.f);
                })[SNew(SVerticalBox)
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SNew(SBox)
                        .WidthOverride_Lambda([Narrow] { return FOptionalSize(Narrow.Get() ? 44.f : 72.f); })
                        .HeightOverride_Lambda([Narrow] { return FOptionalSize(Narrow.Get() ? 44.f : 72.f); })
                        [SNew(SScaleBox).Stretch(EStretch::ScaleToFit)[SAssignNew(Dial,SDaylight)]]]
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,8,0,0)[Text(Day,S.Action(9.75f),S.Ink)]
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[Text(Time,S.Action(11.25f),S.Ink)]
                        +SHorizontalBox::Slot().AutoWidth().Padding(2,0,0,0)
                            [SAssignNew(ClockLock,SBox).WidthOverride(20).HeightOverride(20)[Lock]]]
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Text(Weather,S.Body(9),S.Ink)]
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SAssignNew(ClockArrows,SHorizontalBox)
                        +SHorizontalBox::Slot().AutoWidth().Padding(0,0,2,0)[Arrow(-1,TEXT("Set daylight one hour earlier"))]
                        +SHorizontalBox::Slot().AutoWidth()[Arrow(1,TEXT("Set daylight one hour later"))]]
                    +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Text(State,S.Body(9),S.Muted)]]]
            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[SAssignNew(MapGroup,SVerticalBox)
                +SVerticalBox::Slot().AutoHeight()[SNew(SOverlay)
                    +SOverlay::Slot().Padding(0,7,0,0)[SNew(SButton).ButtonStyle(&FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder"))
                        .ContentPadding(0).ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Open Map")))).AccessibleText(FText::FromString(TEXT("Open Map")))
                        .OnClicked_Lambda([Open=Args._OpenMap]{Open.ExecuteIfBound();return FReply::Handled();})[SNew(SBox)
                            .WidthOverride_Lambda([Tight] { return FOptionalSize(Tight.Get() ? 160.f : 206.f); })
                            .HeightOverride_Lambda([Tight] { return FOptionalSize(Tight.Get() ? 160.f : 206.f); })
                            [SAssignNew(Map,SOpenLegendMap).Minimap(true).Visibility(EVisibility::HitTestInvisible)]]]
                    +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)[
                        SNew(SBox).WidthOverride(20).HeightOverride(20).Visibility(EVisibility::HitTestInvisible)[
                            SNew(SBorder).BorderImage(&NorthFace).Padding(0).HAlign(HAlign_Center).VAlign(VAlign_Center)
                            [SNew(STextBlock).Font(S.Title(9)).ColorAndOpacity(NorthInk).Text(FText::FromString(TEXT("N")))]]]
                    +SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom)
                        .Padding(TAttribute<FMargin>::CreateLambda([this] {
                            // The zoom buttons overhang the map. Leave space for the clock arrows and weather.
                            return FMargin(ShowsWeather() ? -6.f
                                : ClockLock->GetVisibility() == EVisibility::Collapsed ? -27.f : -12.f, 0, 0, 17);
                        }))[
                        SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[Zoom(TEXT("ui-zoom-in"),TEXT("Zoom map in"),2)]
                        +SVerticalBox::Slot().AutoHeight().Padding(15,0,0,0)[Zoom(TEXT("ui-zoom-out"),TEXT("Zoom map out"),.5)]]]
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,5)[Text(Place,S.Title(12),S.Ink)]]];
        // Zero never wraps.
        Weather->SetWrapTextAt(TAttribute<float>::CreateLambda([Narrow] { return Narrow.Get() ? 80.f : 0.f; }));
        Args._Session->OnViewChanged.AddSP(SharedThis(this),&SMapCorner::Refresh);
        Refresh();
    }
private:
    bool ShowsWeather() const { return Weather && Weather->GetVisibility() != EVisibility::Collapsed; }
    void RefreshWeather(const FObject& Clock)
    {
        const auto Report = Object(Clock,TEXT("weather"));
        const FString Label = String(Report,TEXT("label"));
        Weather->SetVisibility(Label.IsEmpty() ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
        if (Label.IsEmpty()) return;
        // The world's air has the present temperature. A report starts with its own.
        const auto* Air = Scene.IsValid() ? Scene->FindComponentByClass<UOpenLegendWeather>() : nullptr;
        const int32 Celsius = FMath::RoundToInt32(Air && Air->HasWeather() ? double(Air->Shown().Air.Celsius)
            : NumberOr(Object(Report,TEXT("from")),TEXT("temperature"),0.));
        const FString Line = FString::Printf(TEXT("%s, %s%d°"),*Label,Celsius < 0 ? TEXT("−") : TEXT(""),FMath::Abs(Celsius));
        if (Line == WeatherLine) return;
        WeatherLine = Line;
        Weather->SetText(FText::FromString(Line));
    }
    FReply ChangeDaylight(int32 Step)
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        if (Scene.IsValid() && Scene->ChangeDaylightPreview(View, Step)) RefreshClock(View);
        return FReply::Handled();
    }
    void RefreshClock(const FObject& View)
    {
        const auto Clock = Object(View,TEXT("clock"));
        double LiveHour;
        const bool bHasHour = Number(Clock,TEXT("hour"),LiveHour);
        const auto* WorldScene = Scene.Get();
        const auto Preview = WorldScene && bHasHour ? WorldScene->PreviewHour(View) : TOptional<double>();
        const auto Hour = bHasHour ? TOptional<double>(Preview.Get(LiveHour)) : TOptional<double>();
        bDaylightLocked = Preview.IsSet();
        const bool bCanPreview = bHasHour && WorldScene && WorldScene->CanPreviewDaylight(View);
        ClockLock->SetVisibility(bCanPreview ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
        ClockArrows->SetVisibility(bCanPreview ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
        Dial->SetClock(Clock, Hour);
        RefreshWeather(Clock);
        Map->SetMinimapNight(Dial->IsNight());
        // Whole-hour steps preserve the minute at floating-point boundaries.
        const int32 Minutes = FMath::FloorToInt(Hour.Get(0.) * 60. + UE_DOUBLE_SMALL_NUMBER) % (24 * 60);
        if (DisplayedMinute != Minutes)
        {
            Time->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"),Minutes/60,Minutes%60)));
            DisplayedMinute = Minutes;
        }
        if (LastClock != Clock)
        {
            Day->SetText(FText::FromString(FString::Printf(TEXT("%s %lld"),*String(Clock,TEXT("dayLabel")),
                FMath::RoundToInt(NumberOr(Clock,TEXT("day"),0)))));
            State->SetText(FText::FromString(Bool(Clock,TEXT("paused")) ? TEXT("Paused") : TEXT("")));
            LastClock = Clock;
        }
    }
    void Refresh()
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        RefreshClock(View);
        const auto Cartography = Object(View,TEXT("cartography"));
        MapGroup->SetVisibility(Cartography ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
        Map->SetView(View, Session.Get());
        const auto Markers = Cartography ? Cartography->TryGetField(TEXT("markers")) : nullptr;
        const auto NextScope = String(Object(View,TEXT("access")),TEXT("scope"));
        const auto NextEpoch = String(View,TEXT("historyEpoch"));
        const auto Revision = String(Cartography,TEXT("placesRevision"));
        const bool NewOwner = !SameWireText(NextScope, Scope) || !SameWireText(NextEpoch, Epoch);
        if (NewOwner || !SameWireText(Revision, PlacesRevision))
        {
            Scope = NextScope; Epoch = NextEpoch; PlacesRevision = Revision;
            *InitialPlaces = FInitialKnownPlaces{Scope, Epoch, PlacesRevision, nullptr};
            ++Request;
            Map->SetPins({});
            if (Cartography && !Scope.IsEmpty()) ReadKnown({},Request);
        }
        if (NewOwner || LastMarkers != Markers)
        {
            LastMarkers = Markers;
            UpdateMarkers(Cartography);
        }
        Place->SetText(FText::FromString(String(Object(View,TEXT("presentation")),TEXT("locationName"))));
        SetVisibility(View ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
    }
    void UpdateMarkers(const FObject& Cartography)
    {
        TArray<FMapPin> Pins;
        for (const auto& Value : Array(Cartography,TEXT("markers")))
        {
            FVector2D Position;
            const auto Marker = Record(Value);
            if (ReadMapPoint(Marker, Position)) Pins.Emplace(Position, true, FString(), MapMarkerIcon(Cartography, Marker));
        }
        Map->SetMinimapMarkers(MoveTemp(Pins));
    }
    void ReadKnown(const FString& Cursor,uint64 Generation)
    {
        auto Body=MakeShared<FJsonObject>();
        if (!Cursor.IsEmpty()) Body->SetStringField(TEXT("cursor"),Cursor);
        Session->Read(EOpenLegendRead::KnownPlaces,Body,[Weak=TWeakPtr<SMapCorner>(SharedThis(this)),Generation,Cursor](int32 Code,FObject Page){
            const auto Self=Weak.Pin();
            if (!Self || Self->Request!=Generation || !Self->Session.IsValid() || Code!=200 || !Bool(Page,TEXT("ok"))) return;
            if (Cursor.IsEmpty()) Self->InitialPlaces->Page = Page;
            const auto& Entries=Array(Page,TEXT("entries"));
            TArray<FMapPin> Places;
            Places.Reserve(Entries.Num());
            for (const auto& Value : Entries)
            {
                FVector2D Position;
                if (ReadMapPoint(Object(Record(Value),TEXT("position")),Position)) Places.Emplace(Position,false);
            }
            Self->Map->AppendMinimapPlaces(MoveTemp(Places));
            const auto Next=String(Page,TEXT("next"));
            if (!Next.IsEmpty() && !SameWireText(Cursor, Next)) Self->ReadKnown(Next,Generation);
        });
    }
    FString Scope,Epoch,PlacesRevision;
    uint64 Request=0;
    TWeakObjectPtr<UOpenLegendSession> Session;
    TWeakObjectPtr<AOpenLegendScene> Scene;
    TSharedPtr<SOpenLegendMap> Map;
    TSharedPtr<SVerticalBox> MapGroup;
    TSharedPtr<SBox> ClockLock;
    TSharedPtr<SHorizontalBox> ClockArrows;
    TSharedPtr<SDaylight> Dial;
    TSharedPtr<STextBlock> Day,Time,Weather,State,Place;
    FObject LastClock;
    FString WeatherLine;
    int32 DisplayedMinute = INDEX_NONE;
    bool bDaylightLocked = false;
    TSharedPtr<FInitialKnownPlaces> InitialPlaces;
    TSharedPtr<FJsonValue> LastMarkers;
    FLinearColor NorthInk = FLinearColor::FromSRGBColor(FColor(26, 18, 4));
    FSlateRoundedBoxBrush NorthFace{FLinearColor::FromSRGBColor(FColor(236, 218, 176)), 10.f,
        FLinearColor::FromSRGBColor(FColor(10, 15, 9)), 1.5f};
};
}
TSharedRef<SWidget> MakeOpenLegendBodyHealthHud(APlayerController& Player, AOpenLegendScene& Scene)
{
    return SNew(SBodyHealthHud, &Player, &Scene);
}

TSharedRef<SWidget> MakeOpenLegendMapCorner(UOpenLegendSession& Session, AOpenLegendScene* Scene, FSimpleDelegate OpenMap,
    TSharedRef<FInitialKnownPlaces> InitialPlaces, TAttribute<bool> Narrow, TAttribute<bool> Tight)
{ return SNew(SMapCorner).Session(&Session).Scene(Scene).OpenMap(OpenMap).InitialPlaces(InitialPlaces).Narrow(Narrow).Tight(Tight); }

namespace
{
class SHudOverview final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SHudOverview) {}
        SLATE_ARGUMENT(TFunction<double()>, FooterClearance)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args, TSharedRef<SWidget> InCharacter, TSharedRef<SWidget> InMap,
        TSharedRef<SBox> Introduction, TAttribute<bool> InTight, TAttribute<FMargin> Insets)
    {
        Character = InCharacter;
        Map = InMap;
        Tight = InTight;
        Footer = Args._FooterClearance;
        SetVisibility(EVisibility::SelfHitTestInvisible);
        const auto HasFittedFrame = [this] {
            return !OpenLegendFittedCharacterHudSize(*Character).IsZero();
        };
        ChildSlot[SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
            + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([HasFittedFrame, Insets] {
                    return HasFittedFrame() ? FMargin(0) : Insets.Get();
                }))[SAssignNew(Left, SBox)]
            + SOverlay::Slot().HAlign(HAlign_Right).VAlign(VAlign_Top).Padding(Insets)[SAssignNew(Right, SBox)]
            + SOverlay::Slot().Padding(TAttribute<FMargin>::CreateLambda([this] {
                return FMargin(0, 0, 8, Footer());
            }))[SAssignNew(Scroll, SScrollBox).ScrollBarStyle(&FMenuStyle::Get().ScrollBar)
                .Visibility(EVisibility::Collapsed).ConsumeMouseWheel(EConsumeMouseWheel::WhenScrollingPossible)
                + SScrollBox::Slot().HAlign(HAlign_Fill)
                    .Padding(TAttribute<FMargin>::CreateLambda([HasFittedFrame] {
                        const float Inset = HasFittedFrame() ? 0.f : 8.f;
                        return FMargin(Inset, Inset, 0, 12);
                    }))[SAssignNew(Top, SBox)]
                + SScrollBox::Slot().HAlign(HAlign_Right).Padding(36, 0, 0, 12)[SAssignNew(Below, SBox)]
                + SScrollBox::Slot().HAlign(HAlign_Fill).Padding(8, 0, 0, 0)[Introduction]]];
        Arrange(Tight.Get());
    }

private:
    void Arrange(bool bStack)
    {
        // Keep the same subscribed character and map when crossing the breakpoint.
        if (bStack)
        {
            Left->SetContent(SNullWidget::NullWidget);
            Right->SetContent(SNullWidget::NullWidget);
            Top->SetContent(Character.ToSharedRef());
            Below->SetContent(Map.ToSharedRef());
        }
        else
        {
            Top->SetContent(SNullWidget::NullWidget);
            Below->SetContent(SNullWidget::NullWidget);
            Left->SetContent(Character.ToSharedRef());
            Right->SetContent(Map.ToSharedRef());
        }
        Scroll->SetVisibility(bStack ? EVisibility::Visible : EVisibility::Collapsed);
        bStacked = bStack;
    }

    void Tick(const FGeometry& Geometry, const double Now, const float Delta) override
    {
        SCompoundWidget::Tick(Geometry, Now, Delta);
        if (Tight.Get() != bStacked) Arrange(Tight.Get());
    }

    TSharedPtr<SWidget> Character, Map;
    TSharedPtr<SBox> Left, Right, Top, Below;
    TSharedPtr<SScrollBox> Scroll;
    TAttribute<bool> Tight;
    TFunction<double()> Footer;
    bool bStacked = false;
};

class SWorldNotices final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SWorldNotices) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenStory)
        SLATE_ARGUMENT(TFunction<FVector2D()>, WorkspaceSize)
        SLATE_ARGUMENT(TFunction<double()>, HotbarClearance)
        SLATE_ATTRIBUTE(bool, ShowCaption)
        SLATE_ATTRIBUTE(bool, ShowOpening)
        SLATE_ARGUMENT(TSharedPtr<SBox>, TightIntroduction)
        SLATE_ARGUMENT(TFunction<FVector2D()>, FittedConditionCorner)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;
        ShowOpening=A._ShowOpening;
        const auto& S=FMenuStyle::Get();
        const auto Size=A._WorkspaceSize;
        const auto Narrow=[Size]{const auto V=Size();return V.X<720 || V.Y<=600;};
        const auto Compact=[Size]{return Size().X<1200;};
        const auto Width=[Size,Narrow]{return Narrow()?Size().X-32:FMath::Min(460.,Size().X*.4);};
        const auto Bar=A._HotbarClearance;
        const auto FittedCorner=A._FittedConditionCorner;
        TightIntroduction=A._TightIntroduction;
        IsTight=[Size]{return Size().X<560;};
        SetVisibility(EVisibility::SelfHitTestInvisible);
        ChildSlot[SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
            +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this,Narrow,Size,Width,FittedCorner,Show=A._ShowCaption]{
                    // A menu leaves a strip free above its window.
                    if (!Show.Get()) return FMargin(0, 12, 0, 0);
                    const double BelowCaption = Caption && Caption->GetVisibility() != EVisibility::Collapsed
                        ? 32. + Caption->GetDesiredSize().Y : 0.;
                    double Top = Narrow() ? 188. : FMath::Max(116., BelowCaption);
                    if (!IsTight())
                    {
                        const auto Corner = FittedCorner();
                        const double Left = (Size().X - Width()) * .5;
                        if (Corner.X > Left) Top = FMath::Max(Top, Corner.Y + 12.);
                    }
                    return FMargin(0, Top, 0, 0); }))[SNew(SVerticalBox)
                +SVerticalBox::Slot().AutoHeight().Padding(0,0,0,12)[
                    SAssignNew(Warning,SBox).Visibility(EVisibility::Collapsed)
                    .WidthOverride_Lambda([Width]{return FOptionalSize(Width());})[
                    SNew(SJadePane).Filigree(true).Padding(FMargin(24,14))[SAssignNew(WarningLine,STextBlock)
                        .Font(S.Narration(15.f)).Justification(ETextJustify::Center).AutoWrapText(true).ColorAndOpacity(S.Ink)]]]
                +SVerticalBox::Slot().AutoHeight()[
                SAssignNew(FloatingIntroduction,SBox).WidthOverride_Lambda([Width]{return FOptionalSize(Width());})[
                SAssignNew(Opening,SBox)
                    .Visibility_Lambda([this]{
                        return bHasIntroduction && !bDismissed && ShowOpening.Get()
                            ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;})
                    .MinDesiredHeight(64.5f)[
                    SNew(SJadePane).Filigree(true).Padding(FMargin(32,16))[SNew(SVerticalBox)
                        +SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().FillWidth(1).VAlign(VAlign_Center)[SNew(SButton).ButtonStyle(&S.Quiet)
                            .ContentPadding(0).HAlign(HAlign_Left).AccessibleText(FText::FromString(TEXT("Arriving here")))
                            .OnClicked_Lambda([this]{OpeningState.Origin.Reset();bExpanded=!bExpanded;Disclosure();return FReply::Handled();})[
                                SNew(SHorizontalBox)
                                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center).Padding(0,0,6,0)[
                                    SNew(SBox).WidthOverride(12).HeightOverride(12)[SNew(SImage).Image(S.Icon(TEXT("ui-submenu")))
                                        .RenderTransformPivot(FVector2D(.5,.5))
                                        .RenderTransform_Lambda([this]() -> TOptional<FSlateRenderTransform> {
                                            return FSlateRenderTransform(FQuat2D(bExpanded ? UE_HALF_PI : 0.f)); })]]
                                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(STextBlock).Font(S.Body(10.5f)).ColorAndOpacity(S.Ink)
                                    .Text(FText::FromString(TEXT("Arriving here")))]]]
                        +SHorizontalBox::Slot().AutoWidth()[
                            SNew(SBox).WidthOverride(24).HeightOverride(24)[SNew(SButton).ButtonStyle(&S.Quiet).ContentPadding(5)
                                .AccessibleText(FText::FromString(TEXT("Dismiss introduction")))
                                .ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Dismiss introduction"))))
                                .OnClicked_Lambda([this] { DismissIntroduction(); return FReply::Handled(); })
                                [SNew(SImage).Image(S.Icon(TEXT("ui-close")))]]]]
                        +SVerticalBox::Slot().AutoHeight()[SAssignNew(IntroArea,SBox)
                            .MaxDesiredHeight_Lambda([Size]{return FOptionalSize(FMath::Max(32.,Size().Y*.3-64.));})[
                            SNew(SScrollBox)+SScrollBox::Slot().Padding(0,8,0,0)[
                                SAssignNew(Intro,STextBlock).Font(S.Body(10.5f)).LineHeightPercentage(1.2f).AutoWrapText(true)]]]]]]]]
            +SOverlay::Slot().HAlign(HAlign_Right)
                .VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this,Size,Compact,Bar]{
                    if (Compact() && Caption)
                    {
                        const float Top=FMath::Max(0.,Size().Y-Bar()-Caption->GetDesiredSize().Y);
                        return FMargin(0,Top,8,0);
                    }
                    return FMargin(0,24,(Size().X-FMath::Min(640.,Size().X*.4))*.5,0);
                }))[
                SNew(SBox).Visibility_Lambda([Show=A._ShowCaption]{
                    return Show.Get() ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed;})[
                SAssignNew(Caption,SBox).WidthOverride_Lambda([Size,Compact]{
                    return FOptionalSize(FMath::Min(640.,Compact()?FMath::Max(1.,Size().X-84.):Size().X*.4));})[
                    SNew(SJadePane).Filigree(true).Padding_Lambda([Compact]{return Compact()?FMargin(12,8):FMargin(24,16);})[SNew(SVerticalBox)
                        +SVerticalBox::Slot().AutoHeight()[SAssignNew(Line,STextBlock).Font_Lambda([Narrow,&S]{return S.Narration(Narrow()?12.f:15.f);})
                            .Justification(ETextJustify::Center).AutoWrapText(true).ColorAndOpacity(S.Ink)]
                        +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SNew(SHorizontalBox)
                            +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label)
                                .Text(FText::FromString(TEXT("Read your story"))).OnClicked_Lambda([this,Open=A._OpenStory]{
                                    Hide();Open.ExecuteIfBound();return FReply::Handled();})]
                            +SHorizontalBox::Slot().AutoWidth()[IconButton(TEXT("ui-close"),TEXT("Dismiss narrator"),
                                FSimpleDelegate::CreateSP(SharedThis(this),&SWorldNotices::Hide))]]]]]]
            +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)[SAssignNew(Performance,STextBlock)
                .TextStyle(&S.Label).Visibility_Lambda([]{return OpenLegendShowFrameRate()?EVisibility::HitTestInvisible:EVisibility::Collapsed;})
                .Text_Lambda([]{return FText::FromString(FString::Printf(TEXT("%.0f FPS"),1. / FMath::Max(0.001, FApp::GetDeltaTime())));})]];
        PlaceIntroduction(IsTight());
        A._Session->OnViewChanged.AddSP(SharedThis(this),&SWorldNotices::Refresh);
        Refresh();
    }
    void VisitPanels(TFunctionRef<void(const TSharedPtr<SWidget>&)> Visit) const
    {
        Visit(Opening);
        Visit(Caption);
    }
    void DismissIntroduction(){OpeningState.Origin.Reset();bDismissed=true;}
private:
    void PlaceIntroduction(bool bTight)
    {
        if (const auto Host=TightIntroduction.Pin())
        {
            if (bTight)
            {
                FloatingIntroduction->SetContent(SNullWidget::NullWidget);
                Host->SetContent(Opening.ToSharedRef());
            }
            else
            {
                Host->SetContent(SNullWidget::NullWidget);
                FloatingIntroduction->SetContent(Opening.ToSharedRef());
            }
        }
        bIntroductionStacked=bTight;
    }

    void Tick(const FGeometry& Geometry,const double Now,const float Delta) override
    {
        SCompoundWidget::Tick(Geometry,Now,Delta);
        if (bIntroductionStacked!=IsTight()) PlaceIntroduction(IsTight());
    }
    void Disclosure(){IntroArea->SetVisibility(bExpanded?EVisibility::SelfHitTestInvisible:EVisibility::Collapsed);}
    void Hide(){Remaining=0;Caption->SetVisibility(EVisibility::Collapsed);}
    // It stays until the danger has passed or the player has left its reach, so nothing times it.
    void RefreshWarning(const FObject& View)
    {
        const auto Words=String(Object(Object(View,TEXT("clock")),TEXT("weather")),TEXT("warning"));
        if (SameWireText(Words,LastWarning)) return;
        LastWarning=Words;
        Warning->SetVisibility(Words.IsEmpty()?EVisibility::Collapsed:EVisibility::HitTestInvisible);
        if (Words.IsEmpty()) return;
        WarningLine->SetText(FText::FromString(Words));
#if WITH_ACCESSIBILITY
        const auto Handler=FSlateApplication::Get().GetAccessibleMessageHandler();
        if (Handler->IsActive()) Handler->MakeAccessibleAnnouncement(Words);
#endif
    }
    void Refresh()
    {
        const auto View=Session.IsValid()?Session->GetView():nullptr;
        RefreshWarning(View);
        const auto Access=Object(View,TEXT("access"));
        const FString Scope=String(Access,TEXT("scope"));
        const auto Narrator=Object(View,TEXT("narrator"));
        const auto Id=String(Narrator,TEXT("id"));
        const auto Presentation=Object(View,TEXT("presentation"));
        const auto Introduction=Presentation ? Presentation->TryGetField(TEXT("introduction")) : nullptr;
        if (Introduction != IntroductionSource)
        {
            IntroductionSource=Introduction;
            FString Text;
            bHasIntroduction=Introduction && Introduction->TryGetString(Text) && !Text.IsEmpty();
            Intro->SetText(FText::FromString(MoveTemp(Text)));
        }
        const bool bControlling=Bool(Access,TEXT("controlling"));
        if (bHasIntroduction)
        {
            const auto Player=Object(View,TEXT("player"));
            auto World=String(View,TEXT("worldId")), Timeline=String(View,TEXT("saveTimeline"));
            auto Actor=String(Player,TEXT("id"));
            const double Life=NumberOr(Player,TEXT("life"),0);
            const bool bNewOpening=!SameWireText(OpeningState.World,World) || !SameWireText(OpeningState.Timeline,Timeline)
                || !SameWireText(OpeningState.Actor,Actor) || OpeningState.Life!=Life;
            FVector Foot;
            if ((bNewOpening || OpeningState.Origin) && Point(Object(Player,TEXT("position")),Foot))
            {
                if (bNewOpening)
                {
                    OpeningState={MoveTemp(World),MoveTemp(Timeline),MoveTemp(Actor),Life,Foot};
                    bDismissed=false;
                    bExpanded=true;
                    Disclosure();
                }
                else if (!bControlling || !bPreviouslyControlling)
                {
                    // A new control grant starts at the admitted pose. Another
                    // controller's movement does not close this player's guide.
                    OpeningState.Origin=Foot;
                }
                else
                {
                    constexpr double ArrivalTravelMetres=.75;
                    const auto Delta=Foot-*OpeningState.Origin;
                    if (FVector2D(Delta.X,Delta.Z).SizeSquared() >= FMath::Square(ArrivalTravelMetres))
                    {
                        OpeningState.Origin.Reset();
                        bExpanded=false;
                        Disclosure();
                    }
                }
            }
        }
        bPreviouslyControlling=bControlling;
        if (!View || !bInitialized || !SameWireText(Scope,LastScope))
        {
            bInitialized=!!View;LastScope=Scope;Hide();LastId=Id;return;
        }
        if (SameWireText(LastId,Id) || String(Narrator,TEXT("status"))==TEXT("pending")) return;
        LastId=Id;
        const auto Words=String(Narrator,TEXT("text"));
        if(Words.IsEmpty()){Hide();return;}
        Line->SetText(FText::FromString(Words));
        TArray<FString> Tokens;Words.ParseIntoArrayWS(Tokens);
        Remaining=FMath::Clamp(2.f + FMath::Max(Tokens.Num()*.3f,Words.Len()*.045f),4.f,12.f) * OpenLegendCaptionReadingScale();
        LastTick=FPlatformTime::Seconds();
        Caption->SetVisibility(EVisibility::SelfHitTestInvisible);
        if(!Timer.IsValid()) Timer=RegisterActiveTimer(0.15f,FWidgetActiveTimerDelegate::CreateSP(SharedThis(this),&SWorldNotices::ReadTime));
    }
    EActiveTimerReturnType ReadTime(double Now,float)
    {
        if(FSlateApplication::Get().IsActive() && !OpenLegendCaptionTimersPaused() && !Caption->IsHovered())
            Remaining-=static_cast<float>(Now-LastTick);
        LastTick=Now;
        if(Remaining>0)return EActiveTimerReturnType::Continue;
        Hide();Timer.Reset();return EActiveTimerReturnType::Stop;
    }
    TWeakObjectPtr<UOpenLegendSession> Session;
    TSharedPtr<SBox> Opening,FloatingIntroduction,IntroArea,Caption,Warning;
    TWeakPtr<SBox> TightIntroduction;
    TFunction<bool()> IsTight;
    TSharedPtr<STextBlock> Intro,Line,Performance,WarningLine;
    TSharedPtr<FJsonValue> IntroductionSource;
    TWeakPtr<FActiveTimerHandle> Timer;
    FString LastId,LastScope,LastWarning;
    struct FOpeningState
    {
        FString World, Timeline, Actor;
        double Life=0;
        TOptional<FVector> Origin;
    } OpeningState;
    TAttribute<bool> ShowOpening;
    double LastTick=0;
    float Remaining=0;
    bool bExpanded=true,bInitialized=false,bHasIntroduction=false,bDismissed=false,bPreviouslyControlling=false;
    bool bIntroductionStacked=false;
};

class SEventQuickView final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SEventQuickView) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenEvents)
        SLATE_EVENT(FSimpleDelegate, OnExpand)
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Hotbar)
        SLATE_ARGUMENT(TFunction<FVector2D()>, WorkspaceSize)
        SLATE_ARGUMENT(TFunction<double()>, HotbarClearance)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;
        const auto& S=FMenuStyle::Get();
        const auto Toggle=FSimpleDelegate::CreateSP(SharedThis(this),&SEventQuickView::Toggle);
        const auto Size=A._WorkspaceSize;
        const auto Compact=[Size]{return Size().X<1200;};
        const auto Footer=A._HotbarClearance;
        Hotbar=A._Hotbar;
        OnExpand=A._OnExpand;
        ChildSlot.Padding(TAttribute<FMargin>::CreateLambda([this,Compact,Footer]{
            if(Compact()) return FMargin(8,0,0,Footer());
            const auto Bar=Hotbar.Pin();
            if(!Bar)return FMargin(24,0,0,24);
            const auto& G=GetCachedGeometry();
            const auto Bounds=Bar->GetCachedGeometry().GetLayoutBoundingRect();
            const auto Left=G.AbsoluteToLocal(Bounds.GetTopLeft()).X;
            const auto Right=G.AbsoluteToLocal(Bounds.GetBottomRight()).X;
            const double Width=bOpen?427.:52.;
            return FMargin(24,0,0,Bounds.GetSize().X>0 && Width>Left && Right>0 ? Footer() : 24);
        }))[SNew(SVerticalBox)
            +SVerticalBox::Slot().AutoHeight()[SAssignNew(Panel,SBox).WidthOverride_Lambda([Size] {
                    return FOptionalSize(FMath::Clamp(Size().X-16.,1.,427.)); })
                .Visibility(EVisibility::Collapsed)[
                SNew(SJadePane).Padding(10)[SNew(SVerticalBox)
                    +SVerticalBox::Slot().AutoHeight()[SNew(SHorizontalBox)
                        +SHorizontalBox::Slot().FillWidth(1)[SNew(STextBlock).Font(S.Title(16)).Text(FText::FromString(TEXT("Events")))]
                        +SHorizontalBox::Slot().AutoWidth()[IconButton(TEXT("ui-minus"),TEXT("Minimize events"),Toggle)]]
                    +SVerticalBox::Slot().AutoHeight().Padding(0,6)[SNew(SBox).MaxDesiredHeight(190)[SNew(SScrollBox)
                        +SScrollBox::Slot()[SAssignNew(Rows,SVerticalBox)]]]
                    +SVerticalBox::Slot().AutoHeight()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label)
                        .Text(FText::FromString(TEXT("Open Events"))).OnClicked_Lambda([Open=A._OpenEvents]{Open.ExecuteIfBound();return FReply::Handled();})]]]]
            +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[SAssignNew(Launcher,SBox).WidthOverride(52).HeightOverride(52)
                [IconButton(TEXT("ui-events"),TEXT("Events quick view"),Toggle,26)]]];
        A._Session->OnViewChanged.AddSP(SharedThis(this),&SEventQuickView::Refresh);
    }
private:
    FSimpleDelegate OnExpand;
    void Toggle()
    {
        bOpen=!bOpen;
        if (bOpen) OnExpand.ExecuteIfBound();
        Panel->SetVisibility(bOpen?EVisibility::SelfHitTestInvisible:EVisibility::Collapsed);
        Launcher->SetVisibility(bOpen?EVisibility::Collapsed:EVisibility::Visible);
        LastRevision.Reset();++Generation;Rows->ClearChildren();if(bOpen)Refresh();
    }
    void Refresh()
    {
        if(!bOpen)return;
        const auto View=Session.IsValid()?Session->GetView():nullptr;
        const auto Scope=String(Object(View,TEXT("access")),TEXT("scope"));
        if(Scope!=LastScope){Rows->ClearChildren();LastRevision.Reset();LastScope=Scope;++Generation;}
        if(Scope.IsEmpty())return;
        const auto Revision=String(View,TEXT("worldEventsRevision"));
        if(LastRevision && *LastRevision==Revision)return;
        LastRevision=Revision;
        const uint64 Request=++Generation;
        Session->ReadGet(EOpenLegendRead::WorldEvents, TEXT("?limit=8"),[Weak=TWeakPtr<SEventQuickView>(SharedThis(this)),Request](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self || Request!=Self->Generation)return;
            Self->Rows->ClearChildren();
            if(Code==200)for(const auto& Value:Array(Page,TEXT("events"))){
                const auto Item=Record(Value);const auto Look=Object(Item,TEXT("presentation"));bool Show;
                if(Look && Look->TryGetBoolField(TEXT("displayToPlayer"),Show) && !Show)continue;
                const FString Words=EventWithMapReports(Item);
                if(!Words.IsEmpty())Self->Add(Words);
            }
            if(!Self->Rows->NumSlots())Self->Add(Code==200?TEXT("No recent events."):TEXT("Could not read recent events."));
        });
    }
    void Add(const FString& Line){Rows->AddSlot().AutoHeight().Padding(0,2)[SNew(STextBlock)
        .TextStyle(&FMenuStyle::Get().Label).AutoWrapText(true).Text(FText::FromString(Line))];}
    TWeakObjectPtr<UOpenLegendSession> Session;
    TWeakPtr<SWidget> Hotbar;
    TSharedPtr<SBox> Panel,Launcher;
    TSharedPtr<SVerticalBox> Rows;
    FString LastScope;
    TOptional<FString> LastRevision;
    uint64 Generation=0;
    bool bOpen=false;
};
}
TSharedRef<SWidget> MakeOpenLegendHudOverview(TSharedRef<SWidget> Character, TSharedRef<SWidget> Map,
    TSharedRef<SBox> Introduction, TAttribute<bool> Tight, TAttribute<FMargin> Insets,
    TFunction<double()> FooterClearance)
{ return SNew(SHudOverview, Character, Map, Introduction, Tight, Insets).FooterClearance(MoveTemp(FooterClearance)); }
TSharedRef<SWidget> MakeOpenLegendWorldNotices(UOpenLegendSession& Session, FSimpleDelegate OpenStory,
    TFunction<FVector2D()> WorkspaceSize, TFunction<double()> HotbarClearance, TAttribute<bool> ShowCaption,
    TAttribute<bool> ShowOpening, TSharedRef<SBox> TightIntroduction, TFunction<FVector2D()> FittedConditionCorner)
{ return SNew(SWorldNotices).Session(&Session).OpenStory(OpenStory).WorkspaceSize(MoveTemp(WorkspaceSize))
    .HotbarClearance(MoveTemp(HotbarClearance)).ShowCaption(ShowCaption).ShowOpening(ShowOpening).TightIntroduction(TightIntroduction)
    .FittedConditionCorner(MoveTemp(FittedConditionCorner)); }
void VisitOpenLegendNotices(const SWidget& Widget, TFunctionRef<void(const TSharedPtr<SWidget>&)> Visit)
{
    static_cast<const SWorldNotices&>(Widget).VisitPanels(Visit);
}
void DismissOpenLegendIntroduction(SWidget& Widget)
{
    static_cast<SWorldNotices&>(Widget).DismissIntroduction();
}
TSharedRef<SWidget> MakeOpenLegendEventQuickView(UOpenLegendSession& Session, FSimpleDelegate OpenEvents, FSimpleDelegate OnExpand,
    TSharedRef<SWidget> Hotbar, TFunction<FVector2D()> WorkspaceSize, TFunction<double()> HotbarClearance)
{ return SNew(SEventQuickView).Session(&Session).OpenEvents(OpenEvents).OnExpand(OnExpand).Hotbar(Hotbar)
    .WorkspaceSize(MoveTemp(WorkspaceSize)).HotbarClearance(MoveTemp(HotbarClearance)); }
