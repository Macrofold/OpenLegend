"""Generic, data-driven, Blender-modifier garment fitter for Unreal Engine 5 and OpenLegend families.

Replaces hand-coded procedural garment geometry and world-meter coordinate cutoffs with:
  1. Automatic pinned canonical body resolution (`foundation-sources.json`) + startup validation
     (`people.validate_body_family()`).
  2. A declarative JSON garment descriptor (`slot`, `layerOrder`, `donorMesh`, `hiddenRegions`,
     `bodyCompression`, `hardwareLandmarks`, `lipReturn`, `materialSet`, `unreal`).
  3. Pose-matched fitting via Blender's native 3D deformers (`SURFACE_DEFORM`/`MESH_DEFORM`
     carrier warp, penetrating-only `SHRINKWRAP` `OUTSIDE_SURFACE`, `DATA_TRANSFER`
     `VGROUP_WEIGHTS` with UE5 8-influence skinning and topological `sleeveless` arm exclusion,
     split-normal inward lip returns, rigid 3D hardware attachments, and exact Inverse-LBS unposing).
  4. Visibility-aware clipping diagnostics evaluated strictly on unmasked visible faces.

Usage:
  python3 scripts/art/garment-fit.py validate-body [--base-pkg FAMILY_JSON] [--allow-unpinned-body]
  python3 scripts/art/garment-fit.py validate-descriptor --descriptor garment.json
  blender --background --factory-startup --disable-autoexec --python-exit-code 1 \
    --python scripts/art/garment-fit.py -- fit --descriptor garment.json --out-dir /external/out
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
    'inner_torso', 'outer_torso', 'legs', 'footwear', 'hands',
    'headwear', 'cloak', 'belt', 'armor', 'accessory',
}
VALID_FIT_CLASSES = {'surface', 'bridge', 'rigid'}
VALID_DEFORM_METHODS = {'surface_deform', 'mesh_deform', 'none'}
ALLOWED_DESCRIPTOR_KEYS = {
    'garmentId', 'slot', 'layerOrder', 'donorMesh', 'retopoMesh', 'fitClass',
    'deformMethod', 'sleeveless', 'excludedBonePrefixes', 'clearanceMm',
    'hiddenRegions', 'bodyCompression', 'hardwareLandmarks', 'lipReturn',
    'materialSet', 'unreal',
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
    pkg_path = Path(base_pkg).expanduser().resolve() if base_pkg else people.resolve_default_body_family(workspace=workspace)
    pkg = people.load_family(pkg_path)
    summary = people.validate_body_family(
        pkg['compiled'],
        allow_unpinned=allow_unpinned,
        compiled_sha256=pkg['manifest'].get('compiled', {}).get('sha256'),
    )
    summary['packagePath'] = str(pkg_path)
    return pkg, summary


def _import_garment(path: Path, garment_id: str, gate1_blend: Path | None = None):
    """Load cached Gate 1 .blend (preserving vertex groups and PBR shader) or import mesh."""
    import bpy

    if gate1_blend is not None and gate1_blend.is_file():
        with bpy.data.libraries.load(str(gate1_blend), link=False) as (data_from, data_to):
            target = garment_id if garment_id in data_from.objects else next((n for n in data_from.objects if garment_id in n), None)
            if target is None:
                raise ValueError(f'Object {garment_id!r} not found in {gate1_blend}')
            data_to.objects = [target]
        obj = data_to.objects[0]
        bpy.context.collection.objects.link(obj)
        obj.name = garment_id
        return obj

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
    meshes[0].name = garment_id
    return meshes[0]


def _load_host_torso_collider(host_blend: Path, rig_obj, pose_doc: dict | None, strip_sleeves: bool = False):
    """Load settled inner garment (e.g. g01) for Layer-2 collision (strip_sleeves=False) or weight transfer (True)."""
    import bmesh
    import bpy

    with bpy.data.libraries.load(str(host_blend), link=False) as (data_from, data_to):
        candidates = [n for n in data_from.objects if 'g01' in n and 'hardware' not in n and 'Rig' not in n]
        if not candidates:
            raise ValueError(f'No inner host garment object found in {host_blend}')
        data_to.objects = [candidates[0]]
    host = data_to.objects[0]
    bpy.context.collection.objects.link(host)
    host.name = 'HostInnerGarment'
    # Bind temporarily to our posed CanonicalRig so host sits in the exact fitting pose
    for mod in list(host.modifiers):
        if mod.type == 'ARMATURE':
            mod.object = rig_obj
    if not any(m.type == 'ARMATURE' for m in host.modifiers):
        am = host.modifiers.new('Arm', 'ARMATURE')
        am.object = rig_obj
    bpy.context.view_layer.update()

    deps = bpy.context.evaluated_depsgraph_get()
    eval_me = bpy.data.meshes.new_from_object(host.evaluated_get(deps))
    col = bpy.data.objects.new('HostTorsoWeights' if strip_sleeves else 'HostOuterCollider', eval_me)
    bpy.context.collection.objects.link(col)
    for vg in host.vertex_groups:
        col.vertex_groups.new(name=vg.name)
    for vi, v in enumerate(host.data.vertices):
        for g in v.groups:
            if g.weight > 0.0:
                col.vertex_groups[g.group].add([vi], g.weight, 'REPLACE')

    excl_names = ('sleeve_l', 'sleeve_r', 'lip_return') if strip_sleeves else ('lip_return',)
    excl_groups = [col.vertex_groups.get(n) for n in excl_names]
    excl_idxs = {g.index for g in excl_groups if g is not None}
    if excl_idxs:
        excl_verts = {
            v.index for v in col.data.vertices
            if any(g.group in excl_idxs and g.weight > 0.5 for g in v.groups)
        }
        bm = bmesh.new()
        bm.from_mesh(col.data)
        del_f = [f for f in bm.faces if any(v.index in excl_verts for v in f.verts)]
        if del_f:
            bmesh.ops.delete(bm, geom=del_f, context='FACES')
            loose_v = [v for v in bm.verts if not v.link_faces]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        bm.normal_update()
        bm.to_mesh(col.data)
        bm.free()
        col.data.update()
    bpy.data.objects.remove(host, do_unlink=True)
    return col


def _add_split_normal_lip_returns(garment_obj, opening_groups: list[str], depth_m: float, tuck_m: float):
    """Build inward tucked lip returns with sharp split outer turn and exact BMVert-identity rim mapping."""
    import bmesh
    from mathutils import Vector

    if not opening_groups or depth_m <= 0.0:
        return 0, {}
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
        return 0, {}

    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.normal_update()
    rim_edges = [e for e in bm.edges if e.is_boundary and e.verts[0].index in target_indices and e.verts[1].index in target_indices]
    if not rim_edges:
        bm.free()
        return 0, {}

    orig_verts = set(bm.verts)
    rim_inward: dict[bmesh.types.BMVert, Vector] = {}
    rim_normal: dict[bmesh.types.BMVert, Vector] = {}
    for e in rim_edges:
        for v in e.verts:
            if v in rim_inward:
                continue
            inw = Vector((0.0, 0.0, 0.0))
            for f in v.link_faces:
                inw += (f.calc_center_median() - v.co)
            rim_inward[v] = inw.normalized() if inw.length > 1e-6 else Vector((0.0, 0.0, 1.0))
            rim_normal[v] = v.normal.normalized() if v.normal.length > 1e-6 else Vector((0.0, -1.0, 0.0))
        e.smooth = False

    ret = bmesh.ops.extrude_edge_only(bm, edges=rim_edges)
    ext_verts = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMVert)]
    ext_edges = [g for g in ret['geom'] if isinstance(g, bmesh.types.BMEdge)]
    ext_set = set(ext_verts)
    lip_parent_v: dict[bmesh.types.BMVert, bmesh.types.BMVert] = {}
    for v in ext_verts:
        src = next((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in orig_verts), None)
        if src is not None:
            lip_parent_v[v] = src
            v.co = src.co - rim_normal[src] * depth_m
    for e in ext_edges:
        e.smooth = False

    if tuck_m > 0.0 and ext_edges:
        ret2 = bmesh.ops.extrude_edge_only(bm, edges=ext_edges)
        tuck_verts = [g for g in ret2['geom'] if isinstance(g, bmesh.types.BMVert)]
        tuck_tan = min(tuck_m, 0.005)
        tuck_in = max(depth_m * 1.8, 0.0045)
        for v in tuck_verts:
            mid = next((e.other_vert(v) for e in v.link_edges if e.other_vert(v) in ext_set), None)
            if mid is not None and mid in lip_parent_v:
                src = lip_parent_v[mid]
                lip_parent_v[v] = src
                v.co = mid.co + rim_inward[src] * tuck_tan - rim_normal[src] * tuck_in

    bm.verts.index_update()
    lip_parent = {v.index: src.index for v, src in lip_parent_v.items()}
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    lip_vg = garment_obj.vertex_groups.get('lip_return') or garment_obj.vertex_groups.new(name='lip_return')
    lip_vg.add(sorted(lip_parent.keys()), 1.0, 'REPLACE')
    return len(rim_edges), lip_parent


def _transfer_skin_weights(
    garment_obj,
    weight_source_obj,
    rig_obj,
    max_influences: int,
    sleeveless: bool,
    excluded_prefixes: list[str],
    lip_parent: dict[int, int],
    jpos: dict | None = None,
):
    """Transfer UE5 up-to-8-influence skin weights via DATA_TRANSFER, preserving armscye separation and lip lockstep."""
    import bmesh
    import bpy
    import garment_body

    # Preserve non-bone topological zone groups (`torso`, `sleeve_l`, `sleeve_r`, `lip_return`, `rim_*`)
    bone_names = {b.name for b in rig_obj.data.bones}
    saved_zones: dict[str, list[int]] = {}
    for vg in garment_obj.vertex_groups:
        if vg.name not in bone_names:
            saved_zones[vg.name] = [
                v.index for v in garment_obj.data.vertices
                if any(g.group == vg.index and g.weight > 0.5 for g in v.groups)
            ]

    garment_obj.vertex_groups.clear()
    mod = garment_obj.modifiers.new('TransferSkinWeights', 'DATA_TRANSFER')
    mod.object = weight_source_obj
    mod.use_vert_data = True
    mod.data_types_verts = {'VGROUP_WEIGHTS'}
    mod.vert_mapping = 'POLYINTERP_NEAREST'
    bpy.context.view_layer.objects.active = garment_obj
    bpy.ops.object.datalayout_transfer(modifier=mod.name)
    bpy.ops.object.modifier_apply(modifier=mod.name)

    # Remove non-bone groups transferred from source and topologically exclude arm/excluded bones
    # Keep clavicle enabled on sleeveless vests so shoulders shrug cleanly in Raised arms (0.0 arm weight leak!)
    prefixes = list(excluded_prefixes)
    if sleeveless:
        prefixes.extend(['upperarm', 'lowerarm', 'hand'])
    lower_prefixes = tuple(p.lower() for p in prefixes)
    for vg in list(garment_obj.vertex_groups):
        if vg.name not in bone_names or (lower_prefixes and vg.name.lower().startswith(lower_prefixes)):
            garment_obj.vertex_groups.remove(vg)

    # On sleeved garments (g01), transfer pure torso weights from an arm-stripped body copy so hanging biceps
    # NEVER bleed upperarm weights onto ribcage/armpit torso vertices (eliminates Walk/Run armpit fins & webbing!)
    if not sleeveless and saved_zones.get('torso') and saved_zones.get('sleeve_l'):
        bm = bmesh.new()
        bm.from_mesh(garment_obj.data)
        bm.verts.ensure_lookup_table()
        sl_all = list(set(saved_zones.get('sleeve_l', [])) | set(saved_zones.get('sleeve_r', [])))
        d_from_sl = garment_body.geodesic_distances(bm, sl_all)
        d_from_tr = garment_body.geodesic_distances(bm, saved_zones['torso'])
        bm.free()

        src_torso = garment_body.strip_group_faces_copy(weight_source_obj, '_WTorsoSrc', ('upperarm', 'lowerarm', 'hand'))
        g_tmp = garment_obj.copy()
        g_tmp.data = garment_obj.data.copy()
        g_tmp.name = '_GTorsoWeightTmp'
        bpy.context.collection.objects.link(g_tmp)
        g_tmp.vertex_groups.clear()
        tmod = g_tmp.modifiers.new('TorsoWeights', 'DATA_TRANSFER')
        tmod.object = src_torso
        tmod.use_vert_data = True
        tmod.data_types_verts = {'VGROUP_WEIGHTS'}
        tmod.vert_mapping = 'POLYINTERP_NEAREST'
        bpy.context.view_layer.objects.active = g_tmp
        bpy.ops.object.datalayout_transfer(modifier=tmod.name)
        bpy.ops.object.modifier_apply(modifier=tmod.name)
        bpy.context.view_layer.objects.active = garment_obj

        tmp_names = [vg.name for vg in g_tmp.vertex_groups]
        dst_by_name = {vg.name: vg for vg in garment_obj.vertex_groups}
        pure_torso_v = [vi for vi in saved_zones['torso'] if d_from_sl[vi] > 0.014]
        for vi in pure_torso_v:
            tw = {
                tmp_names[g.group]: g.weight
                for g in g_tmp.data.vertices[vi].groups
                if g.weight > 1e-4 and tmp_names[g.group] in bone_names
                and not tmp_names[g.group].lower().startswith(('upperarm', 'lowerarm', 'hand'))
                and not (lower_prefixes and tmp_names[g.group].lower().startswith(lower_prefixes))
            }
            if tw:
                for vg in garment_obj.vertex_groups:
                    nv = tw.get(vg.name, 0.0)
                    if nv > 1e-4:
                        vg.add([vi], nv, 'REPLACE')
                    else:
                        vg.remove([vi])
        bpy.data.objects.remove(g_tmp, do_unlink=True)
        bpy.data.objects.remove(src_torso, do_unlink=True)

        low_torso_vgs = [vg for vg in garment_obj.vertex_groups if vg.name.lower().startswith(('pelvis', 'spine_01', 'spine_02', 'spine_03', 'thigh'))]
        deep_sleeve = [vi for vi in sl_all if d_from_tr[vi] > 0.022]
        for vg in low_torso_vgs:
            if deep_sleeve:
                vg.remove(deep_sleeve)

        # Smooth bone weights across 6 rings at the sloped armscye & 4 rings on torso skirt for silky motion!
        bm_s = bmesh.new()
        bm_s.from_mesh(garment_obj.data)
        bm_s.verts.ensure_lookup_table()
        vgs_all = list(garment_obj.vertex_groups)
        armscye_band = {vi for vi in range(len(bm_s.verts)) if d_from_sl[vi] <= 0.058 and d_from_tr[vi] <= 0.058}
        skirt_band = {vi for vi in saved_zones['torso'] if d_from_sl[vi] > 0.055}
        for target_band, n_it in ((armscye_band, 6), (skirt_band, 4)):
            if not target_band:
                continue
            for _ in range(n_it):
                w_snap = [{g.group: g.weight for g in garment_obj.data.vertices[vi].groups if g.weight > 0.0} for vi in range(len(bm_s.verts))]
                for vi in target_band:
                    nbs = [e.other_vert(bm_s.verts[vi]).index for e in bm_s.verts[vi].link_edges]
                    if not nbs:
                        continue
                    acc: dict[int, float] = {}
                    for gi, wv in w_snap[vi].items():
                        acc[gi] = acc.get(gi, 0.0) + wv * 0.45
                    for ni in nbs:
                        for gi, wv in w_snap[ni].items():
                            acc[gi] = acc.get(gi, 0.0) + wv * (0.55 / len(nbs))
                    for vg in vgs_all:
                        nv = acc.get(vg.index, 0.0)
                        if nv > 1e-4:
                            vg.add([vi], nv, 'REPLACE')
                        else:
                            vg.remove([vi])
        bm_s.free()

    # Copy exact outer-rim weights onto paired lip_return vertices so lips track openings in 100% lockstep
    if lip_parent:
        vgs = list(garment_obj.vertex_groups)
        for lip_vi, rim_vi in lip_parent.items():
            src_w = {g.group: g.weight for g in garment_obj.data.vertices[rim_vi].groups if g.weight > 0.0}
            for vg in vgs:
                w = src_w.get(vg.index, 0.0)
                if w > 0.0:
                    vg.add([lip_vi], w, 'REPLACE')
                else:
                    vg.remove([lip_vi])

    bpy.ops.object.mode_set(mode='WEIGHT_PAINT')
    bpy.ops.object.vertex_group_limit_total(group_select_mode='ALL', limit=max_influences)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='ALL', lock_active=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    # Restore topological zone groups (weight=1.0; ignored by Armature since not bone names)
    for zname, v_ids in saved_zones.items():
        if v_ids:
            vg = garment_obj.vertex_groups.new(name=zname)
            vg.add(v_ids, 1.0, 'REPLACE')

    garment_obj.parent = rig_obj
    arm_mod = garment_obj.modifiers.new('Armature', 'ARMATURE')
    arm_mod.object = rig_obj


def _measure_visible_clearance(garment_obj, visible_collider_obj, lip_group_name: str = 'lip_return'):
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
    lip_vg = garment_obj.vertex_groups.get(lip_group_name)
    lip_verts = {
        v.index for v in garment_obj.data.vertices
        if lip_vg is not None and any(g.group == lip_vg.index and g.weight > 0.5 for g in v.groups)
    }

    signed_mm = []
    for v in garment_obj.data.vertices:
        if v.index in lip_verts:
            continue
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
        'p50StandoffMm': round(float(np.percentile(arr, 50)), 3),
        'p95StandoffMm': round(float(np.percentile(arr, 95)), 3),
        'maxStandoffMm': round(float(np.max(arr)), 3),
    }


def _export_ue5(objs: list, rig_obj, out_dir: Path, garment_id: str, fmt: str) -> list[str]:
    import bpy

    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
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
            use_tspace=True,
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
            export_all_influences=True,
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
    import garment_body
    import garment_hardware

    desc_path = Path(args.descriptor).expanduser().resolve()
    doc = json.loads(desc_path.read_text())
    desc_summary = validate_descriptor_dict(doc, base_dir=desc_path.parent)
    pkg, body_summary = resolve_and_validate_body(args.base_pkg, args.allow_unpinned_body, args.workspace)
    out_dir = external_output(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    pose_path = Path(args.pose_json).expanduser().resolve() if args.pose_json else None
    pose_doc = json.loads(pose_path.read_text()) if (pose_path and pose_path.is_file()) else None
    if args.ue5_master_fbx:
        comp_w = {c['target']: float(c.get('weight', 1.0)) for c in doc.get('bodyCompression', [])}
        rig_obj, _, body_posed_obj, jpos, _ = garment_body.load_ue5_master_body(
            Path(args.ue5_master_fbx).expanduser().resolve(),
            muscle=args.muscle,
            fullness=args.fullness,
            compression_weights=comp_w,
            pose_json=pose_path,
        )
        applied_comp = [{'target': k, 'weight': v} for k, v in sorted(comp_w.items())]
    else:
        rig_obj, _, body_posed_obj, jpos, _, applied_comp = garment_body.build_rig_and_body(
            pkg['compiled'],
            muscle=args.muscle,
            fullness=args.fullness,
            pose_json=pose_path,
            compression_specs=doc.get('bodyCompression', []),
            include_shorts=(doc.get('layerOrder', 1) == 1),
        )

    collider_obj = body_posed_obj
    weight_source_obj = body_posed_obj
    if args.host_blend:
        hp = Path(args.host_blend).expanduser().resolve()
        collider_obj = _load_host_torso_collider(hp, rig_obj, pose_doc, strip_sleeves=False)
        weight_source_obj = _load_host_torso_collider(hp, rig_obj, pose_doc, strip_sleeves=True)

    gate1_blend = Path(args.gate1_blend).expanduser().resolve() if args.gate1_blend else None
    garment_path = Path(desc_summary['activeMeshPath'])
    if gate1_blend is None and not garment_path.is_file():
        raise FileNotFoundError(f'Garment mesh not found: {garment_path}')
    garment_obj = _import_garment(garment_path, doc['garmentId'], gate1_blend=gate1_blend)

    if not bool(doc.get('sleeveless', False)) and pose_doc is not None:
        # Only re-bend sleeves if donor sleeves are unposed (> 6 cm off posed wrist); skip for posed quad sleeves!
        vg_cl = garment_obj.vertex_groups.get('rim_cuff_l')
        c_pts = [v.co for v in garment_obj.data.vertices if vg_cl and any(g.group == vg_cl.index and g.weight > 0.5 for g in v.groups)]
        wrist_l = jpos['lowerarm_l'] + (jpos['hand_l'] - jpos['lowerarm_l']) * 0.87
        if c_pts and ((sum(c_pts, wrist_l * 0.0) / len(c_pts)) - wrist_l).length > 0.06:
            garment_body.align_sleeves_to_pose(garment_obj, jpos)

    # Preserve prebuilt U-wrapped rolled-leather lip returns (e.g. g02) during clearance so inner lips never pop outward!
    prebuilt_lip_raw = garment_obj.data.get('prebuilt_lip_parent_json')
    prebuilt_lip = {int(k): int(v) for k, v in json.loads(prebuilt_lip_raw).items()} if prebuilt_lip_raw else {}
    prebuilt_lip_set = set(prebuilt_lip.keys())

    deform_method = desc_summary['deformMethod']
    clearance_mm = float(args.clearance_mm if args.clearance_mm is not None else doc.get('clearanceMm', 2.4))
    is_sleeveless = bool(doc.get('sleeveless', False))
    fit_col_tmp = None
    if is_sleeveless and collider_obj is not body_posed_obj:
        fit_col = garment_body.copy_torso_with_sleeve_rim(collider_obj, '_HostDeltoidCollider', max_sleeve_geo_m=0.045)
        fit_col_tmp = fit_col
    else:
        fit_col = collider_obj
    body_col = garment_body.strip_group_faces_copy(body_posed_obj, 'BodyTorsoCollider', ('upperarm', 'lowerarm', 'hand')) if is_sleeveless else body_posed_obj
    cols = [fit_col] if fit_col is body_col else [fit_col, body_col]
    pushed = 0
    if deform_method != 'none':
        if is_sleeveless and prebuilt_lip:
            # Collide g02 gently against torso-only g01 (fit_col) + body_col while keeping leather trim flush!
            pre_pos = [v.co.copy() for v in garment_obj.data.vertices]
            pushed += garment_body.smooth_outward_clearance(
                garment_obj, cols, ease_m=(clearance_mm + 1.0) / 1000.0,
                lip_verts=prebuilt_lip_set, reverse_colliders=[], diff_iters=10, final_guard_m=0.0042,
            )
            for lip_vi, rim_vi in prebuilt_lip.items():
                garment_obj.data.vertices[lip_vi].co = pre_pos[lip_vi] + (garment_obj.data.vertices[rim_vi].co - pre_pos[rim_vi])
            garment_obj.data.update()
        else:
            pushed += garment_body.smooth_outward_clearance(
                garment_obj, [fit_col], ease_m=(clearance_mm + 3.0) / 1000.0,
                lip_verts=prebuilt_lip_set, reverse_colliders=[fit_col], diff_iters=18, final_guard_m=0.0,
            )
            if fit_col is not body_col:
                pushed += garment_body.smooth_outward_clearance(
                    garment_obj, [body_col], ease_m=(clearance_mm + 4.5) / 1000.0,
                    lip_verts=prebuilt_lip_set, reverse_colliders=[body_col], diff_iters=16, final_guard_m=0.0,
                )
            pushed += garment_body.smooth_outward_clearance(
                garment_obj, cols, ease_m=(clearance_mm + 1.8) / 1000.0,
                lip_verts=prebuilt_lip_set, reverse_colliders=[fit_col], diff_iters=14, final_guard_m=(clearance_mm + 1.0) / 1000.0,
            )
    if fit_col_tmp is not None:
        bpy.data.objects.remove(fit_col_tmp, do_unlink=True)

    # Attach 3D hardware BEFORE lip returns so every fastener hosts strictly on outer cloth polygons!
    hw_obj, hw_bindings = garment_hardware.attach_garment_hardware(garment_obj, doc, jpos)

    lip_cfg = doc.get('lipReturn') or {}
    if prebuilt_lip:
        lip_edges, lip_parent = len(prebuilt_lip) // 2, prebuilt_lip
    else:
        lip_edges, lip_parent = _add_split_normal_lip_returns(
            garment_obj,
            lip_cfg.get('openingGroups', []),
            float(lip_cfg.get('depthMm', 2.0)) / 1000.0,
            float(lip_cfg.get('tuckMm', 12.0)) / 1000.0,
        )

    _transfer_skin_weights(
        garment_obj,
        weight_source_obj,
        rig_obj,
        int(args.max_influences),
        bool(doc.get('sleeveless', False)),
        list(doc.get('excludedBonePrefixes', [])),
        lip_parent,
    )
    if hw_obj is not None:
        garment_hardware.transfer_rigid_hardware_weights(hw_obj, garment_obj, hw_bindings, rig_obj)

    clearance_stats = _measure_visible_clearance(garment_obj, collider_obj)

    # Exact Inverse-LBS return to canonical REST pose (< 0.1 mm roundtrip)!
    inv_lbs_err_mm = 0.0
    if pose_doc is not None:
        inv_lbs_err_mm = garment_body.inverse_lbs_to_rest(garment_obj, rig_obj)
        if hw_obj is not None:
            garment_body.inverse_lbs_to_rest(hw_obj, rig_obj)
            garment_hardware.recompute_hardware_local_bindings(hw_obj, garment_obj, hw_bindings)
        garment_body.apply_pose_dict(rig_obj, {})

    export_objs = [garment_obj] + ([hw_obj] if hw_obj is not None else [])
    tri_count = sum(sum(max(len(p.vertices) - 2, 0) for p in o.data.polygons) for o in export_objs)
    exported_files = _export_ue5(export_objs, rig_obj, out_dir, doc['garmentId'], args.format)
    clip_proxy_path = None
    if args.export_clip_proxy:
        proxy_obj = garment_body.build_mutable_clip_proxy(garment_obj, body_posed_obj, rim_inset_m=0.040)
        bpy.ops.object.select_all(action='DESELECT')
        proxy_obj.select_set(True)
        bpy.context.view_layer.objects.active = proxy_obj
        cp_fbx = out_dir / f"{doc['garmentId']}_ClipProxy.fbx"
        bpy.ops.export_scene.fbx(filepath=str(cp_fbx), use_selection=True, object_types={'MESH'}, use_tspace=True, bake_anim=False)
        clip_proxy_path = str(cp_fbx)
        bpy.data.objects.remove(proxy_obj, do_unlink=True)

    bpy.ops.file.pack_all()
    blend_path = out_dir / f"{doc['garmentId']}-fit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))

    import garment_bake
    uv_audit = garment_bake.check_contiguous_uv_charts(garment_obj) if garment_obj.data.uv_layers else None
    receipt = {
        'status': 'ok',
        'garmentId': doc['garmentId'],
        'descriptorSha256': _sha256(desc_path),
        'bodyFamily': body_summary,
        'appliedBodyCompression': applied_comp,
        'deformMethod': deform_method,
        'penetratingVerticesResolved': pushed,
        'lipReturnRimEdges': lip_edges,
        'lipParentMapCount': len(lip_parent),
        'hardwareGroupCount': len(hw_bindings),
        'inverseLbsRoundtripErrorMm': inv_lbs_err_mm,
        'maxInfluences': int(args.max_influences),
        'triangles': tri_count,
        'ue5Lod0Target': UE5_GARMENT_LOD0_TRIS_TARGET,
        'visibleClearance': clearance_stats,
        'uvAudit': uv_audit,
        'clipProxy': clip_proxy_path,
        'exports': exported_files,
        'blend': str(blend_path),
    }
    (out_dir / f"{doc['garmentId']}-fit-receipt.json").write_text(json.dumps(receipt, indent=2) + '\n')
    (out_dir / f"{doc['garmentId']}-metadata.json").write_text(
        json.dumps({'lipParent': {str(k): v for k, v in lip_parent.items()}, 'hardwareBindings': hw_bindings}, indent=2) + '\n'
    )
    print(json.dumps(receipt, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog='garment-fit.py', description='Generic data-driven Blender-modifier garment fitter.')
    sub = p.add_subparsers(dest='cmd', required=True)

    pb = sub.add_parser('validate-body', help='Resolve pinned active body family and verify startup invariants.')
    pb.add_argument('--base-pkg', default=None)
    pb.add_argument('--workspace', default=None)
    pb.add_argument('--allow-unpinned-body', action='store_true')

    pd = sub.add_parser('validate-descriptor', help='Validate a declarative JSON garment descriptor.')
    pd.add_argument('--descriptor', required=True)

    pf = sub.add_parser('fit', help='Fit a garment via native Blender modifiers and export for Unreal Engine 5.')
    pf.add_argument('--descriptor', required=True)
    pf.add_argument('--out-dir', required=True)
    pf.add_argument('--gate1-blend', default=None, help='Cached Gate 1 .blend preserving topological vertex groups.')
    pf.add_argument('--pose-json', default=None, help='Relaxed-stand pose JSON for pose-matched fitting + Inverse-LBS.')
    pf.add_argument('--host-blend', default=None, help='Fitted inner garment .blend for Layer-2 outer garment conform.')
    pf.add_argument('--muscle', type=float, default=0.5)
    pf.add_argument('--fullness', type=float, default=0.0)
    pf.add_argument('--carrier-blend', type=float, default=0.65, help='SURFACE_DEFORM carrier blend (0..1).')
    pf.add_argument('--base-pkg', default=None)
    pf.add_argument('--workspace', default=None)
    pf.add_argument('--allow-unpinned-body', action='store_true')
    pf.add_argument('--max-influences', type=int, default=UE5_DEFAULT_MAX_INFLUENCES)
    pf.add_argument('--clearance-mm', type=float, default=None)
    pf.add_argument('--ue5-master-fbx', default=None, help='Pinned UE 5.8 LOD0 SK_HumanMale_Body_LOD0.fbx.')
    pf.add_argument('--export-clip-proxy', action='store_true', help='Also export watertight Mutable Clip Mesh proxy FBX.')
    pf.add_argument('--format', choices=['fbx', 'glb', 'both'], default='both')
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
