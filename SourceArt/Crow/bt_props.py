"""Set decorator conditions on the BT (runtime node objects == editor node instances) and select BB_Crow in the Content Browser."""
import unreal, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def setp(obj, name, val):
    try:
        obj.set_editor_property(name, val); return "ok"
    except Exception as e:
        return f"FAIL {str(e)[:160]}"

def main():
    bt = unreal.load_asset("/Game/Characters/Crow/AI/BT_Crow")
    print("bt blackboard:", bt.get_blackboard_asset())
    root = bt.root_node
    print("root:", root.get_class().get_name() if root else None)
    if not root:
        return
    for i, child in enumerate(root.children):
        node = child.child_composite or child.child_task
        nname = node.get_editor_property("node_name")
        print(f"child {i}: {node.get_class().get_name()} '{nname}' decorators={[d.get_class().get_name() for d in child.decorators]}")
        for d in child.decorators:
            if d.get_class().get_name() != "BTDecorator_Blackboard":
                continue
            if i == 0:
                key, abort, label = "ShouldFlee", unreal.BTFlowAbortMode.LOWER_PRIORITY, "Should Flee?"
            else:
                key, abort, label = "IsAlert", unreal.BTFlowAbortMode.BOTH, "Sees Player?"
            sel = d.get_editor_property("blackboard_key")
            print("   selector fields:", [p for p in dir(sel) if not p.startswith("_")][:30])
            print("   set key name:", setp(sel, "selected_key_name", key))
            print("   set key type:", setp(sel, "selected_key_type", unreal.load_class(None, "/Script/AIModule.BlackboardKeyType_Bool")))
            print("   write selector:", setp(d, "blackboard_key", sel))
            print("   abort:", setp(d, "flow_abort_mode", abort), "label:", setp(d, "node_name", label))
            s2 = d.get_editor_property("blackboard_key")
            print("   readback:", s2.get_editor_property("selected_key_name"), d.get_editor_property("flow_abort_mode"))
    for s in root.services:
        print("service:", s.get_class().get_name(), s.get_editor_property("node_name"))
    bt.modify()
    unreal.EditorAssetLibrary.sync_browser_to_objects(["/Game/Characters/Crow/AI/BB_Crow"])

run("bt_props", main)
