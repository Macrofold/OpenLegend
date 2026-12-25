#include "OpenLegendPlayer.h"

#if UE_BUILD_DEVELOPMENT
#include "Algo/AnyOf.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "OpenLegendActions.h"
#include "Slate/SceneViewport.h"
#include "TimerManager.h"

using namespace OpenLegend;

// F8 is active only with -OpenLegendVerifyContextGestures. An operator must first
// right-click a real subject, see its populated menu, then dismiss it. A drag
// uses the same game viewport receiver as the platform, without any OS events.
void AOpenLegendPlayer::VerifyLastContextDrag()
{
    const auto Valid=[this]{return PointerCheck && PointerCheck->bDisplayed && CanUseWorldControls() && Steering.CanControl()
        && SameWireText(PointerCheck->Scope,SelectionScope) && SameWireText(PointerCheck->Timeline,SelectedTimeline);};
    FSelectionHit Now;
    bool Self=false;
    if (!Valid() || bRotationLocked || Algo::AnyOf(bKeys) || !Direction.IsNearlyZero() || !PickContextAtCursor(PointerCheck->Pixel,Now,Self)
        || Self!=PointerCheck->bSelf || !SameWireText(Now.Contact,PointerCheck->Hit.Contact)
        || !SameWireText(Now.Surface,PointerCheck->Hit.Surface) || !SameWireText(Now.Scenery,PointerCheck->Hit.Scenery))
    {
        UE_LOG(LogOpenLegendPointer,Warning,TEXT("Gesture check did not run. Unlock camera rotation, stand still, open a subject's menu with a right click, then dismiss it."));
        return;
    }
    auto* Viewport=GetWorld()->GetGameViewport()->GetGameViewport();
    if (!Viewport) return;
    const auto Geometry=Viewport->GetCachedGeometry();
    const FVector2D Start=PointerCheck->Screen;
    const FVector2D Local=Geometry.AbsoluteToLocal(Start), Size=Geometry.GetLocalSize();
    const FVector2D End=Start+FVector2D(Local.X<Size.X*.5 ? 64 : -64,Local.Y<Size.Y*.5 ? 34 : -34);
    const TSet<FKey> Held{EKeys::RightMouseButton}, Empty;
    const auto Mouse=[](FVector2D At,FVector2D Before,const TSet<FKey>& Buttons,FKey Key)
    {
        return FPointerEvent(0,At,Before,Buttons,Key,0,FModifierKeysState());
    };
    const auto Menus=PointerCheck->Menus, Commands=PointerCheck->Commands;
    const double Yaw=LookYaw, Pitch=LookPitch;
    FVector Before;
    if (!Point(Object(Object(Session()->GetView(),TEXT("player")),TEXT("position")),Before)) return;
    Viewport->OnMouseButtonDown(Geometry,Mouse(Start,Start,Held,EKeys::RightMouseButton));
    Viewport->OnMouseMove(Geometry,Mouse(End,Start,Held,EKeys::Invalid));
    Viewport->OnMouseButtonUp(Geometry,Mouse(End,End,Empty,EKeys::RightMouseButton));
    // Restore the game viewport's cached pointer to the operator's actual pointer.
    Viewport->OnMouseMove(Geometry,Mouse(Start,End,Empty,EKeys::Invalid));
    const double Turn=FRotator::NormalizeAxis(LookYaw-Yaw), Tilt=LookPitch-Pitch;
    FTimerHandle Handle;
    GetWorldTimerManager().SetTimer(Handle,FTimerDelegate::CreateWeakLambda(this,[this,Before,Turn,Tilt,Menus,Commands,Valid]{
        FVector After;
        const bool Current=Valid() && Point(Object(Object(Session()->GetView(),TEXT("player")),TEXT("position")),After);
        const bool Still=Current && Before.Equals(After,.00001);
        const bool NoMenu=!ContextPopup.IsValid() && PointerCheck->Menus==Menus;
        const bool NoCommand=PointerCheck->Commands==Commands;
        const bool ClickOnly=PointerCheck->bClickOnlyOpenedMenu;
        const bool Passed=ClickOnly && Current && Still && NoMenu && NoCommand && !FMath::IsNearlyZero(Turn) && !OrbitCursor;
        UE_LOG(LogOpenLegendPointer,Display,TEXT("Context gesture %s: quick menu displayed; quick camera and commands unchanged %s; same target; drag yaw %.2f pitch %.2f; new menu %s; gameplay request %s; server position unchanged %s"),
            Passed ? TEXT("PASS") : TEXT("FAIL"),ClickOnly ? TEXT("yes") : TEXT("no"),Turn,Tilt,NoMenu ? TEXT("no") : TEXT("yes"),
            NoCommand ? TEXT("no") : TEXT("yes"),Still ? TEXT("yes") : TEXT("no"));
    }),.65f,false);
}
#endif
