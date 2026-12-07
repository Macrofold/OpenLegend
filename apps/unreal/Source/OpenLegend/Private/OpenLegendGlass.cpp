#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendSettings.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/IMenu.h"
#include "Layout/LayoutUtils.h"
#include "Layout/WidgetPath.h"
#include "Brushes/SlateBoxBrush.h"
#include "Brushes/SlateBorderBrush.h"
#include "Brushes/SlateImageBrush.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/PlatformTime.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Paths.h"
#include "Rendering/DrawElements.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/SlateStyle.h"
#include "Styling/StyleDefaults.h"
#include "Widgets/Images/SThrobber.h"
#include "Widgets/Layout/SBackgroundBlur.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/Layout/SDPIScaler.h"
#include "Widgets/SLeafWidget.h"
#include "Widgets/SWindow.h"
#include "Widgets/SToolTip.h"
#include "Widgets/Text/STextBlock.h"
#include "Widgets/SOverlay.h"

#if PLATFORM_MAC
#include <CoreFoundation/CoreFoundation.h>
#elif PLATFORM_WINDOWS
#include "Windows/WindowsHWrapper.h"
#endif

namespace OpenLegend
{
namespace
{
// Put the menu in the viewport while preserving Slate's menu stack and input
// routing. The default PushMenu wrapper paints an opaque background before the
// menu, so the native blur would otherwise sample that instead of the world.
class SHostedGlassMenu final : public SCompoundWidget, public IMenuHost
{
public:
    SLATE_BEGIN_ARGS(SHostedGlassMenu) {}
        SLATE_ARGUMENT(UGameViewportClient*, Viewport)
        SLATE_ARGUMENT(TSharedPtr<SWindow>, Window)
        SLATE_ARGUMENT(TOptional<FVector2D>, Position)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Viewport = Args._Viewport;
        Window = Args._Window;
        Position = Args._Position;
        bShowMenuBackground = false;
        SetVisibility(EVisibility::SelfHitTestInvisible);
        SetCanTick(false);
    }

    void SetContent(TSharedRef<SWidget> Content) { ChildSlot.AttachWidget(Content); }
    TSharedPtr<SWindow> GetMenuWindow() const override { return Window.Pin(); }
    bool UsingApplicationMenuStack() const override { return true; }

    void OnMenuDismissed() override
    {
        if (auto* Client = Viewport.Get()) Client->RemoveViewportWidgetContent(SharedThis(this));
    }

    void OnArrangeChildren(const FGeometry& Geometry, FArrangedChildren& Children) const override
    {
        const auto Child = ChildSlot.GetWidget();
        if (!Children.Accepts(Child->GetVisibility())) return;
        const FVector2D ViewportSize = Geometry.GetLocalSize();
        const auto OwnerWindow = Window.Pin();
        const float Backing = OwnerWindow ? OwnerWindow->GetDPIScaleFactor() : 1.f;
        const FVector2D Margin = FVector2D::Min(FVector2D(8 * Backing), ViewportSize * .25);
        const FVector2D Size = FVector2D::Min(Child->GetDesiredSize(), ViewportSize - Margin * 2);
        const FVector2D At = Position ? Geometry.AbsoluteToLocal(*Position) : (ViewportSize - Size) * .5;
        const FSlateRect Anchor(At, At);
        // Leave room for the focus outline and shadow at viewport edges.
        const FVector2D Placement = ComputePopupFitInRect(Anchor, FSlateRect(At, At + Size), Orient_Vertical,
            FSlateRect(Margin, ViewportSize - Margin));
        Children.AddWidget(Geometry.MakeChild(Child, Size, FSlateLayoutTransform(Placement)));
    }

private:
    TWeakObjectPtr<UGameViewportClient> Viewport;
    TWeakPtr<SWindow> Window;
    TOptional<FVector2D> Position;
};

}

