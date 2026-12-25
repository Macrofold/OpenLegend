#pragma once

#include "CoreMinimal.h"

class AActor;
class UMaterialInterface;
class UProceduralMeshComponent;

namespace OpenLegend
{
    struct FOutcropBlock
    {
        int32 X, Z;
        double Low, High;
    };

    // Builds visual meshes from 1 m terrain solids, in wire coordinates. Adjacent blocks
    // share rims and omit buried faces. The caller retains the solids and owns mesh removal.
    TArray<UProceduralMeshComponent*> CreateOutcrops(AActor& Owner, TConstArrayView<FOutcropBlock> Blocks,
        UMaterialInterface* Paint, bool bScanned);
}
