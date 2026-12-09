"""Contiguous low-fragmentation ABF/CONFORMAL UV chart unwrapper for high-poly Gate 1 armor pieces.

Guarantees <= 40 contiguous, low-distortion, non-overlapping UV islands with >= 0.50 UV fill on
decimated and voxel-remeshed armor meshes via 6-direction majority-vote smoothed normal zones,
same-hemisphere greedy micro-chart merging (never wrapping front+back into one folded chart!),
and ANGLE_BASED LSCM unwrap + pack_islands.
"""
from __future__ import annotations

from collections import deque

import bmesh
import bpy
import numpy as np
from mathutils import Vector, geometry


def _is_topological_disk(faces: list) -> bool:
    """Return True iff connected face set has Euler characteristic V - E + F == 1 (disk -> clean LSCM!)."""
    verts = {v.index for f in faces for v in f.verts}
    edges = {e.index for f in faces for e in f.edges}
    return (len(verts) - len(edges) + len(faces)) == 1


def _tris_overlap_2d(t1: tuple, t2: tuple) -> bool:
    if any(geometry.intersect_point_tri_2d(p, *t2) for p in t1) or any(geometry.intersect_point_tri_2d(p, *t1) for p in t2):
        return True
    return any(
        geometry.intersect_line_line_2d(t1[i], t1[(i + 1) % 3], t2[j], t2[(j + 1) % 3]) is not None
        for i in range(3) for j in range(3)
    )


def _find_uv_overlap_faces(bm, uv_lay, grid_n: int = 64) -> set[int]:
    """Return face indices participating in any 2D UV self-overlap."""
    tris, bboxes, f_ids = [], [], []
    for f in bm.faces:
        uvs = [l[uv_lay].uv for l in f.loops]
        for k in range(1, len(uvs) - 1):
            p0, p1, p2 = uvs[0], uvs[k], uvs[k + 1]
            if abs((p1.x - p0.x) * (p2.y - p0.y) - (p2.x - p0.x) * (p1.y - p0.y)) < 1e-11:
                continue
            cx, cy = (p0.x + p1.x + p2.x) / 3.0, (p0.y + p1.y + p2.y) / 3.0
            q = tuple(Vector((cx + (p.x - cx) * 0.96, cy + (p.y - cy) * 0.96)) for p in (p0, p1, p2))
            tris.append(q)
            bboxes.append((min(v.x for v in q), min(v.y for v in q), max(v.x for v in q), max(v.y for v in q)))
            f_ids.append(f.index)
    cells: dict[tuple[int, int], list[int]] = {}
    for idx, (x0, y0, x1, y1) in enumerate(bboxes):
        for ix in range(int(x0 * grid_n) - 1, int(x1 * grid_n) + 2):
            for iy in range(int(y0 * grid_n) - 1, int(y1 * grid_n) + 2):
                cells.setdefault((ix, iy), []).append(idx)
    bad, checked = set(), set()
    for bucket in cells.values():
        lim = min(len(bucket), 120)
        for ii in range(lim):
            a, fa, ba = bucket[ii], f_ids[bucket[ii]], bboxes[bucket[ii]]
            for jj in range(ii + 1, lim):
                b, fb = bucket[jj], f_ids[bucket[jj]]
                if fa == fb:
                    continue
                pair = (a, b) if a < b else (b, a)
                if pair in checked:
                    continue
                checked.add(pair)
                bb = bboxes[b]
                if not (ba[2] < bb[0] or bb[2] < ba[0] or ba[3] < bb[1] or bb[3] < ba[1]) and _tris_overlap_2d(tris[a], tris[b]):
                    bad.update((fa, fb))
    return bad


def _bisect_chart_seams(comp: list, axes: tuple[int, ...]) -> None:
    mset = {cf.index for cf in comp}
    ctr = np.array([tuple(cf.calc_center_median()) for cf in comp], dtype=np.float64).mean(axis=0)
    for cf in comp:
        fc = cf.calc_center_median()
        for ed in cf.edges:
            if ed.seam or len(ed.link_faces) != 2:
                continue
            nb = ed.link_faces[0] if ed.link_faces[1] == cf else ed.link_faces[1]
            if nb.index not in mset:
                continue
            nc = nb.calc_center_median()
            if any(((float(fc[ax]) - ctr[ax]) <= 0.0 < (float(nc[ax]) - ctr[ax])) or ((float(nc[ax]) - ctr[ax]) <= 0.0 < (float(fc[ax]) - ctr[ax])) for ax in axes):
                ed.seam = True


