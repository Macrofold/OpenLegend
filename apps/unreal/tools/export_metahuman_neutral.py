#!/usr/bin/env python3
"""Export one frozen neutral adult UE 5.8 MetaHuman LOD0 base (Body + Head + full skeleton + DNA + FBX).

Used strictly once per anatomical base under OpenLegend's direct Path B workflow:
  1. Instantiates a clean `MetaHumanCharacter` in the external UE 5.8 studio project.
  2. Sets neutral adult constraints (height, masculine/feminine axis, neutral muscularity/fat).
  3. Exports native UE 5.8 `LOD0–LOD3` `Body` (with `ABP_Body_PostProcess` RBF `Pose Driver`
     and 342-bone `metahuman_base_skel` including 26 `*_twist_*` and 30-finger chains),
     `Head` (875-bone `Face_Archetype_Skeleton` + Eye/Teeth/Lash slots), `FullBody`, and `Body` DNA.
  4. Saves the persistent `.uasset` masters inside the external studio project AND exports
     matching `LOD0` `.fbx` files outside Git for deterministic Blender `LOD0` surface transfer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True


def _in_unreal() -> bool:
    try:
        import unreal  # noqa: F401
        return True
    except ImportError:
        return False


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _ue_export_neutral(cfg: dict) -> None:
    import unreal

    sub = unreal.get_editor_subsystem(unreal.MetaHumanCharacterEditorSubsystem)
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    tools = unreal.AssetToolsHelpers.get_asset_tools()
    skm_sub = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
    actor_sub = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)

    content_root = cfg["contentRoot"].rstrip("/")
    char_name = cfg["characterName"]
    out_dir = Path(cfg["outputDir"]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = Path(cfg["receiptPath"]).resolve()

    char_path = f"{content_root}/{char_name}"
    if assets.does_asset_exist(char_path):
        assets.delete_asset(char_path)
    mh = tools.create_asset(
        char_name,
        content_root,
        unreal.MetaHumanCharacter,
        unreal.MetaHumanCharacterFactoryNew(),
    )
    if mh is None:
        raise RuntimeError(f"Failed to create MetaHumanCharacter at {char_path}")

    if not sub.try_add_object_to_edit(mh):
        raise RuntimeError(f"Failed to open MetaHumanCharacter for edit: {char_path}")

    try:
        # Apply requested neutral parametric body constraints.
        constraint_targets: dict[str, float] = cfg.get("constraints", {})
        cons = list(sub.get_body_constraints(mh, False))
        applied_constraints: dict[str, float] = {}
        constraint_ranges: dict[str, dict[str, float]] = {}
        for c in cons:
            nm = str(c.get_editor_property("name"))
            constraint_ranges[nm] = {
                "min": round(float(c.get_editor_property("min_measurement")), 4),
                "max": round(float(c.get_editor_property("max_measurement")), 4),
            }
            if nm in constraint_targets:
                c.set_editor_property("is_active", True)
                c.set_editor_property("target_measurement", float(constraint_targets[nm]))
                applied_constraints[nm] = float(constraint_targets[nm])
            else:
                c.set_editor_property("is_active", False)
        sub.set_body_constraints(mh, cons)
        sub.commit_body_state(mh)
        assets.save_loaded_asset(mh, False)

        # Export native UE 5.8 LOD0 Body, Head, and FullBody Skeletal Meshes.
        geo_folder = f"{content_root}/Geometry"
        gparams = unreal.MetaHumanGeometryExportParams()
        gparams.set_editor_property("project_path", geo_folder)
        gparams.set_editor_property("head_skeletal_mesh", True)
        gparams.set_editor_property("body_skeletal_mesh", True)
        gparams.set_editor_property("full_body_skeletal_mesh", True)
        gparams.set_editor_property("overwrite_existing_assets", True)
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_geometry(mh, gparams)

        # Export Body DNA (external .dna + UE asset) for rig/RBF verification.
        dna_folder = f"{content_root}/DNA"
        dna_ext = out_dir / "dna"
        dna_ext.mkdir(parents=True, exist_ok=True)
        dparams = unreal.MetaHumanDNAExportParams()
        dparams.set_editor_property("project_path", dna_folder)
        dparams.set_editor_property("external_path", dna_ext.as_posix())
        dparams.set_editor_property("dna_head", False)
        dparams.set_editor_property("dna_body", True)
        dparams.set_editor_property("overwrite_existing_assets", True)
        unreal.MetaHumanCharacterExportBlueprintLibrary.export_dna(mh, dparams)
    finally:
        sub.remove_object_to_edit(mh)

    # Persist all exported geometry & DNA packages to disk in the external studio project.
    assets.save_directory(content_root, False, True)

    fbx_dir = out_dir / "fbx"
    fbx_dir.mkdir(parents=True, exist_ok=True)

    def _export_skm_fbx(skm_obj, fbx_path: Path) -> None:
        task = unreal.AssetExportTask()
        task.object = skm_obj
        task.filename = fbx_path.as_posix()
        task.automated = True
        task.prompt = False
        task.replace_identical = True
        task.write_empty_files = False
        opts = unreal.FbxExportOption()
        opts.set_editor_property("ascii", False)
        opts.set_editor_property("collision", False)
        opts.set_editor_property("level_of_detail", False)
        opts.set_editor_property("vertex_color", False)
        opts.set_editor_property("export_morph_targets", True)
        opts.set_editor_property("map_skeletal_motion_to_root", False)
        task.options = opts
        if not unreal.Exporter.run_asset_export_task(task):
            raise RuntimeError(f"FBX export failed for {skm_obj.get_path_name()} -> {fbx_path}")

    receipt: dict = {
        "characterAsset": mh.get_path_name(),
        "appliedConstraints": applied_constraints,
        "constraintRanges": constraint_ranges,
        "meshes": {},
        "dnaFiles": sorted(p.as_posix() for p in (out_dir / "dna").glob("*.dna")),
    }

    for asset_path in sorted(assets.list_assets(f"{content_root}/Geometry", recursive=True)):
        obj = unreal.load_asset(asset_path)
        if not isinstance(obj, unreal.SkeletalMesh):
            continue
        assets.save_loaded_asset(obj, False)
        short_name = obj.get_name()
        fbx_out = fbx_dir / f"{short_name}.fbx"
        _export_skm_fbx(obj, fbx_out)

        skel = obj.get_editor_property("skeleton")
        ppbp = obj.get_editor_property("post_process_anim_blueprint")
        lod_count = skm_sub.get_lod_count(obj)
        lod_verts = [skm_sub.get_num_verts(obj, i) for i in range(lod_count)]
        a = actor_sub.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0.0, 0.0, 0.0))
        a.skeletal_mesh_component.set_skinned_asset_and_update(obj, True)
        nb = a.skeletal_mesh_component.get_num_bones()
        bnames = [str(a.skeletal_mesh_component.get_bone_name(i)) for i in range(nb)]
        actor_sub.destroy_actor(a)

        twist_bones = [b for b in bnames if "twist" in b.lower()]
        finger_bones = [b for b in bnames if any(k in b.lower() for k in ("thumb", "index", "middle", "ring", "pinky"))]
        mats = [str(m.get_editor_property("material_slot_name")) for m in obj.get_editor_property("materials")]
        bnds = obj.get_imported_bounds()
        receipt["meshes"][short_name] = {
            "uassetPath": obj.get_path_name(),
            "skeleton": skel.get_path_name() if skel else None,
            "postProcessAnimBlueprint": str(ppbp) if ppbp else None,
            "lodCount": lod_count,
            "lodVerts": lod_verts,
            "boneCount": nb,
            "twistBoneCount": len(twist_bones),
            "fingerBoneCount": len(finger_bones),
            "materialSlots": mats,
            "boundsOriginCm": [round(bnds.origin.x, 3), round(bnds.origin.y, 3), round(bnds.origin.z, 3)],
            "boundsExtentCm": [round(bnds.box_extent.x, 3), round(bnds.box_extent.y, 3), round(bnds.box_extent.z, 3)],
            "fbxPath": fbx_out.as_posix(),
            "fbxBytes": fbx_out.stat().st_size,
            "fbxSha256": _sha256_file(fbx_out),
        }

    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("EXPORT_METAHUMAN_NEUTRAL_OK")


def main() -> int:
    if _in_unreal():
        import unreal

        args_path = Path(os.environ["OPEN_LEGEND_UE_ARGS_JSON"])
        cfg = json.loads(args_path.read_text(encoding="utf-8-sig"))
        try:
            _ue_export_neutral(cfg)
        finally:
            unreal.SystemLibrary.quit_editor()
        return 0

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--character-name", default="MH_NeutralMale", help="UE MetaHumanCharacter asset name")
    parser.add_argument(
        "--content-root",
        default="/Game/Characters/HumanMale/NeutralMaster",
        help="Destination UE Content folder inside external studio project",
    )
    parser.add_argument("--height-cm", type=float, default=178.0, help="Neutral height constraint in cm")
    parser.add_argument(
        "--masc-fem",
        type=float,
        default=-1.75,
        help="UE 5.8 MetaHuman Masculine/Feminine constraint value",
    )
    parser.add_argument("--muscularity", type=float, default=0.0, help="Neutral muscularity constraint value")
    parser.add_argument("--fat", type=float, default=0.0, help="Neutral fat constraint value")
    parser.add_argument("--output-dir", type=Path, help="External export directory (defaults under ue5-body-v1/neutral_master)")
    parser.add_argument("--engine", type=Path, help="UE 5.8.4 installation directory")
    parser.add_argument("--studio-dir", type=Path, help="External UE studio project folder (outside Git)")
    args = parser.parse_args()

    from studio_common import (
        resolve_asset_workspace,
        resolve_ue_engine,
        run_ue_editor_script,
        stage_studio_project,
    )

    engine = resolve_ue_engine(args.engine)
    ws = resolve_asset_workspace()
    studio_dir = args.studio_dir or (ws / "ue5-body-v1" / "studio_project")
    uproject = stage_studio_project(studio_dir, include_cpp_source=False)
    out_dir = (args.output_dir or (ws / "ue5-body-v1" / "neutral_master")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    receipt_path = out_dir / "neutral_master_manifest.json"
    cfg_path = out_dir / "export_args.json"
    cfg = {
        "characterName": args.character_name,
        "contentRoot": args.content_root,
        "outputDir": out_dir.as_posix(),
        "receiptPath": receipt_path.as_posix(),
        "constraints": {
            "Height": args.height_cm,
            "Masculine/Feminine": args.masc_fem,
            "Muscularity": args.muscularity,
            "Fat": args.fat,
        },
    }
    cfg_path.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    log_path = studio_dir / "logs" / f"export_metahuman_{args.character_name}.log"
    rc = run_ue_editor_script(engine, uproject, Path(__file__), cfg_path, log_path=log_path)
    if not receipt_path.is_file():
        raise SystemExit(f"export_metahuman_neutral failed (rc={rc}). See {log_path}")
    print(receipt_path.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
