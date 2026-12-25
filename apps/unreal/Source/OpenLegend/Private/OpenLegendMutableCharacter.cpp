#include "OpenLegendMutableCharacter.h"
#include "OpenLegendSettings.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimSingleNodeInstance.h"
#include "ChaosClothAsset/ClothAsset.h"
#include "ChaosClothAsset/ClothComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
#include "GroomAsset.h"
#include "GroomBindingAsset.h"
#include "GroomComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "MuCO/CustomizableObject.h"
#include "MuCO/CustomizableObjectInstance.h"
#include "MuCO/CustomizableSkeletalComponent.h"
#include "PhysicsEngine/PhysicsAsset.h"

namespace OpenLegend
{
namespace
{
const TCHAR* AllWardrobeSlots[] = {
    TEXT("Wardrobe_Torso"),
    TEXT("Wardrobe_Vest"),
    TEXT("Wardrobe_Legs"),
    TEXT("Wardrobe_Boots"),
    TEXT("Wardrobe_Cloak"),
    TEXT("Wardrobe_Head"),
    TEXT("Wardrobe_Hands"),
    TEXT("Wardrobe_Armor"),
    TEXT("Wardrobe_MailSkirt"),
};

bool HasSlotValue(const TMap<FString, FString>& Wardrobe, const TCHAR* Slot)
{
    const FString* Val = Wardrobe.Find(Slot);
    return Val && !Val->IsEmpty() && !Val->Equals(TEXT("None"), ESearchCase::IgnoreCase);
}

bool HasSlotOption(const TMap<FString, FString>& Wardrobe, const TCHAR* Slot, const TCHAR* Option)
{
    const FString* Val = Wardrobe.Find(Slot);
    return Val && Val->Equals(Option, ESearchCase::CaseSensitive);
}

void SafeSetFloat(UCustomizableObjectInstance& Inst, const FString& Name, float Value)
{
    if (Inst.ContainsFloatParameter(Name))
        Inst.SetFloatParameterSelectedOption(Name, Value);
}

void SafeSetColor(UCustomizableObjectInstance& Inst, const FString& Name, const FLinearColor& Value)
{
    if (Inst.ContainsColorParameter(Name))
        Inst.SetColorParameterSelectedOption(Name, Value);
}

void SafeSetEnum(UCustomizableObjectInstance& Inst, const FString& Name, const FString& Option)
{
    if (Inst.ContainsEnumParameter(Name))
        Inst.SetEnumParameterSelectedOption(Name, Option);
}

void LoadGroomSpec(const FMutableGroomSpec& Spec, FMutableCharacterAssets::FLoadedGroom& Out)
{
    Out = {};
    if (!Spec.AssetPath.IsEmpty())
        Out.Asset.Reset(LoadObject<UGroomAsset>(nullptr, *Spec.AssetPath));
    if (!Spec.BindingPath.IsEmpty())
        Out.Binding.Reset(LoadObject<UGroomBindingAsset>(nullptr, *Spec.BindingPath));
    if (!Spec.StrandsMaterialPath.IsEmpty())
        Out.StrandsMaterial.Reset(LoadObject<UMaterialInterface>(nullptr, *Spec.StrandsMaterialPath));
    if (!Spec.CardsMaterialPath.IsEmpty())
        Out.CardsMaterial.Reset(LoadObject<UMaterialInterface>(nullptr, *Spec.CardsMaterialPath));
}

UGroomComponent* SpawnGroomChild(
    AActor* Owner,
    USkeletalMeshComponent* HeadComp,
    const FMutableCharacterAssets::FLoadedGroom& Groom)
{
    auto* GroomAsset = Cast<UGroomAsset>(Groom.Asset.Get());
    if (!Owner || !HeadComp || !GroomAsset) return nullptr;
    auto* Comp = NewObject<UGroomComponent>(Owner);
    Comp->SetMobility(EComponentMobility::Movable);
    Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Comp->SetupAttachment(HeadComp);
    Comp->SetRelativeLocation(FVector::ZeroVector);
    Comp->SetRelativeRotation(FRotator::ZeroRotator);
    Comp->SetRelativeScale3D(FVector::OneVector);
    Comp->SetVisibility(false, false);
    Comp->SetHiddenInGame(true, false);
    Comp->SetGroomAsset(GroomAsset, Cast<UGroomBindingAsset>(Groom.Binding.Get()), false);
    Comp->RegisterComponent();
    return Comp;
}

void ConfigureGroomForTier(
    UGroomComponent* Comp,
    const FMutableCharacterAssets::FLoadedGroom& Groom,
    bool bVisible,
    bool bHighLumen)
{
    auto* GroomAsset = Cast<UGroomAsset>(Groom.Asset.Get());
    if (!Comp || !GroomAsset) return;
    const bool bHasCards = !GroomAsset->GetHairGroupsCards().IsEmpty();
    const bool bShouldShow = bVisible && (bHighLumen || bHasCards);
    if (!bShouldShow)
    {
        Comp->SetVisibility(false, false);
        Comp->SetHiddenInGame(true, false);
        return;
    }
    Comp->SetRelativeLocation(FVector::ZeroVector);
    Comp->SetVisibility(true, false);
    Comp->SetHiddenInGame(false, false);
    const int32 SlotCount = FMath::Max(3, Comp->GetNumMaterials());
    if (bHighLumen)
    {
        Comp->SetForcedLOD(0);
        Comp->SetUseCards(false);
        if (auto* Mat = Cast<UMaterialInterface>(Groom.StrandsMaterial.Get()))
            for (int32 Idx = 0; Idx < SlotCount; ++Idx)
                Comp->SetMaterial(Idx, Mat);
    }
    else
    {
        // Use high-detail LOD0 Hair Cards (`CardsMesh_Group0_LOD0`) instead of coarse LOD2 cards
        // so Economy-tier eyebrows and hair read smoothly with zero coarse card artifacts.
        Comp->SetForcedLOD(0);
        Comp->SetUseCards(true);
        auto* CardsMat = Cast<UMaterialInterface>(Groom.CardsMaterial.Get());
        if (auto* Mat = CardsMat ? CardsMat : Cast<UMaterialInterface>(Groom.StrandsMaterial.Get()))
            for (int32 Idx = 0; Idx < SlotCount; ++Idx)
                Comp->SetMaterial(Idx, Mat);
    }
}
}

bool FMutableWardrobeState::operator==(const FMutableWardrobeState& Other) const
{
    if (!FMath::IsNearlyEqual(MuscleMass, Other.MuscleMass, 1e-3f)
        || !FMath::IsNearlyEqual(Fullness, Other.Fullness, 1e-3f)
        || !FMath::IsNearlyEqual(StatureMetres, Other.StatureMetres, 1e-3f)
        || bShowHair != Other.bShowHair
        || !PrimaryDyeTint.Equals(Other.PrimaryDyeTint, 1e-3f)
        || !SecondaryTrimTint.Equals(Other.SecondaryTrimTint, 1e-3f)
        || !FMath::IsNearlyEqual(WearAmount, Other.WearAmount, 1e-3f)
        || !FMath::IsNearlyEqual(Wetness, Other.Wetness, 1e-3f)
        || !MelaninTint.Equals(Other.MelaninTint, 1e-3f)
        || !UndertoneTint.Equals(Other.UndertoneTint, 1e-3f)
        || !IrisTint.Equals(Other.IrisTint, 1e-3f))
        return false;
    if (Wardrobe.Num() != Other.Wardrobe.Num()) return false;
    for (const auto& Pair : Wardrobe)
    {
        const FString* OtherVal = Other.Wardrobe.Find(Pair.Key);
        if (!OtherVal || !Pair.Value.Equals(*OtherVal, ESearchCase::CaseSensitive)) return false;
    }
    return true;
}

bool FMutableCharacterAssets::EnsureLoaded(const FMutableCharacterRegistry& Registry)
{
    if (bAttemptedLoad) return IsReady();
    bAttemptedLoad = true;
    if (!Registry.IsConfigured()) return false;

    if (!Registry.CharacterObjectPath.IsEmpty())
        CharacterObject.Reset(LoadObject<UCustomizableObject>(nullptr, *Registry.CharacterObjectPath));
    if (!CharacterObject.IsValid() && !Registry.FallbackObjectPath.IsEmpty())
        CharacterObject.Reset(LoadObject<UCustomizableObject>(nullptr, *Registry.FallbackObjectPath));
    if (!CharacterObject.IsValid()) return false;

    if (!Registry.BodyDriverMeshPath.IsEmpty())
        BodyDriverMesh.Reset(LoadObject<USkeletalMesh>(nullptr, *Registry.BodyDriverMeshPath));
    if (!Registry.HeadDriverMeshPath.IsEmpty())
        HeadDriverMesh.Reset(LoadObject<USkeletalMesh>(nullptr, *Registry.HeadDriverMeshPath));

    auto LoadAnim = [](const FString& Path) -> UAnimSequenceBase*
    {
        return Path.IsEmpty() ? nullptr : LoadObject<UAnimSequenceBase>(nullptr, *Path);
    };
    BodyIdle.Reset(LoadAnim(Registry.IdleAnimPath));
    BodyWalk.Reset(LoadAnim(Registry.WalkAnimPath));
    BodyRun.Reset(LoadAnim(Registry.RunAnimPath));
    HeadIdle.Reset(LoadAnim(Registry.HeadIdleAnimPath));
    HeadWalk.Reset(LoadAnim(Registry.HeadWalkAnimPath));
    HeadRun.Reset(LoadAnim(Registry.HeadRunAnimPath));

    if (!Registry.HeadSyncAnimBPPath.IsEmpty())
        HeadSyncAnimBP.Reset(LoadClass<UAnimInstance>(nullptr, *Registry.HeadSyncAnimBPPath));
    if (!Registry.PlateRbanAnimBPPath.IsEmpty())
        PlateRbanAnimBP.Reset(LoadClass<UAnimInstance>(nullptr, *Registry.PlateRbanAnimBPPath));
    if (!Registry.PlateRbanPhysicsPath.IsEmpty())
        PlateRbanPhysics.Reset(LoadObject<UPhysicsAsset>(nullptr, *Registry.PlateRbanPhysicsPath));
    if (!Registry.BodyPhysicsPath.IsEmpty())
        BodyPhysics.Reset(LoadObject<UPhysicsAsset>(nullptr, *Registry.BodyPhysicsPath));
    if (!Registry.ClothCollisionPhysicsPath.IsEmpty())
        ClothCollisionPhysics.Reset(LoadObject<UPhysicsAsset>(nullptr, *Registry.ClothCollisionPhysicsPath));

    LoadGroomSpec(Registry.Eyebrows, Eyebrows);
    LoadGroomSpec(Registry.Eyelashes, Eyelashes);
    LoadGroomSpec(Registry.Hair, Hair);
    LoadGroomSpec(Registry.HairHatFlat, HairHatFlat);

    for (const auto& Pair : Registry.ChaosClothPairings)
    {
        if (auto* ClothAsset = LoadObject<UChaosClothAsset>(nullptr, *Pair.Value))
            ChaosClothAssets.Add(Pair.Key, TStrongObjectPtr<UObject>(ClothAsset));
    }
    UE_LOG(LogTemp, Display, TEXT("OpenLegendMutable: loaded CO=%s HeadSync=%s PlateRBAN=%s ChaosCloth=%d"),
        *GetNameSafe(CharacterObject.Get()),
        *GetNameSafe(HeadSyncAnimBP.Get()),
        *GetNameSafe(PlateRbanAnimBP.Get()),
        ChaosClothAssets.Num());
    return true;
}

UCustomizableObject* FMutableCharacterAssets::GetCharacterObject() const { return Cast<UCustomizableObject>(CharacterObject.Get()); }
USkeletalMesh* FMutableCharacterAssets::GetBodyDriverMesh() const { return Cast<USkeletalMesh>(BodyDriverMesh.Get()); }
USkeletalMesh* FMutableCharacterAssets::GetHeadDriverMesh() const { return Cast<USkeletalMesh>(HeadDriverMesh.Get()); }
UClass* FMutableCharacterAssets::GetHeadSyncAnimBP() const { return HeadSyncAnimBP.Get(); }
UClass* FMutableCharacterAssets::GetPlateRbanAnimBP() const { return PlateRbanAnimBP.Get(); }
UPhysicsAsset* FMutableCharacterAssets::GetPlateRbanPhysics() const { return Cast<UPhysicsAsset>(PlateRbanPhysics.Get()); }
UPhysicsAsset* FMutableCharacterAssets::GetBodyPhysics() const { return Cast<UPhysicsAsset>(BodyPhysics.Get()); }
UPhysicsAsset* FMutableCharacterAssets::GetClothCollisionPhysics() const { return Cast<UPhysicsAsset>(ClothCollisionPhysics.Get()); }

void FMutableCharacterAssets::Reset()
{
    bAttemptedLoad = false;
    CharacterObject.Reset();
    BodyDriverMesh.Reset();
    HeadDriverMesh.Reset();
    BodyIdle.Reset();
    BodyWalk.Reset();
    BodyRun.Reset();
    HeadIdle.Reset();
    HeadWalk.Reset();
    HeadRun.Reset();
    HeadSyncAnimBP.Reset();
    PlateRbanAnimBP.Reset();
    PlateRbanPhysics.Reset();
    BodyPhysics.Reset();
    ClothCollisionPhysics.Reset();
    Eyebrows = {};
    Eyelashes = {};
    Hair = {};
    HairHatFlat = {};
    ChaosClothAssets.Reset();
}

UAnimSequenceBase* FMutableCharacterAssets::GetBodyAnim(EMotionGait Gait) const
{
    if (Gait == EMotionGait::Run && BodyRun.IsValid()) return Cast<UAnimSequenceBase>(BodyRun.Get());
    if (Gait == EMotionGait::Walk && BodyWalk.IsValid()) return Cast<UAnimSequenceBase>(BodyWalk.Get());
    if (Gait != EMotionGait::Idle && BodyRun.IsValid()) return Cast<UAnimSequenceBase>(BodyRun.Get());
    return Cast<UAnimSequenceBase>(BodyIdle.Get());
}

UAnimSequenceBase* FMutableCharacterAssets::GetHeadAnim(EMotionGait Gait) const
{
    if (Gait == EMotionGait::Run && HeadRun.IsValid()) return Cast<UAnimSequenceBase>(HeadRun.Get());
    if (Gait == EMotionGait::Walk && HeadWalk.IsValid()) return Cast<UAnimSequenceBase>(HeadWalk.Get());
    if (Gait != EMotionGait::Idle && HeadRun.IsValid()) return Cast<UAnimSequenceBase>(HeadRun.Get());
    return Cast<UAnimSequenceBase>(HeadIdle.Get());
}

UChaosClothAsset* FMutableCharacterAssets::FindChaosCloth(const FString& SlotOptionKey) const
{
    if (const auto* Found = ChaosClothAssets.Find(SlotOptionKey)) return Cast<UChaosClothAsset>(Found->Get());
    return nullptr;
}

FMutableCharacterRuntime::~FMutableCharacterRuntime()
{
    Destroy();
}

void FMutableCharacterRuntime::Destroy()
{
    if (auto* Inst = Cast<UCustomizableObjectInstance>(Instance.Get()); Inst && UpdatedDelegateHandle.IsValid())
    {
        Inst->UpdatedNativeDelegate.Remove(UpdatedDelegateHandle);
        UpdatedDelegateHandle.Reset();
    }
    for (auto& Pair : ClothComps)
        if (Pair.Value.IsValid()) Pair.Value->DestroyComponent();
    ClothComps.Reset();
    if (EyebrowsComp.IsValid()) EyebrowsComp->DestroyComponent();
    if (EyelashesComp.IsValid()) EyelashesComp->DestroyComponent();
    if (HairComp.IsValid()) HairComp->DestroyComponent();
    if (HairHatFlatComp.IsValid()) HairHatFlatComp->DestroyComponent();
    EyebrowsComp.Reset();
    EyelashesComp.Reset();
    HairComp.Reset();
    HairHatFlatComp.Reset();
    if (BodyMutableComp.IsValid()) BodyMutableComp->DestroyComponent();
    if (HeadMutableComp.IsValid()) HeadMutableComp->DestroyComponent();
    BodyMutableComp.Reset();
    HeadMutableComp.Reset();
    if (HeadDriverComp.IsValid()) HeadDriverComp->DestroyComponent();
    if (BodyDriverComp.IsValid()) BodyDriverComp->DestroyComponent();
    HeadDriverComp.Reset();
    BodyDriverComp.Reset();
    if (HeadComp.IsValid()) HeadComp->DestroyComponent();
    if (BodyComp.IsValid()) BodyComp->DestroyComponent();
    HeadComp.Reset();
    BodyComp.Reset();
    Instance.Reset();
    Owner.Reset();
    CachedAssets = nullptr;
    PostUpdateCallback = {};
    bFirstUpdateDone = false;
    bUpdatePending = false;
    bPlateRbanActive = false;
}

bool FMutableCharacterRuntime::Initialize(
    AActor* OwnerActor,
    USceneComponent* RootParent,
    const FMutableCharacterRegistry& Registry,
    FMutableCharacterAssets& Assets,
    const FMutableWardrobeState& InitialState,
    TArray<TWeakObjectPtr<UMeshComponent>>& OutRegisteredParts,
    TFunction<void()> OnPostMeshUpdate)
{
    Destroy();
    if (!OwnerActor || !RootParent || !Assets.EnsureLoaded(Registry)) return false;

    auto* CO = Assets.GetCharacterObject();
    UCustomizableObjectInstance* NewInstance = CO ? CO->CreateInstance() : nullptr;
    if (!NewInstance) return false;

    Owner = OwnerActor;
    CachedAssets = &Assets;
    Instance.Reset(NewInstance);
    PostUpdateCallback = MoveTemp(OnPostMeshUpdate);

    // Body component owns the character's uniform stature scale from the soles.
    auto* BodySkel = NewObject<USkeletalMeshComponent>(OwnerActor);
    BodySkel->SetMobility(EComponentMobility::Movable);
    BodySkel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BodySkel->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    BodySkel->bCastCapsuleDirectShadow = false;
    BodySkel->bCastCapsuleIndirectShadow = false;
    BodySkel->SetBoundsScale(2.5f);
    BodySkel->SetupAttachment(RootParent);
    BodySkel->RegisterComponent();
    BodyComp = BodySkel;

    // Hidden full-topology body driver mesh (0 rasterized pixels) so ChaosCloth and Head CopyPoseFromMesh
    // ALWAYS see the complete unpruned 342-bone RefSkeleton (Mutable prunes unused bones such as head/neck
    // from BodyComp when no helmet is equipped). Inherits BodyComp's uniform stature scale strictly once.
    USkeletalMeshComponent* BodyDrv = nullptr;
    if (USkeletalMesh* BodyDriverAsset = Assets.GetBodyDriverMesh())
    {
        BodyDrv = NewObject<USkeletalMeshComponent>(OwnerActor);
        BodyDrv->SetMobility(EComponentMobility::Movable);
        BodyDrv->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        BodyDrv->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        BodyDrv->SetCastShadow(false);
        BodyDrv->SetRenderInMainPass(false);
        BodyDrv->SetRenderInDepthPass(false);
        BodyDrv->SetRenderCustomDepth(false);
        BodyDrv->SetBoundsScale(2.5f);
        BodyDrv->SetSkeletalMeshAsset(BodyDriverAsset);
        BodyDrv->SetupAttachment(BodySkel);
        BodyDrv->SetRelativeLocation(FVector::ZeroVector);
        BodyDrv->SetRelativeRotation(FRotator::ZeroRotator);
        BodyDrv->SetRelativeScale3D(FVector::OneVector);
        BodyDrv->RegisterComponent();
        BodyDriverComp = BodyDrv;
    }

    USkeletalMeshComponent* HeadParent = BodyDrv ? BodyDrv : BodySkel;

    // Head attaches to HeadParent at identity relative transform so uniform stature scale is applied
    // strictly once and ABP_HumanMale_HeadSync (CopyPoseFromMesh, bUseAttachedParent=true) locks neck/head
    // and collar vertices bit-for-bit to the body pose in every outfit and gait.
    auto* HeadSkel = NewObject<USkeletalMeshComponent>(OwnerActor);
    HeadSkel->SetMobility(EComponentMobility::Movable);
    HeadSkel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    HeadSkel->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    HeadSkel->bCastCapsuleDirectShadow = false;
    HeadSkel->bCastCapsuleIndirectShadow = false;
    HeadSkel->SetBoundsScale(2.5f);
    HeadSkel->SetupAttachment(HeadParent);
    HeadSkel->SetRelativeLocation(FVector::ZeroVector);
    HeadSkel->SetRelativeRotation(FRotator::ZeroRotator);
    HeadSkel->SetRelativeScale3D(FVector::OneVector);
    HeadSkel->AddTickPrerequisiteComponent(HeadParent);
    HeadSkel->RegisterComponent();
    HeadComp = HeadSkel;

    auto* BodyMut = NewObject<UCustomizableSkeletalComponent>(OwnerActor);
    BodyMut->SetComponentName(FName(TEXT("Body")));
    BodyMut->SetCustomizableObjectInstance(NewInstance);
    BodyMut->SetupAttachment(BodySkel);
    BodyMut->RegisterComponent();
    BodyMutableComp = BodyMut;

    auto* HeadMut = NewObject<UCustomizableSkeletalComponent>(OwnerActor);
    HeadMut->SetComponentName(FName(TEXT("Head")));
    HeadMut->SetCustomizableObjectInstance(NewInstance);
    HeadMut->SetupAttachment(HeadSkel);
    HeadMut->RegisterComponent();
    HeadMutableComp = HeadMut;

    USkeletalMeshComponent* GroomParent = HeadSkel;
    if (USkeletalMesh* HeadDriverAsset = Assets.GetHeadDriverMesh())
    {
        auto* HeadDrv = NewObject<USkeletalMeshComponent>(OwnerActor);
        HeadDrv->SetMobility(EComponentMobility::Movable);
        HeadDrv->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        HeadDrv->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
        HeadDrv->SetCastShadow(false);
        HeadDrv->SetRenderInMainPass(false);
        HeadDrv->SetRenderInDepthPass(false);
        HeadDrv->SetRenderCustomDepth(false);
        HeadDrv->SetBoundsScale(2.5f);
        HeadDrv->SetSkeletalMeshAsset(HeadDriverAsset);
        HeadDrv->SetupAttachment(HeadParent);
        HeadDrv->SetRelativeLocation(FVector::ZeroVector);
        HeadDrv->SetRelativeRotation(FRotator::ZeroRotator);
        HeadDrv->SetRelativeScale3D(FVector::OneVector);
        HeadDrv->AddTickPrerequisiteComponent(HeadParent);
        HeadDrv->RegisterComponent();
        HeadDriverComp = HeadDrv;
        GroomParent = HeadDrv;
    }

    EyebrowsComp = SpawnGroomChild(OwnerActor, GroomParent, Assets.GetEyebrows());
    EyelashesComp = SpawnGroomChild(OwnerActor, GroomParent, Assets.GetEyelashes());
    HairComp = SpawnGroomChild(OwnerActor, GroomParent, Assets.GetHair(false));
    if (Assets.GetHair(true).Asset.Get() != Assets.GetHair(false).Asset.Get())
        HairHatFlatComp = SpawnGroomChild(OwnerActor, GroomParent, Assets.GetHair(true));

    OutRegisteredParts.Add(BodySkel);
    OutRegisteredParts.Add(HeadSkel);
    if (EyebrowsComp.IsValid()) OutRegisteredParts.Add(EyebrowsComp.Get());
    if (EyelashesComp.IsValid()) OutRegisteredParts.Add(EyelashesComp.Get());
    if (HairComp.IsValid()) OutRegisteredParts.Add(HairComp.Get());
    if (HairHatFlatComp.IsValid()) OutRegisteredParts.Add(HairHatFlatComp.Get());

    UpdatedDelegateHandle = NewInstance->UpdatedNativeDelegate.AddRaw(
        this, &FMutableCharacterRuntime::HandleInstanceUpdated);

    UpdateState(Registry, Assets, InitialState, OutRegisteredParts, true);
    return true;
}

void FMutableCharacterRuntime::ApplyMorphParametersToInstance(
    UCustomizableObjectInstance& Inst,
    const FMutableWardrobeState& State,
    const TSet<FString>& ActiveChaosSlots) const
{
    const float M = FMath::Clamp(State.MuscleMass, 0.0f, 1.0f);
    const float F = FMath::Clamp(State.Fullness, 0.0f, 1.0f);

    // Piecewise-linear 3x3 bilinear basis around neutral (M=0.5, F=0.0).
    const float WM0 = FMath::Max(0.0f, 1.0f - 2.0f * M);
    const float WM50 = FMath::Max(0.0f, 1.0f - FMath::Abs(2.0f * M - 1.0f));
    const float WM100 = FMath::Max(0.0f, 2.0f * M - 1.0f);
    const float WF0 = FMath::Max(0.0f, 1.0f - 2.0f * F);
    const float WF50 = FMath::Max(0.0f, 1.0f - FMath::Abs(2.0f * F - 1.0f));
    const float WF100 = FMath::Max(0.0f, 2.0f * F - 1.0f);

    SafeSetFloat(Inst, TEXT("muscleMass"), M);
    SafeSetFloat(Inst, TEXT("fullness"), F);
    // Keep geometry morph stature at 0.0; uniform stature scale is applied once on BodyComp.
    SafeSetFloat(Inst, TEXT("stature"), 0.0f);

    SafeSetFloat(Inst, TEXT("BuildWeight_M000_F000"), WM0 * WF0);
    SafeSetFloat(Inst, TEXT("BuildWeight_M100_F000"), WM100 * WF0);
    SafeSetFloat(Inst, TEXT("BuildWeight_M000_F050"), WM0 * WF50);
    SafeSetFloat(Inst, TEXT("BuildWeight_M050_F050"), WM50 * WF50);
    SafeSetFloat(Inst, TEXT("BuildWeight_M100_F050"), WM100 * WF50);
    SafeSetFloat(Inst, TEXT("BuildWeight_M000_F100"), WM0 * WF100);
    SafeSetFloat(Inst, TEXT("BuildWeight_M050_F100"), WM50 * WF100);
    SafeSetFloat(Inst, TEXT("BuildWeight_M100_F100"), WM100 * WF100);

    SafeSetColor(Inst, TEXT("MelaninTint"), State.MelaninTint);
    SafeSetColor(Inst, TEXT("UndertoneTint"), State.UndertoneTint);
    SafeSetColor(Inst, TEXT("IrisTint"), State.IrisTint);

    SafeSetColor(Inst, TEXT("PrimaryDyeTint"), State.PrimaryDyeTint);
    SafeSetColor(Inst, TEXT("SecondaryTrimTint"), State.SecondaryTrimTint);
    SafeSetFloat(Inst, TEXT("WearAmount"), FMath::Clamp(State.WearAmount, 0.0f, 1.0f));
    SafeSetFloat(Inst, TEXT("Wetness"), FMath::Clamp(State.Wetness, 0.0f, 1.0f));

    const bool bHasTorso = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Torso"));
    const bool bHasVest = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Vest"));
    const bool bHasLegs = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Legs"));
    const bool bHasBoots = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Boots"));
    const bool bHasHands = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Hands"));
    const bool bHasHead = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Head"));
    const bool bHasArmor = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Armor"));
    const bool bHasCloak = HasSlotValue(State.Wardrobe, TEXT("Wardrobe_Cloak"));
    const bool bCuirass = HasSlotOption(State.Wardrobe, TEXT("Wardrobe_Torso"), TEXT("a01_Cuirass"));
    const bool bLegPlate = HasSlotOption(State.Wardrobe, TEXT("Wardrobe_Legs"), TEXT("p01_LegPlateSabatons"));

    // Body compression morphs fit under-skin cleanly beneath belts, cuirasses, boots, plate, and bracers.
    // Full Plate uses 1.0 compression matching ue5_fullplate_kit.py's authoring fit weights.
    const bool bPlateKit = bHasArmor || bLegPlate;
    SafeSetFloat(Inst, TEXT("compress_under_briefs"), bHasLegs ? 0.0f : 1.0f);
    SafeSetFloat(Inst, TEXT("compress_waist_belt"), bPlateKit ? 1.0f : ((bHasVest || bCuirass) ? 0.85f : (bHasTorso ? 0.45f : 0.0f)));
    SafeSetFloat(Inst, TEXT("compress_chest_corset"), bPlateKit ? 1.0f : (bCuirass ? 0.70f : (bHasVest ? 0.35f : 0.0f)));
    SafeSetFloat(Inst, TEXT("compress_calf_boot"), bPlateKit ? 1.0f : (bHasBoots ? 0.90f : 0.0f));
    SafeSetFloat(Inst, TEXT("compress_cuff_wrist"), bPlateKit ? 1.0f : (bHasHands ? 0.85f : 0.0f));
    SafeSetFloat(Inst, TEXT("compress_thigh_tuck"), bPlateKit ? 1.0f : ((bHasLegs && bHasBoots) ? 0.65f : 0.0f));

    // Garment-on-garment interaction morphs.
    SafeSetFloat(Inst, TEXT("tucked_in_boots"), (bHasLegs && bHasBoots) ? 1.0f : 0.0f);
    SafeSetFloat(Inst, TEXT("tucked_under_bracers"), (bHasTorso && bHasHands) ? 1.0f : 0.0f);
    SafeSetFloat(Inst, TEXT("tucked_under_plate"), (bHasTorso && bHasArmor) ? 1.0f : 0.0f);
    SafeSetFloat(Inst, TEXT("over_plate"), (bHasCloak && bHasArmor) ? 1.0f : 0.0f);
    SafeSetFloat(Inst, TEXT("hat_hair_flatten"), bHasHead ? 1.0f : 0.0f);

    for (const TCHAR* Slot : AllWardrobeSlots)
    {
        const FString SlotStr(Slot);
        if (ActiveChaosSlots.Contains(SlotStr))
        {
            // Companion UChaosClothComponent renders the live simulated cloth; keep the
            // Mutable skinned fallback unselected at close range to avoid double-layer Z-fighting.
            SafeSetEnum(Inst, SlotStr, TEXT("None"));
            continue;
        }
        const FString* Selected = State.Wardrobe.Find(SlotStr);
        const FString Value = (Selected && !Selected->IsEmpty()) ? *Selected : FString(TEXT("None"));
        SafeSetEnum(Inst, SlotStr, Value);
    }
}

void FMutableCharacterRuntime::UpdateState(
    const FMutableCharacterRegistry& Registry,
    FMutableCharacterAssets& Assets,
    const FMutableWardrobeState& DesiredState,
    TArray<TWeakObjectPtr<UMeshComponent>>& InOutRegisteredParts,
    bool bForceUpdate)
{
    auto* Inst = Cast<UCustomizableObjectInstance>(Instance.Get());
    if (!Inst) return;
    if (!bForceUpdate && AppliedState == DesiredState) return;

    AppliedState = DesiredState;
    ApplyStatureScale(Registry.ReferenceHeightCm, AppliedState.StatureMetres);

    // Use live ChaosCloth simulation on builds near neutral (M050, F000) where the cloth rest mesh
    // matches the torso silhouette; extreme morph builds seamlessly use CO_ModularWardrobe's
    // 9-build morph-fitted cloth mesh so broad chests/bellies never poke through unmorphed cloth.
    const bool bUseLiveChaosCloth =
        FMath::Abs(AppliedState.MuscleMass - 0.5f) <= 0.30f && AppliedState.Fullness <= 0.30f;

    TSet<FString> ActiveChaosSlots;
    if (bUseLiveChaosCloth)
    {
        for (const auto& Pair : AppliedState.Wardrobe)
        {
            if (Pair.Value.IsEmpty() || Pair.Value.Equals(TEXT("None"), ESearchCase::IgnoreCase)) continue;
            const FString Key = Pair.Key + TEXT(":") + Pair.Value;
            if (Assets.FindChaosCloth(Key) != nullptr)
                ActiveChaosSlots.Add(Pair.Key);
        }
    }

    ApplyMorphParametersToInstance(*Inst, AppliedState, ActiveChaosSlots);
    SyncDriverMorphs();
    SyncChaosCloth(Owner.Get(), Registry, Assets, InOutRegisteredParts);
    SyncGrooms(Assets, OpenLegendHighLumenTier());
    SyncPlateRban(Assets);

    bUpdatePending = true;
    Inst->UpdateSkeletalMeshAsync(false, true);
}

void FMutableCharacterRuntime::HandleInstanceUpdated(UCustomizableObjectInstance* UpdatedInstance)
{
    if (!UpdatedInstance || UpdatedInstance != Instance.Get() || !CachedAssets) return;
    bFirstUpdateDone = true;
    bUpdatePending = false;

    SyncPlateRban(*CachedAssets);
    SyncDriverMorphs();
    ApplyLocomotionClips(*CachedAssets, true);
    SyncGrooms(*CachedAssets, OpenLegendHighLumenTier());
    SyncClothMaterialParameters();

    // Calibrate LOD ScreenSize thresholds on Mutable's freshly generated Body & Head SkeletalMeshes
    // so close/medium/crowd hero views stay on crisp LOD0 while distant gameplay steps down to LOD1-LOD3.
    static constexpr float HeroLodScreenSizes[4] = { 1.0f, 0.16f, 0.08f, 0.035f };
    auto CalibrateGeneratedLods = [](USkeletalMeshComponent* Comp)
    {
        if (!Comp) return;
        if (USkeletalMesh* Mesh = Comp->GetSkeletalMeshAsset())
        {
            const int32 NumLods = Mesh->GetLODNum();
            bool bChanged = false;
            for (int32 LodIdx = 0; LodIdx < NumLods && LodIdx < 4; ++LodIdx)
            {
                if (FSkeletalMeshLODInfo* Info = Mesh->GetLODInfo(LodIdx))
                {
                    if (!FMath::IsNearlyEqual(Info->ScreenSize.Default, HeroLodScreenSizes[LodIdx], 1e-3f))
                    {
                        Info->ScreenSize.Default = HeroLodScreenSizes[LodIdx];
                        bChanged = true;
                    }
                }
            }
            if (bChanged) Comp->MarkRenderStateDirty();
        }
    };
    CalibrateGeneratedLods(BodyComp.Get());
    CalibrateGeneratedLods(HeadComp.Get());

    // Rebind active ChaosCloth components to the exact 342-bone BodyDriverComp after Mutable updates,
    // attaching lower-body collision capsules strictly to long cloaks so running legs sweep cloaks cleanly
    // while short mail skirts hang straight over the groin arch without capsule pushback.
    USkeletalMeshComponent* ClothLeader = BodyDriverComp.Get() ? BodyDriverComp.Get() : BodyComp.Get();
    UPhysicsAsset* ClothColPhys = CachedAssets->GetClothCollisionPhysics();
    if (ClothLeader && ClothLeader->GetSkeletalMeshAsset())
    {
        for (auto& Pair : ClothComps)
        {
            if (auto* Cloth = Pair.Value.Get(); Cloth && Cloth->GetVisibleFlag())
            {
                Cloth->SetLeaderPoseComponent(ClothLeader, true);
                Cloth->ResetCollisionSources();
                if (ClothColPhys && Pair.Key.Contains(TEXT("HoodedCloak")))
                    Cloth->AddCollisionSource(ClothLeader, ClothColPhys);
                Cloth->ForceNextUpdateTeleportAndReset();
            }
        }
    }

    if (PostUpdateCallback) PostUpdateCallback();
}

void FMutableCharacterRuntime::ApplyStatureScale(double ReferenceHeightCm, double TargetHeightMetres)
{
    auto* BodySkel = BodyComp.Get();
    if (!BodySkel || ReferenceHeightCm <= 1.0 || TargetHeightMetres <= 0.1) return;
    const double UniformScale = (TargetHeightMetres * 100.0) / ReferenceHeightCm;
    const FVector TargetScale(UniformScale);
    if (!BodySkel->GetComponentScale().Equals(TargetScale, 1e-4))
        BodySkel->SetWorldScale3D(TargetScale);
}

void FMutableCharacterRuntime::SetGait(
    EMotionGait Gait,
    bool bHoldGait,
    bool bForce,
    const FMutableCharacterAssets& Assets)
{
    if (!bForce && CurrentGait == Gait && bGaitHeld == bHoldGait) return;
    const bool bClipChanged = bForce || CurrentGait != Gait;
    if (bClipChanged) SavedAnimTime = -1.0f;
    CurrentGait = Gait;
    bGaitHeld = bHoldGait;
    ApplyLocomotionClips(Assets, bClipChanged);
}

void FMutableCharacterRuntime::SetAnimationPaused(bool bPaused)
{
    if (bAnimPaused == bPaused) return;
    bAnimPaused = bPaused;
    if (CachedAssets) ApplyLocomotionClips(*CachedAssets, false);
}

void FMutableCharacterRuntime::SetAnimationTime(float TimeSeconds)
{
    SavedAnimTime = TimeSeconds;
    auto SetPos = [TimeSeconds](USkeletalMeshComponent* Comp)
    {
        if (Comp && Comp->GetSkeletalMeshAsset() && Comp->GetAnimationMode() == EAnimationMode::AnimationSingleNode)
            Comp->SetPosition(TimeSeconds, false);
    };
    SetPos(BodyComp.Get());
    SetPos(BodyDriverComp.Get());
    SetPos(HeadComp.Get());
    SetPos(HeadDriverComp.Get());
}

void FMutableCharacterRuntime::SyncDriverMorphs() const
{
    const float M = FMath::Clamp(AppliedState.MuscleMass, 0.0f, 1.0f);
    const float F = FMath::Clamp(AppliedState.Fullness, 0.0f, 1.0f);
    const float WM0 = FMath::Max(0.0f, 1.0f - 2.0f * M);
    const float WM50 = FMath::Max(0.0f, 1.0f - FMath::Abs(2.0f * M - 1.0f));
    const float WM100 = FMath::Max(0.0f, 2.0f * M - 1.0f);
    const float WF0 = FMath::Max(0.0f, 1.0f - 2.0f * F);
    const float WF50 = FMath::Max(0.0f, 1.0f - FMath::Abs(2.0f * F - 1.0f));
    const float WF100 = FMath::Max(0.0f, 2.0f * F - 1.0f);

    auto ApplyGrid = [&](USkeletalMeshComponent* Comp, bool bIsHead)
    {
        if (!Comp || !Comp->GetSkeletalMeshAsset()) return;
        Comp->SetMorphTarget(FName(TEXT("M000_F000")), WM0 * WF0, false);
        Comp->SetMorphTarget(FName(TEXT("M100_F000")), WM100 * WF0, false);
        Comp->SetMorphTarget(FName(TEXT("M000_F050")), WM0 * WF50, false);
        Comp->SetMorphTarget(FName(TEXT("M050_F050")), WM50 * WF50, false);
        Comp->SetMorphTarget(FName(TEXT("M100_F050")), WM100 * WF50, false);
        Comp->SetMorphTarget(FName(TEXT("M000_F100")), WM0 * WF100, false);
        Comp->SetMorphTarget(FName(TEXT("M050_F100")), WM50 * WF100, false);
        Comp->SetMorphTarget(FName(TEXT("M100_F100")), WM100 * WF100, false);
        if (bIsHead)
        {
            const bool bHasHead = HasSlotValue(AppliedState.Wardrobe, TEXT("Wardrobe_Head"));
            Comp->SetMorphTarget(FName(TEXT("hat_hair_flatten")), bHasHead ? 1.0f : 0.0f, false);
        }
    };
    ApplyGrid(BodyDriverComp.Get(), false);
    ApplyGrid(HeadDriverComp.Get(), true);
}

void FMutableCharacterRuntime::ApplyLocomotionClips(const FMutableCharacterAssets& Assets, bool bForceRestart)
{
    auto* BodySkel = BodyComp.Get();
    auto* HeadSkel = HeadComp.Get();
    auto* BodyDrv = BodyDriverComp.Get();
    auto* HeadDrv = HeadDriverComp.Get();
    const bool bShouldPlay = !bGaitHeld && !bAnimPaused;
    float SyncTime = 0.0f;

    const float RestoredSavedTime = (bAnimPaused && SavedAnimTime >= 0.0f) ? SavedAnimTime : -1.0f;
    auto ApplyClip = [bForceRestart, bShouldPlay, RestoredSavedTime](USkeletalMeshComponent* Comp, UAnimSequenceBase* Clip, float* OutTime, const float* MatchTime)
    {
        if (!Comp || !Comp->GetSkeletalMeshAsset() || !Clip) return;
        const bool bSameClip = (Comp->GetAnimationMode() == EAnimationMode::AnimationSingleNode
            && Comp->AnimationData.AnimToPlay == Clip);
        float PreservedTime = RestoredSavedTime;
        if (PreservedTime < 0.0f && bSameClip)
        {
            if (auto* SingleBefore = Comp->GetSingleNodeInstance())
                PreservedTime = SingleBefore->GetCurrentTime();
        }
        if (bForceRestart || !bSameClip)
        {
            Comp->PlayAnimation(Clip, true);
            if (MatchTime)
                Comp->SetPosition(*MatchTime, false);
            else if (PreservedTime >= 0.0f)
                Comp->SetPosition(PreservedTime, false);
        }
        if (auto* Single = Comp->GetSingleNodeInstance())
        {
            Single->SetPlaying(bShouldPlay);
            if (OutTime) *OutTime = Single->GetCurrentTime();
        }
    };

    if (auto* BodyClip = Assets.GetBodyAnim(CurrentGait))
    {
        ApplyClip(BodySkel, BodyClip, &SyncTime, nullptr);
        ApplyClip(BodyDrv, BodyClip, nullptr, &SyncTime);
    }

    auto ApplyHead = [&](USkeletalMeshComponent* Comp)
    {
        if (!Comp || !Comp->GetSkeletalMeshAsset()) return;
        if (UClass* HeadSyncClass = Assets.GetHeadSyncAnimBP())
        {
            if (Comp->GetAnimationMode() != EAnimationMode::AnimationBlueprint
                || Comp->GetAnimClass() != HeadSyncClass)
            {
                Comp->SetAnimationMode(EAnimationMode::AnimationBlueprint);
                Comp->SetAnimInstanceClass(HeadSyncClass);
            }
        }
        else if (auto* HeadClip = Assets.GetHeadAnim(CurrentGait))
        {
            ApplyClip(Comp, HeadClip, nullptr, &SyncTime);
        }
    };
    ApplyHead(HeadSkel);
    ApplyHead(HeadDrv);
}

void FMutableCharacterRuntime::RefreshGraphicsTier(const FMutableCharacterAssets& Assets, bool bHighLumen)
{
    SyncGrooms(Assets, bHighLumen);
}

void FMutableCharacterRuntime::SyncGrooms(const FMutableCharacterAssets& Assets, bool bHighLumen)
{
    const bool bClosedHelm = HasSlotOption(AppliedState.Wardrobe, TEXT("Wardrobe_Head"), TEXT("p01_HelmClosed"));
    const bool bOpenHelm = HasSlotOption(AppliedState.Wardrobe, TEXT("Wardrobe_Head"), TEXT("p01_HelmOpen"));
    const bool bHasHood = HasSlotOption(AppliedState.Wardrobe, TEXT("Wardrobe_Head"), TEXT("a01_HoodedCowl"));

    // Keep lightweight Eyebrows (1,365 curves, <0.05ms) on crisp HairStrands in BOTH tiers so
    // Economy close-ups never suffer masked-card stippling; heavy scalp Hair (101k curves) switches
    // cleanly to fast LOD0 Hair Cards in Economy mode.
    ConfigureGroomForTier(EyebrowsComp.Get(), Assets.GetEyebrows(), !bClosedHelm, true);
    ConfigureGroomForTier(EyelashesComp.Get(), Assets.GetEyelashes(), !bClosedHelm, bHighLumen);

    // Hide scalp hair under both closed and open steel armets (knight wears an enclosed coif under steel);
    // switch to flattened HairHatFlat under fabric hoods (a01_HoodedCowl).
    const bool bWantHair = AppliedState.bShowHair && !bClosedHelm && !bOpenHelm;
    const bool bUseFlatComp = bHasHood && HairHatFlatComp.IsValid();
    ConfigureGroomForTier(HairComp.Get(), Assets.GetHair(false), bWantHair && !bUseFlatComp, bHighLumen);
    if (HairHatFlatComp.IsValid())
        ConfigureGroomForTier(HairHatFlatComp.Get(), Assets.GetHair(true), bWantHair && bUseFlatComp, bHighLumen);

    // In Economy mode, keep Head's built-in eyelash card section visible when present (slot 6 on raw head).
    if (auto* HeadSkel = HeadComp.Get(); HeadSkel && HeadSkel->GetSkeletalMeshAsset())
    {
        const int32 NumMats = HeadSkel->GetNumMaterials();
        if (NumMats > 6)
            HeadSkel->ShowMaterialSection(6, 6, !bHighLumen && !bClosedHelm, 0);
    }
}

void FMutableCharacterRuntime::SyncPlateRban(const FMutableCharacterAssets& Assets)
{
    auto* BodySkel = BodyComp.Get();
    if (!BodySkel) return;
    const bool bWearsPlate = HasSlotOption(AppliedState.Wardrobe, TEXT("Wardrobe_Armor"), TEXT("p01_TorsoPlate"))
        || HasSlotOption(AppliedState.Wardrobe, TEXT("Wardrobe_Legs"), TEXT("p01_LegPlateSabatons"));
    bPlateRbanActive = bWearsPlate && Assets.GetPlateRbanAnimBP() != nullptr;
    if (bPlateRbanActive)
    {
        if (Assets.GetPlateRbanPhysics())
            BodySkel->SetPhysicsAsset(Assets.GetPlateRbanPhysics(), true);
        BodySkel->SetDisablePostProcessBlueprint(false);
        BodySkel->SetOverridePostProcessAnimBP(Assets.GetPlateRbanAnimBP(), true);
    }
    else
    {
        if (Assets.GetBodyPhysics())
            BodySkel->SetPhysicsAsset(Assets.GetBodyPhysics(), false);
        BodySkel->SetOverridePostProcessAnimBP(nullptr, false);
    }
}

void FMutableCharacterRuntime::SyncChaosCloth(
    AActor* OwnerActor,
    const FMutableCharacterRegistry& Registry,
    FMutableCharacterAssets& Assets,
    TArray<TWeakObjectPtr<UMeshComponent>>& InOutRegisteredParts)
{
    USkeletalMeshComponent* ClothLeader = BodyDriverComp.Get() ? BodyDriverComp.Get() : BodyComp.Get();
    if (!OwnerActor || !ClothLeader || !ClothLeader->GetSkeletalMeshAsset()) return;

    const bool bUseLiveChaosCloth =
        FMath::Abs(AppliedState.MuscleMass - 0.5f) <= 0.30f && AppliedState.Fullness <= 0.30f;

    TSet<FString> WantedKeys;
    if (bUseLiveChaosCloth)
    {
        for (const auto& Pair : AppliedState.Wardrobe)
        {
            if (Pair.Value.IsEmpty() || Pair.Value.Equals(TEXT("None"), ESearchCase::IgnoreCase)) continue;
            const FString Key = Pair.Key + TEXT(":") + Pair.Value;
            if (Assets.FindChaosCloth(Key) != nullptr)
                WantedKeys.Add(Key);
        }
    }

    // Hide & suspend any previously created ChaosCloth components that were unequipped.
    for (auto& Pair : ClothComps)
    {
        auto* Comp = Pair.Value.Get();
        if (!Comp) continue;
        const bool bActive = WantedKeys.Contains(Pair.Key);
        Comp->SetVisibility(bActive, false);
        Comp->SetEnableSimulation(bActive);
        if (!bActive) Comp->SuspendSimulation();
        else Comp->ResumeSimulation();
    }

    for (const FString& Key : WantedKeys)
    {
        UChaosClothComponent* Comp = nullptr;
        if (auto* Existing = ClothComps.Find(Key); Existing && Existing->IsValid())
        {
            Comp = Existing->Get();
        }
        else if (auto* ClothAsset = Assets.FindChaosCloth(Key))
        {
            Comp = NewObject<UChaosClothComponent>(OwnerActor);
            Comp->SetMobility(EComponentMobility::Movable);
            Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Comp->SetBoundsScale(2.5f);
            Comp->SetupAttachment(ClothLeader);
            Comp->SetRelativeLocation(FVector::ZeroVector);
            Comp->SetRelativeRotation(FRotator::ZeroRotator);
            Comp->SetRelativeScale3D(FVector::OneVector);
            Comp->SetAsset(ClothAsset);
            Comp->SetLeaderPoseComponent(ClothLeader, true);
            Comp->SetCollideWithEnvironment(false);
            Comp->SetEnableSimulation(true);
            Comp->PrecachePSOs();
            Comp->RegisterComponent();
            Comp->ResetCollisionSources();
            if (UPhysicsAsset* ClothColPhys = Assets.GetClothCollisionPhysics(); ClothColPhys && Key.Contains(TEXT("HoodedCloak")))
                Comp->AddCollisionSource(ClothLeader, ClothColPhys);
            ClothComps.Add(Key, Comp);
            InOutRegisteredParts.Add(Comp);
        }
        if (Comp)
        {
            Comp->SetVisibility(true, false);
            Comp->SetEnableSimulation(true);
            Comp->ResumeSimulation();
            Comp->ForceNextUpdateTeleportAndReset();
        }
    }
    SyncClothMaterialParameters();
}

void FMutableCharacterRuntime::SyncClothMaterialParameters()
{
    for (auto& Pair : ClothComps)
    {
        auto* Comp = Pair.Value.Get();
        if (!Comp || !Comp->GetVisibleFlag()) continue;
        const int32 NumMats = Comp->GetNumMaterials();
        for (int32 Slot = 0; Slot < NumMats; ++Slot)
        {
            UMaterialInstanceDynamic* Mid = Cast<UMaterialInstanceDynamic>(Comp->GetMaterial(Slot));
            if (!Mid && Comp->GetMaterial(Slot))
                Mid = Comp->CreateAndSetMaterialInstanceDynamic(Slot);
            if (!Mid) continue;
            // Apply outer cloth dye tint on primary cloth slot 0; wear/wetness on all slots.
            if (Slot == 0 && !Pair.Key.Contains(TEXT("MailSkirt")))
            {
                Mid->SetVectorParameterValue(TEXT("PrimaryDyeTint"), AppliedState.PrimaryDyeTint);
                Mid->SetVectorParameterValue(TEXT("SecondaryTrimTint"), AppliedState.SecondaryTrimTint);
            }
            Mid->SetScalarParameterValue(TEXT("WearAmount"), FMath::Clamp(AppliedState.WearAmount, 0.0f, 1.0f));
            Mid->SetScalarParameterValue(TEXT("Wetness"), FMath::Clamp(AppliedState.Wetness, 0.0f, 1.0f));
        }
    }
}

FMutableWardrobeState ResolveMutableWardrobeState(
    const FMutableCharacterRegistry& Registry,
    const FMutableCharacterProfile& Profile,
    const FObject& Row,
    double BodyHeightMetres)
{
    FMutableWardrobeState State;
    State.MuscleMass = Profile.MuscleMass;
    State.Fullness = Profile.Fullness;
    State.StatureMetres = (BodyHeightMetres > 1.2 && BodyHeightMetres < 2.3)
        ? float(BodyHeightMetres) : Profile.StatureMetres;
    State.bShowHair = Profile.bShowHair;
    State.WearAmount = Profile.WearAmount;
    State.MelaninTint = Profile.MelaninTint;
    State.UndertoneTint = Profile.UndertoneTint;
    State.IrisTint = Profile.IrisTint;
    State.Wardrobe = Profile.DefaultWardrobe;

    if (const FLinearColor* Dye = Registry.DyePresets.Find(Profile.DyeName))
        State.PrimaryDyeTint = *Dye;

    if (!Row) return State;

    // React live to environmental wetness status effects (configured via MutableWetStatusId).
    if (!Registry.WetStatusId.IsEmpty())
    {
        for (const auto& Entry : Array(Row, TEXT("statusEffects")))
        {
            if (SameWireText(String(Record(Entry), TEXT("id")), Registry.WetStatusId))
            {
                State.Wetness = 0.72f;
                break;
            }
        }
    }

    // Live modular wardrobe equipping/unequipping driven by inventory + equipmentPorts.
    // Only override default outfit slots when the actor actually owns or equips mapped wardrobe items,
    // so starting characters without explicit clothing items still wear their profile's opening kit
    // while unequipping a mapped clothing item cleanly exposes linenBriefs underneath.
    const auto& Inventory = Array(Row, TEXT("inventory"));
    const auto& Ports = Array(Row, TEXT("equipmentPorts"));
    if (!Inventory.IsEmpty() || !Ports.IsEmpty())
    {
        TMap<FString, FString> ItemIdToDef;
        TSet<FString> OwnedMappedSlots;
        TMap<FString, FString> EquippedMappedSlots;

        for (const auto& Entry : Inventory)
        {
            const auto Item = Record(Entry);
            const FString ItemId = String(Item, TEXT("id"));
            const FString DefId = String(Item, TEXT("definitionId"));
            if (!ItemId.IsEmpty() && !DefId.IsEmpty())
                ItemIdToDef.Add(ItemId, DefId);
            if (const auto* Mapping = Registry.EquipmentByDefinition.Find(DefId))
            {
                OwnedMappedSlots.Add(Mapping->Slot);
                if (Bool(Item, TEXT("equipped")))
                    EquippedMappedSlots.Add(Mapping->Slot, Mapping->Option);
            }
        }
        for (const auto& Entry : Ports)
        {
            const auto Port = Record(Entry);
            const auto Worn = Object(Port, TEXT("item"));
            if (!Worn) continue;
            const FString WornId = String(Worn, TEXT("id"));
            if (const FString* DefId = ItemIdToDef.Find(WornId))
            {
                if (const auto* Mapping = Registry.EquipmentByDefinition.Find(*DefId))
                {
                    OwnedMappedSlots.Add(Mapping->Slot);
                    EquippedMappedSlots.Add(Mapping->Slot, Mapping->Option);
                }
            }
        }
        // Apply live equip / unequip for any slot governed by owned wardrobe items.
        for (const FString& Slot : OwnedMappedSlots)
        {
            if (const FString* ActiveOption = EquippedMappedSlots.Find(Slot))
                State.Wardrobe.Add(Slot, *ActiveOption);
            else
                State.Wardrobe.Remove(Slot);
        }
    }

    return State;
}
}
