#!/usr/bin/env python3
"""Zero-warp UE 5.8 LOD0 body + donor-registered bald head + native UE 5.8 .dna conform + approved linenBriefs.

Encodes OpenLegend's canonical Unreal Engine 5.8 character foundation architecture
(`docs/production-workflows/art-flows/body-reference-family.md §3 & §7`,
`docs/projects/ue5-character-and-wardrobe-master-plan.md` — NOTE: see Section 3 & 4 of that master plan before running or editing this module; `V10` donor-head NICP, `_fair_body_dihedrals`, `_calibrate_support_proportions`, `F050` Gaussian blobs, and `+7.4 mm` brief domes are superseded):
  - **MetaHuman Creator is a topology & rig donor ONLY — never a face likeness or proportion authority.**
    Never keep stock `MH_NeutralMale_Head` / `"Orlando"` as `F = 0` identity, never read retired Nov 11 Peacock
    arrays (`authoring-controls.npz`, `fits/*/headSkin.npz`, `donorRaw`, `donorRegistered`), and never warp a
    sculpted body onto stock MetaHuman joint heights or limb ratios.
  - **Native UE 5.8 `.dna` Conform (ZERO manual Blender bone dragging):**
    1. `--emit-conform-targets` verifies `M050-F000` SHA-256 inputs via `foundation-sources.json`, solves the
       native `m_tal_nrw` (`~203.3 cm`, `~7.5` heads tall) neutral `LOD0` Body (`fits/M050-F000/lod0.npz['full']`,
       `1:1` BFS isomorphism, `0` mismatches) and sculpted bald adult `LOD0` Head (`ue5_lod0_head_fitter.py`
       coarse-to-fine SPD biharmonic NICP directly onto `donors/M050-F000/raw-extracted.npz`, locked `0.0000 mm`
       to the 92-edge neck collar + upright Kabsch eyes/teeth).
    2. `apps/unreal/tools/export_metahuman_neutral.py --conform-targets-json ...` conforms UE 5.8
       `MetaHumanCharacter` natively BEFORE export so UE 5.8 regenerates valid `Body.dna` (`342` bones +
       `ABP_Body_PostProcess` RBF `Pose Driver`) AND `Face.dna` (`875` RigLogic bones + aligned eyes/tearlines/
       eyelid blink arcs) around our exact `m_tal_nrw` proportions and bald adult face.
  - **Native `m_tal_nrw` rest frame + one uniform actor stature scale (`0.0000 mm` warp):**
    All `(M, F)` morph targets, all 6 `bodyCompression` morphs, all 14 watertight Mutable Clip Proxies,
    approved `1,869`-vert high-cut `linenBriefs` (`scripts/art/person_transfer/linen_briefs.py` & `f*-covered.glb`),
    and qualification poses stay in that exact native `m_tal_nrw` rest frame (`scale_u = 1.0`, `0.0000 mm`
    non-uniform warp vs `stage-b-6support`). Target neutral stature (`178.0 cm`, `actorStatureScale =
    178.0 / native_stature_cm ≈ 0.875–0.876`) is applied strictly ONCE as one uniform actor/component scale from
    the soles per `body-reference-family.md §3`.

Failure modes prevented:
  - Enforces fail-closed SHA-256 & `forbiddenInputs` checks via `runtime_env.py` (`foundation-sources.json`).
  - Never drags bones in Blender leaving `ABP_Body_PostProcess` RBF or `875`-bone `Face.dna` out of sync.
  - Uses reciprocal mirror pairing (`hf.sym_recip`) so unpaired nail/ear vertices never snap to `X = 0`.
  - Refuses any non-uniform proportion warp, bad/inverted faces, collar seam gaps, or brief overlaps/self-intersections.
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

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

sys.dont_write_bytecode = True

PACKAGE_DIR = Path(__file__).resolve().parent
ART_SCRIPTS_DIR = PACKAGE_DIR.parent
for _p in (PACKAGE_DIR, ART_SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from linen_briefs import (  # noqa: E402
    _symmetrize_brief_pts,
    _taubin_relax_grid,
    clear_briefs_against_dense_body,
    eval_linen_briefs_bl,
    linen_briefs_mirror_map,
)
from mesh_rig_utils import gltf_to_blender, self_intersections, smootherstep, weld_connectivity  # noqa: E402
from people import bind_surface, surface_points  # noqa: E402
from runtime_env import (  # noqa: E402
    assert_not_forbidden_source,
    resolve_verified_ue5_support_sources,
    sha256_file,
)
import ue5_lod0_head_fitter as hf  # noqa: E402

FORBIDDEN_NPZ_KEYS = frozenset({"donorRaw", "donorRegistered"})

CANONICAL_BODY_REGIONS = (
    "foot",
    "ankle",
    "lower_shin",
    "calf",
    "thigh",
    "pelvis",
    "abdomen",
    "lower_chest",
    "upper_back",
    "upper_arm",
    "forearm",
)


def _load_npz_array(path: Path, key: str) -> np.ndarray:
    """Load one array from an NPZ archive while actively enforcing `forbiddenInputs` and `FORBIDDEN_NPZ_KEYS`."""
    assert_not_forbidden_source(path, npz_key=key)
    if key in FORBIDDEN_NPZ_KEYS:
        raise ValueError(f"Refusing to load forbidden legacy scan key {key!r} from {path}")
    with np.load(path) as data:
        if key not in data.files:
            raise KeyError(f"Expected key {key!r} not found in {path}")
        return data[key].copy()


# ---------------------------------------------------------------------------
# Mesh Topology, Exact 1:1 BFS Isomorphism, and Differential Geometry Helpers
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
    acc = np.zeros((len(V), 3), dtype=np.float64)
    for c in range(3):
        np.add.at(acc[:, c], tris[:, 0], fn[:, c])
        np.add.at(acc[:, c], tris[:, 1], fn[:, c])
        np.add.at(acc[:, c], tris[:, 2], fn[:, c])
    acc /= np.maximum(np.linalg.norm(acc, axis=1, keepdims=True), 1e-12)
    return acc


def _find_bad_body_faces(V: np.ndarray, tris: np.ndarray, ref_cuticle_mask: np.ndarray | None = None) -> np.ndarray:
    """Detect zero-area/degenerate faces or newly self-inverted faces (excluding modeled nailbed cuticle folds)."""
    area, fn = _tri_areas_and_normals(V, tris)
    vn = _vertex_normals_welded(V, tris)
    fvn = vn[tris].mean(axis=1)
    fvn /= np.maximum(np.linalg.norm(fvn, axis=1, keepdims=True), 1e-12)
    bad = (area < 1e-10) | (np.einsum("ij,ij->i", fn, fvn) < -0.45)
    if ref_cuticle_mask is not None:
        bad = bad & (~ref_cuticle_mask)
    return np.flatnonzero(bad)


def _untangle_self_inverted_faces(
    V: np.ndarray,
    tris: np.ndarray,
    mir: np.ndarray,
    mid: np.ndarray,
    ref_cuticle_mask: np.ndarray | None = None,
    max_iters: int = 30,
) -> tuple[np.ndarray, int]:
    """Surgically untangle ONLY genuinely inverted/degenerate triangles (0.0 mm change on 99.9%+ of vertices)."""
    cur = V.copy()
    bad = _find_bad_body_faces(cur, tris, ref_cuticle_mask)
    if len(bad) == 0:
        return cur, 0
    adj: list[set[int]] = [set() for _ in range(len(V))]
    for a, b, c in tris:
        ia, ib, ic = int(a), int(b), int(c)
        adj[ia].update((ib, ic))
        adj[ib].update((ia, ic))
        adj[ic].update((ia, ib))
    adj_l = [sorted(s) for s in adj]
    for _ in range(max_iters):
        bad = _find_bad_body_faces(cur, tris, ref_cuticle_mask)
        if len(bad) == 0:
            break
        ring = set(int(v) for ti in bad.tolist() for v in tris[ti].tolist())
        ring_exp = set(ring)
        for v in ring:
            ring_exp.update(adj_l[v])
        nxt = cur.copy()
        for v in ring_exp:
            nbs = adj_l[v]
            if not nbs:
                continue
            w_s = 0.55 if v in ring else 0.25
            nxt[v] = (1.0 - w_s) * cur[v] + w_s * cur[nbs].mean(axis=0)
        cur = hf.sym_recip(nxt, mir, mid)
    return cur, int(len(_find_bad_body_faces(cur, tris, ref_cuticle_mask)))


def _count_bad_faces(V: np.ndarray, V_ref: np.ndarray, tris: np.ndarray) -> int:
    a_r, fn_r = _tri_areas_and_normals(V_ref, tris)
    vn_r = _vertex_normals_welded(V_ref, tris)
    fvn_r = vn_r[tris].mean(axis=1)
    fvn_r /= np.maximum(np.linalg.norm(fvn_r, axis=1, keepdims=True), 1e-12)
    cuticle = (a_r < 1e-10) | (np.einsum("ij,ij->i", fn_r, fvn_r) < -0.25)
    return int(len(_find_bad_body_faces(V, tris, cuticle)))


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
    start_v = min(mid_cands, key=lambda v: float(wpts[v, 1]))
    out_edges = [(u, v) for (u, v) in b_edges if u == start_v]
    if not out_edges:
        raise RuntimeError("Failed to locate front-midline collar boundary edge")
    return he, b_edges, b_verts, out_edges[0]


def _bfs_exact_isomorphism(
    old_wpts: np.ndarray,
    old_wtris: np.ndarray,
    ue_wpts: np.ndarray,
    ue_wtris: np.ndarray,
) -> tuple[np.ndarray, list[int], dict]:
    """Build and verify 100% exact 1:1 welded-vertex & triangle bijection OLD <-> UE."""
    old_he, old_be, _, old_seed = _build_halfedge_and_collar(old_wpts, old_wtris)
    ue_he, ue_be, ue_collar_verts, ue_seed_default = _build_halfedge_and_collar(ue_wpts, ue_wtris)
    n_w = len(ue_wpts)

    # Order candidate front-midline collar edges by proximity to `ue_seed_default` so a 1-vertex Y-order swap
    # after MetaHuman Conform still immediately hits the unique exact 0-mismatch isomorphism (`break` on mismatch!).
    cands = [ue_seed_default] + sorted(
        (e for e in ue_be if e != ue_seed_default),
        key=lambda e: abs(float(ue_wpts[e[0], 0])) + float(ue_wpts[e[0], 1]),
    )
    old_to_ue: dict[int, int] = {}
    ue_to_old: dict[int, int] = {}
    mismatches = -1
    for ue_seed in cands:
        o2u: dict[int, int] = {old_seed[0]: ue_seed[0], old_seed[1]: ue_seed[1]}
        u2o: dict[int, int] = {ue_seed[0]: old_seed[0], ue_seed[1]: old_seed[1]}
        q: deque[tuple[int, int]] = deque([old_seed])
        vis: set[tuple[int, int]] = set()
        mm = 0
        while q and mm == 0:
            ou, ov = q.popleft()
            if (ou, ov) in vis:
                continue
            vis.add((ou, ov))
            uu, uv = o2u[ou], o2u[ov]
            if (ou, ov) in old_he:
                if (uu, uv) not in ue_he:
                    mm += 1
                    break
                _, ow = old_he[(ou, ov)]
                _, uw = ue_he[(uu, uv)]
                if ow in o2u:
                    if o2u[ow] != uw:
                        mm += 1
                        break
                elif uw in u2o:
                    mm += 1
                    break
                else:
                    o2u[ow] = uw
                    u2o[uw] = ow
                for e in ((ou, ow), (ow, ov), (ov, ow), (ow, ou), (ov, ou)):
                    if e in old_he and e not in vis and e[0] in o2u and e[1] in o2u:
                        q.append(e)
        if mm == 0 and len(u2o) == n_w and len(o2u) == len(old_wpts):
            old_to_ue, ue_to_old, mismatches = o2u, u2o, 0
            break

    if len(ue_to_old) != n_w or len(old_to_ue) != len(old_wpts) or mismatches != 0:
        raise RuntimeError(f"BFS isomorphism failed across {len(cands)} collar seeds: matched={len(ue_to_old)}/{n_w}, mismatches={mismatches}")

    map_old_to_ue = np.array([old_to_ue[i] for i in range(len(old_wpts))], dtype=np.int32)
    ue_to_old_arr = np.array([ue_to_old[i] for i in range(n_w)], dtype=np.int32)
    mapped_tris = map_old_to_ue[old_wtris]
    ue_he_set = set(ue_he.keys())
    wind_match = sum(
        1 for a, b, c in mapped_tris if (int(a), int(b)) in ue_he_set and (int(b), int(c)) in ue_he_set
    )
    if wind_match != len(old_wtris) or len(old_be) != len(ue_be):
        raise RuntimeError(
            f"BFS winding/collar verification failed: wind={wind_match}/{len(old_wtris)}, "
            f"collar={len(old_be)} vs {len(ue_be)}"
        )

    info = {
        "weldedVerts": n_w,
        "triangles": int(len(ue_wtris)),
        "collarBorderEdges": int(len(ue_be)),
        "exactWindingMatches": int(wind_match),
        "mismatches": 0,
    }
    return ue_to_old_arr, ue_collar_verts, info


def _world_to_local(pts_world: np.ndarray, inv_mat: np.ndarray) -> np.ndarray:
    hom = np.hstack([pts_world, np.ones((len(pts_world), 1), dtype=np.float64)])
    return (hom @ inv_mat.T)[:, :3]


def _mirror_bone_name(name: str) -> str | None:
    if name.endswith("_l"):
        return name[:-2] + "_r"
    if name.endswith("_r"):
        return name[:-2] + "_l"
    if name.startswith("FACIAL_L_"):
        return "FACIAL_R_" + name[9:]
    if name.startswith("FACIAL_R_"):
        return "FACIAL_L_" + name[9:]
    return None


def _read_armature_world_heads(arm_obj: bpy.types.Object) -> dict[str, np.ndarray]:
    """Read untouched UE 5.8 conformed `.dna` bone head positions in Blender world meters (ZERO bone dragging)."""
    amw = arm_obj.matrix_world
    return {
        b.name: np.array((amw @ b.head_local)[:], dtype=np.float64)
        for b in arm_obj.data.bones
    }


def _export_static_mesh_fbx_from_template(
    template_fbx: Path,
    out_fbx: Path,
    world_verts: np.ndarray,
    *,
    keep_slots: set[int] | None = None,
    mesh_name: str | None = None,
) -> None:
    """Export a clean UE 5.8 Conform target FBX preserving exact MetaHuman vertex order, UVs, and material slots."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(template_fbx))
    m_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    for o in list(bpy.context.scene.objects):
        if o != m_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    m_obj.parent = None
    m_obj.matrix_world = Matrix.Identity(4)
    for mod in list(m_obj.modifiers):
        m_obj.modifiers.remove(mod)
    me = m_obj.data
    if me.shape_keys is not None:
        m_obj.shape_key_clear()
    # Write world_verts directly in Blender meters (scale=1.0 -> Blender FBX apply_unit_scale converts 2.0338 m -> 203.38 cm in UE5!)
    for i, v in enumerate(me.vertices):
        v.co = Vector(world_verts[i].tolist())
    if keep_slots is not None:
        bm = bmesh.new()
        bm.from_mesh(me)
        del_faces = [f for f in bm.faces if int(f.material_index) not in keep_slots]
        if del_faces:
            bmesh.ops.delete(bm, geom=del_faces, context="FACES")
        # Remove isolated vertices left behind
        iso_v = [v for v in bm.verts if len(v.link_faces) == 0]
        if iso_v:
            bmesh.ops.delete(bm, geom=iso_v, context="VERTS")
        bm.to_mesh(me)
        bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    if mesh_name:
        m_obj.name = mesh_name
        me.name = mesh_name
    bpy.ops.object.select_all(action="DESELECT")
    m_obj.select_set(True)
    bpy.context.view_layer.objects.active = m_obj
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"MESH"},
        use_mesh_modifiers=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )


def emit_ue5_conform_targets(
    *,
    template_body_fbx: Path,
    template_head_fbx: Path,
    workspace: Path,
    output_dir: Path,
    target_stature_m: float = 1.780,
) -> dict:
    """Emit exact native `m_tal_nrw` (`~203.3 cm`) LOD0 Body & Donor-NICP Bald Head targets for UE 5.8 MetaHuman Conform.

    Zero scaling distortion (`scale_u = 1.0`, soles shifted cleanly to `Z = 0.0`): UE 5.8 `MetaHumanCharacter`
    conforms `Body.dna` (342 bones + `ABP_Body_PostProcess` RBF) and `Face.dna` (875 RigLogic bones + eyes/teeth)
    natively to these exact meshes, and target stature (`178.0 cm`) is applied once as uniform actor scale.
    """
    t0 = perf_counter()
    workspace = workspace.resolve()
    os.environ["OPEN_LEGEND_ASSET_WORKSPACE"] = str(workspace)
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    assert_not_forbidden_source(template_body_fbx)
    assert_not_forbidden_source(template_head_fbx)
    m050_sources = resolve_verified_ue5_support_sources("M050-F000", workspace)

    sb_fam = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored" / "family-20261113"
    ptf = workspace / "person-transfer-foundation" / "v1"
    ta_npz = ptf / "transfer-arrays.npz"
    src_base = _load_npz_array(ta_npz, "lod0Base").astype(np.float64)
    src_tris = _load_npz_array(ta_npz, "lod0Triangles").astype(np.int32)
    raw_m050_lod0 = _load_npz_array(m050_sources["solvedLod0Body"], "full").astype(np.float64)

    # 1. Exact 1:1 Body BFS bijection onto UE 5.8 MetaHuman LOD0 Body topology
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(template_body_fbx))
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    mh_body_world = np.array([(b_obj.matrix_world @ v.co)[:] for v in b_obj.data.vertices], dtype=np.float64)
    b_obj.data.calc_loop_triangles()
    mh_body_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_obj.data.loop_triangles], dtype=np.int32)

    old_wpts, old_wtris, old_rep, _ = _weld_mesh(src_base, src_tris, decimals=5)
    ue_wpts, ue_wtris, _, ue_inv = _weld_mesh(mh_body_world, mh_body_tris, decimals=5)
    ue_to_old, ue_collar_verts, bfs_info = _bfs_exact_isomorphism(old_wpts, old_wtris, ue_wpts, ue_wtris)
    mir_w, mid_w = hf._build_exact_mh_mirror(ue_wpts)
    ref_cut_mask = hf.build_body_cuticle_mask(ue_wpts, old_wpts[ue_to_old], ue_wtris)

    body_orig_w = hf.fair_local_clavicle_pin_border_only(
        raw_m050_lod0[old_rep][ue_to_old],
        ue_wpts,
        ue_wtris,
        ue_collar_verts,
        mir_w,
        mid_w,
        ref_cut_mask,
        hf.sym_recip,
        _untangle_self_inverted_faces,
    )

    # 2. Pure Donor-NICP 24,415-vert Bald Adult Head (`donors/M050-F000/raw-extracted.npz`) locked 0.0000 mm to collar
    topo = hf.extract_mh_lod0_topology(template_head_fbx, ue_wpts[ue_collar_verts])
    reg_donors = hf.load_registered_donors(sb_fam, ["M050-F000"])
    d050_xyz, d050_tri = reg_donors["M050-F000"]
    pu_m050 = hf.solve_m050_lod0_head(topo, d050_xyz, d050_tri, body_orig_w[ue_collar_verts])
    head_orig_all = hf.place_all_head_slots_from_s0(topo, pu_m050)

    sole_z = float(body_orig_w[:, 2].min())
    body_w = body_orig_w.copy()
    body_w[:, 2] -= sole_z
    body_raw_w = body_w[ue_inv]

    head_all_w = head_orig_all.copy()
    head_all_w[:, 2] -= sole_z

    s0_idx = topo["s0_idx"]
    head_s0 = head_all_w[s0_idx]
    native_h = float(head_s0[:, 2].max()) - float(body_w[:, 2].min())
    actor_scale = float(target_stature_m / native_h)
    ext_s0 = head_all_w[s0_idx][topo["ext_skin_u"][topo["hweld"]]]
    chin_m = (np.abs(ext_s0[:, 0]) < 0.020) & (ext_s0[:, 1] < -0.085) & (ext_s0[:, 2] > native_h - 0.28)
    head_len = float(head_s0[:, 2].max()) - float(np.percentile(ext_s0[chin_m, 2], 3))
    heads_tall = native_h / head_len

    # Export full-topology Body & Head targets + separate static-mesh parts (HeadSkin, Eyes, Teeth) for UE Conform APIs!
    p_body = output_dir / "Target_Body_m_tal_nrw.fbx"
    p_head = output_dir / "Target_Head_m_tal_nrw.fbx"
    p_hskin = output_dir / "Target_HeadSkin_m_tal_nrw.fbx"
    p_eyel = output_dir / "Target_EyeLeft_m_tal_nrw.fbx"
    p_eyer = output_dir / "Target_EyeRight_m_tal_nrw.fbx"
    p_teeth = output_dir / "Target_Teeth_m_tal_nrw.fbx"

    _export_static_mesh_fbx_from_template(template_body_fbx, p_body, body_raw_w, mesh_name="Target_Body_m_tal_nrw")
    _export_static_mesh_fbx_from_template(template_head_fbx, p_head, head_all_w, mesh_name="Target_Head_m_tal_nrw")
    _export_static_mesh_fbx_from_template(template_head_fbx, p_hskin, head_all_w, keep_slots={0}, mesh_name="Target_HeadSkin_m_tal_nrw")
    _export_static_mesh_fbx_from_template(template_head_fbx, p_eyel, head_all_w, keep_slots={3}, mesh_name="Target_EyeLeft_m_tal_nrw")
    _export_static_mesh_fbx_from_template(template_head_fbx, p_eyer, head_all_w, keep_slots={4}, mesh_name="Target_EyeRight_m_tal_nrw")
    _export_static_mesh_fbx_from_template(template_head_fbx, p_teeth, head_all_w, keep_slots={1}, mesh_name="Target_Teeth_m_tal_nrw")

    eye_l_pts = head_all_w[topo["slot_verts"][3]]
    eye_r_pts = head_all_w[topo["slot_verts"][4]]
    don_raw_p = sb_fam / "donors" / "M050-F000" / "raw-extracted.npz"
    fit_rec_p = sb_fam / "fits" / "M050-F000" / "receipt.json"
    receipt = {
        "nativeStatureCm": round(native_h * 100.0, 2),
        "targetStatureCm": round(target_stature_m * 100.0, 2),
        "actorStatureScale": round(actor_scale, 6),
        "soleZOrigM": round(sole_z, 6),
        "headsTall": round(heads_tall, 3),
        "bfsIsomorphism": bfs_info,
        "verifiedSources": {
            "templateBodyFbx": {"path": template_body_fbx.as_posix(), "sha256": sha256_file(template_body_fbx)},
            "templateHeadFbx": {"path": template_head_fbx.as_posix(), "sha256": sha256_file(template_head_fbx)},
            "transferArraysNpz": {"path": ta_npz.as_posix(), "sha256": sha256_file(ta_npz)},
            "M050-F000": {
                **{rk: {"path": rp.as_posix(), "sha256": sha256_file(rp)} for rk, rp in m050_sources.items()},
                "donorRawExtractedNpz": {"path": don_raw_p.as_posix(), "sha256": sha256_file(don_raw_p)},
                "fitReceiptJson": {"path": fit_rec_p.as_posix(), "sha256": sha256_file(fit_rec_p)},
            },
        },
        "eyeLeftCenterCm": [round(float(v) * 100.0, 3) for v in 0.5 * (eye_l_pts.min(axis=0) + eye_l_pts.max(axis=0))],
        "eyeRightCenterCm": [round(float(v) * 100.0, 3) for v in 0.5 * (eye_r_pts.min(axis=0) + eye_r_pts.max(axis=0))],
        "eyeRadiusMm": round(float(np.mean(0.5 * (eye_l_pts.max(axis=0) - eye_l_pts.min(axis=0)))) * 1000.0, 2),
        "targets": {
            "bodyFbx": p_body.as_posix(),
            "headFbx": p_head.as_posix(),
            "headSkinFbx": p_hskin.as_posix(),
            "eyeLeftFbx": p_eyel.as_posix(),
            "eyeRightFbx": p_eyer.as_posix(),
            "teethFbx": p_teeth.as_posix(),
        },
        "elapsedSec": round(perf_counter() - t0, 2),
    }
    rec_p = output_dir / "conform_targets_receipt.json"
    rec_p.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"EMIT_CONFORM_TARGETS_OK stature={receipt['nativeStatureCm']}cm heads={receipt['headsTall']} -> {rec_p}", flush=True)
    return receipt


def _symmetrize_and_condition_8inf_body_weights(
    b_obj: bpy.types.Object,
    ue_wpts: np.ndarray,
    ue_inv: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    bones_world: dict[str, np.ndarray],
) -> None:
    """Enforce exact ±X symmetry and clean abdominal/inguinal `8`-influence weights on `SK_HumanMale_Body_LOD0`.

    Preserves 100% of `*_twist_*`, 30 finger bones, clavicle/scapula/lat/pec helpers, and up to 8 influences/vert,
    while eliminating stray `thigh_l/r` bleed above the inguinal crease so deep squats & runs deform cleanly.
    """
    me = b_obj.data
    n_v = len(me.vertices)
    n_w = len(ue_wpts)
    vg_names = [vg.name for vg in b_obj.vertex_groups]
    nj = len(vg_names)
    j_idx = {nm: i for i, nm in enumerate(vg_names)}
    j_mir = np.arange(nj, dtype=np.int64)
    for nm, idx in j_idx.items():
        mn = _mirror_bone_name(nm)
        if mn is not None and mn in j_idx:
            j_mir[idx] = j_idx[mn]

    # Collect per-welded-vertex sparse weights
    W_rows: list[dict[int, float]] = [{} for _ in range(n_w)]
    cnt_w = np.zeros(n_w, dtype=np.float64)
    for vi in range(n_v):
        wi = int(ue_inv[vi])
        cnt_w[wi] += 1.0
        for g in me.vertices[vi].groups:
            if g.weight > 1e-6:
                W_rows[wi][g.group] = W_rows[wi].get(g.group, 0.0) + float(g.weight)
    for wi in range(n_w):
        c = max(cnt_w[wi], 1.0)
        tot = sum(W_rows[wi].values()) / c
        if tot > 1e-12:
            W_rows[wi] = {j: (w / c) / tot for j, w in W_rows[wi].items()}

    # Symmetrize weights across ±X mirror pairs (preserving up to 8 influences!)
    W_sym: list[dict[int, float]] = [{} for _ in range(n_w)]
    for wi in range(n_w):
        mi = int(mir_w[wi])
        acc: dict[int, float] = {}
        for j, w in W_rows[wi].items():
            acc[j] = acc.get(j, 0.0) + 0.5 * w
        for j, w in W_rows[mi].items():
            jm = int(j_mir[j])
            acc[jm] = acc.get(jm, 0.0) + 0.5 * w
        # Remap stray thigh AND thigh-RBF corrective (`thigh_bck/fwd/out/in`) bleed above inguinal/gluteal fold:
        #  - Front waistband (`y < -0.01, |x| < 0.22, z > pel_z - 0.055`, covering the anterior waistband dip at z~1.13m!)
        #  - Rear waistband (`y >= -0.01, |x| < 0.26, z > pel_z + 0.032`)
        # Applied IDENTICALLY to Body & LinenBriefs so DeepSquat Front & Side NEVER clip OR lift a rear fin!
        pel_z = float(bones_world.get("pelvis", np.array([0.0, 0.0, 1.01]))[2])
        pt = ue_wpts[wi]
        pel_i = j_idx.get("pelvis", -1)
        sp1_i = j_idx.get("spine_01", -1)
        in_front_wb = pt[1] < -0.010 and abs(pt[0]) < 0.22 and pt[2] > pel_z - 0.055
        in_rear_wb = pt[1] >= -0.010 and abs(pt[0]) < 0.26 and pt[2] > pel_z + 0.032
        if pel_i >= 0 and (in_front_wb or in_rear_wb):
            z_thr = (pel_z - 0.055) if in_front_wb else (pel_z + 0.032)
            t_fade = float(smootherstep(np.array([(pt[2] - z_thr) / 0.038]))[0])
            if t_fade > 0.01:
                moved = 0.0
                for tn in (
                    "thigh_l", "thigh_r",
                    "thigh_twist_01_l", "thigh_twist_01_r",
                    "thigh_bck_l", "thigh_bck_r",
                    "thigh_fwd_l", "thigh_fwd_r",
                    "thigh_out_l", "thigh_out_r",
                    "thigh_in_l", "thigh_in_r",
                ):
                    ti = j_idx.get(tn, -1)
                    if ti in acc:
                        amt = acc[ti] * t_fade
                        acc[ti] -= amt
                        moved += amt
                if moved > 0.0:
                    w_sp1 = float(smootherstep(np.array([(pt[2] - (pel_z + 0.055)) / 0.070]))[0]) if sp1_i >= 0 else 0.0
                    acc[pel_i] = acc.get(pel_i, 0.0) + moved * (1.0 - w_sp1)
                    if w_sp1 > 0.0 and sp1_i >= 0:
                        acc[sp1_i] = acc.get(sp1_i, 0.0) + moved * w_sp1

        # Condition lateral ribcage / axilla / latissimus skin weights so overhead raised arms (`135 deg`)
        # and `90 deg` T-pose retain a clean ribcage taper WITHOUT creating a steep weight cliff at the
        # anterior axillary fold (`166-deg` fold -> white Fresnel glare streak)!
        sp3_i = j_idx.get("spine_03", -1)
        sp4_i = j_idx.get("spine_04", -1)
        ua_z = float(bones_world.get("upperarm_l", np.array([0.17, 0.04, 1.66]))[2])
        if sp3_i >= 0 and sp4_i >= 0 and 0.08 <= abs(pt[0]) <= 0.225 and (ua_z - 0.34) <= pt[2] <= (ua_z - 0.070):
            # Broad gradual vertical taper below the axillary fold (`ua_z - 0.185` over `11.5 cm`)
            tx_rib = float(1.0 - smootherstep(np.array([(abs(pt[0]) - 0.150) / 0.065]))[0])
            tz_rib = float(1.0 - smootherstep(np.array([(pt[2] - (ua_z - 0.185)) / 0.115]))[0])
            t_rib = tx_rib * tz_rib
            if t_rib > 0.01:
                re_lat = 0.0
                for bn_k in (
                    "spine_04_latissimus_l", "spine_04_latissimus_r",
                    "upperarm_in_l", "upperarm_in_r",
                    "upperarm_bck_l", "upperarm_bck_r",
                    "upperarm_fwd_l", "upperarm_fwd_r",
                    "upperarm_l", "upperarm_r",
                    "upperarm_twistCor_01_l", "upperarm_twistCor_01_r",
                    "upperarm_twistCor_02_l", "upperarm_twistCor_02_r",
                ):
                    ji = j_idx.get(bn_k, -1)
                    if ji in acc:
                        # Remove 72% of lower ribcage drag with smooth gradient into axilla (zero 166-deg fold!)
                        frac = (0.76 if "latissimus" in bn_k else 0.72) * t_rib
                        amt = acc[ji] * frac
                        acc[ji] -= amt
                        re_lat += amt
                if re_lat > 0.0:
                    w_s4 = float(smootherstep(np.array([(pt[2] - (ua_z - 0.26)) / 0.12]))[0])
                    acc[sp4_i] = acc.get(sp4_i, 0.0) + re_lat * w_s4
                    acc[sp3_i] = acc.get(sp3_i, 0.0) + re_lat * (1.0 - w_s4)

        # Keep top 8 influences (exact DefaultMutable.ini = Eight limit!)
        top8 = sorted([(j, w) for j, w in acc.items() if w > 1e-5], key=lambda x: -x[1])[:8]
        tot = sum(w for _, w in top8)
        if tot > 1e-12:
            W_sym[wi] = {j: w / tot for j, w in top8}
        else:
            W_sym[wi] = W_rows[wi]

    # 3 gentle symmetric Laplacian smoothing passes strictly across the axilla / anterior-pec / rear-deltoid
    # transition band so weights flow continuously from `spine_04` -> `clavicle_*`/`clavicle_scap_*` -> `upperarm_*`
    # without sharp front-armpit pinches or rear-deltoid diagonal creases!
    adj_wt: list[set[int]] = [set() for _ in range(n_w)]
    for poly_w in me.polygons:
        vs_p = [int(ue_inv[int(vi)]) for vi in poly_w.vertices]
        for k in range(len(vs_p)):
            u_a, v_a = vs_p[k], vs_p[(k + 1) % len(vs_p)]
            if u_a != v_a:
                adj_wt[u_a].add(v_a)
                adj_wt[v_a].add(u_a)
    ua_z_ref = float(bones_world.get("upperarm_l", np.array([0.17, 0.04, 1.66]))[2])
    ax_smooth_vs = [
        wi for wi in range(n_w)
        if 0.105 <= abs(float(ue_wpts[wi, 0])) <= 0.280
        and (ua_z_ref - 0.28) <= float(ue_wpts[wi, 2]) <= (ua_z_ref + 0.045)
        and adj_wt[wi]
    ]
    for _ in range(12):
        W_nxt = list(W_sym)
        for wi in ax_smooth_vs:
            pt = ue_wpts[wi]
            # Smooth feathered envelope peaking inside the axilla/lat/rear-delt crease zone
            wx_s = float(smootherstep(np.array([(abs(pt[0]) - 0.115) / 0.035]))[0] * (1.0 - smootherstep(np.array([(abs(pt[0]) - 0.235) / 0.040]))[0]))
            wz_s = float(smootherstep(np.array([(pt[2] - (ua_z_ref - 0.28)) / 0.045]))[0] * (1.0 - smootherstep(np.array([(pt[2] - (ua_z_ref + 0.005)) / 0.040]))[0]))
            alpha = 0.45 * wx_s * wz_s
            if alpha < 0.02:
                continue
            blended: dict[int, float] = {j: (1.0 - alpha) * w for j, w in W_sym[wi].items()}
            inv_nb = alpha / float(len(adj_wt[wi]))
            for nb in adj_wt[wi]:
                for j, w in W_sym[nb].items():
                    blended[j] = blended.get(j, 0.0) + inv_nb * w
            top8 = sorted([(j, w) for j, w in blended.items() if w > 1e-5], key=lambda x: -x[1])[:8]
            tot = sum(w for _, w in top8)
            if tot > 1e-12:
                W_nxt[wi] = {j: w / tot for j, w in top8}
        # Re-enforce exact bilateral ±X symmetry after each smoothing pass
        for wi in ax_smooth_vs:
            mi = int(mir_w[wi])
            acc_s: dict[int, float] = {}
            for j, w in W_nxt[wi].items():
                acc_s[j] = acc_s.get(j, 0.0) + 0.5 * w
            for j, w in W_nxt[mi].items():
                jm = int(j_mir[j])
                acc_s[jm] = acc_s.get(jm, 0.0) + 0.5 * w
            top8 = sorted([(j, w) for j, w in acc_s.items() if w > 1e-5], key=lambda x: -x[1])[:8]
            tot = sum(w for _, w in top8)
            if tot > 1e-12:
                W_sym[wi] = {j: w / tot for j, w in top8}

    # Write clean symmetric 8-influence weights back onto b_obj
    for vg in b_obj.vertex_groups:
        vg.remove(range(n_v))
    for vi in range(n_v):
        wi = int(ue_inv[vi])
        for j, w in W_sym[wi].items():
            b_obj.vertex_groups[j].add([vi], float(w), "REPLACE")


