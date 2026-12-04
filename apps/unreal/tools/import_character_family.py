#!/usr/bin/env python3
"""Decoupled UE 5.8 Interchange importer for OpenLegend character bodies, garments, textures, and animations.

Enforces OpenLegend's UE5 character import contract:
  - Decoupled shared `USkeleton`: modular bodies, garments, and standalone `AnimSequence`
    clips bind to one shared `USkeleton` without duplicating embedded animation tracks.
  - Preserves authored Morph Targets (`import_morph_targets=True`,
    `merge_morph_targets_with_same_name=True`) and `MikkTSpace` tangent basis
    (`recompute_normals=False`, `recompute_tangents=False`,
    `use_high_precision_tangent_basis=True`).
  - Preserves up to 8 bone influences per vertex (`bone_influence_limit=8`,
    `use_high_precision_skin_weights=True`) aligned with `DefaultMutable.ini`.
  - Imports calibrated PBR textures with explicit compression (`TC_BC7` sRGB BaseColor,
    `TC_NORMALMAP` BC5 linear Normal with optional OpenGL->DirectX green flip,
    `TC_MASKS` linear ORM/SkinMasks/DyeWearMask) and wires `MaterialInstanceConstant`
    assets onto the 6 shared Substrate Master Materials (`/Game/Characters/Materials/MM_*`).

Dual-mode script:
  - Outside Unreal: stages the external studio project under `$OPEN_LEGEND_ASSET_WORKSPACE`
    and dispatches UE 5.8.4 `UnrealEditor-Cmd -nullrhi`.
  - Inside Unreal: executes a JSON manifest of asset imports and writes a verification receipt.
"""
from __future__ import annotations

import argparse
import configparser
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _verify_mutable_eight_bone_config(studio_dir: Path) -> str:
    """Confirm `Config/DefaultMutable.ini` sets `CustomizableObjectNumBoneInfluences=Eight`."""
    mutable_ini = studio_dir / "Config" / "DefaultMutable.ini"
    if not mutable_ini.is_file():
        raise FileNotFoundError(f"Missing Mutable config: {mutable_ini}")
    cp = configparser.ConfigParser()
    cp.read(mutable_ini, encoding="utf-8")
    val = cp.get("Features", "CustomizableObjectNumBoneInfluences", fallback="").strip()
    if val != "Eight":
        raise RuntimeError(
            f"Expected CustomizableObjectNumBoneInfluences=Eight in {mutable_ini}, got {val!r}"
        )
    return val


