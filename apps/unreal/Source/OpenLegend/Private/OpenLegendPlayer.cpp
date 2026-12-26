#include "OpenLegendPlayer.h"
#include "OpenLegendShowcase.h"
#include "OpenLegendSettings.h"
#include "Net/OpenLegendWire.h"
#include "OpenLegendPreferences.h"
#include "OpenLegendReading.h"
#include "Framework/Application/IMenu.h"
#include "OpenLegendActions.h"
#include "OpenLegendArt.h"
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
#include "Engine/Engine.h"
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
#include "OpenLegendCrafting.h"
#include "OpenLegendScene.h"
#include "OpenLegendNotes.h"
#include "OpenLegendPlaces.h"
#include "OpenLegendReading.h"
#include "OpenLegendTrade.h"
#include "TimerManager.h"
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
#include "Widgets/Views/SListView.h"

using namespace OpenLegend;

namespace
{
    FString NewId()
    {
        return FGuid::NewGuid().ToString(EGuidFormats::DigitsWithHyphensLower);
    }

    // Only Rust's explicit refusal before admission settles a 503. A failed
    // receipt lookup never reaches this decoder as the original result.
    bool HasGameplayResult(int32 Status, const FObject& Result, bool& bAccepted)
    {
        if (Status <= 0 || !Result || !Result->TryGetBoolField(TEXT("ok"), bAccepted)) return false;
        const auto Code = String(Result, TEXT("code"));
        if (Status >= 500) return Status == 503 && !bAccepted && SameWireText(Code, TEXT("deferred"));
        return (!bAccepted || (Status >= 200 && Status < 300)) && !Code.IsEmpty()
            && Code != TEXT("unconfirmed") && Code != TEXT("expired") && Code != TEXT("idempotency-conflict")
            && String(Result, TEXT("status")) != TEXT("unknown");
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

    bool IsWalkStop(const FOpenLegendSteering& Steering, const FObject& View, const FObject& Command)
    {
        const auto Action = String(Command, TEXT("expectedActionId"));
        if (!Action.IsEmpty()) return Steering.OwnsWalk(Action);
        // The general Stop control uses an opaque work reference. Only its
        // current offer may act on a walk owned by this controller.
        const auto Work = String(Command, TEXT("expectedWork"));
        const auto Player = Object(View, TEXT("player"));
        if (Work.IsEmpty() || !Steering.OwnsWalk(String(Object(Player, TEXT("action")), TEXT("id")))) return false;
        for (const auto& Entry : Array(Player, TEXT("controls")))
        {
            const auto Current = Object(Record(Entry), TEXT("command"));
            if (SameWireText(Work, String(Current, TEXT("expectedWork")))) return true;
        }
        return false;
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
    PreferencesListener = OpenLegendPreferences::Loaded().AddUObject(this, &AOpenLegendPlayer::ApplySavedPreferences);
#if UE_BUILD_DEBUG || UE_BUILD_DEVELOPMENT
    GEngine->SetEngineStat(GetWorld(), GetWorld()->GetGameViewport(), TEXT("FPS"), true);
#endif
    Scene = GetWorld()->SpawnActor<AOpenLegendScene>();
    ViewCamera = GetWorld()->SpawnActor<ACameraActor>();
    if (ViewCamera)
    {
        ViewCamera->GetCameraComponent()->SetFieldOfView(70);
        ViewCamera->GetCameraComponent()->SetConstraintAspectRatio(false);
        ViewCamera->GetCameraComponent()->bOverrideAspectRatioAxisConstraint = true;
        ViewCamera->GetCameraComponent()->SetAspectRatioAxisConstraint(AspectRatio_MaintainYFOV);
        // Scalability limits alone leave water and ambient shadows at the
        // camera's medium defaults. World units keep contacts the same size
        // on the close and elevated approaches.
        auto& Image = ViewCamera->GetCameraComponent()->PostProcessSettings;
        Image.bOverride_ScreenSpaceReflectionQuality = true;
        Image.ScreenSpaceReflectionQuality = 100.f;
        Image.bOverride_AmbientOcclusionQuality = true;
        Image.AmbientOcclusionQuality = 100.f;
        Image.bOverride_AmbientOcclusionIntensity = true;
        Image.AmbientOcclusionIntensity = .78f;
        Image.bOverride_AmbientOcclusionRadiusInWS = true;
        Image.AmbientOcclusionRadiusInWS = true;
        Image.bOverride_AmbientOcclusionRadius = true;
        Image.AmbientOcclusionRadius = 48.f;
        SetViewTarget(ViewCamera);
    }
    if (auto* SessionOwner = Session())
    {
        SpeechListener = SessionOwner->OnSpeechView.AddWeakLambda(this, [this, SessionOwner](const FObject& View)
        {
            Voices.Observe(View, SessionOwner->GetViewReset(), bWasActive);
        });
        ViewListener = SessionOwner->OnViewChanged.AddUObject(this, &AOpenLegendPlayer::ApplyView);
        StatusListener = SessionOwner->OnStatusChanged.AddWeakLambda(this, [this](const FText& Status)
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
        if (!Origin.IsEmpty()) SessionOwner->Connect(Origin, World);
        else SessionStatus = TEXT("Choose a configured Open Legend installation.");
    }
    BuildHud();
    // Initial loading may finish between input setup and this listener's registration.
    ApplySavedPreferences();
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
    Voices.Stop();
    SaveComposerDraft();
    SuspendReceiptChecks();
    OpenLegendPreferences::Loaded().Remove(PreferencesListener);
    if (FSlateApplication::IsInitialized())
    {
        FSlateApplication::Get().OnApplicationActivationStateChanged().Remove(ActivationListener);
        // These menus have their own viewport attachment. Dismiss them before
        // detaching the HUD, without sending focus back to the retiring player.
        const auto Popup = ContextPopup.Pin();
        ContextPopup.Reset();
        ContextContent.Reset();
        if (Popup) Popup->Dismiss();
        if (QuickSlots && QuickSlots.Get() != &SNullWidget::NullWidget.Get()) DismissOpenLegendQuickSlotPicker(*QuickSlots);
    }
    ReleaseInput();
    ClearBoundaryBuildPresentation();
    if (BoundaryBuildOutline) BoundaryBuildOutline->DestroyComponent();
    SaveCameraPreferences();
    if (Attack) Attack->Cancel();
    if (auto* SessionOwner = Session())
    {
        SessionOwner->SetPresent(false);
        SessionOwner->OnSpeechView.Remove(SpeechListener);
        SessionOwner->OnViewChanged.Remove(ViewListener);
        SessionOwner->OnStatusChanged.Remove(StatusListener);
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
    auto Bind = [&](const FKey& Key, void (AOpenLegendPlayer::*Action)())
    {
        auto* Binding = NewObject<UInputAction>(Mapping);
        Mapping->MapKey(Binding, Key);
        Input->BindAction(Binding, ETriggerEvent::Started, this, Action);
    };
    const FString SavedBinding = OpenLegendPreferences::String(TEXT("Input.CycleCamera"));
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
    ReleaseSteering();
    Super::FlushPressedKeys();
}

bool AOpenLegendPlayer::InputKey(const FInputKeyEventArgs& Params)
{
    if (bPickingBuildSite && (Params.Event == IE_Pressed || Params.Event == IE_Repeat)
        && BuildPlacementKey(Params.Key, Params.Event == IE_Repeat)) return true;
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
            if (Params.Key == EKeys::V && Voices.HasPlayback())
            {
                Voices.Stop();
                return true;
            }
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
        if (Params.Key == EKeys::SpaceBar && !bShift && !HasWalkingModifier(Mods)
            && !bPickingBuildSite && !PointerPress && !OrbitCursor && !bAttackPointerHeld
            && (!StorageOffer || !StorageOffer->HasKeyboardFocus()) && CanStopLocomotion())
            return StopLocomotion();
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
    bool bHandledWalk = false;
    if (Params.Event == IE_Pressed || Params.Event == IE_Released)
    {
        const auto Keys = WalkingKeys();
        if (const auto* Key = Algo::Find(Keys, Params.Key))
            bHandledWalk = WalkKeyChanged(int32(Key - Keys.GetData()), Params.Event == IE_Pressed, Params.EventTimestamp);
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
            FVector2D Cursor;
            const bool Click = Params.Key == EKeys::RightMouseButton && OrbitPress.IsSet() && !bOrbitDragged && CanUseWorldControls() && GetMousePosition(Cursor.X, Cursor.Y);
            if (bOrbitDragged)
                UE_LOG(LogOpenLegendPointer,Verbose,TEXT("Right drag released; camera changed yaw %.2f pitch %.2f"),
                    FRotator::NormalizeAxis(LookYaw-OrbitAngles.X),LookPitch-OrbitAngles.Y);
            EndOrbit();
            if (Click) OpenContextAtCursor(Cursor, FSlateApplication::Get().GetCursorPos());
        }
    }
    return Super::InputKey(Params) || bHandledWalk;
}

bool AOpenLegendPlayer::WouldUseKeyboard() const
{
    const auto Focus = FSlateApplication::IsInitialized() ? FSlateApplication::Get().GetKeyboardFocusedWidget() : nullptr;
    if (Focus && (Focus->GetType() == TEXT("SEditableText") || Focus->GetType() == TEXT("SMultiLineEditableText"))) return false;
    return bWasActive && (!Attack || !Attack->BlocksSteering())
        && !bComposerOpen && (!Composer || !Composer->HasKeyboardFocus())
        && (!ReadingPanel || !ReadingPanel->HasFocusedDescendants())
        && (!ReadingPanel || ReadingPanel.Get() == &SNullWidget::NullWidget.Get() || !OpenLegendInventoryWindowOwnsFocus(*ReadingPanel))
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
    ResetPreparedPointCursor();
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

bool AOpenLegendPlayer::WalkKeyChanged(int32 Axis, bool bDown, uint64 EventTimestamp)
{
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    if (bKeys[Axis] == bDown) return false;
    const bool bTakeOverWalk = bDown && !Steering.TakingOverWalk() && Steering.HasWalkToReplace();
    if (!CanUseWorldControls() || HasWalkingModifier(FSlateApplication::Get().GetModifierKeys())
        || (Attack && Attack->BlocksSteering())
        || (!bTakeOverWalk && !Steering.CanSteer()))
    {
        const bool bWasHeld = bKeys[Axis];
        if (bWasHeld) ReleaseSteering();
        return bWasHeld;
    }
    auto* SessionOwner = Session();
    if (!SessionOwner) return false;
    // Use physical event times even if an entire tap falls between game frames.
    const double Now = FPlatformTime::Seconds();
    const double SampleAt = EventTimestamp
        ? FMath::Min(Now, FPlatformTime::ToSeconds64(EventTimestamp) + FPlatformTime::GetSecondsTimeOffset()) : Now;
    if (bTakeOverWalk && !Steering.BeginWalkTakeover(SampleAt)) return false;
    if (bDown)
    {
        EndStorage({}, false);
        ClearWalkMarker();
        EndRowOfWork({});
    }
    bKeys[Axis] = bDown;
    RefreshDirection();
    Steering.CaptureKeyDirection(*SessionOwner, Scene, SampleAt, Direction);
    return true;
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
    ResetPreparedPointCursor();
    ReleaseSteering();
}

void AOpenLegendPlayer::ClearHeldKeys()
{
    for (bool& Key : bKeys) Key = false;
    Direction = FVector2D::ZeroVector;
}

void AOpenLegendPlayer::ReleaseSteering()
{
    ClearHeldKeys();
    if (auto* SessionOwner = Session()) Steering.Stop(*SessionOwner, FPlatformTime::Seconds());
}

void AOpenLegendPlayer::OnApplicationActivationChanged(bool bActive)
{
    if (bWasActive == bActive) return;
    if (!bActive) bWasActive = false;
    if (bActive) RefreshSystemGlassMotion();
    if (!bActive)
    {
        Voices.Stop();
        LastWorldAimCursor.Reset();
        LastWorldAim.Reset();
        ResetWorldHover();
        if (auto Popup=ContextPopup.Pin()) Popup->Dismiss();
        ReleaseInput();
        if (Attack) Attack->Cancel();
    }
    // Drain speech received while hidden before admitting new foreground turns.
    if (auto* SessionOwner = Session()) SessionOwner->SetPresent(bActive);
    bWasActive = bActive;
}

void AOpenLegendPlayer::PlayerTick(float DeltaSeconds)
{
    Super::PlayerTick(DeltaSeconds);
    auto* SessionOwner = Session();
    if (!SessionOwner || !ViewCamera || !Scene) return;
    Voices.Tick(*this, *ViewCamera, *SessionOwner, bWasActive);
    if (Voices.HasMisses() && ReadingPanel && OpenLegendShowingEvents(*ReadingPanel)) Voices.Dismiss();
    auto& Slate = FSlateApplication::Get();
    if (Attack && AttackReviewPanel && bWasActive)
    {
        // Wait for Slate to expose the panel, and leave subsequent Tab navigation alone.
        if (Attack->BlocksSteering())
        {
            if ((!bAttackReviewFocused || !AttackReviewPanel->HasFocusedDescendants())
                && bHasPresentedWorld && DeathMessage.IsEmpty())
            {
                const auto Focus = Attack->CanCancel() ? AttackReviewCancel : nullptr;
                const auto PreviousFocus = Slate.GetKeyboardFocusedWidget();
                if (Focus && Slate.SetKeyboardFocus(Focus))
                {
                    if (!bAttackReviewFocused) AttackReviewPreviousFocus = PreviousFocus;
                    bAttackReviewFocused = true;
                }
            }
        }
        else if (bAttackReviewFocused)
        {
            bAttackReviewFocused = false;
            const auto PreviousFocus = AttackReviewPreviousFocus.Pin();
            AttackReviewPreviousFocus.Reset();
            if (bHasPresentedWorld && DeathMessage.IsEmpty()
                && (AttackReviewPanel->HasFocusedDescendants() || !Slate.GetKeyboardFocusedWidget())
                && (!PreviousFocus || !Slate.SetKeyboardFocus(PreviousFocus)))
                Slate.SetAllUserFocusToGameViewport();
        }
    }
    const auto Mods = Slate.GetModifierKeys();
    const bool bAlt = bWasActive && Mods.IsAltDown();
    Scene->SetHeldReveal(bAlt && CanUseWorldControls());
    const bool bWalkKeyHeld = Algo::AnyOf(bKeys) || Steering.TakingOverWalk();
    if ((bWalkKeyHeld || Steering.HasUnsettledInput() || bAttackPointerHeld || OrbitCursor.IsSet()) && !CanUseWorldControls())
    {
        ReleaseInput();
    }
    else if (bWalkKeyHeld && (HasWalkingModifier(Mods) || (Attack && Attack->BlocksSteering())))
    {
        ReleaseSteering();
    }

    if (PointerPress)
    {
        FVector2D Cursor;
        UpdatePick(Cursor);
    }
    CurrentMouseCursor = (bPickingBuildSite || (Attack && Attack->IsAttackMode())) && MenuPage == EOpenLegendMenuPage::Closed
        ? EMouseCursor::Crosshairs : EMouseCursor::Default;
    UpdateOrbit();
    if (bPickingBuildSite) ResetWorldHover();
    else UpdateWorldHover();
    if (bAttackPointerHeld && bWorldPointer && LastWorldAimCursor) CheckHeldAimCursor(*LastWorldAimCursor);
    UpdateAttackGuide();
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck && PointerCheck->bLoaded && !PointerCheck->bDisplayed && ContextPopup.IsValid())
        if (const auto Panel=ContextContent.Pin(); Panel && Panel->GetCachedGeometry().GetLocalSize().X>0)
            PointerCheck->bDisplayed=true;
#endif

    const double Now = FPlatformTime::Seconds();
    if (Storage && Storage->Page) PresentStoragePage();
    Steering.Update(*SessionOwner, Now, Direction,
        Attack ? Attack->PendingRelease() : nullptr, AttackRenewed);
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    if (WalkMarkerIntent && !Steering.KeepsDestinationMarker(WalkMarkerIntent, Now)) ClearWalkMarker();
    if (!Steering.HasPose())
    {
#if !UE_BUILD_SHIPPING
        if (Showcase) Showcase->Tick(DeltaSeconds, SessionOwner, false);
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
        : (bShoulder ? 288. : 480.) * Zoom / 5.5;
    const double Distance = bOverhead ? FMath::Max(3200., 250. * Zoom) : PerspectiveDistance;
    const FVector Pivot = CameraFocus + FVector(0, 0, bOverhead || bElevated ? 0 : 150);
    auto* Camera = ViewCamera->GetCameraComponent();
    // With the vertical axis fixed, UE interprets OrthoWidth as a vertical span.
    // The browser's zoom is a half-height in metres at every window aspect ratio.
    if (bOverhead) Camera->SetOrthoWidth(Zoom * 200.f);
    const FVector Desired = Pivot - Ahead * Distance + (bShoulder ? 55 * Right : FVector::ZeroVector);
    const uint64 GeometryRevision = Scene->CameraBlockersRevision();
    const FString Worked = Scene->OwnWorkedScenery();
    if (!LastCameraTrace || LastCameraTrace->GeometryRevision != GeometryRevision || !SameWireText(LastCameraTrace->Worked, Worked)
        || LastCameraTrace->Pivot != Pivot || LastCameraTrace->Desired != Desired)
    {
        FHitResult Obstruction;
        FCollisionQueryParams Query;
        const auto Sweep = [&] { return GetWorld()->SweepSingleByChannel(Obstruction, Pivot, Desired,
            FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(12), Query); };
        bool bHit = !bOverhead && Sweep();
        // The branches of the tree being cut reach round its cutter and would hold the camera
        // in their hood. A tree is drawn in several batches, and others share them meanwhile.
        while (bHit && !Worked.IsEmpty() && SameWireText(Scene->SceneryOf(Obstruction), Worked))
        {
            Query.AddIgnoredComponent(Obstruction.GetComponent());
            bHit = Sweep();
        }
        LastCameraTrace = FCameraTrace{Pivot, Desired, bHit ? Obstruction.Location : Desired, GeometryRevision, Worked};
    }
    const FRotator Rotation(LookPitch, LookYaw, 0);
    if (ViewCamera->GetActorLocation() != LastCameraTrace->Result || !ViewCamera->GetActorRotation().Equals(Rotation))
        ViewCamera->SetActorLocationAndRotation(LastCameraTrace->Result, Rotation);
    UpdateBuildPlacement();
    if (!bHasPresentedWorld && SessionOwner->GetView())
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
        Showcase->Tick(DeltaSeconds, SessionOwner, bHasPresentedWorld);
        if (Showcase->HasCameraOverride()) Showcase->ApplyCameraOverride(ViewCamera);
    }
#endif
}

void AOpenLegendPlayer::ApplyView()
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    const bool bKeepGesture = Steering.AcceptView(View, Scene,
        SessionOwner ? SessionOwner->BufferedWalkCuts() : TConstArrayView<FOpenLegendWalkCut>{});
    if (Attack && !Attack->AcceptView(View))
    {
        LastWorldAimCursor.Reset();
        LastWorldAim.Reset();
    }
    if (!Steering.CanControl()) CancelPointerGesture();
    if (Scene)
    {
        const uint64 Before = Scene->CameraGeometryRevision();
        Scene->Apply(View);
        Scene->ShowWork(View);
        if (Before != Scene->CameraGeometryRevision()) Steering.RecheckBlockingGeometry();
    }
    UpdateStorage(View);
    UpdatePieceWalk(View);
    TellWhyWorkStopped(View);
    UpdateWallWork(View);
    const FString Timeline = String(View, TEXT("saveTimeline"));
    const auto Access = Object(View, TEXT("access"));
    const FString Scope = String(Access, TEXT("scope"));
    const bool bScopeChanged = !Timeline.Equals(SelectedTimeline, ESearchCase::CaseSensitive)
        || !Scope.Equals(SelectionScope, ESearchCase::CaseSensitive);
    if (bScopeChanged || !bKeepGesture) ReleaseSteering();
    // A live handoff can rotate control without an intervening empty view.
    // The session retains the private owner across a temporary transport gap.
    if (bScopeChanged && SessionOwner && SameWireText(ComposerOwner, SessionOwner->GetPrivateDraftOwner()))
        SuspendSpeechDraft();
    if (SuspendedSpeechDraft && (!SessionOwner || !SameWireText(SuspendedSpeechDraft->Owner, SessionOwner->GetPrivateDraftOwner())))
        SuspendedSpeechDraft.Reset();
    if (!View && (!SessionOwner || !SessionOwner->IsViewTemporarilyUnavailable()))
    {
        bLookReady = false;
        bHasPresentedWorld = false;
        bOpeningFrameUnavailable = false;
        // A reconnect can restore the drawer. A new session must not inherit it.
        if (MenuPage == EOpenLegendMenuPage::Game) ShowMenu(EOpenLegendMenuPage::Closed);
    }
    if (bScopeChanged)
    {
        ClearWalkMarker();
        EndOrbit();
        CancelPick();
        bAttackPointerHeld = false;
        Outcome.Reset();
        LastStop.Reset();
        ++BuildRequest;
        ResetBuildDraft();
        ClearBoundaryBuildPresentation();
        bPickingBuildSite = false;
        if (WallWork && !View) EndWallWork(TEXT("The connection was interrupted."));
        WallWork.Reset();
        if (BuildChoices) BuildChoices->ClearChildren();
        if (CampBuildChoices) CampBuildChoices->ClearChildren();
        FailedReplyId.Reset();
        FailedReplyMessage.Reset();
        ReplyJobs.Reset();
        ReplyJobsReadState.Reset();
        ReplyJobsRequest.Reset();
        ++ActiveReplyRequest;
        ActiveReplyStatus = FText::GetEmpty();
        ActiveReplyNotice = FText::GetEmpty();
        ActiveReplyNext.Reset();
        bActiveRepliesLoading = bOnLaterActiveReplyPage = bActiveRepliesDirty = false;
        if (View && Receipt && !ReceiptOwnerMatches(View)) FinishReceipt();
        bCheckedReceipt = false;
        SelectedTimeline = Timeline;
        SelectionScope = Scope;
        ClearSelection();
        ClearContactList();
        ClearSpeechPreview();
        MapReading = 0;
        MapClarifications.Reset();
        bComposerOpen = false;
        ResetWorldHover();
        if (MenuPage == EOpenLegendMenuPage::InView) ShowMenu(EOpenLegendMenuPage::Closed);
    }
    else if (View && bComposerOpen && !SameWireText(ComposerOwner, SessionOwner->GetPrivateDraftOwner()))
    {
        CloseWorldComposer();
    }
    // An old confirmation must never authorize a restart in a different world.
    if (MenuPage == EOpenLegendMenuPage::Restart && SessionOwner && !SessionOwner->IsViewTemporarilyUnavailable()
        && (!SessionOwner->CanRestartScenario() || (!SessionOwner->GetRestart()
            && !SameWireText(RestartReviewOwner, SessionOwner->GetPrivateDraftOwner()))))
        ShowMenu(EOpenLegendMenuPage::Closed);
    UpdateAllowanceScope(View);
    if (bScopeChanged && View && MenuPage == EOpenLegendMenuPage::Building) ReadBuildChoices();
    else UpdateBoundaryBuildView(View);
    UpdateDeathNotice(View);
    // Null publications and an already-connected player also need a baseline.
    if (!View || bScopeChanged) Voices.Observe(View, SessionOwner ? SessionOwner->GetViewReset() : 0, bWasActive);
    if (!View)
    {
        SuspendReceiptChecks();
        RecentReplyStatus = FText::GetEmpty();
        const bool bTemporary = SessionOwner && SessionOwner->IsViewTemporarilyUnavailable();
        if (!bTemporary && Receipt) FinishReceipt();
        if (!bTemporary)
        {
            CommandReceipts.Reset();
            TrackedReplies.Reset();
            UpdateCurrentReply();
        }
        else for (const auto& Pending : CommandReceipts) Pending->bSubmitting = false;
        return;
    }
    const bool bRestore = !bCheckedReceipt && !Receipt;
    bCheckedReceipt = true;
    if (bRestore && SessionOwner->LoadPendingReceipt(ReceiptRoute, Receipt, ReceiptHandle))
    {
        ReceiptTimeline = Timeline;
        ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
        ReceiptOutcomeOrder = ++NextOutcomeOrder;
    }
    if (!Steering.CanControl()) CommandReceipts.Reset();
    else if (bScopeChanged || bRestore)
        CommandReceipts.RemoveAll([&](const auto& Pending) { return !ReceiptOwnerMatches(*Pending, View); });
    if (bScopeChanged || bRestore)
    {
        TrackedReplies.RemoveAll([this](const auto& Reply) { return !MayReadReply(*Reply); });
        UpdateCurrentReply();
    }
    ApplyReplyJobs(View);
    if (bScopeChanged || bRestore)
    {
        ReceiptRetry = {};
        for (const auto& Pending : CommandReceipts) Pending->Retry = {};
        for (const auto& Reply : TrackedReplies) Reply->Retry = {};
        ScheduleReceiptCheck();
    }
    if (SuspendedSpeechDraft) RestoreSpeechDraft();
    if (bChoosingContact && MenuPage == EOpenLegendMenuPage::InView) RefreshContactChoices(View);
    bool bKeepStaleInspection = false;
    if (CatalogueKey.IsSet() && !CatalogueIsCurrent(View))
    {
        bKeepStaleInspection = MenuPage == EOpenLegendMenuPage::Actions && Steering.CanControl()
            && (Target.IsEmpty() || (Scene && Scene->CurrentContact(Target)));
        if (!bKeepStaleInspection && !Target.IsEmpty()) ClearSelection(true);
        else if (IsTradeOpen()) bCatalogueNeedsRefresh = true;
        else if (bKeepStaleInspection)
        {
            bCatalogueNeedsRefresh = true;
            RefreshOfferCatalogue();
        }
    }
    if (!Target.IsEmpty())
    {
        const auto Body = Scene ? Scene->CurrentContact(Target) : nullptr;
        if (!Body) ClearSelection(true);
        else
        {
            TargetName = String(Body, TEXT("name"));
            if (MenuPage == EOpenLegendMenuPage::Actions) RefreshContactDetails(Body);
            const FString Revision = String(Body, TEXT("contextActionRevision"));
            if (!bKeepStaleInspection && !SameWireText(Revision, TargetRevision))
            {
                TargetRevision = Revision;
                ++ComposerGeneration;
                bMaySpeak = false;
                if (bComposerOpen) ReadSpeechAvailability();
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
    // Say it once for each time a falling tree puts this character in its way.
    FString Warning = Scene ? Scene->FallWarning(View) : FString();
    if (Warning == FallWarning) return;
    FallWarning = MoveTemp(Warning);
    if (!FallWarning.IsEmpty()) ShowOutcome(FallWarning);
}

// Work can stop by itself long after it was asked for, and a player may not have the journal open.
void AOpenLegendPlayer::TellWhyWorkStopped(const FObject& View)
{
    if (!View) return;
    auto Stop = FOwnWork::LatestStop(View);
    // Whatever stopped before this character came into view is old news.
    const bool bNew = LastStop && Stop.IsAfter(*LastStop);
    // A row of wall has its own words, and someone marking a place still needs to read where to click.
    if (bNew && !WallWork && !bPickingBuildSite) ShowOutcome(Stop.Text);
    if (bNew || !LastStop) LastStop = MoveTemp(Stop);
}

void AOpenLegendPlayer::ApplyInputMode()
{
    bShowMouseCursor = true;
    FInputModeGameAndUI Mode;
    Mode.SetHideCursorDuringCapture(false);
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    SetInputMode(Mode);
}

void AOpenLegendPlayer::ApplySavedPreferences()
{
    RestoreSpeechVolume();
    ApplyOpenLegendGraphicsTier();
    if (bLookReady) RestoreCameraPreferences();
    const FKey Stored{FName(*OpenLegendPreferences::String(TEXT("Input.CycleCamera")))};
    if (Mapping && CameraCycle && AvailableCameraKey(Stored) && Stored != CameraCycleKey)
    {
        SetCameraBinding(FInputChord(Stored));
        if (CameraBinding) CameraBinding->SetSelectedKey(FInputChord(Stored));
    }
    if (FSlateApplication::IsInitialized()) FSlateApplication::Get().InvalidateAllWidgets(false);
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
    OpenLegendPreferences::Set(TEXT("Input.CycleCamera"), CameraCycleKey.ToString());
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
    ResetPreparedPointCursor();
    EndOrbit();
    ViewAngle = Angle;
    // More of the horizon stays visible over the player's shoulder. The
    // camera still retracts to the same obstruction sweep in close quarters.
    LookPitch = ViewAngle == ECamera::Elevated ? -FMath::RadiansToDegrees(.68) :
        (ViewAngle == ECamera::Shoulder ? -2. : -12);
    bOrthographic = ViewAngle == ECamera::Elevated;
    if (ViewCamera)
    {
        ViewCamera->GetCameraComponent()->SetFieldOfView(ViewAngle == ECamera::Elevated ? 45 : 70);
        ViewCamera->GetCameraComponent()->SetProjectionMode(bOrthographic
            ? ECameraProjectionMode::Orthographic : ECameraProjectionMode::Perspective);
    }
    LastCameraTrace.Reset();
    if (bLookReady) QueueCameraSave();
}

void AOpenLegendPlayer::Escape()
{
    if (Attack && Attack->BlocksSteering()) Attack->Cancel();
    else if (MenuPage==EOpenLegendMenuPage::Controls && bExtraCamera)
    {
        bExtraCamera=false;
        if (CameraDisclosure) FSlateApplication::Get().SetKeyboardFocus(CameraDisclosure);
    }
    else if (bPickingBuildSite) CancelBuildPlacement();
    else if (bComposerOpen) CloseWorldComposer();
    else if (PlacesPanel && PlacesPanel.Get() != &SNullWidget::NullWidget.Get()
        && DismissOpenLegendPlacesLayer(*PlacesPanel)) return;
    else if (ReadingPanel && ReadingPanel.Get() != &SNullWidget::NullWidget.Get()
        && DismissOpenLegendInventoryLayer(*ReadingPanel)) return;
    else if (Storage && MenuPage == EOpenLegendMenuPage::Closed) EndStorage();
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
    if (!bPickingBuildSite && Modifier == EPrimaryClickModifier::None && Attack && Attack->IsAttackMode())
    {
        if (SwingAtScenery()) return;
        bAttackPointerHeld = true;
        LastHeldAimCursor.Reset();
        Attack->Begin(SampleAttackAim(EOpenLegendAimInput::Begin, false));
        return;
    }
    FVector2D Cursor, ScreenPosition;
    if (ReadPickCursor(Cursor, ScreenPosition))
    {
        PointerPress = ScreenPosition;
        bContextViaPrimary = !bPickingBuildSite && Modifier == EPrimaryClickModifier::Context;
        if (!bPickingBuildSite && Modifier == EPrimaryClickModifier::Shortcut) BeginPrimaryClick(Cursor);
    }
}

// In attack mode a click on a tree or rock is one stroke at it, unless somebody is under
// the pointer. Ranged weapons keep the click for a shot.
bool AOpenLegendPlayer::SwingAtScenery()
{
    FVector2D Cursor;
    if (Attack->HasRangedSource() || !GetMousePosition(Cursor.X, Cursor.Y)) return false;
    const auto Hit = TraceSelection(Cursor);
    if (!Hit || Hit->Scenery.IsEmpty()) return false;
    auto Swing = MakeShared<FJsonObject>();
    Swing->SetStringField(TEXT("type"), TEXT("work-scenery"));
    Swing->SetStringField(TEXT("targetId"), Hit->Scenery);
    Swing->SetStringField(TEXT("manner"), TEXT("swing"));
    SubmitCommand(MoveTemp(Swing));
    return true;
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

// The nearest subject, or else the ground or structure with the tree or rock that stands in
// front of it. The position stays on the surface behind, so aiming doesn't change. A lying trunk
// reaches over its own stump and behind other trees, so whichever of them is nearer comes first.
TOptional<AOpenLegendPlayer::FSelectionHit> AOpenLegendPlayer::TraceSelection(const FVector2D& Screen,
    FCollisionQueryParams* Cover) const
{
    auto Hit = TraceSurface(Screen, Cover);
    FVector Start, Ray;
    const bool bTrunk = Scene && Hit && Scene->LiesAlongGround(Hit->Contact);
    if (!Scene || (Hit && !bTrunk && !(Hit->Contact.IsEmpty() && Hit->Scenery.IsEmpty()))
        || !DeprojectScreenPositionToWorld(Screen.X, Screen.Y, Start, Ray)) return Hit;
    auto Standing = Scene->SceneryAt(Start, Ray, Hit ? FVector::Dist(Start, ToScene(Hit->Position)) : HitResultTraceDistance);
    if (!Standing) return Hit;
    if (!Hit) Hit = FSelectionHit{ToWorld(Standing->At)};
    Hit->Contact.Reset();
    Hit->Scenery = MoveTemp(Standing->Id);
    return Hit;
}

TOptional<AOpenLegendPlayer::FSelectionHit> AOpenLegendPlayer::TraceSurface(const FVector2D& Screen,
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
        // A nearer visible surface also occludes a farther simple hit. Wood has no
        // support, so clicking it never starts a walk. It can only select its own tree.
        if (!bHit || Visible.GetComponent() != Surface.GetComponent())
            return FSelectionHit{ToWorld(Visible.ImpactPoint), {}, Scene->SupportAt(Visible), Scene->BlockerAt(Visible), Visible.ImpactNormal,
                {}, 0, Scene->SceneryOf(Visible)};
    }
    if (!bHit) return {};
    return FSelectionHit{ToWorld(Surface.ImpactPoint), Scene->ContactAt(Surface),
        Scene->SupportAt(Surface), Scene->BlockerAt(Surface), Surface.ImpactNormal, {}, 0, Scene->SceneryOf(Surface)};
}

TOptional<AOpenLegendPlayer::FSelectionHit> AOpenLegendPlayer::TraceFittedSelection(const FVector2D& Screen,
    const FVector& Start, const FVector& RayDirection) const
{
    if (!Scene || !Scene->HasFittedCombat()) return TraceSelection(Screen);
    FCollisionQueryParams Cover;
    auto Fitted = Scene->PickFittedCombat(Start, RayDirection, HitResultTraceDistance, Cover);
    auto Hit = TraceSelection(Screen, &Cover);
    if (Fitted && (!Hit || FMath::Square(Fitted->Distance) < FVector::DistSquared(Start, ToScene(Hit->Position))))
        return FSelectionHit{Fitted->Position, MoveTemp(Fitted->Contact), {}, {}, FVector::UpVector,
            MoveTemp(Fitted->PoseReference), Fitted->At};
    return Hit;
}

void AOpenLegendPlayer::ClearWalkMarker()
{
    WalkMarkerIntent = 0;
    if (WalkMarker) WalkMarker->Flush();
}

void AOpenLegendPlayer::ShowWalkMarker(const FSelectionHit& Hit)
{
    WalkMarkerIntent = Steering.CurrentIntent().Intent;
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
    const bool bHasSpread = Attack->HasShotSpread();
    const bool bDeliberate = Attack->UsesDeliberateAim(Input);
    const bool bPointRelease = bUseLastWorldCursor && bDeliberate && Attack->HasPointStrike();
    if (bUseLastWorldCursor && !bHasSpread && !bPointRelease)
    {
        // Keep the selected subject while the pointer travels to the HUD.
        // Deliberate fitted strikes and spread-based shots re-pick the aim point below.
        const auto* Selected = Attack->PreparedAim();
        if (!Selected && LastWorldAim) Selected = &*LastWorldAim;
        if (Selected)
        {
            FOpenLegendAim Aim = *Selected;
            if (!Aim.bLiving) return Aim;
            const auto Body = Scene->CurrentContact(Aim.Contact);
            const FString State = String(Body, TEXT("bodyState"));
            double Height;
            if (!Body || !SameWireText(String(Body, TEXT("bodyReference")), Aim.BodyReference)
                || (!State.IsEmpty() && State != TEXT("incapacitated"))
                || !Point(Object(Body, TEXT("position")), Aim.Position)
                || !Number(Object(Body, TEXT("bodySize")), TEXT("height"), Height)) return {};
            Aim.Position.Y += Height * 0.5;
            return Aim;
        }
    }
    const auto* ViewportClient = GetWorld() ? GetWorld()->GetGameViewport() : nullptr;
    const auto* Viewport = ViewportClient ? ViewportClient->Viewport : nullptr;
    if (!Viewport) return {};
    FVector2D Screen;
    if (bPointRelease && !IsPointerOverWorld())
    {
        // Moving to the HUD can take the pointer across unrelated ground.
        // Keep the selected screen point and re-pick its currently visible body.
        const auto* Prepared = Attack->PreparedPointCursor();
        if (!Prepared) return {};
        Screen = *Prepared;
    }
    else if (bUseLastWorldCursor && !bPointRelease)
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
    // Quick aim still needs the visible subject under the pointer. Only a
    // deliberate release uses the fitted point to direct the attack.
    const bool bFittedPick = Attack->HasFittedAim() && Scene->HasFittedCombat();
    const double Range = bDeliberate || Input == EOpenLegendAimInput::Begin ? Attack->FreeAimRange() : 0;
    FVector RayStart, RayDirection;
    const bool bHasRay = (bFittedPick || Range > 0)
        && DeprojectScreenPositionToWorld(Screen.X, Screen.Y, RayStart, RayDirection);
    auto Hit = bHasRay && bFittedPick
        ? TraceFittedSelection(Screen, RayStart, RayDirection) : TraceSelection(Screen);
    TOptional<FOpenLegendAim> Aim;
    if (Hit) Aim = AimFromHit(MoveTemp(*Hit), Screen);
    else if (bHasRay && Range > 0)
    {
        const FVector Offset = ToScene(Scene->DisplayedAttackOrigin()) - RayStart;
        const double Along = FVector::DotProduct(Offset, RayDirection);
        const double Clearance = FMath::Square(Range * 100.0) - (Offset - RayDirection * Along).SizeSquared();
        if (Clearance < 0) return {};
        const double Distance = Along + FMath::Sqrt(Clearance);
        if (Distance <= 0) return {};
        Aim.Emplace();
        Aim->bEmptySpace = true;
        Aim->Position = ToWorld(RayStart + Distance * RayDirection);
    }
    if (Aim) Aim->bDeliberate = bDeliberate;
    if (!bUseLastWorldCursor && !bHasSpread) LastWorldAim = Aim;
    return Aim;
}

TOptional<FOpenLegendAim> AOpenLegendPlayer::AimFromHit(FSelectionHit Hit, const FVector2D& Cursor) const
{
    FOpenLegendAim Aim;
    Aim.Position = Hit.Position;
    Aim.Cursor = Cursor;
    Aim.Contact = MoveTemp(Hit.Contact);
    Aim.Surface = MoveTemp(Hit.Surface);
    Aim.Shape = MoveTemp(Hit.Blocker);
    Aim.PoseReference = MoveTemp(Hit.PoseReference);
    Aim.DisplayedAt = Hit.DisplayedAt;
    if (const auto Body = Scene->CurrentContact(Aim.Contact))
    {
        Aim.BodyReference = String(Body, TEXT("bodyReference"));
        const FString State = String(Body, TEXT("bodyState"));
        const FString Kind = String(Body, TEXT("kind"));
        const bool bAnimal = Kind == TEXT("animal");
        Aim.bLiving = (bAnimal || Kind == TEXT("actor")) && !Aim.BodyReference.IsEmpty()
            && (State.IsEmpty() || State == TEXT("incapacitated"));
        Aim.bAnimal = bAnimal && Aim.bLiving;
    }
    if (Aim.Contact.IsEmpty() && Aim.Surface.IsEmpty() && Aim.Shape.IsEmpty()) return {};
    return Aim;
}

void AOpenLegendPlayer::ResetPreparedPointCursor()
{
    if (!Attack || !Attack->HasPreparedPointStrike()) return;
    LastWorldAimCursor.Reset();
    LastWorldAim.Reset();
    Attack->ClearPreparedPoint();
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
        FVector2D Pixel;
        CancelPick();
        if (GetMousePosition(Pixel.X, Pixel.Y))
            OpenContextAtCursor(Pixel, FSlateApplication::Get().GetCursorPos());
        return;
    }
    if (bPickingBuildSite)
    {
        CancelPick();
        if (BoundaryBuild.bPickingSite)
        {
            if (const auto Hit = TraceSelection(Cursor); Hit && !Hit->Surface.IsEmpty())
            {
                bPickingBuildSite = false;
                ReviewBoundaryBuildSite(Hit->Position, Hit->Surface);
            }
            return;
        }
        PickBuildSite(Cursor);
        ReviewBuildSite();
        return;
    }
    const auto Hit = TraceSelection(Cursor);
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
    if (Hit && !Hit->Scenery.IsEmpty())
    {
        OpenContextForHit(*Hit, false, Cursor, FSlateApplication::Get().GetCursorPos(), false);
        return;
    }
    if (bChoosingContact || CatalogueKey.IsSet() || !Target.IsEmpty() || bSelfContext || bGroundContext) ClearSelection();
    if (!Hit) return;
    if (Hit->Surface.IsEmpty())
    {
        ShowOutcome(TEXT("You can’t walk there."));
        return;
    }
    auto Command = MakeShared<FJsonObject>();
    auto Destination = EncodePoint(Hit->Position);
    Destination->SetStringField(TEXT("surfaceId"), Hit->Surface);
    Command->SetObjectField(TEXT("position"), Destination);
    if (WalkTo(Command))
    {
        ShowWalkMarker(*Hit);
        UE_LOG(LogOpenLegendPointer, Verbose, TEXT("Left click requested a walk"));
    }
}

bool AOpenLegendPlayer::SelectionIsCurrent(uint64 Generation) const
{
    return Generation == SelectionGeneration && !Target.IsEmpty() && Scene && Scene->CurrentContact(Target);
}

bool AOpenLegendPlayer::IsTradeOpen() const
{
    return TradePanel && TradePanel.Get() != &SNullWidget::NullWidget.Get() && IsOpenLegendTradeOpen(*TradePanel);
}

void AOpenLegendPlayer::InvalidateOfferCatalogue()
{
    ++SelectionGeneration;
    CatalogueKey.Reset();
    bCatalogueNeedsRefresh = bCatalogueReading = false;
    CatalogueContext.Reset();
    CatalogueWidget.Reset();
    CatalogueContacts.Reset();
    CheckedCatalogueView.Reset();
    CatalogueEntityRows.Reset();
}

void AOpenLegendPlayer::ClearSelection(bool bKeepUnaddressedDraft, const FString& NextContact)
{
    const bool bLosingTradeFocus = TradePanel && TradePanel->HasFocusedDescendants() && !SameWireText(Target, NextContact);
    const bool bLosingChoicesFocus = Choices && Choices->HasFocusedDescendants();
    ContactDetails.Reset();
    ContactDetailFields.Reset();
    InvalidateOfferCatalogue();
    ++ComposerGeneration;
    bChoosingContact = false;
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
    if (TradePanel && TradePanel.Get() != &SNullWidget::NullWidget.Get() && Session())
        SetOpenLegendTradeContact(*TradePanel, NextContact);
    DraftTarget.Reset();
    SetComposerPortraitContact({}, nullptr);
    PublicAppeal.Reset(); AppealWords.Reset(); SpeechAvailability.Reset(); RefreshAppeals();
    bMaySpeak = false;
    bReply = false;
    if (Choices) Choices->ClearChildren();
    if (TaskClose && (bLosingTradeFocus || bLosingChoicesFocus)
        && (MenuPage == EOpenLegendMenuPage::Actions || MenuPage == EOpenLegendMenuPage::InView))
        FSlateApplication::Get().SetKeyboardFocus(TaskClose, EFocusCause::Navigation);
    if (!bKeepUnaddressedDraft || !bUnaddressedSpeechDraft)
    {
        bUnaddressedSpeechDraft = false;
        if (Composer) ShowComposerDraft(nullptr);
    }
}

void AOpenLegendPlayer::BrowseContacts()
{
    const auto* SessionOwner = Session();
    if (!SessionOwner || !Steering.CanControl() || !Scene) return;
    if (!ShowMenu(EOpenLegendMenuPage::InView)) return;
    ClearSelection(true);
    bChoosingContact = true;
    RefreshContactChoices(SessionOwner->GetView());
    if (VisibleContacts && !ListedContacts.IsEmpty())
    {
        if (VisibleContacts->GetNumItemsSelected() == 0) VisibleContacts->SetSelection(ListedContacts[0]);
        FSlateApplication::Get().SetKeyboardFocus(VisibleContacts, EFocusCause::Navigation);
    }
}

void AOpenLegendPlayer::ClearContactList()
{
    ListedContacts.Reset();
    ListedEntityRows.Reset();
    if (VisibleContacts) VisibleContacts->RequestListRefresh();
}

void AOpenLegendPlayer::RefreshContactChoices(const FObject& View)
{
    if (!VisibleContacts || !Scene || !View) return;
    const auto Rows = View->TryGetField(TEXT("entities"));
    if (Rows && Rows == ListedEntityRows.Pin()) return;
    ListedEntityRows = Rows;

    // Use the scene's visible projections. Keep row identity while a name,
    // status or stack quantity changes so keyboard focus and scrolling survive.
    TWireStringMap<FVisibleContactRow> Previous;
    Previous.Reserve(ListedContacts.Num());
    for (const auto& Contact : ListedContacts) Previous.Add(Contact->Id, Contact);
    TArray<FVisibleContactRow> Current;
    const auto& Style = FMenuStyle::Get();
    for (const auto& Entry : Scene->ContactChoices())
    {
        const auto Body = Scene->CurrentContact(Entry.Key);
        double Quantity = 0;
        const FText Count = Number(Body, TEXT("quantity"), Quantity) && Quantity > 1
            ? FText::AsNumber(Quantity) : FText::GetEmpty();
        const auto Icon = Style.Icon(*String(Body, TEXT("icon")).Replace(TEXT("."), TEXT("-")));
        const auto* Existing = Previous.Find(Entry.Key);
        auto Contact = Existing ? *Existing : MakeShared<FVisibleContact>();
        *Contact = {Entry.Key, Entry.Value.IsEmpty() ? NSLOCTEXT("OpenLegend", "InViewUnidentified", "Unidentified contact")
            : FText::FromString(Entry.Value), FText::FromString(String(Body, TEXT("status"))), Count,
            Icon->DrawAs == ESlateBrushDrawType::NoDrawType ? Style.Icon(TEXT("ui-inview")) : Icon};
        Current.Add(MoveTemp(Contact));
    }
    if (Current == ListedContacts) return;
    ListedContacts = MoveTemp(Current);
    VisibleContacts->RequestListRefresh();
}

void AOpenLegendPlayer::BrowseActions()
{
    const auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!View || !Steering.CanControl()) return;
    if (!ShowMenu(EOpenLegendMenuPage::Actions)) return;
    ClearSelection(true);
    auto Context = MakeShared<FJsonObject>();
    Context->SetBoolField(TEXT("catalogue"), true);
    RequestOffers(MoveTemp(Context));
}

AOpenLegendPlayer::FCatalogueKey AOpenLegendPlayer::ReadCatalogueKey(const FObject& View, const FObject& Context)
{
    const auto Player = Object(View, TEXT("player"));
    return {
        NumberOr(Player, TEXT("life"), -1),
        NumberOr(Player, TEXT("knowledgeRevision"), -1),
        NumberOr(Player, TEXT("inventoryRevision"), -1),
        Bool(Object(View, TEXT("clock")), TEXT("paused")),
        // Only item menus need to renew equipment offers when work starts or ends.
        Context && Context->HasField(TEXT("itemId")) && Object(Player, TEXT("action")).IsValid()
    };
}

bool AOpenLegendPlayer::CatalogueIsCurrent(const FObject& View)
{
    if (!CatalogueKey || bCatalogueNeedsRefresh || !View || !Steering.CanControl()) return false;
    // Slate asks each visible row whether it can be used. Share the
    // current dependency check until the session publishes a new view.
    if (View == CheckedCatalogueView.Pin()) return bCatalogueCurrentForCheckedView;
    CheckedCatalogueView = View;
    bCatalogueCurrentForCheckedView = false;
    if (*CatalogueKey != ReadCatalogueKey(View, CatalogueContext)) return false;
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
    bCatalogueCurrentForCheckedView = true;
    return true;
}

bool AOpenLegendPlayer::OffersAreCurrent(uint64 Generation)
{
    auto* SessionOwner = Session();
    return SessionOwner && Steering.CanControl() && Generation == SelectionGeneration
        && (CatalogueKey.IsSet() ? CatalogueIsCurrent(SessionOwner->GetView()) : bGroundContext || bSelfContext || SelectionIsCurrent(Generation));
}

void AOpenLegendPlayer::OpenOffers(const FString& Contact, bool bFocusSearch, TOptional<FText> PreviousQuery,
    TOptional<TArray<FObject>> ReadyRows)
{
    const auto TargetBody = Scene ? Scene->CurrentContact(Contact) : nullptr;
    if (!Session() || !TargetBody) return;
    if (!ShowMenu(EOpenLegendMenuPage::Actions)) return;
    const FString Draft = Composer && DraftTarget.Equals(Contact, ESearchCase::CaseSensitive)
        ? Composer->GetText().ToString() : FString();
    ClearSelection(true, Contact);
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
    RequestOffers(MoveTemp(Context), bFocusSearch, MoveTemp(PreviousQuery), MoveTemp(ReadyRows));
}

void AOpenLegendPlayer::RefreshContactDetails(const FObject& Body)
{
    if (!ContactDetails || !Body) return;
    // Movement and action eligibility can change without changing the
    // disclosed inspection facts. Rebuild only from those facts.
    TArray<TSharedPtr<FJsonValue>, TInlineAllocator<4>> Fields;
    for (const TCHAR* Field : {TEXT("description"), TEXT("status"), TEXT("traits"), TEXT("contents"), TEXT("storage")})
        Fields.Add(Body->TryGetField(Field));
    if (Fields == ContactDetailFields) return;
    ContactDetailFields = MoveTemp(Fields);
    ContactDetails->ClearChildren();
    const auto& Style = FMenuStyle::Get();
    const auto AddText = [&](const FString& Words, const FSlateFontInfo& Font, const FLinearColor& Ink) {
        if (!Words.IsEmpty()) ContactDetails->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
            SNew(STextBlock).Font(Font).ColorAndOpacity(Ink).AutoWrapText(true).Text(FText::FromString(Words))];
    };
    const auto Hint = Object(Body, TEXT("storage"));
    if (!String(Hint, TEXT("containerId")).IsEmpty() && NumberOr(Hint, TEXT("placementRevision"), -1.) >= 0.)
        ContactDetails->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
            SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Open")))
                .IsEnabled_Lambda([this] { return Steering.CanControl() && !Storage; })
                .OnClicked_Lambda([this, Contact = Target] { OpenStorage(Contact); return FReply::Handled(); })];
    AddText(String(Body, TEXT("status")), Style.Body(9.75f), Style.Gold);
    AddText(String(Body, TEXT("description")), Style.Body(10.5f), Style.Ink);
    for (const auto& Entry : Array(Body, TEXT("traits")))
    {
        const auto Trait = Record(Entry);
        AddText(String(Trait, TEXT("name")) + TEXT(" — ") + String(Trait, TEXT("description")), Style.Body(9.75f), Style.Muted);
    }
    for (const auto& Entry : Array(Body, TEXT("contents")))
    {
        const auto Item = Record(Entry);
        AddText(String(Item, TEXT("name")) + TEXT(" × ") + FText::AsNumber(NumberOr(Item, TEXT("quantity"), 0)).ToString(),
            Style.Body(9.75f), Style.Muted);
    }
}

void AOpenLegendPlayer::RefreshOfferCatalogue()
{
    if (bCatalogueReading || !CatalogueContext || MenuPage != EOpenLegendMenuPage::Actions || IsTradeOpen()) return;
    if (!Target.IsEmpty())
    {
        const auto Contact = Scene ? Scene->CurrentContact(Target) : nullptr;
        if (!Contact) return;
        TargetRevision = String(Contact, TEXT("contextActionRevision"));
    }
    const auto Widget = CatalogueWidget.Pin();
    RequestOffers(CatalogueContext, Widget && Widget->HasFocusedDescendants(),
        Widget ? TOptional<FText>(OpenLegendActionListQuery(*Widget)) : TOptional<FText>());
}

void AOpenLegendPlayer::RequestOffers(TSharedPtr<FJsonObject> Context, bool bFocusSearch, TOptional<FText> PreviousQuery,
    TOptional<TArray<FObject>> ReadyRows)
{
    auto* SessionOwner = Session();
    const auto RequestView = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!RequestView || !Choices) return;
    // Refreshing the same contact replaces the offers without changing the
    // selection. A retained row or amount editor must not adopt the new key.
    const uint64 Request = ++CatalogueGeneration;
    const bool bWorldCatalogue = Bool(Context, TEXT("catalogue"));
    CatalogueContext = Context;
    bCatalogueReading = !ReadyRows;
    bCatalogueNeedsRefresh = false;
    CatalogueContacts.Reset();
    CheckedCatalogueView.Reset();
    CatalogueEntityRows.Reset();
    CatalogueKey = ReadCatalogueKey(RequestView, CatalogueContext);
    if (!Target.IsEmpty()) CatalogueContacts.Add(Target, TargetRevision);
    // A full catalogue names its contacts only in the response. Keep the
    // request's permitted rows so a late answer cannot claim a newer revision.
    const auto RequestEntities = bWorldCatalogue ? RequestView->TryGetField(TEXT("entities")) : nullptr;
    const uint64 Selection = SelectionGeneration;
    Choices->ClearChildren();
    const auto Subject = Scene ? Scene->CurrentContact(Target) : nullptr;
    if (Subject)
    {
        const auto Release = Object(RequestView, TEXT("presentationRelease"));
        const auto Portrait = Object(Subject, TEXT("portrait"));
        const auto Art = InstalledIllustrationPath(String(Portrait, TEXT("path")), Release).IsEmpty()
            ? MakeItemArt(Subject, IsInstalledArtRelease(Release), 48, false, TEXT("ui-inview"))
            : MakePlayerPortrait(Portrait, Release, 56);
        ContactDetails = SNew(SVerticalBox);
        RefreshContactDetails(Subject);
        Choices->AddSlot().AutoHeight().Padding(0, 0, 0, 12)[
            SNew(SHorizontalBox)
            + SHorizontalBox::Slot().AutoWidth().VAlign(VAlign_Top).Padding(0, 0, 12, 0)[Art]
            + SHorizontalBox::Slot().FillWidth(1)[ContactDetails.ToSharedRef()]];
    }
    const auto Weak = TWeakObjectPtr(this);
    const auto Active = [Weak, Selection, Request] {
        const auto* Player = Weak.Get();
        return Player && Player->SelectionGeneration == Selection && Player->CatalogueGeneration == Request
            && Player->MenuPage == EOpenLegendMenuPage::Actions;
    };
    const auto ReadCurrent = [Weak, Selection, Active] { return Active() && Weak->OffersAreCurrent(Selection); };
    const auto Current = [Weak, ReadCurrent] { return ReadCurrent() && Weak->CanSubmitCommand(); };
    const bool bAwaitRows = !ReadyRows;
    const auto Offers = MakeOpenLegendActionList(ReadyRows ? MoveTemp(*ReadyRows) : TArray<FObject>(), Current,
        [Weak, Current](FObject Choice) { if (Current()) Weak->RunWorldChoice(Choice); }, bAwaitRows,
        PreviousQuery.Get(FText::GetEmpty()), ReadCurrent);
    CatalogueWidget = Offers;
    Choices->AddSlot().AutoHeight()[Offers];
    // The prior focus may belong to a contact row removed by ClearSelection.
    // Transfer it to the new panel while the asynchronous choices arrive.
    if (bFocusSearch) FocusOpenLegendActionSearch(*Offers);
    if (!bAwaitRows) return;
    const auto ShowError = [Offers](const FString& Reason) {
        SetOpenLegendActionListResult(*Offers, {},
            Reason.IsEmpty() ? FString(TEXT("Actions are unavailable.")) : Reason);
    };
    const bool bSent = SessionOwner->Read(EOpenLegendRead::Actions, MoveTemp(Context),
        [Weak, Active, ReadCurrent, bWorldCatalogue, RequestEntities, Offers, ShowError](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Active() || !Self->Choices) return;
        Self->bCatalogueReading = false;
        if (!ReadCurrent())
        {
            Self->RefreshOfferCatalogue();
            return;
        }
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
                            Self->RefreshOfferCatalogue();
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
    }, Active);
    if (!bSent)
    {
        bCatalogueReading = false;
        ShowError({});
    }
}

