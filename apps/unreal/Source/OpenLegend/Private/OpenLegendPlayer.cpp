#include "OpenLegendPlayer.h"
#include "OpenLegendShowcase.h"
#include "Framework/Application/IMenu.h"
#include "OpenLegendActions.h"
#include "OpenLegendGlass.h"
#include "OpenLegendWorldHud.h"
#include "OpenLegendMenuStyle.h"

#include "Algo/AnyOf.h"
#include "Algo/Compare.h"
#include "Algo/Find.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CollisionQueryParams.h"
#include "Components/LineBatchComponent.h"
#include "Brushes/SlateImageBrush.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/Texture2D.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericPlatformHttp.h"
#include "InputAction.h"
#include "InputKeyEventArgs.h"
#include "InputMappingContext.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Guid.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendScene.h"
#include "OpenLegendNotes.h"
#include "OpenLegendPlaces.h"
#include "OpenLegendReading.h"
#include "OpenLegendSettings.h"
#include "OpenLegendTrade.h"
#include "Slate/SceneViewport.h"
#include "Widgets/SViewport.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Images/SImage.h"
#include "Widgets/Input/SInputKeySelector.h"
#include "Widgets/Input/SMultiLineEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Layout/SScrollBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SNullWidget.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

namespace
{
    FString NewId()
    {
        return FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower);
    }

    TArrayView<const FKey> WalkingKeys()
    {
        static const FKey Keys[] = {EKeys::W, EKeys::S, EKeys::A, EKeys::D};
        return MakeArrayView(Keys);
    }

    bool HasWalkingModifier(const FModifierKeysState& Mods)
    {
        return Mods.IsShiftDown() || Mods.IsControlDown() || Mods.IsCommandDown() || Mods.IsAltDown();
    }

    const TPair<FKey, EOpenLegendMenuPage> MenuShortcuts[] = {
        {EKeys::C, EOpenLegendMenuPage::Character}, {EKeys::I, EOpenLegendMenuPage::Character},
        {EKeys::J, EOpenLegendMenuPage::Journal}, {EKeys::M, EOpenLegendMenuPage::Map},
        {EKeys::K, EOpenLegendMenuPage::Crafting}, {EKeys::B, EOpenLegendMenuPage::Building},
        {EKeys::V, EOpenLegendMenuPage::InView},
    };

    bool AvailableCameraKey(const FKey& Key)
    {
        static const FKey ReservedCamera[] = {EKeys::Left,EKeys::Right,EKeys::Up,EKeys::Down,EKeys::Home,
            EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::Nine,EKeys::Zero};
        return Key.IsValid() && !Algo::Find(ReservedCamera,Key) && !Key.IsMouseButton() && !Key.IsGamepadKey()
            && !Algo::Find(WalkingKeys(), Key)
            && !Algo::FindByPredicate(MenuShortcuts, [&](const auto& Shortcut) { return Shortcut.Key == Key; })
            && Key != EKeys::Escape && Key != EKeys::Enter && Key != EKeys::Tab && Key != EKeys::SpaceBar;
    }

    FReply Done()
    {
        return FReply::Handled();
    }
}

AOpenLegendPlayer::AOpenLegendPlayer()
{
    bAutoManageActiveCameraTarget = false;
}

UOpenLegendSession* AOpenLegendPlayer::Session() const
{
    return GetGameInstance() ? GetGameInstance()->GetSubsystem<UOpenLegendSession>() : nullptr;
}

void AOpenLegendPlayer::BeginPlay()
{
    Super::BeginPlay();
#if UE_BUILD_DEVELOPMENT
    if (FParse::Param(FCommandLine::Get(), TEXT("OpenLegendVerifyContextGestures"))) PointerCheck.Emplace();
#endif
    if (!IsLocalController()) return;
    ApplyOpenLegendGraphicsTier();
    Scene = GetWorld()->SpawnActor<AOpenLegendScene>();
    ViewCamera = GetWorld()->SpawnActor<ACameraActor>();
    if (ViewCamera)
    {
        ViewCamera->GetCameraComponent()->SetFieldOfView(70);
        ViewCamera->GetCameraComponent()->SetConstraintAspectRatio(false);
        ViewCamera->GetCameraComponent()->bOverrideAspectRatioAxisConstraint = true;
        ViewCamera->GetCameraComponent()->SetAspectRatioAxisConstraint(AspectRatio_MaintainYFOV);
        SetViewTarget(ViewCamera);
    }
    if (auto* ActiveSession = Session())
    {
        ViewListener = ActiveSession->OnViewChanged.AddUObject(this, &AOpenLegendPlayer::ApplyView);
        StatusListener = ActiveSession->OnStatusChanged.AddWeakLambda(this, [this](const FText& Status)
        {
            SessionStatus = Status.ToString();
        });
        FString Origin, World;
        GConfig->GetString(TEXT("OpenLegend.Connection"), TEXT("Origin"), Origin, GGameIni);
        GConfig->GetString(TEXT("OpenLegend.Connection"), TEXT("World"), World, GGameIni);
#if !UE_BUILD_SHIPPING
        FParse::Value(FCommandLine::Get(), TEXT("OpenLegendOrigin="), Origin);
        FParse::Value(FCommandLine::Get(), TEXT("OpenLegendWorld="), World);
#endif
        if (!Origin.IsEmpty()) ActiveSession->Connect(Origin, World);
        else SessionStatus = TEXT("Choose a configured Open Legend installation.");
    }
    BuildHud();
    ApplyInputMode();
    ApplyView();
#if !UE_BUILD_SHIPPING
    Showcase = MakeShared<FOpenLegendShowcase>();
    Showcase->Initialize(Scene, ViewCamera);
#endif
    if (FSlateApplication::IsInitialized())
    {
        auto& Slate = FSlateApplication::Get();
        ActivationListener = Slate.OnApplicationActivationStateChanged().AddUObject(
            this, &AOpenLegendPlayer::OnApplicationActivationChanged);
        OnApplicationActivationChanged(Slate.IsActive());
    }
}

void AOpenLegendPlayer::EndPlay(const EEndPlayReason::Type Reason)
{
#if !UE_BUILD_SHIPPING
    if (Showcase) Showcase->Shutdown();
    Showcase.Reset();
#endif
    if (FSlateApplication::IsInitialized())
        FSlateApplication::Get().OnApplicationActivationStateChanged().Remove(ActivationListener);
    ReleaseInput();
    SaveCameraPreferences();
    if (Attack) Attack->Cancel();
    if (auto* ActiveSession = Session())
    {
        ActiveSession->SetPresent(false);
        ActiveSession->OnViewChanged.Remove(ViewListener);
        ActiveSession->OnStatusChanged.Remove(StatusListener);
    }
    if (Mapping)
    {
        if (auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
            Subsystem->RemoveMappingContext(Mapping);
    }
    if (Hud && GetWorld() && GetWorld()->GetGameViewport())
        GetWorld()->GetGameViewport()->RemoveViewportWidgetContent(Hud.ToSharedRef());
    if (Scene) Scene->Destroy();
    if (ViewCamera) ViewCamera->Destroy();
    Super::EndPlay(Reason);
}

void AOpenLegendPlayer::SetupInputComponent()
{
    Super::SetupInputComponent();
    auto* Input = Cast<UEnhancedInputComponent>(InputComponent);
    auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer());
    if (!Input || !Subsystem) return;
    Mapping = NewObject<UInputMappingContext>(this);
    const auto Keys = WalkingKeys();
    for (int32 Axis = 0; Axis < Keys.Num(); ++Axis) BindKey(Keys[Axis], static_cast<EAxis>(Axis));
    auto Bind = [&](const FKey& Key, void (AOpenLegendPlayer::*Action)())
    {
        auto* Binding = NewObject<UInputAction>(Mapping);
        Mapping->MapKey(Binding, Key);
        Input->BindAction(Binding, ETriggerEvent::Started, this, Action);
    };
    FString SavedBinding;
    GConfig->GetString(TEXT("OpenLegend.Input"), TEXT("CycleCamera"), SavedBinding, GGameUserSettingsIni);
    const FKey Stored{FName(*SavedBinding)};
    CameraCycleKey = AvailableCameraKey(Stored) ? Stored : EKeys::X;
    CameraCycle = NewObject<UInputAction>(Mapping);
    Mapping->MapKey(CameraCycle, CameraCycleKey);
    Input->BindAction(CameraCycle, ETriggerEvent::Started, this, &AOpenLegendPlayer::CycleCamera);
    Bind(EKeys::Escape, &AOpenLegendPlayer::Escape);
    for (const auto& Shortcut : MenuShortcuts)
    {
        auto* Action = NewObject<UInputAction>(Mapping);
        Mapping->MapKey(Action, Shortcut.Key);
        Input->BindAction(Action, ETriggerEvent::Started, this, &AOpenLegendPlayer::ShortcutMenu, Shortcut.Value);
    }
    Subsystem->AddMappingContext(Mapping, 0);
}

void AOpenLegendPlayer::FlushPressedKeys()
{
    EndOrbit();
    CancelPointerGesture();
    Super::FlushPressedKeys();
}

bool AOpenLegendPlayer::InputKey(const FInputKeyEventArgs& Params)
{
    if (Params.Event == IE_Pressed && Algo::Find(WalkingKeys(), Params.Key))
        WalkPressedAt = Params.EventTimestamp;
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck && Params.Key == EKeys::F8 && Params.Event == IE_Pressed)
    {
        VerifyLastContextDrag();
        return true;
    }
