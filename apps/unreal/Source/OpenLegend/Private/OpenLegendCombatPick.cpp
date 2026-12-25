#include "OpenLegendScene.h"
#include "OpenLegendCoordinates.h"

#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "CollisionQueryParams.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"

using namespace OpenLegend;

namespace
{
// Direction is unit length. Subtract the ray origin first so a far-away
// object does not inflate the numbers used to decide a tangent.
TOptional<double> SphereEntry(const FVector& Start, const FVector& Direction, double Range,
    const FVector& Center, double Radius, bool bRequireSurface = false)
{
    const FVector Offset = Center - Start;
    const double Along = FVector::DotProduct(Offset, Direction);
    const double PerpendicularSquared = (Offset - Direction * Along).SquaredLength();
    const double Clearance = FMath::Square(Radius) - PerpendicularSquared;
    if (Clearance < 0) return {};
    const double HalfChord = FMath::Sqrt(Clearance);
    const double Entry = Along - HalfChord;
    const double Exit = Along + HalfChord;
    const double Distance = bRequireSurface && Entry < 0 ? Exit : FMath::Max(0.0, Entry);
    if (Exit < 0 || Distance > Range) return {};
    return Distance;
}
}

void AOpenLegendScene::UpdateCombatPose(const FString& Id, FContact& Contact, const FObject& Row)
{
    const auto Source = Object(Row, TEXT("combatPose"));
    const auto* Model = Contact.Art.Model;
    const FString FitDigest = String(Source, TEXT("fitSha256"));
    const bool bMatchedFit = Source && Model && !FitDigest.IsEmpty() && SameWireText(FitDigest, Model->FitDigest);
    const bool bSameBody = Contact.Projection
        && SameWireText(String(Row, TEXT("bodyReference")), String(Contact.Projection, TEXT("bodyReference")));
    if (bMatchedFit && Contact.CombatPose && bSameBody
        && Source == Object(Contact.Projection, TEXT("combatPose"))) return;
    double PreviousAt = 0;
    const bool bHasPreviousAt = bSameBody && DisplayedCombatPose(Contact, PreviousAt);
    auto Old = MoveTemp(Contact.CombatPose);
    Contact.CombatPose.Reset();
    auto History = MoveTemp(Contact.PreviousCombatPose);
    Contact.PreviousCombatPose.Reset();
    FittedContacts.Remove(Id);
    if (!bMatchedFit || String(Row, TEXT("bodyReference")).IsEmpty()) return;

    FContact::FCombatPose Pose;
    Pose.FitDigest = FitDigest;
    Pose.Reference = String(Source, TEXT("reference"));
    if (Pose.Reference.IsEmpty() || !Number(Source, TEXT("from"), Pose.From)
        || !Number(Source, TEXT("until"), Pose.Until) || Pose.Until < Pose.From
        || !Point(Object(Source, TEXT("fromRoot")), Pose.FromRoot)
        || !Point(Object(Source, TEXT("untilRoot")), Pose.UntilRoot)) return;
    const auto Animation = Object(Source, TEXT("animation"));
    const auto* Binding = Model->FittedClips.Find(String(Animation, TEXT("clip")));
    if (!Binding || !Number(Animation, TEXT("fromPhase"), Pose.FromPhase)
        || !Number(Animation, TEXT("untilPhase"), Pose.UntilPhase) || Pose.UntilPhase < Pose.FromPhase) return;
    double FromHeading, UntilHeading;
    if (Number(Animation, TEXT("fromHeading"), FromHeading))
    {
        if (!Number(Animation, TEXT("untilHeading"), UntilHeading)) return;
        Pose.FromHeading = FromHeading;
        Pose.UntilHeading = UntilHeading;
    }
    Pose.bLooping = Binding->bLooping;
    Pose.bGuard = Bool(Source, TEXT("guard"));
    Pose.StrikeAttachment = String(Source, TEXT("strikeAttachment"));

    const auto& Rows = Array(Source, TEXT("shapes"));
    if (Rows.IsEmpty()) return;
    Pose.Shapes.Reserve(Rows.Num());
    for (const auto& Value : Rows)
    {
        const auto Shape = Record(Value);
        auto& Sphere = Pose.Shapes.AddDefaulted_GetRef();
        if (!Point(Object(Shape, TEXT("center")), Sphere.Center)
            || !Number(Shape, TEXT("radius"), Sphere.Radius) || Sphere.Radius <= 0) return;
        Sphere.EndCenter = Sphere.Center;
        if (Pose.From < Pose.Until && !Point(Object(Shape, TEXT("endCenter")), Sphere.EndCenter)) return;
        Pose.Reach = FMath::Max(Pose.Reach, FMath::Max(Sphere.Center.Size(), Sphere.EndCenter.Size()) + Sphere.Radius);
    }
    double PreviousKnot = Pose.From;
    for (const auto& Value : Array(Source, TEXT("shapeKnots")))
    {
        const auto KnotRow = Record(Value);
        auto& Knot = Pose.ShapeKnots.AddDefaulted_GetRef();
        if (!Number(KnotRow, TEXT("at"), Knot.At) || Knot.At <= PreviousKnot || Knot.At >= Pose.Until) return;
        PreviousKnot = Knot.At;
        const auto& Centers = Array(KnotRow, TEXT("centers"));
        if (Centers.Num() != Pose.Shapes.Num()) return;
        Knot.Centers.Reserve(Centers.Num());
        for (int32 Index = 0; Index < Centers.Num(); ++Index)
        {
            FVector Center;
            if (!Point(Record(Centers[Index]), Center)) return;
            Knot.Centers.Add(Center);
            Pose.Reach = FMath::Max(Pose.Reach, Center.Size() + Pose.Shapes[Index].Radius);
        }
    }
    if (!Binding->Loaded.IsValid())
    {
        auto* Clip = LoadObject<UAnimSequenceBase>(nullptr, *Binding->Asset);
        if (!Clip) return;
        LoadedClips.AddUnique(Clip);
        Binding->Loaded = Clip;
    }
    Pose.Animation = Binding->Loaded;
    Pose.At = bHasPreviousAt ? FMath::Clamp(PreviousAt, Pose.From, Pose.Until) : Pose.From;
    // A scene update can arrive while the displayed root is still consuming
    // a previously disclosed part of the same run. Keep at most that tail.
    if (bSameBody && Contact.WitnessedPath)
    {
        const double PathAt = Contact.WitnessedPath->At;
        const auto Needed = [&](const TOptional<FContact::FCombatPose>& Candidate)
        {
            return Candidate && Candidate->From < Candidate->Until && Candidate->Until >= PathAt
                && Candidate->From < Pose.From && SameWireText(Candidate->FitDigest, FitDigest);
        };
        if (Needed(Old) && (!Needed(History) || PathAt >= Old->From)) Contact.PreviousCombatPose = MoveTemp(Old);
        else if (Needed(History)) Contact.PreviousCombatPose = MoveTemp(History);
    }
    Contact.CombatPose = MoveTemp(Pose);
    FittedContacts.Add(Id);
}

