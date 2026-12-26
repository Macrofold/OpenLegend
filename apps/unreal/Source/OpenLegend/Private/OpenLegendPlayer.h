#pragma once

#include "GameFramework/PlayerController.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendAttack.h"
#include "OpenLegendMenuPage.h"
#include "OpenLegendOwnWork.h"
#include "OpenLegendSteering.h"
#include "OpenLegendVoices.h"
#include "Styling/SlateBrush.h"
#include "TimerManager.h"
#include "OpenLegendPlayer.generated.h"

class IMenu;
class ACameraActor;
class AOpenLegendScene;
class SBox;
class SButton;
class SScrollBox;
template<typename ItemType> class SListView;
class SMultiLineEditableTextBox;
class SInputKeySelector;
struct FInputChord;
struct FOpenLegendQuickActionSearch;
class SVerticalBox;
class SWidget;
class UInputAction;
class UInputMappingContext;
class ULineBatchComponent;
struct FCollisionQueryParams;
struct FInputActionInstance;
namespace OpenLegend
{
class SMenuReadRegion;
#if !UE_BUILD_SHIPPING
class FOpenLegendShowcase;
#endif
}

UCLASS()
class AOpenLegendPlayer final : public APlayerController
{
    GENERATED_BODY()

public:
    AOpenLegendPlayer();

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void SetupInputComponent() override;
    virtual void PlayerTick(float DeltaSeconds) override;
    virtual void FlushPressedKeys() override;
    virtual bool InputKey(const FInputKeyEventArgs& Params) override;

private:
    enum class ECamera : uint8 { Follow, Elevated, Shoulder };
    UPROPERTY()
    TObjectPtr<ACameraActor> ViewCamera;
    UPROPERTY()
    TObjectPtr<AOpenLegendScene> Scene;
    UPROPERTY(Transient)
    TObjectPtr<ULineBatchComponent> WalkMarker;
    int64 WalkMarkerIntent = 0;
    UPROPERTY(Transient)
    TObjectPtr<ULineBatchComponent> AimGuide;
    UPROPERTY()
    TObjectPtr<UInputMappingContext> Mapping;
    UPROPERTY()
    TObjectPtr<UInputAction> CameraCycle;
    FKey CameraCycleKey;
    TSharedPtr<SInputKeySelector> CameraBinding;
    TSharedPtr<SWidget> Hud, QuickSlots, SettingsPanel, ActionNotices;
    struct FAllowanceScope
    {
        FString World, Timeline, Actor, Access;
        double Control = -1., Limit = 0.;
        bool bConfigured = false;
        bool operator==(const FAllowanceScope& Other) const
        {
            return OpenLegend::SameWireText(World, Other.World) && OpenLegend::SameWireText(Timeline, Other.Timeline)
                && OpenLegend::SameWireText(Actor, Other.Actor) && OpenLegend::SameWireText(Access, Other.Access)
                && Control == Other.Control && Limit == Other.Limit && bConfigured == Other.bConfigured;
        }
    };
    FAllowanceScope AllowanceScope;
    FString AllowanceText, AllowanceError;
    TOptional<float> AllowanceFraction;
    uint64 AllowanceRequest = 0;
    double AllowanceStarted = 0.;
    void UpdateAllowanceScope(const OpenLegend::FObject& View);
    void ReadAllowance();
    FText Opportunities;
    TSharedPtr<const FJsonValue> MilestoneRows;
    UPROPERTY(Transient)
    FSlateBrush MenuSeal;
    EOpenLegendMenuPage MenuPage = EOpenLegendMenuPage::Closed;
    TSharedPtr<SWidget> ReadingPanel, TradePanel, NotesPanel, PlacesPanel, NicknamePanel;
    TSharedPtr<SMultiLineEditableTextBox> Composer;
    TSharedPtr<SBox> ComposerPortrait;
    FString ComposerPortraitContact, LastComposerPortraitPath;
    TWeakPtr<const FJsonObject> LastComposerPortrait, LastComposerRelease;
    TSharedPtr<SVerticalBox> AppealChoices, AreaChoices;
    TArray<TSharedPtr<FJsonValue>> MapClarifications;
    void SetAreaChoice(int32 From, int32 To, const OpenLegend::FObject& Key, bool bPointed);
    void ShowAreaChoices(const TSharedPtr<const FJsonObject>& Preview);
    OpenLegend::FObject SpeechAvailability;
    FString PublicAppeal, AppealWords;
    TSharedPtr<SWidget> CraftingPanel;
    enum class EComposerMode : uint8 { Speak, Act, Describe };
    EComposerMode ComposerMode = EComposerMode::Speak;
    bool bComposerOpen = false;
    FString SpeechVolume = TEXT("normal"), ComposerReason, ComposerOwner;
    TSharedPtr<SVerticalBox> BuildChoices, CampBuildChoices;
    struct FBuildSite
    {
        FVector Position;
        FString Support;
        bool operator==(const FBuildSite&) const = default;
    };
    // A line of low wall, marked in two clicks. See OpenLegendWallBuild.cpp.
    struct FWallLine
    {
        TOptional<FIntPoint> From, To;
        // Where it will stand, and where it can't.
        TArray<FBuildSite> Sections;
        TArray<FVector> Crossed;
        // The server checks the sections in turn before the work can start.
        OpenLegend::FObject First;
        int32 Next = 0, Blocked = 0;
        FString Material, MaterialName;
        double MaterialEach = 0, WorkSeconds = 0, Height = 0;
    };
    struct FBuildDraft
    {
        OpenLegend::FObject Definition, Preview, SubmittedCommand;
        FString Action, Status;
        FVector2D Cursor = FVector2D::ZeroVector;
        TOptional<FVector2D> LastPointer;
        TOptional<FBuildSite> Site;
        uint64 Revision = 0, Checked = 0;
        double CheckAt = 0;
        int32 Orientation = 0;
        bool bAssembly = false, bChecking = false;
        TOptional<FWallLine> Wall;
    };
    TOptional<FBuildDraft> BuildDraft;
    // What is left of a line of wall that the character is laying.
    struct FWallWork
    {
        OpenLegend::FObject Definition, Asked;
        TArray<FBuildSite> Left;
        int32 Total = 0, Done = 0, LeftOut = 0;
        TOptional<OpenLegend::FOwnWork> Current;
    };
    TOptional<FWallWork> WallWork;
    void BeginWallLine(const OpenLegend::FObject& Choice);
    void MarkWallLine(const FVector2D& Cursor);
    bool EndWallLine();
    void ShowWallLine();
    void RestartWallCheck();
    bool CheckWallSection(OpenLegend::FObject& Result);
    static bool IsPlaceRefused(const FString& Code);
    FString WallCost(const FWallLine& Line) const;
    void BeginWallWork(const OpenLegend::FObject& Command);
    void AskForWallSection();
    void AnswerWallSection(const OpenLegend::FObject& Command, TOptional<bool> Accepted, const FString& Code, const FString& Message);
    void UpdateWallWork(const OpenLegend::FObject& View);
    void EndWallWork(const FString& Why);
    // The player gave an order: a command, or a walk without one. A wall or a batch of crafts
    // that didn't send it ends here.
    void EndRowOfWork(const OpenLegend::FObject& Order);
    void SayOfWall(const FString& Text);
    FString BuildScope, BuildTimeline;
    uint64 BuildRequest = 0;
    bool bPickingBuildSite = false;
    TSharedRef<SWidget> BuildConstructionPanel();
    void ReadBuildChoices();
    bool BuildOwnsCurrentView() const;
    struct FBoundaryBuildDraft
    {
        FString Owner, Root, Operation, Status, FocusChoice;
        OpenLegend::TWireStringMap<FString> Selections;
        OpenLegend::FObject Catalogue, Site;
        TSharedPtr<FJsonObject> Reviewed;
        FString ReadKey;
        int32 Orientation = 0;
        uint64 Read = 0, Review = 0;
        bool bReading = false, bReviewing = false, bPickingSite = false;
        bool bOpen = false, bCatalogueCurrent = false, bChooseMaterials = false;
    };
    FBoundaryBuildDraft BoundaryBuild;
    TSharedPtr<SVerticalBox> BoundaryBuildChoices;
    UPROPERTY(Transient)
    TObjectPtr<ULineBatchComponent> BoundaryBuildOutline;
    void ReadBoundaryBuildChoices();
    void UpdateBoundaryBuildView(const OpenLegend::FObject& View);
    void ClearBoundaryBuildReview();
    void ClearBoundaryBuildPresentation();
    void RenderBoundaryBuild();
    bool ReviewBoundaryBuildSite(const FVector& Position, const FString& Support);
    void ReviewBoundaryBuild(TSharedPtr<FJsonObject> Plan);
    void ShowBoundaryBuildOutline(const OpenLegend::FObject& Result, bool bAccepted);
    bool bChoosingContact = false;
    struct FVisibleContact
    {
        FString Id;
        FText Name, Status, Count;
        const FSlateBrush* Icon = nullptr;
    };
    using FVisibleContactRow = TSharedPtr<FVisibleContact>;
    TArray<FVisibleContactRow> ListedContacts;
    TSharedPtr<SListView<FVisibleContactRow>> VisibleContacts;
    void ClearContactList();
    TWeakPtr<FJsonValue> ListedEntityRows;
    bool BuildRequestIsCurrent(uint64 Request) const;
    void BeginBuildPlacement(const OpenLegend::FObject& Choice, const OpenLegend::FObject& Suggested, bool bAssembly);
    void UpdateBuildPlacement();
    void PickBuildSite(const FVector2D& Cursor);
    void ReviewBuildSite();
    void ShowBuildReview();
    void ResetBuildDraft();
    void CancelBuildPlacement();
    bool BuildPlacementKey(const FKey& Key, bool bRepeat);
    void RotateBuildPlan(int32 QuarterTurns);
    void QueueBuildPreview(double Delay);
    TSharedPtr<FJsonObject> MakeBuildPlan() const;
    bool CanStartBuild() const;
    void FinishBuildRequest(const OpenLegend::FObject& Original, TOptional<bool> Accepted, const FString& Code, const FString& Message);
    TSharedPtr<SVerticalBox> Choices, ContactDetails;
    TArray<TSharedPtr<FJsonValue>, TInlineAllocator<4>> ContactDetailFields;

