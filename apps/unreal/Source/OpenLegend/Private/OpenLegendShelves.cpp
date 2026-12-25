#include "OpenLegendShelves.h"

#include "GameFramework/Actor.h"
#include "OpenLegendCoordinates.h"
#include "ProceduralMeshComponent.h"

namespace OpenLegend
{
void ShadeLimestone(TArray<FVector>& Vertices, TArray<int32>& Indices, TArray<FVector2D>& UV,
    TArray<FVector>& Normals, TArray<FLinearColor>* Cover)
{
    struct FNormalGroup
    {
        FVector Reference;
        int32 Vertex, Next;
    };
    // Keep each adjoining rock plane smooth and light across a joint independently.
    constexpr double SmoothDot = .906; // About 25 degrees.
    TArray<int32> FirstGroup;
    FirstGroup.Init(INDEX_NONE, Vertices.Num());
    TArray<FNormalGroup> Groups;
    Groups.Reserve(Vertices.Num());
    Normals.Init(FVector::ZeroVector, Vertices.Num());
    for (int32 I = 0; I < Indices.Num(); I += 3)
    {
        const FVector A = Vertices[Indices[I]], B = Vertices[Indices[I + 1]], C = Vertices[Indices[I + 2]];
        const FVector Face = FVector::CrossProduct(C - A, B - A)
            .GetSafeNormal(UE_DOUBLE_SMALL_NUMBER, FVector::UpVector);
        for (int32 Corner = I; Corner < I + 3; ++Corner)
        {
            const int32 Source = Indices[Corner];
            int32 Group = FirstGroup[Source];
            while (Group != INDEX_NONE && FVector::DotProduct(Groups[Group].Reference, Face) < SmoothDot)
                Group = Groups[Group].Next;
            if (Group == INDEX_NONE)
            {
                int32 Vertex = Source;
                if (FirstGroup[Source] != INDEX_NONE)
                {
                    const FVector Position = Vertices[Source];
                    const FVector2D Texture = UV[Source];
                    if (Cover)
                    {
                        const FLinearColor Paint = (*Cover)[Source];
                        Cover->Add(Paint);
                    }
                    Vertex = Vertices.Add(Position);
                    UV.Add(Texture);
                    Normals.Add(FVector::ZeroVector);
                }
                Group = Groups.Add({Face, Vertex, FirstGroup[Source]});
                FirstGroup[Source] = Group;
            }
            const int32 Vertex = Groups[Group].Vertex;
            Normals[Vertex] += Face;
            Indices[Corner] = Vertex;
        }
    }
    for (FVector& Normal : Normals)
        Normal = Normal.GetSafeNormal(UE_DOUBLE_SMALL_NUMBER, FVector::UpVector);
}

namespace
{
    struct FSection
    {
        TArray<FVector> Vertices, Normals;
        TArray<FVector2D> UV;
        TArray<int32> Indices;

        void Triangle(int32 A, int32 B, int32 C)
        {
            // ToScene reflects one axis. Procedural mesh triangles wind clockwise from outside.
            FVector Normal = FVector::CrossProduct(Vertices[C] - Vertices[A], Vertices[B] - Vertices[A]);
            if (!Normal.Normalize()) return;
            Indices.Append({A, B, C});
        }

        void ConnectRings(int32 Lower, int32 Upper, int32 Count)
        {
            for (int32 I = 0; I < Count; ++I)
            {
                const int32 Next = (I + 1) % Count;
                if (I % 2)
                {
                    Triangle(Lower + I, Upper + I, Lower + Next);
                    Triangle(Upper + I, Upper + Next, Lower + Next);
                }
                else
                {
                    Triangle(Lower + I, Upper + I, Upper + Next);
                    Triangle(Lower + I, Upper + Next, Lower + Next);
                }
            }
        }

        void Seal(int32 Bottom, int32 Top, int32 Count, int32 Sole, int32 Crown)
        {
            for (int32 I = 0; I < Count; ++I)
            {
                const int32 Next = (I + 1) % Count;
                Triangle(Top + I, Crown, Top + Next);
                Triangle(Bottom + I, Bottom + Next, Sole);
            }
        }
    };

