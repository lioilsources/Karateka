"""Creates /Game/Karateka/Effects/M_HitEffect, the material of AHitEffect: unlit translucent burst on one square.

Run through ue.sh fx (UnrealEditor-Cmd -run=pythonscript). Parameters: Color, Age (0 = contact, 1 = gone).
Prints MAKE_FX OK on success.
"""
import unreal

PATH = "/Game/Karateka/Effects"
NAME = "M_HitEffect"
full = f"{PATH}/{NAME}"
lib = unreal.MaterialEditingLibrary

# x = white core, y = opacity. Eight spikes, the centre opens while the burst fades.
CODE = """
float2 p = UV * 2 - 1;
float r = length(p);
float a = atan2(p.y, p.x);
float spike = pow(abs(cos(a * 4)), 6);
float edge = lerp(0.42, 0.97, spike);
float body = 1 - smoothstep(edge - 0.18, edge, r);
float hole = smoothstep(Age * 0.75 - 0.15, Age * 0.75 + 0.05, r);
float core = 1 - smoothstep(0.12, 0.38, r);
return float2(core, body * hole * (1 - Age * Age * 0.8));
"""

if unreal.EditorAssetLibrary.does_asset_exist(full):
    unreal.EditorAssetLibrary.delete_asset(full)
mat = unreal.AssetToolsHelpers.get_asset_tools().create_asset(NAME, PATH, unreal.Material, unreal.MaterialFactoryNew())
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided", True)


def node(cls, x, y, **props):
    n = lib.create_material_expression(mat, cls, x, y)
    for k, v in props.items():
        n.set_editor_property(k, v)
    return n


def custom_input(name):
    i = unreal.CustomInput()
    i.set_editor_property("input_name", name)
    return i


uv = node(unreal.MaterialExpressionTextureCoordinate, -900, 0)
age = node(unreal.MaterialExpressionScalarParameter, -900, 150, parameter_name="Age", default_value=0.0)
color = node(unreal.MaterialExpressionVectorParameter, -500, -250, parameter_name="Color",
             default_value=unreal.LinearColor(1.0, 0.22, 0.02, 1.0))
white = node(unreal.MaterialExpressionConstant3Vector, -500, -400, constant=unreal.LinearColor(1.0, 0.9, 0.6, 1.0))
burst = node(unreal.MaterialExpressionCustom, -650, 50, code=CODE, description="Burst",
             output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT2, inputs=[custom_input("UV"), custom_input("Age")])
core = node(unreal.MaterialExpressionComponentMask, -400, 0, r=True, g=False, b=False, a=False)
alpha = node(unreal.MaterialExpressionComponentMask, -400, 120, r=False, g=True, b=False, a=False)
mix = node(unreal.MaterialExpressionLinearInterpolate, -200, -200)
P = unreal.MaterialProperty
ok = all([
    lib.connect_material_expressions(uv, "", burst, "UV"),
    lib.connect_material_expressions(age, "", burst, "Age"),
    lib.connect_material_expressions(burst, "", core, ""),
    lib.connect_material_expressions(burst, "", alpha, ""),
    lib.connect_material_expressions(color, "", mix, "A"),
    lib.connect_material_expressions(white, "", mix, "B"),
    lib.connect_material_expressions(core, "", mix, "Alpha"),
    lib.connect_material_property(mix, "", P.MP_EMISSIVE_COLOR),
    lib.connect_material_property(alpha, "", P.MP_OPACITY),
])
errors = lib.recompile_material(mat)  # needs a renderer: -AllowCommandletRendering, not -nullrhi
for e in errors:
    unreal.log_error(f"MAKE_FX shader: {e}")
if ok and not errors and unreal.EditorAssetLibrary.save_asset(full, only_if_is_dirty=False):
    unreal.log("MAKE_FX OK " + full)
else:
    unreal.log_error("MAKE_FX FAIL")
