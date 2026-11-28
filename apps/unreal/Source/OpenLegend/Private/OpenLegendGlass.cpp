#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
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
#include "Widgets/SLeafWidget.h"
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

    class SJadeDrawing final : public SLeafWidget
    {
    public:
        SLATE_BEGIN_ARGS(SJadeDrawing) : _Filigree(false) {}
            SLATE_ARGUMENT(bool, Filigree)
        SLATE_END_ARGS()
        void Construct(const FArguments& Args)
        {
            bFiligree = Args._Filigree;
            SetVisibility(EVisibility::HitTestInvisible);
        }
        FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

        int32 OnPaint(const FPaintArgs&, const FGeometry& Geo, const FSlateRect&, FSlateWindowElementList& Out,
            int32 Layer, const FWidgetStyle& Style, bool) const override
        {
            const auto& Skin = Art();
            const auto Tint = Style.GetColorAndOpacityTint();
            const auto Paint = [&](const FSlateBrush* Brush)
            {
                FSlateDrawElement::MakeBox(Out, Layer++, Geo.ToPaintGeometry(), Brush, ESlateDrawEffect::None, Tint);
            };
            if (!Skin.bReady) { Paint(&FMenuStyle::Get().Panel); return Layer; }
            Paint(Skin.GetBrush("jade-pane"));
            Paint(Skin.GetBrush(bNight ? "jade-lamp-night" : "jade-lamp-day"));
            const FVector2f Size(Geo.GetLocalSize());
            if (Size.X > 20 && Size.Y > 20)
            {
                const auto& App = FSlateApplication::Get();
                const FVector2f Cursor(Geo.AbsoluteToLocal(App.GetCursorPos()));
                const bool bAnimate = !bUserReduced && !bSystemReduced && App.IsActive();
                const FVector2f Target = bAnimate ? FVector2f(
                    FMath::Clamp(Cursor.X / Size.X - .5f, -.5f, .5f),
                    FMath::Clamp(Cursor.Y / Size.Y - .5f, -.5f, .5f)) : FVector2f::ZeroVector;
                const double Now = App.GetCurrentTime();
                const float Blend = 1.f - FMath::Exp(-float(Now - LastPaint) / .35f);
                Offset = bAnimate ? FMath::Lerp(Offset, Target, Blend) : FVector2f::ZeroVector;
                LastPaint = Now;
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
        mutable double LastPaint = 0;
        mutable FVector2f Offset = FVector2f::ZeroVector;
    };
}

void SetGlassNight(bool bNewNight) { bNight = bNewNight; }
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
        SNew(SJadePane).Padding(FMargin(12, 8))[Content]];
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
        + SOverlay::Slot()[SNew(SJadeDrawing).Filigree(Args._Filigree)]
        + SOverlay::Slot()[SNew(SBorder).BorderImage(FStyleDefaults::GetNoBrush()).Padding(Args._Padding)
            .ForegroundColor(FMenuStyle::Get().Ink)[Args._Content.Widget]]];
}
}
