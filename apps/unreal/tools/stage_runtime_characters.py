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
    mel.recompile_material(mm_lash)
    _save(mm_lash)
    mi_lash_cards = _create_mi(hm_mat_dir, "MI_HumanMale_EyelashCards", mm_lash)
    mel.update_material_instance(mi_lash_cards)
    _save(mi_lash_cards)

    # 3d. Self-contained UE 5.8 Hair Strands master material (native MSM_Hair, zero MetaHuman deps)
    mm_hair_strands = _create_material(mat_dir, "MM_RuntimeHairStrands")
    mm_hair_strands.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_HAIR)
    c_hair = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionVectorParameter, -420, -140)
    c_hair.set_editor_property("parameter_name", "HairColor")
    c_hair.set_editor_property("default_value", unreal.LinearColor(0.065, 0.042, 0.028, 1.0))
    c_root = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionVectorParameter, -420, 40)
    c_root.set_editor_property("parameter_name", "RootColor")
    c_root.set_editor_property("default_value", unreal.LinearColor(0.032, 0.020, 0.014, 1.0))
    r_hair = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionScalarParameter, -420, 220)
    r_hair.set_editor_property("parameter_name", "Roughness")
    r_hair.set_editor_property("default_value", 0.42)
    s_hair = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionScalarParameter, -420, 320)
    s_hair.set_editor_property("parameter_name", "Scatter")
    s_hair.set_editor_property("default_value", 0.22)
    try:
        attr_node = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionHairAttributes, -680, -40)
        lerp_node = mel.create_material_expression(mm_hair_strands, unreal.MaterialExpressionLinearInterpolate, -180, -80)
        mel.connect_material_expressions(c_root, "", lerp_node, "A")
        mel.connect_material_expressions(c_hair, "", lerp_node, "B")
        mel.connect_material_expressions(attr_node, "HairUV", lerp_node, "Alpha")
        mel.connect_material_property(lerp_node, "", unreal.MaterialProperty.MP_BASE_COLOR)
    except Exception:
        mel.connect_material_property(c_hair, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r_hair, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_property(s_hair, "", unreal.MaterialProperty.MP_SPECULAR)
    mel.set_material_usage(mm_hair_strands, unreal.MaterialUsage.MATUSAGE_HAIR_STRANDS)
    mel.recompile_material(mm_hair_strands)
    _save(mm_hair_strands)

    # 3e. Self-contained UE 5.8 Hair Cards master material (masked two-sided for Economy fallback)
    mm_hair_cards = _create_material(mat_dir, "MM_RuntimeHairCards")
    mm_hair_cards.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
    mm_hair_cards.set_editor_property("two_sided", True)
    mm_hair_cards.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    mm_hair_cards.set_editor_property("opacity_mask_clip_value", 0.25)
    c_card = mel.create_material_expression(mm_hair_cards, unreal.MaterialExpressionVectorParameter, -460, -160)
    c_card.set_editor_property("parameter_name", "HairColor")
    c_card.set_editor_property("default_value", unreal.LinearColor(0.065, 0.042, 0.028, 1.0))
    r_card = mel.create_material_expression(mm_hair_cards, unreal.MaterialExpressionScalarParameter, -460, 40)
    r_card.set_editor_property("parameter_name", "Roughness")
    r_card.set_editor_property("default_value", 0.48)
    tex_card = mel.create_material_expression(mm_hair_cards, unreal.MaterialExpressionTextureSampleParameter2D, -460, 180)
    tex_card.set_editor_property("parameter_name", "CoverageTexture")
    use_alpha_param = mel.create_material_expression(mm_hair_cards, unreal.MaterialExpressionScalarParameter, -460, 380)
    use_alpha_param.set_editor_property("parameter_name", "UseAlphaChannel")
    use_alpha_param.set_editor_property("default_value", 0.0)
    cov_lerp = mel.create_material_expression(mm_hair_cards, unreal.MaterialExpressionLinearInterpolate, -200, 220)
    white_tex = unreal.load_asset("/Engine/EngineResources/WhiteSquareTexture")
    if white_tex is not None:
        tex_card.set_editor_property("texture", white_tex)
    mel.connect_material_property(c_card, "", unreal.MaterialProperty.MP_BASE_COLOR)
    mel.connect_material_property(r_card, "", unreal.MaterialProperty.MP_ROUGHNESS)
    mel.connect_material_expressions(tex_card, "R", cov_lerp, "A")
    mel.connect_material_expressions(tex_card, "A", cov_lerp, "B")
    mel.connect_material_expressions(use_alpha_param, "", cov_lerp, "Alpha")
    mel.connect_material_property(cov_lerp, "", unreal.MaterialProperty.MP_OPACITY_MASK)
    mel.set_material_usage(mm_hair_cards, unreal.MaterialUsage.MATUSAGE_HAIR_STRANDS)
    mel.set_material_usage(mm_hair_cards, unreal.MaterialUsage.MATUSAGE_SKELETAL_MESH)
    mel.recompile_material(mm_hair_cards)
    _save(mm_hair_cards)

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

    # Repoint Groom MaterialInstances first so GA_* references clean /Game/ materials
    groom_mi_tints = {
        "MI_HumanMale_Eyebrows": (mm_hair_strands, (0.045, 0.030, 0.020, 1.0)),
        "MI_HumanMale_Eyelashes": (mm_hair_strands, (0.028, 0.020, 0.015, 1.0)),
        "MI_HumanMale_Hair": (mm_hair_strands, (0.062, 0.040, 0.026, 1.0)),
        "MI_HumanMale_Eyebrows_Cards": (mm_hair_cards, (0.045, 0.030, 0.020, 1.0)),
        "MI_HumanMale_Hair_Cards": (mm_hair_cards, (0.062, 0.040, 0.026, 1.0)),
        "MI_HumanMale_Hair_Helmet": (mm_hair_cards, (0.062, 0.040, 0.026, 1.0)),
    }
    for mi_name, (parent_mat, rgba) in groom_mi_tints.items():
        mi_obj = unreal.load_asset(f"/Game/Characters/HumanMale/Groom/{mi_name}")
        if mi_obj is None:
            continue
        mel.set_material_instance_parent(mi_obj, parent_mat)
        mel.clear_all_material_instance_parameters(mi_obj)
        mel.set_material_instance_vector_parameter_value(mi_obj, "HairColor", unreal.LinearColor(*rgba))
        mel.update_material_instance(mi_obj)
        _save(mi_obj)

    localized_card_cov: dict[str, object] = {}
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
            new_tex = [_localize_asset(t) if t is not None else None for t in tex_list]
            for nt_idx, nt in enumerate(new_tex):
                if nt is not None:
                    print(f"[stage_runtime_characters] {ga_name} card_tex[{nt_idx}] = {nt.get_name()}", flush=True)
                    nm = nt.get_name()
                    if "Coverage" in nm or "Opacity" in nm or "CardsAtlas_Attribute" in nm:
                        if ga_name not in localized_card_cov or "Coverage" in nm:
                            localized_card_cov[ga_name] = nt
            tex_struct.set_editor_property("textures", new_tex)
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

        # Ensure hair_groups_materials has no forbidden materials
        g_mats = list(ga.get_editor_property("hair_groups_materials"))
        for gm in g_mats:
            mat_cur = gm.get_editor_property("material")
            if mat_cur is not None and str(mat_cur.get_path_name()).startswith(FORBIDDEN_PREFIXES):
                gm.set_editor_property("material", mm_hair_strands)
        ga.set_editor_property("hair_groups_materials", g_mats)
        _save(ga)

    # Wire localized card coverage textures onto Cards MaterialInstances
    for mi_name, ga_key in (
        ("MI_HumanMale_Eyebrows_Cards", "GA_HumanMale_Eyebrows"),
        ("MI_HumanMale_Hair_Cards", "GA_HumanMale_Hair"),
        ("MI_HumanMale_Hair_Helmet", "GA_HumanMale_Hair"),
    ):
        mi_obj = unreal.load_asset(f"/Game/Characters/HumanMale/Groom/{mi_name}")
        cov = localized_card_cov.get(ga_key)
        if mi_obj is not None and cov is not None:
            mel.set_material_instance_texture_parameter_value(mi_obj, "CoverageTexture", cov)
            use_alpha = 1.0 if "RootUVSeedCoverage" in cov.get_name() else 0.0
            mel.set_material_instance_scalar_parameter_value(mi_obj, "UseAlphaChannel", use_alpha)
            mel.update_material_instance(mi_obj)
            _save(mi_obj)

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
    # 6. Repoint forbidden materials inside CO_HumanBase & CO_ModularWardrobe and recompile!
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