void AOpenLegendPlayer::ShowOfferMessage(const FString& Message)
{
    if (Choices)
    {
        Choices->ClearChildren();
        Choices->AddSlot().AutoHeight()[SNew(STextBlock).Text(FText::FromString(Message)).AutoWrapText(true)];
    }
}

bool AOpenLegendPlayer::WalkTo(const FObject& Destination, bool bOpening)
{
    auto* SessionOwner = Session();
    if (!SessionOwner || !Scene) return false;
    const auto Attempt = bOpening ? Storage : nullptr;
    const uint64 Order = ++NextOutcomeOrder;
    if (!Steering.WalkTo(*SessionOwner, Destination, Scene->CameraGeometryRevision(),
        [Weak = TWeakObjectPtr(this), Order, Attempt](const FString& Reason)
        {
            auto* Self = Weak.Get();
            if (!Self) return;
            Self->ClearWalkMarker();
            if (Attempt)
            {
                if (Self->Storage == Attempt)
                    Self->EndStorage(Reason.IsEmpty() ? TEXT("Could not walk there. Open the container again.") : Reason);
            }
            else Self->ShowOutcome(Reason.IsEmpty() ? TEXT("Could not walk there.") : Reason, Order);
        })) return false;
    if (!bOpening) EndStorage({}, false);
    EndRowOfWork({});
    // The new intent fences older steering. A physical key-up must not send
    // a cancellation after the click or start a new gesture.
    ClearHeldKeys();
    ClearWalkMarker();
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck) ++PointerCheck->Commands;
#endif
    return true;
}

