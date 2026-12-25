#include "OpenLegendHorizon.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

#include "GameFramework/Actor.h"
#include "OpenLegendCoordinates.h"
#include "ProceduralMeshComponent.h"

namespace OpenLegend
{
namespace
{
    constexpr double OriginalMainMaxX = 127., OriginalMainMaxZ = 111.;

    struct FEscarpment
    {
        FVector2D Foot, Facing;
        double HalfLength, Rise;

        FVector2D Along() const { return FVector2D(-Facing.Y, Facing.X); }
    };

    struct FHorizonSample
    {
        double Height, Forest, Rock, Depth, Scree;
    };

    double Ramp(double Low, double High, double Value)
    {
        const double T = FMath::Clamp((Value - Low) / (High - Low), 0., 1.);
        return T * T * (3. - 2. * T);
    }

    // North-first signed decimetres above the recipe datum. Both rings
    // sample the same surface. Keep north up and use the same scale for all
    // three axes. See the survey crop in tools/prepare_relief.py.
    struct FSurvey
    {
        static constexpr int32 Side = 1024;
        TArray<uint8> Data;

        bool Load()
        {
            const FString Path = FPaths::ProjectContentDir() / TEXT("Relief/Heights.bin");
            if (!FFileHelper::LoadFileToArray(Data, *Path) || Data.Num() != Side * Side * 2)
            {
                UE_LOG(LogTemp, Error, TEXT("Invalid or missing horizon survey at %s"), *Path);
                return false;
            }
            UE_LOG(LogTemp, Display, TEXT("Loaded horizon survey from %s"), *Path);
            return true;
        }

        double Metres(int32 X, int32 Y) const
        {
            const int32 I = 2 * (Y * Side + X);
            return .1 * static_cast<int16>(Data[I] + (Data[I + 1] << 8));
        }

        FHorizonSample Sample(const FVector2D& Offset, double Scale, double Outside) const
        {
            const FVector2D Cell = FVector2D(511.5, 511.5) + Offset * (Scale / 8.);
            const int32 X = FMath::Clamp(FMath::FloorToInt(Cell.X), 0, Side - 2);
            const int32 Y = FMath::Clamp(FMath::FloorToInt(Cell.Y), 0, Side - 2);
            const double U = Cell.X - X, V = Cell.Y - Y;
            const double A = Metres(X, Y), B = Metres(X + 1, Y);
            const double C = Metres(X, Y + 1), D = Metres(X + 1, Y + 1);
            const double AboveValley = FMath::Lerp(FMath::Lerp(A, B, U), FMath::Lerp(C, D, U), V);
            const double Grade = FVector2D(FMath::Lerp(B-A, D-C, V), FMath::Lerp(C-A, D-B, U)).Size() / 8.;
            // Grass above the woods, stone at steep breaks. Cover never moves a vertex.
            const double Stone = Ramp(.34, .68, Grade);
            const double Rubble = Ramp(.22, .47, Grade) * (1. - Stone);
            const double Trees = (1. - Ramp(70., 220., AboveValley)) * (1. - Ramp(.21, .49, Grade));
            return {AboveValley / Scale, Trees, Stone, Ramp(22., 121., Outside), Rubble};
        }
    };

    struct FHorizonMesh
    {
        TArray<FVector> Vertices, Normals;
        TArray<FVector2D> UV;
        TArray<FLinearColor> Cover;
        TArray<int32> Indices;

        void Reserve(int32 Count)
        {
            Vertices.Reserve(Count);
            Normals.Reserve(Count);
            UV.Reserve(Count);
            Cover.Reserve(Count);
            Indices.Reserve(6 * Count);
        }

        int32 AddVertex(const FVector2D& At, double Height, const FLinearColor& Paint)
        {
            Normals.Add(FVector::ZeroVector);
            UV.Add(At);
            Cover.Add(Paint);
            return Vertices.Add(ToScene(FVector(At.X, Height, At.Y)));
        }

        void AddTriangle(int32 A, int32 B, int32 C)
        {
            const FVector Normal = FVector::CrossProduct(Vertices[C] - Vertices[A], Vertices[B] - Vertices[A]);
            Indices.Append({A, B, C});
            Normals[A] += Normal;
            Normals[B] += Normal;
            Normals[C] += Normal;
        }