    struct FCatalogueKey
    {
        double Life, Knowledge, Inventory;
        bool bPaused, bItemActionBusy;
        bool operator==(const FCatalogueKey&) const = default;
    };
    TOptional<FCatalogueKey> CatalogueKey, SpeechAvailabilityKey;
    uint64 CatalogueGeneration = 0;
    bool bCatalogueNeedsRefresh = false, bCatalogueReading = false;
    TSharedPtr<FJsonObject> CatalogueContext;
    TWeakPtr<SWidget> CatalogueWidget;
    bool bSpeechControl = false;
    OpenLegend::TWireStringMap<FString> CatalogueContacts;
    TWeakPtr<const FJsonObject> CheckedCatalogueView;
    bool bCatalogueCurrentForCheckedView = false;
    TWeakPtr<FJsonValue> CatalogueEntityRows;
    FOpenLegendSteering Steering;
    TSharedPtr<FOpenLegendAttack> Attack;
    TSharedPtr<SWidget> AttackReviewPanel;
    TSharedPtr<SButton> AttackReviewCancel;
    FOpenLegendSteering::FReleaseRenewed AttackRenewed;
    bool bAttackPointerHeld = false, bAttackReviewFocused = false;
    TWeakPtr<SWidget> AttackReviewPreviousFocus;
    FDelegateHandle ViewListener, SpeechListener, StatusListener, ActivationListener;

