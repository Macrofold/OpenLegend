// Low walls in the scene. One section fills one square metre of ground.
//
// - The arms follow the server's rule in native/simulation/src/hearth/wall.rs. Change both
//   together, or people will hide behind stones that arrows pass through.
// - The halves that make up a wall come from tools/workshop.py. All of them are drawn in a few
//   batches, and a new section rebuilds the batches. Each section keeps its own pick shape.
// - The server slows whoever crosses. TerrainTravelFraction uses the same pace, so that the
//   player's own steps don't run ahead of the server's.
#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LineBatchComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"

using namespace OpenLegend;

namespace
{
// East, west, south, north.
const FIntPoint Ways[] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
constexpr double JoinMetres = .6, HalfThickness = .2;

template <typename SectionType>
TStaticArray<bool, 4> WallArms(const TMap<FIntPoint, SectionType>& Sections, const FIntPoint& Square, double Y,
    TStaticArray<bool, 4>* OutJoined = nullptr)
{
    TStaticArray<bool, 4> Arms;
    int32 Count = 0;
    for (int32 I = 0; I < 4; ++I)
    {
        const auto* Beside = Sections.Find(Square + Ways[I]);
        Arms[I] = Beside && FMath::Abs(Beside->Y - Y) <= JoinMetres;
        Count += Arms[I];
    }
    if (OutJoined) *OutJoined = Arms;
    // The end of a line runs straight on. One that stands alone runs east and west.
    if (Count < 2)
    {
        const int32 First = Count == 0 || Arms[0] || Arms[1] ? 0 : 2;
        Arms[First] = Arms[First + 1] = true;
    }
    return Arms;
}

FIntPoint SquareAt(const FVector& Foot)
{
    return FIntPoint(int32(std::round(Foot.X)), int32(std::round(Foot.Z)));
}
}

void AOpenLegendScene::UpdateWalls()
{
    TMap<FIntPoint, FWallSection> Next;
    for (const auto& Pair : Contacts)
    {
        FVector Foot;
        double Pace;
        const auto& Row = Pair.Value.Projection;
        if (!Number(Row, TEXT("crossingPace"), Pace) || !Point(Object(Row, TEXT("position")), Foot)) continue;
        const FString Appearance = String(Row, TEXT("appearance"));
        Next.Add(SquareAt(Foot), {Appearance, Foot.Y, Pair.Value.Height, Pace});
        // The batches draw the stones. The plain body stays for the pointer, and is what people
        // see in a build without art.
        if (auto* Body = Pair.Value.Mesh.Get())
        {
            const bool bPlain = !HasWallModel(Appearance);
            Body->SetVisibility(bPlain);
            Body->SetCastShadow(bPlain);
        }
    }
    if (Next.OrderIndependentCompareEqual(Walls) && bWallsUseArt == bUseArt) return;
    Walls = MoveTemp(Next);
    bWallsUseArt = bUseArt;
    DrawWalls();
}

bool AOpenLegendScene::HasWallModel(const FString& Appearance) const
{
    return bUseArt && Models.Contains(Appearance + TEXT("#half0"));
}

void AOpenLegendScene::DrawWalls()
{
    for (const auto& Part : WallParts)
        if (Part.IsValid()) Part->DestroyComponent();
    WallParts.Reset();

    TMap<FString, TArray<FTransform>> Batches;
    constexpr int32 Halves = 3;
    for (const auto& Pair : Walls)
    {
        const auto& Section = Pair.Value;
        if (!HasWallModel(Section.Appearance)) continue;
        const auto Arms = WallArms(Walls, Pair.Key, Section.Y);
        for (int32 I = 0; I < 4; ++I)
        {
            if (!Arms[I]) continue;
            // The same square always gets the same stones.
            const int32 Half = (((Pair.Key.X * 7 + Pair.Key.Y * 13 + I * 5) % Halves) + Halves) % Halves;
            const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(double(-Ways[I].X), double(Ways[I].Y)));
            Batches.FindOrAdd(FString::Printf(TEXT("%s#half%d"), *Section.Appearance, Half))
                .Emplace(FRotator(0, Yaw, 0), ToScene(FVector(Pair.Key.X, Section.Y, Pair.Key.Y)));
        }
    }
    for (const auto& Batch : Batches)
    {
        const auto* Model = Models.Find(Batch.Key);
        FString Path = Model ? Model->Assets : FString();
        if (!Path.RemoveFromStart(TEXT("static|"))) continue;
        auto* Mesh = LoadObject<UStaticMesh>(nullptr, *Path);
        if (!Mesh) continue;
        auto* Part = NewObject<UInstancedStaticMeshComponent>(this);
        Part->SetupAttachment(GetRootComponent());
        Part->SetStaticMesh(Mesh);
        Part->SetCanEverAffectNavigation(false);
        Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Part->AddInstances(Batch.Value, false, false, false);
        Part->RegisterComponent();
        WallParts.Add(Part);
    }
}

