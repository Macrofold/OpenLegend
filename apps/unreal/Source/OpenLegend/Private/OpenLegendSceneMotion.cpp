#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"

using namespace OpenLegend;

void AOpenLegendScene::PlaceContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, bool bContinuous)
{
    const double Step = Rate > 0 ? (Seconds - Body.SampleTime) / Rate : 0;
    // A standing contact can remain in sight for minutes without a new pose.
    // Ease its first ordinary step too. Across a long gap, snap corrections
    // larger than one body height instead of sliding through unseen ground.
    const bool bShortStep = FVector::DistSquared(Body.Foot, Foot) <= FMath::Square(Height);
    if (bContinuous && Step > 0 && (Step <= 0.6 || bShortStep))
    {
        Body.StartFoot = Body.ShownFoot;
        Body.StartYaw = Body.ShownYaw;
        Body.Duration = FMath::Min(Step, 0.25);
        // Keep the same walking clip across successive stream samples. Arrival
        // can be one frame later than the expected interval; do not restart the
        // first pose each time we finish interpolating a short segment.
        Body.ClipUntil = Step <= 0.6 ? Step + 1./30. : Body.Duration;
        Body.Elapsed = 0;
        AnimateBody(Body.Art, !Foot.Equals(Body.ShownFoot));
        MovingContacts.Add(Id);
        SetActorTickEnabled(true);
        return;
    }
    MovingContacts.Remove(Id);
    AnimateBody(Body.Art, false);
    Body.ShownFoot = Foot;
    Body.ShownYaw = ToSceneYaw(Heading);
    PlaceBody(*Body.Mesh, Body.Art, Foot, Height, Body.ShownYaw);
}

void AOpenLegendScene::PlaceMeasuredContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, bool bContinuous)
{
    const double Yaw = ToSceneYaw(Heading);
    if (!bContinuous || Body.Art.Parts.IsEmpty())
    {
        MovingContacts.Remove(Id);
        Body.ShownYaw = Yaw;
    }
    else if (Heading != Body.Heading)
    {
        // Ease only the artwork turning in place. The occupied and selectable
        // body uses the latest permitted position and heading immediately.
        Body.bArtOnlyTurn = true;
        Body.StartYaw = Body.ShownYaw;
        Body.Elapsed = 0;
        Body.Duration = Rate > 0 ? FMath::Clamp((Seconds - Body.SampleTime) / Rate, .08, .15) : .08;
        MovingContacts.Add(Id);
        SetActorTickEnabled(true);
    }
    Body.ShownFoot = Foot;
    PlaceBody(*Body.Mesh, Body.Art, Foot, Height, Yaw, Body.ShownYaw);
}

void AOpenLegendScene::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    for (auto It = MovingContacts.CreateIterator(); It; ++It)
    {
        auto& Body = Contacts.FindChecked(*It);
        Body.Elapsed += DeltaSeconds;
        const double Fraction = FMath::Min(1.0, Body.Elapsed / Body.Duration);
        if (Body.bArtOnlyTurn)
        {
            Body.ShownYaw = Body.StartYaw + Fraction * FMath::FindDeltaAngleDegrees(Body.StartYaw, ToSceneYaw(Body.Heading));
            PlaceBodyArt(Body.Art, ToScene(Body.Foot), Body.ShownYaw);
            if (Fraction >= 1.0) It.RemoveCurrent();
            continue;
        }
        if (Body.Elapsed-DeltaSeconds < Body.Duration)
        {
            Body.ShownFoot = FMath::Lerp(Body.StartFoot, Body.Foot, Fraction);
            Body.ShownYaw = Body.StartYaw + Fraction * FMath::FindDeltaAngleDegrees(Body.StartYaw, ToSceneYaw(Body.Heading));
            PlaceBody(*Body.Mesh, Body.Art, Body.ShownFoot, Body.Height, Body.ShownYaw);
        }
        if (Body.Elapsed >= Body.ClipUntil)
        {
            AnimateBody(Body.Art, false);
            It.RemoveCurrent();
        }
    }
    if (MovingContacts.IsEmpty()) SetActorTickEnabled(false);
}

void AOpenLegendScene::SetFireShadows(bool bCast)
{
    if (bFireShadows == bCast) return;
    bFireShadows = bCast;
    for (auto& Pair : FireLights) if (Pair.Value.IsValid()) Pair.Value->SetCastShadows(bCast);
}

void AOpenLegendScene::RefreshFireLights(const FVector& Viewer)
{
    LastLightViewer = Viewer;
    TArray<FString> Candidates;
    VisibleFires.GenerateKeyArray(Candidates);
    if (Candidates.Num() > 8)
    {
        // Keep an admitted emitter until another is a metre nearer. Losing
        // sight or extinguishing the fire removes it before this ranking.
        const auto Distance = [&](const FString& Id)
        { return FVector::Dist(VisibleFires.FindChecked(Id), Viewer) - (FireLights.Contains(Id) ? 1.0 : 0); };
        Candidates.Sort([&](const FString& A, const FString& B)
        {
            const double Left = Distance(A), Right = Distance(B);
            return Left == Right ? A < B : Left < Right;
        });
        Candidates.SetNum(8);
    }
    for (auto It = FireLights.CreateIterator(); It; ++It)
    {
        if (Candidates.Contains(It.Key())) continue;
        if (It.Value().IsValid()) It.Value()->DestroyComponent();
        It.RemoveCurrent();
    }
    for (const FString& Id : Candidates)
    {
        auto& Slot = FireLights.FindOrAdd(Id);
        if (!Slot.IsValid())
        {
            auto* Light = NewObject<UPointLightComponent>(this);
            Light->SetMobility(EComponentMobility::Movable);
            Light->SetupAttachment(GetRootComponent());
            // The original 8 m painted pool fades over its range. Inverse-square
            // light instead left a tiny, overexposed patch at the night hearth.
            Light->SetLightColor(FLinearColor(1.f, .37f, .09f));
            Light->SetUseInverseSquaredFalloff(false);
            Light->SetIntensityUnits(ELightUnits::Unitless);
            Light->SetLightFalloffExponent(4.f);
            Light->SetIntensity(2.3f);
            Light->SetAttenuationRadius(800.f);
            Light->SetSourceRadius(8.f);
            Light->SetCastShadows(bFireShadows);
            Light->RegisterComponent();
            Slot = Light;
        }
        Slot->SetWorldLocation(ToScene(VisibleFires.FindChecked(Id)) + FVector(0, 0, 80));
    }
}
