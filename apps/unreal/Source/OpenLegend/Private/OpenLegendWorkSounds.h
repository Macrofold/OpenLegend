// How work looks and sounds, and the sounds themselves.
//
// The bundled world decides which work makes which sound, movement and pieces. This module
// only reads that choice from the packaged Work.json. Never name a tree or an axe here.
#pragma once

#include "CoreMinimal.h"
#include "OpenLegendJson.h"
#include "UObject/StrongObjectPtr.h"

class AActor;
class UAudioComponent;
class USoundWave;

namespace OpenLegend
{
    // What one blow does at the point where it lands.
    struct FWorkBlow
    {
        // The public event that reports it, where there is one.
        FString Event;
        FString Sound, Caption;
        double Volume = 1, Range = 30;
        FString Piece;
        int32 Pieces = 0;
        TOptional<FLinearColor> Dust;
        double DustMetres = 0;

        void Read(const FObject& Row);
    };

    // Part of a released clip, played down for the blow and backwards to lift again.
    struct FWorkMovement
    {
        FString Clip;
        double Raised = 0, Struck = 0;
        // How steeply the tool points up at each end, in degrees above the level.
        double HaftRaised = 0, HaftStruck = 0;
        // Swings round from the side instead of down.
        bool bSweeps = false;
    };

    struct FWorkKind : FWorkBlow
    {
        FWorkMovement Movement;
        // One whole stroke at the world's usual pace.
        double Seconds = 1.2;
        // Metres above the ground where the tool lands, on a target that is tall enough.
        double Rise = .5;
        bool bLoops = false, bGlows = false;
    };

    // How the small pieces of one material fly.
    struct FWorkPiece
    {
        double MinMetres = .03, MaxMetres = .08, Speed = 2, Seconds = 1.5;
        bool bDrifts = false;
    };

    class FWorkLooks
    {
    public:
        void Load(const FObject& Work);
        // Null when the world has no look for this target.
        const FWorkKind* Kind(const FString& Appearance, const FString& ToolLook) const;
        // Which modelled tool to hold for an item. Empty for bare hands and for anything unknown.
        FString ToolLook(const FString& Item) const;
        const FWorkPiece* Piece(const FString& Name) const { return Pieces.Find(Name); }

        FWorkBlow Cracks, Rushes, Lands;

    private:
        TWireStringMap<FWorkKind> Kinds;
        TWireStringMap<FWorkPiece> Pieces;
        // Appearance or item, then what it means. A `*` stands for any text.
        TArray<TPair<FString, TWireStringMap<FString>>> Targets;
        TArray<TPair<FString, FString>> Tools;
    };

    // Plays short sounds at places in the world, below any voice.
    //
    // Distance and direction are measured from the player's character, since a camera high
    // above would otherwise make nearby work faint. Voices follow the same rule.
    class FWorkSounds
    {
    public:
        void Load(const FObject& Sounds);
        // Skips the start of the sound when StartSeconds is above zero.
        void Play(AActor& Owner, const FString& Name, const FVector& At, double Volume, double RangeMetres, double StartSeconds = 0);
        // Starts or moves one lasting sound. Repeat it for as long as the sound should last.
        void Keep(AActor& Owner, const FString& Key, const FString& Name, const FVector& At, double Volume, double RangeMetres);
        // Ends every lasting sound that was not kept since the last call.
        void EndUnkept();
        void Tick(const FVector& NewEar, const FVector& NewEye, bool bPaused);
        void Stop();
        bool IsBusy() const { return !Voices.IsEmpty(); }
        double Seconds(const FString& Name) const;

    private:
        struct FTakes
        {
            TArray<TStrongObjectPtr<USoundWave>> Waves;
            int32 Last = INDEX_NONE;
        };
        struct FVoice
        {
            TWeakObjectPtr<UAudioComponent> Audio;
            FVector At;
            double Volume;
            FString Key;
            bool bKept = true;
        };

        FVoice* Start(AActor& Owner, const FString& Name, const FVector& At, double Volume, double RangeMetres, double StartSeconds, double Pitch);
        static void End(FVoice& Voice, float FadeSeconds);

        TWireStringMap<FTakes> Takes;
        TArray<FVoice> Voices;
        FVector Ear = FVector::ZeroVector, Eye = FVector::ZeroVector;
        bool bHeld = false;
    };
}
