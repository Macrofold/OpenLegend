#include "OpenLegendSteering.h"

#include "OpenLegendCoordinates.h"
#include "OpenLegendScene.h"
#include "Net/OpenLegendSession.h"
#include "Components/PrimitiveComponent.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

using namespace OpenLegend;

namespace
{
    constexpr int64 MaxSequence = 9007199254740991LL;
    constexpr double DirectionSendInterval = 1. / 20.; // SPX-L01 replaceable direction traffic.

    constexpr double ContinuousUpdateSeconds = 0.18;

    double PredictedSteeringTime(double LocalGameSeconds, double ClockRatio, double MarginSeconds)
    {
#if UE_BUILD_DEVELOPMENT
        static const bool bDisabled = FParse::Param(FCommandLine::Get(), TEXT("OpenLegendDisableSteeringPredictionMargin"));
        if (bDisabled) return LocalGameSeconds;
#endif
        // Local key edges and server admission do not occur at the same instant.
        // Build a small margin without waiting a frame before showing motion.
        return FMath::Max(LocalGameSeconds * .5, LocalGameSeconds - MarginSeconds * ClockRatio);
    }

    bool BlendSteeringCorrection()
    {
#if UE_BUILD_DEVELOPMENT
        static const bool bEnabled = !FParse::Param(FCommandLine::Get(), TEXT("OpenLegendDisableSteeringBlend"));
        return bEnabled;
#else
        return true;
#endif
    }

    int64 ReadSequence(const FObject& Object, const TCHAR* Field)
    {
        const double Sequence = NumberOr(Object, Field, 0);
        return Sequence >= 0 && Sequence <= MaxSequence && FMath::FloorToDouble(Sequence) == Sequence ? int64(Sequence) : 0;
    }
}

void FOpenLegendSteering::Clear(bool bKeepInputSequence, bool bKeepRelease)
{
    for (auto& Post : DirectionPosts) Withdraw(Post);
    Withdraw(StopPost);
    DiscardRenewalWaits(bKeepRelease);
    FOpenLegendSteering Next;
    if (bKeepInputSequence)
    {
        // A temporary gap drops the pose, gesture and callbacks. Keep only
        // enough to avoid reusing a sent ID if the same authority returns.
        Next.Epoch = MoveTemp(Epoch);
        Next.Token = MoveTemp(Token);
        Next.Sequence = Sequence;
        Next.MovementIntent = MovementIntent;
        // A reconnect can close only the actual lost gesture. Preserve its
        // anchor and original lease even if a later press had queued behind it.
        Next.bFencePreviousInput = bFencePreviousInput || AnchorSequence != 0 || CancelSequence != 0;
        Next.CancelIntent = AnchorSequence ? MovementIntent : CancelIntent;
        Next.CancelAnchor = AnchorSequence ? AnchorSequence : CancelAnchor;
        Next.CancelUntil = AnchorSequence ? FPlatformTime::Seconds() + Expiry : CancelUntil;
        Next.RenewalSequence = RenewalSequence;
    }
    if (bKeepRelease)
    {
        Next.ReleaseLease = MoveTemp(ReleaseLease);
        Next.RenewalPosts = MoveTemp(RenewalPosts);
        Next.ReplyLifetime = MoveTemp(ReplyLifetime);
        Next.MovementGeneration = MovementGeneration + 1;
        // Movement tokens fence timed keys only. The ordered choice and its
        // response remain valid throughout the same controller epoch.
        Next.MovementIntent = MovementIntent;
        Next.Mode = MoveTemp(Mode);
        Next.WalkPresentation = MoveTemp(WalkPresentation);
        Next.SteeringTrail = MoveTemp(SteeringTrail);
        Next.LastDisplayedYaw = LastDisplayedYaw;
        Next.PreviewUsed = PreviewUsed;
        Next.LastDisplayGeometry = LastDisplayGeometry;
        Next.LastDisplayedFoot = LastDisplayedFoot;
        Next.LastDisplayedSupport = MoveTemp(LastDisplayedSupport);
    }
    else DropMode();
    *this = MoveTemp(Next);
}

bool FOpenLegendSteering::CanSteer() const
{
    return bControlling && (!bAwaitingInputScope || Recovery == ERecovery::Waiting)
        && Width > 0. && Height > 0. && Ratio > 0 && Renewal > 0 && Expiry > 0
        && ((bMaySteer && MetersPerGameSecond > 0.) || TakingOverWalk());
}

bool FOpenLegendSteering::CanStopLocomotion() const
{
    return bControlling && (HasWalkToReplace() || bNeedsStop || bServerPending || HasUnsettledInput() || Active);
}

bool FOpenLegendSteering::KeepsDestinationMarker(int64 Marker, double Now) const
{
    if (!Marker || Marker != MovementIntent) return false;
    if (Mode) return !Mode->bStop && (Mode->bConfirmed || Now < Mode->Deadline);
    return WalkPresentation && WalkPresentation->HasGrant()
        && WalkPresentation->Walk.Intent == Marker && SameWireText(Epoch, WalkPresentation->Walk.Epoch);
}

void FOpenLegendSteering::DropMode()
{
    if (Mode && Mode->CancelWait) Mode->CancelWait();
    Mode.Reset();
}

void FOpenLegendSteering::KeepPreviewCharge()
{
    if (Ratio > 0.) PreviewUsed = FMath::Min(Expiry, PreviewUsed + UnconfirmedGameSeconds / Ratio);
    UnconfirmedGameSeconds = 0.;
}

void FOpenLegendSteering::RetireSteering()
{
    ++MovementGeneration;
    for (auto& Post : DirectionPosts) Withdraw(Post);
    Withdraw(StopPost);
    DiscardRenewalWaits(true);
    CancelTakeover();
    Recovery = ERecovery::None;
    LocalDirection = FVector2D::ZeroVector;
    AnchorSequence = CancelSequence = SentMovement = 0;
    FirstDispatchDeadline = 0.;
    bMoving = bGestureInterrupted = bAwaitingInputScope = bFencePreviousInput = false;
    KeepPreviewCharge();
    History.Reset();
    InputEdges.Reset();
    Adjustment.Reset();
    ConfirmedStep.Reset();
    RecheckBlockedDirection();
}

bool FOpenLegendSteering::WalkTo(UOpenLegendSession& Session, const FObject& Destination, uint64 GeometryRevision,
    FModeFailure Failed)
{
    if (!bControlling || Epoch.IsEmpty() || MovementIntent >= MaxSequence || Ratio <= 0.) return false;
    auto Packet = MakeShared<FJsonObject>();
    for (const TCHAR* Field : {TEXT("position"), TEXT("knownPlace"), TEXT("knownPlot"), TEXT("storageApproach")})
    {
        const auto Value = Object(Destination, Field);
        if (!Value) continue;
        if (!Packet->Values.IsEmpty()) return false;
        Packet->SetObjectField(Field, MakeShared<FJsonObject>(*Value));
        if (FCString::Strcmp(Field, TEXT("position")) == 0)
        {
            FOpenLegendWalkPoint PointGoal;
            PointGoal.Surface = String(Value, TEXT("surfaceId"));
            if (PointGoal.Surface.IsEmpty() || !Point(Value, PointGoal.Position)) return false;
        }
    }
    if (Packet->Values.IsEmpty()) return false;
    const FString Choice = String(Destination, TEXT("choice"));
    if (!Choice.IsEmpty()) Packet->SetStringField(TEXT("choice"), Choice);
    ++MovementIntent;
    const double Now = FPlatformTime::Seconds();
    HoldDisplayedFoot(GeometryRevision, Now);
    StartMode(Session, Packet, false, MoveTemp(Failed));
    return true;
}

bool FOpenLegendSteering::StopLocomotion(UOpenLegendSession& Session, const FOpenLegendWalkRef& Target,
    FModeFailure Failed)
{
    if (!bControlling || Epoch.IsEmpty() || MovementIntent >= MaxSequence) return false;
    auto Packet = MakeShared<FJsonObject>();
    if (Target.Intent)
    {
        if (!SameWireText(Target.Epoch, Epoch) || Target.Intent != MovementIntent) return false;
        Packet->SetObjectField(TEXT("targetWalk"), Target.Encode());
    }
    ++MovementIntent;
    if (WalkPresentation) WalkPresentation->HoldUntil(FPlatformTime::Seconds());
    StartMode(Session, Packet, true, MoveTemp(Failed));
    return true;
}

void FOpenLegendSteering::StartMode(UOpenLegendSession& Session, TSharedRef<FJsonObject> Packet, bool bStop,
    FModeFailure Failed)
{
    const double Now = FPlatformTime::Seconds();
    DropMode();
    RetireSteering();
    Packet->SetStringField(TEXT("kind"), bStop ? TEXT("stop") : TEXT("destination"));
    Packet->SetStringField(TEXT("inputEpoch"), Epoch);
    Packet->SetNumberField(TEXT("movementIntent"), MovementIntent);
    Mode.Emplace();
    Mode->Unsent = MoveTemp(Packet);
    Mode->Failed = MoveTemp(Failed);
    Mode->Deadline = Now + UOpenLegendSession::InputTimeout;
    Mode->bStop = bStop;
    bNeedsStop = bStop;
    DispatchMovementMode(Session, Now);
}

