"""Helper used while building the Chochin-obake (inspection + graph authoring)."""
import traceback
import unreal
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

OUT = r"D:/Git/Yumegatari/Saved/claude_out.txt"
BABA = "/Game/Characters/baba_yaga/baba_yaga_AI"


def _w(lines):
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(str(l) for l in lines))


def inspect_bp(path=BABA):
    out = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(path)
        out.append("PARENT %s" % BT.get_parent(bp))
        for g in BT.list_graphs(bp):
            out.append("=== GRAPH %s" % g.get_name())
            try:
                out.append(BT.read_graph_dsl(g))
            except Exception:
                out.append("DSL FAIL " + traceback.format_exc())
            try:
                for ni in BT.get_node_infos(BT.find_nodes(g)):
                    out.append("  NODE %s | %s" % (ni.type_id, getattr(ni, "title", "")))
            except Exception:
                out.append("NODES FAIL " + traceback.format_exc())
        out.append("=== VARS")
        try:
            out.append(str(BT.list_variables(bp)))
        except Exception:
            out.append(traceback.format_exc())
    except Exception:
        out.append(traceback.format_exc())
    _w(out)


def run(fn, *a, **k):
    """call fn and write result / traceback to OUT"""
    try:
        r = fn(*a, **k)
        _w(["OK", r])
        return r
    except Exception:
        _w(["ERR", traceback.format_exc()])


LANTERN_DIR = "/Game/Characters/ChochinObake"
LANTERN_BP = LANTERN_DIR + "/BP_ChochinObake"


def _add_comp(sds, bp, parent, cls, name):
    p = unreal.AddNewSubobjectParams(parent_handle=parent, new_class=cls, blueprint_context=bp)
    h, fail = sds.add_new_subobject(p)
    if fail and str(fail):
        raise RuntimeError("add %s failed: %s" % (name, fail))
    sds.rename_subobject(h, unreal.Text(name))
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    return lib.get_object(lib.get_data(h))


def create_lantern_bp():
    eal = unreal.EditorAssetLibrary
    if eal.does_asset_exist(LANTERN_BP):
        raise RuntimeError("BP_ChochinObake already exists")
    bp = BT.create(LANTERN_DIR, "BP_ChochinObake", unreal.Pawn.static_class())
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    handles = sds.k2_gather_subobject_data_for_blueprint(bp)
    root = handles[0]

    mesh = _add_comp(sds, bp, root, unreal.StaticMeshComponent, "Lantern")
    mesh.set_editor_property("static_mesh", eal.load_asset(LANTERN_DIR + "/SM_ChochinObake"))
    mesh.set_collision_profile_name("NoCollision")
    mesh.set_editor_property("cast_shadow", False)

    light = _add_comp(sds, bp, root, unreal.PointLightComponent, "Glow")
    light.set_editor_property("relative_location", unreal.Vector(0, 0, -38))
    light.set_editor_property("intensity", 6.0)
    light.set_editor_property("light_color", unreal.Color(r=255, g=165, b=80, a=255))
    light.set_editor_property("attenuation_radius", 650.0)
    light.set_editor_property("cast_shadows", False)

    sense = _add_comp(sds, bp, root, unreal.PawnSensingComponent, "PawnSensing")
    sense.set_editor_property("sight_radius", 1600.0)
    sense.set_editor_property("peripheral_vision_angle", 60.0)
    sense.set_editor_property("hear_noises", False)
    sense.set_editor_property("only_sense_players", True)
    sense.set_editor_property("sensing_interval", 0.25)

    BT.compile_blueprint(bp)
    cdo = BT.get_default_object(bp)
    cdo.set_editor_property("base_eye_height", -38.0)      # eye = lantern body, not above the hook
    cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)  # PawnSensing needs a controller for line of sight
    BT.compile_blueprint(bp)
    return bp