const AOpenLegendScene::FContact::FCombatPose* AOpenLegendScene::DisplayedCombatPose(const FContact& Contact, double& At)
{
    if (!Contact.CombatPose || Contact.SnapshotStep || Contact.Art.bLying) return nullptr;
    const auto AtRoot = [&](const FContact::FCombatPose& Candidate)
    {
        if (At < Candidate.From || At > Candidate.Until) return false;
        const double Alpha = Candidate.From == Candidate.Until ? 0.0 : (At - Candidate.From) / (Candidate.Until - Candidate.From);
        return Contact.ShownFoot.Equals(FMath::Lerp(Candidate.FromRoot, Candidate.UntilRoot, Alpha), UE_DOUBLE_KINDA_SMALL_NUMBER);
    };
    At = Contact.WitnessedPath ? Contact.WitnessedPath->At
        : Contact.bObservedMoving ? Contact.FootMeasuredAt.Get(Contact.SampleTime) : Contact.CombatPose->At;
    if (AtRoot(*Contact.CombatPose)) return &*Contact.CombatPose;
    if (Contact.WitnessedPath && Contact.PreviousCombatPose && AtRoot(*Contact.PreviousCombatPose))
        return &*Contact.PreviousCombatPose;
    return nullptr;
}

void AOpenLegendScene::ApplyCombatAnimation(FContact& Contact)
{
    auto& Art = Contact.Art;
    double At;
    const auto* Selected = DisplayedCombatPose(Contact, At);
    auto* Clip = Selected ? Cast<UAnimSequenceBase>(Selected->Animation.Get()) : nullptr;
    if (!Clip)
    {
        RefreshCombatMounts(Art, false);
        if (Art.FittedPhase)
        {
            auto* OrdinaryClip = Art.bMoving ? Art.TravelClip() : Art.Idle.Get();
            const bool bSameClip = OrdinaryClip && OrdinaryClip == Art.FittedClip.Get();
            Art.FittedPhase.Reset();
            Art.FittedClip.Reset();
            if (bSameClip)
            {
                // The missing proof ends exact picking immediately. The
                // existing gait can keep playing from its displayed phase.
                for (const auto& Part : Art.Parts)
                    if (auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get()))
                        if (auto* Node = Mesh->GetSingleNodeInstance()) Node->SetPlaying(Art.PlaysFreely());
            }
            else AnimateBody(Art, Art.bMoving, Art.bGaitHeld, true);
        }
        return;
    }
    const auto& Pose = *Selected;
    const double Alpha = Pose.From == Pose.Until ? 0.0 : (At - Pose.From) / (Pose.Until - Pose.From);
    if (Pose.FromHeading && Pose.UntilHeading)
    {
        const double Start = ToSceneYaw(*Pose.FromHeading);
        const double Delta = FMath::FindDeltaAngleDegrees(Start, ToSceneYaw(*Pose.UntilHeading));
        const double Yaw = Start + Alpha * Delta;
        if (Contact.ShownYaw != Yaw)
        {
            Contact.ShownYaw = Yaw;
            Contact.bArtOnlyTurn = false;
            PlaceBodyArt(Art, ToScene(Contact.ShownFoot), Yaw);
        }
    }
    const double Phase = FMath::Lerp(Pose.FromPhase, Pose.UntilPhase, Alpha);
    ApplyFittedAnimation(Art, Clip, Pose.bLooping, Phase);
    RefreshCombatMounts(Art, Pose.bGuard, Pose.StrikeAttachment);
}

