#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "Animation/AnimationAsset.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Materials/MaterialInstanceDynamic.h"

using namespace OpenLegend;

namespace
{
// Keep the artwork about one sample plus one publication gap behind. The
// bodies used for picking and clearance stay at the received position.
constexpr double WitnessPlaybackBufferSeconds = .125;
constexpr double MaxWitnessedSpanSeconds = 2.0;
constexpr double ContactTurnSeconds = .10;
constexpr double MaxSnapshotPlaybackSeconds = .25;
constexpr int32 MaxWitnessedPoints = 16;
constexpr int32 MaxPlaybackPoints = MaxWitnessedPoints * 2;

// Match the plume's position and phase in FireVolume.ush, including on a paused join.
void SetFirePulse(UPointLightComponent& Light, float Seconds)
{
    const FVector P = Light.GetComponentLocation();
    const float T = Seconds + float(.013 * P.X + .017 * P.Y);
    const float Pulse = .10f * FMath::Sin(7.3f*T) + .074f * FMath::Sin(12.81f*T + 1.2f)
        + .039f * FMath::Sin(24.7f*T);
    Light.SetIntensity(2.3f * (1.f + Pulse));
}
}

void AOpenLegendScene::PlaceSnapshotContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, bool bContinuous)
{
    Body.bArtOnlyTurn = false;
    Body.WitnessedPath.Reset();
    const double Step = Rate > 0 ? (Seconds - Body.SampleTime) / Rate : 0;
    const bool bShortStep = FVector::DistSquared(Body.Foot, Foot) <= FMath::Square(Height);
    if (bContinuous && Step > 0 && (Step <= .6 || bShortStep))
    {
        const double Duration = FMath::Min(Step, MaxSnapshotPlaybackSeconds);
        Body.SnapshotStep = FContact::FSnapshotStep {Body.ShownFoot, Body.ShownYaw, Duration,
            Step <= .6 ? Step + 1./30. : Duration};
        AnimateBody(Body.Art, !Foot.Equals(Body.ShownFoot));
        MovingContacts.Add(Id);
        SetActorTickEnabled(true);
        return;
    }
    Body.SnapshotStep.Reset();
    MovingContacts.Remove(Id);
    AnimateBody(Body.Art, false);
    Body.ShownFoot = Foot;
    Body.ShownYaw = ToSceneYaw(Heading);
    PlaceBody(*Body.Mesh, Body.Art, Foot, Height, Body.ShownYaw);
}

bool AOpenLegendScene::EvaluateWitnessedPath(TArrayView<const FContact::FPathPoint> Points, double At,
    FVector& Foot, TOptional<double>* TravelYaw)
{
    if (At < Points[0].At || At > Points.Last().At) return false;
    for (int32 Index = 1; Index < Points.Num(); ++Index)
    {
        const auto& To = Points[Index];
        if (At > To.At) continue;
        const auto& From = Points[Index - 1];
        Foot = FMath::Lerp(From.Foot, To.Foot, (At - From.At) / (To.At - From.At));
        if (TravelYaw)
        {
            const FVector Direction = To.Foot - From.Foot;
            if (!FVector2D(Direction.X, Direction.Z).IsNearlyZero())
                TravelYaw->Emplace(ToSceneYaw(FMath::Atan2(Direction.X, Direction.Z)));
        }
        return true;
    }
    return false;
}

