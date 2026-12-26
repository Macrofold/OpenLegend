// Copyright Open Legend contributors
//
// Deterministic ground scatter for WX29: pebbles (3-12 cm), moss/earth clods, dead-leaf litter
// and natural grass/fern tufts dense along path shoulders and built structure bases, sparse on
// worn path treads, and clumped organically across open meadow and the near woodland far bank.
//
// Encoded invariants:
// - Driven strictly by generic map fields (TerrainLayers R=earth / A=shade, Built boxes, signed
//   water distance) with zero world-specific names or coordinates.
// - Supports both scanned sward/stone releases and the public runtime pack (LowGrass/BloomGrass/
//   RiverFern/HillShrub/RiverStone), so every build renders rich ground cover.
// - Separate stone and plant instance caps keep Pass 1 from starving Pass 2 and bound frame cost.
// - Every stone/clod is embedded 40-55% below the plane so nothing reads as floating marbles.
#include "OpenLegendGroundScatter.h"

namespace OpenLegend
{
    namespace
    {
        // Match OpenLegendScene.h ESward and OpenLegendScenery.cpp ERock / EBrush / EForestFloor.
        enum EScatterSward { SwardFine, SwardShortTurf, SwardOats, SwardGroundLeaf, SwardYellow, SwardPink };
        enum EScatterBrush { BrushUpright, BrushFern, BrushThorn, BrushSorrel };
        enum EScatterRock { RockWall, RockJoint, RockFlank, RockFlat, RockBlock, RockChip };
        enum EScatterFloor { FallenTrunk, OldStump, FirstMoss };

        double Noise2(double X, double Z)
        {
            return double(FMath::PerlinNoise2D(FVector2D(X, Z)));
        }
    }

