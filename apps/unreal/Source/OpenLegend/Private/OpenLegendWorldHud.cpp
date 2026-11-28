#include "OpenLegendWorldHud.h"
#include "OpenLegendCharacterFrame.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMap.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendScene.h"
#include "OpenLegendSettings.h"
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
    void SetClock(const FObject& Clock)
    {
        double Hour, Start, End;
        const auto Daylight = Object(Clock,TEXT("daylight"));
        if (!Number(Clock,TEXT("hour"),Hour) || !Number(Daylight,TEXT("startHour"),Start) || !Number(Daylight,TEXT("endHour"),End) || Start == End)
        { SetVisibility(EVisibility::Collapsed); return; }
        const double Day = FMath::Fmod(End - Start + 24.,24.);
        const double Elapsed = FMath::Fmod(Hour - Start + 24.,24.);
        const bool NewDay = Elapsed < Day;
        const double NewAngle = NewDay ? PI * (1. + Elapsed / Day) : PI * (Elapsed - Day) / (24. - Day);
        SetVisibility(EVisibility::HitTestInvisible);
        if (NewDay != bDay || !FMath::IsNearlyEqual(NewAngle,Angle,0.001))
        { bDay = NewDay; Angle = NewAngle; Invalidate(EInvalidateWidgetReason::Paint); }
    }
private:
    bool bDay = false;
    double Angle = 0;
    FVector2D ComputeDesiredSize(float) const override { return FVector2D(72); }
    int32 OnPaint(const FPaintArgs&,const FGeometry& G,const FSlateRect&, FSlateWindowElementList& Out,
        int32 L,const FWidgetStyle&,bool) const override
    {
        static const FString Root = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss/hud");
        static const FSlateVectorImageBrush Sun(Root / TEXT("hud-sun.svg"),FVector2f(10));
        static const FSlateVectorImageBrush Moon(Root / TEXT("hud-moon.svg"),FVector2f(10));
        static const FSlateVectorImageBrush Rise(Root / TEXT("hud-horizon-sunrise.svg"),FVector2f(10,7));
        static const FSlateVectorImageBrush Set(Root / TEXT("hud-horizon-sunset.svg"),FVector2f(10,7));
        const auto Draw = [&](int32 Z,const FSlateBrush& Brush,FVector2D At,FVector2D Size){
            FSlateDrawElement::MakeBox(Out,L+Z,G.ToPaintGeometry(Size,FSlateLayoutTransform(At)),&Brush,ESlateDrawEffect::None);
        };
        // Rasterized once during packaging from the browser's selected three gradient tokens.
        static const FSlateStyleSet& DaylightFace = []() -> const FSlateStyleSet& {
            static FSlateStyleSet Art(TEXT("OpenLegend.Gildmoss.Daylight"));
            Art.Set(TEXT("Face"),new FSlateImageBrush(FPaths::ProjectContentDir()/TEXT("Slate/Gildmoss/daylight-face.png"),FVector2f(72)));
            FSlateApplication::Get().GetRenderer()->LoadStyleResources(Art);
            return Art;
        }();
        Draw(0,*DaylightFace.GetBrush(TEXT("Face")),FVector2D::ZeroVector,FVector2D(72));
        Draw(2,Rise,FVector2D(13.5,30.5),FVector2D(10,7));
        Draw(2,Set,FVector2D(48.5,30.5),FVector2D(10,7));
        Draw(3,bDay ? Sun : Moon,FVector2D(31 + 28 * FMath::Cos(Angle),31 + 28 * FMath::Sin(Angle)),FVector2D(10));
        return L+3;
    }
};

