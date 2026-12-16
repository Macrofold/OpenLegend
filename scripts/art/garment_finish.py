# guardrail:quarantined-legacy-module
"""Study-only Meshy donor cleanup/inflation experiment (`2026-11-25-garment-authoring-proof`).

IMPORTANT — NOT THE PRODUCTION WEARABLE WORKFLOW:
  Preserved solely to document and reproduce the `2026-11-25` ghost-mannequin donor study
  (`art-direction/studies/2026-11-25-garment-authoring-proof/README.md`), whose radially
  inflated `10-16 mm` Meshy shells were rejected on visual review. For all OpenLegend
  wearables, follow `docs/production-workflows/art-flows/wardrobe.md`: model/drape thin
  (`1.5-2.5 mm`) quad cloth with `2-4 cm` opening lip returns on the canonical neutral body
  against Set A on-body references, bake high-res donors in isolation, and bind via
  `scripts/art/people.py` (`bind_surface`, `surface_skin_weights`, `hiddenRegions`).

Runs inside Blender 5.2+ (invoked by `scripts/art/garment-tool.py finish`).
Preserves visual fidelity to the high-resolution Meshy/sculpt donor while solving:
  1. Normalized provider scale -> calibrated real-world garment dimensions aligned to target body landmarks
  2. Two hollowing archetypes chosen from raw cavity inspection:
     - `preserve-cavity` (naturally hollow double-walled donors): tight UV-seam weld, optional pre-decimate
       outward wall thickening, un-delimited UV-preserving Collapse Decimate (default), non-manifold sliver
       cleanup, pinhole sealing, and connected-component donor-BVH normal verification.
     - `outer-shell` (narrow-tube donors with blind diaphragms): conical outward-normal visibility stripping,
       strict manifold cleanup preserving exact canonical openings, optional single-sided sim-shell export,
       and zero-spike inward EXTRUDE Solidify with darkened matte lining.
  3. Optional `--retopo quad` path: Sculpt Voxel Remesh -> QuadriFlow -> Shrinkwrap -> Cycles OptiX 2K PBR bake
  4. Compact GLB texture packing & hardware-aware ORM calibration (matte cloth roughness floor, metallic
     hardware preservation, optional albedo highlight suppression)
  5. Body-agnostic rigid 2-bone arm-skeleton alignment and continuous bilinear lockstep multi-layer conforming
     (all armatures reset to bind rest pose on import so animated body GLBs never skew fitting)
  6. Multi-format output: finished `.glb`, optional UE5 `.fbx`, editable `.blend`, and optional sim-shell `.glb`
"""
from __future__ import annotations

raise RuntimeError("QUARANTINED LEGACY MODULE (garment_finish.py): procedural ribbon seams/cords/eyelets + solid-color RGB repaints; use ue5_donor_transfer.py + ue5_donor_fit.py.")


import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from asset_workspace import external_output  # noqa: E402


# ---------------------------------------------------------------------------
# Sampling & mesh hygiene helpers
# ---------------------------------------------------------------------------

def _fibonacci_cone_dirs(n: int = 16, cone_half_angle_deg: float = 52.0) -> np.ndarray:
    """Return n unit vectors distributed evenly over a cone around +Z.

    Using a ~52-degree cone around +face_normal (instead of a full 90-degree hemisphere)
    decisively separates outward-facing cloth walls from inward-facing torso cavities near
    the bottom hem, whose normals point across the torso interior into the opposite wall.
    """
    z_min = math.cos(math.radians(max(5.0, min(88.0, cone_half_angle_deg))))
    idx = np.arange(n, dtype=np.float64) + 0.5
    z = z_min + (1.0 - z_min) * (idx / n)
    r = np.sqrt(np.maximum(0.0, 1.0 - z * z))
    golden = math.pi * (3.0 - math.sqrt(5.0))
    phi = golden * idx
    return np.stack([r * np.cos(phi), r * np.sin(phi), z], axis=1)


def _tangent_basis(n: Vector) -> tuple[Vector, Vector]:
    up = Vector((0.0, 0.0, 1.0)) if abs(n.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    t = up.cross(n).normalized()
    b = n.cross(t).normalized()
    return t, b


def _keep_largest_component(bm: bmesh.types.BMesh) -> int:
    """Delete all disconnected face islands except the largest one; return deleted face count."""
    bm.faces.ensure_lookup_table()
    visited = set()
    islands: list[list[bmesh.types.BMFace]] = []
    for f in bm.faces:
        if f.index in visited:
            continue
        stack = [f]
        comp = []
        while stack:
            cf = stack.pop()
            if cf.index in visited:
                continue
            visited.add(cf.index)
            comp.append(cf)
            for e in cf.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        stack.append(nf)
        islands.append(comp)
    if len(islands) <= 1:
        return 0
    islands.sort(key=len, reverse=True)
    to_del = [f for comp in islands[1:] for f in comp]
    if to_del:
        bmesh.ops.delete(bm, geom=to_del, context="FACES")
    return len(to_del)


def _subdivide_long_edges(obj: bpy.types.Object, max_edge_m: float = 0.022, passes: int = 2) -> int:
    """Split oversized decimated triangles (> max_edge_m) before Solidify so inward lining never pokes through."""
    total_splits = 0
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    for _ in range(passes):
        bm.edges.ensure_lookup_table()
        long_edges = [e for e in bm.edges if e.calc_length() > max_edge_m]
        if not long_edges:
            break
        bmesh.ops.subdivide_edges(bm, edges=long_edges, cuts=1, use_grid_fill=False)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        total_splits += len(long_edges)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(verbose=False)
    obj.data.update()
    return total_splits


def _close_micro_pinholes(
    bm: bmesh.types.BMesh,
    max_loop_verts: int = 24,
    max_perimeter_m: float = 0.08,
    keep_largest_loops: int = 0,
) -> int:
    """Fill interior/seam pinholes while preserving the `keep_largest_loops` genuine anatomical openings.

    - For closed double-walled garments (`preserve-cavity`), `keep_largest_loops = 0`: every single boundary
      loop on a closed double-walled mesh is a pinhole or seam slit, so sealing all small/medium loops
      makes the shell watertight without ever closing a rolled anatomical tunnel (collar, armhole, hem).
    - For single-sided open shells (`outer-shell`), pass `keep_largest_loops = 4` (torso), `3` (trousers),
      or `1` (cloak) so genuine openings stay untouched while every crease tear/pinhole (elbows, crotch,
      chest placket) is sealed completely BEFORE Solidify.
    """
    # Remove tiny hanging 2-boundary-edge slivers around pinholes that block holes_fill
    bm.faces.ensure_lookup_table()
    slivers = [f for f in bm.faces if sum(1 for e in f.edges if len(e.link_faces) == 1) >= 2 and f.calc_area() < 2e-4]
    if slivers:
        bmesh.ops.delete(bm, geom=slivers, context="FACES")

    bm.edges.ensure_lookup_table()
    b_edges = [e for e in bm.edges if len(e.link_faces) == 1]
    visited = set()
    loops: list[tuple[float, list[bmesh.types.BMEdge]]] = []
    for e in b_edges:
        if e.index in visited:
            continue
        loop_edges = []
        stack = [e]
        while stack:
            ce = stack.pop()
            if ce.index in visited:
                continue
            visited.add(ce.index)
            loop_edges.append(ce)
            for v in ce.verts:
                for ne in v.link_edges:
                    if len(ne.link_faces) == 1 and ne.index not in visited:
                        stack.append(ne)
        perim = sum(ed.calc_length() for ed in loop_edges)
        loops.append((perim, loop_edges))

    # Sort descending by perimeter and skip the largest genuine anatomical opening loops
    loops.sort(key=lambda item: item[0], reverse=True)
    target_loops = loops[keep_largest_loops:] if keep_largest_loops > 0 else loops

    filled = 0
    new_faces = []
    for perim, loop_edges in target_loops:
        if 3 <= len(loop_edges) <= max_loop_verts and perim <= max_perimeter_m:
            try:
                res = bmesh.ops.holes_fill(bm, edges=loop_edges, sides=max_loop_verts)
                if res.get("faces"):
                    filled += len(res["faces"])
                    new_faces.extend(res["faces"])
                else:
                    res2 = bmesh.ops.contextual_create(bm, geom=loop_edges)
                    if res2.get("faces"):
                        filled += len(res2["faces"])
                        new_faces.extend(res2["faces"])
            except Exception:
                pass
    ngons = [f for f in new_faces if f.is_valid and len(f.verts) > 4]
    if ngons:
        tri_res = bmesh.ops.triangulate(bm, faces=ngons)
        new_faces = [f for f in new_faces if f.is_valid] + [
            f for f in tri_res.get("faces", []) if f.is_valid
        ]
    # Inherit UVs from neighboring existing faces so filled pinholes never sample UV (0,0) trim/background!
    uv_layer = bm.loops.layers.uv.active
    if uv_layer is not None and new_faces:
        new_set = set(f for f in new_faces if f.is_valid)
        for f in new_set:
            for lp in f.loops:
                nbr_uvs = [
                    ol[uv_layer].uv.copy()
                    for ol in lp.vert.link_loops
                    if ol.face not in new_set
                ]
                if nbr_uvs:
                    avg_u = sum(u.x for u in nbr_uvs) / len(nbr_uvs)
                    avg_v = sum(u.y for u in nbr_uvs) / len(nbr_uvs)
                    lp[uv_layer].uv = (avg_u, avg_v)
    return filled


def _trim_and_clean_open_manifold(
    bm: bmesh.types.BMesh,
    max_passes: int = 8,
    keep_openings: int = 4,
    strip_inner_torso_lips: bool = False,
) -> dict:
    """Strip non-manifold edges (>2 faces), bow-tie pinch vertices, hanging boundary ears, and interior crease tears.

    Keeps only the `keep_openings` largest anatomical openings (e.g. 4 for torso, 3 for trousers, 1 for cloak)
    and seals every smaller interior crease tear (elbow folds, crotch gusset, chest placket) before Solidify.
    """
    removed_nm = 0
    removed_ears = 0
    removed_islands = 0
    filled_pinholes = 0
    removed_inner_lips = 0

    if strip_inner_torso_lips and len(bm.faces) > 0:
        # Remove surviving folded inner-hem wall ribbons whose face normals point sharply inward toward torso axis.
        # Derive torso core radius from front-to-back depth (span_y) so outstretched sleeves never inflate X bounds.
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
        low_c = coords.min(axis=0)
        high_c = coords.max(axis=0)
        span_x = max(0.10, float(high_c[0] - low_c[0]))
        span_y = max(0.08, float(high_c[1] - low_c[1]))
        span_z = max(0.10, float(high_c[2] - low_c[2]))
        cx = float(np.median(coords[:, 0]))
        cy = float(np.median(coords[:, 1]))
        z_hi = float(high_c[2])
        x_core_half = min(0.42 * span_x, 0.80 * span_y)
        z_collar_drop = 0.18 * span_z
        min_rad = 0.12 * min(span_x, span_y)
        inward_faces = []
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(c.x - cx) < x_core_half and c.z < z_hi - z_collar_drop:
                rad = Vector((c.x - cx, c.y - cy, 0.0))
                if rad.length > min_rad and rad.normalized().dot(Vector((f.normal.x, f.normal.y, 0.0))) < -0.35:
                    inward_faces.append(f)
        if inward_faces:
            bmesh.ops.delete(bm, geom=inward_faces, context="FACES")
            removed_inner_lips = len(inward_faces)

    for _ in range(max_passes):
        bm.faces.ensure_lookup_table()
        bm.edges.ensure_lookup_table()
        bm.verts.ensure_lookup_table()

        bad_faces = set()
        for e in bm.edges:
            if len(e.link_faces) > 2:
                for f in e.link_faces:
                    bad_faces.add(f)
        for v in bm.verts:
            if not v.is_manifold and len(v.link_faces) > 0:
                for f in v.link_faces:
                    bad_faces.add(f)
        if bad_faces:
            bmesh.ops.delete(bm, geom=list(bad_faces), context="FACES")
            removed_nm += len(bad_faces)

        bm.faces.ensure_lookup_table()
        ears = [f for f in bm.faces if sum(1 for e in f.edges if len(e.link_faces) == 1) >= 2]
        if ears:
            bmesh.ops.delete(bm, geom=ears, context="FACES")
            removed_ears += len(ears)

        loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
        if loose_v:
            bmesh.ops.delete(bm, geom=loose_v, context="VERTS")

        removed_islands += _keep_largest_component(bm)
        # Seal every non-opening crease tear/pinhole (elbow creases, crotch gusset, ankle fold tears)
        filled_pinholes += _close_micro_pinholes(
            bm, max_loop_verts=256, max_perimeter_m=0.58, keep_largest_loops=keep_openings
        )

        if not bad_faces and not ears:
            break

    # Gently smooth boundary loops tangentially so collar/hem/cuff rims are crisp and straight
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    for _ in range(6):
        b_verts = [v for v in bm.verts if any(len(e.link_faces) == 1 for e in v.link_edges)]
        updates = {}
        for v in b_verts:
            nbrs = [e.other_vert(v).co for e in v.link_edges if len(e.link_faces) == 1]
            if len(nbrs) == 2:
                updates[v] = v.co.lerp(0.5 * (nbrs[0] + nbrs[1]), 0.45)
        for v, new_co in updates.items():
            v.co = new_co

    # Guarantee strictly consistent outward winding across the connected open shell
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    if len(bm.faces) > 0:
        center = sum((f.calc_center_median() for f in bm.faces), Vector((0.0, 0.0, 0.0))) / len(bm.faces)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.normal_update()
        outward_score = sum((f.calc_center_median() - center).dot(f.normal) for f in bm.faces)
        if outward_score < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)

    bm.edges.ensure_lookup_table()
    bm.verts.ensure_lookup_table()
    return {
        "removedInnerTorsoLips": removed_inner_lips,
        "removedNonManifoldFaces": removed_nm,
        "removedEars": removed_ears,
        "removedIslandFaces": removed_islands,
        "filledPinholes": filled_pinholes,
        "remainingBadEdges": sum(1 for e in bm.edges if len(e.link_faces) > 2),
        "remainingBadVerts": sum(1 for v in bm.verts if not v.is_manifold),
        "remainingBoundaryEdges": sum(1 for e in bm.edges if len(e.link_faces) == 1),
    }


