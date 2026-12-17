#pragma once

#include "OpenLegendWalkPlayback.h"
#include "UObject/WeakObjectPtr.h"

class AOpenLegendScene;
class UOpenLegendSession;
class UPrimitiveComponent;

class FOpenLegendSteering
{
public:
    // False ends the old gesture. The controller clears its held keys and releases a still-live lease.
    bool AcceptView(const OpenLegend::FObject& View, const AOpenLegendScene* Scene,
        TConstArrayView<FOpenLegendWalkCut> Earlier);
    // Notify the release owner when its exact local lease expires or Rust replaces its input scope.
    using FReleaseRenewed = TFunction<void(const OpenLegend::FObject&, const OpenLegend::FObject&)>;
    // Preserve the displayed foot and pending turns before switching to keys.
    bool BeginWalkTakeover(double SampleAt);
    bool TakingOverWalk() const { return bTakingOver; }
    void CaptureKeyDirection(UOpenLegendSession& Session, const AOpenLegendScene* Scene,
        double SampleAt, const FVector2D& Direction);
    void Update(UOpenLegendSession& Session, double Now, const FVector2D& Wanted,
        const OpenLegend::FObject& PendingRelease, const FReleaseRenewed& ReleaseRenewed);
    void Preview(const AOpenLegendScene& Scene, double Now, FVector& Foot, double& Yaw);
    // Scene.Apply runs after AcceptView. Old contacts expire with the geometry,
    // but a fresh stop from that same view still needs to probe the new scene.
    void RecheckBlockingGeometry();
    bool HasPose() const { return bPose; }
    bool CanControl() const { return bControlling; }
    // An eligible controller can keep its held direction while Update waits for recovery.
    bool CanSteer() const;
    using FModeFailure = TFunction<void(const FString&)>;
    bool WalkTo(UOpenLegendSession& Session, const OpenLegend::FObject& Destination, uint64 GeometryRevision,
        FModeFailure Failed);
    bool StopLocomotion(UOpenLegendSession& Session, const FOpenLegendWalkRef& Target, FModeFailure Failed);
    bool CanStopLocomotion() const;
    bool OwnsWalk(const FString& ActionId) const { return !ActionId.IsEmpty() && OpenLegend::SameWireText(WalkAction, ActionId); }
    FOpenLegendWalkRef CurrentIntent() const { return {Epoch, MovementIntent}; }
    bool HasLocalMovementInput() const { return Mode.IsSet() || HasUnsettledInput() || CancelSequence != 0; }
    bool KeepsDestinationMarker(int64 Marker, double Now) const;
    bool HasWalkToReplace() const { return !WalkAction.IsEmpty() || (Mode && !Mode->bStop); }
    // Clear held keys when the interruption cannot preserve movement intent.
    bool ConsumeGestureInterruption();
    bool HasUnsettledInput() const;
    void Stop(UOpenLegendSession& Session, double Now);

private:
    static constexpr int32 MaxInputEdges = 32;
    struct FMovementMode
    {
        TSharedPtr<FJsonObject> Unsent;
        FModeFailure Failed;
        TFunction<bool()> CancelWait;
        double Deadline = 0.;
        bool bStop = false, bConfirmed = false;
    };
    TOptional<FMovementMode> Mode;
    int64 MovementIntent = 0;
    FString WalkAction;
    bool bTakingOver = false, bServerPending = false, bNeedsStop = false;
    void DropMode();
    void StartMode(UOpenLegendSession& Session, TSharedRef<FJsonObject> Packet, bool bStop, FModeFailure Failed);
    void DispatchMovementMode(UOpenLegendSession& Session, double Now);
    void HoldDisplayedFoot(uint64 GeometryRevision, double Now);
    void RejectMode(const FString& Reason, double Now);
    void RetireSteering();
    void KeepPreviewCharge();
    void CancelTakeover();
    void CaptureDirection(UOpenLegendSession& Session, double SampleAt, const FVector2D& Direction);

