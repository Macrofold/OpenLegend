// Copyright Open Legend contributors
//
// Rain, wind and thunder made from nothing but numbers. Plain C++ with no engine types, so
// the same code can be compiled alone, rendered to a file and listened to.
//
// How each sound works, and what does not work:
// - Rain is impacts, not hiss. Smoothly filtered noise sounds like a waterfall. Here every
//   band is fed separate random hits whose loudness follows 1 / distance, as drops around a
//   listener do. Few hits crackle, many merge into a roar, and close ones still stand out.
//   The nearest drops are drawn one by one with a tone for leaf, soil, puddle, roof or ice.
// - Wind is noise in several bands that each wander on their own and follow the gust. A
//   fixed filter sounds like a vacuum cleaner.
// - Thunder is long because lightning is long. The sound of every piece of a crooked channel
//   arrives when its distance says, as a short pressure wave. Pieces that lie across the line
//   of sight arrive together and clap. Air removes high pitches with distance, so the tail
//   darkens by itself. One noise burst with a fading filter sounds like surf instead.
//
// Threads: one owner calls Set, Strike and Rolling. One audio thread calls Render, which
// never allocates, locks or waits. A thunder voice is written by the owner while free and
// belongs to the audio thread from Ready until it is free again.
// Contract: docs/projects/weather-tech-design.md#sound
#pragma once

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstdint>
#include <vector>

namespace OpenLegendWeatherSynth
{
constexpr float Pi = 3.14159265f;
constexpr float SpeedOfSound = 343.f;
constexpr float StillAir = .7f;  // Metres per second. Slower wind makes no sound.
constexpr float DryGround = .1f; // Leaves and eaves stop dripping below this wetness.

inline float Between(float Low, float High, float At) { return Low + (High - Low) * At; }
inline float Share(float Low, float High, float Value)
{
    const float T = std::min(1.f, std::max(0.f, (Value - Low) / (High - Low)));
    return T * T * (3.f - 2.f * T);
}
inline float Decibels(float Value) { return std::pow(10.f, Value / 20.f); }

struct FRandom
{
    std::uint32_t State = 1;
    explicit FRandom(std::uint32_t Seed = 1) : State(Seed ? Seed : 1) {}
    std::uint32_t Next()
    {
        State ^= State << 13;
        State ^= State >> 17;
        State ^= State << 5;
        return State;
    }
    float Unit() { return static_cast<float>(Next() >> 8) * (1.f / 16777216.f); }
    float Noise() { return 2.f * Unit() - 1.f; }
    float In(float Low, float High) { return Between(Low, High, Unit()); }
    // Seconds until the next of many unrelated events.
    float Wait(float PerSecond) { return -std::log(1.f - Unit()) / PerSecond; }
    // Loudness of a hit somewhere around the listener. The limit is the closest one.
    float Nearby() { return 1.f / std::sqrt(Unit() + .004f); }
};
// Mean square of Nearby, for a level that does not depend on how many hits there are.
constexpr float NearbyPower = 5.53f;

// Two-pole filter that stays stable while its pitch moves.
struct FFilter
{
    void Tune(float Hz, float Resonance, float Rate)
    {
        const float G = std::tan(Pi * std::min(Hz, Rate * .45f) / Rate);
        K = 1.f / Resonance;
        A1 = 1.f / (1.f + G * (G + K));
        A2 = G * A1;
        A3 = G * A2;
    }
    float Band(float In) { return K * Step(In).Middle; }
    float Low(float In) { return Step(In).Bottom; }
    float High(float In)
    {
        const FParts Parts = Step(In);
        return In - K * Parts.Middle - Parts.Bottom;
    }

private:
    struct FParts
    {
        float Middle, Bottom;
    };
    FParts Step(float In)
    {
        const float V3 = In - Two, V1 = A1 * One + A2 * V3, V2 = Two + A2 * One + A3 * V3;
        One = 2.f * V1 - One;
        Two = 2.f * V2 - Two;
        return {V1, V2};
    }
    float K = 1.f, A1 = 1.f, A2 = 0.f, A3 = 0.f, One = 0.f, Two = 0.f;
};

// Slow unrepeating movement around zero, mostly within -1 to 1.
struct FWander
{
    float Aim = 0.f, Half = 0.f, Value = 0.f, Left = 0.f;
    float Step(FRandom& Dice, float Seconds, float Pace)
    {
        Left -= Seconds;
        if (Left <= 0.f)
        {
            Aim = Dice.Noise() + Dice.Noise();
            Left = Dice.In(.4f, 1.6f) / Pace;
        }
        const float Ease = std::min(1.f, Seconds * Pace * 3.f);
        Half += (Aim - Half) * Ease;
        return Value += (Half - Value) * Ease;
    }
};

// What there is to hear now. Shares run from 0 to 1.
struct FAir
{
    float Rain = 0.f;
    float Snow = 0.f;
    float SnowCover = 0.f;
    float Dripping = 0.f; // Wet surroundings above freezing.
    float Wetness = 0.f;  // Of the ground: drops land in puddles.
    float Wind = 0.f;     // Metres per second with the present gust.
    float WindSide = 0.f; // -1 when it comes from the left, 1 from the right.
    float Roofed = 0.f;
    float Crackle = 0.f;  // Charge gathering before a strike, already fallen off with distance.
    float CrackleSide = 0.f;
    float Volume = 1.f;
    bool bHeld = false; // Everything stops where it is and later continues.
};

struct FThunder
{
    float Metres = 1000.f;
    float Power = 1.f;
    float Side = 0.f; // -1 left, 1 right.
    std::uint32_t Seed = 1;
};

class FSynth
{
public:
    static constexpr int Bolts = 4;

    FSynth(float InRate, std::uint32_t Seed) : Rate(std::max(8000.f, InRate)), Dice(Seed)
    {
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            // Unequal ears keep the roof from ringing like one plate.
            const float Detune = Ear ? 1.07f : .96f;
            for (int Band = 0; Band < RoofBands; ++Band)
                RoofFilter[Ear][Band].Tune(RoofHz[Band] * Detune, RoofResonance[Band], Rate);
        }
        for (auto& Point : Drips)
        {
            Point.Hz = Dice.In(620.f, 1700.f);
            Point.Side = Dice.In(-.85f, .85f);
            Point.Level = Dice.In(.35f, 1.f);
            Point.Left = Dice.In(0.f, 1.5f);
        }
        for (int Line = 0; Line < Echoes; ++Line)
        {
            const float Seconds[Echoes] = {.083f, .127f, .179f, .233f, .311f, .397f};
            Echo[Line].assign(static_cast<std::size_t>(Seconds[Line] * Rate), 0.f);
        }
        Ahead.assign(2 * static_cast<std::size_t>(std::max(16.f, .002f * Rate)), 0.f);
    }

