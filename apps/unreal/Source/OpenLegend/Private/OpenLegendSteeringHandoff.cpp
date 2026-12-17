#include "OpenLegendSteering.h"
#include "OpenLegendScene.h"

using namespace OpenLegend;

namespace
{
    using FPoint = FOpenLegendWalkPoint;

    // Only run after a direct correction hits something. The old click prefix
    // is bounded (eight granted corners plus the short carry from the prior cut).
    // Find the shortest piece of that ordered route with a clear entrance and exit.
    // A delayed grant may be ahead of the displayed foot or behind it.
    template<typename FClear>
    void FindHandoffCorners(TConstArrayView<FPoint> Route, const FPoint& Drawn,
        const FPoint& Target, const FClear& Clear, int32& First, int32& Last)
    {
        First = Last = INDEX_NONE;
        double Best = TNumericLimits<double>::Max();
        // Sweep each end of each candidate only once. In each traversal direction
        // keep the cheapest reachable entrance seen so far.
        struct FEntrance { int32 Index = INDEX_NONE; double Cost = 0.; } Forward, Backward;
        struct FLink { double From, To; bool bEnter, bExit; };
        TArray<FLink, TInlineAllocator<20>> Links;
        for (int32 I = 0; I < Route.Num(); ++I)
        {
            const auto& Point = Route[I];
            Links.Add({FVector::Dist(Drawn.Position, Point.Position), FVector::Dist(Point.Position, Target.Position),
                Clear(Drawn, Point), Clear(Point, Target)});
        }
        const auto Visit = [&](int32 I, int32 Previous, FEntrance& Entry)
        {
            const auto& Link = Links[I];
            if (Entry.Index != INDEX_NONE)
            {
                if (Clear(Route[Previous], Route[I]))
                    Entry.Cost += FVector::Dist(Route[Previous].Position, Route[I].Position);
                else Entry.Index = INDEX_NONE;
            }
            if (Link.bEnter && (Entry.Index == INDEX_NONE || Link.From < Entry.Cost))
                Entry = {I, Link.From};
            if (Entry.Index != INDEX_NONE && Link.bExit && Entry.Cost + Link.To < Best)
            {
                Best = Entry.Cost + Link.To;
                First = Entry.Index;
                Last = I;
            }
        };
        for (int32 I = 0; I < Route.Num(); ++I)
        {
            Visit(I, I - 1, Forward);
            const int32 J = Route.Num() - 1 - I;
            Visit(J, J + 1, Backward);
        }
    }
}

bool FOpenLegendSteering::BeginWalkTakeover(double SampleAt)
{
    if (bTakingOver) return true;
    double Speed, Slope;
    CurrentWalkTerms(Speed, Slope);
    if (!bPose || !bControlling || bAwaitingInputScope || Ratio <= 0. || Expiry <= 0.
        || Width <= 0. || Height <= 0. || Support.IsEmpty() || Token.IsEmpty()) return false;

    bTakingOver = true;
    if (Speed > 0.)
    {
        const bool bDrawn = LastDisplayGeometry && LastDisplayedFoot;
        TakeoverDisplay.Emplace(FTakeoverDisplay{
            bDrawn ? FOpenLegendWalkPoint{*LastDisplayedFoot, LastDisplayedSupport} : FOpenLegendWalkPoint{ConfirmedFoot, Support},
            WalkPresentation ? WalkPresentation->Yaw : ConfirmedYaw, Speed, Slope, SampleAt, SampleAt + FMath::Max(0., Expiry - PreviewUsed),
            LastDisplayGeometry});
        auto& Display = *TakeoverDisplay;
        Display.RouteAnchor = {ConfirmedFoot, Support};
        if (WalkPresentation && WalkPresentation->HasGrant()) Display.ClickPath = MakeUnique<FOpenLegendWalkPlayback>(MoveTemp(*WalkPresentation));
        else if (ConfirmedWalkRoute)
        {
            // The confirmed click may outlive its local preview.
            Display.ClickPath = MakeUnique<FOpenLegendWalkPlayback>(Display.Foot, Display.Yaw, MaximumSpeed, Slope, SampleAt, Expiry);
            Display.ClickPath->Observe(ConfirmedWalkRoute, Display.RouteAnchor, SampleAt, Ratio);
        }
    }
    WalkPresentation.Reset();
    ConfirmedStep.Reset();
    Adjustment.Reset();
    return true;
}

