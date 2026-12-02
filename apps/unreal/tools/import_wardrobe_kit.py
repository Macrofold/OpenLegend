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
            bool(entry.get("lockLodEdges", True)),
            False,
        ):
            raise RuntimeError(f"configure_skeletal_mesh_lod_reduction failed for {asset_path}")
        if not skm_sub.regenerate_lod(skm, num_lods, True, False):
            raise RuntimeError(f"Final regenerate_lod failed for {asset_path}")
        assets.save_loaded_asset(skm, False)
        lc = int(skm_sub.get_lod_count(skm))
        verts = [int(skm_sub.get_num_verts(skm, i)) for i in range(lc)]
        morphs = [str(m) for m in skm.get_all_morph_target_names()]
        lod_receipts.append(
            {
                "path": skm.get_path_name(),
                "lodCount": lc,
                "vertsByLod": verts,
                "morphTargetCount": len(morphs),
                "remapMorphTargets": True,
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
        full_ca_path = f"{pkg_path}/{asset_name}"
        if assets.does_asset_exist(full_ca_path):
            assets.delete_asset(full_ca_path)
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
        cloth_receipts.append(
            {
                "path": ca.get_path_name(),
                "class": ca.get_class().get_name(),
                "simMesh": sim_skm.get_path_name(),
                "renderMesh": ren_skm.get_path_name(),
                "physicsAsset": phat.get_path_name() if phat else None,
                "renderMaterial": ren_mat.get_path_name() if ren_mat else None,
                "referenceBone": centry.get("referenceBone", "spine_05"),
                "maxDistanceScaleCm": float(centry.get("maxDistanceScaleCm", 42.0)),
            }
        )
    receipt["chaosClothAssets"] = cloth_receipts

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
    receipt = args.receipt or (studio_dir / "wardrobe_import_receipt.json")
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