#endif
    if (Params.Event == IE_Pressed && CanUseWorldControls())
    {
        const auto Mods = FSlateApplication::Get().GetModifierKeys();
        const bool bShift = Mods.IsShiftDown() || (Params.Viewport &&
            (Params.Viewport->KeyState(EKeys::LeftShift) || Params.Viewport->KeyState(EKeys::RightShift)));
        if (bShift && !Mods.IsControlDown() && !Mods.IsCommandDown() && !Mods.IsAltDown()
            && Steering.CanControl())
        {
            if (Params.Key == EKeys::S || Params.Key == EKeys::A)
            {
                OpenWorldComposer(Params.Key == EKeys::A);
                return true;
            }
            if (Params.Key == EKeys::T && Attack)
            {
                Attack->Toggle();
                return true;
            }
        }
        static const FKey NumberKeys[] = {EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven,EKeys::Eight,EKeys::Nine,EKeys::Zero};
        const FKey* NumberKey = QuickSlots ? Algo::Find(NumberKeys, Params.Key) : nullptr;
        if (NumberKey)
        {
            if (!Mods.IsControlDown() && !Mods.IsCommandDown() && !bShift && !Mods.IsAltDown())
            {
                ActivateOpenLegendQuickSlot(*QuickSlots,static_cast<int32>(NumberKey-NumberKeys));
                return true;
            }
        }
        if (CameraShortcut(Params.Key)) return true;
    }
    // Read the viewport position at each physical edge. A short trackpad drag
    // can begin and end between two player ticks.
    if (Params.Viewport && Params.Key == EKeys::LeftMouseButton)
    {
        if (Params.Event == IE_Pressed || Params.Event == IE_DoubleClick) BeginPick();
        else if (Params.Event == IE_Released) EndPick();
    }
    else if (OrbitCursor && Params.Event == IE_Axis && (Params.Key == EKeys::MouseX || Params.Key == EKeys::MouseY)) UpdateOrbit();
    else if (Params.Key == EKeys::RightMouseButton || Params.Key == EKeys::MiddleMouseButton)
    {
        if (Params.Event == IE_Pressed) BeginOrbit(Params.Key);
        else if (Params.Event == IE_Released && CameraPointerButton == Params.Key)
        {
            UpdateOrbit();
            FVector2D Cursor, Screen;
            const bool Click = Params.Key == EKeys::RightMouseButton && OrbitPress.IsSet() && !bOrbitDragged && CanUseWorldControls() && ReadPickCursor(Cursor, Screen);
            if (bOrbitDragged)
                UE_LOG(LogOpenLegendPointer,Verbose,TEXT("Right drag released; camera changed yaw %.2f pitch %.2f"),
                    FRotator::NormalizeAxis(LookYaw-OrbitAngles.X),LookPitch-OrbitAngles.Y);
            EndOrbit();
            if (Click) OpenContextAtCursor(Cursor, Screen);
        }
    }
    return Super::InputKey(Params);
}

void AOpenLegendPlayer::BindKey(const FKey& Key, EAxis Axis)
{
    auto* Action = NewObject<UInputAction>(Mapping);
    Mapping->MapKey(Action, Key);
    auto* Input = CastChecked<UEnhancedInputComponent>(InputComponent);
    Input->BindAction(Action, ETriggerEvent::Started, this, &AOpenLegendPlayer::PressAxis, Axis, true);
    Input->BindAction(Action, ETriggerEvent::Completed, this, &AOpenLegendPlayer::PressAxis, Axis, false);
    Input->BindAction(Action, ETriggerEvent::Canceled, this, &AOpenLegendPlayer::PressAxis, Axis, false);
}

bool AOpenLegendPlayer::WouldUseKeyboard() const
{
    const auto Focus = FSlateApplication::IsInitialized() ? FSlateApplication::Get().GetKeyboardFocusedWidget() : nullptr;
    if (Focus && (Focus->GetType() == TEXT("SEditableText") || Focus->GetType() == TEXT("SMultiLineEditableText"))) return false;
    return bWasActive && !bComposerOpen && (!Composer || !Composer->HasKeyboardFocus())
        && (!ReadingPanel || !ReadingPanel->HasFocusedDescendants())
        && (!TradePanel || !TradePanel->HasFocusedDescendants())
        && (!NotesPanel || !NotesPanel->HasFocusedDescendants())
        && (!PlacesPanel || !PlacesPanel->HasFocusedDescendants())
        && (!NicknamePanel || !NicknamePanel->HasFocusedDescendants())
        && (!CameraBinding || !CameraBinding->GetIsSelectingKey());
}

bool AOpenLegendPlayer::CanUseWorldControls() const
{
    return bHasPresentedWorld && MenuPage == EOpenLegendMenuPage::Closed
        && !bComposerOpen && !ContextPopup.IsValid() && WouldUseKeyboard();
}

void AOpenLegendPlayer::ShortcutMenu(const FInputActionInstance&, EOpenLegendMenuPage Page)
{
    if (!WouldUseKeyboard()) return;
    if (Page == EOpenLegendMenuPage::InView && MenuPage != Page) BrowseContacts();
    else ShowMenu(MenuPage == Page ? EOpenLegendMenuPage::Closed : Page);
}

void AOpenLegendPlayer::BeginOrbit(const FKey& Button)
{
    FVector2D Cursor, Screen;
    if (OrbitCursor || !CanUseWorldControls() || !Steering.HasPose() || !ReadPickCursor(Cursor, Screen, true)) return;
    CancelPointerGesture();
    CameraPointerButton = Button;
    const auto* Viewport = GetWorld()->GetGameViewport()->Viewport;
    bPanGesture = Button == EKeys::MiddleMouseButton || Viewport->KeyState(EKeys::LeftShift) || Viewport->KeyState(EKeys::RightShift);
    OrbitPress = Screen;
    OrbitAngles = FVector2D(LookYaw, LookPitch);
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck) PointerCheck->CommandsOnPress=PointerCheck->Commands;
#endif
    bOrbitDragged = false;
    OrbitCursor = Cursor;
}

void AOpenLegendPlayer::UpdateOrbit()
{
    if (!OrbitCursor) return;
    FVector2D Cursor;
    FVector2D Screen;
    if (!CanUseWorldControls() || !ReadPickCursor(Cursor, Screen, true))
    {
        EndOrbit();
        return;
    }
    // In viewport pixels right increases X and up decreases Y on both platforms.
    // Unreal camera yaw and pitch increase right and up.
    if (!bOrbitDragged && OrbitPress)
    {
        if (FVector2D::DistSquared(*OrbitPress,Screen) < FSlateApplication::Get().GetDragTriggerDistanceSquared()) return;
        bOrbitDragged = true;
    }
    const FVector2D Delta = Cursor - *OrbitCursor;
    OrbitCursor = Cursor;
    if (bPanGesture) PanCamera(Delta);
    else OrbitCamera(Delta.X*.2,-Delta.Y*.2);
}

void AOpenLegendPlayer::EndOrbit()
{
    if (bOrbitDragged) QueueCameraSave();
    OrbitCursor.Reset();
    CameraPointerButton=EKeys::Invalid;
    bPanGesture=false;
    OrbitPress.Reset();
    bOrbitDragged = false;
}

void AOpenLegendPlayer::PressAxis(const FInputActionInstance&, EAxis Axis, bool bDown)
{
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    if (bDown && (!CanUseWorldControls() || !Steering.CanSteer() || (Attack && Attack->BlocksSteering())
        || HasWalkingModifier(FSlateApplication::Get().GetModifierKeys()))) return;
    // The action still owns admission. Use its local timestamp if the input
    // producer did not supply a raw hardware timestamp.
    if (bDown && WalkPressedAt == 0) WalkPressedAt = FPlatformTime::Cycles64();
    bKeys[static_cast<uint8>(Axis)] = bDown;
    bDirectionChanged = true;
    RefreshDirection();
}

void AOpenLegendPlayer::RefreshDirection()
{
    const FVector2D Local(int(bKeys[0]) - int(bKeys[1]), int(bKeys[3]) - int(bKeys[2]));
    const FVector2D SceneDirection = Local.GetSafeNormal().GetRotated(LookYaw);
    Direction = FVector2D(-SceneDirection.Y, SceneDirection.X);
    if (!Direction.IsNearlyZero()) Direction.Normalize();
}

void AOpenLegendPlayer::ReleaseInput()
{
    if (Scene) Scene->SetHeldReveal(false);
    EndOrbit();
    CancelPointerGesture();
    ReleaseSteering();
}

void AOpenLegendPlayer::ReleaseSteering()
{
    for (bool& Key : bKeys) Key = false;
    WalkPressedAt = 0;
    Direction = FVector2D::ZeroVector;
    bDirectionChanged = false;
    if (auto* ActiveSession = Session()) Steering.Stop(*ActiveSession, FPlatformTime::Seconds());
}

void AOpenLegendPlayer::OnApplicationActivationChanged(bool bActive)
{
    if (bWasActive == bActive) return;
    bWasActive = bActive;
    if (!bActive)
    {
        LastWorldAimCursor.Reset();
        ResetWorldHover();
        if (auto Popup=ContextPopup.Pin()) Popup->Dismiss();
        ReleaseInput();
        if (Attack) Attack->Cancel();
    }
    // Process queued withdrawals before accepting foreground input.
    if (auto* ActiveSession = Session()) ActiveSession->SetPresent(bActive);
}

void AOpenLegendPlayer::PlayerTick(float DeltaSeconds)
{
    Super::PlayerTick(DeltaSeconds);
    auto* ActiveSession = Session();
    if (!ActiveSession || !ViewCamera || !Scene) return;
    const auto Mods = FSlateApplication::Get().GetModifierKeys();
    const bool bAlt = bWasActive && Mods.IsAltDown();
    Scene->SetHeldReveal(bAlt && CanUseWorldControls());
    bool bWalkKeyHeld = Algo::AnyOf(bKeys);
    if ((bWalkKeyHeld || bAttackPointerHeld || OrbitCursor.IsSet()) && !CanUseWorldControls())
    {
        ReleaseInput();
        bWalkKeyHeld = false;
    }
    else if (bWalkKeyHeld && (HasWalkingModifier(Mods) || (Attack && Attack->BlocksSteering())))
    {
        ReleaseSteering();
        bWalkKeyHeld = false;
    }

    if (PointerPress)
    {
        FVector2D Cursor;
        UpdatePick(Cursor);
    }
    CurrentMouseCursor = Attack && Attack->IsAttackMode() && MenuPage == EOpenLegendMenuPage::Closed
        ? EMouseCursor::Crosshairs : EMouseCursor::Default;
    UpdateOrbit();
    UpdateWorldHover();
    if (bAttackPointerHeld && bWorldPointer && LastWorldAimCursor) CheckHeldAimCursor(*LastWorldAimCursor);
    UpdateAttackGuide();
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck && PointerCheck->bLoaded && !PointerCheck->bDisplayed && ContextPopup.IsValid())
        if (const auto Panel=ContextContent.Pin(); Panel && Panel->GetCachedGeometry().GetLocalSize().X>0)
            PointerCheck->bDisplayed=true;