void FOpenLegendSteering::CancelTakeover()
{
    bTakingOver = false;
    TakeoverDisplay.Reset();
}

void FOpenLegendSteering::CaptureKeyDirection(UOpenLegendSession& Session, const AOpenLegendScene* Scene,
    double SampleAt, const FVector2D& Direction)
{
    if (Scene) SampleTakeoverDirection(*Scene, SampleAt, Direction);
    CaptureDirection(Session, SampleAt, Direction);
}

void FOpenLegendSteering::SampleTakeoverDirection(const AOpenLegendScene& Scene, double SampleAt, const FVector2D& Direction)
{
    if (!TakeoverDisplay) return;
    // Pay the previous direction through the actual key edge. A tap or turn
    // entirely between frames is visible once even before Rust publishes the switch.
    if (!TakeoverDisplay->PreviousPrediction) AdvanceTakeoverPreview(Scene, SampleAt);
    if (TakeoverDisplay) TakeoverDisplay->Direction = Direction;
}

void FOpenLegendSteering::AdvanceTakeoverPreview(const AOpenLegendScene& Scene, double Now)
{
    auto& Display = *TakeoverDisplay;
    if (Display.Geometry && *Display.Geometry != Scene.CameraGeometryRevision())
    {
        TakeoverDisplay.Reset();
        return;
    }
    Display.Geometry = Scene.CameraGeometryRevision();
    const double Through = FMath::Min(Display.PreviewUntil, Display.GrantedAt ? *Display.GrantedAt : Now);
    const double Seconds = FMath::Max(0., FMath::Min(Now, Through) - Display.SampleAt);
    Display.SampleAt = FMath::Max(Display.SampleAt, Now);
    if (Seconds <= 0. || Display.Direction.IsNearlyZero()) return;
    const auto Step = Scene.SteerStep(Display.Foot.Position, Display.Foot.Surface, Display.Direction,
        Seconds * Ratio, Display.Speed, Width, Height, Display.Slope);
    if (!Step.LastDirection.IsNearlyZero())
        Display.Yaw = FMath::RadiansToDegrees(FMath::Atan2(-Step.LastDirection.X, Step.LastDirection.Y));
}

