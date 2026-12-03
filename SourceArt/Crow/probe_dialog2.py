import unreal, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
from editor_toolset.toolsets.blueprint import BlueprintTools as BT

D = "/Game/CustomStuff/Blueprints/Systems/Dialogue"

def main():
    pda = unreal.load_asset(f"{D}/PDA_DialogueTree")
    print("PDA vars raw:", BT.list_variables(pda))
    rec = unreal.load_asset(f"{D}/C_DialogueReceiver")
    print("Receiver vars raw:", BT.list_variables(rec))
    for p in ["/Game/CustomStuff/Blueprints/Agents/StoneHopper/DA_SteppingStoneBlocked", f"{D}/Conversations/DA_IntroDialogue"]:
        a = unreal.load_asset(p)
        names = [str(v) for v in BT.list_variables(pda)]
        try:
            print(p, "\n", unreal.ToolsetLibrary.get_object_properties(a, names)[:5000])
        except Exception as e:
            print("get props err", e)
            for n in names:
                try:
                    print("  ", n, "=", str(a.get_editor_property(n))[:1500])
                except Exception as e2:
                    print("  ", n, "ERR", str(e2)[:100])
    crow = unreal.load_asset("/Game/Characters/Crow/AI/BTS_Crow_Sense")
    g = BT.get_graph(crow, "EventGraph")
    for t in ["Class|CDialogueReceiver|TriggerDialogue", "Class|BFLGeneralFunctions|IsPlayer"]:
        try:
            ni = BT.get_node_type_pins(g, t)
            print(f"PINS {t}: in={[(p.name, p.type_id) for p in ni.input_pins]} out={[(p.name, p.type_id) for p in ni.output_pins]}")
        except Exception as e:
            print(t, "ERR", str(e)[:200])
    print("receiver nodes:", BT.find_node_types(g, "CDialogueReceiver|")[:20])

run("probe_dialog2", main)
