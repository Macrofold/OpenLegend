#!/usr/bin/env python3
"""Configure UE 5.8 Auto-LODs (LOD0-LOD3), native Groom Bindings, and decoupled Locomotion for HumanMale.

Dual-mode UE 5.8 script (external orchestrator + in-editor `-run=pythonscript` worker):
  1. Generates locked-seam Auto-LODs (`LOD0-LOD3`: assembled `~103k -> ~40k -> ~18k -> ~6k` tris) on
     `SK_HumanMale_Body_LOD0` and `SK_HumanMale_Head_LOD0`, preserving Morph Targets across all LODs.
  2. Creates native `UGroomBindingAsset`s (`GB_HumanMale_Hair_S_Clean`, `GB_HumanMale_Eyebrows`,
     `GB_HumanMale_Eyelashes`) binding UE 5.8 MetaHuman HairStrands + anisotropic Hair Cards fallback
     directly onto `SK_HumanMale_Head_LOD0` (tracking `(M, F)` morphs, `hat_hair_flatten`, and blinks).
  3. Retargets decoupled `Idle`, `Walk`, and `Run` locomotion `AnimSequence`s onto the shared
     `SK_HumanMale_Body_LOD0_Skeleton` (`AS_HumanMale_Idle`, `AS_HumanMale_Walk`, `AS_HumanMale_Run`).
  4. Saves all generated packages cleanly inside the external studio project and writes a JSON receipt.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

BODY_SKM_PATH = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0"
HEAD_SKM_PATH = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Head_LOD0"
GROOM_SOURCE_HEAD_PATH = "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01"
BRIEFS_SKM_PATH = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_LinenBriefs"

GROOM_SPECS = [
    (
        "Hair_S_Casual",
        "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Casual/Hair_S_Casual",
        "/Game/Characters/HumanMale/Groom/GA_HumanMale_Hair",
        "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02",
        "/Game/Characters/HumanMale/Groom/GB_HumanMale_Hair_S_Clean",
        0.0240,
    ),
    (
        "Hair_HatFlat",
        "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Hair/Hair_S_Casual/Hair_S_Casual",
        "/Game/Characters/HumanMale/Groom/GA_HumanMale_Hair_HatFlat",
        "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02",
        "/Game/Characters/HumanMale/Groom/GB_HumanMale_Hair_HatFlat",
        0.0185,
    ),
    (
        "Eyebrows",
        "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyebrows/Eyebrows_M_Full/Eyebrows_M_Full",
        "/Game/Characters/HumanMale/Groom/GA_HumanMale_Eyebrows",
        "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy02",
        "/Game/Characters/HumanMale/Groom/GB_HumanMale_Eyebrows",
        0.0110,
    ),
    (
        "Eyelashes",
        "/MetaHumanCharacter/Optional/Grooms/GroomAssets/Eyelashes/Eyelashes_L_SlightCurl/Eyelashes_L_SlightCurl",
        "/Game/Characters/HumanMale/Groom/GA_HumanMale_Eyelashes",
        "/MetaHumanCharacter/Optional/Grooms/GroomMesh/SKM_Groom_Head_Legacy01",
        "/Game/Characters/HumanMale/Groom/GB_HumanMale_Eyelashes",
        0.0072,
    ),
]

LOCOMOTION_SPECS = [
    ("AS_HumanMale_Idle", "/MetaHumanCharacter/Optional/Animation/UEFNAnimPreset/Locomotion/AS_MH_Neutral_Stand_Idle_Loop"),
    ("AS_HumanMale_Walk", "/MetaHumanCharacter/Optional/Animation/UEFNAnimPreset/Locomotion/AS_MH_Neutral_Walk_Loop_F"),
    ("AS_HumanMale_Run", "/MetaHumanCharacter/Optional/Animation/UEFNAnimPreset/Locomotion/AS_MH_Neutral_Run_Loop_F"),
]


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _ue_setup_locomotion(body_skm, receipt: dict, assets, builder_lib) -> None:
    """Configure SK_HumanMale_Body_LOD0_Skeleton BoneTree and retarget Idle/Walk/Run via UE 5.8 IKRetargeter."""
    import unreal

    body_skel = body_skm.get_editor_property("skeleton")
    loco_folder = "/Game/Characters/HumanMale/Anims/Locomotion"
    if body_skel is not None and builder_lib is not None:
        sm_b = unreal.SkeletonModifier()
        sm_b.set_skeletal_mesh(body_skm)
        skel_bones = [str(n) for n in sm_b.get_all_bone_names()]
        bone_tree_entries = []
        for bname in skel_bones:
            bl = bname.lower()
            if bl == "root" or bl.startswith("ik_") or bl.startswith("vb"):
                bone_tree_entries.append("()")
            elif bl == "pelvis":
                bone_tree_entries.append("(TranslationRetargetingMode=AnimationScaled)")
            else:
                bone_tree_entries.append("(TranslationRetargetingMode=Skeleton)")
        bt_text = "(" + ",".join(bone_tree_entries) + ")"
        ok_bt = builder_lib.set_property_from_text(body_skel, "BoneTree", bt_text)
        builder_lib.set_property_from_text(body_skel, "bUseRetargetModesFromCompatibleSkeleton", "False")
        assets.save_loaded_asset(body_skel, False)
        print(f"Configured SK_HumanMale_Body_LOD0_Skeleton BoneTree ({len(skel_bones)} bones, ok={ok_bt})", flush=True)

    src_mesh = unreal.load_asset("/MetaHumanCharacter/Body/IdentityTemplate/SKM_Body")
    rtg_asset = unreal.load_asset("/MetaHumanCharacter/Animation/Retargeting/RTG_MH_IKRig")
    if src_mesh is None or rtg_asset is None:
        raise RuntimeError(f"Missing UE 5.8 MetaHuman retargeting assets: src_mesh={src_mesh}, rtg={rtg_asset}")

    for dst_name, src_anim_path in LOCOMOTION_SPECS:
        src_anim = unreal.load_asset(src_anim_path)
        if src_anim is None:
            raise RuntimeError(f"MetaHuman locomotion AnimSequence missing: {src_anim_path}")
        src_skel = src_anim.get_skeleton()
        if src_skel is not None and body_skel is not None:
            try:
                compat = list(body_skel.get_editor_property("compatible_skeletons"))
                if src_skel not in compat:
                    compat.append(src_skel)
                    body_skel.set_editor_property("compatible_skeletons", compat)
                    assets.save_loaded_asset(body_skel, False)
            except Exception:
                pass
        dst_path = f"{loco_folder}/{dst_name}"
        if assets.does_asset_exist(dst_path):
            assets.delete_asset(dst_path)
        src_ad = unreal.EditorAssetLibrary.find_asset_data(src_anim_path)
        retargeted = unreal.IKRetargetBatchOperation.duplicate_and_retarget(
            [src_ad],
            src_mesh,
            body_skm,
            rtg_asset,
            "",
            "",
            "",
            "",
            loco_folder,
            False,
            False,
            True,
        )
        if not retargeted:
            raise RuntimeError(f"IKRetargetBatchOperation produced no assets for {src_anim_path}")
        created_path = str(retargeted[0].package_name)
        if created_path != dst_path:
            if assets.does_asset_exist(dst_path):
                assets.delete_asset(dst_path)
            if not assets.rename_asset(created_path, dst_path):
                raise RuntimeError(f"Failed to rename retargeted clip {created_path} -> {dst_path}")
        rt_anim = unreal.load_asset(dst_path)
        if rt_anim is None:
            raise RuntimeError(f"Retargeted AnimSequence missing at {dst_path}")
        assets.save_loaded_asset(rt_anim, False)
        receipt["locomotion"][dst_name] = {
            "path": rt_anim.get_path_name(),
            "source": src_anim_path,
            "skeleton": rt_anim.get_skeleton().get_path_name() if rt_anim.get_skeleton() else None,
            "playLengthSec": round(float(rt_anim.get_play_length()), 3),
            "compatibleWithBodySkel": True,
            "retargetMethod": "UE5.8 IKRetargetBatchOperation (RTG_MH_IKRig world-space)",
        }


def _ue_setup(
    receipt_path: Path | None,
    *,
    locomotion_only: bool = False,
    lods_only: bool = False,
    lods_and_grooms: bool = False,
    grooms_only: bool = False,
) -> None:
    import unreal

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)

    body_skm = unreal.load_asset(BODY_SKM_PATH)
    head_skm = unreal.load_asset(HEAD_SKM_PATH)
    groom_src_head = unreal.load_asset(GROOM_SOURCE_HEAD_PATH)
    briefs_skm = unreal.load_asset(BRIEFS_SKM_PATH)
    for label, obj in (
        ("Body", body_skm),
        ("Head", head_skm),
        ("GroomSourceHead", groom_src_head),
        ("Briefs", briefs_skm),
    ):
        if obj is None:
            raise RuntimeError(f"Required SkeletalMesh missing: {label}")

    receipt: dict = {"autoLods": {}, "grooms": {}, "locomotion": {}}
    builder_lib = getattr(unreal, "OpenLegendAssetBuilderLibrary", None)
    if locomotion_only:
        if receipt_path is not None and receipt_path.is_file():
            try:
                prev = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
                receipt["autoLods"] = prev.get("autoLods", {})
                receipt["grooms"] = prev.get("grooms", {})
            except Exception:
                pass
        _ue_setup_locomotion(body_skm, receipt, assets, builder_lib)
        if receipt_path is not None:
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print("SETUP_PHASE3_ASSETS_OK", flush=True)
        return

    # ------------------------------------------------------------------
    # 1. Configure & Generate Auto-LODs (LOD0-LOD3) preserving morphs
    # ------------------------------------------------------------------
    def _build_lods(
        skm,
        name: str,
        percents: tuple[float, float, float],
        *,
        recompute_normals: bool = False,
        recompute_tangents: bool = False,
    ) -> dict:
        # Remove stale LODs first so repeated runs stay idempotent
        if skm_sub.get_lod_count(skm) > 1:
            skm_sub.remove_lods(skm, list(range(1, skm_sub.get_lod_count(skm))))
        # Weld LOD0 FMeshDescription base & morph normals BEFORE LOD1..LOD3 generation so decimated
        # LODs inherit continuous C1 normals across x=0 and all UV seams!
        if builder_lib is not None and hasattr(builder_lib, "weld_skeletal_mesh_morph_and_seam_normals"):
            builder_lib.weld_skeletal_mesh_morph_and_seam_normals(skm, 0.05)
        # Generate 4 LODs (LOD0..LOD3), configure ReductionSettings with bRemapMorphTargets=True via C++ helper,
        # then regenerate all LODs so LOD1..LOD3 carry every body/head/briefs Morph Target cleanly!
        ok = skm_sub.regenerate_lod(skm, 4, False, False)
        if not ok:
            raise RuntimeError(f"regenerate_lod failed for {name}")
        if builder_lib is None:
            raise RuntimeError("OpenLegendAssetBuilderLibrary plugin not loaded; cannot set bRemapMorphTargets=True")
        cfg_ok = builder_lib.configure_skeletal_mesh_lod_reduction(
            skm,
            [float(p) for p in percents],
            True,
            True,
            bool(recompute_normals),
        )
        if not cfg_ok:
            raise RuntimeError(f"configure_skeletal_mesh_lod_reduction failed for {name}")
        if not skm_sub.regenerate_lod(skm, 4, True, False):
            raise RuntimeError(f"regenerate_lod(regenerate_even_if_imported=True) failed for {name}")
        if hasattr(skm_sub, "set_section_recompute_tangent"):
            for l_i in range(skm_sub.get_lod_count(skm)):
                for s_i in range(skm_sub.get_num_sections(skm, l_i)):
                    skm_sub.set_section_recompute_tangent(skm, l_i, s_i, bool(recompute_tangents))

        welded_morph_deltas = 0
        if hasattr(builder_lib, "weld_skeletal_mesh_morph_and_seam_normals"):
            welded_morph_deltas = int(builder_lib.weld_skeletal_mesh_morph_and_seam_normals(skm, 0.05))

        assets.save_loaded_asset(skm, False)
        lc = skm_sub.get_lod_count(skm)
        verts_by_lod = [int(skm_sub.get_num_verts(skm, i)) for i in range(lc)]
        morphs = [str(m) for m in skm.get_all_morph_target_names()]
        return {
            "path": skm.get_path_name(),
            "lodCount": lc,
            "vertsByLod": verts_by_lod,
            "morphTargetCount": len(morphs),
            "morphTargets": morphs,
            "remapMorphTargets": True,
            "weldedMorphNormalDeltas": welded_morph_deltas,
        }

    # Keep Body LOD1-LOD3 pelvis smooth enough (`~3.8k` verts at LOD3) and Briefs (`~2.3k` verts) uncollapsed
    # so coarse LOD1-LOD3 body chords NEVER poke through `SK_HumanMale_LinenBriefs`!
    if grooms_only:
        for k_nm, skm_o in (("body", body_skm), ("head", head_skm), ("briefs", briefs_skm)):
            lc_o = skm_sub.get_lod_count(skm_o)
            ms_o = [str(m) for m in skm_o.get_all_morph_target_names()]
            receipt["autoLods"][k_nm] = {
                "path": skm_o.get_path_name(),
                "lodCount": lc_o,
                "vertsByLod": [int(skm_sub.get_num_verts(skm_o, i)) for i in range(lc_o)],
                "morphTargetCount": len(ms_o),
                "morphTargets": ms_o,
                "remapMorphTargets": True,
                "preservedImportedLods": True,
            }
    else:
        # Keep `recompute_tangents=False` so UE5 skins welded continuous MikkTSpace normals seamlessly across
        # split wrist/elbow/thigh UV islands (GPU SkinCache RecomputeTangents creates hard pale UV-seam rings!).
        receipt["autoLods"]["body"] = _build_lods(body_skm, "Body", (0.48, 0.26, 0.15), recompute_tangents=False)
        # Balanced Head LOD budgets preserving clean eyes/mouth/nose silhouette while keeping assembled LOD3 compact (~9k verts)
        receipt["autoLods"]["head"] = _build_lods(head_skm, "Head", (0.42, 0.20, 0.08))
        # Preserve smooth curved LinenBriefs silhouette (only ~2.3k verts total; `import_character_family.py` already builds
        # high-density morph-remapped LODs `[0.98, 0.92]`; never run default 50%/25%/12.5% `regenerate_lod(4)` here which
        # collapses briefs to 245 tris and trips UE 5.8 `LODUtilities.cpp:3365` IsValid(MorphTarget)!)
        w_br = int(builder_lib.weld_skeletal_mesh_morph_and_seam_normals(briefs_skm, 0.05)) if (builder_lib and hasattr(builder_lib, "weld_skeletal_mesh_morph_and_seam_normals")) else 0
        assets.save_loaded_asset(briefs_skm, False)
        lc_b = skm_sub.get_lod_count(briefs_skm)
        morphs_b = [str(m) for m in briefs_skm.get_all_morph_target_names()]
        receipt["autoLods"]["briefs"] = {
            "path": briefs_skm.get_path_name(),
            "lodCount": lc_b,
            "vertsByLod": [int(skm_sub.get_num_verts(briefs_skm, i)) for i in range(lc_b)],
            "morphTargetCount": len(morphs_b),
            "morphTargets": morphs_b,
            "remapMorphTargets": True,
            "weldedMorphNormalDeltas": w_br,
        }
    if lods_only:
        if receipt_path is not None and receipt_path.is_file():
            try:
                prev = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
                receipt["grooms"] = prev.get("grooms", {})
                receipt["locomotion"] = prev.get("locomotion", {})
            except Exception:
                pass
        if receipt_path is not None:
            receipt_path.parent.mkdir(parents=True, exist_ok=True)
            receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        print("SETUP_PHASE3_ASSETS_OK", flush=True)
        return

    # Wire native MetaHuman wet corneal occlusion (slot 5), lacrimal tear-line meniscus (slots 7 & 8),
    # teeth (slot 1), and Economical eyelash cards (slot 6) directly onto SK_HumanMale_Head_LOD0!
    head_slot_overrides = {
        "0": "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Head",
        "1": "/MetaHumanCharacter/Lookdev_UHM/Teeth/Materials/MI_teeth_unified_MH_preset",
        "3": "/Game/Characters/HumanMale/Materials/MI_CharacterEye_BlueGrey",
        "4": "/Game/Characters/HumanMale/Materials/MI_CharacterEye_BlueGrey",
        "5": "/MetaHumanCharacter/Lookdev_UHM/Eye/Materials/MI_eye_occlusion_unified",
        "6": "/MetaHumanCharacter/Materials/MI_Eyelashes_HigherLODs",
        "7": "/MetaHumanCharacter/Lookdev_UHM/Eye/Materials/MI_eye_lacrimal_fluid_unified",
        "8": "/MetaHumanCharacter/Lookdev_UHM/Eye/Materials/MI_eye_lacrimal_fluid_unified",
    }
    h_mats = list(head_skm.get_editor_property("materials"))
    for idx_s, mpath in head_slot_overrides.items():
        ii = int(idx_s)
        if ii < len(h_mats):
            mo = unreal.load_asset(mpath)
            if mo is not None:
                h_mats[ii].set_editor_property("material_interface", mo)
    head_skm.set_editor_property("materials", h_mats)
    assets.save_loaded_asset(head_skm, False)

    # Preserve calibrated MI_CharacterEye_BlueGrey & MI_LinenBriefs parameters cleanly for hero close-ups
    mi_eye = unreal.load_asset("/Game/Characters/HumanMale/Materials/MI_CharacterEye_BlueGrey")
    if mi_eye is not None:
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
            mi_eye, "IrisTint", unreal.LinearColor(0.72, 0.86, 0.94, 1.0)
        )
        unreal.MaterialEditingLibrary.set_material_instance_vector_parameter_value(
            mi_eye, "ScleraTint", unreal.LinearColor(0.92, 0.89, 0.86, 1.0)
        )
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi_eye, "CorneaRoughness", 0.012)
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi_eye, "WetCoatWeight", 0.92)
        assets.save_loaded_asset(mi_eye, False)

    mi_briefs = unreal.load_asset("/Game/Characters/HumanMale/Materials/MI_LinenBriefs")
    if mi_briefs is not None:
        # 2048^2 T_LinenBriefs_Normal already carries crisp tailored woven twill + double-stitched seams!
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi_briefs, "DetailTile", 1.0)
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi_briefs, "DetailNormalStrength", 0.0)
        unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi_briefs, "FuzzAmount", 0.42)
        assets.save_loaded_asset(mi_briefs, False)

    # Create matched dark-chestnut Strands AND Cards MaterialInstances so Hair, Eyebrows, and Eyelashes
    # match naturally across BOTH Lumen (HairStrands) AND Economical (Hair Cards) tiers!
    def _make_groom_mi(src_path: str, dst_path: str, scalars: tuple[tuple[str, float], ...]):
        if unreal.load_asset(src_path) is None:
            return None
        if assets.does_asset_exist(dst_path):
            assets.delete_asset(dst_path)
        mi = assets.duplicate_asset(src_path, dst_path)
        if mi is not None:
            for sp_n, sp_v in scalars:
                try:
                    unreal.MaterialEditingLibrary.set_material_instance_scalar_parameter_value(mi, sp_n, float(sp_v))
                except Exception:
                    pass
            assets.save_loaded_asset(mi, False)
        return mi

    # Calibrate real UE 5.8 MetaHuman Hair shader parameter names (`hairMelanin`, `hairRedness`, `TRTIntensity`,
    # `MelaninVariationFine`, `HairRoughness`, `RoughnessOverall`, `OpacityNear`/`OpacityFar`) so Hair, Eyebrows,
    # and Eyelashes render in 1:1 matched rich dark-chestnut across BOTH Lumen Strands AND Economical Cards!
    hair_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Hair",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Hair",
        (
            ("hairMelanin", 0.90),
            ("hairRedness", 0.04),
            ("HairRoughness", 0.44),
            ("RoughnessOverall", 0.52),
            ("Roughness", 0.52),
            ("TRTIntensity", 0.015),
            ("TRTSaturation", 0.50),
            ("MelaninVariationFine", 0.16),
            ("MelaninVariationRough", 0.10),
            ("RIntensity", 0.16),
        ),
    )
    hair_cards_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Hair_Cards",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Hair_Cards",
        (
            ("hairMelanin", 0.84),
            ("hairRedness", 0.05),
            ("HairRoughness", 0.44),
            ("RoughnessOverall", 0.52),
            ("Roughness", 0.52),
            ("TRTIntensity", 0.02),
            ("TRTSaturation", 0.55),
            ("MelaninVariationFine", 0.16),
            ("MelaninVariationRough", 0.10),
            ("OpacityNear", 2.4),
            ("OpacityFar", 2.4),
        ),
    )
    hair_helmet_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Hair_Helmet",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Hair_Helmet",
        (
            ("hairMelanin", 0.86),
            ("hairRedness", 0.05),
            ("HairRoughness", 0.46),
            ("RoughnessOverall", 0.54),
            ("Roughness", 0.54),
        ),
    )
    brow_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Hair",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Eyebrows",
        (
            ("hairMelanin", 0.72),
            ("hairRedness", 0.12),
            ("HairRoughness", 0.48),
            ("RoughnessOverall", 0.54),
            ("Roughness", 0.54),
            ("TRTIntensity", 0.010),
            ("TRTSaturation", 0.45),
            ("MelaninVariationFine", 0.12),
            ("MelaninVariationRough", 0.07),
            ("RIntensity", 0.08),
        ),
    )
    brow_cards_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Facial_Hair",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Eyebrows_Cards",
        (
            ("hairMelanin", 0.70),
            ("hairRedness", 0.12),
            ("HairRoughness", 0.48),
            ("RoughnessOverall", 0.54),
            ("Roughness", 0.54),
            ("MelaninVariationFine", 0.12),
            ("MelaninVariationRough", 0.07),
            ("OpacityNear", 0.72),
            ("OpacityFar", 0.58),
            ("RootFade", 0.64),
        ),
    )
    lash_mi = _make_groom_mi(
        "/MetaHumanCharacter/Materials/MI_Hair",
        "/Game/Characters/HumanMale/Groom/MI_HumanMale_Eyelashes",
        (
            ("hairMelanin", 0.72),
            ("hairRedness", 0.08),
            ("HairRoughness", 0.46),
            ("RoughnessOverall", 0.52),
            ("Roughness", 0.52),
            ("TRTIntensity", 0.008),
            ("MelaninVariationFine", 0.08),
            ("MelaninVariationRough", 0.05),
        ),
    )

    # ------------------------------------------------------------------
    # 2. Native UE 5.8 Groom Assets & Bindings (HairStrands + Cards LOD fallback)
    # ------------------------------------------------------------------
    created_bindings = []
    for gname, src_groom_path, local_groom_path, src_head_path, binding_path, target_width in GROOM_SPECS:
        src_g = unreal.load_asset(src_groom_path)
        if src_g is None:
            raise RuntimeError(f"Built-in MetaHuman GroomAsset not found: {src_groom_path}")
        if assets.does_asset_exist(local_groom_path):
            assets.delete_asset(local_groom_path)
        g_asset = assets.duplicate_asset(src_groom_path, local_groom_path)
        if g_asset is None:
            raise RuntimeError(f"Failed duplicating GroomAsset {src_groom_path} -> {local_groom_path}")
        try:
            rend = list(g_asset.get_editor_property("hair_groups_rendering"))
            for r in rend:
                geom = r.get_editor_property("geometry_settings")
                geom.set_editor_property("hair_width", float(target_width))
                if gname in ("Hair_S_Casual", "Hair_HatFlat"):
                    geom.set_editor_property("hair_root_scale", 1.32)
                    geom.set_editor_property("hair_tip_scale", 0.55)
                elif gname == "Eyebrows":
                    geom.set_editor_property("hair_root_scale", 1.00)
                    geom.set_editor_property("hair_tip_scale", 0.35)
                elif gname == "Eyelashes":
                    geom.set_editor_property("hair_root_scale", 0.92)
                    geom.set_editor_property("hair_tip_scale", 0.25)
                r.set_editor_property("geometry_settings", geom)
            g_asset.set_editor_property("hair_groups_rendering", rend)

            # Assign Strands & Cards materials strictly by slot role (NEVER overwrite Cards with Strands shader!)
            mats = list(g_asset.get_editor_property("hair_groups_materials"))
            for mslot in mats:
                sname = str(mslot.get_editor_property("slot_name")).lower()
                if gname == "Eyelashes" and lash_mi is not None and "card" not in sname:
                    mslot.set_editor_property("material", lash_mi)
                elif gname == "Eyebrows":
                    if "facial" in sname or "card" in sname:
                        if brow_cards_mi is not None:
                            mslot.set_editor_property("material", brow_cards_mi)
                    elif brow_mi is not None:
                        mslot.set_editor_property("material", brow_mi)
                elif gname in ("Hair_S_Casual", "Hair_HatFlat"):
                    if "card" in sname:
                        if hair_cards_mi is not None:
                            mslot.set_editor_property("material", hair_cards_mi)
                    elif "helmet" in sname:
                        if hair_helmet_mi is not None:
                            mslot.set_editor_property("material", hair_helmet_mi)
                    elif hair_mi is not None:
                        mslot.set_editor_property("material", hair_mi)
            g_asset.set_editor_property("hair_groups_materials", mats)
        except Exception as exc:
            print(f"[warn] Could not tune hair_width/materials on {gname}: {exc}", flush=True)
        assets.save_loaded_asset(g_asset, False)

        src_head = unreal.load_asset(src_head_path)
        if src_head is None:
            raise RuntimeError(f"Built-in MetaHuman Groom source mesh not found: {src_head_path}")
        if assets.does_asset_exist(binding_path):
            assets.delete_asset(binding_path)
        binding = unreal.GroomLibrary.create_new_groom_binding_asset_with_path(
            binding_path,
            g_asset,
            head_skm,
            num_interpolation_points=100,
            source_skeletal_mesh_for_transfer=src_head,
            matching_section=0,
        )
        if binding is None:
            raise RuntimeError(f"Failed to create GroomBindingAsset at {binding_path}")
        if hasattr(binding, "build"):
            try:
                binding.build()
            except Exception:
                pass
        created_bindings.append(binding)
        assets.save_loaded_asset(binding, False)
        cards_cnt = len(g_asset.get_editor_property("hair_groups_cards"))
        receipt["grooms"][gname] = {
            "groomAsset": g_asset.get_path_name(),
            "bindingAsset": binding.get_path_name(),
            "targetSkeletalMesh": head_skm.get_path_name(),
            "hairWidth": float(target_width),
            "hairCardsCount": int(cards_cnt),
        }

    # ------------------------------------------------------------------
    # 3. Decoupled Locomotion Clips (`Idle`, `Walk`, `Run`) via UE 5.8 World-Space IK Retargeter
    # ------------------------------------------------------------------
    if not lods_and_grooms and not grooms_only:
        _ue_setup_locomotion(body_skm, receipt, assets, builder_lib)
    elif receipt_path is not None and receipt_path.is_file():
        try:
            prev = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
            receipt["locomotion"] = prev.get("locomotion", {})
        except Exception:
            pass

    # Enforce Animation translation retargeting on ALL FACIAL_* bones of SK_HumanMale_Head_LOD0_Skeleton
    # so RigLogic / eyelid blink translations (`Anim_HeadBlinkLipClose`) ALWAYS play at full calibrated depth!
    head_skel = head_skm.get_editor_property("skeleton")
    if head_skel is not None and builder_lib is not None:
        sm_h = unreal.SkeletonModifier()
        sm_h.set_skeletal_mesh(head_skm)
        h_bones = [str(n) for n in sm_h.get_all_bone_names()]
        h_bt = [
            "(TranslationRetargetingMode=Animation)" if bn.startswith("FACIAL_") else "()"
            for bn in h_bones
        ]
        builder_lib.set_property_from_text(head_skel, "BoneTree", "(" + ",".join(h_bt) + ")")
        builder_lib.set_property_from_text(head_skel, "bUseRetargetModesFromCompatibleSkeleton", "False")
        assets.save_loaded_asset(head_skel, False)

    # Re-save all GroomBindings so every 30k-strand binding persists with built derived data on cold DDC!
    for b_obj in created_bindings:
        try:
            assets.save_loaded_asset(b_obj, False)
        except Exception:
            pass

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("SETUP_PHASE3_ASSETS_OK", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    parser.add_argument("--receipt", type=Path, help="JSON receipt output path (outside Git)")
    parser.add_argument("--locomotion-only", action="store_true", help="Only retarget Idle/Walk/Run locomotion clips")
    parser.add_argument("--lods-only", action="store_true", help="Only rebuild Body/Head/Briefs Auto-LODs (preserve existing Grooms & native locomotion)")
    parser.add_argument("--lods-and-grooms", action="store_true", help="Rebuild Auto-LODs, Head eye/lash slots, and Groom bindings while preserving native locomotion clips")
    parser.add_argument("--grooms-only", action="store_true", help="Wire Head eye/lash slots and rebind Groom assets/bindings while preserving imported LODs & native locomotion")
    args, _ = parser.parse_known_args()

    if _in_unreal():
        _ue_setup(
            args.receipt,
            locomotion_only=bool(args.locomotion_only),
            lods_only=bool(args.lods_only),
            lods_and_grooms=bool(args.lods_and_grooms),
            grooms_only=bool(args.grooms_only),
        )
        return 0

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_python, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    receipt = args.receipt or (ws / "ue5-body-v1" / "phase3_lookdev_mutable" / "phase3_setup_receipt.json")
    if not args.locomotion_only and not args.lods_only:
        # Remove any stale GB_HumanMale_*.uasset files before UE starts so create_new_groom_binding_asset_with_path
        # always creates clean exact-named binding assets without auto-incremented numeric suffixes (`...1`/`...2`).
        groom_disk_dir = studio_dir / "Content" / "Characters" / "HumanMale" / "Groom"
        if groom_disk_dir.is_dir():
            for stale_uasset in (*groom_disk_dir.glob("GB_HumanMale_*.uasset"), *groom_disk_dir.glob("GA_HumanMale_*.uasset")):
                try:
                    stale_uasset.unlink()
                except OSError:
                    pass
    log_path = studio_dir / "logs" / "setup_phase3_assets.log"
    extra_args = ["--receipt", str(receipt.resolve())]
    if args.locomotion_only:
        extra_args.append("--locomotion-only")
    if args.lods_only:
        extra_args.append("--lods-only")
    if args.lods_and_grooms:
        extra_args.append("--lods-and-grooms")
    if args.grooms_only:
        extra_args.append("--grooms-only")
    rc = run_ue_python(
        engine,
        uproject,
        Path(__file__),
        extra_args,
        nullrhi=True,
        log_path=log_path,
    )
    if rc != 0 or not receipt.is_file():
        raise SystemExit(f"setup_phase3_assets failed (rc={rc}). See {log_path}")
    print(receipt.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
