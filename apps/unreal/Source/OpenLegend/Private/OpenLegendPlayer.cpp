#include "OpenLegendPlayer.h"
#include "OpenLegendPreferences.h"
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
        SetViewTarget(ViewCamera);
    }
    if (auto* Owner = Session())
    {
        ViewListener = Owner->OnViewChanged.AddUObject(this, &AOpenLegendPlayer::ApplyView);
        StatusListener = Owner->OnStatusChanged.AddWeakLambda(this, [this](const FText& Status)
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
        if (!Origin.IsEmpty()) Owner->Connect(Origin, World);
        else SessionStatus = TEXT("Choose a configured Open Legend installation.");
    }
    BuildHud();
    // Initial loading may finish between input setup and this listener's registration.
    ApplySavedPreferences();
    ApplyInputMode();
    ApplyView();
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
    if (auto* Owner = Session())
    {
        Owner->SetPresent(false);
        Owner->OnViewChanged.Remove(ViewListener);
        Owner->OnStatusChanged.Remove(StatusListener);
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
    Super::FlushPressedKeys();
}

bool AOpenLegendPlayer::InputKey(const FInputKeyEventArgs& Params)
{
    if (bPickingBuildSite && (Params.Event == IE_Pressed || Params.Event == IE_Repeat)
        && BuildPlacementKey(Params.Key, Params.Event == IE_Repeat)) return true;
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
            FVector2D Cursor;
            const bool Click = Params.Key == EKeys::RightMouseButton && OrbitPress.IsSet()
                && !bOrbitDragged && CanUseWorldControls() && GetMousePosition(Cursor.X, Cursor.Y);
            if (bOrbitDragged)
                UE_LOG(LogOpenLegendPointer,Verbose,TEXT("Right drag released; camera changed yaw %.2f pitch %.2f"),
                    FRotator::NormalizeAxis(LookYaw-OrbitAngles.X),LookPitch-OrbitAngles.Y);
            EndOrbit();
            // The viewport pick uses render pixels. The popup belongs to Slate and
            // must start from the screen cursor sampled during this button event.
            if (Click) OpenContextAtCursor(Cursor, FSlateApplication::Get().GetCursorPos());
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

void AOpenLegendPlayer::PressAxis(const FInputActionInstance&, EAxis Axis, bool bDown)
{
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    if (bDown && (!CanUseWorldControls() || !Steering.CanSteer() || (Attack && Attack->BlocksSteering())
        || HasWalkingModifier(FSlateApplication::Get().GetModifierKeys()))) return;
    // The action still owns admission. Use its local timestamp if the input
    // producer did not supply a raw hardware timestamp.
    if (bDown && WalkPressedAt == 0) WalkPressedAt = FPlatformTime::Cycles64();
    if (bDown)
    {
        ClearWalkMarker();
        if (auto* Owner = Session()) Owner->WithdrawWalkReply();
    }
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
    ResetPreparedPointCursor();
    ReleaseSteering();
}

void AOpenLegendPlayer::ReleaseSteering()
{
    for (bool& Key : bKeys) Key = false;
    WalkPressedAt = 0;
    Direction = FVector2D::ZeroVector;
    bDirectionChanged = false;
    if (auto* Owner = Session()) Steering.Stop(*Owner, FPlatformTime::Seconds());
}

void AOpenLegendPlayer::OnApplicationActivationChanged(bool bActive)
{
    if (bWasActive == bActive) return;
    bWasActive = bActive;
    if (bActive) RefreshSystemGlassMotion();
    if (!bActive)
    {
        LastWorldAimCursor.Reset();
        LastWorldAim.Reset();
        ResetWorldHover();
        if (auto Popup=ContextPopup.Pin()) Popup->Dismiss();
        ReleaseInput();
        if (Attack) Attack->Cancel();
    }
    // Process queued withdrawals before accepting foreground input.
    if (auto* Owner = Session()) Owner->SetPresent(bActive);
}

void AOpenLegendPlayer::PlayerTick(float DeltaSeconds)
{
    Super::PlayerTick(DeltaSeconds);
    auto* Owner = Session();
    if (!Owner || !ViewCamera || !Scene) return;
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
    double StartAge = 0;
    if (bDirectionChanged && WalkPressedAt != 0)
    {
        const uint64 Sampled = FPlatformTime::Cycles64();
        if (Sampled > WalkPressedAt)
            StartAge = FMath::Min<double>(DeltaSeconds, FPlatformTime::ToSeconds64(Sampled - WalkPressedAt));
    }
    Steering.Update(*Owner, Now, Direction, bWalkKeyHeld, bDirectionChanged, StartAge,
        Attack ? Attack->PendingRelease() : nullptr, AttackRenewed);
    if (Steering.ConsumeGestureInterruption()) ReleaseSteering();
    WalkPressedAt = 0;
    bDirectionChanged = false;
    if (!Steering.HasPose()) return;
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
    UpdateBuildPlacement();
    if (!bHasPresentedWorld && Owner->GetView())
    {
        const auto Frame = Scene->OpeningFrameState();
        bOpeningFrameUnavailable = Frame == EOpenLegendOpeningFrame::Unavailable;
        if (Frame == EOpenLegendOpeningFrame::Ready)
        {
            bHasPresentedWorld = true;
            if (bWasActive) FSlateApplication::Get().SetAllUserFocusToGameViewport();
        }
    }
}

void AOpenLegendPlayer::ApplyView()
{
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    const bool bWalkDestination = WalkMarker && !WalkMarker->BatchedLines.IsEmpty();
    const bool bKeepGesture = Steering.AcceptView(View, Scene, bWalkDestination);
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
        if (Owner && Owner->IsViewTemporarilyUnavailable())
        {
            if (bScopeChanged) SuspendSpeechDraft();
        }
        else
        {
            SuspendedSpeechDraft.Reset();
            bLookReady = false;
            bHasPresentedWorld = false;
            bOpeningFrameUnavailable = false;
            // A reconnect can restore the drawer. A new session must not inherit it.
            if (MenuPage == EOpenLegendMenuPage::Game) ShowMenu(EOpenLegendMenuPage::Closed);
        }
    }
    if (bScopeChanged)
    {
        ClearWalkMarker();
        EndOrbit();
        CancelPick();
        bAttackPointerHeld = false;
        Outcome.Reset();
        ++BuildRequest;
        ResetBuildDraft();
        ClearBoundaryBuildPresentation();
        bPickingBuildSite = false;
        if (BuildChoices) BuildChoices->ClearChildren();
        if (CampBuildChoices) CampBuildChoices->ClearChildren();
        ReplyWords.Reset();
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
        bComposerOpen = false;
        ResetWorldHover();
    }
    else if (View && bComposerOpen && !SameWireText(ComposerOwner, Owner->GetPrivateDraftOwner()))
    {
        CloseWorldComposer();
    }
    UpdateAllowanceScope(View);
    if (bScopeChanged && View && MenuPage == EOpenLegendMenuPage::Building) ReadBuildChoices();
    else UpdateBoundaryBuildView(View);
    UpdateDeathNotice(View);
    UpdateRecentSpeech(View);
    if (!View)
    {
        SuspendReceiptChecks();
        RecentReplyStatus = FText::GetEmpty();
        bReplyJobVisible = false;
        bSending = false;
        const bool bTemporary = Owner && Owner->IsViewTemporarilyUnavailable();
        if (!bTemporary && Receipt) FinishReceipt(true);
        for (auto* Pending : {&StopReceipt, &TradeReceipt, &TradeEndingReceipt, &JournalReceipt})
        {
            Pending->bBusy = Pending->bSubmitting = false;
            if (!bTemporary)
            {
                UOpenLegendSession::ClearPendingReceipt(Pending->Handle);
                *Pending = {};
            }
        }
        return;
    }
    const bool bRestore = !bCheckedReceipt && !Receipt;
    bCheckedReceipt = true;
    if (bRestore && Owner->LoadPendingReceipt(ReceiptRoute, Receipt, ReceiptHandle))
    {
        ReceiptTimeline = Timeline;
        ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
    }
    if (bScopeChanged || bRestore) RestoreCommandReceipts(View);
    ApplyReplyJobs(View);
    if (bScopeChanged || bRestore)
    {
        ReceiptRetry = {};
        for (auto* Pending : {&StopReceipt, &TradeReceipt, &TradeEndingReceipt, &JournalReceipt}) Pending->Retry = {};
        ScheduleReceiptCheck();
    }
    if (bScopeChanged) RestoreSpeechDraft();
    if (bChoosingContact && MenuPage == EOpenLegendMenuPage::InView) RefreshContactChoices(View);
    bool bKeepStaleInspection = false;
    if (CatalogueKey.IsSet() && !CatalogueIsCurrent(View))
    {
        // Inventory changes after a successful action can expire its offers
        // while the same contact is still permitted. The old rows stay read-only.
        bKeepStaleInspection = MenuPage == EOpenLegendMenuPage::Actions && Steering.CanControl()
            && !Target.IsEmpty() && Scene && Scene->CurrentContact(Target);
        if (IsTradeOpen())
        {
            InvalidateOfferCatalogue();
            if (Choices) Choices->ClearChildren();
        }
        else if (bKeepStaleInspection) bCatalogueNeedsRefresh = true;
        else
        {
            ClearSelection(true);
            ShowOfferMessage(TEXT("Actions changed. Open Actions again."));
        }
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
            if (MenuPage == EOpenLegendMenuPage::Actions) RefreshContactDetails(Body);
            const FString Revision = String(Body, TEXT("contextActionRevision"));
            if (!bKeepStaleInspection && !TargetRevision.Equals(Revision, ESearchCase::CaseSensitive))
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

void AOpenLegendPlayer::ApplySavedPreferences()
{
    RestoreSpeechVolume();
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
    LookPitch = ViewAngle == ECamera::Elevated ? -FMath::RadiansToDegrees(.68) : -12;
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
    ++WalkMarkerGeneration;
    bWalkReplyPending = false;
    if (WalkMarker) WalkMarker->Flush();
}

void AOpenLegendPlayer::ShowWalkMarker(const FSelectionHit& Hit)
{
    ++WalkMarkerGeneration;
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
    if (bChoosingContact || CatalogueKey.IsSet() || !Target.IsEmpty() || bSelfContext || bGroundContext) ClearSelection();
    if (!Hit) return;
    if (Hit->Surface.IsEmpty())
    {
        ShowOutcome(TEXT("You can’t walk there."));
        return;
    }
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    const FString Epoch = String(View, TEXT("commandEpoch"));
    auto Command = MakeShared<FJsonObject>();
    Command->SetStringField(TEXT("type"), TEXT("move"));
    if (Epoch.IsEmpty() || !Steering.StampMovementIntent(*Command))
    {
        ShowOutcome(TEXT("Could not send the walk. Click a destination to try again."));
        return;
    }
    auto Destination = EncodePoint(Hit->Position);
    Destination->SetStringField(TEXT("surfaceId"), Hit->Surface);
    Command->SetObjectField(TEXT("position"), Destination);
    auto Body = MakeShared<FJsonObject>();
    Body->SetStringField(TEXT("commandId"), NewId());
    Body->SetStringField(TEXT("commandEpoch"), Epoch);
    Body->SetObjectField(TEXT("command"), Command);
    ShowWalkMarker(*Hit);
    const uint64 Marker = WalkMarkerGeneration;
    if (Owner->SendWalk(Body, [Weak = TWeakObjectPtr(this), Marker](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || Self->WalkMarkerGeneration != Marker) return;
        Self->bWalkReplyPending = false;
        if (Bool(Result, TEXT("ok"))) return;
        Self->ClearWalkMarker();
        const FString Reason = Status == 0 ? FString() : String(Result, TEXT("message"));
        Self->ShowOutcome(Reason.IsEmpty() ? TEXT("Could not confirm the walk. You can click another destination.") : Reason);
    }))
    {
        bWalkReplyPending = true;
        Steering.BeginWalkPresentation();
#if UE_BUILD_DEVELOPMENT
        if (PointerCheck) ++PointerCheck->Commands;
#endif
        UE_LOG(LogOpenLegendPointer, Verbose, TEXT("Left click requested a walk"));
        return;
    }
    ClearWalkMarker();
    ShowOutcome(TEXT("Could not send the walk. Click a destination to try again."));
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
    bCatalogueNeedsRefresh = false;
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
    const auto* Owner = Session();
    if (!Owner || !Steering.CanControl() || !Scene) return;
    if (!ShowMenu(EOpenLegendMenuPage::InView)) return;
    ClearSelection(true);
    bChoosingContact = true;
    RefreshContactChoices(Owner->GetView());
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
    const auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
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
    if (!CatalogueKey || bCatalogueNeedsRefresh || !View || !Steering.CanControl()) return false;
    // Slate asks each visible row whether it can be used. Share the
    // current dependency check until the session publishes a new view.
    if (View == CheckedCatalogueView.Pin()) return bCatalogueCurrentForCheckedView;
    CheckedCatalogueView = View;
    bCatalogueCurrentForCheckedView = false;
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
    bCatalogueCurrentForCheckedView = true;
    return true;
}

bool AOpenLegendPlayer::OffersAreCurrent(uint64 Generation)
{
    auto* Owner = Session();
    return Owner && Steering.CanControl() && Generation == SelectionGeneration
        && (CatalogueKey.IsSet() ? CatalogueIsCurrent(Owner->GetView()) : bGroundContext || bSelfContext || SelectionIsCurrent(Generation));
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
    for (const TCHAR* Field : {TEXT("description"), TEXT("status"), TEXT("traits"), TEXT("contents")})
        Fields.Add(Body->TryGetField(Field));
    if (Fields == ContactDetailFields) return;
    ContactDetailFields = MoveTemp(Fields);
    ContactDetails->ClearChildren();
    const auto& Style = FMenuStyle::Get();
    const auto AddText = [&](const FString& Words, const FSlateFontInfo& Font, const FLinearColor& Ink) {
        if (!Words.IsEmpty()) ContactDetails->AddSlot().AutoHeight().Padding(0, 0, 0, 4)[
            SNew(STextBlock).Font(Font).ColorAndOpacity(Ink).AutoWrapText(true).Text(FText::FromString(Words))];
    };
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

void AOpenLegendPlayer::RequestOffers(TSharedPtr<FJsonObject> Context, bool bFocusSearch, TOptional<FText> PreviousQuery,
    TOptional<TArray<FObject>> ReadyRows)
{
    auto* Owner = Session();
    const auto RequestView = Owner ? Owner->GetView() : nullptr;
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
    const auto ReadCurrent = [Weak, Selection] {
        auto* Player = Weak.Get();
        return Player && Player->MenuPage == EOpenLegendMenuPage::Actions && Player->OffersAreCurrent(Selection);
    };
    const auto Current = [Weak, ReadCurrent] { return ReadCurrent() && Weak->CanSubmitCommand(); };
    const bool bAwaitRows = !ReadyRows;
    const auto Offers = MakeOpenLegendActionList(ReadyRows ? MoveTemp(*ReadyRows) : TArray<FObject>(), Current,
        [Weak, Current](FObject Choice) { if (Current()) Weak->RunWorldChoice(Choice); }, bAwaitRows,
        PreviousQuery.Get(FText::GetEmpty()), ReadCurrent);
    Choices->AddSlot().AutoHeight()[Offers];
    if (!Target.IsEmpty())
    {
        const auto IsStale = [Weak, Selection]
        {
            auto* Player = Weak.Get();
            return Player && Player->SelectionIsCurrent(Selection)
                && Player->MenuPage == EOpenLegendMenuPage::Actions && !Player->OffersAreCurrent(Selection);
        };
        const auto& Style = FMenuStyle::Get();
        Choices->AddSlot().AutoHeight().Padding(0, 4)[
            SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(FText::FromString(TEXT("Refresh actions")))
                .Visibility_Lambda([IsStale] { return IsStale() ? EVisibility::Visible : EVisibility::Collapsed; })
                .IsEnabled_Lambda([Weak] { return Weak.IsValid() && Weak->CanSubmitCommand(); })
                .OnClicked_Lambda([Weak, IsStale, Offers, Contact = Target]
                {
                    if (IsStale() && Weak->CanSubmitCommand())
                    {
                        const FString Selected = Contact;
                        Weak->OpenOffers(Selected, true, OpenLegendActionListQuery(*Offers));
                    }
                    return FReply::Handled();
                })];
    }
    // The prior focus may belong to a contact row removed by ClearSelection.
    // Transfer it to the new panel while the asynchronous choices arrive.
    if (bFocusSearch) FocusOpenLegendActionSearch(*Offers);
    if (!bAwaitRows) return;
    const auto ShowError = [Offers](const FString& Reason) {
        SetOpenLegendActionListResult(*Offers, {},
            Reason.IsEmpty() ? FString(TEXT("Could not load actions. Try opening them again.")) : Reason);
    };
    const bool bSent = Owner->Send(TEXT("/api/actions"), MoveTemp(Context),
        [Weak, ReadCurrent, bWorldCatalogue, RequestEntities, Offers, ShowError](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || !Self->Choices || !ReadCurrent()) return;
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
    return Steering.CanControl() && !bSending && !JournalReceipt.bSubmitting && !TradeReceipt.bSubmitting
        && (!Receipt || ReceiptHandle.IsExpired());
}

bool AOpenLegendPlayer::SubmitCommand(TSharedPtr<FJsonObject> Command, const FString& CommandId)
{
    const auto Kind = String(Command, TEXT("type"));
    const auto Handover = String(Command, TEXT("handoverOperation"));
    if (Kind == TEXT("handover") && (Handover == TEXT("withdraw") || Handover == TEXT("decline"))
        && !String(Command, TEXT("offerId")).IsEmpty() && NumberOr(Command, TEXT("expectedOfferRevision"), -1.) >= 0.)
        return SendReceiptCommand(EOpenLegendReceiptGroup::TradeEnding, MoveTemp(Command), CommandId);
    if (Kind == TEXT("handover"))
        return SendReceiptCommand(EOpenLegendReceiptGroup::Trade, MoveTemp(Command), CommandId);
    if (Kind == TEXT("cancel") && (!String(Command, TEXT("expectedWork")).IsEmpty() ||
        !String(Command, TEXT("expectedActionId")).IsEmpty() || bWalkReplyPending))
        return SendReceiptCommand(EOpenLegendReceiptGroup::Stop, MoveTemp(Command), CommandId);
    if (Kind == TEXT("goal") || Kind == TEXT("journal"))
        return SendReceiptCommand(EOpenLegendReceiptGroup::Journal, MoveTemp(Command), CommandId);
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!View || !CanSubmitCommand() || ExpireReceipt()) return false;
    const FString Epoch = String(View, TEXT("commandEpoch"));
    if (Epoch.IsEmpty()) return false;
    Receipt = MakeShared<FJsonObject>();
    Receipt->SetStringField(TEXT("commandId"), CommandId.IsEmpty() ? NewId() : CommandId);
    Receipt->SetStringField(TEXT("commandEpoch"), Epoch);
    Receipt->SetObjectField(TEXT("command"), Command);
    ReceiptRoute = TEXT("/api/command/receipt");
    return SubmitRetainedRequest(View, TEXT("/api/command"), Receipt, Kind == TEXT("say"));
}

AOpenLegendPlayer::FCommandReceipt& AOpenLegendPlayer::CommandReceipt(EOpenLegendReceiptGroup Group)
{
    return Group == EOpenLegendReceiptGroup::Stop ? StopReceipt
        : Group == EOpenLegendReceiptGroup::Journal ? JournalReceipt
        : Group == EOpenLegendReceiptGroup::Trade ? TradeReceipt : TradeEndingReceipt;
}

const AOpenLegendPlayer::FCommandReceipt& AOpenLegendPlayer::CommandReceipt(EOpenLegendReceiptGroup Group) const
{
    return Group == EOpenLegendReceiptGroup::Stop ? StopReceipt
        : Group == EOpenLegendReceiptGroup::Journal ? JournalReceipt
        : Group == EOpenLegendReceiptGroup::Trade ? TradeReceipt : TradeEndingReceipt;
}

FObject AOpenLegendPlayer::StopChoice() const
{
    const auto View = Session() ? Session()->GetView() : nullptr;
    for (const auto& Entry : Array(Object(View, TEXT("player")), TEXT("controls")))
    {
        const auto Choice = Record(Entry);
        if (String(Object(Choice, TEXT("command")), TEXT("type")) == TEXT("cancel")) return Choice;
    }
    if (bWalkReplyPending)
    {
        static const FObject StopWalk = [] {
            auto Command = MakeShared<FJsonObject>();
            Command->SetStringField(TEXT("type"), TEXT("cancel"));
            auto Choice = MakeShared<FJsonObject>();
            Choice->SetStringField(TEXT("label"), TEXT("Stop walking"));
            Choice->SetBoolField(TEXT("enabled"), true);
            Choice->SetObjectField(TEXT("command"), Command);
            return Choice;
        }();
        return StopWalk;
    }
    return nullptr;
}

bool AOpenLegendPlayer::CanSendReceiptCommand(EOpenLegendReceiptGroup Group) const
{
    const auto& Pending = CommandReceipt(Group);
    return Steering.CanControl() && (!Pending.Body || Pending.Handle.IsExpired())
        && ((Group != EOpenLegendReceiptGroup::Journal && Group != EOpenLegendReceiptGroup::Trade) || CanSubmitCommand());
}

bool AOpenLegendPlayer::ReceiptOwnerMatches(const FCommandReceipt& Pending, const FObject& View) const
{
    return View && SameWireText(Pending.Timeline, String(View, TEXT("saveTimeline")))
        && SameWireText(Pending.Owner, String(Object(View, TEXT("access")), TEXT("commandRecoveryScope")));
}

bool AOpenLegendPlayer::CanCheckReceipt(EOpenLegendReceiptGroup Group) const
{
    const auto& Pending = CommandReceipt(Group);
    const auto View = Session() ? Session()->GetView() : nullptr;
    return Pending.Body && !Pending.bBusy && !Pending.Retry.bSuspended && ReceiptOwnerMatches(Pending, View);
}

void AOpenLegendPlayer::RestoreCommandReceipts(const FObject& View)
{
    auto* Owner = Session();
    if (!Owner || !View) return;
    for (const auto Group : {EOpenLegendReceiptGroup::Stop, EOpenLegendReceiptGroup::Trade,
        EOpenLegendReceiptGroup::TradeEnding, EOpenLegendReceiptGroup::Journal})
    {
        auto& Pending = CommandReceipt(Group);
        if (Pending.Body && !ReceiptOwnerMatches(Pending, View))
        {
            UOpenLegendSession::ClearPendingReceipt(Pending.Handle);
            Pending = {};
        }
        if (Pending.Body) continue;
        FString Route;
        if (Owner->LoadPendingReceipt(Route, Pending.Body, Pending.Handle, Group))
        {
            Pending.Owner = String(Object(View, TEXT("access")), TEXT("commandRecoveryScope"));
            Pending.Timeline = String(View, TEXT("saveTimeline"));
        }
    }
}

bool AOpenLegendPlayer::SendReceiptCommand(EOpenLegendReceiptGroup Group, TSharedPtr<FJsonObject> Command, const FString& Id)
{
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!View || !CanSendReceiptCommand(Group)) return false;
    const auto Access = Object(View, TEXT("access"));
    const FString Epoch = String(View, TEXT("commandEpoch"));
    if (Epoch.IsEmpty()) return false;
    if (Group == EOpenLegendReceiptGroup::Stop && !Object(Command, TEXT("execution"))
        && String(Command, TEXT("lethalReviewId")).IsEmpty())
    {
        const bool bHasExpectedWork = !String(Command, TEXT("expectedWork")).IsEmpty()
            || !String(Command, TEXT("expectedActionId")).IsEmpty();
        // The walk-only Stop has no ordinary action reference. Its ordered input
        // is what gives the server permission to retire an unconfirmed walk.
        if (!Steering.StampMovementIntent(*Command) && !bHasExpectedWork) return false;
    }
    auto& Pending = CommandReceipt(Group);
    Pending = {};
    Pending.Body = MakeShared<FJsonObject>();
    Pending.Body->SetStringField(TEXT("commandId"), Id.IsEmpty() ? NewId() : Id);
    Pending.Body->SetStringField(TEXT("commandEpoch"), Epoch);
    Pending.Body->SetObjectField(TEXT("command"), MoveTemp(Command));
    Pending.Owner = String(Access, TEXT("commandRecoveryScope"));
    Pending.Timeline = String(View, TEXT("saveTimeline"));
    Pending.bBusy = true;
    Pending.bSubmitting = true;
    const auto Body = Pending.Body;
    if (!Owner->RetainPendingReceipt(TEXT("/api/command/receipt"), *Body, Pending.Handle, Group))
    {
        Pending = {};
        ShowOutcome(TEXT("Could not send the request. Try again."));
        return false;
    }
    if (Owner->Send(TEXT("/api/command"), Body, [Weak = TWeakObjectPtr(this), Body, Group](int32 Status, FObject Result)
    {
        if (auto* Self = Weak.Get(); Self && Self->CommandReceipt(Group).Body == Body)
            Self->FinishReceiptCommand(Group, Status, Result, false);
    }))
    {
#if UE_BUILD_DEVELOPMENT
        if (PointerCheck) ++PointerCheck->Commands;
#endif
        if (Group == EOpenLegendReceiptGroup::Stop)
        {
            ClearWalkMarker();
            Owner->WithdrawWalkReply();
        }
        return true;
    }
    UOpenLegendSession::ClearPendingReceipt(Pending.Handle);
    Pending = {};
    ShowOutcome(TEXT("Could not send the request. Try again."));
    return false;
}

void AOpenLegendPlayer::SuspendReceiptChecks()
{
    GetWorldTimerManager().ClearTimer(ReceiptTimer);
    ++ReceiptReadGeneration;
    bReceiptReadPending = false;
}

void AOpenLegendPlayer::DeferReceiptCheck(FReceiptRetry& Retry)
{
    Retry.Due = FPlatformTime::Seconds() + Retry.Delay;
    Retry.Delay = FMath::Min(30.f, Retry.Delay * 2.f);
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::ScheduleReceiptCheck()
{
    GetWorldTimerManager().ClearTimer(ReceiptTimer);
    const auto View = Session() ? Session()->GetView() : nullptr;
    if (!View || bReceiptReadPending) return;
    double Due = TNumericLimits<double>::Max();
    if (Receipt && !bSending && NeedsRequestReceipt() && !ReceiptRetry.bSuspended && ReceiptOwnerMatches(View)) Due = ReceiptRetry.Due;
    for (const auto* Pending : {&StopReceipt, &TradeReceipt, &TradeEndingReceipt, &JournalReceipt})
        if (Pending->Body && !Pending->bBusy && !Pending->Retry.bSuspended && ReceiptOwnerMatches(*Pending, View)) Due = FMath::Min(Due, Pending->Retry.Due);
    if (Due == TNumericLimits<double>::Max()) return;
    GetWorldTimerManager().SetTimer(ReceiptTimer, this, &AOpenLegendPlayer::ReconcileReceipts,
        static_cast<float>(FMath::Max(.01, Due - FPlatformTime::Seconds())), false);
}

void AOpenLegendPlayer::ReconcileReceipts()
{
    if (!Session() || !Session()->GetView() || bReceiptReadPending) return;
    const double Now = FPlatformTime::Seconds();
    if (Receipt && !bSending && NeedsRequestReceipt() && !ReceiptRetry.bSuspended && ReceiptRetry.Due <= Now
        && ReceiptOwnerMatches(Session()->GetView()))
    {
        ReconcileReceipt();
        return;
    }
    for (const auto Group : {EOpenLegendReceiptGroup::Stop, EOpenLegendReceiptGroup::Trade,
        EOpenLegendReceiptGroup::TradeEnding, EOpenLegendReceiptGroup::Journal})
    {
        if (CanCheckReceipt(Group) && CommandReceipt(Group).Retry.Due <= Now)
        {
            CheckReceipt(Group);
            return;
        }
    }
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::CheckReceipt(EOpenLegendReceiptGroup Group)
{
    if (!CanCheckReceipt(Group) || bReceiptReadPending) return;
    auto& Pending = CommandReceipt(Group);
    if (Pending.Handle.IsExpired())
    {
        UOpenLegendSession::ClearPendingReceipt(Pending.Handle);
        Pending = {};
        ShowOutcome(TEXT("The result could not be confirmed. Your game may already reflect it."));
        ScheduleReceiptCheck();
        return;
    }
    const uint64 Read = ++ReceiptReadGeneration;
    bReceiptReadPending = true;
    Pending.bBusy = Session()->Send(TEXT("/api/command/receipt"), Pending.Body,
        [Weak = TWeakObjectPtr(this), Body = Pending.Body, Group, Read](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->ReceiptReadGeneration == Read)
            {
                Self->bReceiptReadPending = false;
                if (Self->CommandReceipt(Group).Body == Body) Self->FinishReceiptCommand(Group, Status, Result, true);
                Self->ScheduleReceiptCheck();
            }
        });
    if (!Pending.bBusy)
    {
        bReceiptReadPending = false;
        DeferReceiptCheck(Pending.Retry);
    }
}

void AOpenLegendPlayer::FinishReceiptCommand(EOpenLegendReceiptGroup Group, int32 Status, const FObject& Result, bool bLookup)
{
    auto& Pending = CommandReceipt(Group);
    Pending.bBusy = false;
    Pending.bSubmitting = false;
    if (!ReceiptOwnerMatches(Pending, Session() ? Session()->GetView() : nullptr)) return;
    const bool bCurrent = !bLookup || (Status == 200 && SameWireText(String(Result, TEXT("scope")), SelectionScope));
    const FString State = String(Result, TEXT("status"));
    const FString Code = String(Result, TEXT("code"));
    if (Status == 401 || Status == 403 || (bLookup && bCurrent && State == TEXT("unavailable")))
    {
        Pending.Retry.bSuspended = true;
        ShowOutcome(TEXT("This result is unavailable with your current access."));
        ScheduleReceiptCheck();
        return;
    }
    if (bLookup && bCurrent && State == TEXT("expired"))
    {
        UOpenLegendSession::ClearPendingReceipt(Pending.Handle);
        Pending = {};
        ShowOutcome(TEXT("The result could not be confirmed. Your game may already reflect it."));
        ScheduleReceiptCheck();
        return;
    }
    const FObject Resolved = bLookup ? Object(Result, TEXT("result")) : Result;
    if (!bCurrent || Status == 0 || Status >= 500 || !Resolved
        || (bLookup ? State != TEXT("resolved") : Code == TEXT("unconfirmed") || Code == TEXT("expired") || Code == TEXT("idempotency-conflict")))
    {
        ShowOutcome(TEXT("The result is not confirmed yet. It will update automatically when available."));
        DeferReceiptCheck(Pending.Retry);
        return;
    }
    if (Group != EOpenLegendReceiptGroup::Stop && Bool(Resolved, TEXT("ok"))
        && (!bLookup || String(Result, TEXT("saveStatus")) != TEXT("saved")))
    {
        ShowOutcome(TEXT("Accepted. Waiting for the save."));
        DeferReceiptCheck(Pending.Retry);
        return;
    }
    const FString Summary = String(Resolved, TEXT("message"));
    ShowOutcome(Summary.IsEmpty() ? TEXT("The request finished.") : Summary);
    const auto JournalCommand = Group == EOpenLegendReceiptGroup::Journal ? Object(Pending.Body, TEXT("command")) : nullptr;
    if (Group == EOpenLegendReceiptGroup::Stop && Attack)
        Attack->AcceptCommandResult(Pending.Body, Status, Resolved);
    UOpenLegendSession::ClearPendingReceipt(Pending.Handle);
    Pending = {};
    if (JournalCommand && ReadingPanel && ReadingPanel.Get() != &SNullWidget::NullWidget.Get())
        ReportOpenLegendJournalWrite(*ReadingPanel, JournalCommand, Bool(Resolved, TEXT("ok")));
    ScheduleReceiptCheck();
}

void AOpenLegendPlayer::SuspendSpeechDraft()
{
    if (!Composer || !bComposerOpen || ComposerOwner.IsEmpty()) return;
    SaveComposerDraft();
    if (auto Draft = CaptureComposerDraft())
        SuspendedSpeechDraft = FSuspendedSpeechDraft{ComposerOwner, DraftTarget, MoveTemp(Draft), ComposerMode};
}

void AOpenLegendPlayer::RestoreSpeechDraft()
{
    if (!SuspendedSpeechDraft) return;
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
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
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
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!View || !CanSubmitCommand() || ExpireReceipt() || Receipt) return;
    const FString Id = NewId();
    Request->SetStringField(TEXT("requestId"), Id);
    Receipt = MakeShared<FJsonObject>();
    ReceiptRoute = TEXT("/api/chat/receipt");
    Receipt->SetStringField(TEXT("requestId"), Id);
    Receipt->SetStringField(TEXT("timeline"), String(View, TEXT("saveTimeline")));
    if (bSubmitDraft)
    {
        ReplyWords = String(Request, TEXT("text"));
        FailedReplyId.Reset();
        FailedReplyMessage.Reset();
    }
    SubmitRetainedRequest(View, Route, MoveTemp(Request), bSubmitDraft);
}

bool AOpenLegendPlayer::CanRetryConversation() const
{
    const auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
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

bool AOpenLegendPlayer::NeedsRequestReceipt() const
{
    // Let the first optional snapshot arrive. A failed snapshot cannot strand
    // an acknowledged job behind a display read, so use its exact receipt.
    return !bReplyJobVisible && (PendingJob.IsEmpty() || ReplyJobsReadState == TEXT("ready")
        || ReplyJobsReadState == TEXT("unavailable"));
}

bool AOpenLegendPlayer::ShowsReplyHistory() const
{
    return bComposerOpen && ComposerMode == EComposerMode::Speak && bReplyHistoryOpen;
}

void AOpenLegendPlayer::ReadActiveReplies(bool bMore)
{
    auto* Owner = Session();
    if (!Owner || !Owner->GetView() || !ShowsReplyHistory()
        || bActiveRepliesLoading || (bMore && !ActiveReplyNext)) return;
    FString Route = TEXT("/api/ai/jobs?active=1");
    if (bMore)
        Route += TEXT("&beforeCreatedAt=") + FString::Printf(TEXT("%.0f"), NumberOr(ActiveReplyNext, TEXT("createdAt"), 0))
            + TEXT("&beforeId=") + FGenericPlatformHttp::UrlEncode(String(ActiveReplyNext, TEXT("id")));
    const uint64 Request = ++ActiveReplyRequest;
    const FString Scope = SelectionScope;
    bActiveRepliesDirty = false;
    ActiveReplyNotice = FText::FromString(TEXT("Loading active replies…"));
    bActiveRepliesLoading = Owner->Read(Route, [Weak = TWeakObjectPtr(this), Request, Scope, bMore](int32 Status, FObject Result)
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
            Self->ActiveReplyNotice = FText::FromString(TEXT("Active replies could not be read. Try refreshing."));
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
    });
    if (!bActiveRepliesLoading) ActiveReplyNotice = FText::FromString(TEXT("Active replies could not be read. Try refreshing."));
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
    ReplyJobsRequest = PendingJob;
    if (ReadState != TEXT("ready") || !Jobs || Jobs->Type != EJson::Array)
    {
        RecentReplyStatus = View ? FText::FromString(ReadState == TEXT("unavailable")
            ? TEXT("Reply status is unavailable right now.") : TEXT("Loading reply status…")) : FText::GetEmpty();
        bReplyJobVisible = false;
        ScheduleReceiptCheck();
        return;
    }
    FString Recent;
    bReplyJobVisible = false;
    for (const auto& Entry : Array(Ai, TEXT("jobs")))
    {
        const auto Job = Record(Entry);
        if (String(Job, TEXT("kind")) == TEXT("chat"))
        {
            FString Message = String(Job, TEXT("message"));
            const FString Status = String(Job, TEXT("status"));
            if (Message.IsEmpty()) Message = Status == TEXT("completed") ? TEXT("Reply completed.")
                : Status == TEXT("failed") ? TEXT("The reply could not finish.")
                : Status == TEXT("cancelled") ? TEXT("Reply cancelled.")
                : Status == TEXT("stale") ? TEXT("The reply ended because the situation changed.")
                : TEXT("Waiting for a reply…");
            if (!Recent.IsEmpty()) Recent += TEXT("\n");
            Recent += Message;
        }
        // Only an acknowledged ID belongs to this draft and its Cancel/Retry controls.
        if (!PendingJob.IsEmpty() && ReceiptOwnerMatches(View) && SameWireText(String(Job, TEXT("id")), PendingJob))
        {
            bReplyJobVisible = true;
            FinishReply(String(Job, TEXT("status")), String(Job, TEXT("message")));
        }
    }
    RecentReplyStatus = FText::FromString(Recent);
    if (bJobsChanged && ShowsReplyHistory() && !bOnLaterActiveReplyPage)
    {
        // A visible first page follows the scoped stream. Keep later pages in
        // place while the player is reading and coalesce an overlapping refresh.
        if (bActiveRepliesLoading) bActiveRepliesDirty = true;
        else ReadActiveReplies();
    }
    // Stream status avoids polling active visible jobs. An evicted job needs its exact receipt.
    if (Receipt && !PendingJob.IsEmpty()) ScheduleReceiptCheck();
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

bool AOpenLegendPlayer::SubmitRetainedRequest(const FObject& View, const TCHAR* Route, TSharedPtr<FJsonObject> Body,
    bool bSubmitDraft)
{
    const auto Access = Object(View, TEXT("access"));
    ReceiptOwner = String(Access, TEXT("commandRecoveryScope"));
    ReceiptTimeline = String(View, TEXT("saveTimeline"));
    ReceiptRetry = {};
    bReplyJobVisible = false;
    if (!Session()->RetainPendingReceipt(ReceiptRoute, *Receipt, ReceiptHandle))
    {
        FinishReceipt(true);
        ShowOutcome(TEXT("Could not send the request. Try again."));
        return false;
    }
    if (bSubmitDraft) RememberSubmittedDraft();
    return SendRetainedRequest(Route, MoveTemp(Body));
}

bool AOpenLegendPlayer::SendRetainedRequest(const TCHAR* Route, TSharedPtr<FJsonObject> Body)
{
    auto* Owner = Session();
    bSending = Owner && Owner->Send(Route, MoveTemp(Body),
        [Weak = TWeakObjectPtr(this), Original = Receipt](int32 Status, FObject Result)
        {
            if (auto* Self = Weak.Get(); Self && Self->Receipt == Original) Self->FinishRequest(Status, Result);
        });
    if (bSending)
    {
#if UE_BUILD_DEVELOPMENT
        if (PointerCheck) ++PointerCheck->Commands;
#endif
        Outcome.Reset();
        const bool bWalk = String(Object(Receipt, TEXT("command")), TEXT("type")) == TEXT("move");
        PendingNoticeAt = bWalk ? 0 : FPlatformTime::Seconds() + 0.5;
        return true;
    }
    FinishReceipt(true);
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
    return !Outcome.IsEmpty() && (bPickingBuildSite || Receipt || StopReceipt.Body || TradeReceipt.Body || TradeEndingReceipt.Body || JournalReceipt.Body
        || FPlatformTime::Seconds() < OutcomeUntil);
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
    FinishReceipt(true);
    ShowOutcome(TEXT("The original result could not be confirmed. Your game may already reflect it."));
    return true;
}

void AOpenLegendPlayer::FinishReceipt(bool bAbandonCommand)
{
    if (bAbandonCommand && ReceiptRoute == TEXT("/api/command/receipt"))
    {
        if (Attack) Attack->AbandonCommandResult(Receipt);
        FinishBuildRequest(Receipt, false, TEXT("Check this site again before starting work."));
    }
    UOpenLegendSession::ClearPendingReceipt(ReceiptHandle);
    SettleSubmittedDraft(false);
    ReceiptHandle = {};
    Receipt.Reset();
    bSending = false;
    PendingJob.Reset();
    bReplyJobVisible = false;
    ReceiptRetry = {};
    ScheduleReceiptCheck();
    if (FailedReplyId.IsEmpty()) ReplyWords.Reset();
}

void AOpenLegendPlayer::FinishRequest(int32 Status, const FObject& Result)
{
    bSending = false;
    const FObject Original = ReceiptRoute == TEXT("/api/command/receipt") ? Receipt : nullptr;
    const FString Message = String(Result, TEXT("message"));
    if (Status == 0 || Status >= 500 || !Result)
    {
        ShowOutcome(TEXT("The result is not confirmed yet. It will update automatically when available."));
        if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
        DeferReceiptCheck(ReceiptRetry);
        return;
    }
    const FString State = String(Result, TEXT("status"));
    const FString Code = String(Result, TEXT("code"));
    if (State == TEXT("unknown") || Code == TEXT("unconfirmed")
        || Code == TEXT("expired") || Code == TEXT("idempotency-conflict"))
    {
        ShowOutcome(Message.IsEmpty() ? TEXT("The result is not confirmed yet. It will update automatically when available.") : Message);
        if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
        DeferReceiptCheck(ReceiptRetry);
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
        ShowOutcome(Message.IsEmpty() ? (bAccepted ? TEXT("Request accepted.") : TEXT("Request refused.")) : Message);
    }
    SettleSubmittedDraft(bAccepted);
    if (JobStatus == TEXT("queued") || JobStatus == TEXT("judging") || JobStatus == TEXT("generating"))
    {
        // The final stream update can arrive before this HTTP response.
        ReplyJobs.Reset();
        if (const auto* Owner = Session()) ApplyReplyJobs(Owner->GetView());
        if (Receipt && NeedsRequestReceipt()) DeferReceiptCheck(ReceiptRetry);
        return;
    }
    if (!PendingJob.IsEmpty() && FinishReply(JobStatus, Message)) return;
    FinishReceipt();
    if (Attack && Original) Attack->AcceptCommandResult(Original, Status, Result);
    FinishBuildRequest(Original, bAccepted, Message);
}

void AOpenLegendPlayer::ReconcileReceipt()
{
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!Receipt || bSending || bReceiptReadPending || !NeedsRequestReceipt() || !ReceiptOwnerMatches(View) || ExpireReceipt()) return;
    const uint64 Read = ++ReceiptReadGeneration;
    bReceiptReadPending = true;
    bSending = Owner->Send(ReceiptRoute, Receipt, [Weak = TWeakObjectPtr(this), Lookup = Receipt, Read](int32 Status, FObject Result)
    {
        auto* Self = Weak.Get();
        if (!Self || Self->ReceiptReadGeneration != Read) return;
        Self->bReceiptReadPending = false;
        // The ordered stream may already have resolved this exact request.
        if (Self->Receipt != Lookup) { Self->ScheduleReceiptCheck(); return; }
        Self->bSending = false;
        const FString State = String(Result, TEXT("status"));
        const bool bCurrent = Status == 200 && SameWireText(String(Result, TEXT("scope")), Self->SelectionScope);
        if (bCurrent && State == TEXT("resolved"))
        {
            if (const auto Original = Object(Result, TEXT("result")))
            {
                Self->FinishRequest(Status, Original);
                Self->ScheduleReceiptCheck();
                return;
            }
        }
        if (bCurrent && State == TEXT("expired"))
        {
            Self->FinishReceipt(true);
            Self->ShowOutcome(TEXT("The result could not be confirmed. Your game may already reflect it."));
        }
        else if (Status == 401 || Status == 403 || (bCurrent && State == TEXT("unavailable")))
        {
            Self->ReceiptRetry.bSuspended = true;
            Self->ShowOutcome(TEXT("This result is unavailable with your current access."));
            Self->ScheduleReceiptCheck();
        }
        else
        {
            Self->ShowOutcome(TEXT("The result is not confirmed yet. It will update automatically when available."));
            Self->DeferReceiptCheck(Self->ReceiptRetry);
        }
    });
    if (!bSending)
    {
        bReceiptReadPending = false;
        DeferReceiptCheck(ReceiptRetry);
    }
}

void AOpenLegendPlayer::CancelConversation()
{
    auto* Owner = Session();
    if (!Owner || !Owner->GetView()) return;
    if (PendingJob.IsEmpty())
    {
        ShowOutcome(Receipt && ReceiptRoute == TEXT("/api/chat/receipt")
            ? TEXT("Waiting for the game to confirm the reply before cancelling.")
            : TEXT("There is no pending reply to cancel."));
        return;
    }
    auto Request = MakeShared<FJsonObject>();
    Request->SetStringField(TEXT("jobId"), PendingJob);
    const bool bStarted = Owner->Send(TEXT("/api/ai/cancel"), Request,
        [Weak = TWeakObjectPtr(this), Job = PendingJob](int32, FObject Result)
    {
        if (auto* Self = Weak.Get(); Self && Self->PendingJob.Equals(Job, ESearchCase::CaseSensitive))
        {
            FString Notice = String(Result, TEXT("message"));
            if (Notice.IsEmpty()) Notice = TEXT("Cancellation is not confirmed yet. The reply status will update automatically.");
            Self->ShowOutcome(MoveTemp(Notice));
        }
    });
    if (!bStarted) ShowOutcome(TEXT("Could not request cancellation. Try again."));
}

FText AOpenLegendPlayer::HudLine() const
{
    const auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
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
    auto* Owner = Session();
    const auto View = Owner ? Owner->GetView() : nullptr;
    if (!View || MenuPage != EOpenLegendMenuPage::Game || !Bool(Object(View, TEXT("access")), TEXT("canPauseWorld"))) return;
    auto Request = MakeShared<FJsonObject>();
    Request->SetBoolField(TEXT("paused"), !Bool(Object(View, TEXT("clock")), TEXT("paused")));
    ReleaseInput();
    Owner->Send(TEXT("/api/control"), Request, [Weak = TWeakObjectPtr(this)](int32, FObject Result)
    {
        if (auto* Self = Weak.Get())
            Self->ShowOutcome(Bool(Result, TEXT("ok")) ? FString() : String(Result, TEXT("message")));
    });
}
