#include "OpenLegendPlayer.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendMenuStyle.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/ConfigCacheIni.h"
#include "TimerManager.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SWrapBox.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

using namespace OpenLegend;

void AOpenLegendPlayer::UpdateCameraOwner(const FObject& View)
{
    const auto Player=Object(View,TEXT("player"));
    const auto World=String(View,TEXT("worldId")), Save=String(View,TEXT("saveTimeline")), Body=String(Player,TEXT("id"));
    const double Life=NumberOr(Player,TEXT("life"),-1);
    const FString Private=String(Object(View,TEXT("access")),TEXT("privateDraftScope"));
    const auto GazeYaw=[&]{return ToSceneYaw(NumberOr(Object(View,TEXT("vision")),TEXT("heading"),NumberOr(Player,TEXT("heading"),0)));};
    if (!bLookReady || !SameWireText(CameraPrivateOwner,Private) || !SameWireText(CameraWorld,World) || !SameWireText(CameraTimeline,Save)
        || !SameWireText(CameraBody,Body) || CameraLife!=Life)
    {
        CameraWorld=World; CameraTimeline=Save; CameraBody=Body; CameraLife=Life; CameraPrivateOwner=Private;
        bLookReady=false;
        bFollowing=true; bRotationLocked=false; bPerspectiveLocked=false; Zoom=5.5;
        LookYaw=GazeYaw();
        // Start with the browser's established projection and angle.
        // RestoreCameraPreferences applies any explicit camera choice afterward.
        SelectCamera(ECamera::Elevated);
        CenterCamera();
        RestoreCameraPreferences();
        bLookReady=true;
    }
    // Only the controlled player's admitted gaze affects the lock. Retain the
    // current camera when the same player temporarily loses the connection.
    if (bPerspectiveLocked)
        LookYaw=GazeYaw();
}

void AOpenLegendPlayer::CenterCamera()
{
    const auto View=Session() ? Session()->GetView() : nullptr;
    FVector Foot;
    if (Point(Object(Object(View,TEXT("player")),TEXT("position")),Foot)) CameraFocus=ToScene(Foot);
}

