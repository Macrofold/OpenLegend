#include "Net/OpenLegendSession.h"
#include "OpenLegendPreferences.h"
#include "OpenLegendWalkPlayback.h"

#include "Net/OpenLegendDesktopLogin.h"
#include "Net/OpenLegendHttp.h"
#include "Net/OpenLegendWire.h"
#include "Dom/JsonObject.h"
#include "HAL/PlatformTime.h"
#include "Misc/Guid.h"

#define LOCTEXT_NAMESPACE "OpenLegendSession"

struct FOpenLegendPendingReceipt
{
    FString Owner, Timeline, Route;
    TSharedPtr<FJsonObject> Body;
    double CreatedAt = 0;
};

namespace
{
constexpr double EntryTimeout = 15;
constexpr double RequestTimeout = 30;
constexpr double EventStall = 45;
constexpr double RetryDelay = 6;
constexpr double WorldOpeningRetry = 0.35;
constexpr double PresenceInterval = 5;
constexpr int32 ReadSlots = 16;
constexpr int32 WriteSlots = 8;
// Temporary desktop receive-buffer ceiling pending device qualification. This counts
// bytes waiting on this client and is not a limit on resident world state or stream lifetime.
constexpr int32 WorldBuffer = 32 * 1024 * 1024;
constexpr int32 RouteBuffer = 2 * 1024 * 1024;
constexpr int32 BootstrapBuffer = 4096;

const TCHAR* ObservationPath(EOpenLegendRead Observation)
{
    switch (Observation)
    {
    case EOpenLegendRead::Actions: return TEXT("/api/actions");
    case EOpenLegendRead::ActivityHistory: return TEXT("/api/activity-history");
    case EOpenLegendRead::Commitments: return TEXT("/api/commitments");
    case EOpenLegendRead::CommandReceipt: return TEXT("/api/command/receipt");
    case EOpenLegendRead::ChatReceipt: return TEXT("/api/chat/receipt");
    case EOpenLegendRead::ActionAttemptReceipt: return TEXT("/api/action-attempt/receipt");
    case EOpenLegendRead::RestartReceipt: return TEXT("/api/saves/receipt");
    case EOpenLegendRead::Inventory: return TEXT("/api/inventory");
    case EOpenLegendRead::InventoryAccess: return TEXT("/api/inventory/access");
    case EOpenLegendRead::InventoryBindings: return TEXT("/api/inventory/bindings");
    case EOpenLegendRead::InventoryDestinations: return TEXT("/api/inventory/destinations");
    case EOpenLegendRead::InventoryHistory: return TEXT("/api/inventory/history");
    case EOpenLegendRead::NavigationCompare: return TEXT("/api/navigation/compare");
    case EOpenLegendRead::NavigationPlots: return TEXT("/api/navigation/plots");
    case EOpenLegendRead::SpeechPreview: return TEXT("/api/navigation/speech-preview");
    case EOpenLegendRead::KnownPlaces: return TEXT("/api/known-places");
    case EOpenLegendRead::KnownPlace: return TEXT("/api/known-places/inspect");
    case EOpenLegendRead::Memories: return TEXT("/api/memories");
    case EOpenLegendRead::Mind: return TEXT("/api/mind");
    case EOpenLegendRead::MindSubjects: return TEXT("/api/mind/subjects");
    case EOpenLegendRead::Trade: return TEXT("/api/trade");
    case EOpenLegendRead::TradeDisclosures: return TEXT("/api/trade/disclosures");
    case EOpenLegendRead::EventSources: return TEXT("/api/world-events/sources");
    case EOpenLegendRead::Journal: return TEXT("/api/journal");
    case EOpenLegendRead::BoundaryPreview: return TEXT("/api/construction/boundary-preview");
    case EOpenLegendRead::AssemblyPreview: return TEXT("/api/construction/assembly-preview");
    case EOpenLegendRead::HearthPreview: return TEXT("/api/construction/hearth-preview");
    case EOpenLegendRead::State: return TEXT("/api/state");
    case EOpenLegendRead::Allowance: return TEXT("/api/ai/usage");
    case EOpenLegendRead::WorldEvents: return TEXT("/api/world-events");
    case EOpenLegendRead::History: return TEXT("/api/history");
    case EOpenLegendRead::InteractionAvailability: return TEXT("/api/player-interaction/availability");
    case EOpenLegendRead::AiJobs: return TEXT("/api/ai/jobs");
    case EOpenLegendRead::Profile: return TEXT("/api/profile");
    case EOpenLegendRead::VoicePermissions: return TEXT("/api/profile/voice-permissions");
    case EOpenLegendRead::Boundaries: return TEXT("/api/construction/boundaries");
    case EOpenLegendRead::Hearths: return TEXT("/api/construction/hearths");
    case EOpenLegendRead::Assemblies: return TEXT("/api/construction/assemblies");
    }
    return nullptr;
}

double Now()
{
    return FPlatformTime::Seconds();
}

bool IsAccessFailure(int32 Status)
{
    return Status == 401 || Status == 403;
}

bool HasMediaType(const FString& Type, const TCHAR* Expected)
{
    const int32 Length = FCString::Strlen(Expected);
    return Type.StartsWith(Expected, ESearchCase::IgnoreCase) &&
        (Type.Len() == Length || Type[Length] == TEXT(';'));
}

bool ValidOrigin(const FString& Origin)
{
    bool bHttps = Origin.StartsWith(TEXT("https://"), ESearchCase::CaseSensitive);
    FString Host = Origin.Mid(bHttps ? 8 : 7);
#if !UE_BUILD_SHIPPING
    bool bLoopback = Origin.StartsWith(TEXT("http://127.0.0.1:"), ESearchCase::CaseSensitive);
#else
    bool bLoopback = false;
#endif
    if ((!bHttps && !bLoopback) || Host.IsEmpty() || Host.Len() > 255)
    {
        return false;
    }
    for (TCHAR Unit : Host)
    {
        const bool bAsciiAlphanumeric = (Unit >= 'a' && Unit <= 'z') ||
            (Unit >= 'A' && Unit <= 'Z') || (Unit >= '0' && Unit <= '9');
        if (!bAsciiAlphanumeric && Unit != '.' && Unit != '-' && Unit != ':')
        {
            return false;
        }
    }
    return true;
}

const FJsonObject* Child(const FJsonObject& Parent, const TCHAR* Key)
{
    const TSharedPtr<FJsonObject>* Field = nullptr;
    return Parent.TryGetObjectField(Key, Field) ? Field->Get() : nullptr;
}

FString Field(const FJsonObject& Object, const TCHAR* Key)
{
    FString Text;
    Object.TryGetStringField(Key, Text);
    return Text;
}

TSharedPtr<const FJsonObject> JsonResponse(const FOpenLegendHttpCall::FDelivery& Received)
{
    return HasMediaType(Received.Type, TEXT("application/json")) ? OpenLegendWire::ReadObject(Received.Bytes) : nullptr;
}

bool IsStaleScope(const FOpenLegendHttpCall::FDelivery& Received)
{
    if (Received.Status != 403 && Received.Status != 409)
    {
        return false;
    }
    const auto Json = JsonResponse(Received);
    return Json ? Field(*Json, TEXT("code")).Equals(TEXT("stale-scope"), ESearchCase::CaseSensitive)
        : Received.Status == 403;
}

bool Bool(const FJsonObject& Object, const TCHAR* Key)
{
    bool bValue = false;
    return Object.TryGetBoolField(Key, bValue) && bValue;
}

bool ReceiptRouteIsKnown(const FString& Route)
{
    return Route.Equals(ObservationPath(EOpenLegendRead::CommandReceipt), ESearchCase::CaseSensitive) ||
        Route.Equals(ObservationPath(EOpenLegendRead::ChatReceipt), ESearchCase::CaseSensitive) ||
        Route.Equals(ObservationPath(EOpenLegendRead::ActionAttemptReceipt), ESearchCase::CaseSensitive);
}

FString RecoveryScope(const FJsonObject& View, bool bRestart = false)
{
    // Only a scenario restart's separately granted result survives a timeline change.
    const auto* Access = Child(View, bRestart ? TEXT("checkpoint") : TEXT("access"));
    FString Scope = Access ? Field(*Access, bRestart ? TEXT("recoveryScope") : TEXT("commandRecoveryScope")) : FString();
    return OpenLegendWire::IsSessionCookie(Scope) ? MoveTemp(Scope) : FString();
}

bool ValidView(const FJsonObject& Object, const FString& Account, const FString& ExpectedWorld)
{
    uint64 Schema;
    uint64 Revision;
    double Cut;
    const auto* Access = Child(Object, TEXT("access"));
    const TArray<TSharedPtr<FJsonValue>>* Rows = nullptr;
    const FString World = Field(Object, TEXT("worldId"));
    return OpenLegendWire::ReadRevision(Object, TEXT("schemaVersion"), Schema) && Schema == 3 &&
        OpenLegendWire::ReadRevision(Object, TEXT("revision"), Revision) &&
        Object.TryGetNumberField(TEXT("evaluationCut"), Cut) && FMath::IsFinite(Cut) &&
        !World.IsEmpty() && (ExpectedWorld.IsEmpty() || World.Equals(ExpectedWorld, ESearchCase::CaseSensitive)) &&
        !Field(Object, TEXT("saveTimeline")).IsEmpty() &&
        Child(Object, TEXT("player")) && Child(Object, TEXT("clock")) &&
        Object.TryGetArrayField(TEXT("entities"), Rows) && Object.TryGetArrayField(TEXT("events"), Rows) &&
        Access && Field(*Access, TEXT("accountId")).Equals(Account, ESearchCase::CaseSensitive) &&
        !Field(*Access, TEXT("scope")).IsEmpty();
}
}

