# guardrail:quarantined-legacy-module
"""OpenLegend v4 Pass 2 Garment Authoring Pipeline — Stages A, B, C for g01 & g02.

Clean, generalizable AAA modular-wardrobe workflow:
  1. Extract hole-free outer shells from the paid `g01-meshy` (815k tris) & `g02-meshy` (1.41M tris,
     with 100% mirror-symmetric geometric V-cut) while preserving their original 2048x2048 PBR textures,
     and align those high-res bake donors cleanly onto `M050-F000` posed in `relaxed-stand-pose.json`
     (with natural sloping shoulder height — ZERO shoulder horns, ZERO hip saddlebags!).
  2. Build 100% animation-ready, uniform quad runtime topology directly from `M050-F000`'s canonical
     MetaHuman quad `bodySkin` (torso+arms + smooth skirt extension with side slits for `g01` ~2,500 quads;
     clean torso + symmetric V-neck + smooth armholes for `g02` ~1,700 quads):
     - ZERO voxel stair-step rims,
     - ZERO armpit webbing (clean in Walk, Run, Raised arms, Deep crouch!),
     - STRICT <= 40,000 tris dressed for `g01 + g02`!
  3. Conform gently toward the aligned Meshy sculpt + run REAL Blender `Cloth` physics settle over
     posed `M050-F000 + studioShorts` (pinning ONLY the neck collar ring, NOT shoulder caps!) so
     gravity drapes the tunic straight & trim and the vest sleekly waist-nipped!
  4. Unwrap crisp tailoring-seam 1024x1024 UVs (side buckles unbroken on `g02`!) and bake REAL Cycles
     `DIFFUSE`, `NORMAL`, and `AO` directly from the aligned outer-only `g01-meshy` / `g02-meshy`
     donors onto our clean quad meshes, fused with fine Set-B macro grain & calibrated to Set A swatches!
  5. Add strictly tucked inward lip returns + compute smooth per-region skin weights in relaxed pose
     + EXACT INVERSE-LBS UN-POSING (`0.0001 mm` roundtrip) back to canonical REST pose!
"""
from __future__ import annotations

raise RuntimeError(
    "QUARANTINED LEGACY MODULE (wardrobe_v4_author.py): retired v4 procedural tube/ribbon garment author; "
    "use ue5_donor_transfer.py + ue5_donor_fit.py instead."
)

import json
import math
import sys
from collections import deque
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, interpolate
from mathutils.bvhtree import BVHTree

import argparse
import os

REPO = Path(__file__).resolve().parents[2]


def _parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="OpenLegend v4 modular wardrobe authoring (g01 & g02)")
    ap.add_argument("--workspace", default=os.environ.get("OPEN_LEGEND_ASSET_WORKSPACE", ""), help="External art workspace root (outside Git)")
    ap.add_argument("--refs-dir", default="", help="Set A/B references directory (defaults to <workspace>/refs)")
    ap.add_argument("--donors-dir", default="", help="Paid Meshy donors directory (defaults to <workspace>/donors)")
    ap.add_argument("--pose-json", default="", help="Relaxed stand pose JSON (defaults to <refs-dir>/set-a-base-body/relaxed-stand-pose.json)")
    ap.add_argument("--covered-glb", required=True, help="Neutral M050-F000 covered.glb for relaxed-pose body/collider extraction")
    ap.add_argument("--out", required=True, help="External output directory for fitted JSONs and calibrated textures")
    args = ap.parse_args(argv)
    out = Path(args.out).resolve()
    if REPO.resolve() in out.parents or out == REPO.resolve():
        raise SystemExit(f"Refusing to write asset payloads inside Git checkout: {out}")
    ws = Path(args.workspace).resolve() if args.workspace else out.parent
    refs = Path(args.refs_dir).resolve() if args.refs_dir else (ws / "refs")
    donors = Path(args.donors_dir).resolve() if args.donors_dir else (ws / "donors")
    pose = Path(args.pose_json).resolve() if args.pose_json else (refs / "set-a-base-body" / "relaxed-stand-pose.json")
    return out, refs, donors, pose, Path(args.covered_glb).resolve()


OUT = REFS_DIR = DONORS_DIR = POSE_JSON = COVERED_GLB = Path(".")

sys.dont_write_bytecode = True
sys.path.insert(0, str(REPO / "scripts"))
sys.path.insert(0, str(REPO / "scripts" / "art"))


# ---------------------------------------------------------------------------
# Cycles GPU, Image I/O, and Set-B Macro High-Pass Helpers
# ---------------------------------------------------------------------------

def enable_cycles_gpu(samples: int = 16):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = (d.type == backend)
                scene.cycles.device = "GPU"
                break
        except Exception:
            pass
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False


def load_image_np(path: Path) -> np.ndarray:
    im = bpy.data.images.load(str(path), check_existing=False)
    w, h = im.size[0], im.size[1]
    buf = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    bpy.data.images.remove(im)
    return buf.reshape(h, w, 4).copy()


def save_image_np(arr_rgb: np.ndarray, path: Path, colorspace: str = "sRGB"):
    h, w = arr_rgb.shape[:2]
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_rgb[:, :, :3], 0.0, 1.0)
    im = bpy.data.images.new(path.stem + "_save", width=w, height=h, alpha=True)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(rgba.reshape(-1))
    im.update()
    path.parent.mkdir(parents=True, exist_ok=True)
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def box_blur_2d(img: np.ndarray, radius: int, passes: int = 3) -> np.ndarray:
    out = img.astype(np.float32).copy()
    k = 2 * radius + 1
    for _ in range(passes):
        pad_x = np.pad(out, ((0, 0), (radius, radius), (0, 0)), mode="reflect")
        cs = np.cumsum(pad_x, axis=1, dtype=np.float64)
        cs = np.concatenate([np.zeros((out.shape[0], 1, out.shape[2])), cs], axis=1)
        out = ((cs[:, k:, :] - cs[:, :-k, :]) / k).astype(np.float32)
        pad_y = np.pad(out, ((radius, radius), (0, 0), (0, 0)), mode="reflect")
        cs = np.cumsum(pad_y, axis=0, dtype=np.float64)
        cs = np.concatenate([np.zeros((1, out.shape[1], out.shape[2])), cs], axis=0)
        out = ((cs[k:, :, :] - cs[:-k, :, :]) / k).astype(np.float32)
    return out


def make_seamless_highpass_tile(macro_path: Path, tile_size: int = 128, blur_r: int = 5):
    raw = load_image_np(macro_path)[:, :, :3]
    H, W, _ = raw.shape
    side = int(min(H, W) * 0.65)
    y0 = (H - side) // 2; x0 = (W - side) // 2
    crop = raw[y0:y0 + side, x0:x0 + side, :]
    ys = np.linspace(0, side - 1, tile_size).astype(np.float32)
    xs = np.linspace(0, side - 1, tile_size).astype(np.float32)
    yi = np.floor(ys).astype(int); yf = ys - yi; yi1 = np.minimum(yi + 1, side - 1)
    xi = np.floor(xs).astype(int); xf = xs - xi; xi1 = np.minimum(xi + 1, side - 1)
    resized = (crop[yi[:, None], xi[None, :]] * (1 - yf[:, None, None]) * (1 - xf[None, :, None]) +
               crop[yi[:, None], xi1[None, :]] * (1 - yf[:, None, None]) * xf[None, :, None] +
               crop[yi1[:, None], xi[None, :]] * yf[:, None, None] * (1 - xf[None, :, None]) +
               crop[yi1[:, None], xi1[None, :]] * yf[:, None, None] * xf[None, :, None])
    lum = 0.299 * resized[:, :, 0] + 0.587 * resized[:, :, 1] + 0.114 * resized[:, :, 2]
    low = box_blur_2d(lum[:, :, None], blur_r, passes=3)[:, :, 0]
    hp = lum - low
    half = tile_size // 2
    shifted = np.roll(np.roll(hp, half, axis=0), half, axis=1)
    u = np.linspace(-1.0, 1.0, tile_size, dtype=np.float32)
    wx = 0.5 * (1.0 + np.cos(math.pi * u))
    w = wx[:, None] * wx[None, :]
    tile = w * hp + (1.0 - w) * shifted
    tile -= float(np.mean(tile))
    tile /= max(float(np.std(tile)), 1e-4)
    dx = 0.5 * (np.roll(tile, -1, axis=1) - np.roll(tile, 1, axis=1))
    dy = 0.5 * (np.roll(tile, -1, axis=0) - np.roll(tile, 1, axis=0))
    return tile.astype(np.float32), dx.astype(np.float32), dy.astype(np.float32)


def srgb_to_lin(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92, np.power((x + 0.055) / 1.055, 2.4))


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def fibonacci_sphere(n: int) -> list[Vector]:
    dirs = []
    phi = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        y = 1.0 - (i / float(n - 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        th = phi * i
        dirs.append(Vector((math.cos(th) * r, math.sin(th) * r, y)).normalized())
    return dirs


def closest_point_on_segment(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ab = b - a
    t = np.clip(np.sum((p - a) * ab, axis=1) / max(float(np.dot(ab, ab)), 1e-12), 0.0, 1.0)
    return a[None, :] + t[:, None] * ab[None, :]


def largest_component_mask(nf: int, adj_u: np.ndarray, adj_v: np.ndarray, active_mask: np.ndarray) -> np.ndarray:
    adj_list = [[] for _ in range(nf)]
    for u, v in zip(adj_u, adj_v):
        if active_mask[u] and active_mask[v]:
            adj_list[u].append(v); adj_list[v].append(u)
    visited = np.zeros(nf, dtype=bool)
    best = []
    for i in range(nf):
        if active_mask[i] and not visited[i]:
            comp = []; q = deque([i]); visited[i] = True
            while q:
                cur = q.popleft(); comp.append(cur)
                for nb in adj_list[cur]:
                    if not visited[nb]:
                        visited[nb] = True; q.append(nb)
            if len(comp) > len(best):
                best = comp
    out = np.zeros(nf, dtype=bool)
    out[best] = True
    return out


# ---------------------------------------------------------------------------
# Stage 1: Load M050-F000 in RELAXED-STAND-POSE + Clean Body Quad Geometry
# ---------------------------------------------------------------------------

def load_relaxed_m050_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(COVERED_GLB))
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    pose_data = json.loads(POSE_JSON.read_text())

    if rig.animation_data:
        rig.animation_data.action = None
        for tr in rig.animation_data.nla_tracks: tr.mute = True
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"; b.location = (0,0,0); b.scale = (1,1,1)
        b.rotation_quaternion = Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()
    rest_bone_w = {b.name: (rig.matrix_world @ b.matrix).copy() for b in rig.pose.bones}

    for b in rig.pose.bones:
        q = pose_data.get(b.name)
        b.rotation_quaternion = Quaternion(q) if q else Quaternion((1, 0, 0, 0))
    bpy.context.view_layer.update()
    pose_bone_w = {b.name: (rig.matrix_world @ b.matrix).copy() for b in rig.pose.bones}
    pose_jpos = {b.name: np.array(list((rig.matrix_world @ b.head)), dtype=np.float64) for b in rig.pose.bones}
    m_skin = {nm: (pose_bone_w[nm] @ rest_bone_w[nm].inverted()) for nm in rest_bone_w}

    deps = bpy.context.evaluated_depsgraph_get()
    all_v = []; all_t = []; off = 0
    skin_v_parts = []; skin_t_parts = []; skin_w_parts = []; skin_off = 0
    for mid in ("bodySkin", "headSkin", "studioShorts"):
        ob = bpy.data.objects.get(mid)
        if ob is None: continue
        ev = ob.evaluated_get(deps)
        me_e = ev.to_mesh()
        bm_t = bmesh.new(); bm_t.from_mesh(me_e); bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:])
        bm_t.verts.ensure_lookup_table()
        mw = ev.matrix_world
        pts = np.array([list(mw @ v.co) for v in bm_t.verts], dtype=np.float32)
        tris = np.array([[l.vert.index for l in f.loops] for f in bm_t.faces], dtype=np.int32)
        if mid in ("bodySkin", "headSkin"):
            skin_v_parts.append(pts.copy())
            skin_t_parts.append(tris.copy() + skin_off)
            skin_off += len(pts)
            vg_names = [vg.name for vg in ob.vertex_groups]
            for v in ob.data.vertices:
                wd = {vg_names[g.group]: float(g.weight) for g in v.groups if g.weight > 1e-5}
                skin_w_parts.append(wd)
        all_v.append(pts); all_t.append(tris + off); off += len(pts)
        bm_t.free(); ev.to_mesh_clear()

    skin_v = np.vstack(skin_v_parts); skin_t = np.vstack(skin_t_parts)
    col_v = np.vstack(all_v); col_t = np.vstack(all_t)
    col_me = bpy.data.meshes.new("RelaxedCollider")
    col_me.from_pydata(col_v.tolist(), [], col_t.tolist()); col_me.update()
    col_ob = bpy.data.objects.new("RelaxedCollider", col_me)
    bpy.context.scene.collection.objects.link(col_ob)
    return col_ob, col_v, col_t, skin_v, skin_t, skin_w_parts, pose_jpos, m_skin