def extract_outer_shell_by_visibility(
    obj: bpy.types.Object,
    escape_threshold: float = 0.25,
    cone_deg: float = 52.0,
    num_rays: int = 16,
    keep_openings: int = 4,
    strip_inner_torso_lips: bool = False,
) -> dict:
    """Strip hidden interior Meshy walls & sealed sleeve/leg diaphragms via conical outward visibility."""
    me = obj.data
    bm = bmesh.new()
    bm.from_mesh(me)

    # Pre-weld UV-split vertices so adjacency and normals are accurate
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00025)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    bvh = BVHTree.FromBMesh(bm)
    cone_dirs = _fibonacci_cone_dirs(num_rays, cone_half_angle_deg=cone_deg)
    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    diag = float(np.linalg.norm(coords.max(axis=0) - coords.min(axis=0)))
    eps = max(0.0004, diag * 0.00045)
    max_dist = diag * 1.5

    n_faces = len(bm.faces)
    v_vis = np.zeros(len(bm.verts), dtype=np.float32)

    for vi, v in enumerate(bm.verts):
        n = v.normal
        if n.length < 1e-6:
            continue
        t, b = _tangent_basis(n)
        origin = v.co + n * eps
        escaped = 0
        for row in cone_dirs:
            d = t * float(row[0]) + b * float(row[1]) + n * float(row[2])
            hit_loc, _, _, _ = bvh.ray_cast(origin, d, max_dist)
            if hit_loc is None:
                escaped += 1
        v_vis[vi] = escaped / len(cone_dirs)

    # Smooth vertex visibility 3 iterations so narrow outer cloth folds stay intact without speckling
    for _ in range(3):
        new_vis = v_vis.copy()
        for vi, v in enumerate(bm.verts):
            nbrs = [e.other_vert(v).index for e in v.link_edges]
            if nbrs:
                new_vis[vi] = 0.5 * v_vis[vi] + 0.5 * float(np.mean(v_vis[nbrs]))
        v_vis = new_vis

    f_keep = np.zeros(n_faces, dtype=bool)
    for fi, f in enumerate(bm.faces):
        mean_v = sum(v_vis[v.index] for v in f.verts) / len(f.verts)
        f_keep[fi] = mean_v >= escape_threshold

    # Morphological closing on faces (fills small occluded crease pockets like collar lacing slits)
    for _ in range(2):
        next_keep = f_keep.copy()
        for fi, f in enumerate(bm.faces):
            nbr_keeps = [f_keep[nf.index] for e in f.edges for nf in e.link_faces if nf.index != fi]
            if nbr_keeps:
                if not f_keep[fi] and sum(nbr_keeps) >= len(nbr_keeps) - 1:
                    next_keep[fi] = True
                elif f_keep[fi] and sum(nbr_keeps) <= 1:
                    next_keep[fi] = False
        f_keep = next_keep

    del_faces = [bm.faces[i] for i in range(n_faces) if not f_keep[i]]
    bmesh.ops.delete(bm, geom=del_faces, context="FACES")

    clean_stats = _trim_and_clean_open_manifold(
        bm,
        max_passes=10,
        keep_openings=keep_openings,
        strip_inner_torso_lips=strip_inner_torso_lips,
    )
    bm.to_mesh(me)
    bm.free()
    me.validate(verbose=False)
    me.update()

    return {
        "originalFaces": n_faces,
        "deletedInteriorFaces": len(del_faces),
        "remainingOuterFaces": len(me.polygons),
        "escapeThreshold": escape_threshold,
        "coneDeg": cone_deg,
        "manifoldClean": clean_stats,
    }


# ---------------------------------------------------------------------------
# Quad Retopology (QuadriFlow + Shrinkwrap) & Fallback Decimate
# ---------------------------------------------------------------------------

def quad_retopo_open_shell(
    obj: bpy.types.Object,
    target_quads: int,
    shrinkwrap_target: bpy.types.Object | None = None,
) -> dict:
    """Retopologize a strictly manifold open cloth shell into 100% clean animation-ready quads."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)

    res = bpy.ops.object.quadriflow_remesh(
        use_mesh_symmetry=False,
        use_preserve_sharp=False,
        use_preserve_boundary=True,
        preserve_attributes=False,
        smooth_normals=True,
        mode="FACES",
        target_faces=int(target_quads),
    )
    if res != {"FINISHED"}:
        return {"ok": False, "result": str(res)}

    if shrinkwrap_target is not None:
        sw = obj.modifiers.new("SnapToMaster", "SHRINKWRAP")
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.wrap_mode = "ON_SURFACE"
        sw.target = shrinkwrap_target
        bpy.ops.object.modifier_apply(modifier=sw.name)

    # Ensure strictly outward normal orientation
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    if len(bm.faces) > 0:
        center = sum((f.calc_center_median() for f in bm.faces), Vector((0.0, 0.0, 0.0))) / len(bm.faces)
        if sum((f.calc_center_median() - center).dot(f.normal) for f in bm.faces) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.validate(verbose=False)
    obj.data.update()
    obj.data.calc_loop_triangles()

    quads = sum(1 for p in obj.data.polygons if len(p.vertices) == 4)
    return {
        "ok": True,
        "faces": len(obj.data.polygons),
        "quads": quads,
        "triangles": len(obj.data.loop_triangles),
        "quadPct": round(100.0 * quads / max(1, len(obj.data.polygons)), 1),
    }


def quad_retopo_closed_cavity(
    obj: bpy.types.Object,
    target_quads: int,
    voxel_size_m: float = 0.0036,
    shrinkwrap_target: bpy.types.Object | None = None,
) -> dict:
    """Retopologize a closed double-walled hollow garment via Sculpt Voxel Remesh -> QuadriFlow -> Shrinkwrap.

    Always operates on a temporary copy so `obj` (and its original UVs) are never mutated if QuadriFlow fails.
    Uses `use_remesh_preserve_volume=False` (OpenVDB clean iso-surface) and retries slightly coarser voxel sizes
    if needed so QuadriFlow succeeds reliably with zero pinholes and 100% quads.
    """
    used_vs = None
    best_mesh = None
    last_res = "not_run"

    for mult in (1.0, 1.3, 1.65):
        vs = float(voxel_size_m) * mult
        cand = obj.copy()
        cand.data = obj.data.copy()
        cand.name = f"__qf_cand_{mult:.2f}"
        bpy.context.scene.collection.objects.link(cand)

        bpy.ops.object.select_all(action="DESELECT")
        cand.select_set(True)
        bpy.context.view_layer.objects.active = cand

        cand.data.remesh_voxel_size = vs
        cand.data.use_remesh_fix_poles = True
        cand.data.use_remesh_preserve_volume = False
        bpy.ops.object.voxel_remesh()

        # If Voxel Remesh produced tiny stray islands, keep only the largest watertight shell via Edit-mode separate
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.separate(type="LOOSE")
        bpy.ops.object.mode_set(mode="OBJECT")
        parts = [o for o in bpy.context.selected_objects if o.type == "MESH"]
        if len(parts) > 1:
            parts.sort(key=lambda x: len(x.data.polygons), reverse=True)
            cand = parts[0]
            for extra in parts[1:]:
                bpy.data.objects.remove(extra, do_unlink=True)
        bpy.ops.object.select_all(action="DESELECT")
        cand.select_set(True)
        bpy.context.view_layer.objects.active = cand

        res = bpy.ops.object.quadriflow_remesh(
            use_mesh_symmetry=False,
            use_preserve_sharp=False,
            use_preserve_boundary=False,
            preserve_attributes=False,
            smooth_normals=True,
            mode="FACES",
            target_faces=int(target_quads),
        )
        last_res = str(res)
        if res == {"FINISHED"} and len(cand.data.polygons) > 100:
            used_vs = vs
            best_mesh = cand.data.copy()
            bpy.data.objects.remove(cand, do_unlink=True)
            break
        bpy.data.objects.remove(cand, do_unlink=True)

    if best_mesh is None:
        return {"ok": False, "result": last_res}

    # Swap cleanly into `obj` only after QuadriFlow succeeded!
    old_data = obj.data
    obj.data = best_mesh
    bpy.data.meshes.remove(old_data)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    if shrinkwrap_target is not None:
        sw = obj.modifiers.new("SnapToMaster", "SHRINKWRAP")
        sw.wrap_method = "NEAREST_SURFACEPOINT"
        sw.wrap_mode = "ON_SURFACE"
        sw.target = shrinkwrap_target
        bpy.ops.object.modifier_apply(modifier=sw.name)

    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.validate(verbose=False)
    obj.data.update()
    obj.data.calc_loop_triangles()

    quads = sum(1 for p in obj.data.polygons if len(p.vertices) == 4)
    return {
        "ok": True,
        "voxelSizeMm": round(float(used_vs) * 1000.0, 2),
        "faces": len(obj.data.polygons),
        "quads": quads,
        "triangles": len(obj.data.loop_triangles),
        "quadPct": round(100.0 * quads / max(1, len(obj.data.polygons)), 1),
    }


def _restore_normals_from_donor(obj: bpy.types.Object, donor_bvh: BVHTree, donor_normals: list[Vector]) -> int:
    """Ensure every face on a decimated closed double-walled mesh has consistent donor-verified outward winding."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.faces.ensure_lookup_table()
    # First unify manifold winding across every connected solid shell (eliminates isolated 1-tri & 2-tri red backfaces!)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    # Verify each connected component's global sign against the raw Meshy donor's outward normals
    visited: set[int] = set()
    flipped = 0
    for f0 in bm.faces:
        if f0.index in visited:
            continue
        comp: list[bmesh.types.BMFace] = []
        stack = [f0]
        visited.add(f0.index)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in visited:
                        visited.add(nf.index)
                        stack.append(nf)
        vote = 0.0
        step = max(1, len(comp) // 600)
        for f in comp[::step]:
            c = f.calc_center_median()
            loc, _, idx, _ = donor_bvh.find_nearest(c)
            if loc is not None and idx is not None and 0 <= idx < len(donor_normals):
                vote += f.normal.dot(donor_normals[idx]) * max(1e-6, f.calc_area())
        if vote < 0.0:
            bmesh.ops.reverse_faces(bm, faces=comp)
            flipped += len(comp)

    # Final 2-pass manifold winding-consistency sweep for any faces bordering residual non-manifold seams
    for _ in range(2):
        bm.edges.ensure_lookup_table()
        to_flip = []
        for f in bm.faces:
            man_edges = [e for e in f.edges if len(e.link_faces) == 2]
            if len(man_edges) >= 2:
                bad = sum(1 for e in man_edges if not e.is_contiguous)
                if bad > len(man_edges) / 2.0:
                    to_flip.append(f)
        if not to_flip:
            break
        for f in to_flip:
            f.normal_flip()
            flipped += 1
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return flipped


IMPORTER_HELPERS = "glTF_not_exported"


def _is_importer_helper(obj: bpy.types.Object) -> bool:
    return (
        any(c.name == IMPORTER_HELPERS for c in obj.users_collection)
        or "icosphere" in obj.name.lower()
    )


def _reset_imported_armatures_to_rest(objs) -> None:
    """Clear auto-assigned glTF animation actions (e.g. Head left 25) and reset pose bones to bind rest pose."""
    for o in objs:
        if o.animation_data is not None:
            o.animation_data.action = None
            for track in o.animation_data.nla_tracks:
                track.mute = True
        if o.type == "ARMATURE":
            o.data.pose_position = "REST"
            for pb in o.pose.bones:
                pb.location = (0.0, 0.0, 0.0)
                pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
                pb.rotation_euler = (0.0, 0.0, 0.0)
                pb.scale = (1.0, 1.0, 1.0)
    bpy.context.view_layer.update()


def _import_model_rest(path: Path) -> list[bpy.types.Object]:
    """Import a GLB/glTF/FBX/OBJ model and reset any imported armatures to bind rest pose."""
    before = set(bpy.context.scene.objects)
    head = path.open("rb").read(32)
    if head.startswith(b"glTF"):
        suffix = ".glb"
    elif head.startswith(b"Kaydara FBX Binary"):
        suffix = ".fbx"
    else:
        suffix = path.suffix.lower()
    if suffix in (".glb", ".gltf"):
        bpy.ops.import_scene.gltf(filepath=str(path))
    elif suffix == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(path), anim_offset=0)
    elif suffix == ".obj":
        bpy.ops.wm.obj_import(filepath=str(path))
    else:
        raise ValueError(f"Unsupported model format: {path}")
    imported = [o for o in bpy.context.scene.objects if o not in before]
    _reset_imported_armatures_to_rest(imported)
    return imported


_ARM_CHAIN_CANDIDATES = (
    ("upperarm_l", "lowerarm_l", "hand_l"),
    ("upperarm_r", "lowerarm_r", "hand_r"),
    ("upper_arm.L", "forearm.L", "hand.L"),
    ("upper_arm.R", "forearm.R", "hand.R"),
    ("LeftArm", "LeftForeArm", "LeftHand"),
    ("RightArm", "RightForeArm", "RightHand"),
    ("L_UpperArm", "L_Forearm", "L_Hand"),
    ("R_UpperArm", "R_Forearm", "R_Hand"),
)

_LEG_CHAIN_CANDIDATES = (
    ("thigh_l", "calf_l", "foot_l"),
    ("thigh_r", "calf_r", "foot_r"),
    ("thigh.L", "shin.L", "foot.L"),
    ("thigh.R", "shin.R", "foot.R"),
    ("LeftUpLeg", "LeftLeg", "LeftFoot"),
    ("RightUpLeg", "RightLeg", "RightFoot"),
    ("L_Thigh", "L_Calf", "L_Foot"),
    ("R_Thigh", "R_Calf", "R_Foot"),
)


def _extract_arm_bones(objs) -> dict[float, tuple[Vector, Vector, Vector]]:
    """Extract world-space (shoulder, elbow, wrist) joint heads keyed by world X sign (+1.0 for +X, -1.0 for -X)."""
    arms: dict[float, tuple[Vector, Vector, Vector]] = {}
    for o in objs:
        if o.type != "ARMATURE":
            continue
        bones = o.data.bones
        mw = o.matrix_world
        for sh_n, el_n, wr_n in _ARM_CHAIN_CANDIDATES:
            sh = bones.get(sh_n)
            el = bones.get(el_n)
            wr = bones.get(wr_n)
            if sh and el and wr:
                p_sh = mw @ sh.head_local
                p_el = mw @ el.head_local
                p_wr = mw @ wr.head_local
                side = 1.0 if p_sh.x >= 0.0 else -1.0
                if side not in arms:
                    arms[side] = (p_sh, p_el, p_wr)
        if len(arms) == 2:
            break
    return arms


def _extract_leg_bones(objs) -> dict[float, tuple[Vector, Vector, Vector]]:
    """Extract world-space (hip, knee, ankle) joint heads keyed by world X sign (+1.0 for +X, -1.0 for -X)."""
    legs: dict[float, tuple[Vector, Vector, Vector]] = {}
    for o in objs:
        if o.type != "ARMATURE":
            continue
        bones = o.data.bones
        mw = o.matrix_world
        for hi_n, kn_n, an_n in _LEG_CHAIN_CANDIDATES:
            hi = bones.get(hi_n)
            kn = bones.get(kn_n)
            an = bones.get(an_n)
            if hi and kn and an:
                p_hi = mw @ hi.head_local
                p_kn = mw @ kn.head_local
                p_an = mw @ an.head_local
                side = 1.0 if p_hi.x >= 0.0 else -1.0
                if side not in legs:
                    legs[side] = (p_hi, p_kn, p_an)
        if len(legs) == 2:
            break
    return legs