        // Every pair of rings shares the same diagonal, including the seam
        // between the nearer slopes and the distant hills.
        void JoinRings(int32 First, int32 Columns)
        {
            for (int32 Col = 0; Col < Columns; ++Col)
            {
                const int32 A = First + Col;
                const int32 B = First + (Col + 1) % Columns;
                AddTriangle(A, B, B + Columns);
                AddTriangle(A, B + Columns, A + Columns);
            }
        }

        void WriteSection(UProceduralMeshComponent& Mesh, int32 Section, UMaterialInterface* Paint)
        {
            Mesh.CreateMeshSection_LinearColor(Section, Vertices, Indices, Normals, UV, Cover, {}, false);
            Mesh.SetMaterial(Section, Paint);
        }
    };

    // Continue the last ring through the wooded shoulders and the back range
    // so a high viewpoint cannot see sky through the valley. The far edge is
    // several times longer than the planted rim; split each spoke once here.
    constexpr int32 FellRows = 144;
    void AddFells(FHorizonMesh& Mesh, int32 Columns, double MaxX, double MaxZ,
        TFunctionRef<FHorizonSample(const FVector2D&)> TerrainAt)
    {
        const int32 Start = Mesh.Vertices.Num() - Columns;
        const FVector2D Centre(.5 * MaxX, .5 * MaxZ);
        for (int32 Row = 1; Row <= FellRows; ++Row)
        {
            const double T = double(Row) / FellRows;
            const double Range = T * (502. + 281. * T);
            const int32 First = Mesh.Vertices.Num();
            for (int32 Col = 0; Col < 2 * Columns; ++Col)
            {
                const int32 Base = Start + Col / 2;
                const int32 Next = Start + ((Col + 1) / 2) % Columns;
                const FVector2D Edge = .5 * (Mesh.UV[Base] + Mesh.UV[Next]);
                const FVector2D At = Edge + (Edge - Centre).GetSafeNormal() * Range;
                const auto Site = TerrainAt(At);
                Mesh.AddVertex(At, Site.Height, FLinearColor(Site.Forest, Site.Rock, Site.Depth, Site.Scree));
            }
            if (Row > 1)
            {
                Mesh.JoinRings(First - 2 * Columns, 2 * Columns);
                continue;
            }
            // Bridge each old edge to its two outer edges without a T-junction.
            for (int32 Col = 0; Col < Columns; ++Col)
            {
                const int32 Next = (Col + 1) % Columns, Mid = First + 2 * Col + 1;
                Mesh.AddTriangle(Start + Col, Start + Next, Mid);
                Mesh.AddTriangle(Start + Next, First + 2 * Next, Mid);
                Mesh.AddTriangle(Start + Col, Mid, Mid - 1);
            }
        }
    }

    struct FDressing
    {
        FVector Foot;
        double Height, Priority;
        double Burial = 0.;
    };

