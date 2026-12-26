#include "OpenLegendScene.h"

#include "Materials/MaterialInstanceDynamic.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGroundScatter.h"
#include "ProceduralMeshComponent.h"

using namespace OpenLegend;

namespace
{
    struct FRiverSample
    {
        double Distance; // Positive inside the water.
        double Shallow;  // Gravel cover, or negative for still pools.
        double Footing;  // Minimum shelf weight under players on a wide ford.
        double Deposit;  // Positive on the inside of a bend, negative at a cut bank.
    };

    // Signed distances in metres across each public liquid run. Interpolating
    // the banks instead of the tile tint keeps bends continuous between rows.
    struct FRiverField
    {
        int32 Width, Depth;
        TArray<FVector> Samples;
        TArray<FIntPoint> WetSpan;
        TArray<FVector2D> Channel;
        TBitArray<> Current;
        TBitArray<> NearPool;

        FRiverField(int32 InWidth, int32 InDepth, TConstArrayView<FColor> Layers)
            : Width(InWidth), Depth(InDepth)
        {
            Samples.SetNumUninitialized(Layers.Num());
            Channel.SetNumZeroed(Layers.Num());
            Current.Init(false, Layers.Num());
            // Carry the authored flow through contiguous shallows. An isolated
            // wading pool gets wind ripples but no downstream drift or foam.
            TArray<int32> Pending;
            for (int32 I = 0; I < Layers.Num(); ++I)
                if (Layers[I].G == 255)
                {
                    Current[I] = true;
                    Pending.Add(I);
                }
            while (!Pending.IsEmpty())
            {
                const int32 Cell = Pending.Pop(EAllowShrinking::No);
                for (int32 Next : {Cell - Depth, Cell + Depth, Cell - 1, Cell + 1})
                {
                    if (!Layers.IsValidIndex(Next) || Current[Next] || !Layers[Next].B ||
                        (FMath::Abs(Next - Cell) == 1 && Next / Depth != Cell / Depth)) continue;
                    Current[Next] = true;
                    Pending.Add(Next);
                }
            }
            // Keep still shallows in the mesh bounds, but out of the river
            // cross-sections. Only their immediate neighbourhood needs the
            // two-dimensional shoreline calculation below.
            NearPool.Init(false, Layers.Num());
            auto Pool = [&](int32 I) { return Layers[I].B && !Current[I]; };
            auto ChannelWet = [&](int32 I) { return Layers[I].G && !Pool(I); };
            for (int32 Z = 0; Z < Depth; ++Z)
            {
                FIntPoint& Bounds = WetSpan.Emplace_GetRef(Width, -1);
                for (int32 X = 0; X < Width;)
                {
                    const bool bWet = ChannelWet(X * Depth + Z);
                    const int32 First = X;
                    while (X < Width && ChannelWet(X * Depth + Z) == bWet) ++X;
                    for (int32 I = First; I < X; ++I)
                    {
                        const int32 Cell = I * Depth + Z;
                        if (Layers[Cell].G)
                        {
                            Bounds.X = FMath::Min(Bounds.X, I);
                            Bounds.Y = I;
                        }
                        if (Pool(Cell))
                        {
                            for (int32 U = FMath::Max(0, I - 2); U <= FMath::Min(Width - 1, I + 2); ++U)
                            for (int32 V = FMath::Max(0, Z - 2); V <= FMath::Min(Depth - 1, Z + 2); ++V)
                                NearPool[U * Depth + V] = true;
                        }
                        const double L = First == 0 && !bWet ? Width : I - First + .5;
                        const double R = X == Width && !bWet ? Width : X - I - .5;
                        if (Current[Cell]) Channel[Cell] = FVector2D(First, X - 1);
                        Samples[Cell] = FVector((bWet ? 1. : -1.) * FMath::Min(2., FMath::Min(L, R)),
                            Pool(Cell) ? -1. : Layers[Cell].B / 255., 0.);
                    }
                }
            }
            // Look several metres each way along a two-sided reach. The
            // chord lies inside the bend, where the slower water drops
            // gravel. Smooth this with the same rows as the shoreline.
            for (int32 Z = 0; Z < Depth; ++Z)
            for (int32 X = WetSpan[Z].X; X <= WetSpan[Z].Y; ++X)
            {
                const FVector2D Span = Channel[X * Depth + Z];
                if (Span.X != X || X == 0 || Span.Y == Width - 1 || Span.Y - X < 5.) continue;
                const double Centre = .5 * (X + Span.Y);
                auto Mid = [&](int32 Row)
                {
                    const int32 I = Nearest(Centre, Row);
                    return Current[I] ? .5 * (Channel[I].X + Channel[I].Y) : Centre;
                };
                const double Turn = FMath::Clamp(.45 * (Mid(Z - 7) + Mid(Z + 7) - 2. * Centre), -1., 1.);
                // The dry tile at a landing stays flush with the bar.
                const int32 FarBank = int32(Span.Y);
                const int32 First = Layers[X * Depth + Z].B ? X : X - 1;
                const int32 Last = Layers[FarBank * Depth + Z].B ? FarBank : FarBank + 1;
                for (int32 U = First; U <= Last; ++U)
                    Samples[U * Depth + Z].Z = Turn * FMath::Clamp((U - Centre) / (Span.Y - Centre), -1., 1.);
                X = FarBank;
            }
        }

        double ShelfAt(double X, double Z) const
        {
            const FVector2D P(X, Z);
            const double Bedded = FMath::PerlinNoise2D(P * .32 + FVector2D(5.1, 8.3));
            const double Faults = FMath::PerlinNoise2D(P * .91 - FVector2D(3.2, 7.9));
            return FMath::SmoothStep(-.17, .34, Bedded + .32 * Faults);
        }

