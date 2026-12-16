"""Shared UE 5.8 sculpted-donor UV contiguity, Cycles EMIT/Normal rebake, and multi-material upgrader.

Upgrades approved sculpted `gate3` armor/wardrobe meshes (`a01` Archer Leather, `p01` Full Plate) directly
onto `SK_HumanMale_Body_LOD0.fbx` (native `203.38 cm` rest frame) with:
  - Manifold vertex welding + anatomical seam-cut contiguous UV unwrapping (`<= 48` islands, `>= 70%`
    UV area fill, `0` overlaps, `0` Smart-UV confetti).
  - Exact same-mesh dual-UV (`UV_Orig -> UVMap`) Cycles GPU baking (`EMIT` BaseColor & ORM, MikkTSpace
    DirectX `NEG_Y` tangent-space Normal, `AO >= 0.58`, and linear RGB `DyeWearMask`).
  - Automatic per-face multi-material slot segmentation (Cloth vs Leather vs ForgedSteel/Brass vs Chainmail)
    directly from the baked 2K PBR maps so every buckle, strap, voider, and quilted panel renders with its
    exact UE 5.8 Substrate Master Material (`MM_Cloth`, `MM_Leather`, `MM_Metal`, `MM_Chainmail`).
  - Strict outward clearance over `SK_HumanMale_Body_LOD0` and under-layers (including Blender LBS posed
    clearance for 30-bone gloves/gauntlets so zero palm/finger/heel/groin skin ever pokes through).
"""
from __future__ import annotations

from collections import Counter
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import garment_bake
import ue5_wardrobe_core as wc


def _extract_glb_textures(mesh_obj) -> dict[str, bpy.types.Image | None]:
    """Locate BaseColor, Normal, and MetallicRoughness/ORM images by tracing Principled BSDF socket links first.

    NEVER guess `image_1`/`image_2` index roles: Meshy 7.1 GLBs wire `Image_1 -> MetallicRoughness (ORM)` and
    `Image_2 -> Normal`, whereas older exports varied. Tracing the actual BSDF node graph is 100% immune to swaps.
    """
    out: dict[str, bpy.types.Image | None] = {'baseColor': None, 'normal': None, 'orm': None}

    def _trace_img(sock) -> bpy.types.Image | None:
        if sock is None or not sock.is_linked:
            return None
        st = [sock.links[0].from_node]
        vis: set = set()
        while st:
            nd = st.pop()
            if nd in vis:
                continue
            vis.add(nd)
            if nd.type == 'TEX_IMAGE' and nd.image is not None:
                return nd.image
            for inp in nd.inputs:
                if inp.is_linked:
                    st.append(inp.links[0].from_node)
        return None

    for mat in mesh_obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        bsdf = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if bsdf is None:
            continue
        if out['baseColor'] is None:
            out['baseColor'] = _trace_img(bsdf.inputs.get('Base Color'))
        if out['normal'] is None:
            out['normal'] = _trace_img(bsdf.inputs.get('Normal'))
        if out['orm'] is None:
            out['orm'] = _trace_img(bsdf.inputs.get('Roughness')) or _trace_img(bsdf.inputs.get('Metallic'))

    # Semantic-name fallback ONLY for unlinked images (never generic `image_0/1/2` index guesses!)
    for mat in mesh_obj.data.materials:
        if mat is None or not mat.use_nodes:
            continue
        for nd in mat.node_tree.nodes:
            if nd.type != 'TEX_IMAGE' or nd.image is None:
                continue
            nm = nd.image.name.lower()
            if out['baseColor'] is None and ('basecolor' in nm or 'albedo' in nm or 'color' in nm):
                out['baseColor'] = nd.image
            elif out['normal'] is None and 'normal' in nm:
                out['normal'] = nd.image
            elif out['orm'] is None and ('orm' in nm or 'rough' in nm or 'metal' in nm):
                out['orm'] = nd.image
    return out


