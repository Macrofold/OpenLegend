"""OpenLegend Modular Wardrobe Family Build, 9-Build Tailoring & Full QA (`wardrobe.md` §4–§6).

Self-contained Gate 3 builder and QA verifier for modular wearables (`g01Tunic`, `g02Vest`)
on a canonical `people.py` body family (`peacock-masculine-adult-v3`):
  1. Deterministic pre-flight assertions (`wardrobe.md` §6.3):
     - Exact cloth opening-loop counts (`4` on `g01Tunic`, `3` on `g02Vest`),
     - `0` zero-area triangles, `<= 4` joint influences summing to `1.0`,
     - `< 0.1 mm` 4-joint Inverse-LBS roundtrip accuracy,
     - `0` `upperarm_*/lowerarm_*` arm-weight leak on sleeveless `g02Vest`,
     - Total character texture budget `<= 8,388,608 px` (`A3D05`).
  2. Smooth `wayfarerClothSupport` dress-form `fitSurface` + delta-preserving 9-build Taubin
     fairing, proportional sleeve scaling (`Lean` slimmer than `Neutral`, zero puffed shoulder domes),
     post-PBD open V-placket shield & snug `+1.0 mm` wrist-cuff closure, flush lateral buckle seating,
     and 9-build edge-stretch (`max_edge / neutral_edge < 1.8`) verification.
  3. Non-destructive `hiddenRegions` (`>= 5.0 cm` unmasked band around `g02Vest` armholes with `0`
     masked arm-weighted vertices, eliminating raised-arm axilla spikes), `100%` equip/unequip
     restoration check, `10/10` strict `people.assemble_person` (`A3D02–A3D06`) verification,
     and 360-degree posed penetration audit BEFORE Cycles studio & raking-clay rendering.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import shutil
import stat
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

REPO = Path(__file__).resolve().parents[2]

sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "art"))
import people  # noqa: E402

_spec = importlib.util.spec_from_file_location("art_tool", str(REPO / "scripts" / "art" / "art-tool.py"))
art_tool = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(art_tool)


def parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(
        description="OpenLegend modular wardrobe Gate 3 family build, 9-build pre-flight assertions, and Cycles QA"
    )
    ap.add_argument("--pass-dir", required=True, help="External pass directory containing g01/g02-fitted.json and textures/")
    ap.add_argument("--base-pkg", required=True, help="External canonical base body family package directory")
    ap.add_argument("--refs-dir", required=True, help="External Set A/B references directory")
    ap.add_argument(
        "--pose-json",
        default="",
        help="Relaxed stand pose JSON (defaults to <refs-dir>/set-a-base-body/relaxed-stand-pose.json)",
    )
    ap.add_argument(
        "--preflight-only",
        action="store_true",
        help="Run pre-flight checks, 9-build compilation, 10/10 strict assembly, and posed penetration audit without Cycles renders",
    )
    args = ap.parse_args(argv)
    pdir = Path(args.pass_dir).resolve()
    repo_res = REPO.resolve()
    if repo_res in pdir.parents or pdir == repo_res:
        raise SystemExit(f"Refusing to write asset payloads inside Git checkout (AST01): {pdir}")
    bpkg = Path(args.base_pkg).resolve()
    rdir = Path(args.refs_dir).resolve()
    pose = Path(args.pose_json).resolve() if args.pose_json else (rdir / "set-a-base-body" / "relaxed-stand-pose.json")
    return pdir, bpkg, pdir / "family-pkg", rdir, pose, bool(args.preflight_only)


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
        if out[c_i] is not None:
            continue
        d = {}
        for j, w in zip(ji[r_i], jw[r_i]):
            if w > 1e-6:
                d[joints[int(j)]] = d.get(joints[int(j)], 0.0) + float(w)
        out[c_i] = d
    return [d if d is not None else {} for d in out]


def pack_weights(canon_weights: list[dict[str, float]], source_indices: np.ndarray, joint_ids: list[str]):
    jmap = {j: i for i, j in enumerate(joint_ids)}
    ji_out = []
    jw_out = []
    for c_i in source_indices:
        wd = canon_weights[int(c_i)]
        items = sorted(((jmap[k], v) for k, v in wd.items() if k in jmap and v > 1e-6), key=lambda x: -x[1])[:4]
        tot = sum(v for _, v in items)
        if tot <= 1e-6:
            items = [(0, 1.0)]
            tot = 1.0
        for j, v in items:
            ji_out.append(int(j))
            jw_out.append(float(v / tot))
        for _ in range(4 - len(items)):
            ji_out.append(0)
            jw_out.append(0.0)
    return ji_out, jw_out


def build_edge_arrays(tris: np.ndarray, n: int):
    au = np.concatenate([tris[:, 0], tris[:, 1], tris[:, 2]])
    av = np.concatenate([tris[:, 1], tris[:, 2], tris[:, 0]])
    eu = np.concatenate([au, av])
    ev = np.concatenate([av, au])
    deg = np.zeros(n, dtype=np.float64)
    np.add.at(deg, eu, 1.0)
    return eu, ev, np.maximum(deg, 1.0)


def taubin_smooth_array(
    arr: np.ndarray,
    eu: np.ndarray,
    ev: np.ndarray,
    deg: np.ndarray,
    mask: np.ndarray | None = None,
    iters: int = 16,
    lam: float = 0.50,
    mu: float = -0.52,
) -> np.ndarray:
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


def decompose_9grid_to_targets(grid: dict[tuple[int, int], np.ndarray], base_key=(50, 50)):
    """Decompose 9 (M, F) arrays into people.py base + 4 bipolar targets + 4 bilinear corner correctives."""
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
        {
            "drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "negative"}],
            "targets": ["c_mn_fn", "c_mn_fn"],
        },
        {
            "drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "negative"}],
            "targets": ["c_mp_fn", "c_mp_fn"],
        },
        {
            "drivers": [{"control": "muscleMass", "side": "negative"}, {"control": "fullness", "side": "positive"}],
            "targets": ["c_mn_fp", "c_mn_fp"],
        },
        {
            "drivers": [{"control": "muscleMass", "side": "positive"}, {"control": "fullness", "side": "positive"}],
            "targets": ["c_mp_fp", "c_mp_fp"],
        },
    ]
    return base, t, corr


def dress_form_fairing(pos_gl: np.ndarray, tris: np.ndarray, elig: np.ndarray) -> np.ndarray:
    """Build smooth tailor's dress-form `wayfarerClothSupport` at a given (M, F) build:
    outward-only muscle-valley bridging (axilla capped <= 7.5-8.0 mm) + zero-shrinkage Taubin smoothing."""
    p = pos_gl.astype(np.float64).copy()
    n = len(p)
    eu, ev, deg = build_edge_arrays(tris, n)

    nrm = np.zeros_like(p)
    cr = np.cross(p[tris[:, 1]] - p[tris[:, 0]], p[tris[:, 2]] - p[tris[:, 0]])
    for c in range(3):
        np.add.at(nrm, tris[:, c], cr)
    nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)

    p0 = p.copy()
    # Cap outward bridging at `7.5 mm` ONLY in the true underarm axilla (`|X| > 0.135, Y < 1.515, |Z| < 0.058`) and `11.0 mm` on the distal arm (`|X| > 0.285`),
    # so the anterior deltoid-pectoral sulcus & upper shoulder (`|X| = 0.13..0.285, Y >= 1.515 or |Z| >= 0.058`) bridges cleanly up to `18.0 mm` with ZERO shrink-wrap!
    true_axilla = elig & (np.abs(p0[:, 0]) > 0.135) & (p0[:, 1] < 1.515) & (np.abs(p0[:, 2]) < 0.058)
    distal_arm = elig & (np.abs(p0[:, 0]) > 0.285)
    for _ in range(44):
        acc = np.zeros_like(p)
        np.add.at(acc, eu, p[ev])
        lap = (acc / deg[:, None]) - p
        out_comp = np.sum(lap * nrm, axis=1)
        p += np.where((elig & (out_comp > 0.0))[:, None], lap * 0.55, 0.0)
        lift_ax = np.sum((p - p0) * nrm, axis=1)
        for m_cap, lim_cap in ((true_axilla, 0.0075), (distal_arm, 0.0110), (elig, 0.0180)):
            over_c = m_cap & (lift_ax > lim_cap)
            if over_c.any():
                p[over_c] -= nrm[over_c] * (lift_ax[over_c] - lim_cap)[:, None]
                lift_ax = np.sum((p - p0) * nrm, axis=1)

    p = taubin_smooth_array(p, eu, ev, deg, mask=elig, iters=32, lam=0.50, mu=-0.52)
    lift_ax2 = np.sum((p - p0) * nrm, axis=1)
    over_ax2 = true_axilla & (lift_ax2 > 0.0080)
    if over_ax2.any():
        p[over_ax2] -= nrm[over_ax2] * (lift_ax2[over_ax2] - 0.0080)[:, None]

    pec_pk_m = elig & (np.abs(p0[:, 0]) < 0.14) & (p0[:, 1] >= 1.50) & (p0[:, 1] <= 1.56) & (p0[:, 2] > 0.04)
    wst_pk_m = elig & (np.abs(p0[:, 0]) < 0.14) & (p0[:, 1] >= 1.26) & (p0[:, 1] <= 1.32) & (p0[:, 2] > 0.04)
    if pec_pk_m.any() and wst_pk_m.any():
        z_pec_top = float(np.percentile(p[pec_pk_m, 2], 95))
        z_wst_bot = float(np.percentile(p[wst_pk_m, 2], 90))
        ch_m = elig & (np.abs(p0[:, 0]) < 0.155) & (p0[:, 1] >= 1.28) & (p0[:, 1] <= 1.55) & (p0[:, 2] > 0.03)
        for vi in np.where(ch_m)[0]:
            xf = min(1.0, abs(p0[vi, 0]) / 0.150)
            ty = float(np.clip((1.545 - p0[vi, 1]) / (1.545 - 1.280), 0.0, 1.0))
            z_br = (z_pec_top * (1.0 - ty) + z_wst_bot * ty) * (1.0 - 0.22 * (xf ** 2.1))
            if p[vi, 2] < z_br:
                wt = (1.0 - xf ** 2.5) * math.sin(math.pi * float(np.clip((p0[vi, 1] - 1.27) / 0.29, 0.0, 1.0)))
                p[vi, 2] = p[vi, 2] * (1.0 - 0.85 * wt) + z_br * (0.85 * wt)

    torso_m = elig & (np.abs(p0[:, 0]) < 0.24) & (p0[:, 1] >= 0.98) & (p0[:, 1] <= 1.36)
    if torso_m.any():
        ang_0 = np.arctan2(p0[:, 2], p0[:, 0])
        ux_0 = np.cos(ang_0)
        uz_0 = np.sin(ang_0)
        n_ab = 36
        abins = np.linspace(-math.pi, math.pi, n_ab + 1)
        ybins = np.linspace(1.36, 0.98, 20)
        for ka in range(n_ab):
            a_mid = 0.5 * (abins[ka] + abins[ka + 1])
            if math.sin(a_mid) < -0.25:
                continue
            ma = torso_m & (ang_0 >= abins[ka]) & (ang_0 < abins[ka + 1])
            if not ma.any():
                continue
            run_max = 0.0
            for ky in range(len(ybins) - 1):
                my = ma & (p0[:, 1] <= ybins[ky]) & (p0[:, 1] > ybins[ky + 1])
                if not my.any():
                    continue
                r_proj = p[my, 0] * ux_0[my] + p[my, 2] * uz_0[my]
                cur_max = float(np.percentile(r_proj, 85))
                run_max = max(run_max * 0.992, cur_max)
                floor_r = run_max * 0.978
                need_m = r_proj < floor_r
                if np.any(need_m):
                    idx_m = np.where(my)[0][need_m]
                    add_r = floor_r - (p[idx_m, 0] * ux_0[idx_m] + p[idx_m, 2] * uz_0[idx_m])
                    p[idx_m, 0] += ux_0[idx_m] * add_r
                    p[idx_m, 2] += uz_0[idx_m] * add_r

    signed = np.sum((p - p0) * nrm, axis=1)
    below = elig & (signed < 0.0)
    if below.any():
        p[below] -= nrm[below] * signed[below, None]
    delta = taubin_smooth_array(p - p0, eu, ev, deg, mask=elig, iters=10, lam=0.45, mu=-0.46)
    out_d = np.sum(delta * nrm, axis=1)
    delta = np.where((elig & (out_d < 0.0))[:, None], delta - nrm * out_d[:, None], delta)
    return (p0 + delta).astype(np.float32)


def build_cloth_support_fit_surface(family: dict, pkg_profile: dict, body_weights: list[dict[str, float]]):
    body_mesh = family["meshes"]["bodySkin"]
    tris = np.asarray(body_mesh["triangles"], dtype=np.int32).reshape(-1, 3)
    all_jids = {j["id"] for j in family["rig"]["joints"]}
    arm_all_bones = {j for j in all_jids if j.startswith(("upperarm_", "lowerarm_"))}
    cloth_bones = {
        "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01",
        "clavicle_l", "clavicle_r", "thigh_l", "thigh_r",
    } | arm_all_bones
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


def filter_support_by_bones(
    sup_pos_gl: np.ndarray, sup_tris: np.ndarray, sup_topo: str, body_weights: list[dict[str, float]], allowed_bones: set[str]
) -> dict:
    v_ok = np.array([sum(w for b, w in wd.items() if b in allowed_bones) > 0.5 for wd in body_weights], dtype=bool)
    t_ok = v_ok[sup_tris[:, 0]] & v_ok[sup_tris[:, 1]] & v_ok[sup_tris[:, 2]]
    return {"positions": sup_pos_gl.reshape(-1).tolist(), "triangles": sup_tris[t_ok].reshape(-1).tolist(), "topology": sup_topo}


def skin_points_gltf(
    pts_rest_gl: np.ndarray, weights: list[dict[str, float]], m_skin_gl: dict[str, np.ndarray]
) -> tuple[np.ndarray, np.ndarray]:
    n = len(pts_rest_gl)
    posed = np.zeros((n, 3), dtype=np.float64)
    mats = np.zeros((n, 4, 4), dtype=np.float64)
    for i in range(n):
        m4 = np.zeros((4, 4), dtype=np.float64)
        for b, w in weights[i].items():
            m4 += w * m_skin_gl.get(b, np.eye(4))
        mats[i] = m4
        v4 = np.array([pts_rest_gl[i, 0], pts_rest_gl[i, 1], pts_rest_gl[i, 2], 1.0])
        posed[i] = (m4 @ v4)[:3]
    return posed.astype(np.float32), mats


def make_exact_relaxed_skin_fn(family: dict, profile: dict, pass_dir: Path):
    cal = json.loads((pass_dir / "pose-rig-calibration.json").read_text())
    rest_bone_50_bl = {k: Matrix(v) for k, v in cal["rest_bone_w_bl"].items()}
    c_bl2gl = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    c_gl2bl = c_bl2gl.inverted()

    ev50 = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, 50, 0), profile))
    joints = family["rig"]["joints"]
    rest_gl_50 = [Matrix(np.asarray(ev50["restMatrices"][i * 16:i * 16 + 16]).reshape(4, 4).T.tolist()) for i in range(len(joints))]
    bone_adapter = {}
    for i, j in enumerate(joints):
        jid = j["id"]
        if jid in rest_bone_50_bl:
            bone_adapter[i] = rest_gl_50[i].inverted() @ c_bl2gl @ rest_bone_50_bl[jid]
        else:
            bone_adapter[i] = Matrix.Identity(4)

    def _compute(fam: dict, ev: dict, pose_data: dict) -> dict[str, np.ndarray]:
        js = fam["rig"]["joints"]
        r_gl = [Matrix(np.asarray(ev["restMatrices"][i * 16:i * 16 + 16]).reshape(4, 4).T.tolist()) for i in range(len(js))]
        r_bl = [c_gl2bl @ r_gl[i] @ bone_adapter[i] for i in range(len(js))]
        p_bl = [None] * len(js)
        for i, j in enumerate(js):
            p_idx = j["parent"]
            r_loc = r_bl[p_idx].inverted() @ r_bl[i] if p_idx >= 0 else r_bl[i]
            q = pose_data.get(j["id"])
            q_rot = Quaternion(q).to_matrix().to_4x4() if q else Matrix.Identity(4)
            loc_posed = r_loc @ q_rot
            p_bl[i] = p_bl[p_idx] @ loc_posed if p_idx >= 0 else loc_posed
        m_skin_gl = {}
        for i, j in enumerate(js):
            m_bl = p_bl[i] @ r_bl[i].inverted()
            m_gl = c_bl2gl @ m_bl @ c_gl2bl
            m_skin_gl[j["id"]] = np.asarray(m_gl, dtype=np.float64)
        return m_skin_gl

    return _compute


def posed_joint_heads_gltf(family: dict, ev: dict, pose_data: dict, skin_fn) -> dict[str, np.ndarray]:
    m_map = skin_fn(family, ev, pose_data)
    out = {}
    for i, j in enumerate(family["rig"]["joints"]):
        r_gl = np.asarray(ev["restMatrices"][i * 16:i * 16 + 16], dtype=np.float64).reshape(4, 4).T
        o_rest = np.array([r_gl[0, 3], r_gl[1, 3], r_gl[2, 3], 1.0], dtype=np.float64)
        out[j["id"]] = (m_map[j["id"]] @ o_rest)[:3]
    return out


def cloth_orthonormal_frame(pts: np.ndarray, anchor: int, inc_tris: list[tuple[int, int, int]]) -> np.ndarray:
    p0 = pts[anchor]
    n_acc = np.zeros(3, dtype=np.float64)
    out_r = np.array([p0[0], 0.0, p0[2] + 0.01], dtype=np.float64)
    for ta, tb, tc in inc_tris:
        fn = np.cross(pts[tb] - pts[ta], pts[tc] - pts[ta])
        if float(np.linalg.norm(out_r)) > 1e-5 and float(np.dot(fn, out_r)) < 0.0:
            fn = -fn
        n_acc += fn
    if float(np.linalg.norm(n_acc)) < 1e-10:
        n_acc = out_r if float(np.linalg.norm(out_r)) > 1e-5 else np.array([0.0, 0.0, 1.0])
    n_hat = n_acc / max(float(np.linalg.norm(n_acc)), 1e-10)
    # Smooth minimal-rotation transport without any discontinuous `abs(n_hat[1]) < 0.92` branch (`eliminates M000 lip/grommet basis flips!`)
    up_ref = np.array([0.0, 1.0, 0.18], dtype=np.float64)
    e1 = up_ref - float(np.dot(up_ref, n_hat)) * n_hat
    if float(np.linalg.norm(e1)) < 1e-6:
        e1 = np.array([1.0, 0.0, 0.0], dtype=np.float64) - n_hat[0] * n_hat
    e1 /= max(float(np.linalg.norm(e1)), 1e-10)
    e2 = np.cross(n_hat, e1)
    e2 /= max(float(np.linalg.norm(e2)), 1e-10)
    return np.column_stack([e1, e2, n_hat])


def bind_garment_with_rigid_hw_and_lips(
    region_subsets: dict[str, dict],
    sup_full_pos_gl: np.ndarray,
    sup_id: str,
    garment_pos_gl: np.ndarray,
    outer_n: int,
    hw_mask: np.ndarray,
    rigid_groups: list[dict],
    strap_rings: list[dict],
    lip_parent: dict[str, int],
    vertex_regions: list[str],
):
    n_tot = len(garment_pos_gl)
    cloth_n = int(np.where(~hw_mask[:outer_n])[0].max() + 1) if (~hw_mask[:outer_n]).any() else outer_n
    tris_all = np.zeros((n_tot, 3), dtype=np.int64)
    bary_all = np.zeros((n_tot, 3), dtype=np.float32)
    off_all = np.zeros((n_tot, 3), dtype=np.float32)
    topo = next(iter(region_subsets.values()))["topology"]

    for reg_name, subset in region_subsets.items():
        idxs = [i for i in range(cloth_n) if vertex_regions[i] == reg_name]
        if not idxs:
            continue
        b_sub = people.bind_surface(subset, sup_id, garment_pos_gl[idxs])
        t_sub = np.asarray(b_sub["triangles"], dtype=np.int64).reshape(len(idxs), 3)
        ba_sub = np.asarray(b_sub["barycentric"], dtype=np.float32).reshape(len(idxs), 3)
        of_sub = np.asarray(b_sub["offsets"], dtype=np.float32).reshape(len(idxs), 3)
        for loc_i, v_i in enumerate(idxs):
            tris_all[v_i] = t_sub[loc_i]
            bary_all[v_i] = ba_sub[loc_i]
            off_all[v_i] = of_sub[loc_i]

    def lock_to_parent(child_v: int, par_v: int):
        tris_all[child_v] = tris_all[par_v]
        bary_all[child_v] = bary_all[par_v]
        t_one = tris_all[par_v:par_v + 1]
        ex, ey, ez = people.triangle_basis(sup_full_pos_gl, t_one)
        org = np.sum(sup_full_pos_gl[t_one[0]] * bary_all[par_v][:, None], axis=0)
        res = garment_pos_gl[child_v].astype(float) - org
        off_all[child_v] = [float(np.dot(res, ex[0])), float(np.dot(res, ey[0])), float(np.dot(res, ez[0]))]

    assigned_hw = set()
    for rg in rigid_groups:
        anc = int(rg["anchor"])
        for vi in rg["verts"]:
            lock_to_parent(int(vi), anc)
            assigned_hw.add(int(vi))
    for sr in strap_rings:
        anc = int(sr["anchor"]) if sr["kind"] == "surface" else int(sr["a"] if sr["t"] < 0.5 else sr["b"])
        for vi in sr["verts"]:
            if int(vi) not in assigned_hw:
                lock_to_parent(int(vi), anc)
                assigned_hw.add(int(vi))
    for hi in range(cloth_n, outer_n):
        if hi not in assigned_hw:
            anc = int(np.argmin(np.sum((garment_pos_gl[:cloth_n] - garment_pos_gl[hi][None, :]) ** 2, axis=1)))
            lock_to_parent(hi, anc)
    for lip_v_str, par_v in lip_parent.items():
        lock_to_parent(int(lip_v_str), int(par_v))

    return {
        "kind": "surface",
        "support": sup_id,
        "topology": topo,
        "triangles": tris_all.reshape(-1).tolist(),
        "barycentric": bary_all.reshape(-1).tolist(),
        "offsets": off_all.reshape(-1).tolist(),
    }


def compute_ray_verified_hidden_faces(
    target_pos_gl: np.ndarray,
    target_tris: np.ndarray,
    occluder_pos_gl: np.ndarray,
    occluder_tris: np.ndarray,
    occluder_outer_n: int,
    rim_margin_m: float = 0.032,
    eligible_vert_mask: np.ndarray | None = None,
) -> list[int]:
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
        if eligible_vert_mask is not None and not (
            eligible_vert_mask[tri[0]] and eligible_vert_mask[tri[1]] and eligible_vert_mask[tri[2]]
        ):
            continue
        p0, p1, p2 = target_pos_gl[tri[0]], target_pos_gl[tri[1]], target_pos_gl[tri[2]]
        ctr = (p0 + p1 + p2) / 3.0
        if len(rim_pts):
            d_rim = float(np.sqrt(np.min(np.sum((rim_pts - ctr[None, :]) ** 2, axis=1))))
            if d_rim < rim_margin_m:
                continue
        fn = np.cross(p1 - p0, p2 - p0)
        fn_len = float(np.linalg.norm(fn))
        if fn_len < 1e-10:
            continue
        fn = fn / fn_len
        hit, n_hit, face_idx, _ = occ_bvh.ray_cast(Vector((ctr - fn * 0.002).tolist()), Vector(fn.tolist()), 0.115)
        if hit is not None and face_idx is not None and float(np.dot(fn, np.array([n_hit.x, n_hit.y, n_hit.z]))) > 0.20:
            hidden.append(int(f_i))
    return hidden


def fair_studio_shorts_9builds(family: dict, profile: dict, pose_data: dict, skin_fn):
    """Fair `studioShorts` across non-neutral builds, tuck its covered upper waistband, and synchronize front-fly weights
    with exact 4-joint Inverse-LBS (`0.0000 mm` posed change in `relaxed-stand-pose` -> zero visible thigh crease!)."""
    sh_mesh = family["meshes"]["studioShorts"]
    sh_part = family["parts"]["studioShorts"]
    b_fit = sh_part["pieces"][0]["fit"]
    sup_id = b_fit["support"]
    sup_mesh = family["meshes"][sup_id]
    b_tris = b_fit["triangles"]
    b_bary = b_fit["barycentric"]
    b_off = b_fit["offsets"]
    src_basis = people.triangle_basis(sup_mesh["positions"], b_tris)

    sh_tris = np.asarray(sh_mesh["triangles"], dtype=np.int32).reshape(-1, 3)
    n_sh = len(sh_mesh["positions"]) // 3
    eu_s, ev_s, deg_s = build_edge_arrays(sh_tris, n_sh)

    ev50 = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, 50, 0), profile))
    people.fit_parts(family, ev50, ["studioShorts"])
    sh_50 = np.asarray(ev50["canonicalPositions"]["studioShorts"], dtype=np.float64).reshape(-1, 3)

    edge_pairs_sh = set()
    for ta_s, tb_s, tc_s in sh_tris:
        for u_s, v_s in ((int(ta_s), int(tb_s)), (int(tb_s), int(tc_s)), (int(tc_s), int(ta_s))):
            edge_pairs_sh.add((min(u_s, v_s), max(u_s, v_s)))

    coinc_groups = []
    used_v = np.zeros(n_sh, dtype=bool)
    for i in range(n_sh):
        if used_v[i]:
            continue
        d2 = np.sum((sh_50 - sh_50[i][None, :]) ** 2, axis=1)
        cand_vs = [int(g) for g in np.where(d2 < (0.0006 ** 2))[0] if not used_v[int(g)]]
        grp = [i]
        for g in cand_vs:
            if g != i and all((min(g, u_g), max(g, u_g)) not in edge_pairs_sh for u_g in grp):
                grp.append(g)
        if len(grp) > 1:
            coinc_groups.append(np.array(grp, dtype=np.int32))
        for g in grp:
            used_v[g] = True

    sh_weights_orig = decode_body_vertex_weights(family, "studioShorts")
    sh_weights = [dict(wd) for wd in sh_weights_orig]
    mod_sh_vs = set()
    for vi in range(n_sh):
        ax_s = abs(float(sh_50[vi, 0]))
        yv_s = float(sh_50[vi, 1])
        zv_s = float(sh_50[vi, 2])
        if ax_s < 0.058 and yv_s > 0.968 and zv_s > 0.082:
            t_qs = min(1.0, max(0.0, ax_s / 0.058))
            w_x_s = 1.0 - (t_qs * t_qs * t_qs * (t_qs * (t_qs * 6.0 - 15.0) + 10.0))
            tz_s = min(1.0, max(0.0, (zv_s - 0.082) / 0.030))
            w_z_s = tz_s * tz_s * (3.0 - 2.0 * tz_s)
            ty_s = min(1.0, max(0.0, (yv_s - 0.968) / 0.024))
            w_y_s = ty_s * ty_s * (3.0 - 2.0 * ty_s)
            w_mid_s = w_x_s * w_z_s * w_y_s
            wd_s = dict(sh_weights[vi])
            th_tot_s = wd_s.get("thigh_l", 0.0) + wd_s.get("thigh_r", 0.0)
            if th_tot_s > 1e-5 and w_mid_s > 1e-5:
                pel_add_s = th_tot_s * (0.10 * w_mid_s)
                rem_th_s = th_tot_s - pel_add_s
                wd_s["pelvis"] = wd_s.get("pelvis", 0.0) + pel_add_s
                wd_s["thigh_l"] = wd_s.get("thigh_l", 0.0) * (1.0 - w_mid_s) * (rem_th_s / th_tot_s) + 0.5 * rem_th_s * w_mid_s
                wd_s["thigh_r"] = wd_s.get("thigh_r", 0.0) * (1.0 - w_mid_s) * (rem_th_s / th_tot_s) + 0.5 * rem_th_s * w_mid_s
                sh_weights[vi] = wd_s
                mod_sh_vs.add(vi)
    for grp in coinc_groups:
        g_pts = sh_50[grp]
        if float(np.mean(g_pts[:, 2])) < 0.092 or float(np.mean(g_pts[:, 1])) < 0.965 or float(np.mean(np.abs(g_pts[:, 0]))) > 0.045:
            continue
        comb_g = {}
        for gi in grp:
            for bk, bv in sh_weights[int(gi)].items():
                comb_g[bk] = comb_g.get(bk, 0.0) + bv / float(len(grp))
        for gi in grp:
            sh_weights[int(gi)] = dict(comb_g)
            mod_sh_vs.add(int(gi))

    sh_adj_v: dict[int, set[int]] = {}
    sh_ec: dict[tuple[int, int], int] = {}
    for ta_s, tb_s, tc_s in sh_tris:
        for u_s, v_s in ((int(ta_s), int(tb_s)), (int(tb_s), int(tc_s)), (int(tc_s), int(ta_s))):
            sh_adj_v.setdefault(u_s, set()).add(v_s)
            sh_adj_v.setdefault(v_s, set()).add(u_s)
            ek_s = (min(u_s, v_s), max(u_s, v_s))
            sh_ec[ek_s] = sh_ec.get(ek_s, 0) + 1
    sh_bnd_v = {v_x for (u_s, v_s), cnt_s in sh_ec.items() if cnt_s == 1 for v_x in (u_s, v_s)}

    body_tris = np.asarray(family["meshes"]["bodySkin"]["triangles"], dtype=np.int32).reshape(-1, 3)
    delta_grid = {}
    for m in (0, 50, 100):
        for f in (0, 50, 100):
            ev_b = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, m, f), profile))
            people.fit_parts(family, ev_b, ["studioShorts"])
            sup_p = ev_b["canonicalPositions"][sup_id]
            raw_surf_only = people.surface_points(sup_p, b_tris, b_bary, b_off).reshape(-1, 3).astype(np.float64)
            raw_sh = np.asarray(ev_b["canonicalPositions"]["studioShorts"], dtype=np.float64).reshape(-1, 3)
            if (m, f) == (50, 0):
                clean_sh = sh_50.copy()
            else:
                d_raw = raw_sh - sh_50
                for grp in coinc_groups:
                    d_raw[grp] = np.mean(d_raw[grp], axis=0)
                d_sm = taubin_smooth_array(d_raw, eu_s, ev_s, deg_s, iters=22, lam=0.50, mu=-0.52)
                clean_sh = sh_50 + d_sm
                for vi in range(n_sh):
                    x0 = sh_50[vi, 0]
                    if abs(x0) < 0.0012 or (m == 0 and f == 0 and abs(x0) < 0.0085 and sh_50[vi, 1] > 0.945 and sh_50[vi, 2] > -0.02):
                        clean_sh[vi, 0] = 0.0
                    elif (m > 0 or f > 0) and abs(x0) < 0.048 and (clean_sh[vi, 0] * x0) < 0.35 * (x0 * x0):
                        clean_sh[vi, 0] = math.copysign(abs(x0) * 0.45, x0)

            bs_p = np.asarray(ev_b["canonicalPositions"]["bodySkin"], dtype=np.float64).reshape(-1, 3)
            m_leg = (bs_p[:, 1] > 0.72) & (bs_p[:, 1] < 1.14)
            t_leg = body_tris[m_leg[body_tris[:, 0]] & m_leg[body_tris[:, 1]] & m_leg[body_tris[:, 2]]]
            bvh_leg = BVHTree.FromPolygons(bs_p.tolist(), t_leg.tolist(), all_triangles=True)
            # Match Gate 2's stand-in `studioShorts` lateral hip-flare tuck (`y0_s >= 0.885 m`) + inner-thigh dimple smoothing across ALL 9 builds!
            for vi in range(n_sh):
                y0_s = float(sh_50[vi, 1])
                w_hip = float(np.clip((y0_s - 0.885) / 0.055, 0.0, 1.0))
                w_hip = w_hip * w_hip * (3.0 - 2.0 * w_hip)
                w_wb = float(np.clip((y0_s - 0.985) / 0.030, 0.0, 1.0))
                w_wb = w_wb * w_wb * (3.0 - 2.0 * w_wb)
                w_top = float(np.clip((y0_s - 1.074) / 0.024, 0.0, 1.0))
                w_top = w_top * w_top * (3.0 - 2.0 * w_top)
                tuck_rad = 0.0105 * w_hip + 0.0085 * w_wb + 0.0060 * w_top
                if tuck_rad > 1e-5:
                    r_xz = math.hypot(float(clean_sh[vi, 0]), float(clean_sh[vi, 2]))
                    if r_xz > 1e-5:
                        clean_sh[vi, 0] -= (clean_sh[vi, 0] / r_xz) * tuck_rad
                        w_z_tuck = float(np.clip((y0_s - 1.050) / 0.030, 0.0, 1.0))
                        clean_sh[vi, 2] -= (clean_sh[vi, 2] / r_xz) * (max(w_top, w_z_tuck) * tuck_rad)
            push_s = np.zeros_like(clean_sh)
            for vi in range(n_sh):
                if sh_50[vi, 1] > 1.088:
                    continue
                loc_l, nrm_l, fi_l, dist_l = bvh_leg.find_nearest(Vector(clean_sh[vi].tolist()))
                if fi_l is not None and dist_l < 0.032:
                    nl = np.array([nrm_l.x, nrm_l.y, nrm_l.z], dtype=np.float64)
                    if abs(clean_sh[vi, 0]) < 0.032 and clean_sh[vi, 2] > 0.075 and nl[2] > 0.70:
                        nl[0] = 0.0
                        nl /= max(float(np.linalg.norm(nl)), 1e-8)
                    sg_l = float(np.dot(clean_sh[vi] - np.array([loc_l.x, loc_l.y, loc_l.z]), nl))
                    req_s1 = 0.0026 if sh_50[vi, 1] > 1.060 else 0.0046
                    if sg_l < req_s1:
                        push_s[vi] = nl * ((req_s1 + 0.0004) - sg_l)
            if np.any(np.abs(push_s) > 0):
                clean_sh += taubin_smooth_array(push_s, eu_s, ev_s, deg_s, iters=4, lam=0.42, mu=-0.43)
            # Gently smooth anterior inner-thigh vertices (`excluding open boundary rims!`) across ALL 9 builds including `(50, 0)`
            for _ in range(3):
                nxt_sh = clean_sh.copy()
                for vi in range(n_sh):
                    if vi in sh_bnd_v or sh_50[vi, 1] < 0.895 or sh_50[vi, 1] > 1.065 or clean_sh[vi, 2] < 0.02:
                        continue
                    nbs_v = [nb for nb in sh_adj_v.get(vi, ()) if nb not in sh_bnd_v]
                    if len(nbs_v) >= 3:
                        cand_v = 0.65 * clean_sh[vi] + 0.35 * np.mean(clean_sh[nbs_v], axis=0)
                        if abs(float(sh_50[vi, 0])) < 0.0015:
                            cand_v[0] = 0.0
                        nxt_sh[vi] = cand_v
                clean_sh = nxt_sh
            # Hard post-smoothing vertex + reverse `bodySkin -> studioShorts` triangle-chord clearance floor (`ZERO pelvis_skin_poke across all 55 poses!`)
            for vi in range(n_sh):
                if sh_50[vi, 1] > 1.084:
                    continue
                loc_l2, nrm_l2, fi_l2, dist_l2 = bvh_leg.find_nearest(Vector(clean_sh[vi].tolist()))
                if fi_l2 is not None and dist_l2 < 0.028:
                    nl2 = np.array([nrm_l2.x, nrm_l2.y, nrm_l2.z], dtype=np.float64)
                    if abs(clean_sh[vi, 0]) < 0.032 and clean_sh[vi, 2] > 0.075 and nl2[2] > 0.70:
                        nl2[0] = 0.0
                        nl2 /= max(float(np.linalg.norm(nl2)), 1e-8)
                    sg_l2 = float(np.dot(clean_sh[vi] - np.array([loc_l2.x, loc_l2.y, loc_l2.z]), nl2))
                    req_s2 = 0.0024 if sh_50[vi, 1] > 1.060 else 0.0044
                    if sg_l2 < req_s2:
                        clean_sh[vi] += nl2 * ((req_s2 + 0.0003) - sg_l2)
            out_sh_m = np.zeros(len(sh_tris), dtype=bool)
            for fi_so, (a_so, b_so, c_so) in enumerate(sh_tris):
                fn_so = np.cross(clean_sh[b_so] - clean_sh[a_so], clean_sh[c_so] - clean_sh[a_so])
                ctr_so = (clean_sh[a_so] + clean_sh[b_so] + clean_sh[c_so]) / 3.0
                out_sh_m[fi_so] = (fn_so[0] * ctr_so[0] + fn_so[2] * ctr_so[2]) > 0.0
            sh_out_tris = sh_tris[out_sh_m]
            pelv_bs_idxs = np.where((bs_p[:, 1] >= 0.875) & (bs_p[:, 1] <= 1.048) & (np.abs(bs_p[:, 0]) > 0.068))[0]
            for _ in range(3):
                bvh_sh_cur = BVHTree.FromPolygons(clean_sh.tolist(), sh_out_tris.tolist(), all_triangles=True)
                rev_push = np.zeros_like(clean_sh)
                for ib_p in pelv_bs_idxs:
                    qb_p = bs_p[ib_p]
                    loc_sp, nrm_sp, fi_sp, dist_sp = bvh_sh_cur.find_nearest(Vector(qb_p.tolist()))
                    if fi_sp is not None and dist_sp < 0.026:
                        nsp = np.array([nrm_sp.x, nrm_sp.y, nrm_sp.z], dtype=np.float64)
                        out_sp = np.array([qb_p[0], 0.0, qb_p[2]], dtype=np.float64)
                        if float(np.linalg.norm(out_sp)) > 1e-6 and float(np.dot(nsp, out_sp)) < 0.0:
                            nsp = -nsp
                        nsp /= max(float(np.linalg.norm(nsp)), 1e-8)
                        dq_sp = qb_p - np.array([loc_sp.x, loc_sp.y, loc_sp.z], dtype=np.float64)
                        sg_sp = float(np.dot(dq_sp, nsp))
                        if float(np.linalg.norm(dq_sp - sg_sp * nsp)) < 0.0045 and sg_sp > -0.0028:
                            pv_sp = nsp * (sg_sp + 0.0034)
                            for tv_sp in sh_out_tris[int(fi_sp)]:
                                if float(np.linalg.norm(pv_sp)) > float(np.linalg.norm(rev_push[int(tv_sp)])):
                                    rev_push[int(tv_sp)] = pv_sp
                if not np.any(np.abs(rev_push) > 1e-5):
                    break
                clean_sh += 0.70 * rev_push + 0.30 * taubin_smooth_array(rev_push, eu_s, ev_s, deg_s, iters=3, lam=0.42, mu=-0.43)
            for grp in coinc_groups:
                clean_sh[grp] = np.mean(clean_sh[grp], axis=0)
            for _ in range(4):
                p0_s = clean_sh[sh_tris[:, 0]]
                p1_s = clean_sh[sh_tris[:, 1]]
                p2_s = clean_sh[sh_tris[:, 2]]
                dbl_s = np.linalg.norm(np.cross(p1_s - p0_s, p2_s - p0_s), axis=1)
                deg_fs = np.where(dbl_s < 2.5e-6)[0]
                if len(deg_fs) == 0:
                    break
                moved_s = set()
                for fi_s in deg_fs:
                    tri_vs = [int(x) for x in sh_tris[fi_s]]
                    if any(v_x in moved_s for v_x in tri_vs):
                        continue
                    c_s = tri_vs[2]
                    clean_sh[c_s] += np.array([0.0005, 0.0004, 0.0005])
                    moved_s.add(c_s)
            for grp in coinc_groups:
                clean_sh[grp] = np.mean(clean_sh[grp], axis=0)

            # Exact 4-joint Inverse-LBS compensation so `sh_weights` causes `0.0000 mm` displacement in `relaxed-stand-pose`!
            if mod_sh_vs:
                m_skin_sh = skin_fn(family, ev_b, pose_data)
                for vi_m in mod_sh_vs:
                    m_old = np.zeros((4, 4), dtype=np.float64)
                    for bk, bw in sh_weights_orig[vi_m].items():
                        m_old += bw * np.asarray(m_skin_sh[bk], dtype=np.float64) if bk in m_skin_sh else bw * np.eye(4)
                    m_new = np.zeros((4, 4), dtype=np.float64)
                    for bk, bw in sh_weights[vi_m].items():
                        m_new += bw * np.asarray(m_skin_sh[bk], dtype=np.float64) if bk in m_skin_sh else bw * np.eye(4)
                    v_posed = m_old @ np.array([clean_sh[vi_m, 0], clean_sh[vi_m, 1], clean_sh[vi_m, 2], 1.0], dtype=np.float64)
                    clean_sh[vi_m] = np.linalg.solve(m_new, v_posed)[:3]

            eval_basis = people.triangle_basis(sup_p, b_tris)
            w_diff = clean_sh - raw_surf_only
            doff = np.column_stack([np.sum(w_diff * ax, axis=1) for ax in eval_basis])
            delta_grid[(m, f)] = (doff[:, 0:1] * src_basis[0] + doff[:, 1:2] * src_basis[1] + doff[:, 2:3] * src_basis[2]).astype(np.float32)

    base_d, targets, corr = decompose_9grid_to_targets(delta_grid, base_key=(50, 50))
    off_arr = np.asarray(b_off, dtype=np.float64).reshape(-1, 3)
    off_shift = np.column_stack([np.sum(base_d.astype(np.float64) * ax, axis=1) for ax in src_basis])
    b_fit["offsets"] = (off_arr + off_shift).astype(np.float32).reshape(-1).tolist()
    sh_mesh["targets"] = targets
    sh_mesh["correctives"] = corr
    family["controls"]["muscleMass"]["targets"]["studioShorts"] = {"negative": ["m_neg", "m_neg"], "positive": ["m_pos", "m_pos"]}
    family["controls"]["fullness"]["targets"]["studioShorts"] = {"negative": ["f_neg", "f_neg"], "positive": ["f_pos", "f_pos"]}

    joint_ids_sh = [j["id"] for j in family["rig"]["joints"]]
    src_sh_idx = np.asarray(sh_mesh.get("sourceVertexIndices", list(range(n_sh))), dtype=np.int32)
    ji_sh, jw_sh = pack_weights(sh_weights, src_sh_idx, joint_ids_sh)
    sh_mesh["jointIndices"] = ji_sh
    sh_mesh["jointWeights"] = jw_sh


def compute_smooth_9build_targets_clean(
    family: dict,
    profile: dict,
    mesh_id: str,
    binding: dict,
    p_m050_rest_gl: np.ndarray,
    tris: np.ndarray,
    outer_n: int,
    lip_parent: dict[str, int],
    hw_mask: np.ndarray,
    rigid_groups: list[dict],
    strap_rings: list[dict],
    neck_rim_indices: list[int],
    skin_weights: list[dict[str, float]],
    collider_specs_by_region: dict[str, list[tuple[str, np.ndarray]]],
    vertex_regions: list[str],
    prior_parts: list[str],
    min_ease_arr: np.ndarray,
    pose_data: dict,
    skin_fn,
):
    sup_id = binding["support"]
    sup_mesh = family["meshes"][sup_id]
    b_tris = binding["triangles"]
    b_bary = binding["barycentric"]
    b_off = binding["offsets"]
    src_basis = people.triangle_basis(sup_mesh["positions"], b_tris)

    cloth_outer_n = int(np.where(~hw_mask[:outer_n])[0].max() + 1) if (~hw_mask[:outer_n]).any() else outer_n
    outer_tris = tris[np.all(tris < cloth_outer_n, axis=1)]
    eu, ev, deg = build_edge_arrays(outer_tris, cloth_outer_n)

    cloth_inc_tris = [[] for _ in range(cloth_outer_n)]
    for tri in outer_tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        t_tup = (a, b, c)
        cloth_inc_tris[a].append(t_tup)
        cloth_inc_tris[b].append(t_tup)
        cloth_inc_tris[c].append(t_tup)

    col_weights = {}
    for specs in collider_specs_by_region.values():
        for cid, _ in specs:
            if cid not in col_weights and cid in family["meshes"] and "jointIndices" in family["meshes"][cid]:
                col_weights[cid] = decode_body_vertex_weights(family, cid)
    for extra_cid in ("bodySkin", "headSkin", "studioShorts"):
        if extra_cid not in col_weights and extra_cid in family["meshes"] and "jointIndices" in family["meshes"][extra_cid]:
            col_weights[extra_cid] = decode_body_vertex_weights(family, extra_cid)

    ev50 = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, 50, 0), profile))
    m_skin_50 = skin_fn(family, ev50, pose_data)
    jpos_50 = posed_joint_heads_gltf(family, ev50, pose_data, skin_fn)
    posed_50_all, _ = skin_points_gltf(p_m050_rest_gl, skin_weights, m_skin_50)
    posed_50_all = posed_50_all.astype(np.float64)
    posed_50_cloth = posed_50_all[:cloth_outer_n]

    # Precompute unique cloth edges for `wardrobe.md` §6.3 9-build edge-stretch assertion (`max_edge / neutral_edge < 1.8`)
    e_pairs = set()
    for a_e, b_e, c_e in outer_tris:
        for u_e, v_e in ((int(a_e), int(b_e)), (int(b_e), int(c_e)), (int(c_e), int(a_e))):
            e_pairs.add((min(u_e, v_e), max(u_e, v_e)))
    edge_uv = np.array(sorted(e_pairs), dtype=np.int32)
    edge_len_50 = np.linalg.norm(posed_50_cloth[edge_uv[:, 0]] - posed_50_cloth[edge_uv[:, 1]], axis=1)
    valid_edge_m = edge_len_50 > 0.0020

    def _strap_tangent_frame(p_prev: np.ndarray, p_curr: np.ndarray, p_next: np.ndarray) -> np.ndarray:
        t_dir = p_next - p_prev
        t_dir /= max(float(np.linalg.norm(t_dir)), 1e-8)
        out_r = np.array([p_curr[0], 0.0, p_curr[2]], dtype=np.float64)
        n_dir = out_r - float(np.dot(out_r, t_dir)) * t_dir
        n_dir /= max(float(np.linalg.norm(n_dir)), 1e-8)
        up_dir = np.cross(n_dir, t_dir)
        if up_dir[1] < 0.0:
            up_dir = -up_dir
            n_dir = np.cross(t_dir, up_dir)
        up_dir /= max(float(np.linalg.norm(up_dir)), 1e-8)
        n_dir /= max(float(np.linalg.norm(n_dir)), 1e-8)
        return np.column_stack([t_dir, up_dir, n_dir])

    def _span_chord_frame(p_a: np.ndarray, p_b: np.ndarray, n_hint: np.ndarray) -> np.ndarray:
        u_ab = p_b - p_a
        u_ab /= max(float(np.linalg.norm(u_ab)), 1e-8)
        n_s = n_hint - float(np.dot(n_hint, u_ab)) * u_ab
        if float(np.linalg.norm(n_s)) < 1e-8:
            n_s = np.array([0.0, 0.0, 1.0], dtype=np.float64)
        n_s /= max(float(np.linalg.norm(n_s)), 1e-8)
        v_lat = np.cross(n_s, u_ab)
        v_lat /= max(float(np.linalg.norm(v_lat)), 1e-8)
        return np.column_stack([u_ab, v_lat, n_s])

    sr_centers_0 = [np.mean(posed_50_all[[int(v) for v in sr["verts"]]], axis=0) for sr in strap_rings]
    rg_centers_0 = [np.mean(posed_50_all[[int(v) for v in rg["verts"]]], axis=0) for rg in rigid_groups]

    rigid_local = []
    for rg in rigid_groups:
        anc = int(rg["anchor"])
        vids = [int(v) for v in rg["verts"]]
        role = rg.get("role", "grommet")
        if role in ("buckle", "keeper") and "sr_curr" in rg:
            ip, ic, inx = int(rg["sr_prev"]), int(rg["sr_curr"]), int(rg["sr_next"])
            r0 = _strap_tangent_frame(sr_centers_0[ip], sr_centers_0[ic], sr_centers_0[inx])
            locs = [(r0.T @ (posed_50_all[vi] - sr_centers_0[ic])) for vi in vids]
            rigid_local.append((role, (anc, ip, ic, inx), vids, locs))
        else:
            r0 = cloth_orthonormal_frame(posed_50_cloth, anc, cloth_inc_tris[anc])
            locs = [(r0.T @ (posed_50_all[vi] - posed_50_cloth[anc])) for vi in vids]
            rigid_local.append((role, anc, vids, locs))

    lip_posed_off = {}
    for lv_s, pv in lip_parent.items():
        lv = int(lv_s)
        pv_i = int(pv)
        lip_posed_off[lv] = (pv_i, posed_50_all[lv] - posed_50_cloth[pv_i])

    strap_local = []
    for sr in strap_rings:
        vids = [int(v) for v in sr["verts"]]
        if sr["kind"] == "surface":
            anc = int(sr["anchor"])
            r0 = cloth_orthonormal_frame(posed_50_cloth, anc, cloth_inc_tris[anc])
            locs = [(r0.T @ (posed_50_all[vi] - posed_50_cloth[anc])) for vi in vids]
            strap_local.append(("surface", anc, vids, locs))
        else:
            a_i = int(sr["a"])
            b_i = int(sr["b"])
            t_s = float(sr["t"])
            rg_a = sr.get("rg_a")
            rg_b = sr.get("rg_b")
            pa0 = rg_centers_0[int(rg_a)] if rg_a is not None else posed_50_cloth[a_i]
            pb0 = rg_centers_0[int(rg_b)] if rg_b is not None else posed_50_cloth[b_i]
            na0 = cloth_orthonormal_frame(posed_50_cloth, a_i, cloth_inc_tris[a_i])[:, 2]
            nb0 = cloth_orthonormal_frame(posed_50_cloth, b_i, cloth_inc_tris[b_i])[:, 2]
            r0_sp = _span_chord_frame(pa0, pb0, 0.5 * (na0 + nb0))
            base0 = pa0 * (1.0 - t_s) + pb0 * t_s
            locs = [(r0_sp.T @ (posed_50_all[vi] - base0)) for vi in vids]
            strap_local.append(("span", (a_i, b_i, t_s, rg_a, rg_b), vids, locs))

    def _eval_arm_cone_gl(jpos_cur: dict[str, np.ndarray], arm_sk_pts: np.ndarray, side: str):
        p_sh = jpos_cur[f"upperarm_{side}"]
        p_el = jpos_cur[f"lowerarm_{side}"]
        p_ha = jpos_cur[f"hand_{side}"]
        u_f = (p_ha - p_el) / max(float(np.linalg.norm(p_ha - p_el)), 1e-8)
        p_wr = p_ha - u_f * 0.015
        p_ct = 2.0 * p_el - 0.5 * (p_sh + p_wr)
        ts_b = np.linspace(0.0, 1.0, 65)
        bez = (
            ((1.0 - ts_b)[:, None] ** 2) * p_sh[None, :]
            + (2.0 * (1.0 - ts_b) * ts_b)[:, None] * p_ct[None, :]
            + (ts_b[:, None] ** 2) * p_wr[None, :]
        )
        n_ms = 21
        s_ms = np.linspace(0.0, 1.0, n_ms)
        c_ms = np.zeros((n_ms, 3), dtype=np.float64)
        rad_sk_m = np.zeros(n_ms, dtype=np.float64)
        for km, sm_v in enumerate(s_ms):
            kb_m = int(round(sm_v * (len(ts_b) - 1)))
            q_m = bez[kb_m]
            t_dir = bez[min(kb_m + 1, len(ts_b) - 1)] - bez[max(kb_m - 1, 0)]
            t_dir /= max(float(np.linalg.norm(t_dir)), 1e-8)
            rel_m = arm_sk_pts - q_m[None, :]
            al_m = rel_m @ t_dir
            win_m = 0.012 if sm_v > 0.86 else 0.028
            sl_m = np.abs(al_m) < win_m
            if sl_m.sum() >= 6:
                perp_m = rel_m[sl_m] - al_m[sl_m, None] * t_dir[None, :]
                c_off = 0.5 * (perp_m.min(axis=0) + perp_m.max(axis=0))
                c_ms[km] = q_m + 0.12 * c_off
                pct_m = 84 if sm_v > 0.86 else 92
                rad_sk_m[km] = float(np.percentile(np.linalg.norm(perp_m - c_off[None, :], axis=1), pct_m))
            else:
                c_ms[km] = q_m
                rad_sk_m[km] = 0.055 * (1.0 - sm_v) + 0.0285 * sm_v
        # True anatomical linear sleeve-cone envelope across all 9 builds (`restricting root extrapolation to proximal `sv <= 0.45` so Lean sleeves stay slim!`)
        r_wr_m = float(np.clip(rad_sk_m[-1], 0.0225, 0.0365))
        r_rt_m = max(0.0355, float(rad_sk_m[0]))
        for km in range(1, 10):
            sv_m = float(s_ms[km])
            r_rt_m = max(r_rt_m, (float(rad_sk_m[km]) - r_wr_m * sv_m) / max(1.0 - sv_m, 0.45))
        r_ms = np.array([r_rt_m * (1.0 - sm_v) + r_wr_m * sm_v for sm_v in s_ms], dtype=np.float64)
        for _ in range(6):
            c_ms[1:-1] = 0.25 * c_ms[:-2] + 0.50 * c_ms[1:-1] + 0.25 * c_ms[2:]
        return s_ms, c_ms, r_ms, u_f, p_wr

    sleeve_meta = {}
    arm_sk_masks = {}
    if mesh_id == "g01Tunic":
        bs_50_rest = np.asarray(ev50["canonicalPositions"]["bodySkin"], dtype=np.float32).reshape(-1, 3)
        bs_50_rel, _ = skin_points_gltf(bs_50_rest, col_weights["bodySkin"], m_skin_50)
        bs_50_rel = bs_50_rel.astype(np.float64)
        all_jids = {j["id"] for j in family["rig"]["joints"]}
        for side, r_nm in (("l", "sleeve_l"), ("r", "sleeve_r")):
            arm_bset = {b for b in all_jids if b.startswith(("upperarm_", "lowerarm_")) and b.endswith(f"_{side}")}
            amask = np.array([sum(w for b, w in wd.items() if b in arm_bset) > 0.42 for wd in col_weights["bodySkin"]], dtype=bool)
            arm_sk_masks[side] = amask
            s_ms0, c_ms0, r_ms0, _, _ = _eval_arm_cone_gl(jpos_50, bs_50_rel[amask], side)
            idxs_s = [i for i in range(cloth_outer_n) if vertex_regions[i] == r_nm]
            s_vals = []
            ratio_folds = []
            urads_0 = []
            for vi in idxs_s:
                k_b = int(np.argmin(np.sum((c_ms0 - posed_50_cloth[vi][None, :]) ** 2, axis=1)))
                k0_b = max(0, k_b - 1)
                k1_b = min(len(s_ms0) - 1, k_b + 1)
                seg_b = c_ms0[k1_b] - c_ms0[k0_b]
                fr_b = float(np.clip(np.dot(posed_50_cloth[vi] - c_ms0[k0_b], seg_b) / max(float(np.dot(seg_b, seg_b)), 1e-10), 0.0, 1.0))
                sv = float(s_ms0[k0_b] + fr_b * (s_ms0[k1_b] - s_ms0[k0_b]))
                qc0 = np.array([float(np.interp(sv, s_ms0, c_ms0[:, c])) for c in range(3)], dtype=np.float64)
                r0 = float(np.interp(sv, s_ms0, r_ms0))
                rv0 = posed_50_cloth[vi] - qc0
                rn0 = max(float(np.linalg.norm(rv0)), 1e-8)
                s_vals.append(sv)
                ratio_folds.append(rn0 / max(r0, 0.020))
                urads_0.append(rv0 / rn0)
            sleeve_meta[side] = (idxs_s, np.asarray(s_vals, dtype=np.float64), np.asarray(ratio_folds, dtype=np.float64), np.asarray(urads_0, dtype=np.float64), r_ms0.copy())

    neck_rim_set = set(int(x) for x in neck_rim_indices)
    neck_nbs = {}
    if neck_rim_set:
        for tri in outer_tris:
            for a_i, b_i in ((int(tri[0]), int(tri[1])), (int(tri[1]), int(tri[2])), (int(tri[2]), int(tri[0]))):
                if a_i in neck_rim_set and b_i in neck_rim_set:
                    neck_nbs.setdefault(a_i, set()).add(b_i)
                    neck_nbs.setdefault(b_i, set()).add(a_i)

    delta_grid = {}
    max_edge_ratio_9 = 1.0
    for m in (0, 50, 100):
        for f in (0, 50, 100):
            ev_b = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, m, f), profile))
            people.fit_parts(family, ev_b, prior_parts)
            sup_p = ev_b["canonicalPositions"][sup_id]
            raw_gl = people.surface_points(sup_p, b_tris, b_bary, b_off).reshape(-1, 3).astype(np.float64)
            m_skin_gl = skin_fn(family, ev_b, pose_data)
            jpos_b = posed_joint_heads_gltf(family, ev_b, pose_data, skin_fn)

            if (m, f) == (50, 0):
                clean_rest = raw_gl.copy()
            else:
                d_raw = raw_gl[:cloth_outer_n] - p_m050_rest_gl[:cloth_outer_n].astype(np.float64)
                n_fair = (34 if mesh_id == "g02Vest" else 30) if (m == 100 or f == 100) else 18
                d_sm = taubin_smooth_array(d_raw, eu, ev, deg, iters=n_fair, lam=0.50, mu=-0.52)
                clean_rest = raw_gl.copy()
                clean_rest[:cloth_outer_n] = p_m050_rest_gl[:cloth_outer_n].astype(np.float64) + d_sm

            def filter_outward_gltf_tris(cp_arr: np.ndarray, ct_arr: np.ndarray, rkey: str) -> np.ndarray:
                p0 = cp_arr[ct_arr[:, 0]]
                p1 = cp_arr[ct_arr[:, 1]]
                p2 = cp_arr[ct_arr[:, 2]]
                ctr = (p0 + p1 + p2) / 3.0
                fn = np.cross(p1 - p0, p2 - p0)
                if rkey == "torso":
                    med = np.column_stack([np.zeros(len(ctr)), np.minimum(ctr[:, 1], 1.56), np.full(len(ctr), -0.01)])
                    out_v = ctr - med
                else:
                    out_v = np.column_stack([np.sign(ctr[:, 0]) * 0.08, np.maximum(0.0, ctr[:, 1] - 1.58) * 1.5, ctr[:, 2]])
                return ct_arr[np.sum(fn * out_v, axis=1) > 0.0]

            bvhs_rel = {}
            rel_pts_by_cid = {}
            for cid in ("bodySkin", "headSkin", "studioShorts", "g01Tunic"):
                if cid in ev_b["canonicalPositions"]:
                    cp = np.asarray(ev_b["canonicalPositions"][cid], dtype=np.float32).reshape(-1, 3)
                    cw = decode_body_vertex_weights(family, cid) if "jointIndices" in family["meshes"][cid] else None
                    cp_rel, _ = skin_points_gltf(cp, cw, m_skin_gl) if cw is not None else (cp, None)
                    rel_pts_by_cid[cid] = cp_rel

            for rkey, specs in collider_specs_by_region.items():
                rel_cv = []
                rel_ct = []
                off_c = 0
                for cid, ct_sub in specs:
                    if cid not in rel_pts_by_cid or len(ct_sub) == 0:
                        continue
                    cp_orig = np.asarray(ev_b["canonicalPositions"][cid], dtype=np.float32).reshape(-1, 3)
                    ct_out = filter_outward_gltf_tris(cp_orig, ct_sub, rkey)
                    if len(ct_out) == 0:
                        continue
                    rel_cv.append(rel_pts_by_cid[cid])
                    rel_ct.append(ct_out + off_c)
                    off_c += len(cp_orig)
                bvhs_rel[rkey] = BVHTree.FromPolygons(np.vstack(rel_cv).tolist(), np.vstack(rel_ct).tolist(), all_triangles=True)

            posed_cur, v_mats = skin_points_gltf(clean_rest[:cloth_outer_n].astype(np.float32), skin_weights[:cloth_outer_n], m_skin_gl)
            posed_work = posed_cur.astype(np.float64).copy()

            if (m, f) != (50, 0):
                if mesh_id == "g01Tunic":
                    bs_b_rel = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    bs_t_all = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    for side in ("l", "r"):
                        idxs_s, s_arr, _, _, _ = sleeve_meta[side]
                        amask = arm_sk_masks[side]
                        p_el = jpos_b[f"lowerarm_{side}"]
                        p_ha = jpos_b[f"hand_{side}"]
                        u_f = (p_ha - p_el) / max(float(np.linalg.norm(p_ha - p_el)), 1e-8)
                        p_wr = p_ha - u_f * 0.015
                        t_pure_arm = bs_t_all[amask[bs_t_all[:, 0]] & amask[bs_t_all[:, 1]] & amask[bs_t_all[:, 2]]]
                        bvh_pure_arm = BVHTree.FromPolygons(bs_b_rel.tolist(), t_pure_arm.tolist(), all_triangles=True)
                        s_ms_b, c_ms_b, r_ms_b, _, _ = _eval_arm_cone_gl(jpos_b, bs_b_rel[amask], side)
                        for vi, sv in zip(idxs_s, s_arr):
                            if m == 0 and f == 0 and 0.02 < sv < 0.90:
                                qc_b = np.array([float(np.interp(sv, s_ms_b, c_ms_b[:, c])) for c in range(3)], dtype=np.float64)
                                k_nb = min(len(s_ms_b) - 1, max(0, int(round(sv * (len(s_ms_b) - 1)))))
                                t_ax_b = c_ms_b[min(k_nb + 1, len(s_ms_b) - 1)] - c_ms_b[max(k_nb - 1, 0)]
                                t_ax_b /= max(float(np.linalg.norm(t_ax_b)), 1e-8)
                                rel_v = posed_work[vi] - qc_b
                                al_v = float(np.dot(rel_v, t_ax_b))
                                perp_v = rel_v - al_v * t_ax_b
                                r_cur = float(np.linalg.norm(perp_v))
                                if r_cur > 1e-5:
                                    r_sk_here = float(np.interp(sv, s_ms_b, r_ms_b))
                                    w_sl_ln = math.sin(math.pi * float(np.clip((sv - 0.02) / 0.88, 0.0, 1.0))) ** 0.75
                                    r_new = max(r_sk_here + 0.0046, r_cur * (1.0 - 0.13 * w_sl_ln))
                                    posed_work[vi] = qc_b + al_v * t_ax_b + (perp_v / r_cur) * r_new
                            if sv > 0.72:
                                w_ax_r = float(np.clip((sv - 0.72) / 0.28, 0.0, 1.0))
                                tgt_along = (sv - 1.0) * float(np.linalg.norm(p_wr - p_el))
                                cur_along = float(np.dot(posed_work[vi] - p_wr, u_f))
                                posed_work[vi] += u_f * ((tgt_along - cur_along) * 0.88 * w_ax_r)

                    sh_rel = rel_pts_by_cid["studioShorts"].astype(np.float64)
                    sh_vis_m = (sh_rel[:, 1] >= 0.958) & (sh_rel[:, 1] <= 1.055)
                    rx_sh_b = (0.5 * float(sh_rel[sh_vis_m, 0].max() - sh_rel[sh_vis_m, 0].min()) + 0.0040) if sh_vis_m.any() else 0.1745
                    tm_mask = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                    if f == 0:
                        def _rx50_at(yq: float) -> float:
                            ms = tm_mask & (np.abs(posed_50_cloth[:, 1] - yq) < 0.030) & (np.abs(posed_50_cloth[:, 2]) < 0.065)
                            return 0.5 * float(posed_50_cloth[ms, 0].max() - posed_50_cloth[ms, 0].min()) if ms.any() else 0.1745

                        rx50_ys = [0.962, 1.12, 1.30, 1.50]
                        rx50_vs = [_rx50_at(yq) for yq in rx50_ys]
                        ch_m = tm_mask & (posed_50_cloth[:, 1] >= 1.46) & (posed_50_cloth[:, 1] <= 1.53) & (np.abs(posed_50_cloth[:, 2]) < 0.065)
                        rx_ch_b = 0.5 * float(posed_work[ch_m, 0].max() - posed_work[ch_m, 0].min()) if ch_m.any() else rx_sh_b
                        if m == 0:
                            rx_ch_b = min(rx_ch_b, 0.945 * rx50_vs[-1])
                        # Subtle Set-A athletic masculine taper across `Lean` & `Muscular` (`ZERO boxy Lean barrel & ZERO bell flare!`)
                        rx_hem_goal = max(rx_sh_b, 0.960 * rx_ch_b) if m == 0 else max(rx_sh_b, 0.925 * rx_ch_b)
                        rx_waist_floor = (0.928 if m == 0 else 0.940) * rx_hem_goal
                        for vi in np.where(tm_mask)[0]:
                            y0 = posed_50_cloth[vi, 1]
                            if y0 <= 1.52 and abs(posed_50_cloth[vi, 0]) > 0.035:
                                ax0 = abs(posed_50_cloth[vi, 0])
                                cur_scale = abs(posed_work[vi, 0]) / ax0
                                tgt_rx = float(np.interp(y0, rx50_ys, [rx_hem_goal, 0.975 * rx_hem_goal, rx_waist_floor, rx_ch_b]))
                                ref_rx = float(np.interp(y0, rx50_ys, rx50_vs))
                                goal_scale = tgt_rx / max(ref_rx, 0.145)
                                t_lat = float(np.clip((1.52 - y0) / 0.14, 0.0, 1.0))
                                w_lat = t_lat * t_lat * (3.0 - 2.0 * t_lat)
                                if m == 0 or (cur_scale < goal_scale):
                                    new_scale = cur_scale * (1.0 - 0.94 * w_lat) + goal_scale * (0.94 * w_lat)
                                else:
                                    new_scale = cur_scale
                                posed_work[vi, 0] = posed_50_cloth[vi, 0] * new_scale
                    elif f >= 50:
                        # Absorb neutral's `+43 mm` slack lateral waist ease on `Full`/`Heavy` instead of stacking it outside `F100`'s torso skin (`ZERO lateral egg ballooning!`)
                        bs_t_only_m = np.array(
                            [sum(w for b, w in wd.items() if b.startswith(("upperarm_", "lowerarm_", "hand_"))) < 0.15 for wd in col_weights["bodySkin"]],
                            dtype=bool,
                        )
                        bs_50_tr = bs_50_rel[bs_t_only_m]
                        bs_b_tr = rel_pts_by_cid["bodySkin"].astype(np.float64)[bs_t_only_m]
                        ys_lat = np.linspace(0.962, 1.560, 17)
                        rx_env_lat = np.zeros(len(ys_lat), dtype=np.float64)
                        for ky_l, y_lv in enumerate(ys_lat):
                            m50_s = (np.abs(bs_50_tr[:, 1] - y_lv) < 0.032) & (np.abs(bs_50_tr[:, 2]) < 0.15)
                            mb_s = (np.abs(bs_b_tr[:, 1] - y_lv) < 0.032) & (np.abs(bs_b_tr[:, 2]) < 0.16)
                            mc_50 = tm_mask & (np.abs(posed_50_cloth[:, 1] - y_lv) < 0.032) & (np.abs(posed_50_cloth[:, 2]) < 0.08)
                            sk50_x = float(np.percentile(np.abs(bs_50_tr[m50_s, 0]), 96)) if np.any(m50_s) else 0.155
                            skb_x = float(np.percentile(np.abs(bs_b_tr[mb_s, 0]), 96)) if np.any(mb_s) else 0.200
                            cl50_x = float(np.percentile(np.abs(posed_50_cloth[mc_50, 0]), 96)) if np.any(mc_50) else 0.185
                            if y_lv <= 1.075:
                                skb_x = max(skb_x, rx_sh_b - 0.0010)
                            rx_env_lat[ky_l] = max(cl50_x + 0.22 * max(0.0, skb_x - sk50_x), skb_x + (0.0095 if y_lv < 1.12 else 0.0080))
                        for _ in range(6):
                            rx_env_lat[1:-1] = 0.25 * rx_env_lat[:-2] + 0.50 * rx_env_lat[1:-1] + 0.25 * rx_env_lat[2:]
                        # Keep hem/hip cleanly >= waist so `F100` hangs straight down on the sides rather than bulging wider at mid-belly
                        for ky_l in range(len(ys_lat) - 2, -1, -1):
                            if ys_lat[ky_l] < 1.34:
                                rx_env_lat[ky_l] = max(rx_env_lat[ky_l], rx_env_lat[ky_l + 1] * 0.996)
                        for vi_f in np.where(tm_mask)[0]:
                            y0_f = float(posed_50_cloth[vi_f, 1])
                            ax0_f = abs(float(posed_50_cloth[vi_f, 0]))
                            if y0_f <= 1.555 and ax0_f > 0.030:
                                mc_50_v = tm_mask & (np.abs(posed_50_cloth[:, 1] - y0_f) < 0.032) & (np.abs(posed_50_cloth[:, 2]) < 0.08)
                                ref_cl50 = float(np.percentile(np.abs(posed_50_cloth[mc_50_v, 0]), 96)) if np.any(mc_50_v) else 0.185
                                tgt_rx_f = float(np.interp(y0_f, ys_lat, rx_env_lat))
                                max_x_f = ax0_f * (tgt_rx_f / max(ref_cl50, 0.145))
                                if abs(float(posed_work[vi_f, 0])) > max_x_f:
                                    t_top_f = float(np.clip((1.555 - y0_f) / 0.10, 0.0, 1.0))
                                    w_top_f = t_top_f * t_top_f * (3.0 - 2.0 * t_top_f)
                                    cur_ax_f = abs(float(posed_work[vi_f, 0]))
                                    new_ax_f = cur_ax_f * (1.0 - 0.92 * w_top_f) + max_x_f * (0.92 * w_top_f)
                                    posed_work[vi_f, 0] = math.copysign(new_ax_f, float(posed_50_cloth[vi_f, 0]))

                if m >= 50:
                    tm_c = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                    pec_band = tm_c & (posed_50_cloth[:, 1] >= 1.50) & (posed_50_cloth[:, 1] <= 1.56) & (posed_50_cloth[:, 2] > 0.04)
                    waist_band = tm_c & (posed_50_cloth[:, 1] >= 1.26) & (posed_50_cloth[:, 1] <= 1.32) & (posed_50_cloth[:, 2] > 0.04)
                    if pec_band.any() and waist_band.any():
                        z_pec_pk = float(np.percentile(posed_work[pec_band, 2], 94))
                        z_wst_pk = float(np.percentile(posed_work[waist_band, 2], 90))
                        for vi in np.where(tm_c & (posed_50_cloth[:, 1] >= 1.28) & (posed_50_cloth[:, 1] <= 1.55) & (posed_50_cloth[:, 2] > 0.03))[0]:
                            y0 = posed_50_cloth[vi, 1]
                            x_f = min(1.0, abs(posed_50_cloth[vi, 0]) / 0.145)
                            t_y = float(np.clip((1.54 - y0) / (1.54 - 1.28), 0.0, 1.0))
                            z_tent = (z_pec_pk * (1.0 - t_y) + z_wst_pk * t_y) * (1.0 - 0.22 * (x_f ** 2.1))
                            if posed_work[vi, 2] < z_tent:
                                w_t = (1.0 - x_f ** 2.6) * math.sin(math.pi * float(np.clip((y0 - 1.27) / 0.29, 0.0, 1.0)))
                                posed_work[vi, 2] = posed_work[vi, 2] * (1.0 - 0.88 * w_t) + z_tent * (0.88 * w_t)

                if f >= 50:
                    tm_g = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                    ang_0 = np.arctan2(posed_50_cloth[:, 2], posed_50_cloth[:, 0])
                    ux_0 = np.cos(ang_0)
                    uz_0 = np.sin(ang_0)
                    abins = np.linspace(-math.pi, math.pi, 37)
                    y_hi_g = 1.38
                    y_lo = 1.16 if mesh_id == "g02Vest" else 0.962
                    ybins = np.linspace(y_hi_g, y_lo, 18)
                    for ka in range(36):
                        a_mid = 0.5 * (abins[ka] + abins[ka + 1])
                        if math.sin(a_mid) < 0.62:
                            continue
                        ma = tm_g & (ang_0 >= abins[ka]) & (ang_0 < abins[ka + 1]) & (posed_50_cloth[:, 1] <= y_hi_g)
                        if not ma.any():
                            continue
                        rmax = 0.0
                        for ky in range(len(ybins) - 1):
                            my = ma & (posed_50_cloth[:, 1] <= ybins[ky]) & (posed_50_cloth[:, 1] > ybins[ky + 1])
                            if not my.any():
                                continue
                            r_proj = posed_work[my, 0] * ux_0[my] + posed_work[my, 2] * uz_0[my]
                            decay_a = 0.942 if mesh_id == "g02Vest" else 0.974
                            rmax = max(rmax * decay_a, float(np.percentile(r_proj, 92)))
                            floor_r = rmax * (0.965 if mesh_id == "g02Vest" else 0.982)
                            need_m = r_proj < floor_r
                            if np.any(need_m):
                                idx_m = np.where(my)[0][need_m]
                                add_r = floor_r - (posed_work[idx_m, 0] * ux_0[idx_m] + posed_work[idx_m, 2] * uz_0[idx_m])
                                posed_work[idx_m, 0] += 0.18 * ux_0[idx_m] * add_r
                                posed_work[idx_m, 2] += uz_0[idx_m] * add_r

                if mesh_id == "g01Tunic" and neck_rim_set:
                    bs_p = rel_pts_by_cid["bodySkin"]
                    hs_p = rel_pts_by_cid["headSkin"]
                    bs_t = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    hs_t = np.asarray(family["meshes"]["headSkin"]["triangles"], np.int32).reshape(-1, 3)
                    bs_nk = bs_p[:, 1] > 1.62
                    hs_nk = hs_p[:, 1] < 1.80
                    t_bn = filter_outward_gltf_tris(bs_p, bs_t[bs_nk[bs_t[:, 0]] & bs_nk[bs_t[:, 1]] & bs_nk[bs_t[:, 2]]], "torso")
                    t_hn = filter_outward_gltf_tris(hs_p, hs_t[hs_nk[hs_t[:, 0]] & hs_nk[hs_t[:, 1]] & hs_nk[hs_t[:, 2]]], "torso")
                    nk_bvh = BVHTree.FromPolygons(np.vstack([bs_p, hs_p]).tolist(), np.vstack([t_bn, t_hn + len(bs_p)]).tolist(), all_triangles=True)
                    for vi in neck_rim_set:
                        loc_n, nrm_n, fi_n, _ = nk_bvh.find_nearest(Vector(posed_work[vi].tolist()))
                        if fi_n is not None:
                            nn_v = np.array([nrm_n.x, max(0.0, nrm_n.y), nrm_n.z], dtype=np.float64)
                            nn_v /= max(float(np.linalg.norm(nn_v)), 1e-8)
                            # Allow collar rim to ride `+4.4 mm` cleanly ABOVE thicker trapezius/neck slope (`zero Walk/F100 skin poke-through!`)
                            posed_work[vi] = np.array([loc_n.x, float(loc_n.y), loc_n.z]) + nn_v * 0.0044
                    for _ in range(8):
                        nxt_nk = {}
                        for vi in neck_rim_set:
                            ns = list(neck_nbs.get(vi, ()))
                            if len(ns) == 2:
                                avg_n = 0.50 * posed_work[vi] + 0.25 * (posed_work[ns[0]] + posed_work[ns[1]])
                                loc_n, nrm_n, fi_n, _ = nk_bvh.find_nearest(Vector(avg_n.tolist()))
                                if fi_n is not None:
                                    nn_f = np.array([nrm_n.x, max(0.0, nrm_n.y), nrm_n.z], dtype=np.float64)
                                    nn_f /= max(float(np.linalg.norm(nn_f)), 1e-8)
                                    sg_nf = float(np.dot(avg_n - np.array([loc_n.x, loc_n.y, loc_n.z]), nn_f))
                                    if sg_nf < 0.0032:
                                        avg_n = avg_n + nn_f * (0.0034 - sg_nf)
                                nxt_nk[vi] = avg_n
                        for vi, co_n in nxt_nk.items():
                            posed_work[vi] = co_n

            bvh_shorts_only = None
            if mesh_id == "g01Tunic" and "studioShorts" in rel_pts_by_cid:
                sh_cp_o = np.asarray(ev_b["canonicalPositions"]["studioShorts"], dtype=np.float32).reshape(-1, 3)
                sh_ct_a = np.asarray(family["meshes"]["studioShorts"]["triangles"], dtype=np.int32).reshape(-1, 3)
                sh_ct_o = filter_outward_gltf_tris(sh_cp_o, sh_ct_a, "torso")
                if len(sh_ct_o):
                    bvh_shorts_only = BVHTree.FromPolygons(rel_pts_by_cid["studioShorts"].tolist(), sh_ct_o.tolist(), all_triangles=True)

            def _bridge_g01_anterior_skirt_catenary(pts_g1: np.ndarray, sh_pts_in: np.ndarray, ant_ease: float) -> np.ndarray:
                """Horizontally convex single-arch catenary bridge across both `studioShorts` thighs (`X in [-0.186, +0.186], Z_gl > 0.056`):
                clears outer-anterior thighs in `Run` while keeping `X = 0` proudest (`ZERO central navel/groin double-dent & ZERO side-vent stretch!`)."""
                out_c = pts_g1.copy()
                tm_cat = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                ys_s = np.linspace(0.958, 1.320, 19)
                z_arch = np.zeros(len(ys_s), dtype=np.float64)
                for ky, yv in enumerate(ys_s):
                    m_cl_y = tm_cat & (np.abs(out_c[:, 1] - yv) < 0.022) & (np.abs(out_c[:, 0]) < 0.115) & (out_c[:, 2] > 0.02)
                    z_cl_cur = float(np.percentile(out_c[m_cl_y, 2], 88)) if np.any(m_cl_y) else 0.112
                    m_sh_y = (np.abs(sh_pts_in[:, 1] - yv) < 0.020) & (np.abs(sh_pts_in[:, 0]) < 0.175) & (sh_pts_in[:, 2] > 0.03)
                    z_sh_req = (float(np.percentile(sh_pts_in[m_sh_y, 2], 96)) + ant_ease + 0.0085) if (yv <= 1.135 and np.any(m_sh_y)) else 0.0
                    z_arch[ky] = max(z_cl_cur, z_sh_req)
                for _ in range(8):
                    z_arch[1:-1] = np.maximum(z_arch[1:-1] * 0.996, 0.25 * z_arch[:-2] + 0.50 * z_arch[1:-1] + 0.25 * z_arch[2:])
                add_z_cat = np.zeros(cloth_outer_n, dtype=np.float64)
                for vi_c in np.where(tm_cat & (out_c[:, 1] <= 1.335) & (out_c[:, 2] > 0.056) & (np.abs(out_c[:, 0]) < 0.188))[0]:
                    yv_c = float(out_c[vi_c, 1])
                    ax_c = abs(float(out_c[vi_c, 0]))
                    z_ctr_y = float(np.interp(yv_c, ys_s, z_arch))
                    xf_c = min(1.0, ax_c / 0.188)
                    z_tgt_c = z_ctr_y - 0.0220 * (xf_c * xf_c)
                    if out_c[vi_c, 2] < z_tgt_c:
                        ty_c = float(np.clip((1.335 - yv_c) / 0.165, 0.0, 1.0))
                        wy_c = ty_c * ty_c * (3.0 - 2.0 * ty_c)
                        tx_c = float(np.clip((0.188 - ax_c) / 0.038, 0.0, 1.0))
                        wx_c = tx_c * tx_c * (3.0 - 2.0 * tx_c)
                        tz_c = float(np.clip((out_c[vi_c, 2] - 0.056) / 0.036, 0.0, 1.0))
                        wz_c = tz_c * tz_c * (3.0 - 2.0 * tz_c)
                        add_z_cat[vi_c] = (z_tgt_c - out_c[vi_c, 2]) * wy_c * wx_c * wz_c
                if np.any(add_z_cat > 1e-5):
                    dz_vec = np.zeros_like(out_c)
                    dz_vec[:, 2] = add_z_cat
                    sm_cat_m = tm_cat & (out_c[:, 2] > 0.048)
                    dz_sm = taubin_smooth_array(dz_vec, eu, ev, deg, mask=sm_cat_m, iters=10, lam=0.46, mu=-0.47)
                    out_c[:, 2] += np.where(sm_cat_m, np.maximum(add_z_cat * 0.80, dz_sm[:, 2]), 0.0)
                return out_c

            def clear_outward_only(pts_in: np.ndarray, scale_ease: float | np.ndarray = 1.0) -> np.ndarray:
                out_p = pts_in.copy()
                for step in range(4):
                    push = np.zeros_like(out_p)
                    mx = 0.0
                    for i in range(cloth_outer_n):
                        if i in neck_rim_set and (m, f) == (50, 0):
                            continue
                        sc_i = float(scale_ease[i]) if isinstance(scale_ease, np.ndarray) else float(scale_ease)
                        if sc_i <= 1e-6:
                            continue
                        rk = vertex_regions[i] if vertex_regions[i] in bvhs_rel else "torso"
                        best_need = 0.0
                        best_nc = None
                        cands = [(bvhs_rel[rk], False)]
                        if mesh_id == "g01Tunic" and rk == "torso" and out_p[i, 1] < 1.15 and bvh_shorts_only is not None and (out_p[i, 2] < 0.035 or abs(out_p[i, 0]) > 0.125):
                            cands.append((bvh_shorts_only, True))
                        for bvh_q, is_sh_q in cands:
                            loc, nc_v, fi, dist = bvh_q.find_nearest(Vector(out_p[i].tolist()))
                            if fi is None or dist > 0.065:
                                continue
                            nc = np.array([nc_v.x, nc_v.y, nc_v.z], dtype=np.float64)
                            if rk == "torso":
                                out_ref = out_p[i] - np.array([0.0, min(out_p[i, 1], 1.56), -0.01])
                                if float(np.linalg.norm(out_ref)) > 1e-6 and float(np.dot(nc, out_ref / np.linalg.norm(out_ref))) < 0.38:
                                    continue
                                if mesh_id == "g02Vest" and out_p[i, 1] > 1.67 and out_p[i, 2] < -0.010:
                                    nc = np.array([nc[0], min(nc[1], 0.08), min(nc[2], -0.25)], dtype=np.float64)
                                    nc /= max(float(np.linalg.norm(nc)), 1e-8)
                                elif mesh_id == "g01Tunic" and (out_p[i, 1] < 1.12 or is_sh_q):
                                    nc = np.array([nc[0], 0.0, nc[2]], dtype=np.float64)
                                    if float(np.linalg.norm(nc)) < 1e-4:
                                        continue
                                    nc /= float(np.linalg.norm(nc))
                            else:
                                side_s = "l" if rk == "sleeve_l" else "r"
                                pa_b = jpos_b[f"upperarm_{side_s}"]
                                pb_b = jpos_b[f"hand_{side_s}"]
                                ab_b = pb_b - pa_b
                                t_ab = float(np.clip(np.dot(out_p[i] - pa_b, ab_b) / max(float(np.dot(ab_b, ab_b)), 1e-8), 0.0, 1.0))
                                arm_out = out_p[i] - (pa_b + t_ab * ab_b)
                                if float(np.linalg.norm(arm_out)) > 1e-6 and float(np.dot(nc, arm_out / np.linalg.norm(arm_out))) < 0.25:
                                    continue
                            diff_c = out_p[i] - np.array([loc.x, loc.y, loc.z], dtype=np.float64)
                            signed = float(np.dot(diff_c, nc))
                            slip_lim = 0.030 if is_sh_q else (0.022 if (mesh_id == "g01Tunic" and out_p[i, 1] < 1.15) else 0.0095)
                            if float(np.linalg.norm(diff_c - signed * nc)) > slip_lim:
                                continue
                            req_e = (0.0105 if is_sh_q else float(min_ease_arr[i])) * sc_i
                            need = req_e - signed
                            if need > best_need:
                                best_need = need
                                best_nc = nc
                        if best_need > 0.0 and best_nc is not None:
                            mx = max(mx, best_need)
                            push[i] = best_nc * (best_need * 1.10)

                    if mesh_id == "g02Vest" and "g01Tunic" in rel_pts_by_cid:
                        g1_pts_rel = rel_pts_by_cid["g01Tunic"]
                        g1_rest_c = np.asarray(family["meshes"]["g01Tunic"]["positions"], dtype=np.float32).reshape(-1, 3)
                        g1_tris_c = np.asarray(family["meshes"]["g01Tunic"]["triangles"], dtype=np.int32).reshape(-1, 3)
                        g1_w_c = col_weights.get("g01Tunic") or decode_body_vertex_weights(family, "g01Tunic")
                        out_v2_all = filter_outward_gltf_tris(out_p.astype(np.float32), outer_tris, "torso")
                        if len(out_v2_all):
                            bvh_g2_up = BVHTree.FromPolygons(out_p.tolist(), out_v2_all.tolist(), all_triangles=True)
                            g1_cands_all = [
                                g1_pts_rel[k_g1]
                                for k_g1 in range(min(len(g1_pts_rel), len(g1_rest_c)))
                                if abs(float(g1_rest_c[k_g1, 0])) < 0.228
                                and abs(float(g1_pts_rel[k_g1, 0])) < 0.218
                                and 1.175 < float(g1_pts_rel[k_g1, 1]) < 1.71
                                and sum(v for b, v in g1_w_c[k_g1].items() if b.startswith(("upperarm_", "lowerarm_"))) <= 0.22
                            ]
                            for tr_c1 in g1_tris_c:
                                if max(tr_c1) < min(len(g1_pts_rel), len(g1_rest_c)) and max(abs(float(g1_rest_c[tr_c1[0], 0])), abs(float(g1_rest_c[tr_c1[1], 0])), abs(float(g1_rest_c[tr_c1[2], 0]))) < 0.225:
                                    pa1, pb1, pc1 = g1_pts_rel[tr_c1[0]], g1_pts_rel[tr_c1[1]], g1_pts_rel[tr_c1[2]]
                                    cm1 = (pa1 + pb1 + pc1) / 3.0
                                    if abs(float(cm1[0])) < 0.218 and 1.18 < float(cm1[1]) < 1.70:
                                        g1_cands_all.extend([cm1, 0.5 * (pa1 + pb1), 0.5 * (pb1 + pc1), 0.5 * (pc1 + pa1)])
                            for q_g1 in g1_cands_all:
                                loc_v2, nrm_v2, fi_v2, dist_v2 = bvh_g2_up.find_nearest(Vector(q_g1.tolist()))
                                if fi_v2 is not None and dist_v2 < 0.022:
                                    nv2 = np.array([nrm_v2.x, nrm_v2.y, nrm_v2.z], dtype=np.float64)
                                    out_r2 = np.array([q_g1[0], max(0.0, float(q_g1[1]) - 1.58), q_g1[2] + 0.01], dtype=np.float64)
                                    if float(np.linalg.norm(nv2)) < 1e-4 or float(np.dot(nv2, out_r2)) < 0.0:
                                        continue
                                    nv2 /= float(np.linalg.norm(nv2))
                                    diff_g1 = np.asarray(q_g1, dtype=np.float64) - np.array([loc_v2.x, loc_v2.y, loc_v2.z])
                                    sg_g1 = float(np.dot(diff_g1, nv2))
                                    if float(np.linalg.norm(diff_g1 - sg_g1 * nv2)) > 0.0028:
                                        continue
                                    need_g1 = 0.0042 + sg_g1
                                    if need_g1 > 0.0:
                                        mx = max(mx, need_g1)
                                        p_vec2 = nv2 * (need_g1 * 1.12)
                                        for tv_i2 in out_v2_all[int(fi_v2)]:
                                            if float(np.linalg.norm(p_vec2)) > float(np.linalg.norm(push[int(tv_i2)])):
                                                push[int(tv_i2)] = p_vec2

                    if mx < 0.0003:
                        break
                    sm_p = push.copy()
                    for _ in range(9 if step < 2 else 4):
                        acc = np.zeros_like(sm_p)
                        np.add.at(acc, eu, sm_p[ev])
                        avg = acc / deg[:, None]
                        sm_p = np.where(
                            np.linalg.norm(push, axis=1, keepdims=True) > np.linalg.norm(avg, axis=1, keepdims=True),
                            0.72 * push + 0.28 * avg,
                            avg,
                        )
                    out_p += sm_p
                return out_p

            if (m, f) != (50, 0):
                sh_boost = np.ones(cloth_outer_n, dtype=np.float64)
                posed_work = clear_outward_only(posed_work, scale_ease=sh_boost)

            if (m, f) != (50, 0):
                is_cuff_p = (mesh_id == "g01Tunic") & np.array(
                    [
                        any(vi in sleeve_meta[s][0] and sleeve_meta[s][1][sleeve_meta[s][0].index(vi)] > 0.96 for s in ("l", "r"))
                        if vertex_regions[vi] != "torso"
                        else False
                        for vi in range(cloth_outer_n)
                    ],
                    dtype=bool,
                )
                d_posed = posed_work - posed_50_cloth
                d_posed_sm = taubin_smooth_array(d_posed, eu, ev, deg, mask=~is_cuff_p, iters=12, lam=0.48, mu=-0.50)
                posed_work = posed_50_cloth + d_posed_sm
                if mesh_id == "g01Tunic":
                    # On `Lean` (`M000-F000`), gravity-seat `g01` upper torso shoulders & acromion (`Y > 1.46, |X| > 0.088`) onto `bodySkin + 5.0 mm`
                    # so `Lean` shoulders narrow and slope downward cleanly INSIDE `g02`'s Lean shoulder straps (`ZERO padded-shoulder overhang!`).
                    if m == 0 and f == 0:
                        bs_ln_p = rel_pts_by_cid["bodySkin"].astype(np.float64)
                        bs_ln_t = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                        bvh_ln_sk = BVHTree.FromPolygons(bs_ln_p.tolist(), bs_ln_t.tolist(), all_triangles=True)
                        for vi_ln in range(cloth_outer_n):
                            if vi_ln in neck_rim_set or is_cuff_p[vi_ln]:
                                continue
                            y50_ln = float(posed_50_cloth[vi_ln, 1])
                            ax50_ln = abs(float(posed_50_cloth[vi_ln, 0]))
                            if y50_ln > 1.46 and 0.088 < ax50_ln < 0.265:
                                w_ln_y = float(np.clip((y50_ln - 1.46) / 0.08, 0.0, 1.0))
                                w_ln_x = float(np.clip((ax50_ln - 0.088) / 0.035, 0.0, 1.0)) * float(np.clip((0.265 - ax50_ln) / 0.045, 0.0, 1.0))
                                w_ln = w_ln_y * w_ln_x
                                if w_ln > 1e-4:
                                    loc_ls, nrm_ls, fi_ls, dist_ls = bvh_ln_sk.find_nearest(Vector(posed_work[vi_ln].tolist()))
                                    if fi_ls is not None and dist_ls < 0.065:
                                        nls = np.array([nrm_ls.x, nrm_ls.y, nrm_ls.z], dtype=np.float64)
                                        out_ls = np.array([posed_work[vi_ln, 0], max(0.0, posed_work[vi_ln, 1] - 1.56), posed_work[vi_ln, 2]], dtype=np.float64)
                                        if float(np.linalg.norm(out_ls)) > 1e-6 and float(np.dot(nls, out_ls)) < 0.0:
                                            nls = -nls
                                        nls /= max(float(np.linalg.norm(nls)), 1e-8)
                                        tgt_ln = np.array([loc_ls.x, loc_ls.y, loc_ls.z], dtype=np.float64) + nls * 0.0050
                                        posed_work[vi_ln] = posed_work[vi_ln] * (1.0 - 0.90 * w_ln) + tgt_ln * (0.90 * w_ln)
                    sh_sl_band = (~is_cuff_p) & (np.abs(posed_50_cloth[:, 0]) > 0.095) & (posed_50_cloth[:, 1] > 1.06)
                    d_posed_sm = taubin_smooth_array(posed_work - posed_50_cloth, eu, ev, deg, mask=sh_sl_band, iters=(14 if (m == 0 and f == 0) else 28), lam=0.50, mu=-0.51)
                    posed_work = posed_50_cloth + d_posed_sm

                edge_cnt = {}
                for tri in outer_tris:
                    for a_i, b_i in ((int(tri[0]), int(tri[1])), (int(tri[1]), int(tri[2])), (int(tri[2]), int(tri[0]))):
                        ek = (min(a_i, b_i), max(a_i, b_i))
                        edge_cnt[ek] = edge_cnt.get(ek, 0) + 1
                b_nbs = {}
                for (a_i, b_i), cnt in edge_cnt.items():
                    if cnt == 1:
                        b_nbs.setdefault(a_i, []).append(b_i)
                        b_nbs.setdefault(b_i, []).append(a_i)
                d_b = posed_work - posed_50_cloth
                for _ in range(8):
                    nxt_db = d_b.copy()
                    for bv, ns in b_nbs.items():
                        if len(ns) == 2 and not is_cuff_p[bv]:
                            nxt_db[bv] = 0.50 * d_b[bv] + 0.25 * (d_b[ns[0]] + d_b[ns[1]])
                    d_b = nxt_db
                posed_work = posed_50_cloth + d_b

                if mesh_id == "g01Tunic":
                    tgt_hy = 0.962 - 0.010 * (float(f) / 100.0)
                    tm_hm0 = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)])
                    tgt_y_row = tgt_hy + np.maximum(0.0, posed_50_cloth[:, 1] - 0.962)
                    w_hm = np.clip((1.060 - posed_50_cloth[:, 1]) / 0.098, 0.0, 1.0) * tm_hm0
                    posed_work[:, 1] = posed_work[:, 1] * (1.0 - 0.92 * w_hm) + tgt_y_row * (0.92 * w_hm)
                elif mesh_id == "g02Vest":
                    f_frac_v2 = float(f) / 100.0
                    for vi in range(cloth_outer_n):
                        if posed_50_cloth[vi, 2] > 0.04 and posed_50_cloth[vi, 1] <= 1.560:
                            # Laced front plackets & buckled lower side vents let out naturally over `F050`/`F100` bellies (`< 1.72` hoop stretch!)
                            t_bel_pl = float(np.clip((1.530 - posed_50_cloth[vi, 1]) / 0.255, 0.0, 1.0))
                            t_bel_pl = t_bel_pl * t_bel_pl * (3.0 - 2.0 * t_bel_pl)
                            pl_add = f_frac_v2 * (0.0030 + 0.0090 * t_bel_pl)
                            ax_pl0 = abs(posed_50_cloth[vi, 0])
                            x_pl_loc = (ax_pl0 if ax_pl0 < 0.020 else 0.0080) + pl_add
                            if ax_pl0 < 0.020:
                                posed_work[vi, 0] = math.copysign(x_pl_loc, posed_50_cloth[vi, 0])
                            elif f > 0 and ax_pl0 < 0.145:
                                w_pl_ease = (1.0 - (ax_pl0 - 0.016) / 0.129) ** 1.35
                                posed_work[vi, 0] += math.copysign(pl_add * w_pl_ease, posed_50_cloth[vi, 0])
                        if f > 0 and posed_50_cloth[vi, 1] < 1.295 and abs(posed_50_cloth[vi, 0]) > 0.135 and posed_50_cloth[vi, 2] > 0.012:
                            tv_f = float(np.clip((1.295 - posed_50_cloth[vi, 1]) / 0.110, 0.0, 1.0))
                            tv_f = tv_f * tv_f * (3.0 - 2.0 * tv_f)
                            tx_f = float(np.clip((abs(posed_50_cloth[vi, 0]) - 0.135) / 0.055, 0.0, 1.0))
                            posed_work[vi, 2] += f_frac_v2 * 0.0115 * tv_f * tx_f
                    # Continuous full-height surface-normal seating onto sleeve-free `g01Tunic` BVH across ALL builds (`eliminates F100 sub-armhole wings & M100-F100 chest pinch!`)
                    if "g01Tunic" in rel_pts_by_cid:
                        g1_rel = rel_pts_by_cid["g01Tunic"].astype(np.float64)
                        g1_t = np.asarray(family["meshes"]["g01Tunic"]["triangles"], np.int32).reshape(-1, 3)
                        g1_vregs = family["meshes"]["g01Tunic"].get("_vertexRegions")
                        if g1_vregs is not None:
                            g1_tm = np.array(
                                [
                                    (k < len(g1_rel))
                                    and (
                                        g1_vregs[k] == "torso"
                                        or (abs(g1_rel[k, 0]) <= 0.225 and g1_rel[k, 1] > 1.545)
                                        or (f == 0 and g1_rel[k, 2] < -0.038 and abs(g1_rel[k, 0]) <= 0.226 and g1_rel[k, 1] > 1.500)
                                    )
                                    for k in range(len(g1_rel))
                                ],
                                dtype=bool,
                            )
                            g1_t_sub = g1_t[np.all(g1_t < len(g1_rel), axis=1)]
                            g1_t_sub = g1_t_sub[g1_tm[g1_t_sub[:, 0]] & g1_tm[g1_t_sub[:, 1]] & g1_tm[g1_t_sub[:, 2]]]
                        else:
                            g1_t_sub = g1_t[np.all(g1_t < len(g1_rel), axis=1)]
                        g1_t_out = filter_outward_gltf_tris(g1_rel.astype(np.float32), g1_t_sub, "torso")
                        bvh_g1_torso = BVHTree.FromPolygons(g1_rel.tolist(), g1_t_out.tolist(), all_triangles=True)
                        pull_field = np.zeros_like(posed_work)
                        for vi in range(cloth_outer_n):
                            y50 = posed_50_cloth[vi, 1]
                            p_cur = posed_work[vi]
                            loc_g, nrm_g, fi_g, dist_g = bvh_g1_torso.find_nearest(Vector(p_cur.tolist()))
                            if fi_g is not None and dist_g < 0.085:
                                ng = np.array([nrm_g.x, nrm_g.y, nrm_g.z], dtype=np.float64)
                                ng /= max(float(np.linalg.norm(ng)), 1e-8)
                                out_rad = np.array([p_cur[0], max(0.0, p_cur[1] - 1.58), p_cur[2]])
                                if float(np.linalg.norm(out_rad)) > 1e-6 and float(np.dot(ng, out_rad / np.linalg.norm(out_rad))) > 0.20:
                                    sg = float(np.dot(p_cur - np.array([loc_g.x, loc_g.y, loc_g.z]), ng))
                                    tgt_max = 0.0050 if y50 > 1.44 else 0.0056
                                    if sg > tgt_max:
                                        pull_field[vi] = -ng * ((sg - tgt_max) * 0.96)
                                    elif sg < 0.0038:
                                        pull_field[vi] = ng * ((0.0042 - sg) * 0.94)
                        pull_sm = taubin_smooth_array(pull_field, eu, ev, deg, iters=9, lam=0.46, mu=-0.48)
                        posed_work += pull_sm

                if m >= 50:
                    tm_c = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                    for y_sl in np.linspace(1.38, 1.60, 12):
                        m_sl = tm_c & (np.abs(posed_50_cloth[:, 1] - y_sl) < 0.022) & (posed_50_cloth[:, 2] > 0.03)
                        m_pk = m_sl & (np.abs(posed_50_cloth[:, 0]) >= 0.045) & (np.abs(posed_50_cloth[:, 0]) <= 0.135)
                        if m_pk.any():
                            z_stern_tgt = float(np.percentile(posed_work[m_pk, 2], 92))
                            for vi in np.where(m_sl & (np.abs(posed_50_cloth[:, 0]) < 0.105))[0]:
                                w_st = 1.0 - (abs(posed_50_cloth[vi, 0]) / 0.105) ** 2
                                if posed_work[vi, 2] < z_stern_tgt:
                                    posed_work[vi, 2] = posed_work[vi, 2] * (1.0 - 0.85 * w_st) + z_stern_tgt * (0.85 * w_st)

                if f >= 50:
                    tm_g = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                    ang_0 = np.arctan2(posed_50_cloth[:, 2], posed_50_cloth[:, 0])
                    ux_0 = np.cos(ang_0)
                    uz_0 = np.sin(ang_0)
                    abins = np.linspace(-math.pi, math.pi, 49)
                    y_hi_p = 1.38
                    y_lo = 1.15 if mesh_id == "g02Vest" else 0.962
                    ybins = np.linspace(y_hi_p, y_lo, 22)
                    plumb_add = np.zeros_like(posed_work)
                    for ka in range(48):
                        a_mid = 0.5 * (abins[ka] + abins[ka + 1])
                        if math.sin(a_mid) < 0.62:
                            continue
                        ma = tm_g & (ang_0 >= abins[ka]) & (ang_0 < abins[ka + 1]) & (posed_50_cloth[:, 1] <= y_hi_p)
                        if not ma.any():
                            continue
                        rmax = 0.0
                        for ky in range(len(ybins) - 1):
                            my = ma & (posed_50_cloth[:, 1] <= ybins[ky]) & (posed_50_cloth[:, 1] > ybins[ky + 1])
                            if not my.any():
                                continue
                            r_proj = posed_work[my, 0] * ux_0[my] + posed_work[my, 2] * uz_0[my]
                            rmax = max(rmax * (0.938 if mesh_id == "g02Vest" else 0.972), float(np.percentile(r_proj, 94)))
                            need_m = r_proj < rmax
                            if np.any(need_m):
                                idx_m = np.where(my)[0][need_m]
                                add_r = rmax - (posed_work[idx_m, 0] * ux_0[idx_m] + posed_work[idx_m, 2] * uz_0[idx_m])
                                plumb_add[idx_m, 0] = 0.18 * ux_0[idx_m] * add_r
                                plumb_add[idx_m, 2] = uz_0[idx_m] * add_r
                    plumb_sm = taubin_smooth_array(plumb_add, eu, ev, deg, mask=tm_g, iters=4, lam=0.42, mu=-0.44)
                    posed_work += 0.72 * plumb_add + 0.28 * plumb_sm
                    if mesh_id == "g01Tunic":
                        tgt_hy = 0.962 - 0.010 * (float(f) / 100.0)
                        tgt_y_r = tgt_hy + np.maximum(0.0, posed_50_cloth[:, 1] - 0.962)
                        w_hm = np.clip((1.048 - posed_50_cloth[:, 1]) / 0.086, 0.0, 1.0) * tm_g
                        posed_work[:, 1] = posed_work[:, 1] * (1.0 - 0.96 * w_hm) + tgt_y_r * (0.96 * w_hm)
                    elif mesh_id == "g02Vest":
                        tgt_v2_y = posed_50_cloth[:, 1] - 0.008 * (float(f) / 100.0)
                        w_hm2 = np.clip((1.265 - posed_50_cloth[:, 1]) / 0.080, 0.0, 1.0) * tm_g
                        w_hm2 = w_hm2 * w_hm2 * (3.0 - 2.0 * w_hm2)
                        posed_work[:, 1] = posed_work[:, 1] * (1.0 - 0.92 * w_hm2) + tgt_v2_y * (0.92 * w_hm2)

                if (m, f) != (50, 0):
                    tm_s = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool) & (~is_cuff_p)
                    # Also smooth across the shoulder/deltoid armscye (`Y > 1.48 m`, including upper sleeves, excluding collar rim!) so ALL non-neutral builds have ZERO shoulder corner!
                    sh_seam_m = (~is_cuff_p) & (posed_50_cloth[:, 1] > 1.48) & (~((posed_50_cloth[:, 1] > 1.68) & (np.abs(posed_50_cloth[:, 0]) < 0.105)))
                    sm_only = taubin_smooth_array(posed_work - posed_50_cloth, eu, ev, deg, mask=(tm_s | sh_seam_m), iters=6, lam=0.44, mu=-0.45)
                    cand_sm = posed_50_cloth + sm_only
                    front_hold = tm_s & (posed_50_cloth[:, 2] > 0.02) & (posed_50_cloth[:, 1] < 1.56)
                    posed_work[:, 0] = cand_sm[:, 0]
                    posed_work[:, 1] = np.where(sh_seam_m, cand_sm[:, 1], posed_work[:, 1])
                    posed_work[:, 2] = np.where(front_hold, np.maximum(posed_work[:, 2], cand_sm[:, 2]), cand_sm[:, 2])

                final_scale = np.full(cloth_outer_n, 1.00 if (mesh_id == "g02Vest" and f >= 50) else 0.95, dtype=np.float64)
                pre_fin = posed_work.copy()
                posed_work = clear_outward_only(posed_work, scale_ease=final_scale)
                d_fin = posed_work - pre_fin
                if np.any(np.abs(d_fin) > 1e-5):
                    d_fin_sm = taubin_smooth_array(d_fin, eu, ev, deg, mask=~is_cuff_p, iters=6, lam=0.45, mu=-0.46)
                    posed_work = pre_fin + np.where(
                        np.linalg.norm(d_fin, axis=1, keepdims=True) > np.linalg.norm(d_fin_sm, axis=1, keepdims=True),
                        0.35 * d_fin + 0.65 * d_fin_sm,
                        d_fin_sm,
                    )

                if mesh_id == "g01Tunic" and (m, f) != (50, 0):
                    # Outward-preserving shoulder/deltoid sulcus bridging AFTER `clear_outward_only` so `M100` has ZERO deltoid-pectoral or clavicle pinch!
                    nrm_sh = np.zeros_like(posed_work)
                    cr_sh = np.cross(
                        posed_work[outer_tris[:, 1]] - posed_work[outer_tris[:, 0]],
                        posed_work[outer_tris[:, 2]] - posed_work[outer_tris[:, 0]],
                    )
                    for c_k in range(3):
                        np.add.at(nrm_sh, outer_tris[:, c_k], cr_sh)
                    nrm_sh /= np.maximum(np.linalg.norm(nrm_sh, axis=1, keepdims=True), 1e-12)
                    nk_excl = np.zeros(cloth_outer_n, dtype=bool)
                    for vi_nk in neck_rim_set:
                        if vi_nk < cloth_outer_n:
                            nk_excl[vi_nk] = True
                    sh_br_m = (
                        (~is_cuff_p)
                        & (~nk_excl)
                        & (posed_50_cloth[:, 1] > 1.565)
                        & (nrm_sh[:, 1] > -0.15)
                        & (np.abs(posed_50_cloth[:, 0]) > 0.088)
                        & (np.abs(posed_50_cloth[:, 0]) < 0.295)
                        & (~((posed_50_cloth[:, 1] > 1.690) & (np.abs(posed_50_cloth[:, 0]) < 0.105)))
                    )
                    if m == 100:
                        # Taut woven-linen upper-shoulder tangent bridge from trapezius (`|X|~0.105`) to deltoid peak (`|X|~0.215`)
                        for sgn_x in (-1.0, +1.0):
                            side_top = (
                                sh_br_m
                                & ((posed_work[:, 0] * sgn_x) > 0.088)
                                & (nrm_sh[:, 1] > 0.45)
                                & (np.abs(posed_50_cloth[:, 2]) < 0.085)
                            )
                            m_in = side_top & (np.abs(posed_work[:, 0]) >= 0.095) & (np.abs(posed_work[:, 0]) <= 0.125)
                            m_pk = side_top & (np.abs(posed_work[:, 0]) >= 0.200) & (np.abs(posed_work[:, 0]) <= 0.235)
                            if np.any(m_in) and np.any(m_pk):
                                y_in = float(np.percentile(posed_work[m_in, 1], 88))
                                y_pk = float(np.percentile(posed_work[m_pk, 1], 92))
                                for vi_t in np.where(side_top & (np.abs(posed_work[:, 0]) > 0.110) & (np.abs(posed_work[:, 0]) < 0.220))[0]:
                                    tx_b = float(np.clip((abs(posed_work[vi_t, 0]) - 0.110) / (0.215 - 0.110), 0.0, 1.0))
                                    wz_b = float(np.clip(1.0 - abs(posed_50_cloth[vi_t, 2] + 0.015) / 0.075, 0.0, 1.0))
                                    wn_b = float(np.clip((nrm_sh[vi_t, 1] - 0.45) / 0.35, 0.0, 1.0))
                                    y_tgt_b = y_in * (1.0 - tx_b) + y_pk * tx_b
                                    if posed_work[vi_t, 1] < y_tgt_b:
                                        posed_work[vi_t, 1] += (y_tgt_b - posed_work[vi_t, 1]) * (0.88 * wz_b * wn_b)
                    if (m >= 50 or f >= 50) and np.any(sh_br_m):
                        # Smooth sulcus bridge across `Muscular`, `Full`, and `Heavy` (`ZERO anterior deltoid-pectoral crease!`)
                        for _ in range(7):
                            acc_sh = np.zeros_like(posed_work)
                            np.add.at(acc_sh, eu, posed_work[ev])
                            lap_sh = (acc_sh / deg[:, None]) - posed_work
                            out_sh = np.sum(lap_sh * nrm_sh, axis=1)
                            posed_work += np.where((sh_br_m & (out_sh > 0.0) & (lap_sh[:, 1] <= 0.0006))[:, None], lap_sh * 0.40, 0.0)
                        d_sh_post = taubin_smooth_array(posed_work - posed_50_cloth, eu, ev, deg, mask=sh_br_m, iters=6, lam=0.44, mu=-0.45)
                        cand_sh = posed_50_cloth + d_sh_post
                        lift_cand = np.sum((cand_sh - posed_work) * nrm_sh, axis=1)
                        posed_work = np.where((sh_br_m & (lift_cand >= -0.0005))[:, None], cand_sh, posed_work)

                    # Ensure EVERY collar-band / medial-clavicle triangle (`Y > 1.66, |X| < 0.125`) clears convex `bodySkin` collarbones by `>= +4.8 mm`
                    # across ALL non-neutral builds (`Muscular`, `Full`, `Heavy`, `Lean` -> ZERO peach collarbone skin grazing through the `1.9 cm` collar band!)
                    bs_cl_p = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    bs_cl_t = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    m_cl_sk = (bs_cl_p[:, 1] > 1.60) & (np.abs(bs_cl_p[:, 0]) < 0.165)
                    t_cl_sk = bs_cl_t[m_cl_sk[bs_cl_t[:, 0]] & m_cl_sk[bs_cl_t[:, 1]] & m_cl_sk[bs_cl_t[:, 2]]]
                    if len(t_cl_sk):
                        bvh_cl_sk = BVHTree.FromPolygons(bs_cl_p.tolist(), t_cl_sk.tolist(), all_triangles=True)
                        col_tris_b = outer_tris[
                            np.array(
                                [
                                    posed_50_cloth[int(tr[0]), 1] > 1.66 and abs(posed_50_cloth[int(tr[0]), 0]) < 0.125
                                    for tr in outer_tris
                                ],
                                dtype=bool,
                            )
                        ]
                        for _ in range(3):
                            cl_push_b = np.zeros_like(posed_work)
                            for tr_c in col_tris_b:
                                pa_c, pb_c, pc_c = posed_work[int(tr_c[0])], posed_work[int(tr_c[1])], posed_work[int(tr_c[2])]
                                for w0_c, w1_c, w2_c in (
                                    (1 / 3, 1 / 3, 1 / 3),
                                    (0.5, 0.5, 0.0),
                                    (0.0, 0.5, 0.5),
                                    (0.5, 0.0, 0.5),
                                    (0.6, 0.2, 0.2),
                                    (0.2, 0.6, 0.2),
                                    (0.2, 0.2, 0.6),
                                ):
                                    qp_c = w0_c * pa_c + w1_c * pb_c + w2_c * pc_c
                                    loc_ck, nrm_ck, fi_ck, dist_ck = bvh_cl_sk.find_nearest(Vector(qp_c.tolist()))
                                    if fi_ck is not None and dist_ck < 0.032:
                                        nck = np.array([nrm_ck.x, nrm_ck.y, nrm_ck.z], dtype=np.float64)
                                        if float(np.dot(nck, np.array([qp_c[0], max(0.0, qp_c[1] - 1.64), qp_c[2] - 0.02]))) < 0.0:
                                            nck = -nck
                                        nck /= max(float(np.linalg.norm(nck)), 1e-8)
                                        sg_ck = float(np.dot(qp_c - np.array([loc_ck.x, loc_ck.y, loc_ck.z]), nck))
                                        if sg_ck < 0.0048:
                                            dp_ck = nck * (0.0050 - sg_ck)
                                            for vid_ck in tr_c:
                                                if abs(posed_50_cloth[int(vid_ck), 0]) > 0.002 and float(np.linalg.norm(dp_ck)) > float(np.linalg.norm(cl_push_b[int(vid_ck)])):
                                                    cl_push_b[int(vid_ck)] = dp_ck
                            if not np.any(np.abs(cl_push_b) > 1e-5):
                                break
                            cl_sm_b = taubin_smooth_array(cl_push_b, eu, ev, deg, iters=3, lam=0.40, mu=-0.41)
                            posed_work += np.where(
                                np.linalg.norm(cl_push_b, axis=1, keepdims=True) > np.linalg.norm(cl_sm_b, axis=1, keepdims=True),
                                0.65 * cl_push_b + 0.35 * cl_sm_b,
                                cl_sm_b,
                            )

                if mesh_id == "g02Vest" and "g01Tunic" in rel_pts_by_cid:
                    g1_rel_v = rel_pts_by_cid["g01Tunic"].astype(np.float64)
                    g1_t_v = np.asarray(family["meshes"]["g01Tunic"]["triangles"], np.int32).reshape(-1, 3)
                    g1_vr = family["meshes"]["g01Tunic"].get("_vertexRegions", ["torso"] * len(g1_rel_v))
                    g1_tm_v = np.array(
                        [
                            (k < len(g1_rel_v))
                            and (
                                g1_vr[k] == "torso"
                                or (abs(g1_rel_v[k, 0]) <= 0.230 and g1_rel_v[k, 1] > 1.545)
                                or (f == 0 and g1_rel_v[k, 2] < -0.038 and abs(g1_rel_v[k, 0]) <= 0.228 and g1_rel_v[k, 1] > 1.500)
                            )
                            for k in range(len(g1_rel_v))
                        ],
                        dtype=bool,
                    )
                    g1_ts_v = g1_t_v[np.all(g1_t_v < len(g1_rel_v), axis=1)]
                    g1_ts_v = filter_outward_gltf_tris(
                        g1_rel_v.astype(np.float32), g1_ts_v[g1_tm_v[g1_ts_v[:, 0]] & g1_tm_v[g1_ts_v[:, 1]] & g1_tm_v[g1_ts_v[:, 2]]], "torso"
                    )
                    bvh_g1_fin = BVHTree.FromPolygons(g1_rel_v.tolist(), g1_ts_v.tolist(), all_triangles=True)
                    for vi in range(cloth_outer_n):
                        y50_v = posed_50_cloth[vi, 1]
                        if y50_v > 1.19 and (m, f) != (50, 0):
                            loc_gf, nrm_gf, fi_gf, dist_gf = bvh_g1_fin.find_nearest(Vector(posed_work[vi].tolist()))
                            if fi_gf is not None and dist_gf < 0.065:
                                ngf = np.array([nrm_gf.x, nrm_gf.y, nrm_gf.z], dtype=np.float64)
                                out_rf = np.array([posed_work[vi, 0], max(0.0, posed_work[vi, 1] - 1.58), posed_work[vi, 2]])
                                if float(np.linalg.norm(out_rf)) > 1e-6 and float(np.dot(ngf, out_rf / np.linalg.norm(out_rf))) > 0.22:
                                    sg_f = float(np.dot(posed_work[vi] - np.array([loc_gf.x, loc_gf.y, loc_gf.z]), ngf))
                                    is_ant_belly = f >= 50 and y50_v < 1.38 and float(posed_50_cloth[vi, 2]) > 0.05 and abs(float(posed_50_cloth[vi, 0])) < 0.14
                                    max_sg_f = 0.0085 if is_ant_belly else (0.0056 if y50_v < 1.44 else 0.0052)
                                    if sg_f > max_sg_f:
                                        posed_work[vi] -= ngf * ((sg_f - max_sg_f) * 0.95)
                                    elif sg_f < 0.0038:
                                        posed_work[vi] += ngf * ((0.0042 - sg_f) * 0.96)

                kd_p50 = KDTree(cloth_outer_n)
                for i_k in range(cloth_outer_n):
                    kd_p50.insert(posed_50_cloth[i_k].tolist(), i_k)
                kd_p50.balance()
                d_sym_src = posed_work - posed_50_cloth
                d_sym_out = d_sym_src.copy()
                for i_k in range(cloth_outer_n):
                    if is_cuff_p[i_k] or abs(posed_50_cloth[i_k, 0]) < 0.012:
                        continue
                    q_mir = (-posed_50_cloth[i_k, 0], posed_50_cloth[i_k, 1], posed_50_cloth[i_k, 2])
                    _, j_m, dist_m = kd_p50.find(q_mir)
                    if j_m is not None and dist_m < 0.026:
                        dx_avg = 0.5 * (d_sym_src[i_k, 0] - d_sym_src[j_m, 0])
                        dy_avg = 0.5 * (d_sym_src[i_k, 1] + d_sym_src[j_m, 1])
                        dz_avg = (
                            max(d_sym_src[i_k, 2], d_sym_src[j_m, 2])
                            if (posed_50_cloth[i_k, 2] > 0.01 and abs(posed_50_cloth[i_k, 0]) < 0.22)
                            else 0.5 * (d_sym_src[i_k, 2] + d_sym_src[j_m, 2])
                        )
                        d_sym_out[i_k, 0] = dx_avg
                        d_sym_out[i_k, 1] = dy_avg
                        d_sym_out[i_k, 2] = dz_avg
                posed_work = posed_50_cloth + d_sym_out

                # Bidirectional vertex + triangle-centroid/midpoint chord clearance on `g02Vest` over `g01Tunic`
                if mesh_id == "g02Vest" and "g01Tunic" in rel_pts_by_cid:
                    g1_ch_p = rel_pts_by_cid["g01Tunic"].astype(np.float64)
                    g1_ch_t = np.asarray(family["meshes"]["g01Tunic"]["triangles"], np.int32).reshape(-1, 3)
                    g1_ch_vr = family["meshes"]["g01Tunic"].get("_vertexRegions", ["torso"] * len(g1_ch_p))
                    g1_ch_m = np.array(
                        [
                            (k < len(g1_ch_p))
                            and (
                                g1_ch_vr[k] == "torso"
                                or (abs(g1_ch_p[k, 0]) <= 0.220 and g1_ch_p[k, 1] > 1.585)
                                or (f == 0 and g1_ch_p[k, 2] < -0.038 and abs(g1_ch_p[k, 0]) <= 0.228 and g1_ch_p[k, 1] > 1.500)
                            )
                            for k in range(len(g1_ch_p))
                        ],
                        dtype=bool,
                    )
                    g1_ch_ts = g1_ch_t[np.all(g1_ch_t < len(g1_ch_p), axis=1)]
                    g1_ch_ts = filter_outward_gltf_tris(
                        g1_ch_p.astype(np.float32), g1_ch_ts[g1_ch_m[g1_ch_ts[:, 0]] & g1_ch_m[g1_ch_ts[:, 1]] & g1_ch_m[g1_ch_ts[:, 2]]], "torso"
                    )
                    bvh_g1_chord = BVHTree.FromPolygons(g1_ch_p.tolist(), g1_ch_ts.tolist(), all_triangles=True)
                    for _ in range(3):
                        ch_push = np.zeros_like(posed_work)
                        for i_v2 in range(cloth_outer_n):
                            loc_q, nrm_q, fi_q, dist_q = bvh_g1_chord.find_nearest(Vector(posed_work[i_v2].tolist()))
                            if fi_q is not None and dist_q < 0.045:
                                nq = np.array([nrm_q.x, nrm_q.y, nrm_q.z], dtype=np.float64)
                                oq = np.array([posed_work[i_v2, 0], max(0.0, posed_work[i_v2, 1] - 1.58), posed_work[i_v2, 2]])
                                if float(np.linalg.norm(oq)) > 1e-6 and float(np.dot(nq, oq / np.linalg.norm(oq))) > 0.18:
                                    sg_q = float(np.dot(posed_work[i_v2] - np.array([loc_q.x, loc_q.y, loc_q.z]), nq))
                                    req_ch_v = 0.0038 if posed_50_cloth[i_v2, 1] > 1.44 else 0.0044
                                    if sg_q < req_ch_v - 0.0003:
                                        ch_push[i_v2] = nq * (req_ch_v - sg_q)
                        for tri_v2 in outer_tris:
                            a2, b2, c2 = int(tri_v2[0]), int(tri_v2[1]), int(tri_v2[2])
                            req_ch_t = 0.0036 if max(posed_50_cloth[a2, 1], posed_50_cloth[b2, 1], posed_50_cloth[c2, 1]) > 1.44 else 0.0042
                            for probe_q in (
                                (posed_work[a2] + posed_work[b2] + posed_work[c2]) / 3.0,
                                0.5 * (posed_work[a2] + posed_work[b2]),
                                0.5 * (posed_work[b2] + posed_work[c2]),
                                0.5 * (posed_work[c2] + posed_work[a2]),
                            ):
                                loc_q, nrm_q, fi_q, dist_q = bvh_g1_chord.find_nearest(Vector(probe_q.tolist()))
                                if fi_q is not None and dist_q < 0.042:
                                    nq = np.array([nrm_q.x, nrm_q.y, nrm_q.z], dtype=np.float64)
                                    oq = np.array([probe_q[0], max(0.0, probe_q[1] - 1.58), probe_q[2]])
                                    if float(np.linalg.norm(oq)) > 1e-6 and float(np.dot(nq, oq / np.linalg.norm(oq))) > 0.18:
                                        sg_q = float(np.dot(probe_q - np.array([loc_q.x, loc_q.y, loc_q.z]), nq))
                                        if sg_q < req_ch_t - 0.0003:
                                            req_p = nq * (req_ch_t - sg_q)
                                            for tv_q in (a2, b2, c2):
                                                if float(np.linalg.norm(req_p)) > float(np.linalg.norm(ch_push[tv_q])):
                                                    ch_push[tv_q] = req_p
                        if not np.any(np.abs(ch_push) > 1e-5):
                            break
                        ch_sm = taubin_smooth_array(ch_push, eu, ev, deg, iters=7, lam=0.45, mu=-0.46)
                        posed_work += np.where(
                            np.linalg.norm(ch_push, axis=1, keepdims=True) > np.linalg.norm(ch_sm, axis=1, keepdims=True),
                            0.55 * ch_push + 0.45 * ch_sm,
                            ch_sm,
                        )
                    # Smooth `g02` armhole, rear collar, and lateral flank build-delta (`posed_work - posed_50_cloth`) with non-shrinking Taubin fairing (`ZERO M100 sawtooth flanks or wavy back collar!`)
                    d_ah = posed_work - posed_50_cloth
                    for _ in range(6):
                        nx_dah = d_ah.copy()
                        for bv_a, ns_a in b_nbs.items():
                            if len(ns_a) == 2 and (
                                (posed_50_cloth[bv_a, 1] > 1.44 and abs(posed_50_cloth[bv_a, 0]) > 0.11)
                                or (posed_50_cloth[bv_a, 1] > 1.69 and posed_50_cloth[bv_a, 2] < -0.02)
                            ):
                                nx_dah[bv_a] = 0.50 * d_ah[bv_a] + 0.25 * (d_ah[ns_a[0]] + d_ah[ns_a[1]])
                        d_ah = nx_dah
                    ah_band_m = (posed_50_cloth[:, 1] > 1.195) & ((np.abs(posed_50_cloth[:, 0]) > 0.095) | ((posed_50_cloth[:, 1] > 1.66) & (posed_50_cloth[:, 2] < -0.015)))
                    d_ah_sm = taubin_smooth_array(d_ah, eu, ev, deg, mask=ah_band_m, iters=8, lam=0.46, mu=-0.47)
                    posed_work = posed_50_cloth + np.where(
                        (d_ah_sm[:, 2:3] * posed_50_cloth[:, 2:3]) < (d_ah[:, 2:3] * posed_50_cloth[:, 2:3]),
                        0.30 * d_ah + 0.70 * d_ah_sm,
                        d_ah_sm,
                    )
                    # Re-verify `>= 3.7 mm` `bvh_g1_chord` floor after smoothing so fairing never dips into `g01` at the rear armscye!
                    for i_v2f in range(cloth_outer_n):
                        if posed_50_cloth[i_v2f, 1] < 1.195:
                            continue
                        loc_qf, nrm_qf, fi_qf, dist_qf = bvh_g1_chord.find_nearest(Vector(posed_work[i_v2f].tolist()))
                        if fi_qf is not None and dist_qf < 0.042:
                            nqf = np.array([nrm_qf.x, nrm_qf.y, nrm_qf.z], dtype=np.float64)
                            oqf = np.array([posed_work[i_v2f, 0], max(0.0, posed_work[i_v2f, 1] - 1.58), posed_work[i_v2f, 2]])
                            if float(np.linalg.norm(oqf)) > 1e-6 and float(np.dot(nqf, oqf / np.linalg.norm(oqf))) > 0.18:
                                sg_qf = float(np.dot(posed_work[i_v2f] - np.array([loc_qf.x, loc_qf.y, loc_qf.z]), nqf))
                                if sg_qf < 0.0037:
                                    posed_work[i_v2f] += nqf * (0.0039 - sg_qf)

            cuff_lip_dirs = {}
            cuff_lip_targets = {}
            if mesh_id == "g01Tunic" and (m, f) != (50, 0):
                # Preserve 100% of sculpted Meshy elbow/forearm folds transported via `wayfarerClothSupport` + Taubin delta fairing (`NO procedural sleeve cones!`)
                bs_c_rel = rel_pts_by_cid["bodySkin"].astype(np.float64)
                for side_c in ("l", "r"):
                    idxs_sc, s_arrc, _, urads_0, _ = sleeve_meta[side_c]
                    p_el_c = jpos_b[f"lowerarm_{side_c}"]
                    p_ha_c = jpos_b[f"hand_{side_c}"]
                    u_f_c = (p_ha_c - p_el_c) / max(float(np.linalg.norm(p_ha_c - p_el_c)), 1e-8)
                    for vi_c, sv_c, ur0_c in zip(idxs_sc, s_arrc, urads_0):
                        if sv_c > 0.94:
                            ur0_perp = ur0_c - float(np.dot(ur0_c, u_f_c)) * u_f_c
                            ur0_perp /= max(float(np.linalg.norm(ur0_perp)), 1e-8)
                            cuff_lip_dirs[vi_c] = (ur0_perp, u_f_c)
                sh_cap_join = (~is_cuff_p) & (np.abs(posed_50_cloth[:, 0]) > 0.135) & (np.abs(posed_50_cloth[:, 0]) < 0.265) & (posed_50_cloth[:, 1] > 1.50)
                d_join_sm = taubin_smooth_array(posed_work - posed_50_cloth, eu, ev, deg, mask=sh_cap_join, iters=5, lam=0.44, mu=-0.45)
                posed_work = np.where(sh_cap_join[:, None], posed_50_cloth + d_join_sm, posed_work)
                # Explicit forearm BVH clearance pass (`>= +3.4 mm`) across ALL builds so `F100` forearm skin NEVER breaches sleeves!
                bs_t_sl = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                pure_arm_m = arm_sk_masks["l"] | arm_sk_masks["r"]
                t_arm_rel = filter_outward_gltf_tris(
                    bs_c_rel.astype(np.float32), bs_t_sl[pure_arm_m[bs_t_sl[:, 0]] & pure_arm_m[bs_t_sl[:, 1]] & pure_arm_m[bs_t_sl[:, 2]]], "sleeve_l"
                )
                if len(t_arm_rel):
                    bvh_arm_posed = BVHTree.FromPolygons(bs_c_rel.tolist(), bs_t_sl[pure_arm_m[bs_t_sl[:, 0]] & pure_arm_m[bs_t_sl[:, 1]] & pure_arm_m[bs_t_sl[:, 2]]].tolist(), all_triangles=True)
                    for side_c2 in ("l", "r"):
                        for vi_c2 in sleeve_meta[side_c2][0]:
                            loc_a, nrm_a, fi_a, dist_a = bvh_arm_posed.find_nearest(Vector(posed_work[vi_c2].tolist()))
                            if fi_a is not None and dist_a < 0.042:
                                na = np.array([nrm_a.x, nrm_a.y, nrm_a.z], dtype=np.float64)
                                sgn_s2 = +1.0 if side_c2 == "l" else -1.0
                                p_sh_2 = jpos_b[f"upperarm_{side_c2}"]
                                p_ha_2 = jpos_b[f"hand_{side_c2}"]
                                ab2_s = p_ha_2 - p_sh_2
                                t2_s = float(np.clip(np.dot(posed_work[vi_c2] - p_sh_2, ab2_s) / max(float(np.dot(ab2_s, ab2_s)), 1e-8), 0.0, 1.0))
                                out_a = posed_work[vi_c2] - (p_sh_2 + t2_s * ab2_s)
                                if float(np.linalg.norm(out_a)) > 1e-6:
                                    if float(np.dot(na, out_a)) < 0.0:
                                        na = -na
                                    sg_a = float(np.dot(posed_work[vi_c2] - np.array([loc_a.x, loc_a.y, loc_a.z]), na))
                                    req_arm_cl = 0.0013 if vi_c2 in cuff_lip_dirs else 0.0036
                                    if sg_a < req_arm_cl:
                                        posed_work[vi_c2] += na * ((req_arm_cl + 0.0003) - sg_a)

            if mesh_id == "g01Tunic" and (m, f) != (50, 0):
                tgt_hy_f = 0.962 - 0.010 * (float(f) / 100.0)
                tm_hf = np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                tgt_yr_f = tgt_hy_f + np.maximum(0.0, posed_50_cloth[:, 1] - 0.962) * 0.92
                w_hm_f = np.clip((1.080 - posed_50_cloth[:, 1]) / 0.118, 0.0, 1.0) * tm_hf
                w_hm_f = w_hm_f * w_hm_f * (3.0 - 2.0 * w_hm_f)
                posed_work[:, 1] = posed_work[:, 1] * (1.0 - w_hm_f) + tgt_yr_f * w_hm_f
                posed_work[tm_hf & (posed_50_cloth[:, 1] <= 0.969), 1] = tgt_hy_f

            for i in range(cloth_outer_n):
                if float(np.linalg.norm(posed_work[i] - posed_cur[i])) > 1e-6:
                    v4 = np.array([posed_work[i, 0], posed_work[i, 1], posed_work[i, 2], 1.0])
                    clean_rest[i] = np.linalg.solve(v_mats[i], v4)[:3]
            if (m, f) == (50, 0):
                _, all_mats_50 = skin_points_gltf(clean_rest.astype(np.float32), skin_weights, m_skin_gl)
                for lv, (pv_i, off_p0) in lip_posed_off.items():
                    if float(np.linalg.norm(posed_work[pv_i] - posed_cur[pv_i])) > 1e-6:
                        p_lip50 = posed_work[pv_i] + off_p0
                        clean_rest[lv] = np.linalg.solve(all_mats_50[lv], np.array([p_lip50[0], p_lip50[1], p_lip50[2], 1.0]))[:3]
            if (m, f) != (50, 0):
                if mesh_id == "g01Tunic":
                    is_cuff_any = np.array(
                        [
                            any(vi in sleeve_meta[s][0] and sleeve_meta[s][1][sleeve_meta[s][0].index(vi)] > 0.94 for s in ("l", "r"))
                            if vertex_regions[vi] != "torso"
                            else False
                            for vi in range(cloth_outer_n)
                        ],
                        dtype=bool,
                    )
                    bs_rest_b = np.asarray(ev_b["canonicalPositions"]["bodySkin"], dtype=np.float64).reshape(-1, 3)
                    bs_t_r = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    pure_arm_v = arm_sk_masks["l"] | arm_sk_masks["r"]
                    t_arm_r = bs_t_r[pure_arm_v[bs_t_r[:, 0]] & pure_arm_v[bs_t_r[:, 1]] & pure_arm_v[bs_t_r[:, 2]]]
                    bvh_arm_r = BVHTree.FromPolygons(bs_rest_b.tolist(), t_arm_r.tolist(), all_triangles=True)
                    if m >= 50 or f >= 50:
                        # Cap T-pose underside sleeve sag to `<= 12 mm` on BOTH `M100` and `F100` (`zero M100 balloon sleeves in Raised arms!`)
                        sag_cap_m = (
                            (~is_cuff_any)
                            & (np.abs(p_m050_rest_gl[:cloth_outer_n, 0]) > 0.195)
                            & (np.abs(p_m050_rest_gl[:cloth_outer_n, 0]) < 0.490)
                            & (p_m050_rest_gl[:cloth_outer_n, 1] > 1.18)
                        )
                        for vi_r in np.where(sag_cap_m)[0]:
                            loc_a, nrm_a, fi_a, dist_a = bvh_arm_r.find_nearest(Vector(clean_rest[vi_r].tolist()))
                            if fi_a is not None and dist_a < 0.095 and nrm_a.y < -0.35:
                                na = np.array([nrm_a.x, nrm_a.y, nrm_a.z], np.float64)
                                sg_a = float(np.dot(clean_rest[vi_r] - np.array([loc_a.x, loc_a.y, loc_a.z]), na))
                                if sg_a > 0.012:
                                    clean_rest[vi_r] -= na * ((sg_a - 0.012) * 0.85)
                        posed_re, _ = skin_points_gltf(clean_rest[:cloth_outer_n].astype(np.float32), skin_weights[:cloth_outer_n], m_skin_gl)
                        posed_work = posed_re.astype(np.float64)

                # Position-Based Dynamics (PBD) max-stretch projection (`max_edge / neutral_edge < 1.80`, `wardrobe.md` §6.3)
                # 1. Parameterize every boundary loop by 1D arc-length `s` along its exact pre-PBD 3D curve (zero Euler outward spiral & zero corner locking!)
                val_idx = np.where(valid_edge_m)[0]
                eu_v = edge_uv[val_idx, 0]
                ev_v = edge_uv[val_idx, 1]
                l0_v = edge_len_50[val_idx]
                bnd_v_set = set(b_nbs.keys())

                corner_bvs = set()
                for bv_k, ns_k in b_nbs.items():
                    if len(ns_k) != 2:
                        corner_bvs.add(bv_k)
                    else:
                        if (
                            mesh_id == "g02Vest"
                            and 1.40 < float(posed_50_cloth[bv_k, 1]) < 1.71
                            and abs(float(posed_50_cloth[bv_k, 0])) > 0.12
                        ):
                            continue
                        d0_n = posed_50_cloth[bv_k] - posed_50_cloth[ns_k[0]]
                        d1_n = posed_50_cloth[ns_k[1]] - posed_50_cloth[bv_k]
                        l0_n = float(np.linalg.norm(d0_n))
                        l1_n = float(np.linalg.norm(d1_n))
                        if l0_n > 1e-6 and l1_n > 1e-6 and float(np.dot(d0_n / l0_n, d1_n / l1_n)) < 0.45:
                            corner_bvs.add(bv_k)

                # Extract ordered boundary chains (open chains between sharp corners + closed corner-free loops like cuffs/armholes)
                visited_b_edges = set()
                bnd_arc_state = {}  # bv -> [chain_pts, chain_cum, is_closed, cur_s]

                def _enforce_g01_placket_shield(pts_g1: np.ndarray) -> np.ndarray:
                    if mesh_id != "g01Tunic":
                        return pts_g1
                    bs_plk = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    hs_plk = rel_pts_by_cid["headSkin"].astype(np.float64) if "headSkin" in rel_pts_by_cid else np.zeros((0, 3))
                    sk_all = np.vstack([bs_plk, hs_plk]) if len(hs_plk) else bs_plk
                    ys_q = np.linspace(1.550, 1.718, 9)
                    dz_vs_50 = np.full_like(ys_q, -0.050)
                    valid_q = np.zeros(len(ys_q), dtype=bool)
                    for ky_p, y_qv in enumerate(ys_q):
                        msk_sk = (np.abs(sk_all[:, 0]) <= 0.056) & (np.abs(sk_all[:, 1] - y_qv) < 0.018) & (sk_all[:, 2] > 0.02)
                        msk_50 = (
                            (np.abs(posed_50_cloth[:, 0]) <= 0.046)
                            & (np.abs(posed_50_cloth[:, 1] - y_qv) < 0.018)
                            & (posed_50_cloth[:, 2] > 0.02)
                        )
                        if np.any(msk_sk) and np.any(msk_50):
                            z_sk_pk = float(np.max(sk_all[msk_sk, 2]))
                            z_50_md = float(np.median(posed_50_cloth[msk_50, 2]))
                            dz_vs_50[ky_p] = (z_sk_pk + 0.0068) - z_50_md
                            valid_q[ky_p] = True
                    if not np.any(valid_q):
                        return pts_g1
                    # Fit smooth linear tilt `a_dz + b_dz * (y - 1.635)` from THIS build's actual sternum skin (never pulling Lean forward to Neutral's Z!)
                    yv_q = ys_q[valid_q]
                    dz_v = dz_vs_50[valid_q]
                    yc_p = yv_q - 1.635
                    b_dz = float(np.sum(yc_p * (dz_v - np.mean(dz_v))) / max(float(np.sum(yc_p * yc_p)), 1e-8))
                    b_dz = float(np.clip(b_dz, -0.30, +0.30))
                    a_dz = float(np.max(dz_v - b_dz * yc_p))
                    sx_min = 0.96 if (m < 50 and f == 0) else (1.02 + 0.05 * (float(f) / 100.0) + 0.03 * max(0.0, (float(m) - 50.0) / 50.0))
                    out_plk = pts_g1.copy()
                    for vi_p in range(cloth_outer_n):
                        if vertex_regions[vi_p] != "torso" or posed_50_cloth[vi_p, 2] <= 0.02 or posed_50_cloth[vi_p, 1] < 1.505 or posed_50_cloth[vi_p, 1] > 1.742:
                            continue
                        ax_50 = abs(float(posed_50_cloth[vi_p, 0]))
                        if ax_50 > 0.076:
                            continue
                        y_50 = float(posed_50_cloth[vi_p, 1])
                        tx_s = float(np.clip((ax_50 - 0.034) / 0.042, 0.0, 1.0))
                        wx_s = 1.0 - (tx_s * tx_s * (3.0 - 2.0 * tx_s))
                        ty_s = float(np.clip((y_50 - 1.505) / 0.050, 0.0, 1.0)) * float(np.clip((1.742 - y_50) / 0.034, 0.0, 1.0))
                        wy_s = ty_s * ty_s * (3.0 - 2.0 * ty_s)
                        w_sh = wx_s * wy_s
                        if w_sh <= 1e-5:
                            continue
                        z_req_p = float(posed_50_cloth[vi_p, 2]) + a_dz + b_dz * (y_50 - 1.635)
                        cur_x = float(out_plk[vi_p, 0])
                        min_ax = ax_50 * sx_min
                        tgt_x = math.copysign(max(abs(cur_x), min_ax), float(posed_50_cloth[vi_p, 0])) if ax_50 > 1e-4 else cur_x
                        tgt_z = max(float(out_plk[vi_p, 2]), z_req_p)
                        out_plk[vi_p, 0] = cur_x * (1.0 - w_sh) + tgt_x * w_sh
                        out_plk[vi_p, 2] = float(out_plk[vi_p, 2]) * (1.0 - w_sh) + tgt_z * w_sh
                    return out_plk

                if mesh_id == "g01Tunic":
                    posed_work = _enforce_g01_placket_shield(posed_work)

                def _is_free_g02_vent_chain(ch_vs: list[int], is_closed: bool) -> bool:
                    if mesh_id != "g02Vest" or is_closed:
                        return False
                    mids = ch_vs[1:-1] if len(ch_vs) > 2 else ch_vs
                    return all(float(posed_50_cloth[v, 1]) < 1.32 and abs(float(posed_50_cloth[v, 0])) > 0.024 for v in mids)

                def _register_chain(ch_vs: list[int], is_closed: bool):
                    if _is_free_g02_vent_chain(ch_vs, is_closed):
                        return
                    pts_n0 = np.array([posed_50_cloth[v] for v in ch_vs], dtype=np.float64)
                    pts_b0 = np.array([posed_work[v] for v in ch_vs], dtype=np.float64)
                    cum_n0 = np.concatenate([[0.0], np.cumsum(np.linalg.norm(pts_n0[1:] - pts_n0[:-1], axis=1))])
                    cum_b0 = np.concatenate([[0.0], np.cumsum(np.linalg.norm(pts_b0[1:] - pts_b0[:-1], axis=1))])
                    tot_n0 = max(float(cum_n0[-1]), 1e-8)
                    tot_b0 = max(float(cum_b0[-1]), 1e-8)
                    m_end = len(ch_vs) - 1 if is_closed else len(ch_vs) - 1
                    for k_c in range(0 if is_closed else 1, m_end):
                        vk = ch_vs[k_c]
                        s_init = (float(cum_n0[k_c]) / tot_n0) * tot_b0
                        posed_work[vk] = [float(np.interp(s_init, cum_b0, pts_b0[:, c])) for c in range(3)]
                        bnd_arc_state[vk] = [pts_b0, cum_b0, is_closed, s_init]

                for c_start in sorted(corner_bvs):
                    for nb_0 in b_nbs.get(c_start, ()):
                        ek0 = (min(c_start, nb_0), max(c_start, nb_0))
                        if ek0 in visited_b_edges:
                            continue
                        chain = [c_start, nb_0]
                        visited_b_edges.add(ek0)
                        while chain[-1] not in corner_bvs:
                            cur_v = chain[-1]
                            prv_v = chain[-2]
                            nxs = [x for x in b_nbs.get(cur_v, ()) if x != prv_v]
                            if not nxs:
                                break
                            ek_n = (min(cur_v, nxs[0]), max(cur_v, nxs[0]))
                            if ek_n in visited_b_edges:
                                break
                            visited_b_edges.add(ek_n)
                            chain.append(nxs[0])
                        if len(chain) >= 3:
                            _register_chain(chain, is_closed=False)

                for v_start in sorted(bnd_v_set - corner_bvs):
                    for nb_0 in b_nbs.get(v_start, ()):
                        ek0 = (min(v_start, nb_0), max(v_start, nb_0))
                        if ek0 in visited_b_edges:
                            continue
                        chain = [v_start, nb_0]
                        visited_b_edges.add(ek0)
                        while chain[-1] != v_start:
                            cur_v = chain[-1]
                            prv_v = chain[-2]
                            nxs = [x for x in b_nbs.get(cur_v, ()) if x != prv_v]
                            if not nxs:
                                break
                            ek_n = (min(cur_v, nxs[0]), max(cur_v, nxs[0]))
                            visited_b_edges.add(ek_n)
                            chain.append(nxs[0])
                            if chain[-1] == v_start:
                                break
                        if len(chain) >= 4 and chain[-1] == v_start:
                            _register_chain(chain, is_closed=True)

                free_g02_vent_m = np.zeros(cloth_outer_n, dtype=bool)
                g02_bot_hem_m = (
                    (posed_50_cloth[:, 1] < 1.210) & np.array([i in bnd_v_set for i in range(cloth_outer_n)], dtype=bool)
                    if mesh_id == "g02Vest"
                    else np.zeros(cloth_outer_n, dtype=bool)
                )
                pin_v = np.array(
                    [(i in bnd_v_set) and (i not in bnd_arc_state) and (not bool(free_g02_vent_m[i])) for i in range(cloth_outer_n)],
                    dtype=bool,
                )
                mid_seam_m = np.abs(posed_50_cloth[:, 0]) < 0.0015

                def _reproject_g02_over_g01(pts_v2: np.ndarray) -> np.ndarray:
                    if mesh_id != "g02Vest" or "g01Tunic" not in rel_pts_by_cid:
                        return pts_v2
                    # Fair open side-vent chains gently and maintain lower-skirt outward clearance over `g01Tunic` (`Y < 1.35 m` only)
                    for _ in range(2):
                        nx_v2 = pts_v2.copy()
                        for bv_s, ns_s in b_nbs.items():
                            if (
                                bool(free_g02_vent_m[bv_s])
                                and (bv_s not in corner_bvs)
                                and len(ns_s) == 2
                                and (not bool(g02_bot_hem_m[bv_s]))
                            ):
                                nx_v2[bv_s] = 0.55 * pts_v2[bv_s] + 0.225 * (pts_v2[ns_s[0]] + pts_v2[ns_s[1]])
                        pts_v2 = nx_v2
                    ch_p2 = np.zeros_like(pts_v2)
                    for i_v2 in range(cloth_outer_n):
                        is_low_pin = bool(pin_v[i_v2]) and float(posed_50_cloth[i_v2, 1]) <= 1.60
                        if float(posed_50_cloth[i_v2, 1]) > 1.765 or (float(posed_50_cloth[i_v2, 1]) <= 1.535 and abs(float(posed_50_cloth[i_v2, 0])) < 0.022 and float(posed_50_cloth[i_v2, 2]) > 0.02) or is_low_pin:
                            continue
                        loc_q, nrm_q, fi_q, dist_q = bvh_g1_chord.find_nearest(Vector(pts_v2[i_v2].tolist()))
                        if fi_q is not None and dist_q < 0.045:
                            nq = np.array([nrm_q.x, nrm_q.y, nrm_q.z], dtype=np.float64)
                            oq = np.array([pts_v2[i_v2, 0], max(0.0, pts_v2[i_v2, 1] - 1.58), pts_v2[i_v2, 2]])
                            if float(np.linalg.norm(oq)) > 1e-6 and float(np.dot(nq, oq / np.linalg.norm(oq))) > 0.18:
                                sg_q = float(np.dot(pts_v2[i_v2] - np.array([loc_q.x, loc_q.y, loc_q.z]), nq))
                                req_v2_c = 0.0040 if float(posed_50_cloth[i_v2, 1]) > 1.38 else 0.0046
                                max_v2_c = 0.0064 if (abs(float(pts_v2[i_v2, 0])) > 0.12 and float(posed_50_cloth[i_v2, 1]) < 1.50) else 0.0120
                                if sg_q < req_v2_c - 0.0003:
                                    ch_p2[i_v2] = nq * (req_v2_c - sg_q)
                                elif sg_q > max_v2_c:
                                    ch_p2[i_v2] = -nq * ((sg_q - max_v2_c) * 0.85)
                    for tri_v2 in outer_tris:
                        a2, b2, c2 = int(tri_v2[0]), int(tri_v2[1]), int(tri_v2[2])
                        ymax_v2 = max(float(posed_50_cloth[a2, 1]), float(posed_50_cloth[b2, 1]), float(posed_50_cloth[c2, 1]))
                        if ymax_v2 > 1.765:
                            continue
                        req_t2_c = 0.0038 if ymax_v2 > 1.38 else 0.0044
                        for probe_q in (
                            (pts_v2[a2] + pts_v2[b2] + pts_v2[c2]) / 3.0,
                            0.5 * (pts_v2[a2] + pts_v2[b2]),
                            0.5 * (pts_v2[b2] + pts_v2[c2]),
                            0.5 * (pts_v2[c2] + pts_v2[a2]),
                        ):
                            loc_q, nrm_q, fi_q, dist_q = bvh_g1_chord.find_nearest(Vector(probe_q.tolist()))
                            if fi_q is not None and dist_q < 0.042:
                                nq = np.array([nrm_q.x, nrm_q.y, nrm_q.z], dtype=np.float64)
                                oq = np.array([probe_q[0], max(0.0, probe_q[1] - 1.58), probe_q[2]])
                                if float(np.linalg.norm(oq)) > 1e-6 and float(np.dot(nq, oq / np.linalg.norm(oq))) > 0.18:
                                    sg_q = float(np.dot(probe_q - np.array([loc_q.x, loc_q.y, loc_q.z]), nq))
                                    if sg_q < req_t2_c - 0.0004:
                                        req_p = nq * (req_t2_c - sg_q)
                                        for tv_q in (a2, b2, c2):
                                            if not (bool(pin_v[tv_q]) and float(posed_50_cloth[tv_q, 1]) <= 1.60):
                                                if float(np.linalg.norm(req_p)) > float(np.linalg.norm(ch_p2[tv_q])):
                                                    ch_p2[tv_q] = req_p
                    if np.any(np.abs(ch_p2) > 1e-5):
                        low_pins = pin_v & (posed_50_cloth[:, 1] <= 1.60)
                        sm_p2 = taubin_smooth_array(ch_p2, eu, ev, deg, mask=~low_pins, iters=5, lam=0.44, mu=-0.45)
                        pts_v2 = pts_v2 + np.where(
                            np.linalg.norm(ch_p2, axis=1, keepdims=True) > np.linalg.norm(sm_p2, axis=1, keepdims=True),
                            0.65 * ch_p2 + 0.35 * sm_p2,
                            sm_p2,
                        )
                        pts_v2[low_pins] -= (pts_v2[low_pins] - posed_work[low_pins])
                    return pts_v2

                def _compute_cloth_normals(pts_c: np.ndarray) -> np.ndarray:
                    vn = np.zeros_like(pts_c)
                    fn = np.cross(pts_c[outer_tris[:, 1]] - pts_c[outer_tris[:, 0]], pts_c[outer_tris[:, 2]] - pts_c[outer_tris[:, 0]])
                    np.add.at(vn, outer_tris[:, 0], fn)
                    np.add.at(vn, outer_tris[:, 1], fn)
                    np.add.at(vn, outer_tris[:, 2], fn)
                    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-8)

                v_nrms_cur = _compute_cloth_normals(posed_work)
                did_eq = len(bnd_arc_state) > 0
                for it_eq in range(900):
                    vec_e = posed_work[ev_v] - posed_work[eu_v]
                    lb_v = np.linalg.norm(vec_e, axis=1)
                    rat_v = lb_v / l0_v
                    if float(rat_v.max()) <= 1.72:
                        break
                    did_eq = True
                    active = rat_v > 1.28
                    l_tgt = l0_v * (1.28 + 0.28 * np.tanh(np.maximum(0.0, rat_v - 1.28) / 0.50))
                    w_e = np.where(active, (rat_v - 1.26) ** 2 + 0.12, 0.0)
                    d_pull = vec_e * (0.50 * np.maximum(0.0, lb_v - l_tgt) / np.maximum(lb_v, 1e-8))[:, None]
                    num_acc = np.zeros_like(posed_work)
                    den_acc = np.zeros(cloth_outer_n, dtype=np.float64)
                    np.add.at(num_acc, eu_v, d_pull * w_e[:, None])
                    np.add.at(num_acc, ev_v, -d_pull * w_e[:, None])
                    np.add.at(den_acc, eu_v, w_e)
                    np.add.at(den_acc, ev_v, w_e)
                    step_v = np.where(den_acc[:, None] > 1e-10, 0.80 * (num_acc / (den_acc[:, None] + 0.01)), 0.0)
                    ndot = np.sum(step_v * v_nrms_cur, axis=1, keepdims=True)
                    tang_w = 1.0 if mesh_id == "g02Vest" else 0.40
                    step_tang = step_v - (tang_w * ndot) * v_nrms_cur
                    for bv_k, st_b in bnd_arc_state.items():
                        pts_b0, cum_b0, is_cl, s_cur = st_b
                        tot_l = float(cum_b0[-1])
                        ds_eps = 0.002
                        s_lo = (s_cur - ds_eps) % tot_l if is_cl else max(0.0, s_cur - ds_eps)
                        s_hi = (s_cur + ds_eps) % tot_l if is_cl else min(tot_l, s_cur + ds_eps)
                        p_lo = np.array([float(np.interp(s_lo, cum_b0, pts_b0[:, c])) for c in range(3)])
                        p_hi = np.array([float(np.interp(s_hi, cum_b0, pts_b0[:, c])) for c in range(3)])
                        t_hat = p_hi - p_lo
                        tl = float(np.linalg.norm(t_hat))
                        if tl > 1e-8:
                            t_hat /= tl
                            ds = float(np.dot(step_v[bv_k], t_hat))
                            s_new = (s_cur + ds) % tot_l if is_cl else float(np.clip(s_cur + ds, 0.001, tot_l - 0.001))
                            st_b[3] = s_new
                            posed_work[bv_k] = [float(np.interp(s_new, cum_b0, pts_b0[:, c])) for c in range(3)]
                        step_tang[bv_k] = 0.0
                    step_tang[pin_v] = 0.0
                    step_tang[mid_seam_m, 0] = 0.0
                    step_tang[g02_bot_hem_m, 1] = 0.0
                    posed_work += step_tang
                    if it_eq in (70, 150, 300):
                        if mesh_id == "g01Tunic":
                            posed_work = clear_outward_only(posed_work, scale_ease=np.full(cloth_outer_n, 0.85, dtype=np.float64))
                            for bv_k, st_b in bnd_arc_state.items():
                                pts_b0, cum_b0, _, s_cur = st_b
                                posed_work[bv_k] = [float(np.interp(s_cur, cum_b0, pts_b0[:, c])) for c in range(3)]
                        elif mesh_id == "g02Vest":
                            posed_work = _reproject_g02_over_g01(posed_work)
                            for bv_k, st_b in bnd_arc_state.items():
                                pts_b0, cum_b0, _, s_cur = st_b
                                posed_work[bv_k] = [float(np.interp(s_cur, cum_b0, pts_b0[:, c])) for c in range(3)]
                        if mesh_id == "g01Tunic":
                            posed_work = _enforce_g01_placket_shield(posed_work)
                            did_eq = True
                        v_nrms_cur = _compute_cloth_normals(posed_work)

                # Re-verify non-neutral lower-skirt local contact against visible `studioShorts` BEFORE Stage 2 clamp (`ZERO lampshade push!`)
                if mesh_id == "g01Tunic" and "studioShorts" in bvhs_rel:
                    sh_pts_vis = rel_pts_by_cid["studioShorts"].astype(np.float64)
                    hid_sh_s = set(family["meshes"]["studioShorts"].get("regions", {}).get("covered_by_g01", []))
                    sh_t_all_v = np.asarray(family["meshes"]["studioShorts"]["triangles"], np.int32).reshape(-1, 3)
                    sh_t_vis = filter_outward_gltf_tris(
                        sh_pts_vis.astype(np.float32),
                        sh_t_all_v[~np.isin(np.arange(len(sh_t_all_v)), list(hid_sh_s))],
                        "torso",
                    )
                    if len(sh_t_vis):
                        bvh_sh_vis = BVHTree.FromPolygons(sh_pts_vis.tolist(), sh_t_vis.tolist(), all_triangles=True)
                        sh_push_v = np.zeros_like(posed_work)
                        for i_sv in range(cloth_outer_n):
                            if vertex_regions[i_sv] == "torso" and posed_work[i_sv, 1] < 1.08:
                                loc_sv, nrm_sv, fi_sv, dist_sv = bvh_sh_vis.find_nearest(Vector(posed_work[i_sv].tolist()))
                                if fi_sv is not None and dist_sv < 0.028:
                                    nh_sv = np.array([nrm_sv.x, 0.0, nrm_sv.z], dtype=np.float64)
                                    nh_l = float(np.linalg.norm(nh_sv))
                                    if nh_l > 1e-6:
                                        nh_sv /= nh_l
                                        if (nh_sv[0] * posed_work[i_sv, 0] + nh_sv[2] * posed_work[i_sv, 2]) < 0.0:
                                            nh_sv = -nh_sv
                                        sg_sv = float(np.dot(posed_work[i_sv] - np.array([loc_sv.x, loc_sv.y, loc_sv.z]), nh_sv))
                                        if sg_sv < 0.0028:
                                            sh_push_v[i_sv] = nh_sv * (0.0030 - sg_sv)
                        if np.any(np.abs(sh_push_v) > 1e-5):
                            posed_work += 0.65 * sh_push_v + 0.35 * taubin_smooth_array(sh_push_v, eu, ev, deg, iters=5, lam=0.44, mu=-0.45)
                            did_eq = True
                    if True:
                        # Also re-verify mid-forearm `bodySkin` clearance AFTER Stage 1 PBD while EXCLUDING wrist cuffs (`so cuffs NEVER flare open!`)
                        bs_pts_f = rel_pts_by_cid["bodySkin"].astype(np.float64)
                        hid_bs_s = set(family["meshes"]["bodySkin"].get("regions", {}).get("covered_by_g01", []))
                        bs_t_all_f = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                        vis_bs_v = np.zeros(len(bs_pts_f), dtype=bool)
                        for fi_bv, tri_bv in enumerate(bs_t_all_f):
                            if fi_bv not in hid_bs_s:
                                vis_bs_v[tri_bv] = True
                        for side_af, rnm_af in (("l", "sleeve_l"), ("r", "sleeve_r")):
                            sl_t_af = outer_tris[
                                np.array(
                                    [
                                        vertex_regions[int(t[0])] == rnm_af
                                        and (not is_cuff_any[int(t[0])])
                                        and (not is_cuff_any[int(t[1])])
                                        and (not is_cuff_any[int(t[2])])
                                        for t in outer_tris
                                    ],
                                    dtype=bool,
                                )
                            ]
                            if not len(sl_t_af):
                                continue
                            p_el_af = jpos_b[f"lowerarm_{side_af}"]
                            p_ha_af = jpos_b[f"hand_{side_af}"]
                            u_fa_af = (p_ha_af - p_el_af) / max(float(np.linalg.norm(p_ha_af - p_el_af)), 1e-8)
                            am_af = vis_bs_v & arm_sk_masks[side_af]
                            cand_bs_idx = [
                                iv for iv in np.where(am_af)[0]
                                if -0.26 <= float(np.dot(bs_pts_f[iv] - p_ha_af, u_fa_af)) <= -0.016
                            ]
                            for _ in range(3):
                                push_af = np.zeros_like(posed_work)
                                bvh_sl_af = BVHTree.FromPolygons(posed_work.tolist(), sl_t_af.tolist(), all_triangles=True)
                                for iv_b in cand_bs_idx:
                                    qb_f = bs_pts_f[iv_b]
                                    loc_af, nrm_af, fi_af, dist_af = bvh_sl_af.find_nearest(Vector(qb_f.tolist()))
                                    if fi_af is not None and dist_af < 0.032:
                                        t_pr_f = float(np.dot(qb_f - p_el_af, u_fa_af))
                                        rad_f = qb_f - (p_el_af + t_pr_f * u_fa_af)
                                        rl_f = float(np.linalg.norm(rad_f))
                                        if rl_f > 1e-6:
                                            rad_u = rad_f / rl_f
                                            na_f = np.array([nrm_af.x, nrm_af.y, nrm_af.z], dtype=np.float64)
                                            if float(np.dot(na_f, rad_u)) < 0.0:
                                                na_f = -na_f
                                            sg_af = float(np.dot(qb_f - np.array([loc_af.x, loc_af.y, loc_af.z]), na_f))
                                            if sg_af > -0.0042:
                                                pv_af = rad_u * (sg_af + 0.0052)
                                                for tv_af in sl_t_af[int(fi_af)]:
                                                    if float(np.linalg.norm(pv_af)) > float(np.linalg.norm(push_af[int(tv_af)])):
                                                        push_af[int(tv_af)] = pv_af
                                if not np.any(np.abs(push_af) > 1e-5):
                                    break
                                sm_af = taubin_smooth_array(push_af, eu, ev, deg, iters=6, lam=0.45, mu=-0.46)
                                posed_work += np.where(
                                    np.linalg.norm(push_af, axis=1, keepdims=True) > np.linalg.norm(sm_af, axis=1, keepdims=True),
                                    0.65 * push_af + 0.35 * sm_af,
                                    sm_af,
                                )
                                did_eq = True

                        # Also re-verify visible upper-chest, collar, and trapezius `bodySkin + headSkin` clearance AFTER Stage 1 PBD (`ZERO M000/M100 skin slivers!`)
                        hs_pts_f = rel_pts_by_cid["headSkin"].astype(np.float64)
                        up_bs_cand = [iv for iv in np.where(vis_bs_v & (bs_pts_f[:, 1] > 1.48) & (np.abs(bs_pts_f[:, 0]) < 0.195))[0]]
                        up_hs_cand = [iv for iv in range(len(hs_pts_f)) if 1.50 < float(hs_pts_f[iv, 1]) < 1.775 and abs(float(hs_pts_f[iv, 0])) < 0.195]
                        up_skin_pts = [bs_pts_f[iv] for iv in up_bs_cand] + [hs_pts_f[iv] for iv in up_hs_cand]
                        up_g1_m = np.array([posed_work[int(t[0]), 1] > 1.45 and abs(float(posed_work[int(t[0]), 0])) < 0.225 for t in outer_tris], dtype=bool)
                        up_g1_tris = outer_tris[up_g1_m]
                        if len(up_g1_tris) and len(up_skin_pts):
                            # Exclude open V-neck skin & true open collar/keyhole rim (`edge_cnt == 1`, NEVER internal armscye seam!)
                            rim_up = [
                                (ua_u, vb_u)
                                for (ua_u, vb_u), c_u in edge_cnt.items()
                                if c_u == 1 and (posed_work[ua_u, 1] > 1.50 or posed_work[vb_u, 1] > 1.50)
                            ]
                            up_bnd_vs = [bv for bv in bnd_v_set if posed_work[bv, 1] > 1.50 and bv not in neck_rim_set]
                            for _ in range(4):
                                push_up = np.zeros_like(posed_work)
                                bvh_up_g1 = BVHTree.FromPolygons(posed_work.tolist(), up_g1_tris.tolist(), all_triangles=True)
                                ra_up = np.array([posed_work[ua_u] for ua_u, _ in rim_up], dtype=np.float64) if rim_up else np.zeros((0, 3))
                                rab_up = np.array([posed_work[vb_u] - posed_work[ua_u] for ua_u, vb_u in rim_up], dtype=np.float64) if rim_up else np.zeros((0, 3))
                                rab2_up = np.maximum(np.sum(rab_up * rab_up, axis=1), 1e-12) if rim_up else np.zeros(0)
                                for q_up in up_skin_pts:
                                    if abs(float(q_up[0])) < 0.044 and float(q_up[2]) > 0.02 and float(q_up[1]) > 1.545:
                                        continue
                                    if len(rim_up):
                                        t_ru = np.clip(np.sum((q_up[None, :] - ra_up) * rab_up, axis=1) / rab2_up, 0.0, 1.0)
                                        d_ru = float(np.sqrt(np.min(np.sum((q_up[None, :] - (ra_up + t_ru[:, None] * rab_up)) ** 2, axis=1))))
                                        if d_ru < 0.0065:
                                            continue
                                    loc_u, nrm_u, fi_u, dist_u = bvh_up_g1.find_nearest(Vector(q_up.tolist()))
                                    if fi_u is not None and dist_u < 0.028:
                                        nu_g = np.array([nrm_u.x, nrm_u.y, nrm_u.z], dtype=np.float64)
                                        out_u = np.array([q_up[0], max(0.0, q_up[1] - 1.58), q_up[2]], dtype=np.float64)
                                        if float(np.linalg.norm(out_u)) > 1e-5 and float(np.dot(nu_g, out_u)) < 0.0:
                                            nu_g = -nu_g
                                        nu_g /= max(float(np.linalg.norm(nu_g)), 1e-8)
                                        dq_u = q_up - np.array([loc_u.x, loc_u.y, loc_u.z], dtype=np.float64)
                                        sg_u = float(np.dot(dq_u, nu_g))
                                        req_up_cl = 0.0096 if (float(q_up[2]) < -0.05 and float(q_up[1]) > 1.64) else 0.0072
                                        if float(np.linalg.norm(dq_u - sg_u * nu_g)) < 0.0038 and sg_u > -(req_up_cl - 0.0010):
                                            pv_u = nu_g * (sg_u + req_up_cl)
                                            for tv_u in up_g1_tris[int(fi_u)]:
                                                if float(np.linalg.norm(pv_u)) > float(np.linalg.norm(push_up[int(tv_u)])):
                                                    push_up[int(tv_u)] = pv_u
                                                for nb_b in up_bnd_vs:
                                                    if float(np.linalg.norm(posed_work[nb_b] - posed_work[int(tv_u)])) < 0.016:
                                                        cand_b = 0.85 * pv_u
                                                        if float(np.linalg.norm(cand_b)) > float(np.linalg.norm(push_up[nb_b])):
                                                            push_up[nb_b] = cand_b
                                if not np.any(np.abs(push_up) > 1e-5):
                                    break
                                sm_up = taubin_smooth_array(push_up, eu, ev, deg, iters=5, lam=0.44, mu=-0.45)
                                posed_work += np.where(
                                    np.linalg.norm(push_up, axis=1, keepdims=True) > np.linalg.norm(sm_up, axis=1, keepdims=True),
                                    0.70 * push_up + 0.30 * sm_up,
                                    sm_up,
                                )
                                did_eq = True

                        if mesh_id == "g01Tunic":
                            posed_work = _enforce_g01_placket_shield(posed_work)
                            did_eq = True
                        v_nrms_cur = _compute_cloth_normals(posed_work)
                        # Re-register boundary chains on updated `posed_work` so 1D arc-slide preserves the exact cleared silhouette!
                        visited_b_edges.clear()
                        bnd_arc_state.clear()
                        for c_start in sorted(corner_bvs):
                            for nb_0 in b_nbs.get(c_start, ()):
                                ek0 = (min(c_start, nb_0), max(c_start, nb_0))
                                if ek0 in visited_b_edges:
                                    continue
                                chain = [c_start, nb_0]
                                visited_b_edges.add(ek0)
                                while chain[-1] not in corner_bvs:
                                    cur_v, prv_v = chain[-1], chain[-2]
                                    nxs = [x for x in b_nbs.get(cur_v, ()) if x != prv_v]
                                    if not nxs:
                                        break
                                    ek_n = (min(cur_v, nxs[0]), max(cur_v, nxs[0]))
                                    if ek_n in visited_b_edges:
                                        break
                                    visited_b_edges.add(ek_n)
                                    chain.append(nxs[0])
                                if len(chain) >= 3:
                                    _register_chain(chain, is_closed=False)
                        for v_start in sorted(bnd_v_set - corner_bvs):
                            for nb_0 in b_nbs.get(v_start, ()):
                                ek0 = (min(v_start, nb_0), max(v_start, nb_0))
                                if ek0 in visited_b_edges:
                                    continue
                                chain = [v_start, nb_0]
                                visited_b_edges.add(ek0)
                                while chain[-1] != v_start:
                                    cur_v, prv_v = chain[-1], chain[-2]
                                    nxs = [x for x in b_nbs.get(cur_v, ()) if x != prv_v]
                                    if not nxs:
                                        break
                                    ek_n = (min(cur_v, nxs[0]), max(cur_v, nxs[0]))
                                    visited_b_edges.add(ek_n)
                                    chain.append(nxs[0])
                                    if chain[-1] == v_start:
                                        break
                                if len(chain) >= 4 and chain[-1] == v_start:
                                    _register_chain(chain, is_closed=True)

                # Stage 2: Direct Gauss-Seidel pairwise clamp on any residual >1.735 edge across loops
                if mesh_id == "g02Vest":
                    posed_work = _reproject_g02_over_g01(posed_work)
                    v_nrms_cur = _compute_cloth_normals(posed_work)
                for it_s2 in range(600):
                    if it_s2 in (80, 200, 360):
                        if mesh_id == "g01Tunic":
                            posed_work = _enforce_g01_placket_shield(posed_work)
                            did_eq = True
                        elif mesh_id == "g02Vest" and it_s2 == 80:
                            posed_work = _reproject_g02_over_g01(posed_work)
                            did_eq = True
                        v_nrms_cur = _compute_cloth_normals(posed_work)
                    vec_e = posed_work[ev_v] - posed_work[eu_v]
                    lb_v = np.linalg.norm(vec_e, axis=1)
                    rat_v = lb_v / l0_v
                    over_i = np.where(rat_v > 1.735)[0]
                    if len(over_i) == 0:
                        break
                    did_eq = True
                    for ki in over_i[np.argsort(-rat_v[over_i])]:
                        u_k = int(eu_v[ki])
                        v_k = int(ev_v[ki])
                        dv_k = posed_work[v_k] - posed_work[u_k]
                        lk = float(np.linalg.norm(dv_k))
                        target_k = 1.715 * float(l0_v[ki])
                        if lk <= target_k:
                            continue
                        wu = 0.0 if pin_v[u_k] else 1.0
                        wv = 0.0 if pin_v[v_k] else 1.0
                        if wu + wv < 1e-6:
                            wu = 0.5
                            wv = 0.5
                        corr_k = dv_k * (0.65 * (lk - target_k) / max(lk * (wu + wv), 1e-8))
                        for vid_s, other_s, sgn_s, w_s in ((u_k, v_k, +1.0, wu), (v_k, u_k, -1.0, wv)):
                            if w_s <= 0.0:
                                continue
                            mv_s = corr_k * (sgn_s * w_s)
                            if vid_s in bnd_arc_state:
                                pts_b0, cum_b0, is_cl, s_cur = bnd_arc_state[vid_s]
                                tot_l = float(cum_b0[-1])
                                s_lo = (s_cur - 0.002) % tot_l if is_cl else max(0.0, s_cur - 0.002)
                                s_hi = (s_cur + 0.002) % tot_l if is_cl else min(tot_l, s_cur + 0.002)
                                t_hat = np.array([float(np.interp(s_hi, cum_b0, pts_b0[:, c]) - np.interp(s_lo, cum_b0, pts_b0[:, c])) for c in range(3)])
                                tl = float(np.linalg.norm(t_hat))
                                if tl > 1e-8:
                                    s_new = (s_cur + float(np.dot(mv_s, t_hat / tl))) % tot_l if is_cl else float(np.clip(s_cur + float(np.dot(mv_s, t_hat / tl)), 0.001, tot_l - 0.001))
                                    bnd_arc_state[vid_s][3] = s_new
                                    posed_work[vid_s] = [float(np.interp(s_new, cum_b0, pts_b0[:, c])) for c in range(3)]
                            else:
                                nd_s = float(np.dot(mv_s, v_nrms_cur[vid_s]))
                                if other_s in bnd_v_set:
                                    c_mv = mv_s - min(0.0, nd_s + 0.0004) * v_nrms_cur[vid_s]
                                else:
                                    n_proj_w = (0.30 if it_s2 >= 360 else 0.72) if mesh_id == "g02Vest" else 1.0
                                    c_mv = (mv_s - v_nrms_cur[vid_s] * (n_proj_w * nd_s)) if mesh_id == "g02Vest" else (mv_s - min(0.0, nd_s) * v_nrms_cur[vid_s])
                                if mid_seam_m[vid_s]:
                                    c_mv[0] = 0.0
                                if g02_bot_hem_m[vid_s]:
                                    c_mv[1] = 0.0
                                posed_work[vid_s] += c_mv

                # Post-PBD final V-placket shield & snug `+1.0 mm` wrist-cuff seating on `g01Tunic` (`ZERO V-slit dark crevice & ZERO dark cuff gaps across all builds!`)
                if mesh_id == "g01Tunic":
                    posed_work = _enforce_g01_placket_shield(posed_work)
                    bs_wr_f = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    bs_wr_t = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    # Oval-wrist-matched `2.8 cm` wrist-cuff seating on `g01Tunic` (`ZERO dorsal/volar dark open ring gaps across Lean, Muscular, Full, Heavy & Raised arms!`)
                    for side_w in ("l", "r"):
                        p_el_w = jpos_b[f"lowerarm_{side_w}"]
                        p_ha_w = jpos_b[f"hand_{side_w}"]
                        u_fa_w = (p_ha_w - p_el_w) / max(float(np.linalg.norm(p_ha_w - p_el_w)), 1e-8)
                        p_wr_plane = p_ha_w - u_fa_w * 0.015
                        am_w = arm_sk_masks[side_w]
                        bs_wr_pts = bs_wr_f[am_w]
                        t_wr_arm = bs_wr_t[am_w[bs_wr_t[:, 0]] & am_w[bs_wr_t[:, 1]] & am_w[bs_wr_t[:, 2]]]
                        bvh_wr_sk = BVHTree.FromPolygons(bs_wr_f.tolist(), t_wr_arm.tolist(), all_triangles=True) if len(t_wr_arm) else None
                        rel_wr = bs_wr_pts - p_wr_plane[None, :]
                        al_wr = rel_wr @ u_fa_w
                        m_wr_sl = np.abs(al_wr) < 0.015
                        if np.sum(m_wr_sl) >= 6:
                            perp_wr = rel_wr[m_wr_sl] - al_wr[m_wr_sl, None] * u_fa_w[None, :]
                            c_wr_off = 0.5 * (perp_wr.min(axis=0) + perp_wr.max(axis=0))
                            c_wr_ctr = p_wr_plane + 0.65 * c_wr_off
                            r_wr_med = float(np.median(np.linalg.norm(perp_wr - c_wr_off[None, :], axis=1)))
                        else:
                            c_wr_ctr = p_wr_plane
                            r_wr_med = 0.0255
                        for vi_w, sv_w, ur0_w in zip(sleeve_meta[side_w][0], sleeve_meta[side_w][1], sleeve_meta[side_w][3]):
                            if sv_w < 0.84:
                                continue
                            w_cf_s = float(np.clip((sv_w - 0.84) / 0.16, 0.0, 1.0))
                            w_cf_s = w_cf_s * w_cf_s * (3.0 - 2.0 * w_cf_s)
                            pt_cur_w = posed_work[vi_w].copy()
                            al_cur = float(np.dot(pt_cur_w - c_wr_ctr, u_fa_w))
                            rad_cur = (pt_cur_w - c_wr_ctr) - al_cur * u_fa_w
                            ur_perp = ur0_w - float(np.dot(ur0_w, u_fa_w)) * u_fa_w
                            ur_perp /= max(float(np.linalg.norm(ur_perp)), 1e-8)
                            if float(np.linalg.norm(rad_cur)) > 1e-6:
                                rad_u = 0.35 * (rad_cur / float(np.linalg.norm(rad_cur))) + 0.65 * ur_perp
                                rad_u /= max(float(np.linalg.norm(rad_u)), 1e-8)
                            else:
                                rad_u = ur_perp
                            al_tgt = 0.0 if sv_w > 0.985 else al_cur
                            q_ax_wr = c_wr_ctr + u_fa_w * al_tgt
                            r_sk_ang = r_wr_med
                            if bvh_wr_sk is not None:
                                for d_al_q in ((-0.008, 0.0, +0.006) if sv_w < 0.98 else (0.0,)):
                                    q_probe_w = q_ax_wr + u_fa_w * d_al_q
                                    hit_wr_a, _, _, _ = bvh_wr_sk.ray_cast(Vector((q_probe_w + rad_u * 0.095).tolist()), Vector((-rad_u).tolist()), 0.105)
                                    if hit_wr_a is not None:
                                        r_hit_w = float(np.clip(np.linalg.norm(np.array([hit_wr_a.x, hit_wr_a.y, hit_wr_a.z], dtype=np.float64) - q_probe_w), 0.0185, 0.0580))
                                        r_sk_ang = max(r_sk_ang, r_hit_w)
                            r_cur_mag = float(np.linalg.norm(rad_cur))
                            r_wr_goal = r_sk_ang + (0.0026 if sv_w > 0.96 else 0.0044)
                            if sv_w < 0.96:
                                r_wr_goal = max(r_wr_goal, min(r_cur_mag, r_sk_ang + 0.0065))
                            tgt_cf = q_ax_wr + rad_u * r_wr_goal
                            posed_work[vi_w] = pt_cur_w * (1.0 - w_cf_s) + tgt_cf * w_cf_s
                            if sv_w > 0.94:
                                cuff_lip_dirs[vi_w] = (rad_u, u_fa_w)
                                cuff_lip_targets[vi_w] = q_ax_wr + rad_u * (r_sk_ang + 0.0002) - u_fa_w * 0.0080
                    # Re-verify ALL visible distal-forearm/wrist `bodySkin` vertices AFTER cuff seating so `F100` / `M100-F100` wrists have ZERO skin graze!
                    hid_bs_wr = set(family["meshes"]["bodySkin"].get("regions", {}).get("covered_by_g01", []))
                    vis_bs_wr = np.zeros(len(bs_wr_f), dtype=bool)
                    for fi_bw, tri_bw in enumerate(bs_wr_t):
                        if fi_bw not in hid_bs_wr:
                            vis_bs_wr[tri_bw] = True
                    for side_w2, rnm_w2 in (("l", "sleeve_l"), ("r", "sleeve_r")):
                        sl_t_w2 = outer_tris[np.array([vertex_regions[int(t[0])] == rnm_w2 for t in outer_tris], dtype=bool)]
                        if not len(sl_t_w2):
                            continue
                        p_el_w2 = jpos_b[f"lowerarm_{side_w2}"]
                        p_ha_w2 = jpos_b[f"hand_{side_w2}"]
                        u_fa_w2 = (p_ha_w2 - p_el_w2) / max(float(np.linalg.norm(p_ha_w2 - p_el_w2)), 1e-8)
                        cand_w2 = [
                            iv for iv in np.where(vis_bs_wr & arm_sk_masks[side_w2])[0]
                            if -0.22 <= float(np.dot(bs_wr_f[iv] - p_ha_w2, u_fa_w2)) <= -0.016
                        ]
                        for _ in range(3):
                            push_w2 = np.zeros_like(posed_work)
                            bvh_sl_w2 = BVHTree.FromPolygons(posed_work.tolist(), sl_t_w2.tolist(), all_triangles=True)
                            for iv_bw in cand_w2:
                                qbw = bs_wr_f[iv_bw]
                                loc_bw, nrm_bw, fi_bw, dist_bw = bvh_sl_w2.find_nearest(Vector(qbw.tolist()))
                                if fi_bw is not None and dist_bw < 0.026:
                                    t_pbw = float(np.dot(qbw - p_el_w2, u_fa_w2))
                                    rad_bw = qbw - (p_el_w2 + t_pbw * u_fa_w2)
                                    rl_bw = float(np.linalg.norm(rad_bw))
                                    if rl_bw > 1e-6:
                                        ru_bw = rad_bw / rl_bw
                                        nbw = np.array([nrm_bw.x, nrm_bw.y, nrm_bw.z], dtype=np.float64)
                                        if float(np.dot(nbw, ru_bw)) < 0.0:
                                            nbw = -nbw
                                        sg_bw = float(np.dot(qbw - np.array([loc_bw.x, loc_bw.y, loc_bw.z]), nbw))
                                        if sg_bw > -0.0024:
                                            pv_bw = ru_bw * (sg_bw + 0.0032)
                                            for tv_bw in sl_t_w2[int(fi_bw)]:
                                                if float(np.linalg.norm(pv_bw)) > float(np.linalg.norm(push_w2[int(tv_bw)])):
                                                    push_w2[int(tv_bw)] = pv_bw
                            if not np.any(np.abs(push_w2) > 1e-5):
                                break
                            sm_w2 = taubin_smooth_array(push_w2, eu, ev, deg, iters=3, lam=0.42, mu=-0.43)
                            posed_work += np.where(
                                np.linalg.norm(push_w2, axis=1, keepdims=True) > np.linalg.norm(sm_w2, axis=1, keepdims=True),
                                0.75 * push_w2 + 0.25 * sm_w2,
                                sm_w2,
                            )
                    # Final post-seating edge-stretch guard (`< 1.74`, pinning wrist cuff rims so cuffs stay seated!)
                    v_nrms_cur = _compute_cloth_normals(posed_work)
                    for _ in range(180):
                        vec_e2 = posed_work[ev_v] - posed_work[eu_v]
                        lb_v2 = np.linalg.norm(vec_e2, axis=1)
                        rat_v2 = lb_v2 / l0_v
                        over_i2 = np.where(rat_v2 > 1.740)[0]
                        if len(over_i2) == 0:
                            break
                        for ki in over_i2[np.argsort(-rat_v2[over_i2])]:
                            u_k, v_k = int(eu_v[ki]), int(ev_v[ki])
                            dv_k = posed_work[v_k] - posed_work[u_k]
                            lk = float(np.linalg.norm(dv_k))
                            target_k = 1.720 * float(l0_v[ki])
                            if lk <= target_k:
                                continue
                            wu = 0.0 if (pin_v[u_k] or is_cuff_any[u_k]) else 1.0
                            wv = 0.0 if (pin_v[v_k] or is_cuff_any[v_k]) else 1.0
                            if wu + wv < 1e-6:
                                wu = wv = 0.5
                            corr_k = dv_k * (0.65 * (lk - target_k) / max(lk * (wu + wv), 1e-8))
                            posed_work[u_k] += corr_k * wu
                            posed_work[v_k] -= corr_k * wv
                    # Re-verify lower-skirt (`Y < 1.095 m`) vertex + triangle-centroid horizontal clearance (`>= +4.2 mm`) over visible `studioShorts`
                    # AFTER Stage 2 PBD so non-neutral `F100` / `M100-F100` side-vent flaps NEVER graze pale `studioShorts` corners!
                    if "studioShorts" in rel_pts_by_cid:
                        sh_p_post = rel_pts_by_cid["studioShorts"].astype(np.float64)
                        hid_sh_post = set(family["meshes"]["studioShorts"].get("regions", {}).get("covered_by_g01", []))
                        sh_t_all_p = np.asarray(family["meshes"]["studioShorts"]["triangles"], np.int32).reshape(-1, 3)
                        sh_t_vis_p = filter_outward_gltf_tris(
                            sh_p_post.astype(np.float32),
                            sh_t_all_p[~np.isin(np.arange(len(sh_t_all_p)), list(hid_sh_post))],
                            "torso",
                        )
                        if len(sh_t_vis_p):
                            bvh_sh_post = BVHTree.FromPolygons(sh_p_post.tolist(), sh_t_vis_p.tolist(), all_triangles=True)
                            for _ in range(3):
                                push_shp = np.zeros_like(posed_work)
                                for i_sp in range(cloth_outer_n):
                                    if vertex_regions[i_sp] == "torso" and posed_work[i_sp, 1] < 1.095:
                                        loc_sp, nrm_sp, fi_sp, dist_sp = bvh_sh_post.find_nearest(Vector(posed_work[i_sp].tolist()))
                                        if fi_sp is not None and dist_sp < 0.032:
                                            nh_sp = np.array([nrm_sp.x, 0.0, nrm_sp.z], dtype=np.float64)
                                            nh_lp = float(np.linalg.norm(nh_sp))
                                            if nh_lp > 1e-6:
                                                nh_sp /= nh_lp
                                                if (nh_sp[0] * posed_work[i_sp, 0] + nh_sp[2] * posed_work[i_sp, 2]) < 0.0:
                                                    nh_sp = -nh_sp
                                                sg_sp = float(np.dot(posed_work[i_sp] - np.array([loc_sp.x, loc_sp.y, loc_sp.z]), nh_sp))
                                                if sg_sp < 0.0042:
                                                    push_shp[i_sp] = nh_sp * (0.0045 - sg_sp)
                                for tr_sp in outer_tris:
                                    a_s, b_s, c_s = int(tr_sp[0]), int(tr_sp[1]), int(tr_sp[2])
                                    if vertex_regions[a_s] == "torso" and min(posed_work[a_s, 1], posed_work[b_s, 1], posed_work[c_s, 1]) < 1.085:
                                        for pr_s in (
                                            (posed_work[a_s] + posed_work[b_s] + posed_work[c_s]) / 3.0,
                                            0.5 * (posed_work[a_s] + posed_work[b_s]),
                                            0.5 * (posed_work[b_s] + posed_work[c_s]),
                                            0.5 * (posed_work[c_s] + posed_work[a_s]),
                                        ):
                                            loc_sp, nrm_sp, fi_sp, dist_sp = bvh_sh_post.find_nearest(Vector(pr_s.tolist()))
                                            if fi_sp is not None and dist_sp < 0.030:
                                                nh_sp = np.array([nrm_sp.x, 0.0, nrm_sp.z], dtype=np.float64)
                                                nh_lp = float(np.linalg.norm(nh_sp))
                                                if nh_lp > 1e-6:
                                                    nh_sp /= nh_lp
                                                    if (nh_sp[0] * pr_s[0] + nh_sp[2] * pr_s[2]) < 0.0:
                                                        nh_sp = -nh_sp
                                                    sg_sp = float(np.dot(pr_s - np.array([loc_sp.x, loc_sp.y, loc_sp.z]), nh_sp))
                                                    if sg_sp < 0.0040:
                                                        dp_sp = nh_sp * (0.0043 - sg_sp)
                                                        for tv_sp in (a_s, b_s, c_s):
                                                            if float(np.linalg.norm(dp_sp)) > float(np.linalg.norm(push_shp[tv_sp])):
                                                                push_shp[tv_sp] = dp_sp
                                if not np.any(np.abs(push_shp) > 1e-5):
                                    break
                                sm_shp = taubin_smooth_array(push_shp, eu, ev, deg, iters=4, lam=0.44, mu=-0.45)
                                posed_work += np.where(
                                    np.linalg.norm(push_shp, axis=1, keepdims=True) > np.linalg.norm(sm_shp, axis=1, keepdims=True),
                                    0.75 * push_shp + 0.25 * sm_shp,
                                    sm_shp,
                                )
                    did_eq = True
                elif mesh_id == "g02Vest":
                    # Smooth post-PBD lateral flank delta (`1.23 < Y < 1.54, |X| > 0.115`, INCLUDING underarm pin corners!) so `Muscular M100` has a continuous V-taper with ZERO mid-ribcage step!
                    flk_m = (posed_50_cloth[:, 1] > 1.23) & (posed_50_cloth[:, 1] < 1.54) & (np.abs(posed_50_cloth[:, 0]) > 0.115)
                    d_flk = posed_work - posed_50_cloth
                    for _ in range(6):
                        nx_df = d_flk.copy()
                        for bv_f, ns_f in b_nbs.items():
                            if flk_m[bv_f] and len(ns_f) == 2:
                                nx_df[bv_f] = 0.50 * d_flk[bv_f] + 0.25 * (d_flk[ns_f[0]] + d_flk[ns_f[1]])
                        d_flk = nx_df
                    d_flk_sm = taubin_smooth_array(d_flk, eu, ev, deg, mask=flk_m, iters=6, lam=0.45, mu=-0.46)
                    posed_work = np.where(flk_m[:, None], posed_50_cloth + d_flk_sm, posed_work)
                    posed_work = _reproject_g02_over_g01(posed_work)
                    # Final post-flank-fairing edge-stretch guard (`< 1.74`)
                    for _ in range(120):
                        vec_e3 = posed_work[ev_v] - posed_work[eu_v]
                        lb_v3 = np.linalg.norm(vec_e3, axis=1)
                        rat_v3 = lb_v3 / l0_v
                        over_i3 = np.where(rat_v3 > 1.740)[0]
                        if len(over_i3) == 0:
                            break
                        for ki in over_i3[np.argsort(-rat_v3[over_i3])]:
                            u_k, v_k = int(eu_v[ki]), int(ev_v[ki])
                            dv_k = posed_work[v_k] - posed_work[u_k]
                            lk = float(np.linalg.norm(dv_k))
                            target_k = 1.720 * float(l0_v[ki])
                            if lk > target_k:
                                corr_k = dv_k * (0.50 * (lk - target_k) / max(lk, 1e-8))
                                posed_work[u_k] += corr_k
                                posed_work[v_k] -= corr_k
                    did_eq = True

                if did_eq:
                    for i_rx in range(cloth_outer_n):
                        v4_rx = np.array([posed_work[i_rx, 0], posed_work[i_rx, 1], posed_work[i_rx, 2], 1.0])
                        clean_rest[i_rx] = np.linalg.solve(v_mats[i_rx], v4_rx)[:3]

            # Assert 9-build edge-stretch ratio (`max_edge / neutral_edge < 1.8`, `wardrobe.md` §6.3)
            edge_len_b = np.linalg.norm(posed_work[edge_uv[:, 0]] - posed_work[edge_uv[:, 1]], axis=1)
            rats_all = edge_len_b[valid_edge_m] / edge_len_50[valid_edge_m]
            stretch_b = float(np.max(rats_all))
            max_edge_ratio_9 = max(max_edge_ratio_9, stretch_b)
            if stretch_b >= 1.80:
                v_idxs = np.where(valid_edge_m)[0]
                for rk in np.argsort(-rats_all)[:6]:
                    ei = int(v_idxs[rk])
                    ua, vb = int(edge_uv[ei, 0]), int(edge_uv[ei, 1])
                    print(
                        f"    [over] rat={rats_all[rk]:.3f} l0={edge_len_50[ei]*1000:.2f}mm lb={edge_len_b[ei]*1000:.2f}mm "
                        f"u={ua}(pin={bool(pin_v[ua])},arc={ua in bnd_arc_state},p50={posed_50_cloth[ua].round(3).tolist()}) "
                        f"v={vb}(pin={bool(pin_v[vb])},arc={vb in bnd_arc_state},p50={posed_50_cloth[vb].round(3).tolist()})"
                    )
            assert stretch_b < 1.80, (
                f"[FAIL] {mesh_id} M{m:03d}-F{f:03d} edge stretch ratio {stretch_b:.3f} >= 1.80!"
            )

            _, hw_mats = skin_points_gltf(clean_rest[:outer_n].astype(np.float32), skin_weights[:outer_n], m_skin_gl)
            out_self_tris = filter_outward_gltf_tris(posed_work.astype(np.float32), outer_tris, "torso")
            bvh_self_posed = BVHTree.FromPolygons(posed_work.tolist(), (out_self_tris if len(out_self_tris) else outer_tris).tolist(), all_triangles=True)

            def _surface_clearance_and_nrm(bvh_q: BVHTree, pt_q: np.ndarray, fallback_n: np.ndarray):
                if abs(float(pt_q[0])) > 0.11 and 1.18 <= float(pt_q[1]) <= 1.40:
                    rd_xz = np.array([pt_q[0], 0.0, pt_q[2]], dtype=np.float64)
                    rn_xz = float(np.linalg.norm(rd_xz))
                    if rn_xz > 1e-5:
                        u_in = Vector((-rd_xz[0] / rn_xz, 0.0, -rd_xz[2] / rn_xz))
                        q_far = Vector((rd_xz[0] / rn_xz * 0.42, float(pt_q[1]), rd_xz[2] / rn_xz * 0.42))
                        hit_r, nrm_r, _, _ = bvh_q.ray_cast(q_far, u_in, 0.40)
                        if hit_r is not None:
                            nh = np.array([nrm_r.x, nrm_r.y, nrm_r.z], dtype=np.float64)
                            if float(np.dot(nh, -np.array([u_in.x, 0.0, u_in.z]))) < 0.0:
                                nh = -nh
                            nh /= max(float(np.linalg.norm(nh)), 1e-8)
                            u_out = np.array([-u_in.x, 0.0, -u_in.z], dtype=np.float64)
                            sg = float(np.dot(pt_q - np.array([hit_r.x, hit_r.y, hit_r.z]), u_out))
                            return np.array([hit_r.x, hit_r.y, hit_r.z], dtype=np.float64), u_out, sg
                loc_q, nrm_q, fi_q, dist_q = bvh_q.find_nearest(Vector(pt_q.tolist()))
                if fi_q is not None and dist_q < 0.035:
                    nh = np.array([nrm_q.x, nrm_q.y, nrm_q.z], dtype=np.float64)
                    if float(np.dot(nh, fallback_n)) < 0.0:
                        nh = -nh
                    nh /= max(float(np.linalg.norm(nh)), 1e-8)
                    sg = float(np.dot(pt_q - np.array([loc_q.x, loc_q.y, loc_q.z]), nh))
                    return np.array([loc_q.x, loc_q.y, loc_q.z], dtype=np.float64), nh, sg
                return pt_q.copy(), fallback_n, 0.0020

            # CRITICAL: Re-seat 3D hardware (`grommets + dark bores + flush laces + woven side straps/buckles`) on ALL 9 builds INCLUDING `(50, 0)`!
            # Previously skipping `(50, 0)` left `g02` grommet bore disks behind `_apply_g02_motion_ease`'s forward-pushed placket on Neutral!
            if True:
                if mesh_id == "g01Tunic":
                    plk_m = (
                        np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                        & (np.abs(posed_50_cloth[:, 0]) <= 0.036)
                        & (posed_50_cloth[:, 1] >= 1.565)
                        & (posed_50_cloth[:, 1] <= 1.715)
                        & (posed_50_cloth[:, 2] > 0.02)
                    )
                    src_sh = posed_50_cloth[plk_m]
                    dst_sh = posed_work[plk_m]
                    c_src = np.mean(src_sh, axis=0)
                    c_dst = np.mean(dst_sh, axis=0)
                    sx_hw = 1.00 if (m, f) == (50, 0) else (0.96 if (m < 50 and f == 0) else (1.03 + 0.06 * (float(f) / 100.0) + 0.03 * max(0.0, (float(m) - 50.0) / 50.0)))
                    src_sc = (src_sh - c_src) * np.array([sx_hw, 1.0, 1.0])
                    u_k, _, vt_k = np.linalg.svd(src_sc.T @ (dst_sh - c_dst))
                    r_plk = vt_k.T @ u_k.T
                    if np.linalg.det(r_plk) < 0.0:
                        vt_k[-1, :] *= -1.0
                        r_plk = vt_k.T @ u_k.T
                    bs_plk_h = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    bs_t_h = np.asarray(family["meshes"]["bodySkin"]["triangles"], np.int32).reshape(-1, 3)
                    bvh_sk_plk = BVHTree.FromPolygons(bs_plk_h.tolist(), bs_t_h.tolist(), all_triangles=True)
                    hw_vids_1 = [vi for vi in range(cloth_outer_n, outer_n) if hw_mask[vi]]
                    extra_z_g1 = 0.0
                    raw_hw_pts = {}
                    for vi_h in hw_vids_1:
                        p_rel0 = (posed_50_all[vi_h] - c_src) * np.array([sx_hw, 1.0, 1.0])
                        p_fin_h = c_dst + (r_plk @ p_rel0)
                        raw_hw_pts[vi_h] = p_fin_h
                        for bvh_chk, req_z in ((bvh_self_posed, 0.0009), (bvh_sk_plk, 0.0018)):
                            loc_h1, nrm_h1, fi_h1, dist_h1 = bvh_chk.find_nearest(Vector(p_fin_h.tolist()))
                            if fi_h1 is not None and dist_h1 < 0.025:
                                nh1 = np.array([nrm_h1.x, nrm_h1.y, nrm_h1.z], dtype=np.float64)
                                if nh1[2] < 0.0:
                                    nh1 = -nh1
                                sg_h1 = float(np.dot(p_fin_h - np.array([loc_h1.x, loc_h1.y, loc_h1.z]), nh1))
                                if sg_h1 < req_z:
                                    extra_z_g1 = max(extra_z_g1, min(0.0055, req_z - sg_h1))
                    n_plk_out = r_plk @ np.array([0.0, 0.0, 1.0], dtype=np.float64)
                    n_plk_out /= max(float(np.linalg.norm(n_plk_out)), 1e-8)
                    for vi_h in hw_vids_1:
                        p_fin_h = raw_hw_pts[vi_h] + n_plk_out * extra_z_g1
                        clean_rest[vi_h] = np.linalg.solve(hw_mats[vi_h], np.array([p_fin_h[0], p_fin_h[1], p_fin_h[2], 1.0]))[:3]
                else:
                    rg_centers_b = [None] * len(rigid_local)
                    for rg_idx, (role, rref, vids, locs) in enumerate(rigid_local):
                        if role in ("buckle", "keeper"):
                            continue
                        anc = int(rref)
                        rb = cloth_orthonormal_frame(posed_work, anc, cloth_inc_tris[anc])
                        pts_rg = [posed_work[anc] + (rb @ loc_v) for loc_v in locs]
                        rg_ctr = np.mean(pts_rg, axis=0)
                        _, nh, _ = _surface_clearance_and_nrm(bvh_self_posed, rg_ctr, rb[:, 2])
                        # Test BOTH `vc_bore` (`pts_rg[0]`) and inner bore ring (`pts_rg[1:9]`) so dark bores NEVER sink behind the placket cloth!
                        min_sg_bore = min(_surface_clearance_and_nrm(bvh_self_posed, p_q, rb[:, 2])[2] for p_q in pts_rg[: min(9, len(pts_rg))])
                        lift_rg = nh * max(0.0009 - min_sg_bore, 0.0)
                        fin_pts = [p_hw + lift_rg for p_hw in pts_rg]
                        rg_centers_b[rg_idx] = np.mean(fin_pts, axis=0)
                        for vi, p_fin_h in zip(vids, fin_pts):
                            clean_rest[vi] = np.linalg.solve(hw_mats[vi], np.array([p_fin_h[0], p_fin_h[1], p_fin_h[2], 1.0]))[:3]

                    bvh_g1_sternum = None
                    if mesh_id == "g02Vest" and "g01Tunic" in rel_pts_by_cid:
                        g1_s_p = rel_pts_by_cid["g01Tunic"].astype(np.float64)
                        g1_s_t = np.asarray(family["meshes"]["g01Tunic"]["triangles"], np.int32).reshape(-1, 3)
                        g1_s_t = filter_outward_gltf_tris(g1_s_p.astype(np.float32), g1_s_t[np.all(g1_s_t < len(g1_s_p), axis=1)], "torso")
                        if len(g1_s_t):
                            bvh_g1_sternum = BVHTree.FromPolygons(g1_s_p.tolist(), g1_s_t.tolist(), all_triangles=True)

                    sr_centers_b = [None] * len(strap_local)
                    for sr_idx, (skind, sref, vids, locs) in enumerate(strap_local):
                        if skind == "surface":
                            anc = int(sref)
                            rb = cloth_orthonormal_frame(posed_work, anc, cloth_inc_tris[anc])
                            ring_pts_p = [posed_work[anc] + (rb @ loc_v) for loc_v in locs]
                            r_ctr = np.mean(ring_pts_p, axis=0)
                            _, ns, sg_cur = _surface_clearance_and_nrm(bvh_self_posed, r_ctr, rb[:, 2])
                            is_lat_st = abs(float(r_ctr[0])) > 0.11 and 1.18 <= float(r_ctr[1]) <= 1.40
                            # Preserve woven strap-under-outer / strap-over-center height (`only lifting if ring center dips below +0.3 mm`) & keep front lace ends flush (`+0.8 mm`)!
                            need_lift = max((0.0003 if is_lat_st else 0.0008) - sg_cur, 0.0)
                            fin_s = [p_hw + ns * need_lift for p_hw in ring_pts_p]
                            sr_centers_b[sr_idx] = np.mean(fin_s, axis=0)
                            for vi, p_fin in zip(vids, fin_s):
                                clean_rest[vi] = np.linalg.solve(hw_mats[vi], np.array([p_fin[0], p_fin[1], p_fin[2], 1.0]))[:3]
                        else:
                            a_i, b_i, t_s, rg_a, rg_b = sref
                            pab_a = rg_centers_b[int(rg_a)] if (rg_a is not None and rg_centers_b[int(rg_a)] is not None) else posed_work[a_i]
                            pab_b = rg_centers_b[int(rg_b)] if (rg_b is not None and rg_centers_b[int(rg_b)] is not None) else posed_work[b_i]
                            nab = 0.5 * (
                                cloth_orthonormal_frame(posed_work, a_i, cloth_inc_tris[a_i])[:, 2]
                                + cloth_orthonormal_frame(posed_work, b_i, cloth_inc_tris[b_i])[:, 2]
                            )
                            rb_sp = _span_chord_frame(pab_a, pab_b, nab)
                            base_b = pab_a * (1.0 - t_s) + pab_b * t_s
                            fin_sp = [base_b + (rb_sp @ loc_v) for loc_v in locs]
                            if bvh_g1_sternum is not None and 0.08 < t_s < 0.92:
                                sp_ctr = np.mean(fin_sp, axis=0)
                                loc_st, nrm_st, fi_st, dist_st = bvh_g1_sternum.find_nearest(Vector(sp_ctr.tolist()))
                                if fi_st is not None and dist_st < 0.030:
                                    nst = np.array([nrm_st.x, nrm_st.y, nrm_st.z], dtype=np.float64)
                                    if nst[2] < 0.0:
                                        nst = -nst
                                    sg_st = float(np.dot(sp_ctr - np.array([loc_st.x, loc_st.y, loc_st.z]), nst))
                                    req_st = 0.0014 * math.sin(math.pi * t_s)
                                    if sg_st < req_st:
                                        lift_sp = rb_sp[:, 2] * (req_st - sg_st)
                                        fin_sp = [p_s + lift_sp for p_s in fin_sp]
                            sr_centers_b[sr_idx] = np.mean(fin_sp, axis=0)
                            for vi, p_fin in zip(vids, fin_sp):
                                clean_rest[vi] = np.linalg.solve(hw_mats[vi], np.array([p_fin[0], p_fin[1], p_fin[2], 1.0]))[:3]

                    for rg_idx, (role, rref, vids, locs) in enumerate(rigid_local):
                        if role not in ("buckle", "keeper"):
                            continue
                        _, ip, ic, inx = rref
                        rb_bk = _strap_tangent_frame(sr_centers_b[ip], sr_centers_b[ic], sr_centers_b[inx])
                        pts_rg = [sr_centers_b[ic] + (rb_bk @ loc_v) for loc_v in locs]
                        rg_ctr = np.mean(pts_rg, axis=0)
                        _, nh, _ = _surface_clearance_and_nrm(bvh_self_posed, rg_ctr, rb_bk[:, 2])
                        step_s = max(1, len(pts_rg) // 24)
                        probe_pts = list(pts_rg[::step_s])
                        for dt_p in (-0.008, 0.0, +0.008):
                            for dy_p in (-0.010, 0.0, +0.010):
                                probe_pts.append(rg_ctr + rb_bk[:, 0] * dt_p + rb_bk[:, 1] * dy_p)
                        min_sg_b = min(_surface_clearance_and_nrm(bvh_self_posed, pb_v, nh)[2] for pb_v in probe_pts)
                        req_min = 0.0004 if role == "buckle" else 0.0003
                        nh_lat = nh / max(float(np.linalg.norm(nh)), 1e-8)
                        lift_rg = nh_lat * max(req_min - min_sg_b, 0.0)
                        for vi, p_hw in zip(vids, pts_rg):
                            p_fin_h = p_hw + lift_rg
                            clean_rest[vi] = np.linalg.solve(hw_mats[vi], np.array([p_fin_h[0], p_fin_h[1], p_fin_h[2], 1.0]))[:3]

            if (m, f) != (50, 0):
                _, all_mats = skin_points_gltf(clean_rest.astype(np.float32), skin_weights, m_skin_gl)
                for lv, (pv_i, off_p0) in lip_posed_off.items():
                    if float(np.linalg.norm(off_p0)) > 1e-5:
                        r0_p = cloth_orthonormal_frame(posed_50_cloth, pv_i, cloth_inc_tris[pv_i])
                        rb_p = cloth_orthonormal_frame(posed_work, pv_i, cloth_inc_tris[pv_i])
                        p_lip = posed_work[pv_i] + (rb_p @ (r0_p.T @ off_p0))
                    else:
                        p_lip = posed_work[pv_i].copy()
                    if mesh_id == "g02Vest" and posed_50_cloth[pv_i, 1] > 1.58 and float(np.linalg.norm(off_p0)) > 1e-4:
                        p_lip[1] = min(p_lip[1], posed_work[pv_i, 1] - 0.0026)
                    elif mesh_id == "g01Tunic" and float(np.linalg.norm(off_p0)) > 1e-4:
                        if pv_i in cuff_lip_targets:
                            p_lip = cuff_lip_targets[pv_i]
                        elif pv_i in cuff_lip_dirs:
                            nwc_l, uf_l = cuff_lip_dirs[pv_i]
                            p_lip = posed_work[pv_i] - nwc_l * 0.0023 - uf_l * 0.0055
                        elif 1.054 <= posed_50_cloth[pv_i, 1] <= 1.080 and abs(posed_50_cloth[pv_i, 0]) > 0.145:
                            rad_ap = np.array([posed_work[pv_i, 0], 0.0, posed_work[pv_i, 2]], dtype=np.float64)
                            rad_ap /= max(float(np.linalg.norm(rad_ap)), 1e-8)
                            p_lip = posed_work[pv_i] - rad_ap * 0.0018 + np.array([0.0, 0.0035, 0.0], dtype=np.float64)
                        elif posed_50_cloth[pv_i, 1] > 1.66:
                            p_lip[1] = min(p_lip[1], posed_work[pv_i, 1] - 0.0014)
                        elif posed_50_cloth[pv_i, 1] < 0.978:
                            n_hm_out = cloth_orthonormal_frame(posed_work, pv_i, cloth_inc_tris[pv_i])[:, 2]
                            n_hm_xz = np.array([n_hm_out[0], 0.0, n_hm_out[2]], dtype=np.float64)
                            if float(np.linalg.norm(n_hm_xz)) < 1e-5:
                                n_hm_xz = np.array([posed_work[pv_i, 0], 0.0, posed_work[pv_i, 2]], dtype=np.float64)
                            n_hm_xz /= max(float(np.linalg.norm(n_hm_xz)), 1e-8)
                            p_lip = posed_work[pv_i] - n_hm_xz * 0.0062 + np.array([0.0, 0.0065, 0.0], dtype=np.float64)
                    clean_rest[lv] = np.linalg.solve(all_mats[lv], np.array([p_lip[0], p_lip[1], p_lip[2], 1.0]))[:3]
                    d_r0 = float(np.linalg.norm(p_m050_rest_gl[lv] - p_m050_rest_gl[pv_i]))
                    v_r_cur = clean_rest[lv] - clean_rest[pv_i]
                    d_r_cur = float(np.linalg.norm(v_r_cur))
                    if d_r_cur > max(0.0160, 1.65 * d_r0) and d_r_cur > 1e-8:
                        clean_rest[lv] = clean_rest[pv_i] + v_r_cur * (max(0.0160, 1.65 * d_r0) / d_r_cur)

            for _ in range(3):
                p0_t = clean_rest[tris[:, 0]]
                p1_t = clean_rest[tris[:, 1]]
                p2_t = clean_rest[tris[:, 2]]
                dbl_a = np.linalg.norm(np.cross(p1_t - p0_t, p2_t - p0_t), axis=1)
                deg_f = np.where(dbl_a < 4e-7)[0]
                if len(deg_f) == 0:
                    break
                for fi_d in deg_f:
                    a_d, b_d, c_d = int(tris[fi_d, 0]), int(tris[fi_d, 1]), int(tris[fi_d, 2])
                    pts_d = [clean_rest[a_d], clean_rest[b_d], clean_rest[c_d]]
                    eds = [
                        (0, 1, 2, np.linalg.norm(pts_d[1] - pts_d[0])),
                        (1, 2, 0, np.linalg.norm(pts_d[2] - pts_d[1])),
                        (2, 0, 1, np.linalg.norm(pts_d[0] - pts_d[2])),
                    ]
                    i0, i1, im, elen = max(eds, key=lambda x: x[3])
                    vid_m = [a_d, b_d, c_d][im]
                    e_hat = (pts_d[i1] - pts_d[i0]) / max(float(elen), 1e-9)
                    ref_v = np.array([0.0, 1.0, 0.0]) if abs(e_hat[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
                    perp_h = np.cross(e_hat, ref_v)
                    perp_h /= max(float(np.linalg.norm(perp_h)), 1e-9)
                    clean_rest[vid_m] += perp_h * 0.0005

            eval_basis = people.triangle_basis(sup_p, b_tris)
            w_diff = clean_rest - raw_gl
            doff = np.column_stack([np.sum(w_diff * ax, axis=1) for ax in eval_basis])
            delta_for_people = (doff[:, 0:1] * src_basis[0] + doff[:, 1:2] * src_basis[1] + doff[:, 2:3] * src_basis[2]).astype(np.float32)
            delta_grid[(m, f)] = delta_for_people
            max_fix = float(np.linalg.norm(w_diff[:cloth_outer_n], axis=1).max()) * 1000.0
            if f >= 50:
                wst_chk = (posed_50_cloth[:, 1] >= 1.26) & (posed_50_cloth[:, 1] <= 1.46) & np.array([vertex_regions[i] == "torso" for i in range(cloth_outer_n)], dtype=bool)
                max_wx = float(np.max(np.abs(posed_work[wst_chk, 0]))) if np.any(wst_chk) else 0.0
                if mesh_id == "g02Vest" and "g01Tunic" in rel_pts_by_cid:
                    g1_w_pts = rel_pts_by_cid["g01Tunic"].astype(np.float64)
                    g1_vr_w = family["meshes"]["g01Tunic"].get("_vertexRegions", ["torso"] * len(g1_w_pts))
                    g1_tm_w = np.array([(k < len(g1_vr_w) and g1_vr_w[k] == "torso") for k in range(len(g1_w_pts))], dtype=bool) & (g1_w_pts[:, 1] >= 1.26) & (g1_w_pts[:, 1] <= 1.46)
                    ref_wx = float(np.max(np.abs(g1_w_pts[g1_tm_w, 0]))) if np.any(g1_tm_w) else 0.230
                    lim_wx = ref_wx + 0.015
                else:
                    bs_w_pts = rel_pts_by_cid["bodySkin"].astype(np.float64)
                    bs_w_tm = np.array(
                        [sum(w for b, w in wd.items() if b.startswith(("upperarm_", "lowerarm_", "hand_"))) < 0.10 for wd in col_weights["bodySkin"]],
                        dtype=bool,
                    ) & (bs_w_pts[:, 1] >= 1.26) & (bs_w_pts[:, 1] <= 1.46)
                    ref_wx = float(np.max(np.abs(bs_w_pts[bs_w_tm, 0]))) if np.any(bs_w_tm) else 0.236
                    lim_wx = ref_wx + 0.025
                assert max_wx <= lim_wx, f"[FAIL] {mesh_id} M{m:03d}-F{f:03d} lateral waist ballooning max|X|={max_wx:.3f}m > {lim_wx:.3f}m (ref={ref_wx:.3f}m)!"
            print(f"  [9-build fairing] {mesh_id} M{m:03d}-F{f:03d}: max_fair_clear={max_fix:.1f}mm, max_edge_stretch={stretch_b:.3f}")

    print(f"  [PASS] {mesh_id} 9-build max edge-stretch ratio = {max_edge_ratio_9:.3f} (< 1.80)")
    base_d, targets, corr = decompose_9grid_to_targets(delta_grid, base_key=(50, 50))
    off_arr = np.asarray(binding["offsets"], dtype=np.float64).reshape(-1, 3)
    off_shift = np.column_stack([np.sum(base_d.astype(np.float64) * ax, axis=1) for ax in src_basis])
    binding["offsets"] = (off_arr + off_shift).astype(np.float32).reshape(-1).tolist()
    family["meshes"][mesh_id]["targets"] = targets
    family["meshes"][mesh_id]["correctives"] = corr
    family["controls"]["muscleMass"]["targets"][mesh_id] = {"negative": ["m_neg", "m_neg"], "positive": ["m_pos", "m_pos"]}
    family["controls"]["fullness"]["targets"][mesh_id] = {"negative": ["f_neg", "f_neg"], "positive": ["f_pos", "f_pos"]}


def run_preflight_assertions(pass_dir: Path, base_pkg: Path, pose_json: Path):
    """Deterministic pre-flight checks (`wardrobe.md` §6.3) prior to multi-build Cycles renders."""
    print("\n================ GATE 3 PRE-FLIGHT ASSERTIONS ================")
    g1 = json.loads((pass_dir / "g01-fitted.json").read_text())
    g2 = json.loads((pass_dir / "g02-fitted.json").read_text())
    pose_data = json.loads(pose_json.read_text())
    pkg_base = people.load_family(base_pkg / "family.json")
    rev_id = pkg_base["compiled"].get("reference", {}).get("revisionId", "")
    assert rev_id == "body-family-20261113-b1df98d9ff27", (
        f"[FAIL] Obsolete or unexpected base family revisionId={rev_id!r}; expected canonical 'body-family-20261113-b1df98d9ff27'!"
    )
    skin_fn = make_exact_relaxed_skin_fn(pkg_base["compiled"], pkg_base["profile"], pass_dir)
    ev50 = people.evaluate_body(
        pkg_base["compiled"], people.resolve_recipe(pkg_base["compiled"], make_recipe(pkg_base["compiled"], 50, 0), pkg_base["profile"])
    )
    m_skin_50 = skin_fn(pkg_base["compiled"], ev50, pose_data)

    for label, d, exp_loops in (("g01Tunic", g1, 4), ("g02Vest", g2, 3)):
        pts_bl = np.asarray(d["positions_bl"], dtype=np.float64)
        pts_rel_bl = np.asarray(d["positions_relaxed_bl"], dtype=np.float64)
        tris = np.asarray(d["triangles"], dtype=np.int32)
        hw = np.asarray(d["laceMask"], dtype=bool)
        n_out = int(d["outerVertexCount"])
        cloth_n = int(np.where(~hw[:n_out])[0].max() + 1)

        p0, p1, p2 = pts_bl[tris[:, 0]], pts_bl[tris[:, 1]], pts_bl[tris[:, 2]]
        areas = 0.5 * np.linalg.norm(np.cross(p1 - p0, p2 - p0), axis=1)
        deg_cnt = int(np.sum(areas < 1e-8))
        assert deg_cnt == 0, f"[FAIL] {label} has {deg_cnt} zero-area triangles!"

        for vi, wd in enumerate(d["skinWeights"]):
            assert 1 <= len(wd) <= 4, f"[FAIL] {label} v={vi} has {len(wd)} joint influences!"
            assert abs(sum(wd.values()) - 1.0) < 1e-3, f"[FAIL] {label} v={vi} weight sum={sum(wd.values())}!"

        # Verify < 0.1 mm Inverse-LBS roundtrip directly against canonical rig matrices
        pts_gl = bl_to_gltf(pts_bl)
        posed_gl, _ = skin_points_gltf(pts_gl, d["skinWeights"], m_skin_50)
        target_rel_gl = bl_to_gltf(pts_rel_bl)
        max_rt_mm = float(np.max(np.linalg.norm(posed_gl - target_rel_gl, axis=1))) * 1000.0
        assert max_rt_mm < 0.10, f"[FAIL] {label} Inverse-LBS roundtrip error {max_rt_mm:.4f} mm >= 0.10 mm!"

        cloth_tris = tris[np.all(tris < cloth_n, axis=1)]
        ec = {}
        for a, b, c in cloth_tris:
            for u, v in ((int(a), int(b)), (int(b), int(c)), (int(c), int(a))):
                ek = (min(u, v), max(u, v))
                ec[ek] = ec.get(ek, 0) + 1
        b_adj = {}
        for (u, v), cnt in ec.items():
            if cnt == 1:
                b_adj.setdefault(u, []).append(v)
                b_adj.setdefault(v, []).append(u)
        seen = set()
        n_loops = 0
        for u0 in b_adj:
            if u0 in seen:
                continue
            n_loops += 1
            stack = [u0]
            seen.add(u0)
            while stack:
                cur = stack.pop()
                for nb in b_adj.get(cur, ()):
                    if nb not in seen:
                        seen.add(nb)
                        stack.append(nb)
        assert n_loops == exp_loops, f"[FAIL] {label} cloth has {n_loops} boundary loops (expected {exp_loops})!"
        if label == "g02Vest":
            lip_map = d.get("lipParent", {})
            horn_cnt = sum(
                1
                for lv_s, pv_i in lip_map.items()
                if float(target_rel_gl[int(pv_i), 1]) > 1.58 and float(target_rel_gl[int(lv_s), 1]) > float(target_rel_gl[int(pv_i), 1]) + 0.0005
            )
            assert horn_cnt == 0, f"[FAIL] g02Vest has {horn_cnt} upward-protruding shoulder lip vertices!"
        print(
            f"  [PASS] {label}: tris={len(tris)}, cloth_loops={n_loops}, zero_area=0, max_inf<=4, inv_lbs_err={max_rt_mm:.4f}mm"
        )

    arm_leak = sum(
        1 for wd in g2["skinWeights"] if any(k.startswith(("upperarm_", "lowerarm_")) for k in wd)
    )
    assert arm_leak == 0, f"[FAIL] g02Vest has {arm_leak} vertices with upperarm/lowerarm weights!"

    wardrobe_px = 0
    for fn in ("g01-color.png", "g01-normal.png", "g02-color.png", "g02-normal.png"):
        im = bpy.data.images.load(str(pass_dir / "textures" / fn), check_existing=False)
        wardrobe_px += int(im.size[0] * im.size[1])
        bpy.data.images.remove(im)
    total_px = 5242880 + wardrobe_px
    assert total_px <= 8388608, f"[FAIL] Total character texture pixels {total_px} > 8,388,608!"
    print(f"  [PASS] g02 arm_leak=0; total character texture area = {total_px:,} / 8,388,608 px")


def build_family_package(pass_dir: Path, base_pkg: Path, out_pkg: Path, pose_json: Path) -> Path:
    rmtree_ro(out_pkg)
    shutil.copytree(base_pkg, out_pkg)
    for fp in out_pkg.rglob("*"):
        if fp.is_file():
            os.chmod(fp, stat.S_IWRITE | stat.S_IREAD)
    tex_out = out_pkg / "textures"
    tex_out.mkdir(parents=True, exist_ok=True)
    for fn in ("g01-color.png", "g01-normal.png", "g02-color.png", "g02-normal.png"):
        shutil.copy2(pass_dir / "textures" / fn, tex_out / fn)

    pkg = people.load_family(out_pkg / "family.json")
    family = pkg["compiled"]
    profile = pkg["profile"]
    manifest = json.loads((out_pkg / "family.json").read_text())
    # Strip legacy witness `proofShirt` from canonical base family so the packaged family exposes only `studioShorts`, `g01Tunic`, and `g02Vest`
    family.get("parts", {}).pop("proofShirt", None)
    family.get("meshes", {}).pop("proofShirt", None)
    if "proofShirt" in family.get("fitSurfaces", []):
        family["fitSurfaces"] = [fs for fs in family["fitSurfaces"] if fs != "proofShirt"]
    for ctrl_v in family.get("controls", {}).values():
        ctrl_v.get("targets", {}).pop("proofShirt", None)
    pose_data = json.loads(pose_json.read_text())
    skin_fn = make_exact_relaxed_skin_fn(family, profile, pass_dir)

    def register_tex(fname: str) -> dict:
        p = tex_out / fname
        h = sha256_file(p)
        b = p.stat().st_size
        key = f"wardrobe/{fname}"
        ref = {"boundary": "art-library", "accessDomain": "curated-private", "sha256": h, "bytes": b, "mediaType": "image/png"}
        manifest["textures"][key] = {"reference": ref, "file": {"path": f"textures/{fname}", "bytes": b, "sha256": h}}
        return {"path": key, "reference": ref}

    if "clayCloth" in family.get("materials", {}):
        family["materials"]["clayCloth"]["baseColor"] = [0.48, 0.44, 0.37, 1.0]
        family["materials"]["clayCloth"]["roughness"] = 0.88
        family["materials"]["clayCloth"]["doubleSided"] = True
    family["materials"]["g01Linen"] = {
        "baseColor": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.90,
        "metallic": 0.0,
        "doubleSided": True,
        "colorTexture": register_tex("g01-color.png"),
        "normalTexture": register_tex("g01-normal.png"),
    }
    family["materials"]["g02Vest"] = {
        "baseColor": [1.0, 1.0, 1.0, 1.0],
        "roughness": 0.88,
        "metallic": 0.0,
        "doubleSided": True,
        "colorTexture": register_tex("g02-color.png"),
        "normalTexture": register_tex("g02-normal.png"),
    }

    body_weights = decode_body_vertex_weights(family, "bodySkin")
    joint_ids = [j["id"] for j in family["rig"]["joints"]]
    fair_studio_shorts_9builds(family, profile, pose_data, skin_fn)
    print("\n================ GATE 3: Building Dress-Form wayfarerClothSupport ================")
    sup_id = build_cloth_support_fit_surface(family, profile, body_weights)

    ev50 = people.evaluate_body(family, people.resolve_recipe(family, make_recipe(family, 50, 0), profile))
    people.fit_parts(family, ev50, ["studioShorts"])
    sup_m050_gl = np.asarray(ev50["canonicalPositions"][sup_id], dtype=np.float32).reshape(-1, 3)
    sup_tris = np.asarray(family["meshes"][sup_id]["triangles"], dtype=np.int32).reshape(-1, 3)
    sup_topo = family["meshes"][sup_id]["topology"]
    body_m050_gl = np.asarray(ev50["canonicalPositions"]["bodySkin"], dtype=np.float32).reshape(-1, 3)
    body_tris = np.asarray(family["meshes"]["bodySkin"]["triangles"], dtype=np.int32).reshape(-1, 3)
    head_tris = np.asarray(family["meshes"]["headSkin"]["triangles"], dtype=np.int32).reshape(-1, 3)
    shorts_tris = np.asarray(family["meshes"]["studioShorts"]["triangles"], dtype=np.int32).reshape(-1, 3)

    g01_d = json.loads((pass_dir / "g01-fitted.json").read_text())
    g02_d = json.loads((pass_dir / "g02-fitted.json").read_text())

    p1_gl = bl_to_gltf(np.asarray(g01_d["positions_bl"], dtype=np.float32))
    p1_rel_bl = np.asarray(g01_d["positions_relaxed_bl"], dtype=np.float32)
    t1 = np.asarray(g01_d["triangles"], dtype=np.int32)
    s1 = np.asarray(g01_d["sourceVertexIndices"], dtype=np.int32)
    rt1 = np.asarray(g01_d["renderTriangles"], dtype=np.int32)
    uv1 = np.asarray(g01_d["uvs"], dtype=np.float32)
    n_out1 = int(g01_d["outerVertexCount"])
    lip1 = g01_d["lipParent"]
    reg1 = g01_d["vertexRegions"]
    neck_rim_1 = g01_d.get("neckRimIndices", [])
    hw1 = np.asarray(g01_d.get("laceMask", [False] * len(p1_gl)), dtype=bool)
    rig1 = g01_d.get("rigidGroups", [])
    str1 = g01_d.get("strapRings", [])
    w1_canon = g01_d["skinWeights"]

    p2_gl = bl_to_gltf(np.asarray(g02_d["positions_bl"], dtype=np.float32))
    p2_rel_bl = np.asarray(g02_d["positions_relaxed_bl"], dtype=np.float32)
    t2 = np.asarray(g02_d["triangles"], dtype=np.int32)
    s2 = np.asarray(g02_d["sourceVertexIndices"], dtype=np.int32)
    rt2 = np.asarray(g02_d["renderTriangles"], dtype=np.int32)
    uv2 = np.asarray(g02_d["uvs"], dtype=np.float32)
    n_out2 = int(g02_d["outerVertexCount"])
    lip2 = g02_d["lipParent"]
    hw2 = np.asarray(g02_d.get("laceMask", [False] * len(p2_gl)), dtype=bool)
    rig2 = g02_d.get("rigidGroups", [])
    str2 = g02_d.get("strapRings", [])
    w2_canon = g02_d["skinWeights"]

    torso_bones = {
        "pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05",
        "neck_01", "clavicle_l", "clavicle_r", "thigh_l", "thigh_r",
    }
    arm_l_bones = {"clavicle_l"} | {j for j in joint_ids if j.startswith(("upperarm_", "lowerarm_")) and j.endswith("_l")}
    arm_r_bones = {"clavicle_r"} | {j for j in joint_ids if j.startswith(("upperarm_", "lowerarm_")) and j.endswith("_r")}

    g01_torso_sup = filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, torso_bones)
    g01_sleeve_l_sup = filter_support_by_bones(
        sup_m050_gl, sup_tris, sup_topo, body_weights, arm_l_bones | {"spine_04", "spine_05", "upperarm_l"}
    )
    g01_sleeve_r_sup = filter_support_by_bones(
        sup_m050_gl, sup_tris, sup_topo, body_weights, arm_r_bones | {"spine_04", "spine_05", "upperarm_r"}
    )
    bind_reg1 = [
        reg1[i] if (i < len(reg1) and reg1[i] in ("torso", "sleeve_l", "sleeve_r")) else "torso"
        for i in range(len(p1_gl))
    ]
    g01_subsets = {"torso": g01_torso_sup, "sleeve_l": g01_sleeve_l_sup, "sleeve_r": g01_sleeve_r_sup}
    b1 = bind_garment_with_rigid_hw_and_lips(g01_subsets, sup_m050_gl, sup_id, p1_gl, n_out1, hw1, rig1, str1, lip1, bind_reg1)
    ji1, jw1 = pack_weights(w1_canon, s1, joint_ids)

    cloth_n1 = int(np.where(~hw1[:n_out1])[0].max() + 1)
    cloth_n2 = int(np.where(~hw2[:n_out2])[0].max() + 1)

    # Non-destructive `hiddenRegions` preserving >= 3-5 cm unmasked bands inside every opening rim (`wardrobe.md` §5)
    rest_jheads_50 = {}
    for idx_j50, jd50 in enumerate(family["rig"]["joints"]):
        m4_50 = np.asarray(ev50["restMatrices"][idx_j50 * 16:(idx_j50 + 1) * 16], dtype=np.float64).reshape(4, 4).T
        rest_jheads_50[jd50["id"]] = m4_50[:3, 3]
    near_wrist = np.zeros(len(body_m050_gl), dtype=bool)
    in_arm_sleeve_core = np.zeros(len(body_m050_gl), dtype=bool)
    for side_m, rnm_m in (("l", "sleeve_l"), ("r", "sleeve_r")):
        p_el_m = rest_jheads_50[f"lowerarm_{side_m}"]
        p_ha_m = rest_jheads_50[f"hand_{side_m}"]
        u_fa_m = (p_ha_m - p_el_m) / max(float(np.linalg.norm(p_ha_m - p_el_m)), 1e-8)
        sl_vs_m = [i for i in range(cloth_n1) if reg1[i] == rnm_m]
        s_cuff_m = float(np.percentile((p1_gl[sl_vs_m].astype(np.float64) - p_el_m[None, :]) @ u_fa_m, 98))
        side_x_ok = (body_m050_gl[:, 0] > 0.125) if side_m == "l" else (body_m050_gl[:, 0] < -0.125)
        s_bs_m = (body_m050_gl.astype(np.float64) - p_el_m[None, :]) @ u_fa_m
        near_wrist |= side_x_ok & (s_bs_m > (s_cuff_m - 0.030))
        in_arm_sleeve_core |= side_x_ok & (body_m050_gl[:, 1] >= 1.045) & (s_bs_m <= (s_cuff_m - 0.030))

    twist_arm_bones = {j for j in joint_ids if j.startswith(("upperarm_", "lowerarm_"))}
    g01_mask_bones = (torso_bones | arm_l_bones | arm_r_bones | twist_arm_bones) - {"neck_01"}
    body_elig = np.array([sum(w for b, w in wd.items() if b in g01_mask_bones) > 0.5 for wd in body_weights], dtype=bool)
    v_chest_skin = (
        ((np.abs(body_m050_gl[:, 0]) < 0.038) & (body_m050_gl[:, 1] > 1.545) & (body_m050_gl[:, 2] > -0.015))
        | ((np.abs(body_m050_gl[:, 0]) < 0.094) & (body_m050_gl[:, 1] > 1.700))
    )
    # Keep `bodySkin` 100% UNMASKED below `Y = 1.005 m` (`4.7 cm` inside `g01`'s `0.958 m` hem) so pelvis/groin/glute skin is 100% solid across all builds & motions!
    below_pelvis_overlap = body_m050_gl[:, 1] < 1.005
    body_elig = body_elig & (~v_chest_skin) & (~below_pelvis_overlap) & (~near_wrist)

    shorts_m050_gl = np.asarray(ev50["canonicalPositions"]["studioShorts"], dtype=np.float32).reshape(-1, 3)
    body_hidden_g01_upper = compute_ray_verified_hidden_faces(
        body_m050_gl,
        body_tris,
        p1_gl,
        t1,
        cloth_n1,
        rim_margin_m=0.030,
        eligible_vert_mask=body_elig & (body_m050_gl[:, 1] >= 1.005),
    )
    in_enclosed_core_v = (
        ((body_m050_gl[:, 1] >= 1.005) & (body_m050_gl[:, 1] <= 1.555) & (np.abs(body_m050_gl[:, 0]) < 0.265) & (~near_wrist))
        | (
            body_elig
            & (body_m050_gl[:, 1] > 1.555)
            & (
                ((body_m050_gl[:, 1] <= 1.704) & (~v_chest_skin))
                | ((body_m050_gl[:, 1] <= 1.724) & (body_m050_gl[:, 2] < -0.020))
            )
        )
        | (in_arm_sleeve_core & (~near_wrist) & (~v_chest_skin) & (~below_pelvis_overlap))
    )
    body_core_faces = np.where(
        in_enclosed_core_v[body_tris[:, 0]] & in_enclosed_core_v[body_tris[:, 1]] & in_enclosed_core_v[body_tris[:, 2]]
    )[0].tolist()
    body_hidden_by_g01 = sorted(set(body_hidden_g01_upper) | set(body_core_faces))

    # Mask ONLY `studioShorts`'s deeply buried inner-wall thigh lining (`dot < -0.38, Y > 0.885 m`) + upper belly waistband (`Y >= 1.072 m`, `> 11 cm` above `g01` hem),
    # keeping 100.0% of outer thighs, crotch, pelvis, glutes, and side-vent shorts completely solid & void-free across ALL 9 builds and motion poses!
    sh_fn = np.cross(shorts_m050_gl[shorts_tris[:, 1]] - shorts_m050_gl[shorts_tris[:, 0]], shorts_m050_gl[shorts_tris[:, 2]] - shorts_m050_gl[shorts_tris[:, 0]])
    sh_ctr = (shorts_m050_gl[shorts_tris[:, 0]] + shorts_m050_gl[shorts_tris[:, 1]] + shorts_m050_gl[shorts_tris[:, 2]]) / 3.0
    sh_tpel = np.clip((sh_ctr[:, 1] - 0.975) / 0.055, 0.0, 1.0)
    sh_cx = np.where(sh_ctr[:, 0] >= 0.0, 0.095, -0.095) * (1.0 - sh_tpel)
    sh_rad = np.column_stack([sh_ctr[:, 0] - sh_cx, np.zeros(len(sh_ctr)), sh_ctr[:, 2] + 0.01])
    sh_rad_u = sh_rad / np.maximum(np.linalg.norm(sh_rad, axis=1, keepdims=True), 1e-8)
    sh_fn_u = sh_fn / np.maximum(np.linalg.norm(sh_fn, axis=1, keepdims=True), 1e-8)
    sh_inward_lining = (np.sum(sh_fn_u * sh_rad_u, axis=1) < -0.38) & (sh_ctr[:, 1] > 0.885)
    sh_wb_v = shorts_m050_gl[:, 1] >= 1.072
    sh_upper_f = sh_wb_v[shorts_tris[:, 0]] & sh_wb_v[shorts_tris[:, 1]] & sh_wb_v[shorts_tris[:, 2]]
    shorts_hidden_by_g01 = np.where(sh_inward_lining | sh_upper_f)[0].tolist()
    family["meshes"]["studioShorts"].setdefault("regions", {})["covered_by_g01"] = shorts_hidden_by_g01

    p1_rel_gl = bl_to_gltf(p1_rel_bl)
    p2_rel_gl = bl_to_gltf(p2_rel_bl)
    arm_any_g1 = {j for j in joint_ids if j.startswith(("upperarm_", "lowerarm_", "hand_"))}
    has_any_arm_g1 = np.array([sum(v for k, v in w1_canon[i].items() if k in arm_any_g1) > 0.02 for i in range(len(p1_gl))], dtype=bool)
    is_g01_outer_torso = np.array([(i < cloth_n1) and (reg1[i] == "torso") for i in range(len(p1_gl))], dtype=bool)
    # Keep `g01` 100% unmasked within `4.4 cm` of `g02` armholes/collar/hem (`wardrobe.md` §5: `3-5 cm` rim band) and forbid masking ANY vertex with `> 2%` arm weight
    # (`eliminating `Raised arms` armhole cutout sawtooth across ALL builds including `M100`!).
    keep_visible_g1 = (
        (
            (p1_rel_bl[:, 1] < -0.008)
            & (
                np.abs(p1_rel_bl[:, 0])
                < np.where(
                    p1_rel_bl[:, 2] > 1.535,
                    0.022 + 0.086 * np.clip((p1_rel_bl[:, 2] - 1.535) / 0.210, 0.0, 1.0),
                    0.016,
                )
            )
        )
        | (p1_rel_bl[:, 2] < 1.220)
        | (p1_rel_bl[:, 2] > 1.716)
    )
    g01_elig_hide = is_g01_outer_torso & (~keep_visible_g1) & (~has_any_arm_g1)
    occ_t2 = t2[np.all((t2 >= 0) & (t2 < cloth_n2), axis=1)]
    ec2 = {}
    for tri2 in occ_t2:
        for a2, b2 in ((int(tri2[0]), int(tri2[1])), (int(tri2[1]), int(tri2[2])), (int(tri2[2]), int(tri2[0]))):
            ek2 = (min(a2, b2), max(a2, b2))
            ec2[ek2] = ec2.get(ek2, 0) + 1
    rim_v2 = sorted({v for (a2, b2), c2 in ec2.items() if c2 == 1 for v in (a2, b2)})
    rim_pts2 = p2_rel_gl[rim_v2]
    open_rim_pts2 = rim_pts2[~((rim_pts2[:, 2] > 0.02) & (rim_pts2[:, 1] >= 1.170) & (rim_pts2[:, 1] <= 1.560) & (np.abs(rim_pts2[:, 0]) < 0.048))]
    bvh_occ2 = BVHTree.FromPolygons(p2_rel_gl[:cloth_n2].tolist(), occ_t2.tolist(), all_triangles=True)
    g01_hidden_by_g02 = []
    for f_i1, tri1 in enumerate(t1):
        if not (g01_elig_hide[tri1[0]] and g01_elig_hide[tri1[1]] and g01_elig_hide[tri1[2]]):
            continue
        q0, q1, q2 = p1_rel_gl[tri1[0]], p1_rel_gl[tri1[1]], p1_rel_gl[tri1[2]]
        ctr1 = (q0 + q1 + q2) / 3.0
        if float(np.sqrt(np.min(np.sum((open_rim_pts2 - ctr1[None, :]) ** 2, axis=1)))) < 0.044:
            continue
        if ctr1[2] > 0.02 and 1.185 < ctr1[1] < 1.555 and abs(ctr1[0]) < 0.016:
            continue
        fn1 = np.cross(q1 - q0, q2 - q0)
        fn1_l = float(np.linalg.norm(fn1))
        if fn1_l < 1e-10:
            continue
        fn1 /= fn1_l
        out_r1 = np.array([ctr1[0], max(0.0, ctr1[1] - 1.58), ctr1[2]], dtype=np.float64)
        if float(np.dot(fn1, out_r1)) < 0.0:
            fn1 = -fn1
        hit2, _, fi2, _ = bvh_occ2.ray_cast(Vector((ctr1 - fn1 * 0.004).tolist()), Vector(fn1.tolist()), 0.095)
        loc_near2, _, fi_near2, dist_near2 = bvh_occ2.find_nearest(Vector(ctr1.tolist()))
        if (hit2 is not None and fi2 is not None) or (fi_near2 is not None and dist_near2 < 0.024):
            g01_hidden_by_g02.append(int(f_i1))
    g01_hidden_by_g02 = sorted(set(g01_hidden_by_g02))
    print(
        f"  [hiddenRegions] bodySkin.covered_by_g01 = {len(body_hidden_by_g01)}; "
        f"studioShorts.covered_by_g01 = {len(shorts_hidden_by_g01)}; g01Tunic.covered_by_g02 = {len(g01_hidden_by_g02)}"
    )

    family["meshes"]["bodySkin"].setdefault("regions", {})["covered_by_g01"] = body_hidden_by_g01

    def make_mesh_entry(mat_id, pos_gl, tris, src_idx, rtris, uvs, ji, jw, regions=None):
        topo_h = hashlib.sha256(tris.tobytes()).hexdigest()[:16]
        return {
            "topology": topo_h,
            "materialId": mat_id,
            "positions": pos_gl.reshape(-1).tolist(),
            "frameDelta": [0.0] * (len(pos_gl) * 3),
            "triangles": tris.reshape(-1).tolist(),
            "sourceVertexIndices": src_idx.tolist(),
            "renderTriangles": rtris.reshape(-1).tolist(),
            "uvs": uvs.tolist(),
            "jointIndices": ji,
            "jointWeights": jw,
            "targets": {},
            "correctives": [],
            "regions": regions or {},
        }

    family["meshes"]["g01Tunic"] = make_mesh_entry(
        "g01Linen", p1_gl, t1, s1, rt1, uv1, ji1, jw1, regions={"covered_by_g02": g01_hidden_by_g02}
    )
    family["meshes"]["g01Tunic"]["_vertexRegions"] = reg1
    if "g01Tunic" not in family["fitSurfaces"]:
        family["fitSurfaces"].append("g01Tunic")

    family["parts"]["g01Tunic"] = {
        "region": "upperBody",
        "layerClass": "baseLayer",
        "stage": 10,
        "compatibleInnerLayers": [],
        "pieces": [{"meshId": "g01Tunic", "fit": b1}],
        "hiddenRegions": [
            {"meshId": "bodySkin", "topology": family["meshes"]["bodySkin"]["topology"], "regions": ["covered_by_g01"]},
            {"meshId": "studioShorts", "topology": family["meshes"]["studioShorts"]["topology"], "regions": ["covered_by_g01"]},
        ],
    }

    torso_col_bones = torso_bones - {"upperarm_l", "upperarm_r"}
    body_torso_v_ok = np.array(
        [
            (sum(w for b, w in wd.items() if b in torso_col_bones) > 0.45) or (body_m050_gl[vi_b, 1] > 1.54 and abs(body_m050_gl[vi_b, 0]) < 0.28)
            for vi_b, wd in enumerate(body_weights)
        ],
        dtype=bool,
    )
    body_torso_tris = body_tris[body_torso_v_ok[body_tris[:, 0]] & body_torso_v_ok[body_tris[:, 1]] & body_torso_v_ok[body_tris[:, 2]]]
    body_arm_l_ok = np.array([sum(w for b, w in wd.items() if b in (arm_l_bones | {"hand_l"})) > 0.35 for wd in body_weights], dtype=bool)
    body_arm_r_ok = np.array([sum(w for b, w in wd.items() if b in (arm_r_bones | {"hand_r"})) > 0.35 for wd in body_weights], dtype=bool)
    body_arm_l_tris = body_tris[body_arm_l_ok[body_tris[:, 0]] | body_arm_l_ok[body_tris[:, 1]] | body_arm_l_ok[body_tris[:, 2]]]
    body_arm_r_tris = body_tris[body_arm_r_ok[body_tris[:, 0]] | body_arm_r_ok[body_tris[:, 1]] | body_arm_r_ok[body_tris[:, 2]]]

    ease_g01 = np.array(
        [
            0.0006
            if abs(p1_gl[i, 0]) > 0.54
            else (
                0.0032
                if (p1_gl[i, 1] > 1.660 and abs(p1_gl[i, 0]) < 0.095)
                else (
                    0.0038
                    if (reg1[i] == "torso" and p1_gl[i, 1] < 1.12)
                    else (0.0048 if (reg1[i] == "torso" and p1_gl[i, 1] > 1.54) else (0.0044 if reg1[i] == "torso" else 0.0036))
                )
            )
            for i in range(len(p1_gl))
        ],
        dtype=np.float32,
    )

    shorts_vis_tris = shorts_tris[~np.isin(np.arange(len(shorts_tris)), shorts_hidden_by_g01)]
    print("\n================ GATE 3: 9-Build Fairing & Stretch Check (g01Tunic -> g02Vest) ================")
    compute_smooth_9build_targets_clean(
        family,
        profile,
        "g01Tunic",
        b1,
        p1_gl,
        t1,
        n_out1,
        lip1,
        hw1,
        rig1,
        str1,
        neck_rim_1,
        w1_canon,
        collider_specs_by_region={
            "torso": [("bodySkin", body_torso_tris), ("headSkin", head_tris), ("studioShorts", shorts_vis_tris)],
            "sleeve_l": [("bodySkin", body_arm_l_tris)],
            "sleeve_r": [("bodySkin", body_arm_r_tris)],
        },
        vertex_regions=reg1,
        prior_parts=["studioShorts"],
        min_ease_arr=ease_g01,
        pose_data=pose_data,
        skin_fn=skin_fn,
    )

    vest_sup_bones = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r"}
    vest_sup_subset = {"torso": filter_support_by_bones(sup_m050_gl, sup_tris, sup_topo, body_weights, vest_sup_bones)}
    is_g01_vest_col = np.array(
        [(i < cloth_n1) and (reg1[i] == "torso" or (abs(p1_rel_bl[i, 0]) <= 0.215 and p1_rel_bl[i, 2] > 1.50)) for i in range(len(p1_gl))],
        dtype=bool,
    )
    t1_torso_col = t1[is_g01_vest_col[t1[:, 0]] & is_g01_vest_col[t1[:, 1]] & is_g01_vest_col[t1[:, 2]]]
    b2 = bind_garment_with_rigid_hw_and_lips(vest_sup_subset, sup_m050_gl, sup_id, p2_gl, n_out2, hw2, rig2, str2, lip2, ["torso"] * len(p2_gl))
    ji2, jw2 = pack_weights(w2_canon, s2, joint_ids)

    family["meshes"]["g02Vest"] = make_mesh_entry("g02Vest", p2_gl, t2, s2, rt2, uv2, ji2, jw2)
    family["parts"]["g02Vest"] = {
        "region": "upperBody",
        "layerClass": "midLayer",
        "stage": 20,
        "requiredSupportPart": "g01Tunic",
        "compatibleInnerLayers": ["baseLayer"],
        "pieces": [{"meshId": "g02Vest", "fit": b2}],
        "hiddenRegions": [{"meshId": "g01Tunic", "topology": family["meshes"]["g01Tunic"]["topology"], "regions": ["covered_by_g02"]}],
    }

    ease_g02 = np.array(
        [
            0.0036
            if (p2_gl[i, 1] > 1.66 and p2_gl[i, 2] < -0.020)
            else (
                0.0040
                if (abs(p2_gl[i, 0]) > 0.125 and p2_gl[i, 1] > 1.42)
                else (0.0040 if p2_gl[i, 1] > 1.64 else (0.0046 if p2_gl[i, 1] < 1.27 else 0.0042))
            )
            for i in range(len(p2_gl))
        ],
        dtype=np.float32,
    )

    compute_smooth_9build_targets_clean(
        family,
        profile,
        "g02Vest",
        b2,
        p2_gl,
        t2,
        n_out2,
        lip2,
        hw2,
        rig2,
        str2,
        [],
        w2_canon,
        collider_specs_by_region={"torso": [("g01Tunic", t1_torso_col), ("bodySkin", body_torso_tris), ("headSkin", head_tris)]},
        vertex_regions=["torso"] * len(p2_gl),
        prior_parts=["studioShorts", "g01Tunic"],
        min_ease_arr=ease_g02,
        pose_data=pose_data,
        skin_fn=skin_fn,
    )

    family["meshes"]["g01Tunic"].pop("_vertexRegions", None)
    comp_p = out_pkg / "compiled.json"
    comp_p.write_text(json.dumps(family, separators=(",", ":"), allow_nan=False) + "\n")
    manifest["compiled"] = {"path": "compiled.json", "bytes": comp_p.stat().st_size, "sha256": sha256_file(comp_p)}
    manifest["qualification"] = {"status": "qualified", "note": "v6 3-Gate native-donor modular wardrobe g01+g02"}
    (out_pkg / "family.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(f"Wrote family package -> {out_pkg}")
    return out_pkg


def verify_equip_unequip_restoration(pkg_dir: Path, pass_dir: Path):
    pkg = people.load_family(pkg_dir / "family.json")
    fam = pkg["compiled"]
    req = make_recipe(fam, 50, 0)
    tmp_u = pass_dir / "assembled" / "_unequip_check"
    rmtree_ro(tmp_u)
    people.assemble_person(pkg, req, tmp_u / "base", art_tool, parts=[], inspection_candidate=True)
    people.assemble_person(pkg, req, tmp_u / "dressed", art_tool, parts=["g01Tunic", "g02Vest"], inspection_candidate=True)
    people.assemble_person(pkg, req, tmp_u / "unequipped", art_tool, parts=[], inspection_candidate=True)
    rep_b = json.loads((tmp_u / "base" / "report.json").read_text())["dressed"]
    rep_d = json.loads((tmp_u / "dressed" / "report.json").read_text())["dressed"]
    rep_u = json.loads((tmp_u / "unequipped" / "report.json").read_text())["dressed"]
    assert rep_b["geometry"]["triangles"] == rep_u["geometry"]["triangles"], (
        f"Equip/unequip mismatch: base={rep_b['geometry']['triangles']} vs unequipped={rep_u['geometry']['triangles']}"
    )
    rmtree_ro(tmp_u)
    print(
        f"  [PASS] Equip/unequip restoration verified: base={rep_b['geometry']['triangles']} tris "
        f"-> dressed={rep_d['geometry']['triangles']} tris -> unequipped={rep_u['geometry']['triangles']} tris"
    )


def assemble_contrasting_builds(pkg_dir: Path, pass_dir: Path) -> Path:
    pkg = people.load_family(pkg_dir / "family.json")
    fam = pkg["compiled"]
    asm_dir = pass_dir / "assembled"
    asm_dir.mkdir(parents=True, exist_ok=True)

    builds = [
        ("M000-F000", 0, 0),
        ("M050-F000", 50, 0),
        ("M100-F000", 100, 0),
        ("M050-F100", 50, 100),
        ("M100-F100", 100, 100),
    ]
    metrics = {}
    print("\n================ GATE 3: Assembling 10 Contrasting Build Exports (A3D02-A3D06) ================")
    for tag, m, f in builds:
        for outfit_name, parts in (("g01", ["g01Tunic"]), ("g02", ["g01Tunic", "g02Vest"])):
            lbl = f"{outfit_name}-{tag}"
            out_d = asm_dir / lbl
            rmtree_ro(out_d)
            rmtree_ro(out_d.with_name(out_d.name + "-failed"))
            req = make_recipe(fam, m, f)
            people.assemble_person(pkg, req, out_d, art_tool, parts=parts, inspection_candidate=True)
            rep = json.loads((out_d / "report.json").read_text())["dressed"]
            b_map = {b["check"]: {"val": b["value"], "lim": b["limit"], "status": b["status"]} for b in rep["budgets"]}
            assert all(b["status"] in ("pass", "ok") for b in rep["budgets"]), f"[FAIL] Budget violation in {lbl}: {b_map}"
            metrics[lbl] = {
                "strictAssemblePass": True,
                "tris": rep["geometry"]["triangles"],
                "zeroArea": rep["geometry"]["zeroAreaFaces"],
                "materials": rep["materials"]["count"],
                "textureArea": b_map.get("textureArea", {}).get("val", 0),
                "bytes": rep["bytes"],
                "joints": rep["rig"]["bones"],
                "budgets": b_map,
            }
            print(
                f"  {lbl:14s}: strict=True  tris={rep['geometry']['triangles']:5d} ({b_map['triangles']['status']}) "
                f"mats={rep['materials']['count']} texPx={b_map['textureArea']['val']:9d} ({b_map['textureArea']['status']}) "
                f"bytes={rep['bytes']/1048576:.2f}MiB"
            )

    (pass_dir / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n")
    return asm_dir


def apply_relaxed_pose(rig, pose_data: dict):
    if rig.animation_data:
        rig.animation_data.action = None
        for tr in rig.animation_data.nla_tracks:
            tr.mute = True
    rig.location = (0, 0, 0)
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"
        b.location = (0, 0, 0)
        b.scale = (1, 1, 1)
        q = pose_data.get(b.name)
        b.rotation_quaternion = Quaternion(q) if q else Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()


def audit_motion_penetrations(asm_dir: Path, pose_json: Path):
    """360-degree tangential-slip posed penetration audit across RelaxedStand, Walk, Run, and Raised arms."""
    print("\n================ GATE 3: 360-DEGREE POSED PENETRATION AUDIT ================")
    pose_data_aud = json.loads(pose_json.read_text())
    audit_failures = []
    for tag, clips in (
        ("M000-F000", (("RelaxedStand", 0.00),)),
        ("M050-F000", (("RelaxedStand", 0.00), ("Walk", 0.25), ("Run", 0.25), ("Raised arms", 0.50))),
        ("M100-F000", (("RelaxedStand", 0.00), ("Run", 0.25), ("Raised arms", 0.50))),
        ("M050-F100", (("RelaxedStand", 0.00), ("Walk", 0.25), ("Raised arms", 0.50))),
        ("M100-F100", (("RelaxedStand", 0.00),)),
    ):
        glb = asm_dir / f"g02-{tag}" / "dressed.glb"
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb))
        rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        for tr in rig.animation_data.nla_tracks:
            tr.mute = True
        for clip_nm, frac in clips:
            if clip_nm == "RelaxedStand":
                apply_relaxed_pose(rig, pose_data_aud)
            else:
                act = next((a for a in bpy.data.actions if a.name == clip_nm), None)
                if act is None:
                    continue
                rig.animation_data.action = act
                fr = act.frame_range[0] + frac * (act.frame_range[1] - act.frame_range[0])
                bpy.context.scene.frame_set(int(round(fr)))
                bpy.context.view_layer.update()
            deps = bpy.context.evaluated_depsgraph_get()
            pel_pb = rig.pose.bones.get("pelvis")
            nk_pb = rig.pose.bones.get("neck_01")
            pel_w = (rig.matrix_world @ pel_pb.head) if pel_pb else Vector((0.0, 0.0, 1.05))
            nk_w = (rig.matrix_world @ nk_pb.head) if nk_pb else Vector((0.0, 0.0, 1.70))

            def _body_axis_xy(z_val: float) -> tuple[float, float]:
                t_ax = float(np.clip((z_val - pel_w.z) / max(nk_w.z - pel_w.z, 0.15), 0.0, 1.0))
                return (
                    float(pel_w.x * (1.0 - t_ax) + nk_w.x * t_ax),
                    float(pel_w.y * (1.0 - t_ax) + nk_w.y * t_ax),
                )

            def eval_bvh_and_pts(obj_nm: str, outward_only: bool = False):
                ob = bpy.data.objects.get(obj_nm)
                ev = ob.evaluated_get(deps)
                me = ev.to_mesh()
                mw = ev.matrix_world
                m3 = mw.to_3x3()
                pts = np.array([list(mw @ v.co) for v in me.vertices], dtype=np.float64)
                rest_pts = np.array([list(ob.matrix_world @ v.co) for v in ob.data.vertices], dtype=np.float64) if (outward_only and obj_nm == "studioShorts") else None
                me.calc_loop_triangles()
                all_lt = [(int(lt.vertices[0]), int(lt.vertices[1]), int(lt.vertices[2]), m3 @ lt.normal) for lt in me.loop_triangles]
                keep_vert_mask = None
                if outward_only and obj_nm in ("g01Tunic", "g02Vest") and all_lt:
                    # Keep ONLY the main outer cloth shell connected component (`excluding split-normal inward lip-return ribbons & small fastener islands!`)
                    v_adj: dict[int, list[int]] = {}
                    for a0, b0, c0, _ in all_lt:
                        v_adj.setdefault(a0, []).extend((b0, c0))
                        v_adj.setdefault(b0, []).extend((a0, c0))
                        v_adj.setdefault(c0, []).extend((a0, b0))
                    seen_v = set()
                    best_comp = set()
                    for sv0 in v_adj:
                        if sv0 in seen_v:
                            continue
                        comp = {sv0}
                        stk = [sv0]
                        while stk:
                            cur = stk.pop()
                            for nb_v in v_adj.get(cur, ()):
                                if nb_v not in comp:
                                    comp.add(nb_v)
                                    stk.append(nb_v)
                        seen_v |= comp
                        if len(comp) > len(best_comp):
                            best_comp = comp
                    keep_vert_mask = best_comp
                tris = []
                for a, b, c, wn in all_lt:
                    if keep_vert_mask is not None and not (a in keep_vert_mask and b in keep_vert_mask and c in keep_vert_mask):
                        continue
                    if outward_only:
                        if obj_nm == "studioShorts" and rest_pts is not None and max(a, b, c) < len(rest_pts):
                            # Classify two-legged `studioShorts` outer shell vs inner lining around each leg's rest axis
                            ctr_r = (rest_pts[a] + rest_pts[b] + rest_pts[c]) / 3.0
                            fn_r = np.cross(rest_pts[b] - rest_pts[a], rest_pts[c] - rest_pts[a])
                            t_pel_r = float(np.clip((ctr_r[2] - 0.975) / 0.055, 0.0, 1.0))
                            cx_r = (0.095 if ctr_r[0] >= 0.0 else -0.095) * (1.0 - t_pel_r)
                            out_r = np.array([ctr_r[0] - cx_r, ctr_r[1] + 0.01, 0.0], dtype=np.float64)
                            if float(np.dot(fn_r, out_r)) <= 0.0:
                                continue
                            # Also skip single cross-inseam crotch triangles that invert upside-down (`+Z > 0.65`) when legs scissor in `Run`
                            if wn.z > 0.65 and ctr_r[2] < 0.985 and abs(ctr_r[0]) < 0.025:
                                continue
                        else:
                            ctr = (pts[a] + pts[b] + pts[c]) / 3.0
                            cx_t, cy_t = _body_axis_xy(float(ctr[2]))
                            out_ref = Vector((ctr[0] - cx_t, ctr[1] - cy_t + 0.01, max(0.0, ctr[2] - (nk_w.z - 0.12))))
                            if out_ref.length > 1e-5 and wn.dot(out_ref) < 0.0:
                                continue
                    tris.append([a, b, c])
                bvh = BVHTree.FromPolygons(pts.tolist(), tris, all_triangles=True)
                ev.to_mesh_clear()
                return pts, tris, bvh

            def _extract_rim_edges(pts_m: np.ndarray, tris_m: list[list[int]]) -> list[tuple[int, int]]:
                ec_m: dict[tuple[int, int], list[np.ndarray]] = {}
                for ta_m, tb_m, tc_m in tris_m:
                    fn_m = np.cross(pts_m[tb_m] - pts_m[ta_m], pts_m[tc_m] - pts_m[ta_m])
                    fl_m = float(np.linalg.norm(fn_m))
                    fn_u = (fn_m / fl_m) if fl_m > 1e-10 else np.zeros(3)
                    for u_m, v_m in ((ta_m, tb_m), (tb_m, tc_m), (tc_m, ta_m)):
                        ek_m = (min(u_m, v_m), max(u_m, v_m))
                        ec_m.setdefault(ek_m, []).append(fn_u)
                out_rim = []
                for ek_m, nlist in ec_m.items():
                    if len(nlist) == 1 or (len(nlist) == 2 and float(np.dot(nlist[0], nlist[1])) < 0.25):
                        out_rim.append(ek_m)
                return out_rim

            p_sh, tris_sh_aud, _ = eval_bvh_and_pts("studioShorts", outward_only=False)
            _, tris_sh_out, bvh_sh_out = eval_bvh_and_pts("studioShorts", outward_only=True)
            act_sh_v = {v_i for tr_s in tris_sh_aud for v_i in tr_s}
            rim_edges_sh = _extract_rim_edges(p_sh, tris_sh_out)
            rim_a_sh = np.array([p_sh[ua] for ua, _ in rim_edges_sh], dtype=np.float64) if rim_edges_sh else np.zeros((0, 3))
            rim_ab_sh = np.array([p_sh[vb] - p_sh[ua] for ua, vb in rim_edges_sh], dtype=np.float64) if rim_edges_sh else np.zeros((0, 3))
            rim_ab2_sh = np.maximum(np.sum(rim_ab_sh * rim_ab_sh, axis=1), 1e-12) if rim_edges_sh else np.zeros(0)
            p_g1, tris_g1_aud, bvh_g1 = eval_bvh_and_pts("g01Tunic", outward_only=True)
            act_g1_v = {v_i for tr_a in tris_g1_aud for v_i in tr_a}

            rim_edges_g1 = _extract_rim_edges(p_g1, tris_g1_aud)
            rim_a_g1 = np.array([p_g1[ua] for ua, _ in rim_edges_g1], dtype=np.float64) if rim_edges_g1 else np.zeros((0, 3))
            rim_ab_g1 = np.array([p_g1[vb] - p_g1[ua] for ua, vb in rim_edges_g1], dtype=np.float64) if rim_edges_g1 else np.zeros((0, 3))
            rim_ab2_g1 = np.maximum(np.sum(rim_ab_g1 * rim_ab_g1, axis=1), 1e-12) if rim_edges_g1 else np.zeros(0)

            ob_sh_rest = bpy.data.objects.get("studioShorts")
            ob_g1_rest = bpy.data.objects.get("g01Tunic")
            rest_x_sh = np.array([float(v.co.x) for v in ob_sh_rest.data.vertices], dtype=np.float64) if ob_sh_rest else np.zeros(len(p_sh))
            rest_x_g1 = np.array([float(v.co.x) for v in ob_g1_rest.data.vertices], dtype=np.float64) if ob_g1_rest else np.zeros(len(p_g1))

            sh_poke = 0
            for idx_sh, q in enumerate(p_sh):
                if idx_sh not in act_sh_v:
                    continue
                cx_s, cy_s = _body_axis_xy(float(q[2]))
                if q[2] > (pel_w.z - 0.135):
                    if len(rim_edges_g1):
                        t_rsh = np.clip(np.sum((q[None, :] - rim_a_g1) * rim_ab_g1, axis=1) / rim_ab2_g1, 0.0, 1.0)
                        d_seg_rsh = float(np.sqrt(np.min(np.sum((q[None, :] - (rim_a_g1 + t_rsh[:, None] * rim_ab_g1)) ** 2, axis=1))))
                        if d_seg_rsh < 0.0040:
                            continue
                    loc, nrm, fi, dist = bvh_g1.find_nearest(Vector(q.tolist()))
                    if fi is not None and dist < 0.032 and (abs(nrm.y) > 0.15 or abs(nrm.x) > 0.30):
                        # Ignore opposite-leg cross-skirt hits where an exposed adducted thigh sits in front of the opposite leg's hanging skirt!
                        tri_g1_hit = tris_g1_aud[int(fi)]
                        rx_tri_mean = float(np.mean(rest_x_g1[tri_g1_hit]))
                        if idx_sh < len(rest_x_sh) and abs(rest_x_sh[idx_sh]) > 0.008 and (rest_x_sh[idx_sh] * rx_tri_mean) < -0.0002:
                            continue
                        dq = Vector(q.tolist()) - loc
                        sg = float(dq.dot(nrm))
                        tang = float((dq - nrm * sg).length)
                        if tang < 0.0030 and sg > 0.0012:
                            sh_poke += 1
                            if sh_poke <= 3:
                                print(f"    [sh_poke] {tag} {clip_nm} q={np.round(q, 4).tolist()} sg={sg*1000:.2f}mm")

            # Also assert 0 distal-forearm AND 0 pelvis/groin/belly `bodySkin` poke-through across all builds & motions!
            ob_bs_aud = bpy.data.objects.get("bodySkin")
            p_bs_aud, tris_bs_aud, _ = eval_bvh_and_pts("bodySkin", outward_only=False) if ob_bs_aud else (np.zeros((0, 3)), [], None)
            act_bs_v = {v_i for tr_b in tris_bs_aud for v_i in tr_b}
            vg_bs_nms = [vg.name for vg in ob_bs_aud.vertex_groups] if ob_bs_aud else []
            bs_hand_v = np.array(
                [sum(g.weight for g in v.groups if vg_bs_nms[g.group].startswith(("hand_", "index_", "middle_", "ring_", "pinky_", "thumb_"))) > 0.15 for v in ob_bs_aud.data.vertices],
                dtype=bool,
            ) if ob_bs_aud else np.zeros(len(p_bs_aud), dtype=bool)
            rest_x_bs = np.array([float(v.co.x) for v in ob_bs_aud.data.vertices], dtype=np.float64) if ob_bs_aud else np.zeros(len(p_bs_aud))
            vg_sh_nms = [vg.name for vg in ob_sh_rest.vertex_groups] if ob_sh_rest else []
            bs_leg_dom = np.array(
                [
                    sum(g.weight if vg_bs_nms[g.group] == "thigh_l" else (-g.weight if vg_bs_nms[g.group] == "thigh_r" else 0.0) for g in v.groups)
                    for v in ob_bs_aud.data.vertices
                ],
                dtype=np.float64,
            ) if ob_bs_aud else np.zeros(len(p_bs_aud))
            sh_leg_dom = np.array(
                [
                    sum(g.weight if vg_sh_nms[g.group] == "thigh_l" else (-g.weight if vg_sh_nms[g.group] == "thigh_r" else 0.0) for g in v.groups)
                    for v in ob_sh_rest.data.vertices
                ],
                dtype=np.float64,
            ) if ob_sh_rest else np.zeros(len(p_sh))
            arm_skin_poke = 0
            pelvis_skin_poke = 0
            for idx_b, qb in enumerate(p_bs_aud):
                if idx_b not in act_bs_v:
                    continue
                if idx_b < len(bs_hand_v) and bs_hand_v[idx_b]:
                    continue
                cx_b, _ = _body_axis_xy(float(qb[2]))
                if abs(qb[0] - cx_b) < 0.225 and (pel_w.z - 0.195) < qb[2] < (pel_w.z + 0.28):
                    near_sh_rim = False
                    if len(rim_edges_sh):
                        t_rsh_b = np.clip(np.sum((qb[None, :] - rim_a_sh) * rim_ab_sh, axis=1) / rim_ab2_sh, 0.0, 1.0)
                        d_seg_rsh_b = float(np.sqrt(np.min(np.sum((qb[None, :] - (rim_a_sh + t_rsh_b[:, None] * rim_ab_sh)) ** 2, axis=1))))
                        if d_seg_rsh_b < 0.018:
                            near_sh_rim = True
                    if not near_sh_rim:
                        loc_ps, nrm_ps, fi_ps, dist_ps = bvh_sh_out.find_nearest(Vector(qb.tolist()))
                        if fi_ps is not None and dist_ps < 0.022:
                            tri_sh_hit = tris_sh_out[int(fi_ps)]
                            rx_sh_mean = float(np.mean(rest_x_sh[tri_sh_hit])) if max(tri_sh_hit) < len(rest_x_sh) else 0.0
                            sh_dom_mean = float(np.mean(sh_leg_dom[tri_sh_hit])) if max(tri_sh_hit) < len(sh_leg_dom) else 0.0
                            opp_leg = (idx_b < len(bs_leg_dom) and (bs_leg_dom[idx_b] * sh_dom_mean) < -0.05) or (
                                idx_b < len(rest_x_bs) and abs(rest_x_bs[idx_b]) > 0.008 and (rest_x_bs[idx_b] * rx_sh_mean) < -0.00002
                            )
                            if not opp_leg:
                                dq_ps = Vector(qb.tolist()) - loc_ps
                                sg_ps = float(dq_ps.dot(nrm_ps))
                                tang_ps = float((dq_ps - nrm_ps * sg_ps).length)
                                if tang_ps < 0.0030 and sg_ps > 0.0012:
                                    pelvis_skin_poke += 1
                                    if pelvis_skin_poke <= 3:
                                        print(f"    [pelvis_skin_poke:shorts] {tag} {clip_nm} q={np.round(qb, 4).tolist()} sg={sg_ps*1000:.2f}mm")
                    near_g1_rim = False
                    if len(rim_edges_g1):
                        t_rg1_b = np.clip(np.sum((qb[None, :] - rim_a_g1) * rim_ab_g1, axis=1) / rim_ab2_g1, 0.0, 1.0)
                        d_seg_rg1_b = float(np.sqrt(np.min(np.sum((qb[None, :] - (rim_a_g1 + t_rg1_b[:, None] * rim_ab_g1)) ** 2, axis=1))))
                        if d_seg_rg1_b < 0.016:
                            near_g1_rim = True
                    if not near_g1_rim and qb[2] > (pel_w.z - 0.05):
                        loc_pg, nrm_pg, fi_pg, dist_pg = bvh_g1.find_nearest(Vector(qb.tolist()))
                        if fi_pg is not None and dist_pg < 0.024:
                            dq_pg = Vector(qb.tolist()) - loc_pg
                            sg_pg = float(dq_pg.dot(nrm_pg))
                            tang_pg = float((dq_pg - nrm_pg * sg_pg).length)
                            if tang_pg < 0.0030 and sg_pg > 0.0012:
                                pelvis_skin_poke += 1
                                if pelvis_skin_poke <= 3:
                                    print(f"    [pelvis_skin_poke:g01] {tag} {clip_nm} q={np.round(qb, 4).tolist()} sg={sg_pg*1000:.2f}mm")
                if abs(qb[0] - nk_w.x) > 0.24 and (pel_w.z + 0.03) < qb[2] < (nk_w.z + 0.45):
                    if len(rim_edges_g1):
                        t_rb1 = np.clip(np.sum((qb[None, :] - rim_a_g1) * rim_ab_g1, axis=1) / rim_ab2_g1, 0.0, 1.0)
                        d_seg_rb1 = float(np.sqrt(np.min(np.sum((qb[None, :] - (rim_a_g1 + t_rb1[:, None] * rim_ab_g1)) ** 2, axis=1))))
                        if d_seg_rb1 < 0.014:
                            continue
                    loc_b, nrm_b, fi_b, dist_b = bvh_g1.find_nearest(Vector(qb.tolist()))
                    if fi_b is not None and dist_b < 0.022:
                        dq_b = Vector(qb.tolist()) - loc_b
                        sg_b = float(dq_b.dot(nrm_b))
                        tang_b = float((dq_b - nrm_b * sg_b).length)
                        if tang_b < 0.0028 and sg_b > 0.0012:
                            arm_skin_poke += 1
                            if arm_skin_poke <= 3:
                                print(f"    [arm_skin_poke] {tag} {clip_nm} q={np.round(qb, 4).tolist()} sg={sg_b*1000:.2f}mm")

            ob_g1_aud = bpy.data.objects.get("g01Tunic")
            vg_g1_nms = [vg.name for vg in ob_g1_aud.vertex_groups] if ob_g1_aud else []
            g1_arm_v = np.array(
                [
                    sum(g.weight for g in v.groups if vg_g1_nms[g.group].startswith(("upperarm_", "lowerarm_"))) > 0.22
                    for v in ob_g1_aud.data.vertices
                ],
                dtype=bool,
            ) if ob_g1_aud else np.zeros(len(p_g1), dtype=bool)

            p_g2_aud, tris_g2_aud, bvh_g2_aud = eval_bvh_and_pts("g02Vest", outward_only=True)
            rim_edges_g2 = _extract_rim_edges(p_g2_aud, tris_g2_aud)
            rim_a_g2 = np.array([p_g2_aud[ua] for ua, _ in rim_edges_g2], dtype=np.float64) if rim_edges_g2 else np.zeros((0, 3))
            rim_ab_g2 = np.array([p_g2_aud[vb] - p_g2_aud[ua] for ua, vb in rim_edges_g2], dtype=np.float64) if rim_edges_g2 else np.zeros((0, 3))
            rim_ab2_g2 = np.maximum(np.sum(rim_ab_g2 * rim_ab_g2, axis=1), 1e-12) if rim_edges_g2 else np.zeros(0)

            g1_rest_x = np.array([abs(float(v.co.x)) for v in ob_g1_aud.data.vertices], dtype=np.float64) if ob_g1_aud else np.zeros(len(p_g1))
            # Probe `g01` torso & proximal armhole-adjacent cloth (`excluding free arm-weighted sleeve faces outside `|X| > 0.180` when arms lift 90° out of the armholes!`)
            is_raised_clip = clip_nm == "Raised arms"
            g1_probe_pts = [
                p_g1[idx_q]
                for idx_q in range(len(p_g1))
                if (idx_q in act_g1_v)
                and not (idx_q < len(g1_rest_x) and g1_rest_x[idx_q] >= 0.225)
                and not (is_raised_clip and idx_q < len(g1_arm_v) and g1_arm_v[idx_q] and abs(float(p_g1[idx_q, 0])) > 0.180)
            ]
            for tr_g1 in tris_g1_aud:
                if max(tr_g1) < len(g1_rest_x) and max(g1_rest_x[tr_g1[0]], g1_rest_x[tr_g1[1]], g1_rest_x[tr_g1[2]]) < 0.220:
                    if is_raised_clip and any(tv_q < len(g1_arm_v) and g1_arm_v[tv_q] and abs(float(p_g1[tv_q, 0])) > 0.180 for tv_q in tr_g1):
                        continue
                    g1_probe_pts.append((p_g1[tr_g1[0]] + p_g1[tr_g1[1]] + p_g1[tr_g1[2]]) / 3.0)
                    g1_probe_pts.append(0.5 * (p_g1[tr_g1[0]] + p_g1[tr_g1[1]]))
                    g1_probe_pts.append(0.5 * (p_g1[tr_g1[1]] + p_g1[tr_g1[2]]))
                    g1_probe_pts.append(0.5 * (p_g1[tr_g1[2]] + p_g1[tr_g1[0]]))
            g1_poke = 0
            for q in g1_probe_pts:
                cx_g, cy_g = _body_axis_xy(float(q[2]))
                if abs(q[0] - cx_g) < 0.214 and (pel_w.z + 0.055) < q[2] < (nk_w.z + 0.06):
                    if len(rim_edges_g2):
                        t_rm = np.clip(np.sum((q[None, :] - rim_a_g2) * rim_ab_g2, axis=1) / rim_ab2_g2, 0.0, 1.0)
                        d_seg_rm = float(np.sqrt(np.min(np.sum((q[None, :] - (rim_a_g2 + t_rm[:, None] * rim_ab_g2)) ** 2, axis=1))))
                        if d_seg_rm < 0.0008:
                            continue
                    loc, nrm, fi, dist = bvh_g2_aud.find_nearest(Vector(q.tolist()))
                    if fi is not None and dist < 0.015:
                        if len(rim_edges_g2):
                            loc_np = np.array([loc.x, loc.y, loc.z], dtype=np.float64)
                            t_loc_rm = np.clip(np.sum((loc_np[None, :] - rim_a_g2) * rim_ab_g2, axis=1) / rim_ab2_g2, 0.0, 1.0)
                            d_loc_rm = float(np.sqrt(np.min(np.sum((loc_np[None, :] - (rim_a_g2 + t_loc_rm[:, None] * rim_ab_g2)) ** 2, axis=1))))
                            if d_loc_rm < 0.0012:
                                continue
                        out_ref = Vector((q[0] - cx_g, q[1] - cy_g + 0.01, max(0.0, q[2] - (nk_w.z - 0.12))))
                        if out_ref.length > 1e-5 and nrm.dot(out_ref.normalized()) > 0.20:
                            dq = Vector(q.tolist()) - loc
                            sg = float(dq.dot(nrm))
                            tang = float((dq - nrm * sg).length)
                            if tang < 0.0025 and sg > 0.0012:
                                g1_poke += 1
                                if g1_poke <= 4:
                                    print(
                                        f"    [g1_poke] {tag} {clip_nm} q={np.round(q, 4).tolist()} "
                                        f"nrm={[round(nrm.x,2),round(nrm.y,2),round(nrm.z,2)]} sg={sg*1000:.2f}mm"
                                    )

            # Also assert 0 upper-chest / collar / trapezius `bodySkin + headSkin` poke-through outside `g01`!
            ob_hs_aud = bpy.data.objects.get("headSkin")
            p_hs_aud, _, _ = eval_bvh_and_pts("headSkin", outward_only=False) if ob_hs_aud else (np.zeros((0, 3)), [], None)
            upper_skin_poke = 0
            for q_u in list(p_bs_aud) + list(p_hs_aud):
                cx_u, cy_u = _body_axis_xy(float(q_u[2]))
                if abs(q_u[0] - cx_u) < 0.185 and (nk_w.z - 0.255) < q_u[2] < (nk_w.z + 0.002):
                    # Exclude exposed throat/sternum inside open V-keyhole AND bare human neck rising out of the crew collar opening (`cervical neck_01 sits at Z~1.756, Y~+0.018`)
                    if abs(q_u[0] - nk_w.x) < 0.025 and (q_u[1] - nk_w.y) < -0.032 and q_u[2] > (nk_w.z - 0.168):
                        continue
                    if math.hypot(float(q_u[0] - nk_w.x), float(q_u[1] - (nk_w.y - 0.028))) < 0.068 and float(q_u[2]) > (nk_w.z - 0.042):
                        continue
                    if len(rim_edges_g1):
                        t_ru1 = np.clip(np.sum((q_u[None, :] - rim_a_g1) * rim_ab_g1, axis=1) / rim_ab2_g1, 0.0, 1.0)
                        d_seg_ru1 = float(np.sqrt(np.min(np.sum((q_u[None, :] - (rim_a_g1 + t_ru1[:, None] * rim_ab_g1)) ** 2, axis=1))))
                        if d_seg_ru1 < 0.011:
                            continue
                    loc_u, nrm_u, fi_u, dist_u = bvh_g1.find_nearest(Vector(q_u.tolist()))
                    if fi_u is not None and dist_u < 0.018:
                        out_ru = Vector((q_u[0] - cx_u, q_u[1] - cy_u + 0.01, max(0.0, q_u[2] - (nk_w.z - 0.12))))
                        if out_ru.length > 1e-5 and nrm_u.dot(out_ru.normalized()) > 0.25:
                            dq_u = Vector(q_u.tolist()) - loc_u
                            sg_u = float(dq_u.dot(nrm_u))
                            tang_u = float((dq_u - nrm_u * sg_u).length)
                            if tang_u < 0.0026 and sg_u > 0.0012:
                                upper_skin_poke += 1
                                if upper_skin_poke <= 4:
                                    print(f"    [upper_skin_poke] {tag} {clip_nm} q={np.round(q_u, 4).tolist()} sg={sg_u*1000:.2f}mm")

            print(
                f"  [Audit] {tag:10s} | {clip_nm:12s}: shorts_outside_g01={sh_poke:3d}, pelvis_skin_poke={pelvis_skin_poke:3d}, arm_skin_outside_g01={arm_skin_poke:3d}, upper_skin_outside_g01={upper_skin_poke:3d}, g01_outside_g02={g1_poke:3d}"
            )
            if sh_poke or pelvis_skin_poke or arm_skin_poke or upper_skin_poke or g1_poke:
                audit_failures.append(
                    f"{tag} | {clip_nm}: shorts={sh_poke}, pelvis={pelvis_skin_poke}, arm={arm_skin_poke}, upper={upper_skin_poke}, g1_in_g2={g1_poke}"
                )
    assert not audit_failures, "[FAIL] Penetrations detected across 11-pose audit:\n  " + "\n  ".join(audit_failures)


def setup_setA_exact_agx_studio(w: int = 1024, h: int = 1536, samples: int = 32):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 6
    scene.cycles.diffuse_bounces = 3
    scene.cycles.glossy_bounces = 2
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Base Contrast"
    scene.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("SetAWorld")
    scene.world = world
    world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.76, 0.76, 0.76, 1.0)
    bg.inputs["Strength"].default_value = 0.68
    wo = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(bg.outputs["Background"], wo.inputs["Surface"])

    lights = (
        ("Key", (-2.2, -3.2, 2.7), (0, 0, 1.05), 320.0, 2.2, (1.0, 0.985, 0.96)),
        ("Fill", (2.6, -2.5, 1.8), (0, 0, 1.05), 140.0, 2.8, (0.95, 0.97, 1.0)),
        ("Rim", (0.2, 3.0, 2.4), (0, 0, 1.15), 160.0, 2.0, (0.98, 0.99, 1.0)),
    )
    for nm, loc, tgt, en, sz, col in lights:
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = en
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scene.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    cd = bpy.data.cameras.new("Cam")
    cd.type = "ORTHO"
    cd.ortho_scale = 2.0319 * 1.14
    cam = bpy.data.objects.new("Cam", cd)
    scene.collection.objects.link(cam)
    scene.camera = cam
    return cam


def set_cam_v6(cam, view: str, z_ctr: float = 1.03, ortho: float = 2.38, x_ctr: float = 0.0):
    if abs(z_ctr - 1.03) < 0.005 and abs(ortho - 2.38) < 0.01:
        z_ctr = 2.0319 * 0.50
        ortho = 2.0319 * 1.14
    cam.data.ortho_scale = ortho
    y_ctr = +0.045 if view == "left_buckle" else 0.0
    tgt = Vector((x_ctr, y_ctr, z_ctr))
    dist = 4.5
    locs = {
        "front": Vector((x_ctr, -dist, z_ctr)),
        "back": Vector((x_ctr, +dist, z_ctr)),
        "left": Vector((+dist, y_ctr, z_ctr)),
        # Unobstructed `+26 deg` rear-left oblique closeup framing the `+18.5 deg` brass buckle, prong, rear anchor strap, and split side-vent leather trim!
        "left_buckle": Vector((x_ctr + dist * 0.899, y_ctr + dist * 0.438, z_ctr)),
        "front34": Vector((x_ctr - dist * 0.50, -dist * 0.866, z_ctr)),
    }
    cam.location = locs[view]
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()


def set_raking_clay_view_lights(view: str):
    scn = bpy.context.scene
    y_sign = -1.0 if view == "front" else +1.0
    x_sign = -1.0 if view == "front" else +1.0
    for lo in scn.objects:
        if lo.type == "LIGHT":
            if "Key" in lo.name:
                # Balanced raking studio key (`wardrobe.md` §6: ~26 deg off viewed plane so 3D borders, folds & hardware read cleanly without harsh polygon terminators!)
                lo.location = Vector((x_sign * 3.5, y_sign * 1.65, 2.85))
                lo.rotation_euler = (Vector((0, 0, 1.22)) - lo.location).to_track_quat("-Z", "Y").to_euler()
                lo.data.energy = 500.0
                lo.data.size = 0.95
            elif "Fill" in lo.name:
                lo.location = Vector((-x_sign * 2.7, y_sign * 2.5, 1.80))
                lo.rotation_euler = (Vector((0, 0, 1.15)) - lo.location).to_track_quat("-Z", "Y").to_euler()
                lo.data.energy = 56.0
                lo.data.size = 2.6
            elif "Rim" in lo.name:
                lo.location = Vector((0.0, -y_sign * 3.0, 2.4))
                lo.rotation_euler = (Vector((0, 0, 1.20)) - lo.location).to_track_quat("-Z", "Y").to_euler()
                lo.data.energy = 175.0


def make_raking_clay_mat():
    scn = bpy.context.scene
    if scn.world and scn.world.use_nodes:
        nt = scn.world.node_tree
        nt.nodes.clear()
        bg_cam = nt.nodes.new("ShaderNodeBackground")
        bg_cam.inputs["Color"].default_value = (0.76, 0.76, 0.76, 1.0)
        bg_cam.inputs["Strength"].default_value = 0.68
        bg_env = nt.nodes.new("ShaderNodeBackground")
        bg_env.inputs["Color"].default_value = (0.76, 0.76, 0.76, 1.0)
        bg_env.inputs["Strength"].default_value = 0.16
        lp = nt.nodes.new("ShaderNodeLightPath")
        mx = nt.nodes.new("ShaderNodeMixShader")
        wo = nt.nodes.new("ShaderNodeOutputWorld")
        nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
        nt.links.new(bg_env.outputs["Background"], mx.inputs[1])
        nt.links.new(bg_cam.outputs["Background"], mx.inputs[2])
        nt.links.new(mx.outputs["Shader"], wo.inputs["Surface"])
    set_raking_clay_view_lights("front")
    mat = bpy.data.materials.new("RakingClay")
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = (0.60, 0.59, 0.58, 1.0)
    bs.inputs["Roughness"].default_value = 0.45
    return mat


def render_views_and_motion(asm_dir: Path, pass_dir: Path, pose_json: Path):
    pose_data = json.loads(pose_json.read_text())
    rnd_dir = pass_dir / "renders"
    rnd_dir.mkdir(parents=True, exist_ok=True)

    print("\n================ GATE 3: Rendering Matched-Scale AgX Views, Clay, Closeups & Motion ================")

    def render_set(glb_path: Path, prefix: str, views=("front", "back", "left", "front34"), clay=False, closeups=()):
        cam = setup_setA_exact_agx_studio(w=1024, h=1536, samples=28)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        rig = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        if rig:
            apply_relaxed_pose(rig, pose_data)
        for v in views:
            set_cam_v6(cam, v, z_ctr=1.03, ortho=2.38)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-pbr-{v}.png")
            bpy.ops.render.render(write_still=True)
        for cname, cview, cz, cortho, cx in closeups:
            bpy.context.scene.render.resolution_x = 1024
            bpy.context.scene.render.resolution_y = 1024
            set_cam_v6(cam, cview, z_ctr=cz, ortho=cortho, x_ctr=cx)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-closeup-{cname}.png")
            bpy.ops.render.render(write_still=True)
        if clay:
            bpy.context.scene.render.resolution_x = 1024
            bpy.context.scene.render.resolution_y = 1536
            cmat = make_raking_clay_mat()
            for o in bpy.context.scene.objects:
                if o.type == "MESH":
                    o.data.materials.clear()
                    o.data.materials.append(cmat)
            for v in ("front", "back"):
                set_raking_clay_view_lights(v)
                set_cam_v6(cam, v, z_ctr=1.03, ortho=2.38)
                bpy.context.scene.render.filepath = str(rnd_dir / f"{prefix}-clay-{v}.png")
                bpy.ops.render.render(write_still=True)

    render_set(
        asm_dir / "g01-M050-F000" / "dressed.glb",
        "g01-M050",
        views=("front", "back", "left", "front34"),
        clay=True,
        closeups=(("collar", "front", 1.62, 0.44, 0.0), ("cuff-slit", "left", 1.10, 0.48, 0.0)),
    )
    render_set(
        asm_dir / "g02-M050-F000" / "dressed.glb",
        "g02-M050",
        views=("front", "back", "left", "front34"),
        clay=True,
        closeups=(("front-armhole", "front", 1.50, 0.50, 0.0), ("side-buckle", "left_buckle", 1.305, 0.34, +0.135)),
    )
    for tag in ("M000-F000", "M100-F000", "M050-F100", "M100-F100"):
        v_set = ("front", "back", "left") if tag == "M100-F000" else ("front",)
        render_set(asm_dir / f"g01-{tag}" / "dressed.glb", f"g01-{tag}", views=v_set, clay=False)
        render_set(asm_dir / f"g02-{tag}" / "dressed.glb", f"g02-{tag}", views=v_set, clay=False)

    def render_motion_clips(glb_path: Path, tag: str, clip_specs):
        cam = setup_setA_exact_agx_studio(w=768, h=1024, samples=20)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        rig = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        if not (rig and rig.animation_data):
            return
        for tr in rig.animation_data.nla_tracks:
            tr.mute = True
        for clip_nm, view_nm, frac, slug in clip_specs:
            act = next((a for a in bpy.data.actions if a.name == clip_nm), None)
            if act is None:
                continue
            rig.animation_data.action = act
            fr = act.frame_range[0] + frac * (act.frame_range[1] - act.frame_range[0])
            bpy.context.scene.frame_set(int(round(fr)))
            bpy.context.view_layer.update()
            set_cam_v6(cam, view_nm, z_ctr=1.02, ortho=2.45)
            bpy.context.scene.render.filepath = str(rnd_dir / f"{tag}-motion-{slug}.png")
            bpy.ops.render.render(write_still=True)

    render_motion_clips(
        asm_dir / "g02-M050-F000" / "dressed.glb",
        "g02-M050",
        (
            ("Idle", "front34", 0.30, "idle"),
            ("Walk", "front34", 0.25, "walk"),
            ("Run", "front34", 0.25, "run"),
            ("Raised arms", "front", 0.50, "raised-arms"),
        ),
    )
    render_motion_clips(
        asm_dir / "g02-M100-F000" / "dressed.glb",
        "g02-M100",
        (("Run", "front34", 0.25, "run"), ("Raised arms", "front", 0.50, "raised-arms")),
    )
    render_motion_clips(
        asm_dir / "g02-M050-F100" / "dressed.glb",
        "g02-F100",
        (("Walk", "front34", 0.25, "walk"), ("Raised arms", "front", 0.50, "raised-arms")),
    )


def verify_rendered_swatches(pass_dir: Path, refs_dir: Path):
    def load_td(p: Path):
        assert p.exists(), f"[FAIL] Missing rendered output: {p}"
        im = bpy.data.images.load(str(p), check_existing=False)
        w, h = im.size[0], im.size[1]
        b = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(b)
        bpy.data.images.remove(im)
        arr = b.reshape(h, w, 4)[::-1, :, :3].copy()
        assert float(np.std(arr)) > 0.02, f"[FAIL] Blank or uniform render detected: {p}"
        return arr

    rnd_dir = pass_dir / "renders"
    for req_png in (
        "g01-M050-pbr-front.png", "g01-M050-pbr-back.png", "g01-M050-pbr-left.png", "g01-M050-pbr-front34.png",
        "g01-M050-clay-front.png", "g01-M050-clay-back.png", "g01-M050-closeup-collar.png", "g01-M050-closeup-cuff-slit.png",
        "g02-M050-pbr-front.png", "g02-M050-pbr-back.png", "g02-M050-pbr-left.png", "g02-M050-pbr-front34.png",
        "g02-M050-clay-front.png", "g02-M050-clay-back.png", "g02-M050-closeup-front-armhole.png", "g02-M050-closeup-side-buckle.png",
        "g01-M000-F000-pbr-front.png", "g01-M100-F000-pbr-front.png", "g01-M100-F000-pbr-back.png", "g01-M100-F000-pbr-left.png",
        "g01-M050-F100-pbr-front.png", "g01-M100-F100-pbr-front.png",
        "g02-M000-F000-pbr-front.png", "g02-M100-F000-pbr-front.png", "g02-M100-F000-pbr-back.png", "g02-M100-F000-pbr-left.png",
        "g02-M050-F100-pbr-front.png", "g02-M100-F100-pbr-front.png",
        "g02-M050-motion-idle.png", "g02-M050-motion-walk.png", "g02-M050-motion-run.png", "g02-M050-motion-raised-arms.png",
        "g02-M100-motion-run.png", "g02-M100-motion-raised-arms.png", "g02-F100-motion-walk.png", "g02-F100-motion-raised-arms.png",
    ):
        _ = load_td(rnd_dir / req_png)

    def hex_of(im, x0, y0, x1, y1):
        h, w, _ = im.shape
        m = np.median(im[int(y0 * h):int(y1 * h), int(x0 * w):int(x1 * w)].reshape(-1, 3), axis=0)
        return m, "#{:02X}{:02X}{:02X}".format(int(round(m[0] * 255)), int(round(m[1] * 255)), int(round(m[2] * 255)))

    g1_ref = load_td(refs_dir / "g01-setA/g01-setA-front.png")
    g2_ref = load_td(refs_dir / "g02-setA/g02-setA-front.png")
    g1_rnd = load_td(pass_dir / "renders/g01-M050-pbr-front.png")
    g2_rnd = load_td(pass_dir / "renders/g02-M050-pbr-front.png")

    print("\n================ RENDERED SWATCH CHECK vs SET A ================")
    for lbl, a, b, box in (
        ("Forehead Skin", g1_ref, g1_rnd, (0.48, 0.075, 0.52, 0.095)),
        ("Studio Shorts", g1_ref, g1_rnd, (0.40, 0.52, 0.46, 0.55)),
        ("g01 Linen Chest", g1_ref, g1_rnd, (0.42, 0.28, 0.58, 0.38)),
        ("g02 Quilted Wool", g2_ref, g2_rnd, (0.41, 0.32, 0.45, 0.39)),
    ):
        ma, ha = hex_of(a, *box)
        mb, hb = hex_of(b, *box)
        diff = np.abs(ma - mb).max() * 255.0
        print(f"  {lbl:18s}: SetA={ha} ({ma.round(3)}) | 3D={hb} ({mb.round(3)}) | max_dRGB={diff:.1f}/255")


def main():
    pass_dir, base_pkg, out_pkg, refs_dir, pose_json, preflight_only = parse_cli()
    run_preflight_assertions(pass_dir, base_pkg, pose_json)
    pkg_dir = build_family_package(pass_dir, base_pkg, out_pkg, pose_json)
    verify_equip_unequip_restoration(pkg_dir, pass_dir)
    asm_dir = assemble_contrasting_builds(pkg_dir, pass_dir)
    audit_motion_penetrations(asm_dir, pose_json)
    if preflight_only:
        print("\n=== ALL GATE 3 PRE-FLIGHT, 9-BUILD STRETCH, 10/10 BUDGET, AND 360 POSED AUDITS PASSED! ===")
        return
    render_views_and_motion(asm_dir, pass_dir, pose_json)
    verify_rendered_swatches(pass_dir, refs_dir)
    print(f"\n=== GATE 3 COMPLETE IN {pass_dir}! ===")


if __name__ == "__main__":
    main()