void FOpenLegendSteering::RejectMode(const FString& Reason, double Now)
{
    const bool bStop = Mode->bStop;
    auto Failure = MoveTemp(Mode->Failed);
    DropMode();
    if (!bStop && WalkPresentation) WalkPresentation->HoldUntil(Now);
    if (Failure) Failure(Reason);
}

void FOpenLegendSteering::DispatchMovementMode(UOpenLegendSession& Session, double Now)
{
    if (!Mode) return;
    if (!Mode->bConfirmed && Now >= Mode->Deadline)
    {
        RejectMode(Mode->bStop ? TEXT("Could not confirm the stop. You can stop again.")
            : TEXT("Could not confirm the walk. You can choose another destination."), Now);
        return;
    }
    if (!Mode->Unsent) return;
    using EKind = UOpenLegendSession::ERequestKind;
    const EKind Kind = Mode->bStop ? EKind::Stop : EKind::Destination;
    if (Session.SendInput(Kind, Mode->Unsent, Mode->Deadline, 0.,
        [this, LifeGuard = TWeakPtr<int>(ReplyLifetime), Issued = CurrentIntent()](int32 Status, FObject Result)
        {
            if (!LifeGuard.IsValid() || !Mode || Issued.Intent != MovementIntent || !SameWireText(Epoch, Issued.Epoch)) return;
            bool bAccepted = false;
            if (Status <= 0 || Status >= 500 || !Issued.Matches(Object(Result, TEXT("inputScope")))
                || !Result->TryGetBoolField(TEXT("movementAccepted"), bAccepted)) return;
            if (bAccepted) Mode->bConfirmed = true;
            else RejectMode(String(Result, TEXT("message")), FPlatformTime::Seconds());
        }, Mode->CancelWait))
        Mode->Unsent.Reset(); // A lost reply never causes another destination or Stop.
}

void FOpenLegendSteering::CurrentWalkTerms(double& Speed, double& Slope) const
{
    Speed = MetersPerGameSecond;
    Slope = MaxSlope;
}

void FOpenLegendSteering::HoldDisplayedFoot(uint64 GeometryRevision, double Now)
{
    // A pending click never proposes a leg. An installed grant stays live
    // until replaced or withdrawn. Preserve only an existing steering lead.
    if (WalkPresentation || !bPose || !LastDisplayedFoot || !LastDisplayGeometry
        || *LastDisplayGeometry != GeometryRevision || Ratio <= 0.) return;
    const FOpenLegendWalkPoint Foot{*LastDisplayedFoot, LastDisplayedSupport};
    if (Foot.Matches({ConfirmedFoot, Support})) return;
    WalkPresentation.Emplace(Foot, LastDisplayedYaw, MaximumSpeed, MaxSlope, Now, Expiry);
    WalkPresentation->KeepTrail(SteeringTrail);
    WalkPresentation->HoldUntil(Now + Expiry);
}

bool FOpenLegendSteering::ConsumeGestureInterruption()
{
    const bool bInterrupted = bGestureInterrupted;
    bGestureInterrupted = false;
    return bInterrupted;
}

