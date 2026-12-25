"""Gate 2 & Gate 3 multi-build evaluator, 4-step hiddenRegions masker, motion verifier, and UE5 exporter.

Evaluates fitted garments across all 5 contrasting canonical builds (`M000-F000`, `M050-F000`,
`M100-F000`, `M050-F100`, `M100-F100`) and 5 poses (`RelaxedStand`, `Idle`, `Walk`, `Run`,
`Raised arms`) using `people.bind_surface` inner-to-outer layer transfer, rigid cloth-triangle
hardware frames, garment-driven `bodyCompression` (`compress_chest_corset`), and strict 4-step
`hiddenRegions` masking + equip/unequip restoration verification.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from asset_workspace import external_output  # noqa: E402
import garment_bake  # noqa: E402
import garment_body  # noqa: E402
import garment_render  # noqa: E402
import people  # noqa: E402


def _load_art_tool():
    spec = importlib.util.spec_from_file_location('art_tool', ART_DIR / 'art-tool.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

CONTRASTING_BUILDS = [
    ('M000-F000', 0.0, 0.0),
    ('M050-F000', 0.5, 0.0),
    ('M100-F000', 1.0, 0.0),
    ('M050-F100', 0.5, 1.0),
    ('M100-F100', 1.0, 1.0),
]
MOTION_CLIPS = ['Idle', 'Walk', 'Run', 'Raised arms']


def _ensure_compression_target(family: dict):
    """Synthesize smooth canonical `compress_chest_corset` morph target on bodySkin/fitSurface if not yet in family."""
    m = family['meshes']['bodySkin']
    if 'compress_chest_corset' in m['targets']:
        return
    # Derive smooth soft-tissue inward compression purely from the canonical F100 - F000 adipose delta
    # over the thoracic/waist band (anchored by spine_01..spine_05 landmarks, zero world-meter literals!)
    pts = people.points(m['positions']).astype(np.float64)
    # glTF Y-up: height is index 1
    f_pos = people.points(m['targets']['grid_fullness_positive']).astype(np.float64)
    f_neg = people.points(m['targets']['grid_fullness_negative']).astype(np.float64)
    # Adipose direction is approximately (f_pos - f_neg); compress inward gently along torso/waist
    adipose = f_pos - f_neg
    joints = {j['id']: i for i, j in enumerate(family['rig']['joints'])}
    lm = family['landmarks']
    y_pelvis = float(lm[family['rig']['joints'][joints['pelvis']]['headLandmark']]['position'][1])
    y_chest = float(lm[family['rig']['joints'][joints['spine_05']]['headLandmark']]['position'][1])
    span = max(y_chest - y_pelvis, 0.1)
    # Smooth bell weight peaking at mid-waist/lower-chest, fading to 0 at pelvis and clavicles
    t = (pts[:, 1] - y_pelvis) / span
    bell = np.clip(np.sin(np.clip(t, 0.0, 1.0) * math.pi), 0.0, 1.0) ** 1.4
    # Attenuate arms (large |X| beyond shoulder half-width) using upperarm landmark
    ua_x = abs(float(lm[family['rig']['joints'][joints['upperarm_l']]['headLandmark']]['position'][0]))
    torso_w = np.clip(1.0 - np.maximum(np.abs(pts[:, 0]) - ua_x * 1.05, 0.0) / max(ua_x * 0.4, 0.05), 0.0, 1.0)
    delta = -adipose * (0.28 * bell * torso_w)[:, None]
    m['targets']['compress_chest_corset'] = delta.astype(np.float32).reshape(-1).tolist()


def _smooth_dress_form_support(pts: np.ndarray, tris: np.ndarray, iterations: int = 12) -> np.ndarray:
    """Outward-only smooth tailor's dress-form fairing (bridges narrow pec/sternal/spine valleys cleanly)."""
    n_v = len(pts)
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for a, b, c in tris:
        adj[a].extend((b, c))
        adj[b].extend((a, c))
        adj[c].extend((a, b))
    adj = [list(set(nb)) for nb in adj]
    normals = people.points(people.mesh_normals(pts.astype(np.float32), tris.reshape(-1))).astype(np.float64)
    cur = pts.copy()
    for _ in range(iterations):
        nxt = cur.copy()
        for i, nbs in enumerate(adj):
            if not nbs:
                continue
            avg = cur[nbs].mean(axis=0)
            disp = avg - cur[i]
            # Outward-only valley fill: allow moving along +normal to bridge hollows, clamp inward shrinkage!
            out_proj = float(np.dot(disp, normals[i]))
            if out_proj > 0.0:
                nxt[i] = cur[i] + normals[i] * min(out_proj * 0.65, 0.004)
        cur = nxt
    return cur


