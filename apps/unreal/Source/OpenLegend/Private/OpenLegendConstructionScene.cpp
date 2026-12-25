#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "OpenLegendHouseMesh.h"

#include "Components/LineBatchComponent.h"
#include "Components/StaticMeshComponent.h"

using namespace OpenLegend;

namespace
{
bool ShapeBounds(const FObject& Shape, FVector& Min, FVector& Max)
{
    return Point(Object(Shape, TEXT("min")), Min) && Point(Object(Shape, TEXT("max")), Max)
        && Min.X < Max.X && Min.Y < Max.Y && Min.Z < Max.Z;
}
}

bool AOpenLegendScene::ReadPanel(const FObject& Panel, FVector (&Top)[4], FVector (&Bottom)[4])
{
    double Thickness;
    const auto& Corners = Array(Panel, TEXT("corners"));
    if (Corners.Num() != 4 || !Number(Panel, TEXT("thickness"), Thickness) || Thickness <= 0) return false;
    for (int32 I = 0; I < 4; ++I)
        if (!Point(Record(Corners[I]), Top[I])) return false;
    const FVector Normal = FVector::CrossProduct(Top[1] - Top[0], Top[3] - Top[0]).GetSafeNormal();
    if (Normal.IsNearlyZero()) return false;
    for (int32 I = 0; I < 4; ++I) Bottom[I] = Top[I] - Normal * Thickness;
    return true;
}

void AOpenLegendScene::ClearAssembly(FContact& Contact)
{
    if (Contact.AssemblyPieces.IsEmpty()) return;
    for (const auto& Part : Contact.AssemblyPieces)
        if (auto* Mesh = Part.Get())
        {
            PickableContacts.Remove(Mesh);
            Mesh->DestroyComponent();
        }
    Contact.AssemblyPieces.Reset();
    ++GeometryRevision;
}

void AOpenLegendScene::UpdateAssembly(FContact& Contact, const FString& Id, const FObject& Assembly)
{
    ClearAssembly(Contact);
    if (!Assembly) return;
    if (String(Assembly, TEXT("implementation")) == TEXT("framed-building")) return AddBuildingParts(Contact, Id, Assembly);
    const auto Presentation = Object(Assembly, TEXT("presentation"));
    const FString PostColor = String(Presentation, TEXT("postColor"));
    const FString CoverColor = String(Presentation, TEXT("coverColor"));
    auto* Posts = TerrainMaterial ? SolidMaterial(PostColor.IsEmpty() ? FColor(111, 81, 49) : FColor::FromHex(PostColor)) : nullptr;
    auto* Cover = TerrainMaterial ? SolidMaterial(CoverColor.IsEmpty() ? FColor(135, 121, 72) : FColor::FromHex(CoverColor)) : nullptr;
    const bool bShelter = String(Assembly, TEXT("implementation")) == TEXT("four-corner-flexible-bays");
    const auto& Shapes = Array(Assembly, TEXT("shapes"));
    Contact.AssemblyPieces.Reserve(Shapes.Num());
    for (const auto& Value : Shapes)
    {
        const auto Shape = Record(Value);
        const FString ShapeRole = String(Shape, TEXT("role"));
        const bool bDecoration = bShelter && ShapeRole == TEXT("binding");
        UPrimitiveComponent* Mesh = nullptr;
        if (const auto Panel = Object(Shape, TEXT("panel")))
        {
            FVector Top[4], Bottom[4];
            // A flexible roof has a finite movement surface but allows sight.
            if (ReadPanel(Panel, Top, Bottom)) Mesh = Prism(Top, Bottom, true, !bShelter, Cover, false);
        }
        else
        {
            FVector Min, Max;
            if (ShapeBounds(Shape, Min, Max))
            {
                const bool bRoof = bShelter && ShapeRole == TEXT("cover");
                const bool bPanel = bRoof || ShapeRole == TEXT("panel") || ShapeRole == TEXT("access-panel") || ShapeRole == TEXT("gate");
                Mesh = Box(ToScene((Min + Max) / 2), ToScene(Max - Min).GetAbs(), !bDecoration, !bDecoration && !bRoof,
                    bPanel ? Cover : Posts, false);
            }
        }
        if (!Mesh) continue;
        if (bDecoration) Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        else PickableContacts.Add(Mesh, Id);
        Contact.AssemblyPieces.Add(Mesh);
    }
    if (!Contact.AssemblyPieces.IsEmpty()) ++GeometryRevision;
}

