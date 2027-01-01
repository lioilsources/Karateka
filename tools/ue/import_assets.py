"""Imports the hero mesh and move clips from generated/work/ into Content/Karateka/ (legacy FBX importer).

Run through ue.sh import (UnrealEditor-Cmd -run=pythonscript). Mesh once, then each clip on the SK_Hero skeleton:
  generated/work/hero/SK_Hero.fbx          -> /Game/Karateka/Characters/Hero/SK_Hero (+ SK_Hero_Skeleton, material, texture)
  generated/work/<move>/AS_Hero_<Move>.fbx -> /Game/Karateka/Animations/Hero/<Move>/AS_Hero_<Move>
KARATEKA_IMPORT=<move>,<move> (ue.sh import <move>...) imports only those clips and leaves the mesh, skeleton and other clips alone.
Axes and scale are locked here (verified in M2 by the control shot, docs/STATUS.md): Blender export forward -Z, up Y,
units in metres but declared as cm; UE convert_scene on, uniform scale 100 (m -> cm), no extra rotation, so the hero stands 175 cm tall facing +X.
Prints IMPORT OK ... on success (the commandlet's exit code is unreliable, see ue.sh map).
"""
import json
import os

import unreal

ROOT = os.path.abspath(unreal.Paths.project_dir())
WORK = os.path.join(ROOT, "generated", "work")
CHAR_DIR = "/Game/Karateka/Characters/Hero"
ANIM_DIR = "/Game/Karateka/Animations/Hero"
MESH = f"{CHAR_DIR}/SK_Hero"
SKELETON = f"{CHAR_DIR}/SK_Hero_Skeleton"
BONES = 25  # Data/rig/skeleton.json


def camel(move):
    return "".join(p.capitalize() for p in move.split("_"))


def task(fbx, dest_dir, name, options):
    t = unreal.AssetImportTask()
    t.filename = fbx
    t.destination_path = dest_dir
    t.destination_name = name
    t.replace_existing = True
    t.automated = True
    t.save = True
    t.options = options
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([t])
    return list(t.imported_object_paths)


def lock_axes(data):
    data.set_editor_property("convert_scene", True)
    data.set_editor_property("force_front_x_axis", False)
    data.set_editor_property("convert_scene_unit", False)
    # The Blender FBX carries metre values while declaring cm, so convert_scene_unit is a no-op (measured 1.8 cm); scale x100.
    data.set_editor_property("import_uniform_scale", 100.0)
    data.set_editor_property("import_translation", unreal.Vector(0, 0, 0))
    data.set_editor_property("import_rotation", unreal.Rotator(0, 0, 0))


def import_mesh():
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", True)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_SKELETAL_MESH)
    ui.set_editor_property("import_animations", False)
    ui.set_editor_property("import_materials", True)
    ui.set_editor_property("import_textures", True)
    ui.set_editor_property("create_physics_asset", False)
    ui.set_editor_property("automated_import_should_detect_type", False)
    sk = ui.skeletal_mesh_import_data
    lock_axes(sk)
    sk.set_editor_property("import_morph_targets", False)
    sk.set_editor_property("use_t0_as_ref_pose", False)
    paths = task(os.path.join(WORK, "hero", "SK_Hero.fbx"), CHAR_DIR, "SK_Hero", ui)
    unreal.log(f"IMPORT mesh -> {paths}")


