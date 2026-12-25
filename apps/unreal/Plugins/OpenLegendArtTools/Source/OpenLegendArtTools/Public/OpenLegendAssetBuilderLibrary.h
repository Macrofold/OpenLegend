#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OpenLegendAssetBuilderLibrary.generated.h"

class UAnimBlueprint;
class UMaterialInterface;
class UPhysicsAsset;
class USkeletalMesh;
class USkeleton;

/**
 * Editor-only Blueprint/Python helper library for programmatically authoring and compiling
 * native Unreal Engine 5.8 Mutable (`UCustomizableObject`) graphs and `UChaosClothAsset`
 * garments without shipping editor-module dependencies in packaged game builds.
 */
UCLASS()
class OPENLEGENDARTTOOLS_API UOpenLegendAssetBuilderLibrary : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    /** Create (or reset an existing) UCustomizableObject asset and return it. */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static UObject* CreateOrResetCustomizableObject(
        const FString& PackagePath,
        const FString& AssetName,
        UObject* ParentObject = nullptr,
        const FString& ParentGroupNode = TEXT(""));

    /** Return all UEdGraphNode objects inside a UCustomizableObject's Source graph. */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static TArray<UObject*> GetMutableNodes(UObject* CustomizableObjectObj);

    /** Add a Mutable node by UClass short name (e.g. "CustomizableObjectNodeObject"). */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static UObject* AddMutableNode(
        UObject* CustomizableObjectObj,
        const FString& NodeClassName,
        int32 PosX = 0,
        int32 PosY = 0);

    /** Call ReconstructNode() on a UEdGraphNode after modifying its properties. */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static bool ReconstructMutableNode(UObject* NodeObj);

    /** Call AddPinFromUI() on a UCustomizableObjectNode (e.g., add LOD 1..3 pins on CONodeSkeletalMeshMake_V2). */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static bool AddMutableNodePin(UObject* NodeObj);

    /** Inspect all pins on a UEdGraphNode as "index|IN/OUT|pinName|friendlyName|category". */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static TArray<FString> GetMutableNodePinInfo(UObject* NodeObj);

    /** Connect an output pin on FromNode to an input pin on ToNode (match by PinName, FriendlyName, or "#index"). */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static bool ConnectMutablePins(
        UObject* FromNodeObj,
        const FString& FromPinSpec,
        UObject* ToNodeObj,
        const FString& ToPinSpec);

    /** Set any UPROPERTY on a UObject via Unreal's property text importer (supports structs/arrays/flags). */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Reflection")
    static bool SetPropertyFromText(UObject* TargetObj, const FString& PropertyName, const FString& ValueText);

    /** List all UPROPERTY fields on a UObject as "name|cppType|currentValue". */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Reflection")
    static TArray<FString> GetObjectProperties(UObject* TargetObj);

    /** Configure key UCustomizableObject compile flags (RealTimeMorphTargets, 16-bit weights, PhysicsAssetMerge). */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static bool SetMutableCompileFlags(
        UObject* CustomizableObjectObj,
        bool bEnableRealTimeMorphTargets,
        bool bEnable16BitBoneWeights,
        bool bEnablePhysicsAssetMerge);

    /** Synchronously compile a UCustomizableObject and save the package. */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Mutable")
    static bool CompileMutableObjectSync(UObject* CustomizableObjectObj, bool bFullOptimization = false);

    /** Save an asset package cleanly to disk from headless Python. */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Assets")
    static bool SaveAssetObject(UObject* AssetObj);

    /**
     * Configure SkeletalMesh LOD1..N ReductionSettings (NumOfTrianglesPercentage, bRemapMorphTargets,
     * bLockEdges) and optional LOD0 bRecomputeNormals/Tangents so Auto-LODs preserve all Morph Targets.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|SkeletalMesh")
    static bool ConfigureSkeletalMeshLodReduction(
        USkeletalMesh* SkelMesh,
        const TArray<float>& TrianglePercentages,
        bool bRemapMorphTargets = true,
        bool bLockEdges = true,
        bool bRecomputeNormals = false);

    /**
     * Set per-LOD ScreenSize display thresholds on a USkeletalMesh (e.g. [1.0, 0.24, 0.12, 0.05])
     * so close and mid-range gameplay stays on crisp LOD0 while distant crowds drop smoothly to LOD1-LOD3.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|SkeletalMesh")
    static bool SetSkeletalMeshLodScreenSizes(
        USkeletalMesh* SkelMesh,
        const TArray<float>& ScreenSizes);

    /**
     * Build a genuine UE 5.8 UChaosClothAsset from a single-sided simulation proxy SkeletalMesh
     * (whose Vertex Color R channel encodes normalized MaxDistance in [0, 1]) and a thick render
     * SkeletalMesh, binding proxy deformer barycentrics, geodesic tethers, and a PhysicsAsset.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|ChaosCloth")
    static UObject* BuildChaosClothAssetFromSkeletalMeshes(
        const FString& PackagePath,
        const FString& AssetName,
        USkeletalMesh* SimSkeletalMesh,
        USkeletalMesh* RenderSkeletalMesh,
        UPhysicsAsset* PhysicsAsset,
        UMaterialInterface* RenderMaterial,
        FName ReferenceBoneName = FName(TEXT("spine_05")),
        float MaxDistanceScaleCm = 45.0f,
        float AirDamping = 0.045f);

    /**
     * Populate a UPhysicsAsset with bone-anchored kinematic capsules (for RBAN / ChaosCloth collision)
     * and return "bodySetupCount|capsuleCount".
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Physics")
    static FString PopulateWardrobePhysicsAsset(
        UPhysicsAsset* PhysAsset,
        USkeletalMesh* PreviewMesh,
        const TArray<FName>& BoneNames,
        const TArray<float>& RadiiCm,
        const TArray<float>& LengthsCm);

    /**
     * Create and compile a Post-Process UAnimBlueprint wired with RBAN (UAnimGraphNode_RigidBody)
     * and/or AnimDynamics (UAnimGraphNode_AnimDynamics) with LODThreshold=1 so LOD2+ crowds drop sim.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Physics")
    static UObject* CreateWardrobePostProcessAnimBP(
        const FString& PackagePath,
        const FString& AssetName,
        USkeleton* TargetSkeleton,
        UPhysicsAsset* OverridePhysicsAsset,
        bool bUseRBAN,
        const TArray<FName>& AnimDynamicsBones);

    /**
     * Create and compile a lightweight runtime UAnimBlueprint using CopyPoseFromMesh
     * (bUseAttachedParent=true) so SK_HumanMale_Head_LOD0 mirrors its parent body skeleton's
     * exact posed spine/clavicle/neck/head bones with zero editor-plugin dependencies.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|Animation")
    static UObject* CreateHeadCopyPoseAnimBP(
        const FString& PackagePath,
        const FString& AssetName,
        USkeleton* TargetSkeleton);

    /**
     * Read back actual saved USkeletalMesh properties ("maxInfluences|useMikkTSpace|allLodsRemapMorphs|postProcessAnimBP").
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|SkeletalMesh")
    static FString GetSkeletalMeshAuditInfo(USkeletalMesh* SkelMesh);

    /**
     * Weld coincident-position UV-seam vertices across every LOD and recompute C1-continuous welded
     * FMorphTargetDelta::TangentZDelta (with exact X=0 midline normal symmetry) so morph targets never
     * split shading normals across UV seams (such as the MetaHuman front lower-belly or back-spine seam).
     * Returns total welded morph-target delta entries updated across all LODs.
     */
    UFUNCTION(BlueprintCallable, Category = "OpenLegend|SkeletalMesh")
    static int32 WeldSkeletalMeshMorphAndSeamNormals(USkeletalMesh* SkelMesh, float PosTolCm = 0.05f);
};
