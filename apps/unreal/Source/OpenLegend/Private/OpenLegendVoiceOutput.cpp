// Copyright Open Legend contributors
#include "OpenLegendVoiceOutput.h"

#include "AudioDevice.h"
#include "AudioDeviceHandle.h"
#include "Camera/CameraActor.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Net/OpenLegendHttp.h"
#include "Net/OpenLegendSession.h"
#include "OpenLegendSpeechSynth.h"
#include "Sound/AudioSettings.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"
#include "Sound/SoundWaveProcedural.h"
#include "UObject/StrongObjectPtr.h"

namespace OpenLegendSpeech
{
using namespace OpenLegend;

// Reuse one modifier for the listener so a new turn during a release
// re-engages that mix instead of multiplying a second one into it.
struct FAddressedMix
{
    TStrongObjectPtr<USoundMix> Mix{NewObject<USoundMix>()};
    TStrongObjectPtr<USoundClass> Speaker{NewObject<USoundClass>()};
    Audio::FDeviceId Registered = INDEX_NONE;

    FAddressedMix()
    {
        Mix->FadeInTime = 0.f;
        Mix->FadeOutTime = .35f;
        Mix->Duration = -1.f;
    }

    void Route(FAudioDeviceHandle& Device, UAudioComponent& Component)
    {
        // Transient classes don't run the registering PostLoad. The usual
        // USoundClass::BeginDestroy unregisters this independent root.
        if (Registered != Device.GetDeviceID())
        {
            Device->RegisterSoundClass(Speaker.Get());
            Registered = Device.GetDeviceID();
        }
        Component.SoundClassOverride = Speaker.Get();
    }

    void Duck(FAudioDevice& Device, bool bAudible)
    {
        // Retarget the class from its current gain. Reversing a static mix
        // during release instead starts from the inverse fade fraction in 5.9.
        // The modifier stays alive until the device completes its release.
        Device.SetSoundMixClassOverride(Mix.Get(), GetDefault<UAudioSettings>()->GetDefaultSoundClass(),
            bAudible ? .25f : 1.f, 1.f, bAudible ? .08f : Mix->FadeOutTime, true);
        if (bAudible) Device.PushSoundMixModifier(Mix.Get());
        else Device.PopSoundMixModifier(Mix.Get());
    }
};

namespace
{
constexpr int32 MaxSamples = 16 * 1024 * 1024 / sizeof(int16);

// The OS callback can outlive a cancellation. It can write only to its private
// part, never a UObject, network request or another part's stream.
struct FAudioStream
{
    FCriticalSection Lock;
    TQueue<TArray<int16>> Blocks;
    int32 Rate = 0, Samples = 0;
    bool bFinished = false, bFailed = false;

    bool Write(const void* Data, int32 Count, int32 SampleRate)
    {
        FScopeLock Guard(&Lock);
        if (bFinished) return false;
        if (!Count) { bFinished = true; return false; }
        if (Count < 0 || Count > MaxSamples - Samples || SampleRate <= 0 || (Rate && Rate != SampleRate))
        {
            bFinished = bFailed = true;
            return false;
        }
        Rate = SampleRate;
        Samples += Count;
        TArray<int16> Copy;
        Copy.SetNumUninitialized(Count);
        FMemory::Memcpy(Copy.GetData(), Data, Count * sizeof(int16));
        Blocks.Enqueue(MoveTemp(Copy));
        return true;
    }
};

struct FReading final : FOutput
{
    float AppliedVolume = -1.f;
    double Progress = 0, Marker = 0, Delay = 0, AudibleFrom = 0, AudibleUntil = 0;
    double MixerClock = 0, ClockReadAt = 0;
    int32 Submitted = 0, Consumed = 0;
    struct FMeter { int32 End; float Level; };
    TArray<FMeter> Meter;

    TStrongObjectPtr<UAudioComponent> Audio;
    USoundWaveProcedural* Wave = nullptr; // Held by Audio->Sound.
    TSharedRef<FAudioStream, ESPMode::ThreadSafe> Stream = MakeShared<FAudioStream, ESPMode::ThreadSafe>();
    std::unique_ptr<ISynthesis> Request;
    TSharedPtr<FOpenLegendHttpCall, ESPMode::ThreadSafe> Media;
    TArray<uint8> Frames;

    TSharedPtr<FAddressedMix> Addressed;
    FAudioDeviceHandle Device;
    bool bDucking = false;

    void SetAudible(bool bAudible)
    {
        if (!Addressed || bDucking == bAudible || !Device) return;
        Addressed->Duck(*Device, bAudible);
        bDucking = bAudible;
    }

    ~FReading()
    {
        SetAudible(false);
        if (Media) Media->Cancel();
        if (Request) Request->Cancel();
        if (Audio.IsValid())
        {
            Audio->Stop();
            Audio->DestroyComponent();
        }
    }