#endif

    const double Now = FPlatformTime::Seconds();
    double StartAge = 0;
    if (bDirectionChanged && WalkPressedAt != 0)
    {
        const uint64 Sampled = FPlatformTime::Cycles64();
        if (Sampled > WalkPressedAt)
            StartAge = FMath::Min<double>(DeltaSeconds, FPlatformTime::ToSeconds64(Sampled - WalkPressedAt));
    }
    Steering.Update(*ActiveSession, Now, Direction, bWalkKeyHeld, bDirectionChanged, StartAge,
        Attack ? Attack->PendingRelease() : nullptr, AttackRenewed);
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    WalkPressedAt = 0;
    bDirectionChanged = false;
    if (!Steering.HasPose())
    {
#if !UE_BUILD_SHIPPING
        if (Showcase) Showcase->Tick(DeltaSeconds, ActiveSession, false);
#endif
        return;
    }
    FVector Foot;
    double Yaw;
    Steering.Preview(*Scene, Now, Foot, Yaw);
    Scene->DisplaySelf(Foot, Yaw);

    if (bFollowing) CameraFocus=ToScene(Foot);
    const FVector Ahead = FRotator(LookPitch, LookYaw, 0).Vector();
    const FVector Right = FRotator(0, LookYaw + 90, 0).Vector();
    const bool bShoulder = ViewAngle == ECamera::Shoulder;
    const bool bOverhead = bOrthographic;
    // Both projections of the elevated camera frame the same ground point
    // and vertical span (world-camera.ts). Follow and shoulder use a close pivot.
    const bool bElevated = ViewAngle == ECamera::Elevated;
    const double PerspectiveDistance = bElevated ? 100. * Zoom / FMath::Tan(FMath::DegreesToRadians(22.5))
        : (bShoulder ? 200. : 480.) * Zoom / 5.5;
    const double Distance = bOverhead ? FMath::Max(3200., 250. * Zoom) : PerspectiveDistance;
    const FVector Pivot = CameraFocus + FVector(0, 0, bOverhead || bElevated ? 0 : 150);
    auto* Camera = ViewCamera->GetCameraComponent();
    // With the vertical axis fixed, UE interprets OrthoWidth as a vertical span.
    // The browser's zoom is a half-height in metres at every window aspect ratio.
    if (bOverhead) Camera->SetOrthoWidth(Zoom * 200.f);
    const FVector Desired = Pivot - Ahead * Distance + (bShoulder ? 55 * Right : FVector::ZeroVector);
    const uint64 GeometryRevision = Scene->CameraGeometryRevision();
    if (!LastCameraTrace || LastCameraTrace->GeometryRevision != GeometryRevision
        || LastCameraTrace->Pivot != Pivot || LastCameraTrace->Desired != Desired)
    {
        FHitResult Obstruction;
        const bool bHit = !bOverhead && GetWorld()->SweepSingleByChannel(Obstruction, Pivot, Desired,
            FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(12));
        LastCameraTrace = FCameraTrace{Pivot, Desired, bHit ? Obstruction.Location : Desired, GeometryRevision};
    }
    const FRotator Rotation(LookPitch, LookYaw, 0);
    if (ViewCamera->GetActorLocation() != LastCameraTrace->Result || !ViewCamera->GetActorRotation().Equals(Rotation))
        ViewCamera->SetActorLocationAndRotation(LastCameraTrace->Result, Rotation);
    if (!bHasPresentedWorld && ActiveSession->GetView())
    {
        const auto Frame = Scene->OpeningFrameState();
        bOpeningFrameUnavailable = Frame == EOpenLegendOpeningFrame::Unavailable;
        if (Frame == EOpenLegendOpeningFrame::Ready)
        {
            bHasPresentedWorld = true;
            if (bWasActive) FSlateApplication::Get().SetAllUserFocusToGameViewport();
        }
    }
#if !UE_BUILD_SHIPPING
    if (Showcase)
    {
        Showcase->Tick(DeltaSeconds, ActiveSession, bHasPresentedWorld);
        if (Showcase->HasCameraOverride()) Showcase->ApplyCameraOverride(ViewCamera);
    }
#endif
}

void AOpenLegendPlayer::ApplyView()
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    const bool bWalkDestination = WalkMarker && !WalkMarker->BatchedLines.IsEmpty();
    const bool bKeepGesture = Steering.AcceptView(View, Scene, bWalkDestination);
    if (Attack && !Attack->AcceptView(View)) LastWorldAimCursor.Reset();
    if (!Steering.CanControl()) CancelPointerGesture();
    if (Scene)
    {
        const uint64 Before = Scene->CameraGeometryRevision();
        Scene->Apply(View);
        if (Before != Scene->CameraGeometryRevision()) Steering.RecheckBlockedDirection();
    }
    const FString Timeline = String(View, TEXT("saveTimeline"));
    const auto Access = Object(View, TEXT("access"));
    const FString Scope = String(Access, TEXT("scope"));
    const bool bScopeChanged = !Timeline.Equals(SelectedTimeline, ESearchCase::CaseSensitive)
        || !Scope.Equals(SelectionScope, ESearchCase::CaseSensitive);
    if (!bKeepGesture || bScopeChanged) ReleaseSteering();
    if (!View)
    {
        if (ActiveSession && ActiveSession->IsViewTemporarilyUnavailable())
        {
            if (bScopeChanged) SuspendSpeechDraft();
        }
        else
        {
            SuspendedSpeechDraft.Reset();
            ComposerDrafts.Reset();
            bLookReady = false;
            bHasPresentedWorld = false;
            bOpeningFrameUnavailable = false;
        }
    }
    if (bScopeChanged)
    {
        if (WalkMarker) WalkMarker->Flush();
        EndOrbit();
        CancelPick();
        bAttackPointerHeld = false;
        Outcome.Reset();
        ++AllowanceRequest;
        ++BuildRequest;
        AllowanceText.Reset();
        BuildDefinition.Reset();
        bPickingBuildSite = false;
        if (BuildChoices) BuildChoices->ClearChildren();
        ReplyWords.Reset();
        FailedReplyId.Reset();
        FailedReplyMessage.Reset();
        ReplyJobs.Reset();
        if (View && Receipt && !ReceiptOwnerMatches(View)) FinishReceipt();
        bCheckedReceipt = false;
        SelectedTimeline = Timeline;
        SelectionScope = Scope;
        PrivateDraftScope = String(Access, TEXT("privateDraftScope"));
        ClearSelection();
        bComposerOpen = false;
        ResetWorldHover();
    }
    if (bScopeChanged && View && MenuPage == EOpenLegendMenuPage::Allowance) ReadAllowance();
    if (bScopeChanged && View && MenuPage == EOpenLegendMenuPage::Building) ReadBuildChoices();
    UpdateDeathNotice(View);
    UpdateRecentSpeech(View);
    ApplyReplyJobs(View);
    if (!View)
    {
        bSending = false;
        return;
    }
    const bool bRestore = !bCheckedReceipt && !Receipt && !bRetainingReceipt;
    if (!bRetainingReceipt) bCheckedReceipt = true;
    if (bRestore && ActiveSession->LoadPendingReceipt(ReceiptRoute, Receipt, ReceiptHandle))
    {
        ReceiptTimeline = Timeline;
        ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
    }
    if (bScopeChanged && Receipt && !bRetainingReceipt)
    {
        ShowOutcome(TEXT("A previous request may have finished. Check its result."));
    }
    if (bScopeChanged)
    {
        if (!SameWireText(SpeechDraftOwner, PrivateDraftScope) || !SameWireText(SpeechDraftTimeline, Timeline))
            ComposerDrafts.Reset();
        SpeechDraftOwner = PrivateDraftScope;
        SpeechDraftTimeline = Timeline;
        RestoreSpeechDraft();
    }
    if (bChoosingContact && MenuPage == EOpenLegendMenuPage::InView) RefreshContactChoices(View);
    if (CatalogueKey.IsSet() && !CatalogueIsCurrent(View))
    {
        ClearSelection(true);
        ShowOfferMessage(TEXT("Actions changed. Open Actions again."));
    }
    if (!Target.IsEmpty())
    {
        const auto Body = Scene ? Scene->CurrentContact(Target) : nullptr;
        if (!Body)
        {
            ClearSelection(true);
        }
        else
        {
            TargetName = String(Body, TEXT("name"));
            const FString Revision = String(Body, TEXT("contextActionRevision"));
            if (!TargetRevision.Equals(Revision, ESearchCase::CaseSensitive))
            {
                TargetRevision = Revision;
                ++SelectionGeneration;
                ++ComposerGeneration;
                bMaySpeak = false;
                if (bComposerOpen) ReadSpeechAvailability();
                if (Choices)
                {
                    Choices->ClearChildren();
                    Choices->AddSlot().AutoHeight()[
                        SNew(STextBlock).Text(FText::FromString(TEXT("Actions changed. Select the target again.")))];
                }
            }
        }
    }
    FString RecipientLabel;
    if (bComposerOpen && !bUnaddressedSpeechDraft && !ComposerSubject(ComposerMode,DraftTarget,RecipientLabel))
    {
        bUnaddressedSpeechDraft=true;
        bMaySpeak=false;
        ComposerReason=TEXT("Choose an available addressee or target to use these words.");
    }
    if (bComposerOpen && !bUnaddressedSpeechDraft && (!SpeechAvailabilityKey || *SpeechAvailabilityKey != ReadCatalogueKey(View)
        || bSpeechControl != Steering.CanControl())) ReadSpeechAvailability();
    if (bComposerOpen) RefreshComposerPortrait(View);
    UpdateCameraOwner(View);
}

void AOpenLegendPlayer::ApplyInputMode()
{
    bShowMouseCursor = true;
    FInputModeGameAndUI Mode;
    Mode.SetHideCursorDuringCapture(false);
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Mode);
}

void AOpenLegendPlayer::SetCameraBinding(const FInputChord& Input)
{
    if (!CameraCycle || !Mapping || !AvailableCameraKey(Input.Key))
    {
        CameraBinding->SetSelectedKey(FInputChord(CameraCycleKey));
        ShowOutcome(TEXT("Choose a keyboard key that is free."));
        return;
    }
    Mapping->UnmapKey(CameraCycle, CameraCycleKey);
    CameraCycleKey = Input.Key;
    Mapping->MapKey(CameraCycle, CameraCycleKey);
    if (auto* Subsystem = ULocalPlayer::GetSubsystem<UEnhancedInputLocalPlayerSubsystem>(GetLocalPlayer()))
    {
        FModifyContextOptions Options;
        Options.bIgnoreAllPressedKeysUntilRelease = true;
        Subsystem->RequestRebuildControlMappings(Options);
    }
    GConfig->SetString(TEXT("OpenLegend.Input"), TEXT("CycleCamera"), *CameraCycleKey.ToString(), GGameUserSettingsIni);
    GConfig->Flush(false, GGameUserSettingsIni);
}

