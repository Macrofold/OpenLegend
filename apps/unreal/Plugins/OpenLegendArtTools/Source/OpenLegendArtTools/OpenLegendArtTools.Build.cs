using UnrealBuildTool;

public class OpenLegendArtTools : ModuleRules
{
    public OpenLegendArtTools(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(new[]
        {
            "Core",
            "CoreUObject",
            "Engine"
        });

        PrivateDependencyModuleNames.AddRange(new[]
        {
            "AssetRegistry",
            "Chaos",
            "ChaosClothAsset",
            "ChaosClothAssetEngine",
            "CustomizableObject",
            "CustomizableObjectEditor",
            "UnrealEd"
        });
    }
}