void AOpenLegendPlayer::TogglePerspectiveLock()
{
    bPerspectiveLocked=!bPerspectiveLocked;
    bFollowing=true;
    bRotationLocked=false;
    CenterCamera();
    if (bPerspectiveLocked && Session() && Session()->GetView()) UpdateCameraOwner(Session()->GetView());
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
    bPerspectiveLocked=false;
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

void AOpenLegendPlayer::OrbitCamera(double DeltaYaw, double DeltaPitch)
{
    if (!bPerspectiveLocked && !bRotationLocked)
        LookYaw=FRotator::NormalizeAxis(LookYaw+DeltaYaw);
    else if (DeltaYaw!=0)
        ShowOutcome(bPerspectiveLocked ? TEXT("Unlock perspective to turn the camera.") : TEXT("Unlock rotation to turn the camera."));
    LookPitch=FMath::Clamp(LookPitch+DeltaPitch,-75.,-4.);
    if (!OrbitCursor) QueueCameraSave();
}

void AOpenLegendPlayer::ToggleProjection()
{
    bOrthographic=!bOrthographic;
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
        [this]{bFollowing=!bFollowing; if (bFollowing) CenterCamera(); else bPerspectiveLocked=false; QueueCameraSave();});
    Tools=SNew(SWrapBox).UseAllottedSize(true);
    Add(TAttribute<FText>::CreateLambda([this]{return FText::FromString(bOrthographic ? TEXT("Use perspective") : TEXT("Use orthographic"));}),
        [this]{ToggleProjection();});
    Add(TAttribute<FText>::CreateLambda([this]{return FText::FromString(bRotationLocked ? TEXT("Unlock rotation") : TEXT("Lock rotation"));}),
        [this]{bRotationLocked=!bRotationLocked; bPerspectiveLocked=false; QueueCameraSave();});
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

void AOpenLegendPlayer::RestoreMenuFocus(EOpenLegendMenuPage Previous,EOpenLegendMenuPage Current)
{
    auto& Slate=FSlateApplication::Get();
    if (Previous==EOpenLegendMenuPage::Closed && Current!=Previous) MenuOpener=Slate.GetKeyboardFocusedWidget();
    if (Current!=EOpenLegendMenuPage::Controls) bExtraCamera=false;
    if (Current!=EOpenLegendMenuPage::Closed) return;
    const auto Opener=MenuOpener.Pin();
    MenuOpener.Reset();
    if (Opener && Opener->GetVisibility().IsVisible() && Opener->SupportsKeyboardFocus()) Slate.SetKeyboardFocus(Opener);
    else Slate.SetAllUserFocusToGameViewport();
}

void AOpenLegendPlayer::QueueCameraSave()
{
    if (!bLookReady || !GetWorld()) return;
    bCameraPreferencesDirty=true;
    GetWorldTimerManager().SetTimer(CameraSaveTimer,this,&AOpenLegendPlayer::SaveCameraPreferences,.5f,false);
}

namespace { constexpr const TCHAR* CameraSection=TEXT("OpenLegend.Camera"); }

void AOpenLegendPlayer::SaveCameraPreferences()
{
    if (!bCameraPreferencesDirty) return;
    bCameraPreferencesDirty=false;
    GConfig->SetInt(CameraSection,TEXT("View"),int32(ViewAngle),GGameUserSettingsIni);
    GConfig->SetDouble(CameraSection,TEXT("Zoom"),Zoom,GGameUserSettingsIni);
    GConfig->SetDouble(CameraSection,TEXT("Pitch"),LookPitch,GGameUserSettingsIni);
    GConfig->SetDouble(CameraSection,TEXT("Yaw"),LookYaw,GGameUserSettingsIni);
    GConfig->SetBool(CameraSection,TEXT("FollowCharacterGaze"),bPerspectiveLocked,GGameUserSettingsIni);
    GConfig->SetBool(CameraSection,TEXT("RotationLock"),bRotationLocked,GGameUserSettingsIni);
    GConfig->SetBool(CameraSection,TEXT("Orthographic"),bOrthographic,GGameUserSettingsIni);
    GConfig->SetBool(CameraSection,TEXT("Follow"),bFollowing,GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}

void AOpenLegendPlayer::RestoreCameraPreferences()
{
    int32 Mode;
    if (GConfig->GetInt(CameraSection,TEXT("View"),Mode,GGameUserSettingsIni) && Mode>=0 && Mode<=int32(ECamera::Shoulder)) SelectCamera(ECamera(Mode));
    const auto Number=[&](const TCHAR* Name,double& Value,double Min,double Max){
        double Saved;
        if (GConfig->GetDouble(CameraSection,Name,Saved,GGameUserSettingsIni) && FMath::IsFinite(Saved)) Value=FMath::Clamp(Saved,Min,Max);
    };
    Number(TEXT("Zoom"),Zoom,4,15); Number(TEXT("Pitch"),LookPitch,-75,-4); Number(TEXT("Yaw"),LookYaw,-180,180);
    GConfig->GetBool(CameraSection,TEXT("FollowCharacterGaze"),bPerspectiveLocked,GGameUserSettingsIni);
    GConfig->GetBool(CameraSection,TEXT("RotationLock"),bRotationLocked,GGameUserSettingsIni);
    GConfig->GetBool(CameraSection,TEXT("Orthographic"),bOrthographic,GGameUserSettingsIni);
    GConfig->GetBool(CameraSection,TEXT("Follow"),bFollowing,GGameUserSettingsIni);
    if (bPerspectiveLocked) {bRotationLocked=false; bFollowing=true;}
    if (ViewCamera) ViewCamera->GetCameraComponent()->SetProjectionMode(bOrthographic ?
        ECameraProjectionMode::Orthographic : ECameraProjectionMode::Perspective);
}
