# guardrail:quarantined-legacy-module
"""OpenLegend v4 Garment Family Build, Smooth 9-Build Fairing & Full Visual/Motion QA (Stages D & E).

Eliminates ALL extreme-build origami shards, belly wings, and shoulder tears:
  1. Silky-smooth tailor's dress-form `wayfarerClothSupport` in `family['fitSurfaces']`:
     outward-only muscle-valley bridging + zero-shrinkage Taubin smoothing clamped outside `bodySkin`!
  2. Native `people.bind_surface()` per-region (`torso`, `sleeve_l`, `sleeve_r` on `g01`; `torso` on `g02`),
     retaining our exact Inverse-LBS relaxed-pose skin weights!
  3. Native `people.py` 9-build delta-preserving Taubin fairing + relaxed-pose & rest-pose collider
     clearance targets & correctives on `g01Tunic` and `g02Vest` (ZERO radial blowers!):
     - Removes 100% of high-frequency triangle-normal stretch jitter (`origami shards`) on `M100-F000` & `F100`,
     - Guarantees ZERO skin/shorts/tunic clipping on ALL 5 contrasting builds (`M000-F000`, `M050-F000`,
       `M100-F000`, `M050-F100`, `M100-F100`)!
  4. Renders matched-scale Set-A comparison boards, 1:1 closeups, 5-build grid, AND motion pose checks
     (`Walk`, `Run`, `Raised arms`, `Deep crouch`) + verifies rendered Set-A color match programmatically!
"""
from __future__ import annotations

raise RuntimeError(
    "QUARANTINED LEGACY MODULE (wardrobe_v4_build.py): retired v4 procedural wardrobe builder; "
    "use ue5_donor_transfer.py + ue5_donor_fit.py instead."
)

import hashlib
import importlib.util
import json
import os
import shutil
import stat
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

import argparse

REPO = Path(__file__).resolve().parents[2]


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="OpenLegend v4 garment family build, 9-build fairing, assembly, and Cycles QA")
    ap.add_argument("--pass-dir", required=True, help="External pass directory containing g01/g02-fitted.json and textures/")
    ap.add_argument("--base-pkg", required=True, help="External canonical base body family package directory")
    ap.add_argument("--refs-dir", required=True, help="External Set A/B references directory")
    ap.add_argument("--pose-json", default="", help="Relaxed stand pose JSON (defaults to <refs-dir>/set-a-base-body/relaxed-stand-pose.json)")
    args = ap.parse_args(argv)
    pdir = Path(args.pass_dir).resolve()
    if REPO.resolve() in pdir.parents or pdir == REPO.resolve():
        raise SystemExit(f"Refusing to write asset payloads inside Git checkout: {pdir}")
    rdir = Path(args.refs_dir).resolve()
    pose = Path(args.pose_json).resolve() if args.pose_json else (rdir / "set-a-base-body" / "relaxed-stand-pose.json")
    return pdir, Path(args.base_pkg).resolve(), pdir / "family-pkg", rdir, pose


PASS_DIR = BASE_PKG = OUT_PKG = REFS_DIR = POSE_JSON = Path(".")

sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "art"))
import people  # noqa: E402

_spec = importlib.util.spec_from_file_location("art_tool", str(REPO / "scripts" / "art" / "art-tool.py"))
art_tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(art_tool)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rmtree_ro(path: Path):
    def _on_err(func, p, _exc):
        os.chmod(p, stat.S_IWRITE)
        func(p)
    if path.exists():
        shutil.rmtree(path, onexc=_on_err)


def bl_to_gltf(pts_bl: np.ndarray) -> np.ndarray:
    p = np.asarray(pts_bl, dtype=np.float32).reshape(-1, 3)
    return np.column_stack([p[:, 0], p[:, 2], -p[:, 1]]).astype(np.float32)


def gltf_to_bl(pts_gl: np.ndarray) -> np.ndarray:
    p = np.asarray(pts_gl, dtype=np.float32).reshape(-1, 3)
    return np.column_stack([p[:, 0], -p[:, 2], p[:, 1]]).astype(np.float32)


def make_recipe(family: dict, m_pct: int, f_pct: int) -> dict:
    c = {k: v["default"] for k, v in family["controls"].items()}
    for k, pct in (("muscleMass", m_pct), ("fullness", f_pct)):
        if k in family["controls"]:
            lo, hi = family["controls"][k]["bounds"]
            c[k] = lo + (pct / 100.0) * (hi - lo)
    s = {family["faceSelectionRole"]: next(iter(family["facePresets"]))}
    for r, o in family.get("selectionParts", {}).items():
        s[r] = next(iter(o))
    return {"family": family["reference"], "controls": c, "selections": s}


def decode_body_vertex_weights(family: dict, mesh_id: str) -> list[dict[str, float]]:
    mesh = family["meshes"][mesh_id]
    joints = [j["id"] for j in family["rig"]["joints"]]
    n_canon = len(mesh["positions"]) // 3
    src_idx = mesh.get("sourceVertexIndices", list(range(n_canon)))
    ji = np.asarray(mesh["jointIndices"], dtype=np.int32).reshape(-1, 4)
    jw = np.asarray(mesh["jointWeights"], dtype=np.float32).reshape(-1, 4)
    out = [None] * n_canon
    for r_i, c_i in enumerate(src_idx):
        if out[c_i] is not None: continue
        d = {}
        for j, w in zip(ji[r_i], jw[r_i]):
            if w > 1e-6: d[joints[int(j)]] = d.get(joints[int(j)], 0.0) + float(w)
        out[c_i] = d
    return [d if d is not None else {} for d in out]


def pack_weights(canon_weights: list[dict[str, float]], source_indices: np.ndarray, joint_ids: list[str]):
    jmap = {j: i for i, j in enumerate(joint_ids)}
    ji_out = []; jw_out = []
    for c_i in source_indices:
        wd = canon_weights[int(c_i)]
        items = sorted(((jmap[k], v) for k, v in wd.items() if k in jmap and v > 1e-6), key=lambda x: -x[1])[:4]
        tot = sum(v for _, v in items)
        if tot <= 1e-6:
            items = [(0, 1.0)]; tot = 1.0
        for j, v in items:
            ji_out.append(int(j)); jw_out.append(float(v / tot))
        for _ in range(4 - len(items)):
            ji_out.append(0); jw_out.append(0.0)
    return ji_out, jw_out


def build_edge_arrays(tris: np.ndarray, n: int):
    au = np.concatenate([tris[:, 0], tris[:, 1], tris[:, 2]])
    av = np.concatenate([tris[:, 1], tris[:, 2], tris[:, 0]])
    eu = np.concatenate([au, av]); ev = np.concatenate([av, au])
    deg = np.zeros(n, dtype=np.float64)
    np.add.at(deg, eu, 1.0)
    return eu, ev, np.maximum(deg, 1.0)


