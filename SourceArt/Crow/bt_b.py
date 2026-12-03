"""BT step B: perception on the controller, logic for tasks/service/controller/body, compile everything."""
import unreal, sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
import crow_graphs; importlib.reload(crow_graphs)
import bt_graphs; importlib.reload(bt_graphs)
import build_b; importlib.reload(build_b)
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

AI = "/Game/Characters/Crow/AI"
BPF = "/Game/Characters/Crow/Blueprints"
results = []

LITNAME = None

def write(graph, label, code):
    global LITNAME
    import re
    if LITNAME is None:
        cands = [t for t in BT.find_node_types(graph, "MakeLiteralName") if t.endswith("MakeLiteralName")]
        print("literal name node:", cands)
        LITNAME = cands[0]
    code = re.sub(r':KeyName "(\w+)"', lambda m: f':KeyName ({LITNAME} "{m.group(1)}")', code)
    ok = build_b.write(graph, label, code)
    results.append((label, ok))
    return ok

def ensure_vars(bp, pairs):
    have = build_b.var_names(bp)
    for n, t in pairs:
        if n not in have:
            BT.add_variable(bp, n, t)

def setup_perception(ctrl):
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    handles = sds.k2_gather_subobject_data_for_blueprint(ctrl)
    comp = None
    for h in handles:
        o = lib.get_object(lib.get_data(h))
        if isinstance(o, unreal.AIPerceptionComponent):
            comp = o
    if comp is None:
        params = unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=unreal.AIPerceptionComponent, blueprint_context=ctrl)
        h, fail = sds.add_new_subobject(params)
        sds.rename_subobject(h, unreal.Text("Perception"))
        comp = lib.get_object(lib.get_data(h))
    sight_cls = unreal.load_class(None, "/Script/AIModule.AISenseConfig_Sight")
    sight = unreal.new_object(sight_cls, outer=comp)
    vals = {"sight_radius": 1500.0, "lose_sight_radius": 1800.0, "peripheral_vision_angle_degrees": 110.0, "max_age": 2.0}
    for k, v in vals.items():
        try:
            sight.set_editor_property(k, v)
        except Exception as e:
            print("  sight prop", k, "->", str(e)[:120])
    try:
        f = sight.get_editor_property("detection_by_affiliation")
        f.set_editor_property("detect_enemies", True); f.set_editor_property("detect_neutrals", True); f.set_editor_property("detect_friendlies", True)
        sight.set_editor_property("detection_by_affiliation", f)
    except Exception as e:
        print("  affiliation ->", str(e)[:160])
    try:
        comp.set_editor_property("senses_config", [sight])
        comp.set_editor_property("dominant_sense", sight_cls)
    except Exception as e:
        print("  senses_config ->", str(e)[:200])
    cfg = comp.get_editor_property("senses_config")
    print("perception:", comp.get_name(), "senses:", [(c.get_class().get_name(), c.get_editor_property("sight_radius")) for c in cfg])

def main():
    crow = unreal.load_asset(f"{BPF}/BP_CrowAgent")
    ctrl = unreal.load_asset(f"{BPF}/BP_CrowAIController")

    # ---- body: pecking now comes from the tree
    write(BT.get_graph(crow, "EventGraph"), "body EventGraph", crow_graphs.CROW_EVENTS)
    BT.compile_blueprint(crow)

    # ---- controller: perception + run tree
    setup_perception(ctrl)
    write(BT.get_graph(ctrl, "EventGraph"), "ctrl EventGraph", bt_graphs.CTRL_EVENTS)
    for old in ("ChoosePerch", "RealmChanged"):
        if old in [str(g.get_name()) for g in BT.list_graphs(ctrl)]:
            for fn in ("remove_function_graph", "remove_function", "delete_function_graph", "remove_graph"):
                if hasattr(BT, fn):
                    try:
                        getattr(BT, fn)(ctrl, old); print("removed old ctrl fn", old); break
                    except Exception as e:
                        print("remove", old, fn, str(e)[:100])
    BT.compile_blueprint(ctrl)

    # ---- service
    svc = unreal.load_asset(f"{AI}/BTS_Crow_Sense")
    ensure_vars(svc, bt_graphs.SERVICE_VARS)
    BT.compile_blueprint(svc)
    for name, (params, code) in bt_graphs.SERVICE_FUNCS.items():
        write(build_b.ensure_fn(svc, name, params), f"service fn {name}", code)
    write(BT.get_graph(svc, "EventGraph"), "service EventGraph", bt_graphs.SERVICE_EVENTS)
    BT.compile_blueprint(svc)
    cdo = BT.get_default_object(svc)
    try:
        cdo.set_editor_property("interval", 0.2); cdo.set_editor_property("random_deviation", 0.05)
        cdo.set_editor_property("node_name", "Crow Senses")
    except Exception as e:
        print("service cdo:", str(e)[:150])

    # ---- tasks
    names = {"BTT_Crow_TakeOff": "Take Off", "BTT_Crow_Circle": "Circle", "BTT_Crow_FindPerch": "Find Safe Perch",
             "BTT_Crow_Land": "Land", "BTT_Crow_Watch": "Watch Player", "BTT_Crow_Peck": "Peck", "BTT_Crow_IdleWait": "Idle Wait"}
    for tname, (vars_, code) in bt_graphs.TASKS.items():
        t = unreal.load_asset(f"{AI}/{tname}")
        ensure_vars(t, vars_)
        BT.compile_blueprint(t)
        write(BT.get_graph(t, "EventGraph"), f"task {tname}", code)
        BT.compile_blueprint(t)
        try:
            BT.get_default_object(t).set_editor_property("node_name", names[tname])
        except Exception as e:
            print("task cdo:", str(e)[:120])

    for p in [f"{BPF}/BP_CrowAgent", f"{BPF}/BP_CrowAIController", f"{AI}/BTS_Crow_Sense"] + [f"{AI}/{t}" for t in bt_graphs.TASKS]:
        bp = unreal.load_asset(p)
        try:
            BT.compile_blueprint(bp, warnings_as_errors=False)
            st = "ok"
        except Exception as e:
            st = f"COMPILE ERROR {str(e)[:300]}"
        print("compile", bp.get_name(), st)
    unreal.EditorAssetLibrary.save_directory("/Game/Characters/Crow", only_if_is_dirty=False, recursive=True)
    print("FAILED GRAPHS:", [l for l, ok in results if not ok])

if __name__ == "__main__":
    run("bt_b", main)
