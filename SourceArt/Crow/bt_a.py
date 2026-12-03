"""BT step A: create Blackboard + Behavior Tree + empty task/service Blueprints, and probe node IDs."""
import unreal, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

AI = "/Game/Characters/Crow/AI"
EAL = unreal.EditorAssetLibrary
TASKS = ["BTT_Crow_TakeOff", "BTT_Crow_Circle", "BTT_Crow_FindPerch", "BTT_Crow_Land", "BTT_Crow_Watch", "BTT_Crow_Peck", "BTT_Crow_IdleWait"]

def asset_tools():
    return unreal.AssetToolsHelpers.get_asset_tools()

def make_blackboard():
    p = f"{AI}/BB_Crow"
    bb = unreal.load_asset(p) if EAL.does_asset_exist(p) else asset_tools().create_asset("BB_Crow", AI, unreal.BlackboardData, unreal.BlackboardDataFactory())
    K = lambda n: unreal.load_class(None, f"/Script/AIModule.BlackboardKeyType_{n}")
    wanted = [("SelfActor", K("Object"), unreal.Actor), ("TargetActor", K("Object"), unreal.Actor),
              ("ThreatLocation", K("Vector"), None), ("PerchLocation", K("Vector"), None),
              ("HomeLocation", K("Vector"), None), ("IsAlert", K("Bool"), None),
              ("ShouldFlee", K("Bool"), None)]
    keys = list(bb.get_editor_property("keys"))
    have = {str(k.get_editor_property("entry_name")) for k in keys}
    for name, ktype, base in wanted:
        if name in have:
            continue
        e = unreal.BlackboardEntry()
        e.set_editor_property("entry_name", name)
        kt = unreal.new_object(ktype, outer=bb)
        e.set_editor_property("key_type", kt)
        keys.append(e)
    bb.set_editor_property("keys", keys)
    EAL.save_asset(p, only_if_is_dirty=False)
    print("BB keys:", [(str(k.get_editor_property("entry_name")), k.get_editor_property("key_type").get_class().get_name()) for k in bb.get_editor_property("keys")])
    return bb

def main():
    bb = make_blackboard()
    p = f"{AI}/BT_Crow"
    bt = unreal.load_asset(p) if EAL.does_asset_exist(p) else asset_tools().create_asset("BT_Crow", AI, unreal.BehaviorTree, unreal.BehaviorTreeFactory())
    bt.set_editor_property("blackboard_asset", bb)
    EAL.save_asset(p, only_if_is_dirty=False)
    print("BT blackboard:", bt.get_blackboard_asset())

    for t in TASKS:
        if not EAL.does_asset_exist(f"{AI}/{t}"):
            BT.create(AI, t, unreal.BTTask_BlueprintBase.static_class())
    if not EAL.does_asset_exist(f"{AI}/BTS_Crow_Sense"):
        BT.create(AI, "BTS_Crow_Sense", unreal.BTService_BlueprintBase.static_class())

    task = unreal.load_asset(f"{AI}/BTT_Crow_TakeOff")
    g = BT.get_graph(task, "EventGraph")
    print("task events:", [str(e.name) for e in BT.list_events(task)])
    for q in ["AddEvent|", "FinishExecute", "FinishAbort", "SetValueAs", "GetValueAs", "GetBlackboard", "AI|", "CastToBP_CrowAgent", "BPCrowAgent|Get", "BPCrowAgent|Set", "BPCrowAgent|Flee", "BPCrowAgent|Start", "BPCrowAgent|SetAnim"]:
        print(f"## {q}:", BT.find_node_types(g, q)[:40])
    for t in ["Class|BlackboardComponent|SetValueAsBool", "Class|BlackboardComponent|GetValueAsVector", "AI|GetBlackboard"]:
        try:
            ni = BT.get_node_type_pins(g, t)
            print(f"## PINS {t}: in={[(p.name, p.type_id) for p in ni.input_pins]} out={[(p.name, p.type_id) for p in ni.output_pins]}")
        except Exception as e:
            print(f"## PINS {t}: ERR {str(e)[:200]}")
    svc = unreal.load_asset(f"{AI}/BTS_Crow_Sense")
    print("service events:", [str(e.name) for e in BT.list_events(svc)])
    ctrl = unreal.load_asset("/Game/Characters/Crow/Blueprints/BP_CrowAIController")
    cg = BT.get_graph(ctrl, "EventGraph")
    print("ctrl events:", [str(e.name) for e in BT.list_events(ctrl)][:80])
    for q in ["RunBehaviorTree", "Perception", "OnTargetPerceptionUpdated", "AIStimulus", "SuccessfullySensed", "BreakAIStimulus", "GetBlackboard", "UseBlackboard"]:
        print(f"## [ctrl] {q}:", BT.find_node_types(cg, q)[:30])
    print("component-event fn:", [m for m in dir(BT) if "component" in m.lower()])

run("bt_a", main)