def _point_to_arm_chain(
    pt: Vector,
    p_sh: Vector,
    p_el: Vector,
    p_wr: Vector,
    ext_wrist: float = 1.25,
) -> tuple[Vector, float, float, float, Vector]:
    """Project `pt` onto 2-bone arm chain `p_sh -> p_el -> p_wr` (extended to `ext_wrist` along forearm).

    Returns `(closest_pt, dist_to_chain, axial_dist_from_shoulder, total_arm_len, tangent_axis_dir)`.
    """
    d1 = p_el - p_sh
    l1 = max(1e-4, d1.length)
    t1 = max(0.0, min(1.0, (pt - p_sh).dot(d1) / (l1 * l1)))
    q1 = p_sh + d1 * t1
    dist1 = (pt - q1).length

    d2 = p_wr - p_el
    l2 = max(1e-4, d2.length)
    t2 = max(0.0, min(ext_wrist, (pt - p_el).dot(d2) / (l2 * l2)))
    q2 = p_el + d2 * t2
    dist2 = (pt - q2).length

    arm_len = l1 + l2
    if dist1 <= dist2:
        return q1, dist1, t1 * l1, arm_len, d1 / l1
    return q2, dist2, l1 + t2 * l2, arm_len, d2 / l2


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 <= edge0:
        return 1.0 if x >= edge1 else 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def _align_limbs_to_body(
    obj: bpy.types.Object,
    body_path: Path,
    mode: str,
    sleeve_wrist_scale: float = 0.0,
) -> dict:
    """Smoothly bend/align garment sleeves (`arms`) or trouser legs (`legs`) onto a real body's anatomical pose.

    For `arms`, reads the target body's 3-joint arm skeleton (`upperarm`, `lowerarm`, `hand` or standard aliases)
    and isolates sleeve geometry inside a 3D tube from shoulder to cuff tip (never mixing flared tunic/skirt hems).
    Preserves authored sleeve length and cuff radius by default across short, 3/4, and full sleeves, and scales
    inner-elbow ease strictly by actual forearm bend angle.
    """
    imported = _import_model_rest(body_path)
    arm_bones = _extract_arm_bones(imported)
    leg_bones = _extract_leg_bones(imported)
    b_meshes = [o for o in imported if o.type == "MESH" and not _is_importer_helper(o)]
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for bo in b_meshes:
        ev = bo.evaluated_get(deps)
        me = ev.to_mesh()
        mw = ev.matrix_world
        for v in me.vertices:
            p = mw @ v.co
            pts.append((p.x, p.y, p.z))
        ev.to_mesh_clear()
    for o in imported:
        bpy.data.objects.remove(o, do_unlink=True)
    if not pts:
        return {"ok": False}
    if not obj.matrix_world.is_identity:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    barr = np.array(pts, dtype=np.float64)
    garr = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    g_z_min = float(garr[:, 2].min())
    g_z_max = float(garr[:, 2].max())
    g_h = max(0.20, g_z_max - g_z_min)

    if mode == "arms":
        if len(arm_bones) == 2:
            q_id = Quaternion()
            moved = 0
            bone_info = {}
            for side in (-1.0, 1.0):
                p_sh, p_el, p_wr = arm_bones[side]
                l_p_up = max(0.08, (p_el - p_sh).length)
                l_p_fore = max(0.08, (p_wr - p_el).length)
                sh_abs_x = abs(p_sh.x)

                # Restrict tip discovery to upper garment lateral to the shoulder so flared skirts/hips are excluded
                z_sleeve_floor = max(g_z_min + 0.25 * g_h, p_sh.z - 1.35 * (l_p_up + l_p_fore))
                z_sleeve_ceil = max(g_z_max, p_sh.z) + 0.25 * l_p_up
                lat_mask = (
                    ((garr[:, 0] * side) > (sh_abs_x + 0.15 * l_p_up))
                    & (garr[:, 2] > z_sleeve_floor)
                    & (garr[:, 2] < z_sleeve_ceil)
                )
                lat_pts = garr[lat_mask]
                if len(lat_pts) < 12:
                    continue
                tip_cut = float(np.percentile(lat_pts[:, 0] * side, 92))
                if (tip_cut - sh_abs_x) < 0.22 * l_p_up:
                    continue
                tip_cluster = lat_pts[(lat_pts[:, 0] * side) >= tip_cut]
                g_tip = Vector((
                    float(np.median(tip_cluster[:, 0])),
                    float(np.median(tip_cluster[:, 1])),
                    float(np.median(tip_cluster[:, 2])),
                ))

                g_sh0 = Vector((side * (sh_abs_x + 0.10 * l_p_up), p_sh.y, p_sh.z))
                seg0 = g_tip - g_sh0
                span0 = max(0.08, seg0.length)
                u0 = seg0 / span0
                tube_r = 0.55 * l_p_up

                rel0 = garr - np.array([g_sh0.x, g_sh0.y, g_sh0.z], dtype=np.float64)
                s0 = rel0 @ np.array([u0.x, u0.y, u0.z], dtype=np.float64)
                s0_clamped = np.clip(s0, 0.0, span0 + 0.20 * l_p_up)
                proj0 = np.outer(s0_clamped, np.array([u0.x, u0.y, u0.z], dtype=np.float64))
                dist0 = np.linalg.norm(rel0 - proj0, axis=1)
                in_tube = (s0 >= -0.05 * l_p_up) & (dist0 <= tube_r) & ((garr[:, 0] * side) > sh_abs_x)
                tube_pts = garr[in_tube]
                tube_s = s0[in_tube]
                if len(tube_pts) < 12:
                    continue

                def _tube_slice(s_center: float, half_w: float, fallback: Vector) -> Vector:
                    sl = tube_pts[np.abs(tube_s - s_center) <= half_w]
                    if len(sl) >= 6:
                        return Vector((float(np.median(sl[:, 0])), float(np.median(sl[:, 1])), float(np.median(sl[:, 2]))))
                    return fallback

                g_sh = _tube_slice(0.06 * span0, 0.08 * span0, g_sh0)
                g_wr = _tube_slice(0.95 * span0, 0.07 * span0, g_tip)
                g_seg = g_wr - g_sh
                g_len = max(0.08, g_seg.length)
                g_axis = g_seg / g_len

                has_forearm = g_len > 1.08 * l_p_up
                if has_forearm:
                    s_el_est = max(0.38 * g_len, min(0.65 * g_len, l_p_up))
                    g_el = _tube_slice(s_el_est, 0.10 * l_p_up, g_sh + g_axis * s_el_est)
                else:
                    g_el = g_wr

                l_upper = max(0.06, (g_el - g_sh).dot(g_axis))
                v_g_up = (g_el - g_sh).normalized()
                v_p_up = (p_el - p_sh).normalized()
                q_upper = v_g_up.rotation_difference(v_p_up)

                v_p_fo = (p_wr - p_el).normalized()
                if has_forearm and (g_wr - g_el).length > 0.04:
                    v_g_fo = (q_upper @ (g_wr - g_el)).normalized()
                    q_fore = v_g_fo.rotation_difference(v_p_fo)
                    l_g_fore = max(0.05, (g_wr - g_el).length)
                else:
                    q_fore = q_id
                    l_g_fore = 0.0

                g_el_after = g_sh + (q_upper @ (g_el - g_sh))
                if sleeve_wrist_scale > 0.05 and has_forearm and l_g_fore > 0.45 * l_p_fore:
                    fore_len_scale = max(0.82, min(1.12, (l_p_fore * sleeve_wrist_scale) / l_g_fore))
                else:
                    fore_len_scale = 1.0

                bend_gain = math.sin(0.5 * min(q_fore.angle, math.radians(65.0)))
                ease_m = 0.11 * l_p_up * bend_gain
                arm_start_x = sh_abs_x + 0.06 * l_p_up
                arm_rad_lim = 0.52 * l_p_up
                sh_ramp = 0.45 * l_p_up
                el_half_ramp = 0.28 * l_p_up

                for v in obj.data.vertices:
                    if (v.co.x * side) <= arm_start_x:
                        continue
                    rel = v.co - g_sh
                    s_along = rel.dot(g_axis)
                    if s_along <= -0.04 * l_p_up:
                        continue
                    proj = g_sh + g_axis * max(0.0, min(g_len + 0.25 * l_p_up, s_along))
                    if (v.co - proj).length > arm_rad_lim:
                        continue
                    w_sh = _smoothstep(0.0, sh_ramp, s_along)
                    p1 = g_sh + (q_id.slerp(q_upper, w_sh) @ rel)
                    if has_forearm:
                        w_el = _smoothstep(l_upper - el_half_ramp, l_upper + el_half_ramp, s_along)
                    else:
                        w_el = 0.0
                    if w_el > 1e-4:
                        q_f = q_id.slerp(q_fore, w_el)
                        el_piv = g_el_after.lerp(p_el, w_el)
                        p2 = el_piv + (q_f @ (p1 - g_el_after))
                        s_fo = (p2 - el_piv).dot(v_p_fo)
                        if s_fo > 0.0 and abs(fore_len_scale - 1.0) > 0.005:
                            p2 = p2 + v_p_fo * (s_fo * (fore_len_scale - 1.0) * w_el)
                        if ease_m > 1e-4:
                            bend_bell = math.sin(math.pi * w_el)
                            if bend_bell > 1e-3:
                                d_bis = v_p_up + v_p_fo
                                d_bis = d_bis.normalized() if d_bis.length > 1e-4 else v_p_up
                                rad_el = p2 - el_piv
                                rad_el = rad_el - d_bis * rad_el.dot(d_bis)
                                if rad_el.length > 0.05 * l_p_up:
                                    r_dir = rad_el.normalized()
                                    inner_w = 0.20 + 0.80 * max(0.0, -r_dir.y)
                                    p2 = p2 + r_dir * (ease_m * bend_bell * inner_w)
                        v.co = p2
                    else:
                        v.co = p1
                    moved += 1
                bone_info[f"side_{int(side)}"] = {
                    "gElbow": [round(c, 3) for c in g_el],
                    "pElbow": [round(c, 3) for c in p_el],
                    "pWrist": [round(c, 3) for c in p_wr],
                    "hasForearm": has_forearm,
                    "foreLenScale": round(fore_len_scale, 3),
                    "foreBendDeg": round(math.degrees(q_fore.angle), 1),
                }
            obj.data.update()
            return {"ok": True, "mode": "arms_2bone_rigid", "movedVerts": moved, "bones": bone_info}

        # Stature-relative radial shoulder-distance fallback when fitting body has no Armature
        # (parameterized by radial distance from shoulder pivot so steep/low arm poses never singularize)
        b_z_min = float(barr[:, 2].min())
        b_z_max = float(barr[:, 2].max())
        b_h = max(0.50, b_z_max - b_z_min)
        z_arm_lo = b_z_min + 0.39 * b_h
        z_arm_hi = b_z_min + 0.86 * b_h
        sh_z_est = b_z_min + 0.815 * b_h
        sh_x_est = 0.105 * b_h
        torso_y_est = float(np.median(barr[:, 1]))
        rs = np.linspace(0.03 * b_h, 0.34 * b_h, 18)
        r_tol = 0.018 * b_h
        shifts = {}
        for side in (-1.0, 1.0):
            piv = np.array([side * sh_x_est, torso_y_est, sh_z_est], dtype=np.float64)
            b_lat = barr[((barr[:, 0] * side) > sh_x_est) & (barr[:, 2] > z_arm_lo) & (barr[:, 2] < z_arm_hi)]
            g_lat = garr[((garr[:, 0] * side) > sh_x_est) & (garr[:, 2] > z_arm_lo) & (garr[:, 2] < z_arm_hi)]
            b_r = np.linalg.norm(b_lat - piv, axis=1) if len(b_lat) else np.zeros(0)
            g_r = np.linalg.norm(g_lat - piv, axis=1) if len(g_lat) else np.zeros(0)
            dy_arr = np.zeros(len(rs), dtype=np.float64)
            dz_arr = np.zeros(len(rs), dtype=np.float64)
            for i, r0 in enumerate(rs):
                bsl = b_lat[np.abs(b_r - r0) < r_tol]
                gsl = g_lat[np.abs(g_r - r0) < r_tol]
                if len(bsl) >= 6 and len(gsl) >= 6:
                    dy_arr[i] = float(np.median(bsl[:, 1])) - float(np.median(gsl[:, 1]))
                    dz_arr[i] = float(np.median(bsl[:, 2])) - float(np.median(gsl[:, 2]))
                elif i > 0:
                    dy_arr[i], dz_arr[i] = dy_arr[i - 1], dz_arr[i - 1]
            for _ in range(4):
                py = np.pad(dy_arr, 1, mode="edge")
                pz = np.pad(dz_arr, 1, mode="edge")
                dy_arr = 0.25 * py[:-2] + 0.5 * py[1:-1] + 0.25 * py[2:]
                dz_arr = 0.25 * pz[:-2] + 0.5 * pz[1:-1] + 0.25 * pz[2:]
                dy_arr[0], dz_arr[0] = 0.0, 0.0
            shifts[side] = (piv, dy_arr, dz_arr)

        moved = 0
        for v in obj.data.vertices:
            side = -1.0 if v.co.x < 0.0 else 1.0
            if (v.co.x * side) > sh_x_est and v.co.z > z_arm_lo:
                piv, dy_a, dz_a = shifts[side]
                rv = math.sqrt((v.co.x - piv[0]) ** 2 + (v.co.y - piv[1]) ** 2 + (v.co.z - piv[2]) ** 2)
                if rv > rs[0]:
                    w = _smoothstep(rs[0], rs[0] + 0.06 * b_h, rv)
                    v.co.y += float(np.interp(rv, rs, dy_a)) * w
                    v.co.z += float(np.interp(rv, rs, dz_a)) * w
                    moved += 1
        obj.data.update()
        return {"ok": True, "mode": "arms_radial_fallback", "movedVerts": moved}

    if mode == "legs":
        z_lo = float(garr[:, 2].min())
        z_hi = float(garr[:, 2].max())
        g_span_x = max(0.16, float(garr[:, 0].max() - garr[:, 0].min()))
        z_crotch = z_lo + 0.70 * (z_hi - z_lo)
        leg_span = max(0.12, z_crotch - z_lo)
        zs = np.linspace(z_lo + 0.04 * leg_span, z_crotch, 18)
        z_tol = max(0.015, 0.04 * leg_span)
        x_sep = 0.03 * g_span_x
        shifts = {}
        for side in (-1.0, 1.0):
            dx_arr = np.zeros(len(zs), dtype=np.float64)
            dy_arr = np.zeros(len(zs), dtype=np.float64)
            has_leg_bone = side in leg_bones
            if has_leg_bone:
                p_hi, p_kn, p_an = leg_bones[side]
            for i, z0 in enumerate(zs):
                gsl = garr[(np.abs(garr[:, 2] - z0) < z_tol) & ((garr[:, 0] * side) > x_sep)]
                if len(gsl) < 6:
                    if i > 0:
                        dx_arr[i], dy_arr[i] = dx_arr[i - 1], dy_arr[i - 1]
                    continue
                gx = 0.5 * (gsl[:, 0].min() + gsl[:, 0].max())
                gy = 0.5 * (gsl[:, 1].min() + gsl[:, 1].max())
                if has_leg_bone:
                    if z0 >= p_kn.z:
                        t_seg = max(0.0, min(1.0, (p_hi.z - z0) / max(1e-4, p_hi.z - p_kn.z)))
                        bp = p_hi.lerp(p_kn, t_seg)
                    else:
                        t_seg = max(0.0, min(1.15, (p_kn.z - z0) / max(1e-4, p_kn.z - p_an.z)))
                        bp = p_kn.lerp(p_an, t_seg)
                    dx_arr[i] = bp.x - gx
                    dy_arr[i] = bp.y - gy
                else:
                    bsl = barr[(np.abs(barr[:, 2] - z0) < z_tol) & ((barr[:, 0] * side) > x_sep)]
                    if len(bsl) >= 6:
                        bx = 0.5 * (bsl[:, 0].min() + bsl[:, 0].max())
                        by = 0.5 * (bsl[:, 1].min() + bsl[:, 1].max())
                        dx_arr[i] = bx - gx
                        dy_arr[i] = by - gy
                    elif i > 0:
                        dx_arr[i], dy_arr[i] = dx_arr[i - 1], dy_arr[i - 1]
            for _ in range(3):
                dx_arr = np.pad(dx_arr, 1, mode="edge")
                dx_arr = 0.25 * dx_arr[:-2] + 0.5 * dx_arr[1:-1] + 0.25 * dx_arr[2:]
                dy_arr = np.pad(dy_arr, 1, mode="edge")
                dy_arr = 0.25 * dy_arr[:-2] + 0.5 * dy_arr[1:-1] + 0.25 * dy_arr[2:]
            shifts[side] = (dx_arr, dy_arr)

        z_ramp = 0.22 * leg_span
        x_ramp = 0.08 * g_span_x
        moved = 0
        for v in obj.data.vertices:
            if v.co.z < z_crotch and abs(v.co.x) > x_sep * 0.5:
                side = -1.0 if v.co.x < 0.0 else 1.0
                wz = _smoothstep(0.0, z_ramp, z_crotch - v.co.z)
                wx = _smoothstep(x_sep * 0.5, x_sep * 0.5 + x_ramp, abs(v.co.x))
                w = wz * wx
                v.co.x += float(np.interp(v.co.z, zs, shifts[side][0])) * w
                v.co.y += float(np.interp(v.co.z, zs, shifts[side][1])) * w
                moved += 1
        obj.data.update()
        return {"ok": True, "mode": "legs_bone" if len(leg_bones) == 2 else "legs_slice", "movedVerts": moved}

    return {"ok": False}