// A visible action can drive an unfitted rig. Never submit this pose for exact picking
// or advance it beyond the phase that the observer actually received.
void AOpenLegendScene::UpdateStrike(FBodyArt& Art, const FObject& Source)
{
    if (Art.bLying || !Art.Model || !Art.Model->FitDigest.IsEmpty()) return;
    const auto Action = Object(Source, TEXT("actionAnimation"));
    const FString Stage = String(Action, TEXT("phase"));
    double Progress;
    TOptional<double> Phase;
    if (Number(Action, TEXT("progress"), Progress))
    {
        // An unfitted strike resolves instantly between windup and recovery. Put
        // full extension at that boundary so its 40–60% sweep is still visible.
        if (Stage == TEXT("windup"))
            Phase = Progress < 0.9 ? 0.4 * Progress / 0.9 : 0.4 + (Progress - 0.9);
        else if (Stage == TEXT("recovery") && !Art.bMoving)
            Phase = Progress < 0.05 ? 0.5 + 2. * Progress : 0.6 + 0.4 * (Progress - 0.05) / 0.95;
    }
    if (Phase == Art.StrikePhase) return;
    const bool bStart = !Art.StrikePhase;
    Art.StrikePhase = Phase;
    if (!Phase)
    {
        AnimateBody(Art, Art.bMoving, Art.bGaitHeld, true);
        return;
    }
    SeekBodyClip(Art, Art.Strike.Get(), bStart, false, *Phase);
}

