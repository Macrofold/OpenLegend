"""Generic, data-driven, Blender-modifier garment fitter for Unreal Engine 5 and OpenLegend families.

Replaces hand-coded procedural garment geometry and world-meter coordinate cutoffs with:
  1. Automatic pinned canonical body resolution (`foundation-sources.json`) + startup validation
     (`people.validate_body_family()`).
  2. A declarative JSON garment descriptor (`slot`, `layerOrder`, `donorMesh`, `hiddenRegions`,
     `bodyCompression`, `hardwareLandmarks`, `lipReturn`, `materialSet`, `unreal`).
  3. Native Blender 3D deformers (`SURFACE_DEFORM`/`MESH_DEFORM`, penetrating-only `SHRINKWRAP`
     `OUTSIDE_SURFACE`, `DATA_TRANSFER` `VGROUP_WEIGHTS` with UE5 8-influence skinning, and
     split-normal inward lip returns).
  4. Visibility-aware clipping diagnostics evaluated strictly on unmasked visible faces.

Usage:
  # Fast pre-flight without Blender GUI:
  python3 scripts/art/garment-fit.py validate-body [--base-pkg FAMILY_JSON] [--allow-unpinned-body]
  python3 scripts/art/garment-fit.py validate-descriptor --descriptor garment.json

  # Full modifier-based fit and UE5 export in Blender 5.2+:
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \\
    --python scripts/art/garment-fit.py -- fit --descriptor garment.json --out-dir /external/out

See `docs/production-workflows/art-flows/wardrobe.md` for the full authoring contract.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
ART_DIR = Path(__file__).resolve().parent
SCRIPTS_DIR = ART_DIR.parent
for _p in (str(SCRIPTS_DIR), str(ART_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from asset_workspace import external_output  # noqa: E402
import people  # noqa: E402

VALID_SLOTS = {
    'inner_torso',
    'outer_torso',
    'legs',
    'footwear',
    'hands',
    'headwear',
    'cloak',
    'belt',
    'armor',
    'accessory',
}
VALID_FIT_CLASSES = {'surface', 'bridge', 'rigid'}
VALID_DEFORM_METHODS = {'surface_deform', 'mesh_deform', 'none'}
ALLOWED_DESCRIPTOR_KEYS = {
    'garmentId',
    'slot',
    'layerOrder',
    'donorMesh',
    'retopoMesh',
    'fitClass',
    'deformMethod',
    'sleeveless',
    'excludedBonePrefixes',
    'clearanceMm',
    'hiddenRegions',
    'bodyCompression',
    'hardwareLandmarks',
    'lipReturn',
    'materialSet',
    'unreal',
}
UE5_GARMENT_LOD0_TRIS_TARGET = 15_000
UE5_DEFAULT_MAX_INFLUENCES = 8


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def validate_descriptor_dict(doc: dict, base_dir: Path | None = None) -> dict:
    """Validate a declarative garment descriptor without executing any procedural code."""
    if not isinstance(doc, dict):
        raise ValueError('Garment descriptor must be a JSON object.')
    unknown = sorted(set(doc.keys()) - ALLOWED_DESCRIPTOR_KEYS)
    if unknown:
        raise ValueError(f'Unknown descriptor field(s): {unknown}')
    for req in ('garmentId', 'slot', 'layerOrder', 'donorMesh'):
        if req not in doc:
            raise ValueError(f'Missing required descriptor field: {req!r}')
    if not isinstance(doc['garmentId'], str) or not doc['garmentId'].strip():
        raise ValueError('garmentId must be a non-empty string.')
    if doc['slot'] not in VALID_SLOTS:
        raise ValueError(f"slot must be one of {sorted(VALID_SLOTS)}, got {doc['slot']!r}.")
    if type(doc['layerOrder']) is not int or doc['layerOrder'] < 0:
        raise ValueError('layerOrder must be a non-negative integer.')
    fit_class = doc.get('fitClass', 'surface')
    if fit_class not in VALID_FIT_CLASSES:
        raise ValueError(f"fitClass must be one of {sorted(VALID_FIT_CLASSES)}, got {fit_class!r}.")
    deform = doc.get('deformMethod', 'surface_deform')
    if deform not in VALID_DEFORM_METHODS:
        raise ValueError(f"deformMethod must be one of {sorted(VALID_DEFORM_METHODS)}, got {deform!r}.")
    for idx, mask in enumerate(doc.get('hiddenRegions', ())):
        if not isinstance(mask, dict) or not isinstance(mask.get('meshId'), str) or not isinstance(mask.get('regions'), list):
            raise ValueError(f'hiddenRegions[{idx}] requires string meshId and list regions.')
    for idx, comp in enumerate(doc.get('bodyCompression', ())):
        if not isinstance(comp, dict) or not isinstance(comp.get('meshId'), str) or not isinstance(comp.get('target'), str):
            raise ValueError(f'bodyCompression[{idx}] requires string meshId and string target.')
        w = comp.get('weight', 0.0)
        if isinstance(w, bool) or not isinstance(w, (int, float)) or not 0.0 <= float(w) <= 1.0:
            raise ValueError(f'bodyCompression[{idx}].weight must lie in [0, 1].')
    lip = doc.get('lipReturn')
    if lip is not None:
        if not isinstance(lip, dict) or not isinstance(lip.get('openingGroups', []), list):
            raise ValueError('lipReturn must be an object with openingGroups list.')
    mesh_key = 'retopoMesh' if doc.get('retopoMesh') else 'donorMesh'
    mesh_path = Path(doc[mesh_key])
    if base_dir is not None and not mesh_path.is_absolute():
        mesh_path = (base_dir / mesh_path).resolve()
    return {
        'garmentId': doc['garmentId'],
        'slot': doc['slot'],
        'layerOrder': doc['layerOrder'],
        'fitClass': fit_class,
        'deformMethod': deform,
        'activeMeshPath': str(mesh_path),
        'hiddenRegionCount': sum(len(m.get('regions', [])) for m in doc.get('hiddenRegions', ())),
        'bodyCompressionCount': len(doc.get('bodyCompression', ())),
    }


def resolve_and_validate_body(base_pkg: str | None, allow_unpinned: bool, workspace: str | None = None):
    """Resolve canonical family.json (defaulting to foundation-sources.json) and assert validity."""
    pkg_path = Path(base_pkg).expanduser().resolve() if base_pkg else people.resolve_default_body_family(workspace=workspace)
    pkg = people.load_family(pkg_path)
    summary = people.validate_body_family(
        pkg['compiled'],
        allow_unpinned=allow_unpinned,
        compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'),
    )
    summary['packagePath'] = str(pkg_path)
    return pkg, summary


def _import_mesh(path: Path):
    import bpy

    before = set(bpy.context.scene.objects)
    suffix = path.suffix.lower()
    if suffix in ('.glb', '.gltf'):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == '.fbx':
        bpy.ops.import_scene.fbx(filepath=str(path), anim_offset=0)
    elif suffix == '.obj':
        bpy.ops.wm.obj_import(filepath=str(path))
    elif suffix in ('.usd', '.usda', '.usdc'):
        bpy.ops.wm.usd_import(filepath=str(path))
    else:
        raise ValueError(f'Unsupported garment mesh format: {path.name}')
    added = [o for o in bpy.context.scene.objects if o not in before]
    meshes = [o for o in added if o.type == 'MESH' and not any(c.name == 'glTF_not_exported' for c in o.users_collection)]
    if not meshes:
        raise ValueError(f'No mesh object imported from {path}')
    for obj in added:
        if obj.animation_data is not None:
            obj.animation_data.action = None
    return meshes[0], added


def _build_body_collider_and_armature(family: dict, compression_specs: list[dict], hidden_specs: list[dict]):
    """Build neutral welded bodySkin + headSkin collider (with compression applied) and visible mask."""
    import bmesh
    import bpy
    from mathutils import Matrix, Vector

    c = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    inv = c.inverted()

    neutral_recipe = {
        'family': family['reference'],
        'controls': {k: d['default'] for k, d in family['controls'].items()},
        'selections': {
            family['faceSelectionRole']: next(iter(family['facePresets'])),
            **{role: next(iter(opts)) for role, opts in family['selectionParts'].items()},
        },
    }
    evaluated = people.evaluate_body(family, neutral_recipe)
    positions = {k: v.copy() for k, v in evaluated['canonicalPositions'].items()}
    scale = evaluated['scale']

    # Apply garment-driven body compression targets at neutral evaluation before fitting.
    applied_compression = []
    max_comp: dict[tuple[str, str], float] = {}
    for entry in compression_specs:
        w = people._resolve_compression_weight(family, neutral_recipe, entry)
        if w > 0.0:
            key = (entry['meshId'], entry['target'])
            max_comp[key] = max(max_comp.get(key, 0.0), w)
    for (mesh_id, target_name), w in sorted(max_comp.items()):
        m = family['meshes'].get(mesh_id)
        if m is not None and target_name in m.get('targets', {}) and mesh_id in positions:
            delta = people.flat(m['targets'][target_name]).astype(np.float64) * (w * scale)
            positions[mesh_id] = (positions[mesh_id].astype(np.float64) + delta).astype(np.float32)
            applied_compression.append({'meshId': mesh_id, 'target': target_name, 'weight': round(w, 6)})
    if applied_compression:
        for seam in family.get('seams', ()):
            src = people.points(positions[seam['bodyMesh']])
            dst = people.points(positions[seam['headMesh']])
            dst[np.asarray(seam['headVertices'])] = src[np.asarray(seam['bodyVertices'])]

    # Build Blender Armature matching canonical rest pose.
    joints = family['rig']['joints']
    arm = bpy.data.armatures.new('CanonicalRig')
    rig = bpy.data.objects.new('CanonicalRig', arm)
    bpy.context.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for idx, joint in enumerate(joints):
        mat = inv @ Matrix(np.asarray(evaluated['restMatrices'][idx * 16 : idx * 16 + 16]).reshape(4, 4).T.tolist()) @ c
        bone = arm.edit_bones.new(joint['id'])
        bone.length = 0.1
        bone.matrix = mat
        bone.length = max(
            (Vector(evaluated['landmarks'][joint['tailLandmark']]) - Vector(evaluated['landmarks'][joint['headLandmark']])).length,
            0.0001,
        )
        if joint['parent'] >= 0:
            bone.parent = arm.edit_bones[joints[joint['parent']]['id']]
    bpy.ops.object.mode_set(mode='OBJECT')

    # Collect hidden face indices per canonical mesh for visibility-aware clipping checks.
    hidden_by_mesh: dict[str, set[int]] = {}
    for mask in hidden_specs:
        m = family['meshes'].get(mask['meshId'])
        if m is None:
            continue
        regions_map = m.get('regions', {})
        face_set = hidden_by_mesh.setdefault(mask['meshId'], set())
        for region_name in mask.get('regions', ()):
            if region_name in regions_map:
                face_set.update(regions_map[region_name])

    # Build combined welded upper+lower collider mesh (`bodySkin` + `headSkin`) with vertex weights.
    skin_ids = [m for m in ('bodySkin', 'headSkin') if m in family['meshes'] and m in positions]
    all_verts = []
    all_tris = []
    visible_tri_flags = []
    all_joint_rows = []
    vert_offset = 0
    for mesh_id in skin_ids:
        m = family['meshes'][mesh_id]
        pts = people.points(positions[mesh_id])
        coords = [inv.to_3x3() @ Vector(p) for p in pts]
        tris = np.asarray(m['triangles'], dtype=np.int64).reshape(-1, 3)
        hidden_faces = hidden_by_mesh.get(mesh_id, set())
        all_verts.extend(coords)
        for fi, tri in enumerate(tris):
            all_tris.append((int(tri[0]) + vert_offset, int(tri[1]) + vert_offset, int(tri[2]) + vert_offset))
            visible_tri_flags.append(fi not in hidden_faces)
        src_map = m.get('sourceVertexIndices')
        ji = np.asarray(m.get('jointIndices', []), dtype=np.int64).reshape(-1, 4) if m.get('jointIndices') else None
        jw = np.asarray(m.get('jointWeights', []), dtype=np.float64).reshape(-1, 4) if m.get('jointWeights') else None
        per_vert_weights: list[dict[int, float]] = [{} for _ in range(len(pts))]
        if ji is not None and jw is not None:
            for row_idx, (js, ws) in enumerate(zip(ji, jw)):
                cv = int(src_map[row_idx]) if src_map is not None else row_idx
                if 0 <= cv < len(per_vert_weights):
                    for j, w in zip(js, ws):
                        if w > 0.0:
                            per_vert_weights[cv][int(j)] = max(per_vert_weights[cv].get(int(j), 0.0), float(w))
        all_joint_rows.extend(per_vert_weights)
        vert_offset += len(pts)

    col_mesh = bpy.data.meshes.new('CanonicalBodyCollider')
    col_mesh.from_pydata([tuple(v) for v in all_verts], [], all_tris)
    col_mesh.update()
    col_obj = bpy.data.objects.new('CanonicalBodyCollider', col_mesh)
    bpy.context.collection.objects.link(col_obj)
    for poly in col_mesh.polygons:
        poly.use_smooth = True
    vgroups = [col_obj.vertex_groups.new(name=j['id']) for j in joints]
    for v_idx, wmap in enumerate(all_joint_rows):
        total = sum(wmap.values())
        if total > 0.0:
            for j_idx, w in wmap.items():
                vgroups[j_idx].add([v_idx], w / total, 'REPLACE')

    # Weld exact coincident neck seam vertices cleanly without changing exterior shape.
    bm = bmesh.new()
    bm.from_mesh(col_mesh)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(col_mesh)
    bm.free()
    col_mesh.update()

    # Build a separate visible-only collider mesh for visibility-aware clipping diagnostics.
    vis_tris = [t for t, keep in zip(all_tris, visible_tri_flags) if keep]
    vis_mesh = bpy.data.meshes.new('VisibleBodyCollider')
    vis_mesh.from_pydata([tuple(v) for v in all_verts], [], vis_tris)
    vis_mesh.update()
    vis_obj = bpy.data.objects.new('VisibleBodyCollider', vis_mesh)
    bpy.context.collection.objects.link(vis_obj)

    return rig, col_obj, vis_obj, evaluated, applied_compression


def _apply_penetrating_only_shrinkwrap(garment_obj, collider_obj, clearance_m: float, lip_group_name: str = 'lip_return'):
    """Push ONLY penetrating vertices outward via Blender's native SHRINKWRAP OUTSIDE_SURFACE modifier."""
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    deps = bpy.context.evaluated_depsgraph_get()
    col_eval = collider_obj.evaluated_get(deps)
    bvh = BVHTree.FromObject(col_eval, deps)
    col_inv = col_eval.matrix_world.inverted()
    col_norm_mat = col_eval.matrix_world.to_3x3()

    lip_vg = garment_obj.vertex_groups.get(lip_group_name)
    lip_verts = set()
    if lip_vg is not None:
        for v in garment_obj.data.vertices:
            if any(g.group == lip_vg.index and g.weight > 0.5 for g in v.groups):
                lip_verts.add(v.index)

    penetrating = []
    mw = garment_obj.matrix_world
    for v in garment_obj.data.vertices:
        if v.index in lip_verts:
            continue
        wco = mw @ v.co
        lco = col_inv @ wco
        loc, norm, _, dist = bvh.find_nearest(lco)
        if loc is None:
            continue
        wnorm = (col_norm_mat @ norm).normalized()
        wloc = col_eval.matrix_world @ loc
        signed = (wco - wloc).dot(wnorm)
        if signed < clearance_m:
            penetrating.append(v.index)

    if not penetrating:
        return 0
    vg = garment_obj.vertex_groups.get('_penetrating_only') or garment_obj.vertex_groups.new(name='_penetrating_only')
    vg.add(penetrating, 1.0, 'REPLACE')
    mod = garment_obj.modifiers.new('PenetratingClearance', 'SHRINKWRAP')
    mod.wrap_method = 'NEAREST_SURFACEPOINT'
    mod.wrap_mode = 'OUTSIDE_SURFACE'
    mod.target = collider_obj
    mod.offset = clearance_m
    mod.vertex_group = vg.name
    bpy.context.view_layer.objects.active = garment_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)
    garment_obj.vertex_groups.remove(vg)
    return len(penetrating)


