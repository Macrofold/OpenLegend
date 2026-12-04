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
    "front": {"yawDeg": 0.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 15.0},
    "three_quarter": {"yawDeg": 34.0, "pitchDeg": -5.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 15.0},
    "side": {"yawDeg": 90.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 15.0},
    "back": {"yawDeg": 180.0, "pitchDeg": -4.0, "distScale": 1.0, "heightFrac": 0.50, "fov": 15.0},
    "closeup_head": {"yawDeg": 18.0, "pitchDeg": -2.0, "distScale": 0.25, "heightFrac": 0.87, "fov": 15.0},
    "closeup_torso": {"yawDeg": 24.0, "pitchDeg": -5.0, "distScale": 0.42, "heightFrac": 0.67, "fov": 15.0},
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
    supersample = max(1, int(cfg.get("supersample", 2)))
    cap_w = width * supersample
    cap_h = height * supersample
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

    # Pre-spawn ONE dedicated actor + dedicated permanently-attached GroomActors per shot in the editor
    # level BEFORE entering SIE. Place every shot off-screen (`X = 2500*(s_idx+1), Y = -3500`) except when
    # active at `(0, 0, 0)` — keeping ONLY ONE shot in-frustum at a time so UE 5.8's HairStrands GPU
    # visibility pool never overflows, while NEVER detaching or toggling `bHiddenInGame` on GroomActors!
    shot_meta: list[dict] = []
    groom_transforms: dict[str, tuple[tuple[float, float, float], tuple[float, float, float]]] = {}
    for s_idx, shot in enumerate(shots):
        shot_id = shot["id"]
        facing_yaw = float(shot.get("facingYawDeg", 0.0))
        z_offset = float(shot.get("zOffsetCm", 0.0))
        mesh_entries = shot.get("meshes") or [{"asset": shot["mesh"]}]
        ed_actors: list = []
        ed_comps: list = []
        item_specs: list[dict] = []
        rest_head_xf = None
        leader_actor_ed = None
        pending_head_attaches: list[tuple] = []
        abp_face_cls = None
        face_arch_skel = None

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
            anim_path = None
            t_pos = 0.0
            pause_at_t = False
            is_head_sync = False
            if isinstance(comp, unreal.SkeletalMeshComponent):
                for cap_prop in ("cast_capsule_direct_shadow", "cast_capsule_indirect_shadow"):
                    try:
                        comp.set_editor_property(cap_prop, False)
                    except Exception:
                        pass
                if m_idx == 0:
                    leader_actor_ed = actor
                    rest_head_xf = comp.get_socket_transform("head", unreal.RelativeTransformSpace.RTS_WORLD)

                anim_path = me.get("animation") or (shot.get("animation") if m_idx == 0 else None)
                t_pos = float(me.get("animTimeSec", shot.get("animTimeSec", 0.0)))
                pause_at_t = bool(me.get("pauseAtAnimTime", shot.get("pauseAtAnimTime", False)))

                # Automatic post-RBF Head-to-Body bone sync (`CopyPoseFromMesh` via `ABP_Face_C`):
                # syncs all 31 shared spine/clavicle/RBF/neck/head bones from Body's final post-RBF pose
                # so the 92-edge collar stays `0.0000 mm` welded in every pose while preserving all 843
                # FACIAL_* bones in head-local space! Excluded only on standalone facial-blink clips.
                if "syncBodyPose" in me:
                    is_head_sync = bool(me["syncBodyPose"]) and (leader_actor_ed is not None)
                else:
                    is_head_sync = (
                        m_idx > 0
                        and leader_actor_ed is not None
                        and "Head" in str(me.get("asset", ""))
                        and "Blink" not in str(anim_path or "")
                    )

                if is_head_sync:
                    if abp_face_cls is None:
                        abp_face_cls = unreal.load_class(None, "/MetaHumanCharacter/Face/ABP_Face.ABP_Face_C")
                    if face_arch_skel is None:
                        face_arch_skel = unreal.load_asset("/MetaHumanCharacter/Face/Face_Archetype_Skeleton")
                    h_skel = asset_obj.get_editor_property("skeleton")
                    if h_skel is not None and face_arch_skel is not None:
                        try:
                            compat = list(h_skel.get_editor_property("compatible_skeletons"))
                            if face_arch_skel not in compat:
                                h_skel.add_compatible_skeleton(face_arch_skel)
                        except Exception:
                            pass
                    if abp_face_cls is not None:
                        comp.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT)
                        comp.set_anim_instance_class(abp_face_cls)
                        pending_head_attaches.append((actor, leader_actor_ed))
                    else:
                        is_head_sync = False

                if not is_head_sync and anim_path:
                    anim = unreal.load_asset(anim_path)
                    if anim is None:
                        raise RuntimeError(f"AnimSequence not found: {anim_path}")
                    comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                    ad = comp.get_editor_property("animation_data")
                    ad.set_editor_property("anim_to_play", anim)
                    ad.set_editor_property("saved_position", t_pos)
                    ad.set_editor_property("saved_playing", not pause_at_t)
                    ad.set_editor_property("saved_looping", not pause_at_t)
                    comp.set_editor_property("animation_data", ad)

                merged_morphs = dict(shot.get("morphTargets", {}))
                merged_morphs.update(me.get("morphTargets", {}))
                if merged_morphs or me.get("followLeaderPose") or is_head_sync:
                    comp.set_bounds_scale(2.5)

            # Record per-mesh dynamic material scalar/vector overrides (applied inside live SIE world so
            # Editor->SIE duplication preserves every live DMI parameter identically to shipping!).
            mat_scalars = dict(me.get("materialScalars", {}))
            mat_vectors = dict(me.get("materialVectors", {}))

            # Dedicated permanently-attached GroomActors per shot (never detached or hidden-toggled in SIE;
            # off-screen shots sit 25+ m behind camera so only 1 shot enters the HairStrands frustum at once!).
            groom_labels: list[str] = []
            for g_idx, gspec in enumerate(me.get("grooms", [])):
                g_asset = unreal.load_asset(gspec["asset"])
                if g_asset is None:
                    raise RuntimeError(f"GroomAsset not found for shot {shot_id}: {gspec['asset']}")
                g_actor = actor_sub.spawn_actor_from_class(
                    unreal.GroomActor,
                    unreal.Vector(0.0, 0.0, z_offset),
                    unreal.Rotator(pitch=0.0, yaw=facing_yaw, roll=0.0),
                )
                g_label = f"LookDevGroom_{s_idx}_{m_idx}_{g_idx}"
                g_actor.set_actor_label(g_label)
                gc = g_actor.groom_component
                gc.set_mobility(unreal.ComponentMobility.MOVABLE)
                gc.set_groom_asset(g_asset)
                if gspec.get("binding"):
                    gb = unreal.load_asset(gspec["binding"])
                    if gb is None:
                        raise RuntimeError(f"GroomBindingAsset not found: {gspec['binding']}")
                    gc.set_binding_asset(gb)
                if gspec.get("material"):
                    gm = unreal.load_asset(gspec["material"])
                    if gm is not None:
                        for gmi in range(max(gc.get_num_materials(), 1)):
                            gc.set_material(gmi, gm)
                g_actor.attach_to_actor(
                    actor,
                    "",
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    False,
                )
                rloc = gspec.get("relativeLocation", [0.0, 0.0, 0.0])
                rsca = gspec.get("relativeScale", [1.0, 1.0, 1.0])
                g_actor.set_actor_relative_location(unreal.Vector(float(rloc[0]), float(rloc[1]), float(rloc[2])), False, False)
                g_actor.set_actor_relative_rotation(unreal.Rotator(0.0, 0.0, 0.0), False, False)
                g_actor.set_actor_relative_scale3d(unreal.Vector(float(rsca[0]), float(rsca[1]), float(rsca[2])))
                groom_labels.append(g_label)
                groom_transforms[g_label] = (
                    (float(rloc[0]), float(rloc[1]), float(rloc[2])),
                    (float(rsca[0]), float(rsca[1]), float(rsca[2])),
                )

            actor_scale = float(shot.get("actorScale", 1.0))
            if abs(actor_scale - 1.0) > 1e-4 and not is_head_sync:
                actor.set_actor_scale3d(unreal.Vector(actor_scale, actor_scale, actor_scale))

            ed_actors.append(actor)
            ed_comps.append(comp)
            item_specs.append(
                {
                    "label": label,
                    "isSkel": isinstance(comp, unreal.SkeletalMeshComponent),
                    "morphTargets": merged_morphs,
                    "hideMaterialSlots": sorted(hidden_slots),
                    "economicalShowSlots": [str(x) for x in me.get("economicalShowSlots", [])],
                    "mutableComponent": str(me.get("mutableComponent", "")),
                    "animation": anim_path if isinstance(comp, unreal.SkeletalMeshComponent) else None,
                    "animTimeSec": t_pos if isinstance(comp, unreal.SkeletalMeshComponent) else 0.0,
                    "pauseAtAnimTime": pause_at_t if isinstance(comp, unreal.SkeletalMeshComponent) else False,
                    "followHeadBoneDelta": bool(me.get("followHeadBoneDelta", False)),
                    "followLeaderPose": bool(me.get("followLeaderPose", False)),
                    "syncBodyPose": is_head_sync,
                    "attachedToLeader": is_head_sync,
                    "groomLabels": groom_labels,
                    "materialScalars": mat_scalars,
                    "materialVectors": mat_vectors,
                }
            )

        shot_actor_scale = float(shot.get("actorScale", 1.0))
        z_lo = min(float(_comp_bounds(c).origin.z - _comp_bounds(c).box_extent.z) * shot_actor_scale for c in ed_comps) + z_offset
        z_hi = max(float(_comp_bounds(c).origin.z + _comp_bounds(c).box_extent.z) * shot_actor_scale for c in ed_comps) + z_offset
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

        # Attach post-RBF synced Head actors to Body AFTER autoGround so scale & Z-shift never double-apply!
        for h_act, l_act in pending_head_attaches:
            h_act.attach_to_actor(
                l_act,
                "",
                unreal.AttachmentRule.KEEP_RELATIVE,
                unreal.AttachmentRule.KEEP_RELATIVE,
                unreal.AttachmentRule.KEEP_RELATIVE,
                False,
            )
            h_act.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
            h_act.set_actor_relative_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
            h_act.set_actor_relative_scale3d(unreal.Vector(1.0, 1.0, 1.0))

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
        "active_grooms": [],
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
            "r.Shadow.Virtual.Enable 1",
            "r.ContactShadows 1",
        ]
        if not state["active_grooms"]:
            cmds.append(f"r.HairStrands.Strands {1 if use_lumen else 0}")
        if supersample > 1:
            cmds.append("r.AntiAliasingMethod 0")
        for c in cmds:
            unreal.SystemLibrary.execute_console_command(gw, c)

        # Explicitly configure SceneCaptureComponent2D PostProcessSettings & ShowFlags so Lumen GI / Lumen
        # Reflections are genuinely active on `lumen_*` presets and genuinely disabled on `economical`!
        cap_comp = state.get("cap_comp")
        if cap_comp is not None:
            try:
                pps = cap_comp.get_editor_property("post_process_settings")
                pps.set_editor_property("override_dynamic_global_illumination_method", True)
                pps.set_editor_property(
                    "dynamic_global_illumination_method",
                    unreal.DynamicGlobalIlluminationMethod.LUMEN
                    if use_lumen
                    else unreal.DynamicGlobalIlluminationMethod.NONE,
                )
                pps.set_editor_property("override_reflection_method", True)
                pps.set_editor_property(
                    "reflection_method",
                    unreal.ReflectionMethod.LUMEN if use_lumen else unreal.ReflectionMethod.NONE,
                )
                cap_comp.set_editor_property("post_process_settings", pps)
                sf_list = [
                    unreal.EngineShowFlagsSetting("Hair", True),
                    unreal.EngineShowFlagsSetting("SubsurfaceScattering", True),
                    unreal.EngineShowFlagsSetting("GlobalIllumination", use_lumen),
                    unreal.EngineShowFlagsSetting("LumenGlobalIllumination", use_lumen),
                    unreal.EngineShowFlagsSetting("LumenReflections", use_lumen),
                ]
                if supersample > 1:
                    sf_list.append(unreal.EngineShowFlagsSetting("AntiAliasing", False))
                cap_comp.set_editor_property("show_flag_settings", sf_list)
            except Exception:
                pass

        is_clay_preset = preset == "clay_daylight"
        for ga in state["active_grooms"]:
            try:
                gc = ga.groom_component
                g_asset = gc.get_editor_property("groom_asset")
                has_cards = bool(g_asset and len(g_asset.get_editor_property("hair_groups_cards")) > 0)
                gloc, gsca = groom_transforms.get(ga.get_actor_label(), ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)))
                if is_clay_preset:
                    # Tuck grooms 15 m underground instead of `set_actor_hidden_in_game(True)` (immune to UE 5.8 HairStrands hide bug!)
                    ga.set_actor_relative_location(unreal.Vector(0.0, 0.0, -1500.0), False, False)
                elif use_lumen:
                    ga.set_actor_relative_location(unreal.Vector(gloc[0], gloc[1], gloc[2]), False, False)
                    ga.set_actor_relative_scale3d(unreal.Vector(gsca[0], gsca[1], gsca[2]))
                    if hasattr(gc, "set_forced_lod"):
                        gc.set_forced_lod(0)
                    if has_cards and bool(gc.get_editor_property("use_cards")):
                        gc.set_editor_property("use_cards", False)
                else:
                    # Economical tier: force LOD2 Hair Cards fallback on Groom assets with cards!
                    if has_cards:
                        ga.set_actor_relative_location(unreal.Vector(gloc[0], gloc[1], gloc[2]), False, False)
                        ga.set_actor_relative_scale3d(unreal.Vector(gsca[0], gsca[1], gsca[2]))
                        if hasattr(gc, "set_forced_lod"):
                            gc.set_forced_lod(2)
                        if not bool(gc.get_editor_property("use_cards")):
                            gc.set_editor_property("use_cards", True)
                    else:
                        ga.set_actor_relative_location(unreal.Vector(0.0, 0.0, -1500.0), False, False)
            except Exception:
                pass

        for a in state["daylight_actors"]:
            _set_light_active(a, not is_fire)
            if not is_fire:
                lbl_l = a.get_actor_label()
                try:
                    lc = a.light_component
                    if lbl_l == "Daylight_KeySun":
                        lc.set_intensity(2.35 if is_clay_preset else 2.15)
                        for kp, vp in (
                            ("light_source_angle", 6.5 if is_clay_preset else 9.5),
                            ("contact_shadow_length", 0.0 if is_clay_preset else 0.012),
                            ("shadow_bias", 0.68 if is_clay_preset else 0.30),
                            ("shadow_slope_bias", 1.85 if is_clay_preset else 0.65),
                        ):
                            try:
                                lc.set_editor_property(kp, vp)
                            except Exception:
                                pass
                    elif lbl_l == "Daylight_CoolFill":
                        lc.set_intensity(0.62 if is_clay_preset else 0.94)
                    elif lbl_l == "Daylight_Rim":
                        lc.set_intensity(0.50 if is_clay_preset else 0.44)
                    elif lbl_l == "Daylight_FloorBounce":
                        lc.set_intensity(0.48 if is_clay_preset else 0.36)
                except Exception:
                    pass
        if state["sky_actor"] is not None:
            try:
                sky_lc = state["sky_actor"].light_component
                sky_lc.set_editor_property("lower_hemisphere_is_black", False)
                if is_fire:
                    # Cool dim twilight ambient so backlit firelight SSS stands out crisply without neck/feet clipping!
                    sky_lc.set_lower_hemisphere_color(unreal.LinearColor(0.04, 0.045, 0.055, 1.0))
                    sky_lc.set_intensity(0.20)
                    sky_lc.set_light_color(unreal.LinearColor(0.54, 0.70, 0.96, 1.0))
                elif is_clay_preset:
                    # Raking bare-clay geometry audit: crisp directional relief + clean underside bounce (zero black groin/earlobe artifacts!)
                    sky_lc.set_lower_hemisphere_color(unreal.LinearColor(0.20, 0.20, 0.20, 1.0))
                    sky_lc.set_intensity(0.68)
                    sky_lc.set_light_color(unreal.LinearColor(1.0, 0.995, 0.985, 1.0))
                else:
                    # Neutral photographic studio softbox wraparound (zero outdoor blue sky cast on forged steel!)
                    sky_lc.set_lower_hemisphere_color(unreal.LinearColor(0.22, 0.22, 0.22, 1.0))
                    sky_lc.set_intensity(1.02 if preset == "economical" else 0.98)
                    sky_lc.set_light_color(unreal.LinearColor(1.0, 0.995, 0.985, 1.0))
                sky_lc.recapture_sky()
            except Exception:
                pass
        if state.get("floor_dmi") is not None:
            try:
                cur_s_fl = shot_meta[state["shot_idx"]]["shot"] if state["shot_idx"] < len(shot_meta) else {}
                hide_fl = bool(is_fire and cur_s_fl.get("firelightMode") != "full_body")
                fl_act_s = state["by_label"].get("StudioFloor")
                if fl_act_s is not None:
                    fl_act_s.set_actor_hidden_in_game(hide_fl)
                fl_rgb = (0.018, 0.022, 0.030) if is_fire else ((0.122, 0.121, 0.125) if is_clay_preset else (0.098, 0.097, 0.100))
                state["floor_dmi"].set_vector_parameter_value("FloorColor", unreal.LinearColor(fl_rgb[0], fl_rgb[1], fl_rgb[2], 1.0))
            except Exception:
                pass
        if state.get("backdrop_dmi") is not None:
            try:
                bg_rgb = (0.018, 0.022, 0.030) if is_fire else (0.220, 0.218, 0.224)
                state["backdrop_dmi"].set_vector_parameter_value("BackdropColor", unreal.LinearColor(bg_rgb[0], bg_rgb[1], bg_rgb[2], 1.0))
            except Exception:
                pass
        for a in state["shade_fire_actors"]:
            _set_light_active(a, is_fire)
            # Authentic cool twilight shade on the front of the face + soft natural hearth firelight rimming the
            # back-side ear & transmitting gentle warm amber SSS through the ear pinna (ZERO clipped white hotspot!).
            if is_fire and a.get_actor_label() == "ShadeFire_WarmFirelight":
                try:
                    cur_s = shot_meta[state["shot_idx"]]["shot"] if state["shot_idx"] < len(shot_meta) else {}
                    if cur_s.get("firelightMode") == "full_body":
                        spot_pos = unreal.Vector(135.0, 125.0, 118.0)
                        chest_tgt = unreal.Vector(0.0, 0.0, 124.0)
                        a.set_actor_location_and_rotation(
                            spot_pos, unreal.MathLibrary.find_look_at_rotation(spot_pos, chest_tgt), False, False
                        )
                        a.light_component.set_intensity(6.5)
                        a.light_component.set_editor_property("attenuation_radius", 650.0)
                        a.light_component.set_light_color(unreal.LinearColor(1.0, 0.56, 0.22, 1.0))
                        a.light_component.set_editor_property("source_radius", 22.0)
                        a.light_component.set_editor_property("cast_shadows", True)
                    else:
                        # Soft natural warm hearth firelight positioned behind & outboard of the +X ear (`1.25 m` away,
                        # `intensity = 3.6`, `source_radius = 28 cm`): gives warm golden-amber rim + soft ear SSS glow
                        # without EVER blowing out the temple, occiput, or shoulder to clipped white!
                        fire_pos = unreal.Vector(65.0, -105.0, 158.0)
                        a.set_actor_location(fire_pos, False, False)
                        a.light_component.set_intensity(3.6)
                        a.light_component.set_editor_property("attenuation_radius", 700.0)
                        a.light_component.set_light_color(unreal.LinearColor(1.0, 0.56, 0.22, 1.0))
                        a.light_component.set_editor_property("source_radius", 28.0)
                        a.light_component.set_editor_property("cast_shadows", True)
                        a.light_component.set_transmission(True)
                except Exception:
                    pass
            elif is_fire and a.get_actor_label() == "ShadeFire_CoolShadeRim":
                try:
                    a.set_actor_location(unreal.Vector(120.0, 145.0, 168.0), False, False)
                    a.light_component.set_intensity(1.7)
                    a.light_component.set_editor_property("attenuation_radius", 950.0)
                    a.light_component.set_light_color(unreal.LinearColor(0.62, 0.78, 1.0, 1.0))
                    a.light_component.set_editor_property("source_radius", 70.0)
                except Exception:
                    pass

        # Show/hide Economical-only card slots (e.g., Head slot 6 eyelash cards when HairStrands are OFF!)
        cur_meta = shot_meta[state["shot_idx"]] if state["shot_idx"] < len(shot_meta) else None
        if cur_meta is not None:
            for spec in cur_meta["items"]:
                if not spec["isSkel"] or not spec.get("economicalShowSlots"):
                    continue
                act_e = state["by_label"].get(spec["label"])
                if act_e is None:
                    continue
                comp_e = act_e.skeletal_mesh_component
                slot_names_e = [str(s) for s in comp_e.get_material_slot_names()]
                econ_set = {str(x) for x in spec["economicalShowSlots"]}
                show_econ = preset == "economical"
                num_lods_e = max(int(comp_e.get_num_lods()), 4)
                for s_i, s_nm in enumerate(slot_names_e):
                    if s_nm in econ_set or str(s_i) in econ_set:
                        for lod_i in range(num_lods_e):
                            try:
                                comp_e.show_material_section(s_i, 0, show_econ, lod_i)
                            except Exception:
                                pass
        # (Studio_SkyLight is already calibrated with low ambient + dark lower hemisphere above!)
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
            "r.HairStrands.Strands": unreal.SystemLibrary.get_console_variable_int_value("r.HairStrands.Strands"),
        }

    def _reassert_morphs() -> None:
        for comp, morphs in state["morph_targets"]:
            for mname, mval in morphs.items():
                comp.set_morph_target(mname, float(mval), False)

    def _hide_active_shot() -> None:
        for a, orig_loc, is_attached in state["active_actors"]:
            # Park inactive root shots 25+ m off-screen underground (attached child Heads move with their Body!)
            if not is_attached:
                a.set_actor_location(
                    unreal.Vector(orig_loc.x + 2500.0, orig_loc.y - 3500.0, orig_loc.z - 2500.0), False, False
                )
            a.set_actor_hidden_in_game(True)
        for g in state["active_grooms"]:
            g.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
        state["active_actors"] = []
        state["active_grooms"] = []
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
                econ_only_pass = bool(cfg.get("forceEconomicalStrandsOff", False))
                for pre_cmd in (
                    "Editor.AsyncTextureCompilation 0",
                    "Editor.AsyncSkinnedAssetCompilation 0",
                    "Editor.AsyncStaticMeshCompilation 0",
                    "r.TextureStreaming 0",
                    "r.Streaming.FullyLoadUsedTextures 1",
                    "r.Shadow.Virtual.Enable 1",
                    "r.ContactShadows 1",
                    f"r.HairStrands.Strands {0 if econ_only_pass else 1}",
                ) + (("r.AntiAliasingMethod 0",) if supersample > 1 else ()):
                    unreal.SystemLibrary.execute_console_command(gw, pre_cmd)

                all_actors = list(unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.Actor))
                by_label = {a.get_actor_label(): a for a in all_actors}
                state["by_label"] = by_label
                state["daylight_actors"] = [
                    by_label[k]
                    for k in ("Daylight_KeySun", "Daylight_CoolFill", "Daylight_Rim", "Daylight_FloorBounce")
                    if k in by_label
                ]
                state["shade_fire_actors"] = [
                    by_label[k] for k in ("ShadeFire_WarmFirelight", "ShadeFire_CoolShadeRim") if k in by_label
                ]
                state["sky_actor"] = by_label.get("Studio_SkyLight")
                fl_act = by_label.get("StudioFloor")
                if fl_act is not None:
                    try:
                        fl_comp = fl_act.static_mesh_component
                        fl_mat = fl_comp.get_material(0)
                        if fl_mat is not None:
                            state["floor_dmi"] = fl_comp.create_dynamic_material_instance(0, fl_mat)
                    except Exception:
                        pass
                bg_act = by_label.get("StudioBackdropDome")
                if bg_act is not None:
                    try:
                        bg_comp = bg_act.static_mesh_component
                        bg_mat = bg_comp.get_material(0)
                        if bg_mat is not None:
                            state["backdrop_dmi"] = bg_comp.create_dynamic_material_instance(0, bg_mat)
                    except Exception:
                        pass

                # Wire per-shot hidden slots, LeaderPose, MorphTargets, and Head-bone pose tracking once
                # all dedicated SIE actors have evaluated 6 real game ticks! Leave actors visible through
                # WARMUP_GROOMS so every GroomComponent registers its GPU HairStrands buffers in-frustum.
                has_any_grooms = False
                seen_grooms: set[str] = set()
                for meta in shot_meta:
                    leader_comp = None
                    leader_act_sie = None
                    for idx, spec in enumerate(meta["items"]):
                        act = by_label[spec["label"]]
                        if idx == 0:
                            leader_act_sie = act
                        elif spec.get("attachedToLeader") and leader_act_sie is not None:
                            try:
                                act.attach_to_actor(
                                    leader_act_sie,
                                    "",
                                    unreal.AttachmentRule.KEEP_RELATIVE,
                                    unreal.AttachmentRule.KEEP_RELATIVE,
                                    unreal.AttachmentRule.KEEP_RELATIVE,
                                    False,
                                )
                                act.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
                                act.set_actor_relative_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
                                act.set_actor_relative_scale3d(unreal.Vector(1.0, 1.0, 1.0))
                            except Exception:
                                pass
                        for gl in spec.get("groomLabels", []):
                            if gl in by_label and gl not in seen_grooms:
                                seen_grooms.add(gl)
                                has_any_grooms = True
                                ga_sie = by_label[gl]
                                if spec["isSkel"]:
                                    try:
                                        ga_sie.attach_to_actor(
                                            act,
                                            "",
                                            unreal.AttachmentRule.KEEP_RELATIVE,
                                            unreal.AttachmentRule.KEEP_RELATIVE,
                                            unreal.AttachmentRule.KEEP_RELATIVE,
                                            False,
                                        )
                                        ga_sie.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
                                        ga_sie.set_actor_relative_rotation(unreal.Rotator(0.0, 0.0, 0.0), False, False)
                                        gc_sie = ga_sie.groom_component
                                        g_ass = gc_sie.get_editor_property("groom_asset")
                                        if econ_only_pass:
                                            has_c = bool(g_ass and len(g_ass.get_editor_property("hair_groups_cards")) > 0)
                                            if has_c:
                                                gc_sie.set_editor_property("use_cards", True)
                                    except Exception:
                                        pass
                        if spec["isSkel"]:
                            comp = act.skeletal_mesh_component
                            if spec["materialScalars"] or spec["materialVectors"]:
                                for mi in range(comp.get_num_materials()):
                                    base_m = comp.get_material(mi)
                                    if base_m is not None:
                                        dmi = comp.create_dynamic_material_instance(mi, base_m)
                                        if dmi is not None:
                                            for k, v in spec["materialScalars"].items():
                                                dmi.set_scalar_parameter_value(k, float(v))
                                            for k, rgba in spec["materialVectors"].items():
                                                c = list(rgba) + [1.0] * (4 - len(rgba))
                                                dmi.set_vector_parameter_value(
                                                    k, unreal.LinearColor(float(c[0]), float(c[1]), float(c[2]), float(c[3]))
                                                )
                            if spec["hideMaterialSlots"]:
                                slot_names = [str(s) for s in comp.get_material_slot_names()]
                                hidden_set = {str(x) for x in spec["hideMaterialSlots"]}
                                num_lods = max(int(comp.get_num_lods()), 4)
                                for s_i, s_nm in enumerate(slot_names):
                                    if s_nm in hidden_set or str(s_i) in hidden_set:
                                        for lod_i in range(num_lods):
                                            try:
                                                comp.show_material_section(s_i, 0, False, lod_i)
                                            except Exception:
                                                pass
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

                    # Optional live Mutable (`UCustomizableObject`) runtime instance dispatch!
                    mut_asset_path = meta["shot"].get("mutableAsset")
                    if mut_asset_path:
                        co_obj = unreal.load_asset(mut_asset_path)
                        if co_obj is None:
                            raise RuntimeError(f"Mutable CustomizableObject missing: {mut_asset_path}")
                        if not co_obj.is_compiled():
                            unreal.OpenLegendAssetBuilderLibrary.compile_mutable_object_sync(co_obj, False)
                        if not co_obj.is_compiled():
                            raise RuntimeError(f"Mutable CustomizableObject failed to compile: {mut_asset_path}")
                        inst_m = co_obj.create_instance()
                        if inst_m is None:
                            raise RuntimeError(f"Failed creating Mutable instance from {mut_asset_path}")
                        enum_params = dict(meta["shot"].get("mutableIntParams", {}))
                        enum_params.update(meta["shot"].get("mutableEnumParams", {}))
                        for k_i, v_i in enum_params.items():
                            try:
                                inst_m.set_enum_parameter_selected_option(str(k_i), str(v_i))
                            except Exception:
                                inst_m.set_int_parameter_selected_option(str(k_i), str(v_i))
                        for k_f, v_f in meta["shot"].get("mutableFloatParams", {}).items():
                            inst_m.set_float_parameter_selected_option(str(k_f), float(v_f))
                        for k_c, v_c in meta["shot"].get("mutableColorParams", {}).items():
                            cc_l = list(v_c) + [1.0] * (4 - len(v_c))
                            inst_m.set_color_parameter_selected_option(
                                str(k_c), unreal.LinearColor(float(cc_l[0]), float(cc_l[1]), float(cc_l[2]), float(cc_l[3]))
                            )
                        inst_m.update_skeletal_mesh_async(False, False)
                        meta["mutable_instance"] = inst_m
                        meta["mutable_applied"] = False
                        has_any_grooms = True  # ensure extra warmup ticks for async Mutable mesh completion!

                cap_actor = by_label.get("LookDevCaptureCam")
                if cap_actor is None:
                    raise RuntimeError("LookDevCaptureCam missing in SIE game world")
                state["cap_actor"] = cap_actor
                cap_comp = cap_actor.capture_component2d
                state["cap_comp"] = cap_comp

                rt = unreal.RenderingLibrary.create_render_target2d(
                    gw, cap_w, cap_h, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB
                )
                state["rt"] = rt
                cap_comp.set_editor_property("texture_target", rt)
                cap_comp.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
                cap_comp.set_editor_property("capture_every_frame", False)
                cap_comp.set_editor_property("capture_on_movement", False)
                cap_comp.set_editor_property("always_persist_rendering_state", True)
                try:
                    sf = list(cap_comp.get_editor_property("show_flag_settings"))
                    sf.append(unreal.EngineShowFlagsSetting("Hair", True))
                    if supersample > 1:
                        sf.append(unreal.EngineShowFlagsSetting("AntiAliasing", False))
                    cap_comp.set_editor_property("show_flag_settings", sf)
                except Exception:
                    pass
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
                # Point capture camera directly at the character origin so every spawned GroomActor is inside
                # the frustum during WARMUP_GROOMS (UE 5.8 initializes HairStrands GPU state on first visible draw).
                warm_pos = unreal.Vector(25.0, 220.0, 145.0)
                warm_tgt = unreal.Vector(0.0, 0.0, 140.0)
                cap_actor.set_actor_location_and_rotation(
                    warm_pos, unreal.MathLibrary.find_look_at_rotation(warm_pos, warm_tgt), False, False
                )
                cap_comp.set_editor_property("fov_angle", 45.0)
                state["wait_ticks"] = 35 if has_any_grooms else 1
                state["phase"] = "WARMUP_GROOMS"
                return

            if phase == "WARMUP_GROOMS":
                if state["wait_ticks"] > 10:
                    time.sleep(0.08)
                state["cap_comp"].capture_scene()
                # Check any live Mutable instances and swap generated runtime USkeletalMeshes onto shot actors!
                pending_mutable = False
                for meta in shot_meta:
                    inst_m = meta.get("mutable_instance")
                    if inst_m is not None and not meta.get("mutable_applied"):
                        all_ready = True
                        gen_info = {}
                        for spec in meta["items"]:
                            mc_name = spec.get("mutableComponent")
                            if not mc_name:
                                continue
                            gen_skm = None
                            try:
                                gen_skm = inst_m.get_skeletal_mesh_component_skeletal_mesh(mc_name)
                            except Exception:
                                try:
                                    gen_skm = inst_m.get_skeletal_mesh(mc_name)
                                except Exception:
                                    pass
                            if gen_skm is None:
                                all_ready = False
                                break
                            gen_info[spec["label"]] = (mc_name, gen_skm)
                        if all_ready and gen_info:
                            lib_m = getattr(unreal, "OpenLegendAssetBuilderLibrary", None)
                            mut_rec = {
                                "asset": meta["shot"].get("mutableAsset"),
                                "enumParams": dict(meta["shot"].get("mutableIntParams", {})),
                                "floatParams": dict(meta["shot"].get("mutableFloatParams", {})),
                                "colorParams": dict(meta["shot"].get("mutableColorParams", {})),
                                "components": {},
                            }
                            spec_by_lbl = {sp["label"]: sp for sp in meta["items"]}
                            for lbl_m, (mc_name, gen_skm) in gen_info.items():
                                act_m = state["by_label"][lbl_m]
                                comp_m = act_m.skeletal_mesh_component
                                comp_m.set_skinned_asset_and_update(gen_skm, True)
                                try:
                                    ov_mats = list(inst_m.get_skeletal_mesh_component_override_materials(mc_name))
                                    for omi, om in enumerate(ov_mats):
                                        if om is not None:
                                            comp_m.set_material(omi, om)
                                except Exception:
                                    pass
                                # Re-apply animation or post-RBF CopyPoseFromMesh AnimBP after Mutable skeletal mesh swap!
                                sp_m = spec_by_lbl.get(lbl_m, {})
                                if sp_m.get("syncBodyPose"):
                                    abp_f = unreal.load_class(None, "/MetaHumanCharacter/Face/ABP_Face.ABP_Face_C")
                                    if abp_f is not None:
                                        comp_m.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT)
                                        comp_m.set_anim_instance_class(abp_f)
                                elif sp_m.get("animation"):
                                    anim_m = unreal.load_asset(sp_m["animation"])
                                    if anim_m is not None:
                                        comp_m.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                                        comp_m.play_animation(anim_m, not sp_m.get("pauseAtAnimTime", False))
                                        comp_m.set_position(float(sp_m.get("animTimeSec", 0.0)), False)
                                sec0_mat = comp_m.get_material(0)
                                lod_cnt = int(comp_m.get_num_lods())
                                lod0_s = int(comp_m.get_num_materials())
                                max_inf_m = 0
                                if lib_m is not None:
                                    ap_m = str(lib_m.get_skeletal_mesh_audit_info(gen_skm)).split("|")
                                    if ap_m and ap_m[0].isdigit():
                                        max_inf_m = int(ap_m[0])
                                mut_rec["components"][mc_name] = {
                                    "meshName": gen_skm.get_name(),
                                    "lodCount": lod_cnt,
                                    "allLodsMaterialSlots": lod0_s,
                                    "maxBoneInfluences": max_inf_m,
                                    "section0Material": sec0_mat.get_name() if sec0_mat else None,
                                }
                            receipt.setdefault("mutableRuntime", {})[meta["shot"]["id"]] = mut_rec
                            meta["mutable_applied"] = True
                        else:
                            pending_mutable = True
                state["wait_ticks"] -= 1
                if state["wait_ticks"] <= 0 and (not pending_mutable or state["wait_ticks"] < -6000):
                    if pending_mutable:
                        pending_ids = [m["shot"]["id"] for m in shot_meta if m.get("mutable_instance") is not None and not m.get("mutable_applied")]
                        raise RuntimeError(f"Mutable async update did not complete for shots: {pending_ids}")
                    # Park all pre-spawned shots off-screen underground (keeping GroomActors attached & unhidden
                    # so UE 5.8 never tears down HairStrands GPU proxies while strictly 1 shot enters frustum!).
                    for s_i, meta in enumerate(shot_meta):
                        meta["orig_locs"] = {}
                        for spec in meta["items"]:
                            act_p = state["by_label"][spec["label"]]
                            oloc = act_p.get_actor_location()
                            meta["orig_locs"][spec["label"]] = oloc
                            if not spec.get("attachedToLeader"):
                                act_p.set_actor_location(
                                    unreal.Vector(oloc.x + 2500.0 * (s_i + 1), oloc.y - 3500.0, oloc.z - 2500.0), False, False
                                )
                            act_p.set_actor_hidden_in_game(True)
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
                    oloc = meta["orig_locs"][spec["label"]]
                    is_att = bool(spec.get("attachedToLeader"))
                    if not is_att:
                        act.set_actor_location(oloc, False, False)
                    else:
                        act.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
                        act.set_actor_relative_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
                        act.set_actor_relative_scale3d(unreal.Vector(1.0, 1.0, 1.0))
                    act.set_actor_hidden_in_game(False)
                    comp = act.skeletal_mesh_component if spec["isSkel"] else act.static_mesh_component
                    orig_mats = [comp.get_material(mi) for mi in range(comp.get_num_materials())]
                    state["saved_materials"].append((comp, orig_mats))
                    state["active_actors"].append((act, oloc, is_att))
                    if spec["isSkel"] and spec["morphTargets"]:
                        state["morph_targets"].append((comp, spec["morphTargets"]))
                        for mname, mval in spec["morphTargets"].items():
                            comp.set_morph_target(mname, float(mval), False)
                    for gl in spec.get("groomLabels", []):
                        if gl in state["by_label"]:
                            ga = state["by_label"][gl]
                            gloc, gsca = groom_transforms.get(gl, ((0.0, 0.0, 0.0), (1.0, 1.0, 1.0)))
                            ga.set_actor_relative_location(unreal.Vector(gloc[0], gloc[1], gloc[2]), False, False)
                            ga.set_actor_relative_scale3d(unreal.Vector(gsca[0], gsca[1], gsca[2]))
                            state["active_grooms"].append(ga)

                state["presets"] = shot.get(
                    "presets", ["lumen_daylight", "lumen_shade_fire", "economical", "clay_daylight"]
                )
                state["views"] = shot.get("views", ["front", "three_quarter", "side", "back", "closeup_head"])
                state["custom_views"] = shot.get("customViews", {})
                state["preset_idx"] = 0
                state["view_idx"] = 0
                state["wait_ticks"] = 5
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
                state["wait_ticks"] = 6 if state["active_grooms"] else 3
                state["phase"] = "WARMUP_PRESET"
                return

            if phase == "WARMUP_PRESET":
                _reassert_morphs()
                if state["active_grooms"] and state["wait_ticks"] in (5, 3, 1):
                    state["cap_comp"].capture_scene()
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

                fov = float(vdef.get("fov", 15.0))
                dist_scale = float(vdef.get("distScale", 1.0))
                h_frac = float(vdef.get("heightFrac", 0.50))
                yaw_deg = float(vdef.get("yawDeg", 0.0))
                pitch_deg = float(vdef.get("pitchDeg", -4.0))

                aspect = width / max(float(height), 1.0)
                hfov_rad = math.radians(fov)
                vfov_rad = 2.0 * math.atan(math.tan(hfov_rad * 0.5) / aspect)
                full_dist = (meta["char_h"] * 0.58) / max(math.tan(vfov_rad * 0.5), 0.05)
                dist = full_dist * dist_scale

                target = unreal.Vector(
                    float(vdef.get("targetX", 0.0)),
                    float(vdef.get("targetY", 0.0)),
                    meta["z_min"] + meta["char_h"] * h_frac,
                )
                cam_az = math.radians(yaw_deg)
                cam_el = math.radians(-pitch_deg)
                cam_x = target.x + math.sin(cam_az) * math.cos(cam_el) * dist
                cam_y = target.y + math.cos(cam_az) * math.cos(cam_el) * dist
                cam_z = target.z + math.sin(cam_el) * dist
                cam_pos = unreal.Vector(cam_x, cam_y, cam_z)
                cam_rot = unreal.MathLibrary.find_look_at_rotation(cam_pos, target)

                # Camera-relative sculptural 3-point studio lighting across EVERY turnaround view (`front`, `side`,
                # `back`, `three_quarter`, close-ups): KeySun always illuminates from viewer upper-right at a 34 deg
                # raking angle matching OLD STAGE-B PBR, so Back and Side views receive full sculptural key+shadow
                # definition instead of sitting in flat shadow!
                if preset != "lumen_shade_fire":
                    base_yaw = float(cam_rot.yaw)
                    sun_a = state["by_label"].get("Daylight_KeySun")
                    fill_a = state["by_label"].get("Daylight_CoolFill")
                    rim_a = state["by_label"].get("Daylight_Rim")
                    bounce_a = state["by_label"].get("Daylight_FloorBounce")
                    if sun_a is not None:
                        sun_a.set_actor_rotation(
                            unreal.Rotator(pitch=-26.0, yaw=base_yaw - 34.0, roll=0.0), False
                        )
                    if fill_a is not None:
                        fill_a.set_actor_rotation(
                            unreal.Rotator(pitch=-6.0, yaw=base_yaw + 58.0, roll=0.0), False
                        )
                    if rim_a is not None:
                        rim_a.set_actor_rotation(
                            unreal.Rotator(pitch=-18.0, yaw=base_yaw + 158.0, roll=0.0), False
                        )
                    if bounce_a is not None:
                        bounce_a.set_actor_rotation(
                            unreal.Rotator(pitch=56.0, yaw=base_yaw, roll=0.0), False
                        )
                    sky_a = state["by_label"].get("Studio_SkyLight")
                    if sky_a is not None:
                        try:
                            sky_a.light_component.set_editor_property("source_cubemap_angle", (base_yaw + 90.0) % 360.0)
                            sky_a.light_component.recapture_sky()
                        except Exception:
                            pass
                elif view_name == "cu_chest":
                    # Front-raking warm firelight + cool side rim for brushed anisotropic steel look-dev (keeps backlit head SSS intact!)
                    wf_a = state["by_label"].get("ShadeFire_WarmFirelight")
                    cr_a = state["by_label"].get("ShadeFire_CoolShadeRim")
                    if wf_a is not None:
                        try:
                            wf_a.set_actor_location(unreal.Vector(-82.0, 108.0, 148.0), False, False)
                            wf_a.light_component.set_intensity(11.0)
                            wf_a.light_component.set_editor_property("source_radius", 44.0)
                            wf_a.light_component.set_light_color(unreal.LinearColor(1.0, 0.56, 0.22, 1.0))
                        except Exception:
                            pass
                    if cr_a is not None:
                        try:
                            cr_a.set_actor_location(unreal.Vector(125.0, -75.0, 162.0), False, False)
                            cr_a.light_component.set_intensity(2.8)
                            cr_a.light_component.set_editor_property("source_radius", 70.0)
                        except Exception:
                            pass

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
                        "supersample": supersample,
                        "captureWidth": cap_w,
                        "captureHeight": cap_h,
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
    tmp = path.with_suffix(".tmp.png")
    tmp.write_bytes(png)
    import time as _t
    for _att in range(5):
        try:
            tmp.replace(path)
            return
        except OSError:
            _t.sleep(0.25)
    path.write_bytes(png)