    struct FForm
    {
        FSection& Mesh;
        const FStoneShelf& Shelf;
        double CosYaw, SinYaw;

        int32 Vertex(const FVector2D& Across, double Rise)
        {
            const double X = Across.X * Shelf.Width, Z = Across.Y * Shelf.Depth;
            const FVector Point = Shelf.Foot
                + FVector(CosYaw * X - SinYaw * Z, Rise * Shelf.Height, SinYaw * X + CosYaw * Z);
            Mesh.UV.Emplace(Point.X, Point.Z);
            return Mesh.Vertices.Add(ToScene(Point));
        }
    };

    // Unequal buttresses and an oblique, broken strike give broad planar faces room to read.
    const FVector2D Rim[] = {{-.94, -.59}, {-.58, -.92}, {.15, -.95}, {.80, -.62}, {.98, -.29},
        {.64, -.13}, {.69, .19}, {.92, .53}, {.19, .96}, {-.47, .81}, {-.96, .47}};
    constexpr int32 CutsPerEdge = 5;
    constexpr int32 RimCount = UE_ARRAY_COUNT(Rim) * CutsPerEdge;

    struct FBedRow
    {
        double Rise, Lip;
    };

    // The recessed rows under the stronger lips leave real undersides in the silhouette.
    constexpr FBedRow Beds[] = {{0., .008}, {.066, .063}, {.145, .025}, {.199, -.071}, {.222, -.069},
        {.251, .102}, {.290, .112}, {.374, .017}, {.419, -.042}, {.468, -.033}, {.500, .086},
        {.561, .066}, {.663, -.043}, {.691, -.055}, {.734, .070}, {.820, .045}, {.946, -.012}, {1., -.038}};

    void AddBeddedMass(FForm& Form, FRandomStream& Random)
    {
        const double Phase = 2. * PI * Random.GetFraction();
        const double Strike = (Random.GetFraction() - .5) * .13;
        const double Lean = Random.FRandRange(.084f, .127f);
        const double BedPitch = Random.FRandRange(.12f, .23f);
        const double FaultDrift = Random.FRandRange(.12f, .32f);
        const double BedBow = Random.FRandRange(-.18f, .19f);
        const int32 Bottom = Form.Mesh.Vertices.Num();
        FVector2D TopEdge[RimCount];
        double TopRise[RimCount];
        for (int32 Row = 0; Row < UE_ARRAY_COUNT(Beds); ++Row)
        {
            const FBedRow& Bed = Beds[Row];
            const double Rise = Bed.Rise;
            const FVector2D Center(.013 - Lean * Rise, .023 * FMath::Sin(Phase) * Rise);
            for (int32 I = 0; I < RimCount; ++I)
            {
                const int32 Edge = I / CutsPerEdge;
                const double T = double(I % CutsPerEdge) / CutsPerEdge;
                const FVector2D At = FMath::Lerp(Rim[Edge], Rim[(Edge + 1) % UE_ARRAY_COUNT(Rim)], T);
                const double Turn = double(I) / RimCount;
                const double Angle = 2. * PI * Turn;
                const double Fault = 3. * Turn + FaultDrift * Rise + .11 * FMath::Sin(Angle + Phase);
                const double Offset = Fault - FMath::RoundToDouble(Fault);
                const double Joint = FMath::Max(0., 1. - FMath::Abs(Offset) / (Offset < 0. ? .145 : .096));
                const double Exposure = FMath::SmoothStep(-.66, .50,
                    FMath::Sin(2. * Angle + Phase + 2.5 * Rise) + .41 * FMath::Cos(3. * Angle - 2.7 * Rise));
                const double Shoulder = FMath::Max(0., Rise - (.35 + .29 * Exposure));
                const double Lip = Bed.Lip * (.29 + .71 * Exposure) * (1. - .59 * Joint);
                const double Scale = 1. - .101 * Rise - .58 * Shoulder + Lip
                    - Joint * (.082 + .134 * Exposure) * (.36 + .64 * Rise);
                // One end of a bed protrudes as a blade. Toward the joint it
                // stops abruptly, leaving the overlapping fronts staggered.
                const double Nose = FMath::SmoothStep(.12, .95, At.X) * (1. - Joint);
                const double Chip = .008 * FMath::Sin(15. * Angle + Phase + 23. * Rise) * Exposure;
                const FVector2D Point = Center + Scale * FVector2D(.365 * At.X, .400 * At.Y + Strike * At.X)
                    + FVector2D(Nose * .38 * FMath::Max(0., Lip) + Chip, -.14 * Lip * Nose + .56 * Chip);
                const double Dip = .033 + BedPitch * (.53 + .34 * At.Y + (.24 + BedBow) * At.X);
                // The opposed flanks of the joint offset the beds across a short fault.
                const double Slip = .066 * FMath::Clamp(Offset / .118, -1., 1.) * FMath::Max(0., 1. - 2. * FMath::Abs(Offset));
                const double Y = Rise * (1. - Dip) + Slip * Rise * (1. - Rise);
                Form.Vertex(Point, Y);
                if (Row == UE_ARRAY_COUNT(Beds) - 1)
                {
                    TopEdge[I] = Point;
                    TopRise[I] = Y;
                }
            }
            if (Row > 0) Form.Mesh.ConnectRings(Bottom + (Row - 1) * RimCount, Bottom + Row * RimCount, RimCount);
        }

        const int32 Inner = Form.Mesh.Vertices.Num();
        const FVector2D Peak(-.082 - Lean, -.082 + .050 * FMath::Sin(Phase));
        for (int32 I = 0; I < RimCount; ++I)
        {
            const double Across = double(I) / RimCount * (2. * PI);
            Form.Vertex(FMath::Lerp(Peak, TopEdge[I], .57 + .11 * FMath::Sin(3. * Across + Phase)),
                FMath::Lerp(.988, TopRise[I], .64) - .014 * FMath::Cos(5. * Across + Phase));
        }
        Form.Mesh.ConnectRings(Inner - RimCount, Inner, RimCount);
        const int32 Sole = Form.Vertex(FVector2D::ZeroVector, 0.);
        const int32 Crown = Form.Vertex(Peak, 1.);
        Form.Mesh.Seal(Bottom, Inner, RimCount, Sole, Crown);
    }