bool AOpenLegendScene::UpdateWitnessedPath(FContact& Body, const FVector& Foot, double Seconds, double Rate,
    double BaseRate, const TSharedPtr<FJsonValue>& WitnessedMotion)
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
    // Rust bounds the history in authored game time. The selected playback
    // speed changes how long that history takes to draw.
    if (!Last.Foot.Equals(Foot, UE_DOUBLE_KINDA_SMALL_NUMBER) || Last.At > Seconds
        || Last.At - First.At > MaxWitnessedSpanSeconds * BaseRate + UE_DOUBLE_KINDA_SMALL_NUMBER) return false;

    double StartAt = Last.At;
    bool bAnchored = false;
    bool bContinuesPlayback = false;
    TArray<FContact::FPathPoint, TInlineAllocator<MaxPlaybackPoints>> Prefix;
    FVector AtPoint;
    if (const auto& Current = Body.WitnessedPath)
    {
        if (EvaluateWitnessedPath(Points, Current->At, AtPoint)
            && AtPoint.Equals(Body.ShownFoot, UE_DOUBLE_KINDA_SMALL_NUMBER))
        {
            StartAt = Current->At;
            bAnchored = bContinuesPlayback = true;
        }
        else if (Current->At < First.At && EvaluateWitnessedPath(Current->Points, First.At, AtPoint)
            && AtPoint.Equals(First.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
        {
            // The current on-screen point can predate the new proof. Join
            // only proved, contiguous pieces, keeping the unplayed portion.
            StartAt = Current->At;
            Prefix.Add({StartAt, Body.ShownFoot});
            for (const auto& PointAt : Current->Points)
                if (PointAt.At > StartAt && PointAt.At < First.At) Prefix.Add(PointAt);
            if (Prefix.Num() + Points.Num() > MaxPlaybackPoints) return false;
            AtPoint = Body.ShownFoot;
            bAnchored = bContinuesPlayback = true;
        }
        else if (Current->HasTravel()) return false;
    }
    if (!bAnchored && Body.FootMeasuredAt && EvaluateWitnessedPath(Points, *Body.FootMeasuredAt, AtPoint)
        && AtPoint.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        StartAt = *Body.FootMeasuredAt;
        bAnchored = true;
    }
    if (!bAnchored && (!Body.FootMeasuredAt || *Body.FootMeasuredAt <= First.At)
        && First.Foot.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER))
    {
        StartAt = First.At;
        AtPoint = First.Foot;
        bAnchored = true;
    }
    if (!bAnchored && !Body.FootMeasuredAt)
    {
        // The first proof can arrive before there is a timed pose on screen.
        for (int32 Index = Points.Num() - 2; Index > 0; --Index)
        {
            if (!Points[Index].Foot.Equals(Body.Foot, UE_DOUBLE_KINDA_SMALL_NUMBER)) continue;
            StartAt = Points[Index].At;
            AtPoint = Points[Index].Foot;
            bAnchored = true;
            break;
        }
    }
    if (!bAnchored) return false;

    if (!Body.WitnessedPath) Body.WitnessedPath.Emplace();
    auto& Path = *Body.WitnessedPath;
    Path.Points.Reset();
    Path.Points.Append(Prefix.GetData(), Prefix.Num());
    Path.Points.Append(Points.GetData(), Points.Num());
    Path.At = StartAt;
    Path.Rate = Rate;
    Path.BaseRate = BaseRate;
    if (!bContinuesPlayback)
        Path.DelaySeconds = FMath::Max(0.0, WitnessPlaybackBufferSeconds - (Last.At - StartAt) / Rate);
    Body.ShownFoot = AtPoint;
    return true;
}

void AOpenLegendScene::TurnBodyArt(FContact& Body, double Yaw)
{
    if (Body.bArtOnlyTurn && FMath::Abs(FMath::FindDeltaAngleDegrees(Body.TurnTarget, Yaw)) < .01) return;
    const double Delta = FMath::FindDeltaAngleDegrees(Body.ShownYaw, Yaw);
    if (FMath::Abs(Delta) < .01)
    {
        Body.ShownYaw = Yaw;
        Body.bArtOnlyTurn = false;
        return;
    }
    Body.TurnStart = Body.ShownYaw;
    Body.TurnTarget = Body.ShownYaw + Delta;
    Body.TurnElapsed = 0;
    Body.bArtOnlyTurn = true;
}

