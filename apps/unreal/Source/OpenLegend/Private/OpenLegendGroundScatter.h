// Copyright Open Legend contributors
//
// Scatters small ground detail — embedded pebbles, moss clods, leaf litter and grass tufts —
// across path borders, structure bases, open meadow and the near far-bank woods using the
// map's generic terrain paint, water distance and built footprints.
//
// - Kept in its own file so scenery updates stay modular and easy to merge.
// - Every placed mesh reuses the already-imported scanned rock, floor and sward families so
//   each piece automatically receives WeatherCoat or OLLeafWeather wet and snow shading.
// - Purely decorative: never adds collision, navigation or server-height changes.
// Contract: docs/maintainers/weather.md#wx29--ground-with-relief-pebbles-litter-and-grass
#pragma once

#include "CoreMinimal.h"
#include "Containers/ArrayView.h"
#include "Templates/Function.h"

namespace OpenLegend
{
    struct FGroundScatterInputs
    {
        int32 MapWidth = 0;
        int32 MapHeight = 0;
        FVector2D FordCentre = FVector2D::ZeroVector;
        TConstArrayView<FColor> TerrainLayers;
        TConstArrayView<FBox2D> Built;
        TConstArrayView<FString> Sward;
        TConstArrayView<FString> Brush;
        TConstArrayView<FString> StoneForms;
        TConstArrayView<FString> FloorForms;
        const FString* RiverStone = nullptr;
        const FString* LowGrass = nullptr;
        const FString* BloomGrass = nullptr;
        const FString* RiverFern = nullptr;
        const FString* HillShrub = nullptr;
        // Returns (signed distance into water in metres, ground height Y in metres).
        TFunctionRef<FVector2D(double, double)> Sample;
        // Appends one scenery placement: Key, Foot (world metres), Width, Height, Seed, bShadow.
        TFunctionRef<void(const FString&, FVector, double, double, double, bool)> Emit;
    };

    void ScatterGroundDetail(const FGroundScatterInputs& In);
}
