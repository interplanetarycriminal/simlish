using UnrealBuildTool;

public class DoorLabEditor : ModuleRules
{
	public DoorLabEditor(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PrivateDependencyModuleNames.AddRange(new string[] {
			"Core", "CoreUObject", "Engine", "UnrealEd", "BlueprintGraph", "KismetCompiler", "AssetRegistry", "Json", "RHI", "Projects", "DoorLab"
		});
	}
}
