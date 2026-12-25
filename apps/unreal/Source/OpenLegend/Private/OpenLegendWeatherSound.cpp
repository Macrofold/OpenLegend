// Copyright Open Legend contributors
#include "OpenLegendWeatherSound.h"

#include "Components/AudioComponent.h"
#include "HAL/PlatformTime.h"
#include "Misc/ScopeLock.h"
#include "OpenLegendLightning.h"
#include "OpenLegendSettings.h"
#include "OpenLegendWeather.h"
#include "OpenLegendWeatherSynth.h"
#include "Sound/SoundGenerator.h"
#include "Sound/SoundWave.h"

using OpenLegendWeatherSynth::FSynth;

namespace
{
    // Long enough for every tail to end, short enough that a quiet world costs nothing.
    constexpr double QuietSeconds = 3.;
    constexpr float DeepSnowCentimetres = 12.f; // Swallows sound as well as any depth above it.

    class FWeatherGenerator final : public ISoundGenerator
    {
    public:
        explicit FWeatherGenerator(TSharedRef<FSynth, ESPMode::ThreadSafe> InSynth) : Synth(MoveTemp(InSynth)) {}
        virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override
        {
            Synth->Render(OutAudio, NumSamples / 2);
            return NumSamples;
        }
        virtual int32 GetNumChannels() const override { return 2; }

    private:
        TSharedRef<FSynth, ESPMode::ThreadSafe> Synth;
    };

    // -1 on the left of the view, 1 on its right.
    float SideOf(const FVector2D& Toward, double GazeYaw)
    {
        double Sine, Cosine;
        FMath::SinCos(&Sine, &Cosine, FMath::DegreesToRadians(GazeYaw));
        return float(Toward.GetSafeNormal() | FVector2D(-Sine, Cosine));
    }
}

UOpenLegendWeatherSound::UOpenLegendWeatherSound(const FObjectInitializer& Initializer) : Super(Initializer)
{
    NumChannels = 2;
    bAllowSpatialization = false;
}

bool UOpenLegendWeatherSound::Init(int32& SampleRate)
{
    auto Fresh = MakeShared<FSynth, ESPMode::ThreadSafe>(float(SampleRate), FPlatformTime::Cycles());
    FScopeLock Lock(&VoiceGuard);
    Voice = MoveTemp(Fresh);
    return true;
}

ISoundGeneratorPtr UOpenLegendWeatherSound::CreateSoundGenerator(const FSoundGeneratorInitParams& Params)
{
    FScopeLock Lock(&VoiceGuard);
    if (!Voice) return nullptr;
    return MakeShared<FWeatherGenerator, ESPMode::ThreadSafe>(Voice.ToSharedRef());
}

bool UOpenLegendWeatherSound::Begin()
{
    if (IsActive()) return true;
    // Without a sound device every start fails. Ask again only now and then.
    const double Now = FPlatformTime::Seconds();
    if (Now < RetryAt) return false;
    RetryAt = Now + 1.;
    Start();
    if (!IsActive()) return false;
    // Generated sound is cut dead when stopped, with a click, unless it asks for a fade.
    if (auto* Wave = Cast<USoundWave>(GetAudioComponent()->Sound)) Wave->bRequiresStopFade = true;
    return true;
}

void UOpenLegendWeatherSound::Silence()
{
    Coming.Reset();
    Stop();
    FScopeLock Lock(&VoiceGuard);
    Voice.Reset();
}

void UOpenLegendWeatherSound::Thunder(const FOpenLegendThunder& Flash)
{
    Coming.Add({Flash.DelaySeconds, Flash.Metres, Flash.Power, Flash.BearingDegrees});
}

void UOpenLegendWeatherSound::Warn(const FVector& Foot, float Share)
{
    WarningFoot = Foot;
    Warning = .35f + .65f * FMath::Clamp(Share, 0.f, 1.f);
}

void UOpenLegendWeatherSound::Show(const FOpenLegendWeatherFrame& Frame)
{
    // The motion clock starts again when the player leaves a world. Its thunder stays there.
    if (Frame.Motion < Moved) Silence();
    Moved = Frame.Motion;

    const FOpenLegendAir& Air = Frame.Air;
    const double Yaw = Frame.Gaze.Yaw;
    OpenLegendWeatherSynth::FAir Heard;
    Heard.Rain = Air.Rain;
    Heard.Snow = Air.Snow;
    Heard.SnowCover = FMath::Min(1.f, Air.SnowCentimetres / DeepSnowCentimetres);
    Heard.Dripping = Air.GroundWet * FMath::Clamp(Air.Celsius, 0.f, 1.f);
    Heard.Wetness = Air.GroundWet;
    Heard.Wind = Air.WindMetres * (1.f + .5f * Air.Gust * Frame.Gusting);
    Heard.WindSide = SideOf(-Frame.WindToward, Yaw);
    Heard.Roofed = Frame.Roofed;
    Heard.Volume = OpenLegendWeatherVolume();
    Heard.bHeld = Frame.GameRate <= 0.;
    if (Warning > 0.f)
    {
        const FVector Toward = WarningFoot - Frame.Eye;
        Heard.Crackle = Warning / (1.f + FMath::Square(float(Toward.Size()) / 3500.f));
        Heard.CrackleSide = SideOf(FVector2D(Toward), Yaw);
        Warning = 0.f;
    }

    for (int32 Index = Coming.Num() - 1; Index >= 0; --Index)
    {
        FComing& Next = Coming[Index];
        Next.Seconds -= Frame.Seconds;
        if (Next.Seconds > 0.) continue;
        if (Heard.Volume > 0.f && Begin())
        {
            const double Bearing = FMath::DegreesToRadians(Yaw - Next.BearingDegrees);
            Voice->Strike({Next.Metres, Next.Power, float(FMath::Sin(Bearing)), uint32(FMath::Rand())});
        }
        Coming.RemoveAtSwap(Index);
    }

    const bool bSounding = Heard.Volume > 0.f && !Heard.bHeld && (Heard.Rain > .003f || Heard.Crackle > .001f
        || Heard.Wind > OpenLegendWeatherSynth::StillAir || Heard.Dripping > OpenLegendWeatherSynth::DryGround);
    const double Now = FPlatformTime::Seconds();
    if (bSounding) Begin();
    if (bSounding || (Voice && Voice->Rolling())) HeardAt = Now;
    if (!IsActive()) return;
    Voice->Set(Heard);
    if (Now - HeardAt > QuietSeconds) Stop();
}