bool FOpenLegendSteering::AcceptView(const FObject& View, const AOpenLegendScene* Scene,
    TConstArrayView<FOpenLegendWalkCut> Earlier)
{
    if (!View)
    {
        Clear(true);
        return false;
    }

    const auto Player = Object(View, TEXT("player"));
    const auto Scope = Object(Player, TEXT("inputScope"));
    const auto Clock = Object(View, TEXT("clock"));
    const auto Profile = Object(Player, TEXT("steeringProfile"));
    const auto Progress = Object(Player, TEXT("steeringProgress"));
    const FString NewEpoch = String(Scope, TEXT("inputEpoch"));
    const FString NewToken = String(Scope, TEXT("movementInputToken"));
    const FString NewTimeline = String(View, TEXT("saveTimeline"));
    const FString NewActor = String(Player, TEXT("id"));
    const double NewLife = NumberOr(Player, TEXT("life"), 0);
    const bool bNewControl = Bool(Object(View, TEXT("access")), TEXT("controlling"));

    const double Now = FPlatformTime::Seconds();
    Integrate(Now);
    const bool bSameEpoch = NewEpoch.Equals(Epoch, ESearchCase::CaseSensitive);
    const bool bSameToken = bSameEpoch && NewToken.Equals(Token, ESearchCase::CaseSensitive);
    const bool bSameOwner = bSameEpoch && NewTimeline.Equals(Timeline, ESearchCase::CaseSensitive)
        && NewActor.Equals(Actor, ESearchCase::CaseSensitive) && NewLife == Life
        && bNewControl == bControlling;
    const bool bSameInput = bSameOwner && bSameToken;
    // The ordered idle view can deliver a replacement token before either
    // the refused HTTP reply or our local expiry. Carry only the held intent.
    const bool bRecoveryToken = bSameOwner && !bSameToken && !NewToken.IsEmpty()
        && (bMoving || Recovery != ERecovery::None);

    const int64 Retired = ReadSequence(Progress, TEXT("retiredThrough"));
    const auto Current = Object(Progress, TEXT("active"));
    const int64 NewActive = ReadSequence(Current, TEXT("sequence"));
    const double NewConfirmed = NumberOr(Current, TEXT("gameSeconds"), 0);
    const double NewTotal = NumberOr(Progress, TEXT("totalGameSeconds"), -1);
    const double WorldSeconds = NumberOr(Clock, TEXT("seconds"), -1);
    const double WorldStep = WorldSeconds - ConfirmedWorldSeconds;
    const double NewRatio = Bool(Clock, TEXT("paused")) ? 0
        : NumberOr(Clock, TEXT("speed"), 0) * NumberOr(Clock, TEXT("baseRatio"), 0);
    const double Interval = NewRatio > 0 ? WorldStep / NewRatio : 0;
    FString NewSupport = String(Player, TEXT("supportSurfaceId"));
    const bool bSameSupport = SameWireText(NewSupport, Support);
    const auto BodySize = Object(Player, TEXT("movementBodySize"));
    const double NewWidth = NumberOr(BodySize, TEXT("width"), 0);
    const double NewHeight = NumberOr(BodySize, TEXT("height"), 0);
    const double NewMaxSlope = NumberOr(Profile, TEXT("maxSlope"), 0);
    const double NewSpeed = NumberOr(Profile, TEXT("baseMetresPerGameSecond"), 0.);
    const double NewMaximum = NumberOr(Profile, TEXT("maxMetresPerGameSecond"), 0.);
    const bool bSameDimensions = NewWidth == Width && NewHeight == Height;
    const bool bSameBody = NewMaxSlope == MaxSlope && bSameDimensions;
    const bool bClockChanged = NewRatio != Ratio;
    const bool bSamePace = bSameBody && !bClockChanged && NewSpeed == MetersPerGameSecond;
    FVector NewFoot = FVector::ZeroVector;
    const bool bNewPose = Point(Object(Player, TEXT("position")), NewFoot);
    const double PriorSpeed = WalkPresentation ? WalkPresentation->Speed : MaximumSpeed;
    // A coalesced cut may have advanced beyond the previous route prefix while
    // the foot on screen already covered it. Count only unexplained displacement.
    const double CutDistance = FVector::Dist(NewFoot, ConfirmedFoot);
    const double Unexplained = TakeoverDisplay
        ? FMath::Min(CutDistance, FVector::Dist(NewFoot, TakeoverDisplay->Foot.Position)) : CutDistance;
    if (!bSameOwner || !bNewPose || NewRatio <= 0. || !bSameDimensions
        || Unexplained > Ratio * PriorSpeed * FOpenLegendWalkPlayback::ContinuitySeconds + UE_DOUBLE_KINDA_SMALL_NUMBER)
    {
        LastDisplayGeometry.Reset();
        TakeoverDisplay.Reset();
    }
    const bool bCutChanged = NewFoot != ConfirmedFoot || NewActive != Active || NewConfirmed != ConfirmedTime
        || !bSameInput || !bSameSupport || !bSamePace || !bNewPose;

    // The client may already be on the adjoining floor under a continuous hold.
    // Below, both completed replays must end on the newly confirmed named support.
    const bool bMayCompareSupport = bSameSupport || (bMoving && !History.IsEmpty());
    const bool bComparable = Scene && !TakeoverDisplay && bSameInput && bMayCompareSupport && bSameBody && bPose && bNewPose
        && NewRatio > 0 && NewSpeed > 0 && CanSteer() && (!bMoving || !MovementLeaseExpired(Now)) && BlendSteeringCorrection();
    if (!bComparable) Adjustment.Reset();
    if (!bComparable || !bSameSupport) LastClearDisplayGeometry.Reset();

    TOptional<double> TravelCost;
    if (Scene && bSameInput && bSameSupport && bSamePace && !History.IsEmpty()
        && bPose && bNewPose && NewSpeed > 0.)
        TravelCost = Scene->StraightTravelCost(Support, ConfirmedFoot, NewFoot);

    // A normal confirmation on a single clear leg consumes exactly as much
    // replay as it adds to the base. Avoid two extra sweeps on this common path.
    bool bNeedsComparison = bComparable && (bCutChanged || (!History.IsEmpty() && Retired >= History[0].Sequence))
        && (!History.IsEmpty() || Adjustment.IsSet());
    if (bNeedsComparison && bSameSupport && bSamePace && History.Num() == 1 && Active == NewActive && NewActive == History[0].Sequence
        && NewConfirmed >= ConfirmedTime && Retired < NewActive && Blocked.IsNearlyZero())
    {
        const auto& Span = History[0];
        const FVector Travel = NewFoot - ConfirmedFoot;
        const double Expected = (NewConfirmed - ConfirmedTime) * MetersPerGameSecond;
        if (Expected > 0 && Span.Clips.IsEmpty() && Span.BlockedThrough <= ConfirmedTime && NewConfirmed <= Span.PredictedThrough(Ratio)
            && TravelCost && FMath::IsNearlyEqual(*TravelCost, Expected, UE_DOUBLE_KINDA_SMALL_NUMBER)
            && FVector2D(Travel.X, Travel.Z).GetSafeNormal().Equals(Span.Direction, UE_DOUBLE_KINDA_SMALL_NUMBER))
            bNeedsComparison = false;
    }
    TOptional<FPrediction> Before;
    FVector BeforeDisplay = FVector::ZeroVector;
    if (bNeedsComparison)
    {
        Before = Replay(*Scene);
        BeforeDisplay = AdjustedFoot(*Before, Now, *Scene);
    }
    const FVector PreviousFoot = ConfirmedFoot;
    const bool bPreviousPose = bPose;
    const bool bPreviousManualInput = Active != 0 || !History.IsEmpty() || Adjustment.IsSet();
    const double PreviousWorldSeconds = ConfirmedWorldSeconds;
    FVector DisplayedFoot = PreviousFoot;
    double DisplayedYaw = ConfirmedYaw;
    if (Scene) SampleConfirmedStep(Now, Scene->CameraGeometryRevision(), DisplayedFoot, DisplayedYaw);
    if (!bSameInput)
    {
        const int64 LastRenewalSequence = RenewalSequence;
        // Rotation retires all old steering. It does not retire an unrelated
        // destination, its marker, or the independently held attack release.
        Clear(bSameToken, bSameOwner);
        if (bSameEpoch) RenewalSequence = LastRenewalSequence;
        LastIntegrated = Now;
    }
    Epoch = NewEpoch;
    Token = NewToken;
    Timeline = NewTimeline;
    Actor = NewActor;
    Life = NewLife;
    bControlling = bNewControl;
    bPose = bNewPose;
    ConfirmedFoot = NewFoot;
    ConfirmedYaw = ToSceneYaw(NumberOr(Player, TEXT("heading"), 0));
    Support = MoveTemp(NewSupport);
    Width = NewWidth;
    Height = NewHeight;
    MaxSlope = NewMaxSlope;
    MetersPerGameSecond = NewSpeed;
    MaximumSpeed = NewMaximum;
    bMaySteer = Bool(Profile, TEXT("canSteer"));
    Ratio = NewRatio;
    Renewal = NumberOr(Scope, TEXT("renewalIntervalMs"), 0) / 1000;
    Expiry = NumberOr(Scope, TEXT("expiryMs"), 0) / 1000;

    const int64 ObservedIntent = ReadSequence(Scope, TEXT("movementIntent"));
    const int64 Admitted = ReadSequence(Progress, TEXT("admittedSequence"));
    const bool bSuperseded = ObservedIntent > MovementIntent;
    bServerPending = Bool(Scope, TEXT("movementPending"));
    const bool bSettled = ObservedIntent == MovementIntent && !bServerPending;
    const auto Walk = Object(Scope, TEXT("walk"));
    WalkAction = String(Walk, TEXT("actionId"));
    const FOpenLegendWalkRef Installed{String(Walk, TEXT("inputEpoch")), ReadSequence(Walk, TEXT("movementIntent"))};
    const auto Published = Object(Player, TEXT("walkRoute"));
    const FString Action = String(Object(Player, TEXT("action")), TEXT("id"));
    const auto Binding = Object(Published, TEXT("walk"));
    ConfirmedWalkRoute = bControlling && bPose && Ratio > 0. && !Action.IsEmpty()
        && SameWireText(Action, String(Published, TEXT("actionId")))
        && (!Binding || (SameWireText(Action, WalkAction) && Installed.Matches(Binding))) ? Published : nullptr;
    const auto& Route = ConfirmedWalkRoute;
    if (bSameOwner && bSameDimensions && bPose && bControlling && Ratio > 0.)
    {
        for (const auto& Cut : Earlier)
        {
            // A dropped cut, pause, withdrawal or clock change breaks carry
            // even if the final route happens to look identical.
            const bool bBreak = !Cut.Route || Cut.Ratio != Ratio || bClockChanged;
            auto* Prior = TakeoverDisplay ? TakeoverDisplay->ClickPath.Get() : nullptr;
            if (WalkPresentation && WalkPresentation->HasGrant())
            {
                if (bBreak) WalkPresentation->Observe(nullptr, Cut.Foot, Now, Ratio);
                else WalkPresentation->Observe(Cut.Route, Cut.Foot, Now, Ratio);
            }
            if (Prior)
            {
                if (bBreak || !Prior->Owns(Cut.Route)) TakeoverDisplay->ClickPath.Reset();
                else
                {
                    Prior->Observe(Cut.Route, Cut.Foot, Now, Ratio);
                    TakeoverDisplay->RouteAnchor = Cut.Foot;
                }
            }
        }
    }
    if (bSuperseded)
    {
        DropMode();
        RetireSteering();
        WalkPresentation.Reset();
        MovementIntent = ObservedIntent;
    }
    else if (Mode && ObservedIntent == MovementIntent)
    {
        if (bServerPending) Mode->bConfirmed = true;
        else
        {
            if (!Mode->bStop && !CurrentIntent().Matches(Walk) && WalkPresentation)
                WalkPresentation->HoldUntil(Now);
            DropMode();
        }
    }
    if (Route && bTakingOver && TakeoverDisplay)
    {
        auto& Prior = TakeoverDisplay->ClickPath;
        const FOpenLegendWalkPoint Anchor{ConfirmedFoot, Support};
        if (!Prior || !Prior->Owns(Route))
            Prior = MakeUnique<FOpenLegendWalkPlayback>(Anchor, ConfirmedYaw, MaximumSpeed, MaxSlope, Now, Expiry);
        TakeoverDisplay->RouteAnchor = Anchor;
        Prior->Observe(Route, Anchor, Now, Ratio, bClockChanged);
    }
    const bool bRefused = AnchorSequence && bSettled && Admitted < AnchorSequence;
    const bool bTakeoverLost = bTakingOver && (!bPose || !bControlling || Ratio <= 0. || Support.IsEmpty()
        || !String(Player, TEXT("bodyState")).IsEmpty());
    if (bRefused || bTakeoverLost)
    {
        RetireSteering();
    }
    else if (bTakingOver && bSettled && AnchorSequence && Admitted >= AnchorSequence)
    {
        if (TakeoverDisplay) TakeoverDisplay->GrantedAt = Now;
        bTakingOver = false;
    }
    // A settled newer claim excludes every earlier preview. After focus
    // cancellation the original gesture can still owe time on this same
    // intent, so an unrelated view must not erase its charge.
    if (bSuperseded || (bSettled && (CancelIntent != MovementIntent || Retired >= Sequence)))
    {
        PreviewUsed = 0.;
        bNeedsStop = false;
    }
    if (!bControlling || !bPose || Ratio <= 0. || Width <= 0. || Height <= 0.)
        WalkPresentation.Reset();
    else
    {
        // A pending replacement does not invalidate an existing server grant.
        if (WalkPresentation && !bSameDimensions) WalkPresentation->Reanchor({ConfirmedFoot, Support}, ConfirmedYaw, Now);
        if (WalkPresentation && !WalkPresentation->Observe(Route, {ConfirmedFoot, Support}, Now, Ratio, bClockChanged))
            WalkPresentation.Reset();
        if (!WalkPresentation && Route && !bTakingOver && !bMoving && History.IsEmpty())
        {
            WalkPresentation.Emplace(FOpenLegendWalkPoint{ConfirmedFoot, Support}, ConfirmedYaw, MaximumSpeed, MaxSlope, Now, Expiry);
            WalkPresentation->Observe(Route, {ConfirmedFoot, Support}, Now, Ratio, bClockChanged);
        }
    }
    const bool bConfirmedOnly = !WalkPresentation && !TakeoverDisplay && Scene && bPreviousPose && bPose && bSameInput && bSameSupport
        && Ratio > 0 && NewSpeed > 0 && NewActive == 0 && !bPreviousManualInput;
    if (!bConfirmedOnly)
    {
        ConfirmedStep.Reset();
    }
    else if (!PreviousFoot.Equals(ConfirmedFoot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        ConfirmedStep.Reset();
        const FVector Delta = ConfirmedFoot - DisplayedFoot;
        const FVector2D Direction(Delta.X, Delta.Z);
        const double Distance = Delta.Size();
        const double MetresPerSecond = Ratio * MaximumSpeed;
        if (PreviousWorldSeconds >= 0 && Interval > 0 && Interval <= ContinuousUpdateSeconds
            && !Direction.IsNearlyZero() && Distance <= Interval * MetresPerSecond + Width)
        {
            FVector Checked = DisplayedFoot;
            FString Surface = Support;
            if (Scene->ConstrainStep(Checked, Surface, Direction.GetSafeNormal(),
                    Distance, Width, Height, MaxSlope) && SameWireText(Surface, Support) && Checked.Equals(ConfirmedFoot, .01))
                ConfirmedStep = FConfirmedStep{DisplayedFoot, DisplayedYaw, Now, FMath::Clamp(Interval, 1. / 60., .10),
                    Scene->CameraGeometryRevision()};
        }
    }
    ConfirmedWorldSeconds = WorldSeconds;
    bool bFoundBlock = false;
    if (bPreviousPose && bPose)
    {
        const FVector Travel = ConfirmedFoot - PreviousFoot;
        if (!bSameSupport || !Travel.IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER)) RecheckBlockedDirection();
        if (bSameInput && bSameSupport && bSamePace && TotalSettledTime >= 0 && NewTotal > TotalSettledTime
            && NewActive <= Sequence && Retired <= Sequence)
        {
            // A tap can start and retire between views. Its time still counts
            // even if neither endpoint has an active sequence.
            const int64 SettledThrough = NewActive && NewConfirmed > 0 ? NewActive : Retired;
            bFoundBlock = TravelCost && RecordShortStep(SettledThrough,
                NewTotal - TotalSettledTime, *TravelCost, Travel);
        }
    }
    TotalSettledTime = NewTotal;
    const bool bProgressChanged = NewConfirmed != ConfirmedTime || NewActive != Active;
    if (bProgressChanged && NewConfirmed > 0)
    {
        if (auto* Span = History.FindByPredicate([&](const FSpan& Part) { return Part.Sequence == NewActive; }))
        {
            // When Rust catches the local preview it has already spent some
            // or all of the starting margin. Withholding it again would leave
            // the next frame of an uninterrupted hold stationary.
            if (Ratio > 0)
                Span->PredictionMarginSeconds = FMath::Min(Span->PredictionMarginSeconds,
                    FMath::Max(0., Span->Time - NewConfirmed) / Ratio);
            Span->Time = FMath::Max(Span->Time, NewConfirmed);
            Span->Clips.RemoveAll([NewConfirmed](const FSpan::FClip& Clip) { return Clip.Through <= NewConfirmed; });
        }
    }
    Active = NewActive;
    ConfirmedTime = NewConfirmed;
    const bool bGestureRetired = bMoving && Retired >= Sequence;
    // An earlier idle view or a POST reply does not settle the stopped
    // gesture. Resume from the ordered pose that retires the stop or shows
    // a new idle movement token for the same controller.
    if (bPose && CanSteer() && Progress && !Current && !Walk && !Mode && !bServerPending && !bSuperseded
        && !Object(Player, TEXT("attackReview")) && (bRecoveryToken
            || (Recovery == ERecovery::Waiting && !bAwaitingInputScope && Retired >= Sequence)))
        Recovery = ERecovery::Ready;
    Sequence = FMath::Max(Sequence, FMath::Max(Admitted, FMath::Max(Retired, Active)));
    if (bSettled && Admitted) AcknowledgeInput(Admitted);
    if (Progress)
    {
        ObserveInputProgress(Retired, NewActive);
        if (bFencePreviousInput && bControlling && bPose && !Token.IsEmpty())
        {
            // After the local view disappeared even an apparently idle view
            // may predate an in-flight press. Fence just this controller's
            // outstanding input before accepting a fresh hardware gesture.
            if (CancelAnchor && CancelIntent == MovementIntent && Now < CancelUntil
                && (NewActive || Retired < Sequence) && Sequence < MaxSequence)
                CancelSequence = ++Sequence;
            bFencePreviousInput = false;
        }
    }
    const int32 Removed = History.RemoveAll([&](const FSpan& Span) { return Span.Sequence <= Retired; });
    if (Progress && (bProgressChanged || Removed || (!Current && Retired >= Sequence)))
    {
        // A retired span can no longer contribute, including any local time
        // Rust excluded. Charging that difference forever would eventually
        // leave even a steady clear-ground hold waiting for each new view.
        UnconfirmedGameSeconds = 0.;
        for (const auto& Span : History)
            UnconfirmedGameSeconds += FMath::Max(0., Span.Time - (Span.Sequence == Active ? ConfirmedTime : 0.));
    }
    if (bGestureRetired) LocalDirection = FVector2D::ZeroVector;
    if (!CanSteer() || bGestureRetired)
    {
        History.Reset();
        bMoving = false;
        UnconfirmedGameSeconds = 0;
        Recovery = ERecovery::None;
    }
    if (Before && (bFoundBlock || !Before->bComplete || !CanSteer() || !Blocked.IsNearlyZero()
        || !SameWireText(Before->Surface, Support)))
        Adjustment.Reset();
    else if (Before)
    {
        const auto After = Replay(*Scene);
        if (!After.bComplete || !SameWireText(After.Surface, Support)) Adjustment.Reset();
        else if (!Before->Foot.Equals(After.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
            StartAdjustment(BeforeDisplay, After.Foot, Now, Scene->CameraGeometryRevision());
        // An equivalent replay keeps the current offset and its original deadline.
    }
    return !bRefused && !bSuperseded && !bTakeoverLost && (bSameInput || Recovery == ERecovery::Ready) && CanSteer() && !bGestureRetired;
}

bool FOpenLegendSteering::RecordShortStep(int64 SettledThrough, double SettledSeconds,
    double TravelCost, const FVector& Travel)
{
    // Price only a confirmed straight leg. Distance alone cannot distinguish
    // a blocked step from a slow patch or a tangent along a wall.
    const double Travelled = Travel.Size();
    const double Expected = SettledSeconds * MetersPerGameSecond;
    const double Tolerance = Travelled <= UE_DOUBLE_KINDA_SMALL_NUMBER ? UE_DOUBLE_KINDA_SMALL_NUMBER
        : FMath::Max(.01, Expected * .05);
    if (History.IsEmpty() || History[0].Sequence > SettledThrough
        || (Active && History[0].Sequence != Active)
        || Expected - TravelCost <= Tolerance)
        return false;

    const FVector2D Direction = History[0].Direction;
    if (Travelled > UE_DOUBLE_KINDA_SMALL_NUMBER
        && !FVector2D(Travel.X, Travel.Z).GetSafeNormal().Equals(Direction, UE_DOUBLE_KINDA_SMALL_NUMBER))
        return false;
    const int32 Turn = History.IndexOfByPredicate([&](const FSpan& Span) {
        return !Span.Direction.Equals(Direction, UE_DOUBLE_KINDA_SMALL_NUMBER);
    });
    // A reversal can cover real distance and finish where it started.
    if (Turn != INDEX_NONE && History[Turn].Sequence <= SettledThrough) return false;
    const int32 Inward = Turn == INDEX_NONE ? History.Num() : Turn;
    // A late pose can include time already seen against a public obstacle.
    // Retired spans only expose a combined duration, so allow each relevant
    // clip its possible share before inferring an additional unseen obstruction.
    double Unexplained = Expected - TravelCost;
    for (int32 I = 0; I < Inward && History[I].Sequence <= SettledThrough; ++I)
    {
        const auto& Span = History[I];
        if (Span.Clips.IsEmpty()) continue;
        const double From = Span.Sequence == Active ? ConfirmedTime : 0.;
        Unexplained -= Span.ClippedSeconds(From, From + SettledSeconds) * MetersPerGameSecond;
    }
    const bool bExplained = Unexplained <= Tolerance;
    if (Turn == INDEX_NONE && !Blocked.Equals(Direction, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        RecheckBlockedDirection();
        // Scene.Apply installs this publication after AcceptView. Wait for
        // that geometry to distinguish a viable wall tangent from a full stop.
        const EShortStep Cause = bExplained ? EShortStep::Explained
            : Travelled > UE_DOUBLE_KINDA_SMALL_NUMBER ? EShortStep::Shortened : EShortStep::Stopped;
        PendingPublicBlock.Emplace(FBlockProbe{Direction, Cause});
        PublicBlockProbeSeconds = FMath::Min(SettledSeconds, Ratio * Expiry);
    }
    else if (!bExplained)
    {
        for (int32 I = 0; I < Inward; ++I) History[I].BlockedThrough = History[I].Time;
    }
    return !bExplained;
}

void FOpenLegendSteering::Integrate(double Now)
{
    if (bMoving && !History.IsEmpty() && History.Last().Sequence == Sequence)
    {
        const double Available = FMath::Max(0.0, (Expiry - PreviewUsed) * Ratio - UnconfirmedGameSeconds);
        const double Elapsed = FMath::Max(0.0, FMath::Min(Now, RenewThrough) - LastIntegrated);
        const double Advanced = FMath::Min(Elapsed * Ratio, Available);
        auto& Span = History.Last();
        Span.Time += Advanced;
        if (Span.Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER))
            Span.BlockedThrough = Span.Time;
        UnconfirmedGameSeconds += Advanced;
    }
    LastIntegrated = Now;
}

bool FOpenLegendSteering::ReplyUsesCurrentInput(const FObject& Scope, const TCHAR* TokenField,
    const FString& CurrentToken) const
{
    return !Scope || (Epoch.Equals(String(Scope, TEXT("inputEpoch")), ESearchCase::CaseSensitive)
        && CurrentToken.Equals(String(Scope, TokenField), ESearchCase::CaseSensitive));
}

void FOpenLegendSteering::Interrupt(UOpenLegendSession& Session, double Now, bool bTryStop, EAfterInterrupt After)
{
    if (bGestureInterrupted) return;
    Recovery = After == EAfterInterrupt::WaitForIdle ? ERecovery::Waiting : ERecovery::None;
    bGestureInterrupted = After == EAfterInterrupt::ReleaseKeys;
    CancelTakeover();
    bMoving = false;
    SentMovement = 0;
    FirstDispatchDeadline = 0.;
    DiscardRenewalWaits(true);
    KeepPreviewCharge();
    History.Reset();
    Adjustment.Reset();
    if (After == EAfterInterrupt::AcceptNewPress && LastDisplayedFoot && LastClearDisplayGeometry
        && Blocked.IsNearlyZero() && !PendingPublicBlock && CanSteer() && BlendSteeringCorrection())
        StartAdjustment(*LastDisplayedFoot, ConfirmedFoot, Now, *LastClearDisplayGeometry);
    LastClearDisplayGeometry.Reset();
    LocalDirection = FVector2D::ZeroVector;
    RecheckBlockedDirection();
    InputEdges.Reset();
    const int64 CancelledAnchor = AnchorSequence;
    AnchorSequence = 0;
    // A control cancellation fences every earlier sequence, even a delayed
    // press already in flight. Never attach the cancelled history to it.
    if (bTryStop && CancelledAnchor && bControlling && !bAwaitingInputScope && Sequence < MaxSequence)
    {
        CancelIntent = MovementIntent;
        CancelAnchor = CancelledAnchor;
        CancelSequence = ++Sequence;
        CancelUntil = Now + Expiry;
        for (auto& Post : DirectionPosts) Withdraw(Post);
        SendDirection(Session, Now);
    }
}

void FOpenLegendSteering::WaitForInputScope(UOpenLegendSession& Session, double Now, const FObject& Scope)
{
    // Movement can expire inside the current epoch. An epoch change also
    // covers pause, loss of control and a replaced body, so end the hold.
    const bool bCanResume = (bMoving || Recovery != ERecovery::None)
        && Epoch.Equals(String(Scope, TEXT("inputEpoch")), ESearchCase::CaseSensitive);
    bAwaitingInputScope = true;
    Interrupt(Session, Now, false, bCanResume ? EAfterInterrupt::WaitForIdle : EAfterInterrupt::ReleaseKeys);
}

void FOpenLegendSteering::ExpireSteering(UOpenLegendSession& Session, double Now, bool bHeld)
{
    // A complete second tap can be waiting behind an older unsent edge.
    // Preserve its actual timestamps, but never reissue an uncertain tap.
    for (auto& Post : DirectionPosts) Withdraw(Post);
    Withdraw(StopPost);
    TArray<FInputEdge> Fresh;
    for (int32 I = 1; I < InputEdges.Num(); ++I)
    {
        const auto& Edge = InputEdges[I];
        if (Edge.Sequence > OfferedThrough && !Edge.Direction.IsNearlyZero()
            && InputEdges[I - 1].Direction.IsNearlyZero() && Now < Edge.AtUs * 1.e-6 + Expiry)
        {
            Fresh.Append(InputEdges.GetData() + I, InputEdges.Num() - I);
            break;
        }
    }
    Interrupt(Session, Now, true, Fresh.IsEmpty() && bHeld
        ? EAfterInterrupt::WaitForIdle : EAfterInterrupt::AcceptNewPress);
    if (!Fresh.IsEmpty())
    {
        LastSampleUs = Fresh[0].AtUs;
        if (HasWalkToReplace()) BeginWalkTakeover(Fresh[0].AtUs * 1.e-6);
        for (const auto& Edge : Fresh) CaptureDirection(Session, Edge.AtUs * 1.e-6, Edge.Direction);
    }
}

void FOpenLegendSteering::CaptureDirection(UOpenLegendSession& Session, double SampleAt, const FVector2D& Direction)
{
    const bool bReleased = Direction.IsNearlyZero();
    if (bReleased) Recovery = ERecovery::None;
    if (!CanSteer() || Epoch.IsEmpty() || Token.IsEmpty() || bAwaitingInputScope || bGestureInterrupted
        || Recovery == ERecovery::Waiting || Sequence >= MaxSequence
        || Direction.Equals(LocalDirection, UE_DOUBLE_SMALL_NUMBER)) return;
    if (InputEdges.Num() >= MaxInputEdges || (!bReleased && History.Num() >= MaxInputEdges)
        || ((bMoving || !InputEdges.IsEmpty()) && MovementLeaseExpired(SampleAt)))
    {
        // The release can arrive before the next frame. Retain the actual
        // press behind the fence before recording the end of that tap.
        ExpireSteering(Session, FPlatformTime::Seconds(), false);
        if (Direction.Equals(LocalDirection, UE_DOUBLE_SMALL_NUMBER) || Sequence >= MaxSequence) return;
    }

    if (!AnchorSequence)
    {
        if (bReleased || MovementIntent >= MaxSequence) return;
        if (HasWalkToReplace() && !bTakingOver && !BeginWalkTakeover(SampleAt)) return;
        DropMode();
        ++MovementIntent;
        bNeedsStop = false;
    }
    // An ordered view may already have integrated an older portion of this
    // frame. Split only the still-open local interval. Keep the original
    // hardware time on the wire so Rust can split its own open interval.
    Integrate(FMath::Max(LastIntegrated, SampleAt));
    LastSampleUs = FMath::Max(LastSampleUs, FMath::RoundToInt64(SampleAt * 1.e6));
    ++Sequence;
    FirstDispatchDeadline = 0.;
    if (!AnchorSequence) AnchorSequence = Sequence;
    InputEdges.Add({Sequence, LastSampleUs, Direction});
    Recovery = ERecovery::None;
    const bool bWasMoving = bMoving;
    LocalDirection = Direction;
    bMoving = !Direction.IsNearlyZero();
    RenewThrough = SampleAt + Expiry;
    if (bMoving)
    {
        if (!Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER)) RecheckBlockedDirection();
        ConfirmedStep.Reset();
        FSpan Next{Sequence, Direction, 0.};
        if (bWasMoving && !History.IsEmpty())
        {
            // The starting margin belongs to the uninterrupted walk. A simultaneous
            // W + D press still starts once; later turns do not slow the first frames.
            const FSpan& Previous = History.Last();
            const double Drawn = Previous.PredictedThrough(Ratio);
            Next.PredictionMarginSeconds = FMath::Max(0.,
                Previous.PredictionMarginSeconds - (Previous.Time - Drawn) / Ratio);
        }
        History.Add(MoveTemp(Next));
    }
    else
    {
        SentMovement = 0;
        DiscardRenewalWaits(true);
    }
}

void FOpenLegendSteering::AcknowledgeInput(int64 Through)
{
    if (Through <= AdmittedThrough) return;
    AdmittedThrough = Through;
    // The ordered view or another copy can confirm the whole batch while its
    // HTTP waits are still silent. Make the slots available for the next key.
    const auto RetireWait = [this, Through](FPendingPost& Post)
    {
        if (Post.Sequence && Post.Sequence <= Through)
            Withdraw(Post);
    };
    for (auto& Post : DirectionPosts) RetireWait(Post);
    RetireWait(StopPost);
    if (bMoving && Through == Sequence)
        RenewThrough = FMath::Max(RenewThrough, FirstDispatchDeadline);
    InputEdges.RemoveAll([Through](const FInputEdge& Edge) { return Edge.Sequence <= Through; });
    if (CancelSequence && Through >= CancelSequence) CancelSequence = 0;
}

void FOpenLegendSteering::ObserveInputProgress(int64 Retired, int64 NewActive)
{
    AcknowledgeInput(FMath::Max(Retired, NewActive));
    // Only a settled idle view can re-anchor an ordinary key-up.
    if (!NewActive && Retired >= Sequence) AnchorSequence = 0;
}

void FOpenLegendSteering::Withdraw(FPendingPost& Post)
{
    if (Post.CancelResponse && Post.CancelResponse())
        OfferedThrough = FMath::Max(OfferedThrough, Post.Sequence);
    Post = {};
}

FOpenLegendSteering::FPendingPost* FOpenLegendSteering::DirectionSlot(double Now, bool bRetry)
{
    auto* Newest = &DirectionPosts[0];
    auto* Older = &DirectionPosts[1];
    if (Older->Sequence > Newest->Sequence) Swap(Newest, Older);
    if (bRetry)
    {
        // A silent request may not have reached Rust. Retain the first transfer
        // and send its timed suffix again on the normal heartbeat, in a free slot.
        if (!Newest->Sequence) return Newest;
        return Older->Sequence ? nullptr : Older;
    }
    if (!Newest->Sequence) return Newest;

    // At the normal renewal opportunity a new turn can overtake an unconfirmed
    // direction with the complete timed suffix. Keep that predecessor in flight,
    // so rapid turns cannot repeatedly abort every request before delivery.
    const bool bNeedsProof = SentMovement && Newest->Sequence > AdmittedThrough;
    if (bNeedsProof && Now - LastSend < Renewal) return nullptr;
    if (!bNeedsProof) Withdraw(*Newest);
    if (!Older->Sequence) return Older;
    Withdraw(*Older);
    return Older;
}

void FOpenLegendSteering::SendDirection(UOpenLegendSession& Session, double Now)
{
    const bool bCancel = CancelSequence != 0;
    if (!bCancel && InputEdges.IsEmpty()) return;
    const int64 Sent = bCancel ? CancelSequence : Sequence;
    const bool bStop = bCancel || !bMoving;
    const bool bRetry = Sent == LastAttemptedSequence;
    FPendingPost* Pending;
    if (bStop && StopPost.Sequence != Sent)
    {
        if (StopPost.Sequence)
        {
            // Focus loss or a later key-up must supersede a silent stop now.
            // The callback also checks its sequence before releasing this slot.
            Withdraw(StopPost);
        }
        Pending = &StopPost;
    }
    else
    {
        // A stop's backup copy borrows a regular direction slot. New stops
        // and focus cancellation still have their dedicated transport lane.
        if (bStop && (DirectionPosts[0].Sequence == Sent || DirectionPosts[1].Sequence == Sent)) return;
        Pending = DirectionSlot(Now, bRetry);
        if (!Pending) return;
    }
    if (!bStop && SentMovement && SentMovement != Sent) DiscardRenewalWaits(true);
    using EKind = UOpenLegendSession::ERequestKind;
    const EKind Kind = Pending == &StopPost ? EKind::Stop : EKind::Direction;
    const double DispatchUntil = bCancel ? CancelUntil : InputEdges[0].AtUs * 1.e-6 + Expiry;
    if (Now >= DispatchUntil || !Session.CanSendInput(Kind)) return;
    const int64 Intent = bCancel ? CancelIntent : MovementIntent;
    const auto WireDirection = [](const FVector2D& Direction)
    {
        auto Vector = MakeShared<FJsonObject>();
        Vector->SetNumberField(TEXT("x"), Direction.X);
        Vector->SetNumberField(TEXT("z"), Direction.Y);
        return Vector;
    };
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("kind"), TEXT("steer"));
    Body->SetStringField(TEXT("inputEpoch"), Epoch);
    Body->SetStringField(TEXT("movementInputToken"), Token);
    Body->SetNumberField(TEXT("movementSequence"), Sent);
    Body->SetNumberField(TEXT("movementIntent"), Intent);
    Body->SetObjectField(TEXT("direction"), WireDirection(bCancel ? FVector2D::ZeroVector : LocalDirection));
    auto Timing = MakeShared<FJsonObject>();
    Timing->SetNumberField(TEXT("anchorSequence"), bCancel ? CancelAnchor : AnchorSequence);
    Timing->SetBoolField(TEXT("cancel"), bCancel);
    TArray<TSharedPtr<FJsonValue>> Edges;
    // New deliberate input can already be queued behind this cancellation.
    const TConstArrayView<FInputEdge> Batch = bCancel ? TConstArrayView<FInputEdge>() : TConstArrayView<FInputEdge>(InputEdges);
    Edges.Reserve(Batch.Num());
    for (const auto& Sample : Batch)
    {
        auto Edge = MakeShared<FJsonObject>();
        Edge->SetNumberField(TEXT("sequence"), Sample.Sequence);
        Edge->SetNumberField(TEXT("atUs"), Sample.AtUs);
        Edge->SetObjectField(TEXT("direction"), WireDirection(Sample.Direction));
        Edges.Add(MakeShared<FJsonValueObject>(MoveTemp(Edge)));
    }
    Timing->SetArrayField(TEXT("edges"), MoveTemp(Edges));
    Body->SetObjectField(TEXT("timing"), MoveTemp(Timing));
    const uint64 Dispatch = ++NextDispatch;
    const bool bSent = Session.SendInput(Kind, Body, DispatchUntil, 0.,
        [this, &Session, Lifetime = TWeakPtr<int>(ReplyLifetime), Generation = MovementGeneration,
            Sent, Intent, bCancel, Pending, Dispatch](int32 Status, FObject Result)
    {
        if (!Lifetime.IsValid() || Generation != MovementGeneration || Pending->Dispatch != Dispatch) return;
        if (!Status) Withdraw(*Pending);
        else
        {
            OfferedThrough = FMath::Max(OfferedThrough, Sent);
            *Pending = {};
        }
        if (Sent <= AdmittedThrough || (!bCancel && Intent != MovementIntent)
            || (bCancel && Sent != CancelSequence)) return;
        const auto Scope = Object(Result, TEXT("inputScope"));
        if (!Scope || Status <= 0 || Status >= 500) return;
        if (!ReplyUsesCurrentInput(Scope, TEXT("movementInputToken"), Token))
        {
            if (Intent == MovementIntent) WaitForInputScope(Session, FPlatformTime::Seconds(), Scope);
            return;
        }
        if (ReadSequence(Scope, TEXT("movementIntent")) == Intent && Bool(Result, TEXT("movementAccepted")))
            AcknowledgeInput(Sent);
        // Only the ordered pose proves a refused first press. An older POST
        // can lose a race to a successful copy carrying more changes.
    }, Pending->CancelResponse);
    if (bSent)
    {
        LastTimingAttempt = Now;
        LastAttemptedSequence = Sent;
        Pending->Sequence = Sent;
        Pending->Dispatch = Dispatch;
        if (!bCancel && FirstDispatchDeadline == 0.) FirstDispatchDeadline = Now + Expiry;
        if (!bStop && SentMovement != Sent)
        {
            NextTurnSendAt = Now + DirectionSendInterval;
            SentMovement = Sent;
            LastSend = Now;
        }
    }
}

