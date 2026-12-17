#include "OpenLegendWalkPlayback.h"
#include "OpenLegendScene.h"

using namespace OpenLegend;

namespace
{
    using FPoint = FOpenLegendWalkPoint;
    constexpr double RouteEpsilon = .001; // One millimetre in wire space.

    // A fresh JSON object can carry the same small route when only another
    // part of the view changed. Such a publication cannot restart its clock.
    bool SameGrant(const FObject& A, const FObject& B)
    {
        if (A == B) return true;
        if (!A || !B || Bool(A, TEXT("followFromAnchor")) != Bool(B, TEXT("followFromAnchor"))
            || !SameWireText(String(A, TEXT("hold")), String(B, TEXT("hold")))
            || NumberOr(A, TEXT("maxSlope"), 0.) != NumberOr(B, TEXT("maxSlope"), 0.)) return false;
        const auto& Left = Array(A, TEXT("legs"));
        const auto& Right = Array(B, TEXT("legs"));
        if (Left.Num() != Right.Num()) return false;
        for (int32 I = 0; I < Left.Num(); ++I)
        {
            if (Left[I] != Right[I] && (!Left[I] || !Right[I] || !FJsonValue::CompareEqual(*Left[I], *Right[I])))
                return false;
        }
        return true;
    }

    bool OnLeg(const FPoint& Foot, const FPoint& From, const FPoint& To)
    {
        if (Foot.Matches(From) || Foot.Matches(To)) return true;
        return SameWireText(From.Surface, To.Surface) && SameWireText(From.Surface, Foot.Surface)
            && Foot.Position.Equals(FMath::ClosestPointOnSegment(Foot.Position, From.Position, To.Position), RouteEpsilon);
    }

    // Return the first unconsumed waypoint. A repeated crossing of the same foot
    // cannot establish continuity without knowing which occurrence Rust meant.
    int32 FindOnPath(const FPoint& Foot, const FPoint& Start, TConstArrayView<FPoint> Path)
    {
        int32 Found = Foot.Matches(Start) ? 0 : INDEX_NONE;
        const FPoint* From = &Start;
        for (int32 I = 0; I < Path.Num(); ++I)
        {
            const auto& To = Path[I];
            if (!Foot.Matches(*From) && OnLeg(Foot, *From, To))
            {
                if (Found != INDEX_NONE) return INDEX_NONE;
                Found = Foot.Position == To.Position && SameWireText(Foot.Surface, To.Surface) ? I + 1 : I;
            }
            From = &To;
        }
        return Found;
    }

    struct FOverlap
    {
        double Seconds = 0.;
        bool bCoveredFirst = false;
    };

    // Walk both prefixes forward from the same named foot. One may split a
    // straight leg into shorter parts. Reversals and different seams break proof.
    FOverlap CommonTravel(const FPoint& Start, TConstArrayView<FPoint> A, TConstArrayView<FPoint> B)
    {
        FOverlap Result;
        const FPoint* From = &Start;
        int32 I = 0, J = 0;
        while (true)
        {
            while (I < A.Num() && From->Matches(A[I])) ++I;
            while (J < B.Num() && From->Matches(B[J])) ++J;
            if (I == A.Num() || J == B.Num()) break;
            if (!FMath::IsNearlyEqual(A[I].Pace, B[J].Pace, UE_DOUBLE_KINDA_SMALL_NUMBER)) break;
            const FPoint* End;
            if (A[I].Matches(B[J])) { End = &A[I++]; ++J; }
            else if (OnLeg(A[I], *From, B[J])) End = &A[I++];
            else if (OnLeg(B[J], *From, A[I])) End = &B[J++];
            else break;
            if (End->Pace > 0.) Result.Seconds += FVector::Distance(From->Position, End->Position) / End->Pace;
            From = End;
        }
        Result.bCoveredFirst = I == A.Num();
        return Result;
    }
}

bool FOpenLegendWalkRef::Matches(const FObject& Ref) const
{
    return Intent && NumberOr(Ref, TEXT("movementIntent"), 0.) == Intent
        && SameWireText(Epoch, String(Ref, TEXT("inputEpoch")));
}

