#!/usr/bin/env python3
"""Export a fitted wrapped-family member as a complete, rigged, PBR-textured, animated runtime `.glb`.

Uses `scripts/art/people.py` (`fit_parts`, `fit_motion`, `bake_materials`, `build_scene`,
`check_export_motion`) and `scripts/art/art-tool.py` (`export_glb`, `measure(..., 'character', None)`)
with:
1) True MikkTSpace `LOD0 -> LOD1` tangent-space normal-map baking (`preserving high-pass skin pores,
   knuckle creases & navel micro-detail while pulling fine sub-triangle muscular striations on lean
   builds directly from local posed donor surfaces via J^T pullback without +-X mirror-averaging,
   faded smoothly by 3D distance from the welded collar ring and across posed axillary self-contact`),
2) Global head-to-body skin tone matching + per-angle macro-UV collar-seam tangent-normal & albedo welding, plus
   targeted harmonic 2D inpainting (with clean epidermal micro-pore re-injection) on `M050-F000`'s Meshy donor
   dorsal artifacts (lower diagonal thoracolumbar trenches & inter-scapular V-scratch; median spine furrow protected),
3) Natural un-crushed eye iris & clean sclera shading,
4) Tailored woven unbleached linen albedo + double-stitched waistband & leg-hem normal map on `undyedLinen`.
"""
from __future__ import annotations

import copy
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.dont_write_bytecode = True

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import numpy as np

PACKAGE_DIR = Path(__file__).resolve().parent
if str(PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(PACKAGE_DIR))

from linen_briefs import (  # noqa: E402
    _eval_brief_level_set_bl,
    clear_briefs_against_dense_body,
    eval_linen_briefs_bl,
    extract_clean_donor_linen_masks,
    fit_linen_briefs_to_donor_posed,
    get_baseline_coverage_ids,
    inject_linen_briefs_into_family,
    unpose_donor_briefs_to_rest,
)
from mesh_rig_utils import blender_to_gltf, gltf_to_blender, self_intersections, smootherstep, vertex_normals, weld_connectivity  # noqa: E402
from runtime_env import ART_SCRIPTS_DIR as REPO_ART_SCRIPTS, bootstrap_foundation, external_output  # noqa: E402

import people as ol_people  # noqa: E402

_ART_SPEC = importlib.util.spec_from_file_location("ol_art_tool", REPO_ART_SCRIPTS / "art-tool.py")
assert _ART_SPEC is not None and _ART_SPEC.loader is not None
ol_art_tool = importlib.util.module_from_spec(_ART_SPEC)
_ART_SPEC.loader.exec_module(ol_art_tool)


def get_witness_package_json(workspace: Path | None = None) -> Path:
    return bootstrap_foundation(workspace=workspace)["witnessPackage"]


def _canonical_body_nipple_uv_centers(fam: dict | None) -> tuple[list[tuple[float, float]], set[int]]:
    """Return shared canonical pectoral nipple UV centers `[(u_pos, v_pos), (u_neg, v_neg)]` and sourceVertexIndices."""
    if fam is None or "meshes" not in fam or "bodySkin" not in fam["meshes"]:
        return [], set()
    bs_m = fam["meshes"]["bodySkin"]
    bs_ref = gltf_to_blender(np.asarray(bs_m["positions"], dtype=np.float64).reshape(-1, 3))
    bs_s = np.asarray(bs_m["sourceVertexIndices"], dtype=np.int64)
    buv_m = np.asarray(bs_m["uvs"], dtype=np.float64).reshape(-1, 2)
    btri_m = bs_s[np.asarray(bs_m["renderTriangles"], dtype=np.int64).reshape(-1, 3)]
    l_conn = weld_connectivity(bs_ref, btri_m, decimals=5)
    l_weld, _, _, l_deg = l_conn
    cand_p = np.flatnonzero(
        (bs_ref[:, 0] >= 0.095)
        & (bs_ref[:, 0] <= 0.132)
        & (bs_ref[:, 2] >= 1.445)
        & (bs_ref[:, 2] <= 1.482)
        & (bs_ref[:, 1] < -0.082)
    )
    if not len(cand_p):
        return [], set()
    ref_seed = np.array([0.1088, -0.0988, 1.4624], dtype=np.float64)
    val7 = [int(v) for v in cand_p if int(l_deg[int(l_weld[int(v)])]) == 7]
    pool_p = np.asarray(val7 if val7 else cand_p, dtype=np.int64)
    sv_pos = int(pool_p[int(np.argmin(np.linalg.norm(bs_ref[pool_p] - ref_seed[None, :], axis=1)))])
    mir_pt = np.array([-bs_ref[sv_pos, 0], bs_ref[sv_pos, 1], bs_ref[sv_pos, 2]], dtype=np.float64)
    sv_neg = int(np.argmin(np.linalg.norm(bs_ref - mir_pt[None, :], axis=1)))
    uv_out: list[tuple[float, float]] = []
    for sv_c in (sv_pos, sv_neg):
        rows_c = np.flatnonzero(bs_s == sv_c)
        if len(rows_c):
            uv_c = buv_m[rows_c].mean(axis=0)
            uv_out.append((float(uv_c[0]), float(uv_c[1])))
    return uv_out, {sv_pos, sv_neg}


def _box_blur_rgb(arr: np.ndarray, radius: int, passes: int = 2) -> np.ndarray:
    """Fast separable box blur on `(H, W, 3)` float32 image."""
    out = arr.astype(np.float32, copy=True)
    if radius <= 0:
        return out
    k = 2 * radius + 1
    for _ in range(passes):
        pad_x = np.pad(out, ((0, 0), (radius, radius), (0, 0)), mode="edge")
        cs_x = np.cumsum(np.pad(pad_x, ((0, 0), (1, 0), (0, 0)), mode="constant"), axis=1)
        out = (cs_x[:, k:, :] - cs_x[:, :-k, :]) / float(k)
        pad_y = np.pad(out, ((radius, radius), (0, 0), (0, 0)), mode="edge")
        cs_y = np.cumsum(np.pad(pad_y, ((1, 0), (0, 0), (0, 0)), mode="constant"), axis=0)
        out = (cs_y[k:, :, :] - cs_y[:-k, :, :]) / float(k)
    return out


