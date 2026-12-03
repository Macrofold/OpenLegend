#!/usr/bin/env python3
"""Contiguous UV chart auditor for OpenLegend UE5 garment and armor meshes.

Encoded learnings & invariants:
  - Rejects Smart UV micro-island confetti, out-of-bounds UV loops (`[-1e-3, 1.001]`), and sparse flat-cloth packing.
  - Supports per-material-slot UV audits (`per_material_slot=True`) for multi-material garments (e.g. linen + brass
    eyelets + waxed leather laces) and `mirrored_uv` / `mirrored_slots` for left/right symmetric boots/gloves/plates
    sharing one `[0, 1]` UV tile without halving resolution via non-uniform `0.5x` tile squashing.
"""
from __future__ import annotations

import bmesh


def check_contiguous_uv_charts(
    obj,
    *,
    max_islands: int = 32,
    min_fill: float = 0.70,
    mirrored_uv: bool = False,
    per_material_slot: bool = False,
    max_islands_by_slot: dict[int, int] | None = None,
    min_fill_by_slot: dict[int, float] | None = None,
    mirrored_slots: set[int] | None = None,
) -> dict:
    """Gate 1 UV confetti & fill probe: verify contiguous charts, 0 OOB loops, and honest fill per UV tile.

    Flat 2D cloth panels require `min_fill >= 0.70`. Curved 3D sculpted armor/boot shells use distortion-free
    unwraps (never non-uniformly stretched into squares), and mirrored L/R pairs share one UV tile cleanly.
    """
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv_lay = bm.loops.layers.uv.active
    if uv_lay is None:
        bm.free()
        raise ValueError(f'{obj.name} has no active UV layer.')
    bm.faces.index_update()

    def _audit_faces(faces_subset: list, max_isl: int, min_f: float, is_mirrored: bool) -> dict:
        face_set = {f.index for f in faces_subset}
        visited = set()
        islands = 0
        total_uv_area = 0.0
        oob_verts = 0
        for f in faces_subset:
            pts = [l[uv_lay].uv for l in f.loops]
            for p in pts:
                if p.x < -1e-3 or p.x > 1.001 or p.y < -1e-3 or p.y > 1.001:
                    oob_verts += 1
            for k in range(1, len(pts) - 1):
                a, b, c = pts[0], pts[k], pts[k + 1]
                total_uv_area += 0.5 * abs((b.x - a.x) * (c.y - a.y) - (c.x - a.x) * (b.y - a.y))
            if f.index in visited:
                continue
            islands += 1
            st = [f]
            visited.add(f.index)
            while st:
                cur = st.pop()
                c_uv = {l.vert.index: l[uv_lay].uv for l in cur.loops}
                for e in cur.edges:
                    if e.seam:
                        continue
                    v0, v1 = e.verts[0].index, e.verts[1].index
                    for nb in e.link_faces:
                        if nb.index in visited or nb.index not in face_set:
                            continue
                        n_uv = {l.vert.index: l[uv_lay].uv for l in nb.loops}
                        if v0 in n_uv and v1 in n_uv:
                            if (c_uv[v0] - n_uv[v0]).length < 1e-3 and (c_uv[v1] - n_uv[v1]).length < 1e-3:
                                visited.add(nb.index)
                                st.append(nb)
        fill = round(float(total_uv_area), 4)
        eff_fill = round(float(total_uv_area * (0.5 if is_mirrored else 1.0)), 4)
        passed = (islands <= max_isl) and (eff_fill >= min_f) and (eff_fill <= 1.005) and (oob_verts == 0)
        return {
            'islandCount': islands,
            'maxAllowedIslands': max_isl,
            'uvAreaFill': fill,
            'effectiveFill': eff_fill,
            'mirroredUv': is_mirrored,
            'minRequiredFill': min_f,
            'outOfBoundsLoops': oob_verts,
            'passed': passed,
        }

    if per_material_slot:
        by_slot: dict[int, list] = {}
        for f in bm.faces:
            by_slot.setdefault(int(f.material_index), []).append(f)
        slot_res: dict[str, dict] = {}
        for si in sorted(by_slot.keys()):
            m_isl = (max_islands_by_slot or {}).get(si, max_islands)
            m_fill = (min_fill_by_slot or {}).get(si, min_fill)
            is_mir = si in (mirrored_slots or set())
            slot_res[str(si)] = _audit_faces(by_slot[si], m_isl, m_fill, is_mir)
        bm.free()
        return {
            'perMaterialSlot': True,
            'slots': slot_res,
            'islandCount': sum(r['islandCount'] for r in slot_res.values()),
            'uvAreaFill': round(max((r['effectiveFill'] for r in slot_res.values()), default=0.0), 4),
            'effectiveFill': round(max((r['effectiveFill'] for r in slot_res.values()), default=0.0), 4),
            'outOfBoundsLoops': sum(r['outOfBoundsLoops'] for r in slot_res.values()),
            'passed': all(r['passed'] for r in slot_res.values()) if slot_res else False,
        }

    res = _audit_faces(list(bm.faces), max_islands, min_fill, mirrored_uv)
    bm.free()
    return res