def _clean_non_manifold_slivers(bm: bmesh.types.BMesh, max_passes: int = 3) -> int:
    """Remove tiny non-manifold sliver faces (>2 faces sharing an edge) without damaging clean cloth."""
    removed = 0
    for _ in range(max_passes):
        bm.edges.ensure_lookup_table()
        to_del = set()
        for e in bm.edges:
            if len(e.link_faces) > 2:
                # Keep the two largest-area faces and drop the extra degenerate/sliver faces
                ranked = sorted(e.link_faces, key=lambda f: f.calc_area(), reverse=True)
                for extra_f in ranked[2:]:
                    to_del.add(extra_f)
        if not to_del:
            break
        bmesh.ops.delete(bm, geom=list(to_del), context="FACES")
        removed += len(to_del)
    return removed


def decimate_preserving_uvs(
    obj: bpy.types.Object,
    target_tris: int,
    is_closed: bool = False,
    keep_openings: int = 4,
) -> dict:
    """Collapse Decimate with clean UV interpolation and post-decimate manifold/pinhole hygiene."""
    me = obj.data
    me.calc_loop_triangles()
    before_tris = len(me.loop_triangles)
    if before_tris <= target_tris:
        return {"beforeTris": before_tris, "afterTris": before_tris, "ratio": 1.0}

    ratio = max(0.002, min(1.0, target_tris / float(before_tris)))
    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new("DecimateClean", "DECIMATE")
    mod.decimate_type = "COLLAPSE"
    mod.ratio = ratio
    mod.use_collapse_triangulate = False
    # Do NOT delimit by UV on shattered 800-island Meshy atlases: locking UV seams starves thin cloth rims/pleats
    # into coarse triangles that pierce opposite walls, whereas Blender's Collapse interpolates UVs cleanly.
    mod.delimit = set()
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00015, edges=bm.edges)
    nm_removed = _clean_non_manifold_slivers(bm, max_passes=3)
    # Seal all post-decimation pinholes/slits while respecting genuine openings (0 for closed double-walled)
    if len(bm.verts) > 0:
        vc = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
        diag = float(np.linalg.norm(vc.max(axis=0) - vc.min(axis=0)))
    else:
        diag = 1.0
    closed_max_perim = max(0.04, min(0.24, 0.18 * diag))
    open_max_perim = max(0.12, min(0.58, 0.45 * diag))
    pinholes_filled = 0
    for _ in range(3):
        f_cnt = _close_micro_pinholes(
            bm,
            max_loop_verts=128 if is_closed else 256,
            max_perimeter_m=closed_max_perim if is_closed else open_max_perim,
            keep_largest_loops=0 if is_closed else keep_openings,
        )
        pinholes_filled += f_cnt
        if f_cnt == 0:
            break
    if is_closed:
        bnd_edges = [e for e in bm.edges if len(e.link_faces) == 1]
        if bnd_edges:
            before_f = len(bm.faces)
            bmesh.ops.holes_fill(bm, edges=bnd_edges, sides=12)
            pinholes_filled += max(0, len(bm.faces) - before_f)
    # Note: do NOT run blind `recalc_face_normals` on closed double-walled meshes here — raw Meshy normals
    # are already outward-oriented and will be verified against the donor BVH in `run_finish`!
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(verbose=False)
    obj.data.update()
    obj.data.calc_loop_triangles()
    return {
        "beforeTris": before_tris,
        "afterTris": len(obj.data.loop_triangles),
        "ratio": round(ratio, 5),
        "nonManifoldSliversRemoved": nm_removed,
        "pinholesFilled": pinholes_filled,
    }


# ---------------------------------------------------------------------------
# Cycles OptiX High-to-Low 2K PBR Baking (Clean Smart UVs -> Crisp Baked Maps)
# ---------------------------------------------------------------------------

def _configure_bake_cycles() -> None:
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 16
    scene.cycles.use_denoising = False
    scene.cycles.max_bounces = 2
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 1
    prefs = bpy.context.preferences.addons.get("cycles")
    if prefs:
        cp = prefs.preferences
        for dev_type in ("OPTIX", "CUDA", "HIP", "ONEAPI"):
            try:
                cp.compute_device_type = dev_type
                cp.get_devices()
                gpus = [d for d in cp.devices if d.type == dev_type]
                if gpus:
                    for d in cp.devices:
                        d.use = d.type == dev_type
                    scene.cycles.device = "GPU"
                    return
            except Exception:
                continue
    scene.cycles.device = "CPU"


def _make_channel_emit_material(src_mat: bpy.types.Material, channel: str) -> bpy.types.Material:
    """Clone `src_mat` and route its Base Color or Roughness directly into an Emission shader for clean baking."""
    m = src_mat.copy()
    m.name = f"__bake_{channel}_{src_mat.name}"
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if bsdf is None or out is None:
        return m
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    if channel == "basecolor":
        inp = bsdf.inputs["Base Color"]
        if inp.is_linked:
            nt.links.new(inp.links[0].from_socket, emit.inputs["Color"])
        else:
            emit.inputs["Color"].default_value = inp.default_value
    elif channel == "roughness":
        inp = bsdf.inputs["Roughness"]
        if inp.is_linked:
            nt.links.new(inp.links[0].from_socket, emit.inputs["Color"])
        else:
            v = float(inp.default_value)
            emit.inputs["Color"].default_value = (v, v, v, 1.0)
    elif channel == "metallic":
        inp = bsdf.inputs["Metallic"]
        if inp.is_linked:
            nt.links.new(inp.links[0].from_socket, emit.inputs["Color"])
        else:
            v = float(inp.default_value)
            emit.inputs["Color"].default_value = (v, v, v, 1.0)
    for lk in list(out.inputs["Surface"].links):
        nt.links.remove(lk)
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])
    return m


def _pack_image_compact(img: bpy.types.Image, file_format: str = "PNG", jpeg_quality: int = 92) -> int:
    """Save image to a temp file in the desired format (JPEG or PNG) and pack raw encoded bytes into Blender.

    This ensures `export_scene.gltf(export_image_format='AUTO')` embeds compact JPEG for BaseColor
    and lossless PNG for Tangent Normal and ORM maps, cutting GLB size from ~14 MB to ~3-6 MB.
    """
    ext = ".jpg" if file_format == "JPEG" else ".png"
    with tempfile.TemporaryDirectory(prefix="ol_bake_") as td:
        tmp_path = Path(td) / f"tex{ext}"
        scene = bpy.context.scene
        img_set = scene.render.image_settings
        prev_fmt = img_set.file_format
        prev_qual = img_set.quality
        prev_mode = img_set.color_mode
        img_set.file_format = file_format
        img_set.quality = jpeg_quality
        img_set.color_mode = "RGB"
        # Direct save via img.filepath_raw + img.file_format preserves linear/non-color values without AgX view transform!
        img.filepath_raw = str(tmp_path)
        img.file_format = file_format
        if file_format == "JPEG":
            scene.render.image_settings.quality = jpeg_quality
        img.save()
        raw_bytes = tmp_path.read_bytes()
        img.pack(data=raw_bytes, data_len=len(raw_bytes))
        img.filepath_raw = f"//{img.name}{ext}"
        img_set.file_format = prev_fmt
        img_set.quality = prev_qual
        img_set.color_mode = prev_mode
        return len(raw_bytes)