    // Sample the rendered triangles by horizontal area. A planted tree stays
    // seated even at a steep shelf; neither density nor rows follow the mesh rings.
    void DressHorizon(TConstArrayView<FVector> Vertices, TConstArrayView<int32> Indices,
        TConstArrayView<FLinearColor> Cover, double MaxX, double MaxZ, const FVector2D& Valleys,
        TConstArrayView<FEscarpment> Escarpments,
        FDressHorizon Dress)
    {
        // Keep a separate budget for the slopes above the west bank, where
        // the approach sees several hectares of hillside nearly face-on.
        constexpr int32 RiverTrees = 395;
        constexpr int32 RiverRocks = 72, OtherRocks = 48;
        const double WestValleyDepth = FMath::Min(MaxZ, OriginalMainMaxZ);
        const double PerimeterScale = FMath::Max(1., (MaxX + MaxZ) / (OriginalMainMaxX + OriginalMainMaxZ));
        TArray<FDressing> RiverStand, NearStand, FarStand, RiverScree, OtherScree;
        struct FEdgeCover
        {
            TArray<FDressing> Stone, Shrub, Meadow;
        };
        FEdgeCover Edges[4];
        FRandomStream Stream(79031), Riverside(90181);
        TArray<FDressing> WaterTrees, WaterScrub;
        for (int32 I = 0; I < Indices.Num(); I += 3)
        {
            const int32 A = Indices[I], B = Indices[I + 1], C = Indices[I + 2];
            const FVector Normal = FVector::CrossProduct(Vertices[C] - Vertices[A], Vertices[B] - Vertices[A]);
            const double Area = .00005 * Normal.Z; // cm² cross product to m² triangle area
            const double F = FMath::Sqrt(Stream.FRand());
            const double W = F * Stream.FRand();
            const double U = 1. - F, V = F - W;
            const FLinearColor Site = Cover[A] * U + Cover[B] * V + Cover[C] * W;
            if (Site.B >= .96) continue;

            const double Steepness = 1. - Normal.GetSafeNormal().Z;
            const double Forest = Ramp(.12, .83, Site.R) * (1. - Ramp(.21, .61, Steepness));
            const double ScreeCover = Ramp(.12, .60, Site.A);
            const double Falloff = 1. - Ramp(.47, .97, Site.B);
            const FVector Foot = ToWorld(Vertices[A] * U + Vertices[B] * V + Vertices[C] * W);
            // Follow a low, wooded bend beyond each outlet. These valley
            // floors can be below zero, outside the hillside scatter above.
            const double End = FMath::Max(-Foot.Z, Foot.Z - MaxZ);
            const double Mouth = Foot.Z < 0. ? Valleys.X : Valleys.Y;
            // Save some of the existing edge cover for the rising ground
            // beside each outlet. Shorter trees leave the rock above visible.
            double BankSlope = 0.;
            if (Mouth >= 0. && End > 19. && End < 65.)
            {
                const double Offset = FMath::Abs(Foot.X - Mouth);
                BankSlope = Ramp(19., 37., End) * (1. - Ramp(49., 65., End))
                    * Ramp(15., 27., Offset) * (1. - Ramp(38., 56., Offset));
            }
            if (Mouth >= 0. && End > 13. && End < 83. && Steepness < .24)
            {
                const double Across = Foot.X - Mouth - 8. * FMath::Sin(.092 * End);
                const double Bank = 1. - Ramp(6., 23., FMath::Abs(Across));
                const double Copse = Ramp(-.45, .39, FMath::PerlinNoise2D(FVector2D(Foot.X, Foot.Z) * .084));
                const double Growth = Bank * (.26 + .74 * Copse);
                if (Riverside.FRand() < .091 * Area * Growth)
                    WaterTrees.Add({Foot, 3.8 + 7.7 * Riverside.FRand(), Riverside.FRand() - .31 * Growth});
                else if (End < 39. && Riverside.FRand() < .89 * Area * Growth)
                    WaterScrub.Add({Foot, .61 + 1.69 * Riverside.FRand(), Riverside.FRand() - .44 * Growth});
            }
            const bool bRiverSlope = Foot.X < -14. && Foot.X > -101. && Foot.Z > -47.
                && Foot.Z < .65 * WestValleyDepth;
            const double Density = FMath::Lerp(.022, .14, Falloff) * (bRiverSlope ? 1.65 : 1.);
            bool bRockOpening = false;
            for (const FEscarpment& Form : Escarpments)
            {
                const FVector2D Offset(Foot.X - Form.Foot.X, Foot.Z - Form.Foot.Y);
                const double Along = FVector2D::DotProduct(Offset, Form.Along());
                if (FMath::Abs(Along) > .66 * Form.HalfLength) continue;
                const double Across = FVector2D::DotProduct(Offset, Form.Facing);
                if (Across > -10. && Across < 16.)
                {
                    bRockOpening = true;
                    break;
                }
            }
            if (!bRockOpening && Foot.Y > .12 && Stream.FRand() < Area * Forest * Density)
            {
                const double Size = Stream.FRand();
                const double Height = FMath::Lerp(4.0, 13.3, Size * (1.4 - .4 * Size))
                    * FMath::Lerp(.76, 1.0, Falloff) * (1. - .42 * BankSlope);
                const double UpperSlope = Ramp(2., 19., Foot.Y);
                const double Priority = Stream.FRand() - .24 * UpperSlope - .20 * Site.R - .16 * BankSlope;
                auto& Stand = bRiverSlope ? RiverStand : Site.B > .50 ? FarStand : NearStand;
                Stand.Add({Foot, Height, Priority});
            }
            // A wide slab overhangs the downhill side even on a moderate
            // grade. Taking the square root makes burial respond to the
            // angle of the slope near level ground, where 1 - cos is tiny.
            const double Burial = .07 + .44 * FMath::Sqrt(FMath::Clamp(Steepness, 0., 1.));
            if (Foot.Y > 1.6 && Stream.FRand() < .34 * Area * ScreeCover)
            {
                const double Size = Stream.FRand();
                const double Height = bRockOpening ? FMath::Lerp(.42, 1.68, Size * Size)
                    : FMath::Lerp(.64, 2.85, Size * Size);
                auto& Scree = bRiverSlope ? RiverScree : OtherScree;
                Scree.Add({Foot, Height, Stream.FRand() - .14 * BankSlope, Burial});
            }

            const double Offsets[] = {-Foot.X, Foot.X - MaxX, -Foot.Z, Foot.Z - MaxZ};
            int32 Edge = 0;
            for (int32 Side = 1; Side < int32(UE_ARRAY_COUNT(Offsets)); ++Side)
                if (Offsets[Side] > Offsets[Edge]) Edge = Side;
            if (Offsets[Edge] < 13. || Offsets[Edge] > 43. + 15. * BankSlope || Foot.Y < -.03) continue;

            // Low, mixed-height cover makes the old apron and the first
            // rising slope read as ground under the forest. Give every edge
            // its own allowance so a larger scree slope cannot take it all.
            auto& Border = Edges[Edge];
            const FVector2D At(Foot.X, Foot.Z);
            const double Patches = Ramp(-.35, .40, FMath::PerlinNoise2D(At * .19));
            const double Near = FMath::Max(1. - Ramp(21., 43., Offsets[Edge]), BankSlope * (.48 + .52 * Patches));
            const double Drift = bRockOpening ? .53 * Patches : 0.;
            if (Stream.FRand() < Area * (.055 + .15 * ScreeCover + Drift) * (.44 + .56 * Near))
            {
                const double Size = Stream.FRand();
                const double Height = FMath::Lerp(.18, bRockOpening ? 1.02 : 1.65, Size * Size);
                Border.Stone.Add({Foot, Height, Stream.FRand() - .33 * Near - .24 * ScreeCover, Burial});
            }
            if (Stream.FRand() < Area * (.035 + .22 * Patches) * (1. - .61 * Site.G))
                Border.Shrub.Add({Foot, FMath::Lerp(.38, 1.20, Stream.FRand()), Stream.FRand() - .24 * Near});
            if (Offsets[Edge] < 33. && Stream.FRand() < Area * (.22 + .38 * Patches + Drift) * (1. - .76 * Site.G))
                Border.Meadow.Add({Foot, FMath::Lerp(.20, .62, Stream.FRand()), Stream.FRand() - .30 * Near});
        }
        const auto Place = [&](TArray<FDressing>& Sites, int32 Budget, EHorizonDressing Kind)
        {
            if (Sites.Num() > Budget)
                Sites.Sort([](const FDressing& A, const FDressing& B) { return A.Priority < B.Priority; });
            for (int32 I = 0; I < FMath::Min(Budget, Sites.Num()); ++I)
            {
                const FDressing& Item = Sites[I];
                Dress(Item.Foot, Item.Height, Kind, Item.Burial);
            }
        };
        Place(RiverStand, RiverTrees, EHorizonDressing::Tree);
        Place(NearStand, FMath::RoundToInt(330. * PerimeterScale), EHorizonDressing::Tree);
        Place(FarStand, FMath::RoundToInt(210. * PerimeterScale), EHorizonDressing::Tree);
        Place(RiverScree, RiverRocks, EHorizonDressing::Boulder);
        Place(OtherScree, OtherRocks, EHorizonDressing::Boulder);
        for (int32 Side = 0; Side < int32(UE_ARRAY_COUNT(Edges)); ++Side)
        {
            auto& Edge = Edges[Side];
            const bool bWest = Side == 0;
            const double Scale = FMath::Max(1., Side < 2 ? MaxZ / OriginalMainMaxZ : MaxX / OriginalMainMaxX);
            Place(Edge.Stone, FMath::RoundToInt((bWest ? 89. : 52.) * Scale), EHorizonDressing::Boulder);
            Place(Edge.Shrub, FMath::RoundToInt(96. * Scale), EHorizonDressing::Understory);
            Place(Edge.Meadow, FMath::RoundToInt((bWest ? 236. : 156.) * Scale), EHorizonDressing::Meadow);
        }
        Place(WaterTrees, 124, EHorizonDressing::Tree);
        Place(WaterScrub, 260, EHorizonDressing::Understory);
    }
}

TArray<UProceduralMeshComponent*> CreateHorizon(AActor& Owner, int32 Width, int32 Depth,
    UMaterialInterface* Paint, UMaterialInterface* DistantPaint,
    double NorthValleyX, double SouthValleyX, TOptional<double> WestCrossingZ,
    FDressHorizon Dress,
    FPlaceCliff Face, TFunctionRef<double(double, double)> GroundHeight)
{
    if (!Paint || !DistantPaint || Width < 2 || Depth < 2 || !Owner.GetRootComponent()) return {};
    const double MaxX = Width - 1., MaxZ = Depth - 1.;
    const double OriginalX = FMath::Min(MaxX, OriginalMainMaxX);
    const double OriginalZ = FMath::Min(MaxZ, OriginalMainMaxZ);
    const double EasternExtension = MaxX - OriginalX;
    const double SouthernExtension = MaxZ - OriginalZ;
    FSurvey Survey;
    if (!Survey.Load()) return {};
    const FVector2D Centre(.5 * MaxX, .5 * MaxZ);
    // Keep the last spoke (128 m rim + 783 m extension) within the crop.
    const double Scale = FMath::Min(4., 4092. / (FMath::Max(Centre.X, Centre.Y) + 911.));
    const double Crossing = WestCrossingZ.Get(.24 * OriginalZ);
    const double NorthShoulder = NorthValleyX >= 0. ? NorthValleyX : .26 * MaxX;
    const double SouthShoulder = SouthValleyX >= 0. ? SouthValleyX : .31 * MaxX;
    const FEscarpment Escarpments[] = {
        {{-25.5, Crossing - 3.8}, {.994, .109}, 13.5, 5.6},
        {{-32.0, Crossing + 12.9}, {.962, -.273}, 11.6, 5.2},
        {{-35.5, Crossing - 17.4}, {.899, .438}, 12.1, 6.4},
        {{NorthShoulder + 26., -33.}, {-.325, .946}, 15.4, 5.9},
        {{SouthShoulder + 26., MaxZ + 35.}, {-.312, -.950}, 15.1, 6.3},
        {{-29., OriginalZ + 25.}, {.967, .254}, 12., 7.8},
        {{-39., OriginalZ + 57.}, {.956, -.293}, 17., 9.3},
    };
    // Preserve valley spacing and add samples only along the longer edges.
    constexpr int32 OriginalColumns = 72, Rings = 75;
    constexpr double ExtensionSpacing = 2.5;
    const int32 ExtraX = FMath::CeilToInt(EasternExtension / ExtensionSpacing);
    const int32 ExtraZ = FMath::CeilToInt(SouthernExtension / ExtensionSpacing);
    const int32 ColumnsX = OriginalColumns + ExtraX;
    const int32 ColumnsZ = OriginalColumns + ExtraZ;
    const int32 Columns = 2 * (ColumnsX + ColumnsZ);
    const auto AlongSide = [](int32 Column, int32 Extra, double Start, double OriginalEnd, double End)
    {
        if (Column <= OriginalColumns)
            return FMath::Lerp(Start, OriginalEnd, double(Column) / OriginalColumns);
        return FMath::Lerp(OriginalEnd, End, double(Column - OriginalColumns) / Extra);
    };
    const FVector2D Valleys(NorthValleyX, SouthValleyX);
    const auto ActiveFaces = MakeArrayView(Escarpments).Left(UE_ARRAY_COUNT(Escarpments) -
        (SouthernExtension >= 70. ? 0 : 2));
    const auto TerrainAt = [&](const FVector2D& At)
    {
        const double OutsideZ = FMath::Max(-At.Y, At.Y - MaxZ);
        const double Outside = FMath::Max(FMath::Max(-At.X, At.X - MaxX), OutsideZ);
        FHorizonSample Site = Survey.Sample(At - Centre, Scale, Outside);
        // Seat the overlap below the playable edge and keep river outlets
        // clear until the end of their support strips.
        const double Mouth = At.Y < 0. ? NorthValleyX : SouthValleyX;
        const double Outlet = OutsideZ > 0. && Mouth >= 0. ? 1. - Ramp(4., 19., FMath::Abs(At.X - Mouth)) : 0.;
        const double Join = Ramp(13. + 15. * Outlet, 54., Outside);
        if (Join < 1.)
        {
            const double Edge = GroundHeight(FMath::Clamp(At.X, 0., MaxX), FMath::Clamp(At.Y, 0., MaxZ)) - .09;
            Site.Height = FMath::Lerp(Edge, Site.Height, Join);
            Site.Forest *= Join;
            Site.Rock *= Join;
            Site.Scree *= Join;
        }
        return Site;
    };
    FHorizonMesh Terrain, Distant;
    Terrain.Reserve(Rings * Columns);
    for (int32 Ring = 0; Ring < Rings; ++Ring)
    {
        const double T = double(Ring) / (Rings - 1);
        const double Distance = 10.75 + 117.25 * T * (.58 + .42 * T);
        const double Left = -Distance, Right = MaxX + Distance;
        const double Near = -Distance, Far = MaxZ + Distance;
        const double OriginalRight = OriginalX + Distance, OriginalFar = OriginalZ + Distance;
        for (int32 Col = 0; Col < Columns; ++Col)
        {
            FVector2D At;
            if (Col < ColumnsX)
                At = FVector2D(AlongSide(Col, ExtraX, Left, OriginalRight, Right), Near);
            else if (Col < ColumnsX + ColumnsZ)
                At = FVector2D(Right, AlongSide(Col - ColumnsX, ExtraZ, Near, OriginalFar, Far));
            else if (Col < 2 * ColumnsX + ColumnsZ)
                At = FVector2D(AlongSide(2 * ColumnsX + ColumnsZ - Col, ExtraX, Left, OriginalRight, Right), Far);
            else
                At = FVector2D(Left, AlongSide(Columns - Col, ExtraZ, Near, OriginalFar, Far));
            const auto Sample = TerrainAt(At);
            Terrain.AddVertex(At, Sample.Height, FLinearColor(Sample.Forest, Sample.Rock, Sample.Depth, Sample.Scree));
        }
    }
    for (int32 Ring = 0; Ring + 1 < Rings; ++Ring)
        Terrain.JoinRings(Ring * Columns, Columns);
    // Keep the distant range out of the near shadow passes. Copy only the
    // shared rim, accumulating both sides' face normals before normalizing.
    Distant.Reserve((1 + 2 * FellRows) * Columns);
    const int32 Rim = (Rings - 1) * Columns;
    Distant.Vertices.Append(Terrain.Vertices.GetData() + Rim, Columns);
    Distant.UV.Append(Terrain.UV.GetData() + Rim, Columns);
    Distant.Cover.Append(Terrain.Cover.GetData() + Rim, Columns);
    Distant.Normals.Append(Terrain.Normals.GetData() + Rim, Columns);
    AddFells(Distant, Columns, MaxX, MaxZ, TerrainAt);
    for (int32 Col = 0; Col < Columns; ++Col)
        Terrain.Normals[Rim + Col] = Distant.Normals[Col];
    const auto Snap = [&](FVector Point)
    {
        Point.Y = TerrainAt(FVector2D(Point.X, Point.Z)).Height;
        return Point;
    };
    TArray<FEscarpment, TInlineAllocator<UE_ARRAY_COUNT(Escarpments)>> Placed;
    for (const FEscarpment& Form : ActiveFaces)
    {
        // Seat imported faces directly on the survey.
        const FVector At(Form.Foot.X, 0., Form.Foot.Y);
        const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(Form.Facing.Y, Form.Facing.X)) - 180.;
        if (Face(At, Yaw, 2. * Form.HalfLength, Form.Rise, Snap)) Placed.Add(Form);
    }
    DressHorizon(Terrain.Vertices, Terrain.Indices, Terrain.Cover, MaxX, MaxZ, Valleys, Placed, Dress);