    ECamera ViewAngle = ECamera::Follow;
    double LookYaw = 0, LookPitch = -12, Zoom = 5.5;
    bool bFollowing = true, bRotationLocked = false, bOrthographic = false;
    FVector CameraFocus = FVector::ZeroVector;
    FString CameraWorld, CameraTimeline, CameraBody, CameraPrivateOwner;
    TWeakPtr<SWidget> MenuOpener;
    TSharedPtr<SButton> GameReturnButton;
    TSharedPtr<SScrollBox> WorkspaceTabScroll;
    TMap<EOpenLegendMenuPage, TSharedRef<SWidget>> WorkspaceTabs;
    TSharedPtr<SWidget> TaskPane, TaskClose;
    TSharedPtr<SButton> CameraDisclosure;
    bool bExtraCamera = false, bCameraPreferencesDirty = false;
    FTimerHandle CameraSaveTimer;
    FDelegateHandle PreferencesListener;
    void ApplySavedPreferences();
    void RestoreSpeechVolume();
    void QueueCameraSave();
    void SaveCameraPreferences();
    void RestoreCameraPreferences();
    void RestoreMenuFocus(EOpenLegendMenuPage Previous, EOpenLegendMenuPage Current);
    double CameraLife = -1;
    bool bPanGesture = false;
    FKey CameraPointerButton;
    void ToggleCameraAngleLock();
    void PanCamera(const FVector2D& Delta);
    void ZoomCamera(double Steps);
    double ClampCameraPitch(double Pitch) const;
    void OrbitCamera(double Yaw, double Pitch);
    void CenterCamera();
    void ToggleProjection();
    void UpdateCameraOwner(const OpenLegend::FObject& View);
    TSharedRef<SWidget> BuildCameraTools();
    bool CameraShortcut(const FKey& Key);
    struct FCameraTrace
    {
        FVector Pivot, Desired, Result;
        uint64 GeometryRevision;
        FString Worked;
    };
    TOptional<FCameraTrace> LastCameraTrace;
    TOptional<FVector2D> PointerPress;
    TOptional<FVector2D> OrbitCursor, OrbitPress;
    bool bOrbitDragged = false;
    FVector2D OrbitAngles = FVector2D::ZeroVector;
    TWeakPtr<IMenu> ContextPopup;
    TWeakPtr<OpenLegend::SMenuReadRegion> ContextContent;
    bool bGroundContext = false, bSelfContext = false;
    FString HoverId, HoverMeaning;
    FText HoverText;
    TSharedPtr<SWidget> HoverCard;
    TSharedPtr<class SConstraintCanvas> HoverCanvas;
    FVector2D WorldPointer = FVector2D::ZeroVector;
    TOptional<FVector2D> LastWorldAimCursor;
    TOptional<FOpenLegendAim> LastWorldAim;
    TOptional<FVector2D> LastHeldAimCursor;
    struct FAimGuideCircle
    {
        FVector Center, Forward;
        double Radius;
        bool operator==(const FAimGuideCircle&) const = default;
    };
    TOptional<FAimGuideCircle> AimCircle;
    bool bWorldPointer = false, bPreviewPainted = false;
    double HoverSince = 0, NextHover = 0;
    bool bHoverShortcut = false, bLastHoverModifier = false, bShortcutPressed = false, bContextViaPrimary = false;
    TWeakPtr<const FJsonObject> HoverBody;
    OpenLegend::FObject HoverAction, HoverBinding, PressedBinding;
    uint64 HoverGeneration = 0;
    bool bLookReady = false, bShowSight = false, bShowHearing = false;
    bool bWasActive = false;
    bool bKeys[4]{};
    FVector2D Direction = FVector2D::ZeroVector;
    FString Target, TargetName, TargetRevision;
    uint64 SelectionGeneration = 0, ComposerGeneration = 0;
    FString SelectedTimeline, SelectionScope;
    FString Outcome, SessionStatus;
    uint64 NextOutcomeOrder = 0, ShownOutcomeOrder = 0;
    double OutcomeUntil = 0;
    FString FallWarning;
    TOptional<OpenLegend::FOwnWork::FSeen> LastStop;
    void TellWhyWorkStopped(const OpenLegend::FObject& View);
    void ShowOutcome(FString Text, uint64 Order = 0);
    bool HasVisibleOutcome() const;
    bool bHasPresentedWorld = false;
    bool bOpeningFrameUnavailable = false;
    TWeakPtr<const FJsonObject> DeathShown;
    FText DeathMessage, DeathPossessions;
    OpenLegend::FObject ReturnAfterDeath;
    OpenLegendSpeech::FVoices Voices;
    TWeakPtr<FJsonValue> ReplyJobs;
    FString ReplyJobsReadState, ReplyJobsRequest;
    FString DraftTarget, PendingJob, FailedReplyId, FailedReplyMessage;
    FText RecentReplyStatus;
    FText ActiveReplyStatus, ActiveReplyNotice;
    OpenLegend::FObject ActiveReplyNext;
    uint64 ActiveReplyRequest = 0;
    bool bReplyHistoryOpen = false, bActiveRepliesLoading = false;
    bool bOnLaterActiveReplyPage = false, bActiveRepliesDirty = false;
    FString ReceiptRoute, ReceiptOwner, ReceiptTimeline;
    uint64 ReceiptOutcomeOrder = 0;
    FOpenLegendReceiptHandle ReceiptHandle;
    TSharedPtr<FJsonObject> Receipt;
    double PendingNoticeAt = 0;
    bool ShowsPendingNotice() const;
    bool bCheckedReceipt = false;
    struct FReceiptRetry
    {
        double Due = 0;
        double Delay = 1.5;
        bool bSuspended = false;
    };
    FReceiptRetry ReceiptRetry;
    FTimerHandle ReceiptTimer;
    bool bReceiptReadPending = false;
    uint64 ReceiptReadGeneration = 0;
    struct FTrackedReply
    {
        FString Id, Route, Owner, Timeline;
        TSharedPtr<FJsonObject> Receipt;
        FReceiptRetry Retry;
        bool bInView = false;
    };
    TArray<TSharedPtr<FTrackedReply>> TrackedReplies;
    struct FCommandReceipt
    {
        TSharedPtr<FJsonObject> Body;
        FString Owner, Timeline;
        FReceiptRetry Retry;
        uint64 OutcomeOrder = 0;
        bool bSubmitting = true;
        bool bSawUnknown = false;
    };
    TArray<TSharedPtr<FCommandReceipt>> CommandReceipts;
    TWeakPtr<FCommandReceipt> InventoryWrite;
    OpenLegend::FObject PendingInventoryWrite() const;
    bool bReply = false;
    bool bMaySpeak = false;
    bool bUnaddressedSpeechDraft = false;
    struct FComposerDraft : FOpenLegendPrivateDraft
    {
        explicit FComposerDraft(FText Words) : Text(MoveTemp(Words)) {}
        FText Text;
    };
    struct FSubmittedComposerDraft : FOpenLegendPrivateDraft
    {
        FString Key, RequestId;
        TSharedPtr<FComposerDraft> Draft;
    };
    TSharedPtr<FComposerDraft> CurrentComposerDraft;
    struct FSuspendedSpeechDraft
    {
        FString Owner, Target;
        TSharedPtr<FComposerDraft> Draft;
        EComposerMode Mode;
        bool bNeedsRecipient;
    };
    TOptional<FSuspendedSpeechDraft> SuspendedSpeechDraft;