def bake_pbr_from_master(
    low_obj: bpy.types.Object,
    high_obj: bpy.types.Object,
    tex_size: int = 2048,
    rough_size: int = 1024,
    cage_extrusion: float = 0.012,
    max_ray_distance: float = 0.028,
    min_roughness: float = 0.48,
    max_roughness: float = 0.96,
    mat_name: str = "GarmentBakedPBR",
) -> dict:
    """Cleanly UV-unwrap `low_obj` and GPU-bake BaseColor, Tangent Normal, and Calibrated ORM from `high_obj`."""
    _configure_bake_cycles()

    # 1. Clean Smart UV Project on `low_obj` (eliminating Meshy's 800-fragment shattered UV islands!)
    bpy.ops.object.select_all(action="DESELECT")
    low_obj.select_set(True)
    bpy.context.view_layer.objects.active = low_obj
    if not low_obj.data.uv_layers:
        low_obj.data.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(
        angle_limit=math.radians(52.0),
        island_margin=0.008,
        area_weight=0.0,
        correct_aspect=True,
        scale_to_bounds=True,
    )
    bpy.ops.object.mode_set(mode="OBJECT")

    # 2. Prepare destination images
    img_col = bpy.data.images.new(f"{mat_name}_BaseColor", width=tex_size, height=tex_size, alpha=False)
    img_col.colorspace_settings.name = "sRGB"

    img_nrm = bpy.data.images.new(f"{mat_name}_Normal", width=tex_size, height=tex_size, alpha=False)
    img_nrm.colorspace_settings.name = "Non-Color"

    img_rgh = bpy.data.images.new(f"{mat_name}_Roughness", width=rough_size, height=rough_size, alpha=False)
    img_rgh.colorspace_settings.name = "Non-Color"

    img_met = bpy.data.images.new(f"{mat_name}_Metallic", width=rough_size, height=rough_size, alpha=False)
    img_met.colorspace_settings.name = "Non-Color"

    # Build target material on low_obj
    mat = bpy.data.materials.new(mat_name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    n_col = nt.nodes.new("ShaderNodeTexImage")
    n_col.image = img_col
    n_nrm = nt.nodes.new("ShaderNodeTexImage")
    n_nrm.image = img_nrm
    n_rgh = nt.nodes.new("ShaderNodeTexImage")
    n_rgh.image = img_rgh
    n_met = nt.nodes.new("ShaderNodeTexImage")
    n_met.image = img_met

    low_obj.data.materials.clear()
    low_obj.data.materials.append(mat)

    # Save high_obj original materials for swap-baking
    high_orig_mats = list(high_obj.data.materials)
    high_obj.hide_render = False
    high_obj.hide_viewport = False
    low_obj.hide_render = False
    low_obj.hide_viewport = False

    def _run_bake(bake_type: str, target_node: bpy.types.Node, margin: int = 16) -> None:
        for n in nt.nodes:
            n.select = False
        target_node.select = True
        nt.nodes.active = target_node
        bpy.ops.object.select_all(action="DESELECT")
        high_obj.select_set(True)
        low_obj.select_set(True)
        bpy.context.view_layer.objects.active = low_obj
        bpy.context.scene.render.bake.use_selected_to_active = True
        bpy.context.scene.render.bake.cage_extrusion = cage_extrusion
        bpy.context.scene.render.bake.max_ray_distance = max_ray_distance
        bpy.context.scene.render.bake.margin = margin
        bpy.context.scene.render.bake.margin_type = "EXTEND"
        bpy.context.scene.render.bake.use_clear = True
        bpy.ops.object.bake(type=bake_type)

    # 3a. Bake Tangent-Space Normal directly from high_obj's true geometry + normal map!
    _run_bake("NORMAL", n_nrm, margin=16)

    # 3b. Bake Base Color via Emission pass (100% lighting-free albedo transfer!)
    emit_col_mats = [_make_channel_emit_material(m, "basecolor") for m in high_orig_mats if m]
    high_obj.data.materials.clear()
    for m in emit_col_mats:
        high_obj.data.materials.append(m)
    _run_bake("EMIT", n_col, margin=16)

    # 3c. Bake Roughness via Emission pass
    emit_rgh_mats = [_make_channel_emit_material(m, "roughness") for m in high_orig_mats if m]
    high_obj.data.materials.clear()
    for m in emit_rgh_mats:
        high_obj.data.materials.append(m)
    _run_bake("EMIT", n_rgh, margin=12)

    # 3d. Bake Metallic via Emission pass
    emit_met_mats = [_make_channel_emit_material(m, "metallic") for m in high_orig_mats if m]
    high_obj.data.materials.clear()
    for m in emit_met_mats:
        high_obj.data.materials.append(m)
    _run_bake("EMIT", n_met, margin=12)

    # Restore high_obj materials and remove temporary emission bake materials
    high_obj.data.materials.clear()
    for m in high_orig_mats:
        high_obj.data.materials.append(m)
    for tmp_m in emit_col_mats + emit_rgh_mats + emit_met_mats:
        bpy.data.materials.remove(tmp_m)

    # 4. Calibrate Roughness floor & pack glTF MetallicRoughness (G=Roughness, B=Metallic) into ONE 1K image!
    r_buf = np.empty(rough_size * rough_size * 4, dtype=np.float32)
    img_rgh.pixels.foreach_get(r_buf)
    r_px = r_buf.reshape(rough_size, rough_size, 4)[:, :, 0]

    m_buf = np.empty(rough_size * rough_size * 4, dtype=np.float32)
    img_met.pixels.foreach_get(m_buf)
    m_px = m_buf.reshape(rough_size, rough_size, 4)[:, :, 0]

    orig_r_min = float(r_px.min())
    orig_r_med = float(np.median(r_px))
    cal_r = np.clip(min_roughness + r_px * (max_roughness - min_roughness), min_roughness, max_roughness)
    # Keep tiny metallic buckles sharp; clamp stray cloth noise below 0.08 to 0
    cal_m = np.where(m_px > 0.12, np.clip(m_px, 0.0, 1.0), 0.0)

    img_orm = bpy.data.images.new(f"{mat_name}_ORM", width=rough_size, height=rough_size, alpha=False)
    img_orm.colorspace_settings.name = "Non-Color"
    orm = np.ones((rough_size, rough_size, 4), dtype=np.float32)
    orm[:, :, 0] = 1.0       # R = AO (1.0 neutral)
    orm[:, :, 1] = cal_r     # G = Roughness
    orm[:, :, 2] = cal_m     # B = Metallic
    orm[:, :, 3] = 1.0
    img_orm.pixels.foreach_set(orm.reshape(-1))

    # Pack images compactly (JPEG for BaseColor -> ~500 KB, PNG for Normal & 1K ORM -> ~2-3 MB)
    col_bytes = _pack_image_compact(img_col, file_format="JPEG", jpeg_quality=92)
    nrm_bytes = _pack_image_compact(img_nrm, file_format="PNG")
    orm_bytes = _pack_image_compact(img_orm, file_format="PNG")

    # Clean up temporary un-needed bake images
    bpy.data.images.remove(img_rgh)
    bpy.data.images.remove(img_met)

    # Wire final clean glTF-native Principled BSDF graph
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    t_col = nt.nodes.new("ShaderNodeTexImage")
    t_col.image = img_col
    nt.links.new(t_col.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = img_orm
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = img_nrm
    nrm_map = nt.nodes.new("ShaderNodeNormalMap")
    nrm_map.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nrm_map.inputs["Color"])
    nt.links.new(nrm_map.outputs["Normal"], bsdf.inputs["Normal"])

    return {
        "baseColorSize": [tex_size, tex_size],
        "normalSize": [tex_size, tex_size],
        "ormSize": [rough_size, rough_size],
        "packedBytes": {"baseColorJpg": col_bytes, "normalPng": nrm_bytes, "ormPng": orm_bytes},
        "roughnessCalibrated": {
            "origMin": round(orig_r_min, 3),
            "origMedian": round(orig_r_med, 3),
            "newMin": round(float(cal_r.min()), 3),
            "newMedian": round(float(np.median(cal_r)), 3),
        },
    }


# ---------------------------------------------------------------------------
# Solidify, Texture Calibration (non-bake fallback), Alignment & Layer Conform
# ---------------------------------------------------------------------------

def solidify_with_lining(
    obj: bpy.types.Object,
    thickness_m: float = 0.0024,
    lining_darken: float = 0.52,
) -> dict:
    """Give a clean single-sided open garment shell uniform inward thickness and darkened interior lining.

    Uses EXTRUDE mode with `use_even_offset=False` and `thickness_clamp=1.0` so acute folds and
    thin lacing never shoot miter spikes, and preserves outward normals without flipping open tubes.
    """
    bpy.context.view_layer.objects.active = obj
    bm_chk = bmesh.new()
    bm_chk.from_mesh(obj.data)
    bm_chk.faces.ensure_lookup_table()
    bm_chk.normal_update()
    if len(bm_chk.faces) > 0:
        center = sum((f.calc_center_median() for f in bm_chk.faces), Vector((0.0, 0.0, 0.0))) / len(bm_chk.faces)
        if sum((f.calc_center_median() - center).dot(f.normal) for f in bm_chk.faces) < 0.0:
            bmesh.ops.reverse_faces(bm_chk, faces=bm_chk.faces)
            bm_chk.to_mesh(obj.data)
    bm_chk.free()
    obj.data.update()

    if len(obj.data.materials) == 0:
        obj.data.materials.append(bpy.data.materials.new("GarmentOuter"))
    outer_mat = obj.data.materials[0]
    lining_mat = outer_mat.copy()
    lining_mat.name = f"{outer_mat.name}_Lining"
    nt = lining_mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is not None:
        bc_in = bsdf.inputs["Base Color"]
        if bc_in.is_linked:
            src_sock = bc_in.links[0].from_socket
            nt.links.remove(bc_in.links[0])
            hsv = nt.nodes.new("ShaderNodeHueSaturation")
            hsv.inputs["Value"].default_value = lining_darken
            hsv.inputs["Saturation"].default_value = 0.85
            nt.links.new(src_sock, hsv.inputs["Color"])
            nt.links.new(hsv.outputs["Color"], bc_in)
        else:
            c = bc_in.default_value
            bc_in.default_value = (c[0] * lining_darken, c[1] * lining_darken, c[2] * lining_darken, 1.0)
        r_in = bsdf.inputs["Roughness"]
        for lk in list(r_in.links):
            nt.links.remove(lk)
        r_in.default_value = 0.92
    obj.data.materials.append(lining_mat)

    mod = obj.modifiers.new("GarmentSolidify", "SOLIDIFY")
    mod.solidify_mode = "EXTRUDE"
    mod.use_even_offset = False
    mod.thickness = thickness_m
    mod.thickness_clamp = 1.0
    mod.offset = -1.0
    mod.use_rim = True
    mod.use_rim_only = False
    mod.material_offset = 1
    mod.material_offset_rim = 0
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00003, edges=bm.edges)
    bm.faces.ensure_lookup_table()
    bm.normal_update()
    outer_faces = [f for f in bm.faces if f.material_index == 0]
    if outer_faces:
        center = sum((f.calc_center_median() for f in outer_faces), Vector((0.0, 0.0, 0.0))) / len(outer_faces)
        if sum((f.calc_center_median() - center).dot(f.normal) for f in outer_faces) < 0.0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(verbose=False)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.update()
    obj.data.calc_loop_triangles()
    quads = sum(1 for p in obj.data.polygons if len(p.vertices) == 4)
    return {
        "thicknessMm": round(thickness_m * 1000.0, 2),
        "afterSolidifyFaces": len(obj.data.polygons),
        "afterSolidifyQuads": quads,
        "afterSolidifyTris": len(obj.data.loop_triangles),
        "materials": [m.name for m in obj.data.materials if m],
    }


def calibrate_materials_and_textures(
    obj: bpy.types.Object,
    max_tex_edge: int = 2048,
    min_roughness: float = 0.45,
    max_roughness: float = 0.96,
    dehighlight_albedo: float = 0.0,
    metal_threshold: float = 0.25,
) -> dict:
    """Downscale oversized 4K maps to `max_tex_edge`, clamp roughness & stray metallic noise, and pack compactly."""
    resized = {}
    roughness_adjusted = []
    metallic_cleaned = []
    albedo_dehighlighted = []
    seen_imgs = set()
    to_pack: list[tuple[bpy.types.Image, bool]] = []

    for mat in obj.data.materials:
        if not mat or not mat.node_tree:
            continue
        nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)

        for node in nt.nodes:
            if node.type == "TEX_IMAGE" and node.image and node.image.name not in seen_imgs:
                im = node.image
                seen_imgs.add(im.name)
                w, h = im.size[0], im.size[1]
                # ORM/roughness stays crisp at 1024; BaseColor & Normal stay at max_tex_edge (2048)
                is_color = im.colorspace_settings.name == "sRGB"
                is_orm = (not is_color) and any(
                    lk.to_node.type in ("SEPARATE_COLOR", "BSDF_PRINCIPLED")
                    and lk.to_socket.name in ("Color", "Roughness", "Metallic")
                    for lk in node.outputs["Color"].links
                )
                target_edge = min(1024, max_tex_edge) if is_orm else max_tex_edge
                if max(w, h) > target_edge:
                    scale = target_edge / float(max(w, h))
                    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
                    im.scale(nw, nh)
                    resized[im.name] = {"from": [w, h], "to": [nw, nh]}
                # Optional albedo highlight suppression: removes baked-in white specular streaks from matte wool/cloth
                if is_color and dehighlight_albedo > 0.05:
                    cw, ch_i = im.size[0], im.size[1]
                    cbuf = np.empty(cw * ch_i * 4, dtype=np.float32)
                    im.pixels.foreach_get(cbuf)
                    cpx = cbuf.reshape(ch_i, cw, 4)
                    rgb = cpx[:, :, :3]
                    lum = 0.2126 * rgb[:, :, 0] + 0.7152 * rgb[:, :, 1] + 0.0722 * rgb[:, :, 2]
                    knee = float(dehighlight_albedo)
                    # Compress baked-in cloth/leather specular streaks & stray white pin-specks (lum > knee)
                    mask = lum > knee
                    if mask.any():
                        target_lum = knee + (lum - knee) * 0.24
                        ratio = np.where(mask, target_lum / np.maximum(lum, 1e-5), 1.0)
                        cpx[:, :, 0] = np.clip(rgb[:, :, 0] * ratio, 0.0, 1.0)
                        cpx[:, :, 1] = np.clip(rgb[:, :, 1] * ratio, 0.0, 1.0)
                        cpx[:, :, 2] = np.clip(rgb[:, :, 2] * ratio, 0.0, 1.0)
                        im.pixels.foreach_set(cpx.reshape(-1))
                        im.update()
                        albedo_dehighlighted.append({
                            "image": im.name,
                            "knee": knee,
                            "compressedPct": round(float(mask.mean() * 100.0), 2),
                        })
                to_pack.append((im, is_color))

        if bsdf is not None:
            # Lower specular IOR level from glossy plastic 0.50 to grounded matte cloth/leather 0.24
            spec_in = bsdf.inputs.get("Specular IOR Level")
            if spec_in is not None and not spec_in.is_linked:
                spec_in.default_value = 0.24
        if bsdf is not None and min_roughness > 0.0:
            r_in = bsdf.inputs["Roughness"]
            if r_in.is_linked:
                src_node = r_in.links[0].from_node
                tex_node = None
                if src_node.type == "TEX_IMAGE":
                    tex_node = src_node
                elif src_node.type == "SEPARATE_COLOR" and src_node.inputs["Color"].is_linked:
                    cand = src_node.inputs["Color"].links[0].from_node
                    if cand.type == "TEX_IMAGE":
                        tex_node = cand
                if tex_node and tex_node.image:
                    im = tex_node.image
                    w, h = im.size[0], im.size[1]
                    buf = np.empty(w * h * 4, dtype=np.float32)
                    im.pixels.foreach_get(buf)
                    px = buf.reshape(h, w, 4)
                    changed = False
                    ch = 1
                    orig_r = px[:, :, ch].copy()
                    orig_min = float(orig_r.min())
                    orig_med = float(np.median(orig_r))
                    is_orm_sep = src_node.type == "SEPARATE_COLOR"
                    b_ch = px[:, :, 2].copy() if is_orm_sep else np.zeros_like(orig_r)
                    # Preserve genuine bronze/iron metal hardware with crisp satin-metal roughness while keeping
                    # cloth/leather strictly matte and zero-metallic; decoupled from albedo highlight suppression.
                    metal_thresh = float(metal_threshold)
                    is_metal = is_orm_sep & (b_ch >= metal_thresh)
                    if orig_min < min_roughness:
                        mapped_cloth = min_roughness + orig_r * (max_roughness - min_roughness)
                        mapped_metal = np.clip(orig_r, 0.26, 0.38)
                        mapped = np.where(is_metal, mapped_metal, mapped_cloth)
                        if not is_orm_sep:
                            px[:, :, 0] = mapped
                            px[:, :, 1] = mapped
                            px[:, :, 2] = mapped
                        else:
                            px[:, :, 1] = mapped
                        changed = True
                        roughness_adjusted.append({
                            "image": im.name,
                            "origMin": round(orig_min, 3),
                            "origMedian": round(orig_med, 3),
                            "newMin": round(float(mapped.min()), 3),
                            "newMedian": round(float(np.median(mapped)), 3),
                            "metalHardwarePct": round(float(is_metal.mean() * 100.0), 2),
                        })
                    if is_orm_sep:
                        noisy = (b_ch > 0.01) & (~is_metal)
                        if noisy.any() or is_metal.any():
                            pct = float(noisy.mean() * 100.0)
                            px[:, :, 2] = np.where(is_metal, np.maximum(b_ch, 0.85), 0.0)
                            changed = True
                            metallic_cleaned.append({"image": im.name, "clampedNoisePct": round(pct, 2)})
                    if changed:
                        im.pixels.foreach_set(px.reshape(-1))
                        im.update()

    # Compact packing AFTER pixel calibration so adjusted ORM/BaseColor bytes are what get embedded in GLB
    for im, is_color in to_pack:
        _pack_image_compact(im, file_format="JPEG" if is_color else "PNG", jpeg_quality=92)

    return {
        "resizedTextures": resized,
        "roughnessCalibrated": roughness_adjusted,
        "metallicNoiseClamped": metallic_cleaned,
        "albedoDehighlighted": albedo_dehighlighted,
    }


