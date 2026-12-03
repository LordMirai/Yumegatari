"""Close the Niagara editor and park the level viewport camera near the bridge fog (same spot every time)."""
import unreal
unreal.get_editor_subsystem(unreal.AssetEditorSubsystem).close_all_editors_for_asset(unreal.load_asset("/Game/FirstPuzzle/NS_BridgeFog"))
fog = unreal.Vector(10244.4, -7721.2, 763.0)
cam = fog + unreal.Vector(-0.7071 * 1100.0, 0.7071 * 1100.0, 60.0)
rot = unreal.MathLibrary.find_look_at_rotation(cam, fog)
unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(cam, rot)
unreal.log(f"CROW_FOGCAM at {cam} rot {rot}")