def _ue_run_manifest(manifest_path: Path, receipt_path: Path | None) -> None:
    import unreal

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    mgr = unreal.InterchangeManager.get_interchange_manager_scripted()
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    mat_lib = unreal.MaterialEditingLibrary

    def _import_with_pipeline(
        source_file: str,
        dest_folder: str,
        pipeline,
        *,
        destination_name: str = "",
        replace_existing: bool = True,
    ) -> list:
        src = Path(source_file).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Import source file not found: {src}")
        source_data = mgr.create_source_data(src.as_posix())
        params = unreal.ImportAssetParameters()
        params.is_automated = True
        params.replace_existing = replace_existing
        if destination_name:
            params.destination_name = destination_name
        params.override_pipelines = [unreal.SoftObjectPath(pipeline.get_path_name())]
        before = set(assets.list_assets(dest_folder, recursive=False))
        ok = mgr.import_asset(dest_folder, source_data, params)
        mgr.wait_until_all_tasks_done(False)
        if not ok:
            raise RuntimeError(f"Interchange import failed for {src} -> {dest_folder}")
        after = set(assets.list_assets(dest_folder, recursive=False))
        created = sorted(after - before)
        if not created and destination_name:
            candidate = f"{dest_folder.rstrip('/')}/{destination_name}"
            if assets.does_asset_exist(candidate):
                created = [candidate]
        if not created:
            # Reimport replaced an existing asset in place; match by stem if possible.
            stem_candidate = f"{dest_folder.rstrip('/')}/{destination_name or src.stem}"
            if assets.does_asset_exist(stem_candidate):
                created = [stem_candidate]
            else:
                created = sorted(after)
        return [unreal.load_asset(p) for p in created if unreal.load_asset(p) is not None]

    def _make_base_pipeline(*, import_materials: bool = False, flip_normal_green: bool = False):
        pipe = unreal.InterchangeGenericAssetsPipeline()
        cm = pipe.common_meshes_properties
        cm.recompute_normals = False
        cm.recompute_tangents = False
        cm.use_mikk_t_space = True
        cm.use_high_precision_tangent_basis = True
        cm.use_full_precision_u_vs = True
        cm.import_lods = True
        if hasattr(cm, "vertex_color_import_option") and hasattr(unreal, "InterchangeVertexColorImportOption"):
            cm.vertex_color_import_option = unreal.InterchangeVertexColorImportOption.IVCIO_REPLACE

        mp = pipe.mesh_pipeline
        mp.import_static_meshes = False
        mp.import_skeletal_meshes = True
        mp.import_morph_targets = True
        mp.merge_morph_targets_with_same_name = True
        mp.bone_influence_limit = 8
        mp.use_high_precision_skin_weights = True
        mp.create_physics_asset = False

        pipe.animation_pipeline.import_animations = False
        pipe.material_pipeline.import_materials = import_materials
        if pipe.material_pipeline.texture_pipeline is not None:
            pipe.material_pipeline.texture_pipeline.flip_normal_map_green_channel = flip_normal_green
        return pipe

    receipt: dict = {
        "manifest": manifest_path.as_posix(),
        "skeletalMeshes": [],
        "staticMeshes": [],
        "animations": [],
        "textures": [],
        "materialInstances": [],
    }

    # ------------------------------------------------------------------
    # 1. Skeletal Meshes (Master Skeleton or Modular Meshes on shared USkeleton)
    # ------------------------------------------------------------------
    imported_skeletons: list = []
    for entry in manifest.get("skeletalMeshes", []):
        dest_folder = entry["destFolder"]
        asset_name = entry.get("assetName", "")
        skeleton_path = entry.get("skeleton", "")
        target_skel = None
        if "skeletonFromPrevious" in entry:
            prev_idx = int(entry["skeletonFromPrevious"])
            target_skel = imported_skeletons[prev_idx]
        elif skeleton_path:
            target_skel = unreal.load_asset(skeleton_path)
            if target_skel is None:
                raise RuntimeError(f"Requested shared USkeleton not found: {skeleton_path}")

        pipe = _make_base_pipeline(
            import_materials=bool(entry.get("importMaterials", False)),
            flip_normal_green=bool(entry.get("flipNormalGreen", False)),
        )
        csk = pipe.common_skeletal_meshes_and_animations_properties
        csk.import_only_animations = False
        csk.use_t0_as_ref_pose = bool(entry.get("useT0AsRefPose", False))
        if hasattr(pipe.mesh_pipeline, "update_skeleton_reference_pose"):
            pipe.mesh_pipeline.update_skeleton_reference_pose = bool(entry.get("updateSkeletonReferencePose", False))
        if target_skel is not None:
            csk.skeleton = target_skel
            csk.try_auto_select_skeleton = False
            # Interchange ignores `csk.skeleton` when reimporting over an existing SkeletalMesh bound to a
            # different USkeleton; remove any mismatched existing asset first so the target skeleton binds cleanly.
            if asset_name:
                cand_existing = f"{dest_folder.rstrip('/')}/{asset_name}"
                if assets.does_asset_exist(cand_existing):
                    ex_obj = unreal.load_asset(cand_existing)
                    if isinstance(ex_obj, unreal.SkeletalMesh):
                        ex_sk = ex_obj.get_editor_property("skeleton")
                        if ex_sk is None or ex_sk.get_path_name() != target_skel.get_path_name():
                            assets.delete_asset(cand_existing)
        pipe.mesh_pipeline.create_physics_asset = bool(entry.get("createPhysicsAsset", False))
        pipe.animation_pipeline.import_animations = bool(entry.get("importEmbeddedAnimations", False))

        objs = _import_with_pipeline(
            entry["source"],
            dest_folder,
            pipe,
            destination_name=asset_name,
        )
        sk_meshes = [o for o in objs if isinstance(o, unreal.SkeletalMesh)]
        if not sk_meshes and asset_name:
            direct = unreal.load_asset(f"{dest_folder.rstrip('/')}/{asset_name}")
            if isinstance(direct, unreal.SkeletalMesh):
                sk_meshes = [direct]
        if not sk_meshes:
            raise RuntimeError(f"No SkeletalMesh imported from {entry['source']} into {dest_folder}")

        for skm in sk_meshes:
            lod_pcts = entry.get("lodTrianglePercentages")
            if lod_pcts and hasattr(unreal, "OpenLegendAssetBuilderLibrary"):
                raw_pcts = [float(x) for x in lod_pcts]
                sub_pcts = raw_pcts[1:] if (len(raw_pcts) >= 2 and raw_pcts[0] >= 0.999) else raw_pcts
                if sub_pcts:
                    if skm_sub.get_lod_count(skm) > 1:
                        skm_sub.remove_lods(skm, list(range(1, skm_sub.get_lod_count(skm))))
                    skm_sub.regenerate_lod(skm, len(sub_pcts) + 1, False, False)
                    unreal.OpenLegendAssetBuilderLibrary.configure_skeletal_mesh_lod_reduction(
                        skm, sub_pcts, True, True, False
                    )
            else:
                lod_count_req = int(entry.get("generateLodCount", 0))
                if lod_count_req > 1:
                    skm_sub.regenerate_lod(skm, lod_count_req, False, False)

            if entry.get("weldMorphSeamNormals", False) and hasattr(unreal, "OpenLegendAssetBuilderLibrary"):
                # Strictly weld exact duplicate UV-seam vertices ONLY (`0.001 cm = 0.01 mm`); NEVER weld adjacent skin folds!
                unreal.OpenLegendAssetBuilderLibrary.weld_skeletal_mesh_morph_and_seam_normals(skm, 0.001)

            dna_src_mesh_path = entry.get("copyDnaFromMesh", "")
            if dna_src_mesh_path:
                dna_src_skm = unreal.load_asset(dna_src_mesh_path)
                dna_cls = getattr(unreal, "DNAAsset", None)
                if dna_src_skm is not None and dna_cls is not None:
                    try:
                        src_dna = dna_src_skm.get_asset_user_data_of_class(dna_cls)
                        if src_dna is not None and hasattr(skm, "add_asset_user_data"):
                            skm.add_asset_user_data(src_dna)
                    except Exception:
                        pass

            # Enforce explicit per-slot Material assignment if provided.
            slot_mats = entry.get("materialOverrides", {})
            if slot_mats:
                mat_list = list(skm.get_editor_property("materials"))
                for idx, sk_mat in enumerate(mat_list):
                    slot_name = str(sk_mat.get_editor_property("material_slot_name"))
                    override_path = slot_mats.get(slot_name) or slot_mats.get(str(idx)) or slot_mats.get("*")
                    if override_path:
                        mat_obj = unreal.load_asset(override_path)
                        if mat_obj is None:
                            raise RuntimeError(f"Override material not found: {override_path}")
                        sk_mat.set_editor_property("material_interface", mat_obj)
                        mat_list[idx] = sk_mat
                skm.set_editor_property("materials", mat_list)

            # Optional PostProcess AnimBlueprint (explicitly clear if omitted so reimports stay deterministic)
            ppbp_path = entry.get("postProcessAnimBlueprint")
            if ppbp_path:
                ppbp_cls = unreal.load_object(None, ppbp_path)
                if ppbp_cls is None:
                    raise RuntimeError(f"PostProcessAnimBlueprint not found: {ppbp_path}")
                skm.set_editor_property("post_process_anim_blueprint", ppbp_cls)
            else:
                skm.set_editor_property("post_process_anim_blueprint", None)

            # Keep `recomputeTangents=False` by default so UE5 preserves Blender's welded continuous MikkTSpace
            # normals across x=0 sternum/belly and limb UV seams (GPU SkinCache RecomputeTangents splits UV seams!).
            recompute_tan = bool(entry.get("recomputeTangents", False))
            if hasattr(skm_sub, "set_section_recompute_tangent"):
                for l_i in range(skm_sub.get_lod_count(skm)):
                    for s_i in range(skm_sub.get_num_sections(skm, l_i)):
                        skm_sub.set_section_recompute_tangent(skm, l_i, s_i, recompute_tan)

            # Pad imported bounds on morph-driven SkeletalMeshes so lean Basis meshes (e.g. linenBriefs, garments)
            # are NEVER HZB occlusion-culled inside heavy M100-F100 body builds when morphed outward!
            morphs = [str(m) for m in skm.get_all_morph_target_names()]
            pad_cm = float(entry.get("boundsPaddingCm", 28.0 if morphs else 0.0))
            if pad_cm > 0.0:
                ext_v = unreal.Vector(pad_cm, pad_cm, pad_cm)
                skm.set_editor_property("positive_bounds_extension", ext_v)
                skm.set_editor_property("negative_bounds_extension", ext_v)

            assets.save_loaded_asset(skm, False)
            skel = skm.get_editor_property("skeleton")
            if skel is not None:
                compat_paths = list(entry.get("compatibleSkeletons", []))
                if "Head" in str(skm.get_name()) and "/MetaHumanCharacter/Face/Face_Archetype_Skeleton" not in compat_paths:
                    compat_paths.append("/MetaHumanCharacter/Face/Face_Archetype_Skeleton")
                for cp in compat_paths:
                    cs = unreal.load_asset(cp)
                    if cs is not None:
                        try:
                            cur_c = list(skel.get_editor_property("compatible_skeletons"))
                            if cs not in cur_c:
                                skel.add_compatible_skeleton(cs)
                        except Exception:
                            pass
                assets.save_loaded_asset(skel, False)
            imported_skeletons.append(skel)

            lod_count = skm_sub.get_lod_count(skm)
            lod0_verts = skm_sub.get_num_verts(skm, 0)
            lod0_sections = skm_sub.get_num_sections(skm, 0)
            bounds = skm.get_imported_bounds()
            receipt["skeletalMeshes"].append(
                {
                    "path": skm.get_path_name(),
                    "skeleton": skel.get_path_name() if skel else None,
                    "postProcessAnimBlueprint": str(skm.get_editor_property("post_process_anim_blueprint") or ""),
                    "recomputeTangents": recompute_tan,
                    "lodCount": lod_count,
                    "lod0Verts": lod0_verts,
                    "lod0Sections": lod0_sections,
                    "morphTargetCount": len(morphs),
                    "morphTargetsSample": morphs[:12],
                    "boundsOriginCm": [round(bounds.origin.x, 2), round(bounds.origin.y, 2), round(bounds.origin.z, 2)],
                    "boundsExtentCm": [round(bounds.box_extent.x, 2), round(bounds.box_extent.y, 2), round(bounds.box_extent.z, 2)],
                }
            )

    # ------------------------------------------------------------------
    # 1b. Optional Static Meshes (e.g. high-res donor bare-clay & unmodified Stage-B GLB audit references)
    # ------------------------------------------------------------------
    for entry in manifest.get("staticMeshes", []):
        dest_folder = entry["destFolder"]
        asset_name = entry.get("assetName", "")
        src_str = str(entry["source"])
        is_gltf = src_str.lower().endswith((".glb", ".gltf"))
        pipe = _make_base_pipeline(
            import_materials=bool(entry.get("importMaterials", False)),
            flip_normal_green=bool(entry.get("flipNormalGreen", is_gltf)),
        )
        pipe.mesh_pipeline.import_skeletal_meshes = False
        pipe.mesh_pipeline.import_static_meshes = True
        if hasattr(pipe.common_meshes_properties, "force_all_mesh_as_type") and hasattr(
            unreal, "InterchangeForceMeshType"
        ):
            pipe.common_meshes_properties.force_all_mesh_as_type = unreal.InterchangeForceMeshType.IFMT_STATIC_MESH
        if entry.get("combineStaticMeshes", False):
            # UE 5.8 replaced deprecated `combine_static_meshes` bool with `combine_static_meshes_behavior` enum.
            if hasattr(pipe.mesh_pipeline, "combine_static_meshes_behavior"):
                beh_cur = pipe.mesh_pipeline.get_editor_property("combine_static_meshes_behavior")
                beh_cls = type(beh_cur)
                for cand in ("COMBINE_ALL", "ALL_STATIC_MESHES", "COMBINE_STATIC_MESHES", "ALL"):
                    if hasattr(beh_cls, cand):
                        pipe.mesh_pipeline.set_editor_property("combine_static_meshes_behavior", getattr(beh_cls, cand))
                        break
        if entry.get("importTextures", False) and pipe.material_pipeline.texture_pipeline is not None:
            pipe.material_pipeline.texture_pipeline.import_textures = True
        objs = _import_with_pipeline(src_str, dest_folder, pipe, destination_name=asset_name)
        st_meshes = [o for o in objs if isinstance(o, unreal.StaticMesh)]
        if not st_meshes and asset_name:
            direct = unreal.load_asset(f"{dest_folder.rstrip('/')}/{asset_name}")
            if isinstance(direct, unreal.StaticMesh):
                st_meshes = [direct]
        if not st_meshes:
            raise RuntimeError(f"No StaticMesh imported from {src_str} into {dest_folder}")
        # Save all companion textures & materials created in dest_folder alongside the StaticMesh(es)
        for dep_path in sorted(assets.list_assets(dest_folder, recursive=True)):
            dep_obj = unreal.load_asset(dep_path)
            if dep_obj is not None:
                assets.save_loaded_asset(dep_obj, False)
        for sm in st_meshes:
            assets.save_loaded_asset(sm, False)
            b = sm.get_bounds()
            receipt["staticMeshes"].append(
                {
                    "path": sm.get_path_name(),
                    "boundsOriginCm": [round(b.origin.x, 2), round(b.origin.y, 2), round(b.origin.z, 2)],
                    "boundsExtentCm": [round(b.box_extent.x, 2), round(b.box_extent.y, 2), round(b.box_extent.z, 2)],
                    "numMaterials": len(sm.static_materials) if hasattr(sm, "static_materials") else 0,
                }
            )

    # ------------------------------------------------------------------
    # 2. Standalone Animations bound onto the shared USkeleton
    # ------------------------------------------------------------------
    for entry in manifest.get("animations", []):
        dest_folder = entry["destFolder"]
        asset_name = entry.get("assetName", "")
        if "skeletonFromPrevious" in entry:
            target_skel = imported_skeletons[int(entry["skeletonFromPrevious"])]
        else:
            skeleton_path = entry["skeleton"]
            target_skel = unreal.load_asset(skeleton_path)
            if target_skel is None:
                raise RuntimeError(f"Animation target USkeleton not found: {skeleton_path}")

        pipe = _make_base_pipeline(import_materials=False)
        pipe.mesh_pipeline.import_skeletal_meshes = False
        csk = pipe.common_skeletal_meshes_and_animations_properties
        csk.import_only_animations = True
        csk.skeleton = target_skel
        csk.try_auto_select_skeleton = False
        pipe.animation_pipeline.import_animations = True
        pipe.animation_pipeline.import_bone_tracks = True

        objs = _import_with_pipeline(
            entry["source"],
            dest_folder,
            pipe,
            destination_name=asset_name,
        )
        anims = [o for o in objs if isinstance(o, unreal.AnimSequence)]
        if not anims and asset_name:
            direct = unreal.load_asset(f"{dest_folder.rstrip('/')}/{asset_name}")
            if isinstance(direct, unreal.AnimSequence):
                anims = [direct]
        if not anims:
            raise RuntimeError(f"No AnimSequence imported from {entry['source']} into {dest_folder}")
        for anim in anims:
            assets.save_loaded_asset(anim, False)
            receipt["animations"].append(
                {
                    "path": anim.get_path_name(),
                    "skeleton": anim.get_skeleton().get_path_name() if anim.get_skeleton() else None,
                    "playLengthSec": round(float(anim.get_play_length()), 4),
                }
            )

    # ------------------------------------------------------------------
    # 3. Calibrated PBR Textures (BC7 BaseColor / BC5 Normal / Linear Masks)
    # ------------------------------------------------------------------
    for entry in manifest.get("textures", []):
        src = Path(entry["source"]).resolve()
        if not src.is_file():
            raise FileNotFoundError(f"Texture file not found: {src}")
        dest_folder = entry["destFolder"]
        asset_name = entry.get("assetName") or src.stem
        kind = entry.get("kind", "baseColor")  # baseColor | normal | mask

        task = unreal.AssetImportTask()
        task.filename = src.as_posix()
        task.destination_path = dest_folder
        task.destination_name = asset_name
        task.replace_existing = True
        task.automated = True
        task.save = False
        tools.import_asset_tasks([task])

        tex_path = f"{dest_folder.rstrip('/')}/{asset_name}"
        tex = unreal.load_asset(tex_path)
        if not isinstance(tex, unreal.Texture2D):
            raise RuntimeError(f"Failed to import Texture2D at {tex_path}")

        if kind == "normal":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
            tex.set_editor_property("flip_green_channel", bool(entry.get("flipGreen", False)))
        elif kind == "mask":
            tex.set_editor_property("srgb", False)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        else:
            tex.set_editor_property("srgb", True)
            tex.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_BC7)

        assets.save_loaded_asset(tex, False)
        receipt["textures"].append(
            {
                "path": tex.get_path_name(),
                "kind": kind,
                "srgb": bool(tex.get_editor_property("srgb")),
                "compression": str(tex.get_editor_property("compression_settings")),
                "flipGreen": bool(tex.get_editor_property("flip_green_channel")),
            }
        )

    # ------------------------------------------------------------------
    # 4. Material Instances bound to the 6 shared Substrate Master Materials
    # ------------------------------------------------------------------
    for entry in manifest.get("materialInstances", []):
        dest_folder = entry["destFolder"]
        asset_name = entry["assetName"]
        parent_path = entry["parent"]
        parent = unreal.load_asset(parent_path)
        if parent is None:
            raise RuntimeError(f"Parent Master Material not found: {parent_path}")

        full_path = f"{dest_folder.rstrip('/')}/{asset_name}"
        if assets.does_asset_exist(full_path):
            mi = unreal.load_asset(full_path)
            mat_lib.clear_all_material_instance_parameters(mi)
        else:
            mi = tools.create_asset(
                asset_name,
                dest_folder,
                unreal.MaterialInstanceConstant,
                unreal.MaterialInstanceConstantFactoryNew(),
            )
        mat_lib.set_material_instance_parent(mi, parent)

        for pname, tex_path in entry.get("textures", {}).items():
            tex = unreal.load_asset(tex_path)
            if tex is None:
                raise RuntimeError(f"Texture parameter {pname} not found: {tex_path}")
            mat_lib.set_material_instance_texture_parameter_value(mi, pname, tex)

        for pname, sval in entry.get("scalars", {}).items():
            mat_lib.set_material_instance_scalar_parameter_value(mi, pname, float(sval))

        for pname, rgba in entry.get("vectors", {}).items():
            c = list(rgba) + [1.0] * (4 - len(rgba))
            mat_lib.set_material_instance_vector_parameter_value(
                mi, pname, unreal.LinearColor(float(c[0]), float(c[1]), float(c[2]), float(c[3]))
            )

        mat_lib.update_material_instance(mi)
        assets.save_loaded_asset(mi, False)

        # Optional post-bind onto already-imported skeletal meshes
        for bind in entry.get("assignToMeshes", []):
            skm = unreal.load_asset(bind["mesh"])
            if skm is None:
                raise RuntimeError(f"Target mesh for MI bind not found: {bind['mesh']}")
            mat_list = list(skm.get_editor_property("materials"))
            if "slot" in bind:
                slot_filter = str(bind["slot"])
            elif "slotIndex" in bind:
                slot_filter = str(bind["slotIndex"])
            else:
                slot_filter = "*"
            for idx, sk_mat in enumerate(mat_list):
                slot_name = str(sk_mat.get_editor_property("material_slot_name"))
                if slot_filter in ("*", slot_name, str(idx)):
                    sk_mat.set_editor_property("material_interface", mi)
                    mat_list[idx] = sk_mat
            skm.set_editor_property("materials", mat_list)
            assets.save_loaded_asset(skm, False)

        receipt["materialInstances"].append(
            {"path": mi.get_path_name(), "parent": parent.get_path_name()}
        )

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("IMPORT_CHARACTER_FAMILY_OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="JSON import manifest path")
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    parser.add_argument("--receipt", type=Path, help="JSON import receipt output path (outside Git)")
    args, _ = parser.parse_known_args()

    if _in_unreal():
        _ue_run_manifest(args.manifest, args.receipt)
        return 0

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_python, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    mutable_setting = _verify_mutable_eight_bone_config(studio_dir)
    receipt = args.receipt or (studio_dir / "import_receipt.json")
    log_path = studio_dir / "logs" / "import_character_family.log"
    rc = run_ue_python(
        engine,
        uproject,
        Path(__file__),
        ["--manifest", str(args.manifest.resolve()), "--receipt", str(receipt.resolve())],
        nullrhi=True,
        log_path=log_path,
        timeout_sec=600,
    )
    if rc != 0:
        raise SystemExit(f"import_character_family failed (rc={rc}). See {log_path}")
    data = json.loads(receipt.read_text(encoding="utf-8"))
    data["mutableBoneInfluences"] = mutable_setting
    receipt.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