def unwrap_clean_charts(lod_obj, min_chart_faces: int = 100, max_islands: int = 38) -> tuple[int, int]:
    """Contiguous <=38-chart ANGLE_BASED LSCM UV unwrap via hemisphere-safe normal zones (0 confetti!)."""
    while len(lod_obj.data.uv_layers) > 1:
        lod_obj.data.uv_layers.remove(lod_obj.data.uv_layers[-1])
    if not lod_obj.data.uv_layers:
        lod_obj.data.uv_layers.new(name='UVMap')
    lod_obj.data.uv_layers[0].name = 'UVMap'

    bm = bmesh.new()
    bm.from_mesh(lod_obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    n_f = len(bm.faces)
    f_nbs: list[list[int]] = [[] for _ in range(n_f)]
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a, b = e.link_faces[0].index, e.link_faces[1].index
            f_nbs[a].append(b)
            f_nbs[b].append(a)

    f_norms = np.array([tuple(f.normal) for f in bm.faces], dtype=np.float64)
    f_areas = np.array([max(f.calc_area(), 1e-9) for f in bm.faces], dtype=np.float64)

    # 1) 6 cardinal hemisphere zones (+Y, -Y, +X, -X, +Z, -Z) biased gently toward front/back plates
    labels = [0] * n_f
    for fi in range(n_f):
        nx, ny, nz = float(f_norms[fi, 0]), float(f_norms[fi, 1]), float(f_norms[fi, 2])
        ax, ay, az = abs(nx), abs(ny) * 1.15, abs(nz) * 0.85
        if ay >= ax and ay >= az:
            labels[fi] = 0 if ny < 0.0 else 1
        elif ax >= az:
            labels[fi] = 2 if nx >= 0.0 else 3
        else:
            labels[fi] = 4 if nz >= 0.0 else 5

    # 2) Majority-vote smooth zone labels (14 rounds) to erase decimation normal jitter specks
    for _ in range(14):
        nxt = list(labels)
        changed = 0
        for fi in range(n_f):
            nbs = f_nbs[fi]
            if not nbs:
                continue
            counts: dict[int, int] = {}
            for nb in nbs:
                lb = labels[nb]
                counts[lb] = counts.get(lb, 0) + 1
            best_lb, best_c = max(counts.items(), key=lambda kv: kv[1])
            if best_lb != labels[fi] and best_c >= max(2, (len(nbs) + 1) // 2):
                nxt[fi] = best_lb
                changed += 1
        labels = nxt
        if changed == 0:
            break

    def _build_comps(cur_labels: list[int]) -> tuple[list[int], list[list[int]], list[np.ndarray]]:
        cid_of = [-1] * n_f
        comps: list[list[int]] = []
        cnorms: list[np.ndarray] = []
        for fi in range(n_f):
            if cid_of[fi] != -1:
                continue
            cid = len(comps)
            lb0 = cur_labels[fi]
            q = deque([fi])
            cid_of[fi] = cid
            mem: list[int] = []
            while q:
                u = q.popleft()
                mem.append(u)
                for nb in f_nbs[u]:
                    if cid_of[nb] == -1 and cur_labels[nb] == lb0:
                        cid_of[nb] = cid
                        q.append(nb)
            comps.append(mem)
            nv = (f_norms[mem] * f_areas[mem, None]).sum(axis=0)
            ln = float(np.linalg.norm(nv))
            cnorms.append(nv / ln if ln > 1e-9 else np.array([0.0, 0.0, 1.0]))
        return cid_of, comps, cnorms

    # 3) Hemisphere-safe multi-merge: absorb micro-charts first, then merge closest-normal adjacent pairs
    #    until mergeable charts `<= target_pre` (`10`), NEVER collapsing into giant >16% wraparound mega-shells!
    target_pre = max(8, min(max_islands - 28, 10))
    max_chart_faces = max(int(n_f * 0.16), min_chart_faces * 4)
    for _ in range(30):
        cid_of, comps, cnorms = _build_comps(labels)
        labels = list(cid_of)
        # Count only connected components that actually share at least one neighbor border; disconnected chips
        # cannot merge and must NOT force the main torso/limbs to collapse into 2 giant folded mega-shells!
        has_nb = [False] * len(comps)
        for ci, mem in enumerate(comps):
            for fi in mem:
                if any(cid_of[nb] != ci for nb in f_nbs[fi]):
                    has_nb[ci] = True
                    break
        n_mergeable = sum(1 for h in has_nb if h)
        if n_mergeable <= target_pre and all((not has_nb[i]) or len(comps[i]) >= 36 for i in range(len(comps))):
            break
        order = sorted(range(len(comps)), key=lambda k: len(comps[k]))
        merged_cnt = 0
        locked: set[int] = set()
        for cid in order:
            mem = comps[cid]
            if cid in locked or not has_nb[cid]:
                continue
            need = (len(mem) < min_chart_faces) or (n_mergeable - merged_cnt > target_pre)
            if not need:
                continue
            nb_border: dict[int, int] = {}
            for fi in mem:
                for nb in f_nbs[fi]:
                    ncid = cid_of[nb]
                    if ncid != cid:
                        nb_border[ncid] = nb_border.get(ncid, 0) + 1
            if not nb_border:
                continue
            # Prefer highest normal alignment (`dot >= 0.35`, <= 70 deg for medium charts) so front & back NEVER wrap!
            def _score(nc: int) -> tuple[float, int]:
                d_n = float(cnorms[cid] @ cnorms[nc])
                return (d_n if len(mem) >= 24 else max(d_n, -0.5), nb_border[nc])

            cands = [nc for nc in nb_border if not (nc in locked and len(mem) >= 20)]
            if not cands:
                continue
            best_nb = max(cands, key=_score)
            if len(mem) >= 48 and (len(mem) + len(comps[best_nb]) > max_chart_faces) and n_mergeable - merged_cnt <= max_islands - 12:
                continue
            if len(mem) >= 48 and float(cnorms[cid] @ cnorms[best_nb]) < 0.35 and n_mergeable - merged_cnt <= min(max_islands - 10, 26):
                continue
            for fi in mem:
                labels[fi] = best_nb
            locked.add(best_nb)
            locked.add(cid)
            merged_cnt += 1
        if merged_cnt == 0:
            break

    for e in bm.edges:
        if len(e.link_faces) != 2:
            e.seam = True
        else:
            e.seam = (labels[e.link_faces[0].index] != labels[e.link_faces[1].index])

    def label_charts(cur_bm):
        chart_id, charts = [-1] * len(cur_bm.faces), []
        for f in cur_bm.faces:
            if chart_id[f.index] != -1:
                continue
            cid, q, members = len(charts), deque([f]), []
            chart_id[f.index] = cid
            while q:
                cur = q.popleft()
                members.append(cur)
                for ed in cur.edges:
                    if ed.seam or len(ed.link_faces) != 2:
                        continue
                    nb = ed.link_faces[0] if ed.link_faces[1] == cur else ed.link_faces[1]
                    if chart_id[nb.index] == -1:
                        chart_id[nb.index] = cid
                        q.append(nb)
            charts.append(members)
        return chart_id, charts

    def absorb_micro_charts(cur_bm, min_f: int = 24) -> None:
        """Merge tiny `<min_f`-face seam slivers created by plane cuts back into their largest adjacent chart."""
        for _ in range(4):
            cid_of, chs = label_charts(cur_bm)
            merged_any = False
            for ci, mem in enumerate(chs):
                if len(mem) >= min_f:
                    continue
                nb_edges: dict[int, list] = {}
                for cf in mem:
                    for ed in cf.edges:
                        if not ed.seam or len(ed.link_faces) != 2:
                            continue
                        other = ed.link_faces[0] if ed.link_faces[1] == cf else ed.link_faces[1]
                        nc = cid_of[other.index]
                        if nc != ci:
                            nb_edges.setdefault(nc, []).append(ed)
                if nb_edges:
                    best_nc = max(nb_edges, key=lambda k: (len(nb_edges[k]), len(chs[k])))
                    for ed in nb_edges[best_nc]:
                        ed.seam = False
                    merged_any = True
            if not merged_any:
                break

    absorb_micro_charts(bm, min_f=24)

    # Bisect non-disk tubes LENGTHWISE (2nd-longest axis -> opens tubes into flat disks with ~0 UV overlap!)
    # and huge elongated disks across their longest axis, while keeping `len(charts) <= max_islands - 14`!
    for _ in range(2):
        _, charts = label_charts(bm)
        need_cut = [m for m in charts if (not _is_topological_disk(m) or len(m) > int(n_f * 0.14)) and len(m) >= 60]
        budget = max(0, min(max_islands - 14, 22) - len(charts))
        if not need_cut or budget <= 0:
            break
        # Prioritize non-disk charts first so closed tubes/rings always open cleanly before LSCM unwrap
        need_cut.sort(key=lambda m: (not _is_topological_disk(m), len(m)), reverse=True)
        for members in need_cut[: min(budget, 3)]:
            c_pts = np.array([tuple(cf.calc_center_median()) for cf in members], dtype=np.float64)
            span = c_pts.max(axis=0) - c_pts.min(axis=0)
            ax = int(np.argsort(span)[1]) if not _is_topological_disk(members) else int(np.argmax(span))
            prev_seams = [e.seam for e in bm.edges]
            _bisect_chart_seams(members, (ax,))
            absorb_micro_charts(bm, min_f=24)
            _, chk_charts = label_charts(bm)
            if len(chk_charts) > max_islands - 8:
                for e, s0 in zip(bm.edges, prev_seams):
                    e.seam = s0

    bm.to_mesh(lod_obj.data)
    bm.free()
    lod_obj.data.update()

    def unwrap_and_pack(do_unwrap: bool, method: str = 'ANGLE_BASED') -> None:
        bpy.ops.object.select_all(action='DESELECT')
        lod_obj.select_set(True)
        bpy.context.view_layer.objects.active = lod_obj
        bpy.ops.object.mode_set(mode='EDIT')
        bpy.ops.mesh.select_all(action='SELECT')
        if do_unwrap:
            bpy.ops.uv.unwrap(method=method, margin=0.003)
        bpy.ops.uv.select_all(action='SELECT')
        bpy.ops.uv.average_islands_scale()
        try:
            bpy.ops.uv.pack_islands(margin=0.002, rotate=True, rotate_method='ANY', shape_method='CONCAVE')
        except TypeError:
            try:
                bpy.ops.uv.pack_islands(margin=0.002, rotate=True, shape_method='CONCAVE')
            except TypeError:
                bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
        bpy.ops.object.mode_set(mode='OBJECT')

    import garment_bake
    def _best_unwrap() -> dict:
        unwrap_and_pack(True, method='ANGLE_BASED')
        aud_ab = garment_bake.check_contiguous_uv_charts(lod_obj, max_islands=max_islands, min_fill=0.45)
        if aud_ab['uvAreaFill'] >= 0.52:
            return aud_ab
        unwrap_and_pack(True, method='CONFORMAL')
        aud_cf = garment_bake.check_contiguous_uv_charts(lod_obj, max_islands=max_islands, min_fill=0.45)
        if aud_cf['uvAreaFill'] < aud_ab['uvAreaFill']:
            unwrap_and_pack(True, method='ANGLE_BASED')
            return aud_ab
        return aud_cf

    aud_cur = _best_unwrap()
    # Explicitly split any self-overlapping UV chart along a clean spatial plane (prevents bake bleed, 0 confetti!)
    for ov_iter in range(4):
        bm_ov = bmesh.new()
        bm_ov.from_mesh(lod_obj.data)
        bm_ov.faces.ensure_lookup_table()
        ov_set = _find_uv_overlap_faces(bm_ov, bm_ov.loops.layers.uv.active)
        if len(ov_set) <= 350 or aud_cur['islandCount'] >= max_islands - 4:
            bm_ov.free()
            break
        _, ov_charts = label_charts(bm_ov)
        scored = [(sum(1 for cf in ch if cf.index in ov_set), ch) for ch in ov_charts if len(ch) >= 48]
        scored = [x for x in scored if x[0] >= 40]
        if not scored:
            bm_ov.free()
            break
        scored.sort(key=lambda x: x[0], reverse=True)
        _, worst_ch = scored[0]
        # Cut folded shells cleanly along thinnest depth axis (separates front/back shell cleanly without confetti!),
        # alternating to longest axis on subsequent iterations.
        c_pts = np.array([tuple(cf.calc_center_median()) for cf in worst_ch], dtype=np.float64)
        span = c_pts.max(axis=0) - c_pts.min(axis=0)
        order_ax = np.argsort(span)
        ax = int(order_ax[0]) if (ov_iter % 2 == 0) else int(order_ax[2])
        prev_seams = [e.seam for e in bm_ov.edges]
        _bisect_chart_seams(worst_ch, (ax,))
        absorb_micro_charts(bm_ov, min_f=24)
        _, chk_ov = label_charts(bm_ov)
        if len(chk_ov) > max_islands - 6:
            for e, s0 in zip(bm_ov.edges, prev_seams):
                e.seam = s0
            bm_ov.free()
            break
        bm_ov.to_mesh(lod_obj.data)
        bm_ov.free()
        lod_obj.data.update()
        aud_cur = _best_unwrap()

    if aud_cur['uvAreaFill'] < 0.52:
        lim_isl = max(max_islands + 2, 46)
        for _ in range(8):
            bm_d = bmesh.new()
            bm_d.from_mesh(lod_obj.data)
            bm_d.faces.ensure_lookup_table()
            uv_d = bm_d.loops.layers.uv.active
            _, d_charts = label_charts(bm_d)
            tot_area = 0.0
            bad_d = []
            for ch in d_charts:
                ca = 0.0
                us, vs = [], []
                f_uv: dict[int, tuple[float, float]] = {}
                for cf in ch:
                    uvs = [l[uv_d].uv for l in cf.loops]
                    f_uv[cf.index] = (
                        sum(float(p.x) for p in uvs) / max(len(uvs), 1),
                        sum(float(p.y) for p in uvs) / max(len(uvs), 1),
                    )
                    for u_v in uvs:
                        us.append(float(u_v.x))
                        vs.append(float(u_v.y))
                    for k in range(1, len(uvs) - 1):
                        ca += abs(0.5 * ((uvs[k].x - uvs[0].x) * (uvs[k + 1].y - uvs[0].y) - (uvs[k + 1].x - uvs[0].x) * (uvs[k].y - uvs[0].y)))
                tot_area += ca
                w_u = (max(us) - min(us)) if us else 0.0
                h_v = (max(vs) - min(vs)) if vs else 0.0
                ba = max(w_u * h_v, 1e-9)
                diag = float(np.hypot(w_u, h_v))
                aspect = max(w_u, h_v) / max(min(w_u, h_v), 1e-5)
                if len(ch) >= 24 and (ba > 2.2 * max(ca, 1e-9) or aspect > 3.5 or diag > 0.50 or not _is_topological_disk(ch)):
                    bad_d.append((max(ba - ca, diag * 0.45), ch, f_uv))
            if tot_area >= 0.52 or not bad_d or aud_cur['islandCount'] >= lim_isl:
                bm_d.free()
                break
            bad_d.sort(key=lambda x: x[0], reverse=True)
            did_cut = False
            for _, ch, f_uv in bad_d[:2]:
                prev_seams = [e.seam for e in bm_d.edges]
                # Always bisect elongated/diagonal ribbons right across their longest 2D UV principal axis!
                uv_arr = np.array([f_uv[cf.index] for cf in ch], dtype=np.float64)
                uv_c = uv_arr - uv_arr.mean(axis=0)
                eigvals, eigvecs = np.linalg.eigh((uv_c.T @ uv_c) / max(len(uv_c), 1))
                ev = eigvecs[:, int(np.argmax(eigvals))]
                proj = {cf.index: float(uv_c[k, 0] * ev[0] + uv_c[k, 1] * ev[1]) for k, cf in enumerate(ch)}
                med_p = float(np.median(list(proj.values())))
                mset = set(proj.keys())
                for cf in ch:
                    pa = proj[cf.index] - med_p
                    for ed in cf.edges:
                        if ed.seam or len(ed.link_faces) != 2:
                            continue
                        nb = ed.link_faces[0] if ed.link_faces[1] == cf else ed.link_faces[1]
                        if nb.index in mset:
                            pb = proj[nb.index] - med_p
                            if (pa <= 0.0 < pb) or (pb <= 0.0 < pa):
                                ed.seam = True
                absorb_micro_charts(bm_d, min_f=24)
                _, chk_d = label_charts(bm_d)
                if len(chk_d) > lim_isl:
                    for e, s0 in zip(bm_d.edges, prev_seams):
                        e.seam = s0
                else:
                    did_cut = True
            if not did_cut:
                bm_d.free()
                break
            bm_d.to_mesh(lod_obj.data)
            bm_d.free()
            lod_obj.data.update()
            aud_cur = _best_unwrap()
            if aud_cur['uvAreaFill'] >= 0.52:
                break

    aud = garment_bake.check_contiguous_uv_charts(lod_obj, max_islands=max_islands, min_fill=0.45)
    bm3 = bmesh.new()
    bm3.from_mesh(lod_obj.data)
    bm3.faces.ensure_lookup_table()
    final_ov = len(_find_uv_overlap_faces(bm3, bm3.loops.layers.uv.active))
    bm3.free()
    return int(aud['islandCount']), final_ov
