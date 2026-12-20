// Copyright Open Legend contributors
#include "OpenLegendVoices.h"

#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "OpenLegendGlass.h"
#include "OpenLegendMenuStyle.h"
#include "OpenLegendScene.h"
#include "Rendering/DrawElements.h"
#include "Slate/SceneViewport.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SCanvas.h"
#include "Widgets/SOverlay.h"
#include "Widgets/SViewport.h"
#include "Widgets/Text/STextBlock.h"

namespace OpenLegendSpeech
{
namespace
{
struct FPlacement
{
    FVector2D Point = FVector2D::ZeroVector;
    FVector2D Arrow = FVector2D::ZeroVector;
    bool bApproximate = false;
};

class SSpeechMarks final : public SLeafWidget
{
public:
    SLATE_BEGIN_ARGS(SSpeechMarks) {} SLATE_END_ARGS()
    void Construct(const FArguments&)
    {
        SetVisibility(EVisibility::HitTestInvisible);
        ForceVolatile(true);
    }
    TWeakPtr<FLine> Entry;
    FPlacement Placement;
    bool bNarrow = false;

private:
    FVector2D ComputeDesiredSize(float) const override { return FVector2D::ZeroVector; }

    int32 OnPaint(const FPaintArgs&, const FGeometry& G, const FSlateRect&, FSlateWindowElementList& Out,
        int32 Z, const FWidgetStyle&, bool) const override
    {
        const auto Line = Entry.Pin();
        if (!Line || !Line->bVisible) return Z;
        const FVector2D Size = G.GetLocalSize();
        const auto& Style = OpenLegend::FMenuStyle::Get();
        const FLinearColor Silver(.83f, .9f, .97f);
        const auto Draw = [&](TArray<FVector2D> Points, float Thickness)
        {
            FSlateDrawElement::MakeLines(Out, Z, G.ToPaintGeometry(), Points, ESlateDrawEffect::None,
                Silver, true, Thickness);
        };
        const auto Arc = [&](FVector2D Centre, float Radius, float Fraction, float Thickness)
        {
            TArray<FVector2D> Points;
            Points.Reserve(25);
            for (int I = 0; I <= 24; ++I)
            {
                const float A = Fraction * I * PI / 12;
                Points.Add(Centre + FVector2D(FMath::Sin(A), -FMath::Cos(A)) * Radius);
            }
            Draw(MoveTemp(Points), Thickness);
        };
        if (Line->Remaining > 0) Arc({Size.X * .5, Size.Y - 8}, 4, Line->Remaining / Line->Duration, 1.f);
        if (Line->Level > 0)
        {
            const FVector2D C(Size.X - 18, Size.Y - (bNarrow ? 14 : 25));
            Arc(C, 9, 1, 1.6f);
            const float Level = OpenLegend::IsGlassMotionReduced() ? .64f : Line->Level;
            const float Heights[] = {1.4f + Level * 2.f, 2.6f + Level * 3.4f, 1.6f + Level * 2.8f};
            for (int I = 0; I < 3; ++I)
            {
                const auto P = C + FVector2D((I - 1) * 4, 0);
                Draw({P - FVector2D(0, Heights[I]), P + FVector2D(0, Heights[I])}, 2.f);
            }
        }
        if (!Placement.Arrow.IsNearlyZero())
        {
            const FVector2D D = Placement.Arrow;
            const FVector2D Side(-D.Y, D.X);
            const FVector2D C(17, Size.Y - 10);
            Draw({C - D * 6, C + D * 6}, 1.5f);
            Draw({C + Side * 4, C + D * 6, C - Side * 4}, 1.5f);
            if (Placement.bApproximate)
            {
                const FString Elevation = OpenLegend::String(OpenLegend::Object(Line->Speech, TEXT("direction")), TEXT("elevation"));
                const FString Cue = Elevation == TEXT("above") ? TEXT("Approx. above")
                    : Elevation == TEXT("below") ? TEXT("Approx. below") : TEXT("Approx.");
                FSlateDrawElement::MakeText(Out, Z, G.ToPaintGeometry(Size, FSlateLayoutTransform(FVector2D(28, Size.Y - 17))),
                    Cue, Style.Body(8), ESlateDrawEffect::None, Silver);
            }
        }
        return Z;
    }
};

// Each slot measures only when its text or wrapping changes. Camera motion,
// countdown and the signal never require remeasuring the text.
class SSpeechHud final : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SSpeechHud) {} SLATE_END_ARGS()

