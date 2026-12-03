import unreal, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def main():
    bt = unreal.load_asset("/Game/Characters/Crow/AI/BT_Crow")
    print("blackboard:", bt.get_blackboard_asset().get_name())
    root = bt.root_node
    root.set_editor_property("node_name", "Crow Brain")
    names = ["Flee", None, "Idle"]
    for i, child in enumerate(root.children):
        node = child.child_composite or child.child_task
        if names[i]:
            node.set_editor_property("node_name", names[i])
        print(i, node.get_editor_property("node_name"),
              [(d.get_editor_property("node_name"), d.get_editor_property("blackboard_key").get_editor_property("selected_key_name"), str(d.get_editor_property("flow_abort_mode"))) for d in child.decorators])
    bt.modify()

run("bt_names", main)
