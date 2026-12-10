#include "OpenLegendSteering.h"

#include "OpenLegendCoordinates.h"
#include "OpenLegendScene.h"
#include "Net/OpenLegendSession.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

using namespace OpenLegend;

namespace
{
    // End the gesture if unconfirmed turns fill the local history.
    constexpr int32 MaxSpans = 32;
    constexpr int64 MaxSequence = 9007199254740991LL;
    constexpr double ContinuousUpdateSeconds = 0.18;
    constexpr double SteeringPredictionMarginSeconds = 1. / 60.;

    double PredictedSteeringTime(double LocalGameSeconds, double ClockRatio)
    {
#if UE_BUILD_DEVELOPMENT
        static const bool bDisabled = FParse::Param(FCommandLine::Get(), TEXT("OpenLegendDisableSteeringPredictionMargin"));
        if (bDisabled) return LocalGameSeconds;
#endif
        // Local key edges and server admission do not occur at the same instant.
        // Build a small margin without waiting a frame before showing motion.
        return FMath::Max(LocalGameSeconds * .5, LocalGameSeconds - SteeringPredictionMarginSeconds * ClockRatio);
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

    bool BlendTurnRebases()
    {
#if UE_BUILD_DEVELOPMENT
        static const bool bEnabled = FParse::Param(FCommandLine::Get(), TEXT("OpenLegendBlendTurnRebases"));
        return bEnabled;
#else
        return false;
#endif
    }

    double ConfirmedWalkPlaybackLimit()
    {
#if UE_BUILD_DEVELOPMENT
        static const bool bUseOldLimit = FParse::Param(FCommandLine::Get(), TEXT("OpenLegendUseShortWalkPlayback"));
        if (bUseOldLimit) return .10;
#endif
        return ContinuousUpdateSeconds;
    }

    int64 ReadSequence(const FObject& Object, const TCHAR* Field)
    {
        const double Sequence = NumberOr(Object, Field, 0);
        return Sequence >= 0 && Sequence <= MaxSequence ? int64(Sequence) : 0;
    }
}

void FOpenLegendSteering::Clear(bool bKeepInputSequence, bool bKeepRelease)
{
    FOpenLegendSteering Next;
    if (bKeepInputSequence)
    {
        // A temporary gap drops the pose, gesture and callbacks. Keep only
        // enough to avoid reusing a sent ID if the same authority returns.
        Next.Epoch = MoveTemp(Epoch);
        Next.Token = MoveTemp(Token);
        Next.Sequence = Sequence;
        Next.LatestMovementIntent = LatestMovementIntent;
        Next.RenewalSequence = RenewalSequence;
    }
    if (bKeepRelease)
    {
        Next.ReleaseLease = MoveTemp(ReleaseLease);
        Next.ReplyLifetime = MoveTemp(ReplyLifetime);
        Next.MovementGeneration = MovementGeneration + 1;
    }
    *this = MoveTemp(Next);
}

bool FOpenLegendSteering::CanSteer() const
{
    return bControlling && (!bAwaitingInputScope || Recovery == ERecovery::Waiting)
        && Ratio > 0 && Renewal > 0 && Expiry > 0 && MetersPerGameSecond > 0;
}

void FOpenLegendSteering::BeginWalkPresentation()
{
    // Rust withholds manual steering terms while executing its own route.
    // The last permitted pace bounds playback of confirmed positions only.
    if (CanSteer()) WalkPresentation = FWalkPresentation{
        MetersPerGameSecond, MaxSlope, ConfirmedWorldSeconds, FPlatformTime::Seconds(), {}};
}

bool FOpenLegendSteering::StampMovementIntent(FJsonObject& Command)
{
    if (!bControlling || Epoch.IsEmpty() || Token.IsEmpty() || LatestMovementIntent >= MaxSequence) return false;
    auto Intent = MakeShared<FJsonObject>();
    Intent->SetStringField(TEXT("inputEpoch"), Epoch);
    Intent->SetStringField(TEXT("movementInputToken"), Token);
    Intent->SetNumberField(TEXT("sequence"), ++LatestMovementIntent);
    Command.SetObjectField(TEXT("movementIntent"), Intent);
    return true;
}

bool FOpenLegendSteering::ConsumeGestureInterruption()
{
    const bool bInterrupted = bGestureInterrupted;
    bGestureInterrupted = false;
    return bInterrupted;
}

bool FOpenLegendSteering::AcceptView(const FObject& View, const AOpenLegendScene* Scene, bool bWalkDestination)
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
    const bool bRecoveryToken = bSameOwner && !bSameToken && !NewToken.IsEmpty()
        && (Recovery != ERecovery::None || (bMoving && Now >= RenewThrough));

