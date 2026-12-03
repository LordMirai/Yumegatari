"""Duplicate M_Smoke_A as a cheaper bridge-fog material (per-vertex translucency lighting) and reopen the Niagara editor."""
import unreal, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

SRC = "/Game/Realistic_Starter_VFX_Pack_Vol2/Materials/M_Smoke_A"
DST = "/Game/FirstPuzzle/M_BridgeFog_Smoke"

def main():
    EAL = unreal.EditorAssetLibrary
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    refs = reg.get_referencers(SRC, unreal.AssetRegistryDependencyOptions())
    print("M_Smoke_A used by:", [str(r) for r in refs] if refs else refs)
    m = unreal.load_asset(DST) if EAL.does_asset_exist(DST) else EAL.duplicate_asset(SRC, DST)
    print("before:", m.get_editor_property("translucency_lighting_mode"))
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL)
    unreal.MaterialEditingLibrary.recompile_material(m)
    EAL.save_asset(DST, only_if_is_dirty=False)
    s = unreal.MaterialEditingLibrary.get_statistics(m)
    print("after:", m.get_editor_property("translucency_lighting_mode"), "ps instr:", s.num_pixel_shader_instructions, "vs:", s.num_vertex_shader_instructions)
    unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).open_editor_for_assets([unreal.load_asset("/Game/FirstPuzzle/NS_BridgeFog")])

run("fog_material", main)