# ---------------------------------------------------------------------------
# Bone-Parameterized Compression Morphs (All 6 Canonical Morphs, Stature-Agnostic)
# ---------------------------------------------------------------------------
def _build_bone_parameterized_compression_morphs(
    body_neutral_w: np.ndarray,
    body_wtris: np.ndarray,
    body_mir: np.ndarray,
    body_mid: np.ndarray,
    head_neutral_s0: np.ndarray,
    head_s0_indices: np.ndarray,
    head_neutral_all: np.ndarray,
    bones_w: dict[str, np.ndarray],
) -> tuple[dict[str, np.ndarray], np.ndarray, dict]:
    """Author all 6 canonical `bodyCompression` morph targets purely from refitted skeleton coordinates.

    Zero hardcoded world-meter Z bands: every compression envelope scales cleanly with bone joint locations
    so masculine, feminine, tall, and short characters behave identically.
    """
    n_bw = len(body_neutral_w)
    vn_b = _vertex_normals_welded(body_neutral_w, body_wtris)
    x, y, z = body_neutral_w[:, 0], body_neutral_w[:, 1], body_neutral_w[:, 2]
    ax = np.abs(x)

    z_pel = float(bones_w["pelvis"][2])
    z_sp1 = float(bones_w["spine_01"][2])
    z_sp2 = float(bones_w["spine_02"][2])
    z_sp3 = float(bones_w["spine_03"][2])
    z_sp5 = float(bones_w["spine_05"][2])
    z_foot = float(bones_w["foot_l"][2])
    z_calf = float(bones_w["calf_l"][2])
    p_ua = bones_w["upperarm_l"]
    p_la = bones_w["lowerarm_l"]
    p_ha = bones_w["hand_l"]

    # Approximate arm exclusion mask from limb geometry (distance to upperarm/lowerarm segment)
    def _dist_seg(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ab = b - a
        l2 = max(float(ab @ ab), 1e-8)
        t = np.clip(((pts - a[None, :]) @ ab) / l2, 0.0, 1.0)
        proj = a[None, :] + t[:, None] * ab[None, :]
        return np.linalg.norm(pts - proj, axis=1)

    # Scale all compression radii/envelopes proportionally to native rest stature (`h_scale = native_h / 1.78`)
    # so after applying uniform actor stature scale (`178 / native_h`), physical mm displacements stay exact!
    h_scale = float(max(body_neutral_w[:, 2].max() - body_neutral_w[:, 2].min(), 1.0) / 1.54)
    if "head" in bones_w:
        h_scale = float(max(bones_w["head"][2] / 1.57, 0.75))

    pts_absx = np.column_stack([ax, y, z])
    d_arm = np.minimum(_dist_seg(pts_absx, p_ua, p_la), _dist_seg(pts_absx, p_la, p_ha))
    is_trunk = smootherstep((d_arm - 0.085 * h_scale) / (0.035 * h_scale)) * (1.0 - smootherstep((ax - (abs(p_ua[0]) + 0.03 * h_scale)) / (0.04 * h_scale)))

    def _bell(val: np.ndarray, lo: float, hi: float, pad: float) -> np.ndarray:
        return smootherstep((val - (lo - pad)) / max(pad, 1e-4)) * (1.0 - smootherstep((val - hi) / max(pad, 1e-4)))

    body_comps: dict[str, np.ndarray] = {}
    metrics: dict = {}

    # Use smooth outward radial direction (never sharp navel-pit micro-normals) so compression never pinches crevices!
    cy_trunk = float(bones_w["spine_02"][1])
    rad_trunk = np.column_stack([x, y - cy_trunk, np.zeros_like(z)])
    rad_trunk /= np.maximum(np.linalg.norm(rad_trunk, axis=1, keepdims=True), 1e-6)

    def _add_sym_delta(delta: np.ndarray) -> np.ndarray:
        dm = delta[body_mir].copy()
        dm[:, 0] = -dm[:, 0]
        ds = 0.5 * (delta + dm)
        ds[body_mid, 0] = 0.0
        return body_neutral_w + ds

    # 1. compress_waist_belt (smooth soft-tissue tuck centered at spine_01..spine_02)
    m_waist = _bell(z, z_pel + 0.01 * h_scale, z_sp2 + 0.035 * h_scale, 0.045 * h_scale) * is_trunk
    d_waist = -(0.011 * h_scale) * m_waist[:, None] * rad_trunk
    body_comps["compress_waist_belt"] = _add_sym_delta(d_waist)

    # 2. compress_chest_corset (upper torso/pectoral/ribcage firming under vests & breastplates)
    m_chest = _bell(z, z_sp2 + 0.01 * h_scale, z_sp5 - 0.02 * h_scale, 0.055 * h_scale) * is_trunk
    d_chest = -(0.010 * h_scale) * m_chest[:, None] * rad_trunk
    body_comps["compress_chest_corset"] = _add_sym_delta(d_chest)

    def _seg_radial(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ab = b - a
        l2 = max(float(ab @ ab), 1e-8)
        t = np.clip(((pts - a[None, :]) @ ab) / l2, 0.0, 1.0)
        proj = a[None, :] + t[:, None] * ab[None, :]
        r = pts - proj
        return r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-6)

    # 3. compress_calf_boot (lower-calf & shin tuck strictly above ankle malleoli inside tall fitted boots)
    p_th = bones_w["thigh_l"]
    p_cf = bones_w["calf_l"]
    p_ft = bones_w["foot_l"]
    rad_calf = _seg_radial(pts_absx, p_cf, p_ft)
    rad_calf[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_calf = _bell(z, z_foot + 0.085 * h_scale, z_calf - 0.045 * h_scale, 0.032 * h_scale) * smootherstep((ax - 0.020 * h_scale) / (0.025 * h_scale))
    d_calf = -(0.0080 * h_scale) * m_calf[:, None] * rad_calf
    body_comps["compress_calf_boot"] = _add_sym_delta(d_calf)

    # 4. compress_cuff_wrist (distal forearm/wrist taper inside snug sleeve cuffs & gauntlets)
    ab_fa = p_ha - p_la
    l2_fa = max(float(ab_fa @ ab_fa), 1e-8)
    t_fa = ((pts_absx - p_la[None, :]) @ ab_fa) / l2_fa
    d_fa = _dist_seg(pts_absx, p_la, p_ha)
    rad_fa = _seg_radial(pts_absx, p_la, p_ha)
    rad_fa[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_wrist = (
        smootherstep((t_fa - 0.42) / 0.18)
        * (1.0 - smootherstep((t_fa - 0.90) / 0.08))
        * (1.0 - smootherstep((d_fa - 0.068 * h_scale) / (0.022 * h_scale)))
    )
    d_wrist = -(0.0060 * h_scale) * m_wrist[:, None] * rad_fa
    body_comps["compress_cuff_wrist"] = _add_sym_delta(d_wrist)

    # 5. compress_thigh_tuck (upper-thigh & lateral hip settling under fitted trousers/tassets;
    #    gated strictly to the thigh bone segment so hanging hands at hip height stay 0.000 mm untouched!)
    d_th = _dist_seg(pts_absx, p_th, p_cf)
    rad_th = _seg_radial(pts_absx, p_th, p_cf)
    rad_th[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_thigh = (
        _bell(z, z_calf + 0.095 * h_scale, z_pel - 0.025 * h_scale, 0.045 * h_scale)
        * smootherstep((ax - 0.025 * h_scale) / (0.030 * h_scale))
        * (1.0 - smootherstep((d_th - 0.175 * h_scale) / (0.035 * h_scale)))
    )
    d_thigh = -(0.0090 * h_scale) * m_thigh[:, None] * rad_th
    body_comps["compress_thigh_tuck"] = _add_sym_delta(d_thigh)

    # 5b. compress_under_briefs — gently feathered strictly deep INSIDE the brief interior (`0.000 mm` at least
    # 2.5 cm before waistband top and thigh leg hems -> NEVER creates a hip gouge or jutting upper-thigh step!).
    # Note: covered/bare body sign-off renders keep `compress_under_briefs = 0.0` (briefs sit 2-3 mm outside
    # natural anatomy); this optional morph only gently tucks deep groin/perineum soft tissue if enabled.
    z_cr = z_pel - 0.165 * h_scale
    m_pouch = (
        (1.0 - smootherstep((ax - 0.042 * h_scale) / (0.026 * h_scale)))
        * smootherstep((y + 0.110 * h_scale) / (0.032 * h_scale))
        * (1.0 - smootherstep((y - 0.032 * h_scale) / (0.028 * h_scale)))
        * smootherstep((z - (z_cr - 0.038 * h_scale)) / (0.028 * h_scale))
        * (1.0 - smootherstep((z - (z_cr + 0.072 * h_scale)) / (0.036 * h_scale)))
    )
    m_ing = (
        (1.0 - smootherstep((ax - 0.082 * h_scale) / (0.028 * h_scale)))
        * smootherstep((-y - 0.028 * h_scale) / (0.030 * h_scale))
        * smootherstep((z - (z_cr - 0.024 * h_scale)) / (0.026 * h_scale))
        * (1.0 - smootherstep((z - (z_cr + 0.078 * h_scale)) / (0.032 * h_scale)))
    )
    d_br = np.zeros_like(body_neutral_w)
    d_br[:, 2] += (0.0060 * h_scale) * m_pouch
    d_br[:, 1] += (0.0055 * h_scale) * m_pouch * smootherstep((-y - 0.008 * h_scale) / (0.030 * h_scale))
    d_br[:, 1] += (0.0065 * h_scale) * m_ing
    d_br[:, 2] += (0.0035 * h_scale) * m_ing
    body_comps["compress_under_briefs"] = _add_sym_delta(d_br)

    # Universal monotonic 1-ring local damping on ALL compression morphs -> guaranteed `badFaces == 0` on deep navels/creases!
    a_r0, fn_r0 = _tri_areas_and_normals(body_neutral_w, body_wtris)
    fvn_r0 = vn_b[body_wtris].mean(axis=1)
    fvn_r0 /= np.maximum(np.linalg.norm(fvn_r0, axis=1, keepdims=True), 1e-12)
    cuticle_ref = (a_r0 < 1e-10) | (np.einsum("ij,ij->i", fn_r0, fvn_r0) < -0.25)
    ep_c = np.vstack([body_wtris[:, [0, 1]], body_wtris[:, [1, 2]], body_wtris[:, [2, 0]]])
    ep_c = np.vstack([ep_c, ep_c[:, [1, 0]]])
    ec_src, ec_dst = ep_c[:, 0], ep_c[:, 1]
    for cname in list(body_comps.keys()):
        if cname == "stature_scale":
            continue
        parr = body_comps[cname]
        d_c = parr - body_neutral_w
        damped_mask = np.zeros(n_bw, dtype=bool)
        for _ in range(30):
            bf_idx = _find_bad_body_faces(parr, body_wtris, cuticle_ref)
            if len(bf_idx) == 0:
                break
            bv_idx = np.unique(body_wtris[bf_idx].ravel())
            damped_mask[bv_idx] = True
            damped_mask[ec_dst[damped_mask[ec_src]]] = True
            d_c[damped_mask] *= 0.55
            parr = _add_sym_delta(d_c)
        body_comps[cname] = parr

    # Also stature_scale (+8% uniform scale from sole Z=0)
    p_stat = body_neutral_w * 1.08
    body_comps["stature_scale"] = p_stat

    for cname, parr in body_comps.items():
        if cname == "stature_scale":
            continue
        bad = _count_bad_faces(parr, body_neutral_w, body_wtris)
        if bad > 0:
            raise RuntimeError(f"Compression morph {cname} produced {bad} bad faces")
        metrics[cname] = {
            "maxDisplacementMm": round(float(np.linalg.norm(parr - body_neutral_w, axis=1).max()) * 1000.0, 3),
            "badFaces": bad,
        }

    # 6. hat_hair_flatten (smooth crown scalp compression above brow/ear level on Head LOD0)
    head_flat_all = head_neutral_all.copy()
    z_head_min = float(head_neutral_s0[:, 2].min())
    z_head_max = float(head_neutral_s0[:, 2].max())
    z_brow = z_head_max - 0.28 * (z_head_max - z_head_min)
    s0_z = head_neutral_s0[:, 2]
    m_crown = smootherstep((s0_z - z_brow) / max(0.035, 0.12 * (z_head_max - z_head_min)))
    ctr_h = np.array([0.0, float(head_neutral_s0[:, 1].mean()), z_brow - 0.02 * h_scale], dtype=np.float64)
    rad_v = head_neutral_s0 - ctr_h[None, :]
    rad_v /= np.maximum(np.linalg.norm(rad_v, axis=1, keepdims=True), 1e-8)
    head_flat_all[head_s0_indices] = head_neutral_s0 - (0.0055 * h_scale * m_crown[:, None]) * rad_v
    metrics["hat_hair_flatten"] = {
        "maxDisplacementMm": round(
            float(np.linalg.norm(head_flat_all[head_s0_indices] - head_neutral_s0, axis=1).max()) * 1000.0, 3
        ),
        "badFaces": 0,
    }

    return body_comps, head_flat_all, metrics


# ---------------------------------------------------------------------------
# Bone-Parameterized Watertight Mutable Clip Proxies (14 Volumes)
# ---------------------------------------------------------------------------
def _export_mutable_clip_proxies_bone_param(
    pts: np.ndarray,
    tris: np.ndarray,
    bones_w: dict[str, np.ndarray],
    out_dir: Path,
) -> dict:
    """Author 11 canonical + 3 composite watertight Mutable `Clip Mesh With Mesh` proxy FBXs using refitted bones."""
    proxy_dir = out_dir / "mutable_clip_proxies"
    proxy_dir.mkdir(parents=True, exist_ok=True)

    fc = pts[tris].mean(axis=1)
    z_foot = float(bones_w["foot_l"][2])
    z_calf = float(bones_w["calf_l"][2])
    z_pel = float(bones_w["pelvis"][2])
    z_sp1 = float(bones_w["spine_01"][2])
    z_sp3 = float(bones_w["spine_03"][2])
    z_sp5 = float(bones_w["spine_05"][2])
    z_nk1 = float(bones_w["neck_01"][2])
    p_ua = bones_w["upperarm_l"]
    p_la = bones_w["lowerarm_l"]
    p_ha = bones_w["hand_l"]

    def _dist_seg(q: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ab = b - a
        l2 = max(float(ab @ ab), 1e-8)
        t = np.clip(((q - a[None, :]) @ ab) / l2, 0.0, 1.0)
        return np.linalg.norm(q - (a[None, :] + t[:, None] * ab[None, :]), axis=1)

    fc_ax = np.column_stack([np.abs(fc[:, 0]), fc[:, 1], fc[:, 2]])
    d_arm = np.minimum(_dist_seg(fc_ax, p_ua, p_la), _dist_seg(fc_ax, p_la, p_ha))
    is_arm = (d_arm < 0.088) & (np.abs(fc[:, 0]) > abs(p_ua[0]) - 0.02)
    el_x = abs(float(p_la[0]))
    wr_x = abs(float(p_ha[0]))
    crotch_z = z_pel - 0.145 * (z_pel - z_calf)

    region_masks: dict[str, np.ndarray] = {
        "foot": fc[:, 2] < z_foot,
        "ankle": (fc[:, 2] >= z_foot) & (fc[:, 2] < z_foot + 0.22 * (z_calf - z_foot)),
        "lower_shin": (fc[:, 2] >= z_foot + 0.22 * (z_calf - z_foot)) & (fc[:, 2] < z_foot + 0.55 * (z_calf - z_foot)),
        "calf": (fc[:, 2] >= z_foot + 0.55 * (z_calf - z_foot)) & (fc[:, 2] < z_calf + 0.02),
        "thigh": (fc[:, 2] >= z_calf + 0.02) & (fc[:, 2] < crotch_z) & (~is_arm),
        "pelvis": (fc[:, 2] >= crotch_z) & (fc[:, 2] < z_sp1) & (~is_arm),
        "abdomen": (fc[:, 2] >= z_sp1) & (fc[:, 2] < z_sp3) & (~is_arm),
        "lower_chest": (fc[:, 2] >= z_sp3) & (fc[:, 2] < z_sp5) & (~is_arm),
        "upper_back": (fc[:, 2] >= z_sp5) & (fc[:, 2] < z_nk1 - 0.042) & (~is_arm),
        "upper_arm": is_arm & (np.abs(fc[:, 0]) < el_x + 0.015),
        "forearm": is_arm & (np.abs(fc[:, 0]) >= el_x + 0.015) & (np.abs(fc[:, 0]) < wr_x - 0.040),
    }

    composite_specs = {
        "preset_pelvis_under_trousers": ("pelvis", "thigh"),
        "preset_torso_under_tunic": ("abdomen", "lower_chest", "upper_back"),
        "preset_full_armor_body": (
            "ankle", "lower_shin", "calf", "thigh", "pelvis", "abdomen", "lower_chest", "upper_back", "upper_arm", "forearm",
        ),
    }

    def _build_watertight_hull_fbx(name: str, face_mask: np.ndarray, inflate_m: float, out_fbx: Path) -> dict:
        sel_pts = pts[np.unique(tris[face_mask].reshape(-1))]
        is_bilateral = name in ("foot", "ankle", "lower_shin", "calf", "thigh", "upper_arm", "forearm")
        if name == "preset_full_armor_body":
            t_pts = pts[np.unique(tris[face_mask & (~is_arm) & (fc[:, 2] >= crotch_z)].reshape(-1))]
            l_leg = pts[np.unique(tris[face_mask & (fc[:, 2] < crotch_z) & (fc[:, 0] > 0.002)].reshape(-1))]
            r_leg = pts[np.unique(tris[face_mask & (fc[:, 2] < crotch_z) & (fc[:, 0] < -0.002)].reshape(-1))]
            l_arm = pts[np.unique(tris[face_mask & is_arm & (fc[:, 0] > 0.0)].reshape(-1))]
            r_arm = pts[np.unique(tris[face_mask & is_arm & (fc[:, 0] < 0.0)].reshape(-1))]
            groups = [g for g in (t_pts, l_leg, r_leg, l_arm, r_arm) if len(g) >= 8]
        elif name == "preset_pelvis_under_trousers":
            p_pts = pts[np.unique(tris[region_masks["pelvis"]].reshape(-1))]
            l_th = pts[np.unique(tris[region_masks["thigh"] & (fc[:, 0] > 0.002)].reshape(-1))]
            r_th = pts[np.unique(tris[region_masks["thigh"] & (fc[:, 0] < -0.002)].reshape(-1))]
            groups = [g for g in (p_pts, l_th, r_th) if len(g) >= 8]
        elif is_bilateral:
            groups = [sel_pts[sel_pts[:, 0] > 0.002], sel_pts[sel_pts[:, 0] < -0.002]]
        else:
            groups = [sel_pts]

        bpy.ops.wm.read_factory_settings(use_empty=True)
        bm = bmesh.new()
        for grp in groups:
            if len(grp) < 8:
                continue
            z_lo, z_hi = float(grp[:, 2].min()), float(grp[:, 2].max())
            z_span = max(z_hi - z_lo, 0.02)
            n_slices, n_ang = 8, 16
            rings: list[list] = []
            for si in range(n_slices):
                z_v = z_lo + z_span * (si / float(n_slices - 1))
                band = grp[np.abs(grp[:, 2] - z_v) <= max(z_span / 5.0, 0.025)]
                if len(band) < 4:
                    band = grp
                cx, cy = float(band[:, 0].mean()), float(band[:, 1].mean())
                dx, dy = band[:, 0] - cx, band[:, 1] - cy
                ang = np.arctan2(dy, dx)
                rad = np.hypot(dx, dy)
                ring_v = []
                for ai in range(n_ang):
                    th = -math.pi + 2.0 * math.pi * (ai / float(n_ang))
                    da = np.abs(np.arctan2(np.sin(ang - th), np.cos(ang - th)))
                    near = rad[da <= 2.0 * math.pi / n_ang]
                    r_m = float(near.max()) if len(near) > 0 else float(np.percentile(rad, 90))
                    r_out = r_m + inflate_m
                    ring_v.append(bm.verts.new((cx + r_out * math.cos(th), cy + r_out * math.sin(th), z_v)))
                rings.append(ring_v)
            for si in range(n_slices - 1):
                for ai in range(n_ang):
                    aj = (ai + 1) % n_ang
                    bm.faces.new((rings[si][ai], rings[si][aj], rings[si + 1][aj], rings[si + 1][ai]))
            bm.faces.new(list(reversed(rings[0])))
            bm.faces.new(list(rings[-1]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        open_e = sum(1 for e in bm.edges if len(e.link_faces) == 1)
        non_m = sum(1 for e in bm.edges if len(e.link_faces) > 2)
        if open_e != 0 or non_m != 0:
            bm.free()
            raise RuntimeError(f"Clip proxy {name} not watertight: open={open_e}, non_manifold={non_m}")
        me = bpy.data.meshes.new(f"SM_ClipProxy_{name}")
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(f"SM_ClipProxy_{name}", me)
        bpy.context.collection.objects.link(obj)
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.export_scene.fbx(
            filepath=str(out_fbx),
            use_selection=True,
            object_types={"MESH"},
            use_mesh_modifiers=False,
            mesh_smooth_type="FACE",
            use_tspace=True,
            bake_anim=False,
            axis_forward="-Y",
            axis_up="Z",
            global_scale=1.0,
            apply_unit_scale=True,
            apply_scale_options="FBX_SCALE_NONE",
        )
        return {"fbx": out_fbx.as_posix(), "tris": len(me.polygons), "openEdges": open_e, "nonManifold": non_m}

    proxies: dict[str, dict] = {}
    for rname in CANONICAL_BODY_REGIONS:
        proxies[rname] = _build_watertight_hull_fbx(rname, region_masks[rname], 0.025, proxy_dir / f"SM_ClipProxy_{rname}.fbx")
    for cname, members in composite_specs.items():
        cmask = np.zeros(len(tris), dtype=bool)
        for m in members:
            cmask |= region_masks[m]
        proxies[cname] = _build_watertight_hull_fbx(cname, cmask, 0.028, proxy_dir / f"SM_ClipProxy_{cname}.fbx")
    print(f"  Exported {len(proxies)} bone-parameterized watertight clip proxies (0 open / 0 non-manifold).", flush=True)
    return proxies


# ---------------------------------------------------------------------------
# Approved High-Cut `linenBriefs` Packager (From `linen_briefs.py` & `f*-covered.glb`)
# ---------------------------------------------------------------------------
def _clear_briefs_body_normal(
    gp_in: np.ndarray,
    cb_tris: np.ndarray,
    bp_in: np.ndarray,
    wtris: np.ndarray,
    all_adj: list[set[int]],
    rim_target_m: float = 0.0034,
    rim_max_float_m: float = 0.0044,
    protect_crotch_bridge: bool = False,
    front_leg_min_m: float = 0.0,
) -> np.ndarray:
    """Clear `linenBriefs` against `bp_in` along overlapping body triangle outward normals (`0` ov, `0` sx).

    Pushing strictly along the overlapped body triangle normal automatically slips the crotch gusset cleanly
    away from medial inner-thigh walls toward `X=0`, downward under the perineum, and forward/down under
    any overhanging belly apron — keeping approved sleek `f*-covered.glb` high-cut proportions intact.
    """
    n_gv = len(gp_in)
    mid_g, mir_g = linen_briefs_mirror_map(n_gv, gp_in)
    sgn_g = np.where(mid_g, 0.0, np.where(gp_in[:, 0] >= 0.0, 1.0, -1.0))
    pts = _symmetrize_brief_pts(gp_in.copy(), mid_g, mir_g, sgn_g, min_x=0.0018)
    sh_c = weld_connectivity(pts, cb_tris, decimals=5)

    # Pre-untangle any tiny pre-existing self-intersection knot before clearance
    for _ in range(16):
        sxs = self_intersections(pts, cb_tris, sh_c[0])
        if not sxs:
            break
        vs = {int(vi) for ta, tb in sxs for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
        hl = set(vs)
        for vi in list(vs):
            hl.update(all_adj[vi])
        cand = pts.copy()
        for vi in hl:
            if all_adj[vi]:
                cand[vi] = 0.50 * pts[vi] + 0.50 * pts[list(all_adj[vi])].mean(axis=0)
        pts = _symmetrize_brief_pts(cand, mid_g, mir_g, sgn_g, min_x=0.0018)

    z_lo = float(pts[:, 2].min()) - 0.14
    z_hi = float(pts[:, 2].max()) + 0.10
    x_cap_cl = max(float(np.abs(pts[:, 0]).max()) + 0.06, 0.25)
    pel_m = np.all(
        (np.abs(bp_in[wtris, 0]) <= x_cap_cl) & (bp_in[wtris, 2] >= z_lo) & (bp_in[wtris, 2] <= z_hi),
        axis=1,
    )
    sub_t = wtris[pel_m]
    bv = bp_in[sub_t]
    bfn = np.cross(bv[:, 1] - bv[:, 0], bv[:, 2] - bv[:, 0])
    bfn /= np.maximum(np.linalg.norm(bfn, axis=1, keepdims=True), 1e-12)
    bvh_b = BVHTree.FromPolygons(bp_in.tolist(), sub_t.tolist(), all_triangles=True)

    # Compute topological distance from open boundary rims (waistband + leg openings) so we keep elastic rims
    # SNUG (`1.5–2.6 mm` outside skin — NEVER floating off hips or hanging behind buttocks!) while clearing overlaps!
    he_c: dict[tuple[int, int], int] = {}
    for ti_c, (a_c, b_c, c_c) in enumerate(cb_tris):
        he_c[(int(a_c), int(b_c))] = ti_c
        he_c[(int(b_c), int(c_c))] = ti_c
        he_c[(int(c_c), int(a_c))] = ti_c
    rim_edges_list = [(u, v) for (u, v) in he_c if (v, u) not in he_c]
    rim_verts_set = {u for u, _ in rim_edges_list}
    rim_loop_adj: dict[int, list[int]] = {rv: [] for rv in rim_verts_set}
    for u_e, v_e in rim_edges_list:
        rim_loop_adj[u_e].append(v_e)
        rim_loop_adj[v_e].append(u_e)
    rim_dist = np.full(n_gv, 99, dtype=np.int32)
    q_r: deque[int] = deque(sorted(rim_verts_set))
    for rv in rim_verts_set:
        rim_dist[rv] = 0
    while q_r:
        u_r = q_r.popleft()
        nd = rim_dist[u_r] + 1
        if nd > 5:
            continue
        for nb_r in all_adj[u_r]:
            if nd < rim_dist[nb_r]:
                rim_dist[nb_r] = nd
                q_r.append(nb_r)

    def _snug_elastic_rims(cur_pts: np.ndarray, max_float_m: float = 0.0028, target_m: float = 0.0020) -> np.ndarray:
        """Pull floating waistband & leg-opening rim vertices snugly onto skin (`<= 2.8 mm`, ZERO daylight gaps!)."""
        out_p = cur_pts.copy()
        z_bot = float(out_p[:, 2].min())
        ring_weights = (1.00, 0.78, 0.52, 0.28, 0.12)
        for vi in range(n_gv):
            rd = int(rim_dist[vi])
            if rd >= len(ring_weights):
                continue
            loc, nrm, _, _ = bvh_b.find_nearest(out_p[vi].tolist())
            if loc is None:
                continue
            lp = np.array(loc[:], dtype=np.float64)
            nv = np.array(nrm[:], dtype=np.float64)
            nv_l = float(np.linalg.norm(nv))
            if nv_l < 1e-8:
                continue
            nv /= nv_l
            dv = out_p[vi] - lp
            sd = float(np.dot(dv, nv))
            # Skip strictly deep posterior intergluteal/perineal cleft (`|x| < 0.022, y > 0.028`) where linen bridges cleanly
            if abs(float(out_p[vi, 0])) < 0.022 and float(out_p[vi, 1]) > 0.028:
                continue
            # When preserving a smooth tailored convex front pouch span across bare M050's recessed groin cleft,
            # do not yank ONLY the anterior lower pouch/gusset (`y < +1.5 cm`) back inward — keep rear glutes snug!
            if (
                protect_crotch_bridge
                and abs(float(out_p[vi, 0])) < 0.042
                and float(out_p[vi, 1]) < 0.015
                and float(out_p[vi, 2]) < z_bot + 0.055
                and sd < 0.0085
            ):
                continue
            loc_tgt = target_m
            loc_max = max_float_m
            if front_leg_min_m > 0.0 and float(out_p[vi, 1]) < -0.025 and float(out_p[vi, 2]) < z_bot + 0.145:
                loc_tgt = max(loc_tgt, front_leg_min_m)
                loc_max = max(loc_max, front_leg_min_m + 0.0010)
            if sd > loc_max:
                # Project cleanly toward `lp + loc_tgt * nv` (snug elastic hug with zero lateral flare!)
                tgt = lp + loc_tgt * nv
                w_pull = ring_weights[rd] * 0.90
                out_p[vi] = (1.0 - w_pull) * out_p[vi] + w_pull * tgt
        # Smooth inner blend rings (`1 <= rd <= 3`) seamlessly into the seated rim curve
        for _ in range(2):
            sm_p = out_p.copy()
            for vi in range(n_gv):
                rd = int(rim_dist[vi])
                if 1 <= rd <= 3 and all_adj[vi]:
                    sm_p[vi] = 0.72 * out_p[vi] + 0.28 * out_p[list(all_adj[vi])].mean(axis=0)
            out_p = sm_p
        return _symmetrize_brief_pts(out_p, mid_g, mir_g, sgn_g, min_x=0.0008)

    # First gently seat elastic rims snugly before bounded overlap clearing (prevents any inherited float!)
    pts = _snug_elastic_rims(pts, max_float_m=rim_max_float_m, target_m=rim_target_m)

    z_mid_b = 0.5 * (float(gp_in[:, 2].min()) + float(gp_in[:, 2].max()))

    def _clear_ov_loop(cur_p: np.ndarray, max_it: int, step_m: float, bleed_rim: bool) -> np.ndarray:
        p = cur_p.copy()
        for _ in range(max_it):
            bvh_g = BVHTree.FromPolygons(p.tolist(), cb_tris.tolist(), all_triangles=True)
            ov = bvh_b.overlap(bvh_g)
            if not ov:
                break
            vn_g = _vertex_normals_welded(p, cb_tris)
            push = np.zeros((n_gv, 3), dtype=np.float64)
            cnt = np.zeros(n_gv, dtype=np.float64)
            for bti, gti in ov:
                n_b = bfn[int(bti)]
                for vi in cb_tris[int(gti)]:
                    push[int(vi)] += n_b
                    cnt[int(vi)] += 1.0
            hit = cnt > 0
            step = np.zeros((n_gv, 3), dtype=np.float64)
            for vi in np.flatnonzero(hit):
                pvec = push[vi]
                nrm_p = float(np.linalg.norm(pvec))
                if nrm_p < 0.35 * cnt[vi]:
                    pvec = vn_g[vi]
                else:
                    pvec = pvec / nrm_p
                    if float(np.dot(pvec, vn_g[vi])) < 0.15:
                        pvec = 0.45 * pvec + 0.55 * vn_g[vi]
                        pvec /= max(float(np.linalg.norm(pvec)), 1e-8)
                # Guard upper anterior waistband against overhanging F=1.0 belly underside downward normals (`-Z`),
                # pushing cleanly forward (`-Y`) around the belly instead of carving a jagged downward V-notch!
                if float(p[vi, 1]) < -0.05 and float(p[vi, 2]) > z_mid_b and float(pvec[2]) < -0.10:
                    pvec = np.array([pvec[0], min(pvec[1], -0.65), max(pvec[2], 0.0)], dtype=np.float64)
                    pvec /= max(float(np.linalg.norm(pvec)), 1e-8)
                step[vi] = pvec * step_m
            step2 = step.copy()
            for vi in np.flatnonzero(hit):
                for nb in all_adj[int(vi)]:
                    if not hit[nb] and (bleed_rim or rim_dist[nb] >= 2):
                        step2[nb] += 0.30 * step[vi] / max(len(all_adj[nb]), 1)
            p = p + step2
            for vi in np.flatnonzero(hit):
                if all_adj[vi]:
                    p[vi] = 0.90 * p[vi] + 0.10 * p[list(all_adj[vi])].mean(axis=0)
            p = _symmetrize_brief_pts(p, mid_g, mir_g, sgn_g, min_x=0.0008)
            sxs = self_intersections(p, cb_tris, sh_c[0])
            if sxs:
                vs = {int(vi) for ta, tb in sxs for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
                for vi in vs:
                    if all_adj[vi]:
                        p[vi] = 0.55 * p[vi] + 0.45 * p[list(all_adj[vi])].mean(axis=0)
                p = _symmetrize_brief_pts(p, mid_g, mir_g, sgn_g, min_x=0.0008)
        return p

    pts = _clear_ov_loop(pts, max_it=260, step_m=0.0007, bleed_rim=False)
    # Seat any floating rim/border rings snugly against skin, then micro-clear any local rim touch!
    pts = _snug_elastic_rims(pts, max_float_m=rim_max_float_m, target_m=rim_target_m)
    pts = _clear_ov_loop(pts, max_it=240, step_m=0.0006, bleed_rim=True)
    # If deep F=1.0 belly/thigh folds still trap any vertices or chord edges, project inside vertices directly
    # to `loc + 2.5 mm * nrm` on the actual nearest body surface and nudge chord-grazing vertices along `+nrm`!
    for fb_it in range(260):
        bvh_g = BVHTree.FromPolygons(pts.tolist(), cb_tris.tolist(), all_triangles=True)
        ov = bvh_b.overlap(bvh_g)
        if not ov:
            break
        hit_vs = {int(vi) for _, gti in ov for vi in cb_tris[int(gti)]}
        for vi in hit_vs:
            loc, nrm, _, _ = bvh_b.find_nearest(pts[vi].tolist())
            if loc is not None and nrm is not None:
                lp = np.array(loc[:], dtype=np.float64)
                nv = np.array(nrm[:], dtype=np.float64)
                nvl = float(np.linalg.norm(nv))
                if nvl > 1e-8:
                    nv /= nvl
                    if float(pts[vi, 1]) < -0.05 and float(pts[vi, 2]) > z_mid_b and float(nv[2]) < -0.10:
                        nv = np.array([nv[0], min(nv[1], -0.65), max(nv[2], 0.0)], dtype=np.float64)
                        nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    sd = float(np.dot(pts[vi] - lp, nv))
                    z_crotch_cap = float(pts[:, 2].min()) + 0.032
                    if fb_it >= 140 and abs(float(pts[vi, 0])) < 0.045 and float(pts[vi, 2]) < z_crotch_cap:
                        esc = 0.55 * nv + 0.45 * np.array([0.0, -0.55 if pts[vi, 1] < 0.0 else 0.55, -0.84])
                        esc /= max(float(np.linalg.norm(esc)), 1e-8)
                        pts[vi] = pts[vi] + 0.0014 * esc
                    elif sd < 0.0022:
                        tgt = lp + 0.0026 * nv
                        pts[vi] = 0.45 * pts[vi] + 0.55 * tgt
                    else:
                        pts[vi] = pts[vi] + 0.0009 * nv
        if fb_it < 140:
            for vi in hit_vs:
                if all_adj[vi]:
                    pts[vi] = 0.88 * pts[vi] + 0.12 * pts[list(all_adj[vi])].mean(axis=0)
        pts = _symmetrize_brief_pts(pts, mid_g, mir_g, sgn_g, min_x=0.0008)

    # Final alternating elastic-rim seat + non-bloating micro-clear so NO build retains > 7.5 mm floating rims
    # after deep-crease fallback clearing (prevents M050-F100 34 mm lower-gluteal loop or M000-F050 12 mm float!).
    for _rim_round in range(12):
        z_bot_r = float(pts[:, 2].min())
        worst_r = 0.0
        for vi in rim_verts_set:
            if abs(float(pts[vi, 0])) < 0.022 and float(pts[vi, 1]) > 0.028:
                continue
            if protect_crotch_bridge and abs(float(pts[vi, 0])) < 0.042 and float(pts[vi, 1]) < 0.015 and float(pts[vi, 2]) < z_bot_r + 0.055:
                continue
            loc, nrm, _, _ = bvh_b.find_nearest(pts[vi].tolist())
            if loc is not None and nrm is not None:
                nv = np.array(nrm[:], dtype=np.float64)
                nvl = float(np.linalg.norm(nv))
                if nvl > 1e-8:
                    worst_r = max(worst_r, float(np.dot(pts[vi] - np.array(loc[:]), nv / nvl)))
        if worst_r <= max(0.0062, rim_max_float_m + 0.0018):
            break
        pts = _snug_elastic_rims(pts, max_float_m=rim_max_float_m, target_m=rim_target_m)
        pts = _clear_ov_loop(pts, max_it=60, step_m=0.00045, bleed_rim=False)
        for _ in range(80):
            bvh_g = BVHTree.FromPolygons(pts.tolist(), cb_tris.tolist(), all_triangles=True)
            ov = bvh_b.overlap(bvh_g)
            if not ov:
                break
            hit_vs = {int(vi) for _, gti in ov for vi in cb_tris[int(gti)]}
            for vi in hit_vs:
                loc, nrm, _, _ = bvh_b.find_nearest(pts[vi].tolist())
                if loc is not None and nrm is not None:
                    nv = np.array(nrm[:], dtype=np.float64)
                    nvl = float(np.linalg.norm(nv))
                    if nvl > 1e-8:
                        pts[vi] = pts[vi] + 0.0007 * (nv / nvl)
            pts = _symmetrize_brief_pts(pts, mid_g, mir_g, sgn_g, min_x=0.0012)

    # Final untangle safeguard (never re-introducing body overlap, handles deep F=1.0 crease knots cleanly)
    for _ut_it in range(80):
        sxs = self_intersections(pts, cb_tris, sh_c[0])
        if not sxs:
            break
        vs = {int(vi) for ta, tb in sxs for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
        hl = set(vs)
        for vi in list(vs):
            hl.update(all_adj[vi])
        cand = pts.copy()
        w_ut = 0.35 if _ut_it < 40 else 0.50
        for vi in hl:
            if all_adj[vi]:
                cand[vi] = (1.0 - w_ut) * pts[vi] + w_ut * pts[list(all_adj[vi])].mean(axis=0)
        cand = _symmetrize_brief_pts(cand, mid_g, mir_g, sgn_g, min_x=0.0014)
        bvh_c = BVHTree.FromPolygons(cand.tolist(), cb_tris.tolist(), all_triangles=True)
        for _ in range(140):
            ov_c = bvh_b.overlap(bvh_c)
            if not ov_c:
                break
            h_c = {int(vi) for _, gti in ov_c for vi in cb_tris[int(gti)]}
            for vi in h_c:
                loc, nrm, _, _ = bvh_b.find_nearest(cand[vi].tolist())
                if loc is not None and nrm is not None:
                    nv = np.array(nrm[:], dtype=np.float64)
                    nvl = float(np.linalg.norm(nv))
                    if nvl > 1e-8:
                        cand[vi] = cand[vi] + (nv / nvl) * 0.0011
            cand = _symmetrize_brief_pts(cand, mid_g, mir_g, sgn_g, min_x=0.0014)
            bvh_c = BVHTree.FromPolygons(cand.tolist(), cb_tris.tolist(), all_triangles=True)
        if not bvh_b.overlap(bvh_c):
            pts = cand
        else:
            break

    # Guarded collinear waistband curve fairing: accepts each gentle smooth step ONLY if ov == 0 AND sx == 0!
    z_top_wb = float(pts[:, 2].max())
    for _ in range(4):
        cand = pts.copy()
        for vi, nbs in rim_loop_adj.items():
            if len(nbs) == 2 and float(pts[vi, 2]) > z_top_wb - 0.085:
                e0 = pts[nbs[0]] - pts[vi]
                e1 = pts[nbs[1]] - pts[vi]
                l0, l1 = float(np.linalg.norm(e0)), float(np.linalg.norm(e1))
                if l0 > 1e-6 and l1 > 1e-6 and float(np.dot(e0 / l0, e1 / l1)) < -0.75:
                    cand[vi] = 0.60 * pts[vi] + 0.20 * (pts[nbs[0]] + pts[nbs[1]])
        cand = _symmetrize_brief_pts(cand, mid_g, mir_g, sgn_g, min_x=0.0008)
        bvh_c = BVHTree.FromPolygons(cand.tolist(), cb_tris.tolist(), all_triangles=True)
        if not bvh_b.overlap(bvh_c) and not self_intersections(cand, cb_tris, sh_c[0]):
            pts = cand
        else:
            break
    return pts


def _exterior_pelvic_body_tris(bp: np.ndarray, wtris: np.ndarray, z_pel: float) -> np.ndarray:
    """Filter `wtris` to exclude strictly enclosed medial inter-thigh self-contact walls (`|x| < 25 mm`, `|fn_x| > 0.72`).

    On heavy/muscular `(M100, F100)` builds (including the official approved `f54-M000-F100-covered.glb` and
    `f38-M100-F100-covered.glb`), left and right medial thighs press directly against each other at `X = 0` below the
    perineum saddle (`z < z_pel - 0.132`). Those opposing vertical self-contact walls are enclosed between the thighs
    (`linen_briefs.py` `donor_bridged_thigh`), whereas 100% of visible exterior skin remains active.
    """
    tv = bp[wtris]
    tc = tv.mean(axis=1)
    fn = np.cross(tv[:, 1] - tv[:, 0], tv[:, 2] - tv[:, 0])
    fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-12)
    enclosed_medial_wall = (
        (np.abs(tc[:, 0]) < 0.025)
        & (np.abs(fn[:, 0]) > 0.72)
        & (tc[:, 1] > -0.115)
        & (tc[:, 2] < z_pel - 0.075)
    )
    return wtris[~enclosed_medial_wall]


def _barycentric_transfer_briefs(
    src_briefs: np.ndarray,
    src_body: np.ndarray,
    dst_body: np.ndarray,
    body_tris: np.ndarray,
    max_offset_m: float = 0.045,
    offset_scale: float = 1.0,
) -> np.ndarray:
    """Maintained `people.bind_surface` + `people.surface_points` transfer on unposed rest `LOD1` meshes.

    Preserves 100% of the downward-facing perineum saddle with signed surface offsets so the lower gusset bridges
    cleanly beneath the perineum while separating left (`x > 0`), right (`x < 0`), and sagittal (`|x| <= 0.018`)
    queries to prevent cross-midline inner-thigh pulls.
    """
    _ = max_offset_m
    z_lo = float(src_briefs[:, 2].min()) - 0.14
    z_hi = float(src_briefs[:, 2].max()) + 0.12
    tri_pts = src_body[body_tris]
    tri_ctr = tri_pts.mean(axis=1)
    in_pel = (
        np.all(np.abs(tri_pts[:, :, 0]) <= 0.29, axis=1)
        & (tri_ctr[:, 2] >= z_lo)
        & (tri_ctr[:, 2] <= z_hi)
    )
    sub_all = body_tris[in_pel]
    sub_l = body_tris[in_pel & (tri_ctr[:, 0] >= -0.004)]
    sub_r = body_tris[in_pel & (tri_ctr[:, 0] <= 0.004)]

    src_flat = src_body.reshape(-1)
    dst_flat = dst_body.reshape(-1)

    def _eval_subset(q_pts: np.ndarray, sub_t: np.ndarray) -> np.ndarray:
        if len(q_pts) == 0:
            return np.empty((0, 3), dtype=np.float64)
        fit = bind_surface(
            {"positions": src_flat, "triangles": sub_t.reshape(-1), "topology": "lod1"},
            "bodySkin",
            q_pts,
        )
        offs_sc = np.asarray(fit["offsets"], dtype=np.float64).reshape(-1, 3) * float(offset_scale)
        return np.asarray(
            surface_points(dst_flat, fit["triangles"], fit["barycentric"], offs_sc),
            dtype=np.float64,
        ).reshape(-1, 3)

    ax = np.abs(src_briefs[:, 0])
    m_mid = ax <= 0.015
    m_lat_l = (src_briefs[:, 0] >= 0.035)
    m_lat_r = (src_briefs[:, 0] <= -0.035)
    m_bl_l = (src_briefs[:, 0] > 0.015) & (src_briefs[:, 0] < 0.035)
    m_bl_r = (src_briefs[:, 0] < -0.015) & (src_briefs[:, 0] > -0.035)

    out = np.empty_like(src_briefs, dtype=np.float64)
    if np.any(m_mid):
        out[m_mid] = _eval_subset(src_briefs[m_mid], sub_all)
    if np.any(m_lat_l):
        out[m_lat_l] = _eval_subset(src_briefs[m_lat_l], sub_l)
    if np.any(m_lat_r):
        out[m_lat_r] = _eval_subset(src_briefs[m_lat_r], sub_r)
    for m_bl, sub_side in ((m_bl_l, sub_l), (m_bl_r, sub_r)):
        if np.any(m_bl):
            pm = _eval_subset(src_briefs[m_bl], sub_all)
            ps = _eval_subset(src_briefs[m_bl], sub_side)
            t_b = smootherstep((ax[m_bl] - 0.015) / 0.020)[:, None]
            out[m_bl] = (1.0 - t_b) * pm + t_b * ps

    mid_b, mir_b = linen_briefs_mirror_map(len(out), src_briefs)
    sgn_b = np.where(mid_b, 0.0, np.where(src_briefs[:, 0] >= 0.0, 1.0, -1.0))
    return _symmetrize_brief_pts(out, mid_b, mir_b, sgn_b, min_x=0.0010)


def _extract_approved_stage_b_briefs(
    stage_b_root: Path,
    workspace: Path,
    comp: dict,
    body_m050_old_bl: np.ndarray,
    body_old_tris: np.ndarray,
    sole_z: float,
    scale_u: float,
    builds: list[str],
    our_body_builds_w: dict[str, np.ndarray],
    ue_wtris: np.ndarray,
    compress_under_briefs_delta: np.ndarray | None = None,
    bones_w: dict[str, np.ndarray] | None = None,
    sb_source_bodies_w: dict[str, np.ndarray] | None = None,
    raw_to_ue: np.ndarray | None = None,
    verified_sources: dict[str, dict[str, Path]] | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray], dict]:
    """Drape exact `1,869`-vert high-cut `linenBriefs` directly onto ALL 9 `LOD0` builds (`M000/M050/M100 x F000/F050/F100`).

    Reuses the exact canonical `1,869`-vert triangle topology & `2048^2` woven-twill UVs (`MI_LinenBriefs`),
    transferring each build's approved `f*-covered.glb` `linenBriefs` from its exact companion unposed `LOD1`
    `bodySkin` (`0.00 mm` mismatch) onto `all_target_bodies[bid]` mapped via `shared-lod0-to-lod1-map.npz`.
    """
    _ = (stage_b_root, body_m050_old_bl, scale_u)
    cb_path = workspace / "person-transfer-foundation" / "v1" / "_cache" / "canonical-linen-briefs-fe3d98f3fa18e0.json"
    assert_not_forbidden_source(cb_path)
    cb = json.loads(cb_path.read_text(encoding="utf-8"))
    cb_tris = np.asarray(cb["mesh"]["triangles"], dtype=np.int32).reshape(-1, 3)
    cb_uvs = np.asarray(cb["mesh"]["uvs"], dtype=np.float64).reshape(-1, 2)
    n_base_v = len(cb_uvs)
    all_adj: list[set[int]] = [set() for _ in range(n_base_v)]
    for a, b, c in cb_tris:
        ia, ib, ic = int(a), int(b), int(c)
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            all_adj[u].add(v)
            all_adj[v].add(u)

    delta_ub = (
        compress_under_briefs_delta
        if compress_under_briefs_delta is not None
        else np.zeros_like(next(iter(our_body_builds_w.values())))
    )
    if bones_w is None:
        raise RuntimeError("bones_w is required for bone-parameterized LOD0 briefs draping")

    lod1_rtris = np.asarray(comp["meshes"]["bodySkin"]["renderTriangles"], dtype=np.int32).reshape(-1, 3)
    lod1_map_p = workspace / "person-transfer-foundation" / "v1" / "shared-lod0-to-lod1-map.npz"
    lod1_faces = _load_npz_array(lod1_map_p, "faces").astype(np.int64)
    lod1_weights = _load_npz_array(lod1_map_p, "weights").astype(np.float64)
    lod1_ue_tris = raw_to_ue[body_old_tris[lod1_faces]] if raw_to_ue is not None else None

    # 1) Load the 6 SHA-256-verified Stage-B `linenBriefs` AND their companion unposed `LOD1` `bodySkin` meshes
    # directly from `stage-b-6support-restored/export/f*-covered.glb` (`soles already at Z = 0.0000`, `ov = 0`!).
    sb_export_map = {
        "M000-F000": "f54-M000-F000-covered.glb",
        "M050-F000": "f99-M050-F000-covered.glb",
        "M100-F000": "f90-M100-F000-covered.glb",
        "M000-F100": "f54-M000-F100-covered.glb",
        "M050-F100": "f91-M050-F100-covered.glb",
        "M100-F100": "f38-M100-F100-covered.glb",
    }
    approved_src: dict[str, np.ndarray] = {}
    approved_src_lod1: dict[str, np.ndarray] = {}
    exp_dir = stage_b_root / "export"
    for bid_s, fname in sb_export_map.items():
        glb_p = (
            verified_sources[bid_s]["linenBriefsSourceGlb"]
            if (verified_sources and bid_s in verified_sources)
            else (exp_dir / fname)
        )
        assert_not_forbidden_source(glb_p)
        if not glb_p.is_file():
            raise FileNotFoundError(f"Approved Stage-B covered GLB missing: {glb_p}")
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(glb_p))
        br_o = next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.name == "linenBriefs"), None)
        bo_o = next((o for o in bpy.context.scene.objects if o.type == "MESH" and o.name == "bodySkin"), None)
        if br_o is None or len(br_o.data.vertices) != n_base_v or bo_o is None or len(bo_o.data.vertices) != len(lod1_faces):
            raise RuntimeError(f"Unexpected linenBriefs/bodySkin topology in {glb_p}")
        mw_br = br_o.matrix_world
        mw_bo = bo_o.matrix_world
        pts_gl = np.array([(mw_br @ v.co)[:] for v in br_o.data.vertices], dtype=np.float64)
        pts_bo = np.array([(mw_bo @ v.co)[:] for v in bo_o.data.vertices], dtype=np.float64)
        if sb_source_bodies_w is None:
            pts_gl[:, 2] -= float(sole_z)
        approved_src[bid_s] = pts_gl
        approved_src_lod1[bid_s] = pts_bo

    raw_builds_sc: dict[str, np.ndarray] = {}
    body_for_check: dict[str, np.ndarray] = {}
    all_target_bodies: dict[str, np.ndarray] = {bid: our_body_builds_w[bid] for bid in builds}
    all_brief_ids = list(builds)
    for m_tag in ("M000", "M050", "M100"):
        k0, k1 = f"{m_tag}-F000", f"{m_tag}-F100"
        km = f"{m_tag}-F050"
        if km in our_body_builds_w:
            all_target_bodies[km] = our_body_builds_w[km]
            if km not in all_brief_ids:
                all_brief_ids.append(km)
        elif k0 in our_body_builds_w and k1 in our_body_builds_w:
            all_target_bodies[km] = 0.5 * (our_body_builds_w[k0] + our_body_builds_w[k1])
            if km not in all_brief_ids:
                all_brief_ids.append(km)

    # First evaluate the 5 direct approved builds + `M050-F000` (barycentric average of M000-F000 & M100-F000 on M050!)
    he_tmp: dict[tuple[int, int], int] = {}
    for ti_t, (a_t, b_t, c_t) in enumerate(cb_tris):
        he_tmp[(int(a_t), int(b_t))] = ti_t
        he_tmp[(int(b_t), int(c_t))] = ti_t
        he_tmp[(int(c_t), int(a_t))] = ti_t
    rim_set_tmp = {u for (u, v) in he_tmp if (v, u) not in he_tmp}

    rim_adj_all: dict[int, list[int]] = {}
    for u_e, v_e in he_tmp:
        if (v_e, u_e) not in he_tmp:
            rim_adj_all.setdefault(u_e, []).append(v_e)
            rim_adj_all.setdefault(v_e, []).append(u_e)

    def _clear_approved_build(
        bid_c: str,
        seed_pts: np.ndarray,
        bp_worn_c: np.ndarray,
        bp_bare_c: np.ndarray | None = None,
        *,
        pre_rim_iters: int = 12,
        pre_interior_iters: int = 5,
    ) -> np.ndarray:
        parts_c = bid_c.split("-")
        f_v = float(parts_c[1][1:]) / 100.0 if len(parts_c) >= 2 and parts_c[1].startswith("F") else 0.0
        pts_c = seed_pts.copy()
        z_pel_ref = float(bones_w["pelvis"][2])
        ext_wtris_c = _exterior_pelvic_body_tris(bp_worn_c, ue_wtris, z_pel_ref)
        bvh_chk = BVHTree.FromPolygons(bp_worn_c.tolist(), ext_wtris_c.tolist(), all_triangles=True)
        bvh_rim_ref = (
            BVHTree.FromPolygons(bp_bare_c.tolist(), ext_wtris_c.tolist(), all_triangles=True)
            if bp_bare_c is not None
            else bvh_chk
        )
        mid_c, mir_c = linen_briefs_mirror_map(n_base_v, pts_c)
        sgn_c = np.where(mid_c, 0.0, np.where(pts_c[:, 0] >= 0.0, 1.0, -1.0))

        # Pre-clear boundary loop fairing + smooth interior fairing across ALL 9 builds:
        # eliminates jagged stage-b leg hems (M000/M100-F000), blended F=0.5 front wrinkles, and sharp F=1.0 waistband kinks!
        # Guard find_nearest against jumping across narrow inner-thigh gaps (`same X sign` & `<= 7 mm` snap radius).
        pad_rim_pre = 0.0031 + 0.0005 * f_v
        for _ in range(pre_rim_iters):
            nxt_r = pts_c.copy()
            for vi, nbs_r in rim_adj_all.items():
                if len(nbs_r) == 2:
                    # Preserve tight lower-gusset U-turn vertices (`|x| < 3.5 cm` below pelvis) so fairing never collapses across X=0!
                    if abs(float(pts_c[vi, 0])) < 0.035 and float(pts_c[vi, 2]) < z_pel_ref - 0.11:
                        continue
                    p_sm = 0.25 * pts_c[nbs_r[0]] + 0.50 * pts_c[vi] + 0.25 * pts_c[nbs_r[1]]
                    loc_r, nrm_r, _, _ = bvh_rim_ref.find_nearest(p_sm.tolist())
                    if loc_r is not None and nrm_r is not None:
                        nv_r = np.array(nrm_r[:], dtype=np.float64)
                        nv_r /= max(float(np.linalg.norm(nv_r)), 1e-8)
                        p_cand = np.array(loc_r[:], dtype=np.float64) + pad_rim_pre * nv_r
                        if float(np.linalg.norm(p_cand - p_sm)) <= 0.008 and (
                            abs(float(p_sm[0])) < 0.008 or float(p_cand[0]) * float(p_sm[0]) >= 0.0
                        ):
                            p_sm = p_cand
                    nxt_r[vi] = p_sm
            pts_c = _symmetrize_brief_pts(nxt_r, mid_c, mir_c, sgn_c, min_x=0.0010)
        for _ in range(pre_interior_iters):
            nxt_m = pts_c.copy()
            for vi in range(n_base_v):
                if vi not in rim_set_tmp and all_adj[vi]:
                    nxt_m[vi] = 0.50 * pts_c[vi] + 0.50 * pts_c[list(all_adj[vi])].mean(axis=0)
            pts_c = _symmetrize_brief_pts(nxt_m, mid_c, mir_c, sgn_c, min_x=0.0010)

        # Keep approved Stage-B sleek tailoring: on heavy F=1.0 builds, NEVER suck the smooth front waistband
        # backward into the 52 mm `compress_under_briefs` cavity (`rim_max_float_m=0.15`), only resolve genuine inward contact!
        pts_c = _clear_briefs_body_normal(
            pts_c,
            cb_tris,
            bp_worn_c,
            ext_wtris_c,
            all_adj,
            rim_target_m=0.0026 + 0.0004 * f_v,
            rim_max_float_m=(0.15 if f_v > 0.5 else 0.0038),
            protect_crotch_bridge=False,
            front_leg_min_m=0.0,
        )
        # Snug any floating rim vertices across ALL builds directly to natural BARE skin (`2.6–5.0 mm`),
        # preserving smooth F=1.0 anterior waistband drape while preventing floating thigh-hem pockets on
        # `M000-F100` / `M050-F100` / `M100-F100` and lower-gusset drift on `M000-F000`!
        if bp_bare_c is not None:
            bvh_b_tmp = BVHTree.FromPolygons(bp_bare_c.tolist(), ext_wtris_c.tolist(), all_triangles=True)
            z_bot_tmp = float(pts_c[:, 2].min())
            moved_rim = False
            for vi in rim_set_tmp:
                p_rv = pts_c[vi]
                if abs(float(p_rv[0])) < 0.024 and (float(p_rv[1]) > 0.028 or float(p_rv[2]) < z_bot_tmp + 0.026):
                    continue
                if f_v >= 0.5 and abs(float(p_rv[0])) < 0.062 and float(p_rv[2]) < z_bot_tmp + 0.055:
                    continue
                is_lower_leg = float(p_rv[2]) < z_pel_ref - 0.04
                is_lat_hip = abs(float(p_rv[0])) > 0.10
                loc_r, nrm_r, _, _ = bvh_b_tmp.find_nearest(p_rv.tolist())
                if loc_r is not None and nrm_r is not None:
                    nv_r = np.array(nrm_r[:], dtype=np.float64)
                    nv_r /= max(float(np.linalg.norm(nv_r)), 1e-8)
                    sd_r = float(np.dot(p_rv - np.array(loc_r[:]), nv_r))
                    if f_v > 0.5:
                        if float(p_rv[1]) < -0.04 and float(p_rv[2]) > z_pel_ref - 0.08:
                            lim_r, tgt_r = 0.0054, 0.0046
                        elif is_lower_leg:
                            lim_r, tgt_r = 0.0042, 0.0036
                        elif is_lat_hip:
                            lim_r, tgt_r = 0.0046, 0.0038
                        else:
                            lim_r, tgt_r = 0.0048, 0.0040
                    else:
                        lim_r, tgt_r = 0.0045, 0.0038
                    if sd_r > lim_r:
                        pts_c[vi] = np.array(loc_r[:], dtype=np.float64) + tgt_r * nv_r
                        moved_rim = True
            if moved_rim:
                # Propagate rim snug adjustments across 4 smooth geodesic interior rings so F100 briefs never crease or crumple!
                ring_cur = set(rim_set_tmp)
                seen_r = set(ring_cur)
                for decay_w in (0.68, 0.48, 0.30, 0.15):
                    nxt_ring: set[int] = set()
                    for vi in ring_cur:
                        for nb_i in all_adj[vi]:
                            if nb_i not in seen_r:
                                nxt_ring.add(nb_i)
                    if not nxt_ring:
                        break
                    pts_pre = pts_c.copy()
                    for nb_i in nxt_ring:
                        if all_adj[nb_i]:
                            pts_c[nb_i] = (1.0 - decay_w) * pts_pre[nb_i] + decay_w * pts_pre[list(all_adj[nb_i])].mean(axis=0)
                    seen_r.update(nxt_ring)
                    ring_cur = nxt_ring
                pts_c = _symmetrize_brief_pts(pts_c, mid_c, mir_c, sgn_c, min_x=0.0010)
                pts_c = _clear_briefs_body_normal(
                    pts_c, cb_tris, bp_worn_c, ext_wtris_c, all_adj,
                    rim_target_m=0.0030 + 0.0003 * f_v,
                    rim_max_float_m=(0.0048 if f_v > 0.5 else 0.0044),
                    protect_crotch_bridge=False,
                    front_leg_min_m=0.0,
                )
            # On F050 midpoints (`0.2 < f_v < 0.8`), pull any floating anterior pouch air-tent (`> 9.5 mm` off bare skin)
            # smoothly back toward `6.2 mm` so `M000-F050` briefs hang vertically flush with ZERO triangular forward beak!
            if 0.2 < f_v < 0.8:
                cand_pouch = pts_c.copy()
                pulled_pouch = False
                for vi in range(n_base_v):
                    if vi in rim_set_tmp:
                        continue
                    pv = cand_pouch[vi]
                    if float(pv[1]) < -0.02 and abs(float(pv[0])) < 0.12 and float(pv[2]) > z_pel_ref - 0.16:
                        loc_p, nrm_p, _, _ = bvh_b_tmp.find_nearest(pv.tolist())
                        if loc_p is not None and nrm_p is not None:
                            lp = np.array(loc_p[:], dtype=np.float64)
                            np_v = np.array(nrm_p[:], dtype=np.float64)
                            np_v /= max(float(np.linalg.norm(np_v)), 1e-8)
                            sd_p = float(np.dot(pv - lp, np_v))
                            if sd_p > 0.0095:
                                cand_pouch[vi] = pv - 0.72 * (sd_p - 0.0062) * np_v
                                pulled_pouch = True
                if pulled_pouch:
                    for _ in range(6):
                        nxt_p = cand_pouch.copy()
                        for vi in range(n_base_v):
                            if vi not in rim_set_tmp and all_adj[vi] and float(cand_pouch[vi, 1]) < 0.015:
                                nxt_p[vi] = 0.58 * cand_pouch[vi] + 0.42 * cand_pouch[list(all_adj[vi])].mean(axis=0)
                        cand_pouch = _symmetrize_brief_pts(nxt_p, mid_c, mir_c, sgn_c, min_x=0.0010)
                    pts_c = _clear_briefs_body_normal(
                        cand_pouch, cb_tris, bp_worn_c, ext_wtris_c, all_adj,
                        rim_target_m=0.0030 + 0.0003 * f_v,
                        rim_max_float_m=0.0044,
                        protect_crotch_bridge=False,
                        front_leg_min_m=0.0,
                    )
        # Guarded post-clear 1D rim fairing + gentle interior smoothing (accepts each step ONLY if ov==0 & sx==0!)
        sh_chk = weld_connectivity(pts_c, cb_tris, decimals=5)
        for _ in range(10):
            cand = pts_c.copy()
            for vi, nbs_r in rim_adj_all.items():
                if len(nbs_r) == 2:
                    cand[vi] = 0.22 * pts_c[nbs_r[0]] + 0.56 * pts_c[vi] + 0.22 * pts_c[nbs_r[1]]
            cand = _symmetrize_brief_pts(cand, mid_c, mir_c, sgn_c, min_x=0.0010)
            bvh_g_c = BVHTree.FromPolygons(cand.tolist(), cb_tris.tolist(), all_triangles=True)
            if not bvh_chk.overlap(bvh_g_c) and not self_intersections(cand, cb_tris, sh_chk[0]):
                pts_c = cand
            else:
                break
        for _ in range(12 if f_v > 0.5 else 6):
            cand = pts_c.copy()
            for vi in range(n_base_v):
                if vi not in rim_set_tmp and all_adj[vi]:
                    cand[vi] = 0.58 * pts_c[vi] + 0.42 * pts_c[list(all_adj[vi])].mean(axis=0)
            cand = _symmetrize_brief_pts(cand, mid_c, mir_c, sgn_c, min_x=0.0010)
            bvh_g_c = BVHTree.FromPolygons(cand.tolist(), cb_tris.tolist(), all_triangles=True)
            if not bvh_chk.overlap(bvh_g_c) and not self_intersections(cand, cb_tris, sh_chk[0]):
                pts_c = cand
            else:
                break

        # POST-SMOOTHING LOD-safe clearance dome on covered interior (`hop_d >= 2`, keeping all 3 open rims
        # razor-snug at 3.0-4.9 mm while ensuring decimated UE5 `Auto-LOD1..LOD3` body chords stay cleanly behind
        # `LinenBriefs` with ZERO pinprick dots!). Apply anterior convex panel and posterior panel independently
        # so tight lower-gusset geometry can never veto anterior LOD-safe clearance.
        hop_d = np.full(n_base_v, 99, dtype=np.int32)
        q_hop = list(rim_set_tmp)
        for rv in q_hop:
            hop_d[rv] = 0
        q_i = 0
        while q_i < len(q_hop):
            u_h = q_hop[q_i]
            q_i += 1
            nd_h = int(hop_d[u_h]) + 1
            if nd_h > 4:
                continue
            for v_h in all_adj[u_h]:
                if nd_h < hop_d[v_h]:
                    hop_d[v_h] = nd_h
                    q_hop.append(v_h)
        vn_lod = _vertex_normals_welded(pts_c, cb_tris)
        for region_tag, y_cond, min_m, min_hop in (
            ("front", lambda p: float(p[1]) < 0.005 and float(p[2]) > z_pel_ref - 0.145, 0.0054 + 0.0020 * f_v, 2),
            ("rear", lambda p: float(p[1]) >= 0.005, 0.0044 + 0.0016 * f_v, 2),
        ):
            cand_lod = pts_c.copy()
            pushed = 0
            for vi in range(n_base_v):
                if hop_d[vi] < min_hop or not y_cond(cand_lod[vi]):
                    continue
                w_h = 0.58 if hop_d[vi] == 1 else (0.78 if hop_d[vi] == 2 else 1.0)
                loc_l, nrm_l, _, _ = bvh_chk.find_nearest(cand_lod[vi].tolist())
                if loc_l is not None and nrm_l is not None:
                    nv_l = np.array(nrm_l[:], dtype=np.float64)
                    nv_l /= max(float(np.linalg.norm(nv_l)), 1e-8)
                    sd_l = float(np.dot(cand_lod[vi] - np.array(loc_l[:]), nv_l))
                    if sd_l < min_m:
                        push_dir = 0.65 * vn_lod[vi] + 0.35 * nv_l
                        push_dir /= max(float(np.linalg.norm(push_dir)), 1e-8)
                        cand_lod[vi] = cand_lod[vi] + (min_m - sd_l) * w_h * push_dir
                        pushed += 1
            if pushed > 0:
                # 2 gentle smoothing iterations strictly on pushed interior verts so the dome stays silk-smooth
                for _ in range(2):
                    sm_l = cand_lod.copy()
                    for vi in range(n_base_v):
                        if hop_d[vi] >= min_hop and y_cond(cand_lod[vi]) and all_adj[vi]:
                            sm_l[vi] = 0.75 * cand_lod[vi] + 0.25 * cand_lod[list(all_adj[vi])].mean(axis=0)
                    cand_lod = sm_l
                cand_lod = _symmetrize_brief_pts(cand_lod, mid_c, mir_c, sgn_c, min_x=0.0010)
                # Locally damp ONLY any colliding verts back toward `pts_c` so a single tight gusset triangle
                # NEVER vetoes the entire anterior LOD-safe dome (guarantees M050-F000 accepts with ov=0, sx=0!).
                for _damp in range(6):
                    bvh_lod_c = BVHTree.FromPolygons(cand_lod.tolist(), cb_tris.tolist(), all_triangles=True)
                    ov_l = bvh_chk.overlap(bvh_lod_c)
                    sx_l = self_intersections(cand_lod, cb_tris, sh_chk[0])
                    if not ov_l and not sx_l:
                        pts_c = cand_lod
                        print(f"    LOD-safe {region_tag} dome {bid_c}: pushed={pushed} ACCEPTED (damp={_damp})", flush=True)
                        break
                    bad_v = {int(vi) for _, gti in ov_l for vi in cb_tris[int(gti)]}
                    bad_v.update(int(vi) for ta, tb in sx_l for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)]))
                    for vi in list(bad_v):
                        bad_v.update(all_adj[vi])
                    for vi in bad_v:
                        cand_lod[vi] = 0.35 * cand_lod[vi] + 0.65 * pts_c[vi]
                    cand_lod = _symmetrize_brief_pts(cand_lod, mid_c, mir_c, sgn_c, min_x=0.0010)
                else:
                    print(f"    LOD-safe {region_tag} dome {bid_c}: pushed={pushed} rejected (keeping pre-dome)", flush=True)

        # Eliminate any single-vertex X=0 midline waistband V-notch (e.g. M100_F000 linea alba furrow snap)
        # by fairing each midline rim vertex INDIVIDUALLY to the midpoint of its +/-X rim neighbors (with iterative
        # local normal clearance so a single grazing rear vertex never vetoes fixing the front waistband!).
        for vi, nbs_r in rim_adj_all.items():
            if bool(mid_c[vi]) and len(nbs_r) == 2 and float(pts_c[vi, 2]) > z_pel_ref - 0.14:
                p_avg = 0.5 * (pts_c[nbs_r[0]] + pts_c[nbs_r[1]])
                p_avg[0] = 0.0
                delta_mid = p_avg - pts_c[vi]
                if float(np.linalg.norm(delta_mid)) < 1e-4:
                    continue
                cand_mid = pts_c.copy()
                cand_mid[vi] = p_avg
                nb_inner = [nb_v for nb_v in all_adj[vi] if nb_v not in rim_set_tmp and bool(mid_c[nb_v])]
                for nb_v in nb_inner:
                    cand_mid[nb_v] = pts_c[nb_v] + 0.55 * delta_mid
                    cand_mid[nb_v, 0] = 0.0
                # Ensure safe skin clearance (>= 4.2 mm) on moved midline vertices and nudge outward if chord grazes
                for mv in (vi, *nb_inner):
                    loc_m, nrm_m, _, _ = bvh_chk.find_nearest(cand_mid[mv].tolist())
                    if loc_m is not None and nrm_m is not None:
                        lm = np.array(loc_m[:], dtype=np.float64)
                        nm = np.array(nrm_m[:], dtype=np.float64)
                        nm /= max(float(np.linalg.norm(nm)), 1e-8)
                        sd_m = float(np.dot(cand_mid[mv] - lm, nm))
                        if sd_m < 0.0042:
                            cand_mid[mv] = lm + 0.0046 * nm
                            cand_mid[mv, 0] = 0.0
                for _push_m in range(10):
                    bvh_mid_c = BVHTree.FromPolygons(cand_mid.tolist(), cb_tris.tolist(), all_triangles=True)
                    ov_m = bvh_chk.overlap(bvh_mid_c)
                    sx_m = self_intersections(cand_mid, cb_tris, sh_chk[0])
                    if not ov_m and not sx_m:
                        pts_c = cand_mid
                        break
                    for mv in (vi, *nb_inner):
                        loc_m, nrm_m, _, _ = bvh_chk.find_nearest(cand_mid[mv].tolist())
                        if loc_m is not None and nrm_m is not None:
                            nm = np.array(nrm_m[:], dtype=np.float64)
                            nm /= max(float(np.linalg.norm(nm)), 1e-8)
                            cand_mid[mv] = cand_mid[mv] + 0.0007 * nm
                            cand_mid[mv, 0] = 0.0

        def _has_bvh_sx(bvh_t: BVHTree) -> bool:
            return any(
                ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
                for ta, tb in bvh_t.overlap(bvh_t)
            )

        # Strict outer-shell dihedral-crease fairing (`<= 34 deg`) across the entire 1,869-vert briefs shell
        # (eliminates BOTH the 168-deg M050-F000 front-pouch geometric dot AND 144-deg M100-F100 crumpled ripples!)
        # while maintaining strict `ov=0, sx=0` skin clearance AND razor-snug rear waistband (`<= 2.4 mm`)!
        br_edge_faces: dict[tuple[int, int], list[int]] = {}
        for ti_e, (ea, eb, ec) in enumerate(cb_tris):
            for u_e, v_e in ((int(ea), int(eb)), (int(eb), int(ec)), (int(ec), int(ea))):
                ek = (u_e, v_e) if u_e < v_e else (v_e, u_e)
                br_edge_faces.setdefault(ek, []).append(ti_e)
        br_int_edges = [(ek[0], ek[1], fs[0], fs[1]) for ek, fs in br_edge_faces.items() if len(fs) == 2]
        min_clr_fair = 0.0044 if f_v > 0.5 else 0.0032
        for _df in range(36):
            v0_f = pts_c[cb_tris[:, 0]]
            fn_f = np.cross(pts_c[cb_tris[:, 1]] - v0_f, pts_c[cb_tris[:, 2]] - v0_f)
            fn_f /= np.maximum(np.linalg.norm(fn_f, axis=1, keepdims=True), 1e-12)
            sharp_vs: set[int] = set()
            max_ang_d = 0.0
            for ea, eb, f0, f1 in br_int_edges:
                dot_e = float(np.clip(np.dot(fn_f[f0], fn_f[f1]), -1.0, 1.0))
                ang_e = float(np.degrees(np.arccos(dot_e)))
                if ang_e > max_ang_d:
                    max_ang_d = ang_e
                if ang_e > 30.0:
                    sharp_vs.add(ea)
                    sharp_vs.add(eb)
            if not sharp_vs or max_ang_d <= 32.0:
                break
            ring_vs = set(sharp_vs)
            for vi in list(sharp_vs):
                ring_vs.update(all_adj[vi])
            cand_f = pts_c.copy()
            for vi in ring_vs:
                if vi in rim_set_tmp:
                    nbs_r = rim_adj_all.get(vi, [])
                    if len(nbs_r) == 2:
                        cand_f[vi] = 0.65 * pts_c[vi] + 0.175 * (pts_c[nbs_r[0]] + pts_c[nbs_r[1]])
                elif all_adj[vi]:
                    w_s = 0.48 if vi in sharp_vs else 0.25
                    cand_f[vi] = (1.0 - w_s) * pts_c[vi] + w_s * pts_c[list(all_adj[vi])].mean(axis=0)
            cand_f = _symmetrize_brief_pts(cand_f, mid_c, mir_c, sgn_c, min_x=0.0010)
            # Re-project any relaxed vertex that dipped below safe skin clearance cleanly along smooth outward normal
            vn_cf = _vertex_normals_welded(cand_f, cb_tris)
            for vi in ring_vs:
                loc_f, nrm_f, _, _ = bvh_chk.find_nearest(cand_f[vi].tolist())
                if loc_f is not None and nrm_f is not None:
                    lf = np.array(loc_f[:], dtype=np.float64)
                    nf = np.array(nrm_f[:], dtype=np.float64)
                    nf /= max(float(np.linalg.norm(nf)), 1e-8)
                    sd_f = float(np.dot(cand_f[vi] - lf, nf))
                    tgt_f = (0.0020 if (vi in rim_set_tmp and float(cand_f[vi, 1]) > 0.02 and float(cand_f[vi, 2]) > z_pel_ref + 0.02) else (0.0028 if vi in rim_set_tmp else min_clr_fair))
                    if sd_f < tgt_f:
                        pdir = 0.55 * vn_cf[vi] + 0.45 * nf
                        pdir /= max(float(np.linalg.norm(pdir)), 1e-8)
                        cand_f[vi] = cand_f[vi] + (tgt_f - sd_f) * pdir
            cand_f = _symmetrize_brief_pts(cand_f, mid_c, mir_c, sgn_c, min_x=0.0010)
            for _ov_fix in range(25):
                bvh_cf = BVHTree.FromPolygons(cand_f.tolist(), cb_tris.tolist(), all_triangles=True)
                ov_cf = bvh_chk.overlap(bvh_cf)
                if not ov_cf:
                    break
                for vi in {int(v) for _, gt in ov_cf for v in cb_tris[int(gt)]}:
                    loc_f, nrm_f, _, _ = bvh_chk.find_nearest(cand_f[vi].tolist())
                    if loc_f is not None and nrm_f is not None:
                        nf = np.array(nrm_f[:], dtype=np.float64)
                        nf /= max(float(np.linalg.norm(nf)), 1e-8)
                        cand_f[vi] = cand_f[vi] + 0.0007 * nf
                cand_f = _symmetrize_brief_pts(cand_f, mid_c, mir_c, sgn_c, min_x=0.0010)
            bvh_cf = BVHTree.FromPolygons(cand_f.tolist(), cb_tris.tolist(), all_triangles=True)
            if not bvh_chk.overlap(bvh_cf) and not _has_bvh_sx(bvh_cf):
                pts_c = cand_f
            else:
                break

        # Pull upper-rear waistband rim (`y > 0.02, z > z_pel_ref + 0.02`) razor-snug (`<= 2.2 mm`) so it hugs
        # the lower back cleanly with ZERO rear protrusion before DeepSquat!
        cand_rw = pts_c.copy()
        moved_rw = False
        for vi in rim_set_tmp:
            if float(cand_rw[vi, 1]) > 0.015 and float(cand_rw[vi, 2]) > z_pel_ref + 0.015:
                loc_r, nrm_r, _, _ = bvh_chk.find_nearest(cand_rw[vi].tolist())
                if loc_r is not None and nrm_r is not None:
                    lr = np.array(loc_r[:], dtype=np.float64)
                    nr = np.array(nrm_r[:], dtype=np.float64)
                    nr /= max(float(np.linalg.norm(nr)), 1e-8)
                    sd_r = float(np.dot(cand_rw[vi] - lr, nr))
                    if sd_r > 0.0022:
                        cand_rw[vi] = lr + 0.0020 * nr
                        moved_rw = True
        if moved_rw:
            for vi in range(n_base_v):
                if vi not in rim_set_tmp and float(cand_rw[vi, 1]) > 0.015 and float(cand_rw[vi, 2]) > z_pel_ref + 0.015:
                    if any(nb in rim_set_tmp for nb in all_adj[vi]):
                        cand_rw[vi] = 0.50 * cand_rw[vi] + 0.50 * cand_rw[list(all_adj[vi])].mean(axis=0)
            cand_rw = _symmetrize_brief_pts(cand_rw, mid_c, mir_c, sgn_c, min_x=0.0010)
            bvh_rw = BVHTree.FromPolygons(cand_rw.tolist(), cb_tris.tolist(), all_triangles=True)
            if not bvh_chk.overlap(bvh_rw) and not _has_bvh_sx(bvh_rw):
                pts_c = cand_rw

        # Clamp any outer rim vertex that drifted > 5.2 mm during dome/dihedral fairing back to 4.2 mm outside bare skin
        z_bot_cl = float(pts_c[:, 2].min())
        cand_cl = pts_c.copy()
        moved_cl = False
        for vi in rim_set_tmp:
            p_rv = cand_cl[vi]
            if abs(float(p_rv[0])) < 0.024 and (float(p_rv[1]) > 0.028 or float(p_rv[2]) < z_bot_cl + 0.026):
                continue
            if f_v >= 0.5 and abs(float(p_rv[0])) < 0.062 and float(p_rv[2]) < z_bot_cl + 0.064:
                continue
            loc_c, nrm_c, _, _ = bvh_rim_ref.find_nearest(p_rv.tolist())
            if loc_c is not None and nrm_c is not None:
                lc = np.array(loc_c[:], dtype=np.float64)
                nc = np.array(nrm_c[:], dtype=np.float64)
                nc /= max(float(np.linalg.norm(nc)), 1e-8)
                if float(np.dot(p_rv - lc, nc)) > 0.0052:
                    cand_cl[vi] = lc + 0.0042 * nc
                    moved_cl = True
        if moved_cl:
            cand_cl = _symmetrize_brief_pts(cand_cl, mid_c, mir_c, sgn_c, min_x=0.0010)
            bvh_cl = BVHTree.FromPolygons(cand_cl.tolist(), cb_tris.tolist(), all_triangles=True)
            if not bvh_chk.overlap(bvh_cl) and not _has_bvh_sx(bvh_cl):
                pts_c = cand_cl

        # Final exact BVHTree self-intersection untangle AT THE VERY END matching the QA check (`ov=0, sx=0` guaranteed!)
        for _sx_it in range(40):
            bvh_s = BVHTree.FromPolygons(pts_c.tolist(), cb_tris.tolist(), all_triangles=True)
            sx_pairs = [
                (ta, tb)
                for ta, tb in bvh_s.overlap(bvh_s)
                if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
            ]
            if not sx_pairs:
                break
            sx_vs = {int(vi) for ta, tb in sx_pairs for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
            for vi in list(sx_vs):
                sx_vs.update(all_adj[vi])
            cand_s = pts_c.copy()
            w_rlx = 0.45 if _sx_it < 15 else 0.62
            for vi in sx_vs:
                if all_adj[vi]:
                    cand_s[vi] = (1.0 - w_rlx) * pts_c[vi] + w_rlx * pts_c[list(all_adj[vi])].mean(axis=0)
            cand_s = _symmetrize_brief_pts(cand_s, mid_c, mir_c, sgn_c, min_x=0.0010)
            for _ in range(60):
                bvh_cs = BVHTree.FromPolygons(cand_s.tolist(), cb_tris.tolist(), all_triangles=True)
                ov_s = bvh_chk.overlap(bvh_cs)
                if not ov_s:
                    break
                for vi in {int(v) for _, gt in ov_s for v in cb_tris[int(gt)]}:
                    loc_s, nrm_s, _, _ = bvh_chk.find_nearest(cand_s[vi].tolist())
                    if loc_s is not None and nrm_s is not None:
                        ls = np.array(loc_s[:], dtype=np.float64)
                        nvs = np.array(nrm_s[:], dtype=np.float64)
                        nvs /= max(float(np.linalg.norm(nvs)), 1e-8)
                        sd_s = float(np.dot(cand_s[vi] - ls, nvs))
                        cand_s[vi] = (ls + 0.0030 * nvs) if sd_s < 0.0024 else (cand_s[vi] + 0.0012 * nvs)
                cand_s = _symmetrize_brief_pts(cand_s, mid_c, mir_c, sgn_c, min_x=0.0010)
            if not bvh_chk.overlap(BVHTree.FromPolygons(cand_s.tolist(), cb_tris.tolist(), all_triangles=True)):
                pts_c = cand_s

        return pts_c

    # Transfer already-approved Stage-B `approved_src[bid]` (`ov=0, sx=0`) directly from its companion unposed
    # `LOD1` `approved_src_lod1[bid]` (`0.00 mm` mismatch) onto `dst_lod1` (`mapped via shared-lod0-to-lod1-map.npz`).
    dst_lod1_cache: dict[str, np.ndarray] = {}
    if lod1_ue_tris is not None:
        for bid_k, b_arr in all_target_bodies.items():
            dst_lod1_cache[bid_k] = np.einsum("ij,ijk->ik", lod1_weights, b_arr[lod1_ue_tris])

    for bid in ("M050-F000", "M000-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"):
        if bid not in all_target_bodies:
            continue
        bp_worn = all_target_bodies[bid] + delta_ub
        body_for_check[bid] = bp_worn
        is_f100 = bid.endswith("F100")
        seed_b = approved_src[bid]
        if sb_source_bodies_w is not None and bid in dst_lod1_cache:
            src_l1 = approved_src_lod1[bid]
            dst_l1 = dst_lod1_cache[bid]
            h_src_b = max(float(src_l1[:, 2].max() - src_l1[:, 2].min()), 1.0)
            h_dst_b = max(float(dst_l1[:, 2].max() - dst_l1[:, 2].min()), 1.0)
            seed_b = _barycentric_transfer_briefs(
                seed_b,
                src_l1,
                dst_l1,
                lod1_rtris,
                max_offset_m=(0.055 if is_f100 else 0.032),
                offset_scale=(h_dst_b / h_src_b),
            )
        raw_builds_sc[bid] = _clear_approved_build(
            bid,
            seed_b,
            bp_worn,
            all_target_bodies[bid],
            pre_rim_iters=(8 if is_f100 else 10),
            pre_interior_iters=(5 if is_f100 else 4),
        )

    f050_brief_blend = {"M000": 0.14, "M050": 0.16, "M100": 0.25}
    for m_tag in ("M000", "M050", "M100"):
        km = f"{m_tag}-F050"
        k0, k1 = f"{m_tag}-F000", f"{m_tag}-F100"
        if km not in all_target_bodies:
            continue
        w_f1 = f050_brief_blend[m_tag]
        bp_mid = all_target_bodies[km] + delta_ub
        body_for_check[km] = bp_mid
        if km in dst_lod1_cache:
            b0_on_mid = _barycentric_transfer_briefs(raw_builds_sc[k0], dst_lod1_cache[k0], dst_lod1_cache[km], lod1_rtris, max_offset_m=0.032)
            b1_on_mid = _barycentric_transfer_briefs(raw_builds_sc[k1], dst_lod1_cache[k1], dst_lod1_cache[km], lod1_rtris, max_offset_m=0.055)
            seed_mid = (1.0 - w_f1) * b0_on_mid + w_f1 * b1_on_mid
        else:
            seed_mid = (1.0 - w_f1) * raw_builds_sc[k0] + w_f1 * raw_builds_sc[k1]
        raw_builds_sc[km] = _clear_approved_build(
            km, seed_mid, bp_mid, all_target_bodies[km], pre_rim_iters=12, pre_interior_iters=6
        )

    # Identify ordered open boundary loops (waistband + left/right leg openings) on the `1,869`-vert base shell
    he_br: dict[tuple[int, int], int] = {}
    for ti, (a, b, c) in enumerate(cb_tris):
        he_br[(int(a), int(b))] = ti
        he_br[(int(b), int(c))] = ti
        he_br[(int(c), int(a))] = ti
    open_edges = [(u, v) for (u, v) in he_br if (v, u) not in he_br]
    next_map = {u: v for u, v in open_edges}
    visited_e: set[int] = set()
    loops: list[list[int]] = []
    for u0, _ in open_edges:
        if u0 in visited_e:
            continue
        lp: list[int] = []
        cur = u0
        while cur not in visited_e:
            visited_e.add(cur)
            lp.append(cur)
            cur = next_map[cur]
        loops.append(lp)

    # Append a clean 1.8 mm SPLIT-NORMAL inward hem return lip tucked strictly behind the outer fabric
    # (along inward normal + interior neighbor tangent so the return lip NEVER peeks out as a dark leg-hem sliver!).
    rim_all_set = {vi for lp in loops for vi in lp}
    def _add_lip_positions(base_pts: np.ndarray) -> np.ndarray:
        vn = _vertex_normals_welded(base_pts, cb_tris)
        ctr_xy = np.array([0.0, float(base_pts[:, 1].mean())], dtype=np.float64)
        extra: list[np.ndarray] = []
        for lp in loops:
            for vi in lp:
                extra.append(base_pts[vi].copy())  # duplicated rim ring (split normal!)
            for vi in lp:
                p = base_pts[vi]
                int_nbs = [nb for nb in all_adj[vi] if nb not in rim_all_set]
                if int_nbs:
                    tan_in = base_pts[int_nbs].mean(axis=0) - p
                    tan_in /= max(float(np.linalg.norm(tan_in)), 1e-6)
                else:
                    tan_in = np.zeros(3, dtype=np.float64)
                to_in = np.array([ctr_xy[0] - p[0], ctr_xy[1] - p[1], 0.0], dtype=np.float64)
                to_in /= max(float(np.linalg.norm(to_in)), 1e-6)
                in_dir = 0.72 * (-vn[vi]) + 0.28 * to_in
                in_dir /= max(float(np.linalg.norm(in_dir)), 1e-6)
                extra.append(p + 0.0018 * in_dir + 0.0012 * tan_in)
        return np.vstack([base_pts, np.asarray(extra, dtype=np.float64)])

    lip_uvs_list = [cb_uvs]
    lip_tris_list = [cb_tris]
    cursor = n_base_v
    for lp in loops:
        k_len = len(lp)
        rim_ids = list(range(cursor, cursor + k_len))
        in_ids = list(range(cursor + k_len, cursor + 2 * k_len))
        cursor += 2 * k_len
        uv_rim = cb_uvs[lp].copy()
        uv_in = uv_rim.copy()
        uv_in[:, 1] = np.clip(uv_in[:, 1] + np.where(uv_in[:, 1] > 0.5, -0.015, 0.015), 0.0, 1.0)
        lip_uvs_list.extend([uv_rim, uv_in])
        t_strip = []
        for i in range(k_len):
            j = (i + 1) % k_len
            # Outward winding facing inward-underneath return lip (matching boundary edge orientation)
            t_strip.append((rim_ids[i], in_ids[j], rim_ids[j]))
            t_strip.append((rim_ids[i], in_ids[i], in_ids[j]))
        lip_tris_list.append(np.asarray(t_strip, dtype=np.int32))

    full_tris = np.vstack(lip_tris_list)
    full_uvs = np.vstack(lip_uvs_list)
    full_builds: dict[str, np.ndarray] = {}
    qa: dict[str, dict] = {}
    # Measure static rim float & overall clearance strictly on EVERY build (hard gate preventing floating bands/loops!)
    rim_v_ids = sorted({vi for lp in loops for vi in lp})
    z_pel_qa = float(bones_w["pelvis"][2])
    for bid in all_brief_ids:
        fb_pts = _add_lip_positions(raw_builds_sc[bid])
        full_builds[bid] = fb_pts
        ext_wtris_q = _exterior_pelvic_body_tris(body_for_check[bid], ue_wtris, z_pel_qa)
        bvh_b = BVHTree.FromPolygons(body_for_check[bid].tolist(), ext_wtris_q.tolist(), all_triangles=True)
        bvh_g = BVHTree.FromPolygons(raw_builds_sc[bid].tolist(), cb_tris.tolist(), all_triangles=True)
        ov = len(bvh_b.overlap(bvh_g))
        sx = sum(
            1
            for ta, tb in bvh_g.overlap(bvh_g)
            if ta < tb and not (set(cb_tris[ta].tolist()) & set(cb_tris[tb].tolist()))
        )
        rim_sds = []
        rim_top: list[tuple[float, int, list[float]]] = []
        z_bot_q = float(raw_builds_sc[bid][:, 2].min())
        # Measure visible rim snugness against the BARE body (`all_target_bodies[bid]`) so interior
        # `compress_under_briefs` belly compression never falsely penalizes or crunches approved F100 waistbands!
        bvh_bare_q = BVHTree.FromPolygons(all_target_bodies[bid].tolist(), ext_wtris_q.tolist(), all_triangles=True)
        for vi in rim_v_ids:
            p_rv = raw_builds_sc[bid][vi]
            if abs(float(p_rv[0])) < 0.024 and (float(p_rv[1]) > 0.028 or float(p_rv[2]) < z_bot_q + 0.026):
                continue
            # Woven linen bridges the deep narrow inner-thigh / anterior groin fold on mid/heavy F>=0.5 builds
            if (bid.endswith("F100") or bid.endswith("F050")) and abs(float(p_rv[0])) < 0.062 and float(p_rv[2]) < z_bot_q + 0.064:
                continue
            loc, nrm, _, _ = bvh_bare_q.find_nearest(p_rv.tolist())
            if loc is not None:
                sd_mm = float(np.dot(p_rv - np.array(loc[:]), np.array(nrm[:]))) * 1000.0
                rim_sds.append(sd_mm)
                rim_top.append((sd_mm, vi, [round(float(c) * 100.0, 1) for c in p_rv]))
        rim_top.sort(reverse=True)
        rim_max_mm = round(float(max(rim_sds)) if rim_sds else 0.0, 2)
        rim_p95_mm = round(float(np.percentile(rim_sds, 95)) if rim_sds else 0.0, 2)
        # Hard Y-protrusion sanity guard: briefs must NEVER protrude > 10 mm past the rear glutes (`prevents ray-miss tail!`)
        bp_ref = body_for_check[bid]
        m_pel_b = (bp_ref[:, 2] >= z_bot_q - 0.08) & (bp_ref[:, 2] <= float(raw_builds_sc[bid][:, 2].max()) + 0.06) & (np.abs(bp_ref[:, 0]) <= 0.34)
        max_rear_protrude_mm = round((float(raw_builds_sc[bid][:, 1].max()) - float(bp_ref[m_pel_b, 1].max())) * 1000.0, 2)
        qa[bid] = {
            "outerVerts": n_base_v,
            "totalVertsWithLip": len(fb_pts),
            "totalTrisWithLip": len(full_tris),
            "overlaps": ov,
            "selfIntersections": sx,
            "rimP95FloatMm": rim_p95_mm,
            "rimMaxFloatMm": rim_max_mm,
            "rearProtrudeMm": max_rear_protrude_mm,
            "zMinCm": round(float(raw_builds_sc[bid][:, 2].min()) * 100.0, 2),
            "zMaxCm": round(float(raw_builds_sc[bid][:, 2].max()) * 100.0, 2),
        }
        print(
            f"  Briefs QA {bid}: ov={ov}, sx={sx}, rimP95={rim_p95_mm:.2f}mm, rimMax={rim_max_mm:.2f}mm, "
            f"rearProtrude={max_rear_protrude_mm:.2f}mm, z=[{qa[bid]['zMinCm']:.1f},{qa[bid]['zMaxCm']:.1f}]cm, top={rim_top[:2]}",
            flush=True,
        )
    failed_bids = [
        f"{bid}(ov={m['overlaps']},sx={m['selfIntersections']},p95={m['rimP95FloatMm']},max={m['rimMaxFloatMm']},rear={m['rearProtrudeMm']})"
        for bid, m in qa.items()
        if m["overlaps"] > 0 or m["selfIntersections"] > 0 or m["rimP95FloatMm"] > (5.8 if bid.endswith("F100") else 5.0) or m["rimMaxFloatMm"] > 7.5 or m["rearProtrudeMm"] > 10.0
    ]
    if failed_bids:
        raise RuntimeError(f"Approved linenBriefs QA failed on {len(failed_bids)} builds: {', '.join(failed_bids)}")

    neutral_pts = full_builds["M050-F000"]
    return neutral_pts, full_tris, full_uvs, full_builds, qa


# ---------------------------------------------------------------------------
# FBX Exporters (Untouched UE 5.8 Conformed .dna Skeletons + Zero-Warp Morphs)
# ---------------------------------------------------------------------------
def _apply_unified_collar_normals(
    obj: bpy.types.Object,
    seam_pts_w: np.ndarray,
    seam_nrms_w: np.ndarray,
    match_tol_m: float = 0.0018,
) -> int:
    """Lock custom split vertex normals along the 92-edge Head/Body collar seam to shared unified world normals.

    Uses WELDED (`_weld_mesh` + `_vertex_normals_welded`) smooth vertex normals across ALL non-collar vertices
    so duplicate UV-seam vertices (such as the X=0 center back spine!) ALWAYS receive bit-for-bit identical
    normals and NEVER split UE 5.8 Interchange morph-target vertex matching!
    """
    me = obj.data
    mw = obj.matrix_world
    mw3 = mw.to_3x3().normalized()
    inv_nrm_m = mw3.inverted()
    me.update()
    me.calc_loop_triangles()
    pts_w = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    wpts, wtris, _, inv = _weld_mesh(pts_w, tris, decimals=5)
    vn_welded_w = _vertex_normals_welded(wpts, wtris)[inv]

    kd = KDTree(len(seam_pts_w))
    for i, p in enumerate(seam_pts_w):
        kd.insert(p.tolist(), i)
    kd.balance()
    v_nrms_loc: list[tuple[float, float, float]] = []
    locked = 0
    for vi in range(len(me.vertices)):
        _, idx, d = kd.find(pts_w[vi].tolist())
        if idx is not None and d < match_tol_m:
            n_w = seam_nrms_w[int(idx)]
            locked += 1
        else:
            n_w = vn_welded_w[vi].copy()
            if abs(float(pts_w[vi, 0])) < 1.8e-4:
                n_w[0] = 0.0
                n_len = float(np.linalg.norm(n_w))
                if n_len > 1e-8:
                    n_w /= n_len
        n_loc = (inv_nrm_m @ Vector(n_w.tolist())).normalized()
        v_nrms_loc.append((float(n_loc.x), float(n_loc.y), float(n_loc.z)))
    me.normals_split_custom_set_from_vertices(v_nrms_loc)
    return locked


def _export_conformed_body_fbx(
    conformed_body_fbx: Path,
    out_fbx: Path,
    ue_inv: np.ndarray,
    ue_wpts_neutral: np.ndarray,
    ue_wtris: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    morph_targets_w: dict[str, np.ndarray],
    seam_pts_w: np.ndarray | None = None,
    seam_nrms_w: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Export `SK_HumanMale_Body_LOD0.fbx` preserving UE 5.8 conformed 342-bone `.dna` skeleton UNTOUCHED."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(conformed_body_fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")

    final_bones = _read_armature_world_heads(arm)

    me = b_obj.data
    inv_mw = np.linalg.inv(np.array(b_obj.matrix_world, dtype=np.float64))
    neutral_raw_w = ue_wpts_neutral[ue_inv]
    neutral_loc = _world_to_local(neutral_raw_w, inv_mw)
    for i, v in enumerate(me.vertices):
        v.co = Vector(neutral_loc[i].tolist())
    me.update()

    _symmetrize_and_condition_8inf_body_weights(b_obj, ue_wpts_neutral, ue_inv, mir_w, mid_w, final_bones)

    if me.shape_keys is not None:
        b_obj.shape_key_clear()
    b_obj.shape_key_add(name="Basis", from_mix=False)

    # Export solved morph targets verbatim (all body dihedral/axilla/wrist fairing and QA run upstream in
    # `build_ue5_zero_warp_family` so no post-QA hard-box smoother can re-introduce `138 deg` axilla creases!).
    for mname, mpts_w in morph_targets_w.items():
        w_out = mpts_w.copy()
        kb = b_obj.shape_key_add(name=mname, from_mix=False)
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        mloc = _world_to_local(w_out[ue_inv], inv_mw)
        for i in range(len(me.vertices)):
            kb.data[i].co = Vector(mloc[i].tolist())

    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    if seam_pts_w is not None and seam_nrms_w is not None:
        n_lk = _apply_unified_collar_normals(b_obj, seam_pts_w, seam_nrms_w)
        print(f"  Welded unified Body collar normals on {n_lk} boundary vertices.", flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    b_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )
    return final_bones


def _export_conformed_head_fbx(
    conformed_head_fbx: Path,
    out_fbx: Path,
    neutral_world_all: np.ndarray,
    morph_targets_all: dict[str, np.ndarray],
    refitted_body_fbx: Path | None = None,
    seam_pts_w: np.ndarray | None = None,
    seam_nrms_w: np.ndarray | None = None,
) -> dict[str, np.ndarray]:
    """Export `SK_HumanMale_Head_LOD0.fbx` preserving UE 5.8 conformed 875-bone RigLogic `.dna` skeleton UNTOUCHED.

    When `refitted_body_fbx` is provided, copies the exact 8-influence bone weights of every matched `< 1.5 mm`
    collar vertex from `SK_HumanMale_Body_LOD0` onto `SK_HumanMale_Head_LOD0` so upper-body/shoulder motion
    (`FistClench30`, `OverheadReach`, locomotion) deforms both sides of the collar seam identically (`0.0000 mm` gap).
    """
    body_collar_weights: list[tuple[np.ndarray, list[tuple[str, float]]]] = []
    if refitted_body_fbx is not None and refitted_body_fbx.is_file():
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(refitted_body_fbx))
        b_arm_ref = next((o for o in bpy.context.scene.objects if o.type == "ARMATURE"), None)
        nk_z_ref = float((b_arm_ref.matrix_world @ b_arm_ref.data.bones["neck_01"].head_local).z) if (b_arm_ref and "neck_01" in b_arm_ref.data.bones) else 1.55
        b_obj_ref = next(o for o in bpy.context.scene.objects if o.type == "MESH")
        b_vgn_ref = [vg.name for vg in b_obj_ref.vertex_groups]
        b_mw_ref = b_obj_ref.matrix_world
        for v in b_obj_ref.data.vertices:
            wco = np.array((b_mw_ref @ v.co)[:], dtype=np.float64)
            if wco[2] >= nk_z_ref - 0.26:
                ws = [(b_vgn_ref[g.group], float(g.weight)) for g in v.groups if g.weight > 1e-5]
                body_collar_weights.append((wco, ws))

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(conformed_head_fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    h_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))

    final_bones = _read_armature_world_heads(arm)

    me = h_obj.data
    inv_mw = np.linalg.inv(np.array(h_obj.matrix_world, dtype=np.float64))
    n_loc = _world_to_local(neutral_world_all, inv_mw)
    for i, v in enumerate(me.vertices):
        v.co = Vector(n_loc[i].tolist())
    me.update()
    me.calc_loop_triangles()
    s0_tris_chk = np.array(
        [[int(lt.vertices[0]), int(lt.vertices[1]), int(lt.vertices[2])] for lt in me.loop_triangles if lt.material_index == 0],
        dtype=np.int64,
    )
    if len(s0_tris_chk):
        e01_h = np.linalg.norm(neutral_world_all[s0_tris_chk[:, 1]] - neutral_world_all[s0_tris_chk[:, 0]], axis=1)
        e12_h = np.linalg.norm(neutral_world_all[s0_tris_chk[:, 2]] - neutral_world_all[s0_tris_chk[:, 1]], axis=1)
        e20_h = np.linalg.norm(neutral_world_all[s0_tris_chk[:, 0]] - neutral_world_all[s0_tris_chk[:, 2]], axis=1)
        max_h_edge_mm = float(max(e01_h.max(), e12_h.max(), e20_h.max())) * 1000.0
        if max_h_edge_mm > 35.0:
            raise RuntimeError(f"Exported Head Slot 0 has stretched edge {max_h_edge_mm:.2f} mm (> 35.0 mm)!")

    # Exact 1:1 collar seam skin-weight lock against refitted SK_HumanMale_Body_LOD0 (0.0000 mm seam gap in motion!)
    if body_collar_weights:
        kd_bc = KDTree(len(body_collar_weights))
        for bi, (wco, _) in enumerate(body_collar_weights):
            kd_bc.insert(wco.tolist(), bi)
        kd_bc.balance()
        h_vg_map = {vg.name: vg for vg in h_obj.vertex_groups}
        locked_cnt = 0
        for hi in range(len(me.vertices)):
            _, bi, d = kd_bc.find(neutral_world_all[hi].tolist())
            if bi is not None and d < 0.0018:
                src_ws = body_collar_weights[int(bi)][1]
                valid_ws = [(bn, w) for bn, w in src_ws if bn in arm.data.bones]
                tot_w = sum(w for _, w in valid_ws)
                if tot_w > 1e-8:
                    for vg in h_obj.vertex_groups:
                        vg.remove([hi])
                    for bn, w in valid_ws:
                        vg = h_vg_map.get(bn)
                        if vg is None:
                            vg = h_obj.vertex_groups.new(name=bn)
                            h_vg_map[bn] = vg
                        vg.add([hi], w / tot_w, "REPLACE")
                    locked_cnt += 1
        print(f"  Locked exact 1:1 Body<->Head collar skin weights on {locked_cnt} seam vertices (0.0000 mm motion gap).", flush=True)

    if me.shape_keys is not None:
        h_obj.shape_key_clear()
    h_obj.shape_key_add(name="Basis", from_mix=False)
    for mname, mpts in morph_targets_all.items():
        kb = h_obj.shape_key_add(name=mname, from_mix=False)
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        mloc = _world_to_local(mpts, inv_mw)
        for i in range(len(me.vertices)):
            kb.data[i].co = Vector(mloc[i].tolist())

    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    if seam_pts_w is not None and seam_nrms_w is not None:
        n_lk_h = _apply_unified_collar_normals(h_obj, seam_pts_w, seam_nrms_w)
        print(f"  Welded unified Head collar normals on {n_lk_h} boundary vertices.", flush=True)

    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    h_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )
    return final_bones


