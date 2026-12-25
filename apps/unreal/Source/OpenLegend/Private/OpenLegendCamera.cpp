#include "OpenLegendPlayer.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendMenuStyle.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Framework/Application/SlateApplication.h"
#include "OpenLegendPreferences.h"
#include "TimerManager.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

void AOpenLegendPlayer::UpdateCameraOwner(const FObject& View)
{
    const auto PlayerView=Object(View,TEXT("player"));
    const auto World=String(View,TEXT("worldId")), Save=String(View,TEXT("saveTimeline")), Body=String(PlayerView,TEXT("id"));
    const double Life=NumberOr(PlayerView,TEXT("life"),-1);
    const FString Private=String(Object(View,TEXT("access")),TEXT("privateDraftScope"));
    const auto GazeYaw=[&]{return ToSceneYaw(NumberOr(Object(View,TEXT("vision")),TEXT("heading"),NumberOr(PlayerView,TEXT("heading"),0)));};
    if (!bLookReady || !SameWireText(CameraPrivateOwner,Private) || !SameWireText(CameraWorld,World) || !SameWireText(CameraTimeline,Save)
        || !SameWireText(CameraBody,Body) || CameraLife!=Life)
    {
        SaveCameraPreferences();
        CameraWorld=World; CameraTimeline=Save; CameraBody=Body; CameraLife=Life; CameraPrivateOwner=Private;
        bLookReady=false;
        bFollowing=true; bRotationLocked=false; Zoom=5.5;
        LookYaw=GazeYaw();
        // Start with the browser's established projection and angle.
        // RestoreCameraPreferences applies any explicit camera choice afterward.
        SelectCamera(ECamera::Elevated);
        CenterCamera();
        RestoreCameraPreferences();
        bLookReady=true;
    }
}

void AOpenLegendPlayer::CenterCamera()
{
    const auto View=Session() ? Session()->GetView() : nullptr;
    FVector Foot;
    if (Point(Object(Object(View,TEXT("player")),TEXT("position")),Foot)) CameraFocus=ToScene(Foot);
}

void AOpenLegendPlayer::ToggleCameraAngleLock()
{
    bRotationLocked=!bRotationLocked;
    QueueCameraSave();
}

void AOpenLegendPlayer::PanCamera(const FVector2D& Delta)
{
    if (Delta.IsNearlyZero()) return;
    int32 Width,Height;
    GetViewportSize(Width,Height);
    if (Height<=0) return;
    if (bFollowing) CenterCamera();
    bFollowing=false;
    const double WorldPerPixel=200.*Zoom/Height;
    const double PitchFactor=FMath::Max(.12,FMath::Abs(FMath::Sin(FMath::DegreesToRadians(LookPitch))));
    const auto Forward=FRotator(0,LookYaw,0).Vector(), Right=FRotator(0,LookYaw+90,0).Vector();
    CameraFocus+=WorldPerPixel*(Forward*Delta.Y/PitchFactor-Right*Delta.X);
    if (!OrbitCursor) QueueCameraSave();
}

void AOpenLegendPlayer::ZoomCamera(double Steps)
{
    // Preserve the reference's supported 4–15 metre half-height range.
    Zoom=FMath::Clamp(Zoom+Steps,4.,15.);
    QueueCameraSave();
}

double AOpenLegendPlayer::ClampCameraPitch(double Pitch) const
{
    // The orthographic eye sits far behind a ground pivot. A positive
    // pitch would place it underground, even when switching from shoulder.
    const double Highest = ViewAngle == ECamera::Shoulder && !bOrthographic ? 9. : -4.;
    return FMath::Clamp(Pitch, -75., Highest);
}

void AOpenLegendPlayer::OrbitCamera(double DeltaYaw, double DeltaPitch)
{
    if (bRotationLocked) return;
    LookYaw=FRotator::NormalizeAxis(LookYaw+DeltaYaw);
    LookPitch=ClampCameraPitch(LookPitch+DeltaPitch);
    if (!OrbitCursor) QueueCameraSave();
}