def _add_split_normal_lip_returns(garment_obj, opening_groups: list[str], depth_m: float, tuck_m: float):
    """Build inward tucked lip returns from coincident duplicated rim loops so outer normals stay clean."""
    import bmesh
    from mathutils import Vector

    if not opening_groups or depth_m <= 0.0:
        return 0
    mesh = garment_obj.data
    target_indices = set()
    for name in opening_groups:
        vg = garment_obj.vertex_groups.get(name)
        if vg is None:
            continue
        for v in mesh.vertices:
            if any(g.group == vg.index and g.weight > 0.5 for g in v.groups):
                target_indices.add(v.index)
    if not target_indices:
        return 0

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    rim_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].index in target_indices and e.verts[1].index in target_indices]
    if not rim_edges:
        bm.free()
        return 0
    # Mark sharp split edges on opening rims before extruding inward so smooth outer normals never scallop.
    for e in rim_edges:
        e.smooth = False
    ret = bmesh.ops.extrude_edge_only(bm, edges=rim_edges)
    ext_verts = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
    ext_edges = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMEdge)]
    for v in ext_verts:
        n = v.normal if v.normal.length > 1e-6 else Vector((0.0, 0.0, 1.0))
        v.co -= n.normalized() * depth_m
    if tuck_m > 0.0 and ext_edges:
        ret2 = bmesh.ops.extrude_edge_only(bm, edges=ext_edges)
        tuck_verts = [g for g in ret2['geom'] if isinstance(g, bmesh.types.BMVert)]
        for v in tuck_verts:
            # Tuck inward along linked interior face direction.
            inward = Vector((0.0, 0.0, 0.0))
            for f in v.link_faces:
                inward += f.calc_center_median() - v.co
            if inward.length > 1e-6:
                v.co += inward.normalized() * tuck_m
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return len(rim_edges)