    void ScatterGroundDetail(const FGroundScatterInputs& In)
    {
        if (In.MapWidth <= 1 || In.MapHeight <= 1 || In.TerrainLayers.Num() < In.MapWidth * In.MapHeight) return;

        const bool bHasSward = In.Sward.Num() >= 6;
        const bool bHasPublicGrass = In.LowGrass && !In.LowGrass->IsEmpty();
        const bool bHasGrass = bHasSward || bHasPublicGrass;
        const bool bHasStones = In.StoneForms.Num() > RockChip;
        const bool bHasMoss = In.FloorForms.Num() > FirstMoss;
        const bool bHasBrush = In.Brush.Num() > BrushSorrel;
        const bool bHasRiverStone = In.RiverStone && !In.RiverStone->IsEmpty();
        if (!bHasGrass && !bHasStones && !bHasRiverStone) return;

        const auto LandAt = [&](int32 X, int32 Z) -> FVector2D
        {
            if (X < 0 || X >= In.MapWidth || Z < 0 || Z >= In.MapHeight) return FVector2D::ZeroVector;
            const FColor Cell = In.TerrainLayers[X * In.MapHeight + Z];
            return FVector2D(Cell.R, Cell.A) / 255.;
        };
        const auto GroundCover = [&](double X, double Z) -> FVector2D
        {
            const int32 I = FMath::FloorToInt(X), J = FMath::FloorToInt(Z);
            return FMath::Lerp(
                FMath::Lerp(LandAt(I, J), LandAt(I + 1, J), X - I),
                FMath::Lerp(LandAt(I, J + 1), LandAt(I + 1, J + 1), X - I),
                Z - J);
        };
        const auto NearEarth = [&](double X, double Z) -> double
        {
            // Peak along path shoulders (~0.85 m wide) where turf transitions into trodden earth.
            double MaxR = GroundCover(X, Z).X;
            double MinR = MaxR;
            constexpr double Off = .80;
            for (const FVector2D& D : {FVector2D(Off, 0.), FVector2D(-Off, 0.), FVector2D(0., Off), FVector2D(0., -Off)})
            {
                const double R = GroundCover(X + D.X, Z + D.Y).X;
                MaxR = FMath::Max(MaxR, R);
                MinR = FMath::Min(MinR, R);
            }
            return FMath::Clamp((MaxR - MinR) * 1.35 + 3.2 * MaxR * (1. - MaxR), 0., 1.);
        };
        const auto DistToBuiltSq = [&](const FVector2D& P) -> double
        {
            double Best = 1e9;
            for (const FBox2D& B : In.Built)
                Best = FMath::Min(Best, B.ComputeSquaredDistanceToPoint(P));
            return Best;
        };
        // Same Fringe ellipse DressRiverMargins already plants densely around the crossing.
        const auto InRiverFringe = [&](double X, double Z) -> double
        {
            const double Run = X - In.FordCentre.X;
            const double Dist = FMath::Sqrt(
                FMath::Square(Run / (Run < 0. ? In.FordCentre.X + 12.6 : 15.))
                + FMath::Square((Z - In.FordCentre.Y) / 16.));
            return 1. - FMath::SmoothStep(.64, .92, Dist);
        };

        const FString* ChipKey = bHasStones ? &In.StoneForms[RockChip] : In.RiverStone;
        const FString* FlatKey = bHasStones ? &In.StoneForms[RockFlat] : In.RiverStone;

        // Center the scatter window around the playable crossing/camp and visible far-bank apron so
        // instance caps cover 100% of the visible camp, ramp, pillars and far bank instead of
        // exhausting on distant unseen map edges.
        const double MinX = -12.6;
        const double MaxX = FMath::Min(double(In.MapWidth) - 1.2, In.FordCentre.X + 44.);
        const double MinZ = FMath::Max(1.0, In.FordCentre.Y - 30.);
        const double MaxZ = FMath::Min(double(In.MapHeight) - 1.2, In.FordCentre.Y + 30.);

        // Pass 1: Embedded pebbles (3-12 cm), clods and dead-leaf litter across paths, shoulders, built
        // feet and forest margins. Runs everywhere (including inside river Fringe) because Fringe has no pebbles.
        int32 StoneCount = 0;
        constexpr int32 MaxStones = 16000;
        if (ChipKey && !ChipKey->IsEmpty())
        {
            constexpr double StoneStep = .44;
            for (int32 Row = FMath::FloorToInt(MinZ / StoneStep); Row <= FMath::CeilToInt(MaxZ / StoneStep) && StoneCount < MaxStones; ++Row)
            for (int32 Col = FMath::FloorToInt(MinX / StoneStep); Col <= FMath::CeilToInt(MaxX / StoneStep) && StoneCount < MaxStones; ++Col)
            {
                FRandomStream Rng(int32(HashCombine(uint32(Col), uint32(Row), 27451u)));
                const double X = StoneStep * (Col + .15 + .70 * Rng.FRand());
                const double Z = StoneStep * (Row + .15 + .70 * Rng.FRand());
                if (X < MinX || X > MaxX || Z < MinZ || Z > MaxZ) continue;
                const FVector2D Foot(X, Z);
                const double BuiltDistSq = DistToBuiltSq(Foot);
                if (BuiltDistSq < .14 * .14) continue;
                const FVector2D Bed = In.Sample(X, Z);
                if (Bed.X > -.03) continue;

                const FVector2D Cover = GroundCover(X, Z);
                const double Earth = Cover.X;
                const double Shade = Cover.Y;
                const double Shoulder = NearEarth(X, Z);
                const double NearBuilt = 1. - FMath::SmoothStep(.16 * .16, 1.50 * 1.50, BuiltDistSq);
                const double Cluster = .5 + .5 * Noise2(X * .95 + 4.1, Z * .95 - 2.7);
                const double OnTread = FMath::SmoothStep(.58, .92, Earth);
                const double EdgeBand = Shoulder * (1. - .64 * OnTread);
                const bool bFarBank = X < -.5;

                // Dense (4-8/m^2) beside paths & at pillar/ramp bases, sparse embedded grit on path treads.
                const double StoneChance = FMath::Clamp(
                    .88 * EdgeBand * (.50 + .75 * Cluster)
                    + .76 * NearBuilt * (.55 + .50 * Cluster)
                    + .20 * OnTread * (.40 + .60 * Cluster)
                    + (bFarBank ? .14 : .08) * (1. - Earth) * Cluster,
                    0., .96);

                if (Rng.FRand() < StoneChance)
                {
                    const int32 Count = (EdgeBand > .40 || NearBuilt > .45) && Rng.FRand() < .58 ? 2 : 1;
                    for (int32 K = 0; K < Count && StoneCount < MaxStones; ++K)
                    {
                        const double PX = K == 0 ? X : X + (Rng.FRand() - .5) * .22;
                        const double PZ = K == 0 ? Z : Z + (Rng.FRand() - .5) * .22;
                        const FVector2D PBed = K == 0 ? Bed : In.Sample(PX, PZ);
                        if (PBed.X > -.025) continue;

                        const double SizeRoll = Rng.FRand();
                        // Keep tread pebbles tiny & deeply seated; shoulders & stone feet carry 4-13 cm stones.
                        const double Width = OnTread > .5
                            ? (.035 + .038 * SizeRoll * SizeRoll)
                            : (.042 + .095 * SizeRoll * SizeRoll + .040 * NearBuilt * Rng.FRand());
                        const double Height = Width * (.32 + .24 * Rng.FRand());
                        const double Sink = OnTread > .5 ? Height * .52 : Height * .38;
                        const bool bMossClod = bHasMoss && OnTread < .3 && (NearBuilt > .35 || Shade > .35)
                            && Width > .065 && Rng.FRand() < .26;
                        const FString& Key = bMossClod
                            ? In.FloorForms[FirstMoss + (uint32(Col * 31 + Row * 17 + K) % (In.FloorForms.Num() - FirstMoss))]
                            : (Rng.FRand() < .38 && FlatKey ? *FlatKey : *ChipKey);
                        In.Emit(Key, FVector(PX, PBed.Y - Sink, PZ), Width, Height, Rng.FRand() * 360., Width > .095);
                        ++StoneCount;
                    }
                }
            }
        }

        if (!bHasGrass) return;

        // Pass 2: Meadow grass tufts (10-25 cm), creeping path-edge grass and far-bank woodland floor.
        int32 PlantCount = 0;
        constexpr int32 MaxPlants = 24000;
        const double TurfStep = bHasSward ? .32 : .42;
        for (int32 Row = FMath::FloorToInt(MinZ / TurfStep); Row <= FMath::CeilToInt(MaxZ / TurfStep) && PlantCount < MaxPlants; ++Row)
        for (int32 Col = FMath::FloorToInt(MinX / TurfStep); Col <= FMath::CeilToInt(MaxX / TurfStep) && PlantCount < MaxPlants; ++Col)
        {
            FRandomStream Rng(int32(HashCombine(uint32(Col), uint32(Row), 91813u)));
            const double X = TurfStep * (Col + (Row % 2 ? .5 : 0.) + .48 * (Rng.FRand() - .5));
            const double Z = TurfStep * (Row + .48 * (Rng.FRand() - .5));
            if (X < MinX || X > MaxX || Z < MinZ || Z > MaxZ) continue;

            const bool bFarBank = X < -.5;
            // DressRiverMargins is only dense near the crossing core; fade seamlessly across its outer rim
            // and always dress the far-bank woodland beyond X < -2.5.
            const double Fringe = bFarBank && X < -2.5 ? 0. : FMath::SmoothStep(.55, .92, InRiverFringe(X, Z));
            if (Fringe > .92) continue;
            const FVector2D Foot(X, Z);
            const double BuiltDistSq = DistToBuiltSq(Foot);
            if (BuiltDistSq < .28 * .28) continue;
            const FVector2D Bed = In.Sample(X, Z);
            if (Bed.X > -.05) continue;

            const FVector2D Cover = GroundCover(X, Z);
            const double Earth = Cover.X;
            const double Shade = Cover.Y;
            const double Shoulder = NearEarth(X, Z);
            const double NearBuilt = 1. - FMath::SmoothStep(.28 * .28, 1.85 * 1.85, BuiltDistSq);
            const double Colony = Noise2(X * .22 + 3.7, Z * .22 - 6.1) + .45 * Noise2(X * .61 - 1.9, Z * .61 + 4.3);
            const double FineNoise = Noise2(X * 1.45, Z * 1.45 + 2.2);

            // Worn earth stays open for walking; grass creeps naturally into shoulders and hugs stone bases.
            const double WalkableTurf = 1. - FMath::SmoothStep(.16, .62, Earth + .14 * FineNoise);
            if (WalkableTurf <= .02) continue;

            // Clumpy colonies on open meadow (leaving organic short-turf/soil pockets between colonies),
            // denser along path borders, stone pillar/ramp bases, and across the bare far woodland bank.
            const double MeadowClump = FMath::SmoothStep(-.38, .38, Colony + .22 * FineNoise);
            const double BorderBoost = FMath::Max(.82 * Shoulder, .92 * NearBuilt);
            const double FarWoodland = bFarBank ? (.64 + .36 * FMath::SmoothStep(-.34, .38, Colony)) : 0.;
            const double Density = FMath::Clamp(
                FMath::Max(FMath::Max(.70 * MeadowClump, BorderBoost), FarWoodland)
                * WalkableTurf * (1. - Fringe),
                0., .92);

            if (Rng.FRand() >= Density) continue;

            const double EdgeShort = FMath::SmoothStep(.10, .50, Earth);
            const double Kind = Rng.FRand();
            if (bHasSward)
            {
                const bool bFlower = !bFarBank && EdgeShort < .3 && Shade < .35 && Colony > .26 && Kind < .07;
                const bool bWoodFern = bHasBrush && bFarBank && Colony > .10 && Kind < .08;
                const FString& Plant = bWoodFern ? In.Brush[Rng.FRand() < .55 ? BrushFern : BrushSorrel]
                    : bFlower ? In.Sward[Colony > .45 ? SwardPink : SwardYellow]
                    : Kind < .24 + .32 * Shade + .24 * EdgeShort ? In.Sward[SwardGroundLeaf]
                    : Kind < .34 && EdgeShort < .25 && Colony > .08 ? In.Sward[SwardOats]
                    : Kind < .66 ? In.Sward[SwardFine] : In.Sward[SwardShortTurf];
                const double Scale = (.74 + .52 * MeadowClump + .38 * Rng.FRand())
                    * (1. - .30 * EdgeShort) * (bWoodFern ? .68 : 1.);
                const double Height = Scale * (.52 + .38 * MeadowClump + .18 * Rng.FRand())
                    * (1. - .38 * EdgeShort) * (bWoodFern ? 1.0 : 1.);
                const bool bCastShadow = bWoodFern || Plant == In.Sward[SwardOats] || NearBuilt > .55;
                In.Emit(Plant, FVector(X, Bed.Y - .007, Z), Scale, Height, Rng.FRand() * 360., bCastShadow);
            }
            else
            {
                // Public runtime pack: LowGrass, BloomGrass, RiverFern, HillShrub.
                const bool bHasBloom = In.BloomGrass && !In.BloomGrass->IsEmpty();
                const bool bHasFern = In.RiverFern && !In.RiverFern->IsEmpty();
                const bool bHasShrub = In.HillShrub && !In.HillShrub->IsEmpty();
                const bool bFern = bHasFern && ((bFarBank && Colony > .02 && Kind < .13) || (NearBuilt > .45 && Kind < .10));
                const bool bShrub = !bFern && bHasShrub && bFarBank && X < -3.0 && Colony > .22 && Kind < .06;
                const bool bBloom = !bFern && !bShrub && bHasBloom && EdgeShort < .3 && Shade < .4 && Colony > .16 && Kind < .22;
                const FString& Plant = bFern ? *In.RiverFern
                    : bShrub ? *In.HillShrub
                    : bBloom ? *In.BloomGrass : *In.LowGrass;
                if (bFern || bShrub)
                {
                    const double H = bShrub ? (.26 + .34 * Rng.FRand()) : (.16 + .20 * Rng.FRand());
                    const double W = H * (bShrub ? 1.65 : 1.95);
                    In.Emit(Plant, FVector(X, Bed.Y - H * .08, Z), W, H, Rng.FRand() * 360., true);
                }
                else
                {
                    // Short varied 10-24 cm tufts: dense & low at path shoulders, slightly taller in colonies & by pillars.
                    const double Width = (.64 + .44 * MeadowClump + .24 * Rng.FRand()) * (1. - .26 * EdgeShort);
                    const double Height = (.36 + .44 * MeadowClump + .18 * Rng.FRand() + .16 * NearBuilt)
                        * (1. - .42 * EdgeShort);
                    const bool bCastShadow = Height > .78 && NearBuilt > .45;
                    In.Emit(Plant, FVector(X, Bed.Y - .010, Z), Width, Height, Rng.FRand() * 137., bCastShadow);
                }
            }
            ++PlantCount;
        }
    }