bool FOpenLegendSteering::HasUnsettledInput() const
{
    return AnchorSequence != 0;
}

void FOpenLegendSteering::Stop(UOpenLegendSession& Session, double Now)
{
    CancelTakeover();
    // Menu, focus and control loss are immediate cancellations. A physical
    // key-up instead goes through CaptureDirection with its device timestamp.
    Adjustment.Reset();
    LastClearDisplayGeometry.Reset();
    if (HasUnsettledInput())
        Interrupt(Session, Now, true);
}

void FOpenLegendSteering::EndReleaseLease(const FObject& Result, const FReleaseRenewed& Notify)
{
    ReleaseLease.RenewThrough = 0;
    if (Notify) Notify(ReleaseLease.Input, Result);
}

void FOpenLegendSteering::DiscardRenewalWaits(bool bKeepRelease)
{
    for (auto& Post : RenewalPosts)
    {
        if (Post.Movement || !bKeepRelease)
        {
            Post.Movement = 0;
            // The worker withdraws only this lane of a combined renewal.
            if (Post.CancelResponse) Post.CancelResponse();
            Post.CancelResponse = nullptr;
        }
    }
}

bool FOpenLegendSteering::MovementLeaseExpired(double Now) const
{
    if (!InputEdges.IsEmpty() && Now >= InputEdges[0].AtUs * 1.e-6 + Expiry) return true;
    if (Now < RenewThrough) return false;
    // The ordered view can still confirm delivery even after the HTTP wait ends.
    if (Now < FirstDispatchDeadline && AdmittedThrough < Sequence) return false;
    return !RenewalPosts.ContainsByPredicate([this, Now](const FRenewalPost& Post)
    {
        return bMoving && Post.Movement == Sequence && Now < Post.Deadline;
    });
}

