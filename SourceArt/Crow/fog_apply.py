"""Optimize NS_BridgeFog: fewer particles, fixed bounds, cheaper material, near-camera culling, no current-frame dependency."""
import unreal, sys, os, json, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run
import ntool; importlib.reload(ntool)

SPAWN_RATE = 60.0
MATERIAL = "/Game/FirstPuzzle/M_BridgeFog_Smoke.M_BridgeFog_Smoke"
# local-space bounds: spawn box (+-400, +-500, +-350) scaled by the actor at runtime, plus margin for 5.5 m sprites and drift
BOUNDS = {"min": {"x": -700, "y": -1000, "z": -850}, "max": {"x": 700, "y": 1000, "z": 850}, "isValid": True}

def blob(res):
    v = res["returnValue"]["propertyValues"]
    return json.loads(v) if isinstance(v, str) else v

def main():
    # 1) spawn rate
    ntool.call("SetStackInputData", {
        "stackInputRef": ntool.ref(script="EmitterUpdateScript", module="SpawnRate", inputs=["SpawnRate"]),
        "inputData": {"struct": {"refPath": "/Script/Niagara.NiagaraFloat"}, "value": {"value": SPAWN_RATE}}})
    print("spawn rate ->", ntool.call("GetStackInputData", {"stackInputRef": ntool.ref(script="EmitterUpdateScript", module="SpawnRate", inputs=["SpawnRate"])}))

    # 2) emitter: fixed bounds
    em = blob(ntool.call("GetEmitterData", {"emitterRef": ntool.ref()}))
    em["CalculateBoundsMode"] = "Fixed"
    em["FixedBounds"] = BOUNDS
    ntool.call("SetEmitterData", {"emitter": ntool.ref(), "emitterData": {"propertyValues": json.dumps(em)}})
    em2 = blob(ntool.call("GetEmitterData", {"emitterRef": ntool.ref()}))
    print("bounds ->", em2["CalculateBoundsMode"], em2["FixedBounds"])

    # 3) renderer: cheaper material + cull sprites right in front of the camera
    rr = ntool.ref(renderer=0)
    r = blob(ntool.call("GetRendererData", {"rendererRef": rr}))
    r["Material"] = {"refPath": MATERIAL}
    r["bEnableCameraDistanceCulling"] = True
    r["MinCameraDistance"] = 150.0
    r["MaxCameraDistance"] = 50000.0
    ntool.call("SetRendererData", {"renderer": rr, "rendererData": {"propertyValues": json.dumps(r)}})
    r2 = blob(ntool.call("GetRendererData", {"rendererRef": rr}))
    print("renderer ->", r2["Material"], r2["bEnableCameraDistanceCulling"], r2["MinCameraDistance"], r2["MaxCameraDistance"])

    # 4) system: static effect, no need to wait for current-frame owner data
    sy = blob(ntool.call("GetSystemData", {"system": {"refPath": ntool.SYS}}))
    sy["bRequireCurrentFrameData"] = False
    ntool.call("SetSystemData", {"system": {"refPath": ntool.SYS}, "systemData": {"propertyValues": json.dumps(sy)}})
    print("requireCurrentFrame ->", blob(ntool.call("GetSystemData", {"system": {"refPath": ntool.SYS}}))["bRequireCurrentFrameData"])

    # verify
    cs = ntool.call("GetSystemCompileState", {"system": {"refPath": ntool.SYS}})["returnValue"]
    print("compile:", cs["aggregateStatus"], "errors:", cs["bHasErrors"], "warnings:", cs["bHasWarnings"])
    iss = ntool.call("GetStackIssues", {"system": {"refPath": ntool.SYS}})["returnValue"]
    print("stack issues:", iss["numErrors"], "errors,", iss["numWarnings"], "warnings")
    for i in iss["issues"]:
        if i["severity"] in ("Error", "Warning") and not i.get("bIsDismissed"):
            print("   ", i["severity"], i["shortDescription"], "|", i["longDescription"][:200])
    print("saved:", unreal.EditorAssetLibrary.save_asset("/Game/FirstPuzzle/NS_BridgeFog", only_if_is_dirty=False))

run("fog_apply", main)