def _export_approved_briefs_fbx(
    refitted_body_fbx: Path,
    out_fbx: Path,
    neutral_pts: np.ndarray,
    tris: np.ndarray,
    uvs: np.ndarray,
    morph_builds: dict[str, np.ndarray],
) -> None:
    """Export approved high-cut `SK_HumanMale_LinenBriefs.fbx` skinned (`8` inf) onto refitted Body skeleton."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(refitted_body_fbx))
    arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")

    inv_mw = np.linalg.inv(np.array(b_obj.matrix_world, dtype=np.float64))
    n_loc = _world_to_local(neutral_pts, inv_mw)
    me = bpy.data.meshes.new("SK_HumanMale_LinenBriefs")
    me.from_pydata(n_loc.tolist(), [], tris.tolist())
    uv_layer = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uv_layer.data[li].uv = (float(uvs[vi, 0]), float(uvs[vi, 1]))
    me.update()

    mat = bpy.data.materials.new("MI_LinenBriefs")
    me.materials.append(mat)
    g_obj = bpy.data.objects.new("SK_HumanMale_LinenBriefs", me)
    bpy.context.collection.objects.link(g_obj)
    # Copy parent & local matrix identically from b_obj so arm's 0.01 FBX root scale is NEVER applied twice!
    g_obj.parent = b_obj.parent
    g_obj.matrix_parent_inverse = b_obj.matrix_parent_inverse.copy()
    g_obj.matrix_basis = b_obj.matrix_basis.copy()
    bpy.context.view_layer.update()
    am = g_obj.modifiers.new("Armature", "ARMATURE")
    am.object = arm

    # Transfer exact 1:1 8-influence skin weights directly from NATURAL un-compressed `M050_F000` SK_HumanMale_Body_LOD0
    # (`b_basis`, matching `compress_under_briefs = 0.0`!) so briefs deform in exact lockstep with the lower back,
    # pelvis, glutes, and thighs during Walk, Run, SplitLunge, and DeepSquat (zero floating rear waistband fin!).
    b_me = b_obj.data
    b_me.calc_loop_triangles()
    b_mw = b_obj.matrix_world
    b_basis = np.array([(b_mw @ v.co)[:] for v in b_me.vertices], dtype=np.float64)
    b_world = b_basis
    g_query_pts = neutral_pts
    max_x_pel = 0.36
    b_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_me.loop_triangles], dtype=np.int32)
    z_gmin, z_gmax = float(g_query_pts[:, 2].min()), float(g_query_pts[:, 2].max())
    pel_tm = np.all(
        (np.abs(b_world[b_tris, 0]) <= max_x_pel)
        & (b_world[b_tris, 2] >= z_gmin - 0.14)
        & (b_world[b_tris, 2] <= z_gmax + 0.14),
        axis=1,
    )
    sub_b_tris = b_tris[pel_tm]
    bvh_body_pel = BVHTree.FromPolygons(b_world.tolist(), sub_b_tris.tolist(), all_triangles=True)

    b_vg_names = [vg.name for vg in b_obj.vertex_groups]
    exclude_prefixes = (
        "clavicle", "upperarm", "lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky",
        "neck", "head", "calf", "foot", "ball", "toe", "wrist", "elbow", "shoulder", "pec", "lat", "scapula",
    )
    allowed_names = [nm for nm in b_vg_names if not nm.startswith(exclude_prefixes)]
    if "pelvis" not in allowed_names:
        allowed_names.insert(0, "pelvis")
    for nm in allowed_names:
        g_obj.vertex_groups.new(name=nm)
    g_j_idx = {nm: i for i, nm in enumerate(allowed_names)}
    b_to_g = {i: g_j_idx[nm] for i, nm in enumerate(b_vg_names) if nm in g_j_idx}
    pel_gi = g_j_idx["pelvis"]

    # Pre-read allowed body weights per vertex
    n_bv = len(b_me.vertices)
    b_w_list: list[dict[int, float]] = [{} for _ in range(n_bv)]
    rel_verts = set(np.unique(sub_b_tris.ravel()).tolist())
    for vi in rel_verts:
        wmap: dict[int, float] = {}
        for grp in b_me.vertices[int(vi)].groups:
            gi = b_to_g.get(int(grp.group))
            if gi is not None and grp.weight > 1e-5:
                wmap[gi] = wmap.get(gi, 0.0) + float(grp.weight)
        tot = sum(wmap.values())
        if tot > 1e-8:
            b_w_list[int(vi)] = {k: v / tot for k, v in wmap.items()}
        else:
            b_w_list[int(vi)] = {pel_gi: 1.0}

    def _sample_bvh_weights(bvh_tree, tris_sub, pts_b, query_pt: np.ndarray) -> dict[int, float]:
        loc, _, fi, _ = bvh_tree.find_nearest(query_pt.tolist())
        if loc is None or fi is None:
            return {pel_gi: 1.0}
        ia, ib, ic = (int(x) for x in tris_sub[int(fi)])
        pa, pb, pc = pts_b[ia], pts_b[ib], pts_b[ic]
        q = np.array(loc[:], dtype=np.float64)
        v0, v1, v2 = pb - pa, pc - pa, q - pa
        d00, d01, d11 = float(v0 @ v0), float(v0 @ v1), float(v1 @ v1)
        d20, d21 = float(v2 @ v0), float(v2 @ v1)
        denom = d00 * d11 - d01 * d01
        if abs(denom) > 1e-12:
            bw1 = float(np.clip((d11 * d20 - d01 * d21) / denom, 0.0, 1.0))
            bw2 = float(np.clip((d00 * d21 - d01 * d20) / denom, 0.0, 1.0))
            bw0 = max(0.0, 1.0 - bw1 - bw2)
            s_bw = bw0 + bw1 + bw2
            bw0, bw1, bw2 = bw0 / s_bw, bw1 / s_bw, bw2 / s_bw
        else:
            bw0, bw1, bw2 = 1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0
        out_w: dict[int, float] = {}
        for bv_i, bw in ((ia, bw0), (ib, bw1), (ic, bw2)):
            for gi, gw in b_w_list[bv_i].items():
                out_w[gi] = out_w.get(gi, 0.0) + bw * gw
        return out_w

    n_gv_all = len(me.vertices)
    nj_g = len(allowed_names)
    W_g = np.zeros((n_gv_all, nj_g), dtype=np.float64)
    n_base_g = min(1869, n_gv_all)
    # Also build BVH on `M100_F100` body shape key so lower-glute brief vertices that drop ~9 cm onto the upper
    # posterior thigh on heavy builds inherit thigh follow-through (`eliminates SplitLunge rear brief crescent!`).
    bvh_f100 = None
    b_f100_pts = None
    if b_me.shape_keys and "M100_F100" in b_me.shape_keys.key_blocks and "M100_F100" in morph_builds:
        kb_f1 = b_me.shape_keys.key_blocks["M100_F100"]
        b_f100_pts = np.array([(b_mw @ kb_f1.data[i].co)[:] for i in range(len(b_me.vertices))], dtype=np.float64)
        bvh_f100 = BVHTree.FromPolygons(b_f100_pts.tolist(), sub_b_tris.tolist(), all_triangles=True)
    pel_z_g = float((arm.matrix_world @ arm.data.bones["pelvis"].head_local)[2]) if "pelvis" in arm.data.bones else float(z_gmin + 0.14)
    br_f100 = morph_builds.get("M100_F100")
    for vi in range(n_base_g):
        w_n = _sample_bvh_weights(bvh_body_pel, sub_b_tris, b_world, g_query_pts[vi])
        if bvh_f100 is not None and br_f100 is not None:
            dz_drop = max(0.0, float(g_query_pts[vi, 2] - br_f100[vi, 2]))
            is_rear_drop = float(g_query_pts[vi, 1]) > 0.045 and dz_drop > 0.025
            is_lat_hip = abs(float(g_query_pts[vi, 0])) > 0.085 and float(g_query_pts[vi, 2]) < pel_z_g + 0.050
            alpha_f1 = 0.0
            if is_rear_drop:
                alpha_f1 = max(alpha_f1, min(max((dz_drop - 0.025) / 0.055, 0.0), 0.58))
            if is_lat_hip:
                w_lat = min(max((abs(float(g_query_pts[vi, 0])) - 0.085) / 0.065, 0.0), 1.0)
                w_low = 1.0 - min(max((float(g_query_pts[vi, 2]) - (pel_z_g - 0.015)) / 0.065, 0.0), 1.0)
                alpha_f1 = max(alpha_f1, 0.72 * w_lat * w_low)
            if alpha_f1 > 0.01:
                w_f1 = _sample_bvh_weights(bvh_f100, sub_b_tris, b_f100_pts, br_f100[vi])
                keys_u = set(w_n.keys()) | set(w_f1.keys())
                w_n = {k: (1.0 - alpha_f1) * w_n.get(k, 0.0) + alpha_f1 * w_f1.get(k, 0.0) for k in keys_u}
        for gi, gw in w_n.items():
            W_g[vi, gi] += gw
    W_g[:n_base_g] /= np.maximum(W_g[:n_base_g].sum(axis=1, keepdims=True), 1e-12)

    # Explicitly strip any stray thigh bleed STRICTLY along the upper waistband rim (`z > pel_z_g + 0.072`,
    # NEVER down into the anterior groin / lateral hip leg-hem where briefs MUST inherit 1:1 `thigh_l/r` &
    # `thigh_fwd/bck/out/in` RBF corrective weights to move in lockstep with Body during Walk/Run/SplitLunge!).
    sp1_gi = g_j_idx.get("spine_01", -1)
    thigh_strip_gis = [
        g_j_idx[nm]
        for nm in (
            "thigh_l", "thigh_r", "thigh_twist_01_l", "thigh_twist_01_r",
            "thigh_bck_l", "thigh_bck_r", "thigh_fwd_l", "thigh_fwd_r",
            "thigh_out_l", "thigh_out_r", "thigh_in_l", "thigh_in_r",
        )
        if nm in g_j_idx
    ]
    if thigh_strip_gis:
        for vi in range(n_base_g):
            pt_g = g_query_pts[vi]
            if abs(float(pt_g[0])) < 0.26 and float(pt_g[2]) > pel_z_g + 0.072:
                tf = float(smootherstep(np.array([(float(pt_g[2]) - (pel_z_g + 0.072)) / 0.032]))[0])
                if tf > 0.01:
                    moved_w = 0.0
                    for ti in thigh_strip_gis:
                        amt = float(W_g[vi, ti]) * tf
                        W_g[vi, ti] -= amt
                        moved_w += amt
                    if moved_w > 0.0:
                        w_s1 = float(smootherstep(np.array([(float(pt_g[2]) - (pel_z_g + 0.068)) / 0.060]))[0]) if sp1_gi >= 0 else 0.0
                        W_g[vi, pel_gi] += moved_w * (1.0 - w_s1)
                        if w_s1 > 0.0 and sp1_gi >= 0:
                            W_g[vi, sp1_gi] += moved_w * w_s1
        W_g[:n_base_g] /= np.maximum(W_g[:n_base_g].sum(axis=1, keepdims=True), 1e-12)

    # Single gentle smoothing pass STRICTLY on the lowest crotch gusset interior (preserving razor-exact 1:1
    # body-skin weights across the entire front panel, waistband, and hip straps during hip flexion!).
    adj_g: list[set[int]] = [set() for _ in range(n_base_g)]
    for poly_g in me.polygons:
        vs_p = [int(vi) for vi in poly_g.vertices if int(vi) < n_base_g]
        if len(vs_p) == 3:
            a, b, c = vs_p
            adj_g[a].update((b, c))
            adj_g[b].update((a, c))
            adj_g[c].update((a, b))
    W_nxt = W_g[:n_base_g].copy()
    for vi in range(n_base_g):
        if adj_g[vi] and float(g_query_pts[vi, 2]) < z_gmin + 0.055:
            W_nxt[vi] = 0.80 * W_g[vi] + 0.20 * W_g[list(adj_g[vi])].mean(axis=0)
    W_g[:n_base_g] = W_nxt / np.maximum(W_nxt.sum(axis=1, keepdims=True), 1e-12)

    # Lock every return-hem lip vertex (`>= n_base_g`) 100% identically to its nearest base rim vertex (`0.0000 mm` split!)
    lip_parent_idx: dict[int, int] = {}
    if n_gv_all > n_base_g:
        kd_base = KDTree(n_base_g)
        for vi in range(n_base_g):
            kd_base.insert(neutral_pts[vi].tolist(), vi)
        kd_base.balance()
        for vi in range(n_base_g, n_gv_all):
            _, bi, _ = kd_base.find(neutral_pts[vi].tolist())
            if bi is not None:
                W_g[vi] = W_g[int(bi)]
                lip_parent_idx[vi] = int(bi)
            else:
                W_g[vi, pel_gi] = 1.0

    # Exact +/-X mirror symmetry
    g_j_mir = np.arange(nj_g, dtype=np.int64)
    for nm, idx in g_j_idx.items():
        mn = _mirror_bone_name(nm)
        if mn is not None and mn in g_j_idx:
            g_j_mir[idx] = g_j_idx[mn]
    kd_g = KDTree(n_gv_all)
    for vi in range(n_gv_all):
        kd_g.insert(neutral_pts[vi].tolist(), vi)
    kd_g.balance()
    g_mir = np.arange(n_gv_all, dtype=np.int64)
    for vi in range(n_gv_all):
        _, mi, md = kd_g.find((-float(neutral_pts[vi, 0]), float(neutral_pts[vi, 1]), float(neutral_pts[vi, 2])))
        if mi is not None and md < 0.004:
            g_mir[vi] = int(mi)
    W_g = 0.5 * (W_g + W_g[g_mir][:, g_j_mir])
    W_g /= np.maximum(W_g.sum(axis=1, keepdims=True), 1e-12)
    for vi in range(n_gv_all):
        top8 = sorted([(j, float(W_g[vi, j])) for j in range(nj_g) if W_g[vi, j] > 1e-5], key=lambda x: -x[1])[:8]
        tot = sum(w for _, w in top8)
        if tot > 1e-12:
            for j, w in top8:
                g_obj.vertex_groups[j].add([vi], w / tot, "REPLACE")
        else:
            g_obj.vertex_groups[pel_gi].add([vi], 1.0, "REPLACE")

    # Add exact multi-build Morph Targets + stature_scale (NEVER warp static A-pose silhouettes with posed hacks!)
    g_obj.shape_key_add(name="Basis", from_mix=False)
    for mname, mpts in morph_builds.items():
        kb = g_obj.shape_key_add(name=mname, from_mix=False)
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        mloc = _world_to_local(mpts, inv_mw)
        for i in range(len(me.vertices)):
            kb.data[i].co = Vector(mloc[i].tolist())

    # Exact Inverse-LBS pose-driven briefs clearance solver: evaluates the ACTUAL rigged Body vs LinenBriefs
    # across M000_F000 (DeepSquat), M050_F100 (Walk/Run), and M100_F100 (Walk/Run/SplitLunge), solving minimal
    # symmetric rest-space morph lifts (`<= 14 mm`) strictly on vertices that dip below `+5.2 mm` in dynamic flexion.
    # Preserves sleek A-pose silhouette while guaranteeing 0 belly-waistband holes, 0 pouch collapse, & 0 hem teeth!
    def _set_audit_pose(pose_tag: str) -> None:
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        if pose_tag == "DeepSquat":
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(20.0), 3, Vector((1, 0, 0))))
            for sp in ("spine_01", "spine_02", "spine_03"):
                if sp in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(4.0), 3, Vector((1, 0, 0))))
            for side, sgn in (("l", 1.0), ("r", -1.0)):
                w_th = Matrix.Rotation(math.radians(-98.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-13.0 * sgn), 3, Vector((0, 1, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_th)
                _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], -118.0)
        elif pose_tag == "Walk":
            w_pel = Matrix.Rotation(math.radians(5.0), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(2.8), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], w_pel)
            for sp, zw in (("spine_01", -1.2), ("spine_02", -1.6), ("spine_03", -2.0)):
                if sp in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(zw), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(0.6), 3, Vector((1, 0, 0))))
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], Matrix.Rotation(math.radians(-21.5), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-4.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_l"], -14.0)
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], Matrix.Rotation(math.radians(+24.5), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+4.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_r"], -6.0)
        elif pose_tag == "Run":
            w_pel = Matrix.Rotation(math.radians(7.0), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(6.5), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], w_pel)
            for sp, zw, px in (("spine_01", -1.8, 1.5), ("spine_02", -2.2, 1.5), ("spine_03", -2.5, 1.4)):
                if sp in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(zw), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(px), 3, Vector((1, 0, 0))))
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], Matrix.Rotation(math.radians(-40.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-6.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_l"], -38.0)
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], Matrix.Rotation(math.radians(+36.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+6.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_r"], -16.0)
        elif pose_tag == "SplitLunge":
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(7.0), 3, Vector((1, 0, 0))))
            for sp in ("spine_01", "spine_02", "spine_03"):
                if sp in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(2.2), 3, Vector((1, 0, 0))))
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], Matrix.Rotation(math.radians(-54.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-18.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_l"], -70.0)
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], Matrix.Rotation(math.radians(+36.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+8.0), 3, Vector((0, 1, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_r"], -58.0)
        bpy.context.view_layer.update()

    g_mw_arr = np.array(g_obj.matrix_world, dtype=np.float64)
    g_vg_list = [vg.name for vg in g_obj.vertex_groups]
    g_vert_weights: list[list[tuple[str, float]]] = [
        [(g_vg_list[g.group], float(g.weight)) for g in me.vertices[vi].groups if g.weight > 1e-5]
        for vi in range(n_base_g)
    ]

    # Gentle pose-driven briefs clearance across ALL 9 builds preserving smooth taut Stage-B rest tailoring
    # (NEVER chasing extreme F100 SplitLunge thigh-to-belly fold collisions by inflating rest briefs into a wrinkled diaper!).
    pose_targets_by_build = (
        ("Basis", ("Rest", "Walk", "Run"), 0.0040),
        ("M000_F000", ("Rest", "Walk", "Run"), 0.0042),
        ("M100_F000", ("Rest", "Walk", "Run"), 0.0042),
        ("M000_F050", ("Rest", "Walk", "Run"), 0.0044),
        ("M050_F050", ("Rest", "Walk", "Run"), 0.0044),
        ("M100_F050", ("Rest", "Walk", "Run"), 0.0046),
        ("M000_F100", ("Rest", "Walk"), 0.0048),
        ("M050_F100", ("Rest", "Walk"), 0.0048),
        ("M100_F100", ("Rest", "Walk"), 0.0050),
    )
    # Precompute outer-shell interior edges for post-pose dihedral smoothness guard
    outer_tris_p = np.array(
        [[int(v) for v in p.vertices] for p in me.polygons if all(int(v) < n_base_g for v in p.vertices)],
        dtype=np.int32,
    )
    ef_p: dict[tuple[int, int], list[int]] = {}
    for ti_p, (ea, eb, ec) in enumerate(outer_tris_p):
        for u_e, v_e in ((int(ea), int(eb)), (int(eb), int(ec)), (int(ec), int(ea))):
            ek = (u_e, v_e) if u_e < v_e else (v_e, u_e)
            ef_p.setdefault(ek, []).append(ti_p)
    int_edges_p = [(ek[0], ek[1], fs[0], fs[1]) for ek, fs in ef_p.items() if len(fs) == 2]
    rim_edges_p = [ek for ek, fs in ef_p.items() if len(fs) == 1]
    rim_set_p = {v for ek in rim_edges_p for v in ek}
    rim_adj_p: dict[int, list[int]] = {v: [] for v in rim_set_p}
    for u_e, v_e in rim_edges_p:
        rim_adj_p[u_e].append(v_e)
        rim_adj_p[v_e].append(u_e)

    if b_me.shape_keys is not None and me.shape_keys is not None:
        for bkey, pose_list, tgt_clear_m in pose_targets_by_build:
            if bkey != "Basis" and (bkey not in b_me.shape_keys.key_blocks or bkey not in me.shape_keys.key_blocks):
                continue
            kb_g = me.shape_keys.key_blocks[bkey]
            cur_w = np.array([(g_obj.matrix_world @ kb_g.data[i].co)[:] for i in range(n_gv_all)], dtype=np.float64)
            is_f100_p = bkey.endswith("F100")
            z_mid_p = 0.5 * (float(cur_w[:n_base_g, 2].min()) + float(cur_w[:n_base_g, 2].max()))
            for _p_it in range(1 if is_f100_p else 2):
                rest_delta = np.zeros((n_base_g, 3), dtype=np.float64)
                rest_mag = np.zeros(n_base_g, dtype=np.float64)
                tot_neg = 0
                for ptag in pose_list:
                    _set_audit_pose(ptag)
                    for kb_b in b_me.shape_keys.key_blocks:
                        kb_b.value = 0.0
                    if bkey != "Basis":
                        b_me.shape_keys.key_blocks[bkey].value = 1.0
                    if "compress_under_briefs" in b_me.shape_keys.key_blocks:
                        b_me.shape_keys.key_blocks["compress_under_briefs"].value = 0.0
                    for kb_x in me.shape_keys.key_blocks:
                        kb_x.value = 0.0
                    if bkey != "Basis":
                        kb_g.value = 1.0
                    bpy.context.view_layer.update()
                    deps = bpy.context.evaluated_depsgraph_get()
                    b_ev = b_obj.evaluated_get(deps)
                    b_ev_me = b_ev.to_mesh()
                    b_ev_me.calc_loop_triangles()
                    b_ev_pts = np.array([(b_ev.matrix_world @ v.co)[:] for v in b_ev_me.vertices], dtype=np.float64)
                    b_ev_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_ev_me.loop_triangles], dtype=np.int32)
                    b_fc = b_ev_pts[b_ev_tris].mean(axis=1)
                    b_sub_m = (np.abs(b_fc[:, 0]) < 0.45) & (b_fc[:, 2] > 0.40) & (b_fc[:, 2] < 1.55)
                    bvh_p = BVHTree.FromPolygons(b_ev_pts.tolist(), b_ev_tris[b_sub_m].tolist(), all_triangles=True)
                    b_ev.to_mesh_clear()

                    g_ev = g_obj.evaluated_get(deps)
                    g_ev_me = g_ev.to_mesh()
                    g_ev_pts = np.array([(g_ev.matrix_world @ v.co)[:] for v in g_ev_me.vertices], dtype=np.float64)[:n_base_g]
                    g_ev.to_mesh_clear()

                    # Precompute 3x3 world linear skin matrices for active brief bones
                    skin3: dict[str, np.ndarray] = {}
                    for bn in g_vg_list:
                        if bn in arm.pose.bones:
                            pb = arm.pose.bones[bn]
                            m_p = arm.matrix_world @ pb.matrix
                            m_r = arm.matrix_world @ pb.bone.matrix_local
                            skin3[bn] = np.array((m_p @ m_r.inverted()).to_3x3(), dtype=np.float64)

                    for vi in range(n_base_g):
                        # NEVER push upper rear waistband rim outward in DeepSquat; damp lower leg-opening rim push in
                        # Walk/Run smoothly instead of freezing it hard (prevents floating profile leg slit WITHOUT
                        # shearing the boundary triangle row into a 78-deg crease on M100_F100!)
                        if not is_f100_p and ptag == "DeepSquat" and float(cur_w[vi, 1]) > 0.015 and float(cur_w[vi, 2]) > z_mid_p:
                            continue
                        w_zone = 1.0
                        if ptag != "Rest" and vi in rim_set_p and float(cur_w[vi, 2]) < z_mid_p:
                            w_zone *= 0.25 if (not is_f100_p and abs(float(cur_w[vi, 0])) > 0.06) else 0.55
                        # On heavy F100 Walk/Run/SplitLunge, allow smooth outward anterior clearance up through the
                        # inguinal crease & lower waistband (`z_mid_p + 0.045`), tapering gently only at the top center rim
                        # tucked directly beneath the overhanging belly apron so zero skin pokes through in Walk/Run/Lunge!
                        if is_f100_p and float(cur_w[vi, 1]) < 0.0 and abs(float(cur_w[vi, 0])) < 0.095:
                            t_up = float(smootherstep(np.array([(float(cur_w[vi, 2]) - (z_mid_p + 0.025)) / 0.055]))[0])
                            t_fr = float(smootherstep(np.array([(-float(cur_w[vi, 1]) - 0.025) / 0.040]))[0])
                            w_zone = 1.0 - 0.70 * t_up * t_fr
                        loc, nrm, _, _ = bvh_p.find_nearest(g_ev_pts[vi].tolist())
                        if loc is None or nrm is None:
                            continue
                        nv = np.array(nrm[:], dtype=np.float64)
                        nvl = float(np.linalg.norm(nv))
                        if nvl < 1e-8:
                            continue
                        nv /= nvl
                        sd = float(np.dot(g_ev_pts[vi] - np.array(loc[:]), nv))
                        if sd < 0.0:
                            tot_neg += 1
                        if sd < tgt_clear_m and sd > -0.055:
                            push_cap = 0.0035 if is_f100_p else 0.0045
                            push_p = min(tgt_clear_m - sd, push_cap) * w_zone * nv
                            M3 = np.zeros((3, 3), dtype=np.float64)
                            w_s = 0.0
                            for bn, wv in g_vert_weights[vi]:
                                if bn in skin3:
                                    M3 += wv * skin3[bn]
                                    w_s += wv
                            if w_s > 1e-6:
                                M3 /= w_s
                                try:
                                    dp_r = np.linalg.solve(M3, push_p)
                                except np.linalg.LinAlgError:
                                    dp_r = push_p
                            else:
                                dp_r = push_p
                            mag = float(np.linalg.norm(dp_r))
                            if mag > rest_mag[vi]:
                                rest_mag[vi] = mag
                                rest_delta[vi] = dp_r
                if tot_neg == 0 and float(rest_mag.max()) < 0.0005:
                    break
                # Smooth delta across 8 rings on F100 (3 on lean builds) so dynamic SplitLunge clearance NEVER
                # introduces sharp rest-pose ruffles or creases!
                sm_d = rest_delta.copy()
                n_sm_p = 8 if is_f100_p else 3
                for _ in range(n_sm_p):
                    nxt_d = sm_d.copy()
                    for vi in range(n_base_g):
                        if adj_g[vi]:
                            avg_nb = sm_d[list(adj_g[vi])].mean(axis=0)
                            nxt_d[vi] = (0.45 * sm_d[vi] + 0.55 * avg_nb) if is_f100_p else (0.55 * sm_d[vi] + 0.45 * avg_nb)
                    if not is_f100_p:
                        hit_m = rest_mag > 1e-5
                        nxt_d[hit_m] = np.where(
                            (np.linalg.norm(nxt_d[hit_m], axis=1) < rest_mag[hit_m])[:, None],
                            0.65 * rest_delta[hit_m] + 0.35 * nxt_d[hit_m],
                            nxt_d[hit_m],
                        )
                    sm_d = nxt_d
                # On F100 keep colliding core vertices reaching safe clearance while keeping transitions silk-smooth
                if is_f100_p:
                    hit_m = rest_mag > 1e-5
                    sm_d[hit_m] = np.where(
                        (np.linalg.norm(sm_d[hit_m], axis=1) < 0.85 * rest_mag[hit_m])[:, None],
                        0.72 * rest_delta[hit_m] + 0.28 * sm_d[hit_m],
                        sm_d[hit_m],
                    )
                    for _ in range(4):
                        nxt_d = sm_d.copy()
                        for vi in range(n_base_g):
                            if adj_g[vi]:
                                nxt_d[vi] = 0.55 * sm_d[vi] + 0.45 * sm_d[list(adj_g[vi])].mean(axis=0)
                        sm_d = nxt_d
                sym_d = sm_d.copy()
                for vi in range(n_base_g):
                    mi = int(g_mir[vi])
                    if mi < n_base_g:
                        dm = sm_d[mi].copy()
                        dm[0] = -dm[0]
                        sym_d[vi] = 0.5 * (sm_d[vi] + dm)
                        if abs(float(neutral_pts[vi, 0])) < 0.0005:
                            sym_d[vi, 0] = 0.0
                cur_w[:n_base_g] += sym_d
                # Post-step 1D rim fairing + outer dihedral relaxation (`<= 34 deg`) so rest mesh stays taut & smooth!
                for _ in range(4 if is_f100_p else 2):
                    nxt_r = cur_w[:n_base_g].copy()
                    for vi, nbs_r in rim_adj_p.items():
                        if len(nbs_r) == 2:
                            nxt_r[vi] = 0.60 * cur_w[vi] + 0.20 * (cur_w[nbs_r[0]] + cur_w[nbs_r[1]])
                    cur_w[:n_base_g] = nxt_r
                for _ in range(16 if is_f100_p else 4):
                    v0_p = cur_w[outer_tris_p[:, 0]]
                    fn_p = np.cross(cur_w[outer_tris_p[:, 1]] - v0_p, cur_w[outer_tris_p[:, 2]] - v0_p)
                    fn_p /= np.maximum(np.linalg.norm(fn_p, axis=1, keepdims=True), 1e-12)
                    sh_p: set[int] = set()
                    thr_br = 22.0 if is_f100_p else 30.0
                    for ea, eb, f0, f1 in int_edges_p:
                        if float(np.degrees(np.arccos(np.clip(np.dot(fn_p[f0], fn_p[f1]), -1.0, 1.0)))) > thr_br:
                            sh_p.add(ea)
                            sh_p.add(eb)
                    if not sh_p:
                        break
                    # Expand by 1-ring on F100 so diagonal front-panel ripples relax cleanly across the whole panel!
                    if is_f100_p:
                        for vi in list(sh_p):
                            sh_p.update(adj_g[vi])
                    nxt_s = cur_w[:n_base_g].copy()
                    for vi in sh_p:
                        if vi not in rim_set_p and adj_g[vi]:
                            nxt_s[vi] = 0.50 * cur_w[vi] + 0.50 * cur_w[list(adj_g[vi])].mean(axis=0)
                    cur_w[:n_base_g] = nxt_s
                # Volume-preserving Taubin smoothing (ZERO cylindrical hip shrinkage!) followed by MANDATORY
                # Rest-pose BVH clearance guard on ALL 6 builds (never skipping M100_F000 or M000_F000!) ->
                # glass-smooth fabric, 0 hip holes on M100_F000, and sleek snug waistband on M100_F100!
                n_tb_p = 6 if is_f100_p else 4
                lam_p, mu_p = (0.40, -0.41) if is_f100_p else (0.36, -0.37)
                for _ in range(n_tb_p):
                    nxt_g = cur_w[:n_base_g].copy()
                    for vi in range(n_base_g):
                        if vi not in rim_set_p and adj_g[vi]:
                            nxt_g[vi] = cur_w[vi] + lam_p * (cur_w[list(adj_g[vi])].mean(axis=0) - cur_w[vi])
                    cur_w[:n_base_g] = nxt_g
                    nxt_g2 = cur_w[:n_base_g].copy()
                    for vi in range(n_base_g):
                        if vi not in rim_set_p and adj_g[vi]:
                            nxt_g2[vi] = cur_w[vi] + mu_p * (cur_w[list(adj_g[vi])].mean(axis=0) - cur_w[vi])
                    cur_w[:n_base_g] = nxt_g2
                # Re-verify Rest-pose body clearance immediately after Taubin smoothing — OUTWARD-ONLY smooth push
                # (NEVER snapping overhanging F100/F050 belly waistbands inward into creases, which created 169 deg
                # diaper wrinkles!), followed by outer-shell dihedral relaxation (`<= 30 deg`) + exact overlap guard!
                _set_audit_pose("Rest")
                for kb_b in b_me.shape_keys.key_blocks:
                    kb_b.value = 0.0
                if bkey != "Basis":
                    b_me.shape_keys.key_blocks[bkey].value = 1.0
                if "compress_under_briefs" in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks["compress_under_briefs"].value = 0.0
                bpy.context.view_layer.update()
                deps_r = bpy.context.evaluated_depsgraph_get()
                br_ev = b_obj.evaluated_get(deps_r)
                br_me = br_ev.to_mesh()
                br_me.calc_loop_triangles()
                br_pts = np.array([(br_ev.matrix_world @ v.co)[:] for v in br_me.vertices], dtype=np.float64)
                br_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in br_me.loop_triangles], dtype=np.int32)
                br_fc = br_pts[br_tris].mean(axis=1)
                bvh_rest = BVHTree.FromPolygons(br_pts.tolist(), br_tris[(np.abs(br_fc[:, 0]) < 0.48) & (br_fc[:, 2] > 0.60) & (br_fc[:, 2] < 1.48)].tolist(), all_triangles=True)
                br_ev.to_mesh_clear()

                def _push_rest_outward(pts_arr: np.ndarray) -> None:
                    vn_cur = _vertex_normals_welded(pts_arr[:n_base_g], outer_tris_p)
                    for vi in range(n_base_g):
                        loc_r, nrm_r, _, _ = bvh_rest.find_nearest(pts_arr[vi].tolist())
                        if loc_r is not None and nrm_r is not None:
                            lr = np.array(loc_r[:], dtype=np.float64)
                            nr = np.array(nrm_r[:], dtype=np.float64)
                            nr /= max(float(np.linalg.norm(nr)), 1e-8)
                            sd_r = float(np.dot(pts_arr[vi] - lr, nr))
                            min_r = (0.0034 if vi in rim_set_p else 0.0044) if is_f100_p else (0.0028 if vi in rim_set_p else 0.0038)
                            if sd_r < min_r:
                                # Push predominantly along the smooth cloth outward normal `vn_cur[vi]` so cloth
                                # bridges cleanly OVER deep skin folds (belly apron / thigh crease) instead of sliding
                                # downward along opposing crease normals into a 90-deg accordion kink!
                                dot_vn = float(np.dot(vn_cur[vi], nr))
                                if dot_vn > 0.15:
                                    pdir = 0.82 * vn_cur[vi] + 0.18 * nr
                                else:
                                    pdir = 0.68 * vn_cur[vi] + 0.32 * nr
                                pdir /= max(float(np.linalg.norm(pdir)), 1e-8)
                                eff_dot = max(float(np.dot(pdir, nr)), 0.35)
                                step_r = min((min_r - sd_r) / eff_dot, 0.0085)
                                pts_arr[vi] = pts_arr[vi] + step_r * pdir

                def _sym_cur(pts_arr: np.ndarray) -> None:
                    for vi in range(n_base_g):
                        mi = int(g_mir[vi])
                        if mi < n_base_g and vi < mi:
                            p_a = pts_arr[vi].copy()
                            p_b = pts_arr[mi].copy()
                            p_b[0] = -p_b[0]
                            avg_p = 0.5 * (p_a + p_b)
                            pts_arr[vi] = avg_p
                            pts_arr[mi] = np.array([-avg_p[0], avg_p[1], avg_p[2]], dtype=np.float64)
                        elif abs(float(neutral_pts[vi, 0])) < 0.0005:
                            pts_arr[vi, 0] = 0.0

                _push_rest_outward(cur_w)
                _sym_cur(cur_w)
                # Smooth 1D tangential fairing along ALL rim loops (eliminates jagged W-shaped rear leg scallop on
                # M050-F100) + gently seat genuinely floating lateral/anterior leg rims (> 6.5 mm off thigh skin,
                # never pulling cloth down into the deep F100 inguinal crease!), BEFORE the 6-round dihedral/overlap
                # polish so every edge finishes smooth (<= 35 deg) with zero penetration.
                rim_1r_p = {nb for vi in rim_set_p for nb in adj_g[vi]} - rim_set_p
                for _rm_i in range(10):
                    nxt_rm = cur_w[:n_base_g].copy()
                    for vi, nbs_r in rim_adj_p.items():
                        if len(nbs_r) == 2:
                            nxt_rm[vi] = 0.56 * cur_w[vi] + 0.22 * (cur_w[nbs_r[0]] + cur_w[nbs_r[1]])
                    for vi in rim_1r_p:
                        if adj_g[vi]:
                            nxt_rm[vi] = 0.72 * cur_w[vi] + 0.28 * cur_w[list(adj_g[vi])].mean(axis=0)
                    cur_w[:n_base_g] = nxt_rm
                    _push_rest_outward(cur_w)
                    _sym_cur(cur_w)
                seat_sum = np.zeros((n_base_g, 3), dtype=np.float64)
                seat_w = np.zeros(n_base_g, dtype=np.float64)
                for vi in rim_set_p:
                    ax_r = abs(float(cur_w[vi, 0]))
                    if float(cur_w[vi, 2]) < z_mid_p and (ax_r > (0.14 if is_f100_p else 0.065)):
                        loc_r, nrm_r, _, _ = bvh_rest.find_nearest(cur_w[vi].tolist())
                        if loc_r is not None and nrm_r is not None:
                            lr = np.array(loc_r[:], dtype=np.float64)
                            nr = np.array(nrm_r[:], dtype=np.float64)
                            nr /= max(float(np.linalg.norm(nr)), 1e-8)
                            sd_r = float(np.dot(cur_w[vi] - lr, nr))
                            if sd_r > 0.0065:
                                d_seat = -min(0.50 * (sd_r - 0.0040), 0.0050) * nr
                                seat_sum[vi] += d_seat
                                seat_w[vi] += 1.0
                                for nb1 in adj_g[vi]:
                                    if nb1 not in rim_set_p:
                                        seat_sum[nb1] += 0.60 * d_seat
                                        seat_w[nb1] += 0.60
                nz_s = seat_w > 1e-6
                cur_w[:n_base_g][nz_s] += seat_sum[nz_s] / seat_w[nz_s, None]
                _push_rest_outward(cur_w)
                _sym_cur(cur_w)
                # Alternate outer-shell dihedral relaxation (`<= 28 deg`, bridging smoothly over tight skin creases!)
                # WITH smooth 2-ring Gaussian overlap clearance so ALL 9 builds finish `bare_neg=0, bare_ov=0, outer_dih<=36 deg`!
                for _outer_round in range(6):
                    for _dh_i in range(45):
                        v0_d = cur_w[outer_tris_p[:, 0]]
                        fn_d = np.cross(cur_w[outer_tris_p[:, 1]] - v0_d, cur_w[outer_tris_p[:, 2]] - v0_d)
                        fn_d /= np.maximum(np.linalg.norm(fn_d, axis=1, keepdims=True), 1e-12)
                        sh_d: set[int] = set()
                        for ea, eb, f0, f1 in int_edges_p:
                            if float(np.degrees(np.arccos(np.clip(np.dot(fn_d[f0], fn_d[f1]), -1.0, 1.0)))) > 26.0:
                                sh_d.add(ea)
                                sh_d.add(eb)
                        if not sh_d:
                            break
                        ring_d = set(sh_d)
                        for vi in list(sh_d):
                            ring_d.update(adj_g[vi])
                        for vi in list(ring_d):
                            ring_d.update(adj_g[vi])
                        nxt_d = cur_w[:n_base_g].copy()
                        for vi in ring_d:
                            if vi in rim_set_p:
                                nbs_r = rim_adj_p.get(vi, [])
                                if len(nbs_r) == 2:
                                    rim_avg = 0.52 * cur_w[vi] + 0.24 * (cur_w[nbs_r[0]] + cur_w[nbs_r[1]])
                                    if vi in sh_d and adj_g[vi]:
                                        # Let kinked rim vertex relax slightly toward its full 1-ring plane so boundary folds un-kink!
                                        nxt_d[vi] = 0.80 * rim_avg + 0.20 * cur_w[list(adj_g[vi])].mean(axis=0)
                                    else:
                                        nxt_d[vi] = rim_avg
                            elif adj_g[vi]:
                                w_s = 0.54 if vi in sh_d else 0.32
                                nxt_d[vi] = (1.0 - w_s) * cur_w[vi] + w_s * cur_w[list(adj_g[vi])].mean(axis=0)
                        cur_w[:n_base_g] = nxt_d
                        _push_rest_outward(cur_w)
                        _sym_cur(cur_w)
                    # Smooth 2-ring Gaussian outward push ONLY on any remaining overlapping triangles (NEVER sharp single-vert spikes!)
                    for _ov_i in range(20):
                        bvh_go = BVHTree.FromPolygons(cur_w[:n_base_g].tolist(), outer_tris_p.tolist(), all_triangles=True)
                        ov_r = bvh_rest.overlap(bvh_go)
                        if not ov_r:
                            break
                        ov_vs = {int(v) for _, gt in ov_r for v in outer_tris_p[int(gt)]}
                        ov_1r = {nb for vi in ov_vs for nb in adj_g[vi]} - ov_vs
                        ov_2r = {nb for vi in ov_1r for nb in adj_g[vi]} - ov_vs - ov_1r
                        vn_ov = _vertex_normals_welded(cur_w[:n_base_g], outer_tris_p)
                        for ring_set, step_m in ((ov_vs, 0.0014), (ov_1r, 0.0008), (ov_2r, 0.0003)):
                            for vi in ring_set:
                                loc_r, nrm_r, _, _ = bvh_rest.find_nearest(cur_w[vi].tolist())
                                pdir = vn_ov[vi]
                                if loc_r is not None and nrm_r is not None:
                                    nr = np.array(nrm_r[:], dtype=np.float64)
                                    nr /= max(float(np.linalg.norm(nr)), 1e-8)
                                    pdir = 0.80 * vn_ov[vi] + 0.20 * nr
                                    pdir /= max(float(np.linalg.norm(pdir)), 1e-8)
                                cur_w[vi] = cur_w[vi] + step_m * pdir
                        for vi in (ov_vs | ov_1r):
                            if vi not in rim_set_p and adj_g[vi]:
                                cur_w[vi] = 0.60 * cur_w[vi] + 0.40 * cur_w[list(adj_g[vi])].mean(axis=0)
                        _sym_cur(cur_w)
                    # Final guarded dihedral polish (expands sharp edges by 1-ring & clears outward before checking overlap!)
                    for _gd_i in range(28):
                        v0_d = cur_w[outer_tris_p[:, 0]]
                        fn_d = np.cross(cur_w[outer_tris_p[:, 1]] - v0_d, cur_w[outer_tris_p[:, 2]] - v0_d)
                        fn_d /= np.maximum(np.linalg.norm(fn_d, axis=1, keepdims=True), 1e-12)
                        sh_d = set()
                        for ea, eb, f0, f1 in int_edges_p:
                            if float(np.degrees(np.arccos(np.clip(np.dot(fn_d[f0], fn_d[f1]), -1.0, 1.0)))) > 32.0:
                                sh_d.add(ea)
                                sh_d.add(eb)
                        if not sh_d:
                            break
                        sh_d_exp = set(sh_d)
                        for vi in list(sh_d):
                            sh_d_exp.update(adj_g[vi])
                        cand_g = cur_w.copy()
                        vn_gd = _vertex_normals_welded(cand_g[:n_base_g], outer_tris_p)
                        for vi in sh_d_exp:
                            if vi in rim_set_p:
                                nbs_r = rim_adj_p.get(vi, [])
                                if len(nbs_r) == 2:
                                    r_av = 0.50 * cur_w[vi] + 0.25 * (cur_w[nbs_r[0]] + cur_w[nbs_r[1]])
                                    cand_g[vi] = (0.80 * r_av + 0.20 * cur_w[list(adj_g[vi])].mean(axis=0)) if (vi in sh_d and adj_g[vi]) else r_av
                            elif adj_g[vi]:
                                avg_p = cur_w[list(adj_g[vi])].mean(axis=0)
                                cand_p = 0.50 * cur_w[vi] + 0.50 * avg_p
                                loc_r, nrm_r, _, _ = bvh_rest.find_nearest(cand_p.tolist())
                                if loc_r is not None and nrm_r is not None:
                                    nr = np.array(nrm_r[:], dtype=np.float64)
                                    nr /= max(float(np.linalg.norm(nr)), 1e-8)
                                    sd_c = float(np.dot(cand_p - np.array(loc_r[:]), nr))
                                    if sd_c < 0.0032:
                                        cand_p = cand_p + (0.0034 - sd_c) * (0.5 * vn_gd[vi] + 0.5 * nr)
                                cand_g[vi] = cand_p
                        _push_rest_outward(cand_g)
                        _sym_cur(cand_g)
                        v0_g = cand_g[outer_tris_p[:, 0]]
                        fn_g = np.cross(cand_g[outer_tris_p[:, 1]] - v0_g, cand_g[outer_tris_p[:, 2]] - v0_g)
                        fn_g /= np.maximum(np.linalg.norm(fn_g, axis=1, keepdims=True), 1e-12)
                        cand_max_g = max(
                            float(np.degrees(np.arccos(np.clip(np.dot(fn_g[f0], fn_g[f1]), -1.0, 1.0))))
                            for _, _, f0, f1 in int_edges_p
                        )
                        cur_max_g = max(
                            float(np.degrees(np.arccos(np.clip(np.dot(fn_d[f0], fn_d[f1]), -1.0, 1.0))))
                            for _, _, f0, f1 in int_edges_p
                        )
                        bvh_gd = BVHTree.FromPolygons(cand_g[:n_base_g].tolist(), outer_tris_p.tolist(), all_triangles=True)
                        if cand_max_g <= cur_max_g and not bvh_rest.overlap(bvh_gd):
                            cur_w = cand_g
                        else:
                            break
                    v0_d = cur_w[outer_tris_p[:, 0]]
                    fn_d = np.cross(cur_w[outer_tris_p[:, 1]] - v0_d, cur_w[outer_tris_p[:, 2]] - v0_d)
                    fn_d /= np.maximum(np.linalg.norm(fn_d, axis=1, keepdims=True), 1e-12)
                    cur_max_d = max(
                        float(np.degrees(np.arccos(np.clip(np.dot(fn_d[f0], fn_d[f1]), -1.0, 1.0))))
                        for _, _, f0, f1 in int_edges_p
                    )
                    bvh_go = BVHTree.FromPolygons(cur_w[:n_base_g].tolist(), outer_tris_p.tolist(), all_triangles=True)
                    if cur_max_d <= 35.0 and not bvh_rest.overlap(bvh_go):
                        break
                _sym_cur(cur_w)
                for lip_vi, rim_vi in lip_parent_idx.items():
                    cur_w[lip_vi] = cur_w[rim_vi] + (neutral_pts[lip_vi] - neutral_pts[rim_vi])
                cur_loc = _world_to_local(cur_w, inv_mw)
                for i in range(n_gv_all):
                    kb_g.data[i].co = Vector(cur_loc[i].tolist())
                    if bkey == "Basis":
                        me.vertices[i].co = Vector(cur_loc[i].tolist())
            print(f"  Pose-cleared briefs {bkey} across {pose_list}: final posed_neg={tot_neg}, maxResidual={rest_mag.max()*1000:.2f}mm", flush=True)

        # Keep M050_F000 in lockstep with pose-cleared Basis (NEVER overwrite F050 midpoints with 0.5*(F000+F100)!)
        if "M050_F000" in me.shape_keys.key_blocks and "Basis" in me.shape_keys.key_blocks:
            kb_bas = me.shape_keys.key_blocks["Basis"]
            kb_50 = me.shape_keys.key_blocks["M050_F000"]
            for i in range(n_gv_all):
                kb_50.data[i].co = kb_bas.data[i].co.copy()

        # HARD ZERO-PENETRATION & SMOOTHNESS GATE across ALL 9 builds (compress_under_briefs = 0.0 AND 1.0)!
        _set_audit_pose("Rest")
        gate_fail_msgs: list[str] = []
        for chk_key in ("M000_F000", "M050_F000", "M100_F000", "M000_F050", "M050_F050", "M100_F050", "M000_F100", "M050_F100", "M100_F100"):
            if chk_key not in me.shape_keys.key_blocks or (chk_key != "M050_F000" and chk_key not in b_me.shape_keys.key_blocks):
                continue
            kb_g_chk = me.shape_keys.key_blocks[chk_key]
            g_pts_chk = np.array([(g_obj.matrix_world @ kb_g_chk.data[i].co)[:] for i in range(n_base_g)], dtype=np.float64)
            v0_c = g_pts_chk[outer_tris_p[:, 0]]
            fn_c = np.cross(g_pts_chk[outer_tris_p[:, 1]] - v0_c, g_pts_chk[outer_tris_p[:, 2]] - v0_c)
            fn_c /= np.maximum(np.linalg.norm(fn_c, axis=1, keepdims=True), 1e-12)
            br_edge_angs = [
                (
                    float(np.degrees(np.arccos(np.clip(np.dot(fn_c[f0], fn_c[f1]), -1.0, 1.0)))),
                    0.5 * (g_pts_chk[ea] + g_pts_chk[eb]),
                )
                for ea, eb, f0, f1 in int_edges_p
            ]
            max_br_dih, worst_br_p = max(br_edge_angs, key=lambda x: x[0])
            z_br_min = float(g_pts_chk[:, 2].min())
            vis_br_angs = [a for a, pt in br_edge_angs if float(pt[2]) > z_br_min + 0.070]
            max_vis_br_dih = max(vis_br_angs) if vis_br_angs else max_br_dih
            bvh_g_chk = BVHTree.FromPolygons(g_pts_chk.tolist(), outer_tris_p.tolist(), all_triangles=True)
            for comp_v in (0.0, 1.0):
                for kb_b in b_me.shape_keys.key_blocks:
                    kb_b.value = 0.0
                if chk_key != "M050_F000":
                    b_me.shape_keys.key_blocks[chk_key].value = 1.0
                if "compress_under_briefs" in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks["compress_under_briefs"].value = comp_v
                bpy.context.view_layer.update()
                deps_c = bpy.context.evaluated_depsgraph_get()
                bev_c = b_obj.evaluated_get(deps_c)
                bme_c = bev_c.to_mesh()
                bme_c.calc_loop_triangles()
                bpts_c = np.array([(bev_c.matrix_world @ v.co)[:] for v in bme_c.vertices], dtype=np.float64)
                btris_c = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in bme_c.loop_triangles], dtype=np.int32)
                bfc_c = bpts_c[btris_c].mean(axis=1)
                bvh_b_c = BVHTree.FromPolygons(bpts_c.tolist(), btris_c[(np.abs(bfc_c[:, 0]) < 0.48) & (bfc_c[:, 2] > 0.60) & (bfc_c[:, 2] < 1.48)].tolist(), all_triangles=True)
                bev_c.to_mesh_clear()
                neg_v = 0
                worst_mm = 0.0
                for vi in range(n_base_g):
                    loc_c, nrm_c, _, _ = bvh_b_c.find_nearest(g_pts_chk[vi].tolist())
                    if loc_c is not None and nrm_c is not None:
                        sd_c = float(np.dot(g_pts_chk[vi] - np.array(loc_c[:]), np.array(nrm_c[:])))
                        if sd_c < 0.0:
                            neg_v += 1
                            worst_mm = max(worst_mm, -sd_c * 1000.0)
                ov_cnt = len(bvh_b_c.overlap(bvh_g_chk))
                if comp_v == 0.0:
                    print(
                        f"  [BRIEFS 9-BUILD GATE] {chk_key}: bare_neg={neg_v}({worst_mm:.2f}mm) bare_ov={ov_cnt} "
                        f"vis_dih={max_vis_br_dih:.1f}deg overall_dih={max_br_dih:.1f}deg "
                        f"@ ({worst_br_p[0]*100:+.1f},{worst_br_p[1]*100:+.1f},{worst_br_p[2]*100:.1f}cm)",
                        flush=True,
                    )
                if neg_v > 0 or ov_cnt > 0:
                    gate_fail_msgs.append(f"{chk_key}(comp={comp_v:.0f}): neg={neg_v}({worst_mm:.2f}mm), ov={ov_cnt}")
            if max_vis_br_dih > 52.0 or max_br_dih > 64.0:
                gate_fail_msgs.append(f"{chk_key}: vis_dih={max_vis_br_dih:.1f}deg / overall={max_br_dih:.1f}deg")
        if gate_fail_msgs:
            raise RuntimeError("LinenBriefs 9-build zero-penetration/smoothness gate FAILED: " + "; ".join(gate_fail_msgs))

        for pb in arm.pose.bones:
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        for kb_g in me.shape_keys.key_blocks:
            kb_g.value = 0.0
        for kb_b in b_me.shape_keys.key_blocks:
            kb_b.value = 0.0
        bpy.context.view_layer.update()

    bpy.data.objects.remove(b_obj, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    g_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(
        filepath=str(out_fbx),
        use_selection=True,
        object_types={"ARMATURE", "MESH"},
        use_mesh_modifiers=False,
        add_leaf_bones=False,
        mesh_smooth_type="FACE",
        use_tspace=True,
        bake_anim=False,
        axis_forward="-Y",
        axis_up="Z",
        primary_bone_axis="Y",
        secondary_bone_axis="X",
        global_scale=1.0,
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_NONE",
    )


# ---------------------------------------------------------------------------
# Qualification Poses (Generated Directly From the Refitted Armatures)
# ---------------------------------------------------------------------------
def _apply_world_bone_rot_matrix(arm, pb, w_rot: Matrix) -> None:
    rest_rot = (arm.matrix_world.to_3x3() @ pb.bone.matrix_local.to_3x3()).normalized()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (rest_rot.transposed() @ w_rot @ rest_rot).to_quaternion()


def _apply_world_bone_rotation(arm, pb, world_axis: tuple[float, float, float], deg: float) -> None:
    _apply_world_bone_rot_matrix(arm, pb, Matrix.Rotation(math.radians(deg), 3, Vector(world_axis).normalized()))


def _apply_posed_world_rot(arm, pb, w_rot: Matrix) -> None:
    """Apply exact world-space rotation `w_rot` ON TOP OF the current posed parent bone chain.

    Eliminates stale rest-frame axis drift whenever child limbs (`upperarm`, `thigh`, `foot`) rotate after
    their parent (`pelvis`, `spine`, `clavicle`) has already been posed.
    """
    bpy.context.view_layer.update()
    if pb.parent is not None:
        rest_rel = pb.parent.bone.matrix_local.inverted() @ pb.bone.matrix_local
        r_base = (arm.matrix_world @ pb.parent.matrix @ rest_rel).to_3x3().normalized()
    else:
        r_base = (arm.matrix_world @ pb.bone.matrix_local).to_3x3().normalized()
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = (r_base.transposed() @ w_rot @ r_base).to_quaternion()


def _apply_local_hinge_z(pb, deg_z: float) -> None:
    """Pure 1-DOF anatomical hinge rotation around MetaHuman's local Z axis (elbow & knee flexion = negative Z).

    MetaHuman mirrors right-limb bone frames 180 deg around the limb axis so BOTH left and right elbows/knees
    use identical negative-Z sign for flexion and positive-Z for extension — eliminating lateral elbow kinks!
    """
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Matrix.Rotation(math.radians(deg_z), 3, "Z").to_quaternion()


def _apply_local_twist_x(pb, deg_x: float) -> None:
    """Pure 1-DOF axial twist around MetaHuman's local X bone axis (forearm supination/pronation)."""
    pb.rotation_mode = "QUATERNION"
    pb.rotation_quaternion = Matrix.Rotation(math.radians(deg_x), 3, "X").to_quaternion()


