"""Creates M_Glow (see make_glow) and /Game/Karateka/Effects/M_HitEffect, the material of AHitEffect: unlit
translucent burst on one square.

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



def make_glow():
    """M_Glow: soft round light, additive; parameters Color, Strength. Used by the mega_sword hand trail."""
    path = f"{PATH}/M_Glow"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    m = unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Glow", PATH, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property("two_sided", True)

    def n(cls, x, y, **props):
        e = lib.create_material_expression(m, cls, x, y)
        for k, v in props.items():
            e.set_editor_property(k, v)
        return e

    uv_ = n(unreal.MaterialExpressionTextureCoordinate, -900, 0)
    inp = unreal.CustomInput()
    inp.set_editor_property("input_name", "UV")
    ball = n(unreal.MaterialExpressionCustom, -650, 0, description="Ball", inputs=[inp],
             output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT1,
             code="float r = saturate(1 - length(UV * 2 - 1)); return r * r;")
    # white only in the core, so the light keeps its colour on bright backgrounds
    core_ = n(unreal.MaterialExpressionPower, -500, -100, const_exponent=3.0)
    col = n(unreal.MaterialExpressionVectorParameter, -650, -300, parameter_name="Color",
            default_value=unreal.LinearColor(0.3, 0.7, 1.0, 1.0))
    hot = n(unreal.MaterialExpressionConstant3Vector, -650, -450, constant=unreal.LinearColor(1.0, 1.0, 1.0, 1.0))
    strength = n(unreal.MaterialExpressionScalarParameter, -650, 200, parameter_name="Strength", default_value=1.0)
    blend = n(unreal.MaterialExpressionLinearInterpolate, -350, -250)
    alpha_ = n(unreal.MaterialExpressionMultiply, -350, 100)
    wires = [
        lib.connect_material_expressions(uv_, "", ball, "UV"),
        lib.connect_material_expressions(col, "", blend, "A"),
        lib.connect_material_expressions(hot, "", blend, "B"),
        lib.connect_material_expressions(ball, "", core_, "Base"),
        lib.connect_material_expressions(core_, "", blend, "Alpha"),
        lib.connect_material_expressions(ball, "", alpha_, "A"),
        lib.connect_material_expressions(strength, "", alpha_, "B"),
        lib.connect_material_property(blend, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR),
        lib.connect_material_property(alpha_, "", unreal.MaterialProperty.MP_OPACITY)]
    errs = lib.recompile_material(m)
    for e in errs:
        unreal.log_error(f"MAKE_FX glow shader: {e}")
    return all(wires) and not errs and unreal.EditorAssetLibrary.save_asset(path, only_if_is_dirty=False)


glow_ok = make_glow()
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
if glow_ok and ok and not errors and unreal.EditorAssetLibrary.save_asset(full, only_if_is_dirty=False):
    unreal.log("MAKE_FX OK " + full)
else:
    unreal.log_error("MAKE_FX FAIL")