void FOpenLegendSteering::Update(UOpenLegendSession& Session, double Now,
    const FVector2D& Wanted, const FObject& PendingRelease, const FReleaseRenewed& ReleaseRenewed)
{
    DispatchMovementMode(Session, Now);
    if (CancelSequence && (Now >= CancelUntil
        || (AnchorSequence > CancelSequence && LastAttemptedSequence == CancelSequence)))
    {
        // The old cancellation may still have arrived. A newer intentional
        // press has its own intent and anchor, never extend the old deadline.
        CancelSequence = 0;
    }
    if ((bMoving || !InputEdges.IsEmpty()) && MovementLeaseExpired(Now))
    {
        ExpireSteering(Session, Now, bMoving && Wanted.Equals(LocalDirection, UE_DOUBLE_SMALL_NUMBER));
    }
    if (Recovery == ERecovery::Ready || !Wanted.Equals(LocalDirection, UE_DOUBLE_SMALL_NUMBER))
        CaptureDirection(Session, Now, Wanted);
    Integrate(Now);
    const int64 NextPacket = CancelSequence ? CancelSequence : InputEdges.IsEmpty() ? 0 : Sequence;
    const bool bNewBatch = NextPacket && LastAttemptedSequence != NextPacket;
    const bool bRetryDue = Now - LastTimingAttempt >= Renewal &&
        Now < (CancelSequence ? CancelUntil : RenewThrough);
    const bool bPriorityStop = CancelSequence || !bMoving;
    const bool bTurnDue = AnchorSequence > LastAttemptedSequence || Now >= NextTurnSendAt;
    if (NextPacket && !bAwaitingInputScope && (bNewBatch || bRetryDue) && (bPriorityStop || bTurnDue))
    {
        SendDirection(Session, Now);
    }
    if (ReleaseLease.Input != PendingRelease)
    {
        ReleaseLease = {};
        ReleaseLease.Input = PendingRelease;
        if (PendingRelease && Expiry > 0) ReleaseLease.RenewThrough = Now + Expiry;
    }
    if (ReleaseLease.RenewThrough > 0 && Now >= ReleaseLease.RenewThrough
        && !RenewalPosts.ContainsByPredicate([this, Now](const FRenewalPost& Post)
        {
            return Post.Release == ReleaseLease.Input && Now < Post.Deadline;
        }))
        EndReleaseLease(nullptr, ReleaseRenewed);
    if (!bControlling || Epoch.IsEmpty() || Renewal <= 0 || RenewalSequence >= MaxSequence) return;
    // While a timely reply can still confirm this hold, keep its intent but
    // stop predicting at RenewThrough and do not send more speculative renewals.
    const bool bRenewMovement = CanSteer() && !CancelSequence && bMoving && SentMovement == Sequence
        && Now < RenewThrough && Now - LastSend >= Renewal;
    const bool bRenewRelease = ReleaseLease.RenewThrough > Now && Now - ReleaseLease.LastSend >= Renewal
        && (bRenewMovement || ReleaseLease.InFlight == 0);
    if (!bRenewMovement && !bRenewRelease) return;
    // A round trip can exceed the heartbeat interval while the lease is
    // healthy. Keep its send cadence with at most one lease window of replies
    // outstanding. A release-only heartbeat keeps its single request slot.
    // An old movement-only reply does not occupy the release's own wait.
    const int32 MaxInFlight = FMath::Min(FMath::CeilToInt(Expiry / Renewal), UOpenLegendSession::MaxInputRenewals);
    if (RenewalPosts.Num() >= MaxInFlight || !Session.CanSendInput(UOpenLegendSession::ERequestKind::Renewal)) return;

    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("kind"), TEXT("renew"));
    Body->SetStringField(TEXT("inputEpoch"), Epoch);
    const int64 Renewed = ++RenewalSequence;
    Body->SetNumberField(TEXT("renewalSequence"), Renewed);
    const int64 Sent = SentMovement;
    const double Deadline = Now + Expiry;
    if (bRenewMovement)
    {
        auto Movement = MakeShared<FJsonObject>();
        Movement->SetStringField(TEXT("movementInputToken"), Token);
        Movement->SetNumberField(TEXT("movementSequence"), Sent);
        Movement->SetNumberField(TEXT("movementIntent"), MovementIntent);
        Body->SetObjectField(TEXT("movement"), Movement);
        LastSend = Now;
    }
    const FObject Release = bRenewRelease ? ReleaseLease.Input : nullptr;
    if (Release)
    {
        Body->SetObjectField(TEXT("pendingRelease"), MakeShared<FJsonObject>(*Release));
        ReleaseLease.LastSend = Now;
    }
    TFunction<bool()> CancelResponse;
    const bool bSent = Session.SendInput(UOpenLegendSession::ERequestKind::Renewal, Body,
        bRenewMovement ? RenewThrough : 0., Release ? ReleaseLease.RenewThrough : 0.,
        [this, &Session, Lifetime = TWeakPtr<int>(ReplyLifetime), Generation = MovementGeneration,
            Sent, Renewed, Deadline, bRenewMovement, Intent = MovementIntent, Release, OnRelease = ReleaseRenewed](int32, FObject Result)
    {
        if (!Lifetime.IsValid()) return;
        RenewalPosts.RemoveAllSwap([Renewed](const FRenewalPost& Post) { return Post.Id == Renewed; },
            EAllowShrinking::No);
        if (Release && Release == ReleaseLease.Input) --ReleaseLease.InFlight;
        const double ReceivedAt = FPlatformTime::Seconds();
        const auto Scope = Object(Result, TEXT("inputScope"));
        // Rust tracks the two original renewal sequences independently.
        // A late or repeated request can yield a negative result even if the
        // lease is live. Only a positive result can advance its local deadline.
        if (Release && Release == ReleaseLease.Input && ReleaseLease.RenewThrough > 0)
        {
            const bool bCurrentRelease = ReplyUsesCurrentInput(Scope, TEXT("attackInputToken"),
                String(Release, TEXT("attackInputToken")));
            if (Scope && bCurrentRelease && Bool(Result, TEXT("releaseAccepted")) && ReceivedAt < Deadline)
                ReleaseLease.RenewThrough = FMath::Max(ReleaseLease.RenewThrough, Deadline);
            else if (!bCurrentRelease && Renewed == ReleaseLease.LastRenewal)
                EndReleaseLease(Result, OnRelease);
        }
        if (!bRenewMovement || Generation != MovementGeneration || Intent != MovementIntent || !bMoving
            || Sequence != Sent || ReadSequence(Scope, TEXT("movementIntent")) != Intent) return;
        const bool bCurrentInput = ReplyUsesCurrentInput(Scope, TEXT("movementInputToken"), Token);
        if (Scope && bCurrentInput && Bool(Result, TEXT("movementAccepted")))
        {
            AcknowledgeInput(Sent);
            if (Sequence == Sent && bMoving && ReceivedAt < Deadline)
                RenewThrough = FMath::Max(RenewThrough, Deadline);
        }
        else if (!bCurrentInput && Sequence == Sent && bMoving && Renewed == LastMovementRenewal)
        {
            WaitForInputScope(Session, ReceivedAt, Scope);
        }
    }, CancelResponse);
    if (bSent)
    {
        RenewalPosts.Add({Renewed, bRenewMovement ? Sent : 0, Deadline, Release, MoveTemp(CancelResponse)});
        if (bRenewMovement) LastMovementRenewal = Renewed;
        if (Release)
        {
            ReleaseLease.LastRenewal = Renewed;
            ++ReleaseLease.InFlight;
        }
    }
}