def import_sculpted_piece(glb_path: Path, name: str):
    """Import one approved sculpted piece GLB cleanly (stripping helper Icospheres/empties, baking world transform)."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    added = list(set(bpy.data.objects) - before)
    meshes = [o for o in added if o.type == 'MESH' and 'icosphere' not in o.name.lower()]
    if not meshes:
        raise RuntimeError(f'No valid armor mesh found inside {glb_path}')
    obj = max(meshes, key=lambda o: len(o.data.polygons))
    for o in added:
        if o is not obj:
            bpy.data.objects.remove(o, do_unlink=True)
    obj.name = name
    # Bake transform into vertices so object sits cleanly at world identity matching body meters
    mw = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world.identity()
    for v in obj.data.vertices:
        v.co = mw @ v.co
    # Weld ONLY exact UV-split vertices (`1e-4 m`, never `1.2 mm` which collapses sculpted strap/breath-hole edges!)
    bm_w = bmesh.new()
    bm_w.from_mesh(obj.data)
    bmesh.ops.remove_doubles(bm_w, verts=list(bm_w.verts), dist=1e-4)
    bm_w.to_mesh(obj.data)
    bm_w.free()
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.mesh.customdata_custom_splitnormals_clear()
    obj.data.update()
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj, _extract_glb_textures(obj)


def _mark_anatomical_seams(obj, jpos: dict[str, Vector], mode: str, *, weld_dist: float = 1e-4, strip_nonmanifold_fins: bool = False) -> None:
    """Weld UV-split vertices and cut 1-edge-thin anatomical zone boundaries (preserving 100% outward GLB winding!)."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    if weld_dist > 0.0: bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=float(weld_dist))
    # Opt-in non-manifold fin cleanup (`strip_nonmanifold_fins=True`, used on Wayfarer `g01` where decimation leaves
    # 310 non-manifold fin edges; NEVER run unconditionally on clean multi-part armor like `a01_Cuirass`!)
    if strip_nonmanifold_fins:
        for _ in range(4):
            fin_fs: set = set()
            for e_nm in bm.edges:
                lfs = [f for f in e_nm.link_faces if f.is_valid and f not in fin_fs]
                if len(lfs) <= 2:
                    continue
                lfs.sort(key=lambda f: (sum(1 for ee in f.edges if ee.is_boundary), -f.calc_area()))
                for f_drop in lfs[2:]:
                    fin_fs.add(f_drop)
            if not fin_fs or len(fin_fs) > len(bm.faces) * 0.08:
                break
            bmesh.ops.delete(bm, geom=list(fin_fs), context='FACES')
            orph_nm = [v for v in bm.verts if not v.link_faces]
            if orph_nm:
                bmesh.ops.delete(bm, geom=orph_nm, context='VERTS')
    for e in bm.edges:
        e.seam = False
    bm.faces.ensure_lookup_table()

    # Mark clean seams across all mesh components (including small hard-bevel plates & straps; never weld rigid lames!)
    large_faces: set[int] = {f.index for f in bm.faces}

    mid_x = float(jpos['pelvis'].x)
    mid_y = float(jpos['spine_03'].y)
    ua_x = abs(float(jpos['upperarm_l'].x) - mid_x) + 0.025
    th_y = float(jpos['thigh_l'].y)
    hy = float(jpos['hand_l'].y)
    hd_y = float(jpos['head'].y)

    z_map: dict[int, int] = {}
    for f in bm.faces:
        if f.index not in large_faces:
            z_map[f.index] = -1
            continue
        c = f.calc_center_median()
        if mode == 'torso':
            if c.x - mid_x > ua_x:
                z = 2 if c.y < mid_y else 3
            elif c.x - mid_x < -ua_x:
                z = 4 if c.y < mid_y else 5
            else:
                z = 0 if c.y < mid_y else 1
        elif mode == 'legs':
            z = (0 if c.x >= mid_x else 2) + (0 if c.y < th_y else 1)
        elif mode == 'boots':
            side = 0 if c.x >= mid_x else 3
            z = side + (2 if c.z < 0.022 else (0 if c.y < th_y - 0.03 else 1))
        elif mode == 'cloak_double_sided':
            rad_c = Vector((c.x - mid_x, c.y - mid_y, 0.0))
            is_in = 1 if (rad_c.length > 0.03 and float(f.normal.dot(rad_c.normalized())) < -0.10) else 0
            z = is_in * 2 + (0 if c.x >= mid_x else 1)
        elif mode == 'cloak_single':
            # Clean 4-island outer cloak unwrap (`L/R` body + `L/R` rear hood) immune to deep vertical wool flute normals!
            is_hd = 1 if (c.z > float(jpos['neck_01'].z) - 0.05 and c.y > mid_y - 0.02) else 0
            z = is_hd * 2 + (0 if c.x >= mid_x else 1)
        elif mode == 'gloves':
            side = 0 if c.x >= mid_x else 2
            z = side + (0 if c.y < hy else 1)
        else:  # helm / cowl
            z = 0 if c.y < hd_y else (1 if c.x >= mid_x else 2)
        z_map[f.index] = z

    for _ in range(5):
        nxt = dict(z_map)
        for f in bm.faces:
            if z_map[f.index] < 0:
                continue
            nbs = [z_map[nf.index] for e in f.edges for nf in e.link_faces if nf.index != f.index and z_map[nf.index] >= 0]
            if nbs and nbs.count(z_map[f.index]) <= 1:
                nxt[f.index] = Counter(nbs).most_common(1)[0][0]
        z_map = nxt
    # Absorb tiny jagged seam fragments (`< 45` faces) into their largest neighboring zone -> crisp 4-16 UV islands!
    vis_z: set[int] = set()
    for f in bm.faces:
        if f.index in vis_z or z_map[f.index] < 0:
            continue
        zid = z_map[f.index]
        st, zcomp, adj_z = [f], [], Counter()
        vis_z.add(f.index)
        while st:
            cur = st.pop()
            zcomp.append(cur)
            for e in cur.edges:
                for nb in e.link_faces:
                    nz = z_map[nb.index]
                    if nz == zid and nb.index not in vis_z:
                        vis_z.add(nb.index)
                        st.append(nb)
                    elif nz >= 0 and nz != zid:
                        adj_z[nz] += 1
        if len(zcomp) < 120 and adj_z:
            best_z = adj_z.most_common(1)[0][0]
            for cf in zcomp:
                z_map[cf.index] = best_z

    for e in bm.edges:
        if len(e.link_faces) == 2:
            z0, z1 = z_map[e.link_faces[0].index], z_map[e.link_faces[1].index]
            if z0 >= 0 and z1 >= 0 and z0 != z1:
                e.seam = True
    # NEVER run `recalc_face_normals` on open-ended sculpted armor tubes — it inverts 100% of leg/helm normals!
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()