void AOpenLegendPlayer::CycleCamera()
{
    if (!CanUseWorldControls()) return;
    SelectCamera(static_cast<ECamera>((int(ViewAngle) + 1) % 3));
}

void AOpenLegendPlayer::SelectCamera(ECamera Angle)
{
    if (bAttackPointerHeld) return;
    CancelPick();
    EndOrbit();
    ViewAngle = Angle;
    if (bLookReady) QueueCameraSave();
    LookPitch = ViewAngle == ECamera::Elevated ? -FMath::RadiansToDegrees(.68) : -12;
    bOrthographic = ViewAngle == ECamera::Elevated;
    if (ViewCamera)
    {
        ViewCamera->GetCameraComponent()->SetFieldOfView(ViewAngle == ECamera::Elevated ? 45 : 70);
        ViewCamera->GetCameraComponent()->SetProjectionMode(bOrthographic
            ? ECameraProjectionMode::Orthographic : ECameraProjectionMode::Perspective);
    }
    LastCameraTrace.Reset();
}

void AOpenLegendPlayer::Escape()
{
    if (MenuPage==EOpenLegendMenuPage::Controls && bExtraCamera)
    {
        bExtraCamera=false;
        if (CameraDisclosure) FSlateApplication::Get().SetKeyboardFocus(CameraDisclosure);
    }
    else if (bPickingBuildSite) { bPickingBuildSite = false; Outcome.Reset(); ShowMenu(EOpenLegendMenuPage::Building); }
    else if (bComposerOpen) CloseWorldComposer();
    else if (PlacesPanel && PlacesPanel.Get() != &SNullWidget::NullWidget.Get()
        && DismissOpenLegendPlacesLayer(*PlacesPanel)) return;
    else if (MenuPage != EOpenLegendMenuPage::Closed) ShowMenu(EOpenLegendMenuPage::Closed);
    else if (Attack && (Attack->IsAttackMode() || Attack->CanCancel()))
    {
        EndOrbit();
        CancelPick();
        bAttackPointerHeld = false;
        if (Attack->IsAttackMode()) Attack->Toggle();
        else Attack->Cancel();
    }
    else if (OrbitCursor) EndOrbit();
    else ShowMenu(EOpenLegendMenuPage::Game);
}

bool AOpenLegendPlayer::CanPick() const
{
    return !OrbitCursor && Steering.CanControl() && CanUseWorldControls() && Scene;
}

void AOpenLegendPlayer::BeginPick()
{
    if (!CanPick()) return;
    const auto Modifier = PrimaryClickModifier();
    if (Modifier == EPrimaryClickModifier::None && Attack && Attack->IsAttackMode())
    {
        bAttackPointerHeld = true;
        LastHeldAimCursor.Reset();
        Attack->Begin(SampleAttackAim(EOpenLegendAimInput::Begin, false));
        return;
    }
    FVector2D Cursor, ScreenPosition;
    if (ReadPickCursor(Cursor, ScreenPosition))
    {
        PointerPress = ScreenPosition;
        bContextViaPrimary = Modifier == EPrimaryClickModifier::Context;
        if (Modifier == EPrimaryClickModifier::Shortcut) BeginPrimaryClick(Cursor);
    }
}

bool AOpenLegendPlayer::ReadPickCursor(FVector2D& Cursor, FVector2D& ScreenPosition, bool bCameraDrag) const
{
    auto* Client = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    auto* Viewport = Client ? Client->GetGameViewport() : nullptr;
    if (!Viewport) return false;
    if (bCameraDrag)
    {
        // The viewport seeds this from the button press and accumulates drag
        // deltas past the edges. Ordinary picking requires a screen point.
        FIntPoint DragPixels;
        Viewport->GetUnboundedMousePos(DragPixels);
        Cursor = FVector2D(DragPixels);
    }
    else if (!GetMousePosition(Cursor.X, Cursor.Y)) return false;
    // Invert FSceneViewport::UpdateCachedCursorPos for this event. Slate's drag
    // distance is in screen space; scene picking uses the original viewport pixels.
    const auto& Geometry = Viewport->GetCachedGeometry();
    const auto Scale = UE::Slate::Viewport::GetViewportLocalToPixelScale(Geometry, FVector2D(Viewport->GetSizeXY()));
    ScreenPosition = Geometry.LocalToAbsolute(Cursor / Scale);
    return true;
}

bool AOpenLegendPlayer::UpdatePick(FVector2D& Cursor)
{
    FVector2D ScreenPosition;
    if (PointerPress && CanPick() && ReadPickCursor(Cursor, ScreenPosition)
        && FVector2D::DistSquared(*PointerPress, ScreenPosition) < FSlateApplication::Get().GetDragTriggerDistanceSquared())
        return true;
    CancelPick();
    return false;
}

void AOpenLegendPlayer::CancelPick()
{
    PointerPress.Reset();
    bContextViaPrimary=false;
    bShortcutPressed = false;
    PressedBinding.Reset();
}

void AOpenLegendPlayer::CancelPointerGesture()
{
    CancelPick();
    if (bAttackPointerHeld && Attack) Attack->CancelPointer();
    bAttackPointerHeld = false;
    LastHeldAimCursor.Reset();
}

TOptional<AOpenLegendPlayer::FSelectionHit> AOpenLegendPlayer::TraceSelection(const FVector2D& Screen,
    FCollisionQueryParams* Cover) const
{
    if (!Scene) return {};
    const auto Trace = [&](bool bComplex, FHitResult& Hit)
    {
        if (!Cover) return GetHitResultAtScreenPosition(Screen, ECC_Visibility, bComplex, Hit);
        Cover->bTraceComplex = bComplex;
        return GetHitResultAtScreenPosition(Screen, ECC_Visibility, *Cover, Hit);
    };
    FHitResult Surface, Visible;
    const bool bHit = Trace(false, Surface);
    // Prefer the visible contact only when it is in front of the public cover.
    if (Trace(true, Visible)
        && (!bHit || Visible.GetComponent() == Surface.GetComponent() || Visible.Distance <= Surface.Distance))
    {
        FString Contact = Scene->ContactAt(Visible);
        if (!Contact.IsEmpty()) return FSelectionHit{ToWorld(Visible.ImpactPoint), MoveTemp(Contact), {}, {}};
        // A nearer visible surface also occludes a farther simple hit. Decorative
        // wood has no support or target ID, so hitting it cannot issue a command.
        if (!bHit || Visible.GetComponent() != Surface.GetComponent())
            return FSelectionHit{ToWorld(Visible.ImpactPoint), {}, Scene->SupportAt(Visible), Scene->BlockerAt(Visible), Visible.ImpactNormal};
    }
    if (!bHit) return {};
    return FSelectionHit{ToWorld(Surface.ImpactPoint), Scene->ContactAt(Surface),
        Scene->SupportAt(Surface), Scene->BlockerAt(Surface), Surface.ImpactNormal};
}

void AOpenLegendPlayer::ShowWalkMarker(const FSelectionHit& Hit)
{
    if (!WalkMarker)
    {
        WalkMarker = NewObject<ULineBatchComponent>(Scene);
        WalkMarker->SetupAttachment(Scene->GetRootComponent());
        WalkMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        WalkMarker->RegisterComponent();
    }
    // Match the browser's pale dashed ring, one metre across and on the
    // surface picked by the player. Depth testing keeps it behind cover.
    constexpr int32 DashCount = 10, DashSegments = 4;
    constexpr double Radius = 54.7, Lift = 3.5;
    constexpr float Duration = 1.7f;
    FVector AxisX, AxisY;
    Hit.Normal.FindBestAxisVectors(AxisX, AxisY);
    const FVector Centre = ToScene(Hit.Position) + Hit.Normal * Lift;
    const FLinearColor Color = FLinearColor(FColor(207, 223, 182));
    const auto PointAt = [&](double Angle) {
        return Centre + Radius * (FMath::Cos(Angle) * AxisX + FMath::Sin(Angle) * AxisY);
    };
    auto& Lines = WalkMarker->BatchedLines;
    Lines.Reset(DashCount * DashSegments);
    for (int32 Dash = 0; Dash < DashCount; ++Dash)
    {
        const double DashAngle = UE_DOUBLE_TWO_PI / DashCount;
        FVector Previous = PointAt(DashAngle * Dash);
        for (int32 Segment = 1; Segment <= DashSegments; ++Segment)
        {
            const FVector Next = PointAt(DashAngle * (Dash + (11. / 16.) * Segment / DashSegments));
            Lines.Emplace(Previous, Next, Color, Duration, 2.f, SDPG_World);
            Previous = Next;
        }
    }
    WalkMarker->UpdateBounds();
    WalkMarker->MarkRenderStateDirty();
}