void AOpenLegendPlayer::EndRowOfWork(const FObject& Order)
{
    if (WallWork && (!Order || WallWork->Asked != Order)) EndWallWork(TEXT("You stopped."));
    if (CraftingPanel && CraftingPanel.Get() != &SNullWidget::NullWidget.Get())
        ReportOpenLegendCraftingOrder(*CraftingPanel, Order);
}

void AOpenLegendPlayer::WalkToPiece(const FString& Kind, const FObject& Destination)
{
    PieceWalk.Reset();
    if (!WalkTo(Destination)) return ShowOutcome(TEXT("Could not start that walk."));
    PieceWalk.Emplace(FPieceWalk{Kind, Steering.CurrentIntent()});
}

void AOpenLegendPlayer::UpdatePieceWalk(const FObject& View)
{
    if (!PieceWalk) return;
    const auto Current = Steering.CurrentIntent();
    const bool bCurrent = Current.Intent == PieceWalk->Walk.Intent && SameWireText(Current.Epoch, PieceWalk->Walk.Epoch);
    const bool bInReach = Array(View, TEXT("stationsInReach")).ContainsByPredicate([this](const auto& Kind)
        { return Kind && Kind->Type == EJson::String && SameWireText(Kind->AsString(), PieceWalk->Kind); });
    if (bCurrent && !bInReach) return;
    PieceWalk.Reset();
    if (bCurrent) StopLocomotion();
}

