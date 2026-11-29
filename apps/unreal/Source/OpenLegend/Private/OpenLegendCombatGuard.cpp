#include "OpenLegendScene.h"

#include "Animation/AnimSequenceBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/ConfigCacheIni.h"

using namespace OpenLegend;

void AOpenLegendScene::ReadGuardMounts(const TCHAR* Section)
{
    TArray<FString> Bindings;
    GConfig->GetArray(Section, TEXT("GuardMount"), Bindings, GGameIni);
    for (const auto& Binding : Bindings)
    {
        TArray<FString> Fields;
        Binding.ParseIntoArray(Fields, TEXT("|"));
        if (Fields.Num() != 11) continue;
        auto* Body = Models.Find(Fields[0]);
        const auto* Shield = Models.Find(Fields[1]);
        if (!Body || !Shield || !Shield->Assets.StartsWith(TEXT("static|"))) continue;

        const FVector Location(FCString::Atod(*Fields[3]), FCString::Atod(*Fields[4]), FCString::Atod(*Fields[5]));
        const FQuat Rotation(FCString::Atod(*Fields[6]), FCString::Atod(*Fields[7]),
            FCString::Atod(*Fields[8]), FCString::Atod(*Fields[9]));
        const double Scale = FCString::Atod(*Fields[10]);
        if (Location.ContainsNaN() || !Rotation.IsNormalized() || !FMath::IsFinite(Scale) || Scale <= 0) continue;
        if (auto* Mesh = LoadObject<UStaticMesh>(nullptr, *Shield->Assets.Mid(7)))
        {
            LoadedGuardMeshes.AddUnique(Mesh);
            Body->GuardMount = FInstalledModel::FGuardMount{Mesh, FName(*Fields[2]),
                FTransform(Rotation, Location, FVector(Scale))};
        }
    }
}

void AOpenLegendScene::RefreshGuardMount(FBodyArt& Art, bool bHeld)
{
    const auto* Mount = Art.Model && Art.Model->GuardMount ? &Art.Model->GuardMount.GetValue() : nullptr;
    if (!bHeld || !Mount || !Mount->Mesh.IsValid())
    {
        if (auto* Shield = Art.HeldGuard.Get()) Shield->DestroyComponent();
        Art.HeldGuard.Reset();
        return;
    }
    if (Art.HeldGuard.IsValid()) return;
    for (const auto& Part : Art.Parts)
    {
        auto* Rig = Cast<USkeletalMeshComponent>(Part.Get());
        if (!Rig || Rig->GetBoneIndex(Mount->Bone) == INDEX_NONE) continue;
        auto* Shield = NewObject<UStaticMeshComponent>(this);
        Shield->SetStaticMesh(Mount->Mesh.Get());
        Shield->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Shield->SetupAttachment(Rig, Mount->Bone);
        Shield->SetRelativeTransform(Mount->Transform);
        Shield->RegisterComponent();
        Art.HeldGuard = Shield;
        return;
    }
}

void AOpenLegendScene::UpdateOwnCombatAnimation(const FObject& Player)
{
    const auto Pose = Object(Player, TEXT("combatAnimation"));
    const auto* Model = OwnArt.Model;
    const auto* Binding = Pose && Model && SameWireText(String(Pose, TEXT("fitSha256")), Model->FitDigest)
        ? Model->FittedClips.Find(String(Pose, TEXT("clip"))) : nullptr;
    double Phase, Rate, At, Until;
    if (!Binding || !Number(Pose, TEXT("phase"), Phase) || !Number(Pose, TEXT("rate"), Rate) || Rate < 0
        || !Number(Pose, TEXT("at"), At) || !Number(Pose, TEXT("until"), Until) || Until < At)
    {
        OwnCombatAnimation.Reset();
        if (OwnArt.FittedPhase)
        {
            OwnArt.FittedPhase.Reset();
            OwnArt.FittedClip.Reset();
            AnimateBody(OwnArt, OwnArt.bMoving, OwnArt.bGaitHeld, true);
        }
        RefreshGuardMount(OwnArt, false);
        return;
    }
    if (!Binding->Loaded.IsValid())
    {
        auto* Clip = LoadObject<UAnimSequenceBase>(nullptr, *Binding->Asset);
        if (!Clip) return;
        LoadedClips.AddUnique(Clip);
        Binding->Loaded = Clip;
    }
    if (auto* Clip = Cast<UAnimSequenceBase>(Binding->Loaded.Get()))
    {
        OwnCombatAnimation = FOwnCombatAnimation{Clip, Phase, Rate, Until - At,
            FPlatformTime::Seconds(), Binding->bLooping};
        TickOwnCombatAnimation();
        RefreshGuardMount(OwnArt, Bool(Pose, TEXT("guard")));
    }
}

void AOpenLegendScene::TickOwnCombatAnimation()
{
    if (!OwnCombatAnimation) return;
    const auto& Pose = OwnCombatAnimation.GetValue();
    auto* Clip = Pose.Clip.Get();
    if (!Clip) return;
    const double Elapsed = bPictureAnimationPaused ? 0.0 : FMath::Clamp(
        (FPlatformTime::Seconds() - Pose.Received) * ContactClockRate, 0.0, Pose.Remaining);
    ApplyFittedAnimation(OwnArt, Clip, Pose.bLooping, Pose.Phase + Elapsed * Pose.Rate);
}