TOptional<FOpenLegendAim> AOpenLegendPlayer::SampleAttackAim(EOpenLegendAimInput Input, bool bUseLastWorldCursor)
{
    if (!Attack || !CanPick()) return {};
    const auto* ViewportClient = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    const auto* Viewport = ViewportClient ? ViewportClient->Viewport : nullptr;
    if (!Viewport) return {};
    FVector2D Screen;
    if (bUseLastWorldCursor)
    {
        if (!LastWorldAimCursor) return {};
        Screen = *LastWorldAimCursor;
    }
    else if (!GetMousePosition(Screen.X, Screen.Y)) return {};
    const FIntPoint Size = Viewport->GetSizeXY();
    if (Screen.X < 0 || Screen.Y < 0 || Screen.X >= Size.X || Screen.Y >= Size.Y) return {};
    if (!bUseLastWorldCursor) LastWorldAimCursor = Screen;
    if (Input == EOpenLegendAimInput::Begin && !bUseLastWorldCursor) LastHeldAimCursor = Screen;
    // The world may have moved while the pointer was over a button. Re-pick the
    // last world position against today's visible scene instead of keeping its old target.
    FOpenLegendAim Aim;
    Aim.bDeliberate = Attack->UsesDeliberateAim(Input);
    const bool bFittedPick = Aim.bDeliberate && Attack->HasFittedAim() && Scene->HasFittedCombat();
    const double Range = Aim.bDeliberate || Input == EOpenLegendAimInput::Begin ? Attack->FreeAimRange() : 0;
    FVector RayStart, RayDirection;
    const bool bHasRay = (bFittedPick || Range > 0)
        && DeprojectScreenPositionToWorld(Screen.X, Screen.Y, RayStart, RayDirection);
    FCollisionQueryParams Cover;
    const auto Fitted = bHasRay && bFittedPick
        ? Scene->PickFittedCombat(RayStart, RayDirection, HitResultTraceDistance, Cover)
        : TOptional<AOpenLegendScene::FCombatPick>();
    const auto Hit = TraceSelection(Screen, bHasRay && bFittedPick ? &Cover : nullptr);
    if (Fitted && (!Hit || FMath::Square(Fitted->Distance) < FVector::DistSquared(RayStart, ToScene(Hit->Position))))
    {
        Aim.Position = Fitted->Position;
        Aim.Contact = Fitted->Contact;
        Aim.PoseReference = Fitted->PoseReference;
        Aim.DisplayedAt = Fitted->At;
    }
    else if (Hit)
    {
        Aim.Position = Hit->Position;
        Aim.Contact = Hit->Contact;
        Aim.Surface = Hit->Surface;
        Aim.Shape = Hit->Blocker;
    }
    else if (bHasRay && Range > 0)
    {
        const FVector Offset = ToScene(Scene->DisplayedAttackOrigin()) - RayStart;
        const double Along = FVector::DotProduct(Offset, RayDirection);
        const double Clearance = FMath::Square(Range * 100.0) - (Offset - RayDirection * Along).SizeSquared();
        if (Clearance < 0) return {};
        const double Distance = Along + FMath::Sqrt(Clearance);
        if (Distance <= 0) return {};
        Aim.bEmptySpace = true;
        Aim.Position = ToWorld(RayStart + Distance * RayDirection);
    }
    if (const auto Body = Scene->CurrentContact(Aim.Contact))
    {
        Aim.BodyReference = String(Body, TEXT("bodyReference"));
        const auto State = Body->TryGetField(TEXT("bodyState"));
        const FString Kind = String(Body, TEXT("kind"));
        const bool bAnimal = Kind == TEXT("animal");
        Aim.bLiving = (bAnimal || Kind == TEXT("actor")) && !Aim.BodyReference.IsEmpty()
            && (!State || State->IsNull());
        Aim.bAnimal = bAnimal && Aim.bLiving;
    }
    if (Aim.Contact.IsEmpty() && Aim.Surface.IsEmpty() && Aim.Shape.IsEmpty() && !Aim.bEmptySpace) return {};
    return Aim;
}

void AOpenLegendPlayer::CheckHeldAimCursor(const FVector2D& Cursor)
{
    if (!LastHeldAimCursor || *LastHeldAimCursor == Cursor) return;
    const auto Previous = *LastHeldAimCursor;
    LastHeldAimCursor = Cursor;
    const auto HitsSelf = [&](const FVector2D& Screen)
    {
        FVector RayStart, RayDirection;
        return DeprojectScreenPositionToWorld(Screen.X, Screen.Y, RayStart, RayDirection)
            && Scene->HitsOwnBody(RayStart, RayStart + RayDirection * HitResultTraceDistance);
    };
    if (HitsSelf(Cursor) && !HitsSelf(Previous)) CancelPointerGesture();
}

void AOpenLegendPlayer::UpdateAttackGuide()
{
    TOptional<FAimGuideCircle> Next;
    if (Attack && CanPick())
    {
        if (const auto Guide = Attack->SpreadGuide())
        {
            auto Point = Guide->FrozenPoint;
            if (!Point && bWorldPointer)
                if (const auto Aim = SampleAttackAim(EOpenLegendAimInput::DeliberateRelease, true)) Point = Aim->Position;
            if (Point)
            {
                const FVector AimTarget = ToScene(*Point);
                const FVector AimDirection = AimTarget - ToScene(Guide->Origin.Get(Scene->DisplayedAttackOrigin()));
                const double Length = AimDirection.Size();
                if (Length > UE_DOUBLE_KINDA_SMALL_NUMBER)
                    Next = FAimGuideCircle{AimTarget, AimDirection / Length,
                        Length * FMath::Tan(FMath::DegreesToRadians(Guide->RadiusDegrees))};
            }
        }
    }
    if (Next == AimCircle) return;
    AimCircle = Next;
    if (!AimCircle)
    {
        if (AimGuide) AimGuide->Flush();
        return;
    }
    if (!AimGuide)
    {
        AimGuide = NewObject<ULineBatchComponent>(Scene);
        AimGuide->SetupAttachment(Scene->GetRootComponent());
        AimGuide->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        AimGuide->RegisterComponent();
        AimGuide->SetComponentTickEnabled(false);
    }
    constexpr int32 Edges = 32;
    FVector X, Y;
    AimCircle->Forward.FindBestAxisVectors(X, Y);
    X *= AimCircle->Radius;
    Y *= AimCircle->Radius;
    FVector Previous = AimCircle->Center + X;
    auto& Lines = AimGuide->BatchedLines;
    Lines.Reset(Edges);
    for (int32 Edge = 1; Edge <= Edges; ++Edge)
    {
        const double Angle = UE_DOUBLE_TWO_PI * Edge / Edges;
        const FVector Part = AimCircle->Center + X * FMath::Cos(Angle) + Y * FMath::Sin(Angle);
        Lines.Emplace(Previous, Part, FLinearColor(FColor(207, 223, 182)), -1.f, 1.4f, SDPG_World);
        Previous = Part;
    }
    AimGuide->UpdateBounds();
    AimGuide->MarkRenderStateDirty();
}

void AOpenLegendPlayer::EndPick()
{
    if (bAttackPointerHeld && Attack)
    {
        if (!CanUseWorldControls() || !Steering.CanControl())
        {
            CancelPointerGesture();
            return;
        }
        FVector2D Cursor;
        if (GetMousePosition(Cursor.X, Cursor.Y)) CheckHeldAimCursor(Cursor);
        if (bAttackPointerHeld)
        {
            bAttackPointerHeld = false;
            LastHeldAimCursor.Reset();
            Attack->Release(SampleAttackAim(EOpenLegendAimInput::PointerRelease, false));
        }
        return;
    }
    FVector2D Cursor;
    if (!UpdatePick(Cursor)) return;
    if (bContextViaPrimary)
    {
        FVector2D Pixel,Screen;
        CancelPick();
        if (ReadPickCursor(Pixel,Screen)) OpenContextAtCursor(Pixel,Screen);
        return;
    }
    const auto Hit = TraceSelection(Cursor);
    if (bPickingBuildSite)
    {
        CancelPick();
        if (Hit && !Hit->Surface.IsEmpty()) ReviewBuildSite(Hit->Position, Hit->Surface);
        return;
    }
    if (bShortcutPressed)
    {
        EndPrimaryClick(Hit.IsSet() ? &*Hit : nullptr);
        CancelPick();
        return;
    }
    CancelPick();
    if (Hit && !Hit->Contact.IsEmpty())
    {
        OpenOffers(Hit->Contact);
        return;
    }
    if (bChoosingContact || CatalogueKey.IsSet() || !Target.IsEmpty() || bSelfContext || bGroundContext) ClearSelection();
    if (!Hit || Hit->Surface.IsEmpty()) return;
    auto Command = MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"), TEXT("move"));
    auto Destination = EncodePoint(Hit->Position);
    Destination->SetStringField(TEXT("surfaceId"), Hit->Surface);
    Command->SetObjectField(TEXT("position"), Destination);
    if (SubmitCommand(Command))
    {
        Steering.BeginWalkPresentation();
        ShowWalkMarker(*Hit);
        UE_LOG(LogOpenLegendPointer, Verbose, TEXT("Left click requested a walk"));
    }
}

bool AOpenLegendPlayer::SelectionIsCurrent(uint64 Generation) const
{
    return Generation == SelectionGeneration && !Target.IsEmpty() && Scene && Scene->CurrentContact(Target);
}

void AOpenLegendPlayer::ClearSelection(bool bKeepUnaddressedDraft)
{
    ++SelectionGeneration;
    ++ComposerGeneration;
    bChoosingContact = false;
    ListedContacts.Reset();
    ListedEntityRows.Reset();
    CatalogueKey.Reset();
    CatalogueContacts.Reset();
    CheckedCatalogueView.Reset();
    CatalogueEntityRows.Reset();
    if (bKeepUnaddressedDraft && bComposerOpen && !DraftTarget.IsEmpty() && Composer && !Composer->GetText().IsEmpty())
    {
        SaveComposerDraft();
        bUnaddressedSpeechDraft = true;
        ComposerReason = TEXT("The selected subject is no longer in view. Choose a subject again to use these words.");
    }
    if (auto Popup = ContextPopup.Pin()) Popup->Dismiss();
    ContextPopup.Reset();
    bGroundContext = false;
    bSelfContext = false;
    Target.Reset();
    TargetRevision.Reset();
    TargetName.Reset();
    DraftTarget.Reset();
    SetComposerPortraitContact({}, nullptr);
    PublicAppeal.Reset(); AppealWords.Reset(); SpeechAvailability.Reset(); RefreshAppeals();
    bMaySpeak = false;
    bReply = false;
    if (Choices) Choices->ClearChildren();
    if (!bKeepUnaddressedDraft || !bUnaddressedSpeechDraft)
    {
        ++DraftRevision;
        bUnaddressedSpeechDraft = false;
        if (Composer) Composer->SetText(FText::GetEmpty());
    }
}

void AOpenLegendPlayer::BrowseContacts()
{
    const auto* ActiveSession = Session();
    if (!ActiveSession || !Steering.CanControl() || !Scene) return;
    if (!ShowMenu(EOpenLegendMenuPage::InView)) return;
    ClearSelection(true);
    bChoosingContact = true;
    RefreshContactChoices(ActiveSession->GetView());
    if (Choices && !ListedContacts.IsEmpty())
    {
        FSlateApplication::Get().SetKeyboardFocus(Choices->GetChildren()->GetChildAt(0), EFocusCause::Navigation);
    }
}

void AOpenLegendPlayer::RefreshContactChoices(const FObject& View)
{
    if (!Choices || !Scene || !View) return;
    const auto Rows = View->TryGetField(TEXT("entities"));
    if (Rows && Rows == ListedEntityRows.Pin()) return;
    ListedEntityRows = Rows;
    auto Current = Scene->ContactChoices();
    const bool bSame = Algo::Compare(Current, ListedContacts, [](const auto& A, const auto& B)
    {
        return A.Key.Equals(B.Key, ESearchCase::CaseSensitive) && A.Value.Equals(B.Value, ESearchCase::CaseSensitive);
    });
    if (bSame) return;
    ListedContacts = MoveTemp(Current);
    Choices->ClearChildren();
    const auto& Style = FMenuStyle::Get();
    for (const auto& Entry : ListedContacts)
    {
        const FText Label = FText::FromString(Entry.Value.IsEmpty() ? TEXT("Unidentified contact") : Entry.Value);
        Choices->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
            SNew(SButton).ButtonStyle(&Style.Tile).ContentPadding(FMargin(8, 6)).HAlign(HAlign_Left).AccessibleText(Label)
            .OnClicked_Lambda([this, Id = Entry.Key]
            {
                if (bChoosingContact && Steering.CanControl()) OpenOffers(Id);
                return Done();
            })[
                SNew(STextBlock).TextStyle(&Style.Label).AutoWrapText(true).Text(Label)]];
    }
}