def _transfer_skin_weights(garment_obj, collider_obj, rig_obj, max_influences: int, sleeveless: bool, excluded_prefixes: list[str]):
    """Transfer skeletal skin weights via Blender's native DATA_TRANSFER modifier (up to UE5 8 influences)."""
    import bpy

    garment_obj.vertex_groups.clear()
    mod = garment_obj.modifiers.new('TransferSkinWeights', 'DATA_TRANSFER')
    mod.object = collider_obj
    mod.use_vert_data = True
    mod.data_types_verts = {'VGROUP_WEIGHTS'}
    mod.vert_mapping = 'POLYINTERP_NEAREST'
    bpy.context.view_layer.objects.active = garment_obj
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Remove arm-bone groups topologically for sleeveless garments (never world-coordinate cutoffs).
    prefixes = list(excluded_prefixes)
    if sleeveless:
        prefixes.extend(['upperarm', 'lowerarm', 'hand', 'clavicle_arm'])
    if prefixes:
        lower_prefixes = tuple(p.lower() for p in prefixes)
        to_remove = [vg for vg in garment_obj.vertex_groups if vg.name.lower().startswith(lower_prefixes)]
        for vg in to_remove:
            garment_obj.vertex_groups.remove(vg)

    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=max_influences)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    garment_obj.parent = rig_obj
    arm_mod = garment_obj.modifiers.new('Armature', 'ARMATURE')
    arm_mod.object = rig_obj


