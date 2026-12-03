"""Crow warning dialogue: DA_CrowWarning asset, dialogue receiver + scare counter on the crow, trigger in the Crow Senses service."""
import unreal, sys, os, json, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
import bt_graphs; importlib.reload(bt_graphs)
import bt_b; importlib.reload(bt_b)
import build_b
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

EAL = unreal.EditorAssetLibrary
DA = "/Game/Characters/Crow/AI/DA_CrowWarning"
TEMPLATE = "/Game/CustomStuff/Blueprints/Agents/StoneHopper/DA_SteppingStoneBlocked"
DATA = {"Entry Node ID": "Start",
        "Nodes": {"Start": {"lines": [{"speaker Name": "Crow", "subtitle": "", "dialogue Text": "Beware the Baba Yaga", "sound": "None"}],
                            "choices": [], "next node Id": "EndConversation", "node Event Tag": {"tagName": "None"}}}}

def main():
    # 1) dialogue asset, made from an existing one so it has the right class/structure
    da = unreal.load_asset(DA) if EAL.does_asset_exist(DA) else EAL.duplicate_asset(TEMPLATE, DA)
    res = unreal.ToolsetLibrary.set_object_properties(da, json.dumps(DATA))
    print("set DA:", res)
    print("DA now:", unreal.ToolsetLibrary.get_object_properties(da, ["Entry Node ID", "Nodes"]))
    EAL.save_asset(DA, only_if_is_dirty=False)

    # 2) crow: scare counter + dialogue receiver component pointing at the asset
    crow = unreal.load_asset("/Game/Characters/Crow/Blueprints/BP_CrowAgent")
    if "ScareCount" not in build_b.var_names(crow):
        BT.add_variable(crow, "ScareCount", "int")
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    handles = sds.k2_gather_subobject_data_for_blueprint(crow)
    rec_cls = unreal.load_asset("/Game/CustomStuff/Blueprints/Systems/Dialogue/C_DialogueReceiver").generated_class()
    comp = None
    for h in handles:
        o = lib.get_object(lib.get_data(h))
        if o and o.get_class() == rec_cls:
            comp = o
    if comp is None:
        h, fail = sds.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=handles[0], new_class=rec_cls, blueprint_context=crow))
        sds.rename_subobject(h, unreal.Text("DialogueReceiver"))
        comp = lib.get_object(lib.get_data(h))
    print("receiver:", comp.get_name(), unreal.ToolsetLibrary.set_object_properties(comp, json.dumps({"Dialogue Tree": {"refPath": DA + ".DA_CrowWarning"}})))
    print("receiver tree:", unreal.ToolsetLibrary.get_object_properties(comp, ["Dialogue Tree"]))
    BT.compile_blueprint(crow)

    # 3) service: count player scares, trigger the warning on the 2nd
    svc = unreal.load_asset("/Game/Characters/Crow/AI/BTS_Crow_Sense")
    ok = bt_b.write(BT.get_graph(svc, "EventGraph"), "service EventGraph", bt_graphs.SERVICE_EVENTS)
    BT.compile_blueprint(svc)
    print("service ok:", ok)
    for p in ("/Game/Characters/Crow/Blueprints/BP_CrowAgent", "/Game/Characters/Crow/AI/BTS_Crow_Sense", DA):
        EAL.save_asset(p, only_if_is_dirty=False)

run("dlg_a", main)