void AOpenLegendPlayer::BrowseActions()
{
    const auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!View || !Steering.CanControl()) return;
    if (!ShowMenu(EOpenLegendMenuPage::Actions)) return;
    ClearSelection(true);
    auto Context = MakeShared<FJsonObject>();
    Context->SetBoolField(TEXT("catalogue"), true);
    RequestOffers(MoveTemp(Context));
}

AOpenLegendPlayer::FCatalogueKey AOpenLegendPlayer::ReadCatalogueKey(const FObject& View)
{
    const auto Player = Object(View, TEXT("player"));
    return {
        NumberOr(Player, TEXT("life"), -1),
        NumberOr(Player, TEXT("knowledgeRevision"), -1),
        NumberOr(Player, TEXT("inventoryRevision"), -1),
        Bool(Object(View, TEXT("clock")), TEXT("paused"))
    };
}

bool AOpenLegendPlayer::CatalogueIsCurrent(const FObject& View)
{
    if (!CatalogueKey || !View || !Steering.CanControl()) return false;
    // Slate asks each visible row whether it can be used. Share the
    // current dependency check until the session publishes a new view.
    if (View == CheckedCatalogueView.Pin()) return true;
    if (*CatalogueKey != ReadCatalogueKey(View)) return false;
    const auto Rows = View->TryGetField(TEXT("entities"));
    // Only the contacts named by these offers need checking. A stream update
    // that shares the same entity rows needs no contact walk or menu request.
    if (!Rows || Rows != CatalogueEntityRows.Pin())
    {
        for (const auto& Contact : CatalogueContacts)
        {
            const auto Body = Scene ? Scene->CurrentContact(Contact.Key) : nullptr;
            if (!Body || !Contact.Value.Equals(String(Body, TEXT("contextActionRevision")), ESearchCase::CaseSensitive))
                return false;
        }
        CatalogueEntityRows = Rows;
    }
    CheckedCatalogueView = View;
    return true;
}

bool AOpenLegendPlayer::OffersAreCurrent(uint64 Generation)
{
    auto* ActiveSession = Session();
    return ActiveSession && Steering.CanControl() && Generation == SelectionGeneration
        && (CatalogueKey.IsSet() ? CatalogueIsCurrent(ActiveSession->GetView()) : bGroundContext || bSelfContext || SelectionIsCurrent(Generation));
}

void AOpenLegendPlayer::OpenOffers(const FString& Contact)
{
    const auto TargetBody = Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (!Session() || !TargetBody) return;
    if (!ShowMenu(EOpenLegendMenuPage::Actions)) return;
    const FString Draft = Composer && DraftTarget.Equals(Contact, ESearchCase::CaseSensitive)
        ? Composer->GetText().ToString() : FString();
    ClearSelection(true);
    if (Composer && !Draft.IsEmpty())
    {
        DraftTarget = Contact;
        Composer->SetText(FText::FromString(Draft));
    }
    Target = Contact;
    TargetName = String(TargetBody, TEXT("name"));
    TargetRevision = String(TargetBody, TEXT("contextActionRevision"));
    auto Context = MakeShared<FJsonObject>();
    Context->SetStringField(TEXT("targetId"), Contact);
    RequestOffers(MoveTemp(Context));
}

void AOpenLegendPlayer::RequestOffers(TSharedPtr<FJsonObject> Context)
{
    auto* ActiveSession = Session();
    const auto RequestView = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!RequestView || !Choices) return;
    const bool bWorldCatalogue = Bool(Context, TEXT("catalogue"));
    CatalogueKey = ReadCatalogueKey(RequestView);
    if (!Target.IsEmpty()) CatalogueContacts.Add(Target, TargetRevision);
    // A full catalogue names its contacts only in the response. Keep the
    // request's permitted rows so a late answer cannot claim a newer revision.
    const auto RequestEntities = bWorldCatalogue ? RequestView->TryGetField(TEXT("entities")) : nullptr;
    const uint64 Selection = SelectionGeneration;
    Choices->ClearChildren();
    const auto Subject = Scene ? Scene->CurrentContact(Target) : nullptr;
    const auto AddDetail = [this](const FString& Detail)
    {
        if (!Detail.IsEmpty()) Choices->AddSlot().AutoHeight().Padding(0, 2)[
            SNew(STextBlock).TextStyle(&FMenuStyle::Get().Label).Text(FText::FromString(Detail)).AutoWrapText(true)];
    };
    AddDetail(String(Subject, TEXT("description")));
    AddDetail(String(Subject, TEXT("status")));
    for (const auto& Entry : Array(Subject, TEXT("traits")))
    {
        const auto Trait = Record(Entry);
        AddDetail(String(Trait, TEXT("name")) + TEXT(" — ") + String(Trait, TEXT("description")));
    }
    for (const auto& Entry : Array(Subject, TEXT("contents")))
    {
        const auto Item = Record(Entry);
        AddDetail(String(Item, TEXT("name")) + TEXT(" × ") + FText::AsNumber(NumberOr(Item, TEXT("quantity"), 0)).ToString());
    }
    const auto Weak = TWeakObjectPtr(this);
    const auto Current = [Weak, Selection] {
        auto* Player = Weak.Get();
        return Player && Player->MenuPage == EOpenLegendMenuPage::Actions &&
            Player->CanSubmitCommand() && Player->OffersAreCurrent(Selection);
    };
    const auto Offers = MakeOpenLegendActionList({}, Current,
        [Weak, Current](FObject Choice) { if (Current()) Weak->RunWorldChoice(Choice); }, true);
    Choices->AddSlot().AutoHeight()[Offers];
    const auto ShowError = [Offers](const FString& Reason) {
        SetOpenLegendActionListResult(*Offers, {},
            Reason.IsEmpty() ? FString(TEXT("Could not load actions. Try opening them again.")) : Reason);
    };
    const bool bSent = ActiveSession->Send(TEXT("/api/actions"), MoveTemp(Context),
        [Weak, Selection, bWorldCatalogue, RequestEntities, Offers, ShowError](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || Self->MenuPage != EOpenLegendMenuPage::Actions || !Self->Choices || !Self->OffersAreCurrent(Selection)) return;
        if (Status != 200 || !Bool(Result, TEXT("ok")))
        {
            ShowError(String(Result, TEXT("message")));
            return;
        }
        TArray<FObject> Rows;
        const auto View = Self->Session()->GetView();
        const FString PlayerId = String(Object(View, TEXT("player")), TEXT("id"));
        const bool bCompareContacts = bWorldCatalogue && RequestEntities != View->TryGetField(TEXT("entities"));
        TWireStringMap<FString> RequestRevisions, ResponseRevisions;
        if (bCompareContacts && RequestEntities && RequestEntities->Type == EJson::Array)
        {
            const auto& Entities = RequestEntities->AsArray();
            RequestRevisions.Reserve(Entities.Num());
            for (const auto& Entry : Entities)
            {
                const auto Body = Record(Entry);
                RequestRevisions.Add(String(Body, TEXT("id")), String(Body, TEXT("contextActionRevision")));
            }
        }
        for (const auto& Value : Array(Object(Result, TEXT("catalogue")), TEXT("actions")))
        {
            const auto Choice = Record(Value);
            if (bWorldCatalogue)
            {
                const FString Subject = String(Choice, TEXT("targetId"));
                if (!Subject.IsEmpty() && !SameWireText(Subject, PlayerId) && !ResponseRevisions.Contains(Subject))
                {
                    const auto Body = Self->Scene ? Self->Scene->CurrentContact(Subject) : nullptr;
                    if (!Body) continue;
                    const FString Revision = String(Body, TEXT("contextActionRevision"));
                    if (bCompareContacts)
                    {
                        const auto* Previous = RequestRevisions.Find(Subject);
                        if (!Previous || !SameWireText(*Previous, Revision))
                        {
                            ShowError(TEXT("Actions changed. Open Actions again."));
                            return;
                        }
                    }
                    ResponseRevisions.Add(Subject, Revision);
                }
            }
            Rows.Add(Choice);
        }
        if (bWorldCatalogue)
        {
            // The response adds dependencies after checking the request's scope.
            Self->CatalogueContacts = MoveTemp(ResponseRevisions);
            Self->CheckedCatalogueView.Reset();
            Self->CatalogueEntityRows.Reset();
        }
        SetOpenLegendActionListResult(*Offers, MoveTemp(Rows));
    });
    if (!bSent) ShowError({});
}

void AOpenLegendPlayer::ShowOfferMessage(const FString& Message)
{
    if (Choices)
    {
        Choices->ClearChildren();
        Choices->AddSlot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Message)).AutoWrapText(true)];
    }
}

bool AOpenLegendPlayer::CanSubmitCommand() const
{
    return Steering.CanControl() && !bSending && !bRetainingReceipt && (!Receipt || ReceiptHandle.IsExpired());
}

bool AOpenLegendPlayer::SubmitCommand(TSharedPtr<FJsonObject> Command, const FString& CommandId)
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!View || !CanSubmitCommand() || ExpireReceipt()) return false;
    const FString Epoch = String(View, TEXT("commandEpoch"));
    if (Epoch.IsEmpty()) return false;
    Receipt = MakeShared<FJsonObject>();
    Receipt->SetStringField(TEXT("commandId"), CommandId.IsEmpty() ? NewId() : CommandId);
    Receipt->SetStringField(TEXT("commandEpoch"), Epoch);
    Receipt->SetObjectField(TEXT("command"), Command);
    ReceiptRoute = TEXT("/api/command/receipt");
    SubmittedDraft.Reset();
    if (String(Command, TEXT("type")) == TEXT("say")) SubmittedDraft = DraftRevision;
    return SubmitRetainedRequest(View, TEXT("/api/command"), Receipt);
}

void AOpenLegendPlayer::SuspendSpeechDraft()
{
    if (!Composer || (!bComposerOpen && DraftTarget.IsEmpty() && !bUnaddressedSpeechDraft)
        || PrivateDraftScope.IsEmpty() || SelectedTimeline.IsEmpty()) return;
    FText Text = Composer->GetText();
    if (!Text.IsEmpty())
    {
        SuspendedSpeechDraft = FSuspendedSpeechDraft{
            PrivateDraftScope, SelectedTimeline, DraftTarget, MoveTemp(Text), DraftRevision, ComposerMode};
    }
}

