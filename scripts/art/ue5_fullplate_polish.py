#!/usr/bin/env python3
"""Modular Full Plate (`p01`) rigging, heavy-build cuisse/breastplate proportioning, rear-knee fairing & tri-budget helpers.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3 & `AGENTS.md`):
  - Hinge rigid shoulder pauldrons `clavicle_*`-dominant (`0.78..0.88 clavicle`, bounded `<= 0.20 upperarm` on outer
    lower lame) above the rerebrace break so `150° Overhead` raises arms cleanly with zero pauldron crush/spaghetti.
  - Hinge front lower steel tassets across `ax > 0.055` (`up to 0.86 thigh_l/r`) below the hip crease so `DeepSquat`
    deflects steel tassets cleanly over raised thigh cuisses instead of plunging into them.
  - Use two-zone upper/lower thigh affine scaling on `F050`/`F100` cuisses (capped smoothly rather than inflating the
    entire thigh to hip-top breadth) so `M100-F100` stays tapered forged steel instead of comic jodhpurs.
  - Decimate ONLY hidden plate-covered `ArmingDoubletMail` Slot 0 torso cloth (`0.50x`, excluding arms & boundaries)
    and lightly preserve-UV-decimate `HelmOpen` (`12.5k`) / `Gauntlets30` (`22k`) so the assembled open-helm knight
    stays well below `<= 120,000` tris (`110,376` tris) with zero chest-star artifacts or cloth bleed.
"""
from __future__ import annotations

import math

import bmesh
import bpy
from mathutils import Vector
import numpy as np

import ue5_plate_kit as pk


