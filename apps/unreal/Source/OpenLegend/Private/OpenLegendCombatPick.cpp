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
    const bool bMatchedFit = Source && Model && !Model->FitDigest.IsEmpty()
        && SameWireText(String(Source, TEXT("fitSha256")), Model->FitDigest);
    const bool bSameBody = Contact.Projection
        && SameWireText(String(Row, TEXT("bodyReference")), String(Contact.Projection, TEXT("bodyReference")));
    if (bMatchedFit && Contact.CombatPose && bSameBody
        && Source == Object(Contact.Projection, TEXT("combatPose"))) return;
    const auto PreviousAt = bSameBody ? DisplayedCombatTime(Contact) : TOptional<double>();
    Contact.CombatPose.Reset();
    FittedContacts.Remove(Id);
    if (!bMatchedFit || String(Row, TEXT("bodyReference")).IsEmpty()) return;

    FContact::FCombatPose Pose;
    Pose.Reference = String(Source, TEXT("reference"));
    if (Pose.Reference.IsEmpty() || !Number(Source, TEXT("from"), Pose.From)
        || !Number(Source, TEXT("until"), Pose.Until) || Pose.Until < Pose.From) return;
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
        if (const auto End = Object(Shape, TEXT("endCenter")); End && !Point(End, Sphere.EndCenter)) return;
        Pose.Reach = FMath::Max(Pose.Reach, FMath::Max(Sphere.Center.Size(), Sphere.EndCenter.Size()) + Sphere.Radius);
    }
    if (!Binding->Loaded.IsValid())
    {
        auto* Clip = LoadObject<UAnimSequenceBase>(nullptr, *Binding->Asset);
        if (!Clip) return;
        LoadedClips.AddUnique(Clip);
        Binding->Loaded = Clip;
    }
    Pose.Animation = Binding->Loaded;
    Pose.At = FMath::Clamp(PreviousAt.Get(Pose.From), Pose.From, Pose.Until);
    Contact.CombatPose = MoveTemp(Pose);
    FittedContacts.Add(Id);
}

TOptional<double> AOpenLegendScene::DisplayedCombatTime(const FContact& Contact)
{
    if (!Contact.CombatPose || Contact.SnapshotStep || Contact.Art.bLying) return {};
    const auto& Pose = *Contact.CombatPose;
    // A proved root path has a single clock even while its on-screen motion
    // buffers. A stationary row may carry a newer pose on the same root.
    const double At = Contact.WitnessedPath ? Contact.WitnessedPath->At
        : Contact.bObservedMoving ? Contact.FootMeasuredAt.Get(Contact.SampleTime) : Pose.At;
    if (At < Pose.From || At > Pose.Until) return {};
    return At;
}

void AOpenLegendScene::ApplyCombatAnimation(FContact& Contact)
{
    auto& Art = Contact.Art;
    const auto At = DisplayedCombatTime(Contact);
    auto* Clip = At ? Cast<UAnimSequenceBase>(Contact.CombatPose->Animation.Get()) : nullptr;
    if (!Clip)
    {
        if (Art.FittedPhase)
        {
            Art.FittedPhase.Reset();
            Art.FittedClip.Reset();
            AnimateBody(Art, Art.bMoving, Art.bGaitHeld, true);
        }
        return;
    }
    const auto& Pose = *Contact.CombatPose;
    const double Alpha = Pose.From == Pose.Until ? 0.0 : (*At - Pose.From) / (Pose.Until - Pose.From);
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
    const bool bNewClip = Art.FittedClip.Get() != Clip;
    if (!bNewClip && Art.FittedPhase && *Art.FittedPhase == Phase) return;
    const double Normalized = Pose.bLooping ? Phase - FMath::FloorToDouble(Phase) : FMath::Clamp(Phase, 0.0, 1.0);
    bool bDriven = false;
    for (const auto& Part : Art.Parts)
    {
        if (auto* Mesh = Cast<USkeletalMeshComponent>(Part.Get()))
        {
            if (bNewClip) Mesh->PlayAnimation(Clip, Pose.bLooping);
            if (auto* Node = Mesh->GetSingleNodeInstance())
            {
                Node->SetPlaying(false);
                Node->SetPosition(static_cast<float>(Normalized * Clip->GetPlayLength()), false);
                Mesh->RefreshBoneTransforms();
                bDriven = true;
            }
        }
    }
    if (bDriven)
    {
        Art.FittedClip = Clip;
        Art.FittedPhase = Phase;
    }
}

TOptional<AOpenLegendScene::FCombatPick> AOpenLegendScene::PickFittedCombat(const FVector& Start,
    const FVector& Direction, double Range, FCollisionQueryParams& Cover) const
{
    TOptional<FCombatPick> Best;
    for (const FString& Id : FittedContacts)
    {
        const auto* Contact = Contacts.Find(Id);
        if (!Contact || !Contact->Art.FittedPhase || !Contact->Mesh.IsValid()) continue;
        const auto At = DisplayedCombatTime(*Contact);
        if (!At) continue;
        const auto& Pose = *Contact->CombatPose;
        Cover.AddIgnoredComponent(Contact->Mesh.Get());
        const double Limit = Best ? Best->Distance : Range;
        if (!SphereEntry(Start, Direction, Limit, ToScene(Contact->ShownFoot), Pose.Reach * 100.0)) continue;
        const double Alpha = Pose.From == Pose.Until ? 0.0 : (*At - Pose.From) / (Pose.Until - Pose.From);
        for (const auto& Shape : Pose.Shapes)
        {
            const FVector Center = ToScene(Contact->ShownFoot + FMath::Lerp(Shape.Center, Shape.EndCenter, Alpha));
            const auto Distance = SphereEntry(Start, Direction, Best ? Best->Distance : Range,
                Center, Shape.Radius * 100.0, true);
            if (!Distance || (Best && *Distance == Best->Distance
                && Id.Compare(Best->Contact, ESearchCase::CaseSensitive) >= 0)) continue;
            Best = FCombatPick{ToWorld(Start + Direction * *Distance), Id, Pose.Reference, *At, *Distance};
        }
    }
    return Best;
}

FVector AOpenLegendScene::DisplayedAttackOrigin() const
{
    return OwnBody ? ToWorld(OwnBody->GetComponentLocation()) : FVector::ZeroVector;
}