def align_to_mannequin_scale(
    obj: bpy.types.Object,
    target_height_m: float,
    top_z_m: float,
    y_offset_m: float = 0.0,
    rotate_z_deg: float = 0.0,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
) -> dict:
    """Scale to `target_height_m` (with optional smooth X/Y grading), align top to `top_z_m`, center X=0."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    if abs(rotate_z_deg) > 1e-3:
        obj.rotation_mode = "XYZ"
        obj.rotation_euler.z = math.radians(rotate_z_deg)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=False)

    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    low = coords.min(axis=0)
    high = coords.max(axis=0)
    cur_h = float(high[2] - low[2])
    scale = target_height_m / max(1e-4, cur_h)
    cx = 0.5 * float(low[0] + high[0])
    cy = 0.5 * float(low[1] + high[1])

    for v in obj.data.vertices:
        v.co.x = (v.co.x - cx) * scale * scale_x
        v.co.y = (v.co.y - cy) * scale * scale_y + y_offset_m
        v.co.z = top_z_m - (float(high[2]) - v.co.z) * scale
    obj.data.update()

    new_coords = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    nlow = new_coords.min(axis=0)
    nhigh = new_coords.max(axis=0)
    return {
        "scaleFactor": round(scale, 5),
        "scaleXY": [scale_x, scale_y],
        "boundsMin": [round(float(x), 4) for x in nlow],
        "boundsMax": [round(float(x), 4) for x in nhigh],
        "sizeM": [round(float(nhigh[i] - nlow[i]), 4) for i in range(3)],
    }


def _interp_profile(z_val: float, zs: np.ndarray, vals: np.ndarray) -> float:
    return float(np.interp(z_val, zs, vals))


def conform_over_underlayer(
    obj: bpy.types.Object,
    underlayer_paths: list[Path] | Path,
    clearance_mm: float = 5.0,
    max_push_mm: float = 48.0,
    smooth_passes: int = 8,
    conform_axis: str = "torso",
    exclude_underlayer_x: float = 0.0,
    min_conform_z: float = -10.0,
    apose_cloak_lift: bool = False,
) -> dict:
    """Smoothly grade an outer garment over real body/underlayers while RIGIDLY preserving wall thickness.

    Supports:
      - `torso`: single torso column; automatically excludes underlayer sleeve triangles wrapped around
        the target body's arm bones (without clipping wide bellies/hips on heavy builds), or accepts an
        explicit `exclude_underlayer_x` override when unrigged.
      - `torso_and_arms`: torso column + 3D bone-proximity sleeve tubes with smooth axial shoulder
        feathering (so wide hips/bellies on heavy builds are never misclassified as sleeves).
      - `trousers`: pelvis column + exact curved per-Z left/right leg centerlines sampled from the underlayer.
      - `boots`: left/right boot shafts above `min_conform_z`, leaving soles/heels/toes 100% rigid.
      - `cloak`: full-length low-frequency drape preserving vertical pleats; pass `apose_cloak_lift=True`
        only when generating a static A-pose preview over abducted arms.
    """
    paths = [underlayer_paths] if isinstance(underlayer_paths, Path) else list(underlayer_paths)
    ul_imported: list[bpy.types.Object] = []
    for up in paths:
        ul_imported.extend(_import_model_rest(up))
    ul_arm_bones = _extract_arm_bones(ul_imported)
    ul_meshes = [o for o in ul_imported if o.type == "MESH" and not _is_importer_helper(o)]
    if not ul_meshes:
        for o in ul_imported:
            bpy.data.objects.remove(o, do_unlink=True)
        return {"ok": False, "reason": "no underlayer mesh"}

    deps = bpy.context.evaluated_depsgraph_get()
    ul_verts: list[tuple[float, float, float]] = []
    ul_tris: list[tuple[int, int, int]] = []
    excluded_sleeve_tris = 0
    v_off = 0
    for uo in ul_meshes:
        ev = uo.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = ev.matrix_world
        local_pts = []
        for v in me.vertices:
            p = mw @ v.co
            local_pts.append((p.x, p.y, p.z))
            ul_verts.append((p.x, p.y, p.z))
        for lt in me.loop_triangles:
            i0, i1, i2 = lt.vertices[0], lt.vertices[1], lt.vertices[2]
            cx_t = (local_pts[i0][0] + local_pts[i1][0] + local_pts[i2][0]) / 3.0
            if exclude_underlayer_x > 0.01:
                if abs(cx_t) > exclude_underlayer_x:
                    excluded_sleeve_tris += 1
                    continue
            elif conform_axis == "torso" and len(ul_arm_bones) == 2:
                cy_t = (local_pts[i0][1] + local_pts[i1][1] + local_pts[i2][1]) / 3.0
                cz_t = (local_pts[i0][2] + local_pts[i1][2] + local_pts[i2][2]) / 3.0
                side_t = 1.0 if cx_t >= 0.0 else -1.0
                p_sh_t, p_el_t, p_wr_t = ul_arm_bones[side_t]
                _, dist_arm_t, s_arm_t, arm_len_t, _ = _point_to_arm_chain(
                    Vector((cx_t, cy_t, cz_t)), p_sh_t, p_el_t, p_wr_t, ext_wrist=1.25
                )
                if (
                    s_arm_t > 0.14 * arm_len_t
                    and dist_arm_t < 0.24 * arm_len_t
                    and abs(cx_t) > abs(p_sh_t.x) + 0.03 * arm_len_t
                ):
                    excluded_sleeve_tris += 1
                    continue
            ul_tris.append((i0 + v_off, i1 + v_off, i2 + v_off))
        v_off += len(me.vertices)
        ev.to_mesh_clear()

    bvh = BVHTree.FromPolygons(ul_verts, ul_tris)
    ul_arr = np.array(ul_verts, dtype=np.float64)
    for o in ul_imported:
        bpy.data.objects.remove(o, do_unlink=True)

    clearance_m = clearance_mm / 1000.0
    if conform_axis == "cloak":
        max_push_m = min(max_push_mm, 340.0) / 1000.0 if max_push_mm > 0 else 0.300
        smooth_passes = max(smooth_passes, 26)
    elif conform_axis == "trousers":
        max_push_m = min(max_push_mm, 42.0) / 1000.0
        smooth_passes = max(smooth_passes, 14)
    elif conform_axis == "boots":
        max_push_m = min(max_push_mm, 22.0) / 1000.0
        smooth_passes = max(smooth_passes, 20)
    else:
        max_push_m = max_push_mm / 1000.0

    if not obj.matrix_world.is_identity:
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    z_min, z_max = float(coords[:, 2].min()), float(coords[:, 2].max())
    z_span = max(0.05, z_max - z_min)

    # Opt-in static A-pose cloak lift: dynamically computes side lift from actual arm bone height vs hem
    # (0.0 when arms hang low or capelet already clears the arms; off by default so animated Idle/Walk keeps full side drape).
    applied_cloak_lift = 0.0
    if conform_axis == "cloak" and apose_cloak_lift and len(ul_arm_bones) == 2:
        sh_z = 0.5 * (ul_arm_bones[-1.0][0].z + ul_arm_bones[1.0][0].z)
        sh_y = 0.5 * (ul_arm_bones[-1.0][0].y + ul_arm_bones[1.0][0].y)
        arm_clear_z = max(ul_arm_bones[-1.0][1].z, ul_arm_bones[1.0][1].z) + clearance_m + 0.04 * z_span
        if sh_z > z_min + 0.05 and arm_clear_z > z_min:
            lift_frac = max(0.0, min(0.55, (arm_clear_z - z_min) / (sh_z - z_min)))
            applied_cloak_lift = lift_frac
            if lift_frac > 0.01:
                min_r_xy = 0.06 * z_span
                for v in bm.verts:
                    if v.co.z >= sh_z:
                        continue
                    r_xy = math.hypot(v.co.x, v.co.y - sh_y)
                    if r_xy < min_r_xy:
                        continue
                    cos_x = abs(v.co.x) / r_xy
                    w_side = cos_x ** 2.1
                    t_drop = 1.0 - _smoothstep(z_min, sh_z, v.co.z)
                    scale_z = 1.0 - lift_frac * w_side
                    v.co.z = sh_z - (sh_z - v.co.z) * scale_z
                    tuck = 1.0 - (0.25 * lift_frac) * w_side * t_drop
                    v.co.x *= tuck
                coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
                z_min, z_max = float(coords[:, 2].min()), float(coords[:, 2].max())
                z_span = max(0.05, z_max - z_min)

    ul_z_min = float(ul_arr[:, 2].min())
    ul_z_max = float(ul_arr[:, 2].max())
    ul_h = max(0.30, ul_z_max - ul_z_min)
    # Ground-referenced stature proxy (works equally well when underlayer is a full body OR a shirt/vest without legs)
    stature_ref = max(0.50, ul_z_max, z_max)
    max_xy_rad = float(max(
        np.linalg.norm(coords[:, :2], axis=1).max(),
        np.linalg.norm(ul_arr[:, :2], axis=1).max(),
    ))

    # Fallback torso-to-arm seam X when no armature exists (rigged bodies use 3D bone-segment proximity instead)
    if len(ul_arm_bones) == 2:
        arm_seam_x = 0.5 * (abs(ul_arm_bones[-1.0][0].x) + abs(ul_arm_bones[1.0][0].x)) + 0.04 * stature_ref
    else:
        arm_seam_x = max(0.13 * stature_ref, 0.35 * float(coords[:, 0].max() - coords[:, 0].min()))
    torso_x_band = max(0.12 * stature_ref, arm_seam_x - 0.02 * stature_ref)

    # Precompute exact anatomical leg centerlines (cx(z), cy(z)) and torso cy(z) directly from the real body/underlayer
    z_grid = np.linspace(max(0.02 * stature_ref, z_min), z_max, 24)
    z_sl_tol = max(0.015, 0.018 * stature_ref)
    leg_x_sep = 0.008 * stature_ref
    leg_fallback_x = 0.065 * stature_ref
    torso_cy_grid = np.full(len(z_grid), float(np.median(coords[:, 1])), dtype=np.float64)
    lleg_cx_grid = np.full(len(z_grid), -leg_fallback_x, dtype=np.float64)
    lleg_cy_grid = np.full(len(z_grid), 0.0, dtype=np.float64)
    rleg_cx_grid = np.full(len(z_grid), leg_fallback_x, dtype=np.float64)
    rleg_cy_grid = np.full(len(z_grid), 0.0, dtype=np.float64)
    for zi, zg in enumerate(z_grid):
        sl_t = ul_arr[(np.abs(ul_arr[:, 2] - zg) < z_sl_tol) & (np.abs(ul_arr[:, 0]) < torso_x_band)]
        if len(sl_t) >= 8:
            torso_cy_grid[zi] = 0.5 * (sl_t[:, 1].min() + sl_t[:, 1].max())
        sl_l = ul_arr[(np.abs(ul_arr[:, 2] - zg) < z_sl_tol) & (ul_arr[:, 0] < -leg_x_sep)]
        if len(sl_l) >= 8:
            lleg_cx_grid[zi] = 0.5 * (sl_l[:, 0].min() + sl_l[:, 0].max())
            lleg_cy_grid[zi] = 0.5 * (sl_l[:, 1].min() + sl_l[:, 1].max())
        sl_r = ul_arr[(np.abs(ul_arr[:, 2] - zg) < z_sl_tol) & (ul_arr[:, 0] > leg_x_sep)]
        if len(sl_r) >= 8:
            rleg_cx_grid[zi] = 0.5 * (sl_r[:, 0].min() + sl_r[:, 0].max())
            rleg_cy_grid[zi] = 0.5 * (sl_r[:, 1].min() + sl_r[:, 1].max())

    # Precompute stature-relative arm centerlines (cy(x), cz(x)) for `torso_and_arms` fallback when no armature exists
    x_arm_start = max(0.10 * stature_ref, arm_seam_x - 0.035 * stature_ref)
    x_arm_end = max(x_arm_start + 0.18 * stature_ref, float(np.abs(ul_arr[:, 0]).max()))
    x_arm_grid = np.linspace(x_arm_start, x_arm_end, 16)
    z_arm_lo = max(ul_z_min + 0.25 * ul_h, 0.42 * stature_ref)
    z_arm_hi = max(z_arm_lo + 0.15, ul_z_max)
    z_arm_mid = 0.5 * (z_arm_lo + z_arm_hi)
    larm_cy = np.zeros(len(x_arm_grid), dtype=np.float64)
    larm_cz = np.full(len(x_arm_grid), z_arm_mid, dtype=np.float64)
    rarm_cy = np.zeros(len(x_arm_grid), dtype=np.float64)
    rarm_cz = np.full(len(x_arm_grid), z_arm_mid, dtype=np.float64)
    if conform_axis == "torso_and_arms" and len(ul_arm_bones) < 2:
        for xi, xg in enumerate(x_arm_grid):
            s_r = ul_arr[(np.abs(ul_arr[:, 0] - (-xg)) < z_sl_tol) & (ul_arr[:, 2] > z_arm_lo) & (ul_arr[:, 2] < z_arm_hi)]
            if len(s_r) >= 6:
                rarm_cy[xi] = 0.5 * (s_r[:, 1].min() + s_r[:, 1].max())
                rarm_cz[xi] = 0.5 * (s_r[:, 2].min() + s_r[:, 2].max())
            elif xi > 0:
                rarm_cy[xi], rarm_cz[xi] = rarm_cy[xi - 1], rarm_cz[xi - 1]
            s_l = ul_arr[(np.abs(ul_arr[:, 0] - xg) < z_sl_tol) & (ul_arr[:, 2] > z_arm_lo) & (ul_arr[:, 2] < z_arm_hi)]
            if len(s_l) >= 6:
                larm_cy[xi] = 0.5 * (s_l[:, 1].min() + s_l[:, 1].max())
                larm_cz[xi] = 0.5 * (s_l[:, 2].min() + s_l[:, 2].max())
            elif xi > 0:
                larm_cy[xi], larm_cz[xi] = larm_cy[xi - 1], larm_cz[xi - 1]

    def _region_frame(
        x: float, y: float, z: float
    ) -> tuple[int, tuple[float, float, float], tuple[float, float, float], float, float, float]:
        """Return (region_id, axis_point, radial_unit_dir, r_v, param_along_axis_0_1, seam_weight)."""
        if conform_axis == "boots":
            if x < 0.0:
                ax = _interp_profile(z, z_grid, lleg_cx_grid)
                ay = _interp_profile(z, z_grid, lleg_cy_grid)
                reg = 1
            else:
                ax = _interp_profile(z, z_grid, rleg_cx_grid)
                ay = _interp_profile(z, z_grid, rleg_cy_grid)
                reg = 2
            dx, dy = x - ax, y - ay
            r = math.hypot(dx, dy)
            u = (dx / r, dy / r, 0.0) if r > 1e-4 else (1.0, 0.0, 0.0)
            return reg, (ax, ay, z), u, r, (z - z_min) / z_span, 1.0

        if conform_axis == "trousers" and z < z_min + 0.72 * z_span:
            if x < 0.0:
                ax = _interp_profile(z, z_grid, lleg_cx_grid)
                ay = _interp_profile(z, z_grid, lleg_cy_grid)
                reg = 1
            else:
                ax = _interp_profile(z, z_grid, rleg_cx_grid)
                ay = _interp_profile(z, z_grid, rleg_cy_grid)
                reg = 2
            dx, dy = x - ax, y - ay
            r = math.hypot(dx, dy)
            u = (dx / r, dy / r, 0.0) if r > 1e-4 else (1.0, 0.0, 0.0)
            return reg, (ax, ay, z), u, r, (z - z_min) / z_span, 1.0

        seam_w = 1.0
        if conform_axis == "torso_and_arms":
            side = -1.0 if x < 0.0 else 1.0
            if side in ul_arm_bones:
                p_sh, p_el, p_wr = ul_arm_bones[side]
                q, dist_arm, s_arm, arm_len, axis_dir = _point_to_arm_chain(
                    Vector((x, y, z)), p_sh, p_el, p_wr, ext_wrist=1.25
                )
                # 3D bone-proximity sleeve test: keeps wide bellies/hips on heavy builds inside torso region 0!
                if (
                    s_arm > 0.08 * arm_len
                    and dist_arm < 0.30 * arm_len
                    and abs(x) > abs(p_sh.x) + 0.02 * arm_len
                ):
                    reg = 3 if x < 0.0 else 4
                    rad = Vector((x, y, z)) - q
                    rad = rad - axis_dir * rad.dot(axis_dir)
                    r = rad.length
                    u_vec = rad / r if r > 1e-4 else Vector((0.0, 0.0, 1.0))
                    seg_t = max(0.0, min(1.0, s_arm / max(1e-4, arm_len)))
                    seam_w = _smoothstep(0.08 * arm_len, 0.20 * arm_len, s_arm)
                    return reg, (q.x, q.y, q.z), (u_vec.x, u_vec.y, u_vec.z), r, seg_t, seam_w
                if dist_arm < 0.34 * arm_len and abs(x) > abs(p_sh.x):
                    near_sh = _smoothstep(0.02 * arm_len, 0.12 * arm_len, s_arm)
                    near_tube = 1.0 - _smoothstep(0.22 * arm_len, 0.34 * arm_len, dist_arm)
                    seam_w = max(0.0, 1.0 - near_sh * near_tube)
            elif abs(x) >= arm_seam_x and z > z_arm_lo:
                reg = 3 if x < 0.0 else 4
                ax_abs = abs(x)
                if x < 0.0:
                    ay = _interp_profile(ax_abs, x_arm_grid, rarm_cy)
                    az = _interp_profile(ax_abs, x_arm_grid, rarm_cz)
                else:
                    ay = _interp_profile(ax_abs, x_arm_grid, larm_cy)
                    az = _interp_profile(ax_abs, x_arm_grid, larm_cz)
                dy, dz = y - ay, z - az
                r = math.hypot(dy, dz)
                u = (0.0, dy / r, dz / r) if r > 1e-4 else (0.0, 1.0, 0.0)
                p_t = max(0.0, min(1.0, (ax_abs - arm_seam_x) / max(0.20, x_arm_end - arm_seam_x)))
                seam_w = _smoothstep(arm_seam_x, arm_seam_x + 0.03 * ul_h, ax_abs)
                return reg, (x, ay, az), u, r, p_t, seam_w
            elif z > z_arm_lo and abs(x) > arm_seam_x - 0.035 * ul_h:
                seam_w = 1.0 - _smoothstep(arm_seam_x - 0.035 * ul_h, arm_seam_x, abs(x))

        ax = 0.0
        ay = _interp_profile(z, z_grid, torso_cy_grid)
        dx, dy = x - ax, y - ay
        r = math.hypot(dx, dy)
        u = (dx / r, dy / r, 0.0) if r > 1e-4 else (1.0, 0.0, 0.0)
        return 0, (ax, ay, z), u, r, (z - z_min) / z_span, seam_w

    # Smooth grid + continuous bilinear lookup guarantees double-walled garments move in lockstep (zero wall crossings)
    n_th = 48
    n_z = 32
    grids_need: dict[int, np.ndarray] = {}
    v_meta: list[tuple[int, float, float, float, float, float, float, float]] = []
    initial_pen = 0

    def _probe_need(reg: int, apt: tuple[float, float, float], u: tuple[float, float, float], r_val: float) -> tuple[float, bool]:
        probe_r = max(0.20, 0.42 * max_xy_rad) if reg in (1, 2, 3, 4) else max(0.55, 1.35 * max_xy_rad + 0.15)
        # Keep two-leg rays inside their own half-space so inner-thigh rays never originate inside the opposite leg
        if reg == 1 and u[0] > 0.05:
            probe_r = min(probe_r, max(0.025, (-apt[0] - 0.002) / u[0]))
        elif reg == 2 and u[0] < -0.05:
            probe_r = min(probe_r, max(0.025, (apt[0] - 0.002) / (-u[0])))
        u_vec = Vector(u)
        hit_loc, _, _, _ = bvh.ray_cast(Vector(apt) + u_vec * probe_r, -u_vec, max(0.01, probe_r - 0.008))
        if hit_loc is None:
            return 0.0, False
        r_ul = (hit_loc - Vector(apt)).dot(u_vec)
        max_gap_m = 0.260 if conform_axis == "cloak" else (0.075 if reg in (1, 2, 3, 4) else 0.065)
        if r_ul <= 0.0 or r_ul - r_val > max_gap_m:
            return 0.0, False
        need = (r_ul + clearance_m) - r_val
        if need <= 0.0:
            return 0.0, False
        return min(max_push_m, need), r_val < r_ul

    for v in bm.verts:
        reg, apt, u, r_v, p_t, seam_w = _region_frame(v.co.x, v.co.y, v.co.z)
        th = math.atan2(u[2], u[1]) if reg in (3, 4) else math.atan2(u[1], u[0])
        f_th = (((th + math.pi) / (2.0 * math.pi)) * n_th) % n_th
        f_z = max(0.0, min(float(n_z - 1), p_t * (n_z - 1)))
        bi_th = int(f_th) % n_th
        bi_z = max(0, min(n_z - 1, int(round(f_z))))
        v_meta.append((reg, f_th, f_z, u[0], u[1], u[2], v.co.z, seam_w))

        if reg not in grids_need:
            grids_need[reg] = np.zeros((n_th, n_z), dtype=np.float64)

        if v.co.z < min_conform_z or r_v < 0.012 or v.co.z < ul_z_min - 0.02 or v.co.z > ul_z_max + 0.02:
            continue

        need, is_pen = _probe_need(reg, apt, u, r_v)
        if is_pen:
            initial_pen += 1
        if need > grids_need[reg][bi_th, bi_z]:
            grids_need[reg][bi_th, bi_z] = need

    # Also sample triangle centroids so long flat faces never chord-cut across curved shins/arms/ribs
    bm.faces.ensure_lookup_table()
    for f in bm.faces:
        fc = f.calc_center_median()
        if fc.z < min_conform_z or fc.z < ul_z_min - 0.02 or fc.z > ul_z_max + 0.02:
            continue
        reg, apt, u, r_f, p_t, _ = _region_frame(fc.x, fc.y, fc.z)
        if reg not in grids_need or r_f < 0.012:
            continue
        th = math.atan2(u[2], u[1]) if reg in (3, 4) else math.atan2(u[1], u[0])
        bi_th = int(((th + math.pi) / (2.0 * math.pi)) * n_th) % n_th
        bi_z = max(0, min(n_z - 1, int(round(p_t * (n_z - 1)))))
        need, _ = _probe_need(reg, apt, u, r_f)
        if need > grids_need[reg][bi_th, bi_z]:
            grids_need[reg][bi_th, bi_z] = need

    # Smooth each region's (theta, z) push field smoothly (periodic in theta, clamped in Z)
    # ALWAYS preserve `np.maximum(base_req, ...)` on every pass so smoothing NEVER erodes required clearance!
    for reg, g in grids_need.items():
        base_req = g.copy()
        cur = g.copy()
        for _ in range(smooth_passes):
            p_th_l = np.roll(cur, 1, axis=0)
            p_th_r = np.roll(cur, -1, axis=0)
            p_z_d = np.pad(cur[:, :-1], ((0, 0), (1, 0)), mode="edge")
            p_z_u = np.pad(cur[:, 1:], ((0, 0), (0, 1)), mode="edge")
            avg = 0.25 * (p_th_l + p_th_r + p_z_d + p_z_u)
            cur = np.maximum(base_req, 0.35 * cur + 0.65 * avg)
        grids_need[reg] = cur

    def _sample_bilinear(g: np.ndarray, f_th: float, f_z: float) -> float:
        i0 = int(math.floor(f_th)) % n_th
        i1 = (i0 + 1) % n_th
        wt = f_th - math.floor(f_th)
        j0 = max(0, min(n_z - 1, int(math.floor(f_z))))
        j1 = max(0, min(n_z - 1, j0 + 1))
        wz = max(0.0, min(1.0, f_z - j0))
        v0 = (1.0 - wt) * g[i0, j0] + wt * g[i1, j0]
        v1 = (1.0 - wt) * g[i0, j1] + wt * g[i1, j1]
        return float((1.0 - wz) * v0 + wz * v1)

    boot_feather = max(0.025, 0.12 * z_span)
    moved_verts = 0
    max_moved_mm = 0.0
    for i, v in enumerate(bm.verts):
        reg, f_th, f_z, ux, uy, uz, vz, seam_w = v_meta[i]
        if vz < min_conform_z:
            continue
        shift = _sample_bilinear(grids_need[reg], f_th, f_z) * seam_w
        if conform_axis == "boots" and vz < min_conform_z + boot_feather:
            shift *= _smoothstep(min_conform_z, min_conform_z + boot_feather, vz)
        if shift > 1e-5:
            new_x = v.co.x + ux * shift
            # On trousers legs, never let radial push cross x=0 into the opposite leg (keeps clean 8 mm inner-thigh separation!)
            if conform_axis == "trousers" and reg == 1:
                new_x = min(new_x, -0.004)
            elif conform_axis == "trousers" and reg == 2:
                new_x = max(new_x, 0.004)
            v.co.x = new_x
            v.co.y += uy * shift
            v.co.z += uz * shift
            moved_verts += 1
            max_moved_mm = max(max_moved_mm, shift * 1000.0)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {
        "ok": True,
        "underlayers": [p.name for p in paths],
        "conformAxis": conform_axis,
        "excludeUnderlayerX": exclude_underlayer_x,
        "excludedSleeveTris": excluded_sleeve_tris,
        "aposeCloakLift": round(applied_cloak_lift, 3),
        "clearanceMm": clearance_mm,
        "initialPenetratingVerts": initial_pen,
        "adjustedVerts": moved_verts,
        "maxDisplacementMm": round(max_moved_mm, 2),
    }


def _apply_boot_tuck(
    obj: bpy.types.Object,
    tuck_below_z: float,
    tuck_scale: float,
    ankle_x: float = 0.0,
) -> dict:
    """Smoothly taper lower trouser cuffs below `tuck_below_z` around each leg's measured `(cx, cy)` axis."""
    coords_t = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    z_lo, z_hi = float(coords_t[:, 2].min()), float(coords_t[:, 2].max())
    ramp_h = max(0.04, min(0.12, 0.10 * (z_hi - z_lo)))
    centers: dict[float, tuple[float, float]] = {}
    for side in (-1.0, 1.0):
        sl = coords_t[(coords_t[:, 2] < tuck_below_z) & ((coords_t[:, 0] * side) > 0.0)]
        if len(sl) >= 4:
            cx_s = side * ankle_x if ankle_x > 0.01 else float(np.median(sl[:, 0]))
            cy_s = float(np.median(sl[:, 1]))
        else:
            cx_s = side * (ankle_x if ankle_x > 0.01 else 0.12 * (z_hi - z_lo))
            cy_s = float(np.median(coords_t[:, 1]))
        centers[side] = (cx_s, cy_s)
    tucked = 0
    for v in obj.data.vertices:
        if v.co.z < tuck_below_z:
            side = -1.0 if v.co.x < 0.0 else 1.0
            ax, ay = centers[side]
            w = _smoothstep(0.0, ramp_h, tuck_below_z - v.co.z)
            sc = 1.0 - (1.0 - tuck_scale) * w
            v.co.x = ax + (v.co.x - ax) * sc
            v.co.y = ay + (v.co.y - ay) * sc
            tucked += 1
    obj.data.update()
    return {"belowZM": tuck_below_z, "scale": tuck_scale, "tuckedVerts": tucked}