    struct FSpan
    {
        int64 Sequence;
        FVector2D Direction;
        double Time;
        // Start with the small key-down margin. Once Rust has settled part
        // of it, never withhold that same time again on later frames.
        double PredictionMarginSeconds = 1. / 60.;
        double BlockedThrough = 0.;
        struct FClip { double From, Through; };
        // Keep clear travel up to a public contact. Time actually spent against
        // that contact must not become distance if it moves before Rust settles.
        TArray<FClip, TInlineAllocator<1>> Clips{};
        double PredictedThrough(double ClockRatio) const;
        double ClippedSeconds(double From, double Through, bool* bReplayComplete = nullptr) const;
        void ClipAfter(double From, double Through, double TravelledSeconds);
    };
    struct FReleaseLease
    {
        OpenLegend::FObject Input;
        double LastSend = 0, RenewThrough = 0;
        int64 LastRenewal = 0;
        int32 InFlight = 0;
    };

    FString Epoch, Token, Timeline, Support, Actor;
    double Life = 0;
    FVector ConfirmedFoot = FVector::ZeroVector;
    double ConfirmedYaw = 0;
    double ConfirmedWorldSeconds = -1;
    struct FConfirmedStep
    {
        FVector From;
        double FromYaw, StartsAt, Duration;
        uint64 GeometryRevision;
    };
    TOptional<FConfirmedStep> ConfirmedStep;
    struct FSteeringAdjustment
    {
        FVector Offset, PreviousPrediction;
        double SampledAt, EndsAt;
        uint64 GeometryRevision;
    };
    TOptional<FSteeringAdjustment> Adjustment;
    TOptional<FVector> LastDisplayedFoot;
    FString LastDisplayedSupport;
    TOptional<uint64> LastDisplayGeometry;
    TOptional<uint64> LastClearDisplayGeometry;
    TOptional<FOpenLegendWalkPlayback> WalkPresentation;
    FOpenLegendWalkPlayback::FTrail SteeringTrail;
    double LastDisplayedYaw = 0.;
    bool bMaySteer = false;
    double MaximumSpeed = 0.;
    // Only its optional input binding can be replaced by a held key.
    OpenLegend::FObject ConfirmedWalkRoute;
    struct FTakeoverDisplay
    {
        FOpenLegendWalkPoint Foot;
        double Yaw, Speed, Slope, SampleAt, PreviewUntil;
        TOptional<uint64> Geometry;
        FVector2D Direction = FVector2D::ZeroVector;
        TOptional<double> GrantedAt;
        TOptional<FVector> PreviousPrediction;
        int64 PreviousDirectionSequence = 0;
        double PreviousDirectionThrough = 0.;
        TUniquePtr<FOpenLegendWalkPlayback> ClickPath;
        FOpenLegendWalkPoint RouteAnchor;
        TArray<FOpenLegendWalkPoint> Route;
        int32 NextCorner = INDEX_NONE, LastCorner = INDEX_NONE;
        TOptional<double> BlockedSince;
        double NextRouteCheck = 0.;
    };
    TOptional<FTakeoverDisplay> TakeoverDisplay;
    void CurrentWalkTerms(double& Speed, double& Slope) const;
    void SampleTakeoverDirection(const AOpenLegendScene& Scene, double SampleAt, const FVector2D& Direction);
    bool DrawTakeover(const AOpenLegendScene& Scene, double Now);
    void AdvanceTakeoverPreview(const AOpenLegendScene& Scene, double Now);
    void SampleConfirmedStep(double Now, uint64 GeometryRevision, FVector& Foot, double& Yaw) const;
    struct FPrediction
    {
        FVector Foot;
        double Yaw;
        FString Surface;
        bool bComplete = false;
        bool bHeldMoved = false;
    };
    FPrediction Replay(const AOpenLegendScene& Scene, bool bRecordDisplayClips = false);
    // Keep a short correction on the current checked support.
    void StartAdjustment(const FVector& FromDisplay, const FVector& ToPrediction, double Now, uint64 GeometryRevision);
    FVector AdjustedFoot(const FPrediction& Prediction, double Now, const AOpenLegendScene& Scene);
    bool ClearDisplayPath(const AOpenLegendScene& Scene, const FVector& From, const FVector& To) const;
    double Ratio = 0, MetersPerGameSecond = 0, Width = 0, Height = 0, MaxSlope = 0;
    double Renewal = 0, Expiry = 0, LastIntegrated = 0, LastSend = 0, RenewThrough = 0;
    double UnconfirmedGameSeconds = 0;
    // Wall seconds spent on earlier, still unconfirmed modes and the current
    // provisional click. Key history is accounted separately until retirement.
    double PreviewUsed = 0.;
    int64 Sequence = 0, RenewalSequence = 0, LastMovementRenewal = 0, Active = 0;
    double ConfirmedTime = 0, TotalSettledTime = -1;
    TArray<FSpan> History;
    FVector2D LocalDirection = FVector2D::ZeroVector;
    FVector2D Blocked = FVector2D::ZeroVector;
    enum class EShortStep : uint8 { Explained, Shortened, Stopped };
    struct FBlockProbe
    {
        FVector2D Direction;
        EShortStep Cause;
    };
    TOptional<FBlockProbe> PendingPublicBlock;
    double PublicBlockProbeSeconds = 0.;
    struct FBlockingContact
    {
        TWeakObjectPtr<UPrimitiveComponent> Body;
        FBox Bounds;
        double ClearMetres;
    };
    TOptional<FBlockingContact> BlockingContact;
    // Infer an obstruction only when the settled input between both poses used one direction.
    bool RecordShortStep(int64 SettledThrough, double SettledSeconds,
        double TravelCost, const FVector& Travel);
    void RecheckBlockedDirection();
    void RecheckBlockingContact(const AOpenLegendScene& Scene);
    bool bPose = false, bControlling = false, bMoving = false;
    enum class ERecovery : uint8 { None, Waiting, Ready };
    ERecovery Recovery = ERecovery::None;
    struct FInputEdge
    {
        int64 Sequence, AtUs;
        FVector2D Direction;
    };
    // Transport retires admitted records independently of unspent presentation time.
    TArray<FInputEdge> InputEdges;
    int64 AnchorSequence = 0, LastAttemptedSequence = 0, CancelSequence = 0, AdmittedThrough = 0;
    int64 CancelIntent = 0, CancelAnchor = 0;
    double CancelUntil = 0.;
    struct FPendingPost
    {
        int64 Sequence = 0;
        TFunction<bool()> CancelResponse;
        uint64 Dispatch = 0;
    };
    // The second direction can carry all unadmitted edges in place of the next heartbeat.
    FPendingPost DirectionPosts[2], StopPost;
    uint64 NextDispatch = 0;
    void Withdraw(FPendingPost& Post);
    FPendingPost* DirectionSlot(double Now, bool bRetry);
    int64 LastSampleUs = 0, SentMovement = 0, OfferedThrough = 0;
    struct FRenewalPost
    {
        int64 Id, Movement;
        double Deadline;
        OpenLegend::FObject Release;
        TFunction<bool()> CancelResponse;
    };
    // Keep a slot until its completion. Only a reply for the current hold can
    // extend its deadline, and an independent attack release may still need the reply.
    TArray<FRenewalPost, TInlineAllocator<3>> RenewalPosts;
    void DiscardRenewalWaits(bool bKeepRelease);
    bool MovementLeaseExpired(double Now) const;
    // The first admitted dispatch can prove a later deadline than the key sample.
    // Repeating the same timed batch never buys another lease.
    double FirstDispatchDeadline = 0;
    double LastTimingAttempt = 0, NextTurnSendAt = 0;
    bool bGestureInterrupted = false, bAwaitingInputScope = false, bFencePreviousInput = false;
    FReleaseLease ReleaseLease;
    uint64 MovementGeneration = 0;
    TSharedPtr<int> ReplyLifetime = MakeShared<int>(0);

    void Clear(bool bKeepInputSequence, bool bKeepRelease = false);
    void Integrate(double Now);
    // Admission frees transport history. Only an ordered view may retire predicted travel.
    void AcknowledgeInput(int64 Through);
    void ObserveInputProgress(int64 Retired, int64 NewActive);
    void SendDirection(UOpenLegendSession& Session, double Now);
    enum class EAfterInterrupt { ReleaseKeys, WaitForIdle, AcceptNewPress };
    void Interrupt(UOpenLegendSession& Session, double Now, bool bTryStop,
        EAfterInterrupt After = EAfterInterrupt::ReleaseKeys);
    void ExpireSteering(UOpenLegendSession& Session, double Now, bool bHeld);
    void WaitForInputScope(UOpenLegendSession& Session, double Now, const OpenLegend::FObject& Scope);
    void EndReleaseLease(const OpenLegend::FObject& Result, const FReleaseRenewed& Notify);
    bool ReplyUsesCurrentInput(const OpenLegend::FObject& Scope, const TCHAR* TokenField,
        const FString& CurrentToken) const;
};