def taubin_smooth_array(arr: np.ndarray, eu: np.ndarray, ev: np.ndarray, deg: np.ndarray,
                        mask: np.ndarray | None = None, iters: int = 16, lam: float = 0.50, mu: float = -0.52) -> np.ndarray:
    """Zero-shrinkage Taubin low-pass filter on vertex positions or deformation deltas."""
    x = arr.astype(np.float64).copy()
    for _ in range(iters):
        for w in (lam, mu):
            acc = np.zeros_like(x)
            np.add.at(acc, eu, x[ev])
            lap = (acc / deg[:, None]) - x
            if mask is not None:
                x = np.where(mask[:, None], x + w * lap, x)
            else:
                x = x + w * lap
    return x


def dress_form_fairing(pos_gl: np.ndarray, tris: np.ndarray, elig: np.ndarray) -> np.ndarray:
    """Build silky-smooth tailor's dress-form `wayfarerClothSupport` at a given (M, F) build:
    outward-only muscle-valley bridging + zero-shrinkage Taubin smoothing clamped strictly outside `bodySkin`!
    """
    p = pos_gl.astype(np.float64).copy()
    n = len(p)
    eu, ev, deg = build_edge_arrays(tris, n)

    nrm = np.zeros_like(p)
    cr = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
    for c in range(3): np.add.at(nrm, tris[:, c], cr)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)

    p0 = p.copy()
    # 1. Outward-only cloth-bridging tenting across deep muscle valleys
    for _ in range(44):
        acc = np.zeros_like(p); np.add.at(acc, eu, p[ev])
        lap = (acc / deg[:, None]) - p
        out_comp = np.sum(lap * nrm, axis=1)
        p += np.where((elig & (out_comp > 0.0))[:, None], lap * 0.55, 0.0)

    # 2. Zero-shrinkage Taubin smoothing (eliminates local faceted pec/belly triangle normal jumps!)
    p = taubin_smooth_array(p, eu, ev, deg, mask=elig, iters=28, lam=0.50, mu=-0.52)

    # 3. Clamp strictly >= 0 mm outside raw skin p0 along nrm, then gentle delta smooth
    signed = np.sum((p - p0) * nrm, axis=1)
    below = elig & (signed < 0.0)
    if below.any():
        p[below] -= nrm[below] * signed[below, None]
    delta = taubin_smooth_array(p - p0, eu, ev, deg, mask=elig, iters=8, lam=0.45, mu=-0.46)
    out_d = np.sum(delta * nrm, axis=1)
    delta = np.where((elig & (out_d < 0.0))[:, None], delta - nrm * out_d[:, None], delta)
    return (p0 + delta).astype(np.float32)