def _export_sim_shell_glb(obj: bpy.types.Object, out_sim_shell: str) -> tuple[str, int]:
    """Export `obj` as a single-sided simulation/binding proxy GLB."""
    sim_path = external_output(out_sim_shell)
    sim_path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(sim_path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_image_format="AUTO",
    )
    return str(sim_path), sim_path.stat().st_size


# ---------------------------------------------------------------------------
# Main finishing pipeline
# ---------------------------------------------------------------------------

def run_finish(args) -> int:
    in_path = Path(args.input).expanduser().resolve()
    out_glb = external_output(args.out)
    out_glb.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    imported_in = _import_model_rest(in_path)
    meshes = [o for o in imported_in if o.type == "MESH" and not _is_importer_helper(o)]
    if not meshes:
        raise RuntimeError(f"No mesh found in {in_path}")
    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = meshes[0]
    obj.name = args.name or out_glb.stem

    retopo_mode = getattr(args, "retopo", "decimate")
    cone_deg = getattr(args, "cone_deg", 52.0)
    voxel_mm = getattr(args, "voxel_mm", 3.2)
    conform_over = getattr(args, "conform_over", "")
    conform_paths = [Path(p.strip()).expanduser().resolve() for p in conform_over.split(",") if p.strip()]
    clearance_mm = getattr(args, "clearance_mm", 5.0)
    conform_axis = getattr(args, "conform_axis", "torso")
    mirror_pair_x = getattr(args, "mirror_pair_spacing_x", 0.0)
    ankle_x = getattr(args, "ankle_center_x", 0.0)
    tuck_below_z = getattr(args, "tuck_below_z", 0.0)
    tuck_scale = getattr(args, "tuck_scale", 0.76)
    keep_openings = getattr(args, "keep_openings", 4)
    strip_inner_lips = getattr(args, "strip_inner_lips", False)
    dehighlight_albedo = getattr(args, "dehighlight_albedo", 0.0)
    metal_threshold = getattr(args, "metal_threshold", 0.25)
    scale_x = getattr(args, "scale_x", 1.0)
    scale_y = getattr(args, "scale_y", 1.0)
    pre_thicken_mm = getattr(args, "pre_thicken_mm", 0.0)
    exclude_underlayer_x = getattr(args, "exclude_underlayer_x", 0.0)
    max_push_mm = getattr(args, "max_push_mm", 55.0)
    min_conform_z = getattr(args, "min_conform_z", -10.0)
    post_pair_conform = getattr(args, "post_pair_conform", False)
    align_limbs_body = getattr(args, "align_limbs_body", "")
    align_limbs_mode = getattr(args, "align_limbs_mode", "")
    sleeve_wrist_scale = getattr(args, "sleeve_wrist_scale", 0.0)
    apose_cloak_lift = getattr(args, "apose_cloak_lift", False)

    log: dict = {
        "input": str(in_path),
        "hollowMode": args.hollow_mode,
        "retopoMode": retopo_mode,
    }

    # 1. Scale & align to real-world landmarks first so mm thresholds are physically accurate
    log["alignment"] = align_to_mannequin_scale(
        obj,
        target_height_m=args.height,
        top_z_m=args.top_z,
        y_offset_m=args.y_offset,
        rotate_z_deg=args.rotate_deg,
        scale_x=scale_x,
        scale_y=scale_y,
    )

    # Optional smooth lower-leg stance alignment for trousers so ankle tubes center cleanly over mannequin ankles/boots
    if ankle_x > 0.01:
        coords_a = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
        z_lo, z_hi = float(coords_a[:, 2].min()), float(coords_a[:, 2].max())
        z_crotch = z_lo + 0.72 * (z_hi - z_lo)
        # Measure current mean |X| of each ankle cuff (bottom 12% of trouser height)
        bot_mask = coords_a[:, 2] < (z_lo + 0.12 * (z_hi - z_lo))
        cur_ankle_x = float(np.median(np.abs(coords_a[bot_mask, 0]))) if bot_mask.any() else ankle_x
        delta_x = ankle_x - cur_ankle_x
        if abs(delta_x) > 0.002:
            for v in obj.data.vertices:
                if v.co.z < z_crotch:
                    t = max(0.0, min(1.0, (z_crotch - v.co.z) / max(0.05, z_crotch - z_lo)))
                    # Smoothstep ramp from 0 at crotch to 1 at ankle cuff (preserves crotch & hip width 100%)
                    w = t * t * (3.0 - 2.0 * t)
                    sgn = -1.0 if v.co.x < 0.0 else 1.0
                    v.co.x += sgn * delta_x * w
            obj.data.update()
            log["stanceAlign"] = {
                "fromAnkleXM": round(cur_ankle_x, 4),
                "toAnkleXM": round(ankle_x, 4),
                "deltaXM": round(delta_x, 4),
            }

    # Keep an untouched high-res duplicate for Shrinkwrap + Cycles OptiX High-to-Low 2K PBR Baking!
    high_obj = None
    if retopo_mode == "quad":
        high_obj = obj.copy()
        high_obj.data = obj.data.copy()
        high_obj.name = f"{obj.name}_HighMaster"
        bpy.context.scene.collection.objects.link(high_obj)

    # 2. Hollowing, retopology, and optional Cycles 2K PBR bake
    if args.hollow_mode == "outer-shell":
        log["outerShell"] = extract_outer_shell_by_visibility(
            obj,
            escape_threshold=args.escape_threshold,
            cone_deg=cone_deg,
            num_rays=16,
            keep_openings=keep_openings,
            strip_inner_torso_lips=strip_inner_lips,
        )

        # Keep clean dense outer shell as reference; solidify a high-res double-walled master with darkened lining
        outer_ref = None
        if retopo_mode == "quad":
            # Build clean, diaphragm-free, double-walled high-res master (outer cloth + darkened matte lining)
            outer_ref = obj.copy()
            outer_ref.data = obj.data.copy()
            outer_ref.name = f"{obj.name}_OuterSolidMaster"
            bpy.context.scene.collection.objects.link(outer_ref)
            solidify_with_lining(
                outer_ref,
                thickness_m=max(0.0040, args.thickness_mm / 1000.0),
                lining_darken=args.lining_darken,
            )

            # Export single-sided decimated UE5 sim shell from clean open `obj` before quad-solid replace
            if args.out_sim_shell:
                sim_obj = obj.copy()
                sim_obj.data = obj.data.copy()
                sim_obj.name = f"{obj.name}_SimShell"
                bpy.context.scene.collection.objects.link(sim_obj)
                decimate_preserving_uvs(sim_obj, target_tris=max(3000, args.target_tris // 2), is_closed=False)
                if conform_paths:
                    conform_over_underlayer(
                        sim_obj,
                        conform_paths,
                        clearance_mm=clearance_mm,
                        max_push_mm=max_push_mm,
                        conform_axis=conform_axis,
                        exclude_underlayer_x=exclude_underlayer_x,
                        min_conform_z=min_conform_z,
                        apose_cloak_lift=apose_cloak_lift,
                    )
                calibrate_materials_and_textures(
                    sim_obj, max_tex_edge=min(1024, args.max_texture),
                    min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                    metal_threshold=metal_threshold,
                )
                sim_path_s, sim_bytes = _export_sim_shell_glb(sim_obj, args.out_sim_shell)
                log["simShellOut"] = sim_path_s
                log["simShellBytes"] = sim_bytes
                bpy.data.objects.remove(sim_obj, do_unlink=True)

            # Retopologize the diaphragm-free closed master into 100% ALL-QUAD watertight mesh -> Shrinkwrap -> 2K PBR Bake!
            old_mesh = obj.data
            obj.data = outer_ref.data.copy()
            bpy.data.meshes.remove(old_mesh)
            target_quads = max(4000, args.target_tris // 2)
            qf = quad_retopo_closed_cavity(
                obj,
                target_quads=target_quads,
                voxel_size_m=max(0.0024, voxel_mm / 1000.0),
                shrinkwrap_target=outer_ref,
            )
            log["quadRetopo"] = qf
            if qf.get("ok"):
                log["bake"] = bake_pbr_from_master(
                    low_obj=obj,
                    high_obj=outer_ref,
                    tex_size=args.max_texture,
                    rough_size=min(1024, args.max_texture),
                    cage_extrusion=0.006,
                    max_ray_distance=0.016,
                    min_roughness=args.min_roughness,
                    max_roughness=args.max_roughness,
                    mat_name=f"{obj.name}_PBR",
                )
                if conform_paths:
                    log["layerConform"] = conform_over_underlayer(
                        obj,
                        conform_paths,
                        clearance_mm=clearance_mm,
                        max_push_mm=max_push_mm,
                        conform_axis=conform_axis,
                        exclude_underlayer_x=exclude_underlayer_x,
                        min_conform_z=min_conform_z,
                        apose_cloak_lift=apose_cloak_lift,
                    )
            else:
                log["decimate"] = decimate_preserving_uvs(obj, target_tris=args.target_tris, is_closed=True)
                log["materials"] = calibrate_materials_and_textures(
                    obj, max_tex_edge=args.max_texture,
                    min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                    metal_threshold=metal_threshold,
                )
                if conform_paths:
                    log["layerConform"] = conform_over_underlayer(
                        obj,
                        conform_paths,
                        clearance_mm=clearance_mm,
                        max_push_mm=max_push_mm,
                        conform_axis=conform_axis,
                        exclude_underlayer_x=exclude_underlayer_x,
                        min_conform_z=min_conform_z,
                        apose_cloak_lift=apose_cloak_lift,
                    )

            bpy.data.objects.remove(outer_ref, do_unlink=True)
        else:
            log["decimate"] = decimate_preserving_uvs(
                obj, target_tris=max(3000, args.target_tris // 2), is_closed=False, keep_openings=keep_openings
            )
            # Subdivide oversized spanning triangles before Solidify & conform so curved shins/arms never chord-cut!
            coords_e = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
            diag_e = float(np.linalg.norm(coords_e.max(axis=0) - coords_e.min(axis=0)))
            edge_lim = max(0.018, (0.022 if conform_axis == "trousers" else 0.030) * diag_e)
            log["longEdgeSplits"] = _subdivide_long_edges(obj, max_edge_m=edge_lim, passes=1)
            log["materials"] = calibrate_materials_and_textures(
                obj, max_tex_edge=args.max_texture,
                min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                dehighlight_albedo=dehighlight_albedo,
                metal_threshold=metal_threshold,
            )
            if align_limbs_body and align_limbs_mode:
                log["limbAlign"] = _align_limbs_to_body(
                    obj,
                    Path(align_limbs_body).expanduser().resolve(),
                    align_limbs_mode,
                    sleeve_wrist_scale=sleeve_wrist_scale,
                )
            if tuck_below_z > 0.01:
                log["bootTuck"] = _apply_boot_tuck(obj, tuck_below_z, tuck_scale, ankle_x=ankle_x)
            if conform_paths:
                log["layerConform"] = conform_over_underlayer(
                    obj,
                    conform_paths,
                    clearance_mm=clearance_mm,
                    max_push_mm=max_push_mm,
                    conform_axis=conform_axis,
                    exclude_underlayer_x=exclude_underlayer_x,
                    min_conform_z=min_conform_z,
                    apose_cloak_lift=apose_cloak_lift,
                )
            if args.out_sim_shell:
                sim_path_s, sim_bytes = _export_sim_shell_glb(obj, args.out_sim_shell)
                log["simShellOut"] = sim_path_s
                log["simShellBytes"] = sim_bytes
            log["solidify"] = solidify_with_lining(
                obj,
                thickness_m=args.thickness_mm / 1000.0,
                lining_darken=args.lining_darken,
            )

    elif args.hollow_mode == "preserve-cavity":
        if retopo_mode == "quad":
            target_quads = max(3500, args.target_tris // 2)
            qf = quad_retopo_closed_cavity(
                obj,
                target_quads=target_quads,
                voxel_size_m=voxel_mm / 1000.0,
                shrinkwrap_target=high_obj,
            )
            log["quadRetopo"] = qf
            if qf.get("ok"):
                log["bake"] = bake_pbr_from_master(
                    low_obj=obj,
                    high_obj=high_obj,
                    tex_size=args.max_texture,
                    rough_size=min(1024, args.max_texture),
                    min_roughness=args.min_roughness,
                    max_roughness=args.max_roughness,
                    mat_name=f"{obj.name}_PBR",
                )
            else:
                bm = bmesh.new()
                bm.from_mesh(obj.data)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                bm.to_mesh(obj.data)
                bm.free()
                log["decimate"] = decimate_preserving_uvs(obj, target_tris=args.target_tris, is_closed=True)
                log["materials"] = calibrate_materials_and_textures(
                    obj, max_tex_edge=args.max_texture,
                    min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                    metal_threshold=metal_threshold,
                )
        else:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            # Capture pristine raw Meshy outward face normals BEFORE welding/decimating so zero faces ever flip!
            bm.faces.ensure_lookup_table()
            bm.normal_update()
            donor_bvh = BVHTree.FromBMesh(bm)
            donor_normals = [f.normal.copy() for f in bm.faces]
            # Keep weld tolerance tight (0.15 mm) so UV seam duplicates join cleanly without welding across thin cuff walls
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
            vc_pre = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
            diag_pre = float(np.linalg.norm(vc_pre.max(axis=0) - vc_pre.min(axis=0))) if len(vc_pre) else 1.0
            # Pre-seal raw Meshy pinholes/seam slits on closed double-walled garments BEFORE Decimate!
            pre_filled = _close_micro_pinholes(
                bm, max_loop_verts=128, max_perimeter_m=max(0.04, min(0.24, 0.18 * diag_pre)), keep_largest_loops=0
            )
            bm.normal_update()
            # Optional pre-decimate wall thickening along outward/inward vertex normals: separates thin double-walled
            # cloth folds (e.g. 2 mm -> 5 mm) so Collapse Decimate can NEVER poke inner walls through outer walls!
            if pre_thicken_mm > 0.05:
                shift_m = pre_thicken_mm / 1000.0
                for v in bm.verts:
                    if v.normal.length > 1e-6:
                        v.co += v.normal * shift_m
                log["preThickenMm"] = pre_thicken_mm
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
            log["preSealPinholes"] = pre_filled
            log["decimate"] = decimate_preserving_uvs(obj, target_tris=args.target_tris, is_closed=True, keep_openings=0)
            log["normalsRestored"] = _restore_normals_from_donor(obj, donor_bvh, donor_normals)
            del donor_bvh, donor_normals
            log["materials"] = calibrate_materials_and_textures(
                obj, max_tex_edge=args.max_texture,
                min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                dehighlight_albedo=dehighlight_albedo,
                metal_threshold=metal_threshold,
            )
            for p in obj.data.polygons:
                p.use_smooth = True

        if align_limbs_body and align_limbs_mode:
            log["limbAlign"] = _align_limbs_to_body(
                obj,
                Path(align_limbs_body).expanduser().resolve(),
                align_limbs_mode,
                sleeve_wrist_scale=sleeve_wrist_scale,
            )

        if tuck_below_z > 0.01:
            log["bootTuck"] = _apply_boot_tuck(obj, tuck_below_z, tuck_scale, ankle_x=ankle_x)

        if conform_paths and not post_pair_conform:
            log["layerConform"] = conform_over_underlayer(
                obj,
                conform_paths,
                clearance_mm=clearance_mm,
                max_push_mm=max_push_mm,
                conform_axis=conform_axis,
                exclude_underlayer_x=exclude_underlayer_x,
                min_conform_z=min_conform_z,
                apose_cloak_lift=apose_cloak_lift,
            )
    else:
        raise ValueError(f"Unknown hollow mode: {args.hollow_mode}")

    # Optional mirrored left+right pair assembly (for single-authored footwear like trail boots!)
    if mirror_pair_x > 0.001:
        half_x = 0.5 * mirror_pair_x
        # Place original boot at +half_x (wearer's left foot = +X when facing -Y, buckle on outer +X lateral side!)
        left_obj = obj
        for v in left_obj.data.vertices:
            v.co.x += half_x
        left_obj.data.update()

        right_obj = left_obj.copy()
        right_obj.data = left_obj.data.copy()
        right_obj.name = f"{left_obj.name}_Right"
        bpy.context.scene.collection.objects.link(right_obj)
        bm_r = bmesh.new()
        bm_r.from_mesh(right_obj.data)
        for v in bm_r.verts:
            v.co.x = -v.co.x
        bmesh.ops.reverse_faces(bm_r, faces=bm_r.faces)
        bm_r.to_mesh(right_obj.data)
        bm_r.free()
        right_obj.data.validate(verbose=False)
        right_obj.data.update()

        bpy.ops.object.select_all(action="DESELECT")
        left_obj.select_set(True)
        right_obj.select_set(True)
        bpy.context.view_layer.objects.active = left_obj
        bpy.ops.object.join()
        obj = left_obj
        obj.data.calc_loop_triangles()
        log["mirrorPair"] = {"spacingXM": round(mirror_pair_x, 4), "finalTris": len(obj.data.loop_triangles)}
        if conform_paths and post_pair_conform:
            log["postPairConform"] = conform_over_underlayer(
                obj,
                conform_paths,
                clearance_mm=clearance_mm,
                max_push_mm=max_push_mm,
                conform_axis=conform_axis,
                exclude_underlayer_x=exclude_underlayer_x,
                min_conform_z=min_conform_z,
                apose_cloak_lift=apose_cloak_lift,
            )

    # Support single-sided simulation proxy export in `preserve-cavity` mode too (e.g. Chaos Cloth proxy driving
    # a thick double-walled cloak/tunic render mesh without inner/outer cloth layer self-collision).
    if args.out_sim_shell and args.hollow_mode == "preserve-cavity":
        sim_obj = obj.copy()
        sim_obj.data = obj.data.copy()
        sim_obj.name = f"{obj.name}_SimShell"
        bpy.context.scene.collection.objects.link(sim_obj)
        extract_outer_shell_by_visibility(
            sim_obj,
            escape_threshold=args.escape_threshold,
            cone_deg=cone_deg,
            num_rays=16,
            keep_openings=keep_openings,
            strip_inner_torso_lips=strip_inner_lips,
        )
        decimate_preserving_uvs(
            sim_obj, target_tris=max(3000, args.target_tris // 2), is_closed=False, keep_openings=keep_openings
        )
        sim_path_s, sim_bytes = _export_sim_shell_glb(sim_obj, args.out_sim_shell)
        log["simShellOut"] = sim_path_s
        log["simShellBytes"] = sim_bytes
        bpy.data.objects.remove(sim_obj, do_unlink=True)

    # Remove temporary high-res master before saving .blend / exporting
    if high_obj is not None:
        bpy.data.objects.remove(high_obj, do_unlink=True)
    # Purge orphan high-res datablocks so .blend stays compact
    bpy.ops.outliner.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)

    # 3. Export GLB + optional UE5-ready FBX + optional editable .blend
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(out_glb),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
    )
    log["outGlb"] = str(out_glb)
    log["outGlbBytes"] = out_glb.stat().st_size

    if args.out_fbx:
        fbx_path = external_output(args.out_fbx)
        fbx_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.export_scene.fbx(
            filepath=str(fbx_path),
            use_selection=True,
            apply_scale_options="FBX_SCALE_ALL",
            path_mode="COPY",
            embed_textures=True,
            mesh_smooth_type="FACE",
        )
        log["outFbx"] = str(fbx_path)

    if args.out_blend:
        blend_path = external_output(args.out_blend)
        blend_path.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
        log["outBlend"] = str(blend_path)

    receipt_path = out_glb.with_suffix(".finish-log.json")
    receipt_path.write_text(json.dumps(log, indent=2) + "\n")
    print(json.dumps(log, indent=2))
    return 0