    const int64 Retired = ReadSequence(Progress, TEXT("retiredThrough"));
    const auto Current = Object(Progress, TEXT("active"));
    const int64 NewActive = ReadSequence(Current, TEXT("sequence"));
    const double NewConfirmed = NumberOr(Current, TEXT("gameSeconds"), 0);
    const double WorldSeconds = NumberOr(Clock, TEXT("seconds"), -1);
    const double WorldStep = WorldSeconds - ConfirmedWorldSeconds;
    const double NewRatio = Bool(Clock, TEXT("paused")) ? 0
        : NumberOr(Clock, TEXT("speed"), 0) * NumberOr(Clock, TEXT("baseRatio"), 0);
    const double Interval = NewRatio > 0 ? WorldStep / NewRatio : 0;
    FString NewSupport = String(Player, TEXT("supportSurfaceId"));
    const bool bSameSupport = SameWireText(NewSupport, Support);
    const auto BodySize = Object(Player, TEXT("bodySize"));
    const double NewWidth = NumberOr(BodySize, TEXT("width"), 0);
    const double NewHeight = NumberOr(BodySize, TEXT("height"), 0);
    const double NewMaxSlope = NumberOr(Profile, TEXT("maxSlope"), 0);
    const double NewSpeed = NumberOr(Profile, TEXT("metresPerGameSecond"), 0);
    const bool bSamePace = NewRatio == Ratio && NewSpeed == MetersPerGameSecond && NewMaxSlope == MaxSlope
        && NewWidth == Width && NewHeight == Height;
    FVector NewFoot = FVector::ZeroVector;
    const bool bNewPose = Point(Object(Player, TEXT("position")), NewFoot);
    const bool bCutChanged = NewFoot != ConfirmedFoot || NewActive != Active || NewConfirmed != ConfirmedTime
        || !bSameInput || !bSameSupport || !bSamePace || !bNewPose;

