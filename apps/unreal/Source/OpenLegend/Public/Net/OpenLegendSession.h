#pragma once

#include "Containers/Ticker.h"
#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "OpenLegendIdentity.h"
#include "OpenLegendSession.generated.h"

class FJsonObject;
class FOpenLegendDesktopLogin;
class FOpenLegendHttp;
struct FOpenLegendHttpCall;
class FOpenLegendEventReader;
struct FOpenLegendPendingReceipt;

// Only the session may submit or observe a replacement. The menu can close at any point.
struct FOpenLegendRestart
{
    FText Message;
    double WaitingSince = 0;
    bool bFinished = false;

private:
    friend class UOpenLegendSession;
    FString Owner;
    TSharedPtr<FJsonObject> Receipt;
    double CheckAt = 0;
    double Delay = 1.5;
    bool bWasControlling = false;
    bool bSawUnknown = false;
    bool bNeedsBaseline = false;
};

enum class EOpenLegendRead
{
    Actions, ActivityHistory, Commitments, CommandReceipt, ChatReceipt, ActionAttemptReceipt,
    RestartReceipt, Inventory, InventoryAccess, InventoryBindings, InventoryDestinations, InventoryHistory,
    KnownPlaces, KnownPlace, Memories, Mind, MindSubjects, Trade, TradeDisclosures,
    EventSources, Journal, BoundaryPreview, AssemblyPreview, HearthPreview,
    NavigationCompare, NavigationPlots, SpeechPreview,
    State, Allowance, WorldEvents, History, InteractionAvailability, AiJobs, Profile, VoicePermissions,
    Boundaries, Hearths, Assemblies,
};

// Typed editor snapshots owned by the session, never serialized or used to authorize a write.
struct FOpenLegendPrivateDraft { virtual ~FOpenLegendPrivateDraft() = default; };

/** Identifies one process-memory request; clearing it cannot clear a replacement request. */
struct FOpenLegendReceiptHandle
{
    bool IsExpired() const;

private:
    friend class UOpenLegendSession;
    TSharedPtr<FOpenLegendPendingReceipt> Pending;
};

DECLARE_MULTICAST_DELEGATE(FOpenLegendViewChanged);
DECLARE_MULTICAST_DELEGATE_OneParam(FOpenLegendSpeechView, const TSharedPtr<const FJsonObject>&);
DECLARE_MULTICAST_DELEGATE_OneParam(FOpenLegendStatusChanged, const FText&);

/** Owns the authenticated connection independently of a level or widget. All public calls run on the game thread. */
UCLASS()
class OPENLEGEND_API UOpenLegendSession final : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    UOpenLegendSession();
    UOpenLegendSession(FVTableHelper& Helper);
    ~UOpenLegendSession() override;
    void Initialize(FSubsystemCollectionBase& Collection) override;
    void Deinitialize() override;

    using FReply = TFunction<void(int32, TSharedPtr<const FJsonObject>)>;
    using FObservationCurrent = TFunction<bool()>;

    bool Connect(const FString& ConfiguredOrigin, const FString& ExpectedWorld = FString());
    bool SignIn(const FString& Invitation = FString());
    bool NeedsSignIn() const { return Cookie.IsEmpty() && !View; }
    bool CanSignIn() const { return NeedsSignIn() && bProtocolReady && !bSigningIn; }
    void SignOut();
    void Disconnect();
    void AcquireControl(bool bReplace);
    void SetPresent(bool bPresent);
    TSharedPtr<const FJsonObject> GetView() const { return View; }
    // A reset can replace the event window without changing scope. Treat it as history.
    uint64 GetViewReset() const { return ViewReset; }
    const FText& GetStatus() const { return Status; }
    // A draft can be set aside until another view confirms its private owner.
    bool IsViewTemporarilyUnavailable() const { return bViewTemporarilyUnavailable; }

    // Delivery failure after dispatch has status 0, which leaves the remote outcome unknown.
    // Before sending a consequential operation, retain its original recovery identity in its owner.
    bool Send(const FString& Route, TSharedPtr<FJsonObject> Body, FReply Completion = {});
    bool CanRestartScenario() const;
    void RestartScenario();
    const FOpenLegendRestart* GetRestart() const { return Restart.Get(); }
    void DismissRestartResult();
    bool ReadGet(EOpenLegendRead Observation, const FString& Query, FReply Completion, FObservationCurrent Current = {});
    // These observations bind a permitted data reader and its request method.
    bool Read(EOpenLegendRead Observation, TSharedPtr<FJsonObject> Selection, FReply Completion,
        FObservationCurrent Current = {});
    bool HasCommandStream() const { return View.IsValid() && !CommandStream.IsEmpty(); }
    FString NewCommandId();
    enum class ERequestKind : uint8 { Baseline, Receipt, Optional, Command, Destination, Direction, Renewal, Stop };
    static constexpr double InputTimeout = 1.;
    static constexpr int32 MaxInputRenewals = 3;
    bool CanSendInput(ERequestKind Kind) const;
    // Transfers a fresh input packet to the worker. Deadlines are absolute
    // FPlatformTime seconds. The single-use handle withdraws movement only,
    // returning true when the worker may already have dispatched that lane.
    bool SendInput(ERequestKind Kind, TSharedPtr<FJsonObject> Body, double MovementUntil, double ReleaseUntil,
        FReply Completion, TFunction<bool()>& CancelMovement);
    // Only claims a published part on the current authenticated stream. Caller owns
    // the incremental byte drain and must cancel the response when playback ends.
    TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> PlayVoice(const FString& EventId, int32 Revision, int32 Part);

    // Bound retained command outcomes and recent job observers separately from live requests.
    static constexpr int32 MaxTrackedCommands = 16;

    // Keeps one exact player request in process memory for read-only reconciliation.
    // No encoding or storage I/O. Leave nested request values unchanged after submission.
    // Account changes/sign-out discard it; reconnect retains it.
    bool RetainPendingReceipt(const FString& ReceiptRoute, const FJsonObject& Body, FOpenLegendReceiptHandle& Handle);
    // Reuses the current owner's memory record after a widget/level is recreated.
    bool LoadPendingReceipt(FString& ReceiptRoute, TSharedPtr<FJsonObject>& Body, FOpenLegendReceiptHandle& Handle);
    // Releases only this exact record, even after the view has changed or disconnected.
    static void ClearPendingReceipt(const FOpenLegendReceiptHandle& Handle);

    // Private text may survive widget recreation/reconnect only for this exact private owner.
    // Callers use distinct editor keys and restore their own typed snapshot, then read fresh server
    // state before enabling Save. Retention is memory-only and cleared on real owner/timeline loss.
    const FString& GetPrivateDraftOwner() const { return PrivateDraftOwner; }
    TSharedPtr<FOpenLegendPrivateDraft> LoadPrivateDraft(const FString& Key) const;
    void RetainPrivateDraft(const FString& Key, const FString& Owner, TSharedPtr<FOpenLegendPrivateDraft> Draft);

    FOpenLegendViewChanged OnViewChanged;
    // Available only during the final permitted OnViewChanged callback.
    TConstArrayView<struct FOpenLegendWalkCut> BufferedWalkCuts() const { return WalkCuts; }
    // Stage speech in order before display coalescing. Never start output in this callback.
    FOpenLegendSpeechView OnSpeechView;
    FOpenLegendStatusChanged OnStatusChanged;