def _measure_visible_clearance(garment_obj, visible_collider_obj):
    """Measure signed clearance strictly against visible (unmasked) body faces."""
    import bpy
    from mathutils.bvhtree import BVHTree

    deps = bpy.context.evaluated_depsgraph_get()
    col_eval = visible_collider_obj.evaluated_get(deps)
    if not col_eval.data.polygons:
        return {'visiblePenetrations': 0, 'minClearanceMm': 0.0, 'p95StandoffMm': 0.0, 'maxStandoffMm': 0.0}
    bvh = BVHTree.FromObject(col_eval, deps)
    col_inv = col_eval.matrix_world.inverted()
    col_norm_mat = col_eval.matrix_world.to_3x3()
    mw = garment_obj.matrix_world

    signed_mm = []
    for v in garment_obj.data.vertices:
        wco = mw @ v.co
        loc, norm, _, _ = bvh.find_nearest(col_inv @ wco)
        if loc is None:
            continue
        wnorm = (col_norm_mat @ norm).normalized()
        wloc = col_eval.matrix_world @ loc
        signed_mm.append(float((wco - wloc).dot(wnorm)) * 1000.0)
    if not signed_mm:
        return {'visiblePenetrations': 0, 'minClearanceMm': 0.0, 'p95StandoffMm': 0.0, 'maxStandoffMm': 0.0}
    arr = np.asarray(signed_mm, dtype=np.float64)
    return {
        'visiblePenetrations': int(np.sum(arr < 0.0)),
        'minClearanceMm': round(float(np.min(arr)), 3),
        'p95StandoffMm': round(float(np.percentile(arr, 95)), 3),
        'maxStandoffMm': round(float(np.max(arr)), 3),
    }