bool FOpenLegendReceiptHandle::IsExpired() const
{
    constexpr double RetryWindow = 24 * 60 * 60;
    return !Pending || !Pending->Body || Now() - Pending->CreatedAt >= RetryWindow;
}

struct UOpenLegendSession::FResult
{
    int32 Code = 0;
    TSharedPtr<const FJsonObject> Json;
    FString Cookie;
};

struct UOpenLegendSession::FRequest
{
    TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> Call;
    FCompletion Done;
    uint64 ConnectionGeneration = 0;
    uint64 ViewGeneration = 0;
    bool bExpiresWithScope = false;
    ERequestKind Kind = ERequestKind::Baseline;
};

struct UOpenLegendSession::FObservation
{
    FString Route;
    TSharedPtr<FJsonObject> Selection;
    FReply Completion;
    FObservationCurrent Current;
    uint64 Scope = 0;
    double RetryAt = 0;
    ERequestKind Kind = ERequestKind::Optional;
};

UOpenLegendSession::UOpenLegendSession() = default;
// Keep the generated vtable helper out of line where the transport types are complete.
UOpenLegendSession::UOpenLegendSession(FVTableHelper& Helper) : Super(Helper) {}
UOpenLegendSession::~UOpenLegendSession() = default;

void UOpenLegendSession::Initialize(FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    OpenLegendPreferences::Initialize();
    Transport = MakeUnique<FOpenLegendHttp>();
    TickHandle = FTSTicker::GetCoreTicker().AddTicker(FTickerDelegate::CreateUObject(this, &UOpenLegendSession::Tick));
}

void UOpenLegendSession::Deinitialize()
{
    OpenLegendPreferences::Flush();
    FTSTicker::GetCoreTicker().RemoveTicker(TickHandle);
    ResetConnection();
    Transport.Reset();
    Requests.Reset();
    Stream.Reset();
    Super::Deinitialize();
}

void UOpenLegendSession::ShowStatus(const FText& Text)
{
    Status = Text;
    OnStatusChanged.Broadcast(Status);
}

bool UOpenLegendSession::Connect(const FString& ConfiguredOrigin, const FString& ExpectedWorld)
{
    FString Selected = ConfiguredOrigin;
    Selected.RemoveFromEnd(TEXT("/"));
    if (!ValidOrigin(Selected))
    {
        ShowStatus(LOCTEXT("InvalidHost", "This game build has an invalid server address."));
        return false;
    }
    ResetConnection();
    Origin = MoveTemp(Selected);
    ExpectedWorldId = ExpectedWorld;
    ConnectionId = FGuid::NewGuid().ToString(EGuidFormats::Digits);
    bProtocolReady = false;
    Cookie.Reset();
    ShowStatus(LOCTEXT("Connecting", "Connecting…"));
    return Bootstrap();
}

bool UOpenLegendSession::Bootstrap()
{
    if (!Transport || !Transport->IsReady())
    {
        Transport.Reset();
        Transport = MakeUnique<FOpenLegendHttp>();
    }
    const bool bStarted = Request(TEXT("/api/desktop/bootstrap"), nullptr, EntryTimeout, false, false, [this](FResult&& Result)
    {
        const auto Protocol = Result.Json ? Field(*Result.Json, TEXT("protocol")) : FString();
        if (Result.Code == 0 || Result.Code >= 500 || (Result.Code == 200 && Protocol.IsEmpty()))
        {
            RetryBootstrap();
            return;
        }
        if (Result.Code != 200 || !Protocol.Equals(TEXT("openlegend-desktop-1"), ESearchCase::CaseSensitive))
        {
            ShowStatus(LOCTEXT("UpdateRequired", "This server needs a different game build."));
            return;
        }
        bProtocolReady = true;
        // Loopback development uses the existing explicit development sign-in route.
        if (Origin.StartsWith(TEXT("https://")))
        {
            Cookie = OpenLegendCredentials::Load(Origin);
        }
        Enter();
    });
    if (!bStarted)
    {
        RetryBootstrap();
    }
    return bStarted;
}

void UOpenLegendSession::RetryBootstrap()
{
    ReconnectAt = Now() + RetryDelay;
    bReconnect = true;
    ShowStatus(LOCTEXT("WaitingForServer", "Waiting for the game server…"));
}

bool UOpenLegendSession::SignIn(const FString& Invitation)
{
    if (!CanSignIn())
    {
        return false;
    }
    // A sign-out can still finish on the server. Its delayed status no longer
    // belongs to this newer sign-in attempt.
    ++Generation;
#if !UE_BUILD_SHIPPING
    if (Origin.StartsWith(TEXT("http://127.0.0.1:")))
    {
        bSigningIn = Request(TEXT("/auth/login"), nullptr, EntryTimeout, false, false, [this](FResult&& Result)
        {
            bSigningIn = false;
            if (Result.Code == 303 && OpenLegendWire::IsSessionCookie(Result.Cookie))
            {
                Cookie = MoveTemp(Result.Cookie);
                Enter();
            }
            else if (Result.Code == 0 || Result.Code >= 500)
            {
                bProtocolReady = false;
                RetryBootstrap();
            }
            else
            {
                ShowStatus(LOCTEXT("LocalSignInRefused", "The local server could not sign you in."));
            }
        });
        return bSigningIn;
    }
#endif
    Login = MakeUnique<FOpenLegendDesktopLogin>();
    if (!Login->Start(Origin, Invitation))
    {
        Login.Reset();
        ShowStatus(LOCTEXT("SignInUnavailable", "Unable to open sign-in."));
        return false;
    }
    bSigningIn = true;
    ShowStatus(LOCTEXT("SignInBrowser", "Continue sign-in in your browser."));
    return true;
}