def node_types(bp_path, filters):
    bp = unreal.EditorAssetLibrary.load_asset(bp_path)
    g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
    out = []
    for f in filters:
        try:
            out.append("## %s -> %s" % (f, BT.find_node_types(g, f)[:40]))
        except Exception:
            out.append("## %s ERR %s" % (f, traceback.format_exc()))
    return out


def pins(bp_path, type_ids):
    bp = unreal.EditorAssetLibrary.load_asset(bp_path)
    g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
    out = []
    for t in type_ids:
        try:
            ni = BT.get_node_type_pins(g, t)
            out.append("## %s IN %s OUT %s" % (t, [(p.name, p.type_id) for p in ni.input_pins],
                                                [(p.name, p.type_id) for p in ni.output_pins]))
        except Exception:
            out.append("## %s ERR %s" % (t, traceback.format_exc()))
    return out


def step1():
    lines = []
    try:
        bp = create_lantern_bp()
        lines.append("BP created")
        sense = None
        lines.append("events: %s" % unreal.BlueprintEditorLibrary.find_event_graph(bp))
    except Exception:
        lines.append(traceback.format_exc())
    lines += node_types(LANTERN_BP, ["GetAllActorsOfClass", "GetAIController", "GetBlackboard",
                                     "SetValueAsObject", "Blackboard|ClearValue", "SetLightColor",
                                     "SetIntensity", "RetriggerableDelay", "GetGlow", "Glow",
                                     "PawnSensing", "ForEach"])
    _w(lines)


def _bp_comp(bp, name):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        d = lib.get_data(h)
        if str(lib.get_variable_name(d)) == name:
            return lib.get_object(d)
    raise RuntimeError("component %s not found" % name)


def step2():
    lines = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
        g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
        sense = _bp_comp(bp, "PawnSensing")
        lines.append("events %s" % BT.list_component_events(sense))
        n = BT.add_component_bound_event(sense, "OnSeePawn", g)
        lines.append("bound %s" % BT.get_node_infos([n])[0].type_id)
    except Exception:
        lines.append(traceback.format_exc())
    lines += pins(LANTERN_BP, ["Actor|GetAllActorsOfClass", "AI|GetAIController", "AI|GetBlackboard",
                               "AI|Components|Blackboard|SetValueasObject",
                               "AI|Components|Blackboard|ClearValue",
                               "Rendering|Components|Light|SetLightColor",
                               "Rendering|Components|Light|SetIntensity",
                               "Utilities|FlowControl|RetriggerableDelay", "Variables|Default|GetGlow"])
    _w(lines)


LANTERN_DSL = r'''
(event OnSeePawn(PawnSensing) (Pawn)
  ; Chochin-obake spotted the player: send every Baba Yaga after them,
  ; flare red, and keep the alert alive while we keep seeing them.
  (bind key (Utilities|String|StringToName "TargetPlayer"))
  (bind glow (Variables|Default|GetGlow))
  (bind babas (Actor|GetAllActorsOfClass :ActorClass "/Game/Characters/baba_yaga/baba_yaga_AI.baba_yaga_AI_C"))
  (for baba babas
    (AI|Components|Blackboard|SetValueasObject :self (AI|GetBlackboard :Target baba) :KeyName key :ObjectValue Pawn))
  (Rendering|Components|Light|SetLightColor :self glow :NewLightColor "(R=1.0,G=0.06,B=0.02,A=1.0)" :bSRGB true)
  (Rendering|Components|Light|SetIntensity :self glow :NewIntensity 25.0)
  (Utilities|FlowControl|RetriggerableDelay 8.0)
  (for baba babas
    (AI|Components|Blackboard|ClearValue :self (AI|GetBlackboard :Target baba) :KeyName key))
  (Rendering|Components|Light|SetLightColor :self glow :NewLightColor "(R=1.0,G=0.65,B=0.31,A=1.0)" :bSRGB true)
  (Rendering|Components|Light|SetIntensity :self glow :NewIntensity 6.0))
'''


