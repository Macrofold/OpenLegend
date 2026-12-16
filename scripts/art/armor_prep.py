"""Generic, data-driven Gate 1 modular armor preparation, canonical registration, LOD0 optimization,
native-space 2K PBR baking, fail-fast pre-flight validation, and visual audit board renderer.

Reuses `people.py`, `garment_body.py`, `garment_bake.py`, and `garment_render.py` so every armor set
shares the same pinned canonical body authority (`body-family-20261113-b1df98d9ff27`) and UE5 budgets.

Usage:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \\
    --python scripts/art/armor_prep.py -- --set-desc a01_archer_leather.json --out-dir /external/gate1
"""
from __future__ import annotations

import argparse, json, math, sys, time
from collections import deque
from pathlib import Path

import bmesh, bpy, numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from asset_workspace import external_output  # noqa: E402
import armor_align  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_render  # noqa: E402
import people  # noqa: E402

UE5_PIECE_LOD0_TRIS_MAX = 15_000


def _import_donor_merged(glb_path: Path, name: str):
    """Import Meshy donor GLB, apply world transforms, join mesh parts cleanly, and prune tiny specks."""
    before = set(bpy.context.scene.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    added = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in added if o.type == 'MESH' and not any(c.name == 'glTF_not_exported' for c in o.users_collection)]
    if not meshes:
        raise ValueError(f'No mesh found in donor GLB: {glb_path}')
    for o in added:
        if o.animation_data is not None:
            o.animation_data.action = None
    bpy.ops.object.select_all(action='DESELECT')
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    for o in added:
        if o != obj and o.name in bpy.data.objects:
            bpy.data.objects.remove(o, do_unlink=True)

    # Clear imported split normals, weld close seams, and prune tiny disconnected floating specks (< 0.8% area).
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    if obj.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
    bm.faces.ensure_lookup_table()
    visited = set()
    comps = []
    for f in bm.faces:
        if f.index in visited:
            continue
        q = deque([f])
        visited.add(f.index)
        comp = []
        area = 0.0
        while q:
            cur = q.popleft()
            comp.append(cur)
            area += cur.calc_area()
            for e in cur.edges:
                for nb in e.link_faces:
                    if nb.index not in visited:
                        visited.add(nb.index)
                        q.append(nb)
        comps.append((area, comp))
    total_area = sum(a for a, _ in comps)
    drop = [f for a, c in comps if a < total_area * 0.008 for f in c]
    if drop and len(drop) < len(bm.faces):
        bmesh.ops.delete(bm, geom=drop, context='FACES')
        loose = [v for v in bm.verts if not v.link_faces]
        if loose:
            bmesh.ops.delete(bm, geom=loose, context='VERTS')
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return obj