void UOpenLegendSession::SignOut()
{
    // A signed-out client can still be waiting for the server's bootstrap.
    if (!bProtocolReady) return;
    ResetConnection();
    OpenLegendCredentials::RemoveOwned(Origin, Cookie);
    bool bDispatched = false;
    if (!Cookie.IsEmpty())
    {
        bDispatched = Request(TEXT("/api/session/logout"), MakeShared<FJsonObject>(), EntryTimeout, true,
            false, [this](FResult&& Result)
            {
                ShowStatus(Result.Code >= 200 && Result.Code < 300 ?
                    LOCTEXT("SignedOut", "Signed out.") :
                    LOCTEXT("LocalSignOutUnconfirmed", "Signed out here. Server sign-out is unconfirmed."));
            }, ERequestKind::Command);
    }
    const bool bHadSession = !Cookie.IsEmpty();
    Cookie.Reset();
    if (!bDispatched)
    {
        ShowStatus(bHadSession ? LOCTEXT("LocalSignOut", "Signed out here. Server sign-out is unconfirmed.") :
            LOCTEXT("NoSession", "Signed out."));
    }
}

void UOpenLegendSession::Disconnect()
{
    ResetConnection();
    Cookie.Reset();
    bProtocolReady = false;
    ShowStatus(LOCTEXT("Disconnected", "Disconnected."));
}

void UOpenLegendSession::ResetConnection()
{
    ++Generation;
    DeferredObservations.Reset();
    PrivateDraftOwner.Reset();
    PrivateDrafts.Reset();
    bSigningIn = false;
    bReconnect = false;
    bControlPending = false;
    bTriedControl = false;
    bPresencePending = false;
    NextPresenceAt = 0;
    EntryDeadline = 0;
    ReconnectAt = 0;
    PresenceSequence = 0;
    AccountId.Reset();
    StreamScope.Reset();
    CancelVoices();
    Login.Reset();
    for (const auto& RequestEntry : Requests)
    {
        RequestEntry->Call->Cancel();
    }
    if (Stream)
    {
        Stream->Cancel();
    }
    if (Transport)
    {
        Transport->Wake();
    }
    EventReader.Reset();
    Publish(nullptr);
}

bool UOpenLegendSession::Request(const FString& Route, const TSharedPtr<FJsonObject>& Body, double Timeout,
    bool bAuthenticated, bool bScoped, FCompletion Completion, ERequestKind Kind,
    TFunction<bool()>* CancelMovement, double MovementUntil, double ReleaseUntil)
{
    if (!Transport || !Transport->IsReady() || Origin.IsEmpty() ||
        !(Route.StartsWith(TEXT("/api/"), ESearchCase::CaseSensitive) || Route == TEXT("/auth/login")) ||
        Route.Contains(TEXT("\r")) || Route.Contains(TEXT("\n")) || Route.Contains(TEXT("\\")) ||
        Route.Contains(TEXT("#")) || Route.Contains(TEXT("..")) ||
        (bAuthenticated && !OpenLegendWire::IsSessionCookie(Cookie)))
    {
        return false;
    }
    FString RequestScope = bScoped ? CurrentScope() : FString();
    if (bScoped && RequestScope.IsEmpty())
    {
        return false;
    }
    const bool bPost = Body.IsValid();
    if (!CanAdmit(Kind)) return false;
    auto Entry = MakeUnique<FRequest>();
    const int32 Limit = Route == TEXT("/api/state") ? WorldBuffer :
        Route == TEXT("/api/desktop/bootstrap") ? BootstrapBuffer : RouteBuffer;
    Entry->Call = MakeShared<FOpenLegendHttpCall, ESPMode::ThreadSafe>(
        Origin + Route, Origin, ConnectionId, bAuthenticated ? Cookie : FString(), MoveTemp(RequestScope),
        Body && !CancelMovement ? OpenLegendWire::WriteObject(*Body) : FString(), bPost, false, Timeout, Limit);
    if (CancelMovement)
    {
        Entry->Call->SetInput(Body, MovementUntil, ReleaseUntil, Kind == ERequestKind::Stop);
        *CancelMovement = [Owner = TWeakObjectPtr<UOpenLegendSession>(this), Pending = Entry->Call.ToWeakPtr()] {
            if (const auto Call = Pending.Pin())
            {
                const bool bDispatched = Call->CancelMovement();
                if (auto* Session = Owner.Get(); Session && Session->Transport) Session->Transport->Wake();
                return bDispatched;
            }
            return true;
        };
    }
    Entry->Done = MoveTemp(Completion);
    Entry->ConnectionGeneration = Generation;
    Entry->ViewGeneration = ScopeGeneration;
    // A fresh state read establishes a scope and sends no old scope header.
    // Its result still belongs to the acquisition attempt that started it.
    Entry->bExpiresWithScope = bScoped || Route == TEXT("/api/state");
    Entry->Kind = Kind;
    Transport->Start(Entry->Call.ToSharedRef());
    Requests.Add(MoveTemp(Entry));
    return true;
}

bool UOpenLegendSession::Send(const FString& Route, TSharedPtr<FJsonObject> Body, FReply Completion)
{
    if (!View || !Body || Route == TEXT("/api/session/logout") || Route == TEXT("/api/input"))
    {
        return false;
    }
    return Request(Route, Body, RequestTimeout, true, true,
        [Completion = MoveTemp(Completion)](FResult&& Result)
        {
            if (Completion)
            {
                Completion(Result.Code, MoveTemp(Result.Json));
            }
        }, ERequestKind::Command);
}

bool UOpenLegendSession::CanRestartScenario() const
{
    const auto* Context = View ? Child(*View, TEXT("checkpoint")) : nullptr;
    return Context && Bool(*Context, TEXT("canRestart"));
}

void UOpenLegendSession::RestartScenario()
{
    if (Restart || !CanRestartScenario()) return;
    const FString Owner = RecoveryScope(*View, true);
    if (Owner.IsEmpty()) return;
    constexpr TCHAR Opening[] = TEXT("scenario-start");
    const FString Id = FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower);
    const auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("id"), Opening);
    Body->SetStringField(TEXT("requestId"), Id);
    Body->SetBoolField(TEXT("keepCurrentModels"), false);

    Restart = MakeShared<FOpenLegendRestart>();
    Restart->Owner = Owner;
    const auto* Access = Child(*View, TEXT("access"));
    Restart->bWasControlling = Access && Bool(*Access, TEXT("controlling"));
    Restart->Receipt = MakeShared<FJsonObject>();
    Restart->Receipt->SetStringField(TEXT("operation"), TEXT("load"));
    Restart->Receipt->SetStringField(TEXT("requestId"), Id);
    Restart->Receipt->SetStringField(TEXT("saveId"), Opening);
    Restart->Receipt->SetStringField(TEXT("timeline"), Field(*View, TEXT("saveTimeline")));
    Restart->Receipt->SetBoolField(TEXT("keepCurrentModels"), false);
    Restart->WaitingSince = Now();
    if (!Send(TEXT("/api/saves/load"), Body,
        [this, Original = Restart](int32 Code, TSharedPtr<const FJsonObject> Result)
        {
            if (Restart == Original) ReceiveRestart(Code, Result, false);
        }))
    {
        Restart->WaitingSince = 0;
        Restart->bFinished = true;
        Restart->Message = LOCTEXT("RestartUnsent", "The restart request could not be sent.");
        return;
    }
    WorldLoadDeadline = Restart->WaitingSince + RequestTimeout;
}

void UOpenLegendSession::DismissRestartResult()
{
    if (Restart && Restart->bFinished) Restart.Reset();
}

void UOpenLegendSession::ScheduleRestartCheck()
{
    Restart->WaitingSince = 0;
    Restart->CheckAt = Now() + Restart->Delay;
    Restart->Delay = FMath::Min(Restart->Delay * 2., 30.);
}

