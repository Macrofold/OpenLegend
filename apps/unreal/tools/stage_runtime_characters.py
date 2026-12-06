#!/usr/bin/env python3
"""Stage and sanitize UE 5.8 Mutable character & modular wardrobe assets for Game packaging.

Encoded learnings & invariants:
  - Copies ONLY runtime asset subtrees from the external studio project (`Characters/Materials`,
    `Characters/HumanMale/{LOD0,Materials,Textures,Groom,Anims/Locomotion,Mutable}`, and
    `Wardrobe/{Wayfarer,Archer,FullPlate}`) — strictly excluding editor-only/LookDev/MetaHuman
    donor and reference folders.
  - Eliminates 100% of `/MetaHumanCharacter/` and `/ACLPlugin/` references inside an isolated
    offline staging project (never mutating the source `studio_project` and never enabling
    editor-only plugins on the packaged Game target):
      1. Switches `AS_HumanMale_Head_{Idle,Walk,Run}` bone/curve compression from `/ACLPlugin/`
         to `/Engine/Animation/DefaultAnim*CompressionSettings`.
      2. Strips `/MetaHumanCharacter/` compatible skeletons, PhysicsAsset preview meshes, and
         `SK_HumanMale_Body_LOD0` editor-plugin PostProcessAnimBP (keeping Body and Head on
         synchronized locomotion rigs so the 92-edge collar stays watertight).
      3. Replaces `/MetaHumanCharacter/` head non-skin materials (teeth/occlusion/lacrimal/lash cards)
         and Groom strand/card materials with self-contained `/Game/Characters/Materials/` shaders.
      4. Duplicates referenced Groom card meshes/textures and binding source meshes into
         `/Game/Characters/HumanMale/Groom/RuntimeCards/`, strips any plugin refs from those copies,
         and repoints `GA_HumanMale_*` and `GB_HumanMale_*`.
      5. Repoints teeth material pins inside `CO_HumanBase` and `CO_ModularWardrobe`, then
         recompiles both `UCustomizableObject` assets synchronously.
      6. Enforces a hard AssetRegistry gate asserting ZERO `/MetaHumanCharacter/`, `/MetaHuman/`,
         or `/ACLPlugin/` hard/soft dependencies remain under `/Game/Characters` or `/Game/Wardrobe`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RUNTIME_SUBDIRS = (
    "Characters/Materials",
    "Characters/HumanMale/LOD0",
    "Characters/HumanMale/Materials",
    "Characters/HumanMale/Textures",
    "Characters/HumanMale/Groom",
    "Characters/HumanMale/Anims/Locomotion",
    "Characters/HumanMale/Mutable",
    "Wardrobe/Wayfarer",
    "Wardrobe/Archer",
    "Wardrobe/FullPlate",
)

FORBIDDEN_PREFIXES = (
    "/MetaHumanCharacter/",
    "/MetaHuman/",
    "/ACLPlugin/",
)


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def copy_runtime_subtrees(studio_content: Path, target_content: Path) -> int:
    copied = 0
    for rel in RUNTIME_SUBDIRS:
        src = studio_content / rel
        if not src.is_dir():
            raise FileNotFoundError(f"Missing required UE 5.8 runtime content folder: {src}")
        dst = target_content / rel
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        copied += sum(1 for p in dst.rglob("*") if p.is_file())
    # Remove stale studio ChaosCloth assets before Unreal boots so the sanitizer builds clean packages
    # from scratch without hitting UE's "cannot save partially loaded package" check.
    for stale_ca in (
        "Wardrobe/Wayfarer/CA_g05_HoodedCloak.uasset",
        "Wardrobe/Archer/CA_a01_HoodedCowl.uasset",
        "Wardrobe/FullPlate/CA_p01_MailSkirt.uasset",
    ):
        p = target_content / stale_ca
        if p.is_file():
            p.unlink()
    return copied


def _ue_sanitize(receipt_path: Path) -> None:
    import unreal

    mel = unreal.MaterialEditingLibrary
    eal = unreal.EditorAssetLibrary
    atools = unreal.AssetToolsHelpers.get_asset_tools()
    lib = getattr(unreal, "OpenLegendAssetBuilderLibrary", None)
    if lib is None:
        raise RuntimeError("OpenLegendAssetBuilderLibrary is required for offline Mutable sanitization.")

    def _save(obj) -> None:
        if obj is not None:
            try:
                if not eal.save_loaded_asset(obj, False):
                    lib.save_asset_object(obj)
            except Exception:
                lib.save_asset_object(obj)

    def _ensure_dir(pkg_dir: str) -> None:
        if not eal.does_directory_exist(pkg_dir):
            eal.make_directory(pkg_dir)

    def _create_material(pkg_dir: str, name: str):
        _ensure_dir(pkg_dir)
        full = f"{pkg_dir}/{name}"
        if eal.does_asset_exist(full):
            mat = unreal.load_asset(full)
            mel.delete_all_material_expressions(mat)
            return mat
        return atools.create_asset(name, pkg_dir, unreal.Material, unreal.MaterialFactoryNew())

    def _create_mi(pkg_dir: str, name: str, parent):
        _ensure_dir(pkg_dir)
        full = f"{pkg_dir}/{name}"
        if eal.does_asset_exist(full):
            mi = unreal.load_asset(full)
        else:
            mi = atools.create_asset(
                name, pkg_dir, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()
            )
        mel.set_material_instance_parent(mi, parent)
        return mi

    # ------------------------------------------------------------------
    # 1. Strip /ACLPlugin/ compression settings from ALL AnimSequences in /Game/Characters & /Game/Wardrobe
    # ------------------------------------------------------------------
    ar = unreal.AssetRegistryHelpers.get_asset_registry()
    ar.search_all_assets(True)
    def_bone_comp = unreal.load_asset("/Engine/Animation/DefaultAnimBoneCompressionSettings")
    def_curve_comp = unreal.load_asset("/Engine/Animation/DefaultAnimCurveCompressionSettings")
    for root_dir in ("/Game/Characters", "/Game/Wardrobe"):
        for ad in ar.get_assets_by_path(root_dir, recursive=True):
            if str(ad.asset_class_path.asset_name) != "AnimSequence":
                continue
            anim = unreal.load_asset(str(ad.package_name))
            if anim is None:
                continue
            bc = anim.get_editor_property("bone_compression_settings")
            cc = anim.get_editor_property("curve_compression_settings")
            changed = False
            if bc is not None and str(bc.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                anim.set_editor_property("bone_compression_settings", def_bone_comp)
                changed = True
            if cc is not None and str(cc.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                anim.set_editor_property("curve_compression_settings", def_curve_comp)
                changed = True
            if changed:
                _save(anim)

    # ------------------------------------------------------------------
    # 2. Strip /MetaHumanCharacter/ refs on Skeletons, PhysicsAssets, Body SKM
    # ------------------------------------------------------------------
    body_skm = unreal.load_asset("/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0")
    head_skm = unreal.load_asset("/Game/Characters/HumanMale/LOD0/SK_HumanMale_Head_LOD0")
    body_skel = unreal.load_asset("/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton")
    head_skel = unreal.load_asset("/Game/Characters/HumanMale/LOD0/SK_HumanMale_Head_LOD0_Skeleton")

    for skel in (body_skel, head_skel):
        if skel is None:
            continue
        compat = list(skel.get_editor_property("compatible_skeletons"))
        cleaned = [s for s in compat if s is not None and not str(s.get_path_name()).startswith(FORBIDDEN_PREFIXES)]
        skel.set_editor_property("compatible_skeletons", cleaned)
        _save(skel)

    def _obj_ref_text(obj) -> str:
        if obj is None:
            return "None"
        return f"{obj.get_class().get_path_name()}'{obj.get_path_name()}'"

    def _set_prop(obj, py_name: str, cpp_name: str, val) -> None:
        try:
            obj.set_editor_property(py_name, val)
        except Exception:
            lib.set_property_from_text(obj, cpp_name, _obj_ref_text(val) if not isinstance(val, str) else val)

    for phat_path in (
        "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_PhysicsAsset",
        "/Game/Wardrobe/FullPlate/PHYS_FullPlate_RBAN",
    ):
        phat = unreal.load_asset(phat_path)
        if phat is not None and body_skm is not None:
            _set_prop(phat, "preview_skeletal_mesh", "PreviewSkeletalMesh", body_skm)
            _save(phat)

    if body_skm is not None:
        _set_prop(body_skm, "post_process_anim_blueprint", "PostProcessAnimBlueprint", None)
        _save(body_skm)

    # ------------------------------------------------------------------
    # 3. Create self-contained /Game/Characters/Materials/ runtime shaders
    # ------------------------------------------------------------------
    mat_dir = "/Game/Characters/Materials"
    hm_mat_dir = "/Game/Characters/HumanMale/Materials"

    # 3a. Teeth material (ivory PBR)
    mm_teeth = _create_material(mat_dir, "MM_CharacterTeeth")
    mm_teeth.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    c_teeth = mel.create_material_expression(mm_teeth, unreal.MaterialExpressionVectorParameter, -300, -100)
    c_teeth.set_editor_property("parameter_name", "BaseColor")
    c_teeth.set_editor_property("default_value", unreal.LinearColor(0.74, 0.70, 0.61, 1.0))
    r_teeth = mel.create_material_expression(mm_teeth, unreal.MaterialExpressionScalarParameter, -300, 120)
    r_teeth.set_editor_property("parameter_name", "Roughness")
    r_teeth.set_editor_property("default_value", 0.24)
    mel.connect_material_property(c_teeth, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r_teeth, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.set_material_usage(mm_teeth, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.set_material_usage(mm_teeth, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    mel.recompile_material(mm_teeth)
    _save(mm_teeth)
    mi_teeth = _create_mi(hm_mat_dir, "MI_HumanMale_Teeth", mm_teeth)
    mel.update_material_instance(mi_teeth)
    _save(mi_teeth)

    # 3b. Invisible masked overlay material for unused Head slots (saliva/eye occlusion/shells)
    mm_clear = _create_material(mat_dir, "MM_CharacterClearOverlay")
    mm_clear.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    c_zero = mel.create_material_expression(mm_clear, unreal.MaterialExpressionConstant, -260, 0)
    c_zero.set_editor_property("r", 0.0)
    mel.connect_material_property(c_zero, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.set_material_usage(mm_clear, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.set_material_usage(mm_clear, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    mel.recompile_material(mm_clear)
    _save(mm_clear)

    # 3c. Dark masked eyelash card material (Economy fallback slot 6)
    mm_lash = _create_material(mat_dir, "MM_CharacterEyelashCards")
    mm_lash.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mm_lash.set_editor_property("two_sided", True)
    c_lash = mel.create_material_expression(mm_lash, unreal.MaterialExpressionVectorParameter, -300, -100)
    c_lash.set_editor_property("parameter_name", "HairColor")
    c_lash.set_editor_property("default_value", unreal.LinearColor(0.04, 0.03, 0.025, 1.0))
    r_lash = mel.create_material_expression(mm_lash, unreal.MaterialExpressionConstant, -300, 60)
    r_lash.set_editor_property("r", 0.55)
    o_lash = mel.create_material_expression(mm_lash, unreal.MaterialExpressionScalarParameter, -300, 160)
    o_lash.set_editor_property("parameter_name", "Opacity")
    o_lash.set_editor_property("default_value", 0.0)
    mel.connect_material_property(c_lash, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r_lash, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(o_lash, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.set_material_usage(mm_lash, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.set_material_usage(mm_lash, unreal.MaterialUsage.MATUSAGE_MORPH_TARGETS)
    mel.recompile_material(mm_lash)
    _save(mm_lash)
    mi_lash_cards = _create_mi(hm_mat_dir, "MI_HumanMale_EyelashCards", mm_lash)
    mel.update_material_instance(mi_lash_cards)
    _save(mi_lash_cards)

    # 3d. Load UE 5.8 runtime HairStrands plugin shaders (zero MetaHumanCharacter dependency) and
    # derive clean non-stippled runtime HairCards / EyebrowCards master materials with calibrated
    # OpacityMaskClipValue so FXAA Economy mode renders soft chestnut eyebrows & hair (zero 0.01 fringe stipple).
    mm_hair_strands = unreal.load_asset("/HairStrands/Materials/HairDefaultMaterial")
    mm_hair_cards_base = unreal.load_asset("/HairStrands/Materials/HairCardsDefaultMaterial")
    if mm_hair_strands is None or mm_hair_cards_base is None:
        raise RuntimeError(f"Missing UE 5.8 HairStrands runtime materials: strands={mm_hair_strands}, cards={mm_hair_cards_base}")

    def _make_clean_cards_master(name: str, clip_val: float):
        dest = f"{mat_dir}/{name}"
        if eal.does_asset_exist(dest):
            eal.delete_asset(dest)
        dup = eal.duplicate_asset("/HairStrands/Materials/HairCardsDefaultMaterial", dest)
        if dup is None:
            return mm_hair_cards_base
        dup.set_editor_property("opacity_mask_clip_value", float(clip_val))
        dup.set_editor_property("two_sided", True)
        mel.recompile_material(dup)
        _save(dup)
        return dup

    mm_hair_cards = _make_clean_cards_master("MM_CharacterHairCards", 0.14)
    mm_brow_cards = _make_clean_cards_master("MM_CharacterEyebrowCards", 0.14)

    # ------------------------------------------------------------------
    # 4. Replace /MetaHumanCharacter/ material slots on SK_HumanMale_Head_LOD0
    # ------------------------------------------------------------------
    if head_skm is not None:
        mats = list(head_skm.get_editor_property("materials"))
        for idx, slot in enumerate(mats):
            mi_cur = slot.get_editor_property("material_interface")
            cur_p = str(mi_cur.get_path_name()) if mi_cur else ""
            if cur_p.startswith(FORBIDDEN_PREFIXES):
                if idx == 1:
                    slot.set_editor_property("material_interface", mi_teeth)
                elif idx == 6:
                    slot.set_editor_property("material_interface", mi_lash_cards)
                else:
                    slot.set_editor_property("material_interface", mm_clear)
        head_skm.set_editor_property("materials", mats)
        _save(head_skm)

    # ------------------------------------------------------------------
    # 5. Duplicate referenced Groom card meshes/textures & binding source meshes into /Game/
    # ------------------------------------------------------------------
    cards_dir = "/Game/Characters/HumanMale/Groom/RuntimeCards"
    _ensure_dir(cards_dir)
    dup_cache: dict[str, object] = {}

    def _localize_asset(obj):
        if obj is None:
            return None
        path = str(obj.get_path_name())
        if not path.startswith(FORBIDDEN_PREFIXES):
            return obj
        if path in dup_cache:
            return dup_cache[path]
        base_name = obj.get_name()
        dest_pkg = f"{cards_dir}/{base_name}"
        if eal.does_asset_exist(dest_pkg):
            localized = unreal.load_asset(dest_pkg)
        else:
            localized = eal.duplicate_asset(path.split(".")[0], dest_pkg)
        if localized is None:
            raise RuntimeError(f"Failed localizing Groom dependency {path} -> {dest_pkg}")
        # Strip any forbidden material/skeleton refs inside duplicated helper meshes
        if isinstance(localized, unreal.StaticMesh):
            sm_mats = list(localized.get_editor_property("static_materials"))
            for sm_slot in sm_mats:
                m_cur = sm_slot.get_editor_property("material_interface")
                if m_cur and str(m_cur.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                    sm_slot.set_editor_property("material_interface", mm_hair_cards)
            localized.set_editor_property("static_materials", sm_mats)
            _save(localized)
        elif isinstance(localized, unreal.SkeletalMesh):
            sk_mats = list(localized.get_editor_property("materials"))
            for sk_slot in sk_mats:
                m_cur = sk_slot.get_editor_property("material_interface")
                if m_cur and str(m_cur.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                    sk_slot.set_editor_property("material_interface", mm_clear)
            localized.set_editor_property("materials", sk_mats)
            if head_skel is not None:
                cur_sk = localized.get_editor_property("skeleton")
                if cur_sk and str(cur_sk.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                    if hasattr(localized, "set_skeleton"):
                        localized.set_skeleton(head_skel)
                    else:
                        _set_prop(localized, "skeleton", "Skeleton", head_skel)
            _set_prop(localized, "post_process_anim_blueprint", "PostProcessAnimBlueprint", None)
            _set_prop(localized, "physics_asset", "PhysicsAsset", None)
            _save(localized)
        else:
            _save(localized)
        dup_cache[path] = localized
        return localized

    # Repoint Groom MaterialInstances onto UE 5.8 runtime HairDefaultMaterial / clean HairCards masters
    groom_mi_tints = {
        "MI_HumanMale_Eyebrows": (mm_hair_strands, (0.044, 0.027, 0.017, 1.0), 0.46),
        "MI_HumanMale_Eyelashes": (mm_hair_strands, (0.022, 0.014, 0.010, 1.0), 0.42),
        "MI_HumanMale_Hair": (mm_hair_strands, (0.046, 0.028, 0.017, 1.0), 0.44),
        "MI_HumanMale_Eyebrows_Cards": (mm_brow_cards, (0.048, 0.030, 0.019, 1.0), 0.50),
        "MI_HumanMale_Hair_Cards": (mm_hair_cards, (0.046, 0.028, 0.017, 1.0), 0.48),
        "MI_HumanMale_Hair_Helmet": (mm_hair_cards, (0.046, 0.028, 0.017, 1.0), 0.50),
    }
    loaded_groom_mis = {}
    for mi_name, (parent_mat, rgba, rough) in groom_mi_tints.items():
        mi_obj = unreal.load_asset(f"/Game/Characters/HumanMale/Groom/{mi_name}")
        if mi_obj is None:
            continue
        mel.set_material_instance_parent(mi_obj, parent_mat)
        mel.clear_all_material_instance_parameters(mi_obj)
        mel.set_material_instance_vector_parameter_value(mi_obj, "Color", unreal.LinearColor(*rgba))
        mel.set_material_instance_scalar_parameter_value(mi_obj, "Roughness", rough)
        mel.update_material_instance(mi_obj)
        _save(mi_obj)
        loaded_groom_mis[mi_name] = mi_obj

    ga_default_mats = {
        "GA_HumanMale_Eyebrows": (loaded_groom_mis.get("MI_HumanMale_Eyebrows", mm_hair_strands), loaded_groom_mis.get("MI_HumanMale_Eyebrows_Cards", mm_hair_cards)),
        "GA_HumanMale_Eyelashes": (loaded_groom_mis.get("MI_HumanMale_Eyelashes", mm_hair_strands), loaded_groom_mis.get("MI_HumanMale_Eyelashes", mm_hair_strands)),
        "GA_HumanMale_Hair": (loaded_groom_mis.get("MI_HumanMale_Hair", mm_hair_strands), loaded_groom_mis.get("MI_HumanMale_Hair_Cards", mm_hair_cards)),
        "GA_HumanMale_Hair_HatFlat": (loaded_groom_mis.get("MI_HumanMale_Hair", mm_hair_strands), loaded_groom_mis.get("MI_HumanMale_Hair_Cards", mm_hair_cards)),
    }

    for ga_name in ("GA_HumanMale_Eyebrows", "GA_HumanMale_Eyelashes", "GA_HumanMale_Hair", "GA_HumanMale_Hair_HatFlat"):
        ga = unreal.load_asset(f"/Game/Characters/HumanMale/Groom/{ga_name}")
        if ga is None:
            continue
        # Localize HairGroupsCards
        cards = list(ga.get_editor_property("hair_groups_cards"))
        for c in cards:
            mesh = c.get_editor_property("imported_mesh")
            if mesh is not None:
                c.set_editor_property("imported_mesh", _localize_asset(mesh))
            tex_struct = c.get_editor_property("textures")
            tex_list = list(tex_struct.get_editor_property("textures"))
            tex_struct.set_editor_property("textures", [_localize_asset(t) if t is not None else None for t in tex_list])
            c.set_editor_property("textures", tex_struct)
        ga.set_editor_property("hair_groups_cards", cards)

        # Localize HairGroupsMeshes (helmet LODs)
        meshes = list(ga.get_editor_property("hair_groups_meshes"))
        for m in meshes:
            mesh = m.get_editor_property("imported_mesh")
            if mesh is not None:
                m.set_editor_property("imported_mesh", _localize_asset(mesh))
            tex_struct = m.get_editor_property("textures")
            tex_list = list(tex_struct.get_editor_property("textures"))
            tex_struct.set_editor_property("textures", [_localize_asset(t) if t is not None else None for t in tex_list])
            m.set_editor_property("textures", tex_struct)
        ga.set_editor_property("hair_groups_meshes", meshes)

        # Assign dark-brown tinted runtime HairStrands/HairCards MaterialInstances directly on the GroomAsset
        strands_mi, cards_mi = ga_default_mats[ga_name]
        g_mats = list(ga.get_editor_property("hair_groups_materials"))
        for idx_gm, gm in enumerate(g_mats):
            gm.set_editor_property("material", strands_mi if idx_gm == 0 else cards_mi)
        ga.set_editor_property("hair_groups_materials", g_mats)

        # Ensure Eyebrows & Eyelashes strands have physically readable raster width in High Lumen mode
        # (raw 0.011cm eyebrow strands drop below pixel coverage at gameplay camera distances).
        if ga_name in ("GA_HumanMale_Eyebrows", "GA_HumanMale_Eyelashes"):
            rend_groups = list(ga.get_editor_property("hair_groups_rendering"))
            for rg in rend_groups:
                gs = rg.get_editor_property("geometry_settings")
                if ga_name == "GA_HumanMale_Eyebrows":
                    gs.set_editor_property("hair_width", 0.042)
                    gs.set_editor_property("hair_root_scale", 1.65)
                    gs.set_editor_property("hair_tip_scale", 0.72)
                else:
                    gs.set_editor_property("hair_width", 0.018)
                    gs.set_editor_property("hair_root_scale", 1.30)
                    gs.set_editor_property("hair_tip_scale", 0.45)
                rg.set_editor_property("geometry_settings", gs)
            ga.set_editor_property("hair_groups_rendering", rend_groups)
        _save(ga)

    # Localize GroomBindingAsset source meshes
    for gb_name in (
        "GB_HumanMale_Eyebrows",
        "GB_HumanMale_Eyelashes",
        "GB_HumanMale_Hair_S_Clean",
        "GB_HumanMale_Hair_HatFlat",
    ):
        gb = unreal.load_asset(f"/Game/Characters/HumanMale/Groom/{gb_name}")
        if gb is None:
            continue
        src_skm = gb.get_editor_property("source_skeletal_mesh")
        if src_skm is not None and str(src_skm.get_path_name()).startswith(FORBIDDEN_PREFIXES):
            gb.set_editor_property("source_skeletal_mesh", _localize_asset(src_skm))
        _save(gb)

    # ------------------------------------------------------------------
    # 5b. Generate lightweight runtime ABP_HumanMale_HeadSync (CopyPoseFromMesh)
    # ------------------------------------------------------------------
    if head_skel is not None:
        head_sync_abp = lib.create_head_copy_pose_anim_bp(
            "/Game/Characters/HumanMale/LOD0", "ABP_HumanMale_HeadSync", head_skel
        )
        if head_sync_abp is None:
            raise RuntimeError("Failed generating /Game/Characters/HumanMale/LOD0/ABP_HumanMale_HeadSync")
        print(f"[stage_runtime_characters] Built {head_sync_abp.get_path_name()}", flush=True)

    # ------------------------------------------------------------------
    # 5b2. Calibrate LOD ScreenSize thresholds so close/mid gameplay stays on crisp LOD0
    #      and build clean 6-capsule lower-body collision PHYS_ClothBodyCollision for ChaosCloth
    # ------------------------------------------------------------------
    for skm_lod in (body_skm, head_skm):
        if skm_lod is not None:
            lib.set_skeletal_mesh_lod_screen_sizes(skm_lod, [1.0, 0.24, 0.12, 0.05])

    cloth_phat = None
    if body_skm is not None:
        cloth_phat_path = "/Game/Characters/HumanMale/LOD0/PHYS_ClothBodyCollision"
        if eal.does_asset_exist(cloth_phat_path):
            cloth_phat = unreal.load_asset(cloth_phat_path)
        else:
            cloth_phat = eal.duplicate_asset(
                "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_PhysicsAsset",
                cloth_phat_path,
            )
        if cloth_phat is not None:
            # Bone-axis-aligned lower-body collision capsules (pelvis/spine_02/thighs/calves ONLY —
            # zero oversized shoulder/head ragdoll capsules!) so running legs sweep cloaks cleanly
            # behind the stride and the pelvis holds chainmail skirts outside the arming trousers.
            cloth_phat_res = lib.populate_wardrobe_physics_asset(
                cloth_phat,
                body_skm,
                [
                    unreal.Name("pelvis"),
                    unreal.Name("spine_02"),
                    unreal.Name("thigh_l"),
                    unreal.Name("thigh_r"),
                    unreal.Name("calf_l"),
                    unreal.Name("calf_r"),
                ],
                [12.0, 12.8, 11.4, 11.4, 8.6, 8.6],
                [14.0, 16.0, 0.0, 0.0, 0.0, 0.0],
            )
            print(f"[stage_runtime_characters] Built {cloth_phat.get_path_name()} ({cloth_phat_res})", flush=True)

    # Ensure MM_Cloth renders two-sided so single-sided ChaosCloth capes show clean dark wool inside & outside!
    mm_cloth_rt = unreal.load_asset("/Game/Characters/Materials/MM_Cloth")
    if mm_cloth_rt is not None:
        mm_cloth_rt.set_editor_property("two_sided", True)
        mel.recompile_material(mm_cloth_rt)
        _save(mm_cloth_rt)

    # Calibrate Full Plate steel & chainmail reflectance for live woodland sky & firelight
    mi_mail = unreal.load_asset("/Game/Wardrobe/FullPlate/Materials/MI_p01_Chainmail")
    if mi_mail is not None:
        mel.set_material_instance_vector_parameter_value(mi_mail, "MetalTint", unreal.LinearColor(0.94, 0.96, 1.0, 1.0))
        mel.update_material_instance(mi_mail)
        _save(mi_mail)
    for steel_name in ("MI_p01_TorsoSteel", "MI_p01_LegsSteel", "MI_p01_SabatonsSteel", "MI_p01_GauntletsSteel", "MI_p01_HelmSteel"):
        mi_st = unreal.load_asset(f"/Game/Wardrobe/FullPlate/Materials/{steel_name}")
        if mi_st is not None:
            mel.set_material_instance_scalar_parameter_value(mi_st, "MetallicScale", 1.00)
            mel.set_material_instance_scalar_parameter_value(mi_st, "RoughnessScale", 0.92)
            mel.set_material_instance_scalar_parameter_value(mi_st, "ScratchAmount", 0.25)
            mel.update_material_instance(mi_st)
            _save(mi_st)

    # ------------------------------------------------------------------
    # 5c. Rebuild staged UChaosClothAssets with true 3D-scale 2D rest patterns & bounded solver properties
    # ------------------------------------------------------------------
    chaos_rebuild_specs = (
        (
            "/Game/Wardrobe/Wayfarer",
            "CA_g05_HoodedCloak",
            "/Game/Wardrobe/Wayfarer/SK_g05_CloakSim",
            "/Game/Wardrobe/Wayfarer/SK_g05_CloakRender",
            "/Game/Wardrobe/Wayfarer/Materials/MI_g05_CloakWool",
            "spine_05",
            48.0,
            0.040,
            cloth_phat,
        ),
        (
            "/Game/Wardrobe/Archer",
            "CA_a01_HoodedCowl",
            "/Game/Wardrobe/Archer/SK_a01_CowlSim",
            "/Game/Wardrobe/Archer/SK_a01_HoodedCowl",
            "/Game/Wardrobe/Archer/Materials/MI_a01_CowlCloth",
            "neck_01",
            4.5,
            0.055,
            None,
        ),
        (
            "/Game/Wardrobe/FullPlate",
            "CA_p01_MailSkirt",
            "/Game/Wardrobe/FullPlate/SK_p01_MailSkirtSim",
            "/Game/Wardrobe/FullPlate/SK_p01_MailSkirtRender",
            "/Game/Wardrobe/FullPlate/Materials/MI_p01_Chainmail",
            "pelvis",
            2.5,
            0.080,
            None,
        ),
    )
    rebuilt_cloth = []
    for pkg_dir, ca_name, sim_p, ren_p, mat_p, ref_bone, max_dist_cm, air_damp, ca_phat in chaos_rebuild_specs:
        sim_skm = unreal.load_asset(sim_p)
        ren_skm = unreal.load_asset(ren_p)
        ren_mat = unreal.load_asset(mat_p)
        if sim_skm is None or ren_skm is None:
            raise RuntimeError(f"Missing ChaosCloth source meshes for {ca_name}: sim={sim_p}, ren={ren_p}")
        ca_obj = lib.build_chaos_cloth_asset_from_skeletal_meshes(
            pkg_dir, ca_name, sim_skm, ren_skm, ca_phat, ren_mat, unreal.Name(ref_bone), float(max_dist_cm), float(air_damp)
        )
        if ca_obj is None:
            raise RuntimeError(f"Failed rebuilding ChaosClothAsset {pkg_dir}/{ca_name}")
        rebuilt_cloth.append(ca_obj.get_path_name())
        print(f"[stage_runtime_characters] Rebuilt ChaosCloth {ca_obj.get_path_name()} (maxDist={max_dist_cm}cm, phat={ca_phat is not None})", flush=True)

    # ------------------------------------------------------------------
    # 6. Repoint forbidden materials & clip-tag fixes inside CO_HumanBase & CO_ModularWardrobe and recompile!
    # ------------------------------------------------------------------
    teeth_ref_str = f"{mi_teeth.get_class().get_path_name()}'{mi_teeth.get_path_name()}'"
    lash_ref_str = f"{mi_lash_cards.get_class().get_path_name()}'{mi_lash_cards.get_path_name()}'"
    clear_ref_str = f"{mm_clear.get_class().get_path_name()}'{mm_clear.get_path_name()}'"
    compiled_cos = {}
    for co_path in (
        "/Game/Characters/HumanMale/Mutable/CO_HumanBase",
        "/Game/Characters/HumanMale/Mutable/CO_ModularWardrobe",
    ):
        co = unreal.load_asset(co_path)
        if co is None:
            continue
        repointed_nodes = 0
        for nd in list(lib.get_mutable_nodes(co)):
            nd_cls = nd.get_class().get_name()
            for raw in lib.get_object_properties(nd):
                parts = str(raw).split("|", 2)
                if len(parts) == 3 and any(fp in parts[2] for fp in FORBIDDEN_PREFIXES):
                    if parts[0] in ("Material", "ReferenceMaterial"):
                        lower_val = parts[2].lower()
                        if "teeth" in lower_val:
                            target_ref = teeth_ref_str
                        elif "eyelash" in lower_val or "lash" in lower_val:
                            target_ref = lash_ref_str
                        else:
                            target_ref = clear_ref_str
                        lib.set_property_from_text(nd, parts[0], target_ref)
                        lib.reconstruct_mutable_node(nd)
                        repointed_nodes += 1
                        print(f"[stage_runtime_characters] Repointed {co_path} node {nd.get_name()}.{parts[0]} -> {target_ref}", flush=True)
                # Ensure p01_TorsoPlate's ClipWithMesh clips arming_doublet inside the cuirass/gorget/pauldrons
                # so doublet chainmail collar never pokes through the steel gorget when arms drop into Idle/Run!
                if (
                    nd_cls == "CustomizableObjectNodeModifierClipWithMesh"
                    and len(parts) == 3
                    and parts[0] == "RequiredTags"
                    and "forearm_bracer" in parts[2]
                    and "arming_doublet" not in parts[2]
                ):
                    lib.set_property_from_text(
                        nd,
                        "RequiredTags",
                        '("body_skin","head_skin","garment_underlayer","forearm_bracer","arming_doublet")',
                    )
                    lib.reconstruct_mutable_node(nd)
                    print(f"[stage_runtime_characters] Added arming_doublet clip tag on {co_path} {nd.get_name()}", flush=True)
        _save(co)
        ok = bool(lib.compile_mutable_object_sync(co, False))
        _save(co)
        compiled_cos[co_path] = {"repointedNodes": repointed_nodes, "compiled": ok}
        if not ok:
            raise RuntimeError(f"Failed recompiling sanitized CustomizableObject: {co_path}")

    # ------------------------------------------------------------------
    # 7. HARD AssetRegistry Dependency Audit Gate (ZERO editor-only plugin leaks!)
    # ------------------------------------------------------------------
    ar.scan_paths_synchronous(["/Game/Characters", "/Game/Wardrobe"], force_rescan=True)
    opts = unreal.AssetRegistryDependencyOptions(
        include_soft_package_references=True,
        include_hard_package_references=True,
        include_searchable_names=False,
        include_soft_management_references=False,
        include_hard_management_references=False,
    )
    leaks: dict[str, list[str]] = {}
    audited_count = 0
    for root_dir in ("/Game/Characters", "/Game/Wardrobe"):
        for ad in ar.get_assets_by_path(root_dir, recursive=True):
            pkg = str(ad.package_name)
            audited_count += 1
            for dep in ar.get_dependencies(pkg, opts) or []:
                ds = str(dep)
                if ds.startswith(FORBIDDEN_PREFIXES):
                    leaks.setdefault(ds, []).append(pkg)

    receipt = {
        "auditedAssetCount": audited_count,
        "localizedAssetCount": len(dup_cache),
        "compiledCustomizableObjects": compiled_cos,
        "forbiddenDependencyLeaks": leaks,
        "clean": len(leaks) == 0,
    }
    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2), flush=True)
    if leaks:
        raise RuntimeError(f"Sanitization gate FAILED: {len(leaks)} forbidden plugin dependencies remain!")
    print("STAGE_RUNTIME_CHARACTERS_OK", flush=True)


def stage_and_sanitize(
    *,
    engine_editor_cmd: Path,
    studio_content: Path,
    target_content: Path,
    art_tools_plugin: Path,
    work_dir: Path,
    log_path: Path,
    env: dict[str, str],
) -> dict:
    copied = copy_runtime_subtrees(studio_content, target_content)
    sanitizer_dir = work_dir / "char-sanitizer"
    if sanitizer_dir.exists():
        shutil.rmtree(sanitizer_dir)
    sanitizer_dir.mkdir(parents=True)

    def _unlink_dir_link(link_path: Path) -> None:
        if not link_path.exists() and not link_path.is_symlink():
            return
        if sys.platform == "win32":
            # os.rmdir removes a Windows NTFS directory junction without touching its target contents.
            os.rmdir(link_path)
        else:
            link_path.unlink()

    try:
        # Link target Content into sanitizer project (directory junction on Windows, symlink on POSIX)
        san_content = sanitizer_dir / "Content"
        if sys.platform == "win32":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(san_content), str(target_content)], check=True)
        else:
            os.symlink(target_content, san_content, target_is_directory=True)

        # Copy DefaultMutable.ini so 8-bone influences are preserved during Mutable recompilation
        (sanitizer_dir / "Config").mkdir()
        (sanitizer_dir / "Config" / "DefaultMutable.ini").write_text(
            "[/Script/CustomizableObject.CustomizableObjectSettings]\n"
            "CustomizableObjectNumBoneInfluences=Eight\n",
            encoding="utf-8",
        )

        # Link prebuilt OpenLegendArtTools plugin ONLY into the temporary offline sanitizer project
        san_plugins = sanitizer_dir / "Plugins"
        san_plugins.mkdir()
        san_art_tools = san_plugins / "OpenLegendArtTools"
        if sys.platform == "win32":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(san_art_tools), str(art_tools_plugin)], check=True)
        else:
            os.symlink(art_tools_plugin, san_art_tools, target_is_directory=True)

        uproj = sanitizer_dir / "SanitizeRuntimeCharacters.uproject"
        uproj.write_text(
            json.dumps(
                {
                    "FileVersion": 3,
                    "Plugins": [
                        {"Name": name, "Enabled": True}
                        for name in (
                            "PythonScriptPlugin",
                            "EditorScriptingUtilities",
                            "Mutable",
                            "MutableClothing",
                            "HairStrands",
                            "HairStrandsMutable",
                            "ChaosCloth",
                            "ChaosClothAsset",
                            "ChaosClothAssetEditor",
                            "RigLogic",
                            "IKRig",
                            "ControlRig",
                            "MetaHumanCharacter",
                            "ACLPlugin",
                            "OpenLegendArtTools",
                        )
                    ],
                },
                indent=2,
            ),
            encoding="utf-8",
        )

        receipt_path = work_dir / "runtime_character_stage_receipt.json"
        driver = sanitizer_dir / "run_sanitize.py"
        driver.write_text(
            f"import sys\n"
            f"from pathlib import Path\n"
            f"sys.path.insert(0, {str(Path(__file__).resolve().parent)!r})\n"
            f"from stage_runtime_characters import _ue_sanitize\n"
            f"_ue_sanitize(Path({str(receipt_path)!r}))\n",
            encoding="utf-8",
        )

        cmd = [
            str(engine_editor_cmd),
            str(uproj),
            "-run=pythonscript",
            f"-Script={driver}",
            "-unattended",
            "-nullrhi",
            "-nosplash",
            "-nop4",
            "-nosound",
            "-stdout",
            "-FullStdOutLogOutput",
        ]
        with log_path.open("wb") as out:
            proc = subprocess.run(cmd, env=env, stdout=out, stderr=subprocess.STDOUT, timeout=600)
        if proc.returncode != 0 or not receipt_path.is_file():
            raise RuntimeError(f"Runtime character sanitization failed (rc={proc.returncode}). See {log_path}")
        data = json.loads(receipt_path.read_text(encoding="utf-8"))
        if not data.get("clean"):
            raise RuntimeError(f"Forbidden editor-plugin dependencies remain: {data.get('forbiddenDependencyLeaks')}")
        data["copiedFiles"] = copied
        return data
    finally:
        for link_p in (sanitizer_dir / "Plugins" / "OpenLegendArtTools", sanitizer_dir / "Content"):
            try:
                _unlink_dir_link(link_p)
            except OSError:
                pass
        shutil.rmtree(sanitizer_dir, ignore_errors=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--editor", required=True, type=Path, help="Path to UnrealEditor-Cmd.exe / UnrealEditor")
    parser.add_argument("--studio-content", required=True, type=Path, help="studio_project/Content directory")
    parser.add_argument("--target-content", required=True, type=Path, help="Target staged project Content directory")
    parser.add_argument("--art-tools", required=True, type=Path, help="Path to apps/unreal/Plugins/OpenLegendArtTools")
    parser.add_argument("--work-dir", required=True, type=Path, help="Temporary staging directory outside Git")
    parser.add_argument("--log", required=True, type=Path, help="Log file path")
    args = parser.parse_args()
    stage_and_sanitize(
        engine_editor_cmd=args.editor.resolve(),
        studio_content=args.studio_content.resolve(),
        target_content=args.target_content.resolve(),
        art_tools_plugin=args.art_tools.resolve(),
        work_dir=args.work_dir.resolve(),
        log_path=args.log.resolve(),
        env=dict(os.environ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