void AOpenLegendPlayer::RestoreSpeechDraft()
{
    if (!SuspendedSpeechDraft) return;
    const FSuspendedSpeechDraft Draft = MoveTemp(*SuspendedSpeechDraft);
    SuspendedSpeechDraft.Reset();
    if (!Composer || !Scene || !Draft.Owner.Equals(PrivateDraftScope, ESearchCase::CaseSensitive)
        || !Draft.Timeline.Equals(SelectedTimeline, ESearchCase::CaseSensitive)) return;
    ComposerMode = Draft.Mode;
    bComposerOpen = true;
    Composer->SetText(Draft.Text);
    // Restoring the same text is not a player edit. Keep the pending send
    // bound to it only if the player had not already changed that draft.
    if (SubmittedDraft && *SubmittedDraft == Draft.Revision) SubmittedDraft = DraftRevision;
    const auto Contact = Draft.Target.IsEmpty() ? nullptr : Scene->CurrentContact(Draft.Target);
    FString Label;
    if (!ComposerSubject(Draft.Mode,Draft.Target,Label))
    {
        // A new control grant or sight lease can replace a public contact.
        // Keep the player's words without assuming who they apply to.
        bUnaddressedSpeechDraft = true;
        if (!Receipt) ShowOutcome(TEXT("Choose a person to use your draft."));
        return;
    }
    DraftTarget = Draft.Target;
    Target = Contact ? Draft.Target : FString();
    TargetName = Label;
    TargetRevision = String(Contact, TEXT("contextActionRevision"));
    SetComposerPortraitContact(Target, Session()->GetView());
    if (Steering.CanControl()) ReadSpeechAvailability();
}

void AOpenLegendPlayer::ReadSpeechAvailability()
{
    const auto View=Session() ? Session()->GetView() : nullptr;
    if (!View) return;
    SpeechAvailabilityKey = ReadCatalogueKey(View);
    bSpeechControl = Steering.CanControl();
    const uint64 Selection = SelectionGeneration;
    const uint64 Draft = ++ComposerGeneration;
    SpeechAvailability.Reset(); RefreshAppeals();
    bMaySpeak = false;
    bReply = false;
    if (ComposerMode == EComposerMode::Describe)
    {
        bMaySpeak = Steering.CanControl();
        ComposerReason.Reset();
        return;
    }
    FString Route = ComposerMode == EComposerMode::Act ? TEXT("/api/player-interaction/availability?mode=act")
        : TEXT("/api/player-interaction/availability?mode=speak");
    if (!DraftTarget.IsEmpty()) Route += TEXT("&targetId=") + FGenericPlatformHttp::UrlEncode(DraftTarget);
    ComposerReason = TEXT("Checking availability…");
    const FString Unconfirmed = TEXT("Could not check availability. Reopen the text bar to try again.");
    const bool bStarted = Session()->Read(Route, [Weak = TWeakObjectPtr(this), Selection, Draft, Unconfirmed](int32, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || !Self->bComposerOpen || Self->SelectionGeneration != Selection || Self->ComposerGeneration != Draft) return;
        Self->bMaySpeak = Bool(Result, TEXT("available"));
        Self->bReply = Bool(Result, TEXT("reply"));
        Self->SpeechAvailability=Result;
        const auto Name=String(Result,TEXT("recipientName"));
        if (!Name.IsEmpty()) Self->TargetName=Name;
        Self->RefreshAppeals();
        Self->ComposerReason = String(Result, TEXT("reason"));
        if (!Self->bMaySpeak && Self->ComposerReason.IsEmpty()) Self->ComposerReason = Unconfirmed;
    });
    if (!bStarted) ComposerReason = Unconfirmed;
}

void AOpenLegendPlayer::Say()
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (View && bUnaddressedSpeechDraft)
    {
        ShowOutcome(TEXT("Choose a person to use your draft."));
        return;
    }
    FString CurrentLabel;
    if (!View || !Composer || !bComposerOpen || !CanSubmitCommand() || !bMaySpeak
        || !ComposerSubject(ComposerMode,DraftTarget,CurrentLabel)) return;
    const FString Line = Composer->GetText().ToString().TrimStartAndEnd();
    if (Line.IsEmpty()) return;
    if (ComposerMode != EComposerMode::Speak) { SubmitTypedWords(Line); return; }
    if (!bReply)
    {
        auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("say"));
        Command->SetStringField(TEXT("text"), Line);
        Command->SetStringField(TEXT("volume"), SpeechVolume);
        if (!PublicAppeal.IsEmpty())
        {
            const bool Current=Array(SpeechAvailability,TEXT("publicAppeals")).ContainsByPredicate([this,&Line](const auto& Entry) {
                const auto Row=Record(Entry);
                return SameWireText(String(Row,TEXT("id")),PublicAppeal) && SameWireText(String(Row,TEXT("text")),Line);
            });
            if (!Current) { ComposerReason=TEXT("That appeal changed. Choose it again or edit your words."); return; }
            Command->SetStringField(TEXT("publicAppeal"),PublicAppeal);
        }
        if (!DraftTarget.IsEmpty()) Command->SetStringField(TEXT("targetId"), DraftTarget);
        SubmitCommand(Command);
        return;
    }
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("npcId"), DraftTarget);
    Request->SetStringField(TEXT("volume"), SpeechVolume);
    Request->SetStringField(TEXT("text"), Line);
    SubmitConversation(TEXT("/api/chat"), Request, true);
}

void AOpenLegendPlayer::SubmitConversation(const TCHAR* Route, TSharedPtr<FJsonObject> Request, bool bSubmitDraft)
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!View || !CanSubmitCommand() || ExpireReceipt() || Receipt) return;
    const FString Id = NewId();
    Request->SetStringField(TEXT("requestId"), Id);
    Receipt = MakeShared<FJsonObject>();
    ReceiptRoute = TEXT("/api/chat/receipt");
    Receipt->SetStringField(TEXT("requestId"), Id);
    Receipt->SetStringField(TEXT("timeline"), String(View, TEXT("saveTimeline")));
    SubmittedDraft.Reset();
    if (bSubmitDraft)
    {
        SubmittedDraft = DraftRevision;
        ReplyWords = String(Request, TEXT("text"));
        FailedReplyId.Reset();
        FailedReplyMessage.Reset();
    }
    SubmitRetainedRequest(View, Route, MoveTemp(Request));
}

bool AOpenLegendPlayer::CanRetryConversation() const
{
    const auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    return !FailedReplyId.IsEmpty() && Steering.CanControl() && !bSending && !Receipt
        && Bool(Object(View, TEXT("access")), TEXT("canRetryNpcReplies"));
}

void AOpenLegendPlayer::RetryConversation()
{
    if (!CanRetryConversation()) return;
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("originalRequestId"), FailedReplyId);
    // Only the explicit player action creates a new attempt; both sends use the same receipt route.
    SubmitConversation(TEXT("/api/chat/retry"), Request, false);
}

void AOpenLegendPlayer::ApplyReplyJobs(const FObject& View)
{
    if (PendingJob.IsEmpty() || !ReceiptOwnerMatches(View)) return;
    const auto Ai = Object(View, TEXT("ai"));
    const auto Jobs = Ai ? Ai->TryGetField(TEXT("jobs")) : nullptr;
    if (!Jobs || Jobs == ReplyJobs.Pin()) return;
    ReplyJobs = Jobs;
    // Match only our acknowledged request. If it leaves the recent list,
    // the original receipt remains available through Check result.
    for (const auto& Entry : Array(Ai, TEXT("jobs")))
    {
        const auto Job = Record(Entry);
        if (String(Job, TEXT("id")).Equals(PendingJob, ESearchCase::CaseSensitive))
        {
            FinishReply(String(Job, TEXT("status")), String(Job, TEXT("message")));
            return;
        }
    }
}

bool AOpenLegendPlayer::FinishReply(const FString& Status, const FString& Message)
{
    const bool bFailed = Status == TEXT("failed");
    if (!bFailed && Status != TEXT("completed") && Status != TEXT("cancelled") && Status != TEXT("stale"))
        return false;
    if (bFailed && ReceiptRoute == TEXT("/api/chat/receipt"))
    {
        FailedReplyId = PendingJob;
        FailedReplyMessage = Message;
    }
    ShowOutcome(Message.IsEmpty() && Status == TEXT("completed") ? TEXT("Reply completed.") : Message);
    FinishReceipt();
    return true;
}

bool AOpenLegendPlayer::SubmitRetainedRequest(const FObject& View, const TCHAR* Route, TSharedPtr<FJsonObject> Body)
{
    const auto Access = Object(View, TEXT("access"));
    ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
    ReceiptTimeline = String(View, TEXT("saveTimeline"));
    bRetainingReceipt = Session()->StorePendingReceiptAsync(ReceiptRoute, *Receipt,
        [Weak = TWeakObjectPtr(this), Original = Receipt, Scope = String(Access, TEXT("scope")),
            Epoch = String(View, TEXT("commandEpoch")), Route, Body = MoveTemp(Body)](FOpenLegendReceiptHandle Handle) mutable
        {
            if (auto* Self = Weak.Get())
            {
                Self->bRetainingReceipt = false;
                if (Self->Receipt == Original)
                {
                    const auto* Owner = Self->Session();
                    const auto Current = Owner ? Owner->GetView() : nullptr;
                    // A durable record can finish after control or the world has changed.
                    // Send only in the exact permission cut that supplied the intention.
                    const bool bCurrent = Self->ReceiptOwnerMatches(Current) && Self->Steering.CanControl()
                        && SameWireText(Scope, String(Object(Current, TEXT("access")), TEXT("scope")))
                        && SameWireText(Epoch, String(Current, TEXT("commandEpoch")));
                    const bool bWalk = String(Object(Original, TEXT("command")), TEXT("type")) == TEXT("move");
                    if (bCurrent && !Handle.IsExpired())
                    {
                        Self->ReceiptHandle = MoveTemp(Handle);
                        if (Self->SendRetainedRequest(Route, MoveTemp(Body))) return;
                    }
                    else
                    {
                        Self->FinishReceipt();
                        if (bCurrent) Self->ShowOutcome(TEXT("Could not keep the request for recovery. Try again."));
                    }
                    if (bWalk && Self->WalkMarker) Self->WalkMarker->Flush();
                }
            }
            UOpenLegendSession::ClearPendingReceipt(Handle);
        });
    if (bRetainingReceipt) return true;
    FinishReceipt();
    ShowOutcome(TEXT("Could not keep the request for recovery. Try again."));
    return false;
}