    const bool bKeepRebase = Adjustment && Adjustment->RebaseOrigin && bMoving
        && Now < Adjustment->StartsAt + Adjustment->Duration && bSameInput && bSameSupport && bSamePace && bNewPose;
    const bool bBlendTurns = BlendTurnRebases();
    const bool bCanRebaseTurn = Scene && bMoving && Retired < Sequence
        && bSameInput && bSameSupport && bSamePace && bPose && bNewPose && CanSteer() && Now < RenewThrough
        && PendingTurnAt == 0 && Blocked.IsNearlyZero() && Interval > 0 && Interval <= ContinuousUpdateSeconds
        && BlendSteeringCorrection() && (!bKeepRebase || bBlendTurns)
        && (bBlendTurns ? bCutChanged : Active != 0 && Retired >= Active);
    const bool bRetiringTurn = bCanRebaseTurn && History.ContainsByPredicate([&](const FSpan& Span) {
        if (bBlendTurns)
            return Span.Sequence <= Retired && !Span.Direction.Equals(Dispatched, UE_DOUBLE_KINDA_SMALL_NUMBER);
        return Span.Sequence == Active && Span.Direction.Equals(-Dispatched, UE_DOUBLE_KINDA_SMALL_NUMBER);
    });
    const bool bContinuousPrediction = Scene && bSameInput && bSameSupport && bSamePace && bPose && bNewPose && !bKeepRebase
        && CanSteer() && bMoving && Now < RenewThrough
        && Active == Sequence && NewActive == Sequence && NewConfirmed > ConfirmedTime && Retired < Sequence
        && History.Num() == 1 && PendingTurnAt == 0 && Blocked.IsNearlyZero()
        && Interval > 0 && Interval <= ContinuousUpdateSeconds && BlendSteeringCorrection();
    const bool bSettlingSteering = Scene && bSameInput && bSameSupport && bSamePace && bPose && bNewPose
        && !bMoving && !History.IsEmpty() && BlendSteeringCorrection();
    const bool bSettlingCutChanged = bSettlingSteering && (bCutChanged || Retired >= History[0].Sequence);
    TOptional<FPrediction> ReleasePose;
    if (bSettlingCutChanged)
    {
        auto Before = Replay(*Scene, Now);
        if (Before.bComplete && SameWireText(Before.Surface, Support))
        {
            Before.Foot = AdjustedFoot(Before, Now, *Scene);
            SampleConfirmedStep(Now, Scene->CameraGeometryRevision(), Before.Foot, Before.Yaw);
            ReleasePose = MoveTemp(Before);
        }
    }
    TOptional<FVector> PreviousPrediction, TurnPrediction;
    bool bRebasePrediction = false;
    if (bBlendTurns && bRetiringTurn)
    {
        // Compare at the same instant. The ordinary distance since the last
        // displayed frame must not count against a small correction's bound.
        const auto Before = Replay(*Scene, Now);
        if (Before.bComplete && SameWireText(Before.Surface, Support))
            TurnPrediction = AdjustedFoot(Before, Now, *Scene);
    }
    if (bContinuousPrediction)
    {
        const FVector ConfirmedTravel = NewFoot - ConfirmedFoot;
        const FVector2D FlatTravel(ConfirmedTravel.X, ConfirmedTravel.Z);
        const double CreditedTravel = (NewConfirmed - ConfirmedTime) * MetersPerGameSecond;
        // A cut that settles exactly its share of the straight span leaves the
        // replay endpoint unchanged. Skip both sweeps for that ordinary case.
        bRebasePrediction = NewConfirmed > PredictedSteeringTime(History.Last().Time, Ratio)
            || !FMath::IsNearlyEqual(ConfirmedTravel.Size(), CreditedTravel, UE_DOUBLE_KINDA_SMALL_NUMBER)
            || !FlatTravel.GetSafeNormal().Equals(Dispatched, UE_DOUBLE_KINDA_SMALL_NUMBER);
        if (bRebasePrediction)
        {
            // Compare both predictions at the same point in the held gesture.
            const auto Before = Replay(*Scene, Now);
            if (Before.bComplete && SameWireText(Before.Surface, Support))
                PreviousPrediction = AdjustedFoot(Before, Now, *Scene);
        }
    }
    if (!bKeepRebase && bCutChanged && (!bContinuousPrediction || bRebasePrediction)) Adjustment.Reset();
    const FVector PreviousFoot = ConfirmedFoot;
    const bool bPreviousPose = bPose;
    const bool bPreviousManualInput = Active != 0 || !History.IsEmpty();
    const double PreviousWorldSeconds = ConfirmedWorldSeconds;
    const double PreviousSpeed = MetersPerGameSecond;
    FVector DisplayedFoot = PreviousFoot;
    double DisplayedYaw = ConfirmedYaw;
    if (Scene) SampleConfirmedStep(Now, Scene->CameraGeometryRevision(), DisplayedFoot, DisplayedYaw);
    if (!bSameInput)
    {
        const int64 LastRenewalSequence = RenewalSequence;
        auto ActiveWalk = bSameOwner ? MoveTemp(WalkPresentation) : TOptional<FWalkPresentation>{};
        auto WalkStep = ActiveWalk ? MoveTemp(ConfirmedStep) : TOptional<FConfirmedStep>{};
        // Replacing only movement preserves the independently held release.
        Clear(bSameToken, bSameOwner);
        WalkPresentation = MoveTemp(ActiveWalk);
        ConfirmedStep = MoveTemp(WalkStep);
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
    Ratio = NewRatio;
    Renewal = NumberOr(Scope, TEXT("renewalIntervalMs"), 0) / 1000;
    Expiry = NumberOr(Scope, TEXT("expiryMs"), 0) / 1000;

    if (WalkPresentation)
    {
        const FString Action = String(Object(Player, TEXT("action")), TEXT("id"));
        if (WalkPresentation->Action.IsEmpty())
        {
            if (bWalkDestination && !Profile) WalkPresentation->Action = Action;
            else if (!bWalkDestination) WalkPresentation.Reset();
        }
        else if (!Action.IsEmpty() && Action != WalkPresentation->Action)
            WalkPresentation.Reset();
    }
    const bool bDrawWalk = WalkPresentation.IsSet();
    const bool bFinishWalk = bDrawWalk && !WalkPresentation->Action.IsEmpty() && Profile.IsValid();
    const double PlaybackSpeed = WalkPresentation ? WalkPresentation->Speed : MetersPerGameSecond;
    const double PlaybackSlope = WalkPresentation ? WalkPresentation->MaxSlope : MaxSlope;
    const bool bConfirmedOnly = Scene && bPreviousPose && bPose && bSameOwner && (bSameInput || bDrawWalk) && bSameSupport
        && Ratio > 0 && PlaybackSpeed > 0 && NewActive == 0 && !bPreviousManualInput;
    const bool bNewPosition = !PreviousFoot.Equals(ConfirmedFoot, UE_DOUBLE_KINDA_SMALL_NUMBER);
    double PositionInterval = Interval;
    double SampleInterval = Interval;
    if (WalkPresentation && (bNewPosition || !bConfirmedOnly))
    {
        // Clock and UI patches may arrive between movement samples. They
        // neither shorten the next distance allowance nor end a valid blend.
        PositionInterval = Ratio > 0 ? (WorldSeconds - WalkPresentation->SampleWorldSeconds) / Ratio : 0;
        SampleInterval = Now - WalkPresentation->SampleAt;
        WalkPresentation->SampleWorldSeconds = WorldSeconds;
        WalkPresentation->SampleAt = Now;
    }
    if (!bConfirmedOnly)
    {
        if (!bSettlingSteering || bSettlingCutChanged) ConfirmedStep.Reset();
    }
    else if (bNewPosition)
    {
        ConfirmedStep.Reset();
        const FVector Delta = ConfirmedFoot - DisplayedFoot;
        const FVector2D Direction(Delta.X,Delta.Z);
        const double Distance = Delta.Size();
        const double MetresPerSecond = Ratio * PlaybackSpeed;
        // Only interpolate between admitted positions on the same support.
        // A planned walk can first arrive with several steps already included.
        // Match the browser's 600 ms discontinuity limit for confirmed walks.
        // The extra tenth of a second covers the previous blend still on screen.
        const double CatchUp = bDrawWalk ? FMath::Min(.6, PositionInterval + .1) : Interval;
        if (PreviousWorldSeconds >= 0 && PositionInterval > 0 && PositionInterval <= (bDrawWalk ? .6 : ContinuousUpdateSeconds)
            && !Direction.IsNearlyZero() && Distance <= CatchUp * MetresPerSecond + Width)
        {
            FVector Checked = DisplayedFoot;
            FString Surface = Support;
            if (Scene->ConstrainStep(Checked, Surface, Direction.GetSafeNormal(),
                    Distance, Width, Height, PlaybackSlope) && Surface == Support && Checked.Equals(ConfirmedFoot, .01))
            {
                const double Playback = bDrawWalk
                    ? FMath::Max3(PositionInterval, SampleInterval, Distance / MetresPerSecond) : Interval;
                ConfirmedStep = FConfirmedStep{DisplayedFoot, DisplayedYaw, Now,
                    FMath::Clamp(Playback, 1. / 60., bDrawWalk ? ConfirmedWalkPlaybackLimit() : .10), Scene->CameraGeometryRevision()};
            }
        }
    }
    if (bFinishWalk) WalkPresentation.Reset();
    ConfirmedWorldSeconds = WorldSeconds;
    if (bPreviousPose && bPose)
    {
        const double Travelled = FVector::Dist(PreviousFoot, ConfirmedFoot);
        if (!bSameSupport || Travelled > UE_DOUBLE_KINDA_SMALL_NUMBER) RecheckBlockedDirection();
        if (bSameSupport && PreviousSpeed == MetersPerGameSecond && NewActive != 0 && NewActive == Active)
        {
            // The server credits the movement window even when a body stops
            // partway. Suppress prediction on the first short step. A body
            // that did not move supplies the same evidence at any speed.
            const double Expected = (NewConfirmed - ConfirmedTime) * MetersPerGameSecond;
            const bool bStationary = Travelled <= UE_DOUBLE_KINDA_SMALL_NUMBER && Expected > 0;
            if (bStationary || Expected - Travelled > FMath::Max(0.01, Expected * .05))
                if (const auto* Span = History.FindByPredicate([&](const FSpan& Part) { return Part.Sequence == NewActive; }))
                    Blocked = Span->Direction;
        }
    }
    // Free only the credit Rust actually processed.
    const double NewTotal = NumberOr(Progress, TEXT("totalGameSeconds"), 0);
    const double NewlyProcessed = FMath::Max(0.0, NewTotal - ConfirmedTotal);
    ConfirmedTotal = FMath::Max(ConfirmedTotal, NewTotal);
    UnconfirmedGameSeconds = FMath::Max(0.0, UnconfirmedGameSeconds - NewlyProcessed);
    if (NewConfirmed > 0)
    {
        if (auto* Span = History.FindByPredicate([&](const FSpan& Part) { return Part.Sequence == NewActive; }))
            Span->Time = FMath::Max(Span->Time, NewConfirmed);
    }
    Active = NewActive;
    ConfirmedTime = NewConfirmed;
    if (bMoving && NewActive == Sequence) bDirectionAccepted = true;
    const bool bGestureRetired = bMoving && Retired >= Sequence;
    // An earlier idle view or a POST reply does not settle the stopped
    // gesture. Resume from the ordered pose that retires the stop or shows
    // a new idle movement token for the same controller.
    if (bPose && CanSteer() && Progress && !Current
        && (bRecoveryToken || (Recovery == ERecovery::Waiting && !bAwaitingInputScope && Retired >= Sequence)))
        Recovery = ERecovery::Ready;
    Sequence = FMath::Max(Sequence, FMath::Max(Retired, Active));
    History.RemoveAll([&](const FSpan& Span) { return Span.Sequence <= Retired; });
    if (bGestureRetired) Dispatched = FVector2D::ZeroVector;
    if (!CanSteer() || bGestureRetired)
    {
        History.Reset();
        bMoving = false;
        bDirectionAccepted = false;
        UnconfirmedGameSeconds = 0;
        Recovery = ERecovery::None;
    }
    if (Recovery != ERecovery::Waiting) StopToRetry = 0;
    if (bRetiringTurn && bMoving && Blocked.IsNearlyZero())
    {
        // A turn may already be drawn when Rust settles earlier directions.
        // Retain only the small difference between comparable previews.
        const auto& Before = bBlendTurns ? TurnPrediction : LastDisplayedFoot;
        const auto After = Replay(*Scene, Now);
        if (bBlendTurns) Adjustment.Reset();
        if (Before && After.bComplete && SameWireText(After.Surface, Support))
            AnchorRebase(*Before, After.Foot, Dispatched, FMath::Square(Ratio * MetersPerGameSecond * SteeringPredictionMarginSeconds),
                Now, Scene->CameraGeometryRevision(), bBlendTurns);
    }
    if (PreviousPrediction && bMoving && Blocked.IsNearlyZero())
    {
        const auto After = Replay(*Scene, Now);
        const FVector Delta = After.Foot - *PreviousPrediction;
        const FVector2D Horizontal(Delta.X, Delta.Z);
        const double Along = FVector2D::DotProduct(Horizontal, Dispatched);
        const double Distance = Delta.Size();
        if (After.bComplete && SameWireText(After.Surface, Support) && Distance > UE_DOUBLE_KINDA_SMALL_NUMBER
            && Distance <= Interval * Ratio * MetersPerGameSecond
            && (Horizontal - Dispatched * Along).IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER))
        {
            FVector Checked = *PreviousPrediction;
            FString CheckedSupport = Support;
            if (Scene->ConstrainStep(Checked, CheckedSupport, Horizontal.GetSafeNormal(), Distance, Width, Height, MaxSlope, true)
                && SameWireText(CheckedSupport, Support) && Checked.Equals(After.Foot, .01))
                Adjustment = FSteeringAdjustment{*PreviousPrediction, Now, Interval, Scene->CameraGeometryRevision()};
        }
    }
    if (ReleasePose && Ratio > 0 && MetersPerGameSecond > 0)
    {
        // A confirmed pose can reach the stopped preview before its final
        // retirement. Ease the same short, clear correction on either view.
        const auto After = Replay(*Scene, Now);
        const FVector Delta = ConfirmedFoot - ReleasePose->Foot;
        const FVector2D Direction(Delta.X, Delta.Z);
        const double Distance = Delta.Size();
        const double Speed = Ratio * MetersPerGameSecond;
        FVector Checked = ReleasePose->Foot;
        FString CheckedSupport = Support;
        if (After.bComplete && SameWireText(After.Surface, Support) && After.Foot.Equals(ConfirmedFoot, UE_DOUBLE_KINDA_SMALL_NUMBER)
            && !Direction.IsNearlyZero() && Distance <= Speed * ContinuousUpdateSeconds
            && Scene->ConstrainStep(Checked, CheckedSupport, Direction.GetSafeNormal(), Distance, Width, Height, MaxSlope, true)
            && SameWireText(CheckedSupport, Support) && Checked.Equals(ConfirmedFoot, .01))
            ConfirmedStep = FConfirmedStep{ReleasePose->Foot, ReleasePose->Yaw, Now,
                FMath::Clamp(Distance / Speed, 1. / 30., .12), Scene->CameraGeometryRevision(), true};
    }
    return (bSameInput || Recovery == ERecovery::Ready) && CanSteer() && !bGestureRetired;
}

