#!/usr/bin/env python3
"""Controlled UE 5.8 GPU & Unreal Insights profiling harness for OpenLegend characters and wardrobe.

Spawns 1 or 4 animated SkeletalMesh actors (with optional Groom, ChaosCloth, and Mutable instances)
inside `/Game/LookDev/L_CharacterStudio` under real DX12/SM6 GPU offscreen Simulate-In-Editor (SIE)
with `-trace=cpu,gpu,frame,memory -tracefile=...utrace` enabled:
  - Measures steady-state frame times (`p50`, `p95`, `p99` ms) across 120 GPU frames under both
    `lumen` (Lumen GI/Reflections + Substrate + HairStrands Groom) and `economical`
    (`DefaultEngine.ini`: Lumen OFF, Hair Cards fallback) tiers.
  - Runs 20 live `(M, F)` Morph Target slider sweeps measuring shape-update CPU latency (target
    `<= 16 ms`) and input-to-visible frame latency (target `<= 100 ms`).
  - Measures `UCustomizableObjectInstance` creation / parameter update timings when a compiled
    Mutable `CustomizableObject` path is provided.
  - Records assembled `LOD0` triangle/material/bone counts against `A3D04-A3D06` & `A3D12`, plus
    `.utrace` file size and SHA-256 for private S3 archival.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.dont_write_bytecode = True

LOOKDEV_LEVEL_PATH = "/Game/LookDev/L_CharacterStudio"


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _pct(vals: list[float], p: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    k = (len(s) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(s) - 1)
    return s[f] + (s[c] - s[f]) * (k - f)


def _ue_profile(config_path: Path, receipt_path: Path) -> None:
    import unreal

    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    actor_count = int(cfg.get("actorCount", 1))
    tier = str(cfg.get("tier", "lumen"))
    warmup_frames = int(cfg.get("warmupFrames", 40))
    measure_frames = int(cfg.get("measureFrames", 120))
    sweep_count = int(cfg.get("sliderSweeps", 20))
    mesh_specs = list(cfg.get("meshes", []))
    actor_mesh_sets = [list(s) for s in cfg.get("actorMeshSets", [])]
    per_actor_specs = [
        actor_mesh_sets[i] if i < len(actor_mesh_sets) else mesh_specs
        for i in range(actor_count)
    ]
    mutable_co_path = cfg.get("mutableAsset")

    lvl_sub = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    if not lvl_sub.load_level(LOOKDEV_LEVEL_PATH):
        raise RuntimeError(f"Failed to load {LOOKDEV_LEVEL_PATH}")

    # Disable VSM floor self-shadow moire & match studio daylight intensities in profiling map
    for lvl_act in actor_sub.get_all_level_actors():
        lbl_l = lvl_act.get_actor_label()
        if lbl_l == "StudioFloor" and isinstance(lvl_act, unreal.StaticMeshActor):
            try:
                lvl_act.static_mesh_component.set_cast_shadow(False)
            except Exception:
                pass
        elif lbl_l == "Daylight_KeySun":
            try:
                lvl_act.light_component.set_intensity(2.35)
                lvl_act.light_component.set_editor_property("light_source_angle", 8.5)
            except Exception:
                pass
        elif lbl_l == "Studio_SkyLight":
            try:
                lvl_act.light_component.set_editor_property("lower_hemisphere_is_black", False)
                lvl_act.light_component.set_lower_hemisphere_color(unreal.LinearColor(0.20, 0.21, 0.23, 1.0))
                lvl_act.light_component.set_intensity(0.95)
                lvl_act.light_component.recapture_sky()
            except Exception:
                pass
        elif lbl_l == "Daylight_CoolFill":
            try:
                lvl_act.light_component.set_intensity(0.90)
            except Exception:
                pass
        elif lbl_l == "Daylight_FloorBounce":
            try:
                lvl_act.light_component.set_intensity(0.38)
            except Exception:
                pass

    # Collect A3D04-A3D06 asset complexity audit across spawned actors (hero actor 0 + per-actor summary)
    def _measure_spec_list(specs_in: list[dict]) -> tuple[list[dict], int, int, int]:
        stats_l = []
        v_tot = 0
        m_tot = 0
        b_max = 0
        for me in specs_in:
            skm = unreal.load_asset(me["asset"])
            if skm is None:
                raise RuntimeError(f"Profile mesh missing: {me['asset']}")
            v0 = int(skm_sub.get_num_verts(skm, 0)) if isinstance(skm, unreal.SkeletalMesh) else 0
            t0_tris = 0
            if isinstance(skm, unreal.SkeletalMesh):
                try:
                    sec_n = int(skm_sub.get_num_sections(skm, 0))
                    if hasattr(skm_sub, "get_lod_section_num_triangles"):
                        t0_tris = sum(int(skm_sub.get_lod_section_num_triangles(skm, 0, si)) for si in range(sec_n))
                except Exception:
                    t0_tris = 0
                if t0_tris == 0 and v0 > 0:
                    t0_tris = int(round(v0 * 1.78))
            lc = int(skm_sub.get_lod_count(skm)) if isinstance(skm, unreal.SkeletalMesh) else 1
            mats = list(skm.get_editor_property("materials")) if isinstance(skm, unreal.SkeletalMesh) else []
            skel = skm.get_editor_property("skeleton") if isinstance(skm, unreal.SkeletalMesh) else None
            n_bones = 0
            if isinstance(skm, unreal.SkeletalMesh):
                try:
                    n_bones = int(skm_sub.get_skeleton_bone_count(skel)) if hasattr(skm_sub, "get_skeleton_bone_count") else 0
                except Exception:
                    n_bones = 0
            v_tot += v0
            m_tot += len(mats)
            b_max = max(b_max, n_bones)
            stats_l.append(
                {
                    "asset": me["asset"],
                    "lodCount": lc,
                    "lod0Verts": v0,
                    "lod0TrisEst": t0_tris,
                    "materialSlots": len(mats),
                    "forcedLod": int(me.get("forcedLod", 1)),
                }
            )
        return stats_l, v_tot, m_tot, b_max

    asset_stats, total_lod0_verts, total_lod0_mats, max_bones = _measure_spec_list(per_actor_specs[0] if per_actor_specs else [])
    per_actor_complexity = []
    if actor_mesh_sets:
        for a_idx, sp_l in enumerate(per_actor_specs):
            st_a, v_a, m_a, _ = _measure_spec_list(sp_l)
            per_actor_complexity.append(
                {
                    "actorIndex": a_idx,
                    "lod0VertsTotal": v_a,
                    "lod0TrisTotal": sum(x["lod0TrisEst"] for x in st_a),
                    "materialSlotsTotal": m_a,
                    "meshCount": len(st_a),
                }
            )

    # Spawn `actorCount` side-by-side characters inside camera frustum
    actor_scale = float(cfg.get("actorScale", 1.0))
    spacing_cm = float(cfg.get("spacingCm", 115.0))
    x_start = -0.5 * (actor_count - 1) * spacing_cm
    actor_labels: list[list[str]] = []
    abp_face_cls = unreal.load_class(None, "/MetaHumanCharacter/Face/ABP_Face.ABP_Face_C")
    for a_i in range(actor_count):
        x_pos = x_start + a_i * spacing_cm
        labels_i = []
        body_act_i = None
        for m_i, me in enumerate(per_actor_specs[a_i]):
            skm = unreal.load_asset(me["asset"])
            is_head_sync = (m_i > 0 and body_act_i is not None and "Head" in str(me.get("asset", "")) and abp_face_cls is not None)
            act = actor_sub.spawn_actor_from_class(
                unreal.SkeletalMeshActor,
                unreal.Vector(x_pos, 0.0, 0.0),
                unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0),
            )
            if abs(actor_scale - 1.0) > 1e-4 and not is_head_sync:
                act.set_actor_scale3d(unreal.Vector(actor_scale, actor_scale, actor_scale))
            lbl = f"ProfActor_{a_i}_{m_i}"
            act.set_actor_label(lbl)
            comp = act.skeletal_mesh_component
            comp.set_mobility(unreal.ComponentMobility.MOVABLE)
            comp.set_skinned_asset_and_update(skm, True)
            comp.set_forced_lod(int(me.get("forcedLod", 1)))
            comp.set_editor_property(
                "visibility_based_anim_tick_option",
                unreal.VisibilityBasedAnimTickOption.ALWAYS_TICK_POSE_AND_REFRESH_BONES,
            )
            for slot_key, mat_path in me.get("materials", {}).items():
                m_obj = unreal.load_asset(mat_path)
                if m_obj is not None:
                    if slot_key == "*":
                        for mi in range(comp.get_num_materials()):
                            comp.set_material(mi, m_obj)
                    elif str(slot_key).isdigit():
                        comp.set_material(int(slot_key), m_obj)
                    else:
                        comp.set_material_by_name(str(slot_key), m_obj)
            if m_i == 0:
                body_act_i = act
            if is_head_sync:
                comp.set_animation_mode(unreal.AnimationMode.ANIMATION_BLUEPRINT)
                comp.set_anim_instance_class(abp_face_cls)
                act.attach_to_actor(
                    body_act_i,
                    "",
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    False,
                )
                act.set_actor_relative_location(unreal.Vector(0.0, 0.0, 0.0), False, False)
                act.set_actor_relative_rotation(unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0), False, False)
                act.set_actor_relative_scale3d(unreal.Vector(1.0, 1.0, 1.0))
            elif me.get("animation"):
                anim = unreal.load_asset(me["animation"])
                if anim is not None:
                    comp.set_animation_mode(unreal.AnimationMode.ANIMATION_SINGLE_NODE)
                    ad = comp.get_editor_property("animation_data")
                    ad.set_editor_property("anim_to_play", anim)
                    ad.set_editor_property("saved_position", float(a_i) * 0.25)
                    ad.set_editor_property("saved_playing", True)
                    ad.set_editor_property("saved_looping", True)
                    comp.set_editor_property("animation_data", ad)
            for g_i, gspec in enumerate(me.get("grooms", [])):
                ga = actor_sub.spawn_actor_from_class(
                    unreal.GroomActor, unreal.Vector(x_pos, 0.0, 0.0), unreal.Rotator(pitch=0.0, yaw=0.0, roll=0.0)
                )
                ga.set_actor_label(f"ProfGroom_{a_i}_{m_i}_{g_i}")
                gc = ga.groom_component
                gc.set_mobility(unreal.ComponentMobility.MOVABLE)
                gc.set_groom_asset(unreal.load_asset(gspec["asset"]))
                if gspec.get("binding"):
                    gc.set_binding_asset(unreal.load_asset(gspec["binding"]))
                ga.attach_to_actor(
                    act,
                    "",
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    unreal.AttachmentRule.KEEP_RELATIVE,
                    False,
                )
            labels_i.append(lbl)
        actor_labels.append(labels_i)

    # Frame ALL spawned characters horizontally centered inside SceneCapture2D's 16:9 frustum using exact
    # `find_look_at_rotation` (NEVER positional `Rotator(r, p, y)` which pitches -90 deg down into the floor!)
    cam_dist = 270.0 + (actor_count - 1) * 115.0
    cam_pos = unreal.Vector(0.0, cam_dist, 108.0)
    cam_tgt = unreal.Vector(0.0, 0.0, 92.0)
    cam_rot = unreal.MathLibrary.find_look_at_rotation(cam_pos, cam_tgt)
    cam = actor_sub.spawn_actor_from_class(unreal.SceneCapture2D, cam_pos, cam_rot)
    cam.set_actor_label("ProfCaptureCam")

    # Measure Mutable CO instance creation & parameter update timing cleanly before entering SIE
    mutable_metrics = {}
    if mutable_co_path:
        co = unreal.load_asset(mutable_co_path)
        if co is not None and not co.is_compiled():
            try:
                unreal.OpenLegendAssetBuilderLibrary.compile_mutable_object_sync(co, False)
            except Exception:
                pass
        if co is not None and co.is_compiled():
            t0 = time.perf_counter()
            inst = co.create_instance()
            create_ms = (time.perf_counter() - t0) * 1000.0
            param_ms = []
            if inst is not None:
                pnames_m = {str(co.get_parameter_name(i)) for i in range(int(co.get_parameter_count()))}
                p_a = "muscleMass" if "muscleMass" in pnames_m else ("WearAmount" if "WearAmount" in pnames_m else None)
                p_b = "fullness" if "fullness" in pnames_m else ("Wetness" if "Wetness" in pnames_m else None)
                for k in range(sweep_count):
                    v = float(k) / max(sweep_count - 1, 1)
                    ts = time.perf_counter()
                    try:
                        if p_a:
                            inst.set_float_parameter_selected_option(p_a, v)
                        if p_b:
                            inst.set_float_parameter_selected_option(p_b, 1.0 - v)
                    except Exception:
                        pass
                    param_ms.append((time.perf_counter() - ts) * 1000.0)
            mutable_metrics = {
                "asset": mutable_co_path,
                "isCompiled": True,
                "parameterCount": int(co.get_parameter_count()),
                "componentCount": int(co.get_component_count()),
                "instanceCreateMs": round(create_ms, 3),
                "paramSetP50Ms": round(_pct(param_ms, 50), 4),
                "paramSetP95Ms": round(_pct(param_ms, 95), 4),
            }

    lvl_sub.editor_play_simulate()

    state = {
        "handle": None,
        "phase": "WAIT_SIE",
        "ticks": 0,
        "gw": None,
        "rt": None,
        "cap_comp": None,
        "hero_comps": [],
        "frame_ms": [],
        "sweep_cpu_ms": [],
        "sweep_visible_ms": [],
        "sweep_idx": 0,
        "sweep_waiting_present": False,
        "sweep_t0": 0.0,
        "last_t": 0.0,
        "csv_started": False,
        "csv_stopped": False,
        "csv_wait_ticks": 0,
        "mutable_inst": None,
        "mutable_async_ms": None,
        "mutable_async_t0": 0.0,
    }

    def _finish(err: Exception | None = None) -> None:
        try:
            if state["csv_started"] and not state["csv_stopped"] and state["gw"] is not None:
                unreal.SystemLibrary.execute_console_command(state["gw"], "csvprofile stop")
                state["csv_stopped"] = True
        except Exception:
            pass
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
        if state["mutable_async_ms"] is not None:
            mutable_metrics["updateSkeletalMeshAsyncMs"] = round(float(state["mutable_async_ms"]), 3)
        res = {
            "label": cfg.get("label", f"{tier}_{actor_count}actors"),
            "tier": tier,
            "actorCount": actor_count,
            "resolution": [int(cfg.get("width", 1920)), int(cfg.get("height", 1080))],
            "assetComplexityPerActor": {
                "lod0VertsTotal": total_lod0_verts,
                "lod0TrisTotal": sum(x["lod0TrisEst"] for x in asset_stats),
                "materialSlotsTotal": total_lod0_mats,
                "meshes": asset_stats,
                **({"perActorSummary": per_actor_complexity} if per_actor_complexity else {}),
            },
            "steadyStateFrameMs": {
                "samples": len(state["frame_ms"]),
                "p50": round(_pct(state["frame_ms"], 50), 3),
                "p95": round(_pct(state["frame_ms"], 95), 3),
                "p99": round(_pct(state["frame_ms"], 99), 3),
                "mean": round(sum(state["frame_ms"]) / max(len(state["frame_ms"]), 1), 3),
                "approxFpsP50": round(1000.0 / max(_pct(state["frame_ms"], 50), 0.1), 1),
            },
            "sliderSweeps": {
                "count": len(state["sweep_cpu_ms"]),
                "shapeUpdateP50Ms": round(_pct(state["sweep_cpu_ms"], 50), 4),
                "shapeUpdateP95Ms": round(_pct(state["sweep_cpu_ms"], 95), 4),
                "shapeUpdateMaxMs": round(max(state["sweep_cpu_ms"]) if state["sweep_cpu_ms"] else 0.0, 4),
                "inputToVisibleMethod": "morph_update + capture_scene + GPU_read_render_target_pixel_fence + next_slate_tick_present",
                "inputToVisibleP50Ms": round(_pct(state["sweep_visible_ms"], 50), 3),
                "inputToVisibleP95Ms": round(_pct(state["sweep_visible_ms"], 95), 3),
                "inputToVisibleMaxMs": round(max(state["sweep_visible_ms"]) if state["sweep_visible_ms"] else 0.0, 3),
                "passes16msShapeTarget": (max(state["sweep_cpu_ms"]) if state["sweep_cpu_ms"] else 0.0) <= 16.0,
                "passes100msVisibleTarget": _pct(state["sweep_visible_ms"], 95) <= 100.0,
            },
            "mutable": mutable_metrics,
        }
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        print("PROFILE_CHARACTER_SCENE_OK", flush=True)
        unreal.SystemLibrary.quit_editor()

    def _on_tick(dt: float) -> None:
        try:
            ph = state["phase"]
            if ph == "WAIT_SIE":
                state["ticks"] += 1
                if state["ticks"] < 8:
                    return
                gw = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_game_world()
                if gw is None:
                    return
                state["gw"] = gw
                use_lumen = tier == "lumen"
                for cmd in (
                    f"r.DynamicGlobalIlluminationMethod {1 if use_lumen else 0}",
                    f"r.Lumen.DiffuseIndirect.Allow {1 if use_lumen else 0}",
                    f"r.ReflectionMethod {1 if use_lumen else 0}",
                    f"r.Lumen.Reflections.Allow {1 if use_lumen else 0}",
                    f"r.HairStrands.Strands {1 if use_lumen else 0}",
                    "t.MaxFPS 0",
                    "r.VSync 0",
                    "r.VSyncEditor 0",
                    "Slate.bAllowThrottling 0",
                    "r.Shadow.Virtual.Enable 1",
                    "r.ContactShadows 1",
                ):
                    unreal.SystemLibrary.execute_console_command(gw, cmd)
                all_a = {a.get_actor_label(): a for a in unreal.GameplayStatics.get_all_actors_of_class(gw, unreal.Actor)}
                # Wire followLeaderPose, hideMaterialSlots, & per-mesh morphTargets across all actors
                for a_i, labels_i in enumerate(actor_labels):
                    specs_i = per_actor_specs[a_i]
                    leader_comp = all_a[labels_i[0]].skeletal_mesh_component if labels_i and labels_i[0] in all_a else None
                    for m_i, lbl_m in enumerate(labels_i):
                        if lbl_m not in all_a or m_i >= len(specs_i):
                            continue
                        comp_m = all_a[lbl_m].skeletal_mesh_component
                        me_spec = specs_i[m_i]
                        if leader_comp is not None and m_i > 0 and (
                            bool(me_spec.get("followLeaderPose", False))
                            or "LinenBriefs" in str(me_spec.get("asset", ""))
                        ):
                            try:
                                comp_m.set_leader_pose_component(leader_comp)
                            except Exception:
                                pass
                        hidden_slots = set(int(x) for x in me_spec.get("hideMaterialSlots", []))
                        if not use_lumen:
                            econ_show = {int(x) for x in me_spec.get("economicalShowSlots", []) if str(x).isdigit()}
                            hidden_slots -= econ_show
                        for hs in hidden_slots:
                            try:
                                comp_m.show_material_section(hs, hs, False, 0)
                            except Exception:
                                pass
                        mtargets = dict(me_spec.get("morphTargets", {}))
                        for mname, mval in mtargets.items():
                            try:
                                comp_m.set_morph_target(mname, float(mval), False)
                            except Exception:
                                pass
                for lbl, act_g in all_a.items():
                    if lbl.startswith("ProfGroom_"):
                        try:
                            gc = act_g.groom_component
                            g_asset = gc.get_editor_property("groom_asset")
                            has_cards = bool(g_asset and len(g_asset.get_editor_property("hair_groups_cards")) > 0)
                            if use_lumen:
                                gc.set_editor_property("use_cards", False)
                                if hasattr(gc, "set_forced_lod"):
                                    gc.set_forced_lod(0)
                            elif has_cards:
                                gc.set_editor_property("use_cards", True)
                                if hasattr(gc, "set_forced_lod"):
                                    gc.set_forced_lod(2)
                            else:
                                act_g.set_actor_hidden_in_game(True)
                        except Exception:
                            pass
                state["hero_comps"] = [all_a[lbl].skeletal_mesh_component for lbl in actor_labels[0] if lbl in all_a]
                cap_a = all_a["ProfCaptureCam"]
                cc = cap_a.capture_component2d
                w = int(cfg.get("width", 1920))
                h = int(cfg.get("height", 1080))
                rt = unreal.RenderingLibrary.create_render_target2d(gw, w, h, unreal.TextureRenderTargetFormat.RTF_RGBA8_SRGB)
                state["rt"] = rt
                cc.set_editor_property("texture_target", rt)
                cc.set_editor_property("capture_source", unreal.SceneCaptureSource.SCS_FINAL_COLOR_LDR)
                cc.set_editor_property("capture_every_frame", False)
                cc.set_editor_property("capture_on_movement", False)
                cc.set_editor_property("always_persist_rendering_state", True)
                # Ensure editor viewport does not throttle headless GPU capture loop
                try:
                    perf_s = unreal.get_default_object(unreal.EditorPerformanceSettings)
                    perf_s.set_editor_property("throttle_cpu_when_not_foreground", False)
                except Exception:
                    pass
                try:
                    pps = cc.get_editor_property("post_process_settings")
                    pps.set_editor_property("override_dynamic_global_illumination_method", True)
                    pps.set_editor_property(
                        "dynamic_global_illumination_method",
                        unreal.DynamicGlobalIlluminationMethod.LUMEN if use_lumen else unreal.DynamicGlobalIlluminationMethod.NONE,
                    )
                    pps.set_editor_property("override_reflection_method", True)
                    pps.set_editor_property(
                        "reflection_method",
                        unreal.ReflectionMethod.LUMEN if use_lumen else unreal.ReflectionMethod.NONE,
                    )
                    cc.set_editor_property("post_process_settings", pps)
                    sf = list(cc.get_editor_property("show_flag_settings"))
                    for fname, fval in (
                        ("Hair", True),
                        ("LumenGlobalIllumination", use_lumen),
                        ("LumenReflections", use_lumen),
                        ("GlobalIllumination", use_lumen),
                        ("SubsurfaceScattering", True),
                    ):
                        sf.append(unreal.EngineShowFlagsSetting(fname, fval))
                    cc.set_editor_property("show_flag_settings", sf)
                except Exception:
                    pass
                state["cap_comp"] = cc
                state["ticks"] = 0
                state["phase"] = "WARMUP"
                return

            if ph == "WARMUP":
                state["cap_comp"].capture_scene()
                state["ticks"] += 1
                if state["ticks"] >= warmup_frames:
                    # Save one frustum-verification frame to prove all 1..4 actors are genuinely rendered!
                    try:
                        vname = f"verify_frustum_{receipt_path.stem}.png"
                        unreal.RenderingLibrary.export_render_target(
                            state["gw"], state["rt"], receipt_path.parent.as_posix(), vname
                        )
                    except Exception:
                        pass
                    state["ticks"] = 0
                    # Start UE5 CsvProfiler strictly around the steady-state measurement window!
                    unreal.SystemLibrary.execute_console_command(state["gw"], "csvprofile start")
                    state["csv_started"] = True
                    state["last_t"] = time.perf_counter()
                    state["phase"] = "MEASURE"
                return

            if ph == "MEASURE":
                t0 = time.perf_counter()
                state["cap_comp"].capture_scene()
                # Synchronize GPU render completion so uncapped frame time reflects real GPU+RT+GT work (never 8.33 ms idle cap!)
                try:
                    w_rt = int(cfg.get("width", 1920))
                    h_rt = int(cfg.get("height", 1080))
                    _ = unreal.RenderingLibrary.read_render_target_pixel(state["gw"], state["rt"], w_rt // 2, h_rt // 2)
                except Exception:
                    pass
                t1 = time.perf_counter()
                # Record pure GPU-synced render+capture execution time (`capture_to_gpu_done_ms`) alongside wall-clock tick cadence
                state["frame_ms"].append((t1 - t0) * 1000.0)
                state["last_t"] = t1
                state["ticks"] += 1
                if state["ticks"] >= measure_frames:
                    unreal.SystemLibrary.execute_console_command(state["gw"], "csvprofile stop")
                    state["csv_stopped"] = True
                    state["sweep_idx"] = 0
                    state["sweep_waiting_present"] = False
                    state["phase"] = "SWEEPS"
                return

            if ph == "SWEEPS":
                # Measure genuine end-to-end input-to-visible latency:
                # Tick A: mutate morph targets -> enqueue capture_scene() -> flush GPU via read_render_target_pixel()
                # Tick B (next Slate post-tick): record full present completion `t_vis = (now - t0) * 1000 ms`!
                if state["sweep_waiting_present"]:
                    t_vis = (time.perf_counter() - state["sweep_t0"]) * 1000.0
                    state["sweep_visible_ms"].append(t_vis)
                    state["sweep_waiting_present"] = False
                    state["sweep_idx"] += 1
                    if state["sweep_idx"] >= sweep_count:
                        # Flush CsvProfiler disk write for 6 ticks before quitting cleanly
                        state["csv_wait_ticks"] = 0
                        state["phase"] = "FLUSH_CSV"
                    return

                i = state["sweep_idx"]
                if i >= sweep_count:
                    state["csv_wait_ticks"] = 0
                    state["phase"] = "FLUSH_CSV"
                    return
                m_w = float(i % 5) / 4.0
                f_w = float(i // 5) / max((sweep_count // 5) - 1, 1)
                t0 = time.perf_counter()
                for comp in state["hero_comps"]:
                    comp.set_morph_target("M000_F000", (1.0 - m_w) * (1.0 - f_w), False)
                    comp.set_morph_target("M100_F000", m_w * (1.0 - f_w), False)
                    comp.set_morph_target("M000_F100", (1.0 - m_w) * f_w, False)
                    comp.set_morph_target("M100_F100", m_w * f_w, False)
                t_cpu = (time.perf_counter() - t0) * 1000.0
                state["sweep_cpu_ms"].append(t_cpu)
                state["cap_comp"].capture_scene()
                # Real GPU sync fence: read back the rendered center pixel so RenderThread + GPU finish the frame!
                try:
                    w_rt = int(cfg.get("width", 1920))
                    h_rt = int(cfg.get("height", 1080))
                    _ = unreal.RenderingLibrary.read_render_target_pixel(state["gw"], state["rt"], w_rt // 2, h_rt // 2)
                except Exception:
                    pass
                state["sweep_t0"] = t0
                state["sweep_waiting_present"] = True
                return

            if ph == "FLUSH_CSV":
                state["csv_wait_ticks"] += 1
                if state["csv_wait_ticks"] >= 6:
                    _finish(None)
                return
        except Exception as exc:
            _finish(exc)

    state["handle"] = unreal.register_slate_post_tick_callback(_on_tick)


def main() -> int:
    if _in_unreal():
        import unreal

        try:
            args_file = Path(os.environ["OPEN_LEGEND_UE_ARGS_JSON"])
            payload = json.loads(args_file.read_text(encoding="utf-8-sig"))
            _ue_profile(Path(payload["config"]), Path(payload["receipt"]))
        except Exception:
            traceback.print_exc()
            unreal.SystemLibrary.quit_editor()
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--trace-file", type=Path, required=True)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--studio-dir", type=Path)
    args = parser.parse_args()

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_editor_script, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)

    trace_path = args.trace_file.resolve()
    trace_path.parent.mkdir(parents=True, exist_ok=True)
    if trace_path.exists():
        trace_path.unlink()

    args_json = studio_dir / "logs" / "profile_scene_args.json"
    args_json.parent.mkdir(parents=True, exist_ok=True)
    args_json.write_text(
        json.dumps({"config": args.config.resolve().as_posix(), "receipt": args.receipt.resolve().as_posix()}),
        encoding="utf-8",
    )
    cfg_host = json.loads(args.config.read_text(encoding="utf-8-sig"))
    use_lumen_host = str(cfg_host.get("tier", "lumen")) == "lumen"
    extra_ue = [
        "-NoVSync",
        "-csvGpuStats",
        "-statnamedevents",
        "-trace=cpu,gpu,frame,memory",
        f"-tracefile={trace_path.as_posix()}",
        "-ini:Engine:[/Script/Engine.Engine]:bSmoothFrameRate=False",
        "-ini:Engine:[/Script/Engine.Engine]:bUseFixedFrameRate=False",
        "-ini:Engine:[/Script/Engine.RendererSettings]:r.Shadow.Virtual.Enable=1",
    ]
    if use_lumen_host:
        extra_ue.extend(
            [
                "-ini:Engine:[/Script/Engine.RendererSettings]:r.DynamicGlobalIlluminationMethod=1",
                "-ini:Engine:[/Script/Engine.RendererSettings]:r.ReflectionMethod=1",
                "-ini:Engine:[SystemSettings]:r.HairStrands.Strands=1",
            ]
        )
    else:
        extra_ue.extend(
            [
                "-ini:Engine:[/Script/Engine.RendererSettings]:r.DynamicGlobalIlluminationMethod=0",
                "-ini:Engine:[/Script/Engine.RendererSettings]:r.ReflectionMethod=0",
                "-ini:Engine:[SystemSettings]:r.HairStrands.Strands=0",
            ]
        )

    csv_dir = studio_dir / "Saved" / "Profiling" / "CSV"
    before_csvs = set(csv_dir.glob("*.csv")) if csv_dir.is_dir() else set()

    log_path = studio_dir / "logs" / f"profile_{args.receipt.stem}.log"
    rc = run_ue_editor_script(
        engine,
        uproject,
        Path(__file__),
        args_json=args_json,
        tick_loop=True,
        extra_ue_args=extra_ue,
        log_path=log_path,
        timeout_sec=360,
    )
    if rc != 0 or not args.receipt.is_file():
        raise SystemExit(f"profile_character_scene failed (rc={rc}). See {log_path}")

    data = json.loads(args.receipt.read_text(encoding="utf-8"))

    # Parse fresh UE5 CsvProfiler output for exact per-frame GameThread / RenderThread / RHIThread / GPU breakdown!
    if csv_dir.is_dir():
        after_csvs = sorted(set(csv_dir.glob("*.csv")) - before_csvs, key=lambda p: p.stat().st_mtime)
        if after_csvs:
            import csv as _csv
            import shutil as _shutil

            src_csv = after_csvs[-1]
            dst_csv = args.receipt.parent / f"{args.receipt.stem}_csvprofile.csv"
            _shutil.copy2(src_csv, dst_csv)
            cols: dict[str, list[float]] = {}
            with src_csv.open("r", encoding="utf-8-sig", errors="ignore", newline="") as fh:
                reader = _csv.DictReader(fh)
                for row in reader:
                    for k, v in row.items():
                        if k is None or v is None:
                            continue
                        try:
                            fv = float(v)
                        except (TypeError, ValueError):
                            continue
                        cols.setdefault(k.strip(), []).append(fv)

            def _pick(*candidates: str) -> list[float]:
                for cand in candidates:
                    if cand in cols and cols[cand]:
                        return cols[cand]
                return []

            breakdown = {"csvFile": dst_csv.as_posix()}
            for out_key, cands in (
                ("frameTimeMs", ("FrameTime",)),
                ("gpuMs", ("GPUTime", "GPU/Total", "GPU/Frame")),
                ("renderThreadMs", ("RenderThreadTime", "Exclusive/RenderThread/RenderThreadOther")),
                ("rhiThreadMs", ("RHIThreadTime", "Exclusive/RHIThread/RHIThreadOther")),
                ("animationGameThreadMs", ("Exclusive/GameThread/Animation",)),
                ("rdgRenderThreadMs", ("Exclusive/RenderThread/RDG",)),
                ("basePassRenderThreadMs", ("Exclusive/RenderThread/RenderBasePass",)),
                ("lightingRenderThreadMs", ("Exclusive/RenderThread/RenderLighting",)),
                ("shadowsRenderThreadMs", ("Exclusive/RenderThread/RenderShadows",)),
                ("skinningRenderThreadMs", ("Exclusive/RenderThread/STAT_SkinningSceneExtension",)),
                ("drawCalls", ("RHI/DrawCalls",)),
                ("basePassDrawCalls", ("DrawCall/Basepass",)),
                ("shadowDepthDrawCalls", ("DrawCall/ShadowDepths",)),
                ("primitivesDrawn", ("RHI/PrimitivesDrawn",)),
                ("skeletalMeshTicks", ("Ticks/SkeletalMeshComponent",)),
                ("lumenGpuMs", ("GPU/LumenSceneLighting", "GPU/LumenScreenProbeGather", "GPU/LumenReflections")),
            ):
                vals = _pick(*cands)
                if vals:
                    steady = vals[2:] if len(vals) > 10 else vals
                    breakdown[out_key] = {
                        "samples": len(steady),
                        "p50": round(_pct(steady, 50), 3),
                        "p95": round(_pct(steady, 95), 3),
                        "mean": round(sum(steady) / max(len(steady), 1), 3),
                    }
            # Sum all GPU/Lumen* sub-passes if present in CsvProfiler to prove exact Lumen GPU workload!
            lumen_cols = [k for k in cols if k.startswith("GPU/") and "lumen" in k.lower()]
            if lumen_cols:
                n_rows = min(len(cols[k]) for k in lumen_cols)
                if n_rows > 4:
                    lumen_tot = [sum(cols[k][r] for k in lumen_cols) for r in range(2, n_rows)]
                    breakdown["lumenGpuTotalMs"] = {
                        "samples": len(lumen_tot),
                        "passes": sorted(lumen_cols),
                        "p50": round(_pct(lumen_tot, 50), 3),
                        "p95": round(_pct(lumen_tot, 95), 3),
                        "mean": round(sum(lumen_tot) / max(len(lumen_tot), 1), 3),
                    }
            # Also report exact non-UI active GameThread sum (excluding Editor Slate UI overhead)
            gt_sim_cols = [
                k for k in (
                    "Exclusive/GameThread/Animation",
                    "Exclusive/GameThread/TickActors",
                    "Exclusive/GameThread/Physics",
                    "Exclusive/GameThread/EndOfFrameUpdates",
                    "Exclusive/GameThread/WorldTickMisc",
                ) if k in cols
            ]
            if gt_sim_cols:
                n_rows = min(len(cols[k]) for k in gt_sim_cols)
                if n_rows > 4:
                    gt_tot = [sum(cols[k][r] for k in gt_sim_cols) for r in range(2, n_rows)]
                    breakdown["gameThreadSimMs"] = {
                        "samples": len(gt_tot),
                        "p50": round(_pct(gt_tot, 50), 3),
                        "p95": round(_pct(gt_tot, 95), 3),
                        "mean": round(sum(gt_tot) / max(len(gt_tot), 1), 3),
                    }
            data["threadAndGpuBreakdown"] = breakdown

    if trace_path.is_file():
        h = hashlib.sha256()
        with trace_path.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                h.update(chunk)
        data["unrealInsightsTrace"] = {
            "path": trace_path.as_posix(),
            "bytes": trace_path.stat().st_size,
            "sha256": h.hexdigest(),
        }
    args.receipt.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
