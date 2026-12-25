#pragma once

#include "CoreMinimal.h"

class AActor;
class UMaterialInterface;
class UProceduralMeshComponent;

namespace OpenLegend
{
    // Finish an assembled rock mesh once, before submitting it to Unreal.
    // Splits vertices, UVs and optional cover colours across hard creases,
    // remaps the triangle indices and writes the resulting unit normals.
    void ShadeLimestone(TArray<FVector>& Vertices, TArray<int32>& Indices, TArray<FVector2D>& UV,
        TArray<FVector>& Normals, TArray<FLinearColor>* Cover = nullptr);

    struct FStoneShelf
    {
        FVector Foot;
        double Width, Depth, Height, Yaw;
    };

    // Foot is the bottom centre in Y-up world metres. Positive yaw turns +X
    // toward +Z. The caller owns removal of the single registered visual mesh.
    UProceduralMeshComponent* CreateShelves(AActor& Owner, TConstArrayView<FStoneShelf> Shelves,
        UMaterialInterface* Material);
}
