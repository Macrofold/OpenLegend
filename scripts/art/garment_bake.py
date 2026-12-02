"""Native-space (0 mm) Cycles GPU 2K PBR baking, Set-A swatch calibration, macro Detail Normal
extraction, UE5 Master Material parity wiring, and Gate 1 visual audit board rendering.

Used by `scripts/art/garment_prep.py` so every authoring module stays concise and guardrail-clean.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector


def unwrap_tailoring_panels(obj, jpos: dict[str, Vector], sleeveless: bool):
    """Assign clean connected tailoring seams, unwrap with ANGLE_BASED, align grain upright, and average scale."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.faces.index_update()

    vg_sl = obj.vertex_groups.get('sleeve_l')
    vg_sr = obj.vertex_groups.get('sleeve_r')
    sl_verts = {v.index for v in obj.data.vertices if vg_sl and any(g.group == vg_sl.index and g.weight > 0.5 for g in v.groups)}
    sr_verts = {v.index for v in obj.data.vertices if vg_sr and any(g.group == vg_sr.index and g.weight > 0.5 for g in v.groups)}
    spine_y, spine_x = float(jpos['spine_03'].y), float(jpos['spine_03'].x)

    panel = np.zeros(len(bm.faces), dtype=np.int32)
    for f in bm.faces:
        c = f.calc_center_median()
        v_ids = [v.index for v in f.verts]
        if not sleeveless and sum(i in sl_verts for i in v_ids) >= 2:
            panel[f.index] = 2
        elif not sleeveless and sum(i in sr_verts for i in v_ids) >= 2:
            panel[f.index] = 3
        elif sleeveless:
            panel[f.index] = (0 if c.x >= spine_x else 1) if c.y <= spine_y else 2
        else:
            panel[f.index] = 0 if c.y <= spine_y else 1

    for _ in range(7):
        nxt = panel.copy()
        for f in bm.faces:
            counts: dict[int, int] = {int(panel[f.index]): 1}
            for e in f.edges:
                for nb in e.link_faces:
                    if nb is not f:
                        p = int(panel[nb.index])
                        counts[p] = counts.get(p, 0) + 1
            nxt[f.index] = max(counts, key=counts.get)
        panel = nxt

    visited_p = set()
    for f in bm.faces:
        if f.index in visited_p:
            continue
        pid = int(panel[f.index])
        st = [f]
        visited_p.add(f.index)
        comp = []
        border_p: dict[int, int] = {}
        while st:
            cur = st.pop()
            comp.append(cur)
            for e in cur.edges:
                for nb in e.link_faces:
                    if nb is cur:
                        continue
                    npid = int(panel[nb.index])
                    if npid == pid and nb.index not in visited_p:
                        visited_p.add(nb.index)
                        st.append(nb)
                    elif npid != pid:
                        border_p[npid] = border_p.get(npid, 0) + 1
        if len(comp) <= 24 and border_p:
            best_p = max(border_p, key=border_p.get)
            for cf in comp:
                panel[cf.index] = best_p

    for e in bm.edges:
        e.seam = bool(len(e.link_faces) == 2 and int(panel[e.link_faces[0].index]) != int(panel[e.link_faces[1].index]))

    if not sleeveless:
        for p_id, ua_k, la_k, ha_k in ((2, 'upperarm_l', 'lowerarm_l', 'hand_l'), (3, 'upperarm_r', 'lowerarm_r', 'hand_r')):
            ua, la, ha = jpos[ua_k], jpos[la_k], jpos[ha_k]
            arm_dir = (ha - ua).normalized()
            side_sign = 1.0 if p_id == 2 else -1.0
            inward_dir = Vector((-side_sign, 0.25, -0.7)).normalized()
            split_norm = arm_dir.cross(inward_dir).normalized()
            s_faces = [f for f in bm.faces if panel[f.index] == p_id]
            f_side = {}
            for f in s_faces:
                c = f.calc_center_median()
                axis_pt = ua + (la - ua) * max(0.0, min(1.0, (c - ua).dot(la - ua) / max((la - ua).length_squared, 1e-8)))
                if (c - la).length < (c - ua).length:
                    axis_pt = la + (ha - la) * max(0.0, min(1.0, (c - la).dot(ha - la) / max((ha - la).length_squared, 1e-8)))
                radial = (c - axis_pt).normalized()
                f_side[f.index] = (1 if radial.dot(split_norm) >= 0.0 else 0, radial.dot(inward_dir))
            for f in s_faces:
                for e in f.edges:
                    if len(e.link_faces) == 2 and not e.seam:
                        a, b = e.link_faces[0], e.link_faces[1]
                        if a.index in f_side and b.index in f_side:
                            if f_side[a.index][0] != f_side[b.index][0] and (f_side[a.index][1] + f_side[b.index][1]) > 0.0:
                                e.seam = True

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name='UVMap')
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.015)
    bpy.ops.object.mode_set(mode='OBJECT')

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.verify()
    bm.faces.index_update()
    visited = set()
    for f in bm.faces:
        if f.index in visited:
            continue
        st = [f]
        visited.add(f.index)
        island = []
        while st:
            cur = st.pop()
            island.append(cur)
            for e in cur.edges:
                if e.seam:
                    continue
                for nb in e.link_faces:
                    if nb.index not in visited:
                        visited.add(nb.index)
                        st.append(nb)
        isl_panel = int(panel[island[0].index])
        if not sleeveless and isl_panel == 2:
            up_axis = (jpos['upperarm_l'] - jpos['hand_l']).normalized()
        elif not sleeveless and isl_panel == 3:
            up_axis = (jpos['upperarm_r'] - jpos['hand_r']).normalized()
        else:
            up_axis = Vector((0.0, 0.0, 1.0))
        g = Vector((0.0, 0.0))
        uv_center = Vector((0.0, 0.0))
        n_loops = 0
        for fi in island:
            ls = list(fi.loops)
            for l in ls:
                uv_center += l[uv_lay].uv
                n_loops += 1
            for k in range(len(ls)):
                l0, l1 = ls[k], ls[(k + 1) % len(ls)]
                g += (l1[uv_lay].uv - l0[uv_lay].uv) * float((l1.vert.co - l0.vert.co).dot(up_axis))
        if n_loops == 0 or g.length < 1e-8:
            continue
        uv_center /= n_loops
        ang = math.atan2(g.x, g.y)
        ca, sa = math.cos(ang), math.sin(ang)
        for fi in island:
            for l in fi.loops:
                d = l[uv_lay].uv - uv_center
                l[uv_lay].uv = Vector((ca * d.x - sa * d.y, sa * d.x + ca * d.y)) + uv_center
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=0.012, rotate=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def enable_cycles_gpu(scene, samples: int = 32):
    scene.render.engine = 'CYCLES'
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX', 'CUDA'):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            devs = [d for d in prefs.devices if d.type == backend]
            if devs:
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = 'GPU'
                break
        except Exception:
            continue
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.view_settings.view_transform = 'AgX'