    void Construct(const FArguments&, APlayerController* Player, AOpenLegendScene* World, FVoices* Reader,
        TFunction<void(const FGeometry&, TArray<FSlateRect>&)> Obstacles)
    {
        Owner = Player;
        Scene = World;
        Voices = Reader;
        Occupied = MoveTemp(Obstacles);
        SetVisibility(EVisibility::HitTestInvisible);
        auto Layer = SNew(SCanvas);
        ChildSlot[Layer];
        const auto& Style = OpenLegend::FMenuStyle::Get();
        for (auto& Cell : Cells)
        {
            Layer->AddSlot().Expose(Cell.Slot)[
                SAssignNew(Cell.Panel, SBorder).BorderImage(&Style.Hud).Padding(0)
                    .Visibility(EVisibility::Collapsed)[SNew(SOverlay)
                        + SOverlay::Slot().HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(10, 6, 0, 0)[
                            SAssignNew(Cell.Label, STextBlock).Font(Style.Body(12)).ColorAndOpacity(Style.Ink)
                                .WrappingPolicy(ETextWrappingPolicy::AllowPerCharacterWrapping)]
                        + SOverlay::Slot()[SAssignNew(Cell.Marks, SSpeechMarks)]]];
        }
    }

    void Tick(const FGeometry& Geometry, double Time, float Delta) override
    {
        SCompoundWidget::Tick(Geometry, Time, Delta);
        if (!Owner.IsValid() || !Scene.IsValid()) return;
        if (Voices->Entries().IsEmpty() && !bDisplayed) return;
        const auto* World = Owner->GetWorld();
        const auto* Client = World ? World->GetGameViewport() : nullptr;
        const auto* Viewport = Client ? Client->GetGameViewport() : nullptr;
        const FVector2D Bounds = Geometry.GetLocalSize();
        const bool bShow = !Voices->Suspended() && Viewport && Viewport->GetSizeXY().GetMin() > 0 && Bounds.GetMin() > 0;
        Blocked.Reset();
        if (bShow) Occupied(Geometry, Blocked);
        bDisplayed = false;
        for (auto& Cell : Cells) Cell.bUsed = false;
        const auto PlaceEntry = [&](const TSharedPtr<FLine>& Line)
        {
            auto& Cell = Cells[Line->Slot];
            Cell.Measure(Line, Bounds, Geometry.GetAccumulatedLayoutTransform().GetScale());
            bDisplayed = true;
            if (!Place(Cell, *Line, Geometry, *Viewport))
            {
                if (!Line->TryCompactPiece()) return;
                Cell.Measure(Line, Bounds, Geometry.GetAccumulatedLayoutTransform().GetScale());
                if (!Place(Cell, *Line, Geometry, *Viewport)) return;
            }
            Cell.Slot->SetPosition(Cell.Marks->Placement.Point);
            Cell.Panel->SetVisibility(EVisibility::HitTestInvisible);
            Cell.bUsed = Line->bVisible = true;
        };
        TArray<TSharedPtr<FLine>, TInlineAllocator<FVoices::Slots>> Yielding;
        for (const auto& Line : Voices->Entries())
        {
            Line->bVisible = false;
            if (!bShow || Line->Slot == INDEX_NONE) continue;
            if (Line->bYieldPlacement && Line->Waiting()) Yielding.Add(Line);
            else PlaceEntry(Line);
        }
        for (const auto& Line : Yielding) PlaceEntry(Line);
        for (auto& Cell : Cells)
        {
            if (Cell.bUsed) continue;
            Cell.Panel->SetVisibility(EVisibility::Collapsed);
            if (!Cell.Marks->Entry.IsValid() && !Cell.Piece.IsEmpty())
            {
                Cell.Label->SetText(FText::GetEmpty());
                Cell.Piece = FText::GetEmpty();
#if WITH_ACCESSIBILITY
                Cell.Label->SetAccessibleBehavior(EAccessibleBehavior::NotAccessible);
#endif
            }
        }
    }

private:
    struct FCell
    {
        SCanvas::FSlot* Slot = nullptr;
        TSharedPtr<SBorder> Panel;
        TSharedPtr<STextBlock> Label;
        TSharedPtr<SSpeechMarks> Marks;
        FVector2D Size = FVector2D::ZeroVector;
        FText Piece;
        float Width = 0, Zoom = 0;
        bool bUsed = false, bPlaying = false;