    // Broken pieces use a wedge-shaped profile. The wider pieces sit inside the
    // bedding and emerge as displaced ledges, with smaller scree at their toes.
    void AddBrokenSlab(FForm& Form, FRandomStream& Random, const FVector2D& Center,
        const FVector2D& Radius, double Height, double Angle)
    {
        constexpr int32 Corners = 7;
        const FVector2D Outline[Corners] = {{-.97, -.36}, {-.68, -.88}, {.29, -.62}, {.99, -.16},
            {.68, .31}, {.15, .81}, {-.71, .59}};
        constexpr FBedRow Profile[] = {{0., .83}, {.24, .95}, {.58, .77}, {.67, 1.}, {1., .76}};
        const double Cos = FMath::Cos(Angle), Sin = FMath::Sin(Angle);
        const double Pitch = Random.FRandRange(-.34f, .39f);
        FVector2D Edge[Corners];
        for (int32 I = 0; I < Corners; ++I)
        {
            const FVector2D At = Outline[I];
            Edge[I] = FVector2D(Cos * At.X - Sin * At.Y, Sin * At.X + Cos * At.Y)
                * Random.FRandRange(.76f, .99f);
        }
        const int32 Bottom = Form.Mesh.Vertices.Num();
        FVector2D Peak;
        for (int32 Row = 0; Row < UE_ARRAY_COUNT(Profile); ++Row)
        {
            const double Rise = Profile[Row].Rise;
            Peak = Center + FVector2D(-.142 * Radius.X * Rise, .17 * Radius.Y * Rise * Pitch);
            for (int32 I = 0; I < Corners; ++I)
            {
                const FVector2D At = Edge[I] * Profile[Row].Lip;
                Form.Vertex(Peak + FVector2D(At.X * Radius.X, At.Y * Radius.Y),
                    Height * Rise * (.74 + .20 * Outline[I].X + Pitch * .35 * Outline[I].Y));
            }
            if (Row) Form.Mesh.ConnectRings(Bottom + (Row - 1) * Corners, Bottom + Row * Corners, Corners);
        }
        const int32 Sole = Form.Vertex(Center, 0.);
        const int32 Crown = Form.Vertex(Peak, Height * .76);
        Form.Mesh.Seal(Bottom, Bottom + (UE_ARRAY_COUNT(Profile) - 1) * Corners, Corners, Sole, Crown);
    }

