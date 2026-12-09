#!/usr/bin/env python3
"""Render dedicated 1:1 full-resolution (`600x760`, `40`-spp) regional detail close-up boards for Gate 2.

Encoded learnings & invariants:
  - Uses the exact same `_render_views` studio lighting, camera calibration, and locked `ue5-character-v2`
    master body/head as `ue5_wardrobe_gate2.py`, with ZERO clip proxies masking seam/alignment defects.
  - Matches each kit's Set A neutral arm pose (`Anim_RelaxedStand_SetA.fbx` for Wayfarer; canonical A-pose
    `body_anim=None` for Archer `a01` and Full Plate `p01`) so every regional inspection is apples-to-apples.
  - Exposes bare clay, no-cloak, forearm cuff rims, 30-bone fist articulation, heavy `M100-F100` plate legs,
    and `150°` Overhead articulation at true `1:1` pixel scale (`2400x1520` per board) before blind review.
"""
from __future__ import annotations

from pathlib import Path
from time import perf_counter

import ue5_cycles_boards as cb
import ue5_wardrobe_boards as wb


def render_1to1_wayfarer(render_views, out_dir: Path, samples: int, w: int = 600, h: int = 760) -> Path:
    """Dedicated 1:1 close-up board covering Wayfarer g01-g05 quilting, lacing, cloak, linen, tweed & boots."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / '1to1_wayfarer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'wayfarer'
    anim = kit / 'Anim_RelaxedStand_SetA.fbx'
    p_full, comp = wb._wayfarer_piece_specs(kit, include_cloak=True)
    p_nock, _ = wb._wayfarer_piece_specs(kit, include_cloak=False)

    render_views(
        build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(1.08, 1.72),
        views=[('vf', -12.0, tmp / 'vest_front.png'), ('vb', 155.0, tmp / 'vest_back.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim, clay_mode=True,
        samples=samples, width=w, height=h, focus_z_range=(1.08, 1.72),
        views=[('vc', -14.0, tmp / 'vest_clay.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(1.32, 1.88),
        views=[('ck_top', -18.0, tmp / 'cloak_top.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_full, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(0.14, 0.96),
        views=[('ck_hem', 155.0, tmp / 'cloak_hem.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(0.94, 1.56),
        views=[('g01_slv', -58.0, tmp / 'g01_sleeves.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(0.36, 1.04),
        views=[('g03_tw', -18.0, tmp / 'g03_tweed.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_nock, comp_morphs=comp, body_anim=anim,
        samples=samples, width=w, height=h, focus_z_range=(0.0, 0.56),
        views=[('g04_bt', -32.0, tmp / 'g04_boots.png')],
    )

    rows = [
        [
            ('1:1 g02 Quilted Vest & Lacing', tmp / 'vest_front.png'),
            ('1:1 g02 Vest Bare Clay (0 Z-Fight)', tmp / 'vest_clay.png'),
            ('1:1 g02 Rear Quilting & Side Buckles', tmp / 'vest_back.png'),
            ('1:1 g05 Clasp, Hood & Open Lapels', tmp / 'cloak_top.png'),
        ],
        [
            ('1:1 g05 Rear Drape & Wavy Hem', tmp / 'cloak_hem.png'),
            ('1:1 g01 Linen Sleeves & Mitered Vent', tmp / 'g01_sleeves.png'),
            ('1:1 g03 Herringbone Tweed & Knees', tmp / 'g03_tweed.png'),
            ('1:1 g04 Espresso Boots & Buckle', tmp / 'g04_boots.png'),
        ],
    ]
    out_png = out_dir / 'gate2_1to1_wayfarer_details.png'
    cb.compose_labeled_grid(
        rows, out_png, tile_w=w, tile_h=h,
        title=f'Gate 2 1:1 Details - Wayfarer (g01-g05) Full-Resolution Regional Inspection ({samples} spp)',
    )
    print(f'1:1 Wayfarer board saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_1to1_archer(render_views, anims_dir: Path, out_dir: Path, samples: int, w: int = 600, h: int = 760) -> Path:
    """Dedicated 1:1 close-up board covering Archer cuirass, cowl, boots, gloves cuff rim & 150deg Overhead."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / '1to1_archer'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'archer'
    p_base, comp = wb._archer_piece_specs(kit, include_cowl=False)
    p_cowl, _ = wb._archer_piece_specs(kit, include_cowl=True)

    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=None,
        samples=samples, width=w, height=h, focus_z_range=(0.94, 1.74),
        views=[('cf', -12.0, tmp / 'cuirass_pbr.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=None, clay_mode=True,
        samples=samples, width=w, height=h, focus_z_range=(0.94, 1.74),
        views=[('cc', -15.0, tmp / 'cuirass_clay.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_cowl, comp_morphs=comp, body_anim=None,
        samples=samples, width=w, height=h, focus_z_range=(1.44, 2.02),
        views=[('cwf', -16.0, tmp / 'cowl_front.png'), ('cwl', -85.0, tmp / 'cowl_left.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp,
        body_anim=anims_dir / 'Anim_OverheadReach.fbx', head_anim=anims_dir / 'Anim_HeadOverheadReach.fbx',
        anim_frame=10, samples=samples, width=w, height=h, focus_z_range=(1.10, 1.92),
        views=[('ov', -18.0, tmp / 'overhead_cuirass.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=None,
        samples=samples, width=w, height=h, focus_z_range=(0.0, 0.62),
        views=[('bt', -30.0, tmp / 'archer_boots.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp, body_anim=None,
        samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.19,
        views=[('gr', -28.0, tmp / 'gloves_rest.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_base, comp_morphs=comp,
        body_anim=anims_dir / 'Anim_FistClench30.fbx', head_anim=anims_dir / 'Anim_HeadFistClench30.fbx',
        anim_frame=10, samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.16,
        views=[('gf', -32.0, tmp / 'gloves_fist.png')],
    )

    rows = [
        [
            ('1:1 a01 Cuirass, Baldric & Tassets', tmp / 'cuirass_pbr.png'),
            ('1:1 a01 Cuirass & Tassets Clay', tmp / 'cuirass_clay.png'),
            ('1:1 a01 Hooded Cowl Front 3/4', tmp / 'cowl_front.png'),
            ('1:1 a01 Hooded Cowl Left Profile', tmp / 'cowl_left.png'),
        ],
        [
            ('1:1 a01 150deg Overhead Cuirass', tmp / 'overhead_cuirass.png'),
            ('1:1 a01 Sleek Boots & Split-Cuff', tmp / 'archer_boots.png'),
            ('1:1 a01 Gloves & Hollow Bracer Rim', tmp / 'gloves_rest.png'),
            ('1:1 a01 Gloves 30-Bone FistClench', tmp / 'gloves_fist.png'),
        ],
    ]
    out_png = out_dir / 'gate2_1to1_archer_details.png'
    cb.compose_labeled_grid(
        rows, out_png, tile_w=w, tile_h=h,
        title=f'Gate 2 1:1 Details - Archer Leather (a01) + Hooded Cowl Inspection ({samples} spp)',
    )
    print(f'1:1 Archer board saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png


def render_1to1_fullplate(render_views, anims_dir: Path, out_dir: Path, samples: int, w: int = 600, h: int = 760) -> Path:
    """Dedicated 1:1 close-up board covering Full Plate fluting, Open Armet, rigid gauntlets, M100-F100 legs & Overhead."""
    t0 = perf_counter()
    tmp = out_dir / '_gate2_renders' / '1to1_fullplate'
    tmp.mkdir(parents=True, exist_ok=True)
    kit = wb.WARDROBE_V2 / 'fullplate'
    p_cl, comp = wb._fullplate_piece_specs(kit, helm_mode='closed')
    p_op, _ = wb._fullplate_piece_specs(kit, helm_mode='open')

    render_views(
        build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=None, hide_head=True,
        samples=samples, width=w, height=h, focus_z_range=(0.94, 1.76),
        views=[('bf', -14.0, tmp / 'plate_torso_pbr.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=None, hide_head=True, clay_mode=True,
        samples=samples, width=w, height=h, focus_z_range=(0.94, 1.76),
        views=[('bc', -16.0, tmp / 'plate_torso_clay.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_op, comp_morphs=comp, body_anim=None,
        samples=samples, width=w, height=h, focus_z_range=(1.58, 2.06),
        views=[('of', -10.0, tmp / 'open_armet_front.png'), ('oq', -42.0, tmp / 'open_armet_q.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_cl, comp_morphs=comp, body_anim=None, hide_head=True,
        samples=samples, width=w, height=h, focus_bone='hand_l', focus_radius=0.19,
        views=[('gr', -28.0, tmp / 'gauntlets_rest.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_cl, comp_morphs=comp,
        body_anim=anims_dir / 'Anim_FistClench30.fbx', head_anim=anims_dir / 'Anim_HeadFistClench30.fbx',
        anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_bone='hand_l', focus_radius=0.16,
        views=[('gf', -32.0, tmp / 'gauntlets_fist.png')],
    )
    render_views(
        build_id='M100-F100', pieces=p_cl, comp_morphs=comp, body_anim=None, hide_head=True,
        samples=samples, width=w, height=h, focus_z_range=(0.0, 1.05),
        views=[('lg', -18.0, tmp / 'legs_m100f100.png')],
    )
    render_views(
        build_id='M050-F000', pieces=p_cl, comp_morphs=comp,
        body_anim=anims_dir / 'Anim_OverheadReach.fbx', head_anim=anims_dir / 'Anim_HeadOverheadReach.fbx',
        anim_frame=10, samples=samples, width=w, height=h, hide_head=True, focus_z_range=(1.05, 1.92),
        views=[('ov', -18.0, tmp / 'overhead_plate.png')],
    )

    rows = [
        [
            ('1:1 p01 Gothic Breastplate & Fluting', tmp / 'plate_torso_pbr.png'),
            ('1:1 p01 Breastplate Bare Clay', tmp / 'plate_torso_clay.png'),
            ('1:1 p01 Open Armet Front Face', tmp / 'open_armet_front.png'),
            ('1:1 p01 Open Armet 3/4 Rim & Liner', tmp / 'open_armet_q.png'),
        ],
        [
            ('1:1 p01 Rigid Gauntlets Rest & Cuff', tmp / 'gauntlets_rest.png'),
            ('1:1 p01 Rigid Gauntlets FistClench30', tmp / 'gauntlets_fist.png'),
            ('1:1 p01 M100-F100 Rigid Cuisses', tmp / 'legs_m100f100.png'),
            ('1:1 p01 150deg Overhead Mechanics', tmp / 'overhead_plate.png'),
        ],
    ]
    out_png = out_dir / 'gate2_1to1_fullplate_details.png'
    cb.compose_labeled_grid(
        rows, out_png, tile_w=w, tile_h=h,
        title=f'Gate 2 1:1 Details - 15th-Century Full Plate (p01) Inspection ({samples} spp)',
    )
    print(f'1:1 Full Plate board saved -> {out_png} ({perf_counter() - t0:.1f}s)', flush=True)
    return out_png