TSharedPtr<IMenu> PushHostedGlassMenu(UGameViewportClient& Client, TSharedRef<SWidget> Anchor,
    TSharedRef<SWidget> Content, const FPopupTransitionEffect& Transition, TOptional<FVector2D> Point)
{
    auto& Slate = FSlateApplication::Get();
    const auto Window = Slate.FindWidgetWindow(Anchor);
    if (!Window) return nullptr;
    const auto Host = SNew(SHostedGlassMenu).Viewport(&Client).Window(Window).Position(Point);
    Client.AddViewportWidgetContent(Host, 100);
    const auto UiScale = [Viewport = TWeakObjectPtr(&Client)] {
        if (const auto* Current = Viewport.Get()) return OpenLegendViewportUiScale(*Current);
        return 1.f;
    };
    TSharedPtr<SWidget> Wrapped;
    const auto Popup = Slate.PushHostedMenu(Host, FWidgetPath(), StaticCastSharedRef<IMenuHost>(Host),
        SNew(SDPIScaler).DPIScale_Lambda(UiScale)[Content], Wrapped, Transition, EShouldThrottle::No);
    if (Popup && Wrapped)
    {
        Host->SetContent(Wrapped.ToSharedRef());
        return Popup;
    }
    if (Popup) Popup->Dismiss();
    else Host->OnMenuDismissed();
    return nullptr;
}

void SMenuReadRegion::Construct(const FArguments& Args)
{
    ChildSlot[SNew(SOverlay)
        + SOverlay::Slot()[SAssignNew(Body, SBox)[Args._Content.Widget]]
        + SOverlay::Slot().HAlign(HAlign_Center).VAlign(VAlign_Center)[
            SNew(SThrobber).Visibility_Lambda([WaitingSince = Args._WaitingSince] {
                const double Started = WaitingSince.Get(0.0);
                return Started > 0 && FPlatformTime::Seconds() - Started >= 0.5
                    ? EVisibility::HitTestInvisible : EVisibility::Hidden;
            })]];
}

void SMenuReadRegion::SetContent(TSharedRef<SWidget> Content)
{
    Body->SetContent(MoveTemp(Content));
}

void SMenuReadRegion::ShowImmediately()
{
    RevealAt = 0;
    Body->SetRenderOpacity(1.f);
}

void SMenuReadRegion::Reveal(double Started)
{
    const double Now = FPlatformTime::Seconds();
    if (Started <= 0 || Now - Started < 0.12 || IsGlassMotionReduced()) return;
    RevealAt = Now;
    Body->SetRenderOpacity(0.55f);
    if (bAnimating) return;
    bAnimating = true;
    RegisterActiveTimer(0.f, FWidgetActiveTimerDelegate::CreateSP(this, &SMenuReadRegion::AdvanceReveal));
}

EActiveTimerReturnType SMenuReadRegion::AdvanceReveal(double, float)
{
    const float Progress = static_cast<float>((FPlatformTime::Seconds() - RevealAt) / 0.14);
    if (RevealAt > 0 && Progress < 1.f && !IsGlassMotionReduced())
    {
        Body->SetRenderOpacity(FMath::Lerp(0.55f, 1.f, Progress));
        return EActiveTimerReturnType::Continue;
    }
    bAnimating = false;
    ShowImmediately();
    return EActiveTimerReturnType::Stop;
}

namespace
{
    bool bNight = false;
    bool bSystemReduced = false;
    bool bUserReduced = false;

    constexpr float PanelShadowOutset = 128.f;
    constexpr float TooltipShadowOutset = 64.f;
    constexpr float GlowOutset = 48.f;

