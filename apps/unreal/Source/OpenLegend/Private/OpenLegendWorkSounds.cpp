// The sounds come from apps/unreal/tools/work_sounds.py, which also sets their loudness.
#include "OpenLegendWorkSounds.h"

#include "Components/AudioComponent.h"
#include "Dom/JsonValue.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "OpenLegendSettings.h"
#include "Sound/AudioSettings.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundWave.h"

namespace OpenLegend
{
namespace
{
    // About as many knocks as people can tell apart. It also covers a tree landing beside a
    // busy camp of eight workers, whose sounds each last under a second.
    constexpr int32 MaxVoices = 12;
    // Takes are nearly as loud as speech. This leaves room for someone talking close by who is
    // not talking to the player. Words meant for the player turn the effects down further still.
    constexpr double BelowVoices = .6;
    // Full loudness within reach of the work, in centimetres.
    constexpr double NearCentimetres = 300.;

    TPair<double, double> Range(const FObject& Row, const TCHAR* Key, double From, double To)
    {
        const auto& Values = Array(Row, Key);
        return Values.Num() == 2 ? TPair<double, double>(Values[0]->AsNumber(), Values[1]->AsNumber()) : TPair<double, double>(From, To);
    }

    // The exact name wins, then the first pattern that fits.
    template <typename T>
    const T* Match(const TArray<TPair<FString, T>>& Entries, const FString& Name)
    {
        const T* Found = nullptr;
        for (const auto& Entry : Entries)
        {
            if (SameWireText(Entry.Key, Name)) return &Entry.Value;
            if (!Found && Name.MatchesWildcard(Entry.Key, ESearchCase::CaseSensitive)) Found = &Entry.Value;
        }
        return Found;
    }
}

void FWorkBlow::Read(const FObject& Row)
{
    Event = String(Row, TEXT("event"));
    Sound = String(Row, TEXT("sound"));
    Caption = String(Row, TEXT("caption"));
    Volume = NumberOr(Row, TEXT("volume"), Volume);
    Range = NumberOr(Row, TEXT("range"), Range);
    if (const auto& Bits = Array(Row, TEXT("bits")); Bits.Num() == 2)
    {
        Piece = Bits[0]->AsString();
        Pieces = int32(Bits[1]->AsNumber());
    }
    if (const auto& Puff = Array(Row, TEXT("dust")); Puff.Num() == 2)
    {
        Dust = FLinearColor(FColor::FromHex(Puff[0]->AsString()));
        DustMetres = Puff[1]->AsNumber();
    }
}

void FWorkLooks::Load(const FObject& Work)
{
    if (!Work) return;
    TWireStringMap<FWorkMovement> Movements;
    if (const auto Rows = Object(Work, TEXT("movements")))
        for (const auto& Pair : Rows->Values)
        {
            const auto Row = Record(Pair.Value);
            const auto Haft = OpenLegend::Range(Row, TEXT("haft"), 60, 0);
            Movements.Add(FString(*Pair.Key), {String(Row, TEXT("clip")), NumberOr(Row, TEXT("raised"), 0),
                NumberOr(Row, TEXT("struck"), 0), Haft.Key, Haft.Value, Bool(Row, TEXT("sweeps"))});
        }
    if (const auto Rows = Object(Work, TEXT("kinds")))
        for (const auto& Pair : Rows->Values)
        {
            const auto Row = Record(Pair.Value);
            auto& Kind = Kinds.Add(FString(*Pair.Key));
            Kind.Read(Row);
            Kind.Movement = Movements.FindRef(String(Row, TEXT("movement")));
            Kind.Seconds = FMath::Max(.3, NumberOr(Row, TEXT("seconds"), Kind.Seconds));
            Kind.Rise = NumberOr(Row, TEXT("rise"), Kind.Rise);
            Kind.bLoops = Bool(Row, TEXT("loops"));
            Kind.bGlows = Bool(Row, TEXT("glows"));
        }
    if (const auto Rows = Object(Work, TEXT("pieces")))
        for (const auto& Pair : Rows->Values)
        {
            const auto Row = Record(Pair.Value);
            const auto Size = OpenLegend::Range(Row, TEXT("metres"), .03, .08);
            Pieces.Add(FString(*Pair.Key), {Size.Key, Size.Value, NumberOr(Row, TEXT("speed"), 2),
                NumberOr(Row, TEXT("seconds"), 1.5), Bool(Row, TEXT("drifts"))});
        }
    if (const auto Rows = Object(Work, TEXT("targets")))
        for (const auto& Pair : Rows->Values)
        {
            // Either one kind for any tool, or a kind for each tool with an empty name for the rest.
            TWireStringMap<FString> ByTool;
            if (const auto Row = Record(Pair.Value))
                for (const auto& Tool : Row->Values) ByTool.Add(FString(*Tool.Key), Tool.Value->AsString());
            else ByTool.Add(FString(), Pair.Value->AsString());
            Targets.Emplace(FString(*Pair.Key), MoveTemp(ByTool));
        }
    if (const auto Rows = Object(Work, TEXT("tools")))
        for (const auto& Pair : Rows->Values) Tools.Emplace(FString(*Pair.Key), Pair.Value->AsString());
    const auto Falling = Object(Work, TEXT("falling"));
    Cracks.Read(Object(Falling, TEXT("cracks")));
    Rushes.Read(Object(Falling, TEXT("rushes")));
    Lands.Read(Object(Falling, TEXT("lands")));
}

const FWorkKind* FWorkLooks::Kind(const FString& Appearance, const FString& ToolLook) const
{
    const auto* ByTool = Match(Targets, Appearance);
    if (!ByTool) return nullptr;
    const FString* Name = ByTool->Find(ToolLook);
    if (!Name) Name = ByTool->Find(FString());
    return Name ? Kinds.Find(*Name) : nullptr;
}

FString FWorkLooks::ToolLook(const FString& Item) const
{
    const FString* Look = Item.IsEmpty() ? nullptr : Match(Tools, Item);
    return Look ? *Look : FString();
}

void FWorkSounds::Load(const FObject& Sounds)
{
    if (!Sounds) return;
    for (const auto& Pair : Sounds->Values)
    {
        const TArray<TSharedPtr<FJsonValue>>* Paths = nullptr;
        if (!Pair.Value->TryGetArray(Paths)) continue;
        auto& Named = Takes.Add(FString(*Pair.Key));
        for (const auto& Path : *Paths)
            if (auto* Wave = LoadObject<USoundWave>(nullptr, *Path->AsString())) Named.Waves.Emplace(Wave);
    }
}

double FWorkSounds::Seconds(const FString& Name) const
{
    const auto* Named = Takes.Find(Name);
    return Named && !Named->Waves.IsEmpty() ? Named->Waves[0]->GetDuration() : 0.;
}

FWorkSounds::FVoice* FWorkSounds::Start(AActor& Owner, const FString& Name, const FVector& At, double Volume,
    double RangeMetres, double StartSeconds, double Pitch)
{
    auto* Named = Takes.Find(Name);
    const double Away = FVector::Dist(At, Ear);
    if (!Named || Named->Waves.IsEmpty() || bHeld || OpenLegendEffectsVolume() <= 0 || Away > 100. * RangeMetres
        || !Owner.GetWorld() || !Owner.GetWorld()->GetAudioDeviceRaw()) return nullptr;
    Voices.RemoveAll([](const FVoice& Voice) { return !Voice.Audio.IsValid(); });
    if (Voices.Num() >= MaxVoices)
    {
        // The farthest one is the least missed.
        int32 Farthest = 0;
        for (int32 I = 1; I < Voices.Num(); ++I)
            if (FVector::DistSquared(Voices[I].At, Ear) > FVector::DistSquared(Voices[Farthest].At, Ear)) Farthest = I;
        if (FVector::Dist(Voices[Farthest].At, Ear) <= Away) return nullptr;
        End(Voices[Farthest], .05f);
        Voices.RemoveAtSwap(Farthest);
    }
    // Never the same take twice in a row, which gives a recording away.
    int32 Take = FMath::RandHelper(Named->Waves.Num());
    if (Take == Named->Last) Take = (Take + 1) % Named->Waves.Num();
    Named->Last = Take;

    auto* Audio = NewObject<UAudioComponent>(&Owner);
    Audio->SetAutoActivate(false);
    Audio->bAutoDestroy = true;
    Audio->bAllowSpatialization = true;
    Audio->bOverrideAttenuation = true;
    auto& Fall = Audio->AttenuationOverrides;
    Fall.bAttenuate = Fall.bSpatialize = Fall.bAttenuateWithLPF = true;
    Fall.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
    Fall.dBAttenuationAtMax = -50.f;
    Fall.AttenuationShape = EAttenuationShape::Sphere;
    Fall.AttenuationShapeExtents = FVector(NearCentimetres, 0, 0);
    Fall.FalloffDistance = float(FMath::Max(100., 100. * RangeMetres - NearCentimetres));
    // Air takes the sharp edge off distant work.
    Fall.LPFRadiusMin = 1200.f;
    Fall.LPFRadiusMax = float(FMath::Max(2000., 100. * RangeMetres));
    Fall.LPFFrequencyAtMin = 20000.f;
    Fall.LPFFrequencyAtMax = 3500.f;
    // Words spoken to the player turn this class down. Voices play in their own.
    Audio->SoundClassOverride = GetDefault<UAudioSettings>()->GetDefaultSoundClass();
    Audio->SetSound(Named->Waves[Take].Get());
    Audio->SetPitchMultiplier(float(Pitch));
    Audio->SetVolumeMultiplier(float(BelowVoices * Volume * OpenLegendEffectsVolume()));
    Audio->RegisterComponent();
    Audio->SetWorldLocation(Eye + At - Ear);
    Audio->Play(float(StartSeconds));
    auto& Voice = Voices.AddDefaulted_GetRef();
    Voice.Audio = Audio;
    Voice.At = At;
    Voice.Volume = Volume;
    return &Voice;
}

void FWorkSounds::Play(AActor& Owner, const FString& Name, const FVector& At, double Volume, double RangeMetres, double StartSeconds)
{
    Start(Owner, Name, At, Volume * FMath::FRandRange(.85, 1.), RangeMetres, StartSeconds, FMath::FRandRange(.93, 1.07));
}

void FWorkSounds::Keep(AActor& Owner, const FString& Key, const FString& Name, const FVector& At, double Volume, double RangeMetres)
{
    auto* Voice = Voices.FindByPredicate([&](const FVoice& Each) { return Each.Audio.IsValid() && SameWireText(Each.Key, Key); });
    if (!Voice)
    {
        Voice = Start(Owner, Name, At, Volume, RangeMetres, 0, 1);
        if (!Voice) return;
        Voice->Key = Key;
    }
    Voice->At = At;
    Voice->bKept = true;
}

void FWorkSounds::EndUnkept()
{
    Voices.RemoveAll([](FVoice& Voice)
    {
        if (Voice.Key.IsEmpty()) return false;
        const bool bEnds = !Voice.bKept;
        Voice.bKept = false;
        if (bEnds) End(Voice, .4f);
        return bEnds;
    });
}

void FWorkSounds::Tick(const FVector& NewEar, const FVector& NewEye, bool bPaused)
{
    Ear = NewEar;
    Eye = NewEye;
    const bool bChanged = bHeld != bPaused;
    bHeld = bPaused;
    const double Effects = OpenLegendEffectsVolume();
    if (Effects <= 0) Stop();
    Voices.RemoveAll([](const FVoice& Voice) { return !Voice.Audio.IsValid(); });
    for (auto& Voice : Voices)
    {
        auto* Audio = Voice.Audio.Get();
        Audio->SetWorldLocation(Eye + Voice.At - Ear);
        if (const float Volume = float(BelowVoices * Voice.Volume * Effects); Audio->VolumeMultiplier != Volume)
            Audio->SetVolumeMultiplier(Volume);
        if (bChanged) Audio->SetPaused(bHeld);
    }
}

void FWorkSounds::End(FVoice& Voice, float FadeSeconds)
{
    // The component removes itself when the sound is over.
    if (auto* Audio = Voice.Audio.Get()) Audio->FadeOut(FadeSeconds, 0.f);
}

void FWorkSounds::Stop()
{
    for (auto& Voice : Voices)
        if (auto* Audio = Voice.Audio.Get())
        {
            Audio->Stop();
            Audio->DestroyComponent();
        }
    Voices.Reset();
}
}