    void Set(const FAir& Air)
    {
        const float Values[Controls] = {Air.Rain, Air.Snow, Air.SnowCover, Air.Dripping, Air.Wetness, Air.Wind,
            Air.WindSide, Air.Roofed, Air.Crackle, Air.CrackleSide, Air.Volume, Air.bHeld ? 0.f : 1.f};
        for (int Index = 0; Index < Controls; ++Index) Wanted[Index].store(Values[Index], std::memory_order_relaxed);
    }

    // Start one thunder now. False when every voice is still rolling. Lightning is at least
    // ten seconds apart, so that only happens while someone is trying effects by hand.
    bool Strike(const FThunder& Thunder)
    {
        for (auto& Bolt : Sky)
            if (Bolt.State.load(std::memory_order_acquire) == EBolt::Free)
            {
                Shape(Bolt, Thunder);
                Bolt.State.store(EBolt::Ready, std::memory_order_release);
                return true;
            }
        return false;
    }

    // True while any thunder or its echo can still be heard.
    bool Rolling() const
    {
        for (const auto& Bolt : Sky)
            if (Bolt.State.load(std::memory_order_acquire) != EBolt::Free) return true;
        return bEchoing.load(std::memory_order_relaxed);
    }

    void Render(float* Stereo, int Frames)
    {
        while (Frames > 0)
        {
            const int Count = std::min(Frames, Block);
            RenderBlock(Stereo, Count);
            Stereo += 2 * Count;
            Frames -= Count;
        }
    }

private:
    static constexpr int Block = 32;
    static constexpr int RainBands = 4, RoofBands = 5, WindBands = 4, Echoes = 6;
    static constexpr int MaxDrops = 40, MaxEvents = 4096;
    static constexpr float RoofHz[RoofBands] = {165.f, 290.f, 510.f, 930.f, 2300.f};
    static constexpr float RoofResonance[RoofBands] = {2.f, 2.2f, 2.f, 1.5f, .8f};
    enum EControl
    {
        Rain, Snow, SnowCover, Dripping, Wetness, Wind, WindSide, Roofed, Crackle, CrackleSide, Volume, Running,
        Controls
    };
    enum class EBolt : int { Free, Ready, Rolling };
    enum class EDrop { Leaf, Soil, Puddle, Ice, Roof, Drip, Spark };
    using FEars = float[2][Block];

    // A tone that starts silent, rings and dies.
    struct FTone
    {
        float Sine = 0.f, Cosine = 0.f, Turn = 0.f, Keep = 0.f, Rise = 0.f, C = 0.f, S = 0.f;
        int Wait = 0;
        bool Live() const { return Wait > 0 || Sine * Sine + Cosine * Cosine > 1e-11f; }
        void Aim()
        {
            C = Keep * std::cos(Turn);
            S = Keep * std::sin(Turn);
        }
    };
    struct FDrop
    {
        std::array<FTone, 3> Tones;
        float Left = 0.f, Right = 0.f;
        bool bLive = false, bUnderRoof = false;
    };
    struct FDripPoint
    {
        float Hz = 1000.f, Side = 0.f, Level = 1.f, Left = 0.f;
    };
    // Any number of pressure waves is one running level and one running slope.
    struct FEvent
    {
        int At = 0;
        float Level[2] = {}, Slope[2] = {};
    };
    struct FCrack
    {
        int At = 0;
        float Level = 0.f, Hz = 0.f, Keep = 0.f;
    };
    struct FBolt
    {
        std::atomic<EBolt> State{EBolt::Free};
        std::array<FEvent, MaxEvents> Events;
        std::array<FCrack, 6> Cracks;
        int Count = 0, CrackCount = 0, TearEnd = 0, BoomAt = 0;
        float Metres = 0.f, Closeness = 0.f, Gain = 0.f, Balance[2] = {1.f, 1.f};
        // Audio thread only.
        int Cursor = 0, CrackCursor = 0, Sample = 0;
        double Level[2] = {}, Slope[2] = {};
        float Envelope = 0.f, CrackNow = 0.f, CrackHz = 0.f, CrackKeep = 0.f, Boom = 0.f;
        FFilter Air[2], Soft[2], Rumble[2], Floor[2], Snap[2], Tear[2], Deep[2];
    };

    float Rate;
    FRandom Dice;
    std::array<std::atomic<float>, Controls> Wanted{};
    std::array<float, Controls> Now{};

    FFilter RainFilter[2][RainBands], RoarFilter[2], RoofFilter[2][RoofBands];
    FFilter WindFilter[2][WindBands], HowlFilter[2][2];
    FFilter SnowFilter[2], CoverFilter[2], RoofedSky[2];
    FWander Sheets[2], Stir[2][WindBands], Drift[2], Moan[2];
    FFilter FizzFilter;
    float Flutter[2] = {}, Fizzing = 0.f;
    std::array<FDrop, MaxDrops> Drops;
    std::array<FDripPoint, 6> Drips;
    int SpareDrop = 0;
    float NextDrop = 0.f, NextKnock = 0.f, NextSpark = 0.f;
    int SparksLeft = 0;

    std::array<FBolt, Bolts> Sky;
    std::vector<float> Echo[Echoes];
    std::size_t EchoAt[Echoes] = {};
    float EchoTone[Echoes] = {}, EchoLevel = 0.f;
    std::atomic<bool> bEchoing{false};

    std::vector<float> Ahead;
    std::size_t AheadAt = 0;
    int PeakHold = 0;
    float PeakGain = 1.f, OutGain = 1.f, Rumbling[2] = {};

    float Ease(float Seconds, int Count) const { return 1.f - std::exp(-static_cast<float>(Count) / (Seconds * Rate)); }

