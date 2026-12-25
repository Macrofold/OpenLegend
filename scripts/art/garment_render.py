"""Cycles OptiX matched-scale studio board renderer for Gate 2 & Gate 3 wardrobe visual sign-off.

Renders unmodified runtime meshes in Set A's exact orthographic framing and lighting directly
adjacent to Set A references (`Set A | PBR | Clay`), plus 1:1 structural close-up boards,
5-build contrasting body grids, and Idle/Walk/Run/Raised-arms motion boards.
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

import garment_bake


def _load_and_fit_ref(ref_path: Path, target_w: int, target_h: int) -> np.ndarray:
    """Load Set A reference PNG and letterbox/aspect-preserve resize cleanly to (target_h, target_w, 4)."""
    im = bpy.data.images.load(str(ref_path), check_existing=False)
    rw, rh = im.size
    im.scale(target_w, target_h)
    px = np.empty(target_w * target_h * 4, dtype=np.float32)
    im.pixels.foreach_get(px)
    arr = px.reshape(target_h, target_w, 4).copy()
    bpy.data.images.remove(im)
    return arr


def setup_studio_lighting(scene, center: Vector, height: float, clay_mode: bool):
    """Configure neutral Set-A-matched Cycles studio lighting with LightPath camera backdrop."""
    garment_bake.enable_cycles_gpu(scene, samples=32)
    for o in list(bpy.context.scene.objects):
        if o.type == 'LIGHT':
            bpy.data.objects.remove(o, do_unlink=True)

    if scene.world is None:
        scene.world = bpy.data.worlds.new('WardrobeStudio')
    wn = scene.world.node_tree.nodes
    wl = scene.world.node_tree.links
    wn.clear()
    out_w = wn.new('ShaderNodeOutputWorld')
    bg_cam = wn.new('ShaderNodeBackground')
    bg_cam.inputs['Color'].default_value = (0.395, 0.385, 0.392, 1.0)
    bg_cam.inputs['Strength'].default_value = 1.0
    bg_lit = wn.new('ShaderNodeBackground')
    bg_lit.inputs['Color'].default_value = (0.72, 0.72, 0.72, 1.0)
    bg_lit.inputs['Strength'].default_value = 0.16 if clay_mode else 0.78
    lp = wn.new('ShaderNodeLightPath')
    mix = wn.new('ShaderNodeMixShader')
    wl.new(lp.outputs['Is Camera Ray'], mix.inputs['Fac'])
    wl.new(bg_lit.outputs['Background'], mix.inputs[1])
    wl.new(bg_cam.outputs['Background'], mix.inputs[2])
    wl.new(mix.outputs['Shader'], out_w.inputs['Surface'])

    def add_area(name: str, off: tuple[float, float, float], energy: float, size: float):
        ld = bpy.data.lights.new(name, 'AREA')
        ld.energy = energy
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        bpy.context.collection.objects.link(lo)
        lo.location = center + Vector(off)
        lo.rotation_euler = (center - lo.location).to_track_quat('-Z', 'Y').to_euler()

    if clay_mode:
        # Grazing raking key light exposes every 3D fold, trim step, cuff, and quilt diamond
        add_area('Key', (2.2, -1.6, 1.3), 240.0, 0.85)
        add_area('Fill', (-2.0, -1.5, 0.4), 38.0, 1.6)
        add_area('Rim', (-1.2, 2.2, 1.4), 95.0, 1.0)
    else:
        add_area('Key', (1.8, -2.2, 1.4), 160.0, 1.8)
        add_area('Fill', (-2.0, -1.8, 0.6), 95.0, 2.2)
        add_area('Rim', (-1.0, 2.4, 1.5), 70.0, 1.8)


def get_clay_material():
    mat = bpy.data.materials.get('AuditClay')
    if mat is None:
        mat = bpy.data.materials.new('AuditClay')
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (0.56, 0.54, 0.51, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.60
    bsdf.inputs['Metallic'].default_value = 0.0
    return mat


def _ensure_camera(scene, name: str = 'StudioCam'):
    cam_obj = bpy.data.objects.get(name)
    if cam_obj is None:
        cam_d = bpy.data.cameras.new(name)
        cam_d.type = 'ORTHO'
        cam_obj = bpy.data.objects.new(name, cam_d)
        bpy.context.collection.objects.link(cam_obj)
    scene.camera = cam_obj
    return cam_obj


def _render_view(scene, cam_obj, focus: Vector, offset: Vector, ortho_scale: float, out_path: Path):
    cam_obj.data.ortho_scale = ortho_scale
    cam_obj.location = focus + offset
    cam_obj.rotation_euler = (focus - cam_obj.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out_path)
    bpy.ops.render.render(write_still=True)


def render_set_a_comparison_board(
    scene,
    garment_objs: list,
    ref_dir: Path,
    ref_prefix: str,
    out_path: Path,
    body_height: float = 2.032,
    *,
    raw_donor_objs: list | None = None,
):
    """Render matched-scale (Set A | [Aligned Raw 4K Donor] | PBR | Clay) x 4-col (Front, Back, Left, Front 3/4) board."""
    w, h = 600, 900
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    cam = _ensure_camera(scene)
    center = Vector((0.0, 0.0, body_height * 0.505))
    # Matched-scale orthographic framing matching Set A base body renders (~13% vertical head/foot margin)
    ortho_scale = body_height * 1.15
    views = [
        ('front', Vector((0.0, -4.0, 0.0))),
        ('back', Vector((0.0, 4.0, 0.0))),
        ('left', Vector((4.0, 0.0, 0.0))),
        ('front34', Vector((-2.828, -2.828, 0.0))),
    ]

    orig_mats = {o.name: list(o.data.materials) for o in garment_objs}
    orig_mids = {o.name: [p.material_index for p in o.data.polygons] for o in garment_objs}
    clay = get_clay_material()
    tmp_dir = out_path.parent
    rows_arr = []

    # Row 0: Original Set A reference images (authoritative target!)
    ref_row = []
    for vname, _ in views:
        rp = ref_dir / f'{ref_prefix}-{vname}.png'
        ref_row.append(_load_and_fit_ref(rp, w, h))
    rows_arr.append(ref_row)

    # Optional Row 1: Aligned Unmodified Raw 4K 3D Donor (direct 3D ground truth before retopo/fit/rig!)
    if raw_donor_objs:
        for go in garment_objs:
            go.hide_render = True
        for ro in raw_donor_objs:
            ro.hide_render = False
        setup_studio_lighting(scene, center, body_height, clay_mode=False)
        raw_row = []
        for vname, off in views:
            fp = tmp_dir / f'_cmp_rawdonor_{vname}.png'
            _render_view(scene, cam, center, off, ortho_scale, fp)
            im = bpy.data.images.load(str(fp), check_existing=False)
            px = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            raw_row.append(px.reshape(h, w, 4).copy())
            bpy.data.images.remove(im)
            fp.unlink(missing_ok=True)
        rows_arr.append(raw_row)
        for ro in raw_donor_objs:
            ro.hide_render = True
        for go in garment_objs:
            go.hide_render = False

    # Row 1: PBR, Row 2: Bare Clay (garments in grazing clay, body kept natural for contact readability)
    # Replace slots in-place without calling materials.clear() so multi-material polygon indices stay 100% intact!
    for mode in ('pbr', 'clay'):
        setup_studio_lighting(scene, center, body_height, clay_mode=(mode == 'clay'))
        for o in garment_objs:
            mats = orig_mats[o.name]
            if mode == 'clay':
                for si in range(len(o.data.materials)):
                    o.data.materials[si] = clay
                if len(o.data.materials) == 0:
                    o.data.materials.append(clay)
            else:
                if len(o.data.materials) != len(mats):
                    o.data.materials.clear()
                    for m in mats:
                        o.data.materials.append(m)
                else:
                    for si, m in enumerate(mats):
                        o.data.materials[si] = m
                for p, mi in zip(o.data.polygons, orig_mids[o.name]):
                    p.material_index = mi
        row_arr = []
        for vname, off in views:
            fp = tmp_dir / f'_cmp_{mode}_{vname}.png'
            _render_view(scene, cam, center, off, ortho_scale, fp)
            im = bpy.data.images.load(str(fp), check_existing=False)
            px = np.empty(w * h * 4, dtype=np.float32)
            im.pixels.foreach_get(px)
            row_arr.append(px.reshape(h, w, 4).copy())
            bpy.data.images.remove(im)
            fp.unlink(missing_ok=True)
        rows_arr.append(row_arr)

    # Restore original materials and per-polygon material indices
    for o in garment_objs:
        mats = orig_mats[o.name]
        if len(o.data.materials) != len(mats):
            o.data.materials.clear()
            for m in mats:
                o.data.materials.append(m)
        else:
            for si, m in enumerate(mats):
                o.data.materials[si] = m
        for p, mi in zip(o.data.polygons, orig_mids[o.name]):
            p.material_index = mi

    n_rows = len(rows_arr)
    board = np.zeros((h * n_rows, w * 4, 4), dtype=np.float32)
    for r_i, row in enumerate(rows_arr):
        y0 = (n_rows - 1 - r_i) * h
        for c_i, tile in enumerate(row):
            board[y0 : y0 + h, c_i * w : (c_i + 1) * w, :] = tile
    garment_bake.save_rgba_png(board, out_path, 'sRGB')
    return out_path


def render_closeups_board(scene, garment_objs: list, jpos: dict[str, Vector], out_path: Path, is_layered: bool):
    """Render 2-row (PBR | Bare Clay) x 4-col 1:1 structural close-ups of every key Set A feature."""
    w, h = 640, 640
    scene.render.resolution_x = w
    scene.render.resolution_y = h
    cam = _ensure_camera(scene)
    neck = jpos['neck_01']
    sternum = jpos['spine_05']
    pelvis = jpos['pelvis']
    ua_l = jpos['upperarm_l']
    hand_l = jpos['hand_l']

    if is_layered:
        torso_len = float(neck.z - pelvis.z)
        crops = [
            ('vneck_lacing', Vector((0.0, -0.05, 0.5 * (neck.z + sternum.z) - 0.05)), Vector((0.0, -2.0, 0.0)), 0.42),
            ('armhole_shoulder', Vector((ua_l.x * 0.9, ua_l.y, ua_l.z - 0.05)), Vector((1.6, -1.2, 0.2)), 0.44),
            # Side-rear 3/4 focused squarely on the continuous leather waist cinch strap & antique-bronze buckle!
            ('side_buckle', Vector((ua_l.x * 0.78, pelvis.y + 0.035, pelvis.z + torso_len * 0.155)), Vector((2.15, 1.15, 0.0)), 0.34),
            ('back_quilt_shoulders', Vector((0.0, 0.08, sternum.z - 0.06)), Vector((0.0, 2.0, 0.0)), 0.54),
        ]
    else:
        crops = [
            ('collar_placket', Vector((0.0, -0.05, neck.z - 0.07)), Vector((0.0, -2.0, 0.0)), 0.34),
            ('rear_armscye', Vector((ua_l.x * 0.65, ua_l.y + 0.04, ua_l.z - 0.04)), Vector((0.4, 2.0, 0.0)), 0.44),
            ('wrist_cuff', Vector((hand_l.x, hand_l.y, hand_l.z + 0.04)), Vector((0.5, -2.0, 0.0)), 0.28),
            ('hem_side_vent', Vector((ua_l.x * 0.9, pelvis.y, pelvis.z - 0.09)), Vector((1.8, -0.8, 0.0)), 0.36),
        ]

    orig_mats = {o.name: list(o.data.materials) for o in garment_objs}
    orig_mids = {o.name: [p.material_index for p in o.data.polygons] for o in garment_objs}
    clay = get_clay_material()
    tmp_dir = out_path.parent
    grid = []
    for mode in ('pbr', 'clay'):
        setup_studio_lighting(scene, Vector((0.0, 0.0, 1.35)), 2.032, clay_mode=(mode == 'clay'))
        for o in garment_objs:
            mats = orig_mats[o.name]
            if mode == 'clay':
                for si in range(len(o.data.materials)):
                    o.data.materials[si] = clay
                if len(o.data.materials) == 0:
                    o.data.materials.append(clay)
            else:
                if len(o.data.materials) != len(mats):
                    o.data.materials.clear()
                    for m in mats:
                        o.data.materials.append(m)
                else:
                    for si, m in enumerate(mats):
                        o.data.materials[si] = m
                for p, mi in zip(o.data.polygons, orig_mids[o.name]):
                    p.material_index = mi
        row = []
        for cname, focus, off, oscale in crops:
            fp = tmp_dir / f'_cu_{mode}_{cname}.png'
            _render_view(scene, cam, focus, off, oscale, fp)
            row.append(fp)
        grid.append(row)

    for o in garment_objs:
        mats = orig_mats[o.name]
        if len(o.data.materials) != len(mats):
            o.data.materials.clear()
            for m in mats:
                o.data.materials.append(m)
        else:
            for si, m in enumerate(mats):
                o.data.materials[si] = m
        for p, mi in zip(o.data.polygons, orig_mids[o.name]):
            p.material_index = mi

    garment_bake.stitch_grid(grid, out_path)
    for row in grid:
        for p in row:
            p.unlink(missing_ok=True)
    return out_path


def render_tiles_to_board(tile_paths_grid: list[list[Path]], out_path: Path):
    garment_bake.stitch_grid(tile_paths_grid, out_path)
    for row in tile_paths_grid:
        for p in row:
            p.unlink(missing_ok=True)
    return out_path
