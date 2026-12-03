import unreal, sys, os, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
import bt_graphs; importlib.reload(bt_graphs)
import bt_b; importlib.reload(bt_b)
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

def main():
    ctrl = unreal.load_asset("/Game/Characters/Crow/Blueprints/BP_CrowAIController")
    g = BT.get_graph(ctrl, "EventGraph")
    deleted = 0
    for n in BT.find_nodes(g):
        info = BT._get_node_info(n)
        tid = str(getattr(info, "type_id", ""))
        if tid.startswith("AddEvent|"):
            continue
        BT.delete_node(n); deleted += 1
    print("deleted", deleted, "nodes")
    bt_b.write(g, "ctrl EventGraph", bt_graphs.CTRL_EVENTS)
    BT.compile_blueprint(ctrl)
    print(BT.read_graph_dsl(g))
    print("nodes now:", len(BT.find_nodes(g)))
    unreal.EditorAssetLibrary.save_asset(ctrl.get_path_name(), only_if_is_dirty=False)

run("bt_fixctrl", main)
