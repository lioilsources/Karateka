"""Creates the dojo assets in /Game/Karateka/Arenas/Dojo from generated/work/dojo/ (picked and converted by
tools/gen/pick_dojo.sh): textures T_DojoBackdrop / T_DojoFloor, materials M_DojoBackdrop (unlit) / M_DojoFloor, and every
SM_*.fbx there as a static mesh. ArenaBuilder places them by Data/arenas/dojo.json.

Run through ue.sh arena (UnrealEditor-Cmd -run=pythonscript, needs a renderer). Prints MAKE_ARENA OK on success.
"""
import os

import unreal

ROOT = os.path.abspath(unreal.Paths.project_dir())
WORK = os.path.join(ROOT, "generated", "work", "dojo")
DEST = "/Game/Karateka/Arenas/Dojo"
lib = unreal.MaterialEditingLibrary
eal = unreal.EditorAssetLibrary
tools = unreal.AssetToolsHelpers.get_asset_tools()
P = unreal.MaterialProperty


def run_import(path, name, options=None):
    t = unreal.AssetImportTask()
    t.filename, t.destination_path, t.destination_name = path, DEST, name
    t.replace_existing = t.automated = t.save = True
    if options:
        t.options = options
    tools.import_asset_tasks([t])
    asset = unreal.load_asset(f"{DEST}/{name}")
    if asset is None:
        raise RuntimeError(f"import failed: {path} -> {list(t.imported_object_paths)}")
    return asset


def texture(name, picture):
    tex = run_import(os.path.join(WORK, f"{name}.png"), name)
    # generated pictures do not tile: mirrored repeats have no seam
    tex.set_editor_property("address_x", unreal.TextureAddress.TA_MIRROR)
    tex.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP if picture else unreal.TextureAddress.TA_MIRROR)
    return tex


def material(name, tex, unlit):
    full = f"{DEST}/{name}"
    if eal.does_asset_exist(full):
        eal.delete_asset(full)
    mat = tools.create_asset(name, DEST, unreal.Material, unreal.MaterialFactoryNew())
    ok = []

    def node(cls, x, y, **props):
        n = lib.create_material_expression(mat, cls, x, y)
        for k, v in props.items():
            n.set_editor_property(k, v)
        return n

    def wire(a, out, b, inp):
        ok.append(lib.connect_material_expressions(a, out, b, inp))

    def scalar(pname, value, y):
        return node(unreal.MaterialExpressionScalarParameter, -1300, y, parameter_name=pname, default_value=value)

    uv = node(unreal.MaterialExpressionTextureCoordinate, -1300, -100)
    tile = node(unreal.MaterialExpressionAppendVector, -1100, 50)
    wire(scalar("TileU", 1.0, 50), "", tile, "A")
    wire(scalar("TileV", 1.0, 150), "", tile, "B")
    # (uv - 0.5) * tile + 0.5 keeps the picture centred on the arena when it repeats
    half = node(unreal.MaterialExpressionConstant2Vector, -1100, -200, r=0.5, g=0.5)
    centred = node(unreal.MaterialExpressionSubtract, -950, -100)
    wire(uv, "", centred, "A"), wire(half, "", centred, "B")
    scaled = node(unreal.MaterialExpressionMultiply, -800, -50)
    wire(centred, "", scaled, "A"), wire(tile, "", scaled, "B")
    coords = node(unreal.MaterialExpressionAdd, -650, -50)
    wire(scaled, "", coords, "A"), wire(half, "", coords, "B")
    sample = node(unreal.MaterialExpressionTextureSample, -500, -50, texture=tex)
    wire(coords, "", sample, "UVs")
    if unlit:
        mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
        mul = node(unreal.MaterialExpressionMultiply, -200, 0)
        wire(sample, "RGB", mul, "A"), wire(scalar("Brightness", 1.0, 250), "", mul, "B")
        ok.append(lib.connect_material_property(mul, "", P.MP_EMISSIVE_COLOR))
    else:
        ok.append(lib.connect_material_property(sample, "RGB", P.MP_BASE_COLOR))
        ok.append(lib.connect_material_property(scalar("Roughness", 0.45, 250), "", P.MP_ROUGHNESS))
        ok.append(lib.connect_material_property(scalar("Specular", 0.35, 350), "", P.MP_SPECULAR))
    errors = lib.recompile_material(mat)
    if errors or not all(ok):
        raise RuntimeError(f"{name}: errors={errors} wires={ok}")
    unreal.log(f"MAKE_ARENA material {name}")


def prop(fbx):
    name = os.path.splitext(fbx)[0]
    ui = unreal.FbxImportUI()
    for k, v in dict(import_mesh=True, import_as_skeletal=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH,
                     import_animations=False, import_materials=True, import_textures=True,
                     automated_import_should_detect_type=False).items():
        ui.set_editor_property(k, v)
    ui.static_mesh_import_data.set_editor_property("combine_meshes", True)
    ui.static_mesh_import_data.set_editor_property("generate_lightmap_u_vs", False)
    ui.static_mesh_import_data.set_editor_property("auto_generate_collision", True)
    ui.static_mesh_import_data.set_editor_property("import_uniform_scale", 1.0)  # convert_prop.py: 1 m tall
    mesh = run_import(os.path.join(WORK, fbx), name, ui)
    b = mesh.get_bounding_box()
    unreal.log(f"MAKE_ARENA mesh {name} size_cm={b.max.x - b.min.x:.0f},{b.max.y - b.min.y:.0f},{b.max.z - b.min.z:.0f}")


material("M_DojoBackdrop", texture("T_DojoBackdrop", True), True)
material("M_DojoFloor", texture("T_DojoFloor", False), False)
props = sorted(f for f in os.listdir(WORK) if f.startswith("SM_") and f.endswith(".fbx"))
for f in props:
    prop(f)
eal.save_directory(DEST, only_if_is_dirty=False, recursive=True)
unreal.log(f"MAKE_ARENA OK {DEST} props={len(props)}")