        double BedOffset(double X, double Z, const FRiverSample& F) const
        {
            const double D = F.Distance;
            if (D < -1.3) return 0.;
            // Long reaches expose the bed for several metres either side
            // of the crossing. Parallel sinusoidal ridges read as stripes.
            const FVector2D Site(X, Z);
            const double Gravel = FMath::Clamp(.5 + .47 * FMath::PerlinNoise2D(Site * .91)
                + .32 * FMath::PerlinNoise2D(Site * 2.13 + FVector2D(.34, .78)), 0., 1.);
            if (F.Shallow < 0.)
            {
                // A shallow saucer with a low, soft lip. Keep a few cm of
                // water above the silt even at the broadest part of the pool.
                if (D > 0.) return WaterLevel - (.043 + .022 * Gravel) * FMath::SmoothStep(0., .44, D);
                return (WaterLevel + .013 * Gravel * FMath::SmoothStep(0., .18, -D))
                    * (1. - FMath::SmoothStep(.22, .96, -D));
            }
            const double Outcrop = ShelfAt(X, Z);
            const double Shelf = Outcrop * (1. - F.Shallow);
            const double Erosion = FMath::SmoothStep(.09, .89, -F.Deposit)
                * (1. - FMath::Max(F.Shallow, F.Footing));
            if (D > 0.)
            {
                // The first bite of bedrock runs into a shallow shelf. Its
                // outer face breaks in deeper water, leaving silt in the gaps.
                const double Cut = .52 + .28 * Gravel;
                // Gravel spreads into the channel on the inside, while
                // the outside drops away close to the roots.
                const double Silt = Cut * FMath::SmoothStep(.0, .94 + (.26 + .24 * Gravel) * F.Deposit, D);
                const double Notch = Erosion * (.08 + .16 * Gravel);
                const double Ledge = (.075 + .065 * Gravel) * FMath::SmoothStep(.0, .18, D)
                    + (Cut - .075) * FMath::SmoothStep(.46 + .21 * Shelf - Notch, .91 + .19 * Shelf - Notch, D);
                // Keep the crown near foot height. Shallow scour in the long
                // crossings breaks up the reflection over the softer sediment.
                const double Crown = F.Footing * (.026 * (Outcrop - Gravel) + .089 * (1. - F.Shallow));
                const double Ford = (.061 + .023 * Gravel + Crown + .034 * FMath::SmoothStep(1.1, 2., D)
                    * (1. - Outcrop)) * FMath::SmoothStep(.0, .69, D);
                return WaterLevel - FMath::Lerp(FMath::Lerp(Silt, Ledge, Shelf), Ford, FMath::Max(F.Shallow, F.Footing));
            }
            const double Strand = -D;
            const double Wash = (WaterLevel + .005 * FMath::SmoothStep(.0, .12, Strand))
                * (1. - FMath::SmoothStep(.41, 1.30, Strand));
            // Turf holds the outer lip up even between ledges. Bring its
            // steep face close to the water without raising the landings.
            const double Lip = FMath::Lerp(.038 * Gravel + .085 * Shelf, .074 + .049 * Gravel, Erosion);
            const double Bank = Lip * (1. - F.Shallow) * (1. - .54 * FMath::Max(0., F.Deposit))
                * FMath::SmoothStep(.03, .33 - .13 * Erosion, Strand)
                * (1. - FMath::SmoothStep(.51 + .17 * Erosion, 1.22, Strand));
            return Wash + Bank;
        }

        int32 Nearest(double X, double Z) const
        {
            return FMath::Clamp(FMath::RoundToInt(X), 0, Width - 1) * Depth
                 + FMath::Clamp(FMath::RoundToInt(Z), 0, Depth - 1);
        }

        bool Flowing(double X, double Z) const
        {
            return Current[Nearest(X, Z)];
        }

        // Resolve a direction once per water vertex. Interpolate motion of
        // the two banks over four metres to follow a bend without zigzags.
        FVector2D Drift(double X, double Z, int32 Cell) const
        {
            if (!Current[Cell]) return FVector2D::ZeroVector;
            const auto Span = Channel[Cell];
            const double Across = FMath::Clamp((X - Span.X + .5) / (Span.Y - Span.X + 1.), 0., 1.);
            auto Lane = [&](int32 Offset)
            {
                const int32 I = Nearest(.5 * (Span.X + Span.Y), Z + Offset);
                const auto Ends = Current[I] ? Channel[I] : Span;
                return FMath::Lerp(Ends.X, Ends.Y, Across);
            };
            // Positive map X points toward negative Unreal Y.
            return FVector2D(1., (Lane(-2) - Lane(2)) * .25).GetSafeNormal();
        }

        // Warp the footprint before measuring distance. Broad shifts in
        // the soil set the bend and the width independently, so shallows
        // can open into a basin or narrow to a pinched inlet.
        double PoolDistance(const FVector2D& P, int32 Cell, double Bank) const
        {
            const int32 X = Cell / Depth, Z = Cell % Depth;
            const FVector2D Axis(.80 * P.X - .60 * P.Y, .60 * P.X + .80 * P.Y);
            const double Basin = FMath::PerlinNoise2D(Axis * .42 + FVector2D(2.7, 2.4));
            const FVector2D Bend(FMath::PerlinNoise2D(Axis * .49 + FVector2D(1.2, 2.0)),
                FMath::PerlinNoise2D(Axis * .53 + FVector2D(1.6, 3.7)));
            const FVector2D Q = P + Bend * .64;
            double D2 = 9., Nearest2 = 9.;
            for (int32 U = FMath::Max(0, X - 2); U <= FMath::Min(Width - 1, X + 2); ++U)
            for (int32 V = FMath::Max(0, Z - 2); V <= FMath::Min(Depth - 1, Z + 2); ++V)
            {
                if (Samples[U * Depth + V].Y >= 0.) continue;
                const FVector2D Site(U, V);
                Nearest2 = FMath::Min(Nearest2, (P - Site).SizeSquared());
                const double R2 = (Q - Site).SizeSquared();
                const double Join = FMath::Max(0., 1. - FMath::Abs(D2 - R2));
                D2 = FMath::Min(D2, R2) - .25 * Join * Join;
            }
            const double Detail = FMath::PerlinNoise2D(P * 2.72 + FVector2D(1.3, 4.7));
            const double Shore = .50 - FMath::Sqrt(FMath::Max(0., D2)) + .84 * Basin + .62 * Bank + .115 * Detail;
            // Come back to dry ground within the sampled neighbourhood.
            return FMath::Lerp(Shore, .50 - FMath::Sqrt(Nearest2), FMath::SmoothStep(1., 3.24, Nearest2));
        }