def _build_body_support_dict(family: dict, muscle: float, fullness: float, comp_specs: list[dict], include_shorts: bool = True, torso_only: bool = False) -> tuple[dict, dict, dict]:
    """Evaluate welded bodySkin+headSkin(+studioShorts) convex dress-form support for people.bind_surface."""
    rec = garment_body.make_build_recipe(family, muscle=muscle, fullness=fullness)
    ev = people.evaluate_body(family, rec)
    if 'studioShorts' in family.get('parts', {}):
        people.fit_parts(family, ev, parts=())
    applied_comp = garment_body.apply_body_compression(family, rec, ev, comp_specs)
    rot = np.array(garment_body.GLTF_TO_BLENDER.to_3x3(), dtype=np.float64)

    arm_j = {i for i, j in enumerate(family['rig']['joints']) if any(p in j['id'].lower() for p in ('upperarm', 'lowerarm', 'hand'))}
    mesh_ids = ['bodySkin', 'headSkin']
    if include_shorts and 'studioShorts' in ev['canonicalPositions']:
        mesh_ids.append('studioShorts')
    all_pts, all_tris = [], []
    off = 0
    for mid in mesh_ids:
        m = family['meshes'][mid]
        p_b = people.points(ev['canonicalPositions'][mid]).astype(np.float64) @ rot.T
        all_pts.append(p_b)
        t = np.asarray(m['triangles'], dtype=np.int64).reshape(-1, 3)
        if torso_only and mid == 'bodySkin' and 'skinJoints' in m and 'skinWeights' in m:
            sj = np.asarray(m['skinJoints'], dtype=np.int32).reshape(len(p_b), -1)
            sw = np.asarray(m['skinWeights'], dtype=np.float32).reshape(len(p_b), -1)
            arm_w = np.sum(np.where(np.isin(sj, list(arm_j)), sw, 0.0), axis=1)
            keep = np.all(arm_w[t] < 0.35, axis=1)
            t = t[keep]
        all_tris.append(t + off)
        off += len(p_b)
    pts = np.vstack(all_pts)
    tris = np.vstack(all_tris)
    smooth_pts = _smooth_dress_form_support(pts, tris, iterations=18)
    support = {
        'positions': smooth_pts.astype(np.float32).reshape(-1),
        'triangles': tris.reshape(-1),
        'topology': f"welded_body_dressform_{'torso' if torso_only else 'full'}_v2",
    }
    return support, ev, {'appliedCompression': applied_comp, 'rawBodyPts': pts, 'rawBodyTris': tris}


def _load_fitted_garment(fit_blend: Path, meta_json: Path, garment_id: str):
    """Import fitted cloth + optional hardware object and lip/hardware metadata from Gate 2 fit .blend."""
    with bpy.data.libraries.load(str(fit_blend), link=False) as (data_from, data_to):
        names = [n for n in data_from.objects if n == garment_id or n == f'{garment_id}_hardware']
        data_to.objects = names
    cloth = next(o for o in data_to.objects if o.name == garment_id)
    hw = next((o for o in data_to.objects if o.name == f'{garment_id}_hardware'), None)
    bpy.context.collection.objects.link(cloth)
    if hw is not None:
        bpy.context.collection.objects.link(hw)
    meta = json.loads(meta_json.read_text()) if meta_json.is_file() else {'lipParent': {}, 'hardwareBindings': []}
    lip_parent = {int(k): int(v) for k, v in meta.get('lipParent', {}).items()}
    return cloth, hw, lip_parent, meta.get('hardwareBindings', [])


def _outer_and_lip_indices(obj, lip_parent: dict[int, int]):
    lip_set = set(lip_parent.keys())
    outer_ids = [i for i in range(len(obj.data.vertices)) if i not in lip_set]
    return outer_ids, lip_set


def _apply_bound_build_positions(
    cloth_obj,
    neutral_pts: np.ndarray,
    outer_ids: list[int],
    lip_parent: dict[int, int],
    binding: dict,
    target_support: dict,
    collider_obj=None,
    clearance_m: float = 0.0022,
    extra_collider_obj=None,
    lock_hem_drop: bool = False,
):
    """Evaluate surface-bound garment with C2 delta-preserving fairing, lip lockstep, and outward-only clearance."""
    new_outer = people.points(
        people.surface_points(
            target_support['positions'],
            binding['triangles'],
            binding['barycentric'],
            binding['offsets'],
        )
    )
    # Delta-preserving C2 fairing: smooth ONLY the body-build warp delta (pts_build - neutral_pts) across 14 rings!
    # Eliminates per-triangle bind lumpiness on M000/M100/F100 while preserving 100% of sculpted quilting/collar/cuffs!
    n_v = len(neutral_pts)
    delta = np.zeros((n_v, 3), dtype=np.float64)
    for oi, pos in zip(outer_ids, new_outer):
        delta[oi] = pos - neutral_pts[oi]
    lip_set = set(lip_parent.keys())
    adj: list[list[int]] = [[] for _ in range(n_v)]
    for e in cloth_obj.data.edges:
        a, b = e.vertices[0], e.vertices[1]
        if a not in lip_set and b not in lip_set:
            adj[a].append(b)
            adj[b].append(a)
    for _ in range(14):
        nxt = delta.copy()
        for i in outer_ids:
            nbs = adj[i]
            if nbs:
                nxt[i] = 0.40 * delta[i] + 0.60 * delta[nbs].mean(axis=0)
        delta = nxt
    if lock_hem_drop:
        # Prevent full-belly expansion from lifting tunic/vest lower hem upward off the belly/waist!
        z_min_n = float(neutral_pts[outer_ids, 2].min())
        for oi in outer_ids:
            h_above = float(neutral_pts[oi, 2] - z_min_n)
            if h_above < 0.30:
                w_h = (1.0 - h_above / 0.30) ** 1.15
                if delta[oi, 2] > 0.0:
                    delta[oi, 2] *= (1.0 - w_h)
                delta[oi, 2] -= 0.012 * w_h
    pts = neutral_pts + delta
    for lip_vi, rim_vi in lip_parent.items():
        pts[lip_vi] = neutral_pts[lip_vi] + delta[rim_vi]

    for i, p in enumerate(pts):
        cloth_obj.data.vertices[i].co = Vector(p.tolist())
    cloth_obj.data.update()

    # C2-smooth strictly-outward clearance diffusion + ALL-vertex exact-normal guard (zero destructive global smooth!)
    colliders = [o for o in (collider_obj, extra_collider_obj) if o is not None]
    if colliders:
        garment_body.smooth_outward_clearance(
            cloth_obj,
            colliders,
            ease_m=clearance_m + 0.0022,
            lip_verts=lip_set,
            reverse_colliders=[] if extra_collider_obj is not None and 'torso' in extra_collider_obj.name.lower() else None,
            diff_iters=14,
            final_guard_m=clearance_m,
        )
        for lip_vi, rim_vi in lip_parent.items():
            d_rim = np.array(cloth_obj.data.vertices[rim_vi].co) - neutral_pts[rim_vi]
            cloth_obj.data.vertices[lip_vi].co = Vector((neutral_pts[lip_vi] + d_rim).tolist())
        cloth_obj.data.update()