    UOpenLegendSession* Session() const;
    void ApplyView();
    void OnApplicationActivationChanged(bool bActive);
    void ApplyInputMode();
    bool CanUseWorldControls() const;
    void BeginOrbit(const FKey& Button);
    void UpdateOrbit();
    void EndOrbit();
    void ShortcutMenu(const FInputActionInstance&, EOpenLegendMenuPage Page);
    void BuildHud();
    TSharedRef<SWidget> BuildRestartPanel();
    FString RestartReviewOwner;
    bool ShowMenu(EOpenLegendMenuPage Page);
    void UpdateDeathNotice(const OpenLegend::FObject& View);
    bool WalkKeyChanged(int32 Axis, bool bDown, uint64 EventTimestamp);
    void RefreshDirection();
    void ReleaseInput();
    void ClearHeldKeys();
    void ReleaseSteering();
    void CycleCamera();
    void SetCameraBinding(const FInputChord& Input);
    void SelectCamera(ECamera Angle);
    void Escape();
    bool CanPick() const;
    bool IsPointerOverWorld() const;
    bool ReadPickCursor(FVector2D& Cursor, FVector2D& ScreenPosition, bool bCameraDrag = false) const;
    bool UpdatePick(FVector2D& Cursor);
    void BeginPick();
    bool SwingAtScenery();
    void EndPick();
    void CancelPick();
    void CancelPointerGesture();
    struct FSelectionHit
    {
        FVector Position;
        FString Contact, Surface, Blocker;
        FVector Normal = FVector::UpVector;
        FString PoseReference;
        double DisplayedAt = 0;
        // A tree or rock with work to do, in front of the surface or in the open.
        FString Scenery;
    };
    void ShowWalkMarker(const FSelectionHit& Hit);
    void ClearWalkMarker();
    bool WalkTo(const OpenLegend::FObject& Destination, bool bOpening = false);
    // Walk toward a workshop piece and stop as soon as it is in reach.
    struct FPieceWalk
    {
        FString Kind;
        FOpenLegendWalkRef Walk;
    };
    TOptional<FPieceWalk> PieceWalk;
    void WalkToPiece(const FString& Kind, const OpenLegend::FObject& Destination);
    void UpdatePieceWalk(const OpenLegend::FObject& View);
    bool CanStopLocomotion() const { return StorageWalking() || Steering.CanStopLocomotion(); }
    bool StopLocomotion();
    OpenLegend::FObject CurrentTrip() const;
    FText TripSummary() const;
    void CompareRoutes(TSharedPtr<FJsonObject> Destination = {});
    void BindContextDismissal(TWeakPtr<SWidget> Restore = {});
    enum class EStoragePhase : uint8 { Access, Offer, Walking, Inspecting, Page };
    struct FStorageOpen
    {
        FString Contact, Id, Scope, Epoch, Token, Inspect, PreviousAction, PageDisclosure;
        OpenLegend::FObject Page;
        bool bRecheckedPage = false;
        FOpenLegendWalkRef Walk;
        TFunction<bool(bool)> ParentCurrent;
        double Placement = -1., Geometry = -1.;
        uint64 OutcomeOrder = 0;
        EStoragePhase Phase = EStoragePhase::Access;
        TWeakPtr<SWidget> Opener;
    };
    // Pointer identity fences callbacks from earlier Open attempts.
    TSharedPtr<FStorageOpen> Storage;
    TSharedPtr<SButton> StorageOffer;
    void OpenStorage(const FString& Contact, const FString& Container = {}, TFunction<bool(bool)> ParentCurrent = {});
    bool StorageCurrent(const TSharedPtr<FStorageOpen>& Attempt, EStoragePhase Phase);
    void ReadStorageAccess();
    TSharedRef<FJsonObject> StorageDestination() const;
    void WalkToStorage(const FString& Choice = {});
    void UpdateStorage(const OpenLegend::FObject& View);
    void FinishStorageCommand(const OpenLegend::FObject& Original, bool bAccepted);
    void ReadStoragePage();
    void PresentStoragePage();
    void EndStorage(const FString& Reason = {}, bool bRestoreFocus = true);
    bool StorageWalking() const;
    TOptional<FSelectionHit> TraceSurface(const FVector2D& Screen, FCollisionQueryParams* Cover) const;
    TOptional<FSelectionHit> TraceSelection(const FVector2D& Screen,
        FCollisionQueryParams* Cover = nullptr) const;
    TOptional<FSelectionHit> TraceFittedSelection(const FVector2D& Screen,
        const FVector& Start, const FVector& RayDirection) const;
    TOptional<FOpenLegendAim> SampleAttackAim(EOpenLegendAimInput Input, bool bUseLastWorldCursor);
    TOptional<FOpenLegendAim> AimFromHit(FSelectionHit Hit, const FVector2D& Cursor) const;
    void ResetPreparedPointCursor();
    void CheckHeldAimCursor(const FVector2D& Cursor);
    void UpdateAttackGuide();
    bool PickContextAtCursor(const FVector2D& Cursor, FSelectionHit& Hit, bool& bSelf) const;
    void OpenContextAtCursor(const FVector2D& Cursor, const FVector2D& ScreenPosition);
    void OpenContextForHit(const FSelectionHit& Hit, bool bSelf, const FVector2D& Cursor,
        const FVector2D& ScreenPosition, bool bFromList);
#if !UE_BUILD_SHIPPING
    TSharedPtr<OpenLegend::FOpenLegendShowcase> Showcase;
#endif
#if UE_BUILD_DEVELOPMENT
    struct FPointerCheck
    {
        FVector2D Pixel, Screen;
        FSelectionHit Hit;
        FString Timeline, Scope;
        uint64 Menus = 0, Commands = 0, CommandsOnPress = 0;
        bool bSelf = false, bLoaded = false, bDisplayed = false, bClickOnlyOpenedMenu = false;
    };
    TOptional<FPointerCheck> PointerCheck;
    void VerifyLastContextDrag();
#endif
    void ShowQuickActions(const OpenLegend::FObject& Catalogue, uint64 Generation, int32 Remaining,
        const TSharedRef<FOpenLegendQuickActionSearch>& Query);
    void RunWorldChoice(const OpenLegend::FObject& Choice, const OpenLegend::FObject& Primary = nullptr);
    TSharedRef<SWidget> BuildWorldHover();
    enum class EPrimaryClickModifier : uint8 { None, Context, Shortcut };
    static EPrimaryClickModifier PrimaryClickModifier();
    FString PrimaryMeaning(const OpenLegend::FObject& Body) const;
    void UpdateWorldHover();
    void ResetWorldHover();
    void BeginPrimaryClick(const FVector2D& Cursor);
    void EndPrimaryClick(const FSelectionHit* Hit);
    void BrowseContacts();
    void RefreshContactChoices(const OpenLegend::FObject& View);
    void BrowseActions();
    static FCatalogueKey ReadCatalogueKey(const OpenLegend::FObject& View, const OpenLegend::FObject& Context = nullptr);
    bool CatalogueIsCurrent(const OpenLegend::FObject& View);
    void InvalidateOfferCatalogue();
    void RefreshOfferCatalogue();
    bool OffersAreCurrent(uint64 Generation);
    void RefreshContactDetails(const OpenLegend::FObject& Body);
    void OpenOffers(const FString& Contact, bool bFocusSearch = false, TOptional<FText> PreviousQuery = {},
        TOptional<TArray<OpenLegend::FObject>> ReadyRows = {});
    void OpenTrade(const FString& Contact, OpenLegend::FObject InventorySource = {});
    bool IsTradeOpen() const;
    /** Displays scoped options for the selection, requesting them if the caller has no fresh rows. */
    void RequestOffers(TSharedPtr<FJsonObject> Context, bool bFocusSearch = false, TOptional<FText> PreviousQuery = {},
        TOptional<TArray<OpenLegend::FObject>> ReadyRows = {});
    void ShowOfferMessage(const FString& Message);
    bool CanSubmitCommand() const;
    bool CanSubmitWords() const;
    bool SubmitCommand(TSharedPtr<FJsonObject> Command, const FString& CommandId = {});
    // World, HUD, inventory and context menu entry points share one draft and receipt owner.
    TSharedRef<SWidget> BuildWorldComposer(TFunction<FVector2D()> AvailableSpace);
    void SetComposerPortraitContact(const FString& Contact, const OpenLegend::FObject& View);
    void RefreshComposerPortrait(const OpenLegend::FObject& View);
    void OpenWorldComposer(bool bAct, const FString& Contact = {});
    void OpenTypedAction(const FString& Contact = {});
    void OpenComposer(const FString& Contact);
    void BeginWorldComposer(EComposerMode Mode, FString Contact);
    void CloseWorldComposer();
    void SaveComposerDraft();
    TSharedPtr<FComposerDraft> CaptureComposerDraft();
    void ShowComposerDraft(const TSharedPtr<FComposerDraft>& Draft);
    void RememberSubmittedDraft();
    void SettleSubmittedDraft(bool bAccepted);
    bool ComposerSubject(EComposerMode Mode, const FString& Id, FString& Label) const;
    TSharedRef<SWidget> ComposerSubjects();
    void RefreshAppeals();
    FString ComposerDraftKey() const;
    void SubmitTypedWords(const FString& Line);
    void SuspendSpeechDraft();
    void RestoreSpeechDraft();
    /** Reads current speech and reply eligibility for the selected, permitted contact. */
    void ReadSpeechAvailability();
    void Say();
    void ScheduleSpeechPreview();
    void ReadSpeechPreview();
    void ClearSpeechPreview();
    FString MapProof, MapPreviewNotice;
    FTimerHandle MapPreviewTimer;
    uint64 MapDraft = 0, MapReading = 0;
    bool bSendAfterPreview = false;
    void SubmitConversation(const TCHAR* Route, TSharedPtr<FJsonObject> Request, bool bSubmitDraft);
    void RetryConversation();
    bool CanRetryConversation() const;
    void ApplyReplyJobs(const OpenLegend::FObject& View);
    void CheckReply(const TSharedPtr<FTrackedReply>& Reply);
    void ReadActiveReplies(bool bMore = false);
    bool ShowsReplyHistory() const;
    bool FinishReply(const TSharedPtr<FTrackedReply>& Reply, const FString& Status, const FString& Message);
    void UpdateCurrentReply();
    bool MayReadReply(const FTrackedReply& Reply) const;
    bool SubmitRetainedRequest(const OpenLegend::FObject& View, const TCHAR* Route, TSharedPtr<FJsonObject> Body,
        bool bSubmitDraft = false);
    /** Sends an admitted write. Its completion belongs only to the exact retained lookup. */
    bool SendRetainedRequest(const TCHAR* Route, TSharedPtr<FJsonObject> Body);
    bool ReceiptOwnerMatches(const OpenLegend::FObject& View) const;
    bool SendCommandReceipt(TSharedPtr<FJsonObject> Command, const FString& Id);
    bool ReceiptOwnerMatches(const FCommandReceipt& Pending, const OpenLegend::FObject& View) const;
    OpenLegend::FObject RetainedJournalCommand() const;
    /** Schedules one read-only reconciliation at a time, only while requests remain unresolved. */
    void ScheduleReceiptCheck();
    void ReconcileReceipts();
    void DeferReceiptCheck(FReceiptRetry& Retry);
    void SuspendReceiptChecks();
    void CheckCommandReceipt(TSharedPtr<FCommandReceipt> Pending);
    void FinishCommandReceipt(const TSharedPtr<FCommandReceipt>& Pending, int32 Status,
        const OpenLegend::FObject& Result, bool bLookup);
    OpenLegend::FObject StopChoice() const;
    bool ExpireReceipt();
    void FinishReceipt();
    void FinishRequest(int32 Status, const OpenLegend::FObject& Result, bool bLookup);
    void ReconcileReceipt();
    void CancelConversation();
    void ClearSelection(bool bKeepUnaddressedDraft = false, const FString& NextContact = {});
    bool WouldUseKeyboard() const;
    bool SelectionIsCurrent(uint64 Generation) const;
    FText HudLine() const;
    void TogglePause();
};
