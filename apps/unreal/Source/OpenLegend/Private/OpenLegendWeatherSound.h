// Copyright Open Legend contributors
//
// Plays the weather. OpenLegendWeatherSynth.h makes every sample; this component decides what
// it should be told, when thunder arrives, and when to stop making sound at all.
//
// - One stereo source, not placed in the scene. Weather is all around, and the synthesizer
//   already turns its left and right with the view.
// - It belongs to the engine's default sound class, which addressed speech already lowers.
// - A pause holds everything in place, including thunder half heard or still on its way.
// Contract: docs/projects/weather-tech-design.md#sound
#pragma once

#include "Components/SynthComponent.h"
#include "OpenLegendWeatherSound.generated.h"

struct FOpenLegendThunder;
struct FOpenLegendWeatherFrame;
namespace OpenLegendWeatherSynth { class FSynth; }

UCLASS()
class UOpenLegendWeatherSound final : public USynthComponent
{
    GENERATED_BODY()

public:
    UOpenLegendWeatherSound(const FObjectInitializer& Initializer);

    // Call once per frame, paused or not.
    void Show(const FOpenLegendWeatherFrame& Frame);
    // Lightning was seen. It is heard after its delay in unpaused real seconds.
    void Thunder(const FOpenLegendThunder& Flash);
    // A tree is about to be struck: it crackles louder as Share goes from 0 to 1. Call every
    // frame of the warning, before Show. It stops by itself.
    void Warn(const FVector& Foot, float Share);

protected:
    virtual bool Init(int32& SampleRate) override;
    virtual ISoundGeneratorPtr CreateSoundGenerator(const FSoundGeneratorInitParams& Params) override;

private:
    struct FComing
    {
        double Seconds = 0.;
        float Metres = 0.f, Power = 1.f, BearingDegrees = 0.f;
    };

    bool Begin();
    void Silence();

    // A fresh one for each start, so sound never resumes from a stale moment.
    TSharedPtr<OpenLegendWeatherSynth::FSynth, ESPMode::ThreadSafe> Voice;
    // The audio thread takes its reference once, when it opens the source.
    FCriticalSection VoiceGuard;
    TArray<FComing> Coming;
    FVector WarningFoot = FVector::ZeroVector;
    float Warning = 0.f;
    double Moved = 0.;
    double HeardAt = 0.;
    double RetryAt = 0.;
};
