// Copyright Open Legend contributors
#pragma once

#include "OpenLegendVoices.h"

namespace OpenLegendSpeech
{
// Lifetime is a single part and source. Releasing this object detaches the
// mixer, cancels the request and prevents a late callback reaching another turn.
enum class EOutput { Pending, Playing, Finished, Lost, Revoked };
struct FOutput
{
    bool bOnline = false;
    virtual ~FOutput() = default;
    // Includes mixer pulls since the last game tick, even before the display
    // can report audible output. A consumed prefix must never be restarted.
    virtual int32 PlayedSamples() const = 0;
    // Drain one pending network batch before authorizing playback or fallback.
    virtual EOutput Receive(double Now) = 0;
    virtual EOutput Pump(APlayerController& Owner, const ACameraActor& Camera, FLine& Line,
        double Now, float Volume) = 0;
};
}