def _export_ue5(garment_obj, rig_obj, out_dir: Path, garment_id: str, fmt: str) -> list[str]:
    """Export Unreal Engine 5 Interchange FBX and/or glTF/GLB."""
    import bpy

    bpy.ops.object.select_all(action='DESELECT')
    garment_obj.select_set(True)
    rig_obj.select_set(True)
    bpy.context.view_layer.objects.active = rig_obj
    exported = []
    if fmt in ('fbx', 'both'):
        fbx_path = out_dir / f'{garment_id}.fbx'
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            object_types={'ARMATURE', 'MESH'},
            use_mesh_modifiers=False,
            mesh_smooth_type='FACE',
            add_leaf_bones=False,
            use_armature_deform_only=True,
            bake_anim=False,
            path_mode='COPY',
            embed_textures=True,
        )
        exported.append(str(fbx_path))
    if fmt in ('glb', 'both'):
        glb_path = out_dir / f'{garment_id}.glb'
        bpy.ops.export_scene.gltf(
            filepath=str(glb_path),
            export_format='GLB',
            use_selection=True,
            export_yup=True,
            export_skins=True,
            export_def_bones=True,
            export_animations=False,
        )
        exported.append(str(glb_path))
    return exported


def cmd_validate_body(args) -> int:
    _, summary = resolve_and_validate_body(args.base_pkg, args.allow_unpinned_body, args.workspace)
    print(json.dumps({'status': 'ok', 'bodyFamily': summary}, indent=2))
    return 0


