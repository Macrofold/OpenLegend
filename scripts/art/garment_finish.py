"""Repeatable garment hollowing, quad retopology, Cycles 2K PBR baking, thickening, and layer conforming.

Runs inside Blender 5.2+ (invoked by `scripts/art/garment-tool.py finish`).
Preserves visual fidelity to the high-resolution Meshy/sculpt master while solving:
  1. Normalized provider scale -> calibrated real-world garment dimensions aligned to mannequin landmarks
  2. Internal blind diaphragms in deep tubes (sleeves/legs) -> conical outward-normal visibility extraction
     + strict manifold rim trimming + QuadriFlow open-shell retopology + Cycles OptiX High-to-Low 2K PBR bake
     + uniform inward Solidify with darkened matte interior lining (zero inner-wall poke-through!)
  3. Dense raw triangle soup (700k-1.3M tris) -> 100% ALL-QUAD game/animation-ready topology (~6k-9k quads)
     with clean ~12-island Smart UV layout (eliminating Meshy's 800-fragment UV shatter)
  4. Oversized 4K textures & plastic leather gloss -> compact 2K BaseColor (JPEG) + 2K Normal (PNG) + 1K Roughness
     with calibrated matte/satin roughness floor (~3-6 MB GLBs instead of ~14 MB)
  5. Modular multi-layer clearance -> optional smooth Laplacian-falloff conform over an underlayer garment
  6. Dual output: thickened render mesh (.glb + .fbx + .blend) + optional ALL-QUAD single-sided sim shell (.glb)
"""
from __future__ import annotations

import json
import math
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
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
        # Remove surviving folded inner-hem wall ribbons whose face normals point sharply inward toward torso axis
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
        cx = float(np.median(coords[:, 0]))
        cy = float(np.median(coords[:, 1]))
        z_hi = float(coords[:, 2].max())
        inward_faces = []
        for f in bm.faces:
            c = f.calc_center_median()
            if abs(c.x - cx) < 0.23 and c.z < z_hi - 0.14:
                rad = Vector((c.x - cx, c.y - cy, 0.0))
                if rad.length > 0.04 and rad.normalized().dot(Vector((f.normal.x, f.normal.y, 0.0))) < -0.35:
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
            bm, max_loop_verts=256, max_perimeter_m=0.42, keep_largest_loops=keep_openings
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