class SMapCorner final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SMapCorner) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenMap)
        SLATE_ARGUMENT(TSharedPtr<FInitialKnownPlaces>, InitialPlaces)
    SLATE_END_ARGS()
    void Construct(const FArguments& Args)
    {
        Session = Args._Session;
        InitialPlaces = Args._InitialPlaces;
        const auto& S = FMenuStyle::Get();
        const auto Text = [&S](TSharedPtr<STextBlock>& Widget, float Size){ return SAssignNew(Widget,STextBlock)
            .Font(S.Body(Size)).ColorAndOpacity(S.Ink).Justification(ETextJustify::Center); };
        const auto Zoom = [this](const TCHAR* Id,const TCHAR* Name,double Factor){
            return SNew(SBox).WidthOverride(28).HeightOverride(28)[IconButton(Id,Name,
                FSimpleDelegate::CreateSP(SharedThis(this),&SMapCorner::ZoomMap,Factor))]; };
        ChildSlot[SNew(SHorizontalBox)
            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0,0,6,0)[
                SNew(SVerticalBox)
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SAssignNew(Dial,SDaylight)]
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,7,0,0)[Text(Day,12)]
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Text(Time,15)]
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[Text(State,11)]]
            +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top)[SAssignNew(MapGroup,SVerticalBox)
                +SVerticalBox::Slot().AutoHeight()[SNew(SOverlay)
                    +SOverlay::Slot().Padding(0,7,0,0)[SNew(SButton).ButtonStyle(&FCoreStyle::Get().GetWidgetStyle<FButtonStyle>("NoBorder"))
                        .ContentPadding(0).ToolTip(MakeJadeToolTip(FText::FromString(TEXT("Open Map")))).AccessibleText(FText::FromString(TEXT("Open Map")))
                        .OnClicked_Lambda([Open=Args._OpenMap]{Open.ExecuteIfBound();return FReply::Handled();})
                        [SAssignNew(Map,SOpenLegendMap).Minimap(true).Visibility(EVisibility::HitTestInvisible)]]
                    +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)[
                        SNew(SBorder).BorderImage(&NorthFace).Padding(FMargin(5,1)).Visibility(EVisibility::HitTestInvisible)
                        [SNew(STextBlock).Font(S.Title(11)).ColorAndOpacity(S.Ink).Text(FText::FromString(TEXT("N")))]]
                    +SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(-27,0,0,17)[
                        SNew(SVerticalBox)+SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Left)[Zoom(TEXT("ui-zoom-in"),TEXT("Zoom map in"),2)]
                        +SVerticalBox::Slot().AutoHeight().Padding(15,0,0,0)[Zoom(TEXT("ui-zoom-out"),TEXT("Zoom map out"),.5)]]]
                +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center).Padding(0,4)[Text(Place,13)]]];
        Args._Session->OnViewChanged.AddSP(SharedThis(this),&SMapCorner::Refresh);
        Refresh();
    }