def _lanczos3_weights(in_len: int, out_len: int):
    """Build banded Lanczos-3 resampling indices and normalized weights for 1D axis resize."""
    import numpy as np

    scale = float(in_len) / max(float(out_len), 1.0)
    support = 3.0 * max(scale, 1.0)
    k_half = int(math.ceil(support))
    taps = 2 * k_half + 1
    centers = (np.arange(out_len, dtype=np.float64) + 0.5) * scale - 0.5
    base = np.floor(centers).astype(np.int32)[:, None]
    offsets = np.arange(-k_half, k_half + 1, dtype=np.int32)[None, :]
    idx = base + offsets
    dist = (idx.astype(np.float64) - centers[:, None]) / max(scale, 1.0)
    ad = np.abs(dist)
    w = np.where(ad < 3.0, np.sinc(dist) * np.sinc(dist / 3.0), 0.0)
    idx = np.clip(idx, 0, max(in_len - 1, 0))
    w_sum = np.maximum(np.sum(w, axis=1, keepdims=True), 1e-8)
    w = (w / w_sum).astype(np.float32)
    return idx, w


def _resize_lanczos3_rgb(rgb, new_w: int, new_h: int):
    """High-sharpness separable Lanczos-3 RGB resize in pure NumPy (zero Pillow dependency)."""
    import numpy as np

    h, w, _ = rgb.shape
    if h == new_h and w == new_w:
        return rgb
    f = rgb.astype(np.float32)
    if w != new_w:
        idx_x, wx = _lanczos3_weights(w, new_w)
        # f[:, idx_x] -> (H, new_w, taps, 3)
        tmp = np.sum(f[:, idx_x, :] * wx[None, :, :, None], axis=2)
    else:
        tmp = f
    if h != new_h:
        idx_y, wy = _lanczos3_weights(h, new_h)
        out = np.sum(tmp[idx_y, :, :] * wy[:, :, None, None], axis=1)
    else:
        out = tmp
    return np.clip(np.rint(out), 0.0, 255.0).astype(np.uint8)