        FRiverSample At(double X, double Z) const
        {
            // Fade out into the visual verge on either side, and let a river
            // continue past the two ends of the playable area, between the hills.
            const double End = FMath::Max(-Z, Z - Depth + 1.);
            const bool bOutlet = End > 0. && Flowing(X, Z);
            const double Bend = bOutlet ? End * .09 * FMath::Sin(Z * .24) : 0.;
            const double U = X + Bend;
            const int32 I = FMath::Clamp(FMath::FloorToInt(U), 0, Width - 2);
            const int32 J = FMath::FloorToInt(Z);
            auto Row = [&](int32 K)
            {
                const int32 Base = I * Depth + FMath::Clamp(K, 0, Depth - 1);
                return FMath::Lerp(Samples[Base], Samples[Base + Depth], FMath::Clamp(U - I, 0., 1.));
            };
            const double T = Z - J;
            const auto A = Row(J - 1), B = Row(J), C = Row(J + 1), D = Row(J + 2);
            // Smoothing the row samples rounds a one-cell turn while the
            // actual shallow strip retains a sharper, independently sampled edge.
            FVector Result = FMath::Lerp((A + B * 4. + C) / 6., (B + C * 4. + D) / 6., T);
            const double Shelf = FMath::Lerp(B.Y, C.Y, T);
            const double SoftShelf = Result.Y;
            double Footing = 0.;
            Result.Y = FMath::SmoothStep(.18, .82, Shelf);
            Result.X -= FMath::Max(0., FMath::Max(-U, U - Width + 1.));
            // Give successive banks different coves and noses. The ford
            // keeps the broader authored outline and its visible gravel bar.
            const FVector2D P(X, Z);
            const double Bank = .43 * FMath::PerlinNoise2D(P * .62 + FVector2D(2.8, 3.2))
                + .18 * FMath::PerlinNoise2D(P * 1.53 + FVector2D(8.6, 2.1));
            const int32 Cell = Nearest(X, Z);
            const double Radius = FMath::Max(FMath::Abs(X - Cell / Depth), FMath::Abs(Z - Cell % Depth));
            // A broad gravel bar tapers into the pools on either side. Vary
            // the break across the current, keeping each wading centre clear
            // and the deep side dark. Short landings have no room to flare.
            const double Run = Channel[Cell].Y - Channel[Cell].X;
            if (Current[Cell] && Run > 3. && SoftShelf > 0.)
            {
                const double Fan = FMath::SmoothStep(3., 6., Run);
                // Use the whole cross-section. Reasserting a sharp edge at
                // each cell centre stamps parallel tracks across the stream.
                const double Spit = FMath::PerlinNoise2D(FVector2D(.35 * X - .38 * Z, .22 * Z + 3.2));
                const double Scour = FMath::PerlinNoise2D(FVector2D(.92 * X + .34 * Z, .71 * Z - .21 * X));
                // Bow the bar downstream in the middle. The upstream
                // face is scoured back and the downstream tail fans out.
                const double Across = (X - Channel[Cell].X) / Run;
                const double Bow = .33 - 1.96 * FMath::Square(Across - .5);
                const double Shift = FMath::Clamp(.73 * Spit + .61 * Bank + .32 * Scour
                    + Bow * FMath::Lerp(A.Y - C.Y, B.Y - D.Y, T) + .13 * Result.Z, -.44, .40);
                // Hold the bed up at the wading centres only. A level lip all
                // the way to the edge reads as a submerged causeway.
                Footing = Fan * FMath::SmoothStep(.34 - .54 * Shift, .94 - .18 * FMath::Max(0., Shift), Shelf);
                const double Edge = FMath::Min(SoftShelf, 1. - SoftShelf);
                // Oblique streaks of silt cross the crown. Keep the
                // strongest scour on the taper, outside the pale centre.
                const double Fines = (.63 - .14 * SoftShelf) *
                    FMath::SmoothStep(-.14, .34, Scour - .81 * Spit);
                const double Bar = (SoftShelf + Shift * Edge * 2.) * (1. - Fines * SoftShelf);
                Result.Y = FMath::Lerp(Result.Y, Bar, Fan);
            }
            Result.X += (Bank - .15 * Result.Z) * (1. - .82 * Result.Y);
            // Keep the inner half metre of each tile on the correct side of
            // the shoreline, even around short inside turns and landings.
            const double Sign = Samples[Cell].X > 0. ? 1. : -1.;
            const double Margin = .16 * (1. - FMath::SmoothStep(.25, .48, Radius));
            if (Margin > 0.) Result.X = Sign * FMath::Max(Margin, Result.X * Sign);
            if (NearPool[Cell])
            {
                double Pool = PoolDistance(P, Cell, Bank);
                if (Pool > Result.X)
                {
                    // A circle through the four quarter-metre offsets keeps
                    // their wet/dry state without imprinting square corners.
                    const double Side = Samples[Cell].Y < 0. ? 1. : -1.;
                    Pool = FMath::Lerp(Pool, Side * FMath::Max(.035, Side * Pool),
                        1. - FMath::SmoothStep(.125, .23, (P - FVector2D(Cell / Depth, Cell % Depth)).SizeSquared()));
                    // Negative shallow weight tags still silt on both meshes.
                    Result = FVector(Pool, -FMath::SmoothStep(-1.62, -1.20, Pool), 0.);
                }
            }
            // Let the stream disappear behind a gravel fan before the apron
            // meets the low saddle, including at the elevated map camera angle.
            const double Sweep = bOutlet ? FMath::Clamp(.39 * (X - .5 * (Channel[Cell].X
                + Channel[Cell].Y)) + 2. * Bank, -2.5, 1.7) : 0.;
            Result.X -= 2.6 * (bOutlet ? FMath::SmoothStep(5., 10.4, End - Sweep) : FMath::SmoothStep(.24, .9, End));
            return {Result.X, Result.Y, Footing, Result.Z};
        }

