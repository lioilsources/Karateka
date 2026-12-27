using UnrealBuildTool;

public class KaratekaEditorTarget : TargetRules
{
	public KaratekaEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Karateka");
	}
}