TSharedRef<FJsonObject> FOpenLegendWalkRef::Encode() const
{
    auto Ref = MakeShared<FJsonObject>();
    Ref->SetStringField(TEXT("inputEpoch"), Epoch);
    Ref->SetNumberField(TEXT("movementIntent"), Intent);
    return Ref;
}

bool FOpenLegendWalkPoint::Matches(const FOpenLegendWalkPoint& Other) const
{
    return SameWireText(Surface, Other.Surface) && Position.Equals(Other.Position, RouteEpsilon);
}

FOpenLegendWalkPlayback::FOpenLegendWalkPlayback(FPoint Start, double Heading, double Pace, double Slope,
    double Now, double HoldWindow)
    : Drawn(MoveTemp(Start)), Yaw(Heading), Speed(Pace), MaxSlope(Slope),
      TickedAt(Now), RouteReceivedAt(Now), InputExpiry(HoldWindow)
{
    Trail.Add(Drawn);
}

void FOpenLegendWalkPlayback::HoldUntil(double Until)
{
    if (!HasGrant() && (!WaitingUntil || Until < *WaitingUntil)) WaitingUntil = Until;
}

void FOpenLegendWalkPlayback::KeepTrail(TConstArrayView<FPoint> Recent)
{
    if (Recent.IsEmpty() || !Recent.Last().Matches(Drawn)) return;
    Trail.Reset();
    Trail.Append(Recent.GetData(), Recent.Num());
}

bool FOpenLegendWalkPlayback::Owns(const FObject& Route) const
{
    if (!HasGrant() || !SameWireText(ActionId, String(Route, TEXT("actionId")))) return false;
    const auto Ref = Object(Route, TEXT("walk"));
    return Walk.Intent ? Walk.Matches(Ref) : !Ref;
}

bool FOpenLegendWalkPlayback::Observe(FObject Route, const FPoint& Confirmed, double Now, double Ratio, bool bClockChanged)
{
    if (HasGrant() && !Owns(Route))
    {
        // A Stop or accepted replacement fences every old leg immediately.
        // Retain the drawn trail solely for a checked return to Rust's foot.
        ActionId.Reset();
        Walk = {};
        Latest.Reset();
        Anchor.Reset();
        Path.Reset();
        Next = RetraceThrough = 0;
        bInstalled = bRefresh = bConstrained = false;
        bFenceJoin = true;
        WaitingUntil = Now;
    }
    if (!Route) return WaitingUntil.IsSet();
    if (!HasGrant())
    {
        ActionId = String(Route, TEXT("actionId"));
        if (ActionId.IsEmpty()) return false;
        const auto Ref = Object(Route, TEXT("walk"));
        Walk = {String(Ref, TEXT("inputEpoch")), int64(NumberOr(Ref, TEXT("movementIntent"), 0.))};
        TickedAt = Now;
    }
    if (bClockChanged)
    {
        Reanchor(Confirmed, Yaw, Now);
        Anchor.Reset();
        Latest.Reset();
    }
    if (!Anchor || !Anchor->Matches(Confirmed) || !SameGrant(Latest, Route))
    {
        const bool bEmpty = Array(Route, TEXT("legs")).IsEmpty();
        const bool bNewConstraint = Bool(Route, TEXT("followFromAnchor"));
        const bool bFence = bNewConstraint || bConstrained || WaitingUntil.IsSet();
        if (bEmpty || bFence || (bRefresh && Latest && !KeepPendingContinuity(Ratio)))
        {
            Path.Reset();
            Next = 0;
            bFenceJoin = true;
            TickedAt = Now;
        }
        if (!bEmpty) WaitingUntil.Reset();
        else if (!WaitingUntil) WaitingUntil = Now + InputExpiry;
        bConstrained = bNewConstraint;
        bRefresh = true;
        RouteReceivedAt = Now;
        Anchor = Confirmed;
    }
    Latest = MoveTemp(Route);
    MaxSlope = NumberOr(Latest, TEXT("maxSlope"), 0.);
    return true;
}