    void RenderBlock(float* Stereo, int Count)
    {
        // How quickly each control follows, in seconds, in the order of EControl.
        static constexpr float Follow[Controls] = {.6f, .6f, 1.f, 1.f, 1.f, .12f, .4f, .16f, .15f, .2f, .08f, .05f};
        const float Before = Now[Volume] * Now[Running];
        for (int Index = 0; Index < Controls; ++Index)
            Now[Index] += (Wanted[Index].load(std::memory_order_relaxed) - Now[Index]) * Ease(Follow[Index], Count);
        if (Now[Running] < .001f && Wanted[Running].load(std::memory_order_relaxed) == 0.f)
        {
            // Held: thunder waits at the same sample until time runs again.
            std::fill(Stereo, Stereo + 2 * Count, 0.f);
            return;
        }
        const float After = Now[Volume] * Now[Running];

        FEars Open = {}, Close = {}, Thunder = {};
        const float Seconds = static_cast<float>(Count) / Rate;
        const float Frozen = Now[Rain] + Now[Snow] > .001f
            ? 2.f * std::min(Now[Rain], Now[Snow]) / (Now[Rain] + Now[Snow]) : 0.f;
        // Soft flakes and lying snow swallow sound. The frozen half of sleet makes it.
        const float Hush = std::min(1.f, std::max(Now[Snow] * (1.f - Frozen) * 1.2f, .6f * Now[SnowCover]));
        const float Fall = std::min(1.f, Now[Rain] + .5f * Frozen * Now[Snow]);
        RainBed(Open, Count, Seconds, Fall, Frozen);
        WindBed(Open, Count, Seconds);
        RoofBed(Close, Count, Fall);
        SpawnDrops(Count, Seconds, Fall, Frozen);
        RingDrops(Open, Close, Count);
        Fizz(Open, Count);
        const bool bStorm = ThunderRoll(Thunder, Count);

        const float Cover = Now[Roofed];
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            SnowFilter[Ear].Tune(3200.f, .6f, Rate);
            CoverFilter[Ear].Tune(Between(16000.f, 1500.f, std::sqrt(Cover)), .6f, Rate);
            if (bStorm) RoofedSky[Ear].Tune(Between(16000.f, 2200.f, std::sqrt(Cover)), .6f, Rate);
        }
        const std::size_t Length = Ahead.size() / 2;
        const float Catch = 1.f - std::exp(-6.f / static_cast<float>(Length));
        const float Recover = Ease(.3f, 1), Subsonic = Ease(1.f / (2.f * Pi * 24.f), 1);
        for (int Index = 0; Index < Count; ++Index)
        {
            float Ears[2];
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                // Neither ear hears a storm entirely alone.
                const float Raw = Open[Ear][Index] + .12f * Open[1 - Ear][Index];
                const float Quiet = Between(Raw, SnowFilter[Ear].Low(Raw), .65f * Hush) * (1.f - .3f * Hush);
                const float Muffled = CoverFilter[Ear].Low(Quiet);
                // The sides of a shelter stay open, so a little clear sound comes round.
                const float Outside = Between(Quiet, .5f * Muffled + .07f * Quiet, Cover);
                float Boom = Thunder[Ear][Index];
                if (bStorm) Boom = Between(Boom, .75f * RoofedSky[Ear].Low(Boom), Cover);
                const float Gain = Between(Before, After, static_cast<float>(Index + 1) / static_cast<float>(Count));
                const float Sum = (Outside + Close[Ear][Index] + Boom) * Gain;
                Rumbling[Ear] += (Sum - Rumbling[Ear]) * Subsonic;
                Ears[Ear] = Sum - Rumbling[Ear];
            }
            // Turn down shortly before a peak leaves, then recover slowly. Both ears share
            // one gain so the picture does not swing.
            constexpr float Ceiling = .86f;
            const float Peak = std::max(std::fabs(Ears[0]), std::fabs(Ears[1]));
            const float Needed = Peak > Ceiling ? Ceiling / Peak : 1.f;
            if (Needed <= PeakGain)
            {
                PeakGain = Needed;
                PeakHold = static_cast<int>(Length);
            }
            else if (--PeakHold <= 0) PeakGain += (Needed - PeakGain) * Recover;
            OutGain += (PeakGain - OutGain) * Catch;
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                float& Slot = Ahead[2 * AheadAt + static_cast<std::size_t>(Ear)];
                const float Out = Slot * OutGain, Size = std::fabs(Out);
                Slot = Ears[Ear];
                Stereo[2 * Index + Ear] = Size <= .9f ? Out
                    : std::copysign(.9f + .08f * std::tanh((Size - .9f) / .08f), Out);
            }
            AheadAt = (AheadAt + 1) % Length;
        }
    }

    // ---- Rain ----

    void RainBed(FEars& Out, int Count, float Seconds, float Fall, float Frozen)
    {
        for (auto& Sheet : Sheets) Sheet.Step(Dice, Seconds, .35f);
        if (Fall < .002f) return;
        // Heavier rain has bigger drops, so its weight moves down while hits multiply.
        const float Heavy = Share(.45f, 1.f, Fall);
        const float Total = Decibels(Between(-53.f, -33.f, std::pow(Fall, .55f))) * Share(0.f, .06f, Fall)
            * Between(1.f, 1.35f, Frozen);
        const float Hz[RainBands] = {760.f, 1900.f, 4700.f, 10500.f};
        const float Hits[RainBands] = {2400.f, 4600.f, 8500.f, 12000.f};
        const float Level[RainBands] = {Between(.24f, .62f, Heavy) * Between(1.f, .5f, Frozen),
            Between(.42f, .62f, Heavy) * Between(1.f, .7f, Frozen), Between(.66f, .58f, Heavy),
            Between(.72f, .46f, Heavy) * Between(1.f, 1.6f, Frozen)};
        const float Crowd = std::pow(Fall, 1.7f);
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            const float Swell = Total * std::exp(.18f * Sheets[Ear].Value);
            for (int Band = 0; Band < RainBands; ++Band)
            {
                auto& Filter = RainFilter[Ear][Band];
                Filter.Tune(Hz[Band], .62f, Rate);
                const float Chance = std::min(1.f, Hits[Band] * Crowd / Rate);
                // A band passes only its own width of a hit's energy.
                const float Width = std::sqrt(Rate / (2.f * Hz[Band] * 2.2f));
                const float Gain = Swell * Level[Band] * Width / std::sqrt(std::max(Chance, 1e-5f) * NearbyPower);
                for (int Index = 0; Index < Count; ++Index)
                {
                    float Hit = 0.f;
                    if (Dice.Unit() < Chance) Hit = (Dice.State & 256u ? Gain : -Gain) * Dice.Nearby();
                    Out[Ear][Index] += Filter.Band(Hit);
                }
            }
            if (Heavy > 0.f)
            {
                auto& Filter = RoarFilter[Ear];
                Filter.Tune(330.f, .55f, Rate);
                const float Gain = Swell * Heavy * 2.6f;
                for (int Index = 0; Index < Count; ++Index) Out[Ear][Index] += Filter.Band(Dice.Noise() * Gain);
            }
        }
    }

    void RoofBed(FEars& Out, int Count, float Fall)
    {
        if (Fall * Now[Roofed] < .002f) return;
        const float Total = Decibels(Between(-58.f, -41.f, std::pow(Fall, .6f))) * Now[Roofed] * Share(0.f, .06f, Fall);
        const float Chance = std::min(1.f, 2600.f * std::pow(Fall, 1.5f) / Rate);
        const float Level[RoofBands] = {.8f, 1.f, .85f, .55f, .28f};
        float Gain[RoofBands];
        for (int Band = 0; Band < RoofBands; ++Band)
            Gain[Band] = Level[Band] * Total * std::sqrt(Rate * RoofResonance[Band] / (2.f * RoofHz[Band]))
                / std::sqrt(std::max(Chance, 1e-5f) * NearbyPower);
        for (int Ear = 0; Ear < 2; ++Ear)
            for (int Index = 0; Index < Count; ++Index)
            {
                const float Hit = Dice.Unit() < Chance ? (Dice.State & 256u ? 1.f : -1.f) * Dice.Nearby() : 0.f;
                for (int Band = 0; Band < RoofBands; ++Band) Out[Ear][Index] += RoofFilter[Ear][Band].Band(Hit * Gain[Band]);
            }
    }

    void Ring(FTone& Tone, float Hz, float Milliseconds, float Level, float DelaySeconds, float RisePerSecond = 0.f)
    {
        Tone.Turn = 2.f * Pi * std::min(Hz, Rate * .42f) / Rate;
        Tone.Keep = std::exp(-1000.f / (Milliseconds * Rate));
        Tone.Rise = RisePerSecond;
        Tone.Sine = 0.f;
        Tone.Cosine = Level;
        Tone.Wait = static_cast<int>(DelaySeconds * Rate);
        Tone.Aim();
    }

    void AddDrop(EDrop Kind, float Level, float Side, float Delay, float Hz = 0.f)
    {
        Side = std::min(1.f, std::max(-1.f, Side));
        FDrop* Drop = nullptr;
        for (int Try = 0; Try < MaxDrops && !Drop; ++Try)
        {
            SpareDrop = (SpareDrop + 1) % MaxDrops;
            if (!Drops[static_cast<std::size_t>(SpareDrop)].bLive) Drop = &Drops[static_cast<std::size_t>(SpareDrop)];
        }
        if (!Drop) return;
        *Drop = {};
        Drop->bLive = true;
        const float Angle = (Side + 1.f) * Pi / 4.f;
        Drop->Left = std::cos(Angle);
        Drop->Right = std::sin(Angle);
        auto& [First, Second, Third] = Drop->Tones;
        switch (Kind)
        {
        case EDrop::Leaf:
            Ring(First, Dice.In(700.f, 2100.f), Dice.In(1.2f, 3.2f), Level, Delay);
            Ring(Second, Dice.In(3200.f, 8200.f), Dice.In(.35f, 1.1f), Level * Dice.In(.4f, 1.1f), Delay);
            break;
        case EDrop::Soil:
            Ring(First, Dice.In(170.f, 430.f), Dice.In(3.5f, 7.f), Level * 1.2f, Delay);
            Ring(Second, Dice.In(1100.f, 2800.f), Dice.In(.6f, 1.6f), Level * .7f, Delay);
            break;
        case EDrop::Puddle:
            Ring(First, Dice.In(4200.f, 9000.f), Dice.In(.3f, .8f), Level * .7f, Delay);
            // The splash traps a bubble a moment later. It rings and rises as it shrinks.
            Ring(Second, Dice.In(1100.f, 4300.f), Dice.In(4.f, 15.f), Level * Dice.In(.25f, .8f),
                Delay + Dice.In(.002f, .011f), Dice.In(2.f, 14.f));
            if (Dice.Unit() < .35f)
                Ring(Third, Dice.In(1800.f, 6200.f), Dice.In(3.f, 8.f), Level * Dice.In(.1f, .4f),
                    Delay + Dice.In(.014f, .04f), Dice.In(4.f, 20.f));
            break;
        case EDrop::Ice:
            Ring(First, Dice.In(4300.f, 10500.f), Dice.In(.5f, 1.9f), Level, Delay);
            Ring(Second, Dice.In(1900.f, 3600.f), Dice.In(.4f, 1.f), Level * .6f, Delay);
            Ring(Third, Dice.In(5200.f, 11500.f), Dice.In(.4f, 1.4f), Level * Dice.In(.15f, .5f), Delay + Dice.In(.018f, .06f));
            break;
        case EDrop::Roof:
        {
            const float Low = Dice.In(145.f, 430.f);
            Drop->bUnderRoof = true;
            Ring(First, Low, Dice.In(6.f, 17.f), Level, Delay);
            Ring(Second, Low * Dice.In(1.8f, 2.7f), Dice.In(3.f, 8.f), Level * .6f, Delay);
            Ring(Third, Dice.In(1700.f, 4200.f), Dice.In(.4f, 1.2f), Level * .45f, Delay);
            break;
        }
        case EDrop::Drip:
            Drop->bUnderRoof = true;
            Ring(First, Dice.In(3000.f, 6500.f), Dice.In(.5f, 1.4f), Level * .45f, Delay);
            Ring(Second, Hz * Dice.In(.94f, 1.07f), Dice.In(9.f, 26.f), Level, Delay + Dice.In(.004f, .009f), Dice.In(3.f, 9.f));
            Ring(Third, Hz * Dice.In(1.9f, 3.1f), Dice.In(4.f, 12.f), Level * Dice.In(.15f, .5f),
                Delay + Dice.In(.012f, .045f), Dice.In(5.f, 16.f));
            break;
        case EDrop::Spark:
            Ring(First, Dice.In(2600.f, 9500.f), Dice.In(.08f, .35f), Level, Delay);
            Ring(Second, Dice.In(1200.f, 2600.f), Dice.In(.1f, .3f), Level * .5f, Delay);
            break;
        }
    }

    void SpawnDrops(int Count, float Seconds, float Fall, float Frozen)
    {
        const float Falling = Fall * (1.f - Now[Roofed]);
        const float Any = Share(.003f, .05f, Fall);
        // Close drops in the open.
        for (NextDrop -= Seconds; NextDrop <= 0.f; )
        {
            const float PerSecond = Any * (4.f + 74.f * std::pow(Fall, .8f)) * (1.f - .8f * Now[Roofed]);
            if (Falling < .003f || PerSecond < .01f) { NextDrop = .05f; break; }
            const float Wet = Now[Wetness];
            const EDrop Kind = Dice.Unit() < Frozen ? EDrop::Ice : Dice.Unit() < .15f + .4f * Wet ? EDrop::Puddle
                : Dice.Unit() < .72f ? EDrop::Leaf : EDrop::Soil;
            const float Level = Decibels(Between(-49.f, -40.f, std::sqrt(Fall))) * std::min(6.5f, Dice.Nearby())
                * (Kind == EDrop::Ice ? 1.15f : 1.f);
            AddDrop(Kind, Level, Dice.In(-.95f, .95f), static_cast<float>(Count) / Rate + NextDrop);
            NextDrop += Dice.Wait(PerSecond);
        }
        // Drops on the roof overhead.
        for (NextKnock -= Seconds; NextKnock <= 0.f; )
        {
            const float PerSecond = Any * Now[Roofed] * (5.f + 60.f * Fall);
            if (PerSecond < .01f) { NextKnock = .05f; break; }
            AddDrop(Dice.Unit() < Frozen ? EDrop::Ice : EDrop::Roof, Decibels(Between(-46.f, -37.f, std::sqrt(Fall))) * Now[Roofed]
                * std::min(5.f, Dice.Nearby()), Dice.In(-.8f, .8f), static_cast<float>(Count) / Rate + NextKnock);
            NextKnock += Dice.Wait(PerSecond);
        }
        // A few places drip in their own steady time: eaves while it rains, leaves after.
        const float Runoff = std::max(Now[Roofed] * Share(.02f, .5f, Fall), .32f * Share(DryGround, 1.f, Now[Dripping]));
        for (auto& Point : Drips)
        {
            Point.Left -= Seconds * Runoff * (1.f + 2.4f * Fall);
            if (Point.Left > 0.f) continue;
            const float Level = Decibels(Between(-34.f, -31.f, Now[Roofed])) * Point.Level * Dice.In(.6f, 1.2f);
            if (Runoff > .002f) AddDrop(EDrop::Drip, Level, Point.Side, 0.f, Point.Hz);
            Point.Left += Dice.In(.75f, 1.35f) * (Dice.Unit() < .15f ? .3f : 1.f);
        }
        // Before a strike, sparks jump in short ragged bursts.
        if (Now[Crackle] > .001f)
            for (NextSpark -= Seconds; NextSpark <= 0.f; )
            {
                if (SparksLeft <= 0) SparksLeft = static_cast<int>(Dice.In(2.f, 5.f + 22.f * Now[Crackle]));
                AddDrop(EDrop::Spark, std::sqrt(Now[Crackle]) * Decibels(-15.f) * std::min(4.f, Dice.Nearby()) * .5f,
                    Now[CrackleSide] + Dice.In(-.1f, .1f), static_cast<float>(Count) / Rate + NextSpark);
                NextSpark += --SparksLeft > 0 ? Dice.In(.0006f, .009f) : Dice.Wait(1.5f + 7.f * Now[Crackle]);
            }
    }

    void RingDrops(FEars& Open, FEars& Close, int Count)
    {
        for (auto& Drop : Drops)
        {
            if (!Drop.bLive) continue;
            float Mono[Block] = {};
            bool bLive = false;
            for (auto& Tone : Drop.Tones)
            {
                if (!Tone.Live()) continue;
                int Index = std::min(Tone.Wait, Count);
                Tone.Wait -= Index;
                for (; Index < Count; ++Index)
                {
                    const float Next = Tone.Sine * Tone.C + Tone.Cosine * Tone.S;
                    Tone.Cosine = Tone.Cosine * Tone.C - Tone.Sine * Tone.S;
                    Tone.Sine = Next;
                    Mono[Index] += Next;
                }
                if (Tone.Rise > 0.f && Tone.Wait <= 0)
                {
                    Tone.Turn = std::min(2.6f, Tone.Turn * (1.f + Tone.Rise * static_cast<float>(Count) / Rate));
                    Tone.Aim();
                }
                bLive = true;
            }
            Drop.bLive = bLive;
            if (!bLive) continue;
            auto& Out = Drop.bUnderRoof ? Close : Open;
            for (int Index = 0; Index < Count; ++Index)
            {
                Out[0][Index] += Mono[Index] * Drop.Left;
                Out[1][Index] += Mono[Index] * Drop.Right;
            }
        }
    }

    // Charge leaking into the air from a tree about to be struck: a thin uneven hiss.
    void Fizz(FEars& Out, int Count)
    {
        if (Now[Crackle] < .001f) return;
        FizzFilter.Tune(6200.f, .9f, Rate);
        const float Shiver = Ease(.006f, 1), Gain = Now[Crackle] * Now[Crackle] * Decibels(-31.f);
        const float Angle = (.85f * std::min(1.f, std::max(-1.f, Now[CrackleSide])) + 1.f) * Pi / 4.f;
        const float Ears[2] = {std::cos(Angle), std::sin(Angle)};
        for (int Index = 0; Index < Count; ++Index)
        {
            Fizzing += (Dice.Noise() - Fizzing) * Shiver;
            const float Hiss = FizzFilter.Band(Dice.Noise()) * std::fabs(Fizzing) * 24.f * Gain;
            for (int Ear = 0; Ear < 2; ++Ear) Out[Ear][Index] += Hiss * Ears[Ear];
        }
    }

    // ---- Wind ----

    void WindBed(FEars& Out, int Count, float Seconds)
    {
        const float Speed = Now[Wind], Blow = std::max(0.f, Speed - StillAir) / 11.3f;
        if (Blow <= 0.f) return;
        const float Total = Decibels(-37.f);
        const float Gale = Share(9.f, 17.f, Speed);
        // Deep roar, body, branches, leaves. Leaves speak first and the roar comes last.
        const float Hz[WindBands] = {58.f + 5.f * Speed, 190.f + 21.f * Speed, 760.f + 60.f * Speed, 3300.f + 130.f * Speed};
        const float Level[WindBands] = {1.25f * std::pow(Blow, 1.7f), 1.3f * std::pow(Blow, 1.25f),
            .42f * std::pow(Blow, .95f), .15f * std::pow(Blow, .65f)};
        const float Pace[WindBands] = {.7f, 1.1f, 1.8f, 3.2f};
        const float Depth[WindBands] = {.32f, .34f, .4f, .5f};
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            const float Lean = 1.f + .28f * Now[WindSide] * (Ear ? 1.f : -1.f);
            const float Bend = std::exp(.16f * Drift[Ear].Step(Dice, Seconds, .9f));
            float Gain[WindBands];
            for (int Band = 0; Band < WindBands; ++Band)
            {
                WindFilter[Ear][Band].Tune(Hz[Band] * Bend, Band == 0 ? .6f : .7f, Rate);
                Gain[Band] = Total * Lean * Level[Band] * std::exp(Depth[Band] * Stir[Ear][Band].Step(Dice, Seconds, Pace[Band]))
                    * std::sqrt(Rate / (2.f * Hz[Band])) * 1.2f;
            }
            float HowlGain[2] = {};
            if (Gale > 0.f)
                for (int Voice = 0; Voice < 2; ++Voice)
                {
                    const float Pitch = (Voice ? 1.49f : 1.f) * (232.f + 11.f * Speed)
                        * std::exp(.07f * Moan[Voice].Value + (Ear ? .006f : -.006f));
                    HowlFilter[Ear][Voice].Tune(Pitch, Voice ? 26.f : 20.f, Rate);
                    HowlGain[Voice] = Total * Gale * (Voice ? .9f : 1.9f) * std::max(0.f, 1.f + .9f * Moan[1 - Voice].Value)
                        * std::sqrt(Rate / Pitch);
                }
            // Leaves shiver a few times a second, harder in stronger wind.
            const float Shiver = Ease(.035f, 1), Shake = 8.f * std::min(1.f, .45f + .6f * Blow);
            for (int Index = 0; Index < Count; ++Index)
            {
                const float Noise = Dice.Noise(), Rustle = Dice.Noise();
                Flutter[Ear] += (Rustle - Flutter[Ear]) * Shiver;
                float Sum = WindFilter[Ear][0].Band(Noise) * Gain[0] + WindFilter[Ear][1].Band(Noise) * Gain[1]
                    + WindFilter[Ear][2].Band(Rustle) * Gain[2]
                    + WindFilter[Ear][3].Band(Rustle * std::fabs(.55f + Shake * Flutter[Ear])) * Gain[3];
                if (Gale > 0.f) Sum += HowlFilter[Ear][0].Band(Noise) * HowlGain[0] + HowlFilter[Ear][1].Band(Rustle) * HowlGain[1];
                Out[Ear][Index] += Sum;
            }
        }
        for (auto& Voice : Moan) Voice.Step(Dice, Seconds, .55f);
    }

    // ---- Thunder ----

    // Owner thread. Walk a crooked channel up from the ground and along under the cloud, and
    // note when, how loudly and how sharply each piece of it is heard.
    void Shape(FBolt& Bolt, const FThunder& Thunder)
    {
        FRandom Chance(Thunder.Seed * 2654435761u + 77u);
        const float Far = std::max(Thunder.Metres, 30.f);
        Bolt.Metres = Far;
        Bolt.Closeness = 1.f - Share(110.f, 700.f, Far);
        Bolt.Count = Bolt.CrackCount = Bolt.Cursor = Bolt.CrackCursor = Bolt.Sample = Bolt.TearEnd = Bolt.BoomAt = 0;
        Bolt.Envelope = Bolt.CrackNow = Bolt.Boom = 0.f;
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            Bolt.Level[Ear] = Bolt.Slope[Ear] = 0.;
            Bolt.Air[Ear] = Bolt.Soft[Ear] = Bolt.Rumble[Ear] = Bolt.Floor[Ear] = Bolt.Snap[Ear] = Bolt.Tear[Ear] = Bolt.Deep[Ear] = {};
        }
        // The air first tears for a tenth of a second when the channel is close.
        const float Lead = .13f * Bolt.Closeness;

        const auto Wave = [&](float Metres, float SideShare, float Seconds, float Level, float Extra)
        {
            if (Bolt.Count + 2 > MaxEvents) return;
            const float Late = std::max(0.f, (Metres - Far) / SpeedOfSound) + Extra;
            const int At = static_cast<int>((Late + Lead) * Rate);
            const int Long = std::max(3, static_cast<int>(Seconds * Rate));
            const float Angle = (std::min(1.f, std::max(-1.f, SideShare)) + 1.f) * Pi / 4.f;
            const float Ears[2] = {Level * std::cos(Angle), Level * std::sin(Angle)};
            FEvent& Start = Bolt.Events[static_cast<std::size_t>(Bolt.Count++)];
            FEvent& End = Bolt.Events[static_cast<std::size_t>(Bolt.Count++)];
            Start.At = At;
            End.At = At + Long;
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                Start.Level[Ear] = End.Level[Ear] = Ears[Ear];
                End.Slope[Ear] = 2.f * Ears[Ear] / static_cast<float>(Long);
                Start.Slope[Ear] = -End.Slope[Ear];
            }
        };
        struct FPoint { float X, Y, Z; };
        const auto Walk = [&](FPoint At, FPoint Trend, float Length, float Level, float Seconds)
        {
            FPoint Aim = Trend;
            float Straight = 0.f, Strength = 1.f;
            while (Length > 0.f && Bolt.Count + 2 <= MaxEvents)
            {
                if (Straight <= 0.f)
                {
                    // The large bends make the claps.
                    Straight = Chance.In(45.f, 210.f);
                    Strength = std::exp(.6f * (Chance.Noise() + Chance.Noise()));
                    Aim = {Trend.X + .85f * Chance.Noise(), Trend.Y + .85f * Chance.Noise(), Trend.Z + .6f * Chance.Noise()};
                }
                const float Metres = std::sqrt(At.X * At.X + At.Y * At.Y + At.Z * At.Z);
                FPoint Way = {Aim.X + .55f * Chance.Noise(), Aim.Y + .55f * Chance.Noise(), Aim.Z + .55f * Chance.Noise()};
                const float Size = std::sqrt(Way.X * Way.X + Way.Y * Way.Y + Way.Z * Way.Z) + 1e-3f;
                const float Step = Chance.In(.6f, 1.4f) * (3.5f + .0032f * Metres);
                Way = {Way.X / Size * Step, Way.Y / Size * Step, Way.Z / Size * Step};
                // A piece pointing at the listener is heard spread out and weaker.
                const float Along = std::fabs(Way.X * At.X + Way.Y * At.Y + Way.Z * At.Z) / (Metres * Step);
                const float Smear = Along * Step / SpeedOfSound;
                const float Width = Seconds * std::exp(.45f * (Chance.Noise() + Chance.Noise()));
                Wave(Metres, 1.3f * At.Y / Metres, Width + Smear,
                    Level * Strength * Step / (3.5f + .0032f * Metres) * std::pow(Far / Metres, .8f) * Width / (Width + Smear), 0.f);
                if (At.Z > 40.f || Way.Z > 0.f) At.Z += Way.Z;
                At.X += Way.X;
                At.Y += Way.Y;
                Length -= Step;
                Straight -= Step;
            }
            return At;
        };
        // Nearby pieces crackle. Seen from far away the same channel is one slower push.
        const float Push = Between(.0042f, .0021f, Bolt.Closeness) * (.7f + .5f * Thunder.Power);
        const float Ceiling = Chance.In(1700.f, 3200.f);
        const FPoint Cloud = Walk({Far, 0.f, 2.f}, {0.f, 0.f, 1.f}, Ceiling, 1.f, Push);
        const float Turn = Chance.In(0.f, 2.f * Pi);
        Walk(Cloud, {std::cos(Turn), std::sin(Turn), .12f}, Chance.In(1800.f, 4200.f), .8f, Push * 1.5f);
        Walk({Cloud.X, Cloud.Y, Cloud.Z * .8f}, {-std::cos(Turn), -std::sin(Turn), .2f}, Chance.In(700.f, 2200.f), .55f, Push * 1.3f);
        for (int Branch = 0; Branch < 4; ++Branch)
        {
            const float Way = Chance.In(0.f, 2.f * Pi);
            Walk({Far, 0.f, Chance.In(60.f, .7f * Ceiling)}, {std::cos(Way), std::sin(Way), -.45f}, Chance.In(90.f, 420.f), .4f, Push * .5f);
        }
        // The channel lights up again a few times along the same path.
        const int First = Bolt.Count;
        const int Repeats = 1 + static_cast<int>(Chance.In(0.f, 2.99f));
        float Again = 0.f;
        for (int Repeat = 0; Repeat < Repeats; ++Repeat)
        {
            Again += Chance.In(.045f, .13f);
            const float Fade = Chance.In(.35f, .8f);
            for (int Index = 0; Index < First && Index < 260 && Bolt.Count + 2 <= MaxEvents; ++Index)
            {
                FEvent Copy = Bolt.Events[static_cast<std::size_t>(Index)];
                Copy.At += static_cast<int>(Again * Rate);
                for (int Ear = 0; Ear < 2; ++Ear)
                {
                    Copy.Level[Ear] *= Fade;
                    Copy.Slope[Ear] *= Fade;
                }
                Bolt.Events[static_cast<std::size_t>(Bolt.Count++)] = Copy;
            }
        }
        // The chest-deep push behind a close crack.
        if (Bolt.Closeness > 0.f)
            for (int Index = 0; Index < 5; ++Index)
                Wave(Far, Chance.In(-.3f, .3f), Chance.In(.018f, .04f), 9.f * Bolt.Closeness * std::pow(.72f, static_cast<float>(Index)),
                    .02f + static_cast<float>(Index) * Chance.In(.05f, .1f));
        // Left alone, the first clap is a hundred times louder than the roll behind it, and
        // everything after it is lost. Level the whole roll, let it fade steadily, and keep
        // the claps by making each moment stand out from the second around it.
        constexpr int Spans = 320;
        const float SpanFrames = .06f * Rate;
        std::array<float, Spans> Energy{}, Around{};
        const auto SpanOf = [&](int At) { return static_cast<std::size_t>(std::min(Spans - 1, static_cast<int>(static_cast<float>(At) / SpanFrames))); };
        for (int Index = 0; Index < Bolt.Count; Index += 2)
        {
            const FEvent& Start = Bolt.Events[static_cast<std::size_t>(Index)];
            const float Long = static_cast<float>(Bolt.Events[static_cast<std::size_t>(Index) + 1].At - Start.At);
            Energy[SpanOf(Start.At)] += (Start.Level[0] * Start.Level[0] + Start.Level[1] * Start.Level[1]) * Long;
        }
        for (int Index = 0; Index < Spans; ++Index)
        {
            float Sum = 0.f, Weight = 0.f;
            for (int Near = std::max(0, Index - 9); Near <= std::min(Spans - 1, Index + 9); ++Near)
            {
                const float Weigh = 10.f - std::fabs(static_cast<float>(Near - Index));
                Sum += Weigh * Energy[static_cast<std::size_t>(Near)];
                Weight += Weigh;
            }
            Around[static_cast<std::size_t>(Index)] = Sum / Weight;
        }
        const float Most = *std::max_element(Around.begin(), Around.end());
        const float Distant = Share(300.f, 5500.f, Far);
        const float Swell = .012f + 1.1f * Distant, Fade = Between(Between(2.3f, 4.2f, Distant), 1.9f, Bolt.Closeness);
        for (int Index = 0; Index < Bolt.Count; ++Index)
        {
            // Both halves of a wave take the gain of its start, so it still ends at silence.
            FEvent& Event = Bolt.Events[static_cast<std::size_t>(Index)];
            const int At = Bolt.Events[static_cast<std::size_t>(Index & ~1)].At;
            const float Late = std::max(0.f, static_cast<float>(At) / Rate - Lead);
            const float Local = std::max(Around[SpanOf(At)], 1e-5f * Most);
            const float Lift = std::sqrt(Most / Local) * std::pow(std::min(5.f, Energy[SpanOf(At)] / Local) + .02f, .4f)
                * std::exp(-Late / Fade) * std::pow(1.f - std::exp(-(Late + .0015f) / Swell), 1.f + .6f * Distant);
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                Event.Level[Ear] *= Lift;
                Event.Slope[Ear] *= Lift;
            }
        }
        std::sort(Bolt.Events.begin(), Bolt.Events.begin() + Bolt.Count,
            [](const FEvent& A, const FEvent& B) { return A.At < B.At; });

        // Between events the waves are straight lines, so the loudest moment is at an event.
        double Level[2] = {}, Slope[2] = {}, Loudest = 1e-6;
        int Last = 0;
        for (int Index = 0; Index < Bolt.Count; ++Index)
        {
            const FEvent& Event = Bolt.Events[static_cast<std::size_t>(Index)];
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                Level[Ear] += Slope[Ear] * (Event.At - Last);
                Loudest = std::max(Loudest, std::fabs(Level[Ear]));
                Level[Ear] += static_cast<double>(Event.Level[Ear]);
                Slope[Ear] += static_cast<double>(Event.Slope[Ear]);
                Loudest = std::max(Loudest, std::fabs(Level[Ear]));
            }
            Last = Event.At;
        }
        // Real loudness spans far more than speakers can. Keep the order, narrow the range.
        const float Away = std::log10(std::max(Far, 90.f) / 90.f);
        Bolt.Gain = Decibels(1.f - 4.8f * Away) * (.5f + .5f * Thunder.Power) / static_cast<float>(Loudest);
        const float Angle = (.65f * std::min(1.f, std::max(-1.f, Thunder.Side)) + 1.f) * Pi / 4.f;
        Bolt.Balance[0] = std::cos(Angle) * 1.4142f;
        Bolt.Balance[1] = std::sin(Angle) * 1.4142f;

        if (Bolt.Closeness > 0.f)
        {
            Bolt.TearEnd = static_cast<int>(Lead * Rate);
            Bolt.BoomAt = Bolt.TearEnd + static_cast<int>(.03f * Rate);
            float At = Lead, Loud = .85f * Bolt.Closeness;
            const int Total = 2 + static_cast<int>(Chance.In(0.f, 3.99f));
            for (int Index = 0; Index < Total; ++Index)
            {
                Bolt.Cracks[static_cast<std::size_t>(Bolt.CrackCount++)] = {static_cast<int>(At * Rate), Loud,
                    Chance.In(2300.f, 4300.f), std::exp(-1.f / (Chance.In(.018f, .06f) * Rate))};
                At += Chance.In(.035f, .16f);
                Loud *= Chance.In(.5f, .95f);
            }
        }
    }

    bool ThunderRoll(FEars& Out, int Count)
    {
        bool bAny = false;
        FEars Dry = {};
        for (auto& Bolt : Sky)
        {
            EBolt State = Bolt.State.load(std::memory_order_acquire);
            if (State == EBolt::Free) continue;
            if (State == EBolt::Ready) Bolt.State.store(EBolt::Rolling, std::memory_order_relaxed);
            bAny = true;
            if (!RollBolt(Bolt, Dry, Count)) Bolt.State.store(EBolt::Free, std::memory_order_release);
        }
        if (!bAny && EchoLevel < 1e-5f)
        {
            bEchoing.store(false, std::memory_order_relaxed);
            return false;
        }
        // Hills, trees and cloud return the sound for a few seconds, duller each time.
        const float Damp = Ease(1.f / (2.f * Pi * 850.f), 1), Fade = Ease(.4f, 1);
        for (int Index = 0; Index < Count; ++Index)
        {
            float Taps[Echoes], Sum = 0.f;
            for (int Line = 0; Line < Echoes; ++Line)
            {
                EchoTone[Line] += (Echo[Line][EchoAt[Line]] - EchoTone[Line]) * Damp;
                Taps[Line] = EchoTone[Line];
                Sum += Taps[Line];
            }
            for (int Line = 0; Line < Echoes; ++Line)
            {
                Echo[Line][EchoAt[Line]] = .4f * Dry[Line & 1][Index] + .86f * (Taps[Line] - Sum * (2.f / Echoes));
                if (++EchoAt[Line] == Echo[Line].size()) EchoAt[Line] = 0;
            }
            const float Left = Taps[0] - Taps[2] + Taps[4], Right = Taps[1] - Taps[3] + Taps[5];
            EchoLevel += (std::fabs(Left) + std::fabs(Right) - EchoLevel) * Fade;
            Out[0][Index] = Dry[0][Index] + .42f * Left;
            Out[1][Index] = Dry[1][Index] + .42f * Right;
        }
        bEchoing.store(true, std::memory_order_relaxed);
        return true;
    }

    bool RollBolt(FBolt& Bolt, FEars& Out, int Count)
    {
        const float Travelled = Bolt.Metres + SpeedOfSound * static_cast<float>(Bolt.Sample) / Rate;
        const float Bright = 1700.f * std::pow(1000.f / Travelled, .75f);
        const float Smooth = Ease(.009f, 1), Settle = Ease(.15f, 1), BoomKeep = std::exp(-1.f / (1.05f * Rate));
        const bool bNear = Bolt.Closeness > 0.f;
        for (int Ear = 0; Ear < 2; ++Ear)
        {
            Bolt.Air[Ear].Tune(std::min(17000.f, Bright), .55f, Rate);
            Bolt.Soft[Ear].Tune(std::min(17000.f, Bright * 2.6f), .55f, Rate);
            Bolt.Rumble[Ear].Tune(std::min(260.f, 60.f + .15f * Bright), .5f, Rate);
            Bolt.Floor[Ear].Tune(42.f, .7f, Rate);
            if (bNear)
            {
                Bolt.Snap[Ear].Tune(std::max(500.f, Bolt.CrackHz), .75f, Rate);
                Bolt.Tear[Ear].Tune(3900.f, .7f, Rate);
                Bolt.Deep[Ear].Tune(62.f, .8f, Rate);
            }
        }
        // The pitch of a crack falls while it fades.
        Bolt.CrackHz *= std::exp(-static_cast<float>(Count) / (.06f * Rate));
        for (int Index = 0; Index < Count; ++Index, ++Bolt.Sample)
        {
            while (Bolt.Cursor < Bolt.Count && Bolt.Events[static_cast<std::size_t>(Bolt.Cursor)].At <= Bolt.Sample)
            {
                const FEvent& Event = Bolt.Events[static_cast<std::size_t>(Bolt.Cursor++)];
                for (int Ear = 0; Ear < 2; ++Ear)
                {
                    Bolt.Level[Ear] += static_cast<double>(Event.Level[Ear]);
                    Bolt.Slope[Ear] += static_cast<double>(Event.Slope[Ear]);
                }
            }
            while (Bolt.CrackCursor < Bolt.CrackCount && Bolt.Cracks[static_cast<std::size_t>(Bolt.CrackCursor)].At <= Bolt.Sample)
            {
                const FCrack& Crack = Bolt.Cracks[static_cast<std::size_t>(Bolt.CrackCursor++)];
                Bolt.CrackNow = std::max(Bolt.CrackNow, Crack.Level);
                Bolt.CrackHz = Crack.Hz;
                Bolt.CrackKeep = Crack.Keep;
            }
            if (bNear && Bolt.Sample == Bolt.BoomAt) Bolt.Boom = .5f * Bolt.Closeness;
            const float Waves[2] = {static_cast<float>(Bolt.Level[0]) * Bolt.Gain, static_cast<float>(Bolt.Level[1]) * Bolt.Gain};
            const float Size = .5f * (std::fabs(Waves[0]) + std::fabs(Waves[1]));
            Bolt.Envelope += (Size - Bolt.Envelope) * (Size > Bolt.Envelope ? Smooth : Settle);
            // Ripping cloth: separate snaps that crowd together until the crack.
            float Rip = 0.f;
            if (Bolt.Sample < Bolt.TearEnd)
            {
                const float Along = static_cast<float>(Bolt.Sample) / static_cast<float>(Bolt.TearEnd);
                if (Dice.Unit() < Between(.004f, .09f, Along * Along))
                    Rip = Dice.Noise() * Between(.5f, 2.6f, Along * Along) * Bolt.Closeness;
            }
            // Low sound reaches both ears nearly alike.
            const float Both = .8f * Dice.Noise();
            for (int Ear = 0; Ear < 2; ++Ear)
            {
                Bolt.Level[Ear] += Bolt.Slope[Ear];
                // Scattered sound fills the gaps between the waves.
                const float Noise = Both + .6f * Dice.Noise();
                const float Fill = Bolt.Rumble[Ear].Band(Noise) * Bolt.Envelope * 6.f;
                const float Sum = Waves[Ear] + Fill;
                float Heard = .8f * Bolt.Air[Ear].Low(Sum) + .2f * Bolt.Soft[Ear].Low(Sum);
                if (bNear)
                    Heard += Bolt.Snap[Ear].Band(Noise * Bolt.CrackNow) * 2.2f + Bolt.Tear[Ear].Band(Rip)
                        + Bolt.Deep[Ear].Low(Noise) * Bolt.Boom * 9.f;
                // Speakers only waste themselves on what lies below.
                Out[Ear][Index] += Bolt.Floor[Ear].High(Heard) * Bolt.Balance[Ear];
            }
            Bolt.CrackNow *= Bolt.CrackKeep;
            Bolt.Boom *= BoomKeep;
        }
        return Bolt.Cursor < Bolt.Count || Bolt.Envelope > 1e-5f || Bolt.Boom > 1e-4f;
    }
};
}
