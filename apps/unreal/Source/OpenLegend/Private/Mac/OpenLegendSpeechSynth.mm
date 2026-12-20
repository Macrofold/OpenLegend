// Copyright Open Legend contributors
#include "OpenLegendSpeechSynth.h"

#include "Mac/MacSystemIncludes.h"
#import <AVFAudio/AVFAudio.h>
#include <algorithm>
#include <atomic>

namespace OpenLegendSpeech
{
namespace
{
// Pin the installed cast for this run, independent of enumeration order. Use
// only Apple's local English voices, never third-party extensions, novelty
// characters or the user's personal voice.
AVSpeechSynthesisVoice* SelectVoice(unsigned int Variant)
{
    static NSArray<AVSpeechSynthesisVoice*>* const Voices = [] {
        NSMutableArray<AVSpeechSynthesisVoice*>* Choices = [NSMutableArray array];
        for (AVSpeechSynthesisVoice* Voice in AVSpeechSynthesisVoice.speechVoices)
        {
            if (![Voice.language hasPrefix:@"en-"]) continue;
            if (![Voice.identifier hasPrefix:@"com.apple.voice."] &&
                ![Voice.identifier hasPrefix:@"com.apple.ttsbundle."]) continue;
            if (@available(macOS 14, *))
            {
                if (Voice.voiceTraits != AVSpeechSynthesisVoiceTraitNone) continue;
            }
            [Choices addObject:Voice];
        }
        [Choices sortUsingComparator:^NSComparisonResult(AVSpeechSynthesisVoice* A, AVSpeechSynthesisVoice* B) {
            if (A.quality != B.quality) return A.quality > B.quality ? NSOrderedAscending : NSOrderedDescending;
            return [A.identifier compare:B.identifier];
        }];
        return [Choices copy];
    }();

    // Reserve one voice for anonymous speech when that register has alternatives.
    if (!Variant) return Voices.lastObject;
    auto Gender = Variant % 2 ? AVSpeechSynthesisVoiceGenderMale : AVSpeechSynthesisVoiceGenderFemale;
    NSMutableArray<AVSpeechSynthesisVoice*>* Matches = [NSMutableArray array];
    for (AVSpeechSynthesisVoice* Voice in Voices)
    {
        if (Voice.gender != Gender) continue;
        if (Matches.count && (Voice == Voices.lastObject || Voice.quality < Matches.firstObject.quality)) break;
        [Matches addObject:Voice];
    }
    return Matches.count ? Matches[((Variant - 1) / 2) % Matches.count] : Voices.firstObject;
}

struct FStream : std::enable_shared_from_this<FStream>
{
    AVSpeechSynthesizer* Synth = nil;
    std::atomic_bool Stopped = false;
    FWrite Write;

    // Only the main queue touches Synth. The game thread may cancel before
    // startup, or while AVFAudio is running its buffer callback.
    void Stop()
    {
        if (Stopped.exchange(true)) return;
        auto State = shared_from_this();
        dispatch_async(dispatch_get_main_queue(), ^{
            [State->Synth stopSpeakingAtBoundary:AVSpeechBoundaryImmediate];
            [State->Synth release];
            State->Synth = nil;
        });
    }

    void Receive(AVAudioPCMBuffer* Buffer)
    {
        if (Stopped) return;
        if (!Buffer.frameLength || Buffer.format.channelCount != 1 ||
            (!Buffer.floatChannelData && !Buffer.int16ChannelData))
        {
            Write(nullptr, 0, 0);
            Stop();
            return;
        }
        const int Rate = static_cast<int>(Buffer.format.sampleRate);
        if (Buffer.int16ChannelData)
        {
            if (!Write(Buffer.int16ChannelData[0], static_cast<int>(Buffer.frameLength), Rate)) Stop();
            return;
        }
        constexpr unsigned int Chunk = 1024;
        std::int16_t Samples[Chunk];
        const float* Data = Buffer.floatChannelData[0];
        for (unsigned int Offset = 0; Offset < Buffer.frameLength && !Stopped; )
        {
            const unsigned int Count = std::min(Chunk, Buffer.frameLength - Offset);
            for (unsigned int Index = 0; Index < Count; ++Index)
                Samples[Index] = static_cast<std::int16_t>(std::clamp(Data[Offset + Index], -1.f, 1.f) * 32767.f);
            if (!Write(Samples, static_cast<int>(Count), Rate)) Stop();
            Offset += Count;
        }
    }
};

struct FMacSynthesis final : ISynthesis
{
    std::shared_ptr<FStream> Stream = std::make_shared<FStream>();
    ~FMacSynthesis() override { Cancel(); }
    void Cancel() override { Stream->Stop(); }
};
}

std::unique_ptr<ISynthesis> Synthesize(std::string Text, FVoice Voice, FWrite Write)
{
    auto Handle = std::make_unique<FMacSynthesis>();
    auto State = Handle->Stream;
    State->Write = std::move(Write);
    dispatch_async(dispatch_get_main_queue(), ^{
        @autoreleasepool
        {
            if (State->Stopped) return;
            AVSpeechSynthesisVoice* Selected = SelectVoice(Voice.Variant);
            if (State->Stopped) return;
            NSString* Words = [[[NSString alloc] initWithBytes:Text.data() length:Text.size()
                encoding:NSUTF8StringEncoding] autorelease];
            if (!Selected || !Words.length)
            {
                State->Receive(nil);
                return;
            }
            AVSpeechUtterance* Line = [AVSpeechUtterance speechUtteranceWithString:Words];
            Line.voice = Selected;
            Line.pitchMultiplier = Voice.Pitch;
            Line.rate = AVSpeechUtteranceDefaultSpeechRate * Voice.Rate;
            State->Synth = [AVSpeechSynthesizer new];
            std::weak_ptr<FStream> Weak = State;
            [State->Synth writeUtterance:Line toBufferCallback:^(AVAudioBuffer* Buffer) {
                if (auto Live = Weak.lock())
                    Live->Receive([Buffer isKindOfClass:AVAudioPCMBuffer.class] ? (AVAudioPCMBuffer*)Buffer : nil);
            }];
        }
    });
    return Handle;
}
}