void AOpenLegendScene::AddBuildingParts(FContact& Contact, const FString& Id, const FObject& Assembly)
{
    // Two merged pictures, one below the eaves and one above, keep a finished
    // house to six draws. Movement still needs one convex shape per component.
    FHouseMesh Shown[2][HouseSurfaces];
    TArray<FHouseBlock> Blocks;
    for (const auto& Value : Array(Assembly, TEXT("parts")))
    {
        const auto Row = Record(Value);
        const auto Part = ReadHousePart(Object(Row, TEXT("frame")), String(Row, TEXT("id")), String(Row, TEXT("role")));
        if (!Part) continue;
        const bool bRoof = Part->Role == EHouseRole::RoofSection;
        Blocks.Reset();
        HouseBlocks(*Part, false, Blocks);
        for (const auto& Block : Blocks) AddFittedBlock(Block, Shown[bRoof][int32(Block.Surface)]);
        Blocks.Reset();
        HouseHulls(*Part, Blocks);
        for (const auto& Block : Blocks)
        {
            const TConstArrayView<FVector> Bottom(Block.Corner, 4), Top(Block.Corner + 4, 4);
            // Thatch stops a body but not the sight of an overhead view.
            UPrimitiveComponent* Solid = bRoof ? Prism(Top, Bottom, true, false, nullptr, false)
                : Box(ToScene((Bottom[0] + Top[2]) / 2.), ToScene(Top[2] - Bottom[0]).GetAbs(), true, true, nullptr, false);
            if (!Solid) continue;
            Solid->SetVisibility(false);
            PickableContacts.Add(Solid, Id);
            Contact.AssemblyPieces.Add(Solid);
        }
    }
    for (const auto& Layer : Shown)
        if (auto* Mesh = BuildingPicture(Layer)) Contact.AssemblyPieces.Add(Mesh);
    if (!Contact.AssemblyPieces.IsEmpty()) ++GeometryRevision;
}

UProceduralMeshComponent* AOpenLegendScene::BuildingPicture(TConstArrayView<FHouseMesh> Shown)
{
    static const FColor Plain[HouseSurfaces] = {FColor(111, 81, 49), FColor(176, 150, 112), FColor(135, 121, 72)};
    UProceduralMeshComponent* Mesh = nullptr;
    for (int32 Surface = 0; Surface < HouseSurfaces; ++Surface)
    {
        if (Shown[Surface].Indices.IsEmpty()) continue;
        if (!Mesh)
        {
            Mesh = NewObject<UProceduralMeshComponent>(this);
            Mesh->SetupAttachment(GetRootComponent());
            Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        }
        Shown[Surface].Upload(*Mesh, Surface);
        UMaterialInterface* Material = BuildingSurfaces[Surface];
        if (!Material && TerrainMaterial) Material = SolidMaterial(Plain[Surface]);
        if (Material) Mesh->SetMaterial(Surface, Material);
    }
    if (Mesh) Mesh->RegisterComponent();
    return Mesh;
}

UMeshComponent* AOpenLegendScene::StackedPicture(const FString& Appearance)
{
    FHouseMesh Shown[HouseSurfaces];
    TArray<FHouseBlock> Blocks;
    for (const auto& Part : StackedParts(Appearance)) HouseBlocks(Part, false, Blocks);
    FBox Extent(ForceInit);
    for (const auto& Block : Blocks)
    {
        AddFittedBlock(Block, Shown[int32(Block.Surface)]);
        for (const FVector& Corner : Block.Corner) Extent += ToScene(Corner);
    }
    auto* Mesh = BuildingPicture(Shown);
    if (!Mesh) return nullptr;
    // The cursor finds the whole stack, not only the small spot its items lie on.
    FVector Corners[8];
    Extent.GetVertices(Corners);
    Mesh->bUseComplexAsSimpleCollision = false;
    Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
    Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    Mesh->AddCollisionConvexMesh(TArray<FVector>(Corners, 8));
    return Mesh;
}

