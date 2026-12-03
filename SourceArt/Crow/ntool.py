"""Synchronous wrapper around the editor's Niagara toolset tools."""
import unreal, json, time

TS = "NiagaraToolsets.NiagaraToolset_System"
SYS = "/Game/FirstPuzzle/NS_BridgeFog.NS_BridgeFog"

def call(tool, args, toolset=TS):
    from toolset_registry._registry_interface import get_toolset_registry
    reg = get_toolset_registry()
    last = None
    for tname in (tool, f"{toolset}.{tool}"):
        try:
            res = reg.execute_tool(toolset, tname, json.dumps(args))
        except Exception as e:
            last = e
            continue
        t0 = time.time()
        while not res.is_complete and time.time() - t0 < 20:
            time.sleep(0.05)
        err = res.error
        if err:
            raise RuntimeError(f"{tool}: {err}")
        v = res.value
        try:
            return json.loads(v) if isinstance(v, str) else v
        except Exception:
            return v
    raise RuntimeError(f"tool {tool} failed: {last}")

def ref(emitter="Fountain", script="", module="", renderer=-1, inputs=None):
    return {"system": {"refPath": SYS}, "emitterName": emitter, "scriptName": script, "moduleName": module,
            "rendererIndex": renderer, "inputNameStack": inputs or []}

def result_json(out):
    for k in ("result", "result_json", "output"):
        if k in out and out[k]:
            v = out[k]
            try:
                return json.loads(v) if isinstance(v, str) else v
            except Exception:
                return v
    return out
