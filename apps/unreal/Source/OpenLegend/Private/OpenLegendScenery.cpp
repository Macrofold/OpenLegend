#include "OpenLegendScene.h"

#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/ConfigCacheIni.h"
#include "OpenLegendCoordinates.h"

using namespace OpenLegend;

void AOpenLegendScene::ClearScenery()
{
    for (const auto& Part : Scenery)
        if (Part.IsValid()) Part->DestroyComponent();
    Scenery.Reset();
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
            Part->SetCastShadow(bShadow);
            Part->AddInstances(Transforms, false, false, false);
            Part->RegisterComponent();
            Scenery.Add(Part);
        }
    }
}