    EOutput Receive(double Now) override
    {
        auto Data = Media->Take();
        if (Data.Status == 401 || Data.Status == 403 || Data.Status == 409) return EOutput::Revoked;
        // A successful take stays connected for revocation through device drain.
        if ((Data.Status && Data.Status != 200) || (Data.bDone && Data.Bytes.IsEmpty())) return EOutput::Lost;
        if (Data.Bytes.IsEmpty()) return EOutput::Pending;
        if (!Data.Type.StartsWith(TEXT("application/octet-stream"))) return EOutput::Lost;
        Frames.Append(MoveTemp(Data.Bytes));
        int32 Offset = 0;
        while (Frames.Num() - Offset >= 5)
        {
            const auto* Header = Frames.GetData() + Offset;
            const uint8 Kind = Header[0];
            const uint32 Length = (uint32(Header[1]) << 24) | (uint32(Header[2]) << 16) |
                (uint32(Header[3]) << 8) | Header[4];
            if (Length > 16384 || (Kind == 1 ? !Length || (Length & 1) : Length != 0)) return EOutput::Lost;
            if (Frames.Num() - Offset - 5 < int32(Length)) break;
            if (Kind == 4) return EOutput::Revoked;
            if (Marker) return EOutput::Lost;
            if (Kind == 1)
            {
                // The two supported desktop targets are little endian.
                if (!Stream->Write(Header + 5, Length / 2, 24000)) return EOutput::Lost;
            }
            else if (Kind == 2)
            {
                Marker = Now;
                Stream->Write(nullptr, 0, 0);
            }
            else return EOutput::Lost; // Includes explicit withdrawal of online use.
            Offset += 5 + Length;
        }
        if (Offset) Frames.RemoveAt(0, Offset, EAllowShrinking::No);
        return Data.bDone ? EOutput::Lost : EOutput::Pending;
    }

    void Queue(const TArray<int16>& Block)
    {
        // Store small envelope summaries only for the short moving mixer queue.
        for (int32 Start = 0; Start < Block.Num(); Start += 1024)
        {
            const int32 End = FMath::Min(Start + 1024, Block.Num());
            int32 Peak = 0;
            for (int32 I = Start; I < End; ++I) Peak = FMath::Max(Peak, FMath::Abs(int32(Block[I])));
            Meter.Add({Submitted + End, FMath::Sqrt(Peak / 32768.f)});
        }
        Wave->QueueAudio(reinterpret_cast<const uint8*>(Block.GetData()), Block.Num() * sizeof(int16));
        Submitted += Block.Num();
    }

    int32 PlayedSamples() const override
    {
        return Wave && Audio.IsValid() ? Submitted - Wave->GetAvailableAudioByteCount() / 2 : Consumed;
    }

    EOutput Pump(APlayerController& Owner, const ACameraActor& Camera, FLine& Line,
        double Now, float Volume) override
    {
        const EOutput State = PumpSamples(Owner, Camera, Line, Now, Volume);
        SetAudible(State == EOutput::Playing);
        return State;
    }