// Session-owned, with one due read or one active read. A lost reply never repeats the write.
void UOpenLegendSession::CheckRestart()
{
    Restart->CheckAt = 0;
    Restart->WaitingSince = Now();
    if (Restart->bNeedsBaseline)
    {
        // Check against a fresh signed view without tearing down a healthy stream.
        if (!ReadGet(EOpenLegendRead::State, FString(),
            [this, Original = Restart](int32 Code, TSharedPtr<const FJsonObject> State)
            {
                if (Restart != Original) return;
                if (IsAccessFailure(Code))
                {
                    ReceiveRestart(Code, State, true);
                    return;
                }
                if (Code == 200 && State)
                {
                    const auto* Access = Child(*State, TEXT("access"));
                    if (!Access || !OpenLegend::SameWireText(Field(*Access, TEXT("scope")), CurrentScope())
                        || !OpenLegend::SameWireText(RecoveryScope(*State, true), Restart->Owner))
                    {
                        Refresh();
                        return;
                    }
                    Restart->bNeedsBaseline = false;
                }
                ScheduleRestartCheck();
            })) ScheduleRestartCheck();
        return;
    }
    if (!Read(EOpenLegendRead::RestartReceipt, Restart->Receipt,
        [this, Original = Restart](int32 Code, TSharedPtr<const FJsonObject> Result)
        {
            if (Restart == Original) ReceiveRestart(Code, Result, true);
        })) ScheduleRestartCheck();
}

void UOpenLegendSession::ReceiveRestart(int32 Code, const TSharedPtr<const FJsonObject>& Reply, bool bReceipt)
{
    Restart->WaitingSince = 0;
    if (IsAccessFailure(Code))
    {
        Restart.Reset();
        WorldLoadDeadline = 0;
        Refresh();
        return;
    }
    const bool bCurrent = Code == 200 && Reply && Bool(*Reply, TEXT("ok"))
        && (!bReceipt || OpenLegend::SameWireText(Field(*Reply, TEXT("scope")), CurrentScope()));
    const FString State = bCurrent && bReceipt ? Field(*Reply, TEXT("status")) : FString();
    const auto* Result = bReceipt
        ? (State == TEXT("resolved") ? Child(*Reply, TEXT("result")) : nullptr)
        : Reply.Get();
    bool bAccepted = false;
    if (Result && Result->TryGetBoolField(TEXT("ok"), bAccepted)
        && (bAccepted ? bCurrent && Field(*Result, TEXT("code")) == TEXT("loaded")
                      : OpenLegendWire::IsDefiniteRestartRefusal(Field(*Result, TEXT("code")))))
    {
        // An early success still needs the new signed view. Publish will check
        // the same receipt there, provided the restart owner still matches.
        if (bAccepted && View && OpenLegend::SameWireText(Field(*View, TEXT("saveTimeline")),
            Field(*Restart->Receipt, TEXT("timeline"))))
        {
            Refresh();
            return;
        }
        Restart->bFinished = true;
        Restart->Message = FText::FromString(Field(*Result, TEXT("message")));
        if (Restart->Message.IsEmpty())
            Restart->Message = bAccepted ? LOCTEXT("RestartDone", "The scenario restarted.")
                : LOCTEXT("RestartRefused", "The server refused this restart.");
        WorldLoadDeadline = 0;
        // Reopening retires control even after a refused installation. Only
        // this resolved receipt gets one attempt to reclaim a vacant seat.
        if (bReceipt && Restart->bWasControlling) AcquireControl(false);
        return;
    }
    // A conflicting lookup can never identify this request. Unlike a refusal
    // of the original write, it says nothing about whether the world changed.
    bool bReceiptOk = false;
    const bool bConflict = bReceipt && Code == 409 && Reply
        && Reply->TryGetBoolField(TEXT("ok"), bReceiptOk) && !bReceiptOk
        && Field(*Reply, TEXT("code")) == TEXT("idempotency-conflict");
    if (bConflict || (State == TEXT("unknown") && Restart->bSawUnknown))
    {
        Restart->bFinished = true;
        WorldLoadDeadline = 0;
        Restart->Message = FText::Format(LOCTEXT("RestartUnknown",
            "The server could not confirm this restart. It may still take effect. Review the world before trying again. Request {0}"),
            FText::FromString(Field(*Restart->Receipt, TEXT("requestId"))));
        return;
    }
    if (State == TEXT("unknown"))
    {
        Restart->bSawUnknown = true;
        Restart->bNeedsBaseline = true;
    }
    if (State == TEXT("pending")) Restart->bSawUnknown = false;
    Restart->Message = State == TEXT("pending") || (!bReceipt && Code == 202 && Reply && Field(*Reply, TEXT("code")) == TEXT("pending"))
        ? LOCTEXT("RestartPending", "The server is preparing the restart.")
        : LOCTEXT("RestartChecking", "The restart is unconfirmed. The game will check automatically.");
    if (bReceipt && !Restart->bNeedsBaseline) ScheduleRestartCheck();
    else Restart->CheckAt = Now();
}

bool UOpenLegendSession::ReadGet(EOpenLegendRead Read, const FString& Query, FReply Completion, FObservationCurrent Current)
{
    const auto* Route = ObservationPath(Read);
    if (!Route || Read < EOpenLegendRead::State || (!Query.IsEmpty() && !Query.StartsWith(TEXT("?")))) return false;
    auto Observation = MakeShared<FObservation>();
    Observation->Route = FString(Route) + Query;
    Observation->Completion = MoveTemp(Completion);
    Observation->Current = MoveTemp(Current);
    Observation->Scope = ScopeGeneration;
    if (Read == EOpenLegendRead::State) Observation->Kind = ERequestKind::Baseline;
    return StartObservation(Observation) || RetryObservation(Observation);
}

bool UOpenLegendSession::Read(EOpenLegendRead Read, TSharedPtr<FJsonObject> Selection, FReply Completion,
    FObservationCurrent Current)
{
    const auto* Route = ObservationPath(Read);
    if (!Route || Read >= EOpenLegendRead::State || !Selection) return false;
    auto Observation = MakeShared<FObservation>();
    Observation->Route = Route;
    if (ReceiptRouteIsKnown(Observation->Route)) Observation->Kind = ERequestKind::Receipt;
    Observation->Selection = MoveTemp(Selection);
    Observation->Completion = MoveTemp(Completion);
    Observation->Current = MoveTemp(Current);
    Observation->Scope = ScopeGeneration;
    return StartObservation(Observation) || RetryObservation(Observation);
}

bool UOpenLegendSession::StartObservation(const TSharedRef<FObservation>& Observation)
{
    return View && Observation->Scope == ScopeGeneration
        && (!Observation->Current || Observation->Current())
        && Request(Observation->Route, Observation->Selection, EntryTimeout, true, true,
            [this, Observation](FResult&& Result)
            {
                if (Observation->Current && !Observation->Current()) return;
                const bool bSuccessStatus = Result.Code >= 200 && Result.Code < 300;
                bool bValid = Result.Json.IsValid();
                if (bValid && bSuccessStatus)
                {
                    if (Observation->Kind == ERequestKind::Baseline) bValid = ValidView(*Result.Json, AccountId, ExpectedWorldId);
                    else if (Observation->Selection)
                    {
                        bool bOk = false;
                        bValid = Result.Json->TryGetBoolField(TEXT("ok"), bOk);
                    }
                }
                if (Result.Code == 0 || Result.Code == 429 || Result.Code >= 500 || (bSuccessStatus && !bValid))
                {
                    if (RetryObservation(Observation)) return;
                    UE_LOG(LogTemp, Verbose, TEXT("Open Legend read unavailable (%d, baseline=%d)"),
                        Result.Code, Observation->Kind == ERequestKind::Baseline);
                    if (bSuccessStatus) Result.Code = 0;
                    Result.Json.Reset();
                }
                if (Observation->Completion) Observation->Completion(Result.Code, MoveTemp(Result.Json));
            }, Observation->Kind);
}

