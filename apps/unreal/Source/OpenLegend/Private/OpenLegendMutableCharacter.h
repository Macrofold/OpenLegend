#pragma once

/*
 * UE 5.8 Mutable character and modular wardrobe runtime controller for Open Legend.
 *
 * Encoded learnings & invariants:
 *   - Unified 2-component SkeletalMesh architecture (`Body` + `Head`) compiled by
 *     `CO_ModularWardrobe` (falling back cleanly to `CO_HumanBase` if unavailable).
 *   - Stature is applied strictly ONCE as a uniform scale on `BodyComp` (`TargetStatureCm / ReferenceHeightCm`)
 *     while `HeadComp`, `UGroomComponent`s, and `UChaosClothComponent`s attach as children at identity
 *     relative scale `(1, 1, 1)` — guaranteeing `0.0 mm` non-uniform proportion warp and zero double scaling.
 *   - Bilinear 3x3 `(muscleMass, fullness)` weights drive the 8 non-neutral `BuildWeight_*` morphs plus
 *     skin material scalars `MuscleMass` and `Fullness`.
 *   - Active `UChaosClothComponent` companions (`g05` cloak, `a01` cowl, `p01` mail skirt) suppress their
 *     duplicate Mutable skinned mesh option at close range to prevent double-layer Z-fighting, while
 *     mirroring `PrimaryDyeTint`/`SecondaryTrimTint`/`WearAmount`/`Wetness` on dynamic material instances.
 *   - Groom components keep `r.HairStrands.Strands=1` globally so per-component visibility and
 *     HairStrands <-> HairCards (LOD0 cards) switching toggle cleanly mid-session without
 *     invalidating HairStrands rest resources; hair hides cleanly under closed and open plate helms.
 *   - Async `UCustomizableObjectInstance` updates re-apply active locomotion (`Idle`/`Walk`/`Run`),
 *     `HeadComp` post-RBF sync (or paired head clip), `ABP_p01_PlateRBAN`, Groom state, ChaosCloth
 *     bindings, and CustomDepth reveal stencils immediately in `UpdatedNativeDelegate`.
 */

#include "CoreMinimal.h"
#include "OpenLegendArt.h"
#include "OpenLegendJson.h"
#include "UObject/StrongObjectPtr.h"

class AActor;
class UAnimSequenceBase;
class UChaosClothAsset;
class UChaosClothComponent;
class UCustomizableObject;
class UCustomizableObjectInstance;
class UCustomizableSkeletalComponent;
class UGroomAsset;
class UGroomBindingAsset;
class UGroomComponent;
class UMaterialInterface;
class UMeshComponent;
class UPhysicsAsset;
class USceneComponent;
class USkeletalMesh;
class USkeletalMeshComponent;

namespace OpenLegend
{
enum class EMotionGait : uint8
{
    Idle,
    Walk,
    Run,
};

struct FMutableWardrobeState
{
    float MuscleMass = 0.5f;
    float Fullness = 0.0f;
    float StatureMetres = 1.78f;
    bool bShowHair = true;
    FLinearColor PrimaryDyeTint = FLinearColor::White;
    FLinearColor SecondaryTrimTint = FLinearColor::White;
    float WearAmount = 0.0f;
    float Wetness = 0.0f;
    FLinearColor MelaninTint = FLinearColor(0.86f, 0.78f, 0.71f, 1.0f);
    FLinearColor UndertoneTint = FLinearColor(1.03f, 0.97f, 0.92f, 1.0f);
    FLinearColor IrisTint = FLinearColor(0.72f, 0.86f, 0.94f, 1.0f);
    TMap<FString, FString> Wardrobe;

    bool operator==(const FMutableWardrobeState& Other) const;
    bool operator!=(const FMutableWardrobeState& Other) const { return !(*this == Other); }
};

// Shared loaded UE 5.8 character/wardrobe runtime assets cached once per AOpenLegendScene.
// Holds strong references so async Mutable updates and Groom/ChaosCloth components never lose assets to GC.
class FMutableCharacterAssets
{
public:
    bool EnsureLoaded(const FMutableCharacterRegistry& Registry);
    void Reset();
    bool IsReady() const { return CharacterObject.IsValid(); }

    UCustomizableObject* GetCharacterObject() const;
    USkeletalMesh* GetBodyDriverMesh() const;
    USkeletalMesh* GetHeadDriverMesh() const;
    UAnimSequenceBase* GetBodyAnim(EMotionGait Gait) const;
    UAnimSequenceBase* GetHeadAnim(EMotionGait Gait) const;
    UClass* GetHeadSyncAnimBP() const;
    UClass* GetPlateRbanAnimBP() const;
    UPhysicsAsset* GetPlateRbanPhysics() const;
    UPhysicsAsset* GetBodyPhysics() const;
    UPhysicsAsset* GetClothCollisionPhysics() const;

    struct FLoadedGroom
    {
        TStrongObjectPtr<UObject> Asset;
        TStrongObjectPtr<UObject> Binding;
        TStrongObjectPtr<UObject> StrandsMaterial;
        TStrongObjectPtr<UObject> CardsMaterial;
        bool IsValid() const { return Asset.IsValid(); }
    };

