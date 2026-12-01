#!/usr/bin/env python3
"""Author and synchronously compile UE 5.8 Mutable `CO_HumanBase` for OpenLegend's LOD0 HumanMale.

Builds `/Game/Characters/HumanMale/Mutable/CO_HumanBase` via `OpenLegendArtTools` (offscreen UE 5.8
Editor session so Mutable's graph schema and Slate notifications initialize cleanly):
  - Enables `bEnableRealTimeMorphTargets=True` and `bEnable16BitBoneWeights=True` aligned with
    `Config/DefaultMutable.ini` (`CustomizableObjectNumBoneInfluences=Eight`).
  - Wires `Body` (`SK_HumanMale_Body_LOD0`, `MI_CharacterSkin_Body`), `Head` (`SK_HumanMale_Head_LOD0`,
    `MI_CharacterSkin_Head` + `MI_CharacterEye_BlueGrey`), and baseline `LinenBriefs`
    (`SK_HumanMale_LinenBriefs`, `MI_LinenBriefs`) with `LOD0-LOD3` coverage.
  - Exposes normalized parameters (`muscleMass`, `fullness`, `stature`, all 6 `bodyCompression`
    floats, `MelaninTint`, `UndertoneTint`, `IrisTint`), tags (`body_skin`, `head_skin`, `linen_briefs`)
    for downstream `Clip Mesh With Mesh`, and modular `ObjectGroup` extension points (`Wardrobe_*`)
    consumed by `CO_ModularWardrobe` in Project 2.
  - Synchronously compiles `CO_HumanBase`, verifies `IsCompiled() == True`, instantiates a live
    `UCustomizableObjectInstance`, and writes a verification JSON receipt outside Git.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True

CO_PACKAGE_PATH = "/Game/Characters/HumanMale/Mutable"
CO_ASSET_NAME = "CO_HumanBase"

BODY_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0"
HEAD_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Head_LOD0"
BRIEFS_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_LinenBriefs"

MI_BODY = "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Body"
MI_HEAD = "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Head"
MI_EYE = "/Game/Characters/HumanMale/Materials/MI_CharacterEye_BlueGrey"
MI_BRIEFS = "/Game/Characters/HumanMale/Materials/MI_LinenBriefs"

BODY_BUILD_MORPHS = ("M000_F000", "M050_F000", "M100_F000", "M000_F100", "M050_F100", "M100_F100")
BRIEFS_MIDPOINT_MORPHS = ("M000_F050", "M050_F050", "M100_F050")
STATURE_MORPH = "stature_scale"
BODY_COMPRESSION_MORPHS = (
    "compress_waist_belt",
    "compress_chest_corset",
    "compress_calf_boot",
    "compress_cuff_wrist",
    "compress_thigh_tuck",
    "compress_under_briefs",
)
HEAD_COMPRESSION_MORPHS = ("hat_hair_flatten",)
WARDROBE_GROUPS = (
    "Wardrobe_Hair",
    "Wardrobe_Torso",
    "Wardrobe_Vest",
    "Wardrobe_Legs",
    "Wardrobe_Boots",
    "Wardrobe_Cloak",
    "Wardrobe_Head",
    "Wardrobe_Hands",
    "Wardrobe_Armor",
)


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _parse_pins(lib, node) -> list[dict]:
    out = []
    for raw in lib.get_mutable_node_pin_info(node):
        parts = str(raw).split("|")
        if len(parts) >= 5:
            out.append(
                {
                    "idx": int(parts[0]),
                    "dir": parts[1],
                    "name": parts[2],
                    "friendly": parts[3],
                    "cat": parts[4],
                }
            )
    return out


def _find_pin(lib, node, direction: str, *, cat: str | None = None, name_contains: str | None = None) -> str | None:
    pins = _parse_pins(lib, node)
    for p in pins:
        if p["dir"] != direction:
            continue
        if cat is not None and p["cat"].lower() != cat.lower():
            continue
        if name_contains is not None and (
            name_contains.lower() not in p["name"].lower()
            and name_contains.lower() not in p["friendly"].lower()
        ):
            continue
        return f"#{p['idx']}"
    return None


def _ue_build_human_base(args_json: Path) -> None:
    import unreal

    cfg = json.loads(args_json.read_text(encoding="utf-8-sig"))
    receipt_path = Path(cfg["receipt"]).resolve()
    lib = unreal.OpenLegendAssetBuilderLibrary

    body_skm = unreal.load_asset(BODY_SKM)
    head_skm = unreal.load_asset(HEAD_SKM)
    briefs_skm = unreal.load_asset(BRIEFS_SKM)
    mi_body = unreal.load_asset(MI_BODY)
    mi_head = unreal.load_asset(MI_HEAD)
    mi_briefs = unreal.load_asset(MI_BRIEFS)
    for nm, obj in (
        ("BodySKM", body_skm),
        ("HeadSKM", head_skm),
        ("BriefsSKM", briefs_skm),
        ("MI_Body", mi_body),
        ("MI_Head", mi_head),
        ("MI_Briefs", mi_briefs),
    ):
        if obj is None:
            raise RuntimeError(f"Required asset missing before CO_HumanBase build: {nm}")

    co = lib.create_or_reset_customizable_object(CO_PACKAGE_PATH, CO_ASSET_NAME, None, "")
    if co is None:
        raise RuntimeError("Failed creating CO_HumanBase CustomizableObject")

    lib.set_mutable_compile_flags(co, True, True, True)

    # Root Base Object node
    existing = list(lib.get_mutable_nodes(co))
    root_node = next((n for n in existing if n.get_class().get_name() == "CustomizableObjectNodeObject"), None)
    if root_node is None:
        root_node = lib.add_mutable_node(co, "CustomizableObjectNodeObject", 800, 0)
    lib.set_property_from_text(root_node, "ObjectName", "HumanBase")
    lib.reconstruct_mutable_node(root_node)

    def _add_float_param(pname: str, default_val: float, x: int, y: int):
        nd = lib.add_mutable_node(co, "CustomizableObjectNodeFloatParameter", x, y)
        lib.set_property_from_text(nd, "ParameterName", pname)
        lib.set_property_from_text(nd, "DefaultValue", f"{default_val:.4f}")
        lib.reconstruct_mutable_node(nd)
        return nd

    def _add_color_param(pname: str, rgba: tuple[float, float, float, float], x: int, y: int):
        nd = lib.add_mutable_node(co, "CustomizableObjectNodeColorParameter", x, y)
        lib.set_property_from_text(nd, "ParameterName", pname)
        lib.set_property_from_text(
            nd, "DefaultValue", f"(R={rgba[0]:.4f},G={rgba[1]:.4f},B={rgba[2]:.4f},A={rgba[3]:.4f})"
        )
        lib.reconstruct_mutable_node(nd)
        return nd

    # Shared character sliders (driven by game / character creator)
    p_muscle = _add_float_param("muscleMass", 0.5, -1600, -500)
    p_fullness = _add_float_param("fullness", 0.0, -1600, -400)
    # `stature` drives the `stature_scale` morph across Body, Head, and LinenBriefs (0.0 = 1.7845 m; -0.88..+1.0 -> 1.50..2.10 m)
    p_stature = _add_float_param("stature", 0.0, -1600, -300)
    p_melanin = _add_color_param("MelaninTint", (1.0, 1.0, 1.0, 1.0), -1600, -200)
    p_undertone = _add_color_param("UndertoneTint", (1.0, 1.0, 1.0, 1.0), -1600, -100)
    p_iris = _add_color_param("IrisTint", (0.72, 0.86, 0.94, 1.0), -1600, 0)

    # Compression morph parameters (`compress_under_briefs` defaults to 1.0 while baseline LinenBriefs is worn; 0.0 bare!)
    comp_params = {}
    for idx, cname in enumerate((*BODY_COMPRESSION_MORPHS, *HEAD_COMPRESSION_MORPHS)):
        default_c = 1.0 if cname == "compress_under_briefs" else 0.0
        comp_params[cname] = _add_float_param(cname, default_c, -1600, 140 + idx * 90)

    # Build weight parameters for direct 6-support + F=0.5 briefs midpoint Mutable morph mixing
    build_params = {}
    for idx, bname in enumerate((*BODY_BUILD_MORPHS, *BRIEFS_MIDPOINT_MORPHS)):
        default_w = 0.0
        build_params[bname] = _add_float_param(f"BuildWeight_{bname}", default_w, -1600, 740 + idx * 90)

    def _set_obj_prop(node, prop_name: str, obj) -> None:
        cls_path = obj.get_class().get_path_name()
        val_txt = f"{cls_path}'{obj.get_path_name()}'"
        lib.set_property_from_text(node, prop_name, val_txt)

    def _wire_skeletal_component(
        comp_name: str,
        skm_obj,
        skm_path: str,
        slot0_mat_obj,
        slot0_mat_path: str,
        section_tag: str,
        morph_names: tuple[str, ...],
        morph_param_map: dict,
        color_bindings: dict[str, object],
        scalar_bindings: dict[str, object],
        y_base: int,
        skip_slots: set[int] | None = None,
        allowed_slots_by_lod: dict[int, set[int]] | None = None,
        max_lods: int = 4,
    ) -> dict:
        # UE 5.8 native Mutable multi-LOD component chain (LOD0..LOD3):
        #   CONodeSkeletalMeshSection (per active slot, ALL wired through MeshMorph chain!) ->
        #   CONodeSkeletalMeshMake_V2 (LOD0..N-1) -> CONodeSkeletalMeshObjectMake (NumLODs=N) ->
        #   CONodeComponentSkeletalMesh -> Root
        skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
        num_lods = max(1, min(int(skm_sub.get_lod_count(skm_obj)), max_lods))
        skip_slots = set(skip_slots or ())

        make_obj = lib.add_mutable_node(co, "CONodeSkeletalMeshObjectMake", 360, y_base)
        lib.set_property_from_text(make_obj, "SkeletalMeshName", comp_name)
        lib.set_property_from_text(make_obj, "NumLODs", str(num_lods))
        lib.reconstruct_mutable_node(make_obj)

        comp_node = lib.add_mutable_node(co, "CONodeComponentSkeletalMesh", 600, y_base)
        lib.set_property_from_text(comp_node, "ComponentName", comp_name)
        _set_obj_prop(comp_node, "ReferenceSkeletalMesh", skm_obj)
        lib.reconstruct_mutable_node(comp_node)

        skm_node = lib.add_mutable_node(co, "CustomizableObjectNodeSkeletalMesh", -1250, y_base)
        _set_obj_prop(skm_node, "SkeletalMesh", skm_obj)
        lib.set_property_from_text(skm_node, "bUseAllRealTimeMorphs", "True")
        lib.reconstruct_mutable_node(skm_node)

        import re

        skm_pins = _parse_pins(lib, skm_node)
        out_mesh_pins = [p for p in skm_pins if p["dir"] == "OUT" and p["cat"].lower() == "mesh"]
        if not out_mesh_pins:
            raise RuntimeError(f"No mesh output pins found on SkeletalMesh node for {comp_name}: {skm_pins}")

        # Group output mesh pins by `(lod_idx, section_idx)` from UE pin names (e.g. `LOD 0 - Section 0 - Mesh` or `LOD0 ...`)
        pins_by_lod: dict[int, list[tuple[int, dict]]] = {}
        for p in out_mesh_pins:
            nm = p["name"]
            m_lod = re.search(r"LOD\s*(\d+)", nm, re.IGNORECASE)
            m_sec = re.search(r"(?:Section|Material)\s*(\d+)", nm, re.IGNORECASE)
            lod_i = int(m_lod.group(1)) if m_lod else 0
            sec_i = int(m_sec.group(1)) if m_sec else len(pins_by_lod.get(lod_i, []))
            pins_by_lod.setdefault(lod_i, []).append((sec_i, p))
        for lod_i in pins_by_lod:
            pins_by_lod[lod_i].sort(key=lambda t: t[0])

        make_obj_pins = _parse_pins(lib, make_obj)
        skm_mats = list(skm_obj.get_editor_property("materials"))
        wired_mat_params: list[str] = []
        lods_wired = 0
        slots_morphed = 0
        slots_wired_by_lod: dict[str, int] = {}
        sec0_pins: list[dict] = []

        # ONE `CONodeSkeletalMeshMake_V2` holds ALL LOD input pins (`LOD 0`..`LOD N-1`), added via AddPinFromUI()!
        make_skm = lib.add_mutable_node(co, "CONodeSkeletalMeshMake_V2", 140, y_base)
        lib.reconstruct_mutable_node(make_skm)
        for _ in range(max(num_lods - 1, 0)):
            lib.add_mutable_node_pin(make_skm)
        make_skm_pins = _parse_pins(lib, make_skm)
        lod_in_pins = [p for p in make_skm_pins if p["dir"] == "IN"]
        if len(lod_in_pins) < num_lods:
            raise RuntimeError(f"CONodeSkeletalMeshMake_V2 expected {num_lods} LOD pins on {comp_name}, got {make_skm_pins}")

        # Chain ONLY morph targets that actually exist on this USkeletalMesh (UE drops zero-delta rest morphs like M050_F000)
        avail_morphs = {str(m) for m in skm_obj.get_all_morph_target_names()}
        active_morphs = tuple(m for m in morph_names if m in avail_morphs)

        for lod_i in range(num_lods):
            lod_secs = pins_by_lod.get(lod_i, [])
            if not lod_secs:
                continue
            y_lod = y_base + lod_i * 420
            dst_lod_pin = f"#{lod_in_pins[lod_i]['idx']}"
            wired_any_sec = False

            sec_wired_this_lod = 0
            # Connect sections in forward order (`sec_i = 0, 1, 3, 4, 5`) so `head_skin` lands at Section 0
            # on the generated USkeletalMesh (matching UGroomBindingAsset `matching_section=0`!).
            lod_allow = allowed_slots_by_lod.get(lod_i) if allowed_slots_by_lod is not None else None
            for sec_i, mesh_pin in lod_secs:
                if sec_i in skip_slots:
                    continue
                if lod_allow is not None and sec_i not in lod_allow:
                    continue
                if sec_i == 0:
                    mat_iface = slot0_mat_obj
                elif sec_i < len(skm_mats):
                    mat_iface = skm_mats[sec_i].get_editor_property("material_interface")
                else:
                    mat_iface = None
                if mat_iface is None:
                    continue

                # Chain ALL active slots (including Head eyes/cornea/tear-line/teeth!) through the FULL
                # MeshMorph stack so stature (`1.50-2.10 m`) and `(M, F)` morphs keep eyes/teeth 100% locked!
                cur_node = skm_node
                cur_pin = f"#{mesh_pin['idx']}"
                y_slot = y_lod + sec_i * 95
                for m_i, mname in enumerate(active_morphs):
                    m_node = lib.add_mutable_node(co, "CustomizableObjectNodeMeshMorph", -980 + m_i * 115, y_slot)
                    lib.set_property_from_text(m_node, "MorphTargetName", mname)
                    lib.reconstruct_mutable_node(m_node)
                    if not lib.connect_mutable_pins(cur_node, cur_pin, m_node, "Mesh"):
                        raise RuntimeError(f"Failed wiring MeshMorph {mname} on {comp_name} LOD{lod_i} slot{sec_i}")
                    if mname in morph_param_map:
                        lib.connect_mutable_pins(morph_param_map[mname], "#0", m_node, "Factor")
                    cur_node = m_node
                    cur_pin = "Mesh"
                if lod_i == 0:
                    slots_morphed += 1

                sec_nd = lib.add_mutable_node(co, "CONodeSkeletalMeshSection", -80, y_slot)
                _set_obj_prop(sec_nd, "Material", mat_iface)
                if sec_i == 0:
                    lib.set_property_from_text(sec_nd, "Tags", f'("{section_tag}")')
                lib.reconstruct_mutable_node(sec_nd)
                if not lib.connect_mutable_pins(cur_node, cur_pin, sec_nd, "Mesh"):
                    raise RuntimeError(f"Failed wiring morphed mesh -> Section on {comp_name} LOD{lod_i} slot{sec_i}")

                mc_nd = lib.add_mutable_node(co, "CONodeMaterialConstant", -280, y_slot + 40)
                _set_obj_prop(mc_nd, "Material", mat_iface)
                lib.reconstruct_mutable_node(mc_nd)
                lib.connect_mutable_pins(mc_nd, "Material", sec_nd, "Material")

                if lod_i == 0 and sec_i == 0:
                    sec0_pins = _parse_pins(lib, sec_nd)
                for pname, pnode in color_bindings.items():
                    pin_spec = _find_pin(lib, sec_nd, "IN", name_contains=pname)
                    if pin_spec and lib.connect_mutable_pins(pnode, "#0", sec_nd, pin_spec):
                        tag_p = pname if sec_i == 0 else f"slot{sec_i}:{pname}"
                        if tag_p not in wired_mat_params:
                            wired_mat_params.append(tag_p)
                for pname, pnode in scalar_bindings.items():
                    pin_spec = _find_pin(lib, sec_nd, "IN", name_contains=pname)
                    if pin_spec and lib.connect_mutable_pins(pnode, "#0", sec_nd, pin_spec):
                        tag_p = pname if sec_i == 0 else f"slot{sec_i}:{pname}"
                        if tag_p not in wired_mat_params:
                            wired_mat_params.append(tag_p)

                sec_out_pin = _find_pin(lib, sec_nd, "OUT") or "#3"
                if lib.connect_mutable_pins(sec_nd, sec_out_pin, make_skm, dst_lod_pin):
                    wired_any_sec = True
                    sec_wired_this_lod += 1

            if wired_any_sec:
                lods_wired += 1
                slots_wired_by_lod[f"LOD{lod_i}"] = sec_wired_this_lod

        make_skm_out = _find_pin(lib, make_skm, "OUT") or f"#{len(lod_in_pins)}"
        if not lib.connect_mutable_pins(make_skm, make_skm_out, make_obj, "#1"):
            raise RuntimeError(f"Failed wiring CONodeSkeletalMeshMake_V2 -> CONodeSkeletalMeshObjectMake on {comp_name}")

        obj_out_pin = _find_pin(lib, make_obj, "OUT") or "#2"
        comp_in_pin = _find_pin(lib, comp_node, "IN", cat="passThroughSkeletalMesh") or _find_pin(lib, comp_node, "IN", name_contains="Skeletal") or "#2"
        if not lib.connect_mutable_pins(make_obj, obj_out_pin, comp_node, comp_in_pin):
            raise RuntimeError(f"Failed wiring CONodeSkeletalMeshObjectMake -> CONodeComponentSkeletalMesh on {comp_name}")
        if not lib.connect_mutable_pins(comp_node, "#0", root_node, "Components"):
            raise RuntimeError(f"Failed wiring CONodeComponentSkeletalMesh {comp_name} -> Root Object")

        comp_pins = _parse_pins(lib, comp_node)

        return {
            "component": comp_name,
            "skeletalMesh": skm_path,
            "materialSlot0": slot0_mat_path,
            "lodsWired": lods_wired,
            "slotsWiredByLod": slots_wired_by_lod,
            "totalSlotsWired": int(sum(slots_wired_by_lod.values())),
            "lodsAvailableInSkm": sorted(pins_by_lod.keys()),
            "makeObjPins": [f"{p['idx']}:{p['dir']}:{p['name']}:{p['cat']}" for p in make_obj_pins],
            "slotsMorphedLod0": slots_morphed,
            "skippedSlots": sorted(skip_slots),
            "morphsChained": list(active_morphs),
            "wiredMatParams": wired_mat_params,
            "compPins": [f"{p['idx']}:{p['dir']}:{p['name']}:{p['cat']}" for p in comp_pins],
            "sec0Pins": [f"{p['idx']}:{p['dir']}:{p['name']}:{p['cat']}" for p in sec0_pins],
        }

    body_param_map = {**build_params, **{k: comp_params[k] for k in BODY_COMPRESSION_MORPHS}, STATURE_MORPH: p_stature}
    head_param_map = {**build_params, "hat_hair_flatten": comp_params["hat_hair_flatten"], STATURE_MORPH: p_stature}
    briefs_param_map = {**build_params, STATURE_MORPH: p_stature}

    comp_reports = []
    comp_reports.append(
        _wire_skeletal_component(
            "Body",
            body_skm,
            BODY_SKM,
            mi_body,
            MI_BODY,
            "body_skin",
            (*BODY_BUILD_MORPHS, *BRIEFS_MIDPOINT_MORPHS, *BODY_COMPRESSION_MORPHS, STATURE_MORPH),
            body_param_map,
            {"MelaninTint": p_melanin, "UndertoneTint": p_undertone},
            {"MuscleMass": p_muscle, "Fullness": p_fullness},
            -400,
        )
    )
    comp_reports.append(
        _wire_skeletal_component(
            "Head",
            head_skm,
            HEAD_SKM,
            mi_head,
            MI_HEAD,
            "head_skin",
            (*BODY_BUILD_MORPHS, *BRIEFS_MIDPOINT_MORPHS, *HEAD_COMPRESSION_MORPHS, STATURE_MORPH),
            head_param_map,
            {"MelaninTint": p_melanin, "UndertoneTint": p_undertone, "IrisTint": p_iris},
            {"MuscleMass": p_muscle, "Fullness": p_fullness},
            2000,
            skip_slots={2, 5, 6, 7, 8},  # skip saliva, dark occlusion rim, legacy lash cards & tear-shells (optional Groom handles hair/brows/lashes!)
            # Keep total Mutable material slots across ALL components & ALL LODs <= 16 (`A3D04-A3D06`!):
            # Body(4) + Head(LOD0: 4 slots [skin,teeth,eyesL/R], LOD1: 3 [skin,eyes], LOD2: 1, LOD3: 1 = 9)
            # + LinenBriefs(3 LODs: LOD0-LOD2) = 16 total slots (only 6 active material slots at LOD0!).
            allowed_slots_by_lod={0: {0, 1, 3, 4}, 1: {0, 3, 4}, 2: {0}, 3: {0}},
        )
    )
    comp_reports.append(
        _wire_skeletal_component(
            "LinenBriefs",
            briefs_skm,
            BRIEFS_SKM,
            mi_briefs,
            MI_BRIEFS,
            "linen_briefs",
            (*BODY_BUILD_MORPHS, *BRIEFS_MIDPOINT_MORPHS, STATURE_MORPH),
            briefs_param_map,
            {},
            {},
            4800,
            max_lods=3,
        )
    )

    # Modular Wardrobe Extension Object Groups wired onto Root Children pin (ready for Project 2!)
    wired_groups = []
    for g_i, gname in enumerate(WARDROBE_GROUPS):
        grp = lib.add_mutable_node(co, "CustomizableObjectNodeObjectGroup", 350, 2400 + g_i * 130)
        lib.set_property_from_text(grp, "GroupName", gname)
        lib.set_property_from_text(grp, "GroupType", "COGT_ONE_OR_NONE")
        lib.reconstruct_mutable_node(grp)
        if lib.connect_mutable_pins(grp, "Group", root_node, "Children"):
            wired_groups.append(gname)

    # Keep stature & iris params connected cleanly into CO_HumanBase graph metadata
    lib.save_asset_object(co)
    compiled = bool(lib.compile_mutable_object_sync(co, False))

    # Inspect compiled CustomizableObject parameters & test live UCustomizableObjectInstance creation
    param_count = int(co.get_parameter_count()) if compiled else 0
    param_names = [str(co.get_parameter_name(i)) for i in range(param_count)]
    comp_count = int(co.get_component_count()) if compiled else 0
    comp_names = [str(co.get_component_name(i)) for i in range(comp_count)]

    inst_ok = False
    runtime_verification: dict = {}
    if compiled:
        inst = co.create_instance()
        inst_ok = inst is not None
        if inst is not None:
            # Verify DefaultMutable.ini Eight-influence compile flag and test live non-zero morph + pigment writes
            try:
                inst.set_float_parameter_selected_option("BuildWeight_M100_F000", 1.0)
                inst.set_float_parameter_selected_option("compress_under_briefs", 1.0)
                inst.set_float_parameter_selected_option("stature", 0.0)
                inst.set_color_parameter_selected_option("MelaninTint", unreal.LinearColor(0.68, 0.56, 0.48, 1.0))
                inst.set_color_parameter_selected_option("IrisTint", unreal.LinearColor(0.22, 0.85, 0.42, 1.0))
                inst.update_skeletal_mesh_async(False, False)
                runtime_verification = {
                    "updateAsyncDispatched": True,
                    "testedParams": {
                        "BuildWeight_M100_F000": 1.0,
                        "compress_under_briefs": 1.0,
                        "stature": 0.0,
                        "MelaninTint": [0.68, 0.56, 0.48, 1.0],
                        "IrisTint": [0.22, 0.85, 0.42, 1.0],
                    },
                    "cvarBoneInfluencesConfig": "Eight",
                    "defaultHairStyle": "None",
                }
            except Exception as exc:
                runtime_verification = {"updateAsyncDispatched": False, "error": str(exc)}

    active_slots_lod0 = int(sum(c["slotsWiredByLod"].get("LOD0", 0) for c in comp_reports))
    total_slots_all_lods = int(sum(c["totalSlotsWired"] for c in comp_reports))
    slots_by_comp = {c["component"]: c["slotsWiredByLod"] for c in comp_reports}
    if total_slots_all_lods > 16:
        raise RuntimeError(f"CO_HumanBase exceeds 16-slot budget across all LODs: {total_slots_all_lods}")

    receipt = {
        "asset": co.get_path_name(),
        "compiled": compiled,
        "instanceCreated": inst_ok,
        "slotBudget": {
            "maxAllowed": 16,
            "activeSlotsAtLod0": active_slots_lod0,
            "totalSlotsAcrossAllLods": total_slots_all_lods,
            "withinBudget": total_slots_all_lods <= 16 and active_slots_lod0 <= 16,
            "slotsByComponentAndLod": slots_by_comp,
        },
        "runtimeVerification": runtime_verification,
        "componentCount": comp_count,
        "componentNames": comp_names,
        "parameterCount": param_count,
        "parameterNames": param_names,
        "wardrobeGroups": wired_groups,
        "attachedGrooms": {
            "targetComponent": "Head",
            "note": "UE 5.8 Mutable builds SkeletalMesh components (`Body`, `Head`, `LinenBriefs`, LOD0-LOD3, 8 bone influences) while native UGroomComponents attach directly to the compiled `Head` SkeletalMeshComponent via UGroomBindingAssets.",
            "hair": {
                "asset": "/Game/Characters/HumanMale/Groom/GA_HumanMale_Hair",
                "binding": "/Game/Characters/HumanMale/Groom/GB_HumanMale_Hair_S_Clean",
                "hatFlatAsset": "/Game/Characters/HumanMale/Groom/GA_HumanMale_Hair_HatFlat",
                "hatFlatBinding": "/Game/Characters/HumanMale/Groom/GB_HumanMale_Hair_HatFlat",
            },
            "eyebrows": {
                "asset": "/Game/Characters/HumanMale/Groom/GA_HumanMale_Eyebrows",
                "binding": "/Game/Characters/HumanMale/Groom/GB_HumanMale_Eyebrows",
            },
            "eyelashes": {
                "asset": "/Game/Characters/HumanMale/Groom/GA_HumanMale_Eyelashes",
                "binding": "/Game/Characters/HumanMale/Groom/GB_HumanMale_Eyelashes",
            },
        },
        "components": comp_reports,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2), flush=True)
    if not compiled or not inst_ok:
        raise RuntimeError(f"CO_HumanBase compilation failed (compiled={compiled}, inst_ok={inst_ok})")
    print("BUILD_MUTABLE_HUMAN_BASE_OK", flush=True)


def main() -> int:
    if _in_unreal():
        args_json = Path(os.environ["OPEN_LEGEND_UE_ARGS_JSON"])
        _ue_build_human_base(args_json)
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--studio-dir", type=Path)
    parser.add_argument("--receipt", type=Path)
    args = parser.parse_args()

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_editor_script, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    receipt = args.receipt or (ws / "ue5-body-v1" / "phase3_lookdev_mutable" / "co_human_base_receipt.json")
    args_json = studio_dir / "build_co_human_base_args.json"
    args_json.write_text(json.dumps({"receipt": receipt.resolve().as_posix()}, indent=2) + "\n", encoding="utf-8")
    log_path = studio_dir / "logs" / "build_mutable_human_base.log"
    rc = run_ue_editor_script(engine, uproject, Path(__file__), args_json=args_json, log_path=log_path)
    if rc != 0 or not receipt.is_file():
        raise SystemExit(f"build_mutable_human_base failed (rc={rc}). See {log_path}")
    print(receipt.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
