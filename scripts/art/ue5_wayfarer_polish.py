#!/usr/bin/env python3
"""Minimal Wayfarer (`g01`) cuff/vent edge fairing helper.

Encoded learnings & invariants (`docs/production-workflows/art-flows/wardrobe.md` §3.1 & `AGENTS.md`):
  - Carry 3D folds, collar seams, knee panels, boot creases, and cloak drape directly from the verified
    4K high-poly Meshy donors + two-sided surface-cage registration + real physical Blender Cloth simulation.
  - Zero synthetic `math.exp` Gaussian ridges, zero `4 px` numpy darkened seam rows, and zero face deletion
    that fragments UV islands.
"""
from __future__ import annotations

import bmesh
from mathutils import Vector


def strip_g01_inner_sleeve_lining(g01, jpos: dict[str, Vector]) -> int:
    """Fair sharp outlier spikes on `g01` wrist cuff (`u_fa > 0.84`) & hip vent rims while preserving all 46 UV islands."""
    sp_x = float(jpos['pelvis'].x)
    bm = bmesh.new()
    bm.from_mesh(g01.data)
    bm.normal_update()
    fixed = 0
    for _ in range(5):
        nxt = {}
        for v in bm.verts:
            if not v.link_edges:
                continue
            ax = abs(float(v.co.x) - sp_x)
            is_vent = float(v.co.z) < 1.15 and ax > 0.12
            is_cuff = False
            if ax > 0.28:
                sd = 'l' if float(v.co.x) >= sp_x else 'r'
                la, ha = jpos[f'lowerarm_{sd}'], jpos[f'hand_{sd}']
                s2 = ha - la
                is_cuff = float((v.co - la).dot(s2) / max(s2.length_squared, 1e-6)) > 0.84
            if is_vent or is_cuff:
                avg = sum((e.other_vert(v).co for e in v.link_edges), Vector()) / float(len(v.link_edges))
                if (v.co - avg).length > (0.0030 if is_cuff else 0.0045):
                    nxt[v] = v.co.lerp(avg, 0.55)
                    fixed += 1
        for v, co in nxt.items():
            v.co = co
    bm.normal_update()
    bm.to_mesh(g01.data)
    bm.free()
    g01.data.update()
    return fixed
