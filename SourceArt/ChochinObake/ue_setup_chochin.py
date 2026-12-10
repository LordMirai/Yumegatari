"""Yumegatari - Chochin-obake setup helpers (run inside Unreal Editor 5.8).

In the Output Log, switch the console to "Python" and run e.g.
    import importlib, sys; sys.path.append(r"D:/Git/Yumegatari/SourceArt/ChochinObake"); import ue_setup_chochin as c; importlib.reload(c)
    c.import_assets(); c.build_material()
    c.place_lanterns()
"""
import unreal

SRC = r"D:/Git/Yumegatari/SourceArt/ChochinObake"
DST = "/Game/Characters/ChochinObake"
BP_PATH = DST + "/BP_ChochinObake"
MESH = DST + "/SM_ChochinObake"
MAT = DST + "/M_ChochinObake"

# Baba Yaga's patrol Target Points (labels in Map_01)
PATROL_LABELS = ["TargetPoint", "TargetPoint2", "TargetPoint3"]

at = unreal.AssetToolsHelpers.get_asset_tools()
eal = unreal.EditorAssetLibrary
mel = unreal.MaterialEditingLibrary


def _import(filename, dest_name=None):
    t = unreal.AssetImportTask()
    t.filename = SRC + "/" + filename
    t.destination_path = DST
    if dest_name:
        t.destination_name = dest_name
    t.automated = True
    t.replace_existing = True
    t.save = False
    at.import_asset_tasks([t])
    unreal.log("imported %s -> %s" % (filename, list(t.imported_object_paths)))
    return t.imported_object_paths


def import_assets():
    _import("T_ChochinObake_D.png")
    _import("T_ChochinObake_E.png")
    e = eal.load_asset(DST + "/T_ChochinObake_E")
    e.set_editor_property("srgb", False)
    e.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_GRAYSCALE)
    _import("SM_ChochinObake.obj")
    m = eal.load_asset(MESH)
    if m:
        b = m.get_bounding_box()
        unreal.log("SM_ChochinObake bounds min=%s max=%s" % (b.min, b.max))
    pass  # save from the editor UI (Save All) - python save prompts can hang


def build_material():
    if eal.does_asset_exist(MAT):
        mat = eal.load_asset(MAT)
        mel.delete_all_material_expressions(mat)
    else:
        mat = at.create_asset("M_ChochinObake", DST, unreal.Material, unreal.MaterialFactoryNew())
    D = eal.load_asset(DST + "/T_ChochinObake_D")
    E = eal.load_asset(DST + "/T_ChochinObake_E")

    td = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -700, -100)
    td.set_editor_property("texture", D)
    te = mel.create_material_expression(mat, unreal.MaterialExpressionTextureSample, -700, 200)
    te.set_editor_property("texture", E)
    te.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_GRAYSCALE)
    tint = mel.create_material_expression(mat, unreal.MaterialExpressionVectorParameter, -700, 450)
    tint.set_editor_property("parameter_name", "GlowTint")
    tint.set_editor_property("default_value", unreal.LinearColor(1.0, 0.72, 0.42, 1.0))
    inten = mel.create_material_expression(mat, unreal.MaterialExpressionScalarParameter, -700, 600)
    inten.set_editor_property("parameter_name", "GlowIntensity")
    inten.set_editor_property("default_value", 0.8)
    rough = mel.create_material_expression(mat, unreal.MaterialExpressionConstant, -300, 50)
    rough.set_editor_property("r", 0.75)

    m1 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -400, 250)
    m2 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -250, 350)
    m3 = mel.create_material_expression(mat, unreal.MaterialExpressionMultiply, -100, 400)
    mel.connect_material_expressions(td, "RGB", m1, "A")
    mel.connect_material_expressions(te, "R", m1, "B")
    mel.connect_material_expressions(m1, "", m2, "A")
    mel.connect_material_expressions(tint, "", m2, "B")
    mel.connect_material_expressions(m2, "", m3, "A")
    mel.connect_material_expressions(inten, "", m3, "B")

    mel.connect_material_property(td, "RGB", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(m3, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    mel.connect_material_property(rough, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.recompile_material(mat)

    mesh = eal.load_asset(MESH)
    if mesh:
        mesh.set_material(0, mat)
    pass  # save from the editor UI (Save All) - python save prompts can hang
    unreal.log("M_ChochinObake built")


def _actors_by_label():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return {a.get_actor_label(): a for a in sub.get_all_level_actors()}


def _ceiling_above(world, loc, max_up=800.0):
    """line trace straight up; returns hit z or None"""
    start = loc + unreal.Vector(0, 0, 50)
    end = loc + unreal.Vector(0, 0, max_up)
    hit = unreal.SystemLibrary.line_trace_single(
        world, start, end, unreal.TraceTypeQuery.TRACE_TYPE_QUERY1, False, [],
        unreal.DrawDebugTrace.NONE, True)
    if hit is None:
        return None
    h = hit.to_tuple()
    blocking = h[0]
    impact = h[5] if len(h) > 5 else None
    return impact.z if blocking and impact else None


def place_lanterns(offsets=None, hang_height=260.0):
    """Spawn one BP_ChochinObake near each of Baba Yaga's patrol points.

    Each lantern hangs just under the ceiling found above the point (or hang_height
    above the floor if no ceiling is found) and faces the centre of the patrol area.
    """
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    bp = eal.load_blueprint_class(BP_PATH)
    actors = _actors_by_label()
    pts = [actors[l].get_actor_location() for l in PATROL_LABELS if l in actors]
    if not pts:
        unreal.log_error("Patrol target points not loaded - load Baba Yaga's area in World Partition first")
        return []
    centre = unreal.Vector(sum(p.x for p in pts) / len(pts), sum(p.y for p in pts) / len(pts),
                           sum(p.z for p in pts) / len(pts))
    offsets = offsets or [unreal.Vector(0, 0, 0)] * len(pts)
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for i, (p, off) in enumerate(zip(pts, offsets)):
        loc = p + off
        ceil = _ceiling_above(world, loc)
        z = (ceil - 5.0) if ceil else (loc.z + hang_height)
        loc = unreal.Vector(loc.x, loc.y, z)
        d = centre - loc
        yaw = unreal.MathLibrary.deg_atan2(d.y, d.x) if (abs(d.x) + abs(d.y)) > 1 else 0.0
        a = sub.spawn_actor_from_class(bp, loc, unreal.Rotator(roll=0.0, pitch=0.0, yaw=yaw))
        a.set_actor_label("ChochinObake_%d" % (i + 1))
        unreal.log("placed %s at %s yaw %.0f (ceiling %s)" % (a.get_actor_label(), loc, yaw, ceil))
        out.append(a)
    return out