void FOpenLegendSteering::Integrate(double Now)
{
    if (bMoving && !History.IsEmpty() && History.Last().Sequence == Sequence)
    {
        const double Available = FMath::Max(0.0, Expiry * Ratio - UnconfirmedGameSeconds);
        const double Elapsed = FMath::Max(0.0, FMath::Min(Now, RenewThrough) - LastIntegrated);
        const double Advanced = FMath::Min(Elapsed * Ratio, Available);
        History.Last().Time += Advanced;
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

void FOpenLegendSteering::Interrupt(UOpenLegendSession& Session, double Now, bool bTryStop, bool bCanResume)
{
    if (bGestureInterrupted) return;
    Recovery = bCanResume ? ERecovery::Waiting : ERecovery::None;
    StopToRetry = 0;
    bGestureInterrupted = !bCanResume;
    bMoving = false;
    bDirectionAccepted = false;
    History.Reset();
    Adjustment.Reset();
    PendingTurnAt = 0;
    Pending = Dispatched = Blocked = FVector2D::ZeroVector;

    // Keep the authorized stream and reconcile from its ordered views. Ending
    // the last controlling stream tells Rust the player left. Keep prediction
    // credit charged until the live stream settles it or supplies a new token.
    if (bTryStop && bControlling && !bAwaitingInputScope) Change(Session, Now, FVector2D::ZeroVector);
}

void FOpenLegendSteering::WaitForInputScope(UOpenLegendSession& Session, double Now, const FObject& Scope)
{
    // Movement can expire inside the current epoch. An epoch change also
    // covers pause, loss of control and a replaced body, so end the hold.
    const bool bCanResume = (bMoving || Recovery != ERecovery::None)
        && Epoch.Equals(String(Scope, TEXT("inputEpoch")), ESearchCase::CaseSensitive);
    bAwaitingInputScope = true;
    Interrupt(Session, Now, false, bCanResume);
}

void FOpenLegendSteering::AnchorRebase(const FVector& From, const FVector& Origin, const FVector2D& Direction, double MaxGapSquared,
    double Now, uint64 GeometryRevision, bool bAllowLateral)
{
    const FVector Offset = From - Origin;
    const FVector2D Flat(Offset.X, Offset.Z);
    const double Along = FVector2D::DotProduct(Flat, Direction);
    const bool bLateral = !(Flat - Along * Direction).IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER);
    if ((bLateral ? bAllowLateral : Along > UE_DOUBLE_KINDA_SMALL_NUMBER)
        && Offset.SizeSquared() <= MaxGapSquared + UE_DOUBLE_KINDA_SMALL_NUMBER)
        Adjustment = FSteeringAdjustment{From, Now, ContinuousUpdateSeconds, GeometryRevision, Origin,
            bAllowLateral && bLateral ? Direction : FVector2D::ZeroVector};
}

void FOpenLegendSteering::Change(UOpenLegendSession& Session, double Now, FVector2D Direction, double StartAge)
{
    if (LatestMovementIntent >= MaxSequence || Epoch.IsEmpty() || Token.IsEmpty()) return;
    const bool bStop = Direction.IsNearlyZero();
    const bool bHadDirection = bMoving || !Dispatched.IsNearlyZero();
    if (!bStop && History.Num() >= MaxSpans)
    {
        // Unretired input may still be active even after a local key-up.
        Interrupt(Session, Now, true);
        return;
    }
    const int64 Sent = Sequence = ++LatestMovementIntent;
    const bool bAllowStopRetry = bStop && Recovery == ERecovery::Waiting;
    LastSend = Now;
    if (!SendDirection(Session, Direction, Sent, bHadDirection, bAllowStopRetry))
    {
        if (bAllowStopRetry) StopToRetry = Sent;
        else if (!bStop) Interrupt(Session, Now, bHadDirection);
        return;
    }
    Dispatched = Direction;
    if (!bStop || !Adjustment || !Adjustment->RebaseOrigin) Adjustment.Reset();
    PendingTurnAt = 0;
    bMoving = !bStop;
    bDirectionAccepted = false;
    RenewThrough = Now + Expiry;
    if (!bStop)
    {
        if (!bHadDirection && History.IsEmpty() && LastDisplayedFoot && ConfirmedStep && ConfirmedStep->bSteeringStop
            && Now < ConfirmedStep->StartsAt + ConfirmedStep->Duration)
        {
            // Keep the foot already on screen when the new direction reverses
            // this checked stop. The next key can move from there immediately.
            const double CheckedDistanceSquared = FVector::DistSquared(ConfirmedStep->From, ConfirmedFoot);
            AnchorRebase(*LastDisplayedFoot, ConfirmedFoot, Direction, CheckedDistanceSquared, Now, ConfirmedStep->GeometryRevision);
        }
        ConfirmedStep.Reset();
        double Start = 0;
        if (!bHadDirection && History.IsEmpty() && StartAge > 0)
        {
            // Only the first span uses the time from key press to dispatch.
            // Later frames integrate from dispatch under the same lease.
            const double Credit = FMath::Max(0.0, Expiry * Ratio - UnconfirmedGameSeconds);
            Start = FMath::Min(StartAge * Ratio, Credit);
            UnconfirmedGameSeconds += Start;
        }
        History.Add({Sent, Direction, Start});
    }
}

bool FOpenLegendSteering::SendDirection(UOpenLegendSession& Session, FVector2D Direction, int64 Sent,
    bool bHadDirection, bool bAllowStopRetry)
{
    const bool bStop = Direction.IsNearlyZero();
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("kind"), TEXT("steer"));
    Body->SetStringField(TEXT("inputEpoch"), Epoch);
    Body->SetStringField(TEXT("movementInputToken"), Token);
    Body->SetNumberField(TEXT("movementSequence"), Sent);
    auto Vector = MakeShared<FJsonObject>();
    Vector->SetNumberField(TEXT("x"), Direction.X);
    Vector->SetNumberField(TEXT("z"), Direction.Y);
    Body->SetObjectField(TEXT("direction"), Vector);

    return Session.Send(TEXT("/api/input"), MoveTemp(Body),
        [this, &Session, Lifetime = TWeakPtr<int>(ReplyLifetime), Generation = MovementGeneration,
            Sent, bStop, bHadDirection, bAllowStopRetry](int32 Status, FObject Result)
    {
        if (!Lifetime.IsValid() || Generation != MovementGeneration || Sequence != Sent) return;
        const auto Scope = Object(Result, TEXT("inputScope"));
        const bool bCurrentInput = ReplyUsesCurrentInput(Scope, TEXT("movementInputToken"), Token);
        if (!bCurrentInput)
        {
            WaitForInputScope(Session, FPlatformTime::Seconds(), Scope);
            return;
        }
        if (bStop)
        {
            // If neither the start nor its stop arrived, Rust has no live
            // movement to expire. The same zero can retire its sequence
            // without letting an older direction start when it arrives late.
            if (bAllowStopRetry && Recovery == ERecovery::Waiting && (!Result || Status == 503))
                StopToRetry = Sent;
            return;
        }
        // A lost, busy or duplicate reply can follow acceptance. Matching
        // progress or a successful renewal can still confirm the direction.
        if (!Result || Status == 503 || (Scope && String(Result, TEXT("code")) == TEXT("input-stale"))) return;
        if (Bool(Result, TEXT("ok"))) bDirectionAccepted = true;
        else if (!bDirectionAccepted) Interrupt(Session, FPlatformTime::Seconds(), bHadDirection);
    });
}

