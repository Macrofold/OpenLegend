#include "OpenLegendScene.h"

#include "Animation/AnimSequenceBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Misc/ConfigCacheIni.h"

using namespace OpenLegend;

void AOpenLegendScene::ReadCombatMounts(const TCHAR* Section)
{
    TArray<FString> Bindings;
    GConfig->GetArray(Section, TEXT("CombatMount"), Bindings, GGameIni);
    for (const auto& Binding : Bindings)
    {
        TArray<FString> Fields;
        Binding.ParseIntoArray(Fields, TEXT("|"), false);
        if (Fields.Num() != 13) continue;
        auto* Body = Models.Find(Fields[0]);
        const auto* Asset = Models.Find(Fields[3]);
        if (!Body || !Asset || !Asset->Assets.StartsWith(TEXT("static|"))) continue;
        auto* Slot = Fields[1] == TEXT("guard") && Fields[2].IsEmpty() ? &Body->GuardMount
            : Fields[1] == TEXT("strike") && !Fields[2].IsEmpty() ? &Body->StrikeMount
            : Fields[1] == TEXT("worn") && !Fields[2].IsEmpty() ? &Body->WornMount : nullptr;
        if (!Slot) continue;

        const FVector Location(FCString::Atod(*Fields[5]), FCString::Atod(*Fields[6]), FCString::Atod(*Fields[7]));
        const FQuat Rotation(FCString::Atod(*Fields[8]), FCString::Atod(*Fields[9]),
            FCString::Atod(*Fields[10]), FCString::Atod(*Fields[11]));
        const double Scale = FCString::Atod(*Fields[12]);
        if (Location.ContainsNaN() || !Rotation.IsNormalized() || !FMath::IsFinite(Scale) || Scale <= 0) continue;
        if (auto* Mesh = LoadObject<UStaticMesh>(nullptr, *Asset->Assets.Mid(7)))
        {
            LoadedCombatMeshes.AddUnique(Mesh);
            *Slot = FInstalledModel::FAttachmentMount{Mesh, FName(*Fields[4]),
                FTransform(Rotation, Location, FVector(Scale)), MoveTemp(Fields[2])};
        }
    }
}

void AOpenLegendScene::RefreshCombatMounts(FBodyArt& Art, bool bGuard, const FString& StrikeAttachment)
{
    const auto* Guard = bGuard && Art.Model && Art.Model->GuardMount ? &*Art.Model->GuardMount : nullptr;
    const auto* Strike = Art.Model && Art.Model->StrikeMount
        && SameWireText(Art.Model->StrikeMount->Item, StrikeAttachment) ? &*Art.Model->StrikeMount : nullptr;
    RefreshCombatMount(Art, Guard, Art.HeldGuard);
    RefreshCombatMount(Art, Strike, Art.HeldStrike);
}

void AOpenLegendScene::RefreshWornMount(FBodyArt& Art, const FObject& Row)
{
    const auto* Worn = Art.Model && Art.Model->WornMount
        && SameWireText(Art.Model->WornMount->Item, String(Row, TEXT("wornAppearance")))
        ? &*Art.Model->WornMount : nullptr;
    RefreshCombatMount(Art, Worn, Art.WornAttachment, true);
}

