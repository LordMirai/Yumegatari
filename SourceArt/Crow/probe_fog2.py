import unreal, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

def main():
    bp = unreal.load_asset("/Game/FirstPuzzle/BlockingFog")
    print("parent:", unreal.BlueprintEditorLibrary.get_blueprint_parent_class(bp) if hasattr(unreal, "BlueprintEditorLibrary") else "?")
    print("vars:", [str(v.name) if hasattr(v, "name") else str(v) for v in BT.list_variables(bp)])
    sds = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    for h in sds.k2_gather_subobject_data_for_blueprint(bp):
        o = lib.get_object(lib.get_data(h))
        if o:
            extra = ""
            if isinstance(o, unreal.PrimitiveComponent):
                try:
                    extra = f" collision={o.get_collision_profile_name()} visible={o.get_editor_property('visible')} hidden_in_game={o.get_editor_property('hidden_in_game')}"
                except Exception:
                    pass
            if isinstance(o, unreal.StaticMeshComponent):
                extra += f" mesh={o.get_editor_property('static_mesh')} mats={[m.get_name() for m in o.get_materials() if m]}"
            print(f"  comp {o.get_name()} [{o.get_class().get_name()}]{extra}")
    for g in BT.list_graphs(bp):
        print(f"--- graph {g.get_name()}")
        print(BT.read_graph_dsl(g)[:4000])
    # who references the fog / talks to it
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    refs = reg.get_referencers("/Game/FirstPuzzle/BlockingFog", unreal.AssetRegistryDependencyOptions())
    print("referencers:", [str(r) for r in refs] if refs else refs)
    mgr = unreal.load_asset("/Game/FirstPuzzle/BP_PuzzleManager")
    for g in BT.list_graphs(mgr):
        print(f"--- manager graph {g.get_name()}")
        print(BT.read_graph_dsl(g)[:3000])
    # open the niagara system for visual inspection
    ns = unreal.load_asset("/Game/FirstPuzzle/NS_BridgeFog")
    unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([ns])

run("probe_fog2", main)