void AOpenLegendScene::PlaceMeasuredContact(FContact& Body, const FString& Id, const FVector& Foot,
    double Heading, double Height, double Seconds, double Rate, double BaseRate, bool bContinuous, bool bObservedMoving,
    bool bKeepsPath, const TSharedPtr<FJsonValue>& WitnessedMotion)
{
    const double Yaw = ToSceneYaw(Heading);
    const bool bHasArt = !Body.Art.Parts.IsEmpty() || Body.Art.Illustration.IsValid();
    Body.SnapshotStep.Reset();
    Body.bObservedMoving = bObservedMoving;
    if (!bContinuous || !bHasArt)
    {
        Body.bArtOnlyTurn = false;
        Body.ShownYaw = Yaw;
    }
    const bool bPlaysPath = bContinuous && bHasArt && Rate > 0
        && (bKeepsPath || (WitnessedMotion && UpdateWitnessedPath(Body, Foot, Seconds, Rate, BaseRate, WitnessedMotion)));
    if (!bPlaysPath)
    {
        // A missing proof with no matching endpoint does not authorize a
        // connection between the old and new positions.
        const bool bHoldGait = bContinuous && bObservedMoving && Body.Art.bMoving
            && (Body.WitnessedPath.IsSet() || Body.Art.bGaitHeld);
        Body.WitnessedPath.Reset();
        Body.ShownFoot = Foot;
        // A first sighting has no stride to hold. Wait for the first proved step.
        AnimateBody(Body.Art, bObservedMoving && (bHoldGait || !Body.Art.UsesGaits()), bHoldGait);
        if (bContinuous && bHasArt) TurnBodyArt(Body, Yaw);
    }
    else if (!Body.WitnessedPath->HasTravel())
    {
        if (!bObservedMoving) AnimateBody(Body.Art, false);
        TurnBodyArt(Body, Yaw);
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
        if (auto& Step = Body.SnapshotStep)
        {
            Step->Elapsed += DeltaSeconds;
            const double Fraction = FMath::Min(1.0, Step->Elapsed / Step->Duration);
            if (Step->Elapsed - DeltaSeconds < Step->Duration)
            {
                Body.ShownFoot = FMath::Lerp(Step->StartFoot, Body.Foot, Fraction);
                Body.ShownYaw = Step->StartYaw + Fraction * FMath::FindDeltaAngleDegrees(Step->StartYaw, ToSceneYaw(Body.Heading));
                PlaceBody(*Body.Mesh, Body.Art, Body.ShownFoot, Body.Height, Body.ShownYaw);
                if (Body.WalkBlocker.IsValid()) Weather->Stepped(ToScene(Body.ShownFoot), float(Body.Width * 50));
            }
            if (Step->Elapsed >= Step->ClipUntil)
            {
                AnimateBody(Body.Art, false);
                Step.Reset();
                if (!Body.CombatPose) It.RemoveCurrent();
            }
            continue;
        }
        bool bMoved = false;
        bool bHasTravel = false;
        if (auto& Path = Body.WitnessedPath)
        {
            const double PreviousAt = Path->At;
            const double Wait = FMath::Min<double>(DeltaSeconds, Path->DelaySeconds);
            Path->DelaySeconds -= Wait;
            Path->At = FMath::Min(Path->Points.Last().At, Path->At + (DeltaSeconds - Wait) * Path->Rate);
            bHasTravel = Path->HasTravel();
            FVector Foot = Body.ShownFoot;
            TOptional<double> TravelYaw;
            EvaluateWitnessedPath(Path->Points, Path->At, Foot, &TravelYaw);
            bMoved = !Foot.Equals(Body.ShownFoot, UE_DOUBLE_KINDA_SMALL_NUMBER);
            const FVector PreviousFoot = Body.ShownFoot;
            Body.ShownFoot = Foot;
            if (bMoved)
            {
                // Only displayed travel counts. Holds, corrections and lost sight cannot
                // advance a stride. A sprint stretches the bound at the rig's fastest cadence.
                auto& Art = Body.Art;
                if (Art.UsesGaits() && !Art.FittedPhase && !Art.StrikePhase && !Art.bLying)
                {
                    const double Distance = FVector::Distance(PreviousFoot, Foot);
                    const double Seconds = (Path->At - PreviousAt) / Path->BaseRate;
                    const auto* PreviousGait = Art.Gait;
                    for (const auto& Gait : Art.Model->Gaits)
                        if (Gait.Clip.IsValid() && Distance >= Gait.MinSpeed * Seconds) Art.Gait = &Gait;
                    AnimateBody(Art, true, false, PreviousGait != Art.Gait);
                    if (const auto* Gait = Art.Gait)
                    {
                        const double Advance = FMath::Min(Distance / Gait->StrideMetres, Seconds / Gait->FastestCycleSeconds);
                        Art.RunPhase = FMath::Fmod(Art.RunPhase + Advance, 1.);
                        const float Time = static_cast<float>(Art.RunPhase * Gait->Clip->GetPlayLength());
                        for (const auto& Part : Art.Parts)
                            if (auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get()))
                                if (auto* Node = Mesh->GetSingleNodeInstance())
                                    Node->SetPosition(Time, false);
                    }
                }
                else if (Art.Mutable)
                {
                    const double Distance = FVector::Distance(PreviousFoot, Foot);
                    const double Seconds = (Path->At - PreviousAt) / Path->BaseRate;
                    const double SpeedMps = Seconds > 1e-4 ? Distance / Seconds : 0.0;
                    const EMotionGait ContactGait = SpeedMps >= 3.2 ? EMotionGait::Run : EMotionGait::Walk;
                    AnimateBodyGait(Art, ContactGait);
                }
                else AnimateBody(Art, true);
                if (TravelYaw) TurnBodyArt(Body, *TravelYaw);
                // Only living people and animals have a walk blocker.
                if (Body.WalkBlocker.IsValid()) Weather->Stepped(ToScene(Foot), float(Body.Width * 50));
            }
            else if (Path->At > PreviousAt || !Body.bObservedMoving)
            {
                if (Body.Art.Mutable) AnimateBodyGait(Body.Art, EMotionGait::Idle);
                else AnimateBody(Body.Art, false);
                TurnBodyArt(Body, ToSceneYaw(Body.Heading));
            }
            else if (!bHasTravel && Body.Art.bMoving)
            {
                // The stream has not confirmed a stop. Hold the last gait
                // pose without starting the run loop over on the next leg.
                if (Body.Art.Mutable)
                    AnimateBodyGait(Body.Art, Body.Art.MutableGait == EMotionGait::Idle ? EMotionGait::Walk : Body.Art.MutableGait, true);
                else AnimateBody(Body.Art, true, true);
            }
        }
        if (Body.bArtOnlyTurn)
        {
            Body.TurnElapsed += DeltaSeconds;
            const double Fraction = FMath::Min(1.0, Body.TurnElapsed / ContactTurnSeconds);
            Body.ShownYaw = FMath::Lerp(Body.TurnStart, Body.TurnTarget, Fraction);
            Body.bArtOnlyTurn = Fraction < 1.0;
        }
        auto& Pose = Body.CombatPose;
        const bool bPlaysPose = Pose && !Body.WitnessedPath && !Body.bObservedMoving
            && !bPictureAnimationPaused && ContactClockRate > 0;
        if (bPlaysPose) Pose->At = FMath::Min(Pose->Until, Pose->At + DeltaSeconds * ContactClockRate);
        PlaceBodyArt(Body.Art, ToScene(Body.ShownFoot), Body.ShownYaw);
        ApplyCombatAnimation(Body);
        // Let the final moving frame keep its gait before processing a stop.
        if (!Body.bArtOnlyTurn && !bHasTravel && !bMoved && !(bPlaysPose && Pose->At < Pose->Until)) It.RemoveCurrent();
    }
    if (AnimateFire())
    {
        // One presentation clock for all plumes and at most eight local lights.
        FireSeconds += DeltaSeconds;
        if (FirePaint) FirePaint->SetScalarParameterValue(TEXT("FireSeconds"), FireSeconds);
        for (auto& Pair : FireLights)
            if (auto* Light = Pair.Value.Get()) SetFirePulse(*Light, FireSeconds);
    }
    else if (MovingContacts.IsEmpty()) SetActorTickEnabled(false);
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
            Light->SetLightColor(FLinearColor(1.f, .32f, .068f));
            Light->SetUseInverseSquaredFalloff(false);
            Light->SetIntensityUnits(ELightUnits::Unitless);
            Light->SetLightFalloffExponent(4.f);
            Light->SetAttenuationRadius(800.f);
            Light->SetSourceRadius(14.f);
            Light->SetCastShadows(bFireShadows);
            Light->RegisterComponent();
            Slot = Light;
        }
        Slot->SetWorldLocation(ToScene(VisibleFires.FindChecked(Id)) + FVector(0, 0, 48));
        SetFirePulse(*Slot.Get(), FireSeconds);
    }
    SetActorTickEnabled(!MovingContacts.IsEmpty() || AnimateFire());
}