        void Measure(const TSharedPtr<FLine>& Line, FVector2D Bounds, float Scale)
        {
            const bool bNarrow = Bounds.X < 300;
            // Spread longer passages over fewer rows when the view permits.
            const float MaxWidth = Line->End - Line->Start > FLine::CompactGraphemes
                ? FMath::Clamp(float(Bounds.X) * .55f, 360.f, 480.f) : 360.f;
            const float Wrap = FMath::Clamp(float(Bounds.X) - (bNarrow ? 38 : 68), 1.f, MaxWidth);
            const bool bChanged = Marks->Entry.Pin() != Line || !Piece.IdenticalTo(Line->Piece);
            const bool bAudio = Line->Level > 0;
            if (bChanged || bAudio != bPlaying)
            {
                bPlaying = bAudio;
#if WITH_ACCESSIBILITY
                const FText Description = bAudio ? FText::FromString(Line->Piece.ToString() + TEXT(" Voice playing")) : Line->Piece;
                Label->SetAccessibleBehavior(EAccessibleBehavior::Custom, Description);
#endif
            }
            if (!bChanged && Width == Wrap && Scale == Zoom && Marks->bNarrow == bNarrow) return;
            Marks->Entry = Line;
            Marks->bNarrow = bNarrow;
            Width = Wrap;
            Zoom = Scale;
            Piece = Line->Piece;
            Label->SetText(Piece);
            Label->SetWrapTextAt(Width);
            Label->SlatePrepass(Scale);
            Size = Label->GetDesiredSize() + FVector2D(bNarrow ? 20 : 44, bNarrow ? 34 : 24);
            Size.X = FMath::Max(Size.X, Line->Bearing.IsZero() ? 84. : 230.);
            Slot->SetSize(Size);
        }
    };

