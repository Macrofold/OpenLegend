#!/usr/bin/env python3
"""Standardized headless UE 5.8 GPU look-dev renderer for OpenLegend characters and garments.

Opens `/Game/LookDev/L_CharacterStudio` on the real GPU (no `-nullrhi`), spawns one or
more Skeletal Meshes (with optional shared LeaderPose modular attachments, Morph Targets,
and posed `AnimSequence` frames), toggles between:
  - `lumen_daylight`    : High Lumen GI + Reflections + Groom, midday neutral daylight
  - `lumen_shade_fire`  : High Lumen GI + Reflections + Groom, cool shade + warm firelight
  - `economical`        : Exact active `DefaultEngine.ini` economical tier (Lumen OFF, Groom OFF)
  - `clay_daylight`     : Neutral matte `MM_ClayOverride` under daylight for bare-geometry audits

Captures Front / 3-4 / Side / Back / 1:1 close-ups into `$OPEN_LEGEND_ASSET_WORKSPACE`
and stitches labeled side-by-side comparison boards with Pillow outside Unreal.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import time
import traceback
import zlib
from pathlib import Path

sys.dont_write_bytecode = True

LOOKDEV_LEVEL_PATH = "/Game/LookDev/L_CharacterStudio"
CLAY_MATERIAL_PATH = "/Game/Characters/Materials/MM_ClayOverride"

DEFAULT_VIEWS = {
    "front": {"yawDeg": 0.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 35.0},
    "three_quarter": {"yawDeg": 34.0, "pitchDeg": -5.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 35.0},
    "side": {"yawDeg": 90.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 35.0},
    "back": {"yawDeg": 180.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 35.0},
    "closeup_head": {"yawDeg": 18.0, "pitchDeg": -2.0, "distScale": 0.25, "heightFrac": 0.87, "fov": 32.0},
    "closeup_torso": {"yawDeg": 24.0, "pitchDeg": -5.0, "distScale": 0.42, "heightFrac": 0.67, "fov": 34.0},
}


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _ue_capture(config_path: Path, receipt_path: Path | None) -> None:
    import unreal

    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    out_dir = Path(cfg["outputDir"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    width = int(cfg.get("width", 1024))
    height = int(cfg.get("height", 1280))
    warmup_frames = int(cfg.get("warmupFrames", 4))

    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    if not lvl_sub.load_level(LOOKDEV_LEVEL_PATH):
        raise RuntimeError(f"Failed to load look-dev level {LOOKDEV_LEVEL_PATH}")
    world = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()

    clay_mat = unreal.load_asset(CLAY_MATERIAL_PATH)
    if clay_mat is None:
        raise RuntimeError(f"Missing clay override material {CLAY_MATERIAL_PATH}; run build_character_studio.py first")

    # Synchronously finish SM6 shader compilation for studio backdrop & clay materials so captures
    # never photograph temporary WorldGridMaterial placeholders.
    def _ensure_material_compiled(mat_iface) -> None:
        if mat_iface is None:
            return
        try:
            unreal.MaterialEditingLibrary.get_statistics(mat_iface)
        except Exception:
            pass

    _ensure_material_compiled(clay_mat)
    _ensure_material_compiled(unreal.load_asset("/Game/LookDev/MM_StudioBackdrop"))
    _ensure_material_compiled(unreal.load_asset("/Game/LookDev/MM_StudioFloor"))

    shots = list(cfg.get("shots", []))

    def _comp_bounds(c):
        if isinstance(c, unreal.SkeletalMeshComponent):
            return c.get_skeletal_mesh_asset().get_imported_bounds()
        return c.static_mesh.get_bounds()

    # Pre-spawn ONE dedicated actor per (shot_idx, mesh_idx) in the editor level BEFORE entering
    # Simulate-In-Editor (SIE). Dedicated actors eliminate any single-node animation reuse lag
    # while SIE ensures GPU Morph Targets + AnimSingleNodeInstance evaluate identically to shipping!
    shot_meta: list[dict] = []
    for s_idx, shot in enumerate(shots):
        shot_id = shot["id"]
        facing_yaw = float(shot.get("facingYawDeg", 0.0))
        z_offset = float(shot.get("zOffsetCm", 0.0))
        mesh_entries = shot.get("meshes") or [{"asset": shot["mesh"]}]
        ed_actors: list = []
        ed_comps: list = []
        item_specs: list[dict] = []
        rest_head_xf = None

        for m_idx, me in enumerate(mesh_entries):
            asset_obj = unreal.load_asset(me["asset"])
            if asset_obj is None:
                raise RuntimeError(f"Mesh asset not found for shot {shot_id}: {me['asset']}")
            label = f"LookDevItem_{s_idx}_{m_idx}"
            if isinstance(asset_obj, unreal.StaticMesh):
                actor = actor_sub.spawn_actor_from_class(
                    unreal.StaticMeshActor,
                    unreal.Vector(0.0, 0.0, z_offset),
                    unreal.Rotator(pitch=0.0, yaw=facing_yaw, roll=0.0),
                )
                actor.set_actor_label(label)
                comp = actor.static_mesh_component
                comp.set_mobility(unreal.ComponentMobility.MOVABLE)
                comp.set_static_mesh(asset_obj)
            else:
                actor = actor_sub.spawn_actor_from_class(
                    unreal.SkeletalMeshActor,
                    unreal.Vector(0.0, 0.0, z_offset),
                    unreal.Rotator(pitch=0.0, yaw=facing_yaw, roll=0.0),
                )
                actor.set_actor_label(label)
                comp = actor.skeletal_mesh_component
                comp.set_mobility(unreal.ComponentMobility.MOVABLE)
                comp.set_skinned_asset_and_update(asset_obj, True)
                comp.set_forced_lod(int(me.get("forcedLod", 1)))  # 1 == force LOD0 in UE
                comp.set_editor_property(
                    "visibility_based_anim_tick_option",
                    unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
                )
                comp.set_editor_property(
                    "disable_post_process_blueprint",
                    bool(me.get("disablePostProcessBlueprint", False)),
                )

            for slot_key, mat_path in me.get("materials", {}).items():
                m_obj = unreal.load_asset(mat_path)
                if m_obj is None:
                    raise RuntimeError(f"Material override not found: {mat_path}")
                if slot_key == "*":
                    for mi in range(comp.get_num_materials()):
                        comp.set_material(mi, m_obj)
                elif slot_key.isdigit():
                    comp.set_material(int(slot_key), m_obj)
                else:
                    comp.set_material_by_name(slot_key, m_obj)

            for mi in range(comp.get_num_materials()):
                _ensure_material_compiled(comp.get_material(mi))

            merged_morphs: dict[str, float] = {}
            hidden_slots = set(me.get("hideMaterialSlots", []))
            if isinstance(comp, unreal.SkeletalMeshComponent):
                if m_idx == 0:
                    rest_head_xf = comp.get_socket_transform("head", unreal.RelativeTransformSpace.RTS_WORLD)

                anim_path = me.get("animation") or (shot.get("animation") if m_idx == 0 else None)
                t_pos = float(me.get("animTimeSec", shot.get("animTimeSec", 0.0)))
                if anim_path:
                    anim = unreal.load_asset(anim_path)
                    if anim is None:
                        raise RuntimeError(f"AnimSequence not found: {anim_path}")
                    comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                    ad = comp.get_editor_property("animation_data")
                    ad.set_editor_property("anim_to_play", anim)
                    ad.set_editor_property("saved_position", t_pos)
                    ad.set_editor_property("saved_playing", True)
                    ad.set_editor_property("saved_looping", True)
                    comp.set_editor_property("animation_data", ad)

                merged_morphs = dict(shot.get("morphTargets", {}))
                merged_morphs.update(me.get("morphTargets", {}))

            actor.set_actor_hidden_in_game(True)
            ed_actors.append(actor)
            ed_comps.append(comp)
            item_specs.append(
                {
                    "label": label,
                    "isSkel": isinstance(comp, unreal.SkeletalMeshComponent),
                    "morphTargets": merged_morphs,
                    "hideMaterialSlots": sorted(hidden_slots),
                    "followHeadBoneDelta": bool(me.get("followHeadBoneDelta", False)),
                    "followLeaderPose": bool(me.get("followLeaderPose", False)),
                }
            )

        z_lo = min(float(_comp_bounds(c).origin.z - _comp_bounds(c).box_extent.z) for c in ed_comps) + z_offset
        z_hi = max(float(_comp_bounds(c).origin.z + _comp_bounds(c).box_extent.z) for c in ed_comps) + z_offset
        char_h = max(z_hi - z_lo, 40.0)
        z_min = z_lo
        if bool(shot.get("autoGround", True)) and abs(z_min) > 0.5:
            shift = -z_min
            for a in ed_actors:
                loc = a.get_actor_location()
                a.set_actor_location(unreal.Vector(loc.x, loc.y, loc.z + shift), False, False)
            if rest_head_xf is not None:
                t = rest_head_xf.translation
                rest_head_xf.translation = unreal.Vector(t.x, t.y, t.z + shift)
            z_min = 0.0

        shot_meta.append(
            {
                "shot": shot,
                "items": item_specs,
                "rest_head_xf": rest_head_xf,
                "z_min": z_min,
                "char_h": char_h,
            }
        )

    cam_ed = actor_sub.spawn_actor_from_class(unreal.SceneCapture2D, unreal.Vector(0.0, 260.0, 100.0))
    cam_ed.set_actor_label("LookDevCaptureCam")

    lvl_sub.editor_play_simulate()

    receipt: dict = {"config": config_path.as_posix(), "captures": []}

    state: dict = {
        "handle": None,
        "phase": "WAIT_SIE",
        "sie_ticks": 0,
        "gw": None,
        "rt": None,
        "cap_actor": None,
        "cap_comp": None,
        "by_label": {},
        "daylight_actors": [],
        "shade_fire_actors": [],
        "sky_actor": None,
        "shot_idx": 0,
        "preset_idx": 0,
        "view_idx": 0,
        "wait_ticks": 0,
        "active_actors": [],
        "saved_materials": [],
        "morph_targets": [],
        "presets": [],
        "views": [],
        "custom_views": {},
        "cvar_state": {},
    }

    def _set_light_active(actor, active: bool) -> None:
        actor.set_actor_hidden_in_game(not active)
        lc = getattr(actor, "light_component", None)
        if lc is not None:
            lc.set_visibility(active)

    def _apply_lighting_preset(preset: str) -> dict:
        gw = state["gw"]
        use_lumen = preset in ("lumen_daylight", "lumen_shade_fire", "clay_daylight")
        is_fire = preset == "lumen_shade_fire"

        cmds = [
            f"r.DynamicGlobalIlluminationMethod {1 if use_lumen else 0}",
            f"r.Lumen.DiffuseIndirect.Allow {1 if use_lumen else 0}",
            f"r.ReflectionMethod {1 if use_lumen else 0}",
            f"r.Lumen.Reflections.Allow {1 if use_lumen else 0}",
            f"r.HairStrands.Enable {1 if use_lumen else 0}",
        ]
        for c in cmds:
            unreal.SystemLibrary.execute_console_command(gw, c)

        for a in state["daylight_actors"]:
            _set_light_active(a, not is_fire)
        for a in state["shade_fire_actors"]:
            _set_light_active(a, is_fire)
        sky_actor = state["sky_actor"]
        if sky_actor is not None:
            sky_actor.light_component.set_intensity(1.10 if is_fire else 1.15)
            sky_actor.light_component.recapture_sky()

        return {
            "preset": preset,
            "r.DynamicGlobalIlluminationMethod": unreal.SystemLibrary.get_console_variable_int_value(
                "r.DynamicGlobalIlluminationMethod"
            ),
            "r.Lumen.DiffuseIndirect.Allow": unreal.SystemLibrary.get_console_variable_int_value(
                "r.Lumen.DiffuseIndirect.Allow"
            ),
            "r.ReflectionMethod": unreal.SystemLibrary.get_console_variable_int_value("r.ReflectionMethod"),
            "r.Lumen.Reflections.Allow": unreal.SystemLibrary.get_console_variable_int_value(
                "r.Lumen.Reflections.Allow"
            ),
            "r.Substrate": unreal.SystemLibrary.get_console_variable_int_value("r.Substrate"),
            "r.Substrate.ProjectGBufferFormat": unreal.SystemLibrary.get_console_variable_int_value(
                "r.Substrate.ProjectGBufferFormat"
            ),
            "r.HairStrands.Enable": unreal.SystemLibrary.get_console_variable_int_value("r.HairStrands.Enable"),
        }

    def _reassert_morphs() -> None:
        for comp, morphs in state["morph_targets"]:
            for mname, mval in morphs.items():
                comp.set_morph_target(mname, float(mval), False)

    def _hide_active_shot() -> None:
        for a in state["active_actors"]:
            a.set_actor_hidden_in_game(True)
        state["active_actors"] = []
        state["saved_materials"] = []
        state["morph_targets"] = []

    def _finish(err: Exception | None = None) -> None:
        try:
            if state["rt"] is not None:
                unreal.RenderingLibrary.release_render_target2d(state["rt"])
        except Exception:
            pass
        if state["handle"] is not None:
            unreal.unregister_slate_post_tick_callback(state["handle"])
            state["handle"] = None
        if err is not None:
            traceback.print_exception(type(err), err, err.__traceback__)
            unreal.SystemLibrary.quit_editor()
            return
        if receipt_path is not None:
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print("LOOKDEV_CAPTURE_OK", flush=True)
        unreal.SystemLibrary.quit_editor()

    def _on_tick(dt: float) -> None:
        try:
            phase = state["phase"]

            if phase == "WAIT_SIE":
                state["sie_ticks"] += 1
                if state["sie_ticks"] < 6:
                    return
                gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
                if gw is None:
                    if state["sie_ticks"] > 60:
                        raise RuntimeError("Timed out waiting for SIE game world")
                    return
                state["gw"] = gw
                for pre_cmd in (
                    "Editor.AsyncTextureCompilation 0",
                    "Editor.AsyncSkinnedAssetCompilation 0",
                    "Editor.AsyncStaticMeshCompilation 0",
                    "r.TextureStreaming 0",
                    "r.Streaming.FullyLoadUsedTextures 1",
                ):
                    unreal.SystemLibrary.execute_console_command(gw, pre_cmd)

                all_actors = list(unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.Actor))
                by_label = {a.get_actor_label(): a for a in all_actors}
                state["by_label"] = by_label
                state["daylight_actors"] = [
                    by_label[k] for k in ("Daylight_KeySun", "Daylight_CoolFill", "Daylight_Rim") if k in by_label
                ]
                state["shade_fire_actors"] = [
                    by_label[k] for k in ("ShadeFire_WarmFirelight", "ShadeFire_CoolShadeRim") if k in by_label
                ]
                state["sky_actor"] = by_label.get("Studio_SkyLight")

                # Wire per-shot hidden slots, LeaderPose, MorphTargets, and Head-bone pose tracking once
                # all dedicated SIE actors have evaluated 6 real game ticks!
                for meta in shot_meta:
                    leader_comp = None
                    for idx, spec in enumerate(meta["items"]):
                        act = by_label[spec["label"]]
                        act.set_actor_hidden_in_game(True)
                        if spec["isSkel"]:
                            comp = act.skeletal_mesh_component
                            if spec["hideMaterialSlots"]:
                                slot_names = [str(s) for s in comp.get_material_slot_names()]
                                hidden_set = set(spec["hideMaterialSlots"])
                                for s_i, s_nm in enumerate(slot_names):
                                    if s_nm in hidden_set or str(s_i) in hidden_set:
                                        comp.show_material_section(s_i, 0, False, 0)
                            for mname, mval in spec["morphTargets"].items():
                                comp.set_morph_target(mname, float(mval), False)
                            if idx == 0:
                                leader_comp = comp
                            elif leader_comp is not None:
                                if spec["followHeadBoneDelta"] and meta["rest_head_xf"] is not None:
                                    posed_head_xf = leader_comp.get_socket_transform(
                                        "head", unreal.RelativeTransformSpace.RTS_WORLD
                                    )
                                    delta_xf = unreal.MathLibrary.compose_transforms(
                                        unreal.MathLibrary.invert_transform(meta["rest_head_xf"]),
                                        posed_head_xf,
                                    )
                                    cur_xf = act.get_actor_transform()
                                    new_xf = unreal.MathLibrary.compose_transforms(cur_xf, delta_xf)
                                    act.set_actor_transform(new_xf, False, False)
                                elif spec["followLeaderPose"]:
                                    comp.set_leader_pose_component(leader_comp, True)

                cap_actor = by_label.get("LookDevCaptureCam")
                if cap_actor is None:
                    raise RuntimeError("LookDevCaptureCam missing in SIE game world")
                state["cap_actor"] = cap_actor
                cap_comp = cap_actor.capture_component2d
                state["cap_comp"] = cap_comp

                rt = unreal.RenderingLibrary.create_render_target2d(
                    gw, width, height, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB
                )
                state["rt"] = rt
                cap_comp.set_editor_property("texture_target", rt)
                cap_comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
                cap_comp.set_editor_property("capture_every_frame", False)
                cap_comp.set_editor_property("capture_on_movement", False)
                cap_comp.set_editor_property("always_persist_rendering_state", True)
                pps = cap_comp.get_editor_property("post_process_settings")
                pps.set_editor_property("override_auto_exposure_method", True)
                pps.set_editor_property("auto_exposure_method", unreal.AutoExposureMethod.AEM_HISTOGRAM)
                pps.set_editor_property("override_auto_exposure_min_brightness", True)
                pps.set_editor_property("auto_exposure_min_brightness", 1.0)
                pps.set_editor_property("override_auto_exposure_max_brightness", True)
                pps.set_editor_property("auto_exposure_max_brightness", 1.0)
                pps.set_editor_property("override_auto_exposure_bias", True)
                pps.set_editor_property("auto_exposure_bias", 0.0)
                pps.set_editor_property("override_vignette_intensity", True)
                pps.set_editor_property("vignette_intensity", 0.0)
                cap_comp.set_editor_property("post_process_settings", pps)
                state["phase"] = "ACTIVATE_SHOT"
                return

            if phase == "ACTIVATE_SHOT":
                _hide_active_shot()
                if state["shot_idx"] >= len(shot_meta):
                    _finish(None)
                    return

                meta = shot_meta[state["shot_idx"]]
                shot = meta["shot"]
                for spec in meta["items"]:
                    act = state["by_label"][spec["label"]]
                    act.set_actor_hidden_in_game(False)
                    comp = act.skeletal_mesh_component if spec["isSkel"] else act.static_mesh_component
                    orig_mats = [comp.get_material(mi) for mi in range(comp.get_num_materials())]
                    state["saved_materials"].append((comp, orig_mats))
                    state["active_actors"].append(act)
                    if spec["isSkel"] and spec["morphTargets"]:
                        state["morph_targets"].append((comp, spec["morphTargets"]))
                        for mname, mval in spec["morphTargets"].items():
                            comp.set_morph_target(mname, float(mval), False)

                state["presets"] = shot.get(
                    "presets", ["lumen_daylight", "lumen_shade_fire", "economical", "clay_daylight"]
                )
                state["views"] = shot.get("views", ["front", "three_quarter", "side", "back", "closeup_head"])
                state["custom_views"] = shot.get("customViews", {})
                state["preset_idx"] = 0
                state["view_idx"] = 0
                state["wait_ticks"] = 3
                state["phase"] = "WARMUP_SHOT"
                return

            if phase == "WARMUP_SHOT":
                _reassert_morphs()
                state["wait_ticks"] -= 1
                if state["wait_ticks"] <= 0:
                    state["phase"] = "APPLY_PRESET"
                return

            if phase == "APPLY_PRESET":
                _reassert_morphs()
                if state["preset_idx"] >= len(state["presets"]):
                    state["shot_idx"] += 1
                    state["phase"] = "ACTIVATE_SHOT"
                    return
                preset = state["presets"][state["preset_idx"]]
                state["cvar_state"] = _apply_lighting_preset(preset)
                is_clay = preset == "clay_daylight"
                for comp, orig_mats in state["saved_materials"]:
                    for mi, orig in enumerate(orig_mats):
                        comp.set_material(mi, clay_mat if is_clay else orig)
                state["view_idx"] = 0
                state["wait_ticks"] = 3
                state["phase"] = "WARMUP_PRESET"
                return

            if phase == "WARMUP_PRESET":
                _reassert_morphs()
                state["wait_ticks"] -= 1
                if state["wait_ticks"] <= 0:
                    state["phase"] = "CAPTURE_VIEW"
                return

            if phase == "CAPTURE_VIEW":
                _reassert_morphs()
                if state["view_idx"] >= len(state["views"]):
                    state["preset_idx"] += 1
                    state["phase"] = "APPLY_PRESET"
                    return

                meta = shot_meta[state["shot_idx"]]
                shot = meta["shot"]
                shot_id = shot["id"]
                preset = state["presets"][state["preset_idx"]]
                view_name = state["views"][state["view_idx"]]
                vdef = state["custom_views"].get(view_name) or DEFAULT_VIEWS.get(view_name)
                if vdef is None:
                    raise RuntimeError(f"Unknown look-dev camera view: {view_name}")

                fov = float(vdef.get("fov", 35.0))
                dist_scale = float(vdef.get("distScale", 1.0))
                h_frac = float(vdef.get("heightFrac", 0.50))
                yaw_deg = float(vdef.get("yawDeg", 0.0))
                pitch_deg = float(vdef.get("pitchDeg", -4.0))

                aspect = width / max(float(height), 1.0)
                hfov_rad = math.radians(fov)
                vfov_rad = 2.0 * math.atan(math.tan(hfov_rad * 0.5) / aspect)
                full_dist = (meta["char_h"] * 0.58) / max(math.tan(vfov_rad * 0.5), 0.05)
                dist = full_dist * dist_scale

                target = unreal.Vector(0.0, 0.0, meta["z_min"] + meta["char_h"] * h_frac)
                cam_az = math.radians(yaw_deg)
                cam_el = math.radians(-pitch_deg)
                cam_x = math.sin(cam_az) * math.cos(cam_el) * dist
                cam_y = math.cos(cam_az) * math.cos(cam_el) * dist
                cam_z = target.z + math.sin(cam_el) * dist
                cam_pos = unreal.Vector(cam_x, cam_y, cam_z)
                cam_rot = unreal.MathLibrary.find_look_at_rotation(cam_pos, target)

                state["cap_actor"].set_actor_location_and_rotation(cam_pos, cam_rot, False, False)
                state["cap_comp"].set_editor_property("fov_angle", fov)

                for _ in range(40):
                    if unreal.RenderingLibrary.num_precompiling_ps_os_remaining() <= 0:
                        break
                    time.sleep(0.1)

                for _ in range(max(warmup_frames, 1)):
                    state["cap_comp"].capture_scene()

                fname = f"{shot_id}__{preset}__{view_name}.png"
                unreal.RenderingLibrary.export_render_target(state["gw"], state["rt"], out_dir.as_posix(), fname)
                out_file = out_dir / fname
                receipt["captures"].append(
                    {
                        "shot": shot_id,
                        "preset": preset,
                        "view": view_name,
                        "file": out_file.as_posix(),
                        "width": width,
                        "height": height,
                        "cvars": state["cvar_state"],
                    }
                )
                state["view_idx"] += 1
        except Exception as exc:
            _finish(exc)

    state["handle"] = unreal.register_slate_post_tick_callback(_on_tick)


_FONT_5X7: dict[str, tuple[str, ...]] = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01110"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "J": ("00111", "00010", "00010", "00010", "00010", "10010", "01100"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "Q": ("01110", "10001", "10001", "10001", "10101", "10010", "01101"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "V": ("10001", "10001", "10001", "10001", "10001", "01010", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "X": ("10001", "10001", "01010", "00100", "01010", "10001", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "Z": ("11111", "00001", "00010", "00100", "01000", "10000", "11111"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    "2": ("01110", "10001", "00001", "00110", "01000", "10000", "11111"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "5": ("11111", "10000", "11110", "00001", "00001", "10001", "01110"),
    "6": ("01110", "10000", "11110", "10001", "10001", "10001", "01110"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "8": ("01110", "10001", "10001", "01110", "10001", "10001", "01110"),
    "9": ("01110", "10001", "10001", "01111", "00001", "00001", "01110"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    "+": ("00000", "00100", "00100", "11111", "00100", "00100", "00000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "(": ("00010", "00100", "01000", "01000", "01000", "00100", "00010"),
    ")": ("01000", "00100", "00010", "00010", "00010", "00100", "01000"),
    ":": ("00000", "00100", "00100", "00000", "00100", "00100", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def _read_png_rgb(path: Path):
    """Decode an 8-bit RGB/RGBA PNG into an (H, W, 3) uint8 numpy array without Pillow."""
    import numpy as np

    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    pos = 8
    idat = bytearray()
    width = height = bit_depth = color_type = 0
    while pos < len(data):
        length = struct.unpack(">I", data[pos : pos + 4])[0]
        ctype = data[pos + 4 : pos + 8]
        chunk = data[pos + 8 : pos + 8 + length]
        pos += 12 + length
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, _ = struct.unpack(">IIBBBBB", chunk)
        elif ctype == b"IDAT":
            idat.extend(chunk)
        elif ctype == b"IEND":
            break
    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError(f"Unsupported PNG format (depth={bit_depth}, type={color_type}) in {path}")
    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    raw = zlib.decompress(bytes(idat))
    out = np.zeros((height, stride), dtype=np.uint8)
    for y in range(height):
        row_start = y * (stride + 1)
        flt = raw[row_start]
        src = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=row_start + 1).astype(np.int32)
        prev = out[y - 1].astype(np.int32) if y > 0 else np.zeros(stride, dtype=np.int32)
        if flt == 0:
            cur = src
        elif flt == 1:
            cur = src.copy()
            for i in range(bpp, stride):
                cur[i] = (cur[i] + cur[i - bpp]) & 0xFF
        elif flt == 2:
            cur = (src + prev) & 0xFF
        elif flt == 3:
            cur = src.copy()
            for i in range(stride):
                left = int(cur[i - bpp]) if i >= bpp else 0
                cur[i] = (cur[i] + ((left + int(prev[i])) >> 1)) & 0xFF
        elif flt == 4:
            cur = src.copy()
            for i in range(stride):
                a = int(cur[i - bpp]) if i >= bpp else 0
                b = int(prev[i])
                c = int(prev[i - bpp]) if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pr = a if (pa <= pb and pa <= pc) else (b if pb <= pc else c)
                cur[i] = (cur[i] + pr) & 0xFF
        else:
            raise ValueError(f"Unknown PNG filter {flt} in {path}")
        out[y] = cur.astype(np.uint8)
    img = out.reshape((height, width, bpp))
    return img[:, :, :3].copy()


def _write_png_rgb(path: Path, rgb) -> None:
    """Encode an (H, W, 3) uint8 numpy array to PNG without Pillow."""
    import numpy as np

    h, w, _ = rgb.shape
    rows = np.concatenate([np.zeros((h, 1), dtype=np.uint8), rgb.reshape(h, w * 3)], axis=1)

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(rows.tobytes(), 6)) + _chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def _resize_rgb_fit(rgb, max_w: int, max_h: int):
    import numpy as np

    h, w, _ = rgb.shape
    scale = min(max_w / max(w, 1), max_h / max(h, 1))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    ys = np.clip((np.linspace(0, h - 1, nh)).round().astype(np.int32), 0, h - 1)
    xs = np.clip((np.linspace(0, w - 1, nw)).round().astype(np.int32), 0, w - 1)
    return rgb[np.ix_(ys, xs)]


def _draw_label_rgb(canvas, x0: int, y0: int, text: str, color=(238, 240, 244), scale: int = 2) -> None:
    h, w, _ = canvas.shape
    cx = x0
    for ch in text.upper():
        glyph = _FONT_5X7.get(ch, _FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    py0 = y0 + ry * scale
                    px0 = cx + rx * scale
                    if 0 <= py0 < h - scale and 0 <= px0 < w - scale:
                        canvas[py0 : py0 + scale, px0 : px0 + scale] = color
        cx += 6 * scale


def _stitch_boards(cfg: dict, receipt: dict) -> list[str]:
    """Assemble labeled side-by-side comparison PNG sheets outside Unreal (PIL or zero-dep numpy PNG)."""
    boards_cfg = cfg.get("boards", [])
    if not boards_cfg:
        return []

    by_key = {(c["shot"], c["preset"], c["view"]): Path(c["file"]) for c in receipt.get("captures", [])}
    out_dir = Path(cfg["outputDir"]).resolve()
    written: list[str] = []

    try:
        from PIL import Image, ImageDraw, ImageFont
        has_pil = True
    except ImportError:
        has_pil = False

    if has_pil:
        font = ImageFont.load_default()
        for board in boards_cfg:
            out_path = Path(board["output"])
            if not out_path.is_absolute():
                out_path = out_dir / out_path
            rows = board["rows"]
            tile_w = int(board.get("tileWidth", 512))
            tile_h = int(board.get("tileHeight", 640))
            header_h = 34
            pad = 8
            ncols = max(len(r) for r in rows)
            nrows = len(rows)
            canvas_w = pad + ncols * (tile_w + pad)
            canvas_h = pad + nrows * (tile_h + header_h + pad)
            canvas = Image.new("RGB", (canvas_w, canvas_h), (26, 28, 32))
            draw = ImageDraw.Draw(canvas)

            for r_idx, row in enumerate(rows):
                for c_idx, cell in enumerate(row):
                    x0 = pad + c_idx * (tile_w + pad)
                    y0 = pad + r_idx * (tile_h + header_h + pad)
                    label = cell.get("label", "")
                    img_path = Path(cell["image"]) if "image" in cell else by_key[(cell["shot"], cell["preset"], cell["view"])]
                    if img_path.is_file():
                        with Image.open(img_path) as im:
                            im = im.convert("RGB")
                            im.thumbnail((tile_w, tile_h), Image.Resampling.LANCZOS)
                            tile = Image.new("RGB", (tile_w, tile_h), (38, 40, 44))
                            tile.paste(im, ((tile_w - im.width) // 2, (tile_h - im.height) // 2))
                        canvas.paste(tile, (x0, y0 + header_h))
                    draw.rectangle([x0, y0, x0 + tile_w, y0 + header_h - 2], fill=(40, 44, 52))
                    draw.text((x0 + 8, y0 + 10), label, fill=(238, 240, 244), font=font)

            out_path.parent.mkdir(parents=True, exist_ok=True)
            canvas.save(out_path)
            written.append(out_path.as_posix())
        return written

    import numpy as np

    for board in boards_cfg:
        out_path = Path(board["output"])
        if not out_path.is_absolute():
            out_path = out_dir / out_path
        rows = board["rows"]
        tile_w = int(board.get("tileWidth", 512))
        tile_h = int(board.get("tileHeight", 640))
        header_h = 34
        pad = 8
        ncols = max(len(r) for r in rows)
        nrows = len(rows)
        canvas_w = pad + ncols * (tile_w + pad)
        canvas_h = pad + nrows * (tile_h + header_h + pad)
        canvas = np.full((canvas_h, canvas_w, 3), (26, 28, 32), dtype=np.uint8)

        for r_idx, row in enumerate(rows):
            for c_idx, cell in enumerate(row):
                x0 = pad + c_idx * (tile_w + pad)
                y0 = pad + r_idx * (tile_h + header_h + pad)
                label = cell.get("label", "")
                img_path = Path(cell["image"]) if "image" in cell else by_key[(cell["shot"], cell["preset"], cell["view"])]
                canvas[y0 : y0 + header_h - 2, x0 : x0 + tile_w] = (40, 44, 52)
                _draw_label_rgb(canvas, x0 + 8, y0 + 10, label, scale=2)
                canvas[y0 + header_h : y0 + header_h + tile_h, x0 : x0 + tile_w] = (38, 40, 44)
                if img_path.is_file():
                    im = _resize_rgb_fit(_read_png_rgb(img_path), tile_w, tile_h)
                    ih, iw, _ = im.shape
                    ox = x0 + (tile_w - iw) // 2
                    oy = y0 + header_h + (tile_h - ih) // 2
                    canvas[oy : oy + ih, ox : ox + iw] = im

        _write_png_rgb(out_path, canvas)
        written.append(out_path.as_posix())
    return written


def main() -> int:
    if _in_unreal():
        args_file = os.environ.get("OPEN_LEGEND_UE_ARGS_JSON")
        if args_file:
            payload = json.loads(Path(args_file).read_text(encoding="utf-8-sig"))
            _ue_capture(Path(payload["config"]), Path(payload["receipt"]) if payload.get("receipt") else None)
            return 0
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--config", type=Path, required=True)
        parser.add_argument("--receipt", type=Path)
        args, _ = parser.parse_known_args()
        _ue_capture(args.config, args.receipt)
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True, help="JSON look-dev capture specification")
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    parser.add_argument("--receipt", type=Path, help="JSON capture receipt output path (outside Git)")
    args, _ = parser.parse_known_args()

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_editor_script, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    cfg = json.loads(args.config.read_text(encoding="utf-8-sig"))
    receipt_path = args.receipt or (Path(cfg["outputDir"]).resolve() / "lookdev_receipt.json")
    if receipt_path.exists():
        receipt_path.unlink()
    log_path = studio_dir / "logs" / "lookdev_capture.log"

    args_json = studio_dir / "logs" / "lookdev_capture_args.json"
    args_json.parent.mkdir(parents=True, exist_ok=True)
    args_json.write_text(
        json.dumps({"config": args.config.resolve().as_posix(), "receipt": receipt_path.resolve().as_posix()}),
        encoding="utf-8",
    )

    # Run inside real offscreen Editor tick loop (`-ExecCmds=py ... -RenderOffscreen -d3d12 -sm6`)
    # so SkeletalMesh AnimSingleNodeInstance, ABP_Body_PostProcess RBF, Morph Targets, StudioFloor/Dome,
    # and Lumen temporal GI all evaluate identically to shipping runtime.
    rc = run_ue_editor_script(
        engine,
        uproject,
        Path(__file__),
        args_json=args_json,
        tick_loop=True,
        log_path=log_path,
    )
    if rc != 0 or not receipt_path.is_file():
        raise SystemExit(f"lookdev_capture failed (rc={rc}). See {log_path}")

    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    boards = _stitch_boards(cfg, receipt)
    if boards:
        receipt["boards"] = boards
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
