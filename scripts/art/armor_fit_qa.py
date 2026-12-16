"""Generic Gate 2 & Gate 3 modular armor assembler, decoupled UE5 8-influence skinner,
hiddenRegions masker, 5-build evaluator, 5-pose motion verifier (including true overhead 150-deg
arm raise), and UE5 FBX/GLB exporter.

Usage:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \\
    --python scripts/art/armor_fit_qa.py -- \\
    --set-desc a01_archer_leather.json --gate1-dir /external/gate1 --out-dir /external/gate2 --stage gate2
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from asset_workspace import external_output  # noqa: E402
import armor_rig  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_qa  # noqa: E402
import garment_render  # noqa: E402
import people  # noqa: E402

CONTRASTING_BUILDS = [
    ('M000-F000', 0.0, 0.0),
    ('M050-F000', 0.5, 0.0),
    ('M100-F000', 1.0, 0.0),
    ('M050-F100', 0.5, 1.0),
    ('M100-F100', 1.0, 1.0),
]
MOTION_CLIPS = ['Idle', 'Walk', 'Run', 'Raised arms']


def _load_art_tool():
    spec = importlib.util.spec_from_file_location('art_tool', ART_DIR / 'art-tool.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_gate1_piece(blend_path: Path, piece_id: str):
    with bpy.data.libraries.load(str(blend_path), link=False) as (data_from, data_to):
        target = piece_id if piece_id in data_from.objects else data_from.objects[0]
        data_to.objects = [target]
    obj = data_to.objects[0]
    bpy.context.collection.objects.link(obj)
    obj.name = piece_id
    return obj


def _render_armor_closeups(scene, armor_objs: list, jpos: dict[str, Vector], out_path: Path, is_plate: bool):
    """Render 2-row (PBR | Bare Clay) x 4-col 1:1 structural close-ups tailored to armor landmarks."""
    w, h = 640, 640
    scene.render.resolution_x, scene.render.resolution_y = w, h
    cam = garment_render._ensure_camera(scene)
    head, sp5, pelv = jpos['head'], jpos['spine_05'], jpos['pelvis']
    ua_r, hand_l, calf_l, foot_l = jpos['upperarm_r'], jpos['hand_l'], jpos['calf_l'], jpos['foot_l']

    if is_plate:
        crops = [
            ('helm_gorget', Vector((0.0, -0.05, head.z - 0.04)), Vector((-0.9, -2.2, 0.1)), 0.48),
            ('cuirass_pauldron', Vector((0.0, -0.04, sp5.z - 0.08)), Vector((0.0, -2.4, 0.0)), 0.72),
            ('gauntlet_fauld', Vector((hand_l.x * 0.75, hand_l.y, hand_l.z + 0.05)), Vector((0.8, -2.0, 0.1)), 0.44),
            ('poleyn_sabaton', Vector((calf_l.x, -0.04, 0.5 * (calf_l.z + foot_l.z))), Vector((0.6, -2.4, 0.0)), 0.72),
        ]
    else:
        crops = [
            ('collar_pauldron', Vector((ua_r.x * 0.45, -0.04, sp5.z + 0.05)), Vector((-0.6, -2.2, 0.1)), 0.56),
            ('belt_tassets', Vector((0.0, -0.04, pelv.z + 0.02)), Vector((0.0, -2.2, 0.0)), 0.62),
            ('bracer_glove', Vector((hand_l.x * 0.88, hand_l.y, hand_l.z + 0.06)), Vector((0.7, -2.0, 0.1)), 0.42),
            ('knee_boot', Vector((calf_l.x, -0.04, 0.5 * (calf_l.z + foot_l.z))), Vector((0.6, -2.4, 0.0)), 0.72),
        ]

    orig_mats = {o.name: list(o.data.materials) for o in armor_objs}
    clay = garment_render.get_clay_material()
    grid = []
    for mode in ('pbr', 'clay'):
        garment_render.setup_studio_lighting(scene, Vector((0.0, 0.0, 1.15)), 2.032, clay_mode=(mode == 'clay'))
        for o in armor_objs:
            o.data.materials[0] = clay if mode == 'clay' else orig_mats[o.name][0]
        row = []
        for tag, focus, off, ortho in crops:
            fp = out_path.parent / f'_cu_{mode}_{tag}.png'
            garment_render._render_view(scene, cam, focus, off, ortho, fp)
            row.append(fp)
        grid.append(row)
    for o in armor_objs:
        o.data.materials[0] = orig_mats[o.name][0]
    garment_bake.stitch_grid(grid, out_path)
    for row in grid:
        for p in row:
            p.unlink(missing_ok=True)
    return out_path


def _export_fbx_glb(rig_obj, mesh_objs: list, out_stem: Path, include_anim: bool):
    bpy.ops.object.select_all(action='DESELECT')
    rig_obj.select_set(True)
    for o in mesh_objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    fbx_p, glb_p = out_stem.with_suffix('.fbx'), out_stem.with_suffix('.glb')
    bpy.ops.export_scene.fbx(
        filepath=str(fbx_p),
        use_selection=True,
        object_types={'ARMATURE', 'MESH'},
        use_mesh_modifiers=False,
        mesh_smooth_type='FACE',
        use_tspace=True,
        add_leaf_bones=False,
        use_armature_deform_only=True,
        bake_anim=include_anim,
        bake_anim_use_nla_strips=False,
        bake_anim_use_all_actions=include_anim,
        path_mode='COPY',
        embed_textures=True,
    )
    bpy.ops.export_scene.gltf(
        filepath=str(glb_p),
        export_format='GLB',
        use_selection=True,
        export_yup=True,
        export_skins=True,
        export_all_influences=True,
        export_def_bones=True,
        export_animations=include_anim,
        export_animation_mode='NLA_TRACKS' if include_anim else 'ACTIONS',
    )
    return fbx_p, glb_p


def run_armor_qa(args) -> int:
    t0 = time.monotonic()
    desc = json.loads(Path(args.set_desc).read_text(encoding='utf-8'))
    set_id = desc['setId']
    is_plate = desc['hiddenBodyPolicy']['mode'] == 'hide_all_enclosed'
    gate1_dir = Path(args.gate1_dir).resolve()
    out_dir = external_output(args.out_dir)
    boards_dir = out_dir / 'boards'
    export_dir = out_dir / 'exports'
    boards_dir.mkdir(parents=True, exist_ok=True)
    export_dir.mkdir(parents=True, exist_ok=True)

    pkg_path = Path(args.base_pkg).expanduser().resolve() if args.base_pkg else people.resolve_default_body_family(workspace=args.workspace)
    pkg = people.load_family(pkg_path)
    family = pkg['compiled']
    body_summary = people.validate_body_family(family, compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'))
    art_helpers = _load_art_tool()

    # Step 1: Skin all modular pieces once in neutral M050-F000 REST and compute neutral bindings
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig_n, body_n, _, jpos_n, _, _ = garment_body.build_rig_and_body(family, muscle=0.5, fullness=0.0, pose_json=None)
    neutral_sup, _, _ = garment_qa._build_body_support_dict(family, 0.5, 0.0, [], include_shorts=False, torso_only=False)

    piece_data = {}
    preflight_pieces = {}
    for pcfg in desc['pieces']:
        pid = pcfg['pieceId']
        g1_blend = gate1_dir / f'{pid}_gate1.blend'
        pobj = _load_gate1_piece(g1_blend, pid)
        armor_rig.skin_armor_piece(pobj, body_n, rig_n, jpos_n, pcfg['skinMode'])
        n_pts = np.array([tuple(v.co) for v in pobj.data.vertices], dtype=np.float64)
        binding = people.bind_surface(neutral_sup, 'body_dressform', n_pts) if pcfg['kind'] in ('torso_sleeves', 'legs') else None
        max_inf = max((len(v.groups) for v in pobj.data.vertices), default=0)
        pobj.data.calc_loop_triangles()
        preflight_pieces[pid] = {
            'triangles': len(pobj.data.loop_triangles),
            'maxBoneInfluences': max_inf,
            'minZM': round(float(n_pts[:, 2].min()), 4),
            'maxZM': round(float(n_pts[:, 2].max()), 4),
        }
        piece_data[pid] = {'cfg': pcfg, 'neutralPts': n_pts, 'binding': binding}

    master_blend = out_dir / f'{set_id}_neutral_skinned.blend'
    for o in list(bpy.context.scene.objects):
        if o.name in ('BodyWelded', 'BodyPosed'):
            bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(master_blend))

    builds_to_run = [('M050-F000', 0.5, 0.0)] if args.stage == 'gate2' else CONTRASTING_BUILDS
    summary = {
        'setId': set_id,
        'stage': args.stage,
        'bodyFamily': body_summary,
        'preflightPieces': preflight_pieces,
        'totalArmorTriangles': sum(v['triangles'] for v in preflight_pieces.values()),
        'boards': {},
        'exports': {},
        'builds': {},
    }

    grid_rows: list[list[Path]] = []
    for bname, muscle, fullness in builds_to_run:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rec = garment_body.make_build_recipe(family, muscle=muscle, fullness=fullness)
        ev = people.evaluate_body(family, rec)
        people.fit_parts(family, ev, parts=())
        motion_clips = people.fit_motion(family, ev, art_helpers, MOTION_CLIPS)
        mat_ids = [family['meshes'][mid]['materialId'] for mid in ev['activeMeshes']]
        mats = people.bake_materials(pkg, rec, out_dir / '_tex_cache', mat_ids)
        rig = people.build_scene(family, ev, mats, [], art_helpers)
        rig.location.z = 0.0
        body_objs = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
        joints = family['rig']['joints']
        c_m, inv_m = garment_body.BLENDER_TO_GLTF, garment_body.GLTF_TO_BLENDER
        rest_world = [inv_m @ Matrix(np.asarray(ev['restMatrices'][i * 16 : i * 16 + 16]).reshape(4, 4).T.tolist()) @ c_m for i in range(len(joints))]
        jpos_t = {pb.name: (rig.matrix_world @ pb.head).copy() for pb in rig.pose.bones}
        target_sup, _, _ = garment_qa._build_body_support_dict(family, muscle, fullness, [], include_shorts=False, torso_only=False)

        with bpy.data.libraries.load(str(master_blend), link=False) as (df, dt):
            dt.objects = [pcfg['pieceId'] for pcfg in desc['pieces']]
        loaded_by_id = {pcfg['pieceId']: pobj for pcfg, pobj in zip(desc['pieces'], dt.objects)}
        for pobj in loaded_by_id.values():
            bpy.context.collection.objects.link(pobj)
        legs_obj = next((loaded_by_id[p['pieceId']] for p in desc['pieces'] if p['kind'] == 'legs'), None)
        ordered_cfgs = sorted(desc['pieces'], key=lambda p: int(p.get('layerOrder', 0)))
        for pcfg in ordered_cfgs:
            pid = pcfg['pieceId']
            pobj = loaded_by_id[pid]
            if bname != 'M050-F000':
                armor_rig.resize_piece_to_build(
                    pobj,
                    piece_data[pid]['neutralPts'],
                    pcfg['kind'],
                    piece_data[pid]['binding'],
                    target_sup,
                    jpos_n,
                    jpos_t,
                    muscle,
                    fullness,
                    is_plate=is_plate,
                    legs_collider_obj=legs_obj if pcfg['kind'] == 'torso_sleeves' else None,
                )
            elif pcfg['kind'] == 'torso_sleeves' and legs_obj is not None:
                n_pts = piece_data[pid]['neutralPts']
                pelv_z, pelv_x = float(jpos_n['pelvis'].z), float(jpos_n['pelvis'].x)
                upper_lock = {
                    i for i in range(len(n_pts))
                    if n_pts[i, 2] >= pelv_z + 0.13 or abs(n_pts[i, 0] - pelv_x) > 0.30
                }
                garment_body.smooth_outward_clearance(
                    pobj, [legs_obj], ease_m=0.0075, lip_verts=upper_lock, diff_iters=8, final_guard_m=0.0045
                )
            pobj.parent = rig
            for mod in pobj.modifiers:
                if mod.type == 'ARMATURE':
                    mod.object = rig
        armor_objs = [loaded_by_id[p['pieceId']] for p in desc['pieces']]

        if not is_plate:
            torso_obj = next((loaded_by_id[p['pieceId']] for p in desc['pieces'] if p['kind'] == 'torso_sleeves'), None)
            armor_rig.clear_collar_over_neck(torso_obj, body_objs.get('headSkin'), jpos_t)
        hide_stats = armor_rig.apply_hidden_body_policy(body_objs, rig, jpos_t, desc['hiddenBodyPolicy'])
        summary['builds'][bname] = {'hiddenBody': hide_stats}

        if bname == 'M050-F000':
            cmp_p = boards_dir / f'{set_id}_vs_setA.png'
            cu_p = boards_dir / f'{set_id}_closeups.png'
            garment_render.render_set_a_comparison_board(
                bpy.context.scene, armor_objs, Path(desc['setARefDir']), desc['setARefPrefix'], cmp_p
            )
            _render_armor_closeups(bpy.context.scene, armor_objs, jpos_t, cu_p, is_plate=is_plate)
            summary['boards']['vs_setA'] = str(cmp_p)
            summary['boards']['closeups'] = str(cu_p)

            scene = bpy.context.scene
            scene.render.resolution_x, scene.render.resolution_y = 600, 820
            cam = garment_render._ensure_camera(scene)
            garment_render.setup_studio_lighting(scene, Vector((0.0, 0.0, 1.05)), 2.032, clay_mode=False)
            mot_tiles = []
            for clip in motion_clips:
                phase = 0.55 if clip['name'] in ('Walk', 'Run') else 0.5
                garment_qa._apply_clip_frame(rig, clip, joints, rest_world, frame_frac=phase)
                fp = boards_dir / f"_mot_{set_id}_{clip['name'].replace(' ', '_')}.png"
                off = Vector((-2.4, -3.2, 0.1)) if clip['name'] in ('Walk', 'Run') else Vector((0.0, -4.0, 0.0))
                garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.08)), off, 2.35, fp)
                mot_tiles.append(fp)

            armor_rig.apply_overhead_raise_pose(rig, joints, rest_world)
            fp_ov = boards_dir / f'_mot_{set_id}_Overhead150.png'
            garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.18)), Vector((0.0, -4.0, 0.0)), 2.55, fp_ov)
            mot_tiles.append(fp_ov)

            for pb in rig.pose.bones:
                pb.matrix_basis.identity()
            bpy.context.view_layer.update()
            for ao in armor_objs:
                ao.hide_render = True
            for mname in ('bodySkin_masked', 'headSkin_masked'):
                mc = bpy.data.objects.get(mname)
                if mc is not None:
                    mc.hide_render = True
            for bo in body_objs.values():
                bo.hide_render = False
            fp_un = boards_dir / f'_mot_{set_id}_UnequipRestored.png'
            garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.05)), Vector((0.0, -4.0, 0.0)), 2.35, fp_un)
            mot_tiles.append(fp_un)

            for ao in armor_objs:
                ao.hide_render = False
            for mname in ('bodySkin_masked', 'headSkin_masked'):
                mc = bpy.data.objects.get(mname)
                if mc is not None:
                    mc.hide_render = False
            for mid in hide_stats['maskedMeshes']:
                if mid in body_objs:
                    body_objs[mid].hide_render = True

            mot_board = boards_dir / f'{set_id}_motion_and_unequip.png'
            garment_bake.stitch_grid([mot_tiles[:3], mot_tiles[3:]], mot_board)
            for p in mot_tiles:
                p.unlink(missing_ok=True)
            summary['boards']['motion_and_unequip'] = str(mot_board)

            if args.stage == 'gate3':
                for ao in armor_objs:
                    fbx_p, glb_p = _export_fbx_glb(rig, [ao], export_dir / f'piece_{ao.name}', include_anim=False)
                    summary['exports'][f'piece_{ao.name}'] = {'fbx': str(fbx_p), 'glb': str(glb_p)}

        if args.stage == 'gate3':
            for pb in rig.pose.bones:
                pb.matrix_basis.identity()
            bpy.context.view_layer.update()
            scene = bpy.context.scene
            scene.render.resolution_x, scene.render.resolution_y = 520, 780
            cam = garment_render._ensure_camera(scene)
            garment_render.setup_studio_lighting(scene, Vector((0.0, 0.0, 1.03)), 2.032, clay_mode=False)
            row = []
            for vtag, off in (('front', Vector((0.0, -4.0, 0.0))), ('f34', Vector((-2.828, -2.828, 0.0))), ('back', Vector((0.0, 4.0, 0.0)))):
                fp = boards_dir / f'_grid_{set_id}_{bname}_{vtag}.png'
                garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.03)), off, 2.32, fp)
                row.append(fp)
            grid_rows.append(row)

            if bname in ('M050-F000', 'M100-F100'):
                garment_qa._attach_motion_actions(rig, motion_clips, joints, rest_world, art_helpers)
                vis_meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and not o.hide_render]
                fbx_p, glb_p = _export_fbx_glb(rig, vis_meshes, export_dir / f'char_{bname}_{set_id}', include_anim=True)
                summary['exports'][f'char_{bname}_{set_id}'] = {'fbx': str(fbx_p), 'glb': str(glb_p)}

    if args.stage == 'gate3' and grid_rows:
        b5 = boards_dir / f'{set_id}_5builds.png'
        garment_bake.stitch_grid(grid_rows, b5)
        for row in grid_rows:
            for p in row:
                p.unlink(missing_ok=True)
        summary['boards']['5builds'] = str(b5)

    summary['elapsedSeconds'] = round(time.monotonic() - t0, 2)
    (out_dir / f'{set_id}_{args.stage}_summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(summary, indent=2))
    return 0


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else argv[1:]
    p = argparse.ArgumentParser(prog='armor_fit_qa.py')
    p.add_argument('--set-desc', required=True)
    p.add_argument('--gate1-dir', required=True)
    p.add_argument('--out-dir', required=True)
    p.add_argument('--stage', choices=('gate2', 'gate3'), default='gate2')
    p.add_argument('--base-pkg', default=None)
    p.add_argument('--workspace', default=None)
    return run_armor_qa(p.parse_args(args_list))


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