    struct FJadeArt : FSlateStyleSet
    {
        FJadeArt() : FSlateStyleSet(TEXT("OpenLegend.JadeCloud"))
        {
            FString Slices;
            if (!GConfig->GetString(TEXT("OpenLegend.Art"), TEXT("MenuFiligree"), Slices, GGameIni)) return;
            const FString Path = FPaths::ProjectContentDir() / TEXT("Slate/Gildmoss");
            auto Pane = [&](const TCHAR* Name)
            {
                // Keep the continuous ten-pixel corners and five-pixel bevel at native size.
                Set(FName(Name), new FSlateBoxBrush(Path / (FString(Name) + TEXT(".png")), FVector2f(512,384),
                    FMargin(12.f/512, 12.f/384)));
            };
            Pane(TEXT("jade-pane"));
            const auto EdgeEffect = [&](const TCHAR* Name, float EffectOutset)
            {
                // The offline box shadows use a 48 px reference and this
                // transparent margin. Leave 12 px of the face in each corner.
                const float Size = 48.f + 2.f * EffectOutset;
                Set(FName(Name), new FSlateBoxBrush(Path / (FString(Name) + TEXT(".png")), FVector2f(Size),
                    FMargin((EffectOutset + 12.f) / Size)));
            };
            EdgeEffect(TEXT("shadow-panel"), PanelShadowOutset);
            EdgeEffect(TEXT("shadow-tooltip"), TooltipShadowOutset);
            EdgeEffect(TEXT("primary-glow"), GlowOutset);
            EdgeEffect(TEXT("selected-glow"), GlowOutset);
            for (const FString& Tone : {FString(TEXT("day")), FString(TEXT("night"))})
            {
                Pane(*(TEXT("jade-rim-") + Tone));
                Pane(*(TEXT("jade-lamp-") + Tone));
                for (int I = 0; I < 2; ++I)
                {
                    const FString Name = FString::Printf(TEXT("jade-pool-%s-%d"), *Tone, I);
                    Set(FName(*Name), new FSlateImageBrush(Path / (Name + TEXT(".png")), FVector2f(179,134)));
                }
            }
            TArray<FString> Values;
            Slices.ParseIntoArray(Values, TEXT("|"));
            if (Values.Num() == 10)
            {
                const FVector2f Size(FCString::Atof(*Values[0]), FCString::Atof(*Values[1]));
                const FMargin Margin(FCString::Atof(*Values[5]) / Size.X, FCString::Atof(*Values[2]) / Size.Y,
                    FCString::Atof(*Values[3]) / Size.X, FCString::Atof(*Values[4]) / Size.Y);
                Set("Filigree", new FSlateBorderBrush(Path / TEXT("filigree.png"), Margin));
                Outset = FMargin(FCString::Atof(*Values[9]), FCString::Atof(*Values[6]),
                    FCString::Atof(*Values[7]), FCString::Atof(*Values[8]));
            }
            FSlateApplication::Get().GetRenderer()->LoadStyleResources(*this);
            bReady = true;
        }
        bool bReady = false;
        FMargin Outset = FMargin(0);
    };

    const FJadeArt& Art()
    {
        static const FJadeArt Value;
        return Value;
    }

    void DrawEdgeEffect(const FGeometry& Geometry, FSlateWindowElementList& Draws, int32 Layer,
        const FSlateBrush* Brush, float Outset, const FLinearColor& Tint)
    {
        const FVector2f Margin(Outset);
        FSlateDrawElement::MakeBox(Draws, Layer, Geometry.ToPaintGeometry(
            FVector2f(Geometry.GetLocalSize()) + 2.f * Margin, FSlateLayoutTransform(-Margin)),
            Brush, ESlateDrawEffect::None, Tint);
    }