void FOpenLegendSteering::RecheckBlockingGeometry()
{
    Blocked = FVector2D::ZeroVector;
    BlockingContact.Reset();
    if (!PendingPublicBlock) PublicBlockProbeSeconds = 0.;
}

void FOpenLegendSteering::RecheckBlockedDirection()
{
    PendingPublicBlock.Reset();
    RecheckBlockingGeometry();
}

void FOpenLegendSteering::RecheckBlockingContact(const AOpenLegendScene& Scene)
{
    if (PublicBlockProbeSeconds <= 0.) return;
    const FVector2D Direction = PendingPublicBlock ? PendingPublicBlock->Direction : Blocked;
    if (BlockingContact)
    {
        const auto* Body = BlockingContact->Body.Get();
        if (Body && Body->GetBounds().GetBox() == BlockingContact->Bounds) return;
    }
    // Scene.Apply has installed this view's public collision shapes before Preview.
    // Recheck both legs when a visible body moves. A different blockage may remain.
    FVector Foot = ConfirmedFoot;
    FString Surface = Support;
    const auto Step = Scene.SteerStep(Foot, Surface, Direction, PublicBlockProbeSeconds, MetersPerGameSecond, Width, Height, MaxSlope);
    const double ClearMetres = FVector::Dist(Foot, ConfirmedFoot);
    if (PendingPublicBlock)
    {
        const EShortStep Cause = PendingPublicBlock->Cause;
        PendingPublicBlock.Reset();
        // Zero settled displacement with no local explanation can be a hidden
        // blocker on the tangent. Let Rust's observed stop win in that case.
        if ((Cause != EShortStep::Stopped && Step.bSlid)
            || (Cause == EShortStep::Explained && (Step.bComplete || ClearMetres > UE_DOUBLE_KINDA_SMALL_NUMBER)))
        {
            PublicBlockProbeSeconds = 0.;
            return;
        }
        Blocked = Direction;
        for (auto& Span : History)
            if (Span.Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER)) Span.BlockedThrough = Span.Time;
    }
    if (BlockingContact && (Step.bComplete || ClearMetres > BlockingContact->ClearMetres + UE_DOUBLE_KINDA_SMALL_NUMBER))
        RecheckBlockedDirection();
    else if (auto* HitBody = Step.BlockingBody)
        BlockingContact = FBlockingContact{HitBody, HitBody->GetBounds().GetBox(), ClearMetres};
    else
    {
        // A fixed or undisclosed obstruction needs changed geometry, direction
        // or authoritative forward travel. Unrelated NPC movement cannot clear it.
        PublicBlockProbeSeconds = 0.;
        BlockingContact.Reset();
    }
}