bool UOpenLegendSession::RetryObservation(const TSharedRef<FObservation>& Observation)
{
    if (!View || Observation->Scope != ScopeGeneration || !Observation->Current || !Observation->Current()
        || Observation->RetryAt != 0 || DeferredObservations.Num() >= ReadSlots - 1)
        return false;
    Observation->RetryAt = Now() + 1.5;
    DeferredObservations.Add(Observation);
    return true;
}

void UOpenLegendSession::PollObservations(double Time)
{
    if (Restart && Restart->CheckAt > 0 && Time >= Restart->CheckAt && View) CheckRestart();
    for (int32 Index = DeferredObservations.Num() - 1; Index >= 0; --Index)
    {
        const auto Observation = DeferredObservations[Index];
        if (!View || Observation->Scope != ScopeGeneration || !Observation->Current())
            DeferredObservations.RemoveAtSwap(Index, 1, EAllowShrinking::No);
        else if (Time >= Observation->RetryAt)
        {
            DeferredObservations.RemoveAtSwap(Index, 1, EAllowShrinking::No);
            if (!StartObservation(Observation) && Observation->Completion)
                Observation->Completion(0, nullptr);
        }
    }
}

FString UOpenLegendSession::NewCommandId()
{
    constexpr uint64 MaxSafeInteger = 9007199254740991ULL;
    if (!HasCommandStream() || CommandSequence >= MaxSafeInteger) return FString();
    return CommandStream + FString::Printf(TEXT(".%llu"), static_cast<unsigned long long>(++CommandSequence));
}

bool UOpenLegendSession::CanAdmit(ERequestKind Kind) const
{
    // IO08 transport pressure. A cancellation remains charged until Take sees
    // completion after the worker has removed its handle. No independent pools.
    int32 Baselines = 0, Receipts = 0, Optional = 0, Commands = 0, Regular = 0, Stops = 0, Turns = 0, Renewals = 0;
    for (const auto& Entry : Requests)
    {
        switch (Entry->Kind)
        {
        case ERequestKind::Baseline: ++Baselines; break;
        case ERequestKind::Receipt: ++Receipts; break;
        case ERequestKind::Optional: ++Optional; break;
        case ERequestKind::Command: ++Commands; break;
        case ERequestKind::Destination: ++Regular; break;
        case ERequestKind::Direction: ++Regular; ++Turns; break;
        case ERequestKind::Renewal: ++Regular; ++Renewals; break;
        case ERequestKind::Stop: ++Stops; break;
        }
    }
    // IO08 C experiment. Even with stalled panel and Restart reads, leave
    // room for a fresh state and the player's one outstanding result lookup.
    if (Kind == ERequestKind::Baseline) return Baselines + FMath::Max(1, Receipts) + Optional < ReadSlots;
    if (Kind == ERequestKind::Receipt) return FMath::Max(1, Baselines) + Receipts + Optional < ReadSlots;
    if (Kind == ERequestKind::Optional) return FMath::Max(1, Baselines) + FMath::Max(1, Receipts) + Optional < ReadSlots;
    if (Kind == ERequestKind::Stop) return !Stops;
    if (Commands + Regular >= WriteSlots - 1) return false;
    if (Kind == ERequestKind::Command) return Commands < WriteSlots - 2;
    if (Regular >= 4) return false;
    if (Kind == ERequestKind::Direction) return Turns < 2;
    if (Kind == ERequestKind::Renewal) return Renewals < MaxInputRenewals;
    return true;
}

bool UOpenLegendSession::CanSendInput(ERequestKind Kind) const
{
    return View && Kind >= ERequestKind::Destination && CanAdmit(Kind);
}

bool UOpenLegendSession::SendInput(ERequestKind Kind, TSharedPtr<FJsonObject> Body, double MovementUntil,
    double ReleaseUntil, FReply Completion, TFunction<bool()>& CancelMovement)
{
    if (!View || !Body || Kind < ERequestKind::Destination) return false;
    return Request(TEXT("/api/input"), Body, InputTimeout, true, true,
        [Completion = MoveTemp(Completion)](FResult&& Result) {
            if (Completion) Completion(Result.Code, MoveTemp(Result.Json));
        }, Kind, &CancelMovement, MovementUntil, ReleaseUntil);
}

bool UOpenLegendSession::RetainPendingReceipt(
    const FString& Route, const FJsonObject& Body, FOpenLegendReceiptHandle& Handle)
{
    if (!View || !ReceiptRouteIsKnown(Route)) return false;
    FString Owner = RecoveryScope(*View);
    if (Owner.IsEmpty()) return false;
    auto& Slot = PlayerReceipt;
    // A widget cannot overwrite an unresolved request owned by the same scope.
    if (Slot.Pending && Slot.Pending->Body && Slot.Pending->Owner.Equals(Owner, ESearchCase::CaseSensitive)
        && Slot.Pending->Timeline.Equals(Field(*View, TEXT("saveTimeline")), ESearchCase::CaseSensitive)
        && !Slot.IsExpired()) return false;
    ClearPendingReceipt(Slot);
    Slot.Pending = MakeShared<FOpenLegendPendingReceipt>();
    Slot.Pending->Owner = MoveTemp(Owner);
    Slot.Pending->Timeline = Field(*View, TEXT("saveTimeline"));
    Slot.Pending->Route = Route;
    Slot.Pending->Body = MakeShared<FJsonObject>(Body);
    Slot.Pending->CreatedAt = Now();
    Handle = Slot;
    return true;
}

bool UOpenLegendSession::LoadPendingReceipt(
    FString& Route, TSharedPtr<FJsonObject>& Body, FOpenLegendReceiptHandle& Handle)
{
    const auto& Pending = PlayerReceipt.Pending;
    if (!Pending || !Pending->Body || !View) return false;
    if (PlayerReceipt.IsExpired()
        || !Pending->Owner.Equals(RecoveryScope(*View), ESearchCase::CaseSensitive)
        || !Pending->Timeline.Equals(Field(*View, TEXT("saveTimeline")), ESearchCase::CaseSensitive))
    {
        ClearPendingReceipt(PlayerReceipt);
        return false;
    }
    Route = Pending->Route;
    Body = Pending->Body;
    Handle = PlayerReceipt;
    return true;
}

void UOpenLegendSession::ClearPendingReceipt(const FOpenLegendReceiptHandle& Handle)
{
    if (Handle.Pending) Handle.Pending->Body.Reset();
}

FString UOpenLegendSession::CurrentScope() const
{
    if (View)
    {
        if (const auto* Access = Child(*View, TEXT("access")))
        {
            return Field(*Access, TEXT("scope"));
        }
    }
    return StreamScope;
}

void UOpenLegendSession::Enter()
{
    if (Cookie.IsEmpty())
    {
        ShowStatus(FText::GetEmpty());
        return;
    }
    ShowStatus(LOCTEXT("Entering", "Joining your world…"));
    if (!Request(TEXT("/api/session"), nullptr, EntryTimeout, true, false, [this](FResult&& Result)
    {
        if (Result.Code == 401)
        {
            OpenLegendCredentials::RemoveOwned(Origin, Cookie);
            Cookie.Reset();
            ShowStatus(LOCTEXT("SessionExpired", "Sign in again to play."));
            return;
        }
        AccountId = Result.Json ? Field(*Result.Json, TEXT("accountId")) : FString();
        if (Result.Code != 200 || AccountId.IsEmpty())
        {
            uint64 Schema = 0;
            const bool bIncompatible = Result.Code == 200 && Result.Json
                && OpenLegendWire::ReadRevision(*Result.Json, TEXT("schemaVersion"), Schema) && Schema != 3;
            EndEvents(Result.Code, bIncompatible);
            return;
        }
        ReadState();
    }))
    {
        EndEvents(0);
    }
}

