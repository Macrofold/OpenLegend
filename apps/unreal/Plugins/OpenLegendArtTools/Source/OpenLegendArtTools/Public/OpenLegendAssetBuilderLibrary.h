#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "OpenLegendAssetBuilderLibrary.generated.h"

class UMaterialInterface;
class UPhysicsAsset;
class USkeletalMesh;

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
};