bool AOpenLegendPlayer::StopLocomotion()
{
    auto* SessionOwner = Session();
    if (!SessionOwner || !CanStopLocomotion()) return false;
    const auto TargetWalk = StorageWalking() ? Storage->Walk : FOpenLegendWalkRef{};
    EndStorage({}, false);
    const uint64 Order = ++NextOutcomeOrder;
    if (!Steering.StopLocomotion(*SessionOwner, TargetWalk, [Weak = TWeakObjectPtr(this), Order](const FString& Reason) {
        if (auto* Self = Weak.Get()) Self->ShowOutcome(Reason.IsEmpty() ? TEXT("Could not confirm the stop.") : Reason, Order);
    })) return false;
    ClearHeldKeys();
    ClearWalkMarker();
    return true;
}

bool AOpenLegendPlayer::CanSubmitCommand() const
{
    return Steering.CanControl() && Session() && Session()->HasCommandStream();
}

bool AOpenLegendPlayer::CanSubmitWords() const
{
    return CanSubmitCommand() && (!Receipt || ReceiptHandle.IsExpired());
}

bool AOpenLegendPlayer::SubmitCommand(TSharedPtr<FJsonObject> Command, const FString& CommandId)
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    if (!View || !Command) return false;
    const auto Type = String(Command, TEXT("type"));
    if (Type == TEXT("cancel") && IsWalkStop(Steering, View, Command))
        return StopLocomotion();
    if (!CanSubmitCommand()) return false;
    if (Type != TEXT("say"))
        return SendCommandReceipt(MoveTemp(Command), CommandId);

    // Directions are speech too. Use the same submission guard without
    // treating the map editor's words as the open composer's draft.
    ExpireReceipt();
    if (!CanSubmitWords()) return false;
    const FString Id = CommandId.IsEmpty() ? Session()->NewCommandId() : CommandId;
    if (Id.IsEmpty()) return false;
    Receipt = MakeShared<FJsonObject>();
    Receipt->SetStringField(TEXT("commandId"), Id);
    Receipt->SetStringField(TEXT("commandEpoch"), String(View, TEXT("commandEpoch")));
    Receipt->SetObjectField(TEXT("command"), Command);
    ReceiptRoute = TEXT("/api/command/receipt");
    return SubmitRetainedRequest(View, TEXT("/api/command"), Receipt, bComposerOpen && !Object(Command, TEXT("knownPlace")));
}