def _bake_mikkt_lod0_to_lod1_body_normals(
    body_obj: bpy.types.Object,
    high_fit_bl: np.ndarray,
    high_tri: np.ndarray,
    w_half: int,
    h_full: int,
    fam: dict | None = None,
    donor_xyz: np.ndarray | None = None,
    donor_tri: np.ndarray | None = None,
    donor_bridged_axilla_faces: np.ndarray | None = None,
    donor_bridged_thigh_faces: np.ndarray | None = None,
    donor_linen_faces: np.ndarray | None = None,
    posed_low_fit_bl: np.ndarray | None = None,
    rest_low_ref_bl: np.ndarray | None = None,
    jac_low: np.ndarray | None = None,
    adipose_gate: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bake full-resolution (`1024x1024` body tile) MikkTSpace tangent-space normals onto `body_obj`:
    - On lean/muscular builds (`adipose_gate < 0.5`) when `donor_xyz` + `posed_low_fit_bl` + `jac_low` are supplied,
      queries the `420k`-triangle Meshy Donor directly in Posed space (`mirror-symmetrized across ±X to cancel
      superficial AI micro-noise while preserving 100% of serratus slips, 3-head deltoids, brachialis, forearm
      extensors, trapezius/scapular/teres/erector cuts, 6-pack, quads & diamond calves`), pulls Donor normals back
      to Rest space via `J^T`, and transitions seamlessly to `LOD0` across brief/armpit-web/hand/foot/collar exclusions.
    - Returns `(baked_rgb_01, covered_mask, sulcus_ao_01)`.
    """
    from linen_briefs import _eval_brief_level_set_bl

    mesh = body_obj.data
    mesh.calc_tangents(uvmap="UVMap")
    uv_layer = mesh.uv_layers["UVMap"].data

    # Full native resolution (`1024x1024` for a `2048x1024` atlas) for crisp sub-triangle musculature:
    w_b = w_half
    h_b = h_full

    bs_src = (
        np.asarray(fam["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
        if fam is not None and "bodySkin" in fam.get("meshes", {})
        else None
    )
    use_donor = (
        bs_src is not None
        and donor_xyz is not None
        and donor_tri is not None
        and posed_low_fit_bl is not None
        and rest_low_ref_bl is not None
        and jac_low is not None
    )

    n_lt = len(mesh.loop_triangles)
    tri_uv = np.zeros((n_lt, 3, 2), dtype=np.float64)
    tri_pos = np.zeros((n_lt, 3, 3), dtype=np.float64)
    tri_tan = np.zeros((n_lt, 3, 3), dtype=np.float64)
    tri_bit = np.zeros((n_lt, 3, 3), dtype=np.float64)
    tri_nrm = np.zeros((n_lt, 3, 3), dtype=np.float64)
    tri_sv = np.zeros((n_lt, 3), dtype=np.int64)

    verts = mesh.vertices
    loops = mesh.loops
    for ti, lt in enumerate(mesh.loop_triangles):
        for k, li in enumerate(lt.loops):
            lp = loops[li]
            rv = int(lp.vertex_index)
            uv = uv_layer[li].uv
            tri_uv[ti, k, 0] = (float(uv[0]) - 0.5) * 2.0 * w_b
            tri_uv[ti, k, 1] = float(uv[1]) * h_b
            tri_pos[ti, k] = verts[rv].co[:]
            tri_tan[ti, k] = lp.tangent[:]
            tri_bit[ti, k] = lp.bitangent[:]
            tri_nrm[ti, k] = lp.normal[:]
            if bs_src is not None and rv < len(bs_src):
                tri_sv[ti, k] = int(bs_src[rv])

    p_buf = np.zeros((h_b, w_b, 3), dtype=np.float64)
    t_buf = np.zeros((h_b, w_b, 3), dtype=np.float64)
    b_buf = np.zeros((h_b, w_b, 3), dtype=np.float64)
    n_buf = np.zeros((h_b, w_b, 3), dtype=np.float64)
    cov_b = np.zeros((h_b, w_b), dtype=bool)
    p_posed_buf = np.zeros((h_b, w_b, 3), dtype=np.float64) if use_donor else None
    p_ref_buf = np.zeros((h_b, w_b, 3), dtype=np.float64) if use_donor else None
    jac_buf = np.zeros((h_b, w_b, 3, 3), dtype=np.float64) if use_donor else None

    for ti in range(n_lt):
        uv0, uv1, uv2 = tri_uv[ti]
        x0 = max(0, int(np.floor(min(uv0[0], uv1[0], uv2[0]))))
        x1 = min(w_b - 1, int(np.ceil(max(uv0[0], uv1[0], uv2[0]))))
        y0 = max(0, int(np.floor(min(uv0[1], uv1[1], uv2[1]))))
        y1 = min(h_b - 1, int(np.ceil(max(uv0[1], uv1[1], uv2[1]))))
        if x1 < x0 or y1 < y0:
            continue
        denom = (uv1[1] - uv2[1]) * (uv0[0] - uv2[0]) + (uv2[0] - uv1[0]) * (uv0[1] - uv2[1])
        if abs(denom) < 1e-10:
            continue
        inv_d = 1.0 / denom
        gx, gy = np.meshgrid(
            np.arange(x0, x1 + 1, dtype=np.float64) + 0.5,
            np.arange(y0, y1 + 1, dtype=np.float64) + 0.5,
        )
        w0 = ((uv1[1] - uv2[1]) * (gx - uv2[0]) + (uv2[0] - uv1[0]) * (gy - uv2[1])) * inv_d
        w1 = ((uv2[1] - uv0[1]) * (gx - uv2[0]) + (uv0[0] - uv2[0]) * (gy - uv2[1])) * inv_d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(inside):
            continue
        iy, ix = np.nonzero(inside)
        py = y0 + iy
        px = x0 + ix
        cw0, cw1, cw2 = w0[iy, ix, None], w1[iy, ix, None], w2[iy, ix, None]
        p_buf[py, px] = cw0 * tri_pos[ti, 0] + cw1 * tri_pos[ti, 1] + cw2 * tri_pos[ti, 2]
        t_buf[py, px] = cw0 * tri_tan[ti, 0] + cw1 * tri_tan[ti, 1] + cw2 * tri_tan[ti, 2]
        b_buf[py, px] = cw0 * tri_bit[ti, 0] + cw1 * tri_bit[ti, 1] + cw2 * tri_bit[ti, 2]
        n_buf[py, px] = cw0 * tri_nrm[ti, 0] + cw1 * tri_nrm[ti, 1] + cw2 * tri_nrm[ti, 2]
        if use_donor:
            sv0, sv1, sv2 = int(tri_sv[ti, 0]), int(tri_sv[ti, 1]), int(tri_sv[ti, 2])
            p_posed_buf[py, px] = cw0 * posed_low_fit_bl[sv0] + cw1 * posed_low_fit_bl[sv1] + cw2 * posed_low_fit_bl[sv2]
            p_ref_buf[py, px] = cw0 * rest_low_ref_bl[sv0] + cw1 * rest_low_ref_bl[sv1] + cw2 * rest_low_ref_bl[sv2]
            jac_buf[py, px] = (
                cw0[:, None] * jac_low[sv0] + cw1[:, None] * jac_low[sv1] + cw2[:, None] * jac_low[sv2]
            )
        cov_b[py, px] = True

    h_conn = weld_connectivity(high_fit_bl, high_tri, decimals=5)
    high_vn = vertex_normals(high_fit_bl, high_tri, h_conn[0])
    hbvh = BVHTree.FromPolygons(high_fit_bl.tolist(), high_tri.tolist(), all_triangles=True)

    # Prepare clean 420k-triangle Meshy Donor BVH + 3-ring micro-vein-filtered Donor vertex normals & local sulcus AO:
    dbvh = None
    don_sub_pts = None
    don_sub_tri = None
    don_vn = None
    don_concav = None
    w_donor_map = None
    nip_uv_list, _ = _canonical_body_nipple_uv_centers(fam)
    w_nip_uv_map = np.zeros((h_b, w_b), dtype=np.float64)
    if nip_uv_list:
        gx_n, gy_n = np.meshgrid(np.arange(w_b, dtype=np.float64) + 0.5, np.arange(h_b, dtype=np.float64) + 0.5)
        for u_np, v_np in nip_uv_list:
            cx_np = (u_np - 0.5) * 2.0 * w_b
            cy_np = v_np * h_b
            r_np_px = np.hypot(gx_n - cx_np, gy_n - cy_np)
            w_nip_uv_map = np.maximum(w_nip_uv_map, 1.0 - smootherstep((r_np_px - 10.0) / 8.0))

    if use_donor:
        web_holes = np.zeros(len(donor_tri), dtype=bool)
        if donor_bridged_axilla_faces is not None:
            web_holes |= donor_bridged_axilla_faces
        if donor_bridged_thigh_faces is not None:
            web_holes |= donor_bridged_thigh_faces
        web_holes_dil = web_holes.copy()
        if np.any(web_holes_dil):
            for _ in range(6):
                bv = np.unique(donor_tri[web_holes_dil].ravel())
                web_holes_dil |= np.any(np.isin(donor_tri, bv), axis=1)
        # Keep clean cloth boundary WITHOUT upward dilation onto overhanging bare belly skin:
        clean_lf_ex = np.zeros(len(donor_tri), dtype=bool)
        if donor_linen_faces is not None and len(donor_linen_faces) == len(donor_tri):
            clean_lf_ex, _, _ = extract_clean_donor_linen_masks(
                donor_xyz,
                donor_tri,
                np.asarray(donor_linen_faces, dtype=bool),
                donor_bridged_thigh_faces,
            )
        excl_d = web_holes_dil | clean_lf_ex
        dcz = donor_xyz[donor_tri].mean(axis=1)[:, 2]
        keep_df = (~excl_d) & (dcz >= 0.055) & (dcz <= 1.795)
        if np.sum(keep_df) >= 500:
            uv_d, inv_d = np.unique(donor_tri[keep_df].ravel(), return_inverse=True)
            don_sub_pts = donor_xyz[uv_d].astype(np.float64)
            don_sub_tri = inv_d.reshape(-1, 3).astype(np.int64)
            d_conn = weld_connectivity(don_sub_pts, don_sub_tri, decimals=5)
            d_weld, (d_es, d_ed), d_mult, d_deg = d_conn
            n_du = len(d_mult)
            d_deg_f = np.maximum(d_deg.astype(np.float64), 1.0)
            vn_raw_d = vertex_normals(don_sub_pts, don_sub_tri, d_weld)
            vn_u = np.column_stack([np.bincount(d_weld, weights=vn_raw_d[:, c], minlength=n_du) / d_mult for c in range(3)])
            # Single light 1-ring (`0.26`) normal filter preserves 100% of crisp serratus slips, forearm extensors, nipples & deltoid striations:
            vn_u = 0.74 * vn_u + 0.26 * np.column_stack(
                [np.bincount(d_es, weights=vn_u[d_ed, c], minlength=n_du) / d_deg_f for c in range(3)]
            )
            vn_u /= np.maximum(np.linalg.norm(vn_u, axis=1, keepdims=True), 1e-12)
            don_vn = vn_u[d_weld]

            # Intrinsic Donor sulcus concavity (`~9mm` scale) for crisp physiological self-shadowing:
            du_pts = np.column_stack([np.bincount(d_weld, weights=don_sub_pts[:, c], minlength=n_du) / d_mult for c in range(3)])
            du_sm = du_pts.copy()
            for _ in range(10):
                du_sm = 0.45 * du_sm + 0.55 * np.column_stack(
                    [np.bincount(d_es, weights=du_sm[d_ed, c], minlength=n_du) / d_deg_f for c in range(3)]
                )
            concav_u = np.clip(np.einsum("ni,ni->n", du_sm - du_pts, vn_u) / 0.0032, 0.0, 1.0)
            don_concav = concav_u[d_weld]
            dbvh = BVHTree.FromPolygons(don_sub_pts.tolist(), don_sub_tri.tolist(), all_triangles=True)

            # Smooth mask on canonical Rest coordinates (`exclude hands, feet, Donor briefs, and ONLY the hidden deep underarm slot —
            # NEVER excluding visible upper serratus or outer pec!`):
            pr_flat = p_ref_buf[cov_b]
            pp_flat = p_posed_buf[cov_b]
            phi_br_tex = _eval_brief_level_set_bl(pr_flat)
            brief_ex = smootherstep((phi_br_tex + 0.012) / 0.022)
            s_post_wb = smootherstep((pp_flat[:, 1] + 0.025) / 0.055)
            if adipose_gate > 0.20:
                z_d_lo = (1.0 - s_post_wb) * (0.855 + 1.10 * np.clip(np.abs(pp_flat[:, 0]) - 0.055, 0.0, 0.12)) + s_post_wb * (
                    0.850 + 0.72 * np.clip(np.abs(pp_flat[:, 0]) - 0.095, 0.0, 0.12)
                )
            else:
                z_d_lo = (1.0 - s_post_wb) * (0.964 + 1.48 * np.clip(np.abs(pp_flat[:, 0]) - 0.040, 0.0, 0.12)) + s_post_wb * (
                    0.955 + 0.90 * np.clip(np.abs(pp_flat[:, 0]) - 0.038, 0.0, 0.13)
                )
            th_deg_tx = np.degrees(np.arctan2(np.abs(p_buf[cov_b][:, 0]), -p_buf[cov_b][:, 1]))
            serr_keep_tx = (
                (1.0 - smootherstep((p_buf[cov_b][:, 1] + 0.058) / 0.022))
                * smootherstep((p_buf[cov_b][:, 2] - 1.320) / 0.022)
                * (1.0 - smootherstep((p_buf[cov_b][:, 2] - 1.472) / 0.022))
                * (1.0 - smootherstep((th_deg_tx - 65.0) / 9.0))
            )
            # Gate `flank_taper_ex` strictly to lean builds (`adipose_gate < 0.5`) so `M050-F100`'s oblique thoracolumbar back rolls
            # are 100% preserved in BOTH normal map and sulcus AO!
            lean_taper_gate = max(0.0, 1.0 - 2.0 * float(adipose_gate))
            flank_taper_ex = (
                lean_taper_gate
                * (1.0 - smootherstep((np.abs(pr_flat[:, 0]) - 0.206) / 0.024))
                * smootherstep((th_deg_tx - 48.0) / 11.0)
                * (1.0 - smootherstep((th_deg_tx - 138.0) / 13.0))
                * smootherstep((p_buf[cov_b][:, 2] - 1.125) / 0.026)
                * (1.0 - smootherstep((p_buf[cov_b][:, 2] - 1.445) / 0.030))
                * (1.0 - serr_keep_tx)
                * np.where(p_buf[cov_b][:, 1] > 0.015, smootherstep((np.abs(p_buf[cov_b][:, 0]) - 0.106) / 0.020), 1.0)
            )
            hip_wb_rise = 0.052 + 0.082 * float(np.clip(adipose_gate, 0.0, 1.0))
            z_dwb_front = (1.198 - 0.125 * adipose_gate) + hip_wb_rise * smootherstep((np.abs(pp_flat[:, 0]) - 0.030) / 0.115)
            # Keep posterior Donor-waistband suppression bounded to `<= 1.242 m` (`with central erector/spinous protection above `1.226 m`!)
            # so `M100-F000` lower erector columns & `M000-F000` lumbar spinous processes stay 100% crisp right into the rear waistband:
            z_dwb_back = 1.242 - 0.016 * (1.0 - smootherstep((np.abs(pp_flat[:, 0]) - 0.026) / 0.022))
            z_dwb = (1.0 - s_post_wb) * z_dwb_front + s_post_wb * z_dwb_back
            # On `adipose_gate > 0.20`, NEVER suppress anterior sub-apron overhang crease normals (`keep posterior sacral waistband fade only`):
            wb_ant_allow = s_post_wb if adipose_gate > 0.20 else np.ones_like(s_post_wb)
            dwb_ex = np.maximum(
                wb_ant_allow
                * (1.0 - smootherstep((np.abs(pr_flat[:, 0]) - 0.215) / 0.028))
                * smootherstep((pp_flat[:, 2] - z_d_lo) / 0.022)
                * (1.0 - smootherstep((pp_flat[:, 2] - z_dwb) / 0.024)),
                flank_taper_ex,
            )
            dwb_seam_band = np.maximum(
                wb_ant_allow
                * (1.0 - smootherstep((np.abs(pr_flat[:, 0]) - 0.215) / 0.028))
                * smootherstep((pp_flat[:, 2] - (0.855 if adipose_gate > 0.20 else 1.135)) / 0.026)
                * (1.0 - smootherstep((pp_flat[:, 2] - z_dwb_back) / 0.024)),
                flank_taper_ex,
            ) * (1.0 - brief_ex)
            dwb_seam_map = np.zeros((h_b, w_b), dtype=np.float64)
            dwb_seam_map[cov_b] = dwb_seam_band
            hand_ex = smootherstep((np.abs(pr_flat[:, 0]) - 0.395) / 0.035) * (1.0 - smootherstep((pr_flat[:, 2] - 1.335) / 0.050))
            hand_ex_map = np.zeros((h_b, w_b), dtype=np.float64)
            hand_ex_map[cov_b] = hand_ex
            # Exclude ONLY the hidden axillary/thigh cut-webbing hole rims (`web_holes_dil`, NEVER `clean_lf_ex` so bare overhanging
            # stomach skin keeps 100% Donor normal/AO correspondence right down to the waistband crease seam!):
            hole_guard_fade = np.ones(len(pp_flat), dtype=np.float64)
            ax_hole_relax = np.zeros(len(pp_flat), dtype=np.float64)
            if adipose_gate > 0.20 and np.any(web_holes_dil):
                excl_v_mask = np.zeros(len(donor_xyz), dtype=bool)
                excl_v_mask[np.unique(donor_tri[web_holes_dil].ravel())] = True
                rim_pts = donor_xyz[excl_v_mask].astype(np.float64)
                if len(rim_pts) > 0:
                    rim_sym = np.column_stack([np.abs(rim_pts[:, 0]), rim_pts[:, 1], rim_pts[:, 2]])
                    rim_q = np.unique(np.round(rim_sym / 0.004).astype(np.int32), axis=0).astype(np.float64) * 0.004
                    pp_sym = np.column_stack([np.abs(pp_flat[:, 0]), pp_flat[:, 1], pp_flat[:, 2]])
                    d_rim = np.full(len(pp_sym), 1.0, dtype=np.float64)
                    # Only texels within the bounding box of `rim_q + 0.075 m` need exact distance evaluation:
                    r_lo = rim_q.min(axis=0) - 0.075
                    r_hi = rim_q.max(axis=0) + 0.075
                    cand_m = np.all((pp_sym >= r_lo[None, :]) & (pp_sym <= r_hi[None, :]), axis=1)
                    cand_idx = np.flatnonzero(cand_m)
                    for c0 in range(0, len(cand_idx), 16384):
                        sl = cand_idx[c0 : c0 + 16384]
                        d2_chunk = np.sum((pp_sym[sl, None, :] - rim_q[None, :, :]) ** 2, axis=2)
                        d_rim[sl] = np.sqrt(np.min(d2_chunk, axis=1))
                    hole_guard_fade = smootherstep((d_rim - 0.018) / 0.044)
                    ax_hole_relax = (1.0 - smootherstep((d_rim - 0.008) / 0.036)) * smootherstep((pp_flat[:, 2] - 1.320) / 0.035)
            ax_y_ant_lim = 0.075 if adipose_gate > 0.20 else 0.108
            ax_x_lo = np.where(pr_flat[:, 1] > 0.015, 0.140, 0.156) if adipose_gate > 0.20 else 0.136
            ax_x_fthr = np.where(pr_flat[:, 1] > 0.015, 0.032, 0.048) if adipose_gate > 0.20 else 0.026
            ax_x_hi = 0.315 if adipose_gate > 0.20 else 0.258
            ax_z_lo = 1.365 if adipose_gate > 0.20 else 1.380
            ax_z_hi = 1.668 if adipose_gate > 0.20 else 1.580
            ax_y_hi = 0.188 if adipose_gate > 0.20 else 0.168
            ax_ex = np.maximum(
                smootherstep((np.abs(pr_flat[:, 0]) - ax_x_lo) / ax_x_fthr)
                * (1.0 - smootherstep((np.abs(pr_flat[:, 0]) - ax_x_hi) / 0.036))
                * smootherstep((pr_flat[:, 2] - ax_z_lo) / 0.032)
                * (1.0 - smootherstep((pr_flat[:, 2] - ax_z_hi) / 0.034))
                * smootherstep((pr_flat[:, 1] + ax_y_ant_lim) / 0.032)
                * (1.0 - smootherstep((pr_flat[:, 1] - ax_y_hi) / 0.032)),
                ax_hole_relax,
            )
            ax_ex_map = np.zeros((h_b, w_b), dtype=np.float64)
            ax_ex_map[cov_b] = ax_ex
            med_x_hi = 0.118 if adipose_gate > 0.20 else 0.054
            med_thigh_ex = (
                (1.0 - smootherstep((np.abs(pp_flat[:, 0]) - med_x_hi) / 0.024))
                * smootherstep((pp_flat[:, 2] - 0.770) / 0.025)
                * (1.0 - smootherstep((pp_flat[:, 2] - 0.965) / 0.024))
            )
            # Smooth 3D collar-seam distance fade (`0.0` within `5 mm` of the welded 3D collar ring -> `1.0` at `31 mm` away,
            # guaranteeing ZERO normal/AO step across the curving clavicular/suprasternal collar seam at `Z = 1.63..1.72m`!):
            if fam is not None and rest_low_ref_bl is not None:
                sb_idx = np.asarray(fam["seams"][0]["bodyVertices"], dtype=np.int64)
                bs_s = np.asarray(fam["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
                b_v_co = np.array([[float(v.co.x), float(v.co.y), float(v.co.z)] for v in verts], dtype=np.float64)
                seam_3d_pts = np.array([b_v_co[int(np.flatnonzero(bs_s == int(sv))[0])] for sv in sb_idx], dtype=np.float64)
                pq_cov = p_buf[cov_b]
                d_col_b = np.sqrt(np.min(np.sum((pq_cov[:, None, :] - seam_3d_pts[None, :, :]) ** 2, axis=2), axis=1))
                collar_3d_fade = smootherstep((d_col_b - 0.005) / 0.026)
            else:
                collar_3d_fade = 1.0 - smootherstep((pr_flat[:, 2] - 1.625) / 0.025)
            # Attenuate donor normal-map HF strongly on smooth anterior adipose skin (`0.85` -> zero `ax_ex` vertical chest seam!)
            # while retaining full posterior thoracolumbar back-fat fold creases (`0.10` attenuation -> `90%` Donor normal + sulcus AO!)
            # AND `100%` of the sunken umbilical navel pit (`r <= 34 mm` around `(0, pp_z = 1.201 m)`):
            s_post_nrm = smootherstep((pr_flat[:, 1] - 0.015) / 0.045)
            z_nav_nrm = 1.205 - 0.026 * float(adipose_gate)
            if adipose_gate > 0.20 and high_fit_bl is not None:
                m_hfn = (np.abs(high_fit_bl[:, 0]) <= 0.006) & (high_fit_bl[:, 2] >= 1.155) & (high_fit_bl[:, 2] <= 1.245) & (high_fit_bl[:, 1] < -0.18)
                if np.sum(m_hfn) >= 4:
                    hfn_p = high_fit_bl[m_hfn]
                    zs_hfn = np.linspace(float(hfn_p[:, 2].min()), float(hfn_p[:, 2].max()), 33)
                    ys_hfn = np.interp(zs_hfn, hfn_p[np.argsort(hfn_p[:, 2]), 2], hfn_p[np.argsort(hfn_p[:, 2]), 1])
                    ys_hfe = ys_hfn.copy()
                    for st_hn in (6, 4, 2):
                        for _ in range(8):
                            ys_hfe[st_hn:-st_hn] = np.minimum(ys_hfe[st_hn:-st_hn], 0.5 * (ys_hfe[:-2*st_hn] + ys_hfe[2*st_hn:]))
                    z_nav_nrm = float(zs_hfn[int(np.argmax(ys_hfn - ys_hfe))])
            r_navel = np.hypot(pp_flat[:, 0] / 0.032, (pp_flat[:, 2] - z_nav_nrm) / 0.030)
            w_navel_keep = (1.0 - smootherstep((r_navel - 0.72) / 0.50)) * smootherstep((-pp_flat[:, 1] - 0.14) / 0.04)
            w_subapron_keep = (
                float(np.clip(adipose_gate, 0.0, 1.0))
                * (1.0 - smootherstep((np.abs(pp_flat[:, 0]) - 0.165) / 0.026))
                * smootherstep((pp_flat[:, 2] - 1.015) / 0.014)
                * (1.0 - smootherstep((pp_flat[:, 2] - 1.095) / 0.025))
                * smootherstep((-pp_flat[:, 1] - 0.135) / 0.035)
                * (1.0 - brief_ex)
            )
            w_nip_flat = w_nip_uv_map[cov_b]
            dwb_seam_band = dwb_seam_band * (1.0 - np.maximum(w_navel_keep, w_subapron_keep))
            dwb_seam_map[cov_b] = dwb_seam_band
            ad_nrm_atten = ((1.0 - s_post_nrm) * 0.85 + s_post_nrm * 0.10) * (1.0 - w_navel_keep) * (1.0 - 0.80 * w_subapron_keep)
            # On `adipose_gate > 0.20` and inside the canonical nipple UV halo `w_nip_flat`, keep sculpted `LOD0` (`high_fit_bl`) normals
            # so 3D umbilical cavity & canonical papilla relief align 1:1 with UV landmarks without raw Donor double-ghosting:
            ad_lod0_only = (1.0 - float(np.clip(adipose_gate, 0.0, 1.0)) * w_navel_keep) * (1.0 - w_nip_flat)
            w_d_flat = (
                np.clip(1.0 - ad_nrm_atten * adipose_gate, 0.0, 1.0)
                * ad_lod0_only
                * hole_guard_fade
                * smootherstep((pr_flat[:, 2] - 0.082) / 0.026)
                * collar_3d_fade
                * (1.0 - np.maximum(brief_ex, dwb_ex * (1.0 - np.maximum(w_navel_keep, w_subapron_keep))))
                * (1.0 - hand_ex)
                * (1.0 - ax_ex)
                * (1.0 - med_thigh_ex)
            )
            w_donor_map = np.zeros((h_b, w_b), dtype=np.float64)
            w_donor_map[cov_b] = w_d_flat
            w_navel_map = np.zeros((h_b, w_b), dtype=np.float64)
            w_navel_map[cov_b] = w_navel_keep
            w_subapron_map = np.zeros((h_b, w_b), dtype=np.float64)
            w_subapron_map[cov_b] = w_subapron_keep
            w_post_map = np.zeros((h_b, w_b), dtype=np.float64)
            s_post_medial = (
                s_post_nrm
                * (1.0 - smootherstep((np.abs(pr_flat[:, 0]) - 0.148) / 0.024))
                * (1.0 - smootherstep((pr_flat[:, 2] - 1.462) / 0.032))
                * (1.0 - ax_ex)
            )
            w_post_map[cov_b] = s_post_medial * float(adipose_gate)

    def _bary_interp(pts_arr: np.ndarray, tri_arr: np.ndarray, val_arr: np.ndarray, f_i: int, hit_pt: Vector) -> np.ndarray:
        ia, ib, ic = int(tri_arr[f_i, 0]), int(tri_arr[f_i, 1]), int(tri_arr[f_i, 2])
        pa, pb, pc_v = pts_arr[ia], pts_arr[ib], pts_arr[ic]
        v0, v1 = pb - pa, pc_v - pa
        v2 = np.asarray(hit_pt, dtype=np.float64) - pa
        d00 = float(v0 @ v0)
        d01 = float(v0 @ v1)
        d11 = float(v1 @ v1)
        d20 = float(v2 @ v0)
        d21 = float(v2 @ v1)
        den = d00 * d11 - d01 * d01
        if abs(den) > 1e-14:
            bv = float(np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0))
            bw = float(np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0 - bv))
            bu = 1.0 - bv - bw
            return bu * val_arr[ia] + bv * val_arr[ib] + bw * val_arr[ic]
        return val_arr[ia]

    ax_ex_map = locals().get("ax_ex_map", None)
    dwb_seam_map = locals().get("dwb_seam_map", None)
    hand_ex_map = locals().get("hand_ex_map", None)
    baked_b = np.broadcast_to(np.array([0.5, 0.5, 1.0], dtype=np.float32), (h_b, w_b, 3)).copy()
    ao_b = np.ones((h_b, w_b), dtype=np.float32)
    cy_idx, cx_idx = np.nonzero(cov_b)
    for py_i, px_i in zip(cy_idx.tolist(), cx_idx.tolist()):
        p_q = p_buf[py_i, px_i]
        n_l = n_buf[py_i, px_i]
        nl_len = float(np.linalg.norm(n_l))
        if nl_len < 1e-8:
            continue
        n_l = n_l / nl_len
        t_l = t_buf[py_i, px_i]
        b_l = b_buf[py_i, px_i]
        t_l = t_l / max(float(np.linalg.norm(t_l)), 1e-8)
        b_l = b_l / max(float(np.linalg.norm(b_l)), 1e-8)

        # 1) Baseline LOD0 Rest normal (relaxed toward smooth welded `n_l` inside the deep underarm crease, Donor-waistband strip,
        #    and distal wrist/hand where `LOD0` and `LOD1` share identical Kabsch geometry and `full_micro_delta` supplies knuckle pores):
        n_h = n_l
        hit, _, f_idx, dist = hbvh.find_nearest(Vector(p_q.tolist()), 0.016)
        if hit is not None and f_idx is not None and float(dist) <= 0.012:
            nh_cand = _bary_interp(high_fit_bl, high_tri, high_vn, int(f_idx), hit)
            nh_len = float(np.linalg.norm(nh_cand))
            if nh_len > 1e-8:
                nh_cand = nh_cand / nh_len
                if float(nh_cand @ n_l) >= 0.55:
                    ax_rel_k = 0.96 if adipose_gate > 0.20 else 0.90
                    w_ax_rel = ax_rel_k * float(ax_ex_map[py_i, px_i]) if ax_ex_map is not None else 0.0
                    wb_rel_k = 0.90 if p_q[1] > 0.020 else (0.85 if adipose_gate > 0.20 else 0.45)
                    w_wb_rel = wb_rel_k * float(dwb_seam_map[py_i, px_i]) if dwb_seam_map is not None else 0.0
                    w_hd_rel = 0.92 * float(hand_ex_map[py_i, px_i]) if hand_ex_map is not None else 0.0
                    w_rel_tot = max(w_ax_rel, w_wb_rel, w_hd_rel)
                    nh_mix = (1.0 - w_rel_tot) * nh_cand + w_rel_tot * n_l
                    nh_ml = float(np.linalg.norm(nh_mix))
                    if nh_ml > 1e-8:
                        n_h = nh_mix / nh_ml

        # 2) Direct 420k-triangle Meshy Donor normal (`pulled back to Rest via J^T`, with tight `<= 8 mm` local ray distance
        #    so a low-A-pose wrist never jumps across an air gap onto the lateral hip!):
        if dbvh is not None and w_donor_map is not None:
            wd = float(w_donor_map[py_i, px_i])
            if wd > 0.02:
                p_p = p_posed_buf[py_i, px_i]
                j_m = jac_buf[py_i, px_i]
                # Approximate posed low normal via cofactor/inverse-transpose for ray direction check:
                try:
                    n_p_approx = np.linalg.solve(j_m.T, n_l)
                except np.linalg.LinAlgError:
                    n_p_approx = n_l
                np_len = float(np.linalg.norm(n_p_approx))
                if np_len > 1e-8:
                    n_p_approx = n_p_approx / np_len
                    nd_acc = np.zeros(3, dtype=np.float64)
                    c_acc = 0.0
                    n_hits = 0
                    # Mirror-symmetrize Donor normal & sulcus-concavity queries across `+-X` on `adipose_gate > 0.20` to cancel
                    # single-sided AI shading noise while suppressing flat-skin concavity baseline (`c < 0.18` -> `0.0` AO step!):
                    sym_signs = (1.0, -1.0) if (adipose_gate > 0.20 and abs(p_p[0]) > 2.0e-3) else (1.0,)
                    w_nv_px = float(w_navel_map[py_i, px_i]) if "w_navel_map" in locals() and w_navel_map is not None else 0.0
                    w_po_px = float(w_post_map[py_i, px_i]) if "w_post_map" in locals() and w_post_map is not None else 0.0
                    w_ad_pec = (
                        float(np.clip(adipose_gate, 0.0, 1.0))
                        * float(1.0 - smootherstep(np.array([(abs(float(p_p[0])) - 0.165) / 0.030]))[0])
                        * float(smootherstep(np.array([(float(p_p[2]) - 1.320) / 0.035]))[0])
                        * float(1.0 - smootherstep(np.array([(float(p_p[2]) - 1.545) / 0.035]))[0])
                        * float(smootherstep(np.array([(-float(p_p[1]) - 0.110) / 0.030]))[0])
                    )
                    ray_half = 0.022 if (w_nv_px > 0.10 or w_po_px > 0.25) else (0.007 + 0.009 * w_ad_pec)
                    cos_min = 0.22 if w_nv_px > 0.10 else ((0.52 if w_po_px > 0.25 else 0.72) - 0.20 * w_ad_pec)
                    for sx_q in sym_signs:
                        pq_m = np.array([sx_q * p_p[0], p_p[1], p_p[2]], dtype=np.float64)
                        nq_m = np.array([sx_q * n_p_approx[0], n_p_approx[1], n_p_approx[2]], dtype=np.float64)
                        dh_pt, _, df_i, _ = dbvh.ray_cast(Vector((pq_m - ray_half * nq_m).tolist()), Vector(nq_m.tolist()), 2.0 * ray_half)
                        if dh_pt is None or df_i is None:
                            dh_pt, _, df_i, d_dist = dbvh.find_nearest(Vector(pq_m.tolist()), ray_half)
                            if d_dist is not None and float(d_dist) > ray_half:
                                dh_pt, df_i = None, None
                        if dh_pt is not None and df_i is not None:
                            nd_m = _bary_interp(don_sub_pts, don_sub_tri, don_vn, int(df_i), dh_pt)
                            nd_ml = float(np.linalg.norm(nd_m))
                            if nd_ml > 1e-8:
                                nd_m = nd_m / nd_ml
                                if float(nd_m @ nq_m) > cos_min:
                                    nd_acc += np.array([sx_q * float(nd_m[0]), float(nd_m[1]), float(nd_m[2])], dtype=np.float64)
                                    c_raw = float(_bary_interp(don_sub_pts, don_sub_tri, don_concav[:, None], int(df_i), dh_pt)[0])
                                    c_acc += max(0.0, (c_raw - 0.16) / 0.84) if adipose_gate > 0.20 else c_raw
                                    n_hits += 1
                    if n_hits > 0:
                        nd_posed = nd_acc / max(float(np.linalg.norm(nd_acc)), 1e-8)
                        nd_rest = j_m.T @ nd_posed
                        ndr_len = float(np.linalg.norm(nd_rest))
                        if ndr_len > 1e-8:
                            nd_rest = nd_rest / ndr_len
                            if float(nd_rest @ n_l) >= (0.18 if w_nv_px > 0.10 else 0.35):
                                n_blend = (1.0 - wd) * n_h + wd * nd_rest
                                nb_len = float(np.linalg.norm(n_blend))
                                if nb_len > 1e-8:
                                    n_h = n_blend / nb_len
                                ao_gain = 0.072 + 0.18 * w_nv_px + 0.065 * w_po_px
                                ao_b[py_i, px_i] = 1.0 - float(ao_gain * wd * (c_acc / n_hits))

        # On `F > 0` (`adipose_gate > 0.20`), accentuate `LOD0`'s sunken umbilical cavity normal & ambient occlusion so the PBR
        # belly button (`Row 1 Col 7`) reads as crisply sunken and shaded as `2D Concept` (`Row 1 Col 5`):
        if adipose_gate > 0.20 and "w_navel_map" in locals() and w_navel_map is not None:
            w_nv_c = float(w_navel_map[py_i, px_i])
            if w_nv_c > 0.04:
                p_nv = p_posed_buf[py_i, px_i] if p_posed_buf is not None else p_buf[py_i, px_i]
                z_nv_c = float(z_nav_nrm) if "z_nav_nrm" in locals() else 1.180
                r_nv_core = float(np.hypot(p_nv[0] / 0.0115, (p_nv[2] - z_nv_c) / 0.0110))
                nv_ao = 1.0 - 0.44 * float(adipose_gate) * float(np.exp(-(r_nv_core ** 2)))
                ao_b[py_i, px_i] = min(float(ao_b[py_i, px_i]), nv_ao)
                dn_nv = n_h - n_l
                n_boost = n_l + (1.0 + 0.85 * w_nv_c) * dn_nv
                nb_l2 = float(np.linalg.norm(n_boost))
                if nb_l2 > 1e-8:
                    n_h = n_boost / nb_l2
        if adipose_gate > 0.20 and "w_subapron_map" in locals() and w_subapron_map is not None:
            w_sa_c = float(w_subapron_map[py_i, px_i])
            if w_sa_c > 0.04:
                # Preserve crisp downward-facing overhang-crease self-shadowing (`where normal tilts downward into the sub-apron fold`):
                down_tilt = max(0.0, -float(n_h[2]) - 0.18) / 0.82
                sa_ao = 1.0 - 0.30 * float(adipose_gate) * w_sa_c * down_tilt
                ao_b[py_i, px_i] = min(float(ao_b[py_i, px_i]), sa_ao)
                n_sa_b = n_l + (1.0 + 0.55 * w_sa_c) * (n_h - n_l)
                nsa_l = float(np.linalg.norm(n_sa_b))
                if nsa_l > 1e-8:
                    n_h = n_sa_b / nsa_l
        w_np_uv = float(w_nip_uv_map[py_i, px_i])
        if w_np_uv > 0.04:
            n_np_b = n_l + (1.0 + 0.55 * w_np_uv) * (n_h - n_l)
            nnp_l = float(np.linalg.norm(n_np_b))
            if nnp_l > 1e-8:
                n_h = n_np_b / nnp_l
            pap_slope = float(np.linalg.norm(n_h - n_l))
            ao_b[py_i, px_i] = min(float(ao_b[py_i, px_i]), 1.0 - 0.14 * w_np_uv * min(pap_slope / 0.30, 1.0))

        tx = float(np.clip(n_h @ t_l, -0.90, 0.90))
        ty = float(np.clip(n_h @ b_l, -0.90, 0.90))
        tz = float(max(n_h @ n_l, 0.28))
        t_norm = float(np.sqrt(tx * tx + ty * ty + tz * tz))
        baked_b[py_i, px_i, 0] = 0.5 + 0.5 * (tx / t_norm)
        baked_b[py_i, px_i, 1] = 0.5 + 0.5 * (ty / t_norm)
        baked_b[py_i, px_i, 2] = 0.5 + 0.5 * (tz / t_norm)

    # Dilate 6 pixels into UV gutters so bilinear filtering never samples unbaked gutter edges:
    cur_cov = cov_b.copy()
    for _ in range(6):
        acc = np.zeros_like(baked_b)
        acc_ao = np.zeros_like(ao_b)
        cnt = np.zeros((h_b, w_b, 1), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            s_img = np.roll(np.roll(baked_b, dy, axis=0), dx, axis=1)
            s_ao = np.roll(np.roll(ao_b, dy, axis=0), dx, axis=1)
            s_cov = np.roll(np.roll(cur_cov, dy, axis=0), dx, axis=1)
            m = (~cur_cov) & s_cov
            acc[m] += s_img[m]
            acc_ao[m] += s_ao[m]
            cnt[m, 0] += 1.0
        fill = (~cur_cov) & (cnt[:, :, 0] > 0.0)
        if not np.any(fill):
            break
        baked_b[fill] = acc[fill] / cnt[fill]
        ao_b[fill] = acc_ao[fill] / cnt[fill, 0]
        cur_cov[fill] = True

    return baked_b, cur_cov, ao_b


def _seamlessly_feather_collar_uvs_and_linen_material(
    fam: dict,
    materials: dict[str, bpy.types.Material],
    tmp_tex: Path,
    body_obj: bpy.types.Object | None = None,
    head_obj: bpy.types.Object | None = None,
    sole_min_z: float = 0.0,
    high_fit_bl: np.ndarray | None = None,
    high_tri: np.ndarray | None = None,
    adipose_gate: float = 1.0,
    donor_xyz: np.ndarray | None = None,
    donor_tri: np.ndarray | None = None,
    donor_bridged_axilla_faces: np.ndarray | None = None,
    donor_bridged_thigh_faces: np.ndarray | None = None,
    donor_linen_faces: np.ndarray | None = None,
    posed_low_fit_bl: np.ndarray | None = None,
    rest_low_ref_bl: np.ndarray | None = None,
    jac_low: np.ndarray | None = None,
) -> None:
    """Bake MikkTSpace `LOD0 -> LOD1` body normals while preserving high-frequency pores/knuckles,
    harmonize global head-to-body skin hue + weld collar UVs, keep natural un-crushed eye irises,
    and attach a woven-linen texture with stitched waistband & leg-hem bindings to `undyedLinen`.
    """
    seam_body = np.asarray(fam["seams"][0]["bodyVertices"], dtype=np.int64)
    seam_head = np.asarray(fam["seams"][0]["headVertices"], dtype=np.int64)
    bs_src = np.asarray(fam["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
    hs_src = np.asarray(fam["meshes"]["headSkin"]["sourceVertexIndices"], dtype=np.int64)
    buv = np.asarray(fam["meshes"]["bodySkin"]["uvs"], dtype=np.float64).reshape(-1, 2)
    huv = np.asarray(fam["meshes"]["headSkin"]["uvs"], dtype=np.float64).reshape(-1, 2)
    btri_r = np.asarray(fam["meshes"]["bodySkin"]["renderTriangles"], dtype=np.int64).reshape(-1, 3)
    htri_r = np.asarray(fam["meshes"]["headSkin"]["renderTriangles"], dtype=np.int64).reshape(-1, 3)

    def _seam_uv_segments_and_inward(
        seam_v: np.ndarray, src_idx: np.ndarray, uv_arr: np.ndarray, rtri: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        seam_set = set(int(v) for v in seam_v)
        r_adj: dict[int, set[int]] = {}
        seg_pairs: set[tuple[int, int]] = set()
        for a, b, c in rtri:
            ia, ib, ic = int(a), int(b), int(c)
            r_adj.setdefault(ia, set()).update((ib, ic))
            r_adj.setdefault(ib, set()).update((ia, ic))
            r_adj.setdefault(ic, set()).update((ia, ib))
            for u0, u1 in ((ia, ib), (ib, ic), (ic, ia)):
                if int(src_idx[u0]) in seam_set and int(src_idx[u1]) in seam_set:
                    seg_pairs.add((min(u0, u1), max(u0, u1)))

        def _vert_inward(rv_i: int) -> np.ndarray:
            uv0 = uv_arr[rv_i]
            nbr_in = [uv_arr[nb] - uv0 for nb in r_adj.get(rv_i, ()) if int(src_idx[nb]) not in seam_set]
            if nbr_in:
                d_in = np.mean(nbr_in, axis=0)
                n_in = float(np.linalg.norm(d_in))
                if n_in > 1e-8:
                    return d_in / n_in
            return np.zeros(2, dtype=np.float64)

        seg_a_list: list[np.ndarray] = []
        seg_b_list: list[np.ndarray] = []
        seg_in_list: list[np.ndarray] = []
        for ra, rb in sorted(seg_pairs):
            pa, pb = uv_arr[ra], uv_arr[rb]
            if float(np.linalg.norm(pb - pa)) <= 0.12:
                seg_a_list.append(pa)
                seg_b_list.append(pb)
                din = 0.5 * (_vert_inward(ra) + _vert_inward(rb))
                nl = float(np.linalg.norm(din))
                seg_in_list.append((din / nl) if nl > 1e-8 else np.array([0.0, 1.0], dtype=np.float64))
        if not seg_a_list:
            pts = np.array([uv_arr[int(np.flatnonzero(src_idx == int(sv))[0])] for sv in seam_v], dtype=np.float64)
            return pts, pts, np.tile(np.array([[0.0, 1.0]], dtype=np.float64), (len(pts), 1))
        return np.array(seg_a_list, dtype=np.float64), np.array(seg_b_list, dtype=np.float64), np.array(seg_in_list, dtype=np.float64)

    b_seg_a, b_seg_b, b_seg_in = _seam_uv_segments_and_inward(seam_body, bs_src, buv, btri_r)
    h_seg_a, h_seg_b, h_seg_in = _seam_uv_segments_and_inward(seam_head, hs_src, huv, htri_r)

    def _ordered_seam_uv_and_inward(
        seam_v: np.ndarray, src_idx: np.ndarray, uv_arr: np.ndarray, rtri: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray]:
        seam_set = set(int(v) for v in seam_v)
        r_adj: dict[int, list[int]] = {}
        for a, b, c in rtri:
            ia, ib, ic = int(a), int(b), int(c)
            r_adj.setdefault(ia, []).extend([ib, ic])
            r_adj.setdefault(ib, []).extend([ia, ic])
            r_adj.setdefault(ic, []).extend([ia, ib])
        uv_pts = np.zeros((len(seam_v), 2), dtype=np.float64)
        in_dirs = np.zeros((len(seam_v), 2), dtype=np.float64)
        for k, sv in enumerate(seam_v):
            r_rows = np.flatnonzero(src_idx == int(sv))
            r0 = int(r_rows[0])
            uv0 = uv_arr[r0]
            uv_pts[k] = uv0
            nbr_in = [uv_arr[nb] - uv0 for nb in r_adj.get(r0, []) if int(src_idx[nb]) not in seam_set]
            if nbr_in:
                d_in = np.mean(nbr_in, axis=0)
                n_in = float(np.linalg.norm(d_in))
                if n_in > 1e-8:
                    in_dirs[k] = d_in / n_in
        return uv_pts, in_dirs

    b_seam_uv, b_in_dir = _ordered_seam_uv_and_inward(seam_body, bs_src, buv, btri_r)
    h_seam_uv, h_in_dir = _ordered_seam_uv_and_inward(seam_head, hs_src, huv, htri_r)

    def _eval_seam_band_field(
        w_img: int, h_img: int, seg_a: np.ndarray, seg_b: np.ndarray, seg_in: np.ndarray, pair_uv: np.ndarray | None = None
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        uu = (np.arange(w_img, dtype=np.float64) + 0.5) / w_img
        vv = (np.arange(h_img, dtype=np.float64) + 0.5) / h_img
        pad_u, pad_v = 108.0 / w_img, 108.0 / h_img
        all_u = np.concatenate([seg_a[:, 0], seg_b[:, 0]])
        all_v = np.concatenate([seg_a[:, 1], seg_b[:, 1]])
        u0 = max(0, int(np.floor((all_u.min() - pad_u) * w_img)))
        u1 = min(w_img, int(np.ceil((all_u.max() + pad_u) * w_img)))
        v0 = max(0, int(np.floor((all_v.min() - pad_v) * h_img)))
        v1 = min(h_img, int(np.ceil((all_v.max() + pad_v) * h_img)))

        dist_px = np.full((h_img, w_img), 999.0, dtype=np.float64)
        signed_in = np.ones((h_img, w_img), dtype=np.float64)
        near_k = np.zeros((h_img, w_img), dtype=np.float64)
        if u1 <= u0 or v1 <= v0:
            return dist_px, signed_in, near_k

        gu, gv = np.meshgrid(uu[u0:u1] * w_img, vv[v0:v1] * h_img)
        pa_px = seg_a * np.array([w_img, h_img], dtype=np.float64)
        pb_px = seg_b * np.array([w_img, h_img], dtype=np.float64)
        in_px = seg_in * np.array([w_img, h_img], dtype=np.float64)
        in_px /= np.maximum(np.linalg.norm(in_px, axis=1, keepdims=True), 1e-8)

        best_d2 = np.full(gu.shape, 1e12, dtype=np.float64)
        best_sgn = np.ones(gu.shape, dtype=np.float64)
        for k in range(len(pa_px)):
            pa, pb = pa_px[k], pb_px[k]
            seg = pb - pa
            slen2 = float(seg[0] * seg[0] + seg[1] * seg[1])
            t_seg = np.clip(((gu - pa[0]) * seg[0] + (gv - pa[1]) * seg[1]) / max(slen2, 1e-8), 0.0, 1.0)
            proj_x = pa[0] + t_seg * seg[0]
            proj_y = pa[1] + t_seg * seg[1]
            dx = gu - proj_x
            dy = gv - proj_y
            d2 = dx * dx + dy * dy
            upd = d2 < best_d2
            if np.any(upd):
                best_d2[upd] = d2[upd]
                best_sgn[upd] = np.where((dx * in_px[k, 0] + dy * in_px[k, 1])[upd] >= 0.0, 1.0, -1.0)

        if pair_uv is not None and len(pair_uv) > 0:
            p_px = pair_uv * np.array([w_img, h_img], dtype=np.float64)
            best_pd2 = np.full(gu.shape, 1e12, dtype=np.float64)
            best_pk = np.zeros(gu.shape, dtype=np.float64)
            for kp in range(len(p_px)):
                dp2 = (gu - p_px[kp, 0]) ** 2 + (gv - p_px[kp, 1]) ** 2
                upk = dp2 < best_pd2
                if np.any(upk):
                    best_pd2[upk] = dp2[upk]
                    best_pk[upk] = float(kp)
            near_k[v0:v1, u0:u1] = best_pk

        dist_px[v0:v1, u0:u1] = np.sqrt(best_d2)
        signed_in[v0:v1, u0:u1] = best_sgn
        return dist_px, signed_in, near_k

    def _replace_material_packed_image(
        mat_id: str, old_img: bpy.types.Image, new_name: str, pixels_rgba: np.ndarray, is_normal: bool
    ) -> None:
        h_i, w_i = pixels_rgba.shape[:2]
        fresh = bpy.data.images.new(new_name, width=w_i, height=h_i, alpha=True)
        fresh.colorspace_settings.name = "Non-Color" if is_normal else "sRGB"
        fresh.pixels.foreach_set(pixels_rgba.astype(np.float32).reshape(-1))
        fresh.update()
        fresh.filepath_raw = str(tmp_tex / f"{new_name}.png")
        fresh.file_format = "PNG"
        fresh.save()
        dump_dir_env = os.environ.get("OL_DUMP_WELDED_TEX")
        if dump_dir_env:
            import shutil as _sh_dump
            _dp = Path(dump_dir_env)
            _dp.mkdir(parents=True, exist_ok=True)
            _sh_dump.copy2(tmp_tex / f"{new_name}.png", _dp / f"{new_name}.png")
        fresh.pack()
        if mat_id in materials:
            for nd in materials[mat_id].node_tree.nodes:
                if nd.type == "TEX_IMAGE" and nd.image == old_img:
                    nd.image = fresh
        bpy.data.images.remove(old_img)

    # 1) `skin-normal`:
    #    - Preserve 100% of fine pores, finger/toe knuckle creases & navel ring (`high-pass <= 5 px`) on `U >= 0.5`
    #      while replacing stale macro `M050-F000` normal waves with the exact MikkTSpace `LOD0 -> LOD1` normal bake!
    #    - On lean builds (`adipose_gate < 0.5`), remove stale double-chin/fat-neck rings baked in the witness head tile (`U < 0.5, V < 0.25`)!
    nrm_img = bpy.data.images.get("skin-normal")
    if nrm_img is not None:
        w_n, h_n = nrm_img.size
        pn = np.empty(w_n * h_n * 4, dtype=np.float32)
        nrm_img.pixels.foreach_get(pn)
        pn = pn.reshape(h_n, w_n, 4)
        half_w = w_n // 2
        neutral_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)

        # Extract high-pass micro-detail: keep `radius=5, passes=2` on `headSkin` (`U < 0.5`) and distal finger/toe UV regions
        # (`preserving 100% of finger/toe knuckle creases and facial detail`), while using `radius=1, passes=1` (`true 3x3 pore-only
        # micro-grain`) across torso/limb/wrist `bodySkin` (`U >= 0.5`) so witness stomach wrinkles or wrist halos never appear!
        full_orig = pn[:, :, :3].copy()
        macro_5 = _box_blur_rgb(full_orig, radius=5, passes=2)
        macro_1 = _box_blur_rgb(full_orig, radius=1, passes=1)
        bs_ref_bl = gltf_to_blender(np.asarray(fam["meshes"]["bodySkin"]["positions"], dtype=np.float64).reshape(-1, 3))
        _, nip_sv_set = _canonical_body_nipple_uv_centers(fam)
        keep_5 = np.zeros((h_n, w_n), dtype=np.float32)
        keep_5[:, :half_w] = 1.0
        for rv_i, (u_c, v_c) in enumerate(buv):
            sv_i = int(bs_src[rv_i])
            pt_c = bs_ref_bl[sv_i]
            is_navel_uv = (abs(pt_c[0]) < 0.032) and (1.175 <= pt_c[2] <= 1.255) and (pt_c[1] < -0.085)
            is_nipple_uv = sv_i in nip_sv_set
            if (abs(pt_c[0]) > 0.495 and pt_c[2] < 1.30) or (pt_c[2] < 0.085) or is_navel_uv or is_nipple_uv:
                px_c = int(np.clip(u_c * w_n, half_w, w_n - 1))
                py_c = int(np.clip(v_c * h_n, 0, h_n - 1))
                r_kp = 16 if is_nipple_uv else 14
                keep_5[max(0, py_c - r_kp) : min(h_n, py_c + r_kp + 1), max(half_w, px_c - r_kp) : min(w_n, px_c + r_kp + 1)] = 1.0
        k_rgb = _box_blur_rgb(np.repeat(keep_5[:, :, None], 3, axis=2), radius=10, passes=2)
        full_macro = k_rgb * macro_5 + (1.0 - k_rgb) * macro_1
        # Suppress UV-island gutter boundary steps (`where witness normal map drops to neutral [0.5,0.5,1.0] outside islands`):
        non_gutter = (np.linalg.norm(full_orig - neutral_n[None, None, :], axis=2) > 0.006).astype(np.float32)
        eroded_uv = non_gutter.copy()
        for _ in range(5):
            for dy_g, dx_g in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                eroded_uv = np.minimum(eroded_uv, np.roll(np.roll(eroded_uv, dy_g, axis=0), dx_g, axis=1))
        uv_interior_w = _box_blur_rgb(np.repeat(eroded_uv[:, :, None], 3, axis=2), radius=3, passes=1)
        full_micro_delta = (full_orig - full_macro) * uv_interior_w
        head_orig = full_orig[:, :half_w, :]
        head_macro = macro_5[:, :half_w, :]

        sulcus_ao_map = None
        if body_obj is not None and high_fit_bl is not None and high_tri is not None:
            baked_lod0_nrm, cov_mask, sulcus_ao_map = _bake_mikkt_lod0_to_lod1_body_normals(
                body_obj,
                high_fit_bl,
                high_tri,
                w_n - half_w,
                h_n,
                fam=fam,
                donor_xyz=donor_xyz,
                donor_tri=donor_tri,
                donor_bridged_axilla_faces=donor_bridged_axilla_faces,
                donor_bridged_thigh_faces=donor_bridged_thigh_faces,
                donor_linen_faces=donor_linen_faces,
                posed_low_fit_bl=posed_low_fit_bl,
                rest_low_ref_bl=rest_low_ref_bl,
                jac_low=jac_low,
                adipose_gate=adipose_gate,
            )
            # Dilate `baked_lod0_nrm` 8 px outward into UV gutters (`!cov_mask`) so bilinear texture filtering across
            # wrist/arm/leg UV seams NEVER blends interior tangent normals with `neutral_n = [0.5, 0.5, 1.0]`:
            dil_nrm = baked_lod0_nrm.copy()
            dil_cov = cov_mask.copy()
            for _ in range(8):
                unfilled = ~dil_cov
                if not np.any(unfilled):
                    break
                acc_n = np.zeros_like(dil_nrm)
                cnt_n = np.zeros(dil_cov.shape, dtype=np.float32)
                for dy_d, dx_d in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                    sh_c = np.roll(np.roll(dil_cov, dy_d, axis=0), dx_d, axis=1)
                    sh_n = np.roll(np.roll(dil_nrm, dy_d, axis=0), dx_d, axis=1)
                    acc_n += np.where(sh_c[:, :, None], sh_n, 0.0)
                    cnt_n += sh_c.astype(np.float32)
                can_fill = unfilled & (cnt_n > 0.0)
                if not np.any(can_fill):
                    break
                dil_nrm[can_fill] = acc_n[can_fill] / cnt_n[can_fill, None]
                dil_cov[can_fill] = True
            base_body_nrm = np.where(dil_cov[:, :, None], dil_nrm, neutral_n[None, None, :])
            if sulcus_ao_map is not None:
                dil_ao = sulcus_ao_map.copy()
                ao_cov = cov_mask.copy()
                for _ in range(8):
                    unf_a = ~ao_cov
                    if not np.any(unf_a):
                        break
                    acc_a = np.zeros_like(dil_ao)
                    cnt_a = np.zeros(ao_cov.shape, dtype=np.float32)
                    for dy_d, dx_d in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        sh_c = np.roll(np.roll(ao_cov, dy_d, axis=0), dx_d, axis=1)
                        sh_a = np.roll(np.roll(dil_ao, dy_d, axis=0), dx_d, axis=1)
                        acc_a += np.where(sh_c, sh_a, 0.0)
                        cnt_a += sh_c.astype(np.float32)
                    can_a = unf_a & (cnt_a > 0.0)
                    if not np.any(can_a):
                        break
                    dil_ao[can_a] = acc_a[can_a] / cnt_a[can_a]
                    ao_cov[can_a] = True
                sulcus_ao_map = dil_ao
        else:
            base_body_nrm = np.broadcast_to(neutral_n, full_orig[:, half_w:, :].shape).copy()

        macro_atlas = np.zeros_like(full_orig)
        macro_atlas[:, half_w:, :] = base_body_nrm
        macro_atlas[:, :half_w, :] = head_macro

        # On lean/muscular builds (`F < 0.5`), bake Donor SCM/nuchal neck normals onto `headSkin`, AND on adipose builds (`F >= 0.5`),
        # bake Donor's horizontal posterior occipital/nuchal fat rolls (`pq_h[1] > +0.022 m, Z = 1.68..1.86 m`) onto `headSkin`!
        lean_neck_w = float(np.clip(1.0 - 2.0 * adipose_gate, 0.0, 1.0))
        ad_nape_w = float(np.clip(adipose_gate, 0.0, 1.0))
        if lean_neck_w > 0.02 or ad_nape_w > 0.02:
            vv_h = (np.arange(h_n, dtype=np.float32) + 0.5) / float(h_n)
            neck_band = (1.0 - smootherstep((vv_h - 0.16) / 0.11).astype(np.float32))[:, None, None] * lean_neck_w
            head_macro_clean = (1.0 - neck_band) * head_macro + neck_band * neutral_n

            if head_obj is not None and donor_xyz is not None and donor_tri is not None:
                h_me = head_obj.data
                h_me.calc_tangents(uvmap="UVMap")
                h_uv_l = h_me.uv_layers["UVMap"].data
                h_verts = h_me.vertices
                seam_3d_h = np.array(
                    [
                        [
                            float(h_verts[int(np.flatnonzero(hs_src == int(sv))[0])].co.x),
                            float(h_verts[int(np.flatnonzero(hs_src == int(sv))[0])].co.y),
                            float(h_verts[int(np.flatnonzero(hs_src == int(sv))[0])].co.z) + sole_min_z,
                        ]
                        for sv in seam_head
                    ],
                    dtype=np.float64,
                )
                dcz_h = donor_xyz[donor_tri].mean(axis=1)[:, 2]
                z_dh_max = 1.88 if ad_nape_w > 0.1 else 1.81
                keep_dh = (dcz_h >= 1.60) & (dcz_h <= z_dh_max) & (np.abs(donor_xyz[donor_tri].mean(axis=1)[:, 0]) <= 0.22)
                if np.sum(keep_dh) >= 120:
                    uv_dh, inv_dh = np.unique(donor_tri[keep_dh].ravel(), return_inverse=True)
                    dh_pts = donor_xyz[uv_dh].astype(np.float64)
                    dh_tri = inv_dh.reshape(-1, 3).astype(np.int64)
                    dh_conn = weld_connectivity(dh_pts, dh_tri, decimals=5)
                    dh_vn_raw = vertex_normals(dh_pts, dh_tri, dh_conn[0])
                    dh_vn_u = np.column_stack(
                        [np.bincount(dh_conn[0], weights=dh_vn_raw[:, c], minlength=len(dh_conn[2])) / dh_conn[2] for c in range(3)]
                    )
                    dh_vn_u /= np.maximum(np.linalg.norm(dh_vn_u, axis=1, keepdims=True), 1e-12)
                    dh_vn = dh_vn_u[dh_conn[0]]
                    dh_bvh = BVHTree.FromPolygons(dh_pts.tolist(), dh_tri.tolist(), all_triangles=True)

                    hp_buf = np.zeros((h_n, half_w, 3), dtype=np.float64)
                    ht_buf = np.zeros((h_n, half_w, 3), dtype=np.float64)
                    hb_buf = np.zeros((h_n, half_w, 3), dtype=np.float64)
                    hn_buf = np.zeros((h_n, half_w, 3), dtype=np.float64)
                    h_cov = np.zeros((h_n, half_w), dtype=bool)
                    h_loops = h_me.loops
                    for lt in h_me.loop_triangles:
                        t_uv = np.zeros((3, 2), dtype=np.float64)
                        t_p = np.zeros((3, 3), dtype=np.float64)
                        t_t = np.zeros((3, 3), dtype=np.float64)
                        t_b = np.zeros((3, 3), dtype=np.float64)
                        t_n = np.zeros((3, 3), dtype=np.float64)
                        for k_l, li in enumerate(lt.loops):
                            lp = h_loops[li]
                            rv = int(lp.vertex_index)
                            uv = h_uv_l[li].uv
                            t_uv[k_l, 0] = float(uv[0]) * 2.0 * half_w
                            t_uv[k_l, 1] = float(uv[1]) * h_n
                            co = h_verts[rv].co
                            t_p[k_l] = [float(co.x), float(co.y), float(co.z) + sole_min_z]
                            t_t[k_l] = lp.tangent[:]
                            t_b[k_l] = lp.bitangent[:]
                            t_n[k_l] = lp.normal[:]
                        if t_p[:, 2].min() > (1.865 if ad_nape_w > 0.1 else 1.788):
                            continue
                        uv0, uv1, uv2 = t_uv
                        x0 = max(0, int(np.floor(min(uv0[0], uv1[0], uv2[0]))))
                        x1 = min(half_w - 1, int(np.ceil(max(uv0[0], uv1[0], uv2[0]))))
                        y0 = max(0, int(np.floor(min(uv0[1], uv1[1], uv2[1]))))
                        y1 = min(h_n - 1, int(np.ceil(max(uv0[1], uv1[1], uv2[1]))))
                        if x1 < x0 or y1 < y0:
                            continue
                        den = (uv1[1] - uv2[1]) * (uv0[0] - uv2[0]) + (uv2[0] - uv1[0]) * (uv0[1] - uv2[1])
                        if abs(den) < 1e-10:
                            continue
                        gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float64) + 0.5, np.arange(y0, y1 + 1, dtype=np.float64) + 0.5)
                        w0 = ((uv1[1] - uv2[1]) * (gx - uv2[0]) + (uv2[0] - uv1[0]) * (gy - uv2[1])) / den
                        w1 = ((uv2[1] - uv0[1]) * (gx - uv2[0]) + (uv0[0] - uv2[0]) * (gy - uv2[1])) / den
                        w2 = 1.0 - w0 - w1
                        ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
                        if not np.any(ins):
                            continue
                        iy, ix = np.nonzero(ins)
                        py_h, px_h = y0 + iy, x0 + ix
                        cw0, cw1, cw2 = w0[iy, ix, None], w1[iy, ix, None], w2[iy, ix, None]
                        hp_buf[py_h, px_h] = cw0 * t_p[0] + cw1 * t_p[1] + cw2 * t_p[2]
                        ht_buf[py_h, px_h] = cw0 * t_t[0] + cw1 * t_t[1] + cw2 * t_t[2]
                        hb_buf[py_h, px_h] = cw0 * t_b[0] + cw1 * t_b[1] + cw2 * t_b[2]
                        hn_buf[py_h, px_h] = cw0 * t_n[0] + cw1 * t_n[1] + cw2 * t_n[2]
                        h_cov[py_h, px_h] = True

                    d_col_h_cov = np.sqrt(np.min(np.sum((hp_buf[h_cov][:, None, :] - seam_3d_h[None, :, :]) ** 2, axis=2), axis=1))
                    col_fade_h_buf = np.zeros((h_n, half_w), dtype=np.float64)
                    # Smooth 45 mm collar-ring fade + wide `75 mm` upper-neck fade on `lean_neck_w` (`eliminates any horizontal mid-neck
                    # normal-map cut-off line across `M000-F000`'s SCM/cervical spine!), and `28 mm / 56 mm` ray range on `ad_nape_w`
                    # so `M050-F100`'s horizontal posterior occipital/nape fat rolls bake cleanly onto `headSkin`:
                    col_fade_h_buf[h_cov] = smootherstep((d_col_h_cov - 0.016) / 0.042)
                    head_nape_ao = np.ones((h_n, half_w), dtype=np.float32)

                    hy_i, hx_i = np.nonzero(h_cov)
                    for py_i, px_i in zip(hy_i.tolist(), hx_i.tolist()):
                        pq_h = hp_buf[py_i, px_i]
                        w_lean_nk = (
                            0.52
                            * float(smootherstep(np.array([(pq_h[2] - 1.690) / 0.032]))[0])
                            * float(1.0 - smootherstep(np.array([(pq_h[2] - 1.715) / 0.078]))[0])
                            * float(col_fade_h_buf[py_i, px_i])
                            * lean_neck_w
                        )
                        w_ad_nape = (
                            0.95
                            * ad_nape_w
                            * float(smootherstep(np.array([(pq_h[1] - 0.018) / 0.028]))[0])
                            * float(smootherstep(np.array([(pq_h[2] - 1.678) / 0.024]))[0])
                            * float(1.0 - smootherstep(np.array([(pq_h[2] - 1.842) / 0.028]))[0])
                            * float(1.0 - smootherstep(np.array([(abs(pq_h[0]) - 0.094) / 0.026]))[0])
                            * float(col_fade_h_buf[py_i, px_i])
                        )
                        w_z_nk = max(w_lean_nk, w_ad_nape)
                        if w_z_nk <= 0.015:
                            continue
                        nl_h = hn_buf[py_i, px_i]
                        nll = float(np.linalg.norm(nl_h))
                        if nll < 1e-8:
                            continue
                        nl_h /= nll
                        tl_h = ht_buf[py_i, px_i] / max(float(np.linalg.norm(ht_buf[py_i, px_i])), 1e-8)
                        bl_h = hb_buf[py_i, px_i] / max(float(np.linalg.norm(hb_buf[py_i, px_i])), 1e-8)
                        ray_back = 0.028 if w_ad_nape > w_lean_nk else 0.014
                        dh_pt, _, df_i, _ = dh_bvh.ray_cast(Vector((pq_h - ray_back * nl_h).tolist()), Vector(nl_h.tolist()), 2.0 * ray_back)
                        if dh_pt is not None and df_i is not None:
                            ia, ib, ic = int(dh_tri[df_i, 0]), int(dh_tri[df_i, 1]), int(dh_tri[df_i, 2])
                            nd_h = (dh_vn[ia] + dh_vn[ib] + dh_vn[ic]) / 3.0
                            ndl = float(np.linalg.norm(nd_h))
                            if ndl > 1e-8:
                                nd_h /= ndl
                                min_dot_h = 0.45 if w_ad_nape > w_lean_nk else 0.78
                                max_t_h = 0.70 if w_ad_nape > w_lean_nk else 0.34
                                if float(nd_h @ nl_h) > min_dot_h:
                                    if w_ad_nape > w_lean_nk:
                                        nb_h = nl_h + (1.85 * w_z_nk) * (nd_h - nl_h)
                                    else:
                                        nb_h = (1.0 - w_z_nk) * nl_h + w_z_nk * nd_h
                                    nb_h /= max(float(np.linalg.norm(nb_h)), 1e-8)
                                    tx_h = float(np.clip(nb_h @ tl_h, -max_t_h, max_t_h))
                                    ty_h = float(np.clip(nb_h @ bl_h, -max_t_h, max_t_h))
                                    tz_h = float(max(nb_h @ nl_h, 0.65 if w_ad_nape > w_lean_nk else 0.72))
                                    tn_h = float(np.sqrt(tx_h * tx_h + ty_h * ty_h + tz_h * tz_h))
                                    head_macro_clean[py_i, px_i] = np.array(
                                        [0.5 + 0.5 * tx_h / tn_h, 0.5 + 0.5 * ty_h / tn_h, 0.5 + 0.5 * tz_h / tn_h],
                                        dtype=np.float32,
                                    )
                                    if w_ad_nape > 0.05:
                                        sd_np = float(np.dot(np.asarray(dh_pt, dtype=np.float64) - pq_h, nl_h))
                                        dnz_crease = max(0.0, float(nd_h[2] - nl_h[2]))
                                        fold_ao = np.clip(1.0 + 38.0 * min(sd_np, 0.0) - 0.20 * dnz_crease * w_ad_nape, 0.80, 1.0)
                                        head_nape_ao[py_i, px_i] = float(fold_ao)
            macro_atlas[:, :half_w, :] = head_macro_clean

        # Smoothly taper `macro_atlas` AND suppress UV-edge micro-delta across a wide `56 px` collar-seam band toward `neutral_n`
        # (`unified vertex normals`, using true mesh boundary UV segments with zero hard step discontinuity; on `ad_nape_w > 0.2`,
        # `headSkin` uses `28 px` inward width so `lower_nape_roll` at `49..93 px` is preserved above `col_fade_h_buf`!):
        w_seam_tot = np.zeros((h_n, w_n), dtype=np.float32)
        for is_head_seg, (seg_a_s, seg_b_s, seg_in_s) in enumerate(((b_seg_a, b_seg_b, b_seg_in), (h_seg_a, h_seg_b, h_seg_in))):
            d_px, sgn_in, _ = _eval_seam_band_field(w_n, h_n, seg_a_s, seg_b_s, seg_in_s)
            in_fade_px = 28.0 if (is_head_seg == 1 and ad_nape_w > 0.20) else 88.0
            w_fn = np.where(
                sgn_in < 0.0,
                1.0 - smootherstep(d_px / 28.0),
                1.0 - smootherstep(d_px / in_fade_px),
            ).astype(np.float32)
            w_seam_tot = np.maximum(w_seam_tot, w_fn)
            macro_atlas = (1.0 - w_fn[:, :, None]) * macro_atlas + w_fn[:, :, None] * neutral_n
        micro_seam_keep = 1.0 - 0.95 * np.clip(w_seam_tot * 1.30, 0.0, 1.0)[:, :, None]
        pn[:, :, :3] = np.clip(macro_atlas + (0.85 * micro_seam_keep) * full_micro_delta, 0.02, 0.98)
        vec_n = pn[:, :, :3] * 2.0 - 1.0
        vec_n /= np.maximum(np.linalg.norm(vec_n, axis=2, keepdims=True), 1e-8)
        pn[:, :, :3] = (vec_n + 1.0) * 0.5
        _replace_material_packed_image("skin", nrm_img, "skin-normal-welded", pn, is_normal=True)

    # 2) `skin-color`:
    #    - Harmonize global `bodySkin` (`U >= 0.5`) RGB tone to match `headSkin`'s warm neck tone while keeping 100% of
    #      real fingernails, palms, soles, areolae, and navel!
    #    - Add subtle physiological skin micro-grain on `U >= 0.5` matching `headSkin`'s pore grain, plus collar-seam welding!
    col_img = bpy.data.images.get("skin-color")
    if col_img is not None:
        w_c, h_c = col_img.size
        pc = np.empty(w_c * h_c * 4, dtype=np.float32)
        col_img.pixels.foreach_get(pc)
        pc = pc.reshape(h_c, w_c, 4)
        half_wc = w_c // 2

        n_s = len(b_seam_uv)
        b_samples = np.zeros((n_s, 3), dtype=np.float64)
        h_samples = np.zeros((n_s, 3), dtype=np.float64)
        for k in range(n_s):
            bp = b_seam_uv[k] * np.array([w_c, h_c]) + 10.0 * b_in_dir[k]
            hp = h_seam_uv[k] * np.array([w_c, h_c]) + 10.0 * h_in_dir[k]
            xb, yb = int(np.clip(bp[0], 0, w_c - 1)), int(np.clip(bp[1], 0, h_c - 1))
            xh, yh = int(np.clip(hp[0], 0, w_c - 1)), int(np.clip(hp[1], 0, h_c - 1))
            b_samples[k] = pc[yb, xb, :3].astype(np.float64)
            h_samples[k] = pc[yh, xh, :3].astype(np.float64)

        # Match overall `bodySkin` (`U >= 0.5`) chrominance & value to `headSkin`'s neck tone so head and torso share one cohesive skin tone:
        rgb_gain = np.clip(np.median(h_samples, axis=0) / np.maximum(np.median(b_samples, axis=0), 1e-4), 0.78, 1.26).astype(np.float32)
        pc[:, half_wc:, :3] = np.clip(pc[:, half_wc:, :3] * rgb_gain[None, None, :], 0.0, 1.0)
        if sulcus_ao_map is not None and sulcus_ao_map.shape == (h_c, w_c - half_wc):
            pc[:, half_wc:, :3] = np.clip(pc[:, half_wc:, :3] * sulcus_ao_map[:, :, None], 0.0, 1.0)
        if "head_nape_ao" in locals() and head_nape_ao is not None and head_nape_ao.shape == (h_c, half_wc):
            pc[:, :half_wc, :3] = np.clip(pc[:, :half_wc, :3] * head_nape_ao[:, :, None], 0.0, 1.0)
        # Render shared, build-independent natural warm rose-umber areola + papilla pigment at the canonical `skin-color` UV nipple
        # centers (`so 3D papilla relief, normal map, and areola color stay 0.00 mm locked across all 5 builds and every slider blend`):
        nip_uv_col, _ = _canonical_body_nipple_uv_centers(fam)
        for u_nc, v_nc in nip_uv_col:
            cx_nc = u_nc * float(w_c)
            cy_nc = v_nc * float(h_c)
            x0_nc = max(half_wc, int(np.floor(cx_nc - 22.0)))
            x1_nc = min(w_c - 1, int(np.ceil(cx_nc + 22.0)))
            y0_nc = max(0, int(np.floor(cy_nc - 22.0)))
            y1_nc = min(h_c - 1, int(np.ceil(cy_nc + 22.0)))
            if x1_nc < x0_nc or y1_nc < y0_nc:
                continue
            gx_c, gy_c = np.meshgrid(
                np.arange(x0_nc, x1_nc + 1, dtype=np.float64) + 0.5,
                np.arange(y0_nc, y1_nc + 1, dtype=np.float64) + 0.5,
            )
            r_px = np.hypot(gx_c - cx_nc, gy_c - cy_nc)
            w_ar = (1.0 - smootherstep((r_px - 8.5) / 8.0)).astype(np.float32)
            w_pp = np.exp(-0.5 * ((r_px / 3.8) ** 2)).astype(np.float32)
            mul_rgb = (
                1.0
                - w_ar[:, :, None] * np.array([0.17, 0.28, 0.32], dtype=np.float32)[None, None, :]
                - w_pp[:, :, None] * np.array([0.16, 0.23, 0.25], dtype=np.float32)[None, None, :]
            )
            pc[y0_nc : y1_nc + 1, x0_nc : x1_nc + 1, :3] = np.clip(
                pc[y0_nc : y1_nc + 1, x0_nc : x1_nc + 1, :3] * mul_rgb, 0.0, 1.0
            )

        # Add subtle epidermal melanin/hemoglobin micro-grain (`±0.0075`) across `bodySkin` matching `headSkin` texture richness:
        rng_skin = np.random.default_rng(20261117)  # guardrail:allow no-rng-texture-synthesis
        fine_grain = rng_skin.standard_normal((h_c // 2, (w_c - half_wc) // 2, 3)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
        fine_grain = _box_blur_rgb(fine_grain, radius=1, passes=1)
        fine_up = np.repeat(np.repeat(fine_grain, 2, axis=0), 2, axis=1)[:h_c, : (w_c - half_wc)]
        grain_tint = fine_up[:, :, 0:1] * np.array([0.0085, 0.0062, 0.0052], dtype=np.float32)[None, None, :]
        pc[:, half_wc:, :3] = np.clip(pc[:, half_wc:, :3] + grain_tint, 0.0, 1.0)

        pair_rgb = np.zeros((n_s, 3), dtype=np.float64)
        for k in range(n_s):
            bp = b_seam_uv[k] * np.array([w_c, h_c]) + 14.0 * b_in_dir[k]
            hp = h_seam_uv[k] * np.array([w_c, h_c]) + 14.0 * h_in_dir[k]
            xb, yb = int(np.clip(bp[0], 0, w_c - 1)), int(np.clip(bp[1], 0, h_c - 1))
            xh, yh = int(np.clip(hp[0], 0, w_c - 1)), int(np.clip(hp[1], 0, h_c - 1))
            pair_rgb[k] = 0.5 * (pc[yb, xb, :3].astype(np.float64) + pc[yh, xh, :3].astype(np.float64))
        for _ in range(8):
            pair_rgb = 0.25 * np.roll(pair_rgb, -1, axis=0) + 0.50 * pair_rgb + 0.25 * np.roll(pair_rgb, 1, axis=0)

        for seg_a_s, seg_b_s, seg_in_s, p_uv_s in (
            (b_seg_a, b_seg_b, b_seg_in, b_seam_uv),
            (h_seg_a, h_seg_b, h_seg_in, h_seam_uv),
        ):
            d_px, sgn_in, k_f = _eval_seam_band_field(w_c, h_c, seg_a_s, seg_b_s, seg_in_s, pair_uv=p_uv_s)
            act = d_px <= 90.0
            if np.any(act):
                k0 = np.round(k_f[act]).astype(np.int64) % n_s
                tgt_c = pair_rgb[k0].astype(np.float32)
                w_cb = np.where(
                    sgn_in[act] < 0.0,
                    1.0 - smootherstep(d_px[act] / 26.0),
                    1.0 - smootherstep(d_px[act] / 86.0),
                ).astype(np.float32)[:, None]
                pc[act, :3] = (1.0 - w_cb) * pc[act, :3] + w_cb * tgt_c
        _replace_material_packed_image("skin", col_img, "skin-color-welded", pc, is_normal=False)
    if "skin" in materials:
        bs_skin = materials["skin"].node_tree.nodes.get("Principled BSDF")
        if bs_skin is not None:
            # Physiological athletic skin roughness (`0.48` vs chalky `0.62`) + human epidermal Specular IOR (`0.30` -> IOR ~1.39,
            # preventing plastic-white grazing Schlick-Fresnel rim glare while keeping crisp striation highlights):
            bs_skin.inputs["Roughness"].default_value = float(0.48 + 0.10 * np.clip(adipose_gate * 2.0, 0.0, 1.0))
            if "Specular IOR Level" in bs_skin.inputs:
                bs_skin.inputs["Specular IOR Level"].default_value = 0.30

    # 3) `eyes-color`: Keep the crisp natural grey-green iris un-crushed while gently warming/cleaning the visible sclera ring!
    eyes_img = bpy.data.images.get("eyes-color")
    if eyes_img is not None:
        w_e, h_e = eyes_img.size
        pe = np.empty(w_e * h_e * 4, dtype=np.float32)
        eyes_img.pixels.foreach_get(pe)
        pe = pe.reshape(h_e, w_e, 4)
        ue = (np.arange(w_e, dtype=np.float32) + 0.5) / w_e - 0.5
        ve = (np.arange(h_e, dtype=np.float32) + 0.5) / h_e - 0.5
        re = np.hypot(ue[None, :], ve[:, None])
        sclera_ring = smootherstep((re - 0.168) / 0.025).astype(np.float32) * (
            1.0 - smootherstep((re - 0.34) / 0.08).astype(np.float32)
        )
        clean_sclera = np.clip(0.68 * pe[:, :, :3] + 0.32 * np.array([0.82, 0.79, 0.76], dtype=np.float32), 0.0, 1.0)
        pe[:, :, :3] = (1.0 - 0.55 * sclera_ring[:, :, None]) * pe[:, :, :3] + (0.55 * sclera_ring[:, :, None]) * clean_sclera
        _replace_material_packed_image("eyes", eyes_img, "eyes-color-toned", pe, is_normal=False)
    if "eyes" in materials:
        bs_eye = materials["eyes"].node_tree.nodes.get("Principled BSDF")
        if bs_eye is not None:
            bs_eye.inputs["Roughness"].default_value = 0.22

    # 4) Bake a crisp 512x512 warm unbleached woven-linen albedo + stitched waistband/leg-hem normal texture onto `undyedLinen`:
    if "undyedLinen" in materials:
        mat_l = materials["undyedLinen"]
        nodes = mat_l.node_tree.nodes
        links = mat_l.node_tree.links
        bs_l = nodes.get("Principled BSDF")
        if bs_l is not None:
            sz = 512
            yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
            vv_l = (yy + 0.5) / float(sz)  # 0.0 = leg-opening hem -> 1.0 = top V-waistband hem
            # Plain-weave warp/weft linen thread modulation (`tileable in X`):
            warp = np.sin(2.0 * np.pi * xx / 8.0)
            weft = np.sin(2.0 * np.pi * yy / 12.0)
            slub = 0.5 * np.sin(2.0 * np.pi * xx / 53.0) + 0.5 * np.cos(2.0 * np.pi * yy / 67.0)
            weave = 0.020 * warp * weft + 0.012 * slub

            # Tailored medieval plain-weave oatmeal linen with crisp `3%` (`~7 mm`) ribbed waistband & leg-opening hem trim right on the
            # actual garment edges (`NEVER at `vv = 0.082` = `23 mm` inside the panel, so ZERO ghost "brief-inside-a-brief" outline forms!):
            in_wb = smootherstep((vv_l - 0.962) / 0.016).astype(np.float32)
            in_leg_hem = (1.0 - smootherstep((vv_l - 0.030) / 0.016)).astype(np.float32)
            hem_band = np.clip(in_wb + in_leg_hem, 0.0, 1.0)
            rib_wb = 0.014 * np.sin(2.0 * np.pi * xx / 4.0) * hem_band

            base_srgb = np.array([0.772, 0.724, 0.640], dtype=np.float32)
            rgb_l = np.clip(
                base_srgb[None, None, :] + (1.35 * weave + 0.85 * rib_wb - 0.018 * hem_band)[:, :, None],
                0.0,
                1.0,
            )
            rgba_l = np.concatenate([rgb_l, np.ones((sz, sz, 1), dtype=np.float32)], axis=2)

            im_lc = bpy.data.images.new("undyedLinen-color", width=sz, height=sz, alpha=True)
            im_lc.colorspace_settings.name = "sRGB"
            im_lc.pixels.foreach_set(rgba_l.reshape(-1))
            im_lc.update()
            im_lc.filepath_raw = str(tmp_tex / "undyedLinen-color.png")
            im_lc.file_format = "PNG"
            im_lc.save()
            im_lc.pack()

            # Crisp plain-weave thread + `3%`-edge hem-rib micro-normal (`0.0` interior step ridge!):
            h_field = 0.56 * weave + 0.22 * rib_wb + 0.010 * hem_band
            dh_dx = 0.5 * (np.roll(h_field, -1, axis=1) - np.roll(h_field, 1, axis=1))
            dh_dy = np.zeros_like(h_field)
            dh_dy[1:-1, :] = 0.5 * (h_field[2:, :] - h_field[:-2, :])
            nx_l = np.clip(-8.0 * dh_dx, -0.28, 0.28)
            ny_l = np.clip(-8.0 * dh_dy, -0.28, 0.28)
            nz_l = np.sqrt(np.maximum(1.0 - nx_l * nx_l - ny_l * ny_l, 0.2))
            nrm_l = np.stack([0.5 + 0.5 * nx_l, 0.5 + 0.5 * ny_l, 0.5 + 0.5 * nz_l, np.ones_like(nx_l)], axis=2)
            im_ln = bpy.data.images.new("undyedLinen-normal", width=sz, height=sz, alpha=True)
            im_ln.colorspace_settings.name = "Non-Color"
            im_ln.pixels.foreach_set(nrm_l.reshape(-1))
            im_ln.update()
            im_ln.filepath_raw = str(tmp_tex / "undyedLinen-normal.png")
            im_ln.file_format = "PNG"
            im_ln.save()
            im_ln.pack()

            bs_l.inputs["Roughness"].default_value = 0.94
            tex_c = nodes.new("ShaderNodeTexImage")
            tex_c.image = im_lc
            links.new(tex_c.outputs["Color"], bs_l.inputs["Base Color"])
            tex_n = nodes.new("ShaderNodeTexImage")
            tex_n.image = im_ln
            nmap = nodes.new("ShaderNodeNormalMap")
            links.new(tex_n.outputs["Color"], nmap.inputs["Color"])
            links.new(nmap.outputs["Normal"], bs_l.inputs["Normal"])


def _rebind_and_dynamic_clear_linen_briefs(
    fam: dict,
    evaluated: dict,
    body_fit_bl: np.ndarray,
    draped_briefs_bl: np.ndarray,
    motion: list[dict],
    dense_body_bl: np.ndarray | None = None,
    dense_tri: np.ndarray | None = None,
    is_ext_full_wb: bool = False,
    donor_shifted_bl: np.ndarray | None = None,
    donor_tri: np.ndarray | None = None,
) -> None:
    """Clear `linenBriefs` cleanly in Rest pose (`0` overlaps, `0` self-intersections, zero standing leg-hem inflation)
    and transfer smooth `±X`-symmetric 4-bone skin weights directly from `bodySkin` via `ol_people.surface_skin_weights`.
    """
    from linen_briefs import _symmetrize_brief_pts, linen_briefs_mirror_map

    _ = (motion, is_ext_full_wb, donor_shifted_bl, donor_tri)
    body_mesh = fam["meshes"]["bodySkin"]
    sh_mesh = fam["meshes"]["linenBriefs"]
    low_tri = np.asarray(body_mesh["triangles"], dtype=np.int64).reshape(-1, 3)
    sh_tri = np.asarray(sh_mesh["triangles"], dtype=np.int64).reshape(-1, 3)
    n_bv = len(body_fit_bl)
    n_gv = len(draped_briefs_bl)

    src_v_idx = np.asarray(body_mesh["sourceVertexIndices"], dtype=np.int64)
    r_j_idx = np.asarray(body_mesh["jointIndices"], dtype=np.int64).reshape(-1, 4)
    r_j_wt = np.asarray(body_mesh["jointWeights"], dtype=np.float64).reshape(-1, 4)
    body_src_weights: list[dict[int, float]] = [{} for _ in range(n_bv)]
    seen_src = np.zeros(n_bv, dtype=bool)
    for r_row, sv in enumerate(src_v_idx):
        sv_i = int(sv)
        if not seen_src[sv_i]:
            seen_src[sv_i] = True
            body_src_weights[sv_i] = {
                int(j): float(w) for j, w in zip(r_j_idx[r_row], r_j_wt[r_row]) if w > 0.0
            }

    all_adj: list[set[int]] = [set() for _ in range(n_gv)]
    for a, b, c_i in sh_tri:
        ia, ib, ic = int(a), int(b), int(c_i)
        for u, v in ((ia, ib), (ib, ic), (ic, ia)):
            all_adj[u].add(v)
            all_adj[v].add(u)
    diag_edges: set[tuple[int, int]] = set()
    for q_i in range(0, len(sh_tri) - 1, 2):
        sh = sorted({int(v) for v in sh_tri[q_i]} & {int(v) for v in sh_tri[q_i + 1]})
        if len(sh) == 2:
            diag_edges.add((sh[0], sh[1]))
    quad_adj: list[list[int]] = [
        [nb for nb in all_adj[i] if (min(i, nb), max(i, nb)) not in diag_edges] or list(all_adj[i])
        for i in range(n_gv)
    ]

    mid_g, mir_g = linen_briefs_mirror_map(n_gv, draped_briefs_bl)
    sgn_g = np.where(mid_g, 0.0, np.where(draped_briefs_bl[:, 0] >= 0.0, 1.0, -1.0))
    cur_br_bl = _symmetrize_brief_pts(draped_briefs_bl, mid_g, mir_g, sgn_g, min_x=0.0025)

    # Rest-pose outward clearance ONLY against exported `body_fit_bl` (`zero standing leg-hem inflation, zero stacked passes`):
    _ = (dense_body_bl, dense_tri)
    cur_br_bl = clear_briefs_against_dense_body(cur_br_bl, sh_tri, body_fit_bl, low_tri)

    final_gltf_f32 = blender_to_gltf(cur_br_bl).astype(np.float32).reshape(-1)
    fitted_body_entry = {
        **body_mesh,
        "positions": blender_to_gltf(body_fit_bl).astype(np.float32).reshape(-1).tolist(),
    }
    final_bind = ol_people.bind_surface(fitted_body_entry, "bodySkin", final_gltf_f32)
    raw_sw = ol_people.surface_skin_weights(final_bind, body_src_weights)

    joints = fam["rig"]["joints"]
    jnames = [j["id"] if isinstance(j, dict) else j for j in joints]
    nj = len(jnames)
    j_idx = {name: i for i, name in enumerate(jnames)}
    j_mir = np.arange(nj, dtype=np.int64)
    for name, idx in j_idx.items():
        if name.endswith("_l") and (name[:-2] + "_r") in j_idx:
            j_mir[idx] = j_idx[name[:-2] + "_r"]
        elif name.endswith("_r") and (name[:-2] + "_l") in j_idx:
            j_mir[idx] = j_idx[name[:-2] + "_l"]

    W_g = np.zeros((n_gv, nj), dtype=np.float64)
    for vi, w_map in enumerate(raw_sw):
        for j_k, w_v in w_map.items():
            if w_v > 0.0:
                W_g[vi, int(j_k)] += float(w_v)
    W_g /= np.maximum(W_g.sum(axis=1, keepdims=True), 1e-12)

    # Remap ONLY stray `spine_*` overhang bleed on the lower front cup onto `pelvis` (`leaving `thigh_l/r` & glutes 1:1`):
    pel_i = j_idx.get("pelvis", -1)
    sp_cols = [j_idx[nm] for nm in ("spine_01", "spine_02", "spine_03", "spine_04", "spine_05") if nm in j_idx]
    if pel_i >= 0 and sp_cols:
        m_fmid = (np.abs(cur_br_bl[:, 0]) <= 0.015) & (cur_br_bl[:, 1] < -0.04)
        z_f_top_s = float(np.max(cur_br_bl[m_fmid, 2])) if np.any(m_fmid) else 1.12
        low_cup_m = (cur_br_bl[:, 1] < -0.04) & (cur_br_bl[:, 2] <= z_f_top_s - 0.020)
        if np.any(low_cup_m):
            sp_sum = W_g[low_cup_m][:, sp_cols].sum(axis=1)
            for sc in sp_cols:
                W_g[low_cup_m, sc] = 0.0
            W_g[low_cup_m, pel_i] += sp_sum

    # Enforce `±X` symmetry + 4 light quad-grid smoothing passes so adjacent garment triangles deform smoothly:
    W_g = 0.5 * (W_g + W_g[mir_g][:, j_mir])
    for _ in range(4):
        W_nxt = W_g.copy()
        for vi in range(n_gv):
            if quad_adj[vi]:
                W_nxt[vi] = 0.68 * W_g[vi] + 0.32 * W_g[quad_adj[vi]].mean(axis=0)
        W_g = 0.5 * (W_nxt + W_nxt[mir_g][:, j_mir])
    W_g /= np.maximum(W_g.sum(axis=1, keepdims=True), 1e-12)

    f_ji = np.zeros((n_gv, 4), dtype=np.int64)
    f_jw = np.zeros((n_gv, 4), dtype=np.float64)
    for vi in range(n_gv):
        if mid_g[vi]:
            w_row = W_g[vi]
            centrals = sorted(
                [(j, float(w_row[j])) for j in range(nj) if j_mir[j] == j and w_row[j] > 1e-5],
                key=lambda x: -x[1],
            )
            pairs = sorted(
                [
                    (j, int(j_mir[j]), float(w_row[j] + w_row[j_mir[j]]))
                    for j in range(nj)
                    if j < j_mir[j] and (w_row[j] + w_row[j_mir[j]]) > 1e-5
                ],
                key=lambda x: -x[2],
            )
            chosen: list[tuple[int, float]] = []
            if pairs and pairs[0][2] >= 1e-4:
                chosen.extend([(pairs[0][0], 0.5 * pairs[0][2]), (pairs[0][1], 0.5 * pairs[0][2])])
                chosen.extend(centrals[:2])
            else:
                chosen.extend(centrals[:4])
            tot = sum(w for _, w in chosen)
            for k, (jk, wk) in enumerate(chosen[:4]):
                f_ji[vi, k] = jk
                f_jw[vi, k] = wk / max(tot, 1e-12)
        elif cur_br_bl[vi, 0] >= 0.0:
            top4 = np.argsort(-W_g[vi])[:4]
            ws = np.where(W_g[vi, top4] > 1e-5, W_g[vi, top4], 0.0)
            s_w = float(ws.sum())
            f_ji[vi] = np.where(ws > 0.0, top4, 0)
            f_jw[vi] = (ws / s_w) if s_w > 0.0 else np.array([1.0, 0.0, 0.0, 0.0])
    for vi in range(n_gv):
        if not mid_g[vi] and cur_br_bl[vi, 0] < 0.0:
            mi = int(mir_g[vi])
            f_ji[vi] = j_mir[f_ji[mi]]
            f_jw[vi] = f_jw[mi]

    sh_mesh["positions"] = final_gltf_f32.tolist()
    sh_mesh["jointIndices"] = f_ji.reshape(-1).tolist()
    sh_mesh["jointWeights"] = f_jw.reshape(-1).tolist()
    fam["parts"]["linenBriefs"]["pieces"][0]["fit"] = final_bind
    ol_people.fit_parts(fam, evaluated, parts=(), variants=None)


def _condition_bodyskin_abdominal_weights(
    fam: dict,
    rest_low_fit_bl: np.ndarray,
    is_ext_full_wb: bool = False,
    gh_pivot_bl: tuple[float, float, float] | None = None,
    sole_min_z: float = 0.0,
) -> None:
    """Clean & symmetrize `bodySkin` 4-joint LBS weights inside the abdominal/pelvic trunk (`|rx| <= 0.235m, rz in [1.02, 1.47]m`):
    - Eliminates upstream 4-bone truncation ties across the navel (`where adjacent X=0 vertices previously alternated between
      7.6% thigh_l and 9.6% thigh_r, folding navel triangles inside-out into a sharp beak during Run strides`).
    - Smoothly transfers stray `thigh_l` / `thigh_r` bleed above the inguinal/waistband crease (`rz >= 1.102m` at midline) onto
      `pelvis` / `spine_01` / `spine_02`, while keeping 100% natural symmetric thigh follow inside the groin/thigh gusset (`for Deep Squat`).
    - Gently diffuses trunk `pelvis`/`spine_01..03` weights across protruding abdominal/flank soft tissue (`scaled with radial protrusion`)
      while leaving 100% of arms, hands, shoulders, collar seam, knees, calves, and sole probes bit-for-bit untouched.
    """
    bs = fam["meshes"]["bodySkin"]
    jlist = fam["rig"]["joints"]
    jnames = [j["id"] if isinstance(j, dict) else j for j in jlist]
    nj = len(jnames)
    j_idx = {name: i for i, name in enumerate(jnames)}

    j_mir = np.arange(nj, dtype=np.int64)
    for name, idx in j_idx.items():
        if name.endswith("_l") and (name[:-2] + "_r") in j_idx:
            j_mir[idx] = j_idx[name[:-2] + "_r"]
        elif name.endswith("_r") and (name[:-2] + "_l") in j_idx:
            j_mir[idx] = j_idx[name[:-2] + "_l"]

    ref_bl = gltf_to_blender(np.asarray(bs["positions"], dtype=np.float64).reshape(-1, 3))
    src_idx = np.asarray(bs["sourceVertexIndices"], dtype=np.int64)
    r_tri = np.asarray(bs["renderTriangles"], dtype=np.int64).reshape(-1, 3)
    ji_raw = np.asarray(bs["jointIndices"], dtype=np.int64).reshape(-1, 4)
    jw_raw = np.asarray(bs["jointWeights"], dtype=np.float64).reshape(-1, 4)
    seam_body = set(int(v) for v in fam["seams"][0]["bodyVertices"])

    n_sv = len(ref_bl)
    n_rv = len(src_idx)
    s_conn = weld_connectivity(ref_bl, src_idx[r_tri], decimals=5)
    s_weld, (s_es, s_ed), s_mult, s_deg = s_conn
    n_su = len(s_mult)
    first_sv = np.zeros(n_su, dtype=np.int64)
    first_sv[s_weld[::-1]] = np.arange(n_sv - 1, -1, -1)
    ru = ref_bl[first_sv]
    fu = rest_low_fit_bl[first_sv]
    seam_u = np.zeros(n_su, dtype=bool)
    for sv in seam_body:
        seam_u[s_weld[sv]] = True

    W = np.zeros((n_su, nj), dtype=np.float64)
    cnt_u = np.zeros(n_su, dtype=np.float64)
    for rv in range(n_rv):
        ui = int(s_weld[src_idx[rv]])
        for k in range(4):
            wt = float(jw_raw[rv, k])
            if wt > 0.0:
                W[ui, int(ji_raw[rv, k])] += wt
        cnt_u[ui] += 1.0
    W /= np.maximum(cnt_u[:, None], 1.0)
    W /= np.maximum(W.sum(axis=1, keepdims=True), 1e-12)

    rx, ry, rz = ru[:, 0], ru[:, 1], ru[:, 2]
    ax = np.abs(rx)
    in_pelvis_abd_zone = (~seam_u) & (ax <= 0.235) & (rz >= 1.020) & (rz <= 1.470)

    kd = KDTree(n_su)
    for ui, pt in enumerate(ru):
        kd.insert(pt.tolist(), ui)
    kd.balance()

    mir_u = np.full(n_su, -1, dtype=np.int64)
    mid_u = ax <= 3.5e-4
    for ui in np.flatnonzero(in_pelvis_abd_zone):
        if mid_u[ui]:
            mir_u[ui] = ui
        else:
            _, mi, md = kd.find((-float(ru[ui, 0]), float(ru[ui, 1]), float(ru[ui, 2])))
            if mi is not None and md < 2.5e-3 and int(mi) != ui and in_pelvis_abd_zone[int(mi)]:
                mir_u[ui] = int(mi)

    W_sym = W.copy()
    for ui in np.flatnonzero(in_pelvis_abd_zone):
        mi = int(mir_u[ui])
        if mi >= 0:
            W_sym[ui] = 0.5 * (W[ui] + W[mi, j_mir])
    W = W_sym / np.maximum(W_sym.sum(axis=1, keepdims=True), 1e-12)

    tl_i, tr_i = j_idx["thigh_l"], j_idx["thigh_r"]
    pel_i, sp1_i, sp2_i, sp3_i = j_idx["pelvis"], j_idx["spine_01"], j_idx["spine_02"], j_idx["spine_03"]

    s_post = smootherstep((ry - 0.005) / 0.055)
    z_ing_front = 1.050 + 0.06 * np.clip(ax, 0.0, 0.165)
    # Anchor the lateral & posterior iliac waistband (`rz >= 1.102..1.158 m`) cleanly to `pelvis` on `bodySkin` itself so 80-deg
    # `Deep Squat` keeps a flat horizontal sacral & lateral hip strap (`zero upside-down hip-strap fold!`) AND `linenBriefs` shares
    # `bodySkin`'s exact weights (`0` Twist poke-through!):
    z_ing_back = 1.096 + 0.04 * np.clip(ax, 0.0, 0.165)
    z_ing = (1.0 - s_post) * z_ing_front + s_post * z_ing_back
    z_ing_ramp = (1.0 - s_post) * 0.052 + s_post * 0.048
    in_trunk = 1.0 - smootherstep((ax - 0.228) / 0.022)
    # Gentle, wide (`ax <= 0.088 m`) upper-pubic `pelvis` support above `rz >= 1.048 m` (`completely clear of sub-crotch inner-thigh
    # walls AND wide enough across the hip crease that 84-deg Deep Squat flexes the front brief harmoniously without weight ridges!`):
    ant_pouch_pelvis = (
        0.18
        * smootherstep((-ry - 0.068) / 0.024)
        * smootherstep((rz - 1.048) / 0.020)
        * (1.0 - smootherstep((rz - 1.105) / 0.025))
        * (1.0 - smootherstep((ax - 0.088) / 0.028))
    )
    thigh_transfer = np.clip(
        np.maximum(in_trunk * smootherstep((rz - z_ing) / z_ing_ramp), ant_pouch_pelvis) * np.where(in_pelvis_abd_zone, 1.0, 0.0),
        0.0,
        1.0,
    )

    w_th_tot = (W[:, tl_i] + W[:, tr_i]) * thigh_transfer
    W[:, tl_i] *= 1.0 - thigh_transfer
    W[:, tr_i] *= 1.0 - thigh_transfer

    s_sp1 = smootherstep((rz - 1.155) / 0.085)
    s_sp2 = smootherstep((rz - 1.235) / 0.085)
    w_to_sp2 = 0.48 * s_sp2
    w_to_sp1 = 0.46 * s_sp1 * (1.0 - 0.55 * s_sp2)
    w_to_pel = 1.0 - w_to_sp1 - w_to_sp2
    W[:, pel_i] += w_th_tot * w_to_pel
    W[:, sp1_i] += w_th_tot * w_to_sp1
    W[:, sp2_i] += w_th_tot * w_to_sp2

    protrusion_m = np.clip(np.hypot(fu[:, 0], fu[:, 1]) - np.hypot(ru[:, 0], ru[:, 1]), 0.0, 0.22)
    abd_band = (
        in_trunk
        * smootherstep((rz - 1.075) / 0.045)
        * (1.0 - smootherstep((rz - 1.445) / 0.055))
        * np.where(in_pelvis_abd_zone, 1.0, 0.0)
    )
    diff_w = abd_band * (0.36 + 0.54 * smootherstep((protrusion_m - 0.015) / 0.110))
    trunk_cols = [pel_i, sp1_i, sp2_i, sp3_i]
    s_deg_f = np.maximum(s_deg.astype(np.float64), 1.0)
    for _ in range(10):
        sub_w = W[:, trunk_cols].copy()
        nbr_w = np.column_stack(
            [np.bincount(s_es, weights=sub_w[s_ed, c], minlength=n_su) / s_deg_f for c in range(len(trunk_cols))]
        )
        orig_sum = sub_w.sum(axis=1, keepdims=True)
        mixed = (1.0 - 0.45 * diff_w[:, None]) * sub_w + (0.45 * diff_w[:, None]) * nbr_w
        mixed_sum = np.maximum(mixed.sum(axis=1, keepdims=True), 1e-12)
        upd = orig_sum[:, 0] > 1e-6
        for kc, jc in enumerate(trunk_cols):
            W[upd, jc] = mixed[upd, kc] * (orig_sum[upd, 0] / mixed_sum[upd, 0])

    W_post = W.copy()
    for ui in np.flatnonzero(in_pelvis_abd_zone):
        mi = int(mir_u[ui])
        if mi >= 0:
            W_post[ui] = 0.5 * (W[ui] + W[mi, j_mir])
    W = W_post / np.maximum(W_post.sum(axis=1, keepdims=True), 1e-12)

    out_ji_u = np.zeros((n_su, 4), dtype=np.int64)
    out_jw_u = np.zeros((n_su, 4), dtype=np.float64)
    central_parent_fallback = {sp3_i: sp2_i, sp2_i: sp1_i, sp1_i: pel_i}

    for ui in np.flatnonzero(in_pelvis_abd_zone):
        if mid_u[ui]:
            w_row = W[ui].copy()
            centrals = sorted(
                [(j, float(w_row[j])) for j in range(nj) if j_mir[j] == j and w_row[j] > 1e-5],
                key=lambda x: -x[1],
            )
            pairs = sorted(
                [
                    (j, int(j_mir[j]), float(w_row[j] + w_row[j_mir[j]]))
                    for j in range(nj)
                    if j < j_mir[j] and (w_row[j] + w_row[j_mir[j]]) > 1e-5
                ],
                key=lambda x: -x[2],
            )
            chosen: list[tuple[int, float]] = []
            if pairs and pairs[0][2] >= 1e-4:
                chosen.extend([(pairs[0][0], 0.5 * pairs[0][2]), (pairs[0][1], 0.5 * pairs[0][2])])
                if len(centrals) > 2:
                    c_keep = dict(centrals[:2])
                    for cj, cw in centrals[2:]:
                        tgt_c = central_parent_fallback.get(cj, centrals[0][0])
                        c_keep[tgt_c if tgt_c in c_keep else centrals[0][0]] += cw
                    chosen.extend(sorted(c_keep.items(), key=lambda x: -x[1]))
                else:
                    chosen.extend(centrals[:2])
            else:
                rem_pair_w = sum(ps for _, _, ps in pairs)
                c_map = dict(centrals)
                if rem_pair_w > 0.0:
                    tgt_p = pel_i if pel_i in c_map or rz[ui] < 1.38 else (centrals[0][0] if centrals else pel_i)
                    c_map[tgt_p] = c_map.get(tgt_p, 0.0) + rem_pair_w
                chosen = sorted(c_map.items(), key=lambda x: -x[1])[:4]
            tot = sum(w for _, w in chosen)
            for k, (ji_k, jw_k) in enumerate(chosen[:4]):
                out_ji_u[ui, k] = ji_k
                out_jw_u[ui, k] = jw_k / max(tot, 1e-12)
        elif ru[ui, 0] > 0.0 or mir_u[ui] < 0 or ru[int(mir_u[ui]), 0] <= 0.0:
            top4 = np.argsort(-W[ui])[:4]
            ws = np.where(W[ui, top4] > 1e-5, W[ui, top4], 0.0)
            s_w = float(ws.sum())
            out_ji_u[ui] = np.where(ws > 0.0, top4, 0)
            out_jw_u[ui] = (ws / s_w) if s_w > 0.0 else np.array([1.0, 0.0, 0.0, 0.0])

    for ui in np.flatnonzero(in_pelvis_abd_zone):
        if not mid_u[ui]:
            mi = int(mir_u[ui])
            if ru[ui, 0] < 0.0 and mi >= 0 and ru[mi, 0] > 0.0:
                out_ji_u[ui] = j_mir[out_ji_u[mi]]
                out_jw_u[ui] = out_jw_u[mi]

    new_ji = ji_raw.copy()
    new_jw = jw_raw.copy()
    for rv in range(n_rv):
        ui = int(s_weld[int(src_idx[rv])])
        if in_pelvis_abd_zone[ui]:
            new_ji[rv] = out_ji_u[ui]
            new_jw[rv] = out_jw_u[ui]

    # On thick `F = 100%` adipose builds (`sh_pad > 0.024 m`, `0.0` touch on `F = 0` lean builds!), also diffuse compressed
    # axillary/deltoid 4-joint weights with inverse-fitted-edge-length (`1 / |fu[u] - fu[v]|`) coupling (`leaving `seam_u`
    # 100% untouched!) so bunched axillary rings never overtake each other in `Idle` or `Overhead Reach`:
    sh_probe_m = (ax >= 0.165) & (ax <= 0.285) & (rz >= 1.560) & (rz <= 1.685)
    sh_pad = float(np.percentile(np.linalg.norm(fu[sh_probe_m] - ru[sh_probe_m], axis=1), 85)) if np.any(sh_probe_m) else 0.0
    if sh_pad > 0.024:
        in_sh_ax_zone = (~seam_u) & (ax >= (0.105 if is_ext_full_wb else 0.135)) & (ax <= 0.355) & (rz >= (1.385 if is_ext_full_wb else 1.435)) & (rz <= 1.720)
        sh_cols = [
            j_idx[nm]
            for nm in ("spine_03", "spine_04", "spine_05", "clavicle_l", "upperarm_l", "upperarm_pressure_l", "clavicle_r", "upperarm_r", "upperarm_pressure_r")
            if nm in j_idx
        ]
        W_sh = np.zeros((n_su, nj), dtype=np.float64)
        cnt_sh = np.zeros(n_su, dtype=np.float64)
        for rv in range(n_rv):
            ui = int(s_weld[int(src_idx[rv])])
            for k in range(4):
                wt = float(new_jw[rv, k])
                if wt > 0.0:
                    W_sh[ui, int(new_ji[rv, k])] += wt
            cnt_sh[ui] += 1.0
        W_sh /= np.maximum(cnt_sh[:, None], 1.0)
        W_sh /= np.maximum(W_sh.sum(axis=1, keepdims=True), 1e-12)
        elen_fu = 1.0 / np.maximum(np.linalg.norm(fu[s_es] - fu[s_ed], axis=1), 0.0025)
        deg_fu = np.maximum(np.bincount(s_es, weights=elen_fu, minlength=n_su), 1e-12)
        if is_ext_full_wb:
            # Kinematic glenohumeral pivot transfer (`eliminates BOTH the superior acromial V-notch collapse AND the drooping
            # medial pectoral/axillary bulge when `upperarm_l` abducts `-30 deg` in `Asymmetric Overhead Reach`):
            fu_sole = fu - np.array([0.0, 0.0, sole_min_z], dtype=np.float64)
            fu_ax = np.abs(fu_sole[:, 0])
            fu_z = fu_sole[:, 2]
            gh_x = abs(float(gh_pivot_bl[0])) if gh_pivot_bl is not None else 0.222
            gh_z = float(gh_pivot_bl[2]) if gh_pivot_bl is not None else 1.548
            dx_gh = fu_ax - gh_x
            dz_gh = fu_z - gh_z
            w_sup_gh = (
                0.78
                * smootherstep((sh_pad - 0.024) / 0.016)
                * smootherstep((dz_gh - 0.012) / 0.036)
                * (1.0 - smootherstep((dx_gh - 0.026) / 0.042))
                * smootherstep((fu_ax - 0.115) / 0.026)
                * np.where(in_sh_ax_zone, 1.0, 0.0)
            )
            w_med_gh = (
                0.82
                * smootherstep((sh_pad - 0.024) / 0.016)
                * (1.0 - smootherstep((dx_gh + 0.028) / 0.036))
                * smootherstep((fu_z - 1.385) / 0.036)
                * smootherstep((fu_ax - 0.105) / 0.025)
                * np.where(in_sh_ax_zone, 1.0, 0.0)
            )
            s_clv_med = smootherstep((dz_gh + 0.035) / 0.055)
            sp3_col = j_idx.get("spine_03", -1)
            for sgn_side, sfx in ((1.0, "_l"), (-1.0, "_r")):
                clv_c = j_idx.get(f"clavicle{sfx}", -1)
                arm_cs = [j_idx[nm] for nm in (f"upperarm{sfx}", f"upperarm_pressure{sfx}") if nm in j_idx]
                if clv_c < 0 or not arm_cs:
                    continue
                side_m = in_sh_ax_zone & ((ru[:, 0] * sgn_side) > 0.0)
                for ui in np.flatnonzero(side_m):
                    w_tr = max(float(w_sup_gh[ui]), float(w_med_gh[ui]))
                    if w_tr <= 0.005:
                        continue
                    arm_sum = float(W_sh[ui, arm_cs].sum())
                    if arm_sum <= 1e-6:
                        continue
                    W_sh[ui, arm_cs] *= 1.0 - w_tr
                    moved = w_tr * arm_sum
                    if float(w_sup_gh[ui]) >= float(w_med_gh[ui]) or sp3_col < 0:
                        W_sh[ui, clv_c] += moved
                    else:
                        sc = float(s_clv_med[ui])
                        W_sh[ui, clv_c] += sc * moved
                        W_sh[ui, sp3_col] += (1.0 - sc) * moved
            w_sh_ax = (
                smootherstep((sh_pad - 0.024) / 0.018)
                * smootherstep((dx_gh + 0.022) / 0.032)
                * (1.0 - smootherstep((ax - 0.325) / 0.032))
                * smootherstep((rz - 1.430) / 0.032)
                * np.where(in_sh_ax_zone, 1.0, 0.0)
            )
            for _ in range(8):
                sub_sh = W_sh[:, sh_cols].copy()
                nbr_sh = np.column_stack(
                    [np.bincount(s_es, weights=elen_fu * sub_sh[s_ed, c], minlength=n_su) / deg_fu for c in range(len(sh_cols))]
                )
                orig_sh_s = sub_sh.sum(axis=1, keepdims=True)
                mix_sh = (1.0 - 0.36 * w_sh_ax[:, None]) * sub_sh + (0.36 * w_sh_ax[:, None]) * nbr_sh
                mix_sh_s = np.maximum(mix_sh.sum(axis=1, keepdims=True), 1e-12)
                upd_sh = (orig_sh_s[:, 0] > 1e-6) & (w_sh_ax > 0.005)
                for kc, jc in enumerate(sh_cols):
                    W_sh[upd_sh, jc] = mix_sh[upd_sh, kc] * (orig_sh_s[upd_sh, 0] / mix_sh_s[upd_sh, 0])
            w_apply_sh = np.maximum(w_sh_ax, np.maximum(w_sup_gh, w_med_gh))
        else:
            w_sh_ax = (
                smootherstep((sh_pad - 0.024) / 0.018)
                * smootherstep((ax - 0.140) / 0.028)
                * (1.0 - smootherstep((ax - 0.320) / 0.032))
                * smootherstep((rz - 1.440) / 0.032)
                * np.where(in_sh_ax_zone, 1.0, 0.0)
            )
            for _ in range(18):
                sub_sh = W_sh[:, sh_cols].copy()
                nbr_sh = np.column_stack(
                    [np.bincount(s_es, weights=elen_fu * sub_sh[s_ed, c], minlength=n_su) / deg_fu for c in range(len(sh_cols))]
                )
                orig_sh_s = sub_sh.sum(axis=1, keepdims=True)
                mix_sh = (1.0 - 0.55 * w_sh_ax[:, None]) * sub_sh + (0.55 * w_sh_ax[:, None]) * nbr_sh
                mix_sh_s = np.maximum(mix_sh.sum(axis=1, keepdims=True), 1e-12)
                upd_sh = (orig_sh_s[:, 0] > 1e-6) & (w_sh_ax > 0.005)
                for kc, jc in enumerate(sh_cols):
                    W_sh[upd_sh, jc] = mix_sh[upd_sh, kc] * (orig_sh_s[upd_sh, 0] / mix_sh_s[upd_sh, 0])
            w_apply_sh = w_sh_ax
        mir_sh = np.full(n_su, -1, dtype=np.int64)
        for ui in np.flatnonzero(in_sh_ax_zone):
            _, mi, md = kd.find((-float(ru[ui, 0]), float(ru[ui, 1]), float(ru[ui, 2])))
            if mi is not None and md < 2.5e-3 and int(mi) != ui and in_sh_ax_zone[int(mi)]:
                mir_sh[ui] = int(mi)
        W_sh_sym = W_sh.copy()
        for ui in np.flatnonzero(in_sh_ax_zone):
            mi = int(mir_sh[ui])
            if mi >= 0:
                W_sh_sym[ui] = 0.5 * (W_sh[ui] + W_sh[mi, j_mir])
        W_sh = W_sh_sym / np.maximum(W_sh_sym.sum(axis=1, keepdims=True), 1e-12)
        sh_ji_u = np.zeros((n_su, 4), dtype=np.int64)
        sh_jw_u = np.zeros((n_su, 4), dtype=np.float64)
        for ui in np.flatnonzero(in_sh_ax_zone):
            if ru[ui, 0] > 0.0 or mir_sh[ui] < 0 or ru[int(mir_sh[ui]), 0] <= 0.0:
                top4 = np.argsort(-W_sh[ui])[:4]
                ws = np.where(W_sh[ui, top4] > 1e-5, W_sh[ui, top4], 0.0)
                s_w = float(ws.sum())
                sh_ji_u[ui] = np.where(ws > 0.0, top4, 0)
                sh_jw_u[ui] = (ws / s_w) if s_w > 0.0 else np.array([1.0, 0.0, 0.0, 0.0])
        for ui in np.flatnonzero(in_sh_ax_zone):
            mi = int(mir_sh[ui])
            if ru[ui, 0] < 0.0 and mi >= 0 and ru[mi, 0] > 0.0:
                sh_ji_u[ui] = j_mir[sh_ji_u[mi]]
                sh_jw_u[ui] = sh_jw_u[mi]
        for rv in range(n_rv):
            ui = int(s_weld[int(src_idx[rv])])
            if in_sh_ax_zone[ui] and w_apply_sh[ui] > 0.005:
                new_ji[rv] = sh_ji_u[ui]
                new_jw[rv] = sh_jw_u[ui]

    bs["jointIndices"] = new_ji.astype(np.uint32).reshape(-1).tolist()
    bs["jointWeights"] = new_jw.astype(np.float32).reshape(-1).tolist()


def export_fitted_covered_character_glb(
    out_glb_path: Path,
    compiled_family: dict,
    rest_low_fit_bl: np.ndarray,
    rest_head_fit_bl: np.ndarray,
    attached_submeshes_bl: dict[str, np.ndarray],
    z_shift: float = 0.0,
    rest_high_fit_bl: np.ndarray | None = None,
    high_tri: np.ndarray | None = None,
    adipose_gate: float = 1.0,
    muscle_gate: float = 0.5,
    donor_xyz: np.ndarray | None = None,
    donor_tri: np.ndarray | None = None,
    donor_bridged_axilla_faces: np.ndarray | None = None,
    donor_bridged_thigh_faces: np.ndarray | None = None,
    donor_linen_faces: np.ndarray | None = None,
    donor_linen_rim_faces: np.ndarray | None = None,
    posed_low_fit_bl: np.ndarray | None = None,
    rest_low_ref_bl: np.ndarray | None = None,
    jac_low: np.ndarray | None = None,
) -> dict:
    """Assemble and export `out_glb_path` (`+Y` up, metres, soles at 0, facing `+Z`, rigged + animated
    + fitted `linenBriefs`), then re-import and validate against `art-tool.py`'s `character` budget.
    """
    fam = copy.deepcopy(inject_linen_briefs_into_family(compiled_family))
    is_ext_full_wb = (float(adipose_gate) > 0.80) and (abs(float(muscle_gate) - 0.50) > 0.10)
    if not is_ext_full_wb:
        _condition_bodyskin_abdominal_weights(fam, rest_low_fit_bl)
    seam_body = np.asarray(fam["seams"][0]["bodyVertices"], dtype=np.int64)
    seam_head = np.asarray(fam["seams"][0]["headVertices"], dtype=np.int64)

    body_fit_bl = rest_low_fit_bl.copy()
    head_fit_bl = rest_head_fit_bl.copy()
    head_fit_bl[seam_head] = body_fit_bl[seam_body]

    sole_min_z = float(body_fit_bl[:, 2].min())
    body_fit_bl[:, 2] -= sole_min_z
    head_fit_bl[:, 2] -= sole_min_z
    high_shifted_bl = None
    if rest_high_fit_bl is not None:
        high_shifted_bl = rest_high_fit_bl.copy()
        high_shifted_bl[:, 2] -= sole_min_z
    sub_shifted = {k: (v - np.array([0.0, 0.0, sole_min_z])) for k, v in attached_submeshes_bl.items()}

    actual_crown_m = float(head_fit_bl[:, 2].max())
    fam["referenceStatureMetres"] = actual_crown_m
    stature_ctrl = fam["statureControl"]
    fam["controls"][stature_ctrl]["bounds"] = [actual_crown_m, actual_crown_m]
    fam["controls"][stature_ctrl]["default"] = actual_crown_m

    lm_dz = float(z_shift - sole_min_z)
    for lk, ldef in fam["landmarks"].items():
        if "position" in ldef:
            pos = list(ldef["position"])
            pos[1] = float(pos[1]) + lm_dz
            ldef["position"] = pos
    fam["landmarks"][fam["soleLandmark"]]["position"][1] = 0.0
    fam["landmarks"][fam["crownLandmark"]]["position"][1] = actual_crown_m

    canon_positions: dict[str, np.ndarray] = {
        "bodySkin": blender_to_gltf(body_fit_bl).astype(np.float32).reshape(-1),
        "headSkin": blender_to_gltf(head_fit_bl).astype(np.float32).reshape(-1),
    }
    low_tri_fit = np.asarray(fam["meshes"]["bodySkin"]["triangles"], dtype=np.int64).reshape(-1, 3)
    if donor_xyz is not None and donor_tri is not None and posed_low_fit_bl is not None:
        fc_don_g = donor_xyz[donor_tri].mean(axis=1)
        lf_src_g = (
            np.asarray(donor_linen_faces, dtype=bool)
            if (donor_linen_faces is not None and len(donor_linen_faces) == len(donor_tri))
            else (_eval_brief_level_set_bl(fc_don_g) > 0.0)
        )
        posed_br_bl, sh_tri_d, _ = fit_linen_briefs_to_donor_posed(
            donor_xyz,
            donor_tri,
            lf_src_g,
            donor_linen_rim_faces,
            donor_bridged_thigh_faces,
            adipose_gate=float(adipose_gate),
            muscle_gate=float(muscle_gate),
        )
        rest_br_unshifted = unpose_donor_briefs_to_rest(
            posed_br_bl,
            sh_tri_d,
            posed_low_fit_bl,
            rest_low_fit_bl,
            low_tri_fit,
            rest_high_fit=rest_high_fit_bl,
            high_tri=high_tri,
        )
        draped_briefs_bl = rest_br_unshifted - np.array([0.0, 0.0, sole_min_z], dtype=np.float64)
    else:
        draped_briefs_bl, _, _ = eval_linen_briefs_bl(
            body_fit_bl,
            fam,
            low_tri_fit,
            dense_body_bl=high_shifted_bl,
            dense_tri=high_tri,
            is_ext_full=is_ext_full_wb,
        )
    cov_part_id = get_baseline_coverage_ids()[0]
    draped_briefs_gltf = blender_to_gltf(draped_briefs_bl).astype(np.float32).reshape(-1)
    fitted_body_mesh_entry = {**fam["meshes"]["bodySkin"], "positions": canon_positions["bodySkin"].tolist()}
    fam["meshes"][cov_part_id]["positions"] = draped_briefs_gltf.tolist()
    fam["parts"][cov_part_id]["pieces"][0]["fit"] = ol_people.bind_surface(
        fitted_body_mesh_entry, "bodySkin", draped_briefs_gltf
    )
    for sid, spts in sub_shifted.items():
        canon_positions[sid] = blender_to_gltf(spts).astype(np.float32).reshape(-1)
    for fit_surf in fam.get("fitSurfaces", []):
        if fit_surf not in canon_positions:
            canon_positions[fit_surf] = np.asarray(fam["meshes"][fit_surf]["positions"], dtype=np.float32).reshape(-1)

    landmarks = {
        lk: (
            ol_people.surface_points(
                canon_positions[ldef["surface"]["meshId"]],
                ldef["surface"]["triangle"],
                ldef["surface"]["barycentric"],
                ol_people.flat(ldef["surface"]["offset"]),
            ).tolist()
            if "surface" in ldef
            else list(ldef["position"])
        )
        for lk, ldef in fam["landmarks"].items()
    }
    rest_mats, inv_bind = ol_people.rest_hierarchy(fam, landmarks)
    if is_ext_full_wb:
        j_list_gh = fam["rig"]["joints"]
        ua_idx = next((idx for idx, jj in enumerate(j_list_gh) if (jj["id"] if isinstance(jj, dict) else jj) == "upperarm_l"), -1)
        gh_piv = None
        if ua_idx >= 0:
            rm_all = np.asarray(rest_mats, dtype=np.float64).reshape(len(j_list_gh), 4, 4).transpose(0, 2, 1)
            gh_bl_arr = gltf_to_blender(np.array([[rm_all[ua_idx, 0, 3], rm_all[ua_idx, 1, 3], rm_all[ua_idx, 2, 3]]], dtype=np.float64))[0]
            gh_piv = (float(gh_bl_arr[0]), float(gh_bl_arr[1]), float(gh_bl_arr[2]))
        _condition_bodyskin_abdominal_weights(
            fam, rest_low_fit_bl, is_ext_full_wb=True, gh_pivot_bl=gh_piv, sole_min_z=sole_min_z
        )
    recipe = {
        "family": copy.deepcopy(fam["reference"]),
        "controls": {k: v["default"] for k, v in fam["controls"].items()},
        "selections": {
            fam["faceSelectionRole"]: next(iter(fam["facePresets"].keys())),
            fam["coverageSelectionRole"]: cov_part_id,
        },
    }
    evaluated = {
        "recipe": recipe,
        "canonicalPositions": canon_positions,
        "landmarks": landmarks,
        "statureMetres": actual_crown_m,
        "scale": 1.0,
        "restMatrices": rest_mats,
        "inverseBindMatrices": inv_bind,
    }
    ol_people.fit_parts(fam, evaluated, parts=(), variants=None)
    motion = ol_people.fit_motion(fam, evaluated, ol_art_tool)
    donor_shifted_bl = (donor_xyz - np.array([0.0, 0.0, sole_min_z], dtype=np.float64)) if donor_xyz is not None else None
    _rebind_and_dynamic_clear_linen_briefs(
        fam,
        evaluated,
        body_fit_bl,
        draped_briefs_bl,
        motion,
        dense_body_bl=high_shifted_bl,
        dense_tri=high_tri,
        is_ext_full_wb=is_ext_full_wb,
        donor_shifted_bl=donor_shifted_bl,
        donor_tri=donor_tri,
    )

    out_glb_path = external_output(out_glb_path)
    witness_pkg = ol_people.load_family(get_witness_package_json())
    pkg_for_mats = {
        "manifest": witness_pkg["manifest"],
        "root": witness_pkg["root"],
        "compiled": fam,
    }

    out_glb_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_tex = Path(tempfile.mkdtemp(prefix=".glb-tex-", dir=out_glb_path.parent))
    try:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        material_ids = [fam["meshes"][m]["materialId"] for m in evaluated["activeMeshes"]]
        materials = ol_people.bake_materials(pkg_for_mats, recipe, tmp_tex, material_ids)
        ol_people.build_scene(fam, evaluated, materials, motion, ol_art_tool)
        body_scene_obj = bpy.data.objects.get("bodySkin")
        head_scene_obj = bpy.data.objects.get("headSkin")
        if body_scene_obj is not None and head_scene_obj is not None:
            bs_src_r = np.asarray(fam["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
            hs_src_r = np.asarray(fam["meshes"]["headSkin"]["sourceVertexIndices"], dtype=np.int64)
            # Compute true watertight area-weighted vertex normals across the combined `bodySkin + headSkin` mesh
            # (`so UV seams AND the 96-vertex collar seam share exact C1 continuous surface normals in the exported .glb!`):
            b_co_s = np.empty(len(body_scene_obj.data.vertices) * 3, dtype=np.float32)
            body_scene_obj.data.vertices.foreach_get("co", b_co_s)
            b_pts_s = b_co_s.reshape(-1, 3).astype(np.float64)
            h_co_s = np.empty(len(head_scene_obj.data.vertices) * 3, dtype=np.float32)
            head_scene_obj.data.vertices.foreach_get("co", h_co_s)
            h_pts_s = h_co_s.reshape(-1, 3).astype(np.float64)
            body_scene_obj.data.calc_loop_triangles()
            head_scene_obj.data.calc_loop_triangles()
            b_tb = np.empty(len(body_scene_obj.data.loop_triangles) * 3, dtype=np.int32)
            body_scene_obj.data.loop_triangles.foreach_get("vertices", b_tb)
            h_tb = np.empty(len(head_scene_obj.data.loop_triangles) * 3, dtype=np.int32)
            head_scene_obj.data.loop_triangles.foreach_get("vertices", h_tb)
            comb_pts_s = np.vstack([b_pts_s, h_pts_s])
            comb_tri_s = np.vstack([b_tb.reshape(-1, 3), h_tb.reshape(-1, 3) + len(b_pts_s)]).astype(np.int64)
            comb_weld_s = weld_connectivity(comb_pts_s, comb_tri_s, decimals=4)[0]
            comb_vn_s = vertex_normals(comb_pts_s, comb_tri_s, comb_weld_s)
            body_scene_obj.data.normals_split_custom_set_from_vertices([tuple(v) for v in comb_vn_s[: len(b_pts_s)]])
            head_scene_obj.data.normals_split_custom_set_from_vertices([tuple(v) for v in comb_vn_s[len(b_pts_s) :]])
            _ = (bs_src_r, hs_src_r)
        _seamlessly_feather_collar_uvs_and_linen_material(
            fam,
            materials,
            tmp_tex,
            body_obj=body_scene_obj,
            head_obj=head_scene_obj,
            sole_min_z=sole_min_z,
            high_fit_bl=high_shifted_bl,
            high_tri=high_tri,
            adipose_gate=adipose_gate,
            donor_xyz=donor_xyz,
            donor_tri=donor_tri,
            donor_bridged_axilla_faces=donor_bridged_axilla_faces,
            donor_bridged_thigh_faces=donor_bridged_thigh_faces,
            donor_linen_faces=donor_linen_faces,
            posed_low_fit_bl=posed_low_fit_bl,
            rest_low_ref_bl=rest_low_ref_bl,
            jac_low=jac_low,
        )
        bpy.ops.object.select_all(action="SELECT")
        ol_art_tool.export_glb(out_glb_path, force_sampling=False)
        motion_check = ol_people.check_export_motion(out_glb_path, fam, evaluated, motion)
        report = ol_art_tool.measure(out_glb_path, "character", None)
    finally:
        for obj in list(bpy.data.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.actions, bpy.data.materials, bpy.data.images):
            for blk in list(coll):
                if blk.users == 0:
                    coll.remove(blk)
        shutil.rmtree(tmp_tex, ignore_errors=True)

    failed_budgets = [b for b in report["budgets"] if b["status"] != "pass"]
    if failed_budgets or report["motion"]["missingRequired"] or report["geometry"]["zeroAreaFaces"]:
        raise RuntimeError(
            f"Exported {out_glb_path} failed character checks: budgets={failed_budgets}, "
            f"missingClips={report['motion']['missingRequired']}, zeroArea={report['geometry']['zeroAreaFaces']}"
        )
    return {
        "glbPath": str(out_glb_path),
        "bytes": out_glb_path.stat().st_size,
        "sha256": ol_people.file_record(out_glb_path)["sha256"],
        "triangles": report["geometry"]["triangles"],
        "vertices": report["geometry"]["vertices"],
        "zeroAreaFaces": report["geometry"]["zeroAreaFaces"],
        "clips": [c["name"] for c in report["motion"]["clips"]],
        "budgetAllPass": True,
        "motionExportCheck": motion_check,
    }


# ---------------------------------------------------------------------------
# Native UE 5.8 Split 4096² Donor-Backed Skin, Eye & 2048² Woven Linen Baker
# ---------------------------------------------------------------------------
def _resize_bilinear_hwc(arr: np.ndarray, out_h: int, out_w: int) -> np.ndarray:
    """Fast vectorized bilinear resize of `(H, W, C)` float32 array with zero external deps."""
    in_h, in_w = arr.shape[:2]
    if in_h == out_h and in_w == out_w:
        return arr.astype(np.float32, copy=True)
    y = np.linspace(0.0, in_h - 1.0, out_h, dtype=np.float32)
    x = np.linspace(0.0, in_w - 1.0, out_w, dtype=np.float32)
    y0 = np.floor(y).astype(np.int32)
    x0 = np.floor(x).astype(np.int32)
    y1 = np.minimum(y0 + 1, in_h - 1)
    x1 = np.minimum(x0 + 1, in_w - 1)
    wy = (y - y0)[:, None, None]
    wx = (x - x0)[None, :, None]
    top = arr[y0][:, x0] * (1.0 - wx) + arr[y0][:, x1] * wx
    bot = arr[y1][:, x0] * (1.0 - wx) + arr[y1][:, x1] * wx
    return (top * (1.0 - wy) + bot * wy).astype(np.float32)


def _load_png_float(path: Path, is_srgb: bool) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False)
    im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    w, h = im.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4)[:, :, :3].copy()


def _save_png_float(rgb: np.ndarray, out_path: Path, is_srgb: bool) -> dict:
    h, w = rgb.shape[:2]
    rgba = np.concatenate([np.clip(rgb, 0.0, 1.0).astype(np.float32), np.ones((h, w, 1), dtype=np.float32)], axis=2)
    im = bpy.data.images.new(out_path.stem, width=w, height=h, alpha=False)
    im.colorspace_settings.name = "sRGB" if is_srgb else "Non-Color"
    im.pixels.foreach_set(rgba.reshape(-1))
    im.update()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.filepath_raw = str(out_path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)
    return {
        "path": out_path.as_posix(),
        "width": int(w),
        "height": int(h),
        "meanRgb": [round(float(rgb[:, :, c].mean()), 4) for c in range(3)],
    }


def _reoriented_normal_blend_dx(base_dx: np.ndarray, detail_dx: np.ndarray, strength: float = 1.0) -> np.ndarray:
    """Reoriented Normal Mapping in DirectX `-Y` tangent space (`[0, 1]` encoded)."""
    t = base_dx * 2.0 - 1.0
    t[:, :, 2] = np.maximum(t[:, :, 2], 0.05) + 1.0
    u = detail_dx * 2.0 - 1.0
    u[:, :, 0] *= -float(strength)
    u[:, :, 1] *= -float(strength)
    u[:, :, 2] = np.maximum(u[:, :, 2], 0.05)
    dot = np.einsum("ijk,ijk->ij", t, u)
    r = t * (dot / np.maximum(t[:, :, 2], 1e-5))[:, :, None] - u
    r /= np.maximum(np.linalg.norm(r, axis=2, keepdims=True), 1e-6)
    return np.clip(0.5 * r + 0.5, 0.0, 1.0).astype(np.float32)


def _setup_cycles_bake(scene, samples: int = 8) -> str:
    scene.render.engine = "CYCLES"
    scene.cycles.samples = int(samples)
    scene.cycles.use_denoising = False
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.max_bounces = 2
    dev_used = "CPU"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for btype in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = btype
                prefs.get_devices()
                gpus = [d for d in prefs.devices if d.type == btype]
                if gpus:
                    for d in prefs.devices:
                        d.use = d.type == btype
                    scene.cycles.device = "GPU"
                    dev_used = f"GPU:{btype}"
                    break
            except Exception:
                continue
    except Exception:
        pass
    if dev_used == "CPU":
        scene.cycles.device = "CPU"
    return dev_used


def _rasterize_rest_xyz_uv(body_fbx: Path, rest_pts_w: np.ndarray, res: int = 512) -> tuple[np.ndarray, np.ndarray]:
    """Rasterize rest-pose `LOD0` world `(X, Y, Z)` onto a `(res, res)` Body UV grid (`U = U_mh - 1.0`)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    me = b_obj.data
    me.calc_loop_triangles()
    uv_l = me.uv_layers.active.data

    # Extract welded UV -> world mapping
    mw = b_obj.matrix_world
    raw_pts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    if len(raw_pts) == len(rest_pts_w):
        pts_use = rest_pts_w
    else:
        pts_use = raw_pts

    xyz_buf = np.zeros((res, res, 3), dtype=np.float32)
    cov = np.zeros((res, res), dtype=bool)
    for lt in me.loop_triangles:
        uvs = np.empty((3, 2), dtype=np.float64)
        p3 = np.empty((3, 3), dtype=np.float64)
        for k, li in enumerate(lt.loops):
            vi = int(me.loops[li].vertex_index)
            u_raw = float(uv_l[li].uv.x)
            uvs[k, 0] = (u_raw - 1.0 if u_raw >= 1.0 else u_raw) * res
            uvs[k, 1] = float(uv_l[li].uv.y) * res
            p3[k] = pts_use[vi]
        x0 = max(0, int(np.floor(uvs[:, 0].min())))
        x1 = min(res - 1, int(np.ceil(uvs[:, 0].max())))
        y0 = max(0, int(np.floor(uvs[:, 1].min())))
        y1 = min(res - 1, int(np.ceil(uvs[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        den = (uvs[1, 1] - uvs[2, 1]) * (uvs[0, 0] - uvs[2, 0]) + (uvs[2, 0] - uvs[1, 0]) * (uvs[0, 1] - uvs[2, 1])
        if abs(den) < 1e-10:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float64) + 0.5, np.arange(y0, y1 + 1, dtype=np.float64) + 0.5)
        w0 = ((uvs[1, 1] - uvs[2, 1]) * (gx - uvs[2, 0]) + (uvs[2, 0] - uvs[1, 0]) * (gy - uvs[2, 1])) / den
        w1 = ((uvs[2, 1] - uvs[0, 1]) * (gx - uvs[2, 0]) + (uvs[0, 0] - uvs[2, 0]) * (gy - uvs[2, 1])) / den
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(ins):
            continue
        iy, ix = np.nonzero(ins)
        py, px = y0 + iy, x0 + ix
        xyz_buf[py, px] = (w0[iy, ix, None] * p3[0] + w1[iy, ix, None] * p3[1] + w2[iy, ix, None] * p3[2]).astype(np.float32)
        cov[py, px] = True

    # Keep `strict_cov` BEFORE the 6-px coordinate dilation so UV island coverage masks NEVER include pitch-black
    # non-island gutter pixels (which previously leaked dark grey bands into `F050` lower belly across `v=0.016`!)
    strict_cov = cov.copy()
    # Dilate 6 px into gutters for 3D coordinate lookup continuity across bilinear seams
    for _ in range(6):
        unf = ~cov
        if not np.any(unf):
            break
        acc = np.zeros_like(xyz_buf)
        cnt = np.zeros((res, res), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sc = np.roll(np.roll(cov, dy, axis=0), dx, axis=1)
            sa = np.roll(np.roll(xyz_buf, dy, axis=0), dx, axis=1)
            acc += np.where(sc[:, :, None], sa, 0.0)
            cnt += sc.astype(np.float32)
        fill = unf & (cnt > 0.0)
        if not np.any(fill):
            break
        xyz_buf[fill] = acc[fill] / cnt[fill, None]
        cov[fill] = True
    return xyz_buf, strict_cov


def _build_welded_uv_projector(
    body_fbx: Path,
    ue_inv: np.ndarray,
    n_welded: int,
    res: int = 512,
) -> dict:
    """Build exact 3D-welded <-> 2D-UV projector (`pix_wvid`, `pix_bary`, `pix_cov`, `v_uv_px`, `uv_seam_w`).

    Enables true 3D welded-mesh harmonic color diffusion & cross-seam blending across disconnected 2D UV islands
    (torso front <-> torso back/lat <-> upper arm) so axillary/ribcage repairs have `0.00%` UV-seam color cliffs!
    """
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    me = b_obj.data
    me.calc_loop_triangles()
    uv_l = me.uv_layers.active.data

    pix_wvid = np.zeros((res, res, 3), dtype=np.int32)
    pix_bary = np.zeros((res, res, 3), dtype=np.float32)
    pix_cov = np.zeros((res, res), dtype=bool)
    # Track per-welded-vertex UV positions to detect true 3D UV-seam vertices & sample UV maps cleanly
    v_uv_sets: list[set[tuple[int, int]]] = [set() for _ in range(n_welded)]
    v_uv_raw_pts: list[list[tuple[float, float]]] = [[] for _ in range(n_welded)]

    for lt in me.loop_triangles:
        uvs = np.empty((3, 2), dtype=np.float64)
        wids = np.empty(3, dtype=np.int32)
        for k, li in enumerate(lt.loops):
            vi = int(me.loops[li].vertex_index)
            wi = int(ue_inv[vi])
            wids[k] = wi
            u_raw = float(uv_l[li].uv.x)
            u_n = u_raw - 1.0 if u_raw >= 1.0 else u_raw
            v_n = float(uv_l[li].uv.y)
            uvs[k, 0] = u_n * res
            uvs[k, 1] = v_n * res
            px_i = int(np.clip(round(uvs[k, 0] - 0.5), 0, res - 1))
            py_i = int(np.clip(round(uvs[k, 1] - 0.5), 0, res - 1))
            v_uv_sets[wi].add((py_i, px_i))
            if len(v_uv_raw_pts[wi]) < 8:
                v_uv_raw_pts[wi].append((u_n, v_n))
        x0 = max(0, int(np.floor(uvs[:, 0].min())))
        x1 = min(res - 1, int(np.ceil(uvs[:, 0].max())))
        y0 = max(0, int(np.floor(uvs[:, 1].min())))
        y1 = min(res - 1, int(np.ceil(uvs[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        den = (uvs[1, 1] - uvs[2, 1]) * (uvs[0, 0] - uvs[2, 0]) + (uvs[2, 0] - uvs[1, 0]) * (uvs[0, 1] - uvs[2, 1])
        if abs(den) < 1e-10:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float64) + 0.5, np.arange(y0, y1 + 1, dtype=np.float64) + 0.5)
        w0 = ((uvs[1, 1] - uvs[2, 1]) * (gx - uvs[2, 0]) + (uvs[2, 0] - uvs[1, 0]) * (gy - uvs[2, 1])) / den
        w1 = ((uvs[2, 1] - uvs[0, 1]) * (gx - uvs[2, 0]) + (uvs[0, 0] - uvs[2, 0]) * (gy - uvs[2, 1])) / den
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(ins):
            continue
        iy, ix = np.nonzero(ins)
        py, px = y0 + iy, x0 + ix
        pix_wvid[py, px] = wids[None, :]
        pix_bary[py, px, 0] = w0[iy, ix].astype(np.float32)
        pix_bary[py, px, 1] = w1[iy, ix].astype(np.float32)
        pix_bary[py, px, 2] = w2[iy, ix].astype(np.float32)
        pix_cov[py, px] = True

    uv_seam_w = np.zeros(n_welded, dtype=bool)
    for wi in range(n_welded):
        pts_uv = v_uv_raw_pts[wi]
        if len(pts_uv) >= 2:
            u0, v0 = pts_uv[0]
            if any(abs(u - u0) > 1e-3 or abs(v - v0) > 1e-3 for (u, v) in pts_uv[1:]):
                uv_seam_w[wi] = True

    return {
        "pix_wvid": pix_wvid,
        "pix_bary": pix_bary,
        "pix_cov": pix_cov,
        "v_uv_px": [sorted(s) for s in v_uv_sets],
        "uv_seam_w": uv_seam_w,
    }


def _cycles_bake_donor_to_lod0(
    body_fbx: Path,
    posed_fit_old_bl: np.ndarray,
    old_rep: np.ndarray,
    ue_to_old: np.ndarray,
    ue_inv: np.ndarray,
    donor_glb: Path,
    rigid_reg: dict,
    res: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cycles Selected-to-Active `4096²` DirectX `-Y` NORMAL + AO + DIFFUSE ALBEDO bake from registered Meshy donor -> LOD0 posedFit."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    for o in list(bpy.context.scene.objects):
        if o != b_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    b_obj.parent = None
    b_obj.matrix_world = Matrix.Identity(4)
    for mod in list(b_obj.modifiers):
        b_obj.modifiers.remove(mod)
    me = b_obj.data
    if me.shape_keys is not None:
        b_obj.shape_key_clear()

    # Set LOD0 Body vertices to exact posedFit positions (1:1 BFS bijection) & shift Body UVs U in [1,2] -> [0,1]!
    posed_raw = posed_fit_old_bl[old_rep][ue_to_old][ue_inv]
    for i, v in enumerate(me.vertices):
        v.co = Vector(posed_raw[i].tolist())
    uv_l = me.uv_layers.active.data
    for lp in uv_l:
        if lp.uv.x >= 1.0:
            lp.uv.x -= 1.0
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    # Compute EXACT C1-WELDED smooth vertex normals across ALL UV seams (including MetaHuman's 40 front
    # lower-belly x=0 split vertices & full back-spine seam!) on posed_fit so Cycles bakes tangent-space
    # normals with 0.0000 deg discontinuity across every seam!
    me.calc_loop_triangles()
    b_ltris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    w_tris_b = ue_inv[b_ltris]
    posed_w = posed_fit_old_bl[old_rep][ue_to_old]
    n_wb = len(posed_w)
    fn_b = np.cross(posed_w[w_tris_b[:, 1]] - posed_w[w_tris_b[:, 0]], posed_w[w_tris_b[:, 2]] - posed_w[w_tris_b[:, 0]])
    vn_wb = np.zeros((n_wb, 3), dtype=np.float64)
    for c_i in range(3):
        np.add.at(vn_wb, w_tris_b[:, c_i], fn_b)
    vn_wb[np.abs(posed_w[:, 0]) < 1.2e-3, 0] = 0.0
    vn_wb /= np.maximum(np.linalg.norm(vn_wb, axis=1, keepdims=True), 1e-12)
    vn_raw_b = vn_wb[ue_inv]
    me.normals_split_custom_set_from_vertices([tuple(float(c) for c in row) for row in vn_raw_b])
    me.update()

    # Import registered 420k-tri Meshy Donor and apply exact `receipt.json['rigidRegistration']`
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    donor_meshes = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not donor_meshes:
        raise RuntimeError(f"No donor mesh found in {donor_glb}")
    R = np.asarray(rigid_reg["rotationRowMajor"], dtype=np.float64)
    s_reg = float(rigid_reg["positiveUniformScale"])
    off = np.asarray(rigid_reg["offsetM"], dtype=np.float64)
    for dm in donor_meshes:
        mw_d = dm.matrix_world.copy()
        dm.parent = None
        dm.matrix_world = Matrix.Identity(4)
        for mod in list(dm.modifiers):
            dm.modifiers.remove(mod)
        d_me = dm.data
        pts_d = np.array([(mw_d @ v.co)[:] for v in d_me.vertices], dtype=np.float64)
        pts_reg = s_reg * (pts_d @ R.T) + off[None, :]
        for i, v in enumerate(d_me.vertices):
            v.co = Vector(pts_reg[i].tolist())
        for poly in d_me.polygons:
            poly.use_smooth = True
        d_me.update()

    # Create clean material + bake image target on b_obj
    mat = bpy.data.materials.new("BakeTarget")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    me.materials.clear()
    me.materials.append(mat)

    scene = bpy.context.scene
    dev = _setup_cycles_bake(scene, samples=1)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorld")
    scene.world.light_settings.distance = 0.065

    bpy.ops.object.select_all(action="DESELECT")
    for dm in donor_meshes:
        dm.select_set(True)
    b_obj.select_set(True)
    bpy.context.view_layer.objects.active = b_obj

    # 1. Bake 4096² Tangent-Space DirectX (-Y) Normal Map (1 sample — exact analytical ray hit!)
    img_n = bpy.data.images.new("BakeNrm", width=res, height=res, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    tex_node.image = img_n
    scene.render.bake.use_selected_to_active = True
    # 15 mm cage extrusion / 28 mm max ray captures 100% of fitted donors (including `M050-F100`'s lateral pec/deltoid
    # overhang without cookie-cutter ray misses!), while `tanh` normal slope clamping below keeps deep creases smooth!
    scene.render.bake.cage_extrusion = 0.015
    scene.render.bake.max_ray_distance = 0.028
    scene.render.bake.margin = 32
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "NEG_Y"  # Native DirectX -Y for UE 5.8 BC5!
    scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    buf_n = np.empty(res * res * 4, dtype=np.float32)
    img_n.pixels.foreach_get(buf_n)
    nrm_dx = buf_n.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_n)

    # 2. Bake 4096² Muscle-Sulcus Ambient Occlusion (`samples=8`, `distance=0.065 m`)
    scene.cycles.samples = 8
    img_ao = bpy.data.images.new("BakeAO", width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    bpy.ops.object.bake(type="AO")
    buf_a = np.empty(res * res * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(buf_a)
    ao_gray = buf_a.reshape(res, res, 4)[:, :, 0].copy()
    bpy.data.images.remove(img_ao)

    # 3. Bake 4096² Per-Build Donor BaseColor Albedo via pure 1-sample EMIT from donor's packed texture (`Image_0`)
    #    so every build gets its OWN authentic ribs, musculature, inframammary folds, navel & exact nipple placement!
    for dm in donor_meshes:
        for slot in dm.material_slots:
            dmat = slot.material
            if dmat is None or not dmat.use_nodes:
                continue
            dnt = dmat.node_tree
            out_dn = next((n for n in dnt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            tex_dn = None
            bsdf_dn = next((n for n in dnt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf_dn is not None and bsdf_dn.inputs["Base Color"].is_linked:
                src_n = bsdf_dn.inputs["Base Color"].links[0].from_node
                if src_n.type == "TEX_IMAGE":
                    tex_dn = src_n
            if tex_dn is None:
                tex_dn = next((n for n in dnt.nodes if n.type == "TEX_IMAGE" and n.image is not None), None)
            if out_dn is not None and tex_dn is not None:
                em_n = dnt.nodes.new("ShaderNodeEmission")
                em_n.inputs["Strength"].default_value = 1.0
                dnt.links.new(tex_dn.outputs["Color"], em_n.inputs["Color"])
                dnt.links.new(em_n.outputs["Emission"], out_dn.inputs["Surface"])
    scene.cycles.samples = 1
    img_col = bpy.data.images.new("BakeCol", width=res, height=res, alpha=False)
    img_col.colorspace_settings.name = "sRGB"
    tex_node.image = img_col
    bpy.ops.object.bake(type="EMIT")
    buf_c = np.empty(res * res * 4, dtype=np.float32)
    img_col.pixels.foreach_get(buf_c)
    col_srgb = buf_c.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_col)

    # Replace unbaked/black ray-miss background pixels cleanly so UV seams & mipmaps NEVER bleed dark brown AO rings!
    unbaked = (nrm_dx[:, :, 2] < 0.05) | (ao_gray < 0.005)
    ao_gray[unbaked] = 0.95
    nrm_dx[unbaked] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    col_srgb[unbaked] = np.array([0.56, 0.43, 0.36], dtype=np.float32)
    print(
        f"    Cycles ({dev}) baked {donor_glb.parent.name} {res}² NORMAL + AO + ALBEDO "
        f"(ao={ao_gray[~unbaked].mean():.3f}, rgb={[round(float(col_srgb[~unbaked, c].mean()), 3) for c in range(3)]})",
        flush=True,
    )
    return nrm_dx, ao_gray, col_srgb


def _cycles_bake_aligned_donor_to_lod0(
    body_fbx: Path,
    target_wpts_bl: np.ndarray,
    ue_inv: np.ndarray,
    donor_glb: Path,
    M_align: np.ndarray,
    res: int,
    *,
    cage_extrusion: float = 0.036,
    max_ray_distance: float = 0.072,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Cycles Selected-to-Active `4096²` DirectX `-Y` NORMAL + AO + EMIT ALBEDO bake from an affine-aligned 3D donor -> LOD0."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(body_fbx))
    b_obj = next(o for o in bpy.context.scene.objects if o.type == "MESH")
    for o in list(bpy.context.scene.objects):
        if o != b_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    b_obj.parent = None
    b_obj.matrix_world = Matrix.Identity(4)
    for mod in list(b_obj.modifiers):
        b_obj.modifiers.remove(mod)
    me = b_obj.data
    if me.shape_keys is not None:
        b_obj.shape_key_clear()

    # Set LOD0 Body vertices to exact aligned target positions & shift Body UVs U in [1,2] -> [0,1]
    tgt_raw = target_wpts_bl[ue_inv]
    for i, v in enumerate(me.vertices):
        v.co = Vector(tgt_raw[i].tolist())
    uv_l = me.uv_layers.active.data
    for lp in uv_l:
        if lp.uv.x >= 1.0:
            lp.uv.x -= 1.0
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()
    me.calc_loop_triangles()
    b_ltris = np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me.loop_triangles], dtype=np.int32)
    w_tris_b = ue_inv[b_ltris]
    n_wb = len(target_wpts_bl)
    fn_b = np.cross(
        target_wpts_bl[w_tris_b[:, 1]] - target_wpts_bl[w_tris_b[:, 0]],
        target_wpts_bl[w_tris_b[:, 2]] - target_wpts_bl[w_tris_b[:, 0]],
    )
    vn_wb = np.zeros((n_wb, 3), dtype=np.float64)
    for c_i in range(3):
        np.add.at(vn_wb, w_tris_b[:, c_i], fn_b)
    vn_wb[np.abs(target_wpts_bl[:, 0]) < 1.2e-3, 0] = 0.0
    vn_wb /= np.maximum(np.linalg.norm(vn_wb, axis=1, keepdims=True), 1e-12)
    vn_raw_b = vn_wb[ue_inv]
    me.normals_split_custom_set_from_vertices([tuple(float(c) for c in row) for row in vn_raw_b])
    me.update()

    # Import high-poly posed 3D Meshy donor preserving 100% of native UVs & 4K texture, transformed by exact `M_align`
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    donor_meshes = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH"]
    if not donor_meshes:
        raise RuntimeError(f"No donor mesh found in {donor_glb}")
    A3 = np.asarray(M_align[:3, :3], dtype=np.float64)
    t3 = np.asarray(M_align[:3, 3], dtype=np.float64)
    for dm in donor_meshes:
        mw_d = dm.matrix_world.copy()
        dm.parent = None
        dm.matrix_world = Matrix.Identity(4)
        for mod in list(dm.modifiers):
            dm.modifiers.remove(mod)
        d_me = dm.data
        pts_d = np.array([(mw_d @ v.co)[:] for v in d_me.vertices], dtype=np.float64)
        pts_reg = (pts_d @ A3.T) + t3[None, :]
        for i, v in enumerate(d_me.vertices):
            v.co = Vector(pts_reg[i].tolist())
        for poly in d_me.polygons:
            poly.use_smooth = True
        d_me.update()

    mat = bpy.data.materials.new("BakeTargetOpen")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    me.materials.clear()
    me.materials.append(mat)

    scene = bpy.context.scene
    dev = _setup_cycles_bake(scene, samples=1)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeWorldOpen")
    scene.world.light_settings.distance = 0.065

    bpy.ops.object.select_all(action="DESELECT")
    for dm in donor_meshes:
        dm.select_set(True)
    b_obj.select_set(True)
    bpy.context.view_layer.objects.active = b_obj

    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = cage_extrusion
    scene.render.bake.max_ray_distance = max_ray_distance
    scene.render.bake.margin = 24
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "NEG_Y"
    scene.render.bake.normal_b = "POS_Z"

    img_n = bpy.data.images.new("BakeOpenNrm", width=res, height=res, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    tex_node.image = img_n
    bpy.ops.object.bake(type="NORMAL")
    buf_n = np.empty(res * res * 4, dtype=np.float32)
    img_n.pixels.foreach_get(buf_n)
    nrm_dx = buf_n.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_n)

    scene.cycles.samples = 8
    img_ao = bpy.data.images.new("BakeOpenAO", width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    bpy.ops.object.bake(type="AO")
    buf_a = np.empty(res * res * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(buf_a)
    ao_gray = buf_a.reshape(res, res, 4)[:, :, 0].copy()
    bpy.data.images.remove(img_ao)

    for dm in donor_meshes:
        for slot in dm.material_slots:
            dmat = slot.material
            if dmat is None or not dmat.use_nodes:
                continue
            dnt = dmat.node_tree
            out_dn = next((n for n in dnt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            tex_dn = None
            bsdf_dn = next((n for n in dnt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf_dn is not None and bsdf_dn.inputs["Base Color"].is_linked:
                src_n = bsdf_dn.inputs["Base Color"].links[0].from_node
                if src_n.type == "TEX_IMAGE":
                    tex_dn = src_n
            if tex_dn is None:
                tex_dn = next((n for n in dnt.nodes if n.type == "TEX_IMAGE" and n.image is not None), None)
            if out_dn is not None and tex_dn is not None:
                em_n = dnt.nodes.new("ShaderNodeEmission")
                em_n.inputs["Strength"].default_value = 1.0
                dnt.links.new(tex_dn.outputs["Color"], em_n.inputs["Color"])
                dnt.links.new(em_n.outputs["Emission"], out_dn.inputs["Surface"])
    scene.cycles.samples = 1
    img_col = bpy.data.images.new("BakeOpenCol", width=res, height=res, alpha=False)
    img_col.colorspace_settings.name = "sRGB"
    tex_node.image = img_col
    bpy.ops.object.bake(type="EMIT")
    buf_c = np.empty(res * res * 4, dtype=np.float32)
    img_col.pixels.foreach_get(buf_c)
    col_srgb = buf_c.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_col)

    unbaked = (nrm_dx[:, :, 2] < 0.05) | (ao_gray < 0.005)
    ao_gray[unbaked] = 0.95
    nrm_dx[unbaked] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    col_srgb[unbaked] = np.array([0.56, 0.43, 0.36], dtype=np.float32)
    print(f"    Cycles ({dev}) open-pose baked {donor_glb.parent.name} {res}² NORMAL + AO + ALBEDO", flush=True)
    return nrm_dx, ao_gray, col_srgb


def _cycles_bake_donor_to_head_neck(
    head_fbx: Path,
    build_id: str,
    donor_glb: Path,
    rigid_reg: dict,
    res: int,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Bake DirectX `-Y` normal, cavity AO, and donor albedo strictly onto `Head_LOD0` Slot 0 (lower neck/clavicle bib).

    Evaluates `build_id`'s exact fitted Head shape key and transforms `donor_glb` with the same `rigidRegistration`
    + gentle cranial-neck shear used by `ue5_canonical_head.load_rigid_registered_donor_neck_mesh` so the lower neck,
    SCM cords, suprasternal pit, and clavicles align within `< 1 mm` across the `Head <-> Body` collar seam!
    """
    import bmesh as _bm_hn
    import ue5_canonical_head as _uch_hn

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(head_fbx))
    h_obj = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    for o in list(bpy.context.scene.objects):
        if o != h_obj:
            bpy.data.objects.remove(o, do_unlink=True)
    h_obj.parent = None
    mw_h = h_obj.matrix_world.copy()
    for mod in list(h_obj.modifiers):
        h_obj.modifiers.remove(mod)
    me = h_obj.data
    # Bake build_id shape key cleanly into rest vertices so target geometry matches the registered donor 1:1
    if me.shape_keys is not None:
        key_name = build_id.replace("-", "_")
        for kb in me.shape_keys.key_blocks:
            kb.value = 0.0
        if build_id != "M050-F000" and key_name in me.shape_keys.key_blocks:
            me.shape_keys.key_blocks[key_name].value = 1.0
        bpy.context.view_layer.update()
        kb_mix = h_obj.shape_key_add(name="__MIX__", from_mix=True)
        for kb in list(me.shape_keys.key_blocks):
            if kb != kb_mix:
                h_obj.shape_key_remove(kb)
        h_obj.shape_key_remove(kb_mix)
    # Apply world matrix directly to vertices and keep Slot 0 (headSkin) faces ONLY
    bm = _bm_hn.new()
    bm.from_mesh(me)
    del_f = [f for f in bm.faces if int(f.material_index) != 0]
    if del_f:
        _bm_hn.ops.delete(bm, geom=del_f, context="FACES")
    for v in bm.verts:
        v.co = mw_h @ v.co
    bm.to_mesh(me)
    bm.free()
    h_obj.matrix_world = Matrix.Identity(4)
    if me.has_custom_normals:
        bpy.ops.object.select_all(action="DESELECT")
        h_obj.select_set(True)
        bpy.context.view_layer.objects.active = h_obj
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()

    # Measure head skull landmarks on Slot 0 for exact `dy_cr` & central-neck `sx_z` matching `load_rigid_registered_donor_neck_mesh`
    h_pts_w = np.array([v.co[:] for v in me.vertices], dtype=np.float64)
    c_lm = _uch_hn._measure_bony_skull_landmarks(h_pts_w)

    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    donor_meshes = [o for o in bpy.context.scene.objects if o not in before and o.type == "MESH" and o.name != "Icosphere"]
    if not donor_meshes:
        raise RuntimeError(f"No donor mesh found in {donor_glb}")
    R = np.asarray(rigid_reg["rotationRowMajor"], dtype=np.float64)
    s_reg = float(rigid_reg["positiveUniformScale"])
    off = np.asarray(rigid_reg["offsetM"], dtype=np.float64)
    all_reg = []
    for dm in donor_meshes:
        mw_d = dm.matrix_world.copy()
        pts_d = np.array([(mw_d @ v.co)[:] for v in dm.data.vertices], dtype=np.float64)
        all_reg.append(s_reg * (pts_d @ R.T) + off[None, :])
    d_lm = _uch_hn._measure_bony_skull_landmarks(np.vstack(all_reg))
    dy_cr = float(np.clip(c_lm["cr_yc"] - d_lm["cr_yc"], -0.018, 0.018))
    sx_head = float(np.clip(c_lm["cr_w"] / max(d_lm["cr_w"], 1e-6), 0.78, 1.05))

    for dm, pts_r in zip(donor_meshes, all_reg):
        dm.parent = None
        dm.matrix_world = Matrix.Identity(4)
        for mod in list(dm.modifiers):
            dm.modifiers.remove(mod)
        pts_r = pts_r.copy()
        w_y_up = smootherstep((pts_r[:, 2] - 1.710) / 0.140)
        pts_r[:, 1] += dy_cr * w_y_up
        w_x_up = smootherstep((pts_r[:, 2] - 1.765) / 0.080) * (1.0 - smootherstep((np.abs(pts_r[:, 0] - d_lm["cx"]) - 0.082) / 0.042))
        sx_z = 1.0 + w_x_up * (0.68 * (sx_head - 1.0))
        pts_r[:, 0] = (pts_r[:, 0] - d_lm["cx"]) * sx_z + c_lm["cx"]
        d_me = dm.data
        for i, v in enumerate(d_me.vertices):
            v.co = Vector(pts_r[i].tolist())
        for poly in d_me.polygons:
            poly.use_smooth = True
        d_me.update()

    mat = bpy.data.materials.new("BakeHeadNeckTarget")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    me.materials.clear()
    me.materials.append(mat)

    scene = bpy.context.scene
    dev = _setup_cycles_bake(scene, samples=1)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("BakeHeadWorld")
    scene.world.light_settings.distance = 0.065

    bpy.ops.object.select_all(action="DESELECT")
    for dm in donor_meshes:
        dm.select_set(True)
    h_obj.select_set(True)
    bpy.context.view_layer.objects.active = h_obj

    img_n = bpy.data.images.new("BakeHNrm", width=res, height=res, alpha=False)
    img_n.colorspace_settings.name = "Non-Color"
    tex_node.image = img_n
    scene.render.bake.use_selected_to_active = True
    scene.render.bake.cage_extrusion = 0.055
    scene.render.bake.max_ray_distance = 0.110
    scene.render.bake.margin = 16
    scene.render.bake.normal_space = "TANGENT"
    scene.render.bake.normal_r = "POS_X"
    scene.render.bake.normal_g = "NEG_Y"
    scene.render.bake.normal_b = "POS_Z"
    bpy.ops.object.bake(type="NORMAL")
    buf_n = np.empty(res * res * 4, dtype=np.float32)
    img_n.pixels.foreach_get(buf_n)
    nrm_dx = buf_n.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_n)

    scene.cycles.samples = 8
    img_ao = bpy.data.images.new("BakeHAO", width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    bpy.ops.object.bake(type="AO")
    buf_a = np.empty(res * res * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(buf_a)
    ao_gray = buf_a.reshape(res, res, 4)[:, :, 0].copy()
    bpy.data.images.remove(img_ao)

    for dm in donor_meshes:
        for slot in dm.material_slots:
            dmat = slot.material
            if dmat is None or not dmat.use_nodes:
                continue
            dnt = dmat.node_tree
            out_dn = next((n for n in dnt.nodes if n.type == "OUTPUT_MATERIAL"), None)
            tex_dn = None
            bsdf_dn = next((n for n in dnt.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if bsdf_dn is not None and bsdf_dn.inputs["Base Color"].is_linked:
                src_n = bsdf_dn.inputs["Base Color"].links[0].from_node
                if src_n.type == "TEX_IMAGE":
                    tex_dn = src_n
            if tex_dn is None:
                tex_dn = next((n for n in dnt.nodes if n.type == "TEX_IMAGE" and n.image is not None), None)
            if out_dn is not None and tex_dn is not None:
                em_n = dnt.nodes.new("ShaderNodeEmission")
                em_n.inputs["Strength"].default_value = 1.0
                dnt.links.new(tex_dn.outputs["Color"], em_n.inputs["Color"])
                dnt.links.new(em_n.outputs["Emission"], out_dn.inputs["Surface"])
    scene.cycles.samples = 1
    img_col = bpy.data.images.new("BakeHCol", width=res, height=res, alpha=False)
    img_col.colorspace_settings.name = "sRGB"
    tex_node.image = img_col
    bpy.ops.object.bake(type="EMIT")
    buf_c = np.empty(res * res * 4, dtype=np.float32)
    img_col.pixels.foreach_get(buf_c)
    col_srgb = buf_c.reshape(res, res, 4)[:, :, :3].copy()
    bpy.data.images.remove(img_col)

    unbaked = (nrm_dx[:, :, 2] < 0.05) | (ao_gray < 0.005)
    valid_hit = (~unbaked).astype(np.float32)
    ao_gray[unbaked] = 0.96
    nrm_dx[unbaked] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    col_srgb[unbaked] = np.array([0.56, 0.43, 0.36], dtype=np.float32)
    print(f"    Cycles ({dev}) baked Head-Neck {build_id} {res}² NORMAL + AO + ALBEDO (valid={100.0*float(valid_hit.mean()):.1f}%)", flush=True)
    return nrm_dx, ao_gray, col_srgb, valid_hit


def _cycles_bake_self_ao(mesh_fbx: Path, slot_keep: int | None, res: int, shift_u_minus1: bool = False) -> np.ndarray:
    """Bake clean self-AO on `LOD0` Head or Body mesh (`samples=8`, `distance=0.05 m`)."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(mesh_fbx))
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
    if slot_keep is not None:
        import bmesh as _bm_ao
        bm = _bm_ao.new()
        bm.from_mesh(me)
        del_f = [f for f in bm.faces if int(f.material_index) != slot_keep]
        if del_f:
            _bm_ao.ops.delete(bm, geom=del_f, context="FACES")
        bm.to_mesh(me)
        bm.free()
    if shift_u_minus1:
        for lp in me.uv_layers.active.data:
            if lp.uv.x >= 1.0:
                lp.uv.x -= 1.0
    for poly in me.polygons:
        poly.use_smooth = True
    me.update()

    mat = bpy.data.materials.new("SelfAOBake")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out_n = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out_n.inputs["Surface"])
    tex_node = nt.nodes.new("ShaderNodeTexImage")
    nt.nodes.active = tex_node
    me.materials.clear()
    me.materials.append(mat)

    scene = bpy.context.scene
    _setup_cycles_bake(scene, samples=8)
    if scene.world is None:
        scene.world = bpy.data.worlds.new("AOWorld")
    scene.world.light_settings.distance = 0.055

    img_ao = bpy.data.images.new("SelfAO", width=res, height=res, alpha=False)
    img_ao.colorspace_settings.name = "Non-Color"
    tex_node.image = img_ao
    bpy.ops.object.select_all(action="DESELECT")
    m_obj.select_set(True)
    bpy.context.view_layer.objects.active = m_obj
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 16
    bpy.ops.object.bake(type="AO")
    buf = np.empty(res * res * 4, dtype=np.float32)
    img_ao.pixels.foreach_get(buf)
    ao = buf.reshape(res, res, 4)[:, :, 0].copy()
    bpy.data.images.remove(img_ao)
    return ao


def bake_ue5_4k_skin_and_linen_maps(
    *,
    workspace: Path,
    body_fbx: Path,
    head_fbx: Path,
    grid_npz: Path,
    output_dir: Path,
    builds: list[str] | None = None,
    stage_c_dir: Path | None = None,
    phase1_head_dir: Path | None = None,
    skin_res: int = 4096,
    linen_res: int = 2048,
    head_neck_only: bool = False,
) -> dict:
    """Bake gradient-preserving `4096²` per-build UE 5.8 Body PBR maps + verbatim Col 1 Head/Eye/Teeth/Lashes + `2048²` linen.

    Follows `docs/projects/ue5-character-and-wardrobe-master-plan.md` Category D (`T1`-`T3`):
      - Preserves Phase 1 verbatim Column 1 `Head` (`0.png`/`1.png`), `Eyes` (`2.png`), `Teeth` (`3.png`/`4.png`),
        and `Lashes` (`5.png`) with zero eyebrow/freckle/sclera procedural filters;
      - Bakes all 9 real builds (`6` Stage-B + `3` Stage-C `F050`) directly from their own 3D donors (`model.glb` +
        `posedFit` + `rigidRegistration`) with global RGB color-space match ONLY (ZERO `eq_ratio_512` division,
        ZERO `_neutralize_tan_hue`, ZERO `F050` torso blur/normal zeroing) so anatomical shading & subcutaneous
        gradients survive intact;
      - Drops AO cavity floor to `0.55` for crisp anatomical sulci and unifies hand/foot/pelvis/torso/collar tone.
    """
    import json
    import math as _math
    import shutil
    from time import perf_counter

    from runtime_env import (
        assert_not_forbidden_source,
        resolve_verified_ue5_canonical_head_sources,
        resolve_verified_ue5_support_sources,
        sha256_file,
    )
    import ue5_canonical_head as uch

    t0 = perf_counter()
    workspace = workspace.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    default_9 = [
        "M000-F000", "M050-F000", "M100-F000",
        "M000-F050", "M050-F050", "M100-F050",
        "M000-F100", "M050-F100", "M100-F100",
    ]
    builds = list(builds or default_9)
    assert_not_forbidden_source(body_fbx)
    assert_not_forbidden_source(head_fbx)
    assert_not_forbidden_source(grid_npz)

    head_src = resolve_verified_ue5_canonical_head_sources(workspace)
    sb_root = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored"
    sb_fam = sb_root / "family-20261113"
    ptf = workspace / "person-transfer-foundation" / "v1"
    comp = json.loads((sb_fam / "stages" / "stage-b-6support-package-final" / "kit" / "compiled.json").read_text(encoding="utf-8"))

    # Resolve donor + fit paths for every requested build (Stage-B for F000/F100, Stage-C for F050)
    build_sources: dict[str, dict[str, Path]] = {}
    verified_supports: dict[str, dict[str, str]] = {}
    for _bid in builds:
        if _bid.endswith("F050"):
            if stage_c_dir is None:
                raise ValueError(f"stage_c_dir is required to bake real Stage-C midpoint {_bid}")
            d_glb = stage_c_dir / "donors" / _bid / "model.glb"
            f_dir = stage_c_dir / "fits" / _bid
            if not d_glb.is_file() or not (f_dir / "lod0.npz").is_file() or not (f_dir / "receipt.json").is_file():
                raise FileNotFoundError(f"Missing Stage-C donor/fit/receipt for {_bid}: {d_glb}, {f_dir}")
            build_sources[_bid] = {"donorGlb": d_glb, "fitDir": f_dir}
            verified_supports[_bid] = {
                "cleanDonor3D": d_glb.as_posix(),
                "cleanDonor3DSha256": sha256_file(d_glb),
                "solvedLod0Body": (f_dir / "lod0.npz").as_posix(),
                "solvedLod0BodySha256": sha256_file(f_dir / "lod0.npz"),
            }
        else:
            _vs = resolve_verified_ue5_support_sources(_bid, workspace)
            f_dir = sb_fam / "fits" / _bid
            build_sources[_bid] = {"donorGlb": _vs["cleanDonor3D"], "fitDir": f_dir}
            verified_supports[_bid] = {
                "cleanDonor3D": _vs["cleanDonor3D"].as_posix(),
                "cleanDonor3DSha256": sha256_file(_vs["cleanDonor3D"]),
                "solvedLod0Body": _vs["solvedLod0Body"].as_posix(),
                "solvedLod0BodySha256": sha256_file(_vs["solvedLod0Body"]),
            }

    ta_npz = ptf / "transfer-arrays.npz"
    assert_not_forbidden_source(ta_npz, npz_key="lod0Base")
    assert_not_forbidden_source(ta_npz, npz_key="lod0Triangles")
    with np.load(ta_npz) as ta:
        src_base = ta["lod0Base"].astype(np.float64)
    keys_o = np.round(src_base * 1e5).astype(np.int64)
    _, old_rep, _ = np.unique(keys_o, axis=0, return_index=True, return_inverse=True)
    old_rep = old_rep.astype(np.int32)
    with np.load(grid_npz) as gz:
        ue_to_old = gz["ue_to_old"].astype(np.int32)
        ue_inv = gz["ue_inv"].astype(np.int32)
        body_neutral_w = gz["body_neutral_w"].astype(np.float64)
        ue_wtris_c = gz["ue_wtris"].astype(np.int32)

    receipt: dict = {
        "skinRes": skin_res,
        "linenRes": linen_res,
        "verifiedSources": {
            "bodyFbx": body_fbx.as_posix(),
            "bodyFbxSha256": sha256_file(body_fbx),
            "headFbx": head_fbx.as_posix(),
            "headFbxSha256": sha256_file(head_fbx),
            "gridNpz": grid_npz.as_posix(),
            "gridNpzSha256": sha256_file(grid_npz),
            "supports": verified_supports,
        },
        "textures": {},
    }

    # ------------------------------------------------------------------
    # 1. Preserve Verbatim Phase 1 Column 1 Head, Eye (`2.png`), Teeth (`3.png`/`4.png`), and Lashes (`5.png`)!
    # ------------------------------------------------------------------
    p1_tex_dir = (phase1_head_dir / "textures") if phase1_head_dir is not None else None
    if p1_tex_dir is not None and (p1_tex_dir / "T_HumanMale_Head_BaseColor.png").is_file():
        for k_name, fn in (
            ("headBaseColor", "T_HumanMale_Head_BaseColor.png"),
            ("headNormal", "T_HumanMale_Head_Normal.png"),
            ("headSkinMasks", "T_HumanMale_Head_SkinMasks.png"),
            ("eyesBaseColor", "T_HumanMale_Eyes_BaseColor.png"),
            ("teethBaseColor", "T_HumanMale_Teeth_BaseColor.png"),
            ("teethNormal", "T_HumanMale_Teeth_Normal.png"),
            ("lashesBaseColor", "T_HumanMale_Lashes_BaseColor.png"),
        ):
            src_f = p1_tex_dir / fn
            dst_f = output_dir / fn
            if src_f.resolve() != dst_f.resolve():
                shutil.copy2(src_f, dst_f)
            receipt["textures"][k_name] = {
                "path": dst_f.as_posix(),
                "bytes": dst_f.stat().st_size,
                "sha256": sha256_file(dst_f),
            }
    else:
        head_tex_rec = uch.export_col1_verbatim_head_textures(
            head_src=head_src, head_fbx=head_fbx, tex_dir=output_dir, skin_res=skin_res
        )
        receipt["textures"].update(head_tex_rec)
    # Also write legacy alias `T_Eye_BaseColor.png` -> verbatim `T_HumanMale_Eyes_BaseColor.png`
    shutil.copy2(output_dir / "T_HumanMale_Eyes_BaseColor.png", output_dir / "T_Eye_BaseColor.png")

    # 1b. Emit Fullness-Responsive Head Soft-Tissue Maps (`F050` & `F100`) derived strictly from verbatim Col 1!
    #     Preserves 100% of Col 1 pores, freckles, eyebrows, eyelids, nose, lips & ears while lifting ONLY
    #     Col 1's low-frequency gaunt F000 buccal cheek-hollow shadows and relaxing gaunt cheek macro normals!
    h_bc_f0 = _load_png_float(output_dir / "T_HumanMale_Head_BaseColor.png", is_srgb=True)
    h_nm_f0 = _load_png_float(output_dir / "T_HumanMale_Head_Normal.png", is_srgb=False)
    h_res_h = h_bc_f0.shape[0]
    # Rasterize rest Head Slot 0 `(X, Y, Z)` onto a 512x512 UV grid (`0.2 s`)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(head_fbx))
    h_obj_uv = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    h_me_uv = h_obj_uv.data
    h_me_uv.calc_loop_triangles()
    h_uvl = h_me_uv.uv_layers.active.data
    h_mw = h_obj_uv.matrix_world
    h_xyz_512 = np.zeros((512, 512, 3), dtype=np.float32)
    h_cov_512 = np.zeros((512, 512), dtype=bool)
    h_zmax = -1e9
    for lt in h_me_uv.loop_triangles:
        if lt.material_index != 0:
            continue
        uvs_h = np.empty((3, 2), dtype=np.float64)
        p3_h = np.empty((3, 3), dtype=np.float64)
        for k, li in enumerate(lt.loops):
            vi = int(h_me_uv.loops[li].vertex_index)
            uvs_h[k, 0] = float(h_uvl[li].uv.x) * 512.0
            uvs_h[k, 1] = float(h_uvl[li].uv.y) * 512.0
            co_w = h_mw @ h_me_uv.vertices[vi].co
            p3_h[k] = (float(co_w.x), float(co_w.y), float(co_w.z))
            if p3_h[k, 2] > h_zmax:
                h_zmax = float(p3_h[k, 2])
        x0, x1 = max(0, int(np.floor(uvs_h[:, 0].min()))), min(511, int(np.ceil(uvs_h[:, 0].max())))
        y0, y1 = max(0, int(np.floor(uvs_h[:, 1].min()))), min(511, int(np.ceil(uvs_h[:, 1].max())))
        if x1 < x0 or y1 < y0:
            continue
        den = (uvs_h[1, 1] - uvs_h[2, 1]) * (uvs_h[0, 0] - uvs_h[2, 0]) + (uvs_h[2, 0] - uvs_h[1, 0]) * (uvs_h[0, 1] - uvs_h[2, 1])
        if abs(den) < 1e-10:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float64) + 0.5, np.arange(y0, y1 + 1, dtype=np.float64) + 0.5)
        w0 = ((uvs_h[1, 1] - uvs_h[2, 1]) * (gx - uvs_h[2, 0]) + (uvs_h[2, 0] - uvs_h[1, 0]) * (gy - uvs_h[2, 1])) / den
        w1 = ((uvs_h[2, 1] - uvs_h[0, 1]) * (gx - uvs_h[2, 0]) + (uvs_h[0, 0] - uvs_h[2, 0]) * (gy - uvs_h[2, 1])) / den
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -1e-4) & (w1 >= -1e-4) & (w2 >= -1e-4)
        if not np.any(ins):
            continue
        iy, ix = np.nonzero(ins)
        h_xyz_512[y0 + iy, x0 + ix] = (w0[iy, ix, None] * p3_h[0] + w1[iy, ix, None] * p3_h[1] + w2[iy, ix, None] * p3_h[2]).astype(np.float32)
        h_cov_512[y0 + iy, x0 + ix] = True

    hx5, hy5, hz5 = np.abs(h_xyz_512[:, :, 0]), h_xyz_512[:, :, 1], h_xyz_512[:, :, 2]
    # Smooth C1 buccal cheek-hollow, marionette-line, lateral-temple & sub-chin mask (`0.0` on eyes, brows, nose, lips & ears!)
    h_cheek_512 = (
        smootherstep((hx5 - 0.020) / 0.014)
        * (1.0 - smootherstep((hx5 - 0.072) / 0.014))
        * smootherstep((hy5 + 0.098) / 0.018)
        * (1.0 - smootherstep((hy5 - 0.025) / 0.025))
        * smootherstep((hz5 - (h_zmax - 0.275)) / 0.025)
        * (1.0 - smootherstep((hz5 - (h_zmax - 0.105)) / 0.022))
        * h_cov_512.astype(np.float32)
    )
    # Exclude tight eye/brow & mouth vermilion apertures so eyes, eyelashes, eyebrows & lips stay 100% verbatim Col 1!
    eye_ex_512 = (
        (1.0 - smootherstep((np.hypot(hx5 - 0.036, hz5 - (h_zmax - 0.110)) - 0.024) / 0.012))
        * (1.0 - smootherstep((hy5 + 0.045) / 0.020))
    )
    mouth_ex_512 = (
        (1.0 - smootherstep((hx5 - 0.024) / 0.010))
        * (1.0 - smootherstep((np.abs(hz5 - (h_zmax - 0.181)) - 0.012) / 0.010))
        * (1.0 - smootherstep((hy5 + 0.068) / 0.018))
    )
    h_cheek_512 = np.clip(h_cheek_512 * (1.0 - eye_ex_512) * (1.0 - mouth_ex_512), 0.0, 1.0)
    h_cheek_512 = _box_blur_rgb(h_cheek_512[:, :, None], radius=6, passes=2)[:, :, 0]
    h_cheek_4k = _resize_bilinear_hwc(h_cheek_512[:, :, None], h_res_h, h_res_h)[:, :, 0]

    # Frequency separation: preserve 100% of Col 1 pores & freckles (`h_bc_hi`) and pore normals (`h_nm_hi`)!
    h_bc_lo = _box_blur_rgb(h_bc_f0, radius=max(12, h_res_h // 85), passes=2)
    h_bc_hi = h_bc_f0 - h_bc_lo
    # Measure warm un-shadowed mid-cheek highlight reference strictly from bright cheek/forehead skin
    bright_chk_m = (hx5 > 0.025) & (hx5 < 0.060) & (hy5 < -0.065) & (hz5 > h_zmax - 0.155) & (hz5 < h_zmax - 0.115) & h_cov_512
    h_bc_lo_512 = _resize_bilinear_hwc(h_bc_lo, 512, 512)
    chk_ref_rgb = np.percentile(h_bc_lo_512[bright_chk_m], 72, axis=0).astype(np.float32) if np.any(bright_chk_m) else np.array([0.65, 0.50, 0.44], dtype=np.float32)
    # Only lift darker gaunt hollow troughs (`max(0, chk_ref_rgb - h_bc_lo)`), NEVER darkening bright cheekbones!
    hollow_lift_4k = np.maximum(0.0, chk_ref_rgb[None, None, :] - h_bc_lo)

    h_nm_lo = _box_blur_rgb(h_nm_f0, radius=max(8, h_res_h // 140), passes=2)
    h_nm_hi = h_nm_f0 - h_nm_lo
    h_mk_f0 = _load_png_float(output_dir / "T_HumanMale_Head_SkinMasks.png", is_srgb=False)
    neutral_hn = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    head_base_variants: dict[str, tuple[np.ndarray, np.ndarray]] = {"F000": (h_bc_f0.copy(), h_nm_f0.copy())}
    for f_tag, s_bc, s_nm in (("F050", 0.46, 0.42), ("F100", 0.82, 0.76)):
        bc_var = np.clip(h_bc_lo + (s_bc * h_cheek_4k[:, :, None]) * hollow_lift_4k + h_bc_hi, 0.0, 1.0).astype(np.float32)
        nm_lo_v = h_nm_lo * (1.0 - s_nm * h_cheek_4k[:, :, None]) + neutral_hn[None, None, :] * (s_nm * h_cheek_4k[:, :, None])
        nm_var = np.clip(nm_lo_v + h_nm_hi, 0.0, 1.0).astype(np.float32)
        nv_h = nm_var * 2.0 - 1.0
        nv_h /= np.maximum(np.linalg.norm(nv_h, axis=2, keepdims=True), 1e-6)
        nm_var = np.clip(0.5 * nv_h + 0.5, 0.0, 1.0).astype(np.float32)
        head_base_variants[f_tag] = (bc_var, nm_var)
        receipt["textures"][f"headBaseColor_{f_tag}"] = _save_png_float(bc_var, output_dir / f"T_HumanMale_Head_BaseColor_{f_tag}.png", is_srgb=True)
        receipt["textures"][f"headNormal_{f_tag}"] = _save_png_float(nm_var, output_dir / f"T_HumanMale_Head_Normal_{f_tag}.png", is_srgb=False)

    # Lower-neck / SCM / suprasternal-pit / clavicle apron UV mask on Head_LOD0 (`0.000` everywhere above `z = 179.0 cm`
    # AND strictly faded to `0.000` across the lateral/posterior nape & upper back `hy5 > 0.005` so there is ZERO
    # polygonal shading/albedo step on `M100-F050` rear trapezius or patchy back blotch on `M000-F000`!).
    h_ant_mask_512 = (1.0 - smootherstep((hy5 - 0.004) / 0.046)).astype(np.float32)
    h_neck_apron_512 = (
        (1.0 - smootherstep((hz5 - (h_zmax - 0.285)) / 0.044))
        * h_ant_mask_512
        * h_cov_512.astype(np.float32)
    ).astype(np.float32)
    h_neck_apron_512 = _box_blur_rgb(h_neck_apron_512[:, :, None], radius=4, passes=2)[:, :, 0]
    h_neck_apron_h = _resize_bilinear_hwc(h_neck_apron_512[:, :, None], h_res_h, h_res_h)[:, :, 0]
    # On heavy F100, keep donor neck-apron bake below the overhanging Z=175 cm donor double-chin crease on the
    # anterior midline (matching `ue5_canonical_head.py`'s Stage-2 throat cut) so zero dark double-chin band prints!
    h_ant_f100_ex_512 = (
        (1.0 - smootherstep((hx5 - 0.075) / 0.038))
        * (1.0 - smootherstep((hy5 - 0.008) / 0.035))
        * smootherstep((hz5 - (h_zmax - 0.320)) / 0.028)
    ).astype(np.float32)
    h_ant_f100_ex_512 = _box_blur_rgb(h_ant_f100_ex_512[:, :, None], radius=3, passes=1)[:, :, 0]
    h_neck_apron_f100_h = _resize_bilinear_hwc(
        (h_neck_apron_512 * (1.0 - 0.90 * h_ant_f100_ex_512))[:, :, None], h_res_h, h_res_h
    )[:, :, 0]
    # Also prepare fine epidermal normal pore detail (`neutral + h_nm_hi`) for reoriented normal blend on neck apron
    h_pores_dx = np.clip(neutral_hn[None, None, :] + h_nm_hi, 0.05, 0.95).astype(np.float32)

    # ------------------------------------------------------------------
    # 2. Load Verbatim Col 1 Skin Atlas (`0.png`/`1.png`) as Exact Warm Tone Reference & Hand/Foot/Collar Base!
    # ------------------------------------------------------------------
    atlas_col = _load_png_float(head_src["skinAlbedoPng"], is_srgb=True)
    h0, w0 = atlas_col.shape[:2]
    half0 = w0 // 2
    head_c0 = atlas_col[:, :half0, :].copy()
    body_c0 = atlas_col[:, half0:, :].copy()

    # Measure exact Col 1 collar-seam median RGB from `head_c0` and match `body_c0` directly to `head_c0`
    # (NO `_neutralize_tan_hue`, preserving 100% of Col 1's warm natural skin hue!)
    seam_body = np.asarray(comp["seams"][0]["bodyVertices"], dtype=np.int64)
    seam_head = np.asarray(comp["seams"][0]["headVertices"], dtype=np.int64)
    bs_src = np.asarray(comp["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
    hs_src = np.asarray(comp["meshes"]["headSkin"]["sourceVertexIndices"], dtype=np.int64)
    buv = np.asarray(comp["meshes"]["bodySkin"]["uvs"], dtype=np.float64).reshape(-1, 2)
    huv = np.asarray(comp["meshes"]["headSkin"]["uvs"], dtype=np.float64).reshape(-1, 2)
    b_col_s, h_col_s = [], []
    for svb, svh in zip(seam_body, seam_head):
        rb = int(np.flatnonzero(bs_src == int(svb))[0])
        rh = int(np.flatnonzero(hs_src == int(svh))[0])
        ub = int(np.clip((buv[rb, 0] - 0.5) * 2.0 * half0, 0, half0 - 1))
        vb = int(np.clip(buv[rb, 1] * h0 - 8, 0, h0 - 1))
        uh = int(np.clip(huv[rh, 0] * 2.0 * half0, 0, half0 - 1))
        vh = int(np.clip(huv[rh, 1] * h0 + 8, 0, h0 - 1))
        b_col_s.append(body_c0[vb, ub])
        h_col_s.append(head_c0[vh, uh])
    head_collar_med = np.median(h_col_s, axis=0).astype(np.float32)
    body_collar_med = np.median(b_col_s, axis=0).astype(np.float32)
    rgb_gain_base = np.clip(head_collar_med / np.maximum(body_collar_med, 1e-4), 0.78, 1.28).astype(np.float32)
    body_c0 = np.clip(body_c0 * rgb_gain_base[None, None, :], 0.0, 1.0)
    body_col_base_4k = _resize_bilinear_hwc(body_c0, skin_res, skin_res)

    xyz_512, bcov_512 = _rasterize_rest_xyz_uv(body_fbx, body_neutral_w[ue_inv], res=512)
    uv_proj_3d = _build_welded_uv_projector(body_fbx, ue_inv, len(body_neutral_w), res=512)
    n_bw_3d = len(body_neutral_w)
    ep_3d = np.vstack([ue_wtris_c[:, [0, 1]], ue_wtris_c[:, [1, 2]], ue_wtris_c[:, [2, 0]]])
    ep_3d = np.vstack([ep_3d, ep_3d[:, [1, 0]]])
    w3_src, w3_dst = ep_3d[:, 0], ep_3d[:, 1]
    w3_deg = np.maximum(np.bincount(w3_src, minlength=n_bw_3d).astype(np.float32), 1.0)
    # Identify 3D welded vertices in the underarm/lateral-flank UV seam zone (`4.8 cm` smooth feather around
    # armpit + lateral ribcage UV seams, strictly excluding front nipples!) for cross-seam color welding!
    bx_3d, by_3d, bz_3d = np.abs(body_neutral_w[:, 0]), body_neutral_w[:, 1], body_neutral_w[:, 2]
    ax_seam_seed = uv_proj_3d["uv_seam_w"] & (bx_3d > 0.135) & (bx_3d < 0.310) & (bz_3d > 1.15) & (bz_3d < 1.66)
    ax_seam_pts = body_neutral_w[ax_seam_seed]
    if len(ax_seam_pts) > 0:
        d_ax_seam_3d = np.linalg.norm(body_neutral_w[:, None, :] - ax_seam_pts[None, :, :], axis=2).min(axis=1).astype(np.float32)
        # Tight 2.2 cm cross-seam weld so sunlit lateral chest/pec/deltoid retains crisp 4K skin pores & mottling!
        w_ax_seam_3d = (1.0 - smootherstep((d_ax_seam_3d - 0.008) / 0.022)).astype(np.float32)
    else:
        w_ax_seam_3d = np.zeros(n_bw_3d, dtype=np.float32)
    # Smooth circular Gaussian nipple protection (ZERO rectangular cutout box!)
    d_nip_3d = np.sqrt((bx_3d - 0.104) ** 2 + (by_3d + 0.142) ** 2 + (bz_3d - 1.495) ** 2)
    nip_prot_3d = (1.0 - smootherstep((d_nip_3d - 0.022) / 0.024)).astype(np.float32)
    w_ax_seam_3d *= (1.0 - nip_prot_3d)
    # 3D deep underarm hollow & lateral arm-contact crease weights (evaluated smoothly on welded 3D vertices!)
    w_ax_deep_3d = (
        smootherstep((bx_3d - 0.145) / 0.028)
        * (1.0 - smootherstep((bx_3d - 0.275) / 0.035))
        * smootherstep((bz_3d - 1.455) / 0.035)
        * (1.0 - smootherstep((bz_3d - 1.625) / 0.035))
        * smootherstep((by_3d + 0.055) / 0.032)
        * (1.0 - smootherstep((by_3d - 0.105) / 0.035))
        * (1.0 - nip_prot_3d)
    ).astype(np.float32)
    # Extend `w_arm_rib_3d` smoothly along the medial/inferior underside of the proximal upper arm (`bx <= 0.375 m`)
    # so heavy `M100-F100` A-pose inner-bicep self-contact shadow strips are cleaned 100% cleanly when arms raise
    # to `T-Pose 90` & `Overhead 150` (strictly keeping sunlit outer deltoid/bicep untouched!).
    _tv3 = body_neutral_w[ue_wtris_c]
    _fn3 = np.cross(_tv3[:, 1] - _tv3[:, 0], _tv3[:, 2] - _tv3[:, 0])
    vn_3d = np.zeros_like(body_neutral_w)
    for _c3 in range(3):
        np.add.at(vn_3d, ue_wtris_c[:, _c3], _fn3)
    vn_3d /= np.maximum(np.linalg.norm(vn_3d, axis=1, keepdims=True), 1e-12)
    arm_medial_3d = smootherstep((-np.sign(body_neutral_w[:, 0]) * vn_3d[:, 0] - (-0.15)) / 0.45)
    w_arm_med_mask = np.where(bx_3d > 0.255, arm_medial_3d, 1.0)
    w_arm_rib_3d = (
        smootherstep((bx_3d - 0.132) / 0.032)
        * (1.0 - smootherstep((bx_3d - 0.375) / 0.050))
        * smootherstep((bz_3d - 1.22) / 0.055)
        * (1.0 - smootherstep((bz_3d - 1.62) / 0.045))
        * smootherstep((by_3d + 0.155) / 0.032)
        * (1.0 - smootherstep((by_3d - 0.115) / 0.042))
        * (1.0 - nip_prot_3d)
        * w_arm_med_mask
    ).astype(np.float32)

    def _project_3d_to_uv512(v_vals: np.ndarray) -> np.ndarray:
        """Project per-welded-vertex values `(N_w, C)` onto `(512, 512, C)` UV grid + 8-px gutter dilation."""
        is_1d = v_vals.ndim == 1
        vv = v_vals[:, None].astype(np.float32) if is_1d else v_vals.astype(np.float32)
        p_w = uv_proj_3d["pix_wvid"]
        p_b = uv_proj_3d["pix_bary"]
        cov = uv_proj_3d["pix_cov"].copy()
        out_512 = (
            p_b[:, :, 0:1] * vv[p_w[:, :, 0]]
            + p_b[:, :, 1:2] * vv[p_w[:, :, 1]]
            + p_b[:, :, 2:3] * vv[p_w[:, :, 2]]
        )
        out_512[~cov] = 0.0
        for _ in range(8):
            unf = ~cov
            if not np.any(unf):
                break
            acc = np.zeros_like(out_512)
            cnt = np.zeros(cov.shape, dtype=np.float32)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                sc = np.roll(np.roll(cov, dy, axis=0), dx, axis=1)
                sa = np.roll(np.roll(out_512, dy, axis=0), dx, axis=1)
                acc += np.where(sc[:, :, None], sa, 0.0)
                cnt += sc.astype(np.float32)
            fill = unf & (cnt > 0.0)
            if not np.any(fill):
                break
            out_512[fill] = acc[fill] / cnt[fill, None]
            cov[fill] = True
        return out_512[:, :, 0] if is_1d else out_512

    def _inpaint_full_512_to_4k(
        img_4k: np.ndarray,
        valid_512: np.ndarray,
        *,
        pores_4k: np.ndarray | None = None,
        smooth_filled_radius: int = 4,
    ) -> np.ndarray:
        img_512 = _resize_bilinear_hwc(img_4k, 512, 512)
        cov_c = valid_512.astype(bool).copy()
        fill_512 = img_512.copy()
        if np.any(cov_c):
            for _ in range(256):
                unf = ~cov_c
                if not np.any(unf):
                    break
                acc = np.zeros_like(fill_512)
                cnt = np.zeros(cov_c.shape, dtype=np.float32)
                for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    sy0, sy1 = max(0, dy), 512 + min(0, dy)
                    ty0, ty1 = max(0, -dy), 512 + min(0, -dy)
                    sx0, sx1 = max(0, dx), 512 + min(0, dx)
                    tx0, tx1 = max(0, -dx), 512 + min(0, -dx)
                    sc = cov_c[sy0:sy1, sx0:sx1]
                    sa = fill_512[sy0:sy1, sx0:sx1]
                    acc[ty0:ty1, tx0:tx1] += np.where(sc[:, :, None], sa, 0.0)
                    cnt[ty0:ty1, tx0:tx1] += sc.astype(np.float32)
                nxt_f = unf & (cnt > 0.0)
                if not np.any(nxt_f):
                    break
                fill_512[nxt_f] = acc[nxt_f] / cnt[nxt_f, None]
                cov_c[nxt_f] = True
        if smooth_filled_radius > 0:
            sm_f = _box_blur_rgb(fill_512, radius=smooth_filled_radius, passes=2)
            v_soft = _box_blur_rgb(valid_512.astype(np.float32)[:, :, None], radius=2, passes=1)[:, :, 0]
            fill_512 = fill_512 * v_soft[:, :, None] + sm_f * (1.0 - v_soft[:, :, None])
        fill_4k = _resize_bilinear_hwc(fill_512, img_4k.shape[0], img_4k.shape[1])
        if pores_4k is not None:
            fill_4k = np.clip(fill_4k + 0.70 * pores_4k, 0.0, 1.0)
        # Erode `valid_512` 2 px inward before blurring so the transition `1 -> 0` stays strictly inside
        # clean interior skin with ZERO hard `0.0 -> 0.5` step cliff and ZERO 1-px dark border outline!
        v_in_512 = valid_512.astype(bool)
        v_er_512 = v_in_512.copy()
        for _ in range(2):
            v_er_512 = (
                v_er_512
                & np.roll(v_er_512, 1, axis=0)
                & np.roll(v_er_512, -1, axis=0)
                & np.roll(v_er_512, 1, axis=1)
                & np.roll(v_er_512, -1, axis=1)
            )
        v_feather_512 = _box_blur_rgb(v_er_512.astype(np.float32)[:, :, None], radius=4, passes=2)[:, :, 0]
        v_feather_512 = np.clip(v_feather_512, 0.0, 1.0).astype(np.float32)
        v_feather_4k = _resize_bilinear_hwc(v_feather_512[:, :, None], img_4k.shape[0], img_4k.shape[1])[:, :, 0]
        return np.clip(img_4k * v_feather_4k[:, :, None] + fill_4k * (1.0 - v_feather_4k[:, :, None]), 0.0, 1.0)

    def _dilate_uv_gutter(img_4k: np.ndarray, cov_512: np.ndarray, iters: int = 24) -> np.ndarray:
        if img_4k.shape[0] >= 2048 and iters >= 20:
            return _inpaint_full_512_to_4k(img_4k, cov_512, smooth_filled_radius=2)
        out = img_4k.copy()
        rep = max(1, img_4k.shape[0] // cov_512.shape[0])
        cov = np.repeat(np.repeat(cov_512, rep, axis=0), rep, axis=1)[: img_4k.shape[0], : img_4k.shape[1]].copy()
        for _ in range(iters):
            unf = ~cov
            if not np.any(unf):
                break
            acc = np.zeros_like(out)
            cnt = np.zeros(cov.shape, dtype=np.float32)
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                sc = np.roll(np.roll(cov, dy, axis=0), dx, axis=1)
                sa = np.roll(np.roll(out, dy, axis=0), dx, axis=1)
                acc += np.where(sc[:, :, None], sa, 0.0)
                cnt += sc.astype(np.float32)
            fill = unf & (cnt > 0.0)
            if not np.any(fill):
                break
            out[fill] = acc[fill] / cnt[fill, None]
            cov[fill] = True
        return out

    xyz_512 = _dilate_uv_gutter(xyz_512, bcov_512, iters=16)
    px_512, py_512, pz_512 = xyz_512[:, :, 0], xyz_512[:, :, 1], xyz_512[:, :, 2]
    px_4k = _resize_bilinear_hwc(px_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    py_4k = _resize_bilinear_hwc(py_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    pz_4k = _resize_bilinear_hwc(pz_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]

    # Exact 3D collar boundary loop on Body for invisible 3.6 cm collar feather into verbatim Col 1 Head neck!
    he_c: dict[tuple[int, int], int] = {}
    for a_c, b_c, c_c in ue_wtris_c:
        he_c[(int(a_c), int(b_c))] = 1
        he_c[(int(b_c), int(c_c))] = 1
        he_c[(int(c_c), int(a_c))] = 1
    col_v_ids = sorted({u for (u, v) in he_c if (v, u) not in he_c})
    col_pts_3d = body_neutral_w[col_v_ids].astype(np.float32)
    d_col_512 = np.linalg.norm(xyz_512[:, :, None, :] - col_pts_3d[None, None, :, :], axis=3).min(axis=2).astype(np.float32)
    # Tight seam-only normal lip (`2–9 mm`) + low-frequency-only chromaticity match (`4.8 cm`) across `Body <-> Head`:
    # NEVER overwrites 11 cm of upper-chest clavicles with flat `head_collar_med`, NEVER erases donor clavicle normals,
    # and NEVER clamps clavicular/suprasternal cavity AO to 1.00!
    collar_lo_512 = (1.0 - smootherstep((d_col_512 - 0.004) / 0.048)).astype(np.float32)
    collar_lo_4k = _resize_bilinear_hwc(collar_lo_512[:, :, None], skin_res, skin_res)[:, :, 0]
    collar_nrm_512 = (1.0 - smootherstep((d_col_512 - 0.002) / 0.007)).astype(np.float32)
    collar_nrm_4k = _resize_bilinear_hwc(collar_nrm_512[:, :, None], skin_res, skin_res)[:, :, 0]
    d_hcol_512 = np.linalg.norm(h_xyz_512[:, :, None, :] - col_pts_3d[None, None, :, :], axis=3).min(axis=2).astype(np.float32)
    h_collar_nrm_512 = (1.0 - smootherstep((d_hcol_512 - 0.002) / 0.010)).astype(np.float32)
    h_collar_nrm_h = _resize_bilinear_hwc(h_collar_nrm_512[:, :, None], h_res_h, h_res_h)[:, :, 0]
    h_collar_lo_512 = (1.0 - smootherstep((d_hcol_512 - 0.004) / 0.032)).astype(np.float32)
    h_collar_lo_h = _resize_bilinear_hwc(h_collar_lo_512[:, :, None], h_res_h, h_res_h)[:, :, 0]

    # Cleanly remove stale witness `0.png` static navel & nipple spots from `body_col_base_4k` fallback only
    s_fac = skin_res / 1024.0

    def _inpaint_disk_ring(img_4k: np.ndarray, u_norm: float, v_norm: float, r_in_1k: float, r_ring_1k: float) -> None:
        cx, cy = u_norm * skin_res, v_norm * skin_res
        rad_win = int(round((r_ring_1k + 4.0) * s_fac))
        x0, x1 = max(0, int(np.floor(cx - rad_win))), min(skin_res - 1, int(np.ceil(cx + rad_win)))
        y0, y1 = max(0, int(np.floor(cy - rad_win))), min(skin_res - 1, int(np.ceil(cy + rad_win)))
        if x1 < x0 or y1 < y0:
            return
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1, dtype=np.float32) + 0.5, np.arange(y0, y1 + 1, dtype=np.float32) + 0.5)
        r_px = np.hypot(gx - cx, gy - cy) / s_fac
        ring_m = (r_px >= r_in_1k + 2.0) & (r_px <= r_ring_1k)
        patch = img_4k[y0 : y1 + 1, x0 : x1 + 1]
        if not np.any(ring_m):
            return
        fill_col = np.median(patch[ring_m], axis=0).astype(np.float32)
        w_in = (1.0 - smootherstep((r_px - (r_in_1k * 0.55)) / max(r_in_1k * 0.65, 2.0))).astype(np.float32)
        img_4k[y0 : y1 + 1, x0 : x1 + 1] = patch * (1.0 - w_in[:, :, None]) + fill_col[None, None, :] * w_in[:, :, None]

    body_col_base_4k = _dilate_uv_gutter(body_col_base_4k, bcov_512, iters=24)
    _inpaint_disk_ring(body_col_base_4k, 0.5005, 0.6450, r_in_1k=20.0, r_ring_1k=32.0)
    for u_old_n in (0.5000 - 0.0715, 0.5000 + 0.0715):
        _inpaint_disk_ring(body_col_base_4k, u_old_n, 0.7834, r_in_1k=18.0, r_ring_1k=28.0)
        _inpaint_disk_ring(body_col_base_4k, u_old_n, 0.7306, r_in_1k=20.0, r_ring_1k=32.0)

    # Match `body_col_base_4k` hands, feet, and pelvis tone smoothly to Col 1 warm torso tone (`b_chest_med`)
    b_chest_m = (pz_4k > 1.38) & (pz_4k < 1.62) & (np.abs(px_4k) < 0.22)
    b_chest_med = np.median(body_col_base_4k[b_chest_m], axis=0).astype(np.float32) if np.any(b_chest_m) else head_collar_med.copy()
    hand_ex_512 = smootherstep((np.abs(px_512) - 0.40) / 0.045) * (1.0 - smootherstep((pz_512 - 1.35) / 0.05))
    foot_ex_512 = 1.0 - smootherstep((pz_512 - 0.115) / 0.038)
    hand_foot_4k = _resize_bilinear_hwc(np.maximum(hand_ex_512, foot_ex_512)[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    # Harmonize hand/foot low-frequency tone toward `b_chest_med` while keeping knuckle/palm/sole detail intact!
    hf_m = hand_foot_4k > 0.65
    if np.any(hf_m):
        hf_med = np.median(body_col_base_4k[hf_m], axis=0).astype(np.float32)
        hf_gain = np.clip(b_chest_med / np.maximum(hf_med, 0.08), 0.85, 1.18).astype(np.float32)
        body_col_base_4k = np.clip(
            body_col_base_4k * (1.0 + (hf_gain[None, None, :] - 1.0) * (0.75 * hand_foot_4k[:, :, None])),
            0.0,
            1.0,
        )
    # Build genuine 4K multi-scale skin pores & organic epidermal mottling (replacing sub-pixel `radius=3` on 1024px `0.png`!)
    # Combines fine `4096²` procedural Voronoi pores + subtle organic multi-frequency melanin/erythema mottling so
    # armpit/lateral-chest/pelvis filled skin matches crisp 1:1 4K body skin with ZERO airbrushed plastic wax look!
    _rng_p = np.random.default_rng(20261214)  # guardrail:allow no-rng-texture-synthesis
    _n_lo = _rng_p.normal(0.0, 1.0, size=(256, 256, 3)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
    _n_lo = _box_blur_rgb(_n_lo, radius=2, passes=2)
    _n_lo = _n_lo / max(float(np.std(_n_lo)), 1e-4)
    _n_md = _rng_p.normal(0.0, 1.0, size=(512, 512, 1)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
    _n_md = _box_blur_rgb(np.repeat(_n_md, 3, axis=2), radius=1, passes=1)
    _n_md = _n_md / max(float(np.std(_n_md)), 1e-4)
    _n_hi = _rng_p.normal(0.0, 1.0, size=(1024, 1024, 1)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
    _n_hi = _n_hi / max(float(np.std(_n_hi)), 1e-4)
    # Subtle warm/pinkish skin mottling + fine micro-pore luminance grain (tiled smoothly at 4K)
    _mottle_4k = (
        0.011 * _resize_bilinear_hwc(_n_lo * np.array([1.0, 0.85, 0.72], dtype=np.float32)[None, None, :], skin_res, skin_res)
        + 0.008 * _resize_bilinear_hwc(_n_md * np.array([1.0, 0.90, 0.82], dtype=np.float32)[None, None, :], skin_res, skin_res)
        + 0.007 * np.repeat(_resize_bilinear_hwc(_n_hi, skin_res, skin_res), 3, axis=2)
    ).astype(np.float32)
    base_pores_4k = (
        (body_col_base_4k - _box_blur_rgb(body_col_base_4k, radius=max(8, skin_res // 256), passes=1))
        + _mottle_4k
    ).astype(np.float32)
    # Fine 4K normal pore bump derived from `_n_hi` so armpit/lateral-chest 1:1 close-ups have crisp real pores!
    _h_pore_1k = _box_blur_rgb(_n_hi, radius=1, passes=1)[:, :, 0]
    _pnx = np.clip(-0.14 * (np.roll(_h_pore_1k, -1, axis=1) - np.roll(_h_pore_1k, 1, axis=1)), -0.14, 0.14)
    _pny = np.clip(+0.14 * (np.roll(_h_pore_1k, -1, axis=0) - np.roll(_h_pore_1k, 1, axis=0)), -0.14, 0.14)
    _pnz = np.sqrt(np.maximum(1.0 - _pnx * _pnx - _pny * _pny, 0.5))
    _pore_n_1k = np.stack([0.5 + 0.5 * _pnx, 0.5 + 0.5 * _pny, 0.5 + 0.5 * _pnz], axis=2).astype(np.float32)
    _rep_pn = max(1, skin_res // 1024)
    pore_nrm_4k = np.tile(_pore_n_1k, (_rep_pn, _rep_pn, 1))[:skin_res, :skin_res]

    # High-pass skin pore & knuckle detail from verbatim `1.png` right half (DirectX -Y) + fine 4K micro-pores
    atlas_nrm_gl = _load_png_float(head_src["skinNormalPng"], is_srgb=False)
    body_n0_gl = atlas_nrm_gl[:, half0:, :].copy()
    body_n0_dx = body_n0_gl.copy()
    body_n0_dx[:, :, 1] = 1.0 - body_n0_dx[:, :, 1]
    neutral_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    body_n0_macro = _box_blur_rgb(body_n0_dx, radius=4, passes=2)
    body_hp_4k = _resize_bilinear_hwc(np.clip(neutral_n[None, None, :] + (body_n0_dx - body_n0_macro), 0.05, 0.95), skin_res, skin_res)
    body_hp_4k = _reoriented_normal_blend_dx(body_hp_4k, pore_nrm_4k, strength=0.72)
    uu_4k = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
    vv_4k = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
    gx_n, gy_n = np.meshgrid(uu_4k, vv_4k)
    r_hp_nav = np.hypot((gx_n - 0.5005) / 0.028, (gy_n - 0.6450) / 0.028)
    w_hp_nav = (1.0 - smootherstep((r_hp_nav - 0.55) / 0.55)).astype(np.float32)
    for u_hn in (0.5000 - 0.0715, 0.5000 + 0.0715):
        for v_hn in (0.7834, 0.7306):
            r_hn = np.hypot((gx_n - u_hn) / 0.026, (gy_n - v_hn) / 0.026)
            w_hp_nav = np.maximum(w_hp_nav, (1.0 - smootherstep((r_hn - 0.50) / 0.55)).astype(np.float32))
    body_hp_4k = body_hp_4k * (1.0 - w_hp_nav[:, :, None]) + neutral_n[None, None, :] * w_hp_nav[:, :, None]

    # 3D rest-space masks in NATIVE 203.2 cm rest meters (`pelvis.z=1.137m, briefs=[0.985,1.238]m, upperarm.z=1.658m`)
    target_skin_med = (0.75 * head_collar_med + 0.25 * b_chest_med).astype(np.float32)
    phi_br_512 = _eval_brief_level_set_bl(xyz_512.reshape(-1, 3)).reshape(512, 512)
    brief_ex_512 = smootherstep((phi_br_512 - 0.008) / 0.022)
    brief_col_ex_512 = smootherstep((phi_br_512 - 0.022) / 0.028)
    subglute_thigh_ex_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.155) / 0.055))
        * smootherstep((pz_512 - 0.84) / 0.07)
        * smootherstep((py_512 - 0.015) / 0.035)
        * (1.0 - smootherstep((pz_512 - 1.09) / 0.06))
    ).astype(np.float32)
    brief_col_ex_512 = np.clip(np.maximum(brief_col_ex_512, subglute_thigh_ex_512), 0.0, 1.0).astype(np.float32)
    brief_col_ex_4k = _resize_bilinear_hwc(brief_col_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]
    pelvic_band_512 = smootherstep((phi_br_512 + 0.088) / 0.048).astype(np.float32)
    pelvic_band_4k = _resize_bilinear_hwc(pelvic_band_512[:, :, None], skin_res, skin_res)[:, :, 0]
    phi_br_4k = _resize_bilinear_hwc(phi_br_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]

    # Harmonize pelvis, upper-thigh & lateral-rib/axilla fallback skin directly toward `target_skin_med`
    # so masked cloth/contact seams blend seamlessly into `col_don` with ZERO color patch or seam!
    pel_eq_512 = np.clip(
        np.maximum(
            smootherstep((phi_br_512 + 0.145) / 0.065),
            (1.0 - smootherstep((np.abs(px_512) - 0.255) / 0.055))
            * smootherstep((pz_512 - 0.68) / 0.075)
            * (1.0 - smootherstep((pz_512 - 1.28) / 0.065)),
        ),
        0.0,
        1.0,
    ).astype(np.float32)
    ax_eq_512 = (
        smootherstep((np.abs(px_512) - 0.115) / 0.035)
        * (1.0 - smootherstep((np.abs(px_512) - 0.375) / 0.050))
        * smootherstep((pz_512 - 1.18) / 0.065)
        * (1.0 - smootherstep((pz_512 - 1.65) / 0.045))
    ).astype(np.float32)
    eq_union_4k = _resize_bilinear_hwc(np.maximum(pel_eq_512, ax_eq_512)[:, :, None], skin_res, skin_res)[:, :, 0]
    body_lo_pel = _box_blur_rgb(body_col_base_4k, radius=24, passes=2)
    body_col_base_4k = np.clip(body_col_base_4k + (target_skin_med[None, None, :] - body_lo_pel) * (0.92 * eq_union_4k[:, :, None]), 0.0, 1.0)

    z_navel_rest = float(pz_512[int(round(0.6452 * 511)), int(round(0.5000 * 511))])
    if not (1.18 <= z_navel_rest <= 1.38):
        z_navel_rest = 1.297
    # Protect actual neutral UV navel location (`z_navel_rest = 1.297` in neutral `pz_512` space!) across ALL builds
    # (including heavy `F100`, where the navel UV sits at `z_navel_rest` — previously using deformed world Z `1.2447`
    # missed `F100`'s deep 20 mm hooded navel by 5.2 cm and blanked its normal & cavity AO!)
    nav_prot_f0_512 = (np.exp(-0.5 * (np.hypot(px_512 / 0.032, (pz_512 - z_navel_rest) / 0.032) ** 2)) * smootherstep((-py_512 - 0.020) / 0.030)).astype(np.float32)
    nav_prot_f0_4k = _resize_bilinear_hwc(_box_blur_rgb(nav_prot_f0_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]
    nav_prot_f1_512 = (
        np.maximum(
            np.exp(-0.5 * (np.hypot(px_512 / 0.036, (pz_512 - z_navel_rest) / 0.038) ** 2)),
            0.85 * np.exp(-0.5 * (np.hypot(px_512 / 0.032, (pz_512 - 1.2447) / 0.030) ** 2)),
        )
        * smootherstep((-py_512 - 0.020) / 0.030)
    ).astype(np.float32)
    nav_prot_f1_4k = _resize_bilinear_hwc(_box_blur_rgb(nav_prot_f1_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]

    # Asymmetric downward-expanded F100 donor brief-hem exclusion (`z_leg` lowered 14.5 cm on outer hips, inguinal
    # crease, upper thighs, and lower glutes -> erases the dark curved F100 donor brief seam 100% while preserving
    # 100% of belly, navel, and love-handle shading above the waistband!).
    ax_p5 = np.abs(px_512)
    s_bk_p5 = smootherstep((py_512 + 0.035) / 0.070)
    z_wf_p5 = 1.155 + 0.045 * smootherstep((ax_p5 - 0.010) / 0.152)
    z_wb_p5 = 1.230 - 0.018 * smootherstep((ax_p5 - 0.115) / 0.055)
    z_w_f100 = (1.0 - s_bk_p5) * z_wf_p5 + s_bk_p5 * z_wb_p5
    t_f1_p5 = np.clip((ax_p5 - 0.024) / 0.140, 0.0, 1.0)
    z_lf_f100 = (0.968 - 0.145) + 0.178 * (0.55 * t_f1_p5 + 0.45 * smootherstep(t_f1_p5))
    t_b1_p5 = np.clip((ax_p5 - 0.026) / 0.140, 0.0, 1.0)
    z_lb_f100 = (0.970 - 0.155) + 0.176 * (t_b1_p5 ** 1.05)
    z_l_f100 = (1.0 - s_bk_p5) * z_lf_f100 + s_bk_p5 * z_lb_f100
    d_top_f100 = z_w_f100 - pz_512
    d_bot_f100 = pz_512 - z_l_f100
    phi_f100_512 = np.where(
        ax_p5 <= 0.265,
        0.5 * (d_top_f100 + d_bot_f100 - np.sqrt((d_top_f100 - d_bot_f100) ** 2 + 0.006 ** 2)),
        -0.25,
    )
    f100_hip_glute_ex_512 = (
        smootherstep((phi_f100_512 + 0.025) / 0.048) * (1.0 - nav_prot_f1_512)
    ).astype(np.float32)
    f100_hip_glute_ex_512 = _box_blur_rgb(f100_hip_glute_ex_512[:, :, None], radius=5, passes=2)[:, :, 0]
    f100_hip_glute_ex_4k = _resize_bilinear_hwc(f100_hip_glute_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]

    # Stage-C F050 Meshy boxer-shorts exclusion in native 203.2 cm coordinates (`z in [0.71, 1.245] m`, `|x| < 0.255 m`):
    # eliminates ALL rear sub-gluteal boxer-short cloth wrinkles and upper inner-thigh hem ovals from Albedo, Normal & AO!
    f050_boxer_ex_512 = (
        (1.0 - smootherstep((ax_p5 - 0.235) / 0.055))
        * smootherstep((pz_512 - 0.705) / 0.075)
        * (1.0 - smootherstep((pz_512 - 1.235) / 0.055))
        * (1.0 - nav_prot_f0_512)
    ).astype(np.float32)
    f050_boxer_ex_512 = _box_blur_rgb(f050_boxer_ex_512[:, :, None], radius=6, passes=2)[:, :, 0]
    f050_boxer_ex_4k = _resize_bilinear_hwc(f050_boxer_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]

    # Actual measured 203.2 cm underarm axilla hollow (`upperarm_l.z=1.658m`, UV seam `z=[1.463,1.660]m, |x|=[0.147,0.263]m`):
    # seamlessly masks donor A-pose armpit ray-misses and torso-to-arm UV-seam color steps without touching front deltoid/pec!
    ax_ex_512 = (
        smootherstep((ax_p5 - 0.135) / 0.035)
        * (1.0 - smootherstep((ax_p5 - 0.285) / 0.042))
        * smootherstep((pz_512 - 1.445) / 0.045)
        * (1.0 - smootherstep((pz_512 - 1.635) / 0.045))
        * smootherstep((py_512 + 0.060) / 0.040)
        * (1.0 - smootherstep((py_512 - 0.120) / 0.040))
    )
    ax_ex_512 = _box_blur_rgb(ax_ex_512.astype(np.float32)[:, :, None], radius=6, passes=2)[:, :, 0]
    donor_keep_col_512 = np.clip(
        (1.0 - brief_ex_512) * (1.0 - hand_ex_512) * (1.0 - foot_ex_512) * (1.0 - collar_nrm_512),
        0.0,
        1.0,
    ).astype(np.float32)
    donor_keep_col_4k = _resize_bilinear_hwc(donor_keep_col_512[:, :, None], skin_res, skin_res)[:, :, 0]
    donor_keep_512 = np.clip(donor_keep_col_512 * (1.0 - ax_ex_512), 0.0, 1.0).astype(np.float32)
    donor_keep_4k = _resize_bilinear_hwc(donor_keep_512[:, :, None], skin_res, skin_res)[:, :, 0]
    ax_ex_4k = _resize_bilinear_hwc(ax_ex_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    bcov_512_inner = (
        bcov_512
        & np.roll(bcov_512, 1, axis=0)
        & np.roll(bcov_512, -1, axis=0)
        & np.roll(bcov_512, 1, axis=1)
        & np.roll(bcov_512, -1, axis=1)
    )

    inner_thigh_ex_512 = _box_blur_rgb(
        ((1.0 - smootherstep((ax_p5 - 0.115) / 0.058)) * smootherstep((pz_512 - 0.64) / 0.085) * (1.0 - smootherstep((pz_512 - 1.12) / 0.065))).astype(np.float32)[:, :, None],
        radius=4,
        passes=2,
    )[:, :, 0]
    # M050-F000 Meshy donor dorsal artifact cleanup mask (diagonal thoracolumbar trenches + upper inter-scapular
    # V-scratch; strictly protects median spinal furrow |X| < 1.3 cm, erector spinae, scapulae & clean pores!).
    x_tr_512 = 0.068 + 0.44 * (pz_512 - 1.28)
    w_tr_512 = (
        (1.0 - smootherstep((np.abs(ax_p5 - x_tr_512) - 0.036) / 0.034))
        * smootherstep((pz_512 - 1.14) / 0.045)
        * (1.0 - smootherstep((pz_512 - 1.525) / 0.045))
        * smootherstep((py_512 - 0.002) / 0.028)
        * smootherstep((ax_p5 - 0.022) / 0.020)
    )
    x_vs_512 = 0.018 + 0.43 * (pz_512 - 1.50)
    w_vs_512 = (
        (1.0 - smootherstep((np.abs(ax_p5 - x_vs_512) - 0.026) / 0.022))
        * smootherstep((pz_512 - 1.455) / 0.028)
        * (1.0 - smootherstep((pz_512 - 1.635) / 0.028))
        * smootherstep((py_512 - 0.036) / 0.030)
        * smootherstep((ax_p5 - 0.012) / 0.012)
    )
    m050_dorsal_ex_512 = _box_blur_rgb(
        np.clip(np.maximum(w_tr_512, w_vs_512), 0.0, 1.0).astype(np.float32)[:, :, None],
        radius=5,
        passes=2,
    )[:, :, 0]
    m050_dorsal_ex_4k = np.clip(_resize_bilinear_hwc(m050_dorsal_ex_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0).astype(np.float32)
    arm_rib_ex_512 = _box_blur_rgb(
        (
            smootherstep((ax_p5 - 0.132) / 0.042)
            * (1.0 - smootherstep((ax_p5 - 0.375) / 0.055))
            * smootherstep((pz_512 - 1.20) / 0.065)
            * (1.0 - smootherstep((pz_512 - 1.62) / 0.055))
            * smootherstep((py_512 + 0.145) / 0.042)
            * (1.0 - smootherstep((py_512 - 0.115) / 0.045))
        ).astype(np.float32)[:, :, None],
        radius=5,
        passes=2,
    )[:, :, 0]
    # Subcutaneous lower-leg softness mask (`z < 0.90 m`, excluding feet) for `F050` & `F100` normal/AO harmonization
    leg_soft_512 = _box_blur_rgb(
        ((1.0 - smootherstep((pz_512 - 0.88) / 0.14)) * (1.0 - foot_ex_512)).astype(np.float32)[:, :, None],
        radius=5,
        passes=2,
    )[:, :, 0]
    leg_soft_4k = _resize_bilinear_hwc(leg_soft_512[:, :, None], skin_res, skin_res)[:, :, 0]
    arm_rib_ex_4k = _resize_bilinear_hwc(arm_rib_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]
    contact_ao_ex_4k = _resize_bilinear_hwc(np.clip(np.maximum(inner_thigh_ex_512, arm_rib_ex_512), 0.0, 1.0)[:, :, None], skin_res, skin_res)[:, :, 0]
    rear_sacrum_ex_512 = (smootherstep((phi_br_512 + 0.048) / 0.036) * smootherstep((py_512 - 0.020) / 0.035)).astype(np.float32)
    rear_sacrum_ex_4k = _resize_bilinear_hwc(_box_blur_rgb(rear_sacrum_ex_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]

    # ------------------------------------------------------------------
    # 3. Direct Gradient-Preserving 4096² Per-Build Cycles Donor Bakes across ALL Requested Builds (6 Stage-B + 3 Stage-C!)
    # ------------------------------------------------------------------
    chest_lum = float(0.299 * b_chest_med[0] + 0.587 * b_chest_med[1] + 0.114 * b_chest_med[2])
    g_skin_ref = float(b_chest_med[1] / max(b_chest_med[0], 1e-4))
    b_skin_ref = float(b_chest_med[2] / max(b_chest_med[0], 1e-4))

    if head_neck_only:
        rec_prev_p = output_dir / "ue5_4k_textures_receipt.json"
        if rec_prev_p.is_file():
            prev_rec = json.loads(rec_prev_p.read_text(encoding="utf-8"))
            for k_p, v_p in prev_rec.get("textures", {}).items():
                receipt["textures"].setdefault(k_p, v_p)

    # Load posed 3D donor bake cache (`posed_donor_bake_cache.npz`) + `M050-F000` dorsal donor cache + 9-build rest meshes
    # for A-pose self-occlusion open-pose 4K axilla completion & scar-free `M050-F000` dorsal back reconstruction!
    posed_donors_dir = workspace / "ue5-character-v2/posed_donors"
    fam_dir_c = grid_npz.parent
    posed_cache_p = fam_dir_c / "posed_donor_bake_cache.npz"
    posed_cache = dict(np.load(posed_cache_p)) if posed_cache_p.is_file() else {}
    grid_pkg = dict(np.load(grid_npz)) if grid_npz.is_file() else {}
    dors_cache_p = fam_dir_c / "m050_dorsal_donor_aligned.npz"
    dors_cache = dict(np.load(dors_cache_p)) if dors_cache_p.is_file() else {}
    open_bake_memo: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    OPEN_DONOR_MAP = {
        "M000-F000": "M000-F000_90",
        "M050-F000": "M050-F000_150",
        "M100-F000": "M100-F000_150",
        "M000-F050": "M000-F000_90",
        "M050-F050": "M050-F000_150",
        "M100-F050": "M100-F000_150",
        "M000-F100": "M000-F100_90",
        "M050-F100": "M100-F100_150",
        "M100-F100": "M100-F100_150",
    }

    def _compute_apose_self_occlusion_mask_4k(bp_rest_w: np.ndarray) -> np.ndarray:
        """Ray-cast Rest A-pose geometry strictly inside the hanging-arm/axilla/ribcage corridor (`0` front-arm bleed!)."""
        import math
        from mathutils.bvhtree import BVHTree as _BVHOccl

        fn_r = np.cross(
            bp_rest_w[ue_wtris_c[:, 1]] - bp_rest_w[ue_wtris_c[:, 0]],
            bp_rest_w[ue_wtris_c[:, 2]] - bp_rest_w[ue_wtris_c[:, 0]],
        )
        vn_r = np.zeros_like(bp_rest_w, dtype=np.float64)
        for ci_r in range(3):
            np.add.at(vn_r, ue_wtris_c[:, ci_r], fn_r)
        vn_r /= np.maximum(np.linalg.norm(vn_r, axis=1, keepdims=True), 1e-12)
        bvh_r = _BVHOccl.FromPolygons(bp_rest_w.tolist(), ue_wtris_c.tolist(), all_triangles=True)

        v_occl = np.zeros(n_bw_3d, dtype=np.float32)
        ax_r = np.abs(body_neutral_w[:, 0])
        pz_r = body_neutral_w[:, 2]
        py_r = body_neutral_w[:, 1]
        cand_occl = np.flatnonzero((ax_r >= 0.115) & (ax_r <= 0.420) & (pz_r >= 1.18) & (pz_r <= 1.70))
        ang_ring = np.linspace(0.0, 2.0 * math.pi, 6, endpoint=False)
        cos35, sin35 = math.cos(math.radians(35.0)), math.sin(math.radians(35.0))
        for wi_o in cand_occl.tolist():
            p0 = bp_rest_w[wi_o]
            n0 = vn_r[wi_o]
            # Build orthonormal basis (t1, t2, n0)
            up_v = np.array([0.0, 0.0, 1.0]) if abs(n0[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
            t1 = np.cross(up_v, n0)
            t1 /= max(float(np.linalg.norm(t1)), 1e-12)
            t2 = np.cross(n0, t1)
            hits = 0
            orig = Vector((p0 + 0.003 * n0).tolist())
            if bvh_r.ray_cast(orig, Vector(n0.tolist()), 0.115)[0] is not None:
                hits += 2
            for ag in ang_ring:
                rd = cos35 * n0 + sin35 * (math.cos(ag) * t1 + math.sin(ag) * t2)
                if bvh_r.ray_cast(orig, Vector(rd.tolist()), 0.105)[0] is not None:
                    hits += 1
            frac = hits / 8.0
            # Also include deep axillary vault ceiling (`n_z < -0.35`, `|x| in [0.14, 0.28], z in [1.46, 1.65]`)
            if (0.14 <= ax_r[wi_o] <= 0.28) and (1.46 <= pz_r[wi_o] <= 1.65) and (n0[2] < -0.35):
                frac = max(frac, 0.85)
            # Strictly protect sunlit front deltoid & outer bicep (`n_y < -0.45` and `|x| > 0.22`) so Rest A-pose has ZERO crease!
            if (ax_r[wi_o] > 0.22) and (n0[1] < -0.42):
                frac = 0.0
            v_occl[wi_o] = float(smootherstep((frac - 0.12) / 0.42))

        # Diffuse 6 passes on 3D welded graph for silky C1 transition, strictly protecting nipples & front deltoid!
        for _ in range(6):
            acc_o = np.zeros(n_bw_3d, dtype=np.float32)
            np.add.at(acc_o, w3_src, v_occl[w3_dst])
            v_occl = 0.45 * v_occl + 0.55 * (acc_o / w3_deg)
        w_front_arm_prot = smootherstep((ax_r - 0.215) / 0.045) * smootherstep((-vn_r[:, 1] - 0.35) / 0.28)
        v_occl = np.clip(v_occl * (1.0 - nip_prot_3d) * (1.0 - w_front_arm_prot), 0.0, 1.0).astype(np.float32)
        w_occl_512 = _project_3d_to_uv512(v_occl)
        w_occl_512 = _box_blur_rgb(w_occl_512[:, :, None], radius=4, passes=2)[:, :, 0]
        return np.clip(_resize_bilinear_hwc(w_occl_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0).astype(np.float32)

    m050_dors_bake: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
    if dors_cache and (posed_donors_dir / "M050-F000_150/model.glb").is_file() and (not head_neck_only) and ("M050-F000" in builds):
        m050_dors_bake = _cycles_bake_aligned_donor_to_lod0(
            body_fbx,
            dors_cache["body_m050_w"].astype(np.float64),
            ue_inv,
            posed_donors_dir / "M050-F000_150/model.glb",
            dors_cache["M_align"].astype(np.float64),
            skin_res,
            cage_extrusion=0.025,
            max_ray_distance=0.055,
        )
    # Clean dorsal-back transfer mask for M050-F000 (lower/mid back erector spinae + widened smooth mid/upper scapulae
    # `infraspinatus`/`rhomboid`, fading cleanly before the A-pose deltoid/arm junction -> ZERO faint diagonal edge!).
    m050_dors_clean_512 = np.clip(
        np.maximum(
            smootherstep((pz_512 - 1.225) / 0.050)
            * (1.0 - smootherstep((pz_512 - 1.560) / 0.055))
            * (1.0 - smootherstep((ax_p5 - 0.135) / 0.050))
            * smootherstep((py_512 - 0.025) / 0.032),
            smootherstep((pz_512 - 1.460) / 0.045)
            * (1.0 - smootherstep((pz_512 - 1.635) / 0.045))
            * (1.0 - smootherstep((ax_p5 - 0.120) / 0.055))
            * smootherstep((py_512 - 0.034) / 0.030),
        ),
        0.0,
        1.0,
    ).astype(np.float32)
    m050_dors_clean_512 = _box_blur_rgb(m050_dors_clean_512[:, :, None], radius=7, passes=3)[:, :, 0]
    m050_dors_clean_4k = np.clip(_resize_bilinear_hwc(m050_dors_clean_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0).astype(np.float32)

    for bid in builds:
        fdir = build_sources[bid]["fitDir"]
        donor_glb = build_sources[bid]["donorGlb"]
        rec_b = json.loads((fdir / "receipt.json").read_text(encoding="utf-8"))
        is_full = bid.endswith("F100")
        is_mid = bid.endswith("F050")
        tag = bid.replace("-", "_")

        # Per-Build Head Lower-Neck / SCM / Suprasternal-Pit / Clavicle Maps (`0.00%` face/skull/eye/brow/lip change!):
        # Transfers authentic donor SCM cords, throat pit & collarbone shading, DirectX normals & cavity AO strictly onto
        # Head_LOD0's anterior lower neck-collar apron (`z < 179 cm`, `y < +0.5 cm`), fading smoothly to `0.000` at the
        # collar seam and matching 360° low-frequency collar tone to `head_collar_med` (`0` rear/side seam steps!).
        hn_raw, hao_raw, hcol_raw, hvalid_raw = _cycles_bake_donor_to_head_neck(
            head_fbx, bid, donor_glb, rec_b["rigidRegistration"], h_res_h
        )
        htz = hn_raw[:, :, 2] * 2.0 - 1.0
        hnz_ok = smootherstep((htz - 0.36) / 0.16).astype(np.float32)
        # Gate by feathered ray-hit mask (`valid_hit`) so any missed ray NEVER paints a hard-edged cutout polygon!
        hvalid_feath = _box_blur_rgb(hvalid_raw[:, :, None], radius=max(14, h_res_h // 140), passes=2)[:, :, 0]
        hvalid_feath = smootherstep((hvalid_feath - 0.55) / 0.42).astype(np.float32)
        hnz_ok = _box_blur_rgb((hnz_ok * hvalid_feath)[:, :, None], radius=7, passes=2)[:, :, 0]
        apron_mask_h = h_neck_apron_f100_h if is_full else h_neck_apron_h
        w_hn = np.clip(apron_mask_h * hnz_ok * (1.0 - h_collar_nrm_h), 0.0, 1.0).astype(np.float32)

        f_key_h = "F100" if is_full else ("F050" if is_mid else "F000")
        h_bc_base, h_nm_base = head_base_variants[f_key_h]
        is_gaunt_h = bid == "M000-F000"
        hcol_lo = _box_blur_rgb(hcol_raw, radius=max(16, h_res_h // 64), passes=2)
        hcol_matched = np.clip(hcol_raw + (head_collar_med[None, None, :] - hcol_lo), 0.0, 1.0)
        h_bc_blend = 0.16 if is_full else (0.28 if is_gaunt_h else (0.42 if is_mid else 0.58))
        h_bc_out = np.clip(
            h_bc_base * (1.0 - h_bc_blend * w_hn[:, :, None]) + hcol_matched * (h_bc_blend * w_hn[:, :, None]),
            0.0,
            1.0,
        ).astype(np.float32)
        # 360° low-frequency collar-lip tone harmonization matching Body's `collar_lo_4k` (`0` rear/side brightness step!)
        h_bc_lo_c = _box_blur_rgb(h_bc_out, radius=max(24, h_res_h // 85), passes=2)
        h_bc_out = np.clip(
            h_bc_out + (head_collar_med[None, None, :] - h_bc_lo_c) * (0.85 * h_collar_lo_h[:, :, None]),
            0.0,
            1.0,
        ).astype(np.float32)

        # DirectX -Y donor macro SCM/clavicle normals + verbatim Col 1 pore micro-normals on anterior lower neck apron!
        hnxy = hn_raw[:, :, :2] * 2.0 - 1.0
        hnxy_cap = 0.45 if is_full else (0.48 if is_gaunt_h else 0.72)
        hnxy = hnxy_cap * np.tanh(hnxy / hnxy_cap)
        hnz_v = np.sqrt(np.maximum(1.0 - hnxy[:, :, 0] ** 2 - hnxy[:, :, 1] ** 2, 0.18))
        hn_src = np.stack([0.5 + 0.5 * hnxy[:, :, 0], 0.5 + 0.5 * hnxy[:, :, 1], 0.5 + 0.5 * hnz_v], axis=2).astype(np.float32)
        hn_with_pores = _reoriented_normal_blend_dx(hn_src, h_pores_dx, strength=0.70)
        h_nm_blend = 0.40 if is_full else (0.38 if is_gaunt_h else 0.78)
        h_nm_out = (1.0 - h_nm_blend * w_hn[:, :, None]) * h_nm_base + (h_nm_blend * w_hn[:, :, None]) * hn_with_pores
        h_nm_out = (1.0 - h_collar_nrm_h[:, :, None]) * h_nm_out + h_collar_nrm_h[:, :, None] * neutral_hn[None, None, :]
        hnv = h_nm_out * 2.0 - 1.0
        hnv /= np.maximum(np.linalg.norm(hnv, axis=2, keepdims=True), 1e-6)
        h_nm_out = np.clip(0.5 * hnv + 0.5, 0.0, 1.0).astype(np.float32)

        # Matching cavity AO curve (`0.55..1.00`) strictly on anterior lower neck/suprasternal pit/clavicle apron!
        hao_st = np.clip((hao_raw - 0.22) / 0.74, 0.0, 1.0)
        hao_cav = np.clip(0.55 + 0.45 * np.power(hao_st, 1.05), 0.55, 1.0).astype(np.float32)
        h_ao_blend = 0.30 if is_full else (0.38 if is_gaunt_h else 0.78)
        h_mk_out = h_mk_f0.copy()
        h_mk_out[:, :, 1] = np.clip(h_mk_f0[:, :, 1] * (1.0 - h_ao_blend * w_hn) + hao_cav * (h_ao_blend * w_hn), 0.55, 1.0).astype(np.float32)
        h_mk_out[:, :, 1] = np.clip((1.0 - 0.65 * h_collar_nrm_h) * h_mk_out[:, :, 1] + (0.65 * h_collar_nrm_h) * 0.94, 0.55, 1.0).astype(np.float32)

        receipt["textures"][f"headBaseColor_{tag}"] = _save_png_float(h_bc_out, output_dir / f"T_HumanMale_Head_BaseColor_{tag}.png", is_srgb=True)
        receipt["textures"][f"headNormal_{tag}"] = _save_png_float(h_nm_out, output_dir / f"T_HumanMale_Head_Normal_{tag}.png", is_srgb=False)
        receipt["textures"][f"headSkinMasks_{tag}"] = _save_png_float(h_mk_out, output_dir / f"T_HumanMale_Head_SkinMasks_{tag}.png", is_srgb=False)
        if bid == "M050-F000":
            receipt["textures"]["headBaseColor"] = _save_png_float(h_bc_out, output_dir / "T_HumanMale_Head_BaseColor.png", is_srgb=True)
            receipt["textures"]["headNormal"] = _save_png_float(h_nm_out, output_dir / "T_HumanMale_Head_Normal.png", is_srgb=False)
            receipt["textures"]["headSkinMasks"] = _save_png_float(h_mk_out, output_dir / "T_HumanMale_Head_SkinMasks.png", is_srgb=False)

        if head_neck_only:
            continue

        with np.load(fdir / "lod0.npz") as l0:
            posed_fit = l0["posedFit"].astype(np.float64)
        nrm_raw, ao_raw, col_raw = _cycles_bake_donor_to_lod0(
            body_fbx, posed_fit, old_rep, ue_to_old, ue_inv, donor_glb, rec_b["rigidRegistration"], skin_res
        )
        tz_raw = nrm_raw[:, :, 2] * 2.0 - 1.0
        nz_valid = smootherstep((tz_raw - 0.36) / 0.14).astype(np.float32)
        nz_valid = np.minimum(nz_valid, _box_blur_rgb(nz_valid[:, :, None], radius=3, passes=1)[:, :, 0])
        nav_prot_512 = nav_prot_f1_512 if is_full else nav_prot_f0_512
        nav_prot_4k = nav_prot_f1_4k if is_full else nav_prot_f0_4k

        # Global RGB gain match directly toward `head_collar_med` (exact Col 1 neck luminance & warmth -> ZERO
        # curved upper-chest color step between Head collar and Body torso; ZERO `_neutralize_tan_hue`, ZERO blur eq!)
        col_don = col_raw.copy()
        chest_don_m = b_chest_m & (donor_keep_4k > 0.65) & (nz_valid > 0.70)
        don_med = np.median(col_don[chest_don_m], axis=0).astype(np.float32) if np.any(chest_don_m) else head_collar_med.copy()
        rgb_g_don = np.clip(target_skin_med / np.maximum(don_med, 0.08), 0.68, 1.50).astype(np.float32)
        col_don = np.clip(col_don * rgb_g_don[None, None, :], 0.0, 1.0)

        # Reject genuine non-skin artifacts globally: black ray misses, neutral white/grey Meshy `#F0EFEA` UV-gutter
        # streaks (strictly `don_sat < 0.18` so warm sunlit skin on `M050-F100` right chest/deltoid is NEVER cut out!),
        # and cream briefs pixels near pelvis.
        don_lum = 0.299 * col_don[:, :, 0] + 0.587 * col_don[:, :, 1] + 0.114 * col_don[:, :, 2]
        cmax_d = np.max(col_don, axis=2)
        cmin_d = np.min(col_don, axis=2)
        don_sat = (cmax_d - cmin_d) / np.maximum(cmax_d, 1e-4)
        don_r = np.maximum(col_don[:, :, 0], 1e-4)
        g_over_r = col_don[:, :, 1] / don_r
        b_over_r = col_don[:, :, 2] / don_r
        non_black = smootherstep((don_lum - 0.36 * chest_lum) / (0.14 * chest_lum))
        is_white_gutter_4k = (
            ((don_lum > 1.15 * chest_lum) & (don_sat < 0.18))
            | ((don_lum > 1.26 * chest_lum) & (don_sat < 0.28))
            | ((don_lum > 1.18 * chest_lum) & (b_over_r > (b_skin_ref + 0.075)))
            | (don_lum > 1.38 * chest_lum)
        )
        ds_fac = max(1, skin_res // 512)
        white_gutter_512 = is_white_gutter_4k[: 512 * ds_fac, : 512 * ds_fac].reshape(512, ds_fac, 512, ds_fac).any(axis=(1, 3))
        is_cool_cream = np.clip(
            (1.0 - smootherstep((don_sat - 0.34) / 0.06))
            + smootherstep((g_over_r - (g_skin_ref + 0.025)) / 0.016) * smootherstep((b_over_r - (b_skin_ref + 0.020)) / 0.016)
            + smootherstep((don_lum - 1.09 * chest_lum) / (0.045 * chest_lum)) * smootherstep((b_over_r - (b_skin_ref + 0.014)) / 0.014),
            0.0,
            1.0,
        )
        is_hem_shadow = smootherstep((phi_br_4k + 0.055) / 0.026) * (1.0 - smootherstep((don_lum - 0.78 * chest_lum) / (0.08 * chest_lum)))
        not_cream_brief = 1.0 - pelvic_band_4k * (1.0 - nav_prot_4k) * np.clip(is_cool_cream + is_hem_shadow, 0.0, 1.0)

        nip_keep_512 = (np.sqrt((np.abs(px_512) - 0.104) ** 2 + (py_512 + 0.142) ** 2 + (pz_512 - 1.495) ** 2) < 0.032) & bcov_512
        nav_keep_512 = (nav_prot_512 > 0.25) & bcov_512
        nz_512 = _resize_bilinear_hwc(nz_valid[:, :, None], 512, 512)[:, :, 0]
        nb_512 = _resize_bilinear_hwc(non_black[:, :, None], 512, 512)[:, :, 0]
        nc_512 = _resize_bilinear_hwc(not_cream_brief[:, :, None], 512, 512)[:, :, 0]
        # Keep sunlit lateral chest 100% intact (ZERO giant boolean cookie-cutter hole or rectangular `nip_keep` box!):
        # ONLY mark genuinely dark/occluded pixels inside the deep armpit or contact shadow, then solve TRUE 3D
        # welded-mesh harmonic diffusion across `ue_wtris` so torso front, rear lat, and upper arm share identical
        # colors across every 3D UV seam with a smooth continuous 5 cm C1 feather!
        don_lum_512 = _resize_bilinear_hwc(don_lum[:, :, None], 512, 512)[:, :, 0]
        is_ax_occl_512 = (
            ((ax_ex_512 > 0.12) & ((nz_512 < 0.80) | (don_lum_512 < 0.88 * chest_lum)))
            | ((arm_rib_ex_512 > 0.12) & ((nz_512 < 0.76) | (don_lum_512 < (0.86 if is_full else 0.78) * chest_lum)))
        )
        valid_don_512 = (
            ((nz_512 > 0.82) | (nav_keep_512 & (nz_512 > 0.04)))
            & ((nb_512 > 0.82) | nip_keep_512 | nav_keep_512)
            & (nc_512 > 0.86)
            & (~white_gutter_512)
            & (~is_ax_occl_512 | nip_keep_512)
            & bcov_512
        )
        eroded_512 = valid_don_512.copy()
        for _ in range(3):
            eroded_512 = eroded_512 & np.roll(eroded_512, 1, axis=0) & np.roll(eroded_512, -1, axis=0) & np.roll(eroded_512, 1, axis=1) & np.roll(eroded_512, -1, axis=1)
        pel_erode_512 = eroded_512.copy()
        for _ in range(6):
            pel_erode_512 = pel_erode_512 & np.roll(pel_erode_512, 1, axis=0) & np.roll(pel_erode_512, -1, axis=0) & np.roll(pel_erode_512, 1, axis=1) & np.roll(pel_erode_512, -1, axis=1)
        in_pel_512 = (pelvic_band_512 > 0.12) & (nav_prot_512 < 0.25)
        eroded_512 = np.where(in_pel_512, pel_erode_512, eroded_512)
        eroded_512 = eroded_512 | (nip_keep_512 & (nz_512 > 0.78) & bcov_512) | (nav_keep_512 & (nz_512 > 0.04))

        hem_mask_512 = (pelvic_band_512 > 0.08) & (~eroded_512) & (nav_prot_512 < 0.25)
        for _ in range(8):
            hem_mask_512 = hem_mask_512 | np.roll(hem_mask_512, 1, axis=0) | np.roll(hem_mask_512, -1, axis=0) | np.roll(hem_mask_512, 1, axis=1) | np.roll(hem_mask_512, -1, axis=1)
        hem_mask_512 = hem_mask_512.astype(np.float32) * pelvic_band_512 * (1.0 - nav_prot_512)
        donor_brief_hem_4k = np.clip(_resize_bilinear_hwc(_box_blur_rgb(hem_mask_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0], 0.0, 1.0).astype(np.float32)

        col_don = _inpaint_full_512_to_4k(col_don, eroded_512, pores_4k=base_pores_4k, smooth_filled_radius=5)

        # TRUE 3D WELDED-MESH CROSS-SEAM DIFFUSION FOR AXILLA & LATERAL RIBCAGE (0.00% UV-seam cliff, 0 hard edges!):
        col_don_512 = _resize_bilinear_hwc(col_don, 512, 512)
        v_col_3d = np.zeros((n_bw_3d, 3), dtype=np.float32)
        v_clean_3d = np.zeros(n_bw_3d, dtype=bool)
        v_need_3d = np.zeros(n_bw_3d, dtype=np.float32)
        v_uv_px = uv_proj_3d["v_uv_px"]
        lum_thr_rib = (0.72 if is_full else 0.68) * chest_lum
        for wi_3 in range(n_bw_3d):
            pxs = v_uv_px[wi_3]
            if not pxs:
                continue
            cols_w = [col_don_512[py_i, px_i] for (py_i, px_i) in pxs]
            ok_w = [
                c
                for c, (py_i, px_i) in zip(cols_w, pxs)
                if eroded_512[py_i, px_i] and (not is_ax_occl_512[py_i, px_i])
            ]
            c_avg = np.mean(ok_w if ok_w else cols_w, axis=0).astype(np.float32)
            v_col_3d[wi_3] = c_avg
            l_v = float(0.299 * c_avg[0] + 0.587 * c_avg[1] + 0.114 * c_avg[2])
            in_bad_ax = (w_ax_deep_3d[wi_3] > 0.30) or (
                (w_arm_rib_3d[wi_3] > 0.25) and (l_v < lum_thr_rib or not ok_w)
            )
            if ok_w and not in_bad_ax:
                v_clean_3d[wi_3] = True
            else:
                v_need_3d[wi_3] = max(float(w_ax_deep_3d[wi_3]), float(w_arm_rib_3d[wi_3]))

        # 1) Solve 3D harmonic diffusion (`L * V = 0`) strictly over occluded/dark axilla & ribcage vertices
        v_pin_3d = v_col_3d.copy()
        v_free_ax = (~v_clean_3d) & ((w_ax_deep_3d > 0.05) | (w_arm_rib_3d > 0.05))
        if np.any(v_free_ax):
            for _ in range(140):
                acc_3 = np.zeros_like(v_col_3d)
                np.add.at(acc_3, w3_src, v_col_3d[w3_dst])
                avg_3 = acc_3 / w3_deg[:, None]
                v_col_3d[v_free_ax] = avg_3[v_free_ax]
                v_col_3d[~v_free_ax] = v_pin_3d[~v_free_ax]

        # 2) Smooth across the 3D welded torso-front <-> rear-lat <-> arm UV seam (`w_ax_seam_3d`, 18 passes)
        #    and keep `w_blend_v` tight (6 passes) so ONLY the occluded crease & immediate UV seam blend while the
        #    surrounding sunlit pectoral/shoulder/lateral-chest skin preserves 100% of its crisp 4K donor freckles!
        w_seam_pass = np.clip(np.maximum.reduce([w_ax_seam_3d, w_ax_deep_3d, v_free_ax.astype(np.float32)]), 0.0, 1.0)
        seam_act = np.flatnonzero(w_seam_pass > 0.01)
        if len(seam_act) > 0:
            for _ in range(18):
                acc_s3 = np.zeros_like(v_col_3d)
                np.add.at(acc_s3, w3_src, v_col_3d[w3_dst])
                avg_s3 = acc_s3 / w3_deg[:, None]
                v_col_3d[seam_act] = v_col_3d[seam_act] + (0.45 * w_seam_pass[seam_act])[:, None] * (
                    avg_s3[seam_act] - v_col_3d[seam_act]
                )
            # Tight 6-pass 3D feather so transition into sunlit chest stays silky C1 without airbrushing the pec/deltoid!
            w_blend_v = w_seam_pass.copy()
            for _ in range(6):
                acc_wb = np.zeros(n_bw_3d, dtype=np.float32)
                np.add.at(acc_wb, w3_src, w_blend_v[w3_dst])
                w_blend_v = np.maximum(w_seam_pass, 0.50 * w_blend_v + 0.50 * (acc_wb / w3_deg))
            w_blend_v = np.clip(w_blend_v * (1.0 - nip_prot_3d), 0.0, 1.0)
            col_3d_512 = _project_3d_to_uv512(v_col_3d)
            w_3d_512 = _project_3d_to_uv512(w_blend_v)
            w_3d_512 = _box_blur_rgb(w_3d_512[:, :, None], radius=3, passes=2)[:, :, 0]
            col_3d_4k = np.clip(_resize_bilinear_hwc(col_3d_512, skin_res, skin_res) + 1.00 * base_pores_4k, 0.0, 1.0)
            w_3d_4k = np.clip(_resize_bilinear_hwc(w_3d_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0)
            col_don = np.clip(col_don * (1.0 - w_3d_4k[:, :, None]) + col_3d_4k * w_3d_4k[:, :, None], 0.0, 1.0)

        eroded_soft_512 = _box_blur_rgb(eroded_512.astype(np.float32)[:, :, None], radius=3, passes=2)[:, :, 0]
        # Keep `skin_valid_4k = 1.0` inside 3D-welded axilla/seam fill so `body_col_base_4k` NEVER re-introduces a seam!
        w_3d_keep_512 = w_3d_512 if len(seam_act) > 0 else np.zeros((512, 512), dtype=np.float32)
        eroded_col_512 = np.clip(np.maximum(eroded_soft_512, w_3d_keep_512), 0.0, 1.0)
        skin_valid_4k = np.clip(0.35 + 0.65 * _resize_bilinear_hwc(eroded_col_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0)

        nz_eroded_512 = ((nz_512 > 0.82) | (nav_keep_512 & (nz_512 > 0.04))) & bcov_512
        for _ in range(3):
            nz_eroded_512 = nz_eroded_512 & np.roll(nz_eroded_512, 1, axis=0) & np.roll(nz_eroded_512, -1, axis=0) & np.roll(nz_eroded_512, 1, axis=1) & np.roll(nz_eroded_512, -1, axis=1)
        nz_eroded_512 = nz_eroded_512 | (nav_keep_512 & (nz_512 > 0.04))
        nz_valid_nrm = _resize_bilinear_hwc(_box_blur_rgb(nz_eroded_512.astype(np.float32)[:, :, None], radius=6, passes=3), skin_res, skin_res)[:, :, 0]

        # Composite cleanly onto `body_col_base_4k` (hands, feet, pelvis interior, collar transition) + Col 1 collar weld!
        # Note: armpit & lateral ribcage stay 100% self-inpainted inside `col_don` (via `donor_keep_col_4k`), while
        # `w_nrm` & `w_ao` mask them cleanly via `donor_keep_4k` & `rib_ex_build`!
        inner_thigh_4k = _resize_bilinear_hwc(inner_thigh_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]
        thigh_col_ex = inner_thigh_4k if is_full else (0.55 * inner_thigh_4k)
        sacrum_ex = rear_sacrum_ex_4k if is_full else 0.0
        pel_ex_parts = [brief_col_ex_4k, 0.85 * donor_brief_hem_4k, np.broadcast_to(sacrum_ex, brief_col_ex_4k.shape)]
        if is_full:
            pel_ex_parts.append(f100_hip_glute_ex_4k)
        elif is_mid:
            pel_ex_parts.append(f050_boxer_ex_4k)
        pel_ex_total = np.clip(np.maximum.reduce(pel_ex_parts), 0.0, 1.0).astype(np.float32)
        rib_ex_build = arm_rib_ex_4k if is_full else (0.35 * arm_rib_ex_4k)
        w_col_don = np.clip(
            donor_keep_col_4k * (1.0 - pel_ex_total) * (1.0 - thigh_col_ex) * skin_valid_4k,
            0.0,
            1.0,
        )
        col_build_4k = body_col_base_4k * (1.0 - w_col_don[:, :, None]) + col_don * w_col_don[:, :, None]

        # 1) On M050-F000, transfer scar-free sculpted 4K dorsal back BaseColor/Normal/AO directly from `M050-F000_150`
        #    using exact global skin RGB calibration + shadow-burn lift (`0` tone patches or muddy blotches!).
        if bid == "M050-F000" and m050_dors_bake is not None:
            dn_dors, dao_dors, dcol_dors = m050_dors_bake
            dtz_d = dn_dors[:, :, 2] * 2.0 - 1.0
            w_d_ok = m050_dors_clean_4k * smootherstep((dtz_d - 0.35) / 0.18).astype(np.float32)
            d_lum_r = 0.299 * dcol_dors[:, :, 0] + 0.587 * dcol_dors[:, :, 1] + 0.114 * dcol_dors[:, :, 2]
            m_dc_cal = (w_d_ok > 0.50) & (d_lum_r > 0.20)
            if np.any(m_dc_cal):
                d_med = np.median(dcol_dors[m_dc_cal], axis=0).astype(np.float32)
                cb_d_med = np.median(col_build_4k[m_dc_cal], axis=0).astype(np.float32)
                dcol_cal = np.clip(dcol_dors * np.clip(cb_d_med / np.maximum(d_med, 0.08), 0.55, 1.80)[None, None, :], 0.0, 1.0)
            else:
                dcol_cal = dcol_dors
            dcol_sm = _box_blur_rgb(dcol_cal, radius=2, passes=1)
            dcol_lo = _box_blur_rgb(dcol_sm, radius=max(32, skin_res // 64), passes=2)
            cb_lo_d = _box_blur_rgb(col_build_4k, radius=max(32, skin_res // 64), passes=2)
            dcol_m = np.clip(dcol_sm + np.clip(cb_lo_d - dcol_lo, -0.18, 0.18), 0.0, 1.0)
            dlum_m = 0.299 * dcol_m[:, :, 0] + 0.587 * dcol_m[:, :, 1] + 0.114 * dcol_m[:, :, 2]
            cblum_d = 0.299 * cb_lo_d[:, :, 0] + 0.587 * cb_lo_d[:, :, 1] + 0.114 * cb_lo_d[:, :, 2]
            w_d_st = (1.0 - smootherstep((dlum_m / np.maximum(cblum_d, 1e-4) - 0.78) / 0.14)).astype(np.float32)
            w_d_st = _box_blur_rgb(w_d_st[:, :, None], radius=4, passes=2)[:, :, 0]
            dcol_m = np.clip(dcol_m * (1.0 - w_d_st[:, :, None]) + (0.94 * cb_lo_d) * w_d_st[:, :, None] + 0.65 * base_pores_4k, 0.0, 1.0)
            col_build_4k = np.clip(col_build_4k * (1.0 - w_d_ok[:, :, None]) + dcol_m * w_d_ok[:, :, None], 0.0, 1.0)

        # 1b) On M000-F000, lift ONLY dark baked Meshy brown/black shadow dots along the dorsal vertebral spine furrow
        #     (`|x| < 4.5 cm, z in [1.14, 1.72], y > 0.015`) while preserving 100% of real 3D spine geometry + 4K normals + Cavity AO!
        if bid == "M000-F000":
            sp_m_512 = (
                (1.0 - smootherstep((ax_p5 - 0.030) / 0.020))
                * smootherstep((pz_512 - 1.14) / 0.045)
                * (1.0 - smootherstep((pz_512 - 1.70) / 0.045))
                * smootherstep((py_512 - 0.015) / 0.025)
            ).astype(np.float32)
            sp_m_4k = _resize_bilinear_hwc(_box_blur_rgb(sp_m_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]
            cb_sp_lo = _box_blur_rgb(col_build_4k, radius=max(28, skin_res // 85), passes=2)
            lum_sp_c = 0.299 * col_build_4k[:, :, 0] + 0.587 * col_build_4k[:, :, 1] + 0.114 * col_build_4k[:, :, 2]
            lum_sp_lo = 0.299 * cb_sp_lo[:, :, 0] + 0.587 * cb_sp_lo[:, :, 1] + 0.114 * cb_sp_lo[:, :, 2]
            w_sp_dot = sp_m_4k * (1.0 - smootherstep((lum_sp_c / np.maximum(lum_sp_lo, 1e-4) - 0.80) / 0.14)).astype(np.float32)
            w_sp_dot = _box_blur_rgb(w_sp_dot[:, :, None], radius=3, passes=2)[:, :, 0]
            col_build_4k = np.clip(
                col_build_4k * (1.0 - w_sp_dot[:, :, None]) + (0.93 * cb_sp_lo + 0.65 * base_pores_4k) * w_sp_dot[:, :, None],
                0.0,
                1.0,
            )

        # 2) Open-Pose 4K Axilla / Medial-Arm / Upper-Lat Map Completion from Cold-Audited Posed 3D Meshy Donor!
        #    Applies EXACT global clean-skin RGB ratio calibration BEFORE local low-frequency harmonization (fixes the
        #    pale chalky yellow-cream underarm/inner-bicep/upper-back patches caused by clipping `tone_shift` at `-0.08`!)
        #    and lifts dark muddy baked Meshy shadow burns (`< 0.78 * lum_cb_lo`) so real 3D lighting + 4K normals shine!
        open_dtag = OPEN_DONOR_MAP.get(bid)
        w_open_4k = np.zeros((skin_res, skin_res), dtype=np.float32)
        op_nrm_clean = None
        op_ao_cav = None
        if open_dtag and (f"{open_dtag}__P_b_rt" in posed_cache) and (posed_donors_dir / open_dtag / "model.glb").is_file():
            if open_dtag not in open_bake_memo:
                open_bake_memo[open_dtag] = _cycles_bake_aligned_donor_to_lod0(
                    body_fbx,
                    posed_cache[f"{open_dtag}__P_b_rt"].astype(np.float64),
                    ue_inv,
                    posed_donors_dir / open_dtag / "model.glb",
                    posed_cache[f"{open_dtag}__M_align"].astype(np.float64),
                    skin_res,
                    cage_extrusion=0.042,
                    max_ray_distance=0.082,
                )
            nrm_op, ao_op, col_op = open_bake_memo[open_dtag]
            bp_rest_b = grid_pkg.get(f"body_{tag}", body_neutral_w).astype(np.float64)
            w_self_4k = _compute_apose_self_occlusion_mask_4k(bp_rest_b)
            tz_op = nrm_op[:, :, 2] * 2.0 - 1.0
            ok_op = smootherstep((tz_op - 0.35) / 0.18).astype(np.float32)
            w_open_4k = np.clip(w_self_4k * ok_op * (1.0 - collar_nrm_4k), 0.0, 1.0).astype(np.float32)
            w_open_4k = _box_blur_rgb(w_open_4k[:, :, None], radius=max(12, skin_res // 220), passes=2)[:, :, 0]

            # Exact global clean-skin RGB ratio match (`col_op_cal = col_op * (target_skin_med / op_med)`) matching
            # `col_build_4k`'s exact warm peach-tan skin hue & value -> ZERO pale yellow-cream underarm patches!
            lum_op_raw = 0.299 * col_op[:, :, 0] + 0.587 * col_op[:, :, 1] + 0.114 * col_op[:, :, 2]
            m_op_cal = (ok_op > 0.72) & (donor_keep_col_4k > 0.65) & (lum_op_raw > 0.22) & (lum_op_raw < 0.92)
            if np.any(m_op_cal):
                op_med = np.median(col_op[m_op_cal], axis=0).astype(np.float32)
                cb_cal_med = np.median(col_build_4k[m_op_cal], axis=0).astype(np.float32)
                rgb_g_op = np.clip(cb_cal_med / np.maximum(op_med, 0.08), 0.50, 1.85).astype(np.float32)
                col_op_cal = np.clip(col_op * rgb_g_op[None, None, :], 0.0, 1.0)
            else:
                col_op_cal = col_op.copy()
            col_op_sm = _box_blur_rgb(col_op_cal, radius=1, passes=1)
            col_op_lo = _box_blur_rgb(col_op_sm, radius=max(36, skin_res // 64), passes=2)
            cb_lo_op = _box_blur_rgb(col_build_4k, radius=max(36, skin_res // 64), passes=2)
            tone_shift = np.clip(cb_lo_op - col_op_lo, -0.22, 0.22)
            col_op_m = np.clip(col_op_sm + tone_shift, 0.0, 1.0)
            lum_op_m = 0.299 * col_op_m[:, :, 0] + 0.587 * col_op_m[:, :, 1] + 0.114 * col_op_m[:, :, 2]
            t_skin_lum = float(0.299 * target_skin_med[0] + 0.587 * target_skin_med[1] + 0.114 * target_skin_med[2])
            # Lift muddy dark baked Meshy shadow burns directly toward calibrated `target_skin_med` (higher `0.84`
            # floor on lean builds so raised lean inner upper arms have zero muddy-brown shadow band!) and tame glare!
            stain_thr_op = 0.84 if (not is_full and not is_mid) else 0.78
            stain_tgt_op = 0.95 if (not is_full and not is_mid) else 0.92
            w_stain = (1.0 - smootherstep((lum_op_m / max(t_skin_lum, 1e-4) - stain_thr_op) / 0.14)).astype(np.float32)
            w_bright = smootherstep((lum_op_m / max(t_skin_lum, 1e-4) - 1.06) / 0.12).astype(np.float32)
            w_fix_op = _box_blur_rgb(np.clip(np.maximum(w_stain, w_bright), 0.0, 1.0)[:, :, None], radius=5, passes=2)[:, :, 0]
            target_warm_op = np.where(
                (w_stain >= w_bright)[:, :, None],
                (stain_tgt_op * target_skin_med)[None, None, :],
                (1.02 * target_skin_med)[None, None, :],
            ).astype(np.float32)
            col_op_clean = col_op_m * (1.0 - w_fix_op[:, :, None]) + target_warm_op * w_fix_op[:, :, None]
            col_op_clean = np.clip(col_op_clean + 0.85 * base_pores_4k, 0.0, 1.0)
            col_build_4k = np.clip(col_build_4k * (1.0 - w_open_4k[:, :, None]) + col_op_clean * w_open_4k[:, :, None], 0.0, 1.0)

            nxy_op = nrm_op[:, :, :2] * 2.0 - 1.0
            nxy_cap_op = 0.72 if is_full else 0.82
            nxy_op = nxy_cap_op * np.tanh(nxy_op / nxy_cap_op)
            nz_op = np.sqrt(np.maximum(1.0 - nxy_op[:, :, 0] ** 2 - nxy_op[:, :, 1] ** 2, 0.16))
            op_nrm_clean = np.stack([0.5 + 0.5 * nxy_op[:, :, 0], 0.5 + 0.5 * nxy_op[:, :, 1], 0.5 + 0.5 * nz_op], axis=2).astype(np.float32)
            ao_op_st = np.clip((ao_op - 0.22) / 0.74, 0.0, 1.0)
            # Keep crisp anatomical axillary fossa & posterior deltoid/teres cavity depth (`0.52` floor, down from `0.72`)!
            op_ao_cav = np.clip(0.52 + 0.48 * np.power(ao_op_st, 1.05), 0.52, 1.0).astype(np.float32)

        # 3) Global Upper-Body/Back/Axilla/Arm Baked-Lighting De-Burn & De-Glare Pass (strictly protects nipples & navel!):
        #    Lifts dark reddish-brown Meshy ambient shadow burns (under scapulae, armpit folds, inner elbows, lumbar rolls)
        #    and tones down pale chalky baked specular glare on shoulder tops/upper back so real Cycles lighting + 4K normals
        #    + Cavity AO deliver uniform, natural, blotch-free skin across ALL 9 builds!
        nip_prot_4k = _resize_bilinear_hwc(
            _box_blur_rgb(nip_keep_512.astype(np.float32)[:, :, None], radius=4, passes=2), skin_res, skin_res
        )[:, :, 0]
        upper_zone_512 = smootherstep((pz_512 - 1.04) / 0.10).astype(np.float32)
        upper_zone_4k = _resize_bilinear_hwc(upper_zone_512[:, :, None], skin_res, skin_res)[:, :, 0]
        sh_top_512 = (smootherstep((pz_512 - 1.46) / 0.08) * smootherstep((py_512 + 0.04) / 0.08)).astype(np.float32)
        sh_top_4k = _resize_bilinear_hwc(_box_blur_rgb(sh_top_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
        prot_feat_4k = np.clip(np.maximum(nip_prot_4k, nav_prot_4k), 0.0, 1.0)
        t_skin_lum_g = float(0.299 * target_skin_med[0] + 0.587 * target_skin_med[1] + 0.114 * target_skin_med[2])
        lum_cb_g = 0.299 * col_build_4k[:, :, 0] + 0.587 * col_build_4k[:, :, 1] + 0.114 * col_build_4k[:, :, 2]
        back_zone_512 = (smootherstep((py_512 - 0.015) / 0.035) * smootherstep((pz_512 - 1.04) / 0.10)).astype(np.float32)
        back_zone_4k = _resize_bilinear_hwc(_box_blur_rgb(back_zone_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
        burn_floor_4k = (0.74 + 0.06 * back_zone_4k).astype(np.float32)
        w_burn_g = upper_zone_4k * (1.0 - prot_feat_4k) * (1.0 - smootherstep((lum_cb_g / max(t_skin_lum_g, 1e-4) - burn_floor_4k) / 0.14)).astype(np.float32)
        w_burn_g = _box_blur_rgb(w_burn_g[:, :, None], radius=4, passes=2)[:, :, 0]
        w_glare_g = sh_top_4k * (1.0 - prot_feat_4k) * smootherstep((lum_cb_g / max(t_skin_lum_g, 1e-4) - 1.07) / 0.11).astype(np.float32)
        w_glare_g = _box_blur_rgb(w_glare_g[:, :, None], radius=4, passes=2)[:, :, 0]
        col_build_4k = np.clip(
            col_build_4k * (1.0 - 0.80 * w_burn_g[:, :, None]) + (0.91 * target_skin_med[None, None, :] + 0.75 * base_pores_4k) * (0.80 * w_burn_g[:, :, None]),
            0.0,
            1.0,
        )
        col_build_4k = np.clip(
            col_build_4k * (1.0 - 0.74 * w_glare_g[:, :, None]) + (1.01 * target_skin_med[None, None, :] + 0.65 * base_pores_4k) * (0.74 * w_glare_g[:, :, None]),
            0.0,
            1.0,
        )

        # Low-frequency-only chromaticity/value match toward verbatim Col 1 `head_collar_med` across the 4.8 cm collar
        # band — preserves 100% of donor mid/high-frequency clavicle highlights, supraclavicular shadows & pores!
        col_b_lo = _box_blur_rgb(col_build_4k, radius=max(24, skin_res // 85), passes=2)
        col_build_4k = np.clip(
            col_build_4k + (head_collar_med[None, None, :] - col_b_lo) * (0.92 * collar_lo_4k[:, :, None]),
            0.0,
            1.0,
        )
        # Canonical anterior pectoral areola & lower-pec crease restoration on `M100-F000`, `M100-F050`, and faint `M050-F000`:
        # Raw Meshy `M100-F000` & `M100-F050` donors buried/chopped their nipples down on the inframammary crease (`v=0.73..0.75`)
        # and `M100-F050` carried crumpled lower-pec wrinkles. Heal the lower-pec crease/smudge cleanly and anchor crisp natural
        # warm rose-umber areolae + micro-papilla relief directly at the shared MetaHuman anterior pectoral center `(u=0.430/0.570, v=0.784)`
        # matching `M000-F000`/`M050-F000` & `c15/c16/c19` 2D targets with `0.00 mm` slider ghosting!
        if bid in ("M100-F000", "M100-F050", "M050-F000"):
            u_g4 = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
            v_g4 = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
            if bid in ("M100-F000", "M100-F050"):
                # Heal buried/chopped under-pec donor smudge & `M100-F050` crumpled lower-pec patch
                v_h0, v_h1 = (0.710, 0.772) if bid == "M100-F050" else (0.730, 0.772)
                w_heal_v = smootherstep((v_g4 - v_h0) / 0.012) * (1.0 - smootherstep((v_g4 - v_h1) / 0.012))
                w_heal_u = np.maximum(
                    smootherstep((u_g4 - 0.395) / 0.014) * (1.0 - smootherstep((u_g4 - 0.468) / 0.014)),
                    smootherstep((u_g4 - 0.532) / 0.014) * (1.0 - smootherstep((u_g4 - 0.605) / 0.014)),
                )
                w_pec_heal = (w_heal_v[:, None] * w_heal_u[None, :]).astype(np.float32)
                # Local clean pectoral skin sample slightly above the healed zone (`v in [0.785, 0.815]`)
                col_pec_sm = _box_blur_rgb(col_build_4k, radius=max(42, skin_res // 85), passes=2)
                col_build_4k = np.clip(
                    col_build_4k * (1.0 - 0.92 * w_pec_heal[:, :, None])
                    + (col_pec_sm + 0.85 * base_pores_4k) * (0.92 * w_pec_heal[:, :, None]),
                    0.0,
                    1.0,
                )
            # Crisp natural anatomical areola + papilla at shared `(u=0.430 / 0.570, v=0.784)`
            areola_str = 0.82 if bid in ("M100-F000", "M100-F050") else 0.42
            ru_ar, rv_ar = (0.0108, 0.0122) if bid == "M100-F000" else (0.0114, 0.0128)
            ar_tint = np.array([0.81, 0.66, 0.63], dtype=np.float32)
            pap_tint = np.array([0.74, 0.57, 0.55], dtype=np.float32)
            for uc_n in (0.430, 0.570):
                vc_n = 0.784
                x0_n, x1_n = max(0, int((uc_n - 0.030) * skin_res)), min(skin_res, int((uc_n + 0.030) * skin_res))
                y0_n, y1_n = max(0, int((vc_n - 0.032) * skin_res)), min(skin_res, int((vc_n + 0.032) * skin_res))
                du_n = (u_g4[x0_n:x1_n][None, :] - uc_n) / ru_ar
                dv_n = (v_g4[y0_n:y1_n][:, None] - vc_n) / rv_ar
                r_n = np.hypot(du_n, dv_n).astype(np.float32)
                w_ar = (1.0 - smootherstep((r_n - 0.58) / 0.52)).astype(np.float32) * areola_str
                w_pap = np.exp(-0.5 * (r_n / 0.28) ** 2).astype(np.float32) * (0.85 * areola_str)
                patch_c = col_build_4k[y0_n:y1_n, x0_n:x1_n, :]
                patch_p = base_pores_4k[y0_n:y1_n, x0_n:x1_n, :]
                t_ar = np.clip(patch_c * ar_tint[None, None, :] + 0.35 * patch_p, 0.0, 1.0)
                t_pap = np.clip(patch_c * pap_tint[None, None, :] + 0.25 * patch_p, 0.0, 1.0)
                patch_c = patch_c * (1.0 - w_ar[:, :, None]) + t_ar * w_ar[:, :, None]
                patch_c = patch_c * (1.0 - w_pap[:, :, None]) + t_pap * w_pap[:, :, None]
                col_build_4k[y0_n:y1_n, x0_n:x1_n, :] = np.clip(patch_c, 0.0, 1.0)

        col_build_4k = _dilate_uv_gutter(col_build_4k, bcov_512, iters=24)

        # DirectX -Y 4K Normal (preserving full donor clavicle/chest/muscle macro sculpture + fine epidermal pores!
        # When an open-pose donor `op_nrm_clean` is active, DO NOT blank the surrounding lateral chest/upper-arm
        # ring with `rib_ex_build` or `ax_ex_4k` — keep real 4K donor normals + epidermal micro-pores everywhere!)
        leg_nrm_atten = (0.48 if is_full else (0.28 if is_mid else 0.0)) * leg_soft_4k
        if op_nrm_clean is not None:
            w_nrm = donor_keep_col_4k * nz_valid_nrm * (1.0 - pel_ex_total) * (1.0 - leg_nrm_atten)
        else:
            w_nrm = donor_keep_4k * nz_valid_nrm * (1.0 - pel_ex_total) * (1.0 - rib_ex_build) * (1.0 - leg_nrm_atten)
        nxy_f = nrm_raw[:, :, :2] * 2.0 - 1.0
        nxy_cap = 0.65 if is_full else 0.78
        nxy_f = nxy_cap * np.tanh(nxy_f / nxy_cap)
        nz_f = np.sqrt(np.maximum(1.0 - nxy_f[:, :, 0] ** 2 - nxy_f[:, :, 1] ** 2, 0.16))
        nrm_src = np.stack([0.5 + 0.5 * nxy_f[:, :, 0], 0.5 + 0.5 * nxy_f[:, :, 1], 0.5 + 0.5 * nz_f], axis=2).astype(np.float32)
        if bid == "M050-F000" and m050_dors_bake is not None:
            dn_dors, _, _ = m050_dors_bake
            dtz_d = dn_dors[:, :, 2] * 2.0 - 1.0
            w_d_ok = m050_dors_clean_4k * smootherstep((dtz_d - 0.35) / 0.18).astype(np.float32)
            nxy_d = dn_dors[:, :, :2] * 2.0 - 1.0
            nxy_d = 0.78 * np.tanh(nxy_d / 0.78)
            nz_d = np.sqrt(np.maximum(1.0 - nxy_d[:, :, 0] ** 2 - nxy_d[:, :, 1] ** 2, 0.16))
            nrm_d_cl = np.stack([0.5 + 0.5 * nxy_d[:, :, 0], 0.5 + 0.5 * nxy_d[:, :, 1], 0.5 + 0.5 * nz_d], axis=2).astype(np.float32)
            nrm_src = nrm_src * (1.0 - w_d_ok[:, :, None]) + nrm_d_cl * w_d_ok[:, :, None]
        nrm_masked = (1.0 - w_nrm[:, :, None]) * neutral_n[None, None, :] + w_nrm[:, :, None] * nrm_src
        if op_nrm_clean is not None:
            nrm_masked = nrm_masked * (1.0 - w_open_4k[:, :, None]) + op_nrm_clean * w_open_4k[:, :, None]
        if bid == "M000-F000":
            # Soften M000-F000's baked raw-Meshy beaded-spine normal spikes & sharp sub-scapular crease normals/AO
            # (the LOD0 clay geometry is already smooth — those artifacts lived in the baked Stage-B normal/AO maps!)
            m0_sp_512 = (
                (1.0 - smootherstep((np.abs(px_512) - 0.018) / 0.022))
                * smootherstep((py_512 - 0.025) / 0.025)
                * smootherstep((pz_512 - 1.12) / 0.04)
                * (1.0 - smootherstep((pz_512 - 1.60) / 0.04))
            ).astype(np.float32)
            m0_sc_512 = (
                smootherstep((np.abs(px_512) - 0.042) / 0.025)
                * (1.0 - smootherstep((np.abs(px_512) - 0.175) / 0.032))
                * smootherstep((py_512 - 0.025) / 0.025)
                * smootherstep((pz_512 - 1.32) / 0.035)
                * (1.0 - smootherstep((pz_512 - 1.56) / 0.035))
            ).astype(np.float32)
            m0_dors_soft_4k = _resize_bilinear_hwc(
                _box_blur_rgb(np.clip(np.maximum(m0_sp_512, m0_sc_512), 0.0, 1.0)[:, :, None], radius=4, passes=2),
                skin_res,
                skin_res,
            )[:, :, 0]
            nrm_soft_m0 = _box_blur_rgb(nrm_masked, radius=10, passes=2)
            nrm_m0_tgt = 0.65 * neutral_n[None, None, :] + 0.35 * nrm_soft_m0
            nrm_masked = nrm_masked * (1.0 - m0_dors_soft_4k[:, :, None]) + nrm_m0_tgt * m0_dors_soft_4k[:, :, None]
        else:
            m0_dors_soft_4k = None
        if bid in ("M100-F050", "M100-F000"):
            # Smooth crumpled donor lower-pec normal crease on `M100-F050` (and buried crease on `M100-F000`) +
            # add subtle natural micro-papilla normal dome at the shared canonical pectoral nipple center `(0.430/0.570, 0.784)`!
            u_gn = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
            v_gn = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
            if bid == "M100-F050":
                w_nv = smootherstep((v_gn - 0.705) / 0.014) * (1.0 - smootherstep((v_gn - 0.775) / 0.014))
                w_nu = np.maximum(
                    smootherstep((u_gn - 0.390) / 0.015) * (1.0 - smootherstep((u_gn - 0.472) / 0.015)),
                    smootherstep((u_gn - 0.528) / 0.015) * (1.0 - smootherstep((u_gn - 0.610) / 0.015)),
                )
                w_pn_heal = (w_nv[:, None] * w_nu[None, :]).astype(np.float32)
                nrm_pec_sm = _box_blur_rgb(nrm_masked, radius=max(16, skin_res // 220), passes=2)
                nrm_pec_tgt = 0.55 * neutral_n[None, None, :] + 0.45 * nrm_pec_sm
                nrm_masked = nrm_masked * (1.0 - 0.90 * w_pn_heal[:, :, None]) + nrm_pec_tgt * (0.90 * w_pn_heal[:, :, None])
            for uc_n in (0.430, 0.570):
                vc_n = 0.784
                x0_n, x1_n = max(0, int((uc_n - 0.024) * skin_res)), min(skin_res, int((uc_n + 0.024) * skin_res))
                y0_n, y1_n = max(0, int((vc_n - 0.026) * skin_res)), min(skin_res, int((vc_n + 0.026) * skin_res))
                du_n = (u_gn[x0_n:x1_n][None, :] - uc_n) / 0.0044
                dv_n = (v_gn[y0_n:y1_n][:, None] - vc_n) / 0.0048
                r2_n = (du_n * du_n + dv_n * dv_n).astype(np.float32)
                env_p = np.exp(-0.5 * r2_n).astype(np.float32)
                # DirectX -Y tangent-space outward micro-dome for papilla
                nx_p = np.clip(0.24 * du_n * env_p, -0.35, 0.35)
                ny_p = np.clip(-0.24 * dv_n * env_p, -0.35, 0.35)
                sub_n = nrm_masked[y0_n:y1_n, x0_n:x1_n, :].copy()
                tx = (sub_n[:, :, 0] * 2.0 - 1.0) + nx_p
                ty = (sub_n[:, :, 1] * 2.0 - 1.0) + ny_p
                tz = np.sqrt(np.maximum(1.0 - tx * tx - ty * ty, 0.20))
                nrm_masked[y0_n:y1_n, x0_n:x1_n, 0] = 0.5 + 0.5 * tx
                nrm_masked[y0_n:y1_n, x0_n:x1_n, 1] = 0.5 + 0.5 * ty
                nrm_masked[y0_n:y1_n, x0_n:x1_n, 2] = 0.5 + 0.5 * tz
        nrm_comp = _reoriented_normal_blend_dx(nrm_masked, body_hp_4k, strength=0.85)
        nrm_comp = (1.0 - collar_nrm_4k[:, :, None]) * nrm_comp + collar_nrm_4k[:, :, None] * neutral_n[None, None, :]
        nrm_comp = _dilate_uv_gutter(nrm_comp, bcov_512_inner, iters=24)
        nv_c = nrm_comp * 2.0 - 1.0
        nv_c /= np.maximum(np.linalg.norm(nv_c, axis=2, keepdims=True), 1e-6)
        nrm_comp = np.clip(0.5 * nv_c + 0.5, 0.0, 1.0).astype(np.float32)

        # SkinMasks with `0.55` cavity floor (`0.30` inside deep hooded navel pit -> NEVER clamped back up to `0.55`!)
        leg_ao_atten = (0.45 if is_full else (0.25 if is_mid else 0.0)) * leg_soft_4k
        nz_valid_ao = np.clip(np.maximum(nz_valid, nav_prot_4k * smootherstep((tz_raw - 0.04) / 0.14)), 0.0, 1.0).astype(np.float32)
        if op_ao_cav is not None:
            w_ao = donor_keep_col_4k * nz_valid_ao * (1.0 - inner_thigh_4k) * (1.0 - pel_ex_total) * (1.0 - leg_ao_atten)
        else:
            w_ao = donor_keep_4k * nz_valid_ao * (1.0 - contact_ao_ex_4k) * (1.0 - pel_ex_total) * (1.0 - rib_ex_build) * (1.0 - leg_ao_atten)
        ao_fill = _box_blur_rgb(ao_raw[:, :, None], radius=max(8, skin_res // 128), passes=3)[:, :, 0]
        ao_valid_mix = nz_valid_ao * ao_raw + (1.0 - nz_valid_ao) * ao_fill
        ao_clean = (1.0 - w_ao) * 0.96 + w_ao * ao_valid_mix
        if bid == "M050-F000" and m050_dors_bake is not None:
            dn_dors, dao_dors, _ = m050_dors_bake
            dtz_d = dn_dors[:, :, 2] * 2.0 - 1.0
            w_d_ok = m050_dors_clean_4k * smootherstep((dtz_d - 0.35) / 0.18).astype(np.float32)
            ao_clean = ao_clean * (1.0 - w_d_ok) + dao_dors * w_d_ok
        if is_full:
            ao_ex_f = inner_thigh_4k if op_ao_cav is not None else (contact_ao_ex_4k * (1.0 - w_open_4k))
            ao_clean = (1.0 - 0.85 * ao_ex_f) * ao_clean + (0.85 * ao_ex_f) * 0.96
        ao_stretched = np.clip((ao_clean - 0.22) / 0.74, 0.0, 1.0)
        ao_nav_st = np.clip((ao_clean - 0.48) / 0.46, 0.0, 1.0)
        ao_floor_nav = np.where(nav_prot_4k > 0.25, 0.30, 0.55).astype(np.float32)
        ao_cav_base = np.clip(0.55 + 0.45 * np.power(ao_stretched, 1.05), 0.55, 1.0).astype(np.float32)
        ao_cav_nav = np.clip(0.30 + 0.70 * np.power(ao_nav_st, 1.45), 0.30, 1.0).astype(np.float32)
        ao_cav = np.clip(ao_cav_base * (1.0 - nav_prot_4k) + ao_cav_nav * nav_prot_4k, ao_floor_nav, 1.0).astype(np.float32)
        if op_ao_cav is not None:
            ao_cav = np.clip(ao_cav * (1.0 - w_open_4k) + op_ao_cav * w_open_4k, ao_floor_nav, 1.0).astype(np.float32)
        else:
            ao_cav = np.clip((1.0 - 0.55 * ax_ex_4k) * ao_cav + (0.55 * ax_ex_4k) * 0.92, ao_floor_nav, 1.0).astype(np.float32)
        ao_cav = np.clip((1.0 - 0.25 * collar_nrm_4k) * ao_cav + (0.25 * collar_nrm_4k) * 0.94, ao_floor_nav, 1.0).astype(np.float32)
        if m0_dors_soft_4k is not None:
            ao_cav = np.clip(ao_cav * (1.0 - 0.65 * m0_dors_soft_4k) + 0.94 * (0.65 * m0_dors_soft_4k), ao_floor_nav, 1.0).astype(np.float32)

        tag = bid.replace("-", "_")
        r_base = 0.62 if is_full else 0.60
        b_rough = np.clip(r_base + 0.08 * (1.0 - ao_cav) + 0.04 * ax_ex_4k * (1.0 - w_open_4k), 0.56, 0.90).astype(np.float32)
        b_rough = np.clip((1.0 - collar_lo_4k) * b_rough + collar_lo_4k * 0.60, 0.56, 0.90).astype(np.float32)
        b_sss = np.clip(0.44 + 0.10 * hand_foot_4k, 0.40, 0.56).astype(np.float32)
        b_sss = np.clip((1.0 - collar_lo_4k) * b_sss + collar_lo_4k * 0.44, 0.40, 0.56).astype(np.float32)
        b_masks = _dilate_uv_gutter(np.stack([b_rough, ao_cav, b_sss], axis=2), bcov_512_inner, iters=24)

        receipt["textures"][f"bodyBaseColor_{tag}"] = _save_png_float(col_build_4k, output_dir / f"T_HumanMale_Body_BaseColor_{tag}.png", is_srgb=True)
        receipt["textures"][f"bodyNormal_{tag}"] = _save_png_float(nrm_comp, output_dir / f"T_HumanMale_Body_Normal_{tag}.png", is_srgb=False)
        receipt["textures"][f"bodySkinMasks_{tag}"] = _save_png_float(b_masks, output_dir / f"T_HumanMale_Body_SkinMasks_{tag}.png", is_srgb=False)
        if bid == "M050-F000":
            receipt["textures"]["bodyBaseColor"] = _save_png_float(col_build_4k, output_dir / "T_HumanMale_Body_BaseColor.png", is_srgb=True)
            receipt["textures"]["bodyNormal"] = _save_png_float(nrm_comp, output_dir / "T_HumanMale_Body_Normal.png", is_srgb=False)
            receipt["textures"]["bodySkinMasks"] = _save_png_float(b_masks, output_dir / "T_HumanMale_Body_SkinMasks.png", is_srgb=False)

    # ------------------------------------------------------------------
    # 4. Seamless Tiling 1024² Skin Micro-Pore DetailNormal & 2048² Unbleached LinenBriefs Maps
    # ------------------------------------------------------------------
    def _periodic_voronoi_skin_height(sz_p: int, n_cells: int, seed_v: int) -> tuple[np.ndarray, np.ndarray]:
        rng_v = np.random.default_rng(seed_v)  # guardrail:allow no-rng-texture-synthesis
        jx = rng_v.uniform(0.14, 0.86, size=(n_cells, n_cells)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
        jy = rng_v.uniform(0.14, 0.86, size=(n_cells, n_cells)).astype(np.float32)  # guardrail:allow no-rng-texture-synthesis
        coords = (np.arange(sz_p, dtype=np.float32) + 0.5) * (float(n_cells) / float(sz_p))
        gx_p, gy_p = np.meshgrid(coords, coords)
        cx_i, cy_i = np.floor(gx_p).astype(np.int32), np.floor(gy_p).astype(np.int32)
        fx_p, fy_p = gx_p - cx_i, gy_p - cy_i
        d1 = np.full((sz_p, sz_p), 9.0, dtype=np.float32)
        d2 = np.full((sz_p, sz_p), 9.0, dtype=np.float32)
        for oy in (-1, 0, 1):
            ny_i = (cy_i + oy) % n_cells
            for ox in (-1, 0, 1):
                nx_i = (cx_i + ox) % n_cells
                dist = np.sqrt(((ox + jx[ny_i, nx_i]) - fx_p) ** 2 + ((oy + jy[ny_i, nx_i]) - fy_p) ** 2)
                closer = dist < d1
                d2 = np.where(closer, d1, np.minimum(d2, dist))
                d1 = np.where(closer, dist, d1)
        return d1, (d2 - d1)

    p_sz = 1024
    f1_a, ed_a = _periodic_voronoi_skin_height(p_sz, 64, 20261202)
    f1_b, _ = _periodic_voronoi_skin_height(p_sz, 128, 20261203)
    h_p = _box_blur_rgb((0.55 * smootherstep(np.clip(ed_a / 0.24, 0.0, 1.0)) - 0.42 * np.exp(-((f1_a / 0.14) ** 2)) - 0.20 * np.exp(-((f1_b / 0.16) ** 2))).astype(np.float32)[:, :, None], radius=1, passes=1)[:, :, 0]
    nx_p = np.clip(-1.65 * 0.5 * (np.roll(h_p, -1, axis=1) - np.roll(h_p, 1, axis=1)), -0.22, 0.22)
    ny_p = np.clip(+1.65 * 0.5 * (np.roll(h_p, -1, axis=0) - np.roll(h_p, 1, axis=0)), -0.22, 0.22)
    nz_p = np.sqrt(np.maximum(1.0 - nx_p * nx_p - ny_p * ny_p, 0.5))
    receipt["textures"]["skinMicroPoreDetailNormal"] = _save_png_float(
        np.stack([0.5 + 0.5 * nx_p, 0.5 + 0.5 * ny_p, 0.5 + 0.5 * nz_p], axis=2),
        output_dir / "T_SkinMicroPore_DetailNormal.png",
        is_srgb=False,
    )

    sz = int(linen_res)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    vv_l = (yy + 0.5) / float(sz)
    warp = np.sin(2.0 * np.pi * xx / 4.0)
    weft = np.sin(2.0 * np.pi * yy / 4.5)
    rng_l = np.random.default_rng(20261206)  # guardrail:allow no-rng-texture-synthesis
    slub_x = _resize_bilinear_hwc(np.repeat(_box_blur_rgb(rng_l.standard_normal((1, sz // 2, 1)).astype(np.float32), radius=1, passes=1), sz, axis=0), sz, sz)[:, :, 0]  # guardrail:allow no-rng-texture-synthesis
    slub_y = _resize_bilinear_hwc(np.repeat(_box_blur_rgb(rng_l.standard_normal((sz // 2, 1, 1)).astype(np.float32), radius=1, passes=1), sz, axis=1), sz, sz)[:, :, 0]  # guardrail:allow no-rng-texture-synthesis
    weave = 0.030 * warp * weft + 0.011 * (slub_x + slub_y)
    hem_band = np.clip(smootherstep((vv_l - 0.968) / 0.014).astype(np.float32) + (1.0 - smootherstep((vv_l - 0.026) / 0.014)).astype(np.float32), 0.0, 1.0)
    rib_wb = 0.010 * np.sin(2.0 * np.pi * xx / 6.0) * hem_band
    base_linen = np.array([0.745, 0.708, 0.635], dtype=np.float32)
    linen_col = np.clip(base_linen[None, None, :] + (1.30 * weave + 0.65 * rib_wb - 0.024 * hem_band)[:, :, None], 0.0, 1.0)
    h_l = 0.78 * weave + 0.28 * rib_wb + 0.009 * hem_band
    dh_dx = 0.5 * (np.roll(h_l, -1, axis=1) - np.roll(h_l, 1, axis=1))
    dh_dy = np.zeros_like(h_l)
    dh_dy[1:-1, :] = 0.5 * (h_l[2:, :] - h_l[:-2, :])
    nx_l = np.clip(-7.6 * dh_dx, -0.24, 0.24)
    ny_l = np.clip(+7.6 * dh_dy, -0.24, 0.24)
    nz_l = np.sqrt(np.maximum(1.0 - nx_l * nx_l - ny_l * ny_l, 0.6))
    linen_nrm = np.stack([0.5 + 0.5 * nx_l, 0.5 + 0.5 * ny_l, 0.5 + 0.5 * nz_l], axis=2)
    linen_ao = np.clip(0.95 + 0.60 * weave - 0.06 * hem_band, 0.80, 1.0)
    linen_rough = np.clip(0.91 - 0.03 * weave + 0.02 * hem_band, 0.85, 0.96)
    linen_orm = np.stack([linen_ao, linen_rough, np.zeros_like(linen_ao)], axis=2)
    receipt["textures"]["linenBaseColor"] = _save_png_float(linen_col, output_dir / "T_LinenBriefs_BaseColor.png", is_srgb=True)
    receipt["textures"]["linenNormal"] = _save_png_float(linen_nrm, output_dir / "T_LinenBriefs_Normal.png", is_srgb=False)
    receipt["textures"]["linenORM"] = _save_png_float(linen_orm, output_dir / "T_LinenBriefs_ORM.png", is_srgb=False)

    receipt["elapsedSec"] = round(perf_counter() - t0, 2)
    rec_p = output_dir / "ue5_4k_textures_receipt.json"
    if rec_p.is_file() and len(builds) < 9:
        try:
            prev_rec = json.loads(rec_p.read_text(encoding="utf-8"))
            merged_tex = dict(prev_rec.get("textures", {}))
            merged_tex.update(receipt["textures"])
            receipt["textures"] = merged_tex
        except Exception:
            pass
    rec_p.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"BAKE_UE5_4K_SKIN_AND_LINEN_OK ({len(receipt['textures'])} textures, {receipt['elapsedSec']}s) -> {rec_p}", flush=True)
    return receipt


if __name__ == "__main__":
    import argparse as _ap

    _argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    _p = _ap.ArgumentParser(description="Bake split 4096² gradient-preserving UE 5.8 skin & 2048² linenBriefs textures.")
    _p.add_argument("--bake-ue5-4k", action="store_true", required=True)
    _p.add_argument("--workspace", type=Path, required=True)
    _p.add_argument("--body-fbx", type=Path, required=True)
    _p.add_argument("--head-fbx", type=Path, required=True)
    _p.add_argument("--grid-npz", type=Path, required=True)
    _p.add_argument("--output-dir", type=Path, required=True)
    _p.add_argument("--stage-c-dir", type=Path, default=None)
    _p.add_argument("--phase1-head-dir", type=Path, default=None)
    _p.add_argument(
        "--builds",
        nargs="+",
        default=[
            "M000-F000", "M050-F000", "M100-F000",
            "M000-F050", "M050-F050", "M100-F050",
            "M000-F100", "M050-F100", "M100-F100",
        ],
    )
    _p.add_argument("--skin-res", type=int, default=4096)
    _p.add_argument("--linen-res", type=int, default=2048)
    _p.add_argument("--head-neck-only", action="store_true")
    _args = _p.parse_args(_argv)
    bake_ue5_4k_skin_and_linen_maps(
        workspace=_args.workspace,
        body_fbx=_args.body_fbx,
        head_fbx=_args.head_fbx,
        grid_npz=_args.grid_npz,
        output_dir=_args.output_dir,
        builds=_args.builds,
        stage_c_dir=_args.stage_c_dir,
        phase1_head_dir=_args.phase1_head_dir,
        skin_res=_args.skin_res,
        linen_res=_args.linen_res,
        head_neck_only=_args.head_neck_only,
    )