bool FOpenLegendWalkPlayback::ReadPoints(FObject Route, FPath& Points) const
{
    if (!Anchor) return false;
    FVector From = Anchor->Position;
    for (const auto& Entry : Array(Route, TEXT("legs")))
    {
        const auto Leg = Record(Entry);
        const auto Row = Object(Leg, TEXT("to"));
        const double Seconds = NumberOr(Leg, TEXT("gameSeconds"), -1.);
        FPoint P;
        if (!Point(Row, P.Position) || (P.Surface = String(Row, TEXT("surfaceId"))).IsEmpty()
            || !FMath::IsFinite(Seconds) || Seconds < 0. || ((From == P.Position) != (Seconds == 0.)))
        {
            Points.Reset();
            return false;
        }
        if (Seconds > 0.) P.Pace = FVector::Dist(From, P.Position) / Seconds;
        From = P.Position;
        Points.Add(MoveTemp(P));
    }
    return true;
}

// Build the directed connection from the last displayed foot to this grant.
// Rust can be behind the display on a traversed leg or ahead on an old one.
bool FOpenLegendWalkPlayback::JoinForward(const FPoint& Confirmed, FPath& Incoming, FPath& Lead) const
{
    if (Drawn.Position == Confirmed.Position && SameWireText(Drawn.Surface, Confirmed.Surface)) return true;
    // Passing the same point on an unrelated later leg cannot grant a shortcut.
    const auto History = MakeArrayView(Trail).RightChop(1);
    const int32 Start = FindOnPath(Confirmed, Trail[0], History);
    if (Start != INDEX_NONE)
    {
        const int32 End = FindOnPath(Drawn, Confirmed, Incoming);
        if (End != INDEX_NONE && CommonTravel(Confirmed, History.RightChop(Start), Incoming).bCoveredFirst)
        {
            if (End > 0) Incoming.RemoveAt(0, End, EAllowShrinking::No);
            return true;
        }
    }
    const auto Remaining = MakeArrayView(Path).RightChop(Next);
    const int32 At = FindOnPath(Confirmed, Drawn, Remaining);
    if (At == INDEX_NONE || At > MaxCarryCorners ||
        CommonTravel(Confirmed, Remaining.RightChop(At), Incoming).Seconds <= 0.)
        return false;
    Lead.Append(Remaining.GetData(), At);
    if (Lead.IsEmpty() || !Lead.Last().Matches(Confirmed))
    {
        if (!Remaining.IsValidIndex(At)) return false;
        Lead.Add(Confirmed);
        Lead.Last().Pace = Remaining[At].Pace;
    }
    return true;
}

bool FOpenLegendWalkPlayback::KeepPendingContinuity(double Ratio)
{
    FPath Pending, Joined;
    if (!Anchor || !ReadPoints(Latest, Pending) || Pending.IsEmpty()
        || !JoinForward(*Anchor, Pending, Joined)) return false;
    Joined.Append(MoveTemp(Pending));

    // Another grant arrived before a frame. Before the pending grant arrived
    // the old prefix may have had only a few millimetres left. After receipt
    // the walker could use the extension. Bound the old time by the common
    // duration, then let InstallRoute compare this pending grant with the new one.
    const auto Overlap = CommonTravel(Drawn, MakeArrayView(Path).RightChop(Next), Joined);
    bFenceJoin |= !Overlap.bCoveredFirst;
    const double Before = RouteReceivedAt - TickedAt;
    if (Before > 0.)
    {
        const double Earned = Ratio > 0. && Before <= ContinuitySeconds ? FMath::Min(Before, Overlap.Seconds / Ratio) : 0.;
        TickedAt = RouteReceivedAt - Earned;
    }
    Path = MoveTemp(Joined);
    Next = RetraceThrough = 0;
    bInstalled = true;
    return true;
}

