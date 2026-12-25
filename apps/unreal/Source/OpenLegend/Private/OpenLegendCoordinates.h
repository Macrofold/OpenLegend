#pragma once

#include "CoreMinimal.h"

namespace OpenLegend
{
    // The wire uses right-handed, Y-up metres. The Unreal scene uses centimetres.
    inline FVector ToScene(const FVector& Position)
    {
        return FVector(100.0 * Position.Z, -100.0 * Position.X, 100.0 * Position.Y);
    }

    inline FVector ToWorld(const FVector& Position)
    {
        return FVector(-Position.Y, Position.Z, Position.X) / 100.0;
    }

    // Height of the river's surface over the terrain, in metres. The player walks on the original
    // support through the ford, so the sheet lies just above the foot and blends back to dry terrain.
    inline constexpr double WaterLevel = .05;

    inline double ToSceneYaw(double Heading)
    {
        return -FMath::RadiansToDegrees(Heading);
    }
}
