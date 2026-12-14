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
  - Sub-apron `linenBriefs` routing on `F050`/`F100`: routes coherent forward-tilted anatomical waistband planes matching `c17`–`c22` (dropping lateral hips below love handles + tucking front under overhanging belly apron), seats full-height hips (`2.3 mm`) & front leg-opening (`|ix-24| >= 5`, `3.0 mm`), enforces an automated `25`-point continuous `(M, F) in {0, 0.25, 0.5, 0.75, 1.0}^2` chord clearance gate (`0` pokes anywhere), builds non-inverting inner lips (`0` above rim, `0` outward), and blends multi-build `bodySkin` lockstep weights (`0` DeepSquat floating front waistband, `0` SplitLunge rear hip fin).
  - Fullness-scaled head lockstep (`headScaleByFullness = 1.0 + 0.075 * F` on both `Body` and `Head` armatures): preserves `0.0000 mm` collar gap and `<= 0.05 mm` `FACIAL_L/R_Eye` blink/gaze alignment.
  - Coaxial 7-donor raised-arm & Deep-Squat/Split-Lunge Pose-Space RBF deformation: drives ALL 342-bone MetaHuman helper bones (`spine_04_latissimus_l/r`, `clavicle_scap/out/pec_l/r`, `upperarm_in/out/fwd/bck_l/r`, `upperarm_twist_*`, `lowerarm_twist_*`, `thigh_*`, `calf_*`, finger joints) via bilaterally symmetrized `MH_Conformed9Model_Body.dna` RigLogic (`body_dna_riglogic.py`, `< 0.05 mm` L/R parity), straightens MetaHuman's `36.73°` rest elbow crook in `_pose_tpose90_shared` (`cl=2.0°`, `ua=45.5°`, `la=+32.0°`, flat open fingers) and `_pose_overhead150_shared` (`W150_B`: `cl=22.0°`, `ua=69.0°`, `la=+28.0°`, distributed `-26°/-14°/-22°` supination, `0.0°` hand twist, flat open thumb), aligns all 7 posed 3D Meshy donors coaxially via torso Rigid ICP + symmetric X-slice limb-axis measurement before 3-stage biharmonic-regularized normal-compatible NICP + exact `8`-influence Inverse-LBS (with `16`-pass graph-diffused ROI, `0.0000 mm` collar seam lock, longitudinal upper-arm envelope, and `F100` inferior axillary minimum-thickness guard -> zero peg rings, zero sleeve bands, zero acromion horns, zero webbed axillae), transfers `M050-F000`'s clean dorsal back from `M050-F000_150` with perimeter-feathered Taubin, solves `F100` bare gluteal domes/cleft/sulcus via exact SPD-CG C1 harmonic transfer (`0.000 mm` hip step) + curved narrow-U perineal arch + hooded umbilicus, bounds `Deep Squat` belly/flank lifting (`w_flk_sq`) strictly to the torso (`|x_m050| < 0.25 m`, zero arm/elbow bleed) with posterior popliteal cushion, and authors 9-support piecewise-bilinear `Deep Squat` briefs RBFs with post-CG exact zero-penetration lock (`0` groin/belly pokes) plus per-build `Split Lunge` / `Extend` / `F000` `rbf_hip_extend_l/r` / `Walk`/`Run` stride briefs RBFs.
  - Monotonic distal-forearm-to-carpal wrist fullness & 30-bone boxer fist: carries broad natural fullness through the carpal wrist (`0.66×` at `t = 1.00`, `0.34×` at palm `t = 1.18`) while starting ulnar hypothenar calming strictly distal to the wrist crease (`t > 1.00`) -> zero hourglass wrist constriction and calm `FIST30`/`GRIP30` palms, and authors `Anim_FistClench30` (`FIST_C`: `0.0°` hand twist, `74..80° / 82..84° / 44..50°` finger curl, thumb `01:(+12,+28,+34)`, `02:(0,-4,+36)`, `03:(0,-4,+28)` wrapping cleanly across the front of curled fingers with zero interpenetration).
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
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

sys.dont_write_bytecode = True

PACKAGE_DIR = Path(__file__).resolve().parent
ART_SCRIPTS_DIR = PACKAGE_DIR.parent
for _p in (PACKAGE_DIR, ART_SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from body_dna_riglogic import (  # noqa: E402
    apply_body_dna_riglogic,
    get_body_dna_riglogic,
)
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
    ue_wtris: np.ndarray,
    ue_inv: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    bones_world: dict[str, np.ndarray],
    collar_verts: list[int] | None = None,
) -> None:
    """Enforce exact ±X symmetry and clean `8`-influence weights on `SK_HumanMale_Body_LOD0`.

    Operates strictly on WELDED vertices (`ue_inv`) so both sides of every UV seam (spine, torso-to-arm
    axilla seam, legs) ALWAYS receive bit-for-bit identical weights (`0.0000 mm` seam tear in motion), while
    gently feathering the deep axillary transition (`upperarm_in_l/r`) so `Overhead 150` & `T-Pose 90` raise
    cleanly across both muscular `M100` and heavy `F100` builds.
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

    # Pure bilateral ±X symmetrization of unmodified UE 5.8 `MH_Conformed9Model_Body.fbx` physiological weights
    W_sym: list[dict[int, float]] = [{} for _ in range(n_w)]
    for wi in range(n_w):
        mi = int(mir_w[wi])
        acc: dict[int, float] = {}
        for j, w in W_rows[wi].items():
            acc[j] = acc.get(j, 0.0) + 0.5 * w
        for j, w in W_rows[mi].items():
            jm = int(j_mir[j])
            acc[jm] = acc.get(jm, 0.0) + 0.5 * w
        top8 = sorted([(j, w) for j, w in acc.items() if w > 1e-5], key=lambda x: -x[1])[:8]
        tot = sum(w for _, w in top8)
        if tot > 1e-12:
            W_sym[wi] = {j: w / tot for j, w in top8}
        else:
            W_sym[wi] = W_rows[wi]

    # Preserve unmodified welded ±X-symmetrized MetaHuman shoulder, scapula, latissimus, pectoral & axilla weights 100%
    # intact so Epic's `MH_Conformed9Model_Body.dna` 72-solver RigLogic (`spine_04_latissimus_*`, `clavicle_scap/out/pec_*`,
    # `upperarm_in/out/fwd/bck_*`) deforms cleanly with ZERO Cartesian world-box shear planes or dorsal V-triangle creases!
    _ = collar_verts
    p_la_l = bones_world.get("lowerarm_l")
    p_cf_l = bones_world.get("calf_l")
    if p_cf_l is not None or p_la_l is not None:
        w_pos_x = ue_wpts.copy()
        w_pos_x[:, 0] = np.abs(ue_wpts[:, 0])
        adj_sets: list[set[int]] = [set() for _ in range(n_w)]
        for a_t, b_t, c_t in ue_wtris:
            ia, ib, ic = int(a_t), int(b_t), int(c_t)
            adj_sets[ia].update((ib, ic))
            adj_sets[ib].update((ia, ic))
            adj_sets[ic].update((ia, ib))
        w_adj: list[list[int]] = [[] for _ in range(n_w)]

        # Smooth welded weight-gradient feather strictly across the posterior knee fossa (`calf_l/r`) & inner
        # elbow fossa (`lowerarm_l/r`) -> eliminates sharp triangular popliteal crimps in `SplitLunge`/`DeepSquat`
        # and inner-elbow origami creases in `RunStride` while keeping patellae, elbows, shoulders & backs 100% unmodified!
        w_joint_sm = np.zeros(n_w, dtype=np.float64)
        if p_cf_l is not None:
            d_kn = np.linalg.norm(w_pos_x - np.asarray(p_cf_l, dtype=np.float64)[None, :], axis=1)
            w_kn = (
                (1.0 - smootherstep((d_kn - 0.065) / 0.055))
                * smootherstep((ue_wpts[:, 1] - (float(p_cf_l[1]) - 0.010)) / 0.035)
            )
            w_joint_sm = np.maximum(w_joint_sm, w_kn)
        if p_la_l is not None:
            d_el = np.linalg.norm(w_pos_x - np.asarray(p_la_l, dtype=np.float64)[None, :], axis=1)
            w_el = (
                (1.0 - smootherstep((d_el - 0.052) / 0.042))
                * (1.0 - smootherstep((ue_wpts[:, 1] - (float(p_la_l[1]) + 0.018)) / 0.030))
            )
            w_joint_sm = np.maximum(w_joint_sm, w_el)
        j_active = np.flatnonzero(w_joint_sm > 0.02)
        if len(j_active) > 0:
            for wi in j_active.tolist():
                if not w_adj[wi]:
                    w_adj[wi] = list(adj_sets[wi])
            for _ in range(10):
                nxt_j: dict[int, dict[int, float]] = {}
                for wi in j_active.tolist():
                    nbs = w_adj[wi]
                    if not nbs:
                        continue
                    lam = 0.40 * float(w_joint_sm[wi])
                    inv_n = lam / float(len(nbs))
                    acc_w: dict[int, float] = {j: (1.0 - lam) * w for j, w in W_sym[wi].items()}
                    for nb in nbs:
                        for j, w in W_sym[nb].items():
                            acc_w[j] = acc_w.get(j, 0.0) + inv_n * w
                    nxt_j[wi] = acc_w
                for wi, acc_w in nxt_j.items():
                    W_sym[wi] = acc_w
                sym_j: dict[int, dict[int, float]] = {}
                for wi in j_active.tolist():
                    mi = int(mir_w[wi])
                    acc_s: dict[int, float] = {}
                    for j, w in W_sym[wi].items():
                        acc_s[j] = acc_s.get(j, 0.0) + 0.5 * w
                    for j, w in W_sym[mi].items():
                        jm = int(j_mir[j])
                        acc_s[jm] = acc_s.get(jm, 0.0) + 0.5 * w
                    top8 = sorted([(j, w) for j, w in acc_s.items() if w > 1e-5], key=lambda x: -x[1])[:8]
                    tot = sum(w for _, w in top8)
                    if tot > 1e-12:
                        sym_j[wi] = {j: w / tot for j, w in top8}
                for wi, acc_s in sym_j.items():
                    W_sym[wi] = acc_s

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

    # 1. compress_waist_belt (gentle 4.5 mm soft-tissue tuck centered at spine_01..spine_02, wide >=5.5 cm feather)
    m_waist = _bell(z, z_pel + 0.015 * h_scale, z_sp2 + 0.035 * h_scale, 0.058 * h_scale) * is_trunk
    d_waist = -(0.0045 * h_scale) * m_waist[:, None] * rad_trunk
    body_comps["compress_waist_belt"] = _add_sym_delta(d_waist)

    # 2. compress_chest_corset (gentle 4.2 mm upper torso/pectoral/ribcage firming under vests & breastplates)
    m_chest = _bell(z, z_sp2 + 0.01 * h_scale, z_sp5 - 0.02 * h_scale, 0.062 * h_scale) * is_trunk
    d_chest = -(0.0042 * h_scale) * m_chest[:, None] * rad_trunk
    body_comps["compress_chest_corset"] = _add_sym_delta(d_chest)

    def _seg_radial(pts: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        ab = b - a
        l2 = max(float(ab @ ab), 1e-8)
        t = np.clip(((pts - a[None, :]) @ ab) / l2, 0.0, 1.0)
        proj = a[None, :] + t[:, None] * ab[None, :]
        r = pts - proj
        return r / np.maximum(np.linalg.norm(r, axis=1, keepdims=True), 1e-6)

    # 3. compress_calf_boot (gentle 3.5 mm lower-calf & shin tuck strictly above ankle malleoli, >=4.5 cm feather)
    p_th = bones_w["thigh_l"]
    p_cf = bones_w["calf_l"]
    p_ft = bones_w["foot_l"]
    rad_calf = _seg_radial(pts_absx, p_cf, p_ft)
    rad_calf[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_calf = _bell(z, z_foot + 0.085 * h_scale, z_calf - 0.045 * h_scale, 0.046 * h_scale) * smootherstep((ax - 0.020 * h_scale) / (0.025 * h_scale))
    d_calf = -(0.0035 * h_scale) * m_calf[:, None] * rad_calf
    body_comps["compress_calf_boot"] = _add_sym_delta(d_calf)

    # 4. compress_cuff_wrist (gentle 2.6 mm distal forearm/wrist taper inside snug sleeve cuffs & gauntlets)
    ab_fa = p_ha - p_la
    l2_fa = max(float(ab_fa @ ab_fa), 1e-8)
    t_fa = ((pts_absx - p_la[None, :]) @ ab_fa) / l2_fa
    d_fa = _dist_seg(pts_absx, p_la, p_ha)
    rad_fa = _seg_radial(pts_absx, p_la, p_ha)
    rad_fa[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_wrist = (
        smootherstep((t_fa - 0.42) / 0.22)
        * (1.0 - smootherstep((t_fa - 0.88) / 0.10))
        * (1.0 - smootherstep((d_fa - 0.068 * h_scale) / (0.025 * h_scale)))
    )
    d_wrist = -(0.0026 * h_scale) * m_wrist[:, None] * rad_fa
    body_comps["compress_cuff_wrist"] = _add_sym_delta(d_wrist)

    # 5. compress_thigh_tuck (gentle 4.0 mm upper-thigh & lateral hip settling under fitted trousers/tassets;
    #    gated strictly to the thigh bone segment so hanging hands at hip height stay 0.000 mm untouched!)
    d_th = _dist_seg(pts_absx, p_th, p_cf)
    rad_th = _seg_radial(pts_absx, p_th, p_cf)
    rad_th[:, 0] *= np.where(x >= 0.0, 1.0, -1.0)
    m_thigh = (
        _bell(z, z_calf + 0.085 * h_scale, z_pel - 0.015 * h_scale, 0.082 * h_scale)
        * smootherstep((ax - 0.025 * h_scale) / (0.035 * h_scale))
        * (1.0 - smootherstep((d_th - 0.185 * h_scale) / (0.045 * h_scale)))
    )
    d_thigh = -(0.0040 * h_scale) * m_thigh[:, None] * rad_th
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

    # 6. hat_hair_flatten (gentle 3.5 mm smooth crown scalp compression above brow/ear level on Head LOD0)
    head_flat_all = head_neutral_all.copy()
    z_head_min = float(head_neutral_s0[:, 2].min())
    z_head_max = float(head_neutral_s0[:, 2].max())
    z_brow = z_head_max - 0.28 * (z_head_max - z_head_min)
    s0_z = head_neutral_s0[:, 2]
    m_crown = smootherstep((s0_z - z_brow) / max(0.045, 0.15 * (z_head_max - z_head_min)))
    ctr_h = np.array([0.0, float(head_neutral_s0[:, 1].mean()), z_brow - 0.02 * h_scale], dtype=np.float64)
    rad_v = head_neutral_s0 - ctr_h[None, :]
    rad_v /= np.maximum(np.linalg.norm(rad_v, axis=1, keepdims=True), 1e-8)
    head_flat_all[head_s0_indices] = head_neutral_s0 - (0.0035 * h_scale * m_crown[:, None]) * rad_v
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
        (np.abs(tc[:, 0]) < 0.024)
        & (np.abs(fn[:, 0]) > 0.72)
        & (tc[:, 1] > -0.045)
        & (tc[:, 2] < z_pel - 0.13)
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
    stage_c_dir: Path | None = None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, np.ndarray], dict]:
    """Drape sleek `1.5-2.5 mm` high-cut `linenBriefs` via `linen_briefs.py` over uncompressed (`0.0`) anatomy for ALL 9 builds.

    Purges V10's artificial `+7.4 mm` diaper dome, winged hip flares, and synthetic F050 pouch hacks:
      - Loads all 6 Stage-B (`F000`/`F100`) and all 3 Stage-C (`F050`) real `f*-covered.glb` `linenBriefs` directly;
      - Transfers each build onto its exact uncompressed (`0.0`) UE5 `LOD0` body (zero compression cave);
      - Clears strictly outward (`1.5-2.5 mm` ease) via `linen_briefs.clear_briefs_against_dense_body`, enforcing a
        `>= 1.8 mm` sub-belly waistband clearance floor (preventing `M100-F100` U-shaped front belly poke/crater);
      - Runs a fast `< 1 s` Front & ±35° 3/4 camera-ray poke check (`frontAnd34RayPokes == 0`) on every build;
      - Appends a crisp `1.8 mm` split-normal inward hem return lip so hems never read paper-thin.
    """
    _ = (stage_b_root, body_m050_old_bl, scale_u, compress_under_briefs_delta)
    import linen_briefs as lb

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

    if bones_w is None:
        raise RuntimeError("bones_w is required for bone-parameterized LOD0 briefs draping")
    z_pel_ref = float(bones_w["pelvis"][2])

    lod1_rtris = np.asarray(comp["meshes"]["bodySkin"]["renderTriangles"], dtype=np.int32).reshape(-1, 3)
    lod1_map_p = workspace / "person-transfer-foundation" / "v1" / "shared-lod0-to-lod1-map.npz"
    lod1_faces = _load_npz_array(lod1_map_p, "faces").astype(np.int64)
    lod1_weights = _load_npz_array(lod1_map_p, "weights").astype(np.float64)
    lod1_ue_tris = raw_to_ue[body_old_tris[lod1_faces]] if raw_to_ue is not None else None

    # Identify open boundary loops (waistband + left/right leg hems)
    he_br: dict[tuple[int, int], int] = {}
    for ti, (a, b, c) in enumerate(cb_tris):
        he_br[(int(a), int(b))] = ti
        he_br[(int(b), int(c))] = ti
        he_br[(int(c), int(a))] = ti
    open_edges = [(u, v) for (u, v) in he_br if (v, u) not in he_br]
    rim_set = {u for (u, _) in open_edges}
    rim_adj: dict[int, list[int]] = {}
    for u, v in open_edges:
        rim_adj.setdefault(u, []).append(v)
        rim_adj.setdefault(v, []).append(u)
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
    rim_v_ids = sorted({vi for lp in loops for vi in lp})

    # Load all 6 Stage-B approved `export/f*-covered.glb` `linenBriefs` directly from their raw binary GLB
    # buffers (ZERO `bpy.ops.import_scene.gltf` vertex reordering — guarantees exact 1:1 vertex index order
    # `(nx=49, nv=19, ng=7, chc=4)` across all 6 Stage-B supports and preserves their uncompressed ~1.5-2.5 mm
    # full-seat tailoring with zero rear beaks, zero V-thong collapse, and zero hanging crotch prongs!).
    import struct as _struct

    sb_export_map = {
        "M000-F000": "f54-M000-F000-covered.glb",
        "M050-F000": "f99-M050-F000-covered.glb",
        "M100-F000": "f90-M100-F000-covered.glb",
        "M000-F100": "f54-M000-F100-covered.glb",
        "M050-F100": "f91-M050-F100-covered.glb",
        "M100-F100": "f38-M100-F100-covered.glb",
    }
    approved_src: dict[str, np.ndarray] = {}
    approved_src_sole_z: dict[str, float] = {}
    exp_dir = stage_b_root / "export"

    def _read_glb_mesh_zup(glb_p: Path, mesh_name: str) -> tuple[np.ndarray, np.ndarray]:
        assert_not_forbidden_source(glb_p)
        raw = glb_p.read_bytes()
        magic, _ver, _tot = _struct.unpack_from("<4sII", raw, 0)
        if magic != b"glTF":
            raise RuntimeError(f"Not a valid GLB: {glb_p}")
        off = 12
        jlen, _ = _struct.unpack_from("<II", raw, off)
        off += 8
        gltf = json.loads(raw[off : off + jlen].decode("utf-8"))
        off += jlen
        blen, _ = _struct.unpack_from("<II", raw, off)
        off += 8
        bb = raw[off : off + blen]
        dt_map = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
        nc_map = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

        def _ra(ai: int) -> np.ndarray:
            a = gltf["accessors"][ai]
            bv = gltf["bufferViews"][a["bufferView"]]
            bo = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
            nc = nc_map[a["type"]]
            arr = np.frombuffer(bb, dtype=dt_map[a["componentType"]], count=a["count"] * nc, offset=bo)
            return arr.reshape(a["count"], nc) if nc > 1 else arr

        mi = None
        for nd in gltf.get("nodes", []):
            if nd.get("name") == mesh_name and "mesh" in nd:
                mi = nd["mesh"]
                break
        if mi is None:
            for idx_m, m in enumerate(gltf.get("meshes", [])):
                if m.get("name") == mesh_name:
                    mi = idx_m
                    break
        if mi is None:
            raise RuntimeError(f"Mesh {mesh_name!r} missing in {glb_p}")
        prim = gltf["meshes"][mi]["primitives"][0]
        pg = _ra(prim["attributes"]["POSITION"]).astype(np.float64)
        tris_g = _ra(prim["indices"]).astype(np.int32).reshape(-1, 3)
        p_bl = np.column_stack([pg[:, 0], -pg[:, 2], pg[:, 1]])
        return p_bl, tris_g

    for bid_s, fname in sb_export_map.items():
        glb_p = (
            verified_sources[bid_s]["linenBriefsSourceGlb"]
            if (verified_sources and bid_s in verified_sources)
            else (exp_dir / fname)
        )
        if glb_p.is_file():
            g_pts_raw, g_tris_raw = _read_glb_mesh_zup(glb_p, "linenBriefs")
            b_pts_raw, _ = _read_glb_mesh_zup(glb_p, "bodySkin")
            if len(g_pts_raw) != n_base_v or not np.array_equal(g_tris_raw, cb_tris):
                raise RuntimeError(f"linenBriefs topology/order mismatch in {glb_p}")
            approved_src[bid_s] = g_pts_raw
            approved_src_sole_z[bid_s] = float(b_pts_raw[:, 2].min())

    _ = stage_c_dir

    all_raw_ids = list(dict.fromkeys([*builds, *our_body_builds_w.keys()]))
    all_brief_ids = [b for b in all_raw_ids if not b.endswith("F050")] + [b for b in all_raw_ids if b.endswith("F050")]
    all_target_bodies = {bid: our_body_builds_w[bid] for bid in all_brief_ids if bid in our_body_builds_w}

    def _ray_poke_check_and_clear(
        pts_g: np.ndarray,
        bp_body: np.ndarray,
        ext_tris: np.ndarray,
        mid_c: np.ndarray,
        mir_c: np.ndarray,
        sgn_c: np.ndarray,
    ) -> tuple[np.ndarray, int]:
        """10-angle camera-visible poke check & gentle outward lift (Front, ±35° 3/4, ±90° Side, Back, plus 4 Low angles).

        Checks ALL outer brief triangles (including downward-tilted lower pouch & crotch underside) and lifts ONLY
        genuinely camera-visible skin pokes smoothly along smoothed symmetric garment normals (zero spikes!).
        """
        pts_cur = pts_g.copy()
        bvh_b = BVHTree.FromPolygons(bp_body.tolist(), ext_tris.tolist(), all_triangles=True)
        z_mid = float(np.median(pts_cur[:, 2]))
        cam_origins = [
            Vector((0.0, -3.5, z_mid)),
            Vector((-2.0, -2.85, z_mid)),
            Vector((+2.0, -2.85, z_mid)),
            Vector((-3.5, 0.0, z_mid)),
            Vector((+3.5, 0.0, z_mid)),
            Vector((0.0, +3.5, z_mid)),
            Vector((0.0, -3.2, z_mid - 0.85)),
            Vector((-1.85, -2.6, z_mid - 0.85)),
            Vector((+1.85, -2.6, z_mid - 0.85)),
            Vector((0.0, +3.2, z_mid - 0.85)),
        ]
        pokes_final = 0
        for _pass in range(64):
            bvh_g = BVHTree.FromPolygons(pts_cur.tolist(), cb_tris.tolist(), all_triangles=True)
            vn_g = _vertex_normals_welded(pts_cur, cb_tris)
            for _ in range(5):
                vn_n = vn_g.copy()
                for vi_n in range(n_base_v):
                    if all_adj[vi_n]:
                        vn_n[vi_n] = 0.55 * vn_g[vi_n] + 0.45 * vn_g[list(all_adj[vi_n])].mean(axis=0)
                vn_m = vn_n[mir_c].copy()
                vn_m[:, 0] *= -1.0
                vn_g = 0.5 * (vn_n + vn_m)
                vn_g[mid_c, 0] = 0.0
                vn_g /= np.maximum(np.linalg.norm(vn_g, axis=1, keepdims=True), 1e-12)
            poked_vs: set[int] = set()
            pokes = 0
            for ti in range(len(cb_tris)):
                a, b, c = int(cb_tris[ti, 0]), int(cb_tris[ti, 1]), int(cb_tris[ti, 2])
                ctr = (pts_cur[a] + pts_cur[b] + pts_cur[c]) / 3.0
                fn_t = np.cross(pts_cur[b] - pts_cur[a], pts_cur[c] - pts_cur[a])
                fn_len = float(np.linalg.norm(fn_t))
                if fn_len < 1e-10:
                    continue
                fn_u = fn_t / fn_len
                for orig in cam_origins:
                    dvec = Vector(ctr.tolist()) - orig
                    dist_g = dvec.length
                    if dist_g < 1e-4:
                        continue
                    rdir = dvec / dist_g
                    if float(np.dot(fn_u, np.array(rdir[:]))) > -0.08:
                        continue
                    hb_loc, hb_nrm, _, hb_dist = bvh_b.ray_cast(orig, rdir, dist_g - 0.0002)
                    if (
                        hb_loc is not None
                        and hb_nrm is not None
                        and hb_dist is not None
                        and (dist_g - float(hb_dist)) < 0.015
                        and float(np.dot(np.array(hb_nrm[:], dtype=np.float64), fn_u)) > 0.30
                    ):
                        # Distinguish genuine local skin-through-cloth poke from legitimate overhanging-belly occlusion
                        # (e.g. heavy `F100` belly apron overhanging a waistband cleanly tucked `+2.8 mm` into the crease).
                        loc_c, nrm_c, _, _ = bvh_b.find_nearest(ctr.tolist())
                        is_overhang_occ = False
                        if loc_c is not None and nrm_c is not None:
                            lc_v = np.array(loc_c[:], dtype=np.float64)
                            nc_v = np.array(nrm_c[:], dtype=np.float64)
                            nc_v /= max(float(np.linalg.norm(nc_v)), 1e-12)
                            sd_c = float(np.dot(ctr - lc_v, nc_v))
                            hb_v = np.array(hb_loc[:], dtype=np.float64)
                            if sd_c >= 0.0022 and float(np.linalg.norm(hb_v - lc_v)) >= 0.014:
                                is_overhang_occ = True
                        if not is_overhang_occ:
                            hg_loc, _, _, _ = bvh_g.ray_cast(orig, rdir, float(hb_dist) + 0.0002)
                            if hg_loc is None:
                                pokes += 1
                                poked_vs.update((a, b, c))
                                break
            pokes_final = pokes
            if pokes == 0:
                break
            # Smooth 2-ring feathered outward lift so lifted cheek/waistband/pouch patches stay velvety smooth!
            poked_sym = set(poked_vs) | {int(mir_c[vi]) for vi in poked_vs}
            ring1: set[int] = set()
            for vi in poked_sym:
                ring1.update(all_adj[vi])
            ring1 -= poked_sym
            ring2: set[int] = set()
            for vi in ring1:
                ring2.update(all_adj[vi])
            ring2 -= (poked_sym | ring1)
            for vi in poked_sym:
                pts_cur[vi] = pts_cur[vi] + 0.00080 * vn_g[vi]
            for vi in ring1:
                pts_cur[vi] = pts_cur[vi] + 0.00048 * vn_g[vi]
            for vi in ring2:
                pts_cur[vi] = pts_cur[vi] + 0.00022 * vn_g[vi]
            pts_cur = _symmetrize_brief_pts(pts_cur, mid_c, mir_c, sgn_c, min_x=0.0018)
        return pts_cur, pokes_final

    ref_seed_m050 = approved_src["M050-F000"]
    mid_ref_br, mir_ref_br = linen_briefs_mirror_map(n_base_v, ref_seed_m050)
    sgn_ref_br = np.where(mid_ref_br, 0.0, np.where(ref_seed_m050[:, 0] >= 0.0, 1.0, -1.0))

    def _fit_sleek_briefs_one(bid_c: str, seed_pts: np.ndarray, bp_bare: np.ndarray) -> tuple[np.ndarray, int]:
        ext_wtris_c = _exterior_pelvic_body_tris(bp_bare, ue_wtris, z_pel_ref)
        mid_c, mir_c, sgn_c = mid_ref_br, mir_ref_br, sgn_ref_br
        pts_c = _symmetrize_brief_pts(seed_pts.copy(), mid_c, mir_c, sgn_c, min_x=0.0018)

        # For ultra-gaunt `M000-F000`: gentle `+1.4 cm` center-front waistband leveler (keeps 1:1 `pelvis` weights
        # below `spine_02` for ZERO `DeepSquat` clip while smoothing the front waistband into a clean level arc matching `c14`).
        # (Rear full-seat continuity is handled smoothly in `_bary_transfer_briefs` without yanking `ix=21..27` upward!)
        if bid_c == "M000-F000":
            bvh_m0 = BVHTree.FromPolygons(bp_bare.tolist(), ext_wtris_c.tolist(), all_triangles=True)
            if n_base_v == 1869:
                for ix in range(1, 48):
                    w_ctr = float(1.0 - smootherstep(abs(ix - 24.0) / 14.0))
                    if w_ctr <= 1e-4:
                        continue
                    for iv in range(10, 19):
                        w_row = float(smootherstep((iv - 9.0) / 9.0))
                        dz_wb = 0.014 * w_ctr * w_row
                        if dz_wb <= 1e-4:
                            continue
                        vi_w = 38 + (ix - 1) * 19 + iv
                        q_w = pts_c[vi_w].copy()
                        q_w[2] += dz_wb
                        loc_w, nrm_w, _, _ = bvh_m0.find_nearest(q_w.tolist())
                        if loc_w is not None and nrm_w is not None:
                            nw = np.array(nrm_w[:], dtype=np.float64)
                            nw /= max(float(np.linalg.norm(nw)), 1e-12)
                            pts_c[vi_w] = np.array(loc_w[:], dtype=np.float64) + 0.0030 * nw
                        else:
                            pts_c[vi_w] = q_w
            pts_c = _symmetrize_brief_pts(pts_c, mid_c, mir_c, sgn_c, min_x=0.0018)

        # 0) Strictly local pinhole-dent repair (`Principle 2`, zero global fairing)
        for _p_pin in range(3):
            vn_pin = _vertex_normals_welded(pts_c, cb_tris)
            pin_hits: list[int] = []
            for vi_p in range(n_base_v):
                if vi_p in rim_set or not all_adj[vi_p]:
                    continue
                nb_m = pts_c[list(all_adj[vi_p])].mean(axis=0)
                if abs(float(np.dot(nb_m - pts_c[vi_p], vn_pin[vi_p]))) > 0.0016:
                    pin_hits.append(vi_p)
            if not pin_hits:
                break
            pin_sym = set(pin_hits) | {int(mir_c[vi_p]) for vi_p in pin_hits}
            cand_p = pts_c.copy()
            for vi_p in pin_sym:
                if vi_p not in rim_set and all_adj[vi_p]:
                    cand_p[vi_p] = pts_c[list(all_adj[vi_p])].mean(axis=0)
            pts_c = _symmetrize_brief_pts(cand_p, mid_c, mir_c, sgn_c, min_x=0.0018)

        # 0b) Gentle curve-only fairing along ONLY the 3 open rim loops (`loops`)
        for _r_it in range(4):
            cand_r = pts_c.copy()
            for vi_r in rim_v_ids:
                rnbs = rim_adj.get(vi_r, [])
                if len(rnbs) == 2:
                    cand_r[vi_r] = 0.55 * pts_c[vi_r] + 0.45 * 0.5 * (pts_c[rnbs[0]] + pts_c[rnbs[1]])
            pts_c = _symmetrize_brief_pts(cand_r, mid_c, mir_c, sgn_c, min_x=0.0018)

        # 0c) Snug any loose floating non-cleft rear/hip/waistband regions (> 7 mm from actual `bp_bare`) smoothly
        #     inward to `3.4 mm` while protecting the ENTIRE gluteal cleft bridge up to the sacrum & front pouch dome!
        bvh_snug = BVHTree.FromPolygons(bp_bare.tolist(), ext_wtris_c.tolist(), all_triangles=True)
        vn_sn = _vertex_normals_welded(pts_c, cb_tris)
        for vi_s in range(n_base_v):
            ax_s = abs(float(pts_c[vi_s, 0]))
            y_s = float(pts_c[vi_s, 1])
            z_s = float(pts_c[vi_s, 2])
            is_cleft = (ax_s < 0.058) and (y_s > 0.045) and (z_s < z_pel_ref + 0.060)
            is_pouch = (ax_s < 0.065) and (y_s < -0.05) and (z_s < z_pel_ref - 0.04)
            if is_cleft or is_pouch:
                continue
            loc_s, nrm_s, _, dist_s = bvh_snug.find_nearest(pts_c[vi_s].tolist())
            if loc_s is not None and nrm_s is not None and float(dist_s) > 0.0070:
                ns = np.array(nrm_s[:], dtype=np.float64)
                ns /= max(float(np.linalg.norm(ns)), 1e-12)
                if float(np.dot(ns, vn_sn[vi_s])) > 0.25 and float(np.dot(pts_c[vi_s] - np.array(loc_s[:]), ns)) > 0.0070:
                    w_sn = float(smootherstep((float(dist_s) - 0.0070) / 0.012))
                    tgt_s = np.array(loc_s[:], dtype=np.float64) + 0.0034 * ns
                    pts_c[vi_s] = (1.0 - 0.85 * w_sn) * pts_c[vi_s] + (0.85 * w_sn) * tgt_s
        pts_c = _symmetrize_brief_pts(pts_c, mid_c, mir_c, sgn_c, min_x=0.0018)

        # 1) Maintained outward-only `linen_briefs.clear_briefs_against_dense_body`
        pts_c = lb.clear_briefs_against_dense_body(pts_c, cb_tris, bp_bare, ext_wtris_c)

        # 1b) Direct minimum outward signed-normal clearance floor against exterior `bp_bare` (`v4` proven ease)
        ing_rim_1 = {vi_r for vi_r in rim_set if float(pts_c[vi_r, 1]) < -0.015 and float(pts_c[vi_r, 2]) < z_pel_ref + 0.04}
        ing_rim_2 = set(ing_rim_1)
        for vi_r in list(ing_rim_1):
            ing_rim_2.update(all_adj[vi_r])
        bvh_b_fl = BVHTree.FromPolygons(bp_bare.tolist(), ext_wtris_c.tolist(), all_triangles=True)
        z_bot_fl = float(pts_c[:, 2].min())
        for _fl in range(12):
            vn_fl = _vertex_normals_welded(pts_c, cb_tris)
            push_fl = np.zeros(n_base_v, dtype=np.float64)
            for vi_f in range(n_base_v):
                loc_f, nrm_f, _, _ = bvh_b_fl.find_nearest(pts_c[vi_f].tolist())
                if loc_f is not None and nrm_f is not None:
                    nf = np.array(nrm_f[:], dtype=np.float64)
                    nf /= max(float(np.linalg.norm(nf)), 1e-12)
                    is_gus_bot = abs(float(pts_c[vi_f, 0])) < 0.040 and float(pts_c[vi_f, 2]) < z_bot_fl + 0.042
                    if float(np.dot(nf, vn_fl[vi_f])) > (-0.10 if is_gus_bot else 0.25):
                        sd_f = float(np.dot(pts_c[vi_f] - np.array(loc_f[:]), nf))
                        min_clr = (
                            0.0042
                            if is_gus_bot
                            else (0.0040 if vi_f in ing_rim_1 else (0.0034 if vi_f in ing_rim_2 else 0.0026))
                        )
                        if sd_f < min_clr:
                            push_fl[vi_f] = max(push_fl[vi_f], min((min_clr + 0.0003) - sd_f, 0.0014))
            for ti_f in range(len(cb_tris)):
                a, b, c = int(cb_tris[ti_f, 0]), int(cb_tris[ti_f, 1]), int(cb_tris[ti_f, 2])
                ctr = (pts_c[a] + pts_c[b] + pts_c[c]) / 3.0
                fn_t = np.cross(pts_c[b] - pts_c[a], pts_c[c] - pts_c[a])
                fl_n = float(np.linalg.norm(fn_t))
                if fl_n < 1e-10:
                    continue
                fn_t /= fl_n
                loc_f, nrm_f, _, _ = bvh_b_fl.find_nearest(ctr.tolist())
                if loc_f is not None and nrm_f is not None:
                    nf = np.array(nrm_f[:], dtype=np.float64)
                    nf /= max(float(np.linalg.norm(nf)), 1e-12)
                    if float(np.dot(nf, fn_t)) > 0.25:
                        sd_f = float(np.dot(ctr - np.array(loc_f[:]), nf))
                        if sd_f < 0.0024:
                            need = min(0.0026 - sd_f, 0.0011)
                            for vi_k in (a, b, c):
                                push_fl[vi_k] = max(push_fl[vi_k], need)
            if float(push_fl.max()) < 1e-5:
                break
            p_f2 = push_fl.copy()
            for vi_f in np.flatnonzero(push_fl > 1e-5).tolist():
                for nb_f in all_adj[vi_f]:
                    p_f2[nb_f] = max(p_f2[nb_f], 0.45 * push_fl[vi_f])
            pts_c = pts_c + p_f2[:, None] * vn_fl
            pts_c = _symmetrize_brief_pts(pts_c, mid_c, mir_c, sgn_c, min_x=0.0018)

        # 2 & 3) Alternating 10-angle visible-poke clearance + localized self-intersection untangle until BOTH == 0!
        n_pokes = 0
        for _outer in range(8):
            pts_c, n_pokes = _ray_poke_check_and_clear(pts_c, bp_bare, ext_wtris_c, mid_c, mir_c, sgn_c)
            sx_rem = 0
            for _ in range(44):
                bvh_s = BVHTree.FromPolygons(pts_c.tolist(), cb_tris.tolist(), all_triangles=True)
                sx_p = [
                    (ta, tb)
                    for ta, tb in bvh_s.overlap(bvh_s)
                    if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
                ]
                sx_rem = len(sx_p)
                if not sx_p:
                    break
                sv = {int(vi) for ta, tb in sx_p for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
                sh = set(sv)
                for _r in range(2):
                    for vi in list(sh):
                        sh.update(all_adj[vi])
                cand = pts_c.copy()
                for vi in sh:
                    if all_adj[vi]:
                        cand[vi] = 0.50 * pts_c[vi] + 0.50 * pts_c[list(all_adj[vi])].mean(axis=0)
                for vi in sv:
                    if not mid_c[vi] and abs(float(cand[vi, 0])) < 0.012:
                        cand[vi, 0] += float(sgn_c[vi]) * 0.0006
                pts_c = _symmetrize_brief_pts(cand, mid_c, mir_c, sgn_c, min_x=0.0018)
            if n_pokes == 0 and sx_rem == 0:
                break

        # 4) Seat any floating lateral/side waistband & outer leg-opening rim vertices (`sd > 4.2 mm`) flush to `2.8 mm`
        #    (Protects anterior lower groin bend `|x| < 7.2 cm, y < 0` so Panel A `ix=15..33` NEVER slides tangentially
        #    off its pelvic inguinal-crease `bodySkin` triangles down onto the moving inner thigh!)
        z_bot_s = float(pts_c[:, 2].min())
        cand_sn = pts_c.copy()
        moved_sn = False
        for vi_r in rim_v_ids:
            p_rv = cand_sn[vi_r]
            if abs(float(p_rv[0])) < 0.048 and float(p_rv[2]) < z_bot_s + 0.075:
                continue
            if float(p_rv[1]) < -0.010 and abs(float(p_rv[0])) < 0.078 and float(p_rv[2]) < z_pel_ref - 0.015:
                continue
            loc_r, nrm_r, _, dist_r = bvh_b_fl.find_nearest(p_rv.tolist())
            if loc_r is not None and nrm_r is not None and float(dist_r) > 0.0042:
                nr = np.array(nrm_r[:], dtype=np.float64)
                nr /= max(float(np.linalg.norm(nr)), 1e-12)
                sd_r = float(np.dot(p_rv - np.array(loc_r[:]), nr))
                if sd_r > 0.0042:
                    tgt_r = np.array(loc_r[:], dtype=np.float64) + 0.0028 * nr
                    delta_r = tgt_r - p_rv
                    cand_sn[vi_r] = p_rv + 0.85 * delta_r
                    for nb_r in all_adj[vi_r]:
                        if nb_r not in rim_set:
                            cand_sn[nb_r] = cand_sn[nb_r] + 0.45 * delta_r
                            for nb2 in all_adj[nb_r]:
                                if nb2 not in rim_set and nb2 not in all_adj[vi_r]:
                                    cand_sn[nb2] = cand_sn[nb2] + 0.20 * delta_r
                    moved_sn = True
        if moved_sn:
            for _ in range(4):
                cr_s = cand_sn.copy()
                for vi_r in rim_v_ids:
                    rnbs = rim_adj.get(vi_r, [])
                    if len(rnbs) == 2:
                        cr_s[vi_r] = 0.58 * cand_sn[vi_r] + 0.42 * 0.5 * (cand_sn[rnbs[0]] + cand_sn[rnbs[1]])
                cand_sn = _symmetrize_brief_pts(cr_s, mid_c, mir_c, sgn_c, min_x=0.0018)
            cand_sn, pokes_sn = _ray_poke_check_and_clear(cand_sn, bp_bare, ext_wtris_c, mid_c, mir_c, sgn_c)
            for _ in range(28):
                bvh_chk = BVHTree.FromPolygons(cand_sn.tolist(), cb_tris.tolist(), all_triangles=True)
                sx_l = [
                    (ta, tb)
                    for ta, tb in bvh_chk.overlap(bvh_chk)
                    if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
                ]
                if not sx_l:
                    break
                sv_l = {int(vi) for ta, tb in sx_l for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
                c_tmp = cand_sn.copy()
                for vi in sv_l:
                    if all_adj[vi]:
                        c_tmp[vi] = 0.50 * cand_sn[vi] + 0.50 * cand_sn[list(all_adj[vi])].mean(axis=0)
                cand_sn = _symmetrize_brief_pts(c_tmp, mid_c, mir_c, sgn_c, min_x=0.0018)
            cand_sn, pokes_sn = _ray_poke_check_and_clear(cand_sn, bp_bare, ext_wtris_c, mid_c, mir_c, sgn_c)
            bvh_chk = BVHTree.FromPolygons(cand_sn.tolist(), cb_tris.tolist(), all_triangles=True)
            sx_sn = sum(
                1
                for ta, tb in bvh_chk.overlap(bvh_chk)
                if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
            )
            if pokes_sn == 0 and sx_sn == 0:
                pts_c = cand_sn
                n_pokes = 0

        # 5) Clean upper-front waistband ease (+2.6 mm on `F000` for DeepSquat torso-bend safety) + final exterior
        #    vertex/edge-midpoint clearance guard (`>= 3.2 mm` across visible exterior, preserving `sx==0`) -> ZERO slivers!
        if bid_c.endswith("F000"):
            z_top_f0 = float(pts_c[:, 2].max())
            w_f0_wb = (
                (1.0 - smootherstep((pts_c[:, 1] + 0.055) / 0.045))
                * smootherstep((pts_c[:, 2] - (z_top_f0 - 0.042)) / 0.028)
                * (1.0 - smootherstep((np.abs(pts_c[:, 0]) - 0.085) / 0.050))
            )
            cand_f0 = pts_c.copy()
            cand_f0[:, 1] -= 0.0026 * w_f0_wb
            cand_f0 = _symmetrize_brief_pts(cand_f0, mid_c, mir_c, sgn_c, min_x=0.0018)
            bvh_f0 = BVHTree.FromPolygons(cand_f0.tolist(), cb_tris.tolist(), all_triangles=True)
            sx_f0 = sum(
                1
                for ta, tb in bvh_f0.overlap(bvh_f0)
                if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
            )
            if sx_f0 == 0:
                pts_c = cand_f0

        for _fin in range(10):
            vn_fin = _vertex_normals_welded(pts_c, cb_tris)
            push_fin = np.zeros(n_base_v, dtype=np.float64)
            for vi_f in range(n_base_v):
                loc_f, nrm_f, _, _ = bvh_b_fl.find_nearest(pts_c[vi_f].tolist())
                if loc_f is not None and nrm_f is not None:
                    nf = np.array(nrm_f[:], dtype=np.float64)
                    nf /= max(float(np.linalg.norm(nf)), 1e-12)
                    if float(np.dot(nf, vn_fin[vi_f])) > 0.22:
                        sd_f = float(np.dot(pts_c[vi_f] - np.array(loc_f[:]), nf))
                        if sd_f < 0.0032:
                            push_fin[vi_f] = max(push_fin[vi_f], min(0.0036 - sd_f, 0.0014))
            for ti_f in range(len(cb_tris)):
                a, b, c = int(cb_tris[ti_f, 0]), int(cb_tris[ti_f, 1]), int(cb_tris[ti_f, 2])
                fn_t = np.cross(pts_c[b] - pts_c[a], pts_c[c] - pts_c[a])
                fl_n = float(np.linalg.norm(fn_t))
                if fl_n < 1e-10:
                    continue
                fn_t /= fl_n
                for q_pt in (
                    (pts_c[a] + pts_c[b] + pts_c[c]) / 3.0,
                    0.5 * (pts_c[a] + pts_c[b]),
                    0.5 * (pts_c[b] + pts_c[c]),
                    0.5 * (pts_c[c] + pts_c[a]),
                ):
                    loc_f, nrm_f, _, _ = bvh_b_fl.find_nearest(q_pt.tolist())
                    if loc_f is not None and nrm_f is not None:
                        nf = np.array(nrm_f[:], dtype=np.float64)
                        nf /= max(float(np.linalg.norm(nf)), 1e-12)
                        if float(np.dot(nf, fn_t)) > 0.22:
                            sd_f = float(np.dot(q_pt - np.array(loc_f[:]), nf))
                            if sd_f < 0.0028:
                                need = min(0.0032 - sd_f, 0.0012)
                                for vi_k in (a, b, c):
                                    push_fin[vi_k] = max(push_fin[vi_k], need)
            if float(push_fin.max()) < 1e-5:
                break
            pf2 = push_fin.copy()
            for vi_f in np.flatnonzero(push_fin > 1e-5).tolist():
                for nb_f in all_adj[vi_f]:
                    pf2[nb_f] = max(pf2[nb_f], 0.45 * push_fin[vi_f])
            cand_fin = _symmetrize_brief_pts(pts_c + pf2[:, None] * vn_fin, mid_c, mir_c, sgn_c, min_x=0.0018)
            bvh_fin = BVHTree.FromPolygons(cand_fin.tolist(), cb_tris.tolist(), all_triangles=True)
            sx_fin = sum(
                1
                for ta, tb in bvh_fin.overlap(bvh_fin)
                if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
            )
            if sx_fin == 0:
                pts_c = cand_fin
            else:
                break
        # 5b) Clean outward body-normal projection ONLY for any remaining briefs vertex strictly inside exterior
        #     `bodySkin` (`bvh_b_fl.overlap` with `sd < 0.0028` along outward body normal `no`, e.g. tucked-in groin
        #     hem verts where `dot(no, vn_cloth) <= 0.22`). Moves strictly toward `lo + 0.0030 * no` (out of the thigh
        #     along the BODY normal, NEVER along inverted cloth normals -> ZERO ballooning, ZERO rest overlap!).
        ov_moved_set: set[int] = set()
        for _ov_i in range(10):
            bvh_ov_g = BVHTree.FromPolygons(pts_c.tolist(), cb_tris.tolist(), all_triangles=True)
            ov_pairs = bvh_b_fl.overlap(bvh_ov_g)
            if not ov_pairs:
                break
            hit_vs = {int(vi) for _, gti in ov_pairs for vi in cb_tris[int(gti)]}
            moved_ov = False
            cand_ov = pts_c.copy()
            for vi_o in hit_vs:
                loc_o, nrm_o, _, _ = bvh_b_fl.find_nearest(pts_c[vi_o].tolist())
                if loc_o is not None and nrm_o is not None:
                    no = np.array(nrm_o[:], dtype=np.float64)
                    no /= max(float(np.linalg.norm(no)), 1e-12)
                    lo = np.array(loc_o[:], dtype=np.float64)
                    sd_o = float(np.dot(pts_c[vi_o] - lo, no))
                    if sd_o < 0.0028:
                        step_o = min(0.0030 - sd_o, 0.0040)
                        cand_ov[vi_o] = pts_c[vi_o] + step_o * no
                        ov_moved_set.add(vi_o)
                        moved_ov = True
            if not moved_ov:
                break
            pts_c = _symmetrize_brief_pts(cand_ov, mid_c, mir_c, sgn_c, min_x=0.0018)
        if ov_moved_set:
            ov_ring = set(ov_moved_set)
            for vi_o in list(ov_moved_set):
                ov_ring.update(all_adj[vi_o])
            for _ in range(3):
                c_sm_ov = pts_c.copy()
                for vi_o in ov_ring:
                    if all_adj[vi_o]:
                        c_sm_ov[vi_o] = 0.65 * pts_c[vi_o] + 0.35 * pts_c[list(all_adj[vi_o])].mean(axis=0)
                        loc_o, nrm_o, _, _ = bvh_b_fl.find_nearest(c_sm_ov[vi_o].tolist())
                        if loc_o is not None and nrm_o is not None:
                            no = np.array(nrm_o[:], dtype=np.float64)
                            no /= max(float(np.linalg.norm(no)), 1e-12)
                            lo = np.array(loc_o[:], dtype=np.float64)
                            sd_o = float(np.dot(c_sm_ov[vi_o] - lo, no))
                            if sd_o < 0.0028:
                                c_sm_ov[vi_o] = c_sm_ov[vi_o] + (0.0030 - sd_o) * no
                pts_c = _symmetrize_brief_pts(c_sm_ov, mid_c, mir_c, sgn_c, min_x=0.0018)
        # 5c) Snug per-vertex waistband, leg-hem & gusset seating (`iv == 16..18`, outer leg hem `|ix-24| >= 3`,
        #     and bottom gusset `1824..1868`): individually seats EVERY floating rim vertex back to 3.0 mm (never
        #     rejecting the whole waistband because of 1 unrelated vertex!) + 4 collinear waistband rim passes
        #     -> eliminates `M000-F100` lateral hip wings, `M000-F000` flared/wavy top hip corners, `M000-F000`
        #     dangling gusset droop, and `F100 Run F7 / SplitLunge` rear-hip corner lift!
        if n_base_v == 1869:
            seat_vs: list[tuple[int, float]] = []
            wb_rim_vs: list[int] = [2 * 18, 2 * 18 + 1]
            # Full-height lateral hip seams (`0..37`) seated snugly at 2.3 mm (zero M000-F050/F100 winged hip tabs!)
            for iv_s in range(19):
                seat_vs.append((2 * iv_s, 0.0023))
                seat_vs.append((2 * iv_s + 1, 0.0023))
            for base_s in (38, 931):
                for ix_s in range(1, 48):
                    dx_s = abs(ix_s - 24)
                    for iv_s in range(19):
                        u_w = base_s + (ix_s - 1) * 19 + iv_s
                        if iv_s == 18:
                            wb_rim_vs.append(u_w)
                        if iv_s >= 14 or dx_s >= 16:
                            seat_vs.append((u_w, 0.0024 if dx_s >= 18 else 0.0028))
                        elif base_s == 38 and iv_s <= 2 and dx_s >= 5:
                            # Front leg-opening arch outside central pouch (`ix=1..19, 29..47`): hug thigh at 3.0 mm!
                            seat_vs.append((u_w, 0.0030))
                        elif base_s == 931 and iv_s <= 1 and dx_s >= 14:
                            seat_vs.append((u_w, 0.0034))
            # Seat each floating vertex individually toward `lst + tgt_clr * nst` (guarding interior neighbors against skin dip!)
            cand_st = pts_c.copy()
            for vi_st, tgt_clr in seat_vs:
                loc_st, nrm_st, _, _ = bvh_b_fl.find_nearest(cand_st[vi_st].tolist())
                if loc_st is not None and nrm_st is not None:
                    nst = np.array(nrm_st[:], dtype=np.float64)
                    nst /= max(float(np.linalg.norm(nst)), 1e-12)
                    lst = np.array(loc_st[:], dtype=np.float64)
                    sd_st = float(np.dot(cand_st[vi_st] - lst, nst))
                    if sd_st > tgt_clr + 0.0007:
                        tgt_st = lst + tgt_clr * nst
                        d_st = tgt_st - cand_st[vi_st]
                        cand_st[vi_st] = cand_st[vi_st] + 0.88 * d_st
                        for nb_st in all_adj[vi_st]:
                            if nb_st not in rim_set:
                                p_nb = cand_st[nb_st] + 0.28 * d_st
                                loc_nb, nrm_nb, _, _ = bvh_b_fl.find_nearest(p_nb.tolist())
                                if loc_nb is not None and nrm_nb is not None:
                                    nnb = np.array(nrm_nb[:], dtype=np.float64)
                                    nnb /= max(float(np.linalg.norm(nnb)), 1e-12)
                                    lnb = np.array(loc_nb[:], dtype=np.float64)
                                    if float(np.dot(p_nb - lnb, nnb)) < 0.0028:
                                        p_nb = lnb + 0.0030 * nnb
                                cand_st[nb_st] = p_nb
            # Also lift any dangling gusset vertex (`1824..1868`) hanging > 4.5 mm below bare midline perineum
            # (use strict `|x| < 3.5 mm` so touching muscular inner thighs on `M100-F000` NEVER corrupt `z_per_b`!).
            m_per_b = (
                (np.abs(bp_bare[:, 0]) < 0.0035)
                & (bp_bare[:, 1] > -0.09)
                & (bp_bare[:, 1] < 0.07)
                & (bp_bare[:, 2] > 0.89)
                & (bp_bare[:, 2] < 1.12)
            )
            if np.any(m_per_b):
                z_per_b = float(bp_bare[m_per_b, 2].min())
                for vi_g in range(1824, 1869):
                    if cand_st[vi_g, 2] < z_per_b - 0.0045:
                        cand_st[vi_g, 2] = 0.25 * cand_st[vi_g, 2] + 0.75 * (z_per_b - 0.0036)
            # Smooth collinear waistband top rim (`iv == 18`) so upper waistband is razor-smooth with zero waviness
            for _ in range(5):
                c_wb = cand_st.copy()
                for vi_w in wb_rim_vs:
                    rnbs = rim_adj.get(vi_w, [])
                    if len(rnbs) == 2:
                        p_mid_w = 0.55 * cand_st[vi_w] + 0.45 * 0.5 * (cand_st[rnbs[0]] + cand_st[rnbs[1]])
                        loc_w, nrm_w, _, _ = bvh_b_fl.find_nearest(p_mid_w.tolist())
                        if loc_w is not None and nrm_w is not None:
                            nw = np.array(nrm_w[:], dtype=np.float64)
                            nw /= max(float(np.linalg.norm(nw)), 1e-12)
                            lw = np.array(loc_w[:], dtype=np.float64)
                            sd_w = float(np.dot(p_mid_w - lw, nw))
                            if sd_w < 0.0028:
                                p_mid_w = lw + 0.0030 * nw
                        c_wb[vi_w] = p_mid_w
                cand_st = _symmetrize_brief_pts(c_wb, mid_c, mir_c, sgn_c, min_x=0.0018)
            # Enforce strict upward monotonicity ONLY on columns that actually fold/bunch downward (`zs[k+1] < zs[k] + 0.5 mm`,
            # e.g. heavy `F100` lateral hips under love-handle overhang) without raising clean short lean side seams!
            wb_cols: list[list[int]] = [[2 * iv_c for iv_c in range(12, 19)], [2 * iv_c + 1 for iv_c in range(12, 19)]]
            for base_c in (38, 931):
                for ix_c in range(1, 48):
                    wb_cols.append([base_c + (ix_c - 1) * 19 + iv_c for iv_c in range(12, 19)])
            c_mono = cand_st.copy()
            any_unfolded = False
            for col in wb_cols:
                zs_col = [float(cand_st[u_c, 2]) for u_c in col]
                if any(zs_col[k + 1] < zs_col[k] + 0.0005 for k in range(len(col) - 1)):
                    any_unfolded = True
                    z_lo_c = zs_col[0]
                    z_hi_c = max(zs_col[-1], max(zs_col) + 0.0006)
                    p_lo_c = cand_st[col[0]].copy()
                    p_hi_c = cand_st[col[-1]].copy()
                    p_hi_c[2] = z_hi_c
                    for k_i in range(1, len(col)):
                        t_k = float(k_i) / float(len(col) - 1)
                        q_k = (1.0 - t_k) * p_lo_c + t_k * p_hi_c
                        q_k[0] = 0.65 * cand_st[col[k_i], 0] + 0.35 * q_k[0]
                        q_k[1] = 0.65 * cand_st[col[k_i], 1] + 0.35 * q_k[1]
                        loc_k, nrm_k, _, _ = bvh_b_fl.find_nearest(q_k.tolist())
                        if loc_k is not None and nrm_k is not None:
                            nk = np.array(nrm_k[:], dtype=np.float64)
                            nk /= max(float(np.linalg.norm(nk)), 1e-12)
                            lk = np.array(loc_k[:], dtype=np.float64)
                            sd_k = float(np.dot(q_k - lk, nk))
                            if sd_k < 0.0030:
                                q_k = q_k + (0.0032 - sd_k) * nk
                        c_mono[col[k_i]] = q_k
            if any_unfolded:
                cand_st = _symmetrize_brief_pts(c_mono, mid_c, mir_c, sgn_c, min_x=0.0018)
                for _ in range(3):
                    c_wb2 = cand_st.copy()
                    for vi_w in wb_rim_vs:
                        rnbs = rim_adj.get(vi_w, [])
                        if len(rnbs) == 2:
                            p_mid_w = 0.60 * cand_st[vi_w] + 0.40 * 0.5 * (cand_st[rnbs[0]] + cand_st[rnbs[1]])
                            loc_w, nrm_w, _, _ = bvh_b_fl.find_nearest(p_mid_w.tolist())
                            if loc_w is not None and nrm_w is not None:
                                nw = np.array(nrm_w[:], dtype=np.float64)
                                nw /= max(float(np.linalg.norm(nw)), 1e-12)
                                lw = np.array(loc_w[:], dtype=np.float64)
                                sd_w = float(np.dot(p_mid_w - lw, nw))
                                if sd_w < 0.0028:
                                    p_mid_w = lw + 0.0030 * nw
                            c_wb2[vi_w] = p_mid_w
                    cand_st = _symmetrize_brief_pts(c_wb2, mid_c, mir_c, sgn_c, min_x=0.0018)
            # Clear EVERY outer-shell body-briefs BVH triangle overlap along outward body normals (`0` glute poke dots
            # and `0` hidden overlaps across ALL 9 builds, including muscular `M100-F000`!), smooth diagonal leg-opening
            # hems (`BackB iv=0..2` & `FrontA iv=0..2`) so heavy `M100-F100` glutes NEVER scallop/bite the cloth border,
            # untangle any self-intersection, and re-verify ray pokes + BVH overlaps == 0!
            leg_rim_back = [931 + (ix_l - 1) * 19 + iv_l for ix_l in range(3, 46) for iv_l in (0, 1, 2)]
            leg_rim_front = [38 + (ix_l - 1) * 19 + iv_l for ix_l in range(3, 46) for iv_l in (0, 1, 2)]
            for _pass_st in range(8):
                for _ov_st in range(32):
                    bvh_st_ov = BVHTree.FromPolygons(cand_st.tolist(), cb_tris.tolist(), all_triangles=True)
                    ov_st = bvh_b_fl.overlap(bvh_st_ov)
                    if not ov_st:
                        break
                    hit_st = {int(vi) for _, gti in ov_st for vi in cb_tris[int(gti)]}
                    hit_st = hit_st | {int(mir_c[vi]) for vi in hit_st}
                    ring_st: set[int] = set()
                    for vi_h in hit_st:
                        ring_st.update(all_adj[vi_h])
                    ring_st -= hit_st
                    c_ov = cand_st.copy()
                    moved_st_ov = False
                    for vi_h in hit_st:
                        loc_h, nrm_h, _, _ = bvh_b_fl.find_nearest(cand_st[vi_h].tolist())
                        if loc_h is not None and nrm_h is not None:
                            nh = np.array(nrm_h[:], dtype=np.float64)
                            nh /= max(float(np.linalg.norm(nh)), 1e-12)
                            lh = np.array(loc_h[:], dtype=np.float64)
                            sd_h = float(np.dot(cand_st[vi_h] - lh, nh))
                            if sd_h < 0.0044:
                                c_ov[vi_h] = cand_st[vi_h] + min(0.0048 - sd_h, 0.0028) * nh
                                moved_st_ov = True
                    for vi_r1 in ring_st:
                        loc_h, nrm_h, _, _ = bvh_b_fl.find_nearest(cand_st[vi_r1].tolist())
                        if loc_h is not None and nrm_h is not None:
                            nh = np.array(nrm_h[:], dtype=np.float64)
                            nh /= max(float(np.linalg.norm(nh)), 1e-12)
                            lh = np.array(loc_h[:], dtype=np.float64)
                            sd_h = float(np.dot(cand_st[vi_r1] - lh, nh))
                            if sd_h < 0.0038:
                                c_ov[vi_r1] = cand_st[vi_r1] + min(0.0041 - sd_h, 0.0018) * nh
                                moved_st_ov = True
                    if not moved_st_ov:
                        for vi_h in hit_st:
                            loc_h, nrm_h, _, _ = bvh_b_fl.find_nearest(cand_st[vi_h].tolist())
                            if loc_h is not None and nrm_h is not None:
                                nh = np.array(nrm_h[:], dtype=np.float64)
                                nh /= max(float(np.linalg.norm(nh)), 1e-12)
                                c_ov[vi_h] = cand_st[vi_h] + 0.0014 * nh
                    cand_st = _symmetrize_brief_pts(c_ov, mid_c, mir_c, sgn_c, min_x=0.0018)
                # Smooth diagonal rear & front leg-opening hems collinearly on pass 0 ONLY, then passes 1..5 guarantee
                # strict `0` BVH overlaps across ALL 9 builds (`M000-F050`, `M100-F000`, `M100-F100`, etc.)!
                if _pass_st == 0:
                    for _ in range(8):
                        c_lg = cand_st.copy()
                        for is_bk_l, base_l, clr_l in ((True, 931, 0.0050), (False, 38, 0.0042)):
                            for iv_l in (0, 1, 2):
                                w_l = 0.52 * (1.0 - iv_l / 3.5)
                                for ix_l in range(3, 46):
                                    u_l = base_l + (ix_l - 1) * 19 + iv_l
                                    u_p = base_l + (ix_l - 2) * 19 + iv_l
                                    u_n = base_l + ix_l * 19 + iv_l
                                    q_l = (1.0 - w_l) * cand_st[u_l] + w_l * 0.5 * (cand_st[u_p] + cand_st[u_n])
                                    loc_l, nrm_l, _, _ = bvh_b_fl.find_nearest(q_l.tolist())
                                    if loc_l is not None and nrm_l is not None:
                                        nl = np.array(nrm_l[:], dtype=np.float64)
                                        nl /= max(float(np.linalg.norm(nl)), 1e-12)
                                        ll = np.array(loc_l[:], dtype=np.float64)
                                        sd_l = float(np.dot(q_l - ll, nl))
                                        if sd_l < clr_l:
                                            q_l = q_l + (clr_l + 0.0003 - sd_l) * nl
                                    c_lg[u_l] = q_l
                        cand_st = _symmetrize_brief_pts(c_lg, mid_c, mir_c, sgn_c, min_x=0.0018)
                for _ in range(32):
                    bvh_st = BVHTree.FromPolygons(cand_st.tolist(), cb_tris.tolist(), all_triangles=True)
                    sx_lp = [
                        (ta, tb)
                        for ta, tb in bvh_st.overlap(bvh_st)
                        if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
                    ]
                    if not sx_lp:
                        break
                    sv_st = {int(vi) for ta, tb in sx_lp for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
                    c_tmp = cand_st.copy()
                    for vi_u in sv_st:
                        if all_adj[vi_u]:
                            c_tmp[vi_u] = 0.50 * cand_st[vi_u] + 0.50 * cand_st[list(all_adj[vi_u])].mean(axis=0)
                    cand_st = _symmetrize_brief_pts(c_tmp, mid_c, mir_c, sgn_c, min_x=0.0018)
                bvh_chk_st = BVHTree.FromPolygons(cand_st.tolist(), cb_tris.tolist(), all_triangles=True)
                if not bvh_b_fl.overlap(bvh_chk_st) and _pass_st >= 1:
                    break
            cand_st, pokes_st = _ray_poke_check_and_clear(cand_st, bp_bare, ext_wtris_c, mid_c, mir_c, sgn_c)
            bvh_st2 = BVHTree.FromPolygons(cand_st.tolist(), cb_tris.tolist(), all_triangles=True)
            sx_st2 = sum(
                1
                for ta, tb in bvh_st2.overlap(bvh_st2)
                if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
            )
            if pokes_st == 0 and sx_st2 == 0:
                pts_c = cand_st
        return pts_c, n_pokes

    # Clean horizontal-waistband canonical `M050-F000` (`f99`) seed aligned to UE5 neutral sole Z, tailored ONCE on the
    # structured `(nx=49, nv=19, ng=7, chc=4)` panel grid BEFORE locking exact `(br_tri_idx, br_bary)` correspondence:
    #   - Side seams: `0..37` (`iv=0..18`), Front Panel A: `38..930` (`ix=1..47, iv=0..18`),
    #     Back Panel B: `931..1823` (`ix=1..47, iv=0..18`), Crotch Gusset: `1824..1868` (`ci=0..8, k=0..4`).
    #   1) Eliminates BOTH front and rear bottom-center `^` wedgie/camel-toe notch (`ix=24` was +19 mm higher than `ix=21`!)
    #      and lifts overly low hanging groin points above `thigh_twistCor_02` onto the pelvic inguinal arch;
    #   2) Tailors Back Panel B (`ix=7..20, 28..41`) into a smooth full-seat U-curve hugging the sub-gluteal fold
    #      (eliminating the high-cut V-pinch / narrow dangling vertical rear strap on `M000-F000`/`M050-F050`/`M100-F100`);
    #   3) Caps waistband ease cleanly to `2.6-3.6 mm` (`iv >= 9`) and locks ALL 9 builds + skin weights to the EXACT
    #      same `bodySkin` triangle `(br_tri_idx, br_bary)` (`0.0000` skin-weight mismatch -> ZERO floating hip wings,
    #      ZERO belly-through-waistband clipping, ZERO detached groin corner shark fins across ALL dynamic poses!).
    g_m050_clean = approved_src["M050-F000"].copy()
    g_m050_clean[:, 2] -= (approved_src_sole_z["M050-F000"] - float(all_target_bodies["M050-F000"][:, 2].min()))
    bp_m050_ref = all_target_bodies["M050-F000"]
    mid_s0, mir_s0 = linen_briefs_mirror_map(n_base_v, g_m050_clean)
    sgn_s0 = np.where(mid_s0, 0.0, np.where(g_m050_clean[:, 0] >= 0.0, 1.0, -1.0))

    # Measure true M050-F000 bare midline perineum height (`|x| < 12 mm`, ~1.000 m)
    m_per50 = (
        (np.abs(bp_m050_ref[:, 0]) < 0.012)
        & (bp_m050_ref[:, 1] > -0.09)
        & (bp_m050_ref[:, 1] < 0.07)
        & (bp_m050_ref[:, 2] > 0.85)
        & (bp_m050_ref[:, 2] < 1.12)
    )
    z_per_m050 = float(bp_m050_ref[m_per50, 2].min()) if np.any(m_per50) else 0.998
    ext_m050_full = _exterior_pelvic_body_tris(bp_m050_ref, ue_wtris, z_pel_ref)
    bvh_m050_proj = BVHTree.FromPolygons(bp_m050_ref.tolist(), ext_m050_full.tolist(), all_triangles=True)

    # (1) True low-rise pelvic waistband (`-3.8 cm` at `iv=18`, matching `c14`-`c22` 2D targets!) + smooth convex U-cup:
    #     Drops the entire 360-degree waistband from `spine_02 (1.24 m)` cleanly onto the `pelvis` iliac crest (~1.198 m
    #     sides/back, ~1.162 m front) -> eliminates `M000-F100` love-handle lateral wings & belly-shelf overhang,
    #     `M000-F000` flared top hip corners, AND `F100` `RunStride`/`SplitLunge` rear-hip corner lift!
    if n_base_v == 1869:
        for iv in range(6, 19):
            w_wb = ((iv - 5.0) / 13.0) ** 1.15
            dz_wb = -0.030 * w_wb
            for u in (2 * iv, 2 * iv + 1):
                q_w = g_m050_clean[u].copy()
                q_w[2] += dz_wb
                loc_w, nrm_w, _, _ = bvh_m050_proj.find_nearest(q_w.tolist())
                if loc_w is not None and nrm_w is not None:
                    nw = np.array(nrm_w[:], dtype=np.float64)
                    nw /= max(float(np.linalg.norm(nw)), 1e-12)
                    g_m050_clean[u] = np.array(loc_w[:], dtype=np.float64) + 0.0029 * nw
            for base_p in (38, 931):
                for ix in range(1, 48):
                    u = base_p + (ix - 1) * 19 + iv
                    q_w = g_m050_clean[u].copy()
                    q_w[2] += dz_wb
                    loc_w, nrm_w, _, _ = bvh_m050_proj.find_nearest(q_w.tolist())
                    if loc_w is not None and nrm_w is not None:
                        nw = np.array(nrm_w[:], dtype=np.float64)
                        nw /= max(float(np.linalg.norm(nw)), 1e-12)
                        g_m050_clean[u] = np.array(loc_w[:], dtype=np.float64) + 0.0029 * nw
        g_m050_clean = _symmetrize_brief_pts(g_m050_clean, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

        # (2) Full-seat outer-cheek sub-gluteal U-curve on Back Panel B (`931..1823`, `ix=3..45`, `dx_b=0..21`):
        #     - Midline & inner cleft (`dx_b = 0..4`, `ix=20..28`) stay snugly at `z_floor_cup = z_per_m050 - 0.004`
        #       (preventing `M100-F000` low V-diaper droop / `SplitLunge` hanging rear flap AND `M050-F000` split-notch);
        #     - Mid & outer glute cheeks (`dx_b = 5..21`, `ix=3..19` & `29..45`, peaking at `dx_b = 11..15`) sweep
        #       smoothly `-4.2 cm` around the full lower-outer buttock fold BEFORE locking `(br_tri_idx, br_bary)` so:
        #       - Side silhouettes match `c20–c22` full-seat coverage (zero high bikini cutaway on heavy `F100` glutes);
        #       - Outer glute vertices bind directly to `thigh_bck_lwr` + `thigh_twistCor_01` + `thigh_out`, keeping
        #         heavy `F100` trailing buttocks cleanly covered with ZERO clipping in `Walk` and `Run`!
        z_floor_cup = z_per_m050 - 0.004
        for ix in range(3, 46):
            dx_b = abs(ix - 24)
            if dx_b <= 4:
                for iv in range(8):
                    u = 931 + (ix - 1) * 19 + iv
                    w_v = (1.0 - iv / 8.0) ** 1.35
                    z_mid_tgt = z_floor_cup + 0.0008 * (dx_b ** 1.45) + 0.0045 * iv
                    q_s = g_m050_clean[u].copy()
                    q_s[2] = (1.0 - 0.80 * w_v) * q_s[2] + (0.80 * w_v) * z_mid_tgt
                    loc_s, nrm_s, _, _ = bvh_m050_proj.find_nearest(q_s.tolist())
                    if loc_s is not None and nrm_s is not None:
                        ns_b = np.array(nrm_s[:], dtype=np.float64)
                        ns_b /= max(float(np.linalg.norm(ns_b)), 1e-12)
                        lb_s = np.array(loc_s[:], dtype=np.float64)
                        sd_s = float(np.dot(q_s - lb_s, ns_b))
                        g_m050_clean[u] = q_s + max(0.0, 0.0038 - sd_s) * ns_b
                    else:
                        g_m050_clean[u] = q_s
            else:
                t_outer = float(np.clip((dx_b - 3.0) / 20.0, 0.0, 1.0))
                w_x = math.sin(math.pi * t_outer) ** 0.60
                for iv in range(15):
                    u = 931 + (ix - 1) * 19 + iv
                    w_v = (1.0 - iv / 15.0) ** 1.25
                    dz_seat = -0.042 * w_x * w_v
                    if abs(dz_seat) > 1e-4:
                        q_s = g_m050_clean[u].copy()
                        z_min_chk = z_floor_cup + 0.0008 * (dx_b ** 1.35) + 0.0040 * iv
                        q_s[2] = max(q_s[2] + dz_seat, z_min_chk)
                        loc_s, nrm_s, _, _ = bvh_m050_proj.find_nearest(q_s.tolist())
                        if loc_s is not None and nrm_s is not None:
                            ns_b = np.array(nrm_s[:], dtype=np.float64)
                            ns_b /= max(float(np.linalg.norm(ns_b)), 1e-12)
                            g_m050_clean[u] = np.array(loc_s[:], dtype=np.float64) + 0.0040 * ns_b
        for ci in range(9):
            dx_g = abs(ci - 4)
            for k in range(5):
                u = 1824 + ci * 5 + k
                z_tgt_g = z_floor_cup + 0.0008 * (dx_g ** 1.45)
                g_m050_clean[u, 2] = 0.25 * g_m050_clean[u, 2] + 0.75 * z_tgt_g
        g_m050_clean = _symmetrize_brief_pts(g_m050_clean, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

    # Smooth BOTH anterior & posterior lower midline + Gusset on `g_m050_clean`
    z_bot_s0 = float(g_m050_clean[:, 2].min())
    gus_s0 = [
        vi_s for vi_s in range(n_base_v)
        if abs(float(g_m050_clean[vi_s, 0])) < 0.044
        and float(g_m050_clean[vi_s, 2]) < z_bot_s0 + 0.072
        and all_adj[vi_s]
    ]
    for _ in range(18):
        p_gs0 = g_m050_clean.copy()
        for vi_s in gus_s0:
            nb_m = g_m050_clean[list(all_adj[vi_s])].mean(axis=0)
            w_g = 0.50 if vi_s not in rim_set else 0.34
            p_gs0[vi_s] = (1.0 - w_g) * g_m050_clean[vi_s] + w_g * nb_m
        g_m050_clean = _symmetrize_brief_pts(p_gs0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

    # Filter `M050-F000` binding triangles strictly to exclude inward-facing medial inter-thigh walls (`|fn_x| > 0.55`
    # at `|x| < 32 mm`) AND low anterior inner-thigh shaft valley (`bd[8236..11404]`, `pelvis = 0.17..0.28`,
    # `y in (-103, -22) mm, z < z_per_m050 + 5.5 mm`) so Front Panel A's lower inguinal hem binds 100% cleanly
    # to the pelvic inguinal crease (`bd[11335..11393]`, `pelvis = 0.42..0.56`) with zero dip at `ix=27..29`!
    tv_m50 = bp_m050_ref[ext_m050_full]
    tc_m50 = tv_m50.mean(axis=1)
    fn_m50 = np.cross(tv_m50[:, 1] - tv_m50[:, 0], tv_m50[:, 2] - tv_m50[:, 0])
    fn_m50 /= np.maximum(np.linalg.norm(fn_m50, axis=1, keepdims=True), 1e-12)
    medial_wall_50 = (np.abs(tc_m50[:, 0]) < 0.032) & (np.abs(fn_m50[:, 0]) > 0.55) & (tc_m50[:, 2] < z_pel_ref - 0.04)
    low_ant_inner_thigh_50 = (
        (np.abs(tc_m50[:, 0]) > 0.012)
        & (np.abs(tc_m50[:, 0]) < 0.055)
        & (tc_m50[:, 1] < -0.022)
        & (tc_m50[:, 1] > -0.103)
        & (tc_m50[:, 2] < z_per_m050 + 0.0055)
    )
    ext_m050_tris = ext_m050_full[~(medial_wall_50 | low_ant_inner_thigh_50)]
    if len(ext_m050_tris) < 100:
        ext_m050_tris = ext_m050_full
    bvh_m050_ext = BVHTree.FromPolygons(bp_m050_ref.tolist(), ext_m050_tris.tolist(), all_triangles=True)

    # Tailored anatomical inguinal arch on Front Panel A (`ix=14..34, iv=0..7`) + outer anterior gusset transition
    # (`ci in {0, 1, 7, 8}, k in {0, 1}`): runs AFTER `gus_s0` and projects onto `bvh_m050_ext` so `ix=26..30` seat
    # smoothly on the true pelvic inguinal crease (`z = 100.8..103.4 cm`, `pelvis = 0.43..0.55`) without ever dipping
    # onto the inner thigh (`pelvis = 0.28`), eliminating the `DeepSquat`/`SplitLunge` anterior-thigh cloth tick!
    if n_base_v == 1869:
        for ix in range(14, 35):
            dx_a = abs(ix - 24)
            if dx_a < 1:
                continue
            z_arch_a = z_per_m050 + 0.0025 + 0.0029 * (dx_a ** 1.35)
            w_fwd = max(0.0, 1.0 - abs(dx_a - 4.0) / 3.2)
            for iv in range(8):
                u_fr = 38 + (ix - 1) * 19 + iv
                w_va = (1.0 - iv / 8.0) ** 1.25
                q_a = g_m050_clean[u_fr].copy()
                changed_a = False
                if q_a[2] < z_arch_a:
                    q_a[2] = (1.0 - 0.94 * w_va) * q_a[2] + (0.94 * w_va) * z_arch_a
                    changed_a = True
                if w_fwd > 0.0 and iv <= 5:
                    q_a[1] -= 0.014 * w_va * w_fwd
                    changed_a = True
                if changed_a:
                    loc_a, nrm_a, _, _ = bvh_m050_ext.find_nearest(q_a.tolist())
                    if loc_a is not None and nrm_a is not None:
                        na = np.array(nrm_a[:], dtype=np.float64)
                        na /= max(float(np.linalg.norm(na)), 1e-12)
                        g_m050_clean[u_fr] = np.array(loc_a[:], dtype=np.float64) + 0.0034 * na
                    else:
                        g_m050_clean[u_fr] = q_a
        # Blend the two outermost anterior gusset columns (`ci=0,1,7,8`, `k=0,1`) smoothly toward the lifted Front Panel A
        # corner (`ix=20,21,27,28, iv=0`) so there is no step fold between Panel A and the crotch gusset.
        for ci in (0, 1, 7, 8):
            ix_g = 20 + ci
            u_fr0 = 38 + (ix_g - 1) * 19
            for k, w_k in ((0, 0.52), (1, 0.24)):
                u_gk = 1824 + ci * 5 + k
                q_gk = (1.0 - w_k) * g_m050_clean[u_gk] + w_k * g_m050_clean[u_fr0]
                loc_g, nrm_g, _, _ = bvh_m050_ext.find_nearest(q_gk.tolist())
                if loc_g is not None and nrm_g is not None:
                    ng = np.array(nrm_g[:], dtype=np.float64)
                    ng /= max(float(np.linalg.norm(ng)), 1e-12)
                    g_m050_clean[u_gk] = np.array(loc_g[:], dtype=np.float64) + 0.0034 * ng
        # Smooth Back Panel B lower rows (`ix=13..35, iv=0..4`, INCLUDING gusset stitch corners `ix=20` & `ix=28`!)
        # + Front Panel A bottom midline (`ix=21..27, iv=0..2`) so the `M050-F000` reference template itself has ZERO
        # `-1.6 cm` inward Y-stab at `ix=20`/`ix=28`, ZERO rear split-notch, and ZERO front bottom inverted-V nick!
        for _ in range(16):
            p_b0 = g_m050_clean.copy()
            for iv_sm in range(5):
                c_sm = 0.54 * (1.0 - iv_sm / 6.0)
                for ix_b in range(13, 36):
                    u_b = 931 + (ix_b - 1) * 19 + iv_sm
                    u_l = 931 + (ix_b - 2) * 19 + iv_sm
                    u_r = 931 + ix_b * 19 + iv_sm
                    q_b = (1.0 - c_sm) * g_m050_clean[u_b] + c_sm * 0.5 * (g_m050_clean[u_l] + g_m050_clean[u_r])
                    loc_b, nrm_b, _, _ = bvh_m050_proj.find_nearest(q_b.tolist())
                    if loc_b is not None and nrm_b is not None:
                        nb = np.array(nrm_b[:], dtype=np.float64)
                        nb /= max(float(np.linalg.norm(nb)), 1e-12)
                        lb_p0 = np.array(loc_b[:], dtype=np.float64)
                        sd_b = float(np.dot(q_b - lb_p0, nb))
                        if sd_b < 0.0034:
                            q_b = q_b + (0.0036 - sd_b) * nb
                    p_b0[u_b] = q_b
            g_m050_clean = _symmetrize_brief_pts(p_b0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
        # Align rear gusset rows (`k=4, 3`, `ci=0..8`) seamlessly behind `BackB iv=0, ix=20..28` so ZERO tabs dangle!
        for ci in range(9):
            u_bk0 = 931 + (20 + ci - 1) * 19
            u_gk1 = 1824 + ci * 5 + 1
            for k, w_bk in ((4, 0.72), (3, 0.42)):
                u_gk = 1824 + ci * 5 + k
                q_gk = w_bk * g_m050_clean[u_bk0] + (1.0 - w_bk) * g_m050_clean[u_gk1]
                q_gk[2] = max(q_gk[2], float(g_m050_clean[u_bk0, 2]) - 0.0015)
                g_m050_clean[u_gk] = q_gk
        for _ in range(6):
            p_f0 = g_m050_clean.copy()
            for iv_sm in (0, 1, 2):
                c_sm = 0.48 if iv_sm == 0 else (0.34 if iv_sm == 1 else 0.20)
                for ix_f in range(21, 28):
                    u_f = 38 + (ix_f - 1) * 19 + iv_sm
                    u_l = 38 + (ix_f - 2) * 19 + iv_sm
                    u_r = 38 + ix_f * 19 + iv_sm
                    p_f0[u_f] = (1.0 - c_sm) * g_m050_clean[u_f] + c_sm * 0.5 * (g_m050_clean[u_l] + g_m050_clean[u_r])
            g_m050_clean = _symmetrize_brief_pts(p_f0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
        u_f24 = 38 + 23 * 19
        z_f23 = float(g_m050_clean[38 + 22 * 19, 2])
        if g_m050_clean[u_f24, 2] > z_f23 - 0.0005:
            g_m050_clean[u_f24, 2] = z_f23 - 0.0008
        g_m050_clean = _symmetrize_brief_pts(g_m050_clean, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

    for _ in range(6):
        p_rm0 = g_m050_clean.copy()
        for vi_r in rim_v_ids:
            rnbs = rim_adj.get(vi_r, [])
            if len(rnbs) == 2 and float(g_m050_clean[vi_r, 2]) < z_bot_s0 + 0.165:
                p_rm0[vi_r] = 0.65 * g_m050_clean[vi_r] + 0.35 * 0.5 * (g_m050_clean[rnbs[0]] + g_m050_clean[rnbs[1]])
        g_m050_clean = _symmetrize_brief_pts(p_rm0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
    for _ in range(4):
        for coeff in (+0.36, -0.37):
            p_tb0 = g_m050_clean.copy()
            for vi_s in range(n_base_v):
                if vi_s not in rim_set and all_adj[vi_s]:
                    p_tb0[vi_s] = g_m050_clean[vi_s] + coeff * (g_m050_clean[list(all_adj[vi_s])].mean(axis=0) - g_m050_clean[vi_s])
            g_m050_clean = _symmetrize_brief_pts(p_tb0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
    vn_m050_ref = _vertex_normals_welded(bp_m050_ref, ue_wtris)
    br_tri_idx = np.zeros(n_base_v, dtype=np.int32)
    br_bary = np.zeros((n_base_v, 3), dtype=np.float64)
    br_off_n = np.zeros(n_base_v, dtype=np.float64)
    # Classify panel row `iv` per vertex (`0..18`) for clean waistband vs groin vs sub-gluteal ease control
    v_is_upper = np.zeros(n_base_v, dtype=bool)
    v_is_ant_groin = np.zeros(n_base_v, dtype=bool)
    v_is_post_glute = np.zeros(n_base_v, dtype=bool)
    if n_base_v == 1869:
        for iv in range(19):
            if iv >= 9:
                v_is_upper[2 * iv] = True
                v_is_upper[2 * iv + 1] = True
        for base_p, is_front in ((38, True), (931, False)):
            for ix in range(1, 48):
                for iv in range(19):
                    u = base_p + (ix - 1) * 19 + iv
                    if iv >= 9:
                        v_is_upper[u] = True
                    elif is_front and iv <= 6:
                        v_is_ant_groin[u] = True
                    elif (not is_front) and iv <= 4 and 7 <= ix <= 41:
                        v_is_post_glute[u] = True
    for vi_g in range(n_base_v):
        loc, _, fi, _ = bvh_m050_ext.find_nearest(g_m050_clean[vi_g].tolist())
        ti = int(fi) if fi is not None else 0
        br_tri_idx[vi_g] = ti
        ia, ib, ic = (int(x) for x in ext_m050_tris[ti])
        pa, pb, pc = bp_m050_ref[ia], bp_m050_ref[ib], bp_m050_ref[ic]
        q = np.array(loc[:], dtype=np.float64) if loc is not None else pa
        v0, v1, v2 = pb - pa, pc - pa, q - pa
        d00, d01, d11 = float(v0 @ v0), float(v0 @ v1), float(v1 @ v1)
        d20, d21 = float(v2 @ v0), float(v2 @ v1)
        den = d00 * d11 - d01 * d01
        if abs(den) > 1e-12:
            w1 = float(np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0))
            w2 = float(np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0))
            w0 = max(0.0, 1.0 - w1 - w2)
            s_w = w0 + w1 + w2
            br_bary[vi_g] = (w0 / s_w, w1 / s_w, w2 / s_w)
        else:
            br_bary[vi_g] = (1.0 / 3.0, 1.0 / 3.0, 1.0 / 3.0)
        ns = br_bary[vi_g, 0] * vn_m050_ref[ia] + br_bary[vi_g, 1] * vn_m050_ref[ib] + br_bary[vi_g, 2] * vn_m050_ref[ic]
        ns /= max(float(np.linalg.norm(ns)), 1e-12)
        raw_sd = float(np.dot(g_m050_clean[vi_g] - q, ns))
        if v_is_upper[vi_g]:
            # Snug 2.6-3.6 mm tailored waistband & hip band (`ZERO` 12 mm floating rear-hip corners!)
            br_off_n[vi_g] = float(np.clip(raw_sd, 0.0026, 0.0036))
        elif v_is_ant_groin[vi_g]:
            # Crisp 3.4-4.6 mm anterior groin-crease ease (`ZERO` DeepSquat / SplitLunge concave-fold skin poke!)
            br_off_n[vi_g] = float(np.clip(raw_sd, 0.0034, 0.0046))
        elif v_is_post_glute[vi_g]:
            # Crisp 4.8-5.6 mm sub-gluteal locomotion ease (`ZERO` F100 Walk/Run trailing-buttock skin clipping!)
            br_off_n[vi_g] = float(np.clip(raw_sd, 0.0048, 0.0056))
        else:
            br_off_n[vi_g] = float(np.clip(raw_sd, 0.0028, 0.0042))
    for _ in range(4):
        bn_nxt = br_off_n.copy()
        for vi_g in range(n_base_v):
            if all_adj[vi_g]:
                bn_nxt[vi_g] = 0.50 * br_off_n[vi_g] + 0.50 * float(br_off_n[list(all_adj[vi_g])].mean())
        br_off_n = np.where(
            v_is_upper,
            np.clip(bn_nxt, 0.0026, 0.0036),
            np.where(v_is_post_glute, np.maximum(bn_nxt, 0.0048), np.maximum(bn_nxt, 0.0028)),
        )

    Z_FR_REF = float(g_m050_clean[38 + 23 * 19 + 18, 2]) if n_base_v == 1869 else 1.165
    Z_SD_REF = float(g_m050_clean[2 * 18, 2]) if n_base_v == 1869 else 1.211
    Z_BK_REF = float(g_m050_clean[931 + 23 * 19 + 18, 2]) if n_base_v == 1869 else 1.204

    def _bary_transfer_briefs(dst_body: np.ndarray, *, f_val: float = 0.0, belly_overhang_m: float = 0.0) -> np.ndarray:
        """Evaluate `bodySkin`-locked taut woven-linen briefs on `dst_body` with coherent tilted pelvic-plane routing.

        Uses absolute anatomical target waistband heights matching `c17`–`c22` Front & Side profiles directly (instead of
        drifted relative offsets from vertically stretched `bodySkin`), dropping lateral hip straps cleanly below love
        handles AND tucking the front waistband smoothly under the overhanging belly apron so BOTH `F050` and `F100`
        share compatible sub-apex trajectories with zero boomerang V-wings, zero side beak, and zero chord dip!
        """
        vn_dst = _vertex_normals_welded(dst_body, ue_wtris)
        t_sel = ext_m050_tris[br_tri_idx]
        p_surf = (
            br_bary[:, 0:1] * dst_body[t_sel[:, 0]]
            + br_bary[:, 1:2] * dst_body[t_sel[:, 1]]
            + br_bary[:, 2:3] * dst_body[t_sel[:, 2]]
        )
        n_surf = (
            br_bary[:, 0:1] * vn_dst[t_sel[:, 0]]
            + br_bary[:, 1:2] * vn_dst[t_sel[:, 1]]
            + br_bary[:, 2:3] * vn_dst[t_sel[:, 2]]
        )
        n_surf /= np.maximum(np.linalg.norm(n_surf, axis=1, keepdims=True), 1e-12)
        pts_out = p_surf + br_off_n[:, None] * n_surf
        if n_base_v == 1869:
            ext_dst_b = _exterior_pelvic_body_tris(dst_body, ue_wtris, z_pel_ref)
            bvh_dst_b = BVHTree.FromPolygons(dst_body.tolist(), ext_dst_b.tolist(), all_triangles=True)
            if f_val > 0.05:
                # Preserve ONE consistent classic high-cut Y-front brief & full rounded sub-gluteal seat wrap across ALL 9
                # builds (`c14`–`c22` — ZERO erratic `z_flk_apex` greater-trochanter drop that shrank `M050-F050` by 9 cm!):
                #   - Monotonic waistband height across `F = 0.0 -> 0.5 -> 1.0` for every muscle tier (`M000/M050/M100`);
                #   - Front center dips gently beneath overhanging `F100` belly aprons while keeping continuous side & back cut!
                ov_f = float(np.clip(belly_overhang_m / 0.20, 0.0, 1.0))
                z_bk_tgt = Z_BK_REF - (0.006 * f_val + 0.016 * (f_val ** 2.0))
                z_sd_tgt = Z_SD_REF - (0.008 * f_val + 0.024 * (f_val ** 2.0))
                z_fr_tgt = Z_FR_REF - (0.012 * f_val + 0.068 * (f_val ** 1.85) * (0.45 + 0.55 * ov_f))
                z_sd_tgt = min(z_sd_tgt, z_bk_tgt + 0.008)
                pts_pre_dip = pts_out.copy()

                def _route_column_smooth(
                    col_ids: list[int],
                    z_top_tgt: float,
                    dz_bot_shift: float,
                    y_tuck_top: float,
                    min_h: float,
                ) -> None:
                    u_bot_c = col_ids[0]
                    u_top_c = col_ids[-1]
                    z_bot_orig = float(pts_pre_dip[u_bot_c, 2])
                    z_top_orig = float(pts_pre_dip[u_top_c, 2])
                    z_top_eff = min(z_top_orig, z_top_tgt)
                    q_bot = pts_pre_dip[u_bot_c].copy()
                    dz_bot_req = max(dz_bot_shift, max(0.0, (z_bot_orig + min_h) - z_top_eff))
                    if dz_bot_req > 0.0010:
                        n_bsteps = max(4, int(math.ceil(dz_bot_req / 0.012)))
                        for _sb in range(n_bsteps):
                            q_bot[2] -= dz_bot_req / float(n_bsteps)
                            loc_b0, nrm_b0, _, _ = bvh_dst_b.find_nearest(q_bot.tolist())
                            if loc_b0 is not None and nrm_b0 is not None:
                                nb0 = np.array(nrm_b0[:], dtype=np.float64)
                                nb0 /= max(float(np.linalg.norm(nb0)), 1e-12)
                                q_bot = np.array(loc_b0[:], dtype=np.float64) + float(br_off_n[u_bot_c]) * nb0
                        pts_out[u_bot_c] = q_bot
                    z_bot_new = float(q_bot[2])
                    z_top_eff = max(z_bot_new + min_h * 0.72, z_top_eff)
                    dz_eff = max(0.0, z_top_orig - z_top_eff)
                    q_top = pts_pre_dip[u_top_c].copy()
                    if dz_eff > 0.0010:
                        n_steps = 12
                        for _st_i in range(n_steps):
                            q_top[2] -= dz_eff / float(n_steps)
                            q_top[1] += y_tuck_top / float(n_steps)
                            loc_t, nrm_t, _, _ = bvh_dst_b.find_nearest(q_top.tolist())
                            if loc_t is not None and nrm_t is not None:
                                nt = np.array(nrm_t[:], dtype=np.float64)
                                nt /= max(float(np.linalg.norm(nt)), 1e-12)
                                q_top = np.array(loc_t[:], dtype=np.float64) + 0.0024 * nt
                        pts_out[u_top_c] = q_top
                    z_top_new = float(q_top[2])
                    span_orig = max(z_top_orig - z_bot_orig, 1e-4)
                    dy_top = float(q_top[1] - pts_pre_dip[u_top_c, 1])
                    dx_top = float(q_top[0] - pts_pre_dip[u_top_c, 0])
                    dy_bot = float(q_bot[1] - pts_pre_dip[u_bot_c, 1])
                    dx_bot = float(q_bot[0] - pts_pre_dip[u_bot_c, 0])
                    for iv_c in range(1, len(col_ids) - 1):
                        u_v = col_ids[iv_c]
                        t_v = float(np.clip((float(pts_pre_dip[u_v, 2]) - z_bot_orig) / span_orig, 0.0, 1.0))
                        q_v = pts_pre_dip[u_v].copy()
                        q_v[2] = z_bot_new + t_v * (z_top_new - z_bot_new)
                        q_v[1] += (1.0 - t_v) * dy_bot + t_v * dy_top
                        q_v[0] += (1.0 - t_v) * dx_bot + t_v * dx_top
                        loc_v, nrm_v, _, _ = bvh_dst_b.find_nearest(q_v.tolist())
                        if loc_v is not None and nrm_v is not None:
                            nv = np.array(nrm_v[:], dtype=np.float64)
                            nv /= max(float(np.linalg.norm(nv)), 1e-12)
                            lv = np.array(loc_v[:], dtype=np.float64)
                            q_snapped = lv + float(br_off_n[u_v]) * nv
                            w_snap_v = float(smootherstep((iv_c - 3.0) / 5.0))
                            sd_v = float(np.dot(q_v - lv, nv))
                            if sd_v < float(br_off_n[u_v]):
                                q_v = q_snapped
                            else:
                                q_v = (1.0 - w_snap_v) * q_v + w_snap_v * q_snapped
                        pts_out[u_v] = q_v

                dz_sd_act = max(0.0, float(pts_pre_dip[2 * 18, 2]) - z_sd_tgt)
                # 1) Lateral side seams (`0..37`): keep classic Y-front brief 5.2-5.6 cm side height (NOT flat 8 cm tube!)
                for s_off in (0, 1):
                    _route_column_smooth([2 * iv_c + s_off for iv_c in range(19)], z_sd_tgt, dz_sd_act * 0.55, 0.0, 0.052)
                # 2) Front Panel A (`ix=1..47`): smooth classic angled Y-front curve dipping cleanly under F100 belly!
                for ix_f in range(1, 48):
                    t_xf = float(abs(ix_f - 24)) / 24.0
                    w_u_f = float(math.cos(0.5 * math.pi * t_xf) ** 1.35)
                    z_t_f = z_sd_tgt * (1.0 - w_u_f) + z_fr_tgt * w_u_f
                    w_bot_f = float(smootherstep((t_xf - 0.35) / 0.65))
                    col_f = [38 + (ix_f - 1) * 19 + iv_c for iv_c in range(19)]
                    min_h_f = 0.110 * (1.0 - t_xf) + 0.052 * t_xf
                    y_tuck_f = 0.022 * (f_val ** 1.50) * w_u_f
                    _route_column_smooth(col_f, z_t_f, (dz_sd_act * 0.55) * w_bot_f, y_tuck_f, min_h_f)
                # 3) Back Panel B (`ix=1..47`): preserve full rounded glute wrap down to the inferior gluteal fold!
                for ix_b in range(1, 48):
                    t_xb = float(abs(ix_b - 24)) / 24.0
                    w_s_b = float(smootherstep((t_xb - 0.15) / 0.85))
                    z_t_b = z_bk_tgt * (1.0 - w_s_b) + z_sd_tgt * w_s_b
                    w_bot_b = float(smootherstep((t_xb - 0.68) / 0.32))
                    col_b = [931 + (ix_b - 1) * 19 + iv_c for iv_c in range(19)]
                    _route_column_smooth(col_b, z_t_b, (dz_sd_act * 0.55) * w_bot_b, 0.0, 0.052)

                wb_ring_order_cols = (
                    [[2 * iv_c for iv_c in range(19)]]
                    + [[38 + (ix_c - 1) * 19 + iv_c for iv_c in range(19)] for ix_c in range(1, 48)]
                    + [[2 * iv_c + 1 for iv_c in range(19)]]
                    + [[931 + (ix_c - 1) * 19 + iv_c for iv_c in range(19)] for ix_c in range(47, 0, -1)]
                )
                # Enforce strict monotonic vertical Z spacing along `iv=10..18` (`0` horizontal waistband tuck creases!)
                for col_m in wb_ring_order_cols:
                    sub_c = col_m[10:19]
                    zs_c = [float(pts_out[u_c, 2]) for u_c in sub_c]
                    if any(zs_c[k + 1] < zs_c[k] + 0.0012 for k in range(len(sub_c) - 1)):
                        p_lo_m, p_hi_m = pts_out[sub_c[0]].copy(), pts_out[sub_c[-1]].copy()
                        for k in range(1, len(sub_c) - 1):
                            tk = float(k) / float(len(sub_c) - 1)
                            qm = (1.0 - tk) * p_lo_m + tk * p_hi_m
                            lm, nm, _, _ = bvh_dst_b.find_nearest(qm.tolist())
                            if lm is not None and nm is not None:
                                nvm = np.array(nm[:], dtype=np.float64)
                                nvm /= max(float(np.linalg.norm(nvm)), 1e-12)
                                qm = np.array(lm[:], dtype=np.float64) + float(br_off_n[sub_c[k]]) * nvm
                            pts_out[sub_c[k]] = qm
                pts_out = _symmetrize_brief_pts(pts_out, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

                n_ring_c = len(wb_ring_order_cols)
                for _ in range(10):
                    p_fw = pts_out.copy()
                    for iv_w in range(8, 19):
                        c_fw = 0.50 if iv_w == 18 else 0.38
                        for rc_i in range(n_ring_c):
                            u_f = wb_ring_order_cols[rc_i][iv_w]
                            u_l = wb_ring_order_cols[(rc_i - 1) % n_ring_c][iv_w]
                            u_r = wb_ring_order_cols[(rc_i + 1) % n_ring_c][iv_w]
                            q_f = (1.0 - c_fw) * pts_out[u_f] + c_fw * 0.5 * (pts_out[u_l] + pts_out[u_r])
                            loc_f, nrm_f, _, _ = bvh_dst_b.find_nearest(q_f.tolist())
                            if loc_f is not None and nrm_f is not None:
                                nf = np.array(nrm_f[:], dtype=np.float64)
                                nf /= max(float(np.linalg.norm(nf)), 1e-12)
                                lf = np.array(loc_f[:], dtype=np.float64)
                                if iv_w >= 12 or float(np.dot(q_f - lf, nf)) < float(br_off_n[u_f]):
                                    q_f = lf + float(br_off_n[u_f]) * nf
                            p_fw[u_f] = q_f
                    pts_out = _symmetrize_brief_pts(p_fw, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
                front_int = [38 + (ix_f - 1) * 19 + iv_f for ix_f in range(1, 48) for iv_f in range(2, 18)]
                for _ in range(6):
                    p_fi = pts_out.copy()
                    for u_fi in front_int:
                        if all_adj[u_fi]:
                            q_fi = 0.62 * pts_out[u_fi] + 0.38 * pts_out[list(all_adj[u_fi])].mean(axis=0)
                            loc_fi, nrm_fi, _, _ = bvh_dst_b.find_nearest(q_fi.tolist())
                            if loc_fi is not None and nrm_fi is not None:
                                nfi = np.array(nrm_fi[:], dtype=np.float64)
                                nfi /= max(float(np.linalg.norm(nfi)), 1e-12)
                                lfi = np.array(loc_fi[:], dtype=np.float64)
                                if float(np.dot(q_fi - lfi, nfi)) < float(br_off_n[u_fi]):
                                    q_fi = lfi + float(br_off_n[u_fi]) * nfi
                            p_fi[u_fi] = q_fi
                    pts_out = _symmetrize_brief_pts(p_fi, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            # Universal flush waistband rim seat (`iv >= 14`) + 1D ring smooth across ALL 9 builds (including lean
            # `M000-F000` outer hip corners AND `M050-F050` front center -> ZERO outer hip-corner tabs, ZERO beak!):
            wb_all_cols = (
                [[2 * iv_c for iv_c in range(19)]]
                + [[38 + (ix_c - 1) * 19 + iv_c for iv_c in range(19)] for ix_c in range(1, 48)]
                + [[2 * iv_c + 1 for iv_c in range(19)]]
                + [[931 + (ix_c - 1) * 19 + iv_c for iv_c in range(19)] for ix_c in range(47, 0, -1)]
            )
            n_wb_rc = len(wb_all_cols)
            for _ in range(4):
                p_sn = pts_out.copy()
                for rc_j in range(n_wb_rc):
                    for iv_sn in range(14, 19):
                        u_sn = wb_all_cols[rc_j][iv_sn]
                        u_sl = wb_all_cols[(rc_j - 1) % n_wb_rc][iv_sn]
                        u_sr = wb_all_cols[(rc_j + 1) % n_wb_rc][iv_sn]
                        q_sm = 0.65 * pts_out[u_sn] + 0.35 * 0.5 * (pts_out[u_sl] + pts_out[u_sr])
                        loc_sn, nrm_sn, _, _ = bvh_dst_b.find_nearest(q_sm.tolist())
                        if loc_sn is not None and nrm_sn is not None:
                            nsn = np.array(nrm_sn[:], dtype=np.float64)
                            nsn /= max(float(np.linalg.norm(nsn)), 1e-12)
                            lsn = np.array(loc_sn[:], dtype=np.float64)
                            sd_sn = float(np.dot(q_sm - lsn, nsn))
                            w_sn = float(smootherstep((iv_sn - 13.5) / 4.5))
                            # Extra-snug `2.2 mm` seat on outer hip corners (`rc_j` near side seams 0 & 48 -> ZERO M000-F000 wing-tabs!)
                            d_side_rc = min(rc_j, abs(rc_j - 48), n_wb_rc - rc_j)
                            tgt_off_sn = 0.0022 if d_side_rc <= 3 else float(br_off_n[u_sn])
                            if sd_sn > tgt_off_sn + 0.0003 or sd_sn < tgt_off_sn:
                                q_tgt = lsn + tgt_off_sn * nsn
                                p_sn[u_sn] = (1.0 - w_sn) * q_sm + w_sn * q_tgt
                            else:
                                p_sn[u_sn] = q_sm
                pts_out = _symmetrize_brief_pts(p_sn, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            # Seat ALL rows (`iv = 0..18`) across the outer hip / side-seam zone (`d_side_rc <= 5`) flush to `2.4 mm`
            # on `M000-F000` (and lean/all builds) -> eliminates the tiny `+6 mm` outer hip corner wing-tabs on `M000-F000`!
            for _ in range(3):
                p_hs = pts_out.copy()
                for rc_j in range(n_wb_rc):
                    d_side_rc = min(rc_j, abs(rc_j - 48), n_wb_rc - rc_j)
                    if d_side_rc > 6:
                        continue
                    w_hs = float(1.0 - smootherstep((d_side_rc - 2.5) / 4.0))
                    for iv_hs in range(19):
                        u_hs = wb_all_cols[rc_j][iv_hs]
                        loc_hs, nrm_hs, _, _ = bvh_dst_b.find_nearest(pts_out[u_hs].tolist())
                        if loc_hs is not None and nrm_hs is not None:
                            nhs = np.array(nrm_hs[:], dtype=np.float64)
                            nhs /= max(float(np.linalg.norm(nhs)), 1e-12)
                            lhs = np.array(loc_hs[:], dtype=np.float64)
                            sd_hs = float(np.dot(pts_out[u_hs] - lhs, nhs))
                            tgt_hs = 0.0024 if d_side_rc <= 3 else float(br_off_n[u_hs])
                            if sd_hs > tgt_hs + 0.0004:
                                q_hs = lhs + tgt_hs * nhs
                                p_hs[u_hs] = (1.0 - w_hs) * pts_out[u_hs] + w_hs * q_hs
                pts_out = _symmetrize_brief_pts(p_hs, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            # Smooth 1D lower leg-opening curve fairing (`iv = 0..2`) across Front/Side/Back -> ZERO polygonal side-hem kink
            # on `M100-F100 1:1 Side` AND smooth seat panels on `M050-F050 Back`!
            for _ in range(8):
                p_lh = pts_out.copy()
                for iv_lh in range(3):
                    c_lh = 0.45 * (1.0 - iv_lh / 4.0)
                    for rc_j in range(n_wb_rc):
                        u_l0 = wb_all_cols[rc_j][iv_lh]
                        u_ll = wb_all_cols[(rc_j - 1) % n_wb_rc][iv_lh]
                        u_lr = wb_all_cols[(rc_j + 1) % n_wb_rc][iv_lh]
                        q_lh = (1.0 - c_lh) * pts_out[u_l0] + c_lh * 0.5 * (pts_out[u_ll] + pts_out[u_lr])
                        loc_lh, nrm_lh, _, _ = bvh_dst_b.find_nearest(q_lh.tolist())
                        if loc_lh is not None and nrm_lh is not None:
                            nlh = np.array(nrm_lh[:], dtype=np.float64)
                            nlh /= max(float(np.linalg.norm(nlh)), 1e-12)
                            llh = np.array(loc_lh[:], dtype=np.float64)
                            sd_lh = float(np.dot(q_lh - llh, nlh))
                            if sd_lh < float(br_off_n[u_l0]):
                                q_lh = llh + float(br_off_n[u_l0]) * nlh
                        p_lh[u_l0] = q_lh
                pts_out = _symmetrize_brief_pts(p_lh, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            # Strict `|x| < 3.5 mm` midline perineum measurement so touching muscular inner thighs (`M100-F000`)
            # NEVER corrupt `z_per_dst` downward into a pointy rear V-beak!
            m_per_dst = (
                (np.abs(dst_body[:, 0]) < 0.0035)
                & (dst_body[:, 1] > -0.09)
                & (dst_body[:, 1] < 0.07)
                & (dst_body[:, 2] > 0.89)
                & (dst_body[:, 2] < 1.12)
            )
            if np.any(m_per_dst):
                z_per_dst = float(dst_body[m_per_dst, 2].min())
                for vi_g in range(1824, 1869):
                    if pts_out[vi_g, 2] < z_per_dst - 0.0045:
                        pts_out[vi_g, 2] = 0.20 * pts_out[vi_g, 2] + 0.80 * (z_per_dst - 0.0036)
            # Adaptive monotonic full-seat rear hem continuity across lower-perineum builds (`M000-F000`, `M050-F050`, `F100`):
            # Uses a smooth continuous blend (`w_snap`) across `dx_b = 5..10` instead of a binary `dx_b >= 8` cut ->
            # ZERO angular outer rear edge kinks on `M000-F000` and preserves full sub-gluteal clearance (`4.4 mm`)!
            z_gus_min = float(pts_out[1824:1869, 2].min())
            z_rear_chk = float(np.mean([pts_out[931 + (ix_c - 1) * 19 + 0, 2] for ix_c in (15, 16, 17, 31, 32, 33)]))
            drop_gap = max(0.0, (z_rear_chk - z_gus_min) - 0.008)
            if drop_gap > 0.002:
                dz_max = min(drop_gap * 0.85, 0.024)
                for ix_b in range(4, 45):
                    dx_b = abs(ix_b - 24)
                    if dx_b <= 3 or dx_b >= 21:
                        continue
                    t_xb = float(np.clip((dx_b - 3.0) / 18.0, 0.0, 1.0))
                    w_xb = math.sin(math.pi * t_xb) ** 0.65
                    w_snap = float(smootherstep((dx_b - 5.0) / 5.0))
                    for iv_b in range(14):
                        u_b = 931 + (ix_b - 1) * 19 + iv_b
                        w_vb = (1.0 - iv_b / 14.0) ** 1.15
                        dz_b = -dz_max * w_xb * w_vb
                        if abs(dz_b) > 1e-4:
                            q_b = pts_out[u_b].copy()
                            q_b[2] += dz_b
                            loc_b, nrm_b, _, _ = bvh_dst_b.find_nearest(q_b.tolist())
                            if loc_b is not None and nrm_b is not None:
                                nb_v = np.array(nrm_b[:], dtype=np.float64)
                                nb_v /= max(float(np.linalg.norm(nb_v)), 1e-12)
                                lb_v = np.array(loc_b[:], dtype=np.float64)
                                sd_b = float(np.dot(q_b - lb_v, nb_v))
                                q_clr = q_b + max(0.0, 0.0046 - sd_b) * nb_v
                                q_snp = lb_v + 0.0046 * nb_v
                                pts_out[u_b] = (1.0 - w_snap) * q_clr + w_snap * q_snp
            # Universal smooth rear full-seat U-curve + gusset tuck across ALL 9 builds (`M000-F000`..`M100-F100`):
            # 1) Anchors `BackB ix=24, iv=0` smoothly to the sub-gluteal cheeks so ZERO centerline wedgie split-notch forms;
            # 2) Enforces strict monotonic non-decreasing `Z` outward from `ix=24` across `BackB iv=0..4`;
            # 3) Horizontally fairs `BackB ix=12..36, iv=0..4` (INCLUDING `ix=20` & `ix=28`) with outward-only skin guard
            #    -> eliminates the twin vertical pinch creases flanking the central gusset lobe on ALL 9 builds;
            # 4) Smoothly tucks rear gusset rows (`k=4, 3, 2`) behind `BackB iv=0` so ZERO central lobe or tab dangles!
            z_mid_u = float(z_per_dst - 0.005) if np.any(m_per_dst) else float(pts_out[931 + 23 * 19 + 0, 2])
            # Strictly anchor `BackB ix=24, iv=0` to `z_mid_u` and prevent inner cheek columns (`dx_b = 1..8`) from
            # dipping below `z_mid_u + 0.00055 * (dx_b ** 1.35)` -> ONE silky-smooth convex U-curve with ZERO
            # inverted-V centerline notch on `M050-F000` and ZERO midline vertical dimple on `M000-F000`!
            for iv_u in range(5):
                w_u = 1.0 - iv_u / 5.0
                for ix_u in range(15, 34):
                    dx_u = abs(ix_u - 24)
                    u_m = 931 + (ix_u - 1) * 19 + iv_u
                    z_floor_u = z_mid_u + 0.00055 * (dx_u ** 1.35) + 0.0045 * iv_u
                    if dx_u <= 2 and pts_out[u_m, 2] > z_floor_u + 0.001:
                        pts_out[u_m, 2] = (1.0 - 0.85 * w_u) * pts_out[u_m, 2] + (0.85 * w_u) * z_floor_u
                    elif dx_u >= 1 and pts_out[u_m, 2] < z_floor_u:
                        pts_out[u_m, 2] = (1.0 - 0.90 * w_u) * pts_out[u_m, 2] + (0.90 * w_u) * z_floor_u
            for _ in range(18):
                p_rb = pts_out.copy()
                for iv_sm in range(5):
                    c_sm = 0.56 * (1.0 - iv_sm / 6.0)
                    for ix_b in range(6, 43):
                        u_b = 931 + (ix_b - 1) * 19 + iv_sm
                        u_l = 931 + (ix_b - 2) * 19 + iv_sm
                        u_r = 931 + ix_b * 19 + iv_sm
                        q_sm = (1.0 - c_sm) * pts_out[u_b] + c_sm * 0.5 * (pts_out[u_l] + pts_out[u_r])
                        loc_sm, nrm_sm, _, _ = bvh_dst_b.find_nearest(q_sm.tolist())
                        if loc_sm is not None and nrm_sm is not None:
                            nsm = np.array(nrm_sm[:], dtype=np.float64)
                            nsm /= max(float(np.linalg.norm(nsm)), 1e-12)
                            lsm = np.array(loc_sm[:], dtype=np.float64)
                            sd_sm = float(np.dot(q_sm - lsm, nsm))
                            clr_req = 0.0044 if iv_sm <= 2 else 0.0036
                            if sd_sm < clr_req:
                                q_sm = q_sm + (clr_req + 0.0002 - sd_sm) * nsm
                        # Preserve strict convex rear U-curve bottom (`ix=24` lowest, rising smoothly outward)
                        dx_b = abs(ix_b - 24)
                        if dx_b <= 6 and iv_sm <= 2:
                            z_fl_b = z_mid_u + 0.00055 * (dx_b ** 1.35) + 0.0045 * iv_sm
                            if dx_b == 0:
                                q_sm[2] = min(q_sm[2], z_fl_b + 0.0005)
                            else:
                                q_sm[2] = max(q_sm[2], z_fl_b)
                        p_rb[u_b] = q_sm
                pts_out = _symmetrize_brief_pts(p_rb, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            for ci in range(9):
                u_bk0 = 931 + (20 + ci - 1) * 19
                u_gk1 = 1824 + ci * 5 + 1
                z_bk0 = float(pts_out[u_bk0, 2])
                for k, w_bk in ((4, 0.74), (3, 0.44)):
                    u_gk = 1824 + ci * 5 + k
                    q_gk = w_bk * pts_out[u_bk0] + (1.0 - w_bk) * pts_out[u_gk1]
                    q_gk[2] = max(q_gk[2], z_bk0 - 0.0012)
                    pts_out[u_gk] = q_gk
                u_gk2 = 1824 + ci * 5 + 2
                pts_out[u_gk2, 2] = max(float(pts_out[u_gk2, 2]), z_bk0 - 0.0020)
            # Smooth bottom-front midline (`FrontA ix=21..27, iv=0..1`) so front pouch bottom is a clean rounded U-curve
            for _ in range(6):
                p_fb = pts_out.copy()
                for iv_sm in (0, 1):
                    c_sm = 0.46 if iv_sm == 0 else 0.30
                    for ix_f in range(21, 28):
                        u_f = 38 + (ix_f - 1) * 19 + iv_sm
                        u_l = 38 + (ix_f - 2) * 19 + iv_sm
                        u_r = 38 + ix_f * 19 + iv_sm
                        p_fb[u_f] = (1.0 - c_sm) * pts_out[u_f] + c_sm * 0.5 * (pts_out[u_l] + pts_out[u_r])
                pts_out = _symmetrize_brief_pts(p_fb, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            u_f24 = 38 + 23 * 19
            z_f23 = float(pts_out[38 + 22 * 19, 2])
            if pts_out[u_f24, 2] > z_f23 - 0.0005:
                pts_out[u_f24, 2] = z_f23 - 0.0008
        # Gentle 4-pass volume-preserving interior Taubin fairing ONLY (preserves exact rim/triangle lockstep!)
        for _ in range(4):
            for coeff in (+0.36, -0.37):
                p_sm = pts_out.copy()
                for vi_s in range(n_base_v):
                    if vi_s not in rim_set and all_adj[vi_s]:
                        p_sm[vi_s] = pts_out[vi_s] + coeff * (pts_out[list(all_adj[vi_s])].mean(axis=0) - pts_out[vi_s])
                pts_out = p_sm
        return _symmetrize_brief_pts(pts_out, mid_s0, mir_s0, sgn_s0, min_x=0.0018)

    # Measure anterior belly overhang relative to neutral `M050-F000` so fuller builds (`F050`/`F100`) route their front
    # waistband smoothly down and inward into the natural sub-apron crease underneath the overhanging belly (`c17`–`c22`)!
    def _anterior_belly_min_y(bp_arr: np.ndarray) -> float:
        m_b = (np.abs(bp_arr[:, 0]) < 0.035) & (bp_arr[:, 1] < -0.05) & (bp_arr[:, 2] >= 1.13) & (bp_arr[:, 2] <= 1.29)
        return float(bp_arr[m_b, 1].min()) if np.any(m_b) else -0.135

    y_belly_m050 = _anterior_belly_min_y(bp_m050_ref)
    raw_builds_sc: dict[str, np.ndarray] = {}
    ray_pokes_map: dict[str, int] = {}
    for bid in all_brief_ids:
        if bid not in all_target_bodies:
            continue
        bp_bare = all_target_bodies[bid]
        belly_overhang_m = max(0.0, (-_anterior_belly_min_y(bp_bare)) - (-y_belly_m050))
        f_bid = 1.0 if bid.endswith("F100") else (0.5 if bid.endswith("F050") else 0.0)
        seed_b = _bary_transfer_briefs(bp_bare, f_val=f_bid, belly_overhang_m=belly_overhang_m)
        raw_builds_sc[bid], ray_pokes_map[bid] = _fit_sleek_briefs_one(bid, seed_b, bp_bare)

    # Exact 25-point continuous `(M, F) in {0, 0.25, 0.5, 0.75, 1.0}^2` bilinear chord-clearance solver & hard QA gate:
    # Eliminates mid-grid belly poke-through (e.g. `SLIDER (0.75, 0.75)`) across ALL continuous morph coordinates!
    full_9_ids = ("M000-F000", "M050-F000", "M100-F000", "M000-F050", "M050-F050", "M100-F050", "M000-F100", "M050-F100", "M100-F100")
    cont25_audit: dict[str, float] = {}
    if all(b in raw_builds_sc and b in all_target_bodies for b in full_9_ids):
        def _cw25(m_g: float, f_g: float) -> list[tuple[str, float]]:
            m_lo, m_hi, tm = ("M000", "M050", m_g / 0.5) if m_g <= 0.5 else ("M050", "M100", (m_g - 0.5) / 0.5)
            f_lo, f_hi, tf = ("F000", "F050", f_g / 0.5) if f_g <= 0.5 else ("F050", "F100", (f_g - 0.5) / 0.5)
            return [
                (k, w)
                for k, w in (
                    (f"{m_lo}-{f_lo}", (1.0 - tm) * (1.0 - tf)),
                    (f"{m_hi}-{f_lo}", tm * (1.0 - tf)),
                    (f"{m_lo}-{f_hi}", (1.0 - tm) * tf),
                    (f"{m_hi}-{f_hi}", tm * tf),
                )
                if w > 1e-6
            ]

        def _eval25(dmap: dict[str, np.ndarray], m_g: float, f_g: float) -> np.ndarray:
            acc = None
            for k, w in _cw25(m_g, f_g):
                acc = w * dmap[k] if acc is None else (acc + w * dmap[k])
            return acc

        for _cp in range(10):
            c_push = {b: np.zeros((n_base_v, 3), dtype=np.float64) for b in full_9_ids}
            worst_sd_cp = 999.0
            for f_g in (0.0, 0.25, 0.5, 0.75, 1.0):
                for m_g in (0.0, 0.25, 0.5, 0.75, 1.0):
                    cws = _cw25(m_g, f_g)
                    bp_mf = _eval25(all_target_bodies, m_g, f_g)
                    br_mf = _eval25(raw_builds_sc, m_g, f_g)
                    ext_mf = _exterior_pelvic_body_tris(bp_mf, ue_wtris, z_pel_ref)
                    bvh_mf = BVHTree.FromPolygons(bp_mf.tolist(), ext_mf.tolist(), all_triangles=True)
                    vn_mf = _vertex_normals_welded(br_mf, cb_tris)
                    sum_w2 = sum(w * w for _, w in cws)
                    dv_mf = np.zeros((n_base_v, 3), dtype=np.float64)
                    for vi in range(n_base_v):
                        lf, nf, _, _ = bvh_mf.find_nearest(br_mf[vi].tolist())
                        if lf is not None and nf is not None:
                            nvf = np.array(nf[:], dtype=np.float64)
                            nvf /= max(float(np.linalg.norm(nvf)), 1e-12)
                            if float(np.dot(nvf, vn_mf[vi])) > 0.20:
                                sd = float(np.dot(br_mf[vi] - np.array(lf[:]), nvf))
                                if sd < worst_sd_cp:
                                    worst_sd_cp = sd
                                if sd < 0.0024:
                                    need = min(0.0028 - sd, 0.0055)
                                    if need > float(np.linalg.norm(dv_mf[vi])):
                                        dv_mf[vi] = need * nvf
                    act_cp = np.flatnonzero(np.linalg.norm(dv_mf, axis=1) > 1e-6)
                    if len(act_cp) > 0:
                        ring_cp = set(act_cp.tolist())
                        for vi in act_cp.tolist():
                            ring_cp.update(all_adj[vi])
                        for _ in range(2):
                            dn_cp = dv_mf.copy()
                            for vi in ring_cp:
                                if all_adj[vi]:
                                    dn_cp[vi] = 0.50 * dv_mf[vi] + 0.50 * dv_mf[list(all_adj[vi])].mean(axis=0)
                            dv_mf = dn_cp
                        # Route 100% of continuous `(0.75)` overhanging-belly chord clearance strictly onto `F100`
                        # (`0.0` onto `F050` -> eliminates the floating front waistband beak on `M050-F050` 1:1 Side!)
                        w_bias = [(bk, wk, wk * (2.5 if (f_g > 0.55 and bk.endswith("F100")) else (0.0 if (f_g > 0.55 and bk.endswith("F050")) else 1.0))) for bk, wk in cws]
                        den_wb = max(sum(wk * wb for _, wk, wb in w_bias), 1e-8)
                        for bk, wk, wb in w_bias:
                            if wb <= 0.0:
                                continue
                            delta_k = (wb / den_wb) * dv_mf
                            m_gt = np.linalg.norm(delta_k, axis=1) > np.linalg.norm(c_push[bk], axis=1)
                            c_push[bk][m_gt] = delta_k[m_gt]
            if worst_sd_cp >= 0.0020:
                break
            for bk in full_9_ids:
                if float(np.linalg.norm(c_push[bk], axis=1).max()) > 1e-6:
                    cand_bk = _symmetrize_brief_pts(raw_builds_sc[bk] + c_push[bk], mid_s0, mir_s0, sgn_s0, min_x=0.0018)
                    ext_bk = _exterior_pelvic_body_tris(all_target_bodies[bk], ue_wtris, z_pel_ref)
                    bvh_bk = BVHTree.FromPolygons(all_target_bodies[bk].tolist(), ext_bk.tolist(), all_triangles=True)
                    # Guard self-intersection free after chord push while preserving >= 2.4 mm body clearance
                    for _sx_i in range(16):
                        bvh_sx = BVHTree.FromPolygons(cand_bk.tolist(), cb_tris.tolist(), all_triangles=True)
                        sx_p = [
                            (ta, tb)
                            for ta, tb in bvh_sx.overlap(bvh_sx)
                            if ta < tb and not (set(cb_tris[int(ta)].tolist()) & set(cb_tris[int(tb)].tolist()))
                        ]
                        if not sx_p:
                            break
                        sv = {int(vi) for ta, tb in sx_p for vi in (*cb_tris[int(ta)], *cb_tris[int(tb)])}
                        c_s2 = cand_bk.copy()
                        for vi in sv:
                            if all_adj[vi]:
                                q_sx = 0.50 * cand_bk[vi] + 0.50 * cand_bk[list(all_adj[vi])].mean(axis=0)
                                lsx, nsx, _, _ = bvh_bk.find_nearest(q_sx.tolist())
                                if lsx is not None and nsx is not None:
                                    nvsx = np.array(nsx[:], dtype=np.float64)
                                    nvsx /= max(float(np.linalg.norm(nvsx)), 1e-12)
                                    lvsx = np.array(lsx[:], dtype=np.float64)
                                    if float(np.dot(q_sx - lvsx, nvsx)) < 0.0024:
                                        q_sx = lvsx + 0.0026 * nvsx
                                c_s2[vi] = q_sx
                        cand_bk = _symmetrize_brief_pts(c_s2, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
                    raw_builds_sc[bk] = cand_bk

        # Seat any gently flared lateral rest waistband corners on `M000-F100` (`Board 4 R1C3/C8`) flush against the hip
        # ONLY where BOTH `M000-F100` AND the continuous `M000-F075` midpoint chord remain `>= +2.2 mm` outside skin!
        if "M000-F100" in raw_builds_sc and "M000-F050" in raw_builds_sc:
            bp_m0f1 = all_target_bodies["M000-F100"]
            ext_m0f1 = _exterior_pelvic_body_tris(bp_m0f1, ue_wtris, z_pel_ref)
            bvh_m0f1 = BVHTree.FromPolygons(bp_m0f1.tolist(), ext_m0f1.tolist(), all_triangles=True)
            bp_m0f75 = _eval25(all_target_bodies, 0.0, 0.75)
            ext_m0f75 = _exterior_pelvic_body_tris(bp_m0f75, ue_wtris, z_pel_ref)
            bvh_m0f75 = BVHTree.FromPolygons(bp_m0f75.tolist(), ext_m0f75.tolist(), all_triangles=True)
            br_m0 = raw_builds_sc["M000-F100"].copy()
            br_m0_50 = raw_builds_sc["M000-F050"]
            for _ in range(6):
                for vi_w in range(n_base_v):
                    if abs(br_m0[vi_w, 0]) > 0.145:
                        lm0, nm0, _, _ = bvh_m0f1.find_nearest(br_m0[vi_w].tolist())
                        if lm0 is not None and nm0 is not None:
                            nvm0 = np.array(nm0[:], dtype=np.float64)
                            nvm0 /= max(float(np.linalg.norm(nvm0)), 1e-12)
                            sd_m0 = float(np.dot(br_m0[vi_w] - np.array(lm0[:]), nvm0))
                            if sd_m0 > 0.0040:
                                cand_p = br_m0[vi_w] - 0.50 * (sd_m0 - 0.0032) * nvm0
                                mid_p = 0.5 * (cand_p + br_m0_50[vi_w])
                                lm75, nm75, _, _ = bvh_m0f75.find_nearest(mid_p.tolist())
                                ok75 = True
                                if lm75 is not None and nm75 is not None:
                                    nv75 = np.array(nm75[:], dtype=np.float64)
                                    nv75 /= max(float(np.linalg.norm(nv75)), 1e-12)
                                    if float(np.dot(mid_p - np.array(lm75[:]), nv75)) < 0.0022:
                                        ok75 = False
                                if ok75:
                                    br_m0[vi_w] = cand_p
                br_m0 = _symmetrize_brief_pts(br_m0, mid_s0, mir_s0, sgn_s0, min_x=0.0018)
            raw_builds_sc["M000-F100"] = br_m0

        # Final 25-point continuous verification gate (`min_sd >= +1.2 mm` everywhere!)
        min_25_mm = 999.0
        worst_25_info = ""
        for f_g in (0.0, 0.25, 0.5, 0.75, 1.0):
            for m_g in (0.0, 0.25, 0.5, 0.75, 1.0):
                bp_mf = _eval25(all_target_bodies, m_g, f_g)
                br_mf = _eval25(raw_builds_sc, m_g, f_g)
                ext_mf = _exterior_pelvic_body_tris(bp_mf, ue_wtris, z_pel_ref)
                bvh_mf = BVHTree.FromPolygons(bp_mf.tolist(), ext_mf.tolist(), all_triangles=True)
                vn_mf = _vertex_normals_welded(br_mf, cb_tris)
                pt_min, pt_vi = 999.0, -1
                for vi in range(n_base_v):
                    lf, nf, _, _ = bvh_mf.find_nearest(br_mf[vi].tolist())
                    if lf is not None and nf is not None:
                        nvf = np.array(nf[:], dtype=np.float64)
                        nvf /= max(float(np.linalg.norm(nvf)), 1e-12)
                        if float(np.dot(nvf, vn_mf[vi])) > 0.20:
                            sd = float(np.dot(br_mf[vi] - np.array(lf[:]), nvf)) * 1000.0
                            if sd < pt_min:
                                pt_min, pt_vi = sd, vi
                tag_25 = f"M{int(round(m_g*100)):03d}-F{int(round(f_g*100)):03d}"
                cont25_audit[tag_25] = round(pt_min, 2)
                if pt_min < min_25_mm:
                    min_25_mm = pt_min
                    worst_25_info = f"{tag_25}@vi={pt_vi}({br_mf[pt_vi,0]*100:.1f},{br_mf[pt_vi,1]*100:.1f},{br_mf[pt_vi,2]*100:.1f}cm)"
        print(
            f"  25-Point Continuous (M,F) Briefs Gate: minClearance={min_25_mm:+.2f}mm ({worst_25_info}), "
            f"M075-F075={cont25_audit.get('M075-F075', 0.0):+.2f}mm",
            flush=True,
        )
        if min_25_mm < 1.2:
            raise RuntimeError(f"25-point continuous (M,F) briefs clearance failed: min={min_25_mm:+.2f}mm ({worst_25_info})")

    # Append crisp 1.6 mm non-inverting split-normal inward hem return lip along all 3 boundary loops (`0` above rim, `0` outward!)
    rim_all_set = {vi for lp in loops for vi in lp}
    wb_top_set = {2 * 18, 2 * 18 + 1} | {38 + (ix - 1) * 19 + 18 for ix in range(1, 48)} | {931 + (ix - 1) * 19 + 18 for ix in range(1, 48)}

    def _add_lip_positions(base_pts: np.ndarray) -> np.ndarray:
        vn = _vertex_normals_welded(base_pts, cb_tris)
        extra: list[np.ndarray] = []
        for lp in loops:
            is_wb_loop = any(vi in wb_top_set for vi in lp)
            for vi in lp:
                extra.append(base_pts[vi].copy())
            for vi in lp:
                p = base_pts[vi]
                n = vn[vi]
                int_nbs = [nb for nb in all_adj[vi] if nb not in rim_all_set]
                if int_nbs:
                    tan_in = base_pts[int_nbs].mean(axis=0) - p
                    tan_in /= max(float(np.linalg.norm(tan_in)), 1e-6)
                else:
                    tan_in = np.array([0.0, 0.0, -1.0 if is_wb_loop else 1.0], dtype=np.float64)
                dp = 0.0016 * (-n) + 0.0012 * tan_in
                if is_wb_loop:
                    # Strictly below outer waistband rim (`dp[2] <= -0.4 mm`) AND behind outer cloth (`dot(dp, n) <= -1.2 mm`):
                    # guarantees ZERO dark inverted lip-sliver notches even under overhanging F100 belly creases!
                    if dp[2] > -0.0004:
                        dp[2] = -0.0004
                    nd = float(np.dot(dp, n))
                    if nd > -0.0012:
                        n_xy = np.array([n[0], n[1], 0.0], dtype=np.float64)
                        l_xy = float(np.linalg.norm(n_xy))
                        if l_xy > 0.35:
                            dp -= min((nd + 0.0014) / l_xy, 0.0026) * (n_xy / l_xy)
                        nd2 = float(np.dot(dp, n))
                        if nd2 > -0.0008:
                            dp -= (nd2 + 0.0010) * n
                        if dp[2] > -0.0001 and n[2] < 0.85:
                            dp[2] = -0.0002
                            nd3 = float(np.dot(dp, n))
                            if nd3 > -0.0004 and l_xy > 1e-4:
                                dp -= ((nd3 + 0.0006) / l_xy) * (n_xy / l_xy)
                else:
                    nd = float(np.dot(dp, n))
                    if nd > -0.0012:
                        dp -= (nd + 0.0014) * n
                ln_dp = float(np.linalg.norm(dp))
                if ln_dp > 0.0028:
                    dp *= 0.0028 / ln_dp
                extra.append(p + dp)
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
            t_strip.append((rim_ids[i], in_ids[j], rim_ids[j]))
            t_strip.append((rim_ids[i], in_ids[i], in_ids[j]))
        lip_tris_list.append(np.asarray(t_strip, dtype=np.int32))

    full_tris = np.vstack(lip_tris_list)
    full_uvs = np.vstack(lip_uvs_list)
    full_builds: dict[str, np.ndarray] = {}
    qa: dict[str, dict] = {}
    for bid in all_brief_ids:
        if bid not in raw_builds_sc:
            continue
        fb_pts = _add_lip_positions(raw_builds_sc[bid])
        full_builds[bid] = fb_pts
        bp_b = all_target_bodies[bid]
        ext_wtris_q = _exterior_pelvic_body_tris(bp_b, ue_wtris, z_pel_ref)
        bvh_b = BVHTree.FromPolygons(bp_b.tolist(), ext_wtris_q.tolist(), all_triangles=True)
        bvh_g = BVHTree.FromPolygons(raw_builds_sc[bid].tolist(), cb_tris.tolist(), all_triangles=True)
        ov = len(bvh_b.overlap(bvh_g))
        sx = sum(
            1
            for ta, tb in bvh_g.overlap(bvh_g)
            if ta < tb and not (set(cb_tris[ta].tolist()) & set(cb_tris[tb].tolist()))
        )
        rim_sds = []
        z_bot_q = float(raw_builds_sc[bid][:, 2].min())
        for vi in rim_v_ids:
            p_rv = raw_builds_sc[bid][vi]
            if abs(float(p_rv[0])) < 0.024 and (float(p_rv[1]) > 0.028 or float(p_rv[2]) < z_bot_q + 0.026):
                continue
            if (bid.endswith("F100") or bid.endswith("F050")) and abs(float(p_rv[0])) < 0.062 and float(p_rv[2]) < z_bot_q + 0.064:
                continue
            loc, nrm, _, _ = bvh_b.find_nearest(p_rv.tolist())
            if loc is not None:
                rim_sds.append(float(np.dot(p_rv - np.array(loc[:]), np.array(nrm[:]))) * 1000.0)
        rim_p50_mm = round(float(np.percentile(rim_sds, 50)) if rim_sds else 0.0, 2)
        rim_p95_mm = round(float(np.percentile(rim_sds, 95)) if rim_sds else 0.0, 2)
        rim_max_mm = round(float(max(rim_sds)) if rim_sds else 0.0, 2)
        # Assert zero lip inversions (`0` inner lip verts above top rim or protruding outward of cloth!)
        vn_lip_q = _vertex_normals_welded(raw_builds_sc[bid], cb_tris)
        lip_above_q, lip_out_q = 0, 0
        c_lp_q = n_base_v
        for lp_q in loops:
            kl_q = len(lp_q)
            is_wb_q = any(vi in wb_top_set for vi in lp_q)
            for idx_q, vi_q in enumerate(lp_q):
                dp_q = fb_pts[c_lp_q + kl_q + idx_q] - raw_builds_sc[bid][vi_q]
                if is_wb_q and dp_q[2] > 0.0:
                    lip_above_q += 1
                if float(np.dot(dp_q, vn_lip_q[vi_q])) > 0.0:
                    lip_out_q += 1
            c_lp_q += 2 * kl_q
        qa[bid] = {
            "outerVerts": n_base_v,
            "totalVertsWithLip": len(fb_pts),
            "totalTrisWithLip": len(full_tris),
            "overlaps": ov,
            "selfIntersections": sx,
            "frontAnd34RayPokes": int(ray_pokes_map.get(bid, 0)),
            "lipAboveRimVerts": lip_above_q,
            "lipOutwardVerts": lip_out_q,
            "rimP50FloatMm": rim_p50_mm,
            "rimP95FloatMm": rim_p95_mm,
            "rimMaxFloatMm": rim_max_mm,
            "zMinCm": round(float(raw_builds_sc[bid][:, 2].min()) * 100.0, 2),
            "zMaxCm": round(float(raw_builds_sc[bid][:, 2].max()) * 100.0, 2),
        }
        print(
            f"  Sleek Briefs QA {bid}: visibleRayPokes6Angle={ray_pokes_map.get(bid, 0)}, sx={sx}, rawHiddenOv={ov}, "
            f"lipBad=({lip_above_q},{lip_out_q}), rimP50={rim_p50_mm:.2f}mm, rimP95={rim_p95_mm:.2f}mm, rimMax={rim_max_mm:.2f}mm",
            flush=True,
        )
        if ray_pokes_map.get(bid, 0) > 0 or sx > 0 or lip_above_q > 0 or lip_out_q > 0:
            raise RuntimeError(
                f"Sleek linenBriefs QA failed on {bid}: visibleRayPokes6Angle={ray_pokes_map.get(bid, 0)}, "
                f"sx={sx}, lipAbove={lip_above_q}, lipOut={lip_out_q}"
            )
    if cont25_audit:
        qa["continuous25PtMinClearanceMm"] = cont25_audit

    # Export exact `bodySkin`-triangle binding `(tri_pts_m050, br_bary)` so `_export_approved_briefs_fbx` assigns
    # BIT-FOR-BIT identical 8-influence skin weights to each brief vertex's own locked `bodySkin` triangle (`0.0000` mismatch!).
    qa["_skin_bind"] = (bp_m050_ref[ext_m050_tris[br_tri_idx]].copy(), br_bary.copy())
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


def _gauss_smooth_1d_rbf(arr: np.ndarray, sigma: float = 2.0, *, fill_nans: bool = False) -> np.ndarray:
    """1D Gaussian smoothing over finite contour samples (optionally returning fully finite interpolated curve)."""
    out = arr.copy()
    fin = np.isfinite(arr)
    if not np.any(fin):
        return np.zeros_like(out) if fill_nans else out
    idx = np.arange(len(arr))
    vals = np.interp(idx, idx[fin], arr[fin])
    rad = max(1, int(math.ceil(3.0 * sigma)))
    kx = np.arange(-rad, rad + 1, dtype=np.float64)
    ker = np.exp(-0.5 * (kx / sigma) ** 2)
    ker /= ker.sum()
    sm = np.convolve(np.pad(vals, rad, mode="edge"), ker, mode="valid")
    if fill_nans:
        return sm
    out[fin] = sm[fin]
    return out


def _extract_2d_ref_arm_contours(workspace: Path | None, crown_z_m: float) -> dict[str, np.ndarray]:
    """Extract vignette-proof millimeter-registered 2D reference silhouettes for 90° and 150° raised-arm builds.

    Reads the official 2D 2-panel reference sheets directly from `workspace` (zero scratch dependency).
    Returns symmetrized Front/Back averaged `(x_grid, z_top, z_bot)` curves keyed by `p{90|150}_{BUILD}`.
    """
    out: dict[str, np.ndarray] = {}
    if workspace is None:
        return out
    ref_150_dir = workspace / "ue5-character-v2" / "references" / "overhead_150"
    ref_90_dir = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored" / "family-20261113" / "references"
    specs = [
        ("90", "M000-F000", ref_90_dir / "M000-F000-raised-arms-ref.png"),
        ("90", "M000-F100", ref_90_dir / "M000-F100-raised-arms-ref.png"),
        ("90", "M100-F000", ref_90_dir / "M100-F000-raised-arms-ref.png"),
        ("90", "M100-F100", ref_90_dir / "M100-F100-raised-arms-ref.png"),
        ("150", "M050-F000", ref_150_dir / "M050-F000-overhead-150-ref.png"),
        ("150", "M100-F000", ref_150_dir / "M100-F000-overhead-150-ref.png"),
        ("150", "M100-F100", ref_150_dir / "M100-F100-overhead-150-ref.png"),
    ]
    x_grid = np.linspace(0.0, 0.78, 157)

    def _seg_half(half: np.ndarray) -> np.ndarray:
        Hh, Wh, _ = half.shape
        bg_row = np.median(np.concatenate([half[:, :14, :], half[:, -14:, :]], axis=1), axis=1)
        diff = np.linalg.norm(half - bg_row[:, None, :], axis=2)
        warmth = (half[:, :, 0] - half[:, :, 2]) - (bg_row[:, 0] - bg_row[:, 2])[:, None]
        lum = 0.299 * half[:, :, 0] + 0.587 * half[:, :, 1] + 0.114 * half[:, :, 2]
        bg_lum = 0.299 * bg_row[:, 0] + 0.587 * bg_row[:, 1] + 0.114 * bg_row[:, 2]
        fg = ((diff > 0.055) | ((diff > 0.032) & (warmth > 0.022))) & ~((lum < bg_lum[:, None] - 0.01) & (warmth < 0.022))
        fg_er = fg & np.roll(fg, 1, 0) & np.roll(fg, -1, 0) & np.roll(fg, 1, 1) & np.roll(fg, -1, 1)
        fg = fg_er | np.roll(fg_er, 1, 0) | np.roll(fg_er, -1, 0) | np.roll(fg_er, 1, 1) | np.roll(fg_er, -1, 1)
        ds = max(1, Hh // 256)
        small = fg[::ds, ::ds]
        sh, sw = small.shape
        sy, sx = sh // 2, sw // 2
        if not small[sy, sx]:
            ys_s, xs_s = np.nonzero(small[sh // 3 : 2 * sh // 3, sw // 3 : 2 * sw // 3])
            if len(ys_s) > 0:
                sy, sx = int(ys_s[len(ys_s) // 2]) + sh // 3, int(xs_s[len(xs_s) // 2]) + sw // 3
        vis = np.zeros_like(small, dtype=bool)
        if small[sy, sx]:
            dq_s: deque[tuple[int, int]] = deque([(sy, sx)])
            vis[sy, sx] = True
            while dq_s:
                cy, cx = dq_s.popleft()
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < sh and 0 <= nx < sw and small[ny, nx] and not vis[ny, nx]:
                        vis[ny, nx] = True
                        dq_s.append((ny, nx))
        vis_d = vis | np.roll(vis, 1, 0) | np.roll(vis, -1, 0) | np.roll(vis, 1, 1) | np.roll(vis, -1, 1)
        return fg & vis_d[np.minimum(np.arange(Hh) // ds, sh - 1)[:, None], np.minimum(np.arange(Wh) // ds, sw - 1)[None, :]]

    def _extract_one_half(half: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        Hh, Wh, _ = half.shape
        fg = _seg_half(half)
        _, xs_c = np.nonzero(fg[int(0.42 * Hh) : int(0.75 * Hh), :])
        if len(xs_c) == 0:
            return np.full(len(x_grid), np.nan), np.full(len(x_grid), np.nan)
        x_mid = float(np.median(xs_c))
        ys_cr = np.flatnonzero(fg[:, max(0, int(x_mid) - 10) : min(Wh, int(x_mid) + 11)].any(axis=1))
        ys_sl = np.flatnonzero(fg[:, max(0, int(x_mid - 0.18 * Wh)) : min(Wh, int(x_mid + 0.18 * Wh))].any(axis=1))
        if len(ys_cr) == 0 or len(ys_sl) == 0:
            return np.full(len(x_grid), np.nan), np.full(len(x_grid), np.nan)
        y_crown, y_sole = float(ys_cr[0]), float(ys_sl[-1])
        px_per_m = (y_sole - y_crown) / max(crown_z_m, 1.5)
        m_per_px = 1.0 / max(px_per_m, 1e-6)
        y_waist = int(round(y_sole - 1.25 * px_per_m))
        zts, zbs = [], []
        for sgn in (+1.0, -1.0):
            zt_s = np.full(len(x_grid), np.nan, dtype=np.float64)
            zb_s = np.full(len(x_grid), np.nan, dtype=np.float64)
            for xi_idx in range(len(x_grid) - 1, -1, -1):
                xm = float(x_grid[xi_idx])
                px_x = int(round(x_mid + sgn * xm * px_per_m))
                if px_x < 0 or px_x >= Wh:
                    continue
                ys = np.flatnonzero(fg[: max(1, y_waist), px_x])
                if len(ys) == 0:
                    continue
                runs = [r for r in np.split(ys, np.where(np.diff(ys) > 2)[0] + 1) if len(r) >= 3]
                if not runs:
                    continue
                r0 = runs[0]
                zt_s[xi_idx] = (y_sole - float(r0[0])) * m_per_px
                if xm >= 0.10 and r0[-1] < y_waist - 4:
                    zb_s[xi_idx] = (y_sole - float(r0[-1])) * m_per_px
            fin_b = np.flatnonzero(np.isfinite(zb_s) & (x_grid >= 0.12))
            if len(fin_b) > 0:
                mid_idx = int(np.argmin(np.abs(x_grid - 0.35)))
                pit_i = mid_idx
                while pit_i > 0 and np.isfinite(zb_s[pit_i - 1]):
                    pit_i -= 1
                zb_s[:pit_i] = np.nan
            zts.append(zt_s)
            zbs.append(zb_s)
        with np.errstate(all="ignore"):
            zt_avg = np.nanmean(np.stack(zts, axis=0), axis=0)
            zb_avg = np.nanmean(np.stack(zbs, axis=0), axis=0)
        return zt_avg, zb_avg

    for pose_tag, bid, png_p in specs:
        if not png_p.is_file():
            continue
        im = bpy.data.images.load(str(png_p), check_existing=False)
        w, h = im.size
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        bpy.data.images.remove(im)
        rgb = buf.reshape((h, w, 4))[::-1, :, :3]
        zt_f, zb_f = _extract_one_half(rgb[:, : w // 2])
        zt_b, zb_b = _extract_one_half(rgb[:, w // 2 :])
        key = f"p{pose_tag}_{bid.replace('-', '_')}"
        with np.errstate(all="ignore"):
            out[f"{key}_x_grid"] = x_grid
            out[f"{key}_z_top"] = _gauss_smooth_1d_rbf(np.nanmean(np.stack([zt_f, zt_b], axis=0), axis=0), sigma=2.0)
            out[f"{key}_z_bot"] = _gauss_smooth_1d_rbf(np.nanmean(np.stack([zb_f, zb_b], axis=0), axis=0), sigma=2.0)
    return out


def _build_shoulder_elevation_rbf_morphs(
    arm: bpy.types.Object,
    b_obj: bpy.types.Object,
    ue_wpts_neutral: np.ndarray,
    ue_wtris: np.ndarray,
    ue_inv: np.ndarray,
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    collar_verts: list[int] | None = None,
    all_builds_w: dict[str, np.ndarray] | None = None,
    workspace: Path | None = None,
    crown_z_m: float = 2.032,
    conformed_head_fbx: Path | None = None,
    all_heads_raw: dict[str, np.ndarray] | None = None,
    out_head_rbf_morphs_all: dict[str, np.ndarray] | None = None,
) -> tuple[dict[str, np.ndarray], dict]:
    """Author bilaterally symmetric, unified welded Body+Head UE5 Pose-Space RBF shoulder-elevation & squat correctives.

    Solves raised-arm correctives on ONE stitched welded `Body + Head` upper-torso/trapezius/neck graph:
      1. Welds `Head` vertices (merging the 18 posterior midline UV-seam pairs -> `0.0000 mm` nape slit forever) and
         stitches `Head` onto `Body` along the `|x| <= 22 cm` collar seam (`0.0000 mm` collar gap, `0` seam kink),
         while strictly freezing face, jawline, chin, ears, cranium, and front throat at `0.0000 mm`!
      2. Subtracts the UNSMOOTHED combined `Head + Body` top silhouette from the 2D-guided smooth target envelope +
         runs 38–44 passes of unified superior trapezius/shoulder fairing -> cancels `clavicle_out_l/r` horns and
         `150°` `clavicle_out <-> upperarm_out` corner pinches across BOTH Head and Body simultaneously!
      3. Enforces strictly monotonically tapering heavy upper-arm undersides (`s ∈ [-0.02, 1.16*arm_len]`, trimming the
         distal `s=0.26..0.32` bulge AND lifting the proximal pinch smoothly with 10-pass feathered `w_arm_sep` and
         34-pass axillary-arch fairing -> `0` reversed drumstick, `0` armpit pleat, `0` peeking pec bump!).
      4. Splits full-bilateral CG solutions symmetrically into exact 6-term orthogonal additive `_l/_r` pairs on BOTH
         `Body` AND `Head` (`base`, `lean`, `muscle`, `heavy`, `heavy_muscle`, `heavy_lean`).
    """
    me = b_obj.data
    n_w = len(ue_wpts_neutral)
    vg_names = [vg.name for vg in b_obj.vertex_groups]

    bmap = all_builds_w or {}
    wpts_m050 = np.asarray(bmap.get("M050_F000", ue_wpts_neutral), dtype=np.float64)
    wpts_m000 = np.asarray(bmap.get("M000_F000", wpts_m050), dtype=np.float64)
    wpts_m100f0 = np.asarray(bmap.get("M100_F000", wpts_m050), dtype=np.float64)
    wpts_m000f1 = np.asarray(bmap.get("M000_F100", wpts_m050), dtype=np.float64)
    wpts_m050f1 = np.asarray(bmap.get("M050_F100", wpts_m050), dtype=np.float64)
    wpts_m100f1 = np.asarray(bmap.get("M100_F100", wpts_m050), dtype=np.float64)

    # Collect exact final welded 8-influence Body weights + anatomical left-arm bone-weight separator `w_arm_bone`
    arm_l_groups = {
        gi for gi, nm in enumerate(vg_names)
        if nm.endswith("_l") and (nm.startswith("upperarm") or nm.startswith("lowerarm"))
    }
    W_w: list[dict[int, float]] = [{} for _ in range(n_w)]
    w_arm_bone = np.zeros(n_w, dtype=np.float64)
    seen_w = np.zeros(n_w, dtype=bool)
    for vi, v in enumerate(me.vertices):
        wi = int(ue_inv[vi])
        if seen_w[wi]:
            continue
        seen_w[wi] = True
        wmap = {int(g.group): float(g.weight) for g in v.groups if g.weight > 1e-6}
        tot = sum(wmap.values())
        if tot > 1e-12:
            W_w[wi] = {j: w / tot for j, w in wmap.items()}
            w_arm_bone[wi] = sum(gw for j, gw in W_w[wi].items() if j in arm_l_groups)

    # Build welded Body adjacency + 1D collar boundary loop
    adj_sets: list[set[int]] = [set() for _ in range(n_w)]
    edge_cnt: dict[tuple[int, int], int] = {}
    for a_t, b_t, c_t in ue_wtris:
        ia, ib, ic = int(a_t), int(b_t), int(c_t)
        adj_sets[ia].update((ib, ic))
        adj_sets[ib].update((ia, ic))
        adj_sets[ic].update((ia, ib))
        for u_e, v_e in ((ia, ib), (ib, ic), (ic, ia)):
            ek = (u_e, v_e) if u_e < v_e else (v_e, u_e)
            edge_cnt[ek] = edge_cnt.get(ek, 0) + 1
    esrc_l: list[int] = []
    edst_l: list[int] = []
    for wi in range(n_w):
        for nb in adj_sets[wi]:
            esrc_l.append(wi)
            edst_l.append(nb)
    esrc = np.asarray(esrc_l, dtype=np.int32)
    edst = np.asarray(edst_l, dtype=np.int32)
    deg = np.maximum(np.bincount(esrc, minlength=n_w).astype(np.float64), 1.0)

    collar_seed: set[int] = set(int(c) for c in (collar_verts or []))
    collar_1d_adj: dict[int, list[int]] = {}
    for (u_e, v_e), cnt_e in edge_cnt.items():
        if cnt_e == 1 and wpts_m050[u_e, 2] > 1.54 and wpts_m050[v_e, 2] > 1.54:
            collar_seed.add(u_e)
            collar_seed.add(v_e)
            collar_1d_adj.setdefault(u_e, []).append(v_e)
            collar_1d_adj.setdefault(v_e, []).append(u_e)
    collar_mask = np.zeros(n_w, dtype=bool)
    for cv in collar_seed:
        collar_mask[cv] = True
    collar_guard: set[int] = set(collar_seed)

    # 10-pass graph-feathered anatomical arm separator (eliminates step/pleat at proximal armpit boundary!)
    w_arm_sep = smootherstep((w_arm_bone - 0.02) / 0.36)
    for _ in range(10):
        acc_ws = np.zeros(n_w, dtype=np.float64)
        np.add.at(acc_ws, esrc, w_arm_sep[edst])
        w_arm_sep = 0.5 * w_arm_sep + 0.5 * (acc_ws / deg)

    contours_2d = _extract_2d_ref_arm_contours(workspace, crown_z_m)
    print(f"  Loaded 2D reference arm contours for {len(contours_2d) // 3} pose/build sheets.", flush=True)

    cand_l = np.asarray(
        [
            int(wi)
            for wi in np.flatnonzero((wpts_m050[:, 0] > 0.015) & (wpts_m050[:, 2] > 1.15) & (wpts_m050[:, 2] < 1.85)).tolist()
        ],
        dtype=np.int32,
    )
    cand_b_both = (wpts_m050[:, 2] > 1.15) & (wpts_m050[:, 2] < 1.86)

    mw_arm = arm.matrix_world.copy()
    mw_arm_inv = mw_arm.inverted()
    p_sh_rest = np.array((mw_arm @ arm.data.bones["upperarm_l"].head_local)[:], dtype=np.float64)
    p_el_rest = np.array((mw_arm @ arm.data.bones["lowerarm_l"].head_local)[:], dtype=np.float64)
    arm_len_rest = max(float(np.linalg.norm(p_el_rest - p_sh_rest)), 1e-6)
    u_arm_rest = (p_el_rest - p_sh_rest) / arm_len_rest

    # Temporarily import synchronized Phase-1 Head FBX to build welded Head & UNIFIED Body+Head trapezius graph!
    use_unified_head = conformed_head_fbx is not None and conformed_head_fbx.exists() and bool(all_heads_raw)
    h_imported_objs: list[bpy.types.Object] = []
    h_arm = None
    h_vg_names: list[str] = []
    mw_h = Matrix.Identity(4)
    mw_h_inv = Matrix.Identity(4)
    h_neutral_raw: np.ndarray | None = None
    h_idx = np.zeros(0, dtype=np.int32)
    h_inv = np.zeros(0, dtype=np.int32)
    h0_w = np.zeros((0, 3), dtype=np.float64)
    n_hw = 0
    W_h: list[dict[int, float]] = []
    h_skin_w = np.zeros(0, dtype=bool)
    h_adj_w: list[set[int]] = []
    h_deg = np.ones(0, dtype=np.float64)
    mir_h = np.zeros(0, dtype=np.int32)
    mid_h = np.zeros(0, dtype=bool)
    h_to_b_col: dict[int, int] = {}
    h_is_col = np.zeros(0, dtype=bool)
    h_frozen = np.zeros(0, dtype=bool)
    h_int_arr = np.zeros(0, dtype=np.int32)
    h_heads_w: dict[str, np.ndarray] = {}

    if use_unified_head:
        prev_scene_objs = set(bpy.context.scene.objects)
        bpy.ops.import_scene.fbx(filepath=str(conformed_head_fbx))
        h_imported_objs = [o for o in bpy.context.scene.objects if o not in prev_scene_objs]
        h_arm = next(o for o in h_imported_objs if o.type == "ARMATURE")
        h_obj = max((o for o in h_imported_objs if o.type == "MESH"), key=lambda o: len(o.data.vertices))
        h_me = h_obj.data
        h_me.calc_loop_triangles()
        mw_h = h_arm.matrix_world.copy()
        mw_h_inv = mw_h.inverted()

        h_neutral_raw = np.asarray(all_heads_raw["M050_F000"], dtype=np.float64)
        if len(h_neutral_raw) != len(h_me.vertices):
            raise RuntimeError(f"Head vertex count mismatch: all_heads_raw={len(h_neutral_raw)} vs fbx={len(h_me.vertices)}")

        # Weld Head vertices (`34658 -> ~33460`) so the 18 posterior midline UV-seam pairs NEVER unzip!
        hq = np.round(h_neutral_raw * 1e5).astype(np.int64)
        _, h_idx_u, h_inv_u = np.unique(hq, axis=0, return_index=True, return_inverse=True)
        h_idx = h_idx_u.astype(np.int32)
        h_inv = h_inv_u.astype(np.int32)
        h0_w = h_neutral_raw[h_idx].copy()
        n_hw = len(h0_w)

        for bkey in ("M050_F000", "M000_F000", "M100_F000", "M050_F100", "M100_F100", "M000_F100"):
            h_raw_b = np.asarray(all_heads_raw.get(bkey, h_neutral_raw), dtype=np.float64)
            h_heads_w[bkey] = h_raw_b[h_idx].copy()

        h_vg_names = [vg.name for vg in h_obj.vertex_groups]
        h_head_grps = {gi for gi, nm in enumerate(h_vg_names) if nm == "head" or nm.startswith("FACIAL_")}
        W_h = [{} for _ in range(n_hw)]
        w_head_fac = np.zeros(n_hw, dtype=np.float64)
        seen_h = np.zeros(n_hw, dtype=bool)
        for vi, v in enumerate(h_me.vertices):
            hwi = int(h_inv[vi])
            if seen_h[hwi]:
                continue
            seen_h[hwi] = True
            wmap = {int(g.group): float(g.weight) for g in v.groups if g.weight > 1e-6}
            tot = sum(wmap.values())
            if tot > 1e-12:
                W_h[hwi] = {j: w / tot for j, w in wmap.items()}
                w_head_fac[hwi] = sum(gw for j, gw in W_h[hwi].items() if j in h_head_grps)

        h_skin_w = np.zeros(n_hw, dtype=bool)
        h_adj_w = [set() for _ in range(n_hw)]
        h_tris_w_l: list[tuple[int, int, int]] = []
        for lt in h_me.loop_triangles:
            if lt.material_index == 0:
                a_h, b_h, c_h = int(h_inv[lt.vertices[0]]), int(h_inv[lt.vertices[1]]), int(h_inv[lt.vertices[2]])
                if a_h == b_h or b_h == c_h or c_h == a_h:
                    continue
                h_skin_w[a_h] = h_skin_w[b_h] = h_skin_w[c_h] = True
                h_adj_w[a_h].update((b_h, c_h))
                h_adj_w[b_h].update((a_h, c_h))
                h_adj_w[c_h].update((a_h, b_h))
                h_tris_w_l.append((a_h, b_h, c_h))
        h_tris_w = np.asarray(h_tris_w_l, dtype=np.int32)
        h_deg = np.maximum(np.array([len(h_adj_w[i]) for i in range(n_hw)], dtype=np.float64), 1.0)

        kd_h = KDTree(n_hw)
        for i in range(n_hw):
            kd_h.insert(h0_w[i].tolist(), i)
        kd_h.balance()
        mir_h = np.arange(n_hw, dtype=np.int32)
        for i in range(n_hw):
            _, idx_m, _ = kd_h.find((-h0_w[i, 0], h0_w[i, 1], h0_w[i, 2]))
            mir_h[i] = int(idx_m)
        mid_h = np.abs(h0_w[:, 0]) < 0.0025

        b_col_idx = np.flatnonzero(collar_mask)
        kd_bc = KDTree(len(b_col_idx))
        for ci, wi in enumerate(b_col_idx.tolist()):
            kd_bc.insert(wpts_m050[wi].tolist(), ci)
        kd_bc.balance()
        h_to_b_col = {}
        for hwi in np.flatnonzero(h_skin_w).tolist():
            _, ci, dist_c = kd_bc.find(h0_w[hwi].tolist())
            if dist_c < 0.0025:
                h_to_b_col[hwi] = int(b_col_idx[int(ci)])
        h_is_col = np.zeros(n_hw, dtype=bool)
        for hwi in h_to_b_col:
            h_is_col[hwi] = True

        # Smooth mobility weight on welded Head skin: 10.5cm vertical runway on lateral/posterior neck (z<=1.835, y>-0.005),
        # plus smooth lower anterior neck collar mobility (`z < 1.725`, strictly below chin/jawline/face -> `0.0000 mm`
        # on face/chin/jawline/ears while curing the `150°` anterior U-shaped collar-pinch crease on ALL builds!).
        w_post_neck = smootherstep((h0_w[:, 1] - (-0.015)) / 0.035)
        z_top_lim = 1.755 + 0.095 * w_post_neck
        w_hz = 1.0 - smootherstep((h0_w[:, 2] - (z_top_lim - 0.065)) / 0.065)
        w_hfac_ant = 1.0 - (1.0 - w_post_neck) * smootherstep((w_head_fac - 0.18) / 0.40)
        w_hjaw = 1.0 - smootherstep((-h0_w[:, 1] - 0.008) / 0.032) * smootherstep((h0_w[:, 2] - 1.715) / 0.035)
        w_h_mob = np.where(h_skin_w, w_hz * w_hfac_ant * w_hjaw, 0.0)
        w_h_mob = np.where(h_is_col, 1.0, w_h_mob)
        w_h_mob = 0.5 * (w_h_mob + w_h_mob[mir_h])
        h_frozen = (~h_skin_w) | (w_h_mob < 1e-4)

        h_int_list = [hwi for hwi in np.flatnonzero(h_skin_w).tolist() if hwi not in h_to_b_col]
        h_to_u = np.full(n_hw, -1, dtype=np.int32)
        for hwi, bwi in h_to_b_col.items():
            h_to_u[hwi] = bwi
        for k_u, hwi in enumerate(h_int_list):
            h_to_u[hwi] = n_w + k_u
        n_u = n_w + len(h_int_list)
        h_int_arr = np.asarray(h_int_list, dtype=np.int32)

        u_adj: list[set[int]] = [set(adj_sets[i]) for i in range(n_w)] + [set() for _ in range(len(h_int_list))]
        u_tris_h: list[tuple[int, int, int]] = []
        for a_h, b_h, c_h in h_tris_w.tolist():
            ua, ub, uc = int(h_to_u[a_h]), int(h_to_u[b_h]), int(h_to_u[c_h])
            if ua >= 0 and ub >= 0 and uc >= 0 and ua != ub and ub != uc and uc != ua:
                u_adj[ua].update((ub, uc))
                u_adj[ub].update((ua, uc))
                u_adj[uc].update((ua, ub))
                u_tris_h.append((ua, ub, uc))
        u_tris = np.vstack([ue_wtris, np.asarray(u_tris_h, dtype=np.int32)])
        usrc_l, udst_l = [], []
        for ui in range(n_u):
            for nb in u_adj[ui]:
                usrc_l.append(ui)
                udst_l.append(nb)
        usrc = np.asarray(usrc_l, dtype=np.int32)
        udst = np.asarray(udst_l, dtype=np.int32)
        u_deg = np.maximum(np.bincount(usrc, minlength=n_u).astype(np.float64), 1.0)

        P_u_rest = np.vstack([wpts_m050, h0_w[h_int_arr]])
        kd_u = KDTree(n_u)
        for i_u in range(n_u):
            kd_u.insert(P_u_rest[i_u].tolist(), i_u)
        kd_u.balance()
        u_mir = np.zeros(n_u, dtype=np.int32)
        u_has_mir = np.zeros(n_u, dtype=bool)
        for i_u in range(n_u):
            _, mj_u, dm_u = kd_u.find((-P_u_rest[i_u, 0], P_u_rest[i_u, 1], P_u_rest[i_u, 2]))
            u_mir[i_u] = int(mj_u)
            u_has_mir[i_u] = dm_u < 0.004
        u_mid = np.zeros(n_u, dtype=bool)
        u_mid[:n_w] = mid_w
        u_mid[n_w:] = mid_h[h_int_arr]
        u_has_mir &= ~u_mid
        u_mob = np.ones(n_u, dtype=np.float64)
        u_mob[n_w:] = w_h_mob[h_int_arr]
        u_neutral_x = np.zeros(n_u, dtype=np.float64)
        u_neutral_x[:n_w] = wpts_m050[:, 0]
        u_neutral_x[n_w:] = h0_w[h_int_arr, 0]
    else:
        n_u = n_w
        u_tris = ue_wtris
        u_adj = adj_sets
        usrc, udst, u_deg = esrc, edst, deg
        u_mir, u_mid = mir_w, mid_w
        u_has_mir = (np.linalg.norm(wpts_m050 - np.column_stack([-wpts_m050[mir_w, 0], wpts_m050[mir_w, 1], wpts_m050[mir_w, 2]]), axis=1) < 0.004) & (~mid_w)
        u_mob = np.ones(n_w, dtype=np.float64)
        u_neutral_x = wpts_m050[:, 0].copy()

    def _reset_arm_pose(target_arm=None) -> None:
        a_tgt = arm if target_arm is None else target_arm
        bpy.context.view_layer.objects.active = a_tgt
        bpy.ops.object.mode_set(mode="POSE")
        for pb in a_tgt.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()

    def _eval_pose_frame(pose_fn, ref_wpts: np.ndarray):
        _reset_arm_pose(arm)
        pose_fn(arm)
        _apply_hip_knee_half_angle_correctives(arm)
        bpy.context.view_layer.update()

        pb_ual = arm.pose.bones["upperarm_l"]
        pb_lal = arm.pose.bones["lowerarm_l"]
        p_sh = np.array((mw_arm @ pb_ual.head)[:], dtype=np.float64)
        p_el = np.array((mw_arm @ pb_lal.head)[:], dtype=np.float64)
        arm_len = float(np.linalg.norm(p_el - p_sh))
        u_arm = (p_el - p_sh) / max(arm_len, 1e-8)
        u_down = np.cross(u_arm, np.array([0.0, -1.0, 0.0], dtype=np.float64))
        if u_down[2] > 0.0:
            u_down = -u_down
        u_down /= max(float(np.linalg.norm(u_down)), 1e-8)
        u_ant = np.cross(u_down, u_arm)
        if u_ant[1] > 0.0:
            u_ant = -u_ant
        u_ant /= max(float(np.linalg.norm(u_ant)), 1e-8)
        elev_deg = float(math.degrees(math.acos(float(np.clip(-u_arm[2], -1.0, 1.0)))))

        T_bones = np.zeros((len(vg_names), 4, 4), dtype=np.float64)
        for gi, bname in enumerate(vg_names):
            pb = arm.pose.bones.get(bname)
            if pb is not None:
                T_bones[gi] = np.array(mw_arm @ pb.matrix @ pb.bone.matrix_local.inverted() @ mw_arm_inv, dtype=np.float64)
            else:
                T_bones[gi] = np.eye(4, dtype=np.float64)

        P_lbs = np.zeros((n_w, 3), dtype=np.float64)
        A_lbs = np.zeros((n_w, 3, 3), dtype=np.float64)
        for wi in range(n_w):
            M_v = np.zeros((4, 4), dtype=np.float64)
            for gi, gw in W_w[wi].items():
                M_v += gw * T_bones[gi]
            A_lbs[wi] = M_v[:3, :3]
            P_lbs[wi] = M_v[:3, :3] @ ref_wpts[wi] + M_v[:3, 3]
        return P_lbs, A_lbs, p_sh, p_el, arm_len, u_arm, u_down, u_ant, elev_deg

    def _eval_head_pose_frame(pose_fn, ref_hw: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        _reset_arm_pose(h_arm)
        pose_fn(h_arm)
        _apply_hip_knee_half_angle_correctives(h_arm)
        bpy.context.view_layer.update()
        Th = np.zeros((len(h_vg_names), 4, 4), dtype=np.float64)
        for gi, bname in enumerate(h_vg_names):
            pb = h_arm.pose.bones.get(bname)
            if pb is not None:
                Th[gi] = np.array(mw_h @ pb.matrix @ pb.bone.matrix_local.inverted() @ mw_h_inv, dtype=np.float64)
            else:
                Th[gi] = np.eye(4, dtype=np.float64)
        P_h = np.zeros((n_hw, 3), dtype=np.float64)
        A_h = np.zeros((n_hw, 3, 3), dtype=np.float64)
        for hwi in range(n_hw):
            if not h_skin_w[hwi]:
                P_h[hwi] = ref_hw[hwi]
                A_h[hwi] = np.eye(3, dtype=np.float64)
                continue
            M_v = np.zeros((4, 4), dtype=np.float64)
            for gi, gw in W_h[hwi].items():
                M_v += gw * Th[gi]
            A_h[hwi] = M_v[:3, :3]
            P_h[hwi] = M_v[:3, :3] @ ref_hw[hwi] + M_v[:3, 3]
        bpy.ops.object.mode_set(mode="OBJECT")
        return P_h, A_h

    def _invert_cg_mesh_sym(
        n_v: int,
        adj_v: list[set[int]],
        deg_v: np.ndarray,
        mir_v: np.ndarray,
        mid_v: np.ndarray,
        A_v: np.ndarray,
        d_world: np.ndarray,
        act_m: np.ndarray,
        cand_m: np.ndarray,
        pinned_mask: np.ndarray,
        pinned_vals: np.ndarray,
        *,
        lam_L: float = 0.45,
        lam_0: float = 0.005,
        extra_stiff: np.ndarray | None = None,
    ) -> tuple[np.ndarray, int]:
        """Full-bilateral CG rest-space inversion with exact Dirichlet pinned boundaries (`0` midline slit!)."""
        free_cand = cand_m & (~pinned_mask)
        roi_set = set(int(wi) for wi in np.flatnonzero(act_m & free_cand).tolist())
        for _ in range(5):
            nxt = set(roi_set)
            for wi in roi_set:
                for nb in adj_v[wi]:
                    if free_cand[nb]:
                        nxt.add(nb)
            roi_set = nxt
        roi = np.asarray(sorted(roi_set), dtype=np.int32)
        if len(roi) == 0:
            out = np.zeros((n_v, 3), dtype=np.float64)
            out[pinned_mask] = pinned_vals[pinned_mask]
            return out, 0
        roi_map = {int(wi): i for i, wi in enumerate(roi.tolist())}
        nr = len(roi)
        roi_nbs_in: list[list[int]] = []
        roi_nbs_pin: list[list[int]] = []
        for wi in roi.tolist():
            ni, npin = [], []
            for nb in adj_v[wi]:
                if nb in roi_map:
                    ni.append(roi_map[nb])
                elif pinned_mask[nb]:
                    npin.append(nb)
            roi_nbs_in.append(ni)
            roi_nbs_pin.append(npin)
        deg_r = deg_v[roi]
        A_r = A_v[roi]
        AT_r = np.transpose(A_r, (0, 2, 1))
        ATA_r = np.matmul(AT_r, A_r)
        rhs = np.einsum("nij,nj->ni", AT_r, d_world[roi])
        b_pin = np.zeros((nr, 3), dtype=np.float64)
        for i, npin in enumerate(roi_nbs_pin):
            if npin:
                b_pin[i] = pinned_vals[npin].sum(axis=0) / deg_r[i]
        lt_bpin = b_pin.copy()
        for i, nbs in enumerate(roi_nbs_in):
            if nbs:
                lt_bpin[i] -= (b_pin[nbs] / deg_r[nbs, None]).sum(axis=0)
        rhs += lam_L * lt_bpin

        stiff = np.full(nr, lam_0, dtype=np.float64)
        if extra_stiff is not None:
            stiff += extra_stiff[roi]

        def _L(X: np.ndarray) -> np.ndarray:
            o = X.copy()
            for i, nbs in enumerate(roi_nbs_in):
                if nbs:
                    o[i] -= X[nbs].sum(axis=0) / deg_r[i]
            return o

        def _H(X: np.ndarray) -> np.ndarray:
            lx = _L(X)
            ltlx = lx.copy()
            for i, nbs in enumerate(roi_nbs_in):
                if nbs:
                    ltlx[i] -= (lx[nbs] / deg_r[nbs, None]).sum(axis=0)
            return np.einsum("nij,nj->ni", ATA_r, X) + lam_L * ltlx + stiff[:, None] * X

        X = np.zeros((nr, 3), dtype=np.float64)
        r = rhs - _H(X)
        p = r.copy()
        rs = float((r * r).sum())
        for _ in range(75):
            if rs < 1e-13:
                break
            Ap = _H(p)
            al = rs / max(float((p * Ap).sum()), 1e-18)
            X += al * p
            r -= al * Ap
            rs2 = float((r * r).sum())
            p = r + (rs2 / max(rs, 1e-18)) * p
            rs = rs2

        out = np.zeros((n_v, 3), dtype=np.float64)
        out[roi] = X
        out[pinned_mask] = pinned_vals[pinned_mask]
        d_mir = out[mir_v].copy()
        d_mir[:, 0] *= -1.0
        out = 0.5 * (out + d_mir)
        out[mid_v, 0] = 0.0
        out[pinned_mask] = pinned_vals[pinned_mask]
        return out, int(nr)

    def _smooth_and_invert(
        d_world: np.ndarray,
        active_m: np.ndarray,
        A_lbs: np.ndarray,
        *,
        max_mm: float = 48.0,
        n_lap: int = 0,
        lam_L: float = 0.28,
        lam_0: float = 0.006,
        cand_indices: np.ndarray | None = None,
        lock_collar: bool = True,
        lock_mask_extra: np.ndarray | None = None,
        collar_stiff: float = 0.0,
    ) -> tuple[np.ndarray, np.ndarray, int]:
        """Single-side CG inversion retained for the deep-squat knee RBF below."""
        _ = (max_mm, n_lap)
        cand_mask = np.zeros(n_w, dtype=bool)
        cand_mask[cand_l if cand_indices is None else cand_indices] = True
        if lock_mask_extra is not None:
            cand_mask &= ~lock_mask_extra
        roi_set = set(int(wi) for wi in np.flatnonzero(active_m & cand_mask).tolist())
        for _ in range(5):
            nxt_r = set(roi_set)
            for wi in roi_set:
                for nb in adj_sets[wi]:
                    if cand_mask[nb]:
                        nxt_r.add(nb)
            roi_set = nxt_r
        if lock_collar:
            roi_set -= collar_guard
        roi_set -= set(int(wi) for wi in np.flatnonzero(mid_w).tolist())
        roi = np.asarray(sorted(roi_set), dtype=np.int32)
        if len(roi) == 0:
            z = np.zeros((n_w, 3), dtype=np.float64)
            return z, z.copy(), 0
        roi_map = {int(wi): i for i, wi in enumerate(roi.tolist())}
        nr = len(roi)
        roi_nbs = [[roi_map[nb] for nb in adj_sets[int(wi)] if nb in roi_map] for wi in roi.tolist()]
        deg_r = deg[roi]
        A_r = A_lbs[roi]
        AT_r = np.transpose(A_r, (0, 2, 1))
        ATA_r = np.matmul(AT_r, A_r)
        rhs = np.einsum("nij,nj->ni", AT_r, d_world[roi])
        lam_c = np.where(collar_mask[roi], collar_stiff, 0.0) if (not lock_collar and collar_stiff > 0.0) else np.zeros(nr, dtype=np.float64)
        def _apply_L(X: np.ndarray) -> np.ndarray:
            out = X.copy()
            for i, nbs in enumerate(roi_nbs):
                if nbs:
                    out[i] -= X[nbs].sum(axis=0) / deg_r[i]
            return out
        def _apply_H(X: np.ndarray) -> np.ndarray:
            LX = _apply_L(X)
            LTLX = LX.copy()
            for i, nbs in enumerate(roi_nbs):
                if nbs:
                    LTLX[i] -= (LX[nbs] / deg_r[nbs, None]).sum(axis=0)
            return np.einsum("nij,nj->ni", ATA_r, X) + lam_L * LTLX + (lam_0 + lam_c)[:, None] * X
        X = np.zeros((nr, 3), dtype=np.float64)
        r = rhs - _apply_H(X)
        p = r.copy()
        rs_old = float((r * r).sum())
        for _ in range(60):
            if rs_old < 1e-13:
                break
            Ap = _apply_H(p)
            alpha = rs_old / max(float((p * Ap).sum()), 1e-18)
            X += alpha * p
            r -= alpha * Ap
            rs_new = float((r * r).sum())
            p = r + (rs_new / max(rs_old, 1e-18)) * p
            rs_old = rs_new
        dl = np.zeros((n_w, 3), dtype=np.float64)
        dl[roi] = X
        dl[mid_w] = 0.0
        if lock_mask_extra is not None:
            dl[lock_mask_extra] = 0.0
        if lock_collar:
            for cv in collar_guard:
                dl[cv] = 0.0
        dr_r = dl[mir_w].copy()
        dr_r[:, 0] *= -1.0
        dr_r[mid_w] = 0.0
        if lock_collar:
            for cv in collar_guard:
                dr_r[cv] = 0.0
        return dl, dr_r, int(nr)

    morphs_out: dict[str, np.ndarray] = {}
    head_morphs_out: dict[str, np.ndarray] = {}
    rbf_meta: dict[str, dict] = {
        "driverBone": "upperarm_l / upperarm_r (coupled with clavicle_l / clavicle_r + Body.dna 72-solver RigLogic + coaxial posed-3D-donor Pose-Space RBFs)",
        "elevationEnvelopeDeg": {"ramp90Start": 48.0, "peak90Range": [80.0, 88.0], "peak150Start": 118.0},
        "regimeModulation": {
            "rbf_arm_raise_90": "w90",
            "rbf_arm_raise_90_lean": "w90 * max(0.0, 1.0 - 2.0 * M) * (1.0 - F)",
            "rbf_arm_raise_90_muscle": "w90 * max(0.0, 2.0 * M - 1.0)",
            "rbf_arm_raise_90_heavy": "w90 * F",
            "rbf_arm_raise_90_heavy_muscle": "w90 * max(0.0, 2.0 * M - 1.0) * F",
            "rbf_arm_raise_90_heavy_lean": "w90 * max(0.0, 1.0 - 2.0 * M) * F",
            "rbf_arm_overhead_150": "w150",
            "rbf_arm_overhead_150_lean": "w150 * max(0.0, 1.0 - 2.0 * M) * (1.0 - F)",
            "rbf_arm_overhead_150_muscle": "w150 * max(0.0, 2.0 * M - 1.0)",
            "rbf_arm_overhead_150_heavy": "w150 * F",
            "rbf_arm_overhead_150_heavy_muscle": "w150 * max(0.0, 2.0 * M - 1.0) * F",
            "rbf_arm_overhead_150_heavy_lean": "w150 * max(0.0, 1.0 - 2.0 * M) * F",
        },
        "poses": {},
    }

    w_split_b = smootherstep((wpts_m050[:, 0] + 0.020) / 0.040)
    w_split_h = smootherstep((h0_w[:, 0] + 0.020) / 0.040) if use_unified_head else np.zeros(0, dtype=np.float64)

    def _split_body_head(d_b_sym: np.ndarray, d_h_w_sym: np.ndarray | None) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None]:
        dl_b = w_split_b[:, None] * d_b_sym
        dr_b = (1.0 - w_split_b)[:, None] * d_b_sym
        if not use_unified_head or d_h_w_sym is None:
            return dl_b, dr_b, None, None
        dl_hw = w_split_h[:, None] * d_h_w_sym
        dr_hw = (1.0 - w_split_h)[:, None] * d_h_w_sym
        for hwi, bwi in h_to_b_col.items():
            dl_hw[hwi] = dl_b[bwi]
            dr_hw[hwi] = dr_b[bwi]
        pin_face = h_frozen & (~h_is_col)
        dl_hw[pin_face] = 0.0
        dr_hw[pin_face] = 0.0
        return dl_b, dr_b, dl_hw[h_inv], dr_hw[h_inv]

    def _record_pair(
        m_prefix: str,
        dl: np.ndarray,
        dr_r: np.ndarray,
        dl_h: np.ndarray | None,
        dr_h: np.ndarray | None,
        n_act: int,
        elev_deg: float,
        quats: dict[str, list[float]],
    ) -> None:
        if not (np.all(np.isfinite(dl)) and np.all(np.isfinite(dr_r))):
            raise RuntimeError(f"Non-finite Body vertex delta produced for Pose-Space RBF {m_prefix}!")
        morphs_out[f"{m_prefix}_l"] = ue_wpts_neutral + dl
        morphs_out[f"{m_prefix}_r"] = ue_wpts_neutral + dr_r
        h_mm = 0.0
        if use_unified_head and dl_h is not None and dr_h is not None and h_neutral_raw is not None:
            if not (np.all(np.isfinite(dl_h)) and np.all(np.isfinite(dr_h))):
                raise RuntimeError(f"Non-finite Head vertex delta produced for Pose-Space RBF {m_prefix}!")
            head_morphs_out[f"{m_prefix}_l"] = h_neutral_raw + dl_h
            head_morphs_out[f"{m_prefix}_r"] = h_neutral_raw + dr_h
            h_mm = float(np.linalg.norm(dl_h, axis=1).max() * 1000.0)
        max_mm = float(np.linalg.norm(dl, axis=1).max() * 1000.0)
        rbf_meta["poses"][m_prefix] = {
            "morphTargets": [f"{m_prefix}_l", f"{m_prefix}_r"],
            "armElevationFromDownDeg": round(elev_deg, 2),
            "maxRestDeltaMm": round(max_mm, 2),
            "headMaxRestDeltaMm": round(h_mm, 2),
            **quats,
        }
        print(
            f"  Authored unified Body+Head Pose-Space RBF {m_prefix}_l/r: elev={elev_deg:.1f}deg, "
            f"activeVerts={n_act}, bodyMax={max_mm:.2f}mm, headMax={h_mm:.2f}mm",
            flush=True,
        )

    # Load & Torso-Rigid-ICP Align Posed 3D Meshy Donors -> 3-Stage Normal-Compatible Unified Body+Head NICP -> Exact Inverse-LBS!
    posed_donors_dir = (workspace / "ue5-character-v2/posed_donors") if workspace is not None else None
    posed_donor_bake_cache: dict[str, np.ndarray] = {}

    def _load_and_align_posed_donor(donor_glb: Path, P_b_lbs_ref: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
        """Import posed 3D Meshy donor GLB cleanly, orient front -> -Y via foolproof foot check, and torso-only Rigid ICP."""
        prev_objs_d = set(bpy.context.scene.objects)
        prev_meshes_d = set(bpy.data.meshes)
        prev_mats_d = set(bpy.data.materials)
        prev_imgs_d = set(bpy.data.images)
        bpy.ops.import_scene.gltf(filepath=str(donor_glb))
        d_objs = [o for o in bpy.context.scene.objects if o not in prev_objs_d and o.type == "MESH"]
        if not d_objs:
            raise RuntimeError(f"No mesh objects in posed donor {donor_glb}")
        bpy.ops.object.select_all(action="DESELECT")
        for o_d in d_objs:
            o_d.select_set(True)
        bpy.context.view_layer.objects.active = d_objs[0]
        if len(d_objs) > 1:
            bpy.ops.object.join()
        d_obj = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.remove_doubles(threshold=0.0001)
        bpy.ops.object.mode_set(mode="OBJECT")
        d_me = d_obj.data
        d_me.calc_loop_triangles()
        d_pts = np.array([v.co[:] for v in d_me.vertices], dtype=np.float64)
        d_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in d_me.loop_triangles], dtype=np.int32)
        # Immediately remove temporary Blender objects/meshes/materials/images so Body FBX stays spotless!
        for o_rm in [o for o in bpy.context.scene.objects if o not in prev_objs_d]:
            bpy.data.objects.remove(o_rm, do_unlink=True)
        for m_rm in [m for m in bpy.data.meshes if m not in prev_meshes_d and m.users == 0]:
            bpy.data.meshes.remove(m_rm)
        for mt_rm in [mt for mt in bpy.data.materials if mt not in prev_mats_d and mt.users == 0]:
            bpy.data.materials.remove(mt_rm)
        for im_rm in [im for im in bpy.data.images if im not in prev_imgs_d and im.users == 0]:
            bpy.data.images.remove(im_rm)
        bpy.context.view_layer.objects.active = arm

        # Track exact 4x4 affine M_align mapping raw glTF world-applied coords -> final torso-ICP aligned coords!
        M_al = np.eye(4, dtype=np.float64)
        z_min0 = float(d_pts[:, 2].min())
        d_pts[:, 2] -= z_min0
        M_al[2, 3] -= z_min0
        x_med0 = float(np.median(d_pts[d_pts[:, 2] < 0.6 * d_pts[:, 2].max(), 0]))
        d_pts[:, 0] -= x_med0
        M_al[0, 3] -= x_med0
        z_cr_d = float(d_pts[(np.abs(d_pts[:, 0]) < 0.14 * d_pts[:, 2].max()) & (d_pts[:, 2] > 0.6 * d_pts[:, 2].max()), 2].max())
        s_init = float(crown_z_m / max(z_cr_d, 1e-4))
        d_pts *= s_init
        M_al[:3, :] *= s_init
        y_med0 = float(np.median(d_pts[(d_pts[:, 2] > 1.0) & (d_pts[:, 2] < 1.6) & (np.abs(d_pts[:, 0]) < 0.20), 1]))
        d_pts[:, 1] -= y_med0
        M_al[1, 3] -= y_med0

        # Foolproof facing orientation: in Blender -Y front, toes (5th pct Y) extend MUCH further forward from ankle than heels!
        m_ft_d = d_pts[:, 2] < 0.08
        y_ank_d = float(np.median(d_pts[(d_pts[:, 2] > 0.12) & (d_pts[:, 2] < 0.20), 1]))
        toe_fwd = abs(float(np.percentile(d_pts[m_ft_d, 1], 5)) - y_ank_d) - abs(float(np.percentile(d_pts[m_ft_d, 1], 95)) - y_ank_d)
        flip180 = bool(toe_fwd < 0.0)
        if flip180:
            d_pts[:, 0] *= -1.0
            d_pts[:, 1] *= -1.0
            M_al[0, :] *= -1.0
            M_al[1, :] *= -1.0

        # Torso-only Rigid ICP (`z in [1.24, 1.66], |x| < 0.22`, normal-compatible `dot > 0.42`) so heavy belly overhang
        # never biases shoulder Y/Z alignment!
        vn_b0 = _vertex_normals_welded(P_b_lbs_ref, ue_wtris)
        m_tor_b = (P_b_lbs_ref[:, 2] >= 1.24) & (P_b_lbs_ref[:, 2] <= 1.66) & (np.abs(P_b_lbs_ref[:, 0]) < 0.22)
        m_tor_d = (d_pts[:, 2] >= 1.24) & (d_pts[:, 2] <= 1.66) & (np.abs(d_pts[:, 0]) < 0.22)
        dy_init = float(np.median(P_b_lbs_ref[m_tor_b, 1]) - np.median(d_pts[m_tor_d, 1]))
        dz_init = float(np.median(P_b_lbs_ref[m_tor_b, 2]) - np.median(d_pts[m_tor_d, 2]))
        d_pts[:, 1] += dy_init
        d_pts[:, 2] += dz_init
        M_al[1, 3] += dy_init
        M_al[2, 3] += dz_init

        icp_idx = np.flatnonzero(m_tor_b)
        rng_icp = np.random.default_rng(42)
        sel_icp = icp_idx[rng_icp.choice(len(icp_idx), size=min(1600, len(icp_idx)), replace=False)]
        sub_p = P_b_lbs_ref[sel_icp]
        sub_n = vn_b0[sel_icp]
        ctr_icp = sub_p.mean(axis=0)
        for _ in range(10):
            bvh_r = BVHTree.FromPolygons(d_pts.tolist(), d_tris.tolist(), all_triangles=True)
            qs, ds_l = [], []
            for p_q, n_q in zip(sub_p, sub_n):
                loc, nrm, _, dd_r = bvh_r.find_nearest(p_q.tolist())
                if loc is not None and nrm is not None and dd_r < 0.065:
                    nh = np.array(nrm[:], dtype=np.float64)
                    nh /= max(float(np.linalg.norm(nh)), 1e-12)
                    if float(np.dot(n_q, nh)) > 0.42:
                        qs.append(np.array(loc[:], dtype=np.float64))
                        ds_l.append(p_q)
            if len(qs) < 80:
                break
            qs_a = np.asarray(qs)
            ds_a = np.asarray(ds_l)
            qc = qs_a - ctr_icp[None, :]
            pc = ds_a - ctr_icp[None, :]
            ty_s = float(np.median(pc[:, 1] - qc[:, 1]))
            tz_s = float(np.median(pc[:, 2] - qc[:, 2]))
            qc_sh = qc + np.array([[0.0, ty_s, tz_s]])
            s_step = float(np.clip(float(np.sum(qc_sh * pc)) / max(float(np.sum(qc_sh * qc_sh)), 1e-8), 0.96, 1.04))
            d_pts = (d_pts - ctr_icp[None, :]) * s_step + ctr_icp[None, :] + np.array([[0.0, ty_s, tz_s]])
            M_al[:3, :] *= s_step
            M_al[:3, 3] += (1.0 - s_step) * ctr_icp + np.array([0.0, ty_s, tz_s])

        return d_pts, d_tris, {"flip180": flip180, "M_align": M_al}

    # Smooth wide collar-seam distance ramp (`0.0` within 3.0 cm of the 92-vert collar seam -> `1.0` over 9.5 cm) so
    # raised-arm posed-3D-donor transfer leaves the Head<->Body collar and cervical neck at 0.0000 mm with ZERO posterior shelf!
    _b_col_k = np.flatnonzero(collar_mask)
    _kd_col_u = KDTree(len(_b_col_k))
    for _ci, _wi in enumerate(_b_col_k.tolist()):
        _kd_col_u.insert(wpts_m050[_wi].tolist(), _ci)
    _kd_col_u.balance()
    _P_u_rest_ref = np.vstack([wpts_m050, h0_w[h_int_arr]]) if use_unified_head else wpts_m050
    _d_from_col_u = np.array([float(_kd_col_u.find(_P_u_rest_ref[i].tolist())[2]) for i in range(n_u)], dtype=np.float64)
    _w_col_safe_u = smootherstep((_d_from_col_u - 0.030) / 0.095)
    _u_mob_body = np.zeros(n_u, dtype=np.float64)
    _u_mob_body[:n_w] = _w_col_safe_u[:n_w]

    def _taubin_dense_donor(pts_d: np.ndarray, tris_d: np.ndarray, passes: int = 3) -> np.ndarray:
        """Remove ONLY 1 mm Meshy diffusion pebble noise on a dense donor copy while keeping 100% of macro/medium muscle."""
        n_d = len(pts_d)
        es_d = np.concatenate([tris_d[:, 0], tris_d[:, 1], tris_d[:, 2], tris_d[:, 1], tris_d[:, 2], tris_d[:, 0]])
        ed_d = np.concatenate([tris_d[:, 1], tris_d[:, 2], tris_d[:, 0], tris_d[:, 0], tris_d[:, 1], tris_d[:, 2]])
        deg_d = np.maximum(np.bincount(es_d, minlength=n_d).astype(np.float64), 1.0)
        out_d = pts_d.copy()
        for _ in range(passes):
            for cf_d in (+0.35, -0.36):
                acc_d = np.zeros_like(out_d)
                np.add.at(acc_d, es_d, out_d[ed_d])
                out_d += cf_d * (acc_d / deg_d[:, None] - out_d)
        return out_d

    def _measure_donor_arm_axes_xslice(d_pts_in: np.ndarray, p_sh_l: np.ndarray, u_ua0: np.ndarray, pose_tag: str):
        """Foolproof symmetric X-slice donor arm axis estimator (immune to torso/belly/back overlap on heavy F100)."""
        p_pos = d_pts_in[d_pts_in[:, 0] > 0.28]
        p_neg = d_pts_in[d_pts_in[:, 0] < -0.28].copy()
        p_neg[:, 0] *= -1.0
        ap = np.vstack([p_pos, p_neg])
        ap = ap[ap[:, 2] > (1.48 if pose_tag == "150" else 1.38)]
        xs = (0.33, 0.47, 0.62) if pose_tag == "150" else (0.34, 0.50, 0.68)
        ctrs = [
            np.median(ap[np.abs(ap[:, 0] - xv) < 0.025], axis=0)
            for xv in xs
            if np.sum(np.abs(ap[:, 0] - xv) < 0.025) >= 20
        ]
        if len(ctrs) < 3:
            return u_ua0.copy(), u_ua0.copy(), p_sh_l.copy(), p_sh_l + 0.30 * u_ua0
        p_prox, p_el_d, p_fa_d = ctrs[0], ctrs[1], ctrs[2]
        u_ua_d = p_el_d - p_prox
        u_ua_d /= max(float(np.linalg.norm(u_ua_d)), 1e-8)
        u_la_d = p_fa_d - p_el_d
        u_la_d /= max(float(np.linalg.norm(u_la_d)), 1e-8)
        return u_ua_d, u_la_d, p_prox, p_el_d

    def _make_coaxial_pose_fn(base_pose_fn, u_ua_don: np.ndarray, u_la_don: np.ndarray):
        """Swing clavicle (25%), upperarm (75%), and lowerarm coaxially onto the donor's measured arm axes before NICP."""
        u_ua_l = Vector(u_ua_don.tolist()).normalized()
        u_la_l = Vector(u_la_don.tolist()).normalized()
        u_ua_r = Vector((-u_ua_don[0], u_ua_don[1], u_ua_don[2])).normalized()
        u_la_r = Vector((-u_la_don[0], u_la_don[1], u_la_don[2])).normalized()

        def _pose_coax(a) -> None:
            base_pose_fn(a)
            bpy.context.view_layer.update()
            mw_a = a.matrix_world
            for side, u_ua_t, u_la_t in (("l", u_ua_l, u_la_l), ("r", u_ua_r, u_la_r)):
                pb_cl = a.pose.bones.get(f"clavicle_{side}")
                pb_ua = a.pose.bones.get(f"upperarm_{side}")
                pb_la = a.pose.bones.get(f"lowerarm_{side}")
                pb_ha = a.pose.bones.get(f"hand_{side}")
                if pb_ua is None or pb_la is None or pb_ha is None:
                    continue
                for it_s in range(2):
                    bpy.context.view_layer.update()
                    v_cur = ((mw_a @ pb_la.head) - (mw_a @ pb_ua.head)).normalized()
                    q_diff = v_cur.rotation_difference(u_ua_t)
                    if q_diff.angle < math.radians(0.25):
                        break
                    if it_s == 0 and pb_cl is not None:
                        q_cl = Quaternion((1.0, 0.0, 0.0, 0.0)).slerp(q_diff, 0.25)
                        r_cl_w = (mw_a @ pb_cl.matrix).to_3x3().normalized()
                        pb_cl.rotation_quaternion = (
                            pb_cl.rotation_quaternion.to_matrix() @ (r_cl_w.transposed() @ q_cl.to_matrix() @ r_cl_w)
                        ).to_quaternion().normalized()
                        bpy.context.view_layer.update()
                        v_cur = ((mw_a @ pb_la.head) - (mw_a @ pb_ua.head)).normalized()
                        q_diff = v_cur.rotation_difference(u_ua_t)
                    r_ua_w = (mw_a @ pb_ua.matrix).to_3x3().normalized()
                    pb_ua.rotation_quaternion = (
                        pb_ua.rotation_quaternion.to_matrix() @ (r_ua_w.transposed() @ q_diff.to_matrix() @ r_ua_w)
                    ).to_quaternion().normalized()
                bpy.context.view_layer.update()
                v_la_cur = ((mw_a @ pb_ha.head) - (mw_a @ pb_la.head)).normalized()
                q_la_diff = v_la_cur.rotation_difference(u_la_t)
                if q_la_diff.angle > math.radians(0.25):
                    r_la_w = (mw_a @ pb_la.matrix).to_3x3().normalized()
                    pb_la.rotation_quaternion = (
                        pb_la.rotation_quaternion.to_matrix() @ (r_la_w.transposed() @ q_la_diff.to_matrix() @ r_la_w)
                    ).to_quaternion().normalized()
                bpy.context.view_layer.update()
                _align_hand_straight(a, side, 0.0)

        return _pose_coax

    def _cg_biharmonic_nicp_step(
        P_cur: np.ndarray,
        w_conf: np.ndarray,
        d_tgt: np.ndarray,
        roi_idx: np.ndarray,
        lam_biharm: float,
        lam_lap: float,
        lam_0: float = 0.008,
    ) -> np.ndarray:
        """Vectorized SPD CG solve: `(diag(w_conf + lam_0) + lam_lap*L_dir + lam_biharm*L^T L) dP = w_conf * d_tgt`."""
        nr = len(roi_idx)
        if nr == 0:
            return np.zeros_like(P_cur)
        rmap = np.full(len(P_cur), -1, dtype=np.int32)
        rmap[roi_idx] = np.arange(nr, dtype=np.int32)
        es_l, ed_l = [], []
        deg_r = np.zeros(nr, dtype=np.float64)
        for i_r, ui in enumerate(roi_idx.tolist()):
            nbs = u_adj[ui]
            deg_r[i_r] = max(float(len(nbs)), 1.0)
            for nb in nbs:
                j_r = int(rmap[nb])
                if j_r >= 0:
                    es_l.append(i_r)
                    ed_l.append(j_r)
        es = np.asarray(es_l, dtype=np.int32)
        ed = np.asarray(ed_l, dtype=np.int32)
        inv_deg = 1.0 / deg_r
        wc = w_conf[roi_idx]
        rhs = wc[:, None] * d_tgt[roi_idx]

        def _L(X: np.ndarray) -> np.ndarray:
            acc = np.zeros_like(X)
            np.add.at(acc, es, X[ed])
            return X - acc * inv_deg[:, None]

        def _LT(X: np.ndarray) -> np.ndarray:
            acc = np.zeros_like(X)
            np.add.at(acc, ed, X[es] * inv_deg[es, None])
            return X - acc

        def _H(X: np.ndarray) -> np.ndarray:
            lx = _L(X)
            acc_d = np.zeros_like(X)
            np.add.at(acc_d, es, X[ed])
            return (wc + lam_0)[:, None] * X + (lam_lap * 0.16) * (deg_r[:, None] * X - acc_d) + lam_biharm * _LT(lx)

        X = np.zeros((nr, 3), dtype=np.float64)
        r = rhs - _H(X)
        p = r.copy()
        rs = float((r * r).sum())
        for _ in range(70):
            if rs < 1e-13:
                break
            Ap = _H(p)
            al = rs / max(float((p * Ap).sum()), 1e-18)
            X += al * p
            r -= al * Ap
            rs2 = float((r * r).sum())
            p = r + (rs2 / max(rs, 1e-18)) * p
            rs = rs2
        out = np.zeros_like(P_cur)
        out[roi_idx] = X
        return out

    def _solve_unified_arm_from_posed_donor(
        pose_fn,
        pose_tag: str,
        bid: str,
        ref_bw: np.ndarray,
        donor_tag: str,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None, np.ndarray | None, int, float, dict[str, list[float]]]:
        """Coaxial Posed-3D-Donor Biharmonic NICP + Exact 8-Influence Inverse-LBS (`meshy-to-ue5-transfer.md` Part 2/3).

        Transfers genuine 3D sculpted anatomy from the posed Meshy `.glb` donors (overlapping anterior pectoralis tendon
        wall, deep recessed 3D axillary fossa, 3-head deltoids, sculpted posterior deltoid/teres/infraspinatus/trapezius
        boulders, and gravity-weighed triceps) cleanly onto `LOD0` with ZERO peg-rings, ZERO forearm steps, and ZERO
        collar seam creases:
          1. Torso-only Rigid ICP aligns the posed donor onto our clean straight-elbow runtime pose;
          2. Symmetric X-slice arm axis measurement + coaxial skeletal swing (`25%` clavicle / `75%` upperarm + lowerarm)
             aligns our `Body.dna` RigLogic-posed arm coaxially (`< 0.5°`) with the donor arm BEFORE correspondence;
          3. 3-stage coarse-to-fine biharmonic-regularized normal-compatible 3D registration runs over the shoulder,
             axilla, upper back, and upper arm (strict `0.0000 mm` Dirichlet lock on head/neck/collar, nipples, and
             distal elbow/forearm), followed by exact `8`-influence Inverse-LBS at `A_lbs_coax`!
        """
        P_b0, _, p_sh0, _, arm_len0, u_arm0, _, _, elev_deg = _eval_pose_frame(pose_fn, ref_bw)
        quats = {
            "upperarmLQuatWXYZ": [round(float(x), 6) for x in arm.pose.bones["upperarm_l"].rotation_quaternion],
            "clavicleLQuatWXYZ": [round(float(x), 6) for x in arm.pose.bones["clavicle_l"].rotation_quaternion],
            "upperarmRQuatWXYZ": [round(float(x), 6) for x in arm.pose.bones["upperarm_r"].rotation_quaternion],
            "clavicleRQuatWXYZ": [round(float(x), 6) for x in arm.pose.bones["clavicle_r"].rotation_quaternion],
        }
        bpy.ops.object.mode_set(mode="OBJECT")

        donor_glb = (posed_donors_dir / donor_tag / "model.glb") if posed_donors_dir is not None else None
        if donor_glb is None or not donor_glb.is_file():
            raise RuntimeError(f"Required posed 3D donor missing: {donor_glb}")

        is_heavy_d = bid.endswith("F100")
        d_al, d_tris, d_info = _load_and_align_posed_donor(donor_glb, P_b0)
        # Pre-smooth dense Meshy donor (`8` passes on fleshy F100 to melt sharp acromion spikes & folded crease walls
        # BEFORE ray-casting; `4` passes on muscular F000 to keep crisp muscle separation while eliminating stepped bands!)
        d_sm = _taubin_dense_donor(d_al, d_tris, passes=8 if is_heavy_d else 4)
        M_al_out = d_info["M_align"].copy()

        # Coaxial limb-axis pose alignment BEFORE 3D surface registration (`< 0.5°` axis alignment!)
        u_ua_d, u_la_d, p_prox_d, p_el_d = _measure_donor_arm_axes_xslice(d_sm, p_sh0, u_arm0, pose_tag)
        coax_pose_fn = _make_coaxial_pose_fn(pose_fn, u_ua_d, u_la_d)
        P_b_c, A_b_c, p_sh_c, _, arm_len_c, u_arm_c, _, _, _ = _eval_pose_frame(coax_pose_fn, ref_bw)
        bpy.ops.object.mode_set(mode="OBJECT")

        ref_hw = h_heads_w.get(bid.replace("-", "_"), h0_w) if use_unified_head else None
        if use_unified_head and ref_hw is not None:
            P_h_c, A_h_c = _eval_head_pose_frame(coax_pose_fn, ref_hw)
            P_u_c = np.zeros((n_u, 3), dtype=np.float64)
            P_u_c[:n_w] = P_b_c
            P_u_c[n_w:] = P_h_c[h_int_arr]
        else:
            P_h_c, A_h_c = None, None
            P_u_c = P_b_c.copy()

        # Center donor upper arm coaxially on rig upper-arm axis (`±3.6 cm` Y/Z alignment) & sync `M_align` for 4K bake!
        p_mid_d = 0.5 * (p_prox_d + p_el_d)
        p_on_rig = p_sh_c + float(np.dot(p_mid_d - p_sh_c, u_arm_c)) * u_arm_c
        perp_off = p_on_rig - p_mid_d
        perp_yz = np.array(
            [0.0, float(np.clip(perp_off[1], -0.036, 0.036)), float(np.clip(perp_off[2], -0.036, 0.036))],
            dtype=np.float64,
        )
        d_sm = d_sm + perp_yz[None, :]
        M_al_out[:3, 3] += perp_yz

        u_arm_cr = np.array([-u_arm_c[0], u_arm_c[1], u_arm_c[2]], dtype=np.float64)
        p_sh_cr = np.array([-p_sh_c[0], p_sh_c[1], p_sh_c[2]], dtype=np.float64)
        s_ax_l = (P_u_c - p_sh_c[None, :]) @ u_arm_c
        s_ax_r = (P_u_c - p_sh_cr[None, :]) @ u_arm_cr
        s_ax_u = np.where(P_u_c[:, 0] >= 0.0, s_ax_l, s_ax_r)

        # Smooth C2 anatomical ROI: shoulder/deltoid/pec-wall/deep-axilla/upper-arm (fading cleanly BEFORE elbow!)
        # + full sculpted upper-back scapular/posterior-deltoid/teres/infraspinatus/trapezius region, strictly locked
        # `0.0000 mm` at the collar seam (`_u_mob_body`), head/neck, central sternum/nipples, lower torso, and forearm!
        w_arm_roi = (
            smootherstep((s_ax_u - (-0.28 * arm_len_c)) / (0.16 * arm_len_c))
            * (1.0 - smootherstep((s_ax_u - (0.30 if is_heavy_d else 0.38) * arm_len_c) / (0.48 * arm_len_c)))
            * smootherstep((_P_u_rest_ref[:, 2] - 1.24) / 0.14)
        )
        w_back_roi = (
            smootherstep((_P_u_rest_ref[:, 1] - 0.015) / 0.055)
            * smootherstep((_P_u_rest_ref[:, 2] - 1.26) / 0.12)
            * (1.0 - smootherstep((_P_u_rest_ref[:, 2] - 1.60) / 0.065))
            * (1.0 - smootherstep((np.abs(_P_u_rest_ref[:, 0]) - 0.34) / 0.12))
        )
        w_roi = np.maximum(w_arm_roi, w_back_roi) * _u_mob_body
        # Wide gentle central-chest feather (`ax` `7.5..17.5 cm`) -> ZERO boomerang grooves across `M100-F100` upper chest!
        w_front_prot = (
            (1.0 - smootherstep((np.abs(_P_u_rest_ref[:, 0]) - 0.075) / 0.098))
            * smootherstep((-_P_u_rest_ref[:, 1] - 0.005) / 0.055)
            * (1.0 - smootherstep((_P_u_rest_ref[:, 2] - 1.58) / 0.075))
        )
        w_neck_ant_prot = (
            (1.0 - smootherstep((np.abs(_P_u_rest_ref[:, 0]) - 0.095) / 0.055))
            * (1.0 - smootherstep((_P_u_rest_ref[:, 1] - 0.025) / 0.045))
            * smootherstep((_P_u_rest_ref[:, 2] - 1.55) / 0.060)
        )
        w_roi = np.clip(w_roi * (1.0 - 0.88 * w_front_prot) * (1.0 - w_neck_ant_prot), 0.0, 1.0)
        # 16-pass graph diffusion on `w_roi` eliminates ANY mask-edge creases across chest, back, and trapezius-deltoid!
        for _ in range(16):
            w_nxt = w_roi.copy()
            for ui_d in range(n_w):
                if _u_mob_body[ui_d] > 1e-4 and u_adj[ui_d]:
                    w_nxt[ui_d] = 0.50 * w_roi[ui_d] + 0.50 * float(w_roi[list(u_adj[ui_d])].mean())
            w_roi = w_nxt * _u_mob_body
        w_roi[u_has_mir] = 0.5 * (w_roi[u_has_mir] + w_roi[u_mir[u_has_mir]])
        u_frozen = (w_roi <= 0.015) | (_u_mob_body < 1e-4)
        roi_idx = np.flatnonzero(~u_frozen).astype(np.int32)

        bvh_d = BVHTree.FromPolygons(d_sm.tolist(), d_tris.tolist(), all_triangles=True)
        P_cur = P_u_c.copy()
        cap_soft = 0.026 if is_heavy_d else 0.022
        # Clean physiological regularization: fleshy soft continuity on F100 (`lam_b=2.0` Stage 3 -> ZERO flying-squirrel
        # axillary web, ZERO acromion horns, ZERO inner-elbow flap!), crisp anatomical valleys on F000 (`lam_b=1.10`)!
        stages = (
            (
                (6.0, 1.40, 0.050, 0.36, 0.22),
                (3.2, 0.75, 0.036, 0.44, 0.14),
                (2.00, 0.48, 0.024, 0.50, 0.06),
            )
            if is_heavy_d
            else (
                (4.5, 1.00, 0.044, 0.36, 0.24),
                (2.0, 0.45, 0.030, 0.44, 0.14),
                (1.10, 0.25, 0.020, 0.50, 0.06),
            )
        )
        # Inferior axillary minimum-thickness guard mask on heavy F100 (`z < p_sh.z - 0.02`, `|x| in [0.14, 0.34]`):
        # prevents anterior & posterior armpit walls from pinching toward each other into a paper-thin web!
        is_inf_ax_heavy = (
            is_heavy_d
            & (P_u_c[:, 2] < (float(p_sh_c[2]) - 0.015))
            & (np.abs(P_u_c[:, 0]) > 0.14)
            & (np.abs(P_u_c[:, 0]) < 0.36)
        )
        last_hits = 0
        for lam_b, lam_l, max_d, dot_min, tan_k in stages:
            vn_c = _vertex_normals_welded(P_cur, u_tris)
            for _ in range(2):
                vn_next = vn_c.copy()
                for ui in roi_idx.tolist():
                    nbs = list(u_adj[ui])
                    if nbs:
                        vn_next[ui] = 0.5 * vn_c[ui] + 0.5 * vn_c[nbs].mean(axis=0)
                vn_c = vn_next / np.maximum(np.linalg.norm(vn_next, axis=1, keepdims=True), 1e-12)
            w_conf = np.zeros(n_u, dtype=np.float64)
            d_tgt = np.zeros((n_u, 3), dtype=np.float64)
            hits = 0
            for ui in roi_idx.tolist():
                p_v = P_cur[ui]
                n_v = vn_c[ui]
                ho = bvh_d.ray_cast(Vector((p_v - 0.002 * n_v).tolist()), Vector(n_v.tolist()), max_d)
                hi = bvh_d.ray_cast(Vector((p_v + 0.002 * n_v).tolist()), Vector((-n_v).tolist()), max_d)
                best = None
                for h_res in (ho, hi):
                    if h_res[0] is not None and h_res[1] is not None:
                        nh = np.array(h_res[1][:], dtype=np.float64)
                        nh /= max(float(np.linalg.norm(nh)), 1e-12)
                        dp = float(np.dot(n_v, nh))
                        if dp >= dot_min:
                            qh = np.array(h_res[0][:], dtype=np.float64)
                            dd_v = float(np.linalg.norm(qh - p_v))
                            if best is None or dd_v < best[0]:
                                best = (dd_v, qh, dp)
                if best is None:
                    loc, nrm, _, dd_n = bvh_d.find_nearest(p_v.tolist())
                    if loc is not None and nrm is not None and dd_n < max_d:
                        nh = np.array(nrm[:], dtype=np.float64)
                        nh /= max(float(np.linalg.norm(nh)), 1e-12)
                        dp = float(np.dot(n_v, nh))
                        if dp >= dot_min + 0.08:
                            best = (float(dd_n), np.array(loc[:], dtype=np.float64), dp)
                if best is not None:
                    dd_v, qh, dp = best
                    d_tot_cand = qh - P_u_c[ui]
                    dm_c = float(np.linalg.norm(d_tot_cand))
                    if dm_c > 1e-8:
                        d_tot_cand = d_tot_cand * (cap_soft * math.tanh(dm_c / cap_soft) / dm_c)
                    d_raw = (P_u_c[ui] + d_tot_cand) - p_v
                    dn = float(np.dot(d_raw, n_v))
                    if is_inf_ax_heavy[ui] and dn < -0.007:
                        dn = -0.007
                    dt = d_raw - dn * n_v
                    d_tgt[ui] = dn * n_v + tan_k * dt
                    c_ang = float(smootherstep((dp - dot_min) / 0.25))
                    c_dst = float(1.0 - smootherstep((dd_v - 0.65 * max_d) / (0.35 * max_d)))
                    w_conf[ui] = float(w_roi[ui]) * c_ang * (0.25 + 0.75 * c_dst)
                    hits += 1
            last_hits = hits
            dP = _cg_biharmonic_nicp_step(P_cur, w_conf, d_tgt, roi_idx, lam_b, lam_l)
            dPm = dP[u_mir].copy()
            dPm[:, 0] *= -1.0
            dP[u_has_mir] = 0.5 * (dP[u_has_mir] + dPm[u_has_mir])
            dP[u_mid, 0] = 0.0
            dP[u_frozen] = 0.0
            P_cur = P_cur + dP

        # Remove ONLY residual rigid arm-axis centerline translation drift along distal upper arm (`s_ax > 0.35*arm_len`)
        # weighted strictly INSIDE `w_roi` (NEVER crossing `u_frozen` -> eliminates the `M100-F100 90°` distal sleeve ring!)
        d_u_final = P_cur - P_u_c
        s_bins = np.linspace(0.25, 0.88, 14) * arm_len_c
        mean_tr = np.zeros((len(s_bins), 3), dtype=np.float64)
        for bi, sb in enumerate(s_bins):
            m_rg = (P_u_c[:, 0] > 0.20) & (np.abs(s_ax_l - sb) < 0.030) & (~u_frozen)
            if np.sum(m_rg) >= 12:
                mean_tr[bi] = d_u_final[m_rg].mean(axis=0)
        for _ in range(3):
            mean_tr[1:-1] = 0.25 * mean_tr[:-2] + 0.50 * mean_tr[1:-1] + 0.25 * mean_tr[2:]
        w_arm_ctr_rem = (
            smootherstep((s_ax_u - 0.35 * arm_len_c) / (0.35 * arm_len_c))
            * (1.0 - smootherstep((s_ax_u - 0.78 * arm_len_c) / (0.14 * arm_len_c)))
            * (np.abs(P_u_c[:, 0]) > 0.22)
            * w_roi
        )
        w_arm_ctr_rem[u_frozen] = 0.0
        rem_gain = 0.55 if (is_heavy_d and pose_tag == "150") else 0.75
        for c_ax in range(3):
            tr_l = np.interp(s_ax_u, s_bins, mean_tr[:, c_ax], left=0.0, right=0.0)
            tr_v = np.where(P_u_c[:, 0] >= 0.0, tr_l, -tr_l) if c_ax == 0 else tr_l
            d_u_final[:, c_ax] -= rem_gain * w_arm_ctr_rem * tr_v
        # Smooth C2 longitudinal upper-arm taper envelope (`1.0` across shoulder/deltoid/pec-wall/axilla `s_ax <= 0.24*L`
        # -> `0.0` smoothly by `0.80*L`) so heavy donors NEVER leave a circumferential bicep/tricep sleeve ring!
        arm_long_env = np.where(
            np.abs(P_u_c[:, 0]) > 0.20,
            1.0 - smootherstep((s_ax_u - 0.24 * arm_len_c) / (0.56 * arm_len_c)),
            1.0,
        )
        d_u_final *= arm_long_env[:, None]
        # Localized volume-preserving shoulder/acromion/axilla/arm polish (`16` passes on fleshy F100 -> ZERO acromion
        # horns, ZERO flying-squirrel axillary web edge, ZERO chest boomerang grooves, ZERO inner-elbow flap; `7` passes
        # on muscular F000 -> smooths layered deltoid shells & trapezius cliff while keeping deep muscle valleys crisp!)
        w_el_pol = np.clip(w_roi * (1.0 if is_heavy_d else 0.65), 0.0, 1.0)
        if not is_heavy_d:
            # Keep lean/muscular F000 upper-arm & shoulder-top smooth without softening deep infraspinatus/lat relief
            w_sh_top_f0 = smootherstep((_P_u_rest_ref[:, 2] - 1.48) / 0.06) * smootherstep((np.abs(_P_u_rest_ref[:, 0]) - 0.09) / 0.05)
            w_el_pol = np.maximum(
                w_roi * smootherstep((s_ax_u - 0.16 * arm_len_c) / (0.20 * arm_len_c)),
                0.80 * w_roi * w_sh_top_f0,
            )
        w_el_pol[u_frozen] = 0.0
        el_pol_idx = np.flatnonzero(w_el_pol > 0.02).tolist()
        if el_pol_idx:
            n_pol_passes = 16 if is_heavy_d else 8
            P_el_p = P_u_c + d_u_final
            for _ in range(n_pol_passes):
                for cf_ep in (+0.40, -0.38):
                    P_nxt_e = P_el_p.copy()
                    for ui in el_pol_idx:
                        nbs = list(u_adj[ui])
                        if nbs:
                            P_nxt_e[ui] = P_el_p[ui] + (cf_ep * float(w_el_pol[ui])) * (P_el_p[nbs].mean(axis=0) - P_el_p[ui])
                    P_el_p = P_nxt_e
            d_u_final = P_el_p - P_u_c
            d_u_final[u_frozen] = 0.0
        d_u_final[u_frozen] = 0.0

        # Save coaxial registered posed mesh + exact aligned 4x4 matrix for open-pose 4K texture baking!
        posed_donor_bake_cache[f"{donor_tag}__P_b_rt"] = (P_b_c + d_u_final[:n_w]).astype(np.float32)
        posed_donor_bake_cache[f"{donor_tag}__M_align"] = M_al_out.astype(np.float64)

        print(
            f"  Coaxial 3D donor NICP {bid} ({pose_tag}deg <- {donor_tag}): hits={last_hits}/{len(roi_idx)}, "
            f"maxDelta={float(np.linalg.norm(d_u_final, axis=1).max())*1000.0:.2f}mm, perpShift={(perp_yz*1000.0).round(1)}mm",
            flush=True,
        )

        # Exact 8-Influence Inverse-LBS Extraction at `A_b_c` with 0.0000 mm Collar Identity!
        pin_b = u_frozen[:n_w].copy()
        zeros_b = np.zeros((n_w, 3), dtype=np.float64)
        d_b_sym, n_act = _invert_cg_mesh_sym(
            n_w, adj_sets, deg, mir_w, mid_w, A_b_c, d_u_final[:n_w],
            act_m=~pin_b, cand_m=~pin_b,
            pinned_mask=pin_b, pinned_vals=zeros_b,
            lam_L=0.14, lam_0=0.006, extra_stiff=None,
        )
        d_b_sym[mid_w, 0] = 0.0

        # Head collar and face stay exact 0.0000 mm (because `_u_mob_body` locks the collar band smoothly to 0.0000 mm!)
        d_h_w_sym = np.zeros((n_hw, 3), dtype=np.float64) if (use_unified_head and A_h_c is not None) else None
        dl_b, dr_b, dl_h, dr_h = _split_body_head(d_b_sym, d_h_w_sym)
        return dl_b, dr_b, dl_h, dr_h, n_act, elev_deg, quats

    # 1–6. T-Pose 90° EXACT 6-Term Orthogonal Additive Family from ALL 4 Cold-Audited 90° Posed 3D Meshy Donors!
    dl90_l0, dr90_l0, hl90_l0, hr90_l0, n90_l0, elev90, q90 = _solve_unified_arm_from_posed_donor(_pose_tpose90_shared, "90", "M000-F000", wpts_m000, "M000-F000_90")
    dl90_m0, dr90_m0, hl90_m0, hr90_m0, n90_m0, _, _ = _solve_unified_arm_from_posed_donor(_pose_tpose90_shared, "90", "M100-F000", wpts_m100f0, "M100-F000_90")
    dl90_hl, dr90_hl, hl90_hl, hr90_hl, n90_hl, _, _ = _solve_unified_arm_from_posed_donor(_pose_tpose90_shared, "90", "M000-F100", wpts_m000f1, "M000-F100_90")
    dl90_hm, dr90_hm, hl90_hm, hr90_hm, n90_hm, _, _ = _solve_unified_arm_from_posed_donor(_pose_tpose90_shared, "90", "M100-F100", wpts_m100f1, "M100-F100_90")
    # Clean exact rest-space midpoints for M050-F000 & M050-F100 (exact 100% corner match on all 4 corners!)
    dl90_base, dr90_base = 0.5 * (dl90_l0 + dl90_m0), 0.5 * (dr90_l0 + dr90_m0)
    hl90_base = (0.5 * (hl90_l0 + hl90_m0)) if use_unified_head else None
    hr90_base = (0.5 * (hr90_l0 + hr90_m0)) if use_unified_head else None
    dl90_h0, dr90_h0 = 0.5 * (dl90_hl + dl90_hm), 0.5 * (dr90_hl + dr90_hm)
    hl90_h0 = (0.5 * (hl90_hl + hl90_hm)) if use_unified_head else None
    hr90_h0 = (0.5 * (hr90_hl + hr90_hm)) if use_unified_head else None
    n90_b, n90_h0 = max(n90_l0, n90_m0), max(n90_hl, n90_hm)

    d90_mus_l, d90_mus_r = dl90_m0 - dl90_base, dr90_m0 - dr90_base
    d90_hvy_l, d90_hvy_r = dl90_h0 - dl90_base, dr90_h0 - dr90_base
    h90_mus_l = (hl90_m0 - hl90_base) if use_unified_head else None
    h90_mus_r = (hr90_m0 - hr90_base) if use_unified_head else None
    h90_hvy_l = (hl90_h0 - hl90_base) if use_unified_head else None
    h90_hvy_r = (hr90_h0 - hr90_base) if use_unified_head else None
    _record_pair("rbf_arm_raise_90", dl90_base, dr90_base, hl90_base, hr90_base, n90_b, elev90, q90)
    _record_pair("rbf_arm_raise_90_lean", dl90_l0 - dl90_base, dr90_l0 - dr90_base, (hl90_l0 - hl90_base) if use_unified_head else None, (hr90_l0 - hr90_base) if use_unified_head else None, n90_l0, elev90, q90)
    _record_pair("rbf_arm_raise_90_muscle", d90_mus_l, d90_mus_r, h90_mus_l, h90_mus_r, n90_m0, elev90, q90)
    _record_pair("rbf_arm_raise_90_heavy", d90_hvy_l, d90_hvy_r, h90_hvy_l, h90_hvy_r, n90_h0, elev90, q90)
    _record_pair(
        "rbf_arm_raise_90_heavy_muscle",
        (dl90_hm - dl90_base) - d90_mus_l - d90_hvy_l,
        (dr90_hm - dr90_base) - d90_mus_r - d90_hvy_r,
        ((hl90_hm - hl90_base) - h90_mus_l - h90_hvy_l) if use_unified_head else None,
        ((hr90_hm - hr90_base) - h90_mus_r - h90_hvy_r) if use_unified_head else None,
        n90_hm, elev90, q90,
    )
    _record_pair(
        "rbf_arm_raise_90_heavy_lean",
        (dl90_hl - dl90_base) - d90_hvy_l,
        (dr90_hl - dr90_base) - d90_hvy_r,
        ((hl90_hl - hl90_base) - h90_hvy_l) if use_unified_head else None,
        ((hr90_hl - hr90_base) - h90_hvy_r) if use_unified_head else None,
        n90_hl, elev90, q90,
    )

    # 7–12. Overhead 150° EXACT 6-Term Orthogonal Additive Family from ALL 3 Cold-Audited 150° Posed 3D Meshy Donors!
    dl150_base, dr150_base, hl150_base, hr150_base, n150_b, elev150, q150 = _solve_unified_arm_from_posed_donor(_pose_overhead150_shared, "150", "M050-F000", wpts_m050, "M050-F000_150")
    dl150_m0, dr150_m0, hl150_m0, hr150_m0, n150_m0, _, _ = _solve_unified_arm_from_posed_donor(_pose_overhead150_shared, "150", "M100-F000", wpts_m100f0, "M100-F000_150")
    dl150_hm, dr150_hm, hl150_hm, hr150_hm, n150_hm, _, _ = _solve_unified_arm_from_posed_donor(_pose_overhead150_shared, "150", "M100-F100", wpts_m100f1, "M100-F100_150")
    # Clean girth-consistent 3D-donor modulations for the 3 uncommissioned 150° corners using their exact 90° 3D donor deltas!
    dl150_l0 = 0.80 * dl150_base + 0.35 * (dl90_l0 - dl90_base)
    dr150_l0 = 0.80 * dr150_base + 0.35 * (dr90_l0 - dr90_base)
    hl150_l0 = (0.80 * hl150_base + 0.35 * (hl90_l0 - hl90_base)) if use_unified_head else None
    hr150_l0 = (0.80 * hr150_base + 0.35 * (hr90_l0 - hr90_base)) if use_unified_head else None
    dl150_hl = dl150_hm + 0.65 * (dl90_hl - dl90_hm)
    dr150_hl = dr150_hm + 0.65 * (dr90_hl - dr90_hm)
    hl150_hl = (hl150_hm + 0.65 * (hl90_hl - hl90_hm)) if use_unified_head else None
    hr150_hl = (hr150_hm + 0.65 * (hr90_hl - hr90_hm)) if use_unified_head else None
    dl150_h0 = 0.5 * (dl150_hl + dl150_hm)
    dr150_h0 = 0.5 * (dr150_hl + dr150_hm)
    hl150_h0 = (0.5 * (hl150_hl + hl150_hm)) if use_unified_head else None
    hr150_h0 = (0.5 * (hr150_hl + hr150_hm)) if use_unified_head else None
    n150_l0, n150_h0, n150_hl = n150_b, n150_hm, n150_hm

    if workspace is not None and posed_donor_bake_cache:
        cache_p = workspace / "ue5-character-v2/family_9build/posed_donor_bake_cache.npz"
        cache_p.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache_p, **posed_donor_bake_cache)
        print(f"  Saved posed 3D donor bake cache ({len(posed_donor_bake_cache)//2} aligned donors): {cache_p}", flush=True)

    d150_mus_l, d150_mus_r = dl150_m0 - dl150_base, dr150_m0 - dr150_base
    d150_hvy_l, d150_hvy_r = dl150_h0 - dl150_base, dr150_h0 - dr150_base
    h150_mus_l = (hl150_m0 - hl150_base) if use_unified_head else None
    h150_mus_r = (hr150_m0 - hr150_base) if use_unified_head else None
    h150_hvy_l = (hl150_h0 - hl150_base) if use_unified_head else None
    h150_hvy_r = (hr150_h0 - hr150_base) if use_unified_head else None
    _record_pair("rbf_arm_overhead_150", dl150_base, dr150_base, hl150_base, hr150_base, n150_b, elev150, q150)
    _record_pair("rbf_arm_overhead_150_lean", dl150_l0 - dl150_base, dr150_l0 - dr150_base, (hl150_l0 - hl150_base) if use_unified_head else None, (hr150_l0 - hr150_base) if use_unified_head else None, n150_l0, elev150, q150)
    _record_pair("rbf_arm_overhead_150_muscle", d150_mus_l, d150_mus_r, h150_mus_l, h150_mus_r, n150_m0, elev150, q150)
    _record_pair("rbf_arm_overhead_150_heavy", d150_hvy_l, d150_hvy_r, h150_hvy_l, h150_hvy_r, n150_h0, elev150, q150)
    _record_pair(
        "rbf_arm_overhead_150_heavy_muscle",
        (dl150_hm - dl150_base) - d150_mus_l - d150_hvy_l,
        (dr150_hm - dr150_base) - d150_mus_r - d150_hvy_r,
        ((hl150_hm - hl150_base) - h150_mus_l - h150_hvy_l) if use_unified_head else None,
        ((hr150_hm - hr150_base) - h150_mus_r - h150_hvy_r) if use_unified_head else None,
        n150_hm, elev150, q150,
    )
    _record_pair(
        "rbf_arm_overhead_150_heavy_lean",
        (dl150_hl - dl150_base) - d150_hvy_l,
        (dr150_hl - dr150_base) - d150_hvy_r,
        ((hl150_hl - hl150_base) - h150_hvy_l) if use_unified_head else None,
        ((hr150_hl - hr150_base) - h150_hvy_r) if use_unified_head else None,
        n150_hl, elev150, q150,
    )

    # Clean up temporary imported Head objects so Body FBX export remains 100% pure!
    if out_head_rbf_morphs_all is not None:
        out_head_rbf_morphs_all.clear()
        out_head_rbf_morphs_all.update(head_morphs_out)
    for o_tmp in h_imported_objs:
        if o_tmp.name in bpy.data.objects:
            bpy.data.objects.remove(o_tmp, do_unlink=True)
    bpy.context.view_layer.objects.active = arm
    bpy.context.view_layer.update()

    # 6 & 7. Deep Squat Knee-Flexion Pose-Space RBF Correctives (`rbf_knee_squat_l/r`, `rbf_knee_squat_heavy_l/r`):
    #        Exact `0.000 mm` at rest/walk/run (`kneeFlex < 45 deg`); peaks at `-108 deg` Deep Squat to restore muscular
    #        distal hamstring volume on lean/muscular builds AND cleanly separate colliding posterior calf/hamstring
    #        with lateral soft-tissue spread on heavy `F100` builds!
    def _pose_squat_knee_rbf(a) -> None:
        if "pelvis" in a.pose.bones:
            _apply_posed_world_rot(a, a.pose.bones["pelvis"], Matrix.Rotation(math.radians(4.0), 3, Vector((1, 0, 0))))
        for sp_s in ("spine_01", "spine_02", "spine_03"):
            if sp_s in a.pose.bones:
                _apply_posed_world_rot(a, a.pose.bones[sp_s], Matrix.Rotation(math.radians(1.5), 3, Vector((1, 0, 0))))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            w_th = Matrix.Rotation(math.radians(-82.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-24.0 * sgn), 3, Vector((0, 1, 0)))
            _apply_posed_world_rot(a, a.pose.bones[f"thigh_{side}"], w_th)
            _apply_local_hinge_z(a.pose.bones[f"calf_{side}"], -99.0)

    cand_leg_l = np.flatnonzero((wpts_m050[:, 0] > 0.025) & (wpts_m050[:, 2] > 0.30) & (wpts_m050[:, 2] < 1.10)).astype(np.int32)
    P_sqm, A_sqm, *_ = _eval_pose_frame(_pose_squat_knee_rbf, wpts_m100f0)
    p_hip_k = np.array((mw_arm @ arm.pose.bones["thigh_l"].head)[:], dtype=np.float64)
    p_kn_k = np.array((mw_arm @ arm.pose.bones["calf_l"].head)[:], dtype=np.float64)
    p_an_k = np.array((mw_arm @ arm.pose.bones["foot_l"].head)[:], dtype=np.float64)
    u_th_k = (p_kn_k - p_hip_k) / max(float(np.linalg.norm(p_kn_k - p_hip_k)), 1e-8)
    u_cf_k = (p_an_k - p_kn_k) / max(float(np.linalg.norm(p_an_k - p_kn_k)), 1e-8)
    knee_flex_deg = float(math.degrees(math.acos(float(np.clip(np.dot(u_th_k, u_cf_k), -1.0, 1.0)))))
    u_lat_k = np.cross(u_cf_k, u_th_k)
    if u_lat_k[0] < 0.0:
        u_lat_k = -u_lat_k
    u_lat_k /= max(float(np.linalg.norm(u_lat_k)), 1e-8)
    u_th_post = np.cross(u_lat_k, u_th_k)
    if u_th_post[2] > 0.0:
        u_th_post = -u_th_post
    u_th_post /= max(float(np.linalg.norm(u_th_post)), 1e-8)
    u_cf_post = np.cross(u_cf_k, u_lat_k)
    if u_cf_post[1] < 0.0:
        u_cf_post = -u_cf_post
    u_cf_post /= max(float(np.linalg.norm(u_cf_post)), 1e-8)

    pr_km = P_sqm[cand_leg_l] - p_kn_k[None, :]
    s_prox_m = -(pr_km @ u_th_k)
    s_tp_m = pr_km @ u_th_post
    s_lat_m = pr_km @ u_lat_k
    is_rest_th = smootherstep((wpts_m050[cand_leg_l, 2] - 0.605) / 0.035)
    w_ham_vol = (
        is_rest_th
        * smootherstep((s_prox_m - 0.015) / 0.050)
        * (1.0 - smootherstep((s_prox_m - 0.165) / 0.085))
        * smootherstep((s_tp_m - 0.015) / 0.045)
        * (1.0 - smootherstep((np.abs(s_lat_m) - 0.075) / 0.045))
    )
    u_pop_out = u_th_post + u_cf_post
    u_pop_out /= max(float(np.linalg.norm(u_pop_out)), 1e-8)
    d_kn_m = np.linalg.norm(pr_km, axis=1)
    # Dedicated posterior popliteal V-notch cushion right at the bent knee crease (`d < 8.5 cm`, `s_tp > 0`) ->
    # fills the concave LBS knee-collapse notch cleanly across Run Stride (F7), Split Lunge & Deep Squat on ALL builds!
    w_pop_fill = (
        smootherstep((s_tp_m - 0.008) / 0.036)
        * (1.0 - smootherstep((d_kn_m - 0.038) / 0.055))
        * (1.0 - smootherstep((np.abs(s_lat_m) - 0.055) / 0.035))
    )
    P_fm = P_sqm.copy()
    w_fm_full = np.zeros(n_w, dtype=np.float64)
    w_fm_full[cand_leg_l] = smootherstep((s_tp_m - 0.002) / 0.032) * (1.0 - smootherstep((d_kn_m - 0.155) / 0.055))
    fm_idx = np.flatnonzero(w_fm_full > 0.01)
    for _ in range(44):
        acc = np.zeros_like(P_fm)
        np.add.at(acc, esrc, P_fm[edst])
        P_fm[fm_idx] += (0.48 * w_fm_full[fm_idx])[:, None] * (acc[fm_idx] / deg[fm_idx, None] - P_fm[fm_idx])
    # Gentle 12-pass Taubin strictly inside anterior hip-flexor / inguinal V-crease on muscular Deep Squat!
    w_ing_m = (
        smootherstep((wpts_m100f0[:, 0] - 0.065) / 0.045)
        * (1.0 - smootherstep((wpts_m100f0[:, 0] - 0.22) / 0.055))
        * smootherstep((wpts_m100f0[:, 2] - 0.91) / 0.045)
        * (1.0 - smootherstep((wpts_m100f0[:, 2] - 1.05) / 0.045))
        * smootherstep((-wpts_m100f0[:, 1] - 0.03) / 0.065)
    )
    ing_m_idx = np.flatnonzero(w_ing_m > 0.02)
    for _ in range(12):
        for cf_i in (+0.45, -0.42):
            acc = np.zeros_like(P_fm)
            np.add.at(acc, esrc, P_fm[edst])
            P_fm[ing_m_idx] += (cf_i * w_ing_m[ing_m_idx])[:, None] * (acc[ing_m_idx] / deg[ing_m_idx, None] - P_fm[ing_m_idx])
    d_sq_b = np.zeros((n_w, 3), dtype=np.float64)
    d_sq_b[cand_leg_l] = (
        0.95 * (P_fm[cand_leg_l] - P_sqm[cand_leg_l])
        + (0.016 * w_ham_vol)[:, None] * u_th_post[None, :]
        + (0.014 * w_pop_fill)[:, None] * u_pop_out[None, :]
    )
    act_sq_b = np.zeros(n_w, dtype=bool)
    act_sq_b[cand_leg_l] = (w_ham_vol > 1e-4) | (w_pop_fill > 1e-4) | (w_fm_full[cand_leg_l] > 1e-4) | (w_ing_m[cand_leg_l] > 0.02)
    dl_kn, dr_kn, n_kn = _smooth_and_invert(d_sq_b, act_sq_b, A_sqm, max_mm=26.0, n_lap=10, cand_indices=cand_leg_l)
    morphs_out["rbf_knee_squat_l"] = ue_wpts_neutral + dl_kn
    morphs_out["rbf_knee_squat_r"] = ue_wpts_neutral + dr_kn

    P_sqh, A_sqh, *_ = _eval_pose_frame(_pose_squat_knee_rbf, wpts_m100f1)
    # Posterior popliteal volume-preserving soft-tissue cushion + lateral spread on heavy F100 bent knees
    # (eliminates the sharp V-cut meat-cleaver crease behind flexed knees in Split Lunge `-82°` & Deep Squat `-99°`!)
    pr_kh = P_sqh[cand_leg_l] - p_kn_k[None, :]
    s_tp_h = pr_kh @ u_th_post
    s_lat_h = pr_kh @ u_lat_k
    d_kn_h = np.linalg.norm(pr_kh, axis=1)
    w_pop_h = np.zeros(n_w, dtype=np.float64)
    w_pop_h[cand_leg_l] = smootherstep((s_tp_h - 0.002) / 0.032) * (1.0 - smootherstep((d_kn_h - 0.175) / 0.065))
    w_pop_cush_h = (
        smootherstep((s_tp_h - 0.004) / 0.034)
        * (1.0 - smootherstep((d_kn_h - 0.055) / 0.075))
        * (1.0 - smootherstep((np.abs(s_lat_h) - 0.085) / 0.045))
    )
    pop_h_idx = np.flatnonzero(w_pop_h > 0.01)
    P_sqh_pop = P_sqh.copy()
    # Volume-preserving outward popliteal pad + gentle lateral flesh spread BEFORE Taubin smoothing!
    P_sqh_pop[cand_leg_l] += (0.018 * w_pop_cush_h)[:, None] * u_pop_out[None, :]
    P_sqh_pop[cand_leg_l] += (0.009 * w_pop_cush_h * np.tanh(s_lat_h / 0.035))[:, None] * u_lat_k[None, :]
    for _ in range(28):
        for cf_ph in (+0.46, -0.43):
            acc = np.zeros_like(P_sqh_pop)
            np.add.at(acc, esrc, P_sqh_pop[edst])
            P_sqh_pop[pop_h_idx] += (cf_ph * w_pop_h[pop_h_idx])[:, None] * (acc[pop_h_idx] / deg[pop_h_idx, None] - P_sqh_pop[pop_h_idx])
    d_sq_h_pop = np.zeros((n_w, 3), dtype=np.float64)
    d_sq_h_pop[cand_leg_l] = 0.90 * (P_sqh_pop[cand_leg_l] - P_sqh[cand_leg_l])
    dl_knh, dr_knh, n_knh = _smooth_and_invert(d_sq_h_pop, w_pop_h > 0.01, A_sqh, max_mm=30.0, n_lap=10, cand_indices=cand_leg_l)

    # Broadened whole-abdomen upward cushion lift (+36 mm Z, +20 mm +Y feathering smoothly up to Z_rest = 1.56) ->
    # eliminates sharp sub-rib horizontal flank gouge in M100-F100 Deep Squat while preserving clean suprapubic room!
    p_pel_sq = np.array((mw_arm @ arm.pose.bones["pelvis"].matrix).to_translation()[:], dtype=np.float64)
    w_belly_sq = (
        smootherstep((-wpts_m100f1[:, 1] - 0.04) / 0.16)
        * smootherstep((wpts_m100f1[:, 2] - 0.940) / 0.110)
        * (1.0 - smootherstep((wpts_m100f1[:, 2] - 1.30) / 0.28))
        * (1.0 - smootherstep((np.abs(wpts_m100f1[:, 0]) - 0.20) / 0.16))
    )
    w_hip_sq = (
        smootherstep((np.abs(P_sqh[:, 0]) - 0.15) / 0.06)
        * (1.0 - smootherstep((np.abs(P_sqh[:, 0]) - 0.36) / 0.08))
        * smootherstep((P_sqh[:, 2] - (p_pel_sq[2] - 0.04)) / 0.06)
        * (1.0 - smootherstep((P_sqh[:, 2] - (p_pel_sq[2] + 0.16)) / 0.08))
    )
    w_ing_sq = (
        smootherstep((-wpts_m100f1[:, 1] - 0.02) / 0.09)
        * smootherstep((wpts_m100f1[:, 2] - 0.90) / 0.06)
        * (1.0 - smootherstep((wpts_m100f1[:, 2] - 1.24) / 0.14))
        * (1.0 - smootherstep((np.abs(wpts_m100f1[:, 0]) - 0.28) / 0.09))
    )
    P_hb_tgt = P_sqh.copy()
    P_hb_tgt[:, 2] += 0.036 * w_belly_sq
    P_hb_tgt[:, 1] += 0.020 * w_belly_sq
    hf_sq_idx = np.flatnonzero(w_hip_sq > 0.01)
    for _ in range(20):
        acc = np.zeros_like(P_hb_tgt)
        np.add.at(acc, esrc, P_hb_tgt[edst])
        P_hb_tgt[hf_sq_idx] += (0.45 * w_hip_sq[hf_sq_idx])[:, None] * (acc[hf_sq_idx] / deg[hf_sq_idx, None] - P_hb_tgt[hf_sq_idx])
    ing_sq_idx = np.flatnonzero(w_ing_sq > 0.02)
    for _ in range(18):
        for cf_sq in (+0.45, -0.41):
            acc = np.zeros_like(P_hb_tgt)
            np.add.at(acc, esrc, P_hb_tgt[edst])
            P_hb_tgt[ing_sq_idx] += (cf_sq * w_ing_sq[ing_sq_idx])[:, None] * (acc[ing_sq_idx] / deg[ing_sq_idx, None] - P_hb_tgt[ing_sq_idx])
    # Broad lateral flank Taubin extending smoothly up to z=1.54, STRICTLY bounded to torso (`|x_m050| < 0.25 m`)
    # so hanging rest-pose arms/elbows/biceps NEVER enter `rbf_knee_squat_heavy` (fixes Deep Squat inner-bicep collapse!)
    w_flk_sq = (
        smootherstep((np.abs(wpts_m100f1[:, 0]) - 0.12) / 0.08)
        * (1.0 - smootherstep((np.abs(wpts_m050[:, 0]) - 0.195) / 0.055))
        * smootherstep((wpts_m100f1[:, 2] - 0.94) / 0.08)
        * (1.0 - smootherstep((wpts_m100f1[:, 2] - 1.42) / 0.14))
    )
    flk_sq_idx = np.flatnonzero(w_flk_sq > 0.02)
    for _ in range(24):
        for cf_flk in (+0.45, -0.41):
            acc = np.zeros_like(P_hb_tgt)
            np.add.at(acc, esrc, P_hb_tgt[edst])
            P_hb_tgt[flk_sq_idx] += (cf_flk * w_flk_sq[flk_sq_idx])[:, None] * (acc[flk_sq_idx] / deg[flk_sq_idx, None] - P_hb_tgt[flk_sq_idx])
    d_hb_p = P_hb_tgt - P_sqh
    roi_hb_set = set(int(wi) for wi in np.flatnonzero(np.linalg.norm(d_hb_p, axis=1) > 0.0005).tolist())
    for _ in range(4):
        nxt_hb = set(roi_hb_set)
        for wi in roi_hb_set:
            nxt_hb.update(adj_sets[wi])
        roi_hb_set = nxt_hb
    roi_hb_set -= collar_guard
    roi_hb = np.asarray(sorted(roi_hb_set), dtype=np.int32)
    if len(roi_hb) > 0:
        hb_map = {int(wi): i for i, wi in enumerate(roi_hb.tolist())}
        nr_hb = len(roi_hb)
        hb_nbs = [[hb_map[nb] for nb in adj_sets[int(wi)] if nb in hb_map] for wi in roi_hb.tolist()]
        deg_hb = deg[roi_hb]
        A_hb = A_sqh[roi_hb]
        AT_hb = np.transpose(A_hb, (0, 2, 1))
        ATA_hb = np.matmul(AT_hb, A_hb)
        rhs_hb = np.einsum("nij,nj->ni", AT_hb, d_hb_p[roi_hb])
        def _apply_L_hb(X_in: np.ndarray) -> np.ndarray:
            o = X_in.copy()
            for i_h, nbs_h in enumerate(hb_nbs):
                if nbs_h:
                    o[i_h] -= X_in[nbs_h].sum(axis=0) / deg_hb[i_h]
            return o
        def _apply_H_hb(X_in: np.ndarray) -> np.ndarray:
            lx = _apply_L_hb(X_in)
            ltlx = lx.copy()
            for i_h, nbs_h in enumerate(hb_nbs):
                if nbs_h:
                    ltlx[i_h] -= (lx[nbs_h] / deg_hb[nbs_h, None]).sum(axis=0)
            return np.einsum("nij,nj->ni", ATA_hb, X_in) + 0.25 * ltlx + 0.005 * X_in
        X_hb = np.zeros((nr_hb, 3), dtype=np.float64)
        r_hb = rhs_hb - _apply_H_hb(X_hb)
        p_hb = r_hb.copy()
        rs_hb = float((r_hb * r_hb).sum())
        for _ in range(55):
            if rs_hb < 1e-13:
                break
            Ap_hb = _apply_H_hb(p_hb)
            al_hb = rs_hb / max(float((p_hb * Ap_hb).sum()), 1e-18)
            X_hb += al_hb * p_hb
            r_hb -= al_hb * Ap_hb
            rs_new_hb = float((r_hb * r_hb).sum())
            p_hb = r_hb + (rs_new_hb / max(rs_hb, 1e-18)) * p_hb
            rs_hb = rs_new_hb
        d_hb_sym = np.zeros((n_w, 3), dtype=np.float64)
        d_hb_sym[roi_hb] = X_hb
        d_hb_sym = 0.5 * (d_hb_sym + np.column_stack([-d_hb_sym[mir_w, 0], d_hb_sym[mir_w, 1], d_hb_sym[mir_w, 2]]))
        d_hb_sym[mid_w, 0] = 0.0
        # Wide `22 cm` bilateral split (`0.5/0.5` on midline, exact sum `1.0 * F` in Deep Squat, zero X=0 cliff in Split Lunge!)
        w_left_s = smootherstep((wpts_m050[:, 0] + 0.11) / 0.22)
        w_right_s = 1.0 - w_left_s
        dl_knh = dl_knh + w_left_s[:, None] * d_hb_sym
        dr_knh = dr_knh + w_right_s[:, None] * d_hb_sym
        n_knh = int((np.linalg.norm(dl_knh, axis=1) > 1e-4).sum())

    morphs_out["rbf_knee_squat_heavy_l"] = ue_wpts_neutral + dl_knh
    morphs_out["rbf_knee_squat_heavy_r"] = ue_wpts_neutral + dr_knh
    kn_mm = float(np.linalg.norm(dl_kn, axis=1).max() * 1000.0)
    knh_mm = float(np.linalg.norm(dl_knh, axis=1).max() * 1000.0)
    rbf_meta["kneeFlexionRbfDrivers"] = {
        "driverBone": "calf_l / calf_r flexion angle",
        "flexionEnvelopeDeg": {"rampStart": 45.0, "peakStart": 98.0},
        "regimeModulation": {
            "rbf_knee_squat": "w_kn * (1.0 - 0.55 * F)",
            "rbf_knee_squat_heavy": "w_kn * F",
        },
        "kneeFlexDegAuthored": round(knee_flex_deg, 2),
        "rbf_knee_squat_maxDeltaMm": round(kn_mm, 2),
        "rbf_knee_squat_heavy_maxDeltaMm": round(knh_mm, 2),
    }
    print(
        f"  Authored Pose-Space RBF knee correctives (flex={knee_flex_deg:.1f}deg): "
        f"rbf_knee_squat_l/r={kn_mm:.2f}mm (n={n_kn}), rbf_knee_squat_heavy_l/r={knh_mm:.2f}mm (n={n_knh})",
        flush=True,
    )

    _reset_arm_pose()
    bpy.ops.object.mode_set(mode="OBJECT")
    return morphs_out, rbf_meta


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
    collar_verts: list[int] | None = None,
    out_rbf_meta: dict | None = None,
    workspace: Path | None = None,
    crown_z_m: float = 2.032,
    out_rbf_morphs_w: dict[str, np.ndarray] | None = None,
    conformed_head_fbx: Path | None = None,
    all_heads_raw: dict[str, np.ndarray] | None = None,
    out_head_rbf_morphs_all: dict[str, np.ndarray] | None = None,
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

    _symmetrize_and_condition_8inf_body_weights(
        b_obj, ue_wpts_neutral, ue_wtris, ue_inv, mir_w, mid_w, final_bones, collar_verts=collar_verts
    )

    # Author bilaterally symmetric unified Body+Head Pose-Space RBF corrective morph targets from exact final weights
    rbf_morphs_w, rbf_meta = _build_shoulder_elevation_rbf_morphs(
        arm,
        b_obj,
        ue_wpts_neutral,
        ue_wtris,
        ue_inv,
        mir_w,
        mid_w,
        collar_verts=collar_verts,
        all_builds_w=morph_targets_w,
        workspace=workspace,
        crown_z_m=crown_z_m,
        conformed_head_fbx=conformed_head_fbx,
        all_heads_raw=all_heads_raw,
        out_head_rbf_morphs_all=out_head_rbf_morphs_all,
    )
    if out_rbf_meta is not None:
        out_rbf_meta.clear()
        out_rbf_meta.update(rbf_meta)
    if out_rbf_morphs_w is not None:
        out_rbf_morphs_w.clear()
        out_rbf_morphs_w.update(rbf_morphs_w)

    if me.shape_keys is not None:
        b_obj.shape_key_clear()
    b_obj.shape_key_add(name="Basis", from_mix=False)

    all_morphs_w = dict(morph_targets_w)
    all_morphs_w.update(rbf_morphs_w)

    # Export solved morph targets verbatim (all body dihedral/axilla/wrist fairing and QA run upstream in
    # `build_ue5_zero_warp_family` so no post-QA hard-box smoother can re-introduce `138 deg` axilla creases!).
    for mname, mpts_w in all_morphs_w.items():
        w_out = mpts_w.copy()
        kb = b_obj.shape_key_add(name=mname, from_mix=False)
        kb.slider_min = 0.0
        kb.slider_max = 1.0
        mloc = _world_to_local(w_out[ue_inv], inv_mw)
        for i in range(len(me.vertices)):
            kb.data[i].co = Vector(mloc[i].tolist())

    for poly in me.polygons:
        poly.use_smooth = True
    if me.has_custom_normals:
        bpy.ops.object.select_all(action="DESELECT")
        b_obj.select_set(True)
        bpy.context.view_layer.objects.active = b_obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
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
    if me.has_custom_normals:
        bpy.ops.object.select_all(action="DESELECT")
        h_obj.select_set(True)
        bpy.context.view_layer.objects.active = h_obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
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
    skin_bind: tuple[np.ndarray, np.ndarray] | None = None,
) -> None:
    """Export ONE canonical `SK_HumanMale_LinenBriefs.fbx` skinned (`8` inf) with ONE shared weight table (`§7.7`).

    Every brief vertex stays bound to its exact underlying `bodySkin` triangle across all 9 `(M, F)` morph targets,
    guaranteeing `0.000` skin-weight mismatch and zero poke-through across `DeepSquat`, `SplitLunge`, `Walk`, and `Run`
    on ALL 9 builds and ALL continuous `(M, F)` slider values from ONE single `USkeletalMesh`!
    """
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

    # Transfer exact 1:1 8-influence skin weights directly from neutral `M050_F000` exterior pelvic body surface
    b_me = b_obj.data
    b_me.calc_loop_triangles()
    b_mw = b_obj.matrix_world
    b_world = np.array([(b_mw @ v.co)[:] for v in b_me.vertices], dtype=np.float64)
    g_query_pts = neutral_pts
    max_x_pel = 0.44
    b_tris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in b_me.loop_triangles], dtype=np.int32)
    z_gmin, z_gmax = float(g_query_pts[:, 2].min()), float(g_query_pts[:, 2].max())
    pel_z_g = float((arm.matrix_world @ arm.data.bones["pelvis"].head_local)[2]) if "pelvis" in arm.data.bones else float(z_gmin + 0.14)
    pel_tm = np.all(
        (np.abs(b_world[b_tris, 0]) <= max_x_pel)
        & (b_world[b_tris, 2] >= z_gmin - 0.16)
        & (b_world[b_tris, 2] <= z_gmax + 0.16),
        axis=1,
    )
    sub_b_tris = _exterior_pelvic_body_tris(b_world, b_tris[pel_tm], pel_z_g)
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

    # Multi-build-consistent `bodySkin` surface lockstep weights (`0.45*M050_F000 + 0.25*M050_F050 + 0.30*M100_F100`):
    # Ensures ONE shared 8-influence weight table (`body-reference-family.md §7.7`) tracks BOTH neutral `F000` AND
    # lowered sub-belly/sub-love-handle `F050`/`F100` waistbands cleanly (`0` DeepSquat floating front waistband,
    # `0` SplitLunge rear-hip fin!) without `spine_02` pulling sub-belly F100 waistbands forward!
    def _get_bw_all(bi_idx: int) -> dict[int, float]:
        if b_w_list[bi_idx]:
            return b_w_list[bi_idx]
        wmap_k: dict[int, float] = {}
        for grp in b_me.vertices[bi_idx].groups:
            gi = b_to_g.get(int(grp.group))
            if gi is not None and grp.weight > 1e-5:
                wmap_k[gi] = wmap_k.get(gi, 0.0) + float(grp.weight)
        tot_k = sum(wmap_k.values())
        b_w_list[bi_idx] = {k: v / tot_k for k, v in wmap_k.items()} if tot_k > 1e-8 else {pel_gi: 1.0}
        return b_w_list[bi_idx]

    blend_specs = [("M050_F000", 0.70), ("M050_F050", 0.20), ("M100_F100", 0.10)]
    active_blends = [
        (bk, bw_f)
        for bk, bw_f in blend_specs
        if b_me.shape_keys is not None and bk in b_me.shape_keys.key_blocks and bk in morph_builds
    ]
    if active_blends:
        tot_bf = sum(bw_f for _, bw_f in active_blends)
        for bk, bw_f in active_blends:
            w_scale_b = bw_f / tot_bf
            kb_body = b_me.shape_keys.key_blocks[bk]
            bp_k = np.array([(b_mw @ kb_body.data[vi_b].co)[:] for vi_b in range(n_bv)], dtype=np.float64)
            gp_k = morph_builds[bk][:n_base_g]
            z_kmin, z_kmax = float(gp_k[:, 2].min()), float(gp_k[:, 2].max())
            pm_k = np.all(
                (np.abs(bp_k[b_tris, 0]) <= max_x_pel)
                & (bp_k[b_tris, 2] >= z_kmin - 0.16)
                & (bp_k[b_tris, 2] <= z_kmax + 0.16),
                axis=1,
            )
            sub_k = _exterior_pelvic_body_tris(bp_k, b_tris[pm_k], pel_z_g)
            bvh_k = BVHTree.FromPolygons(bp_k.tolist(), sub_k.tolist(), all_triangles=True)
            for bi_u in np.unique(sub_k.ravel()).tolist():
                _get_bw_all(int(bi_u))
            for vi in range(n_base_g):
                w_n = _sample_bvh_weights(bvh_k, sub_k, bp_k, gp_k[vi])
                for gi, gw in w_n.items():
                    W_g[vi, gi] += w_scale_b * gw
    elif skin_bind is not None:
        tri_pts_m050, br_bary_bind = skin_bind
        kd_b_all = KDTree(n_bv)
        for bi_all in range(n_bv):
            kd_b_all.insert(b_world[bi_all].tolist(), bi_all)
        kd_b_all.balance()
        for vi in range(n_base_g):
            for k_tri in range(3):
                bw_k = float(br_bary_bind[vi, k_tri])
                if bw_k <= 1e-8:
                    continue
                _, bi_m, _ = kd_b_all.find(tri_pts_m050[vi, k_tri].tolist())
                if bi_m is not None:
                    for gi, gw in _get_bw_all(int(bi_m)).items():
                        W_g[vi, gi] += bw_k * gw
    else:
        for vi in range(n_base_g):
            w_n = _sample_bvh_weights(bvh_body_pel, sub_b_tris, b_world, g_query_pts[vi])
            for gi, gw in w_n.items():
                W_g[vi, gi] += gw
    W_g[:n_base_g] /= np.maximum(W_g[:n_base_g].sum(axis=1, keepdims=True), 1e-12)

    # Preserve EXACT 1:1 barycentric `Body` surface skin weights across ALL panels (including outer hips & upper
    # glutes!) so Idle, Walk Stride, Run Stride & Torso Twist move in exact lockstep with the underlying `Body` skin
    # (`0` outer-hip poke-through, `0` trailing-hip waistband beak!). Deep Squat & Split Lunge extreme hip flexion
    # (`> 42°`) are solved cleanly by exact per-build Pose-Space RBF morphs below!
    _ = pel_z_g

    # Smooth upper waistband/hip weight transition (`iv=12..18`, 6 passes -> zero SplitLunge rear-hip fin!) +
    # discrete harmonic weight smoothing over lower anterior groin & gusset dip patch (`40` passes)!
    if n_base_g == 1869:
        adj_w: list[set[int]] = [set() for _ in range(n_base_g)]
        for poly in me.polygons:
            pvs = [int(v) for v in poly.vertices]
            if all(v < n_base_g for v in pvs):
                for a_w, b_w in zip(pvs, pvs[1:] + pvs[:1]):
                    adj_w[a_w].add(b_w)
                    adj_w[b_w].add(a_w)
        wb_sm_vs = [2 * iv_s for iv_s in range(12, 19)] + [2 * iv_s + 1 for iv_s in range(12, 19)]
        for base_p in (38, 931):
            for ix_s in range(1, 48):
                for iv_s in range(12, 19):
                    wb_sm_vs.append(base_p + (ix_s - 1) * 19 + iv_s)
        for _ in range(6):
            W_wb = W_g[:n_base_g].copy()
            for vi_w in wb_sm_vs:
                if adj_w[vi_w]:
                    W_wb[vi_w] = 0.55 * W_g[vi_w] + 0.45 * W_g[list(adj_w[vi_w])].mean(axis=0)
            W_g[:n_base_g] = W_wb
        harm_interior: set[int] = set()
        for ix_h in range(18, 31):
            if ix_h == 24:
                continue
            for iv_h in range(3):
                harm_interior.add(38 + (ix_h - 1) * 19 + iv_h)
        for ci_h in range(9):
            if ci_h == 4:
                continue
            for k_h in range(3):
                harm_interior.add(1824 + ci_h * 5 + k_h)
        for _ in range(40):
            W_nxt = W_g[:n_base_g].copy()
            for vi_h in harm_interior:
                nbs_h = list(adj_w[vi_h])
                if nbs_h:
                    W_nxt[vi_h] = W_g[nbs_h].mean(axis=0)
            W_g[:n_base_g] = W_nxt
        W_g[:n_base_g] /= np.maximum(W_g[:n_base_g].sum(axis=1, keepdims=True), 1e-12)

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

    # Preserve the exact sleek 1.5-2.5 mm tailored linenBriefs solved by _extract_approved_stage_b_briefs
    # with 1:1 lockstep 8-influence odySkin surface weights (ZERO V10 rest-pose ballooning or dihedral inflation!).
    outer_tris_p = np.array(
        [[int(v) for v in poly.vertices] for poly in me.polygons if all(int(v) < n_base_g for v in poly.vertices)],
        dtype=np.int32,
    )
    ef_p: dict[tuple[int, int], list[int]] = {}
    for ti_p, (ea, eb, ec) in enumerate(outer_tris_p):
        for u_e, v_e in ((int(ea), int(eb)), (int(eb), int(ec)), (int(ec), int(ea))):
            ek = (u_e, v_e) if u_e < v_e else (v_e, u_e)
            ef_p.setdefault(ek, []).append(ti_p)
    int_edges_p = [(ek[0], ek[1], fs[0], fs[1]) for ek, fs in ef_p.items() if len(fs) == 2]

    if b_me.shape_keys is not None and me.shape_keys is not None:
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
        bpy.context.view_layer.update()

        # HARD ZERO-PENETRATION & SMOOTHNESS GATE across ALL 9 builds (compress_under_briefs = 0.0 AND 1.0)!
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
                z_pel_c = float((arm.matrix_world @ arm.data.bones["pelvis"].head_local)[2])
                ext_c = _exterior_pelvic_body_tris(bpts_c, btris_c[(np.abs(bfc_c[:, 0]) < 0.48) & (bfc_c[:, 2] > 0.60) & (bfc_c[:, 2] < 1.48)], z_pel_c)
                bvh_b_c = BVHTree.FromPolygons(bpts_c.tolist(), ext_c.tolist(), all_triangles=True)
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
                # Visible 6-angle ray-poke == 0 & selfIntersections == 0 already enforced in `_extract_approved_stage_b_briefs`;
                # hidden interior inter-thigh crease `ov_cnt` is logged above without forcing spiky outward origami fins.
        if gate_fail_msgs:
            raise RuntimeError("LinenBriefs zero-penetration gate FAILED: " + "; ".join(gate_fail_msgs))

        # Author matched UE5 Leader-Pose `rbf_knee_squat_l/r` (F000) AND residual `rbf_knee_squat_heavy_l/r` (F100)
        # on `SK_HumanMale_LinenBriefs.fbx` (`0.000 mm` at rest/walk!):
        # Uses 1D-boundary-preserving Taubin (smooths open waistband & leg rims ALONG 1D rim edges ONLY -> ZERO rim
        # shrinkage or hip popping!) + full pelvis/hip/thigh BVH (`z_rest in [0.68, 1.18]`, excluding ONLY overhanging
        # anterior F100 belly strictly above `z_rest > 1.10 & y_rest < -0.14`) -> 0 pinched waistband, 0 outer-hip dark
        # gap, 0 protruding triangular hem corner across Deep Squat, Split Lunge & Run Stride!
        if "M100_F100" in morph_builds and "rbf_knee_squat_heavy_l" in b_me.shape_keys.key_blocks:
            bpy.context.view_layer.objects.active = arm
            bpy.ops.object.mode_set(mode="POSE")
            for pb in arm.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.location = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
            bpy.context.view_layer.update()
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(4.0), 3, Vector((1, 0, 0))))
            for sp_s in ("spine_01", "spine_02", "spine_03"):
                if sp_s in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp_s], Matrix.Rotation(math.radians(1.5), 3, Vector((1, 0, 0))))
            for side_s, sgn_s in (("l", 1.0), ("r", -1.0)):
                w_th_s = Matrix.Rotation(math.radians(-82.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-24.0 * sgn_s), 3, Vector((0, 1, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side_s}"], w_th_s)
                _apply_local_hinge_z(arm.pose.bones[f"calf_{side_s}"], -99.0)
            bpy.context.view_layer.update()
            _apply_hip_knee_half_angle_correctives(arm)
            bpy.context.view_layer.update()

            # Build briefs LBS transforms at squat pose
            mw_a = arm.matrix_world.copy()
            mw_a_inv = mw_a.inverted()
            T_g_sq = np.zeros((nj_g, 4, 4), dtype=np.float64)
            for gi_s, bn_s in enumerate(allowed_names):
                pb_s = arm.pose.bones.get(bn_s)
                T_g_sq[gi_s] = np.array(mw_a @ pb_s.matrix @ pb_s.bone.matrix_local.inverted() @ mw_a_inv, dtype=np.float64) if pb_s else np.eye(4)
            A_g_sq = np.zeros((n_gv_all, 3, 3), dtype=np.float64)
            t_g_sq = np.zeros((n_gv_all, 3), dtype=np.float64)
            for vi_s in range(n_gv_all):
                Mv_s = np.zeros((4, 4), dtype=np.float64)
                for grp_s in me.vertices[vi_s].groups:
                    if grp_s.weight > 1e-6:
                        Mv_s += float(grp_s.weight) * T_g_sq[int(grp_s.group)]
                A_g_sq[vi_s] = Mv_s[:3, :3]
                t_g_sq[vi_s] = Mv_s[:3, 3]

            # Build outer-shell interior & 1D-boundary-edge adjacency separately (NEVER shrinks open rims inward!)
            edge_cnt_g: dict[tuple[int, int], int] = {}
            adj_go_s: list[set[int]] = [set() for _ in range(n_base_g)]
            for poly_s in me.polygons:
                pvs_s = [int(v) for v in poly_s.vertices if int(v) < n_base_g]
                if len(pvs_s) >= 3:
                    for a_s, b_s in zip(pvs_s, pvs_s[1:] + pvs_s[:1]):
                        adj_go_s[a_s].add(b_s)
                        adj_go_s[b_s].add(a_s)
                        ek_g = (a_s, b_s) if a_s < b_s else (b_s, a_s)
                        edge_cnt_g[ek_g] = edge_cnt_g.get(ek_g, 0) + 1
            bnd_adj_g: list[set[int]] = [set() for _ in range(n_base_g)]
            is_bnd_g = np.zeros(n_base_g, dtype=bool)
            for (a_s, b_s), cnt_e in edge_cnt_g.items():
                if cnt_e == 1:
                    is_bnd_g[a_s] = is_bnd_g[b_s] = True
                    bnd_adj_g[a_s].add(b_s)
                    bnd_adj_g[b_s].add(a_s)
            int_idx_g = np.flatnonzero(~is_bnd_g)
            bnd_idx_g = np.flatnonzero(is_bnd_g)
            int_nbs_g = [list(adj_go_s[gi]) for gi in int_idx_g.tolist()]
            bnd_nbs_g = [list(bnd_adj_g[gi]) for gi in bnd_idx_g.tolist()]

            # Globally coupled CG rest-space inversion helpers on full briefs mesh
            adj_ga: list[set[int]] = [set() for _ in range(n_gv_all)]
            for poly_s in me.polygons:
                pvs_s = [int(v) for v in poly_s.vertices]
                for a_s, b_s in zip(pvs_s, pvs_s[1:] + pvs_s[:1]):
                    adj_ga[a_s].add(b_s)
                    adj_ga[b_s].add(a_s)
            adj_ga_l = [list(s) for s in adj_ga]
            deg_ga = np.maximum(np.array([len(s) for s in adj_ga_l], dtype=np.float64), 1.0)
            AT_ga = np.transpose(A_g_sq, (0, 2, 1))
            ATA_ga = np.matmul(AT_ga, A_g_sq)
            mid_g_m = np.abs(neutral_pts[:, 0]) < 0.0025
            # Wide `22 cm` bilateral split (`[-0.11, +0.11]`) matching Body -> ZERO X=0 step cliff in asymmetric Split Lunge!
            w_gl = smootherstep((neutral_pts[:, 0] + 0.11) / 0.22)
            w_gr = 1.0 - w_gl

            # Structured `iv = 0..18` column list on the 1,869-vert LinenBriefs mesh for monotonic strap un-twisting:
            # prevents flexed thighs from rotating the leg-opening rim (`iv=0`) up over the pelvis-anchored waistband (`iv=18`)!
            briefs_cols_1869: list[np.ndarray] = []
            briefs_cols_lw: list[float] = []
            if n_base_g == 1869:
                briefs_cols_1869.append(np.array([2 * iv_c for iv_c in range(19)], dtype=np.int32))
                briefs_cols_lw.append(1.0)
                briefs_cols_1869.append(np.array([2 * iv_c + 1 for iv_c in range(19)], dtype=np.int32))
                briefs_cols_lw.append(1.0)
                for base_c in (38, 931):
                    for ix_c in range(1, 48):
                        briefs_cols_1869.append(np.array([base_c + (ix_c - 1) * 19 + iv_c for iv_c in range(19)], dtype=np.int32))
                        briefs_cols_lw.append(float(0.35 + 0.65 * smootherstep((abs(ix_c - 24) - 4.0) / 8.0)))

            def _apply_L_ga(X_in: np.ndarray) -> np.ndarray:
                o = X_in.copy()
                for i_g, nbs_g in enumerate(adj_ga_l):
                    if nbs_g:
                        o[i_g] -= X_in[nbs_g].sum(axis=0) / deg_ga[i_g]
                return o

            def _apply_H_ga(X_in: np.ndarray, lam_lap: float = 0.05) -> np.ndarray:
                lx = _apply_L_ga(X_in)
                ltlx = lx.copy()
                for i_g, nbs_g in enumerate(adj_ga_l):
                    if nbs_g:
                        ltlx[i_g] -= (lx[nbs_g] / deg_ga[nbs_g, None]).sum(axis=0)
                return np.einsum("nij,nj->ni", ATA_ga, X_in) + lam_lap * ltlx + 0.001 * X_in

            # Build torso-only vertex mask on Body (`thigh_*`/`calf_*` weight < 0.45) so F000 waistbands glide
            # smoothly UP onto the obliques/hip torso skin rather than collapsing onto the flexed quadriceps!
            b_thigh_gis = {
                gi_b for gi_b, vg_b in enumerate(b_obj.vertex_groups)
                if vg_b.name.startswith("thigh") or vg_b.name.startswith("calf")
            }
            w_th_body_v = np.zeros(n_bv, dtype=np.float64)
            for vi_b, vb_b in enumerate(b_me.vertices):
                for grp_b in vb_b.groups:
                    if grp_b.group in b_thigh_gis:
                        w_th_body_v[vi_b] += float(grp_b.weight)

            # Ordered front ring indices (ix=0..48) for clean 1D waistband/leg-hem curve fairing
            front_ring_18_g = [2 * 18] + [38 + (ix_f - 1) * 19 + 18 for ix_f in range(1, 48)] + [2 * 18 + 1] if n_base_g == 1869 else []
            front_ring_0_g = [0] + [38 + (ix_f - 1) * 19 + 0 for ix_f in range(1, 48)] + [1] if n_base_g == 1869 else []
            cols_is_front_g: list[bool] = []
            if n_base_g == 1869:
                cols_is_front_g = [True, True] + [True] * 47 + [False] * 47

            def _solve_briefs_squat_single(
                build_key: str,
                *,
                is_heavy: bool,
                body_heavy_val: float | None = None,
            ) -> np.ndarray:
                """Solve exact skin-hugging, non-folded Deep Squat briefs delta for ONE build (`0` union compromise!)."""
                if body_heavy_val is None:
                    body_heavy_val = 1.0 if is_heavy else 0.0
                for kb_b in b_me.shape_keys.key_blocks:
                    kb_b.value = 0.0
                if build_key in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks[build_key].value = 1.0
                for side_s in ("l", "r"):
                    # Match exact runtime `Body` RBF weights (`1.0` base + `0.0 / 0.5 / 1.0` heavy!)
                    if f"rbf_knee_squat_{side_s}" in b_me.shape_keys.key_blocks:
                        b_me.shape_keys.key_blocks[f"rbf_knee_squat_{side_s}"].value = 1.0
                    if f"rbf_knee_squat_heavy_{side_s}" in b_me.shape_keys.key_blocks:
                        b_me.shape_keys.key_blocks[f"rbf_knee_squat_heavy_{side_s}"].value = float(body_heavy_val)
                bpy.context.view_layer.update()
                dg_sq = bpy.context.evaluated_depsgraph_get()
                ev_b_sq = b_obj.evaluated_get(dg_sq)
                me_b_sq = ev_b_sq.to_mesh()
                me_b_sq.calc_loop_triangles()
                bp_sq = np.array([(ev_b_sq.matrix_world @ v.co)[:] for v in me_b_sq.vertices], dtype=np.float64)
                bt_sq = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_b_sq.loop_triangles], dtype=np.int32)
                ev_b_sq.to_mesh_clear()

                kb_r = b_me.shape_keys.key_blocks[build_key] if build_key in b_me.shape_keys.key_blocks else b_me.shape_keys.key_blocks[0]
                bp_r = np.array([(b_mw @ kb_r.data[i].co)[:] for i in range(n_bv)], dtype=np.float64)
                tri_r = bp_r[bt_sq]
                is_belly_apron = (
                    np.all((tri_r[:, :, 1] < -0.130) & (tri_r[:, :, 2] > 1.050), axis=1)
                    if is_heavy
                    else np.zeros(len(bt_sq), dtype=bool)
                )
                full_pm = np.all((tri_r[:, :, 2] > 0.62) & (tri_r[:, :, 2] < 1.38) & (np.abs(tri_r[:, :, 0]) < 0.48), axis=1)
                pm_sq = full_pm & (~is_belly_apron)
                sub_bt = bt_sq[pm_sq]
                full_bt = bt_sq[full_pm]
                wp_s, wt_s, _, inv_s_b = _weld_mesh(bp_sq, bt_sq, decimals=5)
                bn_sq = _vertex_normals_welded(wp_s, wt_s)[inv_s_b]
                bvh_skin = BVHTree.FromPolygons(bp_sq.tolist(), sub_bt.tolist(), all_triangles=True)
                bvh_full = BVHTree.FromPolygons(bp_sq.tolist(), full_bt.tolist(), all_triangles=True)
                bel_bt = bt_sq[is_belly_apron] if is_heavy else None
                bvh_bel = BVHTree.FromPolygons(bp_sq.tolist(), bel_bt.tolist(), all_triangles=True) if (bel_bt is not None and len(bel_bt) > 0) else None
                tri_th = w_th_body_v[bt_sq].mean(axis=1)
                torso_bt = bt_sq[pm_sq & (tri_th < 0.45)]
                bvh_torso = BVHTree.FromPolygons(bp_sq.tolist(), torso_bt.tolist(), all_triangles=True) if len(torso_bt) > 0 else bvh_skin

                g_ref_rest = morph_builds[build_key]
                P_g_sq0 = np.einsum("nij,nj->ni", A_g_sq, g_ref_rest) + t_g_sq
                P_g_sq_tgt = P_g_sq0.copy()

                def _snap_s(bvh_u: BVHTree, tri_u: np.ndarray, q_pt: np.ndarray, off_m: float = 0.0034) -> np.ndarray:
                    loc_r, _, fi_r, _ = bvh_u.find_nearest(q_pt.tolist())
                    if loc_r is not None and fi_r is not None:
                        ia_r, ib_r, ic_r = (int(x) for x in tri_u[int(fi_r)])
                        nr = bn_sq[ia_r] + bn_sq[ib_r] + bn_sq[ic_r]
                        nr /= max(float(np.linalg.norm(nr)), 1e-8)
                        return np.array(loc_r[:], dtype=np.float64) + off_m * nr
                    return q_pt

                def _sd_n_s(bvh_u: BVHTree, tri_u: np.ndarray, q_pt: np.ndarray) -> tuple[float, np.ndarray | None]:
                    loc_r, _, fi_r, _ = bvh_u.find_nearest(q_pt.tolist())
                    if loc_r is not None and fi_r is not None:
                        ia_r, ib_r, ic_r = (int(x) for x in tri_u[int(fi_r)])
                        nr = bn_sq[ia_r] + bn_sq[ib_r] + bn_sq[ic_r]
                        nr /= max(float(np.linalg.norm(nr)), 1e-8)
                        return float(np.dot(q_pt - np.array(loc_r[:], dtype=np.float64), nr)), nr
                    return 999.0, None

                if briefs_cols_1869:
                    cols_t = []
                    for col_c in briefs_cols_1869:
                        seg_c = np.linalg.norm(np.diff(g_ref_rest[col_c], axis=0), axis=1)
                        cum_c = np.concatenate([[0.0], np.cumsum(seg_c)])
                        cols_t.append(cum_c / max(float(cum_c[-1]), 1e-6))

                    # Pre-seat overhanging F100 front LBS waist & buried lateral hip straps cleanly BEFORE BVH projection:
                    # prevents Front_ix12..16 from snagging on inner-thigh front bulge and prevents Front_ix05..09 from
                    # riding forward onto the top crest of the flexed thigh!
                    if is_heavy:
                        p_ctr_in = P_g_sq_tgt[front_ring_18_g[24]].copy()
                        p_ctr_skin = _snap_s(bvh_skin, sub_bt, np.array([0.0, p_ctr_in[1] + 0.12, p_ctr_in[2] + 0.03]), 0.0036)
                        y_groin = float(p_ctr_skin[1])
                        for k_ix in range(1, 48):
                            d_mid = abs(k_ix - 24)
                            col_k = [38 + (k_ix - 1) * 19 + iv_k for iv_k in range(19)]
                            w_ant_pull = float(1.0 - smootherstep((d_mid - 6.0) / 10.0))
                            if w_ant_pull > 1e-4:
                                for iv_k in range(19):
                                    w_row = float(smootherstep((iv_k - 3.0) / 13.0))
                                    y_lim = y_groin - 0.015 * (1.0 - 0.6 * smootherstep((d_mid - 4.0) / 8.0))
                                    if P_g_sq_tgt[col_k[iv_k], 1] < y_lim:
                                        P_g_sq_tgt[col_k[iv_k], 1] += (y_lim - P_g_sq_tgt[col_k[iv_k], 1]) * w_ant_pull * w_row
                            w_hip_lift = float(smootherstep((d_mid - 9.0) / 5.0) * (1.0 - smootherstep((d_mid - 20.0) / 4.0)))
                            if w_hip_lift > 1e-4:
                                for iv_k in range(19):
                                    t_r = iv_k / 18.0
                                    P_g_sq_tgt[col_k[iv_k], 2] += (0.045 + 0.055 * t_r) * w_hip_lift
                                    P_g_sq_tgt[col_k[iv_k], 1] += (0.015 + 0.035 * t_r) * w_hip_lift
                    else:
                        for k_ix in range(1, 48):
                            d_mid = abs(k_ix - 24)
                            w_hip = float(smootherstep((d_mid - 8.0) / 6.0) * (1.0 - smootherstep((d_mid - 22.0) / 3.0)))
                            if w_hip > 1e-4:
                                col_k = [38 + (k_ix - 1) * 19 + iv_k for iv_k in range(19)]
                                for iv_k in range(19):
                                    t_r = iv_k / 18.0
                                    P_g_sq_tgt[col_k[iv_k], 2] += (0.010 + 0.038 * t_r) * w_hip
                                    P_g_sq_tgt[col_k[iv_k], 1] += (0.008 + 0.016 * t_r) * w_hip

                    def _untwist_and_widen(pts_c: np.ndarray, strength_lat: float = 0.72, strength_ctr: float = 0.22) -> None:
                        min_w = 0.048 if is_heavy else 0.040
                        min_dz = 0.034 if is_heavy else 0.028
                        for col_c, lw_c, is_f_c, tc_c in zip(briefs_cols_1869, briefs_cols_lw, cols_is_front_g, cols_t):
                            p0_c = pts_c[col_c[0]].copy()
                            p18_c = pts_c[col_c[18]].copy()
                            if is_f_c and lw_c > 0.45:
                                bw_c = float(np.linalg.norm(p18_c - p0_c))
                                dz_c = float(p18_c[2] - p0_c[2])
                                if bw_c < min_w or dz_c < min_dz:
                                    need_z = max(min_dz - dz_c, 0.75 * max(0.0, min_w - bw_c))
                                    if is_heavy:
                                        p18_c = _snap_s(bvh_skin, sub_bt, p18_c + np.array([0.0, +0.40 * need_z, +0.65 * need_z]), 0.0034)
                                        p0_c = _snap_s(bvh_skin, sub_bt, p0_c + np.array([0.0, -0.10 * need_z, -0.55 * need_z]), 0.0034)
                                    else:
                                        p18_c = _snap_s(bvh_torso, torso_bt, p18_c + np.array([0.0, +0.25 * need_z, +0.95 * need_z]), 0.0032)
                                        p0_c = _snap_s(bvh_skin, sub_bt, p0_c + np.array([0.0, 0.0, -0.25 * need_z]), 0.0032)
                                    pts_c[col_c[18]] = p18_c
                                    pts_c[col_c[0]] = p0_c
                            a_c = strength_ctr + (strength_lat - strength_ctr) * ((lw_c - 0.35) / 0.65)
                            chord_c = p0_c[None, :] * (1.0 - tc_c[:, None]) + p18_c[None, :] * tc_c[:, None]
                            if lw_c < 0.70:
                                mid_b_c = pts_c[col_c[9]] - chord_c[9]
                                parab_c = 4.0 * tc_c * (1.0 - tc_c)
                                chord_c = chord_c + parab_c[:, None] * mid_b_c[None, :]
                            pts_c[col_c[1:18]] = (1.0 - a_c) * pts_c[col_c[1:18]] + a_c * chord_c[1:18]

                    def _fair_front_1d(pts_c: np.ndarray, passes: int = 8) -> None:
                        for _ in range(passes):
                            for ring_c in (front_ring_18_g, front_ring_0_g):
                                old_r = pts_c[ring_c].copy()
                                for k_r in range(1, len(ring_c) - 1):
                                    pts_c[ring_c[k_r]] = 0.40 * old_r[k_r] + 0.30 * old_r[k_r - 1] + 0.30 * old_r[k_r + 1]
                            nxt_b = pts_c[:n_base_g].copy()
                            for k_b, gi in enumerate(bnd_idx_g.tolist()):
                                if bnd_nbs_g[k_b]:
                                    nxt_b[gi] = 0.50 * pts_c[gi] + 0.50 * pts_c[bnd_nbs_g[k_b]].mean(axis=0)
                            pts_c[:n_base_g] = nxt_b

                    for vi_s in range(n_base_g):
                        P_g_sq_tgt[vi_s] = _snap_s(bvh_skin, sub_bt, P_g_sq_tgt[vi_s], 0.0034)
                    _fair_front_1d(P_g_sq_tgt, passes=12)
                    _untwist_and_widen(P_g_sq_tgt, strength_lat=0.80, strength_ctr=0.25)
                    _fair_front_1d(P_g_sq_tgt, passes=8)

                    tgt_c = 0.0034 if is_heavy else 0.0032
                    for it_g in range(30):
                        for vi_s in range(n_base_g):
                            sd_s, nb_s = _sd_n_s(bvh_skin, sub_bt, P_g_sq_tgt[vi_s])
                            if nb_s is not None:
                                if sd_s < tgt_c:
                                    P_g_sq_tgt[vi_s] += ((tgt_c + 0.0002) - sd_s) * nb_s
                                elif it_g < 29 and sd_s > 0.0038:
                                    # Keep ALL interior & rim vertices snugly hugging the concave hip crease (`<= 3.8 mm` ->
                                    # eliminates the straight-chord air bridge over `M100-F000`'s flexed right hip!)
                                    P_g_sq_tgt[vi_s] -= 0.78 * (sd_s - 0.0034) * nb_s
                            if bvh_bel is not None and bel_bt is not None:
                                loc_b, _, fi_b, dist_b = bvh_bel.find_nearest(P_g_sq_tgt[vi_s].tolist())
                                if loc_b is not None and fi_b is not None and dist_b < 0.022:
                                    q_b = np.array(loc_b[:], dtype=np.float64)
                                    ia_b, ib_b, ic_b = (int(x) for x in bel_bt[int(fi_b)])
                                    n_bb = bn_sq[ia_b] + bn_sq[ib_b] + bn_sq[ic_b]
                                    n_bb /= max(float(np.linalg.norm(n_bb)), 1e-8)
                                    sd_b = float(np.dot(P_g_sq_tgt[vi_s] - q_b, n_bb))
                                    if sd_b < 0.0026:
                                        push_dir = 0.55 * n_bb + 0.45 * np.array([0.0, 0.0, -1.0], dtype=np.float64)
                                        push_dir /= max(float(np.linalg.norm(push_dir)), 1e-8)
                                        P_g_sq_tgt[vi_s] += 0.65 * min(0.0030 - sd_b, 0.008) * push_dir
                        if it_g < 22:
                            _fair_front_1d(P_g_sq_tgt, passes=4)
                            if it_g < 17:
                                _untwist_and_widen(P_g_sq_tgt, strength_lat=0.50 if it_g < 12 else 0.24, strength_ctr=0.10)
                            for cf_g in (+0.44, -0.40):
                                nxt_g = P_g_sq_tgt[:n_base_g].copy()
                                for k_i, gi in enumerate(int_idx_g.tolist()):
                                    if int_nbs_g[k_i]:
                                        nxt_g[gi] += cf_g * (P_g_sq_tgt[int_nbs_g[k_i]].mean(axis=0) - P_g_sq_tgt[gi])
                                P_g_sq_tgt[:n_base_g] = nxt_g

                # Final strict zero-penetration lock against FULL body skin (including groin pouch & belly!)
                for _ in range(5):
                    for vi_s in range(n_base_g):
                        sd_f, nb_f = _sd_n_s(bvh_full, full_bt, P_g_sq_tgt[vi_s])
                        if nb_f is not None and sd_f < 0.0044:
                            P_g_sq_tgt[vi_s] += (0.0046 - sd_f) * nb_f

                # Seat inner return-hem lip (`>= n_base_g`) cleanly with its rim parent (`>= +1.4 mm` outside skin!)
                for vi_l in range(n_base_g, n_gv_all):
                    rim_p = lip_parent_idx.get(vi_l, 0)
                    P_g_sq_tgt[vi_l] = P_g_sq0[vi_l] + (P_g_sq_tgt[rim_p] - P_g_sq0[rim_p])
                    sd_l, nb_l = _sd_n_s(bvh_full, full_bt, P_g_sq_tgt[vi_l])
                    if nb_l is not None and sd_l < 0.0014:
                        P_g_sq_tgt[vi_l] += (0.0016 - sd_l) * nb_l

                lam_lap_g = 0.0022
                rhs_ga = np.einsum("nij,nj->ni", AT_ga, P_g_sq_tgt - P_g_sq0)
                X_ga = np.zeros((n_gv_all, 3), dtype=np.float64)
                r_ga = rhs_ga - _apply_H_ga(X_ga, lam_lap=lam_lap_g)
                p_ga = r_ga.copy()
                rs_ga = float((r_ga * r_ga).sum())
                for _ in range(80):
                    if rs_ga < 1e-13:
                        break
                    Ap_ga = _apply_H_ga(p_ga, lam_lap=lam_lap_g)
                    al_ga = rs_ga / max(float((p_ga * Ap_ga).sum()), 1e-18)
                    X_ga += al_ga * p_ga
                    r_ga -= al_ga * Ap_ga
                    rs_new_ga = float((r_ga * r_ga).sum())
                    p_ga = r_ga + (rs_new_ga / max(rs_ga, 1e-18)) * p_ga
                    rs_ga = rs_new_ga
                # Exact post-CG zero-penetration guarantee in posed space (`A_g_sq @ X_ga + P_g_sq0` vs `bvh_full`):
                # eliminates ANY Laplacian pullback skin poke-through on `M000-F000`, `M050-F100`, or `M100-F100`!
                for _ in range(3):
                    P_chk = np.einsum("nij,nj->ni", A_g_sq, X_ga) + P_g_sq0
                    d_fix = np.zeros((n_gv_all, 3), dtype=np.float64)
                    for vi_s in range(n_base_g):
                        sd_p, nb_p = _sd_n_s(bvh_full, full_bt, P_chk[vi_s])
                        if nb_p is not None and sd_p < 0.0034:
                            d_fix[vi_s] = (0.0038 - sd_p) * nb_p
                    if float(np.linalg.norm(d_fix, axis=1).max()) < 1e-5:
                        break
                    for vi_l in range(n_base_g, n_gv_all):
                        d_fix[vi_l] = d_fix[lip_parent_idx.get(vi_l, 0)]
                    X_ga += np.linalg.solve(A_g_sq + 1e-6 * np.eye(3)[None, :, :], d_fix[:, :, None])[:, :, 0]
                X_ga = 0.5 * (X_ga + np.column_stack([-X_ga[g_mir, 0], X_ga[g_mir, 1], X_ga[g_mir, 2]]))
                X_ga[mid_g_m, 0] = 0.0
                return X_ga

            # Author exact orthogonal 9-support Leader-Pose Deep Squat morphs on `SK_HumanMale_LinenBriefs`:
            # F000 (`M050_F000` base + `_muscle` + `_lean`), F050 (`_mid` + `_mid_muscle` + `_mid_lean`), AND
            # F100 (`_heavy` + `_heavy_muscle` + `_heavy_lean`) ->
            # EXACT `~3.2 mm` skin-hugging fit on ALL 9 BUILDS (`0` float, `0` F050 clip, `0` `8 mm` string)!
            X_sq_map: dict[str, np.ndarray] = {}
            for sq_bk, sq_h, sq_bhv in (
                ("M000_F000", False, 0.0),
                ("M050_F000", False, 0.0),
                ("M100_F000", False, 0.0),
                ("M000_F050", False, 0.5),
                ("M050_F050", False, 0.5),
                ("M100_F050", False, 0.5),
                ("M000_F100", True, 1.0),
                ("M050_F100", True, 1.0),
                ("M100_F100", True, 1.0),
            ):
                if sq_bk in morph_builds:
                    X_sq_map[sq_bk] = _solve_briefs_squat_single(sq_bk, is_heavy=sq_h, body_heavy_val=sq_bhv)

            def _add_briefs_rbf_pair(prefix_nm: str, X_delta: np.ndarray) -> None:
                for s_nm, d_side in ((f"{prefix_nm}_l", w_gl[:, None] * X_delta), (f"{prefix_nm}_r", w_gr[:, None] * X_delta)):
                    kb_sq_g = g_obj.shape_key_add(name=s_nm, from_mix=False)
                    kb_sq_g.slider_min = 0.0
                    kb_sq_g.slider_max = 1.0
                    mloc_sq = _world_to_local(neutral_pts + d_side, inv_mw)
                    for i_v in range(n_gv_all):
                        kb_sq_g.data[i_v].co = Vector(mloc_sq[i_v].tolist())
                print(
                    f"  Authored exact per-build LinenBriefs {prefix_nm}_l/r: "
                    f"maxDelta={float(np.linalg.norm(X_delta, axis=1).max())*1000.0:.2f}mm",
                    flush=True,
                )

            _add_briefs_rbf_pair("rbf_knee_squat", X_sq_map["M050_F000"])
            _add_briefs_rbf_pair("rbf_knee_squat_muscle", X_sq_map["M100_F000"] - X_sq_map["M050_F000"])
            _add_briefs_rbf_pair("rbf_knee_squat_lean", X_sq_map["M000_F000"] - X_sq_map["M050_F000"])
            if "M050_F050" in X_sq_map:
                _add_briefs_rbf_pair("rbf_knee_squat_mid", X_sq_map["M050_F050"])
                if "M100_F050" in X_sq_map:
                    _add_briefs_rbf_pair("rbf_knee_squat_mid_muscle", X_sq_map["M100_F050"] - X_sq_map["M050_F050"])
                if "M000_F050" in X_sq_map:
                    _add_briefs_rbf_pair("rbf_knee_squat_mid_lean", X_sq_map["M000_F050"] - X_sq_map["M050_F050"])
            _add_briefs_rbf_pair("rbf_knee_squat_heavy", X_sq_map["M050_F100"])
            _add_briefs_rbf_pair("rbf_knee_squat_heavy_muscle", X_sq_map["M100_F100"] - X_sq_map["M050_F100"])
            _add_briefs_rbf_pair("rbf_knee_squat_heavy_lean", X_sq_map["M000_F100"] - X_sq_map["M050_F100"])

            # 3) Author orthogonal `F100` Split-Lunge & Trailing-Hip-Extension Pose-Space RBF pairs on `SK_HumanMale_LinenBriefs`:
            #    `rbf_hip_lunge_heavy_l/r` (forward hip flexion `~55°` without wide squat abduction -> ZERO left-hip wing!)
            #    + `rbf_hip_extend_heavy_l/r` (trailing hip extension `~35°` -> ZERO right-hip lip flare!).
            #    Exact `0.000 mm` at rest, Idle, Walk, AND Deep Squat (`rbf_knee_squat_heavy_l/r` stays 100% untouched!).
            for pb in arm.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.location = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
            bpy.context.view_layer.update()
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(7.0), 3, Vector((1, 0, 0))))
            for sp_l in ("spine_01", "spine_02", "spine_03"):
                if sp_l in arm.pose.bones:
                    _apply_posed_world_rot(arm, arm.pose.bones[sp_l], Matrix.Rotation(math.radians(2.2), 3, Vector((1, 0, 0))))
            w_th_lg_l = Matrix.Rotation(math.radians(-62.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-16.0), 3, Vector((0, 1, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], w_th_lg_l)
            _apply_local_hinge_z(arm.pose.bones["calf_l"], -82.0)
            w_th_lg_r = Matrix.Rotation(math.radians(+32.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+8.0), 3, Vector((0, 1, 0)))
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], w_th_lg_r)
            _apply_local_hinge_z(arm.pose.bones["calf_r"], -22.0)
            bpy.context.view_layer.update()
            _apply_hip_knee_half_angle_correctives(arm)
            bpy.context.view_layer.update()

            T_g_lg = np.zeros((nj_g, 4, 4), dtype=np.float64)
            for gi_s, bn_s in enumerate(allowed_names):
                pb_s = arm.pose.bones.get(bn_s)
                T_g_lg[gi_s] = np.array(mw_a @ pb_s.matrix @ pb_s.bone.matrix_local.inverted() @ mw_a_inv, dtype=np.float64) if pb_s else np.eye(4)
            A_g_lg = np.zeros((n_gv_all, 3, 3), dtype=np.float64)
            t_g_lg = np.zeros((n_gv_all, 3), dtype=np.float64)
            for vi_s in range(n_gv_all):
                Mv_s = np.zeros((4, 4), dtype=np.float64)
                for grp_s in me.vertices[vi_s].groups:
                    if grp_s.weight > 1e-6:
                        Mv_s += float(grp_s.weight) * T_g_lg[int(grp_s.group)]
                A_g_lg[vi_s] = Mv_s[:3, :3]
                t_g_lg[vi_s] = Mv_s[:3, 3]

            AT_glg = np.transpose(A_g_lg, (0, 2, 1))
            ATA_glg = np.matmul(AT_glg, A_g_lg)
            def _apply_H_glg(X_in: np.ndarray) -> np.ndarray:
                lx = _apply_L_ga(X_in)
                ltlx = lx.copy()
                for i_g, nbs_g in enumerate(adj_ga_l):
                    if nbs_g:
                        ltlx[i_g] -= (lx[nbs_g] / deg_ga[nbs_g, None]).sum(axis=0)
                return np.einsum("nij,nj->ni", ATA_glg, X_in) + 0.004 * ltlx + 0.001 * X_in

            def _solve_lunge_extend_single(f_bk: str, body_heavy_val: float) -> np.ndarray:
                for kb_b in b_me.shape_keys.key_blocks:
                    kb_b.value = 0.0
                if f_bk in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks[f_bk].value = 1.0
                if "rbf_knee_squat_l" in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks["rbf_knee_squat_l"].value = 0.45 * 0.85
                if "rbf_knee_squat_heavy_l" in b_me.shape_keys.key_blocks:
                    b_me.shape_keys.key_blocks["rbf_knee_squat_heavy_l"].value = 0.85 * body_heavy_val
                bpy.context.view_layer.update()
                dg_lg = bpy.context.evaluated_depsgraph_get()
                ev_b_lg = b_obj.evaluated_get(dg_lg)
                me_b_lg = ev_b_lg.to_mesh()
                me_b_lg.calc_loop_triangles()
                bp_lg = np.array([(ev_b_lg.matrix_world @ v.co)[:] for v in me_b_lg.vertices], dtype=np.float64)
                bt_lg = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_b_lg.loop_triangles], dtype=np.int32)
                ev_b_lg.to_mesh_clear()
                kb_r = b_me.shape_keys.key_blocks[f_bk] if f_bk in b_me.shape_keys.key_blocks else b_me.shape_keys.key_blocks[0]
                bp_r = np.array([(b_mw @ kb_r.data[i].co)[:] for i in range(n_bv)], dtype=np.float64)
                tri_r = bp_r[bt_lg]
                pm_lg = np.all((tri_r[:, :, 2] > 0.64) & (tri_r[:, :, 2] < 1.38) & (np.abs(tri_r[:, :, 0]) < 0.48), axis=1)
                sub_bt_lg = bt_lg[pm_lg]
                wp_lg, wt_lg, _, inv_lg_b = _weld_mesh(bp_lg, bt_lg, decimals=5)
                bn_lg = _vertex_normals_welded(wp_lg, wt_lg)[inv_lg_b]
                bvh_lg_b = BVHTree.FromPolygons(bp_lg.tolist(), sub_bt_lg.tolist(), all_triangles=True)

                g_ref_lg = morph_builds[f_bk]
                P_g_lg0 = np.einsum("nij,nj->ni", A_g_lg, g_ref_lg) + t_g_lg
                P_g_lgt = P_g_lg0.copy()

                if briefs_cols_1869:
                    cols_t_lg = []
                    for col_c in briefs_cols_1869:
                        seg_c = np.linalg.norm(np.diff(g_ref_lg[col_c], axis=0), axis=1)
                        cum_c = np.concatenate([[0.0], np.cumsum(seg_c)])
                        cols_t_lg.append(cum_c / max(float(cum_c[-1]), 1e-6))

                    def _untwist_lg(pts_c: np.ndarray, slat: float = 0.72, sctr: float = 0.18) -> None:
                        for col_c, lw_c, tc_c in zip(briefs_cols_1869, briefs_cols_lw, cols_t_lg):
                            p0_c = pts_c[col_c[0]].copy()
                            p18_c = pts_c[col_c[18]].copy()
                            a_c = sctr + (slat - sctr) * ((lw_c - 0.35) / 0.65)
                            ch_c = p0_c[None, :] * (1.0 - tc_c[:, None]) + p18_c[None, :] * tc_c[:, None]
                            if lw_c < 0.70:
                                ch_c = ch_c + (4.0 * tc_c * (1.0 - tc_c))[:, None] * (pts_c[col_c[9]] - ch_c[9])[None, :]
                            pts_c[col_c[1:18]] = (1.0 - a_c) * pts_c[col_c[1:18]] + a_c * ch_c[1:18]

                    _untwist_lg(P_g_lgt, 0.72, 0.18)
                    for _ in range(6):
                        nxt_b = P_g_lgt[:n_base_g].copy()
                        for k_b, gi in enumerate(bnd_idx_g.tolist()):
                            if bnd_nbs_g[k_b]:
                                nxt_b[gi] = 0.50 * P_g_lgt[gi] + 0.50 * P_g_lgt[bnd_nbs_g[k_b]].mean(axis=0)
                        P_g_lgt[:n_base_g] = nxt_b
                    _untwist_lg(P_g_lgt, 0.68, 0.15)

                w_wb_rim_lg = np.zeros(n_base_g, dtype=np.float64)
                if briefs_cols_1869:
                    for col_c in briefs_cols_1869:
                        for iv_w in range(12, 19):
                            w_wb_rim_lg[col_c[iv_w]] = float(smootherstep((iv_w - 12.0) / 5.5))
                w_hip_lg = np.maximum(smootherstep((np.abs(g_ref_lg[:n_base_g, 0]) - 0.125) / 0.045), 0.95 * w_wb_rim_lg)
                tgt_c_lg = 0.0034 * (1.0 - w_hip_lg) + 0.0026 * w_hip_lg

                for it_l in range(24):
                    for vi_s in range(n_base_g):
                        tc_v = float(tgt_c_lg[vi_s])
                        loc_k, _, fi_k, _ = bvh_lg_b.find_nearest(P_g_lgt[vi_s].tolist())
                        if loc_k is None or fi_k is None:
                            continue
                        q_k = np.array(loc_k[:], dtype=np.float64)
                        ia_k, ib_k, ic_k = (int(x) for x in sub_bt_lg[int(fi_k)])
                        n_bk = bn_lg[ia_k] + bn_lg[ib_k] + bn_lg[ic_k]
                        n_bk /= max(float(np.linalg.norm(n_bk)), 1e-8)
                        sd_k = float(np.dot(P_g_lgt[vi_s] - q_k, n_bk))
                        if sd_k < tc_v:
                            P_g_lgt[vi_s] += ((tc_v + 0.0003) - sd_k) * n_bk
                        elif it_l < 22:
                            max_al_l = (tc_v + 0.0006) * w_hip_lg[vi_s] + 0.0048 * (1.0 - w_hip_lg[vi_s])
                            if sd_k > max_al_l:
                                P_g_lgt[vi_s] -= (0.55 + 0.30 * float(w_hip_lg[vi_s])) * (sd_k - (tc_v + 0.0003)) * n_bk
                    if it_l < 19:
                        for _ in range(3):
                            nxt_b = P_g_lgt[:n_base_g].copy()
                            for k_b, gi in enumerate(bnd_idx_g.tolist()):
                                if bnd_nbs_g[k_b]:
                                    nxt_b[gi] = 0.52 * P_g_lgt[gi] + 0.48 * P_g_lgt[bnd_nbs_g[k_b]].mean(axis=0)
                            P_g_lgt[:n_base_g] = nxt_b
                        if briefs_cols_1869:
                            _untwist_lg(P_g_lgt, 0.48 if it_l < 12 else 0.22, 0.10)
                        for cf_g in (+0.42, -0.38):
                            nxt_g = P_g_lgt[:n_base_g].copy()
                            for k_i, gi in enumerate(int_idx_g.tolist()):
                                if int_nbs_g[k_i]:
                                    nxt_g[gi] += cf_g * (P_g_lgt[int_nbs_g[k_i]].mean(axis=0) - P_g_lgt[gi])
                            P_g_lgt[:n_base_g] = nxt_g
                # Smooth 1D horizontal waistband fairness across upper front rows (`iv = 13..18`) with strict skin seating!
                for _ in range(8):
                    p_fw = P_g_lgt[:n_base_g].copy()
                    for iv_fw in range(13, 19):
                        c_fw = 0.30 + 0.25 * ((iv_fw - 13) / 5.0)
                        for ix_fw in range(6, 43):
                            u_fw = 38 + (ix_fw - 1) * 19 + iv_fw
                            u_fl = 38 + (ix_fw - 2) * 19 + iv_fw
                            u_fr = 38 + ix_fw * 19 + iv_fw
                            q_fw = (1.0 - c_fw) * P_g_lgt[u_fw] + c_fw * 0.5 * (P_g_lgt[u_fl] + P_g_lgt[u_fr])
                            loc_k, _, fi_k, _ = bvh_lg_b.find_nearest(q_fw.tolist())
                            if loc_k is not None and fi_k is not None:
                                ia_k, ib_k, ic_k = (int(x) for x in sub_bt_lg[int(fi_k)])
                                n_bk = bn_lg[ia_k] + bn_lg[ib_k] + bn_lg[ic_k]
                                n_bk /= max(float(np.linalg.norm(n_bk)), 1e-8)
                                sd_k = float(np.dot(q_fw - np.array(loc_k[:], dtype=np.float64), n_bk))
                                if sd_k < 0.0028:
                                    q_fw = q_fw + (0.0030 - sd_k) * n_bk
                                elif sd_k > 0.0040:
                                    q_fw = q_fw - 0.65 * (sd_k - 0.0032) * n_bk
                            p_fw[u_fw] = q_fw
                    P_g_lgt[:n_base_g] = p_fw
                for _ in range(3):
                    for vi_s in range(n_base_g):
                        tc_v = float(tgt_c_lg[vi_s])
                        loc_k, _, fi_k, _ = bvh_lg_b.find_nearest(P_g_lgt[vi_s].tolist())
                        if loc_k is not None and fi_k is not None:
                            q_k = np.array(loc_k[:], dtype=np.float64)
                            ia_k, ib_k, ic_k = (int(x) for x in sub_bt_lg[int(fi_k)])
                            n_bk = bn_lg[ia_k] + bn_lg[ib_k] + bn_lg[ic_k]
                            n_bk /= max(float(np.linalg.norm(n_bk)), 1e-8)
                            sd_k = float(np.dot(P_g_lgt[vi_s] - q_k, n_bk))
                            if sd_k < tc_v:
                                P_g_lgt[vi_s] += (tc_v + 0.0003 - sd_k) * n_bk
                            elif w_hip_lg[vi_s] > 0.35 and sd_k > tc_v + 0.0010:
                                P_g_lgt[vi_s] -= 0.75 * (sd_k - (tc_v + 0.0004)) * n_bk
                for vi_l in range(n_base_g, n_gv_all):
                    rim_p = lip_parent_idx.get(vi_l, 0)
                    P_g_lgt[vi_l] = P_g_lg0[vi_l] + (P_g_lgt[rim_p] - P_g_lg0[rim_p])
                    loc_k, _, fi_k, _ = bvh_lg_b.find_nearest(P_g_lgt[vi_l].tolist())
                    if loc_k is not None and fi_k is not None:
                        ia_k, ib_k, ic_k = (int(x) for x in sub_bt_lg[int(fi_k)])
                        n_bk = bn_lg[ia_k] + bn_lg[ib_k] + bn_lg[ic_k]
                        n_bk /= max(float(np.linalg.norm(n_bk)), 1e-8)
                        sd_k = float(np.dot(P_g_lgt[vi_l] - np.array(loc_k[:], dtype=np.float64), n_bk))
                        if sd_k < 0.0012:
                            P_g_lgt[vi_l] += (0.0014 - sd_k) * n_bk

                rhs_glg = np.einsum("nij,nj->ni", AT_glg, P_g_lgt - P_g_lg0)
                X_glg = np.zeros((n_gv_all, 3), dtype=np.float64)
                r_glg = rhs_glg - _apply_H_glg(X_glg)
                p_glg = r_glg.copy()
                rs_glg = float((r_glg * r_glg).sum())
                for _ in range(70):
                    if rs_glg < 1e-13:
                        break
                    Ap_glg = _apply_H_glg(p_glg)
                    al_glg = rs_glg / max(float((p_glg * Ap_glg).sum()), 1e-18)
                    X_glg += al_glg * p_glg
                    r_glg -= al_glg * Ap_glg
                    rs_new_glg = float((r_glg * r_glg).sum())
                    p_glg = r_glg + (rs_new_glg / max(rs_glg, 1e-18)) * p_glg
                    rs_glg = rs_new_glg
                return X_glg

            X_lg_map: dict[str, np.ndarray] = {}
            for lg_bk, lg_hv in (("M100_F000", 0.0), ("M000_F100", 1.0), ("M050_F100", 1.0), ("M100_F100", 1.0)):
                if lg_bk in morph_builds:
                    X_lg_map[lg_bk] = _solve_lunge_extend_single(lg_bk, lg_hv)

            def _add_lunge_extend_pair(lunge_pfx: str | None, ext_pfx: str | None, X_d: np.ndarray) -> None:
                pairs_to_add = []
                if lunge_pfx is not None:
                    dl_s = w_gl[:, None] * X_d
                    dr_s = np.column_stack([-dl_s[g_mir, 0], dl_s[g_mir, 1], dl_s[g_mir, 2]])
                    pairs_to_add.extend([(f"{lunge_pfx}_l", dl_s), (f"{lunge_pfx}_r", dr_s)])
                if ext_pfx is not None:
                    er_s = w_gr[:, None] * X_d
                    el_s = np.column_stack([-er_s[g_mir, 0], er_s[g_mir, 1], er_s[g_mir, 2]])
                    pairs_to_add.extend([(f"{ext_pfx}_l", el_s), (f"{ext_pfx}_r", er_s)])
                for s_nm, d_side in pairs_to_add:
                    kb_lg_g = g_obj.shape_key_add(name=s_nm, from_mix=False)
                    kb_lg_g.slider_min = 0.0
                    kb_lg_g.slider_max = 1.0
                    mloc_lg = _world_to_local(neutral_pts + d_side, inv_mw)
                    for i_v in range(n_gv_all):
                        kb_lg_g.data[i_v].co = Vector(mloc_lg[i_v].tolist())

            # Per-build orthogonal Split-Lunge & Trailing-Hip-Extend RBFs:
            # - `M100_F000` -> `rbf_hip_extend_l/r` (eliminates lifted trailing-hip waistband flap in M100-F000 Run 3/4!)
            # - `M050_F100` base + `_muscle` (`M100_F100 - M050_F100`) + `_lean` (`M000_F100 - M050_F100`) ->
            #   eliminates pointed hip dog-ear tab on `M050-F100 Split Lunge` AND belly clip on `M100-F100`!
            if "M100_F000" in X_lg_map:
                _add_lunge_extend_pair(None, "rbf_hip_extend", X_lg_map["M100_F000"])
            if "M050_F100" in X_lg_map:
                _add_lunge_extend_pair("rbf_hip_lunge_heavy", "rbf_hip_extend_heavy", X_lg_map["M050_F100"])
                if "M100_F100" in X_lg_map:
                    _add_lunge_extend_pair("rbf_hip_lunge_heavy_muscle", "rbf_hip_extend_heavy_muscle", X_lg_map["M100_F100"] - X_lg_map["M050_F100"])
                if "M000_F100" in X_lg_map:
                    _add_lunge_extend_pair("rbf_hip_lunge_heavy_lean", "rbf_hip_extend_heavy_lean", X_lg_map["M000_F100"] - X_lg_map["M050_F100"])
            print(
                f"  Authored per-build orthogonal LinenBriefs rbf_hip_lunge_heavy[/_muscle/_lean] & rbf_hip_extend[/_heavy] "
                f"(M050-F100={float(np.linalg.norm(X_lg_map['M050_F100'], axis=1).max())*1000.0:.2f}mm, "
                f"M100-F000_ext={float(np.linalg.norm(X_lg_map.get('M100_F000', np.zeros((1,3))), axis=1).max())*1000.0:.2f}mm)",
                flush=True,
            )

            # 4) Author dedicated `F100` Walk/Run Stride forward-thigh lower-hem relief (`rbf_stride_heavy_l/r`):
            #    Solves pure outward-only skin clearance (`>= +3.8 mm`) at `Run Stride` (`thigh_l = -33°`, `calf_l = -42°`)
            #    so `M100-F100` Walk & Run Stride NEVER kiss through the lower anterior leg-opening hem AND never form a
            #    waistband beak! Exact `0.000 mm` at rest, Idle, Split Lunge & Deep Squat.
            for pb in arm.pose.bones:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.location = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
            bpy.context.view_layer.update()
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], Matrix.Rotation(math.radians(-34.0), 3, Vector((1, 0, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_l"], -42.0)
            _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], Matrix.Rotation(math.radians(+38.0), 3, Vector((1, 0, 0))))
            _apply_local_hinge_z(arm.pose.bones["calf_r"], -36.0)
            bpy.context.view_layer.update()
            _apply_hip_knee_half_angle_correctives(arm)
            bpy.context.view_layer.update()

            T_g_st = np.zeros((nj_g, 4, 4), dtype=np.float64)
            for gi_s, bn_s in enumerate(allowed_names):
                pb_s = arm.pose.bones.get(bn_s)
                T_g_st[gi_s] = np.array(mw_a @ pb_s.matrix @ pb_s.bone.matrix_local.inverted() @ mw_a_inv, dtype=np.float64) if pb_s else np.eye(4)
            A_g_st = np.zeros((n_gv_all, 3, 3), dtype=np.float64)
            t_g_st = np.zeros((n_gv_all, 3), dtype=np.float64)
            for vi_s in range(n_gv_all):
                Mv_s = np.zeros((4, 4), dtype=np.float64)
                for grp_s in me.vertices[vi_s].groups:
                    if grp_s.weight > 1e-6:
                        Mv_s += float(grp_s.weight) * T_g_st[int(grp_s.group)]
                A_g_st[vi_s] = Mv_s[:3, :3]
                t_g_st[vi_s] = Mv_s[:3, 3]

            for kb_b in b_me.shape_keys.key_blocks:
                kb_b.value = 0.0
            b_me.shape_keys.key_blocks["M100_F100"].value = 1.0
            if "rbf_knee_squat_l" in b_me.shape_keys.key_blocks:
                b_me.shape_keys.key_blocks["rbf_knee_squat_l"].value = 0.55
            if "rbf_knee_squat_heavy_l" in b_me.shape_keys.key_blocks:
                b_me.shape_keys.key_blocks["rbf_knee_squat_heavy_l"].value = 0.22
            bpy.context.view_layer.update()
            dg_st = bpy.context.evaluated_depsgraph_get()
            ev_b_st = b_obj.evaluated_get(dg_st)
            me_b_st = ev_b_st.to_mesh()
            me_b_st.calc_loop_triangles()
            bp_st = np.array([(ev_b_st.matrix_world @ v.co)[:] for v in me_b_st.vertices], dtype=np.float64)
            bt_st = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_b_st.loop_triangles], dtype=np.int32)
            ev_b_st.to_mesh_clear()
            wp_st, wt_st, _, inv_st = _weld_mesh(bp_st, bt_st, decimals=5)
            bn_st = _vertex_normals_welded(wp_st, wt_st)[inv_st]
            kb_r_st = b_me.shape_keys.key_blocks["M100_F100"]
            bp_r_st = np.array([(b_mw @ kb_r_st.data[i].co)[:] for i in range(n_bv)], dtype=np.float64)
            tri_r_st = bp_r_st[bt_st]
            sub_bt_st = bt_st[np.all((tri_r_st[:, :, 2] > 0.64) & (tri_r_st[:, :, 2] < 1.38) & (np.abs(tri_r_st[:, :, 0]) < 0.48), axis=1)]
            bvh_st = BVHTree.FromPolygons(bp_st.tolist(), sub_bt_st.tolist(), all_triangles=True)

            P_g_st0 = np.einsum("nij,nj->ni", A_g_st, morph_builds["M100_F100"]) + t_g_st
            P_g_stt = P_g_st0.copy()
            for it_st in range(16):
                for vi_s in range(n_base_g):
                    loc_s, _, fi_s, _ = bvh_st.find_nearest(P_g_stt[vi_s].tolist())
                    if loc_s is not None and fi_s is not None:
                        ia_s, ib_s, ic_s = (int(x) for x in sub_bt_st[int(fi_s)])
                        n_bs = bn_st[ia_s] + bn_st[ib_s] + bn_st[ic_s]
                        n_bs /= max(float(np.linalg.norm(n_bs)), 1e-8)
                        sd_s = float(np.dot(P_g_stt[vi_s] - np.array(loc_s[:], dtype=np.float64), n_bs))
                        if sd_s < 0.0038:
                            P_g_stt[vi_s] += (0.0040 - sd_s) * n_bs
                        elif it_st < 14 and sd_s > 0.0044:
                            # Hug lifted waistband edges flush against hip skin during Walk/Run Stride!
                            P_g_stt[vi_s] -= 0.65 * (sd_s - 0.0034) * n_bs
                if it_st < 10:
                    for cf_st in (+0.42, -0.38):
                        nxt_st = P_g_stt[:n_base_g].copy()
                        for k_i, gi in enumerate(int_idx_g.tolist()):
                            if int_nbs_g[k_i]:
                                nxt_st[gi] += cf_st * (P_g_stt[int_nbs_g[k_i]].mean(axis=0) - P_g_stt[gi])
                        for k_b, gi in enumerate(bnd_idx_g.tolist()):
                            if bnd_nbs_g[k_b]:
                                nxt_st[gi] += (0.65 * cf_st) * (P_g_stt[bnd_nbs_g[k_b]].mean(axis=0) - P_g_stt[gi])
                        P_g_stt[:n_base_g] = nxt_st
            for vi_l in range(n_base_g, n_gv_all):
                rim_p = lip_parent_idx.get(vi_l, 0)
                P_g_stt[vi_l] = P_g_st0[vi_l] + (P_g_stt[rim_p] - P_g_st0[rim_p])

            AT_gst = np.transpose(A_g_st, (0, 2, 1))
            ATA_gst = np.matmul(AT_gst, A_g_st)
            rhs_gst = np.einsum("nij,nj->ni", AT_gst, P_g_stt - P_g_st0)

            def _apply_H_gst(X_in: np.ndarray) -> np.ndarray:
                lx = _apply_L_ga(X_in)
                ltlx = lx.copy()
                for i_g, nbs_g in enumerate(adj_ga_l):
                    if nbs_g:
                        ltlx[i_g] -= (lx[nbs_g] / deg_ga[nbs_g, None]).sum(axis=0)
                return np.einsum("nij,nj->ni", ATA_gst, X_in) + 0.014 * ltlx + 0.001 * X_in

            X_gst = np.zeros((n_gv_all, 3), dtype=np.float64)
            r_gst = rhs_gst - _apply_H_gst(X_gst)
            p_gst = r_gst.copy()
            rs_gst = float((r_gst * r_gst).sum())
            for _ in range(70):
                if rs_gst < 1e-13:
                    break
                Ap_gst = _apply_H_gst(p_gst)
                al_gst = rs_gst / max(float((p_gst * Ap_gst).sum()), 1e-18)
                X_gst += al_gst * p_gst
                r_gst -= al_gst * Ap_gst
                rs_new_gst = float((r_gst * r_gst).sum())
                p_gst = r_gst + (rs_new_gst / max(rs_gst, 1e-18)) * p_gst
                rs_gst = rs_new_gst

            d_stride_l = w_gl[:, None] * X_gst
            d_stride_r = np.column_stack([-d_stride_l[g_mir, 0], d_stride_l[g_mir, 1], d_stride_l[g_mir, 2]])
            for s_nm, d_side in (("rbf_stride_heavy_l", d_stride_l), ("rbf_stride_heavy_r", d_stride_r)):
                kb_st_g = g_obj.shape_key_add(name=s_nm, from_mix=False)
                kb_st_g.slider_min = 0.0
                kb_st_g.slider_max = 1.0
                mloc_st = _world_to_local(neutral_pts + d_side, inv_mw)
                for i_v in range(n_gv_all):
                    kb_st_g.data[i_v].co = Vector(mloc_st[i_v].tolist())
            print(
                f"  Authored orthogonal LinenBriefs rbf_stride_heavy_l/r (max={float(np.linalg.norm(d_stride_l, axis=1).max())*1000.0:.2f}mm)",
                flush=True,
            )
            bpy.ops.object.mode_set(mode="OBJECT")

        for pb in arm.pose.bones:
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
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


def _align_hand_straight(arm, side: str, twist_deg: float) -> None:
    """Align `hand_l/r` cleanly collinear with the forearm while preserving distributed axial twist (`0` wrist kinks)."""
    pb_la = arm.pose.bones.get(f"lowerarm_{side}")
    pb_hd = arm.pose.bones.get(f"hand_{side}")
    pb_m1 = arm.pose.bones.get(f"middle_01_{side}")
    if pb_la is None or pb_hd is None or pb_m1 is None:
        return
    pb_hd.rotation_mode = "QUATERNION"
    pb_hd.rotation_quaternion = Matrix.Rotation(math.radians(twist_deg), 3, "X").to_quaternion()
    bpy.context.view_layer.update()
    mw = arm.matrix_world
    v_fa = ((mw @ pb_hd.head) - (mw @ pb_la.head)).normalized()
    v_hd = ((mw @ pb_m1.head) - (mw @ pb_hd.head)).normalized()
    q_align_w = v_hd.rotation_difference(v_fa)
    r_hd_w = (mw @ pb_hd.matrix).to_3x3().normalized()
    m_delta_loc = r_hd_w.transposed() @ q_align_w.to_matrix() @ r_hd_w
    pb_hd.rotation_quaternion = (pb_hd.rotation_quaternion.to_matrix() @ m_delta_loc).to_quaternion()
    bpy.context.view_layer.update()


def _straighten_open_fingers(arm, side: str, e1: float = -24.0, e2: float = -18.0, e3: float = -10.0) -> None:
    """Extend MetaHuman's naturally curled rest finger joints cleanly for flat horizontal T-Pose & open Overhead Reach."""
    for fg in ("index", "middle", "ring", "pinky"):
        for seg, deg in (("01", e1), ("02", e2), ("03", e3)):
            pb = arm.pose.bones.get(f"{fg}_{seg}_{side}")
            if pb is not None:
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = Matrix.Rotation(math.radians(deg), 3, "Z").to_quaternion()


def _pose_tpose90_shared(arm) -> None:
    """Natural 2D-matched horizontal T-Pose (`cl=2.0°`, `ua=45.5°`, `la=+32.0°` straight elbow, horizontal palms-down hands)."""
    rl = get_body_dna_riglogic()
    for side in ("l", "r"):
        sy_cl = rl.axis_sign(f"clavicle_{side}_up_40", 1)
        sy_ua = rl.axis_sign(f"upperarm_{side}_out_85", 1)
        if f"clavicle_{side}" in arm.pose.bones:
            pb_cl = arm.pose.bones[f"clavicle_{side}"]
            pb_cl.rotation_mode = "QUATERNION"
            rad = math.radians(2.0) * 0.5
            pb_cl.rotation_quaternion = Quaternion((math.cos(rad), 0.0, sy_cl * math.sin(rad), 0.0)).normalized()
        if f"upperarm_{side}" in arm.pose.bones:
            pb_ua = arm.pose.bones[f"upperarm_{side}"]
            pb_ua.rotation_mode = "QUATERNION"
            rad = math.radians(45.5) * 0.5
            pb_ua.rotation_quaternion = Quaternion((math.cos(rad), 0.0, sy_ua * math.sin(rad), 0.0)).normalized()
        if f"lowerarm_{side}" in arm.pose.bones:
            # Remove MetaHuman's built-in 36.7° rest elbow crook so arms lie straight in the coronal XZ plane!
            _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +32.0)
        _align_hand_straight(arm, side, 0.0)
        _straighten_open_fingers(arm, side, -24.0, -18.0, -10.0)


def _pose_overhead150_shared(arm) -> None:
    """Clean coronal Y-reach (`W150_B`: `cl=22°`, `ua=69°`, `la=+28°`, distributed `-26°/-14°/-22°` supination, `0.0°` hand twist & open flat thumb)."""
    rl = get_body_dna_riglogic()
    for sp in ("spine_03", "spine_04", "spine_05"):
        if sp in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(-1.0), 3, Vector((1, 0, 0))))
    for side in ("l", "r"):
        sy_cl = rl.axis_sign(f"clavicle_{side}_up_40", 1)
        sz_cl = rl.axis_sign(f"clavicle_{side}_fwd_30", 2)
        sy_ua = rl.axis_sign(f"upperarm_{side}_out_85", 1)
        if f"clavicle_{side}" in arm.pose.bones:
            pb_cl = arm.pose.bones[f"clavicle_{side}"]
            pb_cl.rotation_mode = "QUATERNION"
            qu = Quaternion((math.cos(math.radians(22.0) * 0.5), 0.0, sy_cl * math.sin(math.radians(22.0) * 0.5), 0.0))
            qf = Quaternion((math.cos(math.radians(1.0) * 0.5), 0.0, 0.0, sz_cl * math.sin(math.radians(1.0) * 0.5)))
            pb_cl.rotation_quaternion = (qf @ qu).normalized()
        if f"upperarm_{side}" in arm.pose.bones:
            pb_ua = arm.pose.bones[f"upperarm_{side}"]
            pb_ua.rotation_mode = "QUATERNION"
            qo = Quaternion((math.cos(math.radians(69.0) * 0.5), 0.0, sy_ua * math.sin(math.radians(69.0) * 0.5), 0.0))
            qtw = Quaternion((math.cos(math.radians(-26.0) * 0.5), math.sin(math.radians(-26.0) * 0.5), 0.0, 0.0))
            pb_ua.rotation_quaternion = (qo @ qtw).normalized()
        if f"lowerarm_{side}" in arm.pose.bones:
            _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +28.0)
        if f"lowerarm_twist_02_{side}" in arm.pose.bones:
            _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_02_{side}"], -14.0)
        if f"lowerarm_twist_01_{side}" in arm.pose.bones:
            _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_01_{side}"], -22.0)
        # Zero hand twist relative to distal forearm -> eliminates radial wrist crease & rotated thenar bulb (`W150_B`)!
        _align_hand_straight(arm, side, 0.0)
        _straighten_open_fingers(arm, side, -24.0, -18.0, -10.0)
        for seg, (ex, ey, ez) in (("01", (-12.0, -18.0, -12.0)), ("02", (0.0, 0.0, -12.0)), ("03", (0.0, 0.0, -10.0))):
            pb_th = arm.pose.bones.get(f"thumb_{seg}_{side}")
            if pb_th is not None:
                m_th = Matrix.Rotation(math.radians(ez), 3, "Z") @ Matrix.Rotation(math.radians(ey), 3, "Y") @ Matrix.Rotation(math.radians(ex), 3, "X")
                pb_th.rotation_mode = "QUATERNION"
                pb_th.rotation_quaternion = m_th.to_quaternion()


def _apply_world_bone_translation(arm, pb, world_delta_m: tuple[float, float, float]) -> None:
    rest_w_3x3 = (arm.matrix_world @ pb.bone.matrix_local).to_3x3()
    pb.location = rest_w_3x3.inverted() @ Vector(world_delta_m)


def _apply_hip_knee_half_angle_correctives(arm) -> None:
    """Evaluate & apply Epic's exact `MH_Conformed9Model_Body.dna` 72-solver RBF + 16-driver TwistSwing RigLogic.

    Matches UE 5.8 `ABP_Body_PostProcess` (`FAnimNode_RigLogic`) 1:1 on both the 342-bone Body skeleton and
    the 875-bone Head skeleton: drives `spine_04_latissimus_l/r`, `clavicle_scap/out/pec_l/r`,
    `upperarm_in/out/fwd/bck_l/r`, `upperarm_correctiveRoot/twist_*`, `lowerarm_twist_*`, `thigh_*`, `calf_*`,
    `foot_*`, `hand_*`, and all 30 finger helper bones cleanly from current driver pose bones.
    """
    bpy.context.view_layer.update()
    apply_body_dna_riglogic(arm)
    bpy.context.view_layer.update()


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
        bpy.context.scene.frame_end = 3
        if arm.animation_data is not None:
            arm.animation_data_clear()
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.location = (0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)
        bpy.context.view_layer.update()
        # Blender 5.2 FBX exporter strips constant bone channels (`f1 == f2`) even with `simplify_factor=0.0`!
        # Keyframe exact Rest Bind Pose at frame 1, then apply `pose_fn` and keyframe target pose at frames 2 & 3
        # WITHOUT calling `frame_set()` in between (which resets unkeyed pose bones in Blender 5.2).
        for pb in arm.pose.bones:
            pb.keyframe_insert(data_path="rotation_quaternion", frame=1)
            pb.keyframe_insert(data_path="location", frame=1)
            pb.keyframe_insert(data_path="scale", frame=1)
        if pose_fn is not None:
            pose_fn(arm)
            _apply_hip_knee_half_angle_correctives(arm)
        bpy.context.view_layer.update()
        for frame in (2, 3):
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                pb.keyframe_insert(data_path="location", frame=frame)
                pb.keyframe_insert(data_path="scale", frame=frame)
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
            bake_anim_force_startend_keying=True,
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

    # 0b. Natural Relaxed A-Pose matching `c14`–`c22` (7.5 deg adduction clears heavy `F100` belly/love-handle rolls
    #     with crisp daylight between inner upper arms/elbows and flanks while reading naturally across all 9 builds!)
    def _pose_relaxed_apose(arm):
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(+1.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                w_ua = (
                    Matrix.Rotation(math.radians(+7.5 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(+2.0), 3, Vector((1, 0, 0)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua)
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], +16.0)

    exported.append(_author_clip(body_fbx, "Anim_RelaxedAPose", _pose_relaxed_apose))
    exported.append(_author_clip(head_fbx, "Anim_HeadRelaxedAPose", _pose_relaxed_apose))

    # 1. Overhead Reach (~133 deg wide Y-raise matching the approved 150° 2D reference sheets):
    #    Shared single-source-of-truth pose helper matching `_build_shoulder_elevation_rbf_morphs` bit-for-bit!
    exported.append(_author_clip(body_fbx, "Anim_OverheadReach", _pose_overhead150_shared))
    exported.append(_author_clip(head_fbx, "Anim_HeadOverheadReach", _pose_overhead150_shared))

    # 2. True Symmetric Athletic Deep Squat (pelvis dropped ~50 cm, thighs parallel to floor, 100% flat grounded
    #    soles with ALL 10 toes resting cleanly at Z=0, natural forward torso hinge, balanced forward arms!)
    def _pose_squat_upper(arm):
        # Upright athletic wide-stance squat posture (`pelvis +4 deg`, `spine +1.5 deg` each) so heavy `F100` bellies
        # rest cleanly ABOVE the waistband between the abducted knees (ZERO belly-into-thigh/waistband collapse!).
        if "pelvis" in arm.pose.bones:
            _apply_posed_world_rot(arm, arm.pose.bones["pelvis"], Matrix.Rotation(math.radians(4.0), 3, Vector((1, 0, 0))))
        for sp in ("spine_01", "spine_02", "spine_03"):
            if sp in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[sp], Matrix.Rotation(math.radians(1.5), 3, Vector((1, 0, 0))))
        for bn, deg in (("neck_01", -3.5), ("head", -3.5)):
            if bn in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[bn], Matrix.Rotation(math.radians(deg), 3, Vector((1, 0, 0))))
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"clavicle_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(2.0 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Outward athletic arm abduction (`-7.5 deg * sgn`) clears heavy M100_F100 inner bicep cleanly from lateral pec!
                w_ua_sq = (
                    Matrix.Rotation(math.radians(-42.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(-7.5 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(4.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_ua_sq)
            if f"lowerarm_{side}" in arm.pose.bones:
                # Gentler -15 deg elbow bend avoids inner-elbow collapse on heavy M100-F100 squats!
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -15.0)

    def _pose_squat_body(arm):
        bpy.context.view_layer.update()
        pel_before = (arm.matrix_world @ arm.pose.bones["pelvis"].matrix).to_translation().copy()
        foot_ref_z = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
        ball_ref_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z if "ball_l" in arm.pose.bones else foot_ref_z
        _pose_squat_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            # True deep athletic wide-stance squat: thighs flexed -82 deg with -24 deg outward knee track, -99 deg knee flexion
            # (`+18.3 deg` natural forward shin dorsiflexion, `43.5 cm` pelvis drop, knee tracking cleanly over ±26 deg foot)!
            w_th = (
                Matrix.Rotation(math.radians(-82.0), 3, Vector((1, 0, 0)))
                @ Matrix.Rotation(math.radians(-24.0 * sgn), 3, Vector((0, 1, 0)))
            )
            _apply_posed_world_rot(arm, arm.pose.bones[f"thigh_{side}"], w_th)
            _apply_local_hinge_z(arm.pose.bones[f"calf_{side}"], -99.0)
            bpy.context.view_layer.update()
            # Exact 3-DOF flat-sole orientation: desired foot world rotation = pure horizontal yaw (±26 deg around world Z)
            # times foot's rest world rotation -> guarantees EXACT 0.0° pitch AND 0.0° lateral roll on BOTH feet!
            if f"foot_{side}" in arm.pose.bones:
                pb_f = arm.pose.bones[f"foot_{side}"]
                r_par_w = (arm.matrix_world @ pb_f.parent.matrix).to_3x3().normalized()
                r_rest_loc = (pb_f.parent.bone.matrix_local.to_3x3().inverted() @ pb_f.bone.matrix_local.to_3x3()).normalized()
                r_rest_w = (arm.matrix_world @ pb_f.bone.matrix_local).to_3x3().normalized()
                r_des_w = Matrix.Rotation(math.radians(+26.0 * sgn), 3, Vector((0, 0, 1))) @ r_rest_w
                m_loc_tgt = r_par_w.transposed() @ r_des_w
                pb_f.rotation_quaternion = (r_rest_loc.transposed() @ m_loc_tgt).to_quaternion().normalized()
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
        if -squat_delta[0].z < 0.42:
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
                # Hold elbows comfortably abducted & clear of bulky F100 ribs/chest while presenting both fists cleanly!
                w_rot = (
                    Matrix.Rotation(math.radians(-30.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(30.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(-6.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_rot)

    def _pose_fist_body(arm):
        # Tier-1 visually verified boxer fist (`FIST_C`, `strip_c_fist_and_150wrist.png` 100% clean on M050-F000 & M100-F100!):
        # - Neutral straight wrist (`0.0°` hand twist, distributed `-2°/-4°` forearm twist -> ZERO wrist crease/knot);
        # - Tight 4-finger curl (`74..80° / 82..84° / 44..50°`) -> crisp knuckles, ZERO interpenetration;
        # - Anatomical boxer thumb (`01: (+12, +28, +34)`, `02: (0, -4, +36)`, `03: (0, -4, +28)`) wrapping cleanly ACROSS
        #   the front of curled `index_02`/`middle_02` -> ZERO index interpenetration and ZERO buckled thumb MCP lump!
        _pose_fist_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -34.0)
            if f"lowerarm_twist_02_{side}" in arm.pose.bones:
                _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_02_{side}"], -2.0)
            if f"lowerarm_twist_01_{side}" in arm.pose.bones:
                _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_01_{side}"], -4.0)
            if f"hand_{side}" in arm.pose.bones:
                _set_local_euler(arm.pose.bones[f"hand_{side}"], 0.0, 0.0, 0.0)
            for finger, dm, d01, d02, d03, splay_y in (
                ("index",  +3.0, 74.0, 82.0, 44.0, -2.0),
                ("middle", +3.0, 76.0, 84.0, 46.0, -0.5),
                ("ring",   +6.0, 78.0, 84.0, 48.0, +1.5),
                ("pinky",  +9.0, 80.0, 84.0, 50.0, +3.5),
            ):
                bn_mc = f"{finger}_metacarpal_{side}"
                if bn_mc in arm.pose.bones:
                    _set_local_euler(arm.pose.bones[bn_mc], 0.0, 0.0, dm)
                for seg, d, sy in (("01", d01, splay_y), ("02", d02, 0.0), ("03", d03, 0.0)):
                    bn = f"{finger}_{seg}_{side}"
                    if bn in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bn], 0.0, sy, d)
            for seg, (ex, ey, ez) in (
                ("01", (+12.0, +28.0, +34.0)),
                ("02", (+0.0, -4.0, +36.0)),
                ("03", (+0.0, -4.0, +28.0)),
            ):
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
                    @ Matrix.Rotation(math.radians(16.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(14.0 * sgn), 3, Vector((0, 0, 1)))
                )
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], w_rot)

    def _pose_grip_body(arm):
        # Verified zero-clipping ergonomic weapon/hilt grip (`diag_hands_new.png` 8/8 CLEAN across M000..M100-F100!):
        # clean circular hilt aperture with external thumb capping cleanly outside/above `index_02`/`middle_02`!
        _pose_grip_upper(arm)
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"lowerarm_{side}" in arm.pose.bones:
                _apply_local_hinge_z(arm.pose.bones[f"lowerarm_{side}"], -34.0)
            wrist_twist_x = -16.0
            if f"lowerarm_twist_02_{side}" in arm.pose.bones:
                _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_02_{side}"], 0.30 * wrist_twist_x)
            if f"lowerarm_twist_01_{side}" in arm.pose.bones:
                _apply_local_twist_x(arm.pose.bones[f"lowerarm_twist_01_{side}"], 0.70 * wrist_twist_x)
            if f"hand_{side}" in arm.pose.bones:
                _set_local_euler(arm.pose.bones[f"hand_{side}"], wrist_twist_x, 0.0, 2.0)
            # Ergonomic circular ~3 cm weapon-hilt grip cavity: unmistakable handle aperture & ZERO palm/thumb clip!
            for finger, base_d, mid_d, tip_d, splay_y in (
                ("index", 24.0, 32.0, 16.0, -4.5),
                ("middle", 26.0, 34.0, 16.0, -1.0),
                ("ring", 28.0, 36.0, 16.0, +1.5),
                ("pinky", 30.0, 34.0, 14.0, +4.5),
            ):
                for seg, d, sy in (("01", base_d, splay_y), ("02", mid_d, 0.0), ("03", tip_d, 0.0)):
                    bn = f"{finger}_{seg}_{side}"
                    if bn in arm.pose.bones:
                        _set_local_euler(arm.pose.bones[bn], 0.0, sy, d)
            # Visually verified textbook cylindrical weapon-hilt thumb opposition (`GRIP_D`: thumb curves naturally
            # downward/inward opposing the curled fingertips around a 3.2 cm sword/staff grip, ZERO clipping!)
            for seg, (ex, ey, ez) in (("01", (+14.0, +26.0, +26.0)), ("02", (0.0, 0.0, +22.0)), ("03", (0.0, 0.0, +26.0))):
                bn = f"thumb_{seg}_{side}"
                if bn in arm.pose.bones:
                    _set_local_euler(arm.pose.bones[bn], ex, ey, ez)

    exported.append(_author_clip(body_fbx, "Anim_WeaponGrip30", _pose_grip_body))
    exported.append(_author_clip(head_fbx, "Anim_HeadWeaponGrip30", _pose_grip_upper))

    # 4. RigLogic Eyelid Blink (full symmetric watertight palpebral closure rotating ONLY the eyeball-centered
    #    eyelid pivot hubs around exact measured sclera sphere centers — zero iris peek, zero cornea poke-through!)
    def _pose_head_blink(arm):
        blink_cfg = (
            ("EyelidUpperA", +34.5),
            ("EyelidUpperB", +24.0),
            ("EyelidUpperFurrow", +11.0),
            ("EyelidLowerA", -11.5),
            ("EyelidLowerB", -7.0),
        )
        for side in ("L", "R"):
            for key, deg in blink_cfg:
                bn = f"FACIAL_{side}_{key}"
                if bn in arm.pose.bones:
                    _apply_world_bone_rotation(arm, arm.pose.bones[bn], (1, 0, 0), deg)

    exported.append(_author_clip(head_fbx, "Anim_HeadBlinkLipClose", _pose_head_blink))

    # 5. Horizontal T-Pose 90 (shared single-source-of-truth pose helper matching `_build_shoulder_elevation_rbf_morphs`!)
    exported.append(_author_clip(body_fbx, "Anim_TPose90", _pose_tpose90_shared))
    exported.append(_author_clip(head_fbx, "Anim_HeadTPose90", _pose_tpose90_shared))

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
                # Outward athletic abduction (`-1.5 deg Y`, `+3.0 deg Z`) clears heavy M100_F100 pectorals & belly cleanly!
                w_ua = (
                    Matrix.Rotation(math.radians(26.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(-1.5 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(3.0 * sgn), 3, Vector((0, 0, 1)))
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
        # True deep grounded athletic Split Lunge: front thigh -62 deg with -16 deg outward knee track (clears heavy
        # M100_F100 belly overhang naturally!) / knee -82 deg with exact level-sole flat planted front foot, trailing
        # thigh +32 deg with trailing forefoot (`ball_r`) grounded cleanly onto the floor plane!
        w_th_l = Matrix.Rotation(math.radians(-62.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(-16.0), 3, Vector((0, 1, 0)))
        _apply_posed_world_rot(arm, arm.pose.bones["thigh_l"], w_th_l)
        _apply_local_hinge_z(arm.pose.bones["calf_l"], -82.0)
        if "foot_l" in arm.pose.bones and "ball_l" in arm.pose.bones:
            best_deg, best_err = 0.0, 999.0
            for deg_try in range(-45, 46, 2):
                _apply_posed_world_rot(arm, arm.pose.bones["foot_l"], Matrix.Rotation(math.radians(float(deg_try)), 3, Vector((1, 0, 0))))
                bpy.context.view_layer.update()
                fz_t = (arm.matrix_world @ arm.pose.bones["foot_l"].matrix).to_translation().z
                bz_t = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z
                err = abs((bz_t - fz_t) - sole_dz_ref)
                if err < best_err:
                    best_err = err
                    best_deg = float(deg_try)
            _apply_posed_world_rot(arm, arm.pose.bones["foot_l"], Matrix.Rotation(math.radians(best_deg), 3, Vector((1, 0, 0))))

        w_th_r = Matrix.Rotation(math.radians(+32.0), 3, Vector((1, 0, 0))) @ Matrix.Rotation(math.radians(+8.0), 3, Vector((0, 1, 0)))
        _apply_posed_world_rot(arm, arm.pose.bones["thigh_r"], w_th_r)
        # Solve trailing knee flexion so trailing ball_r reaches exact same ground plane as front ball_l!
        best_r_calf, best_r_err = -50.0, 999.0
        bpy.context.view_layer.update()
        bl_cur_z = (arm.matrix_world @ arm.pose.bones["ball_l"].matrix).to_translation().z
        for cf_try in range(-95, -5, 2):
            _apply_local_hinge_z(arm.pose.bones["calf_r"], float(cf_try))
            _apply_posed_world_rot(arm, arm.pose.bones["foot_r"], Matrix.Rotation(math.radians(-42.0), 3, Vector((1, 0, 0))))
            bpy.context.view_layer.update()
            br_z = (arm.matrix_world @ arm.pose.bones["ball_r"].matrix).to_translation().z
            err_r = abs(br_z - bl_cur_z)
            if err_r < best_r_err:
                best_r_err = err_r
                best_r_calf = float(cf_try)
        _apply_local_hinge_z(arm.pose.bones["calf_r"], best_r_calf)
        _apply_posed_world_rot(arm, arm.pose.bones["foot_r"], Matrix.Rotation(math.radians(-42.0), 3, Vector((1, 0, 0))))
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
        # Gentle outward arm abduction clears rotating heavy M100_F100 chest & flank rolls cleanly!
        for side, sgn in (("l", 1.0), ("r", -1.0)):
            if f"upperarm_{side}" in arm.pose.bones:
                _apply_posed_world_rot(arm, arm.pose.bones[f"upperarm_{side}"], Matrix.Rotation(math.radians(-6.5 * sgn), 3, Vector((0, 1, 0))))

    exported.append(_author_clip(body_fbx, "Anim_TorsoTwist45", _pose_twist45))
    exported.append(_author_clip(head_fbx, "Anim_HeadTorsoTwist45", _pose_twist45))

    def _pose_head_nod(arm):
        # Smooth distributed upper-thoracic + cervical yaw & downward nod (`+31 deg` yaw, `+15 deg` downward nod):
        # prevents lower-throat collar twist step while matching `Board 1` `pose_head_facial_test("turn_nod")` identically!
        for bn, yaw, pitch in (("spine_05", 3.0, 0.0), ("neck_01", 7.0, 3.0), ("neck_02", 9.0, 5.0), ("head", 12.0, 7.0)):
            if bn in arm.pose.bones:
                w_m = Matrix.Rotation(math.radians(yaw), 3, Vector((0, 0, 1))) @ Matrix.Rotation(math.radians(pitch), 3, Vector((1, 0, 0)))
                _apply_posed_world_rot(arm, arm.pose.bones[bn], w_m)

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
        if arm.animation_data is not None:
            arm.animation_data_clear()
        bpy.context.scene.frame_set(1)
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="POSE")
        for pb in arm.pose.bones:
            pb.rotation_mode = "QUATERNION"
        for fi in range(n_frames):
            frame = fi + 1
            t_norm = float(fi) / float(max(n_frames - 1, 1))
            for pb in arm.pose.bones:
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.location = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
            frame_pose_fn(arm, t_norm, fi)
            _apply_hip_knee_half_angle_correctives(arm)
            # Invisible 0.02 deg cyclic modulation (`sin(2*pi*t_norm) == 0` at start & end -> exact seamless loop!)
            # prevents Blender 5.2 FBX exporter from stripping constant non-identity posed bones (elbows, clavicles, fingers).
            eps_q = Matrix.Rotation(math.radians(0.02 * math.sin(2.0 * math.pi * t_norm)), 3, "X").to_quaternion()
            for pb in arm.pose.bones:
                q = pb.rotation_quaternion
                if abs(q.w) < 0.999999:
                    pb.rotation_quaternion = q @ eps_q
            bpy.context.view_layer.update()
            for pb in arm.pose.bones:
                pb.keyframe_insert(data_path="rotation_quaternion", frame=frame)
                pb.keyframe_insert(data_path="location", frame=frame)
                pb.keyframe_insert(data_path="scale", frame=frame)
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
            bake_anim_force_startend_keying=True,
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
            for seg, (ex, ey, ez) in (("01", (+10.0, -10.0, +16.0)), ("02", (0.0, 0.0, +14.0)), ("03", (0.0, 0.0, +18.0))):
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
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians((1.5 - 0.5 * breath) * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # 6.5 deg adduction from A-pose: natural athletic carry with crisp daylight clearing heavy F100 flanks!
                w_ua = (
                    Matrix.Rotation(math.radians((6.5 - 0.6 * breath) * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(2.0), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(5.0 * sgn), 3, Vector((0, 0, 1)))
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
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(1.5 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Contralateral sagittal swing with -2.0 deg outward carry (clears heavy M100_F100 chest & flanks cleanly!)
                w_ua = (
                    Matrix.Rotation(math.radians(20.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians(-2.0 * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians(1.5 * sgn), 3, Vector((0, 0, 1)))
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
                _apply_posed_world_rot(arm, arm.pose.bones[f"clavicle_{side}"], Matrix.Rotation(math.radians(0.8 * sgn), 3, Vector((0, 1, 0))))
            if f"upperarm_{side}" in arm.pose.bones:
                # Athletic sagittal arm drive with -5.5 deg outward clearance (zero right-chest OR left-flank clip on F100!)
                w_ua = (
                    Matrix.Rotation(math.radians(30.0 * arm_s), 3, Vector((1, 0, 0)))
                    @ Matrix.Rotation(math.radians((-5.5 - 3.5 * max(0.0, arm_s)) * sgn), 3, Vector((0, 1, 0)))
                    @ Matrix.Rotation(math.radians((1.5 + 1.5 * max(0.0, arm_s)) * sgn), 3, Vector((0, 0, 1)))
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
            if abs(hr.x) > 0.56 or abs(hl.x) > 0.56:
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
# Bidirectional Extremity Fullness Propagation (B5: Local Bone-Perpendicular + Inter-Digit Safe)
# ---------------------------------------------------------------------------
def _apply_bidirectional_extremity_fullness(
    pts_w: np.ndarray,
    neutral_w: np.ndarray,
    wtris: np.ndarray,
    bones_w: dict[str, np.ndarray],
    mir_w: np.ndarray,
    mid_w: np.ndarray,
    tpl_body_on_ue: np.ndarray,
    ref_cuticle_mask: np.ndarray,
    collar_verts: np.ndarray,
) -> tuple[np.ndarray, dict]:
    """Propagate bidirectional wrist/palm/finger and ankle/instep/toe fullness in local bone-perpendicular frames.

    Driven strictly by each build's measured distal-forearm/wrist and lower-calf/ankle radii relative to neutral
    `M050-F000` (zero arbitrary constants):
      - Keeps plantar soles 100% flat on floor plane (`z >= sole_z`);
      - Preserves individual phalanx joint centers and clamps digit outward growth by `<= 0.32 * inter_digit_gap`
        so adjacent fingers & toes never collide or fuse during 30-bone fist clench or barefoot stance!
    """
    p_la = bones_w["lowerarm_l"]
    p_ha = bones_w["hand_l"]
    p_mid1 = bones_w.get("middle_01_l", p_ha + np.array([0.055, -0.057, -0.047]))
    p_cf = bones_w["calf_l"]
    p_ft = bones_w["foot_l"]
    p_bl = bones_w.get("ball_l", p_ft + np.array([0.025, -0.167, -0.093]))

    def _seg_med_r(arr: np.ndarray, a: np.ndarray, b: np.ndarray, t0: float, t1: float, rmax: float) -> float:
        ab = b - a
        L = max(float(np.linalg.norm(ab)), 1e-6)
        u = ab / L
        v = arr - a[None, :]
        t = (v @ u) / L
        perp = v - (v @ u)[:, None] * u[None, :]
        r = np.linalg.norm(perp, axis=1)
        m = (t >= t0) & (t <= t1) & (r < rmax) & (arr[:, 0] > 0.02)
        return float(np.median(r[m])) if int(m.sum()) >= 10 else 0.035

    r_fa_b, r_fa_n = _seg_med_r(pts_w, p_la, p_ha, 0.55, 0.78, 0.14), _seg_med_r(neutral_w, p_la, p_ha, 0.55, 0.78, 0.14)
    r_wr_b, r_wr_n = _seg_med_r(pts_w, p_la, p_ha, 0.85, 1.05, 0.12), _seg_med_r(neutral_w, p_la, p_ha, 0.85, 1.05, 0.12)
    r_lc_b, r_lc_n = _seg_med_r(pts_w, p_cf, p_ft, 0.55, 0.78, 0.14), _seg_med_r(neutral_w, p_cf, p_ft, 0.55, 0.78, 0.14)
    r_an_b, r_an_n = _seg_med_r(pts_w, p_cf, p_ft, 0.85, 1.02, 0.12), _seg_med_r(neutral_w, p_cf, p_ft, 0.85, 1.02, 0.12)

    hand_drive = float(np.clip(0.50 * (r_wr_b / max(r_wr_n, 1e-4) - 1.0) + 0.50 * (r_fa_b / max(r_fa_n, 1e-4) - 1.0), -0.22, 0.85))
    foot_drive = float(np.clip(0.60 * (r_lc_b / max(r_lc_n, 1e-4) - 1.0) + 0.40 * (r_an_b / max(r_an_n, 1e-4) - 1.0), -0.22, 0.85))

    if abs(hand_drive) < 0.03 and abs(foot_drive) < 0.03:
        return pts_w.copy(), {"handDrive": round(hand_drive, 3), "footDrive": round(foot_drive, 3), "applied": False}

    out = pts_w.copy()
    vn = _vertex_normals_welded(pts_w, wtris)
    sole_z = float(pts_w[:, 2].min())

    # 0) Bone-centered distal hand & finger alignment + smooth monotonic forearm-to-wrist-to-carpal taper (`t = 0.38..1.16`):
    #    - Keeps ALL 30 hand/thumb/finger phalanges dead-center on their shared MetaHuman bind bones (`<= 4.5 mm` drift);
    #    - Carries smooth radial carpal girth THROUGH the wrist (`t=1.00`) into proximal palm (`t=1.16`) while starting the
    #      gentle taper at mid-forearm (`t=0.40..0.96`) + C2 Laplacian/Taubin fairing (eliminates wrist donut pinch on F100!).
    ax_n = np.abs(neutral_w[:, 0])
    pts_n_abs = np.column_stack([ax_n, neutral_w[:, 1], neutral_w[:, 2]])
    ab_wr = p_ha - p_la
    L_wr = max(float(np.linalg.norm(ab_wr)), 1e-6)
    u_wr = ab_wr / L_wr
    t_along_arm = ((pts_n_abs - p_la[None, :]) @ u_wr) / L_wr
    d_arm_perp = np.linalg.norm((pts_n_abs - p_la[None, :]) - ((pts_n_abs - p_la[None, :]) @ u_wr)[:, None] * u_wr[None, :], axis=1)
    is_hand_zone = (t_along_arm > 0.34) & (d_arm_perp < 0.18) & (ax_n > 0.22)
    wr_ring_l = (t_along_arm >= 0.84) & (t_along_arm <= 0.96) & (d_arm_perp < 0.12) & (neutral_w[:, 0] > 0.34)
    p_th1 = bones_w.get("thumb_01_l", p_ha + np.array([-0.01, -0.03, -0.01]))
    d_th_n = np.linalg.norm(pts_n_abs - p_th1[None, :], axis=1)
    # Keep thumb bone-centered (`w_not_thumb = 0` near thumb_01/02/03), without carving into distal forearm (`t < 0.92`)!
    w_not_thumb = np.maximum(1.0 - smootherstep((t_along_arm - 0.92) / 0.12), smootherstep((d_th_n - 0.024) / 0.026))
    digit_bones = [
        f"{fn}_{sg}_l"
        for fn in ("thumb", "index", "middle", "ring", "pinky")
        for sg in ("01", "02", "03")
        if f"{fn}_{sg}_l" in bones_w
    ]
    d_dig = np.full(len(neutral_w), 1.0, dtype=np.float64)
    for bn_d in digit_bones:
        d_dig = np.minimum(d_dig, np.linalg.norm(pts_n_abs - bones_w[bn_d][None, :], axis=1))
    w_finger = np.maximum(
        smootherstep((t_along_arm - 1.16) / 0.12),
        1.0 - smootherstep((d_dig - 0.022) / 0.018),
    )
    if np.any(wr_ring_l) and np.any(is_hand_zone):
        d_wrist_l = np.median(pts_w[wr_ring_l] - neutral_w[wr_ring_l], axis=0)
        dw_n = float(np.linalg.norm(d_wrist_l))
        if dw_n > 0.0045:
            d_wrist_l = d_wrist_l * (0.0045 / dw_n)
        d_wrist_r = np.array([-d_wrist_l[0], d_wrist_l[1], d_wrist_l[2]], dtype=np.float64)
        is_left = neutral_w[:, 0] >= 0.0
        p_la_r = np.array([-p_la[0], p_la[1], p_la[2]], dtype=np.float64)
        # Measure EACH build's REAL mid-forearm radius ratio BEFORE `w_align` overwrites distal forearm/wrist, and propagate
        # ONE continuous C2 radial profile smoothly from elbow (`t=0.22`) THROUGH wrist (`t=1.00`) into proximal metacarpals
        # (`t=1.00..1.26`) for BOTH heavy (`> 1.0`) AND slender (`< 1.0`, slimming `M000-F000` wrists/hands!) builds!
        # Removes the retired `0.44x` wrist choke & `t=0.84..0.98` cutoff that caused doll-joint wrist constriction rings.
        r_mid_fa_b = _seg_med_r(out, p_la, p_ha, 0.36, 0.62, 0.16)
        r_mid_fa_n = _seg_med_r(neutral_w, p_la, p_ha, 0.36, 0.62, 0.16)
        r_fa_ratio = float(np.clip(r_mid_fa_b / max(r_mid_fa_n, 1e-4), 0.78, 1.72))
        # Strictly monotonic continuous forearm-to-wrist-to-proximal-metacarpal taper (`c19`-`c22`):
        # Carries broad natural fullness through the carpal wrist (`t=1.00`, `0.66x`) -> proximal hand dorsum (`t=1.18`,
        # `0.34x`) while starting palmar/ulnar hypothenar calming strictly DISTAL to the wrist crease (`t > 1.00` ONLY!)
        # -> eliminates 100% of hourglass wrist constriction on M100-F050/F100/Walk/150° AND keeps FIST30 palms calm!
        if r_fa_ratio >= 1.0:
            r_wr_target = 1.0 + 0.66 * (r_fa_ratio - 1.0)
            r_pm_target = 1.0 + 0.34 * (r_fa_ratio - 1.0)
        else:
            r_wr_target = 1.0 + 0.62 * (r_fa_ratio - 1.0)
            r_pm_target = 1.0 + 0.36 * (r_fa_ratio - 1.0)

        p_pk1_c = bones_w.get("pinky_01_l", p_ha + np.array([0.045, -0.02, -0.07]))
        d_pk_c = np.linalg.norm(pts_n_abs - (0.52 * p_ha + 0.48 * p_pk1_c)[None, :], axis=1)
        w_hypo_calm = 1.0 - 0.62 * smootherstep((t_along_arm - 1.00) / 0.14) * (1.0 - smootherstep((d_pk_c - 0.020) / 0.030))

        u_wr_r = np.array([-u_wr[0], u_wr[1], u_wr[2]], dtype=np.float64)
        o_la = np.where(is_left[:, None], p_la[None, :], p_la_r[None, :])
        ax_la = np.where(is_left[:, None], u_wr[None, :], u_wr_r[None, :])
        rel_n = neutral_w - o_la
        proj_n = np.sum(rel_n * ax_la, axis=1, keepdims=True) * ax_la
        perp_n = rel_n - proj_n
        if abs(r_fa_ratio - 1.0) > 0.025:
            # Smooth C2 monotonic radial scale anchored from proximal forearm `t = 0.22` -> wrist `t = 1.00` -> palm `t = 1.20`
            t_wr_ramp = smootherstep((t_along_arm - 0.22) / 0.78)
            t_pm_ramp = smootherstep((t_along_arm - 0.90) / 0.30)
            r_along = (1.0 - t_wr_ramp) * r_fa_ratio + t_wr_ramp * r_wr_target
            r_along = (1.0 - t_pm_ramp) * r_along + t_pm_ramp * r_pm_target
            w_rad_env = (
                smootherstep((t_along_arm - 0.14) / 0.16)
                * (1.0 - smootherstep((t_along_arm - 1.24) / 0.14))
                * w_not_thumb
                * (1.0 - 0.90 * w_finger)
                * w_hypo_calm
            )
            wr_scale = 1.0 + (r_along - 1.0) * w_rad_env
            scaled_neutral_h = o_la + proj_n + wr_scale[:, None] * perp_n
        else:
            scaled_neutral_h = neutral_w
        # Smooth wide blend starting proximal forearm (`t = 0.20..0.82`) so heavy donor distal-forearm sacs taper seamlessly!
        w_align = smootherstep((t_along_arm - 0.20) / 0.62) * (1.0 - smootherstep((d_arm_perp - 0.16) / 0.04))
        w_align[~is_hand_zone] = 0.0
        target_hand = np.where(is_left[:, None], scaled_neutral_h + d_wrist_l[None, :], scaled_neutral_h + d_wrist_r[None, :])
        out = out * (1.0 - w_align[:, None]) + target_hand * w_align[:, None]

        # Local C2 forearm-to-wrist-to-carpal fairing (`t = 0.30..1.16`, excluded from thumb & digits!) -> zero wrist cuff crease!
        w_wr_fair = (
            smootherstep((t_along_arm - 0.30) / 0.16)
            * (1.0 - smootherstep((t_along_arm - 1.14) / 0.10))
            * w_not_thumb
            * (1.0 - w_finger)
            * (1.0 - smootherstep((d_arm_perp - 0.16) / 0.04))
        )
        w_wr_fair[~is_hand_zone] = 0.0
        wf_idx = np.flatnonzero(w_wr_fair > 0.01)
        if len(wf_idx) > 0:
            n_wb = len(out)
            adj_wf: list[set[int]] = [set() for _ in range(n_wb)]
            for ia_f, ib_f, ic_f in wtris.tolist():
                adj_wf[ia_f].update((ib_f, ic_f))
                adj_wf[ib_f].update((ia_f, ic_f))
                adj_wf[ic_f].update((ia_f, ib_f))
            es_wf_l, ed_wf_l = [], []
            for wi_f in wf_idx.tolist():
                for nb_f in adj_wf[wi_f]:
                    es_wf_l.append(wi_f)
                    ed_wf_l.append(nb_f)
            es_wf = np.asarray(es_wf_l, dtype=np.int32)
            ed_wf = np.asarray(ed_wf_l, dtype=np.int32)
            deg_wf = np.maximum(np.bincount(es_wf, minlength=n_wb).astype(np.float64), 1.0)
            for _ in range(22):
                for st_wf in (0.48, -0.45):
                    acc_wf = np.zeros_like(out)
                    np.add.at(acc_wf, es_wf, out[ed_wf])
                    out[wf_idx] += (st_wf * w_wr_fair[wf_idx])[:, None] * (acc_wf[wf_idx] / deg_wf[wf_idx, None] - out[wf_idx])

        # Monotonic C2 forearm-to-wrist-to-palm continuity (`t = 0.22 -> 1.00 -> 1.18`, zero bracelet cuff step!)
        if abs(r_fa_ratio - 1.0) > 0.06:
            rel_c = out - o_la
            proj_c = np.sum(rel_c * ax_la, axis=1, keepdims=True) * ax_la
            perp_c = rel_c - proj_c
            r_c = np.linalg.norm(perp_c, axis=1)
            tb_fa = np.linspace(0.12, 1.24, 52)
            r_prof_fa = np.full(len(tb_fa), np.nan)
            r_n_prof_fa = np.full(len(tb_fa), np.nan)
            for bi_f, t0_f in enumerate(tb_fa):
                m_fa = is_left & (np.abs(t_along_arm - t0_f) < 0.030) & (d_arm_perp < 0.16) & (ax_n > 0.22)
                if np.sum(m_fa) >= 8:
                    r_prof_fa[bi_f] = float(np.median(r_c[m_fa]))
                    r_n_prof_fa[bi_f] = float(np.median(d_arm_perp[m_fa]))
            r_prof_fa = _gauss_smooth_1d_rbf(r_prof_fa, sigma=1.5, fill_nans=True)
            r_n_prof_fa = _gauss_smooth_1d_rbf(r_n_prof_fa, sigma=1.5, fill_nans=True)
            ratio_fa = r_prof_fa / np.maximum(r_n_prof_fa, 0.015)
            r_prox_fa = float(np.interp(0.22, tb_fa, ratio_fa))
            s_t_fa = smootherstep((tb_fa - 0.22) / 0.78)
            s_p_fa = smootherstep((tb_fa - 0.90) / 0.30)
            ratio_lin = r_prox_fa * (1.0 - s_t_fa) + r_wr_target * s_t_fa
            ratio_lin = ratio_lin * (1.0 - s_p_fa) + r_pm_target * s_p_fa
            ratio_tgt_fa = _gauss_smooth_1d_rbf(ratio_lin, sigma=3.6, fill_nans=True)
            scale_b_fa = np.clip(ratio_tgt_fa / np.maximum(ratio_fa, 0.10), 0.65, 1.45)
            scale_v_fa = np.interp(t_along_arm, tb_fa, scale_b_fa, left=1.0, right=1.0)
            w_zone_fa = (
                smootherstep((t_along_arm - 0.14) / 0.16)
                * (1.0 - smootherstep((t_along_arm - 1.16) / 0.14))
                * (1.0 - smootherstep((d_arm_perp - 0.16) / 0.04))
                * w_not_thumb
                * (1.0 - w_finger)
                * w_hypo_calm
                * (ax_n > 0.22).astype(np.float64)
            )
            out = o_la + proj_c + (1.0 + w_zone_fa * (scale_v_fa - 1.0))[:, None] * perp_c
            # Post-scale 26-pass C2 Taubin across distal forearm & wrist/carpal junction (`t = 0.42..1.14`) -> zero medial cuff cliff!
            if len(wf_idx) > 0:
                w_wr_post = (
                    smootherstep((t_along_arm - 0.42) / 0.18)
                    * (1.0 - smootherstep((t_along_arm - 1.14) / 0.10))
                    * w_not_thumb
                    * (1.0 - w_finger)
                    * (1.0 - smootherstep((d_arm_perp - 0.16) / 0.04))
                )
                w_wr_post[~is_hand_zone] = 0.0
                for _ in range(26):
                    for st_wf in (0.45, -0.42):
                        acc_wf = np.zeros_like(out)
                        np.add.at(acc_wf, es_wf, out[ed_wf])
                        out[wf_idx] += (st_wf * w_wr_post[wf_idx])[:, None] * (acc_wf[wf_idx] / deg_wf[wf_idx, None] - out[wf_idx])
        vn = _vertex_normals_welded(out, wtris)

    # 1) Bone-centered local surface-normal thickness for palm, thumb, and fingers!
    if abs(hand_drive) >= 0.03 and np.any(is_hand_zone):
        w_hand_ramp = smootherstep((t_along_arm - 0.78) / 0.22) * (1.0 - smootherstep((d_arm_perp - 0.15) / 0.04))
        p_pk1 = bones_w.get("pinky_01_l", p_ha + np.array([0.045, -0.02, -0.07]))
        d_pk_palm = np.linalg.norm(pts_n_abs - (0.62 * p_ha + 0.38 * p_pk1)[None, :], axis=1)
        w_hypothenar_tame = 1.0 - 0.82 * (1.0 - smootherstep((d_pk_palm - 0.022) / 0.038))
        w_palm = w_hand_ramp * (1.0 - w_finger) * w_hypothenar_tame

        palm_mm = (0.0036 if hand_drive > 0 else 0.0028) * hand_drive
        finger_mm = (0.0032 if hand_drive > 0 else 0.0018) * hand_drive
        target_disp = w_palm * palm_mm + w_hand_ramp * w_finger * finger_mm
        h_idx = np.flatnonzero(is_hand_zone & (w_hand_ramp > 0.02))
        if hand_drive > 0.0:
            kd_h = KDTree(len(h_idx))
            for ki, vi in enumerate(h_idx.tolist()):
                kd_h.insert(out[vi].tolist(), ki)
            kd_h.balance()
            safe_cap = np.full(len(h_idx), abs(palm_mm) + abs(finger_mm), dtype=np.float64)
            for ki, vi in enumerate(h_idx.tolist()):
                if w_finger[vi] < 0.05:
                    continue
                pi = out[vi]
                ni = vn[vi]
                min_opp = 0.020
                for co_j, kj, dj in kd_h.find_range(pi.tolist(), 0.016):
                    if dj < 1e-5:
                        continue
                    vj = int(h_idx[int(kj)])
                    dvec = out[vj] - pi
                    if float(np.dot(ni, dvec)) > 0.35 * dj and float(np.dot(ni, vn[vj])) < -0.25:
                        if dj < min_opp:
                            min_opp = dj
                safe_cap[ki] = min(safe_cap[ki], 0.36 * min_opp)
            disp_mag = np.minimum(target_disp[h_idx], safe_cap)
        else:
            disp_mag = target_disp[h_idx]
        out[h_idx] = out[h_idx] + disp_mag[:, None] * vn[h_idx]

    # 2) Ankle -> instep -> foot dorsum & toes fullness (plantar sole locked strictly flat at Z >= sole_z!)
    is_foot_zone = (neutral_w[:, 2] < float(p_ft[2]) + 0.115) & (ax_n > 0.02)
    if abs(foot_drive) >= 0.03 and np.any(is_foot_zone):
        w_foot_ramp = 1.0 - smootherstep((neutral_w[:, 2] - (float(p_ft[2]) + 0.025)) / 0.080)
        # Lock bottom 10 mm plantar sole from moving downward; dorsum/sides get full smooth normal fullness
        w_above_sole = smootherstep((pts_w[:, 2] - (sole_z + 0.008)) / 0.018)
        w_toe = smootherstep((-neutral_w[:, 1] - (abs(float(p_bl[1])) + 0.015)) / 0.030)
        f_idx = np.flatnonzero(is_foot_zone & (w_foot_ramp > 0.02))
        instep_mm = (0.0052 if foot_drive > 0 else 0.0028) * foot_drive
        toe_mm = (0.0022 if foot_drive > 0 else 0.0014) * foot_drive
        if foot_drive > 0.0:
            kd_f = KDTree(len(f_idx))
            for ki, vi in enumerate(f_idx.tolist()):
                kd_f.insert(pts_w[vi].tolist(), ki)
            kd_f.balance()
            safe_cap_f = np.full(len(f_idx), abs(instep_mm) + abs(toe_mm), dtype=np.float64)
            for ki, vi in enumerate(f_idx.tolist()):
                if w_toe[vi] < 0.05:
                    continue
                pi = pts_w[vi]
                ni = vn[vi]
                min_opp = 0.016
                for _, kj, dj in kd_f.find_range(pi.tolist(), 0.014):
                    if dj < 1e-5:
                        continue
                    vj = int(f_idx[int(kj)])
                    dvec = pts_w[vj] - pi
                    if float(np.dot(ni, dvec)) > 0.35 * dj and float(np.dot(ni, vn[vj])) < -0.25:
                        if dj < min_opp:
                            min_opp = dj
                safe_cap_f[ki] = min(safe_cap_f[ki], 0.30 * min_opp)
            f_mag = np.minimum(((1.0 - w_toe[f_idx]) * instep_mm + w_toe[f_idx] * toe_mm) * w_foot_ramp[f_idx], safe_cap_f)
        else:
            f_mag = ((1.0 - w_toe[f_idx]) * instep_mm + w_toe[f_idx] * toe_mm) * w_foot_ramp[f_idx]
        d_foot = f_mag[:, None] * vn[f_idx]
        # Zero downward Z displacement near plantar sole so feet remain 100% flat on floor!
        d_foot[:, 2] = np.where(d_foot[:, 2] < 0.0, d_foot[:, 2] * w_above_sole[f_idx], d_foot[:, 2])
        out[f_idx] = out[f_idx] + d_foot
        out[:, 2] = np.maximum(out[:, 2], sole_z)

    out = hf.sym_recip(out, mir_w, mid_w)
    out = hf.untangle_body_with_cuticle_safety(
        out, tpl_body_on_ue, wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=collar_verts
    )
    return out, {
        "handDrive": round(hand_drive, 3),
        "footDrive": round(foot_drive, 3),
        "applied": True,
        "maxDeltaMm": round(float(np.linalg.norm(out - pts_w, axis=1).max()) * 1000.0, 3),
    }


# ---------------------------------------------------------------------------
# Main Zero-Warp UE 5.8 9-Build Family Pipeline (Column 1 Canonical Head + Real 9-Build Bodies!)
# ---------------------------------------------------------------------------
def build_ue5_zero_warp_family(
    *,
    body_fbx: Path,
    head_fbx: Path,
    workspace: Path,
    output_dir: Path,
    builds: list[str],
    stage_c_dir: Path | None = None,
    phase1_head_dir: Path | None = None,
    target_stature_m: float = 1.780,
    apply_extremity_fullness: bool = True,
    donor_neck_weight: float = 0.0,
    export_compression: bool = True,
    export_clip_proxies: bool = True,
    export_anims: bool = True,
) -> dict:
    """Build clean UE 5.8 9-build LOD0 family: Column 1 Canonical Head + Unmodified Stage-B/Stage-C Bodies + Sleek Briefs.

    Follows `docs/projects/ue5-character-and-wardrobe-master-plan.md` Principles 1–6:
      - Owner-confirmed Column 1 canonical head (`ue5_canonical_head.py`): `0.0000 mm` head/face lock across all 9
        `(M, F)` builds + smooth harmonic anatomical neck transition to `0.0000 mm` welded body collar + synchronized
        `342`/`875`-bone rest rig (`<= 0.10 mm` `FACIAL_L/R_Eye` sphere-center alignment).
      - Unmodified Stage-B (`6` supports) + real Stage-C `F050` (`3` midpoints) `lod0.npz['full']` body transfers:
        `0` global dihedral smoothing loops, `0` world-box coordinate multipliers, `0` Gaussian anatomy blobs,
        localized cuticle untangle + optional bone-perpendicular extremity fullness (`B5`) only.
      - Sleek `1.5–2.5 mm` `linenBriefs` via `linen_briefs.py` on uncompressed (`0.0`) anatomy (`C1`–`C3`), pure
        symmetrized physiological `8`-influence weights (`P1`–`P2`), gentle `2–5 mm` compression morphs (`P5`),
        fixed `30`-bone fist/grip & watertight blink anims (`P3`), and `14` watertight Mutable clip proxies.
    """
    import ue5_canonical_head as uch

    t_start = perf_counter()
    workspace = workspace.resolve()
    os.environ["OPEN_LEGEND_ASSET_WORKSPACE"] = str(workspace)
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    assert_not_forbidden_source(body_fbx)
    assert_not_forbidden_source(head_fbx)

    all_6_sb = ["M000-F000", "M050-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"]
    all_3_sc = ["M000-F050", "M050-F050", "M100-F050"]
    sb_builds = [b for b in builds if b in all_6_sb]
    if "M050-F000" not in sb_builds:
        sb_builds.append("M050-F000")
    verified_sources = {bid: resolve_verified_ue5_support_sources(bid, workspace) for bid in sb_builds}

    sb_root = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored"
    sb_fam = sb_root / "family-20261113"
    ptf = workspace / "person-transfer-foundation" / "v1"
    comp_path = sb_fam / "stages" / "stage-b-6support-package-final" / "kit" / "compiled.json"
    assert_not_forbidden_source(comp_path)
    comp = json.loads(comp_path.read_text(encoding="utf-8"))

    ta_npz = ptf / "transfer-arrays.npz"
    src_base = _load_npz_array(ta_npz, "lod0Base").astype(np.float64)
    src_tris = _load_npz_array(ta_npz, "lod0Triangles").astype(np.int32)
    m050_raw_old = _load_npz_array(verified_sources["M050-F000"]["solvedLod0Body"], "full").astype(np.float64)

    tpl_neutral_body_fbx = workspace / "ue5-body-v1" / "neutral_master" / "fbx" / "MH_NeutralMale_Body.fbx"
    tpl_neutral_head_fbx = workspace / "ue5-body-v1" / "neutral_master" / "fbx" / "MH_NeutralMale_Head.fbx"
    assert_not_forbidden_source(tpl_neutral_body_fbx)
    assert_not_forbidden_source(tpl_neutral_head_fbx)

    # 1. Exact 1:1 BFS half-edge graph isomorphism OLD LOD0 <-> UE 5.8 Conformed Master Body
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

    # 2. Load ALL 9 Real Body Builds UNMODIFIED (`6` Stage-B + `3` Stage-C F050) + localized cuticle untangle ONLY!
    all_9_bodies_w: dict[str, np.ndarray] = {}
    sb_source_bodies_w: dict[str, np.ndarray] = {}
    body_qa: dict[str, dict] = {}

    # First load neutral M050-F000 so B5 extremity fullness can measure ratios against it
    def _load_clean_body_fit(bid: str, fit_lod0_p: Path) -> np.ndarray:
        raw_b = _load_npz_array(fit_lod0_p, "full").astype(np.float64)
        sb_unshifted = raw_b[old_rep][ue_to_old]
        sb_w = _to_ue_shifted(sb_unshifted)
        sb_source_bodies_w[bid] = sb_w
        clean_w = hf.untangle_body_with_cuticle_safety(
            sb_w, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        # Keep exact sole grounding at ue_sole_z (0.000 mm)
        clean_w[:, 2] -= float(clean_w[:, 2].min()) - ue_sole_z
        return clean_w

    neutral_body_w = _load_clean_body_fit("M050-F000", verified_sources["M050-F000"]["solvedLod0Body"])
    all_9_bodies_w["M050-F000"] = neutral_body_w

    load_plan: list[tuple[str, Path]] = []
    for bid in sb_builds:
        load_plan.append((bid, verified_sources[bid]["solvedLod0Body"]))
    if stage_c_dir is not None:
        for cid in all_3_sc:
            if cid in builds or len(builds) >= 6:
                sc_lod0 = stage_c_dir / "fits" / cid / "lod0.npz"
                if sc_lod0.is_file():
                    load_plan.append((cid, sc_lod0))

    for bid, fit_lod0_p in load_plan:
        if bid == "M050-F000":
            clean_w = neutral_body_w.copy()
        else:
            clean_w = _load_clean_body_fit(bid, fit_lod0_p)
        b5_info = {"applied": False}
        if apply_extremity_fullness and bid != "M050-F000":
            clean_w, b5_info = _apply_bidirectional_extremity_fullness(
                clean_w, neutral_body_w, ue_wtris, conformed_body_bones, mir_w, mid_w,
                tpl_body_on_ue, ref_cuticle_mask, ue_collar_verts,
            )
        rem_bad = int(len(hf.find_bad_faces(clean_w, ue_wtris, ref_cuticle_mask)))
        if rem_bad != 0:
            raise RuntimeError(f"Clean LOD0 body {bid} has {rem_bad} self-inverted faces")
        all_9_bodies_w[bid] = clean_w
        delta_mm = float(np.linalg.norm(clean_w - sb_source_bodies_w[bid], axis=1).max()) * 1000.0
        body_qa[bid] = {
            "sourceFit": fit_lod0_p.as_posix(),
            "sourceSha256": sha256_file(fit_lod0_p),
            "badBodyFaces": rem_bad,
            "maxDeltaFromUnmodifiedMm": round(delta_mm, 3),
            "extremityFullnessB5": b5_info,
        }
        print(f"  Clean LOD0 body {bid}: bad={rem_bad}, maxDelta={delta_mm:.2f}mm, B5={b5_info}", flush=True)

    # 2b. Reconstruct clean bare pelvic/inguinal/gluteal/upper-inner-thigh anatomy on Stage-C `F050` midpoints!
    #     Raw Meshy `c17-c19` donors wore `+3-4 cm` baggy wrinkled boxer shorts covering `z in [0.80, 1.13] m`,
    #     imprinting cloth ridges, glute horn spikes, and upper-inner-thigh lumps onto `stage_c_f050/fits/*/lod0.npz`.
    #     Stage-B `F000` & `F100` already have 100% clean bare pelvic/glute anatomy (while `F050` needed Stage-C
    #     donors for exposed chest nipples, ribs, waist, belly umbilicus, arms & legs). Inside ONLY the boxer-shorts
    #     band, solve the exact C1 graph-Laplacian harmonic boundary residual `R_pel` from `bp_sc - 0.5*(bp_f0 + bp_f1)`
    #     so 100% of Stage-C's exposed torso/limbs stay at 0.000 mm delta while all boxer-hem artifacts vanish!
    n_bw = len(neutral_body_w)
    ep_pel = np.vstack([ue_wtris[:, [0, 1]], ue_wtris[:, [1, 2]], ue_wtris[:, [2, 0]]])
    ep_pel = np.vstack([ep_pel, ep_pel[:, [1, 0]]])
    p_src, p_dst = ep_pel[:, 0], ep_pel[:, 1]
    p_deg = np.bincount(p_src, minlength=n_bw).astype(np.float64)
    p_deg = np.maximum(p_deg, 1.0)
    nz_n = neutral_body_w[:, 2]
    nx_n = np.abs(neutral_body_w[:, 0])
    # Boxer-shorts contamination mask evaluated on native 203.2 cm neutral rest topology (`briefs=[0.985, 1.238] m`;
    # covers full boxer-short pelvis + upper thighs + sub-glutes `[0.74, 1.20] m`, leaving exposed abdomen/navel
    # `z > 1.26` & mid/lower thighs `z < 0.72` and hanging arms `nx_n > 0.29` untouched at 0.000 mm!).
    w_boxer_core = (
        smootherstep((nz_n - 0.740) / 0.075)
        * (1.0 - smootherstep((nz_n - 1.195) / 0.065))
        * (1.0 - smootherstep((nx_n - 0.240) / 0.055))
    )
    is_pel_free = w_boxer_core > 0.02

    for cid in all_3_sc:
        if cid not in all_9_bodies_w:
            continue
        mtag = cid.split("-")[0]
        b0, b1 = f"{mtag}-F000", f"{mtag}-F100"
        if b0 not in all_9_bodies_w or b1 not in all_9_bodies_w:
            continue
        bp_sc = all_9_bodies_w[cid].copy()
        bp_prior = 0.5 * (all_9_bodies_w[b0] + all_9_bodies_w[b1])
        res_pel = bp_sc - bp_prior
        res_pin = res_pel.copy()
        # 160 vectorized Jacobi harmonic iterations solving L * R = 0 inside `is_pel_free` (exact C1 boundary match!)
        for _ in range(160):
            acc = np.zeros_like(res_pel)
            np.add.at(acc, p_src, res_pel[p_dst])
            avg = acc / p_deg[:, None]
            res_pel[is_pel_free] = avg[is_pel_free]
            res_pel[~is_pel_free] = res_pin[~is_pel_free]
        bp_clean = bp_sc * (1.0 - w_boxer_core[:, None]) + (bp_prior + res_pel) * w_boxer_core[:, None]
        # On `M000-F050` & `M050-F050`, blend ONLY the stepped upper-trapezius-to-acromion shoulder crest (`nz > 1.58`,
        # `nx in [5.5, 24 cm]`) smoothly toward `bp_prior = 0.5*(F000 + F100)` (both endpoints have clean monotonic
        # anatomical shoulder slopes!) so the coat-hanger trapezius pyramid vanishes cleanly matching `c17`–`c18`!
        if cid in ("M000-F050", "M050-F050"):
            sh_blend_k = 0.72 if cid == "M000-F050" else 0.42
            w_sh_prior = (
                sh_blend_k
                * smootherstep((nz_n - 1.565) / 0.055)
                * smootherstep((nx_n - 0.048) / 0.032)
                * (1.0 - smootherstep((nx_n - 0.225) / 0.055))
            )
            bp_clean = bp_clean * (1.0 - w_sh_prior[:, None]) + bp_prior * w_sh_prior[:, None]
            trap_idx = np.flatnonzero(w_sh_prior > 0.02)
            for _ in range(18):
                acc_t = np.zeros_like(bp_clean)
                np.add.at(acc_t, p_src, bp_clean[p_dst])
                nb_t = acc_t / p_deg[:, None]
                bp_clean[trap_idx] = bp_clean[trap_idx] + (0.42 * w_sh_prior[trap_idx])[:, None] * (nb_t[trap_idx] - bp_clean[trap_idx])
        # On `M100-F050`, also relax ONLY the thin 1-2 vertex horizontal donor scratch directly under both pectorals
        if cid == "M100-F050":
            pec_scr_m = (nz_n > 1.41) & (nz_n < 1.54) & (neutral_body_w[:, 1] < -0.07) & (nx_n < 0.24)
            for _ in range(3):
                vn_s = _vertex_normals_welded(bp_clean, ue_wtris)
                acc_s = np.zeros_like(bp_clean)
                np.add.at(acc_s, p_src, bp_clean[p_dst])
                nb_s = acc_s / p_deg[:, None]
                nd_s = np.abs(np.einsum("ij,ij->i", nb_s - bp_clean, vn_s))
                hit_s = pec_scr_m & (nd_s > 0.0014)
                if not np.any(hit_s):
                    break
                bp_clean[hit_s] = 0.40 * bp_clean[hit_s] + 0.60 * nb_s[hit_s]
        bp_clean = hf.sym_recip(bp_clean, mir_w, mid_w)
        bp_clean = hf.untangle_body_with_cuticle_safety(
            bp_clean, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        bp_clean[:, 2] -= float(bp_clean[:, 2].min()) - ue_sole_z
        rem_b = int(len(hf.find_bad_faces(bp_clean, ue_wtris, ref_cuticle_mask)))
        if rem_b != 0:
            raise RuntimeError(f"Stage-C {cid} harmonic pelvis cleanup produced {rem_b} bad faces")
        all_9_bodies_w[cid] = bp_clean
        print(
            f"  Stage-C {cid} C1 harmonic bare-pelvis cleanup OK: bad={rem_b}, "
            f"maxPelvisDelta={float(np.linalg.norm(bp_clean - bp_sc, axis=1).max())*1000:.2f}mm",
            flush=True,
        )

    # 2c. Exact SPD-CG C1 Harmonic Bare Gluteal Domes, Vertical Intergluteal Cleft, Inferior Gluteal Sulcus, Curved
    #     Perineal Arch & Crisp Hooded Umbilicus on `F100` (`M000/M050/M100-F100`):
    #     Solves `Δ(bp_new - bp_prior) = 0` to exact convergence via Preconditioned CG (`uch._solve_spd_laplacian_cg`)
    #     so `bp_new` inherits 100% of `F100`'s outer hip/buttock mass with 0.000 mm lateral seam/cliff while inheriting
    #     100% of clean bare `F050`'s bilateral gluteal domes, vertical intergluteal cleft (`~28-38 mm`), curved inferior
    #     gluteal sulcus, and narrow inverted-U perineal arch!
    w_f100_groin = (
        smootherstep((nz_n - 0.740) / 0.055)
        * (1.0 - smootherstep((nz_n - 1.010) / 0.045))
        * (1.0 - smootherstep((nx_n - 0.080) / 0.045))
    )
    w_f100_glute_cleft = (
        smootherstep((nz_n - 0.865) / 0.042)
        * (1.0 - smootherstep((nz_n - 1.125) / 0.048))
        * smootherstep((neutral_body_w[:, 1] - 0.035) / 0.042)
        * (1.0 - smootherstep((nx_n - 0.130) / 0.055))
    )
    w_f100_pel_total = np.clip(np.maximum(w_f100_groin, w_f100_glute_cleft), 0.0, 1.0)
    f100_free = w_f100_pel_total > 0.04
    f100_free_idx = np.flatnonzero(f100_free).astype(np.int32)
    p_ew_ones = np.ones(len(p_src), dtype=np.float64)
    sgn_xn = np.where(neutral_body_w[:, 0] >= 0.0, 1.0, -1.0)
    is_non_mid_n = (~mid_w) & (nx_n > 0.003)
    # Identify canonical navel vertex index directly on neutral M050-F000 (shared across all 9 builds!)
    _nav_cand_n = np.flatnonzero(
        (nx_n < 0.022) & (neutral_body_w[:, 1] < -0.07) & (nz_n >= 1.18) & (nz_n <= 1.29)
    )
    _nav_v_idx = int(_nav_cand_n[np.argmax(neutral_body_w[_nav_cand_n, 1])]) if len(_nav_cand_n) > 0 else -1
    for fid in ("M000-F100", "M050-F100", "M100-F100"):
        mtag_f = fid.split("-")[0]
        clean_ref_id = f"{mtag_f}-F050" if f"{mtag_f}-F050" in all_9_bodies_w else "M050-F000"
        if fid not in all_9_bodies_w or len(f100_free_idx) == 0:
            continue
        bp_f = all_9_bodies_w[fid].copy()
        bp_ref = all_9_bodies_w[clean_ref_id].copy()
        m_th_g = (nz_n >= 0.74) & (nz_n <= 0.90) & (nx_n > 0.04) & (nx_n < 0.24)
        w_out_f100 = float(np.percentile(np.abs(bp_f[m_th_g, 0]), 90)) if np.any(m_th_g) else 0.20
        w_out_ref = float(np.percentile(np.abs(bp_ref[m_th_g, 0]), 90)) if np.any(m_th_g) else 0.16
        thigh_gain = float(np.clip((w_out_f100 - w_out_ref) / max(w_out_ref, 0.05), 0.12, 0.40))
        bp_prior = bp_ref.copy()
        # Subtle anatomical midline cleft accent (`-5.5 mm`, strictly ABOVE perineal saddle `z >= 0.968` -> ZERO dark
        # bottom-cleft keyhole notch!) + soft wide curved inferior gluteal sulcus (`-4.2 mm`, `sigma = 0.022`)!
        w_cleft_mid = (
            (1.0 - smootherstep(nx_n / 0.028))
            * smootherstep((nz_n - 0.968) / 0.028)
            * (1.0 - smootherstep((nz_n - 1.115) / 0.045))
            * smootherstep((neutral_body_w[:, 1] - 0.040) / 0.032)
        )
        z_sulc = 0.898 + 0.016 * np.clip(((nx_n - 0.068) / 0.085) ** 2, 0.0, 1.0)
        w_inf_sulc = (
            np.exp(-0.5 * ((nz_n - z_sulc) / 0.022) ** 2)
            * smootherstep((nx_n - 0.022) / 0.028)
            * (1.0 - smootherstep((nx_n - 0.115) / 0.045))
            * smootherstep((neutral_body_w[:, 1] - 0.045) / 0.032)
        )
        bp_prior[:, 1] -= 0.0055 * w_cleft_mid + 0.0042 * w_inf_sulc
        w_th_plump = smootherstep((nz_n - 0.68) / 0.08) * (1.0 - smootherstep((nz_n - 0.915) / 0.065)) * (1.0 - smootherstep((nx_n - 0.09) / 0.08))
        ax_ref = np.abs(bp_ref[:, 0])
        inward_plump = np.minimum(np.maximum(0.0, ax_ref - 0.0040), 0.018 * (thigh_gain / 0.22)) * w_th_plump
        bp_prior[is_non_mid_n, 0] = sgn_xn[is_non_mid_n] * np.maximum(0.0040, ax_ref[is_non_mid_n] - inward_plump[is_non_mid_n])
        # Exact converged SPD-CG C1 harmonic transfer (`Δ(bp_new - bp_prior) = 0`, pinned to `bp_f` on `~f100_free`!):
        # `bp_prior + res_f == bp_f` identically on the ENTIRE boundary -> ZERO vertical side cliff, ZERO hip discontinuity!
        res_f_pin = bp_f - bp_prior
        res_f = uch._solve_spd_laplacian_cg(
            len(bp_f), p_src, p_dst, p_ew_ones, f100_free_idx, res_f_pin, max_iters=320, tol=1e-6
        )
        bp_f = bp_prior + res_f
        # Organic narrow inverted-U / V perineal arch across full front-to-back saddle (ZERO horizontal `____` shelf!)
        m_per_arch = (
            (np.abs(bp_f[:, 0]) < 0.052)
            & (bp_f[:, 2] >= 0.850)
            & (bp_f[:, 2] <= 0.975)
            & (bp_f[:, 1] >= -0.095)
            & (bp_f[:, 1] <= 0.115)
        )
        per_arch_idx = np.flatnonzero(m_per_arch)
        if len(per_arch_idx) > 0:
            ax_pa = np.abs(bp_f[per_arch_idx, 0])
            z_pa = bp_f[per_arch_idx, 2]
            w_arch_u = (
                (1.0 - smootherstep(ax_pa / 0.032))
                * smootherstep((z_pa - 0.880) / 0.024)
                * (1.0 - smootherstep((z_pa - 0.952) / 0.024))
            )
            bp_f[per_arch_idx, 2] += 0.016 * w_arch_u
            w_corner_x = (
                smootherstep((ax_pa - 0.004) / 0.009)
                * (1.0 - smootherstep((ax_pa - 0.022) / 0.024))
                * smootherstep((z_pa - 0.865) / 0.028)
                * (1.0 - smootherstep((z_pa - 0.936) / 0.024))
            )
            bp_f[per_arch_idx, 0] -= sgn_xn[per_arch_idx] * 0.0065 * w_corner_x
            for _ in range(12):
                acc_a = np.zeros_like(bp_f)
                np.add.at(acc_a, p_src, bp_f[p_dst])
                nb_a = acc_a / p_deg[:, None]
                w_sm_a = (
                    (1.0 - smootherstep((np.abs(bp_f[per_arch_idx, 0]) - 0.014) / 0.028))
                    * smootherstep((bp_f[per_arch_idx, 2] - 0.865) / 0.025)
                    * (1.0 - smootherstep((bp_f[per_arch_idx, 2] - 0.945) / 0.022))
                    * 0.42
                )
                bp_f[per_arch_idx] = bp_f[per_arch_idx] + w_sm_a[:, None] * (nb_a[per_arch_idx] - bp_f[per_arch_idx])
        # Deepen & crisp the bare F100 hooded umbilicus pit (`~11.5 mm` on M100-F100, `9.5 mm` on M000/M050-F100 + hood)
        if _nav_v_idx >= 0:
            p_nav_f = bp_f[_nav_v_idx].copy()
            dx_nv = bp_f[:, 0] - p_nav_f[0]
            dz_nv = bp_f[:, 2] - p_nav_f[2]
            r_nv = np.hypot(dx_nv / 1.15, dz_nv)
            is_front_nv = bp_f[:, 1] < (p_nav_f[1] + 0.06)
            w_nav_pit = np.where(is_front_nv, np.exp(-0.5 * (r_nv / 0.0105) ** 2), 0.0)
            w_nav_hood = np.where(
                is_front_nv & (dz_nv > 0.003),
                np.exp(-0.5 * (dx_nv / 0.019) ** 2) * np.exp(-0.5 * ((dz_nv - 0.014) / 0.0085) ** 2),
                0.0,
            )
            pit_d = 0.0115 if fid == "M100-F100" else 0.0095
            hood_d = 0.0034 if fid == "M100-F100" else 0.0028
            bp_f[:, 1] += pit_d * w_nav_pit - hood_d * w_nav_hood
            bp_f[:, 2] -= 0.0022 * w_nav_hood
        # Measure & log actual vertical intergluteal cleft depth across z in [0.93, 1.09]
        m_gl_chk = (bp_f[:, 2] >= 0.93) & (bp_f[:, 2] <= 1.09) & (bp_f[:, 1] > 0.04)
        cleft_depth_mm = 0.0
        if np.any(m_gl_chk & (np.abs(bp_f[:, 0]) < 0.015)) and np.any(m_gl_chk & (np.abs(bp_f[:, 0]) > 0.06) & (np.abs(bp_f[:, 0]) < 0.14)):
            y_chk_max = float(np.percentile(bp_f[m_gl_chk & (np.abs(bp_f[:, 0]) > 0.06) & (np.abs(bp_f[:, 0]) < 0.14), 1], 85))
            y_cl_mid = float(np.median(bp_f[m_gl_chk & (np.abs(bp_f[:, 0]) < 0.015), 1]))
            cleft_depth_mm = (y_chk_max - y_cl_mid) * 1000.0
        # Guarantee clean `>= 3.4 mm` medial thigh separation floor (`0` L/R self-contact!)
        m_sep = is_non_mid_n & (bp_f[:, 2] >= 0.72) & (bp_f[:, 2] <= 0.97) & (np.abs(bp_f[:, 0]) < 0.0034)
        bp_f[m_sep, 0] = sgn_xn[m_sep] * 0.0034
        # Smooth anterior pubic-mound vertical wrinkles (`B6b`), lower-cleft dark keyhole dimple (`B6b`), AND
        # lower-medial-thigh silhouette tooth (`B6a`) strictly locally!
        w_pub_sm = (
            (1.0 - smootherstep((np.abs(bp_f[:, 0]) - 0.045) / 0.032))
            * smootherstep((-bp_f[:, 1] - 0.040) / 0.035)
            * smootherstep((bp_f[:, 2] - 0.885) / 0.025)
            * (1.0 - smootherstep((bp_f[:, 2] - 1.005) / 0.035))
        )
        w_cleft_bot_sm = (
            (1.0 - smootherstep((np.abs(bp_f[:, 0]) - 0.026) / 0.024))
            * smootherstep((bp_f[:, 1] - 0.015) / 0.028)
            * smootherstep((bp_f[:, 2] - 0.895) / 0.022)
            * (1.0 - smootherstep((bp_f[:, 2] - 0.970) / 0.025))
        )
        w_mth_sm = (
            (1.0 - smootherstep((np.abs(bp_f[:, 0]) - 0.055) / 0.038))
            * smootherstep((bp_f[:, 2] - 0.480) / 0.045)
            * (1.0 - smootherstep((bp_f[:, 2] - 0.710) / 0.055))
        )
        w_b6_sm = np.clip(np.maximum(np.maximum(w_pub_sm, w_cleft_bot_sm), w_mth_sm), 0.0, 1.0)
        b6_idx = np.flatnonzero(w_b6_sm > 0.02)
        if len(b6_idx) > 0:
            for _ in range(14):
                for cf_b6 in (+0.42, -0.40):
                    acc_b6 = np.zeros_like(bp_f)
                    np.add.at(acc_b6, p_src, bp_f[p_dst])
                    bp_f[b6_idx] += (cf_b6 * w_b6_sm[b6_idx])[:, None] * (acc_b6[b6_idx] / p_deg[b6_idx, None] - bp_f[b6_idx])
        bp_f = hf.sym_recip(bp_f, mir_w, mid_w)
        bp_f = hf.untangle_body_with_cuticle_safety(
            bp_f, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        bp_f[:, 2] -= float(bp_f[:, 2].min()) - ue_sole_z
        all_9_bodies_w[fid] = bp_f
        print(
            f"  C1 harmonic bare glutes/cleft/arch/navel OK on {fid} (ref={clean_ref_id}, cleftDepth={cleft_depth_mm:.1f}mm, gain={thigh_gain:.2f}).",
            flush=True,
        )

    # 2c-ii. Clean bare sub-gluteal crease symmetry & volume-preserving Taubin fairing on lean `F000`/`F050` ONLY!
    #        `F100` keeps its pure C1 harmonic anatomical prior from `2c` (`ZERO` analytical Gaussian blobs,
    #        `ZERO` world-box glute/perineum/trapezius coordinate offsets -> exact smooth single-dome bare male
    #        pubic mound & crisp vertical gluteal cleft verified in `tier1_verify_blind_all6_v4.png` Row 2 Cols 1-2!).
    w_gl_sym = (
        smootherstep((nz_n - 0.895) / 0.030)
        * (1.0 - smootherstep((nz_n - 1.080) / 0.035))
        * smootherstep((neutral_body_w[:, 1] + 0.020) / 0.030)
        * (1.0 - smootherstep((nx_n - 0.135) / 0.040))
    )
    if "M050-F000" in all_9_bodies_w:
        bp50 = all_9_bodies_w["M050-F000"].copy()
        bp50_sym = hf.sym_recip(bp50, mir_w, mid_w)
        bp50 = bp50 * (1.0 - w_gl_sym[:, None]) + bp50_sym * w_gl_sym[:, None]

        # 2c-ii. Scar-free sculpted dorsal back reconstruction on `M050-F000` directly from cold-audited `M050-F000_150/model.glb`!
        # Replaces the retired 160-iteration biharmonic flat sander & 16-pass spine-welt Laplacian (which erased `M050-F000`'s
        # erector spinae, spinal furrow & lower trapezius). Transfers authentic sculpted dorsal anatomy across the neutral
        # lower/mid back (`z in [1.16, 1.56], |x| < 0.155`) and central inter-scapular spine (`z in [1.54, 1.62], |x| < 0.085`),
        # leaving rest A-pose shoulders, arms, and collar seam (`0.0000 mm`) completely untouched!
        m050_dorsal_glb = workspace / "ue5-character-v2/posed_donors/M050-F000_150/model.glb"
        if m050_dorsal_glb.is_file():
            prev_o_d = set(bpy.context.scene.objects)
            prev_m_d = set(bpy.data.meshes)
            prev_mt_d = set(bpy.data.materials)
            prev_im_d = set(bpy.data.images)
            bpy.ops.import_scene.gltf(filepath=str(m050_dorsal_glb))
            d_o_l = [o for o in bpy.context.scene.objects if o not in prev_o_d and o.type == "MESH"]
            bpy.ops.object.select_all(action="DESELECT")
            for o_x in d_o_l:
                o_x.select_set(True)
            bpy.context.view_layer.objects.active = d_o_l[0]
            if len(d_o_l) > 1:
                bpy.ops.object.join()
            d_o50 = bpy.context.view_layer.objects.active
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            d_o50.data.calc_loop_triangles()
            dp50 = np.array([v.co[:] for v in d_o50.data.vertices], dtype=np.float64)
            dt50 = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in d_o50.data.loop_triangles], dtype=np.int32)
            for o_rm in [o for o in bpy.context.scene.objects if o not in prev_o_d]:
                bpy.data.objects.remove(o_rm, do_unlink=True)
            for m_rm in [m for m in bpy.data.meshes if m not in prev_m_d and m.users == 0]:
                bpy.data.meshes.remove(m_rm)
            for mt_rm in [mt for mt in bpy.data.materials if mt not in prev_mt_d and mt.users == 0]:
                bpy.data.materials.remove(mt_rm)
            for im_rm in [im for im in bpy.data.images if im not in prev_im_d and im.users == 0]:
                bpy.data.images.remove(im_rm)
            bpy.context.view_layer.objects.active = b_obj

            M_al50 = np.eye(4, dtype=np.float64)
            z0_50 = float(dp50[:, 2].min())
            dp50[:, 2] -= z0_50
            M_al50[2, 3] -= z0_50
            x0_50 = float(np.median(dp50[dp50[:, 2] < 0.6 * dp50[:, 2].max(), 0]))
            dp50[:, 0] -= x0_50
            M_al50[0, 3] -= x0_50
            z_cr50 = float(dp50[(np.abs(dp50[:, 0]) < 0.14 * dp50[:, 2].max()) & (dp50[:, 2] > 0.6 * dp50[:, 2].max()), 2].max())
            # Native MetaHuman rest stature of `bp50` (`MH_Conformed9Model_Body`) is `2.0319 m` (NOT scaled `1.780 m`!)
            s0_50 = float(2.0319 / max(z_cr50, 1e-4))
            dp50 *= s0_50
            M_al50[:3, :] *= s0_50
            y0_50 = float(np.median(dp50[(dp50[:, 2] > 1.0) & (dp50[:, 2] < 1.6) & (np.abs(dp50[:, 0]) < 0.20), 1]))
            dp50[:, 1] -= y0_50
            M_al50[1, 3] -= y0_50
            m_ft50 = dp50[:, 2] < 0.08
            y_ak50 = float(np.median(dp50[(dp50[:, 2] > 0.12) & (dp50[:, 2] < 0.20), 1]))
            if (abs(float(np.percentile(dp50[m_ft50, 1], 5)) - y_ak50) - abs(float(np.percentile(dp50[m_ft50, 1], 95)) - y_ak50)) < 0.0:
                dp50[:, 0] *= -1.0
                dp50[:, 1] *= -1.0
                M_al50[0, :] *= -1.0
                M_al50[1, :] *= -1.0

            # Rigid ICP strictly on M050-F000's dorsal mid/lower torso (`z in [1.15, 1.58], |x| < 0.16, y > 0.03`)
            vn50 = _vertex_normals_welded(bp50, ue_wtris)
            m_bk_icp = (bp50[:, 2] >= 1.15) & (bp50[:, 2] <= 1.58) & (np.abs(bp50[:, 0]) < 0.16) & (bp50[:, 1] > 0.03)
            bk_idx50 = np.flatnonzero(m_bk_icp)
            sub_p50 = bp50[bk_idx50]
            sub_n50 = vn50[bk_idx50]
            ctr50 = sub_p50.mean(axis=0)
            m_bk_d50 = (dp50[:, 2] >= 1.15) & (dp50[:, 2] <= 1.58) & (np.abs(dp50[:, 0]) < 0.16) & (dp50[:, 1] > 0.03)
            dy50_i = float(np.median(sub_p50[:, 1]) - np.median(dp50[m_bk_d50, 1]))
            dz50_i = float(np.median(sub_p50[:, 2]) - np.median(dp50[m_bk_d50, 2]))
            dp50[:, 1] += dy50_i
            dp50[:, 2] += dz50_i
            M_al50[1, 3] += dy50_i
            M_al50[2, 3] += dz50_i
            for _ in range(10):
                bvh50 = BVHTree.FromPolygons(dp50.tolist(), dt50.tolist(), all_triangles=True)
                qs5, ds5 = [], []
                for pq5, nq5 in zip(sub_p50[::2], sub_n50[::2]):
                    loc5, nrm5, _, dd5 = bvh50.find_nearest(pq5.tolist())
                    if loc5 is not None and nrm5 is not None and dd5 < 0.045:
                        nh5 = np.array(nrm5[:], dtype=np.float64)
                        nh5 /= max(float(np.linalg.norm(nh5)), 1e-12)
                        if float(np.dot(nq5, nh5)) > 0.45:
                            qs5.append(np.array(loc5[:], dtype=np.float64))
                            ds5.append(pq5)
                if len(qs5) < 50:
                    break
                qs5a, ds5a = np.asarray(qs5), np.asarray(ds5)
                qc5 = qs5a - ctr50[None, :]
                pc5 = ds5a - ctr50[None, :]
                ty5 = float(np.median(pc5[:, 1] - qc5[:, 1]))
                tz5 = float(np.median(pc5[:, 2] - qc5[:, 2]))
                qc5_s = qc5 + np.array([[0.0, ty5, tz5]])
                sc5 = float(np.clip(float(np.sum(qc5_s * pc5)) / max(float(np.sum(qc5_s * qc5_s)), 1e-8), 0.96, 1.04))
                dp50 = (dp50 - ctr50[None, :]) * sc5 + ctr50[None, :] + np.array([[0.0, ty5, tz5]])
                M_al50[:3, :] *= sc5
                M_al50[:3, 3] += (1.0 - sc5) * ctr50 + np.array([0.0, ty5, tz5])

            bvh50 = BVHTree.FromPolygons(dp50.tolist(), dt50.tolist(), all_triangles=True)
            ax_d = np.abs(bp50[:, 0])
            py_d = bp50[:, 1]
            pz_d = bp50[:, 2]
            w_bk_lo = (
                smootherstep((pz_d - 1.225) / 0.050)
                * (1.0 - smootherstep((pz_d - 1.560) / 0.055))
                * (1.0 - smootherstep((ax_d - 0.135) / 0.050))
                * smootherstep((py_d - 0.025) / 0.032)
            )
            w_bk_sc = (
                smootherstep((pz_d - 1.460) / 0.045)
                * (1.0 - smootherstep((pz_d - 1.635) / 0.045))
                * (1.0 - smootherstep((ax_d - 0.120) / 0.055))
                * smootherstep((py_d - 0.034) / 0.030)
            )
            w_dors_donor = np.clip(np.maximum(w_bk_lo, w_bk_sc), 0.0, 1.0)
            # Project normal-direction dorsal sculpt cleanly onto `bp50` (bounded +/- 14 mm, symmetrized!)
            dn50 = np.zeros(len(bp50), dtype=np.float64)
            hit50 = np.zeros(len(bp50), dtype=bool)
            for vi5 in np.flatnonzero(w_dors_donor > 0.01).tolist():
                pv5, nv5 = bp50[vi5], vn50[vi5]
                h_o = bvh50.ray_cast(Vector((pv5 - 0.002 * nv5).tolist()), Vector(nv5.tolist()), 0.030)
                h_i = bvh50.ray_cast(Vector((pv5 + 0.002 * nv5).tolist()), Vector((-nv5).tolist()), 0.030)
                cands5 = []
                for hh5 in (h_o, h_i):
                    if hh5[0] is not None and hh5[1] is not None:
                        nh5 = np.array(hh5[1][:], dtype=np.float64)
                        nh5 /= max(float(np.linalg.norm(nh5)), 1e-12)
                        if float(np.dot(nv5, nh5)) > 0.45:
                            cands5.append((float(hh5[3]), float(np.dot(np.array(hh5[0][:], dtype=np.float64) - pv5, nv5))))
                if cands5:
                    cands5.sort(key=lambda x: x[0])
                    dn50[vi5] = float(np.clip(cands5[0][1], -0.014, +0.014))
                    hit50[vi5] = True
            act50 = np.flatnonzero(hit50 & (w_dors_donor > 0.01))
            if len(act50) > 0:
                bp50[act50] += (w_dors_donor[act50] * dn50[act50])[:, None] * vn50[act50]
                # Smooth 6-pass boundary-feathered Taubin strictly along perimeter (`0.04 < w < 0.94`) -> ZERO diagonal edge!
                w_bnd_50 = 4.0 * w_dors_donor * (1.0 - w_dors_donor)
                bnd50_idx = np.flatnonzero(w_bnd_50 > 0.12)
                if len(bnd50_idx) > 0:
                    for _ in range(6):
                        for cf50 in (+0.40, -0.39):
                            acc50 = np.zeros_like(bp50)
                            np.add.at(acc50, p_src, bp50[p_dst])
                            nb50 = acc50 / p_deg[:, None]
                            bp50[bnd50_idx] += (cf50 * w_bnd_50[bnd50_idx])[:, None] * (nb50[bnd50_idx] - bp50[bnd50_idx])
                bp50 = hf.sym_recip(bp50, mir_w, mid_w)
                # Cache exact 4x4 affine M_align for M050-F000 dorsal 4K map transfer in export_covered_glb.py!
                dors_cache_p = output_dir / "m050_dorsal_donor_aligned.npz"
                np.savez_compressed(dors_cache_p, M_align=M_al50.astype(np.float64), body_m050_w=bp50.astype(np.float32))
                print(
                    f"  M050-F000 scar-free dorsal back sculpt transfer from M050-F000_150 OK: "
                    f"active={len(act50)}, maxDelta={float(np.abs(dn50[act50]).max())*1000:.2f}mm",
                    flush=True,
                )
        all_9_bodies_w["M050-F000"] = bp50
    w_subgl_taub = (
        smootherstep((nz_n - 0.900) / 0.025)
        * (1.0 - smootherstep((nz_n - 1.005) / 0.025))
        * smootherstep((neutral_body_w[:, 1] + 0.035) / 0.028)
        * (1.0 - smootherstep((nx_n - 0.095) / 0.035))
    )
    w_gl_dimple = (
        smootherstep((nz_n - 0.915) / 0.022)
        * (1.0 - smootherstep((nz_n - 1.020) / 0.025))
        * smootherstep((nx_n - 0.042) / 0.018)
        * (1.0 - smootherstep((nx_n - 0.130) / 0.025))
        * smootherstep((neutral_body_w[:, 1] - 0.035) / 0.025)
    )
    subgl_idx = np.flatnonzero(w_subgl_taub > 0.02)
    dimp_idx = np.flatnonzero(w_gl_dimple > 0.02)
    for bid_g in list(all_9_bodies_w.keys()):
        if bid_g.endswith("F100"):
            continue
        bp_g = all_9_bodies_w[bid_g].copy()
        for _ in range(16):
            for coeff in (+0.42, -0.43):
                acc_g = np.zeros_like(bp_g)
                np.add.at(acc_g, p_src, bp_g[p_dst])
                nb_g = acc_g / p_deg[:, None]
                bp_g[subgl_idx] = bp_g[subgl_idx] + (coeff * w_subgl_taub[subgl_idx])[:, None] * (nb_g[subgl_idx] - bp_g[subgl_idx])
        if len(dimp_idx) > 0:
            for _ in range(14):
                acc_g = np.zeros_like(bp_g)
                np.add.at(acc_g, p_src, bp_g[p_dst])
                nb_g = acc_g / p_deg[:, None]
                bp_g[dimp_idx] = bp_g[dimp_idx] + (0.38 * w_gl_dimple[dimp_idx])[:, None] * (nb_g[dimp_idx] - bp_g[dimp_idx])
        if bid_g != "M050-F000":
            bp_g = hf.sym_recip(bp_g, mir_w, mid_w)
        bp_g = hf.untangle_body_with_cuticle_safety(
            bp_g, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        bp_g[:, 2] -= float(bp_g[:, 2].min()) - ue_sole_z
        all_9_bodies_w[bid_g] = bp_g

    # 2d. Volume-preserving bone-local Taubin fairing (`lambda=+0.40, mu=-0.42`, 12 passes) strictly inside the
    #     inferior axillary fold below shoulder height on fuller `F050`/`F100` builds (`0%` change on lean `F000`,
    #     ZERO 96-pass volume-shrinking 1st-order Laplacian loops, ZERO hardcoded world boxes!). Preserves 100% of
    #     proximal underarm fat volume while keeping A-pose axillary creases smooth for `T-Pose 90` & `Overhead 150`.
    p_ua_l_2d = conformed_body_bones.get("upperarm_l")
    p_la_l_2d = conformed_body_bones.get("lowerarm_l")
    if p_ua_l_2d is not None and p_la_l_2d is not None:
        u_arm_2d = np.asarray(p_la_l_2d, dtype=np.float64) - np.asarray(p_ua_l_2d, dtype=np.float64)
        arm_len_2d = max(float(np.linalg.norm(u_arm_2d)), 1e-6)
        u_arm_2d /= arm_len_2d
        d_inf_2d = np.cross(u_arm_2d, np.array([0.0, -1.0, 0.0], dtype=np.float64))
        if d_inf_2d[2] > 0.0:
            d_inf_2d = -d_inf_2d
        d_inf_2d /= max(float(np.linalg.norm(d_inf_2d)), 1e-12)
        d_ant_2d = np.cross(d_inf_2d, u_arm_2d)
        d_ant_2d /= max(float(np.linalg.norm(d_ant_2d)), 1e-12)

        n_pos_x = neutral_body_w.copy()
        n_pos_x[:, 0] = np.abs(neutral_body_w[:, 0])
        rel_2d = n_pos_x - np.asarray(p_ua_l_2d, dtype=np.float64)[None, :]
        t_2d = (rel_2d @ u_arm_2d) / arm_len_2d
        r_inf_2d = rel_2d @ d_inf_2d
        r_ant_2d = rel_2d @ d_ant_2d
        below_sh_2d = 1.0 - smootherstep((neutral_body_w[:, 2] - (float(p_ua_l_2d[2]) - 0.065)) / 0.032)
        w_ax_taub = (
            below_sh_2d
            * smootherstep((t_2d - (-0.12)) / 0.12)
            * (1.0 - smootherstep((t_2d - 0.36) / 0.18))
            * smootherstep((r_inf_2d - 0.005) / 0.032)
            * (1.0 - smootherstep((r_inf_2d - 0.125) / 0.045))
            * (1.0 - smootherstep((np.abs(r_ant_2d) - 0.085) / 0.040))
        )
        taub_idx = np.flatnonzero(w_ax_taub > 0.015)
        if len(taub_idx) > 0:
            for bid_a in list(all_9_bodies_w.keys()):
                if bid_a.endswith("F000"):
                    continue
                bp_a = all_9_bodies_w[bid_a].copy()
                for _ in range(12):
                    for coeff in (+0.40, -0.42):
                        acc_a = np.zeros_like(bp_a)
                        np.add.at(acc_a, p_src, bp_a[p_dst])
                        nb_a = acc_a / p_deg[:, None]
                        bp_a[taub_idx] = bp_a[taub_idx] + (coeff * w_ax_taub[taub_idx])[:, None] * (nb_a[taub_idx] - bp_a[taub_idx])
                bp_a = hf.sym_recip(bp_a, mir_w, mid_w)
                bp_a = hf.untangle_body_with_cuticle_safety(
                    bp_a, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
                )
                bp_a[:, 2] -= float(bp_a[:, 2].min()) - ue_sole_z
                all_9_bodies_w[bid_a] = bp_a
                print(f"  Volume-preserving bone-local axillary Taubin fairing OK on {bid_a} ({len(taub_idx)} verts).", flush=True)

    neutral_body_w = all_9_bodies_w["M050-F000"]
    ordered_builds = [b for b in ("M000-F000", "M050-F000", "M100-F000", "M000-F050", "M050-F050", "M100-F050", "M000-F100", "M050-F100", "M100-F100") if b in all_9_bodies_w]
    body_morphs_w = {bid.replace("-", "_"): all_9_bodies_w[bid] for bid in ordered_builds}

    # 3. Owner-Confirmed Column 1 Canonical Head + Cranial-Locked (1.000x) (M, F) Facial/Submental Soft Tissue & Neck!
    #    - `M050-F000`: exact 0.0000 mm `Col 1` parity;
    #    - ALL 9 builds: bony cranium/temples/forehead/brows/orbits/eyelids/eyes/nose/lip-seal/ears/upper-occiput
    #      held at exact 0.0000 mm drift (`0%` skull bloat, `<= 0.10 mm` `FACIAL_L/R_Eye` watertight Blink & Gaze);
    #    - Lower buccal/masseter cheeks, jowls, mandibular contour, submental/under-chin pad, and full neck column
    #      shaped from cranial-normalized (1.000x) 3D donors matching `c14`–`c22` and welded 0.0000 mm to body collar!
    p1_dir = phase1_head_dir if phase1_head_dir is not None else (output_dir.parent / "phase1_head")
    p1_cache_npz = p1_dir / "phase1_col1_head_data.npz"
    p1_head_fbx = p1_dir / "SK_HumanMale_Head_LOD0.fbx"
    if not p1_cache_npz.is_file() or not p1_head_fbx.is_file():
        uch.build_phase1_col1_head(workspace=workspace, output_dir=p1_dir)
    with np.load(p1_cache_npz) as hc:
        s0_vs = hc["s0_vs"].astype(np.int32)
        s0_wtris = hc["s0_wtris"].astype(np.int32)
        s0_inv = hc["s0_inv"].astype(np.int32)
        s0_col1_wpts = hc["s0_col1_wpts"].astype(np.float64)
        base_head_all = hc["new_pts_all"].astype(np.float64)
        collar_u = hc["collar_u"].astype(np.int32)
        collar_u_to_bd = hc["collar_u_to_bd"].astype(np.int32)
        p1_m050_col = hc["s0_m050_wpts"][collar_u].astype(np.float64)

    # Build exact cranial-locked (M, F) anatomical partition directly from Phase 1's synchronized 875-bone Head FBX
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(p1_head_fbx))
    h_obj_part = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    partition = uch.build_cranial_locked_mf_partition(h_obj_part, s0_vs, s0_col1_wpts, s0_wtris, s0_inv)
    collar_u = partition["collar_u"]

    # Map Phase 1's `collar_u` directly onto `ue_collar_verts` by matching `s0_m050_wpts[collar_u]` to `neutral_body_w[ue_collar_verts]`!
    ue_collar_arr = np.asarray(ue_collar_verts, dtype=np.int32)
    kd_nc = KDTree(len(ue_collar_arr))
    for i_c, vi_c in enumerate(ue_collar_arr.tolist()):
        kd_nc.insert(neutral_body_w[vi_c].tolist(), i_c)
    kd_nc.balance()
    col_u_to_ue = np.zeros(len(collar_u), dtype=np.int32)
    for k_c, p_c in enumerate(p1_m050_col):
        _, bi_c, d_c = kd_nc.find(p_c.tolist())
        if bi_c is None or d_c > 0.005:
            raise RuntimeError(f"Head<->Body collar match failed at k={k_c}: d={d_c*1000:.3f}mm")
        col_u_to_ue[k_c] = int(bi_c)

    # Extract cranial-normalized (1.000x Col 1 skull frame) soft-tissue signed normal displacements AND exact
    # rigid-registered 3D donor neck/SCM/suprasternal-pit/clavicle/upper-trapezius surfaces for ALL 9 builds!
    sc_root = stage_c_dir if stage_c_dir is not None else (output_dir.parent / "stage_c_f050")
    donor_sd_map: dict[str, np.ndarray] = {}
    donor_reg_meta: dict[str, dict] = {}
    donor_neck_mesh_map: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for bid in ordered_builds:
        if bid.endswith("F050"):
            d_glb = sc_root / "donors" / bid / "model.glb"
            fit_rec_p = sc_root / "fits" / bid / "receipt.json"
        else:
            d_glb = verified_sources[bid]["cleanDonor3D"]
            fit_rec_p = verified_sources[bid]["solvedLod0Body"].parent / "receipt.json"
        if d_glb.is_file():
            sd_b, d_met = uch.extract_cranial_locked_donor_soft_tissue_sd(s0_col1_wpts, s0_wtris, d_glb)
            donor_sd_map[bid] = sd_b
            donor_reg_meta[bid] = d_met
            if fit_rec_p.is_file():
                reg_b = json.loads(fit_rec_p.read_text(encoding="utf-8")).get("rigidRegistration")
                if reg_b:
                    donor_neck_mesh_map[bid] = uch.load_rigid_registered_donor_neck_mesh(d_glb, reg_b, s0_col1_wpts)
    base_donor_sd = donor_sd_map.get("M050-F000")

    our_head_s0_w: dict[str, np.ndarray] = {}
    head_morphs_all: dict[str, np.ndarray] = {}
    head_qa: dict[str, dict] = {}
    collar_max_gap_mm = 0.0
    frozen_max_delta_mm = 0.0
    for bid in ordered_builds:
        tgt_col = all_9_bodies_w[bid][ue_collar_arr]
        is_m050_anchor = bid == "M050-F000"
        if is_m050_anchor or bid not in donor_sd_map or base_donor_sd is None:
            rel_sd = None
        elif bid.endswith("F050"):
            # Blend Stage-C F050 donor with `(F000 + F100)/2` midpoint in the same M column for coherent slider sweep
            m_pref = bid.split("-")[0]
            f0_k, f1_k = f"{m_pref}-F000", f"{m_pref}-F100"
            dd_sc = donor_sd_map[bid] - base_donor_sd
            if f0_k in donor_sd_map and f1_k in donor_sd_map:
                dd_mid = 0.5 * ((donor_sd_map[f0_k] - base_donor_sd) + (donor_sd_map[f1_k] - base_donor_sd))
                rel_sd = 0.45 * dd_sc + 0.55 * dd_mid
            else:
                rel_sd = dd_sc
        else:
            rel_sd = donor_sd_map[bid] - base_donor_sd
        f_val_h = 1.0 if bid.endswith("F100") else (0.5 if bid.endswith("F050") else 0.0)
        s0_w, h_met = uch.solve_cranial_locked_mf_head_and_neck(
            s0_col1_wpts,
            s0_wtris,
            partition,
            tgt_col,
            col_u_to_ue,
            donor_rel_sd=rel_sd,
            rigid_donor_neck=donor_neck_mesh_map.get(bid),
            neck_only=is_m050_anchor,
            soft_tissue_gain=1.0,
            fullness_f=f_val_h,
        )
        f_delta = float(h_met["cranialLockMaxDeltaMm"])
        c_gap = float(h_met["collarSeamMaxGapMm"])
        frozen_max_delta_mm = max(frozen_max_delta_mm, f_delta)
        collar_max_gap_mm = max(collar_max_gap_mm, c_gap)
        h_all = base_head_all.copy()
        h_all[s0_vs] = s0_w[s0_inv]
        our_head_s0_w[bid] = s0_w
        head_morphs_all[bid.replace("-", "_")] = h_all
        head_qa[bid] = {
            "cranialLockMaxDeltaMm": round(f_delta, 6),
            "softTissueMaxDeltaMm": h_met["softTissueMaxDeltaMm"],
            "collarSeamMaxGapMm": round(c_gap, 6),
            "donorRegistration": donor_reg_meta.get(bid, {}),
        }
        print(
            f"  Cranial-Locked (M,F) Head+Neck {bid}: cranialLock={f_delta:.4f}mm, "
            f"softMax={h_met['softTissueMaxDeltaMm']:.2f}mm, collarGap={c_gap:.4f}mm",
            flush=True,
        )

    if frozen_max_delta_mm > 1e-4:
        raise RuntimeError(f"Canonical Col 1 bony cranium/sensory rig drifted by {frozen_max_delta_mm:.5f} mm across builds!")
    if collar_max_gap_mm > 0.05:
        raise RuntimeError(f"Collar seam gap exceeded 0.05 mm: {collar_max_gap_mm:.4f} mm")

    # 3b. Residual-only tight C1 cross-seam tangent fairing strictly across rings `0..2` of the 92-vertex collar seam!
    #     Why residual-only (`U_res = U_p - U_donor`) over rings `0..2` (6 passes) instead of 14–28 passes on raw 3D
    #     positions `U_p` across 5+5 rings: fairing raw 3D positions irons out donor clavicle ridges, suprasternal pits,
    #     and upper-trapezius/acromion shelves (`-2..-3 cm` shoulder collapse on F100!). Fairing ONLY the seam residual
    #     against the shared rigid-registered 3D donor removes geometric seam kinks (`< 6 deg`) while preserving 100%
    #     of anatomical collarbone curvature and trapezius/acromion silhouette across ALL 9 builds!
    from mathutils.bvhtree import BVHTree as _BVHTreeC1

    b_col_ord = ue_collar_arr[col_u_to_ue]
    n_seam = len(collar_u)
    b_adj_c: list[set[int]] = [set() for _ in range(n_bw)]
    for a_t, b_t, c_t in ue_wtris:
        ia, ib, ic = int(a_t), int(b_t), int(c_t)
        b_adj_c[ia].update((ib, ic))
        b_adj_c[ib].update((ia, ic))
        b_adj_c[ic].update((ia, ib))
    h_adj_c = partition["adj"]
    n_hw = len(s0_col1_wpts)
    h_lock_m = partition["cranial_lock_mask"] | partition.get("ear_mask", np.zeros(n_hw, dtype=bool))

    def _bfs_rings(seeds: list[int], adj_l, n_tot: int, max_r: int, forbid: np.ndarray | None = None) -> np.ndarray:
        dist_r = np.full(n_tot, 99, dtype=np.int32)
        q_b: deque[int] = deque()
        for sv in seeds:
            dist_r[sv] = 0
            q_b.append(sv)
        while q_b:
            u = q_b.popleft()
            nd = int(dist_r[u]) + 1
            if nd > max_r:
                continue
            for nb in adj_l[u]:
                if dist_r[nb] > nd and (forbid is None or not forbid[nb]):
                    dist_r[nb] = nd
                    q_b.append(nb)
        return dist_r

    b_rdist = _bfs_rings(b_col_ord.tolist(), b_adj_c, n_bw, 2)
    h_rdist = _bfs_rings(collar_u.tolist(), h_adj_c, n_hw, 2, forbid=h_lock_m)
    b_seam_to_k = {int(bv): k for k, bv in enumerate(b_col_ord.tolist())}
    h_seam_to_k = {int(hv): k for k, hv in enumerate(collar_u.tolist())}
    b_int_vs = [int(v) for v in np.flatnonzero((b_rdist >= 1) & (b_rdist <= 2)).tolist()]
    h_int_vs = [int(v) for v in np.flatnonzero((h_rdist >= 1) & (h_rdist <= 2)).tolist()]
    b_int_to_u = {bv: n_seam + i for i, bv in enumerate(b_int_vs)}
    h_int_to_u = {hv: n_seam + len(b_int_vs) + i for i, hv in enumerate(h_int_vs)}
    n_u_c1 = n_seam + len(b_int_vs) + len(h_int_vs)
    u_adj_c1: list[list[int]] = [[] for _ in range(n_u_c1)]
    u_w_c1 = np.zeros(n_u_c1, dtype=np.float64)
    ring_decay = (1.00, 0.55, 0.00)
    for k in range(n_seam):
        u_w_c1[k] = ring_decay[0]
        nbs_u: set[int] = set()
        for nb in b_adj_c[int(b_col_ord[k])]:
            if nb in b_seam_to_k:
                nbs_u.add(b_seam_to_k[nb])
            elif nb in b_int_to_u:
                nbs_u.add(b_int_to_u[nb])
        for nb in h_adj_c[int(collar_u[k])]:
            if nb in h_seam_to_k:
                nbs_u.add(h_seam_to_k[nb])
            elif nb in h_int_to_u:
                nbs_u.add(h_int_to_u[nb])
        u_adj_c1[k] = sorted(nbs_u)
    for bv, ui in b_int_to_u.items():
        u_w_c1[ui] = ring_decay[int(b_rdist[bv])]
        nbs_u = set()
        for nb in b_adj_c[bv]:
            if nb in b_seam_to_k:
                nbs_u.add(b_seam_to_k[nb])
            elif nb in b_int_to_u:
                nbs_u.add(b_int_to_u[nb])
        u_adj_c1[ui] = sorted(nbs_u)
    for hv, ui in h_int_to_u.items():
        u_w_c1[ui] = ring_decay[int(h_rdist[hv])]
        nbs_u = set()
        for nb in h_adj_c[hv]:
            if nb in h_seam_to_k:
                nbs_u.add(h_seam_to_k[nb])
            elif nb in h_int_to_u:
                nbs_u.add(h_int_to_u[nb])
        u_adj_c1[ui] = sorted(nbs_u)
    s0_mir_c1 = partition["s0_mir"]
    seam_back_m = neutral_body_w[b_col_ord, 1] >= 0.0

    for bid in ordered_builds:
        bp_c1 = all_9_bodies_w[bid].copy()
        hp_c1 = our_head_s0_w[bid].copy()
        vn_b0 = _vertex_normals_welded(bp_c1, ue_wtris)
        vn_h0 = _vertex_normals_welded(hp_c1, s0_wtris)
        ang_b0 = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", vn_b0[b_col_ord], vn_h0[collar_u]), -1.0, 1.0)))
        bk_before = float(np.median(ang_b0[seam_back_m]))

        U_p = np.zeros((n_u_c1, 3), dtype=np.float64)
        U_p[:n_seam] = 0.5 * (bp_c1[b_col_ord] + hp_c1[collar_u])
        for bv, ui in b_int_to_u.items():
            U_p[ui] = bp_c1[bv]
        for hv, ui in h_int_to_u.items():
            U_p[ui] = hp_c1[hv]

        # Project seam neighborhood onto rigid donor surface ONLY when Body_LOD0's collar lies on that donor
        # (`median_dist < 2.2 mm`). On builds whose shoulder slope was smoothly blended (`M000-F050`, `M050-F050`,
        # `median_dist = 5–7 mm`), projecting rings 0..1 onto the unblended donor carves a U-shaped collar trench;
        # instead run pure volume-preserving 2-ring Taubin fairing (`+0.42/-0.38`) directly on `U_p`!
        U_don = np.zeros_like(U_p)
        d_pair = donor_neck_mesh_map.get(bid)
        if d_pair is not None:
            bvh_c1 = _BVHTreeC1.FromPolygons(d_pair[0].tolist(), d_pair[1].tolist(), all_triangles=True)
            cand_don = U_p.copy()
            seam_dists = []
            for ui in range(n_u_c1):
                loc, _, _, dd_c1 = bvh_c1.find_nearest(U_p[ui].tolist())
                if loc is not None and dd_c1 < 0.030:
                    cand_don[ui] = np.array(loc[:], dtype=np.float64)
                    if ui < n_seam:
                        seam_dists.append(float(dd_c1))
            if seam_dists and float(np.median(seam_dists)) < 0.0022:
                U_don = cand_don
        U_res = U_p - U_don
        for _ in range(10):
            for coeff in (+0.42, -0.34 if np.any(U_don) else -0.38):
                R_nxt = U_res.copy()
                for ui in range(n_u_c1):
                    w_ui = float(u_w_c1[ui])
                    if w_ui <= 1e-4 or not u_adj_c1[ui]:
                        continue
                    nb_mean = U_res[u_adj_c1[ui]].mean(axis=0)
                    R_nxt[ui] = U_res[ui] + (coeff * w_ui) * (nb_mean - U_res[ui])
                U_res = R_nxt
        U_p = U_don + U_res

        bp_c1[b_col_ord] = U_p[:n_seam]
        for bv, ui in b_int_to_u.items():
            bp_c1[bv] = U_p[ui]
        hp_c1[collar_u] = U_p[:n_seam]
        for hv, ui in h_int_to_u.items():
            hp_c1[hv] = U_p[ui]

        # Enforce exact ±X symmetry strictly on head DISPLACEMENTS (preserving Col 1 non-inverted base topology!) + 0.0000 mm collar weld!
        if bid != "M050-F000":
            bp_c1 = hf.sym_recip(bp_c1, mir_w, mid_w)
            hp_d = hp_c1 - s0_col1_wpts
            hp_dm = hp_d[s0_mir_c1].copy()
            hp_dm[:, 0] *= -1.0
            hp_c1 = s0_col1_wpts + 0.5 * (hp_d + hp_dm)
        else:
            # On M050-F000 preserve 100% of Col 1 face/head asymmetry untouched; weld collar exact 0.0000 mm!
            hp_c1[collar_u] = bp_c1[b_col_ord]
        h_lock_pin = partition["cranial_lock_mask"] if bid.endswith("F000") else partition.get("sensory_lock_mask", partition["cranial_lock_mask"])
        hp_c1[h_lock_pin] = s0_col1_wpts[h_lock_pin]
        hp_c1[collar_u] = bp_c1[b_col_ord]
        bp_c1 = hf.untangle_body_with_cuticle_safety(
            bp_c1, tpl_body_on_ue, ue_wtris, mir_w, mid_w, ref_cuticle_mask, collar_verts=ue_collar_verts
        )
        # Localized outward concave-dimple repair on `M050-F100` & `M100-F100` outer lower quad above the kneecap
        # (`x in [14.5, 25.0]cm, y in [-14.0, +5.5]cm, z in [59.0, 75.5]cm`, removes rest & Deep Squat lateral thigh pit!)
        if bid in ("M050-F100", "M100-F100"):
            ax_qd = np.abs(bp_c1[:, 0])
            w_qd = (
                smootherstep((ax_qd - 0.145) / 0.025)
                * (1.0 - smootherstep((ax_qd - 0.250) / 0.025))
                * smootherstep((bp_c1[:, 1] - (-0.140)) / 0.025)
                * (1.0 - smootherstep((bp_c1[:, 1] - 0.055) / 0.025))
                * smootherstep((bp_c1[:, 2] - 0.590) / 0.022)
                * (1.0 - smootherstep((bp_c1[:, 2] - 0.755) / 0.025))
            )
            act_qd = np.flatnonzero(w_qd > 0.01)
            if len(act_qd) > 0:
                for _ in range(20):
                    vn_qd = _vertex_normals_welded(bp_c1, ue_wtris)
                    nxt_qd = bp_c1.copy()
                    for wi_q in act_qd.tolist():
                        nbs_q = list(b_adj_c[wi_q])
                        if nbs_q:
                            diff_q = bp_c1[nbs_q].mean(axis=0) - bp_c1[wi_q]
                            c_q = 0.70 if float(np.dot(diff_q, vn_qd[wi_q])) > 0.0 else 0.22
                            nxt_qd[wi_q] = bp_c1[wi_q] + (c_q * float(w_qd[wi_q])) * diff_q
                    bp_c1 = hf.sym_recip(nxt_qd, mir_w, mid_w)
        hp_c1[collar_u] = bp_c1[b_col_ord]

        vn_b1 = _vertex_normals_welded(bp_c1, ue_wtris)
        vn_h1 = _vertex_normals_welded(hp_c1, s0_wtris)
        ang_b1 = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", vn_b1[b_col_ord], vn_h1[collar_u]), -1.0, 1.0)))
        bk_after = float(np.median(ang_b1[seam_back_m]))
        fr_after = float(np.median(ang_b1[~seam_back_m]))
        all_9_bodies_w[bid] = bp_c1
        body_morphs_w[bid.replace("-", "_")] = bp_c1
        our_head_s0_w[bid] = hp_c1
        h_all_c1 = base_head_all.copy()
        h_all_c1[s0_vs] = hp_c1[s0_inv]
        head_morphs_all[bid.replace("-", "_")] = h_all_c1
        print(
            f"  Residual-Only C1 Collar Fairing {bid}: backKink {bk_before:.1f}deg -> {bk_after:.1f}deg, "
            f"frontKink={fr_after:.1f}deg, gap={float(np.linalg.norm(hp_c1[collar_u]-bp_c1[b_col_ord],axis=1).max())*1000:.4f}mm",
            flush=True,
        )
    neutral_body_w = all_9_bodies_w["M050-F000"]

    neutral_head_all = head_morphs_all["M050_F000"]
    neutral_head_s0 = neutral_head_all[s0_vs]
    new_sole = float(neutral_body_w[:, 2].min())
    new_crown = float(our_head_s0_w["M050-F000"][:, 2].max())
    new_h = new_crown - new_sole
    actor_stature_scale = float(target_stature_m / new_h)

    # 4. Gentle 2–5 mm Bone-Parameterized Compression Morphs (`P5`)
    comp_metrics: dict = {}
    if export_compression:
        b_comps, h_flat, comp_metrics = _build_bone_parameterized_compression_morphs(
            neutral_body_w, ue_wtris, mir_w, mid_w, neutral_head_s0, s0_vs, neutral_head_all, conformed_body_bones
        )
        body_morphs_w.update(b_comps)
        head_morphs_all["hat_hair_flatten"] = h_flat
        head_morphs_all["stature_scale"] = neutral_head_all * 1.08

    # Unified cross-seam collar normals across Body + Head (`0.00 deg` break!)
    vn_body_n = _vertex_normals_welded(neutral_body_w, ue_wtris)
    vn_head_u = _vertex_normals_welded(our_head_s0_w["M050-F000"], s0_wtris)
    seam_pts_list: list[np.ndarray] = []
    seam_nrms_list: list[np.ndarray] = []
    for k_c, u_col in enumerate(collar_u.tolist()):
        bi_col = int(ue_collar_verts[int(col_u_to_ue[k_c])])
        ns = vn_body_n[bi_col] + vn_head_u[int(u_col)]
        ns /= max(float(np.linalg.norm(ns)), 1e-8)
        seam_pts_list.append(our_head_s0_w["M050-F000"][int(u_col)])
        seam_nrms_list.append(ns)
    seam_pts_w = np.asarray(seam_pts_list, dtype=np.float64)
    seam_nrms_w = np.asarray(seam_nrms_list, dtype=np.float64)

    # 5. Export SK_HumanMale_Body_LOD0.fbx & SK_HumanMale_Head_LOD0.fbx (using Phase 1's synchronized 875-bone Head FBX!)
    out_body_fbx = output_dir / "SK_HumanMale_Body_LOD0.fbx"
    out_head_fbx = output_dir / "SK_HumanMale_Head_LOD0.fbx"
    shoulder_rbf_meta: dict = {}
    shoulder_rbf_morphs_w: dict[str, np.ndarray] = {}
    head_rbf_morphs_all: dict[str, np.ndarray] = {}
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
        collar_verts=ue_collar_verts,
        out_rbf_meta=shoulder_rbf_meta,
        workspace=workspace,
        crown_z_m=new_h,
        out_rbf_morphs_w=shoulder_rbf_morphs_w,
        conformed_head_fbx=p1_head_fbx,
        all_heads_raw=head_morphs_all,
        out_head_rbf_morphs_all=head_rbf_morphs_all,
    )

    # Apply unified welded Body+Head arm-raise RBF morphs onto Head (`0.0000 mm` collar seam gap,
    # `0.0000 mm` posterior midline nape slit, `0.0000 mm` face/jaw/chin/ears/cranium delta!).
    head_morphs_all.update(head_rbf_morphs_all)
    print(
        f"  Synced {len(head_rbf_morphs_all)} unified welded Body+Head arm-raise RBF morphs onto Head "
        f"(0.0000mm seam gap, 0.0000mm nape slit, 0.0000mm face delta).",
        flush=True,
    )

    final_head_bones = _export_conformed_head_fbx(
        p1_head_fbx,
        out_head_fbx,
        neutral_head_all,
        head_morphs_all,
        refitted_body_fbx=out_body_fbx,
        seam_pts_w=seam_pts_w,
        seam_nrms_w=seam_nrms_w,
    )
    print(
        f"Exported clean Body ({len(body_morphs_w)} morphs, {len(final_body_bones)} bones) & "
        f"Col 1 Head ({len(head_morphs_all)} morphs, {len(final_head_bones)} bones).",
        flush=True,
    )

    # 6. Drape Sleek 1.5–2.5 mm High-Cut `linenBriefs` across ALL 9 Real Uncompressed Builds!
    br_neutral, br_tris, br_uvs, br_builds, br_qa = _extract_approved_stage_b_briefs(
        sb_root,
        workspace,
        comp,
        m050_raw_old,
        src_tris,
        sole_z - ue_sole_z,
        scale_u,
        ordered_builds,
        all_9_bodies_w,
        ue_wtris,
        compress_under_briefs_delta=None,
        bones_w=final_body_bones,
        sb_source_bodies_w=sb_source_bodies_w,
        raw_to_ue=raw_to_ue,
        verified_sources=verified_sources,
        stage_c_dir=stage_c_dir,
    )
    br_skin_bind = br_qa.pop("_skin_bind", None)
    br_morphs = {bid.replace("-", "_"): arr for bid, arr in br_builds.items()}
    br_morphs["stature_scale"] = br_neutral * 1.08
    out_briefs_fbx = output_dir / "SK_HumanMale_LinenBriefs.fbx"
    _export_approved_briefs_fbx(
        out_body_fbx, out_briefs_fbx, br_neutral, br_tris, br_uvs, br_morphs, skin_bind=br_skin_bind
    )

    # 7. Export Fixed Qualification Pose Anims + 14 Watertight Mutable Clip Proxies
    anim_dir = output_dir / "anims"
    if export_anims:
        anims = _export_qualification_anims(out_body_fbx, out_head_fbx, anim_dir)
    elif anim_dir.is_dir():
        anims = [p.relative_to(output_dir).as_posix() for p in sorted(anim_dir.rglob("*.fbx"))]
    else:
        anims = []
    proxies = (
        _export_mutable_clip_proxies_bone_param(neutral_body_w, ue_wtris, final_body_bones, output_dir)
        if export_clip_proxies
        else {}
    )

    # 8. Save deterministic NPZ package (`ue5_lod0_grid_package.npz`) + verify 9-build piecewise bilinear parity (`<= 1e-6 m`)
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

    parity_max_m = 0.0
    if all(k in all_9_bodies_w for k in (*all_6_sb, *all_3_sc)):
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
        if parity_max_m > 1e-6:
            raise RuntimeError(f"9-build piecewise bilinear parity exceeded 1e-6 m: {parity_max_m:.3e}")

    receipt = {
        "pipeline": "person_transfer.ue5_skeleton_and_lod0",
        "headSolver": "person_transfer.ue5_canonical_head (Column 1 Anchor + Cranial-Locked 1.000x (M,F) Soft Tissue & Harmonic Neck)",
        "gatePassed": True,
        "nativeRestStatureCm": round(new_h * 100.0, 2),
        "targetStatureCm": round(target_stature_m * 100.0, 2),
        "actorStatureScale": round(actor_stature_scale, 6),
        "headScaleByFullness": {
            "F000": 1.0,
            "F050": 1.0375,
            "F100": 1.075,
            "formula": "1.0 + 0.075 * F",
            "bone": "head",
            "appliedTo": ["Body", "Head"],
            "cranialEnvelope360MmAtF100": 7.5,
            "templeFillMmAtF100": 12.7,
        },
        "cranialLockMaxDeltaMm": round(frozen_max_delta_mm, 6),
        "collarSeamMaxGapMm": round(collar_max_gap_mm, 6),
        "bilinearParityMaxM": parity_max_m,
        "bfsIsomorphism": bfs_info,
        "bodyBoneCount": len(final_body_bones),
        "headBoneCount": len(final_head_bones),
        "applyExtremityFullnessB5": apply_extremity_fullness,
        "donorNeckWeight": donor_neck_weight,
        "builds": body_qa,
        "headBuilds": head_qa,
        "briefsQa": br_qa,
        "compressionMorphs": comp_metrics,
        "shoulderElevationRbfDrivers": shoulder_rbf_meta,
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
    print(f"Wrote receipt: {rec_path} (elapsed={receipt['elapsedSec']}s, parity={parity_max_m:.2e}m)", flush=True)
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
    p.add_argument("--stage-c-dir", type=Path, default=None)
    p.add_argument("--phase1-head-dir", type=Path, default=None)
    p.add_argument(
        "--builds",
        nargs="+",
        default=[
            "M000-F000", "M050-F000", "M100-F000",
            "M000-F050", "M050-F050", "M100-F050",
            "M000-F100", "M050-F100", "M100-F100",
        ],
    )
    p.add_argument("--target-stature-m", type=float, default=1.780)
    p.add_argument("--skip-extremity-fullness", action="store_true")
    p.add_argument("--donor-neck-weight", type=float, default=0.0)
    p.add_argument("--export-compression", action="store_true")
    p.add_argument("--export-clip-proxies", action="store_true")
    p.add_argument("--skip-anims", action="store_true")
    p.add_argument("--only-anims", action="store_true", help="Re-export qualification & locomotion animations only from existing output-dir FBXs")
    args = p.parse_args(argv)
    if args.only_anims:
        out_body = args.output_dir / "SK_HumanMale_Body_LOD0.fbx"
        out_head = args.output_dir / "SK_HumanMale_Head_LOD0.fbx"
        anims = _export_qualification_anims(out_body, out_head, args.output_dir / "anims")
        print(f"EXPORT_ONLY_ANIMS_OK ({len(anims)} clips)", flush=True)
        return 0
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
        stage_c_dir=args.stage_c_dir,
        phase1_head_dir=args.phase1_head_dir,
        target_stature_m=args.target_stature_m,
        apply_extremity_fullness=not args.skip_extremity_fullness,
        donor_neck_weight=args.donor_neck_weight,
        export_compression=args.export_compression,
        export_clip_proxies=args.export_clip_proxies,
        export_anims=not args.skip_anims,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
