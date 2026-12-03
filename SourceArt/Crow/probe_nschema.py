import unreal, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def main():
    from toolset_registry._registry_interface import get_toolset_registry, execute_tool
    import inspect
    print("execute_tool sig:", inspect.signature(execute_tool))
    print(inspect.getsource(execute_tool)[:1500])
    reg = get_toolset_registry()
    for ts in ("NiagaraToolset_System", "NiagaraToolset_Info", "NiagaraToolset_Component"):
        for key in (ts, f"/Script/NiagaraToolsets.{ts}", unreal.load_class(None, f"/Script/NiagaraToolsets.{ts}") if False else ts):
            try:
                s = reg.get_toolset_json_schema(key)
                if s:
                    data = json.loads(s)
                    print(f"===== {ts}")
                    tools = data.get("tools", data) if isinstance(data, dict) else data
                    print(json.dumps(data)[:60000])
                    break
            except Exception as e:
                print(f"{ts} key {key}: {e}")
    saved = unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_saved_dir())
    try:
        allj = reg.get_all_toolset_json_schemas()
        open(os.path.join(saved, "toolset_schemas.json"), "w", encoding="utf-8").write(allj if isinstance(allj, str) else json.dumps(allj))
        print("wrote all schemas", len(allj))
    except Exception as e:
        print("all schemas err", e)

run("probe_nschema", main)
