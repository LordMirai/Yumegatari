"""Read-only probe of the game's dialogue system."""
import unreal, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

D = "/Game/CustomStuff/Blueprints/Systems/Dialogue"
EAL = unreal.EditorAssetLibrary

def dump_bp(path, max_chars=6000):
    bp = unreal.load_asset(path)
    print("\n" + "=" * 20, path)
    try:
        print("parent:", unreal.BlueprintEditorLibrary.get_blueprint_parent_class(bp).get_name())
    except Exception:
        pass
    try:
        print("vars:", [(str(v.name), str(getattr(v, 'type', ''))) for v in BT.list_variables(bp)])
    except Exception as e:
        print("vars err", e)
    try:
        print("dispatchers:", BT.list_event_dispatchers(bp))
    except Exception:
        pass
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    try:
        for h in sds.k2_gather_subobject_data_for_blueprint(bp):
            o = lib.get_object(lib.get_data(h))
            if o:
                print("  comp", o.get_name(), o.get_class().get_name())
    except Exception:
        pass
    for g in BT.list_graphs(bp):
        try:
            txt = BT.read_graph_dsl(g)
        except Exception as e:
            txt = f"(err {e})"
        print(f"--- graph {g.get_name()}\n{txt[:max_chars]}")

def main():
    for a in EAL.list_assets(D, recursive=True):
        print("asset", a, EAL.find_asset_data(a).asset_class_path.asset_name)
    for s in ("S_DialogueLine", "S_DialogueNode", "S_DialogueOption"):
        st = unreal.load_asset(f"{D}/{s}")
        try:
            print(s, "fields:", [str(p) for p in unreal.ToolsetLibrary.list_struct_properties(st)] if hasattr(unreal.ToolsetLibrary, "list_struct_properties") else "")
        except Exception as e:
            print(s, "fields err", e)
    for p in [f"{D}/PDA_DialogueTree", f"{D}/C_DialogueManager", f"{D}/C_DialogueReceiver", f"{D}/BP_DialogueTrigger", f"{D}/BP_TestDialogueActor"]:
        dump_bp(p, 9000)
    # data asset content
    for da in [f"{D}/Conversations/DA_IntroDialogue", "/Game/CustomStuff/Blueprints/Agents/StoneHopper/DA_SteppingStoneBlocked"]:
        a = unreal.load_asset(da)
        print("\n=== DA", da, a.get_class().get_name())
        try:
            print(unreal.ToolsetLibrary.get_object_properties(a, [])[:4000])
        except Exception as e:
            print("props err", e)
            for n in dir(a):
                pass
    # where is the dialogue manager component used?
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    for target in (f"{D}/C_DialogueManager", f"{D}/C_DialogueReceiver", f"{D}/PDA_DialogueTree"):
        refs = reg.get_referencers(target, unreal.AssetRegistryDependencyOptions())
        print("referencers of", target, ":", [str(r) for r in refs] if refs else refs)
    # how the stone hopper starts its 'blocked' dialogue
    dump_bp("/Game/CustomStuff/Blueprints/Agents/StoneHopper/BP_SteppingStone", 5000)

run("probe_dialog", main)