    bool Place(FCell& Cell, const FLine& Line, const FGeometry& Geometry, const FSceneViewport& Viewport)
    {
        const auto Bounds = Geometry.GetLocalSize();
        const FVector2D Centre = Bounds * .5;
        const auto Size = Cell.Size;
        auto& Location = Cell.Marks->Placement;
        Location = {};
        const auto Fit = [&](FVector2D At)
        {
            const auto Origin = At - Size * .5;
            const FSlateRect Box(Origin.X - 4, Origin.Y - 4, Origin.X + Size.X + 4, Origin.Y + Size.Y + 4);
            if (Box.Left < 0 || Box.Top < 0 || Box.Right > Bounds.X || Box.Bottom > Bounds.Y
                || Blocked.ContainsByPredicate([&](const auto& Other) { return FSlateRect::DoRectanglesIntersect(Other, Box); }))
                return false;
            Location.Point = Origin;
            Blocked.Add(Box);
            return true;
        };
        FVector Eye, Head;
        FRotator Rotation;
        Owner->GetPlayerViewPoint(Eye, Rotation);
        bool bRendered = false;
        const bool bCurrent = Scene->SpeechHead(Line.bSelf, Line.Contact, Head, bRendered);
        FVector2D Pixel, Projected;
        bool bProjected = false;
        if (bCurrent && Owner->ProjectWorldLocationToScreen(Head, Pixel))
        {
            const auto& View = Viewport.GetCachedGeometry();
            const auto Scale = UE::Slate::Viewport::GetViewportLocalToPixelScale(View, FVector2D(Viewport.GetSizeXY()));
            Projected = Geometry.AbsoluteToLocal(View.LocalToAbsolute(Pixel / Scale));
            bProjected = true;
            if (bRendered && Projected.X >= 0 && Projected.X < Bounds.X && Projected.Y >= 0 && Projected.Y < Bounds.Y)
            {
                const FVector2D Target = Projected - FVector2D(0, Size.Y * .5 + 20);
                for (double Shift : {0., -.5, .5, -1., 1.})
                    if (Fit(Target + FVector2D(Size.X * .24 * Shift, Shift == 0 ? 0 : -18))) return true;
                // Adjacent speakers often answer while the first line is
                // still overhead. Try one row higher on this speaker's axis.
                if (Fit(Target - FVector2D(0, Size.Y + 12))) return true;
            }
        }

        const FVector Delta = bCurrent ? Head - Eye : Line.Bearing;
        const FRotator Yaw(0, Rotation.Yaw, 0);
        const auto ViewDelta = Yaw.UnrotateVector(Delta);
        const auto Axis = bProjected ? (Projected - Centre).GetSafeNormal()
            : FVector2D(ViewDelta.Y, -ViewDelta.X).GetSafeNormal();
        const auto PlaceAwayFromHead = [&](FVector2D At)
        {
            if (!Fit(At)) return false;
            Location.Arrow = bProjected ? (Projected - At).GetSafeNormal() : Axis;
            Location.bApproximate = !bCurrent;
            return true;
        };
        if (!Axis.IsNearlyZero())
        {
            const double Radius = FMath::Max(0., FMath::Min3(280., .35 * Bounds.GetMin(),
                (Bounds - Size).GetMin() * .5 - 8));
            if (PlaceAwayFromHead(Centre + Radius * Axis)) return true;
        }
        // Find the gap around each anchor. A fixed grid can miss the space
        // between the corner panels or skip a whole row below a small button.
        for (double Horizontal : {.5, .05, .95})
        {
            const double Anchor = 8 + Size.X * .5 + Horizontal * (Bounds.X - Size.X - 16);
            for (double Top = 12; Top + Size.Y <= Bounds.Y; )
            {
                double Left = 8, Right = Bounds.X - 8, Next = Bounds.Y;
                for (const auto& Box : Blocked)
                {
                    if (Box.Bottom < Top - 4 || Box.Top > Top + Size.Y + 4) continue;
                    Next = FMath::Min(Next, Box.Bottom + 8.);
                    if (Box.Right < Anchor) Left = FMath::Max(Left, Box.Right + 8.);
                    else if (Box.Left > Anchor) Right = FMath::Min(Right, Box.Left - 8.);
                    else { Left = Right; break; }
                }
                if (Right - Left >= Size.X)
                {
                    const double X = FMath::Clamp(Anchor, Left + Size.X * .5, Right - Size.X * .5);
                    if (PlaceAwayFromHead({X, Top + Size.Y * .5})) return true;
                }
                Top = Next;
            }
        }
        return false;
    }

    FCell Cells[FVoices::Slots];
    TWeakObjectPtr<APlayerController> Owner;
    TWeakObjectPtr<AOpenLegendScene> Scene;
    FVoices* Voices = nullptr;
    TArray<FSlateRect> Blocked;
    TFunction<void(const FGeometry&, TArray<FSlateRect>&)> Occupied;
    bool bDisplayed = false;
};
}

TSharedRef<SWidget> MakeSpeechHud(APlayerController& Owner, AOpenLegendScene& Scene, FVoices& Voices,
    TFunction<void(const FGeometry&, TArray<FSlateRect>&)> Occupied)
{
    return SNew(SSpeechHud, &Owner, &Scene, &Voices, MoveTemp(Occupied));
}
}