void FOpenLegendSteering::Preview(const AOpenLegendScene& Scene, double Now,
    FVector& Foot, double& Yaw)
{
    RecheckBlockingContact(Scene);
    LastClearDisplayGeometry.Reset();
    if (!LastDisplayGeometry || *LastDisplayGeometry != Scene.CameraGeometryRevision()) SteeringTrail.Reset();
    LastDisplayGeometry = Scene.CameraGeometryRevision();
    if (TakeoverDisplay && DrawTakeover(Scene, Now))
    {
        Foot = TakeoverDisplay->Foot.Position;
        Yaw = TakeoverDisplay->Yaw;
        LastDisplayedFoot = Foot;
        LastDisplayedSupport = TakeoverDisplay->Foot.Surface;
        LastDisplayedYaw = Yaw;
        return;
    }
    if (WalkPresentation)
    {
        if (WalkPresentation->Draw(Scene, Now, Ratio, Width, Height, ConfirmedFoot, Support, ConfirmedYaw))
        {
            Foot = WalkPresentation->Drawn.Position;
            Yaw = WalkPresentation->Yaw;
            LastDisplayedFoot = Foot;
            LastDisplayedSupport = WalkPresentation->Drawn.Surface;
            LastDisplayedYaw = Yaw;
            SteeringTrail.Reset();
            return;
        }
        WalkPresentation.Reset();
    }
    if (History.IsEmpty() && !Adjustment)
    {
        Foot = ConfirmedFoot;
        Yaw = ConfirmedYaw;
        SampleConfirmedStep(Now, Scene.CameraGeometryRevision(), Foot, Yaw);
        LastDisplayedSupport = Support;
    }
    else
    {
        const auto Prediction = Replay(Scene, true);
        Foot = AdjustedFoot(Prediction, Now, Scene);
        Yaw = Prediction.Yaw;
        LastDisplayedSupport = Prediction.Surface;
        if (Prediction.bComplete && !History.IsEmpty() && SameWireText(Prediction.Surface, Support))
            LastClearDisplayGeometry = Scene.CameraGeometryRevision();
    }
    LastDisplayedFoot = Foot;
    LastDisplayedYaw = Yaw;
    if (SteeringTrail.IsEmpty()) SteeringTrail.Add({ConfirmedFoot, Support});
    FOpenLegendWalkPlayback::RecordTravel(SteeringTrail, {Foot, LastDisplayedSupport});
}