def cmd_validate_descriptor(args) -> int:
    desc_path = Path(args.descriptor).expanduser().resolve()
    doc = json.loads(desc_path.read_text())
    summary = validate_descriptor_dict(doc, base_dir=desc_path.parent)
    summary['descriptorPath'] = str(desc_path)
    summary['descriptorSha256'] = _sha256(desc_path)
    print(json.dumps({'status': 'ok', 'descriptor': summary}, indent=2))
    return 0


def cmd_fit(args) -> int:
    import bpy

    desc_path = Path(args.descriptor).expanduser().resolve()
    doc = json.loads(desc_path.read_text())
    desc_summary = validate_descriptor_dict(doc, base_dir=desc_path.parent)
    pkg, body_summary = resolve_and_validate_body(args.base_pkg, args.allow_unpinned_body, args.workspace)
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig_obj, col_obj, vis_obj, _, applied_comp = _build_body_collider_and_armature(
        pkg['compiled'],
        doc.get('bodyCompression', []),
        doc.get('hiddenRegions', []),
    )

    garment_path = Path(desc_summary['activeMeshPath'])
    if not garment_path.is_file():
        raise FileNotFoundError(f'Garment mesh not found: {garment_path}')
    garment_obj, _ = _import_mesh(garment_path)
    garment_obj.name = doc['garmentId']

    # Native Blender deformer fit (SURFACE_DEFORM / MESH_DEFORM) on the neutral collider.
    deform_method = desc_summary['deformMethod']
    if deform_method == 'surface_deform':
        sdef = garment_obj.modifiers.new('BodySurfaceDeform', 'SURFACE_DEFORM')
        sdef.target = col_obj
        bpy.context.view_layer.objects.active = garment_obj
        bpy.ops.object.surfacedeform_bind(modifier=sdef.name)
        bpy.ops.object.modifier_apply(modifier=sdef.name)
    elif deform_method == 'mesh_deform':
        mdef = garment_obj.modifiers.new('BodyMeshDeform', 'MESH_DEFORM')
        mdef.object = col_obj
        bpy.context.view_layer.objects.active = garment_obj
        bpy.ops.object.meshdeform_bind(modifier=mdef.name)
        bpy.ops.object.modifier_apply(modifier=mdef.name)

    clearance_mm = float(args.clearance_mm if args.clearance_mm is not None else doc.get('clearanceMm', 2.0))
    pushed = _apply_penetrating_only_shrinkwrap(garment_obj, col_obj, clearance_mm / 1000.0)

    lip_cfg = doc.get('lipReturn') or {}
    lip_edges = _add_split_normal_lip_returns(
        garment_obj,
        lip_cfg.get('openingGroups', []),
        float(lip_cfg.get('depthMm', 2.0)) / 1000.0,
        float(lip_cfg.get('tuckMm', 10.0)) / 1000.0,
    )

    _transfer_skin_weights(
        garment_obj,
        col_obj,
        rig_obj,
        int(args.max_influences),
        bool(doc.get('sleeveless', False)),
        list(doc.get('excludedBonePrefixes', [])),
    )

    clearance_stats = _measure_visible_clearance(garment_obj, vis_obj)
    tri_count = sum(max(len(p.vertices) - 2, 0) for p in garment_obj.data.polygons)
    exported_files = _export_ue5(garment_obj, rig_obj, out_dir, doc['garmentId'], args.format)

    # Save editable .blend alongside exports for inspection or Unreal Mutable authoring.
    blend_path = out_dir / f"{doc['garmentId']}-fit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    receipt = {
        'status': 'ok',
        'garmentId': doc['garmentId'],
        'descriptorSha256': _sha256(desc_path),
        'bodyFamily': body_summary,
        'appliedBodyCompression': applied_comp,
        'deformMethod': deform_method,
        'penetratingVerticesResolved': pushed,
        'lipReturnRimEdges': lip_edges,
        'maxInfluences': int(args.max_influences),
        'triangles': tri_count,
        'ue5Lod0Target': UE5_GARMENT_LOD0_TRIS_TARGET,
        'visibleClearance': clearance_stats,
        'exports': exported_files,
        'blend': str(blend_path),
    }
    (out_dir / f"{doc['garmentId']}-fit-receipt.json").write_text(json.dumps(receipt, indent=2) + '\n')
    print(json.dumps(receipt, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog='garment-fit.py', description='Generic data-driven Blender-modifier garment fitter.')
    sub = p.add_subparsers(dest='cmd', required=True)

    pb = sub.add_parser('validate-body', help='Resolve pinned active body family and verify startup invariants.')
    pb.add_argument('--base-pkg', default=None, help='Explicit family.json (defaults to foundation-sources.json pin).')
    pb.add_argument('--workspace', default=None, help='External art workspace root.')
    pb.add_argument('--allow-unpinned-body', action='store_true', help='Relax exact revision/hash pin for new-family work.')

    pd = sub.add_parser('validate-descriptor', help='Validate a declarative JSON garment descriptor.')
    pd.add_argument('--descriptor', required=True, help='Path to garment descriptor JSON.')

    pf = sub.add_parser('fit', help='Fit a garment via native Blender modifiers and export for Unreal Engine 5.')
    pf.add_argument('--descriptor', required=True, help='Declarative garment descriptor JSON.')
    pf.add_argument('--out-dir', required=True, help='Fresh external output directory (never inside Git).')
    pf.add_argument('--base-pkg', default=None, help='Explicit family.json (defaults to foundation-sources.json pin).')
    pf.add_argument('--workspace', default=None, help='External art workspace root.')
    pf.add_argument('--allow-unpinned-body', action='store_true', help='Relax exact revision/hash pin for new-family work.')
    pf.add_argument('--max-influences', type=int, default=UE5_DEFAULT_MAX_INFLUENCES, help='Max bone influences (default 8 for UE5).')
    pf.add_argument('--clearance-mm', type=float, default=None, help='Override minimum clearance (mm) on penetrating vertices.')
    pf.add_argument('--format', choices=['fbx', 'glb', 'both'], default='both', help='Export format for Unreal Interchange.')
    return p


def main(argv: list[str]) -> int:
    args_list = argv[argv.index('--') + 1 :] if '--' in argv else argv[1:]
    args = build_parser().parse_args(args_list)
    try:
        if args.cmd == 'validate-body':
            return cmd_validate_body(args)
        if args.cmd == 'validate-descriptor':
            return cmd_validate_descriptor(args)
        if args.cmd == 'fit':
            return cmd_fit(args)
    except (people.PeopleError, ValueError, FileNotFoundError) as err:
        payload = err.record() if isinstance(err, people.PeopleError) else {'kind': 'error', 'detail': str(err)}
        print(json.dumps({'status': 'failed', 'error': payload}, indent=2), file=sys.stderr)
        return 2
    raise ValueError(f'Unknown command: {args.cmd}')


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
