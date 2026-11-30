#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "Components/LineBatchComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"

using namespace OpenLegend;

void AOpenLegendScene::SetSoundBarrier(UPrimitiveComponent* Shape, const FString& Id, const FObject& Source)
{
    double Transmission;
    if (!Shape || !Number(Source,TEXT("acousticTransmission"),Transmission) || Transmission >= 1) return;
    Shape->SetCollisionResponseToChannel(ECC_GameTraceChannel3,ECR_Overlap);
    SoundBarriers.Add(Shape, {Id, Transmission});
}

void AOpenLegendScene::SetHearingGuide(bool bEnabled)
{
    bHearingGuide = bEnabled;
    DrawHearingGuide();
}

void AOpenLegendScene::CaptureHearing(const FObject& View, const FObject& Player)
{
    TOptional<FHearingGuide> Next;
    FHearingGuide Facts{};
    const auto Sense = Object(View,TEXT("hearing"));
    const int32* Support = SupportIds.Find(String(Player,TEXT("supportSurfaceId")));
    if (bHasGeometry && Support && Bool(Sense,TEXT("enabled"))
        && Point(Object(Player,TEXT("position")), Facts.Foot)
        && Number(Sense,TEXT("earHeight"),Facts.EarHeight)
        && Number(Sense,TEXT("referenceRadius"),Facts.Radii.X)
        && Number(Sense,TEXT("partialRadius"),Facts.Radii.Y)
        && Number(Sense,TEXT("detectionRadius"),Facts.Radii.Z))
    {
        Facts.Support = *Support;
        Next = Facts;
    }
    if (Next == Hearing) return;
    Hearing = Next;
    if (!bHearingGuide) return;
    if (!Next) DrawHearingGuide();
    else if (!GetWorldTimerManager().IsTimerActive(HearingRedraw))
        GetWorldTimerManager().SetTimer(HearingRedraw,this,&AOpenLegendScene::DrawHearingGuide,.12f,false);
}

void AOpenLegendScene::DrawHearingGuide()
{
    GetWorldTimerManager().ClearTimer(HearingRedraw);
    if (!bHearingGuide || !Hearing || !Surfaces.IsValidIndex(Hearing->Support))
    {
        if (HearingOutline) HearingOutline->Flush();
        return;
    }
    if (!HearingOutline)
    {
        HearingOutline = NewObject<ULineBatchComponent>(this);
        HearingOutline->SetupAttachment(GetRootComponent());
        HearingOutline->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        HearingOutline->RegisterComponent();
        HearingOutline->SetComponentTickEnabled(false);
    }
    const auto& Facts = *Hearing;
    const auto& Floor = Surfaces[Facts.Support];
    const FVector Ear = ToScene(Facts.Foot + FVector(0,Facts.EarHeight,0));
    // Trace each bearing once for all three speech bands. One multi-box wall
    // attenuates once. Only published structural geometry enters these queries.
    constexpr int32 Samples = 40;
    auto& Lines = HearingOutline->BatchedLines;
    Lines.Reset(Samples * 3);
    TArray<FHitResult> Hits;
    TSet<FString> Crossed;
    FVector First[3], Previous[3];
    for (int32 I = 0; I <= Samples; ++I)
    {
        const double Angle = double(I)*UE_DOUBLE_TWO_PI/Samples;
        const FVector2D Bearing(FMath::Cos(Angle),FMath::Sin(Angle));
        const double Limit = FMath::Min(Facts.Radii.GetMax(),Floor.DistanceToEdge(Facts.Foot,Bearing));
        FVector End = Facts.Foot + FVector(Bearing.X,0,Bearing.Y)*Limit;
        End.Y = Floor.HeightAt(End);
        const FVector Ray = End-Facts.Foot;
        const double Length = Ray.Length();
        FVector Ranges = Facts.Radii.ComponentMin(FVector(Length));
        if (I < Samples && Length > UE_SMALL_NUMBER)
        {
            GetWorld()->LineTraceMultiByChannel(Hits,Ear,Ear+ToScene(Ray),ECC_GameTraceChannel3);
            Crossed.Reset();
            double Transmission = 1;
            for (const auto& Hit : Hits)
            {
                const auto* Barrier = SoundBarriers.Find(Hit.GetComponent());
                if (!Barrier || Crossed.Contains(Barrier->Id)) continue;
                Crossed.Add(Barrier->Id);
                Transmission *= Barrier->Transmission;
                const double ThresholdScale = FMath::Sqrt(Transmission);
                const double Entry = Length*Hit.Time;
                for (int32 Band = 0; Band < 3; ++Band)
                    Ranges[Band] = FMath::Min(Ranges[Band],FMath::Max(Entry,Facts.Radii[Band]*ThresholdScale));
            }
        }
        for (int32 Band = 0; Band < 3; ++Band)
        {
            if (Facts.Radii[Band] <= 0) continue;
            const FVector P = I==Samples ? First[Band] : ToScene(Facts.Foot+Ray.GetSafeNormal()*Ranges[Band])+FVector(0,0,3.5);
            if (I == 0) First[Band] = P;
            else Lines.Emplace(Previous[Band],FMath::Lerp(Previous[Band],P,.72),FLinearColor(.91f,.71f,.35f),-1.f,1.5f,SDPG_World);
            Previous[Band] = P;
        }
    }
    HearingOutline->MarkRenderStateDirty();
}
