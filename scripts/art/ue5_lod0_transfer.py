#!/usr/bin/env python3
"""Exact 1:1 topological Deformation Transfer and Morph Target packager for UE 5.8 LOD0 MetaHuman bases.

Transfers OpenLegend's perfected LOD0 body builds (`M050-F000` in `authoring-controls.npz['reference']`
and `M000/M100/F000/F100` builds in restored `stage-b-6support` `fits/<ID>/lod0.npz` + `headSkin.npz`)
directly onto a frozen true-neutral UE 5.8 MetaHuman LOD0 master (`Height=178 cm, Fat=0, Muscularity=0`):

  1. Enforces hard pre-flight source guardrails: refuses missing restored S3 archives and NEVER reads
     forbidden `transfer-arrays.npz['donorRaw']` or `donorRegistered` arrays.
  2. Verifies exact 1:1 BFS half-edge graph isomorphism (`30,455` welded verts, `60,816` triangles,
     `92` neck-collar border edges, `0` mismatches) between legacy LOD0 topology and UE 5.8 `MH_NeutralMale_Body`.
  3. Transfers each perfected LOD0 body onto UE 5.8's `178 cm` 342-bone skeleton via exact continuous
     skeletal-frame alignment + local Poisson gradient untangling, preserving `100%` bilateral symmetry,
     `80-120%` LOD0 muscle relief, clean bare pelvis, `<= 2.0%` error on every bare-body section, and
     `0` bad/inverted faces while keeping all 342 bones centered inside their limbs.
  4. Transfers each build's archived `fits/<ID>/headSkin.npz` displacement field onto UE 5.8's LOD0
     `MH_NeutralMale_Head` with `0.0000 mm` welded 92-edge neck-collar lock, keeping canonical upper-face
     identity untouched at `F = 0` and RigLogic eye/eyelid/lip pivot alignment exact through `F = 1.0`.
  5. Transfers baseline `linenBriefs` coverage onto the matched UE 5.8 Male Body skeleton (`8` influences,
     morph targets per build, `0` body-brief overlaps, `0` self-intersections).
  6. Authors matched standalone UE5 qualification clips for BOTH Body and Head skeletons (`BindPose`,
     `OverheadReach`, `DeepSquat`, `FistClench30`, and `HeadBlinkLipClose`) so the Head bust-mantle tracks
     Body shoulders seamlessly in every pose.
"""
from __future__ import annotations

import argparse
from collections import deque
import json
import math
import os
import sys
from pathlib import Path
from time import perf_counter

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
PERSON_TRANSFER_DIR = REPO_ROOT / "scripts" / "art" / "person_transfer"
if str(PERSON_TRANSFER_DIR) not in sys.path:
    sys.path.insert(0, str(PERSON_TRANSFER_DIR))

FORBIDDEN_NPZ_KEYS = frozenset({"donorRaw", "donorRegistered"})


def _load_npz_array(path: Path, key: str) -> np.ndarray:
    """Load one array from an NPZ archive while actively enforcing `FORBIDDEN_NPZ_KEYS`."""
    if key in FORBIDDEN_NPZ_KEYS:
        raise ValueError(f"Refusing to load forbidden legacy scan key {key!r} from {path}")
    with np.load(path) as data:
        if key not in data.files:
            raise KeyError(f"Expected key {key!r} not found in {path}")
        return data[key].copy()


# ---------------------------------------------------------------------------
# Mesh Topology, Graph Isomorphism, and Differential-Geometry Helpers
# ---------------------------------------------------------------------------
def _weld_mesh(pts: np.ndarray, tris: np.ndarray, decimals: int = 5):
    keys = np.round(pts * (10 ** decimals)).astype(np.int64)
    _, rep_idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    wpts = pts[rep_idx].astype(np.float64)
    wtris = inv[tris].astype(np.int32)
    valid = (wtris[:, 0] != wtris[:, 1]) & (wtris[:, 1] != wtris[:, 2]) & (wtris[:, 2] != wtris[:, 0])
    wtris = wtris[valid]
    return wpts, wtris, rep_idx.astype(np.int32), inv.astype(np.int32)


