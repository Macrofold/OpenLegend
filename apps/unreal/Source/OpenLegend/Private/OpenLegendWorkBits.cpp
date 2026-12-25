// Every kind of piece is one instanced batch, so a hundred chips cost one draw. A batch keeps
// its instances and hides the unused ones: changing the count rebuilds the whole batch.
#include "OpenLegendWorkBits.h"

#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "OpenLegendWorkSounds.h"

namespace OpenLegend
{
namespace
{
    // Three trees landing together, or about twenty workers in sight. Past this the new
    // pieces are left out, and the sounds, marks and captions still tell what happened.
    constexpr int32 MaxPieces = 200;
    // See-through puffs over each other are the dear part, since each one shades every pixel
    // that it covers. A landing tree uses five.
    constexpr int32 MaxPuffs = 14;
    constexpr double Gravity = 981., PuffOpacity = .6;
}

void FWorkBits::Throw(AActor& Owner, UStaticMesh& Mesh, const FWorkPiece& Look, int32 Count, const FVector& From,
    const FVector& Out, double Spread, double Ground, bool bStill)
{
    auto& Batch = Batches.FindOrAdd(&Mesh);
    if (!Batch.Drawn.IsValid())
    {
        auto* Drawn = NewObject<UInstancedStaticMeshComponent>(&Owner);
        Drawn->SetStaticMesh(&Mesh);
        Drawn->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Drawn->SetCanEverAffectNavigation(false);
        Drawn->SetCastShadow(false);
        Drawn->SetupAttachment(Owner.GetRootComponent());
        Drawn->RegisterComponent();
        Batch.Drawn = Drawn;
    }
    const double Across = FMath::Max(1., Mesh.GetBoundingBox().GetSize().GetMax());
    for (int32 I = FMath::Min(Count, MaxPieces - Flying); I > 0; --I)
    {
        auto& Piece = Batch.Pieces.AddDefaulted_GetRef();
        const FVector Aside = FVector(FMath::FRandRange(-1., 1.), FMath::FRandRange(-1., 1.), 0.);
        Piece.At = From + Spread * FVector(Aside.X, Aside.Y, FMath::FRandRange(0., .5));
        Piece.Speed = 100. * Look.Speed * FMath::FRandRange(.45, 1.) * (Out + .7 * Aside + FVector(0, 0, FMath::FRandRange(.4, 1.3)));
        Piece.Turn = FRotator(FMath::FRandRange(0., 360.), FMath::FRandRange(0., 360.), FMath::FRandRange(0., 360.));
        Piece.Spin = FRotator(FMath::FRandRange(-500., 500.), FMath::FRandRange(-500., 500.), 0.) * (Look.bDrifts ? .3 : 1.);
        Piece.Size = 100. * FMath::FRandRange(Look.MinMetres, Look.MaxMetres) / Across;
        Piece.Age = 0;
        Piece.Seconds = Look.Seconds * FMath::FRandRange(.8, 1.2);
        Piece.Ground = Ground + 1.;
        Piece.bDrifts = Look.bDrifts;
        Piece.bResting = bStill;
        if (bStill)
        {
            const FVector Lies = Piece.At + .35 * Piece.Speed;
            Piece.At = FVector(Lies.X, Lies.Y, Piece.Ground);
        }
        ++Flying;
    }
    Draw(Batch);
}

void FWorkBits::Puff(AActor& Owner, UStaticMesh& Sphere, UMaterialInterface& Paint, const FVector& At,
    const FLinearColor& Tint, double Metres, double Seconds)
{
    auto* Free = Puffs.FindByPredicate([](const FPuff& Puff) { return Puff.Age >= Puff.Seconds; });
    if (!Free)
    {
        if (Puffs.Num() >= MaxPuffs) return;
        Free = &Puffs.AddDefaulted_GetRef();
    }
    if (!Free->Drawn.IsValid())
    {
        auto* Drawn = NewObject<UStaticMeshComponent>(&Owner);
        Drawn->SetStaticMesh(&Sphere);
        Free->Paint = UMaterialInstanceDynamic::Create(&Paint, Drawn);
        Drawn->SetMaterial(0, Free->Paint.Get());
        Drawn->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Drawn->SetCanEverAffectNavigation(false);
        Drawn->SetCastShadow(false);
        Drawn->SetupAttachment(Owner.GetRootComponent());
        Drawn->RegisterComponent();
        Free->Drawn = Drawn;
    }
    Free->At = At;
    Free->Speed = 100. * Metres * FVector(FMath::FRandRange(-.35, .35), FMath::FRandRange(-.35, .35), FMath::FRandRange(.2, .5));
    Free->Metres = Metres;
    Free->Age = 0;
    Free->Seconds = Seconds;
    if (auto* Colour = Free->Paint.Get())
    {
        Colour->SetVectorParameterValue(TEXT("Tint"), Tint);
        Colour->SetScalarParameterValue(TEXT("Fade"), 0.f);
        Colour->SetScalarParameterValue(TEXT("Seed"), FMath::FRandRange(0.f, 60.f));
    }
    Free->Drawn->SetVisibility(true);
    ++Puffing;
}

void FWorkBits::Tick(double Seconds)
{
    if (Seconds <= 0) return;
    for (auto& Pair : Batches)
    {
        auto& Batch = Pair.Value;
        if (Batch.Pieces.IsEmpty()) continue;
        for (auto& Piece : Batch.Pieces)
        {
            Piece.Age += Seconds;
            if (Piece.bResting) continue;
            Piece.Speed.Z -= Gravity * Seconds;
            if (Piece.bDrifts)
            {
                // Leaves soon reach the slow speed at which they flutter down.
                Piece.Speed.Z = FMath::Max(Piece.Speed.Z, -95.);
                const double Slower = FMath::Exp(-1.6 * Seconds);
                Piece.Speed.X *= Slower;
                Piece.Speed.Y *= Slower;
            }
            Piece.At += Piece.Speed * Seconds;
            Piece.Turn += Piece.Spin * Seconds;
            if (Piece.At.Z <= Piece.Ground)
            {
                Piece.At.Z = Piece.Ground;
                Piece.bResting = true;
            }
        }
        Flying -= Batch.Pieces.RemoveAllSwap([](const FPiece& Piece) { return Piece.Age >= Piece.Seconds; });
        Draw(Batch);
    }
    Puffing = 0;
    for (auto& Puff : Puffs)
    {
        if (Puff.Age >= Puff.Seconds) continue;
        Puff.Age += Seconds;
        auto* Drawn = Puff.Drawn.Get();
        auto* Paint = Puff.Paint.Get();
        if (!Drawn || !Paint || Puff.Age >= Puff.Seconds)
        {
            Puff.Age = Puff.Seconds;
            if (Drawn) Drawn->SetVisibility(false);
            continue;
        }
        ++Puffing;
        const double Share = Puff.Age / Puff.Seconds;
        // Bursts out, then hangs and thins.
        const double Grown = 1. - FMath::Square(1. - Share);
        const double Across = Puff.Metres * FMath::Lerp(.35, 1.6, Grown);
        Drawn->SetWorldLocation(Puff.At + Puff.Speed * Grown);
        Drawn->SetWorldScale3D(100. * FVector(Across, Across, .8 * Across) / Drawn->GetStaticMesh()->GetBoundingBox().GetSize());
        Paint->SetScalarParameterValue(TEXT("Fade"), float(PuffOpacity * FMath::Min(1., 8. * Share) * FMath::Square(1. - Share)));
    }
}

void FWorkBits::Draw(FBatch& Batch)
{
    auto* Drawn = Batch.Drawn.Get();
    if (!Drawn) return;
    TArray<FTransform> At;
    At.Reserve(FMath::Max(Batch.Pieces.Num(), Drawn->GetInstanceCount()));
    for (const auto& Piece : Batch.Pieces)
    {
        // Shrinks away at the end instead of blinking out.
        const double Shown = FMath::Clamp((Piece.Seconds - Piece.Age) / .35, 0., 1.);
        At.Emplace(Piece.Turn, Piece.At, FVector(Piece.Size * Shown));
    }
    const int32 Known = Drawn->GetInstanceCount();
    while (At.Num() < Known) At.Emplace(FRotator::ZeroRotator, At.IsEmpty() ? FVector::ZeroVector : At[0].GetLocation(), FVector::ZeroVector);
    if (Batch.Pieces.IsEmpty())
    {
        if (Known > 0) Drawn->ClearInstances();
        return;
    }
    if (Known > 0)
        Drawn->BatchUpdateInstancesTransforms(0, TArrayView<const FTransform>(At.GetData(), Known), true, true, true);
    if (At.Num() > Known)
        Drawn->AddInstances(TArray<FTransform>(At.GetData() + Known, At.Num() - Known), false, true);
}

void FWorkBits::Clear()
{
    for (auto& Pair : Batches)
        if (auto* Drawn = Pair.Value.Drawn.Get()) Drawn->DestroyComponent();
    for (auto& Puff : Puffs)
        if (auto* Drawn = Puff.Drawn.Get()) Drawn->DestroyComponent();
    Batches.Reset();
    Puffs.Reset();
    Flying = Puffing = 0;
}
}