        double BankAt(int32 X, double Z, int32 Side) const
        {
            // The dry neighbouring cell brackets the waterline even where
            // two one-metre rows disagree about the direction of the bend.
            double Wet = X, Dry = X + Side;
            for (int32 I = 0; I < 5; ++I)
            {
                const double Between = .5 * (Wet + Dry);
                if (At(Between, Z).Distance > 0.) Wet = Between;
                else Dry = Between;
            }
            return .5 * (Wet + Dry);
        }
    };

    struct FChannelMesh
    {
        TArray<FVector> Points, Normals;
        TArray<FVector2D> UV, Flow;
        TArray<int32> Faces;

        void Add(const FVector& P, const FVector2D& Data)
        {
            Points.Add(ToScene(P));
            UV.Add(Data);
            Normals.Add(FVector::ZeroVector);
        }

        void Triangle(int32 A, int32 B, int32 C)
        {
            const FVector Normal = FVector::CrossProduct(Points[C] - Points[A], Points[B] - Points[A]);
            Faces.Append({A, B, C});
            Normals[A] += Normal;
            Normals[B] += Normal;
            Normals[C] += Normal;
        }

        void Quad(int32 Start, int32 Stride)
        {
            Triangle(Start, Start + Stride, Start + 1);
            Triangle(Start + 1, Start + Stride, Start + Stride + 1);
        }

        void Install(UProceduralMeshComponent& Mesh, int32 Slot, UMaterialInterface* Paint)
        {
            for (auto& N : Normals)
                if (!N.Normalize()) N = FVector::UpVector;
            Mesh.CreateMeshSection_LinearColor(Slot, Points, Faces, Normals, UV, Flow, {}, {}, {}, {}, false);
            Mesh.SetMaterial(Slot, Paint);
        }
    };

    double BankHash(int32 Row, int32 Col, int32 Salt)
    {
        uint32 Bits = uint32(Row) * 0x2c1b3c6du + uint32(Col) * 0x297a2d39u + uint32(Salt) * 0x9e3779b9u;
        Bits = (Bits ^ (Bits >> 16)) * 0x7feb352du;
        return double((Bits ^ (Bits >> 15)) & 65535u) / 65535.;
    }
}