void FOpenLegendWalkPlayback::RecordTravel(FTrail& Recent, const FPoint& Foot)
{
    if (Recent.Last().Position == Foot.Position && SameWireText(Recent.Last().Surface, Foot.Surface)) return;
    if (Recent.Num() > 1 && FMath::IsNearlyEqual(Recent.Last().Pace, Foot.Pace)
        && OnLeg(Recent.Last(), Recent[Recent.Num() - 2], Foot))
    {
        // A continued segment needs no additional corner or support allocation.
        Recent.Last().Position = Foot.Position;
        if (!SameWireText(Recent.Last().Surface, Foot.Surface)) Recent.Last().Surface = Foot.Surface;
        return;
    }
    if (Recent.Num() > MaxCarryCorners) Recent.RemoveAt(0, 1, EAllowShrinking::No);
    Recent.Add(Foot);
}

bool FOpenLegendWalkPlayback::RetraceTo(const FPoint& Foot, FPath& Out) const
{
    if (Drawn.Position == Foot.Position && SameWireText(Drawn.Surface, Foot.Surface)) return true;
    if (Trail.IsEmpty()) return false;
    const auto History = MakeArrayView(Trail).RightChop(1);
    const int32 At = FindOnPath(Foot, Trail[0], History);
    if (At == INDEX_NONE) return false;
    for (int32 I = Trail.Num() - 2; I >= At + 1; --I) Out.Add(Trail[I]);
    Out.Add(Foot);
    return true;
}

double FOpenLegendWalkPlayback::InstallRoute(const AOpenLegendScene& Scene, const FPoint& Confirmed,
    double ConfirmedYaw, double Ratio, double Width, double Height)
{
    bRefresh = false;
    RetraceThrough = 0;
    const bool bCarry = bInstalled && !bFenceJoin;
    bInstalled = true;
    bFenceJoin = bConstrained;
    FPath Incoming;
    if (!ReadPoints(Latest, Incoming) && !WaitingUntil) WaitingUntil = RouteReceivedAt + InputExpiry;
    for (const auto& End : Incoming) Speed = FMath::Max(Speed, End.Pace);
    if (WaitingUntil)
    {
        Path.Reset();
        Next = 0;
        return 0.;
    }
    const auto Remaining = MakeArrayView(Path).RightChop(Next);
    FPath Joined;
    const bool bJoined = bCarry && JoinForward(Confirmed, Incoming, Joined);
    if (FVector::Dist(Drawn.Position, Confirmed.Position) > Ratio * Speed * ContinuitySeconds + RouteEpsilon
        || (!bJoined && !RetraceTo(Confirmed, Joined)))
    {
        Drawn = Confirmed;
        Yaw = ConfirmedYaw;
        Trail.Reset();
        Trail.Add(Drawn);
        Path = MoveTemp(Incoming);
        Next = 0;
        return 0.;
    }
    if (!bJoined) RetraceThrough = Joined.Num();
    Joined.Append(MoveTemp(Incoming));
    const double Carry = bJoined ? CommonTravel(Drawn, Remaining, Joined).Seconds : 0.;
    Path = MoveTemp(Joined);
    Next = 0;
    return Carry;
}

TArray<FOpenLegendWalkPlayback::FPoint> FOpenLegendWalkPlayback::ReleaseHandoffRoute(
    const AOpenLegendScene& Scene, const FPoint& Confirmed, double Ratio, double Width, double Height)
{
    if (bRefresh) InstallRoute(Scene, Confirmed, Yaw, Ratio, Width, Height);
    TArray<FPoint> Route;
    Route.Append(Trail);
    if (!WaitingUntil && Next < Path.Num()) Route.Append(Path.GetData() + Next, Path.Num() - Next);
    return Route;
}

void FOpenLegendWalkPlayback::Reanchor(const FPoint& Confirmed, double Heading, double Now)
{
    Drawn = Confirmed;
    Yaw = Heading;
    Trail.Reset();
    Trail.Add(Drawn);
    Path.Reset();
    Next = RetraceThrough = 0;
    bRefresh = HasGrant();
    bInstalled = false;
    TickedAt = Now;
}