FObject AOpenLegendPlayer::StopChoice() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    for (const auto& Entry : Array(Object(View, TEXT("player")), TEXT("controls")))
    {
        const auto Choice = Record(Entry);
        const auto Command = Object(Choice, TEXT("command"));
        if (String(Command, TEXT("type")) == TEXT("cancel")
            && !IsWalkStop(Steering, View, Command)) return Choice;
    }
    return nullptr;
}

bool AOpenLegendPlayer::ReceiptOwnerMatches(const FCommandReceipt& Pending, const FObject& View) const
{
    return View && SameWireText(Pending.Timeline, String(View, TEXT("saveTimeline")))
        && SameWireText(Pending.Owner, String(Object(View, TEXT("access")), TEXT("commandRecoveryScope")));
}

FObject AOpenLegendPlayer::RetainedJournalCommand() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    for (const auto& Pending : CommandReceipts)
    {
        const auto Command = Object(Pending->Body, TEXT("command"));
        const auto Type = String(Command, TEXT("type"));
        if ((Type == TEXT("goal") || Type == TEXT("journal")) && ReceiptOwnerMatches(*Pending, View))
            return Command;
    }
    return nullptr;
}

FObject AOpenLegendPlayer::PendingInventoryWrite() const
{
    const auto Pending = InventoryWrite.Pin();
    if (!Pending || !CommandReceipts.Contains(Pending) || !Session()
        || !ReceiptOwnerMatches(*Pending, Session()->GetView())) return nullptr;
    return Object(Pending->Body, TEXT("command"));
}

