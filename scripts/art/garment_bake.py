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


def bake_native_2k_maps(retopo_obj, donor_obj, desc: dict, out_dir: Path) -> dict:
    """Bake 0 mm native-space 2048x2048 DIFFUSE, NORMAL (GL+DX), and AO -> calibrated BaseColor & ORM."""
    gid = desc['garmentId']
    mat_cfg = desc['materialSet']
    res = int(mat_cfg.get('resolution', 2048))
    scene = bpy.context.scene
    enable_cycles_gpu(scene, samples=32)

    # Zero Metallic on donor materials during DIFFUSE bake
    saved_metallic = []
    for mat in donor_obj.data.materials:
        if mat and mat.use_nodes:
            for node in mat.node_tree.nodes:
                if node.type == 'BSDF_PRINCIPLED':
                    inp = node.inputs['Metallic']
                    links = list(inp.links)
                    saved_metallic.append((mat, inp, inp.default_value, [(l.from_socket, l.to_socket) for l in links]))
                    for l in links:
                        mat.node_tree.links.remove(l)
                    inp.default_value = 0.0

    bake_mat = bpy.data.materials.new(f'{gid}_BakeTarget')
    retopo_obj.data.materials.clear()
    retopo_obj.data.materials.append(bake_mat)
    nodes = bake_mat.node_tree.nodes
    tex_node = nodes.new('ShaderNodeTexImage')
    nodes.active = tex_node

    def run_bake(bake_type: str, is_non_color: bool, samples: int = 24):
        img = bpy.data.images.new(f'{gid}_{bake_type}', width=res, height=res, alpha=True, float_buffer=True)
        img.colorspace_settings.name = 'Non-Color' if is_non_color else 'Linear Rec.709'
        tex_node.image = img
        scene.cycles.samples = samples
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = 0.010
        scene.render.bake.max_ray_distance = 0.024
        scene.render.bake.margin = 16
        scene.render.bake.margin_type = 'EXTEND'
        if bake_type == 'DIFFUSE':
            scene.render.bake.use_pass_direct = False
            scene.render.bake.use_pass_indirect = False
            scene.render.bake.use_pass_color = True
        elif bake_type == 'NORMAL':
            scene.render.bake.normal_space = 'TANGENT'
        bpy.ops.object.select_all(action='DESELECT')
        donor_obj.hide_render = False
        retopo_obj.hide_render = False
        donor_obj.select_set(True)
        retopo_obj.select_set(True)
        bpy.context.view_layer.objects.active = retopo_obj
        bpy.ops.object.bake(type=bake_type)
        px = np.empty(res * res * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4).copy()
        bpy.data.images.remove(img)
        return arr

    diff_lin = run_bake('DIFFUSE', is_non_color=False, samples=16)
    norm_gl = run_bake('NORMAL', is_non_color=True, samples=16)
    ao_lin = run_bake('AO', is_non_color=True, samples=32)

    for mat, inp, val, old_links in saved_metallic:
        inp.default_value = val
        for fs, ts in old_links:
            mat.node_tree.links.new(fs, ts)

    diff_srgb = linear_to_srgb(diff_lin[:, :, :3])
    valid = diff_lin[:, :, 3] > 0.5
    swatches = mat_cfg.get('targetSwatchesSrgb', {})
    prim_target = np.array(swatches.get('primaryCloth', [0.761, 0.714, 0.678]), dtype=np.float32)
    ao_val = np.clip(ao_lin[:, :, 0], 0.62, 1.0)

    # Optional UV mask of mesh faces tagged `phantom_heal` (e.g. flattened back-waist belt on g02)
    heal_uv_mask = np.zeros((res, res), dtype=bool)
    vg_heal = retopo_obj.vertex_groups.get('phantom_heal')
    if vg_heal is not None and retopo_obj.data.uv_layers.active is not None:
        h_verts = {v.index for v in retopo_obj.data.vertices if any(g.group == vg_heal.index and g.weight > 0.5 for g in v.groups)}
        uv_data = retopo_obj.data.uv_layers.active.data
        for poly in retopo_obj.data.polygons:
            if sum(vi in h_verts for vi in poly.vertices) >= 2:
                us = [uv_data[li].uv.x for li in poly.loop_indices]
                vs = [uv_data[li].uv.y for li in poly.loop_indices]
                x0 = max(int(math.floor(min(us) * res)) - 3, 0)
                x1 = min(int(math.ceil(max(us) * res)) + 4, res)
                y0 = max(int(math.floor(min(vs) * res)) - 3, 0)
                y1 = min(int(math.ceil(max(vs) * res)) + 4, res)
                heal_uv_mask[y0:y1, x0:x1] = True

    if 'leatherTrim' in swatches:
        rg = diff_srgb[:, :, 0] - diff_srgb[:, :, 1]
        lum = 0.299 * diff_srgb[:, :, 0] + 0.587 * diff_srgb[:, :, 1] + 0.114 * diff_srgb[:, :, 2]
        rg_thresh = float(np.percentile(rg[valid], 76)) if np.any(valid) else 0.06
        leather_mask = valid & (~heal_uv_mask) & (rg > max(rg_thresh, 0.042)) & (lum > 0.10)
        wool_mask = valid & (~leather_mask) & (lum > 0.10)
        leather_target = np.array(swatches['leatherTrim'], dtype=np.float32)

        cal_w = diff_srgb
        if np.any(wool_mask):
            w_med = np.median(diff_srgb[wool_mask], axis=0)
            w_ratio = srgb_to_linear(prim_target) / np.maximum(srgb_to_linear(w_med), 1e-4)
            cal_w = linear_to_srgb(srgb_to_linear(diff_srgb) * np.clip(w_ratio, 0.35, 2.2))
        cal_l = diff_srgb
        if np.any(leather_mask):
            l_med = np.median(diff_srgb[leather_mask], axis=0)
            l_ratio = srgb_to_linear(leather_target) / np.maximum(srgb_to_linear(l_med), 1e-4)
            cal_l = linear_to_srgb(srgb_to_linear(diff_srgb) * np.clip(l_ratio, 0.30, 2.5))
        lf = leather_mask.astype(np.float32)
        lf = (lf + np.roll(lf, 1, 0) + np.roll(lf, -1, 0) + np.roll(lf, 1, 1) + np.roll(lf, -1, 1)) * 0.2
        cal = cal_w * (1.0 - lf[:, :, None]) + cal_l * lf[:, :, None]
        if np.any(heal_uv_mask):
            # Heal flattened back-waist belt streaks smoothly back to neutral olive wool
            belt_px = heal_uv_mask & ((rg > max(rg_thresh, 0.042)) | (lum < float(np.median(lum[wool_mask])) * 0.72))
            if np.any(belt_px):
                cal[belt_px] = prim_target
                norm_gl[belt_px, :3] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
                ao_val[belt_px] = 0.88
        rough = np.full((res, res), float(mat_cfg.get('roughnessBase', 0.85)), dtype=np.float32)
        rough = rough * (1.0 - lf) + float(mat_cfg.get('leatherRoughness', 0.46)) * lf
    else:
        lum = 0.299 * diff_srgb[:, :, 0] + 0.587 * diff_srgb[:, :, 1] + 0.114 * diff_srgb[:, :, 2]
        cloth_mask = valid & (lum > 0.35)
        c_med = np.median(diff_srgb[cloth_mask], axis=0) if np.any(cloth_mask) else prim_target
        ratio = srgb_to_linear(prim_target) / np.maximum(srgb_to_linear(c_med), 1e-4)
        cal = linear_to_srgb(srgb_to_linear(diff_srgb) * np.clip(ratio, 0.4, 2.2))
        # Heal dark/brown baked donor cord & armpit scar texels cleanly across BaseColor, Normal, and AO
        med_lum = float(np.median(lum[cloth_mask])) if np.any(cloth_mask) else 0.65
        brown_tint = (diff_srgb[:, :, 0] - diff_srgb[:, :, 2]) > 0.125
        scar = (~valid) | (lum < med_lum * 0.76) | (brown_tint & (lum < med_lum * 0.92)) | (heal_uv_mask & (lum < med_lum * 0.90))
        if np.any(scar):
            cal[scar] = prim_target
            norm_gl[scar, :3] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
            ao_val[scar] = 0.90
        rough = np.full((res, res), float(mat_cfg.get('roughnessBase', 0.88)), dtype=np.float32)

    # Dilate valid UV islands 12 px outward and fill remaining exterior texels with prim_target (zero black BG / mip bleed!)
    pad_mask = valid.copy()
    for _ in range(12):
        unfilled = ~pad_mask
        if not np.any(unfilled):
            break
        acc = np.zeros_like(cal)
        cnt = np.zeros((res, res), dtype=np.float32)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sm = np.roll(np.roll(pad_mask, dy, axis=0), dx, axis=1)
            sv = np.roll(np.roll(cal, dy, axis=0), dx, axis=1)
            acc += sv * sm[:, :, None]
            cnt += sm.astype(np.float32)
        fill_now = unfilled & (cnt > 0.0)
        if not np.any(fill_now):
            break
        cal[fill_now] = acc[fill_now] / cnt[fill_now, None]
        pad_mask[fill_now] = True
    if np.any(~pad_mask):
        cal[~pad_mask] = prim_target
        ao_val[~pad_mask] = 0.90

    rough = np.clip(rough + (1.0 - ao_val) * 0.12, 0.35, 0.96)
    metal = np.full((res, res), float(mat_cfg.get('metallicBase', 0.0)), dtype=np.float32)

    nv = norm_gl[:, :, :3] * 2.0 - 1.0
    nlen = np.linalg.norm(nv, axis=-1, keepdims=True)
    nv = np.where(nlen > 1e-4, nv / np.maximum(nlen, 1e-4), np.array([0.0, 0.0, 1.0], dtype=np.float32))
    # Reject inverted/backface ray-hit tangent normals (nz < 0.25 renders black in Cycles/UE5!)
    nv[nv[:, :, 2] < 0.25] = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    n_gl_out = np.concatenate([nv * 0.5 + 0.5, np.ones((res, res, 1), dtype=np.float32)], axis=-1)
    n_dx_out = n_gl_out.copy()
    n_dx_out[:, :, 1] = 1.0 - n_dx_out[:, :, 1]

    bc_out = np.concatenate([np.clip(cal, 0.0, 1.0), np.ones((res, res, 1), dtype=np.float32)], axis=-1)
    orm_out = np.stack([ao_val, rough, metal, np.ones((res, res), dtype=np.float32)], axis=-1)

    p_bc = out_dir / f'T_{gid}_BaseColor.png'
    p_ngl = out_dir / f'T_{gid}_Normal_GL.png'
    p_ndx = out_dir / f'T_{gid}_Normal_DX.png'
    p_orm = out_dir / f'T_{gid}_ORM.png'
    save_rgba_png(bc_out, p_bc, 'sRGB')
    save_rgba_png(n_gl_out, p_ngl, 'Non-Color')
    save_rgba_png(n_dx_out, p_ndx, 'Non-Color')
    save_rgba_png(orm_out, p_orm, 'Non-Color')

    p_dgl, p_ddx, p_dr = build_seamless_macro_detail(
        Path(mat_cfg['setBMacro']), out_dir, gid, sleeveless=bool(desc.get('sleeveless', False))
    )
    measured_med = [round(float(c), 4) for c in np.median(cal[valid], axis=0)] if np.any(valid) else []
    return {
        'baseColor': p_bc,
        'normalGL': p_ngl,
        'normalDX': p_ndx,
        'orm': p_orm,
        'detailNormalGL': p_dgl,
        'detailNormalDX': p_ddx,
        'detailRoughness': p_dr,
        'measuredBaseColorMedianSrgb': measured_med,
    }