void FOpenLegendSteering::Stop(UOpenLegendSession& Session, double Now)
{
    Recovery = ERecovery::None;
    StopToRetry = 0;
    Integrate(Now);
    Pending = FVector2D::ZeroVector;
    if (!Blocked.IsNearlyZero())
    {
        // These spans were already stopped by Rust. Retiring just their
        // display records avoids drawing that movement again on key-up.
        History.RemoveAll([&](const FSpan& Span)
        {
            return Span.Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER);
        });
    }
    Blocked = FVector2D::ZeroVector;
    PendingTurnAt = 0;
    if (bMoving || !Dispatched.IsNearlyZero()) Change(Session, Now, FVector2D::ZeroVector);
    bMoving = false;
    bDirectionAccepted = false;
    Dispatched = FVector2D::ZeroVector;
}

void FOpenLegendSteering::EndReleaseLease(const FObject& Result, const FReleaseRenewed& Notify)
{
    ReleaseLease.RenewThrough = 0;
    if (Notify) Notify(ReleaseLease.Input, Result);
}

void FOpenLegendSteering::Update(UOpenLegendSession& Session, double Now,
    const FVector2D& Wanted, bool bWalkKeyHeld, bool bKeyChange, double StartAge,
    const FObject& PendingRelease, const FReleaseRenewed& ReleaseRenewed)
{
    Integrate(Now);
    bool bMovementChanged = false;
    if (Wanted.IsNearlyZero())
    {
        // Opposing keys cancel the direction without ending the hold.
        if ((!bWalkKeyHeld && Recovery != ERecovery::None)
            || (bControlling && (bMoving || !Dispatched.IsNearlyZero())))
            Stop(Session, Now);
    }
    else if (CanSteer() && !bGestureInterrupted && Recovery != ERecovery::Waiting)
    {
        if (bMoving && Now >= RenewThrough)
        {
            Interrupt(Session, Now, true, true);
        }
        else
        {
            const bool bChangedDirection = !Wanted.Equals(Dispatched, UE_DOUBLE_SMALL_NUMBER);
            if (!Pending.Equals(Wanted, UE_DOUBLE_SMALL_NUMBER))
            {
                if (!bChangedDirection) PendingTurnAt = 0;
                else if (PendingTurnAt == 0) PendingTurnAt = Now;
                Pending = Wanted;
                if (!Wanted.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER)) RecheckBlockedDirection();
            }
            const bool bResuming = Recovery == ERecovery::Ready;
            if (bChangedDirection && (bResuming || bKeyChange || (bMoving && Now - LastSend >= Renewal)))
            {
                Recovery = ERecovery::None;
                Change(Session, Now, Wanted, bResuming ? 0 : StartAge);
                bMovementChanged = true;
            }
        }
    }
    if (StopToRetry != 0 && Now - LastSend >= Renewal)
    {
        const int64 Sent = StopToRetry;
        StopToRetry = 0;
        if (Recovery == ERecovery::Waiting && !bAwaitingInputScope && Sent == Sequence)
            SendDirection(Session, FVector2D::ZeroVector, Sent, false, false);
    }
    if (ReleaseLease.Input != PendingRelease)
    {
        ReleaseLease = {};
        ReleaseLease.Input = PendingRelease;
        if (PendingRelease && Expiry > 0) ReleaseLease.RenewThrough = Now + Expiry;
    }
    if (ReleaseLease.RenewThrough > 0 && Now >= ReleaseLease.RenewThrough)
        EndReleaseLease(nullptr, ReleaseRenewed);
    if (!bControlling || Epoch.IsEmpty() || Renewal <= 0 || RenewalSequence >= MaxSequence) return;
    const bool bRenewMovement = CanSteer() && bMoving && !bMovementChanged && Now - LastSend >= Renewal;
    const bool bRenewRelease = ReleaseLease.RenewThrough > Now && Now - ReleaseLease.LastSend >= Renewal;
    if (!bRenewMovement && !bRenewRelease) return;

    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("kind"), TEXT("renew"));
    Body->SetStringField(TEXT("inputEpoch"), Epoch);
    const int64 Renewed = ++RenewalSequence;
    Body->SetNumberField(TEXT("renewalSequence"), Renewed);
    const int64 Sent = Sequence;
    if (bRenewMovement)
    {
        auto Movement = MakeShared<FJsonObject>();
        Movement->SetStringField(TEXT("movementInputToken"), Token);
        Movement->SetNumberField(TEXT("movementSequence"), Sent);
        Body->SetObjectField(TEXT("movement"), Movement);
        LastSend = Now;
    }
    const FObject Release = bRenewRelease ? ReleaseLease.Input : nullptr;
    if (Release)
    {
        Body->SetObjectField(TEXT("pendingRelease"), MakeShared<FJsonObject>(*Release));
        ReleaseLease.LastSend = Now;
    }
    const bool bSent = Session.Send(TEXT("/api/input"), Body,
        [this, &Session, Lifetime = TWeakPtr<int>(ReplyLifetime), Generation = MovementGeneration,
            Sent, Renewed, Now, bRenewMovement, Release, OnRelease = ReleaseRenewed](int32, FObject Result)
    {
        if (!Lifetime.IsValid()) return;
        const double ReceivedAt = FPlatformTime::Seconds();
        const auto Scope = Object(Result, TEXT("inputScope"));
        // Rust tracks the two original renewal sequences independently.
        // A late or repeated request can yield a negative result even if the
        // lease is live. Only a positive result can advance its local deadline.
        if (Release && Release == ReleaseLease.Input && ReceivedAt < ReleaseLease.RenewThrough)
        {
            const bool bCurrentRelease = ReplyUsesCurrentInput(Scope, TEXT("attackInputToken"),
                String(Release, TEXT("attackInputToken")));
            if (Scope && bCurrentRelease && Bool(Result, TEXT("releaseAccepted")))
                ReleaseLease.RenewThrough = FMath::Max(ReleaseLease.RenewThrough, Now + Expiry);
            else if (!bCurrentRelease && Renewed == ReleaseLease.LastRenewal)
                EndReleaseLease(Result, OnRelease);
        }
        if (!bRenewMovement || Generation != MovementGeneration || Sequence != Sent || !bMoving) return;
        const bool bCurrentInput = ReplyUsesCurrentInput(Scope, TEXT("movementInputToken"), Token);
        if (Scope && bCurrentInput && Bool(Result, TEXT("movementAccepted")))
        {
            bDirectionAccepted = true;
            if (ReceivedAt < RenewThrough) RenewThrough = FMath::Max(RenewThrough, Now + Expiry);
        }
        else if (!bCurrentInput && Renewed == LastMovementRenewal)
        {
            WaitForInputScope(Session, ReceivedAt, Scope);
        }
    });
    if (bSent)
    {
        if (bRenewMovement) LastMovementRenewal = Renewed;
        if (Release) ReleaseLease.LastRenewal = Renewed;
    }
}