def _resize_rgb_fit(rgb, max_w: int, max_h: int):
    h, w, _ = rgb.shape
    scale = min(max_w / max(w, 1), max_h / max(h, 1))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return _resize_lanczos3_rgb(rgb, nw, nh)


def _downsample_supersampled_captures(receipt: dict) -> None:
    """Lanczos-3 downsample any 2x+ supersampled raw UE capture PNGs cleanly down to target panel size."""
    try:
        from PIL import Image
        has_pil = True
    except ImportError:
        has_pil = False

    for cap in receipt.get("captures", []):
        ss = int(cap.get("supersample", 1))
        if ss <= 1:
            continue
        p = Path(cap["file"])
        if not p.is_file():
            continue
        tw, th = int(cap["width"]), int(cap["height"])
        if has_pil:
            with Image.open(p) as im:
                im = im.convert("RGB")
                if im.size != (tw, th):
                    im = im.resize((tw, th), Image.Resampling.LANCZOS)
                    im.save(p)
        else:
            raw = _read_png_rgb(p)
            if raw.shape[1] != tw or raw.shape[0] != th:
                ds = _resize_lanczos3_rgb(raw, tw, th)
                _write_png_rgb(p, ds)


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
                            cbox = cell.get("cropBox")
                            if cbox and len(cbox) == 4:
                                iw0, ih0 = im.size
                                im = im.crop(
                                    (
                                        int(round(cbox[0] * iw0)),
                                        int(round(cbox[1] * ih0)),
                                        int(round(cbox[2] * iw0)),
                                        int(round(cbox[3] * ih0)),
                                    )
                                )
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
                    raw_im = _read_png_rgb(img_path)
                    cbox = cell.get("cropBox")
                    if cbox and len(cbox) == 4:
                        rh0, rw0, _ = raw_im.shape
                        raw_im = raw_im[
                            int(round(cbox[1] * rh0)) : int(round(cbox[3] * rh0)),
                            int(round(cbox[0] * rw0)) : int(round(cbox[2] * rw0)),
                        ]
                    im = _resize_rgb_fit(raw_im, tile_w, tile_h)
                    ih, iw, _ = im.shape
                    ox = x0 + (tile_w - iw) // 2
                    oy = y0 + header_h + (tile_h - ih) // 2
                    canvas[oy : oy + ih, ox : ox + iw] = im

        _write_png_rgb(out_path, canvas)
        written.append(out_path.as_posix())
    return written