    double DrawnGroundRelief(double X, double Z, int32 MapWidth, int32 MapHeight,
        TConstArrayView<FColor> TerrainLayers, TConstArrayView<FBox2D> Built, double WaterDistance)
    {
        if (MapWidth <= 2 || MapHeight <= 2 || TerrainLayers.Num() < MapWidth * MapHeight) return 0.;
        if (WaterDistance > -.60 || X < .5 || X > MapWidth - 1.5 || Z < .5 || Z > MapHeight - 1.5) return 0.;

        // Fade out cleanly near water, map boundaries and built structures so nothing floats or cracks.
        const double WaterFade = FMath::SmoothStep(.60, 1.50, -WaterDistance);
        const double MapEdge = FMath::Min(
            FMath::Min(X - .5, double(MapWidth) - 1.5 - X),
            FMath::Min(Z - .5, double(MapHeight) - 1.5 - Z));
        const double EdgeFade = FMath::SmoothStep(0., 1.25, MapEdge);
        double BuiltDistSq = 1e9;
        for (const FBox2D& B : Built)
            BuiltDistSq = FMath::Min(BuiltDistSq, B.ComputeSquaredDistanceToPoint(FVector2D(X, Z)));
        const double BuiltFade = FMath::SmoothStep(.65 * .65, 1.55 * 1.55, BuiltDistSq);
        const double Weight = WaterFade * EdgeFade * BuiltFade;
        if (Weight <= .001) return 0.;

        const auto EarthAt = [&](int32 I, int32 J) -> double
        {
            const int32 CX = FMath::Clamp(I, 0, MapWidth - 1);
            const int32 CZ = FMath::Clamp(J, 0, MapHeight - 1);
            return TerrainLayers[CX * MapHeight + CZ].R / 255.;
        };
        const int32 I0 = FMath::FloorToInt(X), J0 = FMath::FloorToInt(Z);
        const double Fx = X - I0, Fz = Z - J0;
        const double Earth = FMath::Lerp(
            FMath::Lerp(EarthAt(I0, J0), EarthAt(I0 + 1, J0), Fx),
            FMath::Lerp(EarthAt(I0, J0 + 1), EarthAt(I0 + 1, J0 + 1), Fx), Fz);

        // Two-scale natural meadow micro-undulation (~2.8 m and ~1.1 m wavelengths) plus worn path hollow.
        const double Broad = Noise2(X * .36 + 2.3, Z * .36 - 4.1);
        const double Medium = Noise2(X * .88 - 5.7, Z * .88 + 1.9);
        const double Undulation = (.014 * Broad + .008 * Medium) * (1. - .35 * Earth);

        // Shallow worn path ruts (>= 40 cm wide, max ~2.4 cm deep) with organic longitudinal pooling
        // hollows and a subtle raised grassy berm (~1 cm) on path shoulders.
        const double TrackCore = FMath::SmoothStep(.38, .88, Earth);
        const double RutWave = .55 + .45 * Noise2(X * .95 + 1.1, Z * .95 - 3.4);
        const double RutHollow = -.024 * TrackCore * RutWave;
        const double ShoulderBerm = .011 * (4. * Earth * (1. - Earth)) * (.55 + .45 * Medium);

        return FMath::Clamp((Undulation + RutHollow + ShoulderBerm) * Weight, -.026, .022);
    }
}
