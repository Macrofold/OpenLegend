#pragma once

/*
 * Development-only in-world showcase, console-command, screenshot, and DX12
 * telemetry driver for UE 5.8 Mutable character & modular wardrobe verification.
 *
 * Strictly compiled out in Shipping builds (#if !UE_BUILD_SHIPPING).
 * Operates exclusively on local presentation inside the live woodland scene;
 * never modifies server authority, privacy, or disclosure contracts.
 */

#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING
#include "OpenLegendJson.h"
#include "OpenLegendMutableCharacter.h"

class ACameraActor;
class AOpenLegendScene;
class APlayerController;
class UOpenLegendSession;
class IConsoleObject;

namespace OpenLegend
{
class FOpenLegendShowcase
{
public:
    FOpenLegendShowcase();
    ~FOpenLegendShowcase();

    void Initialize(AOpenLegendScene* InScene, ACameraActor* InCamera, APlayerController* InPlayer = nullptr,
        TFunction<void()> InDismissIntroduction = {});
    void Shutdown();
    void Tick(float DeltaSeconds, UOpenLegendSession* Session, bool bHasPresentedWorld);

    bool HasCameraOverride() const { return bCameraOverrideActive; }
    void ApplyCameraOverride(ACameraActor* Camera) const;

private:
    void RegisterConsoleCommands();
    void UnregisterConsoleCommands();
    void LoadScriptFromCommandLine();
    void ApplyWardrobePreset(const FString& PresetName, const FObject& SlotOverrides);
    void ApplyShape(float Muscle, float Fullness, float Stature, bool bShowHair);
    void ApplyDye(const FString& DyeName, float Wear, float Wetness);
    void WriteReceiptAndQuit(const FString& ReceiptPath, bool bSuccess, const FString& ErrorMessage = {});

    TWeakObjectPtr<AOpenLegendScene> Scene;
    TWeakObjectPtr<ACameraActor> CameraActor;
    TWeakObjectPtr<APlayerController> Player;
    TFunction<void()> DismissIntroFn;
    TArray<IConsoleObject*> ConsoleCommands;

    bool bCameraOverrideActive = false;
    double CamYawDeg = 20.0;
    double CamPitchDeg = -8.0;
    double CamDistanceCm = 240.0;
    double CamHeightCm = 100.0;
    double CamRightCm = 0.0;
    float CamFovDeg = 42.0f;

    // Scripted automated verification state (-OpenLegendShowcaseScript=<json>).
    bool bScriptActive = false;
    bool bScriptFinished = false;
    bool bAutoSignInIssued = false;
    double StartupTimeoutSec = 90.0;
    FString ScriptReceiptPath;
    TArray<FObject> Steps;
    int32 StepIndex = 0;
    int32 WaitFramesRemaining = 0;
    double WaitUntilTime = 0.0;
    double StepStartTime = 0.0;
    bool bAwaitingScreenshot = false;
    int32 ScreenshotSettleFrames = 0;
    FString PendingScreenshotPath;

    bool bBenchmarkActive = false;
    FString BenchmarkLabel;
    int32 BenchmarkTargetFrames = 0;
    TArray<double> BenchTotalMs;
    TArray<double> BenchGameMs;
    TArray<double> BenchRenderMs;
    TArray<double> BenchGpuMs;
    TArray<TSharedPtr<FJsonValue>> BenchmarkResults;
    TArray<TSharedPtr<FJsonValue>> CapturedShots;
};
}
#endif