    const FLoadedGroom& GetEyebrows() const { return Eyebrows; }
    const FLoadedGroom& GetEyelashes() const { return Eyelashes; }
    const FLoadedGroom& GetHair(bool bHatFlat) const { return bHatFlat && HairHatFlat.IsValid() ? HairHatFlat : Hair; }
    UChaosClothAsset* FindChaosCloth(const FString& SlotOptionKey) const;

private:
    bool bAttemptedLoad = false;
    TStrongObjectPtr<UObject> CharacterObject;
    TStrongObjectPtr<UObject> BodyDriverMesh;
    TStrongObjectPtr<UObject> HeadDriverMesh;
    TStrongObjectPtr<UObject> BodyIdle, BodyWalk, BodyRun;
    TStrongObjectPtr<UObject> HeadIdle, HeadWalk, HeadRun;
    TStrongObjectPtr<UClass> HeadSyncAnimBP;
    TStrongObjectPtr<UClass> PlateRbanAnimBP;
    TStrongObjectPtr<UObject> PlateRbanPhysics;
    TStrongObjectPtr<UObject> BodyPhysics;
    TStrongObjectPtr<UObject> ClothCollisionPhysics;
    FLoadedGroom Eyebrows, Eyelashes, Hair, HairHatFlat;
    TMap<FString, TStrongObjectPtr<UObject>> ChaosClothAssets;
};

// Per-character Mutable instance and companion component owner attached inside FBodyArt.
class FMutableCharacterRuntime
{
public:
    ~FMutableCharacterRuntime();

    bool Initialize(
        AActor* OwnerActor,
        USceneComponent* RootParent,
        const FMutableCharacterRegistry& Registry,
        FMutableCharacterAssets& Assets,
        const FMutableWardrobeState& InitialState,
        TArray<TWeakObjectPtr<UMeshComponent>>& OutRegisteredParts,
        TFunction<void()> OnPostMeshUpdate);

    void UpdateState(
        const FMutableCharacterRegistry& Registry,
        FMutableCharacterAssets& Assets,
        const FMutableWardrobeState& DesiredState,
        TArray<TWeakObjectPtr<UMeshComponent>>& InOutRegisteredParts,
        bool bForceUpdate = false);

    void SetGait(EMotionGait Gait, bool bHoldGait, bool bForce, const FMutableCharacterAssets& Assets);
    EMotionGait GetCurrentGait() const { return CurrentGait; }
    void SetAnimationTime(float TimeSeconds);
    void RefreshGraphicsTier(const FMutableCharacterAssets& Assets, bool bHighLumen);
    void ApplyStatureScale(double ReferenceHeightCm, double TargetHeightMetres);
    void SetAnimationPaused(bool bPaused);
    void Destroy();

    bool HasCompletedFirstUpdate() const { return bFirstUpdateDone; }
    bool IsUpdateInFlight() const { return bUpdatePending; }
    USkeletalMeshComponent* GetBodyComponent() const { return BodyComp.Get(); }
    USkeletalMeshComponent* GetHeadComponent() const { return HeadComp.Get(); }
    const FMutableWardrobeState& CurrentState() const { return AppliedState; }

private:
    void HandleInstanceUpdated(UCustomizableObjectInstance* UpdatedInstance);
    void ApplyLocomotionClips(const FMutableCharacterAssets& Assets, bool bForceRestart);
    void SyncGrooms(const FMutableCharacterAssets& Assets, bool bHighLumen);
    void SyncChaosCloth(
        AActor* OwnerActor,
        const FMutableCharacterRegistry& Registry,
        FMutableCharacterAssets& Assets,
        TArray<TWeakObjectPtr<UMeshComponent>>& InOutRegisteredParts);
    void SyncPlateRban(const FMutableCharacterAssets& Assets);
    void SyncDriverMorphs() const;
    void SyncClothMaterialParameters();
    void ApplyMorphParametersToInstance(UCustomizableObjectInstance& Inst, const FMutableWardrobeState& State,
        const TSet<FString>& ActiveChaosSlots) const;

    TWeakObjectPtr<AActor> Owner;
    const FMutableCharacterAssets* CachedAssets = nullptr;
    TStrongObjectPtr<UObject> Instance;
    FDelegateHandle UpdatedDelegateHandle;
    TWeakObjectPtr<USkeletalMeshComponent> BodyComp;
    TWeakObjectPtr<USkeletalMeshComponent> HeadComp;
    // Hidden unpruned full-topology reference SkeletalMeshComponents driving exact 342-bone
    // ChaosCloth LeaderPose and exact SK_HumanMale_Head_LOD0 GroomBinding vertex transfers (0 draw calls).
    TWeakObjectPtr<USkeletalMeshComponent> BodyDriverComp;
    TWeakObjectPtr<USkeletalMeshComponent> HeadDriverComp;
    TWeakObjectPtr<UCustomizableSkeletalComponent> BodyMutableComp;
    TWeakObjectPtr<UCustomizableSkeletalComponent> HeadMutableComp;
    TWeakObjectPtr<UGroomComponent> EyebrowsComp;
    TWeakObjectPtr<UGroomComponent> EyelashesComp;
    TWeakObjectPtr<UGroomComponent> HairComp;
    TWeakObjectPtr<UGroomComponent> HairHatFlatComp;
    TMap<FString, TWeakObjectPtr<UChaosClothComponent>> ClothComps;
    FMutableWardrobeState AppliedState;
    EMotionGait CurrentGait = EMotionGait::Idle;
    bool bGaitHeld = false;
    bool bAnimPaused = false;
    float SavedAnimTime = -1.0f;
    bool bFirstUpdateDone = false;
    bool bUpdatePending = false;
    bool bPlateRbanActive = false;
    TFunction<void()> PostUpdateCallback;
};

// Build a character's desired Mutable state from its config profile + live wire payload
// (status effects, equipmentPorts/inventory) without hardcoding world-specific item IDs.
FMutableWardrobeState ResolveMutableWardrobeState(
    const FMutableCharacterRegistry& Registry,
    const FMutableCharacterProfile& Profile,
    const FObject& Row,
    double BodyHeightMetres);
}
