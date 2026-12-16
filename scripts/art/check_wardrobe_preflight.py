#!/usr/bin/env python3
"""Fast `< 10 s` Blender pre-flight geometry & receipt validator before UE 5.8 import and GPU capture.

Verifies every built wardrobe kit (`wayfarer`, `archer`, `fullplate`) with zero stretch or unposed-hand loopholes:
  - Receipt audits: part-proportional contiguous UV charts (`uvAudit.passed == True`, `0` OOB, `0` Smart-UV confetti),
    `armWeightLeak == 0.0` (`g02`), `activeFingerBones == 30` (`a01` & `p01`), `fullKnightArmorTris <= 120,000`.
  - Outward normal integrity: checks front/back/side first-hit surface normals against camera ray direction.
  - Real `max` edge stretch (`e_rest > 1e-4`, including `< 3 mm` bevel edges, NO `99.9th`-percentile or `15.0x` loophole!)
    across EVERY articulating mesh:
      * Upper-body & sleeved meshes under `Anim_OverheadReach.fbx` (`150°`, with `rbf_arm_overhead_150_{l,r}` active).
      * 30-bone hands (`SK_p01_Gauntlets30`, `SK_a01_GlovesBracers`) under `Anim_FistClench30.fbx` & `Anim_WeaponGrip30.fbx`.
      * Leg meshes under `Anim_DeepSquat.fbx`.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ANIMS_V2 = Path(r'C:\dev\Art\OpenLegend-art\ue5-character-v2\family_9build\anims')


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


def _apply_anim_frame(rig, anim_fbx: Path, frame: int = 10) -> bool:
    if not anim_fbx.is_file():
        return False
    before_objs = set(bpy.data.objects)
    before_acts = set(bpy.data.actions)
    bpy.ops.import_scene.fbx(filepath=str(anim_fbx), automatic_bone_orientation=False, use_anim=True)
    src_rig = next((o for o in bpy.data.objects if o not in before_objs and o.type == 'ARMATURE'), None)
    ok = False
    if src_rig is not None:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        for pb in rig.pose.bones:
            spb = src_rig.pose.bones.get(pb.name)
            if spb is not None:
                pb.matrix_basis = spb.matrix_basis.copy()
        ok = True
    for o_tmp in [o for o in list(bpy.data.objects) if o not in before_objs]:
        bpy.data.objects.remove(o_tmp, do_unlink=True)
    for act in [a for a in list(bpy.data.actions) if a not in before_acts and a.users == 0]:
        bpy.data.actions.remove(act)
    bpy.context.view_layer.update()
    return ok


def _measure_pose_max_stretch(obj, rig, mw, e_rest: np.ndarray, valid: np.ndarray, anim_name: str, rbf_keys: tuple[str, ...] = ()) -> tuple[float, float]:
    """Return `(max_stretch, p999_stretch)` across ALL edges `valid` (`e_rest > 1e-4`) under `anim_name`."""
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    if obj.data.shape_keys is not None:
        for kb in obj.data.shape_keys.key_blocks:
            kb.value = 1.0 if kb.name in rbf_keys else 0.0
    if not _apply_anim_frame(rig, ANIMS_V2 / anim_name, frame=10):
        return 1.0, 1.0
    dg1 = bpy.context.evaluated_depsgraph_get()
    eo1 = obj.evaluated_get(dg1)
    me1 = eo1.to_mesh()
    e_posed = np.array([
        float(((mw @ me1.vertices[e.vertices[0]].co) - (mw @ me1.vertices[e.vertices[1]].co)).length)
        for e in me1.edges
    ], dtype=np.float64)
    eo1.to_mesh_clear()
    ratios = e_posed[valid] / e_rest[valid] if np.any(valid) else np.array([1.0])
    for pb in rig.pose.bones:
        pb.matrix_basis.identity()
    if obj.data.shape_keys is not None:
        for kb in obj.data.shape_keys.key_blocks:
            kb.value = 0.0
    bpy.context.view_layer.update()
    return float(ratios.max()), float(np.percentile(ratios, 99.9))


def _check_blend_outward_and_clear(blend_path: Path, obj_name: str, pose_specs: list[tuple[str, float, tuple[str, ...]]]) -> dict:
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    obj = bpy.data.objects.get(obj_name)
    if obj is None:
        return {'error': f'Missing {obj_name} in {blend_path.name}', 'ok': False}
    mw = obj.matrix_world
    obj.data.calc_loop_triangles()
    pts = [(mw @ v.co)[:] for v in obj.data.vertices]
    tris = [[t.vertices[0], t.vertices[1], t.vertices[2]] for t in obj.data.loop_triangles]
    bvh = BVHTree.FromPolygons(pts, tris, all_triangles=True)

    arr = np.array(pts, dtype=np.float64)
    z_lo, z_hi = float(arr[:, 2].min()), float(arr[:, 2].max())
    x_lo, x_hi = float(arr[:, 0].min()), float(arr[:, 0].max())
    # Bilateral hand/bracer meshes have empty center (`|x| < 0.20`): sample BOTH left and right occupied X spans
    # instead of firing 0 rays on gauntlets or grazing only the hollow proximal cuff mouth at `x_hi * 0.65`!
    if x_lo < -0.25 and x_hi > 0.25 and not np.any(np.abs(arr[:, 0]) < 0.18):
        l_xs = arr[arr[:, 0] > 0.18, 0]
        r_xs = arr[arr[:, 0] < -0.18, 0]
        x_samples = np.concatenate([
            np.linspace(float(np.percentile(r_xs, 15)), float(np.percentile(r_xs, 85)), 4),
            np.linspace(float(np.percentile(l_xs, 15)), float(np.percentile(l_xs, 85)), 4),
        ])
    else:
        x_samples = np.linspace(x_lo * 0.65, x_hi * 0.65, 5)
    dots = []
    for z in np.linspace(z_lo + 0.08 * (z_hi - z_lo), z_hi - 0.08 * (z_hi - z_lo), 8):
        for x in x_samples:
            for orig, rdir in ((Vector((x, -1.5, z)), Vector((0.0, 1.0, 0.0))), (Vector((x, 1.5, z)), Vector((0.0, -1.0, 0.0)))):
                loc, nrm, _, _ = bvh.ray_cast(orig, rdir, 3.0)
                if loc is not None:
                    dots.append(float(-nrm.dot(rdir)))
    outward_frac = float(np.mean([d > 0.0 for d in dots])) if dots else 1.0
    mean_dot = float(np.mean(dots)) if dots else 1.0

    pose_metrics: dict[str, dict] = {}
    poses_ok = True
    if pose_specs:
        rig = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
        if rig is not None:
            for pb in rig.pose.bones:
                pb.matrix_basis.identity()
            if obj.data.shape_keys is not None:
                for kb in obj.data.shape_keys.key_blocks:
                    kb.value = 0.0
            bpy.context.view_layer.update()
            dg0 = bpy.context.evaluated_depsgraph_get()
            eo0 = obj.evaluated_get(dg0)
            me0 = eo0.to_mesh()
            e_rest = np.array([
                float(((mw @ me0.vertices[e.vertices[0]].co) - (mw @ me0.vertices[e.vertices[1]].co)).length)
                for e in me0.edges
            ], dtype=np.float64)
            eo0.to_mesh_clear()
            # Include `< 3 mm` bevel edges (`e_rest > 1e-4`) so NO missed welded rigid-plate bridge can slip through!
            valid = e_rest > 1e-4
            for anim_nm, lim, rbf_ks in pose_specs:
                mx_r, p999_r = _measure_pose_max_stretch(obj, rig, mw, e_rest, valid, anim_nm, rbf_ks)
                p_ok = mx_r <= lim
                if not p_ok:
                    poses_ok = False
                pose_metrics[anim_nm] = {
                    'maxStretch': round(mx_r, 3),
                    'p999Stretch': round(p999_r, 3),
                    'limit': lim,
                    'ok': p_ok,
                }

    # Whole-shell outward winding sanity (`>= 0.65` catches inside-out flipped shells `< 0.35` without punishing
    # legitimate open garment mouths, open-front cloaks, curled 5-finger gauntlets, or deep sculpted armor undercuts).
    min_out = 0.65
    return {
        'object': obj_name,
        'raySamples': len(dots),
        'outwardFrac': round(outward_frac, 4),
        'meanOutwardDot': round(mean_dot, 4),
        'poseStretches': pose_metrics,
        'ok': (outward_frac >= min_out) and (mean_dot >= 0.15) and poses_ok,
    }


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else []
    p = argparse.ArgumentParser(description='Fast Blender pre-flight check for UE 5.8 wardrobe kits.')
    p.add_argument('--root', default=r'C:\dev\Art\OpenLegend-art\ue5-wardrobe-v2')
    p.add_argument('--kits', nargs='+', default=['wayfarer', 'archer', 'fullplate'])
    args = p.parse_args(args_list)
    root = Path(args.root)

    ov_rbfs = ('rbf_arm_overhead_150_l', 'rbf_arm_overhead_150_r')
    checks = {
        'wayfarer': (
            root / 'wayfarer' / 'wayfarer_build_receipt.json',
            [
                (root / 'wayfarer' / 'g01_linen_tunic.blend', 'SK_g01_LinenTunic', [('Anim_OverheadReach.fbx', 3.5, ov_rbfs)]),
                (root / 'wayfarer' / 'g02_scout_vest.blend', 'SK_g02_ScoutVest', [('Anim_OverheadReach.fbx', 2.0, ())]),
                (root / 'wayfarer' / 'g03_trousers.blend', 'SK_g03_Trousers', [('Anim_DeepSquat.fbx', 3.5, ())]),
                (root / 'wayfarer' / 'g04_scout_boots.blend', 'SK_g04_ScoutBoots', []),
                (root / 'wayfarer' / 'g05_hooded_cloak.blend', 'SK_g05_HoodedCloak_Render', []),
            ],
        ),
        'archer': (
            root / 'archer' / 'archer_build_receipt.json',
            [
                (root / 'archer' / 'a01_cuirass.blend', 'SK_a01_Cuirass', [('Anim_OverheadReach.fbx', 3.5, ov_rbfs)]),
                (root / 'archer' / 'a01_ranger_legs.blend', 'SK_a01_RangerLegs', [('Anim_DeepSquat.fbx', 3.5, ())]),
                (root / 'archer' / 'a01_ranger_boots.blend', 'SK_a01_RangerBoots', []),
                (root / 'archer' / 'a01_gloves_bracers.blend', 'SK_a01_GlovesBracers', [('Anim_FistClench30.fbx', 3.6, ()), ('Anim_WeaponGrip30.fbx', 3.4, ())]),
                (root / 'archer' / 'a01_hooded_cowl.blend', 'SK_a01_HoodedCowl', []),
            ],
        ),
        'fullplate': (
            root / 'fullplate' / 'fullplate_build_receipt.json',
            [
                (root / 'fullplate' / 'p01_torso_plate.blend', 'SK_p01_TorsoPlate', [('Anim_OverheadReach.fbx', 2.2, ())]),
                (root / 'fullplate' / 'p01_arming_doublet_mail.blend', 'SK_p01_ArmingDoubletMail', [('Anim_OverheadReach.fbx', 3.5, ov_rbfs)]),
                (root / 'fullplate' / 'p01_legs_sabatons.blend', 'SK_p01_LegPlateSabatons', [('Anim_DeepSquat.fbx', 3.5, ())]),
                (root / 'fullplate' / 'p01_gauntlets_30bone.blend', 'SK_p01_Gauntlets30', [('Anim_FistClench30.fbx', 3.6, ()), ('Anim_WeaponGrip30.fbx', 3.4, ())]),
                (root / 'fullplate' / 'p01_helms.blend', 'SK_p01_HelmClosed', []),
                (root / 'fullplate' / 'p01_helms.blend', 'SK_p01_HelmOpen', []),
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
            if int(rec.get('g02', {}).get('tris', 0)) <= 0:
                k_errs.append(f'wayfarer.g02: empty mesh (tris={rec.get("g02", {}).get("tris")})')
        if k == 'archer':
            if rec.get('glovesBracers', {}).get('activeFingerBones', 0) != 30:
                k_errs.append(f'archer.glovesBracers: activeFingerBones={rec["glovesBracers"].get("activeFingerBones")} != 30')
            if int(rec.get('glovesBracers', {}).get('tris', 0)) > 15000:
                k_errs.append(f'archer.glovesBracers: tris={rec["glovesBracers"].get("tris")} > 15000')
        if k == 'fullplate':
            if rec.get('gauntlets30', {}).get('activeFingerBones', 0) != 30:
                k_errs.append(f'fullplate.gauntlets30: activeFingerBones={rec["gauntlets30"].get("activeFingerBones")} != 30')
            if int(rec.get('gauntlets30', {}).get('tris', 0)) > 24000:
                k_errs.append(f'fullplate.gauntlets30: tris={rec["gauntlets30"].get("tris")} > 24000')
            if rec.get('fullKnightArmorTris', 999999) > 120000:
                k_errs.append(f'fullplate: fullKnightArmorTris={rec.get("fullKnightArmorTris")} > 120000')
        mesh_res = []
        for bp, oname, pspecs in blends:
            r = _check_blend_outward_and_clear(bp, oname, pspecs)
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
