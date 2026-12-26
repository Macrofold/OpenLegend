#include "OpenLegendShowcase.h"

#if !UE_BUILD_SHIPPING
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "HAL/PlatformFileManager.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendScene.h"
#include "OpenLegendSettings.h"
#include "RHI.h"
#include "RenderCore.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "UnrealClient.h"

namespace OpenLegend
{
namespace
{
double Percentile(TArray<double> Sorted, double Fraction)
{
    if (Sorted.IsEmpty()) return 0.0;
    Sorted.Sort();
    const int32 Idx = FMath::Clamp(FMath::FloorToInt(Fraction * double(Sorted.Num() - 1)), 0, Sorted.Num() - 1);
    return Sorted[Idx];
}

double MeanValue(const TArray<double>& Values)
{
    if (Values.IsEmpty()) return 0.0;
    double Sum = 0.0;
    for (double V : Values) Sum += V;
    return Sum / double(Values.Num());
}

void ApplyPresetSlots(const FString& Preset, TMap<FString, FString>& Wardrobe)
{
    Wardrobe.Reset();
    if (Preset.Equals(TEXT("briefs"), ESearchCase::IgnoreCase)
        || Preset.Equals(TEXT("unequipped"), ESearchCase::IgnoreCase))
    {
        return;
    }
    if (Preset.Equals(TEXT("wayfarer"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("g01_LinenTunic"));
        Wardrobe.Add(TEXT("Wardrobe_Vest"), TEXT("g02_ScoutVest"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("g03_Trousers"));
        Wardrobe.Add(TEXT("Wardrobe_Boots"), TEXT("g04_ScoutBoots"));
        Wardrobe.Add(TEXT("Wardrobe_Cloak"), TEXT("g05_HoodedCloak"));
    }
    else if (Preset.Equals(TEXT("wayfarer_nocloak"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("g01_LinenTunic"));
        Wardrobe.Add(TEXT("Wardrobe_Vest"), TEXT("g02_ScoutVest"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("g03_Trousers"));
        Wardrobe.Add(TEXT("Wardrobe_Boots"), TEXT("g04_ScoutBoots"));
    }
    else if (Preset.Equals(TEXT("archer"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("a01_Cuirass"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("a01_RangerLegs"));
        Wardrobe.Add(TEXT("Wardrobe_Boots"), TEXT("a01_RangerBoots"));
        Wardrobe.Add(TEXT("Wardrobe_Hands"), TEXT("a01_GlovesBracers"));
        Wardrobe.Add(TEXT("Wardrobe_Head"), TEXT("a01_HoodedCowl"));
    }
    else if (Preset.Equals(TEXT("fullplate"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("p01_ArmingDoubletMail"));
        Wardrobe.Add(TEXT("Wardrobe_Armor"), TEXT("p01_TorsoPlate"));
        Wardrobe.Add(TEXT("Wardrobe_MailSkirt"), TEXT("p01_MailSkirt"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("p01_LegPlateSabatons"));
        Wardrobe.Add(TEXT("Wardrobe_Hands"), TEXT("p01_Gauntlets30"));
        Wardrobe.Add(TEXT("Wardrobe_Head"), TEXT("p01_HelmClosed"));
    }
    else if (Preset.Equals(TEXT("fullplate_open"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("p01_ArmingDoubletMail"));
        Wardrobe.Add(TEXT("Wardrobe_Armor"), TEXT("p01_TorsoPlate"));
        Wardrobe.Add(TEXT("Wardrobe_MailSkirt"), TEXT("p01_MailSkirt"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("p01_LegPlateSabatons"));
        Wardrobe.Add(TEXT("Wardrobe_Hands"), TEXT("p01_Gauntlets30"));
        Wardrobe.Add(TEXT("Wardrobe_Head"), TEXT("p01_HelmOpen"));
    }
    else if (Preset.Equals(TEXT("crosskit"), ESearchCase::IgnoreCase))
    {
        Wardrobe.Add(TEXT("Wardrobe_Torso"), TEXT("g01_LinenTunic"));
        Wardrobe.Add(TEXT("Wardrobe_Armor"), TEXT("p01_TorsoPlate"));
        Wardrobe.Add(TEXT("Wardrobe_Legs"), TEXT("a01_RangerLegs"));
        Wardrobe.Add(TEXT("Wardrobe_Boots"), TEXT("a01_RangerBoots"));
        Wardrobe.Add(TEXT("Wardrobe_Hands"), TEXT("a01_GlovesBracers"));
        Wardrobe.Add(TEXT("Wardrobe_Cloak"), TEXT("g05_HoodedCloak"));
    }
}
}

FOpenLegendShowcase::FOpenLegendShowcase() = default;
FOpenLegendShowcase::~FOpenLegendShowcase() { Shutdown(); }

void FOpenLegendShowcase::Initialize(AOpenLegendScene* InScene, ACameraActor* InCamera, APlayerController* InPlayer,
    TFunction<void()> InDismissIntroduction)
{
    Shutdown();
    Scene = InScene;
    CameraActor = InCamera;
    Player = InPlayer;
    DismissIntroFn = MoveTemp(InDismissIntroduction);
    RegisterConsoleCommands();
    LoadScriptFromCommandLine();
}

void FOpenLegendShowcase::Shutdown()
{
    UnregisterConsoleCommands();
    bCameraOverrideActive = false;
    bScriptActive = false;
    WaitUntilTime = 0.0;
    ScreenshotSettleFrames = 0;
    Scene.Reset();
    CameraActor.Reset();
    Player.Reset();
    DismissIntroFn = {};
}

void FOpenLegendShowcase::RegisterConsoleCommands()
{
    auto& Console = IConsoleManager::Get();
    auto AddCmd = [this, &Console](const TCHAR* Name, const TCHAR* Help, FConsoleCommandWithArgsDelegate Delegate)
    {
        if (IConsoleObject* Cmd = Console.RegisterConsoleCommand(Name, Help, MoveTemp(Delegate), ECVF_Default))
            ConsoleCommands.Add(Cmd);
    };

    AddCmd(TEXT("ol.wardrobe"), TEXT("Switch player Mutable outfit: wayfarer|archer|fullplate|fullplate_open|briefs|crosskit|default"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            if (Args.IsEmpty()) return;
            ApplyWardrobePreset(Args[0], nullptr);
        }));

    AddCmd(TEXT("ol.shape"), TEXT("Set player Mutable shape: ol.shape <muscle 0..1> <fullness 0..1> [statureM] [showHair 0|1]"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            if (Args.Num() < 2) return;
            const float Muscle = FCString::Atof(*Args[0]);
            const float Fullness = FCString::Atof(*Args[1]);
            const float Stature = Args.Num() >= 3 ? FCString::Atof(*Args[2]) : 1.78f;
            const bool bHair = Args.Num() >= 4 ? (FCString::Atoi(*Args[3]) != 0) : true;
            ApplyShape(Muscle, Fullness, Stature, bHair);
        }));

    AddCmd(TEXT("ol.dye"), TEXT("Set player garment dye/wear/wetness: ol.dye <UndyedFlax|MossGreen|RussetWool|Charcoal> [wear 0..1] [wetness 0..1]"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            if (Args.IsEmpty()) return;
            const float Wear = Args.Num() >= 2 ? FCString::Atof(*Args[1]) : 0.15f;
            const float Wet = Args.Num() >= 3 ? FCString::Atof(*Args[2]) : 0.0f;
            ApplyDye(Args[0], Wear, Wet);
        }));

    AddCmd(TEXT("ol.tier"), TEXT("Switch graphics tier live: ol.tier <economy|high>"),
        FConsoleCommandWithArgsDelegate::CreateLambda([](const TArray<FString>& Args)
        {
            if (Args.IsEmpty()) return;
            SetOpenLegendGraphicsTier(Args[0].Equals(TEXT("high"), ESearchCase::IgnoreCase));
        }));

    AddCmd(TEXT("ol.gait"), TEXT("Override player gait: ol.gait <auto|idle|walk|run> [pausePhase 0..1]"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            auto* TargetScene = Scene.Get();
            if (!TargetScene || Args.IsEmpty()) return;
            const float PausePhase = Args.Num() >= 2 ? FCString::Atof(*Args[1]) : -1.f;
            if (Args[0].Equals(TEXT("auto"), ESearchCase::IgnoreCase))
                TargetScene->SetDevGaitOverride({}, -1.f);
            else if (Args[0].Equals(TEXT("walk"), ESearchCase::IgnoreCase))
                TargetScene->SetDevGaitOverride(EMotionGait::Walk, PausePhase);
            else if (Args[0].Equals(TEXT("run"), ESearchCase::IgnoreCase))
                TargetScene->SetDevGaitOverride(EMotionGait::Run, PausePhase);
            else
                TargetScene->SetDevGaitOverride(EMotionGait::Idle, PausePhase);
        }));

    AddCmd(TEXT("ol.timeofday"), TEXT("Override scene lighting hour: ol.timeofday <auto|0..24> [hearthLight 0|1]"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            auto* TargetScene = Scene.Get();
            if (!TargetScene || Args.IsEmpty()) return;
            if (Args[0].Equals(TEXT("auto"), ESearchCase::IgnoreCase))
                TargetScene->SetDevTimeOfDayOverride({}, false);
            else
                TargetScene->SetDevTimeOfDayOverride(FCString::Atod(*Args[0]), Args.Num() >= 2 && FCString::Atoi(*Args[1]) != 0);
        }));

    AddCmd(TEXT("ol.crowd"), TEXT("Spawn 0-3 extra local Mutable characters beside the player for profiling"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            if (auto* TargetScene = Scene.Get(); TargetScene && !Args.IsEmpty())
                TargetScene->SetDevCrowdCount(FCString::Atoi(*Args[0]));
        }));

    AddCmd(TEXT("ol.camera"), TEXT("Frame character camera: ol.camera <reset | yawDeg pitchDeg distCm [heightCm] [fov]>"),
        FConsoleCommandWithArgsDelegate::CreateLambda([this](const TArray<FString>& Args)
        {
            if (Args.IsEmpty() || Args[0].Equals(TEXT("reset"), ESearchCase::IgnoreCase))
            {
                bCameraOverrideActive = false;
                if (auto* Cam = CameraActor.Get()) Cam->GetCameraComponent()->SetFieldOfView(70.f);
                return;
            }
            if (Args.Num() < 3) return;
            CamYawDeg = FCString::Atod(*Args[0]);
            CamPitchDeg = FCString::Atod(*Args[1]);
            CamDistanceCm = FCString::Atod(*Args[2]);
            CamHeightCm = Args.Num() >= 4 ? FCString::Atod(*Args[3]) : 96.0;
            CamFovDeg = Args.Num() >= 5 ? FCString::Atof(*Args[4]) : 42.f;
            CamRightCm = 0.0;
            bCameraOverrideActive = true;
        }));
}

void FOpenLegendShowcase::UnregisterConsoleCommands()
{
    auto& Console = IConsoleManager::Get();
    for (IConsoleObject* Cmd : ConsoleCommands)
        if (Cmd) Console.UnregisterConsoleObject(Cmd, false);
    ConsoleCommands.Reset();
}

void FOpenLegendShowcase::LoadScriptFromCommandLine()
{
    FString ScriptPath;
    if (!FParse::Value(FCommandLine::Get(), TEXT("OpenLegendShowcaseScript="), ScriptPath) || ScriptPath.IsEmpty())
        return;
    ScriptPath = ScriptPath.TrimQuotes();
    FString Raw;
    if (!FFileHelper::LoadFileToString(Raw, *ScriptPath))
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendShowcase: could not read script %s"), *ScriptPath);
        return;
    }
    TSharedPtr<FJsonObject> Root;
    const auto Reader = TJsonReaderFactory<>::Create(Raw);
    if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
    {
        UE_LOG(LogTemp, Error, TEXT("OpenLegendShowcase: invalid JSON in %s"), *ScriptPath);
        return;
    }
    ScriptReceiptPath = String(Root, TEXT("receipt"));
    StartupTimeoutSec = FMath::Max(10.0, NumberOr(Root, TEXT("startupTimeoutSec"), 90.0));
    for (const auto& Entry : Array(Root, TEXT("steps")))
        if (const auto Obj = Record(Entry)) Steps.Add(Obj);
    if (!Steps.IsEmpty())
    {
        bScriptActive = true;
        StepIndex = 0;
        StepStartTime = FPlatformTime::Seconds();
        UE_LOG(LogTemp, Display, TEXT("OpenLegendShowcase: loaded %d steps from %s"), Steps.Num(), *ScriptPath);
    }
}

void FOpenLegendShowcase::ApplyWardrobePreset(const FString& PresetName, const FObject& SlotOverrides)
{
    auto* TargetScene = Scene.Get();
    if (!TargetScene) return;
    if (PresetName.Equals(TEXT("default"), ESearchCase::IgnoreCase))
    {
        TargetScene->SetDevMutableOverride({});
        return;
    }
    FMutableWardrobeState State = TargetScene->CurrentOwnMutableState().Get(FMutableWardrobeState{});
    if (!PresetName.IsEmpty())
        ApplyPresetSlots(PresetName, State.Wardrobe);
    if (SlotOverrides)
    {
        for (const auto& Pair : SlotOverrides->Values)
        {
            const FString SlotKey(Pair.Key);
            FString Opt;
            if (Pair.Value && Pair.Value->TryGetString(Opt))
            {
                if (Opt.IsEmpty() || Opt.Equals(TEXT("None"), ESearchCase::IgnoreCase))
                    State.Wardrobe.Remove(SlotKey);
                else
                    State.Wardrobe.Add(SlotKey, Opt);
            }
        }
    }
    TargetScene->SetDevMutableOverride(State);
}

void FOpenLegendShowcase::ApplyShape(float Muscle, float Fullness, float Stature, bool bShowHair)
{
    auto* TargetScene = Scene.Get();
    if (!TargetScene) return;
    FMutableWardrobeState State = TargetScene->CurrentOwnMutableState().Get(FMutableWardrobeState{});
    State.MuscleMass = FMath::Clamp(Muscle, 0.0f, 1.0f);
    State.Fullness = FMath::Clamp(Fullness, 0.0f, 1.0f);
    State.StatureMetres = FMath::Clamp(Stature, 1.4f, 2.2f);
    State.bShowHair = bShowHair;
    TargetScene->SetDevMutableOverride(State);
}

void FOpenLegendShowcase::ApplyDye(const FString& DyeName, float Wear, float Wetness)
{
    auto* TargetScene = Scene.Get();
    if (!TargetScene) return;
    FMutableWardrobeState State = TargetScene->CurrentOwnMutableState().Get(FMutableWardrobeState{});
    const auto& Reg = MutableCharacterRegistry();
    if (!DyeName.IsEmpty())
    {
        if (const FLinearColor* Found = Reg.DyePresets.Find(DyeName))
            State.PrimaryDyeTint = *Found;
    }
    State.WearAmount = FMath::Clamp(Wear, 0.0f, 1.0f);
    State.Wetness = FMath::Clamp(Wetness, 0.0f, 1.0f);
    TargetScene->SetDevMutableOverride(State);
}

void FOpenLegendShowcase::ApplyCameraOverride(ACameraActor* Camera) const
{
    auto* TargetScene = Scene.Get();
    if (!bCameraOverrideActive || !Camera || !TargetScene) return;
    const FVector Foot = TargetScene->OwnSceneFoot();
    const double BaseYaw = TargetScene->OwnSceneHeadingYaw();
    // CamYawDeg = 0 looks directly at the character's front face; 180 looks at their back.
    const double OrbitYaw = BaseYaw + CamYawDeg;
    const FVector Forward = FRotator(CamPitchDeg, OrbitYaw, 0.0).Vector();
    const FVector Right = FRotator(0.0, OrbitYaw + 90.0, 0.0).Vector();
    const FVector Pivot = Foot + FVector(0.0, 0.0, CamHeightCm) + Right * CamRightCm;
    const FVector CamLoc = Pivot + Forward * CamDistanceCm;
    const FRotator LookRot = (Pivot - CamLoc).Rotation();
    auto* Comp = Camera->GetCameraComponent();
    Comp->SetProjectionMode(ECameraProjectionMode::Perspective);
    Comp->SetFieldOfView(CamFovDeg);
    Camera->SetActorLocationAndRotation(CamLoc, LookRot);
}

void FOpenLegendShowcase::WriteReceiptAndQuit(const FString& ReceiptPath, bool bSuccess, const FString& ErrorMessage)
{
    bScriptFinished = true;
    bScriptActive = false;
    const FString Dest = ReceiptPath.IsEmpty() ? ScriptReceiptPath : ReceiptPath;
    if (!Dest.IsEmpty())
    {
        auto Out = MakeShared<FJsonObject>();
        Out->SetBoolField(TEXT("ok"), bSuccess);
        if (!ErrorMessage.IsEmpty()) Out->SetStringField(TEXT("error"), ErrorMessage);
        if (auto* TargetScene = Scene.Get())
            Out->SetNumberField(TEXT("activeMutableCharacters"), TargetScene->ActiveMutableCharacterCount());
        Out->SetArrayField(TEXT("screenshots"), CapturedShots);
        Out->SetArrayField(TEXT("benchmarks"), BenchmarkResults);
        FString Serialized;
        const auto Writer = TJsonWriterFactory<>::Create(&Serialized);
        FJsonSerializer::Serialize(Out, Writer);
        FFileHelper::SaveStringToFile(Serialized, *Dest);
    }
    UE_LOG(LogTemp, Display, TEXT("OpenLegendShowcase: finished ok=%d shots=%d benchmarks=%d"),
        bSuccess ? 1 : 0, CapturedShots.Num(), BenchmarkResults.Num());
    FPlatformMisc::RequestExit(false);
}

void FOpenLegendShowcase::Tick(float DeltaSeconds, UOpenLegendSession* Session, bool bHasPresentedWorld)
{
    if (!bScriptActive || bScriptFinished) return;
    auto* TargetScene = Scene.Get();
    if (!TargetScene) return;

    const double Now = FPlatformTime::Seconds();
    if (!bHasPresentedWorld)
    {
        if (Session && Session->CanSignIn() && !bAutoSignInIssued)
        {
            bAutoSignInIssued = true;
            Session->SignIn();
        }
        if (Now - StepStartTime > StartupTimeoutSec)
            WriteReceiptAndQuit(ScriptReceiptPath, false, TEXT("Timed out waiting for world presentation."));
        return;
    }

    if (bAwaitingScreenshot)
    {
        // Wait for the screenshot file to have nonzero bytes, then two extra frames for async write completion.
        const int64 Size = IFileManager::Get().FileSize(*PendingScreenshotPath);
        const bool bReady = !FScreenshotRequest::IsScreenshotRequested() && Size > 0;
        if (bReady && ScreenshotSettleFrames == 0)
            ScreenshotSettleFrames = 2;
        if (ScreenshotSettleFrames > 0)
        {
            if (--ScreenshotSettleFrames > 0) return;
        }
        else if (Now - StepStartTime <= 30.0)
        {
            return;
        }
        auto Entry = MakeShared<FJsonObject>();
        Entry->SetStringField(TEXT("path"), PendingScreenshotPath);
        Entry->SetBoolField(TEXT("exists"), IFileManager::Get().FileSize(*PendingScreenshotPath) > 0);
        CapturedShots.Add(MakeShared<FJsonValueObject>(Entry));
        bAwaitingScreenshot = false;
        ScreenshotSettleFrames = 0;
        ++StepIndex;
        StepStartTime = Now;
        return;
    }

    if (bBenchmarkActive)
    {
        BenchTotalMs.Add(double(DeltaSeconds) * 1000.0);
        BenchGameMs.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
        BenchRenderMs.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
        BenchGpuMs.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles()));
        if (BenchTotalMs.Num() >= BenchmarkTargetFrames)
        {
            FTextureMemoryStats MemStats;
            RHIGetTextureMemoryStats(MemStats);
            auto Entry = MakeShared<FJsonObject>();
            Entry->SetStringField(TEXT("label"), BenchmarkLabel);
            Entry->SetNumberField(TEXT("frames"), BenchTotalMs.Num());
            Entry->SetBoolField(TEXT("highLumenTier"), OpenLegendHighLumenTier());
            Entry->SetNumberField(TEXT("mutableCharacters"), TargetScene->ActiveMutableCharacterCount());
            Entry->SetNumberField(TEXT("frameTimeMeanMs"), MeanValue(BenchTotalMs));
            Entry->SetNumberField(TEXT("frameTimeP50Ms"), Percentile(BenchTotalMs, 0.50));
            Entry->SetNumberField(TEXT("frameTimeP95Ms"), Percentile(BenchTotalMs, 0.95));
            Entry->SetNumberField(TEXT("frameTimeP99Ms"), Percentile(BenchTotalMs, 0.99));
            Entry->SetNumberField(TEXT("gameThreadP50Ms"), Percentile(BenchGameMs, 0.50));
            Entry->SetNumberField(TEXT("renderThreadP50Ms"), Percentile(BenchRenderMs, 0.50));
            Entry->SetNumberField(TEXT("gpuFrameP50Ms"), Percentile(BenchGpuMs, 0.50));
            Entry->SetNumberField(TEXT("gpuFrameP95Ms"), Percentile(BenchGpuMs, 0.95));
            Entry->SetNumberField(TEXT("vramTextureTotalMb"), double(MemStats.StreamingMemorySize + MemStats.NonStreamingMemorySize) / (1024.0 * 1024.0));
            Entry->SetNumberField(TEXT("vramStreamingMb"), double(MemStats.StreamingMemorySize) / (1024.0 * 1024.0));
            Entry->SetNumberField(TEXT("vramNonStreamingMb"), double(MemStats.NonStreamingMemorySize) / (1024.0 * 1024.0));
            Entry->SetNumberField(TEXT("vramDedicatedMb"), double(MemStats.DedicatedVideoMemory) / (1024.0 * 1024.0));
            Entry->SetNumberField(TEXT("vramTotalGraphicsMb"), double(MemStats.TotalGraphicsMemory) / (1024.0 * 1024.0));
            BenchmarkResults.Add(MakeShared<FJsonValueObject>(Entry));
            bBenchmarkActive = false;
            ++StepIndex;
            StepStartTime = Now;
        }
        return;
    }

    if (WaitUntilTime > 0.0)
    {
        if (Now < WaitUntilTime) return;
        WaitUntilTime = 0.0;
    }

    if (WaitFramesRemaining > 0)
    {
        --WaitFramesRemaining;
        return;
    }

    while (StepIndex < Steps.Num())
    {
        const FObject& Step = Steps[StepIndex];
        const FString Op = String(Step, TEXT("op"));
        if (Op == TEXT("wait_mutable"))
        {
            const double Timeout = NumberOr(Step, TEXT("timeoutSec"), 20.0);
            if (TargetScene->AreAllMutableCharactersReady() || (Now - StepStartTime) >= Timeout)
            {
                ++StepIndex;
                StepStartTime = Now;
                continue;
            }
            return;
        }
        if (Op == TEXT("wait_frames"))
        {
            WaitFramesRemaining = FMath::Max(1, int32(NumberOr(Step, TEXT("frames"), 10)));
            ++StepIndex;
            StepStartTime = Now;
            return;
        }
        if (Op == TEXT("wait_seconds"))
        {
            const double Seconds = FMath::Max(0.0, NumberOr(Step, TEXT("seconds"), 0.0));
            ++StepIndex;
            StepStartTime = Now;
            if (Seconds > 0.0)
            {
                WaitUntilTime = Now + Seconds;
                return;
            }
            continue;
        }
        if (Op == TEXT("console"))
        {
            // Non-shipping local driver hook: run one or more newline-separated console commands.
            TArray<FString> Lines;
            String(Step, TEXT("command")).ParseIntoArrayLines(Lines, true);
            APlayerController* PC = Player.Get();
            for (FString Line : Lines)
            {
                Line.TrimStartAndEndInline();
                if (Line.IsEmpty()) continue;
                if (PC) PC->ConsoleCommand(Line, false);
                else if (GEngine) GEngine->Exec(TargetScene->GetWorld(), *Line);
            }
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("dismiss_intro"))
        {
            if (DismissIntroFn) DismissIntroFn();
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("wardrobe"))
        {
            ApplyWardrobePreset(String(Step, TEXT("preset")), Object(Step, TEXT("slots")));
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("shape"))
        {
            const auto Current = TargetScene->CurrentOwnMutableState().Get(FMutableWardrobeState{});
            const float Muscle = float(NumberOr(Step, TEXT("muscle"), Current.MuscleMass));
            const float Fullness = float(NumberOr(Step, TEXT("fullness"), Current.Fullness));
            const float Stature = float(NumberOr(Step, TEXT("stature"), Current.StatureMetres));
            bool bHair = Current.bShowHair;
            if (Step->HasField(TEXT("showHair"))) bHair = Bool(Step, TEXT("showHair"));
            ApplyShape(Muscle, Fullness, Stature, bHair);
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("dye"))
        {
            const auto Current = TargetScene->CurrentOwnMutableState().Get(FMutableWardrobeState{});
            ApplyDye(
                String(Step, TEXT("preset")),
                float(NumberOr(Step, TEXT("wear"), Current.WearAmount)),
                float(NumberOr(Step, TEXT("wetness"), Current.Wetness)));
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("tier"))
        {
            SetOpenLegendGraphicsTier(Bool(Step, TEXT("highLumen")));
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("timeofday"))
        {
            if (Bool(Step, TEXT("reset")))
                TargetScene->SetDevTimeOfDayOverride({}, false);
            else
                TargetScene->SetDevTimeOfDayOverride(
                    NumberOr(Step, TEXT("hour"), 13.0),
                    Bool(Step, TEXT("lightHearth")));
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("gait"))
        {
            const FString Mode = String(Step, TEXT("mode"));
            const float Phase = float(NumberOr(Step, TEXT("pauseAtPhase"), -1.0));
            if (Mode == TEXT("auto")) TargetScene->SetDevGaitOverride({}, -1.f);
            else if (Mode == TEXT("walk")) TargetScene->SetDevGaitOverride(EMotionGait::Walk, Phase);
            else if (Mode == TEXT("run")) TargetScene->SetDevGaitOverride(EMotionGait::Run, Phase);
            else TargetScene->SetDevGaitOverride(EMotionGait::Idle, Phase);
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("camera"))
        {
            if (Bool(Step, TEXT("reset")))
            {
                bCameraOverrideActive = false;
                if (auto* Cam = CameraActor.Get()) Cam->GetCameraComponent()->SetFieldOfView(70.f);
            }
            else
            {
                CamYawDeg = NumberOr(Step, TEXT("yawDeg"), 20.0);
                CamPitchDeg = NumberOr(Step, TEXT("pitchDeg"), -8.0);
                CamDistanceCm = NumberOr(Step, TEXT("distanceCm"), 230.0);
                CamHeightCm = NumberOr(Step, TEXT("heightCm"), 96.0);
                CamRightCm = NumberOr(Step, TEXT("offsetRightCm"), 0.0);
                CamFovDeg = float(NumberOr(Step, TEXT("fov"), 42.0));
                bCameraOverrideActive = true;
            }
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("crowd"))
        {
            TargetScene->SetDevCrowdCount(int32(NumberOr(Step, TEXT("count"), 0)));
            ++StepIndex;
            StepStartTime = Now;
            continue;
        }
        if (Op == TEXT("screenshot"))
        {
            PendingScreenshotPath = String(Step, TEXT("path"));
            const bool bShowUI = Bool(Step, TEXT("showUI"));
            IFileManager::Get().MakeDirectory(*FPaths::GetPath(PendingScreenshotPath), true);
            IFileManager::Get().Delete(*PendingScreenshotPath, false, true, true);
            FScreenshotRequest::RequestScreenshot(PendingScreenshotPath, bShowUI, false);
            bAwaitingScreenshot = true;
            StepStartTime = Now;
            return;
        }
        if (Op == TEXT("benchmark"))
        {
            BenchmarkLabel = String(Step, TEXT("label"));
            BenchmarkTargetFrames = FMath::Max(30, int32(NumberOr(Step, TEXT("frames"), 180)));
            BenchTotalMs.Reset(BenchmarkTargetFrames);
            BenchGameMs.Reset(BenchmarkTargetFrames);
            BenchRenderMs.Reset(BenchmarkTargetFrames);
            BenchGpuMs.Reset(BenchmarkTargetFrames);
            bBenchmarkActive = true;
            StepStartTime = Now;
            return;
        }
        if (Op == TEXT("quit"))
        {
            WriteReceiptAndQuit(String(Step, TEXT("receipt")), true);
            return;
        }
        ++StepIndex;
    }

    WriteReceiptAndQuit(ScriptReceiptPath, true);
}
}
#endif