void AOpenLegendPlayer::ToggleProjection()
{
    bOrthographic=!bOrthographic;
    LookPitch=ClampCameraPitch(LookPitch);
    if (ViewCamera) ViewCamera->GetCameraComponent()->SetProjectionMode(bOrthographic ?
        ECameraProjectionMode::Orthographic : ECameraProjectionMode::Perspective);
    LastCameraTrace.Reset();
    QueueCameraSave();
}

bool AOpenLegendPlayer::CameraShortcut(const FKey& Key)
{
    const auto Mods=FSlateApplication::Get().GetModifierKeys();
    if (Key==EKeys::F10 && Mods.IsShiftDown())
    {
        FVector2D Pixel,Screen;
        if (ReadPickCursor(Pixel,Screen)) OpenContextAtCursor(Pixel,Screen);
        return true;
    }
    if (Mods.IsAltDown() || Mods.IsControlDown() || Mods.IsCommandDown()) return false;
    if (Key==EKeys::MouseScrollUp || Key==EKeys::MouseScrollDown)
    {
        if (Mods.IsShiftDown()) OrbitCamera(0,Key==EKeys::MouseScrollUp ? 3. : -3.);
        else ZoomCamera(Key==EKeys::MouseScrollUp ? -.65 : .65);
        return true;
    }
    if (Key==EKeys::Home) { CenterCamera(); return true; }
    const int32 X=Key==EKeys::Right ? 1 : Key==EKeys::Left ? -1 : 0;
    const int32 Y=Key==EKeys::Down ? 1 : Key==EKeys::Up ? -1 : 0;
    if (!X && !Y) return false;
    if (Mods.IsShiftDown()) PanCamera(FVector2D(-48*X,-48*Y));
    else OrbitCamera(22.5*X,-6.9*Y);
    return true;
}

TSharedRef<SWidget> AOpenLegendPlayer::BuildCameraTools()
{
    const auto& Style=FMenuStyle::Get();
    auto Basic=SNew(SWrapBox).UseAllottedSize(true);
    TSharedRef<SWrapBox> Tools=Basic;
    auto Add=[&](TAttribute<FText> Name,TFunction<void()> Action){
        Tools->AddSlot().Padding(2)[SNew(SButton).ButtonStyle(&Style.Button).TextStyle(&Style.Label).Text(Name)
            .OnClicked_Lambda([Action]{Action();return FReply::Handled();})];
    };
    const auto Words=[](const TCHAR* Label){return FText::FromString(Label);};
    Add(Words(TEXT("Zoom in")),[this]{ZoomCamera(-.65);});
    Add(Words(TEXT("Zoom out")),[this]{ZoomCamera(.65);});
    Add(Words(TEXT("Recenter")),[this]{CenterCamera();});
    Add(TAttribute<FText>::CreateLambda([this]{return FText::FromString(bFollowing ? TEXT("Stop following") : TEXT("Follow character"));}),
        [this]{bFollowing=!bFollowing; if (bFollowing) CenterCamera(); QueueCameraSave();});
    Tools=SNew(SWrapBox).UseAllottedSize(true);
    Add(TAttribute<FText>::CreateLambda([this]{return FText::FromString(bOrthographic ? TEXT("Use perspective") : TEXT("Use orthographic"));}),
        [this]{ToggleProjection();});
    Add(TAttribute<FText>::CreateLambda([this]{return FText::FromString(bRotationLocked ? TEXT("Unlock camera angle") : TEXT("Lock camera angle"));}),
        [this]{ToggleCameraAngleLock();});
    Add(Words(TEXT("Rotate left")),[this]{OrbitCamera(-22.5,0);});
    Add(Words(TEXT("Rotate right")),[this]{OrbitCamera(22.5,0);});
    Add(Words(TEXT("Tilt up")),[this]{OrbitCamera(0,6.9);});
    Add(Words(TEXT("Tilt down")),[this]{OrbitCamera(0,-6.9);});
    return SNew(SVerticalBox)
        + SVerticalBox::Slot().AutoHeight()[Basic]
        + SVerticalBox::Slot().AutoHeight()[SAssignNew(CameraDisclosure,SButton).ButtonStyle(&Style.Button)
            .TextStyle(&Style.Label).Text(FText::FromString(TEXT("More camera controls"))).OnClicked_Lambda([this]{
                bExtraCamera=!bExtraCamera; return FReply::Handled();
            })]
        + SVerticalBox::Slot().AutoHeight()[SNew(SBox).Visibility_Lambda([this]{return bExtraCamera ? EVisibility::Visible : EVisibility::Collapsed;})[Tools]];
}