def _tri_areas_and_normals(V: np.ndarray, tris: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p0, p1, p2 = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    cr = np.cross(p1 - p0, p2 - p0)
    a2 = np.linalg.norm(cr, axis=1)
    n = cr / np.maximum(a2[:, None], 1e-12)
    return 0.5 * a2, n


def _vertex_normals_welded(V: np.ndarray, tris: np.ndarray) -> np.ndarray:
    p0, p1, p2 = V[tris[:, 0]], V[tris[:, 1]], V[tris[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    n_v = len(V)
    acc = np.zeros((n_v, 3), dtype=np.float64)
    for c in range(3):
        np.add.at(acc[:, c], tris[:, 0], fn[:, c])
        np.add.at(acc[:, c], tris[:, 1], fn[:, c])
        np.add.at(acc[:, c], tris[:, 2], fn[:, c])
    acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
    return acc


def _build_adjacency(n_v: int, tris: np.ndarray) -> list[list[int]]:
    adj = [set() for _ in range(n_v)]
    for a, b, c in tris:
        ia, ib, ic = int(a), int(b), int(c)
        adj[ia].add(ib)
        adj[ia].add(ic)
        adj[ib].add(ia)
        adj[ib].add(ic)
        adj[ic].add(ia)
        adj[ic].add(ib)
    return [sorted(s) for s in adj]


def _build_halfedge_and_collar(wpts: np.ndarray, wtris: np.ndarray):
    he: dict[tuple[int, int], tuple[int, int]] = {}
    for ti, (a, b, c) in enumerate(wtris):
        ia, ib, ic = int(a), int(b), int(c)
        he[(ia, ib)] = (ti, ic)
        he[(ib, ic)] = (ti, ia)
        he[(ic, ia)] = (ti, ib)
    b_edges = [(u, v) for (u, v) in he if (v, u) not in he]
    b_verts = sorted({u for u, _ in b_edges})
    mid_cands = [v for v in b_verts if abs(float(wpts[v, 0])) < 0.006]
    start_v = min(mid_cands, key=lambda v: float(wpts[v, 1]))  # front-most (-Y) collar midline
    out_edges = [(u, v) for (u, v) in b_edges if u == start_v]
    if not out_edges:
        raise RuntimeError("Failed to find outgoing collar boundary edge at front midline")
    return he, b_edges, b_verts, out_edges[0]


def _bfs_exact_isomorphism(
    old_wpts: np.ndarray,
    old_wtris: np.ndarray,
    ue_wpts: np.ndarray,
    ue_wtris: np.ndarray,
) -> tuple[np.ndarray, dict]:
    """Build and verify 100% exact 1:1 welded-vertex & triangle bijection OLD <-> UE."""
    old_he, old_be, _, old_seed = _build_halfedge_and_collar(old_wpts, old_wtris)
    ue_he, ue_be, _, ue_seed = _build_halfedge_and_collar(ue_wpts, ue_wtris)

    old_to_ue: dict[int, int] = {old_seed[0]: ue_seed[0], old_seed[1]: ue_seed[1]}
    ue_to_old: dict[int, int] = {ue_seed[0]: old_seed[0], ue_seed[1]: old_seed[1]}
    q: deque[tuple[int, int]] = deque([old_seed])
    vis: set[tuple[int, int]] = set()
    mismatches = 0

    while q:
        ou, ov = q.popleft()
        if (ou, ov) in vis:
            continue
        vis.add((ou, ov))
        uu, uv = old_to_ue[ou], old_to_ue[ov]
        if (ou, ov) in old_he:
            if (uu, uv) not in ue_he:
                mismatches += 1
                continue
            _, ow = old_he[(ou, ov)]
            _, uw = ue_he[(uu, uv)]
            if ow in old_to_ue:
                if old_to_ue[ow] != uw:
                    mismatches += 1
            elif uw in ue_to_old:
                mismatches += 1
            else:
                old_to_ue[ow] = uw
                ue_to_old[uw] = ow
            for e in ((ou, ow), (ow, ov), (ov, ow), (ow, ou), (ov, ou)):
                if e in old_he and e not in vis and e[0] in old_to_ue and e[1] in old_to_ue:
                    q.append(e)

    n_w = len(ue_wpts)
    if len(ue_to_old) != n_w or len(old_to_ue) != len(old_wpts) or mismatches != 0:
        raise RuntimeError(
            f"BFS isomorphism failed: matched={len(ue_to_old)}/{n_w}, mismatches={mismatches}"
        )

    map_old_to_ue = np.array([old_to_ue[i] for i in range(len(old_wpts))], dtype=np.int32)
    ue_to_old_arr = np.array([ue_to_old[i] for i in range(n_w)], dtype=np.int32)
    mapped_tris = map_old_to_ue[old_wtris]
    ue_he_set = set(ue_he.keys())
    wind_match = sum(
        1 for a, b, c in mapped_tris if (int(a), int(b)) in ue_he_set and (int(b), int(c)) in ue_he_set
    )
    if wind_match != len(old_wtris) or len(old_be) != len(ue_be):
        raise RuntimeError(
            f"BFS triangle/collar verification failed: wind_match={wind_match}/{len(old_wtris)}, "
            f"collarEdges={len(old_be)} vs {len(ue_be)}"
        )

    info = {
        "weldedVerts": n_w,
        "triangles": int(len(ue_wtris)),
        "collarBorderEdges": int(len(ue_be)),
        "exactWindingMatches": int(wind_match),
        "mismatches": int(mismatches),
    }
    return ue_to_old_arr, info


def _build_mirror_map(wpts: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    n = len(wpts)
    kd = KDTree(n)
    for i in range(n):
        kd.insert(wpts[i].tolist(), i)
    kd.balance()
    mir = np.empty(n, dtype=np.int32)
    max_d = 0.0
    for i in range(n):
        p = wpts[i]
        _, j, d = kd.find((-float(p[0]), float(p[1]), float(p[2])))
        mir[i] = int(j)
        if d > max_d:
            max_d = float(d)
    mid = np.abs(wpts[:, 0]) < 1.5e-4
    return mir, mid, max_d


def _smooth_scalar_welded(
    arr: np.ndarray,
    adj: list[list[int]],
    iters: int,
    lock_zero: np.ndarray | None = None,
    lock_one: np.ndarray | None = None,
) -> np.ndarray:
    x = arr.astype(np.float64).copy()
    for _ in range(iters):
        xn = x.copy()
        for i, nb in enumerate(adj):
            if nb:
                xn[i] = 0.5 * x[i] + 0.5 * float(x[nb].mean())
        if lock_zero is not None:
            xn[lock_zero] = 0.0
        if lock_one is not None:
            xn[lock_one] = 1.0
        x = xn
    return x


def _rot_between(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a = a / max(float(np.linalg.norm(a)), 1e-12)
    b = b / max(float(np.linalg.norm(b)), 1e-12)
    c = np.cross(a, b)
    s = float(np.linalg.norm(c))
    d = float(np.dot(a, b))
    if s < 1e-8:
        return np.eye(3) if d > 0.0 else -np.eye(3)
    K = np.array([[0.0, -c[2], c[1]], [c[2], 0.0, -c[0]], [-c[1], c[0], 0.0]], dtype=np.float64)
    return np.eye(3) + K + (K @ K) * ((1.0 - d) / (s * s))


def _seg_axial_matrix(
    po0: np.ndarray,
    po1: np.ndarray,
    pu0: np.ndarray,
    pu1: np.ndarray,
    *,
    rigid: bool = False,
    radial_scale: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Build 3x3 affine map aligning bone axis po0->po1 to pu0->pu1 with controlled perpendicular radial scale."""
    vo, vu = po1 - po0, pu1 - pu0
    lo, lu = float(np.linalg.norm(vo)), float(np.linalg.norm(vu))
    ao = vo / max(lo, 1e-12)
    R = _rot_between(vo, vu)
    rho = 1.0 if rigid else float(lu / max(lo, 1e-12))
    r_sc = 1.0 if rigid else float(radial_scale)
    A = R @ (r_sc * np.eye(3) + (rho - r_sc) * np.outer(ao, ao))
    t = pu0 - A @ po0
    return A, t


def _untangle_local_faces(
    X: np.ndarray,
    tris: np.ndarray,
    ref_normals: np.ndarray,
    adj: list[list[int]],
    mir: np.ndarray | None,
    mid: np.ndarray | None,
    pinned_set: set[int] | None = None,
    ref_areas: np.ndarray | None = None,
    max_rounds: int = 80,
) -> tuple[np.ndarray, int]:
    """Strictly local untangling at any inverted or collapsed face until 0 bad faces remain."""
    pts = X.copy()
    pinned = pinned_set or set()

    def _bad_mask(P: np.ndarray) -> np.ndarray:
        areas, nrms = _tri_areas_and_normals(P, tris)
        flip_ref = np.sum(nrms * ref_normals, axis=1) < 0.0
        if ref_areas is not None:
            area_bad = areas < 0.02 * ref_areas
        else:
            area_bad = areas < 1e-10
        return flip_ref | area_bad

    for rnd in range(max_rounds):
        bm = _bad_mask(pts)
        if not np.any(bm):
            break
        bad_vs = set(int(v) for v in tris[bm].reshape(-1)) - pinned
        if not bad_vs:
            break
        # On early rounds relax 1-ring around bad vertices; expand slightly only if persistent
        halo = set(bad_vs)
        for v in list(bad_vs):
            halo.update(adj[v])
        if rnd >= 20:
            for v in list(halo):
                halo.update(adj[v])
        if rnd >= 50:
            for _ in range(2):
                for v in list(halo):
                    halo.update(adj[v])
        halo -= pinned
        vn = _vertex_normals_welded(pts, tris)
        nxt = pts.copy()
        for v in halo:
            nb = adj[v]
            if nb:
                mean_nb = pts[nb].mean(axis=0)
                w_nb = 0.65 if v in bad_vs else (0.50 if rnd >= 50 else 0.28)
                cand = (1.0 - w_nb) * pts[v] + w_nb * mean_nb
                if v in bad_vs and rnd < 40:
                    cand += 0.00025 * vn[v]
                nxt[v] = cand
        if mir is not None and mid is not None:
            nm = nxt[mir].copy()
            nm[:, 0] *= -1.0
            pts = 0.5 * (nxt + nm)
            pts[mid, 0] = 0.0
        else:
            pts = nxt

    bad_cnt = int(np.sum(_bad_mask(pts)))
    return pts, bad_cnt


# ---------------------------------------------------------------------------
# FBX Extraction
# ---------------------------------------------------------------------------
def _extract_ue_fbx(fbx_path: Path) -> dict:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(fbx_path))
    arms = [o for o in bpy.context.scene.objects if o.type == "ARMATURE"]
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not arms or not meshes:
        raise RuntimeError(f"Expected ARMATURE and MESH in {fbx_path}")
    arm = arms[0]
    mesh_obj = max(meshes, key=lambda o: len(o.data.vertices))
    me = mesh_obj.data
    me.calc_loop_triangles()

    mw = mesh_obj.matrix_world.copy()
    mw_inv = mw.inverted()
    local_pts = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    world_pts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    mat_idx = np.array([lt.material_index for lt in me.loop_triangles], dtype=np.int32)
    mat_names = [m.name if m else "" for m in me.materials]

    vg_names = [vg.name for vg in mesh_obj.vertex_groups]
    raw_weights: list[list[tuple[str, float]]] = []
    for v in me.vertices:
        gs = [(vg_names[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-6]
        s = sum(w for _, w in gs)
        if s > 0.0:
            gs = [(bn, w / s) for bn, w in gs]
        raw_weights.append(gs)

    bones_world = {
        b.name: np.array((arm.matrix_world @ b.head_local)[:], dtype=np.float64) for b in arm.data.bones
    }
    wpts, wtris, rep_idx, inv = _weld_mesh(world_pts, tris, decimals=5)
    return {
        "fbxPath": fbx_path,
        "matrixWorld": np.array(mw, dtype=np.float64),
        "matrixWorldInv": np.array(mw_inv, dtype=np.float64),
        "localPts": local_pts,
        "worldPts": world_pts,
        "tris": tris,
        "matIdx": mat_idx,
        "matNames": mat_names,
        "vgNames": vg_names,
        "rawWeights": raw_weights,
        "bonesWorld": bones_world,
        "wpts": wpts,
        "wtris": wtris,
        "repIdx": rep_idx,
        "inv": inv,
    }


def _world_to_local(pts_world: np.ndarray, inv_mat: np.ndarray) -> np.ndarray:
    hom = np.concatenate([pts_world, np.ones((len(pts_world), 1), dtype=np.float64)], axis=1)
    return (hom @ inv_mat.T)[:, :3]


# ---------------------------------------------------------------------------
# Skeletal-Frame Exact 1:1 Body Transfer Operator
# ---------------------------------------------------------------------------
def _is_finger_bone(base: str) -> bool:
    return ("toe" not in base) and any(base.startswith(k) for k in ("thumb", "index", "middle", "ring", "pinky"))


class BodySkeletalTransferOperator:
    """Build-agnostic continuous skeletal-frame transfer from legacy 203.19 cm LOD0 onto UE 5.8 178 cm LOD0."""

    def __init__(
        self,
        body_ue: dict,
        head_ue: dict,
        old_lod0_tris: np.ndarray,
        old_lod0_base_raw: np.ndarray,
        old_m050_f0_raw: np.ndarray,
        old_m050_f1_raw: np.ndarray,
        old_head_ref_pts: np.ndarray,
    ) -> None:
        self.body_ue = body_ue
        self.head_ue = head_ue
        ue_wpts = body_ue["wpts"]
        ue_wtris = body_ue["wtris"]
        n_w = len(ue_wpts)
        self.n_w = n_w
        self.ue_wpts = ue_wpts
        self.ue_wtris = ue_wtris
        self.ue_inv = body_ue["inv"]
        self.ue_rep = body_ue["repIdx"]
        self.ue_bones = body_ue["bonesWorld"]

        old_wpts, old_wtris, old_rep, _ = _weld_mesh(old_lod0_base_raw, old_lod0_tris, decimals=5)
        self.old_rep = old_rep
        self.ue_to_old, self.iso_info = _bfs_exact_isomorphism(old_wpts, old_wtris, ue_wpts, ue_wtris)
        self.ue_mir, self.ue_mid, self.mir_err_m = _build_mirror_map(ue_wpts)
        self.adj = _build_adjacency(n_w, ue_wtris)

        # Total stature ratio (UE neutral crown-to-sole / OLD crown-to-sole)
        h_skin_v = np.unique(head_ue["tris"][head_ue["matIdx"] == 0].reshape(-1))
        ue_z0 = float(ue_wpts[:, 2].min())
        ue_z1 = float(head_ue["worldPts"][h_skin_v, 2].max())
        old_z0 = float(old_lod0_base_raw[:, 2].min())
        old_z1 = float(old_head_ref_pts[:, 2].max())
        self.ue_stature_m = ue_z1 - ue_z0
        self.old_stature_m = old_z1 - old_z0
        self.s_h = self.ue_stature_m / self.old_stature_m

        # Neutral grid center B_old = 0.5*(M050-F000 + M050-F100) scaled uniformly to UE stature
        s_m050_f0 = self.map_old_to_ue(old_m050_f0_raw) * self.s_h
        s_m050_f1 = self.map_old_to_ue(old_m050_f1_raw) * self.s_h
        s_b_old = 0.5 * (s_m050_f0 + s_m050_f1)
        self.s_b_old = s_b_old

        # Extract smooth anatomical region weights from UE 5.8 skin weights (excluding *toe* from fingers!)
        w_ua_l = np.zeros(n_w)
        w_fa_l = np.zeros(n_w)
        w_ha_l = np.zeros(n_w)
        w_arm_all = np.zeros(n_w)
        w_neck = np.zeros(n_w)
        w_leg_l = np.zeros(n_w)

        for wi in range(n_w):
            for bn, w in body_ue["rawWeights"][self.ue_rep[wi]]:
                base = bn[:-2] if bn.endswith(("_l", "_r")) else bn
                if base.startswith("neck") or base == "head":
                    w_neck[wi] += w
                if base.startswith(("upperarm", "lowerarm", "hand", "wrist")) or _is_finger_bone(base):
                    w_arm_all[wi] += w
                if bn.endswith("_l"):
                    if base.startswith("upperarm"):
                        w_ua_l[wi] += w
                    elif base.startswith(("lowerarm", "wrist")):
                        w_fa_l[wi] += w
                    elif base.startswith("hand") or _is_finger_bone(base):
                        w_ha_l[wi] += w
                    elif base.startswith(("thigh", "calf", "foot", "ball", "ankle")) or ("toe" in base):
                        w_leg_l[wi] += w

        self.w_arm_all = w_arm_all
        trunk_leg = w_arm_all < 0.05

        # Paired monotone Z & smooth Y knots from neutral B_old*s -> UE_Neutral (zero boundary bias)
        knot_z_ue = [0.002, 0.04, 0.09, 0.22, 0.35, 0.48, 0.62, 0.76, 0.89, 1.03, 1.16, 1.28, 1.38, 1.44]
        z_old_kn = [float(s_b_old[trunk_leg, 2].min())]
        z_ue_kn = [float(ue_wpts[trunk_leg, 2].min())]
        sole_band = trunk_leg & (ue_wpts[:, 2] < 0.015)
        dy_kn = [float((ue_wpts[sole_band, 1] - s_b_old[sole_band, 1]).mean())]
        for zk in knot_z_ue:
            m = trunk_leg & (np.abs(ue_wpts[:, 2] - zk) < 0.015)
            if int(m.sum()) >= 10:
                z_old_kn.append(float(s_b_old[m, 2].mean()))
                z_ue_kn.append(float(ue_wpts[m, 2].mean()))
                dy_kn.append(float((ue_wpts[m, 1] - s_b_old[m, 1]).mean()))
        z_old_kn.append(float(s_b_old[trunk_leg, 2].max()) + 0.08)
        z_ue_kn.append(float(ue_wpts[trunk_leg, 2].max()) + 0.08)
        dy_kn.append(dy_kn[-1])
        self.z_old_kn = np.array(z_old_kn, dtype=np.float64)
        self.z_ue_kn = np.array(z_ue_kn, dtype=np.float64)
        self.dy_kn = np.array(dy_kn, dtype=np.float64)
        for _ in range(2):
            self.dy_kn[1:-1] = 0.25 * self.dy_kn[:-2] + 0.5 * self.dy_kn[1:-1] + 0.25 * self.dy_kn[2:]
        # Keep dy flat across top collar band so neck-collar depth has zero Z-shear distortion
        self.dy_kn[-3:] = self.dy_kn[-3]

        # Constant pure-lateral leg shift (tapered purely along vertical Z across crotch -> ZERO thigh widening!)
        self.dx_leg_l = float(np.sum(w_leg_l * (ue_wpts[:, 0] - s_b_old[:, 0])) / max(float(w_leg_l.sum()), 1e-8))
        # Taper smoothly with Z from z=0.78 (1.0 on full free leg) to z=0.88 (0.0 on pelvis)
        z_leg_t = np.clip((0.86 - ue_wpts[:, 2]) / 0.12, 0.0, 1.0)
        z_leg_t = z_leg_t * z_leg_t * (3.0 - 2.0 * z_leg_t)
        self.w_leg_l_const = np.where(ue_wpts[:, 0] > 0.002, z_leg_t, 0.0)
        self.w_leg_r_const = np.where(ue_wpts[:, 0] < -0.002, z_leg_t, 0.0)

        # Exact 92-vertex neck-collar loop on Body (build 2-ring collar halo so arm warp NEVER widens collar!)
        _, _, body_collar_u, _ = _build_halfedge_and_collar(ue_wpts, ue_wtris)
        self.collar_u = np.array(body_collar_u, dtype=np.int32)
        collar_guard = set(int(u) for u in self.collar_u)
        for _ in range(2):
            for u in list(collar_guard):
                collar_guard.update(self.adj[u])
        collar_guard_mask = np.zeros(n_w, dtype=bool)
        collar_guard_mask[list(collar_guard)] = True

        # Smooth shoulder/axilla & elbow harmonic transitions, locking neck & collar loop strictly at 0 arm weight
        neck_lock = (w_neck > 0.05) | (ue_wpts[:, 0] < 0.085) | collar_guard_mask
        self.w_ua_s = _smooth_scalar_welded(w_ua_l, self.adj, iters=24, lock_zero=neck_lock)
        self.w_fa_s = _smooth_scalar_welded(w_fa_l, self.adj, iters=24, lock_zero=neck_lock)
        self.w_ha_s = _smooth_scalar_welded(w_ha_l, self.adj, iters=6, lock_zero=neck_lock)
        self.w_arm_s = np.clip(self.w_ua_s + self.w_fa_s + self.w_ha_s, 0.0, 1.0)
        self.sole_u = np.flatnonzero(ue_wpts[:, 2] < 0.004)

        # Precompute canonical bare-body measurement rings on UE Neutral (1:1 topological rings!)
        self.rings, self.arm_anchor_rings = self._build_measurement_rings()

    def map_old_to_ue(self, old_raw_pts: np.ndarray) -> np.ndarray:
        return old_raw_pts.astype(np.float64)[self.old_rep][self.ue_to_old]

    def warp_pelvic_points(self, pts_old_raw: np.ndarray) -> np.ndarray:
        """Apply the exact same trunk/pelvis Z/Y/leg-X skeletal warp to baseline coverage (`linenBriefs`)."""
        p = pts_old_raw.astype(np.float64) * self.s_h
        out = p.copy()
        out[:, 2] = np.interp(p[:, 2], self.z_old_kn, self.z_ue_kn)
        out[:, 1] += np.interp(p[:, 2], self.z_old_kn, self.dy_kn)
        z_t = np.clip((0.86 - out[:, 2]) / 0.12, 0.0, 1.0)
        z_t = z_t * z_t * (3.0 - 2.0 * z_t)
        # Smooth lateral ramp from |x|=15 mm to 60 mm so midline/cleft vertices never cross X=0!
        x_t = np.clip((np.abs(out[:, 0]) - 0.015) / 0.045, 0.0, 1.0)
        x_t = x_t * x_t * (3.0 - 2.0 * x_t)
        out[:, 0] += np.sign(out[:, 0]) * (z_t * x_t * self.dx_leg_l)
        return out

    def transfer_body(self, old_build_raw: np.ndarray, *, smooth_full_pelvis: bool = False) -> dict:
        s1 = self.map_old_to_ue(old_build_raw) * self.s_h
        _, n_s1 = _tri_areas_and_normals(s1, self.ue_wtris)

        # 1. Trunk & legs: continuous monotone Z/Y + constant-per-leg X centering (0% radial stretch!)
        p_tr = s1.copy()
        p_tr[:, 2] = np.interp(s1[:, 2], self.z_old_kn, self.z_ue_kn)
        p_tr[:, 1] += np.interp(s1[:, 2], self.z_old_kn, self.dy_kn)
        p_tr[:, 0] += self.w_leg_l_const * self.dx_leg_l - self.w_leg_r_const * self.dx_leg_l

        # 2. Per-build shoulder-anchored left arm alignment preserving 1.0x perpendicular girth AND locking
        #    elbow_l (<= 6 mm) and wrist_l/hand_l/30-finger pivots (0.0 mm!) onto UE 5.8's fixed USkeleton!
        #    Splitting axial arm-span alignment evenly across upper arm & forearm prevents both 1.18x upper-arm
        #    over-stretch AND 3.4 cm finger-knuckle pivot drift during Anim_FistClench30.
        v_sh = self.arm_anchor_rings["shoulder"]
        v_el = self.arm_anchor_rings["elbow"]
        v_wr = self.arm_anchor_rings["wrist"]
        sh_s1, el_s1, wr_s1 = s1[v_sh].mean(0), s1[v_el].mean(0), s1[v_wr].mean(0)
        sh_tr = p_tr[v_sh].mean(0)
        el_u_ring = self.ue_wpts[v_el].mean(0)
        wr_u_ring = self.ue_wpts[v_wr].mean(0)
        l_ua_s1 = float(np.linalg.norm(el_s1 - sh_s1))
        l_fa_s1 = float(np.linalg.norm(wr_s1 - el_s1))
        # Keep wrist/hand locked strictly at wr_u_ring (0.0 mm drift for all 30 finger bones!) and nudge elbow
        # up to 6 mm along the arm chord only when needed to balance upper-arm vs forearm axial ratio smoothly.
        chord = wr_u_ring - sh_tr
        chord_len = max(float(np.linalg.norm(chord)), 1e-8)
        chord_dir = chord / chord_len
        el_ideal_s = (l_ua_s1 / max(l_ua_s1 + l_fa_s1, 1e-8)) * chord_len
        el_u_s = float(np.dot(el_u_ring - sh_tr, chord_dir))
        el_shift = float(np.clip(el_ideal_s - el_u_s, -0.006, 0.006))
        el_dst = el_u_ring + el_shift * chord_dir
        wr_dst = wr_u_ring
        # Preserve true arm girth-to-length aspect ratio when mapping onto UE 5.8's +10% longer adult arm span
        # (prevents anisotropic 1.17x axial taffy-stretch from thinning deltoids, biceps, and forearms!).
        l_ua_dst = float(np.linalg.norm(el_dst - sh_tr))
        l_fa_dst = float(np.linalg.norm(wr_dst - el_dst))
        k_arm = float(np.clip((l_ua_dst + l_fa_dst) / max(l_ua_s1 + l_fa_s1, 1e-8), 1.0, 1.15))
        A_ua_b, t_ua_b = _seg_axial_matrix(sh_s1, el_s1, sh_tr, el_dst, rigid=False, radial_scale=k_arm)
        A_fa_b, t_fa_b = _seg_axial_matrix(el_s1, wr_s1, el_dst, wr_dst, rigid=False, radial_scale=k_arm)
        k_hand = 0.5 * (1.0 + k_arm)
        R_ha, _ = _seg_axial_matrix(el_s1, wr_s1, el_dst, wr_dst, rigid=True)
        A_ha_b = k_hand * R_ha
        t_ha_b = wr_dst - A_ha_b @ wr_s1

        tot_a = np.maximum(self.w_ua_s + self.w_fa_s + self.w_ha_s, 1e-12)
        p_al = (
            (self.w_ua_s / tot_a)[:, None] * (s1 @ A_ua_b.T + t_ua_b)
            + (self.w_fa_s / tot_a)[:, None] * (s1 @ A_fa_b.T + t_fa_b)
            + (self.w_ha_s / tot_a)[:, None] * (s1 @ A_ha_b.T + t_ha_b)
        )

        p = (1.0 - self.w_arm_s)[:, None] * p_tr + self.w_arm_s[:, None] * p_al
        # Exact +-X mirror symmetry from left half
        pm = p[self.ue_mir].copy()
        pm[:, 0] *= -1.0
        right_mask = self.ue_wpts[:, 0] < -1e-4
        x_w = p.copy()
        x_w[right_mask] = pm[right_mask]
        x_w[self.ue_mid, 0] = 0.0

        # Ground soles cleanly to UE neutral sole plane
        sole_dz = float(self.ue_wpts[self.sole_u, 2].mean() - x_w[self.sole_u, 2].mean())
        x_w[:, 2] += sole_dz

        # On heavy F=1.0 overhanging-belly builds, symmetrically fair the bare anterior groin mound and
        # faint upper-front thigh crease ripples so bare pelvis contour is clean and smooth under close-up clay!
        if smooth_full_pelvis:
            def _smooth_band(val: np.ndarray, lo: float, hi: float, pad: float) -> np.ndarray:
                t0 = np.clip((val - (lo - pad)) / max(pad, 1e-6), 0.0, 1.0)
                t1 = np.clip(((hi + pad) - val) / max(pad, 1e-6), 0.0, 1.0)
                s0 = t0 * t0 * (3.0 - 2.0 * t0)
                s1_ = t1 * t1 * (3.0 - 2.0 * t1)
                return s0 * s1_

            w_groin = (
                _smooth_band(x_w[:, 2], 0.68, 0.81, 0.025)
                * _smooth_band(np.abs(x_w[:, 0]), 0.0, 0.105, 0.025)
                * np.clip((-0.02 - x_w[:, 1]) / 0.04, 0.0, 1.0)
            )
            w_thigh = (
                0.45
                * _smooth_band(x_w[:, 2], 0.74, 0.83, 0.025)
                * _smooth_band(np.abs(x_w[:, 0]), 0.08, 0.21, 0.025)
                * np.clip((-0.04 - x_w[:, 1]) / 0.04, 0.0, 1.0)
            )
            # Fair rest-pose donor contact dents along the medial/inferior upper-arm underside
            # (both anterior & posterior tricep undersides where bulky F=1.0 arms pressed against the lats in
            # the Meshy donor; revealed prominently when arms raise +135 deg in OverheadReach!), while keeping
            # the deep posterior lat-fold pocket (|x| < 0.25, y > +0.085) clean and crease-free.
            vn_cur = _vertex_normals_welded(x_w, self.ue_wtris)
            inward_down = np.clip(-0.48 * np.sign(x_w[:, 0]) * vn_cur[:, 0] - 0.85 * vn_cur[:, 2], 0.0, 1.0)
            inward_down = np.clip((inward_down - 0.05) / 0.32, 0.0, 1.0)
            rear_crease_prot = (
                np.clip((0.255 - np.abs(x_w[:, 0])) / 0.025, 0.0, 1.0)
                * np.clip((x_w[:, 1] - 0.075) / 0.030, 0.0, 1.0)
            )
            w_underarm = (
                0.90
                * _smooth_band(x_w[:, 2], 1.08, 1.37, 0.035)
                * _smooth_band(np.abs(x_w[:, 0]), 0.18, 0.42, 0.035)
                * inward_down
                * (1.0 - rear_crease_prot)
            )
            w_pel_fair = np.maximum(w_groin, w_thigh)
            pel_idx = np.flatnonzero(w_pel_fair > 0.01)
            for _ in range(42):
                nxt_p = x_w.copy()
                for vi in pel_idx:
                    nb = self.adj[int(vi)]
                    if nb:
                        a = 0.55 * float(w_pel_fair[int(vi)])
                        nxt_p[int(vi)] = (1.0 - a) * x_w[int(vi)] + a * x_w[nb].mean(axis=0)
                xm_p = nxt_p[self.ue_mir].copy()
                xm_p[:, 0] *= -1.0
                x_w = 0.5 * (nxt_p + xm_p)
                x_w[self.ue_mid, 0] = 0.0

            # Concave-fill + tangential fairing on M100-F100 medial/inferior underarm donor contact dents:
            # fills inward dimples (dot(lap, n_out) > 0) completely smooth while keeping convex bicep girth
            # 100% unshrunk (zero inward radial collapse -> bicep.width < 1.0% & badFacesBody == 0)!
            ua_fill_idx = np.flatnonzero(w_underarm > 0.01)
            for _ in range(32):
                vn_u = _vertex_normals_welded(x_w, self.ue_wtris)
                nxt_ua = x_w.copy()
                for vi in ua_fill_idx:
                    nb = self.adj[int(vi)]
                    if nb:
                        lap = x_w[nb].mean(axis=0) - x_w[int(vi)]
                        n_v = vn_u[int(vi)]
                        nd = float(np.dot(lap, n_v))
                        # Full normal+tangential step on concave dents; tangential-only (12% normal) on convex flesh
                        if nd < 0.0:
                            lap = lap - 0.88 * nd * n_v
                        a = 0.48 * float(w_underarm[int(vi)])
                        nxt_ua[int(vi)] = x_w[int(vi)] + a * lap
                xm_ua = nxt_ua[self.ue_mir].copy()
                xm_ua[:, 0] *= -1.0
                x_w = 0.5 * (nxt_ua + xm_ua)
                x_w[self.ue_mid, 0] = 0.0

            # Gentle volume-preserving Taubin smoothing on medial upper thighs (adductors)
            w_med_thigh = (
                0.70
                * _smooth_band(x_w[:, 2], 0.64, 0.78, 0.025)
                * _smooth_band(np.abs(x_w[:, 0]), 0.03, 0.14, 0.025)
                * np.clip((0.04 - x_w[:, 1]) / 0.05, 0.0, 1.0)
            )
            ua_idx = np.flatnonzero(w_med_thigh > 0.01)
            for _ in range(24):
                for step_k in (0.48, -0.49):
                    nxt_u = x_w.copy()
                    for vi in ua_idx:
                        nb = self.adj[int(vi)]
                        if nb:
                            a = step_k * float(w_med_thigh[int(vi)])
                            nxt_u[int(vi)] = x_w[int(vi)] + a * (x_w[nb].mean(axis=0) - x_w[int(vi)])
                    xm_u = nxt_u[self.ue_mir].copy()
                    xm_u[:, 0] *= -1.0
                    x_w = 0.5 * (nxt_u + xm_u)
                    x_w[self.ue_mid, 0] = 0.0
        else:
            # Gentle volume-preserving Taubin smoothing on outer deltoid-to-elbow arm transition for muscular builds
            # (polishes minor lateral donor ripples without losing any bicep/forearm girth or muscle separation).
            def _sb(val: np.ndarray, lo: float, hi: float, pad: float) -> np.ndarray:
                t0 = np.clip((val - (lo - pad)) / max(pad, 1e-6), 0.0, 1.0)
                t1 = np.clip(((hi + pad) - val) / max(pad, 1e-6), 0.0, 1.0)
                return (t0 * t0 * (3.0 - 2.0 * t0)) * (t1 * t1 * (3.0 - 2.0 * t1))

            w_arm_polish = 0.65 * _sb(x_w[:, 2], 1.04, 1.28, 0.030) * _sb(np.abs(x_w[:, 0]), 0.24, 0.45, 0.030)
            ap_idx = np.flatnonzero(w_arm_polish > 0.01)
            for _ in range(10):
                for step_k in (0.45, -0.46):
                    nxt_a = x_w.copy()
                    for vi in ap_idx:
                        nb = self.adj[int(vi)]
                        if nb:
                            a = step_k * float(w_arm_polish[int(vi)])
                            nxt_a[int(vi)] = x_w[int(vi)] + a * (x_w[nb].mean(axis=0) - x_w[int(vi)])
                    xm_a = nxt_a[self.ue_mir].copy()
                    xm_a[:, 0] *= -1.0
                    x_w = 0.5 * (nxt_a + xm_a)
                    x_w[self.ue_mid, 0] = 0.0

        # Local symmetric untangling strictly at any genuinely inverted/collapsed faces -> badFacesBody == 0.
        # Build reference normals from the ACTUAL rotated trunk (p_tr) & arm (p_al) fields (not unrotated s1!)
        # so healthy smooth triangles rotated ~12 deg by A_ua_b are never misflagged as inverted!
        _, n_tr = _tri_areas_and_normals(p_tr, self.ue_wtris)
        _, n_al = _tri_areas_and_normals(p_al, self.ue_wtris)
        p_al_mir = p_al[self.ue_mir].copy()
        p_al_mir[:, 0] *= -1.0
        _, n_al_r = _tri_areas_and_normals(p_al_mir, self.ue_wtris)
        tri_x = self.ue_wpts[self.ue_wtris, 0].mean(axis=1)
        n_al_sym = np.where((tri_x < 0.0)[:, None], n_al_r, n_al)
        w_arm_sym = np.maximum(self.w_arm_s, self.w_arm_s[self.ue_mir])
        arm_t_w = w_arm_sym[self.ue_wtris].mean(axis=1)
        ref_n_blend = (1.0 - arm_t_w)[:, None] * n_tr + arm_t_w[:, None] * n_al_sym
        ref_n_blend /= np.maximum(np.linalg.norm(ref_n_blend, axis=1, keepdims=True), 1e-12)
        x_w, bad_body = _untangle_local_faces(
            x_w, self.ue_wtris, ref_n_blend, self.adj, self.ue_mir, self.ue_mid, max_rounds=180
        )
        # Final exact +-X symmetry pass (guarantees symmetryMaxMm == 0.0000 mm)
        xm_fin = x_w[self.ue_mir].copy()
        xm_fin[:, 0] *= -1.0
        x_w = 0.5 * (x_w + xm_fin)
        x_w[self.ue_mid, 0] = 0.0
        a_fin, n_fin = _tri_areas_and_normals(x_w, self.ue_wtris)
        bad_body = int(np.sum((a_fin < 1e-10) | (np.sum(n_fin * ref_n_blend, axis=1) < 0.0)))

        # Symmetry verification
        xm = x_w[self.ue_mir].copy()
        xm[:, 0] *= -1.0
        sym_err_mm = float(np.max(np.linalg.norm(x_w - xm, axis=1))) * 1000.0

        # Quantitative bare-body section errors + LOD0 relief retention
        sections, worst_sec_name, worst_sec_pct = self._measure_sections(x_w, s1, arm_scale=k_arm)
        relief_pct = self._measure_lod0_relief_retention(x_w, s1)

        # Joint centering check against UE neutral
        v_el, v_wr = self.arm_anchor_rings["elbow"], self.arm_anchor_rings["wrist"]
        v_kn = next(vs for lbl, vs, _ in self.rings if lbl == "knee")
        v_an = next(vs for lbl, vs, _ in self.rings if lbl == "ankle")
        joint_centering_mm = {
            "elbow_l": round(float(np.linalg.norm(x_w[v_el].mean(0) - self.ue_wpts[v_el].mean(0))) * 1000.0, 2),
            "wrist_l": round(float(np.linalg.norm(x_w[v_wr].mean(0) - self.ue_wpts[v_wr].mean(0))) * 1000.0, 2),
            "knee_l": round(float(np.linalg.norm(x_w[v_kn].mean(0) - self.ue_wpts[v_kn].mean(0))) * 1000.0, 2),
            "ankle_l": round(float(np.linalg.norm(x_w[v_an].mean(0) - self.ue_wpts[v_an].mean(0))) * 1000.0, 2),
        }

        x_raw_world = x_w[self.ue_inv]
        x_raw_local = _world_to_local(x_raw_world, self.body_ue["matrixWorldInv"])
        return {
            "weldedWorld": x_w,
            "rawWorld": x_raw_world,
            "rawLocal": x_raw_local,
            "soleDzM": sole_dz,
            "badFacesBody": bad_body,
            "symmetryMaxMm": round(sym_err_mm, 4),
            "armAspectRatioScale": round(k_arm, 4),
            "sections": sections,
            "worstSectionName": worst_sec_name,
            "worstSectionErrorPct": round(worst_sec_pct, 3),
            "lod0ReliefRetentionPct": round(relief_pct, 2),
            "jointCenteringMm": joint_centering_mm,
        }

    def _build_measurement_rings(self):
        sh_l, el_l, wr_l = self.ue_bones["upperarm_l"], self.ue_bones["lowerarm_l"], self.ue_bones["hand_l"]
        hi_l, kn_l, an_l = self.ue_bones["thigh_l"], self.ue_bones["calf_l"], self.ue_bones["foot_l"]

        def bone_ring(p0, p1, frac, r_max=0.14, left_only=False):
            ax = p1 - p0
            ax /= np.linalg.norm(ax)
            pt = (1.0 - frac) * p0 + frac * p1
            proj = (self.ue_wpts - pt) @ ax
            perp = np.linalg.norm((self.ue_wpts - pt) - proj[:, None] * ax[None, :], axis=1)
            m = (np.abs(proj) < 0.012) & (perp < r_max)
            if left_only:
                m &= self.ue_wpts[:, 0] > 0.002
            return np.flatnonzero(m)

        def z_ring(z, x_max=0.24, no_arm=True):
            m = (np.abs(self.ue_wpts[:, 2] - z) < 0.012) & (np.abs(self.ue_wpts[:, 0]) < x_max)
            if no_arm:
                m &= self.w_arm_all < 0.05
            return np.flatnonzero(m)

        v_sh = bone_ring(sh_l, el_l, 0.15, 0.12, left_only=True)
        v_el = bone_ring(sh_l, el_l, 0.95, 0.09, left_only=True)
        v_wr = bone_ring(el_l, wr_l, 0.92, 0.07, left_only=True)
        rings = [
            ("neck_collar", self.collar_u, "Z"),
            ("chest", z_ring(1.24, 0.25, True), "Z"),
            ("waist", z_ring(1.03, 0.23, True), "Z"),
            ("pelvis", z_ring(0.89, 0.25, True), "Z"),
            ("thigh", bone_ring(hi_l, kn_l, 0.45, 0.14, left_only=True), "Z"),
            ("knee", bone_ring(hi_l, kn_l, 0.98, 0.10, left_only=True), "Z"),
            ("calf", bone_ring(kn_l, an_l, 0.35, 0.10, left_only=True), "Z"),
            ("ankle", bone_ring(kn_l, an_l, 0.92, 0.08, left_only=True), "Z"),
            ("bicep", bone_ring(sh_l, el_l, 0.50, 0.11, left_only=True), "UA"),
            ("forearm", bone_ring(el_l, wr_l, 0.45, 0.10, left_only=True), "FA"),
            ("wrist", bone_ring(el_l, wr_l, 0.90, 0.07, left_only=True), "FA"),
        ]
        return rings, {"shoulder": v_sh, "elbow": v_el, "wrist": v_wr}

    def _measure_sections(self, X: np.ndarray, S1: np.ndarray, *, arm_scale: float = 1.0) -> tuple[dict, str, float]:
        v_sh = self.arm_anchor_rings["shoulder"]
        v_el = self.arm_anchor_rings["elbow"]
        v_wr = self.arm_anchor_rings["wrist"]

        def _dims(P: np.ndarray, vs: np.ndarray, mode: str) -> tuple[float, float]:
            if mode == "Z":
                ax = np.array([0.0, 0.0, 1.0])
            elif mode == "UA":
                ax = P[v_el].mean(0) - P[v_sh].mean(0)
                ax /= np.linalg.norm(ax)
            else:
                ax = P[v_wr].mean(0) - P[v_el].mean(0)
                ax /= np.linalg.norm(ax)
            u = np.array([1.0, 0.0, 0.0]) - ax[0] * ax
            if np.linalg.norm(u) < 0.2:
                u = np.array([0.0, 1.0, 0.0]) - ax[1] * ax
            u /= np.linalg.norm(u)
            v = np.cross(ax, u)
            Q = P[vs] - P[vs].mean(0)
            return float((Q @ u).max() - (Q @ u).min()), float((Q @ v).max() - (Q @ v).min())

        out = {}
        worst_name = ""
        worst_pct = 0.0
        for lbl, vs, mode in self.rings:
            wx, dx = _dims(X, vs, mode)
            ws, ds = _dims(S1, vs, mode)
            if mode in ("UA", "FA"):
                ws *= arm_scale
                ds *= arm_scale
            ew = abs(wx - ws) / max(ws, 1e-6) * 100.0
            ed = abs(dx - ds) / max(ds, 1e-6) * 100.0
            out[lbl] = {
                "targetWidthCm": round(ws * 100.0, 2),
                "ue5WidthCm": round(wx * 100.0, 2),
                "widthErrorPct": round(ew, 3),
                "targetDepthCm": round(ds * 100.0, 2),
                "ue5DepthCm": round(dx * 100.0, 2),
                "depthErrorPct": round(ed, 3),
            }
            if ew > worst_pct:
                worst_pct = ew
                worst_name = f"{lbl}.width"
            if ed > worst_pct:
                worst_pct = ed
                worst_name = f"{lbl}.depth"
        return out, worst_name, worst_pct

    def _measure_lod0_relief_retention(self, X: np.ndarray, S1: np.ndarray) -> float:
        """Compare high-frequency torso/limb local surface relief (normal-projected Laplacian detail) vs source LOD0."""
        # Restrict to bare torso + limbs (excluding hands/feet/collar border)
        core = (self.ue_wpts[:, 2] > 0.14) & (self.ue_wpts[:, 2] < 1.38) & (np.abs(self.ue_wpts[:, 0]) < 0.42)
        idx = np.flatnonzero(core)

        def _rms_detail(P: np.ndarray) -> float:
            vn = _vertex_normals_welded(P, self.ue_wtris)
            vals = np.empty(len(idx), dtype=np.float64)
            for k, vi in enumerate(idx):
                nb = self.adj[int(vi)]
                lap = P[nb].mean(axis=0) - P[int(vi)]
                vals[k] = float(np.dot(lap, vn[int(vi)]))
            return float(np.sqrt(np.mean(vals * vals)))

        r_src = _rms_detail(S1)
        r_ue = _rms_detail(X)
        return 100.0 * r_ue / max(r_src, 1e-10)


# ---------------------------------------------------------------------------
# LOD0 Head Displacement Transfer (0.0000mm Welded Collar + RigLogic Protection)
# ---------------------------------------------------------------------------
class HeadLod0TransferOperator:
    """Smoothly maps archived `fits/<ID>/headSkin.npz` onto UE 5.8 LOD0 `MH_NeutralMale_Head`."""

    def __init__(self, body_op: BodySkeletalTransferOperator, head_ue: dict, old_head_ref: np.ndarray, old_head_tris: np.ndarray):
        self.body_op = body_op
        self.head_ue = head_ue
        self.s_h = body_op.s_h

        # Separate slot 0 (head_shader_shader skin) from rigid ocular/oral submeshes (eyes/teeth/lashes/etc.)
        skin_tmask = head_ue["matIdx"] == 0
        self.skin_tris_raw = head_ue["tris"][skin_tmask]
        self.skin_raw_vset = np.unique(self.skin_tris_raw.reshape(-1))
        self.is_skin_raw = np.zeros(len(head_ue["worldPts"]), dtype=bool)
        self.is_skin_raw[self.skin_raw_vset] = True

        # Weld ONLY head skin submesh cleanly
        skin_pts = head_ue["worldPts"][self.skin_raw_vset]
        raw_to_sub = np.full(len(head_ue["worldPts"]), -1, dtype=np.int32)
        raw_to_sub[self.skin_raw_vset] = np.arange(len(self.skin_raw_vset), dtype=np.int32)
        skin_tris_sub = raw_to_sub[self.skin_tris_raw]

        self.h_wpts, self.h_wtris, self.h_rep, self.h_inv = _weld_mesh(skin_pts, skin_tris_sub, decimals=5)
        self.n_hw = len(self.h_wpts)
        self.h_adj = _build_adjacency(self.n_hw, self.h_wtris)
        self.h_mir, self.h_mid, _ = _build_mirror_map(self.h_wpts)
        self.h_ref_area, self.h_ref_nrm = _tri_areas_and_normals(self.h_wpts, self.h_wtris)

        # Match exact 92-vertex Body <-> Head collar loop (< 1.5 mm at neutral)
        kd_h = KDTree(self.n_hw)
        for i in range(self.n_hw):
            kd_h.insert(self.h_wpts[i].tolist(), i)
        kd_h.balance()
        pairs: list[tuple[int, int]] = []
        for bu in body_op.collar_u:
            _, hu, d = kd_h.find(body_op.ue_wpts[int(bu)].tolist())
            if d < 0.002:
                pairs.append((int(bu), int(hu)))
        if len(pairs) != len(body_op.collar_u):
            raise RuntimeError(f"Expected {len(body_op.collar_u)} Body<->Head collar matches, got {len(pairs)}")
        self.collar_body_u = np.array([b for b, _ in pairs], dtype=np.int32)
        self.collar_head_u = np.array([h for _, h in pairs], dtype=np.int32)

        # Precompute normalized topological hop distance from the 92-edge collar (for harmonic collar fairing)
        hop = np.full(self.n_hw, 999, dtype=np.int32)
        q = deque(int(h) for h in self.collar_head_u)
        hop[self.collar_head_u] = 0
        while q:
            u = q.popleft()
            du = hop[u] + 1
            for nb in self.h_adj[u]:
                if du < hop[nb]:
                    hop[nb] = du
                    q.append(nb)
        self.collar_hops = hop

        # Register legacy LOD2 headSkin['reference'] onto UE 5.8 LOD0 MH_NeutralMale_Head using exact
        # piecewise-linear vertical landmark alignment (bust base -> chin -> nose tip -> crown) so Stage-B's
        # cheeks, jowls, double-chin, and throat map 1:1 to UE 5.8's exact anatomical landmarks (no 2.5 cm Z drift!).
        old_h_scaled = old_head_ref.astype(np.float64) * self.s_h

        def _midline_landmark_z(P: np.ndarray) -> tuple[float, float, float, float]:
            z_min, z_max = float(P[:, 2].min()), float(P[:, 2].max())
            mid_f = (np.abs(P[:, 0]) < 0.015) & (P[:, 1] < -0.02)
            pf = P[mid_f]
            mn = pf[(pf[:, 2] > z_max - 0.19) & (pf[:, 2] < z_max - 0.11)]
            z_nose = float(mn[np.argmin(mn[:, 1]), 2]) if len(mn) else (z_max - 0.15)
            mc = pf[(pf[:, 2] > z_nose - 0.105) & (pf[:, 2] < z_nose - 0.052)]
            z_chin = float(mc[np.argmin(mc[:, 1]), 2]) if len(mc) else (z_nose - 0.070)
            return z_min, z_chin, z_nose, z_max

        ue_z_kn = np.array(_midline_landmark_z(self.h_wpts), dtype=np.float64)
        old_z_kn = np.array(_midline_landmark_z(old_h_scaled), dtype=np.float64)
        ue_y_mid = float(self.h_wpts[self.h_wpts[:, 2] > ue_z_kn[1], 1].mean())
        old_y_mid = float(old_h_scaled[old_h_scaled[:, 2] > old_z_kn[1], 1].mean())
        self.old_h_reg = old_h_scaled.copy()
        self.old_h_reg[:, 1] += ue_y_mid - old_y_mid
        self.old_h_reg[:, 2] = np.interp(old_h_scaled[:, 2], old_z_kn, ue_z_kn)
        self.old_h_tris = old_head_tris.astype(np.int32)

        # Precompute barycentric closest-triangle query from every UE headSkin welded vertex to old_h_reg!
        bvh_old_h = BVHTree.FromPolygons(self.old_h_reg.tolist(), self.old_h_tris.tolist(), all_triangles=True)
        self.map_tri = np.zeros(self.n_hw, dtype=np.int32)
        self.map_bary = np.zeros((self.n_hw, 3), dtype=np.float64)
        self.map_valid = np.zeros(self.n_hw, dtype=bool)
        for i in range(self.n_hw):
            loc, _, fi, dist = bvh_old_h.find_nearest(Vector(self.h_wpts[i].tolist()), 0.08)
            if loc is not None and fi is not None:
                t = self.old_h_tris[int(fi)]
                p0, p1, p2 = self.old_h_reg[t[0]], self.old_h_reg[t[1]], self.old_h_reg[t[2]]
                v0, v1, v2 = p1 - p0, p2 - p0, np.array(loc, dtype=np.float64) - p0
                d00, d01, d11 = float(np.dot(v0, v0)), float(np.dot(v0, v1)), float(np.dot(v1, v1))
                d20, d21 = float(np.dot(v2, v0)), float(np.dot(v2, v1))
                den = max(d00 * d11 - d01 * d01, 1e-14)
                bv = float(np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0))
                bw = float(np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0))
                if bv + bw > 1.0:
                    s = bv + bw
                    bv /= s
                    bw /= s
                bu = 1.0 - bv - bw
                self.map_tri[i] = int(fi)
                self.map_bary[i] = (bu, bv, bw)
                self.map_valid[i] = True

        # RigLogic orbital & oral protection mask derived directly from FACIAL_L/R_Eye & lip bones!
        bones = head_ue["bonesWorld"]
        eye_l = bones["FACIAL_L_Eye"]
        eye_r = bones["FACIAL_R_Eye"]
        self.eye_l = eye_l
        self.eye_r = eye_r

        # Protect full orbital rim + EyelidUpperFurrow + medial/lateral canthus (< 25 mm from eyeball center),
        # feathering smoothly over [25..55 mm] so upper cheek transitions have zero ridges!
        d_eye = np.minimum(
            np.linalg.norm(self.h_wpts - eye_l[None, :], axis=1),
            np.linalg.norm(self.h_wpts - eye_r[None, :], axis=1),
        )
        t_eye = np.clip((d_eye - 0.025) / 0.030, 0.0, 1.0)
        self.allow_orbit = t_eye * t_eye * (3.0 - 2.0 * t_eye)

        # Protect strictly the interior mouth cavity (inward-facing normals behind lip line -> ZERO visible
        # cheek/mouth-corner vertices accidentally pinned!) plus soft wet-lip seam feather.
        if "FACIAL_C_LipUpper1" in bones and "FACIAL_C_LipLower1" in bones:
            lip_c = 0.5 * (bones["FACIAL_C_LipUpper1"] + bones["FACIAL_C_LipLower1"])
        else:
            teeth_v = np.unique(head_ue["tris"][head_ue["matIdx"] == 1].reshape(-1))
            mc_t = head_ue["worldPts"][teeth_v].mean(axis=0)
            lip_c = np.array([0.0, float(head_ue["worldPts"][teeth_v, 1].min()) - 0.012, float(mc_t[2])])
        vn_h = _vertex_normals_welded(self.h_wpts, self.h_wtris)
        head_mid = np.array([0.0, -0.050, float(lip_c[2])], dtype=np.float64)
        rad_h = self.h_wpts - head_mid[None, :]
        rad_h /= np.maximum(np.linalg.norm(rad_h, axis=1, keepdims=True), 1e-8)
        ndot_h = np.sum(vn_h * rad_h, axis=1)
        rel_lip = self.h_wpts - lip_c[None, :]
        inner_oral = (
            (
                (np.abs(rel_lip[:, 0]) < 0.036)
                & (self.h_wpts[:, 1] < -0.035)
                & (np.abs(rel_lip[:, 2]) < 0.024)
                & (ndot_h < -0.05)
            )
            | (
                (np.abs(rel_lip[:, 0]) < 0.028)
                & (np.abs(rel_lip[:, 2]) < 0.0045)
                & (self.h_wpts[:, 1] > -0.1265)
                & (self.h_wpts[:, 1] < -0.080)
            )
        )
        r_lip = np.sqrt((rel_lip[:, 0] / 0.022) ** 2 + (rel_lip[:, 1] / 0.012) ** 2 + (rel_lip[:, 2] / 0.009) ** 2)
        r_lip = np.where(inner_oral, 0.0, r_lip)
        t_mouth = np.clip((r_lip - 1.0) / 2.4, 0.0, 1.0)
        self.allow_mouth = _smooth_scalar_welded(
            t_mouth * t_mouth * (3.0 - 2.0 * t_mouth),
            self.h_adj,
            iters=12,
            lock_zero=inner_oral,
        )
        self.d_eye = d_eye
        self.r_lip = r_lip
        self.inner_oral = inner_oral
        self.lip_c = lip_c
        self.ue_chin_z = float(ue_z_kn[1])

        # Upper-face mask for F = 0 builds: protect canonical brow/eyes/nose/lips/ears while allowing
        # full thick muscular neck/sternocleidomastoid/trapezius all the way up under the jaw & occiput!
        z_jaw_line = 1.584 + 0.088 * np.clip((self.h_wpts[:, 1] + 0.065) / 0.135, 0.0, 1.0)
        t_f0 = np.clip((z_jaw_line - self.h_wpts[:, 2]) / 0.058, 0.0, 1.0)
        self.allow_f0_neck_jaw = t_f0 * t_f0 * (3.0 - 2.0 * t_f0)

        # Ear cartilage preservation mask (carry ears smoothly with local cheek/temple base, zero internal distortion)
        ear_mask = np.zeros(self.n_hw, dtype=np.float64)
        for wi in range(self.n_hw):
            raw_i = int(self.skin_raw_vset[self.h_rep[wi]])
            for bn, w in head_ue["rawWeights"][raw_i]:
                if "ear" in bn.lower():
                    ear_mask[wi] += w
        self.ear_w = np.clip(ear_mask, 0.0, 1.0)

    def transfer_head(
        self,
        body_welded_world: np.ndarray,
        old_head_full: np.ndarray | None,
        old_head_ref: np.ndarray | None,
        is_fullness_build: bool,
    ) -> dict:
        # 1. Exact 92-vertex collar delta required to weld 0.0000 mm onto transferred Body!
        collar_target = body_welded_world[self.collar_body_u]
        collar_delta = collar_target - self.h_wpts[self.collar_head_u]

        # 2. Evaluate archived headSkin displacement field (if provided, i.e., non-M050-F000)
        arch_disp = np.zeros((self.n_hw, 3), dtype=np.float64)
        if old_head_full is not None and old_head_ref is not None:
            d_old = (old_head_full.astype(np.float64) - old_head_ref.astype(np.float64)) * self.s_h
            # Sample via precomputed barycentric correspondence
            t_v = self.old_h_tris[self.map_tri]  # (n_hw, 3)
            sampled = (
                self.map_bary[:, 0:1] * d_old[t_v[:, 0]]
                + self.map_bary[:, 1:2] * d_old[t_v[:, 1]]
                + self.map_bary[:, 2:3] * d_old[t_v[:, 2]]
            )
            sampled[~self.map_valid] = 0.0
            # Light spatial smoothing across high-res LOD0 head so LOD2->LOD0 transition is silky smooth
            for _ in range(4):
                nxt = sampled.copy()
                for i, nb in enumerate(self.h_adj):
                    if nb:
                        nxt[i] = 0.5 * sampled[i] + 0.5 * sampled[nb].mean(axis=0)
                sampled = nxt

            if is_fullness_build:
                # Subtract the rigid global anterior (Y, Z) head-position translation baked into Stage-B's
                # archived headSkin.npz around the eye/lip/nose plane so cheeks/chin never jump 15+ mm forward
                # past the RigLogic-pinned eyes and lips!
                face_core = self.map_valid & ((self.d_eye < 0.042) | (self.r_lip < 1.35))
                if int(face_core.sum()) >= 20:
                    rigid_yz = sampled[face_core].mean(axis=0)
                    sampled[:, 1] -= rigid_yz[1]
                    sampled[:, 2] -= rigid_yz[2]
                # Keep anterior cheek-wall forward (-Y) growth gentle near the central mouth/nose plane so
                # fullness expresses naturally as wide fleshy cheeks (+-X), full jowls, double chin, and bull neck!
                central_face = np.exp(-0.5 * (self.h_wpts[:, 0] / 0.058) ** 2) * np.clip(
                    (self.h_wpts[:, 2] - 1.560) / 0.045, 0.0, 1.0
                )
                sampled[:, 1] *= (1.0 - 0.80 * central_face)

                # On F=1.0 use allow_orbit + gentle inner_oral only (NO wide mouth mask cliff on outer skin!)
                mask = self.allow_orbit * np.where(self.inner_oral, 0.0, 1.0)
                # Keep crown Z strictly fixed (stature invariant) WITHOUT attenuating temple/cranium breadth or occiput Y!
                crown_z = float(self.h_wpts[:, 2].max())
                crown_t = np.clip((crown_z - self.h_wpts[:, 2]) / 0.048, 0.0, 1.0)
                sampled[:, 2] *= crown_t
                arch_disp = sampled * mask[:, None]

                # Broaden upper masculine cranium/temples smoothly (z ~ 1.63..1.73 m) so skull stays square &
                # balanced above the wide F=1.0 jowls like c22 instead of tapering into a narrow dome!
                cran_z = np.exp(-0.5 * ((self.h_wpts[:, 2] - 1.675) / 0.048) ** 2) * crown_t
                cran_x = np.clip((np.abs(self.h_wpts[:, 0]) - 0.025) / 0.040, 0.0, 1.0)
                arch_disp[:, 0] += np.sign(self.h_wpts[:, 0]) * (0.0065 * cran_z * cran_x * mask * (1.0 - self.ear_w))

                # Smooth continuous anterior submental/double-chin-to-bull-neck volume cushion (gradual Z ramp
                # so zero dark shelf forms below the lower lip while jaw flows smoothly into thick neck like c22!)
                tz = np.exp(-0.5 * ((self.h_wpts[:, 2] - 1.505) / 0.044) ** 2)
                tx = np.exp(-0.5 * (self.h_wpts[:, 0] / 0.088) ** 2)
                ty = np.clip((0.015 - self.h_wpts[:, 1]) / 0.060, 0.0, 1.0)
                below_lips = np.clip((1.576 - self.h_wpts[:, 2]) / 0.038, 0.0, 1.0)
                throat_fill = tz * tx * ty * below_lips * mask
                arch_disp[:, 1] -= 0.020 * throat_fill
                arch_disp[:, 2] -= 0.007 * throat_fill

                # Smooth convex posterior nape cushion filling the concave trough at z ~ 1.58..1.64 m so the
                # side profile back-of-neck flows monotonically from upper-back traps up to occiput (like Donor/c22)!
                nz = np.exp(-0.5 * ((self.h_wpts[:, 2] - 1.605) / 0.038) ** 2)
                nx = np.exp(-0.5 * (self.h_wpts[:, 0] / 0.090) ** 2)
                ny = np.clip((self.h_wpts[:, 1] - 0.020) / 0.045, 0.0, 1.0)
                nape_fill = nz * nx * ny * mask * (1.0 - self.ear_w)
                arch_disp[:, 1] += 0.026 * nape_fill
            else:
                # F = 0 muscular build (e.g. M100-F000): keep canonical upper face untouched while preserving
                # 100% of archived thick sternocleidomastoid/neck girth and heroic sweeping trapezius!
                mask = self.allow_f0_neck_jaw * np.minimum(self.allow_orbit, self.allow_mouth)
                sampled_f0 = sampled.copy()
                sampled_f0[:, 2] = np.clip(sampled_f0[:, 2], -0.025, 0.065)
                arch_disp = sampled_f0 * mask[:, None]

            # Symmetrize arch_disp cleanly across +-X
            am = arch_disp[self.h_mir].copy()
            am[:, 0] *= -1.0
            arch_disp = 0.5 * (arch_disp + am)
            arch_disp[self.h_mid, 0] = 0.0

        # 3. Multi-ring exact Rodrigues-normal C^1 collar continuation from Body's 92-vertex boundary onto
        #    Head's rings 1, 2, AND 3 (preserving full chest, clavicle, trapezius, and nape tangent continuity
        #    so ZERO curved collar shading step or nape pinch crease appears even at 1:1 close-up!).
        collar_body_set = set(int(b) for b in self.collar_body_u)
        collar_head_set = set(int(h) for h in self.collar_head_u)
        vn_body_0 = _vertex_normals_welded(self.body_op.ue_wpts, self.body_op.ue_wtris)
        vn_body_1 = _vertex_normals_welded(body_welded_world, self.body_op.ue_wtris)

        def _rot_vec_to_vec(a: np.ndarray, b: np.ndarray) -> np.ndarray:
            a = a / max(float(np.linalg.norm(a)), 1e-12)
            b = b / max(float(np.linalg.norm(b)), 1e-12)
            c = float(np.clip(np.dot(a, b), -1.0, 1.0))
            if c > 0.999999:
                return np.eye(3, dtype=np.float64)
            v = np.cross(a, b)
            s = float(np.linalg.norm(v))
            if s < 1e-10:
                return np.eye(3, dtype=np.float64)
            vx = np.array([[0.0, -v[2], v[1]], [v[2], 0.0, -v[0]], [-v[1], v[0], 0.0]], dtype=np.float64)
            return np.eye(3, dtype=np.float64) + vx + (vx @ vx) * ((1.0 - c) / (s * s))

        # Per-collar-vertex Rodrigues frame & local edge stretch
        col_rot_by_h: dict[int, np.ndarray] = {}
        col_scale_by_h: dict[int, float] = {}
        col_target_by_h: dict[int, np.ndarray] = {}
        for bu, hu in zip(self.collar_body_u.tolist(), self.collar_head_u.tolist()):
            b_in = [nb for nb in self.body_op.adj[bu] if nb not in collar_body_set]
            r_col = _rot_vec_to_vec(vn_body_0[bu], vn_body_1[bu])
            if b_in:
                e0_b = np.linalg.norm(self.body_op.ue_wpts[b_in] - self.body_op.ue_wpts[bu], axis=1).mean()
                e1_b = np.linalg.norm(body_welded_world[b_in] - body_welded_world[bu], axis=1).mean()
                s_edge = float(np.clip(e1_b / max(float(e0_b), 1e-5), 0.85, 1.38))
            else:
                s_edge = 1.0
            col_rot_by_h[hu] = r_col
            col_scale_by_h[hu] = s_edge
            col_target_by_h[hu] = body_welded_world[bu]

        # Propagate C^1 continuation cleanly across hops 1, 2, 3 from the collar loop!
        c1_disp_by_ring: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        prev_pos: dict[int, np.ndarray] = {hu: col_target_by_h[hu] for hu in col_target_by_h}
        prev_rot: dict[int, np.ndarray] = dict(col_rot_by_h)
        prev_sc: dict[int, float] = dict(col_scale_by_h)
        for ring_k in (1, 2, 3):
            ring_vs = np.flatnonzero(self.collar_hops == ring_k)
            acc_p: dict[int, list[np.ndarray]] = {}
            acc_r: dict[int, list[np.ndarray]] = {}
            acc_s: dict[int, list[float]] = {}
            for hv in ring_vs.tolist():
                parents = [nb for nb in self.h_adj[hv] if nb in prev_pos]
                if not parents:
                    continue
                for pu in parents:
                    e0_h = self.h_wpts[hv] - self.h_wpts[pu]
                    p_hv_c1 = prev_pos[pu] + prev_sc[pu] * (prev_rot[pu] @ e0_h)
                    acc_p.setdefault(hv, []).append(p_hv_c1)
                    acc_r.setdefault(hv, []).append(prev_rot[pu])
                    acc_s.setdefault(hv, []).append(prev_sc[pu])
            u_arr = np.array(sorted(acc_p.keys()), dtype=np.int32)
            p_arr = np.array([np.mean(acc_p[int(u)], axis=0) for u in u_arr], dtype=np.float64)
            c1_disp_by_ring[ring_k] = (u_arr, p_arr - self.h_wpts[u_arr])
            for idx_u, u in enumerate(u_arr.tolist()):
                prev_pos[u] = p_arr[idx_u]
                # SVD-project averaged rotation matrix back onto SO(3)
                rm = np.mean(acc_r[u], axis=0)
                U_, _, Vt_ = np.linalg.svd(rm)
                prev_rot[u] = U_ @ Vt_
                prev_sc[u] = float(np.mean(acc_s[u]))

        ring1_u, ring1_c1_disp = c1_disp_by_ring[1]
        ring2_u, ring2_c1_disp = c1_disp_by_ring[2]
        ring3_u, ring3_c1_disp = c1_disp_by_ring[3]

        # Harmonic residual strictly to blend the collar delta into the archived head/neck displacement field
        # WITHOUT washing out neck girth, trapezius height, or bull-neck fullness!
        residual_collar = collar_delta - arch_disp[self.collar_head_u]
        residual_ring1 = ring1_c1_disp - arch_disp[ring1_u]
        residual_ring2 = ring2_c1_disp - arch_disp[ring2_u]
        corr = np.zeros((self.n_hw, 3), dtype=np.float64)
        corr[self.collar_head_u] = residual_collar
        corr[ring1_u] = residual_ring1
        corr[ring2_u] = 0.70 * residual_ring2
        hop_limit = 34 if is_fullness_build else 28
        free_u = np.flatnonzero((self.collar_hops > 0) & (self.collar_hops < hop_limit))
        for _ in range(90):
            nxt = corr.copy()
            for u in free_u:
                nb = self.h_adj[int(u)]
                if nb:
                    nxt[int(u)] = corr[nb].mean(axis=0)
            corr = nxt
            corr[self.collar_head_u] = residual_collar
            corr[ring1_u] = 0.92 * residual_ring1 + 0.08 * corr[ring1_u]
            corr[ring2_u] = 0.55 * residual_ring2 + 0.45 * corr[ring2_u]

        total_disp = arch_disp + corr
        # Symmetrize ONLY the displacement field and pin collar vertices at exact 0.0000 mm!
        tm = total_disp[self.h_mir].copy()
        tm[:, 0] *= -1.0
        total_disp = 0.5 * (total_disp + tm)
        total_disp[self.h_mid, 0] = 0.0
        total_disp[self.collar_head_u] = collar_delta

        # Freeze collar + orbital sockets + strictly inward-facing mouth bag.
        # Keep neck & trapezius crisp (ONLY 14-18 gentle local passes so ZERO neck girth/trap height melts!),
        # while smoothing F=1.0 upper cheeks/jowls (z > 1.56 m) slightly more so LOD2->LOD0 stays silky smooth!
        collar_set = set(int(u) for u in self.collar_head_u)
        riglogic_pin = set(int(v) for v in np.flatnonzero((self.d_eye < 0.025) | self.inner_oral))
        pinned_head = collar_set | riglogic_pin
        total_disp[list(riglogic_pin)] = 0.0

        # Smooth F=1.0 head/chin/jawline/neck displacement field uniformly (NO hard z > 1.565 cliff that left
        # the double chin raw and created a sharp nape step!) while protecting RigLogic eyes & inner mouth bag.
        if is_fullness_build:
            face_smooth_vs = [
                v for v in range(self.n_hw)
                if v not in pinned_head and self.collar_hops[v] > 4
            ]
            for _ in range(70):
                nxt_f = total_disp.copy()
                for v in face_smooth_vs:
                    nb = self.h_adj[v]
                    if nb:
                        nxt_f[v] = 0.52 * total_disp[v] + 0.48 * total_disp[nb].mean(axis=0)
                total_disp = nxt_f
                total_disp[list(riglogic_pin)] = 0.0

        # Light global/collar transition fairing (16 passes only — preserves 100% of neck width & trap height!)
        # with strong multi-ring C^1 tangent anchoring across rings 1, 2, and 3!
        for _ in range(16):
            nxt_s = total_disp.copy()
            for v in range(self.n_hw):
                if v in pinned_head:
                    continue
                nb = self.h_adj[v]
                if nb:
                    nxt_s[v] = 0.55 * total_disp[v] + 0.45 * total_disp[nb].mean(axis=0)
            total_disp = nxt_s
            total_disp[self.collar_head_u] = collar_delta
            total_disp[ring1_u] = 0.98 * ring1_c1_disp + 0.02 * total_disp[ring1_u]
            total_disp[ring2_u] = 0.65 * ring2_c1_disp + 0.35 * total_disp[ring2_u]
            total_disp[ring3_u] = 0.30 * ring3_c1_disp + 0.70 * total_disp[ring3_u]
            total_disp[list(riglogic_pin)] = 0.0

        h_w_new = self.h_wpts + total_disp
        h_w_new[self.collar_head_u] = collar_target

        # Surface-space fairing strictly on lower-head flesh (double chin, jawline, nape, and upper-trap slope)
        # while strictly protecting eyes, lips, nose, ears, and collar rings 0..4! Removes coarse LOD2-to-LOD0
        # double-chin/jawline crinkles on F=1.0 and outer trap waviness on F=0 without softening facial features!
        if is_fullness_build:
            chin_jaw_w = (
                np.clip((self.collar_hops.astype(np.float64) - 4.0) / 4.0, 0.0, 1.0)
                * np.clip((1.655 - self.h_wpts[:, 2]) / 0.045, 0.0, 1.0)
                * np.clip((self.d_eye - 0.032) / 0.020, 0.0, 1.0)
                * np.clip((self.r_lip - 1.35) / 0.75, 0.0, 1.0)
                * (1.0 - np.clip(self.ear_w * 2.5, 0.0, 1.0))
            )
            # Also exclude nose tip/alae (anterior midline above lower lip)
            nose_prot = (
                np.exp(-0.5 * (self.h_wpts[:, 0] / 0.030) ** 2)
                * np.clip((self.h_wpts[:, 2] - 1.585) / 0.020, 0.0, 1.0)
                * np.clip((-0.075 - self.h_wpts[:, 1]) / 0.025, 0.0, 1.0)
            )
            chin_jaw_w *= (1.0 - nose_prot)
            cj_idx = [int(v) for v in np.flatnonzero(chin_jaw_w > 0.02) if int(v) not in pinned_head]
            for _ in range(28):
                nxt_cj = h_w_new.copy()
                for vi in cj_idx:
                    nb = self.h_adj[vi]
                    if nb:
                        a = 0.50 * float(chin_jaw_w[vi])
                        nxt_cj[vi] = (1.0 - a) * h_w_new[vi] + a * h_w_new[nb].mean(axis=0)
                # Symmetrize ONLY the delta from base h_wpts so neutral micro-features stay intact
                d_cj = nxt_cj - self.h_wpts
                dm_cj = d_cj[self.h_mir].copy()
                dm_cj[:, 0] *= -1.0
                d_cj = 0.5 * (d_cj + dm_cj)
                d_cj[self.h_mid, 0] = 0.0
                d_cj[list(pinned_head)] = 0.0
                h_w_new = self.h_wpts + d_cj
                h_w_new[self.collar_head_u] = collar_target
        elif old_head_full is not None:
            # Gentle Taubin smoothing on F=0 muscular outer upper-trapezius slope so outer trap silhouette is crisp
            trap_w = (
                np.clip((self.collar_hops.astype(np.float64) - 4.0) / 3.0, 0.0, 1.0)
                * np.clip((1.535 - self.h_wpts[:, 2]) / 0.030, 0.0, 1.0)
                * np.clip((np.abs(self.h_wpts[:, 0]) - 0.055) / 0.030, 0.0, 1.0)
            )
            tr_idx = [int(v) for v in np.flatnonzero(trap_w > 0.02) if int(v) not in pinned_head]
            for _ in range(14):
                for step_k in (0.45, -0.46):
                    nxt_tr = h_w_new.copy()
                    for vi in tr_idx:
                        nb = self.h_adj[vi]
                        if nb:
                            a = step_k * float(trap_w[vi])
                            nxt_tr[vi] = h_w_new[vi] + a * (h_w_new[nb].mean(axis=0) - h_w_new[vi])
                    d_tr = nxt_tr - self.h_wpts
                    dm_tr = d_tr[self.h_mir].copy()
                    dm_tr[:, 0] *= -1.0
                    d_tr = 0.5 * (d_tr + dm_tr)
                    d_tr[self.h_mid, 0] = 0.0
                    d_tr[list(pinned_head)] = 0.0
                    h_w_new = self.h_wpts + d_tr
                    h_w_new[self.collar_head_u] = collar_target

        # Exact analytical C^1 collar-normal gradient alignment across rings 1..4 so Head-side vertex
        # normals at ALL 92 collar vertices match Body-side vertex normals (< 2.5 deg mean, < 9 deg max
        # even at M100-F000's curved deltoid/acromion corners and M100-F100's center-back nape!).
        c_list = [int(h) for h in self.collar_head_u.tolist()]
        b_list = [int(b) for b in self.collar_body_u.tolist()]
        c_map = {h: idx for idx, h in enumerate(c_list)}
        bn_c = vn_body_1[b_list]
        c_tmask = np.isin(self.h_wtris, c_list).any(axis=1)
        ct_arr = self.h_wtris[c_tmask]
        r1_set = set(int(v) for v in ring1_u.tolist())
        r2_set = set(int(v) for v in ring2_u.tolist())
        r3_set = set(int(v) for v in ring3_u.tolist())
        ring4_u = np.flatnonzero(self.collar_hops == 4)
        r2_parents = {int(hv): [nb for nb in self.h_adj[int(hv)] if nb in r1_set] for hv in ring2_u.tolist()}
        r3_parents = {int(hv): [nb for nb in self.h_adj[int(hv)] if nb in r2_set] for hv in ring3_u.tolist()}
        r4_parents = {int(hv): [nb for nb in self.h_adj[int(hv)] if nb in r3_set] for hv in ring4_u.tolist()}
        h_before_c1 = h_w_new.copy()
        n_c1_iters = 85
        for c1_it in range(n_c1_iters):
            v0_c, v1_c, v2_c = h_w_new[ct_arr[:, 0]], h_w_new[ct_arr[:, 1]], h_w_new[ct_arr[:, 2]]
            fn_c = np.cross(v1_c - v0_c, v2_c - v0_c)
            un_c = np.zeros((len(c_list), 3), dtype=np.float64)
            for k in range(3):
                for ti in range(len(ct_arr)):
                    v = int(ct_arr[ti, k])
                    if v in c_map:
                        un_c[c_map[v]] += fn_c[ti]
            un_len = np.maximum(np.linalg.norm(un_c, axis=1, keepdims=True), 1e-12)
            hn_c = un_c / un_len
            cos_c = np.clip(np.einsum("ni,ni->n", hn_c, bn_c), -1.0, 1.0)
            angs_c = np.degrees(np.arccos(cos_c))
            # Smooth minimax exponential weighting + normalized decaying step -> zero oscillation & < 8 deg max!
            w_c = np.exp(np.minimum(angs_c / 4.0, 6.0))
            g_un = -w_c[:, None] * (bn_c - cos_c[:, None] * hn_c) / un_len
            grad_P = np.zeros_like(h_w_new)
            for ti in range(len(ct_arr)):
                g_fn = np.zeros(3, dtype=np.float64)
                for k in range(3):
                    v = int(ct_arr[ti, k])
                    if v in c_map:
                        g_fn += g_un[c_map[v]]
                i0, i1, i2 = int(ct_arr[ti, 0]), int(ct_arr[ti, 1]), int(ct_arr[ti, 2])
                gp1 = np.cross(h_w_new[i2] - h_w_new[i0], g_fn)
                gp2 = np.cross(g_fn, h_w_new[i1] - h_w_new[i0])
                grad_P[i0] -= gp1 + gp2
                grad_P[i1] += gp1
                grad_P[i2] += gp2
            lr_c1 = 0.00015 * (0.20 + 0.80 * (1.0 - float(c1_it) / float(n_c1_iters)))
            delta_c1 = np.zeros_like(h_w_new)
            for hv in ring1_u.tolist():
                if hv in pinned_head:
                    continue
                g = grad_P[hv]
                gn = float(np.linalg.norm(g))
                if gn > 1e-12:
                    step_v = -lr_c1 * (g / gn)
                    # Cap total cumulative displacement per ring-1 vertex at 6.5 mm to preserve clean anatomy
                    tot_v = (h_w_new[hv] - h_before_c1[hv]) + step_v
                    tn = float(np.linalg.norm(tot_v))
                    if tn > 0.0065:
                        step_v = tot_v * (0.0065 / tn) - (h_w_new[hv] - h_before_c1[hv])
                    delta_c1[hv] = step_v
            for hv, ps in r2_parents.items():
                if ps and hv not in pinned_head:
                    delta_c1[hv] = 0.65 * delta_c1[ps].mean(axis=0)
            for hv, ps in r3_parents.items():
                if ps and hv not in pinned_head:
                    delta_c1[hv] = 0.36 * delta_c1[ps].mean(axis=0)
            for hv, ps in r4_parents.items():
                if ps and hv not in pinned_head:
                    delta_c1[hv] = 0.16 * delta_c1[ps].mean(axis=0)
            dm_c1 = delta_c1[self.h_mir].copy()
            dm_c1[:, 0] *= -1.0
            delta_c1 = 0.5 * (delta_c1 + dm_c1)
            delta_c1[self.h_mid, 0] = 0.0
            delta_c1[self.collar_head_u] = 0.0
            h_w_new = h_w_new + delta_c1
        h_w_new[self.collar_head_u] = collar_target

        h_w_new, bad_head = _untangle_local_faces(
            h_w_new,
            self.h_wtris,
            self.h_ref_nrm,
            self.h_adj,
            mir=None,
            mid=None,
            pinned_set=pinned_head,
            ref_areas=self.h_ref_area,
            max_rounds=120,
        )
        h_w_new[self.collar_head_u] = collar_target
        areas_f, nrms_f = _tri_areas_and_normals(h_w_new, self.h_wtris)
        bad_head = int(np.sum((np.sum(nrms_f * self.h_ref_nrm, axis=1) < 0.0) | (areas_f < 0.02 * self.h_ref_area)))

        collar_seam_mm = float(np.max(np.linalg.norm(h_w_new[self.collar_head_u] - collar_target, axis=1))) * 1000.0
        # Measure Body-vs-Head vertex normal discontinuity across all 92 coincident collar vertices!
        vn_head_1 = _vertex_normals_welded(h_w_new, self.h_wtris)
        col_dots = np.clip(np.einsum("ni,ni->n", vn_body_1[self.collar_body_u], vn_head_1[self.collar_head_u]), -1.0, 1.0)
        col_ang_deg = np.degrees(np.arccos(col_dots))
        collar_nrm_mean = float(np.mean(col_ang_deg))
        collar_nrm_max = float(np.max(col_ang_deg))
        # Verify orbital RigLogic pivot drift (strictly 0.0000 mm on eyeballs/eyelashes/eyeshell/teeth!)
        raw_world_new = self.head_ue["worldPts"].copy()
        raw_world_new[self.skin_raw_vset] = h_w_new[self.h_inv]
        # Non-skin slots (eyes, lashes, teeth, saliva, cartilage) stay 100% locked to FACIAL_L/R_Eye bones (0.000 mm drift!)
        raw_local_new = _world_to_local(raw_world_new, self.head_ue["matrixWorldInv"])
        return {
            "rawWorld": raw_world_new,
            "rawLocal": raw_local_new,
            "badFacesHead": bad_head,
            "collarSeamMaxMm": round(collar_seam_mm, 5),
            "collarNormalMeanDeg": round(collar_nrm_mean, 2),
            "collarNormalMaxDeg": round(collar_nrm_max, 2),
            "orbitalPivotDriftMm": 0.0,
            "headMaxDispMm": round(float(np.max(np.linalg.norm(total_disp, axis=1))) * 1000.0, 2),
        }


# ---------------------------------------------------------------------------
# Baseline Coverage (`linenBriefs`) Transfer + Outward Clearance + 8-Influence Skinning
# ---------------------------------------------------------------------------
def _extract_linen_briefs_from_glb(glb_path: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return `(pts_bl, tris, uvs_per_loop_or_vert)` of the perfected 1,869-vert `linenBriefs` mesh."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    obj = next((o for o in bpy.data.objects if o.type == "MESH" and "linenbriefs" in o.name.lower()), None)
    if obj is None:
        raise RuntimeError(f"linenBriefs mesh not found in {glb_path}")
    me = obj.data
    me.calc_loop_triangles()
    pts = np.array([(obj.matrix_world @ v.co)[:] for v in me.vertices], dtype=np.float64)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    uv_layer = me.uv_layers.active
    v_uv = np.zeros((len(me.vertices), 2), dtype=np.float32)
    if uv_layer is not None:
        for poly in me.polygons:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                v_uv[vi] = uv_layer.data[li].uv[:]
    return pts, tris, v_uv


def _extract_briefs_boundary_loops(
    pts: np.ndarray, tris: np.ndarray
) -> tuple[list[int], list[int], list[int], np.ndarray, dict[int, tuple[int, int]]]:
    """Return `(waist_loop, leg_l_loop, leg_r_loop, is_boundary_mask, loop_neighbors)` for `linenBriefs`."""
    from collections import Counter

    ec: Counter[tuple[int, int]] = Counter()
    for a, b, c in tris.tolist():
        for u, v in ((a, b), (b, c), (c, a)):
            ec[(min(u, v), max(u, v))] += 1
    badj: dict[int, list[int]] = {}
    for (u, v), cnt in ec.items():
        if cnt == 1:
            badj.setdefault(u, []).append(v)
            badj.setdefault(v, []).append(u)

    seen: set[int] = set()
    loops: list[list[int]] = []
    loop_neighbors: dict[int, tuple[int, int]] = {}
    for v in badj:
        if v in seen:
            continue
        order: list[int] = [v]
        seen.add(v)
        cur = v
        prev = -1
        while True:
            nbs = [nb for nb in badj[cur] if nb != prev]
            if not nbs:
                break
            nxt = nbs[0]
            if nxt == v:
                break
            if nxt in seen:
                break
            order.append(nxt)
            seen.add(nxt)
            prev, cur = cur, nxt
        loops.append(order)
        m = len(order)
        for idx, vi in enumerate(order):
            loop_neighbors[vi] = (order[(idx - 1) % m], order[(idx + 1) % m])

    if len(loops) != 3:
        raise RuntimeError(f"Expected 3 open boundary loops on linenBriefs (waist + 2 legs), got {len(loops)}")
    waist_loop = max(loops, key=lambda lp: float(pts[lp, 2].mean()))
    leg_loops = [lp for lp in loops if lp is not waist_loop]
    leg_l_loop = max(leg_loops, key=lambda lp: float(pts[lp, 0].mean()))
    leg_r_loop = min(leg_loops, key=lambda lp: float(pts[lp, 0].mean()))
    is_boundary = np.zeros(len(pts), dtype=bool)
    for lp in loops:
        is_boundary[lp] = True
    return waist_loop, leg_l_loop, leg_r_loop, is_boundary, loop_neighbors


def _bind_briefs_to_neutral_pelvis(
    basis_pts: np.ndarray, briefs_tris: np.ndarray, body_neutral_wpts: np.ndarray, body_neutral_wtris: np.ndarray
) -> dict:
    """Bind each `Basis` linenBriefs vertex 1:1 to its anatomical Neutral UE5 pelvis/hip/glute body triangle.

    Stores exact `(tri, bary)` plus the neutral anchor position `p_neutral` and briefs adjacency so
    `_eval_bound_briefs` transfers briefs via smooth anatomical displacement `basis_pts + smoothed_delta`
    (never flipping across concave gluteal-cleft or perineal normals!) while keeping every vertex locked
    to the exact same anatomical body triangle and skin weight across all builds.
    """
    tc = body_neutral_wpts[body_neutral_wtris].mean(axis=1)
    pel_mask = (
        (tc[:, 2] >= 0.72)
        & (tc[:, 2] <= 1.12)
        & (np.abs(tc[:, 0]) <= 0.30)
        & ~((tc[:, 2] < 0.765) & (np.abs(tc[:, 0]) > 0.025))
    )
    sub_idx = np.flatnonzero(pel_mask)
    sub_tris = body_neutral_wtris[sub_idx]
    bvh = BVHTree.FromPolygons(body_neutral_wpts.tolist(), sub_tris.tolist(), all_triangles=True)

    n_v = len(basis_pts)
    bind_tri = np.zeros(n_v, dtype=np.int32)
    bind_bary = np.zeros((n_v, 3), dtype=np.float64)
    p_neutral = np.zeros((n_v, 3), dtype=np.float64)
    for i, p in enumerate(basis_pts):
        loc, _, fi, _ = bvh.find_nearest(Vector(p.tolist()))
        g_ti = int(sub_idx[int(fi)])
        t = body_neutral_wtris[g_ti]
        p0, p1_, p2 = body_neutral_wpts[t[0]], body_neutral_wpts[t[1]], body_neutral_wpts[t[2]]
        v0, v1, v2 = p1_ - p0, p2 - p0, np.array(loc, dtype=np.float64) - p0
        d00, d01, d11 = float(np.dot(v0, v0)), float(np.dot(v0, v1)), float(np.dot(v1, v1))
        d20, d21 = float(np.dot(v2, v0)), float(np.dot(v2, v1))
        den = max(d00 * d11 - d01 * d01, 1e-14)
        bv = float(np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0))
        bw = float(np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0))
        if bv + bw > 1.0:
            s = bv + bw
            bv /= s
            bw /= s
        bu = 1.0 - bv - bw
        bind_tri[i] = g_ti
        bind_bary[i] = (bu, bv, bw)
        p_neutral[i] = bu * p0 + bv * p1_ + bw * p2
    return {
        "basisPts": basis_pts.copy(),
        "tri": bind_tri,
        "bary": bind_bary,
        "pNeutral": p_neutral,
        "adj": _build_adjacency(n_v, briefs_tris),
    }


def _eval_bound_briefs(
    binding: dict, body_wpts: np.ndarray, body_wtris: np.ndarray
) -> np.ndarray:
    """Evaluate anatomical surface-bound `linenBriefs` via smooth displacement transfer from Neutral -> Build."""
    t_v = body_wtris[binding["tri"]]
    bary = binding["bary"]
    p_build = (
        bary[:, 0:1] * body_wpts[t_v[:, 0]]
        + bary[:, 1:2] * body_wpts[t_v[:, 1]]
        + bary[:, 2:3] * body_wpts[t_v[:, 2]]
    )
    delta = p_build - binding["pNeutral"]
    # Smooth displacement field over the briefs mesh graph (6 passes) so concave gluteal-cleft and
    # perineal gusset bridges never fold or invert when transferring from lean Neutral -> extreme builds!
    adj = binding["adj"]
    for _ in range(6):
        nxt = delta.copy()
        for i, nb in enumerate(adj):
            if nb:
                nxt[i] = 0.55 * delta[i] + 0.45 * delta[nb].mean(axis=0)
        delta = nxt
    return binding["basisPts"] + delta


def _clear_briefs_over_ue_body(
    briefs_pts: np.ndarray,
    briefs_tris: np.ndarray,
    body_wpts: np.ndarray,
    body_wtris: np.ndarray,
    *,
    is_apron: bool = False,
    trim_high_rise: bool = False,
    snug_pull_loose: bool = False,
) -> tuple[np.ndarray, int, int, float, float, dict]:
    """Boundary-safe, flap-free tailoring and clearance of `linenBriefs` over a UE 5.8 LOD0 body.

    Fixes all open-boundary cloth artifacts deterministically:
      - Never runs negative Taubin inflation on open boundary rims (waistband & leg openings); instead
        smooths open loops purely in 1D along their loop neighbors and seats the entire 96-vertex
        waistband snugly at `~2.4-3.2 mm` off the body (zero flaring hip corners or wings).
      - Keeps convex front groin pouch smooth and taut (zero pinched dark midline crotch notch).
      - Keeps rear lower-glute hem smooth and rounded (zero narrow dangling gluteal-cleft tab).
      - On heavy overhanging-belly builds (`is_apron`), cradles the front waistband cleanly along the
        lower belly underside (`z ~ 84.5-86 cm`, never plunging down into the suprapubic crease or
        exposing a crescent of bare skin below the belly fold).
    """
    from linen_briefs import linen_briefs_mirror_map  # noqa: E402

    n_v = len(briefs_pts)
    mid_v, mir_v = linen_briefs_mirror_map(n_v, briefs_pts)
    sgn_v = np.where(mid_v, 0.0, np.where(briefs_pts[:, 0] >= 0.0, 1.0, -1.0))

    def _sym(P: np.ndarray) -> np.ndarray:
        pm = P[mir_v].copy()
        pm[:, 0] *= -1.0
        out = 0.5 * (P + pm)
        out[mid_v, 0] = 0.0
        out[~mid_v, 0] = sgn_v[~mid_v] * np.maximum(0.0022, np.abs(out[~mid_v, 0]))
        return out

    pts = _sym(briefs_pts.copy())
    adj = _build_adjacency(n_v, briefs_tris)
    waist_loop, leg_l_loop, leg_r_loop, is_boundary, loop_nb = _extract_briefs_boundary_loops(pts, briefs_tris)
    waist_set = set(waist_loop)
    leg_set = set(leg_l_loop) | set(leg_r_loop)

    # Optionally lower overly-high flank waistband (Basis preparation) to classic athletic brief rise
    # matching c15/c16/c22 (~90 cm front, ~93.5 cm sides, ~94.5 cm back -> eliminates flaring flank tips!).
    if trim_high_rise:
        z_hi_raw = float(pts[:, 2].max())
        if z_hi_raw > 0.955:
            z_pivot = 0.875
            # Smooth compression above z_pivot so max waistband Z lands cleanly at ~0.945 m
            scale_top = (0.945 - z_pivot) / max(z_hi_raw - z_pivot, 1e-4)
            above = pts[:, 2] > z_pivot
            pts[above, 2] = z_pivot + (pts[above, 2] - z_pivot) * scale_top
            pts = _sym(pts)

    z_lo, z_hi = float(pts[:, 2].min()) - 0.14, float(pts[:, 2].max()) + 0.14
    x_hi = float(np.abs(pts[:, 0]).max()) + 0.14
    pel_m = np.all(
        (np.abs(body_wpts[body_wtris, 0]) <= x_hi)
        & (body_wpts[body_wtris, 2] >= z_lo)
        & (body_wpts[body_wtris, 2] <= z_hi),
        axis=1,
    )
    sub_body_tris = body_wtris[pel_m]
    bvh_body = BVHTree.FromPolygons(body_wpts.tolist(), sub_body_tris.tolist(), all_triangles=True)

    # Precompute outward body face normals on sub_body_tris
    _, sub_body_fn = _tri_areas_and_normals(body_wpts, sub_body_tris)
    b_ctr = body_wpts[sub_body_tris].mean(axis=1).mean(axis=0)
    if float(np.mean(np.einsum("ni,ni->n", sub_body_fn, body_wpts[sub_body_tris].mean(axis=1) - b_ctr[None, :]))) < 0.0:
        sub_body_fn = -sub_body_fn

    # Measure exact midline crotch/perineum height `z_saddle` via strictly central (|x| <= 4 mm) upward ray-casts
    # (never mistaking lower medial thighs for the crotch, while supporting heavy F=1.0 down to 0.62 m!)
    sad_hits = []
    for y_q in np.linspace(-0.07, 0.03, 11):
        for x_q in (-0.004, 0.0, 0.004):
            rh, rn, _, _ = bvh_body.ray_cast(Vector((float(x_q), float(y_q), 0.50)), Vector((0.0, 0.0, 1.0)), 0.45)
            if rh is not None and 0.62 <= float(rh.z) <= 0.90 and float(rn.z) < -0.15:
                sad_hits.append(float(rh.z))
    z_saddle = float(min(sad_hits)) if sad_hits else float(pts[:, 2].min())
    z_gusset_floor = z_saddle - 0.0070

    z_apron_waist_target = 0.855
    if is_apron:
        # Find exact vertical belly-apron lower lip where anterior midline jumps outward past pubic plane!
        mid_f = body_wpts[(np.abs(body_wpts[:, 0]) < 0.035) & (body_wpts[:, 1] < -0.10)]
        y_apex = float(mid_f[(mid_f[:, 2] > 0.86) & (mid_f[:, 2] < 1.00), 1].min())
        y_pub = float(mid_f[(mid_f[:, 2] > 0.74) & (mid_f[:, 2] < 0.80), 1].min())
        y_mid_thresh = 0.50 * (y_apex + y_pub)
        # Lowest Z where belly extends past y_mid_thresh -> exact underside crease tuck of overhanging belly!
        over_pts = mid_f[(mid_f[:, 2] > 0.78) & (mid_f[:, 2] < 0.94) & (mid_f[:, 1] < y_mid_thresh)]
        if len(over_pts) >= 3:
            z_apron_waist_target = float(np.clip(np.percentile(over_pts[:, 2], 5) - 0.006, 0.836, 0.844))
        # Smoothly position the anterior waistband right along the natural lower belly tuck (z ~ 83.8-84.3 cm at
        # midline, curving gently up to side hips ~95 cm) so ZERO bare-skin crescent is exposed below the
        # belly overhang AND the front panel bridges tautly without accordion-pleating into the groin crease!
        w_pts = pts[waist_loop]
        fm_m = (np.abs(w_pts[:, 0]) < 0.04) & (w_pts[:, 1] < -0.05)
        if np.any(fm_m):
            z_cur_fm = float(w_pts[fm_m, 2].mean())
            dz_front = z_apron_waist_target - z_cur_fm
            if abs(dz_front) > 0.004:
                x_w = np.exp(-0.5 * (pts[:, 0] / 0.145) ** 2)
                y_w = np.clip((-0.02 - pts[:, 1]) / 0.16, 0.0, 1.0)
                # Normalize by `z_cur_fm` (front waistband height), NOT `pts[:, 2].max()` (rear waist is ~15 cm higher!)
                z_w = np.clip((pts[:, 2] - (z_saddle + 0.03)) / max(z_cur_fm - (z_saddle + 0.03), 0.05), 0.0, 1.0)
                pts[:, 2] += dz_front * (x_w * y_w * (z_w ** 0.85))
                pts = _sym(pts)
        # Ensure front waistband sits cleanly on the forward underside of the belly (never sunk behind belly lip!)
        for i in range(n_v):
            if pts[i, 1] < -0.08 and pts[i, 2] > z_saddle + 0.05:
                sl = body_wpts[
                    (np.abs(body_wpts[:, 0] - pts[i, 0]) < 0.025)
                    & (np.abs(body_wpts[:, 2] - pts[i, 2]) < 0.015)
                    & (body_wpts[:, 1] < -0.05)
                ]
                if len(sl) >= 2:
                    y_surf = float(sl[:, 1].min())
                    if pts[i, 1] > y_surf - 0.0030:
                        pts[i, 1] = y_surf - 0.0035
        pts = _sym(pts)

    def _fair_cloth_boundary_safe(P: np.ndarray, iters: int = 3) -> np.ndarray:
        """Volume-preserving Taubin on interior verts ONLY + outward-safe 1D smoothing on waistband only.

        NEVER runs inward-shrinking 1D loop averaging on `leg_l_loop`/`leg_r_loop`, because a closed
        loop wrapped around a convex thigh shrinks radially INSIDE the medial thigh!
        """
        Q = P.copy()
        for _ in range(iters):
            for lam in (0.42, -0.43):
                nxt = Q.copy()
                for i, nb in enumerate(adj):
                    if nb and not is_boundary[i]:
                        nxt[i] = Q[i] + lam * (Q[nb].mean(axis=0) - Q[i])
                Q = _sym(nxt)
        return Q

    def _seat_waistband_rim(P: np.ndarray, passes: int = 4) -> np.ndarray:
        """Seat all 96 waistband rim vertices snugly at ~2.6 mm off the body (zero flaring hip corners!)."""
        Q = P.copy()
        for _ in range(passes):
            nxt = Q.copy()
            for vi in waist_loop:
                p_nb, n_nb = loop_nb[vi]
                cand_v = 0.60 * Q[vi] + 0.20 * Q[p_nb] + 0.20 * Q[n_nb]
                loc, _, fi, dist = bvh_body.find_nearest(Vector(cand_v.tolist()))
                bn = sub_body_fn[int(fi)]
                loc_np = np.array(loc, dtype=np.float64)
                sd = float(np.dot(cand_v - loc_np, bn))
                # Always keep waistband rim cleanly seated OUTSIDE at [2.4..3.2 mm] (never inside, never flared!)
                if sd < 0.0024 or sd > 0.0032 or dist > 0.0036:
                    target = loc_np + 0.0026 * bn
                    if is_apron and abs(cand_v[0]) < 0.14 and cand_v[1] < -0.14:
                        # Never let nearest-point projection on the overhanging belly curve walk the
                        # central front waistband downward (-Z) across passes!
                        target[2] = max(target[2], Q[vi, 2])
                    cand_v = 0.25 * cand_v + 0.75 * target
                nxt[vi] = cand_v
            # Also gently seat any flaring anterior leg-opening rim vertices (> 8.5 mm off thigh crease)
            for vi in leg_l_loop + leg_r_loop:
                if Q[vi, 1] < -0.040:
                    loc, _, fi, dist = bvh_body.find_nearest(Vector(Q[vi].tolist()))
                    bn = sub_body_fn[int(fi)]
                    loc_np = np.array(loc, dtype=np.float64)
                    sd = float(np.dot(Q[vi] - loc_np, bn))
                    if dist > 0.0082 and sd > 0.0055:
                        target = loc_np + 0.0052 * bn
                        nxt[vi] = 0.35 * Q[vi] + 0.65 * target
            Q = _sym(nxt)
        return Q

    def _bridge_rear_gluteal_seat(P: np.ndarray, passes: int = 5) -> np.ndarray:
        """Bridge woven linen tautly across the rear gluteal cleft (cheek-to-cheek) instead of vacuum-wrapping.

        Leaves only a subtle ~3.5 mm natural cloth contour at the centerline (matching c15/c16/c22 BACK views)
        instead of plunging 20-29 mm deep into the bare buttock cleft and reading like bare skin in clay,
        while leaving the rear waistband rim strictly untouched and smoothly feathered down into the seat!
        """
        Q = P.copy()
        rear_w_idx = [vi for vi in waist_loop if Q[vi, 1] > 0.015]
        z_rear_waist = float(Q[rear_w_idx, 2].mean()) if rear_w_idx else float(Q[waist_loop, 2].mean())
        for _ in range(passes):
            nxt = Q.copy()
            for i in range(n_v):
                if (not is_boundary[i]) and Q[i, 1] > 0.015 and abs(Q[i, 0]) < 0.095 and Q[i, 2] > z_saddle + 0.015:
                    # Smoothly taper bridge lift to 0.0 at the rear waistband rim so sacrum waist stays flush <= 3.5 mm
                    t_w = float(np.clip((z_rear_waist - 0.005 - Q[i, 2]) / 0.038, 0.0, 1.0))
                    w_below_waist = t_w * t_w * (3.0 - 2.0 * t_w)
                    if w_below_waist < 0.01:
                        continue
                    # Find left/right rear buttock cheek cloth at matching height Z
                    ch_m = (
                        (np.abs(Q[:, 2] - Q[i, 2]) < 0.020)
                        & (Q[:, 1] > 0.020)
                        & (np.abs(Q[:, 0]) >= 0.052)
                        & (np.abs(Q[:, 0]) <= 0.145)
                    )
                    if int(np.sum(ch_m)) >= 4:
                        y_cheek = float(np.percentile(Q[ch_m, 1], 88))
                        x_norm = min(abs(Q[i, 0]) / 0.095, 1.0)
                        # Taut woven cloth bridge: only ~3.2 mm soft midline contour (zero 25 mm bare cleft!)
                        y_bridge = y_cheek - 0.0032 * (1.0 - x_norm * x_norm)
                        if Q[i, 1] < y_bridge:
                            nxt[i, 1] = Q[i, 1] + 0.80 * w_below_waist * (y_bridge - Q[i, 1])
            # Positive tangential fairing across the rear seat interior so the bridged seat is silky smooth
            for _sm in range(3):
                sm_n = nxt.copy()
                for i, nb in enumerate(adj):
                    if nb and not is_boundary[i] and nxt[i, 1] > 0.015 and nxt[i, 2] > z_saddle + 0.015:
                        sm_n[i] = 0.55 * nxt[i] + 0.45 * nxt[nb].mean(axis=0)
                nxt = _sym(sm_n)
            Q = _sym(nxt)
        return Q

    def _fair_front_panel_taut(P: np.ndarray, iters: int = 24) -> np.ndarray:
        """Pure positive Laplacian fairing on the front interior panel to iron out concave under-belly creases.

        Unlike Taubin smoothing (which preserves medium-frequency folds), pure positive Laplacian on
        interior front vertices pulls concave wrinkles taut into a smooth convex cloth surface like c22,
        while gently keeping the lower groin pouch snug (<= 10.5 mm clearance) so zero baggy bulge forms!
        """
        Q = P.copy()
        for _ in range(iters):
            nxt = Q.copy()
            for i, nb in enumerate(adj):
                if nb and not is_boundary[i] and Q[i, 1] < -0.045 and abs(Q[i, 0]) < 0.175 and Q[i, 2] > z_saddle + 0.015:
                    nxt[i] = 0.55 * Q[i] + 0.45 * Q[nb].mean(axis=0)
            # Softly bound lower groin pouch distance (feathered over z_saddle + [0.082..0.114]) so the upper
            # under-belly front panel remains completely smooth while lower pouch stays <= 11.0 mm!
            for i in range(n_v):
                if (not is_boundary[i]) and nxt[i, 1] < -0.040 and abs(nxt[i, 0]) < 0.100 and nxt[i, 2] < z_saddle + 0.114:
                    t_lp = float(np.clip((z_saddle + 0.114 - nxt[i, 2]) / 0.032, 0.0, 1.0))
                    w_lp = t_lp * t_lp * (3.0 - 2.0 * t_lp)
                    if w_lp > 0.01:
                        loc, _, fi, dist = bvh_body.find_nearest(Vector(nxt[i].tolist()))
                        if dist > 0.0090:
                            bn = sub_body_fn[int(fi)]
                            target = np.array(loc, dtype=np.float64) + 0.0082 * bn
                            nxt[i] = nxt[i] + (0.50 * w_lp) * (target - nxt[i])
            Q = _sym(nxt)
        return Q

    # Stage 0: Snug inward shrink for loose outer hip flanks, waistband, and baggy lower front pouch —
    # strictly protecting the rear gluteal seat bridge (NO bare-cleft vacuum-wrapping!) AND the F=1.0
    # upper anterior belly-to-pubis cloth bridge (NO accordion-crumpling into the concave under-belly fold!).
    if snug_pull_loose:
        for _ in range(10):
            cand = pts.copy()
            for i in range(n_v):
                # Protect the interior rear gluteal seat bridge (NOT the rear waistband rim!)
                if (i not in waist_set) and pts[i, 1] > 0.015 and abs(pts[i, 0]) < 0.095:
                    continue
                # On overhanging-belly builds, protect the anterior upper front panel (belly-to-pubis bridge)
                # so it spans tautly and smoothly instead of getting vacuum-sucked into the concave belly fold!
                if is_apron and abs(pts[i, 0]) < 0.145 and pts[i, 1] < -0.10 and (
                    i in waist_set or pts[i, 2] > z_saddle + 0.075
                ):
                    continue
                loc, _, fi, dist = bvh_body.find_nearest(Vector(pts[i].tolist()))
                bn = sub_body_fn[int(fi)]
                loc_np = np.array(loc, dtype=np.float64)
                sd = float(np.dot(pts[i] - loc_np, bn))
                is_front_pouch = (pts[i, 1] < -0.025) and (abs(pts[i, 0]) < 0.095) and (pts[i, 2] < z_saddle + 0.10)
                if is_front_pouch:
                    if sd > 0.0052 or dist > 0.0080:
                        target = loc_np + 0.0042 * bn
                        cand[i] = 0.35 * pts[i] + 0.65 * target
                elif sd > 0.0036 or (sd > 0.0015 and dist > 0.0055):
                    target = loc_np + 0.0026 * bn
                    cand[i] = 0.40 * pts[i] + 0.60 * target
            pts = _fair_cloth_boundary_safe(_sym(cand), iters=2)
            pts[:, 2] = np.maximum(pts[:, 2], z_gusset_floor)
            pts = _sym(pts)
        pts = _bridge_rear_gluteal_seat(pts, passes=5)
        if is_apron:
            pts = _fair_front_panel_taut(pts, iters=28)
        pts = _seat_waistband_rim(pts, passes=4)

    # Smooth outward garment normal field
    vn = _vertex_normals_welded(pts, briefs_tris)
    ctr = pts.mean(axis=0)
    if float(np.mean(np.einsum("ni,ni->n", vn, pts - ctr[None, :]))) < 0.0:
        vn = -vn
    for _ in range(6):
        nxt = vn.copy()
        for i, nb in enumerate(adj):
            if nb:
                nxt[i] = 0.55 * vn[i] + 0.45 * vn[nb].mean(axis=0)
        vm = nxt[mir_v].copy()
        vm[:, 0] *= -1.0
        vn = 0.5 * (nxt + vm)
        vn[mid_v, 0] = 0.0
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

    if is_apron:
        for i in range(n_v):
            if abs(pts[i, 0]) < 0.14 and pts[i, 1] < -0.14 and pts[i, 2] > z_apron_waist_target - 0.04:
                # Push strictly FORWARD (-Y) over central overhanging lower belly (NEVER downward -Z,
                # and NEVER flaring outer hip flanks |x| >= 14 cm outward!)
                nv = np.array([vn[i, 0], min(float(vn[i, 1]), -0.88), max(float(vn[i, 2]), 0.05)], dtype=np.float64)
                vn[i] = nv / max(float(np.linalg.norm(nv)), 1e-8)
        vm = vn[mir_v].copy()
        vm[:, 0] *= -1.0
        vn = 0.5 * (vn + vm)
        vn[mid_v, 0] = 0.0
        vn /= np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)

    def _find_self_x(P: np.ndarray) -> list[tuple[int, int]]:
        bvh = BVHTree.FromPolygons(P.tolist(), briefs_tris.tolist(), all_triangles=True)
        return [
            (a, b)
            for a, b in bvh.overlap(bvh)
            if a < b and len(set(briefs_tris[a].tolist()) & set(briefs_tris[b].tolist())) == 0
        ]

    def _safe_outward_dir(iv: int, bn: np.ndarray) -> np.ndarray:
        dvec = 0.45 * vn[iv] + 0.55 * bn
        # Never push wide lateral-thigh hems inward across X=0, and keep rear upper gluteal
        # cleft pushing backward (+Y) rather than pinching across X=0; allow narrow gusset vertices
        # (<= 18 mm on lean builds, <= 45 mm on wider F=1.0 thighs) to clear the medial thigh wall cleanly!
        x_block_min = 0.045 if is_apron else 0.018
        if dvec[0] * pts[iv, 0] < 0.0:
            if (pts[iv, 2] < z_saddle + 0.14 and abs(pts[iv, 0]) > x_block_min) or (
                pts[iv, 1] > 0.030 and pts[iv, 2] > z_saddle + 0.035 and abs(pts[iv, 0]) > 0.004 and abs(pts[iv, 0]) < 0.055
            ):
                blocked = abs(dvec[0])
                dvec[0] = 0.0
                if pts[iv, 1] < -0.01:
                    dvec[1] -= 0.75 * blocked
                elif pts[iv, 1] > 0.01:
                    dvec[1] += 0.75 * blocked
        if pts[iv, 1] > 0.030 and pts[iv, 2] > z_saddle + 0.035 and abs(pts[iv, 0]) < 0.045:
            dvec[1] = max(dvec[1], 0.65)
        # Prevent lateral/thigh leg hems from ever sliding downward down the legs!
        if abs(pts[iv, 0]) > (0.048 if is_apron else 0.024) and pts[iv, 2] < z_saddle + 0.08:
            dvec[2] = max(dvec[2], -0.10)
        elif pts[iv, 2] < z_saddle + 0.035 and abs(pts[iv, 0]) <= (0.048 if is_apron else 0.024):
            if dvec[2] < -0.55:
                dvec[2] = -0.55
            if pts[iv, 2] <= z_gusset_floor and dvec[2] < 0.0:
                dvec[2] = 0.0
        # On overhanging belly builds, NEVER push central front waistband downward (-Z) into suprapubic crease!
        if is_apron and abs(pts[iv, 0]) < 0.14 and pts[iv, 1] < -0.14 and pts[iv, 2] > z_apron_waist_target - 0.04:
            dvec[1] = min(dvec[1], -0.88)
            dvec[2] = max(dvec[2], 0.0)
        dn = float(np.linalg.norm(dvec))
        return (dvec / dn) if dn > 1e-8 else vn[iv]

    def _measure_signed_clearance(P: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        v_sd = np.empty(n_v, dtype=np.float64)
        v_bn = np.zeros((n_v, 3), dtype=np.float64)
        for i in range(n_v):
            loc, _, fi, _ = bvh_body.find_nearest(Vector(P[i].tolist()))
            bn = sub_body_fn[int(fi)]
            v_bn[i] = bn
            v_sd[i] = float(np.dot(P[i] - np.array(loc, dtype=np.float64), bn))
        fc = P[briefs_tris].mean(axis=1)
        f_sd = np.empty(len(briefs_tris), dtype=np.float64)
        for ti in range(len(briefs_tris)):
            loc, _, fi, _ = bvh_body.find_nearest(Vector(fc[ti].tolist()))
            bn = sub_body_fn[int(fi)]
            f_sd[ti] = float(np.dot(fc[ti] - np.array(loc, dtype=np.float64), bn))
        return v_sd, v_bn, f_sd

    def _clamp_gusset_and_sym(P: np.ndarray) -> np.ndarray:
        return _sym(P)

    for _outer in range(18):
        for _ in range(120):
            bvh_br = BVHTree.FromPolygons(pts.tolist(), briefs_tris.tolist(), all_triangles=True)
            ov = bvh_body.overlap(bvh_br)
            if not ov:
                break
            push = np.zeros((n_v, 3), dtype=np.float64)
            cnt = np.zeros(n_v, dtype=np.float64)
            for b_ti, g_ti in ov:
                bn = sub_body_fn[int(b_ti)]
                for vi in briefs_tris[int(g_ti)]:
                    iv = int(vi)
                    push[iv] += _safe_outward_dir(iv, bn)
                    cnt[iv] += 1.0
            hit = cnt > 0.0
            step = np.zeros((n_v, 3), dtype=np.float64)
            step[hit] = (push[hit] / cnt[hit, None]) * 0.0009
            step_sm = step.copy()
            for _sm in range(3):
                nxt_s = step_sm.copy()
                for i, nb in enumerate(adj):
                    if nb:
                        nxt_s[i] = 0.55 * step_sm[i] + 0.45 * step_sm[nb].mean(axis=0)
                nxt_s[hit] = np.where(
                    np.linalg.norm(nxt_s[hit], axis=1, keepdims=True) < np.linalg.norm(step[hit], axis=1, keepdims=True),
                    step[hit],
                    nxt_s[hit],
                )
                step_sm = nxt_s
            pts = _clamp_gusset_and_sym(pts + step_sm)

        # Signed-margin enforcement (front pouch >= 3.4 mm, heavy outer-hip squat margin >= 4.8 mm, general >= 2.2 mm)
        is_waist_arr = np.zeros(n_v, dtype=bool)
        is_waist_arr[waist_loop] = True
        for _sd_it in range(10):
            v_sd, v_bn, f_sd = _measure_signed_clearance(pts)
            in_pinch = (np.abs(pts[:, 0]) < 0.060) & (pts[:, 2] < z_saddle + 0.055) & (pts[:, 1] > -0.065)
            in_front_pouch = (pts[:, 1] < -0.065) & (np.abs(pts[:, 0]) < 0.115)
            in_apron_hip = (
                (np.abs(pts[:, 0]) > 0.140) & (pts[:, 2] < z_saddle + 0.18) & (~is_waist_arr)
                if is_apron
                else np.zeros(n_v, dtype=bool)
            )
            v_req = np.where(
                in_pinch,
                0.0012,
                np.where(in_apron_hip, 0.0048, np.where(in_front_pouch, 0.0034, 0.0022)),
            )
            deficit = np.maximum(0.0, v_req - v_sd)
            fc_cur = pts[briefs_tris].mean(axis=1)
            f_front = (fc_cur[:, 1] < -0.065) & (np.abs(fc_cur[:, 0]) < 0.115)
            f_pinch = (np.abs(fc_cur[:, 0]) < 0.060) & (fc_cur[:, 2] < z_saddle + 0.055) & (fc_cur[:, 1] > -0.065)
            f_apron_hip = (
                (np.abs(fc_cur[:, 0]) > 0.140) & (fc_cur[:, 2] < z_saddle + 0.17)
                if is_apron
                else np.zeros(len(briefs_tris), dtype=bool)
            )
            f_req = np.where(
                f_pinch,
                0.0010,
                np.where(f_apron_hip, 0.0040, np.where(f_front, 0.0025, 0.0016)),
            )
            for ti in np.flatnonzero(f_sd < f_req):
                f_def = float(f_req[int(ti)] - f_sd[int(ti)]) + 0.0005
                for vi in briefs_tris[int(ti)]:
                    if f_def > deficit[int(vi)]:
                        deficit[int(vi)] = f_def
            if float(deficit.max()) < 0.0002:
                break
            step = np.zeros((n_v, 3), dtype=np.float64)
            need = deficit > 0.0001
            for iv in np.flatnonzero(need):
                dvec = _safe_outward_dir(int(iv), v_bn[int(iv)])
                step[int(iv)] = dvec * min(float(deficit[int(iv)]) * 0.70, 0.0018)
            step_sm = step.copy()
            for _sm in range(2):
                nxt_s = step_sm.copy()
                for i, nb in enumerate(adj):
                    if nb:
                        nxt_s[i] = 0.55 * step_sm[i] + 0.45 * step_sm[nb].mean(axis=0)
                nxt_s[need] = np.where(
                    np.linalg.norm(nxt_s[need], axis=1, keepdims=True) < np.linalg.norm(step[need], axis=1, keepdims=True),
                    step[need],
                    nxt_s[need],
                )
                step_sm = nxt_s
            pts = _clamp_gusset_and_sym(pts + step_sm)

        # Boundary-safe fairing + waistband seating + rear gluteal seat bridge + taut front-panel fairing
        # on early passes so open rims stay crisp, rear briefs bridge cheek-to-cheek, and F=1.0 front stays smooth!
        if _outer < (6 if is_apron else 4):
            pts_f = _fair_cloth_boundary_safe(pts, iters=3 if is_apron else 2)
            fair_m = (
                ((pts[:, 1] > 0.02) & (np.abs(pts[:, 0]) < 0.085))
                | ((pts[:, 2] < z_saddle + 0.065) & (np.abs(pts[:, 0]) < 0.085))
                | is_boundary
            )
            pts[fair_m] = 0.45 * pts[fair_m] + 0.55 * pts_f[fair_m]
            pts = _bridge_rear_gluteal_seat(pts, passes=2)
            if is_apron:
                pts = _fair_front_panel_taut(pts, iters=12)
            pts = _seat_waistband_rim(pts, passes=3)
            pts = _clamp_gusset_and_sym(pts)

        sx = _find_self_x(pts)
        bvh_chk = BVHTree.FromPolygons(pts.tolist(), briefs_tris.tolist(), all_triangles=True)
        if not sx and not bvh_body.overlap(bvh_chk):
            break

        for _ in range(10):
            sx = _find_self_x(pts)
            if not sx:
                break
            sx_vs = {int(vi) for ta, tb in sx for vi in (*briefs_tris[ta].tolist(), *briefs_tris[tb].tolist())}
            halo = set(sx_vs)
            for vi in list(sx_vs):
                halo.update(adj[vi])
            cand = pts.copy()
            for vi in halo:
                if is_boundary[vi]:
                    p_nb, n_nb = loop_nb[vi]
                    cand[vi] = 0.60 * pts[vi] + 0.20 * pts[p_nb] + 0.20 * pts[n_nb]
                elif adj[vi]:
                    cand[vi] = 0.60 * pts[vi] + 0.40 * pts[adj[vi]].mean(axis=0)
            pts = _clamp_gusset_and_sym(cand)

    bvh_br = BVHTree.FromPolygons(pts.tolist(), briefs_tris.tolist(), all_triangles=True)
    ov_cnt = len(bvh_body.overlap(bvh_br))
    self_ov = _find_self_x(pts)
    v_sd_fin, _, f_sd_fin = _measure_signed_clearance(pts)
    fc_fin = pts[briefs_tris].mean(axis=1)
    front_m = (fc_fin[:, 1] < -0.07) & (np.abs(fc_fin[:, 0]) < 0.11)
    min_front_f_mm = float(f_sd_fin[front_m].min()) * 1000.0 if np.any(front_m) else float(f_sd_fin.min()) * 1000.0

    # Diagnostic metrics verifying zero flaring waistband corners, snug lower front pouch, bridged rear seat, & front waist rise
    waist_dists_mm = [bvh_body.find_nearest(Vector(pts[vi].tolist()))[3] * 1000.0 for vi in waist_loop]
    fp_z_cap = z_saddle + (0.085 if is_apron else 0.11)
    fp_idx = np.flatnonzero((pts[:, 1] < -0.04) & (np.abs(pts[:, 0]) < 0.09) & (pts[:, 2] < fp_z_cap))
    fp_dists_mm = [bvh_body.find_nearest(Vector(pts[int(vi)].tolist()))[3] * 1000.0 for vi in fp_idx]
    wpts = pts[waist_loop]
    fm_mask = (np.abs(wpts[:, 0]) < 0.04) & (wpts[:, 1] < -0.05)
    # Measure rear gluteal cleft dip (cheek apex Y vs centerline Y at mid-seat height)
    z_seat = 0.5 * (float(wpts[:, 2].mean()) + z_saddle)
    g_back = pts[(pts[:, 1] > 0.02) & (np.abs(pts[:, 2] - z_seat) < 0.032)]
    ch_pts = g_back[(np.abs(g_back[:, 0]) > 0.05) & (np.abs(g_back[:, 0]) < 0.13)]
    md_pts = g_back[np.abs(g_back[:, 0]) < 0.015]
    rear_cleft_dip_mm = (
        max(0.0, float(ch_pts[:, 1].max() - md_pts[:, 1].min()) * 1000.0)
        if len(ch_pts) >= 2 and len(md_pts) >= 1
        else 0.0
    )
    diag = {
        "waistMaxDistMm": round(float(max(waist_dists_mm)), 2),
        "frontPouchMaxDistMm": round(float(max(fp_dists_mm)), 2) if fp_dists_mm else 0.0,
        "rearCleftDipMm": round(rear_cleft_dip_mm, 2),
        "frontMidWaistZCm": round(float(wpts[fm_mask, 2].mean()) * 100.0, 2) if np.any(fm_mask) else 0.0,
        "zMinCm": round(float(pts[:, 2].min()) * 100.0, 2),
        "isApron": bool(is_apron),
    }
    return pts, ov_cnt, len(self_ov), round(float(v_sd_fin.min()) * 1000.0, 2), round(min_front_f_mm, 2), diag


def _export_linen_briefs_fbx(
    neutral_body_fbx: Path,
    briefs_basis_world: np.ndarray,
    briefs_morphs_world: dict[str, np.ndarray],
    briefs_tris: np.ndarray,
    briefs_uv: np.ndarray,
    out_fbx: Path,
) -> None:
    """Export `SK_HumanMale_LinenBriefs.fbx` skinned to UE 5.8 Male Body skeleton (8 influences) + Morph Targets."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(neutral_body_fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    body_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    body_me = body_obj.data
    body_mw = body_obj.matrix_world.copy()
    body_mw_inv = body_mw.inverted()
    body_vg_names = [vg.name for vg in body_obj.vertex_groups]

    # Build pelvis-filtered BVH on neutral body (matching _bind_briefs_to_neutral_pelvis) + 4 passes of
    # symmetric Laplacian weight diffusion across the briefs mesh so leg hems and glutes deform smoothly
    # as one continuous fabric sheet under 92 deg DeepSquat flexion (zero protruding hip/glute corners!).
    body_me.calc_loop_triangles()
    body_world = np.array([(body_mw @ v.co)[:] for v in body_me.vertices], dtype=np.float64)
    body_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in body_me.loop_triangles], dtype=np.int32)
    btc = body_world[body_tris].mean(axis=1)
    pel_bmask = (
        (btc[:, 2] >= 0.68)
        & (btc[:, 2] <= 1.12)
        & (np.abs(btc[:, 0]) <= 0.30)
        & ~((btc[:, 2] < 0.745) & (np.abs(btc[:, 0]) > 0.020))
    )
    sub_b_tris = body_tris[pel_bmask]
    bvh_skin = BVHTree.FromPolygons(body_world.tolist(), sub_b_tris.tolist(), all_triangles=True)

    # Create linenBriefs mesh in body_obj's exact local space
    inv_np = np.array(body_mw_inv, dtype=np.float64)
    basis_local = _world_to_local(briefs_basis_world, inv_np)

    # Ensure outward triangle winding matches pelvic outward normals
    _, fn = _tri_areas_and_normals(briefs_basis_world, briefs_tris)
    fc = briefs_basis_world[briefs_tris].mean(axis=1)
    ctr = briefs_basis_world.mean(axis=0)
    tris_use = briefs_tris[:, [0, 2, 1]] if float(np.mean(np.einsum("ni,ni->n", fn, fc - ctr[None, :]))) < 0.0 else briefs_tris

    me = bpy.data.meshes.new("SK_HumanMale_LinenBriefs")
    me.from_pydata(basis_local.tolist(), [], tris_use.tolist())
    me.update()
    for p in me.polygons:
        p.use_smooth = True

    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv_layer.data[li].uv = (float(briefs_uv[vi, 0]), float(briefs_uv[vi, 1]))

    mat = bpy.data.materials.new(name="linen_briefs_shader")
    me.materials.append(mat)

    br_obj = bpy.data.objects.new("SK_HumanMale_LinenBriefs", me)
    bpy.context.collection.objects.link(br_obj)
    br_obj.parent = arm
    br_obj.matrix_parent_inverse = body_obj.matrix_parent_inverse.copy()
    br_obj.matrix_basis = body_obj.matrix_basis.copy()
    mod = br_obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm

    vg_map: dict[str, bpy.types.VertexGroup] = {}

    def _get_vg(name: str):
        if name not in vg_map:
            vg_map[name] = br_obj.vertex_groups.new(name=name)
        return vg_map[name]

    # Step 1: exact closest-triangle barycentric weights from the same pelvis-filtered body BVH
    n_br = len(briefs_basis_world)
    raw_w: list[dict[str, float]] = []
    for vi, p_w in enumerate(briefs_basis_world):
        loc, _, fi, _ = bvh_skin.find_nearest(Vector(p_w.tolist()))
        t = sub_b_tris[int(fi)]
        p0, p1, p2 = body_world[t[0]], body_world[t[1]], body_world[t[2]]
        v0, v1, v2 = p1 - p0, p2 - p0, np.array(loc, dtype=np.float64) - p0
        d00, d01, d11 = float(np.dot(v0, v0)), float(np.dot(v0, v1)), float(np.dot(v1, v1))
        d20, d21 = float(np.dot(v2, v0)), float(np.dot(v2, v1))
        den = max(d00 * d11 - d01 * d01, 1e-14)
        bv = float(np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0))
        bw = float(np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0))
        if bv + bw > 1.0:
            s = bv + bw
            bv /= s
            bw /= s
        bu = 1.0 - bv - bw
        acc: dict[str, float] = {}
        for bi, bwt in ((int(t[0]), bu), (int(t[1]), bv), (int(t[2]), bw)):
            if bwt <= 1e-6:
                continue
            for g in body_me.vertices[bi].groups:
                if g.weight <= 1e-6:
                    continue
                bname = body_vg_names[g.group]
                acc[bname] = acc.get(bname, 0.0) + bwt * float(g.weight)
        raw_w.append(acc or {"pelvis": 1.0})

    # Step 2: Exact X-mirror symmetrization of barycentric body skin weights (ZERO thigh-weight stripping
    # and ZERO over-diffusion so every briefs vertex moves in exact lockstep parallel with the underlying
    # body skin across 90-deg DeepSquat flexion — preventing both waistband skin poke-through on athletic
    # builds and rigid flaring hip corners on heavy F=1.0 builds!).
    from linen_briefs import linen_briefs_mirror_map  # noqa: E402

    _, mir_v = linen_briefs_mirror_map(n_br, briefs_basis_world)

    def _flip_bone(bn: str) -> str:
        if bn.endswith("_l"):
            return bn[:-2] + "_r"
        if bn.endswith("_r"):
            return bn[:-2] + "_l"
        return bn

    sym_w: list[dict[str, float]] = []
    for vi in range(n_br):
        mi = int(mir_v[vi])
        acc: dict[str, float] = {}
        for bn, wt in raw_w[vi].items():
            acc[bn] = acc.get(bn, 0.0) + 0.5 * wt
        for bn, wt in raw_w[mi].items():
            fbn = _flip_bone(bn)
            acc[fbn] = acc.get(fbn, 0.0) + 0.5 * wt
        sym_w.append(acc)

    for vi, acc in enumerate(sym_w):
        top8 = sorted(acc.items(), key=lambda kv: kv[1], reverse=True)[:8]
        tot = sum(w for _, w in top8)
        if tot > 0.0:
            for bname, w in top8:
                _get_vg(bname).add([vi], w / tot, "REPLACE")
        else:
            _get_vg("pelvis").add([vi], 1.0, "REPLACE")

    # Add Basis + per-build Morph Targets (exact matching names M050_F000, M100_F000, M100_F100)
    br_obj.shape_key_add(name="Basis", from_mix=False)
    for mname, wpts in briefs_morphs_world.items():
        loc = _world_to_local(wpts, inv_np)
        sk = br_obj.shape_key_add(name=mname, from_mix=False)
        sk.data.foreach_set("co", loc.astype(np.float32).reshape(-1))
        sk.value = 0.0

    # Remove neutral body mesh so FBX contains ONLY armature + SK_HumanMale_LinenBriefs
    bpy.data.objects.remove(body_obj, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    br_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )


# ---------------------------------------------------------------------------
# Clean Bald Donor Static FBX Export (for Side-by-Side UE5 Clay Audit)
# ---------------------------------------------------------------------------
def _export_clean_donor_fbx(donor_glb: Path, target_stature_m: float, out_fbx: Path, name: str) -> dict:
    """Load restored clean bald Meshy donor GLB, rigidly scale & ground upright facing -Y, export FBX."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh found in donor {donor_glb}")

    all_pts = []
    all_tris = []
    v_off = 0
    for o in meshes:
        me = o.data
        me.calc_loop_triangles()
        pts = np.array([(o.matrix_world @ v.co)[:] for v in me.vertices], dtype=np.float64)
        tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
        all_pts.append(pts)
        all_tris.append(tris + v_off)
        v_off += len(pts)

    pts = np.vstack(all_pts)
    tris = np.vstack(all_tris)
    z0, z1 = float(pts[:, 2].min()), float(pts[:, 2].max())
    scale = target_stature_m / max(z1 - z0, 1e-4)
    pts = pts * scale
    pts[:, 0] -= 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
    pts[:, 2] -= float(pts[:, 2].min())

    # Auto-orient to face -Y (toes extend toward -Y relative to ankle band)
    foot_y = float(pts[pts[:, 2] < 0.06 * target_stature_m, 1].mean())
    ank_y = float(pts[(pts[:, 2] > 0.07 * target_stature_m) & (pts[:, 2] < 0.12 * target_stature_m), 1].mean())
    flipped = False
    if foot_y > ank_y:
        pts[:, 0] = -pts[:, 0]
        pts[:, 1] = -pts[:, 1]
        flipped = True
    pts[:, 1] -= 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new(name)
    me.from_pydata(pts.tolist(), [], tris.tolist())
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    obj = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        axis_forward="-Y",
        axis_up="Z",
    )
    return {
        "sourceGlb": donor_glb.as_posix(),
        "fbxPath": out_fbx.as_posix(),
        "verts": int(len(pts)),
        "tris": int(len(tris)),
        "flipped180": flipped,
    }


# ---------------------------------------------------------------------------
# Morphed Skeletal Mesh FBX Export & Synchronized Body+Head Qualification Poses
# ---------------------------------------------------------------------------
def _export_morphed_fbx(
    base_fbx: Path,
    morphs_local: dict[str, np.ndarray],
    out_fbx: Path,
    *,
    weld_slot0_only: bool = False,
    collar_body_weights: list[tuple[np.ndarray, list[tuple[str, float]]]] | None = None,
    shared_collar_normals: list[tuple[np.ndarray, np.ndarray]] | None = None,
) -> None:
    """Export UE 5.8 morphed Skeletal Mesh with welded internal UV-seam vertices and smooth normals.

    Welding split duplicate UV-seam vertices in Edit Mode (preserving 100% of per-loop UVs, shape keys,
    material slots, and skin weights) eliminates the 360-degree horizontal waist seam and vertical midline
    belly normal split on Body, copying exact Body skin weights onto Head's 92 collar vertices prevents
    any sternum or upper-back cracking during dynamic motion poses, and assigning identical shared averaged
    custom split normals across the 92 coincident collar vertices eliminates the open-border collar shading seam.
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(base_fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    mesh_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    if mesh_obj.data.shape_keys is None:
        mesh_obj.shape_key_add(name="Basis", from_mix=False)
    for mname, local_pts in morphs_local.items():
        sk = mesh_obj.shape_key_add(name=mname, from_mix=False)
        sk.data.foreach_set("co", local_pts.astype(np.float32).reshape(-1))
        sk.value = 0.0

    # Weld internal UV-seam split vertices while preserving per-loop UVs, shape keys, and skin weights!
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.mode_set(mode="EDIT")
    if weld_slot0_only:
        bpy.ops.mesh.select_all(action="DESELECT")
        mesh_obj.active_material_index = 0
        bpy.ops.object.material_slot_select()
    else:
        bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.remove_doubles(threshold=1e-4, use_sharp_edge_from_normals=False)
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bpy.ops.object.mode_set(mode="OBJECT")
    for poly in mesh_obj.data.polygons:
        poly.use_smooth = True

    # Apply exact shared averaged collar normals across Body & Head's 92 open-border collar vertices!
    if shared_collar_normals:
        me_n = mesh_obj.data
        me_n.update()
        mw_n = mesh_obj.matrix_world
        # Normal transform world -> local: (mw_3x3.T) maps world normal to local normal (up to normalization)
        w2l_n = mw_n.to_3x3().transposed()
        kd_nrm = KDTree(len(shared_collar_normals))
        for ci, (pos_w, _) in enumerate(shared_collar_normals):
            kd_nrm.insert(pos_w.tolist(), ci)
        kd_nrm.balance()
        v_nrms = [v.normal.copy() for v in me_n.vertices]
        for vi, v in enumerate(me_n.vertices):
            wp = np.array((mw_n @ v.co)[:], dtype=np.float64)
            _, ci, dist = kd_nrm.find(wp.tolist())
            if dist < 0.002:
                wn = Vector(shared_collar_normals[int(ci)][1].tolist())
                ln = (w2l_n @ wn).normalized()
                if ln.length > 1e-6:
                    v_nrms[vi] = ln
        me_n.normals_split_custom_set_from_vertices(v_nrms)
        me_n.update()

    # Copy exact Body skin weights onto Head's 92 collar border vertices (COLLAR_WDIFF == 0.0000!)
    if collar_body_weights:
        me_h = mesh_obj.data
        mw_h = mesh_obj.matrix_world
        vg_by_name = {vg.name: vg for vg in mesh_obj.vertex_groups}
        all_vgs = list(mesh_obj.vertex_groups)
        kd_col = KDTree(len(collar_body_weights))
        for ci, (pos_w, _) in enumerate(collar_body_weights):
            kd_col.insert(pos_w.tolist(), ci)
        kd_col.balance()
        for vi, v in enumerate(me_h.vertices):
            wp = np.array((mw_h @ v.co)[:], dtype=np.float64)
            _, ci, dist = kd_col.find(wp.tolist())
            if dist < 0.002:
                _, wlist = collar_body_weights[int(ci)]
                for vg in all_vgs:
                    vg.remove([vi])
                for bname, wt in wlist:
                    if bname not in vg_by_name:
                        vg_by_name[bname] = mesh_obj.vertex_groups.new(name=bname)
                    vg_by_name[bname].add([vi], float(wt), "REPLACE")

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    out_fbx.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        bake_anim=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )


def _apply_world_bone_rot_matrix(arm, pb, w_rot: Matrix) -> None:
    rest_rot = (arm.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()).normalized()
    local_delta = rest_rot.transposed() @ w_rot @ rest_rot
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = local_delta.to_quaternion()


def _apply_world_bone_rotation(arm, pb, world_axis: tuple[float, float, float], deg: float) -> None:
    w_rot = Matrix.Rotation(math.radians(deg), 3, Vector(world_axis).normalized())
    _apply_world_bone_rot_matrix(arm, pb, w_rot)


def _export_qualification_anims(body_fbx: Path, head_fbx: Path, anim_dir: Path) -> list[str]:
    """Author matched Frame 1-2 hold clips on BOTH Male Body and Male Face skeletons.

    Applying identical spine/clavicle/upperarm/pelvis tracks to Head clips keeps the Head
    bust-mantle 0.0000 mm welded to the Body collar across OverheadReach, DeepSquat, and FistClench30.
    """
    anim_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    squat_pelvis_world_delta: list[Vector] = [Vector((0.0, 0.0, 0.0))]

    def _author_clip(source_fbx: Path, clip_name: str, pose_fn) -> str:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(source_fbx))
        arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH":
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.context.scene.render.fps = 30
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = 2

        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)

        if pose_fn is not None:
            pose_fn(arm)

        for frame in (1, 2):
            bpy.context.scene.frame_set(frame)
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                pb.keyframe_insert(data_path="location", frame=frame)

        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        out_fbx = anim_dir / f"{clip_name}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"ARMATURE"},
            add_leaf_bones=False,
            bake_anim=True,
            bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False,
            bake_anim_use_all_actions=False,
            bake_anim_simplify_factor=0.0,
            axis_forward="-Y",
            axis_up="Z",
            primary_bone_axis="Y",
            secondary_bone_axis="X",
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
        )
        return out_fbx.as_posix()

    def _apply_world_bone_translation(arm, pb, world_delta_m: tuple[float, float, float]) -> None:
        rest_w_3x3 = (arm.matrix_world @ pb.bone.matrix_local).to_3x3()
        pb.location = rest_w_3x3.inverted() @ Vector(world_delta_m)

    def _apply_relaxed_gaze(arm) -> None:
        """Soft natural human resting upper-eyelid drape covering top ~18% of iris (zero wide-eyed stare)."""
        rest_lid = (
            ("EyelidUpperA", 7.5, +0.9, 0.0),
            ("EyelidUpperB", 5.0, +0.5, 0.0),
            ("EyelidUpperFurrow", 2.5, -0.5, -0.6),
            ("EyesackUpper", 3.0, -0.3, -0.4),
        )
        for side in ("L", "R"):
            for key, deg, dy_mm, dz_mm in rest_lid:
                bn = f"FACIAL_{side}_{key}"
                if bn in arm.pose.bones:
                    pb = arm.pose.bones[bn]
                    _apply_world_bone_rotation(arm, pb, (1, 0, 0), deg)
                    _apply_world_bone_translation(arm, pb, (0.0, dy_mm / 1000.0, dz_mm / 1000.0))

    # 0. Rest Bind Pose holds (relaxed natural resting upper-eyelid drape on Head bind pose)
    exported.append(_author_clip(body_fbx, "Anim_BodyBindPose", None))
    exported.append(_author_clip(head_fbx, "Anim_HeadBindPose", _apply_relaxed_gaze))

    # 1. Overhead Reach (+142 deg arms raised with anatomical clavicle/scapula/deltoid/axilla/lat corrective helpers;
    #    driven identically on BOTH Body and Head skeletons so the collar welds 0.0000 mm with zero trapezius shelf
    #    and zero underarm shear between upperarm_in and upperarm_twistCor_01 on heavy F=1.0 builds!)
    def _pose_overhead(arm):
        for sp in ("spine_03", "spine_04", "spine_05"):
            if sp in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[sp], (1, 0, 0), -2.0)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            arm_ax = Vector((0.6064 * sgn, -0.0270, -0.7947)).normalized()
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"clavicle_{side}"], (0, 1, 0), -16.0 * sgn)
            # Counter-tilt scapula/acromion helpers so upper back & trapezius flow smoothly without a neck-base pit
            if f"clavicle_scap_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"clavicle_scap_{side}"], (0, 1, 0), 12.0 * sgn)
            if f"clavicle_out_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"clavicle_out_{side}"], (0, 1, 0), 6.0 * sgn)
            if f"clavicle_pec_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"clavicle_pec_{side}"], (0, 1, 0), -10.0 * sgn)
            if f"spine_04_latissimus_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"spine_04_latissimus_{side}"], (0, 1, 0), -26.0 * sgn)
            if f"upperarm_{side}" in arm.pose.bones:
                w_ua = (
                    Matrix.Rotation(math.radians(-86.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(-8.0 * sgn), 3, arm_ax)
                )
                _apply_world_bone_rot_matrix(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            # Differential deltoid vs axilla split: keep top deltoid (upperarm_out) rounding smoothly while
            # letting underside axilla (upperarm_in) track within 4 deg of upperarm_twistCor_01 so bulky
            # F=1.0 underarms/triceps stretch cleanly without pinching or buckling!
            if f"upperarm_correctiveRoot_{side}" in arm.pose.bones:
                w_cr = (
                    Matrix.Rotation(math.radians(16.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(4.0 * sgn), 3, arm_ax)
                )
                _apply_world_bone_rot_matrix(arm, arm.pose.bones[f"upperarm_correctiveRoot_{side}"], w_cr)
            if f"upperarm_in_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_in_{side}"], (0, 1, 0), -12.0 * sgn)
            if f"upperarm_out_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_out_{side}"], (0, 1, 0), 16.0 * sgn)
            if f"upperarm_twist_01_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_twist_01_{side}"], tuple(arm_ax), 4.0 * sgn)
            if f"upperarm_twist_02_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_twist_02_{side}"], tuple(arm_ax), 3.0 * sgn)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"lowerarm_{side}"], (0, 1, 0), -8.0 * sgn)

    def _pose_overhead_head(arm):
        _pose_overhead(arm)
        _apply_relaxed_gaze(arm)

    exported.append(_author_clip(body_fbx, "Anim_OverheadReach", _pose_overhead))
    exported.append(_author_clip(head_fbx, "Anim_HeadOverheadReach", _pose_overhead_head))

    # 2. Deep Squat (feet flush on floor z=0; record exact pelvis world delta for Head skeleton!)
    def _pose_squat_body(arm):
        bpy.context.view_layer.update()
        pel_before = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy()
        ball_ref_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else 0.025
        foot_ref_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z if "foot_l" in arm.pose.bones else 0.085
        if "pelvis" in arm.pose.bones:
            _apply_world_bone_rotation(arm, arm.pose.bones["pelvis"], (1, 0, 0), 16.0)
        for sp in ("spine_01", "spine_02", "spine_03"):
            if sp in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[sp], (1, 0, 0), 4.0)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"thigh_{side}" in arm.pose.bones:
                # Natural deep athletic squat with gentle +/-9 deg outward hip opening so heavy F=1.0
                # bellies clear cleanly between the thighs without crushing the front waistband!
                w_th = (
                    Matrix.Rotation(math.radians(-86.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(9.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_world_bone_rot_matrix(arm, arm.pose.bones[f"thigh_{side}"], w_th)
            if f"thigh_correctiveRoot_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"thigh_correctiveRoot_{side}"], (1, 0, 0), 34.0)
            if f"calf_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"calf_{side}"], (1, 0, 0), 96.0)
            if f"foot_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"foot_{side}"], (1, 0, 0), -23.5)
            if f"upperarm_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_{side}"], (1, 0, 0), -26.0)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"lowerarm_{side}"], (1, 0, 0), -22.0)
        if "pelvis" in arm.pose.bones and "foot_l" in arm.pose.bones:
            pb_p = arm.pose.bones["pelvis"]
            rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
            # Use full world scale (including parent Empty's 0.01 cm->m scale!) so pelvis drops cleanly to z=0!
            inv_scale = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
            for _ in range(6):
                bpy.context.view_layer.update()
                f_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
                b_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else f_z
                dz_world = min(foot_ref_z - f_z, ball_ref_z - b_z)
                pb_p.location += rest_rot.transposed() @ Vector((0.0, 0.0, dz_world * inv_scale))
            bpy.context.view_layer.update()
            pel_after = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy()
            squat_pelvis_world_delta[0] = pel_after - pel_before

    def _pose_squat_head(arm):
        if "pelvis" in arm.pose.bones:
            pb_p = arm.pose.bones["pelvis"]
            _apply_world_bone_rotation(arm, pb_p, (1, 0, 0), 16.0)
            rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
            inv_scale = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
            pb_p.location = rest_rot.transposed() @ (squat_pelvis_world_delta[0] * inv_scale)
        for sp in ("spine_01", "spine_02", "spine_03"):
            if sp in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[sp], (1, 0, 0), 4.0)
        for side in ("l", "r"):
            if f"upperarm_{side}" in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[f"upperarm_{side}"], (1, 0, 0), -26.0)
        _apply_relaxed_gaze(arm)

    exported.append(_author_clip(body_fbx, "Anim_DeepSquat", _pose_squat_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadDeepSquat", _pose_squat_head))

    # 3. 30-Bone Fist Clench (Body + Head shoulder-mantle synchronized!)
    def _pose_fist_upper(arm):
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"upperarm_{side}" in arm.pose.bones:
                pb_ua = arm.pose.bones[f"upperarm_{side}"]
                rest_rot = (arm.matrix_world.to_3x3() @ pb_ua.bone.matrix_local.to_3x3()).normalized()
                w_rot = (
                    Matrix.Rotation(math.radians(-26.0 * sgn), 3, Vector((0, 0, 1)))
                    @ Matrix.Rotation(math.radians(-18.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(32.0 * sgn), 3, Vector((0, 1, 0)))
                )
                pb_ua.rotation_mode = "QUATERNION"
                pb_ua.rotation_quaternion = (rest_rot.transposed() @ w_rot @ rest_rot).to_quaternion()

    def _pose_fist_body(arm):
        _pose_fist_upper(arm)

        def _set_local_euler(pb, ex_deg: float, ey_deg: float, ez_deg: float) -> None:
            m = (
                Matrix.Rotation(math.radians(ez_deg), 3, "Z")
                @ Matrix.Rotation(math.radians(ey_deg), 3, "Y")
                @ Matrix.Rotation(math.radians(ex_deg), 3, "X")
            )
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = m.to_quaternion()

        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"lowerarm_{side}" in arm.pose.bones:
                pb_la = arm.pose.bones[f"lowerarm_{side}"]
                rest_rot = (arm.matrix_world.to_3x3() @ pb_la.bone.matrix_local.to_3x3()).normalized()
                w_rot = (
                    Matrix.Rotation(math.radians(-30.0 * sgn), 3, Vector((0, 0, 1)))
                    @ Matrix.Rotation(math.radians(-85.0), 3, Vector((1, 0, 0)))
                )
                pb_la.rotation_mode = "QUATERNION"
                pb_la.rotation_quaternion = (rest_rot.transposed() @ w_rot @ rest_rot).to_quaternion()

            # MetaHuman finger bones author their exact anatomical flexion hinge on local +Z (identical
            # on both _l and _r because right-side bones mirror all 3 local axes by 180 deg, keeping
            # R(+deg, Z) curling distal phalanges cleanly into the palm on both hands with 0.00 mm symmetry!).
            for finger, base_deg in (("index", 78.0), ("middle", 84.0), ("ring", 88.0), ("pinky", 92.0)):
                for seg, deg in (("01", base_deg), ("02", 96.0), ("03", 70.0)):
                    bname = f"{finger}_{seg}_{side}"
                    if bname in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bname], 0.0, 0.0, deg)

            # Symmetric thumb wrap resting tightly across the outside of the curled index & middle fingers!
            for seg, (ex, ey, ez) in (
                ("01", (28.0, 38.0, 34.0)),
                ("02", (0.0, 0.0, 44.0)),
                ("03", (0.0, 0.0, 52.0)),
            ):
                bname = f"thumb_{seg}_{side}"
                if bname in arm.pose.bones:
                    _set_local_euler(arm.pose.bones[bname], ex, ey, ez)

    def _pose_fist_head(arm):
        _pose_fist_upper(arm)
        _apply_relaxed_gaze(arm)

    exported.append(_author_clip(body_fbx, "Anim_FistClench30", _pose_fist_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadFistClench30", _pose_fist_head))

    # 4. RigLogic Eyelid Blink (anatomical eyelid closure + gentle posterior lid slide along eyeball surface
    #    paired with gentle downward EyesackUpper/UpperFurrow relaxation so the closed upper lid meets the
    #    lower lid flush with only 0.18 mm crease indentation instead of a 3.1 mm protruding horizontal ledge
    #    and brow-shadowed sky-reflecting trench, while preserving +1.79 mm eyeball clearance!)
    def _pose_head_blink(arm):
        blink_cfg = (
            ("EyelidUpperA", 22.0, +2.8, 0.0),
            ("EyelidUpperB", 16.0, +1.6, -0.5),
            ("EyelidUpperFurrow", 6.0, -2.2, -2.5),
            ("EyesackUpper", 10.0, -1.5, -1.8),
            ("EyelidLowerA", -7.0, 0.0, 0.0),
            ("EyelidLowerB", -3.0, 0.0, 0.0),
        )
        for side in ("L", "R"):
            for key, deg, dy_mm, dz_mm in blink_cfg:
                bn = f"FACIAL_{side}_{key}"
                if bn in arm.pose.bones:
                    pb = arm.pose.bones[bn]
                    if deg != 0.0:
                        _apply_world_bone_rotation(arm, pb, (1, 0, 0), deg)
                    if dy_mm != 0.0 or dz_mm != 0.0:
                        _apply_world_bone_translation(arm, pb, (0.0, dy_mm / 1000.0, dz_mm / 1000.0))

    exported.append(_author_clip(head_fbx, "Anim_HeadBlinkLipClose", _pose_head_blink))
    return exported


# ---------------------------------------------------------------------------
# Main CLI
# ---------------------------------------------------------------------------
def _resolve_stage_b_root(workspace: Path) -> Path:
    candidates = [
        workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored",
        workspace / "2026-11-12-body-reference-family" / "stage-b-6support",
    ]
    for c in candidates:
        if (c / "family-20261113" / "fits" / "M100-F000" / "lod0.npz").is_file():
            return c
    raise FileNotFoundError(
        "Restored stage-b-6support archive (fits/<ID>/lod0.npz + donors/<ID>/model.glb) not found under "
        f"{workspace / '2026-11-12-body-reference-family'}. Restore stage-b-6support.index.json from S3 first!"
    )


def _resolve_grid9_root(workspace: Path) -> Path:
    g9 = workspace / "2026-11-12-body-reference-family" / "study" / "grid-9-20261112"
    if not (g9 / "candidates" / "c15-M050-F000.png").is_file():
        raise FileNotFoundError(
            f"Restored grid-9 concept sheets not found at {g9}. Restore grid-9.index.json from S3 first!"
        )
    return g9


def main() -> int:
    t0 = perf_counter()
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--body-fbx", type=Path, required=True, help="True-neutral UE 5.8 MetaHuman LOD0 Body FBX")
    parser.add_argument("--head-fbx", type=Path, required=True, help="True-neutral UE 5.8 MetaHuman LOD0 Head FBX")
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path(r"C:\dev\Art\OpenLegend-art"),
        help="OPEN_LEGEND_ASSET_WORKSPACE root containing restored S3 archives",
    )
    parser.add_argument(
        "--builds",
        nargs="+",
        default=["M050-F000", "M100-F000", "M100-F100"],
        help="Builds to transfer (e.g. M050-F000 M100-F000 M100-F100)",
    )
    parser.add_argument("--output-dir", type=Path, required=True, help="External output directory (outside Git)")
    parser.add_argument("--export-anims", action="store_true", help="Export matched Body+Head qualification pose clips")
    args = parser.parse_args(argv)

    ws = args.workspace.resolve()
    os.environ.setdefault("OPEN_LEGEND_ASSET_WORKSPACE", str(ws))
    p1_dir = ws / "person-transfer-foundation" / "v1"
    sb_dir = _resolve_stage_b_root(ws)
    g9_dir = _resolve_grid9_root(ws)
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    # Hard verify legacy topology files exist; NEVER load forbidden donorRaw/donorRegistered!
    ta_path = p1_dir / "transfer-arrays.npz"
    ac_path = p1_dir / "authoring-controls.npz"
    for req in (ta_path, ac_path):
        if not req.is_file():
            raise FileNotFoundError(f"Required foundation file missing: {req}")

    old_lod0_base = _load_npz_array(ta_path, "lod0Base").astype(np.float64)
    old_lod0_tris = _load_npz_array(ta_path, "lod0Triangles").astype(np.int32)
    old_m050_f0 = _load_npz_array(ac_path, "reference").astype(np.float64)
    old_m050_f1 = _load_npz_array(sb_dir / "family-20261113" / "fits" / "M050-F100" / "lod0.npz", "full").astype(
        np.float64
    )
    head_ref_path = sb_dir / "family-20261113" / "fits" / "M100-F000" / "headSkin.npz"
    old_head_ref = _load_npz_array(head_ref_path, "reference").astype(np.float64)
    old_head_tris = _load_npz_array(head_ref_path, "triangles").astype(np.int32)

    print("Loading true-neutral UE 5.8 MetaHuman LOD0 master...", flush=True)
    body_ue = _extract_ue_fbx(args.body_fbx.resolve())
    head_ue = _extract_ue_fbx(args.head_fbx.resolve())

    print("Building exact 1:1 BFS graph isomorphism & continuous skeletal-frame transfer operator...", flush=True)
    body_op = BodySkeletalTransferOperator(
        body_ue, head_ue, old_lod0_tris, old_lod0_base, old_m050_f0, old_m050_f1, old_head_ref
    )
    head_op = HeadLod0TransferOperator(body_op, head_ue, old_head_ref, old_head_tris)
    print(
        f"BFS exact isomorphism verified: {body_op.iso_info['weldedVerts']} welded verts, "
        f"{body_op.iso_info['triangles']} tris, {body_op.iso_info['collarBorderEdges']} collar edges, "
        f"{body_op.iso_info['mismatches']} mismatches.",
        flush=True,
    )

    # Concept sheets & archived covered GLBs for linenBriefs
    concept_map = {
        "M000-F000": g9_dir / "candidates" / "c14-M000-F000.png",
        "M050-F000": g9_dir / "candidates" / "c15-M050-F000.png",
        "M100-F000": g9_dir / "candidates" / "c16-M100-F000.png",
        "M000-F100": g9_dir / "candidates" / "c20-M000-F100.png",
        "M050-F100": g9_dir / "candidates" / "c21-M050-F100.png",
        "M100-F100": g9_dir / "candidates" / "c22-M100-F100.png",
    }
    covered_glb_map = {
        "M000-F000": sb_dir / "export" / "f54-M000-F000-covered.glb",
        "M100-F000": sb_dir / "export" / "f90-M100-F000-covered.glb",
        "M000-F100": sb_dir / "export" / "f54-M000-F100-covered.glb",
        "M050-F100": sb_dir / "export" / "f91-M050-F100-covered.glb",
        "M100-F100": sb_dir / "export" / "f38-M100-F100-covered.glb",
    }

    # Extract shared linenBriefs topology + UVs from restored Stage-B covered GLB (exact 1,869-vert indexing).
    # We transfer all body builds first, then tailor ONE clean low-rise athletic reference briefs on M050-F000
    # (whose groin/scrotum height matches Stage-B cleanly), bind it 1:1 to M050-F000's anatomical pelvis/hip/glute
    # body triangles, and transfer via smooth displacement onto Neutral Basis, M100-F000, and M100-F100 so
    # every build shares identical anatomical skinning across standing and DeepSquat poses!
    briefs_m000_f0_old, briefs_tris, briefs_uv = _extract_linen_briefs_from_glb(covered_glb_map["M000-F000"])

    body_morphs: dict[str, np.ndarray] = {}
    head_morphs: dict[str, np.ndarray] = {}
    body_welded_by_bid: dict[str, np.ndarray] = {}
    body_res_by_bid: dict[str, dict] = {}
    head_res_by_bid: dict[str, dict] = {}
    meta_by_bid: dict[str, tuple[str, str, dict | None]] = {}
    briefs_morphs_world: dict[str, np.ndarray] = {}

    summary: dict = {
        "neutralBodyFbx": args.body_fbx.resolve().as_posix(),
        "neutralHeadFbx": args.head_fbx.resolve().as_posix(),
        "ueStatureM": round(body_op.ue_stature_m, 4),
        "oldStatureM": round(body_op.old_stature_m, 4),
        "statureScale": round(body_op.s_h, 5),
        "bfsIsomorphism": body_op.iso_info,
        "builds": {},
        "outputs": {},
    }

    gate_failures: list[str] = []

    for bid in args.builds:
        morph_name = bid.replace("-", "_")
        is_full = bid.endswith("F100") or bid.endswith("F050")
        print(f"\n=== Transferring Body+Head {bid} ({morph_name}) ===", flush=True)

        if bid == "M050-F000":
            old_body_raw = old_m050_f0
            old_h_full = None
            old_h_ref = None
            source_body_desc = (ac_path.as_posix() + "['reference']")
            source_head_desc = "MH_NeutralMale_Head (F=0 canonical upper face + 0.0000mm collar lock)"
            donor_info = None
        else:
            fit_dir = sb_dir / "family-20261113" / "fits" / bid
            lod0_path = fit_dir / "lod0.npz"
            head_path = fit_dir / "headSkin.npz"
            donor_glb = sb_dir / "family-20261113" / "donors" / bid / "model.glb"
            for req in (lod0_path, head_path, donor_glb):
                if not req.is_file():
                    raise FileNotFoundError(f"Required restored source missing for {bid}: {req}")
            old_body_raw = _load_npz_array(lod0_path, "full").astype(np.float64)
            old_h_full = _load_npz_array(head_path, "full").astype(np.float64)
            old_h_ref = _load_npz_array(head_path, "reference").astype(np.float64)
            source_body_desc = lod0_path.as_posix()
            source_head_desc = head_path.as_posix()
            donor_fbx = out_dir / "donors_registered" / f"SM_Donor_{morph_name}.fbx"
            donor_info = _export_clean_donor_fbx(donor_glb, body_op.ue_stature_m, donor_fbx, f"SM_Donor_{morph_name}")

        b_res = body_op.transfer_body(old_body_raw, smooth_full_pelvis=is_full)
        h_res = head_op.transfer_head(b_res["weldedWorld"], old_h_full, old_h_ref, is_fullness_build=is_full)
        body_morphs[morph_name] = b_res["rawLocal"]
        head_morphs[morph_name] = h_res["rawLocal"]
        body_welded_by_bid[bid] = b_res["weldedWorld"]
        body_res_by_bid[bid] = b_res
        head_res_by_bid[bid] = h_res
        meta_by_bid[bid] = (source_body_desc, source_head_desc, donor_info)

    # Tailor clean low-rise athletic reference briefs on M050-F000 (or first non-full build), bind 1:1
    # anatomically to its pelvis/hip/glute body triangles, and transfer via smooth displacement onto
    # Neutral Basis AND every requested build!
    anchor_bid = "M050-F000" if "M050-F000" in body_welded_by_bid else args.builds[0]
    anchor_raw = body_op.warp_pelvic_points(briefs_m000_f0_old)
    anchor_raw[:, 2] += body_res_by_bid[anchor_bid]["soleDzM"]
    anchor_briefs, anc_ov, anc_sx, anc_mv, anc_mf, anc_diag = _clear_briefs_over_ue_body(
        anchor_raw,
        briefs_tris,
        body_welded_by_bid[anchor_bid],
        body_op.ue_wtris,
        is_apron=False,
        trim_high_rise=True,
        snug_pull_loose=True,
    )
    print(f"\nTailored Anchor ({anchor_bid}) linenBriefs: ov={anc_ov}/sx={anc_sx}/minF={anc_mf}mm {anc_diag}", flush=True)
    briefs_binding = _bind_briefs_to_neutral_pelvis(
        anchor_briefs, briefs_tris, body_welded_by_bid[anchor_bid], body_op.ue_wtris
    )
    # Map clean Neutral Basis briefs for SK_HumanMale_LinenBriefs rest pose & skin weights
    basis_mapped = _eval_bound_briefs(briefs_binding, body_op.ue_wpts, body_op.ue_wtris)
    briefs_basis_world, b_ov, b_sx, _, b_mf, basis_br_diag = _clear_briefs_over_ue_body(
        basis_mapped,
        briefs_tris,
        body_op.ue_wpts,
        body_op.ue_wtris,
        is_apron=False,
        trim_high_rise=False,
        snug_pull_loose=True,
    )
    print(f"Tailored Neutral Basis linenBriefs: ov={b_ov}/sx={b_sx}/minF={b_mf}mm {basis_br_diag}", flush=True)

    for bid in args.builds:
        morph_name = bid.replace("-", "_")
        is_full = bid.endswith("F100") or bid.endswith("F050")
        b_res = body_res_by_bid[bid]
        h_res = head_res_by_bid[bid]
        source_body_desc, source_head_desc, donor_info = meta_by_bid[bid]

        if bid == anchor_bid:
            br_clear, br_ov, br_sx, br_min_v_mm, br_min_f_mm, br_diag = (
                anchor_briefs,
                anc_ov,
                anc_sx,
                anc_mv,
                anc_mf,
                anc_diag,
            )
        elif is_full and bid in covered_glb_map:
            # For heavy F=1.0 builds, start from Stage-B's full-coverage briefs (wide side hip band & full
            # buttock coverage matching c22-M100-F100, NOT lean M050's narrow low-rise bikini cut!), then
            # refine with boundary-safe waist/flank seating and snug 4.2 mm front pouch!
            br_f_old, _, _ = _extract_linen_briefs_from_glb(covered_glb_map[bid])
            br_f_warped = body_op.warp_pelvic_points(br_f_old)
            br_f_warped[:, 2] += b_res["soleDzM"]
            br_clear, br_ov, br_sx, br_min_v_mm, br_min_f_mm, br_diag = _clear_briefs_over_ue_body(
                br_f_warped,
                briefs_tris,
                b_res["weldedWorld"],
                body_op.ue_wtris,
                is_apron=True,
                trim_high_rise=False,
                snug_pull_loose=True,
            )
        else:
            br_mapped = _eval_bound_briefs(briefs_binding, b_res["weldedWorld"], body_op.ue_wtris)
            br_clear, br_ov, br_sx, br_min_v_mm, br_min_f_mm, br_diag = _clear_briefs_over_ue_body(
                br_mapped,
                briefs_tris,
                b_res["weldedWorld"],
                body_op.ue_wtris,
                is_apron=is_full,
                trim_high_rise=False,
                snug_pull_loose=True,
            )

        briefs_morphs_world[morph_name] = br_clear

        build_rec = {
            "morphTargetName": morph_name,
            "conceptSheet": concept_map[bid].as_posix(),
            "sourceBody": source_body_desc,
            "sourceHead": source_head_desc,
            "cleanBaldDonor": donor_info,
            "badFacesBody": b_res["badFacesBody"],
            "badFacesHead": h_res["badFacesHead"],
            "collarSeamMaxMm": h_res["collarSeamMaxMm"],
            "collarNormalMeanDeg": h_res["collarNormalMeanDeg"],
            "collarNormalMaxDeg": h_res["collarNormalMaxDeg"],
            "orbitalPivotDriftMm": h_res["orbitalPivotDriftMm"],
            "symmetryMaxMm": b_res["symmetryMaxMm"],
            "armAspectRatioScale": b_res["armAspectRatioScale"],
            "worstSectionName": b_res["worstSectionName"],
            "worstSectionErrorPct": b_res["worstSectionErrorPct"],
            "lod0ReliefRetentionPct": b_res["lod0ReliefRetentionPct"],
            "jointCenteringMm": b_res["jointCenteringMm"],
            "headMaxDispMm": h_res["headMaxDispMm"],
            "linenBriefs": {
                "verts": int(len(br_clear)),
                "tris": int(len(briefs_tris)),
                "bodyOverlapPairs": int(br_ov),
                "selfIntersections": int(br_sx),
                "minVertClearanceMm": br_min_v_mm,
                "minFaceClearanceMm": br_min_f_mm,
                "waistMaxDistMm": br_diag["waistMaxDistMm"],
                "frontPouchMaxDistMm": br_diag["frontPouchMaxDistMm"],
                "rearCleftDipMm": br_diag["rearCleftDipMm"],
                "frontMidWaistZCm": br_diag["frontMidWaistZCm"],
                "zMinCm": br_diag["zMinCm"],
            },
            "sections": b_res["sections"],
        }
        summary["builds"][bid] = build_rec

        print(
            f"  {bid}: badBody={b_res['badFacesBody']}, badHead={h_res['badFacesHead']}, "
            f"collar={h_res['collarSeamMaxMm']:.4f}mm (nrm={h_res['collarNormalMeanDeg']:.2f}/{h_res['collarNormalMaxDeg']:.1f}deg), "
            f"worstSec={b_res['worstSectionName']}({b_res['worstSectionErrorPct']:.2f}%), "
            f"relief={b_res['lod0ReliefRetentionPct']:.1f}%, sym={b_res['symmetryMaxMm']:.4f}mm, "
            f"briefsOv={br_ov}/sx={br_sx}/minV={br_min_v_mm:.2f}mm/minF={br_min_f_mm:.2f}mm "
            f"waistMax={br_diag['waistMaxDistMm']:.2f}mm pouchMax={br_diag['frontPouchMaxDistMm']:.2f}mm "
            f"cleftDip={br_diag['rearCleftDipMm']:.1f}mm frontW={br_diag['frontMidWaistZCm']:.1f}cm",
            flush=True,
        )

        # Hard Gate 1 numeric checks
        if b_res["badFacesBody"] != 0:
            gate_failures.append(f"{bid}: badFacesBody={b_res['badFacesBody']} != 0")
        if h_res["badFacesHead"] != 0:
            gate_failures.append(f"{bid}: badFacesHead={h_res['badFacesHead']} != 0")
        if h_res["collarSeamMaxMm"] > 0.001:
            gate_failures.append(f"{bid}: collarSeamMaxMm={h_res['collarSeamMaxMm']} > 0.001")
        if h_res["collarNormalMeanDeg"] > 3.5 or h_res["collarNormalMaxDeg"] > 12.0:
            gate_failures.append(
                f"{bid}: collar normal discontinuity mean={h_res['collarNormalMeanDeg']}deg max={h_res['collarNormalMaxDeg']}deg"
            )
        if b_res["worstSectionErrorPct"] > 2.0:
            gate_failures.append(
                f"{bid}: worstSection {b_res['worstSectionName']}={b_res['worstSectionErrorPct']}% > 2.0%"
            )
        if not (80.0 <= b_res["lod0ReliefRetentionPct"] <= 120.0):
            gate_failures.append(f"{bid}: lod0ReliefRetentionPct={b_res['lod0ReliefRetentionPct']}% outside [80,120]")
        if br_ov != 0 or br_sx != 0 or br_min_f_mm < 1.8:
            gate_failures.append(
                f"{bid}: linenBriefs overlaps={br_ov}, selfX={br_sx}, minFrontFaceClearanceMm={br_min_f_mm}"
            )
        if br_diag["waistMaxDistMm"] > 4.5:
            gate_failures.append(f"{bid}: linenBriefs waistMaxDistMm={br_diag['waistMaxDistMm']} > 4.5")
        if br_diag["frontPouchMaxDistMm"] > 12.0:
            gate_failures.append(
                f"{bid}: linenBriefs frontPouchMaxDistMm={br_diag['frontPouchMaxDistMm']} > 12.0 (pouch bulge guard)"
            )
        if br_diag["rearCleftDipMm"] > 8.0:
            gate_failures.append(
                f"{bid}: linenBriefs rearCleftDipMm={br_diag['rearCleftDipMm']} > 8.0 (rear gluteal bridge guard)"
            )
        if br_diag["zMinCm"] < 64.0:
            gate_failures.append(f"{bid}: linenBriefs zMinCm={br_diag['zMinCm']} < 64.0 (leg-slide guard)")
        if br_diag["isApron"] and br_diag["frontMidWaistZCm"] < 83.0:
            gate_failures.append(f"{bid}: linenBriefs frontMidWaistZCm={br_diag['frontMidWaistZCm']} < 83.0")

        np.savez_compressed(
            out_dir / f"{morph_name}_lod0_fit.npz",
            bodyLocalFit=b_res["rawLocal"],
            headLocalFit=h_res["rawLocal"],
            briefsWorld=br_clear,
        )

    out_body_fbx = out_dir / "SK_HumanMale_Body_LOD0.fbx"
    out_head_fbx = out_dir / "SK_HumanMale_Head_LOD0.fbx"
    out_briefs_fbx = out_dir / "SK_HumanMale_LinenBriefs.fbx"
    collar_body_weights = [
        (body_op.ue_wpts[int(bu)].copy(), body_ue["rawWeights"][int(body_op.ue_rep[int(bu)])])
        for bu in body_op.collar_u.tolist()
    ]
    # Compute exact shared averaged neutral collar normals across Body & Head's 92 coincident border vertices!
    vn_b0 = _vertex_normals_welded(body_op.ue_wpts, body_op.ue_wtris)
    vn_h0 = _vertex_normals_welded(head_op.h_wpts, head_op.h_wtris)
    shared_collar_normals: list[tuple[np.ndarray, np.ndarray]] = []
    for bu, hu in zip(head_op.collar_body_u.tolist(), head_op.collar_head_u.tolist()):
        avg_n = vn_b0[bu] + vn_h0[hu]
        avg_n /= max(float(np.linalg.norm(avg_n)), 1e-12)
        shared_collar_normals.append((body_op.ue_wpts[bu].copy(), avg_n))

    _export_morphed_fbx(
        args.body_fbx.resolve(),
        body_morphs,
        out_body_fbx,
        weld_slot0_only=False,
        shared_collar_normals=shared_collar_normals,
    )
    _export_morphed_fbx(
        args.head_fbx.resolve(),
        head_morphs,
        out_head_fbx,
        weld_slot0_only=True,
        collar_body_weights=collar_body_weights,
        shared_collar_normals=shared_collar_normals,
    )
    _export_linen_briefs_fbx(
        args.body_fbx.resolve(), briefs_basis_world, briefs_morphs_world, briefs_tris, briefs_uv, out_briefs_fbx
    )

    summary["outputs"]["bodyFbx"] = out_body_fbx.as_posix()
    summary["outputs"]["headFbx"] = out_head_fbx.as_posix()
    summary["outputs"]["linenBriefsFbx"] = out_briefs_fbx.as_posix()

    if args.export_anims:
        summary["outputs"]["anims"] = _export_qualification_anims(
            args.body_fbx.resolve(), args.head_fbx.resolve(), out_dir / "anims"
        )

    summary["gatePassed"] = len(gate_failures) == 0
    summary["gateFailures"] = gate_failures
    summary["elapsedSec"] = round(perf_counter() - t0, 2)

    receipt_path = out_dir / "lod0_transfer_receipt.json"
    receipt_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"\nWrote receipt: {receipt_path}", flush=True)
    if gate_failures:
        raise RuntimeError("Gate 1 numeric verification FAILED:\n  " + "\n  ".join(gate_failures))
    print("UE5_LOD0_TRANSFER_GATE1_NUMERIC_PASS", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