void FOpenLegendWalkPlayback::Advance(const AOpenLegendScene& Scene, double& Budget, double Width, double Height)
{
    while (Next < Path.Num())
    {
        const auto& Goal = Path[Next];
        const FVector Before = Drawn.Position;
        const double Pace = Next < RetraceThrough ? Speed : Goal.Pace;
        if (Budget <= 0. && Before != Goal.Position) break;
        double Metres = Budget * Pace;
        const bool bReached = Scene.AdvanceWalkWaypoint(Drawn.Position, Drawn.Surface, Goal.Position, Goal.Surface,
            Metres, Width, Height, MaxSlope);
        if (Pace > 0.) Budget = Metres / Pace;
        Drawn.Pace = Pace;
        if (Next < RetraceThrough && Trail.Num() > 1)
        {
            // Consume the same breadcrumb on the way back. Appending a reversed
            // segment would send the next frame out to the corner we just left.
            if (Drawn.Matches(Trail[Trail.Num() - 2])) Trail.Pop(EAllowShrinking::No);
            Trail.Last() = Drawn;
        }
        else RecordTravel(Trail, Drawn);
        const FVector Delta = Drawn.Position - Before;
        if (Delta.X != 0. || Delta.Z != 0.) Yaw = FMath::RadiansToDegrees(FMath::Atan2(-Delta.X, Delta.Z));
        if (!bReached) break;
        ++Next;
    }
}

bool FOpenLegendWalkPlayback::Draw(const AOpenLegendScene& Scene, double Now, double Ratio, double Width,
    double Height, const FVector& ConfirmedPosition, const FString& ConfirmedSupport, double ConfirmedYaw)
{
    const FPoint Confirmed{ConfirmedPosition, ConfirmedSupport};
    if (Geometry && *Geometry != Scene.CameraGeometryRevision()) Reanchor(Confirmed, ConfirmedYaw, Now);
    Geometry = Scene.CameraGeometryRevision();
    const double PreviousTick = TickedAt;
    double BudgetFrom = TickedAt;
    double PreReceiptSeconds = 0.;
    if (bRefresh)
    {
        const double Carry = InstallRoute(Scene, Confirmed, ConfirmedYaw, Ratio, Width, Height);
        const double Before = RouteReceivedAt - TickedAt;
        if (Before > 0. && Before <= ContinuitySeconds)
            PreReceiptSeconds = FMath::Min(Carry, Before * Ratio);
        BudgetFrom = FMath::Max(TickedAt, RouteReceivedAt);
    }
    double Budget = PreReceiptSeconds + FMath::Max(0., Now - BudgetFrom) * Ratio;
    TickedAt = Now;
    if (WaitingUntil)
    {
        if (Now < *WaitingUntil) return true;
        Yaw = ConfirmedYaw;
        if (Drawn.Matches(Confirmed)) return HasGrant();
        FPath Return;
        double ReturnSeconds = Ratio * FMath::Max(0., Now - FMath::Max(PreviousTick, *WaitingUntil));
        if (RetraceTo(Confirmed, Return) &&
            FVector::Dist(Drawn.Position, Confirmed.Position) <= Ratio * Speed * ContinuitySeconds)
        {
            Path = MoveTemp(Return);
            RetraceThrough = Path.Num();
            Next = 0;
            Advance(Scene, ReturnSeconds, Width, Height);
            Path.Reset();
            Next = RetraceThrough = 0;
            if (Drawn.Matches(Confirmed) || ReturnSeconds <= UE_DOUBLE_SMALL_NUMBER)
                return HasGrant() || !Drawn.Matches(Confirmed);
        }
        Reanchor(Confirmed, ConfirmedYaw, Now);
        return HasGrant();
    }
    Advance(Scene, Budget, Width, Height);
    if (Next < RetraceThrough && Budget > UE_DOUBLE_SMALL_NUMBER)
        Reanchor(Confirmed, ConfirmedYaw, Now);
    return HasGrant();
}
