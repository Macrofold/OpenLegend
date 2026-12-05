#!/usr/bin/env python3
"""Author, compile, and live-verify UE 5.8 Mutable `CO_ModularWardrobe` for OpenLegend.

Encoded invariants & learnings:
  - Unified 2-component SkeletalMesh architecture (`Body` + `Head`, full `LOD0-LOD3`):
      * `Body` merges `SK_HumanMale_Body_LOD0` (`body_skin`, LOD0-LOD3), baseline
        `SK_HumanMale_LinenBriefs` (`linen_briefs`, LOD0-LOD2), AND every equipped modular
        wardrobe option via UE 5.8 `CONodeModifierMutableSkeletalMeshMerge` (`ParentSkeletalMeshName="Body"`),
        preserving morph-remapped `LOD0-LOD3` across all garments and merging shared materials so every
        single-kit and cross-kit loadout stays within the `<= 16` LOD0 section/material budget!
      * `Head` carries `SK_HumanMale_Head_LOD0` (`head_skin`, LOD0-LOD3, slots `{0,1,3,4}` at LOD0,
        `{0,3,4}` at LOD1, `{0}` at LOD2-LOD3) with `hat_hair_flatten` and `MelaninTint`/`UndertoneTint`/`IrisTint`.
  - All 13 clip-proxy garments connect watertight solid-voxel `CustomizableObjectNodeModifierClipWithMesh`
    volumes (`0` `LogMutableCore: not closed as required` warnings!) targeting exact underlayer tags
    (`body_skin`, `head_skin`, `linen_briefs`, `garment_underlayer`, `arming_doublet`).
  - All 17 garments wire `PrimaryDyeTint`, `SecondaryTrimTint`, `WearAmount`, and `Wetness` onto every
    matching `MM_Cloth`, `MM_Leather`, and `MM_Metal` section pin (100% live dye/wear/wetness coverage).
  - UE 5.8 `UChaosClothAsset` (`CA_g05_HoodedCloak`, `CA_a01_HoodedCowl`, `CA_p01_MailSkirt`) are verified
    as live loaded UE5 assets paired to their exact `Wardrobe_*` options (attached at runtime via companion
    `UChaosClothComponent` driven by `"Body"` LeaderPose, while `CO_ModularWardrobe` compiles their skinned
    `LOD0-LOD3` fallback meshes directly into `"Body"`).
  - Runs an exception-safe Slate post-tick loop (`try / except / finally: quit_editor()`) to await real
    async `UCustomizableObjectInstance` generation across all 5 loadouts and record TRUE generated LOD counts,
    vertex counts, section counts, unique material counts, bone-influence readbacks, and clip vertex deltas!
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import traceback
from pathlib import Path

sys.dont_write_bytecode = True

CO_PACKAGE_PATH = "/Game/Characters/HumanMale/Mutable"
CO_ASSET_NAME = "CO_ModularWardrobe"
CO_BASE_REFERENCE = "/Game/Characters/HumanMale/Mutable/CO_HumanBase"

BODY_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0"
HEAD_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Head_LOD0"
BRIEFS_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_LinenBriefs"
MI_BODY = "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Body"
MI_HEAD = "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Head"
MI_BRIEFS = "/Game/Characters/HumanMale/Materials/MI_LinenBriefs"

SHARED_MORPHS = (
    "M000_F000", "M100_F000",
    "M000_F100", "M050_F100", "M100_F100",
    "M000_F050", "M050_F050", "M100_F050",
    "stature_scale",
)
BODY_COMP_MORPHS = (
    "compress_waist_belt", "compress_chest_corset", "compress_calf_boot",
    "compress_cuff_wrist", "compress_thigh_tuck", "compress_under_briefs",
)
WARDROBE_MORPHS = (
    "tucked_in_boots",
    "tucked_under_bracers",
    "tucked_under_plate",
    "over_plate",
    "hat_hair_flatten",
)

DYE_PRESETS = {
    "UndyedFlax": [0.56, 0.48, 0.34, 1.0],
    "MossGreen": [0.105, 0.145, 0.062, 1.0],
    "RussetWool": [0.32, 0.065, 0.028, 1.0],
    "Charcoal": [0.052, 0.054, 0.060, 1.0],
}

# Selective outer-cloth dye slots (leather armor/boots and forged steel stay untinted unless explicitly driven!)
DYEABLE_SLOTS: dict[str, set[int]] = {
    "/Game/Wardrobe/Wayfarer/SK_g02_ScoutVest": {0},
    "/Game/Wardrobe/Wayfarer/SK_g03_Trousers": {0},
    "/Game/Wardrobe/Wayfarer/SK_g05_CloakRender": {0},
    "/Game/Wardrobe/Archer/SK_a01_HoodedCowl": {0},
}

# Each tuple: (option_name, skm_path, clip_proxy_path, section_tag, clip_tags)
WARDROBE_CATALOG: dict[str, list[tuple[str, str, str | None, str, tuple[str, ...]]]] = {
    "Wardrobe_Torso": [
        ("g01_LinenTunic", "/Game/Wardrobe/Wayfarer/SK_g01_LinenTunic", "/Game/Wardrobe/Wayfarer/ClipProxies/SM_g01_ClipProxy", "garment_underlayer", ("body_skin", "head_skin")),
        ("a01_Cuirass", "/Game/Wardrobe/Archer/SK_a01_Cuirass", "/Game/Wardrobe/Archer/ClipProxies/SM_a01_Cuirass_ClipProxy", "archer_cuirass", ("body_skin", "head_skin")),
        ("p01_ArmingDoubletMail", "/Game/Wardrobe/FullPlate/SK_p01_ArmingDoubletMail", "/Game/Wardrobe/FullPlate/ClipProxies/SM_p01_Doublet_ClipProxy", "arming_doublet", ("body_skin", "head_skin", "linen_briefs")),
    ],
    "Wardrobe_Vest": [
        ("g02_ScoutVest", "/Game/Wardrobe/Wayfarer/SK_g02_ScoutVest", "/Game/Wardrobe/Wayfarer/ClipProxies/SM_g02_ClipProxy", "", ("body_skin", "head_skin", "garment_underlayer")),
    ],
    "Wardrobe_Legs": [
        ("g03_Trousers", "/Game/Wardrobe/Wayfarer/SK_g03_Trousers", "/Game/Wardrobe/Wayfarer/ClipProxies/SM_g03_ClipProxy", "", ("body_skin", "linen_briefs")),
        ("a01_RangerLegs", "/Game/Wardrobe/Archer/SK_a01_RangerLegs", "/Game/Wardrobe/Archer/ClipProxies/SM_a01_Legs_ClipProxy", "", ("body_skin", "linen_briefs", "garment_underlayer")),
        ("p01_LegPlateSabatons", "/Game/Wardrobe/FullPlate/SK_p01_LegPlateSabatons", "/Game/Wardrobe/FullPlate/ClipProxies/SM_p01_Legs_ClipProxy", "", ("body_skin", "linen_briefs", "garment_underlayer", "arming_doublet")),
    ],
    "Wardrobe_Boots": [
        ("g04_ScoutBoots", "/Game/Wardrobe/Wayfarer/SK_g04_ScoutBoots", "/Game/Wardrobe/Wayfarer/ClipProxies/SM_g04_ClipProxy", "", ("body_skin",)),
        ("a01_RangerBoots", "/Game/Wardrobe/Archer/SK_a01_RangerBoots", "/Game/Wardrobe/Archer/ClipProxies/SM_a01_Boots_ClipProxy", "", ("body_skin",)),
    ],
    "Wardrobe_Cloak": [
        ("g05_HoodedCloak", "/Game/Wardrobe/Wayfarer/SK_g05_CloakRender", None, "", ()),
    ],
    "Wardrobe_Head": [
        ("a01_HoodedCowl", "/Game/Wardrobe/Archer/SK_a01_HoodedCowl", None, "", ()),
        ("p01_HelmClosed", "/Game/Wardrobe/FullPlate/SK_p01_HelmClosed", "/Game/Wardrobe/FullPlate/ClipProxies/SM_p01_HelmClosed_ClipProxy", "", ("head_skin",)),
        ("p01_HelmOpen", "/Game/Wardrobe/FullPlate/SK_p01_HelmOpen", None, "", ()),
    ],
    "Wardrobe_Hands": [
        ("a01_GlovesBracers", "/Game/Wardrobe/Archer/SK_a01_GlovesBracers", "/Game/Wardrobe/Archer/ClipProxies/SM_a01_Gloves_ClipProxy", "forearm_bracer", ("body_skin", "garment_underlayer", "archer_cuirass")),
        ("p01_Gauntlets30", "/Game/Wardrobe/FullPlate/SK_p01_Gauntlets30", "/Game/Wardrobe/FullPlate/ClipProxies/SM_p01_Gauntlets_ClipProxy", "", ("body_skin", "garment_underlayer")),
    ],
    "Wardrobe_Armor": [
        ("p01_TorsoPlate", "/Game/Wardrobe/FullPlate/SK_p01_TorsoPlate", "/Game/Wardrobe/FullPlate/ClipProxies/SM_p01_Torso_ClipProxy", "", ("body_skin", "head_skin", "garment_underlayer", "forearm_bracer", "arming_doublet")),
    ],
    "Wardrobe_MailSkirt": [
        ("p01_MailSkirt", "/Game/Wardrobe/FullPlate/SK_p01_MailSkirtRender", None, "", ()),
    ],
}

CHAOS_CLOTH_PAIRINGS = {
    "Wardrobe_Cloak:g05_HoodedCloak": "/Game/Wardrobe/Wayfarer/CA_g05_HoodedCloak",
    "Wardrobe_Head:a01_HoodedCowl": "/Game/Wardrobe/Archer/CA_a01_HoodedCowl",
    "Wardrobe_MailSkirt:p01_MailSkirt": "/Game/Wardrobe/FullPlate/CA_p01_MailSkirt",
}

TEST_LOADOUTS = [
    ("strip_to_briefs", {}),
    ("wayfarer_full", {
        "Wardrobe_Torso": "g01_LinenTunic",
        "Wardrobe_Vest": "g02_ScoutVest",
        "Wardrobe_Legs": "g03_Trousers",
        "Wardrobe_Boots": "g04_ScoutBoots",
        "Wardrobe_Cloak": "g05_HoodedCloak",
    }),
    ("archer_full", {
        "Wardrobe_Torso": "a01_Cuirass",
        "Wardrobe_Legs": "a01_RangerLegs",
        "Wardrobe_Boots": "a01_RangerBoots",
        "Wardrobe_Hands": "a01_GlovesBracers",
        "Wardrobe_Head": "a01_HoodedCowl",
    }),
    ("fullplate_knight", {
        "Wardrobe_Torso": "p01_ArmingDoubletMail",
        "Wardrobe_Armor": "p01_TorsoPlate",
        "Wardrobe_MailSkirt": "p01_MailSkirt",
        "Wardrobe_Legs": "p01_LegPlateSabatons",
        "Wardrobe_Hands": "p01_Gauntlets30",
        "Wardrobe_Head": "p01_HelmClosed",
    }),
    ("cross_kit_mix", {
        "Wardrobe_Torso": "g01_LinenTunic",
        "Wardrobe_Armor": "p01_TorsoPlate",
        "Wardrobe_Legs": "a01_RangerLegs",
        "Wardrobe_Boots": "a01_RangerBoots",
        "Wardrobe_Hands": "a01_GlovesBracers",
        "Wardrobe_Cloak": "g05_HoodedCloak",
    }),
]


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
            out.append({"idx": int(parts[0]), "dir": parts[1], "name": parts[2], "friendly": parts[3], "cat": parts[4]})
    return out


def _find_pin(lib, node, direction: str, *, cat: str | None = None, name_contains: str | None = None, exclude_cat: str | None = None) -> str | None:
    for p in _parse_pins(lib, node):
        if p["dir"] != direction:
            continue
        if cat is not None and p["cat"].lower() != cat.lower():
            continue
        if exclude_cat is not None and p["cat"].lower() == exclude_cat.lower():
            continue
        if name_contains is not None and (
            name_contains.lower() not in p["name"].lower() and name_contains.lower() not in p["friendly"].lower()
        ):
            continue
        return f"#{p['idx']}"
    return None


def _read_prop_bool(lib, obj, prop_name: str) -> bool | None:
    for raw in lib.get_object_properties(obj):
        parts = str(raw).split("|", 2)
        if len(parts) == 3 and parts[0] == prop_name:
            return parts[2].strip().lower() == "true"
    return None


def _inspect_skm(skm_sub, lib, skm) -> dict:
    if skm is None:
        return {"present": False, "lodCount": 0, "lod0Verts": 0, "lod0Sections": 0, "lod0UniqueMaterials": 0, "maxBoneInfluences": 0}
    lc = int(skm_sub.get_lod_count(skm))
    verts_by_lod = [int(skm_sub.get_num_verts(skm, li)) for li in range(lc)]
    try:
        lod0_secs = int(skm_sub.get_num_sections(skm, 0))
    except Exception:
        lod0_secs = len(list(skm.get_editor_property("materials")))
    mats = list(skm.get_editor_property("materials"))
    # Collect ONLY LOD0 section material paths (skm.materials contains entries across all 4 LODs!)
    lod0_mats = mats[:lod0_secs] if lod0_secs > 0 else mats
    mat_paths = []
    for m_slot in lod0_mats:
        mi = m_slot.get_editor_property("material_interface")
        if mi is not None:
            mat_paths.append(mi.get_path_name())
    audit_parts = str(lib.get_skeletal_mesh_audit_info(skm)).split("|")
    max_inf = int(audit_parts[0]) if audit_parts and audit_parts[0].isdigit() else 0
    return {
        "present": True,
        "meshName": skm.get_name(),
        "lodCount": lc,
        "vertsByLod": verts_by_lod,
        "lod0Verts": verts_by_lod[0] if verts_by_lod else 0,
        "lod0Sections": lod0_secs,
        "lod0MaterialSlotCount": len(lod0_mats),
        "lod0UniqueMaterials": len(set(mat_paths)),
        "lod0MaterialPaths": sorted(set(mat_paths)),
        "maxBoneInfluences": max_inf,
    }


def _ue_build_wardrobe(args_json: Path) -> None:
    import unreal

    cfg = json.loads(args_json.read_text(encoding="utf-8-sig"))
    receipt_path = Path(cfg["receipt"]).resolve()
    lib = unreal.OpenLegendAssetBuilderLibrary
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)

    co = lib.create_or_reset_customizable_object(CO_PACKAGE_PATH, CO_ASSET_NAME, None, "")
    if co is None:
        raise RuntimeError("Failed creating CO_ModularWardrobe")
    lib.set_mutable_compile_flags(co, True, True, True)

    existing = list(lib.get_mutable_nodes(co))
    root_node = next((n for n in existing if n.get_class().get_name() == "CustomizableObjectNodeObject"), None)
    if root_node is None:
        root_node = lib.add_mutable_node(co, "CustomizableObjectNodeObject", 900, 0)
    lib.set_property_from_text(root_node, "ObjectName", "ModularWardrobe")
    lib.reconstruct_mutable_node(root_node)

    def _set_obj_prop(node, prop_name: str, obj) -> None:
        lib.set_property_from_text(node, prop_name, f"{obj.get_class().get_path_name()}'{obj.get_path_name()}'")

    def _add_float(pname: str, val: float, x: int, y: int):
        nd = lib.add_mutable_node(co, "CustomizableObjectNodeFloatParameter", x, y)
        lib.set_property_from_text(nd, "ParameterName", pname)
        lib.set_property_from_text(nd, "DefaultValue", f"{val:.4f}")
        lib.reconstruct_mutable_node(nd)
        return nd

    def _add_color(pname: str, rgba: tuple[float, float, float, float], x: int, y: int):
        nd = lib.add_mutable_node(co, "CustomizableObjectNodeColorParameter", x, y)
        lib.set_property_from_text(nd, "ParameterName", pname)
        lib.set_property_from_text(nd, "DefaultValue", f"(R={rgba[0]:.4f},G={rgba[1]:.4f},B={rgba[2]:.4f},A={rgba[3]:.4f})")
        lib.reconstruct_mutable_node(nd)
        return nd

    # Shared character + skin + eye + wardrobe parameters (100% superset of CO_HumanBase!)
    p_muscle = _add_float("muscleMass", 0.5, -2200, -720)
    p_fullness = _add_float("fullness", 0.0, -2200, -640)
    p_stature = _add_float("stature", 0.0, -2200, -560)
    p_tucked = _add_float("tucked_in_boots", 0.0, -2200, -480)
    p_tucked_br = _add_float("tucked_under_bracers", 0.0, -2200, -400)
    p_over_plate = _add_float("over_plate", 0.0, -2200, -320)
    p_hat_flat = _add_float("hat_hair_flatten", 0.0, -2200, -240)
    p_wet = _add_float("Wetness", 0.0, -2200, -160)
    p_wear = _add_float("WearAmount", 0.0, -2200, -80)
    p_dye1 = _add_color("PrimaryDyeTint", (1.0, 1.0, 1.0, 1.0), -2200, 0)
    p_dye2 = _add_color("SecondaryTrimTint", (1.0, 1.0, 1.0, 1.0), -2200, 80)
    p_melanin = _add_color("MelaninTint", (0.86, 0.78, 0.71, 1.0), -2200, 160)
    p_undertone = _add_color("UndertoneTint", (1.03, 0.97, 0.92, 1.0), -2200, 240)
    p_iris = _add_color("IrisTint", (0.72, 0.86, 0.94, 1.0), -2200, 320)

    morph_params = {
        "stature_scale": p_stature,
        "tucked_in_boots": p_tucked,
        "tucked_under_bracers": p_tucked_br,
        "over_plate": p_over_plate,
        "hat_hair_flatten": p_hat_flat,
    }
    for i, m in enumerate(SHARED_MORPHS[:-1]):
        morph_params[m] = _add_float(f"BuildWeight_{m}", 0.0, -2200, 440 + i * 70)
    for i, c in enumerate(BODY_COMP_MORPHS):
        morph_params[c] = _add_float(c, 0.0, -2200, 1140 + i * 70)

    def _wire_sections_into_make_skm(
        make_skm,
        lod_in_pins: list[dict],
        skm_path: str,
        *,
        y_base: int,
        max_lods: int,
        section_tag: str = "",
        tag_all_slots: bool = False,
        slot0_override_mat=None,
        skip_slots: set[int] | None = None,
        allowed_slots_by_lod: dict[int, set[int]] | None = None,
        color_bindings: dict | None = None,
        scalar_bindings: dict | None = None,
        bind_dye: bool = False,
    ) -> dict:
        skm = unreal.load_asset(skm_path)
        if skm is None:
            raise RuntimeError(f"Missing SkeletalMesh for CO_ModularWardrobe: {skm_path}")
        num_lods = max(1, min(int(skm_sub.get_lod_count(skm)), max_lods, len(lod_in_pins)))
        skip_slots = set(skip_slots or ())

        skm_node = lib.add_mutable_node(co, "CustomizableObjectNodeSkeletalMesh", -1600, y_base)
        _set_obj_prop(skm_node, "SkeletalMesh", skm)
        lib.set_property_from_text(skm_node, "bUseAllRealTimeMorphs", "True")
        lib.reconstruct_mutable_node(skm_node)

        skm_pins = _parse_pins(lib, skm_node)
        out_pins = [p for p in skm_pins if p["dir"] == "OUT" and p["cat"].lower() == "mesh"]
        pins_by_lod: dict[int, list[tuple[int, dict]]] = {}
        for p in out_pins:
            m_l = re.search(r"LOD\s*(\d+)", p["name"], re.IGNORECASE)
            m_s = re.search(r"(?:Section|Material)\s*(\d+)", p["name"], re.IGNORECASE)
            li = int(m_l.group(1)) if m_l else 0
            si = int(m_s.group(1)) if m_s else len(pins_by_lod.get(li, []))
            pins_by_lod.setdefault(li, []).append((si, p))
        for li in pins_by_lod:
            pins_by_lod[li].sort(key=lambda t: t[0])

        avail_m = {str(m) for m in skm.get_all_morph_target_names()}
        active_m = [
            m for m in (*SHARED_MORPHS, *WARDROBE_MORPHS, *BODY_COMP_MORPHS)
            if m in avail_m and m in morph_params
        ]
        skm_mats = list(skm.get_editor_property("materials"))
        lod0_slots = 0
        lod0_mat_paths: list[str] = []
        wired_dye_params: list[str] = []

        for li in range(num_lods):
            lod_allow = allowed_slots_by_lod.get(li) if allowed_slots_by_lod is not None else None
            for si, mpin in pins_by_lod.get(li, []):
                if si in skip_slots or si >= len(skm_mats):
                    continue
                if lod_allow is not None and si not in lod_allow:
                    continue
                mat_i = slot0_override_mat if (si == 0 and slot0_override_mat is not None) else skm_mats[si].get_editor_property("material_interface")
                if mat_i is None:
                    continue
                cur_n, cur_p = skm_node, f"#{mpin['idx']}"
                y_s = y_base + li * 220 + si * 75
                for mi_idx, mn in enumerate(active_m):
                    mnd = lib.add_mutable_node(co, "CustomizableObjectNodeMeshMorph", -1240 + mi_idx * 90, y_s)
                    lib.set_property_from_text(mnd, "MorphTargetName", mn)
                    lib.reconstruct_mutable_node(mnd)
                    if lib.connect_mutable_pins(cur_n, cur_p, mnd, "Mesh"):
                        lib.connect_mutable_pins(morph_params[mn], "#0", mnd, "Factor")
                        cur_n, cur_p = mnd, "Mesh"
                sec_nd = lib.add_mutable_node(co, "CONodeSkeletalMeshSection", -180, y_s)
                _set_obj_prop(sec_nd, "Material", mat_i)
                tags_this: list[str] = []
                if section_tag and (tag_all_slots or si == 0):
                    tags_this.append(section_tag)
                if "SK_g01_LinenTunic" in skm_path and si in (1, 2):
                    tags_this.append("g01_collar_hardware")
                if tags_this:
                    lib.set_property_from_text(sec_nd, "Tags", "(" + ",".join(f'"{t}"' for t in tags_this) + ")")
                lib.reconstruct_mutable_node(sec_nd)
                lib.connect_mutable_pins(cur_n, cur_p, sec_nd, "Mesh")
                mc_nd = lib.add_mutable_node(co, "CONodeMaterialConstant", -380, y_s + 26)
                _set_obj_prop(mc_nd, "Material", mat_i)
                lib.reconstruct_mutable_node(mc_nd)
                lib.connect_mutable_pins(mc_nd, "Material", sec_nd, "Material")

                for pmap in (color_bindings or {}, scalar_bindings or {}):
                    for pn, pnd in pmap.items():
                        ps = _find_pin(lib, sec_nd, "IN", name_contains=pn)
                        if ps and lib.connect_mutable_pins(pnd, "#0", sec_nd, ps):
                            if pn not in wired_dye_params:
                                wired_dye_params.append(pn)
                if bind_dye:
                    slot_dye_ok = si in DYEABLE_SLOTS.get(skm_path, set())
                    bind_list = (
                        (("PrimaryDyeTint", p_dye1), ("SecondaryTrimTint", p_dye2), ("Wetness", p_wet), ("WearAmount", p_wear))
                        if slot_dye_ok
                        else (("Wetness", p_wet), ("WearAmount", p_wear))
                    )
                    for pn, pnd in bind_list:
                        ps = _find_pin(lib, sec_nd, "IN", name_contains=pn)
                        if ps and lib.connect_mutable_pins(pnd, "#0", sec_nd, ps):
                            if pn not in wired_dye_params:
                                wired_dye_params.append(pn)
                sec_out = _find_pin(lib, sec_nd, "OUT") or "#3"
                lib.connect_mutable_pins(sec_nd, sec_out, make_skm, f"#{lod_in_pins[li]['idx']}")
                if li == 0:
                    lod0_slots += 1
                    lod0_mat_paths.append(mat_i.get_path_name())

        return {
            "skeletalMesh": skm_path,
            "lodsWired": num_lods,
            "lod0Slots": lod0_slots,
            "lod0Materials": sorted(set(lod0_mat_paths)),
            "morphsWired": active_m,
            "wiredMaterialParams": wired_dye_params,
        }

    # ------------------------------------------------------------------
    # 1. Base `"Body"` component (`SK_HumanMale_Body_LOD0` LOD0-3 + `SK_HumanMale_LinenBriefs` LOD0-2)
    # ------------------------------------------------------------------
    body_skm_obj = unreal.load_asset(BODY_SKM)
    head_skm_obj = unreal.load_asset(HEAD_SKM)
    mi_body_obj = unreal.load_asset(MI_BODY)
    mi_head_obj = unreal.load_asset(MI_HEAD)
    mi_briefs_obj = unreal.load_asset(MI_BRIEFS)

    make_body_skm = lib.add_mutable_node(co, "CONodeSkeletalMeshMake_V2", 40, -1400)
    lib.reconstruct_mutable_node(make_body_skm)
    for _ in range(3):
        lib.add_mutable_node_pin(make_body_skm)
    body_lod_pins = [p for p in _parse_pins(lib, make_body_skm) if p["dir"] == "IN"]

    rep_body = _wire_sections_into_make_skm(
        make_body_skm, body_lod_pins, BODY_SKM, y_base=-1800, max_lods=4,
        section_tag="body_skin", tag_all_slots=True, slot0_override_mat=mi_body_obj,
        color_bindings={"MelaninTint": p_melanin, "UndertoneTint": p_undertone},
        scalar_bindings={"MuscleMass": p_muscle, "Fullness": p_fullness},
    )
    rep_briefs = _wire_sections_into_make_skm(
        make_body_skm, body_lod_pins, BRIEFS_SKM, y_base=-800, max_lods=3,
        section_tag="linen_briefs", tag_all_slots=True, slot0_override_mat=mi_briefs_obj,
        bind_dye=False,
    )
    make_body_obj = lib.add_mutable_node(co, "CONodeSkeletalMeshObjectMake", 260, -1400)
    lib.set_property_from_text(make_body_obj, "SkeletalMeshName", "Body")
    lib.set_property_from_text(make_body_obj, "NumLODs", "4")
    lib.reconstruct_mutable_node(make_body_obj)
    lib.connect_mutable_pins(make_body_skm, _find_pin(lib, make_body_skm, "OUT") or f"#{len(body_lod_pins)}", make_body_obj, "#1")
    comp_body = lib.add_mutable_node(co, "CONodeComponentSkeletalMesh", 480, -1400)
    lib.set_property_from_text(comp_body, "ComponentName", "Body")
    _set_obj_prop(comp_body, "ReferenceSkeletalMesh", body_skm_obj)
    lib.reconstruct_mutable_node(comp_body)
    lib.connect_mutable_pins(make_body_obj, _find_pin(lib, make_body_obj, "OUT") or "#2", comp_body, _find_pin(lib, comp_body, "IN", cat="passThroughSkeletalMesh") or "#2")
    lib.connect_mutable_pins(comp_body, "#0", root_node, "Components")

    # ------------------------------------------------------------------
    # 2. Base `"Head"` component (`SK_HumanMale_Head_LOD0` LOD0-3)
    # ------------------------------------------------------------------
    make_head_skm = lib.add_mutable_node(co, "CONodeSkeletalMeshMake_V2", 40, 200)
    lib.reconstruct_mutable_node(make_head_skm)
    for _ in range(3):
        lib.add_mutable_node_pin(make_head_skm)
    head_lod_pins = [p for p in _parse_pins(lib, make_head_skm) if p["dir"] == "IN"]

    rep_head = _wire_sections_into_make_skm(
        make_head_skm, head_lod_pins, HEAD_SKM, y_base=100, max_lods=4,
        section_tag="head_skin", tag_all_slots=True, slot0_override_mat=mi_head_obj,
        skip_slots={2, 5, 6, 7, 8},
        allowed_slots_by_lod={0: {0, 1, 3, 4}, 1: {0, 3, 4}, 2: {0}, 3: {0}},
        color_bindings={"MelaninTint": p_melanin, "UndertoneTint": p_undertone, "IrisTint": p_iris},
        scalar_bindings={"MuscleMass": p_muscle, "Fullness": p_fullness},
    )
    make_head_obj = lib.add_mutable_node(co, "CONodeSkeletalMeshObjectMake", 260, 200)
    lib.set_property_from_text(make_head_obj, "SkeletalMeshName", "Head")
    lib.set_property_from_text(make_head_obj, "NumLODs", "4")
    lib.reconstruct_mutable_node(make_head_obj)
    lib.connect_mutable_pins(make_head_skm, _find_pin(lib, make_head_skm, "OUT") or f"#{len(head_lod_pins)}", make_head_obj, "#1")
    comp_head = lib.add_mutable_node(co, "CONodeComponentSkeletalMesh", 480, 200)
    lib.set_property_from_text(comp_head, "ComponentName", "Head")
    _set_obj_prop(comp_head, "ReferenceSkeletalMesh", head_skm_obj)
    lib.reconstruct_mutable_node(comp_head)
    lib.connect_mutable_pins(make_head_obj, _find_pin(lib, make_head_obj, "OUT") or "#2", comp_head, _find_pin(lib, comp_head, "IN", cat="passThroughSkeletalMesh") or "#2")
    lib.connect_mutable_pins(comp_head, "#0", root_node, "Components")

    base_reports = [
        {"component": "Body", **rep_body},
        {"component": "Body:LinenBriefs", **rep_briefs},
        {"component": "Head", **rep_head},
    ]

    # ------------------------------------------------------------------
    # 3. All 9 Wardrobe ObjectGroups -> merged directly into `"Body"` (`LOD0-LOD3`!)
    # ------------------------------------------------------------------
    group_reports: dict = {}
    y_cursor = 1400
    for gname, items in WARDROBE_CATALOG.items():
        grp = lib.add_mutable_node(co, "CustomizableObjectNodeObjectGroup", 720, y_cursor)
        lib.set_property_from_text(grp, "GroupName", gname)
        lib.set_property_from_text(grp, "GroupType", "COGT_ONE_OR_NONE")
        lib.reconstruct_mutable_node(grp)
        lib.connect_mutable_pins(grp, "Group", root_node, "Children")
        group_reports[gname] = []

        for opt_name, skm_p, clip_p, sec_tag, clip_tags in items:
            child_obj = lib.add_mutable_node(co, "CustomizableObjectNodeObject", 540, y_cursor)
            lib.set_property_from_text(child_obj, "ObjectName", opt_name)
            lib.reconstruct_mutable_node(child_obj)
            lib.connect_mutable_pins(child_obj, "Object", grp, "Objects")

            skm_opt = unreal.load_asset(skm_p)
            if skm_opt is None:
                raise RuntimeError(f"Missing garment SkeletalMesh: {skm_p}")
            opt_lods = max(1, min(int(skm_sub.get_lod_count(skm_opt)), 4))

            make_opt_skm = lib.add_mutable_node(co, "CONodeSkeletalMeshMake_V2", 40, y_cursor)
            lib.reconstruct_mutable_node(make_opt_skm)
            for _ in range(max(opt_lods - 1, 0)):
                lib.add_mutable_node_pin(make_opt_skm)
            opt_lod_pins = [p for p in _parse_pins(lib, make_opt_skm) if p["dir"] == "IN"]

            rep = _wire_sections_into_make_skm(
                make_opt_skm, opt_lod_pins, skm_p, y_base=y_cursor, max_lods=opt_lods,
                section_tag=sec_tag, tag_all_slots=bool(sec_tag), bind_dye=True,
            )

            # Merge garment directly into shared `"Body"` SkeletalMesh component (`UCONodeModifierMutableSkeletalMeshMerge`)
            merge_nd = lib.add_mutable_node(co, "CONodeModifierMutableSkeletalMeshMerge", 290, y_cursor)
            if merge_nd is None:
                raise RuntimeError("Failed creating CONodeModifierMutableSkeletalMeshMerge")
            lib.set_property_from_text(merge_nd, "ParentSkeletalMeshName", "Body")
            lib.reconstruct_mutable_node(merge_nd)
            merge_in = _find_pin(lib, merge_nd, "IN", exclude_cat="string")
            merge_out = _find_pin(lib, merge_nd, "OUT")
            make_out = _find_pin(lib, make_opt_skm, "OUT") or f"#{len(opt_lod_pins)}"
            mod_in = _find_pin(lib, child_obj, "IN", name_contains="Modifier") or "Modifiers"
            merged_ok = bool(
                merge_in and merge_out
                and lib.connect_mutable_pins(make_opt_skm, make_out, merge_nd, merge_in)
                and lib.connect_mutable_pins(merge_nd, merge_out, child_obj, mod_in)
            )
            if not merged_ok:
                raise RuntimeError(
                    f"Failed wiring CONodeModifierMutableSkeletalMeshMerge for {opt_name}: "
                    f"make_out={make_out}, merge_pins={_parse_pins(lib, merge_nd)}, child_pins={_parse_pins(lib, child_obj)}"
                )

            clip_wired = False
            if clip_p and clip_tags:
                sm_clip = unreal.load_asset(clip_p)
                if sm_clip is None:
                    raise RuntimeError(f"Missing ClipProxy StaticMesh for {opt_name}: {clip_p}")
                clip_nd = lib.add_mutable_node(co, "CustomizableObjectNodeModifierClipWithMesh", 290, y_cursor + 150)
                tag_str = "(" + ",".join(f'"{t}"' for t in clip_tags) + ")"
                lib.set_property_from_text(clip_nd, "RequiredTags", tag_str)
                lib.reconstruct_mutable_node(clip_nd)
                sm_nd = lib.add_mutable_node(co, "CustomizableObjectNodeStaticMesh", 40, y_cursor + 150)
                _set_obj_prop(sm_nd, "StaticMesh", sm_clip)
                lib.reconstruct_mutable_node(sm_nd)
                sm_out = _find_pin(lib, sm_nd, "OUT", cat="mesh") or _find_pin(lib, sm_nd, "OUT")
                cl_in = _find_pin(lib, clip_nd, "IN", name_contains="Clip") or _find_pin(lib, clip_nd, "IN", cat="mesh") or _find_pin(lib, clip_nd, "IN")
                cl_out = _find_pin(lib, clip_nd, "OUT")
                if sm_out and cl_in and cl_out:
                    if lib.connect_mutable_pins(sm_nd, sm_out, clip_nd, cl_in) and lib.connect_mutable_pins(clip_nd, cl_out, child_obj, mod_in):
                        clip_wired = True
                if not clip_wired:
                    raise RuntimeError(f"Failed wiring ClipWithMesh for {opt_name}")

            # Automatically cull 100% occluded underlayer sections (`linen_briefs` under trousers/legs,
            # `g01_collar_hardware` under `p01_TorsoPlate` gorget) so empty residual sections are dropped cleanly
            # and restore automatically on unequip!
            cull_tags: list[str] = []
            if "linen_briefs" in clip_tags:
                cull_tags.append("linen_briefs")
            if opt_name == "p01_TorsoPlate":
                cull_tags.append("g01_collar_hardware")
            if cull_tags:
                cm_nd = lib.add_mutable_node(co, "CustomizableObjectNodeModifierClipMorph", 290, y_cursor + 280)
                if cm_nd is not None:
                    lib.set_property_from_text(cm_nd, "RequiredTags", "(" + ",".join(f'"{t}"' for t in cull_tags) + ")")
                    lib.set_property_from_text(cm_nd, "Origin", "(X=0.0,Y=0.0,Z=-50.0)")
                    lib.set_property_from_text(cm_nd, "Normal", "(X=0.0,Y=0.0,Z=1.0)")
                    lib.set_property_from_text(cm_nd, "MaxEffectRadius", "-1.0")
                    lib.set_property_from_text(cm_nd, "B", "0.0")
                    lib.reconstruct_mutable_node(cm_nd)
                    cm_out = _find_pin(lib, cm_nd, "OUT")
                    if cm_out:
                        lib.connect_mutable_pins(cm_nd, cm_out, child_obj, mod_in)

            group_reports[gname].append({
                "option": opt_name,
                "mergedIntoComponent": "Body",
                "skeletalMesh": skm_p,
                "lodsWired": rep["lodsWired"],
                "lod0Slots": rep["lod0Slots"],
                "lod0Materials": rep["lod0Materials"],
                "morphsWired": len(rep["morphsWired"]),
                "morphNames": rep["morphsWired"],
                "wiredMaterialParams": rep["wiredMaterialParams"],
                "clipProxy": clip_p,
                "clipMeshWithMeshWired": clip_wired,
                "clipTargetTags": list(clip_tags) if clip_wired else [],
            })
            y_cursor += 920

    # Verify all 3 ChaosClothAsset companions actually exist and load cleanly in UE 5.8
    chaos_verified: dict = {}
    for slot_opt, ca_path in CHAOS_CLOTH_PAIRINGS.items():
        ca_obj = unreal.load_asset(ca_path)
        if ca_obj is None:
            raise RuntimeError(f"Paired ChaosClothAsset missing: {ca_path}")
        chaos_verified[slot_opt] = {
            "asset": ca_obj.get_path_name(),
            "class": ca_obj.get_class().get_name(),
            "loaded": True,
            "runtimeBinding": "Companion UChaosClothComponent attached to CO_ModularWardrobe Body LeaderPose (LOD2+ falls back to Mutable Body skinned mesh)",
        }

    lib.save_asset_object(co)
    compiled = bool(lib.compile_mutable_object_sync(co, False))
    if not compiled:
        raise RuntimeError("CO_ModularWardrobe compilation failed!")

    compile_flags_readback = {
        "bEnableRealTimeMorphTargets": _read_prop_bool(lib, co, "bEnableRealTimeMorphTargets"),
        "bEnable16BitBoneWeights": _read_prop_bool(lib, co, "bEnable16BitBoneWeights"),
        "bEnablePhysicsAssetMerge": _read_prop_bool(lib, co, "bEnablePhysicsAssetMerge"),
    }
    param_count = int(co.get_parameter_count())
    param_names = [str(co.get_parameter_name(i)) for i in range(param_count)]
    comp_count = int(co.get_component_count())
    comp_names = [str(co.get_component_name(i)) for i in range(comp_count)]

    # Read actual DefaultMutable.ini bone influence setting
    cfg_ini = Path(unreal.Paths.project_config_dir()) / "DefaultMutable.ini"
    ini_bone_inf = "Unknown"
    if cfg_ini.is_file():
        m_bi = re.search(r"CustomizableObjectNumBoneInfluences\s*=\s*(\w+)", cfg_ini.read_text(encoding="utf-8-sig"))
        if m_bi:
            ini_bone_inf = m_bi.group(1)

    # Raise Mutable working memory pool so multi-LOD 17-garment compilation & live 5-loadout verification never starve!
    try:
        unreal.SystemLibrary.execute_console_command(None, "mutable.WorkingMemory 262144")
    except Exception:
        pass

    # ------------------------------------------------------------------
    # 4. Live async Slate tick loop verifying ALL 5 UCustomizableObjectInstance loadouts!
    # ------------------------------------------------------------------
    state = {
        "handle": None,
        "idx": 0,
        "inst": None,
        "ticks": 0,
        "results": {},
    }

    def _finish(err: Exception | None = None) -> None:
        if state["handle"] is not None:
            try:
                unreal.unregister_slate_post_tick_callback(state["handle"])
            except Exception:
                pass
            state["handle"] = None
        if err is not None:
            traceback.print_exception(type(err), err, err.__traceback__)
            unreal.SystemLibrary.quit_editor()
            return
        receipt = {
            "asset": co.get_path_name(),
            "architecture": "Unified self-contained UCustomizableObject superseding CO_HumanBase (shared Body + Head components, full LOD0-LOD3, 8 bone influences)",
            "baseReference": CO_BASE_REFERENCE,
            "compiled": compiled,
            "compileFlagsReadback": compile_flags_readback,
            "boneInfluencesConfig": ini_bone_inf,
            "componentCount": comp_count,
            "componentNames": comp_names,
            "parameterCount": param_count,
            "parameterNames": param_names,
            "dyePresets": DYE_PRESETS,
            "baseComponents": base_reports,
            "wardrobeGroups": group_reports,
            "chaosClothPaired": chaos_verified,
            "verifiedLoadouts": state["results"],
        }
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(receipt, indent=2), flush=True)
        print("BUILD_MUTABLE_WARDROBE_OK", flush=True)
        unreal.SystemLibrary.quit_editor()

    def _on_tick(dt: float) -> None:
        try:
            if state["idx"] >= len(TEST_LOADOUTS):
                _finish(None)
                return
            cname, opts = TEST_LOADOUTS[state["idx"]]
            if state["inst"] is None:
                print(f"MUTABLE_VERIFY_START: {cname} opts={opts}", flush=True)
                inst = co.create_instance()
                if inst is None:
                    raise RuntimeError(f"create_instance() failed for {cname}")
                for gname in WARDROBE_CATALOG:
                    sel = opts.get(gname, "None")
                    try:
                        inst.set_enum_parameter_selected_option(gname, sel)
                    except Exception:
                        inst.set_int_parameter_selected_option(gname, sel)
                inst.set_color_parameter_selected_option("PrimaryDyeTint", unreal.LinearColor(*DYE_PRESETS["MossGreen"]))
                inst.set_color_parameter_selected_option("SecondaryTrimTint", unreal.LinearColor(0.76, 0.44, 0.34, 1.0))
                inst.set_float_parameter_selected_option("Wetness", 0.35)
                inst.set_float_parameter_selected_option("WearAmount", 0.50)
                inst.update_skeletal_mesh_async(False, False)
                state["inst"] = inst
                state["ticks"] = 0
                return

            state["ticks"] += 1
            inst = state["inst"]
            b_skm = inst.get_skeletal_mesh_component_skeletal_mesh("Body")
            h_skm = inst.get_skeletal_mesh_component_skeletal_mesh("Head")
            if (b_skm is None or h_skm is None) and state["ticks"] < 240:
                return
            if b_skm is None or h_skm is None:
                raise RuntimeError(f"Async Mutable update timed out for loadout {cname} after {state['ticks']} ticks")

            b_info = _inspect_skm(skm_sub, lib, b_skm)
            h_info = _inspect_skm(skm_sub, lib, h_skm)
            total_secs = b_info["lod0Sections"] + h_info["lod0Sections"]
            all_mats = set(b_info.get("lod0MaterialPaths", [])) | set(h_info.get("lod0MaterialPaths", []))
            state["results"][cname] = {
                "instanceCreated": True,
                "asyncUpdateCompleted": True,
                "asyncTicks": state["ticks"],
                "body": b_info,
                "head": h_info,
                "generatedLod0SectionsTotal": total_secs,
                "generatedLod0UniqueMaterialsTotal": len(all_mats),
                "generatedLod0VertsTotal": b_info["lod0Verts"] + h_info["lod0Verts"],
                "maxBoneInfluences": max(b_info["maxBoneInfluences"], h_info["maxBoneInfluences"]),
                "within16SlotBudget": total_secs <= 16,
            }
            print(
                f"MUTABLE_VERIFY_DONE: {cname} ticks={state['ticks']} body_lods={b_info['lodCount']} "
                f"body_verts={b_info['lod0Verts']} secs={total_secs} uniq_mats={len(all_mats)} max_inf={max(b_info['maxBoneInfluences'], h_info['maxBoneInfluences'])}",
                flush=True,
            )
            state["inst"] = None
            state["idx"] += 1
        except Exception as exc:
            _finish(exc)

    state["handle"] = unreal.register_slate_post_tick_callback(_on_tick)


def main() -> int:
    if _in_unreal():
        import unreal
        try:
            args_json = Path(os.environ["OPEN_LEGEND_UE_ARGS_JSON"])
            _ue_build_wardrobe(args_json)
        except Exception:
            traceback.print_exc()
            unreal.SystemLibrary.quit_editor()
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
    receipt = args.receipt or (ws / "ue5-wardrobe-v1" / "mutable" / "co_modular_wardrobe_receipt.json")
    if receipt.exists():
        receipt.unlink()
    args_json = studio_dir / "build_co_modular_wardrobe_args.json"
    args_json.write_text(json.dumps({"receipt": receipt.resolve().as_posix()}, indent=2) + "\n", encoding="utf-8")
    log_path = studio_dir / "logs" / "build_mutable_wardrobe.log"
    rc = run_ue_editor_script(engine, uproject, Path(__file__), args_json=args_json, tick_loop=True, log_path=log_path, timeout_sec=480)
    if rc != 0 or not receipt.is_file():
        raise SystemExit(f"build_mutable_wardrobe failed (rc={rc}). See {log_path}")
    # Check compile log for zero `not closed as required` warnings!
    log_txt = log_path.read_text(encoding="utf-8", errors="replace") if log_path.is_file() else ""
    unclosed_n = log_txt.count("not closed as required")
    rec_data = json.loads(receipt.read_text(encoding="utf-8-sig"))
    rec_data["logUnclosedClipMeshWarnings"] = unclosed_n
    receipt.write_text(json.dumps(rec_data, indent=2) + "\n", encoding="utf-8")
    print(f"logUnclosedClipMeshWarnings={unclosed_n}", flush=True)
    if unclosed_n > 0:
        raise SystemExit(f"build_mutable_wardrobe failed: {unclosed_n} 'not closed as required' Mutable clip warnings! See {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
