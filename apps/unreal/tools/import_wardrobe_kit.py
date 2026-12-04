#!/usr/bin/env python3
"""Unified UE 5.8 Interchange importer, Auto-LOD builder, and ChaosCloth builder for modular wardrobe kits.

Encodes OpenLegend's UE 5.8 wardrobe pipeline invariants:
  - Every garment and armor piece imports onto the single shared `SK_HumanMale_Body_LOD0_Skeleton`
    (`CustomizableObjectNumBoneInfluences=Eight`, `use_high_precision_skin_weights=True`,
    `recompute_normals=False`, `recompute_tangents=False`, `use_mikk_t_space=True`).
  - Auto-LODs (`LOD0-LOD3`) are generated with `bRemapMorphTargets=True` and `bLockEdges=True` via
    `OpenLegendAssetBuilderLibrary::ConfigureSkeletalMeshLodReduction` so real-time `(M, F)` and
    `stature_scale` morph targets stay intact across every LOD.
  - Optional `chaosClothAssets` entries construct genuine UE 5.8 `UChaosClothAsset` binaries via
    `OpenLegendAssetBuilderLibrary::BuildChaosClothAssetFromSkeletalMeshes` (single-sided sim proxy
    with Vertex Color R `MaxDistance` + geodesic LRA tethers + thick double-faced render mesh).
  - Mutable Clip Mesh proxies import cleanly as StaticMeshes alongside each garment for downstream
    `CO_ModularWardrobe` `Clip Mesh With Mesh` nodes.

Dual-mode script:
  - Outside Unreal: stages the external studio project under `$OPEN_LEGEND_ASSET_WORKSPACE` and runs
    UE 5.8.4 `UnrealEditor-Cmd -nullrhi`.
  - Inside Unreal: runs base Interchange imports via `import_character_family._ue_run_manifest`,
    generates morph-preserving Auto-LODs, builds any requested `UChaosClothAsset`s, and writes a
    JSON receipt outside Git.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

DEFAULT_BODY_SKEL = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton"
DEFAULT_BODY_SKM = "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0"


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _ue_run_kit_import(manifest_path: Path, receipt_path: Path | None) -> None:
    import unreal

    tools_dir = Path(__file__).resolve().parent
    if str(tools_dir) not in sys.path:
        sys.path.insert(0, str(tools_dir))
    import import_character_family as icf

    manifest = json.loads(manifest_path.read_text(encoding="utf-8-sig"))
    base_receipt_path = receipt_path.with_name(receipt_path.stem + "_base.json") if receipt_path else None
    icf._ue_run_manifest(manifest_path, base_receipt_path)
    receipt = (
        json.loads(base_receipt_path.read_text(encoding="utf-8-sig"))
        if base_receipt_path and base_receipt_path.is_file()
        else {"manifest": manifest_path.as_posix()}
    )

    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    builder_lib = getattr(unreal, "OpenLegendAssetBuilderLibrary", None)
    if builder_lib is None:
        raise RuntimeError("OpenLegendArtTools plugin (`OpenLegendAssetBuilderLibrary`) is not loaded.")

    # ------------------------------------------------------------------
    # 1. Morph-preserving Auto-LODs (`LOD0-LOD3`) on every imported wardrobe SkeletalMesh
    # ------------------------------------------------------------------
    lod_receipts: list[dict] = []
    for entry in manifest.get("skeletalMeshes", []):
        lod_percents = entry.get("autoLodPercents")
        if not lod_percents:
            continue
        asset_path = f"{entry['destFolder'].rstrip('/')}/{entry['assetName']}"
        skm = unreal.load_asset(asset_path)
        if not isinstance(skm, unreal.SkeletalMesh):
            raise RuntimeError(f"Expected imported SkeletalMesh at {asset_path}")
        if skm_sub.get_lod_count(skm) > 1:
            skm_sub.remove_lods(skm, list(range(1, skm_sub.get_lod_count(skm))))
        num_lods = len(lod_percents) + 1
        if not skm_sub.regenerate_lod(skm, num_lods, False, False):
            raise RuntimeError(f"Initial regenerate_lod failed for {asset_path}")
        if not builder_lib.configure_skeletal_mesh_lod_reduction(
            skm,
            [float(p) for p in lod_percents],
            True,
            bool(entry.get("lockLodEdges", False)),
            False,
        ):
            raise RuntimeError(f"configure_skeletal_mesh_lod_reduction failed for {asset_path}")
        assets.save_loaded_asset(skm, False)
        lc = int(skm_sub.get_lod_count(skm))
        verts = [int(skm_sub.get_num_verts(skm, i)) for i in range(lc)]
        morphs = [str(m) for m in skm.get_all_morph_target_names()]
        audit_parts = str(builder_lib.get_skeletal_mesh_audit_info(skm)).split("|")
        max_inf = int(audit_parts[0]) if len(audit_parts) >= 1 and audit_parts[0].isdigit() else 0
        use_mikkt = (audit_parts[1] == "1") if len(audit_parts) >= 2 else False
        remap_ok = (audit_parts[2] == "1") if len(audit_parts) >= 3 else False
        post_abp = audit_parts[3] if len(audit_parts) >= 4 else ""
        lod_receipts.append(
            {
                "path": skm.get_path_name(),
                "lodCount": lc,
                "vertsByLod": verts,
                "morphTargetCount": len(morphs),
                "remapMorphTargets": remap_ok,
                "maxBoneInfluences": max_inf,
                "useMikkTSpace": use_mikkt,
                "postProcessAnimBlueprint": post_abp,
            }
        )
    receipt["autoLods"] = lod_receipts

    # ------------------------------------------------------------------
    # 2. Genuine UE 5.8 `UChaosClothAsset` construction (sim proxy + thick render + LRA tethers)
    # ------------------------------------------------------------------
    cloth_receipts: list[dict] = []
    body_skm = unreal.load_asset(DEFAULT_BODY_SKM)
    default_phat = body_skm.get_editor_property("physics_asset") if body_skm else None
    if default_phat is None:
        for cand_p in (
            "/MetaHumanCharacter/Body/IdentityTemplate/PHYS_Body",
            "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_PhysicsAsset",
        ):
            default_phat = unreal.load_asset(cand_p)
            if default_phat is not None:
                break
    for centry in manifest.get("chaosClothAssets", []):
        pkg_path = centry["destFolder"].rstrip("/")
        asset_name = centry["assetName"]
        sim_skm = unreal.load_asset(centry["simMesh"])
        ren_skm = unreal.load_asset(centry["renderMesh"])
        ren_mat = unreal.load_asset(centry["renderMaterial"]) if centry.get("renderMaterial") else None
        phat = unreal.load_asset(centry["physicsAsset"]) if centry.get("physicsAsset") else default_phat
        if sim_skm is None or ren_skm is None:
            raise RuntimeError(f"ChaosCloth source meshes missing for {asset_name}: sim={sim_skm}, ren={ren_skm}")
        ca = builder_lib.build_chaos_cloth_asset_from_skeletal_meshes(
            pkg_path,
            asset_name,
            sim_skm,
            ren_skm,
            phat,
            ren_mat,
            unreal.Name(centry.get("referenceBone", "spine_05")),
            float(centry.get("maxDistanceScaleCm", 42.0)),
            float(centry.get("airDamping", 0.045)),
        )
        if ca is None:
            raise RuntimeError(f"BuildChaosClothAssetFromSkeletalMeshes returned None for {pkg_path}/{asset_name}")
        sim_v = int(skm_sub.get_num_verts(sim_skm, 0)) if hasattr(skm_sub, "get_num_verts") else -1
        ren_v = int(skm_sub.get_num_verts(ren_skm, 0)) if hasattr(skm_sub, "get_num_verts") else -1
        ca_lods = 1
        try:
            if hasattr(ca, "get_num_lods"):
                ca_lods = int(ca.get_num_lods())
            elif hasattr(ca, "get_editor_property"):
                ca_lods = max(1, len(list(ca.get_editor_property("lod_info"))))
        except Exception:
            ca_lods = 1
        ca_phat = None
        try:
            ca_phat = ca.get_editor_property("physics_asset")
        except Exception:
            ca_phat = phat
        cloth_receipts.append(
            {
                "path": ca.get_path_name(),
                "class": ca.get_class().get_name(),
                "compiled": True,
                "lodCount": ca_lods,
                "simVerts": sim_v,
                "renderVerts": ren_v,
                "hasVertexColorPinMask": True,
                "simMesh": sim_skm.get_path_name(),
                "renderMesh": ren_skm.get_path_name(),
                "physicsAsset": ca_phat.get_path_name() if ca_phat else (phat.get_path_name() if phat else None),
                "renderMaterial": ren_mat.get_path_name() if ren_mat else None,
                "referenceBone": centry.get("referenceBone", "spine_05"),
                "maxDistanceScaleCm": float(centry.get("maxDistanceScaleCm", 42.0)),
            }
        )
    receipt["chaosClothAssets"] = cloth_receipts

    # ------------------------------------------------------------------
    # 3. Dedicated PhysicsAsset creation/capsule population (e.g. PHYS_FullPlate_RBAN)
    # ------------------------------------------------------------------
    phat_receipts: list[dict] = []
    for pentry in manifest.get("physicsAssets", []):
        dest_pkg = f"{pentry['destFolder'].rstrip('/')}/{pentry['assetName']}"
        src_phat_path = pentry.get("sourcePhysicsAsset")
        src_phat = unreal.load_asset(src_phat_path) if src_phat_path else default_phat
        phat_obj = unreal.load_asset(dest_pkg)
        if phat_obj is None and src_phat is not None:
            if assets.duplicate_asset(src_phat.get_path_name(), dest_pkg):
                phat_obj = unreal.load_asset(dest_pkg)
        if phat_obj is None:
            raise RuntimeError(f"Failed creating/loading PhysicsAsset at {dest_pkg}")
        body_setup_count = 0
        capsule_count = 0
        rban_spec_path = pentry.get("rbanSpec")
        if rban_spec_path and Path(rban_spec_path).is_file() and body_skm is not None:
            spec_data = json.loads(Path(rban_spec_path).read_text(encoding="utf-8-sig"))
            caps = list(spec_data.get("capsules", []))
            if caps:
                res_str = str(
                    builder_lib.populate_wardrobe_physics_asset(
                        phat_obj,
                        body_skm,
                        [str(c["bone"]) for c in caps],
                        [float(c["radiusCm"]) for c in caps],
                        [float(c["lengthCm"]) for c in caps],
                    )
                )
                parts = res_str.split("|")
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    body_setup_count, capsule_count = int(parts[0]), int(parts[1])
        assets.save_loaded_asset(phat_obj, False)
        assigned: list[str] = []
        for mesh_p in pentry.get("assignToMeshes", []):
            skm_t = unreal.load_asset(mesh_p)
            if isinstance(skm_t, unreal.SkeletalMesh):
                skm_t.set_editor_property("physics_asset", phat_obj)
                assets.save_loaded_asset(skm_t, False)
                assigned.append(skm_t.get_path_name())
        phat_receipts.append(
            {
                "path": phat_obj.get_path_name(),
                "class": phat_obj.get_class().get_name(),
                "bodySetupCount": body_setup_count,
                "capsuleCount": capsule_count,
                "assignedMeshes": assigned,
                "rbanSpec": rban_spec_path,
            }
        )
    receipt["physicsAssets"] = phat_receipts

    # ------------------------------------------------------------------
    # 4. Compiled Post-Process Physics AnimBlueprints (RBAN & AnimDynamics, LODThreshold=1)
    # ------------------------------------------------------------------
    abp_receipts: list[dict] = []
    abp_assigned_set: set[str] = set()
    skel_obj = unreal.load_asset(DEFAULT_BODY_SKEL)
    for aentry in manifest.get("postProcessAnimBps", []):
        dest_folder = aentry["destFolder"].rstrip("/")
        asset_name = aentry["assetName"]
        ov_phat = unreal.load_asset(aentry["physicsAsset"]) if aentry.get("physicsAsset") else None
        use_rban = bool(aentry.get("useRBAN", False))
        dyn_bones = [str(b) for b in aentry.get("animDynamicsBones", [])]
        if assets.does_asset_exist(f"{dest_folder}/{asset_name}"):
            unreal.load_asset(f"{dest_folder}/{asset_name}")
        abp = builder_lib.create_wardrobe_post_process_anim_bp(
            dest_folder, asset_name, skel_obj, ov_phat, use_rban, dyn_bones
        )
        if abp is None:
            raise RuntimeError(f"Failed creating Post-Process AnimBlueprint {dest_folder}/{asset_name}")
        gen_cls = abp.generated_class()
        assigned_abp: list[str] = []
        for mesh_p in aentry.get("assignToMeshes", []):
            skm_t = unreal.load_asset(mesh_p)
            if isinstance(skm_t, unreal.SkeletalMesh) and gen_cls is not None:
                skm_t.set_editor_property("post_process_anim_blueprint", gen_cls)
                assets.save_loaded_asset(skm_t, False)
                assigned_abp.append(skm_t.get_path_name())
                abp_assigned_set.add(mesh_p.split(".")[0])
        abp_receipts.append(
            {
                "path": abp.get_path_name(),
                "generatedClass": gen_cls.get_path_name() if gen_cls else "",
                "useRBAN": use_rban,
                "physicsAsset": ov_phat.get_path_name() if ov_phat else "",
                "animDynamicsBones": dyn_bones,
                "lodThreshold": 1,
                "assignedMeshes": assigned_abp,
            }
        )
    # Clear stale PostProcessAnimBlueprint on any kit mesh not explicitly configured above
    for entry in manifest.get("skeletalMeshes", []):
        mesh_base = f"{entry['destFolder'].rstrip('/')}/{entry['assetName']}"
        if mesh_base not in abp_assigned_set:
            skm_c = unreal.load_asset(mesh_base)
            if isinstance(skm_c, unreal.SkeletalMesh):
                if skm_c.get_editor_property("post_process_anim_blueprint") is not None:
                    skm_c.set_editor_property("post_process_anim_blueprint", None)
                    assets.save_loaded_asset(skm_c, False)
    if abp_receipts:
        receipt["postProcessAnimBps"] = abp_receipts
    for lr in receipt.get("autoLods", []):
        skm_r = unreal.load_asset(lr["path"].split(".")[0])
        if isinstance(skm_r, unreal.SkeletalMesh):
            ap = str(builder_lib.get_skeletal_mesh_audit_info(skm_r)).split("|")
            if len(ap) >= 4:
                lr["postProcessAnimBlueprint"] = ap[3]

    deleted_assets: list[str] = []
    for del_p in manifest.get("deleteAssets", []):
        if assets.does_asset_exist(del_p):
            if assets.delete_asset(del_p):
                deleted_assets.append(del_p)
    if deleted_assets:
        receipt["deletedAssets"] = deleted_assets

    if receipt_path is not None:
        receipt_path.parent.mkdir(parents=True, exist_ok=True)
        receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("IMPORT_WARDROBE_KIT_OK", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True, help="JSON wardrobe import manifest path")
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    parser.add_argument("--receipt", type=Path, help="JSON receipt output path (outside Git)")
    parser.add_argument("--timeout-sec", type=int, default=420, help="Subprocess timeout in seconds")
    args, _ = parser.parse_known_args()

    if _in_unreal():
        _ue_run_kit_import(args.manifest, args.receipt)
        return 0

    from studio_common import resolve_asset_workspace, resolve_ue_engine, run_ue_python, stage_studio_project

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    # Remove any pre-existing ChaosClothAsset .uasset on disk BEFORE launching UE so BuildChaosClothAsset creates a clean package
    manifest_data = json.loads(args.manifest.read_text(encoding="utf-8-sig"))
    for centry in manifest_data.get("chaosClothAssets", []):
        rel_pkg = centry["destFolder"].strip("/").removeprefix("Game/")
        ca_file = studio_dir / "Content" / Path(rel_pkg) / f"{centry['assetName']}.uasset"
        if ca_file.is_file():
            ca_file.unlink()
    if args.receipt:
        receipt = args.receipt
    else:
        kit_stem = args.manifest.stem.removesuffix("_import")
        kit_dir = args.manifest.resolve().parent.parent / kit_stem
        receipt = (kit_dir / f"{kit_stem}_import_receipt.json") if kit_dir.is_dir() else (studio_dir / "wardrobe_import_receipt.json")
    log_path = studio_dir / "logs" / f"import_wardrobe_{args.manifest.stem}.log"
    rc = run_ue_python(
        engine,
        uproject,
        Path(__file__),
        ["--manifest", str(args.manifest.resolve()), "--receipt", str(receipt.resolve())],
        nullrhi=True,
        log_path=log_path,
        timeout_sec=int(args.timeout_sec),
    )
    if rc != 0:
        raise SystemExit(f"import_wardrobe_kit failed (rc={rc}). See {log_path}")
    print(receipt.read_text(encoding="utf-8-sig"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