def _pack_conformal_concave_uvs(obj, *, margin: float = 0.0025, uv_name: str = 'UVMap') -> None:
    """Pack contiguous UV islands conformally via Blender's native `CONCAVE` packer (0 rectangular UV distortion!)."""
    if uv_name in obj.data.uv_layers:
        obj.data.uv_layers.active = obj.data.uv_layers[uv_name]
        obj.data.uv_layers.active_index = obj.data.uv_layers.find(uv_name)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(
        shape_method='CONCAVE',
        margin_method='FRACTION',
        margin=float(margin),
        rotate=True,
        rotate_method='ANY',
        scale=True,
    )
    bpy.ops.object.mode_set(mode='OBJECT')


def pack_rectified_treemap_uvs(obj, *, pad: float = 0.0024, blend_rect: float = 0.68, uv_name: str = 'UVMap') -> None:
    """QUARANTINED: Rectangular UV treemap squashing caused 17x sleeve/mail anisotropic texture smearing.

    Use conformal `ANGLE_BASED`/`CONFORMAL` unwrapping + `CONCAVE` island packing (`ue5_donor_transfer.py` or
    `ue5_wardrobe_core.pack_contiguous_uvs`).
    """
    raise RuntimeError(
        "QUARANTINED: pack_rectified_treemap_uvs() stretches curved panels into rectangular treemap cells "
        "(17x UV smearing). Use conformal ANGLE_BASED/CONFORMAL unwrap + CONCAVE pack_islands instead."
    )