void AOpenLegendScene::ApplyFittedAnimation(FBodyArt& Art, UAnimSequenceBase* Clip, bool bLooping, double Phase)
{
    const bool bNewClip = Art.FittedClip.Get() != Clip;
    if (!bNewClip && Art.FittedPhase && *Art.FittedPhase == Phase) return;
    if (SeekBodyClip(Art, Clip, bNewClip, bLooping, Phase))
    {
        Art.FittedClip = Clip;
        Art.FittedPhase = Phase;
    }
}

bool AOpenLegendScene::SeekBodyClip(FBodyArt& Art, UAnimationAsset* Clip, bool bNewClip, bool bLooping, double Phase)
{
    const double Normalized = bLooping ? Phase - FMath::FloorToDouble(Phase) : FMath::Clamp(Phase, 0.0, 1.0);
    bool bDriven = false;
    for (const auto& Part : Art.Parts)
    {
        if (auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get()))
        {
            if (bNewClip) Mesh->PlayAnimation(Clip, bLooping);
            if (auto* Node = Mesh->GetSingleNodeInstance())
            {
                Node->SetPlaying(false);
                Node->SetPosition(static_cast<float>(Normalized * Clip->GetPlayLength()), false);
                Mesh->RefreshBoneTransforms();
                bDriven = true;
            }
        }
    }
    return bDriven;
}

TOptional<AOpenLegendScene::FCombatPick> AOpenLegendScene::PickFittedCombat(const FVector& Start,
    const FVector& Direction, double Range, FCollisionQueryParams& Cover) const
{
    TOptional<FCombatPick> Best;
    for (const FString& Id : FittedContacts)
    {
        const auto* Contact = Contacts.Find(Id);
        if (!Contact || !Contact->Art.FittedPhase || !Contact->Mesh.IsValid()) continue;
        double At;
        const auto* Selected = DisplayedCombatPose(*Contact, At);
        if (!Selected) continue;
        const auto& Pose = *Selected;
        Cover.AddIgnoredComponent(Contact->Mesh.Get());
        const double Limit = Best ? Best->Distance : Range;
        if (!SphereEntry(Start, Direction, Limit, ToScene(Contact->ShownFoot), Pose.Reach * 100.0)) continue;
        const FContact::FCombatPose::FShapeKnot* Lower = nullptr;
        const FContact::FCombatPose::FShapeKnot* Upper = nullptr;
        for (const auto& Knot : Pose.ShapeKnots)
        {
            if (At <= Knot.At) { Upper = &Knot; break; }
            Lower = &Knot;
        }
        const double From = Lower ? Lower->At : Pose.From;
        const double Until = Upper ? Upper->At : Pose.Until;
        const double Alpha = From == Until ? 0.0 : (At - From) / (Until - From);
        for (int32 Index = 0; Index < Pose.Shapes.Num(); ++Index)
        {
            const auto& Shape = Pose.Shapes[Index];
            const FVector& First = Lower ? Lower->Centers[Index] : Shape.Center;
            const FVector& Last = Upper ? Upper->Centers[Index] : Shape.EndCenter;
            const FVector Center = ToScene(Contact->ShownFoot + FMath::Lerp(First, Last, Alpha));
            const auto Distance = SphereEntry(Start, Direction, Best ? Best->Distance : Range,
                Center, Shape.Radius * 100.0, true);
            if (!Distance || (Best && *Distance == Best->Distance
                && Id.Compare(Best->Contact, ESearchCase::CaseSensitive) >= 0)) continue;
            Best = FCombatPick{ToWorld(Start + Direction * *Distance), Id, Pose.Reference, At, *Distance};
        }
    }
    return Best;
}

FVector AOpenLegendScene::DisplayedAttackOrigin() const
{
    return OwnBody ? ToWorld(OwnBody->GetComponentLocation()) : FVector::ZeroVector;
}