    class SJadeDrawing final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SJadeDrawing) : _Filigree(false), _Tooltip(false) {}
            SLATE_ARGUMENT(bool, Filigree)
            SLATE_ARGUMENT(bool, Tooltip)
        SLATE_END_ARGS()
        void Construct(const FArguments& Args)
        {
            bFiligree = Args._Filigree;
            bTooltip = Args._Tooltip;
            SetVisibility(EVisibility::HitTestInvisible);
            SetCanTick(true);
        }

        FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

        void Tick(const FGeometry& Geometry, double, float Delta) override
        {
            const auto& App = FSlateApplication::Get();
            const bool bAnimate = !IsGlassMotionReduced() && App.IsActive();
            FVector2f Target = FVector2f::ZeroVector;
            if (bAnimate)
            {
                const auto Size = FVector2f(Geometry.GetLocalSize());
                if (Size.X > 20 && Size.Y > 20)
                {
                    const auto Cursor = FVector2f(Geometry.AbsoluteToLocal(App.GetCursorPos()));
                    if (Cursor.X >= 0 && Cursor.Y >= 0 && Cursor.X <= Size.X && Cursor.Y <= Size.Y)
                        Target = Cursor / Size - FVector2f(.5f);
                }
            }

            // Slate may retain this draw while the pointer moves over other
            // widgets. Ask for paint only while this pane's light is settling.
            constexpr float SettleTolerance = .0005f;
            const bool bSettled = Offset.Equals(Target, SettleTolerance);
            if (!bSettled) Offset = bAnimate
                ? FMath::Lerp(Offset, Target, 1.f - FMath::Exp(-Delta / .35f)) : Target;
            if (!bSettled) Invalidate(EInvalidateWidgetReason::Paint);
        }

        int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out,
            int32 Layer, const FWidgetStyle& Style, bool) const override
        {
            const auto& Skin = Art();
            const auto Tint = Style.GetColorAndOpacityTint();
            if (!Skin.bReady)
            {
                const auto& Panel = FMenuStyle::Get().Panel;
                // MakeBox takes the resolved fill color. The brush still supplies the rounded outline.
                FSlateDrawElement::MakeBox(Out, Layer, Geo.ToPaintGeometry(), &Panel,
                    ESlateDrawEffect::None, Panel.GetTint(Style) * Tint);
                return Layer + 1;
            }
            const auto Paint = [&](const FSlateBrush* Brush)
            {
                FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(), Brush, ESlateDrawEffect::None, Tint);
            };
            DrawEdgeEffect(Geo, Out, Layer++, Skin.GetBrush(bTooltip ? "shadow-tooltip" : "shadow-panel"),
                bTooltip ? TooltipShadowOutset : PanelShadowOutset, Tint);
            Paint(Skin.GetBrush("jade-pane"));
            Paint(Skin.GetBrush(bNight ? "jade-lamp-night" : "jade-lamp-day"));
            const FVector2f Size(Geo.GetLocalSize());
            if (Size.X > 20 && Size.Y > 20)
            {
                const float Span = FMath::Max(720.f, FMath::Max(Size.X, Size.Y));
                Out.PushClip(FSlateClippingZone(Geo.MakeChild(Size - FVector2f(12), FSlateLayoutTransform(FVector2f(6)))));
                for (int I = 0; I < 2; ++I)
                {
                    const float Travel = Span * (I ? .12f : -.24f);
                    const FVector2f Margin(FMath::Max(.17f*Size.X, FMath::Abs(Travel)*.6f),
                        FMath::Max(.17f*Size.Y, FMath::Abs(Travel)*.6f));
                    const auto* Brush = Skin.GetBrush(bNight ? (I ? "jade-pool-night-1" : "jade-pool-night-0")
                                                            : (I ? "jade-pool-day-1" : "jade-pool-day-0"));
                    FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(Size + 2.f*Margin,
                        FSlateLayoutTransform(Offset * Travel - Margin)), Brush, ESlateDrawEffect::None, Tint);
                }
                Out.PopClip();
            }
            if (bFiligree)
            {
                // As on the authored panel, the leaves overhang the glass. Only
                // the border tiles repeat; the ordinary glass bevel is omitted.
                const auto& Edge = Skin.Outset;
                FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(
                    Size + FVector2f(Edge.Left + Edge.Right, Edge.Top + Edge.Bottom),
                    FSlateLayoutTransform(FVector2f(-Edge.Left, -Edge.Top))),
                    Skin.GetBrush("Filigree"), ESlateDrawEffect::None, Tint);
            }
            else Paint(Skin.GetBrush(bNight ? "jade-rim-night" : "jade-rim-day"));
            return Layer;
        }
    private:
        bool bFiligree = false;
        bool bTooltip = false;
        FVector2f Offset = FVector2f::ZeroVector;
    };
}