private:
    void ZoomMap(double Factor){ Map->ZoomBy(Factor); }
    void Refresh()
    {
        const auto View = Session.IsValid() ? Session->GetView() : nullptr;
        const auto Clock = Object(View,TEXT("clock"));
        Dial->SetClock(Clock);
        if (LastClock != Clock)
        {
            const int32 Minutes = FMath::FloorToInt(NumberOr(Clock,TEXT("hour"),0)*60.);
            Day->SetText(FText::FromString(FString::Printf(TEXT("%s %d"),*String(Clock,TEXT("dayLabel")),
                FMath::RoundToInt(NumberOr(Clock,TEXT("day"),0)))));
            Time->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"),Minutes/60,Minutes%60)));
            State->SetText(FText::FromString(Bool(Clock,TEXT("paused")) ? TEXT("Paused") : TEXT("")));
            LastClock = Clock;
        }
        const auto Cartography = Object(View,TEXT("cartography"));
        MapGroup->SetVisibility(Cartography ? EVisibility::SelfHitTestInvisible : EVisibility::Collapsed);
        Map->SetView(View);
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
        Session->Send(TEXT("/api/known-places"),Body,[Weak=TWeakPtr<SMapCorner>(SharedThis(this)),Generation,Cursor](int32 Code,FObject Page){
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
    TSharedPtr<SOpenLegendMap> Map;
    TSharedPtr<SVerticalBox> MapGroup;
    TSharedPtr<SDaylight> Dial;
    TSharedPtr<STextBlock> Day,Time,State,Place;
    FObject LastClock;
    TSharedPtr<FInitialKnownPlaces> InitialPlaces;
    TSharedPtr<FJsonValue> LastMarkers;
    FSlateRoundedBoxBrush NorthFace{FLinearColor(.14f,.13f,.08f)};
};
}
TSharedRef<SWidget> MakeOpenLegendBodyHealthHud(APlayerController& Player, AOpenLegendScene& Scene)
{
    return SNew(SBodyHealthHud, &Player, &Scene);
}

TSharedRef<SWidget> MakeOpenLegendMapCorner(UOpenLegendSession& Session, FSimpleDelegate OpenMap,
    TSharedRef<FInitialKnownPlaces> InitialPlaces)
{ return SNew(SMapCorner).Session(&Session).OpenMap(OpenMap).InitialPlaces(InitialPlaces); }

namespace
{
class SWorldNotices final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SWorldNotices) {}
        SLATE_ARGUMENT(UOpenLegendSession*, Session)
        SLATE_EVENT(FSimpleDelegate, OpenStory)
        SLATE_ARGUMENT(TFunction<FVector2D()>, WorkspaceSize)
        SLATE_ARGUMENT(TSharedPtr<SWidget>, Hotbar)
        SLATE_ATTRIBUTE(bool, ShowOpening)
    SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;
        ShowOpening=A._ShowOpening;
        const auto& S=FMenuStyle::Get();
        const auto Size=A._WorkspaceSize;
        const auto Narrow=[Size]{const auto V=Size();return V.X<720 || V.Y<=600;};
        const auto Width=[Size,Narrow]{return Narrow()?Size().X-32:FMath::Min(460.,Size().X*.4);};
        const TWeakPtr<SWidget> Bar=A._Hotbar;
        SetVisibility(EVisibility::SelfHitTestInvisible);
        ChildSlot[SNew(SOverlay).Visibility(EVisibility::SelfHitTestInvisible)
            +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this,Narrow]{
                    if (Narrow()) return FMargin(0,188,0,0);
                    const float BelowCaption=Caption && Caption->GetVisibility() != EVisibility::Collapsed
                        ? 32.f + Caption->GetDesiredSize().Y : 0.f;
                    return FMargin(0,FMath::Max(116.f,BelowCaption),0,0); }))[
                SAssignNew(Opening,SBox).WidthOverride_Lambda([Width]{return FOptionalSize(Width());})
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
                                +SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Center)[SNew(STextBlock).Font(S.Body(12)).ColorAndOpacity(S.Ink)
                                    .Text(FText::FromString(TEXT("Arriving here")))]]]
                        +SHorizontalBox::Slot().AutoWidth()[
                            IconButton(TEXT("ui-close"),TEXT("Dismiss introduction"),FSimpleDelegate::CreateSP(
                                SharedThis(this), &SWorldNotices::DismissIntroduction))]]
                        +SVerticalBox::Slot().AutoHeight()[SAssignNew(IntroArea,SBox)
                            .MaxDesiredHeight_Lambda([Size]{return FOptionalSize(FMath::Max(32.,Size().Y*.3-64.));})[
                            SNew(SScrollBox)+SScrollBox::Slot().Padding(0,8,0,0)[
                                SAssignNew(Intro,STextBlock).Font(S.Body(10))
                                .WrapTextAt_Lambda([Width]{return float(Width()-64.);})]]]]]]
            +SOverlay::Slot().HAlign(HAlign_Center)
                .VAlign(VAlign_Top)
                .Padding(TAttribute<FMargin>::CreateLambda([this,Size,Narrow,Bar]{
                    const auto B=Bar.Pin();
                    const float Top=Narrow() && Caption ? FMath::Max(0.,Size().Y-32-(B?B->GetDesiredSize().Y:0)-Caption->GetDesiredSize().Y) : 24.;
                    return FMargin(0,Top,0,0);}))[
                SAssignNew(Caption,SBox).WidthOverride_Lambda([Size,Narrow]{
                    return FOptionalSize(FMath::Min(640.,Narrow()?Size().X-80:Size().X*.4));})[
                    SNew(SJadePane).Filigree(true).Padding(FMargin(24,16))[SNew(SVerticalBox)
                        +SVerticalBox::Slot().AutoHeight()[SAssignNew(Line,STextBlock).Font(S.Narration(16))
                            .Justification(ETextJustify::Center).AutoWrapText(true).ColorAndOpacity(S.Ink)]
                        +SVerticalBox::Slot().AutoHeight().HAlign(HAlign_Center)[SNew(SHorizontalBox)
                            +SHorizontalBox::Slot().AutoWidth()[SNew(SButton).ButtonStyle(&S.Button).TextStyle(&S.Label)
                                .Text(FText::FromString(TEXT("Read your story"))).OnClicked_Lambda([this,Open=A._OpenStory]{
                                    Hide();Open.ExecuteIfBound();return FReply::Handled();})]
                            +SHorizontalBox::Slot().AutoWidth()[IconButton(TEXT("ui-close"),TEXT("Dismiss narrator"),
                                FSimpleDelegate::CreateSP(SharedThis(this),&SWorldNotices::Hide))]]]]]
            +SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Top)[SAssignNew(Performance,STextBlock)
                .TextStyle(&S.Label).Visibility_Lambda([]{return OpenLegendShowFrameRate()?EVisibility::HitTestInvisible:EVisibility::Collapsed;})
                .Text_Lambda([]{return FText::FromString(FString::Printf(TEXT("%.0f FPS"),1. / FMath::Max(0.001, FApp::GetDeltaTime())));})]];
        A._Session->OnViewChanged.AddSP(SharedThis(this),&SWorldNotices::Refresh);
        Refresh();
    }