def step3():
    lines = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
        g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
        BT.write_graph_dsl(g, LANTERN_DSL)
        lines.append("written")
        lines.append(BT.read_graph_dsl(g))
    except Exception:
        lines.append(traceback.format_exc())
    try:
        baba = unreal.EditorAssetLibrary.load_asset(BABA)
        cdo = BT.get_default_object(baba)
        lines.append("BABA TargetPlayer var = %r" % cdo.get_editor_property("TargetPlayer"))
    except Exception:
        lines.append(traceback.format_exc())
    _w(lines)


def tidy():
    lines = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
        g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
        for n in BT.find_nodes(g, entry_points_only=True):
            t = n.get_node_title().lower()
            if "beginplay" in t or "overlap" in t or "tick" in t:
                BT.delete_node(n)
                lines.append("deleted %s" % t)
        BT.arrange_nodes(BT.find_nodes(g))
        BT.compile_blueprint(bp)
        lines.append(BT.read_graph_dsl(g))
    except Exception:
        lines.append(traceback.format_exc())
    _w(lines)


def shot(name, loc, rot):
    ues = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
    ues.set_level_viewport_camera_info(unreal.Vector(*loc), unreal.Rotator(roll=0, pitch=rot[0], yaw=rot[1]))
    unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, name)


def lantern_shots():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    ls = [a for a in sub.get_all_level_actors() if a.get_actor_label().startswith("ChochinObake_")]
    out = []
    for a in ls:
        p = a.get_actor_location()
        fwd = a.get_actor_forward_vector()
        cam = (p.x + fwd.x * 350, p.y + fwd.y * 350, p.z - 170)
        yaw = a.get_actor_rotation().yaw + 180
        out.append((a.get_actor_label(), cam))
    _w(out)
    return out


def shot_lantern(i, dist=380.0, drop=200.0):
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    a = [x for x in sub.get_all_level_actors() if x.get_actor_label() == "ChochinObake_%d" % i][0]
    p = a.get_actor_location(); f = a.get_actor_forward_vector()
    cam = (p.x + f.x * dist, p.y + f.y * dist, p.z - drop)
    import math
    pitch = math.degrees(math.atan2(drop - 40, dist))
    shot("chochin_%d" % i, cam, (pitch, a.get_actor_rotation().yaw + 180))


def pie_start():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_begin_play()


def _pie_world():
    return unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()


def pie_probe(i=None):
    """optionally teleport the player under lantern i (in its view), then report Baba Yaga's blackboard"""
    out = []
    try:
        w = _pie_world()
        pawn = unreal.GameplayStatics.get_player_pawn(w, 0)
        acts = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Pawn)
        if i is not None:
            lan = [a for a in acts if a.get_class().get_name().startswith("BP_ChochinObake")]
            lan.sort(key=lambda a: a.get_name())
            a = lan[i - 1]
            p = a.get_actor_location(); f = a.get_actor_forward_vector()
            dest = unreal.Vector(p.x + f.x * 300, p.y + f.y * 300, p.z - 280)
            pawn.set_actor_location(dest, False, True)
            out.append("teleported to %s in front of %s" % (dest, a.get_name()))
        for b in acts:
            if b.get_class().get_name().startswith("baba_yaga_AI"):
                ctrl = b.get_controller(); bb = ctrl.get_component_by_class(unreal.BlackboardComponent) if ctrl else None
                out.append("%s at %s TargetPlayer=%s" % (b.get_name(), b.get_actor_location(),
                                                         bb.get_value_as_object("TargetPlayer") if bb else "no BB"))
        out.append("player at %s" % pawn.get_actor_location())
        for a in acts:
            if a.get_class().get_name().startswith("BP_ChochinObake"):
                g = a.get_component_by_class(unreal.PointLightComponent)
                out.append("%s glow=%s intensity=%s" % (a.get_name(), g.get_editor_property("light_color"), g.get_editor_property("intensity")))
    except Exception:
        out.append(traceback.format_exc())
    _w(out)