double AOpenLegendScene::WallPace(int32 X, int32 Z) const
{
    const auto* Section = Walls.Find(FIntPoint(X, Z));
    return Section ? Section->Pace : 1.;
}

// Someone who crosses goes up over the stones. Only the drawing rises: the server keeps their
// feet on the ground.
double AOpenLegendScene::WallLift(const FVector& Foot) const
{
    if (Walls.IsEmpty()) return 0.;
    constexpr double Foothold = .5;
    const FIntPoint Middle = SquareAt(Foot);
    const FVector2D At(Foot.X, Foot.Z);
    double Lift = 0.;
    for (int32 X = -1; X <= 1; ++X)
    for (int32 Z = -1; Z <= 1; ++Z)
    {
        const FIntPoint Square = Middle + FIntPoint(X, Z);
        const auto* Section = Walls.Find(Square);
        if (!Section || FMath::Abs(Section->Y - Foot.Y) > 1.) continue;
        const FVector2D Center(Square);
        const auto Arms = WallArms(Walls, Square, Section->Y);
        for (int32 I = 0; I < 4; ++I)
        {
            if (!Arms[I]) continue;
            const double Away = FVector2D::Distance(At,
                FMath::ClosestPointOnSegment2D(At, Center, Center + FVector2D(Ways[I]) * .5));
            Lift = FMath::Max(Lift, Section->Height * (1. - FMath::SmoothStep(HalfThickness, Foothold, Away)));
        }
    }
    return Lift;
}

TOptional<FVector> AOpenLegendScene::WallGround(const FIntPoint& Square, double NearY, FString& OutSupport) const
{
    FVector Best;
    const FSurface* Floor = nullptr;
    for (const auto& Surface : Surfaces)
    {
        FVector At(Square.X, 0., Square.Y);
        if (!Surface.Contains(At) || !IsWalkable(Surface, At)) continue;
        At.Y = Surface.HeightAt(At);
        if (Floor && FMath::Abs(At.Y - NearY) >= FMath::Abs(Best.Y - NearY)) continue;
        Floor = &Surface;
        Best = At;
    }
    const int32 Cell = Square.X * MapHeight + Square.Y;
    if (!Floor || (Floor->bTerrain && WadingCells.IsValidIndex(Cell) && WadingCells[Cell])) return {};
    OutSupport = Floor->Id;
    return Best;
}

void AOpenLegendScene::ShowWallPreview(const TArray<FWallMark>& Marks)
{
    ShowConstructionPreview(nullptr);
    if (Marks.IsEmpty()) return;
    ReadyConstructionPreview();
    auto& Lines = ConstructionPreview->BatchedLines;
    const auto Edge = [&](const FVector& A, const FVector& B, const FLinearColor& Color)
    {
        Lines.Emplace(ToScene(A), ToScene(B), Color, -1.f, 2.f, SDPG_World);
    };
    auto Together = Walls;
    for (const auto& Mark : Marks)
        if (Mark.bFits) Together.Add(SquareAt(Mark.Foot), {FString(), Mark.Foot.Y, Mark.Height, 1.});
    for (const auto& Mark : Marks)
    {
        const FVector& Foot = Mark.Foot;
        if (!Mark.bFits)
        {
            const FLinearColor Refused(FColor(240, 153, 128));
            Edge(Foot + FVector(-.3, .05, -.3), Foot + FVector(.3, .05, .3), Refused);
            Edge(Foot + FVector(-.3, .05, .3), Foot + FVector(.3, .05, -.3), Refused);
            continue;
        }
        const FLinearColor Fits(FColor(201, 224, 161));
        const FVector Up(0, Mark.Height, 0);
        TStaticArray<bool, 4> Joined;
        const auto Arms = WallArms(Together, SquareAt(Foot), Foot.Y, &Joined);
        for (int32 I = 0; I < 4; ++I)
        {
            if (!Arms[I]) continue;
            const FVector Out(Ways[I].X * .5, 0, Ways[I].Y * .5);
            const FVector Side(Ways[I].Y * HalfThickness, 0, Ways[I].X * HalfThickness);
            for (const double Sign : {-1., 1.})
            {
                const FVector Start = Foot + Side * Sign, End = Start + Out;
                Edge(Start, End, Fits);
                Edge(Start + Up, End + Up, Fits);
                if (!Joined[I]) Edge(End, End + Up, Fits);
            }
            if (Joined[I]) continue;
            Edge(Foot + Out - Side, Foot + Out + Side, Fits);
            Edge(Foot + Out - Side + Up, Foot + Out + Side + Up, Fits);
        }
    }
    ConstructionPreview->UpdateBounds();
    ConstructionPreview->MarkRenderStateDirty();
}
