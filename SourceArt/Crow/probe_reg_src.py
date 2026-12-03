import unreal, sys, os, inspect, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def main():
    from toolset_registry import _registry_interface as ri
    print(inspect.getsource(ri))
    reg = ri.get_toolset_registry()
    res = reg.execute_tool("NiagaraToolsets.NiagaraToolset_System", "GetSystemSummary",
                           json.dumps({"system": {"refPath": "/Game/FirstPuzzle/NS_BridgeFog.NS_BridgeFog"}}))
    print("RES type:", type(res), [a for a in dir(res) if not a.startswith("_")])

run("probe_reg_src", main)