void UOpenLegendSession::ReadState()
{
    if (EntryDeadline <= Now())
    {
        EntryDeadline = Now() + EntryTimeout;
    }
    if (!Request(TEXT("/api/state"), nullptr, FMath::Max(0.001, EntryDeadline - Now()), true, false,
        [this](FResult&& Result)
    {
        if (Result.Code == 503 && EntryDeadline - Now() > WorldOpeningRetry)
        {
            bReconnect = true;
            ReconnectAt = Now() + WorldOpeningRetry;
            return;
        }
        EntryDeadline = 0;
        if (Result.Code != 200 || !Result.Json || !ValidView(*Result.Json, AccountId, ExpectedWorldId))
        {
            EndEvents(Result.Code, Result.Code == 200);
            return;
        }
        const auto* Access = Child(*Result.Json, TEXT("access"));
        StreamScope = Field(*Access, TEXT("scope"));
        uint64 ControlGeneration = 0;
        // Retaining an existing seat also completes entry. A later real disconnect
        // must not turn this foreground check into a second automatic acquisition.
        bTriedControl = bTriedControl || Bool(*Access, TEXT("controlling"));
        if (!bTriedControl && bPresent &&
            !Bool(*Access, TEXT("controlledElsewhere")) &&
            OpenLegendWire::ReadRevision(*Access, TEXT("controlGeneration"), ControlGeneration))
        {
            bTriedControl = true;
            auto Body = MakeShared<FJsonObject>();
            Body->SetStringField(TEXT("id"), FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower));
            Body->SetStringField(TEXT("operation"), TEXT("acquire"));
            Body->SetNumberField(TEXT("expectedGeneration"), static_cast<double>(ControlGeneration));
            if (Request(TEXT("/api/embodiment"), Body, EntryTimeout, true, true, [this](FResult&&)
            {
                ReadState();
            }, ERequestKind::Command))
            {
                return;
            }
        }
        OpenEvents(*Result.Json);
    }))
    {
        EndEvents(0);
    }
}

void UOpenLegendSession::AcquireControl(bool bReplace)
{
    const auto* Access = View ? Child(*View, TEXT("access")) : nullptr;
    uint64 ControlGeneration;
    if (!bPresent || bControlPending || !Access || Bool(*Access, TEXT("controlling")) ||
        (!bReplace && Bool(*Access, TEXT("controlledElsewhere"))) ||
        !OpenLegendWire::ReadRevision(*Access, TEXT("controlGeneration"), ControlGeneration))
    {
        return;
    }
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("id"), FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower));
    Body->SetNumberField(TEXT("expectedGeneration"), static_cast<double>(ControlGeneration));
    Body->SetStringField(TEXT("operation"), bReplace ? TEXT("replace") : TEXT("acquire"));
    bControlPending = Request(TEXT("/api/embodiment"), Body, EntryTimeout, true, true, [this](FResult&&)
    {
        bTriedControl = true;
        Refresh();
    }, ERequestKind::Command);
}

void UOpenLegendSession::CancelVoices()
{
    VoiceStream.Reset();
    for (auto& Slot : VoiceCalls)
        if (const auto Call = Slot.Pin()) Call->Cancel();
}

TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> UOpenLegendSession::PlayVoice(
    const FString& EventId, int32 Revision, int32 Part)
{
    const auto* Access = View ? Child(*View, TEXT("access")) : nullptr;
    if (!Access || !Bool(*Access, TEXT("controlling")) || !Stream || !bPresent ||
        VoiceStream.IsEmpty() || StreamScope.IsEmpty() ||
        !Transport || !Transport->IsReady() || !OpenLegendWire::IsSessionCookie(Cookie)) return nullptr;
    // Curl retains the request through asynchronous cancellation, so a cancelled
    // slot is still occupied until both the transport and player release it.
    for (auto& Slot : VoiceCalls)
    {
        if (Slot.IsValid()) continue;
        FJsonObject Claim;
        Claim.SetStringField(TEXT("stream"), VoiceStream);
        Claim.SetStringField(TEXT("eventId"), EventId);
        Claim.SetNumberField(TEXT("revision"), Revision);
        Claim.SetNumberField(TEXT("part"), Part);
        auto Call = MakeShared<FOpenLegendHttpCall, ESPMode::ThreadSafe>(
            Origin + TEXT("/api/voice/play"), Origin, ConnectionId, Cookie, StreamScope,
            OpenLegendWire::WriteObject(Claim), true, false, 600., 64 * 1024, true);
        Slot = Call;
        Transport->Start(Call);
        return Call;
    }
    return nullptr;
}

void UOpenLegendSession::CancelScopedRequests()
{
    CancelVoices();
    ++ScopeGeneration;
    DeferredObservations.Reset();
    for (const auto& Entry : Requests)
    {
        if (Entry->bExpiresWithScope)
        {
            Entry->Call->Cancel();
        }
    }
    if (Stream)
    {
        Stream->Cancel();
    }
    Transport->Wake();
}

void UOpenLegendSession::Refresh()
{
    CancelScopedRequests();
    StreamScope.Reset();
    bPresencePending = false;
    bControlPending = false;
    EventReader.Reset();
    bReconnect = true;
    ReconnectAt = Now();
    Publish(nullptr, true);
}

void UOpenLegendSession::OpenEvents(const FJsonObject& InitialState)
{
    uint64 Revision;
    if (Stream || StreamScope.IsEmpty() || !OpenLegendWire::ReadRevision(InitialState, TEXT("revision"), Revision))
    {
        EndEvents(0, true);
        return;
    }
    EventReader = MakeUnique<FOpenLegendEventReader>();
    EventDeadline = Now() + EntryTimeout;
    const FString Route = FString::Printf(TEXT("/api/events?client=%s&scope=%s&revision=%llu"),
        *ConnectionId, *OpenLegendWire::UrlEncode(StreamScope), static_cast<unsigned long long>(Revision));
    Stream = MakeShared<FOpenLegendHttpCall, ESPMode::ThreadSafe>(
        Origin + Route, Origin, ConnectionId, Cookie, StreamScope, FString(), false, true, 0.0, WorldBuffer);
    Transport->Start(Stream.ToSharedRef());
}

void UOpenLegendSession::EndEvents(int32 Code, bool bIncompatible)
{
    CancelScopedRequests();
    EventReader.Reset();
    StreamScope.Reset();
    bPresencePending = false;
    bControlPending = false;
    bReconnect = bProtocolReady && !Cookie.IsEmpty() && !IsAccessFailure(Code) && Code != 204 && !bIncompatible;
    ReconnectAt = Now() + RetryDelay;
    if (Code == 401)
    {
        OpenLegendCredentials::RemoveOwned(Origin, Cookie);
        Cookie.Reset();
        ShowStatus(LOCTEXT("Expired", "Sign in again to play."));
    }
    else if (Code == 403)
    {
        ShowStatus(LOCTEXT("GrantRequired", "This account has no access to play here."));
    }
    else if (bIncompatible)
    {
        ShowStatus(LOCTEXT("BadState", "This game build could not read the current world."));
    }
    else if (Code == 204)
    {
        ShowStatus(LOCTEXT("PlayUnavailable", "This world closed the connection."));
    }
    else
    {
        if (bReconnect && Now() < WorldLoadDeadline)
        {
            ReconnectAt = Now() + WorldOpeningRetry;
            ShowStatus(LOCTEXT("RestartConnection", "Reconnecting after your restart request…"));
        }
        else
        {
            ShowStatus(LOCTEXT("Reconnecting", "Connection interrupted. Reconnecting…"));
        }
    }
    Publish(nullptr, bReconnect);
}