bool AOpenLegendPlayer::SendRetainedRequest(const TCHAR* Route, TSharedPtr<FJsonObject> Body)
{
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck) ++PointerCheck->Commands;
#endif
    auto* ActiveSession = Session();
    bSending = ActiveSession && ActiveSession->Send(Route, MoveTemp(Body),
        [Weak = TWeakObjectPtr(this), Original = Receipt](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->Receipt == Original) Self->FinishRequest(Status, Result);
        });
    if (bSending)
    {
        Outcome.Reset();
        const bool bWalk = String(Object(Receipt, TEXT("command")), TEXT("type")) == TEXT("move");
        PendingNoticeAt = bWalk ? 0 : FPlatformTime::Seconds() + 0.5;
        return true;
    }
    FinishReceipt();
    ShowOutcome(TEXT("Could not send the request. Try again."));
    return false;
}

bool AOpenLegendPlayer::ShowsPendingNotice() const
{
    return bSending && PendingNoticeAt > 0 && FPlatformTime::Seconds() >= PendingNoticeAt;
}

void AOpenLegendPlayer::ShowOutcome(FString Text)
{
    Outcome = MoveTemp(Text);
    constexpr double NoticeSeconds = 6; // Match the browser's world notice lifetime.
    OutcomeUntil = FPlatformTime::Seconds() + NoticeSeconds;
}

bool AOpenLegendPlayer::HasVisibleOutcome() const
{
    return !Outcome.IsEmpty() && (bPickingBuildSite || Receipt || FPlatformTime::Seconds() < OutcomeUntil);
}

bool AOpenLegendPlayer::ReceiptOwnerMatches(const FObject& View) const
{
    return View && String(View, TEXT("saveTimeline")).Equals(ReceiptTimeline, ESearchCase::CaseSensitive)
        && String(Object(View, TEXT("access")), TEXT("commandRecoveryScope"))
            .Equals(ReceiptOwner, ESearchCase::CaseSensitive);
}

bool AOpenLegendPlayer::ExpireReceipt()
{
    if (!Receipt || !ReceiptHandle.IsExpired()) return false;
    FinishReceipt();
    ShowOutcome(TEXT("The original result could not be confirmed. Your game may already reflect it."));
    return true;
}

void AOpenLegendPlayer::FinishReceipt()
{
    UOpenLegendSession::ClearPendingReceipt(ReceiptHandle);
    ReceiptHandle = {};
    Receipt.Reset();
    bSending = false;
    PendingJob.Reset();
    if (FailedReplyId.IsEmpty()) ReplyWords.Reset();
    SubmittedDraft.Reset();
}

void AOpenLegendPlayer::FinishRequest(int32 Status, const FObject& Result)
{
    bSending = false;
    const FObject Original = ReceiptRoute == TEXT("/api/command/receipt") ? Receipt : nullptr;
    const FString Message = String(Result, TEXT("message"));
    if (Status == 0 || Status >= 500 || !Result)
    {
        ShowOutcome(TEXT("The result is unconfirmed. Check the original request."));
        if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
        return;
    }
    const FString State = String(Result, TEXT("status"));
    const FString Code = String(Result, TEXT("code"));
    if (State == TEXT("unknown") || Code == TEXT("unconfirmed")
        || Code == TEXT("expired") || Code == TEXT("idempotency-conflict"))
    {
        ShowOutcome(Message.IsEmpty() ? TEXT("The result is unconfirmed. Check the original request.") : Message);
        if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
        return;
    }
    const FString Job = String(Result, TEXT("jobId"));
    if (!Job.IsEmpty())
    {
        PendingJob = Job;
        FailedReplyId.Reset();
        FailedReplyMessage.Reset();
    }
    const FString JobStatus = String(Result, TEXT("jobStatus"));
    const bool bAccepted = Bool(Result, TEXT("ok")) || !JobStatus.IsEmpty();
    const bool bWalk = String(Object(Original, TEXT("command")), TEXT("type")) == TEXT("move");
    if (bAccepted && bWalk) Outcome.Reset();
    else
    {
        if (bWalk && WalkMarker) WalkMarker->Flush();
        ShowOutcome(Message.IsEmpty() ? (bAccepted ? TEXT("Request accepted.") : TEXT("Request refused.")) : Message);
    }
    if (bAccepted && Composer && SubmittedDraft && *SubmittedDraft == DraftRevision)
    {
        bUnaddressedSpeechDraft = false;
        ComposerDrafts.Remove(ComposerDraftKey());
        Composer->SetText(FText::GetEmpty());
        SubmittedDraft.Reset();
    }
    if (JobStatus == TEXT("queued") || JobStatus == TEXT("judging") || JobStatus == TEXT("generating"))
    {
        // The final stream update can arrive before this HTTP response.
        ReplyJobs.Reset();
        if (const auto* ActiveSession = Session()) ApplyReplyJobs(ActiveSession->GetView());
        return;
    }
    if (!PendingJob.IsEmpty() && FinishReply(JobStatus, Message)) return;
    FinishReceipt();
    if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
}

void AOpenLegendPlayer::ShowConversationReceipt()
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (bSending || bRetainingReceipt || !Receipt || !ReceiptOwnerMatches(View) || ExpireReceipt()) return;
    bSending = ActiveSession->Send(ReceiptRoute, Receipt, [Weak = TWeakObjectPtr(this), Lookup = Receipt](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        // The ordered stream may already have resolved this exact request.
        if (!Self || Self->Receipt != Lookup) return;
        Self->bSending = false;
        const FString State = String(Result, TEXT("status"));
        const bool bCurrent = Status == 200 && String(Result, TEXT("scope"))
            .Equals(Self->SelectionScope, ESearchCase::CaseSensitive);
        if (bCurrent && State == TEXT("resolved"))
        {
            if (const auto Original = Object(Result, TEXT("result")))
            {
                Self->FinishRequest(Status, Original);
                return;
            }
        }
        FString Notice = bCurrent ? String(Result, TEXT("message")) : FString();
        if (Notice.IsEmpty()) Notice = TEXT("The original result is still unconfirmed.");
        Self->ShowOutcome(MoveTemp(Notice));
        if (bCurrent && (State == TEXT("expired") || State == TEXT("unavailable"))) Self->FinishReceipt();
    });
    ShowOutcome(bSending ? TEXT("Checking the original result…") : TEXT("Could not check the result. Try again."));
}

void AOpenLegendPlayer::CancelConversation()
{
    auto* ActiveSession = Session();
    if (!ActiveSession || !ActiveSession->GetView()) return;
    if (PendingJob.IsEmpty())
    {
        ShowOutcome(Receipt && ReceiptRoute == TEXT("/api/chat/receipt")
            ? TEXT("Check the original result before cancelling its reply.")
            : TEXT("There is no pending reply to cancel."));
        return;
    }
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("jobId"), PendingJob);
    const bool bStarted = ActiveSession->Send(TEXT("/api/ai/cancel"), Request,
        [Weak = TWeakObjectPtr(this), Job = PendingJob](int32, FObject Result)
    {
        if (auto* Self = Weak.Get(); Self && Self->PendingJob.Equals(Job, ESearchCase::CaseSensitive))
        {
            FString Notice = String(Result, TEXT("message"));
            if (Notice.IsEmpty()) Notice = TEXT("Cancellation is unconfirmed. Check the original result.");
            Self->ShowOutcome(MoveTemp(Notice));
        }
    });
    if (!bStarted) ShowOutcome(TEXT("Could not request cancellation. Try again."));
}

FText AOpenLegendPlayer::HudLine() const
{
    const auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!View) return FText::FromString(SessionStatus.IsEmpty() ? TEXT("Opening the world…") : SessionStatus);
    if (!bHasPresentedWorld) return FText::FromString(bOpeningFrameUnavailable
        ? TEXT("The scene could not load. Sign out to try again.") : TEXT("Preparing the scene…"));
    FString Top = String(Object(View, TEXT("presentation")), TEXT("worldName"));
    if (!TargetName.IsEmpty()) Top += TEXT("  |  ") + TargetName;
    if (Bool(Object(View, TEXT("access")), TEXT("controlledElsewhere")))
        Top += TEXT("\nAnother session controls this character.");
    if (!Outcome.IsEmpty()) Top += TEXT("\n") + Outcome;
    return FText::FromString(Top);
}

void AOpenLegendPlayer::UpdateRecentSpeech(const FObject& View)
{
    const auto SharedEvents = View ? View->TryGetField(TEXT("events")) : nullptr;
    if (SharedEvents && SpeechEvents.Pin() == SharedEvents) return;
    SpeechEvents = SharedEvents;
    LatestSpeech = FText::GetEmpty();
    const auto& Events = Array(View, TEXT("events"));
    for (int Index = Events.Num() - 1; Index >= 0; --Index)
    {
        const auto Event = Record(Events[Index]);
        const auto Speech = Object(Event, TEXT("speech"));
        const FString Perception = String(Speech, TEXT("perception"));
        if (Perception != TEXT("heard") && Perception != TEXT("self")) continue;
        bool bDisplay = true;
        const auto Presentation = Object(Event, TEXT("presentation"));
        if (Presentation && Presentation->TryGetBoolField(TEXT("displayToPlayer"), bDisplay) && !bDisplay)
            continue;
        const FString Line = String(Object(Event, TEXT("speechPresentation")), TEXT("personalText"));
        if (Line.IsEmpty()) continue;
        LatestSpeech = FText::FromString(Line);
        return;
    }
}

void AOpenLegendPlayer::TogglePause()
{
    auto* ActiveSession = Session();
    const auto View = ActiveSession ? ActiveSession->GetView() : nullptr;
    if (!View || MenuPage != EOpenLegendMenuPage::Game || !Bool(Object(View, TEXT("access")), TEXT("canPauseWorld"))) return;
    auto Request = MakeShared<FJsonObject>();
    Request->SetBoolField(TEXT("paused"), !Bool(Object(View, TEXT("clock")), TEXT("paused")));
    ReleaseInput();
    ActiveSession->Send(TEXT("/api/control"), Request, [Weak = TWeakObjectPtr(this)](int32, FObject Result)
    {
        if (auto* Self = Weak.Get())
            Self->ShowOutcome(Bool(Result, TEXT("ok")) ? FString() : String(Result, TEXT("message")));
    });
}