    void AddShelf(FSection& Mesh, const FStoneShelf& Shelf)
    {
        const double Angle = FMath::DegreesToRadians(Shelf.Yaw);
        FForm Form{Mesh, Shelf, FMath::Cos(Angle), FMath::Sin(Angle)};
        const uint32 Seed = uint32(FMath::RoundToInt(Shelf.Foot.X * 97.)) * 92837111u
            ^ uint32(FMath::RoundToInt(Shelf.Foot.Z * 97.)) * 689287499u;
        FRandomStream Random(int32(Seed & 0x7fffffffu));
        AddBeddedMass(Form, Random);

        const double Side = Random.GetFraction() < .5f ? -1. : 1.;
        const double RubbleAngle = Random.FRandRange(-.8f, .8f);
        AddBrokenSlab(Form, Random, FVector2D(.233, -.205 * Side), FVector2D(.214, .231),
            Random.FRandRange(.27f, .46f), RubbleAngle);
        AddBrokenSlab(Form, Random, FVector2D(.099, .267 * Side), FVector2D(.297, .178),
            Random.FRandRange(.43f, .68f), RubbleAngle + 1.8 * Side);
        AddBrokenSlab(Form, Random, FVector2D(-.278, .282 * Side), FVector2D(.162, .164),
            Random.FRandRange(.28f, .56f), RubbleAngle - .7 * Side);

        for (int32 I = 0; I < 10; ++I)
        {
            const double T = (I + double(Random.GetFraction())) / 10.;
            const double Ridge = .64 + 3.9 * T;
            const double X = .353 * FMath::Sin(Ridge) + Random.FRandRange(-.03f, .035f);
            const double Z = .359 * FMath::Cos(Ridge) * Side;
            const double Size = Random.FRandRange(.028f, .089f);
            AddBrokenSlab(Form, Random, FVector2D(X, Z),
                FVector2D(Size, Size * Random.FRandRange(.70f, 1.20f)), Random.FRandRange(.045f, .19f),
                Ridge + Random.FRandRange(-1.f, 1.f));
        }
        // The thin outer chips step from the broken faces into the grass in two uneven trails.
        AddBrokenSlab(Form, Random, FVector2D(.429, -.286 * Side), FVector2D(.043, .060),
            .061, RubbleAngle + 2.2 * Side);
        AddBrokenSlab(Form, Random, FVector2D(.440, .096 * Side), FVector2D(.032, .043),
            .045, RubbleAngle - 1.3 * Side);
        AddBrokenSlab(Form, Random, FVector2D(.284, .431 * Side), FVector2D(.067, .043),
            .085, RubbleAngle + .4 * Side);
    }
}

UProceduralMeshComponent* CreateShelves(AActor& Owner, TConstArrayView<FStoneShelf> Shelves,
    UMaterialInterface* Material)
{
    if (Shelves.IsEmpty()) return nullptr;
    FSection Geometry;
    Geometry.Vertices.Reserve(1600 * Shelves.Num());
    Geometry.UV.Reserve(1600 * Shelves.Num());
    Geometry.Indices.Reserve(9900 * Shelves.Num());
    for (const FStoneShelf& Shelf : Shelves)
        if (Shelf.Width > 0. && Shelf.Depth > 0. && Shelf.Height > 0.) AddShelf(Geometry, Shelf);
    if (Geometry.Indices.IsEmpty()) return nullptr;
    ShadeLimestone(Geometry.Vertices, Geometry.Indices, Geometry.UV, Geometry.Normals);

    auto* Mesh = NewObject<UProceduralMeshComponent>(&Owner);
    Mesh->SetupAttachment(Owner.GetRootComponent());
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCastShadow(true);
    Mesh->bUseComplexAsSimpleCollision = false;
    Mesh->CreateMeshSection_LinearColor(0, Geometry.Vertices, Geometry.Indices, Geometry.Normals,
        Geometry.UV, {}, {}, false);
    Mesh->SetMaterial(0, Material);
    Mesh->RegisterComponent();
    return Mesh;
}
}