void UOpenLegendSession::Publish(TSharedPtr<const FJsonObject> Next, bool bTemporaryLoss)
{
    const FString NextStream = Next ? Field(*Next, TEXT("commandStream")) : FString();
    if ((Next || !bTemporaryLoss) && !OpenLegend::SameWireText(CommandStream, NextStream))
    {
        CommandStream = NextStream;
        CommandSequence = 0;
    }
    const bool bDiscardSuspendedView = bViewTemporarilyUnavailable && !bTemporaryLoss;
    bViewTemporarilyUnavailable = bTemporaryLoss;
    // Ordinary position publications share the same access object. Only an owner transition
    // needs to inspect private-draft identity; a temporary transport gap retains hidden drafts.
    const auto* NextAccess = Next ? Child(*Next, TEXT("access")) : nullptr;
    const auto* BeforeAccess = View ? Child(*View, TEXT("access")) : nullptr;
    if (Next && (!View || NextAccess != BeforeAccess
        || Next->TryGetField(TEXT("saveTimeline")) != View->TryGetField(TEXT("saveTimeline"))
        || Next->TryGetField(TEXT("historyEpoch")) != View->TryGetField(TEXT("historyEpoch"))
        || Next->TryGetField(TEXT("worldId")) != View->TryGetField(TEXT("worldId"))))
    {
        const FString Scope = NextAccess ? Field(*NextAccess, TEXT("privateDraftScope")) : FString();
        const auto* Player = Child(*Next, TEXT("player"));
        const FString Owner = Scope.IsEmpty() ? FString() : Origin + TEXT("\n") + Scope + TEXT("\n")
            + Field(*Next, TEXT("worldId")) + TEXT("\n") + Field(*Next, TEXT("saveTimeline")) + TEXT("\n")
            + Field(*Next, TEXT("historyEpoch")) + TEXT("\n") + (Player ? Field(*Player, TEXT("id")) : FString());
        if (!OpenLegend::SameWireText(Owner, PrivateDraftOwner)) PrivateDrafts.Reset();
        PrivateDraftOwner = Owner;
    }
    if (!Next && !bTemporaryLoss)
    {
        PrivateDraftOwner.Reset();
        PrivateDrafts.Reset();
        ClearPendingReceipt(PlayerReceipt);
        PlayerReceipt = {};
        Restart.Reset();
        WorldLoadDeadline = 0;
    }
    if (Restart && Next && (!View || NextAccess != BeforeAccess
        || Child(*Next, TEXT("checkpoint")) != Child(*View, TEXT("checkpoint"))))
    {
        const auto* Context = Child(*Next, TEXT("checkpoint"));
        if (!Context || !Bool(*Context, TEXT("canRestart"))
            || !OpenLegend::SameWireText(Restart->Owner, RecoveryScope(*Next, true)))
        {
            Restart.Reset();
            WorldLoadDeadline = 0;
        }
        else if (!View && !Restart->bFinished)
        {
            // The previous connection cancelled its in-flight callback. This signed
            // baseline also satisfies the refresh needed between two unknown results.
            Restart->WaitingSince = 0;
            Restart->Delay = 1.5;
            Restart->CheckAt = Now() + (Restart->bSawUnknown ? Restart->Delay : 0.);
            Restart->bNeedsBaseline = false;
        }
    }
    // A failed initial SSE batch may already have staged speech. Discard it
    // even if there was never a complete renderable view to withdraw.
    if (!Next) OnSpeechView.Broadcast(nullptr);
    if (Next || View || bDiscardSuspendedView)
    {
        View = MoveTemp(Next);
        OnViewChanged.Broadcast();
    }
}

TSharedPtr<FOpenLegendPrivateDraft> UOpenLegendSession::LoadPrivateDraft(const FString& Key) const
{
    const auto* Draft = View && !PrivateDraftOwner.IsEmpty() ? PrivateDrafts.Find(Key) : nullptr;
    return Draft ? *Draft : nullptr;
}

void UOpenLegendSession::RetainPrivateDraft(const FString& Key, const FString& Owner, TSharedPtr<FOpenLegendPrivateDraft> Draft)
{
    if (Owner.IsEmpty() || !OpenLegend::SameWireText(Owner, PrivateDraftOwner)) return;
    if (Draft) PrivateDrafts.Add(Key, MoveTemp(Draft));
    else PrivateDrafts.Remove(Key);
}

UOpenLegendSession::EStreamEvent UOpenLegendSession::StageEvent(
    const FString& Event, const TArray<uint8>& Text, bool bClosed, TSharedPtr<const FJsonObject>& Current) const
{
    if (Event.Equals(TEXT("access-changed"), ESearchCase::CaseSensitive))
    {
        return EStreamEvent::AccessChanged;
    }
    if (bClosed || (Text.IsEmpty() && Event.IsEmpty()))
    {
        return EStreamEvent::Accepted;
    }
    TSharedPtr<const FJsonObject> Json = OpenLegendWire::ReadObject(Text);
    if (!Json)
    {
        return EStreamEvent::Invalid;
    }
    TSharedPtr<const FJsonObject> Next;
    if (Event.Equals(TEXT("reset"), ESearchCase::CaseSensitive))
    {
        if (!ValidView(*Json, AccountId, ExpectedWorldId))
        {
            return EStreamEvent::Invalid;
        }
        if (!Field(*Child(*Json, TEXT("access")), TEXT("scope")).Equals(StreamScope, ESearchCase::CaseSensitive)
            || (Current && !Field(*Current, TEXT("saveTimeline")).Equals(
                Field(*Json, TEXT("saveTimeline")), ESearchCase::CaseSensitive)))
        {
            return EStreamEvent::AccessChanged;
        }
        if (Current)
        {
            uint64 Before = 0;
            uint64 After = 0;
            OpenLegendWire::ReadRevision(*Current, TEXT("revision"), Before);
            OpenLegendWire::ReadRevision(*Json, TEXT("revision"), After);
            if (After < Before)
            {
                return EStreamEvent::Invalid;
            }
        }
        Next = MoveTemp(Json);
    }
    else if (Event.Equals(TEXT("patch"), ESearchCase::CaseSensitive) && Current)
    {
        Next = OpenLegendWire::Apply(*Current, *Json);
    }
    if (!Next)
    {
        return EStreamEvent::Invalid;
    }
    Current = MoveTemp(Next);
    return EStreamEvent::Accepted;
}

void UOpenLegendSession::SetPresent(bool bNowPresent)
{
    if (bPresent == bNowPresent)
    {
        return;
    }
    bPresent = bNowPresent;
    NextPresenceAt = 0;
    if (bNowPresent && bProtocolReady && !Cookie.IsEmpty() && !AccountId.IsEmpty())
    {
        // Drain withdrawals, stale scoped replies and expired heartbeats before
        // foreground input. Switching windows leaves a healthy stream intact.
        Tick(0.f);
        AcquireControl(false);
    }
    else
    {
        Presence();
    }
}

void UOpenLegendSession::Presence()
{
    const auto* Access = View ? Child(*View, TEXT("access")) : nullptr;
    if (bPresencePending || Now() < NextPresenceAt || !Access || !Bool(*Access, TEXT("controlling")))
    {
        return;
    }
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("clientId"), ConnectionId);
    Body->SetBoolField(TEXT("visible"), bPresent);
    Body->SetNumberField(TEXT("sequence"), static_cast<double>(++PresenceSequence));
    bPresencePending = Request(TEXT("/api/presence"), Body, PresenceInterval, true, true, [this](FResult&&)
    {
        bPresencePending = false;
    }, ERequestKind::Command);
    NextPresenceAt = Now() + PresenceInterval;
}