def pie_stop():
    unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).editor_request_end_play()


def fix_possess():
    bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
    cdo = BT.get_default_object(bp)
    cdo.set_editor_property("auto_possess_ai", unreal.AutoPossessAI.PLACED_IN_WORLD_OR_SPAWNED)
    cdo.set_editor_property("ai_controller_class", unreal.AIController.static_class())
    BT.compile_blueprint(bp)
    _w(["possess", cdo.get_editor_property("auto_possess_ai"), cdo.get_editor_property("ai_controller_class")])


def step_probe_mid():
    bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
    lines = []
    try:
        BT.add_object_variable  # exists?
        import inspect
        lines.append(inspect.signature(BT.add_object_variable))
    except Exception:
        lines.append(traceback.format_exc())
    lines += node_types(LANTERN_BP, ["CreateDynamicMaterialInstance", "SetVectorParameterValue",
                                     "SetScalarParameterValue", "GetLantern"])
    lines += pins(LANTERN_BP, ["Rendering|Material|CreateDynamicMaterialInstance",
                               "Rendering|Material|SetVectorParameterValue",
                               "Rendering|Material|SetScalarParameterValue"])
    _w(lines)


LANTERN_DSL2 = r'''
(event OnSeePawn(PawnSensing) (Pawn)
  ; Chochin-obake spotted the player: send every Baba Yaga after them,
  ; turn the lantern itself blood red, and keep the alert alive while we keep seeing them.
  (bind key (Utilities|String|StringToName "TargetPlayer"))
  (bind glow (Variables|Default|GetGlow))
  (bind lantern (Variables|Default|GetLantern))
  (bind babas (Actor|GetAllActorsOfClass :ActorClass "/Game/Characters/baba_yaga/baba_yaga_AI.baba_yaga_AI_C"))
  (for baba babas
    (AI|Components|Blackboard|SetValueasObject :self (AI|GetBlackboard :Target baba) :KeyName key :ObjectValue Pawn))
  (Rendering|Material|SetVectorParameterValueonMaterials :self lantern :ParameterName "GlowTint" :ParameterValue "(X=1.0,Y=0.02,Z=0.01)")
  (Rendering|Material|SetScalarParameterValueonMaterials :self lantern :ParameterName "GlowIntensity" :ParameterValue 6.0)
  (Rendering|Components|Light|SetLightColor :self glow :NewLightColor "(R=1.0,G=0.06,B=0.02,A=1.0)" :bSRGB true)
  (Rendering|Components|Light|SetIntensity :self glow :NewIntensity 40.0)
  (Utilities|FlowControl|RetriggerableDelay 8.0)
  (for baba babas
    (AI|Components|Blackboard|ClearValue :self (AI|GetBlackboard :Target baba) :KeyName key))
  (Rendering|Material|SetVectorParameterValueonMaterials :self lantern :ParameterName "GlowTint" :ParameterValue "(X=1.0,Y=0.72,Z=0.42)")
  (Rendering|Material|SetScalarParameterValueonMaterials :self lantern :ParameterName "GlowIntensity" :ParameterValue 0.8)
  (Rendering|Components|Light|SetLightColor :self glow :NewLightColor "(R=1.0,G=0.65,B=0.31,A=1.0)" :bSRGB true)
  (Rendering|Components|Light|SetIntensity :self glow :NewIntensity 6.0))
'''


def rebuild_graph():
    lines = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
        g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
        lines += pins(LANTERN_BP, ["Rendering|Material|SetVectorParameterValueonMaterials",
                                   "Rendering|Material|SetScalarParameterValueonMaterials"])
        for n in BT.find_nodes(g):
            if "OnSeePawn" not in BT.get_node_infos([n])[0].type_id:
                BT.delete_node(n)
        sense = _bp_comp(bp, "PawnSensing")
        sense.set_editor_property("peripheral_vision_angle", 85.0)   # wide cone so standing near/under it still counts
        BT.write_graph_dsl(g, LANTERN_DSL2)
        BT.arrange_nodes(BT.find_nodes(g))
        BT.compile_blueprint(bp)
        lines.append(BT.read_graph_dsl(g))
    except Exception:
        lines.append(traceback.format_exc())
    _w(lines)