bool FOpenLegendSteering::DrawTakeover(const AOpenLegendScene& Scene, double Now)
{
    auto& Display = *TakeoverDisplay;
    if (!Display.PreviousPrediction)
    {
        AdvanceTakeoverPreview(Scene, Display.GrantedAt ? FMath::Min(*Display.GrantedAt, Now) : Now);
        if (!TakeoverDisplay) return false;
        if (!Display.GrantedAt)
        {
            // An undelivered key can leave the old route moving. Return to
            // Rust when the last route prefix and first-key preview can no
            // longer explain the distance from its confirmed foot.
            const double Envelope = Ratio * MaximumSpeed * (FOpenLegendWalkPlayback::ContinuitySeconds + Expiry);
            if (Now <= Display.PreviewUntil || FVector::Dist(Display.Foot.Position, ConfirmedFoot) <= Envelope)
                return true;
            TakeoverDisplay.Reset();
            return false;
        }
    }
    if (!CanSteer() || !Display.Geometry || *Display.Geometry != Scene.CameraGeometryRevision())
    {
        TakeoverDisplay.Reset();
        return false;
    }

    // The ordinary predictor is the target from the granted server pose. Keep
    // the drawn foot on its actual floor while the two positions converge.
    const auto Predicted = Replay(Scene, true);
    const double FrameSeconds = FMath::Max(0., Now - Display.SampleAt) * Ratio;
    const double FrameMetres = FrameSeconds * MaximumSpeed;
    const FVector PredictedTravel = Predicted.Foot - (Display.PreviousPrediction ? *Display.PreviousPrediction : ConfirmedFoot);
    Display.PreviousPrediction = Predicted.Foot;
    Display.SampleAt = Now;
    // A slide's physical displacement is shorter than the time it used.
    // Budget from newly predicted key time so we do not scale its speed twice.
    double ForwardSeconds = 0.;
    bool bTurnMoved = false;
    if (bMoving && !History.IsEmpty())
    {
        const auto& Span = History.Last();
        const double Through = Span.PredictedThrough(Ratio);
        const bool bTurned = Display.PreviousDirectionSequence != Span.Sequence;
        const double Prior = bTurned ? 0. : Display.PreviousDirectionThrough;
        ForwardSeconds = FMath::Min(FrameSeconds, FMath::Max(0., Through - Prior));
        if (ForwardSeconds > 0.)
        {
            Display.PreviousDirectionSequence = Span.Sequence;
            Display.PreviousDirectionThrough = Through;
            // An earlier span can dominate the net movement across this frame
            // even though the newest direction already moved in replay.
            bTurnMoved = bTurned && Predicted.bHeldMoved;
        }
    }
    // A finished tap has already been drawn from its physical timestamps.
    // Let the accepted replay catch it before making any position correction.
    if (Display.Direction.IsNearlyZero() && !History.IsEmpty()
        && Now - *Display.GrantedAt < FOpenLegendWalkPlayback::ContinuitySeconds)
        return true;

    const FPoint Target{Predicted.Foot, Predicted.Surface};
    const auto Advance = [&](FPoint& From, const FPoint& To, double& Budget)
    {
        return Scene.AdvanceWalkWaypoint(From.Position, From.Surface, To.Position, To.Surface,
            Budget, Width, Height, MaxSlope);
    };
    const auto Clear = [&](FPoint From, const FPoint& To)
    {
        double Budget = FVector::Dist(From.Position, To.Position);
        return Advance(From, To, Budget);
    };
    const FVector Before = Display.Foot.Position;
    const FVector2D Travel(PredictedTravel.X, PredictedTravel.Z);
    // Apply only forward travel from the current physical direction.
    if (ForwardSeconds > 0. && (bTurnMoved || FVector2D::DotProduct(Travel, Display.Direction) > 0.))
    {
        const auto Step = Scene.SteerStep(Display.Foot.Position, Display.Foot.Surface, Display.Direction,
            ForwardSeconds, MetersPerGameSecond, Width, Height, MaxSlope);
        if (!Step.LastDirection.IsNearlyZero())
            Display.Yaw = FMath::RadiansToDegrees(FMath::Atan2(-Step.LastDirection.X, Step.LastDirection.Y));
    }

    const auto AlongKey = [&](const FVector& Delta)
    {
        return FVector2D::DotProduct(FVector2D(Delta.X, Delta.Z), Display.Direction);
    };
    const double Forward = AlongKey(Display.Foot.Position - Before);
    // A slide can move the held key and reach a second obstruction in one frame.
    // Its legal first part still deserves protection from the old click route.
    const bool bProtectForward = bMoving && Blocked.IsNearlyZero() && (Predicted.bComplete || Predicted.bHeldMoved);
    // The old click route only guides reconciliation after this frame's held
    // input. A correction may use half its forward travel, even across several
    // corner links, so an old route cannot make a working key move backwards.
    const auto Opposing = [&](const FVector& Delta)
    {
        return -FVector2D::DotProduct(FVector2D(Delta.X, Delta.Z).GetSafeNormal(), Display.Direction);
    };
    double OpposingBudget = .5 * FMath::Max(0., Forward);
    const auto SpendOpposingTravel = [&](const FVector& From)
    {
        OpposingBudget = FMath::Max(0., OpposingBudget
            - FMath::Max(0., -AlongKey(Display.Foot.Position - From)));
    };
    const auto LimitCorrection = [&](double Budget, double Opposes)
    {
        return bProtectForward && Forward > 0. && Opposes > UE_DOUBLE_KINDA_SMALL_NUMBER
            ? FMath::Min(Budget, OpposingBudget / Opposes) : Budget;
    };
    const auto FollowCorners = [&](double& Budget)
    {
        while (Display.NextCorner != INDEX_NONE && Budget > 0.)
        {
            const auto& Corner = Display.Route[Display.NextCorner];
            const FVector From = Display.Foot.Position;
            const double Offered = LimitCorrection(Budget, Opposing(Corner.Position - From));
            double Unspent = Offered;
            const bool bReached = Advance(Display.Foot, Corner, Unspent);
            Budget -= Offered - Unspent;
            SpendOpposingTravel(From);
            if (!bReached)
            {
                // A leg capped by current input is still legal. Keep it for
                // the next frame instead of searching or snapping to Rust.
                if (Unspent <= UE_DOUBLE_KINDA_SMALL_NUMBER) Budget = 0.;
                break;
            }
            if (Display.NextCorner == Display.LastCorner) Display.NextCorner = INDEX_NONE;
            else Display.NextCorner += Display.LastCorner > Display.NextCorner ? 1 : -1;
        }
    };

    // While the feet are on opposite sides of a corner, walking straight at
    // the moving target every frame would undo the last frame's detour.
    if (Display.NextCorner != INDEX_NONE)
    {
        if (Clear(Display.Foot, Target)) Display.NextCorner = INDEX_NONE;
        else
        {
            const FVector BeforeCorrection = Display.Foot.Position;
            double Budget = FrameMetres;
            FollowCorners(Budget);
            if (Display.Foot.Position != BeforeCorrection || Display.NextCorner == INDEX_NONE
                || Budget <= UE_DOUBLE_KINDA_SMALL_NUMBER)
            {
                Display.BlockedSince.Reset();
                return true;
            }
            // A visible occupant may have closed this leg. A fresh search can
            // enter the route elsewhere and excludes currently blocked links.
            Display.NextCorner = INDEX_NONE;
        }
    }
    const FVector ToPrediction = Predicted.Foot - Display.Foot.Position;
    const double Distance = ToPrediction.Size();
    if (Distance <= UE_DOUBLE_KINDA_SMALL_NUMBER)
    {
        TakeoverDisplay.Reset();
        return false;
    }
    const double Opposes = Opposing(ToPrediction);
    if (bProtectForward && Forward <= 0. && Opposes > UE_DOUBLE_KINDA_SMALL_NUMBER && Clear(Display.Foot, Target))
        return true; // A delayed clear-ground cut will catch up with the held key.

    double Correction = LimitCorrection(FMath::Min(FrameMetres, Distance), Opposes);
    const FVector2D Toward(ToPrediction.X, ToPrediction.Z);
    const FVector2D TowardDirection = Toward.GetSafeNormal();
    if (Correction <= 0.) return true;
    const FVector BeforeCorrection = Display.Foot.Position;
    bool bReached = false;
    if (SameWireText(Display.Foot.Surface, Predicted.Surface) || Toward.IsNearlyZero())
        bReached = Advance(Display.Foot, Target, Correction);
    else
    {
        double Travelled = 0.;
        Scene.ConstrainStep(Display.Foot.Position, Display.Foot.Surface, TowardDirection, Correction,
            Width, Height, MaxSlope, true, nullptr, &Travelled);
        Correction = FMath::Max(0., Correction - Travelled);
        bReached = Display.Foot.Matches(Target);
    }
    if (bReached)
    {
        TakeoverDisplay.Reset();
        return false;
    }
    SpendOpposingTravel(BeforeCorrection);
    if (Correction > UE_DOUBLE_KINDA_SMALL_NUMBER)
    {
        if (Display.ClickPath)
        {
            Display.Route = Display.ClickPath->ReleaseHandoffRoute(Scene, Display.RouteAnchor, Ratio, Width, Height);
            Display.ClickPath.Reset();
        }
        if (!Display.Route.IsEmpty() && Display.NextCorner == INDEX_NONE && Now >= Display.NextRouteCheck)
        {
            FindHandoffCorners(Display.Route, Display.Foot, Target, Clear, Display.NextCorner, Display.LastCorner);
            Display.NextRouteCheck = Now + Renewal;
        }
        if (Display.NextCorner != INDEX_NONE) FollowCorners(Correction);
        else
        {
            // No retained corner connects these feet. A checked slide can
            // still round a glancing obstacle during the correction.
            auto Slide = Display.Foot;
            Scene.SlideCorrection(Slide.Position, Slide.Surface, Target.Position,
                Correction, Width, Height, MaxSlope);
            // A tangent can oppose the key more than the original correction
            // direction. Check its actual displacement before displaying it.
            if (!bProtectForward || Forward <= 0.
                || -AlongKey(Slide.Position - Display.Foot.Position) <= OpposingBudget + UE_DOUBLE_KINDA_SMALL_NUMBER)
                Display.Foot = MoveTemp(Slide);
            else
                Correction = 0.;
        }
    }
    if (Display.Foot.Position != BeforeCorrection || Correction <= UE_DOUBLE_KINDA_SMALL_NUMBER)
        Display.BlockedSince.Reset();
    else if (!Display.BlockedSince)
        Display.BlockedSince = Now;
    else if (Now - *Display.BlockedSince >= FOpenLegendWalkPlayback::ContinuitySeconds)
    {
        // No public route or legal local step has been able to close this gap.
        // A genuinely disconnected floor or closed doorway requires Rust's cut.
        TakeoverDisplay.Reset();
        return false;
    }
    return true;
}