void AOpenLegendScene::RefreshCombatMount(const FBodyArt& Art, const FInstalledModel::FAttachmentMount* Mount,
    TWeakObjectPtr<UStaticMeshComponent>& Held, bool bFittedUnits)
{
    if (!Mount || !Mount->Mesh.IsValid())
    {
        if (auto* Attachment = Held.Get()) Attachment->DestroyComponent();
        Held.Reset();
        return;
    }
    if (Held.IsValid()) return;
    for (const auto& Part : Art.Parts)
    {
        auto* Rig = Cast<USkeletalMeshComponent>(Part.Get());
        if (!Rig || Rig->GetBoneIndex(Mount->Bone) == INDEX_NONE) continue;
        FTransform Transform = Mount->Transform;
        if (bFittedUnits)
        {
            // Fitted offsets and radii include imported bone scale. Remove
            // that scale before attaching while keeping the body's scene scale.
            const FVector Scale = Rig->GetSocketTransform(Mount->Bone, RTS_Component).GetScale3D();
            constexpr double FitScaleTolerance = 1e-5; // Same uniform-scale check as the fit export.
            if (Scale.ContainsNaN() || Scale.X <= 0
                || !FMath::IsNearlyEqual(Scale.X, Scale.Y, FitScaleTolerance)
                || !FMath::IsNearlyEqual(Scale.X, Scale.Z, FitScaleTolerance))
                continue;
            Transform.SetTranslation(Transform.GetTranslation() / Scale.X);
            Transform.SetScale3D(Transform.GetScale3D() / Scale.X);
        }
        auto* Attachment = NewObject<UStaticMeshComponent>(this);
        Attachment->SetStaticMesh(Mount->Mesh.Get());
        Attachment->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Attachment->SetupAttachment(Rig, Mount->Bone);
        Attachment->SetRelativeTransform(Transform);
        Attachment->RegisterComponent();
        Held = Attachment;
        return;
    }
}

void AOpenLegendScene::UpdateOwnCombatAnimation(const FObject& Player)
{
    const auto Pose = Object(Player, TEXT("combatAnimation"));
    const auto* Model = OwnArt.Model;
    if (OwnCombatAnimation && OwnCombatAnimation->Source == Pose && OwnCombatAnimation->Model == Model) return;
    const auto* Binding = Pose && Model && SameWireText(String(Pose, TEXT("fitSha256")), Model->FitDigest)
        ? Model->FittedClips.Find(String(Pose, TEXT("clip"))) : nullptr;
    double Phase, Rate, At, Until;
    if (Binding && Number(Pose, TEXT("phase"), Phase) && Number(Pose, TEXT("rate"), Rate) && Rate >= 0
        && Number(Pose, TEXT("at"), At) && Number(Pose, TEXT("until"), Until) && Until >= At)
    {
        if (!Binding->Loaded.IsValid())
        {
            if (auto* Clip = LoadObject<UAnimSequenceBase>(nullptr, *Binding->Asset))
            {
                LoadedClips.AddUnique(Clip);
                Binding->Loaded = Clip;
            }
        }
        if (auto* Clip = Cast<UAnimSequenceBase>(Binding->Loaded.Get()))
        {
            OwnCombatAnimation = FOwnCombatAnimation{Pose, Model, Clip, Phase, Rate, Until - At,
                FPlatformTime::Seconds(), Binding->bLooping};
            TickOwnCombatAnimation();
            RefreshCombatMounts(OwnArt, Bool(Pose, TEXT("guard")), String(Pose, TEXT("strikeAttachment")));
            return;
        }
    }
    OwnCombatAnimation.Reset();
    if (OwnArt.FittedPhase)
    {
        OwnArt.FittedPhase.Reset();
        OwnArt.FittedClip.Reset();
        AnimateBody(OwnArt, OwnArt.bMoving, OwnArt.bGaitHeld, true);
    }
    RefreshCombatMounts(OwnArt, false);
}

void AOpenLegendScene::TickOwnCombatAnimation()
{
    if (!OwnCombatAnimation) return;
    auto& Pose = OwnCombatAnimation.GetValue();
    auto* Clip = Pose.Clip.Get();
    if (!Clip) return;
    const double Now = FPlatformTime::Seconds();
    const double Elapsed = bPictureAnimationPaused ? 0.0 : FMath::Clamp(
        (Now - Pose.LastTick) * ContactClockRate, 0.0, Pose.Remaining);
    Pose.LastTick = Now;
    Pose.Remaining -= Elapsed;
    Pose.Phase += Elapsed * Pose.Rate;
    ApplyFittedAnimation(OwnArt, Clip, Pose.bLooping, Pose.Phase);
}
