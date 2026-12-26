#include "OpenLegendScene.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/ConfigCacheIni.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGroundScatter.h"
#include "OpenLegendHorizon.h"
#include "OpenLegendShelves.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

using namespace OpenLegend;

namespace
{
    // Mesh roles within the brush and stone groups in the field recipe.
    enum EBrush { BrushUpright, BrushFern, BrushThorn, BrushSorrel, BrushHazel, BrushSeedSpire };
    enum ERock { RockWall, RockJoint, RockFlank, RockFlat, RockBlock, RockChip };
    enum EForestFloor { FallenTrunk, OldStump, FirstMoss };
}

void AOpenLegendScene::ClearScenery()
{
    for (const auto& Part : Scenery)
        if (Part.IsValid()) Part->DestroyComponent();
    Scenery.Reset();
    SceneryRocks.Reset();
    ProtectedGround.RemoveAll([](const auto& Part){ return !Part.IsValid(); });
}

// Dress a crossing from its public, traversable water cells. The interval of
// short turf through the taller sedges lines up with the actual way across.
double AOpenLegendScene::DressRiverMargins(TArray<FSceneryPlacement>& Dressing, TConstArrayView<FBox2D> Built,
    TConstArrayView<FColor> TerrainLayers, const TBitArray<>& Flowing, const TBitArray<>& NearPool,
    TFunctionRef<FVector2D(double, double)> Sample)
{
    if (!bLandscapeHorizon || !Dressing.ContainsByPredicate([&](const FSceneryPlacement& D)
        { return D.Foot.X < 0. && D.Key == RiverStone; })) return 0.;
    // A few low colonies on the dry lips of still water. The signed
    // clearance comes from the rendered bank, including its inlets. Thin
    // early on packed ground so the approach stays open.
    if (!Sward.IsEmpty())
    {
        for (TConstSetBitIterator<> It(NearPool); It; ++It)
        {
            const int32 Cell = It.GetIndex();
            FRandomStream Rng(int32(HashCombine(uint32(Cell), 13781u)));
            for (int32 I = 0; I < 36; ++I)
            {
                const double X = Cell / MapHeight - .5 + (I % 6 + Rng.FRand()) / 6.;
                const double Z = Cell % MapHeight - .5 + (I / 6 + Rng.FRand()) / 6.;
                if (X < 0. || Z < 0. || X > MapWidth - 1 || Z > MapHeight - 1) continue;
                const FVector2D Bed = Sample(X, Z);
                const double Reach = TerrainLayers[Cell].R ? .071 : .136;
                if (Bed.X > .012 || Bed.X < -Reach) continue;
                const double Patch = FMath::PerlinNoise2D(FVector2D(X, Z) * 1.61 + FVector2D(.7, 3.2));
                if (Built.ContainsByPredicate([&](const FBox2D& B)
                    { return B.ComputeSquaredDistanceToPoint({X, Z}) < .32 * .32; })) continue;
                // Where the turf breaks, partly bury small stones on both
                // sides of the waterline. Keep roots on the dry side.
                if (Bed.X > -.029 && Patch < -.09 && Rng.FRand() < .48)
                {
                    const double Width = .055 + .16 * FMath::Square(Rng.FRand());
                    Dressing.Add({RiverStone, FVector(X, Bed.Y - .004, Z), Width, Width * .36, Rng.FRand()*360., true});
                    continue;
                }
                const double Cover = FMath::SmoothStep(-.23, .26, Patch)
                    * (1. - FMath::SmoothStep(.028, Reach, -Bed.X));
                if (Bed.X > -.008 || Rng.FRand() >= Cover) continue;
                const double Size = .91 + .54 * Cover + .31 * Rng.FRand();
                const double Kind = Rng.FRand();
                const auto& Plant = Kind < .33 && Patch > .14 ? Sward[SwardGroundLeaf] :
                    Kind < .62 ? Sward[SwardFine] : Sward[SwardShortTurf];
                Dressing.Add({Plant, FVector(X, Bed.Y - .006, Z), Size, Size * (.71 + .43 * Cover), Rng.FRand()*360., true});
            }
        }
    }
    FVector2D Cross(0., 0.);
    int32 Count = 0;
    for (int32 X = 0; X < MapWidth; ++X)
    for (int32 Z = 0; Z < MapHeight; ++Z)
    {
        const auto Cell = TerrainLayers[X * MapHeight + Z];
        if (!Cell.B || !Flowing[X * MapHeight + Z]) continue;
        if (Count && FMath::Abs(Z - Cross.Y / Count) > 2.) continue;
        Cross += FVector2D(X, Z);
        ++Count;
    }
    if (!Count) return 0.;
    Cross /= Count;
    FordCentre = Cross;

    // Only the decorative scan gets this thinning. The original tree trunks
    // used by camera sweeps and picking keep their transforms and geometry.
    // Collect the footprint first. Removal compacts the placement array.
    TArray<FBox2D> Ledges;
    for (const auto& D : Dressing)
        if (D.Key == RiverStone && D.Foot.X < 0. && D.Width >= 1.25 && FMath::Abs(D.Foot.Z - Cross.Y) < 11.)
        {
            const FVector2D At(D.Foot.X, D.Foot.Z);
            const FVector2D Extent(.58 * D.Width, .67 * D.Width);
            Ledges.Emplace(At - Extent, At + Extent);
        }
    Dressing.RemoveAll([&](const FSceneryPlacement& D)
    {
        if (D.Key != HillTree) return false;
        if (Sample(D.Foot.X, D.Foot.Z).X > -.012) return true;
        const FVector2D Root(D.Foot.X, D.Foot.Z);
        if (Ledges.ContainsByPredicate([&](const FBox2D& B) { return B.ExpandBy(.19).IsInside(Root); })) return true;
        return D.Foot.X < 0. && FMath::Abs(D.Foot.Z - Cross.Y) < .48 * D.Width + 1.3;
    });
    const auto Noise = [](double U, double V) { return double(FMath::PerlinNoise2D(FVector2D(U, V))); };
    // Blend earth and crown cover across the paint cells.
    const auto LandAt = [&](int32 X, int32 Z)
    {
        if (X < 0 || X >= MapWidth || Z < 0 || Z >= MapHeight) return FVector2D::ZeroVector;
        const FColor Cell = TerrainLayers[X * MapHeight + Z];
        return FVector2D(Cell.R, Cell.A) / 255.;
    };
    const auto GroundCover = [&](double X, double Z)
    {
        const int32 I = FMath::FloorToInt(X), J = FMath::FloorToInt(Z);
        return FMath::Lerp(FMath::Lerp(LandAt(I, J), LandAt(I + 1, J), X - I),
            FMath::Lerp(LandAt(I, J + 1), LandAt(I + 1, J + 1), X - I), Z - J);
    };
    const bool bScans = !Sward.IsEmpty();
    // The clumps baked for the public pack span almost a metre. The natural
    // grasses are individual plants with a 10–20 cm spread.
    // Key each site by its grid coordinates so edits elsewhere cannot move it.
    const double VergeEnd = FMath::Min(MapWidth - 1., Cross.X + 15.);
    const double EndX = bScans ? FMath::Min(MapWidth - 1., Cross.X + 25.) : VergeEnd;
    const auto TrackZ = [&](double Run)
    {
        // Match the two bends in OutdoorSurface. Keep the actual landing
        // fixed and let the footpath meander as the ground opens out.
        const double Bend = .26 * FMath::Sin(1.03 * Run - .26) + .16 * FMath::Sin(.58 * Run + .56);
        return Cross.Y + .14 * FMath::Max(0., Run) + .38 * FMath::Sin(Run * .63)
            + Bend * FMath::SmoothStep(1.2, 4., Run);
    };
    // The painted road can start beyond the first thinning of the turf.
    // Follow the bend as far as the first strip of continuous earth within
    // the verge. Don't extend a trail onto another stretch of water.
    double FadeFrom = 7.2;
    for (int32 X = FMath::CeilToInt(Cross.X + FadeFrom); X < VergeEnd; ++X)
    {
        const int32 Z = FMath::RoundToInt(TrackZ(X - Cross.X));
        if (Z < 0 || Z >= MapHeight || TerrainLayers[X * MapHeight + Z].G) break;
        if (TerrainLayers[X * MapHeight + Z].R && TerrainLayers[(X + 1) * MapHeight + Z].R)
        {
            FadeFrom = X - Cross.X;
            break;
        }
    }
    const double StartZ = FMath::Max(-10., Cross.Y - 16.);
    const double EndZ = FMath::Min(MapHeight - 1., Cross.Y + 17.);
    constexpr double StartX = -12.6;
    // A saved tuft describes a patch, not a single 15 cm plant. Reuse its
    // cleared footprint and the rendered bank. The ford has its own planting
    // below. A smooth overlap keeps that clearing and its sight lines intact.
    if (bScans)
    {
        const int32 Saved = Dressing.Num();
        // Bound the scan instances expanded from a release (SP07). Thin
        // proportionally so the last meadow still grows under pressure.
        constexpr int32 MaxPatchSamples = 128, MaxFieldSamples = 380000;
        TArray<uint8> Samples;
        Samples.SetNumZeroed(Saved);
        TSet<FIntPoint> Stems;
        int64 Total = 0;
        for (int32 Index = 0; Index < Saved; ++Index)
        {
            const auto& Patch = Dressing[Index];
            if (CanopyKeys.Contains(Patch.Key))
                Stems.Add({FMath::RoundToInt32(Patch.Foot.X), FMath::RoundToInt32(Patch.Foot.Z)});
            if (Patch.Key != RiverGrass) continue;
            const double Outside = FMath::SmoothStep(12., 18.,
                FMath::Sqrt(FMath::Square((Patch.Foot.X - Cross.X) * .66) + FMath::Square(Patch.Foot.Z - Cross.Y)));
            const double Vigor = FMath::SmoothStep(.12, .58, Patch.Height);
            const double Need = Outside * FMath::Square(Patch.Width) * (8.5 + 5.6 * Vigor);
            Samples[Index] = FMath::RoundToInt(FMath::Min(Need, double(MaxPatchSamples)));
            Total += Samples[Index];
        }
        const double Density = Total > MaxFieldSamples ? double(MaxFieldSamples) / Total : 1.;
        Dressing.Reserve(Saved + int32(FMath::Min<int64>(MaxFieldSamples, Total)));
        for (int32 Index = 0; Index < Saved; ++Index)
        {
            const int32 PlantCount = FMath::FloorToInt(Samples[Index] * Density);
            if (!PlantCount) continue;
            const auto Patch = Dressing[Index]; // Appends can move the array.
            const double U = Patch.Foot.X, V = Patch.Foot.Z;
            FRandomStream Random(int32(HashCombine(GetTypeHash(FMath::RoundToInt(U * 100.)),
                GetTypeHash(FMath::RoundToInt(V * 100.)), GetTypeHash(int64(Patch.Seed)))));
            const double Colony = Noise(.21 * U + 5.8, .21 * V);
            const double Flourish = Noise(.11 * U, .11 * V - 3.4) + .39 * Colony;
            const double Copse = Noise(.16 * U - 4., .16 * V + 5.) + .31 * Colony;
            // Rest decaying wood inside an already cleared patch. A separate
            // draw keeps the herb pattern stable. Leave the sunny rides open.
            const uint32 Litter = uint32(Random.GetInitialSeed()) * 0x9e3779b9u;
            if (Litter % 11 == 0 && Patch.Width > 1.65 && GroundCover(U, V).Y > .52)
            {
                const bool bLog = Patch.Width > 2.24 && (Litter & 2);
                const double Span = FMath::Min(Patch.Width * .87, bLog ? 3.05 : 1.35);
                const double Reach = bLog ? Span * .53 : Span * .68;
                bool bClear = Sample(U, V).X < -.15;
                for (int32 X = FMath::RoundToInt(U - Reach); bClear && X <= FMath::RoundToInt(U + Reach); ++X)
                for (int32 Z = FMath::RoundToInt(V - Reach); bClear && Z <= FMath::RoundToInt(V + Reach); ++Z)
                    bClear = !Stems.Contains({X, Z}) && LandAt(X, Z).X < .1;
                if (bClear)
                {
                    Stems.Add({FMath::RoundToInt32(U), FMath::RoundToInt32(V)});
                    Dressing.Add({FloorForms[bLog ? FallenTrunk : OldStump], Patch.Foot, Span,
                        Span * (bLog ? .095 : .36), double(Litter % 360), true});
                }
            }
            const double Vigor = FMath::SmoothStep(.12, .58, Patch.Height);
            const double Bearing = Random.FRand() * UE_TWO_PI;
            bool bFirst = true;
            for (int32 I = 0; I < PlantCount; ++I)
            {
                const double Angle = Bearing + 2.399963 * I + .41 * Random.FRand();
                const double Radius = .52 * Patch.Width * FMath::Sqrt((I + Random.FRand()) / PlantCount);
                const double X = U + Radius * FMath::Cos(Angle), Z = V + Radius * FMath::Sin(Angle);
                if (X < 0. || Z < 0. || X > MapWidth - 1 || Z > MapHeight - 1) continue;
                const FVector2D Land = LandAt(FMath::RoundToInt(X), FMath::RoundToInt(Z));
                if (Land.X > .5) continue;
                const FVector2D Bed = Sample(X, Z);
                if (Bed.X > -.022) continue;
                // Keep the hard exclusion above. Short herbs replace the
                // tall fringe before the last permitted roots on worn soil.
                const FVector2D Cover = GroundCover(X, Z);
                const double Wear = FMath::SmoothStep(.03, .53, Cover.X);
                const double Pocket = Noise(.93 * X, .93 * Z);
                const double Shade = FMath::SmoothStep(.18, .92, Cover.Y - .21 * Pocket);
                const double Kind = Random.FRand();
                // Broken light carries drifts of shade leaves. Let the litter
                // show through between them instead of carpeting every trunk.
                const double Herb = FMath::SmoothStep(-.22, .27, Colony + .57 * Pocket);
                const bool bSorrel = Shade > .24 && Kind < .53 * Herb * Shade;
                const bool bFlowers = Flourish + .42 * Pocket > .15 &&
                    Kind < .24 * (1. - Wear) * (1. - Shade);
                const auto& Model = bFlowers ? Sward[Colony > .13 ? SwardPink : SwardYellow] :
                    bSorrel ? Brush[BrushSorrel] :
                    Kind < .13 + .52 * Shade + .25 * Wear - .14 * Pocket ? Sward[SwardGroundLeaf] :
                    Kind < .12 + .22 * Vigor && Colony > -.18 ? Sward[SwardOats] :
                    Kind < .33 + .38 * Vigor ? Sward[SwardFine] : Sward[SwardShortTurf];
                // The grass scans span 19–26 cm. Overlap leaves within
                // colonies, keeping the seed heads fine at shoulder height.
                const double Spread = (1.45 + .89 * Vigor + .74 * Random.FRand()) *
                    (1. - .31 * Wear) * (1. - .28 * Shade);
                const double H = Spread * (.57 + .31 * Vigor + .16 * Random.FRand()) *
                    (1. - .53 * Wear + .21 * Pocket) * (1. - .27 * Shade) *
                    (bFlowers ? 1. + .39 * Herb : 1.);
                FSceneryPlacement Plant{Model, {X, Bed.Y - .008, Z}, Spread, H, Random.FRand() * 360.,
                    Patch.bShadow || bFlowers || Model == Sward[SwardOats]};
                if (!bFirst && Kind > 1. - Shade * (.77 - .54 * Herb)) continue;
                // String fern colonies along broken shade, with scrub in
                // brighter gaps. Trade a tuft inside the cleared patch and
                // fit the rotated scan within the remaining radius.
                if ((I == 3 || I == 8) && Wear < .08 && Bed.X < -.2 &&
                    Copse + .23 * Pocket > .37 - .26 * Shade && Kind < .54 &&
                    !Stems.Contains({FMath::RoundToInt32(X), FMath::RoundToInt32(Z)}))
                {
                    const bool bFern = Shade > .37 || I == 8;
                    const double Room = .5 * Patch.Width - Radius;
                    const double Scale = FMath::Min((bFern ? 1.08 : .68) + .26 * Pocket,
                        Room / (bFern ? .79 : 1.29));
                    if (Scale > (bFern ? .46 : .37))
                    {
                        Plant.Key = Brush[bFern ? BrushFern : BrushUpright];
                        Plant.Width = Plant.Height = Scale;
                        Plant.bShadow = true;
                    }
                }
                if (bFirst) Dressing[Index] = MoveTemp(Plant);
                else Dressing.Add(MoveTemp(Plant));
                bFirst = false;
            }
        }
    }
    const double StepX = bScans ? .151 : .31, StepZ = StepX * .866;
    for (int32 Row = FMath::FloorToInt(StartZ / StepZ); Row <= FMath::CeilToInt(EndZ / StepZ); ++Row)
    for (int32 Col = FMath::FloorToInt(StartX / StepX); Col <= FMath::CeilToInt(EndX / StepX); ++Col)
    {
        FRandomStream Rng(int32(HashCombine(uint32(Col), uint32(Row), 4351u)));
        const double X = StepX * (Col + (Row % 2 ? .5 : 0.) + .36 * (Rng.FRand() - .5));
        const double Z = StepZ * (Row + .36 * (Rng.FRand() - .5));
        if (X < StartX || X > EndX || Z < StartZ || Z > EndZ) continue;
        const FVector2D Foot(X, Z);
        const double Size = 1.03 + .24 * Rng.FRand();
        const double ClearanceSquared = FMath::Square(bScans ? .32 : .48 * Size);
        if (Built.ContainsByPredicate([&](const FBox2D& B)
            { return B.ComputeSquaredDistanceToPoint(Foot) <= ClearanceSquared; })) continue;
        const double Patch = Noise(X*.36, Z*.36) + .46 * Noise(X*.81 + 8., Z*.81);
        const double Run = X - Cross.X;
        const double Distance = FMath::Sqrt(FMath::Square(Run / (Run < 0. ? Cross.X - StartX : 15.)) +
            FMath::Square((Z - Cross.Y) / 16.));
        const double Fringe = 1. - FMath::SmoothStep(.68, .94, Distance + .044 * Patch);
        const double Clearing = bScans ? FMath::SmoothStep(8., 13., Run) *
            (1. - FMath::SmoothStep(17., 24., Run + 1.4 * Patch)) *
            (1. - FMath::SmoothStep(6., 12., FMath::Abs(Z - Cross.Y) + Patch)) : 0.;
        if (Fringe <= 0. && Clearing <= 0.) continue;

        // Match the packed soil in OutdoorSurface. Leave its centre bare.
        // Vary the distance to the first plants along each shoulder.
        const double OffTrack = Z - TrackZ(Run);
        const double Path = FMath::Abs(OffTrack + .23 * Patch);
        const double Trail = FMath::SmoothStep(-6.3, -.8, Run) * (1. - FMath::SmoothStep(FadeFrom, FadeFrom + 3.4, Run));
        const double Flare = FMath::SmoothStep(7.2, 12., Run);
        const double Shoulder = FMath::SmoothStep(1.2, 4., Run) * (OffTrack < 0.
            ? .24 * FMath::Sin(1.32 * Run + .5) : .27 * FMath::Sin(.97 * Run - .6));
        const double Tread = 1. - Trail * (1. - FMath::SmoothStep(.49 + .43 * Shoulder, 1.12 + .30 * Flare + Shoulder, Path));
        if (Tread <= 0.) continue;
        const FVector2D Land = GroundCover(X, Z);
        const double Earth = Land.X + Patch * Land.X * (1. - Land.X);
        const double Turf = 1. - FMath::SmoothStep(.23, .92, Earth);
        if (Turf <= 0.) continue;
        const FVector2D Bed = Sample(X, Z);
        if (Bed.X > -.012) continue;
        const double Bank = FMath::SmoothStep(.012, .074, -Bed.X + .028 * Patch);
        // Beyond the tall verge, grow low islands of turf and creeping
        // leaves. Leave gaps on the trampled approach and at the waterline.
        // Keep their random sequence independent of the established meadow.
        if (Clearing > 0. && Fringe < 1. && Bed.X < -.065 && Tread > .55)
        {
            const double Swath = Noise(.39*X - .18*Z, .23*X + .51*Z) + .54 * Noise(.86*Z, .83*X);
            const double Cover = FMath::SmoothStep(-.07, .42, Swath) * (1. - Fringe) * Clearing * Turf * Tread;
            FRandomStream Low(int32(HashCombine(uint32(Col), uint32(Row), 7343u)));
            if (Low.FRand() < .69 * Cover)
            {
                const double Kind = Low.FRand();
                const auto& Plant = Kind < .025 && Swath > .36 ? Sward[SwardYellow] :
                    Kind < .19 ? Sward[SwardGroundLeaf] : Kind < .43 ? Sward[SwardFine] : Sward[SwardShortTurf];
                const double Tuft = .81 + .39 * Cover + .38 * Low.FRand();
                Dressing.Add({Plant, FVector(X, Bed.Y - .006, Z), Tuft, Tuft * (.52 + .36 * Cover), Low.FRand()*360., true});
            }
        }
        if (Fringe <= 0.) continue;
        const double Coverage = Turf * Bank * Fringe * Tread;
        const double Damp = 1. - FMath::SmoothStep(.035, .19, -Bed.X);
        const double Open = FMath::SmoothStep(4.3, 8.3, Run);
        if (bScans)
        {
            // Colonies of low leaves, flowers and seed heads break up both
            // the silhouette and the pattern of light through the meadow.
            const double Colony = Noise(X*.65 + 8.3, Z*.65 - .6);
            const double Thicket = Noise(X*.21 + 1.4, Z*.21);
            const double Vigor = FMath::SmoothStep(-.55, .39, Patch + .24 * Damp - .23 * Land.Y);
            if (Rng.FRand() >= Coverage * (.36 + .82 * Vigor)) continue;
            const double Scale = (.97 + .61 * Vigor + .44 * Rng.FRand()) * (1. - .23 * Open);
            const double Kind = Rng.FRand();
            const bool bBroad = Colony < -.14 && Kind < .58;
            const bool bBloom = Colony > .24 && Kind < .33 && Land.Y < .5;
            const auto& Plant = bBloom ? Sward[Thicket < .0 ? SwardPink : SwardYellow] :
                bBroad ? (Thicket < -.19 ? Brush[BrushSorrel] : Sward[SwardGroundLeaf]) :
                Kind < .19 * Vigor * Tread ? Sward[SwardOats] :
                Kind < .52 * Vigor * Tread ? Sward[SwardFine] : Sward[SwardShortTurf];
            const double H = Scale * (.76 + .32 * Tread + .12 * Rng.FRand());
            Dressing.Add({Plant, FVector(X, Bed.Y - .006, Z), Scale, H, Rng.FRand()*360., true});

            // Keep woody forms out of the playable strip. Its shade gets small
            // herbaceous plants only. Beyond the ford, blend into taller scrub.
            if (Path < 1.28 || Rng.FRand() > .014 + .032 * Vigor || Bed.X > -.042) continue;
            const bool bOuter = X < -2.5 && Path > 2.3;
            const double Chance = Rng.FRand();
            const int32 Type = !bOuter ? BrushSeedSpire :
                Thicket > .22 && Chance < .19 ? BrushHazel : Chance < .26 ? BrushUpright :
                Chance < .53 ? BrushThorn : Chance < .85 ? BrushFern : BrushSeedSpire;
            const double Spread = bOuter ? .57 + .58 * Rng.FRand() : .41 + .36 * Rng.FRand();
            if (bOuter && Built.ContainsByPredicate([&](const FBox2D& B)
                { return B.ComputeSquaredDistanceToPoint(Foot) < FMath::Square(2. * Spread); })) continue;
            Dressing.Add({Brush[Type], FVector(X, Bed.Y - .024, Z), Spread, Spread, Rng.FRand()*360., true});
            continue;
        }
        if (Rng.FRand() >= Coverage) continue;
        const double Growth = FMath::Clamp(.81 + .51 * Patch + .38 * Rng.FRand(), .57, 1.36);
        const double Wild = FMath::SmoothStep(.48, 1.95, Path);
        const double Tall = (1.02 + .24 * Damp - .42 * Open - .10 * Land.Y) * Growth;
        const double Height = FMath::Lerp(.53, Tall, Wild)
            * FMath::Lerp(.67, 1., FMath::Min(Turf, Bank));
        const bool bFlowers = Wild > .36 && Damp < .83
            && Noise(X*.49 + .81, Z*.49) > .13 && Rng.FRand() < .28;
        const FString& Plant = bFlowers ? BloomGrass : LowGrass;
        Dressing.Add({Plant, FVector(X, Bed.Y - .010, Z), Size, Height, Rng.FRand() * 103., Height > .82});

        // Interrupted bands of woody ground cover root the far trees. Stay
        // out of the water and the sightline down the shallow gravel bar.
        if (X < -3. && Path > 2.1 && Bed.X < -.06 && Patch > .05 && Rng.FRand() < .047)
        {
            const double H = .27 + .62 * Rng.FRand() + .40 * Patch;
            const double W = H * 1.7;
            if (Built.ContainsByPredicate([&](const FBox2D& B)
                { return B.ComputeSquaredDistanceToPoint(Foot) < .5 * W * W; })) continue;
            const auto& Key = Rng.FRand() < .48 ? HillShrub : RiverFern;
            Dressing.Add({Key, FVector(X, Bed.Y - H*.07, Z), W, H, Rng.FRand()*91., true});
        }
    }
    ScatterGroundDetail({
        MapWidth, MapHeight, Cross, TerrainLayers, Built, Sward, Brush, StoneForms, FloorForms,
        &RiverStone, &LowGrass, &BloomGrass, &RiverFern, &HillShrub, Sample,
        [&](const FString& Key, FVector Foot, double Width, double Height, double Seed, bool bShadow)
        {
            Dressing.Add({Key, Foot, Width, Height, Seed, bShadow});
        },
    });
    return FadeFrom;
}