bool PaintJadeNightLamp(const FGeometry& Geometry, FSlateWindowElementList& Draws,
    int32 Layer, const FWidgetStyle& Style)
{
    if (!bNight || !Art().bReady || Geometry.GetLocalSize().GetMin() <= 0) return false;
    FSlateDrawElement::MakeBox(Draws, Layer, Geometry.ToPaintGeometry(), Art().GetBrush("jade-lamp-night"),
        ESlateDrawEffect::None, Style.GetColorAndOpacityTint());
    return true;
}

bool PaintMenuNightGlow(const FGeometry& Geometry, FSlateWindowElementList& Draws,
    int32 Layer, const FWidgetStyle& Style, bool bPrimary)
{
    if (!bNight || !Art().bReady) return false;
    DrawEdgeEffect(Geometry, Draws, Layer, Art().GetBrush(bPrimary ? "primary-glow" : "selected-glow"),
        GlowOutset, Style.GetColorAndOpacityTint());
    return true;
}

void SetGlassNight(bool bNewNight)
{
    if (bNight == bNewNight) return;
    bNight = bNewNight;
    // Cached controls and plate draws also use this state. Refresh once at
    // the transition, even while the cursor and all visible panes are still.
    if (FSlateApplication::IsInitialized()) FSlateApplication::Get().InvalidateAllWidgets(false);
}
bool IsGlassMotionReduced() { return bUserReduced || bSystemReduced; }
void SetGlassMotionReduced(bool bReduced)
{
    bUserReduced = bReduced;
    GConfig->SetBool(TEXT("OpenLegend.Interface"), TEXT("ReduceMotion"), bReduced, GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

void RefreshSystemGlassMotion()
{
    GConfig->GetBool(TEXT("OpenLegend.Interface"), TEXT("ReduceMotion"), bUserReduced, GGameUserSettingsIni);
#if PLATFORM_MAC
    bSystemReduced = CFPreferencesGetAppBooleanValue(CFSTR("reduceMotion"), CFSTR("com.apple.universalaccess"), nullptr);
#elif PLATFORM_WINDOWS
    BOOL bAnimate = TRUE;
    if (SystemParametersInfo(SPI_GETCLIENTAREAANIMATION, 0, &bAnimate, 0)) bSystemReduced = !bAnimate;
#endif
}

TSharedRef<IToolTip> WrapJadeToolTip(TSharedRef<SWidget> Content)
{
    return SNew(SToolTip).TextMargin(0).BorderImage(FStyleDefaults::GetNoBrush())[
        SNew(SDPIScaler).DPIScale_Lambda([] {
            // The viewport's in-window tooltip presenter has the same base
            // scale as the HUD, but lives outside the HUD's own transform.
            return GEngine && GEngine->GameViewport ? OpenLegendViewportUiScale(*GEngine->GameViewport) : 1.f;
        })[SNew(SJadePane).Padding(FMargin(12, 8)).Tooltip(true)[Content]]];
}

TSharedRef<IToolTip> MakeJadeToolTip(TAttribute<FText> Words)
{
    return WrapJadeToolTip(SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).WrapTextAt(300).Text(Words));
}

void SJadePane::Construct(const FArguments& Args)
{
    ChildSlot[SNew(SOverlay)
        + SOverlay::Slot()[SNew(SBackgroundBlur).Padding(0).BlurStrength(12.f).BlurRadius(25)
            .CornerRadius(FVector4(10,10,10,10)).Visibility(EVisibility::HitTestInvisible)]
        + SOverlay::Slot()[SNew(SJadeDrawing).Filigree(Args._Filigree).Tooltip(Args._Tooltip)]
        + SOverlay::Slot()[SNew(SBorder).BorderImage(FStyleDefaults::GetNoBrush()).Padding(Args._Padding)
            .ForegroundColor(FMenuStyle::Get().Ink)[Args._Content.Widget]]];
}
}
