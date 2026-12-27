using UnrealBuildTool;

public class KaratekaTarget : TargetRules
{
	public KaratekaTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("Karateka");
	}
}