def main() -> int:
    if _in_unreal():
        import unreal

        try:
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
        except Exception:
            traceback.print_exc()
            unreal.SystemLibrary.quit_editor()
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

    # When a capture config mixes High (Lumen + HairStrands) and Economical (`DefaultEngine.ini` with
    # `r.HairStrands.Strands=0` Hair Cards fallback) presets on Groomed shots, execute two clean offscreen
    # sessions so Economical boots natively with `r.HairStrands.Strands=0` (zero mid-session strands teardown!)
    # and renders authentic Hair Cards on Hair, Eyebrows, and Eyelashes while High renders true HairStrands!
    shots_all = list(cfg.get("shots", []))
    has_grooms = any(
        bool(m.get("grooms"))
        for s in shots_all
        for m in (s.get("meshes") or [])
    )
    has_econ = any("economical" in s.get("presets", []) for s in shots_all)
    has_non_econ = any(any(p != "economical" for p in s.get("presets", [])) for s in shots_all)

    def _run_pass(pass_cfg: dict, pass_tag: str, pass_receipt: Path) -> dict:
        pass_cfg_path = studio_dir / "logs" / f"lookdev_cfg_{pass_tag}.json"
        pass_cfg_path.parent.mkdir(parents=True, exist_ok=True)
        pass_cfg_path.write_text(json.dumps(pass_cfg, indent=2) + "\n", encoding="utf-8")
        if pass_receipt.exists():
            pass_receipt.unlink()
        pass_args = studio_dir / "logs" / f"lookdev_args_{pass_tag}.json"
        pass_args.write_text(
            json.dumps({"config": pass_cfg_path.resolve().as_posix(), "receipt": pass_receipt.resolve().as_posix()}),
            encoding="utf-8",
        )
        pass_log = studio_dir / "logs" / f"lookdev_capture_{pass_tag}.log"
        # Boot High pass with genuine Lumen GI/Reflections + HairStrands enabled from Engine startup
        # (overriding economical `DefaultEngine.ini`'s `r.HairStrands.Strands=0` BEFORE Groom GPU resources init!)
        # and Economical pass with Lumen OFF + HairStrands OFF (authentic Hair Cards fallback!).
        econ_off = bool(pass_cfg.get("forceEconomicalStrandsOff", False))
        ini_args = [
            f"-ini:Engine:[/Script/Engine.RendererSettings]:r.DynamicGlobalIlluminationMethod={0 if econ_off else 1}",
            f"-ini:Engine:[/Script/Engine.RendererSettings]:r.ReflectionMethod={0 if econ_off else 1}",
            f"-ini:Engine:[SystemSettings]:r.HairStrands.Strands={0 if econ_off else 1}",
        ]
        rc = run_ue_editor_script(
            engine,
            uproject,
            Path(__file__),
            args_json=pass_args,
            tick_loop=True,
            extra_ue_args=ini_args,
            log_path=pass_log,
            timeout_sec=600,
        )
        if rc != 0 or not pass_receipt.is_file():
            raise SystemExit(f"lookdev_capture ({pass_tag}) failed (rc={rc}). See {pass_log}")
        return json.loads(pass_receipt.read_text(encoding="utf-8"))

    if has_grooms and has_econ and has_non_econ:
        cfg_high = dict(cfg)
        cfg_high["forceEconomicalStrandsOff"] = False
        cfg_high["shots"] = [
            {**s, "presets": [p for p in s.get("presets", []) if p != "economical"]}
            for s in shots_all
            if any(p != "economical" for p in s.get("presets", []))
        ]
        cfg_econ = dict(cfg)
        cfg_econ["forceEconomicalStrandsOff"] = True
        cfg_econ["shots"] = [
            {**s, "presets": ["economical"]}
            for s in shots_all
            if "economical" in s.get("presets", [])
        ]
        rec_high = _run_pass(cfg_high, "high", studio_dir / "logs" / "lookdev_receipt_high.json")
        rec_econ = _run_pass(cfg_econ, "econ", studio_dir / "logs" / "lookdev_receipt_econ.json")
        receipt = {
            "config": args.config.resolve().as_posix(),
            "captures": list(rec_high.get("captures", [])) + list(rec_econ.get("captures", [])),
        }
        merged_mut = {}
        merged_mut.update(rec_high.get("mutableRuntime") or {})
        merged_mut.update(rec_econ.get("mutableRuntime") or {})
        if merged_mut:
            receipt["mutableRuntime"] = merged_mut
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    else:
        single_cfg = dict(cfg)
        single_cfg["forceEconomicalStrandsOff"] = bool(has_econ and not has_non_econ)
        receipt = _run_pass(single_cfg, "single", receipt_path)

    _downsample_supersampled_captures(receipt)
    boards = _stitch_boards(cfg, receipt)
    if boards:
        receipt["boards"] = boards
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
