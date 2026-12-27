"""Creates the empty map /Game/Karateka/Arenas/L_Arena (the game mode builds the scene at run time).

Run through ue.sh (UnrealEditor-Cmd -run=pythonscript). Prints MAKE_MAP OK on success.
"""
import unreal

PATH = "/Game/Karateka/Arenas"
NAME = "L_Arena"
full = f"{PATH}/{NAME}"

if unreal.EditorAssetLibrary.does_asset_exist(full):
    unreal.EditorAssetLibrary.delete_asset(full)
tools = unreal.AssetToolsHelpers.get_asset_tools()
world = tools.create_asset(NAME, PATH, unreal.World, unreal.WorldFactory())
if world is None or not unreal.EditorAssetLibrary.save_asset(full, only_if_is_dirty=False):
    unreal.log_error("MAKE_MAP FAIL")
else:
    unreal.log("MAKE_MAP OK " + full)