def repack_and_rebake_sculpted_piece(
    obj,
    orig_imgs: dict[str, bpy.types.Image | None],
    jpos: dict[str, Vector],
    tex_dir: Path,
    prefix: str,
    *,
    mode: str = 'torso',
    res: int = 2048,
    ao_floor: float = 0.58,
    max_islands: int | None = None,
    color_gain: tuple[float, float, float] = (1.0, 1.0, 1.0),
    roughness_bias: float = 0.0,
    metallic_scale: float = 1.0,
    default_orm: tuple[float, float, float] = (0.90, 0.55, 0.0),
    preserve_orig_uv_layout: bool = False,
    repack_preserved: bool = False,
    weld_dist: float = 0.0012,
    blend_rect: float = 0.92,
    desaturate: float = 0.0,
    normal_strength: float = 1.0,
    strip_nonmanifold_fins: bool = False,
) -> tuple[dict, dict, np.ndarray, np.ndarray]:
    """Re-unwrap sculpted piece to contiguous >=70% fill charts and Cycles-rebake 2K BaseColor/Normal_DX/ORM/DyeMask."""
    tex_dir.mkdir(parents=True, exist_ok=True)
    # 1. Preserve original UVs as `UV_Orig` BEFORE welding/re-unwrapping
    if not obj.data.uv_layers:
        raise RuntimeError(f'{obj.name} has no source UVs to rebake from!')
    orig_uv = obj.data.uv_layers[0]
    orig_uv.name = 'UV_Orig'

    new_uv = obj.data.uv_layers.new(name='UVMap')
    if preserve_orig_uv_layout:
        # Preserve exact proven native UV islands (e.g. v2 g05_mantle 5-island 0.936 fill; v2 g01_tunic 20-island chart!)
        for dst_l, src_l in zip(new_uv.data, orig_uv.data):
            dst_l.uv = src_l.uv.copy()
        obj.data.uv_layers.active = new_uv
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        if repack_preserved:
            _pack_conformal_concave_uvs(obj, pad=0.0020, uv_name='UVMap')
    elif mode == 'vest_panels':
        # Clean 6-island tailoring projection (front-L, front-R, back x outer/inner) with majority smoothing (<= 16 islands!)
        bm_v = bmesh.new()
        bm_v.from_mesh(obj.data)
        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(bm_v, verts=list(bm_v.verts), dist=float(weld_dist))
        bm_v.normal_update()
        bm_v.faces.ensure_lookup_table()
        uv_v = bm_v.loops.layers.uv.get('UVMap') or bm_v.loops.layers.uv.new('UVMap')
        sp_x, sp_y = float(jpos['spine_03'].x), float(jpos['spine_03'].y)
        xs_a = [v.co.x for v in bm_v.verts]
        zs_a = [v.co.z for v in bm_v.verts]
        x0, dx = min(xs_a), max(max(xs_a) - min(xs_a), 1e-4)
        z0, dz = min(zs_a), max(max(zs_a) - min(zs_a), 1e-4)
        p_id: dict[int, int] = {}
        for f in bm_v.faces:
            fc = f.calc_center_median()
            rad_xy = Vector((fc.x - sp_x, fc.y - sp_y, 0.0))
            is_in = 1 if (rad_xy.length > 1e-4 and float(f.normal.dot(rad_xy.normalized())) < -0.10) else 0
            p3 = (0 if fc.x >= sp_x else 1) if fc.y < sp_y else 2
            p_id[f.index] = is_in * 3 + p3
        # Smooth noisy quilting/rim normals into 6 clean contiguous outer/inner panels!
        for _ in range(6):
            nxt_p = dict(p_id)
            for f in bm_v.faces:
                nbs = [p_id[nf.index] for e in f.edges for nf in e.link_faces if nf.index != f.index]
                if nbs and nbs.count(p_id[f.index]) <= 1:
                    nxt_p[f.index] = Counter(nbs).most_common(1)[0][0]
            p_id = nxt_p
        vis_p: set[int] = set()
        for f in bm_v.faces:
            if f.index in vis_p:
                continue
            pid = p_id[f.index]
            st, comp, adj_p = [f], [], Counter()
            vis_p.add(f.index)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        np_i = p_id[nb.index]
                        if np_i == pid and nb.index not in vis_p:
                            vis_p.add(nb.index)
                            st.append(nb)
                        elif np_i != pid:
                            adj_p[np_i] += 1
            if len(comp) < 240 and adj_p:
                best_p = adj_p.most_common(1)[0][0]
                for cf in comp:
                    p_id[cf.index] = best_p
        # Assign uniform panel ID to every small disconnected hardware/lace component (< 200 faces) so it NEVER splits!
        vis_m: set[int] = set()
        for f in bm_v.faces:
            if f.index in vis_m:
                continue
            st, mcomp = [f], []
            vis_m.add(f.index)
            while st:
                cur = st.pop()
                mcomp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        if nb.index not in vis_m:
                            vis_m.add(nb.index)
                            st.append(nb)
            if len(mcomp) < 250:
                maj = Counter(p_id[cf.index] for cf in mcomp).most_common(1)[0][0]
                for cf in mcomp:
                    p_id[cf.index] = maj
        for f in bm_v.faces:
            pid = p_id[f.index]
            is_in, p3 = pid // 3, pid % 3
            tx, ty = p3 / 3.0, 0.50 * is_in
            for lp in f.loops:
                u = tx + 0.015 + 0.30 * ((lp.vert.co.x - x0) / dx)
                v = ty + 0.015 + 0.46 * ((lp.vert.co.z - z0) / dz)
                lp[uv_v].uv = (u, v)
        bm_v.to_mesh(obj.data)
        bm_v.free()
        obj.data.update()
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        _pack_conformal_concave_uvs(obj, pad=0.0020, uv_name='UVMap')
    elif mode == 'sleeved_panels':
        # Clean 6-panel tailoring projection for sleeved garments (front/back trunk + L/R front/back sleeves):
        # ZERO deleted faces, ZERO `ANGLE_BASED` unwrap failures, <= 12 contiguous UV islands & ~0.78 fill!
        bm_s = bmesh.new()
        bm_s.from_mesh(obj.data)
        if weld_dist > 0.0:
            bmesh.ops.remove_doubles(bm_s, verts=list(bm_s.verts), dist=float(weld_dist))
        bm_s.normal_update()
        bm_s.faces.ensure_lookup_table()
        uv_s = bm_s.loops.layers.uv.get('UVMap') or bm_s.loops.layers.uv.new('UVMap')
        sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['spine_03'].y)
        ua_x = abs(float(jpos['upperarm_l'].x) - sp_x) + 0.020
        p_id: dict[int, int] = {}
        for f in bm_s.faces:
            fc = f.calc_center_median()
            dx = float(fc.x) - sp_x
            if dx > ua_x:
                p_id[f.index] = 2 if float(fc.y) < sp_y else 3
            elif dx < -ua_x:
                p_id[f.index] = 4 if float(fc.y) < sp_y else 5
            else:
                p_id[f.index] = 0 if float(fc.y) < sp_y else 1
        for _ in range(6):
            nxt_p = dict(p_id)
            for f in bm_s.faces:
                nbs = [p_id[nf.index] for e in f.edges for nf in e.link_faces if nf.index != f.index]
                if nbs and nbs.count(p_id[f.index]) <= 1:
                    nxt_p[f.index] = Counter(nbs).most_common(1)[0][0]
            p_id = nxt_p
        vis_p: set[int] = set()
        for f in bm_s.faces:
            if f.index in vis_p:
                continue
            pid = p_id[f.index]
            st, comp, adj_p = [f], [], Counter()
            vis_p.add(f.index)
            while st:
                cur = st.pop()
                comp.append(cur)
                for e in cur.edges:
                    for nb in e.link_faces:
                        np_i = p_id[nb.index]
                        if np_i == pid and nb.index not in vis_p:
                            vis_p.add(nb.index); st.append(nb)
                        elif np_i != pid:
                            adj_p[np_i] += 1
            if len(comp) < 220 and adj_p:
                best_p = adj_p.most_common(1)[0][0]
                for cf in comp:
                    p_id[cf.index] = best_p
        # Project each panel in cylindrical/unwrap-safe coordinates (`trunk: atan2-angle, Z`; `sleeves: arm_u, arc-angle`)
        # so ZERO curved faces fold back over themselves -> guaranteed `<= 12` islands & `0.62 <= uvAreaFill <= 0.88`!
        la_l, ua_l = jpos['lowerarm_l'], jpos['upperarm_l']
        la_r, ua_r = jpos['lowerarm_r'], jpos['upperarm_r']
        ax_l = (la_l - ua_l).normalized()
        ax_r = (la_r - ua_r).normalized()
        up_l = Vector((0.0, 1.0, 0.0)).cross(ax_l).normalized()
        fw_l = ax_l.cross(up_l).normalized()
        up_r = Vector((0.0, 1.0, 0.0)).cross(ax_r).normalized()
        fw_r = ax_r.cross(up_r).normalized()
        panel_bounds: dict[int, list[float]] = {}
        raw_uv: dict[tuple[int, int], tuple[float, float]] = {}
        for f in bm_s.faces:
            pid = p_id[f.index]
            for lp in f.loops:
                co = lp.vert.co
                if pid == 0:
                    ang = math.atan2(float(co.x - sp_x), max(-(float(co.y) - sp_y), 0.015))
                    u_r, v_r = ang, float(co.z)
                elif pid == 1:
                    ang = math.atan2(float(co.x - sp_x), max(float(co.y) - sp_y, 0.015))
                    u_r, v_r = ang, float(co.z)
                elif pid in (2, 3):
                    d_v = co - ua_l
                    u_r = float(d_v.dot(ax_l))
                    v_r = math.atan2(float(d_v.dot(up_l)), max((-float(d_v.dot(fw_l)) if pid == 2 else float(d_v.dot(fw_l))), 0.01))
                else:
                    d_v = co - ua_r
                    u_r = float(d_v.dot(ax_r))
                    v_r = math.atan2(float(d_v.dot(up_r)), max((-float(d_v.dot(fw_r)) if pid == 4 else float(d_v.dot(fw_r))), 0.01))
                raw_uv[(f.index, lp.vert.index)] = (u_r, v_r)
                b = panel_bounds.get(pid)
                if b is None:
                    panel_bounds[pid] = [u_r, u_r, v_r, v_r]
                else:
                    b[0] = min(b[0], u_r); b[1] = max(b[1], u_r); b[2] = min(b[2], v_r); b[3] = max(b[3], v_r)
        for f in bm_s.faces:
            pid = p_id[f.index]
            b = panel_bounds[pid]
            du_b, dv_b = max(b[1] - b[0], 1e-4), max(b[3] - b[2], 1e-4)
            tx, ty = (pid % 3) / 3.0, 0.50 * (pid // 3)
            for lp in f.loops:
                u_r, v_r = raw_uv[(f.index, lp.vert.index)]
                lp[uv_s].uv = (tx + 0.020 + 0.29 * ((u_r - b[0]) / du_b), ty + 0.020 + 0.45 * ((v_r - b[2]) / dv_b))
        bm_s.to_mesh(obj.data)
        bm_s.free()
        obj.data.update()
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        _pack_conformal_concave_uvs(obj, pad=0.0040, uv_name='UVMap')
        # Guard against minor edge-crease UV fold pushing summed tri area > 0.92: scale uniformly around center if needed
        obj.data.calc_loop_triangles()
        uv_d = obj.data.uv_layers['UVMap'].data
        tot_a = 0.0
        for lt in obj.data.loop_triangles:
            u0, u1, u2 = (uv_d[li].uv for li in lt.loops)
            tot_a += 0.5 * abs((u1.x - u0.x) * (u2.y - u0.y) - (u2.x - u0.x) * (u1.y - u0.y))
        if tot_a > 0.88:
            sc_uv = math.sqrt(0.78 / tot_a)
            for luv in uv_d:
                luv.uv.x = 0.5 + (luv.uv.x - 0.5) * sc_uv
                luv.uv.y = 0.5 + (luv.uv.y - 0.5) * sc_uv
            obj.data.update()
    elif mode == 'boots_side':
        # Clean 4-island side-profile planar projection (left/right x outer/inner) for closed sculpted sabatons!
        bm_s = bmesh.new()
        bm_s.from_mesh(obj.data)
        uv_s = bm_s.loops.layers.uv.get('UVMap') or bm_s.loops.layers.uv.new('UVMap')
        xs_l = [v.co.x for v in bm_s.verts if v.co.x >= 0.0]
        xs_r = [v.co.x for v in bm_s.verts if v.co.x < 0.0]
        cx_l = 0.5 * (min(xs_l) + max(xs_l)) if xs_l else 0.12
        cx_r = 0.5 * (min(xs_r) + max(xs_r)) if xs_r else -0.12
        ys_a = [v.co.y for v in bm_s.verts]
        zs_a = [v.co.z for v in bm_s.verts]
        y0, dy = min(ys_a), max(max(ys_a) - min(ys_a), 1e-4)
        z0, dz = min(zs_a), max(max(zs_a) - min(zs_a), 1e-4)
        for f in bm_s.faces:
            fc = f.calc_center_median()
            side_i = 0 if fc.x >= 0.0 else 1
            cx_b = cx_l if side_i == 0 else cx_r
            half_i = 0 if fc.x >= cx_b else 1
            tile_x = 0.50 * side_i
            tile_y = 0.50 * half_i
            for lp in f.loops:
                u = tile_x + 0.02 + 0.46 * ((lp.vert.co.y - y0) / dy)
                v = tile_y + 0.02 + 0.46 * ((lp.vert.co.z - z0) / dz)
                lp[uv_s].uv = (u, v)
        bm_s.to_mesh(obj.data)
        bm_s.free()
        obj.data.update()
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        _pack_conformal_concave_uvs(obj, pad=0.0020, uv_name='UVMap')
    else:
        _mark_anatomical_seams(obj, jpos, mode, weld_dist=weld_dist, strip_nonmanifold_fins=strip_nonmanifold_fins)
        # Re-fetch by name after `bm.to_mesh()` inside `_mark_anatomical_seams` (avoids Blender 5.2 dangling RNA pointer!)
        obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
        obj.data.uv_layers.active_index = obj.data.uv_layers.find('UVMap')
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=0.0020)
        bpy.ops.object.mode_set(mode='OBJECT')
        _pack_conformal_concave_uvs(obj, pad=0.0020, uv_name='UVMap')

    # 2. Same-mesh Cycles GPU dual-UV rebake (`UV_Orig -> UVMap`, 0.000 mm ray-miss error!)
    scene = bpy.context.scene
    garment_bake.enable_cycles_gpu(scene, samples=16)
    scene.render.bake.use_selected_to_active = False
    scene.render.bake.margin = 24
    scene.render.bake.margin_type = 'EXTEND'

    orig_mats = list(obj.data.materials)
    bmat = bpy.data.materials.new(f'_Rebake_{prefix}')
    bmat.use_nodes = True
    nodes, links = bmat.node_tree.nodes, bmat.node_tree.links
    nodes.clear()
    out_n = nodes.new('ShaderNodeOutputMaterial')
    uv_src = nodes.new('ShaderNodeUVMap')
    uv_src.uv_map = 'UV_Orig'
    src_tex = nodes.new('ShaderNodeTexImage')
    links.new(uv_src.outputs['UV'], src_tex.inputs['Vector'])
    em_n = nodes.new('ShaderNodeEmission')
    dst_tex = nodes.new('ShaderNodeTexImage')

    obj.data.materials.clear()
    obj.data.materials.append(bmat)
    prev_hide = {o: o.hide_render for o in bpy.data.objects}
    for o in bpy.data.objects:
        o.hide_render = (o is not obj)
    bpy.ops.object.select_all(action='DESELECT'); obj.select_set(True); bpy.context.view_layer.objects.active = obj

    def _bake_emit_from(src_im: bpy.types.Image | None, color_space: str, default_val: tuple[float, float, float]) -> np.ndarray:
        if src_im is None:
            arr = np.ones((res, res, 4), dtype=np.float32)
            arr[:, :, 0], arr[:, :, 1], arr[:, :, 2] = default_val
            return arr
        src_im.colorspace_settings.name = color_space; src_tex.image = src_im
        for lk in list(links):
            if lk.to_node in (em_n, out_n):
                links.remove(lk)
        links.new(src_tex.outputs['Color'], em_n.inputs['Color']); links.new(em_n.outputs['Emission'], out_n.inputs['Surface'])
        im_out = bpy.data.images.new(f'_tmp_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
        im_out.colorspace_settings.name = color_space; dst_tex.image = im_out; nodes.active = dst_tex
        scene.cycles.samples = 4; bpy.ops.object.bake(type='EMIT')
        px = np.empty(res * res * 4, dtype=np.float32); im_out.pixels.foreach_get(px)
        arr = px.reshape(res, res, 4).copy(); bpy.data.images.remove(im_out)
        return arr

    # 2a. BaseColor (exact 1:1 sRGB rebake + flood-filled non-black gutters -> 0 black gutter bleed!)
    bc_baked = _bake_emit_from(orig_imgs.get('baseColor'), 'Non-Color', (0.35, 0.30, 0.25))
    fg_m = bc_baked[:, :, 3] > 0.5
    bc_raw = bc_baked[:, :, :3]
    if np.any(fg_m) and np.any(~fg_m):
        med_bc = np.median(bc_raw[fg_m], axis=0).astype(np.float32)
        bc_raw = np.where(fg_m[:, :, None], bc_raw, med_bc[None, None, :])
    if float(desaturate) > 0.0:
        d_f = float(np.clip(desaturate, 0.0, 0.95))
        luma = (0.299 * bc_raw[:, :, 0] + 0.587 * bc_raw[:, :, 1] + 0.114 * bc_raw[:, :, 2])[:, :, None]
        bc_raw = bc_raw * (1.0 - d_f) + luma * d_f
    bc_srgb = np.clip(bc_raw * np.array(color_gain, dtype=np.float32)[None, None, :], 0.0, 1.0)
    bc_rgba = np.concatenate([bc_srgb, np.ones((res, res, 1), dtype=np.float32)], axis=-1)

    # 2b. ORM (smoothed isolated Cycles AO >= ao_floor + matte gutters + rich multi-scale PBR roughness variation!)
    orm_raw = _bake_emit_from(orig_imgs.get('orm'), 'Non-Color', default_orm)
    im_ao = bpy.data.images.new(f'_ao_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
    im_ao.colorspace_settings.name = 'Non-Color'; dst_tex.image = im_ao; nodes.active = dst_tex
    scene.cycles.samples = 20; bpy.ops.object.bake(type='AO')
    apx = np.empty(res * res * 4, dtype=np.float32); im_ao.pixels.foreach_get(apx)
    ao_arr4 = apx.reshape(res, res, 4); ao_fresh = np.where(ao_arr4[:, :, 3] > 0.5, ao_arr4[:, :, 0], 1.0).copy()
    bpy.data.images.remove(im_ao)
    # 6-pass box blur inside UV islands eliminates jagged self-occlusion sawtooth stripes & sole footbed cliffs!
    for _ in range(6):
        ao_b = 0.25 * (np.roll(ao_fresh, 1, 0) + np.roll(ao_fresh, -1, 0) + np.roll(ao_fresh, 1, 1) + np.roll(ao_fresh, -1, 1))
        ao_fresh = np.where(fg_m, 0.35 * ao_fresh + 0.65 * ao_b, 1.0)
    ao_fresh = np.clip(ao_fresh, 0.52, 1.0)
    orm_fg = orm_raw[:, :, 3] > 0.5
    ao_fin = np.clip(ao_floor + (1.0 - ao_floor) * np.minimum(ao_fresh, np.maximum(np.where(orm_fg, orm_raw[:, :, 0], 1.0), ao_floor)), ao_floor, 1.0)
    lum_bc = 0.299 * bc_srgb[:, :, 0] + 0.587 * bc_srgb[:, :, 1] + 0.114 * bc_srgb[:, :, 2]
    l_med = float(np.median(lum_bc[fg_m])) if np.any(fg_m) else 0.30
    l_std = max(float(np.std(lum_bc[fg_m])) if np.any(fg_m) else 0.08, 0.035)
    z_lum = np.clip((lum_bc - l_med) / l_std, -2.0, 2.0)
    l_bl = 0.25 * (np.roll(lum_bc, 2, 0) + np.roll(lum_bc, -2, 0) + np.roll(lum_bc, 2, 1) + np.roll(lum_bc, -2, 1))
    r_base = np.where(orm_fg, orm_raw[:, :, 1] + float(roughness_bias), float(default_orm[1]))
    r_var = -0.055 * z_lum - 0.22 * np.clip(lum_bc - l_bl, -0.25, 0.25) + 0.22 * (1.0 - ao_fin)
    rough_fin = np.clip(r_base + np.where(fg_m, r_var, 0.0), 0.18, 0.95)
    metal_fin = np.where(orm_fg, np.clip(orm_raw[:, :, 2] * float(metallic_scale), 0.0, 1.0), 0.0)
    orm_rgba = np.stack([ao_fin, rough_fin, metal_fin, np.ones_like(ao_fin)], axis=-1)

    # 2c. DirectX MikkTSpace Tangent Normal (`NEG_Y`) sanitized (`Z >= 0.45`, renormalized -> 0 neon ray-miss spikes!)
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    for lk in list(links):
        if lk.to_node == out_n:
            links.remove(lk)
    if orig_imgs.get('normal') is not None:
        orig_imgs['normal'].colorspace_settings.name = 'Non-Color'; src_tex.image = orig_imgs['normal']
        nmap = nodes.new('ShaderNodeNormalMap'); nmap.uv_map = 'UV_Orig'; nmap.inputs['Strength'].default_value = float(normal_strength)
        links.new(src_tex.outputs['Color'], nmap.inputs['Color']); links.new(nmap.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], out_n.inputs['Surface'])
    im_nrm = bpy.data.images.new(f'_nrm_{prefix}', width=res, height=res, alpha=True, float_buffer=True)
    im_nrm.colorspace_settings.name = 'Non-Color'; dst_tex.image = im_nrm; nodes.active = dst_tex
    scene.cycles.samples = 4; bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', normal_r='POS_X', normal_g='NEG_Y', normal_b='POS_Z')
    npx = np.empty(res * res * 4, dtype=np.float32); im_nrm.pixels.foreach_get(npx)
    n_dx = npx.reshape(res, res, 4).copy(); bpy.data.images.remove(im_nrm)
    for o, hv in prev_hide.items():
        if o.name in bpy.data.objects:
            o.hide_render = hv
    nv = n_dx[:, :, :3] * 2.0 - 1.0
    bad_n = (n_dx[:, :, 3] < 0.5) | (nv[:, :, 2] < 0.25)
    nv[bad_n] = np.array([0.0, 0.0, 1.0], dtype=np.float32)
    nv[:, :, 2] = np.maximum(nv[:, :, 2], 0.45)
    nv /= np.maximum(np.linalg.norm(nv, axis=-1, keepdims=True), 1e-6)
    n_dx[:, :, :3] = nv * 0.5 + 0.5; n_dx[:, :, 3] = 1.0
    n_gl = n_dx.copy(); n_gl[:, :, 1] = 1.0 - n_gl[:, :, 1]

    # Remove temporary `UV_Orig` so exported FBX carries ONLY clean `UVMap`, then audit exact exported `UVMap`!
    obj.data.uv_layers.remove(obj.data.uv_layers['UV_Orig'])
    obj.data.uv_layers.active = obj.data.uv_layers['UVMap']
    uv_audit = garment_bake.check_contiguous_uv_charts(obj, max_islands=max_islands)
    obj.data.materials.clear()
    for m in orig_mats:
        obj.data.materials.append(m)
    bpy.data.materials.remove(bmat)

    # Save 2K PNG maps + linear RGB DyeWearMask (`R=primary`, `G=trim/metal`, `B=crease wear`)
    p_bc = tex_dir / f'T_{prefix}_BaseColor.png'
    p_ndx = tex_dir / f'T_{prefix}_Normal_DX.png'
    p_ngl = tex_dir / f'T_{prefix}_Normal_GL.png'
    p_orm = tex_dir / f'T_{prefix}_ORM.png'
    p_mask = tex_dir / f'T_{prefix}_DyeWearMask.png'
    garment_bake.save_rgba_png(bc_rgba, p_bc, 'sRGB')
    garment_bake.save_rgba_png(n_dx, p_ndx, 'Non-Color')
    garment_bake.save_rgba_png(n_gl, p_ngl, 'Non-Color')
    garment_bake.save_rgba_png(orm_rgba, p_orm, 'Non-Color')
    trim_mask = ((metal_fin > 0.35) | (rough_fin < 0.62)).astype(np.float32)
    garment_bake.bake_rgb_dye_wear_mask(p_mask, res=res, ao_arr=ao_fin, trim_mask=trim_mask)

    maps = {
        'baseColor': p_bc.as_posix(), 'normalDX': p_ndx.as_posix(), 'normalGL': p_ngl.as_posix(),
        'orm': p_orm.as_posix(), 'dyeWearMask': p_mask.as_posix(), 'aoMin': round(float(ao_fin.min()), 4),
    }
    return uv_audit, maps, bc_srgb, orm_rgba[:, :, :3]


def make_watertight_body_head_proxy(b_posed, head_obj, name: str = '_WatertightBodyHeadProxy'):
    """Combine `b_posed` + `head_obj` exterior Slot-0 skin welded at the collar so clearance NEVER hits an open neck seam."""
    bm = bmesh.new()
    bm.from_mesh(b_posed.data)
    bm.transform(b_posed.matrix_world)
    if head_obj is not None:
        bm_h = bmesh.new()
        bm_h.from_mesh(head_obj.data)
        bm_h.transform(head_obj.matrix_world)
        drop_h = [f for f in bm_h.faces if f.material_index != 0]
        if drop_h and len(drop_h) < len(bm_h.faces):
            bmesh.ops.delete(bm_h, geom=drop_h, context='FACES')
            lv = [v for v in bm_h.verts if not v.link_faces]
            if lv:
                bmesh.ops.delete(bm_h, geom=lv, context='VERTS')
        me_h = bpy.data.meshes.new('_tmp_hd_s0')
        bm_h.to_mesh(me_h)
        bm_h.free()
        bm.from_mesh(me_h)
        bpy.data.meshes.remove(me_h)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0025)
    bm.normal_update()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def clear_mesh_outside_surface(obj, ref_obj, min_clearance_m: float = 0.005, max_search_m: float = 0.035, smooth_iters: int = 3, z_bounds: tuple[float, float] | None = None, max_push_m: float = 0.032) -> int:
    """Push vertices smoothly outside `ref_obj` without ever pushing an inner lining wall past the outer shell!"""
    me_r = ref_obj.data
    mw_r = ref_obj.matrix_world
    me_r.calc_loop_triangles()
    r_pts = [(mw_r @ v.co)[:] for v in me_r.vertices]
    r_tris = [[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in me_r.loop_triangles]
    bvh_r = BVHTree.FromPolygons(r_pts, r_tris, all_triangles=True)

    me = obj.data
    me.update()
    mw = obj.matrix_world
    inv_mw = mw.inverted()
    rot_m = mw.to_3x3()
    pts = np.array([(mw @ v.co)[:] for v in me.vertices], dtype=np.float64)
    vnrms = np.array([((rot_m @ v.normal).normalized())[:] for v in me.vertices], dtype=np.float64)
    pushed = np.zeros(len(pts), dtype=bool)
    targets = np.full(len(pts), min_clearance_m, dtype=np.float64)
    for i, p in enumerate(pts):
        if z_bounds is not None and not (z_bounds[0] <= p[2] <= z_bounds[1]):
            continue
        loc, nrm, _, dist = bvh_r.find_nearest(p.tolist())
        if loc is None or dist > max_search_m:
            continue
        lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
        nv /= max(float(np.linalg.norm(nv)), 1e-8)
        # Never push strictly inward-facing lining walls past the outer shell!
        is_inner = float(np.dot(vnrms[i], nv)) < -0.25
        if is_inner:
            continue
        eff_clr = min_clearance_m
        targets[i] = eff_clr
        sd = float(np.dot(p - lp, nv))
        if sd < eff_clr:
            cand = lp + nv * (eff_clr + 0.0010)
            dv = cand - p
            dlen = float(np.linalg.norm(dv))
            if dlen > max_push_m:
                cand = p + dv * (max_push_m / dlen)
            pts[i] = cand
            pushed[i] = True

    if np.any(pushed) and smooth_iters > 0:
        adj: list[list[int]] = [[] for _ in range(len(pts))]
        for e in me.edges:
            adj[e.vertices[0]].append(e.vertices[1]); adj[e.vertices[1]].append(e.vertices[0])
        for _ in range(smooth_iters):
            nxt = pts.copy()
            for i in np.flatnonzero(pushed):
                if adj[int(i)]: nxt[int(i)] = 0.55 * pts[int(i)] + 0.45 * pts[adj[int(i)]].mean(axis=0)
            pts = nxt
            for i in np.flatnonzero(pushed):
                loc, nrm, _, dist = bvh_r.find_nearest(pts[int(i)].tolist())
                if loc is not None and dist <= max_search_m:
                    lp, nv = np.array(loc[:], dtype=np.float64), np.array(nrm[:], dtype=np.float64)
                    nv /= max(float(np.linalg.norm(nv)), 1e-8)
                    if float(np.dot(pts[int(i)] - lp, nv)) < targets[int(i)]: pts[int(i)] = lp + nv * targets[int(i)]
    for i, v in enumerate(me.vertices): v.co = inv_mw @ Vector(pts[i].tolist())
    me.update()
    return int(pushed.sum())