bool AOpenLegendPlayer::SendCommandReceipt(TSharedPtr<FJsonObject> Command, const FString& Id)
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!View || !CanSubmitCommand()) return false;
    // Keep duplicate protection until we know the result or finish its bounded
    // read. The session separately limits concurrent writes.
    // Resolve one stock edit before admitting another against the same
    // displayed inventory. Movement and unrelated commands remain independent.
    const FString Kind = String(Command, TEXT("type"));
    const bool bInventory = Kind == TEXT("transfer-item") || Kind == TEXT("drop")
        || Kind == TEXT("split-item") || Kind == TEXT("merge-item")
        || Kind == TEXT("equip") || Kind == TEXT("unequip");
    if (bInventory && PendingInventoryWrite()) return false;
    const FJsonValueObject Effect(Command);
    for (const auto& Active : CommandReceipts)
    {
        if (ReceiptOwnerMatches(*Active, View) && FJsonValue::CompareEqual(
            Effect, *Active->Body->TryGetField(TEXT("command"))))
            return false;
    }
    if (CommandReceipts.Num() >= UOpenLegendSession::MaxTrackedCommands) return false;
    const FString CommandId = Id.IsEmpty() ? SessionOwner->NewCommandId() : Id;
    if (CommandId.IsEmpty()) return false;
    auto Pending = MakeShared<FCommandReceipt>();
    Pending->Body = MakeShared<FJsonObject>();
    Pending->Body->SetStringField(TEXT("commandId"), CommandId);
    Pending->Body->SetStringField(TEXT("commandEpoch"), String(View, TEXT("commandEpoch")));
    Pending->Body->SetObjectField(TEXT("command"), MoveTemp(Command));
    Pending->Owner = String(Object(View, TEXT("access")), TEXT("commandRecoveryScope"));
    Pending->Timeline = String(View, TEXT("saveTimeline"));
    if (!SessionOwner->Send(TEXT("/api/command"), Pending->Body,
        [Weak = TWeakObjectPtr(this), Pending](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->CommandReceipts.Contains(Pending))
                Self->FinishCommandReceipt(Pending, Status, Result, false);
        }))
    {
        ShowOutcome(TEXT("Could not send the request. Try again."));
        return false;
    }
    // Sorting a bag, trading and planning leave the current work alone. Any other order ends
    // a row of jobs, or its next job would replace what the player just asked for.
    if (!bInventory && Kind != TEXT("goal") && Kind != TEXT("journal") && Kind != TEXT("handover")
        && Kind != TEXT("inspect-inventory"))
    {
        EndRowOfWork(Object(Pending->Body, TEXT("command")));
    }
    Pending->OutcomeOrder = ++NextOutcomeOrder;
    if (bInventory) InventoryWrite = Pending;
    CommandReceipts.Add(MoveTemp(Pending));
#if UE_BUILD_DEVELOPMENT
    if (PointerCheck) ++PointerCheck->Commands;
#endif
    return true;
}

void AOpenLegendPlayer::SuspendReceiptChecks()
{
    GetWorldTimerManager().ClearTimer(ReceiptTimer);
    ++ReceiptReadGeneration;
    bReceiptReadPending = false;
}

void AOpenLegendPlayer::DeferReceiptCheck(FReceiptRetry& Retry)
{
    // Losing two reads in a row must not strand Send until a reconnect.
    Retry.Due = FPlatformTime::Seconds() + Retry.Delay;
    Retry.Delay = FMath::Min(Retry.Delay * 2., 30.);
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::ScheduleReceiptCheck()
{
    GetWorldTimerManager().ClearTimer(ReceiptTimer);
    const auto View = Session() ? Session()->GetView() : nullptr;
    if (!View || bReceiptReadPending) return;
    double Due = TNumericLimits<double>::Max();
    if (Receipt && !ReceiptRetry.bSuspended && ReceiptOwnerMatches(View)) Due = ReceiptRetry.Due;
    for (const auto& Reply : TrackedReplies)
        if (!Reply->bInView && MayReadReply(*Reply)) Due = FMath::Min(Due, Reply->Retry.Due);
    for (const auto& Pending : CommandReceipts)
        if (!Pending->bSubmitting && ReceiptOwnerMatches(*Pending, View)) Due = FMath::Min(Due, Pending->Retry.Due);
    if (Due == TNumericLimits<double>::Max()) return;
    GetWorldTimerManager().SetTimer(ReceiptTimer, this, &AOpenLegendPlayer::ReconcileReceipts,
        static_cast<float>(FMath::Max(.01, Due - FPlatformTime::Seconds())), false);
}

void AOpenLegendPlayer::ReconcileReceipts()
{
    if (!Session() || !Session()->GetView() || bReceiptReadPending) return;
    const double Now = FPlatformTime::Seconds();
    if (Receipt && !ReceiptRetry.bSuspended && ReceiptRetry.Due <= Now
        && ReceiptOwnerMatches(Session()->GetView()))
    {
        ReconcileReceipt();
        return;
    }
    for (const auto& Pending : CommandReceipts)
    {
        if (!Pending->bSubmitting && Pending->Retry.Due <= Now && ReceiptOwnerMatches(*Pending, Session()->GetView()))
        {
            CheckCommandReceipt(Pending);
            return;
        }
    }
    for (const auto& Reply : TrackedReplies)
    {
        if (!Reply->bInView && Reply->Retry.Due <= Now && MayReadReply(*Reply))
        {
            CheckReply(Reply);
            return;
        }
    }
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::CheckCommandReceipt(TSharedPtr<FCommandReceipt> Pending)
{
    const uint64 Read = ++ReceiptReadGeneration;
    bReceiptReadPending = true;
    if (!Session()->Read(EOpenLegendRead::CommandReceipt, Pending->Body,
        [Weak = TWeakObjectPtr(this), Pending, Read](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->ReceiptReadGeneration == Read)
            {
                Self->bReceiptReadPending = false;
                if (Self->CommandReceipts.Contains(Pending)) Self->FinishCommandReceipt(Pending, Status, Result, true);
                Self->ScheduleReceiptCheck();
            }
        }))
    {
        bReceiptReadPending = false;
        FinishCommandReceipt(Pending, 0, nullptr, true);
    }
}

void AOpenLegendPlayer::FinishCommandReceipt(const TSharedPtr<FCommandReceipt>& Pending, int32 Status,
    const FObject& Result, bool bLookup)
{
    Pending->bSubmitting = false;
    if (!ReceiptOwnerMatches(*Pending, Session() ? Session()->GetView() : nullptr))
    {
        CommandReceipts.RemoveSingleSwap(Pending, EAllowShrinking::No);
        return;
    }
    const bool bCurrent = !bLookup || (Status == 200 && SameWireText(String(Result, TEXT("scope")), SelectionScope));
    const auto State = String(Result, TEXT("status"));
    const auto Resolved = bLookup ? Object(Result, TEXT("result")) : Result;
    bool bAccepted = false;
    const bool bResolved = bCurrent && (!bLookup || State == TEXT("resolved"))
        && HasGameplayResult(Status, Resolved, bAccepted);
    const bool bUnavailable = Status == 401 || Status == 403
        || (bLookup && bCurrent && (State == TEXT("unavailable") || State == TEXT("expired")));
    // Count only explicit misses toward the ordinary command's two checks.
    // Busy, disconnected or malformed responses say nothing about the effect.
    const bool bUnknown = bLookup && bCurrent && State == TEXT("unknown");
    if (!bResolved && !bUnavailable && !(bUnknown && Pending->bSawUnknown))
    {
        if (Attack && !bLookup) Attack->AcceptCommandResult(Pending->Body, nullptr);
        Pending->bSawUnknown |= bUnknown;
        DeferReceiptCheck(Pending->Retry);
        return;
    }

    const auto Body = Pending->Body;
    const auto Command = Object(Body, TEXT("command"));
    const auto Type = String(Command, TEXT("type"));
    const auto Message = bResolved ? String(Resolved, TEXT("message")) : FString();
    CommandReceipts.RemoveSingleSwap(Pending, EAllowShrinking::No);
    // An accepted transition is usable now. A failed observation cannot undo it.
    // The ordered view updates inventory, offer revisions, work and goals.
    const bool bStorageInspection = Type == TEXT("inspect-inventory") && !String(Command, TEXT("containerId")).IsEmpty()
        && (Object(Command, TEXT("expectedStorage")) || Object(Command, TEXT("afterWalk")));
    if (bStorageInspection) FinishStorageCommand(Body, bResolved && bAccepted);
    else if (bResolved && !bPickingBuildSite)
    {
        // Ordinary transfers commit the full requested amount or nothing.
        // A receipt for starting a timed pickup makes no such promise.
        uint64 Moved;
        if (bAccepted && Type == TEXT("transfer-item") && OpenLegendWire::ReadRevision(*Command, TEXT("quantity"), Moved))
            ShowOutcome(Moved == 1 ? FString(TEXT("Moved one item."))
                : FText::Format(FText::FromString(TEXT("Moved {0} items.")), FText::AsNumber(Moved)).ToString(),
                Pending->OutcomeOrder);
        else if (!Message.IsEmpty()) ShowOutcome(Message, Pending->OutcomeOrder);
    }
    if (InventoryWrite.Pin() == Pending)
    {
        if (!bResolved) ShowOutcome(TEXT("Inventory change not confirmed. Check your items before trying again."), Pending->OutcomeOrder);
        if (ReadingPanel && ReadingPanel.Get() != &SNullWidget::NullWidget.Get())
            ReportOpenLegendInventoryWrite(*ReadingPanel, Command, bResolved && bAccepted, Message);
    }
    if (Type == TEXT("handover"))
    {
        if (TradePanel && TradePanel.Get() != &SNullWidget::NullWidget.Get())
            ReportOpenLegendTradeWrite(*TradePanel, Command, bResolved && bAccepted, Message);
        if (bResolved && bAccepted && String(Command, TEXT("handoverOperation")) == TEXT("accept")
            && ReadingPanel && ReadingPanel.Get() != &SNullWidget::NullWidget.Get())
            ReportOpenLegendInventoryChanged(*ReadingPanel);
    }
    if (bResolved && Attack) Attack->AcceptCommandResult(Body, Resolved);
    else if (Attack) Attack->AbandonCommandResult(Body);
    if (CraftingPanel && CraftingPanel.Get() != &SNullWidget::NullWidget.Get())
        ReportOpenLegendCraftingAnswer(*CraftingPanel, Command, bResolved && bAccepted);
    FinishBuildRequest(Body, bResolved ? TOptional<bool>(bAccepted) : TOptional<bool>(),
        String(Resolved, TEXT("code")), Message);
    if ((Type == TEXT("journal") || Type == TEXT("goal")) && ReadingPanel
        && ReadingPanel.Get() != &SNullWidget::NullWidget.Get())
        ReportOpenLegendJournalWrite(*ReadingPanel, Command, bResolved && bAccepted);
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::SuspendSpeechDraft()
{
    if (!Composer || !bComposerOpen || ComposerOwner.IsEmpty()) return;
    SaveComposerDraft();
    if (auto Draft = CaptureComposerDraft())
        SuspendedSpeechDraft = FSuspendedSpeechDraft{ComposerOwner, DraftTarget, MoveTemp(Draft), ComposerMode, bUnaddressedSpeechDraft};
}

void AOpenLegendPlayer::RestoreSpeechDraft()
{
    // Take control leaves the menu open. Escape must dismiss that menu before
    // the draft can receive input, even when its old recipient has expired.
    if (!SuspendedSpeechDraft || !Steering.CanControl() || MenuPage != EOpenLegendMenuPage::Closed) return;
    const FSuspendedSpeechDraft Draft = MoveTemp(*SuspendedSpeechDraft);
    SuspendedSpeechDraft.Reset();
    if (!Composer || !Scene || !SameWireText(Draft.Owner, Session()->GetPrivateDraftOwner())) return;
    ComposerMode = Draft.Mode;
    bComposerOpen = true;
    ComposerOwner = Draft.Owner;
    ShowComposerDraft(Draft.Draft);
    if (ShowsReplyHistory()) ReadActiveReplies();
    const auto Contact = Draft.Target.IsEmpty() ? nullptr : Scene->CurrentContact(Draft.Target);
    FString Label;
    if (Draft.bNeedsRecipient || !ComposerSubject(Draft.Mode,Draft.Target,Label))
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
    FString Query = ComposerMode == EComposerMode::Act ? TEXT("?mode=act") : TEXT("?mode=speak");
    if (!DraftTarget.IsEmpty()) Query += TEXT("&targetId=") + FGenericPlatformHttp::UrlEncode(DraftTarget);
    ComposerReason = TEXT("Checking availability…");
    const FString Unconfirmed = TEXT("This action is unavailable right now.");
    const auto Weak = TWeakObjectPtr(this);
    const bool bStarted = Session()->ReadGet(EOpenLegendRead::InteractionAvailability, Query, [Weak, Selection, Draft, Unconfirmed](int32 Code, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || !Self->bComposerOpen || Self->SelectionGeneration != Selection || Self->ComposerGeneration != Draft) return;
        Self->bMaySpeak = Code == 200 && Bool(Result, TEXT("available"));
        Self->bReply = Bool(Result, TEXT("reply"));
        Self->ScheduleSpeechPreview();
        Self->SpeechAvailability=Result;
        const auto Name=String(Result,TEXT("recipientName"));
        if (!Name.IsEmpty()) Self->TargetName=Name;
        Self->RefreshAppeals();
        Self->ComposerReason = String(Result, TEXT("reason"));
        if (!Self->bMaySpeak && Self->ComposerReason.IsEmpty()) Self->ComposerReason = Unconfirmed;
    }, [Weak, Selection, Draft] {
        const auto* Self = Weak.Get();
        return Self && Self->bComposerOpen && Self->SelectionGeneration == Selection && Self->ComposerGeneration == Draft;
    });
    if (!bStarted) ComposerReason = Unconfirmed;
}

void AOpenLegendPlayer::Say()
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (View && bUnaddressedSpeechDraft)
    {
        ShowOutcome(TEXT("Choose a person to use your draft."));
        return;
    }
    FString CurrentLabel;
    if (!View || !Composer || !bComposerOpen || !CanSubmitWords() || !bMaySpeak
        || !ComposerSubject(ComposerMode,DraftTarget,CurrentLabel)) return;
    const FString Line = Composer->GetText().ToString().TrimStartAndEnd();
    if (Line.IsEmpty()) return;
    if (ComposerMode != EComposerMode::Speak) { SubmitTypedWords(Line); return; }
    if (MapProof.IsEmpty())
    {
        bSendAfterPreview = true;
        GetWorldTimerManager().ClearTimer(MapPreviewTimer);
        ReadSpeechPreview();
        return;
    }
    if (!bReply)
    {
        auto Command = MakeShared<FJsonObject>();
        Command->SetStringField(TEXT("type"), TEXT("say"));
        Command->SetStringField(TEXT("mapProof"), MapProof);
        if (!MapClarifications.IsEmpty()) Command->SetArrayField(TEXT("mapChoices"),MapClarifications);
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
    Request->SetStringField(TEXT("mapProof"), MapProof);
    if (!MapClarifications.IsEmpty()) Request->SetArrayField(TEXT("mapChoices"),MapClarifications);
    Request->SetStringField(TEXT("volume"), SpeechVolume);
    Request->SetStringField(TEXT("text"), Line);
    SubmitConversation(TEXT("/api/chat"), Request, true);
}

void AOpenLegendPlayer::SubmitConversation(const TCHAR* Route, TSharedPtr<FJsonObject> Request, bool bSubmitDraft)
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    ExpireReceipt();
    if (!View || !CanSubmitWords()) return;
    const FString Id = NewId();
    Request->SetStringField(TEXT("requestId"), Id);
    Receipt = MakeShared<FJsonObject>();
    ReceiptRoute = TEXT("/api/chat/receipt");
    Receipt->SetStringField(TEXT("requestId"), Id);
    Receipt->SetStringField(TEXT("timeline"), String(View, TEXT("saveTimeline")));
    SubmitRetainedRequest(View, Route, MoveTemp(Request), bSubmitDraft);
}