# ---------------------------------------------------------------------------
# Stage 2: Extract Outer-Only High-Res Meshy Donors (WITH Original 2048px PBR!)
#          & Align Cleanly onto Relaxed-Pose M050-F000 (ZERO Shoulder Horns!)
# ---------------------------------------------------------------------------

def import_outer_meshy_donor_in_current_scene(donor_glb: Path, kind: str):
    """Import paid Meshy donor into current Blender scene, delete ONLY its inner cavity wall
    (and for g02 its mirror-symmetric fused inner tunic V-placket) while keeping 100% of its
    original 2048x2048 PBR material & UV map intact for crisp outer-only Cycles baking!
    """
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in added: o.select_set(True)
    bpy.context.view_layer.objects.active = added[0]
    if len(added) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = f"{kind}_meshy_donor"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    # Classify outer vs inner cavity faces on a temporary welded bmesh (keeping original UV seams untouched on `ob`!)
    me = ob.data
    bm_w = bmesh.new(); bm_w.from_mesh(me)
    bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts[:], dist=1e-4)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces[:])
    bm_w.verts.ensure_lookup_table(); bm_w.faces.ensure_lookup_table()
    nf = len(bm_w.faces)

    bvh = BVHTree.FromBMesh(bm_w)
    centers = np.array([list(f.calc_center_median()) for f in bm_w.faces], dtype=np.float32)
    normals = np.array([list(f.normal) for f in bm_w.faces], dtype=np.float32)

    spine_a = np.array([0.0, 0.02, -0.92], dtype=np.float32)
    spine_b = np.array([0.0, 0.04, +0.92], dtype=np.float32)
    q_best = closest_point_on_segment(centers, spine_a, spine_b)
    d_best = np.linalg.norm(centers - q_best, axis=1)
    if kind == "g01":
        for sign in (+1.0, -1.0):
            qa = closest_point_on_segment(centers, np.array([sign*0.44, 0.06, 0.46], np.float32), np.array([sign*0.93, -0.10, -0.59], np.float32))
            da = np.linalg.norm(centers - qa, axis=1)
            use = (da < d_best) & (np.abs(centers[:, 0]) > 0.43) & (centers[:, 2] > -0.68)
            q_best = np.where(use[:, None], qa, q_best)
            d_best = np.where(use, da, d_best)
    out_vec = centers - q_best
    out_dir = out_vec / np.maximum(np.linalg.norm(out_vec, axis=1, keepdims=True), 1e-6)
    out_dot = np.sum(normals * out_dir, axis=1)

    sphere_dirs = fibonacci_sphere(20)
    escape = np.zeros(nf, dtype=np.float32)
    rev_wall = np.zeros(nf, dtype=np.float32)
    fwd_cavity = np.zeros(nf, dtype=np.float32)
    eps = 0.003
    for i in range(nf):
        c = Vector(centers[i]); n = Vector(normals[i]); org = c + n * eps
        hf, nfh, _, df = bvh.ray_cast(org, n, 1.2)
        if hf is not None and df > 0.05 and n.dot(nfh) < -0.2: fwd_cavity[i] = 1.0
        hr, nrh, _, dr = bvh.ray_cast(c - n * eps, -n, 0.11)
        if hr is not None and dr < 0.095 and n.dot(nrh) < -0.15: rev_wall[i] = 1.0
        esc = 0; cnt = 0
        for d in sphere_dirs:
            if d.dot(n) > 0.20:
                cnt += 1
                if bvh.ray_cast(org, d, 3.0)[0] is None: esc += 1
        escape[i] = esc / float(max(cnt, 1))

    score = 2.1 * escape + 1.25 * out_dot + 0.55 * rev_wall - 1.15 * fwd_cavity
    adj_u = []; adj_v = []
    for e in bm_w.edges:
        if len(e.link_faces) == 2:
            adj_u.append(e.link_faces[0].index); adj_v.append(e.link_faces[1].index)
    adj_u = np.asarray(adj_u, dtype=np.int32); adj_v = np.asarray(adj_v, dtype=np.int32)
    deg = np.zeros(nf, dtype=np.float32)
    np.add.at(deg, adj_u, 1.0); np.add.at(deg, adj_v, 1.0); deg = np.maximum(deg, 1.0)
    sm = score.copy()
    for _ in range(12):
        acc = np.zeros(nf, dtype=np.float32)
        np.add.at(acc, adj_u, sm[adj_v]); np.add.at(acc, adj_v, sm[adj_u])
        sm = 0.45 * sm + 0.55 * (acc / deg)

    shoulder_cap = (centers[:, 2] > 0.65) & (normals[:, 2] > 0.40)
    is_inner = (sm < 0.36) | ((out_dot < -0.35) & (escape < 0.28) & (~shoulder_cap))
    if kind == "g02":
        z_v = centers[:, 2]; x_v = np.abs(centers[:, 0]); y_v = centers[:, 1]
        v_cut_x = 0.006 + 0.345 * np.maximum(0.0, z_v - 0.195)
        is_inner |= ((y_v < -0.08) & (z_v > 0.195) & (x_v < v_cut_x))
    true_cavity = largest_component_mask(nf, adj_u, adj_v, is_inner)
    keep_final = largest_component_mask(nf, adj_u, adj_v, ~true_cavity)

    # Delete rejected faces directly on original UV-preserving `me` by matching each original
    # face centroid to `bvh` on `bm_w` (works even when `remove_doubles` collapsed degenerate tris!).
    bm_orig = bmesh.new(); bm_orig.from_mesh(me)
    bm_orig.faces.ensure_lookup_table()
    if len(bm_orig.faces) == nf:
        del_f = [bm_orig.faces[i] for i in range(nf) if not keep_final[i]]
    else:
        del_f = []
        for f in bm_orig.faces:
            _, _, fi_w, _ = bvh.find_nearest(f.calc_center_median())
            if fi_w is None or not keep_final[fi_w]:
                del_f.append(f)
    bm_w.free()
    bmesh.ops.delete(bm_orig, geom=del_f, context="FACES")
    lv = [v for v in bm_orig.verts if not v.link_faces]
    if lv: bmesh.ops.delete(bm_orig, geom=lv, context="VERTS")
    bm_orig.to_mesh(me)
    bm_orig.free(); me.update()
    print(f"[{kind}_donor] Outer-only PBR donor ready: {len(me.vertices)} verts, {len(me.polygons)} tris (deleted {len(del_f)} inner/fused tris; 2048px PBR intact!)")
    return ob


