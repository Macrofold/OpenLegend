#!/usr/bin/env python3
"""Stage-1 (`0.0 mm` native overlap) clean raw-donor cache & mandatory `1:1` Visual Parity Strip builder.

Follows `docs/production-workflows/art-flows/meshy-to-ue5-transfer.md` Parts 1 & 2 (`Steps 1.2-1.6` & `Step 2.4`)
and `docs/production-workflows/art-flows/wardrobe.md` Gate 1 strictly:
  - Retires degraded legacy `ue5-wardrobe-v2/gate1/*.blend` caches permanently (`0` procedural synthesis,
    `0` `< 0.8%` area-pruning of donor buckles/rivets, `0` cord/visor smoothing, `0` rectangular UV squashing).
  - Imports every SHA-256-verified raw `1M-8M`-face `4K` `.glb` donor directly from `scripts/art/wardrobe-sources.json`,
    keeps an untouched `high_obj` reference copy, strips ONLY hidden interior double-wall cavities via the 3-invariant
    local-tube + paired-wall + ray-cone classifier, physically splits rigid articulating steel armor plates along
    razor-straight `bisect_plane` seam grooves BEFORE conformal UV packing, and runs TRUE `use_selected_to_active=True`
    direct-socket Cycles `EMIT` + `MikkTSpace` `NORMAL` + `AO` baking (`4K -> 2K`) at exact `0.0 mm` overlap.
  - Renders the mandatory Stage-1 `1:1` Visual Parity Strip (`2D Target | Unmodified Raw 4K Donor Clay & PBR |
    Stage-1 Single-Wall Game Mesh + 2K S2A Bake Clay & PBR` across Front & Back) for EVERY piece so every cached
    `.blend` in `ue5-wardrobe-v2/stage1_clean/` is visually verified cold BEFORE Stage-2 body fitting or rigging.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys
from time import perf_counter

import bmesh
import bpy
from mathutils import Vector
import numpy as np

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
PT_DIR = ART_DIR / 'person_transfer'
for _p in (str(ART_DIR), str(PT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pil_compat import Image, ImageDraw  # noqa: E402
from runtime_env import assert_not_forbidden_source, load_wardrobe_manifest, sha256_file  # noqa: E402
import ue5_donor_transfer as dt  # noqa: E402
import ue5_wardrobe_boards as wb  # noqa: E402

ART_ROOT = Path(r'C:\dev\Art\OpenLegend-art')
STAGE1_ROOT = ART_ROOT / 'ue5-wardrobe-v2' / 'stage1_clean'


def _bisect_and_split_plane(bm: bmesh.types.BMesh, faces_sub: list, plane_co: Vector, plane_no: Vector, *, eps: float = 0.002) -> int:
    """Slice `faces_sub` cleanly with `bisect_plane` (razor-straight, `0` sawtooth!) and split edges strictly along the plane."""
    if not faces_sub:
        return 0
    vset = {v for f in faces_sub for v in f.verts}
    eset = {e for f in faces_sub for e in f.edges}
    geom = list(faces_sub) + list(eset) + list(vset)
    res = bmesh.ops.bisect_plane(
        bm, geom=geom, dist=1e-5, plane_co=plane_co, plane_no=plane_no.normalized(),
        clear_inner=False, clear_outer=False,
    )
    cut_edges = [g for g in res.get('geom_cut', []) if isinstance(g, bmesh.types.BMEdge) and len(g.link_faces) == 2]
    if cut_edges:
        bmesh.ops.split_edges(bm, edges=cut_edges)
    return len(cut_edges)


def _split_p01_torso_plates_pre_bake(lo_obj: bpy.types.Object, bbox: np.ndarray) -> None:
    """Physically disconnect `p01_torso`'s rigid articulating steel plates via clean `bisect_plane` seams BEFORE UV/bake!

    Zero sawtooth edges, zero deletion of exterior chainmail voiders! Separates:
      - Breastplate+gorget+backplate vs L/R pauldrons along clean armhole planes (`|x| = 0.215 * dx`)
      - Pauldron vs Rerebrace vs Winged Couter vs Vambrace along perpendicular arm-axis seam planes
      - Breastplate+backplate vs Fauld+Gothic Culet along clean waist seam (`z = mn_z + 0.37 * dz`)
      - Fauld vs L/R Front Hinged Tassets (`y < cy + 0.04, |x| > 0.075 * dx, z = mn_z + 0.25 * dz`)
    """
    mn, mx = bbox[0], bbox[1]
    span = mx - mn
    ctr = 0.5 * (mn + mx)
    cx, cy = float(ctr[0]), float(ctr[1])
    dx, dz = float(span[0]), float(span[2])

    bm = bmesh.new()
    bm.from_mesh(lo_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 1) Armhole planes separating breastplate/backplate from L/R overhanging pauldrons (strictly above waist `z > mn[2]+0.44*dz`
    #    and outboard at `0.228 * dx` with gentle `0.06` tilt so the cut NEVER slices into the curved outer breastplate
    #    chest wall — eliminates the left-chest staircase bite in `open_armet_front.png` & `stage1_p01_torso.png`, `M4.7 #6`!)
    z_arm_lo = float(mn[2]) + 0.44 * dz
    for sgn in (1.0, -1.0):
        px = cx + sgn * 0.228 * dx
        sub = [f for f in bm.faces if float(f.calc_center_median().z) > z_arm_lo and (float(f.calc_center_median().x) - cx) * sgn > 0.18 * dx]
        _bisect_and_split_plane(bm, sub, Vector((px, cy, float(ctr[2]))), Vector((sgn, -0.04, 0.06)))

    # 2) Clean perpendicular arm-axis cuts per side: pauldron<->rerebrace (`0.36`), rerebrace<->couter (`0.60`),
    #    and couter<->vambrace (`0.78`, strictly clean single cuts avoiding elbow strap shredding!)
    #    Measured arm axis from shoulder `(cx ± 0.22*dx, cy, mn_z + 0.72*dz)` -> wrist `(cx ± 0.48*dx, cy, mn_z + 0.30*dz)`
    for sgn in (1.0, -1.0):
        p_sh = Vector((cx + sgn * 0.22 * dx, cy, float(mn[2]) + 0.72 * dz))
        p_wr = Vector((cx + sgn * 0.48 * dx, cy, float(mn[2]) + 0.30 * dz))
        ax_a = p_wr - p_sh
        n_a = ax_a.normalized()
        for t_cut in (0.36, 0.56, 0.76):
            p_c = p_sh + ax_a * t_cut
            sub_a = [
                f for f in bm.faces
                if (float(f.calc_center_median().x) - cx) * sgn > 0.215 * dx
                and float(f.calc_center_median().z) > float(mn[2]) + 0.24 * dz
            ]
            _bisect_and_split_plane(bm, sub_a, p_c, n_a)

    # 3) Clean horizontal waist seam separating upper breastplate+backplate from multi-lame fauld+Gothic rear culet
    z_waist = float(mn[2]) + 0.38 * dz
    sub_w = [f for f in bm.faces if abs(float(f.calc_center_median().x) - cx) < 0.23 * dx]
    _bisect_and_split_plane(bm, sub_w, Vector((cx, cy, z_waist)), Vector((0.0, 0.0, 1.0)))

    # 4) Clean front thigh tasset hinge seam (strictly anterior `y < cy + 0.05`, lateral `|x| > 0.06 * dx`)
    z_tass = float(mn[2]) + 0.26 * dz
    for sgn in (1.0, -1.0):
        sub_t = [
            f for f in bm.faces
            if float(f.calc_center_median().y) < cy + 0.06
            and (float(f.calc_center_median().x) - cx) * sgn > 0.055 * dx
            and abs(float(f.calc_center_median().x) - cx) < 0.24 * dx
            and float(f.calc_center_median().z) < z_waist - 0.02
        ]
        _bisect_and_split_plane(bm, sub_t, Vector((cx + sgn * 0.14 * dx, cy - 0.10, z_tass)), Vector((0.0, 0.0, 1.0)))

    # Drop tiny `< 14`-face slivers created right on cut intersections
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    vis = set()
    scrap = []
    for f in bm.faces:
        if f.index in vis:
            continue
        st, cp = [f], []
        vis.add(f.index)
        while st:
            u = st.pop()
            cp.append(u)
            for e in u.edges:
                for nb in e.link_faces:
                    if nb.index not in vis:
                        vis.add(nb.index)
                        st.append(nb)
        if len(cp) < 14:
            c_cp = sum((f2.calc_center_median() for f2 in cp), Vector()) / float(max(len(cp), 1))
            if not (float(c_cp.y) < cy - 0.05 and abs(float(c_cp.x) - cx) < 0.23 * dx):
                scrap.extend(cp)
    if scrap:
        bmesh.ops.delete(bm, geom=scrap, context='FACES')
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context='VERTS')

    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    bm.to_mesh(lo_obj.data)
    bm.free()
    lo_obj.data.polygons.foreach_set('use_smooth', [True] * len(lo_obj.data.polygons))
    lo_obj.data.update()


def _split_p01_legs_plates_pre_bake(lo_obj: bpy.types.Object, bbox: np.ndarray) -> None:
    """Physically disconnect `p01_legs` cuisses, winged poleyns, greaves, and donor mail groin skirt BEFORE UV/bake!"""
    mn, mx = bbox[0], bbox[1]
    span = mx - mn
    ctr = 0.5 * (mn + mx)
    cx, cy = float(ctr[0]), float(ctr[1])
    dx, dz = float(span[0]), float(span[2])

    bm = bmesh.new()
    bm.from_mesh(lo_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Clean horizontal knee poleyn top & bottom seam planes (`z = mn_z + 0.56*dz` and `mn_z + 0.42*dz`) per leg
    z_kn_hi = float(mn[2]) + 0.56 * dz
    z_kn_lo = float(mn[2]) + 0.42 * dz
    for z_c in (z_kn_hi, z_kn_lo):
        _bisect_and_split_plane(bm, list(bm.faces), Vector((cx, cy, z_c)), Vector((0.0, 0.0, 1.0)))

    # Clean vertical center-groin separation planes (`|x - cx| = 0.14 * dx` in upper groin `z > mn_z + 0.66 * dz`)
    # keeping the authentic donor sculpted chainmail groin skirt cleanly decoupled from rigid thigh cuisses!
    z_gr_lo = float(mn[2]) + 0.68 * dz
    for sgn in (1.0, -1.0):
        sub_g = [f for f in bm.faces if float(f.calc_center_median().z) > z_gr_lo and (float(f.calc_center_median().x) - cx) * sgn > 0.02 * dx]
        _bisect_and_split_plane(bm, sub_g, Vector((cx + sgn * 0.145 * dx, cy, z_gr_lo + 0.10)), Vector((sgn, 0.0, 0.0)))

    bm.faces.ensure_lookup_table()
    bm.faces.index_update()
    vis = set()
    scrap = []
    for f in bm.faces:
        if f.index in vis:
            continue
        st, cp = [f], []
        vis.add(f.index)
        while st:
            u = st.pop()
            cp.append(u)
            for e in u.edges:
                for nb in e.link_faces:
                    if nb.index not in vis:
                        vis.add(nb.index)
                        st.append(nb)
        if len(cp) < 14:
            c_cp = sum((f2.calc_center_median() for f2 in cp), Vector()) / float(max(len(cp), 1))
            if not (float(c_cp.y) < cy - 0.05 and abs(float(c_cp.x) - cx) < 0.23 * dx):
                scrap.extend(cp)
    if scrap:
        bmesh.ops.delete(bm, geom=scrap, context='FACES')
        orph = [v for v in bm.verts if not v.link_faces]
        if orph:
            bmesh.ops.delete(bm, geom=orph, context='VERTS')

    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    bm.to_mesh(lo_obj.data)
    bm.free()
    lo_obj.data.polygons.foreach_set('use_smooth', [True] * len(lo_obj.data.polygons))
    lo_obj.data.update()


def _make_clay_mat() -> bpy.types.Material:
    mat = bpy.data.materials.new('_Stage1Clay')
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value = (0.56, 0.56, 0.57, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.52
    bsdf.inputs['Metallic'].default_value = 0.0
    return mat


def _render_isolated_turntable(obj: bpy.types.Object, bbox: np.ndarray, out_f: Path, out_b: Path, *, clay: bool, samples: int = 16, res_w: int = 448, res_h: int = 512) -> None:
    """Render an isolated object at exact `14°` telephoto framing in neutral Cycles studio (Front & Back)."""
    scn = bpy.context.scene
    scn.render.engine = 'CYCLES'
    dt._setup_cycles_bake(samples=samples)
    scn.cycles.samples = samples
    scn.cycles.use_denoising = True
    scn.cycles.max_bounces = 4
    scn.cycles.diffuse_bounces = 2
    scn.cycles.glossy_bounces = 2
    scn.render.resolution_x = res_w
    scn.render.resolution_y = res_h
    scn.render.resolution_percentage = 100
    scn.render.image_settings.file_format = 'PNG'
    scn.view_settings.view_transform = 'AgX'
    scn.view_settings.look = 'None'
    scn.view_settings.exposure = 0.0

    # Clean studio world & 3-point key/fill/rim
    if scn.world is None:
        scn.world = bpy.data.worlds.new('_Stage1World')
    scn.world.use_nodes = True
    wnt = scn.world.node_tree
    bg = wnt.nodes.get('Background')
    if bg:
        bg.inputs['Color'].default_value = (0.14, 0.145, 0.155, 1.0)
        bg.inputs['Strength'].default_value = 0.85

    ctr = 0.5 * (bbox[0] + bbox[1])
    span = bbox[1] - bbox[0]
    rad = max(float(span[0]) * 0.55, float(span[2]) * 0.54, float(span[1]) * 0.55, 0.15)
    cam_dist = (rad / math.tan(math.radians(7.2))) * 1.12

    # Ensure lights & camera exist temporarily
    tmp_objs = []
    cam_d = bpy.data.cameras.new('_S1Cam')
    cam_d.lens = 140.0
    cam_d.sensor_width = 36.0
    cam_o = bpy.data.objects.new('_S1Cam', cam_d)
    bpy.context.collection.objects.link(cam_o)
    scn.camera = cam_o
    tmp_objs.append(cam_o)

    def _add_area(nm, pos, energy, sz):
        ld = bpy.data.lights.new(nm, 'AREA')
        ld.energy = energy * (cam_dist * cam_dist / 16.0)
        ld.size = sz * (cam_dist / 4.0)
        lo = bpy.data.objects.new(nm, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = Vector(pos)
        lo.rotation_euler = (Vector(ctr.tolist()) - lo.location).to_track_quat('-Z', 'Y').to_euler()
        tmp_objs.append(lo)

    _add_area('_S1Key', (ctr[0] - cam_dist * 0.55, ctr[1] - cam_dist * 0.80, ctr[2] + cam_dist * 0.45), 320.0, 2.2)
    _add_area('_S1Fill', (ctr[0] + cam_dist * 0.65, ctr[1] - cam_dist * 0.65, ctr[2] + cam_dist * 0.15), 140.0, 2.8)
    _add_area('_S1BackKey', (ctr[0] + cam_dist * 0.50, ctr[1] + cam_dist * 0.85, ctr[2] + cam_dist * 0.45), 260.0, 2.4)

    saved_mats = list(obj.data.materials)
    saved_idx = [p.material_index for p in obj.data.polygons]
    clay_m = None
    if clay:
        clay_m = _make_clay_mat()
        obj.data.materials.clear()
        obj.data.materials.append(clay_m)
        for p in obj.data.polygons:
            p.material_index = 0

    try:
        for az_deg, out_p in ((0.0, out_f), (180.0, out_b)):
            if out_p is None:
                continue
            az = math.radians(az_deg)
            cam_o.location = Vector((ctr[0] + math.sin(az) * cam_dist, ctr[1] - math.cos(az) * cam_dist, ctr[2]))
            cam_o.rotation_euler = (Vector(ctr.tolist()) - cam_o.location).to_track_quat('-Z', 'Y').to_euler()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            scn.render.filepath = str(out_p)
            bpy.ops.render.render(write_still=True)
    finally:
        if clay:
            obj.data.materials.clear()
            for m in saved_mats:
                obj.data.materials.append(m)
            for p, mi in zip(obj.data.polygons, saved_idx):
                p.material_index = mi
            if clay_m is not None:
                bpy.data.materials.remove(clay_m)
        for o in tmp_objs:
            bpy.data.objects.remove(o, do_unlink=True)


def _stitch_stage1_strip(title: str, panels: list[tuple[str, Path]], out_png: Path, w: int = 420, h: int = 480) -> None:
    pad, hdr = 12, 42
    n = len(panels)
    canvas = Image.new('RGB', (n * w + (n + 1) * pad, h + hdr + pad * 2), (24, 25, 28))
    draw = ImageDraw.Draw(canvas)
    draw.text((pad, 10), title, fill=(235, 238, 245))
    for i, (lbl, pth) in enumerate(panels):
        x0 = pad + i * (w + pad)
        if pth.is_file():
            tmp = out_png.parent / f'_s1fit_{out_png.stem}_{i}.png'
            wb._fit_panel_image(pth, tmp, w, h)
            im = Image.open(tmp).convert('RGB')
            canvas.paste(im, (x0, hdr))
            tmp.unlink(missing_ok=True)
        bar = Image.new('RGB', (w, 22), (18, 19, 22))
        canvas.paste(bar, (x0, hdr))
        draw.text((x0 + 6, hdr + 4), lbl, fill=(230, 235, 242))
    out_png.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_png)


def _piece_catalog(manifest: dict) -> list[dict]:
    wf = manifest['outfits']['wayfarer']['pieces']
    a01 = manifest['outfits']['a01']
    p01 = manifest['outfits']['p01']
    return [
        {'id': 'g01', 'prefix': 'g01', 'glb': wf['g01']['authoritativeHighPolyDonor3D'], 'ref2d': wf['g01']['visualTargetsSetA'][0]['workspaceRel'], 'tris': 14000, 'uv_mode': 'sleeved_torso', 'strip_cavity': True, 'rim_keep_frac': 0.004, 'cage_extrusion': 0.0015, 'max_ray_distance': 0.0048, 'split_fn': None, 'max_islands': 96},
        {'id': 'g02', 'prefix': 'g02', 'glb': wf['g02']['authoritativeHighPolyDonor3D'], 'ref2d': wf['g02']['visualTargetsSetA'][0]['workspaceRel'], 'tris': 12000, 'uv_mode': 'vest', 'strip_cavity': True, 'rim_keep_frac': 0.008, 'split_fn': None},
        {'id': 'g03', 'prefix': 'g03_Twill', 'glb': wf['g03']['authoritativeHighPolyDonor3D'], 'ref2d': wf['g03']['visualTargetsSetA'][0]['workspaceRel'], 'tris': 12000, 'uv_mode': 'legs', 'strip_cavity': True, 'rim_keep_frac': 0.008, 'split_fn': None},
        {'id': 'g04', 'prefix': 'g04_Leather', 'glb': wf['g04']['authoritativeHighPolyDonor3D'], 'ref2d': wf['g04']['visualTargetsSetA'][0]['workspaceRel'], 'tris': 6500, 'uv_mode': 'boot', 'strip_cavity': True, 'rim_keep_frac': 0.022, 'cage_extrusion': 0.0016, 'max_ray_distance': 0.0048, 'split_fn': None, 'max_islands': 96},
        {'id': 'g05', 'prefix': 'g05_CloakWool', 'glb': wf['g05']['authoritativeHighPolyDonor3D'], 'ref2d': wf['g05']['openFrontSetB2D']['workspaceRel'], 'tris': 14500, 'uv_mode': 'cloak', 'strip_cavity': False, 'split_fn': None, 'max_islands': 96},
        {'id': 'a01_torso', 'prefix': 'a01_Torso', 'glb': a01['authoritativeHighPolyDonors3D']['torso'], 'ref2d': a01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 15000, 'uv_mode': 'sleeved_torso', 'strip_cavity': True, 'rim_keep_frac': 0.006, 'split_fn': None},
        {'id': 'a01_legs', 'prefix': 'a01_Legs', 'glb': a01['authoritativeHighPolyDonors3D']['legs'], 'ref2d': a01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 13000, 'uv_mode': 'legs', 'strip_cavity': True, 'rim_keep_frac': 0.008, 'split_fn': None},
        {'id': 'a01_gloves', 'prefix': 'a01_Gloves', 'glb': a01['authoritativeHighPolyDonors3D']['gloves'], 'ref2d': a01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 16000, 'uv_mode': 'glove', 'strip_cavity': False, 'cage_extrusion': 0.0016, 'max_ray_distance': 0.0042, 'split_fn': None},
        {'id': 'a01_boots', 'prefix': 'a01_Boots', 'glb': a01['authoritativeHighPolyDonors3D']['boots'], 'ref2d': a01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 6500, 'uv_mode': 'boot', 'strip_cavity': False, 'cage_extrusion': 0.0016, 'max_ray_distance': 0.0048, 'split_fn': None},
        {'id': 'a01_cowl', 'prefix': 'a01_CowlCloth', 'glb': a01['authoritativeHighPolyDonors3D']['cowl'], 'ref2d': a01['cowlAndRaisedTargets2D'][0]['workspaceRel'], 'tris': 11000, 'uv_mode': 'cowl', 'strip_cavity': False, 'split_fn': None},
        {'id': 'p01_torso', 'prefix': 'p01_Torso', 'glb': p01['authoritativeHighPolyDonors3D']['torso'], 'ref2d': p01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 20000, 'uv_mode': 'sleeved_torso', 'strip_cavity': True, 'rim_keep_frac': 0.026, 'cage_extrusion': 0.0022, 'max_ray_distance': 0.0068, 'use_normal_fb_split': True, 'split_inner_outer_uv': True, 'prefer_angle_based': False, 'split_fn': _split_p01_torso_plates_pre_bake, 'max_islands': 380},
        {'id': 'p01_legs', 'prefix': 'p01_Legs', 'glb': p01['authoritativeHighPolyDonors3D']['legs'], 'ref2d': p01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 19500, 'uv_mode': 'legs', 'strip_cavity': True, 'rim_keep_frac': 0.014, 'cage_extrusion': 0.0060, 'max_ray_distance': 0.0200, 'ao_floor': 0.42, 'dark_miss_ao': False, 'split_fn': _split_p01_legs_plates_pre_bake, 'max_islands': 256},
        {'id': 'p01_gauntlets', 'prefix': 'p01_Gauntlets', 'glb': p01['authoritativeHighPolyDonors3D']['gauntlets'], 'ref2d': p01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 16000, 'uv_mode': 'gauntlet', 'strip_cavity': False, 'cage_extrusion': 0.0016, 'max_ray_distance': 0.0045, 'split_fn': None},
        {'id': 'p01_sabatons', 'prefix': 'p01_Sabatons', 'glb': p01['authoritativeHighPolyDonors3D']['sabatons'], 'ref2d': p01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 7200, 'uv_mode': 'sabaton', 'strip_cavity': True, 'rim_keep_frac': 0.024, 'cage_extrusion': 0.0030, 'max_ray_distance': 0.0095, 'split_fn': None, 'max_islands': 96},
        {'id': 'p01_helm', 'prefix': 'p01_Helm', 'glb': p01['authoritativeHighPolyDonors3D']['helm'], 'ref2d': p01['visualTargetsSetA'][0]['workspaceRel'], 'tris': 16500, 'uv_mode': 'helm', 'strip_cavity': True, 'rim_keep_frac': 0.022, 'cage_extrusion': 0.0014, 'max_ray_distance': 0.0034, 'ao_floor': 0.30, 'dark_miss_ao': True, 'cap_breather_holes': True, 'split_fn': None, 'max_islands': 96},
    ]


def build_stage1_piece(spec: dict, *, render_parity: bool = True, samples: int = 12) -> dict:
    t0 = perf_counter()
    pid = spec['id']
    glb_p = ART_ROOT / spec['glb']['workspaceRel']
    assert_not_forbidden_source(glb_p)
    got_sha = sha256_file(glb_p)
    if got_sha != spec['glb']['sha256']:
        raise RuntimeError(f'SHA-256 mismatch on {pid}: {glb_p} ({got_sha} != {spec["glb"]["sha256"]})')

    pdir = STAGE1_ROOT / pid
    tex_dir = pdir / 'textures'
    rdir = pdir / 'renders'
    pdir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'
    bpy.context.scene.unit_settings.scale_length = 1.0

    # Render unmodified raw 4K donor (`high_obj`) Clay + 4K PBR BEFORE Stage-1 prep if needed for parity strip
    raw_clay_f = rdir / 'raw_clay_front.png'
    raw_pbr_f = rdir / 'raw_pbr_front.png'
    raw_pbr_b = rdir / 'raw_pbr_back.png'
    if render_parity:
        hi_ref, bb_ref = dt.import_raw_donor(glb_p, name=f'_RawAudit_{pid}')
        _render_isolated_turntable(hi_ref, bb_ref, raw_clay_f, None, clay=True, samples=samples)
        _render_isolated_turntable(hi_ref, bb_ref, raw_pbr_f, raw_pbr_b, clay=False, samples=samples)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.context.scene.unit_settings.system = 'METRIC'
        bpy.context.scene.unit_settings.scale_length = 1.0

    lo, maps, cav, uv = dt.prepare_baked_donor_mesh(
        glb_p, tex_dir, spec['prefix'],
        name=pid,
        target_tris=spec['tris'],
        uv_mode=spec['uv_mode'],
        strip_cavity=spec['strip_cavity'],
        rim_keep_frac=float(spec.get('rim_keep_frac', 0.008)),
        res=2048,
        min_uv_fill=0.20,
        max_uv_islands=spec.get('max_islands'),
        pre_bake_split_fn=spec['split_fn'],
        cage_extrusion=spec.get('cage_extrusion'),
        max_ray_distance=spec.get('max_ray_distance'),
        use_normal_fb_split=bool(spec.get('use_normal_fb_split', False)),
        split_inner_outer_uv=spec.get('split_inner_outer_uv'),
        prefer_angle_based=bool(spec.get('prefer_angle_based', False)),
        ao_floor=spec.get('ao_floor', 0.58),
        dark_miss_ao=bool(spec.get('dark_miss_ao', False)),
        cap_breather_holes=bool(spec.get('cap_breather_holes', False)),
    )
    if not uv['passed']:
        raise RuntimeError(f'Stage-1 UV audit FAILED on {pid}: {uv}')

    # Assign clean baked 2K PBR shader directly onto cached Stage-1 object
    pbr_mat = wb._make_garment_pbr_mat(
        f'MI_{spec["prefix"]}_Stage1',
        base_color=Path(maps['baseColor']),
        normal_gl=Path(maps['normalGL']),
        orm=Path(maps['orm']),
    )
    lo.data.materials.clear()
    lo.data.materials.append(pbr_mat)
    for poly in lo.data.polygons:
        poly.material_index = 0

    blend_p = pdir / f'{pid}_stage1.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))

    strip_p = STAGE1_ROOT / 'parity_strips' / f'stage1_{pid}.png'
    if render_parity:
        pts_lo = np.array([v.co[:] for v in lo.data.vertices], dtype=np.float64)
        bb_lo = np.vstack((pts_lo.min(axis=0), pts_lo.max(axis=0)))
        s1_clay_f = rdir / 's1_clay_front.png'
        s1_pbr_f = rdir / 's1_pbr_front.png'
        s1_pbr_b = rdir / 's1_pbr_back.png'
        _render_isolated_turntable(lo, bb_lo, s1_clay_f, None, clay=True, samples=samples)
        _render_isolated_turntable(lo, bb_lo, s1_pbr_f, s1_pbr_b, clay=False, samples=samples)
        _stitch_stage1_strip(
            f'STAGE-1 0.0mm RAW DONOR 1:1 PARITY — {pid} ({len(lo.data.polygons)} tris, uv={uv["islandCount"]}/{uv["maxAllowedIslands"]} isls, fill={uv["effectiveFill"]}, PASS)',
            [
                ('2D Target', ART_ROOT / spec['ref2d']),
                ('Raw 4K Donor Clay', raw_clay_f),
                ('Stage-1 Clay (0.0mm)', s1_clay_f),
                ('Raw 4K Donor PBR Front', raw_pbr_f),
                ('Stage-1 2K S2A Front', s1_pbr_f),
                ('Raw 4K Donor PBR Back', raw_pbr_b),
                ('Stage-1 2K S2A Back', s1_pbr_b),
            ],
            strip_p,
        )

    return {
        'id': pid,
        'prefix': spec['prefix'],
        'donorGlb': glb_p.as_posix(),
        'donorSha256': got_sha,
        'stage1Blend': blend_p.as_posix(),
        'tris': len(lo.data.polygons),
        'cavity': cav,
        'uvAudit': uv,
        'maps': maps,
        'parityStrip': strip_p.as_posix() if render_parity else None,
        'sec': round(perf_counter() - t0, 1),
    }


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description='Build clean Stage-1 0.0 mm S2A donor cache & 1:1 Visual Parity Strips.')
    ap.add_argument('--only', nargs='*', default=None, help='Optional subset of piece IDs (default: all 15)')
    ap.add_argument('--samples', type=int, default=12)
    ap.add_argument('--no-parity', action='store_true')
    args = ap.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])

    manifest = load_wardrobe_manifest()
    catalog = _piece_catalog(manifest)
    if args.only:
        sel = set(args.only)
        catalog = [c for c in catalog if c['id'] in sel]

    STAGE1_ROOT.mkdir(parents=True, exist_ok=True)
    rec_p = STAGE1_ROOT / 'stage1_receipt.json'
    receipt = json.loads(rec_p.read_text(encoding='utf-8')) if rec_p.is_file() else {'pieces': {}}
    for idx, spec in enumerate(catalog, 1):
        print(f'=== [{idx}/{len(catalog)}] STAGE-1 TRANSFER & 1:1 PARITY: {spec["id"]} ===', flush=True)
        receipt['pieces'][spec['id']] = build_stage1_piece(spec, render_parity=(not args.no_parity), samples=args.samples)
        rec_p.write_text(json.dumps(receipt, indent=2) + '\n', encoding='utf-8')

    print(f'Stage-1 clean cache complete ({len(catalog)} pieces) -> {rec_p}', flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