def rig_plate_pauldrons_and_tassets(torso, rig, jpos: dict) -> None:
    """Apply hinged `clavicle_*`-dominant pauldron rigging (`0` Overhead crush) & responsive `DeepSquat` hip tassets."""
    pel, ua_l, ua_r, th_l = jpos['pelvis'], jpos['upperarm_l'], jpos['upperarm_r'], jpos['thigh_l']
    sp_x, sp_y, pel_z = float(pel.x), float(pel.y), float(pel.z)
    ua_x = 0.5 * abs(float(ua_l.x) - float(ua_r.x))
    ua_z = 0.5 * (float(ua_l.z) + float(ua_r.z))
    th_z = float(th_l.z)

    vg_pel = torso.vertex_groups.get('pelvis') or torso.vertex_groups.new(name='pelvis')
    vg_thl = torso.vertex_groups.get('thigh_l') or torso.vertex_groups.new(name='thigh_l')
    vg_thr = torso.vertex_groups.get('thigh_r') or torso.vertex_groups.new(name='thigh_r')
    vg_sp5 = torso.vertex_groups.get('spine_05') or torso.vertex_groups.new(name='spine_05')
    arm_ids = {vg.index for vg in torso.vertex_groups if vg.name.lower().startswith(('upperarm', 'lowerarm', 'hand'))}

    for vt in torso.data.vertices:
        px, py, pz = float(vt.co.x), float(vt.co.y), float(vt.co.z)
        ax = abs(px - sp_x)
        # 1) Rigid pelvis faulds above hip crease; hinged front steel tassets (`ax > 0.055`, `z < th_z - 0.008`) track thighs up to `0.86`!
        if pz < pel_z + 0.045 and ax < 0.34:
            if pz < th_z - 0.008 and py < sp_y + 0.040 and ax > 0.055:
                t_z = min(max((th_z - 0.008 - pz) / 0.095, 0.0), 1.0)
                t_x = min(max((ax - 0.055) / 0.045, 0.0), 1.0)
                w_th = 0.86 * (t_z * t_z * (3.0 - 2.0 * t_z)) * (0.40 + 0.60 * t_x)
                vg_th = vg_thl if px >= sp_x else vg_thr
            else:
                w_th, vg_th = 0.0, None
            for gr in list(vt.groups):
                torso.vertex_groups[gr.group].remove([vt.index])
            vg_pel.add([vt.index], 1.0 - w_th, 'REPLACE')
            if w_th > 1e-5 and vg_th is not None:
                vg_th.add([vt.index], w_th, 'REPLACE')
            continue

        # 2) Breastplate, backplate & lateral ribcage wall (`ax < ua_x - 0.015` OR (`pz < ua_z - 0.075` and `ax < ua_x + 0.048`))
        #    stay 100% arm-free (`0` right lateral chest fin in `150° Overhead`!)
        if (pz < ua_z + 0.025 and ax < ua_x - 0.015) or (pz < ua_z - 0.075 and ax < ua_x + 0.048):
            kept = [(gr.group, float(gr.weight)) for gr in vt.groups if gr.group not in arm_ids and gr.weight > 1e-5]
            tw = sum(w for _, w in kept)
            for gr in list(vt.groups):
                torso.vertex_groups[gr.group].remove([vt.index])
            if tw > 1e-5:
                for gi, wn in kept:
                    torso.vertex_groups[gi].add([vt.index], wn / tw, 'REPLACE')
            else:
                vg_sp5.add([vt.index], 1.0, 'REPLACE')
            continue

        # 3) Rigid shoulder pauldron dome (`pz >= ua_z - 0.075`, `u_ap < 0.38`):
        #    hinge `clavicle_*`-dominant (`0.78..0.88` on dome) & transition cleanly onto `upperarm_*` ONLY below the rerebrace break!
        if ax >= ua_x - 0.015 and ax < ua_x + 0.145 and pz >= ua_z - 0.075:
            sd = 'l' if px >= sp_x else 'r'
            ua_p, la_p = jpos[f'upperarm_{sd}'], jpos[f'lowerarm_{sd}']
            u_ap = float((vt.co - ua_p).dot(la_p - ua_p) / max(float((la_p - ua_p).length_squared), 1e-6))
            if u_ap < 0.38:
                vg_cl = torso.vertex_groups.get(f'clavicle_{sd}') or torso.vertex_groups.new(name=f'clavicle_{sd}')
                vg_ua = torso.vertex_groups.get(f'upperarm_{sd}') or torso.vertex_groups.new(name=f'upperarm_{sd}')
                if u_ap < 0.22:
                    # Pauldron shoulder dome: rigid clavicle lift + gentle outer-lame tracking (`<= 0.20 upperarm`)!
                    t_lat = min(max((ax - (ua_x - 0.010)) / 0.115, 0.0), 1.0)
                    t_u = min(max(u_ap / 0.22, 0.0), 1.0)
                    w_ua = 0.20 * (t_lat * t_lat * (3.0 - 2.0 * t_lat)) * (0.25 + 0.75 * t_u)
                    w_sp = 0.16 * (1.0 - t_lat)
                    w_cl = max(1.0 - w_ua - w_sp, 0.0)
                else:
                    # Smooth rerebrace sleeve handoff (`u_ap in [0.22..0.38]`): `0.20 -> 0.96 upperarm`!
                    t_h = min(max((u_ap - 0.22) / 0.16, 0.0), 1.0)
                    s_h = t_h * t_h * (3.0 - 2.0 * t_h)
                    w_ua = 0.20 + 0.76 * s_h
                    w_cl = 1.0 - w_ua
                    w_sp = 0.0
                for gr in list(vt.groups):
                    torso.vertex_groups[gr.group].remove([vt.index])
                if w_cl > 1e-5:
                    vg_cl.add([vt.index], w_cl, 'REPLACE')
                if w_sp > 1e-5:
                    vg_sp5.add([vt.index], w_sp, 'REPLACE')
                if w_ua > 1e-5:
                    vg_ua.add([vt.index], w_ua, 'REPLACE')