void AOpenLegendScene::ShowBuildingPlan(TConstArrayView<FPlannedPart> Parts)
{
    if (Parts.IsEmpty())
    {
        if (BuildingPlan) BuildingPlan->ClearAllMeshSections();
        return;
    }
    if (!BuildingPlan)
    {
        BuildingPlan = NewObject<UProceduralMeshComponent>(this);
        BuildingPlan->SetupAttachment(GetRootComponent());
        BuildingPlan->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        BuildingPlan->SetCastShadow(false);
        BuildingPlan->RegisterComponent();
    }
    const double Now = GetWorld()->GetTimeSeconds();
    double Ground = TNumericLimits<double>::Max();
    FHouseMesh Light;
    TArray<FHouseBlock> Blocks;
    for (const auto& Planned : Parts)
    {
        Ground = FMath::Min(Ground, Planned.Part.At.Y);
        Blocks.Reset();
        HouseBlocks(Planned.Part, true, Blocks);
        const double Age = FMath::Clamp(Planned.Born - Now, -8., 8.);
        for (const auto& Block : Blocks) AddPlanBlock(Block, Age, Planned.Look, Light);
    }
    Light.Upload(*BuildingPlan, 0);
    if (PlanLight)
    {
        PlanLight->SetScalarParameterValue(TEXT("DrawnAt"), Now);
        PlanLight->SetScalarParameterValue(TEXT("GroundHeight"), Ground * 100.);
        PlanLight->SetScalarParameterValue(TEXT("ReducedMotion"), bSceneryStill ? 1.f : 0.f);
        BuildingPlan->SetMaterial(0, PlanLight);
    }
    else if (TerrainMaterial) BuildingPlan->SetMaterial(0, SolidMaterial(FColor(90, 160, 235)));
}

void AOpenLegendScene::ShowConstructionPreview(const FObject& Preview)
{
    if (ConstructionPreview) ConstructionPreview->Flush();
    const auto& Shapes = Array(Preview, TEXT("shapes"));
    if (Shapes.IsEmpty()) return;
    if (!ConstructionPreview)
    {
        ConstructionPreview = NewObject<ULineBatchComponent>(this);
        ConstructionPreview->SetupAttachment(GetRootComponent());
        ConstructionPreview->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        ConstructionPreview->RegisterComponent();
    }
    const FLinearColor Color(Bool(Preview, TEXT("ok")) ? FColor(201, 224, 161) : FColor(240, 153, 128));
    auto& Lines = ConstructionPreview->BatchedLines;
    const auto Edge = [&](const FVector& A, const FVector& B)
    {
        Lines.Emplace(ToScene(A), ToScene(B), Color, -1.f, 2.f, SDPG_World);
    };
    for (const auto& Value : Shapes)
    {
        const auto Shape = Record(Value);
        FVector Top[4], Bottom[4];
        if (const auto Panel = Object(Shape, TEXT("panel")))
        {
            if (!ReadPanel(Panel, Top, Bottom)) continue;
        }
        else
        {
            FVector Min, Max;
            if (!ShapeBounds(Shape, Min, Max)) continue;
            if (String(Shape, TEXT("geometry")) == TEXT("cylinder"))
            {
                const FVector Centre = (Min + Max) / 2;
                const FVector Radius = (Max - Min) / 2;
                constexpr int32 Sides = 16;
                const auto PointAt = [&](int32 Step, double Height)
                {
                    const double Angle = UE_TWO_PI * Step / Sides;
                    return FVector(Centre.X + Radius.X * FMath::Cos(Angle), Height,
                        Centre.Z + Radius.Z * FMath::Sin(Angle));
                };
                for (int32 I = 0; I < Sides; ++I)
                {
                    Edge(PointAt(I, Min.Y), PointAt(I + 1, Min.Y));
                    Edge(PointAt(I, Max.Y), PointAt(I + 1, Max.Y));
                    if (I % 4 == 0) Edge(PointAt(I, Min.Y), PointAt(I, Max.Y));
                }
                continue;
            }
            Top[0] = FVector(Min.X, Max.Y, Min.Z);
            Top[1] = FVector(Max.X, Max.Y, Min.Z);
            Top[2] = FVector(Max.X, Max.Y, Max.Z);
            Top[3] = FVector(Min.X, Max.Y, Max.Z);
            for (int32 I = 0; I < 4; ++I) Bottom[I] = FVector(Top[I].X, Min.Y, Top[I].Z);
        }
        for (int32 I = 0; I < 4; ++I)
        {
            Edge(Top[I], Top[(I + 1) % 4]);
            Edge(Bottom[I], Bottom[(I + 1) % 4]);
            Edge(Top[I], Bottom[I]);
        }
    }
    ConstructionPreview->UpdateBounds();
    ConstructionPreview->MarkRenderStateDirty();
}