private:
    void DismissIntroduction(){OpeningState.Origin.Reset();bDismissed=true;}
    void Disclosure(){IntroArea->SetVisibility(bExpanded?EVisibility::SelfHitTestInvisible:EVisibility::Collapsed);}
    void Hide(){Remaining=0;Caption->SetVisibility(EVisibility::Collapsed);}
    void Refresh()
    {
        const auto View=Session.IsValid()?Session->GetView():nullptr;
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
    TSharedPtr<SBox> Opening,IntroArea,Caption;
    TSharedPtr<STextBlock> Intro,Line,Performance;
    TSharedPtr<FJsonValue> IntroductionSource;
    TWeakPtr<FActiveTimerHandle> Timer;
    FString LastId,LastScope;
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
};

class SEventQuickView final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SEventQuickView) {} SLATE_ARGUMENT(UOpenLegendSession*, Session) SLATE_EVENT(FSimpleDelegate, OpenEvents) SLATE_ARGUMENT(TSharedPtr<SWidget>, Hotbar) SLATE_END_ARGS()
    void Construct(const FArguments& A)
    {
        Session=A._Session;
        const auto& S=FMenuStyle::Get();
        const auto Toggle=FSimpleDelegate::CreateSP(SharedThis(this),&SEventQuickView::Toggle);
        Hotbar=A._Hotbar;
        ChildSlot.Padding(TAttribute<FMargin>::CreateLambda([this]{
            const auto Bar=Hotbar.Pin();
            if(!Bar)return FMargin(0);
            const auto& G=GetCachedGeometry();
            const auto Bounds=Bar->GetCachedGeometry().GetLayoutBoundingRect();
            const auto Left=G.AbsoluteToLocal(Bounds.GetTopLeft()).X;
            const auto Right=G.AbsoluteToLocal(Bounds.GetBottomRight()).X;
            const double Width=bOpen?427.:52.;
            return FMargin(0,0,0,Bounds.GetSize().X>0 && Width>Left && Right>0 ? Bar->GetDesiredSize().Y+8 : 0);
        }))[SNew(SVerticalBox)
            +SVerticalBox::Slot().AutoHeight()[SAssignNew(Panel,SBox).WidthOverride(427).Visibility(EVisibility::Collapsed)[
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
    void Toggle()
    {
        bOpen=!bOpen;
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
        Session->Read(TEXT("/api/world-events?limit=8"),[Weak=TWeakPtr<SEventQuickView>(SharedThis(this)),Request](int32 Code,FObject Page){
            const auto Self=Weak.Pin();if(!Self || Request!=Self->Generation)return;
            Self->Rows->ClearChildren();
            if(Code==200)for(const auto& Value:Array(Page,TEXT("events"))){
                const auto Item=Record(Value);const auto Look=Object(Item,TEXT("presentation"));bool Show;
                if(Look && Look->TryGetBoolField(TEXT("displayToPlayer"),Show) && !Show)continue;
                FString Words=String(Object(Item,TEXT("speechPresentation")),TEXT("personalText"));
                if(Words.IsEmpty())Words=String(Item,TEXT("text"));if(!Words.IsEmpty())Self->Add(Words);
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
TSharedRef<SWidget> MakeOpenLegendWorldNotices(UOpenLegendSession& Session, FSimpleDelegate OpenStory,
    TFunction<FVector2D()> WorkspaceSize, TSharedPtr<SWidget> Hotbar, TAttribute<bool> ShowOpening)
{ return SNew(SWorldNotices).Session(&Session).OpenStory(OpenStory).WorkspaceSize(MoveTemp(WorkspaceSize)).Hotbar(Hotbar).ShowOpening(ShowOpening); }
TSharedRef<SWidget> MakeOpenLegendEventQuickView(UOpenLegendSession& Session,FSimpleDelegate OpenEvents,TSharedPtr<SWidget> Hotbar)
{ return SNew(SEventQuickView).Session(&Session).OpenEvents(OpenEvents).Hotbar(Hotbar); }
