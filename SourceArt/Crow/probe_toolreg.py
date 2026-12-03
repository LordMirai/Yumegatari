import unreal, sys, os, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def main():
    import toolset_registry
    print("toolset_registry file:", toolset_registry.__file__)
    print("members:", [m for m in dir(toolset_registry) if not m.startswith("__")])
    for name in dir(toolset_registry):
        obj = getattr(toolset_registry, name)
        if inspect.ismodule(obj):
            print(f"  submodule {name}: {[m for m in dir(obj) if not m.startswith('_')][:60]}")
    # look for anything that lists / invokes tools
    for cand in ("get_registry", "registry", "ToolsetRegistry", "list_tools", "get_tools", "call_tool", "invoke"):
        if hasattr(toolset_registry, cand):
            print("HAS", cand, getattr(toolset_registry, cand))
    # unreal-side subsystems with 'Toolset' or 'Tool' in the name
    for n in dir(unreal):
        if ("Toolset" in n or "AgentTool" in n or "ToolRegistry" in n) and ("Subsystem" in n or "Registry" in n or "Library" in n):
            o = getattr(unreal, n)
            print("unreal." + n, [m for m in dir(o) if not m.startswith("_") and m not in dir(unreal.Object)][:40])
    # Niagara toolset class: try reflection over UFUNCTIONs
    cls = unreal.NiagaraToolset_System.static_class()
    print("class:", cls.get_name())
    try:
        for f in unreal.SystemLibrary.get_class_display_name(cls), :
            pass
    except Exception:
        pass
    for n in dir(unreal):
        if n.startswith("NiagaraToolset") or n.startswith("NiagaraExt"):
            o = getattr(unreal, n)
            ms = [m for m in o.__dict__.keys() if not m.startswith("_")] if hasattr(o, "__dict__") else []
            print(n, ms[:60])

run("probe_toolreg", main)