def linear_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(np.maximum(x, 1e-12), 1.0 / 2.4) - 0.055)


def srgb_to_linear(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def save_rgba_png(arr: np.ndarray, path: Path, colorspace: str = 'sRGB'):
    h, w = arr.shape[:2]
    im = bpy.data.images.new(path.stem, width=w, height=h, alpha=True)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(np.asarray(arr, dtype=np.float32).reshape(-1))
    im.update()
    im.filepath_raw = str(path)
    im.file_format = 'PNG'
    im.save()
    bpy.data.images.remove(im)


def stitch_grid(paths_grid: list[list[Path]], out_path: Path):
    rows = len(paths_grid)
    cols = len(paths_grid[0])
    loaded = [[bpy.data.images.load(str(p), check_existing=False) for p in r] for r in paths_grid]
    w, h = loaded[0][0].size
    board = np.zeros((h * rows, w * cols, 4), dtype=np.float32)
    for r_i, row in enumerate(loaded):
        for c_i, im in enumerate(row):
            px = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            y0 = (rows - 1 - r_i) * h
            board[y0 : y0 + h, c_i * w : (c_i + 1) * w, :] = px.reshape(h, w, 4)
            bpy.data.images.remove(im)
    save_rgba_png(board, out_path, 'sRGB')


def build_seamless_macro_detail(macro_path: Path, out_dir: Path, garment_id: str, tile_size: int = 1024, sleeveless: bool = False):
    """Extract seamless 50%-shifted cosine toroidal Detail Normal (GL+DX) and Detail Roughness from Set B macro."""
    im = bpy.data.images.load(str(macro_path), check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(im)

    # Crop pure weave/wool interior free of seams, grommets, or leather borders
    if sleeveless:
        # Pure matte wool interior strictly inside a single central diamond cushion (zero stitch lines!)
        crop_n = min(int(w * 0.13), int(h * 0.13))
        y0, x0 = int(h * 0.43), int(w * 0.29)
    else:
        # Pure slub-linen right-hand panel (clear of center vertical seam and upper-right grommet)
        crop_n = min(int(w * 0.44), int(h * 0.44))
        y0, x0 = int(h * 0.06), int(w * 0.48)
    patch = arr[y0 : y0 + crop_n, x0 : x0 + crop_n, :]
    ys = np.linspace(0, crop_n - 1, tile_size)
    xs = np.linspace(0, crop_n - 1, tile_size)
    yi = np.floor(ys).astype(np.int32)
    xi = np.floor(xs).astype(np.int32)
    yf = (ys - yi)[:, None, None]
    xf = (xs - xi)[None, :, None]
    yi1 = np.minimum(yi + 1, crop_n - 1)
    xi1 = np.minimum(xi + 1, crop_n - 1)
    sq = (
        (patch[np.ix_(yi, xi)] * (1 - xf) + patch[np.ix_(yi, xi1)] * xf) * (1 - yf)
        + (patch[np.ix_(yi1, xi)] * (1 - xf) + patch[np.ix_(yi1, xi1)] * xf) * yf
    )

    # Seamless 50%-shifted cosine toroidal crossfade (never mirror-tiling)
    u = np.linspace(0.0, 2.0 * math.pi, tile_size, endpoint=False)
    wx = 0.5 - 0.5 * np.cos(u)
    w2d = (wx[:, None] * wx[None, :])[:, :, None]
    shifted = np.roll(np.roll(sq, tile_size // 2, axis=0), tile_size // 2, axis=1)
    w_shift = np.roll(np.roll(w2d, tile_size // 2, axis=0), tile_size // 2, axis=1)
    seamless = (sq * w2d + shifted * w_shift) / np.maximum(w2d + w_shift, 1e-6)

    lum = 0.2126 * seamless[:, :, 0] + 0.7152 * seamless[:, :, 1] + 0.0722 * seamless[:, :, 2]
    blur = lum.copy()
    for _ in range(4):
        blur = (np.roll(blur, -2, axis=0) + blur + np.roll(blur, 2, axis=0)) / 3.0
        blur = (np.roll(blur, -2, axis=1) + blur + np.roll(blur, 2, axis=1)) / 3.0
    hp = lum - blur
    gain = 2.6 if sleeveless else 1.8
    gx = (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1)) * gain
    gy = (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0)) * gain
    nx, ny, nz = -gx, -gy, np.ones_like(gx)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    n_gl = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    r_var = np.clip(0.5 - hp * 2.0, 0.0, 1.0)
    r_rgba = np.stack([r_var, r_var, r_var, np.ones_like(r_var)], axis=-1)

    p_gl = out_dir / f'T_{garment_id}_DetailNormal_GL.png'
    p_dx = out_dir / f'T_{garment_id}_DetailNormal_DX.png'
    p_r = out_dir / f'T_{garment_id}_DetailRoughness.png'
    save_rgba_png(n_gl, p_gl, 'Non-Color')
    save_rgba_png(n_dx, p_dx, 'Non-Color')
    save_rgba_png(r_rgba, p_r, 'Non-Color')
    return p_gl, p_dx, p_r


def _tile_macro_patch(macro_path: Path, res: int, crop_box: tuple[float, float, float], repeats: int) -> np.ndarray:
    """Extract a clean interior crop from Set B macro and tile seamlessly via cosine toroidal blend."""
    im = bpy.data.images.load(str(macro_path), check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(im)

    y_f, x_f, s_f = crop_box
    cn = max(min(int(w * s_f), int(h * s_f)), 32)
    y0, x0 = int(h * y_f), int(w * x_f)
    patch = arr[y0 : y0 + cn, x0 : x0 + cn, :]
    tile_n = max(res // repeats, 64)
    ys = np.linspace(0, cn - 1, tile_n)
    xs = np.linspace(0, cn - 1, tile_n)
    yi, xi = np.floor(ys).astype(np.int32), np.floor(xs).astype(np.int32)
    yf, xf = (ys - yi)[:, None, None], (xs - xi)[None, :, None]
    sq = (
        (patch[np.ix_(yi, xi)] * (1 - xf) + patch[np.ix_(yi, np.minimum(xi + 1, cn - 1))] * xf) * (1 - yf)
        + (patch[np.ix_(np.minimum(yi + 1, cn - 1), xi)] * (1 - xf) + patch[np.ix_(np.minimum(yi + 1, cn - 1), np.minimum(xi + 1, cn - 1))] * xf) * yf
    )
    u = np.linspace(0.0, 2.0 * math.pi, tile_n, endpoint=False)
    wx = 0.5 - 0.5 * np.cos(u)
    w2d = (wx[:, None] * wx[None, :])[:, :, None]
    sh = np.roll(np.roll(sq, tile_n // 2, axis=0), tile_n // 2, axis=1)
    ws = np.roll(np.roll(w2d, tile_n // 2, axis=0), tile_n // 2, axis=1)
    tile = (sq * w2d + sh * ws) / np.maximum(w2d + ws, 1e-6)
    tiled = np.tile(tile, (repeats + 1, repeats + 1, 1))[:res, :res, :]
    return tiled.astype(np.float32)


def bake_clean_quad_2k_maps(obj, desc: dict, out_dir: Path) -> dict:
    """Author spotless 2048x2048 BaseColor, Normal (GL+DX), clean ORM, and seamless Detail Normals from Set B macros + self AO."""
    gid = desc['garmentId']
    mat_cfg = desc['materialSet']
    sleeveless = bool(desc.get('sleeveless', False))
    res = int(mat_cfg.get('resolution', 2048))
    scene = bpy.context.scene
    enable_cycles_gpu(scene, samples=32)

    bake_mat = bpy.data.materials.new(f'{gid}_SelfBake')
    obj.data.materials.clear()
    obj.data.materials.append(bake_mat)
    nodes = bake_mat.node_tree.nodes
    links = bake_mat.node_tree.links
    tex_node = nodes.new('ShaderNodeTexImage')
    nodes.active = tex_node

    ao_img = bpy.data.images.new(f'{gid}_SelfAO', width=res, height=res, alpha=True, float_buffer=True)
    ao_img.colorspace_settings.name = 'Non-Color'
    tex_node.image = ao_img
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 16
    scene.render.bake.margin_type = 'EXTEND'
    bpy.ops.object.select_all(action='DESELECT')
    obj.hide_render = False
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type='AO')
    ao_px = np.empty(res * res * 4, dtype=np.float32)
    ao_img.pixels.foreach_get(ao_px)
    ao_arr = ao_px.reshape(res, res, 4)
    valid = ao_arr[:, :, 3] > 0.5
    ao_val = np.clip(0.76 + 0.24 * ao_arr[:, :, 0], 0.72, 1.0)
    bpy.data.images.remove(ao_img)

    # Bake pixel-exact `tailor_mask` color attribute via Cycles EMIT -> razor-sharp 2K stitch valleys & leather trim!
    attr_n = nodes.new('ShaderNodeAttribute')
    attr_n.attribute_name = 'tailor_mask'
    out_n = next((n for n in nodes if n.type == 'OUTPUT_MATERIAL'), None) or nodes.new('ShaderNodeOutputMaterial')
    emit_n = nodes.new('ShaderNodeEmission')
    links.new(attr_n.outputs['Color'], emit_n.inputs['Color'])
    links.new(emit_n.outputs['Emission'], out_n.inputs['Surface'])
    m_img = bpy.data.images.new(f'{gid}_TailorMask', width=res, height=res, alpha=True, float_buffer=True)
    m_img.colorspace_settings.name = 'Non-Color'
    m_img.pixels.foreach_set(np.zeros(res * res * 4, dtype=np.float32))
    tex_node.image = m_img
    scene.render.bake.use_clear = False
    scene.cycles.samples = 4
    bpy.ops.object.bake(type='EMIT')
    scene.render.bake.use_clear = True
    m_px = np.empty(res * res * 4, dtype=np.float32)
    m_img.pixels.foreach_get(m_px)
    tmask = m_px.reshape(res, res, 4).copy()
    valid = tmask[:, :, 3] > 0.5
    bpy.data.images.remove(m_img)

    swatches = mat_cfg.get('targetSwatchesSrgb', {})
    prim_target = np.array(swatches.get('primaryCloth', [0.675, 0.608, 0.525]), dtype=np.float32)
    macro_path = Path(mat_cfg['setBMacro'])
    nx = np.zeros((res, res), dtype=np.float32)
    ny = np.zeros((res, res), dtype=np.float32)

    if sleeveless:
        wool_raw = _tile_macro_patch(macro_path, res, (0.43, 0.29, 0.13), repeats=7)
        w_med = np.median(wool_raw.reshape(-1, 3), axis=0)
        w_ratio = srgb_to_linear(prim_target) / np.maximum(srgb_to_linear(w_med), 1e-4)
        wool_col = linear_to_srgb(srgb_to_linear(wool_raw) * w_ratio)

        leather_target = np.array(swatches.get('leatherTrim', [0.305, 0.175, 0.112]), dtype=np.float32)
        leath_raw = _tile_macro_patch(macro_path, res, (0.12, 0.79, 0.14), repeats=5)
        l_med = np.median(leath_raw.reshape(-1, 3), axis=0)
        l_ratio = srgb_to_linear(leather_target) / np.maximum(srgb_to_linear(l_med), 1e-4)
        leath_col = linear_to_srgb(srgb_to_linear(leath_raw) * l_ratio)

        # Decode separate wool islands (B < 0.5) vs. 3D rolled leather trim strip islands (B >= 0.5)!
        is_leather_px = tmask[:, :, 2] > 0.5
        lf = np.where(valid & is_leather_px, 1.0, 0.0).astype(np.float32)

        # Wool islands: exact 45-deg diamond quilting locked 1:1 to 3D diamond-edge mesh valleys + crisp stitch dashes
        su_px = (tmask[:, :, 0] - 0.5) * 1.2
        sv_px = tmask[:, :, 1] * 1.2
        pitch = float(obj.data.get('diamond_pitch_m', 0.066))
        d1 = (su_px + sv_px) / pitch
        d2 = (su_px - sv_px) / pitch
        p1 = 1.0 - np.abs(2.0 * (d1 - np.floor(d1)) - 1.0)
        p2 = 1.0 - np.abs(2.0 * (d2 - np.floor(d2)) - 1.0)
        cushion_px = (1.0 - (1.0 - p1) ** 2.15) * (1.0 - (1.0 - p2) ** 2.15)
        valley = np.clip(1.0 - np.minimum(p1, p2), 0.0, 1.0) ** 8.5
        q_dash1 = (1.0 - p1) ** 18.0 * (0.45 + 0.55 * np.cos(d2 * 2.0 * math.pi * 15.0))
        q_dash2 = (1.0 - p2) ** 18.0 * (0.45 + 0.55 * np.cos(d1 * 2.0 * math.pi * 15.0))
        q_thread = np.clip(q_dash1 + q_dash2, 0.0, 1.0)

        # Leather strip islands: continuous arc-length s_along (R * 3.5 m) & profile u_across (G in [0..1])
        s_along = tmask[:, :, 0] * 3.5
        u_ac = tmask[:, :, 1]
        # Crisp double inset top-stitch lines along BOTH visible edges of the rolled leather binding (matches g02-setB-macro!)
        st_in = np.exp(-((u_ac - 0.18) / 0.024) ** 2)
        st_out = np.exp(-((u_ac - 0.70) / 0.024) ** 2)
        st_dash = 0.35 + 0.65 * np.cos(s_along * (2.0 * math.pi / 0.0046))
        leath_stitch = np.clip((st_in + st_out) * np.clip(st_dash, 0.0, 1.0), 0.0, 1.0) * lf
        # Subtle recessed shading right at the inner wool-to-leather tuck (u_ac < 0.10)
        inner_groove = np.exp(-((u_ac - 0.04) / 0.05) ** 2) * lf

        wool_shaded = wool_col * (1.0 - 0.38 * valley[:, :, None] - 0.28 * q_thread[:, :, None])
        leath_shaded = leath_col * (1.0 - 0.40 * leath_stitch[:, :, None] - 0.24 * inner_groove[:, :, None])

        cal = wool_shaded * (1.0 - lf[:, :, None]) + leath_shaded * lf[:, :, None]
        ao_val = np.clip(
            ao_val * (1.0 - 0.28 * valley * (1.0 - lf) - 0.16 * leath_stitch - 0.22 * inner_groove),
            0.55, 1.0,
        )

        # Tangent-space height-to-normal (masked cleanly per island type so zero edge spikes cross UV boundaries!)
        h_wool = (cushion_px * 0.72 - q_thread * 0.14) * (1.0 - lf)
        h_leath = (np.sin(np.clip((u_ac - 0.05) / 0.80, 0.0, 1.0) * math.pi) * 0.34 - leath_stitch * 0.16) * lf
        h_field = h_wool + h_leath
        gx_h = (np.roll(h_field, -2, axis=1) - np.roll(h_field, 2, axis=1)) * 2.2
        gy_h = (np.roll(h_field, -2, axis=0) - np.roll(h_field, 2, axis=0)) * 2.2
        # Suppress normal gradient across wool/leather UV transitions
        same_cls = (
            (np.roll(is_leather_px, -2, axis=1) == is_leather_px)
            & (np.roll(is_leather_px, 2, axis=1) == is_leather_px)
            & (np.roll(is_leather_px, -2, axis=0) == is_leather_px)
            & (np.roll(is_leather_px, 2, axis=0) == is_leather_px)
        )
        nx += np.where(same_cls, -gx_h, 0.0)
        ny += np.where(same_cls, -gy_h, 0.0)
        rough = float(mat_cfg.get('roughnessBase', 0.88)) * (1.0 - lf) + float(mat_cfg.get('leatherRoughness', 0.48)) * lf
    else:
        linen_raw = _tile_macro_patch(macro_path, res, (0.08, 0.50, 0.40), repeats=6)
        c_med = np.median(linen_raw.reshape(-1, 3), axis=0)
        c_ratio = srgb_to_linear(prim_target) / np.maximum(srgb_to_linear(c_med), 1e-4)
        cal = linear_to_srgb(srgb_to_linear(linen_raw) * c_ratio)
        trim_m = np.clip(np.maximum(tmask[:, :, 0], tmask[:, :, 1]), 0.0, 1.0)
        ditch_m = np.clip(tmask[:, :, 2], 0.0, 1.0)
        grad_t = np.sqrt((np.roll(trim_m, -2, axis=1) - np.roll(trim_m, 2, axis=1)) ** 2 + (np.roll(trim_m, -2, axis=0) - np.roll(trim_m, 2, axis=0)) ** 2)
        edge_t = np.clip(np.maximum(grad_t * 1.4, ditch_m * 0.85), 0.0, 1.0)
        # Subtle matching linen top-stitch dashes along collar, V-placket, cuff, and hem borders (matches g01-setB-macro!)
        yy, xx = np.mgrid[0:res, 0:res]
        stitch_dash = 0.45 + 0.55 * np.cos((xx + yy) * (2.0 * math.pi / 7.5))
        cal *= (1.0 - (0.07 + 0.05 * stitch_dash[:, :, None]) * edge_t[:, :, None])
        ao_val = np.clip(ao_val * (1.0 - 0.10 * edge_t), 0.74, 1.0)
        nx += -(np.roll(trim_m, -2, axis=1) - np.roll(trim_m, 2, axis=1)) * 0.78
        ny += -(np.roll(trim_m, -2, axis=0) - np.roll(trim_m, 2, axis=0)) * 0.78
        rough = np.full((res, res), float(mat_cfg.get('roughnessBase', 0.88)), dtype=np.float32)

    rough = np.clip(rough + (1.0 - ao_val) * 0.10, 0.40, 0.95)
    metal = np.full((res, res), float(mat_cfg.get('metallicBase', 0.0)), dtype=np.float32)
    nz_v = np.ones_like(nx)
    inv_l = 1.0 / np.sqrt(nx * nx + ny * ny + nz_v * nz_v)
    nx *= inv_l
    ny *= inv_l
    nz_v *= inv_l
    n_gl = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, nz_v * 0.5 + 0.5, np.ones_like(nx)], axis=-1)
    n_dx = n_gl.copy()
    n_dx[:, :, 1] = 1.0 - n_dx[:, :, 1]
    bc_out = np.concatenate([np.clip(cal, 0.0, 1.0), np.ones((res, res, 1), dtype=np.float32)], axis=-1)
    orm_out = np.stack([ao_val, rough, metal, np.ones((res, res), dtype=np.float32)], axis=-1)

    p_bc = out_dir / f'T_{gid}_BaseColor.png'
    p_ngl = out_dir / f'T_{gid}_Normal_GL.png'
    p_ndx = out_dir / f'T_{gid}_Normal_DX.png'
    p_orm = out_dir / f'T_{gid}_ORM.png'
    save_rgba_png(bc_out, p_bc, 'sRGB')
    save_rgba_png(n_gl, p_ngl, 'Non-Color')
    save_rgba_png(n_dx, p_ndx, 'Non-Color')
    save_rgba_png(orm_out, p_orm, 'Non-Color')

    p_dgl, p_ddx, p_dr = build_seamless_macro_detail(macro_path, out_dir, gid, sleeveless=sleeveless)
    measured_med = [round(float(c), 4) for c in np.median(cal[valid], axis=0)] if np.any(valid) else []
    return {
        'baseColor': p_bc, 'normalGL': p_ngl, 'normalDX': p_ndx, 'orm': p_orm,
        'detailNormalGL': p_dgl, 'detailNormalDX': p_ddx, 'detailRoughness': p_dr,
        'measuredBaseColorMedianSrgb': measured_med,
    }


def wire_pbr_material(obj, maps: dict, desc: dict):
    """Wire clean PBR + tiling Detail Normal material matching UE5 Master Material look."""
    gid = desc['garmentId']
    mat_cfg = desc['materialSet']
    mat = bpy.data.materials.new(f'MI_{gid}')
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

    uv_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    tiling = float(mat_cfg.get('detailTileTiling', 12.0))
    mapping.inputs['Scale'].default_value = (tiling, tiling, 1.0)
    links.new(uv_coord.outputs['UV'], mapping.inputs['Vector'])

    t_dn = nodes.new('ShaderNodeTexImage')
    t_dn.image = bpy.data.images.load(str(maps['detailNormalGL']), check_existing=False)
    t_dn.image.colorspace_settings.name = 'Non-Color'
    links.new(mapping.outputs['Vector'], t_dn.inputs['Vector'])
    nm_det = nodes.new('ShaderNodeNormalMap')
    nm_det.inputs['Strength'].default_value = float(mat_cfg.get('detailNormalStrength', 0.45))
    links.new(t_dn.outputs['Color'], nm_det.inputs['Color'])

    v_add = nodes.new('ShaderNodeVectorMath')
    v_add.operation = 'ADD'
    links.new(nm_base.outputs['Normal'], v_add.inputs[0])
    v_sub = nodes.new('ShaderNodeVectorMath')
    v_sub.operation = 'SUBTRACT'
    geom = nodes.new('ShaderNodeNewGeometry')
    links.new(nm_det.outputs['Normal'], v_sub.inputs[0])
    links.new(geom.outputs['Normal'], v_sub.inputs[1])
    links.new(v_sub.outputs['Vector'], v_add.inputs[1])
    v_norm = nodes.new('ShaderNodeVectorMath')
    v_norm.operation = 'NORMALIZE'
    links.new(v_add.outputs['Vector'], v_norm.inputs[0])
    links.new(v_norm.outputs['Vector'], bsdf.inputs['Normal'])

    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.04
        bsdf.inputs['Sheen Roughness'].default_value = 0.72

    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return mat


def render_gate1_boards(retopo_obj, pbr_mat, maps: dict, out_dir: Path, sleeveless: bool):
    """Render Gate 1 bare raking-light Clay + PBR board, 1:1 close-ups, and 2x2 baked texture map sheet."""
    scene = bpy.context.scene
    enable_cycles_gpu(scene, samples=32)
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    for o in list(bpy.context.scene.objects):
        if o.type in ('MESH', 'LIGHT', 'CAMERA'):
            o.hide_render = (o != retopo_obj)

    scene.world = bpy.data.worlds.new('Gate1World')
    wn = scene.world.node_tree.nodes
    wl = scene.world.node_tree.links
    wn.clear()
    out_w = wn.new('ShaderNodeOutputWorld')
    bg_cam = wn.new('ShaderNodeBackground')
    bg_cam.inputs['Color'].default_value = (0.39, 0.38, 0.39, 1.0)
    bg_lit = wn.new('ShaderNodeBackground')
    bg_lit.inputs['Color'].default_value = (0.65, 0.65, 0.65, 1.0)
    bg_lit.inputs['Strength'].default_value = 0.7
    lp = wn.new('ShaderNodeLightPath')
    mix = wn.new('ShaderNodeMixShader')
    wl.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    wl.new(bg_lit.outputs['Background'], mix.inputs[1])
    wl.new(bg_cam.outputs['Background'], mix.inputs[2])
    wl.new(mix.outputs['Shader'], out_w.inputs['Surface'])

    pts = np.array([tuple(v.co) for v in retopo_obj.data.vertices], dtype=np.float64)
    mn, mx = pts.min(axis=0), pts.max(axis=0)
    ctr = Vector(((mn[0] + mx[0]) * 0.5, (mn[1] + mx[1]) * 0.5, (mn[2] + mx[2]) * 0.5))
    span = float(max(mx - mn))

    def add_light(lname, off, energy, size):
        ld = bpy.data.lights.new(lname, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(lname, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = ctr + Vector(off)
        lo.rotation_euler = (ctr - lo.location).to_track_quat('-Z', 'Y').to_euler()

    add_light('Key', (1.2, -1.0, 0.9), 44, 0.75)
    add_light('Fill', (-1.1, -0.8, 0.3), 16, 1.2)
    add_light('Rim', (-0.7, 1.2, 0.7), 20, 0.8)

    cam_d = bpy.data.cameras.new('Gate1Cam')
    cam_d.type = 'ORTHO'
    cam_d.ortho_scale = span * 1.15
    cam = bpy.data.objects.new('Gate1Cam', cam_d)
    bpy.context.collection.objects.link(cam)
    scene.camera = cam

    clay = bpy.data.materials.new('Gate1Clay')
    bs = clay.node_tree.nodes['Principled BSDF']
    bs.inputs['Base Color'].default_value = (0.56, 0.54, 0.51, 1.0)
    bs.inputs['Roughness'].default_value = 0.62

    views = [('front', (0, -2.5, 0)), ('back', (0, 2.5, 0)), ('left', (2.5, 0, 0)), ('f34', (-1.8, -1.8, 0.15))]
    grid = []
    for mode in ('pbr', 'clay'):
        retopo_obj.data.materials.clear()
        retopo_obj.data.materials.append(clay if mode == 'clay' else pbr_mat)
        bg_lit.inputs['Strength'].default_value = 0.15 if mode == 'clay' else 0.45
        row = []
        for vname, off in views:
            cam.location = ctr + Vector(off)
            cam.rotation_euler = (ctr - cam.location).to_track_quat('-Z', 'Y').to_euler()
            fp = out_dir / f'_g1_{mode}_{vname}.png'
            scene.render.filepath = str(fp)
            bpy.ops.render.render(write_still=True)
            row.append(fp)
        grid.append(row)
    board_path = out_dir / 'gate1-clay-pbr-board.png'
    stitch_grid(grid, board_path)
    for row in grid:
        for p in row:
            p.unlink(missing_ok=True)

    h = float(mx[2] - mn[2])
    w_x = float(mx[0] - mn[0])
    if sleeveless:
        crops = [
            ('vneck', Vector((ctr.x, ctr.y, mx[2] - h * 0.20)), (0, -1.5, 0), h * 0.45),
            ('armhole', Vector((mx[0] - w_x * 0.12, ctr.y, mx[2] - h * 0.30)), (1.5, -0.3, 0), h * 0.52),
            ('back_quilt', Vector((ctr.x, ctr.y, ctr.z)), (0, 1.5, 0), h * 0.55),
            ('hem_waist', Vector((ctr.x, ctr.y, mn[2] + h * 0.24)), (-1.0, -1.2, 0), h * 0.48),
        ]
    else:
        crops = [
            ('collar_placket', Vector((ctr.x, ctr.y, mx[2] - h * 0.16)), (0, -1.5, 0), h * 0.36),
            ('rear_shoulder', Vector((ctr.x + w_x * 0.12, ctr.y, mx[2] - h * 0.22)), (0.3, 1.5, 0), h * 0.42),
            ('cuff', Vector((mx[0] - w_x * 0.08, ctr.y - 0.05, mn[2] + h * 0.22)), (0.6, -1.4, 0), h * 0.30),
            ('hem_vent', Vector((ctr.x + w_x * 0.18, ctr.y, mn[2] + h * 0.16)), (1.4, -0.6, 0), h * 0.32),
        ]
    c_grid = []
    for mode in ('pbr', 'clay'):
        retopo_obj.data.materials.clear()
        retopo_obj.data.materials.append(clay if mode == 'clay' else pbr_mat)
        bg_lit.inputs['Strength'].default_value = 0.15 if mode == 'clay' else 0.45
        row = []
        for cname, focus, off, oscale in crops:
            cam_d.ortho_scale = oscale
            cam.location = focus + Vector(off)
            cam.rotation_euler = (focus - cam.location).to_track_quat('-Z', 'Y').to_euler()
            fp = out_dir / f'_g1c_{mode}_{cname}.png'
            scene.render.filepath = str(fp)
            bpy.ops.render.render(write_still=True)
            row.append(fp)
        c_grid.append(row)
    closeups_path = out_dir / 'gate1-closeups.png'
    stitch_grid(c_grid, closeups_path)
    for row in c_grid:
        for p in row:
            p.unlink(missing_ok=True)
    # Always restore PBR material on retopo_obj after clay audit renders!
    retopo_obj.data.materials.clear()
    retopo_obj.data.materials.append(pbr_mat)

    def load_1024(p: Path) -> np.ndarray:
        im = bpy.data.images.load(str(p), check_existing=False)
        im.scale(1024, 1024)
        px = np.empty(1024 * 1024 * 4, dtype=np.float32)
        im.pixels.foreach_get(px)
        arr = px.reshape(1024, 1024, 4).copy()
        bpy.data.images.remove(im)
        return arr

    m_board = np.zeros((2048, 2048, 4), dtype=np.float32)
    m_board[1024:2048, 0:1024] = load_1024(maps['baseColor'])
    m_board[1024:2048, 1024:2048] = load_1024(maps['normalGL'])
    m_board[0:1024, 0:1024] = load_1024(maps['orm'])
    m_board[0:1024, 1024:2048] = load_1024(maps['detailNormalGL'])
    maps_sheet = out_dir / 'gate1-maps-sheet.png'
    save_rgba_png(m_board, maps_sheet, 'sRGB')
    return board_path, closeups_path, maps_sheet


def check_contiguous_uv_charts(obj, *, max_islands: int = 32, min_fill: float = 0.70) -> dict:
    """Gate 1 UV confetti & fill probe: reject Smart UV micro-islands, out-of-bounds charts, and sparse packing."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.active
    if uv_lay is None:
        bm.free()
        raise ValueError(f'{obj.name} has no active UV layer.')
    bm.faces.index_update()
    # Connect faces across shared edges whose UV endpoints match within 1e-4
    visited = set()
    islands = 0
    total_uv_area = 0.0
    oob_verts = 0
    for f in bm.faces:
        ls = list(f.loops)
        pts = [l[uv_lay].uv for l in ls]
        for p in pts:
            if p.x < -1e-3 or p.x > 1.001 or p.y < -1e-3 or p.y > 1.001:
                oob_verts += 1
        for k in range(1, len(pts) - 1):
            a, b, c = pts[0], pts[k], pts[k + 1]
            total_uv_area += 0.5 * abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y))
        if f.index in visited:
            continue
        islands += 1
        st = [f]
        visited.add(f.index)
        while st:
            cur = st.pop()
            c_uv = {l.vert.index: l[uv_lay].uv for l in cur.loops}
            for e in cur.edges:
                if e.seam:
                    continue
                v0, v1 = e.verts[0].index, e.verts[1].index
                for nb in e.link_faces:
                    if nb.index in visited:
                        continue
                    n_uv = {l.vert.index: l[uv_lay].uv for l in nb.loops}
                    if v0 in n_uv and v1 in n_uv:
                        if (c_uv[v0] - n_uv[v0]).length < 1e-3 and (c_uv[v1] - n_uv[v1]).length < 1e-3:
                            visited.add(nb.index)
                            st.append(nb)
    bm.free()
    fill = round(float(total_uv_area), 4)
    passed = (islands <= max_islands) and (fill >= min_fill) and (oob_verts == 0)
    return {
        'islandCount': islands,
        'maxAllowedIslands': max_islands,
        'uvAreaFill': fill,
        'minRequiredFill': min_fill,
        'outOfBoundsLoops': oob_verts,
        'passed': passed,
    }


def bake_rgb_dye_wear_mask(
    out_path: Path,
    *,
    res: int = 2048,
    ao_arr: np.ndarray | None = None,
    trim_mask: np.ndarray | None = None,
    wear_boost: float = 0.65,
) -> Path:
    """Author linear RGB DyeWearMask (`R=primary dye`, `G=trim dye`, `B=wear/crease/dirt`) for UE5 Substrate MIs."""
    trim = np.clip(trim_mask.astype(np.float32), 0.0, 1.0) if trim_mask is not None else np.zeros((res, res), dtype=np.float32)
    prim = np.clip(1.0 - trim, 0.0, 1.0)
    ao = np.clip(ao_arr.astype(np.float32), 0.0, 1.0) if ao_arr is not None else np.ones((res, res), dtype=np.float32)
    wear = np.clip((1.0 - ao) * 2.4 * wear_boost + 0.12, 0.0, 1.0)
    rgba = np.stack([prim, trim, wear, np.ones((res, res), dtype=np.float32)], axis=-1)
    save_rgba_png(rgba, out_path, 'Non-Color')
    return out_path