void UOpenLegendSession::PumpEvents()
{
    if (!Stream)
    {
        return;
    }
    auto Received = Stream->Take();
    if (Received.bDone)
    {
        Stream.Reset();
    }
    if (!EventReader)
    {
        return;
    }
    if (Received.Status >= 300 || Received.Status == 204)
    {
        if (Received.bDone)
        {
            // Scope may change between the state read and opening this stream.
            // Reacquire at the normal reconnect cadence instead of refusing entry.
            EndEvents(IsStaleScope(Received) ? 0 : Received.Status);
        }
        else if (Now() >= EventDeadline)
        {
            EndEvents(0);
        }
        return;
    }
    if (Received.Bytes.IsEmpty())
    {
        if (Received.bDone || Now() >= EventDeadline)
        {
            EndEvents(0);
        }
        return;
    }
    // Curl keeps receiving heartbeats when the game thread is suspended. Judge
    // buffered data by when it reached the socket, not by the last foreground tick.
    if (Now() >= Received.EventBytesReceivedAt + EventStall)
    {
        EndEvents(0);
        return;
    }
    if (!Received.VoiceStream.IsEmpty()) VoiceStream = MoveTemp(Received.VoiceStream);
    EStreamEvent Outcome = EStreamEvent::Accepted;
    bool bComplete = false;
    auto Next = View;
    constexpr int32 Carry = FOpenLegendWalkPlayback::MaxCarryCorners;
    TArray<FOpenLegendWalkCut, TInlineAllocator<Carry>> Earlier;
    // Rust can send its last permission notice before curl sees EOF.
    // Stage each speech change but publish a renderable view only after the
    // entire ordered chain is valid. Failure discards staged speech too.
    const bool bParsed = Received.Status == 200 && HasMediaType(Received.Type, TEXT("text/event-stream"))
        && EventReader->Append(MoveTemp(Received.Bytes), WorldBuffer,
            [this, &Next, &Outcome, &bComplete, &Earlier, bClosed = Received.bDone](
                const FString& Event, const TArray<uint8>& Text)
            {
                bComplete = true;
                const auto Before = Next;
                Outcome = StageEvent(Event, Text, bClosed, Next);
                if (Before != View && Before != Next)
                {
                    // A later patch can overtake a corner before the frame.
                    // Keep only the same short carry the walk renderer can use.
                    const auto Player = OpenLegend::Object(Before, TEXT("player"));
                    const auto Clock = OpenLegend::Object(Before, TEXT("clock"));
                    const double Ratio = OpenLegend::Bool(Clock, TEXT("paused")) ? 0.
                        : OpenLegend::NumberOr(Clock, TEXT("speed"), 0.) * OpenLegend::NumberOr(Clock, TEXT("baseRatio"), 0.);
                    const auto Route = OpenLegend::Object(Player, TEXT("walkRoute"));
                    FOpenLegendWalkPoint Foot;
                    Foot.Surface = OpenLegend::String(Player, TEXT("supportSurfaceId"));
                    if (Earlier.Num() == Carry || !Route || Ratio <= 0. || Foot.Surface.IsEmpty()
                        || !OpenLegend::Point(OpenLegend::Object(Player, TEXT("position")), Foot.Position))
                    {
                        Earlier.Reset();
                        Earlier.AddDefaulted(); // Discard carry earned before this cut.
                    }
                    else Earlier.Add({Route, MoveTemp(Foot), Ratio});
                }
                if (Outcome == EStreamEvent::Accepted && Before != Next && Next)
                {
                    if (OpenLegend::SameWireText(Event, TEXT("reset"))) ++ViewReset;
                    OnSpeechView.Broadcast(Next);
                }
                return Outcome == EStreamEvent::Accepted;
            });
    if (Outcome == EStreamEvent::AccessChanged)
    {
        // One fresh scoped read. A refusal ends its reconnect.
        Refresh();
    }
    else if (!bParsed || Received.bDone)
    {
        EndEvents(0);
    }
    else if (bComplete && Next)
    {
        EventDeadline = Received.EventBytesReceivedAt + EventStall;
        if (Next != View)
        {
            const bool bFirst = !View;
            TGuardValue<TConstArrayView<FOpenLegendWalkCut>> Buffered(WalkCuts, Earlier);
            Publish(MoveTemp(Next));
            if (bFirst && View)
            {
                ShowStatus(FText::GetEmpty());
                NextPresenceAt = 0;
            }
        }
    }
    else if (Now() >= EventDeadline)
    {
        // Partial bytes alone cannot keep an unresponsive stream alive.
        EndEvents(0);
    }
}

bool UOpenLegendSession::Tick(float)
{
    const auto IsCurrent = [this](const FRequest& Entry)
    {
        return Entry.ConnectionGeneration == Generation
            && (!Entry.bExpiresWithScope || Entry.ViewGeneration == ScopeGeneration);
    };
    // Remove completed network ownership before invoking user code, which may open another request.
    TArray<TPair<TUniquePtr<FRequest>, FOpenLegendHttpCall::FDelivery>> Done;
    int32 Refusal = 0;
    for (int32 I = Requests.Num() - 1; I >= 0; --I)
    {
        auto& Entry = Requests[I];
        auto Received = Entry->Call->Take();
        if (!Received.bDone)
        {
            continue;
        }
        if (Entry->bExpiresWithScope && IsCurrent(*Entry))
        {
            if (Received.Status == 401)
            {
                Refusal = 401;
            }
            else if (Refusal == 0 && IsStaleScope(Received))
            {
                Refusal = Received.Status;
            }
        }
        Done.Emplace(MoveTemp(Entry), MoveTemp(Received));
        Requests.RemoveAtSwap(I, 1, EAllowShrinking::No);
    }
    if (Refusal != 0)
    {
        // A refusal at final disclosure says nothing about a write's outcome.
        // Fence this scope before rendering any queued stream updates or delivering
        // request callbacks. Original receipts remain available to the fresh view.
        EndEvents(Refusal == 401 ? 401 : 0);
    }
    PumpEvents();
    for (auto& Pair : Done)
    {
        const auto& Entry = Pair.Key;
        if (IsCurrent(*Entry))
        {
            auto& Received = Pair.Value;
            FResult Result;
            Result.Code = Received.Status;
            Result.Json = JsonResponse(Received);
            Result.Cookie = MoveTemp(Received.Cookie);
            Entry->Done(MoveTemp(Result));
        }
    }

    PollObservations(Now());
    if (bReconnect && !Stream && Now() >= ReconnectAt)
    {
        bReconnect = false;
        if (!bProtocolReady)
        {
            Bootstrap();
        }
        else if (AccountId.IsEmpty())
        {
            Enter();
        }
        else
        {
            ReadState();
        }
    }
    if (Login)
    {
        FString Code;
        switch (Login->Poll(Code))
        {
        case FOpenLegendDesktopLogin::EResult::Expired:
            Login.Reset();
            bSigningIn = false;
            ShowStatus(LOCTEXT("LoginExpired", "Sign-in expired. Try again."));
            break;
        case FOpenLegendDesktopLogin::EResult::Ready:
        {
            auto Body = MakeShared<FJsonObject>();
            Body->SetStringField(TEXT("code"), Code);
            Body->SetStringField(TEXT("state"), Login->GetState());
            Body->SetStringField(TEXT("verifier"), Login->GetVerifier());
            Body->SetStringField(TEXT("redirectUri"), Login->GetRedirectUri());
            Login.Reset();
            bSigningIn = Request(TEXT("/api/session/desktop/exchange"), Body, EntryTimeout, false, false,
                [this](FResult&& Result)
            {
                bSigningIn = false;
                if (Result.Code != 200 || !Result.Json || !Bool(*Result.Json, TEXT("ok")) ||
                    !OpenLegendWire::IsSessionCookie(Result.Cookie))
                {
                    ShowStatus(LOCTEXT("SignInFailed", "Sign-in could not finish. Try again."));
                    return;
                }
                Cookie = MoveTemp(Result.Cookie);
                if (!OpenLegendCredentials::Save(Origin, Cookie))
                {
                    ShowStatus(LOCTEXT("SessionOnly", "Signed in for this session. Your device could not save sign-in."));
                }
                Enter();
            });
            if (!bSigningIn)
            {
                ShowStatus(LOCTEXT("SignInStartFailed", "Unable to finish sign-in. Try again."));
            }
            break;
        }
        case FOpenLegendDesktopLogin::EResult::Waiting:
            break;
        }
    }
    Presence();
    return true;
}

#undef LOCTEXT_NAMESPACE