    EOutput PumpSamples(APlayerController& Owner, const ACameraActor& Camera, FLine& Line,
        double Now, float Volume)
    {
        const int32 Played = PlayedSamples();
        if (Marker && Now >= Marker + 2.) return EOutput::Lost;
        int32 Rate;
        bool bFinished;
        {
            FScopeLock Guard(&Stream->Lock);
            if (Stream->bFailed) return EOutput::Lost;
            Rate = Stream->Rate;
            bFinished = Stream->bFinished;
            Line.Samples = Stream->Samples;
        }
        if (Now - Progress >= (Media ? 2. : 10.)) return EOutput::Lost;
        if (!Rate) return bFinished ? EOutput::Lost : EOutput::Pending;
        const bool bStarting = !Wave;
        if (bStarting)
        {
            Device = Owner.GetWorld()->GetAudioDevice();
            if (!Device || Device->GetSampleRate() <= 0) return EOutput::Lost;
            Delay = double(Device->GetBufferLength()) * Device->GetNumBuffers() / Device->GetSampleRate();
            Wave = NewObject<USoundWaveProcedural>();
            Wave->SetSampleRate(Rate);
            Wave->NumChannels = 1;
            Wave->Duration = INDEFINITELY_LOOPING_DURATION;
            Audio.Reset(NewObject<UAudioComponent>(&Owner));
            if (Addressed) Addressed->Route(Device, *Audio.Get());
            Audio->SetAutoActivate(false);
            Audio->bAutoDestroy = false;
            Audio->bAllowSpatialization = !Line.Bearing.IsZero();
            Audio->bOverrideAttenuation = true;
            Audio->AttenuationOverrides.bAttenuate = false;
            Audio->AttenuationOverrides.bSpatialize = Audio->bAllowSpatialization;
            Audio->SetSound(Wave);
            Audio->RegisterComponent();
        }
        else if (!Audio.IsValid() || !Audio->IsPlaying() || Device.GetAudioDevice() != Owner.GetWorld()->GetAudioDeviceRaw())
            return EOutput::Lost;
        if (Audio->bAllowSpatialization)
            Audio->SetWorldLocation(Camera.GetActorLocation() + Line.Bearing);
        if (AppliedVolume != Volume)
        {
            AppliedVolume = Volume;
            Audio->SetVolumeMultiplier(Volume * Line.Gain);
        }

        TArray<int16> Block;
        while (Wave->GetAvailableAudioByteCount() < Rate && Stream->Blocks.Dequeue(Block)) Queue(Block);
        if (bStarting) Audio->Play();

        // Rendered audio can advance more slowly than the game. Measure the
        // queued samples on the mixer clock, leaving stall deadlines on Now.
        // If the clock is absent or stops, drain the known audio in real time.
        const double Clock = Device->GetInterpolatedAudioClock();
        if (!Consumed || Clock > MixerClock)
        {
            MixerClock = Clock;
            ClockReadAt = Now;
        }
        const double Rendered = MixerClock + (Now - ClockReadAt);

        // GeneratePCMData decrements available bytes only for actual samples,
        // never for underrun padding. Account for the output device queue before
        // lighting the mark. A stalled mixer cannot renew another turn.
        if (Played > Consumed)
        {
            Progress = Now;
            const double Duration = double(Played - Consumed) / Rate;
            // A low-rate game tick can observe several mixer callbacks at
            // once. Account for those samples before declaring an underrun,
            // or a continuous voice will blink off at buffer boundaries.
            if (!AudibleUntil || AudibleUntil + Duration <= Rendered) AudibleFrom = AudibleUntil = Rendered + Delay;
            AudibleUntil += Duration;
            Consumed = Played;
        }
        if (Consumed && Rendered >= AudibleFrom && Rendered < AudibleUntil)
        {
            const int32 Head = Consumed - FMath::CeilToInt((AudibleUntil - Rendered) * Rate);
            const int32 Next = Meter.IndexOfByPredicate([Head](const FMeter& M) { return M.End > Head; });
            if (Next > 0) Meter.RemoveAt(0, Next, EAllowShrinking::No);
            const float Level = Meter.IsEmpty() ? 0 : Meter[0].Level;
            Line.Level = FMath::Lerp(Line.Level, .12f + .88f * Level, .35f);
            return EOutput::Playing;
        }
        Line.Level = 0;
        if (Rendered >= AudibleUntil)
        {
            AudibleUntil = 0; // Clock recovery cannot relight drained samples.
            if (bFinished && Stream->Blocks.IsEmpty() && Submitted == Played) return EOutput::Finished;
        }
        return EOutput::Pending;
    }
};
}

TSharedPtr<FOutput> FVoices::StartOutput(UOpenLegendSession& Session, FLine& Line, double Now, bool bOnline)
{
    auto Reading = MakeShared<FReading>();
    // Queue priority may come from a later line. Only the projected addressee
    // of this speech controls the mix, never a speaker's own words.
    if (Line.bDirect && !Line.bSelf)
    {
        if (!AddressedMix) AddressedMix = MakeShared<FAddressedMix>();
        Reading->Addressed = AddressedMix;
    }
    Reading->Progress = Now;
    Reading->Stream->Samples = Line.Samples;
    FVoice Voice;
    if (const auto Cast = Object(Line.Speech, TEXT("voice")))
    {
        const double Variant = NumberOr(Cast, TEXT("variant"), 0);
        if (Variant >= 1 && Variant <= 12) Voice.Variant = static_cast<unsigned int>(Variant);
        Voice.Pitch = FMath::Clamp(NumberOr(Cast, TEXT("pitch"), 1), .9, 1.1);
        Voice.Rate = FMath::Clamp(NumberOr(Cast, TEXT("rate"), 1), .9, 1.1);
    }
    const FString Delivery = String(Line.Speech, TEXT("delivery"));
    if (Delivery == TEXT("whisper")) Voice.Rate *= .95f;
    else if (Delivery == TEXT("shout")) Voice.Pitch *= 1.04f;

    if (bOnline && (Line.bStarted || Now + 2. < Line.Deadline))
    {
        Reading->Media = Session.PlayVoice(Line.Id, Line.Revision, Line.Part);
        if (Reading->Media)
        {
            Reading->bOnline = true;
            return Reading;
        }
    }
    Line.bDeviceOnly = true;
    const auto& Part = Line.Parts[Line.Part];
    // Both adapters select only installed English voices. Never ask a system
    // default or cloud voice to pronounce another language.
    if (!Part.Language.IsEmpty() && Part.Language != TEXT("en") && !Part.Language.StartsWith(TEXT("en-"))) return nullptr;
    const FTCHARToUTF8 Utf8(*Part.Words, Part.Words.Len());
    Reading->Request = Synthesize(std::string(Utf8.Get(), Utf8.Length()), Voice,
        [Sink = Reading->Stream](const int16* Data, int Count, int SampleRate)
        {
            return Sink->Write(Data, Count, SampleRate);
        });
    if (!Reading->Request) return nullptr;
    return Reading;
}
}