bool AOpenLegendPlayer::CanRetryConversation() const
{
    const auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    return !FailedReplyId.IsEmpty() && CanSubmitWords()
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

bool AOpenLegendPlayer::ShowsReplyHistory() const
{
    return bComposerOpen && MenuPage == EOpenLegendMenuPage::Closed
        && ComposerMode == EComposerMode::Speak && bReplyHistoryOpen;
}

void AOpenLegendPlayer::ReadActiveReplies(bool bMore)
{
    auto* SessionOwner = Session();
    if (!SessionOwner || !SessionOwner->GetView() || !ShowsReplyHistory()
        || bActiveRepliesLoading || (bMore && !ActiveReplyNext)) return;
    FString Query = TEXT("?active=1");
    if (bMore)
        Query += TEXT("&beforeCreatedAt=") + FString::Printf(TEXT("%.0f"), NumberOr(ActiveReplyNext, TEXT("createdAt"), 0))
            + TEXT("&beforeId=") + FGenericPlatformHttp::UrlEncode(String(ActiveReplyNext, TEXT("id")));
    const uint64 Request = ++ActiveReplyRequest;
    const FString Scope = SelectionScope;
    bActiveRepliesDirty = false;
    ActiveReplyNotice = FText::FromString(TEXT("Loading active replies…"));
    const auto Weak = TWeakObjectPtr(this);
    bActiveRepliesLoading = SessionOwner->ReadGet(EOpenLegendRead::AiJobs, Query, [Weak, Request, Scope, bMore](int32 Status, FObject Result)
    {
        const auto Self = Weak.Get();
        if (!Self || Self->ActiveReplyRequest != Request || !SameWireText(Self->SelectionScope, Scope)) return;
        Self->bActiveRepliesLoading = false;
        if (Status != 200 || !SameWireText(String(Result, TEXT("scope")), Scope))
        {
            if (Status == 401 || Status == 403)
            {
                Self->ActiveReplyStatus = FText::GetEmpty();
                Self->ActiveReplyNext.Reset();
            }
            Self->ActiveReplyNotice = FText::FromString(TEXT("Active replies are unavailable."));
            return;
        }
        Self->bOnLaterActiveReplyPage = bMore;
        Self->ActiveReplyNotice = FText::GetEmpty();
        Self->ActiveReplyNext = Object(Result, TEXT("next"));
        FString Text;
        for (const auto& Entry : Array(Result, TEXT("jobs")))
        {
            const auto Job = Record(Entry);
            if (String(Job, TEXT("kind")) != TEXT("chat")) continue;
            if (!Text.IsEmpty()) Text += TEXT("\n");
            const FString Message = String(Job, TEXT("message"));
            Text += Message.IsEmpty() ? TEXT("Waiting for a reply…") : Message;
        }
        Self->ActiveReplyStatus = FText::FromString(Text.IsEmpty()
            ? (Self->ActiveReplyNext ? TEXT("No active replies on this page.") : TEXT("No active replies.")) : Text);
        // These are permitted history rows, never a new owner for this draft's Cancel/Retry.
        if (Self->bActiveRepliesDirty && !bMore) Self->ReadActiveReplies();
    }, [Weak, Request] {
        const auto* Self = Weak.Get();
        return Self && Self->ActiveReplyRequest == Request && Self->ShowsReplyHistory();
    });
    if (!bActiveRepliesLoading) ActiveReplyNotice = FText::FromString(TEXT("Active replies are unavailable."));
}

bool AOpenLegendPlayer::MayReadReply(const FTrackedReply& Reply) const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    return View && SameWireText(Reply.Timeline, String(View, TEXT("saveTimeline")))
        && SameWireText(Reply.Owner, String(Object(View, TEXT("access")), TEXT("commandRecoveryScope")));
}

void AOpenLegendPlayer::UpdateCurrentReply()
{
    PendingJob = TrackedReplies.IsEmpty() ? FString() : TrackedReplies.Last()->Id;
}

void AOpenLegendPlayer::ApplyReplyJobs(const FObject& View)
{
    const auto Ai = Object(View, TEXT("ai"));
    const auto Jobs = Ai ? Ai->TryGetField(TEXT("jobs")) : nullptr;
    const FString ReadState = String(Ai, TEXT("readState"));
    const bool bJobsChanged = Jobs != ReplyJobs.Pin() || ReadState != ReplyJobsReadState;
    if (!bJobsChanged && PendingJob == ReplyJobsRequest) return;
    ReplyJobs = Jobs;
    ReplyJobsReadState = ReadState;
    for (const auto& Reply : TrackedReplies)
    {
        // The initial view may still be loading jobs. Its eventual publication
        // or an exact recovery read resolves this independently of new speech.
        Reply->bInView = ReadState != TEXT("ready") && ReadState != TEXT("unavailable");
    }
    if (ReadState != TEXT("ready") || !Jobs || Jobs->Type != EJson::Array)
    {
        if (ReadState == TEXT("unavailable") && RecentReplyStatus.IsEmpty())
            RecentReplyStatus = FText::FromString(TEXT("Reply status is unavailable."));
        ReplyJobsRequest = PendingJob;
        ScheduleReceiptCheck();
        return;
    }
    FString Recent;
    for (const auto& Entry : Array(Ai, TEXT("jobs")))
    {
        const auto Job = Record(Entry);
        const FString Code = String(Job, TEXT("status"));
        const FString Message = String(Job, TEXT("message"));
        if (String(Job, TEXT("kind")) == TEXT("chat"))
        {
            if (!Recent.IsEmpty()) Recent += TEXT("\n");
            Recent += Message.IsEmpty() ? (Code == TEXT("completed") ? TEXT("Reply completed.")
                : Code == TEXT("failed") ? TEXT("The reply could not finish.")
                : Code == TEXT("cancelled") ? TEXT("Reply cancelled.")
                : Code == TEXT("stale") ? TEXT("The reply ended because the situation changed.")
                : TEXT("Waiting for a reply…")) : Message;
        }
        const FString Id = String(Job, TEXT("id"));
        if (const auto* Found = TrackedReplies.FindByPredicate([&](const auto& Reply) {
            return SameWireText(Reply->Id, Id) && MayReadReply(*Reply);
        }))
        {
            const auto Reply = *Found;
            Reply->bInView = true;
            Reply->Retry = {};
            FinishReply(Reply, Code, Message);
        }
    }
    ReplyJobsRequest = PendingJob;
    RecentReplyStatus = FText::FromString(Recent);
    if (bJobsChanged && ShowsReplyHistory() && !bOnLaterActiveReplyPage)
    {
        if (bActiveRepliesLoading) bActiveRepliesDirty = true;
        else ReadActiveReplies();
    }
    ScheduleReceiptCheck();
}