def pie_look(i, dist=150.0):
    """teleport the player close in front of lantern i, aim the camera at it"""
    import math
    out = []
    try:
        w = _pie_world()
        pc = unreal.GameplayStatics.get_player_controller(w, 0)
        pawn = pc.get_controlled_pawn()
        acts = unreal.GameplayStatics.get_all_actors_of_class(w, unreal.Pawn)
        lan = sorted([a for a in acts if a.get_class().get_name().startswith("BP_ChochinObake")], key=lambda a: a.get_name())
        a = lan[i - 1]
        p = a.get_actor_location(); f = a.get_actor_forward_vector()
        dest = unreal.Vector(p.x + f.x * dist, p.y + f.y * dist, p.z - 280)
        pawn.set_actor_location(dest, False, True)
        eye = dest.z + 60
        d = unreal.Vector(p.x - dest.x, p.y - dest.y, (p.z - 35) - eye)
        yaw = math.degrees(math.atan2(d.y, d.x)); pitch = math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))
        pc.set_control_rotation(unreal.Rotator(roll=0, pitch=pitch, yaw=yaw))
        out.append("at %s pitch %.0f yaw %.0f" % (dest, pitch, yaw))
    except Exception:
        out.append(traceback.format_exc())
    _w(out)


def pie_shot(name):
    unreal.AutomationLibrary.take_high_res_screenshot(1280, 720, name)


def list_fog():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    for a in sub.get_all_level_actors():
        n = (a.get_actor_label() + " " + a.get_class().get_name()).lower()
        if "fog" in n or "mist" in n or "cloud" in n or "volumetric" in n:
            out.append("%s | %s | loc %s | scale %s | bounds %s" % (
                a.get_actor_label(), a.get_class().get_name(), a.get_actor_location(),
                a.get_actor_scale3d(), a.get_actor_bounds(False)[1]))
            for c in a.get_components_by_class(unreal.ActorComponent):
                out.append("    comp %s %s" % (c.get_name(), c.get_class().get_name()))
    _w(out or ["no fog actors found"])


def inspect_fog():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    out = []
    try:
        a = [x for x in sub.get_all_level_actors() if x.get_actor_label() == "BlockingFog"][0]
        out.append("class %s rot %s" % (a.get_class().get_path_name(), a.get_actor_rotation()))
        box = a.get_component_by_class(unreal.BoxComponent)
        out.append("box extent %s rel %s scale %s" % (box.get_editor_property("box_extent"), box.get_editor_property("relative_location"), box.get_editor_property("relative_scale3d")))
        ns = a.get_component_by_class(unreal.NiagaraComponent)
        out.append("ns asset %s rel %s scale %s" % (ns.get_asset().get_path_name() if ns.get_asset() else None,
                   ns.get_editor_property("relative_location"), ns.get_editor_property("relative_scale3d")))
        try:
            ovr = ns.get_editor_property("override_parameters")
            out.append("override params %s" % ovr)
        except Exception:
            out.append(traceback.format_exc())
        bp = unreal.EditorAssetLibrary.load_asset(a.get_class().get_path_name().rsplit(".", 1)[0])
        for g in BT.list_graphs(bp):
            out.append("== %s\n%s" % (g.get_name(), BT.read_graph_dsl(g)))
        out.append("vars %s" % BT.list_variables(bp))
        for v in BT.list_variables(bp):
            try:
                out.append("  %s = %s" % (v, a.get_editor_property(v)))
            except Exception:
                pass
    except Exception:
        out.append(traceback.format_exc())
    _w(out)