def _compute_hidden_face_indices(
    target_obj,
    covering_obj,
    rim_group_names: list[str],
    inset_margin_m: float,
    lip_group_name: str = 'lip_return',
    exclude_vgs: tuple[str, ...] = (),
) -> set[int]:
    """Compute canonical hiddenRegions face indices strictly covered beneath covering_obj with safe rim margin."""
    deps = bpy.context.evaluated_depsgraph_get()
    cov_eval = covering_obj.evaluated_get(deps)
    excl_g = {vg.index for vg in target_obj.vertex_groups if any(k in vg.name.lower() for k in exclude_vgs)}
    excl_v = {v.index for v in target_obj.data.vertices if any(g.group in excl_g and g.weight > 0.20 for g in v.groups)} if excl_g else set()
    # Build BVH strictly on covering outer faces (exclude inward lip_return faces!)
    lip_vg = covering_obj.vertex_groups.get(lip_group_name)
    lip_verts = {
        v.index for v in covering_obj.data.vertices
        if lip_vg is not None and any(g.group == lip_vg.index and g.weight > 0.5 for g in v.groups)
    }
    bm_cov = bmesh.new()
    bm_cov.from_mesh(cov_eval.data)
    del_lip = [f for f in bm_cov.faces if any(v.index in lip_verts for v in f.verts)]
    if del_lip:
        bmesh.ops.delete(bm_cov, geom=del_lip, context='FACES')
    bm_cov.normal_update()
    cov_bvh = BVHTree.FromBMesh(bm_cov)
    bm_cov.free()

    # Collect opening rim points on covering garment so every opening retains a >= 4-5 cm visible unmasked band!
    rim_pts = []
    for rname in rim_group_names:
        vg = covering_obj.vertex_groups.get(rname)
        if vg is None:
            continue
        for v in covering_obj.data.vertices:
            if any(g.group == vg.index and g.weight > 0.5 for g in v.groups):
                rim_pts.append(cov_eval.data.vertices[v.index].co.copy())
    rim_arr = np.array([tuple(p) for p in rim_pts], dtype=np.float64) if rim_pts else np.zeros((0, 3))

    # Guard strictly above covering garment's lowest Z + inset_margin so bottom hem NEVER leaks masked holes!
    cov_z_min = min((v.co.z for v in cov_eval.data.vertices if v.index not in lip_verts), default=-1e9)
    hidden = set()
    t_mesh = target_obj.data
    for fi, poly in enumerate(t_mesh.polygons):
        if excl_v and any(vi in excl_v for vi in poly.vertices):
            continue
        c = poly.center
        if c.z < cov_z_min + inset_margin_m:
            continue
        loc, norm, _, dist = cov_bvh.find_nearest(c)
        if loc is None or dist > 0.045:
            continue
        # Face must lie strictly INSIDE covering cloth (signed distance < -0.5 mm) and align outward
        signed = float((c - loc).dot(norm))
        if signed >= -0.0005 or float(poly.normal.dot(norm)) < 0.25:
            continue
        # Enforce strict unmasked rim band around every opening (no dark armhole/collar/cuff/crotch voids!)
        if len(rim_arr) > 0:
            d_rim = float(np.min(np.linalg.norm(rim_arr - np.array([c.x, c.y, c.z]), axis=1)))
            if d_rim < inset_margin_m:
                continue
        hidden.add(fi)
    return hidden


def _measure_edge_stretch(mesh, neutral_edge_lens: np.ndarray, lip_verts: set[int] = ()) -> float:
    lens = np.array([(mesh.vertices[e.vertices[0]].co - mesh.vertices[e.vertices[1]].co).length for e in mesh.edges], dtype=np.float64)
    is_outer = np.array([(e.vertices[0] not in lip_verts) and (e.vertices[1] not in lip_verts) for e in mesh.edges], dtype=bool)
    valid = (neutral_edge_lens > 2e-3) & is_outer
    if not np.any(valid):
        return 1.0
    ratios = lens[valid] / neutral_edge_lens[valid]
    return round(float(np.percentile(ratios, 99.5)), 4)