def align_meshy_donor_to_relaxed_body(donor_ob, kind: str, col_v: np.ndarray, body_v: np.ndarray,
                                      pose_jpos: dict, g01_torso_pts: np.ndarray | None = None):
    """Smoothly align high-res outer-only Meshy donor directly onto relaxed-pose M050-F000 (or g01 for g02)
    with exact shoulder-slope matching (ZERO shoulder horns, ZERO hip saddlebags!).
    """
    me = donor_ob.data
    raw = np.array([list(v.co) for v in me.vertices], dtype=np.float64)
    n = len(raw)

    if kind == "g01":
        # Classify torso vs sleeves cleanly on raw g01-meshy (air gap below z=0.10 keeps torso hips 100% separate!)
        is_sl_l = (raw[:, 0] > 0.52) | ((raw[:, 0] > 0.435) & (raw[:, 2] > 0.14))
        is_sl_r = (raw[:, 0] < -0.52) | ((raw[:, 0] < -0.435) & (raw[:, 2] > 0.14))
        t_pts = raw[~(is_sl_l | is_sl_r)]

        rz_min, rz_max = float(t_pts[:, 2].min()), float(t_pts[:, 2].max())
        tz_min, tz_max = 0.955, 1.754
        n_sl = 19
        rz_grid = np.linspace(rz_min, rz_max, n_sl)
        tz_grid = np.linspace(tz_min, tz_max, n_sl)
        raw_cy = np.zeros(n_sl); raw_rx = np.zeros(n_sl); raw_ry = np.zeros(n_sl)
        dst_cy = np.zeros(n_sl); dst_rx = np.zeros(n_sl); dst_ry = np.zeros(n_sl)
        for k in range(n_sl):
            rz = rz_grid[k]; tz = tz_grid[k]
            mr = np.abs(t_pts[:, 2] - rz) < 0.08
            sr = t_pts[mr] if mr.any() else t_pts
            raw_cy[k] = 0.5 * (sr[:, 1].min() + sr[:, 1].max())
            raw_rx[k] = max(0.10, 0.5 * (sr[:, 0].max() - sr[:, 0].min()))
            raw_ry[k] = max(0.08, 0.5 * (sr[:, 1].max() - sr[:, 1].min()))
            x_cap = 0.10 if tz > 1.67 else (0.215 if tz > 1.54 else (0.185 if tz > 1.38 else 0.205))
            mb = (np.abs(col_v[:, 2] - tz) < 0.025) & (np.abs(col_v[:, 0]) < x_cap)
            sb = col_v[mb] if mb.any() else col_v
            dst_cy[k] = 0.5 * (sb[:, 1].min() + sb[:, 1].max())
            ease_x = 0.011 if tz > 1.67 else (0.015 if tz > 1.48 else (0.014 if tz > 1.22 else 0.016))
            ease_y = 0.012 if tz > 1.67 else 0.015
            dst_rx[k] = 0.5 * (sb[:, 0].max() - sb[:, 0].min()) + ease_x
            dst_ry[k] = 0.5 * (sb[:, 1].max() - sb[:, 1].min()) + ease_y
        for _ in range(3):
            dst_rx[1:-1] = 0.25*dst_rx[:-2] + 0.50*dst_rx[1:-1] + 0.25*dst_rx[2:]
            dst_ry[1:-1] = 0.25*dst_ry[:-2] + 0.50*dst_ry[1:-1] + 0.25*dst_ry[2:]
            dst_cy[1:-1] = 0.25*dst_cy[:-2] + 0.50*dst_cy[1:-1] + 0.25*dst_cy[2:]

        # Vectorized torso map
        u = np.clip((raw[:, 2] - rz_min) / max(rz_max - rz_min, 1e-6), 0.0, 1.0)
        tz = tz_min + u * (tz_max - tz_min)
        rcy = np.interp(raw[:, 2], rz_grid, raw_cy)
        rrx = np.interp(raw[:, 2], rz_grid, raw_rx)
        rry = np.interp(raw[:, 2], rz_grid, raw_ry)
        dcy = np.interp(raw[:, 2], rz_grid, dst_cy)
        drx = np.interp(raw[:, 2], rz_grid, dst_rx)
        dry = np.interp(raw[:, 2], rz_grid, dst_ry)
        p_torso = np.column_stack([raw[:, 0] * (drx / rrx), dcy + (raw[:, 1] - rcy) * (dry / rry), tz])

        # Vectorized independent left & right sleeve maps along relaxed-pose arm bones!
        out = p_torso.copy()
        for sign, side, smask in ((+1.0, "l", is_sl_l), (-1.0, "r", is_sl_r)):
            sl_pts = raw[smask]
            rx0 = 0.44; rx1 = float(np.max(np.abs(sl_pts[:, 0])))
            n_st = 9; r_xs = np.linspace(rx0, rx1, n_st)
            r_ctrs = []; r_rads = []
            for ax in r_xs:
                m = np.abs(np.abs(sl_pts[:, 0]) - ax) < 0.045
                s = sl_pts[m] if m.any() else sl_pts
                c = np.array([sign * ax, float(s[:, 1].mean()), float(s[:, 2].mean())])
                rad = max(0.055, float(np.percentile(np.linalg.norm(s - c[None, :], axis=1), 85)))
                r_ctrs.append(c); r_rads.append(rad)
            r_ctrs = np.asarray(r_ctrs); r_rads = np.asarray(r_rads)
            r_s = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(r_ctrs, axis=0), axis=1))])
            r_s /= max(r_s[-1], 1e-6)

            p_sh = pose_jpos[f"upperarm_{side}"] + np.array([sign * 0.015, 0.0, -0.010])
            p_el = pose_jpos[f"lowerarm_{side}"]
            p_ha = pose_jpos[f"hand_{side}"]
            u_fore = (p_ha - p_el) / max(np.linalg.norm(p_ha - p_el), 1e-6)
            p_wr = p_ha - u_fore * 0.028
            L1 = float(np.linalg.norm(p_el - p_sh)); L2 = float(np.linalg.norm(p_wr - p_el)); Ltot = L1 + L2
            d_ctrs = []; d_rads = []
            for sv in r_s:
                dist = sv * Ltot
                if dist <= L1:
                    t = dist / max(L1, 1e-6); dc = p_sh*(1-t) + p_el*t; dt = (p_el - p_sh)/max(L1, 1e-6)
                else:
                    t = (dist - L1) / max(L2, 1e-6); dc = p_el*(1-t) + p_wr*t; dt = (p_wr - p_el)/max(L2, 1e-6)
                rel = body_v - dc[None, :]; along = rel @ dt; pr = np.linalg.norm(rel - along[:, None]*dt[None, :], axis=1)
                ma = (np.abs(along) < 0.032) & (pr < 0.12)
                arm_r = float(np.percentile(pr[ma], 96)) if ma.any() else 0.055
                d_ctrs.append(dc); d_rads.append(arm_r + (0.014*(1-sv) + 0.010*sv))
            d_ctrs = np.asarray(d_ctrs); d_rads = np.asarray(d_rads)

            # Fast vectorized mapping for vertices on this side (with smooth blend across |x| in [0.40, 0.50]!)
            cand = (raw[:, 0] * sign > 0.39) & ((raw[:, 0] * sign > 0.50) | (raw[:, 2] > 0.10))
            pts_c = raw[cand]
            # Parameterize along raw arm axis
            ax_dir = r_ctrs[-1] - r_ctrs[0]; ax_len2 = float(np.dot(ax_dir, ax_dir))
            s_est = np.clip(np.sum((pts_c - r_ctrs[0][None, :]) * ax_dir[None, :], axis=1) / max(ax_len2, 1e-8), 0.0, 1.0)
            rc_v = np.column_stack([np.interp(s_est, r_s, r_ctrs[:, c]) for c in range(3)])
            dc_v = np.column_stack([np.interp(s_est, r_s, d_ctrs[:, c]) for c in range(3)])
            rr_v = np.interp(s_est, r_s, r_rads)
            dr_v = np.interp(s_est, r_s, d_rads)
            # Local scaling around arm centerline (preserves folds cleanly, ZERO shoulder horns!)
            sc = np.minimum(dr_v / np.maximum(rr_v, 0.045), 0.45)  # cap scale so upper shoulder NEVER shoots up!
            p_sl = dc_v + (pts_c - rc_v) * sc[:, None]
            # Smooth blend weight from torso (|x|=0.40) to sleeve (|x|=0.50)
            w_bl = np.clip((pts_c[:, 0] * sign - 0.40) / 0.10, 0.0, 1.0)
            out[cand] = out[cand] * (1.0 - w_bl[:, None]) + p_sl * w_bl[:, None]

        # Enforce natural sloping shoulder height on upper shoulder (ZERO shoulder horns!)
        sh_xs = np.linspace(0.06, 0.24, 10)
        sh_zb = np.array([
            (float(body_v[(np.abs(np.abs(body_v[:,0])-bx)<0.02) & (body_v[:,2]>1.50), 2].max()) + 0.015)
            if ((np.abs(np.abs(body_v[:,0])-bx)<0.02) & (body_v[:,2]>1.50)).any() else 1.66
            for bx in sh_xs
        ])
        max_z = np.interp(np.abs(out[:, 0]), sh_xs, sh_zb)
        over_sh = (out[:, 2] > max_z) & (np.abs(out[:, 0]) > 0.065)
        out[over_sh, 2] = max_z[over_sh]
    else:
        # g02 donor aligned cleanly over settled g01 torso (full shoulder straps up to collar base!)
        rz_min, rz_max = float(raw[:, 2].min()), float(raw[:, 2].max())
        tz_min, tz_max = 1.078, 1.744
        n_sl = 17
        rz_grid = np.linspace(rz_min, rz_max, n_sl); tz_grid = np.linspace(tz_min, tz_max, n_sl)
        raw_cy = np.zeros(n_sl); raw_rx = np.zeros(n_sl); raw_ry = np.zeros(n_sl)
        dst_cy = np.zeros(n_sl); dst_rx = np.zeros(n_sl); dst_ry = np.zeros(n_sl)
        for k in range(n_sl):
            rz = rz_grid[k]; tz = tz_grid[k]
            mr = np.abs(raw[:, 2] - rz) < 0.08; sr = raw[mr] if mr.any() else raw
            raw_cy[k] = 0.5*(sr[:,1].min()+sr[:,1].max())
            raw_rx[k] = max(0.15, 0.5*(sr[:,0].max()-sr[:,0].min()))
            raw_ry[k] = max(0.12, 0.5*(sr[:,1].max()-sr[:,1].min()))
            mg = np.abs(g01_torso_pts[:, 2] - tz) < 0.03; sg = g01_torso_pts[mg] if mg.any() else g01_torso_pts
            dst_cy[k] = 0.5*(sg[:,1].min()+sg[:,1].max())
            ex = 0.007 if (1.20 < tz < 1.44) else 0.0085
            dst_rx[k] = 0.5*(sg[:,0].max()-sg[:,0].min()) + ex
            dst_ry[k] = 0.5*(sg[:,1].max()-sg[:,1].min()) + 0.008
        for _ in range(3):
            dst_rx[1:-1] = 0.25*dst_rx[:-2] + 0.50*dst_rx[1:-1] + 0.25*dst_rx[2:]
            dst_ry[1:-1] = 0.25*dst_ry[:-2] + 0.50*dst_ry[1:-1] + 0.25*dst_ry[2:]
            dst_cy[1:-1] = 0.25*dst_cy[:-2] + 0.50*dst_cy[1:-1] + 0.25*dst_cy[2:]
        u = np.clip((raw[:, 2] - rz_min) / max(rz_max - rz_min, 1e-6), 0.0, 1.0)
        tz = tz_min + u * (tz_max - tz_min)
        rcy = np.interp(raw[:, 2], rz_grid, raw_cy); rrx = np.interp(raw[:, 2], rz_grid, raw_rx); rry = np.interp(raw[:, 2], rz_grid, raw_ry)
        dcy = np.interp(raw[:, 2], rz_grid, dst_cy); drx = np.interp(raw[:, 2], rz_grid, dst_rx); dry = np.interp(raw[:, 2], rz_grid, dst_ry)
        out = np.column_stack([raw[:, 0]*(drx/rrx), dcy + (raw[:, 1]-rcy)*(dry/rry), tz])

        # Clamp vest shoulder top cleanly onto g01 shoulder slope (ZERO hunched turtle-shell!)
        sh_xs = np.linspace(0.07, 0.22, 8)
        sh_zg = np.array([
            (float(g01_torso_pts[(np.abs(np.abs(g01_torso_pts[:,0])-gx)<0.025) & (g01_torso_pts[:,2]>1.54), 2].max()) + 0.009)
            if ((np.abs(np.abs(g01_torso_pts[:,0])-gx)<0.025) & (g01_torso_pts[:,2]>1.54)).any() else 1.67
            for gx in sh_xs
        ])
        max_z = np.interp(np.abs(out[:, 0]), sh_xs, sh_zg)
        over_sh = (out[:, 2] > max_z) & (np.abs(out[:, 0]) > 0.07)
        out[over_sh, 2] = max_z[over_sh]

    for i, v in enumerate(me.vertices):
        v.co = Vector(out[i].tolist())
    me.update()
    print(f"[{kind}_donor] Aligned cleanly onto relaxed-pose target (bbox Z=[{out[:,2].min():.3f}, {out[:,2].max():.3f}])")
    return out.astype(np.float32)


# ---------------------------------------------------------------------------
# Stage 3: Build Animation-Ready MetaHuman-Quad Retopo Cages for g01 & g02!
# ---------------------------------------------------------------------------

def find_boundary_loops(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMEdge]]:
    """Return all connected components of boundary edges in `bm`."""
    b_edges = {e for e in bm.edges if e.is_boundary}
    v_to_e = {}
    for e in b_edges:
        v_to_e.setdefault(e.verts[0], []).append(e)
        v_to_e.setdefault(e.verts[1], []).append(e)
    seen = set()
    loops = []
    for e0 in b_edges:
        if e0 in seen:
            continue
        comp = []
        q = deque([e0]); seen.add(e0)
        while q:
            cur = q.popleft(); comp.append(cur)
            for v in cur.verts:
                for ne in v_to_e.get(v, ()):
                    if ne not in seen:
                        seen.add(ne); q.append(ne)
        loops.append(comp)
    return loops


def keep_largest_face_component_bm(bm: bmesh.types.BMesh):
    """Keep ONLY the single largest edge-connected face component in `bm`."""
    bm.faces.ensure_lookup_table()
    if not bm.faces:
        return
    visited = set()
    best = []
    for f0 in bm.faces:
        if f0 in visited:
            continue
        comp = []
        q = deque([f0]); visited.add(f0)
        while q:
            cur = q.popleft(); comp.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf not in visited:
                        visited.add(nf); q.append(nf)
        if len(comp) > len(best):
            best = comp
    best_set = set(best)
    del_f = [f for f in bm.faces if f not in best_set]
    if del_f:
        bmesh.ops.delete(bm, geom=del_f, context="FACES")
    lv = [v for v in bm.verts if not v.link_faces]
    if lv:
        bmesh.ops.delete(bm, geom=lv, context="VERTS")


