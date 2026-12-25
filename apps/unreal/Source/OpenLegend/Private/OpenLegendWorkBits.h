// The chips, leaves and dust that a blow throws. Decoration only: nothing here is picked,
// walked into or saved, and the client never needs it to draw the world correctly.
#pragma once

#include "CoreMinimal.h"

class AActor;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;

namespace OpenLegend
{
    struct FWorkPiece;

    class FWorkBits
    {
    public:
        // Throws pieces from a point, mostly outward and up. All lengths are in centimetres.
        // Still pieces appear where they would have come to rest.
        void Throw(AActor& Owner, UStaticMesh& Mesh, const FWorkPiece& Look, int32 Count, const FVector& From,
            const FVector& Out, double Spread, double Ground, bool bStill);
        void Puff(AActor& Owner, UStaticMesh& Sphere, UMaterialInterface& Paint, const FVector& At, const FLinearColor& Tint,
            double Metres, double Seconds);
        void Tick(double Seconds);
        void Clear();
        bool IsBusy() const { return Flying > 0 || Puffing > 0; }

    private:
        struct FPiece
        {
            FVector At, Speed;
            FRotator Turn, Spin;
            double Size, Age, Seconds, Ground;
            bool bDrifts, bResting;
        };
        struct FBatch
        {
            TWeakObjectPtr<UInstancedStaticMeshComponent> Drawn;
            TArray<FPiece> Pieces;
        };
        struct FPuff
        {
            TWeakObjectPtr<UStaticMeshComponent> Drawn;
            TWeakObjectPtr<UMaterialInstanceDynamic> Paint;
            FVector At, Speed;
            double Metres = 0, Age = 0, Seconds = 0;
        };

        static void Draw(FBatch& Batch);

        TMap<TWeakObjectPtr<UStaticMesh>, FBatch> Batches;
        TArray<FPuff> Puffs;
        int32 Flying = 0, Puffing = 0;
    };
}