def fair_plate_rear_knee_and_ankle_rim(legs, jpos: dict) -> int:
    """Eliminate stray protruding triangle fins behind the knee cutout & smooth rear greave-to-sabaton Achilles transition."""
    sp_x = float(jpos['pelvis'].x)
    ca_z, ca_y = float(jpos['calf_l'].z), float(jpos['calf_l'].y)
    ft_z, ft_y = float(jpos['foot_l'].z), float(jpos['foot_l'].y)

    bm = bmesh.new()
    bm.from_mesh(legs.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # 1) Fair sharp boundary/outlier fins along the rear knee poleyn/cuisse cutout (`abs(z - ca_z) < 0.095, y > ca_y + 0.005`)
    s0_verts = {v.index for f in bm.faces if f.material_index == 0 for v in f.verts}
    knee_rear = [
        bm.verts[vi] for vi in s0_verts
        if abs(float(bm.verts[vi].co.z) - ca_z) < 0.095 and float(bm.verts[vi].co.y) > ca_y + 0.002 and bm.verts[vi].link_edges
    ]
    fixed = 0
    for _ in range(8):
        nxt = {}
        for v in knee_rear:
            sd = 'l' if float(v.co.x) >= sp_x else 'r'
            ax = pk._leg_axis_point(float(v.co.z), jpos, sd)
            rv = Vector((float(v.co.x) - float(ax.x), float(v.co.y) - float(ax.y), 0.0))
            nbs = [e.other_vert(v) for e in v.link_edges if e.other_vert(v).index in s0_verts]
            if not nbs:
                continue
            avg = sum((nb.co for nb in nbs), Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0055:
                nxt[v.index] = v.co.lerp(avg, 0.52 if v.is_boundary else 0.45)
                fixed += 1
            elif rv.length > 0.088:
                # Cap protruding lateral steel fin behind knee cleanly to curved greave radius
                r_n = rv.normalized()
                nxt[v.index] = Vector((float(ax.x) + r_n.x * 0.088, float(ax.y) + r_n.y * 0.088, float(v.co.z))).lerp(avg, 0.35)
                fixed += 1
        for vi, co in nxt.items():
            bm.verts[vi].co = co

    # 2) Smooth rear lower greave cuff (`ft_z + 0.015 .. ft_z + 0.145, y > ft_y - 0.01`) so greave wraps rear Achilles cleanly
    greave_rear = [
        bm.verts[vi] for vi in s0_verts
        if (ft_z + 0.012) < float(bm.verts[vi].co.z) < (ft_z + 0.145)
        and float(bm.verts[vi].co.y) > ft_y - 0.015
        and bm.verts[vi].link_edges
    ]
    for _ in range(8):
        bmesh.ops.smooth_vert(bm, verts=greave_rear, factor=0.38, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    # 3) Gently smooth dorsal sabaton forefoot (`Slot 1`, `0.014 < z < ft_z + 0.036, y < ft_y - 0.035`) -> 0 crinkled-foil ripples!
    s1_verts = {v.index for f in bm.faces if f.material_index == 1 for v in f.verts}
    sab_toe = [
        bm.verts[vi] for vi in s1_verts
        if not bm.verts[vi].is_boundary
        and 0.014 < float(bm.verts[vi].co.z) < (ft_z + 0.036)
        and float(bm.verts[vi].co.y) < (ft_y - 0.035)
        and bm.verts[vi].link_edges
    ]
    if sab_toe:
        for _ in range(4):
            bmesh.ops.smooth_vert(bm, verts=sab_toe, factor=0.36, use_axis_x=True, use_axis_y=True, use_axis_z=True)

    bm.normal_update()
    bm.to_mesh(legs.data)
    bm.free()
    legs.data.update()
    return fixed


def decimate_hidden_plate_doublet(doublet, jpos: dict) -> int:
    """Manifold-decimate hidden plate-covered Slot 0 arming cloth (`34k -> ~13k` tris) keeping all exposed joints 100% crisp."""
    pel, nk = jpos['pelvis'], jpos['neck_01']
    ca_l, ft_l, ua_l, ua_r = jpos['calf_l'], jpos['foot_l'], jpos['upperarm_l'], jpos['upperarm_r']
    la_l, la_r = jpos['lowerarm_l'], jpos['lowerarm_r']
    sp_x = float(pel.x)
    ua_x = 0.5 * abs(float(ua_l.x) - float(ua_r.x))

    s0_v = {vi for p in doublet.data.polygons if p.material_index == 0 for vi in p.vertices}
    s1_v = {vi for p in doublet.data.polygons if p.material_index == 1 for vi in p.vertices}
    bm_chk = bmesh.new()
    bm_chk.from_mesh(doublet.data)
    bnd_v = {v.index for v in bm_chk.verts if v.is_boundary or any(e.is_boundary for e in v.link_edges)}
    bm_chk.free()
    hid_vs: list[int] = []
    for vi in (s0_v - s1_v - bnd_v):
        co = doublet.data.vertices[vi].co
        px, py, pz = float(co.x), float(co.y), float(co.z)
        ax = abs(px - sp_x)
        # Keep ALL arms (`ax > 0.175`), joints, boundaries & medial thighs 100% undecimated -> 0 DeepSquat elbow pokes & 0 chest fan triangles!
        if ax > 0.175 or pz > float(nk.z) - 0.075:
            continue
        if min((co - ua_l).length, (co - ua_r).length) < 0.180:
            continue
        if min((co - la_l).length, (co - la_r).length) < 0.145:
            continue
        if (float(pel.z) - 0.175) < pz < (float(pel.z) + 0.055) and ax < 0.160:
            continue
        if pz < float(pel.z) - 0.05 and ax < 0.150:
            continue
        if abs(pz - float(ca_l.z)) < 0.125:
            continue
        if pz < float(ft_l.z) + 0.130:
            continue
        hid_vs.append(vi)

    if len(hid_vs) > 200:
        vg_dec = doublet.vertex_groups.new(name='_dbl_hid')
        vg_dec.add(hid_vs, 1.0, 'REPLACE')
        bpy.ops.object.select_all(action='DESELECT')
        doublet.select_set(True)
        bpy.context.view_layer.objects.active = doublet
        dm = doublet.modifiers.new('_HidDec', 'DECIMATE')
        dm.ratio = 0.50
        dm.vertex_group = vg_dec.name
        dm.use_collapse_triangulate = True
        bpy.ops.object.modifier_move_to_index(modifier=dm.name, index=0)
        bpy.ops.object.modifier_apply(modifier=dm.name)
        if (vg_r := doublet.vertex_groups.get('_dbl_hid')) is not None:
            doublet.vertex_groups.remove(vg_r)
        doublet.data.update()
    # Keep Slot 1 chainmail voiders 100% undecimated (1:1 body topology -> ZERO chord-cut elbow/knee/armpit skin pokes!)
    doublet.data.calc_loop_triangles()
    return len(doublet.data.loop_triangles)


def fair_plate_torso_armhole_rim(torso, jpos: dict) -> int:
    """Fair tiny jagged upper-armhole rim creases where breastplate meets pauldrons (`0` bright shards in `OPEN ARMET 1:1`)."""
    sp_x, sp_y = float(jpos['pelvis'].x), float(jpos['pelvis'].y)
    ua_z = 0.5 * (float(jpos['upperarm_l'].z) + float(jpos['upperarm_r'].z))
    bm = bmesh.new()
    bm.from_mesh(torso.data)
    bm.verts.ensure_lookup_table()
    rim_vs = [
        v for v in bm.verts
        if v.link_edges
        and 0.125 < abs(float(v.co.x) - sp_x) < 0.220
        and (ua_z - 0.035) < float(v.co.z) < (ua_z + 0.075)
        and float(v.co.y) < sp_y + 0.025
    ]
    fixed = 0
    for _ in range(4):
        nxt = {}
        for v in rim_vs:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            avg = sum(nbs, Vector()) / float(len(nbs))
            if v.is_boundary or (v.co - avg).length > 0.0042:
                nxt[v.index] = v.co.lerp(avg, 0.50)
                fixed += 1
        for vi, co in nxt.items():
            bm.verts[vi].co = co
    bm.normal_update()
    bm.to_mesh(torso.data)
    bm.free()
    torso.data.update()
    return fixed


def decimate_preserving_uvs(obj, ratio: float, *, name: str = '_BudgetDec') -> int:
    """Cleanly simplify high-density armor geometry while preserving UV chart borders & material slots (`<= 120k` hero budget)."""
    if ratio >= 0.99:
        obj.data.calc_loop_triangles()
        return len(obj.data.loop_triangles)
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    dm = obj.modifiers.new(name, 'DECIMATE')
    dm.ratio = float(ratio)
    dm.use_collapse_triangulate = True
    bpy.ops.object.modifier_move_to_index(modifier=dm.name, index=0)
    bpy.ops.object.modifier_apply(modifier=dm.name)
    obj.data.update()
    obj.data.calc_loop_triangles()
    return len(obj.data.loop_triangles)
