using UnrealBuildTool;

public class Karateka : ModuleRules
{
	public Karateka(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		// Source/Karateka/ is the include root (no Public/Private split): "Combat/...", "Dev/..."
		PublicIncludePaths.Add(ModuleDirectory);
		PublicDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "InputCore", "Json", "Slate", "SlateCore" });
	}
}