// The original landscape has a 13 m visual border for its outlying trees.
// Extend each edge at the same clamped ground height used to place those trees.
// This mesh never participates in picking, movement, sight or camera collision.
void AOpenLegendScene::AddSurroundingGround(TArray<FSceneryPlacement>& OutDistant,
    OpenLegend::FPlaceCliff Face)
{
    constexpr double Margin = 13;
    TArray<FVector> Vertices, Normals;
    TArray<int32> Triangles;
    UMaterialInterface* Verge = nullptr;
    FRandomStream Fringe(1921);
    for (const auto& Surface : Surfaces)
    {
        if (!Surface.bTerrain) continue;
        // Continue the same world-space material across the visible boundary.
        // The hills use their own material beyond the apron.
        if (!Surface.bRiverMesh && !Verge && Surface.Mesh.IsValid()) Verge = Surface.Mesh->GetMaterial(0);
        const auto AddStrip = [&](double X0, double X1, double Z0, double Z1)
        {
            // A split support has only two outer edges. At a corner shared
            // by both halves, submit the flat corner apron only once.
            if (Surface.HasDiagonal())
            {
                const FVector Mid(FMath::Clamp((X0 + X1) * .5, Surface.MinX, Surface.MaxX), 0.,
                    FMath::Clamp((Z0 + Z1) * .5, Surface.MinZ, Surface.MaxZ));
                if (!Surface.Contains(Mid) || (Surface.DiagonalNormal.X < 0. &&
                    FMath::Abs(Surface.DiagonalGap(Mid)) < 1.e-8)) return;
            }
            // River-rendered supports already include this strip. Their
            // side margins are dry beyond 6.5 m, where FRiverField::At
            // leaves the original plane intact. Keep both outlets clear.
            if (!Surface.bRiverMesh)
            {
                const int32 Base = Vertices.Num();
                for (FVector Foot : {FVector(X0, 0, Z0), FVector(X1, 0, Z0),
                                     FVector(X1, 0, Z1), FVector(X0, 0, Z1)})
                {
                    Foot.Y = Surface.HeightAt(FVector(FMath::Clamp(Foot.X, Surface.MinX, Surface.MaxX),
                        0, FMath::Clamp(Foot.Z, Surface.MinZ, Surface.MaxZ)));
                    Vertices.Add(ToScene(Foot));
                }
                const FVector Normal = FVector::CrossProduct(Vertices[Base + 1] - Vertices[Base],
                    Vertices[Base + 2] - Vertices[Base]).GetSafeNormal();
                Normals.Append({Normal, Normal, Normal, Normal});
                Triangles.Append({Base, Base + 2, Base + 1, Base, Base + 3, Base + 2});
            }
            if (!bLandscapeHorizon) return;

            // The thirteen-metre skirt between the world and the first foothills
            // would otherwise read as a lawn. Grow broken thickets in the outer
            // half only, beyond the shoulder camera and the crossing approaches.
            // Clamping one axis reproduces the exact plane of this strip.
            const double Area = (X1 - X0) * (Z1 - Z0);
            const int32 Candidates = FMath::FloorToInt(.66 * Area + Fringe.FRand());
            for (int32 I = 0; I < Candidates; ++I)
            {
                const double X = FMath::Lerp(X0, X1, Fringe.FRand());
                const double Z = FMath::Lerp(Z0, Z1, Fringe.FRand());
                const double Offset = FMath::Max(FMath::Max(-X, X - MapWidth + 1.), FMath::Max(-Z, Z - MapHeight + 1.));
                if (Offset < 6.5) continue;
                const double Cover = FMath::PerlinNoise2D(FVector2D(X, Z) * .112) + .55;
                if (Cover < .85 * Fringe.FRand()) continue;
                const double Y = Surface.HeightAt(FVector(FMath::Clamp(X, Surface.MinX, Surface.MaxX),
                    0., FMath::Clamp(Z, Surface.MinZ, Surface.MaxZ)));
                const double Variety = Fringe.FRand();
                const bool bGlade = FordCentre && X < 0. && FMath::Abs(Z - FordCentre->Y) < 6.;
                const bool bTree = Offset > 10. && Variety > .70 && !bGlade;
                const bool bStone = Variety < .085;
                const bool bFern = !bStone && Variety < .33;
                const auto& Key = bTree ? HillTree : bStone ? RiverStone : bFern ? RiverFern : RiverGrass;
                const double Height = bTree ? 2.3 + 3.1 * Fringe.FRand() :
                    (.27 + .39 * Fringe.FRand()) * (bStone || bFern ? 1.6 : 1.);
                const double Width = Height * (bTree ? .86 : bStone ? 2.8 : bFern ? 2.2 : 4.1);
                OutDistant.Add({Key, FVector(X, Y - Height * .08, Z), Width, Height, Fringe.FRand() * 360., bTree});
            }
        };
        const bool Left = Surface.MinX == 0, Right = Surface.MaxX == MapWidth - 1;
        if (Left) AddStrip(-Margin, 0, Surface.MinZ, Surface.MaxZ);
        if (Right) AddStrip(Surface.MaxX, Surface.MaxX + Margin, Surface.MinZ, Surface.MaxZ);
        if (Surface.bRiverMesh) continue;
        const auto AddEnd = [&](double Z0, double Z1)
        {
            AddStrip(Surface.MinX, Surface.MaxX, Z0, Z1);
            // Clamping makes each corner flat even when the adjoining edge slopes.
            if (Left) AddStrip(-Margin, 0, Z0, Z1);
            if (Right) AddStrip(Surface.MaxX, Surface.MaxX + Margin, Z0, Z1);
        };
        if (Surface.MinZ == 0) AddEnd(-Margin, 0);
        if (Surface.MaxZ == MapHeight - 1) AddEnd(Surface.MaxZ, Surface.MaxZ + Margin);
    }
    auto BorderPaint = [this](bool bDistant)
    {
        auto* Material = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
        Material->SetScalarParameterValue(TEXT("BorderGrass"), bDistant ? 2.f : 1.f);
        Material->SetScalarParameterValue(TEXT("MapWidth"), MapWidth);
        Material->SetScalarParameterValue(TEXT("MapHeight"), MapHeight);
        return Material;
    };
    auto* Paint = BorderPaint(false);
    if (!Vertices.IsEmpty())
    {
        auto* Mesh = NewObject<UProceduralMeshComponent>(this);
        Mesh->SetupAttachment(GetRootComponent());
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCastShadow(false);
        Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, {}, {}, {}, false);
        Mesh->SetMaterial(0, Verge ? Verge : Paint);
        ProtectGround(Mesh);
        Mesh->RegisterComponent();
        Scenery.Add(Mesh);
    }
    if (bLandscapeHorizon)
    {
        FRandomStream Grove(3371);
        auto Dress = [&](FVector Foot, double Height, EHorizonDressing Kind, double Burial)
        {
            // Establish an uneven, leafy belt across the first exposed
            // slope. Use the actual triangle sample, including below talus.
            if (Foot.X < -12. && Foot.X > -46. && FordCentre &&
                FMath::Abs(Foot.Z - FordCentre->Y) < 28.)
            {
                const double Stand = FMath::PerlinNoise2D(FVector2D(Foot.X, Foot.Z) * .25);
                if (!Brush.IsEmpty() && Foot.X > -38. && FMath::Abs(Foot.Z - FordCentre->Y) < 23.
                    && Kind != EHorizonDressing::Tree && Stand > -.31)
                {
                    const int32 Form = Stand > .19 ? BrushHazel : Stand > .03 ? BrushUpright : BrushThorn;
                    const double Size = .86 + .56 * Stand;
                    OutDistant.Add({Brush[Form], Foot - FVector(0., .065, 0.), Size, Size,
                        double(OutDistant.Num()), true});
                }
                else if (Brush.IsEmpty() && !LowGrass.IsEmpty())
                {
                    // Dress the visible far-bank woodland floor around tree trunks & boulders with clustered
                    // ferns, shrubs, woodland tufts and mossy stones (cheap ~200-instance HISM batch).
                    const int32 Pieces = Foot.X > -32. ? (Kind == EHorizonDressing::Tree ? 4 : 2) : 2;
                    for (int32 I = 0; I < Pieces; ++I)
                    {
                        const double Ang = Grove.FRand() * UE_TWO_PI;
                        const double Rad = (Kind == EHorizonDressing::Tree ? .55 : .25) + 1.85 * Grove.FRand();
                        const FVector Spot(Foot.X + FMath::Cos(Ang) * Rad, Foot.Y - .09, Foot.Z + FMath::Sin(Ang) * Rad);
                        const double Roll = Grove.FRand();
                        const bool bFern = !RiverFern.IsEmpty() && Roll < .42;
                        const bool bShrub = !bFern && !HillShrub.IsEmpty() && Roll < .68;
                        const bool bStone = !bFern && !bShrub && !RiverStone.IsEmpty() && Roll < .78;
                        const FString& Plant = bFern ? RiverFern : bShrub ? HillShrub : bStone ? RiverStone : LowGrass;
                        const double H = bShrub ? (.36 + .36 * Grove.FRand())
                            : bFern ? (.26 + .28 * Grove.FRand())
                            : bStone ? (.12 + .14 * Grove.FRand())
                            : (.48 + .42 * Grove.FRand());
                        const double W = bShrub ? H * 1.80 : bFern ? H * 2.20 : bStone ? H * 2.1 : (.95 + .75 * Grove.FRand());
                        OutDistant.Add({Plant, Spot, W, H, double(OutDistant.Num()), bShrub || bFern});
                    }
                }
            }
            if (Kind == EHorizonDressing::Understory || Kind == EHorizonDressing::Meadow)
            {
                const bool bMeadow = Kind == EHorizonDressing::Meadow;
                const auto& Plant = bMeadow ? RiverGrass : Grove.FRand() < .4 ? RiverFern : HillShrub;
                Foot.Y -= Height * .11;
                OutDistant.Add({Plant, Foot, Height*(bMeadow ? 3.4 : 1.88), Height, double(OutDistant.Num()), !bMeadow});
                return;
            }
            const bool bRock = Kind == EHorizonDressing::Boulder;
            Foot.Y -= Height * (.05 + Burial);
            // Use the selected canopy families in stands. The unbroken
            // silhouette of a single repeated tree reads as rows at distance.
            const double Stand = FMath::PerlinNoise2D(FVector2D(Foot.X, Foot.Z) * .054);
            const double Blend = FMath::Clamp(.5 + 1.1 * Stand + .36 * (Grove.FRand() - .5), 0., .999);
            const bool bCrest = Foot.Y > 13. && Height < 6. && !RidgeFir.IsEmpty();
            const auto& Key = bRock ? RiverStone : bCrest ? RidgeFir : (CanopyKeys.IsEmpty() || Grove.FRand() < .31)
                ? HillTree : CanopyKeys[FMath::FloorToInt(Blend * CanopyKeys.Num())];
            const double Shape = Grove.FRand();
            if (!bRock && Foot.X < 0. && FordCentre)
            {
                // Leave a wedge of negative space to see the rock face and
                // valley through the understorey, including from the west lip.
                const double Corridor = FMath::Abs(Foot.Z - FordCentre->Y - .14 * Foot.X);
                if (Corridor < 4. - .17 * Foot.X && Foot.X > -46.) Height *= .15 + Shape * .13;
            }
            const double Width = Height * (bRock ? 1.73 + .92 * Shape : bCrest ? .53 : .62 + .47 * Shape);
            const bool bNear = FMath::Max(FMath::Max(-Foot.X, Foot.X - MapWidth), FMath::Max(-Foot.Z, Foot.Z - MapHeight)) < 43.;
            OutDistant.Add({Key, Foot, Width, Height, double(OutDistant.Num()), bNear});
        };
        auto EdgeHeight = [this](double X, double Z)
        {
            const FVector Point(X, 0., Z);
            for (const auto& Surface : Surfaces)
                if (Surface.bTerrain && Surface.Contains(Point)) return Surface.HeightAt(Point);
            return 0.;
        };
        for (auto* Hills : CreateHorizon(*this, MapWidth, MapHeight, Paint, BorderPaint(true),
            ValleyCenters.X, ValleyCenters.Y, FordCentre ? TOptional<double>(FordCentre->Y) : TOptional<double>{},
            Dress, Face, EdgeHeight))
        {
            ProtectGround(Hills);
            Scenery.Add(Hills);
        }
    }
}

