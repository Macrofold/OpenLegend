#!/usr/bin/env python3
"""Export a fitted wrapped-family member as a complete, rigged, PBR-textured, animated runtime `.glb`.

Uses `scripts/art/people.py` (`fit_parts`, `fit_motion`, `bake_materials`, `build_scene`,
`check_export_motion`) and `scripts/art/art-tool.py` (`export_glb`, `measure(..., 'character', None)`)
with:
1) True MikkTSpace `LOD0 -> LOD1` tangent-space normal-map baking (`preserving high-pass skin pores,
   knuckle creases & navel micro-detail while pulling fine sub-triangle muscular striations on lean
   builds directly from local posed donor surfaces via J^T pullback without +-X mirror-averaging,
   faded smoothly by 3D distance from the welded collar ring and across posed axillary self-contact`),
2) Global head-to-body skin tone matching + per-angle macro-UV collar-seam tangent-normal & albedo welding,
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
        rng_skin = np.random.default_rng(20261117)
        fine_grain = rng_skin.standard_normal((h_c // 2, (w_c - half_wc) // 2, 3)).astype(np.float32)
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
    scene.render.bake.cage_extrusion = 0.020
    scene.render.bake.max_ray_distance = 0.032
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

    # Replace unbaked background pixels (`ao==0` & `nrm_b==0`) cleanly with neutral defaults so mipmaps never bleed dark rings!
    unbaked = (nrm_dx[:, :, 2] < 0.05) & (ao_gray < 0.01)
    ao_gray[unbaked] = 0.95
    nrm_dx[unbaked] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    col_srgb[unbaked] = np.array([0.56, 0.43, 0.36], dtype=np.float32)
    print(
        f"    Cycles ({dev}) baked {donor_glb.parent.name} {res}² NORMAL + AO + ALBEDO "
        f"(ao={ao_gray[~unbaked].mean():.3f}, rgb={[round(float(col_srgb[~unbaked, c].mean()), 3) for c in range(3)]})",
        flush=True,
    )
    return nrm_dx, ao_gray, col_srgb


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
    skin_res: int = 4096,
    linen_res: int = 2048,
) -> dict:
    """Bake split `4096²` Head & Body donor-backed UE 5.8 skin maps + `2048²` woven linenBriefs maps + eyes.

    Reuses `export_covered_glb.py`'s exact warm weathered tan donor atlas (`0.png`/`1.png`), canonical valence-7
    nipple landmarks (`_canonical_body_nipple_uv_centers`), collar-seam tone welding, Cycles Selected-to-Active
    `4096²` DirectX `-Y` normal & sulcus AO bakes from all registered 420k-tri Meshy donors (`receipt.json`),
    and woven double-stitched unbleached oatmeal linen (`undyedLinen`).
    """
    import json
    from time import perf_counter

    from runtime_env import assert_not_forbidden_source, resolve_verified_ue5_support_sources, sha256_file

    t0 = perf_counter()
    workspace = workspace.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    builds = list(builds or ["M000-F000", "M050-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"])
    assert_not_forbidden_source(body_fbx)
    assert_not_forbidden_source(head_fbx)
    assert_not_forbidden_source(grid_npz)
    verified_supports: dict[str, dict[str, str]] = {}
    for _bid in builds:
        _vs = resolve_verified_ue5_support_sources(_bid, workspace)
        verified_supports[_bid] = {
            "cleanDonor3D": _vs["cleanDonor3D"].as_posix(),
            "cleanDonor3DSha256": sha256_file(_vs["cleanDonor3D"]),
            "solvedLod0Body": _vs["solvedLod0Body"].as_posix(),
            "solvedLod0BodySha256": sha256_file(_vs["solvedLod0Body"]),
        }

    sb_root = workspace / "2026-11-12-body-reference-family" / "stage-b-6support-restored"
    sb_fam = sb_root / "family-20261113"
    ptf = workspace / "person-transfer-foundation" / "v1"
    tex_wit = ptf / "export-witness" / "package" / "textures"
    comp = json.loads((sb_fam / "stages" / "stage-b-6support-package-final" / "kit" / "compiled.json").read_text(encoding="utf-8"))

    # Load BFS bijection arrays from `ue5_lod0_grid_package.npz`
    ta_npz = ptf / "transfer-arrays.npz"
    assert_not_forbidden_source(ta_npz, npz_key="lod0Base")
    assert_not_forbidden_source(ta_npz, npz_key="lod0Triangles")
    with np.load(ta_npz) as ta:
        src_base = ta["lod0Base"].astype(np.float64)
        src_tris = ta["lod0Triangles"].astype(np.int32)
    keys_o = np.round(src_base * 1e5).astype(np.int64)
    _, old_rep, _ = np.unique(keys_o, axis=0, return_index=True, return_inverse=True)
    old_rep = old_rep.astype(np.int32)
    with np.load(grid_npz) as gz:
        ue_to_old = gz["ue_to_old"].astype(np.int32)
        ue_inv = gz["ue_inv"].astype(np.int32)
        body_neutral_w = gz["body_neutral_w"].astype(np.float64)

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
            "transferArraysNpzSha256": sha256_file(ta_npz),
            "supports": verified_supports,
        },
        "textures": {},
    }

    # ------------------------------------------------------------------
    # 1. Split 4096² Warm Weathered Tan BaseColor (`0.png`) + Tone Match + Valence-7 Nipples + Collar Weld
    # ------------------------------------------------------------------
    atlas_col = _load_png_float(tex_wit / "0.png", is_srgb=True)
    h0, w0 = atlas_col.shape[:2]
    half0 = w0 // 2
    head_c0 = atlas_col[:, :half0, :].copy()
    body_c0 = atlas_col[:, half0:, :].copy()

    # Exact collar-seam median RGB gain matching Body tone to Head's warm neck tone (from export_covered_glb.py!)
    seam_body = np.asarray(comp["seams"][0]["bodyVertices"], dtype=np.int64)
    seam_head = np.asarray(comp["seams"][0]["headVertices"], dtype=np.int64)
    bs_src = np.asarray(comp["meshes"]["bodySkin"]["sourceVertexIndices"], dtype=np.int64)
    hs_src = np.asarray(comp["meshes"]["headSkin"]["sourceVertexIndices"], dtype=np.int64)
    buv = np.asarray(comp["meshes"]["bodySkin"]["uvs"], dtype=np.float64).reshape(-1, 2)
    huv = np.asarray(comp["meshes"]["headSkin"]["uvs"], dtype=np.float64).reshape(-1, 2)

    b_col_s = []
    h_col_s = []
    for svb, svh in zip(seam_body, seam_head):
        rb = int(np.flatnonzero(bs_src == int(svb))[0])
        rh = int(np.flatnonzero(hs_src == int(svh))[0])
        ub = int(np.clip((buv[rb, 0] - 0.5) * 2.0 * half0, 0, half0 - 1))
        vb = int(np.clip(buv[rb, 1] * h0 - 8, 0, h0 - 1))
        uh = int(np.clip(huv[rh, 0] * 2.0 * half0, 0, half0 - 1))
        vh = int(np.clip(huv[rh, 1] * h0 + 8, 0, h0 - 1))
        b_col_s.append(body_c0[vb, ub])
        h_col_s.append(head_c0[vh, uh])
    rgb_gain = np.clip(np.median(h_col_s, axis=0) / np.maximum(np.median(b_col_s, axis=0), 1e-4), 0.78, 1.26).astype(np.float32)
    body_c0 = np.clip(body_c0 * rgb_gain[None, None, :], 0.0, 1.0)

    # Pre-rasterize rest-space 3D coordinates `(px_512, py_512, pz_512)` on Body UV so 360° collar tone welding
    # AND donor exclusions operate in true 3D world space across front clavicles, shoulders, AND back trapezius!
    xyz_512, bcov_512 = _rasterize_rest_xyz_uv(body_fbx, body_neutral_w[ue_inv], res=512)
    px_512 = xyz_512[:, :, 0]
    py_512 = xyz_512[:, :, 1]
    pz_512 = xyz_512[:, :, 2]

    def _inpaint_full_512_to_4k(
        img_4k: np.ndarray,
        valid_512: np.ndarray,
        *,
        pores_4k: np.ndarray | None = None,
        smooth_filled_radius: int = 4,
    ) -> np.ndarray:
        """Fast 100%-coverage multiscale inpaint: dilates strictly from `valid_512` at 512² until EVERY pixel is filled
        (up to 256 passes ~ 0.1s -> reaches 2048 px at 4K, filling 100% of 350 px donor cream briefs & all UV gutters
        with ZERO surviving cream cloth or `#000000` black pixels!), softens filled interiors, and composites seamlessly."""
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
                    # Edge-clamped shifts (NEVER wrap `v=0` bottom edge into `v=1` top edge!)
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
            fill_4k = np.clip(fill_4k + 0.75 * pores_4k, 0.0, 1.0)
        # Keep original crisp 4K pixels ONLY strictly inside `valid_512` (eroded 1 px soft feather -> zero halo!)
        v_in_512 = valid_512.astype(bool)
        v_feather_512 = _box_blur_rgb(v_in_512.astype(np.float32)[:, :, None], radius=2, passes=2)[:, :, 0]
        v_feather_512 = np.where(v_in_512, v_feather_512, 0.0).astype(np.float32)
        v_feather_4k = _resize_bilinear_hwc(v_feather_512[:, :, None], img_4k.shape[0], img_4k.shape[1])[:, :, 0]
        return np.clip(img_4k * v_feather_4k[:, :, None] + fill_4k * (1.0 - v_feather_4k[:, :, None]), 0.0, 1.0)

    def _dilate_uv_gutter(img_4k: np.ndarray, cov_512: np.ndarray, iters: int = 24) -> np.ndarray:
        """Pad valid UV-island pixels outward into UV gutters (100% coverage via multiscale fill when `iters >= 24`)."""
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

    head_col_4k = _resize_bilinear_hwc(head_c0, skin_res, skin_res)
    body_col_4k = _resize_bilinear_hwc(body_c0, skin_res, skin_res)

    # Neutralize excess warm-orange saturation IDENTICALLY on Head & Body (matching c14-c22 natural cool-neutral tan!)
    def _neutralize_tan_hue(rgb_arr: np.ndarray, sat_keep: float = 0.74) -> np.ndarray:
        lum = (0.299 * rgb_arr[:, :, 0] + 0.587 * rgb_arr[:, :, 1] + 0.114 * rgb_arr[:, :, 2])[:, :, None]
        desat = lum + sat_keep * (rgb_arr - lum)
        return np.clip(desat * np.array([0.962, 1.000, 1.022], dtype=np.float32)[None, None, :], 0.0, 1.0)

    head_col_4k = _neutralize_tan_hue(head_col_4k, sat_keep=0.88)
    body_col_4k = _neutralize_tan_hue(body_col_4k, sat_keep=0.88)

    # Rasterize rest-space 3D coordinates on Head slot-0 (`hxyz_512`) so orbital softening, lip softening, and
    # thin-ear/nostril SSS thickness masks are 100% 3D-exact regardless of UV layout or V orientation!
    import math as _math
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(head_fbx))
    h_obj_r = max((o for o in bpy.context.scene.objects if o.type == "MESH"), key=lambda o: len(o.data.vertices))
    h_me_r = h_obj_r.data
    h_me_r.calc_loop_triangles()
    h_mw_r = h_obj_r.matrix_world
    h_pts_r = np.array([(h_mw_r @ v.co)[:] for v in h_me_r.vertices], dtype=np.float64)
    h_uv_l = h_me_r.uv_layers.active.data
    h_res = 512
    hxyz_512 = np.zeros((h_res, h_res, 3), dtype=np.float32)
    hcov_512 = np.zeros((h_res, h_res), dtype=bool)
    for lt in h_me_r.loop_triangles:
        if lt.material_index != 0:
            continue
        vi0, vi1, vi2 = lt.vertices
        u0, v0 = h_uv_l[lt.loops[0]].uv
        u1, v1 = h_uv_l[lt.loops[1]].uv
        u2, v2 = h_uv_l[lt.loops[2]].uv
        x0_p, y0_p = u0 * h_res, v0 * h_res
        x1_p, y1_p = u1 * h_res, v1 * h_res
        x2_p, y2_p = u2 * h_res, v2 * h_res
        ix0 = max(0, int(_math.floor(min(x0_p, x1_p, x2_p))))
        ix1 = min(h_res - 1, int(_math.ceil(max(x0_p, x1_p, x2_p))))
        iy0 = max(0, int(_math.floor(min(y0_p, y1_p, y2_p))))
        iy1 = min(h_res - 1, int(_math.ceil(max(y0_p, y1_p, y2_p))))
        den = (y1_p - y2_p) * (x0_p - x2_p) + (x2_p - x1_p) * (y0_p - y2_p)
        if abs(den) < 1e-8:
            continue
        p0_h, p1_h, p2_h = h_pts_r[vi0], h_pts_r[vi1], h_pts_r[vi2]
        for py_i in range(iy0, iy1 + 1):
            yc = py_i + 0.5
            for px_i in range(ix0, ix1 + 1):
                xc = px_i + 0.5
                w0 = ((y1_p - y2_p) * (xc - x2_p) + (x2_p - x1_p) * (yc - y2_p)) / den
                w1 = ((y2_p - y0_p) * (xc - x2_p) + (x0_p - x2_p) * (yc - y2_p)) / den
                w2 = 1.0 - w0 - w1
                if w0 >= -1e-3 and w1 >= -1e-3 and w2 >= -1e-3:
                    hxyz_512[py_i, px_i] = (w0 * p0_h + w1 * p1_h + w2 * p2_h).astype(np.float32)
                    hcov_512[py_i, px_i] = True
    # Dilate BOTH Body & Head 3D coordinate maps 16 px into UV gutters so bilinear upsampling of 3D geodesic
    # collar masks NEVER drops toward 0 along the zig-zag shoulder/trapezius UV seam!
    xyz_512 = _dilate_uv_gutter(xyz_512, bcov_512, iters=16)
    px_512, py_512, pz_512 = xyz_512[:, :, 0], xyz_512[:, :, 1], xyz_512[:, :, 2]
    hxyz_512 = _dilate_uv_gutter(hxyz_512, hcov_512, iters=16)
    hx_512, hy_512, hz_512 = hxyz_512[:, :, 0], hxyz_512[:, :, 1], hxyz_512[:, :, 2]
    hz_max = float(h_pts_r[:, 2].max())
    # Measure exact eyeball center & scale factor directly from `head_fbx` Slot 3 so facial texture masks track ANY head scale!
    eye_s3_vs = sorted({int(v) for lt in h_me_r.loop_triangles if lt.material_index == 3 for v in lt.vertices})
    eye_c_r = h_pts_r[eye_s3_vs].mean(axis=0) if eye_s3_vs else np.array([0.032, -0.075, hz_max - 0.112])
    eye_cz_r = float(eye_c_r[2])
    h_sc_r = float(np.clip((hz_max - eye_cz_r) / 0.1116, 0.92, 1.35))
    # Scale-normalized Head 3D coordinates `(hx_n, hy_n, hdz_n)` relative to `hz_max` so every anatomical mask aligns 1:1!
    hx_n = hx_512 / h_sc_r
    hy_n = hy_512 / h_sc_r
    hdz_n = (hz_max - hz_512) / h_sc_r

    # 3D-exact Head masks (softened with small box blur, upsampled cleanly to 4K!)
    uu_4k = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
    vv_4k = (np.arange(skin_res, dtype=np.float32) + 0.5) / float(skin_res)
    orb_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_n) - 0.013) / 0.008)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.055) / 0.009))
        * (1.0 - smootherstep((hdz_n - 0.138) / 0.008))
        * smootherstep((hdz_n - 0.098) / 0.007)
        * smootherstep((-hy_n - 0.068) / 0.014)
    ).astype(np.float32)
    orb_512 = _box_blur_rgb(orb_512[:, :, None], radius=6, passes=2)[:, :, 0]
    orb_4k = _resize_bilinear_hwc(orb_512[:, :, None], skin_res, skin_res)[:, :, 0]
    # Exact 3D-measured adult male upper + lower lip vermilion (`hdz_n in [0.171, 0.194]` with subtle Cupid's bow dip
    # at `|hx_n| < 0.009` and smooth taper toward oral corners `|hx_n| ~ 0.029`, matching measured Head LOD0 geometry!)
    cupid_top = 0.1705 + 0.0022 * np.exp(-0.5 * (hx_n / 0.0055) ** 2) + 0.0085 * smootherstep((np.abs(hx_n) - 0.012) / 0.018)
    lip_bot = 0.1940 - 0.0095 * smootherstep((np.abs(hx_n) - 0.012) / 0.018)
    lip_512 = (
        hcov_512.astype(np.float32)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.027) / 0.008))
        * smootherstep((hdz_n - cupid_top) / 0.0032)
        * (1.0 - smootherstep((hdz_n - lip_bot) / 0.0036))
        * smootherstep((-hy_n - 0.082) / 0.014)
    ).astype(np.float32)
    lip_512 = _box_blur_rgb(lip_512[:, :, None], radius=2, passes=1)[:, :, 0]
    lip_4k = _resize_bilinear_hwc(lip_512[:, :, None], skin_res, skin_res)[:, :, 0]
    lip_part_512 = (
        hcov_512.astype(np.float32)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.025) / 0.007))
        * np.exp(-0.5 * ((hdz_n - 0.1815) / 0.0020) ** 2)
        * smootherstep((-hy_n - 0.082) / 0.014)
    ).astype(np.float32)
    lip_part_4k = _resize_bilinear_hwc(_box_blur_rgb(lip_part_512[:, :, None], radius=1, passes=1), skin_res, skin_res)[:, :, 0]
    # Philtrum & upper-chin pink-vermilion cleanup mask strictly ABOVE upper-lip vermilion (`< 0.170`) and strictly
    # BELOW lower-lip vermilion (`> 0.195`) so it NEVER erases the upper lip vermilion!
    phil_clean_512 = (
        hcov_512.astype(np.float32)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.036) / 0.010))
        * (
            smootherstep((hdz_n - 0.156) / 0.004) * (1.0 - smootherstep((hdz_n - (cupid_top - 0.002)) / 0.003))
            + smootherstep((hdz_n - (lip_bot + 0.002)) / 0.003) * (1.0 - smootherstep((hdz_n - 0.212) / 0.005))
        )
        * smootherstep((-hy_n - 0.080) / 0.014)
    ).astype(np.float32)
    phil_clean_4k = _resize_bilinear_hwc(_box_blur_rgb(phil_clean_512[:, :, None], radius=2, passes=1), skin_res, skin_res)[:, :, 0]
    # Under-eye smoky lower-lid ring lift mask (`hdz_n in [0.118, 0.138]` directly beneath lower lashes!)
    undereye_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_n) - 0.012) / 0.007)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.052) / 0.009))
        * smootherstep((hdz_n - 0.116) / 0.005)
        * (1.0 - smootherstep((hdz_n - 0.138) / 0.007))
        * smootherstep((-hy_n - 0.068) / 0.014)
    ).astype(np.float32)
    undereye_4k = _resize_bilinear_hwc(_box_blur_rgb(undereye_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    lid_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_n) - 0.017) / 0.005)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.050) / 0.005))
        * (1.0 - smootherstep((hdz_n - 0.120) / 0.003))
        * smootherstep((hdz_n - 0.111) / 0.003)
        * smootherstep((-hy_n - 0.072) / 0.010)
    ).astype(np.float32)
    lid_512 = _box_blur_rgb(lid_512[:, :, None], radius=1, passes=1)[:, :, 0]
    lid_4k = _resize_bilinear_hwc(lid_512[:, :, None], skin_res, skin_res)[:, :, 0]

    # Helper to cleanly inpaint stale low nipples & stale M050 painted navel out of `0.png` body texture!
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

    # Keep `0.png`'s true registered anatomical nipple landmarks (`v=0.7306`) intact across all builds (including
    # heavy M100-F100 pectoral hang); cleanly inpaint old neutral navel mark so M100-F100 has zero ghost dot above its real navel!
    _inpaint_disk_ring(body_col_4k, 0.5005, 0.6450, r_in_1k=20.0, r_ring_1k=32.0)

    # 3) Clean low-frequency torso unification + subtle epidermal grain (eliminates cloudy mottling & sharp upper-chest band!)
    rng_g = np.random.default_rng(20261130)
    for target_arr in (head_col_4k, body_col_4k):
        fg = _box_blur_rgb(rng_g.standard_normal((skin_res // 4, skin_res // 4, 1)).astype(np.float32), radius=1, passes=1)
        fg_up = _resize_bilinear_hwc(fg, skin_res, skin_res)
        target_arr[:] = np.clip(target_arr + fg_up * np.array([0.0085, 0.0068, 0.0058], dtype=np.float32)[None, None, :], 0.0, 1.0)

    mottle_lo = _resize_bilinear_hwc(
        _box_blur_rgb(rng_g.standard_normal((256, 256, 3)).astype(np.float32), radius=3, passes=2), skin_res, skin_res
    )
    body_col_4k = np.clip(body_col_4k + mottle_lo * np.array([0.0035, 0.0028, 0.0024], dtype=np.float32)[None, None, :], 0.0, 1.0)

    # Compute exact 3D geodesic distance from BOTH Body UV pixels AND Head UV pixels to the ACTUAL ordered
    # 92-edge mid-neck collar loop (~1.70 m) for a 100% symmetric 3.5 cm low-frequency collar weld!
    with np.load(grid_npz) as gz_c:
        ue_wtris_c = gz_c["ue_wtris"].astype(np.int32)
    he_c: dict[tuple[int, int], int] = {}
    for a_c, b_c, c_c in ue_wtris_c:
        he_c[(int(a_c), int(b_c))] = 1
        he_c[(int(b_c), int(c_c))] = 1
        he_c[(int(c_c), int(a_c))] = 1
    col_v_ids = sorted({u for (u, v) in he_c if (v, u) not in he_c})
    col_pts_3d = body_neutral_w[col_v_ids].astype(np.float32)  # (92, 3)
    d_col_512 = np.linalg.norm(xyz_512[:, :, None, :] - col_pts_3d[None, None, :, :], axis=3).min(axis=2).astype(np.float32)
    # 100% symmetric 1.4 cm flat plateau + 3.6 cm feather on BOTH Body & Head (gutter-dilated, NEVER zeroed at ~hcov_512!)
    collar_ring_512 = (1.0 - smootherstep((d_col_512 - 0.014) / 0.036)).astype(np.float32)
    collar_3d_w = _resize_bilinear_hwc(collar_ring_512[:, :, None], skin_res, skin_res)[:, :, 0]
    d_hcol_512 = np.linalg.norm(hxyz_512[:, :, None, :] - col_pts_3d[None, None, :, :], axis=3).min(axis=2).astype(np.float32)
    hcollar_ring_512 = (1.0 - smootherstep((d_hcol_512 - 0.014) / 0.036)).astype(np.float32)
    hcollar_3d_w = _resize_bilinear_hwc(hcollar_ring_512[:, :, None], skin_res, skin_res)[:, :, 0]
    hcollar_nrm_512 = (1.0 - smootherstep((d_hcol_512 - 0.010) / 0.018)).astype(np.float32)
    hcollar_nrm_w = _resize_bilinear_hwc(hcollar_nrm_512[:, :, None], skin_res, skin_res)[:, :, 0]

    pz_4k = _resize_bilinear_hwc(pz_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    px_4k = _resize_bilinear_hwc(px_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    py_4k = _resize_bilinear_hwc(py_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]

    # Pad UV gutters cleanly BEFORE any box blur so dark gutter borders NEVER bleed bright/dark halos onto skin!
    head_col_4k = _dilate_uv_gutter(head_col_4k, hcov_512, iters=24)
    body_col_4k = _dilate_uv_gutter(body_col_4k, bcov_512, iters=24)

    # 4) Natural Multi-Tone Physiological Skin Albedo + Smooth Torso Continuity + Symmetric Collar Weld!
    b_chest_m = (pz_4k > 1.38) & (pz_4k < 1.62) & (np.abs(px_4k) < 0.22)
    b_chest_med = np.median(body_col_4k[b_chest_m], axis=0).astype(np.float32) if np.any(b_chest_m) else np.array([0.565, 0.415, 0.340], dtype=np.float32)
    b_chest_sum = float(np.sum(b_chest_med))
    c_ref = b_chest_med / max(b_chest_sum, 1e-4)

    # Gently pull low-frequency upper-chest/neck blotchiness in `0.png` toward `b_chest_med` (excluding hands & feet)
    # so there is ZERO straight horizontal band across the upper chest while preserving 100% of pores & fine tone!
    hf_mask_4k = (
        smootherstep((np.abs(px_4k) - 0.40) / 0.05) * (1.0 - smootherstep((pz_4k - 1.36) / 0.05))
        + (1.0 - smootherstep((pz_4k - 0.12) / 0.04))
    )
    torso_limb_w = np.clip(1.0 - hf_mask_4k, 0.0, 1.0).astype(np.float32)
    body_lo_wide = _box_blur_rgb(body_col_4k, radius=32, passes=2)
    body_col_4k = np.clip(body_col_4k + (b_chest_med[None, None, :] - body_lo_wide) * (0.42 * torso_limb_w[:, :, None]), 0.0, 1.0)

    # Subtle physiological joint warmth (knees/elbows/deltoids — NO sharp horizontal chest Z-band!)
    vasc_joints = (
        0.55 * np.exp(-(((pz_4k - 0.56) / 0.10) ** 2))  # knees
        + 0.55 * np.exp(-(((np.abs(px_4k) - 0.34) / 0.09) ** 2 + ((pz_4k - 1.24) / 0.11) ** 2))  # elbows
        + 0.40 * np.exp(-(((np.abs(px_4k) - 0.22) / 0.10) ** 2 + ((pz_4k - 1.52) / 0.12) ** 2))  # deltoids
    ).astype(np.float32)
    vasc_b = np.clip(vasc_joints * (1.0 - collar_3d_w), 0.0, 0.65)
    body_col_4k = np.clip(
        body_col_4k * (1.0 + vasc_b[:, :, None] * np.array([+0.020, -0.012, -0.016], dtype=np.float32)[None, None, :]),
        0.0,
        1.0,
    )

    # Cleanly inpaint ALL static witness `0.png` areolae (`v=0.7834` AND `v=0.7306`) out of `body_col_base_4k` so
    # fallback areas NEVER stamp a second ghost circular nipple next to any build's real donor nipple!
    for u_old_n in (0.5000 - 0.0715, 0.5000 + 0.0715):
        _inpaint_disk_ring(body_col_4k, u_old_n, 0.7834, r_in_1k=18.0, r_ring_1k=28.0)
        _inpaint_disk_ring(body_col_4k, u_old_n, 0.7306, r_in_1k=20.0, r_ring_1k=32.0)
    gx_n, gy_n = np.meshgrid(uu_4k, vv_4k)

    # Equalize Head overall luminance/RGB to Body upper-chest median without destroying facial color zones
    h_face_band = head_col_4k[int(0.42 * skin_res) : int(0.72 * skin_res), int(0.28 * skin_res) : int(0.72 * skin_res)]
    h_face_med = np.median(h_face_band, axis=(0, 1)).astype(np.float32)
    h_global_gain = np.clip(b_chest_med / np.maximum(h_face_med, 1e-4), 0.88, 1.12).astype(np.float32)
    head_col_4k = np.clip(head_col_4k * h_global_gain[None, None, :], 0.0, 1.0)

    # Frequency-separate Head albedo: retain 100% pores while clearing heavy dark-brown cheek freckles/lentigines
    # from witness `0.png` so Face, Neck, and Torso share one clean, cohesive living skin texture!
    h_lo = _box_blur_rgb(head_col_4k, radius=16, passes=2)
    h_hi_base = _box_blur_rgb(head_col_4k, radius=2, passes=1)
    h_pores = head_col_4k - h_hi_base
    h_mid_mottle = h_hi_base - h_lo
    protect_feat = np.clip(np.maximum(lip_4k, lid_4k), 0.0, 1.0)[:, :, None]
    w_neck_m = (1.0 - smootherstep((vv_4k - 0.14) / 0.24)).astype(np.float32)[:, None, None]
    mid_keep = (1.0 - protect_feat) * (0.36 - 0.18 * w_neck_m) + protect_feat * 1.0
    head_col_4k = np.clip(h_lo + mid_keep * h_mid_mottle + 0.85 * h_pores, 0.0, 1.0)

    # Despeckle residual dark brown cheek/jaw lentigines (`dip > 0.010` below local skin outside lips/lid/nostrils)
    h_loc_med = _box_blur_rgb(head_col_4k, radius=9, passes=2)
    lum_loc = 0.299 * h_loc_med[:, :, 0] + 0.587 * h_loc_med[:, :, 1] + 0.114 * h_loc_med[:, :, 2]
    lum_cur = 0.299 * head_col_4k[:, :, 0] + 0.587 * head_col_4k[:, :, 1] + 0.114 * head_col_4k[:, :, 2]
    dark_dip = np.clip((lum_loc - lum_cur - 0.010) / 0.045, 0.0, 1.0)
    # Protect nostril undersides (`|x| < 0.022, z near nose base`), lips, and lash line from despeckling
    nost_512 = (
        hcov_512.astype(np.float32)
        * (1.0 - smootherstep((np.abs(hx_512) - 0.022) / 0.008))
        * smootherstep((hz_512 - (hz_max - 0.172)) / 0.006)
        * (1.0 - smootherstep((hz_512 - (hz_max - 0.148)) / 0.006))
        * smootherstep((-hy_512 - 0.105) / 0.012)
    ).astype(np.float32)
    nost_4k = _resize_bilinear_hwc(_box_blur_rgb(nost_512[:, :, None], radius=2, passes=1), skin_res, skin_res)[:, :, 0]
    freckle_w = np.clip(dark_dip * (1.0 - protect_feat[:, :, 0]) * (1.0 - nost_4k) * 0.92, 0.0, 0.92)
    head_col_4k = np.clip(
        head_col_4k * (1.0 - freckle_w[:, :, None]) + (h_loc_med + 0.42 * h_pores) * freckle_w[:, :, None],
        0.0,
        1.0,
    )

    # Keep natural upper-orbital socket depth (`orb_lift <= 0.16`) while cleanly lifting the smoky dark lower-lid
    # under-eye ring (`undereye_4k`) so full-body renders NEVER read as raccoon/panda rings around the eyes!
    dark_orb = np.clip((np.mean(b_chest_med) - np.mean(head_col_4k, axis=2)) / 0.18, 0.0, 1.0)
    orb_lift = np.clip(orb_4k * (1.0 - 0.85 * lid_4k) * (0.08 + 0.08 * dark_orb), 0.0, 0.16)
    under_lift = np.clip(undereye_4k * (0.28 + 0.36 * dark_orb), 0.0, 0.58)
    eye_skin_lift = np.maximum(orb_lift, under_lift)
    head_col_4k = np.clip(head_col_4k * (1.0 - eye_skin_lift[:, :, None]) + b_chest_med[None, None, :] * eye_skin_lift[:, :, None], 0.0, 1.0)
    head_col_4k = np.clip(head_col_4k * (1.0 - 0.10 * lid_4k[:, :, None]), 0.0, 1.0)
    # Subtle natural adult brow-arch shading strictly over the scale-normalized 3D supraorbital brow ridge
    brow_dz_mid = 0.095 - 0.0040 * smootherstep((np.abs(hx_n) - 0.018) / 0.022) + 0.0050 * smootherstep((np.abs(hx_n) - 0.042) / 0.018)
    brow_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_n) - 0.010) / 0.009)
        * (1.0 - smootherstep((np.abs(hx_n) - 0.048) / 0.013))
        * np.exp(-0.5 * ((hdz_n - brow_dz_mid) / 0.0055) ** 2)
        * smootherstep((-hy_n - 0.068) / 0.014)
    ).astype(np.float32)
    brow_4k = _resize_bilinear_hwc(_box_blur_rgb(brow_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    brow_col = b_chest_med * np.array([0.46, 0.40, 0.36], dtype=np.float32)
    w_brow_c = np.clip(0.24 * brow_4k, 0.0, 0.26)[:, :, None]
    head_col_4k = np.clip(head_col_4k * (1.0 - w_brow_c) + brow_col[None, None, :] * w_brow_c, 0.0, 1.0)

    # Chromaticity balance on face (`0.42`) preserving natural cheek/ear/nose warmth while matching Body hue cleanly,
    # ramping up to `0.95` across the lower neck so Head welds invisibly to Body!
    w_hcol = (1.0 - smootherstep((vv_4k - 0.008) / 0.185)).astype(np.float32)[:, None, None]
    h_sum = np.maximum(np.sum(head_col_4k, axis=2, keepdims=True), 1e-4)
    h_chr = head_col_4k / h_sum
    w_chr_pull = np.clip((0.42 + 0.53 * w_hcol[:, :, 0]) * (1.0 - 0.85 * lip_4k), 0.0, 0.95)
    h_chr_clean = (1.0 - w_chr_pull[:, :, None]) * h_chr + w_chr_pull[:, :, None] * c_ref[None, None, :]
    head_col_4k = np.clip(h_chr_clean * h_sum, 0.0, 1.0)

    # Subtle physiological rosy warmth on cheeks, nose bridge/tip & ears (fading cleanly out before collar band)
    cheek_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_512) - 0.024) / 0.014)
        * (1.0 - smootherstep((np.abs(hx_512) - 0.068) / 0.015))
        * smootherstep((hz_512 - (hz_max - 0.178)) / 0.014)
        * (1.0 - smootherstep((hz_512 - (hz_max - 0.130)) / 0.014))
        * smootherstep((-hy_512 - 0.055) / 0.020)
    ).astype(np.float32)
    cheek_4k = _resize_bilinear_hwc(_box_blur_rgb(cheek_512[:, :, None], radius=9, passes=2), skin_res, skin_res)[:, :, 0]
    ear_warm_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_512) - 0.068) / 0.012)
        * smootherstep((hz_512 - (hz_max - 0.200)) / 0.012)
        * (1.0 - smootherstep((hz_512 - (hz_max - 0.072)) / 0.012))
    ).astype(np.float32)
    ear_warm_4k = _resize_bilinear_hwc(_box_blur_rgb(ear_warm_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    h_vasc = np.clip((0.55 * cheek_4k + 0.50 * ear_warm_4k) * (1.0 - w_hcol[:, :, 0]), 0.0, 1.0)
    head_col_4k = np.clip(
        head_col_4k * (1.0 + h_vasc[:, :, None] * np.array([+0.024, -0.014, -0.018], dtype=np.float32)[None, None, :]),
        0.0,
        1.0,
    )

    # Final post-balance luminance lock of Head directly to Body upper-chest median
    h_post_med = np.median(head_col_4k[int(0.14 * skin_res) : int(0.66 * skin_res), int(0.28 * skin_res) : int(0.72 * skin_res)], axis=(0, 1)).astype(np.float32)
    head_col_4k = np.clip(head_col_4k * np.clip(b_chest_med / np.maximum(h_post_med, 1e-4), 0.90, 1.10)[None, None, :], 0.0, 1.0)

    # Erase stale witness `0.png` wide pink-vermilion pigment bleeding onto the philtrum skin above the upper lip &
    # upper chin below the lower lip (`phil_clean_4k`), snapping crisp natural lip tone strictly to our narrow 3D lips!
    h_phil_skin = _box_blur_rgb(head_col_4k, radius=24, passes=2)
    h_phil_pores = head_col_4k - _box_blur_rgb(head_col_4k, radius=3, passes=1)
    # Match philtrum/chin border chromaticity & luminance cleanly to cheek/face skin (`b_chest_med`) + fine pores
    phil_tgt = np.clip(0.55 * b_chest_med[None, None, :] + 0.45 * h_phil_skin + 0.85 * h_phil_pores, 0.0, 1.0)
    w_phil_c = np.clip(0.88 * phil_clean_4k * (1.0 - lip_4k), 0.0, 0.88)[:, :, None]
    head_col_4k = np.clip(head_col_4k * (1.0 - w_phil_c) + phil_tgt * w_phil_c, 0.0, 1.0)

    # Balanced natural adult male vermilion lip tone across BOTH upper & lower lip (`lip_4k`) + subtle parting shade!
    nat_lip = b_chest_med * np.array([0.90, 0.73, 0.70], dtype=np.float32)
    lip_blend = np.clip(lip_4k * 0.48, 0.0, 0.54)
    head_col_4k = np.clip(head_col_4k * (1.0 - lip_blend[:, :, None]) + nat_lip[None, None, :] * lip_blend[:, :, None], 0.0, 1.0)
    head_col_4k = np.clip(head_col_4k * (1.0 - 0.16 * lip_part_4k[:, :, None]), 0.0, 1.0)

    # 100% SYMMETRIC 3.6 cm 3D geodesic direct collar weld across BOTH Head lower neck (`hcollar_3d_w`) and
    # Body upper neck (`collar_3d_w`): blends directly toward `collar_avg + 0.45 * highFreqPores` (NEVER subtracting
    # a wide box blur across UV gutters, which created the bright +0.10 sawtooth collar halo!). Re-dilates gutters
    # afterward so UE5 bilinear mipmaps sample strictly valid skin pixels across the entire 92-vertex collar seam!
    h_seam_m = hcollar_3d_w > 0.65
    b_seam_m = collar_3d_w > 0.65
    h_seam_med = np.median(head_col_4k[h_seam_m], axis=0).astype(np.float32) if np.any(h_seam_m) else b_chest_med
    b_seam_med = np.median(body_col_4k[b_seam_m], axis=0).astype(np.float32) if np.any(b_seam_m) else b_chest_med
    collar_avg = (0.50 * h_seam_med + 0.50 * b_seam_med).astype(np.float32)
    w_hcol_narrow = hcollar_3d_w[:, :, None]
    w_bcol_narrow = collar_3d_w[:, :, None]
    h_pores_col = head_col_4k - _box_blur_rgb(head_col_4k, radius=3, passes=1)
    b_pores_col = body_col_4k - _box_blur_rgb(body_col_4k, radius=3, passes=1)
    head_col_4k = np.clip(
        head_col_4k * (1.0 - w_hcol_narrow) + (collar_avg[None, None, :] + 0.45 * h_pores_col) * w_hcol_narrow,
        0.0,
        1.0,
    )
    body_col_4k = np.clip(
        body_col_4k * (1.0 - w_bcol_narrow) + (collar_avg[None, None, :] + 0.45 * b_pores_col) * w_bcol_narrow,
        0.0,
        1.0,
    )
    head_col_4k = _dilate_uv_gutter(head_col_4k, hcov_512, iters=24)
    body_col_4k = _dilate_uv_gutter(body_col_4k, bcov_512, iters=24)

    receipt["textures"]["headBaseColor"] = _save_png_float(head_col_4k, output_dir / "T_HumanMale_Head_BaseColor.png", is_srgb=True)
    receipt["textures"]["bodyBaseColor"] = _save_png_float(body_col_4k, output_dir / "T_HumanMale_Body_BaseColor.png", is_srgb=True)

    # ------------------------------------------------------------------
    # 2. High-Pass Pore / Knuckle / Facial Micro-Detail from `1.png` (OpenGL +Y -> DirectX -Y)
    # ------------------------------------------------------------------
    atlas_nrm_gl = _load_png_float(tex_wit / "1.png", is_srgb=False)
    head_n0_gl = atlas_nrm_gl[:, :half0, :].copy()
    body_n0_gl = atlas_nrm_gl[:, half0:, :].copy()

    def _gl_to_dx(n_gl: np.ndarray) -> np.ndarray:
        out = n_gl.copy()
        out[:, :, 1] = 1.0 - out[:, :, 1]
        return out

    # Head Normal 4K (3D geodesic 1.6 cm collar fade matching Body's `collar_ex_4k` — ZERO sawtooth normal step!)
    head_n_dx = _resize_bilinear_hwc(_gl_to_dx(head_n0_gl), skin_res, skin_res)
    neutral_n = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    w_hnfade = hcollar_nrm_w[:, :, None]
    head_n_dx = (1.0 - w_hnfade) * head_n_dx + w_hnfade * neutral_n[None, None, :]
    head_n_dx = _dilate_uv_gutter(head_n_dx, hcov_512, iters=16)
    hn_v = head_n_dx * 2.0 - 1.0
    hn_v /= np.maximum(np.linalg.norm(hn_v, axis=2, keepdims=True), 1e-6)
    head_n_dx = np.clip(0.5 * hn_v + 0.5, 0.0, 1.0).astype(np.float32)
    receipt["textures"]["headNormal"] = _save_png_float(head_n_dx, output_dir / "T_HumanMale_Head_Normal.png", is_srgb=False)

    # Head SkinMasks 4K (`R=Roughness 0.54..0.64` dry-satin parity across UE5 & Cycles, `G=Cavity [0.70, 1.0]`, `B=SSS 0.44 face / 0.56 ear`)
    head_ao_2k = _cycles_bake_self_ao(head_fbx, slot_keep=0, res=2048, shift_u_minus1=False)
    head_ao_4k = _resize_bilinear_hwc(head_ao_2k[:, :, None], skin_res, skin_res)[:, :, 0]
    head_ao_norm = np.clip((head_ao_4k - 0.25) / 0.72, 0.0, 1.0)
    head_cav = np.clip(0.70 + 0.30 * np.power(head_ao_norm, 1.05), 0.70, 1.0).astype(np.float32)
    gx_h, gy_h = np.meshgrid(uu_4k, vv_4k)
    tzone = np.exp(-(((gx_h - 0.50) / 0.16) ** 2 + ((gy_h - 0.48) / 0.18) ** 2)).astype(np.float32)
    head_rough = np.clip(0.60 - 0.05 * tzone + 0.06 * (1.0 - head_cav), 0.54, 0.66)
    ear_512 = (
        hcov_512.astype(np.float32)
        * smootherstep((np.abs(hx_512) - 0.068) / 0.012)
        * smootherstep((hz_512 - (hz_max - 0.200)) / 0.012)
        * (1.0 - smootherstep((hz_512 - (hz_max - 0.072)) / 0.012))
        * smootherstep((hy_512 + 0.030) / 0.015)
        * (1.0 - smootherstep((hy_512 - 0.068) / 0.015))
    ).astype(np.float32)
    ear_512 = _box_blur_rgb(ear_512[:, :, None], radius=5, passes=2)[:, :, 0]
    ear_4k = np.clip(_resize_bilinear_hwc(ear_512[:, :, None], skin_res, skin_res)[:, :, 0] * 1.45, 0.0, 1.0)
    nose_512 = (
        hcov_512.astype(np.float32)
        * (1.0 - smootherstep((np.abs(hx_512) - 0.022) / 0.012))
        * smootherstep((hz_512 - (hz_max - 0.172)) / 0.012)
        * (1.0 - smootherstep((hz_512 - (hz_max - 0.128)) / 0.012))
        * smootherstep((-hy_512 - 0.105) / 0.014)
    ).astype(np.float32)
    nose_512 = _box_blur_rgb(nose_512[:, :, None], radius=4, passes=2)[:, :, 0]
    nose_4k = _resize_bilinear_hwc(nose_512[:, :, None], skin_res, skin_res)[:, :, 0]
    # Natural physiological human dermis SSS (`0.44` face/neck matching Body `0.44`, subtle `0.56` thin ear pinna!)
    head_sss = np.clip(0.44 + 0.12 * ear_4k + 0.12 * nose_4k + 0.10 * lip_4k, 0.40, 0.58).astype(np.float32)
    w_hc2d = w_hcol_narrow[:, :, 0]
    head_rough = np.clip((1.0 - w_hc2d) * head_rough + w_hc2d * 0.60, 0.55, 0.66).astype(np.float32)
    head_cav = np.clip((1.0 - w_hc2d) * head_cav + w_hc2d * 0.94, 0.70, 1.0).astype(np.float32)
    head_sss = np.clip((1.0 - w_hc2d) * head_sss + w_hc2d * 0.44, 0.40, 0.60).astype(np.float32)
    head_masks = np.stack([head_rough, head_cav, head_sss], axis=2)
    head_masks = _dilate_uv_gutter(head_masks, hcov_512, iters=16)
    receipt["textures"]["headSkinMasks"] = _save_png_float(head_masks, output_dir / "T_HumanMale_Head_SkinMasks.png", is_srgb=False)

    # Extract Body high-pass pore & knuckle detail from `1.png` right half (DirectX -Y!)
    # Mask out `1.png`'s baked neutral M050 navel depression (`u=0.5005, v=0.6450`) so M100-F100 never inherits
    # a ghost second navel ring above its real lower donor navel!
    body_n0_dx = _gl_to_dx(body_n0_gl)
    body_n0_macro = _box_blur_rgb(body_n0_dx, radius=4, passes=2)
    body_hp_1k = np.clip(neutral_n[None, None, :] + (body_n0_dx - body_n0_macro), 0.05, 0.95)
    body_hp_4k = _resize_bilinear_hwc(body_hp_1k, skin_res, skin_res)
    r_hp_nav = np.hypot((gx_n - 0.5005) / 0.028, (gy_n - 0.6450) / 0.028)
    w_hp_nav = (1.0 - smootherstep((r_hp_nav - 0.55) / 0.55)).astype(np.float32)
    # Also erase witness `1.png` static baked nipple normal rings (`v=0.7834` & `0.7306`) so no ghost areola ring appears!
    for u_hn in (0.5000 - 0.0715, 0.5000 + 0.0715):
        for v_hn in (0.7834, 0.7306):
            r_hn = np.hypot((gx_n - u_hn) / 0.026, (gy_n - v_hn) / 0.026)
            w_hp_nav = np.maximum(w_hp_nav, (1.0 - smootherstep((r_hn - 0.50) / 0.55)).astype(np.float32))
    body_hp_4k = body_hp_4k * (1.0 - w_hp_nav[:, :, None]) + neutral_n[None, None, :] * w_hp_nav[:, :, None]

    # ------------------------------------------------------------------
    # 3. Rest-Space Body Exclusions + Direct Cycles 4096² Selected-to-Active Donor NORMAL + AO for ALL 6 Builds!
    # ------------------------------------------------------------------
    phi_br_512 = _eval_brief_level_set_bl(xyz_512.reshape(-1, 3)).reshape(512, 512)
    # Keep `brief_ex_512` strictly UNDERNEATH the briefs rim (`phi_br_512 - 0.008`) so `body_col_base_4k` never pokes
    # out above the lower-back/flank waistband as a light horizontal band!
    brief_ex_512 = smootherstep((phi_br_512 - 0.008) / 0.022)
    # Cleanly equalize `body_col_4k` pelvic/briefs skin toward `b_chest_med` so witness `0.png` never leaves a pale
    # waistband stripe above the briefs on `F000` or `F050` builds!
    pel_eq_512 = smootherstep((phi_br_512 + 0.095) / 0.065).astype(np.float32)
    pel_eq_4k = _resize_bilinear_hwc(pel_eq_512[:, :, None], skin_res, skin_res)[:, :, 0]
    body_lo_pel = _box_blur_rgb(body_col_4k, radius=24, passes=2)
    body_col_4k = np.clip(body_col_4k + (b_chest_med[None, None, :] - body_lo_pel) * (0.88 * pel_eq_4k[:, :, None]), 0.0, 1.0)
    # Keep `brief_col_ex_512` strictly INSIDE the briefs interior (`phi_br_512 - 0.022`) and `subglute_thigh_ex_512`
    # strictly posterior (`py_512 > 0.020`) so no mask edge ever crosses exposed front belly or front upper thigh on
    # any of the 9 builds (`F000`, `F050`, or `F100`)!
    brief_col_ex_512 = smootherstep((phi_br_512 - 0.022) / 0.028)
    subglute_thigh_ex_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.135) / 0.055))
        * smootherstep((pz_512 - 0.72) / 0.07)
        * smootherstep((py_512 - 0.020) / 0.035)
        * (1.0 - smootherstep((pz_512 - 0.96) / 0.06))
    ).astype(np.float32)
    brief_col_ex_512 = np.clip(np.maximum(brief_col_ex_512, subglute_thigh_ex_512), 0.0, 1.0).astype(np.float32)
    brief_col_ex_4k = _resize_bilinear_hwc(brief_col_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]
    collar_don_ex_512 = (1.0 - smootherstep((d_col_512 - 0.012) / 0.072)).astype(np.float32)
    collar_don_ex_4k = _resize_bilinear_hwc(collar_don_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]
    # True 3D briefs-neighborhood mask (`phi_br_512 > -0.088`) following the exact waistband & leg-opening contour
    # (wide enough to capture both donor leg-hem creases on `M000-F050` and high flank waistbands on `M050-F100`,
    # NEVER a flat horizontal `pz >= 0.84` slab that cuts a tone line across the outer lateral thigh!)
    pelvic_band_512 = smootherstep((phi_br_512 + 0.088) / 0.048).astype(np.float32)
    pelvic_band_4k = _resize_bilinear_hwc(pelvic_band_512[:, :, None], skin_res, skin_res)[:, :, 0]
    phi_br_4k = _resize_bilinear_hwc(phi_br_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    # Measure exact sculpted rest-pose navel Z directly from `xyz_512` at canonical navel UV `(0.500, 0.645)` (`~1.297 m`)
    # for `F000`/`F050`, AND exact gravity-settled `F100` donor navel rest-Z (`1.2447 m`) for `F100` builds so `F100`
    # protection & subtle cavity AO lock 1:1 onto the REAL `F100` navel (ZERO ghost smudge above `M000-F100`'s navel!)
    z_navel_rest = float(pz_512[int(round(0.6452 * 511)), int(round(0.5000 * 511))])
    if not (1.18 <= z_navel_rest <= 1.38):
        z_navel_rest = 1.297
    z_navel_f100 = 1.2447
    nav_prot_f0_512 = (
        np.exp(-0.5 * (np.hypot(px_512 / 0.028, (pz_512 - z_navel_rest) / 0.028) ** 2))
        * smootherstep((-py_512 - 0.020) / 0.030)
    ).astype(np.float32)
    nav_prot_f0_4k = _resize_bilinear_hwc(_box_blur_rgb(nav_prot_f0_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]
    nav_ao_f0_4k = _resize_bilinear_hwc(
        (np.exp(-0.5 * (np.hypot(px_512 / 0.011, (pz_512 - z_navel_rest) / 0.010) ** 2)) * smootherstep((-py_512 - 0.025) / 0.030))[:, :, None].astype(np.float32),
        skin_res,
        skin_res,
    )[:, :, 0]
    nav_prot_f1_512 = (
        np.exp(-0.5 * (np.hypot(px_512 / 0.028, (pz_512 - z_navel_f100) / 0.026) ** 2))
        * smootherstep((-py_512 - 0.020) / 0.030)
    ).astype(np.float32)
    nav_prot_f1_4k = _resize_bilinear_hwc(_box_blur_rgb(nav_prot_f1_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]
    nav_ao_f1_4k = _resize_bilinear_hwc(
        (np.exp(-0.5 * (np.hypot(px_512 / 0.011, (pz_512 - z_navel_f100) / 0.010) ** 2)) * smootherstep((-py_512 - 0.025) / 0.030))[:, :, None].astype(np.float32),
        skin_res,
        skin_res,
    )[:, :, 0]
    hand_ex_512 = smootherstep((np.abs(px_512) - 0.40) / 0.04) * (1.0 - smootherstep((pz_512 - 1.35) / 0.05))
    foot_ex_512 = 1.0 - smootherstep((pz_512 - 0.115) / 0.035)
    # Exact 1.0 cm flat plateau + 1.8 cm feather at the ordered mid-neck boundary (`d_col_512`) matching Head's `hcollar_nrm_w`!
    collar_ex_512 = (1.0 - smootherstep((d_col_512 - 0.010) / 0.018)).astype(np.float32)
    # Recessed underarm hollow ONLY (`z = 1.44..1.55 m`, strictly BELOW shoulder/trapezius collar `z >= 1.64 m`!):
    # masks out corrupted Meshy A-pose underarm ray-miss normals AND gives recessed armpits dry matte shading
    # without EVER raising roughness or darkening cavity along the upper shoulder collar!
    ax_ex_512 = (
        smootherstep((np.abs(px_512) - 0.135) / 0.028)
        * (1.0 - smootherstep((np.abs(px_512) - 0.285) / 0.035))
        * smootherstep((pz_512 - 1.44) / 0.032)
        * (1.0 - smootherstep((pz_512 - 1.52) / 0.030))
        * smootherstep((py_512 + 0.085) / 0.030)
        * (1.0 - smootherstep((py_512 - 0.115) / 0.030))
    )
    donor_keep_512 = np.clip(
        (1.0 - brief_ex_512) * (1.0 - hand_ex_512) * (1.0 - foot_ex_512) * (1.0 - collar_ex_512) * (1.0 - ax_ex_512),
        0.0,
        1.0,
    ).astype(np.float32)
    donor_keep_4k = _resize_bilinear_hwc(donor_keep_512[:, :, None], skin_res, skin_res)[:, :, 0]
    hand_foot_4k = _resize_bilinear_hwc(np.maximum(hand_ex_512, foot_ex_512)[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]
    ax_ex_4k = _resize_bilinear_hwc(ax_ex_512[:, :, None].astype(np.float32), skin_res, skin_res)[:, :, 0]

    # Lateral serratus rib softening mask (prevents over-carved Meshy charcoal rib stripes on M050-F000 while keeping crisp relief!)
    serr_512 = (
        smootherstep((np.abs(px_512) - 0.105) / 0.028)
        * (1.0 - smootherstep((np.abs(px_512) - 0.185) / 0.028))
        * smootherstep((pz_512 - 1.24) / 0.035)
        * (1.0 - smootherstep((pz_512 - 1.44) / 0.035))
        * (1.0 - smootherstep((py_512 - 0.03) / 0.04))
    ).astype(np.float32)
    serr_4k = _resize_bilinear_hwc(serr_512[:, :, None], skin_res, skin_res)[:, :, 0]

    # Exclude static A-pose inter-limb contact zones (medial inner thighs & inner-arm/lateral-rib contact)
    # from static baked AO so heavy F=1.0 builds never bake dark inter-thigh shadow stains or bright `nz_valid=0`
    # ray-miss oval holes that show up when thighs/arms separate in dynamic poses like SplitLunge!
    inner_thigh_ex_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.105) / 0.055))
        * smootherstep((pz_512 - 0.56) / 0.08)
        * (1.0 - smootherstep((pz_512 - 0.98) / 0.06))
    ).astype(np.float32)
    # Restrict `arm_rib_ex_512` strictly behind `py > -0.045` (lateral/posterior underarm contact only — NEVER cutting
    # across the anterior lateral pectoral where nipples sit!)
    arm_rib_ex_512 = (
        smootherstep((np.abs(px_512) - 0.155) / 0.045)
        * (1.0 - smootherstep((np.abs(px_512) - 0.310) / 0.055))
        * smootherstep((pz_512 - 1.18) / 0.06)
        * (1.0 - smootherstep((pz_512 - 1.56) / 0.05))
        * smootherstep((py_512 + 0.055) / 0.045)
    ).astype(np.float32)
    contact_ao_ex_512 = np.clip(np.maximum(inner_thigh_ex_512, arm_rib_ex_512), 0.0, 1.0)
    contact_ao_ex_4k = _resize_bilinear_hwc(contact_ao_ex_512[:, :, None], skin_res, skin_res)[:, :, 0]

    # Every one of the 6 independent support builds (including M050-F000!) bakes directly from its OWN 3D donor scan
    # (`donors/<bid>/model.glb` + `fits/<bid>/lod0.npz` + `fits/<bid>/receipt.json`): BaseColor + Normal + SkinMasks!
    # Cache support maps in RAM so we can also emit dedicated smooth-strongman/ordinary `F050` 4K maps cleanly.
    support_col_cache: dict[str, np.ndarray] = {}
    support_nrm_cache: dict[str, np.ndarray] = {}
    support_msk_cache: dict[str, np.ndarray] = {}
    body_col_base_4k = body_col_4k.copy()
    body_col_base_512 = _resize_bilinear_hwc(body_col_base_4k, 512, 512)
    bcov_f_lo = bcov_512.astype(np.float32)[:, :, None]
    _b_num_lo = _box_blur_rgb(body_col_base_512 * bcov_f_lo, radius=24, passes=2)
    _b_den_lo = _box_blur_rgb(bcov_f_lo, radius=24, passes=2)
    body_base_lo_512 = np.where(_b_den_lo > 0.02, _b_num_lo / np.maximum(_b_den_lo, 0.02), body_col_base_512)
    base_pores_4k = body_col_base_4k - _box_blur_rgb(body_col_base_4k, radius=3, passes=1)
    # Rear sacrum/waistband seamless transition mask on `F100` builds (`py > 0.02`, within `4.8 cm` of rear waistband)
    rear_sacrum_ex_512 = (
        smootherstep((phi_br_512 + 0.048) / 0.036)
        * smootherstep((py_512 - 0.020) / 0.035)
    ).astype(np.float32)
    rear_sacrum_ex_4k = _resize_bilinear_hwc(_box_blur_rgb(rear_sacrum_ex_512[:, :, None], radius=3, passes=2), skin_res, skin_res)[:, :, 0]

    for bid in builds:
        fdir = sb_fam / "fits" / bid
        donor_glb = sb_fam / "donors" / bid / "model.glb"
        if not donor_glb.is_file() or not (fdir / "lod0.npz").is_file():
            raise FileNotFoundError(f"Missing real 3D donor or solved LOD0 fit for {bid}: {donor_glb}, {fdir}")
        rec_b = json.loads((fdir / "receipt.json").read_text(encoding="utf-8"))
        with np.load(fdir / "lod0.npz") as l0:
            posed_fit = l0["posedFit"].astype(np.float64)
        nrm_raw, ao_raw, col_raw = _cycles_bake_donor_to_lod0(
            body_fbx, posed_fit, old_rep, ue_to_old, ue_inv, donor_glb, rec_b["rigidRegistration"], skin_res
        )
        tz_raw = nrm_raw[:, :, 2] * 2.0 - 1.0
        nz_valid = smootherstep((tz_raw - 0.30) / 0.12).astype(np.float32)
        nz_valid = np.minimum(nz_valid, _box_blur_rgb(nz_valid[:, :, None], radius=3, passes=1)[:, :, 0])
        is_full = bid.endswith("F100")
        nav_prot_512 = nav_prot_f1_512 if is_full else nav_prot_f0_512
        nav_prot_4k = nav_prot_f1_4k if is_full else nav_prot_f0_4k

        # --- Per-Build 4K Donor BaseColor (tone-matched to canonical `b_chest_med` & collar-welded `0.00` seam!) ---
        # Preserves each build's authentic ribs (`M000`), musculature (`M100`), heavy adipose chest/inframammary
        # folds, deep circular umbilicus, and build-exact nipple placement!
        col_don = _neutralize_tan_hue(col_raw, sat_keep=0.88)
        chest_don_m = b_chest_m & (donor_keep_4k > 0.65) & (nz_valid > 0.70)
        if np.any(chest_don_m):
            don_med = np.median(col_don[chest_don_m], axis=0).astype(np.float32)
        else:
            don_med = b_chest_med.copy()
        rgb_g_don = np.clip(b_chest_med / np.maximum(don_med, 0.08), 0.72, 1.42).astype(np.float32)
        col_don = np.clip(col_don * rgb_g_don[None, None, :], 0.0, 1.0)
        # Reject non-skin donor artifacts FIRST (pitch-black ray-miss shadows & pale cream-briefs pixels near pelvis)
        # via MORPHOLOGICAL EROSION (never average-blurring into black ray-miss borders, which painted dark almond/arc
        # outlines on lateral chests like M050-F100 & M100-F000!), then dilate valid skin into every eroded pixel!
        don_lum = 0.299 * col_don[:, :, 0] + 0.587 * col_don[:, :, 1] + 0.114 * col_don[:, :, 2]
        chest_lum = float(0.299 * b_chest_med[0] + 0.587 * b_chest_med[1] + 0.114 * b_chest_med[2])
        cmax_d = np.max(col_don, axis=2)
        cmin_d = np.min(col_don, axis=2)
        don_sat = (cmax_d - cmin_d) / np.maximum(cmax_d, 1e-4)
        don_r = np.maximum(col_don[:, :, 0], 1e-4)
        g_over_r = col_don[:, :, 1] / don_r
        b_over_r = col_don[:, :, 2] / don_r
        g_skin_ref = float(b_chest_med[1] / max(b_chest_med[0], 1e-4))
        b_skin_ref = float(b_chest_med[2] / max(b_chest_med[0], 1e-4))
        non_black = smootherstep((don_lum - 0.48 * chest_lum) / (0.14 * chest_lum))
        # Detect EVERY donor cream/beige briefs pixel strictly by cool/desaturated cream-cloth chromaticity
        # (NEVER eroding warm sunlit lateral thigh skin on `M050-F000`!) + tucked hem-crease shadows immediately
        # bordering the briefs (`phi_br_4k > -0.038`), while keeping the anterior umbilicus (`nav_prot_4k`) protected!
        is_cool_cream = np.clip(
            (1.0 - smootherstep((don_sat - 0.36) / 0.06))
            + smootherstep((g_over_r - (g_skin_ref + 0.022)) / 0.016) * smootherstep((b_over_r - (b_skin_ref + 0.018)) / 0.016)
            + smootherstep((don_lum - 1.07 * chest_lum) / (0.045 * chest_lum)) * smootherstep((b_over_r - (b_skin_ref + 0.012)) / 0.014),
            0.0,
            1.0,
        )
        is_hem_shadow = smootherstep((phi_br_4k + 0.062) / 0.028) * (1.0 - smootherstep((don_lum - 0.80 * chest_lum) / (0.08 * chest_lum)))
        is_cream_cloth = np.clip(is_cool_cream + is_hem_shadow, 0.0, 1.0)
        not_cream_brief = 1.0 - pelvic_band_4k * (1.0 - nav_prot_4k) * is_cream_cloth
        # Reject over-bright white baked specular streaks inside inner elbow creases (`M050-F000` / `M050-F050`)
        # and pale cream briefs pixels so eroded valid donor skin cleanly inpaints them from neighboring real skin!
        lum_512_d = _resize_bilinear_hwc(don_lum[:, :, None], 512, 512)[:, :, 0]
        loc_lum_512 = _box_blur_rgb(lum_512_d[:, :, None], radius=14, passes=2)[:, :, 0]
        not_white_streak_512 = (lum_512_d < 1.15 * np.maximum(loc_lum_512, 0.12)) & (lum_512_d < 1.24 * chest_lum)
        # Erode valid donor mask at 512px (3 passes globally + 6 extra passes strictly inside `pelvic_band_512` to kill
        # 100% of feathered donor briefs waistband/leg-opening rims!) while protecting BOTH chest areolae (`nip_keep_512`)
        # AND the real sculpted deep umbilicus (`nav_keep_512`, preventing `M050-F100`/`M100-F100` navel pit erasure!).
        nip_keep_512 = (
            (np.abs(px_512) > 0.065) & (np.abs(px_512) < 0.140)
            & (py_512 < -0.100) & (pz_512 > 1.38) & (pz_512 < 1.52)
        )
        nav_keep_512 = (nav_prot_512 > 0.25) & bcov_512
        nz_512 = _resize_bilinear_hwc(nz_valid[:, :, None], 512, 512)[:, :, 0]
        nb_512 = _resize_bilinear_hwc(non_black[:, :, None], 512, 512)[:, :, 0]
        nc_512 = _resize_bilinear_hwc(not_cream_brief[:, :, None], 512, 512)[:, :, 0]
        valid_don_512 = (
            ((nz_512 > 0.84) | (nav_keep_512 & (nz_512 > 0.35)))
            & ((nb_512 > 0.85) | nip_keep_512 | nav_keep_512)
            & (nc_512 > 0.88)
            & not_white_streak_512
            & bcov_512
        )
        eroded_512 = valid_don_512.copy()
        for _ in range(3):
            eroded_512 = (
                eroded_512
                & np.roll(eroded_512, 1, axis=0) & np.roll(eroded_512, -1, axis=0)
                & np.roll(eroded_512, 1, axis=1) & np.roll(eroded_512, -1, axis=1)
            )
        pel_erode_512 = eroded_512.copy()
        for _ in range(6):
            pel_erode_512 = (
                pel_erode_512
                & np.roll(pel_erode_512, 1, axis=0) & np.roll(pel_erode_512, -1, axis=0)
                & np.roll(pel_erode_512, 1, axis=1) & np.roll(pel_erode_512, -1, axis=1)
            )
        in_pel_512 = (pelvic_band_512 > 0.12) & (nav_prot_512 < 0.25)
        eroded_512 = np.where(in_pel_512, pel_erode_512, eroded_512)
        eroded_512 = eroded_512 | (nip_keep_512 & (nz_512 > 0.80) & bcov_512) | (nav_keep_512 & (nz_512 > 0.35))
        # Build 10-pass dilated donor-briefs cloth+hem exclusion mask (`donor_brief_hem_4k`, ~3.8 cm smooth collar) so
        # donor briefs leg-opening & waistband sculpted normal ridges, pale flank creases, and dark hem AO NEVER bleed!
        hem_mask_512 = (pelvic_band_512 > 0.08) & (~eroded_512) & (nav_prot_512 < 0.25)
        for _ in range(10):
            hem_mask_512 = (
                hem_mask_512
                | np.roll(hem_mask_512, 1, axis=0) | np.roll(hem_mask_512, -1, axis=0)
                | np.roll(hem_mask_512, 1, axis=1) | np.roll(hem_mask_512, -1, axis=1)
            )
        hem_mask_512 = hem_mask_512.astype(np.float32) * pelvic_band_512 * (1.0 - nav_prot_512)
        donor_brief_hem_4k = _resize_bilinear_hwc(
            _box_blur_rgb(hem_mask_512[:, :, None], radius=5, passes=2), skin_res, skin_res
        )[:, :, 0]
        donor_brief_hem_4k = np.clip(donor_brief_hem_4k, 0.0, 1.0).astype(np.float32)
        # Fill 100% of invalid/eroded ray-miss, donor cream-briefs & white-elbow-streak pixels cleanly from surrounding
        # real donor skin at 512² (reaches 2048 px at 4K -> ZERO surviving cream briefs or `#000000` black gutters!)
        col_don = _inpaint_full_512_to_4k(col_don, eroded_512, pores_4k=base_pores_4k, smooth_filled_radius=5)
        # On `M050-F100`, X-symmetrize lateral outer-pec/axilla border; on `M100-F100`, X-symmetrize mid-upper back
        # paraspinal skin so asymmetric donor scan speckles/mottling clear cleanly without losing anatomy!
        if bid == "M000-F100":
            # Gently lift desaturated grey chest-hair dust strictly on upper-central sternum (`|x|<9.5 cm, z=1.41..1.58`)
            # without touching nipples (`|x|>6.5 cm`) or inframammary folds!
            stern_512 = (
                (1.0 - smootherstep((np.abs(px_512) - 0.068) / 0.028))
                * smootherstep((pz_512 - 1.40) / 0.035)
                * (1.0 - smootherstep((pz_512 - 1.58) / 0.035))
                * smootherstep((-py_512 - 0.045) / 0.035)
            ).astype(np.float32)
            stern_4k = _resize_bilinear_hwc(_box_blur_rgb(stern_512[:, :, None], radius=3, passes=1), skin_res, skin_res)[:, :, 0]
            col_st_hi = _box_blur_rgb(col_don, radius=10, passes=2)
            col_st_clean = np.maximum(col_don, 0.985 * col_st_hi)
            col_don = col_don * (1.0 - 0.65 * stern_4k[:, :, None]) + col_st_clean * (0.65 * stern_4k[:, :, None])
        elif bid == "M050-F100":
            lat_pec_512 = (
                smootherstep((np.abs(px_512) - 0.125) / 0.025)
                * (1.0 - smootherstep((np.abs(px_512) - 0.245) / 0.030))
                * smootherstep((pz_512 - 1.34) / 0.035)
                * (1.0 - smootherstep((pz_512 - 1.56) / 0.035))
                * (1.0 - smootherstep((py_512 - 0.01) / 0.04))
            ).astype(np.float32)
            lat_pec_4k = _resize_bilinear_hwc(_box_blur_rgb(lat_pec_512[:, :, None], radius=3, passes=1), skin_res, skin_res)[:, :, 0]
            col_don_flip = col_don[:, ::-1, :]
            col_don_clean = np.maximum(col_don, col_don_flip)
            col_don = col_don * (1.0 - lat_pec_4k[:, :, None]) + col_don_clean * lat_pec_4k[:, :, None]
        elif bid == "M100-F100":
            para_bk_512 = (
                (1.0 - smootherstep((np.abs(px_512) - 0.135) / 0.035))
                * smootherstep((pz_512 - 1.15) / 0.045)
                * (1.0 - smootherstep((pz_512 - 1.58) / 0.045))
                * smootherstep((py_512 - 0.035) / 0.035)
            ).astype(np.float32)
            para_bk_4k = _resize_bilinear_hwc(_box_blur_rgb(para_bk_512[:, :, None], radius=3, passes=1), skin_res, skin_res)[:, :, 0]
            col_don_flip = col_don[:, ::-1, :]
            col_don_clean = np.maximum(col_don, col_don_flip)
            col_don = col_don * (1.0 - para_bk_4k[:, :, None]) + col_don_clean * para_bk_4k[:, :, None]
        eroded_soft_512 = _box_blur_rgb(eroded_512.astype(np.float32)[:, :, None], radius=3, passes=2)[:, :, 0]
        skin_valid_4k = np.clip(0.35 + 0.65 * _resize_bilinear_hwc(eroded_soft_512[:, :, None], skin_res, skin_res)[:, :, 0], 0.0, 1.0)
        nz_eroded_512 = ((nz_512 > 0.84) | (nav_keep_512 & (nz_512 > 0.35))) & bcov_512
        for _ in range(2):
            nz_eroded_512 = (
                nz_eroded_512
                & np.roll(nz_eroded_512, 1, axis=0) & np.roll(nz_eroded_512, -1, axis=0)
                & np.roll(nz_eroded_512, 1, axis=1) & np.roll(nz_eroded_512, -1, axis=1)
            )
        nz_eroded_512 = nz_eroded_512 | (nav_keep_512 & (nz_512 > 0.35))
        nz_valid_nrm = _resize_bilinear_hwc(
            _box_blur_rgb(nz_eroded_512.astype(np.float32)[:, :, None], radius=2, passes=2), skin_res, skin_res
        )[:, :, 0]

        don_512 = _resize_bilinear_hwc(col_don, 512, 512)
        sv_512 = np.clip(eroded_soft_512, 0.0, 1.0)
        w_nc_512 = np.clip(sv_512 * (1.0 - brief_col_ex_512) * bcov_512.astype(np.float32), 0.0, 1.0)
        num_lo_512 = _box_blur_rgb(don_512 * w_nc_512[:, :, None], radius=24, passes=2)
        den_lo_512 = _box_blur_rgb(w_nc_512[:, :, None], radius=24, passes=2)
        don_lo_512 = np.where(den_lo_512 > 0.02, num_lo_512 / np.maximum(den_lo_512, 0.02), body_base_lo_512)
        eq_ratio_512 = np.clip(body_base_lo_512 / np.maximum(don_lo_512, 0.10), 0.74, 1.36)
        eq_ratio_4k = _resize_bilinear_hwc(eq_ratio_512, skin_res, skin_res)
        col_don = np.clip(col_don * (0.06 + 0.94 * eq_ratio_4k), 0.0, 1.0)

        # On F100 builds, also exclude static A-pose inner-thigh/arm contact zone AND the immediate rear sacrum
        # waistband UV-seam shadow from donor albedo so zero dark seam wedges transfer above the rear waistband!
        thigh_col_ex = contact_ao_ex_4k if is_full else (0.65 * _resize_bilinear_hwc(inner_thigh_ex_512[:, :, None], skin_res, skin_res)[:, :, 0])
        sacrum_ex = rear_sacrum_ex_4k if is_full else 0.0
        pel_ex_total = np.clip(np.maximum.reduce([brief_col_ex_4k, 0.85 * donor_brief_hem_4k, np.broadcast_to(sacrum_ex, brief_col_ex_4k.shape)]), 0.0, 1.0)
        w_col_don = np.clip(
            donor_keep_4k * (1.0 - pel_ex_total) * (1.0 - thigh_col_ex) * skin_valid_4k * (1.0 - collar_don_ex_4k),
            0.0,
            1.0,
        )
        col_build_4k = body_col_base_4k * (1.0 - w_col_don[:, :, None]) + col_don * w_col_don[:, :, None]
        # Re-add fine epidermal grain & symmetric 3.6 cm collar weld matching Head 1:1
        b_pores_b = col_build_4k - _box_blur_rgb(col_build_4k, radius=3, passes=1)
        col_build_4k = np.clip(
            col_build_4k * (1.0 - w_bcol_narrow) + (collar_avg[None, None, :] + 0.45 * b_pores_b) * w_bcol_narrow,
            0.0,
            1.0,
        )
        col_build_4k = _dilate_uv_gutter(col_build_4k, bcov_512, iters=24)

        # --- Per-Build 4K DirectX Normal (erase donor-briefs cloth hem ridges via `1 - donor_brief_hem_4k`!) ---
        w_nrm = donor_keep_4k * nz_valid_nrm * (1.0 - donor_brief_hem_4k) * (1.0 - sacrum_ex)
        nrm_src = nrm_raw
        if bid == "M050-F000":
            w_nrm = w_nrm * (1.0 - 0.18 * serr_4k)
        if is_full:
            # Gentle safety soft-clamp (`0.78` -> ~51 deg max slope) prevents ray-miss grazing slivers while preserving
            # 100% of sculpted heavy adipose chest/inframammary creases and deep circular navel matching `c20`-`c22`!
            nxy_f = nrm_raw[:, :, :2] * 2.0 - 1.0
            nxy_f = 0.78 * np.tanh(nxy_f / 0.78)
            nz_f = np.sqrt(np.maximum(1.0 - nxy_f[:, :, 0] ** 2 - nxy_f[:, :, 1] ** 2, 0.12))
            nrm_src = np.stack([0.5 + 0.5 * nxy_f[:, :, 0], 0.5 + 0.5 * nxy_f[:, :, 1], 0.5 + 0.5 * nz_f], axis=2).astype(np.float32)
        nrm_masked = (1.0 - w_nrm[:, :, None]) * neutral_n[None, None, :] + w_nrm[:, :, None] * nrm_src
        nrm_comp = _reoriented_normal_blend_dx(nrm_masked, body_hp_4k, strength=0.65)
        w_bnfade = _resize_bilinear_hwc(collar_ex_512[:, :, None], skin_res, skin_res)
        nrm_comp = (1.0 - w_bnfade) * nrm_comp + w_bnfade * neutral_n[None, None, :]
        nrm_comp = _dilate_uv_gutter(nrm_comp, bcov_512, iters=16)
        mid_u_px = skin_res // 2
        half_band = max(4, skin_res // 512)
        u_dist = np.abs(np.arange(skin_res, dtype=np.float32) - (mid_u_px - 0.5))
        w_mid_u = np.clip(1.0 - u_dist / float(half_band), 0.0, 1.0)[None, :, None]
        nrm_blur_mid = _box_blur_rgb(nrm_comp[:, mid_u_px - 3 * half_band : mid_u_px + 3 * half_band, :], radius=half_band, passes=2)
        sl_mid = slice(mid_u_px - 3 * half_band, mid_u_px + 3 * half_band)
        nrm_comp[:, sl_mid, :] = (1.0 - w_mid_u[:, sl_mid, :]) * nrm_comp[:, sl_mid, :] + w_mid_u[:, sl_mid, :] * nrm_blur_mid
        nv_c = nrm_comp * 2.0 - 1.0
        nv_c /= np.maximum(np.linalg.norm(nv_c, axis=2, keepdims=True), 1e-6)
        nrm_comp = np.clip(0.5 * nv_c + 0.5, 0.0, 1.0).astype(np.float32)

        w_ao = donor_keep_4k * nz_valid * (1.0 - contact_ao_ex_4k) * (1.0 - donor_brief_hem_4k) * (1.0 - sacrum_ex)
        ao_fill = _box_blur_rgb(ao_raw[:, :, None], radius=max(8, skin_res // 128), passes=3)[:, :, 0]
        ao_valid_mix = nz_valid * ao_raw + (1.0 - nz_valid) * ao_fill
        ao_clean = (1.0 - w_ao) * 0.96 + w_ao * ao_valid_mix
        if is_full:
            ao_clean = (1.0 - 0.85 * contact_ao_ex_4k) * ao_clean + (0.85 * contact_ao_ex_4k) * 0.96
        ao_stretched = np.clip((ao_clean - 0.34) / 0.62, 0.0, 1.0)
        nrm_tz = np.clip(nrm_masked[:, :, 2] * 2.0 - 1.0, 0.0, 1.0)
        groove_dip = np.clip((0.975 - nrm_tz) / 0.24, 0.0, 1.0) * w_ao
        ao_cav = np.clip(
            (0.72 + 0.28 * np.power(ao_stretched, 1.05)) * (1.0 - 0.06 * groove_dip),
            0.72,
            1.0,
        ).astype(np.float32)
        if bid == "M050-F000":
            ao_cav = np.clip(ao_cav * (1.0 - 0.35 * serr_4k) + 0.92 * (0.35 * serr_4k), 0.74, 1.0).astype(np.float32)
        ao_cav = np.clip((1.0 - 0.85 * ax_ex_4k) * ao_cav + (0.85 * ax_ex_4k) * 0.78, 0.72, 1.0).astype(np.float32)
        ao_cav = np.clip((1.0 - collar_don_ex_4k) * ao_cav + collar_don_ex_4k * 0.94, 0.72, 1.0).astype(np.float32)
        if is_full:
            # Subtle AO-only pit accent strictly centered on the real F100 umbilicus (`z_navel_f100 = 1.2447`);
            # NEVER paint an artificial albedo blotch onto the belly!
            ao_cav = np.clip(ao_cav - 0.08 * nav_ao_f1_4k, 0.68, 1.0).astype(np.float32)

        tag = bid.replace("-", "_")
        r_base = 0.62 if is_full else 0.60
        b_rough = np.clip(r_base + 0.08 * (1.0 - ao_cav) + 0.28 * ax_ex_4k, 0.58, 0.90).astype(np.float32)
        b_rough = np.clip((1.0 - collar_3d_w) * b_rough + collar_3d_w * 0.60, 0.58, 0.90).astype(np.float32)
        b_sss = np.clip(0.44 + 0.10 * hand_foot_4k, 0.40, 0.56).astype(np.float32)
        b_sss = np.clip((1.0 - collar_3d_w) * b_sss + collar_3d_w * 0.44, 0.40, 0.56).astype(np.float32)
        b_masks = np.stack([b_rough, ao_cav, b_sss], axis=2)
        b_masks = _dilate_uv_gutter(b_masks, bcov_512, iters=16)

        support_col_cache[bid] = col_build_4k
        support_nrm_cache[bid] = nrm_comp
        support_msk_cache[bid] = b_masks
        receipt["textures"][f"bodyBaseColor_{tag}"] = _save_png_float(
            col_build_4k, output_dir / f"T_HumanMale_Body_BaseColor_{tag}.png", is_srgb=True
        )
        receipt["textures"][f"bodyNormal_{tag}"] = _save_png_float(
            nrm_comp, output_dir / f"T_HumanMale_Body_Normal_{tag}.png", is_srgb=False
        )
        receipt["textures"][f"bodySkinMasks_{tag}"] = _save_png_float(
            b_masks, output_dir / f"T_HumanMale_Body_SkinMasks_{tag}.png", is_srgb=False
        )
        if bid == "M050-F000":
            receipt["textures"]["bodyBaseColor"] = _save_png_float(col_build_4k, output_dir / "T_HumanMale_Body_BaseColor.png", is_srgb=True)
            receipt["textures"]["bodyNormal"] = _save_png_float(nrm_comp, output_dir / "T_HumanMale_Body_Normal.png", is_srgb=False)
            receipt["textures"]["bodySkinMasks"] = _save_png_float(b_masks, output_dir / "T_HumanMale_Body_SkinMasks.png", is_srgb=False)

    # Synthesize dedicated 4K BaseColor + Normal + SkinMasks for all 3 `F050` builds (`M000_F050`, `M050_F050`, `M100_F050`)
    # matching `c17`, `c18`, `c19`:
    # - Keep BOTH chest areolae (`nip_f050_4k`) AND the exact sculpted umbilicus (`nav_prot_4k` at measured `z_navel_rest`)
    #   sourced 100% from `F000` (zero stacked double nipples or double navels!).
    # - Soften BOTH anterior rib/six-pack grooves (`rectus_4k`) AND emaciated `M000-F000` bony spine/scapula landmarks
    #   (`back_spine_4k`) on `M000-F050` so the back matches its smooth clay mesh & `c17` 2D back target!

    # Widen `rectus_512` across the FULL anterior & lateral ribcage/serratus/flanks (`|px| < 0.215, z=1.02..1.48`)
    # while protecting the real sculpted navel (`1 - nav_prot_512`) so `M050_F050` & `M000_F050` NEVER inherit lean `F000` rib stripes!
    rectus_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.195) / 0.045))
        * smootherstep((pz_512 - 1.02) / 0.055)
        * (1.0 - smootherstep((pz_512 - 1.46) / 0.060))
        * (1.0 - smootherstep((py_512 - 0.035) / 0.050))
        * (1.0 - nav_prot_f0_512)
    ).astype(np.float32)
    rectus_4k = _resize_bilinear_hwc(_box_blur_rgb(rectus_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    back_spine_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.185) / 0.045))
        * smootherstep((pz_512 - 1.08) / 0.060)
        * (1.0 - smootherstep((pz_512 - 1.62) / 0.060))
        * smootherstep((py_512 - 0.015) / 0.040)
    ).astype(np.float32)
    back_spine_4k = _resize_bilinear_hwc(_box_blur_rgb(back_spine_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    trunk_tex_512 = (
        (1.0 - smootherstep((np.abs(px_512) - 0.185) / 0.055))
        * smootherstep((pz_512 - 0.94) / 0.10)
        * (1.0 - smootherstep((pz_512 - 1.56) / 0.08))
    ).astype(np.float32)
    limb_tex_4k = _resize_bilinear_hwc(np.clip(1.0 - trunk_tex_512, 0.0, 1.0)[:, :, None], skin_res, skin_res)[:, :, 0] * (1.0 - hand_foot_4k)

    # Keep `F050` chest areolae & real sculpted navel sourced 100% from `F000` (eliminates stacked double-nipple and
    # stacked double-navel ghosting caused by blending high `F000` landmarks with gravity-settled `F100` landmarks!)
    nip_f050_512 = (
        smootherstep((np.abs(px_512) - 0.055) / 0.025)
        * (1.0 - smootherstep((np.abs(px_512) - 0.175) / 0.030))
        * smootherstep((pz_512 - 1.35) / 0.030)
        * (1.0 - smootherstep((pz_512 - 1.54) / 0.030))
        * smootherstep((-py_512 - 0.055) / 0.035)
    ).astype(np.float32)
    nip_f050_4k = _resize_bilinear_hwc(_box_blur_rgb(nip_f050_512[:, :, None], radius=4, passes=2), skin_res, skin_res)[:, :, 0]
    landmark_f000_4k = np.clip(np.maximum.reduce([nip_f050_4k, nav_prot_f0_4k, nav_prot_f1_4k]), 0.0, 1.0)

    for m_tag, w_f1, w_limb_f1, ab_soft, limb_soft, back_soft in (
        ("M000", 0.30, 0.26, 0.80, 0.00, 0.82),
        ("M050", 0.32, 0.30, 0.88, 0.18, 0.35),
        ("M100", 0.36, 0.22, 0.88, 0.26, 0.15),
    ):
        k0, k1, tag_m = f"{m_tag}-F000", f"{m_tag}-F100", f"{m_tag}_F050"
        if k0 not in support_col_cache or k1 not in support_col_cache:
            continue
        w_b_base = w_f1 * (1.0 - limb_tex_4k) + w_limb_f1 * limb_tex_4k
        if m_tag == "M000":
            w_b_base = np.maximum(w_b_base, 0.72 * back_spine_4k)
        w_blend = (w_b_base * (1.0 - landmark_f000_4k))[:, :, None]
        col_m = (1.0 - w_blend) * support_col_cache[k0] + w_blend * support_col_cache[k1]
        nrm_m = (1.0 - w_blend) * support_nrm_cache[k0] + w_blend * support_nrm_cache[k1]
        msk_m = (1.0 - w_blend) * support_msk_cache[k0] + w_blend * support_msk_cache[k1]
        # Soften carved six-pack / rib grooves across anterior abdomen & lateral ribs (keeping umbilicus & pores!),
        # emaciated `M000` spine beads (`back_spine_4k`), and sharp lean limb tendons!
        col_m_512 = _resize_bilinear_hwc(col_m, 512, 512)
        w_sm_512 = (bcov_512.astype(np.float32) * (1.0 - nav_prot_f0_512) * (col_m_512[:, :, 0] > 0.28).astype(np.float32))[:, :, None]
        num_sm_512 = _box_blur_rgb(col_m_512 * w_sm_512, radius=10, passes=2)
        den_sm_512 = _box_blur_rgb(w_sm_512, radius=10, passes=2)
        col_sm_512 = np.where(den_sm_512 > 0.05, num_sm_512 / np.maximum(den_sm_512, 0.05), col_m_512)
        col_sm_4k = _resize_bilinear_hwc(col_sm_512, skin_res, skin_res)
        pores_m = col_m - _box_blur_rgb(col_m, radius=3, passes=1)
        w_ab = np.clip(np.maximum.reduce([ab_soft * rectus_4k, limb_soft * limb_tex_4k, back_soft * back_spine_4k]), 0.0, 0.92)[:, :, None]
        col_m = np.clip(col_m * (1.0 - w_ab) + (col_sm_4k + 0.85 * pores_m) * w_ab, 0.0, 1.0)
        col_m = _dilate_uv_gutter(col_m, bcov_512, iters=24)
        nrm_sub = _reoriented_normal_blend_dx(np.broadcast_to(neutral_n, nrm_m.shape).copy(), body_hp_4k, strength=0.65)
        nrm_m = nrm_m * (1.0 - w_ab) + nrm_sub * w_ab
        nv_m = nrm_m * 2.0 - 1.0
        nv_m /= np.maximum(np.linalg.norm(nv_m, axis=2, keepdims=True), 1e-6)
        nrm_m = np.clip(0.5 * nv_m + 0.5, 0.0, 1.0).astype(np.float32)
        nrm_m = _dilate_uv_gutter(nrm_m, bcov_512, iters=16)
        # Subtle physiological AO strictly aligned to the real sculpted navel (`z_navel_rest ~ 1.297 m`, ZERO BaseColor dark blotch!)
        msk_m[:, :, 1] = np.clip(msk_m[:, :, 1] * (1.0 - w_ab[:, :, 0]) + 0.93 * w_ab[:, :, 0] - 0.10 * nav_ao_f0_4k, 0.72, 1.0)
        msk_m = _dilate_uv_gutter(msk_m, bcov_512, iters=16)
        receipt["textures"][f"bodyBaseColor_{tag_m}"] = _save_png_float(
            col_m, output_dir / f"T_HumanMale_Body_BaseColor_{tag_m}.png", is_srgb=True
        )
        receipt["textures"][f"bodyNormal_{tag_m}"] = _save_png_float(
            nrm_m, output_dir / f"T_HumanMale_Body_Normal_{tag_m}.png", is_srgb=False
        )
        receipt["textures"][f"bodySkinMasks_{tag_m}"] = _save_png_float(
            msk_m, output_dir / f"T_HumanMale_Body_SkinMasks_{tag_m}.png", is_srgb=False
        )

    # ------------------------------------------------------------------
    # 4. Seamless Tiling 1024² Cellular/Voronoi Physiological Skin Micro-Pore DetailNormal, Eye & Linen Maps!
    # ------------------------------------------------------------------
    def _periodic_voronoi_skin_height(sz_p: int, n_cells: int, seed_v: int) -> tuple[np.ndarray, np.ndarray]:
        """Exact tileable 2D jittered-grid periodic Voronoi returning `(F1, F2 - F1)` in cell units."""
        rng_v = np.random.default_rng(seed_v)
        jx = rng_v.uniform(0.14, 0.86, size=(n_cells, n_cells)).astype(np.float32)
        jy = rng_v.uniform(0.14, 0.86, size=(n_cells, n_cells)).astype(np.float32)
        coords = (np.arange(sz_p, dtype=np.float32) + 0.5) * (float(n_cells) / float(sz_p))
        gx_p, gy_p = np.meshgrid(coords, coords)
        cx_i = np.floor(gx_p).astype(np.int32)
        cy_i = np.floor(gy_p).astype(np.int32)
        fx_p = gx_p - cx_i
        fy_p = gy_p - cy_i
        d1 = np.full((sz_p, sz_p), 9.0, dtype=np.float32)
        d2 = np.full((sz_p, sz_p), 9.0, dtype=np.float32)
        for oy in (-1, 0, 1):
            ny_i = (cy_i + oy) % n_cells
            for ox in (-1, 0, 1):
                nx_i = (cx_i + ox) % n_cells
                dx = (ox + jx[ny_i, nx_i]) - fx_p
                dy = (oy + jy[ny_i, nx_i]) - fy_p
                dist = np.sqrt(dx * dx + dy * dy)
                closer = dist < d1
                d2 = np.where(closer, d1, np.minimum(d2, dist))
                d1 = np.where(closer, dist, d1)
        return d1, (d2 - d1)

    p_sz = 1024
    # Primary epidermal micro-islands & Langer micro-furrows (`64x64` cellular Voronoi) + subtle secondary pore dimples (`128x128`)
    f1_a, ed_a = _periodic_voronoi_skin_height(p_sz, 64, 20261202)
    f1_b, _ = _periodic_voronoi_skin_height(p_sz, 128, 20261203)
    # Soft domed epidermal micro-platelets separated by shallow Langer micro-creases + subtle round pore pits
    island_dome = smootherstep(np.clip(ed_a / 0.24, 0.0, 1.0)).astype(np.float32)
    pore_pit_a = np.exp(-((f1_a / 0.14) ** 2)).astype(np.float32)
    pore_pit_b = np.exp(-((f1_b / 0.16) ** 2)).astype(np.float32)
    h_p = 0.55 * island_dome - 0.42 * pore_pit_a - 0.20 * pore_pit_b
    h_p = _box_blur_rgb(h_p[:, :, None], radius=1, passes=1)[:, :, 0]
    dhx = 0.5 * (np.roll(h_p, -1, axis=1) - np.roll(h_p, 1, axis=1))
    dhy = 0.5 * (np.roll(h_p, -1, axis=0) - np.roll(h_p, 1, axis=0))
    nx_p = np.clip(-1.65 * dhx, -0.22, 0.22)
    ny_p = np.clip(+1.65 * dhy, -0.22, 0.22)  # DirectX -Y!
    nz_p = np.sqrt(np.maximum(1.0 - nx_p * nx_p - ny_p * ny_p, 0.5))
    pore_nrm = np.stack([0.5 + 0.5 * nx_p, 0.5 + 0.5 * ny_p, 0.5 + 0.5 * nz_p], axis=2)
    receipt["textures"]["skinMicroPoreDetailNormal"] = _save_png_float(
        pore_nrm, output_dir / "T_SkinMicroPore_DetailNormal.png", is_srgb=False
    )

    # Photorealistic 1024² Human Eye BaseColor centered on exact verified MetaHuman cornea pole UV `(0.500, 0.503)`:
    # crisp black pupil (`r=0.048`), radial fibrous warm dark-hazel/brown iris (`r=0.156`, matching `c15`), dark limbal
    # ring (`r=0.150..0.172`), and clean living off-white sclera (`[0.87, 0.85, 0.82]` — ZERO bloodshot pink/orange!).
    e_sz = 1024
    eu = (np.arange(e_sz, dtype=np.float32) + 0.5) / float(e_sz)
    ev = (np.arange(e_sz, dtype=np.float32) + 0.5) / float(e_sz)
    ex, ey = np.meshgrid(eu, ev)
    du_e = ex - 0.500
    dv_e = ey - 0.503
    r_e = np.hypot(du_e, dv_e)
    ang_e = np.arctan2(dv_e, du_e)

    # Grounded natural shaded-orbit sclera (`[0.54, 0.515, 0.49]` near iris -> `[0.34, 0.285, 0.275]` corners) PLUS
    # strong upper-eyelid & subtle lower-lid ambient occlusion gradients so eyes NEVER glow paper-white at full-body scale!
    scl_near = np.array([0.545, 0.518, 0.492], dtype=np.float32)
    scl_far = np.array([0.340, 0.288, 0.276], dtype=np.float32)
    w_scl_far = smootherstep(np.clip((r_e - 0.185) / 0.185, 0.0, 1.0))[:, :, None]
    eye_col = scl_near[None, None, :] * (1.0 - w_scl_far) + scl_far[None, None, :] * w_scl_far
    # Strong upper-eyelid cast shadow (`dv_e > -0.02`, `+Z` confirmed at `v_uv > 0.5`) + subtle lower-lid corner AO
    lid_sh_up = (1.0 - 0.54 * smootherstep(np.clip((dv_e + 0.020) / 0.14, 0.0, 1.0)))[:, :, None]
    lid_sh_lo = (1.0 - 0.22 * smootherstep(np.clip((-dv_e - 0.040) / 0.12, 0.0, 1.0)))[:, :, None]
    lid_sh = lid_sh_up * lid_sh_lo
    eye_col = eye_col * lid_sh
    vein_n = 0.5 + 0.5 * np.sin(19.0 * ang_e + 12.0 * r_e) * np.cos(11.0 * ang_e - 9.0 * r_e)
    vein_w = (smootherstep(np.clip((r_e - 0.25) / 0.14, 0.0, 1.0)) * np.power(vein_n, 4.0) * 0.08)[:, :, None]
    eye_col = eye_col * (1.0 - vein_w) + np.array([0.46, 0.34, 0.32], dtype=np.float32)[None, None, :] * vein_w

    # Full-size adult radial fibrous dark-hazel / warm dark-brown iris (`r_iris = 0.194` -> ~11.8–12.0 mm cornea diameter!)
    fib1 = 0.5 + 0.5 * np.sin(68.0 * ang_e + 3.5 * np.sin(11.0 * ang_e))
    fib2 = 0.5 + 0.5 * np.sin(131.0 * ang_e + 14.0 * r_e)
    fib3 = 0.5 + 0.5 * np.cos(29.0 * ang_e - 22.0 * r_e)
    fib_mix = 0.50 * fib1 + 0.30 * fib2 + 0.20 * fib3
    t_ir = np.clip((r_e - 0.058) / 0.136, 0.0, 1.0)
    col_inner = np.array([0.29, 0.185, 0.105], dtype=np.float32)  # warm amber-brown collarette
    col_mid = np.array([0.19, 0.130, 0.080], dtype=np.float32)    # rich adult brown stroma
    col_outer = np.array([0.085, 0.070, 0.058], dtype=np.float32) # deep dark-slate limbal ring
    iris_base = (
        col_inner[None, None, :] * (1.0 - smootherstep(np.clip(t_ir / 0.45, 0.0, 1.0)))[:, :, None]
        + col_mid[None, None, :] * smootherstep(np.clip(t_ir / 0.45, 0.0, 1.0))[:, :, None]
    )
    w_limb = smootherstep(np.clip((r_e - 0.168) / 0.032, 0.0, 1.0))[:, :, None]
    iris_rgb = iris_base * (1.0 - w_limb) + col_outer[None, None, :] * w_limb
    iris_rgb = np.clip(iris_rgb * (0.78 + 0.44 * fib_mix[:, :, None]), 0.03, 0.46) * lid_sh
    w_iris = (1.0 - smootherstep(np.clip((r_e - 0.194) / 0.018, 0.0, 1.0)))[:, :, None]
    eye_col = eye_col * (1.0 - w_iris) + iris_rgb * w_iris
    # Crisp jet-black pupil (`r = 0.058`, soft anti-aliased edge)
    w_pupil = (1.0 - smootherstep(np.clip((r_e - 0.058) / 0.008, 0.0, 1.0)))[:, :, None]
    eye_col = eye_col * (1.0 - w_pupil) + np.array([0.014, 0.014, 0.016], dtype=np.float32)[None, None, :] * w_pupil
    receipt["textures"]["eyeBaseColor"] = _save_png_float(eye_col, output_dir / "T_Eye_BaseColor.png", is_srgb=True)

    # Fine-woven 2048² unbleached raw off-white linen (TRUE crisp fine thread weave — ZERO coarse 8-cycle horizontal
    # corrugated washboard stripes and ZERO `* sc_l` normal amplification!)
    sz = int(linen_res)
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32)
    vv_l = (yy + 0.5) / float(sz)
    warp = np.sin(2.0 * np.pi * xx / 4.0)
    weft = np.sin(2.0 * np.pi * yy / 4.5)
    rng_l = np.random.default_rng(20261206)
    slub_x = np.repeat(_box_blur_rgb(rng_l.standard_normal((1, sz // 2, 1)).astype(np.float32), radius=1, passes=1), sz, axis=0)
    slub_x = _resize_bilinear_hwc(slub_x, sz, sz)[:, :, 0]
    slub_y = np.repeat(_box_blur_rgb(rng_l.standard_normal((sz // 2, 1, 1)).astype(np.float32), radius=1, passes=1), sz, axis=1)
    slub_y = _resize_bilinear_hwc(slub_y, sz, sz)[:, :, 0]
    weave = 0.030 * warp * weft + 0.011 * (slub_x + slub_y)
    in_wb = smootherstep((vv_l - 0.968) / 0.014).astype(np.float32)
    in_leg = (1.0 - smootherstep((vv_l - 0.026) / 0.014)).astype(np.float32)
    hem_band = np.clip(in_wb + in_leg, 0.0, 1.0)
    rib_wb = 0.010 * np.sin(2.0 * np.pi * xx / 6.0) * hem_band
    base_linen = np.array([0.745, 0.708, 0.635], dtype=np.float32)
    linen_col = np.clip(base_linen[None, None, :] + (1.30 * weave + 0.65 * rib_wb - 0.024 * hem_band)[:, :, None], 0.0, 1.0)
    h_l = 0.78 * weave + 0.28 * rib_wb + 0.009 * hem_band
    dh_dx = 0.5 * (np.roll(h_l, -1, axis=1) - np.roll(h_l, 1, axis=1))
    dh_dy = np.zeros_like(h_l)
    dh_dy[1:-1, :] = 0.5 * (h_l[2:, :] - h_l[:-2, :])
    nx_l = np.clip(-7.6 * dh_dx, -0.24, 0.24)
    ny_l = np.clip(+7.6 * dh_dy, -0.24, 0.24)  # DirectX -Y!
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
    rec_p.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print(f"BAKE_UE5_4K_SKIN_AND_LINEN_OK ({len(receipt['textures'])} textures, {receipt['elapsedSec']}s) -> {rec_p}", flush=True)
    return receipt


if __name__ == "__main__":
    import argparse as _ap

    _argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:]
    _p = _ap.ArgumentParser(description="Bake split 4096² donor-backed UE 5.8 skin & 2048² linenBriefs textures.")
    _p.add_argument("--bake-ue5-4k", action="store_true", required=True)
    _p.add_argument("--workspace", type=Path, required=True)
    _p.add_argument("--body-fbx", type=Path, required=True)
    _p.add_argument("--head-fbx", type=Path, required=True)
    _p.add_argument("--grid-npz", type=Path, required=True)
    _p.add_argument("--output-dir", type=Path, required=True)
    _p.add_argument("--builds", nargs="+", default=["M000-F000", "M050-F000", "M100-F000", "M000-F100", "M050-F100", "M100-F100"])
    _p.add_argument("--skin-res", type=int, default=4096)
    _p.add_argument("--linen-res", type=int, default=2048)
    _args = _p.parse_args(_argv)
    bake_ue5_4k_skin_and_linen_maps(
        workspace=_args.workspace,
        body_fbx=_args.body_fbx,
        head_fbx=_args.head_fbx,
        grid_npz=_args.grid_npz,
        output_dir=_args.output_dir,
        builds=_args.builds,
        skin_res=_args.skin_res,
        linen_res=_args.linen_res,
    )