void AOpenLegendPlayer::QueueCameraSave()
{
    if (!bLookReady || !GetWorld()) return;
    if (!bCameraPreferencesDirty)
        for (const auto* Key : {TEXT("Camera.View"), TEXT("Camera.Zoom"), TEXT("Camera.Pitch"), TEXT("Camera.Yaw"),
            TEXT("Camera.RotationLock"), TEXT("Camera.Orthographic"), TEXT("Camera.Follow")})
            OpenLegendPreferences::KeepCurrentDuringLoad(Key);
    bCameraPreferencesDirty = true;
    GetWorldTimerManager().SetTimer(CameraSaveTimer, this, &AOpenLegendPlayer::SaveCameraPreferences, .5f, false);
}

void AOpenLegendPlayer::SaveCameraPreferences()
{
    if (!bCameraPreferencesDirty) return;
    bCameraPreferencesDirty = false;
    // Snapshot once after the gesture settles. The common owner coalesces background file work.
    OpenLegendPreferences::SetNumber(TEXT("Camera.View"), int32(ViewAngle));
    OpenLegendPreferences::SetNumber(TEXT("Camera.Zoom"), Zoom);
    OpenLegendPreferences::SetNumber(TEXT("Camera.Pitch"), LookPitch);
    OpenLegendPreferences::SetNumber(TEXT("Camera.Yaw"), LookYaw);
    OpenLegendPreferences::SetBoolean(TEXT("Camera.RotationLock"), bRotationLocked);
    OpenLegendPreferences::SetBoolean(TEXT("Camera.Orthographic"), bOrthographic);
    OpenLegendPreferences::SetBoolean(TEXT("Camera.Follow"), bFollowing);
}

void AOpenLegendPlayer::RestoreCameraPreferences()
{
    const double Mode = OpenLegendPreferences::Number(TEXT("Camera.View"), int32(ViewAngle));
    if (Mode >= 0 && Mode <= int32(ECamera::Shoulder) && Mode == FMath::FloorToDouble(Mode)) ViewAngle = ECamera(int32(Mode));
    Zoom = FMath::Clamp(OpenLegendPreferences::Number(TEXT("Camera.Zoom"), Zoom), 4., 15.);
    LookYaw = FMath::Clamp(OpenLegendPreferences::Number(TEXT("Camera.Yaw"), LookYaw), -180., 180.);
    bRotationLocked = OpenLegendPreferences::Boolean(TEXT("Camera.RotationLock"), bRotationLocked);
    bOrthographic = OpenLegendPreferences::Boolean(TEXT("Camera.Orthographic"), bOrthographic);
    LookPitch = ClampCameraPitch(OpenLegendPreferences::Number(TEXT("Camera.Pitch"), LookPitch));
    bFollowing = OpenLegendPreferences::Boolean(TEXT("Camera.Follow"), bFollowing);
    if (ViewCamera)
    {
        ViewCamera->GetCameraComponent()->SetFieldOfView(ViewAngle == ECamera::Elevated ? 45 : 70);
        ViewCamera->GetCameraComponent()->SetProjectionMode(bOrthographic ?
            ECameraProjectionMode::Orthographic : ECameraProjectionMode::Perspective);
    }
    LastCameraTrace.Reset();
}
