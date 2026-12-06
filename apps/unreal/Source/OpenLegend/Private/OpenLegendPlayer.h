#pragma once

#include "GameFramework/PlayerController.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendAttack.h"
#include "OpenLegendMenuPage.h"
#include "OpenLegendSteering.h"
#include "Styling/SlateBrush.h"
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
struct FInputActionInstance;
namespace OpenLegend { class SMenuReadRegion; }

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
    enum class EAxis : uint8 { Forward, Back, Left, Right };
    UPROPERTY()
    TObjectPtr<ACameraActor> ViewCamera;
    UPROPERTY()
    TObjectPtr<AOpenLegendScene> Scene;
    UPROPERTY(Transient)
    TObjectPtr<ULineBatchComponent> WalkMarker;
    UPROPERTY()
    TObjectPtr<UInputMappingContext> Mapping;
    UPROPERTY()
    TObjectPtr<UInputAction> CameraCycle;
    FKey CameraCycleKey;
    TSharedPtr<SInputKeySelector> CameraBinding;
    TSharedPtr<SWidget> Hud, QuickSlots, CheckpointsPanel, SettingsPanel;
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
    void ReadAllowance(bool bRefresh = false);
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
    TSharedPtr<SVerticalBox> AppealChoices;
    OpenLegend::FObject SpeechAvailability;
    FString PublicAppeal, AppealWords;
    TSharedPtr<SButton> CheckResult;
    TSharedPtr<SWidget> CraftingPanel;
    enum class EComposerMode : uint8 { Speak, Act, Describe };
    EComposerMode ComposerMode = EComposerMode::Speak;
    bool bComposerOpen = false;
    FString SpeechVolume = TEXT("normal"), ComposerReason, SpeechDraftOwner, SpeechDraftTimeline;
    TMap<FString, FText> ComposerDrafts;
    TSharedPtr<SVerticalBox> BuildChoices;
    OpenLegend::FObject BuildDefinition;
    FString BuildAction, BuildScope, BuildTimeline;
    uint64 BuildRequest = 0;
    bool bPickingBuildSite = false;
    TSharedRef<SWidget> BuildConstructionPanel();
    void ReadBuildChoices();
    bool BuildOwnsCurrentView() const;
    bool BuildReadIsCurrent(uint64 Request) const;
    void ReviewBuildSite(const FVector& Position, const FString& Support);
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
    TSharedPtr<SVerticalBox> Choices;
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
    struct FCatalogueKey
    {
        double Life, Knowledge, Inventory;
        bool bPaused;
        bool operator==(const FCatalogueKey&) const = default;
    };
    TOptional<FCatalogueKey> CatalogueKey, SpeechAvailabilityKey;
    bool bSpeechControl = false;
    OpenLegend::TWireStringMap<FString> CatalogueContacts;
    TWeakPtr<const FJsonObject> CheckedCatalogueView;
    TWeakPtr<FJsonValue> CatalogueEntityRows;
    FOpenLegendSteering Steering;
    TSharedPtr<FOpenLegendAttack> Attack;
    TSharedPtr<SWidget> AttackReviewPanel;
    TSharedPtr<SButton> AttackReviewCancel;
    FOpenLegendSteering::FReleaseRenewed AttackRenewed;
    bool bAttackPointerHeld = false, bAttackReviewFocused = false;
    FDelegateHandle ViewListener, StatusListener, ActivationListener;

    ECamera ViewAngle = ECamera::Follow;
    double LookYaw = 0, LookPitch = -12, Zoom = 5.5;
    bool bFollowing = true, bRotationLocked = false, bOrthographic = false;
    FVector CameraFocus = FVector::ZeroVector;
    FString CameraWorld, CameraTimeline, CameraBody, CameraPrivateOwner;
    TWeakPtr<SWidget> MenuOpener;
    TSharedPtr<SButton> GameReturnButton;
    TSharedPtr<SScrollBox> WorkspaceTabScroll;
    TMap<EOpenLegendMenuPage, TSharedRef<SWidget>> WorkspaceTabs;
    TSharedPtr<SButton> CameraDisclosure;
    bool bExtraCamera = false, bCameraPreferencesDirty = false;
    FTimerHandle CameraSaveTimer;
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
    bool bWorldPointer = false, bPreviewPainted = false;
    double HoverSince = 0, NextHover = 0;
    bool bHoverShortcut = false, bLastHoverModifier = false, bShortcutPressed = false, bContextViaPrimary = false;
    TWeakPtr<const FJsonObject> HoverBody;
    OpenLegend::FObject HoverAction, HoverBinding, PressedBinding;
    uint64 HoverGeneration = 0;
    bool bLookReady = false, bShowSight = false, bShowHearing = false;
    bool bWasActive = false;
    bool bKeys[4]{};
    bool bDirectionChanged = false;
    uint64 WalkPressedAt = 0;
    FVector2D Direction = FVector2D::ZeroVector;
    FString Target, TargetName, TargetRevision;
    uint64 SelectionGeneration = 0, ComposerGeneration = 0;
    FString SelectedTimeline, SelectionScope, PrivateDraftScope;
    FString Outcome, SessionStatus;
    double OutcomeUntil = 0;
    void ShowOutcome(FString Text);
    bool HasVisibleOutcome() const;
    bool bHasPresentedWorld = false;
    bool bOpeningFrameUnavailable = false;
    FText LatestSpeech;
    TWeakPtr<const FJsonObject> DeathShown;
    FText DeathMessage, DeathPossessions;
    OpenLegend::FObject ReturnAfterDeath;
    TWeakPtr<FJsonValue> SpeechEvents;
    TWeakPtr<FJsonValue> ReplyJobs;
    FString DraftTarget, PendingJob, ReplyWords, FailedReplyId, FailedReplyMessage;
    FString ReceiptRoute, ReceiptOwner, ReceiptTimeline;
    FOpenLegendReceiptHandle ReceiptHandle;
    TSharedPtr<FJsonObject> Receipt;
    bool bSending = false, bRetainingReceipt = false;
    double PendingNoticeAt = 0;
    bool ShowsPendingNotice() const;
    bool bCheckedReceipt = false;
    struct FCommandReceipt
    {
        TSharedPtr<FJsonObject> Body;
        FOpenLegendReceiptHandle Handle;
        FString Owner, Timeline;
        bool bBusy = false, bSubmitting = false, bAccepted = false;
    };
    FCommandReceipt StopReceipt, TradeReceipt, TradeEndingReceipt, JournalReceipt;
    bool bReply = false;
    bool bMaySpeak = false;
    bool bUnaddressedSpeechDraft = false;
    uint64 DraftRevision = 0;
    TOptional<uint64> SubmittedDraft;
    struct FSuspendedSpeechDraft
    {
        FString Owner, Timeline, Target;
        FText Text;
        uint64 Revision;
        EComposerMode Mode;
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
    bool ShowMenu(EOpenLegendMenuPage Page);
    void UpdateDeathNotice(const OpenLegend::FObject& View);
    void BindKey(const FKey& Key, EAxis Axis);
    void PressAxis(const FInputActionInstance& Instance, EAxis Axis, bool bDown);
    void RefreshDirection();
    void ReleaseInput();
    void ReleaseSteering();
    void CycleCamera();
    void SetCameraBinding(const FInputChord& Input);
    void SelectCamera(ECamera Angle);
    void Escape();
    bool CanPick() const;
    bool ReadPickCursor(FVector2D& Cursor, FVector2D& ScreenPosition, bool bCameraDrag = false) const;
    bool UpdatePick(FVector2D& Cursor);
    void BeginPick();
    void EndPick();
    void CancelPick();
    void CancelPointerGesture();
    struct FSelectionHit
    {
        FVector Position;
        FString Contact, Surface, Blocker;
        FVector Normal = FVector::UpVector;
    };
    void ShowWalkMarker(const FSelectionHit& Hit);
    TOptional<FSelectionHit> TraceSelection(const FVector2D& Screen) const;
    TOptional<FOpenLegendAim> SampleAttackAim(bool bUseLastWorldCursor = false);
    TOptional<FOpenLegendAim> AimAt(const FVector2D& Screen) const;
    TOptional<FOpenLegendAim> AimFromHit(const FSelectionHit& Hit) const;
    bool PickContextAtCursor(const FVector2D& Cursor, FSelectionHit& Hit, bool& bSelf) const;
    void OpenContextAtCursor(const FVector2D& Cursor, const FVector2D& ScreenPosition);
    void OpenContextForHit(const FSelectionHit& Hit, bool bSelf, const FVector2D& Cursor,
        const FVector2D& ScreenPosition, bool bFromList);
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
    static FCatalogueKey ReadCatalogueKey(const OpenLegend::FObject& View);
    bool CatalogueIsCurrent(const OpenLegend::FObject& View);
    void InvalidateOfferCatalogue();
    bool OffersAreCurrent(uint64 Generation);
    void OpenOffers(const FString& Contact, bool bFocusSearch = false);
    void OpenTrade(const FString& Contact, OpenLegend::FObject InventorySource = {});
    bool IsTradeOpen() const;
    /** Requests and displays the scoped options for the current selection. The caller owns the selection lifetime. */
    void RequestOffers(TSharedPtr<FJsonObject> Context, bool bFocusSearch = false);
    void ShowOfferMessage(const FString& Message);
    bool CanSubmitCommand() const;
    bool SubmitCommand(TSharedPtr<FJsonObject> Command, const FString& CommandId = {});
    // World, HUD, inventory and context menu entry points share one draft and receipt owner.
    TSharedRef<SWidget> BuildWorldComposer(TFunction<FVector2D()> AvailableSpace);
    void SetComposerPortraitContact(const FString& Contact, const OpenLegend::FObject& View);
    void RefreshComposerPortrait(const OpenLegend::FObject& View);
    void OpenWorldComposer(bool bAct, const FString& Contact = {});
    void OpenTypedAction(const FString& Contact = {});
    void OpenComposer(const FString& Contact);
    void BeginWorldComposer(EComposerMode Mode, const FString& Contact);
    void CloseWorldComposer();
    void SaveComposerDraft();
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
    void SubmitConversation(const TCHAR* Route, TSharedPtr<FJsonObject> Request, bool bSubmitDraft);
    void RetryConversation();
    bool CanRetryConversation() const;
    void ApplyReplyJobs(const OpenLegend::FObject& View);
    bool FinishReply(const FString& Status, const FString& Message);
    bool SubmitRetainedRequest(const OpenLegend::FObject& View, const TCHAR* Route, TSharedPtr<FJsonObject> Body);
    /** Sends an admitted write. Its completion belongs only to the exact retained lookup. */
    bool SendRetainedRequest(const TCHAR* Route, TSharedPtr<FJsonObject> Body);
    bool ReceiptOwnerMatches(const OpenLegend::FObject& View) const;
    FCommandReceipt& CommandReceipt(EOpenLegendReceiptGroup Group);
    const FCommandReceipt& CommandReceipt(EOpenLegendReceiptGroup Group) const;
    bool CanSendReceiptCommand(EOpenLegendReceiptGroup Group) const;
    bool CanCheckReceipt(EOpenLegendReceiptGroup Group) const;
    bool SendReceiptCommand(EOpenLegendReceiptGroup Group, TSharedPtr<FJsonObject> Command, const FString& Id);
    bool ReceiptOwnerMatches(const FCommandReceipt& Pending, const OpenLegend::FObject& View) const;
    void RestoreCommandReceipts(const OpenLegend::FObject& View);
    void CheckReceipt(EOpenLegendReceiptGroup Group);
    void FinishReceiptCommand(EOpenLegendReceiptGroup Group, int32 Status, const OpenLegend::FObject& Result, bool bLookup);
    OpenLegend::FObject StopChoice() const;
    bool ExpireReceipt();
    void FinishReceipt();
    void FinishRequest(int32 Status, const OpenLegend::FObject& Result);
    void ShowConversationReceipt();
    void CancelConversation();
    void ClearSelection(bool bKeepUnaddressedDraft = false);
    bool WouldUseKeyboard() const;
    bool SelectionIsCurrent(uint64 Generation) const;
    FText HudLine() const;
    FText HeardSpeech() const { return LatestSpeech; }
    void UpdateRecentSpeech(const OpenLegend::FObject& View);
    void TogglePause();
};