def _fog():
    sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    return [x for x in sub.get_all_level_actors() if x.get_actor_label() == "BlockingFog"][0]


def fog_shot(name, back=2600.0, side=0.0, up=250.0):
    a = _fog()
    ns = a.get_component_by_class(unreal.NiagaraComponent)
    c = ns.get_world_location()
    f = a.get_actor_forward_vector(); r = a.get_actor_right_vector()
    cam = (c.x - f.x * back + r.x * side, c.y - f.y * back + r.y * side, c.z + up)
    import math
    yaw = math.degrees(math.atan2(c.y - cam[1], c.x - cam[0]))
    shot(name, cam, (-3.0, yaw))
    _w(["ns world %s cam %s" % (c, cam)])


def fog_scale(y=1.35, z=1.35, x=1.0):
    a = _fog()
    ns = a.get_component_by_class(unreal.NiagaraComponent)
    a.modify(); ns.modify()
    ns.set_editor_property("relative_scale3d", unreal.Vector(x, y, z))
    ns.reinitialize_system()
    _w(["scaled NS_BridgeFog to %s" % ns.get_editor_property("relative_scale3d")])


def niagara_dump():
    out = []
    def tryit(label, f):
        try:
            out.append("%s: %s" % (label, f()))
        except Exception as e:
            out.append("%s: ERR %s" % (label, e))
    ns = _fog().get_component_by_class(unreal.NiagaraComponent)
    s = ns.get_asset()
    tryit("REG", lambda: [m for m in dir(unreal.ToolsetRegistrySubsystem) if not m.startswith('_')])
    tryit("LIB", lambda: [m for m in dir(unreal.ToolsetLibrary) if not m.startswith('_')])
    tryit("SYSDIR", lambda: [m for m in dir(s) if not m.startswith('_')])
    tryit("emitter_handles", lambda: s.get_editor_property("emitter_handles"))
    tryit("NCDIR", lambda: [m for m in dir(ns) if 'variable' in m or 'param' in m.lower()])
    import toolset_registry, pkgutil
    tryit("TR", lambda: [m.name for m in pkgutil.iter_modules(toolset_registry.__path__)])
    from toolset_registry import _registry_interface as ri
    tryit("RI", lambda: [m for m in dir(ri) if not m.startswith('__')])
    _w(out)


def dump_src():
    import inspect
    from toolset_registry import _registry_interface as ri
    out = [inspect.getsource(ri)]
    try:
        from toolset_registry._asyncio import editor_event_loop_manager as em, run_on_loop as rl
        out.append(inspect.getsource(em)); out.append(inspect.getsource(rl))
    except Exception:
        out.append(traceback.format_exc())
    _w(out)


_PENDING = {}
NS_PATH = "/Game/FirstPuzzle/NS_BridgeFog.NS_BridgeFog"


def tool(full, args):
    import json
    ts, tn = full.rsplit(".", 1)
    r = unreal.ToolsetRegistry.execute_tool(ts, tn, json.dumps(args))
    _PENDING[full] = r
    return poll()


def poll():
    out = []
    for k, r in list(_PENDING.items()):
        if r.is_complete:
            out.append("== %s\nERR %s\nVAL %s" % (k, r.error, r.value))
            del _PENDING[k]
        else:
            out.append("== %s pending" % k)
    if out:
        _w(out)
    return out


SYS = "NiagaraToolsets.NiagaraToolset_System."


def fog_summary():
    tool(SYS + "GetSystemSummary", {"system": {"refPath": NS_PATH}})


def emitter_values(emitter):
    tool(SYS + "GetEmitterInputValues", {"emitterRef": {"system": {"refPath": NS_PATH}, "emitterName": emitter,
         "scriptName": "", "moduleName": "", "rendererIndex": -1, "inputNameStack": []}})


def _ref(script, module, inp):
    return {"system": {"refPath": NS_PATH}, "emitterName": "Fountain", "scriptName": script,
            "moduleName": module, "rendererIndex": -1, "inputNameStack": [inp]}