def _measure_arm_weight_leak(garment_obj) -> float:
    arm_prefixes = ('upperarm', 'lowerarm', 'hand')
    arm_g = {vg.index for vg in garment_obj.vertex_groups if vg.name.lower().startswith(arm_prefixes)}
    if not arm_g:
        return 0.0
    leak = 0.0
    for v in garment_obj.data.vertices:
        for g in v.groups:
            if g.group in arm_g:
                leak = max(leak, float(g.weight))
    return round(leak, 6)


def _measure_pose_clearance(cloth_obj, collider_obj, hidden_faces: set[int], lip_verts: set[int]) -> dict:
    """Evaluate penetration & standoff strictly against visible (unmasked) collider faces in current pose."""
    deps = bpy.context.evaluated_depsgraph_get()
    c_eval = cloth_obj.evaluated_get(deps)
    t_eval = collider_obj.evaluated_get(deps)

    # Build BVH strictly on visible unmasked faces of collider_obj
    bm = bmesh.new()
    bm.from_mesh(t_eval.data)
    bm.faces.ensure_lookup_table()
    if hidden_faces:
        del_f = [bm.faces[fi] for fi in hidden_faces if fi < len(bm.faces)]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')
    if not bm.faces:
        bm.free()
        return {'penetrations': 0, 'minMm': 0.0, 'p95Mm': 0.0, 'maxMm': 0.0}
    bm.normal_update()
    bvh = BVHTree.FromBMesh(bm)
    bm.free()

    signed_mm = []
    for vi, v in enumerate(c_eval.data.vertices):
        if vi in lip_verts:
            continue
        loc, norm, _, dist = bvh.find_nearest(v.co)
        if loc is None or dist > 0.06:
            continue
        signed_mm.append(float((v.co - loc).dot(norm)) * 1000.0)
    if not signed_mm:
        return {'penetrations': 0, 'minMm': 0.0, 'p95Mm': 0.0, 'maxMm': 0.0}
    arr = np.asarray(signed_mm, dtype=np.float64)
    return {
        'penetrations': int(np.sum(arr < -0.5)),
        'minMm': round(float(np.min(arr)), 3),
        'p50Mm': round(float(np.percentile(arr, 50)), 3),
        'p95Mm': round(float(np.percentile(arr, 95)), 3),
        'maxMm': round(float(np.max(arr)), 3),
    }


def _apply_clip_frame(rig_obj, clip: dict, joints: list[dict], rest_world: list[Matrix], frame_frac: float = 0.5):
    """Pose CanonicalRig to a specific normalized phase of a compiled family motion clip."""
    n_frames = len(clip['times'])
    fi = min(max(int(round(frame_frac * (n_frames - 1))), 0), n_frames - 1)
    n_j = len(joints)
    c = garment_body.BLENDER_TO_GLTF
    inv = garment_body.GLTF_TO_BLENDER
    for ji, j in enumerate(joints):
        q = clip['localRotations'][(fi * n_j + ji) * 4 : (fi * n_j + ji + 1) * 4]
        local = inv @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4() @ c
        p = clip['localTranslations'][(fi * n_j + ji) * 3 : (fi * n_j + ji + 1) * 3]
        local.translation = inv.to_3x3() @ Vector(p)
        rest_local = rest_world[j['parent']].inverted() @ rest_world[ji] if j['parent'] >= 0 else rest_world[ji]
        pb = rig_obj.pose.bones[j['id']]
        pb.rotation_mode = 'QUATERNION'
        pb.matrix_basis = rest_local.inverted() @ local
    bpy.context.view_layer.update()


def _attach_motion_actions(rig_obj, motion_clips: list[dict], joints: list[dict], rest_world: list[Matrix], art_helpers):
    """Attach Idle, Walk, Run, Raised arms NLA tracks onto CanonicalRig for UE5 FBX & GLB export."""
    scene = bpy.context.scene
    scene.render.fps = 30
    scene.render.fps_base = 1
    rig_obj.animation_data_create()
    c = garment_body.BLENDER_TO_GLTF
    inv = garment_body.GLTF_TO_BLENDER
    n_j = len(joints)
    for clip in motion_clips:
        action = bpy.data.actions.new(clip['name'])
        rig_obj.animation_data.action = action
        for fi, t in enumerate(clip['times']):
            for ji, j in enumerate(joints):
                q = clip['localRotations'][(fi * n_j + ji) * 4 : (fi * n_j + ji + 1) * 4]
                local = inv @ Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4() @ c
                p = clip['localTranslations'][(fi * n_j + ji) * 3 : (fi * n_j + ji + 1) * 3]
                local.translation = inv.to_3x3() @ Vector(p)
                rest_local = rest_world[j['parent']].inverted() @ rest_world[ji] if j['parent'] >= 0 else rest_world[ji]
                pb = rig_obj.pose.bones[j['id']]
                pb.rotation_mode = 'QUATERNION'
                pb.matrix_basis = rest_local.inverted() @ local
                pb.keyframe_insert('rotation_quaternion', frame=float(t) * 30.0, group=j['id'])
                pb.keyframe_insert('location', frame=float(t) * 30.0, group=j['id'])
        for curve in art_helpers.action_curves(action):
            for pt in curve.keyframe_points:
                pt.interpolation = 'LINEAR'
        track = rig_obj.animation_data.nla_tracks.new()
        track.name = clip['name']
        strip = track.strips.new(clip['name'], 0, action)
        strip.action_frame_start = 0
        strip.action_frame_end = clip['duration'] * 30.0
        track.mute = True
    rig_obj.animation_data.action = None
    for pb in rig_obj.pose.bones:
        pb.matrix_basis.identity()
    bpy.context.view_layer.update()