    // Woods climb the moisture-holding folds between limestone faces. Plant
    // on the final triangles, using the same rock and cover as the material.
    constexpr int32 FellTreeBudget = 176;
    FRandomStream Upland(58721);
    TArray<FDressing> FellTrees;
    FellTrees.Reserve(FellTreeBudget);
    for (int32 I = 0; I < Distant.Indices.Num(); I += 3)
    {
        const int32 IA = Distant.Indices[I], IB = Distant.Indices[I + 1], IC = Distant.Indices[I + 2];
        const FVector& A = Distant.Vertices[IA];
        const FVector& B = Distant.Vertices[IB];
        const FVector& C = Distant.Vertices[IC];
        const FVector Point = ToWorld(A);
        const double Range = FMath::Max(FMath::Max(-Point.X, Point.X - MaxX), FMath::Max(-Point.Z, Point.Z - MaxZ));
        if (Range > 401. || Point.Y < 3. || Point.Y > 87.) continue;
        const FVector Up = FVector::CrossProduct(C - A, B - A);
        const FVector Normal = Up.GetSafeNormal();
        const double Slope = Normal.Z;
        if (Slope < .75) continue;
        const double T = FMath::Sqrt(Upland.FRand());
        const double W = T * Upland.FRand();
        const double U = 1. - T, V = T - W;
        const FVector Root = ToWorld(A * U + B * V + C * W);
        const FLinearColor Cover = Distant.Cover[IA] * U + Distant.Cover[IB] * V + Distant.Cover[IC] * W;
        const FVector2D Site(Root.X, Root.Z);
        const double Copse = FMath::PerlinNoise2D(Site * .023) + .42 * FMath::PerlinNoise2D(Site * .081);
        const double Stand = Ramp(-.16, .43, Copse) * Ramp(.32, .90, Cover.R)
            * (1. - Ramp(.09, .52, FMath::Max(Cover.G, .78f * Cover.A))) * Ramp(.75, .89, Slope);
        const double Belt = Stand * Ramp(4., 14., Root.Y) * (1. - Ramp(57., 86., Root.Y))
            * (1. - Ramp(282., 397., Range));
        const double Area = .00005 * Up.Z;
        if (Upland.FRand() < .16 * Area * Belt)
        {
            // Spend the limited trees on visible flanks. The first wooded
            // ridge hides much of the low ground beyond the shared rim.
            const FVector2D Inward = (FVector2D(.5 * MaxX, .5 * MaxZ) - Site).GetSafeNormal();
            const double Facing = Ramp(-.08, .47, Normal.X * Inward.Y - Normal.Y * Inward.X);
            const double Shoulder = Ramp(.07, .19, Root.Y / Range) * (.42 + .58 * Facing);
            // On an exposed hillside, keep the tallest crowns together in
            // the sheltered core. Let the edge thin out below the skyline.
            const double Height = (7.8 + 9.3 * Upland.FRand()) * (.52 + .57 * Stand);
            FellTrees.Add({Root, Height, .48 * Upland.FRand() - .91 * Stand - .77 * Shoulder});
        }
    }
    if (FellTrees.Num() > FellTreeBudget)
        FellTrees.Sort([](const FDressing& A, const FDressing& B) { return A.Priority < B.Priority; });
    for (int32 I = 0; I < FMath::Min(FellTreeBudget, FellTrees.Num()); ++I)
        Dress(FellTrees[I].Foot, FellTrees[I].Height, EHorizonDressing::Tree, 0.);

    auto Build = [&](FHorizonMesh& Ground, UMaterialInterface* Material, bool bNear)
    {
        auto* Mesh = NewObject<UProceduralMeshComponent>(&Owner);
        Mesh->SetupAttachment(Owner.GetRootComponent());
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetCastShadow(bNear);
        Mesh->bUseComplexAsSimpleCollision = false;
        // Linear RGBA carries woodland, limestone, distance and scree.
        for (FVector& Normal : Ground.Normals) Normal.Normalize();
        Ground.WriteSection(*Mesh, 0, Material);
        Mesh->RegisterComponent();
        return Mesh;
    };
    return {Build(Terrain, Paint, true), Build(Distant, DistantPaint, false)};
}
}