def decimate_preserving_uvs(
    obj: bpy.types.Object,
    target_tris: int,
    is_closed: bool = False,
    keep_openings: int = 4,
) -> dict:
    """Fallback UV-preserving Collapse Decimate when quad retopo is disabled or cannot run."""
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
    mod.delimit = {"UV"}
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.dissolve_degenerate(bm, dist=0.00015, edges=bm.edges)
    # Seal all post-decimation pinholes/slits while respecting genuine openings (0 for closed double-walled)
    pinholes_filled = 0
    for _ in range(3):
        f_cnt = _close_micro_pinholes(
            bm,
            max_loop_verts=96 if is_closed else 128,
            max_perimeter_m=0.20 if is_closed else 0.42,
            keep_largest_loops=0 if is_closed else keep_openings,
        )
        pinholes_filled += f_cnt
        if f_cnt == 0:
            break
    if is_closed:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.validate(verbose=False)
    obj.data.update()
    obj.data.calc_loop_triangles()
    return {
        "beforeTris": before_tris,
        "afterTris": len(obj.data.loop_triangles),
        "ratio": round(ratio, 5),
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
        img.save_render(str(tmp_path), scene=scene) if False else None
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

    # Restore high_obj materials
    high_obj.data.materials.clear()
    for m in high_orig_mats:
        high_obj.data.materials.append(m)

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
    bmesh.ops.dissolve_degenerate(bm, dist=0.0001, edges=bm.edges)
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
                    # Only compress mid-bright cloth specular-bake streaks (knee < lum < 0.72), keeping bright eyelets intact
                    mask = (lum > knee) & (lum < 0.72)
                    if mask.any():
                        target_lum = knee + (lum - knee) * 0.28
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
                    orig_min = float(px[:, :, ch].min())
                    orig_med = float(np.median(px[:, :, ch]))
                    if orig_min < min_roughness:
                        mapped = min_roughness + px[:, :, ch] * (max_roughness - min_roughness)
                        if src_node.type == "TEX_IMAGE":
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
                        })
                    # On glTF ORM maps (G=Roughness, B=Metallic), zero out stray non-metal cloth specular noise (< 0.55)
                    # while keeping genuine bronze/iron hardware (>= 0.55) cleanly metallic.
                    if src_node.type == "SEPARATE_COLOR":
                        b_ch = px[:, :, 2]
                        noisy = (b_ch > 0.01) & (b_ch < 0.55)
                        if noisy.any():
                            pct = float(noisy.mean() * 100.0)
                            px[:, :, 2] = np.where(b_ch >= 0.55, b_ch, 0.0)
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
) -> dict:
    """Scale uniformly to `target_height_m`, align top collar/waist to `top_z_m`, center X=0."""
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
        v.co.x = (v.co.x - cx) * scale
        v.co.y = (v.co.y - cy) * scale + y_offset_m
        v.co.z = top_z_m - (float(high[2]) - v.co.z) * scale
    obj.data.update()

    new_coords = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
    nlow = new_coords.min(axis=0)
    nhigh = new_coords.max(axis=0)
    return {
        "scaleFactor": round(scale, 5),
        "boundsMin": [round(float(x), 4) for x in nlow],
        "boundsMax": [round(float(x), 4) for x in nhigh],
        "sizeM": [round(float(nhigh[i] - nlow[i]), 4) for i in range(3)],
    }