private:
    struct FRequest;
    struct FResult;
    struct FObservation;
    enum class EStreamEvent { Accepted, Invalid, AccessChanged };
    using FCompletion = TFunction<void(FResult&&)>;

    bool CanAdmit(ERequestKind Kind) const;
    bool Request(const FString& Route, const TSharedPtr<FJsonObject>& Body, double Timeout,
                 bool bAuthenticated, bool bScoped, FCompletion Completion, ERequestKind Kind = ERequestKind::Baseline,
                 TFunction<bool()>* CancelMovement = nullptr, double MovementUntil = 0., double ReleaseUntil = 0.);
    bool StartObservation(const TSharedRef<FObservation>& Observation);
    bool RetryObservation(const TSharedRef<FObservation>& Observation);
    void PollObservations(double Time);
    void CheckRestart();
    void ReceiveRestart(int32 Code, const TSharedPtr<const FJsonObject>& Reply, bool bReceipt);
    void ScheduleRestartCheck();
    bool Tick(float Delta);
    void ResetConnection();
    void CancelScopedRequests();
    void CancelVoices();
    void ShowStatus(const FText& Text);
    bool Bootstrap();
    void RetryBootstrap();
    void Enter();
    void ReadState();
    void Refresh();
    void OpenEvents(const FJsonObject& InitialState);
    void PumpEvents();
    void EndEvents(int32 Code, bool bIncompatible = false);
    void Publish(TSharedPtr<const FJsonObject> Next, bool bTemporaryLoss = false);
    EStreamEvent StageEvent(const FString& Event, const TArray<uint8>& Text, bool bClosed,
                           TSharedPtr<const FJsonObject>& Current) const;
    void Presence();
    FString CurrentScope() const;

    TUniquePtr<FOpenLegendHttp> Transport;
    TUniquePtr<FOpenLegendDesktopLogin> Login;
    TUniquePtr<FOpenLegendEventReader> EventReader;
    TArray<TUniquePtr<FRequest>> Requests;
    TArray<TSharedRef<FObservation>> DeferredObservations;
    TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> Stream;
    TSharedPtr<const FJsonObject> View;
    TConstArrayView<struct FOpenLegendWalkCut> WalkCuts;
    FOpenLegendReceiptHandle PlayerReceipt;
    TSharedPtr<FOpenLegendRestart> Restart;
    FString PrivateDraftOwner;
    OpenLegend::TWireStringMap<TSharedPtr<FOpenLegendPrivateDraft>> PrivateDrafts;
    FTSTicker::FDelegateHandle TickHandle;
    FText Status;
    FString Origin;
    FString ExpectedWorldId;
    FString ConnectionId;
    FString Cookie;
    FString AccountId;
    FString StreamScope;
    FString CommandStream;
    uint64 CommandSequence = 0;
    FString VoiceStream;
    TWeakPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> VoiceCalls[3];
    uint64 Generation = 0;
    uint64 ScopeGeneration = 0;
    uint64 ViewReset = 0;
    uint64 PresenceSequence = 0;
    double ReconnectAt = 0;
    double EventDeadline = 0;
    double NextPresenceAt = 0;
    double EntryDeadline = 0;
    double WorldLoadDeadline = 0;
    bool bProtocolReady = false;
    bool bPresent = false;
    bool bViewTemporarilyUnavailable = false;
    bool bPresencePending = false;
    bool bControlPending = false;
    bool bTriedControl = false;
    bool bReconnect = false;
    bool bSigningIn = false;
};