void FOpenLegendSteering::Preview(const AOpenLegendScene& Scene, double Now,
    FVector& Foot, double& Yaw)
{
    if (History.IsEmpty())
    {
        Foot = ConfirmedFoot;
        Yaw = ConfirmedYaw;
        SampleConfirmedStep(Now, Scene.CameraGeometryRevision(), Foot, Yaw);
        LastDisplayedFoot = Foot;
        return;
    }
    const auto Prediction = Replay(Scene, Now);
    Foot = AdjustedFoot(Prediction, Now, Scene);
    Yaw = Prediction.Yaw;
    if (!bMoving) SampleConfirmedStep(Now, Scene.CameraGeometryRevision(), Foot, Yaw);
    LastDisplayedFoot = Foot;
}

FOpenLegendSteering::FPrediction FOpenLegendSteering::Replay(const AOpenLegendScene& Scene, double Now) const
{
    FPrediction Pose{ConfirmedFoot, ConfirmedYaw, Support};
    if (Ratio <= 0 || Width <= 0 || Height <= 0
        || MetersPerGameSecond <= 0 || Support.IsEmpty()) return Pose;

    // A slower clock or credited progress on an earlier direction can leave
    // more time in the replay history than fits into the current lease.
    double Remaining = Expiry * Ratio;
    FVector2D BlockedInReplay = FVector2D::ZeroVector;
    Pose.bComplete = true;
    const auto Apply = [&](FVector2D Direction, double Duration)
    {
        if (Duration <= 0) return;
        if (Direction.Equals(Blocked, UE_DOUBLE_KINDA_SMALL_NUMBER)
            || Direction.Equals(BlockedInReplay, UE_DOUBLE_KINDA_SMALL_NUMBER))
        {
            Pose.bComplete = false;
            return;
        }
        const FVector Before = Pose.Foot;
        Pose.bComplete = Scene.ConstrainStep(Pose.Foot, Pose.Surface, Direction,
            Duration * MetersPerGameSecond, Width, Height, MaxSlope, true);
        BlockedInReplay = Pose.bComplete ? FVector2D::ZeroVector : Direction;
        if (Pose.Foot.X != Before.X || Pose.Foot.Z != Before.Z)
            Pose.Yaw = FMath::RadiansToDegrees(FMath::Atan2(-Direction.X, Direction.Y));
    };
    for (const auto& Span : History)
    {
        if (Remaining <= 0) break;
        const double Processed = Span.Sequence == Active ? ConfirmedTime : 0;
        const double Unprocessed = Span.Time - Processed;
        if (Unprocessed <= 0) continue;
        const double Seconds = FMath::Min(Unprocessed, Remaining);
        Remaining -= Seconds;
        // The margin belongs to the whole span, not to whatever part of it
        // Rust has confirmed. A new view cannot make the margin grow again.
        const double Predicted = FMath::Clamp(PredictedSteeringTime(Span.Time, Ratio) - Processed, 0., Seconds);
        const double Turning = bMoving && Span.Sequence == Sequence && PendingTurnAt > 0
            ? FMath::Clamp((Now - PendingTurnAt) * Ratio, 0.0, Unprocessed) : 0;
        const double Straight = FMath::Min(Predicted, Unprocessed - Turning);
        // A wall spends the old direction's time at the last safe foot. A
        // later turn still gets its own sweep from there within the same lease.
        Apply(Span.Direction, Straight);
        Apply(Pending, Predicted - Straight);
    }
    return Pose;
}

