// Copyright Open Legend contributors
#include "CoreMinimal.h"

#if UE_BUILD_DEVELOPMENT && !WITH_EDITOR && PLATFORM_MAC
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Framework/Application/SlateApplication.h"
#include "ImageUtils.h"
#include "Misc/DelayedAutoRegister.h"
#include "Misc/FileHelper.h"
#include "Null/NullApplication.h"
#include "Widgets/SWindow.h"

#import <AppKit/NSRunningApplication.h>
#include <sys/socket.h>
#include <unistd.h>

namespace OpenLegendPlaytest
{
// Only tools/playtest-mac.py's private, background-only copy may drive Slate.
// On Mac even a synthetic left release can ask AppKit to activate the process.
bool BackgroundOnly()
{
    return NSRunningApplication.currentApplication.activationPolicy == NSApplicationActivationPolicyProhibited;
}

bool Capture(const TSharedRef<SWindow>& Window, const FString& Path, bool bRaw)
{
    FIntVector Size;
    TArray<FColor> Pixels;
    if (!FSlateApplication::Get().TakeScreenshot(Window, Pixels, Size) || Pixels.IsEmpty()) return false;
    for (FColor& Pixel : Pixels) Pixel.A = 255;
    // The same isolated Slate readback can be streamed frame by frame
    // without blocking movement on a lossless PNG encode at UHD resolution.
    if (bRaw)
    {
        // A raw frame has no dimensions in its header. Reject a partial
        // readback or a crop before it can desynchronise the recording.
        const auto View = Window->GetSizeInScreen();
        if (Size.X != int32(View.X) || Size.Y != int32(View.Y) ||
            int64(Pixels.Num()) != int64(Size.X) * Size.Y) return false;
        const TArrayView64<const uint8> Bytes(reinterpret_cast<const uint8*>(Pixels.GetData()),
            int64(Pixels.Num()) * sizeof(FColor));
        return FFileHelper::SaveArrayToFile(Bytes, *(Path + TEXT(".bgra")));
    }
    TArray64<uint8> Png;
    FImageUtils::PNGCompressImageArray(Size.X, Size.Y, Pixels, Png);
    return !Png.IsEmpty() && FFileHelper::SaveArrayToFile(Png, *(Path + TEXT(".png")));
}

bool Dispatch(FSlateApplication& Slate, const TSharedRef<SWindow>& Window, const FString& Line)
{
    FString Op, Value;
    if (!Line.Split(TEXT(" "), &Op, &Value)) return false;
    if (Op == TEXT("focus"))
    {
        // Exercise the game's activation listener through virtual Slate only.
        // Never activate a native window or application.
        if (Value != TEXT("off") && Value != TEXT("on")) return false;
        return Slate.OnApplicationActivationChanged(Value == TEXT("on"));
    }
    const FModifierKeysState Mods;
    if (Op == TEXT("text"))
    {
        for (const TCHAR Character : Value)
            Slate.ProcessKeyCharEvent(FCharacterEvent(Character, Mods, 0, false));
        return true;
    }

    if (Op == TEXT("move"))
    {
        FString X, Y;
        if (!Value.Split(TEXT(" "), &X, &Y) || X.IsEmpty() || Y.IsEmpty()) return false;
        // A numeric prefix or a point on the far edge must not turn into a click.
        const auto Size = Window->GetSizeInScreen();
        TCHAR* End;
        const int64 PixelX = FCString::Strtoi64(*X, &End, 10);
        if (*End || PixelX < 0 || PixelX >= Size.X) return false;
        const int64 PixelY = FCString::Strtoi64(*Y, &End, 10);
        if (*End || PixelY < 0 || PixelY >= Size.Y) return false;
        const auto Point = Window->GetPositionInScreen() + FVector2f(float(PixelX), float(PixelY));
        Slate.GetPlatformApplication()->Cursor->SetPosition(Point.X, Point.Y);
        Slate.OnMouseMove();
        return true;
    }
    if (Op == TEXT("scroll"))
    {
        float Delta;
        if (!Value.IsNumeric() || !LexTryParseString(Delta, *Value) || !FMath::IsFinite(Delta)) return false;
        Slate.OnMouseWheel(Delta);
        return true;
    }

    const bool bDown = Op == TEXT("down");
    const bool bDouble = Op == TEXT("double");
    if (!bDown && !bDouble && Op != TEXT("up")) return false;
    const FKey Key{FName(*Value, FNAME_Find)};
    // The null application reports no modifiers. A simulated Shift+wheel would zoom instead of orbit.
    if (!Key.IsValid() || Key.IsModifierKey()) return false;
    if (Key.IsMouseButton())
    {
        // Use Slate's platform entry points so pressed-button state is updated
        // before the pointer event snapshots it (capture, dragging and release).
        EMouseButtons::Type Button;
        if (Key == EKeys::LeftMouseButton) Button = EMouseButtons::Left;
        else if (Key == EKeys::RightMouseButton) Button = EMouseButtons::Right;
        else if (Key == EKeys::MiddleMouseButton) Button = EMouseButtons::Middle;
        else if (Key == EKeys::ThumbMouseButton) Button = EMouseButtons::Thumb01;
        else if (Key == EKeys::ThumbMouseButton2) Button = EMouseButtons::Thumb02;
        else return false;
        if (bDouble) Slate.OnMouseDoubleClick(Window->GetNativeWindow(), Button);
        else if (bDown) Slate.OnMouseDown(Window->GetNativeWindow(), Button);
        else Slate.OnMouseUp(Button);
    }
    else
    {
        if (bDouble) return false;
        const FKeyEvent Event(Key, Mods, 0, false, 0, 0);
        if (bDown) Slate.ProcessKeyDownEvent(Event);
        else Slate.ProcessKeyUpEvent(Event);
    }
    return true;
}

static FDelayedAutoRegisterHelper Install(EDelayedRegisterRunPhase::PreRHIInit, []
{
    const TCHAR* Args = FCommandLine::Get();
    int32 Socket;
    if (!FParse::Value(Args, TEXT("OpenLegendPlaytest="), Socket)) return;
    FString Origin, Profile;
    if (!BackgroundOnly() || !FSlateApplication::IsInitialized() || !FSlateApplication::Get().IsRenderingOffScreen()
        || !FParse::Param(Args, TEXT("MetalOffscreenOnly")) || !FParse::Param(Args, TEXT("UseInProcessClipboard"))
        || !FParse::Value(Args, TEXT("OpenLegendOrigin="), Origin) || !Origin.StartsWith(TEXT("http://127.0.0.1:"))
        || !FParse::Value(Args, TEXT("UserDir="), Profile) || Profile.IsEmpty())
    {
        FPlatformMisc::RequestExit(true);
        return;
    }

    // Mac's -RenderOffScreen creates a generic window but leaves the real input
    // application attached. Detach its event handler AND replace Slate's cursor.
    auto& Slate = FSlateApplication::Get();
    const auto Native = Slate.GetPlatformApplication();
    const TSharedRef<GenericApplication> Virtual = MakeShareable(FNullApplication::CreateNullApplication());
    Virtual->Cursor->SetPosition(0, 0);
    Slate.SetPlatformApplication(Virtual);
    Slate.OverridePlatformApplication(Virtual);
    const FString Frame = Profile / TEXT("frame");

    // Keep the native Mac application alive for the engine's platform globals.
    // Only this launch polls an inherited socket. Each packet is one input frame.
    const FDelegateHandle Tick = FCoreDelegates::OnEndFrame.AddLambda([Socket, Native, Virtual, Frame, bReady = false]() mutable
    {
        if (IsEngineExitRequested() || !GEngine || !GEngine->GameViewport) return;
        // Mac still queues global events. Release them via its detached, no-op handler.
        Native->ProcessDeferredEvents(0.f);
        const auto Window = GEngine->GameViewport->GetWindow();
        if (!Window || !Window->GetNativeWindow()) return;
        auto& App = FSlateApplication::Get();
        if (getppid() == 1 || App.GetPlatformApplication() != Virtual || !App.IsUsingPlatformCursorForCursorUser()
            || Window->GetNativeWindow()->GetOSWindowHandle() || !Window->IsRegularWindow())
        {
            FPlatformMisc::RequestExit(false);
            return;
        }
        if (!bReady)
        {
            const auto Size = Window->GetSizeInScreen();
            const FString Ready = FString::Printf(TEXT("ready %d %d %d"), getpid(), int32(Size.X), int32(Size.Y));
            send(Socket, TCHAR_TO_UTF8(*Ready), Ready.Len(), MSG_DONTWAIT);
            bReady = true;
            return;
        }
        char Buffer[2048];
        const ssize_t Count = recv(Socket, Buffer, sizeof(Buffer), MSG_DONTWAIT);
        if (Count < 0 && errno == EAGAIN) return;
        if (Count <= 0 || Count >= ssize_t(sizeof(Buffer)) || !BackgroundOnly())
        {
            FPlatformMisc::RequestExit(false);
            return;
        }
        Buffer[Count] = 0;
        const FString Line(UTF8_TO_TCHAR(Buffer));
        if (Line == TEXT("quit")) FPlatformMisc::RequestExit(false);
        const bool bRaw = Line == TEXT("raw");
        const bool Ok = Line == TEXT("quit") || ((bRaw || Line == TEXT("frame"))
            ? Capture(Window.ToSharedRef(), Frame, bRaw) : Dispatch(App, Window.ToSharedRef(), Line));
        if (send(Socket, Ok ? "ok" : "no", 2, MSG_DONTWAIT) != 2) FPlatformMisc::RequestExit(false);
    });
    // Both applications own engine resources. Release the delegate's references
    // during Slate shutdown, before the process tears down platform services.
    Slate.OnPreShutdown().AddLambda([Tick] { FCoreDelegates::OnEndFrame.Remove(Tick); });
});
}
#endif