def apply_donor_normal_relief(obj, normal_gl_path: Path, amp_m: float = 0.0020):
    """Project donor-baked high-res tangent-normal relief (quilting pillows & rolled piping) onto 3D mesh vertices.

    Integrates the donor's own baked tangent normal map via band-pass 2D Poisson FFT so real 3D quilting loft
    and rolled piping read crisply on both front and back in bare raking-light clay without procedural synthesis.
    """
    im = bpy.data.images.load(str(normal_gl_path), check_existing=False)
    w, h = im.size
    px = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(h, w, 4)[:, :, :3]
    bpy.data.images.remove(im)

    # Downsample to 512x512 for fast band-pass Poisson height integration
    s = 512
    step = max(h // s, 1)
    n_sub = arr[::step, ::step, :][:s, :s, :] * 2.0 - 1.0
    nz = np.maximum(n_sub[:, :, 2], 0.35)
    gx = -n_sub[:, :, 0] / nz
    gy = -n_sub[:, :, 1] / nz
    # Mask flat/background texels
    mag = np.sqrt(gx * gx + gy * gy)
    gx = np.where(mag > 0.015, gx, 0.0)
    gy = np.where(mag > 0.015, gy, 0.0)

    fy = np.fft.fftfreq(s)[:, None]
    fx = np.fft.rfftfreq(s)[None, :]
    k2 = fx * fx + fy * fy
    Gx = np.fft.rfft2(gx)
    Gy = np.fft.rfft2(gy)
    # Band-pass Poisson integration isolating 1.5..9 cm tailoring relief (quilting cushions & rolled piping)
    bp = np.exp(-((k2 / (0.14 ** 2)) ** 2)) * (1.0 - np.exp(-(k2 / (0.012 ** 2))))
    denom = np.where(k2 > 1e-12, -2.0j * math.pi * k2, 1.0)
    H = np.fft.irfft2(((fx * Gx + fy * Gy) / denom) * bp, s=(s, s))
    std_h = float(np.std(H[mag > 0.015])) if np.any(mag > 0.015) else 1.0
    H = np.clip(H / max(std_h * 2.2, 1e-6), -0.85, 1.15) * amp_m

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()
    uv_lay = bm.loops.layers.uv.active
    if uv_lay is not None:
        # Exclude boundary & 1-ring border vertices so opening rims stay crisp and flat
        b_ring = {v.index for v in bm.verts if v.is_boundary}
        near_b = {e.other_vert(v).index for v in bm.verts if v.is_boundary for e in v.link_edges}
        for v in bm.verts:
            if v.index in b_ring or not v.link_loops:
                continue
            uvs = [l[uv_lay].uv for l in v.link_loops]
            u = float(np.mean([p.x for p in uvs]))
            vv = float(np.mean([p.y for p in uvs]))
            xi = min(max(int(u * (s - 1)), 0), s - 1)
            yi = min(max(int(vv * (s - 1)), 0), s - 1)
            w_b = 0.45 if v.index in near_b else 1.0
            v.co += v.normal.normalized() * (float(H[yi, xi]) * w_b)
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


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
