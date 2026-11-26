#include "OpenLegendScene.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/ConfigCacheIni.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendGlass.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

using namespace OpenLegend;

void AOpenLegendScene::ClearScenery()
{
    for (const auto& Part : Scenery)
        if (Part.IsValid()) Part->DestroyComponent();
    Scenery.Reset();
    ProtectedGround.RemoveAll([](const auto& Part){ return !Part.IsValid(); });
}

// The original landscape has a 13 m visual border for its outlying trees.
// Extend each edge at the same clamped ground height used to place those trees.
// This mesh never participates in picking, movement, sight or camera collision.
void AOpenLegendScene::AddSurroundingGround()
{
    constexpr double Margin = 13;
    TArray<FVector> Vertices, Normals;
    TArray<int32> Triangles;
    for (const auto& Surface : Surfaces)
    {
        if (!Surface.bTerrain) continue;
        const auto AddStrip = [&](double X0, double X1, double Z0, double Z1)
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
        };
        const bool Left = Surface.MinX == 0, Right = Surface.MaxX == MapWidth - 1;
        if (Left) AddStrip(-Margin, 0, Surface.MinZ, Surface.MaxZ);
        if (Right) AddStrip(Surface.MaxX, Surface.MaxX + Margin, Surface.MinZ, Surface.MaxZ);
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
    if (Vertices.IsEmpty()) return;
    auto* Mesh = NewObject<UProceduralMeshComponent>(this);
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetCastShadow(false);
    Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, {}, {}, {}, false);
    auto* Paint = UMaterialInstanceDynamic::Create(TerrainMaterial, this);
    Paint->SetScalarParameterValue(TEXT("BorderGrass"), 1);
    Paint->SetScalarParameterValue(TEXT("MapHeight"), MapHeight);
    Mesh->SetMaterial(0, Paint);
    ProtectGround(Mesh);
    Mesh->RegisterComponent();
    Scenery.Add(Mesh);
}

void AOpenLegendScene::RefreshScenery()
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
    struct FInstances { TArray<FTransform> Lit, Shadow; };
    TMap<FString, FInstances> Groups;
    for (const auto& Value : Array(Object(Map, TEXT("spatial")), TEXT("scenery")))
    {
        const auto Row = Record(Value);
        const FString Key = String(Row, TEXT("appearance"));
        FVector Foot;
        double Width, Height, Seed;
        if (!Paths.Contains(Key) || !Point(Object(Row, TEXT("position")), Foot)
            || !Number(Row, TEXT("width"), Width) || !Number(Row, TEXT("height"), Height)
            || !Number(Row, TEXT("seed"), Seed)) continue;

        // The glTF importer puts source X along Unreal X. ToScene puts it along -Y.
        const double Angle = -90.0 - FMath::Sin(Foot.X * 12.9898 + Foot.Z * 78.233 + Seed) * 360.0;
        auto& Group = Groups.FindOrAdd(Key);
        (Bool(Row, TEXT("castShadows")) ? Group.Shadow : Group.Lit).Emplace(
            FRotator(0, Angle, 0), ToScene(Foot), FVector(Width, Width, Height));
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
            AddSurroundingGround();
            break;
        }
    }
    for (const auto& Pair : Groups)
    {
        auto* Model = LoadObject<UStaticMesh>(nullptr, *Paths.FindChecked(Pair.Key));
        if (!Model) continue;
        const bool bHasWood = Model->ContainsPhysicsTriMeshData(false);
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
            if (!bHasWood) ProtectGround(Part);
            Part->SetCastShadow(bShadow);
            Part->SetNumCustomDataFloats(1);
            Part->AddInstances(Transforms, false, false, false);
            for (int32 Index = 0; Index < Transforms.Num(); ++Index)
                Part->SetCustomDataValue(Index, 0, Transforms[Index].GetScale3D().Z, false);
            Part->SetBoundsScale(1.06f);
            Part->SetEvaluateWorldPositionOffset(!IsGlassMotionReduced());
            Part->RegisterComponent();
            Scenery.Add(Part);
        }
    }
}
