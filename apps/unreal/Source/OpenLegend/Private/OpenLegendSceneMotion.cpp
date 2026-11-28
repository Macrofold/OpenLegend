#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"

using namespace OpenLegend;

namespace
{
constexpr double MaxContactPlaybackSeconds = .25;
// Keep the artwork about one sample plus one publication gap behind. The
// current mesh used for picking and clearance stays at the received position.
constexpr double WitnessPlaybackBufferSeconds = .125;
constexpr double MaxWitnessedSpanSeconds = .30;
constexpr int32 MaxWitnessedPoints = 16;
}

void AOpenLegendScene::PlaceContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, bool bContinuous)
{
    Body.bArtOnlyTurn = false;
    const double Step = Rate > 0 ? (Seconds - Body.SampleTime) / Rate : 0;
    // A standing contact can remain in sight for minutes without a new pose.
    // Ease its first ordinary step too. Across a long gap, snap corrections
    // larger than one body height instead of sliding through unseen ground.
    const bool bShortStep = FVector::DistSquared(Body.Foot, Foot) <= FMath::Square(Height);
    if (bContinuous && Step > 0 && (Step <= 0.6 || bShortStep))
    {
        Body.StartFoot = Body.ShownFoot;
        Body.StartYaw = Body.ShownYaw;
        Body.Duration = FMath::Min(Step, MaxContactPlaybackSeconds);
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

bool AOpenLegendScene::EvaluateWitnessedPath(TArrayView<const FContact::FPathPoint> Points, double At, FVector& Foot)
{
    if (At < Points[0].At || At > Points.Last().At) return false;
    for (int32 Index = 1; Index < Points.Num(); ++Index)
    {
        const auto& To = Points[Index];
        if (At > To.At) continue;
        const auto& From = Points[Index - 1];
        Foot = FMath::Lerp(From.Foot, To.Foot, (At - From.At) / (To.At - From.At));
        return true;
    }
    return false;
}

bool AOpenLegendScene::UpdateWitnessedPath(FContact& Body, const FVector& Foot, double Seconds, double Rate, double BaseRate,
    const TSharedPtr<FJsonValue>& WitnessedMotion)
{
    const auto Previous = Body.Projection ? Body.Projection->TryGetField(TEXT("witnessedMotion")) : nullptr;
    if (Body.WitnessedPath && Previous == WitnessedMotion && Body.Foot == Foot) return true;

    const auto& Rows = Array(Record(WitnessedMotion), TEXT("points"));
    if (Rows.Num() < 2 || Rows.Num() > MaxWitnessedPoints) return false;
    TArray<FContact::FPathPoint, TInlineAllocator<MaxWitnessedPoints>> Points;
    for (const auto& Value : Rows)
    {
        const auto Row = Record(Value);
        FContact::FPathPoint PointAt;
        if (!Number(Row, TEXT("at"), PointAt.At) || !Point(Row, PointAt.Foot)
            || (!Points.IsEmpty() && PointAt.At <= Points.Last().At)) return false;
        Points.Add(PointAt);
    }
    const auto& First = Points[0];
    const auto& Last = Points.Last();
    // Rust bounds the history in authored game time. Changing the playback
    // speed changes how long it takes to draw, not the permitted history.
    if (!Last.Foot.Equals(Foot, UE_DOUBLE_KINDA_SMALL_NUMBER) || Last.At > Seconds
        || Last.At - First.At > MaxWitnessedSpanSeconds * BaseRate) return false;

    // Match both time and position before replacing a path already on screen.
    // An update can omit intermediate snapshots while still covering the
    // entire interval. It can also begin after the last time we could draw.
    double StartAt = Last.At;
    bool bAnchored = false;
    bool bAlreadyPlaying = false;
    FVector AtPoint;
    if (Body.WitnessedPath && EvaluateWitnessedPath(Points, Body.WitnessedPath->At, AtPoint)
        && AtPoint.Equals(Body.ShownFoot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        StartAt = Body.WitnessedPath->At;
        bAnchored = true;
        bAlreadyPlaying = Body.WitnessedPath->HasTravel();
    }
    else if (Body.FootMeasuredAt && EvaluateWitnessedPath(Points, *Body.FootMeasuredAt, AtPoint)
        && AtPoint.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        StartAt = *Body.FootMeasuredAt;
        bAnchored = true;
    }
    else if ((!Body.FootMeasuredAt || *Body.FootMeasuredAt <= First.At)
        && First.Foot.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        StartAt = First.At;
        bAnchored = true;
    }
    else if (!Body.FootMeasuredAt)
    {
        // The first proof can arrive before there is a timed pose on screen.
        // Its latest matching knot is already authorized motion from that foot.
        for (int32 Index = Points.Num() - 2; Index > 0; --Index)
        {
            if (!Points[Index].Foot.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER)) continue;
            StartAt = Points[Index].At;
            bAnchored = true;
            break;
        }
    }
    if (!bAnchored || !EvaluateWitnessedPath(Points, StartAt, AtPoint)) return false;

    if (!Body.WitnessedPath) Body.WitnessedPath.Emplace();
    auto& Path = *Body.WitnessedPath;
    Path.Points.Reset();
    Path.Points.Append(Points.GetData(), Points.Num());
    Path.At = StartAt;
    Path.Rate = Rate;
    if (!bAlreadyPlaying)
        Path.DelaySeconds = FMath::Max(0.0, WitnessPlaybackBufferSeconds - (Last.At - StartAt) / Rate);
    Body.ShownFoot = AtPoint;
    return true;
}

void AOpenLegendScene::PlaceMeasuredContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, double BaseRate, bool bContinuous, bool bObservedMoving,
    const TSharedPtr<FJsonValue>& WitnessedMotion)
{
    const double Yaw = ToSceneYaw(Heading);
    if (!bContinuous || Body.Art.Parts.IsEmpty())
    {
        Body.bArtOnlyTurn = false;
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
    }
    if (!bContinuous || !WitnessedMotion || Body.Art.Parts.IsEmpty() || Rate <= 0
        || !UpdateWitnessedPath(Body, Foot, Seconds, Rate, BaseRate, WitnessedMotion))
    {
        Body.WitnessedPath.Reset();
        Body.ShownFoot = Foot;
        AnimateBody(Body.Art, bObservedMoving);
    }
    if (Body.bArtOnlyTurn || (Body.WitnessedPath && Body.WitnessedPath->HasTravel()))
    {
        MovingContacts.Add(Id);
        SetActorTickEnabled(true);
    }
    else MovingContacts.Remove(Id);
    PlaceBody(*Body.Mesh, Body.Art, Foot, Height, Yaw, Body.ShownYaw, Body.ShownFoot);
}

void AOpenLegendScene::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    for (auto It = MovingContacts.CreateIterator(); It; ++It)
    {
        auto& Body = Contacts.FindChecked(*It);
        if (Body.bArtOnlyTurn || Body.WitnessedPath)
        {
            if (Body.bArtOnlyTurn)
            {
                Body.Elapsed += DeltaSeconds;
                const double Fraction = FMath::Min(1.0, Body.Elapsed / Body.Duration);
                Body.ShownYaw = Body.StartYaw + Fraction * FMath::FindDeltaAngleDegrees(Body.StartYaw, ToSceneYaw(Body.Heading));
                Body.bArtOnlyTurn = Fraction < 1.0;
            }
            if (auto& Path = Body.WitnessedPath; Path && Path->HasTravel())
            {
                const double Wait = FMath::Min<double>(DeltaSeconds, Path->DelaySeconds);
                Path->DelaySeconds -= Wait;
                Path->At = FMath::Min(Path->Points.Last().At, Path->At + (DeltaSeconds - Wait) * Path->Rate);
                FVector Foot = Body.ShownFoot;
                EvaluateWitnessedPath(Path->Points, Path->At, Foot);
                AnimateBody(Body.Art, Path->HasTravel() && !Foot.Equals(Body.ShownFoot, UE_DOUBLE_KINDA_SMALL_NUMBER));
                Body.ShownFoot = Foot;
            }
            PlaceBodyArt(Body.Art, ToScene(Body.ShownFoot), Body.ShownYaw);
            if (!Body.bArtOnlyTurn && (!Body.WitnessedPath || !Body.WitnessedPath->HasTravel())) It.RemoveCurrent();
            continue;
        }
        Body.Elapsed += DeltaSeconds;
        const double Fraction = FMath::Min(1.0, Body.Elapsed / Body.Duration);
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
