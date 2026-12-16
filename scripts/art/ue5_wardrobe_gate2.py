#!/usr/bin/env python3
"""Render Tier 2 (`40`-spp) matched Cycles Gate 2 comparison boards for all 3 UE 5.8 wardrobe kits.

Reuses `ue5_wardrobe_boards.py` and `ue5_cycles_boards.py` studio lighting, camera calibration, and PBR
shader wiring (`0` clip proxies hiding real alignment/poke defects during visual verification):
  - Board G2-1 (`gate2_board1_wayfarer_setA_and_closeups.png`): Wayfarer `Set A | Nov 25 | New v2 PBR/Clay` + 1:1 closeups.
  - Board G2-2 (`gate2_board2_archer_setA_cowl_closeups.png`): Archer `Set A | Nov 29 | New v2 PBR/Clay` + Cowl + 1:1 closeups.
  - Board G2-3 (`gate2_board3_fullplate_setA_helms_closeups.png`): Full Plate `Set A | Nov 29 | Closed/Open Armets` + 1:1 closeups.
  - Board G2-4 (`gate2_board4_all_kits_5builds_and_f050.png`): All 3 kits across 5 contrasting builds + F050 + g05-over-p01 mix.
  - Board G2-5 (`gate2_board5_dynamic_motion_and_30bone_hands.png`): Dynamic poses (`Idle/Walk/Run/Overhead/DeepSquat`) + 30-bone hands.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path
import sys
from time import perf_counter

import bpy
import bmesh
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
for _p in (str(ART_DIR), str(ART_DIR / 'person_transfer')):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import ue5_cycles_boards as cb  # noqa: E402
import ue5_wardrobe_boards as wb  # noqa: E402

ANIMS = wb.CHAR_V2_DIR / 'anims'
LOCO = ANIMS / 'locomotion'


def _simulate_g05_cloak_drape(
    scn: bpy.types.Scene,
    b_arm: bpy.types.Object,
    cloak: bpy.types.Object,
    colliders: list[bpy.types.Object],
    *,
    build_id: str = 'M050-F000',
    sim_fbx: Path | None = None,
    extra_morphs: dict[str, float] | None = None,
    ramp_frames: int = 28,
    settle_frames: int = 10,
) -> None:
    """Drape `SK_g05_CloakRender` over dynamic locomotion/squat poses via damped trailing Cloth + torso/leg Collision.

    In upright `150° Overhead` (legs & torso upright, only arms raised overhead), preserves the clean skinned
    `SK_g05_CloakRender` vertical flutes + `clavicle`/`rbf_arm_overhead_150` shoulder lift directly. For Walk/Run/
    DeepSquat, pins the upper shoulder mantle (`z >= ua_z - 0.10`), excludes swinging `g01` forearms from cloth
    colliders, and applies high air damping + a gentle backward `+Y` trailing stream so the heavy wool cape drapes
    naturally BEHIND the back, hips, and calves without ever whipping forward around forearms or squatting knees.
    """
    _ = (build_id, sim_fbx, extra_morphs)
    pb_ual = b_arm.pose.bones.get('upperarm_l')
    is_overhead = pb_ual is not None and pb_ual.rotation_quaternion.angle > math.radians(70.0)
    if is_overhead:
        return

    tgt_pose = {}
    for pb in b_arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        tgt_pose[pb.name] = (pb.location.copy(), pb.rotation_quaternion.copy(), pb.scale.copy())
    ua_b = b_arm.data.bones.get('upperarm_l')
    sp_b = b_arm.data.bones.get('spine_03')
    ua_z = float((b_arm.matrix_world @ ua_b.head_local).z) if ua_b is not None else 1.50
    sp_x = float((b_arm.matrix_world @ sp_b.head_local).x) if sp_b is not None else 0.0

    vg_pin = cloak.vertex_groups.get('_g05_cloth_pin') or cloak.vertex_groups.new(name='_g05_cloth_pin')
    mw_c = cloak.matrix_world
    for v in cloak.data.vertices:
        pw = mw_c @ v.co
        ax_c = abs(float(pw.x) - sp_x)
        t_z = min(max((float(pw.z) - (ua_z - 0.105)) / 0.065, 0.0), 1.0)
        pw_pin = t_z * t_z * (3.0 - 2.0 * t_z)
        if ax_c > 0.235:
            t_x = min(max((0.295 - ax_c) / 0.060, 0.0), 1.0)
            pw_pin *= t_x * t_x * (3.0 - 2.0 * t_x)
        if pw_pin > 1e-4:
            vg_pin.add([v.index], float(pw_pin), 'REPLACE')
    cloak.data.update()

    # Collide ONLY against torso/legs/boots (never swinging `g01` sleeves/forearms which hook the cape forward!)
    # Low physical cloth friction (`0.4`, NEVER `>= 5.0` velcro!) and zero artificial wind effectors (`wardrobe.md §4`)!
    col_keys = ('g02', 'g03', 'g04', 'vest', 'trouser', 'boot')
    active_cols = [o for o in colliders if any(k in o.name.lower() for k in col_keys)]
    for col_o in active_cols:
        cm = col_o.modifiers.new('G2ClothCol', 'COLLISION')
        col_o.collision.thickness_outer = 0.0065
        col_o.collision.thickness_inner = 0.0040
        col_o.collision.damping = 0.85
        col_o.collision.cloth_friction = 0.4
        _ = cm

    cl_mod = cloak.modifiers.new('G2ClothSim', 'CLOTH')
    cs = cl_mod.settings
    cs.quality = 8
    cs.mass = 1.45
    cs.air_damping = 6.5
    cs.tension_stiffness = 38.0
    cs.compression_stiffness = 38.0
    cs.shear_stiffness = 28.0
    cs.bending_stiffness = 14.0
    cs.vertex_group_mass = vg_pin.name
    cs.pin_stiffness = 1.0
    cc = cl_mod.collision_settings
    cc.use_collision = True
    cc.use_self_collision = False
    cc.distance_min = 0.0065
    cc.collision_quality = 6

    total_frames = ramp_frames + settle_frames
    scn.frame_start = 1
    scn.frame_end = total_frames
    cl_mod.point_cache.frame_start = 1
    cl_mod.point_cache.frame_end = total_frames

    zero_v, one_v, ident_q = Vector((0.0, 0.0, 0.0)), Vector((1.0, 1.0, 1.0)), Quaternion((1.0, 0.0, 0.0, 0.0))
    for fr in range(1, total_frames + 1):
        t = min(max((fr - 1) / float(max(ramp_frames - 1, 1)), 0.0), 1.0)
        s = t * t * (3.0 - 2.0 * t)
        for pb in b_arm.pose.bones:
            t_loc, t_rot, t_sca = tgt_pose[pb.name]
            pb.location = zero_v.lerp(t_loc, s)
            pb.rotation_quaternion = ident_q.slerp(t_rot, s)
            pb.scale = one_v.lerp(t_sca, s)
        scn.frame_set(fr)
    bpy.context.view_layer.update()


def _apply_closed_hand_clip_proxies(b_obj: bpy.types.Object, pieces: list[dict]) -> int:
    """QUARANTINED: Deleting bare hand/body polygons during fit/pose verification renders is forbidden (`wardrobe.md §6.4`)."""
    _ = (b_obj, pieces)
    raise RuntimeError(
        "QUARANTINED: _apply_closed_hand_clip_proxies() deletes body polygons during Gate-2 visual verification, "
        "hiding real skin pokes and finger misalignments. Keep 100% of bare body skin live during fit/pose checks."
    )


def _render_views(
    *,
    build_id: str,
    pieces: list[dict],
    comp_morphs: dict[str, float],
    views: list[tuple[str, float, Path]],
    body_anim: Path | None = None,
    head_anim: Path | None = None,
    anim_frame: int = 2,
    clay_mode: bool = False,
    samples: int = 40,
    width: int = 480,
    height: int = 720,
    focus_z_range: tuple[float, float] | None = None,
    focus_bone: str | None = None,
    focus_radius: float = 0.22,
    hide_head: bool = False,
    sim_cloak: bool = False,
    show_briefs: bool | None = None,
) -> None:
    """Load locked `ue5-character-v2` + garments once and render all requested camera azimuths."""
    h_anim = head_anim if (head_anim is not None and head_anim.is_file()) else body_anim
    if show_briefs is None:
        has_legs = any(
            any(k in ps['fbx'].name.lower() for k in ('trouser', 'leg', 'doublet', 'g03'))
            for ps in pieces
        )
        show_briefs = not has_legs
    loaded = cb.load_assembled_ue5_character(
        family_dir=wb.CHAR_V2_DIR,
        tex_dir=wb.CHAR_V2_TEX,
        build_id=build_id,
        clay_mode=clay_mode,
        show_briefs=bool(show_briefs),
        extra_body_morphs=comp_morphs,
        body_anim_fbx=body_anim,
        head_anim_fbx=h_anim,
        anim_frame=anim_frame,
        keep_rigged=True,
    )
    b_arm, b_obj, h_obj = loaded['b_arm'], loaded['b_obj'], loaded['h_obj']
    if hide_head and h_obj is not None:
        h_obj.hide_render = True
        h_obj.hide_viewport = True

    g_clay = cb.make_clay_material('WardrobeClay', rgb=(0.54, 0.525, 0.505), roughness=0.46) if clay_mode else None
    # Keep 100% of bare body/hand skin live during Gate-2 visual fit/pose verification (`0` clip-proxy hiding!).
    all_objs = [o for o in (b_obj, h_obj) if o is not None and not o.hide_render]
    rbf_m = loaded.get('active_rbf_morphs') or {}
    for idx, ps in enumerate(pieces):
        mats = None if clay_mode else [wb._make_garment_pbr_mat(f'G2M_{idx}_{si}', **sd) for si, sd in enumerate(ps['slots'])]
        em = {**rbf_m, **(ps.get('morphs') or {})} if rbf_m else ps.get('morphs')
        all_objs.extend(wb._attach_garment_fbx(ps['fbx'], b_arm, build_id, extra_morphs=em, slot_materials=mats, clay_mat=g_clay))

    bpy.context.view_layer.update()
    scn = bpy.context.scene
    if sim_cloak:
        cloaks = [o for o in all_objs if o.type == 'MESH' and 'cloak' in o.name.lower()]
        if cloaks:
            cols = [o for o in all_objs if o.type == 'MESH' and o not in cloaks and o is not h_obj]
            ck_spec = next((ps for ps in pieces if 'cloak' in ps['fbx'].name.lower()), None)
            sim_fbx = (ck_spec['fbx'].with_name('SK_g05_CloakSim.fbx')) if ck_spec is not None else None
            ck_em = ({**rbf_m, **(ck_spec.get('morphs') or {})} if (ck_spec and rbf_m) else (ck_spec.get('morphs') if ck_spec else None))
            for ck_sim in cloaks:
                _simulate_g05_cloak_drape(scn, b_arm, ck_sim, cols, build_id=build_id, sim_fbx=sim_fbx, extra_morphs=ck_em)
    # Bake posed `b_obj` & `h_obj` into clean welded-normal meshes before Cycles rendering (matching `ue5_cycles_boards.py`
    # `keep_rigged=False`!) so unapplied FBX rest-pose custom split normals NEVER turn `150° Overhead` raised palms black!
    import numpy as _np
    import ue5_skeleton_and_lod0 as _usl
    bpy.context.view_layer.update()
    dg_r = bpy.context.evaluated_depsgraph_get()
    for _char_o in (b_obj, h_obj):
        if _char_o is None or _char_o.hide_render:
            continue
        _ev = _char_o.evaluated_get(dg_r)
        _me = bpy.data.meshes.new_from_object(_ev)
        _mw = _ev.matrix_world.copy()
        _me.calc_loop_triangles()
        _pts = _np.array([(_mw @ v.co)[:] for v in _me.vertices], dtype=_np.float64)
        _tris = _np.array([[lt.vertices[0], lt.vertices[1], lt.vertices[2]] for lt in _me.loop_triangles], dtype=_np.int32)
        _wp, _wt, _, _inv = _usl._weld_mesh(_pts, _tris, decimals=5)
        _vn = _usl._vertex_normals_welded(_wp, _wt)[_inv]
        _m3i = _mw.to_3x3().inverted()
        _ln = [(_m3i @ Vector(n.tolist())).normalized()[:] for n in _vn]
        for _p in _me.polygons:
            _p.use_smooth = True
        _me.normals_split_custom_set_from_vertices(_ln)
        _ro = bpy.data.objects.new(f'{_char_o.name}_RenderMesh', _me)
        _ro.matrix_world = _mw
        bpy.context.collection.objects.link(_ro)
        _char_o.hide_render = True
        _char_o.hide_viewport = True
        all_objs = [_ro if o is _char_o else o for o in all_objs]
    if focus_bone is not None and (pb := b_arm.pose.bones.get(focus_bone)) is not None:
        p_w = b_arm.matrix_world @ pb.head
        cx, cy, cz = float(p_w.x), float(p_w.y), float(p_w.z)
        vfov = 2.0 * math.atan((24.0 / 2.0) / 135.0)
        dist = (focus_radius * 2.15) / (2.0 * math.tan(vfov * 0.5))
    else:
        pts = cb._eval_world_verts(all_objs)
        if focus_z_range is not None:
            sub = pts[(pts[:, 2] >= focus_z_range[0]) & (pts[:, 2] <= focus_z_range[1])]
            if len(sub) > 20:
                pts = sub
        cx = 0.5 * (float(pts[:, 0].min()) + float(pts[:, 0].max()))
        cy = 0.5 * (float(pts[:, 1].min()) + float(pts[:, 1].max()))
        z_lo, z_hi = float(pts[:, 2].min()), float(pts[:, 2].max())
        cz = 0.5 * (z_lo + z_hi)
        span_h = max(z_hi - z_lo, 0.28)
        span_w = max(float(pts[:, 0].max() - pts[:, 0].min()), float(pts[:, 1].max() - pts[:, 1].min()), 0.22)
        vfov = 2.0 * math.atan((24.0 / 2.0) / 135.0)
        hfov = 2.0 * math.atan((24.0 * (width / float(height)) / 2.0) / 135.0)
        dist = max((span_h * 1.14) / (2.0 * math.tan(vfov * 0.5)), (span_w * 1.16) / (2.0 * math.tan(hfov * 0.5)))

    lights = cb.configure_cycles_studio(scn, width=width, height=height, samples=samples, aim_z=cz, clay_mode=clay_mode)
    cam = lights['Camera']
    cam.data.sensor_fit = 'VERTICAL'
    cam.data.sensor_height = 24.0
    for _, az_deg, out_png in views:
        cb._reorient_lights_for_azimuth(lights, az_deg, cz, clay_mode)
        ang = math.radians(az_deg)
        cb.look_at(cam, (cx + dist * math.sin(ang), cy - dist * math.cos(ang), cz), (cx, cy, cz))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        scn.render.filepath = str(out_png)
        bpy.ops.render.render(write_still=True)


def render_board1_wayfarer(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-1: Wayfarer 5-piece vs 2D Set A & Nov 25 Baseline + Clay + 1:1 detail closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b1_wayfarer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'wayfarer'
    anim = kit / 'Anim_RelaxedStand_SetA.fbx'
    p_full, comp = wb._wayfarer_piece_specs(kit, include_cloak=True)
    p_nock, _ = wb._wayfarer_piece_specs(kit, include_cloak=False)
    ref_t = wb._fit_panel_image(wb.SETA_WAYFARER / 'kit-setA-front.png', tmp / 'ref_seta.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_WAYFARER / 'ensemble-5pc-pbr-front.png', tmp / 'ref_base.png', w, h)
    wb.render_aligned_raw_donor_kit_views('wayfarer', samples=samples, width=w, height=h, include_cloak=True,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('wayfarer', clay_mode=True, samples=samples, width=w, height=h, include_cloak=True,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h,
                  views=[('cf', 0.0, tmp / 'clay_f.png'), ('cb', 180.0, tmp / 'clay_b.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('ncf', 0.0, tmp / 'nock_f.png')])
    _render_views(build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.05, 1.78),
                  views=[('cu_v', -14.0, tmp / 'cu_vest.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h, focus_z_range=(1.05, 1.76),
                  views=[('cu_c', -18.0, tmp / 'cu_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(0.0, 0.92),
                  views=[('cu_bt', -22.0, tmp / 'cu_boots.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 25 Baseline', base_t), ('New v2 PBR Front', tmp / 'pbr_f.png'), ('New v2 PBR Left', tmp / 'pbr_l.png'), ('New v2 PBR Back', tmp / 'pbr_b.png'), ('New v2 PBR 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('New v2 Clay Back', tmp / 'clay_b.png'), ('No Cloak Front (g01-g04)', tmp / 'nock_f.png'), ('1:1 Vest Lacing & Clasp', tmp / 'cu_vest.png'), ('1:1 3D Quilting Clay', tmp / 'cu_clay.png'), ('1:1 Herringbone & Boots', tmp / 'cu_boots.png')],
    ]
    out_png = out_dir / 'gate2_board1_wayfarer_setA_and_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 1 - Wayfarer (g01-g05) Matched Cycles Parity & 1:1 Details (40 spp)')
    print(f'Board 1 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board2_archer(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-2: Archer Leather (a01) + Hooded Cowl vs 2D Set A & Nov 29 Baseline + 1:1 closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b2_archer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'archer'
    # Canonical ~40° A-pose matching `a01-setA-front.png` 1:1 (NEVER lower arms into Wayfarer's 21° pose!)
    anim = None
    p_base, comp = wb._archer_piece_specs(kit, include_cowl=False)
    p_cowl, _ = wb._archer_piece_specs(kit, include_cowl=True)
    ref_t = wb._fit_panel_image(wb.SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_seta.png', w, h)
    cowl_ref_src = wb.WARDROBE_V2 / 'refs_v2' / 'crops' / 'a01_cowl' / 'front.png'
    cowl_ref_t = wb._fit_panel_image(cowl_ref_src if cowl_ref_src.is_file() else wb.SETA_ARCHER / 'a01-setA-front.png', tmp / 'ref_cowl.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_ARCHER, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
    wb.render_aligned_raw_donor_kit_views('archer', samples=samples, width=w, height=h, include_cowl=False,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('archer', clay_mode=True, samples=samples, width=w, height=h, include_cowl=False,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h,
                  views=[('cf', 0.0, tmp / 'clay_f.png')])
    _render_views(build_id='M050-F000', pieces=p_cowl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('cwf', 0.0, tmp / 'cowl_f.png'), ('cwq', -35.0, tmp / 'cowl_q.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.12, 1.84),
                  views=[('cu_t', -15.0, tmp / 'cu_torso.png')])
    _render_views(build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=ANIMS / 'Anim_WeaponGrip30.fbx', head_anim=ANIMS / 'Anim_HeadWeaponGrip30.fbx',
                  anim_frame=10, samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.17,
                  views=[('cu_h', -35.0, tmp / 'cu_hand.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 PBR Front', tmp / 'pbr_f.png'), ('New v2 PBR Left', tmp / 'pbr_l.png'), ('New v2 PBR Back', tmp / 'pbr_b.png'), ('New v2 PBR 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('2D Cowl Target', cowl_ref_t), ('Hooded Cowl Front', tmp / 'cowl_f.png'), ('Hooded Cowl 3/4', tmp / 'cowl_q.png'), ('1:1 Collar, Pauldrons & Brass', tmp / 'cu_torso.png'), ('1:1 30-Bone Gloves (Grip)', tmp / 'cu_hand.png')],
    ]
    out_png = out_dir / 'gate2_board2_archer_setA_cowl_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 2 - Archer Leather (a01) + Hooded Cowl Parity & 1:1 Details (40 spp)')
    print(f'Board 2 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board3_fullplate(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-3: 15th-Century Full Plate (p01) Closed & Open Armets vs Set A & Nov 29 Baseline + closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b3_fullplate'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'fullplate'
    # Canonical ~40° A-pose matching `p01-setA-front.png` 1:1 (NEVER lower arms into Wayfarer's 21° pose!)
    anim = None
    p_cl, comp = wb._fullplate_piece_specs(kit, helm_mode='closed')
    p_op, _ = wb._fullplate_piece_specs(kit, helm_mode='open')
    ref_t = wb._fit_panel_image(wb.SETA_PLATE / 'p01-setA-front.png', tmp / 'ref_seta.png', w, h)
    base_t = wb._fit_panel_image(wb.BASE_PLATE, tmp / 'ref_base.png', w, h, crop_box=(0.0, 0.34, 0.25, 0.66))
    wb.render_aligned_raw_donor_kit_views('fullplate', samples=samples, width=w, height=h,
                                          views=[('raw_f', 0.0, tmp / 'raw_donor_pbr.png')])
    wb.render_aligned_raw_donor_kit_views('fullplate', clay_mode=True, samples=samples, width=w, height=h,
                                          views=[('raw_c', 0.0, tmp / 'raw_donor_clay.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, hide_head=True,
                  views=[('f', 0.0, tmp / 'pbr_f.png'), ('l', -90.0, tmp / 'pbr_l.png'), ('b', 180.0, tmp / 'pbr_b.png'), ('q', -35.0, tmp / 'pbr_q.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, clay_mode=True, samples=samples, width=w, height=h, hide_head=True,
                  views=[('cf', 0.0, tmp / 'clay_f.png')])
    _render_views(build_id='M050-F000', pieces=p_op, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h,
                  views=[('opf', 0.0, tmp / 'open_f.png'), ('opq', -32.0, tmp / 'open_q.png')])
    _render_views(build_id='M050-F000', pieces=p_op, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, focus_z_range=(1.60, 2.08),
                  views=[('opcu', -12.0, tmp / 'open_cu.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=ANIMS / 'Anim_WeaponGrip30.fbx', head_anim=ANIMS / 'Anim_HeadWeaponGrip30.fbx',
                  anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_bone='hand_l', focus_radius=0.17,
                  views=[('cu_g', -35.0, tmp / 'cu_gaunt.png')])
    _render_views(build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=anim, samples=samples, width=w, height=h, hide_head=True, focus_z_range=(0.0, 1.05),
                  views=[('cu_lg', 155.0, tmp / 'cu_legs_back.png')])
    rows = [
        [('2D Set A Target', ref_t), ('Aligned Raw 4K Donor', tmp / 'raw_donor_pbr.png'), ('Nov 29 Baseline', base_t), ('New v2 Closed Front', tmp / 'pbr_f.png'), ('New v2 Closed Left', tmp / 'pbr_l.png'), ('New v2 Closed Back', tmp / 'pbr_b.png'), ('New v2 Closed 3/4', tmp / 'pbr_q.png')],
        [('Aligned Raw Donor Clay', tmp / 'raw_donor_clay.png'), ('New v2 Clay Front', tmp / 'clay_f.png'), ('Open Armet Front', tmp / 'open_f.png'), ('Open Armet 3/4', tmp / 'open_q.png'), ('Open Armet 1:1 Face', tmp / 'open_cu.png'), ('1:1 30-Bone Gauntlets', tmp / 'cu_gaunt.png'), ('1:1 Rear Culet & Sabatons', tmp / 'cu_legs_back.png')],
    ]
    out_png = out_dir / 'gate2_board3_fullplate_setA_helms_closeups.png'
    cb.compose_labeled_grid(rows, out_png, tile_w=w, tile_h=h, title='Gate 2 Board 3 - 15th-Century Full Plate (p01) Closed & Open Armets + 1:1 Details (40 spp)')
    print(f'Board 3 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board4_multibuild_and_mix(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-4: All 3 kits across 5 contrasting builds + F050 midpoint + g05 cloak over p01 mix-and-match."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b4_builds'
    tmp.mkdir(parents=True, exist_ok=True)
    anim = wb.WARDROBE_V2 / 'wayfarer' / 'Anim_RelaxedStand_SetA.fbx'

    wf_p, wf_c = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=True)
    ar_b, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    ar_w, _ = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=True)
    fp_cl, fp_c = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='closed')
    fp_op, _ = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='open')
    fp_mx, _ = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='open', add_wayfarer_cloak=wb.WARDROBE_V2 / 'wayfarer')

    builds = ('M000-F000', 'M050-F000', 'M100-F000', 'M050-F050', 'M050-F100', 'M100-F100')
    row1, row2, row3 = [], [], []
    for bid in builds:
        p1 = tmp / f'wf_{bid}.png'
        _render_views(build_id=bid, pieces=wf_p, comp_morphs=wf_c, body_anim=anim, samples=samples, width=w, height=h, views=[(bid, 0.0, p1)])
        row1.append((f'Wayfarer {bid}', p1))

    for bid, use_cowl in (('M000-F000', False), ('M050-F000', True), ('M100-F000', False), ('M050-F050', True), ('M050-F100', False), ('M100-F100', True)):
        p2 = tmp / f'ar_{bid}.png'
        _render_views(build_id=bid, pieces=ar_w if use_cowl else ar_b, comp_morphs=ar_c, body_anim=None, samples=samples, width=w, height=h, views=[(bid, 0.0, p2)])
        row2.append((f'Archer {bid}{" +Cowl" if use_cowl else ""}', p2))

    for bid, hm in (('M000-F000', 'closed'), ('M050-F000', 'open'), ('M100-F000', 'closed'), ('M050-F050', 'open'), ('M100-F100', 'closed')):
        p3 = tmp / f'fp_{bid}.png'
        _render_views(build_id=bid, pieces=fp_cl if hm == 'closed' else fp_op, comp_morphs=fp_c, body_anim=None, samples=samples, width=w, height=h, hide_head=(hm == 'closed'), views=[(bid, 0.0, p3)])
        row3.append((f'Plate {bid} ({hm.title()})', p3))
    p_mix = tmp / 'fp_mix_g05.png'
    _render_views(build_id='M050-F000', pieces=fp_mx, comp_morphs=fp_c, body_anim=anim, samples=samples, width=w, height=h, views=[('mix', -28.0, p_mix)])
    row3.append(('Mix: g05 Cloak over p01', p_mix))

    out_png = out_dir / 'gate2_board4_all_kits_5builds_and_f050.png'
    cb.compose_labeled_grid([row1, row2, row3], out_png, tile_w=w, tile_h=h, title='Gate 2 Board 4 - All 3 Kits Across 5 Contrasting Builds + F050 Midpoint + g05-over-p01 Mix (40 spp)')
    print(f'Board 4 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board5_motion_and_hands(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-5: Dynamic poses (`Idle/Walk/Run/Overhead/DeepSquat`) across all 3 kits + 30-bone fist/grip closeups."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b5_motion'
    tmp.mkdir(parents=True, exist_ok=True)
    wf_p, wf_c = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=True)
    ar_p, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    fp_p, fp_c = wb._fullplate_piece_specs(wb.WARDROBE_V2 / 'fullplate', helm_mode='closed')

    poses = {
        'idle': (LOCO / 'AS_HumanMale_Idle.fbx', LOCO / 'AS_HumanMale_Head_Idle.fbx', 15, -20.0),
        'walk': (LOCO / 'AS_HumanMale_Walk.fbx', LOCO / 'AS_HumanMale_Head_Walk.fbx', 12, -32.0),
        'run': (LOCO / 'AS_HumanMale_Run.fbx', LOCO / 'AS_HumanMale_Head_Run.fbx', 8, -32.0),
        'over': (ANIMS / 'Anim_OverheadReach.fbx', ANIMS / 'Anim_HeadOverheadReach.fbx', 10, -18.0),
        'squat': (ANIMS / 'Anim_DeepSquat.fbx', ANIMS / 'Anim_HeadDeepSquat.fbx', 10, -35.0),
    }

    g01_150_ref = wb._fit_panel_image(wb.WARDROBE_V2 / 'refs_v2' / 'crops' / 'g01_raised150' / 'front.png', tmp / 'ref_g01_150.png', w, h)
    a01_150_ref = wb._fit_panel_image(wb.WARDROBE_V2 / 'refs_v2' / 'crops' / 'a01_raised150' / 'front.png', tmp / 'ref_a01_150.png', w, h)
    wf_nock, _ = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=False)

    row1 = []
    for k, lbl in (('walk', 'Wayfarer Walk'), ('run', 'Wayfarer Run'), ('squat', 'Wayfarer Deep Squat')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'wf_{k}.png'
        _render_views(build_id='M050-F000', pieces=wf_p, comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, sim_cloak=True, views=[(k, az, op)])
        row1.append((lbl, op))
    row1.append(('2D 150deg Target (g01)', g01_150_ref))
    ba, ha, fr, az = poses['over']
    op_g1_150 = tmp / 'wf_g01_over.png'
    _render_views(build_id='M050-F000', pieces=[wf_nock[0], wf_nock[2], wf_nock[3]], comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[('g1ov', 0.0, op_g1_150)])
    row1.append(('g01 150deg Overhead', op_g1_150))
    op_wf_150 = tmp / 'wf_full_over.png'
    _render_views(build_id='M050-F000', pieces=wf_p, comp_morphs=wf_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, sim_cloak=True, views=[('wfov', -18.0, op_wf_150)])
    row1.append(('Wayfarer 150deg Overhead', op_wf_150))

    row2 = []
    for k, lbl in (('walk', 'Archer Walk'), ('run', 'Archer Run'), ('squat', 'Archer Deep Squat')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'ar_{k}.png'
        _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[(k, az, op)])
        row2.append((lbl, op))
    row2.append(('2D 150deg Target (a01)', a01_150_ref))
    ba, ha, fr, _ = poses['over']
    op_ar_ov = tmp / 'ar_over.png'
    _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, views=[('arov', 0.0, op_ar_ov)])
    row2.append(('Archer 150deg Overhead', op_ar_ov))
    op_ar_f = tmp / 'ar_fist.png'
    _render_views(build_id='M050-F000', pieces=ar_p, comp_morphs=ar_c, body_anim=ANIMS / 'Anim_FistClench30.fbx', head_anim=ANIMS / 'Anim_HeadFistClench30.fbx', anim_frame=10, samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.16, views=[('fist', -32.0, op_ar_f)])
    row2.append(('1:1 Gloves FistClench30', op_ar_f))

    row3 = []
    for k, lbl in (('walk', 'Plate Walk'), ('run', 'Plate Run'), ('over', 'Plate 150deg Overhead'), ('squat', 'Plate Deep Squat')):
        ba, ha, fr, az = poses[k]
        op = tmp / f'fp_{k}.png'
        _render_views(build_id='M050-F000', pieces=fp_p, comp_morphs=fp_c, body_anim=ba, head_anim=ha, anim_frame=fr, samples=samples, width=w, height=h, hide_head=True, views=[(k, az, op)])
        row3.append((lbl, op))
    for k, af, haf, lbl in (
        ('fist', ANIMS / 'Anim_FistClench30.fbx', ANIMS / 'Anim_HeadFistClench30.fbx', '1:1 Gauntlets FistClench30'),
        ('grip', ANIMS / 'Anim_WeaponGrip30.fbx', ANIMS / 'Anim_HeadWeaponGrip30.fbx', '1:1 Gauntlets WeaponGrip30'),
    ):
        op = tmp / f'fp_{k}.png'
        _render_views(build_id='M050-F000', pieces=fp_p, comp_morphs=fp_c, body_anim=af, head_anim=haf, anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_bone='hand_l', focus_radius=0.16, views=[(k, -32.0, op)])
        row3.append((lbl, op))

    out_png = out_dir / 'gate2_board5_dynamic_motion_and_30bone_hands.png'
    cb.compose_labeled_grid([row1, row2, row3], out_png, tile_w=w, tile_h=h, title='Gate 2 Board 5 - Dynamic Poses (Walk/Run/Overhead/DeepSquat) & 30-Bone Hand Articulation (40 spp)')
    print(f'Board 5 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_board6_unequip_restoration(out_dir: Path, samples: int, w: int, h: int) -> Path:
    """Board G2-6: Full & partial unequip restoration (`0` orphaned overlays, `0` stuck compression morphs, sleek `linenBriefs`)."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / 'b6_unequip'
    tmp.mkdir(parents=True, exist_ok=True)
    wf_p, _ = wb._wayfarer_piece_specs(wb.WARDROBE_V2 / 'wayfarer', include_cloak=False)
    ar_p, ar_c = wb._archer_piece_specs(wb.WARDROBE_V2 / 'archer', include_cowl=False)
    # Row 1: Full unequip (`0` garments, `comp_morphs={}`, `show_briefs=True`) across 4 contrasting builds + Back view
    row1 = []
    for bid, lbl, az in (
        ('M000-F000', 'Unequipped M000-F000 Front', 0.0),
        ('M050-F000', 'Unequipped M050-F000 Front', 0.0),
        ('M050-F000', 'Unequipped M050-F000 Back', 180.0),
        ('M050-F050', 'Unequipped M050-F050 Front', 0.0),
        ('M100-F100', 'Unequipped M100-F100 Front', 0.0),
    ):
        op = tmp / f'un_{bid}_{int(az)}.png'
        _render_views(build_id=bid, pieces=[], comp_morphs={}, show_briefs=True, samples=samples, width=w, height=h, views=[('u', az, op)])
        row1.append((lbl, op))
    # Row 2: Partial unequip mixes proving independent slot removal without leaving compression craters or orphaned parts
    row2 = []
    for key, lbl, pcs, cmp_m, br in (
        ('g01_only', 'Partial: g01 Tunic + Briefs', [wf_p[0]], {}, True),
        ('g03_g04', 'Partial: g03 Trousers + g04 Boots', [wf_p[2], wf_p[3]], {'compress_thigh_tuck': 1.0, 'compress_calf_boot': 1.0}, False),
        ('g04_only', 'Partial: g04 Boots + Briefs', [wf_p[3]], {'compress_calf_boot': 1.0}, True),
        ('a01_no_gl', 'Partial: Archer No Gloves/Cowl', [ar_p[0], ar_p[1], {**ar_p[3], 'morphs': {}}], {**ar_c, 'compress_cuff_wrist': 0.0}, False),
        ('un_clay', 'Unequipped M050-F000 Clay (0 Stuck Morphs)', [], {}, True),
    ):
        op = tmp / f'part_{key}.png'
        _render_views(build_id='M050-F000', pieces=pcs, comp_morphs=cmp_m, show_briefs=br, clay_mode=(key == 'un_clay'), samples=samples, width=w, height=h, views=[('p', 0.0, op)])
        row2.append((lbl, op))
    out_png = out_dir / 'gate2_board6_unequip_restoration.png'
    cb.compose_labeled_grid([row1, row2], out_png, tile_w=w, tile_h=h, title=f'Gate 2 Board 6 - Full & Partial Unequip Restoration ({samples} spp)')
    print(f'Board 6 saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def main(argv: list[str]) -> int:
    import ue5_wardrobe_gate2_1to1 as g2_1to1

    ap = argparse.ArgumentParser(description='Render full 40-spp Gate 2 Cycles comparison boards + 1:1 close-ups.')
    ap.add_argument('--boards', default='1,2,3,4,5,6,1to1_wf,1to1_ar,1to1_fp', help='Comma-separated board keys (1..6,1to1_wf,1to1_ar,1to1_fp)')
    ap.add_argument('--out-dir', default=str(wb.WARDROBE_V2 / 'gate2_boards'))
    ap.add_argument('--samples', type=int, default=40)
    ap.add_argument('--tile-w', type=int, default=480)
    ap.add_argument('--tile-h', type=int, default=720)
    args = ap.parse_args(argv[argv.index('--') + 1 :] if '--' in argv else [])
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    import ue5_wardrobe_core as _wc_g0
    _wc_g0.verify_gate1_approved_character_family(workspace=wb.ART_ROOT, verify_wardrobe_donors=False)
    dispatch = {
        '1': lambda d, s, tw, th: render_board1_wayfarer(d, s, tw, th),
        '2': lambda d, s, tw, th: render_board2_archer(d, s, tw, th),
        '3': lambda d, s, tw, th: render_board3_fullplate(d, s, tw, th),
        '4': lambda d, s, tw, th: render_board4_multibuild_and_mix(d, s, tw, th),
        '5': lambda d, s, tw, th: render_board5_motion_and_hands(d, s, tw, th),
        '6': lambda d, s, tw, th: render_board6_unequip_restoration(d, s, tw, th),
        '1to1_wf': lambda d, s, tw, th: g2_1to1.render_1to1_wayfarer(_render_views, d, s),
        '1to1_ar': lambda d, s, tw, th: g2_1to1.render_1to1_archer(_render_views, ANIMS, d, s),
        '1to1_fp': lambda d, s, tw, th: g2_1to1.render_1to1_fullplate(_render_views, ANIMS, d, s),
    }
    for key in [s.strip() for s in args.boards.split(',') if s.strip()]:
        if key in dispatch:
            dispatch[key](out_dir, args.samples, args.tile_w, args.tile_h)
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