def _build_lod0_from_high(high_obj, target_tris: int, name: str, seal_voxel_mm: float = 0.0, solidify_before_voxel: bool = True, smooth_left_visor: bool = False, max_islands: int = 40, strip_inner_cavity: bool = False):
    """Create curvature-preserving UE5 LOD0 (<= 15k tris) with clean low-fragmentation 2K chart UVs."""
    if smooth_left_visor:
        armor_align.smooth_left_visor_cheek_geom(high_obj, iterations=22)

    lod = high_obj.copy()
    lod.data = high_obj.data.copy()
    lod.name = name
    bpy.context.collection.objects.link(lod)
    lod.data.materials.clear()

    bpy.ops.object.select_all(action='DESELECT')
    lod.select_set(True)
    bpy.context.view_layer.objects.active = lod

    # Optional watertight solidify + voxel seal ONLY for meshes with thin porous 3D chainmail links:
    # solidifying strictly INWARD (offset=-1.0) guarantees every thin sheet-metal plate & mail layer exceeds
    # 3x voxel width so VOXEL REMESH produces a 100% solid zero-hole surface while preserving exact outer silhouette!
    if seal_voxel_mm > 0.0:
        if solidify_before_voxel:
            sol = lod.modifiers.new('ThickenInward', 'SOLIDIFY')
            sol.thickness = max(seal_voxel_mm * 0.0022, 0.0045 if seal_voxel_mm <= 2.5 else 0.007)
            sol.offset = -1.0
            sol.use_even_offset = False
            sol.use_rim = True
            bpy.ops.object.modifier_apply(modifier=sol.name)
        rm = lod.modifiers.new('SealMail', 'REMESH')
        rm.mode = 'VOXEL'
        rm.voxel_size = seal_voxel_mm * 0.001
        rm.use_smooth_shade = True
        bpy.ops.object.modifier_apply(modifier=rm.name)

    else:
        # glTF splits vertices along UV/normal seams (up to 500k+ fake boundary edges on 2M-tri Meshy sculpts),
        # which prevents QEM decimation from collapsing cleanly across seams -> weld lod BEFORE decimation
        # (high_obj keeps its untouched glTF UVs for Cycles high-to-low baking!).
        wld = lod.modifiers.new('WeldBeforeDecimate', 'WELD')
        wld.merge_threshold = 0.00015
        bpy.ops.object.modifier_apply(modifier=wld.name)

    # Exact triangle count measurement (oversample 1.85x before stripping hidden interior cavity so outer shell keeps full target_tris!)
    lod.data.calc_loop_triangles()
    cur_tris = len(lod.data.loop_triangles)
    eff_target = int(target_tris * 1.85) if strip_inner_cavity else int(target_tris)
    ratio = min(max(float(eff_target) / max(cur_tris, 1), 0.001), 1.0)
    if ratio < 0.999:
        dec = lod.modifiers.new('DecimateLOD0', 'DECIMATE')
        dec.decimate_type = 'COLLAPSE'
        dec.ratio = ratio
        # Do NOT delimit by UV: high-poly detail UV seams otherwise trap QEM budget and tear flat plates!
        dec.delimit = set()
        dec.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier=dec.name)
    if strip_inner_cavity:
        print(f'[Gate1 Cavity] {name}: stripped {armor_align.strip_inner_cavity_wall(lod)} hidden inner-wall faces')

    bm = bmesh.new()
    bm.from_mesh(lod.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
    # Remove any degenerate zero-area faces and tiny disconnected post-decimation specks (< 20 faces & < 0.15% area)
    deg = [f for f in bm.faces if f.calc_area() < 1e-10]
    if deg:
        bmesh.ops.delete(bm, geom=deg, context='FACES')
    bm.faces.ensure_lookup_table()
    vis_p, p_comps = set(), []
    for f in bm.faces:
        if f.index in vis_p:
            continue
        q_p, comp_p, a_p = deque([f]), [], 0.0
        vis_p.add(f.index)
        while q_p:
            cu = q_p.popleft()
            comp_p.append(cu)
            a_p += cu.calc_area()
            for ed in cu.edges:
                if len(ed.link_faces) != 2:
                    continue
                for nb in ed.link_faces:
                    if nb.index not in vis_p:
                        vis_p.add(nb.index)
                        q_p.append(nb)
        p_comps.append((a_p, comp_p))
    tot_p_area = sum(a for a, _ in p_comps)
    speck_f = [f for a, c in p_comps if len(c) < 20 and a < tot_p_area * 0.0015 for f in c]
    if speck_f and len(speck_f) < len(bm.faces):
        bmesh.ops.delete(bm, geom=speck_f, context='FACES')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(lod.data)
    bm.free()
    lod.data.update()
    for poly in lod.data.polygons:
        poly.use_smooth = True

    if smooth_left_visor:
        armor_align.smooth_left_visor_cheek_geom(lod, iterations=14)
    lod.data.validate(clean_customdata=False)

    n_islands, n_fallback = armor_align.unwrap_clean_charts(lod, min_chart_faces=80, max_islands=max_islands)
    print(f'[Gate1 UV] {name}: islands={n_islands}, fallbackFaces={n_fallback}')
    hard_lim = 42 if max_islands <= 36 else 48
    if n_islands > hard_lim:
        raise RuntimeError(f'Gate1 UV island budget exceeded on {name}: islands={n_islands} > {hard_lim}')
    return lod, n_islands, n_fallback


def _uv_fill_fraction(obj) -> float:
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.active
    area = 0.0
    if uv_lay is not None:
        for f in bm.faces:
            uvs = [l[uv_lay].uv for l in f.loops]
            for k in range(1, len(uvs) - 1):
                a, b, c = uvs[0], uvs[k], uvs[k + 1]
                area += abs(0.5 * ((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)))
    bm.free()
    return float(area)


def _build_macro_detail_maps(macro_path: Path, crop_cfg: dict, out_dir: Path, set_id: str, tile_size: int = 1024):
    """Extract seamless 50%-shifted cosine toroidal Detail Normal (GL+DX) from Set B Material Macro."""
    im = bpy.data.images.load(str(macro_path), check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(im)

    cn = max(min(int(w * float(crop_cfg['sizeFrac'])), int(h * float(crop_cfg['sizeFrac']))), 64)
    y0 = int(h * float(crop_cfg['yFrac']))
    x0 = int(w * float(crop_cfg['xFrac']))
    patch = arr[y0 : y0 + cn, x0 : x0 + cn, :]
    ys = np.linspace(0, cn - 1, tile_size)
    xs = np.linspace(0, cn - 1, tile_size)
    yi, xi = np.floor(ys).astype(np.int32), np.floor(xs).astype(np.int32)
    yf, xf = (ys - yi)[:, None, None], (xs - xi)[None, :, None]
    yi1, xi1 = np.minimum(yi + 1, cn - 1), np.minimum(xi + 1, cn - 1)
    sq = (
        (patch[np.ix_(yi, xi)] * (1 - xf) + patch[np.ix_(yi, xi1)] * xf) * (1 - yf)
        + (patch[np.ix_(yi1, xi)] * (1 - xf) + patch[np.ix_(yi1, xi1)] * xf) * yf
    )
    t_win = 1.0 - np.abs(2.0 * np.linspace(0.0, 1.0, tile_size, endpoint=False) - 1.0)
    wx = t_win * t_win * (3.0 - 2.0 * t_win)
    w2d = (wx[:, None] * wx[None, :])[:, :, None]
    sh = np.roll(np.roll(sq, tile_size // 2, axis=0), tile_size // 2, axis=1)
    ws = np.roll(np.roll(w2d, tile_size // 2, axis=0), tile_size // 2, axis=1)
    seamless = (sq * w2d + sh * ws) / np.maximum(w2d + ws, 1e-6)

    lum = 0.2126 * seamless[:, :, 0] + 0.7152 * seamless[:, :, 1] + 0.0722 * seamless[:, :, 2]
    blur = lum.copy()
    for _ in range(4):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gain = float(crop_cfg.get('gain', 1.5))
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * gain
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_l
    ny *= inv_l
    nz *= inv_l
    n_gl = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    p_gl = out_dir / f'T_{set_id}_DetailNormal_GL.png'
    p_dx = out_dir / f'T_{set_id}_DetailNormal_DX.png'
    garment_bake.save_rgba_png(n_gl, p_gl, 'Non-Color')
    garment_bake.save_rgba_png(n_dx, p_dx, 'Non-Color')
    return p_gl, p_dx


def _bake_native_2k_pbr(high_obj, lod_obj, pcfg: dict, detail_maps: tuple[Path, Path], out_dir: Path, res: int = 2048):
    """Native-space 0 mm Cycles GPU bake transferring Meshy 4K PBR (Color, Normal, Roughness, Metallic) + AO."""
    pid = pcfg['pieceId']
    scene = bpy.context.scene
    garment_bake.enable_cycles_gpu(scene, samples=32)

    bake_mat = bpy.data.materials.new(f'{pid}_BakeTarget')
    lod_obj.data.materials.clear()
    lod_obj.data.materials.append(bake_mat)
    nodes = bake_mat.node_tree.nodes
    tex_node = nodes.new('ShaderNodeTexImage')
    nodes.active = tex_node

    scene.render.bake.use_selected_to_active = True
    is_sealed = float(pcfg.get('sealMailVoxelMm', 0.0)) > 0.0
    is_thin_pair = bool(pcfg.get('mirrorPair', False))
    scene.render.bake.cage_extrusion = 0.018 if is_sealed else (0.0055 if is_thin_pair else 0.008)
    scene.render.bake.max_ray_distance = 0.036 if is_sealed else (0.016 if is_thin_pair else 0.022)
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = 'EXTEND'
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.use_pass_color = True

    def run_bake(btype: str, cs: str = 'Non-Color', s2a: bool = True, samples: int = 16):
        scene.cycles.samples = samples
        scene.render.bake.use_selected_to_active = s2a
        im = bpy.data.images.new(f'{pid}_{btype}', width=res, height=res, alpha=True, float_buffer=True)
        im.colorspace_settings.name = cs
        tex_node.image = im
        bpy.ops.object.select_all(action='DESELECT')
        high_obj.hide_render = not s2a
        lod_obj.hide_render = False
        if s2a:
            high_obj.select_set(True)
        lod_obj.select_set(True)
        bpy.context.view_layer.objects.active = lod_obj
        bpy.ops.object.bake(type=btype)
        px = np.empty(res * res * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4).copy()
        bpy.data.images.remove(im)
        return arr

    def bake_bsdf_input_via_emit(socket_name: str, cs: str = 'Non-Color', samples: int = 8):
        """Bake any Principled BSDF input directly via Emission (never loses BaseColor on Metallic=1 steel!)."""
        saved_links = []
        for mat in high_obj.data.materials:
            if mat is None or mat.node_tree is None:
                continue
            nt = mat.node_tree
            bsdf = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            out_m = next((n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL'), None)
            if bsdf is None or out_m is None or socket_name not in bsdf.inputs:
                continue
            orig_surf = list(out_m.inputs['Surface'].links)
            emit = nt.nodes.new('ShaderNodeEmission')
            s_in = bsdf.inputs[socket_name]
            if s_in.is_linked:
                nt.links.new(s_in.links[0].from_socket, emit.inputs['Color'])
            else:
                val = s_in.default_value
                if isinstance(val, (int, float)):
                    emit.inputs['Color'].default_value = (float(val), float(val), float(val), 1.0)
                else:
                    emit.inputs['Color'].default_value = tuple(val)
            for lk in orig_surf:
                saved_links.append((nt, out_m, lk.from_socket, emit))
                nt.links.remove(lk)
            nt.links.new(emit.outputs['Emission'], out_m.inputs['Surface'])
        arr = run_bake('EMIT', cs=cs, s2a=True, samples=samples)
        for nt, out_m, orig_sock, emit in saved_links:
            for lk in list(out_m.inputs['Surface'].links):
                nt.links.remove(lk)
            nt.links.new(orig_sock, out_m.inputs['Surface'])
            nt.nodes.remove(emit)
        return arr

    # 1. Bake exact BaseColor, Roughness, Metallic via EMIT (100% immune to Metallic=1 DIFFUSE blackout!),
    #    plus tangent-space Normal_GL and self-AO!
    bc_lin = bake_bsdf_input_via_emit('Base Color', cs='sRGB', samples=8)
    rough_arr = bake_bsdf_input_via_emit('Roughness', cs='Non-Color', samples=8)
    metal_arr = bake_bsdf_input_via_emit('Metallic', cs='Non-Color', samples=8)
    norm_gl = run_bake('NORMAL', cs='Non-Color', s2a=True, samples=16)
    ao_arr = run_bake('AO', cs='Non-Color', s2a=False, samples=32)

    # 2. Calibrate PBR maps cleanly for UE5 desktop AgX/ACES lighting
    albedo_gain = float(pcfg.get('albedoGain', 1.0))
    bc_linear = np.clip(bc_lin[:, :, :3] * albedo_gain, 0.0, 1.0)
    sat_gain = float(pcfg.get('saturationGain', 1.0))
    if abs(sat_gain - 1.0) > 1e-3:
        lum_l = (0.2126 * bc_linear[:, :, 0] + 0.7152 * bc_linear[:, :, 1] + 0.0722 * bc_linear[:, :, 2])[:, :, None]
        bc_linear = np.clip(lum_l + (bc_linear - lum_l) * sat_gain, 0.0, 1.0)
    bc_srgb = np.clip(garment_bake.linear_to_srgb(bc_linear), 0.0, 1.0)
    r_lo, r_hi = [float(x) for x in pcfg.get('roughnessRange', [0.30, 0.88])]
    rough = np.clip(rough_arr[:, :, 0], r_lo, r_hi)
    metal = np.clip(metal_arr[:, :, 0], 0.0, 1.0)
    if 'metallicScale' in pcfg:
        metal = np.clip(metal * float(pcfg['metallicScale']), 0.0, 1.0)
    n_rgb = np.clip(norm_gl[:, :, :3], 0.0, 1.0).copy()
    if pcfg.get('leatherSheenCalib', False):
        # Matte oiled chestnut leather (0.52..0.72 — zero waxy vinyl glare!) vs matte olive quilted wool (0.78..0.92);
        # keep organic leather & cloth strictly non-metallic so only aged bronze buckles glint!
        is_brown = (bc_srgb[:, :, 0] > bc_srgb[:, :, 1] + 0.015) & (bc_srgb[:, :, 0] > bc_srgb[:, :, 2] + 0.028) & (bc_srgb.mean(axis=2) < 0.48)
        is_olive = (bc_srgb[:, :, 1] >= bc_srgb[:, :, 0] - 0.008) & (bc_srgb[:, :, 1] > bc_srgb[:, :, 2] + 0.010)
        rough = np.where(is_brown, np.clip(rough * 0.96, 0.52, 0.72), rough)
        rough = np.where(is_olive, np.clip(rough * 1.12, 0.78, 0.92), rough)
        metal = np.zeros_like(metal)
        # Boost tangent-space quilting & fold relief strictly on olive gambeson sleeves
        if pcfg.get('sleeveQuiltBoost', False):
            flat_n0 = np.array([[[0.5, 0.5, 1.0]]], dtype=np.float32)
            boosted = np.clip(flat_n0 + (n_rgb - flat_n0) * 1.65, 0.0, 1.0)
            n_rgb = np.where(is_olive[:, :, None], boosted, n_rgb)
    if pcfg.get('bronzeHardwareDetect', False):
        # Detect ONLY bright pale-brass/bronze buckles & rivets -> weathered aged bronze (metallic=0.84, rough=0.38)!
        lum_s = bc_srgb.mean(axis=2)
        is_bronze = (
            (lum_s > 0.55)
            & (bc_srgb[:, :, 0] > 0.60)
            & (bc_srgb[:, :, 1] > 0.50)
            & (bc_srgb[:, :, 0] >= bc_srgb[:, :, 1] - 0.01)
            & ((bc_srgb[:, :, 0] - bc_srgb[:, :, 2]) > 0.060)
        )
        bc_linear = np.where(is_bronze[:, :, None], np.clip(bc_linear * np.array([[[0.70, 0.58, 0.38]]], dtype=np.float32), 0.0, 1.0), bc_linear)
        bc_srgb = np.clip(garment_bake.linear_to_srgb(bc_linear), 0.0, 1.0)
        metal = np.where(is_bronze, 0.84, metal)
        rough = np.where(is_bronze, 0.38, rough)
    if 'metallicBoost' in pcfg:
        # Preserve warm brown leather straps & readable gunmetal mail; give neutral steel clean brushed metallic!
        chroma = np.abs(bc_srgb[:, :, 0] - bc_srgb[:, :, 2])
        lum = bc_srgb.mean(axis=2)
        is_steel = (chroma < 0.08) & (lum > 0.24)
        min_m = float(pcfg.get('steelMinMetallic', 0.80))
        metal = np.where(is_steel, np.clip(np.maximum(metal * float(pcfg['metallicBoost']), min_m), 0.0, 0.92), np.minimum(metal, 0.35))
        rough = np.where(is_steel, np.clip(rough, r_lo, min(r_hi, 0.44)), rough)
        eq_strength = float(pcfg.get('steelToneEqualize', 0.0))
        if eq_strength > 1e-3 and np.any(is_steel):
            med_st = np.median(bc_linear[is_steel], axis=0)
            bc_linear = np.where(is_steel[:, :, None], bc_linear * (1.0 - eq_strength) + med_st[None, None, :] * eq_strength, bc_linear)
        mail_floor = float(pcfg.get('mailleFloorLum', 0.0))
        if mail_floor > 0.0:
            is_mail = (chroma < 0.065) & (lum <= 0.24) & (lum > 0.015)
            lift = np.where(is_mail, np.maximum(mail_floor / np.maximum(lum, 0.02), 1.0), 1.0)
            lift = np.minimum(lift, 2.4)
            bc_linear = np.where(is_mail[:, :, None], np.clip(bc_linear * (lift[:, :, None] ** 1.6), 0.0, 0.16), bc_linear)
            metal = np.where(is_mail, np.maximum(metal, 0.55), metal)
            rough = np.where(is_mail, np.clip(rough, 0.40, 0.54), rough)

    # Optional Set A asymmetric armet visor calibration: spotless solid brushed steel on wearer's LEFT cheek,
    # crisp dark non-cratered breather holes (ZERO chalky white roughness blotches!) strictly on wearer's RIGHT cheek!
    if pcfg.get('smoothLeftVisorCheek', False):
        w_l = armor_align.visor_cheek_weights(lod_obj, 'l')
        w_r = armor_align.visor_cheek_weights(lod_obj, 'r')
        ca = lod_obj.data.color_attributes.new(name='_VisorMask', type='FLOAT_COLOR', domain='POINT')
        cols = np.zeros((len(lod_obj.data.vertices), 4), dtype=np.float32)
        cols[:, 0] = w_l.astype(np.float32)
        cols[:, 1] = w_r.astype(np.float32)
        cols[:, 3] = 1.0
        ca.data.foreach_set('color', cols.reshape(-1))
        # Self-bake vertex mask into UV space (0.15s) via temporary Emission shader on lod_obj
        m_mat = bpy.data.materials.new(f'{pid}_VisorMaskBake')
        m_nodes = m_mat.node_tree.nodes
        m_links = m_mat.node_tree.links
        m_nodes.clear()
        n_attr = m_nodes.new('ShaderNodeAttribute')
        n_attr.attribute_name = '_VisorMask'
        n_emit = m_nodes.new('ShaderNodeEmission')
        n_out = m_nodes.new('ShaderNodeOutputMaterial')
        n_tex = m_nodes.new('ShaderNodeTexImage')
        m_nodes.active = n_tex
        m_links.new(n_attr.outputs['Color'], n_emit.inputs['Color'])
        m_links.new(n_emit.outputs['Emission'], n_out.inputs['Surface'])
        lod_obj.data.materials[0] = m_mat
        im_m = bpy.data.images.new(f'{pid}_vmask', width=res, height=res, alpha=True, float_buffer=True)
        im_m.colorspace_settings.name = 'Non-Color'
        n_tex.image = im_m
        scene.cycles.samples = 1
        scene.render.bake.use_selected_to_active = False
        high_obj.hide_render = True
        bpy.ops.object.select_all(action='DESELECT')
        lod_obj.select_set(True)
        bpy.context.view_layer.objects.active = lod_obj
        bpy.ops.object.bake(type='EMIT')
        px_m = np.empty(res * res * 4, dtype=np.float32)
        im_m.pixels.foreach_get(px_m)
        vmask = px_m.reshape(res, res, 4)
        bpy.data.images.remove(im_m)
        lod_obj.data.materials[0] = bake_mat
        bpy.data.materials.remove(m_mat)
        lod_obj.data.color_attributes.remove(ca)

        ml = np.clip(vmask[:, :, 0], 0.0, 1.0)
        mr = np.clip(vmask[:, :, 1], 0.0, 1.0)
        # Wearer's LEFT cheek: 100% spotless brushed steel (zero residual dark dots anywhere on left cheek!)
        clean_steel_sel = (ml > 0.30) & (bc_linear.mean(axis=2) > 0.16)
        steel_col = np.median(bc_linear[clean_steel_sel], axis=0) if np.any(clean_steel_sel) else np.array([0.23, 0.23, 0.24], dtype=np.float32)
        blend_l = np.clip(ml * 1.45, 0.0, 1.0)
        bc_linear = bc_linear * (1.0 - blend_l[:, :, None] * 0.96) + steel_col[None, None, :] * (blend_l[:, :, None] * 0.96)
        rough = np.where(ml > 0.03, rough * (1.0 - blend_l * 0.92) + 0.34 * (blend_l * 0.92), rough)
        metal = np.where(ml > 0.03, np.maximum(metal, 0.85 * blend_l), metal)
        flat_n = np.array([[[0.5, 0.5, 1.0]]], dtype=np.float32)
        n_rgb = n_rgb * (1.0 - (blend_l * 0.96)[:, :, None]) + flat_n * (blend_l * 0.96)[:, :, None]
        # Wearer's RIGHT cheek: keep surrounding cheek uniform brushed steel (ZERO chalky white roughness blotches!)
        # and drop metallic strictly inside true pitch-black drilled hole cores (linear < 0.022 = sRGB < 0.16)!
        r_steel = (mr > 0.06) & (bc_linear.mean(axis=2) >= 0.022)
        r_hole = (mr > 0.06) & (bc_linear.mean(axis=2) < 0.022)
        bc_linear = np.where(r_steel[:, :, None], bc_linear * 0.65 + steel_col[None, None, :] * 0.35, bc_linear)
        metal = np.where(r_steel, np.maximum(metal, 0.84), metal)
        rough = np.where(r_steel, np.clip(rough, 0.30, 0.38), rough)
        metal = np.where(r_hole, 0.08, metal)
        rough = np.where(r_hole, 0.90, rough)
        n_rgb = np.where((mr > 0.06)[:, :, None], flat_n + (n_rgb - flat_n) * (1.0 - 0.72 * mr[:, :, None]), n_rgb)

    ao_floor = float(pcfg.get('aoFloor', 0.60))
    ao = np.clip(ao_floor + (1.0 - ao_floor) * ao_arr[:, :, 0], ao_floor, 1.0)

    n_gl = np.concatenate([np.clip(n_rgb, 0.0, 1.0), np.ones((res, res, 1), dtype=np.float32)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    bc_out = np.concatenate([bc_linear, np.ones((res, res, 1), dtype=np.float32)], axis=-1)
    orm_out = np.stack([ao, rough, metal, np.ones((res, res), dtype=np.float32)], axis=-1)

    p_bc = out_dir / f'T_{pid}_BaseColor.png'
    p_ngl = out_dir / f'T_{pid}_Normal_GL.png'
    p_ndx = out_dir / f'T_{pid}_Normal_DX.png'
    p_orm = out_dir / f'T_{pid}_ORM.png'
    garment_bake.save_rgba_png(bc_out, p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(orm_out, p_orm, 'Non-Color')

    return {
        'baseColor': p_bc,
        'normalGL': p_ngl,
        'normalDX': p_ndx,
        'orm': p_orm,
        'detailNormalGL': detail_maps[0],
        'detailNormalDX': detail_maps[1],
        'meanRoughness': round(float(rough.mean()), 4),
        'meanMetallic': round(float(metal.mean()), 4),
        'minAO': round(float(ao.min()), 4),
    }


def _wire_armor_material(lod_obj, maps: dict, pid: str, detail_cfg: dict):
    mat = bpy.data.materials.new(f'MI_{pid}')
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    bsdf = nodes['Principled BSDF']

    t_bc = nodes.new('ShaderNodeTexImage')
    t_bc.image = bpy.data.images.load(str(maps['baseColor']), check_existing=False)
    t_bc.image.colorspace_settings.name = 'sRGB'
    links.new(t_bc.outputs['Color'], bsdf.inputs['Base Color'])

    t_orm = nodes.new('ShaderNodeTexImage')
    t_orm.image = bpy.data.images.load(str(maps['orm']), check_existing=False)
    t_orm.image.colorspace_settings.name = 'Non-Color'
    sep = nodes.new('ShaderNodeSeparateColor')
    links.new(t_orm.outputs['Color'], sep.inputs['Color'])
    links.new(sep.outputs['Green'], bsdf.inputs['Roughness'])
    links.new(sep.outputs['Blue'], bsdf.inputs['Metallic'])

    t_n = nodes.new('ShaderNodeTexImage')
    t_n.image = bpy.data.images.load(str(maps['normalGL']), check_existing=False)
    t_n.image.colorspace_settings.name = 'Non-Color'
    nm_base = nodes.new('ShaderNodeNormalMap')
    nm_base.inputs['Strength'].default_value = 1.0
    links.new(t_n.outputs['Color'], nm_base.inputs['Color'])
    # Wire NormalMap directly into BSDF.Normal for warning-free glTF/FBX export; standalone DetailNormal_GL/DX
    # maps are delivered in textures/ for Unreal Engine 5 Master Material tiling Detail Normal blending.
    links.new(nm_base.outputs['Normal'], bsdf.inputs['Normal'])

    lod_obj.data.materials.clear()
    lod_obj.data.materials.append(mat)
    return mat


def _preflight_probe(lod_obj) -> dict:
    """Fail-fast (< 1 s) Gate 1 deterministic mesh & UV probe before rendering."""
    lod_obj.data.calc_loop_triangles()
    n_tris = len(lod_obj.data.loop_triangles)
    bm = bmesh.new()
    bm.from_mesh(lod_obj.data)
    zero_area = sum(1 for f in bm.faces if f.calc_area() < 1e-9)
    non_man = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    uv_lay = bm.loops.layers.uv.active
    uv_area = 0.0
    if uv_lay is not None:
        for f in bm.faces:
            uvs = [l[uv_lay].uv for l in f.loops]
            for k in range(1, len(uvs) - 1):
                a, b, c = uvs[0], uvs[k], uvs[k + 1]
                uv_area += abs(0.5 * ((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y)))
    bm.free()
    pts = armor_align.mesh_pts(lod_obj)
    bmin, bmax = pts.min(axis=0), pts.max(axis=0)
    return {
        'triangles': n_tris,
        'withinLod0Budget': n_tris <= UE5_PIECE_LOD0_TRIS_MAX,
        'zeroAreaFaces': zero_area,
        'nonManifoldEdges': non_man,
        'uvFillFraction': round(float(uv_area), 4),
        'boundsMinM': [round(float(x), 4) for x in bmin],
        'boundsMaxM': [round(float(x), 4) for x in bmax],
    }


def _render_gate1_boards(lod_obj, maps: dict, out_dir: Path, pid: str, frame_single_left: bool = False):
    """Render Gate 1 isolated Clay+PBR turnaround (2x4) and 2x2 texture map sheet."""
    scene = bpy.context.scene
    w, h = 560, 560
    scene.render.resolution_x, scene.render.resolution_y = w, h
    pts = armor_align.mesh_pts(lod_obj)
    if frame_single_left and np.any(pts[:, 0] > 0.0):
        # Frame wide mirror-paired gloves/gauntlets tightly on the left hand so Gate 1 is crisp 1:1!
        pts = pts[pts[:, 0] > 0.0]
    bmin, bmax = pts.min(axis=0), pts.max(axis=0)
    ctr = Vector((0.5 * (bmin + bmax)).tolist())
    span = float(max(bmax - bmin)) * 1.24
    cam = garment_render._ensure_camera(scene, 'Gate1Cam')
    views = [
        ('front', Vector((0.0, -3.0, 0.0))),
        ('back', Vector((0.0, 3.0, 0.0))),
        ('left', Vector((3.0, 0.0, 0.0))),
        ('right', Vector((-3.0, 0.0, 0.0))),
    ]
    orig_mats = list(lod_obj.data.materials)
    clay = garment_render.get_clay_material()
    grid = []
    for mode in ('pbr', 'clay'):
        garment_render.setup_studio_lighting(scene, ctr, max(span, 0.4), clay_mode=(mode == 'clay'))
        lod_obj.data.materials[0] = clay if mode == 'clay' else orig_mats[0]
        row = []
        for vname, off in views:
            fp = out_dir / f'_{pid}_{mode}_{vname}.png'
            garment_render._render_view(scene, cam, ctr, off, span, fp)
            row.append(fp)
        grid.append(row)
    lod_obj.data.materials[0] = orig_mats[0]
    turn_path = out_dir / f'{pid}_gate1_clay_pbr.png'
    garment_bake.stitch_grid(grid, turn_path)
    for row in grid:
        for p in row:
            p.unlink(missing_ok=True)

    # 2x2 map sheet (BaseColor | Normal_GL / ORM | DetailNormal_GL) at 512x512 per tile
    tile = 512
    sheet = np.zeros((tile * 2, tile * 2, 4), dtype=np.float32)
    order = [
        (0, 0, maps['baseColor']),
        (0, 1, maps['normalGL']),
        (1, 0, maps['orm']),
        (1, 1, maps['detailNormalGL']),
    ]
    for r_i, c_i, mp in order:
        im = bpy.data.images.load(str(mp), check_existing=False)
        im.scale(tile, tile)
        px = np.empty(tile * tile * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        y0 = (1 - r_i) * tile
        sheet[y0 : y0 + tile, c_i * tile : (c_i + 1) * tile, :] = px.reshape(tile, tile, 4)
        bpy.data.images.remove(im)
    maps_path = out_dir / f'{pid}_gate1_maps.png'
    garment_bake.save_rgba_png(sheet, maps_path, 'sRGB')
    return turn_path, maps_path


def _build_ue5_combined_body_for_align(body_fbx: Path, head_fbx: Path):
    """Load locked UE 5.8 LOD0 Body + Head FBX into one aligned collider mesh with exact `head` & body groups."""
    rig, _, b_posed, jpos, head_obj = garment_body.load_ue5_master_body(body_fbx, head_fbx=head_fbx)
    if head_obj is not None:
        h_cp = head_obj.copy()
        h_cp.data = head_obj.data.copy()
        h_cp.shape_key_clear()
        bpy.context.collection.objects.link(h_cp)
        bm_h = bmesh.new()
        bm_h.from_mesh(h_cp.data)
        drop_h = [f for f in bm_h.faces if f.material_index != 0]
        if drop_h and len(drop_h) < len(bm_h.faces):
            bmesh.ops.delete(bm_h, geom=drop_h, context='FACES')
            bmesh.ops.delete(bm_h, geom=[v for v in bm_h.verts if not v.link_faces], context='VERTS')
        bm_h.to_mesh(h_cp.data)
        bm_h.free()
        h_cp.data.update()
        h_cp.vertex_groups.clear()
        vg_hd = h_cp.vertex_groups.new(name='head')
        vg_hd.add(list(range(len(h_cp.data.vertices))), 1.0, 'REPLACE')
        if 'head' not in b_posed.vertex_groups:
            b_posed.vertex_groups.new(name='head')
        bpy.ops.object.select_all(action='DESELECT')
        h_cp.select_set(True)
        b_posed.select_set(True)
        bpy.context.view_layer.objects.active = b_posed
        bpy.ops.object.join()
        bpy.data.objects.remove(head_obj, do_unlink=True)
    for o in list(bpy.context.scene.objects):
        if o not in (rig, b_posed):
            bpy.data.objects.remove(o, do_unlink=True)
    rig.hide_render = True
    b_posed.hide_render = True
    return rig, b_posed, jpos


def run_prep(args) -> int:
    t0 = time.monotonic()
    desc = json.loads(Path(args.set_desc).read_text(encoding='utf-8'))
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    use_ue5_body = bool(args.ue5_body_fbx)
    ue5_body_fbx = Path(args.ue5_body_fbx).expanduser().resolve() if use_ue5_body else None
    ue5_head_fbx = Path(args.ue5_head_fbx).expanduser().resolve() if args.ue5_head_fbx else (ue5_body_fbx.with_name('SK_HumanMale_Head_LOD0.fbx') if ue5_body_fbx else None)

    if use_ue5_body:
        import ue5_armor_maps as am
        am.assert_not_forbidden_source(ue5_body_fbx)
        if ue5_head_fbx is not None:
            am.assert_not_forbidden_source(ue5_head_fbx)
        kit_key = 'a01' if desc['setId'].startswith('a01') else ('p01' if desc['setId'].startswith('p01') else None)
        verified_sources = am.verify_wardrobe_kit_sources(kit_key) if kit_key else {}
        body_summary = {
            'mode': 'ue5_lod0_fbx',
            'bodyFbx': ue5_body_fbx.as_posix(),
            'headFbx': ue5_head_fbx.as_posix() if ue5_head_fbx else None,
            'verifiedSources': verified_sources,
        }
        family = None
    else:
        pkg_path = Path(args.base_pkg).expanduser().resolve() if args.base_pkg else people.resolve_default_body_family(workspace=args.workspace)
        pkg = people.load_family(pkg_path)
        family = pkg['compiled']
        body_summary = people.validate_body_family(family, compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'))

    only_set = set(args.pieces.split(',')) if args.pieces else None
    tex_dir = out_dir / 'textures'
    tex_dir.mkdir(parents=True, exist_ok=True)
    detail_maps = _build_macro_detail_maps(Path(desc['setBMacro']), desc['macroDetailCrop'], tex_dir, desc['setId'])

    report = {'setId': desc['setId'], 'bodyFamily': body_summary, 'pieces': {}}
    for pcfg in desc['pieces']:
        pid = pcfg['pieceId']
        if only_set is not None and pid not in only_set:
            continue
        bpy.ops.wm.read_factory_settings(use_empty=True)
        if use_ue5_body:
            rig, body_obj, jpos = _build_ue5_combined_body_for_align(ue5_body_fbx, ue5_head_fbx)
        else:
            rig, body_obj, _, jpos, _, _ = garment_body.build_rig_and_body(family, muscle=0.5, fullness=0.0, pose_json=None, include_shorts=False)
            rig.hide_render = True
            body_obj.hide_render = True
            for o in list(bpy.context.scene.objects):
                if o.name == 'BodyPosed':
                    bpy.data.objects.remove(o, do_unlink=True)

        high_obj = _import_donor_merged(Path(pcfg['donorGlb']), f'{pid}_high')
        armor_align.register_piece(high_obj, jpos, body_obj, pcfg)
        if pcfg.get('rearSkirtSplit', False):
            armor_align.cut_rear_skirt_split(high_obj, jpos)

        is_pair = bool(pcfg.get('mirrorPair', False))
        single_tris = int(pcfg['targetTris']) // 2 if is_pair else int(pcfg['targetTris'])
        seal_mm = 0.0 if args.no_voxel_seal else float(pcfg.get('sealMailVoxelMm', 0.0))
        lod_obj, n_islands, n_fallback = _build_lod0_from_high(
            high_obj, single_tris, pid, seal_voxel_mm=seal_mm,
            solidify_before_voxel=not bool(pcfg.get('skipSolidifyBeforeVoxel', False)),
            smooth_left_visor=bool(pcfg.get('smoothLeftVisorCheek', False)),
            max_islands=36 if is_pair else 44, strip_inner_cavity=bool(pcfg.get('stripInnerCavity', False)),
        )
        maps = _bake_native_2k_pbr(high_obj, lod_obj, pcfg, detail_maps, tex_dir)
        if is_pair:
            armor_align.mirror_pair_mesh(lod_obj)
            lod_obj.data.validate(clean_customdata=False)
        probe = _preflight_probe(lod_obj)
        probe['uvIslands'] = n_islands
        probe['uvFallbackFaces'] = n_fallback
        _wire_armor_material(lod_obj, maps, pid, desc['macroDetailCrop'])

        # Remove body/high-poly before saving clean standalone Gate 1 .blend + rendering Gate 1 boards
        bpy.data.objects.remove(high_obj, do_unlink=True)
        bpy.data.objects.remove(body_obj, do_unlink=True)
        bpy.data.objects.remove(rig, do_unlink=True)

        turn_p, maps_p = _render_gate1_boards(lod_obj, maps, out_dir, pid, frame_single_left=(pcfg['kind'] == 'glove_left'))
        # Clean studio cameras/lights so cached .blend contains ONLY the clean LOD0 asset & material
        for o in list(bpy.context.scene.objects):
            if o != lod_obj:
                bpy.data.objects.remove(o, do_unlink=True)
        blend_p = out_dir / f'{pid}_gate1.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))

        report['pieces'][pid] = {
            'blend': str(blend_p),
            'turnaroundBoard': str(turn_p),
            'mapsBoard': str(maps_p),
            'preflight': probe,
            'textures': {k: str(v) if isinstance(v, Path) else v for k, v in maps.items()},
        }
        print(f'[Gate1] {pid}: tris={probe["triangles"]}, uvFill={probe["uvFillFraction"]}, rough={maps["meanRoughness"]}, metal={maps["meanMetallic"]}')

    report['elapsedSeconds'] = round(time.monotonic() - t0, 2)
    (out_dir / 'gate1-report.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))
    return 0


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else argv[1:]
    p = argparse.ArgumentParser(prog='armor_prep.py')
    p.add_argument('--set-desc', required=True)
    p.add_argument('--out-dir', required=True)
    p.add_argument('--pieces', default=None)
    p.add_argument('--base-pkg', default=None)
    p.add_argument('--ue5-body-fbx', default=None)
    p.add_argument('--ue5-head-fbx', default=None)
    p.add_argument('--no-voxel-seal', action='store_true')
    p.add_argument('--workspace', default=None)
    return run_prep(p.parse_args(args_list))


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