void AOpenLegendScene::RefreshScenery(TConstArrayView<FSceneryPlacement> Dressing)
{
    ++GeometryRevision;
    ClearScenery();
    if (!bHasGeometry || !bUseArt) return;

    // Both the placement list and its matching cooked art release must be current.
    // Build once per public map/release change, without adding any simulation geometry.
    TMap<FString, FString> Paths;
    TArray<FString> Bindings;
    GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("Scenery"), Bindings, GGameIni);
    for (const FString& Binding : Bindings)
    {
        FString Key, Path;
        if (Binding.Split(TEXT("|"), &Key, &Path)) Paths.Add(MoveTemp(Key), MoveTemp(Path));
    }
    struct FTreeFamily
    {
        double CanopyMetres;
        TArray<FString> Understory, Canopy;
    };
    TMap<FString, FTreeFamily> TreeForms;
    GConfig->GetArray(TEXT("OpenLegend.Art"), TEXT("TreeForm"), Bindings, GGameIni);
    for (const FString& Binding : Bindings)
    {
        TArray<FString> Parts;
        if (Binding.ParseIntoArray(Parts, TEXT("|")) != 4) continue;
        FTreeFamily Family;
        Family.CanopyMetres = FCString::Atod(*Parts[1]);
        Parts[2].ParseIntoArray(Family.Understory, TEXT(","));
        Parts[3].ParseIntoArray(Family.Canopy, TEXT(","));
        if (!Family.Understory.IsEmpty() && !Family.Canopy.IsEmpty())
            TreeForms.Add(Parts[0], MoveTemp(Family));
    }
    // Choose by the planted foot, so streaming or adding a neighbour cannot
    // change the silhouette. The same rule covers trees beyond the map.
    auto FootHash = [](const FVector& Foot)
    {
        return HashCombine(GetTypeHash(FMath::RoundToInt(Foot.X * 100.)),
            GetTypeHash(FMath::RoundToInt(Foot.Z * 100.)));
    };
    auto VisibleKey = [&TreeForms, FootHash](const FSceneryPlacement& P) -> const FString&
    {
        const auto* Family = TreeForms.Find(P.Key);
        if (!Family) return P.Key;
        const auto& Forms = P.Height < Family->CanopyMetres ? Family->Understory : Family->Canopy;
        return Forms[FootHash(P.Foot) % Forms.Num()];
    };
    struct FInstances { TArray<FTransform> Lit, Shadow; };
    // Horizon instances can share the on-map tree *mesh*. Keep them in
    // separate components so they never inherit wood collision or queries.
    TMap<FString, FInstances> Groups, Background, QueryTreeVisuals;
    TArray<FStoneShelf> Shelves;
    // Width and height are normalized independently by prepare_outcrop.
    // Its pivots leave the bottom 15% buried. Open faces always back into
    // the hillside or a second mass of rock, never out over the river.
    auto Rock = [&](int32 Form, FVector At, double Yaw, double Width, double Height, double Dip)
    {
        Groups.FindOrAdd(StoneForms[Form]).Shadow.Emplace(
            FRotator(Dip, Yaw, 0.), ToScene(At), FVector(Width, Width, Height));
    };
    auto Face = [&](FVector At, double Yaw, double Span, double Rise, FGroundPoint Snap)
    {
        if (StoneForms.IsEmpty()) return false;
        const double Heading = FMath::DegreesToRadians(Yaw);
        const FVector Along(-FMath::Sin(Heading), 0., FMath::Cos(Heading));
        const FVector Out(-FMath::Cos(Heading), 0., -FMath::Sin(Heading));
        const double Dip = 4. * FMath::Sin(At.Z);
        Rock(RockWall, Snap(At - .6 * Out), Yaw, .88 * Span, Rise * 1.28, Dip);
        // Offset the ends so the cut boundaries of the long scan fall
        // inside the two shoulders. Smaller falls break the foot of the wall.
        for (double Side : {-1., 1.})
        {
            const FVector End = At + Along * (.39 * Side * Span);
            Rock(Side < 0. ? RockJoint : RockFlank, Snap(End), Yaw - 23. * Side, .34 * Span, Rise * 1.09, -Dip);
            Rock(RockFlank, Snap(End + 2.3 * Out - Along * (Side * .14 * Span)), Yaw + 14. * Side,
                .23 * Span, Rise * (.63 + .09 * Side), 7. * Side);
            Rock(RockBlock, Snap(End + 4.1 * Out), Yaw + 61., .18 * Span, Rise * .39, -9. * Side);
        }
        // On high faces a fall of slabs runs down the exposed ramp.
        // Tuck the uphill end of each slab into the ground, with the
        // broken fronts staggered so they don't form another straight lip.
        if (Rise > 7.)
        {
            FRandomStream Fall(int32(HashCombine(GetTypeHash(At.X), GetTypeHash(At.Z))));
            for (int32 I = 0; I < 7; ++I)
            {
                const double Offset = .115 * Span * (I - 3. + .6 * Fall.FRand());
                const double Reach = 4.1 + 3.9 * Fall.FRand();
                const double Width = Span * (.154 + .098 * Fall.FRand());
                const FVector Abutment = At + Along * Offset + Out * Reach;
                const double Strike = Yaw + 41. * (Fall.FRand() - .5);
                const double H = Width * (.39 + .31 * Fall.FRand());
                Rock(I % 3 ? RockJoint : RockFlank, Snap(Abutment), Strike, Width, H, -11. + 18. * Fall.FRand());
                for (int32 K = 0; K < 4; ++K)
                {
                    const FVector Stone = Snap(Abutment + Along * (Width * (Fall.FRand() - .5))
                        + Out * (2.7 + 1.16 * K));
                    const double W = Width * (.51 - .093 * K) * (.72 + .46 * Fall.FRand());
                    Rock(RockFlat + K % 3, Stone, Strike + 77. * K, W, .62 * W, 9. - 11. * Fall.FRand());
                }
            }
        }
        return true;
    };
    // Translate the existing river and far-field placements into the
    // palette without changing any bank, wake or query geometry.
    auto FieldModel = [&](FSceneryPlacement& P, bool bDistant)
    {
        if (Sward.IsEmpty()) return;
        const double Mix = .5 + .5 * FMath::Sin(2.73 * P.Seed + P.Foot.Z);
        if (P.Key == RiverStone)
        {
            // Group weathered blocks on the same stretch of bank, preserving
            // the thin submerged chips and the ledges' separate bedding.
            const bool bMoss = !bDistant && P.Width > .36 && P.Height > .31 * P.Width &&
                FMath::PerlinNoise2D(FVector2D(P.Foot.X, P.Foot.Z) * .18) > -.06;
            P.Key = bMoss ? FloorForms[FirstMoss + FootHash(P.Foot) % (FloorForms.Num() - FirstMoss)] :
                StoneForms[P.Height > .47 * P.Width && Mix > .48 ? RockBlock : Mix < .26 ? RockFlat : RockChip];
            // Settle the broken lower face in the soil, including on the
            // far bank. Small chips should show their top, not four sides.
            P.Foot.Y -= P.StoneSink();
            P.bShadow |= P.Height > .09;
        }
        else if (P.Key == RiverGrass || P.Key == HillShrub || P.Key == RiverFern)
        {
            const bool bTall = P.Key == HillShrub || (bDistant && Mix > .58);
            const int32 Form = bTall ? (Mix > .81 ? BrushHazel : Mix > .32 ? BrushThorn : BrushUpright) :
                P.Key == RiverFern || bDistant ? BrushFern : BrushSeedSpire;
            const double Scale = bTall ? (Form == BrushThorn ? 1.32 : .78) :
                Form == BrushFern ? 1.04 : 1.31;
            P.Key = Brush[Form];
            P.Height *= Scale * (bDistant ? 1.36 : 1.);
            P.Width = P.Height;
            P.bShadow = true;
        }
    };
    auto Place = [&](FSceneryPlacement Placement)
    {
        const bool bLedge = FordCentre && Placement.Foot.X < 0. && Placement.Key == RiverStone &&
            Placement.Width >= 1.25 && FMath::Abs(Placement.Foot.Z - FordCentre->Y) < 11.;
        if (!bLedge) FieldModel(Placement, false);
        const auto& Key = Placement.Key;
        const FString& Visible = VisibleKey(Placement);
        if (!Paths.Contains(Visible)) return;
        FVector Foot = Placement.Foot;
        const double Width = Placement.Width, Height = Placement.Height, Seed = Placement.Seed;
        // The glTF importer puts source X along Unreal X. ToScene puts it along -Y.
        const double Angle = -90.0 - FMath::Sin(Foot.X * 12.9898 + Foot.Z * 78.233 + Seed) * 360.0;
        if (bLedge)
        {
            if (!StoneForms.IsEmpty())
            {
                // Open the ledges toward the ford. Tuck the ends into their
                // neighbours and leave progressively smaller falls downslope.
                const double Side = Foot.Z < FordCentre->Y ? -1. : 1.;
                const double Yaw = 180. - 26. * Side + 9. * FMath::Sin(Seed);
                if (Width >= 2.25)
                {
                    Rock(Height > .54 * Width ? RockJoint : RockFlank, Foot, Yaw,
                        Width * 1.17, Height * 1.31, 6. * Side);
                    Rock(RockBlock, Foot - FVector(.26, 0., -.14 * Side) * Width,
                        Angle, Width * .96, Height * 1.02, -4. * Side);
                }
                else Rock(Height > .41 * Width ? RockBlock : RockFlat, Foot, Angle, Width, Height * 1.22, 3. * Side);
                for (int32 I = 0; I < 6; ++I)
                {
                    const double Shift = FMath::Sin(Seed * 4.9 + 1.37 * I);
                    const double W = Width * (.18 + .14 * Shift);
                    const FVector Seat = Foot + FVector(.36 + .073 * I, 0., .35 * FMath::Cos(I * 2.3)) * Width;
                    if (Seat.X < -1. && FMath::Abs(Seat.Z - FordCentre->Y) > 1.45)
                        Rock(RockFlat + I % 3, Seat, Angle + 135. * I, W, W * (.46 - .09 * Shift), 9. * Shift);
                }
                return;
            }
            // Reinterpret the authored west ledge anchors as one continuous
            // bedding system, keeping the lower stone chips and dry camera gap.
            Foot.Y -= .17 * Height;
            Shelves.Add({Foot, Width * 1.09, Width * 1.28, Height * 1.12, 12. + 14.*FMath::Sin(Seed*2.4)});
            return;
        }
        // The released wood geometry remains the precise camera and cursor
        // target. A decorative family without a query mesh gets no proxy.
        const bool bReplacesWood = Visible != Key && Paths.Contains(Key);
        if (bReplacesWood)
        {
            auto& Wood = Groups.FindOrAdd(Key);
            Wood.Lit.Emplace(FRotator(0, Angle, 0), ToScene(Foot), FVector(Width, Width, Height));
        }
        // A tree on the playable map can share a visual model with the
        // distant woods. Only the former inherits the query tree's reveal.
        auto& Group = (bReplacesWood ? QueryTreeVisuals : Groups).FindOrAdd(Visible);
        if (Key == LowGrass || Key == BloomGrass || Sward.Contains(Key) || Brush.Contains(Key) ||
            (!FloorForms.IsEmpty() && (Key == FloorForms[FallenTrunk] || Key == FloorForms[OldStump])))
        {
            FQuat Tilt = FQuat::Identity;
            if (const auto* Floor = Surfaces.FindByPredicate([&](const FSurface& S) { return S.bTerrain && S.Contains(Foot); }))
            {
                const FVector Up(-Floor->SlopeZ, Floor->SlopeX, 1.);
                Tilt = FQuat::FindBetweenNormals(FVector::UpVector, Up.GetSafeNormal());
            }
            (Placement.bShadow ? Group.Shadow : Group.Lit).Emplace(
                Tilt * FRotator(0, Angle, 0).Quaternion(), ToScene(Foot), FVector(Width, Width, Height));
            return;
        }
        if (EmbeddedKeys.Contains(Key)) Foot.Y -= Height * .16;
        if (!CanopyKeys.Contains(Key))
        {
            for (const FSurface& Surface : Surfaces)
            {
                if (!Surface.bTerrain || !Surface.Contains(Foot)) continue;
                if (Key == RiverGrass)
                {
                    // A clump covers a broad patch. Tilt its roots to the
                    // actual plane rather than burying the grass on a rise.
                    const FVector Normal = FVector(-Surface.SlopeZ, Surface.SlopeX, 1.).GetSafeNormal();
                    const FQuat Align = FQuat::FindBetweenNormals(FVector::UpVector, Normal);
                    Foot.Y -= .018;
                    (Placement.bShadow ? Group.Shadow : Group.Lit).Emplace(
                        Align * FRotator(0, Angle, 0).Quaternion(),
                        ToScene(Foot), FVector(Width, Width, Height));
                    // Fill the low layer beneath taller tufts. Each satellite's
                    // rotated footprint stays inside the approved parent patch.
                    if (Width > 1.2)
                    {
                        for (int32 I = 0; I < 3; ++I)
                        {
                            const double Phase = FMath::DegreesToRadians(Angle) + I * 2.09;
                            const FVector Root = Foot + FVector(FMath::Cos(Phase), 0., FMath::Sin(Phase)) * (.23 * Width);
                            if (!Surface.Contains(Root)) continue;
                            const FVector Base(Root.X, Surface.HeightAt(Root) - .012, Root.Z);
                            const double Span = Width * .36;
                            Group.Lit.Emplace(Align * FRotator(0, Angle + 113. * (1 + I), 0).Quaternion(),
                                ToScene(Base), FVector(Span, Span, Height * (.45 + .1 * FMath::Sin(Phase))));
                        }
                    }
                    return;
                }
                Foot.Y -= Placement.SlopeSink(Surface);
                break;
            }
        }
        (Placement.bShadow ? Group.Shadow : Group.Lit).Emplace(
            FRotator(0, Angle, 0), ToScene(Foot), FVector(Width, Width, Height));
    };
    for (const auto& Placement : Dressing) Place(Placement);
    if (!Shelves.IsEmpty())
    {
        if (auto* Ledges = CreateShelves(*this, Shelves, SolidMaterial(FColor(97,102,111), EFinish::Bedded)))
        {
            ProtectGround(Ledges);
            Scenery.Add(Ledges);
        }
    }
    const auto Terrain = Object(Map, TEXT("terrain"));
    if (TerrainMaterial && Terrain && !Groups.IsEmpty())
    {
        for (const auto& Entry : Terrain->Values)
        {
            const auto Paint = Object(Record(Entry.Value), TEXT("presentation"));
            if (String(Paint, TEXT("style")) != TEXT("ground")) continue;
            const FColor Ground = FColor::FromHex(String(Paint, TEXT("color")));
            if (!Ground.A) continue;
            TArray<FSceneryPlacement> Distant;
            AddSurroundingGround(Distant, Face);
            for (auto& Placement : Distant)
            {
                FieldModel(Placement, true);
                const FString& Visible = VisibleKey(Placement);
                if (!Paths.Contains(Visible)) continue;
                auto& Group = Background.FindOrAdd(Visible);
                (Placement.bShadow ? Group.Shadow : Group.Lit).Emplace(
                    FRotator(0., Placement.Seed * 137.508, 0.), ToScene(Placement.Foot),
                    FVector(Placement.Width, Placement.Width, Placement.Height));
            }
            break;
        }
    }
    for (const auto* Batch : {&Groups, &Background, &QueryTreeVisuals})
    for (const auto& Pair : *Batch)
    {
        auto* Model = LoadObject<UStaticMesh>(nullptr, *Paths.FindChecked(Pair.Key));
        if (!Model) continue;
        const bool bHasWood = Batch == &Groups && CanopyKeys.Contains(Pair.Key) && Model->ContainsPhysicsTriMeshData(false);
        for (bool bShadow : {false, true})
        {
            const auto& Transforms = bShadow ? Pair.Value.Shadow : Pair.Value.Lit;
            if (Transforms.IsEmpty()) continue;
            auto* Part = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
            Part->SetupAttachment(GetRootComponent());
            Part->SetStaticMesh(Model);
            Part->SetCanEverAffectNavigation(false);
            Part->SetCollisionEnabled(bHasWood ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
            Part->SetCollisionResponseToAllChannels(ECR_Ignore);
            Part->SetCollisionResponseToChannel(ECC_Camera, ECR_Block);
            Part->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
            if (!bHasWood && Batch != &QueryTreeVisuals) ProtectGround(Part);
            Part->SetHiddenInGame(TreeForms.Contains(Pair.Key));
            Part->SetCastShadow(bShadow);
            // Keep the dense, low layer local. The ground and taller
            // understorey remain visible across the valley.
            const bool bSward = Sward.Contains(Pair.Key);
            if (bSward || Pair.Key == LowGrass || Pair.Key == BloomGrass
                || (!Brush.IsEmpty() && Pair.Key == Brush[BrushSorrel]))
                Part->SetCullDistances(0, 5600);
            else if (!bShadow && (Pair.Key == RiverStone || StoneForms.Contains(Pair.Key) || FloorForms.Contains(Pair.Key)))
                Part->SetCullDistances(0, 3400);
            Part->SetNumCustomDataFloats(1);
            Part->AddInstances(Transforms, false, false, false);
            // Rock and forest-floor scans keep their own materials, so the weather goes over them as a coat.
            const bool bScan = Pair.Key == RiverStone || StoneForms.Contains(Pair.Key) || FloorForms.Contains(Pair.Key);
            if (bScan) SceneryRocks.Add(Part);
            // The coat takes the river surface height only for rocks actually in or bordering water;
            // dry-land stones and pebbles sit above any water plane so they take rain and bury in snow.
            const auto Waterline = [this](const FVector& Foot, double ScaleZ) -> float
            {
                const int32 CX = FMath::FloorToInt(Foot.X), CZ = FMath::FloorToInt(Foot.Z);
                const int32 Pad = ScaleZ >= .12 ? 1 : 0;
                bool bNearWater = false;
                if (MapWidth > 0 && MapHeight > 0 && WadingCells.Num() == MapWidth * MapHeight)
                {
                    for (int32 Dx = -Pad; Dx <= Pad && !bNearWater; ++Dx)
                        for (int32 Dz = -Pad; Dz <= Pad && !bNearWater; ++Dz)
                        {
                            const int32 X = CX + Dx, Z = CZ + Dz;
                            if (X >= 0 && X < MapWidth && Z >= 0 && Z < MapHeight && WadingCells[X * MapHeight + Z])
                                bNearWater = true;
                        }
                }
                if (!bNearWater) return -1000000.f;
                const auto* Floor = Surfaces.FindByPredicate(
                    [&Foot](const FSurface& S) { return S.bTerrain && S.Contains(Foot); });
                return float(100. * (WaterLevel + (Floor ? Floor->HeightAt(Foot) : 0.)));
            };
            // Wind takes height in metres. Field plants retain the source
            // dimensions, whereas the trees use normalized one-metre bounds.
            const double Unit = bSward || Brush.Contains(Pair.Key)
                ? .02 * Model->GetBounds().BoxExtent.Z : 1.;
            for (int32 Index = 0; Index < Transforms.Num(); ++Index)
                Part->SetCustomDataValue(Index, 0, bScan
                    ? Waterline(ToWorld(Transforms[Index].GetLocation()), Transforms[Index].GetScale3D().Z)
                    : Unit * Transforms[Index].GetScale3D().Z, false);
            Part->SetBoundsScale(1.06f);
            Part->RegisterComponent();
            Scenery.Add(Part);
        }
    }
}
