import unreal, sys, os, json, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
import ntool; importlib.reload(ntool)

def main():
    saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
    dump = {}
    dump["summary"] = ntool.call("GetSystemSummary", {"system": {"refPath": ntool.SYS}})
    
    dump["emitter"] = ntool.call("GetEmitterData", {"emitterRef": ntool.ref()})
    dump["renderer0"] = ntool.call("GetRendererData", {"rendererRef": ntool.ref(renderer=0)})
    dump["inputs"] = ntool.call("GetEmitterInputValues", {"emitterRef": ntool.ref()})
    dump["system"] = ntool.call("GetSystemData", {"system": {"refPath": ntool.SYS}})
    open(os.path.join(saved, "fog_dump.json"), "w", encoding="utf-8").write(json.dumps(dump, default=str, indent=1))
    for k, v in dump.items():
        print(k, str(v)[:400])

run("fog_dump", main)
