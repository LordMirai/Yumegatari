"""Read-only probe of the bridge fog: Niagara system, its emitters/renderers/materials, BlockingFog, level placement."""
import unreal, sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from crow_run import run

def props(obj, names):
    out = {}
    for n in names:
        try:
            v = obj.get_editor_property(n)
            out[n] = str(v)[:200]
        except Exception as e:
            pass
    return out

def dump_material(mi, indent="      "):
    if not mi:
        return
    print(f"{indent}material: {mi.get_path_name()} ({mi.get_class().get_name()})")
    base = mi
    while isinstance(base, unreal.MaterialInstance):
        try:
            print(f"{indent}  scalars: {[(p.parameter_info.name, p.parameter_value) for p in base.get_editor_property('scalar_parameter_values')]}")
            print(f"{indent}  textures: {[(str(p.parameter_info.name), p.parameter_value.get_path_name() if p.parameter_value else None) for p in base.get_editor_property('texture_parameter_values')]}")
        except Exception as e:
            print(f"{indent}  (params err {e})")
        base = base.get_editor_property("parent")
    if base:
        print(f"{indent}  base: {base.get_path_name()}")
        print(f"{indent}  {props(base, ['blend_mode','shading_model','translucency_lighting_mode','two_sided','used_with_niagara_sprites','used_with_niagara_mesh_particles','b_used_with_niagara_sprites','disable_depth_test','output_translucent_velocity','translucency_pass','b_enable_responsive_aa','use_translucency_vertex_fog','compute_fog_per_pixel','b_compute_fog_per_pixel'])}")
        try:
            stats = unreal.MaterialEditingLibrary.get_statistics(base)
            print(f"{indent}  stats: vs={stats.num_vertex_shader_instructions} ps={stats.num_pixel_shader_instructions} samplers={stats.num_samplers}")
        except Exception as e:
            print(f"{indent}  (stats err {e})")
        try:
            tex = unreal.MaterialEditingLibrary.get_used_textures(base)
            for t in tex:
                print(f"{indent}  tex {t.get_path_name()} {t.blueprint_get_size_x()}x{t.blueprint_get_size_y()}")
        except Exception as e:
            print(f"{indent}  (tex err {e})")

def main():
    EAL = unreal.EditorAssetLibrary
    for p in EAL.list_assets("/Game/FirstPuzzle"):
        print("asset", p, EAL.find_asset_data(p).asset_class_path.asset_name)
    bf = unreal.load_asset("/Game/FirstPuzzle/BlockingFog")
    print("BlockingFog class:", bf.get_class().get_name())
    if isinstance(bf, unreal.MaterialInterface):
        dump_material(bf, "  ")

    ns = unreal.load_asset("/Game/FirstPuzzle/NS_BridgeFog")
    print("\n== NS_BridgeFog", props(ns, ["fixed_bounds", "b_fixed_bounds", "warmup_time", "warmup_tick_count", "effect_type",
                                          "b_require_current_frame_data", "max_pool_size", "b_determinism", "b_fix_bounds"]))
    print("system prop names:", [p for p in dir(ns) if not p.startswith("_")][:120])
    # emitter handles
    handles = None
    for getter in ("get_emitter_handles",):
        if hasattr(ns, getter):
            handles = getattr(ns, getter)()
    if handles is None:
        try:
            handles = ns.get_editor_property("emitter_handles")
        except Exception as e:
            print("handles err", e)
    print("handles:", handles)
    # toolset helpers
    for cls in ("NiagaraToolset_System", "NiagaraToolset_Info", "NiagaraToolset_Component"):
        c = getattr(unreal, cls, None)
        if c:
            meths = [m for m in dir(c) if not m.startswith("_") and m not in dir(unreal.Object)]
            print(f"{cls} methods:", meths)

    # dependencies of the system (materials, textures, meshes)
    reg = unreal.AssetRegistryHelpers.get_asset_registry()
    opts = unreal.AssetRegistryDependencyOptions(include_soft_package_references=True, include_hard_package_references=True)
    deps = reg.get_dependencies("/Game/FirstPuzzle/NS_BridgeFog", opts)
    print("NS deps:", [str(d) for d in deps] if deps else deps)
    for d in deps or []:
        a = unreal.load_asset(str(d))
        if isinstance(a, unreal.MaterialInterface):
            dump_material(a, "  ")
        elif isinstance(a, unreal.Texture2D):
            print("  texture", d, a.blueprint_get_size_x(), a.blueprint_get_size_y())
        elif a:
            print("  dep", d, a.get_class().get_name())

    # placement in the open level
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
    eas = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    for a in eas.get_all_level_actors():
        comps = a.get_components_by_class(unreal.ActorComponent)
        hit = []
        for c in comps:
            if isinstance(c, unreal.NiagaraComponent):
                asset = c.get_asset()
                if asset and "Fog" in asset.get_name():
                    hit.append(("niagara", c.get_name(), asset.get_name(), str(c.get_world_location()), str(c.get_world_scale()),
                                props(c, ["b_auto_activate", "cast_shadow", "translucency_sort_priority", "b_render_in_main_pass"])))
            elif isinstance(c, unreal.PrimitiveComponent):
                try:
                    mats = [m.get_name() for m in c.get_materials() if m]
                except Exception:
                    mats = []
                if any("Fog" in m for m in mats):
                    hit.append(("prim", c.get_name(), c.get_class().get_name(), mats, str(c.get_world_location()), str(c.get_world_scale()),
                                str(c.bounds.box_extent) if hasattr(c, "bounds") else ""))
            cn = c.get_class().get_name()
            if "Fog" in cn or "Volum" in cn:
                hit.append(("fogcomp", c.get_name(), cn, str(c.get_world_location()), str(c.get_world_scale())))
        if hit or "fog" in a.get_actor_label().lower():
            print(f"\nACTOR {a.get_actor_label()} [{a.get_class().get_name()}] at {a.get_actor_location()}")
            for h in hit:
                print("   ", h)

run("probe_fog", main)
