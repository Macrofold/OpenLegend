#pragma once

#include "CoreMinimal.h"
#include "OpenLegendJson.h"
#include "ProceduralMeshComponent.h"

// Shapes for the parts of a drawn building. The server's frame is the only
// source of a part's size and place. Fitted walls and glowing plans use the same
// blocks, so a plan always looks like the house it becomes. Timbers and battens
// added here are decoration: HouseHulls repeats only what the server collides with.
// docs/projects/construction-tech-design.md#drawing-parts
namespace OpenLegend
{
    enum class EHouseSurface : uint8 { Frame, Fill, Cover, Count };
    constexpr int32 HouseSurfaces = int32(EHouseSurface::Count);

    enum class EHouseRole : uint8 { Post, Beam, Wall, Door, Window, Gable, RoofFrame, RoofSection, Sheet };

    struct FHousePart
    {
        FString Id;
        EHouseRole Role = EHouseRole::Sheet;
        // World meters. The middle of the footprint at the part's base.
        FVector At = FVector::ZeroVector;
        bool bAlongX = true;
        double Length = 0, Height = 0, Depth = 0;
        // Extra height at the start, middle and end.
        FVector Rise = FVector::ZeroVector;
        // Width, bottom and top of a doorway or window.
        TOptional<FVector> Opening;

        bool IsWall() const { return Role == EHouseRole::Wall || Role == EHouseRole::Door || Role == EHouseRole::Window; }
        FVector Place(double Along, double Up, double Across) const;
        FBox Bounds() const;
    };

    // The frame's fields come from Frame. Fitted parts nest it and planned parts carry it inline.
    TOptional<FHousePart> ReadHousePart(const FObject& Frame, const FString& Id, const FString& Role);

    // Six faces between two rings of four corners in the same order, in world meters.
    struct FHouseBlock
    {
        FVector Corner[8];
        EHouseSurface Surface;
        // From the high edge of a roof section to its low edge, over the ground.
        FVector Fall = FVector::ZeroVector;
    };

    struct FHouseMesh
    {
        TArray<FVector> Vertices, Normals;
        TArray<FVector2D> UV, Edge, Size, Look;
        TArray<FProcMeshTangent> Tangents;
        TArray<int32> Indices;
        void Upload(UProceduralMeshComponent& Mesh, int32 Section) const;
    };

    // How a planned part glows. BuildingPlan.ush reads these numbers.
    enum class EPlanLook : uint8 { Waiting, Ready, Next, Refused, Pointed };

    struct FPlannedPart
    {
        FHousePart Part;
        EPlanLook Look = EPlanLook::Waiting;
        // World seconds. New parts draw themselves upward from this moment.
        double Born = 0;
    };

    void HouseBlocks(const FHousePart& Part, bool bPlan, TArray<FHouseBlock>& Out);
    // Unused parts stored on the ground, centered on it. Worlds name these shapes as an entity's
    // appearance: stack:posts, stack:walls, stack:roof-frames or stack:thatch. Empty for any other name.
    TArray<FHousePart> StackedParts(const FString& Appearance);
    // What the server collides with. Every block is an upright box except a sloped roof section.
    void HouseHulls(const FHousePart& Part, TArray<FHouseBlock>& Out);
    // Textured, with softened edges.
    void AddFittedBlock(const FHouseBlock& Block, FHouseMesh& Out);
    // Every face carries its own size, so the plan material can draw even edges.
    // Age is in seconds and stays small: these values are kept in half precision.
    void AddPlanBlock(const FHouseBlock& Block, double Age, EPlanLook Look, FHouseMesh& Out);
}