double FOpenLegendSteering::FSpan::PredictedThrough(double ClockRatio) const
{
    return PredictedSteeringTime(Time, ClockRatio, PredictionMarginSeconds);
}

double FOpenLegendSteering::FSpan::ClippedSeconds(double From, double Through, bool* bReplayComplete) const
{
    double Seconds = 0.;
    for (const FClip& Clip : Clips)
    {
        if (Clip.From >= Through) break;
        if (Clip.Through <= From) continue;
        Seconds += FMath::Min(Through, Clip.Through) - FMath::Max(From, Clip.From);
        if (Through <= Clip.Through)
        {
            // This leg still ends against the contact. It cannot justify a visual blend.
            if (bReplayComplete) *bReplayComplete = false;
            break;
        }
    }
    return Seconds;
}

void FOpenLegendSteering::FSpan::ClipAfter(double From, double Through, double TravelledSeconds)
{
    // Find the time of contact in the original span, skipping previously blocked time.
    double Contact = From + TravelledSeconds;
    int32 First = 0;
    while (First < Clips.Num() && Clips[First].Through < From) ++First;
    while (First < Clips.Num() && Clips[First].From + UE_DOUBLE_SMALL_NUMBER < Contact)
    {
        const FClip& Clip = Clips[First];
        Contact += FMath::Max(0., Clip.Through - FMath::Max(From, Clip.From));
        ++First;
    }
    if (Contact >= Through) return;
    // Merge touching windows, including a stationary hold sampled on consecutive frames.
    if (First > 0 && Clips[First - 1].Through + UE_DOUBLE_SMALL_NUMBER >= Contact)
        Contact = Clips[--First].From;
    int32 Last = First;
    while (Last < Clips.Num() && Clips[Last].From <= Through + UE_DOUBLE_SMALL_NUMBER)
    {
        Through = FMath::Max(Through, Clips[Last].Through);
        ++Last;
    }
    if (First == Last) Clips.Insert({Contact, Through}, First);
    else
    {
        Clips[First] = {FMath::Min(Clips[First].From, Contact), Through};
        Clips.RemoveAt(First + 1, Last - First - 1, EAllowShrinking::No);
    }
    // Under repeated obstruction changes within one unconfirmed lease, retain
    // bounded history by dropping the oldest gap in which travel was possible.
    if (Clips.Num() > MaxInputEdges)
    {
        Clips[1].From = Clips[0].From;
        Clips.RemoveAt(0, 1, EAllowShrinking::No);
    }
}

FOpenLegendSteering::FPrediction FOpenLegendSteering::Replay(const AOpenLegendScene& Scene, bool bRecordDisplayClips)
{
    FPrediction Pose{ConfirmedFoot, ConfirmedYaw, Support};
    if (Ratio <= 0 || Width <= 0 || Height <= 0
        || MetersPerGameSecond <= 0 || Support.IsEmpty()) return Pose;

    // A slower clock or credited progress on an earlier direction can leave
    // more time in the replay history than fits into the current lease.
    double Remaining = FMath::Max(0., Expiry - PreviewUsed) * Ratio;
    FVector2D BlockedInReplay = FVector2D::ZeroVector;
    Pose.bComplete = true;
    for (auto& Span : History)
    {
        if (Remaining <= 0) break;
        const double Processed = Span.Sequence == Active ? ConfirmedTime : 0;
        const double Unprocessed = Span.Time - Processed;
        if (Unprocessed <= 0) continue;
        const double Seconds = FMath::Min(Unprocessed, Remaining);
        Remaining -= Seconds;
        // The margin belongs to the whole span, not to whatever part of it
        // Rust has confirmed. A new view cannot make the margin grow again.
        const double From = FMath::Max(Processed, Span.BlockedThrough);
        const double Through = FMath::Min(Processed + Seconds,
            Span.PredictedThrough(Ratio));
        if (Through <= From) continue;
        const double Duration = Through - From - Span.ClippedSeconds(From, Through, &Pose.bComplete);
        if (Duration <= 0.) continue;

        const FVector2D Direction = Span.Direction;
        AOpenLegendScene::FSteeringStep Step;
        if (!Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER)
            && !Direction.Equals(BlockedInReplay, UE_DOUBLE_KINDA_SMALL_NUMBER))
            Step = Scene.SteerStep(Pose.Foot, Pose.Surface, Direction, Duration, MetersPerGameSecond,
                Width, Height, MaxSlope);
        if (!Step.bComplete && bRecordDisplayClips)
            Span.ClipAfter(From, Through, Step.ConsumedGameSeconds);
        Pose.bComplete &= Step.bComplete;
        BlockedInReplay = Step.bComplete ? FVector2D::ZeroVector : Direction;
        if (!Step.LastDirection.IsNearlyZero())
        {
            Pose.Yaw = FMath::RadiansToDegrees(FMath::Atan2(-Step.LastDirection.X, Step.LastDirection.Y));
            Pose.bHeldMoved |= bMoving && Span.Sequence == Sequence;
        }
    }
    return Pose;
}

bool FOpenLegendSteering::ClearDisplayPath(const AOpenLegendScene& Scene, const FVector& From, const FVector& To) const
{
    const FVector Delta = To - From;
    if (Delta.IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER)) return true;
    FVector Checked = From;
    FString Surface = Support;
    return Scene.ConstrainStep(Checked, Surface, FVector2D(Delta.X, Delta.Z).GetSafeNormal(),
        Delta.Size(), Width, Height, MaxSlope, true) && SameWireText(Surface, Support) && Checked.Equals(To, .001);
}

void FOpenLegendSteering::StartAdjustment(const FVector& FromDisplay, const FVector& ToPrediction,
    double Now, uint64 GeometryRevision)
{
    Adjustment.Reset();
    const FVector Offset = FromDisplay - ToPrediction;
    const double Distance = Offset.Size();
    const double Speed = Ratio * MaximumSpeed;
    // AdjustedFoot checks both swept paths against current geometry before this offset can be drawn.
    if (Distance > UE_DOUBLE_KINDA_SMALL_NUMBER && Distance <= Speed * ContinuousUpdateSeconds)
        Adjustment = FSteeringAdjustment{Offset, ToPrediction, Now,
            Now + FMath::Clamp(Distance / Speed, 1. / 30., .12), GeometryRevision};
}

FVector FOpenLegendSteering::AdjustedFoot(const FPrediction& Prediction, double Now, const AOpenLegendScene& Scene)
{
    if (!Adjustment) return Prediction.Foot;
    auto& Blend = *Adjustment;
    if (!Prediction.bComplete || (bMoving && MovementLeaseExpired(Now)) || !Blocked.IsNearlyZero()
        || Blend.GeometryRevision != Scene.CameraGeometryRevision() || !SameWireText(Prediction.Surface, Support))
    {
        Adjustment.Reset();
        return Prediction.Foot;
    }

    const double Elapsed = FMath::Max(0., Now - Blend.SampledAt);
    const double TimeLeft = Blend.EndsAt - Blend.SampledAt;
    double Fraction = TimeLeft > 0 ? FMath::Min(1., Elapsed / TimeLeft) : 1.;
    const FVector Advance = Prediction.Foot - Blend.PreviousPrediction;
    const double Opposing = FVector2D::DotProduct(FVector2D(Blend.Offset.X, Blend.Offset.Z), LocalDirection);
    if (bMoving && Opposing > UE_DOUBLE_SMALL_NUMBER)
    {
        const double Forward = FVector2D::DotProduct(FVector2D(Advance.X, Advance.Z), LocalDirection);
        // Let actual input move the foot immediately. A remaining offset can
        // outlive the deadline when a frame has too little safe forward travel.
        Fraction = FMath::Min(Fraction, .5 * FMath::Max(0., Forward) / Opposing);
    }
    Blend.Offset *= 1. - Fraction;
    Blend.SampledAt = Now;
    Blend.PreviousPrediction = Prediction.Foot;
    const FVector Display = Prediction.Foot + Blend.Offset;
    if (!ClearDisplayPath(Scene, Prediction.Foot, Display)
        || (LastDisplayedFoot && !ClearDisplayPath(Scene, *LastDisplayedFoot, Display)))
    {
        Adjustment.Reset();
        return Prediction.Foot;
    }
    if (Blend.Offset.IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        Adjustment.Reset();
        return Prediction.Foot;
    }
    return Display;
}

void FOpenLegendSteering::SampleConfirmedStep(double Now, uint64 GeometryRevision, FVector& Foot, double& Yaw) const
{
    if (!ConfirmedStep || ConfirmedStep->GeometryRevision != GeometryRevision) return;
    const auto& Step = *ConfirmedStep;
    const double Alpha = FMath::Clamp((Now - Step.StartsAt) / Step.Duration, 0., 1.);
    Foot = FMath::Lerp(Step.From, ConfirmedFoot, Alpha);
    Yaw = Step.FromYaw + Alpha * FMath::FindDeltaAngleDegrees(Step.FromYaw, ConfirmedYaw);
}