FVector FOpenLegendSteering::AdjustedFoot(const FPrediction& Prediction, double Now, const AOpenLegendScene& Scene)
{
    if (!Adjustment) return Prediction.Foot;
    const bool bLateral = !Adjustment->RebaseDirection.IsNearlyZero();
    const auto AbandonOffset = [&] {
        if (bLateral) Adjustment.Reset();
        return Prediction.Foot;
    };
    if (Now >= RenewThrough || !Prediction.bComplete || PendingTurnAt > 0
        || Adjustment->GeometryRevision != Scene.CameraGeometryRevision() || !SameWireText(Prediction.Surface, Support))
        return AbandonOffset();

    auto& Blend = *Adjustment;
    const double Alpha = FMath::Clamp((Now - Blend.StartsAt) / Blend.Duration, 0., 1.);
    if (Alpha >= 1.) return AbandonOffset();
    if (Blend.RebaseOrigin)
    {
        const FVector Offset = Blend.From - *Blend.RebaseOrigin;
        const FVector Delta = Prediction.Foot - *Blend.RebaseOrigin;
        const FVector Along = Offset.GetSafeNormal();
        // Spend at most half of forward travel on the correction. A smaller
        // later preview cannot restore offset distance already closed.
        if (bLateral)
            Blend.RebaseAdvance = FMath::Max(Blend.RebaseAdvance,
                FVector2D::DotProduct(FVector2D(Delta.X, Delta.Z), Blend.RebaseDirection));
        const double Advanced = bLateral
            ? Blend.RebaseAdvance
            : FVector::DotProduct(Delta, Along);
        const double Gap = Offset.Size() - Advanced * .5;
        if (!Blocked.IsNearlyZero() || Gap <= 0 || Advanced < 0
            || (!bLateral && !(Delta - Along * Advanced).IsNearlyZero(UE_DOUBLE_KINDA_SMALL_NUMBER)))
            return AbandonOffset();
        // Current public blockers can move independently of the static scene
        // revision. Do this sweep only for a short active correction.
        FVector Checked = Prediction.Foot;
        FString Surface = Prediction.Surface;
        const FVector2D Direction = FVector2D(Along.X, Along.Z).GetSafeNormal();
        if (Scene.ConstrainStep(Checked, Surface, Direction, Gap, Width, Height, MaxSlope, true)
            && SameWireText(Surface, Prediction.Surface) && Checked.Equals(Prediction.Foot + Along * Gap, .01)) return Checked;
        return AbandonOffset();
    }
    if (!bMoving) return Prediction.Foot;
    // Both positions belong to the same checked straight corridor. Wait for a
    // small backward correction to catch up without drawing a reverse step.
    const FVector Delta = Prediction.Foot - Blend.From;
    const double Advance = FVector2D::DotProduct(FVector2D(Delta.X, Delta.Z), Dispatched);
    return Advance > 0 ? FMath::Lerp(Blend.From, Prediction.Foot, Alpha) : Blend.From;
}

void FOpenLegendSteering::SampleConfirmedStep(double Now, uint64 GeometryRevision, FVector& Foot, double& Yaw) const
{
    if (!ConfirmedStep || ConfirmedStep->GeometryRevision != GeometryRevision) return;
    const auto& Step = *ConfirmedStep;
    const double Alpha = FMath::Clamp((Now - Step.StartsAt) / Step.Duration, 0., 1.);
    Foot = FMath::Lerp(Step.From, ConfirmedFoot, Alpha);
    Yaw = Step.FromYaw + Alpha * FMath::FindDeltaAngleDegrees(Step.FromYaw, ConfirmedYaw);
}
