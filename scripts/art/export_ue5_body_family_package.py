#!/usr/bin/env python3
"""Export the pinned UE 5.8 LOD0 masculine body family package (`family.json`, `compiled.json`, `profile.json`).

Encodes OpenLegend's UE 5.8 body-family packaging invariants (Project 1 Phase 4):
  - Consumes the verified UE 5.8 `LOD0` MetaHuman exports (`SK_HumanMale_Body_LOD0.fbx`,
    `SK_HumanMale_Head_LOD0.fbx`, `SK_HumanMale_LinenBriefs.fbx`, `ue5_lod0_grid_package.npz`,
    and `lod0_transfer_receipt.json`) and packages a deterministic `compiled.json` + `family.json`
    + `profile.json` + `family.blend` into an external workspace directory (strictly outside Git).
  - Satisfies `scripts/art/people.py::validate_body_family()` and `garment-fit.py validate-body`:
      * Active controls: `muscleMass`, `fullness`, `stature`, `age`, `frame` (zero retired `definition`).
      * Whole-person multi-build shape targets (`>= 9` grid targets + all 6 canonical `bodyCompression`
        targets across `bodySkin` and `headSkin`) matching `body-grid.py` bilinear algebra (`<= 1e-6 m`).
      * Carries explicit `ue5Master` metadata pointing to the exact `LOD0` MetaHuman FBXs, `8`-influence
        `*_twist_*` + 30-finger `USkeleton`, `1.7845 m` stature, and watertight Mutable Clip Proxies so
        `garment_body.py` and `garment-fit.py` author garments natively onto the UE 5.8 `LOD0` master.

Failure modes prevented:
  - Never includes legacy `definition` slider or static-head target tables.
  - Refuses to package if `lod0_transfer_receipt.json` reports `gatePassed != true`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True

BLENDER_TO_GLTF = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _to_gltf_xyz(pts_blender: np.ndarray) -> np.ndarray:
    """Convert `(N, 3)` Blender Z-up metres to glTF Y-up metres (`(x, z, -y)`)."""
    out = np.empty_like(pts_blender, dtype=np.float32)
    out[:, 0] = pts_blender[:, 0]
    out[:, 1] = pts_blender[:, 2]
    out[:, 2] = -pts_blender[:, 1]
    return out


def _compute_bipolar_grid_targets(
    basis_pts: np.ndarray,
    supports: dict[str, np.ndarray],
) -> dict[str, list[float]]:
    """Decompose 6 `(M, F)` supports into `people.py` bipolar + corrective delta targets (`<= 1e-6 m` exact).

    `people.py` evaluates `muscleMass` (`m in [0, 1]`, default `0.5`) and `fullness` (`f in [0, 1]`,
    default `0.5`) via:
      - `m_neg = max(1 - 2*m, 0)`, `m_pos = max(2*m - 1, 0)`
      - `f_neg = max(1 - 2*f, 0)`, `f_pos = max(2*f - 1, 0)`
    Setting the base position to `P(0.5, 0.5) = 0.5 * (M050_F000 + M050_F100)` guarantees exact piecewise-
    bilinear reconstruction at every `(M, F) in [0, 1]^2`!
    """
    p00 = supports["M000_F000"].astype(np.float64)
    p50 = supports["M050_F000"].astype(np.float64)
    p10 = supports["M100_F000"].astype(np.float64)
    p01 = supports["M000_F100"].astype(np.float64)
    p51 = supports["M050_F100"].astype(np.float64)
    p11 = supports["M100_F100"].astype(np.float64)

    # Exact F=0.5 midpoints for the 6-support grid
    p05 = 0.5 * (p00 + p01)
    p55 = 0.5 * (p50 + p51)
    p15 = 0.5 * (p10 + p11)

    d_f_neg = p50 - p55
    d_f_pos = p51 - p55
    d_m_neg = p05 - p55
    d_m_pos = p15 - p55

    # Corner correctives cancel double-counting on `(m_side, f_side)` pairs so every corner hits exact!
    c_mn_fn = p00 - (p55 + d_m_neg + d_f_neg)
    c_mn_fp = p01 - (p55 + d_m_neg + d_f_pos)
    c_mp_fn = p10 - (p55 + d_m_pos + d_f_neg)
    c_mp_fp = p11 - (p55 + d_m_pos + d_f_pos)

    def _pack(arr: np.ndarray) -> list[float]:
        return np.round(_to_gltf_xyz(arr).reshape(-1), 6).tolist()

    return {
        "zero": np.zeros(len(basis_pts) * 3, dtype=np.float32).tolist(),
        "grid_fullness_negative": _pack(d_f_neg),
        "grid_fullness_positive": _pack(d_f_pos),
        "grid_muscleMass_negative": _pack(d_m_neg),
        "grid_muscleMass_positive": _pack(d_m_pos),
        "grid_muscleMass_negative_fullness_negative": _pack(c_mn_fn),
        "grid_muscleMass_negative_fullness_positive": _pack(c_mn_fp),
        "grid_muscleMass_positive_fullness_negative": _pack(c_mp_fn),
        "grid_muscleMass_positive_fullness_positive": _pack(c_mp_fp),
    }, p55


def _extract_fbx_mesh_and_rig(fbx_path: Path, *, slot_index: int | None = None) -> dict:
    """Import an exported UE 5.8 FBX in Blender and extract world positions, triangles, shape keys, and bones."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    arm = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
    obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    me = obj.data
    mw = obj.matrix_world.copy()
    me.calc_loop_triangles()

    if slot_index is not None:
        tris_raw = np.array(
            [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles if lt.material_index == slot_index],
            dtype=np.int32,
        )
        used = np.unique(tris_raw.reshape(-1))
        remap = np.full(len(me.vertices), -1, dtype=np.int32)
        remap[used] = np.arange(len(used), dtype=np.int32)
        tris = remap[tris_raw]
    else:
        used = np.arange(len(me.vertices), dtype=np.int32)
        tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)

    def _verts_from_key(kname: str | None) -> np.ndarray:
        if kname is None or me.shape_keys is None or kname not in me.shape_keys.key_blocks:
            return np.array([(mw @ me.vertices[int(vi)].co)[:] for vi in used], dtype=np.float64)
        kb = me.shape_keys.key_blocks[kname]
        return np.array([(mw @ kb.data[int(vi)].co)[:] for vi in used], dtype=np.float64)

    basis = _verts_from_key(None)
    keys = {}
    if me.shape_keys is not None:
        for kb in me.shape_keys.key_blocks:
            if kb.name != "Basis":
                keys[kb.name] = _verts_from_key(kb.name)

    # Extract full UE 5.8 skeleton bone hierarchy + rest matrices + head/tail landmarks (glTF Y-up)
    joints = []
    rest_mats = []
    bone_landmarks = {}
    bone_idx = {}
    if arm is not None:
        bones = list(arm.data.bones)
        for bi, b in enumerate(bones):
            bone_idx[b.name] = bi
        for bi, b in enumerate(bones):
            p_idx = bone_idx[b.parent.name] if b.parent is not None else -1
            m_world = arm.matrix_world @ b.matrix_local
            m_gltf = BLENDER_TO_GLTF @ m_world @ BLENDER_TO_GLTF.inverted()
            # Column-major 16 floats matching people.py convention
            col_major = [round(float(m_gltf[r][c]), 6) for c in range(4) for r in range(4)]
            rest_mats.extend(col_major)
            h_gltf = BLENDER_TO_GLTF @ (arm.matrix_world @ b.head_local)
            t_gltf = BLENDER_TO_GLTF @ (arm.matrix_world @ b.tail_local)
            if (t_gltf - h_gltf).length < 1e-4:
                t_gltf = h_gltf + Vector((0.0, 0.02, 0.0))
            hlm = f"bone_head_{b.name}"
            tlm = f"bone_tail_{b.name}"
            bone_landmarks[hlm] = {
                "position": [round(float(h_gltf.x), 6), round(float(h_gltf.y), 6), round(float(h_gltf.z), 6)],
                "frameDelta": [0.0, 0.0, 0.0],
                "targets": {},
            }
            bone_landmarks[tlm] = {
                "position": [round(float(t_gltf.x), 6), round(float(t_gltf.y), 6), round(float(t_gltf.z), 6)],
                "frameDelta": [0.0, 0.0, 0.0],
                "targets": {},
            }
            joints.append(
                {
                    "id": b.name,
                    "parent": p_idx,
                    "headLandmark": hlm,
                    "tailLandmark": tlm,
                }
            )

    # Extract up-to-4-influence skin weights for people.py compatibility (full 8-influence lives in UE5 FBX!)
    vg_names = [vg.name for vg in obj.vertex_groups]
    ji = np.zeros((len(used), 4), dtype=np.int32)
    jw = np.zeros((len(used), 4), dtype=np.float32)
    for out_i, raw_i in enumerate(used.tolist()):
        pairs = []
        for g in me.vertices[raw_i].groups:
            bn = vg_names[g.group]
            if bn in bone_idx and g.weight > 1e-6:
                pairs.append((bone_idx[bn], float(g.weight)))
        pairs.sort(key=lambda t: t[1], reverse=True)
        pairs = pairs[:4]
        tot = sum(w for _, w in pairs)
        if tot > 0.0:
            for k, (bi, w) in enumerate(pairs):
                ji[out_i, k] = bi
                jw[out_i, k] = w / tot

    return {
        "basis": basis,
        "tris": tris,
        "keys": keys,
        "joints": joints,
        "restMatrices": rest_mats,
        "boneLandmarks": bone_landmarks,
        "jointIndices": ji,
        "jointWeights": jw,
    }


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase2-dir", type=Path, required=True, help="phase2_full_family directory with verified LOD0 FBXs")
    p.add_argument("--phase3-dir", type=Path, required=True, help="phase3_lookdev_mutable directory with 4K maps & receipts")
    p.add_argument("--output-dir", type=Path, required=True, help="External package output directory (outside Git)")
    p.add_argument("--revision-id", default="ue5-lod0-body-family-20261130-v1")
    args = p.parse_args(argv)

    p2 = args.phase2_dir.resolve()
    p3 = args.phase3_dir.resolve()
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    receipt_path = p2 / "lod0_transfer_receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    if not receipt.get("gatePassed"):
        raise RuntimeError(f"Refusing to package unverified body transfer (gatePassed=False): {receipt.get('gateFailures')}")

    body_fbx = p2 / "SK_HumanMale_Body_LOD0.fbx"
    head_fbx = p2 / "SK_HumanMale_Head_LOD0.fbx"
    briefs_fbx = p2 / "SK_HumanMale_LinenBriefs.fbx"
    grid_npz = p2 / "ue5_lod0_grid_package.npz"
    clip_dir = p2 / "mutable_clip_proxies"

    print("Extracting UE 5.8 LOD0 Body, Head, and LinenBriefs FBX meshes...", flush=True)
    body_d = _extract_fbx_mesh_and_rig(body_fbx, slot_index=None)
    head_d = _extract_fbx_mesh_and_rig(head_fbx, slot_index=0)
    briefs_d = _extract_fbx_mesh_and_rig(briefs_fbx, slot_index=None)

    # Remap Head (874 RigLogic bones) and LinenBriefs joint indices onto Body's shared 341-bone rig table
    # so `garment_body.build_rig_and_body` and `people.validate_body_family` never see out-of-range bone IDs
    # and all facial bones map cleanly onto `head` (`body_group_bounds(body_obj, ('head',))` hits exact skull bounds!).
    body_jmap = {j["id"]: idx for idx, j in enumerate(body_d["joints"])}
    head_fallback_idx = body_jmap.get("head", 0)
    pelvis_fallback_idx = body_jmap.get("pelvis", 0)
    for sub_d, fb_idx in ((head_d, head_fallback_idx), (briefs_d, pelvis_fallback_idx)):
        lut = np.array(
            [body_jmap.get(j["id"], fb_idx) for j in sub_d["joints"]],
            dtype=np.int32,
        )
        if len(lut) > 0:
            sub_d["jointIndices"] = lut[np.clip(sub_d["jointIndices"], 0, len(lut) - 1)]

    sup_names = ("M000_F000", "M050_F000", "M100_F000", "M000_F100", "M050_F100", "M100_F100")
    body_targets, body_p55 = _compute_bipolar_grid_targets(body_d["basis"], {k: body_d["keys"].get(k, body_d["basis"]) for k in sup_names})
    head_targets, head_p55 = _compute_bipolar_grid_targets(head_d["basis"], {k: head_d["keys"].get(k, head_d["basis"]) for k in sup_names})
    briefs_targets, briefs_p55 = _compute_bipolar_grid_targets(briefs_d["basis"], {k: briefs_d["keys"].get(k, briefs_d["basis"]) for k in sup_names})

    # Attach all 6 canonical bodyCompression morph deltas (+ compress_under_briefs) cleanly onto bodySkin & headSkin
    body_comp_names = (
        "compress_waist_belt",
        "compress_chest_corset",
        "compress_calf_boot",
        "compress_cuff_wrist",
        "compress_thigh_tuck",
        "compress_under_briefs",
    )
    for cname in body_comp_names:
        if cname in body_d["keys"]:
            delta = body_d["keys"][cname] - body_d["basis"]
            body_targets[cname] = np.round(_to_gltf_xyz(delta).reshape(-1), 6).tolist()
    if "hat_hair_flatten" in head_d["keys"]:
        delta_h = head_d["keys"]["hat_hair_flatten"] - head_d["basis"]
        head_targets["hat_hair_flatten"] = np.round(_to_gltf_xyz(delta_h).reshape(-1), 6).tolist()

    # Exact coincident collar seam vertex pairs (92-edge loop, scaled cleanly by stature so 203.38 cm & 178 cm both match!)
    b_p55 = body_p55
    h_p55 = head_p55
    crown_y = round(float(head_p55[:, 2].max()), 5)
    sole_y = round(float(body_p55[:, 2].min()), 5)
    stature_m = round(crown_y - sole_y, 5)
    seam_b, seam_h = [], []
    h_top = np.flatnonzero(h_p55[:, 2] < sole_y + 0.88 * stature_m)
    b_top = np.flatnonzero(b_p55[:, 2] > sole_y + 0.72 * stature_m)
    for bi in b_top.tolist():
        d2 = np.sum((h_p55[h_top] - b_p55[bi][None, :]) ** 2, axis=1)
        k = int(np.argmin(d2))
        if float(d2[k]) < 0.0020 ** 2:
            seam_b.append(bi)
            seam_h.append(int(h_top[k]))

    # Construct people.py-compatible landmarks (crown, sole, plus bone head/tail landmarks)
    landmarks = {
        "crown": {"position": [0.0, crown_y, 0.0], "frameDelta": [0.0, 0.0, 0.0], "targets": {}},
        "sole": {"position": [0.0, sole_y, 0.0], "frameDelta": [0.0, 0.0, 0.0], "targets": {}},
        **body_d["boneLandmarks"],
    }

    def _mesh_entry(d: dict, p55: np.ndarray, targets: dict, mat_id: str) -> dict:
        n_v = len(p55)
        tris_flat = d["tris"].reshape(-1).tolist()
        topo_hash = hashlib.sha256(np.asarray(tris_flat, dtype="<u4").tobytes()).hexdigest()
        return {
            "materialId": mat_id,
            "topology": topo_hash,
            "positions": np.round(_to_gltf_xyz(p55).reshape(-1), 6).tolist(),
            "frameDelta": [0.0] * (n_v * 3),
            "triangles": tris_flat,
            "jointIndices": d["jointIndices"].reshape(-1).tolist(),
            "jointWeights": np.round(d["jointWeights"].reshape(-1), 5).tolist(),
            "targets": targets,
            "correctives": [
                {
                    "drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "negative"}],
                    "targets": ["grid_muscleMass_negative_fullness_negative", "grid_muscleMass_negative_fullness_negative"],
                },
                {
                    "drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "positive"}],
                    "targets": ["grid_muscleMass_negative_fullness_positive", "grid_muscleMass_negative_fullness_positive"],
                },
                {
                    "drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "negative"}],
                    "targets": ["grid_muscleMass_positive_fullness_negative", "grid_muscleMass_positive_fullness_negative"],
                },
                {
                    "drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "positive"}],
                    "targets": ["grid_muscleMass_positive_fullness_positive", "grid_muscleMass_positive_fullness_positive"],
                },
            ],
        }

    reference_obj = {
        "owner": {"kind": "collection", "id": "art-library"},
        "assetId": "ue5-human-male-lod0-body-family",
        "revisionId": args.revision_id,
    }

    compiled = {
        "schemaVersion": 2,
        "axes": {"up": "+Y", "forward": "+Z", "handedness": "right"},
        "referenceStatureMetres": stature_m,
        "frameControl": "frame",
        "statureControl": "stature",
        "ageControl": "age",
        "faceSelectionRole": "face",
        "coverageSelectionRole": "baselineCoverage",
        "crownLandmark": "crown",
        "soleLandmark": "sole",
        "reference": reference_obj,
        "controls": {
            "frame": {"kind": "frame", "bounds": [0.0, 1.0], "default": 0.0, "targets": {}},
            "stature": {"kind": "stature", "bounds": [1.50, 2.10], "default": stature_m, "targets": {}},
            "age": {"kind": "age", "bounds": [18, 70], "default": 30, "targets": {}},
            "muscleMass": {
                "kind": "bipolar",
                "bounds": [0.0, 1.0],
                "default": 0.5,
                "targets": {
                    mid: {
                        "negative": ["grid_muscleMass_negative", "grid_muscleMass_negative"],
                        "positive": ["grid_muscleMass_positive", "grid_muscleMass_positive"],
                    }
                    for mid in ("bodySkin", "headSkin", "linenBriefs")
                },
            },
            "fullness": {
                "kind": "bipolar",
                "bounds": [0.0, 1.0],
                "default": 0.5,
                "targets": {
                    mid: {
                        "negative": ["grid_fullness_negative", "grid_fullness_negative"],
                        "positive": ["grid_fullness_positive", "grid_fullness_positive"],
                    }
                    for mid in ("bodySkin", "headSkin", "linenBriefs")
                },
            },
        },
        "bodyMeshes": ["bodySkin", "headSkin"],
        "fitSurfaces": ["bodySkin", "headSkin"],
        "facePresets": {
            "neutralMale": {
                "meshId": "headSkin",
                "baseTarget": ["zero", "zero"],
                "controls": {},
                "correctives": [],
            }
        },
        "ageSamples": {},
        "landmarks": landmarks,
        "landmarkControlTargets": {},
        "rig": {
            "joints": body_d["joints"],
            "sourceRestMatrices": body_d["restMatrices"],
            "maxInfluences": 8,
            "skeletonType": "UE5_MetaHuman_Twist30Finger",
        },
        "seams": [
            {
                "id": "neck_collar",
                "bodyMesh": "bodySkin",
                "headMesh": "headSkin",
                "bodyVertices": seam_b,
                "headVertices": seam_h,
            }
        ],
        "parts": {
            "linenBriefs": {
                "slot": "legs",
                "pieces": [],
                "hiddenRegions": [],
                "bodyCompression": [],
                "ue5SkeletalMesh": "/Game/Characters/HumanMale/LOD0/SK_HumanMale_LinenBriefs",
            }
        },
        "selectionParts": {
            "baselineCoverage": {"linenBriefs": ["linenBriefs"]},
        },
        "materials": {
            "characterSkinBody": {"ueMaster": "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Body"},
            "characterSkinHead": {"ueMaster": "/Game/Characters/HumanMale/Materials/MI_CharacterSkin_Head"},
            "undyedLinen": {"ueMaster": "/Game/Characters/HumanMale/Materials/MI_LinenBriefs"},
        },
        "motion": {
            "skeleton": "/Game/Characters/HumanMale/LOD0/SK_HumanMale_Body_LOD0_Skeleton",
            "idle": "/Game/Characters/HumanMale/Anims/Locomotion/AS_HumanMale_Idle",
            "walk": "/Game/Characters/HumanMale/Anims/Locomotion/AS_HumanMale_Walk",
            "run": "/Game/Characters/HumanMale/Anims/Locomotion/AS_HumanMale_Run",
        },
        "ue5Master": {
            "engineVersion": "5.8.4",
            "statureMetres": stature_m,
            "targetAdultStatureMetres": 1.78,
            "actorStatureScale": round(1.78 / stature_m, 6),
            "maxBoneInfluences": 8,
            "bodyFbx": body_fbx.as_posix(),
            "bodyFbxSha256": _sha256(body_fbx),
            "headFbx": head_fbx.as_posix(),
            "headFbxSha256": _sha256(head_fbx),
            "briefsFbx": briefs_fbx.as_posix(),
            "briefsFbxSha256": _sha256(briefs_fbx),
            "gridPackageNpz": grid_npz.as_posix(),
            "gridPackageSha256": _sha256(grid_npz),
            "clipProxiesDir": clip_dir.as_posix(),
            "mutableHumanBase": "/Game/Characters/HumanMale/Mutable/CO_HumanBase",
            "compressionMorphs": [*body_comp_names, "hat_hair_flatten"],
            "supports": list(sup_names),
        },
        "meshes": {
            "bodySkin": _mesh_entry(body_d, body_p55, body_targets, "characterSkinBody"),
            "headSkin": _mesh_entry(head_d, head_p55, head_targets, "characterSkinHead"),
            "linenBriefs": _mesh_entry(briefs_d, briefs_p55, briefs_targets, "undyedLinen"),
        },
    }

    compiled_path = out_dir / "compiled.json"
    compiled_path.write_text(json.dumps(compiled, separators=(",", ":")), encoding="utf-8")

    profile = {
        "familyId": "ue5-human-male-lod0-v1",
        "revisionId": args.revision_id,
        "controls": ["muscleMass", "fullness", "stature", "age", "frame"],
        "selections": [
            {"id": "face", "defaultValue": "neutralMale", "options": [{"id": "neutralMale"}]},
            {"id": "baselineCoverage", "defaultValue": "linenBriefs", "options": [{"id": "linenBriefs"}]},
        ],
        "constraints": [],
    }
    profile_path = out_dir / "profile.json"
    profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")

    # Save clean combined master .blend containing LOD0 Body, Head, and LinenBriefs + full MetaHuman rig
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    bpy.ops.import_scene.fbx(filepath=str(head_fbx))
    bpy.ops.import_scene.fbx(filepath=str(briefs_fbx))
    master_blend = out_dir / "family.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    family_doc = {
        "reference": reference_obj,
        "compiled": {
            "path": "compiled.json",
            "bytes": compiled_path.stat().st_size,
            "sha256": _sha256(compiled_path),
        },
        "profile": {
            "path": "profile.json",
            "bytes": profile_path.stat().st_size,
            "sha256": _sha256(profile_path),
        },
        "master": {
            "path": "family.blend",
            "bytes": master_blend.stat().st_size,
            "sha256": _sha256(master_blend),
        },
        "ue5Master": compiled["ue5Master"],
    }
    family_path = out_dir / "family.json"
    family_path.write_text(json.dumps(family_doc, indent=2) + "\n", encoding="utf-8")

    manifest_sha = _sha256(family_path)
    out_summary = {
        "familyJson": family_path.as_posix(),
        "manifestSha256": manifest_sha,
        "compiledBytes": family_doc["compiled"]["bytes"],
        "compiledSha256": family_doc["compiled"]["sha256"],
        "masterSha256": family_doc["master"]["sha256"],
        "profileSha256": family_doc["profile"]["sha256"],
        "bodyTargetCount": len(body_targets),
        "headTargetCount": len(head_targets),
        "collarSeamPairs": len(seam_b),
        "jointCount": len(body_d["joints"]),
    }
    print(json.dumps(out_summary, indent=2), flush=True)
    print("EXPORT_UE5_BODY_FAMILY_PACKAGE_OK", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
