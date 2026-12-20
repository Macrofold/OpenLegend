// Copyright Open Legend contributors
#pragma once

#include <cstdint>
#include <functional>
#include <memory>
#include <string>

namespace OpenLegendSpeech
{
struct FVoice
{
    // Zero selects neutral delivery. Otherwise a stable index into local voices.
    unsigned int Variant = 0;
    float Pitch = 1.f;
    float Rate = 1.f;
};

// On the synthesizer's thread, copy borrowed mono signed PCM16 before returning.
// A zero sample count ends the stream, including failure. False asks it to stop.
using FWrite = std::function<bool(const std::int16_t* Samples, int Count, int SampleRate)>;

struct ISynthesis
{
    virtual ~ISynthesis() = default;
    virtual void Cancel() = 0;
};

// Starts local speech without waiting for audio. The game thread owns the handle
// and cancels on scope loss. The callback can outlive cancellation.
std::unique_ptr<ISynthesis> Synthesize(std::string Text, FVoice Voice, FWrite Write);
}
