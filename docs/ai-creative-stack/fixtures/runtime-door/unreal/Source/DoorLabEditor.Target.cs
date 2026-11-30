using UnrealBuildTool;

public class DoorLabEditorTarget : TargetRules
{
	public DoorLabEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "DoorLab", "DoorLabEditor" });
	}
}