def conform_over_underlayer(
    obj: bpy.types.Object,
    underlayer_paths: list[Path] | Path,
    clearance_mm: float = 5.0,
    max_push_mm: float = 48.0,
    smooth_passes: int = 6,
    conform_axis: str = "torso",
) -> dict:
    """Smoothly grade an outer garment over one or more underlayers/mannequin while RIGIDLY preserving wall thickness."""
    paths = [underlayer_paths] if isinstance(underlayer_paths, Path) else list(underlayer_paths)
    before_objs = set(bpy.context.scene.objects)
    for up in paths:
        bpy.ops.import_scene.gltf(filepath=str(up))
    ul_meshes = [o for o in bpy.context.scene.objects if o not in before_objs and o.type == "MESH"]
    if not ul_meshes:
        return {"ok": False, "reason": "no underlayer mesh"}

    deps = bpy.context.evaluated_depsgraph_get()
    ul_verts: list[tuple[float, float, float]] = []
    ul_tris: list[tuple[int, int, int]] = []
    v_off = 0
    for uo in ul_meshes:
        ev = uo.evaluated_get(deps)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        mw = ev.matrix_world
        for v in me.vertices:
            p = mw @ v.co
            ul_verts.append((p.x, p.y, p.z))
        for lt in me.loop_triangles:
            ul_tris.append((lt.vertices[0] + v_off, lt.vertices[1] + v_off, lt.vertices[2] + v_off))
        v_off += len(me.vertices)
        ev.to_mesh_clear()

    bvh = BVHTree.FromPolygons(ul_verts, ul_tris)
    for o in list(set(bpy.context.scene.objects) - before_objs):
        bpy.data.objects.remove(o, do_unlink=True)

    clearance_m = clearance_mm / 1000.0
    max_push_m = (180.0 if conform_axis == "cloak" else max(75.0, max_push_mm)) / 1000.0
    if conform_axis == "cloak":
        smooth_passes = max(smooth_passes, 10)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    coords = np.array([[v.co.x, v.co.y, v.co.z] for v in bm.verts], dtype=np.float64)
    z_min, z_max = float(coords[:, 2].min()), float(coords[:, 2].max())
    z_span = max(0.05, z_max - z_min)
    ul_z_min = min(p[2] for p in ul_verts)
    ul_z_max = max(p[2] for p in ul_verts)

    # Determine tube regions: single torso column OR pelvis + left/right legs for trousers
    def _region_center(x: float, y: float, z: float) -> tuple[int, float, float]:
        if conform_axis == "trousers" and z < z_min + 0.72 * z_span:
            # Below crotch: split cleanly into left leg (region 1) and right leg (region 2) aligned to leg axis
            if x < 0.0:
                return 1, -0.118, float(np.median(coords[:, 1]))
            return 2, 0.118, float(np.median(coords[:, 1]))
        return 0, float(np.median(coords[:, 0])), float(np.median(coords[:, 1]))

    n_th, n_z = 72, 48
    # Track per-region (theta, z) innermost garment radius and outermost underlayer hit radius
    grids_need: dict[int, np.ndarray] = {}
    v_meta: list[tuple[int, int, int, float, float, float]] = []
    initial_pen = 0

    for i, v in enumerate(bm.verts):
        reg, ax, ay = _region_center(v.co.x, v.co.y, v.co.z)
        dx, dy = v.co.x - ax, v.co.y - ay
        r_v = math.hypot(dx, dy)
        th = math.atan2(dy, dx)
        bi_th = int(((th + math.pi) / (2.0 * math.pi)) * n_th) % n_th
        bi_z = max(0, min(n_z - 1, int(((v.co.z - z_min) / z_span) * n_z)))
        ux, uy = (dx / r_v, dy / r_v) if r_v > 1e-4 else (1.0, 0.0)
        v_meta.append((reg, bi_th, bi_z, ux, uy, r_v))

        if reg not in grids_need:
            grids_need[reg] = np.zeros((n_th, n_z), dtype=np.float64)

        if r_v < 0.015 or v.co.z < ul_z_min - 0.02 or v.co.z > ul_z_max + 0.02:
            continue

        # Cast strictly inward from just outside max garment radius toward tube centerline (ax, ay, z)
        probe_r = 0.36 if reg > 0 else 0.75
        r_dir = Vector((ux, uy, 0.0))
        ray_orig = Vector((ax + ux * probe_r, ay + uy * probe_r, v.co.z))
        hit_loc, _, _, _ = bvh.ray_cast(ray_orig, -r_dir, probe_r - 0.01)
        if hit_loc is None:
            continue
        r_ul = math.hypot(hit_loc.x - ax, hit_loc.y - ay)
        # Skip hits on distant appendages (e.g. tunic sleeves when conforming a sleeveless vest),
        # unless `conform_axis == "cloak"` where the capelet must drape smoothly over abducted sleeves too!
        max_gap_m = 0.260 if conform_axis == "cloak" else 0.085
        if r_ul - r_v > max_gap_m:
            continue
        need = (r_ul + clearance_m) - r_v
        if need > 0.0:
            if r_v < r_ul:
                initial_pen += 1
            need = min(max_push_m, need)
            if need > grids_need[reg][bi_th, bi_z]:
                grids_need[reg][bi_th, bi_z] = need

    # Smooth each region's (theta, z) push field smoothly (periodic in theta, clamped in Z)
    # Using max-preserving relaxation so quilted ribs stay smooth AND zero inner vertices relax back into clip!
    for reg, g in grids_need.items():
        base_req = g.copy()
        cur = g.copy()
        for _ in range(smooth_passes):
            p_th_l = np.roll(cur, 1, axis=0)
            p_th_r = np.roll(cur, -1, axis=0)
            p_z_d = np.pad(cur[:, :-1], ((0, 0), (1, 0)), mode="edge")
            p_z_u = np.pad(cur[:, 1:], ((0, 0), (0, 1)), mode="edge")
            avg = 0.25 * (p_th_l + p_th_r + p_z_d + p_z_u)
            cur = np.maximum(base_req, 0.40 * cur + 0.60 * avg)
        # One final gentle feather pass
        p_th_l = np.roll(cur, 1, axis=0)
        p_th_r = np.roll(cur, -1, axis=0)
        p_z_d = np.pad(cur[:, :-1], ((0, 0), (1, 0)), mode="edge")
        p_z_u = np.pad(cur[:, 1:], ((0, 0), (0, 1)), mode="edge")
        grids_need[reg] = 0.55 * cur + 0.45 * 0.25 * (p_th_l + p_th_r + p_z_d + p_z_u)

    moved_verts = 0
    max_moved_mm = 0.0
    for i, v in enumerate(bm.verts):
        reg, bi_th, bi_z, ux, uy, _ = v_meta[i]
        shift = float(grids_need[reg][bi_th, bi_z])
        if shift > 1e-5:
            v.co.x += ux * shift
            v.co.y += uy * shift
            moved_verts += 1
            max_moved_mm = max(max_moved_mm, shift * 1000.0)

    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()
    return {
        "ok": True,
        "underlayers": [p.name for p in paths],
        "conformAxis": conform_axis,
        "clearanceMm": clearance_mm,
        "initialPenetratingVerts": initial_pen,
        "adjustedVerts": moved_verts,
        "maxDisplacementMm": round(max_moved_mm, 2),
    }