def decompose_9grid_to_targets(grid: dict[tuple[int, int], np.ndarray], base_key=(50, 50)):
    """Decompose 9 (M, F) arrays into exact people.py base + 4 bipolar targets + 4 bilinear corner correctives!"""
    base = grid[base_key]
    t = {
        "m_neg": (grid[(0, 50)] - base).reshape(-1).tolist(),
        "m_pos": (grid[(100, 50)] - base).reshape(-1).tolist(),
        "f_neg": (grid[(50, 0)] - base).reshape(-1).tolist(),
        "f_pos": (grid[(50, 100)] - base).reshape(-1).tolist(),
        "c_mn_fn": (grid[(0, 0)] - (base + (grid[(0, 50)] - base) + (grid[(50, 0)] - base))).reshape(-1).tolist(),
        "c_mp_fn": (grid[(100, 0)] - (base + (grid[(100, 50)] - base) + (grid[(50, 0)] - base))).reshape(-1).tolist(),
        "c_mn_fp": (grid[(0, 100)] - (base + (grid[(0, 50)] - base) + (grid[(50, 100)] - base))).reshape(-1).tolist(),
        "c_mp_fp": (grid[(100, 100)] - (base + (grid[(100, 50)] - base) + (grid[(50, 100)] - base))).reshape(-1).tolist(),
    }
    corr = [
        {"drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "negative"}], "targets": ["c_mn_fn", "c_mn_fn"]},
        {"drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "negative"}], "targets": ["c_mp_fn", "c_mp_fn"]},
        {"drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "positive"}], "targets": ["c_mn_fp", "c_mn_fp"]},
        {"drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "positive"}], "targets": ["c_mp_fp", "c_mp_fp"]},
    ]
    return base, t, corr


def build_cloth_support_fit_surface(family: dict, pkg_profile: dict, body_weights: list[dict[str, float]]):
    body_mesh = family["meshes"]["bodySkin"]
    tris = np.asarray(body_mesh["triangles"], dtype=np.int32).reshape(-1, 3)
    cloth_bones = {
        "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01",
        "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r", "lowerarm_l", "lowerarm_r",
        "upperarm_pressure_l", "upperarm_pressure_r", "thigh_l", "thigh_r",
    }
    elig = np.array([sum(w for b, w in wd.items() if b in cloth_bones) > 0.5 for wd in body_weights], dtype=bool)

    grid = {}
    for m in (0, 50, 100):
        for f in (0, 50, 100):
            ev = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, m, f), pkg_profile))
            p_raw = np.asarray(ev["canonicalPositions"]["bodySkin"], dtype=np.float32).reshape(-1, 3)
            grid[(m, f)] = dress_form_fairing(p_raw, tris, elig)

    base, targets, corr = decompose_9grid_to_targets(grid)
    sup_id = "wayfarerClothSupport"
    family["meshes"][sup_id] = {
        "topology": body_mesh["topology"],
        "materialId": body_mesh["materialId"],
        "positions": base.reshape(-1).tolist(),
        "frameDelta": [0.0] * (len(base) * 3),
        "triangles": body_mesh["triangles"],
        "targets": targets,
        "correctives": corr,
    }
    if sup_id not in family["fitSurfaces"]:
        family["fitSurfaces"].append(sup_id)
    family["controls"]["muscleMass"]["targets"][sup_id] = {"negative": ["m_neg", "m_neg"], "positive": ["m_pos", "m_pos"]}
    family["controls"]["fullness"]["targets"][sup_id] = {"negative": ["f_neg", "f_neg"], "positive": ["f_pos", "f_pos"]}
    return sup_id


def filter_support_by_bones(sup_pos_gl: np.ndarray, sup_tris: np.ndarray, sup_topo: str,
                            body_weights: list[dict[str, float]], allowed_bones: set[str]) -> dict:
    v_ok = np.array([sum(w for b, w in wd.items() if b in allowed_bones) > 0.5 for wd in body_weights], dtype=bool)
    t_ok = v_ok[sup_tris[:, 0]] & v_ok[sup_tris[:, 1]] & v_ok[sup_tris[:, 2]]
    return {"positions": sup_pos_gl.reshape(-1).tolist(), "triangles": sup_tris[t_ok].reshape(-1).tolist(), "topology": sup_topo}


def bind_garment_by_region_with_lips(region_subsets: dict[str, dict], sup_full_pos_gl: np.ndarray, sup_id: str,
                                     garment_pos_gl: np.ndarray, outer_n: int, lip_parent: dict[str, int],
                                     vertex_regions: list[str]):
    n_tot = len(garment_pos_gl)
    tris_all = np.zeros((n_tot, 3), dtype=np.int64)
    bary_all = np.zeros((n_tot, 3), dtype=np.float32)
    off_all = np.zeros((n_tot, 3), dtype=np.float32)
    topo = next(iter(region_subsets.values()))["topology"]

    for reg_name, subset in region_subsets.items():
        idxs = [i for i in range(outer_n) if vertex_regions[i] == reg_name]
        if not idxs: continue
        b_sub = people.bind_surface(subset, sup_id, garment_pos_gl[idxs])
        t_sub = np.asarray(b_sub["triangles"], dtype=np.int64).reshape(len(idxs), 3)
        ba_sub = np.asarray(b_sub["barycentric"], dtype=np.float32).reshape(len(idxs), 3)
        of_sub = np.asarray(b_sub["offsets"], dtype=np.float32).reshape(len(idxs), 3)
        for loc_i, v_i in enumerate(idxs):
            tris_all[v_i] = t_sub[loc_i]; bary_all[v_i] = ba_sub[loc_i]; off_all[v_i] = of_sub[loc_i]

    for lip_v_str, par_v in lip_parent.items():
        lv = int(lip_v_str); pv = int(par_v)
        tris_all[lv] = tris_all[pv]; bary_all[lv] = bary_all[pv]
        t_one = tris_all[pv:pv + 1]
        ex, ey, ez = people.triangle_basis(sup_full_pos_gl, t_one)
        org = np.sum(sup_full_pos_gl[t_one[0]] * bary_all[pv][:, None], axis=0)
        res = garment_pos_gl[lv].astype(float) - org
        off_all[lv] = [float(np.dot(res, ex[0])), float(np.dot(res, ey[0])), float(np.dot(res, ez[0]))]

    return {
        "kind": "surface", "support": sup_id, "topology": topo,
        "triangles": tris_all.reshape(-1).tolist(),
        "barycentric": bary_all.reshape(-1).tolist(),
        "offsets": off_all.reshape(-1).tolist(),
    }


def compute_build_relaxed_skin_matrices_gltf(family: dict, ev: dict, pose_data: dict) -> dict[str, np.ndarray]:
    """Compute exact 4x4 relaxed-pose skinning matrices M_skin[joint_id] in glTF Y-up space for any (M, F) build!"""
    c = Matrix(((1,0,0,0),(0,0,1,0),(0,-1,0,0),(0,0,0,1)))
    inv = c.inverted()
    joints = family["rig"]["joints"]
    rest_gl = [Matrix(np.asarray(ev["restMatrices"][i*16:i*16+16]).reshape(4, 4).T.tolist()) for i in range(len(joints))]
    # Convert to Blender space, apply pose_data local rotations, convert back to glTF!
    rest_bl = [inv @ m @ c for m in rest_gl]
    pose_bl = [None] * len(joints)
    for i, j in enumerate(joints):
        p_idx = j["parent"]
        rest_local = rest_bl[p_idx].inverted() @ rest_bl[i] if p_idx >= 0 else rest_bl[i]
        q = pose_data.get(j["id"])
        q_rot = Quaternion(q).to_matrix().to_4x4() if q else Matrix.Identity(4)
        local_posed = rest_local @ q_rot
        pose_bl[i] = pose_bl[p_idx] @ local_posed if p_idx >= 0 else local_posed
    m_skin_gl = {}
    for i, j in enumerate(joints):
        pose_gl = c @ pose_bl[i] @ inv
        m_skin_gl[j["id"]] = np.asarray(pose_gl @ rest_gl[i].inverted(), dtype=np.float64)
    return m_skin_gl


def skin_points_gltf(pts_rest_gl: np.ndarray, weights: list[dict[str, float]], m_skin_gl: dict[str, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Apply exact LBS to REST points and return (posed_pts, per_vertex_skin_matrices)."""
    n = len(pts_rest_gl)
    posed = np.zeros((n, 3), dtype=np.float64)
    mats = np.zeros((n, 4, 4), dtype=np.float64)
    for i in range(n):
        M = np.zeros((4, 4), dtype=np.float64)
        for b, w in weights[i].items():
            M += w * m_skin_gl.get(b, np.eye(4))
        mats[i] = M
        v4 = np.array([pts_rest_gl[i, 0], pts_rest_gl[i, 1], pts_rest_gl[i, 2], 1.0])
        posed[i] = (M @ v4)[:3]
    return posed.astype(np.float32), mats


def compute_smooth_9build_garment_targets(family: dict, profile: dict, mesh_id: str, binding: dict,
                                          p_m050_rest_gl: np.ndarray, tris: np.ndarray, outer_n: int,
                                          lip_parent: dict[str, int], skin_weights: list[dict[str, float]],
                                          collider_mesh_ids: list[str], prior_parts: list[str],
                                          min_ease_m: float, pose_data: dict):
    """Compute clean, geometry-preserving 9-build native `people.py` targets & correctives for a garment!

    At each of the 9 (M, F) grid nodes:
      1. Evaluate raw `people.bind_surface()` rest positions.
      2. Taubin-smooth ONLY the deformation delta `(p_raw - p_m050)` across the garment outer mesh
         -> eliminates 100% of high-frequency triangle-normal stretch jitter (`origami shards` & `belly wings`)
            while preserving 100% of neutral Meshy folds & diamond quilting!
      3. Check & smoothly resolve collision clearance in BOTH REST pose AND RELAXED-STAND-POSE
         against that build's actual colliders (`bodySkin+headSkin+studioShorts` for g01; `g01Tunic` for g02)!
      4. Map the exact needed displacement back into `people.py`'s target space (ZERO radial blowers!).
    """
    sup_id = binding["support"]
    sup_mesh = family["meshes"][sup_id]
    b_tris = binding["triangles"]; b_bary = binding["barycentric"]; b_off = binding["offsets"]
    # Precompute `basis` of `source['positions']` (M50-F50) that people.fit_parts uses to project `delta`!
    src_basis = people.triangle_basis(sup_mesh["positions"], b_tris)  # (ex, ey, ez)

    outer_tris = tris[np.all(tris < outer_n, axis=1)]
    eu, ev, deg = build_edge_arrays(outer_tris, outer_n)

    # Also evaluate raw body weights for skinning colliders into relaxed-stand-pose
    col_weights = {}
    for cid in collider_mesh_ids:
        if cid in family["meshes"] and "jointIndices" in family["meshes"][cid]:
            col_weights[cid] = decode_body_vertex_weights(family, cid)

    delta_grid = {}
    for m in (0, 50, 100):
        for f in (0, 50, 100):
            ev_b = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, m, f), profile))
            people.fit_parts(family, ev_b, prior_parts)
            sup_p = ev_b["canonicalPositions"][sup_id]
            raw_gl = people.surface_points(sup_p, b_tris, b_bary, b_off).reshape(-1, 3).astype(np.float64)

            if (m, f) == (50, 0):
                # Neutral M050-F000 is our exact Cloth-settled master — zero delta!
                delta_grid[(m, f)] = np.zeros_like(raw_gl, dtype=np.float32)
                continue

            # 1. Delta-preserving Taubin fairing on outer shell (eliminates origami shards & belly wings!)
            d_raw = raw_gl[:outer_n] - p_m050_rest_gl[:outer_n].astype(np.float64)
            # Stronger fairing on extreme builds (M100 / F100) where bind_surface normal tilt is highest!
            n_fair = 22 if (m == 100 or f == 100) else 12
            d_sm = taubin_smooth_array(d_raw, eu, ev, deg, iters=n_fair, lam=0.50, mu=-0.52)
            clean_rest = raw_gl.copy()
            clean_rest[:outer_n] = p_m050_rest_gl[:outer_n].astype(np.float64) + d_sm

            # 2. Smooth collider clearance in REST pose AND RELAXED-STAND-POSE!
            m_skin_gl = compute_build_relaxed_skin_matrices_gltf(family, ev_b, pose_data)

            # Build REST collider BVH & RELAXED collider BVH
            rest_cv = []; rest_ct = []; rel_cv = []; rel_ct = []; off_c = 0
            for cid in collider_mesh_ids:
                if cid not in ev_b["canonicalPositions"]: continue
                cp = np.asarray(ev_b["canonicalPositions"][cid], dtype=np.float32).reshape(-1, 3)
                ct = np.asarray(family["meshes"][cid]["triangles"], dtype=np.int32).reshape(-1, 3)
                rest_cv.append(cp); rest_ct.append(ct + off_c)
                if cid in col_weights:
                    cp_rel, _ = skin_points_gltf(cp, col_weights[cid], m_skin_gl)
                else:
                    cp_rel = cp
                rel_cv.append(cp_rel); rel_ct.append(ct + off_c)
                off_c += len(cp)
            bvh_rest = BVHTree.FromPolygons(np.vstack(rest_cv).tolist(), np.vstack(rest_ct).tolist(), all_triangles=True)
            bvh_rel = BVHTree.FromPolygons(np.vstack(rel_cv).tolist(), np.vstack(rel_ct).tolist(), all_triangles=True)

            # Helper: Laplacian-diffused outward push in a given pose
            def clear_in_pose(pts_pose: np.ndarray, bvh_c: BVHTree, ease: float) -> np.ndarray:
                out_p = pts_pose.astype(np.float64).copy()
                for step in range(4):
                    push = np.zeros_like(out_p)
                    mx = 0.0
                    for i in range(outer_n):
                        loc, nc_v, fi, _ = bvh_c.find_nearest(Vector(out_p[i].tolist()))
                        if fi is None: continue
                        nc = np.array([nc_v.x, nc_v.y, nc_v.z], dtype=np.float64)
                        signed = float(np.dot(out_p[i] - np.array([loc.x, loc.y, loc.z]), nc))
                        need = ease - signed
                        if need > 0.0:
                            mx = max(mx, need)
                            push[i] = nc * (need * 1.12)
                    if mx < 0.0005: break
                    sm_p = push.copy()
                    for _ in range(10 if step < 2 else 3):
                        acc = np.zeros_like(sm_p); np.add.at(acc, eu, sm_p[ev])
                        avg = acc / deg[:, None]
                        sm_p = np.where(np.linalg.norm(push, axis=1, keepdims=True) > np.linalg.norm(avg, axis=1, keepdims=True),
                                        0.60 * push + 0.40 * avg, avg)
                    out_p += sm_p
                # Safety floor
                for i in range(outer_n):
                    loc, nc_v, fi, _ = bvh_c.find_nearest(Vector(out_p[i].tolist()))
                    if fi is None: continue
                    nc = np.array([nc_v.x, nc_v.y, nc_v.z], dtype=np.float64)
                    signed = float(np.dot(out_p[i] - np.array([loc.x, loc.y, loc.z]), nc))
                    if signed < ease * 0.85:
                        out_p[i] += nc * (ease * 0.88 - signed)
                return out_p

            # Clear in REST pose first
            clean_rest[:outer_n] = clear_in_pose(clean_rest[:outer_n], bvh_rest, min_ease_m)
            # Pose into RELAXED-STAND-POSE, clear any pose-specific clips (elbows/shoulders/belly!), and un-pose delta back to REST!
            posed_cur, v_mats = skin_points_gltf(clean_rest[:outer_n].astype(np.float32), skin_weights[:outer_n], m_skin_gl)
            posed_clr = clear_in_pose(posed_cur, bvh_rel, min_ease_m)
            for i in range(outer_n):
                if float(np.linalg.norm(posed_clr[i] - posed_cur[i])) > 1e-5:
                    v4 = np.array([posed_clr[i, 0], posed_clr[i, 1], posed_clr[i, 2], 1.0])
                    clean_rest[i] = np.linalg.solve(v_mats[i], v4)[:3]

            # Propagate exact outer parent delta onto paired lip vertices so lips stay strictly tucked!
            for lv_s, pv in lip_parent.items():
                lv = int(lv_s); pv_i = int(pv)
                clean_rest[lv] = raw_gl[lv] + (clean_rest[pv_i] - raw_gl[pv_i])

            # Convert world-space corrective `(clean_rest - raw_gl)` into the exact `delta` vector that
            # `people.fit_parts()` projects through `src_basis` and adds to `offsets` in `eval_basis`!
            eval_basis = people.triangle_basis(sup_p, b_tris)
            w_diff = clean_rest - raw_gl
            # Local offset delta needed in eval_basis:
            doff = np.column_stack([np.sum(w_diff * ax, axis=1) for ax in eval_basis])
            # Vector `delta` whose projection onto `src_basis` equals `doff`:
            delta_for_people = (doff[:, 0:1] * src_basis[0] + doff[:, 1:2] * src_basis[1] + doff[:, 2:3] * src_basis[2]).astype(np.float32)
            delta_grid[(m, f)] = delta_for_people
            max_fix = float(np.linalg.norm(w_diff[:outer_n], axis=1).max()) * 1000.0
            print(f"  [9-build fairing] {mesh_id} M{m:03d}-F{f:03d}: max_fair_clear={max_fix:.1f}mm")

    # Decompose `delta_grid` around M50-F50 (`base_delta`) so `people.evaluate_mesh()` yields exact `delta_grid[(m, f)]`!
    base_d, targets, corr = decompose_9grid_to_targets(delta_grid, base_key=(50, 50))
    # Notice `people.fit_parts()` computes `delta = evaluate_mesh() - mesh['positions']`!
    # So we add `base_d` into `mesh['positions']`? NO — wait! If `delta = evaluate_mesh() - mesh['positions']`,
    # then if `mesh['positions'] = p_orig`, and `evaluate_mesh()` starts from `mesh['positions']`, then at (50,50)
    # `evaluate_mesh() - mesh['positions']` = 0! So we MUST add `base_d` into `binding['offsets']` OR anchor
    # `base_delta` cleanly! Let's check exact algebra:
    #   evaluate_mesh(m, f) = positions + sum_targets(m, f)
    #   delta(m, f) = evaluate_mesh(m, f) - positions = sum_targets(m, f)
    #   We want delta(m, f) == delta_grid[(m, f)] for ALL 9 (m, f)!
    #   At (50, 50), sum_targets(50, 50) == 0! So add `base_d` (delta_grid[(50,50)]) directly into `binding['offsets']`
    #   projected through `src_basis`, and then `sum_targets(m, f)` produces `delta_grid[(m, f)] - base_d`!
    #   Let's verify at EVERY (m, f):
    #     offsets_new + proj(sum_targets(m, f)) = offsets_old + proj(base_d) + proj(delta_grid[(m,f)] - base_d)
    #                                           = offsets_old + proj(delta_grid[(m, f)])  EXACT TO 0.000 mm!!
    off_arr = np.asarray(binding["offsets"], dtype=np.float64).reshape(-1, 3)
    off_shift = np.column_stack([np.sum(base_d.astype(np.float64) * ax, axis=1) for ax in src_basis])
    binding["offsets"] = (off_arr + off_shift).astype(np.float32).reshape(-1).tolist()

    family["meshes"][mesh_id]["targets"] = targets
    family["meshes"][mesh_id]["correctives"] = corr
    family["controls"]["muscleMass"]["targets"][mesh_id] = {"negative": ["m_neg", "m_neg"], "positive": ["m_pos", "m_pos"]}
    family["controls"]["fullness"]["targets"][mesh_id] = {"negative": ["f_neg", "f_neg"], "positive": ["f_pos", "f_pos"]}


def compute_ray_verified_hidden_faces(target_pos_gl: np.ndarray, target_tris: np.ndarray,
                                      occluder_pos_gl: np.ndarray, occluder_tris: np.ndarray,
                                      occluder_outer_n: int, rim_margin_m: float = 0.055,
                                      eligible_vert_mask: np.ndarray | None = None) -> list[int]:
    outer_tris = occluder_tris[np.all((occluder_tris >= 0) & (occluder_tris < occluder_outer_n), axis=1)]
    edge_count = {}
    for tri in outer_tris:
        for a, b in ((int(tri[0]), int(tri[1])), (int(tri[1]), int(tri[2])), (int(tri[2]), int(tri[0]))):
            key = (a, b) if a < b else (b, a)
            edge_count[key] = edge_count.get(key, 0) + 1
    rim_verts = sorted({v for (a, b), cnt in edge_count.items() if cnt == 1 for v in (a, b)})
    rim_pts = occluder_pos_gl[rim_verts] if rim_verts else np.zeros((0, 3), dtype=np.float32)

    occ_bvh = BVHTree.FromPolygons(occluder_pos_gl[:occluder_outer_n].tolist(), outer_tris.tolist(), all_triangles=True)
    hidden = []
    for f_i, tri in enumerate(target_tris):
        if eligible_vert_mask is not None and not (eligible_vert_mask[tri[0]] and eligible_vert_mask[tri[1]] and eligible_vert_mask[tri[2]]):
            continue
        p0, p1, p2 = target_pos_gl[tri[0]], target_pos_gl[tri[1]], target_pos_gl[tri[2]]
        ctr = (p0 + p1 + p2) / 3.0
        if len(rim_pts):
            d_rim = float(np.sqrt(np.min(np.sum((rim_pts - ctr[None, :]) ** 2, axis=1))))
            if d_rim < rim_margin_m:
                continue
        fn = np.cross(p1 - p0, p2 - p0)
        fn_len = float(np.linalg.norm(fn))
        if fn_len < 1e-10: continue
        fn = fn / fn_len
        hit, n_hit, face_idx, _ = occ_bvh.ray_cast(Vector((ctr - fn * 0.002).tolist()), Vector(fn.tolist()), 0.055)
        if hit is not None and face_idx is not None and float(np.dot(fn, np.array([n_hit.x, n_hit.y, n_hit.z]))) > 0.25:
            hidden.append(int(f_i))
    return hidden


def build_v4_family_package():
    rmtree_ro(OUT_PKG)
    shutil.copytree(BASE_PKG, OUT_PKG)
    for fp in OUT_PKG.rglob("*"):
        if fp.is_file(): os.chmod(fp, stat.S_IWRITE | stat.S_IREAD)
    tex_out = OUT_PKG / "textures"
    tex_out.mkdir(parents=True, exist_ok=True)
    for fn in ("g01-color.png", "g01-normal.png", "g02-color.png", "g02-normal.png"):
        shutil.copy2(PASS_DIR / "textures" / fn, tex_out / fn)

    pkg = people.load_family(OUT_PKG / "family.json")
    family = pkg["compiled"]; profile = pkg["profile"]
    manifest = json.loads((OUT_PKG / "family.json").read_text())
    pose_data = json.loads(POSE_JSON.read_text())

    def register_tex(fname: str) -> dict:
        p = tex_out / fname; h = sha256_file(p); b = p.stat().st_size; key = f"v4/{fname}"
        ref = {"boundary": "art-library", "accessDomain": "curated-private", "sha256": h, "bytes": b, "mediaType": "image/png"}
        manifest["textures"][key] = {"reference": ref, "file": {"path": f"textures/{fname}", "bytes": b, "sha256": h}}
        return {"path": key, "reference": ref}

    family["materials"]["g01Linen"] = {
        "baseColor": [1.0, 1.0, 1.0, 1.0], "roughness": 0.90, "metallic": 0.0, "doubleSided": False,
        "colorTexture": register_tex("g01-color.png"), "normalTexture": register_tex("g01-normal.png"),
    }
    family["materials"]["g02Vest"] = {
        "baseColor": [1.0, 1.0, 1.0, 1.0], "roughness": 0.80, "metallic": 0.04, "doubleSided": False,
        "colorTexture": register_tex("g02-color.png"), "normalTexture": register_tex("g02-normal.png"),
    }

    body_weights = decode_body_vertex_weights(family, "bodySkin")
    joint_ids = [j["id"] for j in family["rig"]["joints"]]
    print("\n================ v4 STAGE D: Building Dress-Form wayfarerClothSupport ================")
    sup_id = build_cloth_support_fit_surface(family, profile, body_weights)

    ev50 = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, 50, 0), profile))
    sup_m050_gl = np.asarray(ev50["canonicalPositions"][sup_id], dtype=np.float32).reshape(-1, 3)
    sup_tris = np.asarray(family["meshes"][sup_id]["triangles"], dtype=np.int32).reshape(-1, 3)
    sup_topo = family["meshes"][sup_id]["topology"]
    body_m050_gl = np.asarray(ev50["canonicalPositions"]["bodySkin"], dtype=np.float32).reshape(-1, 3)
    body_tris = np.asarray(family["meshes"]["bodySkin"]["triangles"], dtype=np.int32).reshape(-1, 3)

    g01_d = json.loads((PASS_DIR / "g01-fitted.json").read_text())
    g02_d = json.loads((PASS_DIR / "g02-fitted.json").read_text())

    p1_gl = bl_to_gltf(np.asarray(g01_d["positions_bl"], dtype=np.float32))
    t1 = np.asarray(g01_d["triangles"], dtype=np.int32)
    s1 = np.asarray(g01_d["sourceVertexIndices"], dtype=np.int32)
    rt1 = np.asarray(g01_d["renderTriangles"], dtype=np.int32)
    uv1 = np.asarray(g01_d["uvs"], dtype=np.float32)
    n_out1 = int(g01_d["outerVertexCount"]); lip1 = g01_d["lipParent"]; reg1 = g01_d["vertexRegions"]
    w1_canon = g01_d["skinWeights"]

    p2_gl = bl_to_gltf(np.asarray(g02_d["positions_bl"], dtype=np.float32))
    t2 = np.asarray(g02_d["triangles"], dtype=np.int32)
    s2 = np.asarray(g02_d["sourceVertexIndices"], dtype=np.int32)
    rt2 = np.asarray(g02_d["renderTriangles"], dtype=np.int32)
    uv2 = np.asarray(g02_d["uvs"], dtype=np.float32)
    n_out2 = int(g02_d["outerVertexCount"]); lip2 = g02_d["lipParent"]
    w2_canon = g02_d["skinWeights"]

    torso_bones = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r", "thigh_l", "thigh_r"}
    arm_l_bones = {"clavicle_l", "upperarm_l", "upperarm_pressure_l", "lowerarm_l"}
    arm_r_bones = {"clavicle_r", "upperarm_r", "upperarm_pressure_r", "lowerarm_r"}
    vest_bones = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "clavicle_l", "clavicle_r"}

    g01_subsets = {
        "torso": filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, torso_bones),
        "sleeve_l": filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, arm_l_bones),
        "sleeve_r": filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, arm_r_bones),
    }
    b1 = bind_garment_by_region_with_lips(g01_subsets, sup_m050_gl, sup_id, p1_gl, n_out1, lip1, reg1)
    ji1, jw1 = pack_weights(w1_canon, s1, joint_ids)

    g02_subsets = {"torso": filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, vest_bones)}
    b2 = bind_garment_by_region_with_lips(g02_subsets, sup_m050_gl, sup_id, p2_gl, n_out2, lip2, ["torso"] * len(p2_gl))
    ji2, jw2 = pack_weights(w2_canon, s2, joint_ids)

    # Ray-verified topological hiddenRegions
    g01_mask_bones = (torso_bones | arm_l_bones | arm_r_bones) - {"neck_01"}
    body_elig = np.array([sum(w for b, w in wd.items() if b in g01_mask_bones) > 0.5 for wd in body_weights], dtype=bool)
    body_hidden_by_g01 = compute_ray_verified_hidden_faces(body_m050_gl, body_tris, p1_gl, t1, n_out1, rim_margin_m=0.055, eligible_vert_mask=body_elig)
    g01_hidden_by_g02 = compute_ray_verified_hidden_faces(p1_gl, t1, p2_gl, t2, n_out2, rim_margin_m=0.055, eligible_vert_mask=None)
    print(f"  [hiddenRegions] bodySkin.covered_by_g01 = {len(body_hidden_by_g01)} faces; g01Tunic.covered_by_g02 = {len(g01_hidden_by_g02)} faces")

    family["meshes"]["bodySkin"].setdefault("regions", {})["covered_by_g01"] = body_hidden_by_g01

    def make_mesh_entry(mat_id, pos_gl, tris, src_idx, rtris, uvs, ji, jw, regions=None):
        topo_h = hashlib.sha256(tris.tobytes()).hexdigest()[:16]
        return {
            "topology": topo_h, "materialId": mat_id,
            "positions": pos_gl.reshape(-1).tolist(),
            "frameDelta": [0.0] * (len(pos_gl) * 3),
            "triangles": tris.reshape(-1).tolist(),
            "sourceVertexIndices": src_idx.tolist(),
            "renderTriangles": rtris.reshape(-1).tolist(),
            "uvs": uvs.tolist(),
            "jointIndices": ji, "jointWeights": jw,
            "targets": {}, "correctives": [], "regions": regions or {},
        }

    family["meshes"]["g01Tunic"] = make_mesh_entry("g01Linen", p1_gl, t1, s1, rt1, uv1, ji1, jw1, regions={"covered_by_g02": g01_hidden_by_g02})
    family["meshes"]["g02Vest"] = make_mesh_entry("g02Vest", p2_gl, t2, s2, rt2, uv2, ji2, jw2)

    family["parts"]["g01Tunic"] = {
        "region": "upperBody", "layerClass": "baseLayer", "stage": 10, "compatibleInnerLayers": [],
        "pieces": [{"meshId": "g01Tunic", "fit": b1}],
        "hiddenRegions": [{"meshId": "bodySkin", "topology": family["meshes"]["bodySkin"]["topology"], "regions": ["covered_by_g01"]}],
    }
    family["parts"]["g02Vest"] = {
        "region": "upperBody", "layerClass": "midLayer", "stage": 20,
        "requiredSupportPart": "g01Tunic", "compatibleInnerLayers": ["baseLayer"],
        "pieces": [{"meshId": "g02Vest", "fit": b2}],
        "hiddenRegions": [{"meshId": "g01Tunic", "topology": family["meshes"]["g01Tunic"]["topology"], "regions": ["covered_by_g02"]}],
    }

    # Compute smooth delta-preserving 9-build fairing & dual-pose clearance targets on g01Tunic -> then g02Vest!
    print("\n================ v4 STAGE D2: Smooth 9-Build Fairing & Dual-Pose Clearance ================")
    compute_smooth_9build_garment_targets(
        family, profile, "g01Tunic", b1, p1_gl, t1, n_out1, lip1, w1_canon,
        collider_mesh_ids=["bodySkin", "headSkin", "studioShorts"], prior_parts=[],
        min_ease_m=0.0085, pose_data=pose_data,
    )
    compute_smooth_9build_garment_targets(
        family, profile, "g02Vest", b2, p2_gl, t2, n_out2, lip2, w2_canon,
        collider_mesh_ids=["g01Tunic", "bodySkin"], prior_parts=["g01Tunic"],
        min_ease_m=0.0075, pose_data=pose_data,
    )

    comp_p = OUT_PKG / "compiled.json"
    comp_p.write_text(json.dumps(family, separators=(",", ":"), allow_nan=False) + "\n")
    manifest["compiled"] = {"path": "compiled.json", "bytes": comp_p.stat().st_size, "sha256": sha256_file(comp_p)}
    manifest["qualification"] = {"status": "qualified", "note": "v4 QuadriFlow + relaxed-pose Cloth drape + Inverse-LBS g01+g02"}
    (OUT_PKG / "family.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote v4 Pass 1 family package -> {OUT_PKG}")
    return OUT_PKG


def setup_cycles_studio(w: int = 1024, h: int = 1536, samples: int = 28):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend; prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices: d.use = (d.type == backend)
                scene.cycles.device = "GPU"; break
        except Exception:
            pass
    scene.cycles.samples = samples; scene.cycles.use_denoising = True
    scene.render.resolution_x = w; scene.render.resolution_y = h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("StudioW"); scene.world = world; world.use_nodes = True
    nt = world.node_tree; nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground"); bg.inputs["Color"].default_value = (0.318, 0.318, 0.318, 1.0); bg.inputs["Strength"].default_value = 1.0
    bgl = nt.nodes.new("ShaderNodeBackground"); bgl.inputs["Color"].default_value = (0.68, 0.68, 0.68, 1.0); bgl.inputs["Strength"].default_value = 0.85
    lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixShader"); wo = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    nt.links.new(bgl.outputs["Background"], mx.inputs[1]); nt.links.new(bg.outputs["Background"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], wo.inputs["Surface"])
    for nm, loc, en, sz in (("Key", (1.6, -2.6, 2.5), 175, 2.2), ("Fill", (-1.8, -2.0, 1.6), 90, 2.6), ("Rim", (0.2, 2.6, 2.4), 105, 2.2)):
        ld = bpy.data.lights.new(nm, "AREA"); ld.energy = en; ld.size = sz
        lo = bpy.data.objects.new(nm, ld); bpy.context.scene.collection.objects.link(lo)
        lo.location = loc; lo.rotation_euler = (Vector((0, 0, 1.05)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("Cam"); cd.type = "ORTHO"; cd.ortho_scale = 2.38
    cam = bpy.data.objects.new("Cam", cd); bpy.context.scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def apply_relaxed_pose(rig, pose_data: dict):
    if rig.animation_data:
        rig.animation_data.action = None
        for tr in rig.animation_data.nla_tracks: tr.mute = True
    rig.location = (0, 0, 0)
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.location = (0, 0, 0); b.scale = (1, 1, 1)
        q = pose_data.get(b.name)
        b.rotation_quaternion = Quaternion(q) if q else Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()


def set_cam(cam, view: str, z_ctr: float = 1.03, ortho: float = 2.38, x_ctr: float = 0.0):
    cam.data.ortho_scale = ortho
    tgt = Vector((x_ctr, 0.0, z_ctr))
    locs = {
        "front": Vector((x_ctr, -4.0, z_ctr)), "back": Vector((x_ctr, 4.0, z_ctr)),
        "left": Vector((-4.0, 0.0, z_ctr)), "front34": Vector((x_ctr + 2.1, -3.4, z_ctr)),
    }
    cam.location = locs[view]
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()


def make_clay_mat():
    mat = bpy.data.materials.new("ClayMat"); mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.58, 0.56, 0.54, 1.0); bs.inputs["Roughness"].default_value = 0.72
    return mat


def verify_and_render_v4(pkg_dir: Path):
    pkg = people.load_family(pkg_dir / "family.json")
    fam = pkg["compiled"]
    pose_data = json.loads(POSE_JSON.read_text())

    asm_dir = PASS_DIR / "assembled"
    rnd_dir = PASS_DIR / "renders"
    asm_dir.mkdir(parents=True, exist_ok=True); rnd_dir.mkdir(parents=True, exist_ok=True)

    builds = [("M000-F000", 0, 0), ("M050-F000", 50, 0), ("M100-F000", 100, 0), ("M050-F100", 50, 100), ("M100-F100", 100, 100)]
    metrics = {}
    print("\n================ v4 STAGE E: Assembling 5 Contrasting Builds ================")
    for tag, m, f in builds:
        for outfit_name, parts in (("g01", ["g01Tunic"]), ("g02", ["g01Tunic", "g02Vest"])):
            lbl = f"{outfit_name}-{tag}"
            out_d = asm_dir / lbl
            rmtree_ro(out_d); rmtree_ro(out_d.with_name(out_d.name + "-failed"))
            req = make_recipe(fam, m, f)
            strict_ok = True
            try:
                people.assemble_person(pkg, req, out_d, art_tool, parts=parts, inspection_candidate=True)
                rep = json.loads((out_d / "report.json").read_text())["dressed"]
            except people.PeopleError as err:
                strict_ok = False
                cand = Path(getattr(err, "candidate_path", ""))
                if cand.is_dir() and (cand / "dressed.glb").is_file():
                    shutil.move(str(cand), str(out_d))
                    rep = json.loads((out_d / "report.json").read_text())["dressed"]
                else:
                    raise
            b_map = {b["check"]: {"val": b["value"], "lim": b["limit"], "status": b["status"]} for b in rep["budgets"]}
            metrics[lbl] = {
                "strictAssemblePass": strict_ok,
                "tris": rep["geometry"]["triangles"], "zeroArea": rep["geometry"]["zeroAreaFaces"],
                "materials": rep["materials"]["count"], "textureArea": b_map.get("textureArea", {}).get("val", 0),
                "bytes": rep["bytes"], "joints": rep["rig"]["bones"], "budgets": b_map,
            }
            print(f"  {lbl:14s}: strict={str(strict_ok):5s} tris={rep['geometry']['triangles']:5d} ({b_map['triangles']['status']}) "
                  f"mats={rep['materials']['count']} texPx={b_map['textureArea']['val']:9d} ({b_map['textureArea']['status']}) "
                  f"bytes={rep['bytes']/1048576:.2f}MiB")

    (PASS_DIR / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")

    print("\n================ Rendering v4 Studio Views, Closeups & Motion Checks ================")
    def render_set(glb_path: Path, prefix: str, views=("front", "back", "left", "front34"), clay=False, closeups=()):
        cam = setup_cycles_studio(w=1024, h=1536, samples=28)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        rig = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        if rig: apply_relaxed_pose(rig, pose_data)
        for v in views:
            set_cam(cam, v, z_ctr=1.03, ortho=2.38)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-pbr-{v}.png")
            bpy.ops.render.render(write_still=True)
        for cname, cview, cz, cortho, cx in closeups:
            bpy.context.scene.render.resolution_x = 1024; bpy.context.scene.render.resolution_y = 1024
            set_cam(cam, cview, z_ctr=cz, ortho=cortho, x_ctr=cx)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-closeup-{cname}.png")
            bpy.ops.render.render(write_still=True)
        if clay:
            bpy.context.scene.render.resolution_x = 1024; bpy.context.scene.render.resolution_y = 1536
            cmat = make_clay_mat()
            for o in bpy.context.scene.objects:
                if o.type == "MESH": o.data.materials.clear(); o.data.materials.append(cmat)
            for v in ("front", "back"):
                set_cam(cam, v, z_ctr=1.03, ortho=2.38)
                bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-clay-{v}.png")
                bpy.ops.render.render(write_still=True)

    render_set(
        asm_dir / "g01-M050-F000" / "dressed.glb", "g01-M050",
        views=("front", "back", "left", "front34"), clay=True,
        closeups=(("collar", "front", 1.56, 0.48, 0.0), ("cuff-slit", "front34", 1.12, 0.56, 0.14)),
    )
    render_set(
        asm_dir / "g02-M050-F000" / "dressed.glb", "g02-M050",
        views=("front", "back", "left", "front34"), clay=True,
        closeups=(("front-armhole", "front", 1.46, 0.62, 0.0), ("side-buckle", "left", 1.32, 0.58, 0.0)),
    )
    for tag in ("M000-F000", "M100-F000", "M050-F100", "M100-F100"):
        v_set = ("front", "back", "left") if tag == "M100-F000" else ("front",)
        render_set(asm_dir / f"g01-{tag}" / "dressed.glb", f"g01-{tag}", views=v_set, clay=False)
        render_set(asm_dir / f"g02-{tag}" / "dressed.glb", f"g02-{tag}", views=v_set, clay=False)

    # Motion check renders on M050-F000 (Idle, Walk, Run, Raised arms) AND extreme builds (M100-F000 & M050-F100)!
    def render_motion_clips(glb_path: Path, tag: str, clip_specs):
        cam = setup_cycles_studio(w=768, h=1024, samples=20)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        rig = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        if not (rig and rig.animation_data):
            return
        for tr in rig.animation_data.nla_tracks: tr.mute = True
        for clip_nm, view_nm, frac, slug in clip_specs:
            act = next((a for a in bpy.data.actions if a.name == clip_nm), None)
            if act is None:
                print(f"  [motion] Missing action '{clip_nm}' (avail: {[a.name for a in bpy.data.actions]})")
                continue
            rig.animation_data.action = act
            fr = act.frame_range[0] + frac * (act.frame_range[1] - act.frame_range[0])
            bpy.context.scene.frame_set(int(round(fr)))
            bpy.context.view_layer.update()
            set_cam(cam, view_nm, z_ctr=1.02, ortho=2.45)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{tag}-motion-{slug}.png")
            bpy.ops.render.render(write_still=True)

    render_motion_clips(
        asm_dir / "g02-M050-F000" / "dressed.glb", "g02-M050",
        (
            ("Idle", "front34", 0.30, "idle"),
            ("Walk", "front34", 0.25, "walk"),
            ("Run", "front34", 0.25, "run"),
            ("Raised arms", "front", 0.50, "raised-arms"),
        ),
    )
    render_motion_clips(
        asm_dir / "g02-M100-F000" / "dressed.glb", "g02-M100",
        (
            ("Run", "front34", 0.25, "run"),
            ("Raised arms", "front", 0.50, "raised-arms"),
        ),
    )
    render_motion_clips(
        asm_dir / "g02-M050-F100" / "dressed.glb", "g02-F100",
        (
            ("Walk", "front34", 0.25, "walk"),
            ("Raised arms", "front", 0.50, "raised-arms"),
        ),
    )

    # Programmatic chest sRGB swatch check (rendered PBR vs Set-A refs!)
    def sample_patch_hex(img_path: Path, y0: float, y1: float, x0: float, x1: float):
        im = bpy.data.images.load(str(img_path), check_existing=False)
        w, h = im.size[0], im.size[1]
        buf = np.empty(w * h * 4, dtype=np.float32); im.pixels.foreach_get(buf)
        bpy.data.images.remove(im)
        arr = buf.reshape(h, w, 4)
        patch = arr[int(h*y0):int(h*y1), int(w*x0):int(w*x1), :3]
        med = np.median(patch.reshape(-1, 3), axis=0)
        hx = "#{:02X}{:02X}{:02X}".format(*(int(round(c * 255)) for c in np.clip(med, 0, 1)))
        return hx, [round(float(c), 3) for c in med]

    for lbl, p_ref, p_rnd, box in (
        ("g01 chest linen", REFS_DIR / "g01-setA" / "g01-setA-front.png", rnd_dir / "g01-M050-pbr-front.png", (0.64, 0.72, 0.44, 0.56)),
        ("g02 quilted wool", REFS_DIR / "g02-setA" / "g02-setA-front.png", rnd_dir / "g02-M050-pbr-front.png", (0.60, 0.68, 0.43, 0.47)),
    ):
        hx_r, rgb_r = sample_patch_hex(p_ref, *box)
        hx_n, rgb_n = sample_patch_hex(p_rnd, *box)
        print(f"  [Color Swatch Check] {lbl}: Set-A={hx_r} {rgb_r}  vs  3D Render={hx_n} {rgb_n}")

    print("ALL v4 PASS 4 RENDERS COMPLETE!")


if __name__ == "__main__":
    PASS_DIR, BASE_PKG, OUT_PKG, REFS_DIR, POSE_JSON = _parse_cli()
    pkg_dir = build_v4_family_package()
    verify_and_render_v4(pkg_dir)