// Only rebuild on a public layout change. The original support meshes remain
// the sole trace and travel surfaces. The submerged bed has no physical body.
void AOpenLegendScene::BuildRiver(UMaterialInstanceDynamic* Ground, TConstArrayView<FColor> TerrainLayers,
    TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built)
{
    if (!TerrainLayers.ContainsByPredicate([](FColor Sample) { return Sample.G != 0; })) return;
    const FRiverField Field(MapWidth, MapHeight, TerrainLayers);
    auto* Water = UMaterialInstanceDynamic::Create(RiverMaterial, this);
    RiverPaint = Water;
    WadingCells.Init(false, TerrainLayers.Num());
    for (int32 I = 0; I < TerrainLayers.Num(); ++I) WadingCells[I] = TerrainLayers[I].B != 0;
    Water->SetScalarParameterValue(TEXT("WaterDaylight"), WaterDaylight);
    Water->SetScalarParameterValue(TEXT("RippleMotion"), bSceneryStill ? 0.f : 1.f);
    Water->SetScalarParameterValue(TEXT("RippleOffset"), RippleOffset);
    auto* Bed = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
    Bed->CopyMaterialUniformParameters(Ground);
    Bed->SetScalarParameterValue(TEXT("RiverBed"), 1.f);

    const int32 LastX = MapWidth - 1, LastZ = MapHeight - 1;
    const auto ClampFoot = [&](double X, double Z)
    {
        return FVector(FMath::Clamp(X, 0., double(LastX)), 0., FMath::Clamp(Z, 0., double(LastZ)));
    };
    const auto TerrainAt = [&](const FVector& Foot)
    {
        return Surfaces.FindByPredicate([&](const FSurface& S) { return S.bTerrain && S.Contains(Foot); });
    };
    // Positive depth is wet. The same profile cuts the visible bank and
    // grounds the vegetation. Its sub-grid variation is blended by the mesh.
    const auto Sample = [&](double X, double Z)
    {
        const FVector Foot = ClampFoot(X, Z);
        const auto* Floor = TerrainAt(Foot);
        const FRiverSample Shore = Field.At(X, Z);
        const double Relief = Field.BedOffset(X, Z, Shore)
            + DrawnGroundRelief(X, Z, MapWidth, MapHeight, TerrainLayers, Built, Shore.Distance);
        // On dry land the first channel indicates clearance from the end of
        // the sheet. The horizontal water plane does not extend that far.
        const double Depth = Shore.Distance > 0. ? WaterLevel - Relief : FMath::Min(Shore.Distance * .1, WaterLevel - Relief);
        return FVector2D(Depth, (Floor ? Floor->HeightAt(Foot) : 0.) + Relief);
    };
    const double FadeFrom = DressRiverMargins(Dressing, Built, TerrainLayers, Field.Current, Field.NearPool, Sample);
    if (FordCentre)
    {
        // Both sides of the mesh seam must use the same path as the planting.
        const FLinearColor Path(FordCentre->X, FordCentre->Y, FadeFrom, 1.f);
        Ground->SetVectorParameterValue(TEXT("FordApproach"), Path);
        Bed->SetVectorParameterValue(TEXT("FordApproach"), Path);
    }

    // Group known outcrops and new wakes by row. A big decorative boulder
    // is useful as an anchor, but overlaying another at its centre looks pasted on.
    TArray<TArray<FVector>> RockFeet, Eddies;
    RockFeet.SetNum(MapHeight);
    Eddies.SetNum(MapHeight);
    for (const auto& D : Dressing)
        if (D.Key == RiverStone && D.Width > .50)
            RockFeet[FMath::Clamp(FMath::RoundToInt(D.Foot.Z), 0, LastZ)].Emplace(D.Foot.X, D.Foot.Z, D.Width * .37);

    // Work only from dry-to-wet transitions. Leave the ford and the dry
    // run up to it open for feet, clear sightlines and camera clearance.
    for (int32 Z = 1; Z < LastZ; ++Z)
    for (int32 X = Field.WetSpan[Z].X; X <= Field.WetSpan[Z].Y; ++X)
    {
        const int32 Cell = X * MapHeight + Z;
        if (!TerrainLayers[Cell].G) continue;
        if (TerrainLayers[Cell].B)
        {
            // Submerged patches of small, flat stone interrupt long pale
            // stretches without suggesting stepping stones into deep water.
            if (!Field.Current[Cell] || Field.Channel[Cell].Y - Field.Channel[Cell].X < 4.) continue;
            FRandomStream Shingle(int32(HashCombine(uint32(X), uint32(Z), 9921u)));
            // Coarser deposits split along oblique tongues and leave runs of
            // finer sediment in between. Scale the pieces down toward the toe.
            const auto Deposit = [](double U, double V)
            {
                const double Grain = FMath::PerlinNoise2D(FVector2D(.62 * U - .43 * V, .42 * V + .18 * U));
                return FMath::SmoothStep(-.12, .24, Grain);
            };
            const int32 Pieces = FMath::RoundToInt(20. * (.14 + .38 * Field.ShelfAt(X, Z) + .48 * Deposit(X, Z)));
            for (int32 I = 0; I < Pieces; ++I)
            {
                const double U = X + .94 * (Shingle.FRand() - .5);
                const double V = Z + .94 * (Shingle.FRand() - .5);
                const double Tip = FMath::Square(Shingle.FRand());
                const double Seed = Shingle.FRand() * 360.;
                const FVector2D Bedrock = Sample(U, V);
                if (Bedrock.X < .043 || Bedrock.X > .24) continue;
                const double Crown = 1. - FMath::SmoothStep(.11, .24, Bedrock.X);
                // Keep some worn stone under the fine sediment too. The scan
                // loses 43% of its height to the pivot and burial before slope.
                const double Size = .076 + Tip * (.13 + Crown * (.07 + .43 * Deposit(U, V)));
                const double Clearance = FMath::Max(.15, .5 * Size);
                if (Built.ContainsByPredicate([&](const FBox2D& B)
                    { return B.ComputeSquaredDistanceToPoint({U, V}) < FMath::Square(Clearance); })) continue;
                const double Rise = FMath::Min(.35 * Size, (Sward.IsEmpty() ? 1. : 1.52) * Bedrock.X);
                Dressing.Add({RiverStone, {U, Bedrock.Y - .004, V}, Size, Rise, Seed, false});
            }
            continue;
        }
        for (int32 Side : {-1, 1})
        {
            const int32 Next = X + Side;
            const bool bOffMap = Next < 0 || Next > LastX;
            if (!bOffMap && TerrainLayers[Next * MapHeight + Z].G) continue;
            bool bApproach = false;
            for (int32 I = FMath::Max(0, X - 2); I <= FMath::Min(LastX, X + 2); ++I)
            for (int32 J = Z - 1; J <= Z + 1; ++J)
                bApproach |= TerrainLayers[I * MapHeight + J].B != 0;
            if (bApproach) continue;

            const int32 Column = X * 2 + Side;
            const double Center = Z + (BankHash(Z, Column, 65) - .5) * .56;
            const double Bank = Field.BankAt(X, Center, Side);
            const double Shelf = Field.ShelfAt(Bank, Center);
            const double Patch = BankHash(Z, Column, 66);
            const bool bOpeningFord = FordCentre && FMath::Abs(Center - FordCentre->Y) <= 16.;
            const bool bBroadBank = !bOffMap && !bOpeningFord && Field.Current[Cell] &&
                Field.Channel[Cell].Y - Field.Channel[Cell].X >= 5.;
            // A patch can cross several rows. The inside strands collect
            // shingle, with plants closing over the silt between deposits.
            const double Deposit = bBroadBank ? Field.At(Bank, Center).Deposit : 0.;
            const double Shingle = bBroadBank ? FMath::SmoothStep(-.19, .28,
                FMath::PerlinNoise2D(FVector2D(.28 * Bank, .43 * Center)) + .24 * Deposit) : 0.;
            const double Growth = bBroadBank ? FMath::SmoothStep(-.28, .22,
                FMath::PerlinNoise2D(FVector2D(.65 * Bank, .31 * Center)) + .25 - .44 * Shingle - .16 * Deposit) : 0.;
            const FVector2D Course = bBroadBank ? Field.Drift(X, Center, Cell) : FVector2D(1., 0.);
            const double BankSlope = -Course.Y / Course.X;
            // Follow the same bedding as the bank profile. A run of ledges
            // dies back into gravel fans wherever the bed gives way to soil.
            const bool bOutcrop = bBroadBank ? Shelf + .18 * (Patch - .5) > .45 + .21 * Deposit :
                Shelf > .40 && Patch > .46;

            // Follow the actual high-water edge through the outer meanders.
            // The opening ford has its own banks. Leave every landing open.
            if (!bOffMap && !Sward.IsEmpty() && Field.Current[Cell] && !bOpeningFord)
            {
                FRandomStream Margin(int32(HashCombine(uint32(Column), uint32(Z), 2819u)));
                // Concentrate the tall grasses on the ground behind the
                // strand. Short turf below follows the much narrower lip.
                const double Heel = bBroadBank ? .48 + .29 * Shelf : 0.;
                const int32 Blades = bBroadBank ? 32 : 50;
                for (int32 Blade = 0; Blade < Blades; ++Blade)
                {
                    const double Along = Center + Margin.FRand() * 1.42 - .71;
                    const double Across = Bank + BankSlope * (Along - Center)
                        + Side * (.26 + Heel + Margin.FRand() * (2.45 - Heel));
                    if (Across < 0. || Across > LastX || Along < 0. || Along > LastZ) continue;
                    const FVector2D Site(Across, Along);
                    const double Drift = FMath::PerlinNoise2D(Site * .41) + .5 * FMath::PerlinNoise2D(Site * .96);
                    const double Cover = bBroadBank ? .19 + .58 * Growth : .48;
                    if (Margin.FRand() > Cover + Drift || TerrainLayers[Field.Nearest(Across, Along)].R > 150) continue;
                    const auto GroundSample = Sample(Across, Along);
                    if (GroundSample.X > -.026 || Built.ContainsByPredicate([&](const FBox2D& Box)
                        { return Box.ComputeSquaredDistanceToPoint(Site) < .16; })) continue;
                    const double Kind = Margin.FRand();
                    const int32 Plant = Kind < .25 ? SwardGroundLeaf : Kind < .67 ? SwardFine : SwardOats;
                    const double Size = 1.1 + .86 * Margin.FRand() + .55 * Drift + .42 * Growth;
                    Dressing.Add({Sward[Plant], {Across, GroundSample.Y - .009, Along},
                        Size, Size, Margin.FRand() * 360., true});
                }
            }

            if (bOffMap && Field.Flowing(X, Z) && TerrainLayers[(X - Side) * MapHeight + Z].G && Patch > .48)
            {
                // A sapling stands on the dry apron. Leave open views between
                // crowns and keep the flare of its roots outside the stream.
                const double Scale = BankHash(Z, Column, 56);
                const bool bSapling = Scale > .72;
                const double H = bSapling ? 2.5 + 1.6 * Scale : .28 + .42 * Scale;
                const double W = H * (bSapling ? .92 : 2.13);
                const double Across = X + Side * (bSapling ? 5.0 + 4.2 * Patch : 1.55 + 2.65 * Patch);
                const auto Site = Sample(Across, Center);
                if (Site.X < -.012 && Field.At(Across - Side * W * .23, Center).Distance < -.12)
                    Dressing.Add({bSapling ? HillTree : RiverFern, {Across, Site.Y - .045, Center}, W, H,
                        double(Z * 19), bSapling});
            }

            const int32 Stones = bBroadBank ? (bOutcrop ? 7 : 0) + FMath::RoundToInt((9. + 11. * Patch) * Shingle) :
                (bOutcrop ? 8 : 3);
            const bool bTurf = bBroadBank && !Sward.IsEmpty();
            const int32 Tufts = bBroadBank ? FMath::RoundToInt(Growth * (bTurf ? 15. + 12. * Patch : 5. + 5. * Patch)) :
                2 + FMath::FloorToInt(4 * Patch);
            for (int32 I = 0; I < Stones + Tufts; ++I)
            {
                const bool bRock = I < Stones;
                const bool bRoots = bTurf && I > Stones;
                // Keep the root pattern independent of the stone count.
                const int32 Salt = bBroadBank ? (bRock ? 100 + I * 3 : 200 + (I - Stones) * 3) : I * 3;
                const double Jitter = BankHash(Z, Column, Salt);
                const double Size = BankHash(Z, Column, Salt + 1);
                const double Shift = BankHash(Z, Column, Salt + 2);
                const bool bSlab = I == 0 && bOutcrop;
                const bool bBlock = bOutcrop && I == 1;
                double Along = Center + (Jitter - .5) * (bRock ? 1.21 : 1.63);
                double Offset = bSlab ? -.05 + .24 * Shift : bBlock ? .07 + .33 * Shift :
                    bRock ? -.43 + Shift * 1.18 : .35 + Shift * 1.12;
                if (bBroadBank)
                {
                    // Tuck the second piece behind the face. Scatter smaller
                    // fragments both into the shallows and back into the turf.
                    const double Bedding = .46 * (Shelf - .45);
                    if (bSlab) Offset = -.18 + Bedding + .51 * Shift;
                    else if (bBlock)
                    {
                        Along += .55 * (Patch - .5);
                        Offset = .40 + Bedding + .45 * Shift;
                    }
                    else
                    {
                        // Slant the tongue into the current. Clumps follow
                        // the scalloped edge and leave open mud between them.
                        const double Spread = .68 + .84 * Patch;
                        Along = Center + (Jitter - .5) * Spread;
                        Offset = (bRock ? -.33 + .33 * Patch + Shift * (.66 + .36 * Shingle) :
                            .18 + .58 * (1. - Growth) + .94 * Shift * Shift) - .31 * (Along - Center);
                    }
                }
                const double Across = Bank + BankSlope * (Along - Center) + Side * Offset;
                const FRiverSample Shore = Field.At(Across, Along);
                if (Shore.Footing > 0. || Shore.Shallow > .08 ||
                    Shore.Distance > (bSlab ? .32 : bRock ? .60 : -.14)) continue;
                double H = bSlab ? .27 + .21 * Size : bBlock ? .2 + .31 * Size :
                    bRock ? .037 + .13 * Size * Size : .12 + .36 * Size * Size;
                double W = H * (bSlab ? 3.0 : bRock ? 1.6 + .74 * Shift : 2.32);
                if (bBroadBank && (bSlab || bBlock))
                {
                    H = bSlab ? .17 + .19 * Size : .10 + .16 * Size;
                    W = bSlab ? .80 + .73 * Size : .43 + .57 * Size;
                }
                else if (bBroadBank && bRock)
                {
                    // Water-worn chips have broad, low faces. Mix fines
                    // through the shallows and coarser cobbles on the strand.
                    W = .067 + (.23 + .19 * Shingle) * Size * Size
                        * (1. - .47 * FMath::SmoothStep(.01, .44, Shore.Distance));
                    H = W * (.27 + .15 * Shift);
                }
                else if (bRoots)
                {
                    // Confine the rooted layer to the immediate dry side
                    // of a deep bank. Leave inland earth and wet cells clear.
                    if (Across < 0. || Across > LastX || Along < 0. || Along > LastZ || Shore.Distance < -1.14) continue;
                    const int32 Root = Field.Nearest(Across, Along);
                    const int32 WaterCell = Root - Side * MapHeight;
                    if (TerrainLayers[Root].G || !TerrainLayers.IsValidIndex(WaterCell) ||
                        !Field.Current[WaterCell] || TerrainLayers[WaterCell].B) continue;
                    W = .39 + .20 * Growth + .13 * Size;
                }
                else if (bBroadBank)
                {
                    H *= .67 + .49 * FMath::SmoothStep(.18, .82, -Shore.Distance);
                    W = H * 2.32;
                }
                const double Clearance2 = bRoots ? FMath::Max(.16, .5 * W * W) : .5 * W * W;
                if (Built.ContainsByPredicate([&](const FBox2D& B)
                    { return B.ComputeSquaredDistanceToPoint({Across, Along}) < Clearance2; })) continue;
                bool bOccupied = false;
                for (int32 J = FMath::Max(0, Z - 2); J <= FMath::Min(LastZ, Z + 2); ++J)
                for (const auto& Rock : RockFeet[J])
                    bOccupied |= FVector2D::DistSquared({Across, Along}, {Rock.X, Rock.Y}) < FMath::Square(Rock.Z + W * .22);
                if (bOccupied) continue;
                const FVector Foot = ClampFoot(Across, Along);
                const auto* Floor = TerrainAt(Foot);
                if (!Floor) continue;
                const double Relief = Field.BedOffset(Across, Along, Shore);
                if (bRoots)
                {
                    // The grass scans span about 24 cm at unit scale.
                    // Overlap their blades, letting bare silt show in gaps.
                    const double Scale = W / .24;
                    const double Kind = BankHash(Z, Column, 300 + I - Stones);
                    const int32 Plant = Kind < .18 ? SwardGroundLeaf : Kind < .62 ? SwardFine : SwardShortTurf;
                    const double Height = Scale * (.55 + .36 * Size + .17 * Growth);
                    Dressing.Add({Sward[Plant], {Across, Floor->HeightAt(Foot) + Relief - .016, Along},
                        Scale, Height, Kind * 360., Plant == SwardFine});
                    continue;
                }
                const double Embed = bBroadBank && (bSlab || bBlock) ? .045 + .09 * H :
                    bBroadBank && bRock ? .004 + .12 * H : bRock ? .017 + .055 * H : .022;
                const double Contact = Floor->HeightAt(Foot) + Relief - Embed;
                const FString& Key = bRock ? RiverStone : I == Stones && Shelf > .24 ? RiverFern : RiverGrass;
                FSceneryPlacement Piece{Key, {Across, Contact, Along}, W, H, double(Z * 13 + I), bRock && H > .18};
                if (bSlab || bBlock)
                {
                    RockFeet[Z].Emplace(Across, Along, W * .29);
                    // A wake needs a stone that straddles the surface. Shelves on
                    // dry banks cast shadows but never throw foam into the stream.
                    // prepare_outcrop.py seats the scan pivot 15% above its base.
                    // The off-map verge follows the clamped ground height,
                    // but only stones on the surface inherit its slope.
                    const double Sink = Floor->Contains(Piece.Foot) ? Piece.SlopeSink(*Floor) : 0.;
                    const double Top = Sward.IsEmpty() ? .65 * H : .85 * H - Piece.StoneSink() - Sink - Embed;
                    if (Shore.Distance > -.17 && WaterLevel - Relief < Top)
                        Eddies[Z].Emplace(Across, Along, W * .43);
                }
                Dressing.Add(MoveTemp(Piece));
            }
        }
    }

    // The surrounding ground skips a strip wherever the river owns the
    // visible bed. Seat the far-bank fan on that same bed, beyond play.
    for (int32 Side : {-1, 1})
    {
        if (!bLandscapeHorizon) break;
        const double Mouth = Side < 0 ? ValleyCenters.X : ValleyCenters.Y;
        if (Mouth < 0.) continue;
        FRandomStream Thicket(7295 + Side);
        for (int32 I = 0; I < 630; ++I)
        {
            const double X = Mouth + 31. * (Thicket.FRand() - .5);
            if (X < 0. || X > LastX) continue;
            const double End = 1. + 11.9 * Thicket.FRand();
            const double Z = (Side < 0 ? 0. : double(LastZ)) + Side * End;
            const FVector2D Seat = Sample(X, Z);
            if (Seat.X > .15) continue;
            const double Group = Field.ShelfAt(X, Z);
            const bool bRock = Seat.X > -.017 || Thicket.FRand() < .22 + .29 * Group;
            const double Size = FMath::Square(Thicket.FRand());
            const double H = bRock ? .13 + Size * (.4 + 1.2 * Group)
                : .27 + Size * (.53 + 1.32 * FMath::SmoothStep(3., 11., End));
            const auto& Key = bRock ? RiverStone : H > .75 ? HillShrub : RiverGrass;
            Dressing.Add({Key, {X, Seat.Y - H * .09, Z}, H * (bRock ? 2.37 : 1.9),
                H, 361. * Thicket.FRand(), H > .43});
        }
    }

    auto CurrentAt = [&](double X, double Z, const FVector2D& BedUV, double WaterDepth)
    {
        const int32 Cell = Field.Nearest(X, Z);
        FVector2D Course = Field.Drift(X, Z, Cell);
        if (Course.IsNearlyZero()) return Course;
        const int32 Row = FMath::RoundToInt(Z);
        double Curl = 0., Break = 0.;
        // Let the current ruffle over the gravel crown in shallow streaks.
        // Use the actual triangulated depth and leave the deep run quiet.
        if (BedUV.Y > 0. && Field.Channel[Cell].Y - Field.Channel[Cell].X >= 5.)
            Break = .37 * BedUV.Y * FMath::SmoothStep(.02, .06, WaterDepth)
                * (1. - FMath::SmoothStep(.074, .14, WaterDepth));
        for (int32 I = FMath::Max(0, Row - 3); I <= FMath::Min(LastZ, Row + 2); ++I)
        for (const auto& Stone : Eddies[I])
        {
            const FVector2D V(Z - Stone.Y, Stone.X - X);
            const double Along = FVector2D::DotProduct(V, Course);
            const double Across = Course.X * V.Y - Course.Y * V.X;
            const double Radius = Stone.Z;
            const double Patch = (1. - FMath::SmoothStep(.0, Radius + .28, FMath::Abs(Across))) *
                FMath::SmoothStep(-Radius - .35, -.05, Along) * (1. - FMath::SmoothStep(.12, 1.4, Along));
            Break = FMath::Max(Break, Patch);
            Curl += Across * Patch * (1. - 2. * FMath::SmoothStep(.0, .7, Along));
        }
        // Direction deflects around the slab. Extra length marks broken crests.
        Course += FVector2D(-Course.Y, Course.X) * Curl;
        return Course.GetSafeNormal() * (1. + Break);
    };

    for (auto& S : Surfaces)
    {
        if (!S.bTerrain || !S.Mesh.IsValid()) continue;
        // The river bed and sheet below cover whole rectangles. Keep the
        // existing painted triangular prism on surveyed dry ground.
        if (S.HasDiagonal()) continue;
        // Reuse row extents to skip the dry supports and span the rest
        // of the dry plane with a single strip on each side of the stream.
        const int32 Z0 = FMath::Max(0, FMath::FloorToInt(S.MinZ) - 2);
        const int32 Z1 = FMath::Min(LastZ, FMath::CeilToInt(S.MaxZ) + 2);
        int32 Left = MapWidth, Right = -1;
        for (int32 Z = Z0; Z <= Z1; ++Z)
        {
            Left = FMath::Min(Left, Field.WetSpan[Z].X);
            Right = FMath::Max(Right, Field.WetSpan[Z].Y);
        }
        if (Left > Right || Left > S.MaxX + 2. || Right < S.MinX - 2.) continue;
        const double MinX = S.MinX == 0 ? -13. : S.MinX;
        const double MaxX = S.MaxX == LastX ? LastX + 13. : S.MaxX;
        const double MinZ = S.MinZ == 0 ? -13. : S.MinZ;
        const double MaxZ = S.MaxZ == LastZ ? LastZ + 13. : S.MaxZ;
        // Six intervals per metre resolve the ledge in the river corridor.
        // Both sheets use the same triangles, which keeps depth continuous
        // where a water vertex lands on a bed vertex or support seam.
        constexpr double BankResolution = 6.;
        const double NearX = FMath::Max(MinX, Left - 4.);
        const double FarX = FMath::Min(MaxX, Right + 4.);
        const double CampFarX = FMath::Min(MaxX, Right + 28.);
        // Fine 16.7 cm grid in the river corridor, plus a lightweight ~30 cm grid across the dry camp
        // meadow and paths so subtle drawn-only ground undulation and shallow ruts shade smoothly.
        TArray<double> GridX;
        if (MinX < NearX) GridX.Add(MinX);
        const int32 RiverSteps = FMath::Max(1, FMath::CeilToInt((FarX - NearX) * BankResolution));
        for (int32 I = 0; I <= RiverSteps; ++I)
            GridX.Add(FMath::Lerp(NearX, FarX, double(I) / RiverSteps));
        if (CampFarX > FarX + .25)
        {
            const int32 CampSteps = FMath::Max(1, FMath::CeilToInt((CampFarX - FarX) * 3.2));
            for (int32 I = 1; I <= CampSteps; ++I)
                GridX.Add(FMath::Lerp(FarX, CampFarX, double(I) / CampSteps));
        }
        if (MaxX > GridX.Last() + .01) GridX.Add(MaxX);
        const int32 NX = GridX.Num() - 1;
        const int32 NZ = FMath::CeilToInt((MaxZ - MinZ) * BankResolution);
        FChannelMesh Banks, Sheet;
        TArray<int32> WaterIndices;
        WaterIndices.Init(INDEX_NONE, (NX + 1) * (NZ + 1));
        auto RiverVertex = [&](int32 Index)
        {
            int32& Cached = WaterIndices[Index];
            if (Cached == INDEX_NONE)
            {
                FVector P = ToWorld(Banks.Points[Index]);
                const double BedY = P.Y;
                P.Y = WaterLevel + S.HeightAt({FMath::Clamp(P.X, S.MinX, S.MaxX), 0., FMath::Clamp(P.Z, S.MinZ, S.MaxZ)});
                Cached = Sheet.Points.Num();
                const double WaterDepth = P.Y - BedY;
                Sheet.Add(P, {WaterDepth, Banks.UV[Index].Y});
                Sheet.Flow.Add(CurrentAt(P.X, P.Z, Banks.UV[Index], WaterDepth));
            }
            return Cached;
        };
        for (int32 J = 0; J <= NZ; ++J)
        for (int32 I = 0; I <= NX; ++I)
        {
            const double X = GridX[I];
            const double Z = FMath::Lerp(MinZ, MaxZ, double(J) / NZ);
            const double Surface = S.HeightAt({FMath::Clamp(X, S.MinX, S.MaxX), 0., FMath::Clamp(Z, S.MinZ, S.MaxZ)});
            const FRiverSample F = Field.At(X, Z);
            // Fade drawn-only camp relief cleanly to zero at slab boundaries so adjacent slabs meet seamlessly.
            const double SlabEdge = FMath::Min(
                FMath::Min(X - S.MinX, S.MaxX - X), FMath::Min(Z - S.MinZ, S.MaxZ - Z));
            const double SlabFade = FMath::SmoothStep(0., 1.0, SlabEdge);
            const double Relief = Field.BedOffset(X, Z, F)
                + SlabFade * DrawnGroundRelief(X, Z, MapWidth, MapHeight, TerrainLayers, Built, F.Distance);
            Banks.Add({X, Surface + Relief, Z}, {F.Distance, F.Shallow});
            if (!I || !J) continue;
            const int32 D = Banks.Points.Num() - 1, C = D - 1, B = D - NX - 1, A = B - 1;
            Banks.Quad(A, NX + 1);
            if (F.Distance <= 0. && Banks.UV[A].X <= 0. && Banks.UV[B].X <= 0. && Banks.UV[C].X <= 0.) continue;
            Sheet.Triangle(RiverVertex(A), RiverVertex(C), RiverVertex(B));
            Sheet.Triangle(RiverVertex(B), RiverVertex(C), RiverVertex(D));
        }
        if (Sheet.Faces.IsEmpty()) continue;
        auto* Render = NewObject<UProceduralMeshComponent>(this);
        Render->SetupAttachment(GetRootComponent());
        Render->SetCanEverAffectNavigation(false);
        Render->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Render->SetCastShadow(false);
        Banks.Install(*Render, 0, Bed);
        Sheet.Install(*Render, 1, Water);
        Render->RegisterComponent();
        Geometry.Add(Render);
        ProtectGround(Render);
        S.bRiverMesh = true;
        S.Mesh->SetVisibility(false);
    }
}