def import_clip(move, skeleton):
    name = f"AS_Hero_{camel(move)}"
    fbx = os.path.join(WORK, move, f"{name}.fbx")
    ui = unreal.FbxImportUI()
    ui.set_editor_property("import_mesh", False)
    ui.set_editor_property("import_as_skeletal", True)
    ui.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_ANIMATION)
    ui.set_editor_property("import_animations", True)
    ui.set_editor_property("import_materials", False)
    ui.set_editor_property("import_textures", False)
    ui.set_editor_property("skeleton", skeleton)
    ui.set_editor_property("automated_import_should_detect_type", False)
    an = ui.anim_sequence_import_data
    lock_axes(an)
    an.set_editor_property("animation_length", unreal.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    an.set_editor_property("use_default_sample_rate", False)
    an.set_editor_property("custom_sample_rate", 60)
    an.set_editor_property("import_bone_tracks", True)
    an.set_editor_property("remove_redundant_keys", False)
    an.set_editor_property("import_custom_attribute", False)
    dest = f"{ANIM_DIR}/{camel(move)}"
    paths = task(fbx, dest, name, ui)
    anim = unreal.load_asset(f"{dest}/{name}")
    if anim is None:
        # the importer may name the sequence after the FBX take: rename the first sequence it made
        seqs = [p for p in paths if isinstance(unreal.load_asset(p), unreal.AnimSequence)]
        if seqs:
            unreal.EditorAssetLibrary.rename_asset(seqs[0], f"{dest}/{name}")
            anim = unreal.load_asset(f"{dest}/{name}")
    if anim is None:
        raise RuntimeError(f"no AnimSequence from {fbx}: {paths}")
    keys = unreal.AnimationLibrary.get_num_frames(anim)
    length = unreal.AnimationLibrary.get_sequence_length(anim)
    unreal.log(f"IMPORT clip {name} frames={keys} length_s={length:.4f}")
    return name, keys


ONLY = [m for m in os.environ.get("KARATEKA_IMPORT", "").split(",") if m]


def moves_with_clips():
    if ONLY:
        return ONLY
    out = []
    for f in sorted(os.listdir(os.path.join(ROOT, "Data", "moves"))):
        move = f[:-5]
        if f.endswith(".json") and os.path.isfile(os.path.join(WORK, move, f"AS_Hero_{camel(move)}.fbx")):
            out.append(move)
    return out


def main():
    if not ONLY:
        import_mesh()
    mesh = unreal.load_asset(MESH)
    skeleton = unreal.load_asset(SKELETON)
    if mesh is None or skeleton is None:
        raise RuntimeError("SK_Hero or SK_Hero_Skeleton missing after import")
    b = mesh.get_bounds()
    zmin, zmax = b.origin.z - b.box_extent.z, b.origin.z + b.box_extent.z
    xmin, xmax = b.origin.x - b.box_extent.x, b.origin.x + b.box_extent.x
    ymin, ymax = b.origin.y - b.box_extent.y, b.origin.y + b.box_extent.y
    clips = [import_clip(m, skeleton) for m in moves_with_clips()]
    # AssetImportTask.save writes only the imported mesh/clip packages; the skeleton, material and texture made
    # along with the mesh stay dirty in memory, and the game then loads SK_Hero without a skeleton (bind pose).
    for d in ([f"{ANIM_DIR}/{camel(m)}" for m in ONLY] or (CHAR_DIR, ANIM_DIR)):
        unreal.EditorAssetLibrary.save_directory(d, only_if_is_dirty=False, recursive=True)
    missing = [p for p in (MESH, SKELETON) if not os.path.isfile(
        os.path.join(ROOT, "Content", p[len("/Game/"):] + ".uasset"))]
    if missing:
        raise RuntimeError(f"not saved to disk: {missing}")
    for move in moves_with_clips():
        mv = json.load(open(os.path.join(ROOT, "Data", "moves", f"{move}.json")))
        want = mv["startup"] + mv["active"] + mv["recovery"]
        got = dict(clips)[f"AS_Hero_{camel(move)}"]
        if got not in (want, want - 1):
            unreal.log_warning(f"IMPORT {move}: clip has {got} frames, move data wants {want}")
    unreal.log(f"IMPORT OK mesh={MESH} bounds_cm x={xmin:.1f}..{xmax:.1f} y={ymin:.1f}..{ymax:.1f} "
               f"z={zmin:.1f}..{zmax:.1f} height={zmax - zmin:.1f} clips={len(clips)}")


main()
