#pragma once

#include "CoreMinimal.h"

class AActor;
class UMaterialInterface;
class UProceduralMeshComponent;

namespace OpenLegend
{
    enum class EHorizonDressing : uint8
    {
        Tree, Boulder, Understory, Meadow,
    };

    // Keep the surface point for adjacent plants. Burial is a fraction of stone height.
    using FDressHorizon = TFunctionRef<void(FVector Foot, double Height, EHorizonDressing Kind, double Burial)>;

    // Snap is valid during the placement call only. It samples the same
    // terrain as the visible hills at the final position of each stone.
    using FGroundPoint = TFunctionRef<FVector(FVector)>;
    using FPlaceCliff = TFunctionRef<bool(FVector Foot, double Yaw, double Span, double Rise, FGroundPoint Snap)>;

    // Builds the visible hills and cliffs around a map's outer support strip.
    // The caller keeps both meshes alive. Neither provides collision or navigation.
    // Each valley coordinate comes from that public edge row. Pass -1 for a dry edge.
    // GroundHeight samples the actual support inside the public rectangle during the build.
    TArray<UProceduralMeshComponent*> CreateHorizon(AActor& Owner, int32 Width, int32 Depth,
        UMaterialInterface* Paint, UMaterialInterface* DistantPaint,
        double NorthValleyX, double SouthValleyX, TOptional<double> WestCrossingZ,
        FDressHorizon Dress,
        FPlaceCliff Face, TFunctionRef<double(double, double)> GroundHeight);
}