def get_input(script, module, inp):
    tool(SYS + "GetStackInputData", {"stackInputRef": _ref(script, module, inp)})


def set_input(script, module, inp, struct, value):
    tool(SYS + "SetStackInputData", {"stackInputRef": _ref(script, module, inp),
                                     "inputData": {"struct": {"refPath": struct}, "value": value}})


def emitter_topology():
    tool(SYS + "GetEmitterTopology", {"emitterRef": {"system": {"refPath": NS_PATH}, "emitterName": "Fountain",
         "scriptName": "", "moduleName": "", "rendererIndex": -1, "inputNameStack": []}})


def layout_lantern():
    out = []
    try:
        bp = unreal.EditorAssetLibrary.load_asset(LANTERN_BP)
        g = unreal.BlueprintEditorLibrary.find_event_graph(bp)
        ge = unreal.BlueprintGraphEditor.get_graph_editor(g)
        nodes = list(ge.list_all_nodes())
        info = {n: BT.get_node_infos([n])[0] for n in nodes}
        EX = "Exec"

        def is_exec(n):
            ni = info[n]
            return any(p.type_id == EX for p in list(ni.input_pins) + list(ni.output_pins))

        def exec_out(n, name=None):
            for p in info[n].output_pins:
                if p.type_id == EX and (name is None or p.name == name) and p.connected_pins:
                    return p.connected_pins[0].node
            return None

        entry = [n for n in nodes if "OnSeePawn" in info[n].type_id][0]
        chain, branch = [], {}
        n = entry
        seen = set()
        while n is not None and n not in seen:
            seen.add(n); chain.append(n)
            names = [p.name for p in info[n].output_pins if p.type_id == EX]
            lb = [x for x in names if "loop" in x.lower()]
            cp = [x for x in names if "complete" in x.lower()]
            if lb and cp:
                branch[n] = exec_out(n, lb[0])
                n = exec_out(n, cp[0])
            else:
                n = exec_out(n)
        out.append("chain %s" % [info[c].type_id for c in chain])

        for cn in list(ge.list_comment_nodes()):
            ge.remove_comment_node(cn)
        placed = set()
        COLW, ROWH = 400, 760
        rows = [chain[0:3], chain[3:8], chain[8:]]
        members = {0: [], 1: [], 2: []}

        def place_inputs(n, x, y, r):
            k = 0
            for p in info[n].input_pins:
                if p.type_id == EX:
                    continue
                for c in p.connected_pins:
                    src = c.node
                    if src in placed or is_exec(src):
                        continue
                    placed.add(src)
                    members[r].append(src)
                    BT.set_node_position(src, unreal.IntPoint(x - 40, y + 250 + k * 110))
                    k += 1

        for r, row in enumerate(rows):
            for i, n in enumerate(row):
                x, y = i * COLW, r * ROWH
                placed.add(n); members[r].append(n)
                BT.set_node_position(n, unreal.IntPoint(x, y))
                place_inputs(n, x, y, r)
                if n in branch and branch[n]:
                    bn = branch[n]
                    placed.add(bn); members[r].append(bn)
                    BT.set_node_position(bn, unreal.IntPoint(x + 380, y + 330))
                    place_inputs(bn, x + 380, y + 330, r)
        titles = ["1. Lantern sees the player -> send every Baba Yaga after them (writes her TargetPlayer blackboard key)",
                  "2. Flare blood red (lantern body + light). 3. RetriggerableDelay: fires again every sensing tick while it sees you, so the 8 s only counts after it loses you",
                  "4. Lost the player for 8 s -> clear Baba Yaga's TargetPlayer and go back to warm orange"]
        for r in range(3):
            ge.add_comment_to_nodes(titles[r], members[r])
        BT.compile_blueprint(bp)
        out.append("done")
    except Exception:
        out.append(traceback.format_exc())
    _w(out)
