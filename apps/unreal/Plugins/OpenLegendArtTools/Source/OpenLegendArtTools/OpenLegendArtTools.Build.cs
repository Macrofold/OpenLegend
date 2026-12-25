using System.IO;
using UnrealBuildTool;

public class OpenLegendArtTools : ModuleRules
{
    public OpenLegendArtTools(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        SetupModulePhysicsSupport(Target);

        PrivateIncludePaths.Add(Path.Combine(EngineDirectory, "Plugins", "Mutable", "Source", "CustomizableObject", "Internal"));
        PrivateIncludePaths.Add(Path.Combine(EngineDirectory, "Plugins", "Mutable", "Source", "MutableRuntime", "Internal"));

        PublicDependencyModuleNames.AddRange(new[]
        {
            "Core",
            "CoreUObject",
            "Engine"
        });

        PrivateDependencyModuleNames.AddRange(new[]
        {
            "AnimGraph",
            "AnimGraphRuntime",
            "AssetRegistry",
            "BlueprintGraph",
            "Chaos",
            "ChaosClothAsset",
            "ChaosClothAssetEngine",
            "ClothingSystemRuntimeCommon",
            "CustomizableObject",
            "CustomizableObjectEditor",
            "Kismet",
            "KismetCompiler",
            "MeshDescription",
            "MutableRuntime",
            "SkeletalMeshDescription",
            "SkeletalMeshUtilitiesCommon",
            "StaticMeshDescription",
            "UnrealEd"
        });
    }
}