bool AOpenLegendPlayer::FinishReply(const TSharedPtr<FTrackedReply>& Reply, const FString& Status, const FString& Message)
{
    const bool bFailed = Status == TEXT("failed");
    if (!bFailed && Status != TEXT("completed") && Status != TEXT("cancelled") && Status != TEXT("stale")) return false;
    const bool bCurrent = SameWireText(PendingJob, Reply->Id);
    if (bFailed && Reply->Route == TEXT("/api/chat/receipt"))
    {
        FailedReplyId = Reply->Id;
        FailedReplyMessage = Message;
    }
    TrackedReplies.RemoveSingle(Reply);
    UpdateCurrentReply();
    if (bCurrent && !Message.IsEmpty()) ShowOutcome(Message);
    return true;
}

void AOpenLegendPlayer::CheckReply(const TSharedPtr<FTrackedReply>& Reply)
{
    if (!MayReadReply(*Reply)) return;
    const uint64 Read = ++ReceiptReadGeneration;
    bReceiptReadPending = true;
    const auto Observation = Reply->Route == TEXT("/api/chat/receipt") ? EOpenLegendRead::ChatReceipt
        : EOpenLegendRead::ActionAttemptReceipt;
    if (!Session()->Read(Observation, Reply->Receipt,
        [Weak = TWeakObjectPtr(this), Reply, Read](int32 Code, FObject Result)
        {
            auto* Self = Weak.Get();
            if (!Self || Self->ReceiptReadGeneration != Read) return;
            Self->bReceiptReadPending = false;
            if (Self->TrackedReplies.Contains(Reply) && Self->MayReadReply(*Reply))
            {
                const auto State = String(Result, TEXT("status"));
                const bool bCurrent = Code == 200 && SameWireText(String(Result, TEXT("scope")), Self->SelectionScope);
                const auto Original = bCurrent && State == TEXT("resolved") ? Object(Result, TEXT("result")) : nullptr;
                if (Original && SameWireText(String(Original, TEXT("jobId")), Reply->Id))
                    Self->FinishReply(Reply, String(Original, TEXT("jobStatus")), String(Original, TEXT("message")));
                else if (Code == 401 || Code == 403 || (bCurrent && (State == TEXT("expired") || State == TEXT("unavailable"))))
                {
                    Self->TrackedReplies.RemoveSingle(Reply);
                    Self->UpdateCurrentReply();
                }
                if (Self->TrackedReplies.Contains(Reply)) Self->DeferReceiptCheck(Reply->Retry);
            }
            Self->ScheduleReceiptCheck();
        }))
    {
        bReceiptReadPending = false;
        DeferReceiptCheck(Reply->Retry);
    }
}

bool AOpenLegendPlayer::SubmitRetainedRequest(const FObject& View, const TCHAR* Route, TSharedPtr<FJsonObject> Body,
    bool bSubmitDraft)
{
    const auto Access = Object(View, TEXT("access"));
    ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
    ReceiptTimeline = String(View, TEXT("saveTimeline"));
    ReceiptRetry = {};
    if (!Session()->RetainPendingReceipt(ReceiptRoute, *Receipt, ReceiptHandle))
    {
        FinishReceipt();
        ShowOutcome(TEXT("Could not send the request. Try again."));
        return false;
    }
    if (bSubmitDraft) RememberSubmittedDraft();
    return SendRetainedRequest(Route, MoveTemp(Body));
}

bool AOpenLegendPlayer::SendRetainedRequest(const TCHAR* Route, TSharedPtr<FJsonObject> Body)
{
    auto* SessionOwner = Session();
    if (SessionOwner && SessionOwner->Send(Route, MoveTemp(Body),
        [Weak = TWeakObjectPtr(this), Original = Receipt](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->Receipt == Original) Self->FinishRequest(Status, Result, false);
        }))
    {
        ReceiptOutcomeOrder = ++NextOutcomeOrder;
#if UE_BUILD_DEVELOPMENT
        if (PointerCheck) ++PointerCheck->Commands;
#endif
        Outcome.Reset();
        PendingNoticeAt = FPlatformTime::Seconds() + 0.5;
        // Rust may already have accepted the words while the acknowledgement
        // stalls. Let the exact read settle them before the HTTP timeout.
        DeferReceiptCheck(ReceiptRetry);
        return true;
    }
    FinishReceipt();
    ShowOutcome(TEXT("Could not send the request. Try again."));
    return false;
}

bool AOpenLegendPlayer::ShowsPendingNotice() const
{
    return Receipt && !ReceiptRetry.bSuspended && !ReceiptHandle.IsExpired()
        && FPlatformTime::Seconds() >= PendingNoticeAt;
}

void AOpenLegendPlayer::ShowOutcome(FString Text, uint64 Order)
{
    if (Order == 0) Order = ++NextOutcomeOrder;
    if (Order < ShownOutcomeOrder) return;
    ShownOutcomeOrder = Order;
    Outcome = MoveTemp(Text);
    constexpr double NoticeSeconds = 6;
    OutcomeUntil = FPlatformTime::Seconds() + NoticeSeconds;
}

bool AOpenLegendPlayer::HasVisibleOutcome() const
{
    return !Outcome.IsEmpty() && (bPickingBuildSite || FPlatformTime::Seconds() < OutcomeUntil);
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
    SettleSubmittedDraft(false);
    ReceiptHandle = {};
    Receipt.Reset();
    ReceiptRetry = {};
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::FinishRequest(int32 Status, const FObject& Result, bool bLookup)
{
    if (!ReceiptOwnerMatches(Session() ? Session()->GetView() : nullptr)) return;
    if (Status == 401 || Status == 403)
    {
        FinishReceipt();
        return;
    }
    bool bAccepted = false;
    const FString Job = String(Result, TEXT("jobId"));
    const FString JobStatus = String(Result, TEXT("jobStatus"));
    if (!HasGameplayResult(Status, Result, bAccepted) || Job.IsEmpty() != JobStatus.IsEmpty())
    {
        if (bLookup) DeferReceiptCheck(ReceiptRetry);
        return;
    }
    const FString Message = String(Result, TEXT("message"));
    const bool bActive = JobStatus == TEXT("queued") || JobStatus == TEXT("judging") || JobStatus == TEXT("generating");
    if (!Job.IsEmpty())
    {
        // A job's accepted words and its eventual result settle separately.
        // Keep only the request needed to observe that job, releasing the draft
        // submission even when the initial acknowledgement arrives last.
        auto Reply = MakeShared<FTrackedReply>();
        Reply->Id = Job;
        Reply->Route = ReceiptRoute;
        Reply->Receipt = Receipt;
        Reply->Owner = ReceiptOwner;
        Reply->Timeline = ReceiptTimeline;
        TrackedReplies.Add(Reply);
        UpdateCurrentReply();
        SettleSubmittedDraft(bAccepted || !JobStatus.IsEmpty());
        FinishReceipt();
        if (!bActive && FinishReply(Reply, JobStatus, Message)) return;
        // These jobs already settled their submissions. Keep recent observers
        // bounded without disabling Send. Older jobs remain in authorized history.
        if (TrackedReplies.Num() > UOpenLegendSession::MaxTrackedCommands)
            TrackedReplies.RemoveAt(0, 1, EAllowShrinking::No);
        ReplyJobs.Reset();
        ApplyReplyJobs(Session()->GetView());
        return;
    }
    if (!Message.IsEmpty()) ShowOutcome(Message, ReceiptOutcomeOrder);
    SettleSubmittedDraft(bAccepted);
    FinishReceipt();
}

void AOpenLegendPlayer::ReconcileReceipt()
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!Receipt || bReceiptReadPending || !ReceiptOwnerMatches(View) || ExpireReceipt()) return;
    const uint64 Read = ++ReceiptReadGeneration;
    const auto Observation = ReceiptRoute == TEXT("/api/chat/receipt") ? EOpenLegendRead::ChatReceipt
        : ReceiptRoute == TEXT("/api/action-attempt/receipt") ? EOpenLegendRead::ActionAttemptReceipt
        : EOpenLegendRead::CommandReceipt;
    bReceiptReadPending = SessionOwner->Read(Observation, Receipt, [Weak = TWeakObjectPtr(this), Lookup = Receipt, Read](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || Self->ReceiptReadGeneration != Read) return;
        Self->bReceiptReadPending = false;
        // The original response may already have resolved this exact request.
        if (Self->Receipt != Lookup) { Self->ScheduleReceiptCheck(); return; }
        const FString State = String(Result, TEXT("status"));
        const bool bCurrent = Status == 200 && SameWireText(String(Result, TEXT("scope")), Self->SelectionScope);
        if (bCurrent && State == TEXT("resolved"))
        {
            if (const auto Original = Object(Result, TEXT("result")))
            {
                Self->FinishRequest(Status, Original, true);
                Self->ScheduleReceiptCheck();
                return;
            }
        }
        if (bCurrent && State == TEXT("expired"))
        {
            Self->FinishReceipt();
            Self->ShowOutcome(TEXT("The result could not be confirmed. Your game may already reflect it."));
        }
        else if (Status == 401 || Status == 403 || (bCurrent && State == TEXT("unavailable")))
        {
            Self->ReceiptRetry.bSuspended = true;
            Self->ShowOutcome(TEXT("This result is unavailable with your current access."));
            Self->ScheduleReceiptCheck();
        }
        else Self->DeferReceiptCheck(Self->ReceiptRetry);
    });
    if (!bReceiptReadPending) DeferReceiptCheck(ReceiptRetry);
}

void AOpenLegendPlayer::CancelConversation()
{
    auto* SessionOwner = Session();
    if (!SessionOwner || !SessionOwner->GetView()) return;
    if (PendingJob.IsEmpty())
    {
        ShowOutcome(Receipt && ReceiptRoute == TEXT("/api/chat/receipt")
            ? TEXT("Waiting for the game to confirm the reply before cancelling.")
            : TEXT("There is no pending reply to cancel."));
        return;
    }
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("jobId"), PendingJob);
    if (TrackedReplies.IsEmpty()) return;
    const auto Reply = TrackedReplies.Last();
    const bool bStarted = SessionOwner->Send(TEXT("/api/ai/cancel"), Request,
        [Weak = TWeakObjectPtr(this), Reply](int32 Code, FObject Result)
        {
            auto* Self = Weak.Get();
            if (!Self || !Self->TrackedReplies.Contains(Reply) || !Self->MayReadReply(*Reply)) return;
            if (!Result || Code == 0 || Code >= 500)
            {
                Reply->bInView = false;
                Reply->Retry = {};
                Self->DeferReceiptCheck(Reply->Retry);
            }
            else if (const auto Message = String(Result, TEXT("message")); !Message.IsEmpty())
                Self->ShowOutcome(Message);
        });
    if (!bStarted) ShowOutcome(TEXT("Could not request cancellation. Try again."));
}

FText AOpenLegendPlayer::HudLine() const
{
    const auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!View) return FText::FromString(SessionStatus.IsEmpty() ? TEXT("Opening the world…") : SessionStatus);
    if (!bHasPresentedWorld) return FText::FromString(bOpeningFrameUnavailable
        ? TEXT("The scene is unavailable.") : TEXT("Preparing the scene…"));
    FString Top = String(Object(View, TEXT("presentation")), TEXT("worldName"));
    if (!TargetName.IsEmpty()) Top += TEXT("  |  ") + TargetName;
    if (Bool(Object(View, TEXT("access")), TEXT("controlledElsewhere")))
        Top += TEXT("\nAnother session controls this character.");
    if (!Outcome.IsEmpty()) Top += TEXT("\n") + Outcome;
    return FText::FromString(Top);
}

void AOpenLegendPlayer::TogglePause()
{
    auto* SessionOwner = Session();
    const auto View = SessionOwner ? SessionOwner->GetView() : nullptr;
    if (!View || MenuPage != EOpenLegendMenuPage::Game || !Bool(Object(View, TEXT("access")), TEXT("canPauseWorld"))) return;
    auto Request = MakeShared<FJsonObject>();
    Request->SetBoolField(TEXT("paused"), !Bool(Object(View, TEXT("clock")), TEXT("paused")));
    ReleaseInput();
    SessionOwner->Send(TEXT("/api/control"), Request, [Weak = TWeakObjectPtr(this)](int32, FObject Result)
    {
        if (auto* Self = Weak.Get())
            Self->ShowOutcome(Bool(Result, TEXT("ok")) ? FString() : String(Result, TEXT("message")));
    });
}