# ---------------------------------------------------------------------------
# Main finishing pipeline
# ---------------------------------------------------------------------------

def run_finish(args) -> int:
    in_path = Path(args.input).expanduser().resolve()
    out_glb = external_output(args.out)
    out_glb.parent.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(in_path))
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    if not meshes:
        raise RuntimeError(f"No mesh found in {in_path}")
    if len(meshes) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for m in meshes:
            m.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.join()
    obj = [o for o in bpy.context.scene.objects if o.type == "MESH"][0]
    obj.name = args.name or out_glb.stem

    retopo_mode = getattr(args, "retopo", "quad")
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

    log: dict = {
        "input": str(in_path),
        "hollowMode": args.hollow_mode,
        "retopoMode": retopo_mode,
    }

    # 1. Scale & align to real-world mannequin landmarks first so mm thresholds are physically accurate
    log["alignment"] = align_to_mannequin_scale(
        obj,
        target_height_m=args.height,
        top_z_m=args.top_z,
        y_offset_m=args.y_offset,
        rotate_z_deg=args.rotate_deg,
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
                if conform_over:
                    conform_over_underlayer(
                        sim_obj, Path(conform_over).expanduser().resolve(), clearance_mm=clearance_mm
                    )
                calibrate_materials_and_textures(
                    sim_obj, max_tex_edge=min(1024, args.max_texture),
                    min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                )
                sim_path = external_output(args.out_sim_shell)
                sim_path.parent.mkdir(parents=True, exist_ok=True)
                bpy.ops.object.select_all(action="DESELECT")
                sim_obj.select_set(True)
                bpy.context.view_layer.objects.active = sim_obj
                bpy.ops.export_scene.gltf(
                    filepath=str(sim_path),
                    export_format="GLB",
                    use_selection=True,
                    export_apply=True,
                    export_yup=True,
                    export_image_format="AUTO",
                )
                log["simShellOut"] = str(sim_path)
                log["simShellBytes"] = sim_path.stat().st_size
                bpy.data.objects.remove(sim_obj, do_unlink=True)

            # Retopologize the diaphragm-free closed master into 100% ALL-QUAD watertight mesh -> Shrinkwrap -> 2K PBR Bake!
            obj.data = outer_ref.data.copy()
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
                        obj, conform_paths, clearance_mm=clearance_mm, conform_axis=conform_axis
                    )
            else:
                log["decimate"] = decimate_preserving_uvs(obj, target_tris=args.target_tris, is_closed=True)
                log["materials"] = calibrate_materials_and_textures(
                    obj, max_tex_edge=args.max_texture,
                    min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                )
                if conform_paths:
                    log["layerConform"] = conform_over_underlayer(
                        obj, conform_paths, clearance_mm=clearance_mm, conform_axis=conform_axis
                    )

            bpy.data.objects.remove(outer_ref, do_unlink=True)
        else:
            log["decimate"] = decimate_preserving_uvs(
                obj, target_tris=max(3000, args.target_tris // 2), is_closed=False, keep_openings=keep_openings
            )
            # Subdivide oversized spanning triangles (>40mm) before Solidify so inward lining never pokes through
            log["longEdgeSplits"] = _subdivide_long_edges(obj, max_edge_m=0.040, passes=1)
            log["materials"] = calibrate_materials_and_textures(
                obj, max_tex_edge=args.max_texture,
                min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                dehighlight_albedo=dehighlight_albedo,
            )
            if tuck_below_z > 0.01:
                # Smoothly taper trouser lower legs below boot cuff height toward each leg centerline BEFORE mannequin conform
                # so cuffs stay smoothly tubular, fit cleanly inside hollow boots, AND never shrink inside the mannequin's shins!
                leg_cx = ankle_x if ankle_x > 0.01 else 0.120
                coords_t = np.array([[v.co.x, v.co.y, v.co.z] for v in obj.data.vertices], dtype=np.float64)
                low_mask = coords_t[:, 2] < tuck_below_z
                leg_cy = float(np.median(coords_t[low_mask, 1])) if low_mask.any() else 0.004
                for v in obj.data.vertices:
                    if v.co.z < tuck_below_z:
                        t = min(1.0, (tuck_below_z - v.co.z) / 0.10)
                        w = t * t * (3.0 - 2.0 * t)
                        sc = 1.0 - (1.0 - tuck_scale) * w
                        ax = -leg_cx if v.co.x < 0.0 else leg_cx
                        v.co.x = ax + (v.co.x - ax) * sc
                        v.co.y = leg_cy + (v.co.y - leg_cy) * sc + 0.006 * w
                obj.data.update()
                log["bootTuck"] = {"belowZM": tuck_below_z, "scale": tuck_scale}
            if conform_paths:
                log["layerConform"] = conform_over_underlayer(
                    obj, conform_paths, clearance_mm=clearance_mm, conform_axis=conform_axis
                )
            if args.out_sim_shell:
                sim_path = external_output(args.out_sim_shell)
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
                log["simShellOut"] = str(sim_path)
                log["simShellBytes"] = sim_path.stat().st_size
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
                )
        else:
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            # Keep weld tolerance tight (0.15 mm) so UV seam duplicates join cleanly without welding across thin cuff walls
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.00015)
            # Pre-seal every raw Meshy pinhole/seam slit on closed double-walled garments BEFORE Decimate!
            pre_filled = _close_micro_pinholes(bm, max_loop_verts=96, max_perimeter_m=0.20, keep_largest_loops=0)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()
            log["preSealPinholes"] = pre_filled
            log["decimate"] = decimate_preserving_uvs(obj, target_tris=args.target_tris, is_closed=True, keep_openings=0)
            log["materials"] = calibrate_materials_and_textures(
                obj, max_tex_edge=args.max_texture,
                min_roughness=args.min_roughness, max_roughness=args.max_roughness,
                dehighlight_albedo=dehighlight_albedo,
            )
            for p in obj.data.polygons:
                p.use_smooth = True

        if conform_paths:
            log["layerConform"] = conform_over_underlayer(
                obj, conform_paths, clearance_mm=clearance_mm, conform_axis=conform_axis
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
        log["mirrorPair"] = {"spacingXM": round(mirror_pair_x, 4), "finalTris": len(obj.data.polygons)}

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