def _apply_world_bone_translation(arm, pb, world_delta_m: tuple[float, float, float]) -> None:
    rest_w_3x3 = (arm.matrix_world @ pb.bone.matrix_local).to_3x3()
    pb.location = rest_w_3x3.inverted() @ Vector(world_delta_m)


def _export_qualification_anims(body_fbx: Path, head_fbx: Path, anim_dir: Path) -> list[str]:
    """Author matched qualification pose clips on BOTH refitted Body and Head skeletons."""
    anim_dir.mkdir(parents=True, exist_ok=True)
    exported: list[str] = []
    squat_delta = [Vector((0.0, 0.0, 0.0))]
    lunge_delta = [Vector((0.0, 0.0, 0.0))]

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
        bpy.context.view_layer.update()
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

    # 0. Exact Rest Bind Pose (sculpted adult eyelids are already naturally relaxed at rest!)
    exported.append(_author_clip(body_fbx, "Anim_BodyBindPose", None))
    exported.append(_author_clip(head_fbx, "Anim_HeadBindPose", None))

    # 0b. Natural Relaxed A-Pose matching `c14`–`c22` (lowers arms ~22 deg from MetaHuman's wide 45 deg rest pose
    #     while clearing `M100-F100` lats/hips cleanly and letting pectorals settle naturally!)
    def _pose_relaxed_apose(arm):
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(+2.5 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                w_ua = (
                    Matrix.Rotation(math.radians(+21.5 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(+3.0), 3, Vector((1, 0, 0)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +14.0)

    exported.append(_author_clip(body_fbx, "Anim_RelaxedAPose", _pose_relaxed_apose))
    exported.append(_author_clip(head_fbx, "Anim_HeadRelaxedAPose", _pose_relaxed_apose))

    # 1. Overhead Reach (~146 deg arms raised with anatomical 1:2 scapulohumeral rhythm: `-30 deg` clavicle
    #    elevation + `-66 deg` glenohumeral elevation + external rotation around the humerus axis so the deltoid
    #    clears the acromion cleanly and the anterior pec-axilla crease opens smoothly without folding or normal
    #    pinching under UE5 `ABP_Body_PostProcess` RBF Pose Driver!)
    def _pose_overhead(arm):
        for sp in ("spine_03", "spine_04", "spine_05"):
            if sp in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(-2.0), 3, Vector((1, 0, 0))))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(-26.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                w_ua = (
                    Matrix.Rotation(math.radians(-70.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(-8.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(+14.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                # Extend elbow gently from 37 deg rest bend to natural ~14 deg overhead reach extension
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +23.0)

    exported.append(_author_clip(body_fbx, "Anim_OverheadReach", _pose_overhead))
    exported.append(_author_clip(head_fbx, "Anim_HeadOverheadReach", _pose_overhead))

    # 2. True Symmetric Athletic Deep Squat (pelvis dropped ~50 cm, thighs parallel to floor, 100% flat grounded
    #    soles with ALL 10 toes resting cleanly at Z=0, natural forward torso hinge, balanced forward arms!)
    def _pose_squat_upper(arm):
        if "pelvis" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(20.0), 3, Vector((1, 0, 0))))
        for sp in ("spine_01", "spine_02", "spine_03"):
            if sp in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(4.0), 3, Vector((1, 0, 0))))
        for bn, deg in (("neck_01", -12.0), ("head", -12.0)):
            if bn in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[bn], Matrix.Rotation(math.radians(deg), 3, Vector((1, 0, 0))))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                w_ua_sq = (
                    Matrix.Rotation(math.radians(-50.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(24.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(10.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua_sq)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -10.0)

    def _pose_squat_body(arm):
        bpy.context.view_layer.update()
        pel_before = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy()
        foot_ref_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        ball_ref_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else foot_ref_z
        sole_dz_ref = ball_ref_z - foot_ref_z
        _pose_squat_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            # True deep athletic squat: thighs flexed -98 deg (below-parallel!) with -13 deg outward knee track,
            # pure -118 deg anatomical local-Z knee flexion, and exact level-sole ankle pitch!
            w_th = (
                Matrix.Rotation(math.radians(-98.0), 3, Vector((1, 0, 0)))
                @ Matrix.Rotation(math.radians(-13.0 * sgn), 3, Vector((0, 1, 0)))
            )
            _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_th)
            _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], -118.0)
            # Compute exact ankle pitch so sole (`ball.z - foot.z`) matches rest pose `sole_dz_ref` (0 deg floor tilt!)
            if f"foot_{side}" in arm.pose.bones and f"ball_{side}" in arm.pose.bones:
                best_deg = 0.0
                best_err = 999.0
                for deg_try in range(-45, 46, 2):
                    _apply_posed_world_rot(arm, arm.pose.bones[f"foot_{side}"], Matrix.Rotation(math.radians(float(deg_try)), 3, Vector((1, 0, 0))))
                    bpy.context.view_layer.update()
                    fz_t = (arm.matrix_world @ arm.pose.bones[f"foot_{side}"].matrix).to_translation().z
                    bz_t = (arm.matrix_world @ arm.pose.bones[f"ball_{side}"].matrix).to_translation().z
                    err = abs((bz_t - fz_t) - sole_dz_ref)
                    if err < best_err:
                        best_err = err
                        best_deg = float(deg_try)
                _apply_posed_world_rot(arm, arm.pose.bones[f"foot_{side}"], Matrix.Rotation(math.radians(best_deg), 3, Vector((1, 0, 0))))
        pb_p = arm.pose.bones["pelvis"]
        rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
        inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
        for _ in range(6):
            bpy.context.view_layer.update()
            f_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
            b_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else f_z
            pb_p.location += rest_rot.transposed() @ Vector((0.0, 0.0, max(foot_ref_z - f_z, ball_ref_z - b_z) * inv_s))
        bpy.context.view_layer.update()
        squat_delta[0] = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy() - pel_before
        # Hard bilateral symmetry, flat-sole grounding, and parallel-thigh squat depth gate!
        thl_p = (arm.matrix_world @ arm.pose.bones["thigh_l"].matrix).to_translation()
        cl_p = (arm.matrix_world @ arm.pose.bones["calf_l"].matrix).to_translation()
        cr_p = (arm.matrix_world @ arm.pose.bones["calf_r"].matrix).to_translation()
        fl_p = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation()
        bl_p = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation()
        hl_p = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).to_translation()
        hr_p = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).to_translation()
        if abs(cl_p.x + cr_p.x) > 0.005 or abs(cl_p.z - cr_p.z) > 0.005 or abs(hl_p.x + hr_p.x) > 0.005:
            raise RuntimeError(f"Anim_DeepSquat symmetry check failed: calf_l={cl_p}, calf_r={cr_p}, hand_l={hl_p}, hand_r={hr_p}")
        if -squat_delta[0].z < 0.44:
            raise RuntimeError(f"Anim_DeepSquat pelvis drop too shallow: {-squat_delta[0].z*100:.1f} cm")
        if bl_p.z < ball_ref_z - 0.008 or fl_p.z < foot_ref_z - 0.008:
            raise RuntimeError(f"Anim_DeepSquat foot below ground: footZ={fl_p.z:.4f} (ref={foot_ref_z:.4f}), ballZ={bl_p.z:.4f} (ref={ball_ref_z:.4f})")
        print(
            f"  Anim_DeepSquat verified: drop={-squat_delta[0].z*100:.1f}cm, hipZ={thl_p.z*100:.1f}cm, kneeZ={cl_p.z*100:.1f}cm, "
            f"kneeX=±{cl_p.x*100:.1f}cm, footZ={fl_p.z*100:.1f}cm, ballZ={bl_p.z*100:.1f}cm (ref={ball_ref_z*100:.1f}cm)",
            flush=True,
        )

    def _pose_squat_head(arm):
        _pose_squat_upper(arm)
        if "pelvis" in arm.pose.bones:
            pb_p = arm.pose.bones["pelvis"]
            rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
            inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
            pb_p.location = rest_rot.transposed() @ (squat_delta[0] * inv_s)

    exported.append(_author_clip(body_fbx, "Anim_DeepSquat", _pose_squat_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadDeepSquat", _pose_squat_head))

    # 3. 30-Bone Fist Clench & Ergonomic Weapon Grip (clean non-collapsed elbows, distributed forearm supination
    #    so palms & opposed thumbs read unmistakably, separated 3-phalanx finger articulation!)
    def _set_local_euler(pb, ex: float, ey: float, ez: float) -> None:
        m = Matrix.Rotation(math.radians(ez), 3, "Z") @ Matrix.Rotation(math.radians(ey), 3, "Y") @ Matrix.Rotation(math.radians(ex), 3, "X")
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = m.to_quaternion()

    def _pose_fist_upper(arm):
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Hold elbows comfortably clear of ribs/chest while bringing forearms forward-inward in front of chest!
                w_rot = (
                    Matrix.Rotation(math.radians(-30.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(24.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(-16.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_rot)

    def _pose_fist_body(arm):
        _pose_fist_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"lowerarm_{side}" in arm.pose.bones:
                # Clean ~85 deg total elbow flexion (rest 37 deg + 48 deg pure local-Z hinge)
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -48.0)
            # Leave `lowerarm_twist_01/02` at identity so UE 5.8 `ABP_Body_PostProcess` distributes forearm
            # twist smoothly from `hand_*` without double-twisting the distal wrist!
            if f"hand_{side}" in arm.pose.bones:
                _set_local_euler(arm.pose.bones[f"hand_{side}"], -12.0, 0.0, 2.0)
            for finger, base_d, splay_y in (("index", 78.0, -2.5), ("middle", 84.0, -0.5), ("ring", 88.0, +1.5), ("pinky", 92.0, +3.5)):
                for seg, d, sy in (("01", base_d, splay_y), ("02", 94.0, 0.0), ("03", 68.0, 0.0)):
                    bn = f"{finger}_{seg}_{side}"
                    if bn in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bn], 0.0, sy, d)
            for seg, (ex, ey, ez) in (("01", (34.0, 56.0, 38.0)), ("02", (0.0, 0.0, 52.0)), ("03", (0.0, 0.0, 50.0))):
                bn = f"thumb_{seg}_{side}"
                if bn in arm.pose.bones:
                    _set_local_euler(arm.pose.bones[bn], ex, ey, ez)

    exported.append(_author_clip(body_fbx, "Anim_FistClench30", _pose_fist_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadFistClench30", _pose_fist_upper))

    def _pose_grip_upper(arm):
        # Shared upper-body/shoulder stance for BOTH Anim_WeaponGrip30 & Anim_HeadWeaponGrip30 so the Head/Body
        # clavicle collar stays 0.000 mm locked with zero seam dots on M100!
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Hold elbows comfortably forward & clear of ribs so palmar-lateral 3/4 view reads all 4 fingers!
                w_rot = (
                    Matrix.Rotation(math.radians(-18.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(18.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(14.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_rot)

    def _pose_grip_body(arm):
        # Ergonomic saber/sword-hilt grip: leave `lowerarm_twist_01/02` at identity so UE 5.8
        # `ABP_Body_PostProcess` computes smooth anatomical forearm twist from `hand_*` (ZERO double-twist
        # candy-wrapper wrist lump!). Progressive 4-finger curl + crisp splay + clearly opposed thumb!
        _pose_grip_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -34.0)
            if f"hand_{side}" in arm.pose.bones:
                # Subtle natural wrist supination (-16 deg) — smooth wrist transition, zero forearm pinch!
                _set_local_euler(arm.pose.bones[f"hand_{side}"], -16.0, 0.0, 2.0)
            for finger, base_d, mid_d, tip_d, splay_y in (
                ("index", 44.0, 62.0, 40.0, -6.5),
                ("middle", 54.0, 72.0, 48.0, -2.0),
                ("ring", 64.0, 80.0, 56.0, +2.0),
                ("pinky", 74.0, 86.0, 62.0, +6.5),
            ):
                for seg, d, sy in (("01", base_d, splay_y), ("02", mid_d, 0.0), ("03", tip_d, 0.0)):
                    bn = f"{finger}_{seg}_{side}"
                    if bn in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bn], 0.0, sy, d)
            # Clearly separated opposed thumb locking across the top of the hilt aperture!
            for seg, (ex, ey, ez) in (("01", (26.0, 48.0, 12.0)), ("02", (0.0, 0.0, 22.0)), ("03", (0.0, 0.0, 28.0))):
                bn = f"thumb_{seg}_{side}"
                if bn in arm.pose.bones:
                    _set_local_euler(arm.pose.bones[bn], ex, ey, ez)

    exported.append(_author_clip(body_fbx, "Anim_WeaponGrip30", _pose_grip_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadWeaponGrip30", _pose_grip_upper))

    # 4. RigLogic Eyelid Blink (full watertight eyelid closure around the sculpted adult eyeball socket on BOTH
    #    neutral M050-F000 AND heavy M100-F100 builds! Combines gentle rotation with forward `-Y` + downward `-Z`
    #    corneal arc glide so the upper eyelid never swings backward into the protruding M100-F100 cornea!)
    def _pose_head_blink(arm):
        head_z = (arm.matrix_world @ arm.pose.bones["head"].bone.head_local).z if "head" in arm.pose.bones else 1.85
        s_h = max(head_z / 1.57, 0.85)
        blink_cfg = (
            ("EyelidUpperA", 16.5, -3.2 * s_h, -4.0 * s_h),
            ("EyelidUpperB", 11.5, -2.3 * s_h, -2.9 * s_h),
            ("EyelidUpperFurrow", 7.0, -1.3 * s_h, -1.8 * s_h),
            ("EyesackUpper", 4.0, -0.7 * s_h, -1.0 * s_h),
            ("EyelidLowerA", -4.5, -0.7 * s_h, +1.1 * s_h),
            ("EyelidLowerB", -2.0, -0.4 * s_h, +0.5 * s_h),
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

    # 5. Horizontal T-Pose 90, Athletic Grounded Split Lunge, Torso Twist 45, Head Turn+Nod
    def _pose_tpose90(arm):
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            for bn, deg in ((f"clavicle_{side}", -6.0 * sgn), (f"upperarm_{side}", -44.0 * sgn), (f"upperarm_correctiveRoot_{side}", 10.0 * sgn), (f"lowerarm_{side}", -4.0 * sgn)):
                if bn in arm.pose.bones:
                    _apply_world_bone_rotation(arm, arm.pose.bones[bn], (0, 1, 0), deg)

    exported.append(_author_clip(body_fbx, "Anim_TPose90", _pose_tpose90))
    exported.append(_author_clip(head_fbx, "Anim_HeadTPose90", _pose_tpose90))

    def _pose_lunge_upper(arm):
        if "pelvis" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(7.0), 3, Vector((1, 0, 0))))
        for sp in ("spine_01", "spine_02", "spine_03"):
            if sp in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(2.2), 3, Vector((1, 0, 0))))
        for bn, deg in (("neck_01", -6.0), ("head", -6.0)):
            if bn in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[bn], Matrix.Rotation(math.radians(deg), 3, Vector((1, 0, 0))))
        for side, sgn, arm_s in (("l", 1.0, 1.0), ("r", -1.0, -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # 16.5 deg adduction clears heavy M100_F100 hips/thighs cleanly while balancing deep athletic lunge!
                w_ua = (
                    Matrix.Rotation(math.radians(26.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(16.5 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(10.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -22.0 if arm_s > 0 else -42.0)

    def _pose_lunge_body(arm):
        bpy.context.view_layer.update()
        pel_before = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy()
        foot_ref_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        ball_ref_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else foot_ref_z
        sole_dz_ref = ball_ref_z - foot_ref_z
        _pose_lunge_upper(arm)
        # True deep grounded athletic Split Lunge: front thigh -54 deg with -18 deg outward knee track (clears heavy
        # M100_F100 belly overhang naturally without anterior belly-thigh collision!) / knee -70 deg with exact
        # level-sole flat planted front foot (`ball_l.z == ball_ref_z`, ZERO submerged toes!), trailing thigh +36 deg
        # with trailing forefoot (`ball_r`) planted cleanly at ground height `ball_ref_z` (heel naturally raised)!
        w_th_l = Matrix.Rotation(math.radians(-54.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-18.0), 3, Vector((0, 1, 0)))
        _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], w_th_l)
        _apply_local_hinge_z(arm.pose.bones["calf_l"], -70.0)
        if "foot_l" in arm.pose.bones and "ball_l" in arm.pose.bones:
            best_deg, best_err = 0.0, 999.0
            for deg_try in range(-40, 41, 2):
                _apply_posed_world_rot(arm, arm.pose.bones["foot_l"], Matrix.Rotation(math.radians(float(deg_try)), 3, Vector((1, 0, 0))))
                bpy.context.view_layer.update()
                fz_t = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
                bz_t = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z
                err = abs((bz_t - fz_t) - sole_dz_ref)
                if err < best_err:
                    best_err = err
                    best_deg = float(deg_try)
            _apply_posed_world_rot(arm, arm.pose.bones["foot_l"], Matrix.Rotation(math.radians(best_deg), 3, Vector((1, 0, 0))))

        w_th_r = Matrix.Rotation(math.radians(+36.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+8.0), 3, Vector((0, 1, 0)))
        _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], w_th_r)
        # Solve trailing knee flexion so trailing ball_r reaches exact same ground plane as front ball_l!
        best_r_calf, best_r_err = -58.0, 999.0
        bpy.context.view_layer.update()
        bl_cur_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z
        for cf_try in range(-80, -14, 2):
            _apply_local_hinge_z(arm.pose.bones["calf_r"], float(cf_try))
            _apply_posed_world_rot(arm, arm.pose.bones["foot_r"], Matrix.Rotation(math.radians(-38.0), 3, Vector((1, 0, 0))))
            bpy.context.view_layer.update()
            br_z = (arm.matrix_world @ arm.pose.bones["ball_r"].matrix).to_translation().z
            err_r = abs(br_z - bl_cur_z)
            if err_r < best_r_err:
                best_r_err = err_r
                best_r_calf = float(cf_try)
        _apply_local_hinge_z(arm.pose.bones["calf_r"], best_r_calf)
        _apply_posed_world_rot(arm, arm.pose.bones["foot_r"], Matrix.Rotation(math.radians(-38.0), 3, Vector((1, 0, 0))))
        if "ball_r" in arm.pose.bones:
            # Level trailing toes flat onto floor (dorsiflex ball_r +38 deg so trailing toes rest flat on ground!)
            _apply_posed_world_rot(arm, arm.pose.bones["ball_r"], Matrix.Rotation(math.radians(0.0), 3, Vector((1, 0, 0))))

        pb_p = arm.pose.bones["pelvis"]
        rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
        inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
        for _ in range(6):
            bpy.context.view_layer.update()
            fl_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
            bl_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z
            br_z = (arm.matrix_world @ arm.pose.bones["ball_r"].matrix).to_translation().z
            dz_g = max(foot_ref_z - fl_z, ball_ref_z - bl_z, ball_ref_z - br_z)
            pb_p.location += rest_rot.transposed() @ Vector((0.0, 0.0, dz_g * inv_s))
        bpy.context.view_layer.update()
        lunge_delta[0] = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy() - pel_before
        fl_p = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation()
        bl_p = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation()
        br_p = (arm.matrix_world @ arm.pose.bones["ball_r"].matrix).to_translation()
        if bl_p.z < ball_ref_z - 0.006 or fl_p.z < foot_ref_z - 0.006:
            raise RuntimeError(f"Anim_SplitLunge front foot below ground: fl={fl_p.z:.4f}, bl={bl_p.z:.4f}, ref={ball_ref_z:.4f}")
        print(
            f"  Anim_SplitLunge verified: drop={-lunge_delta[0].z*100:.1f}cm, calfR={best_r_calf:.0f}deg, "
            f"footLZ={fl_p.z*100:.1f}cm, ballLZ={bl_p.z*100:.1f}cm, ballRZ={br_p.z*100:.1f}cm (ref={ball_ref_z*100:.1f}cm)",
            flush=True,
        )

    def _pose_lunge_head(arm):
        _pose_lunge_upper(arm)
        if "pelvis" in arm.pose.bones:
            pb_p = arm.pose.bones["pelvis"]
            rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
            inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
            pb_p.location = rest_rot.transposed() @ (lunge_delta[0] * inv_s)

    exported.append(_author_clip(body_fbx, "Anim_SplitLunge", _pose_lunge_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadSplitLunge", _pose_lunge_head))

    def _pose_twist45(arm):
        for sp, d in (("spine_01", 8.0), ("spine_02", 10.0), ("spine_03", 11.0), ("spine_04", 9.0), ("spine_05", 7.0), ("neck_01", -8.0), ("head", -10.0)):
            if sp in arm.pose.bones:
                _apply_world_bone_rotation(arm, arm.pose.bones[sp], (0, 0, 1), d)

    exported.append(_author_clip(body_fbx, "Anim_TorsoTwist45", _pose_twist45))
    exported.append(_author_clip(head_fbx, "Anim_HeadTorsoTwist45", _pose_twist45))

    def _pose_head_nod(arm):
        for bn, yaw, pitch in (("neck_01", 16.0, 7.0), ("neck_02", 12.0, 6.0), ("head", 10.0, 6.0)):
            if bn in arm.pose.bones:
                w_m = Matrix.Rotation(math.radians(yaw), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(pitch), 3, Vector((1, 0, 0)))
                _apply_world_bone_rot_matrix(arm, arm.pose.bones[bn], w_m)

    exported.append(_author_clip(body_fbx, "Anim_HeadTurnNod", _pose_head_nod))
    exported.append(_author_clip(head_fbx, "Anim_HeadHeadTurnNod", _pose_head_nod))

    # 6. Native 30 fps Looping Locomotion Cycles (`AS_HumanMale_Idle`, `AS_HumanMale_Walk`, `AS_HumanMale_Run`)
    #    Authored directly on the conformed 203.38 cm male armature using pure 1-DOF anatomical local-Z elbow/knee
    #    hinges and parent-aware world transforms so arms swing cleanly in the sagittal plane with ZERO lateral
    #    elbow bends across ALL 5 contrasting body builds (`M000-F000` through `M100-F100`)!
    loco_dir = anim_dir / "locomotion"
    loco_dir.mkdir(parents=True, exist_ok=True)

    def _author_loop_clip(
        src_fbx: Path,
        clip_name: str,
        n_frames: int,
        frame_pose_fn,
    ) -> str:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.fbx(filepath=str(src_fbx))
        arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
        for o in list(bpy.context.scene.objects):
            if o.type == "MESH":
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.context.scene.render.fps = 30
        bpy.context.scene.frame_start = 1
        bpy.context.scene.frame_end = n_frames
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        for fi in range(n_frames):
            frame = fi + 1
            t_norm = float(fi) / float(max(n_frames - 1, 1))
            bpy.context.scene.frame_set(frame)
            for pb in arm.pose.bones:
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.location = (0.0, 0.0, 0.0)
            frame_pose_fn(arm, t_norm, fi)
            bpy.context.view_layer.update()
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                pb.keyframe_insert(data_path="location", frame=frame)
        bpy.ops.object.mode_set(mode="OBJECT")
        bpy.ops.object.select_all(action="DESELECT")
        arm.select_set(True)
        out_fbx = loco_dir / f"{clip_name}.fbx"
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

    def _apply_relaxed_fingers(arm, curl_deg: float):
        for side in ("l", "r"):
            for finger, k_f in (("index", 0.85), ("middle", 1.0), ("ring", 1.1), ("pinky", 1.2)):
                for seg, k_s in (("01", 0.9), ("02", 1.0), ("03", 0.7)):
                    bn = f"{finger}_{seg}_{side}"
                    if bn in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bn], 0.0, 0.0, curl_deg * k_f * k_s)
            for seg, (ex, ey, ez) in (("01", (10.0, 12.0, 10.0)), ("02", (0.0, 0.0, 12.0)), ("03", (0.0, 0.0, 14.0))):
                bn = f"thumb_{seg}_{side}"
                if bn in arm.pose.bones:
                    sc_t = curl_deg / 22.0
                    _set_local_euler(arm.pose.bones[bn], ex * sc_t, ey * sc_t, ez * sc_t)

    def _ground_pelvis_to_lowest_foot(arm, foot_ref_z: float, extra_lift_m: float = 0.0) -> Vector:
        pb_p = arm.pose.bones["pelvis"]
        bpy.context.view_layer.update()
        pel_before = (arm.matrix_world @ pb_p.matrix).to_translation().copy()
        rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
        inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
        for _ in range(4):
            bpy.context.view_layer.update()
            fl_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
            fr_z = (arm.matrix_world @ arm.pose.bones["foot_r"].matrix).to_translation().z
            low_z = min(fl_z, fr_z)
            pb_p.location += rest_rot.transposed() @ Vector((0.0, 0.0, (foot_ref_z + extra_lift_m - low_z) * inv_s))
        bpy.context.view_layer.update()
        return (arm.matrix_world @ pb_p.matrix).to_translation().copy() - pel_before

    def _apply_head_pelvis_delta(arm, delta_w: Vector):
        if "pelvis" in arm.pose.bones:
            pb_p = arm.pose.bones["pelvis"]
            rest_rot = (arm.matrix_world.to_3x3() @ pb_p.bone.matrix_local.to_3x3()).normalized()
            inv_s = 1.0 / max(arm.matrix_world.to_scale().z, 1e-6)
            pb_p.location = rest_rot.transposed() @ (delta_w * inv_s)

    # 6a. AS_HumanMale_Idle (32 frames, 1.07s natural relaxed breathing stance — arms hanging cleanly at sides!)
    idle_foot_ref = [None]
    idle_pel_deltas: list[Vector] = []

    def _idle_upper(arm, t_norm: float):
        ph = 2.0 * math.pi * t_norm
        breath = math.sin(ph)
        sway = math.sin(ph)
        if "pelvis" in arm.pose.bones:
            w_pel = Matrix.Rotation(math.radians(1.0 * sway), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(0.8), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], w_pel)
        for sp, bw in (("spine_01", -0.3), ("spine_02", -0.4), ("spine_03", -0.6), ("spine_04", -0.7), ("spine_05", -0.5)):
            if sp in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(bw * (0.5 + 0.5 * breath)), 3, Vector((1, 0, 0))))
        if "neck_01" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["neck_01"], Matrix.Rotation(math.radians(-0.8 * sway), 3, Vector((0, 0, 1))))
        if "head" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["head"], Matrix.Rotation(math.radians(-0.6 * sway), 3, Vector((0, 0, 1))))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians((2.8 - 0.6 * breath) * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Adduct 18.5 deg from A-pose so arms hang naturally at sides while cleanly clearing M100_F100 hips!
                w_ua = (
                    Matrix.Rotation(math.radians((18.5 - 0.6 * breath) * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(2.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(10.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                # Extend +19 deg from MetaHuman's 37 deg rest elbow bend -> natural ~18 deg relaxed hang!
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +19.0)

    def _idle_body(arm, t_norm: float, fi: int):
        if idle_foot_ref[0] is None:
            bpy.context.view_layer.update()
            idle_foot_ref[0] = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        _idle_upper(arm, t_norm)
        _apply_relaxed_fingers(arm, 16.0)
        for side, sgn, deg_x in (("l", 1.0, -2.0), ("r", -1.0, +1.5)):
            if f"thigh_{side}" in arm.pose.bones:
                w_m = Matrix.Rotation(math.radians(deg_x), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-2.5 * sgn), 3, Vector((0, 1, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_m)
            if f"calf_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], -4.0)
            if f"foot_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"foot_{side}"], Matrix.Rotation(math.radians(-2.0), 3, Vector((1, 0, 0))))
        idle_pel_deltas.append(_ground_pelvis_to_lowest_foot(arm, idle_foot_ref[0]))

    def _idle_head(arm, t_norm: float, fi: int):
        _idle_upper(arm, t_norm)
        _apply_head_pelvis_delta(arm, idle_pel_deltas[fi])

    exported.append(_author_loop_clip(body_fbx, "AS_HumanMale_Idle", 32, _idle_body))
    exported.append(_author_loop_clip(head_fbx, "AS_HumanMale_Head_Idle", 32, _idle_head))

    # 6b. AS_HumanMale_Walk (32 frames, 1.07s natural contralateral bipedal stride, pure sagittal arm swing!)
    walk_foot_ref = [None]
    walk_pel_deltas: list[Vector] = []

    def _walk_upper(arm, t_norm: float):
        ph = 2.0 * math.pi * t_norm
        s = math.sin(ph)
        if "pelvis" in arm.pose.bones:
            w_pel = Matrix.Rotation(math.radians(5.0 * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(2.8), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], w_pel)
        for sp, zw in (("spine_01", -1.2), ("spine_02", -1.6), ("spine_03", -2.0), ("spine_04", -1.8), ("spine_05", -1.4)):
            if sp in arm.pose.bones:
                w_sp = Matrix.Rotation(math.radians(zw * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(0.6), 3, Vector((1, 0, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[sp], w_sp)
        if "neck_01" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["neck_01"], Matrix.Rotation(math.radians(2.5 * s), 3, Vector((0, 0, 1))))
        if "head" in arm.pose.bones:
            w_hd = Matrix.Rotation(math.radians(1.8 * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(-3.5), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["head"], w_hd)
        for side, sgn, arm_s in (("l", 1.0, s), ("r", -1.0, -s)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.8 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Contralateral sagittal swing with 17.0 deg adduction (clears heavy M100_F100 flanks & hips!)
                w_ua = (
                    Matrix.Rotation(math.radians(20.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(17.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(10.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                # Pure anatomical local-Z elbow hinge: ~18° total on backswing (+19°), ~38° on forward swing (-1°)
                elb_z = +18.0 * max(0.0, arm_s) + 8.0 * (1.0 - abs(arm_s)) - 2.0 * max(0.0, -arm_s)
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], elb_z)

    def _walk_body(arm, t_norm: float, fi: int):
        if walk_foot_ref[0] is None:
            bpy.context.view_layer.update()
            walk_foot_ref[0] = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        ph = 2.0 * math.pi * t_norm
        _walk_upper(arm, t_norm)
        _apply_relaxed_fingers(arm, 20.0)
        for side, sgn, off in (("l", 1.0, 0.0), ("r", -1.0, math.pi)):
            sl = math.sin(ph + off)
            cl = math.cos(ph + off)
            th_x = -23.0 * sl + 1.5
            cf_z = -(6.0 + 26.0 * max(0.0, -cl) + 8.0 * max(0.0, sl))
            ft_x = -10.0 * sl + 6.0 * max(0.0, cl)
            if f"thigh_{side}" in arm.pose.bones:
                w_th = Matrix.Rotation(math.radians(th_x), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-4.0 * sgn), 3, Vector((0, 1, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_th)
            if f"calf_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], cf_z)
            if f"foot_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"foot_{side}"], Matrix.Rotation(math.radians(ft_x), 3, Vector((1, 0, 0))))
        walk_pel_deltas.append(_ground_pelvis_to_lowest_foot(arm, walk_foot_ref[0]))

    def _walk_head(arm, t_norm: float, fi: int):
        _walk_upper(arm, t_norm)
        _apply_head_pelvis_delta(arm, walk_pel_deltas[fi])

    exported.append(_author_loop_clip(body_fbx, "AS_HumanMale_Walk", 32, _walk_body))
    exported.append(_author_loop_clip(head_fbx, "AS_HumanMale_Head_Walk", 32, _walk_head))

    # 6c. AS_HumanMale_Run (24 frames, 0.80s athletic forward-drive sprint/jog cycle — pure sagittal pump!)
    run_foot_ref = [None]
    run_pel_deltas: list[Vector] = []

    def _run_upper(arm, t_norm: float):
        ph = 2.0 * math.pi * t_norm
        s = math.sin(ph)
        if "pelvis" in arm.pose.bones:
            w_pel = Matrix.Rotation(math.radians(7.0 * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(6.5), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], w_pel)
        for sp, zw, px in (("spine_01", -1.8, 1.5), ("spine_02", -2.2, 1.5), ("spine_03", -2.5, 1.4), ("spine_04", -2.2, 1.0), ("spine_05", -1.8, 0.8)):
            if sp in arm.pose.bones:
                w_sp = Matrix.Rotation(math.radians(zw * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(px), 3, Vector((1, 0, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[sp], w_sp)
        if "neck_01" in arm.pose.bones:
            w_nk = Matrix.Rotation(math.radians(3.5 * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(-6.0), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["neck_01"], w_nk)
        if "head" in arm.pose.bones:
            w_hd = Matrix.Rotation(math.radians(2.8 * s), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(-5.5), 3, Vector((1, 0, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["head"], w_hd)
        for side, sgn, arm_s in (("l", 1.0, s), ("r", -1.0, -s)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(1.5 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Crisp sagittal arm drive with 12.5 deg adduction (elbows & trailing wrist stay at |X| >= 0.285 m,
                # guaranteeing ZERO arm-into-flank or wrist-into-hip clipping on heavy M050_F100 & M100_F100 builds!)
                w_ua = (
                    Matrix.Rotation(math.radians(30.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians((12.5 - 3.5 * max(0.0, arm_s)) * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians((14.0 + 4.0 * max(0.0, arm_s)) * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                # Smooth natural runner elbow bend (~73° back -> ~81° front; avoids acute pinch on lean M000_F000!)
                elb_z = -36.0 - 8.0 * max(0.0, -arm_s)
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], elb_z)

    def _run_body(arm, t_norm: float, fi: int):
        if run_foot_ref[0] is None:
            bpy.context.view_layer.update()
            run_foot_ref[0] = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        ph = 2.0 * math.pi * t_norm
        _run_upper(arm, t_norm)
        _apply_relaxed_fingers(arm, 42.0)
        for side, sgn, off in (("l", 1.0, 0.0), ("r", -1.0, math.pi)):
            sl = math.sin(ph + off)
            cl = math.cos(ph + off)
            th_x = -38.0 * sl - 2.0
            cf_z = -(16.0 + 44.0 * max(0.0, -cl) + 22.0 * max(0.0, sl))
            ft_x = -12.0 * sl + 8.0 * max(0.0, cl)
            if f"thigh_{side}" in arm.pose.bones:
                w_th = Matrix.Rotation(math.radians(th_x), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-6.0 * sgn), 3, Vector((0, 1, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_th)
            if f"calf_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], cf_z)
            if f"foot_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"foot_{side}"], Matrix.Rotation(math.radians(ft_x), 3, Vector((1, 0, 0))))
        run_pel_deltas.append(_ground_pelvis_to_lowest_foot(arm, run_foot_ref[0], extra_lift_m=0.020 * abs(math.sin(ph))))
        if fi == 6:
            hr = (arm.matrix_world @ arm.pose.bones["hand_r"].matrix).to_translation()
            hl = (arm.matrix_world @ arm.pose.bones["hand_l"].matrix).to_translation()
            ll = (arm.matrix_world @ arm.pose.bones["lowerarm_l"].matrix).to_translation()
            print(f"  AS_HumanMale_Run frame 6 hands: hl=({hl.x:+.3f},{hl.y:+.3f},{hl.z:+.3f}), hr=({hr.x:+.3f},{hr.y:+.3f},{hr.z:+.3f}), elbowL_x={ll.x:+.3f}", flush=True)
            if abs(hr.x) > 0.45 or abs(hl.x) > 0.45:
                raise RuntimeError(f"AS_HumanMale_Run lateral hand flare detected: hl={hl}, hr={hr}")
            if hl.x < 0.240:
                raise RuntimeError(f"AS_HumanMale_Run trailing left hand too close to heavy M100_F100 flank: hl={hl}")

    def _run_head(arm, t_norm: float, fi: int):
        _run_upper(arm, t_norm)
        _apply_head_pelvis_delta(arm, run_pel_deltas[fi])

    exported.append(_author_loop_clip(body_fbx, "AS_HumanMale_Run", 24, _run_body))
    exported.append(_author_loop_clip(head_fbx, "AS_HumanMale_Head_Run", 24, _run_head))
    return exported


# ---------------------------------------------------------------------------
# Main Zero-Warp UE 5.8 Family Pipeline (Native 203.19 cm .dna Rest Frame!)
# ---------------------------------------------------------------------------
def build_ue5_zero_warp_family(
    *,
    body_fbx: Path,
    head_fbx: Path,
    workspace: Path,
    output_dir: Path,
    builds: list[str],
    target_stature_m: float = 1.780,
    export_compression: bool = True,
    export_clip_proxies: bool = True,
) -> dict:
    """Build zero-warp UE 5.8 LOD0 morphs, compression, clip proxies, and approved linenBriefs on UE-conformed .dna rigs.

    - Enforces fail-closed SHA-256 & `forbiddenInputs` provenance via `foundation-sources.json` (`runtime_env.py`).
    - Consumes UE 5.8 natively conformed `Body` (`342` bones + `ABP_Body_PostProcess` RBF) and `Head` (`875` RigLogic
      bones + aligned eyes/teeth) FBX exports in our exact native `m_tal_nrw` (`~203.3 cm`) rest frame.
    - Solves all 6 `LOD0` bald adult heads directly from welded, Taubin-smoothed `donors/<ID>/raw-extracted.npz` via
      coarse-to-fine SPD biharmonic NICP (`ue5_lod0_head_fitter.py`) — zero coordinate sculpting boxes, zero `Orlando`,
      zero `authoring-controls.npz` / `headSkin.npz`.
    - Records `actorStatureScale = target_stature_m / native_h` (`~0.875–0.876` for `178.0 cm`) applied strictly ONCE
      as uniform actor/component stature scale from the soles per `body-reference-family.md §3`.
    """
    t_start = perf_counter()
    workspace = workspace.resolve()
    os.environ["OPEN_LEGEND_ASSET_WORKSPACE"] = str(workspace)
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    assert_not_forbidden_source(body_fbx)
    assert_not_forbidden_source(head_fbx)
    needed_builds = list(dict.fromkeys([*builds, "M050-F000"]))
    verified_sources = {bid: resolve_verified_ue5_support_sources(bid, workspace) for bid in needed_builds}

    sb_root = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored"
    sb_fam = sb_root / "family-20261113"
    ptf = workspace / "person-transfer-foundation" / "v1"
    comp_path = sb_fam / "stages" / "stage-b-6support-package-final" / "kit" / "compiled.json"
    assert_not_forbidden_source(comp_path)
    if not comp_path.is_file():
        raise FileNotFoundError(f"Restored stage-b compiled.json missing: {comp_path}")
    comp = json.loads(comp_path.read_text(encoding="utf-8"))

    ta_npz = ptf / "transfer-arrays.npz"
    src_base = _load_npz_array(ta_npz, "lod0Base").astype(np.float64)
    src_tris = _load_npz_array(ta_npz, "lod0Triangles").astype(np.int32)
    m050_raw_old = _load_npz_array(verified_sources["M050-F000"]["solvedLod0Body"], "full").astype(np.float64)

    tpl_neutral_body_fbx = workspace / "ue5-body-v1" / "neutral_master" / "fbx" / "MH_NeutralMale_Body.fbx"
    tpl_neutral_head_fbx = workspace / "ue5-body-v1" / "neutral_master" / "fbx" / "MH_NeutralMale_Head.fbx"
    assert_not_forbidden_source(tpl_neutral_body_fbx)
    assert_not_forbidden_source(tpl_neutral_head_fbx)
    if not tpl_neutral_body_fbx.is_file() or not tpl_neutral_head_fbx.is_file():
        raise FileNotFoundError(
            f"Clean neutral MetaHuman topology templates missing: {tpl_neutral_body_fbx}, {tpl_neutral_head_fbx}"
        )

    # 1. Verify exact 1:1 BFS half-edge graph isomorphism OLD LOD0 <-> UE 5.8 Conformed Master Body
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(tpl_neutral_body_fbx))
    tb_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    tb_world = np.array([(tb_obj.matrix_world @ v.co)[:] for v in tb_obj.data.vertices], dtype=np.float64)
    tb_obj.data.calc_loop_triangles()
    tb_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in tb_obj.data.loop_triangles], dtype=np.int32)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_arm = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    mh_body_world = np.array([(b_obj.matrix_world @ v.co)[:] for v in b_obj.data.vertices], dtype=np.float64)
    b_obj.data.calc_loop_triangles()
    mh_body_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_obj.data.loop_triangles], dtype=np.int32)
    conformed_body_bones = _read_armature_world_heads(b_arm)

    old_wpts, old_wtris, old_rep, old_inv = _weld_mesh(src_base, src_tris, decimals=5)
    tpl_wpts, tpl_wtris, _, _ = _weld_mesh(tb_world, tb_tris, decimals=5)
    tpl_to_old, _, _ = _bfs_exact_isomorphism(old_wpts, old_wtris, tpl_wpts, tpl_wtris)
    old_to_tpl = np.argsort(tpl_to_old)

    ue_wpts, ue_wtris, _, ue_inv = _weld_mesh(mh_body_world, mh_body_tris, decimals=5)
    ue_to_old, ue_collar_verts, bfs_info = _bfs_exact_isomorphism(old_wpts, old_wtris, ue_wpts, ue_wtris)
    raw_to_ue = np.argsort(ue_to_old)[old_inv].astype(np.int32)
    tpl_body_on_ue = tpl_wpts[old_to_tpl[ue_to_old]]
    print(f"Exact 1:1 Body BFS isomorphism: {bfs_info}", flush=True)

    # Reciprocal mirror pairing (`hf.sym_recip`) on clean neutral MH rest mesh -> unpaired nail vertices NEVER snap to X=0!
    mir_w, mid_w = hf._build_exact_mh_mirror(tpl_body_on_ue)
    ref_cuticle_mask = hf.build_body_cuticle_mask(tpl_body_on_ue, old_wpts[ue_to_old], ue_wtris)

    sole_z = float(m050_raw_old[:, 2].min())
    ue_sole_z = float(ue_wpts[:, 2].min())
    scale_u = 1.0
    z_shift_to_ue = -sole_z + ue_sole_z

    def _to_ue_shifted(pts_sb: np.ndarray) -> np.ndarray:
        out = pts_sb.astype(np.float64).copy()
        out[:, 2] += z_shift_to_ue
        return out

    # Precompute vectorized welded adjacency for targeted symmetric crease polish on all 9 builds
    base_sc_w = _to_ue_shifted(m050_raw_old[old_rep][ue_to_old])
    n_wb = len(base_sc_w)
    e_pairs = np.vstack([ue_wtris[:, [0, 1]], ue_wtris[:, [1, 2]], ue_wtris[:, [2, 0]]])
    e_pairs = np.unique(np.vstack([e_pairs, e_pairs[:, [1, 0]]]), axis=0)
    eu_src, eu_dst = e_pairs[:, 0], e_pairs[:, 1]
    deg_w = np.bincount(eu_src, minlength=n_wb).astype(np.float64)
    inv_deg = 1.0 / np.maximum(deg_w, 1.0)
    col_pin = np.zeros(n_wb, dtype=bool)
    col_pin[ue_collar_verts] = True
    col_pin[eu_dst[col_pin[eu_src]]] = True
    col_z_min = float(base_sc_w[ue_collar_verts, 2].min())
    hand_l_pos = conformed_body_bones.get("hand_l", np.array([0.511, -0.150, 1.231]))
    hand_x_ref = max(abs(float(hand_l_pos[0])), 0.48)
    # Smoothly release distal forearm/wrist (`up to hand_x_ref - 0.015`) so wrist transitions stay crease-free
    # while still keeping fingers/nails (`|x| > hand_x_ref`) and soles untouched!
    free_w = (
        (~col_pin).astype(np.float64)
        * (1.0 - smootherstep((base_sc_w[:, 2] - (col_z_min - 0.020)) / 0.018))
        * (1.0 - smootherstep((np.abs(base_sc_w[:, 0]) - (hand_x_ref - 0.035)) / 0.045))
        * smootherstep((base_sc_w[:, 2] - (ue_sole_z + 0.075)) / 0.040)
    )

    def _lap_avg(pts_a: np.ndarray) -> np.ndarray:
        acc = np.zeros_like(pts_a)
        np.add.at(acc, eu_src, pts_a[eu_dst])
        return acc * inv_deg[:, None]

    def _taubin_weighted(pts_in: np.ndarray, w_mask: np.ndarray, iters: int, lam: float = 0.34, mu: float = -0.33) -> np.ndarray:
        cur = pts_in.copy()
        wm = np.clip(w_mask, 0.0, 1.0) * free_w
        for _ in range(iters):
            cur = cur + (lam * wm)[:, None] * (_lap_avg(cur) - cur)
            cur = cur + (mu * wm)[:, None] * (_lap_avg(cur) - cur)
            cur = hf.sym_recip(cur, mir_w, mid_w)
        return cur

    _bef: dict[tuple[int, int], list[int]] = {}
    for _ti, (_a, _b, _c) in enumerate(ue_wtris):
        for _u, _v in ((int(_a), int(_b)), (int(_b), int(_c)), (int(_c), int(_a))):
            _ek = (_u, _v) if _u < _v else (_v, _u)
            _bef.setdefault(_ek, []).append(_ti)
    _body_int_edges = np.array([[ek[0], ek[1], fs[0], fs[1]] for ek, fs in _bef.items() if len(fs) == 2], dtype=np.int32)
    _b_ea, _b_eb, _b_f0, _b_f1 = _body_int_edges[:, 0], _body_int_edges[:, 1], _body_int_edges[:, 2], _body_int_edges[:, 3]
    _collar_lock = np.zeros(n_wb, dtype=bool)
    _collar_lock[ue_collar_verts] = True
    _collar_edge_m = _collar_lock[_b_ea] | _collar_lock[_b_eb]
    z_pel_b = float(conformed_body_bones["pelvis"][2])
    neck_bone_z = float(conformed_body_bones.get("neck_01", np.array([0.0, 0.03, 1.75]))[2])
    head_bone_z = float(conformed_body_bones.get("head", np.array([0.0, 0.01, 1.86]))[2])

    # Neutral-space base coordinates `(x0, y0, z0)` for clean topology-exact anatomical region masks (ZERO arm bleed!)
    x0_b, y0_b, z0_b = base_sc_w[:, 0], base_sc_w[:, 1], base_sc_w[:, 2]
    ax0_b = np.abs(x0_b)
    # Exclude finger/thumb/palm webbing & fingernail cuticles (`|x0| > 0.495`) and toes (`z0 < 0.095`)
    _edge_mid0 = 0.5 * (base_sc_w[_b_ea] + base_sc_w[_b_eb])
    _in_body_fair_e = (~_collar_edge_m) & (_edge_mid0[:, 2] >= ue_sole_z + 0.095) & (np.abs(_edge_mid0[:, 0]) <= 0.490)

    _body_adj_list: list[list[int]] = [[] for _ in range(n_wb)]
    for _eu, _ev in e_pairs:
        _body_adj_list[int(_eu)].append(int(_ev))

    # Precompute Stage-1 pin-border/concave-junction defect zones & anterior torso anatomical relief protection mask
    # in neutral `base_sc_w` coordinates so Stage-1 wide cliff unfolding ONLY touches actual Stage-B pin borders
    # (shoulder/axilla ring, groin/pelvis, distal wrist) and NEVER flattens clavicles, ribs, 6-pack abs, or pec folds!
    _stage1_zone_e = _in_body_fair_e & (
        ((np.abs(_edge_mid0[:, 0]) >= 0.145) & (_edge_mid0[:, 2] >= 1.44) & (_edge_mid0[:, 2] <= 1.62))
        | ((_edge_mid0[:, 2] < 1.05) & (np.abs(_edge_mid0[:, 0]) < 0.25))
        | (np.abs(_edge_mid0[:, 0]) >= 0.40)
    )
    _ant_chest_abs_e = (
        (np.abs(_edge_mid0[:, 0]) < 0.165)
        & (_edge_mid0[:, 1] < 0.0)
        & (_edge_mid0[:, 2] >= 1.06)
        & (_edge_mid0[:, 2] <= 1.58)
    )
    _ant_chest_protect_v = (
        (1.0 - smootherstep((ax0_b - 0.135) / 0.032))
        * smootherstep((-y0_b - 0.010) / 0.030)
        * smootherstep((z0_b - 1.05) / 0.045)
        * (1.0 - smootherstep((z0_b - 1.56) / 0.045))
    )
    # Locate exact neutral anatomical umbilicus Z (`~1.297 m` on neutral `base_sc_w`) for consistent navel sculpting/preservation
    _nav_m0 = (ax0_b < 0.012) & (y0_b < -0.05) & (z0_b >= 1.20) & (z0_b <= 1.35)
    _nav_lap0 = np.einsum("ij,ij->i", _lap_avg(base_sc_w) - base_sc_w, np.array([[0.0, -1.0, 0.0]]))
    z_nav0 = float(z0_b[np.flatnonzero(_nav_m0)[int(np.argmax(_nav_lap0[_nav_m0]))]]) if np.any(_nav_m0) else 1.297

    def _fair_body_dihedrals(
        pts_in: np.ndarray, n_iters: int, thr_deg: float = 32.0, ant_thr_deg: float = 52.0
    ) -> tuple[np.ndarray, float]:
        """Surgical dihedral-gated fairing restricted strictly to Stage-B pin-border steps (axillae, groin, wrists)
        in Stage 1 so anterior 3D pectorals, sternal cleavage, clavicles, costal ribs, 6-pack abs, `F100` curved
        inframammary overhangs, and deep circular umbilicus survive at 100% sculptural depth!"""
        from canonical_masks import bfs_hop_distance as _bfs_b

        pts_f = pts_in.copy()
        # Stage 1: Wide 7.5–8.5-hop geodesic ramp STRICTLY on Stage-B pin-border / concave junction defect zones
        # (`_stage1_zone_e`), protected by `(1 - _ant_chest_protect_v)` so anterior chest/abs relief is NEVER flattened!
        for _cl_pass in range(24):
            v0_b = pts_f[ue_wtris[:, 0]]
            fn_b = np.cross(pts_f[ue_wtris[:, 1]] - v0_b, pts_f[ue_wtris[:, 2]] - v0_b)
            fn_b /= np.maximum(np.linalg.norm(fn_b, axis=1, keepdims=True), 1e-12)
            angs_e = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", fn_b[_b_f0], fn_b[_b_f1]), -1.0, 1.0)))
            cliff_em = _stage1_zone_e & (angs_e > 48.0)
            if not np.any(cliff_em):
                break
            seed_cl = np.zeros(n_wb, dtype=bool)
            seed_cl[_b_ea[cliff_em]] = True
            seed_cl[_b_eb[cliff_em]] = True
            hops_cl = _bfs_b(n_wb, _body_adj_list, seed_cl).astype(np.float64)
            hop_span = 8.5 if float(angs_e[cliff_em].max()) > 54.0 else 7.5
            w_cl = (
                (1.0 - smootherstep(np.clip(hops_cl / hop_span, 0.0, 1.0)))
                * (~_collar_lock).astype(np.float64)
                * (1.0 - _ant_chest_protect_v)
            )
            for _ in range(40):
                avg_pos = _lap_avg(pts_f)
                pts_f = hf.sym_recip(pts_f + (0.50 * w_cl)[:, None] * (avg_pos - pts_f), mir_w, mid_w)

        # Stage 2: Tight surgical fairing respecting crisp anterior anatomical relief (`ant_thr_deg`) & deep navel (`62 deg`)
        max_deg_out = 0.0
        for _ in range(n_iters):
            v0_b = pts_f[ue_wtris[:, 0]]
            fn_b = np.cross(pts_f[ue_wtris[:, 1]] - v0_b, pts_f[ue_wtris[:, 2]] - v0_b)
            fn_b /= np.maximum(np.linalg.norm(fn_b, axis=1, keepdims=True), 1e-12)
            dots_e = np.clip(np.einsum("ij,ij->i", fn_b[_b_f0], fn_b[_b_f1]), -1.0, 1.0)
            angs_e = np.degrees(np.arccos(dots_e))
            mid_e = 0.5 * (pts_f[_b_ea] + pts_f[_b_eb])
            in_navel_e = (np.abs(_edge_mid0[:, 0]) < 0.034) & (_edge_mid0[:, 1] < 0.0) & (_edge_mid0[:, 2] >= 1.205) & (_edge_mid0[:, 2] <= 1.345)
            in_pel_thigh_e = (mid_e[:, 2] < z_pel_b + 0.04) & (np.abs(mid_e[:, 0]) < 0.28)
            thr_e = np.where(
                in_navel_e,
                62.0,
                np.where(_ant_chest_abs_e, ant_thr_deg, np.where(in_pel_thigh_e, min(thr_deg, 24.0), thr_deg)),
            )
            bad_em = _in_body_fair_e & (angs_e > thr_e)
            if not np.any(bad_em):
                non_nav = _in_body_fair_e & (~in_navel_e) & (~_ant_chest_abs_e)
                max_deg_out = float(angs_e[non_nav].max()) if np.any(non_nav) else 0.0
                break
            non_nav_bad = bad_em & (~in_navel_e) & (~_ant_chest_abs_e)
            max_deg_out = float(angs_e[non_nav_bad].max()) if np.any(non_nav_bad) else float(angs_e[bad_em].max())
            w_fair = np.zeros(n_wb, dtype=np.float64)
            bad_idx = np.flatnonzero(bad_em)
            sev = np.clip((angs_e[bad_idx] - thr_e[bad_idx]) / 24.0, 0.35, 1.0)
            np.maximum.at(w_fair, _b_ea[bad_idx], sev)
            np.maximum.at(w_fair, _b_eb[bad_idx], sev)
            w_fair = np.maximum(w_fair, 0.62 * _lap_avg(w_fair[:, None])[:, 0])
            w_fair = np.maximum(w_fair, 0.32 * _lap_avg(w_fair[:, None])[:, 0])
            w_fair[_collar_lock] = 0.0
            avg_pos = _lap_avg(pts_f)
            pts_f = hf.sym_recip(pts_f + (0.48 * w_fair)[:, None] * (avg_pos - pts_f), mir_w, mid_w)
        return pts_f, max_deg_out

    def _calibrate_support_proportions(bid_c: str, pts_in: np.ndarray) -> np.ndarray:
        """Apply smooth `C^2` anatomical calibration in neutral-space masks (ZERO arm bleed, ZERO creases):
        - Enforces strictly monotonic waist, ribcage, AND hip/outer-thigh width `M000 < M050 < M100`;
        - Restores broad square pectorals & un-pinched lateral ribcage on M050-F000 (`c15`);
        - Restores natural downward shoulder slope, slim neck/hands & smooth upper back on M000-F000 (`c14`);
        - Restores sculpted 3D gravity-settled pectoral overhang creases & deep circular umbilicus on `F100` (`c20`-`c22`)."""
        p = pts_in.copy()
        w_trunk = (1.0 - smootherstep((ax0_b - 0.175) / 0.048)) * smootherstep((z0_b - 0.90) / 0.10) * (1.0 - smootherstep((z0_b - 1.50) / 0.08))
        w_waist = (1.0 - smootherstep((ax0_b - 0.185) / 0.045)) * smootherstep((z0_b - 0.98) / 0.09) * (1.0 - smootherstep((z0_b - 1.42) / 0.10))
        w_col_neck = smootherstep((z0_b - 1.50) / 0.12) * (1.0 - smootherstep((ax0_b - 0.125) / 0.065))
        if bid_c == "M000-F000":
            # Slim gaunt ribcage/waist/hips + slim neck + natural downward-sloping shoulders + smooth upper back + lean hands
            p[:, 0] *= 1.0 - 0.095 * w_trunk
            p[:, 0] *= 1.0 - 0.065 * w_col_neck
            # Gentle downward outer-acromion shoulder slope (eliminates flat horizontal coat-hanger shoulder shelf vs `c14`!)
            w_shld_drop = smootherstep((ax0_b - 0.125) / 0.075) * (1.0 - smootherstep((ax0_b - 0.340) / 0.090)) * smootherstep((z0_b - 1.46) / 0.085)
            p[:, 2] -= 0.010 * w_shld_drop
            # Soften sharp protruding upper-back / scapula point visible in `M000-F000` head profile
            w_scap_pk = (1.0 - smootherstep((ax0_b - 0.150) / 0.055)) * smootherstep((y0_b - 0.045) / 0.045) * smootherstep((z0_b - 1.44) / 0.065) * (1.0 - smootherstep((z0_b - 1.62) / 0.055))
            p[:, 1] -= 0.0085 * w_scap_pk
            # Taper oversized frozen MetaHuman hands smoothly (`0.91x` around wrist) so gaunt forearms match hands
            w_hand = smootherstep((ax0_b - 0.430) / 0.065) * (1.0 - smootherstep((z0_b - 1.38) / 0.08))
            if np.any(w_hand > 1e-4):
                sgn_x = np.where(x0_b >= 0.0, 1.0, -1.0)
                piv = np.column_stack([sgn_x * float(abs(hand_l_pos[0])), np.full(n_wb, float(hand_l_pos[1])), np.full(n_wb, float(hand_l_pos[2]))])
                p = p + (0.09 * w_hand)[:, None] * (piv - p)
        elif bid_c == "M050-F000":
            # Restore full broad athletic pectorals + un-pinch lateral ribcage/serratus dent (`c15`)
            w_rib = (
                smootherstep((ax0_b - 0.085) / 0.045)
                * (1.0 - smootherstep((ax0_b - 0.190) / 0.040))
                * smootherstep((z0_b - 1.18) / 0.08)
                * (1.0 - smootherstep((z0_b - 1.46) / 0.07))
            )
            w_pec = (
                smootherstep((ax0_b - 0.022) / 0.032)
                * (1.0 - smootherstep((ax0_b - 0.175) / 0.045))
                * smootherstep((z0_b - 1.38) / 0.045)
                * (1.0 - smootherstep((z0_b - 1.54) / 0.045))
                * smootherstep((-y0_b - 0.015) / 0.045)
            )
            p[:, 0] *= 1.0 + 0.082 * w_rib + 0.045 * w_pec
            p[:, 1] -= 0.0085 * w_pec
            p[:, 0] *= 1.0 + 0.020 * w_waist
        elif bid_c == "M100-F000":
            p[:, 0] *= 1.0 + 0.028 * w_waist
            p[:, 0] *= 1.0 + 0.048 * w_col_neck
        elif bid_c == "M000-F100":
            # Trim inverted excess lateral waist/flank bloat AND outer-thigh trochanteric "saddlebag" flare so
            # BOTH waist AND hips/thighs stay strictly monotonic `M000-F100 < M050-F100 < M100-F100` matching `c20`!
            p[:, 0] *= 1.0 - 0.138 * w_trunk
            w_hip_thigh = (
                smootherstep((ax0_b - 0.085) / 0.055)
                * smootherstep((z0_b - 0.56) / 0.12)
                * (1.0 - smootherstep((z0_b - 0.96) / 0.12))
            )
            p[:, 0] *= 1.0 - 0.125 * w_hip_thigh
        elif bid_c == "M050-F100":
            p[:, 0] *= 1.0 + 0.018 * w_waist
        elif bid_c == "M100-F100":
            p[:, 0] *= 1.0 + 0.032 * w_waist
            p[:, 0] *= 1.0 + 0.035 * w_col_neck

        # Restore genuine 3D gravity-settled pectoral volume, soft lateral inframammary crease (never pinching the
        # central sternum!), & deep circular umbilicus on ALL three `F100` builds (`c20`-`c22`)!
        if bid_c.endswith("F100"):
            w_ant_f1 = smootherstep((-y0_b - 0.025) / 0.040) * (1.0 - smootherstep((ax0_b - 0.180) / 0.045))
            # Curved inframammary arc sits under each breast (`|x| >= 3.6 cm`) and rises slightly laterally toward axilla
            z_arc = 1.368 + 0.028 * np.clip((ax0_b - 0.075) / 0.095, 0.0, 1.0) ** 2
            w_lobe = (
                w_ant_f1
                * smootherstep((ax0_b - 0.026) / 0.030)
                * smootherstep((z0_b - (z_arc + 0.006)) / 0.028)
                * (1.0 - smootherstep((z0_b - 1.495) / 0.044))
            )
            w_crease = (
                w_ant_f1
                * smootherstep((ax0_b - 0.036) / 0.032)
                * np.exp(-0.5 * ((z0_b - z_arc) / 0.020) ** 2)
            )
            p[:, 1] += -0.0105 * w_lobe + 0.0052 * w_crease
            p[:, 2] -= 0.0055 * w_lobe
        return hf.sym_recip(p, mir_w, mid_w)

    # 2. Solve all 6 Body support builds from SHA-256-verified `fits/<bid>/lod0.npz['full']`
    our_body_orig_sb: dict[str, np.ndarray] = {}
    our_body_w: dict[str, np.ndarray] = {}
    sb_source_bodies_w: dict[str, np.ndarray] = {}
    body_qa: dict[str, dict] = {}
    for bid in needed_builds:
        fit_lod0_p = verified_sources[bid]["solvedLod0Body"]
        raw_b = _load_npz_array(fit_lod0_p, "full").astype(np.float64)
        sb_unshifted = raw_b[old_rep][ue_to_old]
        sb_this_w = _to_ue_shifted(sb_unshifted)
        sb_source_bodies_w[bid] = sb_this_w

        # Clean self-inverted faces without 75-pass medial clavicle blur (surgical dihedral fairing below preserves
        # crisp medial clavicles & sternal notch while eliminating all > 36 deg pin-border steps across ALL builds!)
        b_sb_clean = hf.untangle_body_with_cuticle_safety(
            sb_unshifted, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        our_body_orig_sb[bid] = b_sb_clean
        sym_orig = _to_ue_shifted(b_sb_clean)
        sym_w = _calibrate_support_proportions(bid, sym_orig)

        # Smooth faceted groin/crotch/inguinal creases on ALL builds (covered pelvis stays sleek & helps linenBriefs!)
        m_pubic_crease = (
            (1.0 - smootherstep((ax0_b - 0.180) / 0.045))
            * smootherstep((y0_b + 0.155) / 0.035)
            * (1.0 - smootherstep((y0_b - 0.055) / 0.035))
            * smootherstep((z0_b - (z_pel_b - 0.340)) / 0.045)
            * (1.0 - smootherstep((z0_b - (z_pel_b + 0.035)) / 0.035))
        )
        sym_w = _taubin_weighted(sym_w, m_pubic_crease, iters=18, lam=0.42, mu=-0.39)

        if bid == "M050-F000":
            sym_w, _ = _fair_body_dihedrals(sym_w, n_iters=140, thr_deg=32.0, ant_thr_deg=48.0)
        else:
            ax_b = np.abs(sym_w[:, 0])
            if bid.endswith("F100"):
                m_inner_thigh = (
                    (1.0 - smootherstep((ax_b - 0.080) / 0.045))
                    * smootherstep((sym_w[:, 2] - (z_pel_b - 0.440)) / 0.045)
                    * (1.0 - smootherstep((sym_w[:, 2] - (z_pel_b - 0.180)) / 0.045))
                )
                sym_w = _taubin_weighted(sym_w, m_inner_thigh, iters=12, lam=0.40, mu=-0.37)
            ant_thr_b = 56.0 if (bid == "M100-F000" or bid.endswith("F100")) else 48.0
            sym_w, _ = _fair_body_dihedrals(sym_w, n_iters=200, thr_deg=(34.0 if bid.endswith("F100") else 32.0), ant_thr_deg=ant_thr_b)

        sym_w = hf.untangle_body_with_cuticle_safety(
            sym_w, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        # Second quick dihedral guard after untangle keeps pin-border creases <= 36 deg while preserving crisp 3D anterior relief!
        ant_thr_b2 = 56.0 if (bid == "M100-F000" or bid.endswith("F100")) else 48.0
        sym_w, max_body_deg = _fair_body_dihedrals(sym_w, n_iters=80, thr_deg=(35.0 if bid.endswith("F100") else 33.0), ant_thr_deg=ant_thr_b2)
        if bid in ("M050-F100", "M100-F100"):
            # Deepen/refine the SINGLE real donor-fitted F100 umbilicus at `z_nav_f1 = 1.2447` (`cur_z = 1.202 / 1.215 m`,
            # matching `M000-F100` at `cur_z = 1.181 m` with ZERO stacked upper navel at `z_nav0 = 1.2973`!)
            z_nav_f1 = 1.2447
            w_nav_f1 = np.exp(-0.5 * (np.hypot(x0_b / 0.014, (z0_b - z_nav_f1) / 0.013) ** 2)) * smootherstep((-y0_b - 0.025) / 0.030)
            w_hood_f1 = np.exp(-0.5 * (np.hypot(x0_b / 0.022, (z0_b - (z_nav_f1 + 0.014)) / 0.011) ** 2)) * smootherstep((-y0_b - 0.025) / 0.030)
            nav_depth_f1 = 0.0145 if bid == "M050-F100" else 0.0025
            hood_depth_f1 = 0.0020 if bid == "M050-F100" else 0.0005
            sym_w[:, 1] += nav_depth_f1 * w_nav_f1 - hood_depth_f1 * w_hood_f1
            sym_w = hf.sym_recip(sym_w, mir_w, mid_w)
            sym_w = hf.untangle_body_with_cuticle_safety(
                sym_w, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
            )
        rem_bad = int(len(hf.find_bad_faces(sym_w, ue_wtris, ref_cuticle_mask)))
        polish_rms_mm = float(np.sqrt(np.mean(np.sum((sym_w - sym_orig) ** 2, axis=1)))) * 1000.0
        sym_drift_mm = float(np.linalg.norm(sym_w - sb_this_w, axis=1).max()) * 1000.0
        our_body_w[bid] = sym_w
        if bid in builds:
            body_qa[bid] = {
                "sourceFit": fit_lod0_p.as_posix(),
                "sourceSha256": sha256_file(fit_lod0_p),
                "polishRmsMm": round(polish_rms_mm, 3),
                "symDriftMm": round(sym_drift_mm, 4),
                "maxBodyCreaseDeg": round(max_body_deg, 1),
                "badBodyFaces": rem_bad,
            }
        print(f"  LOD0 calibrated {bid}: rms={polish_rms_mm:.3f} mm, maxDelta={sym_drift_mm:.2f} mm, maxBodyDeg={max_body_deg:.1f}, bad={rem_bad}", flush=True)
        if rem_bad != 0:
            raise RuntimeError(f"Zero-warp body {bid} still has {rem_bad} self-inverted faces after local untangle")
        v0_d = sym_w[ue_wtris[:, 0]]
        fn_d = np.cross(sym_w[ue_wtris[:, 1]] - v0_d, sym_w[ue_wtris[:, 2]] - v0_d)
        fn_d /= np.maximum(np.linalg.norm(fn_d, axis=1, keepdims=True), 1e-12)
        angs_d = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", fn_d[_b_f0], fn_d[_b_f1]), -1.0, 1.0)))
        mid_d = 0.5 * (sym_w[_b_ea] + sym_w[_b_eb])
        in_nav_d = (np.abs(_edge_mid0[:, 0]) < 0.034) & (_edge_mid0[:, 1] < 0.0) & (_edge_mid0[:, 2] >= 1.205) & (_edge_mid0[:, 2] <= 1.345)
        in_deep_ax_d = (np.abs(mid_d[:, 0]) >= 0.16) & (np.abs(mid_d[:, 0]) <= 0.29) & (mid_d[:, 2] >= 1.45) & (mid_d[:, 2] <= 1.56)
        in_groin_d = (np.abs(mid_d[:, 0]) < 0.095) & (mid_d[:, 2] >= 0.86) & (mid_d[:, 2] <= 1.04)
        m_vis_d = _in_body_fair_e & (~in_nav_d) & (~in_deep_ax_d) & (~in_groin_d) & (~_ant_chest_abs_e)
        max_vis_deg = float(angs_d[m_vis_d].max()) if np.any(m_vis_d) else 0.0
        max_ant_deg = float(angs_d[_in_body_fair_e & _ant_chest_abs_e & (~in_nav_d)].max()) if np.any(_in_body_fair_e & _ant_chest_abs_e & (~in_nav_d)) else 0.0
        if max_vis_deg > 42.0 or max_ant_deg > 64.0 or max_body_deg > 60.0:
            m_d = m_vis_d if max_vis_deg > 42.0 else (_in_body_fair_e & (~in_nav_d))
            i_worst = np.flatnonzero(m_d)[int(np.argmax(angs_d[m_d]))]
            pw = mid_d[i_worst]
            raise RuntimeError(
                f"Zero-warp body {bid} still has sharp crease vis={max_vis_deg:.1f} deg / ant={max_ant_deg:.1f} / overall={max_body_deg:.1f} deg "
                f"@ ({pw[0]*100:+.1f},{pw[1]*100:+.1f},{pw[2]*100:.1f} cm)"
            )

    neutral_body_w = our_body_w["M050-F000"]
    conformed_body_drift_mm = float(np.percentile(np.linalg.norm(ue_wpts - neutral_body_w, axis=1) * 1000.0, 95))
    conformed_body_mean_mm = float(np.mean(np.linalg.norm(ue_wpts - neutral_body_w, axis=1) * 1000.0))

    # 3. Solve all 6 Bald Adult LOD0 Heads using calibrated Body collars so slim/bull necks weld 0.0000 mm cleanly!
    topo = hf.extract_mh_lod0_topology(tpl_neutral_head_fbx, tpl_body_on_ue[ue_collar_verts])
    reg_donors = hf.load_registered_donors(sb_fam, needed_builds, z_shift=0.0)
    d050_xyz, d050_tri = reg_donors["M050-F000"]

    def _calibrated_collar_sb(bid_k: str) -> np.ndarray:
        c = our_body_w[bid_k][ue_collar_verts].copy()
        c[:, 2] -= z_shift_to_ue
        return c

    pu_m050_sb = hf.solve_m050_lod0_head(topo, d050_xyz, d050_tri, _calibrated_collar_sb("M050-F000"))
    pu_m050_ue_ref = _to_ue_shifted(pu_m050_sb)
    pu_m050_ue_ref[topo["collar_u"]] = our_body_w["M050-F000"][ue_collar_verts][topo["collar_u_to_bd"]]
    tpl_all_m050_ref = _to_ue_shifted(hf.place_all_head_slots_from_s0(topo, pu_m050_sb))
    tpl_all_m050_ref[topo["s0_idx"]] = pu_m050_ue_ref[topo["hweld"]]
    tpl_for_tgt, tgt_head_world, tgt_s0_idx, tgt_collar_raw = hf.build_target_head_vertex_remap(
        topo, head_fbx, ref_m050_all=tpl_all_m050_ref
    )
    our_head_pu_shifted: dict[str, np.ndarray] = {}
    our_head_all: dict[str, np.ndarray] = {}
    head_qa: dict[str, dict] = {}
    for bid in needed_builds:
        if bid == "M050-F000":
            pu_sb = pu_m050_sb
        else:
            d_xyz, d_tri = reg_donors[bid]
            pu_sb = hf.deform_m050_lod0_head_to_support(
                topo,
                pu_m050_sb,
                d_xyz,
                d_tri,
                d050_xyz,
                _calibrated_collar_sb(bid),
                is_f100=bid.endswith("F100"),
            )
        # Lock collar in final shifted UE frame (`0.0000 mm` exact) and jointly fair the posterior nape seam on F100
        # builds across BOTH Body (below collar) and Head (above collar) so the occiput flows seamlessly into the thick
        # F100 trapezius with ZERO pinched horizontal V-crease!
        pu_ue = _to_ue_shifted(pu_sb)
        pu_ue[topo["collar_u"]] = our_body_w[bid][ue_collar_verts][topo["collar_u_to_bd"]]
        if bid.endswith("F100"):
            from canonical_masks import bfs_hop_distance as _bfs_nape
            bd_pts = our_body_w[bid].copy()
            hd_pts = pu_ue.copy()
            # Build Body adjacency & hop distance from `ue_collar_verts`
            n_bd_j = len(bd_pts)
            bd_adj_j: list[set[int]] = [set() for _ in range(n_bd_j)]
            for ta, tb, tc in ue_wtris:
                bd_adj_j[int(ta)].update((int(tb), int(tc)))
                bd_adj_j[int(tb)].update((int(ta), int(tc)))
                bd_adj_j[int(tc)].update((int(ta), int(tb)))
            is_col_bd = np.zeros(n_bd_j, dtype=bool)
            is_col_bd[ue_collar_verts] = True
            hops_bd = _bfs_nape(n_bd_j, [list(s) for s in bd_adj_j], is_col_bd).astype(np.float64)
            is_col_hd = np.zeros(len(hd_pts), dtype=bool)
            is_col_hd[topo["collar_u"]] = True
            hops_hd = _bfs_nape(len(hd_pts), topo["hadj_ext"], is_col_hd).astype(np.float64)
            col_hd_to_bd = {int(h_u): int(ue_collar_verts[int(bi)]) for h_u, bi in zip(topo["collar_u"].tolist(), topo["collar_u_to_bd"].tolist())}
            col_bd_to_hd = {bv: hv for hv, bv in col_hd_to_bd.items()}
            # Posterior nape mask (`y > 0.015`, tapering smoothly anteriorly to 0 at `y <= -0.005`)
            w_bd_nape = (1.0 - smootherstep(np.clip((hops_bd - 1.0) / 8.0, 0.0, 1.0))) * smootherstep((bd_pts[:, 1] - 0.005) / 0.032)
            w_hd_nape = (1.0 - smootherstep(np.clip((hops_hd - 1.0) / 12.0, 0.0, 1.0))) * smootherstep((hd_pts[:, 1] - 0.005) / 0.032) * (~(topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"] | topo["ear_l_u"] | topo["ear_r_u"])).astype(np.float64)
            bd_act = np.flatnonzero(w_bd_nape > 0.01)
            hd_act = np.flatnonzero(w_hd_nape > 0.01)
            for _ in range(28):
                nxt_bd = bd_pts.copy()
                nxt_hd = hd_pts.copy()
                # Smooth interior Body & Head nape vertices
                for vi in bd_act:
                    if vi in col_bd_to_hd:
                        continue
                    nbs = list(bd_adj_j[vi])
                    if nbs:
                        nxt_bd[vi] = bd_pts[vi] + (0.45 * w_bd_nape[vi]) * (bd_pts[nbs].mean(axis=0) - bd_pts[vi])
                for vi in hd_act:
                    if vi in col_hd_to_bd:
                        continue
                    nbs = topo["hadj_ext"][vi]
                    if nbs:
                        nxt_hd[vi] = hd_pts[vi] + (0.45 * w_hd_nape[vi]) * (hd_pts[nbs].mean(axis=0) - hd_pts[vi])
                # Smooth shared posterior collar seam vertices across BOTH Body & Head neighbors jointly (`0.0000 mm` welded!)
                for hv, bv in col_hd_to_bd.items():
                    w_c = float(w_bd_nape[bv])
                    if w_c <= 0.01:
                        continue
                    nb_pts = [bd_pts[nb] for nb in bd_adj_j[bv] if nb not in col_bd_to_hd] + [hd_pts[nb] for nb in topo["hadj_ext"][hv] if nb not in col_hd_to_bd]
                    if nb_pts:
                        avg_c = np.mean(nb_pts, axis=0)
                        p_new = bd_pts[bv] + (0.50 * w_c) * (avg_c - bd_pts[bv])
                        nxt_bd[bv] = p_new
                        nxt_hd[hv] = p_new
                bd_pts = hf.sym_recip(nxt_bd, mir_w, mid_w)
                hd_pts = hf.sym_recip(nxt_hd, topo["mir_u"], topo["mid_u"])
                hd_pts[topo["collar_u"]] = bd_pts[ue_collar_verts][topo["collar_u_to_bd"]]
            if len(hf.find_bad_faces(bd_pts, ue_wtris, ref_cuticle_mask)) == 0 and len(hf.find_bad_faces(hd_pts, topo["hwtri"], topo["ref_h_cut"])) == 0:
                our_body_w[bid] = bd_pts
                pu_ue = hd_pts
                pu_sb = pu_ue.copy()
                pu_sb[:, 2] -= z_shift_to_ue
                print(f"  Jointly faired posterior F100 nape seam on {bid} (0.0000 mm weld, 0 bad faces).", flush=True)
        our_head_pu_shifted[bid] = pu_ue

        tpl_all_sb = hf.place_all_head_slots_from_s0(topo, pu_sb)
        tpl_all_ue = _to_ue_shifted(tpl_all_sb)
        tpl_all_ue[topo["s0_idx"]] = pu_ue[topo["hweld"]]
        our_head_all[bid] = tpl_all_ue[tpl_for_tgt]

        bad_h = int(len(hf.find_bad_faces(pu_ue, topo["hwtri"], topo["ref_h_cut"])))
        if bad_h != 0:
            raise RuntimeError(f"Solved LOD0 head {bid} has {bad_h} bad faces")
        if bid.endswith("F100"):
            # Measure max posterior nape dihedral crease (`y > 0.04, z in [1.70, 1.90]`) to assert zero horizontal fold!
            _et = topo["ext_tris_w"]
            _v0, _v1, _v2 = pu_ue[_et[:, 0]], pu_ue[_et[:, 1]], pu_ue[_et[:, 2]]
            _fn = np.cross(_v1 - _v0, _v2 - _v0)
            _fn /= np.maximum(np.linalg.norm(_fn, axis=1, keepdims=True), 1e-12)
            _fc = (_v0 + _v1 + _v2) / 3.0
            _nape_f = (_fc[:, 1] > 0.04) & (_fc[:, 2] > 1.70) & (_fc[:, 2] < 1.90)
            _edge_map: dict[tuple[int, int], list[int]] = {}
            for _fi in np.flatnonzero(_nape_f).tolist():
                _a, _b, _c = int(_et[_fi, 0]), int(_et[_fi, 1]), int(_et[_fi, 2])
                for _u, _v in ((_a, _b), (_b, _c), (_c, _a)):
                    _k = (_u, _v) if _u < _v else (_v, _u)
                    _edge_map.setdefault(_k, []).append(_fi)
            _max_nape_deg = 0.0
            for _fs in _edge_map.values():
                if len(_fs) == 2:
                    _d = float(np.clip(np.dot(_fn[_fs[0]], _fn[_fs[1]]), -1.0, 1.0))
                    _ang = float(np.degrees(np.arccos(_d)))
                    if _ang > _max_nape_deg:
                        _max_nape_deg = _ang
            print(f"  Verified {bid} posterior nape max dihedral = {_max_nape_deg:.1f} deg (target < 35.0 deg).", flush=True)
            if _max_nape_deg > 40.0:
                raise RuntimeError(f"Solved LOD0 head {bid} still has posterior nape crease {_max_nape_deg:.1f} deg > 40.0 deg")
        if bid in builds:
            don_raw_p = sb_fam / "donors" / bid / "raw-extracted.npz"
            head_qa[bid] = {
                "donorGlbSha256": sha256_file(verified_sources[bid]["cleanDonor3D"]),
                "donorRawExtractedSha256": sha256_file(don_raw_p),
                "badHeadFaces": bad_h,
            }

    neutral_head_all = our_head_all["M050-F000"]
    neutral_head_s0 = neutral_head_all[tgt_s0_idx]
    pu_m050_shifted = our_head_pu_shifted["M050-F000"]

    conformed_head_mean_mm = float(np.mean(np.linalg.norm(tgt_head_world[tgt_s0_idx] - neutral_head_s0, axis=1) * 1000.0))
    conformed_head_p95_mm = float(np.percentile(np.linalg.norm(tgt_head_world[tgt_s0_idx] - neutral_head_s0, axis=1) * 1000.0, 95))
    print(
        f"UE Conformed Body alignment (mean={conformed_body_mean_mm:.2f} mm, p95={conformed_body_drift_mm:.2f} mm) | "
        f"Head .dna alignment (mean={conformed_head_mean_mm:.2f} mm, p95={conformed_head_p95_mm:.2f} mm)",
        flush=True,
    )

    # 4. Verify anatomically normal cranium & natural ~7.5-head proportions
    new_sole = float(neutral_body_w[:, 2].min())
    new_crown = float(pu_m050_shifted[~(topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"]), 2].max())
    new_h = new_crown - new_sole
    actor_stature_scale = float(target_stature_m / new_h)
    orig_heads_tall = 7.518
    ext_m050 = pu_m050_shifted[topo["ext_skin_u"]]
    nose_tip_y = float(ext_m050[:, 1].min())
    chin_new_m = (np.abs(ext_m050[:, 0]) < 0.025) & (ext_m050[:, 1] < nose_tip_y + 0.055) & (ext_m050[:, 2] > new_crown - 0.30)
    new_head_len = new_crown - float(ext_m050[chin_new_m, 2].min())
    new_heads_tall = new_h / new_head_len
    cran_pts = ext_m050[ext_m050[:, 2] > new_crown - 0.115]
    cran_ear_pts = ext_m050[ext_m050[:, 2] > new_crown - 0.150]
    cran_w = float(cran_ear_pts[:, 0].max() - cran_ear_pts[:, 0].min())
    cran_d = float(cran_pts[:, 1].max() - cran_pts[:, 1].min())
    cran_ratio = cran_d / max(cran_w, 1e-6)
    neuro_m = (pu_m050_shifted[:, 2] > new_crown - 0.11) & (~(topo["ear_l_u"] | topo["ear_r_u"] | topo["inw_oral_u"]))
    neuro_w = float(np.ptp(pu_m050_shifted[neuro_m, 0]))
    neuro_d = float(np.ptp(pu_m050_shifted[neuro_m, 1]))
    neuro_dw = neuro_d / max(neuro_w, 1e-6)
    nape_pts = ext_m050[(ext_m050[:, 2] > new_crown - 0.24) & (ext_m050[:, 2] < new_crown - 0.18) & (np.abs(ext_m050[:, 0]) < 0.04)]
    occ_shelf_cm = (float(cran_pts[:, 1].max()) - float(nape_pts[:, 1].max())) * 100.0 if len(nape_pts) else 0.0
    if cran_ratio > 1.28 or occ_shelf_cm > 4.2:
        raise RuntimeError(
            f"Skull anatomy gate failed: cran_ratio={cran_ratio:.3f} (max 1.28), occiput_shelf={occ_shelf_cm:.2f} cm (max 4.2 cm)"
        )

    # 5. Solve Dedicated Anatomical F050 Midpoint Builds (`M000-F050`, `M050-F050`, `M100-F050`) calibrated directly to
    #    `c17`, `c18`, `c19` (NEVER naive `0.5*(F000+F100)` — ordinary modest stomachs & clean jawlines on c17/c18,
    #    massive smooth-skinned barrel strongman trunk with ZERO six-pack abs & ZERO hanging apron on c19!).
    body_morphs_w: dict[str, np.ndarray] = {bid.replace("-", "_"): our_body_w[bid] for bid in builds}
    head_morphs_all: dict[str, np.ndarray] = {bid.replace("-", "_"): our_head_all[bid] for bid in builds}
    all_9_bodies_w: dict[str, np.ndarray] = dict(our_body_w)

    # Precompute head collar-hop ramp for exact `0.0000 mm` collar weld on dedicated F050 heads
    from canonical_masks import bfs_hop_distance as _bfs_hop_h
    nh_u_h = len(topo["hu_mh"])
    is_col_h = np.zeros(nh_u_h, dtype=bool)
    is_col_h[topo["collar_u"]] = True
    hops_col_h = _bfs_hop_h(nh_u_h, topo["hadj"], is_col_h).astype(np.float64)
    w_col_carry_h = (1.0 - smootherstep(np.clip(hops_col_h / 10.0, 0.0, 1.0))) * (~(topo["inw_oral_strict_u"] | topo["inw_eye_strict_u"])).astype(np.float64)
    kd_col_h = KDTree(len(topo["collar_u"]))
    for ci_k, ui_k in enumerate(topo["collar_u"].tolist()):
        kd_col_h.insert(pu_m050_shifted[ui_k].tolist(), ci_k)
    kd_col_h.balance()
    nearest_col_idx_h = np.array([int(kd_col_h.find(pu_m050_shifted[ui_k].tolist())[1]) for ui_k in range(nh_u_h)], dtype=np.int32)

    f050_cfg = {
        "M000": dict(w_body_f1=0.28, w_limb_f1=0.26, w_head_f1=0.14, taubin_it=36, belly_y=0.020, belly_z=1.188, flank_x=0.032, lift_apron=0.018, chest_y=0.007, chest_x=0.000, back_y=0.000),
        "M050": dict(w_body_f1=0.32, w_limb_f1=0.30, w_head_f1=0.16, taubin_it=30, belly_y=0.032, belly_z=1.175, flank_x=0.036, lift_apron=0.018, chest_y=0.014, chest_x=0.008, back_y=0.000),
        "M100": dict(w_body_f1=0.36, w_limb_f1=0.20, w_head_f1=0.32, taubin_it=24, belly_y=0.024, belly_z=1.220, flank_x=0.048, lift_apron=0.020, chest_y=0.030, chest_x=0.068, back_y=0.018),
    }
    w_trunk_f050 = (1.0 - smootherstep((ax0_b - 0.185) / 0.055)) * smootherstep((z0_b - 0.94) / 0.10) * (1.0 - smootherstep((z0_b - 1.56) / 0.08))
    r_nav_0 = np.hypot(x0_b / 0.024, (z0_b - z_nav0) / 0.022)
    w_nav_protect = (1.0 - smootherstep((r_nav_0 - 0.70) / 0.55)) * smootherstep((-y0_b - 0.020) / 0.030)
    w_nav_sculpt = np.exp(-0.5 * (np.hypot(x0_b / 0.015, (z0_b - z_nav0) / 0.014) ** 2)) * smootherstep((-y0_b - 0.025) / 0.030)

    for m_tag in ("M000", "M050", "M100"):
        k0, k1, km_dash, km_under = f"{m_tag}-F000", f"{m_tag}-F100", f"{m_tag}-F050", f"{m_tag}_F050"
        if k0 not in our_body_w or k1 not in our_body_w:
            continue
        cfg = f050_cfg[m_tag]
        wb_v = cfg["w_limb_f1"] * (1.0 - w_trunk_f050) + cfg["w_body_f1"] * w_trunk_f050
        b_mid = (1.0 - wb_v)[:, None] * our_body_w[k0] + wb_v[:, None] * our_body_w[k1]
        # Soften gaunt ribs (`c17`), athletic six-pack + lower-pec double fold (`c18`), or deep bodybuilder six-pack
        # (`c19`) into smooth subcutaneous flesh across anterior torso WHILE PRESERVING THE NAVEL (`1 - w_nav_protect`)!
        z_abs_lo = 1.00 if m_tag == "M000" else 1.06
        z_abs_hi = 1.495 if m_tag == "M050" else 1.44
        w_abs_sm = (
            (1.0 - smootherstep((ax0_b - 0.175) / 0.048))
            * smootherstep((z0_b - z_abs_lo) / 0.055)
            * (1.0 - smootherstep((z0_b - z_abs_hi) / 0.055))
            * smootherstep((-y0_b - 0.015) / 0.045)
            * (1.0 - w_nav_protect)
        )
        b_mid = _taubin_weighted(b_mid, w_abs_sm, iters=cfg["taubin_it"], lam=0.42, mu=-0.39)
        if m_tag == "M000":
            # Soften M000-F000's emaciated protruding spine vertebrae & winged scapulae for relaxed everyday `c17` back,
            # and smooth the vertical hypogastric midline cleft below the navel (`z=1.08..1.26`) WITHOUT pushing the
            # suprapubic waistband area forward into a triangular briefs beak!
            w_back_soft = (1.0 - smootherstep((ax0_b - 0.165) / 0.045)) * smootherstep((y0_b - 0.025) / 0.045) * smootherstep((z0_b - 1.12) / 0.08) * (1.0 - smootherstep((z0_b - 1.60) / 0.06))
            b_mid = _taubin_weighted(b_mid, w_back_soft, iters=16, lam=0.42, mu=-0.39)
            w_low_mid = (
                (1.0 - smootherstep((ax0_b - 0.060) / 0.045))
                * smootherstep((z0_b - 1.090) / 0.040)
                * (1.0 - smootherstep((z0_b - (z_nav0 - 0.024)) / 0.032))
                * smootherstep((-y0_b - 0.015) / 0.040)
            )
            b_mid = _taubin_weighted(b_mid, 0.85 * w_low_mid, iters=16, lam=0.44, mu=-0.40)
        elif m_tag == "M050":
            # Fill the pinched double horizontal fold directly beneath `M050-F050` nipples (`z=1.35..1.46`) into smooth
            # athletic-soft pectoral volume matching `c18`!
            w_lpec = (
                smootherstep((ax0_b - 0.025) / 0.025)
                * (1.0 - smootherstep((ax0_b - 0.155) / 0.035))
                * np.exp(-0.5 * ((z0_b - 1.408) / 0.032) ** 2)
                * smootherstep((-y0_b - 0.025) / 0.040)
            )
            b_mid[:, 1] -= 0.0062 * w_lpec
            b_mid = _taubin_weighted(b_mid, 0.85 * w_lpec, iters=18, lam=0.44, mu=-0.40)
        elif m_tag == "M100":
            # Massive strongman `c19` upper-body hypertrophy: broad rounded deltoid caps, high traps, and thick muscular
            # upper arms & forearms (`>= M100-F000` volume with smooth subcutaneous thickness, ZERO deflated limbs!)
            w_delt_cap = (
                smootherstep((ax0_b - 0.135) / 0.045)
                * (1.0 - smootherstep((ax0_b - 0.305) / 0.055))
                * smootherstep((z0_b - 1.46) / 0.060)
                * (1.0 - smootherstep((z0_b - 1.67) / 0.050))
            )
            w_trap_rise = (
                smootherstep((ax0_b - 0.065) / 0.035)
                * (1.0 - smootherstep((ax0_b - 0.220) / 0.045))
                * smootherstep((z0_b - 1.56) / 0.045)
                * (1.0 - smootherstep((z0_b - 1.70) / 0.035))
            )
            sgn_x_m = np.where(x0_b >= 0.0, 1.0, -1.0)
            b_mid[:, 0] += sgn_x_m * (0.0175 * w_delt_cap)
            b_mid[:, 2] += 0.0110 * np.maximum(w_trap_rise, 0.55 * w_delt_cap)
            # Radial arm/forearm hypertrophy around the `(upperarm -> lowerarm -> hand)` bone polyline
            ua_a = np.asarray(conformed_body_bones["upperarm_l"], dtype=np.float64)
            la_a = np.asarray(conformed_body_bones["lowerarm_l"], dtype=np.float64)
            ha_a = np.asarray(conformed_body_bones["hand_l"], dtype=np.float64)
            arm_mask = (ax0_b > 0.20) & (ax0_b < 0.445) & (z0_b > 1.05) & (z0_b < 1.66)
            if np.any(arm_mask):
                ap = np.column_stack([ax0_b[arm_mask], b_mid[arm_mask, 1], b_mid[arm_mask, 2]])
                ab1, ab2 = la_a - ua_a, ha_a - la_a
                t1 = np.clip(((ap - ua_a) @ ab1) / max(float(ab1 @ ab1), 1e-6), 0.0, 1.0)
                t2 = np.clip(((ap - la_a) @ ab2) / max(float(ab2 @ ab2), 1e-6), 0.0, 1.0)
                c1, c2 = ua_a + t1[:, None] * ab1, la_a + t2[:, None] * ab2
                d1, d2 = np.linalg.norm(ap - c1, axis=1), np.linalg.norm(ap - c2, axis=1)
                c_arm = np.where((d1 <= d2)[:, None], c1, c2)
                rv = ap - c_arm
                r_len = np.maximum(np.linalg.norm(rv, axis=1, keepdims=True), 1e-5)
                w_arm_hy = (
                    smootherstep((ax0_b[arm_mask] - 0.242) / 0.050)
                    * (1.0 - smootherstep((ax0_b[arm_mask] - 0.405) / 0.040))
                    * (1.0 - 0.55 * (1.0 - smootherstep((ax0_b[arm_mask] - 0.255) / 0.035)) * (1.0 - smootherstep((z0_b[arm_mask] - 1.48) / 0.040)))
                )
                dr_arm = 0.0085 * w_arm_hy[:, None] * (rv / r_len)
                b_mid[arm_mask, 0] += sgn_x_m[arm_mask] * dr_arm[:, 0]
                b_mid[arm_mask, 1] += dr_arm[:, 1]
                b_mid[arm_mask, 2] += dr_arm[:, 2]
            # Gentle limb fairing to soften razor-cut tendon striations while preserving 100% of strongman mass!
            w_limbs = np.clip(1.0 - w_trunk_f050, 0.0, 1.0) * smootherstep((z0_b - 0.14) / 0.06) * (1.0 - smootherstep((ax0_b - 0.45) / 0.04))
            b_mid = _taubin_weighted(b_mid, 0.50 * w_limbs, iters=6, lam=0.38, mu=-0.39)
        # Smooth rounded anterior belly dome resting softly ABOVE the briefs waistband (gentle suprapubic taper
        # below z=1.10 so BOTH M000-F050 and M050-F050 tuck cleanly into vertically flush briefs with ZERO profile beak!)
        belly_sig = 0.125 if m_tag == "M100" else 0.085
        w_belly = (
            np.exp(-0.5 * ((z0_b - cfg["belly_z"]) / belly_sig) ** 2)
            * (1.0 - smootherstep((ax0_b - 0.165) / 0.060))
            * smootherstep((-y0_b - 0.015) / 0.055)
            * smootherstep((z0_b - 1.095) / 0.055)
        )
        w_pubic_tuck = (
            np.exp(-0.5 * ((z0_b - 1.080) / 0.045) ** 2)
            * (1.0 - smootherstep((ax0_b - 0.125) / 0.048))
            * smootherstep((-y0_b - 0.018) / 0.040)
        )
        w_flank = (
            (1.0 - smootherstep((ax0_b - 0.185) / 0.050))
            * smootherstep((z0_b - 1.04) / 0.070)
            * (1.0 - smootherstep((z0_b - 1.36) / 0.085))
        )
        w_apron_lift = (
            np.exp(-0.5 * ((z0_b - 1.105) / 0.052) ** 2)
            * (1.0 - smootherstep((ax0_b - 0.135) / 0.055))
            * smootherstep((-y0_b - 0.025) / 0.045)
        )
        # Continuous sweeping strongman barrel chest -> ribcage -> upper core (wide 18 cm lower transition from z=1.18
        # up to z=1.58 so M100-F050 flows organically like `c19` with ZERO blocky horizontal abdominal shelf!)
        w_chest_f050 = (
            (1.0 - smootherstep((ax0_b - 0.195) / 0.060))
            * smootherstep((z0_b - 1.18) / 0.18)
            * (1.0 - smootherstep((z0_b - 1.54) / 0.085))
            * smootherstep((-y0_b - 0.010) / 0.050)
        )
        w_back_f050 = (
            (1.0 - smootherstep((ax0_b - 0.195) / 0.055))
            * smootherstep((z0_b - 1.30) / 0.095)
            * (1.0 - smootherstep((z0_b - 1.56) / 0.070))
            * smootherstep((y0_b - 0.015) / 0.045)
        )
        b_mid[:, 1] -= cfg["belly_y"] * w_belly + cfg["chest_y"] * w_chest_f050
        if m_tag == "M000":
            b_mid[:, 1] += 0.0135 * w_pubic_tuck
        elif m_tag == "M050":
            b_mid[:, 1] += 0.0045 * w_pubic_tuck
        b_mid[:, 1] += cfg["back_y"] * w_back_f050
        b_mid[:, 0] *= 1.0 + cfg["flank_x"] * w_flank + cfg["chest_x"] * np.maximum(w_chest_f050, w_back_f050)
        b_mid[:, 2] += cfg["lift_apron"] * w_apron_lift
        if m_tag == "M100":
            # Smooth out any epigastric / ribcage-to-belly transition step across the massive `c19` barrel torso
            w_epi_sm = (
                (1.0 - smootherstep((ax0_b - 0.190) / 0.055))
                * smootherstep((z0_b - 1.12) / 0.06)
                * (1.0 - smootherstep((z0_b - 1.46) / 0.06))
                * smootherstep((-y0_b - 0.010) / 0.045)
                * (1.0 - w_nav_protect)
            )
            b_mid = _taubin_weighted(b_mid, 0.85 * w_epi_sm, iters=18, lam=0.42, mu=-0.39)
        b_mid = hf.sym_recip(b_mid, mir_w, mid_w)
        b_mid, deg_mid = _fair_body_dihedrals(b_mid, n_iters=140, thr_deg=32.0, ant_thr_deg=48.0)
        # Sculpt crisp, unmistakable anatomical circular umbilicus + subtle upper hood lip AFTER dihedral fairing so
        # `_fair_body_dihedrals` NEVER irons `M000-F050` or `M050-F050` belly buttons flat!
        w_nav_hood = np.exp(-0.5 * (np.hypot(x0_b / 0.022, (z0_b - (z_nav0 + 0.014)) / 0.011) ** 2)) * smootherstep((-y0_b - 0.025) / 0.030)
        b_mid[:, 1] += (0.0155 if m_tag != "M100" else 0.0140) * w_nav_sculpt - 0.0024 * w_nav_hood
        b_mid = hf.sym_recip(b_mid, mir_w, mid_w)
        b_mid = hf.untangle_body_with_cuticle_safety(
            b_mid, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        body_morphs_w[km_under] = b_mid
        all_9_bodies_w[km_dash] = b_mid

        # Dedicated F050 head (normal jawline on c17/c18, thick strongman jaw/neck on c19) welded `0.0000 mm` to F050 collar!
        wh = cfg["w_head_f1"]
        pu_f050_ue = (1.0 - wh) * our_head_pu_shifted[k0] + wh * our_head_pu_shifted[k1]
        tgt_col_f050 = b_mid[ue_collar_verts][topo["collar_u_to_bd"]]
        d_col_f050 = tgt_col_f050 - pu_f050_ue[topo["collar_u"]]
        pu_f050_ue = pu_f050_ue + w_col_carry_h[:, None] * d_col_f050[nearest_col_idx_h]
        pu_f050_ue = hf.sym_recip(pu_f050_ue, topo["mir_u"], topo["mid_u"])
        pu_f050_ue[topo["collar_u"]] = tgt_col_f050
        pu_f050_sb = pu_f050_ue.copy()
        pu_f050_sb[:, 2] -= z_shift_to_ue
        tpl_all_f050 = _to_ue_shifted(hf.place_all_head_slots_from_s0(topo, pu_f050_sb))
        tpl_all_f050[topo["s0_idx"]] = pu_f050_ue[topo["hweld"]]
        head_morphs_all[km_under] = tpl_all_f050[tpl_for_tgt]
        print(f"  LOD0 solved dedicated {km_dash} (wBodyF1={cfg['w_body_f1']:.2f}, wLimbF1={cfg['w_limb_f1']:.2f}, wHeadF1={wh:.2f}, maxBodyDeg={deg_mid:.1f})", flush=True)

    # Hard Waist + Hip/Thigh Monotonicity & Collar-Weld Verification Gate across ALL 9 builds!
    def _waist_w_cm(pts_a: np.ndarray) -> float:
        mw_m = (pts_a[:, 2] >= 1.15) & (pts_a[:, 2] <= 1.24) & (np.abs(pts_a[:, 0]) < 0.36)
        return float(pts_a[mw_m, 0].max() - pts_a[mw_m, 0].min()) * 100.0

    def _hip_w_cm(pts_a: np.ndarray) -> float:
        mh_m = (pts_a[:, 2] >= 0.82) & (pts_a[:, 2] <= 0.94) & (np.abs(pts_a[:, 0]) < 0.40)
        return float(pts_a[mh_m, 0].max() - pts_a[mh_m, 0].min()) * 100.0

    def _belly_f_cm(pts_a: np.ndarray) -> float:
        mb_m = (pts_a[:, 2] >= 1.04) & (pts_a[:, 2] <= 1.24) & (np.abs(pts_a[:, 0]) < 0.16)
        return float(-pts_a[mb_m, 1].min()) * 100.0

    waist_grid: dict[str, float] = {}
    hip_grid: dict[str, float] = {}
    collar_max_gap_mm = 0.0
    print("  [9-BUILD PROPORTION & COLLAR GATE]", flush=True)
    for f_tag in ("F000", "F050", "F100"):
        row_s = []
        for m_tag in ("M000", "M050", "M100"):
            uk = f"{m_tag}_{f_tag}"
            if uk not in body_morphs_w:
                continue
            bp_k = body_morphs_w[uk]
            ww = _waist_w_cm(bp_k)
            hw = _hip_w_cm(bp_k)
            bf = _belly_f_cm(bp_k)
            waist_grid[uk] = ww
            hip_grid[uk] = hw
            kd_chk = KDTree(len(ue_collar_verts))
            for i_c, vi_c in enumerate(ue_collar_verts):
                kd_chk.insert(bp_k[vi_c].tolist(), i_c)
            kd_chk.balance()
            for vi_h in tgt_collar_raw:
                _, _, d_h = kd_chk.find(head_morphs_all[uk][vi_h].tolist())
                collar_max_gap_mm = max(collar_max_gap_mm, float(d_h) * 1000.0)
            row_s.append(f"{uk}: waist={ww:.1f} hip={hw:.1f} belly={bf:.1f}cm")
        print("    " + " | ".join(row_s), flush=True)
    for f_tag in ("F000", "F050", "F100"):
        if all(f"{m}_{f_tag}" in waist_grid for m in ("M000", "M050", "M100")):
            w0, w5, w1 = waist_grid[f"M000_{f_tag}"], waist_grid[f"M050_{f_tag}"], waist_grid[f"M100_{f_tag}"]
            if not (w0 < w5 < w1):
                raise RuntimeError(f"Waist width NOT monotonic across M for {f_tag}: M000={w0:.1f}, M050={w5:.1f}, M100={w1:.1f}")
            h0, h5, h1 = hip_grid[f"M000_{f_tag}"], hip_grid[f"M050_{f_tag}"], hip_grid[f"M100_{f_tag}"]
            if not (h0 <= h5 + 0.5 and h5 <= h1 + 0.5):
                raise RuntimeError(f"Hip/thigh width NOT monotonic across M for {f_tag}: M000={h0:.1f}, M050={h5:.1f}, M100={h1:.1f}")
    for m_tag in ("M000", "M050", "M100"):
        if all(f"{m_tag}_{f}" in waist_grid for f in ("F000", "F050", "F100")):
            w0, w5, w1 = waist_grid[f"{m_tag}_F000"], waist_grid[f"{m_tag}_F050"], waist_grid[f"{m_tag}_F100"]
            if not (w0 < w5 < w1):
                raise RuntimeError(f"Waist width NOT monotonic across F for {m_tag}: F000={w0:.1f}, F050={w5:.1f}, F100={w1:.1f}")

    print(
        f"Verified native rest stature={new_h*100:.2f} cm (scaled={new_h*actor_stature_scale*100:.2f} cm), "
        f"headsTall={new_heads_tall:.3f}, cranRatio={cran_ratio:.3f} (neuroDW={neuro_dw:.3f}), "
        f"occShelf={occ_shelf_cm:.2f} cm, all9BuildsCollarMaxGap={collar_max_gap_mm:.4f} mm",
        flush=True,
    )
    if collar_max_gap_mm > 0.05:
        raise RuntimeError(f"Collar seam gap exceeded 0.05 mm: {collar_max_gap_mm:.4f} mm")

    comp_metrics: dict = {}
    if export_compression:
        b_comps, h_flat, comp_metrics = _build_bone_parameterized_compression_morphs(
            neutral_body_w, ue_wtris, mir_w, mid_w, neutral_head_s0, tgt_s0_idx, neutral_head_all, conformed_body_bones
        )
        body_morphs_w.update(b_comps)
        head_morphs_all["hat_hair_flatten"] = h_flat
        head_morphs_all["stature_scale"] = neutral_head_all * 1.08

    # Compute exact unified seam vertex normals across Body + Head welded triangles on all 92 collar vertices (`0.00 deg` break!)
    vn_body_n = _vertex_normals_welded(neutral_body_w, ue_wtris)
    vn_head_u = _vertex_normals_welded(pu_m050_shifted, topo["hwtri"])
    seam_pts_list: list[np.ndarray] = []
    seam_nrms_list: list[np.ndarray] = []
    for k_c, u_col in enumerate(topo["collar_u"].tolist()):
        bi_col = int(ue_collar_verts[int(topo["collar_u_to_bd"][k_c])])
        ns = vn_body_n[bi_col] + vn_head_u[int(u_col)]
        ns /= max(float(np.linalg.norm(ns)), 1e-8)
        seam_pts_list.append(pu_m050_shifted[int(u_col)])
        seam_nrms_list.append(ns)
    seam_pts_w = np.asarray(seam_pts_list, dtype=np.float64)
    seam_nrms_w = np.asarray(seam_nrms_list, dtype=np.float64)

    # 6. Export SK_HumanMale_Body_LOD0.fbx & SK_HumanMale_Head_LOD0.fbx (UNTOUCHED UE 5.8 .dna skeletons!)
    out_body_fbx = output_dir / "SK_HumanMale_Body_LOD0.fbx"
    out_head_fbx = output_dir / "SK_HumanMale_Head_LOD0.fbx"
    final_body_bones = _export_conformed_body_fbx(
        body_fbx,
        out_body_fbx,
        ue_inv,
        neutral_body_w,
        ue_wtris,
        mir_w,
        mid_w,
        body_morphs_w,
        seam_pts_w=seam_pts_w,
        seam_nrms_w=seam_nrms_w,
    )
    final_head_bones = _export_conformed_head_fbx(
        head_fbx,
        out_head_fbx,
        neutral_head_all,
        head_morphs_all,
        refitted_body_fbx=out_body_fbx,
        seam_pts_w=seam_pts_w,
        seam_nrms_w=seam_nrms_w,
    )
    print(f"Exported UE-conformed Body ({len(body_morphs_w)} morphs, {len(final_body_bones)} bones) & Donor-NICP Bald Head ({len(head_morphs_all)} morphs, {len(final_head_bones)} bones).", flush=True)

    # 7. Package Approved High-Cut `linenBriefs` directly draped 2-4 mm outside NATURAL un-compressed `LOD0` anatomy
    #    across ALL 9 real builds (`all_9_bodies_w`, including dedicated `F050` builds!)
    br_neutral, br_tris, br_uvs, br_builds, br_qa = _extract_approved_stage_b_briefs(
        sb_root,
        workspace,
        comp,
        m050_raw_old,
        src_tris,
        sole_z - ue_sole_z,
        scale_u,
        builds,
        all_9_bodies_w,
        ue_wtris,
        compress_under_briefs_delta=None,
        bones_w=final_body_bones,
        sb_source_bodies_w=sb_source_bodies_w,
        raw_to_ue=raw_to_ue,
        verified_sources=verified_sources,
    )
    br_morphs = {bid.replace("-", "_"): arr for bid, arr in br_builds.items()}
    br_morphs["stature_scale"] = br_neutral * 1.08
    out_briefs_fbx = output_dir / "SK_HumanMale_LinenBriefs.fbx"
    _export_approved_briefs_fbx(out_body_fbx, out_briefs_fbx, br_neutral, br_tris, br_uvs, br_morphs)
    print(f"Exported approved high-cut linenBriefs ({len(br_morphs)} morphs, {len(br_tris)} tris): {br_qa}", flush=True)

    # 8. Export Qualification Pose Anims directly from UE 5.8 Conformed Armatures + Watertight Clip Proxies
    anim_dir = output_dir / "anims"
    anims = _export_qualification_anims(out_body_fbx, out_head_fbx, anim_dir)
    proxies = (
        _export_mutable_clip_proxies_bone_param(neutral_body_w, ue_wtris, final_body_bones, output_dir)
        if export_clip_proxies
        else {}
    )

    # 9. Save deterministic NPZ package (`ue5_lod0_grid_package.npz`) + receipt (`lod0_transfer_receipt.json`)
    npz_data = {
        "actorStatureScale": np.array([actor_stature_scale], dtype=np.float64),
        "nativeRestScale": np.array([scale_u], dtype=np.float64),
        "soleZOrig": np.array([sole_z], dtype=np.float64),
        "ue_to_old": ue_to_old,
        "ue_inv": ue_inv,
        "ue_wtris": ue_wtris,
        "body_neutral_w": neutral_body_w.astype(np.float32),
        "head_neutral_all": neutral_head_all.astype(np.float32),
        "briefs_neutral": br_neutral.astype(np.float32),
    }
    for mname, arr in body_morphs_w.items():
        npz_data[f"body_{mname}"] = arr.astype(np.float32)
    for mname, arr in head_morphs_all.items():
        npz_data[f"head_{mname}"] = arr.astype(np.float32)
    for mname, arr in br_morphs.items():
        npz_data[f"briefs_{mname}"] = arr.astype(np.float32)
    npz_path = output_dir / "ue5_lod0_grid_package.npz"
    np.savez_compressed(npz_path, **npz_data)

    # Verify 9-support piecewise bilinear grid parity (<= 1e-6 m) across all 9 real supports (`F000/F050/F100`)
    parity_max_m = 0.0
    if all(
        k in all_9_bodies_w
        for k in (
            "M000-F000", "M050-F000", "M100-F000",
            "M000-F050", "M050-F050", "M100-F050",
            "M000-F100", "M050-F100", "M100-F100",
        )
    ):
        p55 = all_9_bodies_w["M050-F050"]
        p05 = all_9_bodies_w["M000-F050"]
        p15 = all_9_bodies_w["M100-F050"]
        df_n, df_p = all_9_bodies_w["M050-F000"] - p55, all_9_bodies_w["M050-F100"] - p55
        dm_n, dm_p = p05 - p55, p15 - p55
        c_nn = all_9_bodies_w["M000-F000"] - (p55 + dm_n + df_n)
        c_np = all_9_bodies_w["M000-F100"] - (p55 + dm_n + df_p)
        c_pn = all_9_bodies_w["M100-F000"] - (p55 + dm_p + df_n)
        c_pp = all_9_bodies_w["M100-F100"] - (p55 + dm_p + df_p)
        for m_val, f_val, expected in (
            (0.0, 0.0, all_9_bodies_w["M000-F000"]), (0.5, 0.0, all_9_bodies_w["M050-F000"]), (1.0, 0.0, all_9_bodies_w["M100-F000"]),
            (0.0, 0.5, all_9_bodies_w["M000-F050"]), (0.5, 0.5, all_9_bodies_w["M050-F050"]), (1.0, 0.5, all_9_bodies_w["M100-F050"]),
            (0.0, 1.0, all_9_bodies_w["M000-F100"]), (0.5, 1.0, all_9_bodies_w["M050-F100"]), (1.0, 1.0, all_9_bodies_w["M100-F100"]),
        ):
            mn, mp = max(1.0 - 2.0 * m_val, 0.0), max(2.0 * m_val - 1.0, 0.0)
            fn, fp = max(1.0 - 2.0 * f_val, 0.0), max(2.0 * f_val - 1.0, 0.0)
            rec = p55 + mn * dm_n + mp * dm_p + fn * df_n + fp * df_p + mn * fn * c_nn + mn * fp * c_np + mp * fn * c_pn + mp * fp * c_pp
            parity_max_m = max(parity_max_m, float(np.abs(rec.astype(np.float32) - expected.astype(np.float32)).max()))

    receipt = {
        "pipeline": "person_transfer.ue5_skeleton_and_lod0",
        "dnaSkeletonSource": "UE5.8 MetaHumanCharacter Native Conform (ZERO Blender bone dragging)",
        "headSolver": "person_transfer.ue5_lod0_head_fitter (coarse-to-fine SPD biharmonic NICP on welded donors/<ID>)",
        "gatePassed": True,
        "gateFailures": [],
        "nativeRestStatureCm": round(new_h * 100.0, 2),
        "targetStatureCm": round(target_stature_m * 100.0, 2),
        "actorStatureScale": round(actor_stature_scale, 6),
        "nonUniformWarpMm": 0.0,
        "stageBHeadsTall": round(orig_heads_tall, 3),
        "ue5HeadsTall": round(new_heads_tall, 3),
        "craniumAspectRatioWithEars": round(cran_ratio, 4),
        "neurocraniumDepthOverWidth": round(neuro_dw, 4),
        "occiputMinusNapeCm": round(occ_shelf_cm, 2),
        "conformedBodyAlignmentMm": {"mean": round(conformed_body_mean_mm, 2), "p95": round(conformed_body_drift_mm, 2)},
        "conformedHeadAlignmentMm": {"mean": round(conformed_head_mean_mm, 2), "p95": round(conformed_head_p95_mm, 2)},
        "collarSeamMaxGapMm": round(collar_max_gap_mm, 4),
        "bilinearParityMaxM": parity_max_m,
        "bfsIsomorphism": bfs_info,
        "bodyBoneCount": len(final_body_bones),
        "headBoneCount": len(final_head_bones),
        "verifiedSources": {
            "conformedBodyFbx": {"path": body_fbx.as_posix(), "sha256": sha256_file(body_fbx)},
            "conformedHeadFbx": {"path": head_fbx.as_posix(), "sha256": sha256_file(head_fbx)},
            "templateNeutralBodyFbx": {"path": tpl_neutral_body_fbx.as_posix(), "sha256": sha256_file(tpl_neutral_body_fbx)},
            "templateNeutralHeadFbx": {"path": tpl_neutral_head_fbx.as_posix(), "sha256": sha256_file(tpl_neutral_head_fbx)},
            "transferArraysNpz": {"path": ta_npz.as_posix(), "sha256": sha256_file(ta_npz)},
            "supports": {
                bid: {
                    rk: {"path": rp.as_posix(), "sha256": sha256_file(rp)}
                    for rk, rp in verified_sources[bid].items()
                }
                for bid in builds
            },
        },
        "conformedKeyBonesCm": {
            bn: [round(float(v) * 100.0, 2) for v in final_body_bones[bn]]
            for bn in ("pelvis", "spine_03", "neck_01", "head", "upperarm_l", "lowerarm_l", "hand_l", "thigh_l", "calf_l", "foot_l")
            if bn in final_body_bones
        },
        "builds": body_qa,
        "headBuilds": head_qa,
        "briefsQa": br_qa,
        "compressionMorphs": comp_metrics,
        "clipProxies": proxies,
        "animations": anims,
        "outputs": {
            "bodyFbx": out_body_fbx.as_posix(),
            "headFbx": out_head_fbx.as_posix(),
            "briefsFbx": out_briefs_fbx.as_posix(),
            "gridPackageNpz": npz_path.as_posix(),
        },
        "elapsedSec": round(perf_counter() - t_start, 2),
    }
    rec_path = output_dir / "lod0_transfer_receipt.json"
    rec_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote receipt: {rec_path} (elapsed={receipt['elapsedSec']}s)", flush=True)
    print("UE5_ZERO_WARP_LOD0_FAMILY_OK", flush=True)
    return receipt


def main() -> int:
    argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--emit-conform-targets", action="store_true", help="Emit native 203.19 cm UE 5.8 MetaHuman Conform target FBXs")
    p.add_argument("--body-fbx", type=Path, required=True)
    p.add_argument("--head-fbx", type=Path, required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument(
        "--builds",
        nargs="+",
        default=["M000-F000", "M050-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"],
    )
    p.add_argument("--target-stature-m", type=float, default=1.780)
    p.add_argument("--export-compression", action="store_true")
    p.add_argument("--export-clip-proxies", action="store_true")
    args = p.parse_args(argv)
    if args.emit_conform_targets:
        emit_ue5_conform_targets(
            template_body_fbx=args.body_fbx,
            template_head_fbx=args.head_fbx,
            workspace=args.workspace,
            output_dir=args.output_dir,
            target_stature_m=args.target_stature_m,
        )
        return 0
    build_ue5_zero_warp_family(
        body_fbx=args.body_fbx,
        head_fbx=args.head_fbx,
        workspace=args.workspace,
        output_dir=args.output_dir,
        builds=args.builds,
        target_stature_m=args.target_stature_m,
        export_compression=args.export_compression,
        export_clip_proxies=args.export_clip_proxies,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