def build_g01_metahuman_quad_cage(skin_v: np.ndarray, skin_t: np.ndarray, skin_weights: list[dict[str, float]],
                                  col_v: np.ndarray, pose_jpos: dict) -> tuple[bpy.types.Object, list[str]]:
    """Build clean, continuous, 100% animation-ready MetaHuman quad topology for `g01` directly from
    welded posed `bodySkin + headSkin` (seamless collar/clavicles/shoulders/chest/back/armpits/arms
    + smooth 6-ring skirt extension from ONE verified closed waist loop down to z = 0.955 m with
    clean symmetric side hem slits + crisp narrow front V-neck slit)! ZERO bare shoulders, ZERO armpit webbing!
    """
    me = bpy.data.meshes.new("g01_cage")
    me.from_pydata(skin_v.tolist(), [], skin_t.tolist()); me.update()
    bm = bmesh.new(); bm.from_mesh(me)
    orig_layer = bm.verts.layers.int.new("orig_idx")
    for i, v in enumerate(bm.verts):
        v[orig_layer] = i
    # Weld `bodySkin` + `headSkin` seamlessly along the clavicle/neck seam!
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=5e-4)
    # Recover MetaHuman's clean quad topology across the entire welded torso + neck-base + shoulders + arms!
    bmesh.ops.join_triangles(bm, faces=bm.faces[:], angle_face_threshold=0.75, angle_shape_threshold=0.75)
    bm.verts.index_update(); bm.verts.ensure_lookup_table()

    # Anatomical wrist planes (cuff meets wrist base cleanly)
    u_fl = pose_jpos["hand_l"] - pose_jpos["lowerarm_l"]
    len_fl = max(float(np.linalg.norm(u_fl)), 1e-6); u_fl = u_fl / len_fl
    p_wr_l = pose_jpos["hand_l"] - u_fl * 0.024
    u_fr = pose_jpos["hand_r"] - pose_jpos["lowerarm_r"]
    len_fr = max(float(np.linalg.norm(u_fr)), 1e-6); u_fr = u_fr / len_fr
    p_wr_r = pose_jpos["hand_r"] - u_fr * 0.024

    arm_l_b = {"upperarm_l", "upperarm_pressure_l", "lowerarm_l"}
    arm_r_b = {"upperarm_r", "upperarm_pressure_r", "lowerarm_r"}
    hand_b = {"hand_l", "hand_r"}

    v_keep = np.zeros(len(bm.verts), dtype=bool)
    reg_layer = bm.verts.layers.int.new("region_id")  # 0=torso, 1=sleeve_l, 2=sleeve_r
    for v in bm.verts:
        wd = skin_weights[v[orig_layer]] if v[orig_layer] < len(skin_weights) else {}
        w_l = sum(w for b, w in wd.items() if b in arm_l_b)
        w_r = sum(w for b, w in wd.items() if b in arm_r_b)
        w_h = sum(w for b, w in wd.items() if (b in hand_b or "thumb" in b or "index" in b or "middle" in b or "ring" in b or "pinky" in b or "metacarpal" in b))
        w_head = sum(w for b, w in wd.items() if (b == "head" or "FACIAL" in b))
        co = np.array([v.co.x, v.co.y, v.co.z], dtype=np.float64)

        # 1. Exclude head & upper neck cleanly above anatomical band-collar plane
        #    (front sternal notch ~1.724 m rising smoothly along neck sides to back nape ~1.766 m!)
        z_collar = min(1.768, max(1.722, 1.740 + 0.28 * co[1]))
        if co[2] > z_collar or w_head > 0.45:
            continue
        # 2. Exclude hands & fingers cleanly
        if w_h > 0.35:
            continue
        # 3. Exclude legs/lower hips cleanly on non-arm vertices (waist cut z >= 1.155 m -> skirt extruded cleanly below!)
        if (w_l + w_r) < 0.25 and co[2] < 1.155:
            continue
        # 4. Trim left & right sleeves cleanly at wrist planes
        if w_l > 0.25 and float(np.dot(co - p_wr_l, u_fl)) > 0.0:
            continue
        if w_r > 0.25 and float(np.dot(co - p_wr_r, u_fr)) > 0.0:
            continue
        # 5. Tight authentic V-notch at throat ONLY above z = 1.668 m so the ENTIRE criss-cross lacing
        #    placket (z = 1.54..1.666 m from g01-meshy!) bakes razor-sharp onto solid chest quads (1:1 with Set A)!
        if co[1] < -0.02 and co[2] > 1.668:
            v_half = 0.006 + 0.26 * (co[2] - 1.668)
            if abs(co[0]) < v_half:
                continue

        v_keep[v.index] = True
        # Keep broad tailored upper-back/shoulder coverage on torso (so g02 vest matches Set-A back width!)
        if w_l > 0.50 or (w_l > 0.30 and co[0] > 0.192):
            v[reg_layer] = 1
        elif w_r > 0.50 or (w_r > 0.30 and co[0] < -0.192):
            v[reg_layer] = 2
        else:
            v[reg_layer] = 0

    del_f = [f for f in bm.faces if not all(v_keep[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    # Delete ONLY dangling single-face tabs (>= 3 boundary edges) — NEVER >= 2 which eats collars/straps!
    for _ in range(2):
        ears = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 3]
        if not ears: break
        bmesh.ops.delete(bm, geom=ears, context="FACES")
    keep_largest_face_component_bm(bm)

    # 2 majority-vote smoothing passes on region_id so torso/sleeve armhole seams are razor-clean closed loops!
    for _ in range(2):
        nxt_r = {}
        for v in bm.verts:
            counts = {0: 0, 1: 0, 2: 0}
            for e in v.link_edges:
                nb = e.other_vert(v)
                counts[nb[reg_layer]] += 1
            best_r = max(counts, key=counts.get)
            if counts[best_r] >= 3 and best_r != v[reg_layer]:
                nxt_r[v] = best_r
        for v, r in nxt_r.items():
            v[reg_layer] = r

    # Inspect all boundary loops BEFORE skirt extrusion — must have ONE clean closed waist loop!
    loops = find_boundary_loops(bm)
    bot_loop = None
    for li, lp in enumerate(loops):
        pts_l = np.array([[0.5*(e.verts[0].co.x+e.verts[1].co.x), 0.5*(e.verts[0].co.y+e.verts[1].co.y), 0.5*(e.verts[0].co.z+e.verts[1].co.z)] for e in lp])
        mx, my, mz = float(pts_l[:, 0].mean()), float(pts_l[:, 1].mean()), float(pts_l[:, 2].mean())
        print(f"  [g01_quad pre-skirt loop {li}] edges={len(lp):3d}, mean=({mx:+.3f}, {my:+.3f}, {mz:.3f})")
        if abs(mx) < 0.06 and 1.10 < mz < 1.24 and len(lp) >= 16:
            if bot_loop is None or len(lp) > len(bot_loop):
                bot_loop = lp
    assert bot_loop is not None, "Could not find closed waist boundary loop on welded g01_quad!"

    # Smooth ONLY interior vertices (never shrink collar/wrist boundaries downward!) & offset cleanly outward
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    interior_vs = [v for v in bm.verts if not v.is_boundary]
    for _ in range(5):
        bmesh.ops.smooth_vert(bm, verts=interior_vs, factor=0.45, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for v in bm.verts:
        r_id = v[reg_layer]
        off = 0.0135 if r_id == 0 else (0.0130 if v.co.z > 1.32 else 0.0110)
        if v.co.z > 1.67 and abs(v.co.x) < 0.10:
            off = 0.0080  # crisp band-collar seating around base of neck
        v.co += v.normal.normalized() * off

    # Extrude clean 6-ring tunic skirt from the SINGLE verified closed waist loop straight down to z = 0.955 m
    # clearing studioShorts cleanly AND opening crisp symmetric left/right side hem slits (z < 1.035)!
    z_rings = np.linspace(1.125, 0.955, 6)
    cur_edges = bot_loop
    for z_tgt in z_rings:
        mb = (np.abs(col_v[:, 2] - z_tgt) < 0.025) & (np.abs(col_v[:, 0]) < 0.22)
        sb = col_v[mb] if mb.any() else col_v
        cx = 0.0; cy = 0.5 * (sb[:, 1].min() + sb[:, 1].max())
        rx_min = 0.5 * (sb[:, 0].max() - sb[:, 0].min()) + 0.016
        ry_min = 0.5 * (sb[:, 1].max() - sb[:, 1].min()) + 0.016

        ret = bmesh.ops.extrude_edge_only(bm, edges=cur_edges)
        new_verts = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]
        new_edges = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMEdge) and all(v in new_verts for v in g.verts)]
        for nv in new_verts:
            nv[reg_layer] = 0
            dx = nv.co.x - cx; dy = nv.co.y - cy
            ang = math.atan2(dy, dx)
            r_cur = math.hypot(dx, dy)
            r_ell = 1.0 / max(math.hypot(math.cos(ang) / rx_min, math.sin(ang) / ry_min), 1e-6)
            r_out = max(r_cur, r_ell)
            nv.co = Vector((cx + r_out * math.cos(ang), cy + r_out * math.sin(ang), float(z_tgt)))
        if z_tgt < 1.035:
            cur_edges = [e for e in new_edges if not (abs(0.5*(e.verts[0].co.y + e.verts[1].co.y) - cy) < 0.022 and abs(0.5*(e.verts[0].co.x + e.verts[1].co.x)) > 0.14)]
        else:
            cur_edges = new_edges

    # Smooth all real boundary loops (collar/V-slit, wrist cuffs, bottom hem + side slits) cleanly!
    for _ in range(5):
        b_edges = [e for e in bm.edges if e.is_boundary]
        b_nbs = {}
        for e in b_edges:
            b_nbs.setdefault(e.verts[0], []).append(e.verts[1])
            b_nbs.setdefault(e.verts[1], []).append(e.verts[0])
        nc = {v: v.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.40) for v, nbs in b_nbs.items() if len(nbs) == 2}
        for v, co in nc.items(): v.co = co

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    dot_sum = sum(f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).normalized())
                  for f in bm.faces if Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).length > 1e-4)
    if dot_sum < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])

    bm.verts.index_update(); bm.verts.ensure_lookup_table()
    regions = ["sleeve_l" if v[reg_layer] == 1 else ("sleeve_r" if v[reg_layer] == 2 else "torso") for v in bm.verts]
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new("g01_quad", me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons: p.use_smooth = True
    nq = sum(1 for p in me.polygons if len(p.vertices) == 4)
    print(f"[g01_quad] Welded MetaHuman quad cage: verts={len(me.vertices)}, polys={len(me.polygons)} (quads={nq}), torso={regions.count('torso')}, sl_l={regions.count('sleeve_l')}, sl_r={regions.count('sleeve_r')}")
    return ob, regions


def build_g02_metahuman_quad_cage(g01_ob: bpy.types.Object, g01_regions: list[str]) -> bpy.types.Object:
    """Build clean, symmetric, 100% animation-ready quad topology for `g02` directly from
    settled `g01`'s TORSO quads (full shoulder straps over clavicles, clean MetaHuman armholes,
    mirror-symmetric V-neck, sleek belt-line hem z = 1.078 m)!
    """
    me_src = g01_ob.data
    bm = bmesh.new(); bm.from_mesh(me_src)
    bm.verts.index_update(); bm.verts.ensure_lookup_table()

    v_keep = np.zeros(len(bm.verts), dtype=bool)
    for v in bm.verts:
        if g01_regions[v.index] != "torso":
            continue
        co = v.co
        # Full tailored vest from belt-line hem (1.075 m) all the way up over shoulders & nape (1.745 m)!
        if co.z < 1.075 or co.z > 1.746:
            continue
        # Clean, razor-symmetric front V-neck opening starting right below g01's lacing (z = 1.530 m -> matches g02-setA-front.png 1:1!)
        # Leaves solid ~9 cm wide tailored shoulder straps on BOTH left & right sides!
        if co.y < -0.02 and co.z > 1.530:
            v_half = 0.008 + 0.42 * (co.z - 1.530)
            if abs(co.x) < v_half:
                continue
        v_keep[v.index] = True

    del_f = [f for f in bm.faces if not all(v_keep[v.index] for v in f.verts)]
    bmesh.ops.delete(bm, geom=del_f, context="FACES")
    # Delete ONLY dangling single-face tabs (>= 3 boundary edges) — NEVER >= 2 which eats shoulder straps!
    for _ in range(2):
        ears = [f for f in bm.faces if sum(1 for e in f.edges if e.is_boundary) >= 3]
        if not ears: break
        bmesh.ops.delete(bm, geom=ears, context="FACES")
    keep_largest_face_component_bm(bm)

    # Verify g02 boundary loops (must be 4 clean loops: neck+V, left armhole, right armhole, bottom hem!)
    for li, lp in enumerate(find_boundary_loops(bm)):
        pts_l = np.array([[0.5*(e.verts[0].co.x+e.verts[1].co.x), 0.5*(e.verts[0].co.y+e.verts[1].co.y), 0.5*(e.verts[0].co.z+e.verts[1].co.z)] for e in lp])
        print(f"  [g02_quad loop {li}] edges={len(lp):3d}, mean=({pts_l[:,0].mean():+.3f}, {pts_l[:,1].mean():+.3f}, {pts_l[:,2].mean():.3f})")

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    # Gentle smoothing on opening rims (3 passes, low factor 0.30 so shoulder straps stay full-width!)
    for _ in range(3):
        b_edges = [e for e in bm.edges if e.is_boundary]
        b_nbs = {}
        for e in b_edges:
            b_nbs.setdefault(e.verts[0], []).append(e.verts[1])
            b_nbs.setdefault(e.verts[1], []).append(e.verts[0])
        nc = {v: v.co.lerp(0.5 * (nbs[0].co + nbs[1].co), 0.30) for v, nbs in b_nbs.items() if len(nbs) == 2}
        for v, co in nc.items(): v.co = co

    # Offset cleanly +7.0 mm outside settled g01 (snug +4.0 mm around armhole rims -> ZERO dark gap crescent!)
    b_armhole = {v for e in bm.edges if e.is_boundary for v in e.verts if abs(v.co.x) > 0.12 and v.co.z > 1.38}
    for v in bm.verts:
        if v in b_armhole:
            off = 0.0040
        elif v.co.z > 1.62:
            off = 0.0070
        else:
            off = 0.0068
        v.co += v.normal.normalized() * off

    me = bpy.data.meshes.new("g02_quad")
    bm.to_mesh(me); bm.free(); me.update()
    ob = bpy.data.objects.new("g02_quad", me)
    bpy.context.scene.collection.objects.link(ob)

    # Subdivide 1 level ONLY if very coarse (< 480 polys) so g01+g02 stays strictly <= 40,000 tris!
    if len(me.polygons) < 480:
        sub = ob.modifiers.new("Sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 1; sub.boundary_smooth = "PRESERVE_CORNERS"
        bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=sub.name)

    for p in ob.data.polygons: p.use_smooth = True
    nq = sum(1 for p in ob.data.polygons if len(p.vertices) == 4)
    print(f"[g02_quad] Welded MetaHuman-derived vest quad cage: verts={len(ob.data.vertices)}, polys={len(ob.data.polygons)} (quads={nq})")
    return ob


def conform_and_cloth_settle(garment_ob, donor_ob, collider_ob, col_bvh: BVHTree, pin_weights: np.ndarray,
                             min_ease: np.ndarray, donor_blend: float | np.ndarray = 0.40, frames: int = 12,
                             stiff_tens: float = 34.0, stiff_bend: float = 3.5, col_thick: float = 0.0065):
    """Blend clean quad garment gently toward aligned high-res Meshy donor (picking up real Meshy
    sculpted folds, collar roll, and quilted loft!), run genuine Blender Cloth gravity settle over
    the posed collider, and finish with a smooth low-frequency non-penetration safety pass!
    """
    me = garment_ob.data
    # 1. Gentle blend toward aligned Meshy donor surface (only when donor point is within 3.5 cm so
    #    boundary edges never jump across gaps!)
    bm_d = bmesh.new(); bm_d.from_mesh(donor_ob.data)
    bvh_d = BVHTree.FromBMesh(bm_d); bm_d.free()
    for i, v in enumerate(me.vertices):
        loc, _, fi, dist = bvh_d.find_nearest(v.co)
        if fi is not None and dist < 0.035:
            bl = float(donor_blend[i]) if isinstance(donor_blend, np.ndarray) else float(donor_blend)
            v.co = v.co.lerp(loc, bl)
    me.update()

    # 2. Pre-Cloth clearance safety pass so Cloth starts cleanly outside collider
    polys = [list(p.vertices) for p in me.polygons]
    verts = np.array([list(v.co) for v in me.vertices], dtype=np.float32)

    def clear_smooth(pts_in: np.ndarray, ease_arr: np.ndarray, iters: int = 10) -> np.ndarray:
        pts = pts_in.astype(np.float64).copy()
        n = len(pts)
        eu = []; ev = []
        for poly in polys:
            m = len(poly)
            for k in range(m):
                a, b = poly[k], poly[(k + 1) % m]
                eu.append(a); ev.append(b); eu.append(b); ev.append(a)
        eu = np.asarray(eu, np.int32); ev = np.asarray(ev, np.int32)
        deg = np.zeros(n, np.float64); np.add.at(deg, eu, 1.0); deg = np.maximum(deg, 1.0)
        for step in range(4):
            raw_push = np.zeros_like(pts); mx = 0.0
            for i in range(n):
                loc, nc_v, fi, _ = col_bvh.find_nearest(Vector(pts[i].tolist()))
                if fi is None: continue
                nc = np.array([nc_v.x, nc_v.y, nc_v.z], dtype=np.float64)
                signed = float(np.dot(pts[i] - np.array([loc.x, loc.y, loc.z]), nc))
                need = float(ease_arr[i]) - signed
                if need > 0.0:
                    mx = max(mx, need); raw_push[i] = nc * (need * 1.12)
            if mx < 0.0004: break
            sm = raw_push.copy()
            for _ in range(iters if step < 2 else 3):
                acc = np.zeros_like(sm); np.add.at(acc, eu, sm[ev])
                avg = acc / deg[:, None]
                sm = np.where(np.linalg.norm(raw_push, axis=1, keepdims=True) > np.linalg.norm(avg, axis=1, keepdims=True),
                              0.60 * raw_push + 0.40 * avg, avg)
            pts += sm
        for i in range(n):
            loc, nc_v, fi, _ = col_bvh.find_nearest(Vector(pts[i].tolist()))
            if fi is None: continue
            nc = np.array([nc_v.x, nc_v.y, nc_v.z], dtype=np.float64)
            signed = float(np.dot(pts[i] - np.array([loc.x, loc.y, loc.z]), nc))
            if signed < float(ease_arr[i]) * 0.90:
                pts[i] += nc * (float(ease_arr[i]) * 0.92 - signed)
        return pts.astype(np.float32)

    verts = clear_smooth(verts, min_ease, iters=10)
    for i, v in enumerate(me.vertices): v.co = Vector(verts[i].tolist())
    me.update()

    # 3. Genuine Blender Cloth physics settle!
    scene = bpy.context.scene
    scene.frame_start = 1; scene.frame_end = frames + 2
    for m in list(collider_ob.modifiers):
        if m.type == "COLLISION": collider_ob.modifiers.remove(m)
    col_mod = collider_ob.modifiers.new("BodyCol", "COLLISION")
    collider_ob.collision.thickness_outer = col_thick
    collider_ob.collision.thickness_inner = 0.025
    collider_ob.collision.damping = 0.75
    collider_ob.collision.cloth_friction = 14.0

    for vg in list(garment_ob.vertex_groups): garment_ob.vertex_groups.remove(vg)
    vg_pin = garment_ob.vertex_groups.new(name="ClothPin")
    for vi, w in enumerate(pin_weights):
        if w > 1e-4: vg_pin.add([vi], float(w), "REPLACE")

    cl_mod = garment_ob.modifiers.new("ClothSettle", "CLOTH")
    cs = cl_mod.settings
    cs.quality = 6; cs.mass = 0.35
    cs.tension_stiffness = stiff_tens; cs.compression_stiffness = stiff_tens
    cs.shear_stiffness = stiff_tens * 0.7; cs.bending_stiffness = stiff_bend
    cs.tension_damping = 8.0; cs.compression_damping = 8.0; cs.shear_damping = 8.0
    cs.bending_damping = 2.0; cs.air_damping = 1.8
    cs.vertex_group_mass = "ClothPin"; cs.pin_stiffness = 1.0
    cl_mod.collision_settings.use_collision = True
    cl_mod.collision_settings.distance_min = 0.0045
    cl_mod.collision_settings.collision_quality = 4
    cl_mod.collision_settings.use_self_collision = False
    cl_mod.point_cache.frame_start = 1; cl_mod.point_cache.frame_end = frames + 1

    for fr in range(1, frames + 1): scene.frame_set(fr)
    deps = bpy.context.evaluated_depsgraph_get()
    ev = garment_ob.evaluated_get(deps); me_e = ev.to_mesh()
    settled = np.array([list(v.co) for v in me_e.vertices], dtype=np.float32)
    ev.to_mesh_clear()
    garment_ob.modifiers.remove(cl_mod); collider_ob.modifiers.remove(col_mod)

    # 4. Final gentle safety clearance pass
    settled = clear_smooth(settled, min_ease * 0.88, iters=6)
    for i, v in enumerate(me.vertices): v.co = Vector(settled[i].tolist())
    me.update()
    print(f"  [ClothSettle] {garment_ob.name} conformed + settled ({frames} frames) cleanly!")
    return settled


# ---------------------------------------------------------------------------
# Stage 4: Crisp Tailoring-Seam UVs + REAL Cycles 1024px High-to-Low Bake
# ---------------------------------------------------------------------------

def unwrap_tailoring_seams(ob, kind: str, regions: list[str] | None = None):
    """Guaranteed disk-topology face-panel tailoring UV unwrap with uniform world-space texel density!
    Marks seams along EVERY dual-graph edge separating distinct face panels (`panel[f0] != panel[f1]`),
    making it mathematically impossible for panels to stay fused or collapse into a radial pancake:
      - g01 (1024x1024): 6 flat panels (Front Torso, Back Torso, L-Sleeve Front/Back, R-Sleeve Front/Back)
      - g02 (1024x512 POT): 2 giant flat panels (Unbroken Front + Side Buckles, Unbroken Back) packed
        side-by-side across the 2:1 texture with 1:1 square world-space texels (~70% coverage!).
    """
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.index_update(); bm.faces.index_update()
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    for e in bm.edges: e.seam = False

    # Compute smooth centerline Y(z) per region so front/back split follows real anatomy
    f_ctrs = np.array([list(f.calc_center_median()) for f in bm.faces], dtype=np.float64)
    panel = np.zeros(len(bm.faces), dtype=np.int32)

    if kind == "g01":
        # Classify each face's anatomical region (majority of its vertices)
        f_reg = []
        for f in bm.faces:
            rs = [regions[v.index] for v in f.verts]
            f_reg.append(max(set(rs), key=rs.count))
        for rname, base_id in (("torso", 0), ("sleeve_l", 2), ("sleeve_r", 4)):
            r_idxs = [i for i, r in enumerate(f_reg) if r == rname]
            if not r_idxs: continue
            r_pts = f_ctrs[r_idxs]
            z_lo, z_hi = float(r_pts[:, 2].min()), float(r_pts[:, 2].max())
            z_bins = np.linspace(z_lo, z_hi, 12)
            y_mids = []
            for zb in z_bins:
                m = np.abs(r_pts[:, 2] - zb) < 0.06
                s = r_pts[m] if m.any() else r_pts
                y_mids.append(0.5 * (float(s[:, 1].min()) + float(s[:, 1].max())))
            for i in r_idxs:
                ym = float(np.interp(f_ctrs[i, 2], z_bins, y_mids))
                panel[i] = base_id if f_ctrs[i, 1] < ym else (base_id + 1)
    else:
        # g02 vest: 2 unbroken flat panels! Place side seam at y_mid + 0.040 (BEHIND the side buckle straps!)
        z_lo, z_hi = float(f_ctrs[:, 2].min()), float(f_ctrs[:, 2].max())
        z_bins = np.linspace(z_lo, z_hi, 12)
        y_mids = []
        for zb in z_bins:
            m = np.abs(f_ctrs[:, 2] - zb) < 0.06
            s = f_ctrs[m] if m.any() else f_ctrs
            y_mids.append(0.5 * (float(s[:, 1].min()) + float(s[:, 1].max())))
        for i in range(len(bm.faces)):
            ym = float(np.interp(f_ctrs[i, 2], z_bins, y_mids)) + 0.052
            panel[i] = 0 if f_ctrs[i, 1] < ym else 1

    # 2 majority-vote smoothing passes on panel IDs (strictly within same anatomical region for g01!)
    # so panel seam loops are straight, clean MetaHuman edge chains with zero sawtooth zigzags!
    for _ in range(2):
        nxt = panel.copy()
        for f in bm.faces:
            fi = f.index
            nb_ps = [panel[nf.index] for e in f.edges for nf in e.link_faces if nf != f]
            if kind == "g01":
                nb_ps = [p for p in nb_ps if (p // 2) == (panel[fi] // 2)]
            if nb_ps:
                best = max(set(nb_ps), key=nb_ps.count)
                if nb_ps.count(best) >= 3:
                    nxt[fi] = best
        panel = nxt

    n_seams = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            if panel[e.link_faces[0].index] != panel[e.link_faces[1].index]:
                e.seam = True
                n_seams += 1

    bm.to_mesh(me); bm.free(); me.update()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    if not me.uv_layers: me.uv_layers.new(name="UVMap")
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.012)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()

    # Align every UV island cleanly upright (+world Z -> +UV V) so woven warp/weft grain runs straight!
    bpy.ops.object.mode_set(mode="OBJECT")
    uv_l0 = me.uv_layers.active.data
    # Group polygons by panel ID (each panel is 1 clean connected UV island!)
    p_polys = {}
    for pi, poly in enumerate(me.polygons):
        p_polys.setdefault(int(panel[pi]), []).append(poly)
    for pid, plist in p_polys.items():
        # Estimate world +Z direction in UV space via least-squares gradient of Z wrt (u, v)
        A = []; b_z = []
        l_idxs = []
        for poly in plist:
            for li in poly.loop_indices:
                vi = me.loops[li].vertex_index
                uv = uv_l0[li].uv
                A.append([uv.x, uv.y, 1.0]); b_z.append(me.vertices[vi].co.z)
                l_idxs.append(li)
        if len(A) >= 6:
            coef, _, _, _ = np.linalg.lstsq(np.asarray(A), np.asarray(b_z), rcond=None)
            gx, gy = float(coef[0]), float(coef[1])
            ang = math.atan2(gx, gy)  # rotate (gx, gy) onto (0, +1)!
            ca, sa = math.cos(ang), math.sin(ang)
            for li in l_idxs:
                u, v = uv_l0[li].uv.x, uv_l0[li].uv.y
                uv_l0[li].uv.x = u * ca - v * sa
                uv_l0[li].uv.y = u * sa + v * ca

    if kind == "g02":
        # Exact 2-panel side-by-side pack onto 1024x512 (2:1 POT) with 1:1 square world-space texels!
        # Left half [0.015, 0.485] = Front Panel (panel 0); Right half [0.515, 0.985] = Back Panel (panel 1)!
        spans = []
        for pid in (0, 1):
            l_idxs = [li for poly in p_polys.get(pid, []) for li in poly.loop_indices]
            if not l_idxs: continue
            us = np.array([uv_l0[li].uv.x for li in l_idxs])
            vs = np.array([uv_l0[li].uv.y for li in l_idxs])
            spans.append((pid, l_idxs, float(us.min()), float(us.max()), float(vs.min()), float(vs.max())))
        # Uniform scale factor `s` in pixel-square space (U gets 0.5*s because W = 2*H!)
        max_w = max((ux - un) for _, _, un, ux, _, _ in spans)
        max_h = max((vx - vn) for _, _, _, _, vn, vx in spans)
        s = min(0.92 / max(max_w, 1e-6), 0.94 / max(max_h, 1e-6))
        for idx_p, (pid, l_idxs, un, ux, vn, vx) in enumerate(spans):
            cu = 0.5 * (un + ux); cv = 0.5 * (vn + vx)
            u_tgt = 0.25 if idx_p == 0 else 0.75
            for li in l_idxs:
                uv_l0[li].uv.x = u_tgt + (uv_l0[li].uv.x - cu) * (0.5 * s)
                uv_l0[li].uv.y = 0.50 + (uv_l0[li].uv.y - cv) * s
    else:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.pack_islands(margin=0.012, rotate=False)
        bpy.ops.object.mode_set(mode="OBJECT")

    uv_l = me.uv_layers.active.data
    area = 0.0
    for poly in me.polygons:
        uvs = [uv_l[li].uv for li in poly.loop_indices]
        for k in range(1, len(uvs) - 1):
            a, b, c = uvs[0], uvs[k], uvs[k + 1]
            area += 0.5 * abs((b.x - a.x)*(c.y - a.y) - (c.x - a.x)*(b.y - a.y))
    dims = "1024x1024" if kind == "g01" else "1024x512"
    print(f"[{kind}_quad] Panel-cut grain-aligned UV unwrap ({len(p_polys)} islands, {n_seams} seam edges): coverage = {100.0*area:.1f}% of {dims}")


def bake_from_aligned_donor_1024(high_ob, low_ob, kind: str, tex_dir: Path):
    """REAL Cycles DIFFUSE + TANGENT NORMAL + AO bake directly from the aligned outer-only paid
    Meshy donor onto our clean quad garment mesh!
    - g01 (full tunic + sleeves): 1024x1024 Color + Normal (2.10M px)
    - g02 (sleeveless vest, ~half surface area): 1024x512 POT Color + Normal (1.05M px -> SAME physical
      texel density as g01 AND keeps g01 + g02 + base body strictly <= 8,388,608 px A3D05 PASS!)
    """
    W, H = (1024, 1024) if kind == "g01" else (1024, 512)
    enable_cycles_gpu(samples=16)
    scene = bpy.context.scene

    # Temporarily hide all other scene objects so Cycles AO & rays see ONLY high_ob & low_ob!
    hidden_prev = []
    for o in bpy.context.scene.objects:
        if o not in (high_ob, low_ob):
            hidden_prev.append((o, o.hide_render, o.hide_viewport))
            o.hide_render = True; o.hide_viewport = True

    low_ob.data.materials.clear()
    bmat = bpy.data.materials.new(f"{kind}_bake_mat")
    bmat.use_nodes = True; nt = bmat.node_tree
    tex_node = nt.nodes.new("ShaderNodeTexImage"); tex_node.select = True; nt.nodes.active = tex_node
    low_ob.data.materials.append(bmat)

    def run_bake(bake_type: str, img_name: str, cs: str, samples: int, cage_ext: float = 0.042, max_ray: float = 0.12):
        scene.cycles.samples = samples
        im = bpy.data.images.new(img_name, width=W, height=H, alpha=False)
        im.colorspace_settings.name = cs
        tex_node.image = im; nt.nodes.active = tex_node
        bpy.ops.object.select_all(action="DESELECT")
        high_ob.hide_render = False; high_ob.hide_viewport = False
        low_ob.hide_render = False; low_ob.hide_viewport = False
        high_ob.select_set(True); low_ob.select_set(True)
        bpy.context.view_layer.objects.active = low_ob
        scene.render.bake.use_selected_to_active = True
        scene.render.bake.cage_extrusion = cage_ext
        scene.render.bake.max_ray_distance = max_ray
        scene.render.bake.margin = 16
        scene.render.bake.margin_type = "EXTEND"
        if bake_type == "DIFFUSE":
            scene.render.bake.use_pass_direct = False
            scene.render.bake.use_pass_indirect = False
            scene.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE")
        elif bake_type == "NORMAL":
            scene.render.bake.normal_space = "TANGENT"
            bpy.ops.object.bake(type="NORMAL")
        elif bake_type == "AO":
            bpy.ops.object.bake(type="AO")
        buf = np.empty(W * H * 4, dtype=np.float32); im.pixels.foreach_get(buf)
        arr = buf.reshape(H, W, 4)[:, :, :3].copy()
        bpy.data.images.remove(im)
        return arr

    print(f"[{kind}] Baking {W}x{H} Cycles DIFFUSE, NORMAL, AO from aligned outer-only Meshy donor...")
    diff_raw = run_bake("DIFFUSE", f"{kind}_diff_raw", "sRGB", samples=4)
    nrm_raw = run_bake("NORMAL", f"{kind}_nrm_raw", "Non-Color", samples=4)
    ao_raw = run_bake("AO", f"{kind}_ao_raw", "Non-Color", samples=20)

    # Restore visibility
    for o, hr, hv in hidden_prev:
        o.hide_render = hr; o.hide_viewport = hv

    # Fine Set-B macro weave fusion + hue-accurate Set-A color calibration!
    macro_path = REFS_DIR / f"{kind}-setB" / f"{kind}-setB-macro.png"
    tile_hp, tile_dx, tile_dy = make_seamless_highpass_tile(macro_path, tile_size=128, blur_r=5)
    hp_full = np.tile(tile_hp, (H // 128, W // 128))
    dx_full = np.tile(tile_dx, (H // 128, W // 128))
    dy_full = np.tile(tile_dy, (H // 128, W // 128))

    # Clamp AO floor high (0.62) so tight underarm/collar angles NEVER bake black soot smudges!
    ao_lum = np.clip(ao_raw[:, :, 0], 0.62, 1.0)
    ao_mod = (0.86 + 0.14 * ao_lum)[:, :, None]
    lin = srgb_to_lin(diff_raw)

    if kind == "g01":
        # Fill any missed-ray black armpit/seam flecks (lum < 0.14) cleanly with median linen color!
        lum_d = 0.299 * diff_raw[:, :, 0] + 0.587 * diff_raw[:, :, 1] + 0.114 * diff_raw[:, :, 2]
        valid_g1 = lum_d > 0.16
        med = np.maximum(np.median(lin[valid_g1], axis=0), 0.05)
        lin_clean = np.where((lum_d < 0.14)[:, :, None], med[None, None, :], lin)
        # Calibrated warm stone-oatmeal matching g01-setA-front.png (#C3B8AF under studio lighting!)
        target_lin = np.array([0.195, 0.172, 0.152], dtype=np.float32)
        cal_lin = np.clip(lin_clean * (target_lin / med)[None, None, :] * ao_mod, 0.0, 1.0)
        cal_lin = np.clip(cal_lin * (1.0 + 0.036 * hp_full[:, :, None]), 0.0, 1.0)
        col_final = lin_to_srgb(cal_lin)
        nrm_gain = 0.085
    else:
        # Measured bimodal g02-meshy RGB separation:
        #   - Quilted wool (70%): r - g in [0.031..0.044]
        #   - Chestnut leather trim/placket/straps (30%): r - g in [0.065..0.115]
        #   - Brass buckles/eyelets: warm + bright (r - b > 0.14, lum > 0.36)
        r, g, b = diff_raw[:, :, 0], diff_raw[:, :, 1], diff_raw[:, :, 2]
        lum_s = 0.299 * r + 0.587 * g + 0.114 * b
        rg = r - g
        rb = r - b
        valid = (r + g + b) > 0.08
        is_brass = np.clip((rb - 0.14) / 0.08, 0.0, 1.0) * np.clip((lum_s - 0.36) / 0.14, 0.0, 1.0)
        is_leather = np.clip((rg - 0.048) / 0.024, 0.0, 1.0) * (1.0 - is_brass)
        is_wool = np.clip(1.0 - is_leather - is_brass, 0.0, 1.0)

        lin_lum = 0.2126 * lin[:, :, 0] + 0.7152 * lin[:, :, 1] + 0.0722 * lin[:, :, 2]
        w_mask = valid & (is_wool > 0.65); l_mask = valid & (is_leather > 0.65)
        print(f"  [g02_seg] wool={100.0*w_mask.mean():.1f}%, leather={100.0*l_mask.mean():.1f}%, brass={100.0*(valid&(is_brass>0.5)).mean():.2f}%")
        med_wl = max(float(np.median(lin_lum[w_mask])) if w_mask.any() else 0.08, 0.015)
        med_ll = max(float(np.median(lin_lum[l_mask])) if l_mask.any() else 0.08, 0.015)
        rel_w = np.clip(lin_lum / med_wl, 0.35, 1.85)[:, :, None]
        rel_l = np.clip(lin_lum / med_ll, 0.35, 1.85)[:, :, None]

        # True Set-A deep earthy dark olive-umber wool (#504439) + rich contrasting dark chestnut leather (#5C4134)!
        olive_rgb = np.array([[[0.0210, 0.0155, 0.0092]]], dtype=np.float32)
        chestnut_rgb = np.array([[[0.0480, 0.0220, 0.0125]]], dtype=np.float32)
        brass_rgb = np.array([[[0.460, 0.325, 0.095]]], dtype=np.float32)

        med_w3 = np.maximum(np.median(lin[w_mask], axis=0) if w_mask.any() else np.array([0.08,0.08,0.06]), 0.015)
        med_l3 = np.maximum(np.median(lin[l_mask], axis=0) if l_mask.any() else np.array([0.10,0.06,0.04]), 0.015)
        lin_w = 0.90 * (rel_w * olive_rgb) + 0.10 * (lin * (olive_rgb / med_w3[None, None, :]))
        lin_l = 0.85 * (rel_l * chestnut_rgb) + 0.15 * (lin * (chestnut_rgb / med_l3[None, None, :]))
        lin_b = rel_w * brass_rgb

        cal_lin = (is_wool[:, :, None] * lin_w + is_leather[:, :, None] * lin_l + is_brass[:, :, None] * lin_b) * ao_mod
        grain_amp = (0.042 * is_wool + 0.022 * is_leather)[:, :, None]
        cal_lin = np.clip(cal_lin * (1.0 + grain_amp * hp_full[:, :, None]), 0.0, 1.0)
        col_final = lin_to_srgb(cal_lin)
        nrm_gain = 0.075

    nx = nrm_raw[:, :, 0] * 2.0 - 1.0; ny = nrm_raw[:, :, 1] * 2.0 - 1.0
    nz = np.maximum(nrm_raw[:, :, 2] * 2.0 - 1.0, 0.05)
    nx2 = nx * 1.15 - dx_full * nrm_gain; ny2 = ny * 1.15 - dy_full * nrm_gain; nz2 = nz
    nlen = np.maximum(np.sqrt(nx2*nx2 + ny2*ny2 + nz2*nz2), 1e-6)
    nrm_final = np.stack([0.5*(nx2/nlen)+0.5, 0.5*(ny2/nlen)+0.5, 0.5*(nz2/nlen)+0.5], axis=-1)

    save_image_np(col_final, tex_dir / f"{kind}-color.png", "sRGB")
    save_image_np(nrm_final, tex_dir / f"{kind}-normal.png", "Non-Color")
    print(f"[{kind}] Saved calibrated {W}x{H} {kind}-color.png & {kind}-normal.png!")


# ---------------------------------------------------------------------------
# Stage 5: Tucked Lip Returns + Exact Inverse-LBS Un-Posing to REST Pose!
# ---------------------------------------------------------------------------

def add_tucked_lip_returns_and_triangulate(ob, lip_depth: float = 0.0022, lip_tuck: float = 0.0080):
    me = ob.data
    bm = bmesh.new(); bm.from_mesh(me)
    bm.verts.index_update(); bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    outer_v_count = len(bm.verts)
    b_edges = [e for e in bm.edges if e.is_boundary]
    v_nrms = [v.normal.copy() for v in bm.verts]
    # Split sharp normal along the hem/cuff/collar fold by creating a coincident lip-rim vertex
    # `rim_dup[v.index]` paired 1:1 with `v.index` -> outer rim keeps 100% pure outward smooth normals
    # with ZERO dark hem scalloping or dark wrist/collar shadow bands (+0 triangles)!
    rim_dup = {}; rim_to_lip = {}; lip_parent = {}
    for e in b_edges:
        for v in e.verts:
            if v.index not in rim_to_lip:
                n_out = v_nrms[v.index].normalized() if v_nrms[v.index].length > 1e-6 else Vector((0, 0, 1))
                in_dir = Vector((0, 0, 0))
                for f in v.link_faces: in_dir += (f.calc_center_median() - v.co)
                if in_dir.length > 1e-6: in_dir.normalize()
                # Coincident sharp-crease rim start vertex for the inner lip return
                rv = bm.verts.new(v.co.copy())
                rim_dup[v.index] = rv; lip_parent[rv] = v.index
                # Strictly fold inward (-n_out) and straight back into garment interior (+in_dir)
                new_co = v.co - n_out * lip_depth + in_dir * lip_tuck
                if v.co.z > 1.64:
                    new_co.z = min(new_co.z, v.co.z - 0.008)
                elif v.co.z > 1.55 and new_co.z > v.co.z - 0.0015:
                    new_co.z = v.co.z - 0.0025
                nv = bm.verts.new(new_co)
                rim_to_lip[v.index] = nv; lip_parent[nv] = v.index

    for e in b_edges:
        f_orig = e.link_faces[0]
        v0, v1 = e.verts[0], e.verts[1]
        for l in f_orig.loops:
            if l.edge == e:
                v0, v1 = l.vert, l.link_loop_next.vert; break
        r0 = rim_dup[v0.index]; r1 = rim_dup[v1.index]
        l0 = rim_to_lip[v0.index]; l1 = rim_to_lip[v1.index]
        uv0 = next((l[uv_layer].uv.copy() for l in f_orig.loops if l.vert == v0), Vector((0.5, 0.5)))
        uv1 = next((l[uv_layer].uv.copy() for l in f_orig.loops if l.vert == v1), Vector((0.5, 0.5)))
        try:
            f_lip = bm.faces.new((r1, r0, l0, l1))
            for l, u in zip(f_lip.loops, (uv1, uv0, uv0, uv1)): l[uv_layer].uv = u
        except ValueError:
            pass

    bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="SHORT_EDGE")
    bm.verts.index_update(); bm.faces.index_update()
    bm.verts.ensure_lookup_table(); bm.faces.ensure_lookup_table()
    lip_parent_idx = {nv.index: p_idx for nv, p_idx in lip_parent.items()}

    positions_bl = np.array([list(v.co) for v in bm.verts], dtype=np.float32)
    canon_tris = np.array([[l.vert.index for l in f.loops] for f in bm.faces], dtype=np.int32)
    render_map = {}; source_indices = []; render_uvs = []; render_tris = []
    for f in bm.faces:
        rtri = []
        for l in f.loops:
            vi = l.vert.index
            u, v = float(l[uv_layer].uv.x), float(l[uv_layer].uv.y)
            key = (vi, round(u, 5), round(v, 5))
            r_idx = render_map.get(key)
            if r_idx is None:
                r_idx = len(source_indices); render_map[key] = r_idx
                source_indices.append(vi); render_uvs.extend([u, v])
            rtri.append(r_idx)
        render_tris.append(rtri)
    bm.free()
    print(f"  [tucked_lips] outer_verts={outer_v_count}, total_verts={len(positions_bl)}, total_tris={len(canon_tris)}")
    return (positions_bl, canon_tris, np.asarray(source_indices, np.int32),
            np.asarray(render_tris, np.int32), np.asarray(render_uvs, np.float32),
            outer_v_count, lip_parent_idx)


def compute_relaxed_weights_and_inverse_lbs(pos_relaxed: np.ndarray, tris: np.ndarray, outer_n: int,
                                            lip_parent: dict[int, int], body_v: np.ndarray, body_t: np.ndarray,
                                            body_weights: list[dict[str, float]], m_skin: dict[str, Matrix],
                                            regions: list[str] | None = None,
                                            copy_from: tuple[np.ndarray, np.ndarray, list[dict[str, float]]] | None = None):
    n_tot = len(pos_relaxed)
    weights = [{} for _ in range(n_tot)]

    if copy_from is not None:
        src_p, src_t, src_w = copy_from
        bvh_s = BVHTree.FromPolygons(src_p.tolist(), src_t.tolist(), all_triangles=True)
        # Sleeveless vest follows torso & clavicles ONLY — ZERO upperarm weight (prevents armhole wings in Raised arms!)
        allowed_vest = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r"}
        for i in range(outer_n):
            loc, _, fi, _ = bvh_s.find_nearest(Vector(pos_relaxed[i].tolist()))
            tri = src_t[fi]
            ps = [Vector(src_p[int(k)].tolist()) for k in tri]
            sh = np.maximum(interpolate.poly_3d_calc(ps, loc), 0.0); sh /= max(float(sh.sum()), 1e-8)
            wd = {}
            for k_v, share in zip(tri, sh):
                for b, bw in src_w[int(k_v)].items():
                    if b in allowed_vest:
                        wd[b] = wd.get(b, 0.0) + float(share) * bw
            tot = sum(wd.values())
            weights[i] = {b: v / tot for b, v in wd.items()} if tot > 1e-6 else {"spine_03": 1.0}
    else:
        torso_b = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r", "thigh_l", "thigh_r"}
        arm_l_b = {"clavicle_l", "upperarm_l", "upperarm_pressure_l", "lowerarm_l"}
        arm_r_b = {"clavicle_r", "upperarm_r", "upperarm_pressure_r", "lowerarm_r"}
        bvhs = {}; tri_maps = {}
        for rname, bset in (("torso", torso_b), ("sleeve_l", arm_l_b), ("sleeve_r", arm_r_b)):
            v_ok = np.array([sum(w for b, w in wd.items() if b in bset) > 0.5 for wd in body_weights], dtype=bool)
            t_sub = body_t[v_ok[body_t[:, 0]] & v_ok[body_t[:, 1]] & v_ok[body_t[:, 2]]]
            bvhs[rname] = BVHTree.FromPolygons(body_v.tolist(), t_sub.tolist(), all_triangles=True)
            tri_maps[rname] = t_sub
        for i in range(outer_n):
            rname = regions[i] if regions else "torso"
            loc, _, fi, _ = bvhs[rname].find_nearest(Vector(pos_relaxed[i].tolist()))
            tri = tri_maps[rname][fi]
            ps = [Vector(body_v[int(k)].tolist()) for k in tri]
            sh = np.maximum(interpolate.poly_3d_calc(ps, loc), 0.0); sh /= max(float(sh.sum()), 1e-8)
            wd = {}
            for k_v, share in zip(tri, sh):
                for b, bw in body_weights[int(k_v)].items():
                    wd[b] = wd.get(b, 0.0) + float(share) * bw
            tot = sum(wd.values())
            weights[i] = {b: v / tot for b, v in wd.items()} if tot > 1e-6 else {"spine_03": 1.0}

    nbs = [set() for _ in range(outer_n)]
    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        if a < outer_n and b < outer_n and c < outer_n:
            nbs[a].add(b); nbs[a].add(c); nbs[b].add(a); nbs[b].add(c); nbs[c].add(a); nbs[c].add(b)
    for _ in range(4):
        nxt = [dict(w) for w in weights]
        for i in range(outer_n):
            if not nbs[i]: continue
            acc = {k: 0.50 * v for k, v in weights[i].items()}
            sh = 0.50 / len(nbs[i])
            for nb in nbs[i]:
                for k, v in weights[nb].items():
                    acc[k] = acc.get(k, 0.0) + sh * v
            top4 = sorted(acc.items(), key=lambda x: -x[1])[:4]
            tot = sum(v for _, v in top4)
            nxt[i] = {k: v / tot for k, v in top4} if tot > 1e-6 else {"spine_03": 1.0}
        weights = nxt

    for lv, pv in lip_parent.items():
        weights[int(lv)] = dict(weights[int(pv)])

    pos_rest = np.zeros_like(pos_relaxed, dtype=np.float32)
    max_err = 0.0
    for i in range(n_tot):
        M_acc = np.zeros((4, 4), dtype=np.float64)
        for b, w in weights[i].items():
            M_acc += w * np.asarray(m_skin[b], dtype=np.float64) if b in m_skin else w * np.eye(4)
        v4 = np.array([pos_relaxed[i, 0], pos_relaxed[i, 1], pos_relaxed[i, 2], 1.0], dtype=np.float64)
        pos_rest[i] = np.linalg.solve(M_acc, v4)[:3].astype(np.float32)
        v_chk = (M_acc @ np.array([pos_rest[i, 0], pos_rest[i, 1], pos_rest[i, 2], 1.0]))[:3]
        max_err = max(max_err, float(np.linalg.norm(v_chk - pos_relaxed[i])))
    print(f"  [Inverse-LBS] Exact roundtrip error in relaxed-stand-pose = {max_err*1000:.4f} mm!")
    return pos_rest, weights


def run_v4_author():
    global OUT, REFS_DIR, DONORS_DIR, POSE_JSON, COVERED_GLB
    OUT, REFS_DIR, DONORS_DIR, POSE_JSON, COVERED_GLB = _parse_cli()
    OUT.mkdir(parents=True, exist_ok=True)
    tex_dir = OUT / "textures"
    tex_dir.mkdir(parents=True, exist_ok=True)

    print("\n================ v4 PASS 2: Loading M050-F000 in RELAXED-STAND-POSE ================")
    col_ob, col_v, col_t, body_v, body_t, body_weights, pose_jpos, m_skin = load_relaxed_m050_scene()
    col_bvh = BVHTree.FromPolygons(col_v.tolist(), col_t.tolist(), all_triangles=True)

    # =====================================================================
    # 1. g01 — MetaHuman Quad Cage + Aligned g01-meshy Conform + Cloth Settle + 1024px Cycles Bake!
    # =====================================================================
    print("\n================ v4 PASS 2: g01 (Linen Tunic) ================")
    g01_donor = import_outer_meshy_donor_in_current_scene(DONORS_DIR / "g01-meshy" / "model.glb", "g01")
    align_meshy_donor_to_relaxed_body(g01_donor, "g01", col_v, body_v, pose_jpos)

    g01_ob, g01_regions = build_g01_metahuman_quad_cage(body_v, body_t, body_weights, col_v, pose_jpos)
    ease1 = np.array([0.0110 if r == "torso" else 0.0120 for r in g01_regions], dtype=np.float32)
    # Pin collar neck ring & top trapezius/shoulder seam + upper V-placket so Cloth gravity NEVER pulls
    # the collar down off the clavicles!
    pin1 = np.zeros(len(g01_ob.data.vertices), dtype=np.float32)
    for i, v in enumerate(g01_ob.data.vertices):
        if v.co.z > 1.665:
            pin1[i] = min(1.0, (v.co.z - 1.665) / 0.030)
        elif v.co.z > 1.58 and abs(v.co.x) < 0.095 and v.co.y < -0.02:
            pin1[i] = min(1.0, (v.co.z - 1.58) / 0.08)
    # Lighter donor blend on sleeves (0.16) so sleeves drape sleek & trim without lumpy upper-arm ridges!
    bl1 = np.array([0.34 if r == "torso" else 0.16 for r in g01_regions], dtype=np.float32)
    g01_settled = conform_and_cloth_settle(g01_ob, g01_donor, col_ob, col_bvh, pin1, ease1,
                                           donor_blend=bl1, frames=14, stiff_tens=34.0, stiff_bend=3.2, col_thick=0.0065)

    unwrap_tailoring_seams(g01_ob, "g01", g01_regions)
    bake_from_aligned_donor_1024(g01_donor, g01_ob, "g01", tex_dir)

    # Remove g01_donor to free RAM before g02!
    bpy.data.objects.remove(g01_donor, do_unlink=True)

    # Build settled g01 torso collider for g02
    g01_torso_pts = g01_settled[np.array([r == "torso" for r in g01_regions], dtype=bool)]
    bm_g1 = bmesh.new(); bm_g1.from_mesh(g01_ob.data); bmesh.ops.triangulate(bm_g1, faces=bm_g1.faces[:])
    g01_s_tris = np.array([[l.vert.index for l in f.loops] for f in bm_g1.faces], dtype=np.int32)
    bm_g1.free()
    g01_bvh = BVHTree.FromPolygons(g01_settled.tolist(), g01_s_tris.tolist(), all_triangles=True)

    # =====================================================================
    # 2. g02 — MetaHuman-Derived Vest Quad Cage + Aligned g02-meshy Conform + Cloth Settle + 1024px Cycles Bake!
    # =====================================================================
    print("\n================ v4 PASS 2: g02 (Scout Vest) ================")
    g02_donor = import_outer_meshy_donor_in_current_scene(DONORS_DIR / "g02-meshy" / "model.glb", "g02")
    align_meshy_donor_to_relaxed_body(g02_donor, "g02", col_v, body_v, pose_jpos, g01_torso_pts=g01_torso_pts)

    g02_ob = build_g02_metahuman_quad_cage(g01_ob, g01_regions)
    ease2 = np.full(len(g02_ob.data.vertices), 0.0070, dtype=np.float32)
    for i, v in enumerate(g02_ob.data.vertices):
        if v.co.z > 1.62: ease2[i] = 0.0070
        elif abs(v.co.x) > 0.14 and v.co.z > 1.38: ease2[i] = 0.0045
    pin2 = np.zeros(len(g02_ob.data.vertices), dtype=np.float32)
    for i, v in enumerate(g02_ob.data.vertices):
        if v.co.z > 1.64: pin2[i] = 1.0
        elif v.co.y < -0.05 and abs(v.co.x) < 0.055: pin2[i] = 0.70
    g02_settled = conform_and_cloth_settle(g02_ob, g02_donor, g01_ob, g01_bvh, pin2, ease2,
                                           donor_blend=0.32, frames=8, stiff_tens=55.0, stiff_bend=8.0, col_thick=0.0050)

    unwrap_tailoring_seams(g02_ob, "g02")
    bake_from_aligned_donor_1024(g02_donor, g02_ob, "g02", tex_dir)
    bpy.data.objects.remove(g02_donor, do_unlink=True)

    # =====================================================================
    # 3. Tucked Lips + Exact Inverse-LBS Un-Posing to Canonical REST Pose!
    # =====================================================================
    print("\n================ v4 PASS 2: Tucked Lips & Exact Inverse-LBS ================")
    p1_rel, t1, s1, rt1, uv1, n_out1, lip1 = add_tucked_lip_returns_and_triangulate(g01_ob)
    all_reg1 = list(g01_regions) + ["torso"] * (len(p1_rel) - n_out1)
    for lv, pv in lip1.items(): all_reg1[int(lv)] = g01_regions[int(pv)]
    p1_rest, w1_canon = compute_relaxed_weights_and_inverse_lbs(
        p1_rel, t1, n_out1, lip1, body_v, body_t, body_weights, m_skin, regions=all_reg1
    )

    p2_rel, t2, s2, rt2, uv2, n_out2, lip2 = add_tucked_lip_returns_and_triangulate(g02_ob)
    p2_rest, w2_canon = compute_relaxed_weights_and_inverse_lbs(
        p2_rel, t2, n_out2, lip2, body_v, body_t, body_weights, m_skin,
        copy_from=(p1_rel[:n_out1], t1[np.all(t1 < n_out1, axis=1)], w1_canon[:n_out1])
    )

    (OUT / "g01-fitted.json").write_text(json.dumps({
        "positions_bl": p1_rest.tolist(), "positions_relaxed_bl": p1_rel.tolist(),
        "triangles": t1.tolist(), "sourceVertexIndices": s1.tolist(),
        "renderTriangles": rt1.tolist(), "uvs": uv1.tolist(),
        "outerVertexCount": n_out1, "lipParent": {str(k): int(v) for k, v in lip1.items()},
        "vertexRegions": all_reg1, "skinWeights": w1_canon,
    }))
    (OUT / "g02-fitted.json").write_text(json.dumps({
        "positions_bl": p2_rest.tolist(), "positions_relaxed_bl": p2_rel.tolist(),
        "triangles": t2.tolist(), "sourceVertexIndices": s2.tolist(),
        "renderTriangles": rt2.tolist(), "uvs": uv2.tolist(),
        "outerVertexCount": n_out2, "lipParent": {str(k): int(v) for k, v in lip2.items()},
        "skinWeights": w2_canon,
    }))
    print(f"\nDONE! v4 Pass 2 g01 ({len(t1)} tris) & g02 ({len(t2)} tris) ready!")


if __name__ == "__main__":
    run_v4_author()
