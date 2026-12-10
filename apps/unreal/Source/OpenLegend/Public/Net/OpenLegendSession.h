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

enum class EOpenLegendReceiptGroup { Player, Stop, Trade, TradeEnding, Journal, Checkpoint };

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

    bool Connect(const FString& ConfiguredOrigin, const FString& ExpectedWorld = FString());
    bool SignIn(const FString& Invitation = FString());
    bool NeedsSignIn() const { return Cookie.IsEmpty() && !View; }
    bool CanSignIn() const { return NeedsSignIn() && bProtocolReady && !bSigningIn; }
    void SignOut();
    void Disconnect();
    void AcquireControl(bool bReplace);
    void SetPresent(bool bPresent);
    TSharedPtr<const FJsonObject> GetView() const { return View; }
    const FText& GetStatus() const { return Status; }
    // A draft can be set aside until another view confirms its private owner.
    bool IsViewTemporarilyUnavailable() const { return bViewTemporarilyUnavailable; }

    // Delivery failure after dispatch has status 0, which leaves the remote outcome unknown.
    // Before sending a consequential operation, retain its original recovery identity in its owner.
    bool Send(const FString& Route, TSharedPtr<FJsonObject> Body, FReply Completion = {});
    // Superseding a destination withdraws the older reply, not any movement Rust already accepted.
    bool SendWalk(TSharedPtr<FJsonObject> Body, FReply Completion);
    void WithdrawWalkReply();
    // A checkpoint load deliberately replaces the scoped stream, even if its reply is withdrawn.
    bool LoadWorld(TSharedPtr<FJsonObject> Body, bool bRestart, FReply Completion);
    bool Read(const FString& Route, FReply Completion);

    // Keeps one exact request per group in process memory for read-only reconciliation.
    // No encoding or storage I/O. Leave nested request values unchanged after submission.
    // Account changes/sign-out discard it; reconnect retains it.
    bool RetainPendingReceipt(const FString& ReceiptRoute, const FJsonObject& Body, FOpenLegendReceiptHandle& Handle,
        EOpenLegendReceiptGroup Group = EOpenLegendReceiptGroup::Player);
    // Reuses the current owner's memory record after a widget/level is recreated.
    bool LoadPendingReceipt(FString& ReceiptRoute, TSharedPtr<FJsonObject>& Body, FOpenLegendReceiptHandle& Handle,
        EOpenLegendReceiptGroup Group = EOpenLegendReceiptGroup::Player);
    // Releases only this exact record, even after the view has changed or disconnected.
    static void ClearPendingReceipt(const FOpenLegendReceiptHandle& Handle);

    // Private text may survive widget recreation/reconnect only for this exact private owner.
    // Callers use distinct editor keys and restore their own typed snapshot, then read fresh server
    // state before enabling Save. Retention is memory-only and cleared on real owner/timeline loss.
    const FString& GetPrivateDraftOwner() const { return PrivateDraftOwner; }
    TSharedPtr<FOpenLegendPrivateDraft> LoadPrivateDraft(const FString& Key) const;
    void RetainPrivateDraft(const FString& Key, const FString& Owner, TSharedPtr<FOpenLegendPrivateDraft> Draft);

    FOpenLegendViewChanged OnViewChanged;
    FOpenLegendStatusChanged OnStatusChanged;

private:
    struct FRequest;
    struct FResult;
    enum class EStreamEvent { Accepted, Invalid, AccessChanged };
    using FCompletion = TFunction<void(FResult&&)>;

    bool Request(const FString& Route, const TSharedPtr<FJsonObject>& Body, double Timeout,
                 bool bAuthenticated, bool bScoped, FCompletion Completion, bool bWalk = false);
    bool Tick(float Delta);
    void ResetConnection();
    void CancelScopedRequests();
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
    TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> Stream;
    TSharedPtr<const FJsonObject> View;
    TMap<EOpenLegendReceiptGroup, FOpenLegendReceiptHandle> PendingReceipts;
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
    FString LoadingFromTimeline;
    uint64 Generation = 0;
    uint64 ScopeGeneration = 0;
    uint64 PresenceSequence = 0;
    double ReconnectAt = 0;
    double EventDeadline = 0;
    double NextPresenceAt = 0;
    double EntryDeadline = 0;
    double WorldLoadDeadline = 0;
    FText WorldLoadStatus;
    bool bProtocolReady = false;
    bool bPresent = false;
    bool bViewTemporarilyUnavailable = false;
    bool bPresencePending = false;
    bool bControlPending = false;
    bool bTriedControl = false;
    bool bReconnect = false;
    bool bSigningIn = false;
};
