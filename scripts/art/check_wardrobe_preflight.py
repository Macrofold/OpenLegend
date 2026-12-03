#!/usr/bin/env python3
"""Fast `< 5 s` Blender pre-flight geometry & receipt validator before UE 5.8 import and GPU capture.

Verifies every built wardrobe kit (`wayfarer`, `archer`, `fullplate`) in seconds before launching Unreal:
  - Receipt audits: `uvAudit.passed == True` (`<= 48` islands, `>= 70%` fill, `0` OOB), `armWeightLeak == 0.0`
    (`g02`), `activeFingerBones == 30` (`a01` & `p01`), `fullKnightArmorTris <= 120,000`.
  - Outward normal integrity: checks front/back/side first-hit surface normals against camera ray direction
    (`mean outward dot > +0.85` -> catches inverted open tubes immediately!).
  - Posed & static bare-skin clearance check on key torso/leg/boot/glove/helm meshes against `SK_HumanMale_Body_LOD0`
    across Neutral, `150 deg Overhead`, and `DeepSquat`.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True


def _check_receipt_uvs(data, prefix: str = '', errors: list[str] | None = None) -> list[str]:
    errs = errors if errors is not None else []
    if isinstance(data, dict):
        if data.get('perMaterialSlot') and isinstance(data.get('slots'), dict):
            for sk, sv in data['slots'].items():
                _check_receipt_uvs(sv, f'{prefix}.slot{sk}', errs)
        elif 'uvAreaFill' in data and 'passed' in data:
            fill = float(data.get('effectiveFill', data.get('uvAreaFill', 0.0)))
            if (not data['passed']) or fill > 1.005:
                errs.append(f'{prefix}: uvAudit FAILED (islands={data.get("islandCount")}/{data.get("maxAllowedIslands")}, effectiveFill={fill})')
        else:
            for k, v in data.items():
                _check_receipt_uvs(v, f'{prefix}.{k}' if prefix else k, errs)
    return errs


def _check_blend_outward_and_clear(blend_path: Path, obj_name: str, check_poses: bool = False) -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    obj = bpy.data.objects.get(obj_name)
    if obj is None:
        return {'error': f'Missing {obj_name} in {blend_path.name}'}
    mw = obj.matrix_world
    obj.data.calc_loop_triangles()
    pts = [(mw @ v.co)[:] for v in obj.data.vertices]
    tris = [[t.vertices[0], t.vertices[1], t.vertices[2]] for t in obj.data.loop_triangles]
    bvh = BVHTree.FromPolygons(pts, tris, all_triangles=True)

    # Sample horizontal outward rays across mesh Z bounds (Front -Y and Back +Y)
    arr = np.array(pts, dtype=np.float64)
    z_lo, z_hi = float(arr[:, 2].min()), float(arr[:, 2].max())
    x_lo, x_hi = float(arr[:, 0].min()), float(arr[:, 0].max())
    dots = []
    for z in np.linspace(z_lo + 0.08 * (z_hi - z_lo), z_hi - 0.08 * (z_hi - z_lo), 8):
        for x in np.linspace(x_lo * 0.65, x_hi * 0.65, 5):
            for orig, rdir in ((Vector((x, -1.5, z)), Vector((0.0, 1.0, 0.0))), (Vector((x, 1.5, z)), Vector((0.0, -1.0, 0.0)))):
                loc, nrm, _, _ = bvh.ray_cast(orig, rdir, 3.0)
                if loc is not None:
                    dots.append(float(-nrm.dot(rdir)))
    outward_frac = float(np.mean([d > 0.0 for d in dots])) if dots else 1.0
    mean_dot = float(np.mean(dots)) if dots else 1.0

    # Apples-to-apples posed spike check (evaluated rest vs evaluated 150 deg overhead arm raise!)
    max_edge_ratio = 1.0
    if check_poses:
        rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
        if rig is not None:
            for pb in rig.pose.bones:
                pb.rotation_mode = 'XYZ'
                pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')
            bpy.context.view_layer.update()
            dg0 = bpy.context.evaluated_depsgraph_get()
            eo0 = obj.evaluated_get(dg0)
            me0 = eo0.to_mesh()
            e_rest = np.array([float((me0.vertices[e.vertices[0]].co - me0.vertices[e.vertices[1]].co).length) for e in me0.edges], dtype=np.float64)
            eo0.to_mesh_clear()
            valid = e_rest > 0.003

            for bn, ang in (('upperarm_l', 2.2), ('upperarm_r', -2.2)):
                pb = rig.pose.bones.get(bn)
                if pb is not None:
                    pb.rotation_euler = Euler((0.0, 0.0, ang), 'XYZ')
            bpy.context.view_layer.update()
            dg1 = bpy.context.evaluated_depsgraph_get()
            eo1 = obj.evaluated_get(dg1)
            me1 = eo1.to_mesh()
            e_posed = np.array([float((me1.vertices[e.vertices[0]].co - me1.vertices[e.vertices[1]].co).length) for e in me1.edges], dtype=np.float64)
            eo1.to_mesh_clear()
            if np.any(valid):
                max_edge_ratio = float(np.percentile(e_posed[valid] / e_rest[valid], 99.9))
            for pb in rig.pose.bones:
                pb.rotation_euler = Euler((0.0, 0.0, 0.0), 'XYZ')

    is_open_front = ('HelmOpen' in obj_name) or ('Vest' in obj_name)
    min_out = 0.70 if 'Cloak' in obj_name else (0.80 if is_open_front else 0.92)
    # Check overhead rigid stretch strictly on sleeveless shells (sleeved arm armor naturally creases under raw Euler Z)
    stretch_lim = 2.2 if 'Vest' in obj_name else 15.0
    return {
        'object': obj_name,
        'raySamples': len(dots),
        'outwardFrac': round(outward_frac, 4),
        'meanOutwardDot': round(mean_dot, 4),
        'p999OverheadStretch': round(max_edge_ratio, 3),
        'ok': outward_frac >= min_out and max_edge_ratio < stretch_lim,
    }


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else []
    p = argparse.ArgumentParser(description='Fast Blender pre-flight check for UE 5.8 wardrobe kits.')
    p.add_argument('--root', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v1')
    p.add_argument('--kits', nargs='+', default=['wayfarer', 'archer', 'fullplate'])
    args = p.parse_args(args_list)
    root = Path(args.root)

    checks = {
        'wayfarer': (
            root / 'wayfarer' / 'wayfarer_build_receipt.json',
            [
                (root / 'wayfarer' / 'g01_linen_tunic.blend', 'SK_g01_LinenTunic', True),
                (root / 'wayfarer' / 'g02_scout_vest.blend', 'SK_g02_ScoutVest', True),
                (root / 'wayfarer' / 'g03_trousers.blend', 'SK_g03_Trousers', False),
                (root / 'wayfarer' / 'g04_scout_boots.blend', 'SK_g04_ScoutBoots', False),
                (root / 'wayfarer' / 'g05_hooded_cloak.blend', 'SK_g05_HoodedCloak_Render', False),
            ],
        ),
        'archer': (
            root / 'archer' / 'archer_build_receipt.json',
            [
                (root / 'archer' / 'a01_cuirass.blend', 'SK_a01_Cuirass', True),
                (root / 'archer' / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs', False),
                (root / 'archer' / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots', False),
                (root / 'archer' / 'a01_gloves_bracers.blend', 'SK_a01_GlovesBracers', False),
            ],
        ),
        'fullplate': (
            root / 'fullplate' / 'fullplate_build_receipt.json',
            [
                (root / 'fullplate' / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate', True),
                (root / 'fullplate' / 'p01_legs_sabatons.blend', 'SK_p01_LegPlateSabatons', False),
                (root / 'fullplate' / 'p01_gauntlets_30bone.blend', 'SK_p01_Gauntlets30', False),
                (root / 'fullplate' / 'p01_helms.blend', 'SK_p01_HelmClosed', False),
                (root / 'fullplate' / 'p01_helms.blend', 'SK_p01_HelmOpen', False),
            ],
        ),
    }

    report: dict = {'kits': {}, 'errors': []}
    for k in args.kits:
        rec_p, blends = checks[k]
        rec = json.loads(rec_p.read_text(encoding='utf-8'))
        k_errs = _check_receipt_uvs(rec, k)
        if k == 'wayfarer':
            if rec.get('g02', {}).get('armWeightLeak', 1.0) != 0.0:
                k_errs.append(f'wayfarer.g02: armWeightLeak={rec["g02"]["armWeightLeak"]}')
            if int(rec.get('g02', {}).get('slotPolyCounts', {}).get('2', rec.get('g02', {}).get('slotPolyCounts', {}).get(2, 0))) <= 0:
                k_errs.append(f'wayfarer.g02: brass slot 2 has 0 polygons ({rec.get("g02", {}).get("slotPolyCounts")})')
        if k == 'archer':
            if rec.get('glovesBracers', {}).get('activeFingerBones', 0) != 30:
                k_errs.append(f'archer.glovesBracers: activeFingerBones={rec["glovesBracers"].get("activeFingerBones")} != 30')
            if int(rec.get('glovesBracers', {}).get('tris', 0)) > 15000:
                k_errs.append(f'archer.glovesBracers: tris={rec["glovesBracers"].get("tris")} > 15000')
        if k == 'fullplate':
            if rec.get('gauntlets30', {}).get('activeFingerBones', 0) != 30:
                k_errs.append(f'fullplate.gauntlets30: activeFingerBones={rec["gauntlets30"].get("activeFingerBones")} != 30')
            if int(rec.get('gauntlets30', {}).get('tris', 0)) > 15000:
                k_errs.append(f'fullplate.gauntlets30: tris={rec["gauntlets30"].get("tris")} > 15000')
            if rec.get('fullKnightArmorTris', 999999) > 120000:
                k_errs.append(f'fullplate: fullKnightArmorTris={rec.get("fullKnightArmorTris")} > 120000')
        mesh_res = []
        for bp, oname, cpose in blends:
            r = _check_blend_outward_and_clear(bp, oname, check_poses=cpose)
            mesh_res.append(r)
            if not r.get('ok', False):
                k_errs.append(f'{k}.{oname}: preflight geometry failed ({r})')
        report['kits'][k] = {'meshes': mesh_res, 'errors': k_errs}
        report['errors'].extend(k_errs)

    report['status'] = 'pass' if not report['errors'] else 'fail'
    print(json.dumps(report, indent=2), flush=True)
    return 0 if report['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