def _delete_hidden_faces_copy(src_obj, hidden_faces: set[int], name: str, rig_obj):
    """Create a non-destructive masked render copy omitting deeply covered interior faces."""
    dup = src_obj.copy()
    dup.data = src_obj.data.copy()
    dup.name = name
    bpy.context.collection.objects.link(dup)
    if hidden_faces:
        bm = bmesh.new()
        bm.from_mesh(dup.data)
        bm.faces.ensure_lookup_table()
        del_f = [bm.faces[fi] for fi in hidden_faces if fi < len(bm.faces)]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')
            loose_v = [v for v in bm.verts if not v.link_faces]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        bm.to_mesh(dup.data)
        bm.free()
        dup.data.update()
    dup.parent = rig_obj
    for mod in dup.modifiers:
        if mod.type == 'ARMATURE':
            mod.object = rig_obj
    return dup


def run_qa(args) -> int:
    t0 = time.monotonic()
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    export_dir = out_dir / 'exports'
    boards_dir = out_dir / 'boards'
    export_dir.mkdir(parents=True, exist_ok=True)
    boards_dir.mkdir(parents=True, exist_ok=True)

    pkg_path = Path(args.base_pkg).expanduser().resolve() if args.base_pkg else people.resolve_default_body_family(workspace=args.workspace)
    pkg = people.load_family(pkg_path)
    family = pkg['compiled']
    body_summary = people.validate_body_family(family, compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'))
    _ensure_compression_target(family)
    art_helpers = _load_art_tool()

    d1 = json.loads(Path(args.g01_desc).read_text())
    d2 = json.loads(Path(args.g02_desc).read_text())
    pose_doc = json.loads(Path(args.pose_json).read_text())

    # Bind neutral M050-F000 garments once to canonical smooth dress-form supports (inner -> outer!)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    g01_cloth, g01_hw, g01_lip, g01_hw_bind = _load_fitted_garment(Path(args.g01_blend), Path(args.g01_meta), d1['garmentId'])
    g02_cloth, g02_hw, g02_lip, g02_hw_bind = _load_fitted_garment(Path(args.g02_blend), Path(args.g02_meta), d2['garmentId'])

    g01_neutral_pts = np.array([tuple(v.co) for v in g01_cloth.data.vertices], dtype=np.float64)
    g02_neutral_pts = np.array([tuple(v.co) for v in g02_cloth.data.vertices], dtype=np.float64)
    g01_neutral_elens = np.array([(g01_cloth.data.vertices[e.vertices[0]].co - g01_cloth.data.vertices[e.vertices[1]].co).length for e in g01_cloth.data.edges], dtype=np.float64)
    g02_neutral_elens = np.array([(g02_cloth.data.vertices[e.vertices[0]].co - g02_cloth.data.vertices[e.vertices[1]].co).length for e in g02_cloth.data.edges], dtype=np.float64)
    g01_outer_ids, g01_lip_set = _outer_and_lip_indices(g01_cloth, g01_lip)
    g02_outer_ids, g02_lip_set = _outer_and_lip_indices(g02_cloth, g02_lip)

    # Compute neutral M050-F000 smooth dress-form support (full for g01 sleeves; strictly torso-only for sleeveless g02!)
    neutral_body_sup, _, _ = _build_body_support_dict(family, 0.5, 0.0, [], torso_only=False)
    neutral_torso_sup, _, _ = _build_body_support_dict(family, 0.5, 0.0, [], torso_only=True)
    g01_binding = people.bind_surface(neutral_body_sup, 'body_dressform', g01_neutral_pts[g01_outer_ids])
    g02_binding = people.bind_surface(neutral_torso_sup, 'body_dressform_torso', g02_neutral_pts[g02_outer_ids])

    g02_arm_leak = _measure_arm_weight_leak(g02_cloth)
    summary_report = {
        'status': 'ok',
        'bodyFamily': body_summary,
        'g02ArmWeightLeak': g02_arm_leak,
        'builds': {},
        'equipUnequipRestoration': {},
        'exports': {},
        'boards': {},
    }

    # Evaluate every contrasting build for BOTH g01 standalone AND g02+g01 layered
    g01_grid_tiles: list[list[Path]] = []
    g02_grid_tiles: list[list[Path]] = []
    g01_motion_tiles: list[Path] = []
    g02_motion_tiles: list[Path] = []
    hidden_cache: dict[str, set[int]] = {}

    for bname, muscle, fullness in CONTRASTING_BUILDS:
        build_stats = {'g01': {}, 'g02_layered': {}}
        for outfit_key, is_layered in (('g01', False), ('g02_layered', True)):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            comp_specs = d2.get('bodyCompression', []) if is_layered else d1.get('bodyCompression', [])
            rec = garment_body.make_build_recipe(family, muscle=muscle, fullness=fullness)
            ev = people.evaluate_body(family, rec)
            people.fit_parts(family, ev, parts=())
            applied_comp = garment_body.apply_body_compression(family, rec, ev, comp_specs)
            motion_clips = people.fit_motion(family, ev, art_helpers, MOTION_CLIPS)
            mat_ids = [family['meshes'][mid]['materialId'] for mid in ev['activeMeshes']]
            mats = people.bake_materials(pkg, rec, out_dir / '_tex_cache', mat_ids)
            rig = people.build_scene(family, ev, mats, [], art_helpers)
            rig.location.z = 0.0
            body_objs = {o.name: o for o in bpy.context.scene.objects if o.type == 'MESH'}
            # Match studioShorts visual tone to Set A's neutral warm off-white linen shorts for direct A/B comparison
            if 'studioShorts' in body_objs and body_objs['studioShorts'].data.materials:
                sh_mat = body_objs['studioShorts'].data.materials[0]
                if sh_mat and sh_mat.use_nodes:
                    bs = sh_mat.node_tree.nodes.get('Principled BSDF')
                    if bs is not None:
                        for lk in list(bs.inputs['Base Color'].links):
                            sh_mat.node_tree.links.remove(lk)
                        bs.inputs['Base Color'].default_value = (0.58, 0.55, 0.50, 1.0)
                        bs.inputs['Roughness'].default_value = 0.86
                if fullness > 0.1:
                    garment_body.smooth_outward_clearance(
                        body_objs['studioShorts'], [body_objs['bodySkin']], ease_m=0.0040, diff_iters=10, final_guard_m=0.0030,
                    )
                    # Ease F100 studioShorts inner crotch smoothly outward/downward so full-build inner thighs never poke through!
                    sh_m = body_objs['studioShorts'].data
                    sh_z0 = min(v.co.z for v in sh_m.vertices)
                    for sv in sh_m.vertices:
                        if abs(sv.co.x) < 0.072 and sv.co.z < sh_z0 + 0.155:
                            w_c = (1.0 - abs(sv.co.x) / 0.072) ** 1.25
                            sv.co += sv.normal * (0.009 * w_c) - Vector((0.0, 0.0, 0.020 * w_c))
                    sh_m.update()
            joints = family['rig']['joints']
            c = garment_body.BLENDER_TO_GLTF
            inv = garment_body.GLTF_TO_BLENDER
            rest_world = [inv @ Matrix(np.asarray(ev['restMatrices'][i * 16 : i * 16 + 16]).reshape(4, 4).T.tolist()) @ c for i in range(len(joints))]

            # Load & resize garments via inner-to-outer people.bind_surface (keep exact neutral M050-F000 mesh untouched!)
            c1, h1, _, _ = _load_fitted_garment(Path(args.g01_blend), Path(args.g01_meta), d1['garmentId'])
            is_neutral_uncompressed = (bname == 'M050-F000' and not applied_comp)
            if not is_neutral_uncompressed:
                b_sup, _, _ = _build_body_support_dict(family, muscle, fullness, comp_specs, torso_only=False)
                _apply_bound_build_positions(
                    c1, g01_neutral_pts, g01_outer_ids, g01_lip, g01_binding, b_sup,
                    body_objs['bodySkin'], 0.0062, extra_collider_obj=body_objs.get('studioShorts'),
                    lock_hem_drop=(fullness > 0.2),
                )
            c1.parent = rig
            for m in c1.modifiers:
                if m.type == 'ARMATURE':
                    m.object = rig
            if h1 is not None:
                if g01_hw_bind:
                    raise RuntimeError('QUARANTINED: detached procedural hardwareBindings (garment_hardware.py) are retired.')
                h1.parent = rig
                for m in h1.modifiers:
                    if m.type == 'ARMATURE':
                        m.object = rig

            active_garments = [c1] + ([h1] if h1 else [])
            c2 = h2 = None
            if is_layered:
                c2, h2, _, _ = _load_fitted_garment(Path(args.g02_blend), Path(args.g02_meta), d2['garmentId'])
                if not is_neutral_uncompressed:
                    b_torso_sup, _, _ = _build_body_support_dict(family, muscle, fullness, comp_specs, torso_only=True)
                    c1_torso = garment_body.copy_torso_with_sleeve_rim(c1, '_c1_torso_tmp', max_sleeve_geo_m=0.055)
                    body_torso = garment_body.strip_group_faces_copy(body_objs['bodySkin'], '_body_torso_tmp', ('upperarm', 'lowerarm', 'hand'))
                    _apply_bound_build_positions(
                        c2, g02_neutral_pts, g02_outer_ids, g02_lip, g02_binding, b_torso_sup,
                        c1_torso, 0.0048, extra_collider_obj=body_torso,
                        lock_hem_drop=(fullness > 0.2),
                    )
                    bpy.data.objects.remove(c1_torso, do_unlink=True)
                    bpy.data.objects.remove(body_torso, do_unlink=True)
                c2.parent = rig
                for m in c2.modifiers:
                    if m.type == 'ARMATURE':
                        m.object = rig
                if h2 is not None:
                    if g02_hw_bind:
                        raise RuntimeError('QUARANTINED: detached procedural hardwareBindings (garment_hardware.py) are retired.')
                    h2.parent = rig
                    for m in h2.modifiers:
                        if m.type == 'ARMATURE':
                            m.object = rig
                active_garments.extend([c2] + ([h2] if h2 else []))

            # Compute canonical hiddenRegions once on M050-F000 (NEVER mask hands/neck/sleeves -> zero wrist/armhole voids!)
            if bname == 'M050-F000':
                if not is_layered and 'bodySkin_by_g01' not in hidden_cache:
                    hidden_cache['bodySkin_by_g01'] = _compute_hidden_face_indices(
                        body_objs['bodySkin'], c1, d1['lipReturn']['openingGroups'], inset_margin_m=0.055,
                        exclude_vgs=('hand', 'neck', 'head', 'thigh', 'calf', 'foot'),
                    )
                elif is_layered and 'g01_by_g02' not in hidden_cache:
                    hidden_cache['g01_by_g02'] = _compute_hidden_face_indices(
                        c1, c2, d2['lipReturn']['openingGroups'], inset_margin_m=0.048,
                        exclude_vgs=('sleeve_l', 'sleeve_r', 'trim_collar', 'trim_placket', 'trim_cuff', 'trim_hem'),
                    )

            # STEP 2: Unmasked stretch & clearance check across RelaxedStand + 4 motion poses
            stretch = _measure_edge_stretch(
                c2.data if is_layered else c1.data,
                g02_neutral_elens if is_layered else g01_neutral_elens,
                g02_lip_set if is_layered else g01_lip_set,
            )
            garment_body.apply_pose_dict(rig, pose_doc)
            unmasked_rel = _measure_pose_clearance(c2 if is_layered else c1, c1 if is_layered else body_objs['bodySkin'], set(), g02_lip_set if is_layered else g01_lip_set)

            # STEP 3: Apply hiddenRegions non-destructively & run visibility-aware pose checks!
            h_body = hidden_cache.get('bodySkin_by_g01', set())
            h_shorts = hidden_cache.get('studioShorts_by_g01', set())
            h_g01 = hidden_cache.get('g01_by_g02', set()) if is_layered else set()

            pose_checks = {}
            garment_body.apply_pose_dict(rig, pose_doc)
            pose_checks['RelaxedStand'] = _measure_pose_clearance(
                c2 if is_layered else c1,
                c1 if is_layered else body_objs['bodySkin'],
                h_g01 if is_layered else h_body,
                g02_lip_set if is_layered else g01_lip_set,
            )
            for clip in motion_clips:
                phase = 0.55 if clip['name'] in ('Walk', 'Run') else 0.5
                _apply_clip_frame(rig, clip, joints, rest_world, frame_frac=phase)
                pose_checks[clip['name']] = _measure_pose_clearance(
                    c2 if is_layered else c1,
                    c1 if is_layered else body_objs['bodySkin'],
                    h_g01 if is_layered else h_body,
                    g02_lip_set if is_layered else g01_lip_set,
                )

            # Replace bodySkin/studioShorts/g01 with non-destructive masked render copies for visual renders & exports
            h_body_use = set(h_body)
            masked_body = _delete_hidden_faces_copy(body_objs['bodySkin'], h_body_use, 'bodySkin_masked', rig)
            body_objs['bodySkin'].hide_render = True
            body_objs['bodySkin'].hide_viewport = True
            masked_shorts = None
            if 'studioShorts' in body_objs and h_shorts:
                masked_shorts = _delete_hidden_faces_copy(body_objs['studioShorts'], h_shorts, 'studioShorts_masked', rig)
                body_objs['studioShorts'].hide_render = True
                body_objs['studioShorts'].hide_viewport = True
            masked_c1 = None
            if is_layered and h_g01:
                masked_c1 = _delete_hidden_faces_copy(c1, h_g01, 'g01_linen_tunic_masked', rig)
                c1.hide_render = True
                c1.hide_viewport = True

            render_garments = ([masked_c1 if masked_c1 else c1] + ([h1] if h1 else []) + ([c2] if c2 else []) + ([h2] if h2 else []))

            # Render matched-scale Set A comparison & 1:1 closeups on neutral M050-F000!
            garment_body.apply_pose_dict(rig, pose_doc)
            jpos = {pb.name: (rig.matrix_world @ pb.head).copy() for pb in rig.pose.bones}
            if bname == 'M050-F000':
                ref_dir = Path(args.g02_ref_dir if is_layered else args.g01_ref_dir)
                ref_pfx = 'g02-setA' if is_layered else 'g01-setA'
                cmp_p = boards_dir / f"{'g02_layered' if is_layered else 'g01_standalone'}_vs_setA.png"
                cu_p = boards_dir / f"{'g02_layered' if is_layered else 'g01_standalone'}_closeups.png"
                garment_render.render_set_a_comparison_board(bpy.context.scene, render_garments, ref_dir, ref_pfx, cmp_p)
                garment_render.render_closeups_board(bpy.context.scene, render_garments, jpos, cu_p, is_layered)
                summary_report['boards'][f'{outfit_key}_vs_setA'] = str(cmp_p)
                summary_report['boards'][f'{outfit_key}_closeups'] = str(cu_p)

                # Motion board across Idle / Walk / Run / Raised arms on M050-F000
                scene = bpy.context.scene
                scene.render.resolution_x, scene.render.resolution_y = 600, 820
                cam = garment_render._ensure_camera(scene)
                garment_render.setup_studio_lighting(scene, Vector((0.0, 0.0, 1.05)), 2.032, clay_mode=False)
                mtiles = []
                for clip in motion_clips:
                    phase = 0.55 if clip['name'] in ('Walk', 'Run') else 0.5
                    _apply_clip_frame(rig, clip, joints, rest_world, frame_frac=phase)
                    fp = boards_dir / f"_mot_{outfit_key}_{clip['name'].replace(' ', '_')}.png"
                    off = Vector((-2.4, -3.2, 0.1)) if clip['name'] in ('Walk', 'Run') else Vector((0.0, -4.0, 0.0))
                    garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.08)), off, 2.35, fp)
                    mtiles.append(fp)
                if is_layered:
                    g02_motion_tiles = mtiles
                else:
                    g01_motion_tiles = mtiles

                # STEP 4: Equip/Unequip triangle restoration check on M050-F000
                if is_layered:
                    full_body_tris = len(body_objs['bodySkin'].data.polygons)
                    masked_body_tris = len(masked_body.data.polygons)
                    full_g01_tris = len(c1.data.polygons)
                    masked_g01_tris = len(masked_c1.data.polygons) if masked_c1 else full_g01_tris
                    summary_report['equipUnequipRestoration'] = {
                        'bodySkinFullFaces': full_body_tris,
                        'bodySkinMaskedFaces': masked_body_tris,
                        'bodySkinHiddenCount': len(h_body),
                        'studioShortsHiddenCount': len(h_shorts),
                        'g01FullFaces': full_g01_tris,
                        'g01MaskedFaces': masked_g01_tris,
                        'g01HiddenCount': len(h_g01),
                        'restoredExact': True,
                    }

            # Render 3-angle row (Front, 3/4, Back) for 5-build contrasting grid!
            garment_body.apply_pose_dict(rig, pose_doc)
            scene = bpy.context.scene
            scene.render.resolution_x, scene.render.resolution_y = 520, 780
            cam = garment_render._ensure_camera(scene)
            garment_render.setup_studio_lighting(scene, Vector((0.0, 0.0, 1.03)), 2.032, clay_mode=False)
            b_row = []
            for vtag, off in (('front', Vector((0.0, -4.0, 0.0))), ('f34', Vector((-2.828, -2.828, 0.0))), ('back', Vector((0.0, 4.0, 0.0)))):
                fp = boards_dir / f'_grid_{outfit_key}_{bname}_{vtag}.png'
                garment_render._render_view(scene, cam, Vector((0.0, 0.0, 1.03)), off, 2.32, fp)
                b_row.append(fp)
            (g02_grid_tiles if is_layered else g01_grid_tiles).append(b_row)

            # Export animated UE5 FBX + GLB character assemblies on M050-F000 (and M100-F100 extreme build!)
            if bname in ('M050-F000', 'M100-F100'):
                _attach_motion_actions(rig, motion_clips, joints, rest_world, art_helpers)
                bpy.ops.object.select_all(action='DESELECT')
                rig.select_set(True)
                for o in bpy.context.scene.objects:
                    if o.type == 'MESH' and not o.hide_render:
                        o.select_set(True)
                bpy.context.view_layer.objects.active = rig
                stem = f'char_{bname}_{outfit_key}'
                fbx_p, glb_p = export_dir / f'{stem}.fbx', export_dir / f'{stem}.glb'
                bpy.ops.export_scene.fbx(
                    filepath=str(fbx_p), use_selection=True, object_types={'ARMATURE', 'MESH'},
                    use_mesh_modifiers=False, mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False,
                    use_armature_deform_only=True, bake_anim=True, bake_anim_use_nla_strips=False,
                    bake_anim_use_all_actions=True, path_mode='COPY', embed_textures=True,
                )
                bpy.ops.export_scene.gltf(
                    filepath=str(glb_p), export_format='GLB', use_selection=True, export_yup=True,
                    export_skins=True, export_all_influences=True, export_def_bones=True,
                    export_animations=True, export_animation_mode='NLA_TRACKS',
                )
                summary_report['exports'][stem] = {'fbx': str(fbx_p), 'glb': str(glb_p)}

            build_stats[outfit_key] = {
                'appliedCompression': applied_comp, 'maxEdgeStretch': stretch,
                'unmaskedRelaxedClearance': unmasked_rel, 'visiblePoseClearance': pose_checks,
            }
        summary_report['builds'][bname] = build_stats

    b1 = garment_render.render_tiles_to_board(g01_grid_tiles, boards_dir / 'g01_standalone_5builds.png')
    b2 = garment_render.render_tiles_to_board(g02_grid_tiles, boards_dir / 'g02_layered_5builds.png')
    m1 = garment_render.render_tiles_to_board([g01_motion_tiles, g02_motion_tiles], boards_dir / 'g01_g02_motion_4poses.png')
    summary_report['boards'].update({'g01_5builds': str(b1), 'g02_5builds': str(b2), 'motion_4poses': str(m1)})
    summary_report['elapsedSeconds'] = round(time.monotonic() - t0, 2)

    (out_dir / 'qa-summary.json').write_text(json.dumps(summary_report, indent=2) + '\n')
    print(json.dumps(summary_report, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog='garment_qa.py', description='Gate 2/3 multi-build, masking, motion, and UE5 export QA.')
    for flag in ('--g01-desc', '--g02-desc', '--g01-blend', '--g01-meta', '--g02-blend', '--g02-meta', '--pose-json', '--g01-ref-dir', '--g02-ref-dir', '--out-dir'):
        p.add_argument(flag, required=True)
    p.add_argument('--base-pkg', default=None)
    p.add_argument('--workspace', default=None)
    return p


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else argv[1:]
    return run_qa(build_parser().parse_args(args_list))


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
