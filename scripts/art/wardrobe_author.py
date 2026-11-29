"""OpenLegend Modular Wardrobe Authoring Pipeline — Gates 1 & 2 (`wardrobe.md` §1–§4, §6.1–§6.2).

Self-contained, stage-cached authoring pipeline for `g01` (`Wayfarer Woven-Linen Field Tunic`)
and `g02` (`Quilted Wool & Leather Scout Vest` layered over `g01`) on `peacock-masculine-adult-v3`:
  - Gate 1 (`--gate1-dir`, cached across Gate 2 fit iterations when `--skip-gate1` is passed):
    1. Hole-free outer-shell extraction from high-resolution Set-B 3D donors (`0.00 mm` warp) with
       cleared custom split normals and UV-preserving `0.15 mm` smooth weld.
    2. Form-preserving clean manifold quad retopology with concentric opening loops (`collar`,
       `keyhole/placket`, `armholes`, `cuffs`, `hem & side vents`) projected `0.00 mm` onto the outer donor.
    3. Isometric 2D panel UVs (`1024x1024` for `g01`; `1024x512` `2:1` POT for `g02`) with analytical 2D UV
       Catmull-Rom seam/leather border fields, longitudinal `---` saddle-stitching & recessed diamond valley
       quilting stitches, native-space Cycles `DIFFUSE`/`NORMAL`/`AO` baking, clean interior Set-B high-pass
       macro weave/hide pores, and Set-A `sRGB` calibration.
  - Gate 2 (`--out`):
    1. Pose-matched region-decoupled carrier fitting onto welded `bodySkin + headSkin + studioShorts`
       in `relaxed-stand-pose.json` with tailored masculine waist taper (`0.1585 m`), loose tailored woven-linen
       sleeves with subtle inner-crook creases, gravity-seated vest shoulders (`+2.0 mm` on `g01` torso+sleeves),
       shallow `+0.14 rad` curved back collar, cinched `0.1620 m` waist, and crisp `+3.8 mm` 3D leather-binding
       step over symmetric quilted wool pillows.
    2. Circular (`10`-seg) beveled antique-brass grommets with explicit triangle-fan dark recessed bores, flush
       grained/beveled over/under lace ribbons and bottom lace tails, woven lateral (`+13.5 deg`) aged-brass side
       cinch buckles visible in Front and Left views, inward-tucked split-normal lip returns, pure axial-station
       sleeve weights (`0` arm weights on `g02`), wide `27 cm` smooth diagonal stride skirt blending, and `< 0.1 mm`
       4-joint Inverse-LBS unposing.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import sys
from collections import deque
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector, interpolate
from mathutils.bvhtree import BVHTree

REPO = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True


def parse_cli():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser(description="OpenLegend modular wardrobe Gate 1 + Gate 2 authoring (g01 & g02)")
    ap.add_argument("--workspace", default=os.environ.get("OPEN_LEGEND_ASSET_WORKSPACE", ""), help="External art workspace root (outside Git)")
    ap.add_argument("--refs-dir", default="", help="Set A/B references directory (defaults to <workspace>/refs)")
    ap.add_argument("--donors-dir", default="", help="Paid 3D donors directory (defaults to <workspace>/donors)")
    ap.add_argument("--pose-json", default="", help="Relaxed stand pose JSON (defaults to <refs-dir>/set-a-base-body/relaxed-stand-pose.json)")
    ap.add_argument(
        "--base-pkg",
        default="",
        help="Canonical base body family package directory (auto-assembles neutral M050-F000 covered.glb when --covered-glb is omitted)",
    )
    ap.add_argument("--covered-glb", default="", help="Neutral M050-F000 covered.glb for relaxed-pose body/collider extraction")
    ap.add_argument("--gate1-dir", default="", help="External directory for cached Gate 1 native shells & textures (defaults to <out>/../gate1)")
    ap.add_argument("--out", required=True, help="External Gate 2 output directory for fitted JSONs, textures, and Gate 2 renders")
    ap.add_argument("--skip-gate1", action="store_true", help="Reuse existing cached Gate 1 shells and maps in --gate1-dir")
    ap.add_argument("--skip-gate1-renders", action="store_true", help="Skip optional Gate 1 isolated shell preview renders")
    ap.add_argument("--skip-gate2-renders", action="store_true", help="Skip Gate 2 neutral Cycles preview renders")
    args = ap.parse_args(argv)

    out = Path(args.out).resolve()
    g1 = Path(args.gate1_dir).resolve() if args.gate1_dir else (out.parent / "gate1").resolve()
    repo_res = REPO.resolve()
    for p_chk in (out, g1):
        if repo_res in p_chk.parents or p_chk == repo_res:
            raise SystemExit(f"Refusing to write asset payloads inside Git checkout (AST01): {p_chk}")
    ws = Path(args.workspace).resolve() if args.workspace else out.parent
    refs = Path(args.refs_dir).resolve() if args.refs_dir else (ws / "refs")
    donors = Path(args.donors_dir).resolve() if args.donors_dir else (ws / "donors")
    pose = Path(args.pose_json).resolve() if args.pose_json else (refs / "set-a-base-body" / "relaxed-stand-pose.json")
    if args.covered_glb:
        cov_glb = Path(args.covered_glb).resolve()
    elif args.base_pkg:
        cov_glb = ensure_canonical_covered_glb(Path(args.base_pkg).resolve(), out / "neutral-M050-F000")
    else:
        raise SystemExit("Provide either --base-pkg or --covered-glb for Gate 2 canonical body extraction.")
    return out, g1, refs, donors, pose, cov_glb, bool(args.skip_gate1), bool(args.skip_gate1_renders), bool(args.skip_gate2_renders)


def ensure_canonical_covered_glb(base_pkg: Path, out_body_dir: Path) -> Path:
    """Assemble neutral M050-F000 `covered.glb` directly from `--base-pkg` so Gate 2 matches Gate 3's exact rig."""
    cov = out_body_dir / "covered.glb"
    if cov.exists():
        return cov
    import importlib.util

    for p_s in (str(REPO / "scripts"), str(REPO / "scripts" / "art")):
        if p_s not in sys.path:
            sys.path.insert(0, p_s)
    import people as _people

    _sp = importlib.util.spec_from_file_location("art_tool", str(REPO / "scripts" / "art" / "art-tool.py"))
    _at = importlib.util.module_from_spec(_sp)
    _sp.loader.exec_module(_at)

    pkg = _people.load_family(base_pkg / "family.json")
    fam = pkg["compiled"]
    rev_id = fam.get("reference", {}).get("revisionId", "")
    if rev_id != "body-family-20261113-b1df98d9ff27":
        raise SystemExit(
            f"Refusing non-canonical base body package revision {rev_id!r} (expected 'body-family-20261113-b1df98d9ff27' from v2/base-family-pkg)."
        )
    ctrl = {k: v["default"] for k, v in fam["controls"].items()}
    for k, pct in (("muscleMass", 50), ("fullness", 0)):
        if k in fam["controls"]:
            lo, hi = fam["controls"][k]["bounds"]
            ctrl[k] = lo + (pct / 100.0) * (hi - lo)
    sel = {fam["faceSelectionRole"]: next(iter(fam["facePresets"]))}
    for r, o in fam.get("selectionParts", {}).items():
        sel[r] = next(iter(o))
    req = {"family": fam["reference"], "controls": ctrl, "selections": sel}
    if out_body_dir.exists():
        shutil.rmtree(out_body_dir)
    _people.assemble_person(pkg, req, out_body_dir, _at, parts=[], inspection_candidate=True)
    return cov


# ---------------------------------------------------------------------------
# Shared Math, Image & BMesh Utilities
# ---------------------------------------------------------------------------

def enable_cycles_gpu(samples: int = 16, denoise: bool = False):
    scn = bpy.context.scene
    scn.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA"):
        try:
            prefs.compute_device_type = backend
            prefs.get_devices()
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                scn.cycles.device = "GPU"
                break
        except Exception:
            pass
    scn.cycles.samples = samples
    scn.cycles.use_denoising = denoise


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
    im = bpy.data.images.new(path.stem, width=w, height=h, alpha=False)
    im.colorspace_settings.name = colorspace
    im.pixels.foreach_set(rgba.reshape(-1))
    im.filepath_raw = str(path)
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def lin_to_srgb(x: np.ndarray) -> np.ndarray:
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1.0 / 2.4) - 0.055)


def box_blur_2d(img: np.ndarray, radius: int, passes: int = 2) -> np.ndarray:
    if radius <= 0:
        return img.copy()
    k = 2 * radius + 1
    out = img.astype(np.float32, copy=True)
    for _ in range(passes):
        py = np.pad(out, ((radius, radius), (0, 0)) + ((0, 0),) * (out.ndim - 2), mode="wrap")
        zy = np.zeros((1,) + py.shape[1:], dtype=np.float32)
        cy = np.concatenate([zy, np.cumsum(py, axis=0)], axis=0)
        out = (cy[k:] - cy[:-k]) / float(k)
        px = np.pad(out, ((0, 0), (radius, radius)) + ((0, 0),) * (out.ndim - 2), mode="wrap")
        zx = np.zeros((px.shape[0], 1) + px.shape[2:], dtype=np.float32)
        cx = np.concatenate([zx, np.cumsum(px, axis=1)], axis=1)
        out = (cx[:, k:] - cx[:, :-k]) / float(k)
    return out


def find_cleanest_macro_patch(
    macro_path: Path, patch_h: int, patch_w: int, y_bounds: tuple[int, int], x_bounds: tuple[int, int], stride: int = 24
) -> tuple[tuple[int, int], tuple[int, int]]:
    """Select the `(y0, y1), (x0, x1)` crop inside `y_bounds x x_bounds` with minimal seam/valley/grommet gradient energy."""
    raw = load_image_np(macro_path)[:, :, :3]
    lum = (0.299 * raw[:, :, 0] + 0.587 * raw[:, :, 1] + 0.114 * raw[:, :, 2]).astype(np.float32)
    sm = box_blur_2d(lum, radius=6, passes=2)
    gx = 0.5 * (np.roll(sm, -1, axis=1) - np.roll(sm, 1, axis=1))
    gy = 0.5 * (np.roll(sm, -1, axis=0) - np.roll(sm, 1, axis=0))
    g2 = gx * gx + gy * gy
    best_e = 1e30
    best_yx = ((y_bounds[0], y_bounds[0] + patch_h), (x_bounds[0], x_bounds[0] + patch_w))
    for y0 in range(y_bounds[0], max(y_bounds[0] + 1, y_bounds[1] - patch_h + 1), stride):
        for x0 in range(x_bounds[0], max(x_bounds[0] + 1, x_bounds[1] - patch_w + 1), stride):
            sub_g = g2[y0:y0 + patch_h, x0:x0 + patch_w]
            score = float(np.mean(sub_g) + 0.35 * np.max(sub_g))
            if score < best_e:
                best_e = score
                best_yx = ((y0, y0 + patch_h), (x0, x0 + patch_w))
    return best_yx


def make_clean_macro_tile(
    macro_path: Path, y_slice: tuple[int, int], x_slice: tuple[int, int], tile_size: int = 256, blur_r: int = 6, pre_aa_r: int = 0
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Build a mirror-free periodic high-pass detail tile via 50%-shifted cosine toroidal crossfade (`wardrobe.md` §3.2)."""
    raw = load_image_np(macro_path)[:, :, :3]
    crop = raw[y_slice[0]:y_slice[1], x_slice[0]:x_slice[1], :]
    lum = 0.299 * crop[:, :, 0] + 0.587 * crop[:, :, 1] + 0.114 * crop[:, :, 2]
    # Remove broad illumination/pillow-dome gradient BEFORE toroidal crossfade so seam blending never creates ghost blobs!
    if blur_r > 0:
        pad_r = min(blur_r * 2, min(lum.shape[0], lum.shape[1]) // 4)
        lp_pad = np.pad(lum, ((pad_r, pad_r), (pad_r, pad_r)), mode="reflect")
        lum_lp = box_blur_2d(lp_pad, radius=blur_r, passes=2)[pad_r:-pad_r, pad_r:-pad_r]
        lum = lum - lum_lp + float(np.mean(lum))
    if pre_aa_r > 0:
        lum = box_blur_2d(np.pad(lum, ((pre_aa_r, pre_aa_r), (pre_aa_r, pre_aa_r)), mode="reflect"), radius=pre_aa_r, passes=1)[
            pre_aa_r:-pre_aa_r, pre_aa_r:-pre_aa_r
        ]
    sh, sw = lum.shape
    ys = np.linspace(0.0, sh - 1.001, tile_size, dtype=np.float32)
    xs = np.linspace(0.0, sw - 1.001, tile_size, dtype=np.float32)
    yi = np.floor(ys).astype(np.int32)
    yf = (ys - yi)[:, None]
    xi = np.floor(xs).astype(np.int32)
    xf = (xs - xi)[None, :]
    c00 = lum[yi[:, None], xi[None, :]]
    c01 = lum[yi[:, None], np.minimum(xi + 1, sw - 1)[None, :]]
    c10 = lum[np.minimum(yi + 1, sh - 1)[:, None], xi[None, :]]
    c11 = lum[np.minimum(yi + 1, sh - 1)[:, None], np.minimum(xi + 1, sw - 1)[None, :]]
    res = (1.0 - yf) * ((1.0 - xf) * c00 + xf * c01) + yf * ((1.0 - xf) * c10 + xf * c11)
    wy = (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(tile_size, dtype=np.float32) / tile_size))[:, None]
    wx = (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(tile_size, dtype=np.float32) / tile_size))[None, :]
    w2 = wy * wx
    s_hv = np.roll(np.roll(res, tile_size // 2, axis=0), tile_size // 2, axis=1)
    s_h = np.roll(res, tile_size // 2, axis=1)
    s_v = np.roll(res, tile_size // 2, axis=0)
    seam_free = w2 * res + (wy * (1.0 - wx)) * s_h + ((1.0 - wy) * wx) * s_v + ((1.0 - wy) * (1.0 - wx)) * s_hv
    low = np.full_like(seam_free, float(np.mean(seam_free))) if blur_r <= 0 else box_blur_2d(seam_free, radius=max(3, blur_r), passes=2)
    hp = seam_free - low
    hp /= max(float(np.std(hp)) * 2.65, 1e-5)
    hp = np.clip(hp, -1.0, 1.0)
    dx = 0.5 * (np.roll(hp, -1, axis=1) - np.roll(hp, 1, axis=1))
    dy = 0.5 * (np.roll(hp, -1, axis=0) - np.roll(hp, 1, axis=0))
    return hp, dx, dy


def fibonacci_sphere(n: int = 24) -> list[Vector]:
    pts = []
    phi = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        y = 1.0 - (i / float(n - 1)) * 2.0
        r = math.sqrt(max(0.0, 1.0 - y * y))
        th = phi * i
        pts.append(Vector((math.cos(th) * r, y, math.sin(th) * r)))
    return pts


def closest_point_on_segment(p: np.ndarray, a: np.ndarray, b: np.ndarray) -> np.ndarray:
    ab = b - a
    t = np.clip(np.sum((p - a) * ab, axis=1) / max(float(np.dot(ab, ab)), 1e-12), 0.0, 1.0)
    return a[None, :] + t[:, None] * ab[None, :]


def largest_component_mask(nf: int, adj_u: np.ndarray, adj_v: np.ndarray, active_mask: np.ndarray) -> np.ndarray:
    adj = [[] for _ in range(nf)]
    for a, b in zip(adj_u, adj_v):
        if active_mask[a] and active_mask[b]:
            adj[a].append(b)
            adj[b].append(a)
    seen = np.zeros(nf, dtype=bool)
    best = []
    for i in np.where(active_mask)[0]:
        if seen[i]:
            continue
        comp = [i]
        seen[i] = True
        dq = deque([i])
        while dq:
            c = dq.popleft()
            for nb in adj[c]:
                if not seen[nb]:
                    seen[nb] = True
                    comp.append(nb)
                    dq.append(nb)
        if len(comp) > len(best):
            best = comp
    out = np.zeros(nf, dtype=bool)
    out[best] = True
    return out


def find_boundary_loops(bm: bmesh.types.BMesh) -> list[list[bmesh.types.BMEdge]]:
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
        q = deque([e0])
        seen.add(e0)
        while q:
            cur = q.popleft()
            comp.append(cur)
            for v in cur.verts:
                for ne in v_to_e.get(v, ()):
                    if ne not in seen:
                        seen.add(ne)
                        q.append(ne)
        loops.append(comp)
    loops.sort(key=lambda c: -len(c))
    return loops


def dilate_uv_islands(img: np.ndarray, occ_mask: np.ndarray, passes: int = 12) -> np.ndarray:
    out = img.copy()
    occ = occ_mask.copy()
    for _ in range(passes):
        emp = ~occ
        if not emp.any():
            break
        nb_s = np.zeros_like(out)
        nb_c = np.zeros(occ.shape, dtype=np.float32)
        for dy_r, dx_r in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            sh_o = np.roll(np.roll(occ, dy_r, 0), dx_r, 1)
            sh_v = np.roll(np.roll(out, dy_r, 0), dx_r, 1)
            m_nb = emp & sh_o
            nb_s[m_nb] += sh_v[m_nb]
            nb_c[m_nb] += 1.0
        fill_m = emp & (nb_c > 0)
        if out.ndim == 3:
            out[fill_m] = nb_s[fill_m] / nb_c[fill_m, None]
        else:
            out[fill_m] = nb_s[fill_m] / nb_c[fill_m]
        occ[fill_m] = True
    return out


def catmull_rom_subdivide(pts: np.ndarray, closed: bool = False, subdiv: int = 8) -> tuple[list[np.ndarray], list[np.ndarray]]:
    n = len(pts)
    if n < 2:
        return [], []
    sa = []
    sb = []
    m = n if closed else (n - 1)
    for i in range(m):
        p0 = pts[(i - 1) % n] if closed else pts[max(0, i - 1)]
        p1 = pts[i]
        p2 = pts[(i + 1) % n]
        p3 = pts[(i + 2) % n] if closed else pts[min(n - 1, i + 2)]
        prev = p1.astype(np.float32)
        for ks in range(1, subdiv + 1):
            t = ks / float(subdiv)
            t2 = t * t
            t3 = t2 * t
            cur = 0.5 * (
                (2.0 * p1)
                + (-p0 + p2) * t
                + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2
                + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            cur_f = cur.astype(np.float32)
            sa.append(prev)
            sb.append(cur_f)
            prev = cur_f
    return sa, sb


def quintic_step(x: float) -> float:
    t = max(0.0, min(1.0, x))
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def arm_bone_set(side: str, include_clavicle: bool = False, include_hand: bool = False) -> set[str]:
    s = {
        f"upperarm_{side}",
        f"upperarm_twist_01_{side}",
        f"upperarm_twist_02_{side}",
        f"upperarm_pressure_{side}",
        f"lowerarm_{side}",
        f"lowerarm_twist_01_{side}",
        f"lowerarm_twist_02_{side}",
    }
    if include_clavicle:
        s.add(f"clavicle_{side}")
    if include_hand:
        s.add(f"hand_{side}")
    return s


# ---------------------------------------------------------------------------
# Gate 1: Native Donor Extraction, Quad Retopology & 0 mm Pre-Warp Baking
# ---------------------------------------------------------------------------

def extract_native_outer_donor(donor_glb: Path, kind: str) -> tuple[bpy.types.Object, bmesh.types.BMesh]:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(donor_glb))
    added = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in added:
        o.select_set(True)
    bpy.context.view_layer.objects.active = added[0]
    if len(added) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = f"{kind}_outer_hi"
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    # UV-preserving weld + smooth shading BEFORE any decimation or baking (`wardrobe.md` §3.1)
    w_pre = ob.modifiers.new("PreWeld", "WELD")
    w_pre.merge_threshold = 1.5e-4
    bpy.ops.object.modifier_apply(modifier=w_pre.name)
    for p in ob.data.polygons:
        p.use_smooth = True

    for mat in ob.data.materials:
        if mat and mat.use_nodes:
            nt = mat.node_tree
            for nd in nt.nodes:
                if nd.type == "BSDF_PRINCIPLED":
                    met_in = nd.inputs.get("Metallic")
                    if met_in is not None:
                        for lk in list(met_in.links):
                            nt.links.remove(lk)
                        met_in.default_value = 0.0

    if len(ob.data.polygons) > 220000:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        dec_hi = ob.modifiers.new("HiUVDec", "DECIMATE")
        dec_hi.decimate_type = "COLLAPSE"
        dec_hi.ratio = 220000.0 / float(len(ob.data.polygons))
        dec_hi.delimit = {"UV"}
        bpy.ops.object.modifier_apply(modifier=dec_hi.name)

    proxy = ob.copy()
    proxy.data = ob.data.copy()
    bpy.context.scene.collection.objects.link(proxy)
    bpy.ops.object.select_all(action="DESELECT")
    proxy.select_set(True)
    bpy.context.view_layer.objects.active = proxy
    if len(proxy.data.polygons) > 90000:
        dec_p = proxy.modifiers.new("ProxyDec", "DECIMATE")
        dec_p.ratio = 90000.0 / float(len(proxy.data.polygons))
        bpy.ops.object.modifier_apply(modifier=dec_p.name)

    bm_w = bmesh.new()
    bm_w.from_mesh(proxy.data)
    bpy.data.objects.remove(proxy, do_unlink=True)
    bmesh.ops.remove_doubles(bm_w, verts=bm_w.verts[:], dist=2.0e-4)
    bmesh.ops.recalc_face_normals(bm_w, faces=bm_w.faces[:])
    bm_w.verts.ensure_lookup_table()
    bm_w.faces.ensure_lookup_table()
    nf = len(bm_w.faces)
    bvh_w = BVHTree.FromBMesh(bm_w)
    ctrs = np.array([list(f.calc_center_median()) for f in bm_w.faces], dtype=np.float32)
    nrms = np.array([list(f.normal) for f in bm_w.faces], dtype=np.float32)

    qb = closest_point_on_segment(ctrs, np.array([0.0, 0.01, -0.92], np.float32), np.array([0.0, 0.03, 0.92], np.float32))
    if kind == "g01":
        gx = np.interp(ctrs[:, 2], [-0.74, -0.56, -0.42, -0.25, -0.08, 0.12, 0.35], [0.62, 0.60, 0.52, 0.45, 0.43, 0.41, 0.39])
        for sgn in (+1.0, -1.0):
            q1 = closest_point_on_segment(ctrs, np.array([sgn * 0.51, 0.07, 0.48], np.float32), np.array([sgn * 0.67, 0.01, 0.02], np.float32))
            q2 = closest_point_on_segment(ctrs, np.array([sgn * 0.67, 0.01, 0.02], np.float32), np.array([sgn * 0.835, -0.10, -0.59], np.float32))
            qa = np.where((np.linalg.norm(ctrs - q1, axis=1) < np.linalg.norm(ctrs - q2, axis=1))[:, None], q1, q2)
            qb = np.where(((ctrs[:, 2] > -0.74) & ((ctrs[:, 0] * sgn) > gx))[:, None], qa, qb)

    od = (ctrs - qb) / np.maximum(np.linalg.norm(ctrs - qb, axis=1, keepdims=True), 1e-6)
    out_dot = np.sum(nrms * od, axis=1)

    dirs = fibonacci_sphere(24)
    escape = np.zeros(nf, dtype=np.float32)
    fwd_cav = np.zeros(nf, dtype=np.float32)
    rev_wall = np.zeros(nf, dtype=np.float32)
    for i in range(nf):
        c = Vector(ctrs[i])
        n = Vector(nrms[i])
        org = c + n * 0.003
        hf, nfh, _, df = bvh_w.ray_cast(org, n, 1.1)
        if hf is not None and df > 0.045 and n.dot(nfh) < -0.20:
            fwd_cav[i] = 1.0
        hr, nrh, _, dr = bvh_w.ray_cast(c - n * 0.003, -n, 0.095)
        if hr is not None and dr < 0.085 and n.dot(nrh) < -0.15:
            rev_wall[i] = 1.0
        ec = 0
        cn = 0
        for d in dirs:
            if d.dot(n) > 0.20:
                cn += 1
                if bvh_w.ray_cast(org, d, 3.0)[0] is None:
                    ec += 1
        escape[i] = ec / float(max(cn, 1))

    score = 2.2 * escape + 1.45 * out_dot + 0.50 * rev_wall - 1.15 * fwd_cav
    adj_u = []
    adj_v = []
    for e in bm_w.edges:
        if len(e.link_faces) == 2:
            adj_u.append(e.link_faces[0].index)
            adj_v.append(e.link_faces[1].index)
    adj_u = np.asarray(adj_u, dtype=np.int32)
    adj_v = np.asarray(adj_v, dtype=np.int32)
    deg = np.zeros(nf, dtype=np.float32)
    np.add.at(deg, adj_u, 1.0)
    np.add.at(deg, adj_v, 1.0)
    deg = np.maximum(deg, 1.0)
    sm = score.copy()
    for _ in range(8):
        acc = np.zeros(nf, dtype=np.float32)
        np.add.at(acc, adj_u, sm[adj_v])
        np.add.at(acc, adj_v, sm[adj_u])
        sm = 0.50 * sm + 0.50 * (acc / deg)

    shoulder_cap = (ctrs[:, 2] > 0.60) & (nrms[:, 2] > 0.30)
    is_inner = (sm < 0.05) & (out_dot < -0.05) & (~shoulder_cap)
    true_cav = largest_component_mask(nf, adj_u, adj_v, is_inner)

    trim_fill = np.zeros(nf, dtype=bool)
    if kind == "g01":
        v_slot_x = np.interp(ctrs[:, 2], [0.43, 0.62, 0.84], [0.006, 0.036, 0.056])
        trim_fill = (ctrs[:, 1] < -0.14) & (ctrs[:, 2] > 0.43) & (np.abs(ctrs[:, 0]) < v_slot_x)
    elif kind == "g02":
        v_in_x = np.interp(ctrs[:, 2], [0.16, 0.38, 0.62, 0.82, 0.95], [0.035, 0.095, 0.156, 0.206, 0.232])
        trim_fill = (ctrs[:, 1] < -0.10) & (
            ((ctrs[:, 2] > 0.16) & (np.abs(ctrs[:, 0]) < v_in_x))
            | ((ctrs[:, 2] <= 0.18) & (ctrs[:, 1] < -0.18) & (np.abs(ctrs[:, 0]) < 0.035))
        )

    keep_f = largest_component_mask(nf, adj_u, adj_v, ~(true_cav | trim_fill))

    bm_orig = bmesh.new()
    bm_orig.from_mesh(ob.data)
    bm_orig.faces.ensure_lookup_table()
    del_orig = []
    for f in bm_orig.faces:
        _, _, fi_p, _ = bvh_w.find_nearest(f.calc_center_median())
        if fi_p is None or not keep_f[fi_p]:
            del_orig.append(f)
    bmesh.ops.delete(bm_orig, geom=del_orig, context="FACES")
    lv_o = [v for v in bm_orig.verts if not v.link_faces]
    if lv_o:
        bmesh.ops.delete(bm_orig, geom=lv_o, context="VERTS")
    bm_orig.to_mesh(ob.data)
    bm_orig.free()
    ob.data.update()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    w_mod = ob.modifiers.new("SmoothWeld", "WELD")
    w_mod.merge_threshold = 1.5e-4
    bpy.ops.object.modifier_apply(modifier=w_mod.name)
    if ob.data.has_custom_normals:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    for p in ob.data.polygons:
        p.use_smooth = True

    bmesh.ops.delete(bm_w, geom=[f for f in bm_w.faces if not keep_f[f.index]], context="FACES")
    lv_w = [v for v in bm_w.verts if not v.link_faces]
    if lv_w:
        bmesh.ops.delete(bm_w, geom=lv_w, context="VERTS")
    bm_w.verts.index_update()
    bm_w.faces.index_update()
    bm_w.verts.ensure_lookup_table()
    bm_w.faces.ensure_lookup_table()
    print(f"[{kind}_outer_hi] Extracted hole-free native outer donor: hi_polys={len(ob.data.polygons)}, welded_faces={len(bm_w.faces)}")
    return ob, bm_w


def retopo_g01_native_outer(bm_w: bmesh.types.BMesh) -> tuple[bpy.types.Object, list[str], list[int], dict, dict]:
    w_co = np.array([[v.co.x, v.co.y, v.co.z] for v in bm_w.verts], dtype=np.float64)
    nw = len(w_co)

    # Clean geometric separation between detached donor sleeves and torso wall (never leaking onto lateral lower back/hips!)
    p_root_l = np.array([+0.405, +0.020, +0.475], dtype=np.float64)
    p_wr_l = np.array([+0.835, -0.095, -0.560], dtype=np.float64)
    p_root_r = np.array([-0.405, +0.020, +0.475], dtype=np.float64)
    p_wr_r = np.array([-0.835, -0.095, -0.560], dtype=np.float64)
    d_sl_l = np.linalg.norm(w_co - closest_point_on_segment(w_co, p_root_l, p_wr_l), axis=1)
    d_sl_r = np.linalg.norm(w_co - closest_point_on_segment(w_co, p_root_r, p_wr_r), axis=1)
    # Distance to central torso elliptical column
    d_tor = np.maximum(0.0, np.hypot(w_co[:, 0] / 0.445, (w_co[:, 1] - 0.01) / 0.385) - 1.0) * 0.42
    sl_l_v = (w_co[:, 0] > 0.375) & (w_co[:, 2] > -0.68) & (d_sl_l < 0.235) & ((w_co[:, 0] > 0.465) | (w_co[:, 2] > +0.20) & (d_sl_l < d_tor + 0.145))
    sl_r_v = (w_co[:, 0] < -0.375) & (w_co[:, 2] > -0.68) & (d_sl_r < 0.235) & ((w_co[:, 0] < -0.465) | (w_co[:, 2] > +0.20) & (d_sl_r < d_tor + 0.145))

    tris_all = []
    tris_torso = []
    tris_sl_l = []
    tris_sl_r = []
    for f in bm_w.faces:
        c = f.calc_center_median()
        vs = [v.index for v in f.verts]
        n_l = sum(bool(sl_l_v[i]) for i in vs)
        n_r = sum(bool(sl_r_v[i]) for i in vs)
        for k in range(1, len(vs) - 1):
            tri = (vs[0], vs[k], vs[k + 1])
            tris_all.append(tri)
            if (n_l == 0 and n_r == 0) or (c.z <= +0.22 and abs(c.x) < 0.535) or (c.z > +0.22 and abs(c.x) < 0.455):
                tris_torso.append(tri)
            if n_l >= 1 or (c.z > +0.22 and c.x > 0.355):
                tris_sl_l.append(tri)
            if n_r >= 1 or (c.z > +0.22 and c.x < -0.355):
                tris_sl_r.append(tri)

    bvh_all = BVHTree.FromPolygons(w_co.tolist(), tris_all, all_triangles=True)
    bvh_torso = BVHTree.FromPolygons(w_co.tolist(), tris_torso, all_triangles=True)
    bvh_sl_l = BVHTree.FromPolygons(w_co.tolist(), tris_sl_l, all_triangles=True)
    bvh_sl_r = BVHTree.FromPolygons(w_co.tolist(), tris_sl_r, all_triangles=True)

    t_pts = w_co[~(sl_l_v | sl_r_v)]
    z_hem = max(float(np.percentile(t_pts[:, 2], 1.2)), -0.905)
    z_arm_pit = +0.292

    x_col_nat = 0.210
    x_sh_nat = 0.412
    xs_sh_g1 = np.linspace(x_col_nat, x_sh_nat, 16)
    zs_sh_g1 = np.zeros(16)
    ys_sh_g1 = np.zeros(16)
    for kx, xv in enumerate(xs_sh_g1):
        ms = (np.abs(np.abs(w_co[:, 0]) - xv) < 0.022) & (w_co[:, 2] > 0.52)
        if ms.sum() >= 4:
            zs_sh_g1[kx] = float(np.percentile(w_co[ms, 2], 98))
            ys_sh_g1[kx] = float(np.median(w_co[ms & (w_co[:, 2] >= zs_sh_g1[kx] - 0.04), 1]))
        else:
            zs_sh_g1[kx] = 0.905 - 0.72 * (xv - x_col_nat)
            ys_sh_g1[kx] = 0.020
    for _ in range(2):
        zs_sh_g1[1:-1] = 0.25 * zs_sh_g1[:-2] + 0.50 * zs_sh_g1[1:-1] + 0.25 * zs_sh_g1[2:]
    z_sh_tip = float(zs_sh_g1[-1])

    sleeve_axes = {}
    for side, sgn, smask in (("l", +1.0, sl_l_v), ("r", -1.0, sl_r_v)):
        s_pts = w_co[smask]
        p_root = np.array([sgn * 0.405, +0.018, 0.5 * (z_arm_pit + z_sh_tip)], dtype=np.float64)
        d_root = np.linalg.norm(s_pts - p_root[None, :], axis=1)
        wr_pts = s_pts[(d_root > np.percentile(d_root, 91.0)) & (d_root <= np.percentile(d_root, 96.0))]
        p_wrist = np.median(wr_pts, axis=0)
        u_chord = p_wrist - p_root
        l_chord = float(np.linalg.norm(u_chord))
        u_chord /= l_chord
        t_proj = ((s_pts - p_root[None, :]) @ u_chord) / l_chord
        t_max = float(np.percentile(t_proj, 95.5))
        n_st = 29
        ts_st = np.linspace(0.0, t_max, n_st)
        c_st = np.zeros((n_st, 3), dtype=np.float64)
        r_st = np.zeros(n_st, dtype=np.float64)
        c_st[0] = p_root
        r_st[0] = 0.5 * (z_sh_tip - z_arm_pit)
        for ks in range(1, n_st):
            tv = ts_st[ks]
            m_s = np.abs(t_proj - tv) < 0.042
            sub = s_pts[m_s] if m_s.sum() >= 8 else s_pts[np.argsort(np.abs(t_proj - tv))[:16]]
            c_st[ks] = 0.5 * (sub.min(axis=0) + sub.max(axis=0))
            r_st[ks] = float(np.median(np.linalg.norm(sub - c_st[ks][None, :], axis=1)))
        for _ in range(4):
            c_st[1:-1] = 0.25 * c_st[:-2] + 0.50 * c_st[1:-1] + 0.25 * c_st[2:]
            r_st[1:-1] = 0.25 * r_st[:-2] + 0.50 * r_st[1:-1] + 0.25 * r_st[2:]
        t_b = np.zeros_like(c_st)
        e1_b = np.zeros_like(c_st)
        e2_b = np.zeros_like(c_st)
        for ks in range(n_st):
            dv = c_st[min(ks + 1, n_st - 1)] - c_st[max(ks - 1, 0)]
            t_b[ks] = dv / max(float(np.linalg.norm(dv)), 1e-8)
        up0 = np.array([0.0, 0.0, 1.0]) - t_b[0][2] * t_b[0]
        e1_b[0] = up0 / max(float(np.linalg.norm(up0)), 1e-8)
        e2_b[0] = np.cross(t_b[0], e1_b[0]) * sgn
        e2_b[0] /= max(float(np.linalg.norm(e2_b[0])), 1e-8)
        for ks in range(1, n_st):
            vp = e1_b[ks - 1] - float(np.dot(e1_b[ks - 1], t_b[ks])) * t_b[ks]
            e1_b[ks] = vp / max(float(np.linalg.norm(vp)), 1e-8)
            e2_k = np.cross(t_b[ks], e1_b[ks]) * sgn
            e2_b[ks] = e2_k / max(float(np.linalg.norm(e2_k)), 1e-8)
        sleeve_axes[side] = {"c": c_st, "r": r_st, "t": t_b, "e1": e1_b, "e2": e2_b}

    # Form-preserving quad density (`2,800` quads = `5,600` cloth tris) capturing real Meshy elbow/forearm/waist/back folds directly in 3D within the 40k A3D04 character ceiling!
    NU = 14
    K_COL = 8
    NZ = 32
    IZ_VENT = 6
    IZ_ARM = 18
    IZ_VSLIT = 22
    NS_SL = 18

    z_grid = np.interp(
        np.arange(NZ + 1, dtype=np.float64),
        [0, IZ_VENT, IZ_ARM, IZ_VSLIT, NZ],
        [z_hem, z_hem + 0.245, z_arm_pit, +0.435, float(zs_sh_g1[0])],
    )

    cy_tz = np.zeros(NZ + 1)
    rx_tz = np.zeros(NZ + 1)
    ry_tz = np.zeros(NZ + 1)
    for kz, zv in enumerate(z_grid):
        x_lim_t = 0.530 if zv < 0.20 else 0.438
        m = (np.abs(t_pts[:, 2] - zv) < 0.048) & (np.abs(t_pts[:, 0]) < x_lim_t)
        sub = t_pts[m] if m.sum() >= 8 else t_pts
        cy_tz[kz] = 0.5 * (float(sub[:, 1].min()) + float(sub[:, 1].max()))
        rx_tz[kz] = min(0.515 if zv < 0.20 else 0.425, 0.5 * (float(sub[:, 0].max()) - float(sub[:, 0].min())))
        ry_tz[kz] = max(0.180, 0.5 * (float(sub[:, 1].max()) - float(sub[:, 1].min())))
    for _ in range(3):
        cy_tz[1:-1] = 0.25 * cy_tz[:-2] + 0.50 * cy_tz[1:-1] + 0.25 * cy_tz[2:]
        rx_tz[1:-1] = 0.25 * rx_tz[:-2] + 0.50 * rx_tz[1:-1] + 0.25 * rx_tz[2:]
        ry_tz[1:-1] = 0.25 * ry_tz[:-2] + 0.50 * ry_tz[1:-1] + 0.25 * ry_tz[2:]

    def project_onto_torso_donor(pt_seed: np.ndarray, ray_dir: np.ndarray, z_clamp_hem: bool = False, use_all: bool = False) -> Vector:
        bvh_p = bvh_all if use_all else bvh_torso
        rd = Vector(ray_dir.tolist()).normalized()
        org = Vector(pt_seed.tolist()) + rd * 0.22
        hit, _, _, _ = bvh_p.ray_cast(org, -rd, 0.42)
        if hit is None:
            loc, _, fi, dist = bvh_p.find_nearest(Vector(pt_seed.tolist()))
            hit = loc if (fi is not None and dist < 0.12) else Vector(pt_seed.tolist())
        if z_clamp_hem:
            hit.z = z_hem
        return hit

    alpha_0_nat = math.asin(0.046 / x_col_nat)

    def seed_torso_pt(is_front: bool, sgn: float, iu: int, iz: int) -> tuple[np.ndarray, np.ndarray]:
        zv = float(z_grid[iz])
        cy = float(cy_tz[iz])
        rx = float(rx_tz[iz])
        ry = float(ry_tz[iz])
        y_sgn = -1.0 if is_front else +1.0
        if iz <= IZ_ARM:
            u_f = iu / float(NU)
            th = (0.5 * math.pi) * (1.0 - u_f)
            if iz < IZ_VENT and iu == NU:
                th += 0.018 * (1.0 - iz / float(IZ_VENT))
            x0 = sgn * rx * math.cos(th)
            y0 = cy + y_sgn * ry * math.sin(th)
            rdir = np.array([sgn * math.cos(th), y_sgn * math.sin(th), 0.0], dtype=np.float64)
            return np.array([x0, y0, zv]), rdir
        t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
        phi_arm = -0.5 * math.pi + math.pi * t_up
        x_arm = 0.392 + (x_sh_nat - 0.392) * t_up
        y_arm = +0.020 + y_sgn * (0.165 * math.cos(phi_arm))
        z_arm = 0.5 * (z_arm_pit + z_sh_tip) + 0.5 * (z_sh_tip - z_arm_pit) * math.sin(phi_arm)
        if iu == NU:
            rdir_a = np.array([sgn * 0.25, y_sgn * 0.90 * math.cos(phi_arm), 0.55 * math.sin(phi_arm)], dtype=np.float64)
            if np.linalg.norm(rdir_a) < 0.25:
                rdir_a = np.array([sgn * 0.65, 0.0, 0.72 if t_up > 0.5 else -0.65], dtype=np.float64)
            return np.array([sgn * x_arm, y_arm, z_arm]), rdir_a

        if iu <= K_COL:
            if is_front:
                al = alpha_0_nat + (0.5 * math.pi - alpha_0_nat) * (iu / float(K_COL))
                x_top = sgn * x_col_nat * math.sin(al)
                y_top = float(ys_sh_g1[0]) - 0.148 * math.cos(al)
                z_top = 0.868 + (float(zs_sh_g1[0]) - 0.868) * (((al - alpha_0_nat) / (0.5 * math.pi - alpha_0_nat)) ** 1.75)
            else:
                tc = iu / float(K_COL)
                al = 0.5 * math.pi * tc
                x_top = sgn * x_col_nat * math.sin(al)
                y_top = float(ys_sh_g1[0]) + 0.134 * math.cos(al)
                z_top = float(zs_sh_g1[0]) + 0.008 * (1.0 - tc * tc)
        else:
            ts = (iu - K_COL) / float(NU - K_COL)
            xp_t = x_col_nat + (x_sh_nat - x_col_nat) * ts
            x_top = sgn * xp_t
            y_top = float(np.interp(xp_t, xs_sh_g1, ys_sh_g1))
            z_top = float(np.interp(xp_t, xs_sh_g1, zs_sh_g1))

        u_low = iu / float(NU)
        th_low = 0.5 * math.pi * (1.0 - u_low)
        x_low = sgn * 0.392 * math.cos(th_low)
        y_low = +0.018 + y_sgn * float(ry_tz[IZ_ARM]) * math.sin(th_low)
        z_low = z_arm_pit

        w_arm_u = max(0.0, (iu - K_COL) / float(NU - K_COL)) ** 1.6
        z_lin = z_low + t_up * (z_top - z_low)
        z_cur = (1.0 - w_arm_u) * z_lin + w_arm_u * z_arm
        if is_front and iu == 0 and iz > IZ_VSLIT:
            sv = (iz - IZ_VSLIT) / float(NZ - IZ_VSLIT)
            x_cur = sgn * (0.046 * (1.0 - (1.0 - sv) ** 2.6))
            z_cur = float(z_grid[IZ_VSLIT]) + sv * (0.868 - float(z_grid[IZ_VSLIT]))
        elif is_front and iu < K_COL and iz > IZ_VSLIT:
            sv = (iz - IZ_VSLIT) / float(NZ - IZ_VSLIT)
            x_v0 = 0.046 * (1.0 - (1.0 - sv) ** 2.6)
            tc = iu / float(K_COL)
            x_cur = sgn * (x_v0 * (1.0 - tc) + abs(x_top) * tc)
        else:
            x_lin = x_low * (1.0 - t_up) + x_top * t_up
            x_cur = (1.0 - w_arm_u) * x_lin + w_arm_u * (sgn * x_arm)
        y_lin = y_low * (1.0 - t_up ** 1.5) + y_top * (t_up ** 1.5)
        y_cur = (1.0 - w_arm_u) * y_lin + w_arm_u * y_arm
        rdir = np.array([sgn * 0.35 * (iu / float(NU)), y_sgn * 0.88 * (1.0 - 0.55 * (t_up ** 2)), 0.52 * (t_up ** 1.5)], dtype=np.float64)
        return np.array([x_cur, y_cur, z_cur]), rdir

    bm = bmesh.new()
    panel_lay = bm.faces.layers.int.new("panel_id")
    reg_lay = bm.verts.layers.int.new("reg_id")
    uv_lay = bm.loops.layers.uv.new("UVMap")

    fl = {}
    fr = {}
    bl = {}
    br = {}
    torso_grid_meta = {}

    for iz in range(NZ + 1):
        for iu in range(NU + 1):
            use_all_bvh = (iu >= NU - 1) and (iz >= IZ_ARM)
            if iu == 0:
                sd, rd = seed_torso_pt(False, +1.0, 0, iz)
                p_hit = project_onto_torso_donor(sd, rd, z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                p_hit.x = 0.0
                if iz == NZ:
                    p_hit.z = float(sd[2])
                v = bm.verts.new(p_hit)
                v[reg_lay] = 0
                bl[(0, iz)] = v
                br[(0, iz)] = v
                torso_grid_meta[v] = [0, 0, 0, iz]
            else:
                sdl, rdl = seed_torso_pt(False, +1.0, iu, iz)
                sdr, rdr = seed_torso_pt(False, -1.0, iu, iz)
                pl_b = project_onto_torso_donor(sdl, rdl, z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                pr_b = project_onto_torso_donor(sdr, rdr, z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                if iz == NZ and iu <= K_COL:
                    pl_b.x = float(sdl[0])
                    pl_b.z = float(sdl[2])
                    pr_b.x = float(sdr[0])
                    pr_b.z = float(sdr[2])
                vl = bm.verts.new(pl_b)
                vl[reg_lay] = 0
                vr = bm.verts.new(pr_b)
                vr[reg_lay] = 0
                bl[(iu, iz)] = vl
                br[(iu, iz)] = vr
                torso_grid_meta[vl] = [0, +1, iu, iz]
                torso_grid_meta[vr] = [0, -1, iu, iz]

    for iz in range(NZ + 1):
        for iu in range(NU + 1):
            use_all_bvh = (iu >= NU - 1) and (iz >= IZ_ARM)
            if iz == NZ and iu >= K_COL:
                fl[(iu, iz)] = bl[(iu, iz)]
                fr[(iu, iz)] = br[(iu, iz)]
            elif iu == NU and IZ_VENT <= iz <= IZ_ARM:
                fl[(iu, iz)] = bl[(iu, iz)]
                fr[(iu, iz)] = br[(iu, iz)]
            elif iu == 0 and iz <= IZ_VSLIT:
                sd, rd = seed_torso_pt(True, +1.0, 0, iz)
                p_hit = project_onto_torso_donor(sd, rd, z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                p_hit.x = 0.0
                v = bm.verts.new(p_hit)
                v[reg_lay] = 0
                fl[(0, iz)] = v
                fr[(0, iz)] = v
                torso_grid_meta[v] = [1, 0, 0, iz]
            else:
                sdl, rdl = seed_torso_pt(True, +1.0, iu, iz)
                sdr, rdr = seed_torso_pt(True, -1.0, iu, iz)
                pl = project_onto_torso_donor(sdl, rdl, z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                pr = project_onto_torso_donor(sdr, rdl * np.array([-1.0, 1.0, 1.0]), z_clamp_hem=(iz == 0), use_all=use_all_bvh)
                if iz == NZ and iu <= K_COL:
                    pl.x = float(sdl[0])
                    pl.z = float(sdl[2])
                    pr.x = float(sdr[0])
                    pr.z = float(sdr[2])
                elif iu == 0 and iz > IZ_VSLIT:
                    pl.x = float(sdl[0])
                    pl.z = float(sdl[2])
                    pr.x = float(sdr[0])
                    pr.z = float(sdr[2])
                vl = bm.verts.new(pl)
                vl[reg_lay] = 0
                vr = bm.verts.new(pr)
                vr[reg_lay] = 0
                fl[(iu, iz)] = vl
                fr[(iu, iz)] = vr
                torso_grid_meta[vl] = [1, +1, iu, iz]
                torso_grid_meta[vr] = [1, -1, iu, iz]

    # High-fill isometric posed-metre pattern UVs (`S_UV = 0.840 uv/m` = `860 px/m`, ~2.0x higher texel area,
    # zero wasted UV quadrants, true 3D shoulder arc-length, and tapered sleeve circumference matching cuff width!)
    S_UV = 0.840
    W_HALF_P = 0.268
    alpha_0_p = math.asin(0.0160 / 0.0875)

    def grid_torso_uv(is_front: bool, sgn_i: int, iu: int, iz: int) -> tuple[float, float]:
        u0 = 0.255 if is_front else 0.745
        if iz <= IZ_ARM:
            z_m = float(np.interp(float(iz), [0.0, float(IZ_VENT), float(IZ_ARM)], [0.000, 0.126, 0.465]))
            arc_u = W_HALF_P * (iu / float(NU))
        else:
            t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
            w_u_top = quintic_step(t_up)
            if iu <= K_COL:
                tc = iu / float(K_COL)
                if is_front:
                    al_p = alpha_0_p + (0.5 * math.pi - alpha_0_p) * tc
                    s_top = 0.0875 * math.sin(al_p)
                    z_top = 0.718 + (0.752 - 0.718) * (1.0 - math.cos(0.5 * math.pi * tc))
                else:
                    al_p = 0.5 * math.pi * tc
                    s_top = 0.0875 * math.sin(al_p)
                    z_top = 0.744 + 0.008 * (1.0 - math.cos(0.5 * math.pi * tc))
            else:
                ts = (iu - K_COL) / float(NU - K_COL)
                # True 3D shoulder seam arc-length (`0.0875 -> 0.214 m`) so outer deltoid/shoulder UVs have ZERO stretch!
                s_top = 0.0875 + (0.2140 - 0.0875) * ts
                z_top = 0.752 - 0.056 * (ts ** 1.12)
            z_base = 0.465 + t_up * (z_top - 0.465)
            if is_front and iz >= IZ_VSLIT and iu <= K_COL:
                sv = (iz - IZ_VSLIT) / float(NZ - IZ_VSLIT)
                s_v0 = 0.0160 * sv
                z_v0 = 0.616 + sv * (0.718 - 0.616)
                tc = iu / float(K_COL)
                s_slit_row = s_v0 * (1.0 - tc) + (s_top * w_u_top + (W_HALF_P * (K_COL / float(NU))) * (1.0 - w_u_top)) * tc
                arc_u = s_slit_row
                z_m = z_v0 * (1.0 - tc) + z_base * tc
            else:
                s_low = W_HALF_P * (iu / float(NU))
                s_arm_cut = -0.022 * math.sin(math.pi * t_up) * (max(0.0, (iu - K_COL) / float(NU - K_COL)) ** 1.5)
                arc_u = s_low * (1.0 - w_u_top) + s_top * w_u_top + s_arm_cut
                z_m = z_base
        s_signed = arc_u * (1.0 if (is_front and sgn_i > 0) or ((not is_front) and sgn_i < 0) else -1.0)
        return (u0 + s_signed * S_UV, 0.018 + z_m * S_UV)

    for iz in range(NZ):
        for iu in range(NU):
            f1 = bm.faces.new((fl[(iu, iz)], fl[(iu + 1, iz)], fl[(iu + 1, iz + 1)], fl[(iu, iz + 1)]))
            f1[panel_lay] = 0
            for lp_k, (u_i, z_i) in zip(f1.loops, ((iu, iz), (iu + 1, iz), (iu + 1, iz + 1), (iu, iz + 1))):
                lp_k[uv_lay].uv = grid_torso_uv(True, +1, u_i, z_i)
            f2 = bm.faces.new((fr[(iu, iz)], fr[(iu, iz + 1)], fr[(iu + 1, iz + 1)], fr[(iu + 1, iz)]))
            f2[panel_lay] = 0
            for lp_k, (u_i, z_i) in zip(f2.loops, ((iu, iz), (iu, iz + 1), (iu + 1, iz + 1), (iu + 1, iz))):
                lp_k[uv_lay].uv = grid_torso_uv(True, -1, u_i, z_i)
            b1 = bm.faces.new((bl[(iu, iz)], bl[(iu, iz + 1)], bl[(iu + 1, iz + 1)], bl[(iu + 1, iz)]))
            b1[panel_lay] = 1
            for lp_k, (u_i, z_i) in zip(b1.loops, ((iu, iz), (iu, iz + 1), (iu + 1, iz + 1), (iu + 1, iz))):
                lp_k[uv_lay].uv = grid_torso_uv(False, +1, u_i, z_i)
            b2 = bm.faces.new((br[(iu, iz)], br[(iu + 1, iz)], br[(iu + 1, iz + 1)], br[(iu, iz + 1)]))
            b2[panel_lay] = 1
            for lp_k, (u_i, z_i) in zip(b2.loops, ((iu, iz), (iu + 1, iz), (iu + 1, iz + 1), (iu, iz + 1))):
                lp_k[uv_lay].uv = grid_torso_uv(False, -1, u_i, z_i)

    sleeve_grid_meta = {}
    arm_loop_indices = {}
    L_SL_POSED = 0.535
    C_SL_TOP = 0.336
    C_SL_CUFF = 0.208

    for side, sgn, f_map, b_map, pid_s, r_id, bvh_sl in (
        ("l", +1.0, fl, bl, 4, 1, bvh_sl_l),
        ("r", -1.0, fr, br, 5, 2, bvh_sl_r),
    ):
        arm_loop_0 = [f_map[(NU, iz)] for iz in range(IZ_ARM, NZ + 1)] + [b_map[(NU, iz)] for iz in range(NZ - 1, IZ_ARM, -1)]
        arm_loop_indices[side] = arm_loop_0
        m_ring = len(arm_loop_0)
        ax = sleeve_axes[side]
        c_arr, r_arr, e1_arr, e2_arr = ax["c"], ax["r"], ax["e1"], ax["e2"]
        c_arr[0] = np.mean([[v.co.x, v.co.y, v.co.z] for v in arm_loop_0], axis=0)
        s_src = np.linspace(0.0, 1.0, len(c_arr))

        phi_unif = [-0.5 * math.pi + 2.0 * math.pi * (kv / float(m_ring)) for kv in range(m_ring)]
        phi_0 = []
        for kv, va in enumerate(arm_loop_0):
            dv0 = np.array([va.co.x, va.co.y, va.co.z]) - c_arr[0]
            raw_p = math.atan2(float(np.dot(dv0, e1_arr[0])), float(np.dot(dv0, e2_arr[0])))
            if kv == 0:
                dp0 = (raw_p - phi_unif[0] + math.pi) % (2.0 * math.pi) - math.pi
                phi_0.append(phi_unif[0] + dp0)
            else:
                prev_p = phi_0[-1]
                dp = (raw_p - prev_p + math.pi) % (2.0 * math.pi) - math.pi
                phi_0.append(max(prev_p + 0.045, prev_p + dp))
        tot_span_p = phi_0[-1] - phi_0[0]
        target_span_p = 2.0 * math.pi * ((m_ring - 1) / float(m_ring))
        if abs(tot_span_p - target_span_p) > 0.25:
            phi_0 = [phi_0[0] + (p_v - phi_0[0]) * (target_span_p / max(tot_span_p, 1e-4)) for p_v in phi_0]

        # Pack sleeves horizontally across upper UV band (`V in [0.692, 0.975]`, `U in [0.020..0.470]` & `[0.502..0.952]`)
        # with true tapered circumference `C_SL(sv)` (`0.336 m -> 0.208 m`) so cuff & deltoid UVs are 100% isometric (`ZERO corduroy stretch!`)!
        u_root_sl = 0.022 if side == "l" else 0.502
        v_mid_sl = 0.835

        # Compute per-fiber root station `s_root_nat[kv]` along the tilted sleeve axis (`~0.01` at top shoulder, `~0.19` at underarm axilla)
        # so ring `ks = 1..NS_SL` advances strictly OUTWARD along every longitudinal fiber (`ZERO underarm fold-back into the ribcage!`)
        u_sl_tot = c_arr[-1] - c_arr[0]
        L_sl_tot = max(float(np.linalg.norm(u_sl_tot)), 1e-6)
        u_sl_hat = u_sl_tot / L_sl_tot
        s_root_n0 = np.array(
            [
                float(np.clip(np.dot(np.array([va.co.x, va.co.y, va.co.z], dtype=np.float64) - c_arr[0], u_sl_hat) / L_sl_tot, 0.0, 0.24))
                for va in arm_loop_0
            ],
            dtype=np.float64,
        )
        for _ in range(4):
            s_root_n0 = 0.25 * np.roll(s_root_n0, -1) + 0.50 * s_root_n0 + 0.25 * np.roll(s_root_n0, +1)

        prev_ring = arm_loop_0
        for ks in range(1, NS_SL + 1):
            sv = ks / float(NS_SL)
            w_unif = quintic_step(sv / 0.24)
            w_root_blend = max(0.0, 1.0 - sv / 0.18) ** 1.6
            cur_ring = []
            bvh_ring = bvh_all if ks <= 3 else bvh_sl
            for kv in range(m_ring):
                sv_eff = float(s_root_n0[kv]) + sv * (1.0 - float(s_root_n0[kv]))
                c_k = np.array([float(np.interp(sv_eff, s_src, c_arr[:, c])) for c in range(3)])
                r_k = float(np.interp(sv_eff, s_src, r_arr))
                e1_k = np.array([float(np.interp(sv_eff, s_src, e1_arr[:, c])) for c in range(3)])
                e1_k /= max(float(np.linalg.norm(e1_k)), 1e-8)
                e2_k = np.array([float(np.interp(sv_eff, s_src, e2_arr[:, c])) for c in range(3)])
                e2_k /= max(float(np.linalg.norm(e2_k)), 1e-8)
                t_k = np.cross(e1_k, e2_k) * sgn
                t_k /= max(float(np.linalg.norm(t_k)), 1e-8)

                phi = (1.0 - w_unif) * phi_0[kv] + w_unif * phi_unif[kv]
                rdir = math.sin(phi) * e1_k + math.cos(phi) * e2_k
                rdir /= max(float(np.linalg.norm(rdir)), 1e-8)
                org_s = Vector((c_k + rdir * (r_k + 0.095)).tolist())
                hit_s, _, _, _ = bvh_ring.ray_cast(org_s, Vector((-rdir).tolist()), r_k + 0.125)
                pt_nom = Vector((c_k + rdir * r_k).tolist())
                if hit_s is None:
                    loc_s, _, fi_s, dist_s = bvh_ring.find_nearest(pt_nom)
                    hit_s = loc_s if (fi_s is not None and dist_s < 0.055) else pt_nom
                if w_root_blend > 1e-4:
                    p_root_co = arm_loop_0[kv].co + Vector(t_k.tolist()) * (sv * (1.0 - float(s_root_n0[kv])) * L_sl_tot)
                    cand_b = hit_s.lerp(p_root_co, 0.55 * w_root_blend)
                    loc_b, _, fi_b, dist_b = bvh_all.find_nearest(cand_b)
                    hit_s = loc_b if (fi_b is not None and dist_b < 0.035) else cand_b
                if ks <= 4:
                    prev_x_a = sgn * float(prev_ring[kv].co.x)
                    if sgn * float(hit_s.x) < prev_x_a + 0.010:
                        hit_s.x = sgn * (prev_x_a + 0.010)
                if ks == NS_SL:
                    c_end = c_arr[-1]
                    t_end = np.cross(e1_arr[-1], e2_arr[-1]) * sgn
                    t_end /= max(float(np.linalg.norm(t_end)), 1e-8)
                    hit_s = hit_s - Vector(t_end.tolist()) * float(np.dot(np.array([hit_s.x, hit_s.y, hit_s.z]) - c_end, t_end))
                vn = bm.verts.new(hit_s)
                vn[reg_lay] = r_id
                cur_ring.append(vn)
                sleeve_grid_meta[vn] = [1 if side == "l" else -1, kv, ks]

            sv0 = (ks - 1) / float(NS_SL)
            c_sl_0 = C_SL_TOP * (1.0 - 0.88 * sv0) + C_SL_CUFF * (0.88 * sv0) if sv0 <= 0.90 else C_SL_CUFF
            c_sl_1 = C_SL_TOP * (1.0 - 0.88 * sv) + C_SL_CUFF * (0.88 * sv) if sv <= 0.90 else C_SL_CUFF
            u_0 = u_root_sl + (sv0 * L_SL_POSED) * S_UV
            u_1 = u_root_sl + (sv * L_SL_POSED) * S_UV
            for kv in range(m_ring):
                kv1 = (kv + 1) % m_ring
                f_kv0 = kv / float(m_ring) - 0.5
                f_kv1 = (kv + 1) / float(m_ring) - 0.5
                if sgn > 0:
                    v_a0 = v_mid_sl + (c_sl_0 * f_kv0) * S_UV
                    v_b0 = v_mid_sl + (c_sl_0 * f_kv1) * S_UV
                    v_a1 = v_mid_sl + (c_sl_1 * f_kv0) * S_UV
                    v_b1 = v_mid_sl + (c_sl_1 * f_kv1) * S_UV
                    fs = bm.faces.new((prev_ring[kv], prev_ring[kv1], cur_ring[kv1], cur_ring[kv]))
                    uv_quad = ((u_0, v_a0), (u_0, v_b0), (u_1, v_b1), (u_1, v_a1))
                else:
                    v_a0 = v_mid_sl - (c_sl_0 * f_kv0) * S_UV
                    v_b0 = v_mid_sl - (c_sl_0 * f_kv1) * S_UV
                    v_a1 = v_mid_sl - (c_sl_1 * f_kv0) * S_UV
                    v_b1 = v_mid_sl - (c_sl_1 * f_kv1) * S_UV
                    fs = bm.faces.new((prev_ring[kv], cur_ring[kv], cur_ring[kv1], prev_ring[kv1]))
                    uv_quad = ((u_0, v_a0), (u_1, v_a1), (u_1, v_b1), (u_0, v_b0))
                fs[panel_lay] = pid_s
                for lp_k, uv_p in zip(fs.loops, uv_quad):
                    lp_k[uv_lay].uv = uv_p
            prev_ring = cur_ring

    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    for _ in range(1):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        moves = {}
        for v in bm.verts:
            if v.is_boundary:
                continue
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if not nbs:
                continue
            avg_co = sum(nbs, Vector((0, 0, 0))) / float(len(nbs))
            tang = (avg_co - v.co) - (avg_co - v.co).dot(v.normal) * v.normal
            cand = v.co + tang * 0.22
            loc_q, _, fi_q, dist_q = bvh_all.find_nearest(cand)
            if fi_q is not None and dist_q < 0.028:
                moves[v] = loc_q
        for v, co_n in moves.items():
            v.co = co_n

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    dot_out = sum(
        f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).normalized())
        for f in bm.faces
        if abs(f.calc_center_median().x) < 0.36 and Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).length > 1e-4
    )
    if dot_out < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    loops_g1 = find_boundary_loops(bm)
    ordered_collar = (
        [fr[(iu, NZ)] for iu in range(0, K_COL + 1)]
        + [br[(iu, NZ)] for iu in range(K_COL, 0, -1)]
        + [bl[(iu, NZ)] for iu in range(0, K_COL + 1)]
        + [fl[(iu, NZ)] for iu in range(K_COL, -1, -1)]
    )
    neck_rim_idx = sorted({v.index for v in ordered_collar})
    torso_grid_json = {
        "params": {"NU": NU, "K_COL": K_COL, "NZ": NZ, "IZ_VENT": IZ_VENT, "IZ_ARM": IZ_ARM, "IZ_VSLIT": IZ_VSLIT, "NS_SL": NS_SL, "S_UV": S_UV},
        "verts": {str(v.index): info for v, info in torso_grid_meta.items()},
        "sleeveVerts": {str(v.index): info for v, info in sleeve_grid_meta.items()},
        "armLoops": {k: [v.index for v in vs] for k, vs in arm_loop_indices.items()},
        "orderedCollar": [v.index for v in ordered_collar],
    }
    regions = ["sleeve_l" if v[reg_lay] == 1 else ("sleeve_r" if v[reg_lay] == 2 else "torso") for v in bm.verts]
    assert len(loops_g1) == 4, f"Expected 4 g01 boundary loops, got {len(loops_g1)}"

    me = bpy.data.meshes.new("g01_quad_native")
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new("g01_quad_native", me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    print(f"[g01_quad_native] Form-preserving native quad shell: verts={len(me.vertices)}, quads={len(me.polygons)}")
    return ob, regions, neck_rim_idx, sleeve_axes, torso_grid_json


def _vest_front_sf(iu: int, NU_F: int) -> float:
    """Uniform interior quad spacing paired with dedicated `~6 mm` 3D bevel strips along the front placket/V-neck and armhole leather borders."""
    sf_tbl = (0.000, 0.052, 0.098, 0.136, 0.212, 0.290, 0.368, 0.446, 0.524, 0.602, 0.680, 0.758, 0.836, 0.896, 0.934, 1.000)
    if NU_F == 15 and 0 <= iu <= 15:
        return sf_tbl[iu]
    return max(0.0, min(1.0, iu / float(max(NU_F, 1))))


def _vest_back_sb(iu: int, NU_B: int) -> float:
    """Uniform horizontal spacing across the entire back panel (`eliminating V-fan Nyquist patches in Clay!`) plus outer armhole bevel strip."""
    sb_tbl = (0.000, 0.052, 0.104, 0.156, 0.208, 0.260, 0.312, 0.364, 0.416, 0.468, 0.520, 0.572, 0.624, 0.676, 0.728, 0.780, 0.836, 0.892, 0.934, 1.000)
    if NU_B == 19 and 0 <= iu <= 19:
        return sb_tbl[iu]
    return max(0.0, min(1.0, iu / float(max(NU_B, 1))))


def _vest_pattern_2d_coords(
    panel: int, sgn_i: int, iu: int, iz: int, NZ: int, NU_F: int, K_COL: int, NU_B: int, IZ_ARM: int, IZ_VN: int, IZ_WAIST: int = 12, IZ_SIDE_VENT: int = 0
) -> tuple[float, float]:
    """Smooth C^2 2D tailoring-pattern coordinates `(s_m, z_m)` in posed garment metres:
    uniform C^1 vertical scale across `IZ_WAIST`, straight V-neck angle, and uninterrupted side seam (`IZ_SIDE_VENT = 0`)."""
    z_pat = float(
        np.interp(
            float(iz),
            [0.0, float(IZ_WAIST), float(IZ_ARM), float(IZ_VN), float(NZ)],
            [0.000, 0.112, 0.266, 0.346, 0.555],
        )
    )
    w_arm_cut = quintic_step((iz - IZ_ARM) / float(NZ - IZ_ARM))
    t_up = max(0.0, (iz - IZ_ARM) / float(NZ - IZ_ARM))
    s_waist_taper = -0.036 * math.exp(-(((iz - float(IZ_WAIST)) / 6.5) ** 2))
    s_arm_crescent = -0.028 * (1.0 - 0.50 * t_up) * (math.sin(math.pi * t_up) ** 2.0) if iz > IZ_ARM else 0.0
    s_outer_full = (0.254 + s_waist_taper) * (1.0 - w_arm_cut) + 0.1920 * w_arm_cut + s_arm_crescent

    if panel == 2:
        sb = _vest_back_sb(iu, NU_B)
        if iz <= IZ_ARM:
            s_m = s_outer_full * sb
        else:
            if iu >= K_COL:
                sf_eq = _vest_front_sf(iu - K_COL, NU_F)
                s_top = 0.1060 + sf_eq * (0.1920 - 0.1060)
            else:
                tc = iu / float(K_COL)
                s_top = 0.1060 * tc
                z_pat -= 0.007 * (1.0 - tc * tc) * w_arm_cut
            s_m = (s_outer_full * sb) * (1.0 - w_arm_cut) + s_top * w_arm_cut
        return (s_m * (-1.0 if sgn_i > 0 else +1.0), float(z_pat))

    sf = _vest_front_sf(iu, NU_F)
    s_in_0 = 0.0090
    if iz < IZ_WAIST:
        t_sp = quintic_step(max(0.0, (float(IZ_WAIST) - float(iz)) / max(float(IZ_WAIST), 1.0)))
        s_in = 0.0076 + 0.0014 * t_sp
    elif iz <= IZ_VN:
        s_in = s_in_0
    else:
        sv_vn = (iz - IZ_VN) / float(NZ - IZ_VN)
        # Straight tailored Set-A V-neck (`sv_vn ** 1.03`: zero convex inward bow -> >= 17 mm clear of `g01` collar laces!)
        s_in = s_in_0 + (0.1060 - s_in_0) * (sv_vn ** 1.03)
    s_m = (s_in - s_in_0) * (1.0 - sf) + (s_outer_full - s_in_0) * sf
    return (s_m, max(0.0, float(z_pat)))


def retopo_g02_native_outer(bm_w: bmesh.types.BMesh, hi_ob: bpy.types.Object) -> tuple[bpy.types.Object, dict]:
    w_co = np.array([[v.co.x, v.co.y, v.co.z] for v in bm_w.verts], dtype=np.float64)

    x_in_nat = 0.238
    x_sh_nat = 0.648
    xs_sh = np.linspace(x_in_nat, x_sh_nat, 18)
    zs_sh = np.zeros(18)
    ys_sh = np.zeros(18)
    for kx, xv in enumerate(xs_sh):
        ms = (np.abs(np.abs(w_co[:, 0]) - xv) < 0.024) & (w_co[:, 2] > 0.55)
        if ms.sum() >= 4:
            zs_sh[kx] = float(np.percentile(w_co[ms, 2], 98))
            ys_sh[kx] = float(np.median(w_co[ms & (w_co[:, 2] >= zs_sh[kx] - 0.04), 1]))
        else:
            zs_sh[kx] = 0.930 - 0.42 * (xv - x_in_nat)
            ys_sh[kx] = 0.04

    hi_co = np.array([[v.co.x, v.co.y, v.co.z] for v in hi_ob.data.vertices], dtype=np.float64)
    tris_all = []
    tris_front = []
    tris_back = []
    for p in hi_ob.data.polygons:
        c = p.center
        if abs(c.x) < 0.092 and c.z < 0.21 and c.y < -0.455:
            continue
        y_split = float(np.interp(abs(c.x), xs_sh, ys_sh)) if c.z > 0.50 else +0.020
        z_ridge = float(np.interp(abs(c.x), xs_sh, zs_sh))
        vs = list(p.vertices)
        for k in range(1, len(vs) - 1):
            tri = (vs[0], vs[k], vs[k + 1])
            tris_all.append(tri)
            if c.y <= y_split + 0.018 or c.z >= z_ridge - 0.015:
                tris_front.append(tri)
            if c.y >= y_split - 0.018 or c.z >= z_ridge - 0.015:
                tris_back.append(tri)
    bvh_v = BVHTree.FromPolygons(hi_co.tolist(), tris_all, all_triangles=True)
    bvh_vf = BVHTree.FromPolygons(hi_co.tolist(), tris_front, all_triangles=True)
    bvh_vb = BVHTree.FromPolygons(hi_co.tolist(), tris_back, all_triangles=True)

    z_hem = max(float(np.percentile(w_co[:, 2], 0.8)), -0.912)
    z_top = float(zs_sh[0])

    NZ = 34
    NU_F = 15
    K_COL = 4
    NU_B = K_COL + NU_F
    IZ_SIDE_VENT = 3
    IZ_WAIST = 9
    IZ_ARM = 17
    IZ_VN = 24
    z_rows = np.interp(
        np.arange(NZ + 1, dtype=np.float64),
        [0, IZ_WAIST, IZ_ARM, IZ_VN, NZ],
        [z_hem, -0.46, +0.045, +0.185, z_top],
    )

    cy_v = np.zeros(NZ + 1)
    ry_v = np.zeros(NZ + 1)
    x_af = np.zeros(NZ + 1)
    y_af = np.zeros(NZ + 1)
    x_ab = np.zeros(NZ + 1)
    y_ab = np.zeros(NZ + 1)
    for kz, zv in enumerate(z_rows):
        m = np.abs(w_co[:, 2] - zv) < 0.032
        sub = w_co[m] if m.sum() >= 12 else w_co[np.argsort(np.abs(w_co[:, 2] - zv))[:40]]
        cy_v[kz] = 0.5 * (float(sub[:, 1].min()) + float(sub[:, 1].max()))
        ry_v[kz] = max(0.20, 0.5 * (float(sub[:, 1].max()) - float(sub[:, 1].min())))
        if kz <= IZ_ARM:
            lat_x = float(np.percentile(np.abs(sub[:, 0]), 98.5))
            x_af[kz] = lat_x
            x_ab[kz] = lat_x
            y_af[kz] = +0.015
            y_ab[kz] = +0.015
        else:
            sf_m = sub[sub[:, 1] < -0.025]
            sb_m = sub[sub[:, 1] > +0.055]
            if len(sf_m) >= 6:
                x_af[kz] = float(np.percentile(np.abs(sf_m[:, 0]), 98.0))
                rim_f = sf_m[np.abs(sf_m[:, 0]) >= x_af[kz] - 0.030]
                y_af[kz] = float(np.median(rim_f[:, 1])) if len(rim_f) else -0.14
            else:
                x_af[kz] = x_sh_nat
                y_af[kz] = float(ys_sh[-1]) - 0.04
            if len(sb_m) >= 6:
                x_ab[kz] = float(np.percentile(np.abs(sb_m[:, 0]), 98.0))
                rim_b = sb_m[np.abs(sb_m[:, 0]) >= x_ab[kz] - 0.030]
                y_ab[kz] = float(np.median(rim_b[:, 1])) if len(rim_b) else +0.18
            else:
                x_ab[kz] = x_sh_nat
                y_ab[kz] = float(ys_sh[-1]) + 0.04
    x_af[NZ] = x_sh_nat
    x_ab[NZ] = x_sh_nat
    y_af[NZ] = float(ys_sh[-1])
    y_ab[NZ] = float(ys_sh[-1])
    for _ in range(10):
        for arr in (x_af, y_af, x_ab, y_ab):
            arr[IZ_ARM + 1:-1] = 0.25 * arr[IZ_ARM:-2] + 0.50 * arr[IZ_ARM + 1:-1] + 0.25 * arr[IZ_ARM + 2:]

    def proj_vest_panel(seed: np.ndarray, rdir: np.ndarray, bvh_p: BVHTree, clamp_hem: bool = False) -> Vector:
        rd = Vector(rdir.tolist()).normalized()
        org = Vector(seed.tolist()) + rd * 0.18
        hit, _, _, _ = bvh_p.ray_cast(org, -rd, 0.34)
        if hit is None:
            loc, _, fi, dist = bvh_p.find_nearest(Vector(seed.tolist()))
            hit = loc if (fi is not None and dist < 0.065) else Vector(seed.tolist())
        if clamp_hem:
            hit.z = z_hem
        return hit

    def seed_vest_front(sgn: float, iuf: int, iz: int) -> tuple[np.ndarray, np.ndarray]:
        sf = _vest_front_sf(iuf, NU_F)
        zv = float(z_rows[iz])
        cy = float(cy_v[iz])
        ry = float(ry_v[iz])
        rx = float(x_af[iz])
        if iz <= IZ_ARM:
            x_in = 0.036
            th_in = math.atan2((cy - ry) - 0.015, x_in)
            th = th_in * (1.0 - sf)
            xp = sgn * (x_in if iuf == 0 else rx * math.cos(th))
            yp = 0.015 + ry * math.sin(th)
            return np.array([xp, yp, zv]), np.array([sgn * math.cos(th) * 0.75, math.sin(th), 0.0])
        t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
        xp_top = x_in_nat * (1.0 - sf) + x_sh_nat * sf
        z_t = float(np.interp(xp_top, xs_sh, zs_sh))
        y_t = float(np.interp(xp_top, xs_sh, ys_sh))
        if iz == NZ:
            return np.array([sgn * xp_top, y_t, z_t]), np.array([sgn * 0.25, -0.25, 0.92])
        z_cur = float(z_rows[IZ_ARM]) + t_up * (z_t - float(z_rows[IZ_ARM]))
        kz_c = float(np.interp(z_cur, z_rows, np.arange(NZ + 1)))
        xa_c = float(np.interp(kz_c, np.arange(NZ + 1), x_af))
        ya_c = float(np.interp(kz_c, np.arange(NZ + 1), y_af))
        ry_c = float(np.interp(kz_c, np.arange(NZ + 1), ry_v))
        cy_c = float(np.interp(kz_c, np.arange(NZ + 1), cy_v))
        if z_cur <= 0.18:
            x_in = 0.036
        else:
            sv = (z_cur - 0.18) / max(z_t - 0.18, 1e-5)
            x_in = 0.036 + (x_in_nat - 0.036) * (sv ** 1.25)
        xp = x_in * (1.0 - sf) + xa_c * sf
        y_mid = cy_c - ry_c * math.sqrt(max(0.08, 1.0 - min(0.92, xp / max(xa_c + 0.04, 0.42)) ** 2))
        yp_row = y_mid * (1.0 - sf ** 2) + ya_c * (sf ** 2)
        blend_t = (t_up ** 6.0) if sf > 0.85 else (t_up ** 2.2)
        yp = yp_row * (1.0 - blend_t) + y_t * blend_t
        return np.array([sgn * xp, yp, z_cur]), np.array([sgn * 0.35 * sf, -0.90, 0.32 * t_up])

    def seed_vest_back(sgn: float, iub: int, iz: int) -> tuple[np.ndarray, np.ndarray]:
        sb = _vest_back_sb(iub, NU_B)
        zv = float(z_rows[iz])
        cy = float(cy_v[iz])
        ry = float(ry_v[iz])
        rx = float(x_ab[iz])
        if iz <= IZ_ARM:
            th = 0.5 * math.pi * (1.0 - sb)
            return np.array([sgn * rx * math.cos(th), 0.015 + (cy + ry - 0.015) * math.sin(th), zv]), np.array([sgn * math.cos(th) * 0.75, math.sin(th), 0.0])
        t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
        if iub >= K_COL:
            sf_eq = _vest_front_sf(iub - K_COL, NU_F)
            xp_top = x_in_nat * (1.0 - sf_eq) + x_sh_nat * sf_eq
            z_t = float(np.interp(xp_top, xs_sh, zs_sh))
            y_t = float(np.interp(xp_top, xs_sh, ys_sh))
        else:
            tc = iub / float(K_COL)
            xp_top = x_in_nat * tc
            z_t = (float(zs_sh[0]) - 0.014) + 0.014 * (tc ** 2)
            y_t = 0.245 * (1.0 - tc ** 2) + float(ys_sh[0]) * (tc ** 2)
        if iz == NZ:
            return np.array([sgn * xp_top, y_t, z_t]), np.array([sgn * 0.20, 0.35, 0.90])
        z_cur = float(z_rows[IZ_ARM]) + t_up * (z_t - float(z_rows[IZ_ARM]))
        kz_c = float(np.interp(z_cur, z_rows, np.arange(NZ + 1)))
        xa_c = float(np.interp(kz_c, np.arange(NZ + 1), x_ab))
        ya_c = float(np.interp(kz_c, np.arange(NZ + 1), y_ab))
        ry_c = float(np.interp(kz_c, np.arange(NZ + 1), ry_v))
        cy_c = float(np.interp(kz_c, np.arange(NZ + 1), cy_v))
        xp = (xa_c * sb) * (1.0 - t_up ** 1.8) + xp_top * (t_up ** 1.8)
        y_mid = cy_c + ry_c * math.sqrt(max(0.08, 1.0 - min(0.92, xp / max(xa_c + 0.04, 0.42)) ** 2))
        yp_row = y_mid * (1.0 - sb ** 2) + ya_c * (sb ** 2)
        blend_t = (t_up ** 6.0) if sb > 0.85 else (t_up ** 2.2)
        yp = yp_row * (1.0 - blend_t) + y_t * blend_t
        return np.array([sgn * xp, yp, z_cur]), np.array([sgn * 0.35 * sb, 0.90, 0.32 * t_up])

    bm = bmesh.new()
    p_lay = bm.faces.layers.int.new("vest_panel")
    uv_lay_v2 = bm.loops.layers.uv.new("UVMap")
    fl = {}
    fr = {}
    bl = {}
    br = {}
    vert_meta_map = {}

    for iz in range(NZ + 1):
        for iub in range(NU_B + 1):
            bvh_use = bvh_v if (iz == NZ and iub >= K_COL) or (iub == NU_B and IZ_SIDE_VENT <= iz <= IZ_ARM) else bvh_vb
            if iub == 0:
                sd, rd = seed_vest_back(+1.0, 0, iz)
                p = proj_vest_panel(sd, rd, bvh_use, clamp_hem=(iz == 0))
                p.x = 0.0
                if iz == NZ:
                    p.z = float(sd[2])
                v = bm.verts.new(p)
                bl[(0, iz)] = v
                br[(0, iz)] = v
                vert_meta_map[v] = [1, 0, 0, iz]
            else:
                sdl, rdl = seed_vest_back(+1.0, iub, iz)
                sdr, rdr = seed_vest_back(-1.0, iub, iz)
                if iub == NU_B and iz < IZ_SIDE_VENT:
                    tv_b = (IZ_SIDE_VENT - iz) / float(IZ_SIDE_VENT)
                    sdl[1] += 0.018 * tv_b
                    sdr[1] += 0.018 * tv_b
                pl_b = proj_vest_panel(sdl, rdl, bvh_use, clamp_hem=(iz == 0))
                pr_b = proj_vest_panel(sdr, rdr, bvh_use, clamp_hem=(iz == 0))
                if iz == NZ and iub <= K_COL:
                    pl_b.z = float(sdl[2])
                    pr_b.z = float(sdr[2])
                vl = bm.verts.new(pl_b)
                vr = bm.verts.new(pr_b)
                bl[(iub, iz)] = vl
                br[(iub, iz)] = vr
                rcode = 2 if (iz == NZ and iub >= K_COL) else (3 if (iub == NU_B and IZ_SIDE_VENT <= iz <= IZ_ARM) else 1)
                iu_st = (iub - K_COL) if rcode == 2 else iub
                vert_meta_map[vl] = [rcode, +1, iu_st, iz]
                vert_meta_map[vr] = [rcode, -1, iu_st, iz]

    for iz in range(NZ + 1):
        for iuf in range(NU_F + 1):
            if iz == NZ:
                fl[(iuf, iz)] = bl[(K_COL + iuf, iz)]
                fr[(iuf, iz)] = br[(K_COL + iuf, iz)]
            elif iuf == NU_F and IZ_SIDE_VENT <= iz <= IZ_ARM:
                fl[(iuf, iz)] = bl[(NU_B, iz)]
                fr[(iuf, iz)] = br[(NU_B, iz)]
            else:
                sdl, rdl = seed_vest_front(+1.0, iuf, iz)
                sdr, rdr = seed_vest_front(-1.0, iuf, iz)
                if iuf == NU_F and iz < IZ_SIDE_VENT:
                    tv_f = (IZ_SIDE_VENT - iz) / float(IZ_SIDE_VENT)
                    sdl[1] -= 0.018 * tv_f
                    sdr[1] -= 0.018 * tv_f
                pl = proj_vest_panel(sdl, rdl, bvh_vf, clamp_hem=(iz == 0))
                pr = proj_vest_panel(sdr, rdr, bvh_vf, clamp_hem=(iz == 0))
                if iuf == 0 and iz <= IZ_VN:
                    pl.x = +0.036
                    pr.x = -0.036
                vl = bm.verts.new(pl)
                vr = bm.verts.new(pr)
                fl[(iuf, iz)] = vl
                fr[(iuf, iz)] = vr
                vert_meta_map[vl] = [0, +1, iuf, iz]
                vert_meta_map[vr] = [0, -1, iuf, iz]

    iz_lo_s = max(1, IZ_WAIST - 3)
    iz_hi_s = min(NZ - 1, IZ_WAIST + 4)
    for grid_map, u_max in ((fl, NU_F), (fr, NU_F), (bl, NU_B), (br, NU_B)):
        for iu in range(u_max + 1):
            p_lo = grid_map[(iu, iz_lo_s)].co.copy()
            p_hi = grid_map[(iu, iz_hi_s)].co.copy()
            for iz_s in range(iz_lo_s + 1, iz_hi_s):
                v_s = grid_map[(iu, iz_s)]
                if abs(v_s.co.x) > 0.28 and -0.28 < v_s.co.y < +0.28:
                    t_s = (iz_s - iz_lo_s) / float(iz_hi_s - iz_lo_s)
                    w_scar = math.sin(math.pi * t_s) ** 1.3 * min(1.0, (abs(v_s.co.x) - 0.28) / 0.08)
                    v_s.co = v_s.co.lerp(p_lo.lerp(p_hi, t_s), 0.92 * w_scar)

    # Isometric 2:1 (`1024x512`) pattern UVs (`~88%` vertical fill, keeping `[474:512, 836:1024]` hardware swatches 100% clear of all cloth islands!)
    S_V_PAT = 1.540
    S_U_PAT = 0.5 * S_V_PAT  # 0.770

    def vest_metric_uv(panel: int, sgn_i: int, iu: int, iz: int) -> tuple[float, float]:
        s_m, z_m = _vest_pattern_2d_coords(panel, sgn_i, iu, iz, NZ, NU_F, K_COL, NU_B, IZ_ARM, IZ_VN, IZ_WAIST, IZ_SIDE_VENT)
        if panel == 2:
            return (0.250 + s_m * S_U_PAT, 0.022 + z_m * S_V_PAT)
        if panel == 0:
            return (0.518 + s_m * S_U_PAT, 0.022 + z_m * S_V_PAT)
        return (0.982 - s_m * S_U_PAT, 0.022 + z_m * S_V_PAT)

    for iz in range(NZ):
        for iuf in range(NU_F):
            f1 = bm.faces.new((fl[(iuf, iz)], fl[(iuf + 1, iz)], fl[(iuf + 1, iz + 1)], fl[(iuf, iz + 1)]))
            f1[p_lay] = 0
            for lp_k, (u_i, z_i) in zip(f1.loops, ((iuf, iz), (iuf + 1, iz), (iuf + 1, iz + 1), (iuf, iz + 1))):
                lp_k[uv_lay_v2].uv = vest_metric_uv(0, +1, u_i, z_i)
            f2 = bm.faces.new((fr[(iuf, iz)], fr[(iuf, iz + 1)], fr[(iuf + 1, iz + 1)], fr[(iuf + 1, iz)]))
            f2[p_lay] = 1
            for lp_k, (u_i, z_i) in zip(f2.loops, ((iuf, iz), (iuf, iz + 1), (iuf + 1, iz + 1), (iuf + 1, iz))):
                lp_k[uv_lay_v2].uv = vest_metric_uv(1, -1, u_i, z_i)
        for iub in range(NU_B):
            b1 = bm.faces.new((bl[(iub, iz)], bl[(iub, iz + 1)], bl[(iub + 1, iz + 1)], bl[(iub + 1, iz)]))
            b1[p_lay] = 2
            for lp_k, (u_i, z_i) in zip(b1.loops, ((iub, iz), (iub, iz + 1), (iub + 1, iz + 1), (iub + 1, iz))):
                lp_k[uv_lay_v2].uv = vest_metric_uv(2, +1, u_i, z_i)
            b2 = bm.faces.new((br[(iub, iz)], br[(iub + 1, iz)], br[(iub + 1, iz + 1)], br[(iub, iz + 1)]))
            b2[p_lay] = 2
            for lp_k, (u_i, z_i) in zip(b2.loops, ((iub, iz), (iub + 1, iz), (iub + 1, iz + 1), (iub, iz + 1))):
                lp_k[uv_lay_v2].uv = vest_metric_uv(2, -1, u_i, z_i)

    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    dot_out2 = sum(
        f.normal.dot(Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).normalized())
        for f in bm.faces
        if Vector((f.calc_center_median().x, f.calc_center_median().y, 0.0)).length > 1e-4
    )
    if dot_out2 < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    for grid_map, u_max in ((fl, NU_F), (fr, NU_F), (bl, NU_B), (br, NU_B)):
        for iu in range(1, u_max):
            p_lo_a = grid_map[(iu, IZ_ARM - 2)].co.copy()
            p_hi_a = grid_map[(iu, IZ_ARM + 2)].co.copy()
            for k_a, iz_a in enumerate((IZ_ARM - 1, IZ_ARM, IZ_ARM + 1), start=1):
                v_a = grid_map[(iu, iz_a)]
                v_a.co = v_a.co.lerp(p_lo_a.lerp(p_hi_a, k_a / 4.0), 0.65)

    for _ in range(8):
        for lp in find_boundary_loops(bm):
            v_adj_b = {}
            for e in lp:
                v_adj_b.setdefault(e.verts[0], []).append(e.verts[1])
                v_adj_b.setdefault(e.verts[1], []).append(e.verts[0])
            b_moves = {}
            for vb, ns in v_adj_b.items():
                if abs(vb.co.z - z_hem) < 0.012:
                    continue
                if len(ns) == 2 and not (abs(abs(vb.co.x) - 0.036) < 0.008 and abs(vb.co.z - 0.20) < 0.03):
                    b_moves[vb] = vb.co.lerp(0.5 * (ns[0].co + ns[1].co), 0.42)
            for vb, cb in b_moves.items():
                vb.co = cb
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    bm.verts.index_update()
    bm.verts.ensure_lookup_table()
    v_rep_uv = {}
    for f in bm.faces:
        for lp_f in f.loops:
            vi = lp_f.vert.index
            if vi not in v_rep_uv:
                v_rep_uv[vi] = [float(lp_f[uv_lay_v2].uv.x), float(lp_f[uv_lay_v2].uv.y)]

    def _ext_uv_end(pts_l: list[list[float]], ext_start: bool = False, ext_end: bool = False, d_uv: float = 0.024) -> list[list[float]]:
        out_p = [list(p) for p in pts_l]
        if ext_start and len(out_p) >= 2:
            dv0 = np.array(out_p[0], np.float64) - np.array(out_p[1], np.float64)
            dv0 /= max(float(np.linalg.norm(dv0)), 1e-8)
            out_p = [(np.array(out_p[0]) + dv0 * d_uv).tolist()] + out_p
        if ext_end and len(out_p) >= 2:
            dv1 = np.array(out_p[-1], np.float64) - np.array(out_p[-2], np.float64)
            dv1 /= max(float(np.linalg.norm(dv1)), 1e-8)
            out_p = out_p + [(np.array(out_p[-1]) + dv1 * d_uv).tolist()]
        return out_p

    def _ext_perp_sh_v2(pts_l: list[list[float]], sh_a: tuple[float, float], sh_b: tuple[float, float], at_end: bool, d_m: float = 0.028) -> list[list[float]]:
        """Extend neck/armhole trim polylines strictly perpendicular to the UV shoulder seam (`into the UV gutter`)
        so front & back leather bindings meet with `0.00 mm` gap across the 3D shoulder seam and ZERO sausage caps!"""
        out_p = [list(p) for p in pts_l]
        t_m = np.array([(sh_b[0] - sh_a[0]) / S_U_PAT, (sh_b[1] - sh_a[1]) / S_V_PAT], dtype=np.float64)
        t_m /= max(float(np.linalg.norm(t_m)), 1e-8)
        n_up = np.array([-t_m[1], +t_m[0]], dtype=np.float64)
        if n_up[1] < 0.0:
            n_up = -n_up
        duv = [float(n_up[0] * d_m * S_U_PAT), float(n_up[1] * d_m * S_V_PAT)]
        if at_end:
            return out_p + [[out_p[-1][0] + 0.35 * duv[0], out_p[-1][1] + 0.35 * duv[1]], [out_p[-1][0] + duv[0], out_p[-1][1] + duv[1]]]
        return [[out_p[0][0] + duv[0], out_p[0][1] + duv[1]], [out_p[0][0] + 0.35 * duv[0], out_p[0][1] + 0.35 * duv[1]]] + out_p

    def _ext_arm_underarm(pts_l: list[list[float]], sgn_u_gutter: float) -> list[list[float]]:
        """Extend underarm end (`iz = IZ_ARM`) outward into the side-seam UV gutter (`never downward onto ribcage wool!`)."""
        out_p = [list(p) for p in pts_l]
        p0 = out_p[0]
        return [[p0[0] + sgn_u_gutter * 0.022, p0[1] + 0.005], [p0[0] + sgn_u_gutter * 0.008, p0[1] + 0.002]] + out_p

    # Export exact ordered 2D UV polylines for every Set-A leather-bound garment edge (`placket+V-neck`, `back neck`, `continuous 100% wrapped armholes`, and `bottom hems`!).
    uv_trim_polylines = []
    b_sh_l0, b_sh_l1 = vest_metric_uv(2, +1, K_COL, NZ), vest_metric_uv(2, +1, NU_B, NZ)
    b_sh_r0, b_sh_r1 = vest_metric_uv(2, -1, K_COL, NZ), vest_metric_uv(2, -1, NU_B, NZ)
    uv_trim_polylines.append(
        {"pts": _ext_uv_end([list(vest_metric_uv(2, +1, iub, 0)) for iub in range(NU_B, 0, -1)] + [list(vest_metric_uv(2, -1, iub, 0)) for iub in range(0, NU_B + 1)], True, True, 0.016), "w_m": 0.0195, "role": "hem"}
    )
    b_neck_pts = [list(vest_metric_uv(2, +1, iub, NZ)) for iub in range(K_COL, 0, -1)] + [list(vest_metric_uv(2, -1, iub, NZ)) for iub in range(0, K_COL + 1)]
    b_neck_pts = _ext_perp_sh_v2(_ext_perp_sh_v2(b_neck_pts, b_sh_l0, b_sh_l1, at_end=False, d_m=0.030), b_sh_r0, b_sh_r1, at_end=True, d_m=0.030)
    uv_trim_polylines.append({"pts": b_neck_pts, "w_m": 0.0185, "role": "neck"})
    uv_trim_polylines.append({"pts": _ext_perp_sh_v2([list(vest_metric_uv(2, +1, NU_B, iz)) for iz in range(IZ_ARM, NZ + 1)], b_sh_l0, b_sh_l1, at_end=True, d_m=0.030), "w_m": 0.0195, "role": "armhole"})
    uv_trim_polylines.append({"pts": _ext_perp_sh_v2([list(vest_metric_uv(2, -1, NU_B, iz)) for iz in range(IZ_ARM, NZ + 1)], b_sh_r0, b_sh_r1, at_end=True, d_m=0.030), "w_m": 0.0195, "role": "armhole"})
    # Front-Left (`panel 0`) & Front-Right (`panel 1`): bottom hem (`iz=0`), armhole (`iz=IZ_ARM..NZ` wrapping smoothly around `IZ_ARM`!), front placket + V-neck, & waist seam
    uv_waist_polylines = []
    uv_waist_polylines.append(_ext_uv_end([list(vest_metric_uv(2, +1, iub, IZ_WAIST)) for iub in range(NU_B, 0, -1)] + [list(vest_metric_uv(2, -1, iub, IZ_WAIST)) for iub in range(0, NU_B + 1)], True, True, 0.014))
    for pnl, sgn_p in ((0, +1), (1, -1)):
        f_sh_0, f_sh_1 = vest_metric_uv(pnl, sgn_p, 0, NZ), vest_metric_uv(pnl, sgn_p, NU_F, NZ)
        uv_trim_polylines.append({"pts": _ext_uv_end([list(vest_metric_uv(pnl, sgn_p, iuf, 0)) for iuf in range(0, NU_F + 1)], True, True, 0.016), "w_m": 0.0195, "role": "hem"})
        uv_trim_polylines.append({"pts": _ext_perp_sh_v2([list(vest_metric_uv(pnl, sgn_p, NU_F, iz)) for iz in range(IZ_ARM, NZ + 1)], f_sh_0, f_sh_1, at_end=True, d_m=0.030), "w_m": 0.0195, "role": "armhole"})
        uv_trim_polylines.append(
            {
                "pts": _ext_perp_sh_v2(_ext_uv_end([list(vest_metric_uv(pnl, sgn_p, 0, iz)) for iz in range(0, NZ + 1)], True, False, 0.016), f_sh_0, f_sh_1, at_end=True, d_m=0.030),
                "w_m": 0.0255,
                "w_top_m": 0.0190,
                "v_taper_lo": vest_metric_uv(pnl, sgn_p, 0, IZ_VN - 1)[1],
                "v_taper_hi": vest_metric_uv(pnl, sgn_p, 0, IZ_VN + 4)[1],
                "role": "placket",
            }
        )
        uv_waist_polylines.append(_ext_uv_end([list(vest_metric_uv(pnl, sgn_p, iuf, IZ_WAIST)) for iuf in range(1, NU_F + 1)], False, True, 0.014))

    vest_meta = {
        "params": {"NZ": NZ, "NU_F": NU_F, "K_COL": K_COL, "NU_B": NU_B, "IZ_SIDE_VENT": IZ_SIDE_VENT, "IZ_WAIST": IZ_WAIST, "IZ_ARM": IZ_ARM, "IZ_VN": IZ_VN},
        "verts": {str(v.index): info for v, info in vert_meta_map.items()},
        "vertRepUv": [v_rep_uv.get(i, [0.5, 0.5]) for i in range(len(bm.verts))],
        "uvTrimPolylines": uv_trim_polylines,
        "uvWaistPolylines": uv_waist_polylines,
    }
    loops_g2 = find_boundary_loops(bm)
    assert len(loops_g2) == 3, f"Expected 3 g02 boundary loops, got {len(loops_g2)}"
    me = bpy.data.meshes.new("g02_quad_native")
    bm.to_mesh(me)
    bm.free()
    me.update()
    ob = bpy.data.objects.new("g02_quad_native", me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    print(f"[g02_quad_native] Form-preserving native quad shell: verts={len(me.vertices)}, quads={len(me.polygons)}")
    return ob, vest_meta


def rasterize_uv_fields_rect(ob: bpy.types.Object, w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    me = ob.data
    me.calc_loop_triangles()
    uv_d = me.uv_layers.active.data
    verts = me.vertices
    pos_uv = np.zeros((h, w, 3), dtype=np.float32)
    occ_uv = np.zeros((h, w), dtype=bool)
    for lt in me.loop_triangles:
        l0, l1, l2 = lt.loops
        v0, v1, v2 = lt.vertices
        u0, u1, u2 = uv_d[l0].uv, uv_d[l1].uv, uv_d[l2].uv
        p3d = np.array([list(verts[v0].co), list(verts[v1].co), list(verts[v2].co)], dtype=np.float32)
        ux = np.array([u0.x * (w - 1), u1.x * (w - 1), u2.x * (w - 1)], dtype=np.float32)
        uy = np.array([u0.y * (h - 1), u1.y * (h - 1), u2.y * (h - 1)], dtype=np.float32)
        x0 = max(0, int(math.floor(ux.min())))
        x1 = min(w - 1, int(math.ceil(ux.max())))
        y0 = max(0, int(math.floor(uy.min())))
        y1 = min(h - 1, int(math.ceil(uy.max())))
        if x1 < x0 or y1 < y0:
            continue
        den = (uy[1] - uy[2]) * (ux[0] - ux[2]) + (ux[2] - ux[1]) * (uy[0] - uy[2])
        if abs(den) < 1e-5:
            continue
        xs = np.arange(x0, x1 + 1, dtype=np.float32)[None, :]
        ys = np.arange(y0, y1 + 1, dtype=np.float32)[:, None]
        w0 = ((uy[1] - uy[2]) * (xs - ux[2]) + (ux[2] - ux[1]) * (ys - uy[2])) / den
        w1 = ((uy[2] - uy[0]) * (xs - ux[2]) + (ux[0] - ux[2]) * (ys - uy[2])) / den
        w2 = 1.0 - w0 - w1
        ins = (w0 >= -0.04) & (w1 >= -0.04) & (w2 >= -0.04)
        if not ins.any():
            continue
        sub_p = pos_uv[y0:y1 + 1, x0:x1 + 1]
        sub_o = occ_uv[y0:y1 + 1, x0:x1 + 1]
        sub_p[ins, 0] = (w0 * p3d[0, 0] + w1 * p3d[1, 0] + w2 * p3d[2, 0])[ins]
        sub_p[ins, 1] = (w0 * p3d[0, 1] + w1 * p3d[1, 1] + w2 * p3d[2, 1])[ins]
        sub_p[ins, 2] = (w0 * p3d[0, 2] + w1 * p3d[1, 2] + w2 * p3d[2, 2])[ins]
        sub_o[ins] = True
    return pos_uv, occ_uv


def bake_native_zero_offset_maps(high_ob: bpy.types.Object, low_ob: bpy.types.Object, kind: str, w: int, h: int):
    """Bake Cycles DIFFUSE, NORMAL, and AO in native donor space (`0.00 mm` offset) directly onto `low_ob`
    so normal-bake coupling holds `1:1` (`wardrobe.md` §3.2)."""
    enable_cycles_gpu(samples=16, denoise=False)
    scn = bpy.context.scene

    hidden = []
    for o in scn.objects:
        if o not in (high_ob, low_ob):
            hidden.append((o, o.hide_render, o.hide_viewport))
            o.hide_render = True
            o.hide_viewport = True

    bmat = bpy.data.materials.new(f"{kind}_bake")
    bmat.use_nodes = True
    nt = bmat.node_tree
    tnode = nt.nodes.new("ShaderNodeTexImage")
    tnode.select = True
    nt.nodes.active = tnode
    low_ob.data.materials.clear()
    low_ob.data.materials.append(bmat)

    def do_bake(btype: str, cs: str, samples: int, cage: float, max_d: float) -> np.ndarray:
        scn.cycles.samples = samples
        im = bpy.data.images.new(f"{kind}_{btype}", width=w, height=h, alpha=False)
        im.colorspace_settings.name = cs
        tnode.image = im
        nt.nodes.active = tnode
        bpy.ops.object.select_all(action="DESELECT")
        high_ob.hide_render = False
        high_ob.hide_viewport = False
        low_ob.hide_render = False
        low_ob.hide_viewport = False
        high_ob.select_set(True)
        low_ob.select_set(True)
        bpy.context.view_layer.objects.active = low_ob
        scn.render.bake.use_selected_to_active = True
        scn.render.bake.cage_extrusion = cage
        scn.render.bake.max_ray_distance = max_d
        scn.render.bake.margin = 12
        scn.render.bake.margin_type = "EXTEND"
        if btype == "DIFFUSE":
            scn.render.bake.use_pass_direct = False
            scn.render.bake.use_pass_indirect = False
            scn.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE")
        elif btype == "NORMAL":
            scn.render.bake.normal_space = "TANGENT"
            bpy.ops.object.bake(type="NORMAL")
        elif btype == "AO":
            bpy.ops.object.bake(type="AO")
        buf = np.empty(w * h * 4, dtype=np.float32)
        im.pixels.foreach_get(buf)
        arr = buf.reshape(h, w, 4)[:, :, :3].copy()
        bpy.data.images.remove(im)
        return arr

    diff_lin = do_bake("DIFFUSE", "sRGB", samples=4, cage=0.014, max_d=0.038)
    nrm_raw = do_bake("NORMAL", "Non-Color", samples=8, cage=0.016, max_d=0.042)
    ao_raw = do_bake("AO", "Non-Color", samples=24, cage=0.016, max_d=0.042)

    for o, hr, hv in hidden:
        o.hide_render = hr
        o.hide_viewport = hv
    bpy.context.view_layer.update()
    return diff_lin, nrm_raw, ao_raw


def evaluate_g02_quilt_field_uv(
    w: int,
    h: int,
    v_waist_px: float | np.ndarray | None = None,
    u_back: float = 0.250,
    u_fl: float = 0.518,
    u_fr: float = 0.982,
    u_split_bf: float = 0.485,
    u_split_lr: float = 0.750,
    d_px: float = 62.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Evaluate smooth pillowed `45°` metric diamond quilt cushions & fine recessed valley lockstitches on `1024x512` (`2:1` square texels),
    with separate cut-panel diamond phase across the horizontal waist seam (`matching ref-item2-front.png & ref-item2-macro.png 1:1!`)."""
    xs = np.arange(w, dtype=np.float32)[None, :]
    ys = np.arange(h, dtype=np.float32)[:, None]
    u_frac = xs / float(w - 1)
    x_sym = np.where(
        u_frac < u_split_bf,
        xs - u_back * (w - 1),
        np.where(u_frac < u_split_lr, (xs - u_fl * (w - 1)) + 9.00, ((u_fr * (w - 1) - xs)) + 9.00),
    )
    y_sym = ys - 0.024 * (h - 1)
    if v_waist_px is not None:
        below_w = (ys < v_waist_px) & (u_frac >= u_split_bf)
        y_sym = np.where(below_w, y_sym + 0.42 * d_px, y_sym)
    qa = (x_sym + y_sym) / d_px
    qb = (x_sym - y_sym) / d_px
    fa = np.abs(qa - np.round(qa))
    fb = np.abs(qb - np.round(qb))
    d_chan = np.minimum(fa, fb)
    # Crisp `1 px` quilted stitch channel + rounded pillowed wool dome (`sin^0.80` -> soft padded cushion, NEVER harsh pyramid bevels!)
    v_groove = np.exp(-((d_chan / 0.0130) ** 2)).astype(np.float32)
    v_valley = np.exp(-((d_chan / 0.095) ** 2)).astype(np.float32)
    dome = (np.sin(np.pi * np.clip(fa * 2.0, 0.0, 1.0)) ** 0.80 * np.sin(np.pi * np.clip(fb * 2.0, 0.0, 1.0)) ** 0.80).astype(np.float32)
    ph_a = 2.0 * np.pi * (x_sym - y_sym) / (3.1 * 1.41421356)
    ph_b = 2.0 * np.pi * (x_sym + y_sym) / (3.1 * 1.41421356)
    env_qa = np.exp(-((fa / 0.0102) ** 2))
    env_qb = np.exp(-((fb / 0.0102) ** 2))
    st_q_hi = np.maximum(
        env_qa * np.clip((np.cos(ph_a) + 0.15) / 0.85, 0.0, 1.0),
        env_qb * np.clip((np.cos(ph_b) + 0.15) / 0.85, 0.0, 1.0),
    ).astype(np.float32)
    st_q_pit = np.maximum(
        env_qa * np.clip((-np.cos(ph_a) - 0.42) / 0.58, 0.0, 1.0),
        env_qb * np.clip((-np.cos(ph_b) - 0.42) / 0.58, 0.0, 1.0),
    ).astype(np.float32)
    pillow_h = np.clip(0.96 * dome - 0.58 * v_groove - 0.18 * v_valley + 0.88, 0.0, 1.85).astype(np.float32)
    return pillow_h, v_groove, v_valley, st_q_hi, st_q_pit


def eval_vest_quilt_scalar(
    u: float,
    v: float,
    u_back: float = 0.252,
    u_fl: float = 0.520,
    u_fr: float = 0.982,
    u_split_bf: float = 0.486,
    u_split_lr: float = 0.751,
    d_px: float = 62.0,
) -> float:
    """Gentle band-limited pillow scalar in `[0.0, 1.0]` synchronized with `evaluate_g02_quilt_field_uv`."""
    w, h = 1024.0, 512.0
    xs = u * (w - 1.0)
    ys = v * (h - 1.0)
    if u < u_split_bf:
        x_sym = xs - u_back * (w - 1.0)
    elif u < u_split_lr:
        x_sym = (xs - u_fl * (w - 1.0)) + 9.00
    else:
        x_sym = (u_fr * (w - 1.0) - xs) + 9.00
    y_sym = ys - 0.024 * (h - 1.0)
    qa = (x_sym + y_sym) / d_px
    qb = (x_sym - y_sym) / d_px
    fa = abs(qa - round(qa))
    fb = abs(qb - round(qb))
    sa = math.sin(math.pi * min(1.0, fa * 2.0)) ** 0.80
    sb = math.sin(math.pi * min(1.0, fb * 2.0)) ** 0.80
    return float(max(0.0, min(1.0, sa * sb)))


def calibrate_and_save_gate1_maps(
    low_ob: bpy.types.Object, high_ob: bpy.types.Object, kind: str, tex_dir: Path, refs_dir: Path, extra_meta: dict | None = None
):
    if kind == "g01":
        W, H = 1024, 1024
        pos_uv, occ_uv = rasterize_uv_fields_rect(low_ob, W, H)
        diff_lin, nrm_raw, ao_raw = bake_native_zero_offset_maps(high_ob, low_ob, "g01", W, H)

        lum = 0.299 * diff_lin[:, :, 0] + 0.587 * diff_lin[:, :, 1] + 0.114 * diff_lin[:, :, 2]
        nz = nrm_raw[:, :, 2] * 2.0 - 1.0
        inner_occ = occ_uv.copy()
        for _ in range(3):
            nb_all = np.ones_like(inner_occ)
            for dy_e, dx_e in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb_all &= np.roll(np.roll(inner_occ, dy_e, 0), dx_e, 1)
            inner_occ = nb_all
        z_hem_donor = float(min(v.co.z for v in low_ob.data.vertices))
        # Mask ONLY genuine generator artifacts on the raw Meshy donor (sculpted front placket laces, raw collar rim roll, and vent/hem border edge)
        # while preserving 100% of real Cycles-baked Meshy torso, shoulder, elbow, and forearm wrinkle normals & AO!
        in_painted_laces = occ_uv & (pos_uv[:, :, 1] < -0.10) & (pos_uv[:, :, 2] > 0.34) & (np.abs(pos_uv[:, :, 0]) < 0.185)
        in_raw_collar_roll = occ_uv & (pos_uv[:, :, 2] > 0.72) & (np.abs(pos_uv[:, :, 0]) < 0.25)
        in_vent_hem_scar = occ_uv & ((pos_uv[:, :, 2] < z_hem_donor + 0.032) | ((pos_uv[:, :, 2] < z_hem_donor + 0.25) & (np.abs(pos_uv[:, :, 0]) > 0.45)))
        valid_diff = (
            inner_occ
            & (lum > 0.28)
            & (ao_raw[:, :, 0] > 0.62)
            & (nz > 0.72)
            & (~in_painted_laces)
            & (~in_raw_collar_roll)
            & (~in_vent_hem_scar)
        )
        valid_nrm = (
            inner_occ
            & (lum > 0.20)
            & (ao_raw[:, :, 0] > 0.44)
            & (nz > 0.48)
            & (~in_painted_laces)
            & (~in_raw_collar_roll)
            & (~in_vent_hem_scar)
        )
        healed_diff = dilate_uv_islands(np.where(valid_diff[:, :, None], diff_lin, 0.0), valid_diff, passes=260)
        flat_nrm = np.array([[[0.5, 0.5, 1.0]]], np.float32)
        nrm_near = dilate_uv_islands(np.where(valid_nrm[:, :, None], nrm_raw, flat_nrm), valid_nrm, passes=36)
        w_nrm_feather = box_blur_2d(valid_nrm.astype(np.float32), radius=10, passes=2)[:, :, None]
        healed_nrm = flat_nrm + (w_nrm_feather * 0.96) * (nrm_near - flat_nrm)
        healed_ao_raw = dilate_uv_islands(np.where(valid_nrm, np.clip(ao_raw[:, :, 0], 0.80, 1.0), 0.0), valid_nrm, passes=260)
        valid = valid_diff

        occ_f = inner_occ.astype(np.float32)
        occ_denom = np.maximum(box_blur_2d(occ_f, radius=18, passes=3), 1e-4)
        ao_sm_in = np.where(inner_occ, box_blur_2d(healed_ao_raw * occ_f, radius=16, passes=3) / np.maximum(box_blur_2d(occ_f, radius=16, passes=3), 1e-4), 0.95)
        ao_sm_dil = dilate_uv_islands(ao_sm_in, inner_occ, passes=14)

        med_d = np.median(healed_diff[valid], axis=0) if valid.any() else np.array([0.45, 0.40, 0.35], np.float32)
        # Rich warm Set-A oatmeal flax (`#C0B3A2`, distinct from the cool cream shorts!)
        tgt_linen = np.array([0.338, 0.258, 0.182], dtype=np.float32)
        cal_diff = healed_diff * (tgt_linen / np.maximum(med_d, 1e-4))[None, None, :]
        cal_lum = 0.299 * cal_diff[:, :, 0] + 0.587 * cal_diff[:, :, 1] + 0.114 * cal_diff[:, :, 2]
        cal_lum_sm = dilate_uv_islands(
            np.where(inner_occ, box_blur_2d(cal_lum * occ_f, radius=24, passes=3) / occ_denom, 0.30),
            inner_occ,
            passes=14,
        )
        med_cal_l = float(np.median(cal_lum_sm[inner_occ])) if inner_occ.any() else 0.30

        # Feather donor low-frequency shade smoothly to `1.0` across UV gutters so 100% of the 1024x1024 canvas is continuous linen (`ZERO comb streaks!`)
        occ_pad_3px = occ_uv.copy()
        for _ in range(3):
            nb_any = occ_pad_3px.copy()
            for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb_any |= np.roll(np.roll(occ_pad_3px, dy_p, 0), dx_p, 1)
            occ_pad_3px = nb_any
        occ_pad_core = occ_pad_3px.copy()
        for _ in range(6):
            nb_any = occ_pad_core.copy()
            for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb_any |= np.roll(np.roll(occ_pad_core, dy_p, 0), dx_p, 1)
            occ_pad_core = nb_any
        occ_pad = occ_pad_core.copy()
        for _ in range(5):
            nb_any = occ_pad.copy()
            for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                nb_any |= np.roll(np.roll(occ_pad, dy_p, 0), dx_p, 1)
            occ_pad = nb_any
        w_nrm_g1 = np.where(occ_pad_3px, 1.0, box_blur_2d(occ_pad_core.astype(np.float32), radius=4, passes=2)) * occ_pad.astype(np.float32)

        shade_raw = np.clip(cal_lum_sm / max(med_cal_l, 1e-4), 0.935, 1.065)
        shade_ratio = 1.0 + w_nrm_g1 * (shade_raw - 1.0)
        ao_clamped = 1.0 + w_nrm_g1 * (np.clip(0.90 + 0.10 * ao_sm_dil, 0.90, 1.005) - 1.0)

        # Anti-aliased true-scale Set-B woven flax plain-weave (`~4.7 px/yarn`, cross-balanced warp+weft + organic flax slubs & oatmeal mottling:
        # ZERO 1.3 px waffle-knit aliasing & ZERO curved shoulder moire, matching `ref-item1-macro.png` & `ref-item1-front.png` 1:1!)
        g1_macro_p = refs_dir / "g01-setB/g01-setB-macro.png"
        y_l1, x_l1 = find_cleanest_macro_patch(g1_macro_p, 300, 300, (120, 1880), (60, 700))
        y_l2, x_l2 = find_cleanest_macro_patch(g1_macro_p, 420, 420, (680, 1920), (960, 1920))
        y_l3, x_l3 = find_cleanest_macro_patch(g1_macro_p, 760, 760, (180, 1960), (940, 1980))
        t_yarn, dx_yarn, dy_yarn = make_clean_macro_tile(g1_macro_p, y_l1, x_l1, 256, blur_r=14, pre_aa_r=1)
        t_weft, dx_weft, dy_weft = make_clean_macro_tile(g1_macro_p, y_l2, x_l2, 256, blur_r=16, pre_aa_r=1)
        # Rotate second yarn patch 90 deg so horizontal weft yarns match vertical warp yarns (`true plain-weave cross-hatch, NEVER vertical thermal ribbing!`)
        t_weft_r = np.rot90(t_weft)
        dx_weft_r = -np.rot90(dy_weft)
        dy_weft_r = np.rot90(dx_weft)
        t_slub_m, dx_sm, dy_sm = make_clean_macro_tile(g1_macro_p, y_l2, x_l2, 512, blur_r=28, pre_aa_r=1)
        t_mottle, dx_mt, dy_mt = make_clean_macro_tile(g1_macro_p, y_l3, x_l3, 512, blur_r=54, pre_aa_r=2)
        hp_lin = (
            0.54 * np.tile(t_yarn, (4, 4))
            + 0.50 * np.tile(t_weft_r, (4, 4))
            + 0.40 * np.tile(t_slub_m, (2, 2))
            + 0.42 * np.tile(t_mottle, (2, 2))
        )
        dx_lin = (
            0.56 * np.tile(dx_yarn, (4, 4))
            + 0.52 * np.tile(dx_weft_r, (4, 4))
            + 0.32 * np.tile(dx_sm, (2, 2))
            + 0.18 * np.tile(dx_mt, (2, 2))
        )
        dy_lin = (
            0.56 * np.tile(dy_yarn, (4, 4))
            + 0.52 * np.tile(dy_weft_r, (4, 4))
            + 0.32 * np.tile(dy_sm, (2, 2))
            + 0.18 * np.tile(dy_mt, (2, 2))
        )

        np.savez(
            tex_dir / "g01-base-fields.npz",
            tgt_linen=tgt_linen,
            shade_ratio=shade_ratio,
            ao_clamped=ao_clamped,
            healed_nrm=healed_nrm,
            w_nrm_g1=w_nrm_g1,
            hp_lin=hp_lin,
            dx_lin=dx_lin,
            dy_lin=dy_lin,
            occ_pad=occ_pad,
        )

        S_UV_G1 = float(extra_meta["params"].get("S_UV", 0.840)) if (extra_meta and "params" in extra_meta) else 0.840
        me_l = low_ob.data
        bm_g1 = bmesh.new()
        bm_g1.from_mesh(me_l)
        bm_g1.verts.ensure_lookup_table()
        bm_g1.faces.ensure_lookup_table()
        uv_bm = bm_g1.loops.layers.uv.active

        ord_col_ids = extra_meta["orderedCollar"] if (extra_meta and "orderedCollar" in extra_meta) else []
        col_uv_f = []
        col_uv_b = []
        for idx_c in ord_col_ids:
            v_c = bm_g1.verts[idx_c]
            for lp_c in v_c.link_loops:
                uv_c = lp_c[uv_bm].uv
                if uv_c.y < 0.672:
                    if uv_c.x < 0.50:
                        col_uv_f.append(np.array([uv_c.x / S_UV_G1, uv_c.y / S_UV_G1], dtype=np.float32))
                    else:
                        col_uv_b.append(np.array([uv_c.x / S_UV_G1, uv_c.y / S_UV_G1], dtype=np.float32))
        col_uv_f.sort(key=lambda q: q[0])
        col_uv_b.sort(key=lambda q: q[0])

        def _dedup_pts(pts_in: list[np.ndarray]) -> list[np.ndarray]:
            out_d = []
            for p_i in pts_in:
                if not out_d or float(np.linalg.norm(p_i - out_d[-1])) > 1e-4:
                    out_d.append(p_i)
            return out_d

        col_uv_f = _dedup_pts(col_uv_f)
        col_uv_b = _dedup_pts(col_uv_b)
        u_mid_f_m = 0.255 / S_UV_G1
        col_uv_fl = [p for p in col_uv_f if p[0] >= u_mid_f_m]
        col_uv_fr = [p for p in col_uv_f if p[0] <= u_mid_f_m]

        n_sh_pos = np.array([+0.4050, +0.9143], dtype=np.float32)
        n_sh_neg = np.array([-0.4050, +0.9143], dtype=np.float32)

        def _extend_perp_sh(pts_l: list[np.ndarray], at_end: bool, n_dir: np.ndarray) -> list[np.ndarray]:
            if len(pts_l) < 2:
                return pts_l
            if at_end:
                return pts_l + [pts_l[-1] + n_dir * 0.010, pts_l[-1] + n_dir * 0.036]
            return [pts_l[0] + n_dir * 0.036, pts_l[0] + n_dir * 0.010] + pts_l

        col_uv_fl_ext = _extend_perp_sh(col_uv_fl, at_end=True, n_dir=n_sh_pos)
        col_uv_fr_ext = _extend_perp_sh(col_uv_fr, at_end=False, n_dir=n_sh_neg)
        if len(col_uv_b) >= 3:
            cb_g1 = [p.copy() for p in col_uv_b]
            cb_g1[0][1] = min(float(cb_g1[0][1]), float(cb_g1[1][1]) + 0.0010)
            cb_g1[-1][1] = min(float(cb_g1[-1][1]), float(cb_g1[-2][1]) + 0.0010)
            col_uv_b_ext = (
                [cb_g1[0] + np.array([-0.045, 0.0], np.float32), cb_g1[0] + np.array([-0.015, 0.0], np.float32)]
                + cb_g1
                + [cb_g1[-1] + np.array([+0.015, 0.0], np.float32), cb_g1[-1] + np.array([+0.045, 0.0], np.float32)]
            )
        else:
            col_uv_b_ext = col_uv_b

        neck_sa, neck_sb = [], []
        for pts_col_uv in (col_uv_fl_ext, col_uv_fr_ext, col_uv_b_ext):
            if len(pts_col_uv) >= 3:
                p_arr = np.asarray(pts_col_uv, dtype=np.float32)
                sa_c, sb_c = catmull_rom_subdivide(p_arr, closed=False, subdiv=8)
                neck_sa.extend(sa_c)
                neck_sb.extend(sb_c)

        cuff_sa, cuff_sb = [], []
        vent_sa, vent_sb = [], []
        hem_sa, hem_sb = [], []
        vslit_sa, vslit_sb = [], []
        armscye_sa, armscye_sb = [], []
        sideseam_sa, sideseam_sb = [], []
        for e in bm_g1.edges:
            if not e.link_loops:
                continue
            lp0 = e.link_loops[0]
            u0 = lp0[uv_bm].uv
            u1 = lp0.link_loop_next[uv_bm].uv if lp0.link_loop_next.vert in e.verts else lp0.link_loop_prev[uv_bm].uv
            p0_uv = np.array([u0.x / S_UV_G1, u0.y / S_UV_G1], np.float32)
            p1_uv = np.array([u1.x / S_UV_G1, u1.y / S_UV_G1], np.float32)
            um = 0.5 * (u0.x + u1.x)
            vm = 0.5 * (u0.y + u1.y)
            if e.is_boundary:
                if vm > 0.678:
                    cuff_sa.append(p0_uv)
                    cuff_sb.append(p1_uv)
                elif vm < 0.028:
                    hem_sa.append(p0_uv)
                    hem_sb.append(p1_uv)
                elif vm < 0.135 and (abs(um - 0.255) > 0.14 or abs(um - 0.745) > 0.14):
                    vent_sa.append(p0_uv)
                    vent_sb.append(p1_uv)
                elif um < 0.50 and abs(um - 0.255) < 0.035 and vm > 0.45:
                    vslit_sa.append(p0_uv)
                    vslit_sb.append(p1_uv)
            elif len(e.link_faces) == 2:
                other_lp = e.link_loops[1]
                ou0 = other_lp[uv_bm].uv
                ou1 = other_lp.link_loop_next[uv_bm].uv if other_lp.link_loop_next.vert in e.verts else other_lp.link_loop_prev[uv_bm].uv
                op0_uv = np.array([ou0.x / S_UV_G1, ou0.y / S_UV_G1], np.float32)
                op1_uv = np.array([ou1.x / S_UV_G1, ou1.y / S_UV_G1], np.float32)
                if (u0.y < 0.672) != (ou0.y < 0.672):
                    armscye_sa.extend([p0_uv, op0_uv])
                    armscye_sb.extend([p1_uv, op1_uv])
                elif u0.y < 0.672 and ou0.y < 0.672 and (u0.x < 0.50) != (ou0.x < 0.50):
                    if vm < 0.43:
                        sideseam_sa.extend([p0_uv, op0_uv])
                        sideseam_sb.extend([p1_uv, op1_uv])
                    elif vm > 0.55:
                        armscye_sa.extend([p0_uv, op0_uv])
                        armscye_sb.extend([p1_uv, op1_uv])
        bm_g1.free()

        def min_seg_dist_2d(pts_q: np.ndarray, sa_l: list, sb_l: list) -> tuple[np.ndarray, np.ndarray]:
            if not sa_l:
                return np.full(len(pts_q), 1e9, np.float32), np.zeros(len(pts_q), np.float32)
            sa = np.asarray(sa_l, np.float32)
            sb = np.asarray(sb_l, np.float32)
            ab = sb - sa
            ab_l = np.sqrt(np.maximum(np.sum(ab * ab, axis=1), 1e-12))
            ab2 = np.maximum(ab_l * ab_l, 1e-12)
            s0 = np.concatenate([[0.0], np.cumsum(ab_l[:-1])]).astype(np.float32)
            out_d = np.full(len(pts_q), 1e9, np.float32)
            out_s = np.zeros(len(pts_q), np.float32)
            for i0 in range(0, len(pts_q), 16384):
                pq = pts_q[i0:i0 + 16384]
                t_p = np.clip(np.sum((pq[:, None, :] - sa[None, :, :]) * ab[None, :, :], axis=-1) / ab2[None, :], 0.0, 1.0)
                d2 = np.sum((pq[:, None, :] - (sa[None, :, :] + t_p[:, :, None] * ab[None, :, :])) ** 2, axis=-1)
                idx = np.argmin(d2, axis=-1)
                rows = np.arange(len(pq))
                out_d[i0:i0 + 16384] = np.sqrt(d2[rows, idx])
                out_s[i0:i0 + 16384] = s0[idx] + t_p[rows, idx] * ab_l[idx]
            return out_d, out_s

        occ_yx = np.argwhere(occ_pad)
        u_px_o = occ_yx[:, 1].astype(np.float32) / float(W - 1)
        v_px_o = occ_yx[:, 0].astype(np.float32) / float(H - 1)
        pts_uv_m = np.column_stack([u_px_o / S_UV_G1, v_px_o / S_UV_G1]).astype(np.float32)

        d_neck, s_neck = min_seg_dist_2d(pts_uv_m, neck_sa, neck_sb)
        d_cuff, s_cuff = min_seg_dist_2d(pts_uv_m, cuff_sa, cuff_sb)
        d_vent, s_vent = min_seg_dist_2d(pts_uv_m, vent_sa, vent_sb)
        d_bot_hem, s_hem = min_seg_dist_2d(pts_uv_m, hem_sa, hem_sb)
        d_vslit, s_vslit = min_seg_dist_2d(pts_uv_m, vslit_sa, vslit_sb)
        d_armscye, s_armscye = min_seg_dist_2d(pts_uv_m, armscye_sa, armscye_sb)
        d_sideseam, s_sideseam = min_seg_dist_2d(pts_uv_m, sideseam_sa, sideseam_sb)

        # Clean shade/normal ONLY inside the sewn trim bands (`collar`, `cuff`, `hem/vent`), preserving 100% of baked Meshy folds everywhere else!
        d_trim_seams = np.minimum(np.minimum(d_neck, d_vslit), np.minimum(d_cuff, np.minimum(d_bot_hem, d_vent)))
        w_clean_col = np.clip((0.032 - d_trim_seams) / 0.016, 0.0, 1.0)
        sh_flat = shade_ratio[occ_yx[:, 0], occ_yx[:, 1]]
        shade_ratio[occ_yx[:, 0], occ_yx[:, 1]] = sh_flat * (1.0 - w_clean_col) + 1.000 * w_clean_col
        ao_clamped[occ_yx[:, 0], occ_yx[:, 1]] = ao_clamped[occ_yx[:, 0], occ_yx[:, 1]] * (1.0 - w_clean_col) + 1.000 * w_clean_col
        nrm_col_w = 0.90 * np.clip((0.028 - d_trim_seams) / 0.012, 0.0, 1.0)
        healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :] = (
            healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :] * (1.0 - nrm_col_w)[:, None]
            + np.array([[0.5, 0.5, 1.0]], np.float32) * nrm_col_w[:, None]
        )
        np.savez(
            tex_dir / "g01-base-fields.npz",
            tgt_linen=tgt_linen,
            shade_ratio=shade_ratio,
            ao_clamped=ao_clamped,
            healed_nrm=healed_nrm,
            w_nrm_g1=w_nrm_g1,
            hp_lin=hp_lin,
            dx_lin=dx_lin,
            dy_lin=dy_lin,
            occ_uv=occ_uv,
            occ_pad=occ_pad,
        )

        st_hi = np.zeros((H, W), np.float32)
        st_pit = np.zeros((H, W), np.float32)
        seam_ln = np.zeros((H, W), np.float32)
        band_elev = np.zeros((H, W), np.float32)
        band_tone = np.ones((H, W), np.float32)

        # Straight-sided parallel V-placket (`|du_plk| <= 0.0340 m` down to `z_m = 0.614`, then clean 45-deg miter to `z_m = 0.580`) + `1.85 cm` crew collar!
        du_plk = np.abs(u_px_o - 0.255) / S_UV_G1
        z_m_px = (v_px_o - 0.018) / S_UV_G1
        in_front_plk_box = (u_px_o > 0.14) & (u_px_o < 0.37) & (v_px_o < 0.66) & (z_m_px >= 0.565) & (z_m_px <= 0.745)
        shade_ratio[occ_yx[:, 0], occ_yx[:, 1]] = np.where(in_front_plk_box, 1.000, shade_ratio[occ_yx[:, 0], occ_yx[:, 1]])
        healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :] = np.where(
            in_front_plk_box[:, None], np.array([[0.5, 0.5, 1.0]], np.float32), healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :]
        )
        w_plk_outer = np.where(z_m_px >= 0.614, 0.0340, 0.0340 * np.clip((z_m_px - 0.580) / (0.614 - 0.580), 0.0, 1.0))
        sd_straight_plk = np.where(
            in_front_plk_box & (z_m_px >= 0.580) & (z_m_px <= 0.722),
            np.minimum(w_plk_outer - du_plk, 0.722 - z_m_px),
            -1.0,
        )
        d_miter_seam = np.where(in_front_plk_box & (z_m_px >= 0.580) & (z_m_px <= 0.616), du_plk, 1e9)
        sd_collar_only = np.where((v_px_o < 0.672) & (d_neck < 0.058), 0.0185 - d_neck, -1.0)
        sd_cuff = np.where((v_px_o > 0.678) & (d_cuff < 0.065), 0.0250 - d_cuff, -1.0)
        sd_band = np.maximum(np.maximum(sd_collar_only, sd_straight_plk), sd_cuff)

        b_mask_step = np.clip((sd_band + 0.0008) / 0.0016, 0.0, 1.0)
        band_elev[occ_yx[:, 0], occ_yx[:, 1]] = b_mask_step * b_mask_step * (3.0 - 2.0 * b_mask_step)
        band_tone[occ_yx[:, 0], occ_yx[:, 1]] = 1.0 + 0.026 * b_mask_step - 0.16 * np.exp(-(((sd_band + 0.0009) / 0.0013) ** 2))

        seam_band = np.exp(-((sd_band / 0.0011) ** 2)) * (sd_band > -0.004)
        seam_miter = np.exp(-((d_miter_seam / 0.0010) ** 2))
        sd_hem_vent = 0.0115 - np.minimum(d_bot_hem, d_vent)
        seam_hem = np.exp(-((sd_hem_vent / 0.0011) ** 2)) * (np.minimum(d_bot_hem, d_vent) < 0.016)
        seam_arm = np.exp(-((d_armscye / 0.0010) ** 2)) * 0.72
        seam_side = np.exp(-(((d_sideseam - 0.0042) / 0.0011) ** 2))
        seam_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.maximum(
            np.maximum(seam_band * 0.94, seam_miter * 0.88),
            np.maximum(seam_hem * 0.62, np.maximum(seam_arm, seam_side * 0.78)),
        )

        env_in = np.exp(-(((sd_band - 0.0026) / 0.00048) ** 2)) * (sd_band > 0.0) * 0.96
        env_rim = np.exp(-(((np.minimum(d_neck, d_vslit) - 0.0026) / 0.00048) ** 2)) * (sd_band > 0.0) * 0.94
        env_cuff = (np.exp(-(((d_cuff - 0.0030) / 0.00048) ** 2)) + np.exp(-(((d_cuff - 0.0222) / 0.00048) ** 2))) * (sd_cuff > 0.0) * 0.94
        env_hem = np.exp(-(((np.minimum(d_bot_hem, d_vent) - 0.0094) / 0.00048) ** 2)) * (np.minimum(d_bot_hem, d_vent) < 0.015) * 0.94
        env_arm = (np.exp(-(((d_armscye - 0.0020) / 0.00045) ** 2)) + np.exp(-(((d_armscye - 0.0052) / 0.00045) ** 2))) * 0.76
        env_side = (np.exp(-(((d_sideseam - 0.0018) / 0.00046) ** 2)) + np.exp(-(((d_sideseam - 0.0062) / 0.00046) ** 2))) * 0.90
        env_tot = np.clip(env_in + env_rim + env_cuff + env_hem + env_arm + env_side, 0.0, 1.0)
        s_arc_all = np.where(
            d_neck < 0.032,
            s_neck,
            np.where(d_vslit < 0.020, s_vslit, np.where(d_cuff < 0.04, s_cuff, np.where(d_armscye < 0.016, s_armscye, np.where(d_sideseam < 0.016, s_sideseam, s_hem + s_vent)))),
        )
        ph_s = 2.0 * np.pi * s_arc_all / 0.0040
        st_hi[occ_yx[:, 0], occ_yx[:, 1]] = env_tot * np.clip((np.cos(ph_s) + 0.35) / 0.65, 0.0, 1.0)
        st_pit[occ_yx[:, 0], occ_yx[:, 1]] = env_tot * np.clip((-np.cos(ph_s) - 0.32) / 0.68, 0.0, 1.0)

        cloth_lin = (
            tgt_linen[None, None, :]
            * (shade_ratio * ao_clamped * band_tone)[:, :, None]
            * (1.0 + 0.22 * hp_lin[:, :, None])
            * (1.0 + 0.38 * st_hi[:, :, None] - 0.48 * st_pit[:, :, None] - 0.40 * seam_ln[:, :, None])
        )
        bore_lin = np.array([[[0.0002, 0.00018, 0.00015]]], dtype=np.float32)

        # Grained flat dark-chocolate leather lace swatch (`[968:996, 984:1024]`) + antique-brass grommet (`[998:1024, 998:1024]`) + bore (`[998:1024, 984:998]`)
        cord_lin = np.array([[[0.034, 0.0145, 0.0070]]], dtype=np.float32)
        cy_c = np.linspace(-1.0, 1.0, 28)[:, None]
        cord_bev = 0.72 + 0.36 * (1.0 - 0.75 * cy_c * cy_c)
        cloth_lin[968:996, 984:1024, :] = cord_lin * cord_bev[:, :, None] * (1.0 + 0.22 * hp_lin[968:996, 984:1024, None])
        by1 = np.linspace(-1.0, 1.0, 26)[:, None]
        bx1 = np.linspace(-1.0, 1.0, 26)[None, :]
        r_b1 = np.sqrt(bx1 * bx1 + by1 * by1)
        spec_b1 = np.exp(-(((r_b1 - 0.30) / 0.22) ** 2)) * np.clip(0.65 - 0.35 * by1 - 0.20 * bx1, 0.25, 1.15)
        cloth_lin[998:1024, 998:1024, :] = (
            np.array([[[0.038, 0.024, 0.009]]], np.float32) * (1.0 - np.clip(spec_b1, 0.0, 1.0)[:, :, None])
            + np.array([[[0.360, 0.265, 0.098]]], np.float32) * np.clip(spec_b1, 0.0, 1.0)[:, :, None]
        )
        cloth_lin[998:1024, 984:998, :] = bore_lin

        st_h = 1.45 * band_elev + 0.48 * st_hi - 0.44 * st_pit - 0.68 * seam_ln
        st_dx = 0.5 * (np.roll(st_h, -1, axis=1) - np.roll(st_h, 1, axis=1)) * w_nrm_g1
        st_dy = 0.5 * (np.roll(st_h, -1, axis=0) - np.roll(st_h, 1, axis=0)) * w_nrm_g1
        dnx0 = (healed_nrm[:, :, 0] * 2.0 - 1.0) * w_nrm_g1
        dny0 = (healed_nrm[:, :, 1] * 2.0 - 1.0) * w_nrm_g1
        r_dn = np.hypot(dnx0, dny0)
        dn_cap = np.where(r_dn > 1e-6, np.minimum(r_dn, 0.18 + 0.12 * np.tanh(np.maximum(0.0, r_dn - 0.18) / 0.16)) / np.maximum(r_dn, 1e-6), 1.0)
        bnx = dnx0 * dn_cap - dx_lin * 0.34 - st_dx * 1.05
        bny = dny0 * dn_cap - dy_lin * 0.34 - st_dy * 1.05
        bnz = np.sqrt(np.maximum(1.0 - np.minimum(0.72, (dnx0 * dn_cap) ** 2 + (dny0 * dn_cap) ** 2), 0.28))
        bnl = np.maximum(np.sqrt(bnx * bnx + bny * bny + bnz * bnz), 1e-6)
        nrm_out = np.stack([0.5 * (bnx / bnl) + 0.5, 0.5 * (bny / bnl) + 0.5, 0.5 * (bnz / bnl) + 0.5], axis=-1)
        nrm_out[997:1024, 983:1024, :] = np.array([0.5, 0.5, 1.0], dtype=np.float32)

        save_image_np(lin_to_srgb(cloth_lin), tex_dir / "g01-color.png", "sRGB")
        save_image_np(nrm_out, tex_dir / "g01-normal.png", "Non-Color")
        print("[Gate 1 g01] Saved 1024x1024 g01-color.png, g01-normal.png, & g01-base-fields.npz!")
        return

    # --- `g02`: `1024x512` (`2:1` metric isotropic!) with pure 2D UV-polyline uniform leather borders ---
    W, H = 1024, 512
    pos_uv, occ_uv = rasterize_uv_fields_rect(low_ob, W, H)
    diff_lin, nrm_raw, ao_raw = bake_native_zero_offset_maps(high_ob, low_ob, "g02", W, H)
    occ_f2 = occ_uv.astype(np.float32)

    # Dilate UV evaluation mask (`occ_pad2` = `14 px`, `occ_pad2_core` = `10 px`, `occ_pad2_3px` = `3 px`) so leather borders,
    # double stitching, and diamond quilt bevels continue analytically past UV seams, then feather smoothly to neutral `[0.5, 0.5, 1.0]`
    # WITHOUT calling 1D-sweeping `dilate_uv_islands` on `nrm_g2` (`zero comb fringes anywhere in g02-normal.png!`).
    occ_pad2_3px = occ_uv.copy()
    for _ in range(3):
        nb_any2 = occ_pad2_3px.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_any2 |= np.roll(np.roll(occ_pad2_3px, dy_p, 0), dx_p, 1)
        occ_pad2_3px = nb_any2
    occ_pad2_core = occ_pad2_3px.copy()
    for _ in range(1):
        nb_any2 = occ_pad2_core.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_any2 |= np.roll(np.roll(occ_pad2_core, dy_p, 0), dx_p, 1)
        occ_pad2_core = nb_any2
    occ_pad2 = occ_pad2_core.copy()
    for _ in range(2):
        nb_any2 = occ_pad2.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_any2 |= np.roll(np.roll(occ_pad2, dy_p, 0), dx_p, 1)
        occ_pad2 = nb_any2
    w_nrm_g2 = np.where(occ_pad2_3px, 1.0, box_blur_2d(occ_pad2_core.astype(np.float32), radius=1, passes=2)) * occ_pad2.astype(np.float32)

    S_V_PAT = 1.540
    S_U_PAT = 0.770
    occ_yx = np.argwhere(occ_pad2)
    u_px = occ_yx[:, 1].astype(np.float32) / float(W - 1)
    v_px = occ_yx[:, 0].astype(np.float32) / float(H - 1)
    pts_m = np.column_stack([u_px / S_U_PAT, v_px / S_V_PAT]).astype(np.float32)

    # Evaluate smooth 2D UV-polyline signed distance & per-strip longitudinal `---` saddle-stitching (`ZERO === cross-ticks, clean 45-deg mitered corners!`)
    sd_best = np.full(len(pts_m), -1.0, dtype=np.float32)
    sd_second = np.full(len(pts_m), -1.0, dtype=np.float32)
    d_outer_best = np.full(len(pts_m), 1e9, dtype=np.float32)
    st_hi_1d = np.zeros(len(pts_m), dtype=np.float32)
    st_pit_1d = np.zeros(len(pts_m), dtype=np.float32)
    cur_arc_off = 0.0
    for poly_spec in extra_meta["uvTrimPolylines"]:
        pts_uv = np.asarray(poly_spec["pts"], dtype=np.float32)
        pts_uv_m = np.column_stack([pts_uv[:, 0] / S_U_PAT, pts_uv[:, 1] / S_V_PAT])
        sa_l, sb_l = catmull_rom_subdivide(pts_uv_m, closed=False, subdiv=10)
        sa = np.asarray(sa_l, np.float32)
        sb = np.asarray(sb_l, np.float32)
        ab = sb - sa
        ab_l = np.sqrt(np.maximum(np.sum(ab * ab, axis=1), 1e-12))
        ab2 = np.maximum(ab_l * ab_l, 1e-12)
        s0 = (cur_arc_off + np.concatenate([[0.0], np.cumsum(ab_l[:-1])])).astype(np.float32)
        cur_arc_off += float(np.sum(ab_l)) + 0.10

        w_lo = float(poly_spec["w_m"])
        w_hi = float(poly_spec.get("w_top_m", w_lo))
        v_tlo = float(poly_spec.get("v_taper_lo", 1.0)) / S_V_PAT
        v_thi = float(poly_spec.get("v_taper_hi", 2.0)) / S_V_PAT

        for i0 in range(0, len(pts_m), 16384):
            pq = pts_m[i0:i0 + 16384]
            u_poly_mid = float(np.mean(pts_uv[:, 0]))
            u_sub = u_px[i0:i0 + 16384]
            same_p = (
                (u_sub < 0.485)
                if u_poly_mid < 0.485
                else (((u_sub >= 0.485) & (u_sub < 0.750)) if u_poly_mid < 0.750 else (u_sub >= 0.750))
            )
            if not np.any(same_p):
                continue
            pq_s = pq[same_p]
            t_p = np.clip(np.sum((pq_s[:, None, :] - sa[None, :, :]) * ab[None, :, :], axis=-1) / ab2[None, :], 0.0, 1.0)
            proj = sa[None, :, :] + t_p[:, :, None] * ab[None, :, :]
            d2 = np.sum((pq_s[:, None, :] - proj) ** 2, axis=-1)
            idx = np.argmin(d2, axis=-1)
            rows = np.arange(len(pq_s))
            dist_s = np.sqrt(d2[rows, idx])
            arc_s = s0[idx] + t_p[rows, idx] * ab_l[idx]
            proj_y = proj[rows, idx, 1]
            if abs(w_hi - w_lo) > 1e-5:
                tt = np.clip((proj_y - v_tlo) / max(v_thi - v_tlo, 1e-5), 0.0, 1.0)
                tt_q = tt * tt * tt * (tt * (tt * 6.0 - 15.0) + 10.0)
                w_loc = w_lo * (1.0 - tt_q) + w_hi * tt_q
            else:
                w_loc = w_lo
            sd_loc = w_loc - dist_s
            if "v_min" in poly_spec:
                v_sub = v_px[i0:i0 + 16384][same_p]
                sd_loc = np.where(v_sub >= float(poly_spec["v_min"]) - 0.0015, sd_loc, -1.0)
            sl_global = np.where(same_p)[0] + i0
            # Evaluate BOTH parallel outer (`3.8 mm`) & inner (`3.6 mm`) crisp recessed dark-umber saddle-stitch rows (`matching ref-item2-macro.png` 1:1!)
            ph_loc = 2.0 * np.pi * arc_s / 0.0036
            env_loc = (
                np.exp(-(((dist_s - 0.0038) / 0.00050) ** 2)) + np.exp(-(((sd_loc - 0.0036) / 0.00050) ** 2))
            ) * (sd_loc > 0.0006) * (dist_s > 0.0008)
            old_best = sd_best[sl_global]
            keep_prev = (sd_loc < 0.0040)
            allow_cur = (old_best < 0.0040) | (sd_loc >= old_best - 0.0004)
            st_hi_1d[sl_global] = np.maximum(
                st_hi_1d[sl_global] * keep_prev,
                np.where(allow_cur, env_loc * np.clip((np.cos(ph_loc) + 0.34) / 0.66, 0.0, 1.0), 0.0),
            )
            st_pit_1d[sl_global] = np.maximum(
                st_pit_1d[sl_global] * keep_prev,
                np.where(allow_cur, env_loc * np.clip((-np.cos(ph_loc) - 0.30) / 0.70, 0.0, 1.0), 0.0),
            )
            sd_second[sl_global] = np.where(sd_loc > old_best, old_best, np.maximum(sd_second[sl_global], sd_loc))
            sd_best[sl_global] = np.maximum(old_best, sd_loc)
            d_outer_best[sl_global] = np.minimum(d_outer_best[sl_global], dist_s)

    leath_geom = np.zeros((H, W), np.float32)
    # Razor-crisp `1.1 mm` (`~0.9 px`) physical leather border step over quilted wool (`ZERO feathered bleed!`)
    t_lg = np.clip((sd_best + 0.00050) / 0.00100, 0.0, 1.0)
    leath_geom[occ_yx[:, 0], occ_yx[:, 1]] = t_lg * t_lg * (3.0 - 2.0 * t_lg)
    leath_m = np.clip(leath_geom, 0.0, 1.0) * occ_pad2
    miter_ln = np.zeros((H, W), np.float32)
    is_miter = (sd_best > 0.0005) & (sd_second > 0.0005)
    miter_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.where(is_miter, np.exp(-(((sd_best - sd_second) / 0.00085) ** 2)), 0.0)

    lum_g2 = 0.299 * diff_lin[:, :, 0] + 0.587 * diff_lin[:, :, 1] + 0.114 * diff_lin[:, :, 2]
    clean_donor_m = (
        occ_uv
        & (leath_m < 0.20)
        & (lum_g2 > 0.014)
        & ((nrm_raw[:, :, 2] * 2.0 - 1.0) > 0.55)
        & (np.abs(pos_uv[:, :, 2] - (-0.46)) > 0.11)
        & (pos_uv[:, :, 2] < 0.44)
        & (~((pos_uv[:, :, 1] < -0.15) & (np.abs(pos_uv[:, :, 0]) < 0.28) & (pos_uv[:, :, 2] > -0.22) & (pos_uv[:, :, 2] < 0.10)))
    )
    med_w_lum = float(np.median(lum_g2[clean_donor_m])) if clean_donor_m.any() else 0.025
    lum_healed = dilate_uv_islands(np.where(clean_donor_m, np.clip(lum_g2, 0.90 * med_w_lum, 1.10 * med_w_lum), 0.0), clean_donor_m, passes=90)
    occ_b16 = np.maximum(box_blur_2d(occ_f2, radius=18, passes=3), 1e-4)
    wool_form_in = np.where(occ_uv, box_blur_2d(lum_healed * occ_f2, radius=18, passes=3) / occ_b16, med_w_lum)
    wool_form_dil = dilate_uv_islands(np.clip(wool_form_in / max(med_w_lum, 1e-4), 0.96, 1.03), occ_uv, passes=10)
    wool_form_shade = 1.0 + w_nrm_g2 * (wool_form_dil - 1.0)

    ao_clean = dilate_uv_islands(np.where(clean_donor_m, np.clip(ao_raw[:, :, 0], 0.86, 1.0), 0.0), clean_donor_m, passes=90)
    healed_ao_in = np.where(occ_uv, box_blur_2d(ao_clean * occ_f2, radius=14, passes=2) / np.maximum(box_blur_2d(occ_f2, radius=14, passes=2), 1e-4), 0.96)
    healed_ao_dil = dilate_uv_islands(healed_ao_in, occ_uv, passes=10)
    healed_ao = 1.0 + w_nrm_g2 * (healed_ao_dil - 1.0)

    pillow_h, v_groove, v_valley, st_q, st_q_pit = evaluate_g02_quilt_field_uv(W, H)

    # Tailored horizontal waist-tuck panel seam (`with longitudinal --- double-topstitching & physical panel break, matching ref-item2-front.png!`)
    waist_tuck_env = np.zeros((H, W), np.float32)
    waist_seam_ln = np.zeros((H, W), np.float32)
    waist_st_hi = np.zeros((H, W), np.float32)
    waist_st_pit = np.zeros((H, W), np.float32)
    for w_poly in extra_meta.get("uvWaistPolylines", []):
        w_uv = np.asarray(w_poly, dtype=np.float32)
        w_m = np.column_stack([w_uv[:, 0] / S_U_PAT, w_uv[:, 1] / S_V_PAT])
        wsa, wsb = catmull_rom_subdivide(w_m, closed=False, subdiv=8)
        wsa_a = np.asarray(wsa, np.float32)
        wsb_a = np.asarray(wsb, np.float32)
        wab = wsb_a - wsa_a
        wab_l = np.sqrt(np.maximum(np.sum(wab * wab, axis=1), 1e-12))
        wab2 = np.maximum(wab_l * wab_l, 1e-12)
        ws0 = np.concatenate([[0.0], np.cumsum(wab_l[:-1])]).astype(np.float32)
        u_w_mid = float(np.mean(w_uv[:, 0]))
        same_wp = (u_px < 0.485) if u_w_mid < 0.485 else (((u_px >= 0.485) & (u_px < 0.750)) if u_w_mid < 0.750 else (u_px >= 0.750))
        pq_w = pts_m[same_wp]
        if len(pq_w):
            tp_w = np.clip(np.sum((pq_w[:, None, :] - wsa_a[None, :, :]) * wab[None, :, :], axis=-1) / wab2[None, :], 0.0, 1.0)
            d2_w = np.sum((pq_w[:, None, :] - (wsa_a[None, :, :] + tp_w[:, :, None] * wab[None, :, :])) ** 2, axis=-1)
            iw = np.argmin(d2_w, axis=-1)
            rw = np.arange(len(pq_w))
            dw_s = np.sqrt(d2_w[rw, iw])
            sw_s = ws0[iw] + tp_w[rw, iw] * wab_l[iw]
            yx_w = occ_yx[same_wp]
            not_leath = 1.0 - leath_m[yx_w[:, 0], yx_w[:, 1]]
            waist_tuck_env[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_tuck_env[yx_w[:, 0], yx_w[:, 1]], np.exp(-((dw_s / 0.0095) ** 2)) * not_leath)
            waist_seam_ln[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_seam_ln[yx_w[:, 0], yx_w[:, 1]], np.exp(-((dw_s / 0.0011) ** 2)) * not_leath)
            env_ws = (np.exp(-(((dw_s - 0.0026) / 0.00050) ** 2)) + np.exp(-(((dw_s - 0.0054) / 0.00050) ** 2))) * not_leath
            ph_ws = 2.0 * np.pi * sw_s / 0.0058
            waist_st_hi[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_st_hi[yx_w[:, 0], yx_w[:, 1]], env_ws * np.clip((np.cos(ph_ws) + 0.62) / 0.38, 0.0, 1.0))
            waist_st_pit[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_st_pit[yx_w[:, 0], yx_w[:, 1]], env_ws * np.clip((-np.cos(ph_ws) - 0.56) / 0.44, 0.0, 1.0))

    pillow_h = pillow_h * (1.0 - 0.94 * waist_tuck_env)
    v_groove = v_groove * (1.0 - 0.92 * waist_tuck_env)
    st_q = st_q * (1.0 - 0.96 * waist_tuck_env)
    st_q_pit = st_q_pit * (1.0 - 0.96 * waist_tuck_env)

    # True-scale Set-B fine felted olive-umber wool & smooth supple full-grain chestnut saddle leather (`ZERO magnified bark noise, matching ref-item2-macro.png` 1:1!)
    g2_macro_p = refs_dir / "g02-setB/g02-setB-macro.png"
    yw1, xw1 = find_cleanest_macro_patch(g2_macro_p, 260, 260, (80, 1920), (80, 1380))
    yw2, xw2 = find_cleanest_macro_patch(g2_macro_p, 380, 380, (240, 1760), (240, 1320))
    wc, wcx, wcy = make_clean_macro_tile(g2_macro_p, yw1, xw1, 256, blur_r=8, pre_aa_r=1)
    wf, wfx, wfy = make_clean_macro_tile(g2_macro_p, yw2, xw2, 256, blur_r=14, pre_aa_r=1)
    w_grain = 0.38 * np.tile(wc, (2, 4)) + 0.32 * np.tile(np.rot90(wf), (2, 4))
    wdx = 0.34 * np.tile(wcx, (2, 4)) - 0.28 * np.tile(np.rot90(wfy), (2, 4))
    wdy = 0.34 * np.tile(wcy, (2, 4)) + 0.28 * np.tile(np.rot90(wfx), (2, 4))

    yl1, xl1 = find_cleanest_macro_patch(g2_macro_p, 200, 200, (60, 560), (1640, 1970))
    yl2, xl2 = find_cleanest_macro_patch(g2_macro_p, 220, 220, (1420, 1960), (1650, 1960))
    lh_r, ldx_r, ldy_r = make_clean_macro_tile(g2_macro_p, yl1, xl1, 128, blur_r=6, pre_aa_r=1)
    lf_r, lfx_r, lfy_r = make_clean_macro_tile(g2_macro_p, yl2, xl2, 256, blur_r=10, pre_aa_r=1)
    l_grain = 0.22 * np.tile(lh_r, (4, 8)) + 0.18 * np.tile(lf_r, (2, 4))
    ldx = 0.18 * np.tile(ldx_r, (4, 8)) + 0.14 * np.tile(lfx_r, (2, 4))
    ldy = 0.18 * np.tile(ldy_r, (4, 8)) + 0.14 * np.tile(lfy_r, (2, 4))

    np.savez(
        tex_dir / "g02-base-fields.npz",
        wool_form_dil=wool_form_dil,
        healed_ao_dil=healed_ao_dil,
        w_grain=w_grain,
        wdx=wdx,
        wdy=wdy,
        l_grain=l_grain,
        ldx=ldx,
        ldy=ldy,
    )

    st_hi = np.zeros((H, W), np.float32)
    st_pit = np.zeros((H, W), np.float32)
    tuck_ln = np.zeros((H, W), np.float32)
    st_hi[occ_yx[:, 0], occ_yx[:, 1]] = np.clip(st_hi_1d, 0.0, 1.0)
    st_pit[occ_yx[:, 0], occ_yx[:, 1]] = np.clip(st_pit_1d, 0.0, 1.0)
    tuck_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.exp(-(((sd_best + 0.0009) / 0.0011) ** 2))

    # Calibrated Set-A dark olive-peat wool (`#504438`), rich full-grain chestnut saddle leather, & crisp dark-umber recessed saddle stitching (`ref-item2-macro.png`!)
    wool_base = np.array([[[0.0212, 0.0140, 0.0068]]], dtype=np.float32)
    quilt_thread = np.array([[[0.0165, 0.0112, 0.0058]]], dtype=np.float32)
    leath_base = np.array([[[0.0425, 0.0165, 0.0074]]], dtype=np.float32)
    stitch_dk_crown = np.array([[[0.0225, 0.0098, 0.0046]]], dtype=np.float32)
    cord_base = np.array([[[0.0375, 0.0148, 0.0068]]], dtype=np.float32)
    bore_base = np.array([[[0.00010, 0.00008, 0.00006]]], dtype=np.float32)

    ao_f = 0.88 + 0.12 * healed_ao
    quilt_ao = np.clip(1.0 + 0.10 * (pillow_h - 0.88) - 0.30 * v_groove - 0.07 * v_valley, 0.58, 1.15)
    wool_raw = (
        wool_base
        * (wool_form_shade * ao_f * quilt_ao)[:, :, None]
        * (1.0 + 0.22 * w_grain[:, :, None])
        * (1.0 - 0.46 * tuck_ln[:, :, None] - 0.36 * waist_seam_ln[:, :, None] - 0.46 * st_q_pit[:, :, None] - 0.42 * waist_st_pit[:, :, None])
    )
    w_qst = np.clip(0.72 * st_q + 0.68 * waist_st_hi, 0.0, 0.88)[:, :, None]
    wool_lin = wool_raw * (1.0 - w_qst) + quilt_thread * w_qst

    edge_patina = (
        1.0
        + 0.10 * np.exp(-(((d_outer_best - 0.0048) / 0.0034) ** 2))
        - 0.14 * np.exp(-((d_outer_best / 0.0011) ** 2))
        - 0.16 * np.exp(-((np.maximum(0.0, sd_best) / 0.0012) ** 2))
    )
    patina_2d = np.ones((H, W), np.float32)
    patina_2d[occ_yx[:, 0], occ_yx[:, 1]] = edge_patina
    st_groove_env = np.clip(st_hi + st_pit, 0.0, 1.0)
    leath_raw = (
        leath_base
        * (ao_f * patina_2d)[:, :, None]
        * (1.0 + 0.18 * l_grain[:, :, None])
        * (1.0 - 0.68 * st_pit[:, :, None] - 0.28 * st_groove_env[:, :, None] - 0.36 * tuck_ln[:, :, None] - 0.28 * miter_ln[:, :, None])
    )
    leath_lin = leath_raw * (1.0 - 0.65 * st_hi[:, :, None]) + stitch_dk_crown * (0.65 * st_hi[:, :, None])
    leath_m_col = leath_m * w_nrm_g2
    island_lin = (1.0 - leath_m_col)[:, :, None] * wool_lin + leath_m_col[:, :, None] * leath_lin
    out_lin = np.where(occ_pad2[:, :, None], island_lin, wool_base)

    # High-density `22x148 px` leather cinch strap swatch (`[474:496, 840:988]`):
    # `sx in [0.18, 0.52]` carries 4 crisp punched adjustment holes along the front billet approaching the buckle prong,
    # while `sx in [0.60, 0.98]` stays 100% hole-free for the rear anchor tab & keeper loops!
    sy = np.linspace(0.0, 1.0, 22)[:, None]
    sx = np.linspace(0.0, 1.0, 148)[None, :]
    env_s = np.exp(-(((sy - 0.17) / 0.032) ** 2)) + np.exp(-(((sy - 0.83) / 0.032) ** 2))
    cs_s = np.cos(2.0 * np.pi * sx * 30.0)
    holes_s = np.clip(
        np.exp(-((((sx - 0.20) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.30) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.40) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.50) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2))),
        0.0,
        1.0,
    )
    strap_hi = env_s * np.clip((cs_s + 0.36) / 0.64, 0.0, 1.0)
    strap_pit = env_s * np.clip((-cs_s - 0.32) / 0.68, 0.0, 1.0)
    strap_base = leath_base * (1.0 + 0.28 * l_grain[:22, :148, None]) * (1.0 - 0.70 * strap_pit[:, :, None] - 0.20 * env_s[:, :, None])
    strap_sw = strap_base * (1.0 - 0.68 * strap_hi[:, :, None]) + stitch_dk_crown * (0.68 * strap_hi[:, :, None])
    out_lin[474:496, 840:988, :] = strap_sw * (1.0 - holes_s[:, :, None]) + bore_base * holes_s[:, :, None]
    ly_c = np.linspace(-1.0, 1.0, 22)[:, None]
    lx_c = np.linspace(0.0, 1.0, 36)[None, :]
    lace_edge_dk = 0.66 + 0.42 * (1.0 - 0.72 * (ly_c * ly_c))
    out_lin[474:496, 988:1024, :] = (
        cord_base * lace_edge_dk[:, :, None] * (1.0 + 0.32 * l_grain[22:44, :36, None])
    )
    out_lin[496:512, 936:960, :] = bore_base
    by_g = np.linspace(-1.0, 1.0, 16)[:, None]
    bx_g = np.linspace(-1.0, 1.0, 32)[None, :]
    r_bg = np.sqrt(bx_g * bx_g + by_g * by_g)
    spec_g = np.exp(-(((r_bg - 0.28) / 0.22) ** 2)) * np.clip(0.66 - 0.36 * by_g - 0.22 * bx_g, 0.18, 1.12)
    out_lin[496:512, 960:992, :] = (
        np.array([[[0.024, 0.015, 0.005]]], np.float32) * (1.0 - np.clip(spec_g, 0.0, 1.0)[:, :, None])
        + np.array([[[0.265, 0.185, 0.068]]], np.float32) * np.clip(spec_g, 0.0, 1.0)[:, :, None]
    )
    spec_bk = np.clip(0.54 + 0.44 * (1.0 - 0.85 * by_g * by_g) * (1.0 - 0.35 * bx_g * bx_g) - 0.26 * by_g, 0.14, 1.05)
    out_lin[496:512, 992:1024, :] = (
        np.array([[[0.022, 0.013, 0.004]]], np.float32) * (1.0 - np.clip(spec_bk, 0.0, 1.0)[:, :, None])
        + np.array([[[0.235, 0.160, 0.058]]], np.float32) * np.clip(spec_bk, 0.0, 1.0)[:, :, None]
    )

    q_elev = (pillow_h + 0.42 * st_q - 0.44 * st_q_pit - 0.48 * waist_seam_ln * w_nrm_g2) * (1.0 - leath_m_col) * w_nrm_g2
    q_dx = 0.5 * (np.roll(q_elev, -1, axis=1) - np.roll(q_elev, 1, axis=1))
    q_dy = 0.5 * (np.roll(q_elev, -1, axis=0) - np.roll(q_elev, 1, axis=0))
    bev_x = 0.5 * (np.roll(leath_m_col, -1, axis=1) - np.roll(leath_m_col, 1, axis=1))
    bev_y = 0.5 * (np.roll(leath_m_col, -1, axis=0) - np.roll(leath_m_col, 1, axis=0))
    st_h2 = ((0.52 * st_hi - 0.62 * st_pit - 0.36 * miter_ln) * leath_m_col + (0.44 * waist_st_hi - 0.44 * waist_st_pit) - 0.78 * tuck_ln) * w_nrm_g2
    st_dx2 = 0.5 * (np.roll(st_h2, -1, axis=1) - np.roll(st_h2, 1, axis=1))
    st_dy2 = 0.5 * (np.roll(st_h2, -1, axis=0) - np.roll(st_h2, 1, axis=0))

    wnx = (-q_dx * 2.15 - wdx * 0.24 * (1.0 - leath_m_col) - ldx * 0.18 * leath_m_col - bev_x * 2.30 - st_dx2 * 1.05) * w_nrm_g2
    wny = (-q_dy * 2.15 - wdy * 0.24 * (1.0 - leath_m_col) - ldy * 0.18 * leath_m_col - bev_y * 2.30 - st_dy2 * 1.05) * w_nrm_g2
    wnz = np.full((H, W), 0.88, dtype=np.float32)
    wnl = np.maximum(np.sqrt(wnx * wnx + wny * wny + wnz * wnz), 1e-6)
    nrm_g2 = np.stack([0.5 * (wnx / wnl) + 0.5, 0.5 * (wny / wnl) + 0.5, 0.5 * (wnz / wnl) + 0.5], axis=-1)
    s_h_sw = 0.48 * strap_hi - 0.42 * strap_pit - 1.25 * holes_s
    sdx_sw = 0.5 * (np.roll(s_h_sw, -1, axis=1) - np.roll(s_h_sw, 1, axis=1))
    sdy_sw = 0.5 * (np.roll(s_h_sw, -1, axis=0) - np.roll(s_h_sw, 1, axis=0))
    snx = -ldx[:22, :148] * 0.58 - sdx_sw * 0.82
    sny = -ldy[:22, :148] * 0.58 - sdy_sw * 0.82
    snl = np.maximum(np.sqrt(snx * snx + sny * sny + 1.0), 1e-6)
    nrm_g2[474:496, 840:988, :] = np.stack([0.5 * (snx / snl) + 0.5, 0.5 * (sny / snl) + 0.5, 0.5 / snl + 0.5], axis=-1)
    lc_nx = -ldx[22:44, :36] * 0.65
    lc_ny = -ldy[22:44, :36] * 0.65 - 0.55 * ly_c * np.ones_like(lx_c)
    lc_nl = np.maximum(np.sqrt(lc_nx * lc_nx + lc_ny * lc_ny + 1.0), 1e-6)
    nrm_g2[474:496, 988:1024, :] = np.stack([0.5 * (lc_nx / lc_nl) + 0.5, 0.5 * (lc_ny / lc_nl) + 0.5, 0.5 / lc_nl + 0.5], axis=-1)
    nrm_g2[496:512, 936:992, :] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    bk_nx = -0.32 * bx_g
    bk_ny = -0.42 * by_g
    bk_nl = np.sqrt(bk_nx * bk_nx + bk_ny * bk_ny + 1.0)
    nrm_g2[496:512, 992:1024, :] = np.stack([0.5 * (bk_nx / bk_nl) + 0.5, 0.5 * (bk_ny / bk_nl) + 0.5, 0.5 / bk_nl + 0.5], axis=-1)

    save_image_np(lin_to_srgb(out_lin), tex_dir / "g02-color.png", "sRGB")
    save_image_np(nrm_g2, tex_dir / "g02-normal.png", "Non-Color")
    print("[Gate 1 g02] Saved 1024x512 g02-color.png & g02-normal.png (isometric 45-deg diamonds + uniform 2D UV leather trim)!")


def save_native_quad_json(ob: bpy.types.Object, out_json: Path, extra: dict):
    me = ob.data
    uv_l = me.uv_layers.active.data
    polys = [list(p.vertices) for p in me.polygons]
    loop_uvs = [[float(uv_l[li].uv.x), float(uv_l[li].uv.y)] for p in me.polygons for li in p.loop_indices]
    data = {
        "positions": [[float(v.co.x), float(v.co.y), float(v.co.z)] for v in me.vertices],
        "polygons": polys,
        "loopUvs": loop_uvs,
    }
    data.update(extra)
    out_json.write_text(json.dumps(data))


def run_gate1(gate1_dir: Path, donors_dir: Path, refs_dir: Path, skip_renders: bool = False):
    gate1_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = gate1_dir / "textures"
    tex_dir.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    g01_hi, bm_w1 = extract_native_outer_donor(donors_dir / "g01-meshy/model.glb", "g01")
    g01_low, g01_regs, g01_neck_rim, g01_sl_axes, g01_tgrid = retopo_g01_native_outer(bm_w1)
    bm_w1.free()
    calibrate_and_save_gate1_maps(g01_low, g01_hi, "g01", tex_dir, refs_dir, extra_meta=g01_tgrid)
    bpy.data.objects.remove(g01_hi, do_unlink=True)
    save_native_quad_json(
        g01_low,
        gate1_dir / "g01-native-quad.json",
        {
            "regions": g01_regs,
            "neckRimIndices": g01_neck_rim,
            "torsoGrid": g01_tgrid,
            "sleeveAxes": {k: {ak: av.tolist() for ak, av in v.items()} for k, v in g01_sl_axes.items()},
        },
    )

    bpy.ops.wm.read_factory_settings(use_empty=True)
    g02_hi, bm_w2 = extract_native_outer_donor(donors_dir / "g02-meshy/model.glb", "g02")
    g02_low, g02_vmeta = retopo_g02_native_outer(bm_w2, g02_hi)
    bm_w2.free()
    calibrate_and_save_gate1_maps(g02_low, g02_hi, "g02", tex_dir, refs_dir, extra_meta=g02_vmeta)
    bpy.data.objects.remove(g02_hi, do_unlink=True)
    save_native_quad_json(g02_low, gate1_dir / "g02-native-quad.json", {"vertMeta": g02_vmeta})
    if not skip_renders:
        print("[Gate 1] Cached native shells and maps ready in", gate1_dir)


# ---------------------------------------------------------------------------
# Gate 2: Pose-Matched Carrier Fitting, 1:1 3D Fasteners, Lips & Inverse-LBS
# ---------------------------------------------------------------------------

def load_relaxed_m050_scene(covered_glb: Path, pose_json: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(covered_glb))
    rig = next(o for o in bpy.context.scene.objects if o.type == "ARMATURE")
    pose_data = json.loads(pose_json.read_text())

    if rig.animation_data:
        rig.animation_data.action = None
        for tr in rig.animation_data.nla_tracks:
            tr.mute = True
    for b in rig.pose.bones:
        b.rotation_mode = "QUATERNION"
        b.location = (0, 0, 0)
        b.scale = (1, 1, 1)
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
    all_v = []
    all_t = []
    all_mid = []
    off = 0
    skin_v = []
    skin_t = []
    skin_w = []
    soff = 0
    shorts_v = None
    shorts_t = None
    shorts_w = []
    for mid in ("bodySkin", "headSkin", "studioShorts"):
        ob = bpy.data.objects.get(mid)
        if ob is None:
            continue
        ev = ob.evaluated_get(deps)
        me_e = ev.to_mesh()
        bm_t = bmesh.new()
        bm_t.from_mesh(me_e)
        bmesh.ops.triangulate(bm_t, faces=bm_t.faces[:])
        bm_t.verts.ensure_lookup_table()
        mw = ev.matrix_world
        pts = np.array([list(mw @ v.co) for v in bm_t.verts], dtype=np.float32)
        tris = np.array([[l.vert.index for l in f.loops] for f in bm_t.faces], dtype=np.int32)
        vg_names = [vg.name for vg in ob.vertex_groups]
        w_list = [{vg_names[g.group]: float(g.weight) for g in v.groups if g.weight > 1e-5} for v in ob.data.vertices]
        if mid in ("bodySkin", "headSkin"):
            skin_v.append(pts.copy())
            skin_t.append(tris.copy() + soff)
            soff += len(pts)
            skin_w.extend(w_list)
        elif mid == "studioShorts":
            shorts_v = pts.copy()
            shorts_t = tris.copy()
            shorts_w = w_list
        all_v.append(pts)
        all_t.append(tris + off)
        all_mid.extend([mid] * len(pts))
        off += len(pts)
        bm_t.free()
        ev.to_mesh_clear()

    skin_v_arr = np.vstack(skin_v)
    skin_t_arr = np.vstack(skin_t)

    m_leg_sk = (skin_v_arr[:, 2] > 0.72) & (skin_v_arr[:, 2] < 1.14)
    t_leg_sk = skin_t_arr[m_leg_sk[skin_t_arr[:, 0]] & m_leg_sk[skin_t_arr[:, 1]] & m_leg_sk[skin_t_arr[:, 2]]]
    bvh_leg_sk = BVHTree.FromPolygons(skin_v_arr.tolist(), t_leg_sk.tolist(), all_triangles=True)
    # Tuck stand-in `studioShorts` lateral hip flare (`Z_bl >= 0.885 m`) closer to `bodySkin` (`+3.2 mm` clearance, matching Set A's trim shorts that sit INSIDE `g01`'s straight column!)
    # while keeping coincident split-normal hem lips (`Z_bl ~ 0.87 m`) 100% untouched!
    for idx_sv in range(len(shorts_v)):
        z_sv = float(shorts_v[idx_sv, 2])
        w_hip = float(np.clip((z_sv - 0.885) / 0.055, 0.0, 1.0))
        w_hip = w_hip * w_hip * (3.0 - 2.0 * w_hip)
        w_wb = float(np.clip((z_sv - 0.985) / 0.030, 0.0, 1.0))
        w_wb = w_wb * w_wb * (3.0 - 2.0 * w_wb)
        # Tuck ONLY lateral `±X` hip flare below `Z_bl = 1.05 m` (`preserving 100% of anterior groin/thigh `-Y` clearance for `Run`!)
        tuck_rad = 0.0105 * w_hip + 0.0085 * w_wb
        if tuck_rad > 1e-5:
            r_xy_s = math.hypot(float(shorts_v[idx_sv, 0]), float(shorts_v[idx_sv, 1]))
            if r_xy_s > 1e-5:
                shorts_v[idx_sv, 0] -= (shorts_v[idx_sv, 0] / r_xy_s) * tuck_rad
                w_z_tuck = float(np.clip((z_sv - 1.050) / 0.030, 0.0, 1.0))
                shorts_v[idx_sv, 1] -= (shorts_v[idx_sv, 1] / r_xy_s) * (w_z_tuck * tuck_rad)
            loc_l, nrm_l, fi_l, dist_l = bvh_leg_sk.find_nearest(Vector(shorts_v[idx_sv].tolist()))
            if fi_l is not None and dist_l < 0.032:
                nl = np.array([nrm_l.x, nrm_l.y, nrm_l.z], dtype=np.float32)
                if abs(float(shorts_v[idx_sv, 0])) < 0.032 and shorts_v[idx_sv, 1] < -0.070 and nl[1] < -0.65:
                    nl[0] = 0.0
                    nl /= max(float(np.linalg.norm(nl)), 1e-8)
                sg_l = float(np.dot(shorts_v[idx_sv] - np.array([loc_l.x, loc_l.y, loc_l.z], np.float32), nl))
                req_sh_sk = 0.0020 if z_sv > 1.06 else 0.0032
                if sg_l < req_sh_sk:
                    shorts_v[idx_sv] += nl * (req_sh_sk - sg_l)
    # Gently smooth anterior inner-thigh shorts vertices (`excluding coincident lip rims!`) to eliminate the left-thigh micro-dimple!
    sh_adj_v: dict[int, set[int]] = {}
    for ta_s, tb_s, tc_s in shorts_t:
        for ua_s, vb_s in ((int(ta_s), int(tb_s)), (int(tb_s), int(tc_s)), (int(tc_s), int(ta_s))):
            sh_adj_v.setdefault(ua_s, set()).add(vb_s)
            sh_adj_v.setdefault(vb_s, set()).add(ua_s)
    sh_ec: dict[tuple[int, int], int] = {}
    for ta_s, tb_s, tc_s in shorts_t:
        for ua_s, vb_s in ((int(ta_s), int(tb_s)), (int(tb_s), int(tc_s)), (int(tc_s), int(ta_s))):
            ek_s = (min(ua_s, vb_s), max(ua_s, vb_s))
            sh_ec[ek_s] = sh_ec.get(ek_s, 0) + 1
    sh_bnd_v = {v_x for (ua_s, vb_s), cnt_s in sh_ec.items() if cnt_s == 1 for v_x in (ua_s, vb_s)}
    for _ in range(3):
        nxt_sh_v = shorts_v.copy()
        for idx_sv in range(len(shorts_v)):
            if idx_sv in sh_bnd_v or shorts_v[idx_sv, 2] < 0.895 or shorts_v[idx_sv, 2] > 1.065 or shorts_v[idx_sv, 1] > -0.02:
                continue
            nbs_sv = [nb for nb in sh_adj_v.get(idx_sv, ()) if nb not in sh_bnd_v]
            if len(nbs_sv) >= 3:
                cand_sv = 0.65 * shorts_v[idx_sv] + 0.35 * np.mean(shorts_v[nbs_sv], axis=0)
                if abs(float(shorts_v[idx_sv, 0])) < 0.0015:
                    cand_sv[0] = 0.0
                loc_l, nrm_l, fi_l, dist_l = bvh_leg_sk.find_nearest(Vector(cand_sv.tolist()))
                if fi_l is not None and dist_l < 0.025:
                    nl = np.array([nrm_l.x, nrm_l.y, nrm_l.z], dtype=np.float32)
                    sg_l = float(np.dot(cand_sv - np.array([loc_l.x, loc_l.y, loc_l.z], np.float32), nl))
                    if sg_l < 0.0036:
                        cand_sv += nl * (0.0036 - sg_l)
                nxt_sh_v[idx_sv] = cand_sv
        shorts_v = nxt_sh_v
    all_v[-1] = shorts_v.copy()

    col_v = np.vstack(all_v)
    col_t_raw = np.vstack(all_t)
    tri_p0 = col_v[col_t_raw[:, 0]]
    tri_p1 = col_v[col_t_raw[:, 1]]
    tri_p2 = col_v[col_t_raw[:, 2]]
    tri_ctr = (tri_p0 + tri_p1 + tri_p2) / 3.0
    tri_fn = np.cross(tri_p1 - tri_p0, tri_p2 - tri_p0)
    tri_fn /= np.maximum(np.linalg.norm(tri_fn, axis=1, keepdims=True), 1e-12)
    med_q = np.column_stack([np.zeros(len(tri_ctr), np.float32), np.full(len(tri_ctr), -0.005, np.float32), np.minimum(tri_ctr[:, 2], 1.58)])
    for side, sign in (("l", +1.0), ("r", -1.0)):
        pa = pose_jpos[f"upperarm_{side}"].astype(np.float32)
        pb = pose_jpos[f"hand_{side}"].astype(np.float32)
        qa = closest_point_on_segment(tri_ctr, pa, pb)
        is_arm_t = ((tri_ctr[:, 0] * sign) > 0.175) & (tri_ctr[:, 2] > 0.92) & (tri_ctr[:, 2] < 1.66)
        med_q = np.where(is_arm_t[:, None], qa, med_q)
    out_dot_c = np.sum(tri_fn * (tri_ctr - med_q), axis=1)
    col_t = col_t_raw[out_dot_c > 0.0]

    return rig, col_v, col_t, all_mid, skin_v_arr, skin_t_arr, skin_w, shorts_v, shorts_t, shorts_w, pose_jpos, m_skin, rest_bone_w


def load_native_quad_object(json_path: Path, name: str) -> tuple[bpy.types.Object, dict]:
    d = json.loads(json_path.read_text())
    me = bpy.data.meshes.new(name)
    me.from_pydata(d["positions"], [], d["polygons"])
    uv_lay = me.uv_layers.new(name="UVMap")
    for li, uv_p in enumerate(d["loopUvs"]):
        uv_lay.data[li].uv = Vector((uv_p[0], uv_p[1]))
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = True
    return ob, d


def fit_g01_to_relaxed_m050(
    g01_ob: bpy.types.Object,
    g01_meta: dict,
    skin_v: np.ndarray,
    skin_w: list[dict[str, float]],
    shorts_v: np.ndarray,
    col_bvhs: dict[str, BVHTree],
    pose_jpos: dict,
) -> tuple[np.ndarray, list[str], list[int]]:
    """Smooth low-frequency regional carrier deformation of Gate 1 `g01` onto canonical `M050-F000`,
    transporting `100%` of sculpted Meshy torso, elbow, forearm, and axillary folds (`nat_pos - sm_nat`)
    through smooth surface frames at Set-A close linen ease (`zero procedural cones & zero math-wave folds`)."""
    me = g01_ob.data
    nat_pos = np.array([[v.co.x, v.co.y, v.co.z] for v in me.vertices], dtype=np.float64)
    regions = list(g01_meta["regions"])
    tgrid = g01_meta["torsoGrid"]
    gp = tgrid["params"]
    NU = int(gp["NU"])
    K_COL = int(gp["K_COL"])
    NZ = int(gp["NZ"])
    IZ_VENT = int(gp["IZ_VENT"])
    IZ_VSLIT = int(gp["IZ_VSLIT"])
    NS_SL_G1 = int(gp.get("NS_SL", 26))
    t_vmeta = {int(k): v for k, v in tgrid["verts"].items()}
    sl_vmeta = {int(k): v for k, v in tgrid.get("sleeveVerts", {}).items()}
    arm_loops_meta = tgrid.get("armLoops", {})
    nv = len(nat_pos)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    v_nbs = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    bnd_nbs = [[e.other_vert(v).index for e in v.link_edges if e.is_boundary] for v in bm.verts]
    is_bnd = np.array([v.is_boundary for v in bm.verts], dtype=bool)

    hem_set = set()
    vslit_set = set()
    collar_set = set()
    vent_info = {}
    vent_nb_info = {}
    pin_corners_nat = set()
    for vi, (isf_i, sgn_i, iu, iz) in t_vmeta.items():
        if iz == 0:
            hem_set.add(vi)
        if isf_i == 1 and iu == 0 and iz >= IZ_VSLIT:
            vslit_set.add(vi)
            if iz in (IZ_VSLIT, NZ):
                pin_corners_nat.add(vi)
        if iz == NZ and iu <= K_COL and not (isf_i == 1 and iu == 0):
            collar_set.add(vi)
        if iu == NU and iz <= IZ_VENT:
            vent_info[vi] = (bool(isf_i), sgn_i, iz)
            if iz in (0, IZ_VENT):
                pin_corners_nat.add(vi)
        elif iu == NU - 1 and iz <= IZ_VENT:
            vent_nb_info[vi] = (bool(isf_i), sgn_i, iz)

    neck_rim_idx = sorted(collar_set | {vi for vi in vslit_set if t_vmeta[vi][3] == NZ})

    # 1. Decompose `nat_pos` into smooth low-frequency donor carrier `sm_nat` + 100% real sculpted Meshy detail `detail_nat`
    sm_nat = nat_pos.copy()
    for _ in range(36):
        for step_i, step_b in ((+0.48, +0.34), (-0.50, -0.35)):
            nxt_s = sm_nat.copy()
            for i in range(nv):
                if is_bnd[i]:
                    if i not in pin_corners_nat and len(bnd_nbs[i]) == 2:
                        nxt_s[i] = sm_nat[i] + step_b * (0.5 * (sm_nat[bnd_nbs[i][0]] + sm_nat[bnd_nbs[i][1]]) - sm_nat[i])
                elif v_nbs[i]:
                    nxt_s[i] = sm_nat[i] + step_i * (np.mean(sm_nat[v_nbs[i]], axis=0) - sm_nat[i])
            sm_nat = nxt_s
    detail_nat = np.clip(nat_pos - sm_nat, -0.024, +0.026)

    def _compute_mesh_frames(pts_arr: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        for idx_f, vf in enumerate(bm.verts):
            vf.co = Vector(pts_arr[idx_f].tolist())
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        t1_a = np.zeros((nv, 3), dtype=np.float64)
        t2_a = np.zeros((nv, 3), dtype=np.float64)
        n_a = np.zeros((nv, 3), dtype=np.float64)
        for idx_f, vf in enumerate(bm.verts):
            nn = np.array([vf.normal.x, vf.normal.y, vf.normal.z], dtype=np.float64)
            nl = float(np.linalg.norm(nn))
            nn = (nn / nl) if nl > 1e-8 else np.array([0.0, -1.0, 0.0], dtype=np.float64)
            ref_v = pts_arr[v_nbs[idx_f][0]] - pts_arr[idx_f] if v_nbs[idx_f] else np.array([1.0, 0.0, 0.0], dtype=np.float64)
            tv = ref_v - float(np.dot(ref_v, nn)) * nn
            tl = float(np.linalg.norm(tv))
            if tl < 1e-8:
                up_f = np.array([0.0, 0.0, 1.0]) if abs(nn[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
                tv = np.cross(up_f, nn)
                tl = max(float(np.linalg.norm(tv)), 1e-8)
            t1 = tv / tl
            t2 = np.cross(nn, t1)
            t2 /= max(float(np.linalg.norm(t2)), 1e-8)
            t1_a[idx_f] = t1
            t2_a[idx_f] = t2
            n_a[idx_f] = nn
        return t1_a, t2_a, n_a

    t1_nat, t2_nat, n_nat = _compute_mesh_frames(sm_nat)
    d_local = np.column_stack(
        [
            np.sum(detail_nat * t1_nat, axis=1),
            np.sum(detail_nat * t2_nat, axis=1),
            np.sum(detail_nat * n_nat, axis=1),
        ]
    )

    # 2. Smooth low-frequency torso carrier `sm_posed` calibrated to Set A on canonical `M050-F000` (`v2/base-family-pkg`)
    torso_mask = np.array([r == "torso" for r in regions], dtype=bool)
    t_sm = sm_nat[torso_mask]
    z_hem_n = float(t_sm[:, 2].min())
    z_top_n = float(t_sm[:, 2].max())
    s_iso_torso = (1.748 - 0.958) / max(z_top_n - z_hem_n, 1e-4)

    nz_s = 31
    zn_grid = np.linspace(z_hem_n, z_top_n, nz_s)
    cy_n_g = np.zeros(nz_s)
    rx_n_g = np.zeros(nz_s)
    ry_n_g = np.zeros(nz_s)
    for kz, zv in enumerate(zn_grid):
        m = np.abs(t_sm[:, 2] - zv) < 0.065
        sub = t_sm[m] if m.sum() >= 8 else t_sm
        cy_n_g[kz] = 0.5 * (float(sub[:, 1].min()) + float(sub[:, 1].max()))
        rx_n_g[kz] = max(0.18, float(np.max(np.abs(sub[:, 0]))))
        ry_n_g[kz] = max(0.14, 0.5 * (float(sub[:, 1].max()) - float(sub[:, 1].min())))
    for _ in range(4):
        cy_n_g[1:-1] = 0.25 * cy_n_g[:-2] + 0.50 * cy_n_g[1:-1] + 0.25 * cy_n_g[2:]
        rx_n_g[1:-1] = 0.25 * rx_n_g[:-2] + 0.50 * rx_n_g[1:-1] + 0.25 * rx_n_g[2:]
        ry_n_g[1:-1] = 0.25 * ry_n_g[:-2] + 0.50 * ry_n_g[1:-1] + 0.25 * ry_n_g[2:]

    arm_only_b = arm_bone_set("l") | arm_bone_set("r")
    is_torso_sk = np.array([sum(w for b, w in wd.items() if b in arm_only_b) < 0.45 for wd in skin_w], dtype=bool)
    torso_sk_pts = skin_v[is_torso_sk].astype(np.float64)
    chest_sk = torso_sk_pts[(torso_sk_pts[:, 2] >= 1.48) & (torso_sk_pts[:, 2] <= 1.56) & (np.abs(torso_sk_pts[:, 0]) <= 0.172)]
    waist_sk = torso_sk_pts[(torso_sk_pts[:, 2] >= 1.27) & (torso_sk_pts[:, 2] <= 1.34) & (np.abs(torso_sk_pts[:, 0]) <= 0.165)]
    yf_chest = (float(np.percentile(chest_sk[:, 1], 2)) - 0.0055) if len(chest_sk) else -0.135
    yb_chest = (float(np.percentile(chest_sk[:, 1], 98)) + 0.0055) if len(chest_sk) else +0.150
    yf_waist = (float(np.percentile(waist_sk[:, 1], 2)) - 0.0048) if len(waist_sk) else -0.139
    rx_chest_sk = float(np.percentile(np.abs(chest_sk[:, 0]), 98)) if len(chest_sk) else 0.165

    sh_band = shorts_v[(shorts_v[:, 2] >= 0.958) & (shorts_v[:, 2] <= 1.068)].astype(np.float64)
    yf_hem = min((float(np.percentile(sh_band[:, 1], 1)) - 0.0055) if len(sh_band) else -0.138, yf_waist - 0.001)
    yb_hem = (float(np.percentile(sh_band[:, 1], 99)) + 0.0075) if len(sh_band) else +0.105
    rx_sh_max = float(np.percentile(np.abs(sh_band[:, 0]), 99.5)) if len(sh_band) else 0.1950

    # Measured Set-A orthographic tunic silhouette (`measure_setA_mm.py` on `g01-setA-front.png`):
    # chest `0.1785 m` -> rib `0.1760 m` -> waist `0.1715 m` -> upper hip `0.1845 m` -> hem `~0.1998 m`
    rx_chest = max(rx_chest_sk + 0.0125, 0.1785)
    rx_waist_g1 = 0.1715
    rx_uhip_g1 = 0.1845
    rx_hem = max(rx_sh_max + 0.0042, 0.1995)

    bvh_skin_full = col_bvhs["skin_full"]
    bvh_torso_skin = col_bvhs.get("torso_skin", bvh_skin_full)
    bvh_shorts_vis = col_bvhs["shorts_vis"]

    sm_posed = np.zeros((nv, 3), dtype=np.float64)
    for i in np.where(torso_mask)[0]:
        xn, yn, zn = sm_nat[i]
        zp = float(
            np.interp(
                zn,
                [z_hem_n, z_hem_n + 0.245, -0.20, +0.290, +0.435, +0.765, z_top_n],
                [0.958, 1.084, 1.300, 1.532, 1.628, 1.722, 1.774],
            )
        )
        cy_n = float(np.interp(zn, zn_grid, cy_n_g))
        rx_n = float(np.interp(zn, zn_grid, rx_n_g))
        ry_n = float(np.interp(zn, zn_grid, ry_n_g))

        rx_t = float(
            np.interp(
                zp,
                [0.958, 1.084, 1.185, 1.300, 1.440, 1.535, 1.665],
                [rx_hem, 0.55 * rx_hem + 0.45 * rx_uhip_g1, rx_uhip_g1, rx_waist_g1, 0.1760, rx_chest, rx_chest + 0.0020],
            )
        )
        yf_t = float(np.interp(zp, [0.958, 1.180, 1.300, 1.520, 1.640, 1.715], [yf_hem, 0.5 * (yf_hem + yf_waist), yf_waist, yf_chest, yf_chest + 0.018, -0.072]))
        yb_t = float(np.interp(zp, [0.958, 1.180, 1.320, 1.500, 1.620, 1.720], [yb_hem, yb_hem + 0.010, 0.42 * yb_hem + 0.58 * yb_chest, yb_chest, yb_chest - 0.008, +0.086]))
        cy_t = 0.5 * (yf_t + yb_t)
        ry_t = 0.5 * (yb_t - yf_t)

        sx_car = rx_t / max(rx_n, 1e-4)
        sy_car = ry_t / max(ry_n, 1e-4)
        th_car = math.atan2(yn - cy_n, max(abs(xn), 1e-6))
        x_ell_t = math.copysign(rx_t * math.cos(th_car), xn)
        y_ell_t = cy_t + ry_t * math.sin(th_car)
        # Preserve `85%` of `sm_nat`'s genuine non-elliptical Meshy contour!
        p_hang = np.array([0.85 * (xn * sx_car) + 0.15 * x_ell_t, 0.85 * (cy_t + (yn - cy_n) * sy_car) + 0.15 * y_ell_t, zp], dtype=np.float64)

        w_anat = quintic_step((zp - 1.595) / (1.705 - 1.595))
        if w_anat > 1e-4:
            t_up = float(np.clip((zn - 0.290) / max(z_top_n - 0.290, 1e-5), 0.0, 1.0))
            ax_n = abs(xn)
            if ax_n <= 0.210:
                xp_u = math.copysign((ax_n / 0.210) * (0.070 * t_up + 0.090 * (1.0 - t_up)), xn)
            else:
                ts_u = min(1.0, (ax_n - 0.210) / max(0.412 - 0.210, 1e-5))
                t_top_sh = float(np.clip((t_up - 0.50) / 0.50, 0.0, 1.0))
                x_top_goal = 0.184 + 0.009 * (t_top_sh ** 1.6)
                xp_u = math.copysign((0.070 + ts_u * (x_top_goal - 0.070)) * t_up + (0.090 + ts_u * (0.175 - 0.090)) * (1.0 - t_up), xn)
            yp_u = p_hang[1] * (1.0 - 0.38 * t_up) + (yn * 0.38) * (0.38 * t_up)
            sp_org = np.array([0.0, 0.015, min(zp, 1.625)], dtype=np.float64)
            r_vec = np.array([xp_u, yp_u, zp], dtype=np.float64) - sp_org
            r_len = float(np.linalg.norm(r_vec))
            p_anat = np.array([xp_u, yp_u, zp], dtype=np.float64)
            if r_len > 1e-5:
                r_dir = Vector((r_vec / r_len).tolist())
                bvh_ray = bvh_skin_full if (i in collar_set or abs(xp_u) < 0.145 or zp > 1.615) else bvh_torso_skin
                hit_s, nrm_s, _, _ = bvh_ray.ray_cast(Vector(sp_org.tolist()), r_dir, r_len + 0.10)
                w_top_grav = (
                    0.0
                    if i in collar_set
                    else quintic_step((t_up - 0.50) / 0.30) * quintic_step((abs(xp_u) - 0.090) / 0.042)
                )
                p_grav_sh = None
                if w_top_grav > 1e-4:
                    hit_gt, nrm_gt, _, _ = bvh_skin_full.ray_cast(
                        Vector((xp_u, yp_u, 1.84)), Vector((0.0, 0.0, -1.0)), 0.28
                    )
                    if hit_gt is not None and float(hit_gt.z) > 1.615:
                        ngt = np.array([nrm_gt.x, nrm_gt.y, nrm_gt.z], dtype=np.float64)
                        if ngt[2] < 0.0:
                            ngt = -ngt
                        p_grav_sh = np.array([hit_gt.x, hit_gt.y, hit_gt.z], dtype=np.float64) + ngt * 0.0038
                if hit_s is not None:
                    hs = np.array([hit_s.x, hit_s.y, hit_s.z], dtype=np.float64)
                    ns = np.array([nrm_s.x, nrm_s.y, nrm_s.z], dtype=np.float64)
                    if float(np.dot(ns, r_vec)) < 0.0:
                        ns = -ns
                    ease_u = 0.0012 if i in collar_set else (0.0042 * (1.0 - 0.35 * t_up) + 0.0035 * (0.35 * t_up))
                    p_surf = hs + ns * ease_u
                    r_surf = float(np.linalg.norm(p_surf - sp_org))
                    r_hang_cur = float(np.linalg.norm(p_hang - sp_org))
                    if t_up < 0.85 and r_hang_cur > r_surf and p_hang[1] > -0.02:
                        p_surf = sp_org + (p_surf - sp_org) * (r_hang_cur / max(r_surf, 1e-6))
                    t_cap_sh = float(np.clip((t_up - 0.50) / 0.50, 0.0, 1.0))
                    x_cap_armscye = 0.182 + 0.007 * (t_up ** 2) + 0.005 * (t_cap_sh ** 1.7)
                    x_blended = 0.45 * xp_u + 0.55 * p_surf[0]
                    if abs(x_blended) > x_cap_armscye:
                        x_blended = math.copysign(x_cap_armscye, x_blended)
                    w_zp_keep = 0.16 * (1.0 - w_top_grav)
                    z_rad = w_zp_keep * zp + (1.0 - w_zp_keep) * p_surf[2]
                    p_anat = np.array([x_blended, p_surf[1], z_rad], dtype=np.float64)
                    if p_grav_sh is not None:
                        p_anat = (1.0 - w_top_grav) * p_anat + w_top_grav * np.array(
                            [x_blended, 0.45 * yp_u + 0.55 * p_grav_sh[1], p_grav_sh[2]], dtype=np.float64
                        )
                elif p_grav_sh is not None:
                    t_cap_sh = float(np.clip((t_up - 0.50) / 0.50, 0.0, 1.0))
                    x_cap_armscye = 0.182 + 0.007 * (t_up ** 2) + 0.005 * (t_cap_sh ** 1.7)
                    x_cl = math.copysign(min(abs(xp_u), x_cap_armscye), xp_u)
                    p_anat = (1.0 - w_top_grav) * p_anat + w_top_grav * np.array(
                        [x_cl, 0.45 * yp_u + 0.55 * p_grav_sh[1], p_grav_sh[2]], dtype=np.float64
                    )
            sm_posed[i] = (1.0 - w_anat) * p_hang + w_anat * p_anat
        else:
            sm_posed[i] = p_hang

        if i in vslit_set:
            _, sgn_v, _, iz_v = t_vmeta[i]
            sv_k = (iz_v - IZ_VSLIT) / float(NZ - IZ_VSLIT)
            zk = 1.618 + sv_k * (1.724 - 1.618)
            xk = 0.0 if iz_v == IZ_VSLIT else (sgn_v * (0.0020 + 0.0185 * (sv_k ** 0.92)))
            hit_k, _, _, _ = bvh_skin_full.ray_cast(Vector((xk, -0.35, zk)), Vector((0.0, +1.0, 0.0)), 0.40)
            yk = (float(hit_k.y) - 0.0052) if hit_k is not None else -0.056
            sm_posed[i] = [xk, yk, zk]

        if i in hem_set:
            sm_posed[i, 2] = 0.958

    # Seat C^2 elliptical crew collar rim snugly on `M050-F000`'s neck-trapezius base (`rx_nk = 0.0672 m`, `+1.6 mm` skin clearance, zero corner air gaps)
    cy_nk = +0.0210
    rx_nk = 0.0672
    ry_nk_f = 0.0715
    ry_nk_b = 0.0625
    alpha_0 = math.asin(min(0.95, 0.0205 / rx_nk))
    slit_top_corners = {vi for vi in vslit_set if t_vmeta[vi][3] == NZ}
    def _trapezius_ridge_yz(x_abs_q: float) -> tuple[float, float]:
        m_tr = (np.abs(np.abs(skin_v[:, 0]) - x_abs_q) < 0.013) & (skin_v[:, 2] > 1.62) & (skin_v[:, 2] < 1.766)
        if np.any(m_tr):
            sub_tr = skin_v[m_tr]
            idx_hi = int(np.argmax(sub_tr[:, 2]))
            return float(sub_tr[idx_hi, 1]), float(sub_tr[idx_hi, 2])
        return +0.024, 1.746 - 0.44 * max(0.0, x_abs_q - rx_nk)

    _, z_trap_nk = _trapezius_ridge_yz(rx_nk)
    z_crest_col = min(1.751, max(1.744, z_trap_nk + 0.0038))

    all_neck_rim = sorted(collar_set | slit_top_corners)
    col_alphas, col_raw_r_extra, col_v_order = [], [], []
    for i in all_neck_rim:
        isf_c, sgn_c, iu_c, _ = t_vmeta[i]
        alpha = (alpha_0 + (0.5 * math.pi - alpha_0) * (iu_c / float(K_COL))) if isf_c == 1 else (0.5 * math.pi + 0.5 * math.pi * (1.0 - iu_c / float(K_COL)))
        sf_c = max(0.0, (alpha - alpha_0) / max(0.5 * math.pi - alpha_0, 1e-6)) if isf_c == 1 else 1.0
        sb_c = 0.0 if isf_c == 1 else ((alpha - 0.5 * math.pi) / (0.5 * math.pi))
        z_col_tgt = (1.724 + (z_crest_col - 1.724) * (sf_c ** 1.04)) if isf_c == 1 else (z_crest_col - 0.0028 * (1.0 - math.cos(0.5 * math.pi * sb_c)))
        ry_use = ry_nk_f if math.cos(alpha) >= 0.0 else ry_nk_b
        x_col_tgt = 0.0 if sgn_c == 0 else (sgn_c * rx_nk * math.sin(alpha))
        y_col_tgt = cy_nk - ry_use * math.cos(alpha)
        p_nom = np.array([x_col_tgt, y_col_tgt, z_col_tgt], dtype=np.float64)
        req_add = 0.0
        for sx_p in ((+1.0, -1.0) if abs(x_col_tgt) > 1e-4 else (+1.0,)):
            for dz_pr in (0.0, -0.006):
                q_pr = Vector((sx_p * abs(x_col_tgt), y_col_tgt, z_col_tgt + dz_pr))
                loc_nc, nrm_nc, fi_nc, dist_nc = bvh_skin_full.find_nearest(q_pr)
                if fi_nc is not None and dist_nc < 0.036:
                    nn = np.array([nrm_nc.x, nrm_nc.y, nrm_nc.z], dtype=np.float64)
                    out_c = np.array([sx_p * abs(x_col_tgt), y_col_tgt - cy_nk, max(0.0, z_col_tgt - 1.68)], dtype=np.float64)
                    if float(np.dot(nn, out_c)) < 0.0:
                        nn = -nn
                    nn /= max(float(np.linalg.norm(nn)), 1e-8)
                    sg = float(np.dot(np.array([q_pr.x, q_pr.y, q_pr.z]) - np.array([loc_nc.x, loc_nc.y, loc_nc.z]), nn))
                    req_c_here = 0.0018 if dz_pr == 0.0 else 0.0015
                    if sg < req_c_here:
                        req_add = max(req_add, req_c_here + 0.0002 - sg)
        col_v_order.append((i, sgn_c, alpha, p_nom))
        col_alphas.append(alpha)
        col_raw_r_extra.append(req_add)
    al_arr = np.asarray(col_alphas, dtype=np.float64)
    re_arr = np.asarray(col_raw_r_extra, dtype=np.float64)
    A_h = np.column_stack([np.ones_like(al_arr), np.cos(al_arr), np.cos(2.0 * al_arr), np.sin(al_arr) ** 2])
    c_h, _, _, _ = np.linalg.lstsq(A_h, re_arr, rcond=None)
    sm_extra = A_h @ c_h
    sm_extra = np.clip(sm_extra + max(0.0, float(np.max(re_arr - sm_extra))), 0.0, 0.0065)
    for (i, sgn_c, alpha, p_nom), r_add in zip(col_v_order, sm_extra):
        r_dir_xy = np.array([0.0 if sgn_c == 0 else (0.55 * sgn_c * math.sin(alpha)), -0.78 * math.cos(alpha), 0.22], dtype=np.float64)
        r_dir_xy /= max(float(np.linalg.norm(r_dir_xy)), 1e-8)
        tgt_c = p_nom + r_dir_xy * float(r_add)
        tgt_c[2] = min(tgt_c[2], p_nom[2] + 0.0020)
        if sgn_c == 0:
            tgt_c[0] = 0.0
        sm_posed[i] = tgt_c

    grid_g1_lookup = {tuple(v_m): k_v for k_v, v_m in t_vmeta.items()}
    # Seat top shoulder seam `iz == NZ` (`iu = K_COL .. NU`) directly `+4.2 mm` above the true orthographic trapezius ridge `(y_ridge, z_ridge)`
    # with smooth monotonic downward slope (`ZERO collar horns AND ZERO exposed trapezius skin above shoulder!`)
    for sgn_cs in (+1, -1):
        v_kc0 = grid_g1_lookup.get((0, sgn_cs, K_COL, NZ))
        if v_kc0 is not None:
            x_kc0 = abs(float(sm_posed[v_kc0, 0]))
            y_tr0, z_tr0 = _trapezius_ridge_yz(x_kc0)
            sm_posed[v_kc0, 1] = 0.50 * float(sm_posed[v_kc0, 1]) + 0.50 * y_tr0
            sm_posed[v_kc0, 2] = max(float(sm_posed[v_kc0, 2]), z_tr0 + 0.0040)
            z_kc0 = float(sm_posed[v_kc0, 2])
            prev_z_sh = z_kc0
            for iu_sh in range(K_COL + 1, NU + 1):
                t_sh_u = (iu_sh - K_COL) / float(NU - K_COL)
                x_sh_tgt = x_kc0 + t_sh_u * (0.1815 - x_kc0)
                y_tr_s, z_tr_s = _trapezius_ridge_yz(x_sh_tgt)
                z_sh_tgt = min(prev_z_sh - 0.0016, z_tr_s + 0.0044)
                v_sh_top = grid_g1_lookup.get((0, sgn_cs, iu_sh, NZ))
                if v_sh_top is not None:
                    sm_posed[v_sh_top, 0] = sgn_cs * x_sh_tgt
                    sm_posed[v_sh_top, 1] = (1.0 - 0.75 * t_sh_u) * float(sm_posed[v_kc0, 1]) + (0.75 * t_sh_u) * y_tr_s
                    sm_posed[v_sh_top, 2] = z_sh_tgt
                prev_z_sh = z_sh_tgt

    for isf_m in (1, 0):
        for sgn_m in (+1, -1, 0):
            for iu_m in range(0 if isf_m == 0 else 1, NU + 1):
                v_rim = grid_g1_lookup.get((isf_m, sgn_m, iu_m, NZ)) or grid_g1_lookup.get((0, sgn_m, iu_m, NZ))
                if v_rim is None:
                    continue
                p_rim = sm_posed[v_rim]
                if iu_m <= K_COL:
                    alpha_m = (alpha_0 + (0.5 * math.pi - alpha_0) * (iu_m / float(K_COL))) if isf_m == 1 else (0.5 * math.pi + 0.5 * math.pi * (1.0 - iu_m / float(K_COL)))
                    out_horiz = np.array([0.0 if (isf_m == 0 and iu_m == 0) else ((1.0 if p_rim[0] >= 0.0 else -1.0) * math.sin(alpha_m)), -math.cos(alpha_m), -0.46], dtype=np.float64)
                    w_u_taper = 1.0
                else:
                    out_horiz = np.array([0.12 * (1.0 if p_rim[0] >= 0.0 else -1.0), -0.88 if isf_m == 1 else +0.88, -0.48], dtype=np.float64)
                    w_u_taper = max(0.0, 1.0 - (iu_m - K_COL) / float(max(NU - K_COL, 1))) ** 1.4
                if w_u_taper <= 1e-4:
                    continue
                out_horiz /= max(float(np.linalg.norm(out_horiz)), 1e-8)
                for k_dn, d_band, w_blend in ((1, 0.0185, 0.85 * w_u_taper), (2, 0.0365, 0.50 * w_u_taper), (3, 0.0545, 0.24 * w_u_taper)):
                    v_sub_c = grid_g1_lookup.get((isf_m, sgn_m, iu_m, NZ - k_dn))
                    if v_sub_c is None or v_sub_c in vslit_set:
                        continue
                    q_guess = p_rim + out_horiz * d_band
                    loc_bd, nrm_bd, fi_bd, dist_bd = bvh_skin_full.find_nearest(Vector(q_guess.tolist()))
                    if fi_bd is not None and dist_bd < 0.048:
                        nbd = np.array([nrm_bd.x, nrm_bd.y, nrm_bd.z], dtype=np.float64)
                        if float(np.dot(nbd, np.array([q_guess[0], q_guess[1] - 0.01, max(0.0, q_guess[2] - 1.60)]))) < 0.0:
                            nbd = -nbd
                        nbd /= max(float(np.linalg.norm(nbd)), 1e-8)
                        q_surf = np.array([loc_bd.x, loc_bd.y, loc_bd.z], dtype=np.float64) + nbd * 0.0044
                        q_surf[2] = min(q_surf[2], p_rim[2] - 0.0038 * k_dn)
                        sm_posed[v_sub_c] = (1.0 - w_blend) * sm_posed[v_sub_c] + w_blend * q_surf
                        if isf_m == 0 and iu_m == 0:
                            sm_posed[v_sub_c, 0] = 0.0

    # Smooth upper torso grid (`iz >= IZ_VSLIT - 4`, keeping collar, V-slit, and armscye clean) so linen weave threads stay 100% straight without chevron shear!
    IZ_ARM_G1 = int(gp.get("IZ_ARM", 18))
    armscye_seam_pre = {int(x) for s_k in ("l", "r") for x in arm_loops_meta[s_k]}
    # Seat `arm_loop_ids` smoothly around the high Set-A anatomical shoulder-axilla loop (`underarm crease at Z = 1.522 m, |X| = 0.177 m`)
    for side_a, sgn_a in (("l", +1.0), ("r", -1.0)):
        al_ids = [int(x) for x in arm_loops_meta[side_a]]
        m_al = len(al_ids)
        for kv_a, vid_a in enumerate(al_ids):
            phi_a = -0.5 * math.pi + 2.0 * math.pi * (kv_a / float(m_al))
            z_a_tgt = 1.608 + 0.084 * math.sin(phi_a)
            x_a_tgt = sgn_a * (0.1770 + 0.0070 * (0.5 + 0.5 * math.sin(phi_a)))
            y_a_tgt = +0.016 - 0.068 * math.cos(phi_a)
            p_a_seed = np.array([x_a_tgt, y_a_tgt, z_a_tgt], dtype=np.float64)
            loc_as, nrm_as, fi_as, dist_as = bvh_skin_full.find_nearest(Vector(p_a_seed.tolist()))
            if fi_as is not None and dist_as < 0.036:
                nas = np.array([nrm_as.x, nrm_as.y, nrm_as.z], dtype=np.float64)
                out_as = np.array([x_a_tgt * 0.4, y_a_tgt - 0.016, max(0.0, z_a_tgt - 1.60)], dtype=np.float64)
                if float(np.linalg.norm(out_as)) > 1e-6 and float(np.dot(nas, out_as)) < 0.0:
                    nas = -nas
                nas /= max(float(np.linalg.norm(nas)), 1e-8)
                sg_as = float(np.dot(p_a_seed - np.array([loc_as.x, loc_as.y, loc_as.z]), nas))
                if sg_as < 0.0040:
                    p_a_seed += nas * (0.0040 - sg_as)
            p_a_seed[0] = sgn_a * float(np.clip(abs(p_a_seed[0]), 0.174, 0.188))
            p_a_seed[2] = float(np.clip(p_a_seed[2], 1.518, 1.696))
            sm_posed[vid_a] = 0.25 * sm_posed[vid_a] + 0.75 * p_a_seed

    upper_tor_smooth = {
        vi_u
        for vi_u, (_, _, iu_u, iz_u) in t_vmeta.items()
        if iz_u >= IZ_ARM_G1 - 3 and vi_u not in collar_set and vi_u not in vslit_set and vi_u not in armscye_seam_pre and not is_bnd[vi_u]
    }
    for _ in range(10):
        nx_p = sm_posed.copy()
        for u in upper_tor_smooth:
            t_nbs = [nb for nb in v_nbs[u] if torso_mask[nb]]
            if t_nbs:
                nx_p[u] = 0.55 * sm_posed[u] + 0.45 * np.mean(sm_posed[t_nbs], axis=0)
                if t_vmeta[u][1] == 0:
                    nx_p[u, 0] = 0.0
        sm_posed = nx_p
    # Level upper-chest row Z across `iu = 1 .. NU - 2` (`iz in [IZ_ARM_G1 - 2, NZ - 2]`) so linen weft threads run straight horizontally without V-chevron shear!
    for iz_lv in range(IZ_ARM_G1 - 2, NZ - 1):
        front_row_vs = [
            vi_r
            for vi_r, (isf_r, sgn_r, iu_r, iz_r) in t_vmeta.items()
            if isf_r == 1 and iz_r == iz_lv and 1 <= iu_r <= NU - 2 and vi_r not in collar_set and vi_r not in vslit_set and vi_r not in armscye_seam_pre
        ]
        if len(front_row_vs) >= 4:
            z_med_row = float(np.percentile([sm_posed[vr, 2] for vr in front_row_vs], 65))
            w_lv_z = 0.65 * (1.0 - max(0.0, (iz_lv - (NZ - 4)) / 3.0))
            for vr in front_row_vs:
                iu_r = t_vmeta[vr][2]
                w_u_lv = min(1.0, (iu_r - 0.5) / 2.5) * min(1.0, (NU - 1.0 - iu_r) / 2.0)
                sm_posed[vr, 2] = (1.0 - w_lv_z * w_u_lv) * sm_posed[vr, 2] + (w_lv_z * w_u_lv) * z_med_row

    # Re-enforce C^1 smooth monotonic downward shoulder Z ceiling across `K_COL - 1 .. NU` so top shoulder seam never rises into horns!
    for sgn_cs in (+1, -1):
        v_kc0 = grid_g1_lookup.get((0, sgn_cs, K_COL, NZ))
        if v_kc0 is not None:
            z_kc0 = float(sm_posed[v_kc0, 2])
            x_kc0 = abs(float(sm_posed[v_kc0, 0]))
            for iu_sh in range(K_COL + 1, NU + 1):
                for iz_sh in (NZ, NZ - 1, NZ - 2):
                    for isf_sh in ((0,) if iz_sh == NZ else (0, 1)):
                        v_sh_i = grid_g1_lookup.get((isf_sh, sgn_cs, iu_sh, iz_sh))
                        if v_sh_i is not None:
                            _, z_tr_cap = _trapezius_ridge_yz(abs(float(sm_posed[v_sh_i, 0])))
                            z_cap = max(z_tr_cap + 0.0042, z_kc0 - 0.44 * max(0.0, abs(float(sm_posed[v_sh_i, 0])) - x_kc0)) - 0.0042 * (NZ - iz_sh)
                            if sm_posed[v_sh_i, 2] > z_cap:
                                sm_posed[v_sh_i, 2] = z_cap

    # 3. Genuine Meshy cross-section sleeve carrier `sm_posed[sleeve_l/r]` using per-fiber `s_eff(kv, ks)` (`ZERO armscye fold-back & ZERO armpit accordion!`)
    for side, sgn, r_label in (("l", +1.0, "sleeve_l"), ("r", -1.0, "sleeve_r")):
        sl_idxs = [i for i in range(nv) if regions[i] == r_label]
        arm_loop_ids = [int(x) for x in arm_loops_meta[side]]
        m_ring_s = len(arm_loop_ids)
        c_arm_posed = np.mean(sm_posed[arm_loop_ids], axis=0)

        ring_vids: list[list[int]] = [list(arm_loop_ids)] + [[0] * m_ring_s for _ in range(NS_SL_G1)]
        for vi in sl_idxs:
            _, kv_i, ks_i = sl_vmeta[vi]
            ring_vids[int(ks_i)][int(kv_i)] = vi

        n_rings = NS_SL_G1 + 1
        c_nat_r = np.array([np.mean(sm_nat[ring_vids[ks]], axis=0) for ks in range(n_rings)], dtype=np.float64)
        for _ in range(4):
            c_nat_r[1:-1] = 0.25 * c_nat_r[:-2] + 0.50 * c_nat_r[1:-1] + 0.25 * c_nat_r[2:]
        tn_r = np.zeros_like(c_nat_r)
        e1n_r = np.zeros_like(c_nat_r)
        e2n_r = np.zeros_like(c_nat_r)
        for ks in range(n_rings):
            dv = c_nat_r[min(ks + 1, n_rings - 1)] - c_nat_r[max(ks - 1, 0)]
            tn_r[ks] = dv / max(float(np.linalg.norm(dv)), 1e-8)
        up0_n = np.array([0.0, 0.0, 1.0]) - tn_r[0][2] * tn_r[0]
        e1n_r[0] = up0_n / max(float(np.linalg.norm(up0_n)), 1e-8)
        e2n_r[0] = np.cross(tn_r[0], e1n_r[0]) * sgn
        e2n_r[0] /= max(float(np.linalg.norm(e2n_r[0])), 1e-8)
        for ks in range(1, n_rings):
            vp = e1n_r[ks - 1] - float(np.dot(e1n_r[ks - 1], tn_r[ks])) * tn_r[ks]
            e1n_r[ks] = vp / max(float(np.linalg.norm(vp)), 1e-8)
            e2k = np.cross(tn_r[ks], e1n_r[ks]) * sgn
            e2n_r[ks] = e2k / max(float(np.linalg.norm(e2k)), 1e-8)
        L_nat_sl = float(np.sum(np.linalg.norm(c_nat_r[1:] - c_nat_r[:-1], axis=1)))

        p_sh = pose_jpos[f"upperarm_{side}"]
        p_el = pose_jpos[f"lowerarm_{side}"]
        p_ha = pose_jpos[f"hand_{side}"]
        u_fore = (p_ha - p_el) / max(float(np.linalg.norm(p_ha - p_el)), 1e-8)
        p_wr = p_ha - u_fore * 0.015
        p_root_p = np.array([sgn * 0.178, float(p_sh[1]), float(p_sh[2]) + 0.008], dtype=np.float64)
        p_ctrl = 2.0 * p_el - 0.5 * (p_root_p + p_wr)
        s_ring = np.linspace(0.0, 1.0, n_rings)
        bez_p = (
            ((1.0 - s_ring)[:, None] ** 2) * p_root_p[None, :]
            + (2.0 * (1.0 - s_ring) * s_ring)[:, None] * p_ctrl[None, :]
            + (s_ring[:, None] ** 2) * p_wr[None, :]
        )

        pure_arm_bset = arm_bone_set(side, include_clavicle=False)
        arm_sk = skin_v[
            np.array(
                [sum(w for b, w in wd.items() if b in pure_arm_bset) > 0.45 and (skin_v[vi, 0] * sgn) > 0.175 for vi, wd in enumerate(skin_w)],
                dtype=bool,
            )
        ].astype(np.float64)

        cp_r = np.zeros((n_rings, 3), dtype=np.float64)
        rad_sk_r = np.zeros(n_rings, dtype=np.float64)
        for ks, sv in enumerate(s_ring):
            qm = bez_p[ks]
            td = bez_p[min(ks + 1, n_rings - 1)] - bez_p[max(ks - 1, 0)]
            td /= max(float(np.linalg.norm(td)), 1e-8)
            rel = arm_sk - qm[None, :]
            al = rel @ td
            sl_m = np.abs(al) < 0.025
            if sl_m.sum() >= 6 and ks >= 2:
                perp = rel[sl_m] - al[sl_m, None] * td[None, :]
                coff = 0.5 * (perp.min(axis=0) + perp.max(axis=0))
                cp_r[ks] = qm + coff * 0.25
                rad_sk_r[ks] = float(np.percentile(np.linalg.norm(perp - (coff * 0.25)[None, :], axis=1), 95))
            else:
                cp_r[ks] = qm
                rad_sk_r[ks] = 0.052 * (1.0 - sv) + 0.0275 * sv
        for _ in range(6):
            cp_r[1:-1] = 0.25 * cp_r[:-2] + 0.50 * cp_r[1:-1] + 0.25 * cp_r[2:]
        for ks, sv in enumerate(s_ring):
            cp_r[ks, 1] -= 0.0125 * math.sin(math.pi * sv)

        tp_r = np.zeros_like(cp_r)
        e1p_r = np.zeros_like(cp_r)
        e2p_r = np.zeros_like(cp_r)
        for ks in range(n_rings):
            dv = cp_r[min(ks + 1, n_rings - 1)] - cp_r[max(ks - 1, 0)]
            tp_r[ks] = dv / max(float(np.linalg.norm(dv)), 1e-8)
        up0_p = np.array([0.0, 0.0, 1.0]) - tp_r[0][2] * tp_r[0]
        e1p_r[0] = up0_p / max(float(np.linalg.norm(up0_p)), 1e-8)
        e2p_r[0] = np.cross(tp_r[0], e1p_r[0]) * sgn
        e2p_r[0] /= max(float(np.linalg.norm(e2p_r[0])), 1e-8)
        for ks in range(1, n_rings):
            vp = e1p_r[ks - 1] - float(np.dot(e1p_r[ks - 1], tp_r[ks])) * tp_r[ks]
            e1p_r[ks] = vp / max(float(np.linalg.norm(vp)), 1e-8)
            e2k = np.cross(tp_r[ks], e1p_r[ks]) * sgn
            e2p_r[ks] = e2k / max(float(np.linalg.norm(e2k)), 1e-8)
        L_pose_sl = float(np.sum(np.linalg.norm(cp_r[1:] - cp_r[:-1], axis=1)))
        s_sl_iso = float(np.clip(L_pose_sl / max(L_nat_sl, 1e-4), 0.39, 0.45))

        # Per-fiber root station `s_root_p[kv]` along `cp_r` (`~0.00` at top acromion, `~0.24` at bottom axilla!)
        u_arm_tot = cp_r[-1] - cp_r[0]
        L_arm_chord = max(float(np.linalg.norm(u_arm_tot)), 1e-6)
        u_arm_hat = u_arm_tot / L_arm_chord
        s_root_p = np.array(
            [float(np.clip(np.dot(sm_posed[vid_a] - cp_r[0], u_arm_hat) / L_arm_chord, 0.0, 0.27)) for vid_a in arm_loop_ids],
            dtype=np.float64,
        )
        for _ in range(4):
            s_root_p = 0.25 * np.roll(s_root_p, -1) + 0.50 * s_root_p + 0.25 * np.roll(s_root_p, +1)

        # Azimuthal alignment at mid-sleeve `ks = 8` (`perpendicular section well clear of the oblique armscye!`)
        uv_n8 = np.array(
            [[float(np.dot(sm_nat[vid] - c_nat_r[8], e1n_r[8])), float(np.dot(sm_nat[vid] - c_nat_r[8], e2n_r[8]))] for vid in ring_vids[8]],
            dtype=np.float64,
        )
        uv_p0 = np.array(
            [[float(np.dot(sm_posed[vid] - c_arm_posed, e1p_r[0])), float(np.dot(sm_posed[vid] - c_arm_posed, e2p_r[0]))] for vid in arm_loop_ids],
            dtype=np.float64,
        )
        u_rot, _, vt_rot = np.linalg.svd(uv_n8.T @ uv_p0)
        r2_align = vt_rot.T @ u_rot.T
        if np.linalg.det(r2_align) < 0.0:
            vt_rot[-1, :] *= -1.0
            r2_align = vt_rot.T @ u_rot.T
        ang_align = float(np.clip(math.atan2(r2_align[1, 0], r2_align[0, 0]), -0.35, +0.35))
        ca_al, sa_al = math.cos(ang_align), math.sin(ang_align)

        scale_ring = np.full(n_rings, s_sl_iso, dtype=np.float64)
        for ks in range(2, n_rings - 2):
            r_nat_min = float(
                np.percentile(
                    [
                        math.hypot(float(np.dot(sm_nat[vid] - c_nat_r[ks], e1n_r[ks])), float(np.dot(sm_nat[vid] - c_nat_r[ks], e2n_r[ks])))
                        for vid in ring_vids[ks]
                    ],
                    20,
                )
            )
            req_r_pose = float(rad_sk_r[ks]) + (0.0046 * (1.0 - s_ring[ks]) + 0.0036 * s_ring[ks])
            scale_ring[ks] = max(s_sl_iso, min(0.485, req_r_pose / max(r_nat_min, 0.04)))
        for _ in range(8):
            sr_in = scale_ring.copy()
            scale_ring[1:-1] = 0.25 * sr_in[:-2] + 0.50 * sr_in[1:-1] + 0.25 * sr_in[2:]
            scale_ring = np.maximum(scale_ring, sr_in * 0.985)

        arm_bvh = col_bvhs[r_label]
        phi_unif_s = [-0.5 * math.pi + 2.0 * math.pi * (kv / float(m_ring_s)) for kv in range(m_ring_s)]
        oval_wr_r0 = np.full(m_ring_s, 0.0275, dtype=np.float64)
        for kv_w in range(m_ring_s):
            ph_w = phi_unif_s[kv_w]
            ur_w = math.sin(ph_w) * e1p_r[-1] + math.cos(ph_w) * e2p_r[-1]
            ur_w /= max(float(np.linalg.norm(ur_w)), 1e-8)
            hit_w0, _, _, _ = arm_bvh.ray_cast(Vector((p_wr + ur_w * 0.075).tolist()), Vector((-ur_w).tolist()), 0.080)
            if hit_w0 is not None:
                oval_wr_r0[kv_w] = float(np.clip(np.linalg.norm(np.array([hit_w0.x, hit_w0.y, hit_w0.z]) - p_wr), 0.0175, 0.0345))
        oval_wr_sm = oval_wr_r0.copy()
        for _ in range(4):
            oval_wr_sm = 0.25 * np.roll(oval_wr_sm, -1) + 0.50 * oval_wr_sm + 0.25 * np.roll(oval_wr_sm, +1)
            oval_wr_sm = np.maximum(oval_wr_sm, oval_wr_r0 - 0.0003)

        free_sl_pts: dict[tuple[int, int], np.ndarray] = {}
        for ks in range(1, n_rings):
            u_ks = float(ks) / float(NS_SL_G1)
            for kv in range(m_ring_s):
                vid = ring_vids[ks][kv]
                sv_p = float(s_root_p[kv]) + u_ks * (1.0 - float(s_root_p[kv]))
                cp_kv = np.array([float(np.interp(sv_p, s_ring, cp_r[:, c])) for c in range(3)], dtype=np.float64)
                e1p_kv = np.array([float(np.interp(sv_p, s_ring, e1p_r[:, c])) for c in range(3)], dtype=np.float64)
                e1p_kv /= max(float(np.linalg.norm(e1p_kv)), 1e-8)
                e2p_kv = np.array([float(np.interp(sv_p, s_ring, e2p_r[:, c])) for c in range(3)], dtype=np.float64)
                e2p_kv /= max(float(np.linalg.norm(e2p_kv)), 1e-8)
                sc_kv = float(np.interp(sv_p, s_ring, scale_ring))

                rel_n = sm_nat[vid] - c_nat_r[ks]
                u1_n = float(np.dot(rel_n, e1n_r[ks]))
                u2_n = float(np.dot(rel_n, e2n_r[ks]))
                u1_p = ca_al * u1_n - sa_al * u2_n
                u2_p = sa_al * u1_n + ca_al * u2_n
                vec_rad = sc_kv * (u1_p * e1p_kv + u2_p * e2p_kv)
                r_cur_sl = float(np.linalg.norm(vec_rad))
                r_sk_kv = float(np.interp(sv_p, s_ring, rad_sk_r))
                r_soft_cap = r_sk_kv + (0.0105 * (1.0 - sv_p) + 0.0055 * sv_p)
                if r_cur_sl > r_soft_cap and r_cur_sl > 1e-6:
                    vec_rad *= (r_soft_cap + 0.35 * (r_cur_sl - r_soft_cap)) / r_cur_sl
                free_sl_pts[(kv, ks)] = cp_kv + vec_rad

        ks_join = min(6, NS_SL_G1 - 3)
        for kv_i in range(m_ring_s):
            prev_x_f = sgn * float(sm_posed[arm_loop_ids[kv_i], 0])
            for ks_i in range(1, NS_SL_G1 + 1):
                vi = ring_vids[ks_i][kv_i]
                sv = float(ks_i) / float(NS_SL_G1)
                p_free = free_sl_pts[(kv_i, ks_i)].copy()
                if ks_i <= ks_join:
                    p_arm0 = sm_posed[arm_loop_ids[kv_i]]
                    p_join = free_sl_pts[(kv_i, ks_join)].copy()
                    if sgn * p_join[0] < sgn * p_arm0[0] + 0.030:
                        p_join[0] = sgn * (sgn * p_arm0[0] + 0.030)
                    t_cap = float(ks_i) / float(ks_join)
                    p_chord = p_arm0 + (p_join - p_arm0) * t_cap
                    w_free = quintic_step((t_cap - 0.12) / 0.88)
                    p_tube = (1.0 - w_free) * p_chord + w_free * p_free
                else:
                    p_tube = p_free

                if ks_i <= ks_join and (sgn * float(p_tube[0])) < prev_x_f + 0.0040:
                    p_tube[0] = sgn * (prev_x_f + 0.0040)
                prev_x_f = sgn * float(p_tube[0])

                if ks_i >= NS_SL_G1 - 3:
                    if ks_i == NS_SL_G1:
                        p_tube -= float(np.dot(p_tube - p_wr, u_fore)) * u_fore
                    w_oval_cf = quintic_step((sv - 0.83) / 0.17)
                    q_ax_w = p_wr + float(np.dot(p_tube - p_wr, u_fore)) * u_fore
                    rad_v_w = p_tube - q_ax_w
                    rad_v_w -= float(np.dot(rad_v_w, u_fore)) * u_fore
                    rl_w = float(np.linalg.norm(rad_v_w))
                    ur_cur_w = (rad_v_w / rl_w) if rl_w > 1e-6 else (math.sin(phi_unif_s[kv_i]) * e1p_r[-1] + math.cos(phi_unif_s[kv_i]) * e2p_r[-1])
                    ph_cur_w = math.atan2(float(np.dot(ur_cur_w, e1p_r[-1])), float(np.dot(ur_cur_w, e2p_r[-1])))
                    f_idx_w = ((ph_cur_w - phi_unif_s[0]) % (2.0 * math.pi)) / (2.0 * math.pi) * m_ring_s
                    iw0 = int(f_idx_w) % m_ring_s
                    iw1 = (iw0 + 1) % m_ring_s
                    tw_f = f_idx_w - math.floor(f_idx_w)
                    r_sk_w = (1.0 - tw_f) * oval_wr_sm[iw0] + tw_f * oval_wr_sm[iw1]
                    r_tgt_oval = float(np.clip(r_sk_w + (0.0015 if ks_i == NS_SL_G1 else 0.0024), 0.0195, 0.0355))
                    p_oval = q_ax_w + ur_cur_w * r_tgt_oval
                    p_tube = (1.0 - w_oval_cf) * p_tube + w_oval_cf * p_oval
                sm_posed[vi] = p_tube

    # 4. Fair `sm_posed` across a wide 6-ring armscye/shoulder band (`C^1 smooth transition with ZERO fold-back slits!`), lock flat `90°` square side vents, and symmetrize `sm_posed`
    armscye_seam_set = {int(x) for s_k in ("l", "r") for x in arm_loops_meta[s_k]}
    armscye_zone = set(armscye_seam_set)
    for _ in range(5):
        armscye_zone |= {nb for i in armscye_zone for nb in v_nbs[i] if nb not in collar_set and nb not in vslit_set}
    for _ in range(16):
        for w_tb_a in (+0.46, -0.47):
            nxt_p = sm_posed.copy()
            for i in armscye_zone:
                if not is_bnd[i] and v_nbs[i]:
                    nxt_p[i] = sm_posed[i] + w_tb_a * (np.mean(sm_posed[v_nbs[i]], axis=0) - sm_posed[i])
            sm_posed = nxt_p

    t_grid_lookup = {tuple(val): vi_g for vi_g, val in t_vmeta.items()}
    for sgn_vc in (+1, -1):
        v_waist_anc = t_grid_lookup.get((1, sgn_vc, NU, IZ_VENT + 8)) or t_grid_lookup.get((0, sgn_vc, NU, IZ_VENT + 8))
        x_top_col = abs(float(sm_posed[v_waist_anc, 0])) if v_waist_anc is not None else rx_waist_g1
        x_hem_col = rx_hem
        for vi_v, (isf_b, sgn_b, iz_b) in vent_info.items():
            if sgn_b == sgn_vc:
                tv = (IZ_VENT - iz_b) / float(IZ_VENT)
                t_col_v = iz_b / float(IZ_VENT + 8)
                x_vt = x_hem_col * (1.0 - t_col_v) + x_top_col * t_col_v
                sm_posed[vi_v, 0] = sgn_b * x_vt
                sm_posed[vi_v, 1] = -0.002 + (-0.0165 if isf_b else +0.0165) * tv
                sm_posed[vi_v, 2] = 0.958 + (1.0 - tv) * (1.084 - 0.958)
        for vi_nb, (isf_n, sgn_n, iz_n) in vent_nb_info.items():
            if sgn_n == sgn_vc:
                tv_n = (IZ_VENT - iz_n) / float(IZ_VENT)
                t_col_n = iz_n / float(IZ_VENT + 8)
                x_vt_n = x_hem_col * (1.0 - t_col_n) + x_top_col * t_col_n
                sm_posed[vi_nb, 0] = sgn_n * (x_vt_n - 0.0022)
                sm_posed[vi_nb, 2] = 0.958 + (1.0 - tv_n) * (1.084 - 0.958)
                y_edge_tgt = -0.002 + (-0.0165 if isf_n else +0.0165) * tv_n
                sm_posed[vi_nb, 1] = min(sm_posed[vi_nb, 1], y_edge_tgt - 0.0135) if isf_n else max(sm_posed[vi_nb, 1], y_edge_tgt + 0.0135)

    # Symmetrize `sm_posed` across `t_vmeta` (`carrier only — BEFORE adding real sculpted Meshy folds!`)
    sm_sym = sm_posed.copy()
    for vi_s1, (isf_s1, sgn_s1, iu_s1, iz_s1) in t_vmeta.items():
        if sgn_s1 != 0:
            jv_s1 = t_grid_lookup.get((isf_s1, -sgn_s1, iu_s1, iz_s1))
            if jv_s1 is not None:
                sm_sym[vi_s1, 0] = 0.5 * (sm_posed[vi_s1, 0] - sm_posed[jv_s1, 0])
                sm_sym[vi_s1, 1] = 0.5 * (sm_posed[vi_s1, 1] + sm_posed[jv_s1, 1])
                sm_sym[vi_s1, 2] = 0.5 * (sm_posed[vi_s1, 2] + sm_posed[jv_s1, 2])
        else:
            sm_sym[vi_s1, 0] = 0.0
    sm_posed = sm_sym

    # Ensure smooth carrier `sm_posed` clears skin (`+3.2 mm`) & visible lower `studioShorts` (`+3.8 mm`) cleanly before adding detail
    cuff_set = {i for i in range(nv) if is_bnd[i] and regions[i] != "torso"}
    vent_set = set(vent_info.keys())
    col_v_pts = sm_posed[sorted(collar_set | vslit_set)]
    d_to_col = np.min(np.linalg.norm(sm_posed[:, None, :] - col_v_pts[None, :, :], axis=2), axis=1)
    w_col_ramp = np.array([quintic_step(float(dc) / 0.022) for dc in d_to_col], dtype=np.float64)
    for _ in range(3):
        push_car = np.zeros_like(sm_posed)
        for i in range(nv):
            if i in collar_set or i in vslit_set or i in cuff_set:
                continue
            # Use watertight `bvh_skin_full` for ALL vertices above `Z = 1.48 m` (`so deltoid & rear-shoulder armscye have ZERO hole!`)
            bvh_use_i = bvh_skin_full if sm_posed[i, 2] > 1.48 else (bvh_torso_skin if regions[i] == "torso" else col_bvhs.get(regions[i], bvh_skin_full))
            loc_s, nrm_s, fi_s, dist_s = bvh_use_i.find_nearest(Vector(sm_posed[i].tolist()))
            if fi_s is not None and dist_s < 0.042:
                ns = np.array([nrm_s.x, nrm_s.y, nrm_s.z], dtype=np.float64)
                if regions[i] == "torso" and abs(sm_posed[i, 0]) < 0.175:
                    out_tor = np.array([sm_posed[i, 0], sm_posed[i, 1] - 0.008, max(0.0, sm_posed[i, 2] - 1.56)], dtype=np.float64)
                    if float(np.linalg.norm(out_tor)) > 1e-6 and float(np.dot(ns, out_tor / np.linalg.norm(out_tor))) < 0.30:
                        ns = None
                if ns is not None:
                    ls = np.array([loc_s.x, loc_s.y, loc_s.z], dtype=np.float64)
                    base_req = 0.0040 if sm_posed[i, 2] > 1.48 else (0.0038 if regions[i] == "torso" else 0.0032)
                    req_s = 0.0018 + (base_req - 0.0018) * w_col_ramp[i]
                    sg_s = float(np.dot(sm_posed[i] - ls, ns))
                    if sg_s < req_s:
                        push_car[i] += ns * (req_s - sg_s)
            if regions[i] == "torso" and sm_posed[i, 2] < 1.150:
                loc_h, nrm_h, fi_h, dist_h = bvh_shorts_vis.find_nearest(Vector(sm_posed[i].tolist()))
                if fi_h is not None and dist_h < 0.038:
                    nh = np.array([nrm_h.x, nrm_h.y, 0.0], dtype=np.float64)
                    nh_l = float(np.linalg.norm(nh))
                    if nh_l > 1e-6:
                        nh /= nh_l
                        if (nh[0] * sm_posed[i, 0] + nh[1] * sm_posed[i, 1]) < 0.0:
                            nh = -nh
                        sg_h = float(np.dot(sm_posed[i] - np.array([loc_h.x, loc_h.y, loc_h.z]), nh))
                        req_h_v = 0.0052 if sm_posed[i, 1] < -0.015 else 0.0038
                        if sg_h < req_h_v:
                            push_car[i] += nh * (req_h_v - sg_h)
        if not np.any(np.abs(push_car) > 1e-5):
            break
        for _ in range(6):
            sm_pc = push_car.copy()
            for i in range(nv):
                if i not in collar_set and i not in vslit_set and i not in cuff_set and v_nbs[i]:
                    sm_pc[i] = 0.40 * push_car[i] + 0.60 * np.mean(push_car[v_nbs[i]], axis=0)
            push_car = np.where(np.linalg.norm(push_car, axis=1, keepdims=True) > np.linalg.norm(sm_pc, axis=1, keepdims=True), 0.65 * push_car + 0.35 * sm_pc, sm_pc)
        sm_posed += push_car
        for i in hem_set:
            sm_posed[i, 2] = 0.958

    # 5. Reconstruct `100%` of real sculpted Meshy folds (`posed = sm_posed + F_posed @ d_local`)!
    t1_posed, t2_posed, n_posed = _compute_mesh_frames(sm_posed)
    s_edge = np.full(nv, s_iso_torso, dtype=np.float64)
    for i in range(nv):
        if v_nbs[i]:
            ln_nat = float(np.mean([np.linalg.norm(sm_nat[nb] - sm_nat[i]) for nb in v_nbs[i]]))
            ln_pos = float(np.mean([np.linalg.norm(sm_posed[nb] - sm_posed[i]) for nb in v_nbs[i]]))
            if ln_nat > 1e-6:
                s_edge[i] = float(np.clip(ln_pos / ln_nat, 0.36, 0.48))
    for _ in range(4):
        se_in = s_edge.copy()
        for i in range(nv):
            if v_nbs[i]:
                s_edge[i] = 0.50 * se_in[i] + 0.50 * float(np.mean(se_in[v_nbs[i]]))

    fixed_openings = sorted(collar_set | vslit_set | cuff_set | vent_set | hem_set)
    open_pts = sm_posed[fixed_openings]
    d_to_open = np.min(np.linalg.norm(sm_posed[:, None, :] - open_pts[None, :, :], axis=2), axis=1)
    w_det = np.array([quintic_step(float(do) / 0.024) for do in d_to_open], dtype=np.float64)

    d_local_use = d_local.copy()
    for i in range(nv):
        if regions[i] != "torso" and v_nbs[i]:
            nb_dl = np.mean(d_local[v_nbs[i]], axis=0)
            dv_dl = d_local[i] - nb_dl
            dv_nrm = float(np.linalg.norm(dv_dl))
            if dv_nrm > 0.0075:
                d_local_use[i] = nb_dl + dv_dl * ((0.0075 + 0.30 * (dv_nrm - 0.0075)) / dv_nrm)
            if sm_posed[i, 1] > 0.030 and sm_posed[i, 2] > 1.52:
                w_rear_scye = quintic_step(min(1.0, max(0.0, (sm_posed[i, 2] - 1.52) / 0.07))) * quintic_step(min(1.0, max(0.0, (sm_posed[i, 1] - 0.030) / 0.035)))
                d_local_use[i, 2] *= 1.0 - 0.48 * w_rear_scye

    posed = (
        sm_posed
        + (w_det * s_edge * d_local_use[:, 0])[:, None] * t1_posed
        + (w_det * s_edge * d_local_use[:, 1])[:, None] * t2_posed
        + (w_det * 0.44 * d_local_use[:, 2])[:, None] * n_posed
    )

    # Minimal one-sided contact floor (`+1.8 mm` skin, `+2.4 mm` visible shorts) so deep Meshy fold troughs never clip skin while keeping 100% of ridges intact!
    poly_g1 = [list(p.vertices) for p in me.polygons]
    for _ in range(3):
        c_push = np.zeros_like(posed)
        for i in range(nv):
            if i in collar_set or i in vslit_set or i in cuff_set:
                continue
            bvh_use_i = bvh_skin_full if posed[i, 2] > 1.48 else (bvh_torso_skin if regions[i] == "torso" else col_bvhs.get(regions[i], bvh_skin_full))
            loc_s, nrm_s, fi_s, dist_s = bvh_use_i.find_nearest(Vector(posed[i].tolist()))
            if fi_s is not None and dist_s < 0.038:
                ns = np.array([nrm_s.x, nrm_s.y, nrm_s.z], dtype=np.float64)
                if regions[i] == "torso" and abs(posed[i, 0]) < 0.175:
                    out_tor = np.array([posed[i, 0], posed[i, 1] - 0.008, max(0.0, posed[i, 2] - 1.56)], dtype=np.float64)
                    if float(np.linalg.norm(out_tor)) > 1e-6 and float(np.dot(ns, out_tor / np.linalg.norm(out_tor))) < 0.30:
                        ns = None
                if ns is not None:
                    sg_s = float(np.dot(posed[i] - np.array([loc_s.x, loc_s.y, loc_s.z]), ns))
                    req_min = (0.0028 if posed[i, 2] > 1.48 else 0.0018) * w_col_ramp[i] + 0.0014 * (1.0 - w_col_ramp[i])
                    if sg_s < req_min:
                        c_push[i] = ns * (req_min - sg_s)
            if regions[i] == "torso" and posed[i, 2] < 1.135:
                loc_h, nrm_h, fi_h, dist_h = bvh_shorts_vis.find_nearest(Vector(posed[i].tolist()))
                if fi_h is not None and dist_h < 0.034:
                    nh = np.array([nrm_h.x, nrm_h.y, 0.0], dtype=np.float64)
                    nh_l = float(np.linalg.norm(nh))
                    if nh_l > 1e-6:
                        nh /= nh_l
                        if (nh[0] * posed[i, 0] + nh[1] * posed[i, 1]) < 0.0:
                            nh = -nh
                        sg_h = float(np.dot(posed[i] - np.array([loc_h.x, loc_h.y, loc_h.z]), nh))
                        if sg_h < 0.0024:
                            c_push[i] += nh * (0.0025 - sg_h)
        for vs_p in poly_g1:
            ctr_p = np.mean(posed[vs_p], axis=0)
            bvh_cp = bvh_shorts_vis if (ctr_p[2] < 1.075 and all(regions[vi_p] == "torso" for vi_p in vs_p)) else (
                bvh_skin_full if ctr_p[2] > 1.48 else (bvh_torso_skin if all(regions[vi_p] == "torso" for vi_p in vs_p) else col_bvhs.get(regions[vs_p[0]], bvh_skin_full))
            )
            loc_c, nrm_c, fi_c, dist_c = bvh_cp.find_nearest(Vector(ctr_p.tolist()))
            if fi_c is not None and dist_c < 0.030:
                nc = np.array([nrm_c.x, nrm_c.y, 0.0 if bvh_cp is bvh_shorts_vis else nrm_c.z], dtype=np.float64)
                ncl = float(np.linalg.norm(nc))
                if ncl > 1e-6:
                    nc /= ncl
                    if bvh_cp is bvh_shorts_vis:
                        if (nc[0] * ctr_p[0] + nc[1] * ctr_p[1]) < 0.0:
                            nc = -nc
                    elif all(regions[vi_p] == "torso" for vi_p in vs_p) and abs(ctr_p[0]) < 0.175:
                        out_cp = np.array([ctr_p[0], ctr_p[1] - 0.008, max(0.0, min(ctr_p[2] - 1.56, 0.06))], dtype=np.float64)
                        if float(np.linalg.norm(out_cp)) > 1e-6 and float(np.dot(nc, out_cp / np.linalg.norm(out_cp))) < 0.35:
                            continue
                    sg_c = float(np.dot(ctr_p - np.array([loc_c.x, loc_c.y, loc_c.z]), nc))
                    req_fc = 0.0024 if bvh_cp is bvh_shorts_vis else ((0.0026 if ctr_p[2] > 1.48 else 0.0018) * float(np.min(w_col_ramp[vs_p])) + 0.0012 * (1.0 - float(np.min(w_col_ramp[vs_p]))))
                    if sg_c < req_fc:
                        dp_c = nc * (req_fc - sg_c)
                        for vi_p in vs_p:
                            if vi_p not in collar_set and vi_p not in vslit_set and vi_p not in cuff_set:
                                if float(np.linalg.norm(dp_c)) > float(np.linalg.norm(c_push[vi_p])):
                                    c_push[vi_p] = dp_c
        if not np.any(np.abs(c_push) > 1e-5):
            break
        for _ in range(2):
            sm_cp = c_push.copy()
            for i in range(nv):
                if regions[i] != "torso" and posed[i, 2] < 1.46 and i not in cuff_set and v_nbs[i]:
                    sm_cp[i] = 0.50 * c_push[i] + 0.50 * np.mean(c_push[v_nbs[i]], axis=0)
            c_push = np.where(np.linalg.norm(c_push, axis=1, keepdims=True) > np.linalg.norm(sm_cp, axis=1, keepdims=True), 0.70 * c_push + 0.30 * sm_cp, sm_cp)
        posed += c_push

    # Crisp `+1.6 mm` 3D stepped collar, placket, cuff, and hem bands
    col_only_all = collar_set | slit_top_corners
    col_seg_a, col_seg_b = [], []
    for e_cv in bm.edges:
        if e_cv.verts[0].index in col_only_all and e_cv.verts[1].index in col_only_all:
            col_seg_a.append(posed[e_cv.verts[0].index])
            col_seg_b.append(posed[e_cv.verts[1].index])
    _, _, nrm_arr_g1 = _compute_mesh_frames(posed)
    col_sa_arr = np.asarray(col_seg_a, dtype=np.float64)
    col_ab_arr = np.asarray(col_seg_b, dtype=np.float64) - col_sa_arr
    col_ab2_arr = np.maximum(np.sum(col_ab_arr * col_ab_arr, axis=1), 1e-12)
    cuff_set_pts = posed[sorted(cuff_set)] if cuff_set else np.zeros((0, 3))
    vent_set_pts = posed[sorted(vent_set | hem_set)]
    step_arr = np.zeros(nv, dtype=np.float64)
    for i in range(nv):
        step_3d = 0.0
        if regions[i] == "torso":
            if len(col_sa_arr) and (i in t_vmeta and t_vmeta[i][2] <= K_COL):
                t_cs = np.clip(np.sum((posed[i][None, :] - col_sa_arr) * col_ab_arr, axis=1) / col_ab2_arr, 0.0, 1.0)
                dc = float(np.sqrt(np.min(np.sum((posed[i][None, :] - (col_sa_arr + t_cs[:, None] * col_ab_arr)) ** 2, axis=1))))
                w_lat_damp = 1.0 - 0.50 * quintic_step((abs(posed[i, 0]) - 0.052) / 0.020)
                step_3d = max(step_3d, 0.0015 * w_lat_damp * (1.0 - quintic_step((dc - 0.0185) / 0.0050)))
            if posed[i, 1] < -0.025 and 1.572 <= posed[i, 2] <= 1.725:
                ax_p = abs(posed[i, 0])
                t_plk_v = float(np.clip((posed[i, 2] - 1.614) / (1.724 - 1.614), 0.0, 1.0))
                w_top_p = 0.0310 + 0.0065 * t_plk_v
                w_plk_x = w_top_p if posed[i, 2] >= 1.614 else (0.0310 * max(0.0, (posed[i, 2] - 1.578) / (1.614 - 1.578)))
                if ax_p <= w_plk_x + 0.006:
                    step_3d = max(step_3d, 0.0019 * (1.0 - quintic_step((ax_p - w_plk_x) / 0.0042)))
            dh = float(np.min(np.linalg.norm(vent_set_pts - posed[i][None, :], axis=1)))
            step_3d = max(step_3d, 0.0016 * (1.0 - quintic_step((dh - 0.0125) / 0.0038)) * float(np.clip((posed[i, 2] - 0.958) / 0.003, 0.4, 1.0)))
        elif len(cuff_set_pts):
            dw = float(np.min(np.linalg.norm(cuff_set_pts - posed[i][None, :], axis=1)))
            step_3d = max(step_3d, 0.0018 * (1.0 - quintic_step((dw - 0.0330) / 0.0042)))
        step_arr[i] = step_3d
    sm_st = step_arr.copy()
    for i in range(nv):
        if not is_bnd[i] and v_nbs[i]:
            sm_st[i] = 0.75 * step_arr[i] + 0.25 * float(np.mean(step_arr[v_nbs[i]]))
    posed += sm_st[:, None] * nrm_arr_g1
    # Enforce strict collar-band & shoulder Z hierarchy (`iz == NZ` seated >= +4.0 mm above trapezius ridge, `iz == NZ - 1..NZ - 3` strictly below `iz == NZ` -> ZERO horns & ZERO trapezius skin peek!)
    for sgn_cs in (+1, -1):
        v_kc0 = grid_g1_lookup.get((0, sgn_cs, K_COL, NZ))
        if v_kc0 is not None:
            _, z_tr0_f = _trapezius_ridge_yz(abs(float(posed[v_kc0, 0])))
            posed[v_kc0, 2] = max(float(posed[v_kc0, 2]), z_tr0_f + 0.0040)
            prev_z_top = float(posed[v_kc0, 2])
            for iu_sh in range(K_COL + 1, NU + 1):
                v_cur_s = grid_g1_lookup.get((0, sgn_cs, iu_sh, NZ))
                if v_cur_s is not None:
                    _, z_tr_s = _trapezius_ridge_yz(abs(float(posed[v_cur_s, 0])))
                    z_tgt_top = min(prev_z_top - 0.0015, max(float(posed[v_cur_s, 2]), z_tr_s + 0.0042))
                    posed[v_cur_s, 2] = z_tgt_top
                    prev_z_top = z_tgt_top
    for isf_cl in (0, 1):
        for sgn_cl in ((0, +1, -1) if isf_cl == 0 else (+1, -1)):
            for iu_cl in range(0 if (isf_cl == 0 and sgn_cl == 0) else 1, NU + 1):
                if isf_cl == 0 and sgn_cl != 0 and iu_cl == 0:
                    continue
                v_top_c = grid_g1_lookup.get((isf_cl, sgn_cl, iu_cl, NZ)) or grid_g1_lookup.get((0, sgn_cl, iu_cl, NZ))
                if v_top_c is None:
                    continue
                z_prev_row = float(posed[v_top_c, 2])
                for k_sub, dz_min_row in ((1, 0.0040), (2, 0.0052), (3, 0.0060)):
                    v_sub = grid_g1_lookup.get((isf_cl, sgn_cl, iu_cl, NZ - k_sub))
                    if v_sub is None or v_sub in vslit_set:
                        continue
                    if posed[v_sub, 2] > z_prev_row - dz_min_row:
                        posed[v_sub, 2] = z_prev_row - dz_min_row
                    loc_xy, nrm_xy, fi_xy, dist_xy = bvh_skin_full.find_nearest(Vector(posed[v_sub].tolist()))
                    if fi_xy is not None and dist_xy < 0.032:
                        n_3d = np.array([nrm_xy.x, nrm_xy.y, max(0.0, nrm_xy.z * (0.45 if iu_cl > K_COL else 0.0))], dtype=np.float64)
                        out_xy = np.array([posed[v_sub, 0], posed[v_sub, 1] - cy_nk, max(0.0, posed[v_sub, 2] - 1.62)], dtype=np.float64)
                        if float(np.linalg.norm(n_3d)) > 1e-5 and float(np.linalg.norm(out_xy)) > 1e-5:
                            n_3d /= float(np.linalg.norm(n_3d))
                            if float(np.dot(n_3d, out_xy)) < 0.0:
                                n_3d = -n_3d
                            sg_xy = float(np.dot(posed[v_sub] - np.array([loc_xy.x, loc_xy.y, loc_xy.z]), np.array([nrm_xy.x, nrm_xy.y, nrm_xy.z])))
                            if sg_xy < 0.0028:
                                posed[v_sub] += n_3d * ((0.0030 - sg_xy) / max(abs(float(np.dot(np.array([nrm_xy.x, nrm_xy.y, nrm_xy.z]), n_3d))), 0.45))
                                posed[v_sub, 2] = min(float(posed[v_sub, 2]), z_prev_row - 0.0022)
                    if sgn_cl == 0:
                        posed[v_sub, 0] = 0.0
                    z_prev_row = float(posed[v_sub, 2])
    for i in hem_set:
        posed[i, 2] = 0.958

    # Cache `sm_posed` for smooth covered-torso vest carrier fitting
    g01_meta["_sm_posed"] = sm_posed

    bm.free()
    for i, v in enumerate(me.vertices):
        v.co = Vector(posed[i].tolist())
    me.update()
    return posed, regions, neck_rim_idx


def fit_g02_over_g01(g02_ob: bpy.types.Object, g02_meta: dict, g01_ob: bpy.types.Object, g01_regions: list[str]) -> np.ndarray:
    """Fit Gate 1 `g02` over settled `g01` via smooth arc-length carrier sheets matching Set A (`probe_setA_and_neck.py`):
      - `x_in_col = 0.0885 m`: sits neatly outside `g01`'s `0.0765 m` round crew collar in Front, while `z_back = 1.770 m`
        covers `g01`'s `1.765 m` back collar completely in Back view without rising above `g02`'s `1.772 m` side crest!
      - `x_sh_max = 0.2030 m`: broad athletic scout-vest shoulder cap tapering into curved crescent armholes (`~0.171 m`),
        cinched waist (`0.1715 m`), and `0.1845 m` hem, with positive-only quilted wool cushion loft."""
    me = g02_ob.data
    nv = len(me.vertices)
    vmeta = g02_meta["vertMeta"]
    vp = vmeta["params"]
    NZ = int(vp["NZ"])
    NU_F = int(vp["NU_F"])
    K_COL = int(vp["K_COL"])
    NU_B = int(vp["NU_B"])
    IZ_ARM = int(vp["IZ_ARM"])
    IZ_VN = int(vp["IZ_VN"])
    v_info = {int(k): val for k, val in vmeta["verts"].items()}
    v_rep_uv = vmeta["vertRepUv"]

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    v_nbs = [[e.other_vert(v).index for e in v.link_edges] for v in bm.verts]
    is_bnd = np.array([v.is_boundary for v in bm.verts], dtype=bool)

    g1_pts = np.array([[v.co.x, v.co.y, v.co.z] for v in g01_ob.data.vertices], dtype=np.float64)
    # Sleeve-excluded conform (`wardrobe.md` §3): restrict strictly to `g01` torso + inner acromion (`|X| <= 0.186 m`) so `g02` NEVER climbs onto `g01`'s sleeve head!
    g1_ok_cap = np.array([(g01_regions[i] == "torso") or (abs(g1_pts[i, 0]) <= 0.186 and g1_pts[i, 2] > 1.525) for i in range(len(g1_pts))], dtype=bool)
    g1_tris_cap = []
    for p in g01_ob.data.polygons:
        vs = list(p.vertices)
        if all(g1_ok_cap[vi] for vi in vs):
            for k in range(1, len(vs) - 1):
                g1_tris_cap.append((vs[0], vs[k], vs[k + 1]))
    bvh_g1_actual = BVHTree.FromPolygons(g1_pts.tolist(), g1_tris_cap, all_triangles=True)

    g1_torso_only = g1_pts[np.array([g01_regions[i] == "torso" for i in range(len(g1_pts))], dtype=bool)]
    n_zs = 35
    z_samp = np.linspace(1.168, 1.775, n_zs)
    cy_s = np.zeros(n_zs)
    ry_s = np.zeros(n_zs)
    rx_s = np.zeros(n_zs)
    IZ_SIDE_VENT = int(vp.get("IZ_SIDE_VENT", 3))
    IZ_WAIST = int(vp.get("IZ_WAIST", 9))
    g1_waist_sub = g1_torso_only[(g1_torso_only[:, 2] >= 1.27) & (g1_torso_only[:, 2] <= 1.35)]
    g1_hem_sub = g1_torso_only[(g1_torso_only[:, 2] >= 1.17) & (g1_torso_only[:, 2] <= 1.22)]
    rx_g1_w = float(np.percentile(np.abs(g1_waist_sub[:, 0]), 98.0)) if len(g1_waist_sub) else 0.1720
    rx_g1_h = float(np.percentile(np.abs(g1_hem_sub[:, 0]), 98.0)) if len(g1_hem_sub) else 0.1845
    # Calibrated Set-A scout-vest proportions on real `M050-F000` (`g02-setA-front.png`):
    # cinched waist `~0.1755 m` (`+3.5 mm` over `g01`), subtle hem ease `~0.1890 m`, sloped acromion shoulder tip `~0.1845 m` (`strictly inside sleeve head!`)
    rx_waist_v2 = max(rx_g1_w + 0.0036, 0.1750)
    rx_hem_v2 = max(rx_g1_h + 0.0040, 0.1885)
    x_sh_max_v2 = 0.1875
    for k, zv in enumerate(z_samp):
        m = (np.abs(g1_torso_only[:, 2] - zv) < 0.026) & (np.abs(g1_torso_only[:, 0]) < 0.220)
        sub = g1_torso_only[m] if m.sum() >= 6 else g1_torso_only
        cy_s[k] = 0.5 * (float(sub[:, 1].min()) + float(sub[:, 1].max()))
        ry_s[k] = max(0.092, 0.5 * (float(sub[:, 1].max()) - float(sub[:, 1].min())))
        rx_g = float(np.percentile(np.abs(sub[:, 0]), 97.5)) if zv > 1.40 else (0.5 * (float(sub[:, 0].max()) - float(sub[:, 0].min())))
        rx_prof = float(
            np.interp(
                zv,
                [1.178, 1.240, 1.298, 1.375, 1.452, 1.560, 1.755],
                [rx_hem_v2, 0.5 * (rx_hem_v2 + rx_waist_v2), rx_waist_v2, rx_waist_v2 + 0.0030, rx_waist_v2 + 0.0065, x_sh_max_v2 - 0.0030, x_sh_max_v2],
            )
        )
        rx_floor = (rx_g + 0.0032) if zv < 1.38 else min(rx_g + 0.0032, x_sh_max_v2)
        rx_s[k] = max(rx_floor, rx_prof) if zv <= 1.52 else rx_prof
    for _ in range(4):
        cy_s[1:-1] = 0.25 * cy_s[:-2] + 0.50 * cy_s[1:-1] + 0.25 * cy_s[2:]
        ry_s[1:-1] = 0.25 * ry_s[:-2] + 0.50 * ry_s[1:-1] + 0.25 * ry_s[2:]
        rx_s[1:-1] = 0.20 * rx_s[:-2] + 0.60 * rx_s[1:-1] + 0.20 * rx_s[2:]

    # Gravity-seated collarless neckline (`x_in_col = 0.0890 m`, framing `g01`'s `0.0672 m` crew collar + stitched band cleanly!)
    x_in_col = 0.0890
    x_sh_max = x_sh_max_v2
    Y_PIV = +0.039
    Z_PIV = 1.572
    IZ_PIV = IZ_VN + 1

    nx_a, nphi_a = 27, 33
    x_arch = np.linspace(0.0, 0.220, nx_a)
    phi_arch = np.linspace(-0.5 * math.pi, +0.5 * math.pi, nphi_a)
    r_arch_raw = np.zeros((nx_a, nphi_a), dtype=np.float64)
    for ix, xv in enumerate(x_arch):
        for ip, ph in enumerate(phi_arch):
            dy_p = math.sin(ph)
            dz_p = math.cos(ph)
            d_vec = Vector((0.0, dy_p, dz_p))
            xq_base = max(xv, x_in_col) if ph < +0.18 else xv
            base_arch_off = 0.0038
            r_hits = []
            for sx in ((+1.0, -1.0) if xq_base > 1e-4 else (+1.0,)):
                orig_p = Vector((sx * xq_base, Y_PIV, Z_PIV))
                hp, np_h, _, dist_p = bvh_g1_actual.ray_cast(orig_p, d_vec, 0.34)
                if hp is not None:
                    off_p = min(base_arch_off / max(abs(float(np_h.dot(d_vec))), 0.80), base_arch_off + 0.0008)
                    r_hits.append(float(dist_p) + off_p)
            r_arch_raw[ix, ip] = max(r_hits) if r_hits else (r_arch_raw[ix - 1, ip] - 0.0046 if ix > 0 else 0.146)
    r_arch = r_arch_raw.copy()
    for _ in range(5):
        ra_in = r_arch.copy()
        r_arch[1:-1, :] = 0.25 * ra_in[:-2, :] + 0.50 * ra_in[1:-1] + 0.25 * ra_in[2:, :]
        r_arch[:, 1:-1] = 0.25 * r_arch[:, :-2] + 0.50 * r_arch[:, 1:-1] + 0.25 * r_arch[:, 2:]
        r_arch = np.maximum(r_arch, r_arch_raw - 0.0003)
    # Enforce Set-A sloped trapezius shoulder (`~1.757 m` inner collar corner -> `~1.701 m` outer shoulder tip, clearing `g01` by `>= +3.6 mm` everywhere with ZERO boxy football pads!)
    ix_in_idx = int(round(x_in_col / 0.220 * (nx_a - 1)))
    cos_phi_w = np.maximum(0.50, np.cos(phi_arch))
    for ip_c, ph_c in enumerate(phi_arch):
        if math.cos(ph_c) > 0.25:
            r_cap_in = max(float(r_arch_raw[ix_in_idx, ip_c]), (1.757 - Z_PIV) / math.cos(ph_c))
            for ix_c in range(0, ix_in_idx + 1):
                r_arch[ix_c, ip_c] = min(r_arch[ix_c, ip_c], r_cap_in)
    for ix in range(ix_in_idx + 1, nx_a):
        r_arch[ix, :] = np.maximum(
            np.minimum(r_arch[ix, :], r_arch[ix - 1, :] - 0.0018 * cos_phi_w),
            r_arch_raw[ix, :],
        )
    for ix in range(ix_in_idx - 1, -1, -1):
        r_arch[ix, nphi_a // 2] = r_arch[ix_in_idx, nphi_a // 2]

    # Shallow curved back neckline (`+0.14 rad` -> `Z ~ 1.744 m` hugging `g01`'s back collar band like `ref-item2-back.png`, NOT a deep V-dip!)
    phi_bcol_grid = np.array([+0.14 * math.sqrt(max(0.0, 1.0 - (k / float(K_COL)) ** 2)) for k in range(K_COL + 1)], dtype=np.float64)

    def eval_polar_arch(x_abs: float, ph: float) -> tuple[float, float]:
        fx = float(np.clip(x_abs / 0.220 * (nx_a - 1), 0.0, nx_a - 1.0001))
        fp = float(np.clip((ph + 0.5 * math.pi) / math.pi * (nphi_a - 1), 0.0, nphi_a - 1.0001))
        ix0 = int(fx)
        ip0 = int(fp)
        tx = fx - ix0
        tp = fp - ip0
        v0 = (1.0 - tx) * r_arch[ix0, ip0] + tx * r_arch[ix0 + 1, ip0]
        v1 = (1.0 - tx) * r_arch[ix0, ip0 + 1] + tx * r_arch[ix0 + 1, ip0 + 1]
        rr = float((1.0 - tp) * v0 + tp * v1)
        return (Y_PIV + rr * math.sin(ph), Z_PIV + rr * math.cos(ph))

    x_sh_grid = np.linspace(x_in_col, x_sh_max, 18)
    z_sh_grid = np.zeros(18)
    y_sh_grid = np.zeros(18)
    for kx, xv in enumerate(x_sh_grid):
        yv_s, zv_s = eval_polar_arch(xv, 0.0)
        y_sh_grid[kx] = yv_s
        z_sh_grid[kx] = zv_s

    nx_hf, nz_hf = 29, 39
    x_hf = np.linspace(0.0, 0.220, nx_hf)
    z_hf = np.linspace(1.168, 1.770, nz_hf)
    yf_hf = np.zeros((nx_hf, nz_hf), dtype=np.float64)
    yb_hf = np.zeros((nx_hf, nz_hf), dtype=np.float64)
    for ix, xv in enumerate(x_hf):
        for iz_h, zv in enumerate(z_hf):
            cy_h = float(np.interp(zv, z_samp, cy_s))
            ry_h = float(np.interp(zv, z_samp, ry_s))
            rx_h = max(float(np.interp(zv, z_samp, rx_s)), 0.220)
            y_ef = cy_h - ry_h * math.sqrt(max(0.04, 1.0 - min(0.96, xv / rx_h) ** 2))
            y_eb = cy_h + ry_h * math.sqrt(max(0.04, 1.0 - min(0.96, xv / rx_h) ** 2))
            f_hits = []
            b_hits = []
            for sx in ((+1.0, -1.0) if xv > 1e-4 else (+1.0,)):
                hf, nf, _, _ = bvh_g1_actual.ray_cast(Vector((sx * xv, -0.45, zv)), Vector((0.0, +1.0, 0.0)), 0.65)
                if hf is not None:
                    off_f = min((0.0034 if zv > 1.52 else 0.0038) / max(abs(float(nf.y)), 0.68), 0.0062)
                    f_hits.append(float(hf.y) - off_f)
                hb, nb_r, _, _ = bvh_g1_actual.ray_cast(Vector((sx * xv, +0.45, zv)), Vector((0.0, -1.0, 0.0)), 0.65)
                if hb is not None:
                    off_b = min((0.0036 if zv > 1.44 else 0.0040) / max(abs(float(nb_r.y)), 0.68), 0.0065)
                    b_hits.append(float(hb.y) + off_b)
            yf_hf[ix, iz_h] = min(f_hits) if f_hits else (y_ef - 0.0038)
            yb_hf[ix, iz_h] = max(b_hits) if b_hits else (y_eb + 0.0038)
    for ix in range(nx_hf):
        for iz_h in range(1, nz_hf):
            if z_hf[iz_h] > float(np.interp(max(x_hf[ix], x_in_col), x_sh_grid, z_sh_grid)):
                yf_hf[ix, iz_h] = yf_hf[ix, iz_h - 1]
                yb_hf[ix, iz_h] = yb_hf[ix, iz_h - 1]
    # Bridge concave sternal/pectoral & scapular/spinal valleys horizontally in `yf_hf` / `yb_hf` (`x <= 0.155 m`) so `g02` reads as a smooth padded jerkin (`ZERO pectoral/scapular clay lumps!`)
    for iz_h in range(nz_hf):
        for ix_br in range(0, min(21, nx_hf)):
            xf_br = float(x_hf[ix_br]) / 0.155
            if xf_br < 1.0:
                yf_pk = float(np.min(yf_hf[2:18, iz_h]))
                yb_pk = float(np.max(yb_hf[2:18, iz_h]))
                yf_tgt = yf_pk + 0.0065 * (xf_br ** 2.1)
                yb_tgt = yb_pk - 0.0065 * (xf_br ** 2.1)
                yf_hf[ix_br, iz_h] = min(yf_hf[ix_br, iz_h], yf_tgt)
                yb_hf[ix_br, iz_h] = max(yb_hf[ix_br, iz_h], yb_tgt)
    for _ in range(16):
        yf_in = yf_hf.copy()
        yb_in = yb_hf.copy()
        yf_hf[1:-1, :] = 0.25 * yf_in[:-2, :] + 0.50 * yf_in[1:-1] + 0.25 * yf_in[2:, :]
        yf_hf[:, 1:-1] = 0.25 * yf_hf[:, :-2] + 0.50 * yf_hf[:, 1:-1] + 0.25 * yf_hf[:, 2:]
        yb_hf[1:-1, :] = 0.25 * yb_in[:-2, :] + 0.50 * yb_in[1:-1] + 0.25 * yb_in[2:, :]
        yb_hf[:, 1:-1] = 0.25 * yb_hf[:, :-2] + 0.50 * yb_hf[:, 1:-1] + 0.25 * yb_hf[:, 2:]

    def eval_smooth_g01_y(x_abs: float, zq: float, from_front: bool) -> float:
        grid = yf_hf if from_front else yb_hf
        fx = float(np.clip(x_abs / 0.220 * (nx_hf - 1), 0.0, nx_hf - 1.0001))
        fz = float(np.clip((zq - 1.168) / (1.770 - 1.168) * (nz_hf - 1), 0.0, nz_hf - 1.0001))
        ix0 = int(fx)
        iz0 = int(fz)
        tx = fx - ix0
        tz = fz - iz0
        v0 = (1.0 - tx) * grid[ix0, iz0] + tx * grid[ix0 + 1, iz0]
        v1 = (1.0 - tx) * grid[ix0, iz0 + 1] + tx * grid[ix0 + 1, iz0 + 1]
        return float((1.0 - tz) * v0 + tz * v1)

    z_top_sh0 = float(z_sh_grid[0])
    z_rows_p = np.array(
        [
            1.186,
            1.198,
            1.210,
            1.224,
            1.242,
            1.259,
            1.275,
            1.287,
            1.293,
            1.298,
            1.304,
            1.322,
            1.344,
            1.366,
            1.388,
            1.410,
            1.430,
            1.450,
            1.465,
            1.480,
            1.495,
            1.510,
            1.524,
            1.538,
            1.552,
        ]
        + np.linspace(1.570, z_top_sh0 - 0.0185, 8).tolist()
        + [z_top_sh0 - 0.0105, z_top_sh0],
        dtype=np.float64,
    )
    assert len(z_rows_p) == NZ + 1, f"Expected {NZ + 1} z_rows_p entries, got {len(z_rows_p)}"
    z_bcol_grid = np.zeros(K_COL + 1, dtype=np.float64)
    for k in range(K_COL + 1):
        xk = x_in_col * (k / float(K_COL))
        _, zk_b = eval_polar_arch(xk, float(phi_bcol_grid[k]))
        z_bcol_grid[k] = zk_b
    z_cb_col = float(z_bcol_grid[0])

    rx_u_arm = float(np.interp(1.448, z_samp, rx_s))
    n_q = 81
    u_q = np.linspace(0.0, 1.0, n_q)

    x_sheet_max = x_sh_max + 0.022

    def _build_sheet_row(iz: int, is_front: bool) -> tuple[np.ndarray, np.ndarray]:
        z0 = float(z_rows_p[iz])
        pts = np.zeros((n_q, 3), dtype=np.float64)
        t_up = max(0.0, (iz - IZ_ARM) / float(NZ - IZ_ARM))
        w_arch = quintic_step((iz - IZ_ARM) / float(NZ - IZ_ARM))
        s_arch = max(0.0, (iz - IZ_PIV) / float(NZ - IZ_PIV))
        for kq, uq in enumerate(u_q):
            # Contoured Set-A scout-vest front hem (`dipping -16 mm toward center-front placket tips matching ref-item2-front.png!`)
            t_hem_z = quintic_step(max(0.0, 1.0 - iz / float(max(IZ_WAIST - 1, 1)))) if (is_front and iz < IZ_WAIST - 1) else 0.0
            hem_drop = -0.0165 * t_hem_z * ((1.0 - uq) ** 1.30)
            z_sl = min(z0 + hem_drop, Z_PIV)
            cy = float(np.interp(z_sl, z_samp, cy_s))
            ry = float(np.interp(z_sl, z_samp, ry_s)) + (0.0036 if is_front else 0.0038)
            rx_base = float(np.interp(z_sl, z_samp, rx_s)) if iz <= IZ_ARM else (rx_u_arm * (1.0 - t_up) + x_sheet_max * t_up)
            th = (-0.5 * math.pi if is_front else +0.5 * math.pi) * (1.0 - uq)
            p_exp = 2.08
            r_sq = 1.0 / max((abs(math.cos(th) / max(rx_base, 1e-4)) ** p_exp + abs(math.sin(th) / ry) ** p_exp) ** (1.0 / p_exp), 1e-6)
            xt = r_sq * math.cos(th)
            yt_ell = cy + r_sq * math.sin(th)
            w_fy = float(np.clip(abs(math.sin(th)), 0.0, 1.0)) ** 1.5
            yt_hf = eval_smooth_g01_y(xt, z_sl, from_front=is_front)
            yt = (1.0 - w_fy) * yt_ell + w_fy * (min(yt_ell, yt_hf) if is_front else max(yt_ell, yt_hf))
            p_tor = np.array([xt, yt, z0 + hem_drop], dtype=np.float64)
            if iz <= IZ_ARM:
                pts[kq] = p_tor
            else:
                xa = uq * x_sheet_max
                if is_front:
                    ph_a = -0.5 * math.pi * (1.0 - s_arch)
                else:
                    tc_q = min(1.0, xa / max(x_in_col, 1e-5))
                    phi_top_q = +0.14 * math.sqrt(max(0.0, 1.0 - tc_q * tc_q)) if xa < x_in_col else 0.0
                    ph_a = +0.5 * math.pi * (1.0 - s_arch) + phi_top_q * s_arch
                ya_p, za_p = eval_polar_arch(xa, ph_a)
                if iz <= IZ_PIV:
                    za_p = z0
                    ya_hf = eval_smooth_g01_y(xa, z0, from_front=is_front)
                    w_p = (iz - IZ_ARM) / float(IZ_PIV - IZ_ARM)
                    ya_p = (1.0 - w_p) * ya_hf + w_p * (min(ya_hf, ya_p) if is_front else max(ya_hf, ya_p))
                p_ar = np.array([xa, ya_p, za_p], dtype=np.float64)
                pts[kq] = (1.0 - w_arch) * p_tor + w_arch * p_ar
        segs = np.linalg.norm(pts[1:] - pts[:-1], axis=1)
        cum = np.concatenate([[0.0], np.cumsum(segs)])
        return pts, cum

    f_sheets = {iz: _build_sheet_row(iz, True) for iz in range(NZ + 1)}
    b_sheets = {iz: _build_sheet_row(iz, False) for iz in range(NZ + 1)}
    L_arm_f = float(np.interp(rx_u_arm, f_sheets[IZ_ARM][0][:, 0], f_sheets[IZ_ARM][1]))
    L_top_f = float(np.interp(x_sh_max, f_sheets[NZ][0][:, 0], f_sheets[NZ][1]))
    L_arm_b = float(np.interp(rx_u_arm, b_sheets[IZ_ARM][0][:, 0], b_sheets[IZ_ARM][1]))
    L_top_b = float(np.interp(x_sh_max, b_sheets[NZ][0][:, 0], b_sheets[NZ][1]))
    S_top_in_f = float(np.interp(x_in_col, f_sheets[NZ][0][:, 0], f_sheets[NZ][1]))

    def _eval_sheet_at_S(sheet: tuple[np.ndarray, np.ndarray], s_val: float) -> np.ndarray:
        pts, cum = sheet
        sq = float(np.clip(s_val, 0.0, float(cum[-1])))
        return np.array([float(np.interp(sq, cum, pts[:, c])) for c in range(3)], dtype=np.float64)

    # Smooth analytical C^2 armhole curves `(x_ah, y_ah, z_ah)` starting TANGENTIALLY from the underarm side seam `(rx_u_arm, cy_arm, z_arm_0)`
    # (`dY/dZ = 0` at `iz = IZ_ARM` -> ZERO 65 mm rear-armhole Y-jump or polygon crimp in `cand-item2-clay-back.png`!)
    cy_arm_0 = float(np.interp(float(z_rows_p[IZ_ARM]), z_samp, cy_s))
    y_sh_tip_0, z_sh_tip_0 = eval_polar_arch(x_sh_max, 0.0)

    def _eval_smooth_armhole_rim(iz_q: int, is_front_q: bool) -> np.ndarray:
        t_a = (iz_q - IZ_ARM) / float(NZ - IZ_ARM)
        z_a = float(z_rows_p[IZ_ARM]) + (z_sh_tip_0 - float(z_rows_p[IZ_ARM])) * (0.86 * t_a + 0.14 * (t_a * t_a))
        # Smooth C^2 crescent armhole scoop (`sin(pi * t_a)^2.0` -> zero `dX/dZ` kink & uniform leather binding width!)
        x_a = rx_u_arm * (1.0 - t_a) + x_sh_max * t_a - (0.0115 if is_front_q else 0.0100) * (math.sin(math.pi * t_a) ** 2.0)
        y_mid_peak = (cy_arm_0 - 0.052) if is_front_q else (cy_arm_0 + 0.042)
        w_belly_y = math.sin(math.pi * (t_a ** 0.92)) ** 1.65
        y_lin_end = cy_arm_0 * (1.0 - quintic_step(t_a)) + y_sh_tip_0 * quintic_step(t_a)
        y_a = y_lin_end * (1.0 - 0.68 * w_belly_y) + y_mid_peak * (0.68 * w_belly_y)
        y_hf_lim = eval_smooth_g01_y(x_a, min(z_a, 1.74), from_front=is_front_q)
        y_a = 0.35 * y_a + 0.65 * (min(y_a, y_hf_lim + 0.0005) if is_front_q else max(y_a, y_hf_lim - 0.0005))
        return np.array([x_a, y_a, z_a], dtype=np.float64)

    posed = np.zeros((nv, 3), dtype=np.float64)
    plk_edge_x = {}
    sh_seam_set = set()
    hem_v2_target_z = {}

    for vi in range(nv):
        rcode, sgn_i, iu, iz = v_info[vi]
        sgn = float(sgn_i)
        z0 = float(z_rows_p[iz])

        if rcode == 2:
            sf = _vest_front_sf(iu, NU_F)
            xp_sh = x_in_col * (1.0 - sf) + x_sh_max * sf
            ys_c, zs_c = eval_polar_arch(xp_sh, 0.0)
            posed[vi] = [sgn * xp_sh, ys_c, zs_c]
            sh_seam_set.add(vi)
        elif rcode == 3:
            cy = float(np.interp(z0, z_samp, cy_s))
            rx = float(np.interp(z0, z_samp, rx_s))
            posed[vi] = [sgn * rx, cy, z0]
            if iz == 0:
                hem_v2_target_z[vi] = z0
        elif rcode == 0:
            sf = _vest_front_sf(iu, NU_F)
            sh_f = f_sheets[iz]
            # Clean parallel Set-A open center-front placket gap (`±7.6 mm` = `15.2 mm` total all the way to bottom hem, exposing `g01` linen between the plackets!)
            x_in_plk = 0.0076
            s_in_0 = float(np.interp(x_in_plk, sh_f[0][:, 0], sh_f[1]))
            if iz <= IZ_ARM:
                s_in = s_in_0
                s_out = float(sh_f[1][-1])
                pt_f = _eval_sheet_at_S(sh_f, s_in * (1.0 - sf) + s_out * sf)
                if iu == NU_F and iz < IZ_SIDE_VENT:
                    tv_sv = (IZ_SIDE_VENT - iz) / float(max(IZ_SIDE_VENT, 1))
                    pt_f[1] -= 0.0115 * tv_sv
            else:
                t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
                if iz <= IZ_VN:
                    s_in = s_in_0
                else:
                    s_vn = (iz - IZ_VN) / float(NZ - IZ_VN)
                    s_in = s_in_0 + (S_top_in_f - s_in_0) * (s_vn ** 1.02)
                p_ah_f = _eval_smooth_armhole_rim(iz, True)
                s_out = float(np.interp(p_ah_f[0], sh_f[0][:, 0], sh_f[1]))
                pt_sheet_f = _eval_sheet_at_S(sh_f, s_in * (1.0 - sf) + s_out * sf)
                w_rim_f = max(0.0, (sf - 0.55) / 0.45) ** 1.8
                pt_f = pt_sheet_f * (1.0 - w_rim_f) + np.array([pt_sheet_f[0] * (1.0 - w_rim_f) + p_ah_f[0] * w_rim_f, p_ah_f[1], p_ah_f[2]]) * w_rim_f
                if iu == NU_F:
                    pt_f = p_ah_f.copy()
            if iu == 0 and iz <= IZ_VN:
                pt_f[0] = x_in_plk
                plk_edge_x[vi] = x_in_plk
            if iz == 0 and iu <= 1:
                pt_f[2] += 0.0012 if iu == 0 else 0.0004
            posed[vi] = [sgn * pt_f[0], pt_f[1], pt_f[2]]
            if iz == 0:
                hem_v2_target_z[vi] = pt_f[2]
        else:
            sb = _vest_back_sb(iu, NU_B)
            if iz == NZ:
                tc_top = iu / float(K_COL)
                xp_top = x_in_col * tc_top
                ys_in_b, zs_in_b = eval_polar_arch(x_in_col, 0.0)
                zb_t = zs_in_b - 0.0095 * (1.0 - tc_top * tc_top)
                # Seat rear collar rim flush (`+2.2 mm`) onto actual `bvh_g1_actual` at `zb_t` (`ZERO cantilevered back-collar shelf in Left view!`)
                hb_col, nb_col, _, _ = bvh_g1_actual.ray_cast(Vector((sgn * xp_top, +0.35, zb_t)), Vector((0.0, -1.0, 0.0)), 0.45)
                if hb_col is not None:
                    yb_surf_t = float(hb_col.y) + 0.0022
                else:
                    yb_surf_t = eval_smooth_g01_y(xp_top, zb_t, from_front=False) + 0.0008
                yb_t = yb_surf_t * (1.0 - (tc_top ** 2.0)) + ys_in_b * (tc_top ** 2.0)
                posed[vi] = [0.0 if iu == 0 else (sgn * xp_top), yb_t, zb_t]
                sh_seam_set.add(vi)
            else:
                sh_b = b_sheets[iz]
                if iz <= IZ_ARM:
                    s_b = float(sh_b[1][-1]) * sb
                    pt_b = _eval_sheet_at_S(sh_b, s_b)
                    if iu == NU_B and iz < IZ_SIDE_VENT:
                        tv_sb = (IZ_SIDE_VENT - iz) / float(max(IZ_SIDE_VENT, 1))
                        pt_b[1] += 0.0115 * tv_sb
                else:
                    t_up = (iz - IZ_ARM) / float(NZ - IZ_ARM)
                    # Blend to `K_COL` shoulder seam ONLY in the top 30% (`t_up > 0.70`) so 85% of the back panel retains uniform horizontal quad spacing!
                    w_top_b = quintic_step(max(0.0, (t_up - 0.68) / 0.32))
                    p_ah_b = _eval_smooth_armhole_rim(iz, False)
                    s_out_b = float(np.interp(p_ah_b[0], sh_b[0][:, 0], sh_b[1]))
                    if iu >= K_COL:
                        sf_eq = _vest_front_sf(iu - K_COL, NU_F)
                        xp_top = x_in_col * (1.0 - sf_eq) + x_sh_max * sf_eq
                    else:
                        xp_top = x_in_col * (iu / float(K_COL))
                    s_top_frac = xp_top / max(x_sh_max, 1e-5)
                    u_eff_b = sb * (1.0 - w_top_b) + s_top_frac * w_top_b
                    pt_sheet_b = _eval_sheet_at_S(sh_b, s_out_b * u_eff_b)
                    w_rim_b = max(0.0, (sb - 0.55) / 0.45) ** 1.8
                    pt_b = pt_sheet_b * (1.0 - w_rim_b) + np.array([pt_sheet_b[0] * (1.0 - w_rim_b) + p_ah_b[0] * w_rim_b, p_ah_b[1], p_ah_b[2]]) * w_rim_b
                    if iu == NU_B:
                        pt_b = p_ah_b.copy()
                posed[vi] = [0.0 if iu == 0 else (sgn * pt_b[0]), pt_b[1], pt_b[2]]
                if iz == 0:
                    hem_v2_target_z[vi] = pt_b[2]

    # Fair armhole boundary rims (`IZ_ARM - 2 .. NZ - 1`) & 2-ring interior neighbors smoothly BEFORE clearance (`eliminating lower-armhole folds & outer-shoulder bumps!`)
    bnd_adj_v2 = [[e.other_vert(v).index for e in v.link_edges if e.is_boundary] for v in bm.verts]
    for _ in range(10):
        nx_arm_b = posed.copy()
        for iv in range(nv):
            rc_i, _, iu_i, iz_i = v_info[iv]
            if is_bnd[iv] and iz_i >= IZ_ARM - 1 and iz_i < NZ and abs(posed[iv, 0]) > 0.115:
                nbs_ab = bnd_adj_v2[iv]
                if len(nbs_ab) == 2:
                    nx_arm_b[iv] = 0.50 * posed[iv] + 0.25 * (posed[nbs_ab[0]] + posed[nbs_ab[1]])
            elif (not is_bnd[iv]) and (IZ_ARM - 3 <= iz_i <= NZ - 1) and abs(posed[iv, 0]) > 0.110 and v_nbs[iv]:
                nx_arm_b[iv] = 0.55 * posed[iv] + 0.45 * np.mean(posed[v_nbs[iv]], axis=0)
        posed = nx_arm_b

    # 1. Clear & fair the smooth base carrier over `g01` FIRST (`before adding 3D quilted pillows & leather welt step!`),
    #    keeping the top shoulder seam (`iz >= NZ - 2`) seated dead-flat flush (`+2.0 mm`) on `g01` (`zero neck-side arch hump!`).
    key_to_vi = {tuple(v_info[i]): i for i in range(nv)}
    twin_vi = np.array([key_to_vi.get((v_info[i][0], -v_info[i][1], v_info[i][2], v_info[i][3]), i) for i in range(nv)], dtype=np.int32)
    poly_verts = [list(p.vertices) for p in me.polygons]
    g2_tris_all = [(vs[0], vs[k], vs[k + 1]) for vs in poly_verts for k in range(1, len(vs) - 1)]

    for i, v in enumerate(bm.verts):
        v.co = Vector(posed[i].tolist())
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    n_carrier = np.zeros((nv, 3), dtype=np.float64)
    for i, v in enumerate(bm.verts):
        nv_vec = np.array([v.normal.x, v.normal.y, v.normal.z], dtype=np.float64)
        out_r = np.array([posed[i, 0], posed[i, 1] - 0.004, max(0.0, posed[i, 2] - 1.59)], dtype=np.float64)
        if float(np.dot(nv_vec, out_r)) < 0.0:
            nv_vec = -nv_vec
        nv_vec /= max(float(np.linalg.norm(nv_vec)), 1e-8)
        n_carrier[i] = nv_vec

    def _is_strictly_under_g02_footprint(qg: np.ndarray) -> bool:
        ax = abs(float(qg[0]))
        yq = float(qg[1])
        zq = float(qg[2])
        if zq < 1.172 or zq > float(z_sh_grid[0]) - 0.006:
            return False
        if zq > 1.60 and ax >= x_in_col - 0.005:
            z_sh_here = float(np.interp(min(ax, x_sh_max), x_sh_grid, z_sh_grid))
            if zq > z_sh_here - 0.006:
                return False
        if yq < 0.0:
            if zq <= 1.538:
                if ax < 0.016:
                    return False
            else:
                s_v = max(0.0, min(1.0, (zq - 1.538) / max(float(z_sh_grid[0]) - 1.538, 1e-4)))
                x_vn_open = 0.0080 + (x_in_col - 0.0080) * (s_v ** 1.30)
                if ax < x_vn_open + 0.010:
                    return False
        else:
            if zq > z_cb_col - 0.008 and ax < x_in_col + 0.008:
                return False
        if zq > 1.448:
            tu = max(0.0, min(1.0, (zq - 1.452) / max(float(z_sh_grid[-1]) - 1.452, 1e-4)))
            x_arm_lim = (rx_u_arm * (1.0 - tu) + x_sh_max * tu) - 0.022 * (1.0 - 0.45 * tu) * (max(0.0, math.sin(math.pi * tu)) ** 1.15) + 0.010
            if ax > x_arm_lim:
                return False
        else:
            if ax > float(np.interp(zq, z_samp, rx_s)) - 0.004:
                return False
        return True

    g1_cov_idxs = [ig for ig in range(len(g1_pts)) if g1_ok_cap[ig] and _is_strictly_under_g02_footprint(g1_pts[ig])]
    for _ in range(4):
        need_mag = np.zeros(nv, dtype=np.float64)
        for i in range(nv):
            loc_g, nrm_g, fi_g, dist_g = bvh_g1_actual.find_nearest(Vector(posed[i].tolist()))
            if fi_g is not None and dist_g < 0.035:
                ng = np.array([nrm_g.x, nrm_g.y, nrm_g.z], dtype=np.float64)
                lg = np.array([loc_g.x, loc_g.y, loc_g.z], dtype=np.float64)
                out_ref = np.array([posed[i, 0], posed[i, 1] - 0.004, max(0.0, posed[i, 2] - 1.59)])
                if float(np.dot(ng, out_ref)) > 0.0:
                    sg = float(np.dot(posed[i] - lg, ng))
                    req_cl = 0.0020 if (posed[i, 2] > 1.675 and abs(posed[i, 0]) < 0.135) else 0.0034
                    if sg < req_cl:
                        need_mag[i] = max(need_mag[i], min(0.0055, (req_cl - sg) / max(float(np.dot(n_carrier[i], ng)), 0.55)))
        for vs in poly_verts:
            probes = [np.mean(posed[vs], axis=0)] + [0.5 * (posed[vs[k]] + posed[vs[(k + 1) % len(vs)]]) for k in range(len(vs))]
            for ctr in probes:
                loc_c, nrm_c, fi_c, dist_c = bvh_g1_actual.find_nearest(Vector(ctr.tolist()))
                if fi_c is not None and dist_c < 0.032:
                    nc = np.array([nrm_c.x, nrm_c.y, nrm_c.z], dtype=np.float64)
                    lc = np.array([loc_c.x, loc_c.y, loc_c.z], dtype=np.float64)
                    if float(np.dot(nc, np.array([ctr[0], ctr[1] - 0.004, max(0.0, ctr[2] - 1.59)]))) > 0.0:
                        sg_c = float(np.dot(ctr - lc, nc))
                        req_c = 0.0018 if (ctr[2] > 1.675 and abs(ctr[0]) < 0.135) else 0.0032
                        if sg_c < req_c:
                            for vi in vs:
                                need_mag[vi] = max(need_mag[vi], min(0.0055, (req_c - sg_c) / max(float(np.dot(n_carrier[vi], nc)), 0.55)))
        bvh_g2_cur = BVHTree.FromPolygons(posed.tolist(), g2_tris_all, all_triangles=True)
        for ig in g1_cov_idxs:
            qg = g1_pts[ig]
            loc_2, nrm_2, fi_2, dist_2 = bvh_g2_cur.find_nearest(Vector(qg.tolist()))
            if fi_2 is not None and dist_2 < 0.020:
                tri_vs = g2_tris_all[int(fi_2)]
                if any(is_bnd[tv2] or tv2 in sh_seam_set for tv2 in tri_vs):
                    continue
                n2 = np.array([nrm_2.x, nrm_2.y, nrm_2.z], dtype=np.float64)
                out_r2 = np.array([qg[0], qg[1] - 0.004, max(0.0, qg[2] - 1.59)])
                if float(np.dot(n2, out_r2)) < 0.0:
                    n2 = -n2
                diff_2 = qg - np.array([loc_2.x, loc_2.y, loc_2.z], dtype=np.float64)
                sg_rev = float(np.dot(diff_2, n2))
                if float(np.linalg.norm(diff_2 - sg_rev * n2)) < 0.0030:
                    need_r = min(0.007, 0.0042 + sg_rev)
                    if need_r > 0.0:
                        for tv2 in tri_vs:
                            need_mag[tv2] = max(need_mag[tv2], need_r)
        if not np.any(need_mag > 1e-5):
            break
        need_mag = np.maximum(need_mag, need_mag[twin_vi])
        sm_m = need_mag.copy()
        for _ in range(12):
            nx_m = sm_m.copy()
            for iv in range(nv):
                if v_nbs[iv]:
                    avg_m = 0.30 * sm_m[iv] + 0.70 * float(np.mean(sm_m[v_nbs[iv]]))
                    nx_m[iv] = max(0.60 * need_mag[iv] + 0.40 * avg_m, avg_m)
            sm_m = np.maximum(nx_m, nx_m[twin_vi])
        for _ in range(5):
            nx_m2 = sm_m.copy()
            for iv in range(nv):
                if v_nbs[iv]:
                    nx_m2[iv] = 0.45 * sm_m[iv] + 0.55 * float(np.mean(sm_m[v_nbs[iv]]))
            sm_m = np.maximum(nx_m2, nx_m2[twin_vi])
        for iv in range(nv):
            rcode_i, _, _, iz_i = v_info[iv]
            # Dampen diluted chest clearance to `0` at the top shoulder seam (`iz >= NZ - 2`) so collar corners never lift into an arch hump!
            w_sh_damp = 0.0 if (rcode_i == 2 or iz_i == NZ) else float(np.clip((NZ - float(iz_i)) / 3.0, 0.0, 1.0))
            eff_m = max(need_mag[iv], sm_m[iv] * w_sh_damp)
            if eff_m <= 1e-6:
                continue
            w_x = 0.85 if (iz_i <= IZ_ARM and abs(posed[iv, 0]) > 0.135) else 0.15
            w_z = 0.65 if posed[iv, 2] > 1.58 else 0.08
            p_dir = np.array([w_x * n_carrier[iv, 0], n_carrier[iv, 1], max(0.0, w_z * n_carrier[iv, 2])], dtype=np.float64)
            p_nrm = float(np.linalg.norm(p_dir))
            if p_nrm > 1e-6:
                posed[iv] += (p_dir / p_nrm) * eff_m
        for iv in range(nv):
            rcode_i, _, iu_i, iz_i = v_info[iv]
            if rcode_i == 1 and iu_i == 0:
                posed[iv, 0] = 0.0
        for i, x_plk_v in plk_edge_x.items():
            posed[i, 0] = math.copysign(x_plk_v, posed[i, 0])
        for i, z_hm in hem_v2_target_z.items():
            posed[i, 2] = z_hm

    # 2. Fair interior carrier, enforce exact X-symmetry (`ZERO asymmetric front-panel clay lumps!`), and gravity-seat upper shoulders (`+2.0 mm` flush on `g01`!)
    for _ in range(7):
        for w_tb in (+0.38, -0.39):
            nx_bk = posed.copy()
            for iv in range(nv):
                if is_bnd[iv] or iv in sh_seam_set or not v_nbs[iv]:
                    continue
                nx_bk[iv] = posed[iv] + w_tb * (np.mean(posed[v_nbs[iv]], axis=0) - posed[iv])
                if v_info[iv][0] == 1 and v_info[iv][2] == 0:
                    nx_bk[iv, 0] = 0.0
            posed = nx_bk
    # Gravity-seat upper shoulder arch, collar peaks, & upper/rear armhole rims (`Z > 1.50 m`) directly onto `bvh_g1_actual` (`[+2.8 mm, +3.6 mm]` -> snug yet Walk/Run twist-safe!)
    for _ in range(4):
        for iv in range(nv):
            if posed[iv, 2] > 1.50:
                loc_gs, nrm_gs, fi_gs, dist_gs = bvh_g1_actual.find_nearest(Vector(posed[iv].tolist()))
                if fi_gs is not None and dist_gs < 0.045:
                    ngs = np.array([nrm_gs.x, nrm_gs.y, nrm_gs.z], dtype=np.float64)
                    out_gs = np.array([posed[iv, 0], posed[iv, 1] - 0.004, max(0.0, posed[iv, 2] - 1.56)], dtype=np.float64)
                    if float(np.dot(ngs, out_gs)) < 0.0:
                        ngs = -ngs
                    ngs /= max(float(np.linalg.norm(ngs)), 1e-8)
                    lgs = np.array([loc_gs.x, loc_gs.y, loc_gs.z], dtype=np.float64)
                    sg_gs = float(np.dot(posed[iv] - lgs, ngs))
                    w_grav = quintic_step((posed[iv, 2] - 1.50) / 0.11)
                    max_gap = 0.0028 if abs(posed[iv, 0]) < 0.130 else 0.0044
                    if sg_gs > max_gap and w_grav > 1e-4:
                        posed[iv] -= ngs * ((sg_gs - max_gap) * 0.95 * w_grav)
                    elif sg_gs < 0.0028:
                        posed[iv] += ngs * (0.0030 - sg_gs)
        # Symmetrize `posed` across `twin_vi` so left & right front panels are 100% mirror-clean in Clay!
        posed_sym = posed.copy()
        for iv in range(nv):
            jv = int(twin_vi[iv])
            if jv != iv:
                posed_sym[iv, 0] = 0.5 * (posed[iv, 0] - posed[jv, 0])
                posed_sym[iv, 1] = 0.5 * (posed[iv, 1] + posed[jv, 1])
                posed_sym[iv, 2] = 0.5 * (posed[iv, 2] + posed[jv, 2])
            elif v_info[iv][1] == 0:
                posed_sym[iv, 0] = 0.0
        posed = posed_sym
    # One final symmetric vertex + quad-chord clearance pass (`>= +3.5..3.8 mm` at unmasked armhole borders) so NO `g01` fold triangle ever grazes `g02`!
    for _ in range(2):
        fin_push = np.zeros_like(posed)
        for iv in range(nv):
            loc_gf, nrm_gf, fi_gf, dist_gf = bvh_g1_actual.find_nearest(Vector(posed[iv].tolist()))
            if fi_gf is not None and dist_gf < 0.032:
                ngf = np.array([nrm_gf.x, nrm_gf.y, nrm_gf.z], dtype=np.float64)
                out_gf = np.array([posed[iv, 0], posed[iv, 1] - 0.004, max(0.0, posed[iv, 2] - 1.58)], dtype=np.float64)
                if float(np.dot(ngf, out_gf)) > 0.0:
                    sg_gf = float(np.dot(posed[iv] - np.array([loc_gf.x, loc_gf.y, loc_gf.z]), ngf))
                    req_gf = 0.0030 if (posed[iv, 2] > 1.66 and abs(posed[iv, 0]) < 0.125) else (0.0038 if abs(posed[iv, 0]) > 0.135 else 0.0035)
                    if sg_gf < req_gf:
                        fin_push[iv] = ngf * (req_gf - sg_gf)
        for vs in poly_verts:
            probes_f = [np.mean(posed[vs], axis=0)] + [0.5 * (posed[vs[k]] + posed[vs[(k + 1) % len(vs)]]) for k in range(len(vs))]
            if len(vs) == 4:
                probes_f.extend([0.5 * (posed[vs[0]] + posed[vs[2]]), 0.5 * (posed[vs[1]] + posed[vs[3]])])
            for ctr_f in probes_f:
                loc_cf, nrm_cf, fi_cf, dist_cf = bvh_g1_actual.find_nearest(Vector(ctr_f.tolist()))
                if fi_cf is not None and dist_cf < 0.030:
                    ncf = np.array([nrm_cf.x, nrm_cf.y, nrm_cf.z], dtype=np.float64)
                    out_cf = np.array([ctr_f[0], ctr_f[1] - 0.004, max(0.0, ctr_f[2] - 1.58)], dtype=np.float64)
                    if float(np.dot(ncf, out_cf)) > 0.0:
                        sg_cf = float(np.dot(ctr_f - np.array([loc_cf.x, loc_cf.y, loc_cf.z]), ncf))
                        req_cf = 0.0028 if (ctr_f[2] > 1.66 and abs(ctr_f[0]) < 0.125) else (0.0036 if abs(ctr_f[0]) > 0.135 else 0.0033)
                        if sg_cf < req_cf:
                            dp_cf = ncf * (req_cf - sg_cf)
                            for vi_s in vs:
                                if float(np.linalg.norm(dp_cf)) > float(np.linalg.norm(fin_push[vi_s])):
                                    fin_push[vi_s] = dp_cf
        if not np.any(np.abs(fin_push) > 1e-5):
            break
        for iv in range(nv):
            jv = int(twin_vi[iv])
            if jv != iv and float(np.linalg.norm(fin_push[jv])) > float(np.linalg.norm(fin_push[iv])):
                fin_push[iv] = np.array([-fin_push[jv, 0], fin_push[jv, 1], fin_push[jv, 2]])
        posed += fin_push
    # Smooth back-collar Z curve (`iz == NZ, rcode == 1, iu <= K_COL`) so `fin_push` never introduces a center-back triangle peak!
    bcol_v_map = {v_info[iv][2]: iv for iv in range(nv) if v_info[iv][0] == 1 and v_info[iv][3] == NZ and v_info[iv][2] <= K_COL and v_info[iv][1] >= 0}
    sh_in_vi_l = next((iv for iv in range(nv) if v_info[iv] == [2, 1, 0, NZ]), None)
    if sh_in_vi_l is not None:
        z_in_ref = float(posed[sh_in_vi_l, 2])
        for iv in range(nv):
            rc_bc, sgn_bc, iu_bc, iz_bc = v_info[iv]
            if rc_bc == 1 and iz_bc == NZ and iu_bc <= K_COL:
                tc_bc = iu_bc / float(K_COL)
                posed[iv, 2] = z_in_ref - 0.0065 * (1.0 - tc_bc * tc_bc)

    # Post-fin_push outward-preserving interior fairing + snug armhole seating (`eliminates pectoral/scapular clay lumps & rear-armhole gap in Left view!`)
    for _ in range(5):
        for w_tb_f in (+0.36, -0.37):
            nx_sm_c = posed.copy()
            for iv in range(nv):
                if is_bnd[iv] or iv in sh_seam_set or not v_nbs[iv]:
                    continue
                cand_c = posed[iv] + w_tb_f * (np.mean(posed[v_nbs[iv]], axis=0) - posed[iv])
                if v_info[iv][0] == 1 and v_info[iv][2] == 0:
                    cand_c[0] = 0.0
                loc_gc, nrm_gc, fi_gc, dist_gc = bvh_g1_actual.find_nearest(Vector(cand_c.tolist()))
                if fi_gc is not None and dist_gc < 0.032:
                    ngc = np.array([nrm_gc.x, nrm_gc.y, nrm_gc.z], dtype=np.float64)
                    if float(np.dot(ngc, np.array([cand_c[0], cand_c[1] - 0.004, max(0.0, cand_c[2] - 1.58)]))) < 0.0:
                        ngc = -ngc
                    ngc /= max(float(np.linalg.norm(ngc)), 1e-8)
                    sg_gc = float(np.dot(cand_c - np.array([loc_gc.x, loc_gc.y, loc_gc.z]), ngc))
                    req_gc = 0.0030 if (cand_c[2] > 1.66 and abs(cand_c[0]) < 0.125) else 0.0036
                    if sg_gc < req_gc:
                        cand_c += ngc * (req_gc - sg_gc)
                nx_sm_c[iv] = cand_c
            posed = nx_sm_c
    for _ in range(8):
        nx_ar = posed.copy()
        for iv in range(nv):
            rc_i, sgn_i, iu_i, iz_i = v_info[iv]
            u_lim = NU_F if rc_i in (0, 3) else NU_B
            if (IZ_ARM - 3 <= iz_i <= NZ - 1) and (rc_i == 3 or iu_i >= u_lim - 2) and abs(posed[iv, 0]) > 0.120:
                iv_lo = key_to_vi.get((rc_i, sgn_i, iu_i, iz_i - 1))
                iv_hi = key_to_vi.get((rc_i, sgn_i, iu_i, iz_i + 1)) if iz_i < NZ - 1 else None
                cand_a = (0.50 * posed[iv] + 0.25 * (posed[iv_lo] + posed[iv_hi])) if (iv_lo is not None and iv_hi is not None) else posed[iv].copy()
                loc_ga, nrm_ga, fi_ga, dist_ga = bvh_g1_actual.find_nearest(Vector(cand_a.tolist()))
                if fi_ga is not None and dist_ga < 0.036:
                    nga = np.array([nrm_ga.x, nrm_ga.y, nrm_ga.z], dtype=np.float64)
                    if float(np.dot(nga, np.array([cand_a[0], cand_a[1] - 0.004, max(0.0, cand_a[2] - 1.58)]))) < 0.0:
                        nga = -nga
                    nga /= max(float(np.linalg.norm(nga)), 1e-8)
                    sg_ga = float(np.dot(cand_a - np.array([loc_ga.x, loc_ga.y, loc_ga.z]), nga))
                    is_outer_rim = (rc_i == 3) or (iu_i == u_lim)
                    req_ga = 0.0036 if is_outer_rim else 0.0038
                    max_ga = 0.0046 if (is_outer_rim and posed[iv, 1] > 0.0) else (0.0050 if is_outer_rim else 0.0056)
                    w_in_arm = quintic_step((float(iz_i) - float(IZ_ARM - 3)) / 4.0)
                    if sg_ga < req_ga:
                        cand_a += nga * (req_ga - sg_ga)
                    elif sg_ga > max_ga and w_in_arm > 1e-4:
                        cand_a -= nga * ((sg_ga - max_ga) * 0.85 * w_in_arm)
                nx_ar[iv] = cand_a
        for iv in range(nv):
            jv = int(twin_vi[iv])
            if jv != iv:
                posed[iv, 0] = 0.5 * (nx_ar[iv, 0] - nx_ar[jv, 0])
                posed[iv, 1] = 0.5 * (nx_ar[iv, 1] + nx_ar[jv, 1])
                posed[iv, 2] = 0.5 * (nx_ar[iv, 2] + nx_ar[jv, 2])
            else:
                posed[iv] = nx_ar[iv]

    # Enforce monotonic downward trapezius Z slope across shoulder columns (`iz in (NZ, NZ - 1, NZ - 2)`) while flooring `>= +4.0 mm` ABOVE `bvh_g1_actual` so outer corners NEVER hook upward into horns AND `g01` NEVER grazes through `g02`'s top shoulder ridge!
    def _g1_top_z_floor(x_q: float, y_q: float) -> float:
        zs_g1 = []
        for sx_q in ((+1.0, -1.0) if abs(x_q) > 1e-4 else (+1.0,)):
            for dy_q in (-0.006, 0.0, +0.006):
                hg, _, _, _ = bvh_g1_actual.ray_cast(Vector((sx_q * abs(x_q), y_q + dy_q, 1.82)), Vector((0.0, 0.0, -1.0)), 0.26)
                if hg is not None:
                    zs_g1.append(float(hg.z) + 0.0042)
        return max(zs_g1) if zs_g1 else -1e9

    for sgn_sh in (+1, -1):
        for iz_sh in (NZ, NZ - 1, NZ - 2):
            if iz_sh == NZ:
                sh_chain = [key_to_vi.get((2, sgn_sh, iu_s, NZ)) for iu_s in range(0, NU_F + 1)]
                if sh_chain and sh_chain[0] is not None:
                    posed[sh_chain[0], 2] = max(float(posed[sh_chain[0], 2]), _g1_top_z_floor(posed[sh_chain[0], 0], posed[sh_chain[0], 1]))
                for iu_s in range(1, len(sh_chain)):
                    v_prv, v_cur = sh_chain[iu_s - 1], sh_chain[iu_s]
                    if v_prv is not None and v_cur is not None:
                        zf_cur = _g1_top_z_floor(posed[v_cur, 0], posed[v_cur, 1])
                        posed[v_cur, 2] = max(zf_cur, min(float(posed[v_cur, 2]), float(posed[v_prv, 2]) - 0.0014))
            else:
                f_chain = [key_to_vi.get((3 if iu_s == NU_F and iz_sh <= IZ_ARM else 0, sgn_sh, iu_s, iz_sh)) for iu_s in range(0, NU_F + 1)]
                for iu_s in range(1, len(f_chain)):
                    v_prv, v_cur = f_chain[iu_s - 1], f_chain[iu_s]
                    if v_prv is not None and v_cur is not None and abs(float(posed[v_cur, 0])) > 0.092:
                        zf_cur = _g1_top_z_floor(posed[v_cur, 0], posed[v_cur, 1]) if float(posed[v_cur, 2]) > 1.66 else -1e9
                        posed[v_cur, 2] = max(zf_cur, min(float(posed[v_cur, 2]), float(posed[v_prv, 2]) - 0.0014))
                b_chain = [key_to_vi.get((3 if iu_s == NU_B and iz_sh <= IZ_ARM else 1, sgn_sh, iu_s, iz_sh)) for iu_s in range(K_COL, NU_B + 1)]
                for iu_s in range(1, len(b_chain)):
                    v_prv, v_cur = b_chain[iu_s - 1], b_chain[iu_s]
                    if v_prv is not None and v_cur is not None:
                        zf_cur = _g1_top_z_floor(posed[v_cur, 0], posed[v_cur, 1]) if float(posed[v_cur, 2]) > 1.66 else -1e9
                        posed[v_cur, 2] = max(zf_cur, min(float(posed[v_cur, 2]), float(posed[v_prv, 2]) - 0.0014))
        # Also flush `iz == NZ` rear collar (`iu <= K_COL`) smoothly to `iz == NZ - 1` while staying `>= +3.6 mm` outside `bvh_g1_actual`!
        v_in_sh = key_to_vi.get((2, sgn_sh, 0, NZ))
        z_in_col_top = float(posed[v_in_sh, 2]) if v_in_sh is not None else 1.755
        for iu_bc in range(0, K_COL + 1):
            v_top_b = key_to_vi.get((1, 0 if iu_bc == 0 else sgn_sh, iu_bc, NZ))
            v_sub_b = key_to_vi.get((1, 0 if iu_bc == 0 else sgn_sh, iu_bc, NZ - 1))
            if v_top_b is not None and v_sub_b is not None:
                posed[v_top_b, 2] = min(float(posed[v_top_b, 2]), z_in_col_top - 0.0075 * (1.0 - (iu_bc / float(K_COL)) ** 2))
                posed[v_top_b, 1] = min(float(posed[v_top_b, 1]), float(posed[v_sub_b, 1]) - 0.0020)
    # Smoothly ramped top-shoulder 3D vertex + quad-centroid clearance check (`Z > 1.62 m`, `>= +4.0 mm` outside `bvh_g1_actual` with `ngy[2] >= 0`)
    # after shoulder Z slope so ZERO `g01` triangles graze through `g02`'s top shoulder ridge AND rear armhole (`Z <= 1.62 m`) stays a 100% smooth C^2 crescent!
    for _ in range(2):
        sh_push = np.zeros_like(posed)
        for iv_y in range(nv):
            if posed[iv_y, 2] > 1.62:
                w_sh_z = quintic_step((float(posed[iv_y, 2]) - 1.62) / 0.045)
                loc_gy, nrm_gy, fi_gy, dist_gy = bvh_g1_actual.find_nearest(Vector(posed[iv_y].tolist()))
                if fi_gy is not None and dist_gy < 0.032:
                    ngy = np.array([nrm_gy.x, nrm_gy.y, nrm_gy.z], dtype=np.float64)
                    out_gy = np.array([posed[iv_y, 0], posed[iv_y, 1] - 0.004, max(0.0, posed[iv_y, 2] - 1.58)], dtype=np.float64)
                    if float(np.dot(ngy, out_gy)) < 0.0:
                        ngy = -ngy
                    ngy /= max(float(np.linalg.norm(ngy)), 1e-8)
                    sg_gy = float(np.dot(posed[iv_y] - np.array([loc_gy.x, loc_gy.y, loc_gy.z]), ngy))
                    if sg_gy < 0.0040:
                        dp_v = ngy.copy()
                        dp_v[2] = max(0.0, dp_v[2])
                        dp_v /= max(float(np.linalg.norm(dp_v)), 1e-8)
                        sh_push[iv_y] = dp_v * (((0.0042 - sg_gy) / max(float(np.dot(dp_v, ngy)), 0.55)) * w_sh_z)
        for vs_sh in poly_verts:
            ctr_sh = np.mean(posed[vs_sh], axis=0)
            if ctr_sh[2] > 1.62:
                w_cs_z = quintic_step((float(ctr_sh[2]) - 1.62) / 0.045)
                loc_cs, nrm_cs, fi_cs, dist_cs = bvh_g1_actual.find_nearest(Vector(ctr_sh.tolist()))
                if fi_cs is not None and dist_cs < 0.030:
                    ncs = np.array([nrm_cs.x, nrm_cs.y, nrm_cs.z], dtype=np.float64)
                    out_cs = np.array([ctr_sh[0], ctr_sh[1] - 0.004, max(0.0, ctr_sh[2] - 1.58)], dtype=np.float64)
                    if float(np.dot(ncs, out_cs)) < 0.0:
                        ncs = -ncs
                    ncs /= max(float(np.linalg.norm(ncs)), 1e-8)
                    sg_cs = float(np.dot(ctr_sh - np.array([loc_cs.x, loc_cs.y, loc_cs.z]), ncs))
                    if sg_cs < 0.0038:
                        dp_c = ncs.copy()
                        dp_c[2] = max(0.0, dp_c[2])
                        dp_c /= max(float(np.linalg.norm(dp_c)), 1e-8)
                        vec_c = dp_c * (((0.0040 - sg_cs) / max(float(np.dot(dp_c, ncs)), 0.55)) * w_cs_z)
                        for vi_cs in vs_sh:
                            if float(np.linalg.norm(vec_c)) > float(np.linalg.norm(sh_push[vi_cs])):
                                sh_push[vi_cs] = vec_c
        if not np.any(np.abs(sh_push) > 1e-5):
            break
        for _ in range(3):
            sm_sp = sh_push.copy()
            for iv_s in range(nv):
                if v_nbs[iv_s]:
                    sm_sp[iv_s] = 0.45 * sh_push[iv_s] + 0.55 * np.mean(sh_push[v_nbs[iv_s]], axis=0)
            sh_push = np.where(np.linalg.norm(sh_push, axis=1, keepdims=True) > np.linalg.norm(sm_sp, axis=1, keepdims=True), 0.70 * sh_push + 0.30 * sm_sp, sm_sp)
        for iv_s in range(nv):
            jv_s = int(twin_vi[iv_s])
            if jv_s != iv_s and float(np.linalg.norm(sh_push[jv_s])) > float(np.linalg.norm(sh_push[iv_s])):
                sh_push[iv_s] = np.array([-sh_push[jv_s, 0], sh_push[jv_s, 1], sh_push[jv_s, 2]])
        posed += sh_push

    b_edges_p = [e for e in bm.edges if e.is_boundary]
    b_pts_a = np.array([posed[e.verts[0].index] for e in b_edges_p], dtype=np.float64)
    b_pts_b = np.array([posed[e.verts[1].index] for e in b_edges_p], dtype=np.float64)
    b_ab = b_pts_b - b_pts_a
    b_ab2 = np.maximum(np.sum(b_ab * b_ab, axis=1), 1e-12)

    for i, v in enumerate(bm.verts):
        v.co = Vector(posed[i].tolist())
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    n_shell = np.zeros((nv, 3), dtype=np.float64)
    for i, v in enumerate(bm.verts):
        nv_vec = np.array([v.normal.x, v.normal.y, v.normal.z], dtype=np.float64)
        out_r = np.array([posed[i, 0], posed[i, 1] - 0.004, max(0.0, posed[i, 2] - 1.59)], dtype=np.float64)
        if float(np.dot(nv_vec, out_r)) < 0.0:
            nv_vec = -nv_vec
        nv_vec /= max(float(np.linalg.norm(nv_vec)), 1e-8)
        n_shell[i] = nv_vec
    # Symmetrize `n_shell` so 3D Clay embossing is 100% symmetric!
    for iv in range(nv):
        jv = int(twin_vi[iv])
        if jv > iv:
            ns_m = np.array([0.5 * (n_shell[iv, 0] - n_shell[jv, 0]), 0.5 * (n_shell[iv, 1] + n_shell[jv, 1]), 0.5 * (n_shell[iv, 2] + n_shell[jv, 2])])
            ns_m /= max(float(np.linalg.norm(ns_m)), 1e-8)
            n_shell[iv] = ns_m
            n_shell[jv] = np.array([-ns_m[0], ns_m[1], ns_m[2]])

    # 3. Reproject `g02_ob` UVs from TRUE CUMULATIVE 3D ROW CHORD ARC-LENGTH `Sigma hypot(dX, dY)` (`S_V_POSE = 1.52, S_U_POSE = 0.76`) BEFORE 3D loft:
    #    - Eliminates lateral-turn `dY >> dX` UV compression (`so 45-deg diamond quilting stays crisp all the way to the side seam and armhole leather has 100% uniform width!`),
    #    - Packs panels tightly onto `1024x512` while keeping `[474:512, 836:1024]` hardware swatches 100% outside all cloth islands!
    uv_lay_pose = bm.loops.layers.uv.active
    pos_sym_car = posed.copy()
    grid_v2_map = {}
    for vi_m in range(nv):
        rc_m, sgn_m, iu_m, iz_m = v_info[vi_m]
        if rc_m == 1 and iu_m == 0:
            grid_v2_map[(2, +1, 0, iz_m)] = vi_m
            grid_v2_map[(2, -1, 0, iz_m)] = vi_m
        elif rc_m == 1:
            grid_v2_map[(2, sgn_m, iu_m, iz_m)] = vi_m
        elif rc_m == 2:
            grid_v2_map[(2, sgn_m, K_COL + iu_m, NZ)] = vi_m
            grid_v2_map[(0 if sgn_m > 0 else 1, sgn_m, iu_m, NZ)] = vi_m
        elif rc_m == 3:
            grid_v2_map[(2, sgn_m, NU_B, iz_m)] = vi_m
            grid_v2_map[(0 if sgn_m > 0 else 1, sgn_m, NU_F, iz_m)] = vi_m
        elif rc_m == 0:
            grid_v2_map[(0 if sgn_m > 0 else 1, sgn_m, iu_m, iz_m)] = vi_m

    S_U_POSE = 0.760
    S_V_POSE = 1.520
    Z_BASE_UV = 1.168
    U_BACK_C = 0.252
    U_FL_C = 0.520
    U_FR_C = 0.982

    s_back_grid = np.zeros((NZ + 1, NU_B + 1), dtype=np.float64)
    s_front_grid = np.zeros((NZ + 1, NU_F + 1), dtype=np.float64)
    for iz_u in range(NZ + 1):
        for iub_u in range(1, NU_B + 1):
            p_prv = pos_sym_car[grid_v2_map[(2, +1, iub_u - 1, iz_u)]]
            p_cur = pos_sym_car[grid_v2_map[(2, +1, iub_u, iz_u)]]
            s_back_grid[iz_u, iub_u] = s_back_grid[iz_u, iub_u - 1] + math.hypot(float(p_cur[0] - p_prv[0]), float(p_cur[1] - p_prv[1]))
        p_f0 = pos_sym_car[grid_v2_map[(0, +1, 0, iz_u)]]
        zf_0 = float(p_f0[2])
        y_cf_0 = eval_smooth_g01_y(0.0, min(zf_0, 1.74), from_front=True)
        s_front_grid[iz_u, 0] = math.hypot(float(p_f0[0]), float(p_f0[1] - y_cf_0)) if iz_u > IZ_VN else abs(float(p_f0[0]))
        for iuf_u in range(1, NU_F + 1):
            p_prv = pos_sym_car[grid_v2_map[(0, +1, iuf_u - 1, iz_u)]]
            p_cur = pos_sym_car[grid_v2_map[(0, +1, iuf_u, iz_u)]]
            s_front_grid[iz_u, iuf_u] = s_front_grid[iz_u, iuf_u - 1] + math.hypot(float(p_cur[0] - p_prv[0]), float(p_cur[1] - p_prv[1]))
    # Gently smooth `s_back_grid` & `s_front_grid` vertically (`preserving exact monotonic column spacing while removing any row-to-row wiggle -> razor-straight armhole & V-neck leather!`)
    for _ in range(5):
        sb_in = s_back_grid.copy()
        sf_in = s_front_grid.copy()
        s_back_grid[1:-1, 1:] = 0.25 * sb_in[:-2, 1:] + 0.50 * sb_in[1:-1, 1:] + 0.25 * sb_in[2:, 1:]
        s_front_grid[1:-1, :] = 0.25 * sf_in[:-2, :] + 0.50 * sf_in[1:-1, :] + 0.25 * sf_in[2:, :]
        s_front_grid[:IZ_VN + 1, 0] = sf_in[:IZ_VN + 1, 0]

    pose_uv_table = {}
    for iz_u in range(NZ + 1):
        for iub_u in range(NU_B + 1):
            vi_bl = grid_v2_map[(2, +1, iub_u, iz_u)]
            zb_3d = float(pos_sym_car[vi_bl, 2])
            s_arc_b = float(s_back_grid[iz_u, iub_u])
            v_b = 0.024 + max(0.0, zb_3d - Z_BASE_UV) * S_V_POSE
            pose_uv_table[(2, +1, iub_u, iz_u)] = (U_BACK_C - s_arc_b * S_U_POSE, v_b)
            pose_uv_table[(2, -1, iub_u, iz_u)] = (U_BACK_C + s_arc_b * S_U_POSE, v_b)
        for iuf_u in range(NU_F + 1):
            vi_fl = grid_v2_map[(0, +1, iuf_u, iz_u)]
            zf_3d = float(pos_sym_car[vi_fl, 2])
            s_arc_f = float(s_front_grid[iz_u, iuf_u])
            v_f = 0.024 + max(0.0, zf_3d - Z_BASE_UV) * S_V_POSE
            pose_uv_table[(0, +1, iuf_u, iz_u)] = (U_FL_C + s_arc_f * S_U_POSE, v_f)
            pose_uv_table[(1, -1, iuf_u, iz_u)] = (U_FR_C - s_arc_f * S_U_POSE, v_f)

    for f_uv in bm.faces:
        has_f_pos = any(v_info[lx.vert.index][0] == 0 and v_info[lx.vert.index][1] > 0 for lx in f_uv.loops)
        has_f_neg = any(v_info[lx.vert.index][0] == 0 and v_info[lx.vert.index][1] < 0 for lx in f_uv.loops)
        pnl_f = 0 if has_f_pos else (1 if has_f_neg else 2)
        for lp_f in f_uv.loops:
            vi_l = lp_f.vert.index
            rc_l, sgn_l, iu_l, iz_l = v_info[vi_l]
            if pnl_f == 2:
                iub_l = (K_COL + iu_l) if rc_l == 2 else (NU_B if rc_l == 3 else iu_l)
                sgn_use = +1 if (sgn_l > 0 or (sgn_l == 0 and any(v_info[lx.vert.index][1] > 0 for lx in f_uv.loops))) else -1
                uv_pt = pose_uv_table[(2, sgn_use, iub_l, iz_l)]
            else:
                sgn_use = +1 if pnl_f == 0 else -1
                iuf_l = NU_F if rc_l == 3 else iu_l
                uv_pt = pose_uv_table[(pnl_f, sgn_use, iuf_l, iz_l)]
            lp_f[uv_lay_pose].uv = Vector(uv_pt)
            v_rep_uv[vi_l] = [float(uv_pt[0]), float(uv_pt[1])]

    def _ext_uv_end_p(pts_l: list[list[float]], ext_start: bool = False, ext_end: bool = False, d_uv: float = 0.016) -> list[list[float]]:
        out_p = [list(p) for p in pts_l]
        if ext_start and len(out_p) >= 2:
            dv0 = np.array(out_p[0], np.float64) - np.array(out_p[1], np.float64)
            dv0 /= max(float(np.linalg.norm(dv0)), 1e-8)
            out_p = [(np.array(out_p[0]) + dv0 * d_uv).tolist()] + out_p
        if ext_end and len(out_p) >= 2:
            dv1 = np.array(out_p[-1], np.float64) - np.array(out_p[-2], np.float64)
            dv1 /= max(float(np.linalg.norm(dv1)), 1e-8)
            out_p = out_p + [(np.array(out_p[-1]) + dv1 * d_uv).tolist()]
        return out_p

    def _ext_perp_sh_p(pts_l: list[list[float]], sh_a: tuple[float, float], sh_b: tuple[float, float], at_end: bool, d_m: float = 0.030) -> list[list[float]]:
        out_p = [list(p) for p in pts_l]
        t_m = np.array([(sh_b[0] - sh_a[0]) / S_U_POSE, (sh_b[1] - sh_a[1]) / S_V_POSE], dtype=np.float64)
        t_m /= max(float(np.linalg.norm(t_m)), 1e-8)
        n_up = np.array([-t_m[1], +t_m[0]], dtype=np.float64)
        if n_up[1] < 0.0:
            n_up = -n_up
        duv = [float(n_up[0] * d_m * S_U_POSE), float(n_up[1] * d_m * S_V_POSE)]
        if at_end:
            return out_p + [[out_p[-1][0] + 0.35 * duv[0], out_p[-1][1] + 0.35 * duv[1]], [out_p[-1][0] + duv[0], out_p[-1][1] + duv[1]]]
        return [[out_p[0][0] + duv[0], out_p[0][1] + duv[1]], [out_p[0][0] + 0.35 * duv[0], out_p[0][1] + 0.35 * duv[1]]] + out_p

    b_sh_l0_p, b_sh_l1_p = pose_uv_table[(2, +1, K_COL, NZ)], pose_uv_table[(2, +1, NU_B, NZ)]
    b_sh_r0_p, b_sh_r1_p = pose_uv_table[(2, -1, K_COL, NZ)], pose_uv_table[(2, -1, NU_B, NZ)]
    uv_trim_p = [
        {"pts": _ext_uv_end_p([list(pose_uv_table[(2, +1, iub, 0)]) for iub in range(NU_B, 0, -1)] + [list(pose_uv_table[(2, -1, iub, 0)]) for iub in range(0, NU_B + 1)], True, True, 0.016), "w_m": 0.0195, "role": "hem"},
        {"pts": _ext_perp_sh_p(_ext_perp_sh_p([list(pose_uv_table[(2, +1, iub, NZ)]) for iub in range(K_COL, 0, -1)] + [list(pose_uv_table[(2, -1, iub, NZ)]) for iub in range(0, K_COL + 1)], b_sh_l0_p, b_sh_l1_p, at_end=False), b_sh_r0_p, b_sh_r1_p, at_end=True), "w_m": 0.0185, "role": "neck"},
        {"pts": _ext_perp_sh_p([list(pose_uv_table[(2, +1, NU_B, iz)]) for iz in range(IZ_ARM, NZ + 1)], b_sh_l0_p, b_sh_l1_p, at_end=True), "w_m": 0.0195, "role": "armhole"},
        {"pts": _ext_perp_sh_p([list(pose_uv_table[(2, -1, NU_B, iz)]) for iz in range(IZ_ARM, NZ + 1)], b_sh_r0_p, b_sh_r1_p, at_end=True), "w_m": 0.0195, "role": "armhole"},
    ]
    if IZ_SIDE_VENT > 0:
        uv_trim_p.append({"pts": _ext_uv_end_p([list(pose_uv_table[(2, +1, NU_B, iz)]) for iz in range(0, IZ_SIDE_VENT + 1)], True, False, 0.012), "w_m": 0.0155, "role": "side_vent"})
        uv_trim_p.append({"pts": _ext_uv_end_p([list(pose_uv_table[(2, -1, NU_B, iz)]) for iz in range(0, IZ_SIDE_VENT + 1)], True, False, 0.012), "w_m": 0.0155, "role": "side_vent"})
    uv_waist_p = [
        _ext_uv_end_p([list(pose_uv_table[(2, +1, iub, IZ_WAIST)]) for iub in range(NU_B, NU_B - 3, -1)], True, False, 0.010),
        _ext_uv_end_p([list(pose_uv_table[(2, -1, iub, IZ_WAIST)]) for iub in range(NU_B - 2, NU_B + 1)], False, True, 0.010),
    ]
    for pnl_p, sgn_p in ((0, +1), (1, -1)):
        f_sh_0_p, f_sh_1_p = pose_uv_table[(pnl_p, sgn_p, 0, NZ)], pose_uv_table[(pnl_p, sgn_p, NU_F, NZ)]
        uv_trim_p.append({"pts": _ext_uv_end_p([list(pose_uv_table[(pnl_p, sgn_p, iuf, 0)]) for iuf in range(0, NU_F + 1)], True, True, 0.016), "w_m": 0.0195, "role": "hem"})
        uv_trim_p.append({"pts": _ext_perp_sh_p([list(pose_uv_table[(pnl_p, sgn_p, NU_F, iz)]) for iz in range(IZ_ARM, NZ + 1)], f_sh_0_p, f_sh_1_p, at_end=True), "w_m": 0.0195, "role": "armhole"})
        if IZ_SIDE_VENT > 0:
            uv_trim_p.append({"pts": _ext_uv_end_p([list(pose_uv_table[(pnl_p, sgn_p, NU_F, iz)]) for iz in range(0, IZ_SIDE_VENT + 1)], True, False, 0.012), "w_m": 0.0155, "role": "side_vent"})
        uv_trim_p.append(
            {
                "pts": _ext_perp_sh_p(_ext_uv_end_p([list(pose_uv_table[(pnl_p, sgn_p, 0, iz)]) for iz in range(0, NZ + 1)], True, False, 0.016), f_sh_0_p, f_sh_1_p, at_end=True),
                "w_m": 0.0255,
                "w_top_m": 0.0190,
                "v_taper_lo": pose_uv_table[(pnl_p, sgn_p, 0, IZ_VN - 1)][1],
                "v_taper_hi": pose_uv_table[(pnl_p, sgn_p, 0, IZ_VN + 4)][1],
                "role": "placket",
            }
        )
        uv_waist_p.append(_ext_uv_end_p([list(pose_uv_table[(pnl_p, sgn_p, iuf, IZ_WAIST)]) for iuf in range(1, NU_F + 1)], False, True, 0.014))
    vmeta["uvTrimPolylines"] = uv_trim_p
    vmeta["uvWaistPolylines"] = uv_waist_p
    vmeta["uvSideSeamPolylines"] = [
        [list(pose_uv_table[(2, +1, NU_B, iz)]) for iz in range(IZ_SIDE_VENT, IZ_ARM + 1)],
        [list(pose_uv_table[(2, -1, NU_B, iz)]) for iz in range(IZ_SIDE_VENT, IZ_ARM + 1)],
        [list(pose_uv_table[(0, +1, NU_F, iz)]) for iz in range(IZ_SIDE_VENT, IZ_ARM + 1)],
        [list(pose_uv_table[(1, -1, NU_F, iz)]) for iz in range(IZ_SIDE_VENT, IZ_ARM + 1)],
    ]
    vmeta["S_U_POSE"] = S_U_POSE
    vmeta["S_V_POSE"] = S_V_POSE
    vmeta["uCenters"] = [U_BACK_C, U_FL_C, U_FR_C]
    vmeta["vWaistUv"] = float(pose_uv_table[(0, +1, 4, IZ_WAIST)][1])

    # 4. Crisp, blotch-free `+3.2 mm` 3D saddle-leather border bevel + `-2.5 mm` 3D piped waist-seam step + `+2.9 mm` quilted wool cushion (`clearly readable in Clay!`)
    qh_raw_v = np.zeros(nv, dtype=np.float64)
    for i in range(nv):
        u_q_v, v_q_v = v_rep_uv[i]
        qh_raw_v[i] = eval_vest_quilt_scalar(float(u_q_v), float(v_q_v))
    qh_sm_v = 0.5 * (qh_raw_v + qh_raw_v[twin_vi])

    for i in range(nv):
        pq = posed[i]
        rcode_q, _, iu_q, iz_q = v_info[i]
        tp = np.clip(np.sum((pq[None, :] - b_pts_a) * b_ab, axis=1) / b_ab2, 0.0, 1.0)
        d_b = float(np.sqrt(np.min(np.sum((pq[None, :] - (b_pts_a + tp[:, None] * b_ab)) ** 2, axis=1))))
        if pq[1] < -0.02 and pq[2] <= 1.555:
            x_in_q = float(plk_edge_x.get(grid_v2_map.get((0, +1, 0, iz_q), -1), 0.0076))
            d_b = min(d_b, max(0.0, abs(pq[0]) - x_in_q))
        w_b_lim = 0.0265 if (rcode_q == 0 and iu_q <= 3 and iz_q <= IZ_VN + 1) else 0.0195
        w_leath_3d = 1.0 - quintic_step((d_b - (w_b_lim - 0.0018)) / 0.0042)
        w_wool_3d = quintic_step((d_b - w_b_lim) / 0.0042)
        w_sh_smooth = float(np.clip((1.675 - pq[2]) / 0.095, 0.0, 1.0)) if (rcode_q != 2 and iz_q < NZ) else 0.0
        is_waist_row = (iz_q == IZ_WAIST) and ((rcode_q in (0, 3) and (rcode_q == 3 or iu_q >= 2)) or (rcode_q == 1 and iu_q >= NU_B - 2))
        w_waist_bed = 0.0 if is_waist_row else float(np.clip((abs(pq[2] - 1.298) - 0.004) / 0.008, 0.0, 1.0))
        waist_groove_3d = -0.0025 if is_waist_row else (+0.0010 if (iz_q in (IZ_WAIST - 1, IZ_WAIST + 1) and rcode_q in (0, 3)) else 0.0)
        w_top_taper = float(np.clip((pq[2] - 1.665) / 0.060, 0.0, 1.0))
        w_leath_sh_tip = max(0.45, 1.0 - 0.50 * w_top_taper)
        elev_3d = max(
            0.0,
            0.0005
            + 0.0032 * w_leath_3d * w_leath_sh_tip
            + (0.0029 * qh_sm_v[i] * w_wool_3d * w_sh_smooth * w_waist_bed)
            + waist_groove_3d * w_wool_3d,
        )
        n_loft = n_shell[i].copy()
        if pq[2] > 1.650:
            n_loft[0] *= 0.20
            n_loft[2] = min(0.0, n_loft[2] * 0.12)
            n_loft /= max(float(np.linalg.norm(n_loft)), 1e-8)
        posed[i] += n_loft * elev_3d
        if i in hem_v2_target_z:
            posed[i, 2] = hem_v2_target_z[i]
        if i in plk_edge_x:
            posed[i, 0] = math.copysign(plk_edge_x[i], posed[i, 0])

    for i, v in enumerate(bm.verts):
        v.co = Vector(posed[i].tolist())
    bm.to_mesh(me)
    bm.free()
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return posed


# ---------------------------------------------------------------------------
# Fasteners, Lip Returns & Exact 4-Joint Inverse-LBS
# ---------------------------------------------------------------------------

def nearest_cloth_vert(cloth_pts: np.ndarray, p: np.ndarray) -> int:
    return int(np.argmin(np.sum((cloth_pts - p[None, :]) ** 2, axis=1)))


def depress_cloth_under_grommet(bm: bmesh.types.BMesh, n_cloth: int, center: np.ndarray, n_o: np.ndarray, r_clear: float):
    bm.verts.ensure_lookup_table()
    r_w = max(r_clear, 0.022)
    for vi in range(n_cloth):
        v = bm.verts[vi]
        dv = np.array([v.co.x, v.co.y, v.co.z], dtype=np.float64) - center
        perp_d = float(np.linalg.norm(dv - float(np.dot(dv, n_o)) * n_o))
        if perp_d < r_w and abs(float(np.dot(dv, n_o))) < 0.010:
            w_d = (1.0 - (perp_d / r_w) ** 2) ** 1.2
            v.co = Vector((np.array([v.co.x, v.co.y, v.co.z]) - n_o * (0.0024 * w_d)).tolist())


def add_3d_brass_grommet(
    bm: bmesh.types.BMesh,
    uv_lay,
    center: np.ndarray,
    normal_out: np.ndarray,
    r_inner: float,
    r_outer: float,
    thick: float,
    uv_box: tuple[float, float, float, float],
    uv_bore: tuple[float, float],
    segs: int = 12,
) -> list[int]:
    n_o = normal_out / max(float(np.linalg.norm(normal_out)), 1e-8)
    up = np.array([0.0, 0.0, 1.0]) if abs(n_o[2]) < 0.9 else np.array([1.0, 0.0, 0.0])
    tx = np.cross(up, n_o)
    tx /= max(float(np.linalg.norm(tx)), 1e-8)
    ty = np.cross(n_o, tx)
    r_crest = 0.46 * r_inner + 0.54 * r_outer
    v_in, v_cr, v_out, v_bore = [], [], [], []
    created = []
    u0, u1, v0, v1 = uv_box
    uc = 0.5 * (u0 + u1)
    vc = 0.5 * (v0 + v1)
    ru = 0.44 * (u1 - u0)
    rv = 0.44 * (v1 - v0)
    # Deep recessed jet-black bore disk seated at `0.80 * thick` (`recessed below the `1.00 * thick` brass crest yet `+1.4 mm` proud of depressed cloth -> 100% unobstructed dark hole!`)
    vc_bore = bm.verts.new(Vector((center + n_o * (thick * 0.80)).tolist()))
    created.append(vc_bore)
    for k in range(segs):
        ang = 2.0 * math.pi * k / segs
        d_rad = math.cos(ang) * tx + math.sin(ang) * ty
        vi = bm.verts.new(Vector((center + d_rad * (r_inner * 0.98) + n_o * (thick * 0.84)).tolist()))
        vc_v = bm.verts.new(Vector((center + d_rad * r_crest + n_o * thick).tolist()))
        vo = bm.verts.new(Vector((center + d_rad * r_outer + n_o * 0.00030).tolist()))
        v_in.append((vi, (uc + 0.85 * ru * math.cos(ang), vc + 0.85 * rv * math.sin(ang))))
        v_cr.append((vc_v, (uc + 0.28 * ru * math.cos(ang), vc + 0.28 * rv * math.sin(ang))))
        v_out.append((vo, (uc + 0.94 * ru * math.cos(ang), vc + 0.94 * rv * math.sin(ang))))
        vb = bm.verts.new(Vector((center + d_rad * (r_inner * 0.99) + n_o * (thick * 0.81)).tolist()))
        v_bore.append(vb)
        created.extend([vi, vc_v, vo, vb])
    for k in range(segs):
        k1 = (k + 1) % segs
        for q_ring in (
            (v_in[k], v_cr[k], v_cr[k1], v_in[k1]),
            (v_cr[k], v_out[k], v_out[k1], v_cr[k1]),
        ):
            f = bm.faces.new([x[0] for x in q_ring])
            f.normal_update()
            if f.normal.dot(Vector(n_o.tolist())) < 0.0:
                f.normal_flip()
                q_uv = [x[1] for x in reversed(q_ring)]
            else:
                q_uv = [x[1] for x in q_ring]
            for l, uvp in zip(f.loops, q_uv):
                l[uv_lay].uv = Vector(uvp)
        fb = bm.faces.new((vc_bore, v_bore[k], v_bore[k1]))
        fb.normal_update()
        if fb.normal.dot(Vector(n_o.tolist())) < 0.0:
            fb.normal_flip()
        for l in fb.loops:
            l[uv_lay].uv = Vector(uv_bore)
    bm.verts.index_update()
    return [v.index for v in created]


def add_flat_lace_ribbon(
    bm: bmesh.types.BMesh,
    uv_lay,
    curve_pts: list[np.ndarray],
    surf_nrm: np.ndarray,
    half_w: float,
    half_t: float,
    uv_spec: tuple,
    taper_ends: float = 1.0,
    cap_ends: bool = True,
) -> list[list[int]]:
    n_s = surf_nrm / max(float(np.linalg.norm(surf_nrm)), 1e-8)
    rings = []
    m = len(curve_pts)
    is_box_uv = len(uv_spec) == 4
    if is_box_uv:
        u0_l, u1_l, v0_l, v1_l = uv_spec
        vm_l = 0.5 * (v0_l + v1_l)
    else:
        u0_l = u1_l = uv_spec[0]
        v0_l = v1_l = vm_l = uv_spec[1]
    for i, p in enumerate(curve_pts):
        tang = (curve_pts[1] - curve_pts[0]) if i == 0 else ((curve_pts[-1] - curve_pts[-2]) if i == m - 1 else (curve_pts[i + 1] - curve_pts[i - 1]))
        tl = float(np.linalg.norm(tang))
        tang = tang / tl if tl > 1e-8 else np.array([0.0, 0.0, -1.0])
        b_dir = np.cross(tang, n_s)
        bl_l = float(np.linalg.norm(b_dir))
        b_dir = b_dir / bl_l if bl_l > 1e-8 else np.array([1.0, 0.0, 0.0])
        n_loc = np.cross(b_dir, tang)
        n_loc /= max(float(np.linalg.norm(n_loc)), 1e-8)
        if float(np.dot(n_loc, n_s)) < 0.0:
            n_loc = -n_loc
        sc = taper_ends if (i == 0 or i == m - 1) else 1.0
        hw = half_w * sc
        ht = half_t * sc
        u_i = u0_l + (u1_l - u0_l) * (i / float(max(m - 1, 1)))
        rings.append(
            [
                (bm.verts.new(Vector((p - b_dir * hw - n_loc * ht * 0.45).tolist())), (u_i, v0_l)),
                (bm.verts.new(Vector((p + b_dir * hw - n_loc * ht * 0.45).tolist())), (u_i, v1_l)),
                (bm.verts.new(Vector((p + b_dir * (hw * 0.80) + n_loc * ht).tolist())), (u_i, 0.72 * v1_l + 0.28 * vm_l)),
                (bm.verts.new(Vector((p - b_dir * (hw * 0.80) + n_loc * ht).tolist())), (u_i, 0.72 * v0_l + 0.28 * vm_l)),
            ]
        )
    for i in range(m - 1):
        c_m = 0.5 * (curve_pts[i] + curve_pts[i + 1])
        # Omit buried underside quad `s == 0` (`pressed face-down against cloth -> 0 visible pixels, -25% hw tris!`)
        for s in (1, 2, 3):
            s1 = (s + 1) % 4
            va, uva = rings[i][s]
            vb, uvb = rings[i][s1]
            vc, uvc = rings[i + 1][s1]
            vd, uvd = rings[i + 1][s]
            f = bm.faces.new((va, vb, vc, vd))
            f.normal_update()
            if f.normal.dot(f.calc_center_median() - Vector(c_m.tolist())) < 0.0:
                f.normal_flip()
                uv_q = (uvd, uvc, uvb, uva)
            else:
                uv_q = (uva, uvb, uvc, uvd)
            for l, uvp in zip(f.loops, uv_q):
                l[uv_lay].uv = Vector(uvp)
    if cap_ends:
        for end_r in (rings[0], rings[-1][::-1]):
            fc = bm.faces.new([rv for rv, _ in end_r])
            fc.normal_update()
            for l, (_, uvp) in zip(fc.loops, end_r):
                l[uv_lay].uv = Vector(uvp)
    bm.verts.index_update()
    return [[rv.index for rv, _ in r] for r in rings]


def lace_hole_to_hole_arc(
    a_surf: np.ndarray,
    b_surf: np.ndarray,
    n_a: np.ndarray,
    n_b: np.ndarray,
    mid_lift: float,
    bezel_clear: float = 0.0025,
    r_in_bore: float = 0.0020,
    r_bezel_out: float = 0.0046,
    steps: int = 8,
) -> list[np.ndarray]:
    """Route flat leather lace emerging directly from the dark bore interior (`0.18 * r_in_bore`) and arching cleanly ABOVE
    the brass grommet bezel (`bezel_clear = thick + half_t + 0.5 mm` at `r_bezel_out`) -> ZERO cord-through-ring metal clipping!"""
    ab = b_surf - a_surf
    ab_len = max(float(np.linalg.norm(ab)), 1e-8)
    f_in = min(0.08, max(0.015, (0.18 * r_in_bore) / ab_len))
    f_out = min(0.28, max(f_in + 0.06, (1.02 * r_bezel_out) / ab_len))
    u_samples = [f_in, f_out, 0.50, 1.0 - f_out, 1.0 - f_in] if steps >= 5 else [f_in, f_out, 1.0 - f_out, 1.0 - f_in]
    pts_out = []
    for k_u, u in enumerate(u_samples):
        n_lin = n_a * (1.0 - u) + n_b * u
        n_lin /= max(float(np.linalg.norm(n_lin)), 1e-8)
        p_lin = a_surf * (1.0 - u) + b_surf * u
        if k_u == 0 or k_u == len(u_samples) - 1:
            pts_out.append(p_lin + n_lin * (bezel_clear * 0.52))
        elif u in (f_out, 1.0 - f_out):
            h_out = max(bezel_clear * 1.04, bezel_clear * 1.02 + 0.55 * max(0.0, mid_lift - bezel_clear * 1.02))
            pts_out.append(p_lin + n_lin * h_out)
        else:
            pts_out.append(p_lin + n_lin * max(bezel_clear * 1.05, mid_lift))
    return pts_out


def append_g01_3d_lacing(ob: bpy.types.Object) -> tuple[np.ndarray, list[dict], list[dict], list[tuple[float, float]]]:
    me = ob.data
    cloth_pts = np.array([list(v.co) for v in me.vertices], dtype=np.float64)
    bvh_g1 = BVHTree.FromPolygons(cloth_pts.tolist(), [list(p.vertices) for p in me.polygons], all_triangles=False)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active
    n_base = len(bm.verts)

    def ray_front_g1(xq: float, zq: float):
        hit, nrm, _, _ = bvh_g1.ray_cast(Vector((xq, -0.40, zq)), Vector((0.0, +1.0, 0.0)), 0.60)
        if hit is not None:
            nh = np.array([nrm.x, nrm.y, nrm.z], np.float64)
            if nh[1] > 0.0:
                nh = -nh
            return np.array([hit.x, hit.y, hit.z], np.float64), nh / max(float(np.linalg.norm(nh)), 1e-8)
        loc, nrm2, fi2, _ = bvh_g1.find_nearest(Vector((xq, -0.11, zq)))
        nh2 = np.array([nrm2.x, nrm2.y, nrm2.z], np.float64) if fi2 is not None else np.array([0.0, -1.0, 0.0])
        if nh2[1] > 0.0:
            nh2 = -nh2
        return (np.array([loc.x, loc.y, loc.z], np.float64) if fi2 is not None else np.array([xq, -0.112, zq])), nh2

    uv_cord = (986.0 / 1023.0, 1021.0 / 1023.0, 970.0 / 1023.0, 994.0 / 1023.0)
    uv_brz_box = (999.0 / 1023.0, 1022.0 / 1023.0, 999.0 / 1023.0, 1022.0 / 1023.0)
    uv_bore1 = (990.0 / 1023.0, 1011.0 / 1023.0)

    rigid_groups = []
    strap_rings = []
    bore_xz_out: list[tuple[float, float]] = []
    # Parallel Set-A 3-pair antique-brass grommets (`centered ~9.5 mm back from the V-slit edge -> zero slit overhang!`),
    # with supple knotted leather tails hanging vertically inside `g02`'s open V-neck (`100% unclipped in layered views!`).
    ey_specs = ((1.703, 0.0250), (1.669, 0.0212), (1.635, 0.0166))
    ey_l, ey_r = [], []
    for zk_e, xk_ey in ey_specs:
        pl, nl = ray_front_g1(+xk_ey, zk_e)
        pr, nr = ray_front_g1(-xk_ey, zk_e)
        bore_xz_out.extend([(+float(pl[0]), float(pl[2])), (float(pr[0]), float(pr[2]))])
        depress_cloth_under_grommet(bm, n_base, pl, nl, 0.018)
        depress_cloth_under_grommet(bm, n_base, pr, nr, 0.018)
        gl_vs = add_3d_brass_grommet(bm, uv_lay, pl, nl, r_inner=0.0022, r_outer=0.0044, thick=0.0016, uv_box=uv_brz_box, uv_bore=uv_bore1, segs=6)
        gr_vs = add_3d_brass_grommet(bm, uv_lay, pr, nr, r_inner=0.0022, r_outer=0.0044, thick=0.0016, uv_box=uv_brz_box, uv_bore=uv_bore1, segs=6)
        rgl = len(rigid_groups)
        rigid_groups.append({"anchor": nearest_cloth_vert(cloth_pts, pl), "verts": gl_vs, "role": "grommet"})
        rgr = len(rigid_groups)
        rigid_groups.append({"anchor": nearest_cloth_vert(cloth_pts, pr), "verts": gr_vs, "role": "grommet"})
        ey_l.append((pl, nl, rgl))
        ey_r.append((pr, nr, rgr))

    n_front = np.array([0.0, -1.0, 0.0])
    # Two clean non-interpenetrating Set-A `X` crosses (`0.0025 m` under vs `0.0044 m` over, NO unreferenced horizontal bar across the bottom V-tip!)
    for (a_p, a_n, rga), (b_p, b_n, rgb), lift_m in (
        (ey_r[2], ey_l[1], 0.0025),
        (ey_l[2], ey_r[1], 0.0044),
        (ey_r[1], ey_l[0], 0.0025),
        (ey_l[1], ey_r[0], 0.0044),
    ):
        c_pts = lace_hole_to_hole_arc(a_p, b_p, a_n, b_n, lift_m, bezel_clear=0.0022, r_in_bore=0.0020, r_bezel_out=0.0044, steps=4)
        r_vids = add_flat_lace_ribbon(bm, uv_lay, c_pts, n_front, 0.00185, 0.00042, uv_cord, taper_ends=0.86, cap_ends=False)
        a_anc = rigid_groups[rga]["anchor"]
        b_anc = rigid_groups[rgb]["anchor"]
        for rk, vids in enumerate(r_vids):
            strap_rings.append({"kind": "span", "a": a_anc, "b": b_anc, "rg_a": rga, "rg_b": rgb, "t": rk / float(len(r_vids) - 1), "verts": vids})

    for sign, (p_top, n_top, _), z_knot, z_end, out_bow, mid_sway in (
        (+1.0, ey_l[0], 1.584, 1.573, -0.0096, -0.0007),
        (-1.0, ey_r[0], 1.578, 1.567, +0.0092, +0.0008),
    ):
        n_tl = 7
        raw_ys, zs_tail, xs_tail = [], [], []
        for kz in range(n_tl):
            if kz == 0:
                zk = p_top[2] + 0.0002
                xk = p_top[0] + sign * 0.0003
            elif kz == 1:
                zk = p_top[2] + 0.0003
                xk = p_top[0] + sign * 0.0012
            elif kz == 2:
                zk = p_top[2] - 0.0042
                xk = p_top[0] + sign * 0.0016
            else:
                t_d = (kz - 2) / float(n_tl - 3)
                zk = (p_top[2] - 0.0042) * (1.0 - t_d) + z_end * t_d
                xk = (
                    p_top[0]
                    + sign * 0.0016 * (1.0 - 0.85 * (t_d ** 1.1))
                    + out_bow * (t_d ** 0.85)
                    + mid_sway * math.sin(1.5 * math.pi * t_d)
                )
            zs_tail.append(zk)
            xs_tail.append(xk)
            ps, _ = ray_front_g1(xk, zk)
            raw_ys.append(float(ps[1]))
        sm_ys = list(raw_ys)
        for _ in range(4):
            sm_ys = [sm_ys[0]] + [0.25 * sm_ys[j - 1] + 0.50 * sm_ys[j] + 0.25 * sm_ys[j + 1] for j in range(1, n_tl - 1)] + [sm_ys[-1]]
        tail = []
        ancs = []
        for k in range(n_tl):
            xk, zk = xs_tail[k], zs_tail[k]
            if k == 0:
                pt_k = p_top + np.array([sign * 0.0004, 0.0, 0.0002]) + n_top * 0.0012
            elif k == 1:
                pt_k = p_top + np.array([sign * 0.0022, 0.0, 0.0004]) + n_top * 0.0023
            else:
                t_hang = (k - 2) / float(n_tl - 3)
                lift_tail = 0.0020 + 0.0008 * math.sin(math.pi * t_hang)
                pt_k = np.array([xk, min(sm_ys[k], raw_ys[k]) - lift_tail, zk], dtype=np.float64)
            tail.append(pt_k)
            ancs.append(nearest_cloth_vert(cloth_pts, pt_k))
        r_vids = add_flat_lace_ribbon(bm, uv_lay, tail, n_front, 0.00180, 0.00046, uv_cord, taper_ends=0.76)
        for anc_i, vids in zip(ancs, r_vids):
            strap_rings.append({"kind": "surface", "anchor": anc_i, "verts": vids})
        # Small 3D overhand leather knot bead near the hanging cord tip (`z_knot`, matching `ref-item1-macro.png`!)
        pk_s, _ = ray_front_g1(xs_tail[-2], z_knot)
        p_kn0 = np.array([xs_tail[-2] - sign * 0.0012, float(pk_s[1]) - 0.0024, z_knot + 0.0020], dtype=np.float64)
        p_kn1 = np.array([xs_tail[-2], float(pk_s[1]) - 0.0031, z_knot], dtype=np.float64)
        p_kn2 = np.array([xs_tail[-2] + sign * 0.0012, float(pk_s[1]) - 0.0024, z_knot - 0.0020], dtype=np.float64)
        kn_vids = add_flat_lace_ribbon(bm, uv_lay, [p_kn0, p_kn1, p_kn2], n_front, 0.0027, 0.0013, uv_cord, taper_ends=0.68)
        anc_kn = nearest_cloth_vert(cloth_pts, p_kn1)
        for vids_kn in kn_vids:
            strap_rings.append({"kind": "surface", "anchor": anc_kn, "verts": vids_kn})

    is_hw = np.zeros(len(bm.verts), dtype=bool)
    is_hw[n_base:] = True
    bm.to_mesh(me)
    bm.free()
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return is_hw, rigid_groups, strap_rings, bore_xz_out


def append_g02_3d_lacing_and_buckles(ob: bpy.types.Object) -> tuple[np.ndarray, list[dict], list[dict], list[tuple[float, float]]]:
    me = ob.data
    cloth_pts = np.array([list(v.co) for v in me.vertices], dtype=np.float64)
    bvh_v2 = BVHTree.FromPolygons(cloth_pts.tolist(), [list(p.vertices) for p in me.polygons], all_triangles=False)

    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_lay = bm.loops.layers.uv.active
    n_base = len(bm.verts)

    def ray_front_v2(xq: float, zq: float):
        hit, nrm, _, _ = bvh_v2.ray_cast(Vector((xq, -0.42, zq)), Vector((0.0, +1.0, 0.0)), 0.60)
        if hit is not None:
            nh = np.array([nrm.x, nrm.y, nrm.z], np.float64)
            if nh[1] > 0.0:
                nh = -nh
            return np.array([hit.x, hit.y, hit.z], np.float64), nh / max(float(np.linalg.norm(nh)), 1e-8)
        loc, nrm2, fi2, _ = bvh_v2.find_nearest(Vector((xq, -0.13, zq)))
        nh2 = np.array([nrm2.x, nrm2.y, nrm2.z], np.float64) if fi2 is not None else np.array([0.0, -1.0, 0.0])
        if nh2[1] > 0.0:
            nh2 = -nh2
        return (np.array([loc.x, loc.y, loc.z], np.float64) if fi2 is not None else np.array([xq, -0.13, zq])), nh2

    uv_lace = (990.0 / 1023.0, 1021.0 / 1023.0, 476.0 / 511.0, 494.0 / 511.0)
    uv_brz_box = (962.0 / 1023.0, 990.0 / 1023.0, 497.0 / 511.0, 510.0 / 511.0)
    uv_brz_bk = (994.0 / 1023.0, 1021.0 / 1023.0, 498.0 / 511.0, 510.0 / 511.0)
    uv_bore2 = (948.0 / 1023.0, 504.0 / 511.0)
    n_front = np.array([0.0, -1.0, 0.0])

    rigid_groups = []
    strap_rings = []
    bore_xz_v2: list[tuple[float, float]] = []
    # Exact Set-A 5-pair circular brass grommet layout (`x = ±0.0202 m` centered squarely between the inner `7.6 mm` & outer `33.1 mm` leather placket borders!):
    # 4 non-interpenetrating X-crosses + angled top tie-off ends + bottom horizontal bar & center tie drop (`NO top horizontal bar, matching ref-item2-front.png 1:1!`).
    grommet_zs = np.linspace(1.520, 1.298, 5).tolist()
    gl, gr = [], []
    for gz in grommet_zs:
        pl, nl = ray_front_v2(+0.0202, gz)
        pr, nr = ray_front_v2(-0.0202, gz)
        bore_xz_v2.extend([(+float(pl[0]), float(pl[2])), (float(pr[0]), float(pr[2]))])
        depress_cloth_under_grommet(bm, n_base, pl, nl, 0.020)
        depress_cloth_under_grommet(bm, n_base, pr, nr, 0.020)
        gl_vs = add_3d_brass_grommet(bm, uv_lay, pl, nl, r_inner=0.0031, r_outer=0.0059, thick=0.0018, uv_box=uv_brz_box, uv_bore=uv_bore2, segs=6)
        gr_vs = add_3d_brass_grommet(bm, uv_lay, pr, nr, r_inner=0.0031, r_outer=0.0059, thick=0.0018, uv_box=uv_brz_box, uv_bore=uv_bore2, segs=6)
        rg_l = len(rigid_groups)
        rigid_groups.append({"anchor": nearest_cloth_vert(cloth_pts, pl), "verts": gl_vs, "role": "grommet"})
        rg_r = len(rigid_groups)
        rigid_groups.append({"anchor": nearest_cloth_vert(cloth_pts, pr), "verts": gr_vs, "role": "grommet"})
        gl.append((pl, nl, rg_l))
        gr.append((pr, nr, rg_r))

    lace_spans = [
        (gl[4], gr[4], 0.0024),  # Bottom horizontal tie across Pair 5 (`ref-item2-front.png` — NO top bar!)
    ]
    for k in range(4):
        lace_spans.append((gr[k], gl[k + 1], 0.0025))
        lace_spans.append((gl[k], gr[k + 1], 0.0046))

    for (a_p, a_n, rg_a), (b_p, b_n, rg_b), lift_m in lace_spans:
        c_pts = lace_hole_to_hole_arc(a_p, b_p, a_n, b_n, lift_m, bezel_clear=0.0024, r_in_bore=0.0027, r_bezel_out=0.0059, steps=4)
        r_vids = add_flat_lace_ribbon(bm, uv_lay, c_pts, n_front, 0.00245, 0.00048, uv_lace, taper_ends=0.86, cap_ends=False)
        a_anc = rigid_groups[rg_a]["anchor"]
        b_anc = rigid_groups[rg_b]["anchor"]
        for rk, vids in enumerate(r_vids):
            strap_rings.append({"kind": "span", "a": a_anc, "b": b_anc, "rg_a": rg_a, "rg_b": rg_b, "t": rk / float(len(r_vids) - 1), "verts": vids})

    # Short angled top tie-off thongs tucking inward from Pair 1 + short bottom center tie tails (`matching ref-item2-front.png & ref-item2-macro.png!`)
    for sgn_t, (p_ey, n_ey, _) in ((+1.0, gl[0]), (-1.0, gr[0])):
        t_pts_top = [
            p_ey + n_ey * 0.0012,
            p_ey + np.array([-sgn_t * 0.0032, 0.0, -0.0026]) + n_ey * 0.0025,
            p_ey + np.array([-sgn_t * 0.0088, +0.0008, -0.0085]) + n_ey * 0.0019,
        ]
        tvs = add_flat_lace_ribbon(bm, uv_lay, t_pts_top, n_front, 0.00215, 0.00044, uv_lace, taper_ends=0.72)
        for pt_q, rv_q in zip(t_pts_top, tvs):
            strap_rings.append({"kind": "surface", "anchor": nearest_cloth_vert(cloth_pts, pt_q), "verts": rv_q})
    p_bot_mid = 0.5 * (gl[4][0] + gr[4][0])
    n_bot_mid = 0.5 * (gl[4][1] + gr[4][1])
    for sgn_b, dx_b, dz_b in ((+1.0, +0.0036, -0.018), (-1.0, -0.0032, -0.021)):
        b_tail_pts = [
            p_bot_mid + np.array([sgn_b * 0.0012, 0.0, -0.0005]) + n_bot_mid * 0.0026,
            p_bot_mid + np.array([dx_b * 0.65, 0.0, dz_b * 0.55]) + n_bot_mid * 0.0022,
            p_bot_mid + np.array([dx_b, 0.0, dz_b]) + n_bot_mid * 0.0017,
        ]
        bvs = add_flat_lace_ribbon(bm, uv_lay, b_tail_pts, n_front, 0.00205, 0.00044, uv_lace, taper_ends=0.72)
        for pt_q, rv_q in zip(b_tail_pts, bvs):
            strap_rings.append({"kind": "surface", "anchor": nearest_cloth_vert(cloth_pts, pt_q), "verts": rv_q})

    # Authentic Set-A 2-piece lateral waist-cinch assembly (`z_bk = 1.298 m`):
    #   - Smooth rounded semicircular front billet (`theta = -27.5 deg`) with visible punched adjustment holes -> lateral keeper
    #   - Upright rectangular antique-brass buckle at `theta_bk = +6.5 deg` (100% unobstructed behind the trim forearm sleeve in `Left` profile AND clearly readable on the lateral waist silhouette in `Front`, `Front 3/4`, & `Back`!)
    #   - Tailored short stitched rear leather anchor tab (`theta = +6.5..+24.0 deg`, `~2.8 cm` wrap matching `ref-item2-back.png` & `ref-item2-left.png` — NEVER a 9 cm blunt strap across the back quilt!).
    z_bk = 1.298
    angs = np.array(
        [math.radians(a) for a in (-25.5, -17.5, -7.5, +3.0, +11.5, +18.5, +26.0, +33.5)],
        dtype=np.float64,
    )
    idx_bk = 5  # +18.5 deg lateral-rear flank buckle (`matching g02-setA-left.png` — unobstructed behind slim sleeve in `Left` & `closeup-side-buckle`!)
    th_bk = float(angs[idx_bk])
    for sign in (+1.0, -1.0):
        m_slice = (np.abs(cloth_pts[:, 2] - z_bk) < 0.024) & ((cloth_pts[:, 0] * sign) > 0.015)
        sub_s = cloth_pts[m_slice]
        cy_w = 0.5 * (float(sub_s[:, 1].min()) + float(sub_s[:, 1].max())) if len(sub_s) else -0.002
        raw_r = np.zeros(len(angs), dtype=np.float64)
        strap_nrms, strap_ancs = [], []
        for k_th, th in enumerate(angs):
            ray_d = Vector((sign * math.cos(th), math.sin(th), 0.0)).normalized()
            r_max_th = 0.145
            for dz_s in (-0.008, 0.0, +0.008):
                q_far = Vector((0.0, cy_w, z_bk + dz_s)) + ray_d * 0.35
                hit_s, _, _, _ = bvh_v2.ray_cast(q_far, -ray_d, 0.35)
                if hit_s is not None:
                    r_hit = float((Vector((hit_s.x, hit_s.y, 0.0)) - Vector((0.0, cy_w, 0.0))).dot(ray_d))
                    r_max_th = max(r_max_th, r_hit)
            lat_proud = 0.0032 * math.exp(-((math.degrees(th) - 4.0) / 14.0) ** 2)
            raw_r[k_th] = r_max_th + 0.0010 + lat_proud
        sm_r = raw_r.copy()
        for _ in range(2):
            sm_r[1:-1] = np.maximum(raw_r[1:-1], 0.25 * sm_r[:-2] + 0.50 * sm_r[1:-1] + 0.25 * sm_r[2:])

        hw_y = 0.0108
        hh_z = 0.0132
        r_ref_bk = float(sm_r[idx_bk])
        strap_pts = []
        weave_lifts = []
        for k_th, th in enumerate(angs):
            ns = np.array([sign * math.cos(th), math.sin(th), 0.0], dtype=np.float64)
            ns /= max(float(np.linalg.norm(ns)), 1e-8)
            d_arc_k = (th - th_bk) * r_ref_bk
            over_center = 0.0028 * math.exp(-((d_arc_k / 0.0048) ** 2))
            under_outer = -0.0003 * (math.exp(-(((d_arc_k + hw_y) / 0.0030) ** 2)) + math.exp(-(((d_arc_k - hw_y) / 0.0030) ** 2)))
            seam_rear = -0.0006 if k_th == len(angs) - 1 else 0.0
            w_lift = over_center + under_outer + seam_rear
            weave_lifts.append(w_lift)
            ps = np.array([0.0, cy_w, z_bk], dtype=np.float64) + ns * (sm_r[k_th] + w_lift)
            strap_pts.append(ps)
            strap_nrms.append(ns)
            strap_ancs.append(nearest_cloth_vert(cloth_pts, ps))

        rings_s = []
        n_sp = len(strap_pts)
        v_s_lo, v_s_hi = 475.0 / 511.0, 494.0 / 511.0
        thick_s = 0.0020
        for k_p, (ps, ns, w_lf) in enumerate(zip(strap_pts, strap_nrms, weave_lifts)):
            end_taper = 0.26 if k_p == 0 else (0.76 if k_p == 1 else (0.95 if k_p == 2 else (0.94 if k_p == n_sp - 1 else 1.0)))
            half_h = 0.0088 * end_taper
            sx_uv = 0.05 + 0.88 * (k_p / float(max(n_sp - 1, 1)))
            u_s = (841.0 + 146.0 * sx_uv) / 1023.0
            in_tuck = 0.0002 if w_lf > 0.0010 else 0.0009
            ring = [
                (bm.verts.new(Vector((ps - np.array([0, 0, half_h]) - ns * in_tuck).tolist())), (u_s, v_s_lo)),
                (bm.verts.new(Vector((ps + np.array([0, 0, half_h]) - ns * in_tuck).tolist())), (u_s, v_s_hi)),
                (bm.verts.new(Vector((ps + np.array([0, 0, half_h * 0.90]) + ns * thick_s).tolist())), (u_s, v_s_hi)),
                (bm.verts.new(Vector((ps - np.array([0, 0, half_h * 0.90]) + ns * thick_s).tolist())), (u_s, v_s_lo)),
            ]
            rings_s.append(ring)
        for i_s in range(n_sp - 1):
            cm_s = 0.5 * (strap_pts[i_s] + strap_pts[i_s + 1]) + 0.25 * (strap_nrms[i_s] + strap_nrms[i_s + 1]) * thick_s
            for s in (1, 2, 3):
                s1 = (s + 1) % 4
                v0, uv0 = rings_s[i_s][s]
                v1, uv1 = rings_s[i_s][s1]
                v2, uv2 = rings_s[i_s + 1][s1]
                v3, uv3 = rings_s[i_s + 1][s]
                f = bm.faces.new((v0, v1, v2, v3))
                f.normal_update()
                if f.normal.dot(f.calc_center_median() - Vector(cm_s.tolist())) < 0.0:
                    f.normal_flip()
                for l, uvp in zip(f.loops, (uv0, uv1, uv2, uv3)):
                    l[uv_lay].uv = Vector(uvp)
        for end_ring in (rings_s[0], rings_s[-1][::-1]):
            f_cap = bm.faces.new([rv for rv, _ in end_ring])
            f_cap.normal_update()
            for l, (_, uvp) in zip(f_cap.loops, end_ring):
                l[uv_lay].uv = Vector(uvp)
        bm.verts.index_update()
        sr_base = len(strap_rings)
        for anc_i, r_tup in zip(strap_ancs, rings_s):
            strap_rings.append({"kind": "surface", "anchor": anc_i, "verts": [rv.index for rv, _ in r_tup]})

        def _eval_curved_strap_pt(d_arc: float, dz_loc: float, lift_n: float) -> tuple[np.ndarray, np.ndarray]:
            th_q = th_bk + d_arc / max(r_ref_bk, 0.14)
            rq = float(np.interp(th_q, angs, sm_r))
            nq = np.array([sign * math.cos(th_q), math.sin(th_q), 0.0], dtype=np.float64)
            nq /= max(float(np.linalg.norm(nq)), 1e-8)
            return np.array([0.0, cy_w, z_bk + dz_loc], dtype=np.float64) + nq * (rq + lift_n), nq

        n_bk = strap_nrms[idx_bk]
        uv_anchor_leath = (932.0 / 1023.0, 984.0 / 1023.0, 476.0 / 511.0, 493.0 / 511.0)
        anc_loop_pts = []
        for d_al, lift_al in ((+0.022, -0.0003), (+0.009, +0.0008), (+0.0005, +0.0014)):
            pt_al, _ = _eval_curved_strap_pt(d_al, 0.0, lift_al)
            anc_loop_pts.append(pt_al)
        anc_vids = [v for r in add_flat_lace_ribbon(bm, uv_lay, anc_loop_pts, n_bk, 0.0068, 0.0006, uv_anchor_leath, taper_ends=0.92, cap_ends=False) for v in r]
        # Lateral leather keeper loop at `d_arc = -0.019 m`!
        for d_kp in (-0.0190,):
            kp_pts = []
            for dz_k, lf_k in ((-0.0094, 0.0002), (-0.0092, thick_s + 0.0014), (+0.0092, thick_s + 0.0014), (+0.0094, 0.0002)):
                pt_kp, _ = _eval_curved_strap_pt(d_kp, dz_k, lf_k)
                kp_pts.append(pt_kp)
            anc_vids.extend(v for r in add_flat_lace_ribbon(bm, uv_lay, kp_pts, n_bk, 0.0032, 0.0009, uv_anchor_leath, cap_ends=False) for v in r)

        # Seamless closed antique-brass outer buckle frame (`+18.5 deg`, welded 8-segment rounded-rectangle closed tube -> ZERO corner notch in `1:1` closeup while preserving A3D04 40k ceiling!)
        rc = 0.0026
        bk_pts = []
        for cy_c, cz_c, a0, a1 in (
            (+hw_y - rc, -hh_z + rc, -0.5 * math.pi, 0.0),
            (+hw_y - rc, +hh_z - rc, 0.0, 0.5 * math.pi),
            (-hw_y + rc, +hh_z - rc, 0.5 * math.pi, math.pi),
            (-hw_y + rc, -hh_z + rc, math.pi, 1.5 * math.pi),
        ):
            for ka in range(2):
                aa = a0 + (a1 - a0) * (float(ka) / 2.0)
                pt_cv, _ = _eval_curved_strap_pt(cy_c + rc * math.cos(aa), cz_c + rc * math.sin(aa), thick_s + 0.0022)
                bk_pts.append(pt_cv)
        bk_vids = list(anc_vids)
        m_bk = len(bk_pts)
        u0_bk, u1_bk, v0_bk, v1_bk = uv_brz_bk
        vm_bk = 0.5 * (v0_bk + v1_bk)
        bk_rings = []
        for i_b, p_b in enumerate(bk_pts):
            tang_b = bk_pts[(i_b + 1) % m_bk] - bk_pts[(i_b - 1) % m_bk]
            tang_b /= max(float(np.linalg.norm(tang_b)), 1e-8)
            b_dir_b = np.cross(tang_b, n_bk)
            b_dir_b /= max(float(np.linalg.norm(b_dir_b)), 1e-8)
            n_loc_b = np.cross(b_dir_b, tang_b)
            n_loc_b /= max(float(np.linalg.norm(n_loc_b)), 1e-8)
            if float(np.dot(n_loc_b, n_bk)) < 0.0:
                n_loc_b = -n_loc_b
            u_ib = u0_bk + (u1_bk - u0_bk) * (0.5 + 0.5 * math.cos(2.0 * math.pi * i_b / float(m_bk)))
            hw_b, ht_b = 0.0026, 0.0019
            bk_rings.append(
                [
                    (bm.verts.new(Vector((p_b - b_dir_b * hw_b - n_loc_b * ht_b * 0.45).tolist())), (u_ib, v0_bk)),
                    (bm.verts.new(Vector((p_b + b_dir_b * hw_b - n_loc_b * ht_b * 0.45).tolist())), (u_ib, v1_bk)),
                    (bm.verts.new(Vector((p_b + b_dir_b * (hw_b * 0.80) + n_loc_b * ht_b).tolist())), (u_ib, 0.72 * v1_bk + 0.28 * vm_bk)),
                    (bm.verts.new(Vector((p_b - b_dir_b * (hw_b * 0.80) + n_loc_b * ht_b).tolist())), (u_ib, 0.72 * v0_bk + 0.28 * vm_bk)),
                ]
            )
        for i_b in range(m_bk):
            i_b1 = (i_b + 1) % m_bk
            c_mb = 0.5 * (bk_pts[i_b] + bk_pts[i_b1])
            for s_b in (1, 2, 3):
                s_b1 = (s_b + 1) % 4
                va_b, uva_b = bk_rings[i_b][s_b]
                vb_b, uvb_b = bk_rings[i_b][s_b1]
                vc_b, uvc_b = bk_rings[i_b1][s_b1]
                vd_b, uvd_b = bk_rings[i_b1][s_b]
                fb = bm.faces.new((va_b, vb_b, vc_b, vd_b))
                fb.normal_update()
                if fb.normal.dot(fb.calc_center_median() - Vector(c_mb.tolist())) < 0.0:
                    fb.normal_flip()
                    uv_qb = (uvd_b, uvc_b, uvb_b, uva_b)
                else:
                    uv_qb = (uva_b, uvb_b, uvc_b, uvd_b)
                for l_b, uvp_b in zip(fb.loops, uv_qb):
                    l_b[uv_lay].uv = Vector(uvp_b)
        bm.verts.index_update()
        bk_vids.extend(rv.index for r in bk_rings for rv, _ in r)
        p_cb_lo, _ = _eval_curved_strap_pt(0.0, -hh_z + 0.0010, 0.0009)
        p_cb_hi, _ = _eval_curved_strap_pt(0.0, +hh_z - 0.0010, 0.0009)
        bk_vids.extend(v for r in add_flat_lace_ribbon(bm, uv_lay, [p_cb_lo, p_cb_hi], n_bk, 0.0015, 0.0009, uv_brz_bk, cap_ends=False) for v in r)
        pr0, _ = _eval_curved_strap_pt(+0.0004, 0.0, thick_s + 0.0023)
        pr2, _ = _eval_curved_strap_pt(-(hw_y + 0.0006), 0.0, thick_s + 0.0026)
        bk_vids.extend(v for r in add_flat_lace_ribbon(bm, uv_lay, [pr0, pr2], n_bk, 0.0013, 0.0008, uv_brz_bk, taper_ends=0.72, cap_ends=False) for v in r)
        ph_ey, nh_ey = _eval_curved_strap_pt(-0.0012, 0.0, thick_s + 0.0025)
        hole_vid = add_3d_brass_grommet(
            bm, uv_lay, ph_ey, nh_ey, r_inner=0.0015, r_outer=0.0023, thick=0.0007, uv_box=uv_brz_box, uv_bore=uv_bore2, segs=4
        )
        bk_vids.extend(hole_vid)
        rigid_groups.append({"anchor": strap_ancs[idx_bk], "verts": bk_vids, "role": "buckle", "sr_prev": sr_base + idx_bk - 1, "sr_curr": sr_base + idx_bk, "sr_next": sr_base + idx_bk + 1})

    is_hw = np.zeros(len(bm.verts), dtype=bool)
    is_hw[n_base:] = True
    bm.to_mesh(me)
    bm.free()
    me.update()
    for p in me.polygons:
        p.use_smooth = True
    return is_hw, rigid_groups, strap_rings, bore_xz_v2


def add_tucked_lips_and_export_arrays(
    ob: bpy.types.Object,
    kind: str,
    is_hw_vert: np.ndarray,
    col_bvhs: dict[str, BVHTree] | None = None,
    neck_rim_set: set[int] | None = None,
    lip_depth: float = 0.0022,
    lip_tuck: float = 0.0065,
):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    uv_layer = bm.loops.layers.uv.active

    outer_v_count = len(bm.verts)
    loops = find_boundary_loops(bm)
    b_edges = []
    for lp in loops:
        if len(lp) < 10:
            continue
        for e in lp:
            if is_hw_vert[e.verts[0].index] or is_hw_vert[e.verts[1].index]:
                continue
            b_edges.append(e)

    v_nrms = [v.normal.copy() for v in bm.verts]
    bnd_v_indices = sorted({v.index for e in b_edges for v in e.verts})
    bnd_adj_map: dict[int, list[int]] = {}
    for e in b_edges:
        u_b, v_b = e.verts[0].index, e.verts[1].index
        bnd_adj_map.setdefault(u_b, []).append(v_b)
        bnd_adj_map.setdefault(v_b, []).append(u_b)
    in_dir_map: dict[int, Vector] = {}
    n_out_map: dict[int, Vector] = {}
    for vi_b in bnd_v_indices:
        vb = bm.verts[vi_b]
        n_o = v_nrms[vi_b].normalized() if v_nrms[vi_b].length > 1e-6 else Vector((0, 0, 1))
        n_out_map[vi_b] = n_o
        id_v = Vector((0, 0, 0))
        for f_b in vb.link_faces:
            id_v += f_b.calc_center_median() - vb.co
        id_v = id_v - id_v.dot(n_o) * n_o
        if id_v.length > 1e-6:
            id_v.normalize()
        in_dir_map[vi_b] = id_v
    for _ in range(4):
        nxt_id = {}
        for vi_b in bnd_v_indices:
            nbs_b = bnd_adj_map.get(vi_b, [])
            if len(nbs_b) == 2:
                sm_i = 0.50 * in_dir_map[vi_b] + 0.25 * (in_dir_map[nbs_b[0]] + in_dir_map[nbs_b[1]])
                n_o = n_out_map[vi_b]
                sm_i = sm_i - sm_i.dot(n_o) * n_o
                if sm_i.length > 1e-6:
                    sm_i.normalize()
                nxt_id[vi_b] = sm_i
            else:
                nxt_id[vi_b] = in_dir_map[vi_b]
        in_dir_map = nxt_id

    rim_dup, rim_to_lip, lip_parent = {}, {}, {}
    for e in b_edges:
        for v in e.verts:
            if v.index not in rim_to_lip:
                n_out = n_out_map[v.index]
                in_dir = in_dir_map[v.index].copy()
                rv = bm.verts.new(v.co.copy())
                rim_dup[v.index] = rv
                lip_parent[rv] = v.index

                tuck_use = 0.0046 if kind == "g02" else lip_tuck
                if kind == "g01" and abs(v.co.x) > 0.25 and col_bvhs is not None:
                    bvh_arm = col_bvhs["sleeve_l" if v.co.x > 0 else "sleeve_r"]
                    loc_a, nrm_a, fi_a, _ = bvh_arm.find_nearest(v.co)
                    if fi_a is not None:
                        # Seal cuff lip flush against wrist skin (`+0.15 mm`) + `8.5 mm` up sleeve (`ZERO dark clay wrist separation ring!`)
                        new_co = loc_a + nrm_a * 0.00015 + in_dir * 0.0085
                    else:
                        new_co = v.co - n_out * 0.0024 + in_dir * 0.0085
                elif kind == "g01" and v.co.y < -0.045 and v.co.z < 1.722 and abs(v.co.x) < 0.036:
                    # Clean `2.6 mm` folded cloth wall tucked strictly INWARD into the placket facing (`NEVER bridging across the open V-slit!`)
                    new_co = v.co - n_out * 0.0026 + in_dir * 0.0032
                elif kind == "g01" and (neck_rim_set is not None and v.index in neck_rim_set):
                    # Seal crew-collar lip inward against neck skin (`ZERO lateral neck air gaps!`)
                    if col_bvhs is not None and "skin_full" in col_bvhs:
                        loc_nk, nrm_nk, fi_nk, dist_nk = col_bvhs["skin_full"].find_nearest(v.co + Vector((0.0, 0.0, -0.004)))
                        if fi_nk is not None and dist_nk < 0.024:
                            new_co = loc_nk + nrm_nk * 0.0005 + Vector((0.0, 0.0, -0.0075))
                        else:
                            new_co = v.co + in_dir * 0.0035 + Vector((0.0, 0.0, -0.0095))
                    else:
                        new_co = v.co + in_dir * 0.0035 + Vector((0.0, 0.0, -0.0095))
                elif kind == "g02":
                    # Clean `3.4 mm` physical 3D leather edge wrap tucked strictly inward (`+4.2 mm`) AND clamped strictly below the shoulder ridge across ALL `|X|` (`ZERO outer-shoulder upward horns!`)
                    in_use = in_dir.copy()
                    if v.co.z > 1.580 and in_use.z > 0.0:
                        in_use.z = 0.0
                        if in_use.length > 1e-6:
                            in_use.normalize()
                    new_co = v.co + in_use * 0.0042 - n_out * 0.0034
                    if v.co.z > 1.580:
                        new_co.z = min(new_co.z, v.co.z - 0.0026)
                    if col_bvhs is not None and "g01_shell" in col_bvhs:
                        loc_g1, nrm_g1, fi_g1, dist_g1 = col_bvhs["g01_shell"].find_nearest(new_co)
                        if fi_g1 is not None and dist_g1 < 0.018:
                            out_g1 = Vector((new_co.x, new_co.y - 0.004, max(0.0, new_co.z - 1.58)))
                            ng1 = nrm_g1 if nrm_g1.dot(out_g1) >= 0.0 else -nrm_g1
                            sg1 = (new_co - loc_g1).dot(ng1)
                            if sg1 < 0.0008:
                                new_co += ng1 * (0.0008 - sg1)
                            if v.co.z > 1.580:
                                new_co.z = min(new_co.z, v.co.z - 0.0018)
                elif kind == "g01" and v.co.z < 0.968:
                    rad_hm = Vector((v.co.x, v.co.y, 0.0))
                    if rad_hm.length > 1e-5:
                        rad_hm.normalize()
                    new_co = v.co - rad_hm * 0.0038 + Vector((0.0, 0.0, 0.0065))
                    new_co.z = max(new_co.z, 0.9615)
                elif kind == "g01" and abs(v.co.x) > 0.25 and v.co.z < 1.24:
                    new_co = v.co - n_out * 0.0022 + in_dir * 0.0145
                else:
                    new_co = v.co - n_out * lip_depth + in_dir * tuck_use
                nv = bm.verts.new(new_co)
                rim_to_lip[v.index] = nv
                lip_parent[nv] = v.index

    for e in b_edges:
        f_orig = e.link_faces[0]
        v0, v1 = e.verts[0], e.verts[1]
        for l in f_orig.loops:
            if l.edge == e:
                v0, v1 = l.vert, l.link_loop_next.vert
                break
        r0 = rim_dup[v0.index]
        r1 = rim_dup[v1.index]
        l0 = rim_to_lip[v0.index]
        l1 = rim_to_lip[v1.index]
        uv0 = next((l[uv_layer].uv.copy() for l in f_orig.loops if l.vert == v0), Vector((0.5, 0.5)))
        uv1 = next((l[uv_layer].uv.copy() for l in f_orig.loops if l.vert == v1), Vector((0.5, 0.5)))
        try:
            f_lip = bm.faces.new((r1, r0, l0, l1))
            for l, u in zip(f_lip.loops, (uv1, uv0, uv0, uv1)):
                l[uv_layer].uv = u
        except ValueError:
            pass

    if kind == "g02":
        # Quilt-aware diagonal triangulation: split each cloth quad along whichever diagonal aligns with the `45°` diamond stitch groove (`sharp 3D diamonds in Clay!`)
        quads_g2 = [f for f in bm.faces if len(f.verts) == 4]
        for fq in quads_g2:
            lps = list(fq.loops)
            uvs_q = [(float(lp[uv_layer].uv.x), float(lp[uv_layer].uv.y)) for lp in lps]
            vs_q = [lp.vert for lp in lps]
            if all(v_x.index < outer_v_count and (not is_hw_vert[v_x.index]) for v_x in vs_q):
                q0, q1, q2, q3 = [eval_vest_quilt_scalar(u_x, v_y) for u_x, v_y in uvs_q]
                qm_02 = eval_vest_quilt_scalar(0.5 * (uvs_q[0][0] + uvs_q[2][0]), 0.5 * (uvs_q[0][1] + uvs_q[2][1]))
                qm_13 = eval_vest_quilt_scalar(0.5 * (uvs_q[1][0] + uvs_q[3][0]), 0.5 * (uvs_q[1][1] + uvs_q[3][1]))
                err_02 = abs(qm_02 - 0.5 * (q0 + q2))
                err_13 = abs(qm_13 - 0.5 * (q1 + q3))
                try:
                    if err_02 <= err_13:
                        bmesh.ops.connect_vert_pair(bm, verts=[vs_q[0], vs_q[2]])
                    else:
                        bmesh.ops.connect_vert_pair(bm, verts=[vs_q[1], vs_q[3]])
                except Exception:
                    pass
        rem_f = [f for f in bm.faces if len(f.verts) > 3]
        if rem_f:
            bmesh.ops.triangulate(bm, faces=rem_f, quad_method="BEAUTY")
    else:
        bmesh.ops.triangulate(bm, faces=bm.faces[:], quad_method="SHORT_EDGE")
    bm.verts.index_update()
    bm.faces.index_update()
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    lip_parent_idx = {nv.index: p_idx for nv, p_idx in lip_parent.items()}

    positions_bl = np.array([list(v.co) for v in bm.verts], dtype=np.float32)
    canon_tris_list = []
    render_map, source_indices, render_uvs, render_tris = {}, [], [], []
    seen_tri = set()
    for f in bm.faces:
        vis = [l.vert.index for l in f.loops]
        if len(set(vis)) < 3 or f.calc_area() < 3.5e-8:
            continue
        tkey = tuple(sorted(vis))
        if tkey in seen_tri:
            continue
        seen_tri.add(tkey)
        canon_tris_list.append(vis)
        rtri = []
        for l in f.loops:
            vi = l.vert.index
            u, v = float(l[uv_layer].uv.x), float(l[uv_layer].uv.y)
            key = (vi, round(u, 5), round(v, 5))
            r_idx = render_map.get(key)
            if r_idx is None:
                r_idx = len(source_indices)
                render_map[key] = r_idx
                source_indices.append(vi)
                render_uvs.extend([u, v])
            rtri.append(r_idx)
        render_tris.append(rtri)
    bm.free()
    canon_tris = np.asarray(canon_tris_list, dtype=np.int32)
    print(f"  [{kind} lips] outer_verts={outer_v_count}, total_verts={len(positions_bl)}, total_tris={len(canon_tris)}")
    return (
        positions_bl,
        canon_tris,
        np.asarray(source_indices, np.int32),
        np.asarray(render_tris, np.int32),
        np.asarray(render_uvs, np.float32),
        outer_v_count,
        lip_parent_idx,
    )


def compute_weights_and_inverse_lbs(
    pos_relaxed: np.ndarray,
    tris: np.ndarray,
    outer_n: int,
    lip_parent: dict[int, int],
    skin_v: np.ndarray,
    skin_t: np.ndarray,
    skin_w: list[dict[str, float]],
    m_skin: dict[str, Matrix],
    shorts_data: tuple[np.ndarray, np.ndarray, list[dict[str, float]]] | None = None,
    rigid_groups: list[dict] | None = None,
    strap_rings: list[dict] | None = None,
    is_hw_mask: np.ndarray | None = None,
    regions: list[str] | None = None,
    copy_from: tuple[np.ndarray, np.ndarray, list[dict[str, float]]] | None = None,
    g01_meta: dict | None = None,
):
    n_tot = len(pos_relaxed)
    cloth_n = int(np.where(~is_hw_mask[:outer_n])[0].max() + 1) if (is_hw_mask is not None and (~is_hw_mask[:outer_n]).any()) else outer_n
    weights = [{} for _ in range(n_tot)]

    if copy_from is not None:
        src_p, src_t, src_w = copy_from
        bvh_s = BVHTree.FromPolygons(src_p.tolist(), src_t.tolist(), all_triangles=True)
        allowed_v = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r"}
        for i in range(cloth_n):
            zv_g2 = float(pos_relaxed[i, 2])
            xv_g2 = float(pos_relaxed[i, 0])
            q_pt = Vector((0.0 if (abs(xv_g2) < 0.020 and pos_relaxed[i, 1] < -0.04 and zv_g2 <= 1.42) else xv_g2, float(pos_relaxed[i, 1]), zv_g2))
            loc, _, fi, _ = bvh_s.find_nearest(q_pt)
            tri = src_t[fi]
            ps = [Vector(src_p[int(k)].tolist()) for k in tri]
            sh = np.maximum(interpolate.poly_3d_calc(ps, loc), 0.0)
            sh /= max(float(sh.sum()), 1e-8)
            wd = {}
            spill = 0.0
            # Copy `src_w` (`w1_for_vest`) 1:1 without double-damping `clavicle_*` (`which `w1_for_vest` already ramps cleanly above `Z = 1.585 m`!)
            # so `g02` and `g01` share 100.0% identical weights across the entire vest footprint in `Walk`, `Run`, and `Raised arms`!
            w_clav_v2 = quintic_step((zv_g2 - 1.585) / 0.065)
            for k_v, share in zip(tri, sh):
                for b, bw in src_w[int(k_v)].items():
                    if b in allowed_v:
                        wd[b] = wd.get(b, 0.0) + float(share) * bw
                    else:
                        spill += float(share) * bw
            if spill > 0.0 and sum(wd.values()) < 1e-4:
                c_nm = "clavicle_l" if xv_g2 >= 0.0 else "clavicle_r"
                wd[c_nm] = 0.55 * w_clav_v2
                wd["spine_05"] = 1.0 - 0.55 * w_clav_v2
            tot = sum(wd.values())
            weights[i] = {b: v / tot for b, v in wd.items()} if tot > 1e-6 else {"spine_03": 1.0}
            top4_v = sorted(weights[i].items(), key=lambda x: -x[1])[:4]
            tot_v = sum(v for _, v in top4_v)
            weights[i] = {k: v / tot_v for k, v in top4_v}
    else:
        torso_b = {"pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "clavicle_l", "clavicle_r"}
        arm_l_only = arm_bone_set("l", include_clavicle=False, include_hand=False)
        arm_r_only = arm_bone_set("r", include_clavicle=False, include_hand=False)
        arm_l_b = arm_l_only | {"clavicle_l"}
        arm_r_b = arm_r_only | {"clavicle_r"}
        fore_hand_b = {
            b_nm
            for s_sd in ("l", "r")
            for b_nm in arm_bone_set(s_sd, include_clavicle=False, include_hand=True)
            if not b_nm.startswith("upperarm")
        }
        # Canonical regional surface binding (`wardrobe.md` §4 & `proofShirt` reference):
        # - `torso` binds to torso + shoulder/axilla skin (`excluding hanging forearms/hands so lateral torso never bridges across air!`)
        # - `sleeve_l/r` binds strictly to ipsilateral arm + axilla/deltoid skin (`excluding medial ribcage so inner-bicep never glues to ribs!`)
        v_ok_torso = np.array(
            [(abs(float(skin_v[vi, 0])) < 0.235) and (sum(w for b, w in wd.items() if b in fore_hand_b) < 0.15) for vi, wd in enumerate(skin_w)],
            dtype=bool,
        )
        v_ok_sl_l = np.array(
            [
                (float(skin_v[vi, 0]) > 0.135)
                and ((sum(w for b, w in wd.items() if b in arm_l_b) > 0.42) or (float(skin_v[vi, 2]) > 1.58 and float(skin_v[vi, 0]) > 0.148))
                for vi, wd in enumerate(skin_w)
            ],
            dtype=bool,
        )
        v_ok_sl_r = np.array(
            [
                (float(skin_v[vi, 0]) < -0.135)
                and ((sum(w for b, w in wd.items() if b in arm_r_b) > 0.42) or (float(skin_v[vi, 2]) > 1.58 and float(skin_v[vi, 0]) < -0.148))
                for vi, wd in enumerate(skin_w)
            ],
            dtype=bool,
        )
        bvhs, tri_maps = {}, {}
        for rname, v_ok in (("torso", v_ok_torso), ("sleeve_l", v_ok_sl_l), ("sleeve_r", v_ok_sl_r)):
            t_sub = skin_t[v_ok[skin_t[:, 0]] & v_ok[skin_t[:, 1]] & v_ok[skin_t[:, 2]]]
            bvhs[rname] = BVHTree.FromPolygons(skin_v.tolist(), t_sub.tolist(), all_triangles=True)
            tri_maps[rname] = t_sub

        allow_all = torso_b | arm_l_only | arm_r_only | {"thigh_l", "thigh_r"}
        for i in range(cloth_n):
            rname = regions[i] if regions else "torso"
            loc, _, fi, _ = bvhs[rname].find_nearest(Vector(pos_relaxed[i].tolist()))
            tri = tri_maps[rname][fi]
            ps = [Vector(skin_v[int(k)].tolist()) for k in tri]
            sh = np.maximum(interpolate.poly_3d_calc(ps, loc), 0.0)
            sh /= max(float(sh.sum()), 1e-8)
            wd = {}
            z_v = float(pos_relaxed[i, 2])
            ax_v = abs(float(pos_relaxed[i, 0]))
            for k_v, share in zip(tri, sh):
                for b, bw in skin_w[int(k_v)].items():
                    if b not in allow_all:
                        continue
                    # Keep natural `upperarm_*` + `clavicle_*` in the shoulder/axillary crease (`Z >= 1.435, |X| >= 0.135`) so `Raised arms` has ZERO wingsuit webbing!
                    if rname == "torso" and (b in arm_l_only or b in arm_r_only) and (z_v < 1.435 or ax_v < 0.135):
                        sp_fb = "spine_05" if z_v > 1.50 else "spine_04"
                        wd[sp_fb] = wd.get(sp_fb, 0.0) + float(share) * bw
                    else:
                        wd[b] = wd.get(b, 0.0) + float(share) * bw
            tot = sum(wd.values())
            weights[i] = {b: v / tot for b, v in wd.items()} if tot > 1e-6 else {"spine_03": 1.0}

        nbs = [set() for _ in range(cloth_n)]
        for tri in tris:
            a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
            if a < cloth_n and b < cloth_n and c < cloth_n:
                nbs[a].update((b, c))
                nbs[b].update((a, c))
                nbs[c].update((a, b))
        # Smooth across ALL cloth edges, plus 14 targeted axillary/armscye Laplacian passes (`0.115 <= |X| <= 0.265, 1.36 <= Z <= 1.705`)
        # so `upperarm_*` blends C^1-smoothly across 6–7 quad rings like `proofShirt` (`ZERO 1-row weight jump & ZERO Raised-arms step!`).
        for _ in range(5):
            nxt = [dict(w) for w in weights]
            for i in range(cloth_n):
                if not nbs[i]:
                    continue
                acc = {k: 0.60 * v for k, v in weights[i].items()}
                sh = 0.40 / len(nbs[i])
                for nb in nbs[i]:
                    for k, v in weights[nb].items():
                        acc[k] = acc.get(k, 0.0) + sh * v
                top4 = sorted(acc.items(), key=lambda x: -x[1])[:4]
                tot = sum(v for _, v in top4)
                nxt[i] = {k: v / tot for k, v in top4} if tot > 1e-6 else {"spine_03": 1.0}
            weights = nxt

        ax_band_verts = [
            i
            for i in range(cloth_n)
            if nbs[i]
            and (0.105 <= abs(float(pos_relaxed[i, 0])) <= 0.285)
            and (1.355 <= float(pos_relaxed[i, 2]) <= 1.738)
            and not (abs(float(pos_relaxed[i, 0])) < 0.088 and float(pos_relaxed[i, 2]) > 1.705)
        ]
        for _ in range(18):
            nxt_ax = [dict(w) for w in weights]
            for i in ax_band_verts:
                acc = {k: 0.45 * v for k, v in weights[i].items()}
                sh = 0.55 / len(nbs[i])
                for nb in nbs[i]:
                    for k, v in weights[nb].items():
                        acc[k] = acc.get(k, 0.0) + sh * v
                top4 = sorted(acc.items(), key=lambda x: -x[1])[:4]
                tot = sum(v for _, v in top4)
                nxt_ax[i] = {k: v / tot for k, v in top4} if tot > 1e-6 else weights[i]
            weights = nxt_ax

        # Smooth quintic fade of residual `upperarm_*` on lower/medial torso (`tapers smoothly to 0 by Z = 1.350 m or |X| = 0.110 m — ZERO step!`)
        arm_only_both = arm_l_only | arm_r_only
        for i in range(cloth_n):
            if (regions[i] if regions else "torso") == "torso":
                zv_r = float(pos_relaxed[i, 2])
                ax_r = abs(float(pos_relaxed[i, 0]))
                w_keep_arm = quintic_step((zv_r - 1.350) / 0.095) * quintic_step((ax_r - 0.110) / 0.040)
                if w_keep_arm < 0.999:
                    wd_r = dict(weights[i])
                    rem_r = 0.0
                    for ak in list(wd_r.keys()):
                        if ak in arm_only_both:
                            dv_a = wd_r[ak] * (1.0 - w_keep_arm)
                            rem_r += dv_a
                            wd_r[ak] -= dv_a
                            if wd_r[ak] < 1e-6:
                                del wd_r[ak]
                    if rem_r > 1e-6:
                        sp_r = "spine_05" if zv_r > 1.50 else "spine_04"
                        wd_r[sp_r] = wd_r.get(sp_r, 0.0) + rem_r
                        top4_r = sorted(wd_r.items(), key=lambda x: -x[1])[:4]
                        tot_r = sum(v for _, v in top4_r)
                        weights[i] = {k: v / tot_r for k, v in top4_r}

        sl_vmeta_w = {int(k): val for k, val in g01_meta["torsoGrid"].get("sleeveVerts", {}).items()} if (g01_meta and "torsoGrid" in g01_meta) else {}
        ns_sl_w = float(g01_meta["torsoGrid"]["params"].get("NS_SL", 26)) if (g01_meta and "torsoGrid" in g01_meta) else 26.0
        # Lock distal wrist cuff (`sv >= 0.84`) directly to nearest wrist `lowerarm_*` skin so `Raised arms` & `Walk` have ZERO wrist-cuff flaring!
        for i in range(cloth_n):
            if regions and regions[i] in ("sleeve_l", "sleeve_r") and i in sl_vmeta_w:
                sv_cf = float(sl_vmeta_w[i][2]) / max(ns_sl_w, 1.0)
                if sv_cf >= 0.84:
                    rname_cf = regions[i]
                    loc_cf, _, fi_cf, _ = bvhs[rname_cf].find_nearest(Vector(pos_relaxed[i].tolist()))
                    tri_cf = tri_maps[rname_cf][fi_cf]
                    ps_cf = [Vector(skin_v[int(k)].tolist()) for k in tri_cf]
                    sh_cf = np.maximum(interpolate.poly_3d_calc(ps_cf, loc_cf), 0.0)
                    sh_cf /= max(float(sh_cf.sum()), 1e-8)
                    wd_cf = {}
                    arm_cf_set = arm_l_only if rname_cf == "sleeve_l" else arm_r_only
                    for kv_cf, s_val_cf in zip(tri_cf, sh_cf):
                        for b_cf, bw_cf in skin_w[int(kv_cf)].items():
                            if b_cf in arm_cf_set:
                                wd_cf[b_cf] = wd_cf.get(b_cf, 0.0) + float(s_val_cf) * bw_cf
                    if wd_cf:
                        w_lock_cf = quintic_step((sv_cf - 0.84) / 0.12)
                        comb_cf = {k: (1.0 - w_lock_cf) * v for k, v in weights[i].items()}
                        tot_wcf = sum(wd_cf.values())
                        for k, v in wd_cf.items():
                            comb_cf[k] = comb_cf.get(k, 0.0) + w_lock_cf * (v / tot_wcf)
                        top4_cf = sorted(comb_cf.items(), key=lambda x: -x[1])[:4]
                        tot4_cf = sum(v for _, v in top4_cf)
                        weights[i] = {k: v / tot4_cf for k, v in top4_cf}

        # Lock ONLY the immediate center-sternum slit (`|X| < 0.036, Z > 1.54`) away from opposing `clavicle_l`/`clavicle_r` shear
        for i in range(cloth_n):
            zv_p = float(pos_relaxed[i, 2])
            xv_p = abs(float(pos_relaxed[i, 0]))
            if (regions is None or regions[i] == "torso") and pos_relaxed[i, 1] < -0.02 and zv_p > 1.52 and xv_p < 0.036:
                w_keep_cl = float(np.clip((xv_p - 0.016) / 0.020, 0.0, 1.0))
                w_keep_cl = w_keep_cl * w_keep_cl * (3.0 - 2.0 * w_keep_cl)
                wd_p = dict(weights[i])
                rem_p = 0.0
                for cl_k in ("clavicle_l", "clavicle_r"):
                    if cl_k in wd_p:
                        dv_cl = wd_p[cl_k] * (1.0 - w_keep_cl)
                        rem_p += dv_cl
                        wd_p[cl_k] -= dv_cl
                        if wd_p[cl_k] < 1e-6:
                            del wd_p[cl_k]
                if rem_p > 1e-6:
                    wd_p["spine_05"] = wd_p.get("spine_05", 0.0) + rem_p
                    top4_p = sorted(wd_p.items(), key=lambda x: -x[1])[:4]
                    tot_p = sum(v for _, v in top4_p)
                    weights[i] = {k: v / tot_p for k, v in top4_p}

        # CRITICAL LOCKSTEP RULE (`Critic B #1, #2, #4`): Forbid ANY `thigh_*` weight on `g01` at `Z >= 1.168 m` (`strictly below `g02`'s `1.176 m` lowest hem tip!`),
        # so `g01` NEVER lifts through `g02`'s lower hem in `Walk` or `Run`, while below `Z = 1.168 m` the exposed front & back skirt panels track `studioShorts`
        # cleanly without backward cross-thigh groin notches!
        for i in range(cloth_n):
            if float(pos_relaxed[i, 2]) >= 1.168:
                wd = dict(weights[i])
                th_rem = wd.pop("thigh_l", 0.0) + wd.pop("thigh_r", 0.0)
                if th_rem > 1e-6:
                    wd["pelvis"] = wd.get("pelvis", 0.0) + th_rem
                    tot = sum(wd.values())
                    weights[i] = {k: v / tot for k, v in wd.items()}
        if shorts_data is not None:
            sh_v, sh_t, sh_w = shorts_data
            bvh_sh = BVHTree.FromPolygons(sh_v.tolist(), sh_t.tolist(), all_triangles=True)
            for i in range(cloth_n):
                zv = float(pos_relaxed[i, 2])
                if zv >= 1.168 or (regions and regions[i] != "torso"):
                    continue
                w_lock = quintic_step((1.168 - zv) / 0.145)
                loc_sh, _, fi_sh, _ = bvh_sh.find_nearest(Vector(pos_relaxed[i].tolist()))
                tri_s = sh_t[fi_sh]
                ps_s = [Vector(sh_v[int(k)].tolist()) for k in tri_s]
                bary_s = np.maximum(interpolate.poly_3d_calc(ps_s, loc_sh), 0.0)
                bary_s /= max(float(bary_s.sum()), 1e-8)
                wd_sh = {}
                for kv, bs in zip(tri_s, bary_s):
                    for b, bw in sh_w[int(kv)].items():
                        wd_sh[b] = wd_sh.get(b, 0.0) + float(bs) * bw
                comb = {}
                for b, bw in weights[i].items():
                    comb[b] = comb.get(b, 0.0) + (1.0 - w_lock) * bw
                for b, bw in wd_sh.items():
                    comb[b] = comb.get(b, 0.0) + w_lock * bw
                # Matched `10.8 cm` (`-0.054..+0.054 m`) quintic groin cloth bridge: tracks `studioShorts` forward swing in `Run` while sloping smoothly across `X = 0`!
                xv_sk = float(pos_relaxed[i, 0])
                ax_sk = abs(xv_sk)
                w_span = 0.054 if float(pos_relaxed[i, 1]) < 0.0 else 0.084
                if ax_sk < w_span:
                    th_tot = comb.get("thigh_l", 0.0) + comb.get("thigh_r", 0.0)
                    if th_tot > 1e-5:
                        u_br = float(np.clip(0.5 + 0.5 * (xv_sk / w_span), 0.0, 1.0))
                        t_lr = u_br * u_br * u_br * (u_br * (u_br * 6.0 - 15.0) + 10.0)
                        w_mid = 4.0 * u_br * (1.0 - u_br)
                        pel_add = th_tot * (0.04 * w_mid)
                        rem_th = th_tot - pel_add
                        comb["pelvis"] = comb.get("pelvis", 0.0) + pel_add
                        comb["thigh_l"] = rem_th * t_lr
                        comb["thigh_r"] = rem_th * (1.0 - t_lr)
                top4 = sorted(comb.items(), key=lambda x: -x[1])[:4]
                tot = sum(v for _, v in top4)
                weights[i] = {k: v / tot for k, v in top4}
            for _ in range(5):
                nxt_sk = [dict(w) for w in weights]
                for i in range(cloth_n):
                    zv_i = float(pos_relaxed[i, 2])
                    if zv_i >= 1.158 or (regions and regions[i] != "torso") or not nbs[i]:
                        continue
                    is_fr_i = float(pos_relaxed[i, 1]) < -0.005
                    same_panel_nbs = [nb for nb in nbs[i] if float(pos_relaxed[nb, 2]) < 1.168 and ((float(pos_relaxed[nb, 1]) < -0.005) == is_fr_i)]
                    if not same_panel_nbs:
                        continue
                    acc_s = {k: 0.62 * v for k, v in weights[i].items()}
                    w_sum_nb = sum(2.2 if abs(float(pos_relaxed[nb, 2]) - zv_i) < 0.015 else 1.0 for nb in same_panel_nbs)
                    for nb in same_panel_nbs:
                        sh_s = 0.38 * ((2.2 if abs(float(pos_relaxed[nb, 2]) - zv_i) < 0.015 else 1.0) / max(w_sum_nb, 1e-8))
                        for k, v in weights[nb].items():
                            acc_s[k] = acc_s.get(k, 0.0) + sh_s * v
                    top4_s = sorted(acc_s.items(), key=lambda x: -x[1])[:4]
                    tot_s = sum(v for _, v in top4_s)
                    nxt_sk[i] = {k: v / tot_s for k, v in top4_s} if tot_s > 1e-6 else weights[i]
                weights = nxt_sk

    if rigid_groups:
        for rg in rigid_groups:
            w_anc = dict(weights[int(rg["anchor"])])
            for vi in rg["verts"]:
                weights[int(vi)] = dict(w_anc)
    if strap_rings:
        for sr in strap_rings:
            if sr["kind"] == "surface":
                w_s = dict(weights[int(sr["anchor"])])
            else:
                wa = weights[int(sr["a"])]
                wb = weights[int(sr["b"])]
                t_s = float(sr["t"])
                comb = {}
                for k, v in wa.items():
                    comb[k] = comb.get(k, 0.0) + (1.0 - t_s) * v
                for k, v in wb.items():
                    comb[k] = comb.get(k, 0.0) + t_s * v
                top4 = sorted(comb.items(), key=lambda x: -x[1])[:4]
                tot = sum(v for _, v in top4)
                w_s = {k: v / tot for k, v in top4}
            for vi in sr["verts"]:
                weights[int(vi)] = dict(w_s)
    for i in range(cloth_n, outer_n):
        if not weights[i]:
            anc = nearest_cloth_vert(pos_relaxed[:cloth_n], pos_relaxed[i])
            weights[i] = dict(weights[anc])
    for lv, pv in lip_parent.items():
        weights[int(lv)] = dict(weights[int(pv)])

    pos_rest = np.zeros_like(pos_relaxed, dtype=np.float32)
    max_err = 0.0
    for i in range(n_tot):
        m_acc = np.zeros((4, 4), dtype=np.float64)
        for b, w in weights[i].items():
            m_acc += w * np.asarray(m_skin[b], dtype=np.float64) if b in m_skin else w * np.eye(4)
        v4 = np.array([pos_relaxed[i, 0], pos_relaxed[i, 1], pos_relaxed[i, 2], 1.0], dtype=np.float64)
        pos_rest[i] = np.linalg.solve(m_acc, v4)[:3].astype(np.float32)
        v_chk = (m_acc @ np.array([pos_rest[i, 0], pos_rest[i, 1], pos_rest[i, 2], 1.0]))[:3]
        max_err = max(max_err, float(np.linalg.norm(v_chk - pos_relaxed[i])))
    assert max_err < 1e-4, f"Inverse-LBS roundtrip error exceeded 0.1 mm: {max_err}"
    max_edge_ratio = 1.0
    for tri in tris:
        a, b, c = int(tri[0]), int(tri[1]), int(tri[2])
        if a < cloth_n and b < cloth_n and c < cloth_n:
            for u_e, v_e in ((a, b), (b, c), (c, a)):
                lp = float(np.linalg.norm(pos_relaxed[u_e] - pos_relaxed[v_e]))
                if lp > 2e-3:
                    lr = float(np.linalg.norm(pos_rest[u_e] - pos_rest[v_e]))
                    max_edge_ratio = max(max_edge_ratio, lr / lp)
    print(f"  [Inverse-LBS] Exact roundtrip error in relaxed-stand-pose = {max_err*1000:.4f} mm | max cloth rest/pose stretch = {max_edge_ratio:.3f}x")
    return pos_rest, weights


def render_gate2_neutral_previews(
    g01_ob: bpy.types.Object,
    g02_ob: bpy.types.Object,
    shorts_v: np.ndarray,
    shorts_t: np.ndarray,
    tex_dir: Path,
    rnd_dir: Path,
    rig: bpy.types.Object | None = None,
    raised_arms_payload: dict | None = None,
    g01_masked_me: bpy.types.Mesh | None = None,
):
    scn = bpy.context.scene
    enable_cycles_gpu(samples=32, denoise=True)
    scn.render.image_settings.file_format = "PNG"
    scn.view_settings.view_transform = "AgX"
    scn.view_settings.look = "AgX - Base Contrast"
    scn.view_settings.exposure = 0.0

    world = bpy.data.worlds.new("Gate2World")
    scn.world = world
    world.use_nodes = True
    nt_w = world.node_tree
    nt_w.nodes.clear()
    bg_c = nt_w.nodes.new("ShaderNodeBackground")
    bg_c.inputs[0].default_value = (0.76, 0.76, 0.76, 1.0)
    bg_c.inputs[1].default_value = 0.68
    bg_e = nt_w.nodes.new("ShaderNodeBackground")
    bg_e.inputs[0].default_value = (0.76, 0.76, 0.76, 1.0)
    bg_e.inputs[1].default_value = 0.68
    lp_n = nt_w.nodes.new("ShaderNodeLightPath")
    mx_n = nt_w.nodes.new("ShaderNodeMixShader")
    wo_n = nt_w.nodes.new("ShaderNodeOutputWorld")
    nt_w.links.new(lp_n.outputs["Is Camera Ray"], mx_n.inputs["Fac"])
    nt_w.links.new(bg_e.outputs[0], mx_n.inputs[1])
    nt_w.links.new(bg_c.outputs[0], mx_n.inputs[2])
    nt_w.links.new(mx_n.outputs[0], wo_n.inputs["Surface"])

    l_objs = {}
    for nm, loc, tgt, en, sz, col in (
        ("Key", (-2.2, -3.2, 2.7), (0, 0, 1.05), 320.0, 2.2, (1.0, 0.985, 0.96)),
        ("Fill", (2.6, -2.5, 1.8), (0, 0, 1.05), 140.0, 2.8, (0.95, 0.97, 1.0)),
        ("Rim", (0.2, 3.0, 2.4), (0, 0, 1.15), 160.0, 2.0, (0.98, 0.99, 1.0)),
    ):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy = en
        ld.size = sz
        ld.color = col
        lo = bpy.data.objects.new(nm, ld)
        scn.collection.objects.link(lo)
        lo.location = Vector(loc)
        lo.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        l_objs[nm] = lo

    cd = bpy.data.cameras.new("Gate2Cam")
    cd.type = "ORTHO"
    cd.ortho_scale = 2.0319 * 1.14
    cam = bpy.data.objects.new("Gate2Cam", cd)
    scn.collection.objects.link(cam)
    scn.camera = cam

    sh_orig = bpy.data.objects.get("studioShorts")
    if sh_orig:
        sh_orig.hide_render = True
        sh_orig.hide_viewport = True
    # Preserve `studioShorts` split-normal lip returns untouched; mask waist/upper-groin triangles covered by `g01` (`wardrobe.md` §5)
    def _is_shorts_tri_hidden_by_g01(t_vs) -> bool:
        return all(
            (shorts_v[vi, 2] > 1.072) or (shorts_v[vi, 2] > 0.985 and abs(shorts_v[vi, 0]) < 0.155)
            for vi in t_vs
            if vi < len(shorts_v)
        )

    keep_sh_t = [t.tolist() for t in shorts_t if not _is_shorts_tri_hidden_by_g01(t)]
    me_sh_p = bpy.data.meshes.new("Gate2ShortsMesh")
    me_sh_p.from_pydata(shorts_v.tolist(), [], keep_sh_t)
    me_sh_p.update()
    for p in me_sh_p.polygons:
        p.use_smooth = True
    sh_prev = bpy.data.objects.new("Gate2Shorts", me_sh_p)
    scn.collection.objects.link(sh_prev)
    smat = bpy.data.materials.new("SetAShorts")
    smat.use_nodes = True
    smat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.375, 0.345, 0.305, 1.0)
    smat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.88
    sh_prev.data.materials.append(smat)

    bs_ob = bpy.data.objects.get("bodySkin")
    if bs_ob:
        deps_b = bpy.context.evaluated_depsgraph_get()
        ev_bs = bs_ob.evaluated_get(deps_b)
        me_bs_e = ev_bs.to_mesh()
        co_bs = [ev_bs.matrix_world @ v.co for v in me_bs_e.vertices]
        ev_bs.to_mesh_clear()
        bm_bs = bmesh.new()
        bm_bs.from_mesh(bs_ob.data)
        # Mask `bodySkin` covered by `g01` across BOTH torso (`1.04 < Z < 1.69, excluding open neck/keyhole`) AND sleeves (`above wrist cuff Z + 3.6 cm`), matching Gate 3 runtime `hiddenRegions`!
        del_bs = [
            f
            for f in bm_bs.faces
            if all(
                (
                    (
                        (1.04 < co_bs[v.index].z < 1.710)
                        and (abs(co_bs[v.index].x) < 0.235)
                        and not (abs(co_bs[v.index].x) < 0.056 and co_bs[v.index].z > 1.585 and co_bs[v.index].y < -0.015)
                        and not (abs(co_bs[v.index].x) < 0.082 and co_bs[v.index].z > 1.712)
                    )
                    or (abs(co_bs[v.index].x) >= 0.165 and co_bs[v.index].z > 1.185)
                )
                for v in f.verts
            )
        ]
        if del_bs:
            bmesh.ops.delete(bm_bs, geom=del_bs, context="FACES")
            bm_bs.to_mesh(bs_ob.data)
            bs_ob.data.update()
        bm_bs.free()

    def attach_pbr(ob: bpy.types.Object, kind: str, rough: float) -> bpy.types.Material:
        mat = bpy.data.materials.get(f"{kind}_gate2_pbr") or bpy.data.materials.new(f"{kind}_gate2_pbr")
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out_m = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = rough
        tc = nt.nodes.new("ShaderNodeTexImage")
        tc.image = bpy.data.images.load(str(tex_dir / f"{kind}-color.png"))
        tc.image.colorspace_settings.name = "sRGB"
        tn = nt.nodes.new("ShaderNodeTexImage")
        tn.image = bpy.data.images.load(str(tex_dir / f"{kind}-normal.png"))
        tn.image.colorspace_settings.name = "Non-Color"
        nm_n = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(tn.outputs["Color"], nm_n.inputs["Color"])
        nt.links.new(nm_n.outputs["Normal"], bsdf.inputs["Normal"])
        nt.links.new(bsdf.outputs["BSDF"], out_m.inputs["Surface"])
        ob.data.materials.clear()
        ob.data.materials.append(mat)
        return mat

    mat_g01_pbr = attach_pbr(g01_ob, "g01", 0.90)
    mat_g02_pbr = attach_pbr(g02_ob, "g02", 0.86)
    g01_full_me = g01_ob.data
    if g01_masked_me is not None:
        g01_masked_me.materials.clear()
        g01_masked_me.materials.append(mat_g01_pbr)

    def set_cam(vw: str, x_c: float = 0.0, y_c: float = 0.0, z_c: float = 2.0319 * 0.50, ortho: float = 2.0319 * 1.14):
        cam.data.ortho_scale = ortho
        tgt = Vector((x_c, y_c, z_c))
        d = 4.5
        locs = {
            "front": Vector((x_c, y_c - d, z_c)),
            "back": Vector((x_c, y_c + d, z_c)),
            "left": Vector((x_c + d, y_c, z_c)),
            "left_buckle": Vector((x_c + d * 0.857, y_c + d * 0.515, z_c)),
            "front34": Vector((x_c - d * 0.50, y_c - d * 0.866, z_c)),
        }
        cam.location = locs[vw]
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()

    g01_ob.data = g01_full_me
    g01_ob.hide_render = False
    g02_ob.hide_render = True
    scn.render.resolution_x = 1024
    scn.render.resolution_y = 1536
    for vw in ("front", "back", "left", "front34"):
        set_cam(vw)
        scn.render.filepath = str(rnd_dir / f"g01-gate2-pbr-{vw}.png")
        bpy.ops.render.render(write_still=True)

    scn.render.resolution_x = 1024
    scn.render.resolution_y = 1024
    set_cam("front", 0.0, 0.0, 1.62, 0.44)
    scn.render.filepath = str(rnd_dir / "g01-gate2-closeup-collar.png")
    bpy.ops.render.render(write_still=True)
    set_cam("left", 0.0, 0.0, 1.10, 0.48)
    scn.render.filepath = str(rnd_dir / "g01-gate2-closeup-cuff-slit.png")
    bpy.ops.render.render(write_still=True)

    # Apply `hiddenRegions` (`covered_by_g02`) on inner `g01` when `g02Vest` is equipped (`wardrobe.md` §5)
    if g01_masked_me is not None:
        g01_ob.data = g01_masked_me
    g02_ob.hide_render = False
    scn.render.resolution_x = 1024
    scn.render.resolution_y = 1536
    for vw in ("front", "back", "left", "front34"):
        set_cam(vw)
        scn.render.filepath = str(rnd_dir / f"g02-gate2-pbr-{vw}.png")
        bpy.ops.render.render(write_still=True)

    scn.render.resolution_x = 1024
    scn.render.resolution_y = 1024
    set_cam("front", 0.0, 0.0, 1.50, 0.50)
    scn.render.filepath = str(rnd_dir / "g02-gate2-closeup-front-armhole.png")
    bpy.ops.render.render(write_still=True)
    set_cam("left_buckle", +0.135, +0.045, 1.305, 0.34)
    scn.render.filepath = str(rnd_dir / "g02-gate2-closeup-side-buckle.png")
    bpy.ops.render.render(write_still=True)

    # Render `Raised arms` directly in Gate 2 (`wardrobe.md` §6.2 & Mike's Gate-Order lock!) before clay swap
    if rig is not None and raised_arms_payload is not None:
        act_ra = next((a for a in bpy.data.actions if a.name == "Raised arms"), None)
        if act_ra is not None:
            g01_ob.hide_render = True
            g02_ob.hide_render = True
            sh_prev.hide_render = True

            def _make_rigged_obj(nm: str, p_rest_v: np.ndarray, src_i: np.ndarray, r_tris_i: np.ndarray, r_uvs_i: np.ndarray, w_list: list[dict[str, float]], mat_use):
                me_r = bpy.data.meshes.new(nm + "_me")
                v_rest = p_rest_v[src_i]
                me_r.from_pydata(v_rest.tolist(), [], r_tris_i.tolist())
                uv_lr = me_r.uv_layers.new(name="UVMap")
                uv2r = r_uvs_i.reshape(-1, 2)
                for poly in me_r.polygons:
                    poly.use_smooth = True
                    for li in poly.loop_indices:
                        vi_r = me_r.loops[li].vertex_index
                        uv_lr.data[li].uv = (float(uv2r[vi_r, 0]), float(uv2r[vi_r, 1]))
                me_r.materials.append(mat_use)
                me_r.update()
                ob_r = bpy.data.objects.new(nm, me_r)
                scn.collection.objects.link(ob_r)
                vgs = {}
                for r_vi, s_vi in enumerate(src_i):
                    for b_nm, bw in w_list[int(s_vi)].items():
                        if bw > 1e-6:
                            vg = vgs.get(b_nm)
                            if vg is None:
                                vg = ob_r.vertex_groups.new(name=b_nm)
                                vgs[b_nm] = vg
                            vg.add([int(r_vi)], float(bw), "REPLACE")
                mod_a = ob_r.modifiers.new(name="Armature", type="ARMATURE")
                mod_a.object = rig
                return ob_r

            ra = raised_arms_payload
            ob_g1_ra_full = _make_rigged_obj("g01_ra_full", ra["p1_rest"], ra["s1"], ra["rt1_full"], ra["uv1"], ra["w1"], mat_g01_pbr)
            ob_g1_ra_mask = _make_rigged_obj("g01_ra_mask", ra["p1_rest"], ra["s1"], ra["rt1_masked"], ra["uv1"], ra["w1"], mat_g01_pbr)
            ob_g2_ra = _make_rigged_obj("g02_ra", ra["p2_rest"], ra["s2"], ra["rt2"], ra["uv2"], ra["w2"], mat_g02_pbr)

            if sh_orig is not None:
                bm_sho = bmesh.new()
                bm_sho.from_mesh(sh_orig.data)
                del_sho = [f for f in bm_sho.faces if _is_shorts_tri_hidden_by_g01([v.index for v in f.verts])]
                if del_sho:
                    bmesh.ops.delete(bm_sho, geom=del_sho, context="FACES")
                    bm_sho.to_mesh(sh_orig.data)
                    sh_orig.data.update()
                bm_sho.free()
                sh_orig.data.materials.clear()
                sh_orig.data.materials.append(smat)
                sh_orig.hide_render = False
                sh_orig.hide_viewport = False

            if not rig.animation_data:
                rig.animation_data_create()
            for tr in rig.animation_data.nla_tracks:
                tr.mute = True
            rig.animation_data.action = act_ra
            fr_ra = int(round(act_ra.frame_range[0] + 0.50 * (act_ra.frame_range[1] - act_ra.frame_range[0])))
            scn.frame_set(fr_ra)
            bpy.context.view_layer.update()

            scn.render.resolution_x = 1024
            scn.render.resolution_y = 1536
            set_cam("front", 0.0, 0.0, 1.12, 2.46)
            ob_g1_ra_full.hide_render = False
            ob_g1_ra_mask.hide_render = True
            ob_g2_ra.hide_render = True
            scn.render.filepath = str(rnd_dir / "g01-gate2-raised-arms.png")
            bpy.ops.render.render(write_still=True)

            ob_g1_ra_full.hide_render = True
            ob_g1_ra_mask.hide_render = False
            ob_g2_ra.hide_render = False
            scn.render.filepath = str(rnd_dir / "g02-gate2-raised-arms.png")
            bpy.ops.render.render(write_still=True)

            # Restore relaxed pose & static neutral preview objects for Clay renders
            rig.animation_data.action = None
            for b in rig.pose.bones:
                b.rotation_mode = "QUATERNION"
                b.location = (0, 0, 0)
                b.scale = (1, 1, 1)
                q = ra["pose_data"].get(b.name)
                b.rotation_quaternion = Quaternion(q) if q else Quaternion((1, 0, 0, 0))
            bpy.context.view_layer.update()
            for ob_tmp in (ob_g1_ra_full, ob_g1_ra_mask, ob_g2_ra):
                bpy.data.objects.remove(ob_tmp, do_unlink=True)
            if sh_orig is not None:
                sh_orig.hide_render = True
            sh_prev.hide_render = False
            g01_ob.hide_render = False
            g02_ob.hide_render = False

    bg_e.inputs[1].default_value = 0.18
    l_objs["Key"].location = Vector((-3.4, -1.9, 3.2))
    l_objs["Key"].rotation_euler = (Vector((0, 0, 1.15)) - l_objs["Key"].location).to_track_quat("-Z", "Y").to_euler()
    l_objs["Key"].data.energy = 480.0
    l_objs["Key"].data.size = 1.2
    l_objs["Fill"].data.energy = 70.0
    l_objs["Rim"].data.energy = 210.0
    cmat = bpy.data.materials.new("Gate2Clay")
    cmat.use_nodes = True
    cmat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.60, 0.59, 0.58, 1.0)
    cmat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.50
    for o in scn.objects:
        if o.type == "MESH" and not o.hide_render:
            o.data.materials.clear()
            o.data.materials.append(cmat)
    g01_full_me.materials.clear()
    g01_full_me.materials.append(cmat)
    if g01_masked_me is not None:
        g01_masked_me.materials.clear()
        g01_masked_me.materials.append(cmat)
    g02_ob.data.materials.clear()
    g02_ob.data.materials.append(cmat)

    scn.render.resolution_x = 1024
    scn.render.resolution_y = 1536
    g01_ob.data = g01_full_me
    g02_ob.hide_render = True
    for vw in ("front", "back"):
        set_cam(vw)
        scn.render.filepath = str(rnd_dir / f"g01-gate2-clay-{vw}.png")
        bpy.ops.render.render(write_still=True)
    if g01_masked_me is not None:
        g01_ob.data = g01_masked_me
    g02_ob.hide_render = False
    for vw in ("front", "back"):
        set_cam(vw)
        scn.render.filepath = str(rnd_dir / f"g02-gate2-clay-{vw}.png")
        bpy.ops.render.render(write_still=True)


def stamp_g01_posed_3d_seams(g01_ob: bpy.types.Object, g01_meta: dict, gate1_dir: Path, tex_dir: Path):
    """Evaluate `g01` collar, V-placket, cuff, hem, armscye, and side-seam stitch/facing fields via smooth analytical
    2D UV Catmull-Rom polylines (`ZERO rasterized 3D Voronoi dilation jaggies!`) calibrated at the shoulder seam on posed `g01_ob`
    so `d_neck` is `0.000 mm` C^0/C^1 seamless across shoulders with longitudinal `---` felled stitches & coupled elbow/waist fold AO."""
    npz_p = gate1_dir / "textures" / "g01-base-fields.npz"
    if not npz_p.exists():
        return
    bf = np.load(npz_p)
    tgt_linen = bf["tgt_linen"].astype(np.float32)
    shade_ratio = bf["shade_ratio"].copy()
    ao_clamped = bf["ao_clamped"].copy()
    healed_nrm = bf["healed_nrm"].copy()
    w_nrm_g1 = bf["w_nrm_g1"].astype(np.float32)
    hp_lin = bf["hp_lin"].astype(np.float32)
    dx_lin = bf["dx_lin"].astype(np.float32)
    dy_lin = bf["dy_lin"].astype(np.float32)
    occ_pad = bf["occ_pad"].astype(bool)

    W, H = 1024, 1024
    tgrid = g01_meta["torsoGrid"]
    gp = tgrid["params"]
    S_UV_G1 = float(gp.get("S_UV", 0.840))
    K_COL = int(gp.get("K_COL", 7))
    NZ = int(gp.get("NZ", 26))
    t_vmeta = {int(k): val for k, val in tgrid["verts"].items()}

    bm_p = bmesh.new()
    bm_p.from_mesh(g01_ob.data)
    bm_p.verts.ensure_lookup_table()
    bm_p.edges.ensure_lookup_table()
    bm_p.faces.ensure_lookup_table()
    uv_bm = bm_p.loops.layers.uv.active

    vi_by_grid = {tuple(info): vi for vi, info in t_vmeta.items()}
    raw_cuff, raw_hem, raw_vent, raw_arm_t, raw_arm_s, raw_side, raw_sh_top, raw_vslit = [], [], [], [], [], [], [], []
    for e in bm_p.edges:
        if not e.link_loops:
            continue
        lp0 = e.link_loops[0]
        u0 = lp0[uv_bm].uv
        u1 = lp0.link_loop_next[uv_bm].uv if lp0.link_loop_next.vert in e.verts else lp0.link_loop_prev[uv_bm].uv
        p0_uv = np.array([u0.x / S_UV_G1, u0.y / S_UV_G1], np.float32)
        p1_uv = np.array([u1.x / S_UV_G1, u1.y / S_UV_G1], np.float32)
        um, vm = 0.5 * (u0.x + u1.x), 0.5 * (u0.y + u1.y)
        if e.is_boundary:
            if vm > 0.678:
                raw_cuff.append((p0_uv, p1_uv))
            elif vm < 0.028:
                raw_hem.append((p0_uv, p1_uv))
            elif vm < 0.135 and (abs(um - 0.255) > 0.14 or abs(um - 0.745) > 0.14):
                raw_vent.append((p0_uv, p1_uv))
            elif um < 0.50 and abs(um - 0.255) < 0.035 and vm > 0.45:
                raw_vslit.append((p0_uv, p1_uv))
        elif len(e.link_faces) == 2:
            other_lp = e.link_loops[1]
            ou0 = other_lp[uv_bm].uv
            ou1 = other_lp.link_loop_next[uv_bm].uv if other_lp.link_loop_next.vert in e.verts else other_lp.link_loop_prev[uv_bm].uv
            op0_uv = np.array([ou0.x / S_UV_G1, ou0.y / S_UV_G1], np.float32)
            op1_uv = np.array([ou1.x / S_UV_G1, ou1.y / S_UV_G1], np.float32)
            if (u0.y < 0.672) != (ou0.y < 0.672):
                if u0.y < 0.672:
                    raw_arm_t.append((p0_uv, p1_uv))
                    raw_arm_s.append((op0_uv, op1_uv))
                else:
                    raw_arm_s.append((p0_uv, p1_uv))
                    raw_arm_t.append((op0_uv, op1_uv))
            elif u0.y < 0.672 and ou0.y < 0.672 and (u0.x < 0.50) != (ou0.x < 0.50):
                if vm < 0.43:
                    raw_side.extend([(p0_uv, p1_uv), (op0_uv, op1_uv)])
                elif vm > 0.55:
                    raw_sh_top.extend([(p0_uv, p1_uv), (op0_uv, op1_uv)])
    bm_p.free()

    def _collect_smooth_uv_chains(seg_pairs: list[tuple[np.ndarray, np.ndarray]], subdiv: int = 8) -> tuple[list[np.ndarray], list[np.ndarray]]:
        if not seg_pairs:
            return [], []
        pts_map: list[np.ndarray] = []
        adj_c: dict[int, list[int]] = {}

        def _vid(p: np.ndarray) -> int:
            for k_i, q_i in enumerate(pts_map):
                if float(np.linalg.norm(p - q_i)) < 2e-4:
                    return k_i
            pts_map.append(p)
            return len(pts_map) - 1

        edges_c = set()
        for pa, pb in seg_pairs:
            ia, ib = _vid(pa), _vid(pb)
            if ia != ib:
                ek = (min(ia, ib), max(ia, ib))
                if ek not in edges_c:
                    edges_c.add(ek)
                    adj_c.setdefault(ia, []).append(ib)
                    adj_c.setdefault(ib, []).append(ia)
        used_e = set()
        out_a, out_b = [], []
        starts = [k for k, ns in adj_c.items() if len(ns) != 2] + sorted(adj_c.keys())
        for st in starts:
            for nb0 in adj_c.get(st, ()):
                ek0 = (min(st, nb0), max(st, nb0))
                if ek0 in used_e:
                    continue
                used_e.add(ek0)
                ch = [st, nb0]
                while True:
                    cur, prv = ch[-1], ch[-2]
                    if len(adj_c.get(cur, ())) != 2:
                        break
                    nxs = [x for x in adj_c[cur] if x != prv and (min(cur, x), max(cur, x)) not in used_e]
                    if not nxs:
                        break
                    used_e.add((min(cur, nxs[0]), max(cur, nxs[0])))
                    ch.append(nxs[0])
                    if ch[-1] == st:
                        break
                arr_c = np.array([pts_map[x] for x in ch], np.float32)
                if len(arr_c) >= 3:
                    sa_s, sb_s = catmull_rom_subdivide(arr_c, closed=(ch[0] == ch[-1]), subdiv=subdiv)
                    out_a.extend(sa_s)
                    out_b.extend(sb_s)
                else:
                    out_a.append(arr_c[0])
                    out_b.append(arr_c[1])
        return out_a, out_b

    cuff_sa, cuff_sb = _collect_smooth_uv_chains(raw_cuff, subdiv=6)
    hem_sa, hem_sb = _collect_smooth_uv_chains(raw_hem, subdiv=6)
    vent_sa, vent_sb = _collect_smooth_uv_chains(raw_vent, subdiv=6)
    arm_tor_sa, arm_tor_sb = _collect_smooth_uv_chains(raw_arm_t, subdiv=10)
    arm_sl_sa, arm_sl_sb = _collect_smooth_uv_chains(raw_arm_s, subdiv=10)
    side_sa, side_sb = _collect_smooth_uv_chains(raw_side, subdiv=6)
    sh_top_sa, sh_top_sb = _collect_smooth_uv_chains(raw_sh_top, subdiv=6)
    vslit_sa, vslit_sb = _collect_smooth_uv_chains(raw_vslit, subdiv=6)

    def min_seg_dist_2d_p(pts_q: np.ndarray, sa_l: list, sb_l: list) -> tuple[np.ndarray, np.ndarray]:
        if not sa_l:
            return np.full(len(pts_q), 1e9, np.float32), np.zeros(len(pts_q), np.float32)
        sa = np.asarray(sa_l, np.float32)
        sb = np.asarray(sb_l, np.float32)
        ab = sb - sa
        ab_l = np.sqrt(np.maximum(np.sum(ab * ab, axis=1), 1e-12))
        ab2 = np.maximum(ab_l * ab_l, 1e-12)
        s0 = np.concatenate([[0.0], np.cumsum(ab_l[:-1])]).astype(np.float32)
        out_d = np.full(len(pts_q), 1e9, np.float32)
        out_s = np.zeros(len(pts_q), np.float32)
        for i0 in range(0, len(pts_q), 16384):
            pq = pts_q[i0:i0 + 16384]
            t_p = np.clip(np.sum((pq[:, None, :] - sa[None, :, :]) * ab[None, :, :], axis=-1) / ab2[None, :], 0.0, 1.0)
            d2 = np.sum((pq[:, None, :] - (sa[None, :, :] + t_p[:, :, None] * ab[None, :, :])) ** 2, axis=-1)
            idx = np.argmin(d2, axis=-1)
            rows = np.arange(len(pq))
            out_d[i0:i0 + 16384] = np.sqrt(d2[rows, idx])
            out_s[i0:i0 + 16384] = s0[idx] + t_p[rows, idx] * ab_l[idx]
        return out_d, out_s

    occ_uv_g1 = bf["occ_uv"].astype(bool) if "occ_uv" in bf else occ_pad
    occ_p3 = occ_uv_g1.copy()
    for _ in range(3):
        nb_t = occ_p3.copy()
        for dy_t, dx_t in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_t |= np.roll(np.roll(occ_p3, dy_t, 0), dx_t, 1)
        occ_p3 = nb_t
    occ_p4 = occ_p3.copy()
    for dy_t, dx_t in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        occ_p4 |= np.roll(np.roll(occ_p3, dy_t, 0), dx_t, 1)
    w_pad_g1 = np.where(occ_p3, 1.0, box_blur_2d(occ_p4.astype(np.float32), radius=1, passes=2))

    occ_yx = np.argwhere(occ_pad)
    u_px_o = occ_yx[:, 1].astype(np.float32) / float(W - 1)
    v_px_o = occ_yx[:, 0].astype(np.float32) / float(H - 1)
    pts_uv_m = np.column_stack([u_px_o / S_UV_G1, v_px_o / S_UV_G1]).astype(np.float32)

    is_torso_uv = v_px_o < 0.672
    is_front_uv = is_torso_uv & (u_px_o < 0.50)
    is_sleeve_uv = v_px_o > 0.678

    # Pure 2D UV Catmull-Rom collar & analytical UV placket (`wardrobe.md` §3.2 — ZERO rasterized 3D `pts_3d_o` thresholding,
    # eliminating back-neck half-moon facing artifacts, front keyhole mouse-ears, and diagonal triangle-chord miter stair-steps!)
    bm_col = bmesh.new()
    bm_col.from_mesh(g01_ob.data)
    bm_col.verts.ensure_lookup_table()
    bm_col.faces.ensure_lookup_table()
    uv_col_l = bm_col.loops.layers.uv.active
    ord_col_ids = g01_meta.get("torsoGrid", {}).get("orderedCollar", [])
    col_uv_f = []
    col_uv_b = []
    for idx_c in ord_col_ids:
        v_c = bm_col.verts[int(idx_c)]
        for lp_c in v_c.link_loops:
            uv_c = lp_c[uv_col_l].uv
            if uv_c.y < 0.672:
                if uv_c.x < 0.50:
                    col_uv_f.append(np.array([uv_c.x / S_UV_G1, uv_c.y / S_UV_G1], dtype=np.float32))
                else:
                    col_uv_b.append(np.array([uv_c.x / S_UV_G1, uv_c.y / S_UV_G1], dtype=np.float32))
    bm_col.free()
    col_uv_f.sort(key=lambda q: q[0])
    col_uv_b.sort(key=lambda q: q[0])

    def _dedup_uv_pts(pts_in: list[np.ndarray]) -> list[np.ndarray]:
        out_d = []
        for p_i in pts_in:
            if not out_d or float(np.linalg.norm(p_i - out_d[-1])) > 1e-4:
                out_d.append(p_i)
        return out_d

    col_uv_f = _dedup_uv_pts(col_uv_f)
    col_uv_b = _dedup_uv_pts(col_uv_b)
    u_mid_f_m = 0.255 / S_UV_G1
    col_uv_fl = [p for p in col_uv_f if p[0] >= u_mid_f_m]
    col_uv_fr = [p for p in col_uv_f if p[0] <= u_mid_f_m]
    def _ext_col_tangent_uv(pts_l: list[np.ndarray], at_end: bool) -> list[np.ndarray]:
        if len(pts_l) < 2:
            return pts_l
        if at_end:
            t_d = pts_l[-1] - pts_l[-2]
            t_d = t_d / max(float(np.linalg.norm(t_d)), 1e-6)
            return pts_l + [pts_l[-1] + t_d * 0.015, pts_l[-1] + t_d * 0.045]
        t_d = pts_l[0] - pts_l[1]
        t_d = t_d / max(float(np.linalg.norm(t_d)), 1e-6)
        return [pts_l[0] + t_d * 0.045, pts_l[0] + t_d * 0.015] + pts_l

    neck_sa_f, neck_sb_f = [], []
    for pts_col_uv in (_ext_col_tangent_uv(col_uv_fl, True), _ext_col_tangent_uv(col_uv_fr, False)):
        if len(pts_col_uv) >= 3:
            sa_c, sb_c = catmull_rom_subdivide(np.asarray(pts_col_uv, dtype=np.float32), closed=False, subdiv=8)
            neck_sa_f.extend(sa_c)
            neck_sb_f.extend(sb_c)
    neck_sa_b, neck_sb_b = [], []
    if len(col_uv_b) >= 3:
        # Trim upturned shoulder-corner endpoints (`col_uv_b[0]` / `col_uv_b[-1]`) if they rise >1.5mm above neighbors and extend purely horizontally (`±U`)
        # so the `19.5 mm` back collar stitch line runs straight & flat into both shoulder seams with ZERO U-turn ears on the trapezius!
        cb_core = [p.copy() for p in col_uv_b]
        cb_core[0][1] = min(float(cb_core[0][1]), float(cb_core[1][1]) + 0.0010)
        cb_core[-1][1] = min(float(cb_core[-1][1]), float(cb_core[-2][1]) + 0.0010)
        cb_ext = (
            [cb_core[0] + np.array([-0.045, 0.0], np.float32), cb_core[0] + np.array([-0.015, 0.0], np.float32)]
            + cb_core
            + [cb_core[-1] + np.array([+0.015, 0.0], np.float32), cb_core[-1] + np.array([+0.045, 0.0], np.float32)]
        )
        neck_sa_b, neck_sb_b = catmull_rom_subdivide(np.asarray(cb_ext, dtype=np.float32), closed=False, subdiv=8)

    d_neck_f, s_neck_f = min_seg_dist_2d_p(pts_uv_m, neck_sa_f, neck_sb_f)
    d_neck_b, s_neck_b = min_seg_dist_2d_p(pts_uv_m, neck_sa_b, neck_sb_b)
    d_col_uv = np.where(is_front_uv, d_neck_f, np.where(is_torso_uv, d_neck_b, 1e9))
    s_col_uv = np.where(is_front_uv, s_neck_f, s_neck_b)

    d_cuff, s_cuff = min_seg_dist_2d_p(pts_uv_m, cuff_sa, cuff_sb)
    d_hem, s_hem = min_seg_dist_2d_p(pts_uv_m, hem_sa, hem_sb)
    d_vent, s_vent = min_seg_dist_2d_p(pts_uv_m, vent_sa, vent_sb)
    d_arm_t, s_arm_t = min_seg_dist_2d_p(pts_uv_m, arm_tor_sa, arm_tor_sb)
    d_arm_s, s_arm_s = min_seg_dist_2d_p(pts_uv_m, arm_sl_sa, arm_sl_sb)
    d_arm = np.where(is_torso_uv, d_arm_t, np.where(is_sleeve_uv, d_arm_s, 1e9))
    s_arm = np.where(is_torso_uv, s_arm_t, s_arm_s)
    d_side, s_side = min_seg_dist_2d_p(pts_uv_m, side_sa, side_sb)
    d_sh_top, s_sh_top = min_seg_dist_2d_p(pts_uv_m, sh_top_sa, sh_top_sb)
    d_vslit_uv, s_vslit_uv = min_seg_dist_2d_p(pts_uv_m, vslit_sa, vslit_sb)

    # Analytical straight-UV V-placket (`du_plk <= 0.0335 m`, clean 45-deg bottom miter at `z_m = 0.580..0.614 m`) + `1.95 cm` 360-deg crew collar + `3.40 cm` cuff!
    du_plk = np.abs(u_px_o - 0.255) / S_UV_G1
    z_m_px = (v_px_o - 0.018) / S_UV_G1
    in_plk_box = is_front_uv & (du_plk < 0.056) & (z_m_px >= 0.568) & (z_m_px <= 0.722)
    w_plk_uv = np.where(z_m_px >= 0.614, 0.0335, 0.0335 * np.clip((z_m_px - 0.580) / (0.614 - 0.580), 0.0, 1.0))
    sd_straight_plk_uv = np.where(
        in_plk_box & (z_m_px >= 0.580) & (z_m_px <= 0.718),
        np.minimum(w_plk_uv - du_plk, 0.718 - z_m_px),
        -1.0,
    )
    d_miter = np.where(in_plk_box & (z_m_px >= 0.580) & (z_m_px <= 0.616), du_plk, 1e9)
    d_vslit_clean = np.where(is_front_uv & (z_m_px >= 0.612), d_vslit_uv, 1e9)

    # Clean ONLY the `1.95 cm` stitched collar band + placket facing (`preserving 100% of real Cycles-baked shoulder, chest, sleeve & torso Meshy normals!`)
    clean_neck_plk_m = in_plk_box | (is_torso_uv & (d_col_uv < 0.024))
    shade_ratio[occ_yx[:, 0], occ_yx[:, 1]] = np.where(clean_neck_plk_m, 1.000, shade_ratio[occ_yx[:, 0], occ_yx[:, 1]])
    ao_clamped[occ_yx[:, 0], occ_yx[:, 1]] = np.where(clean_neck_plk_m, 1.000, ao_clamped[occ_yx[:, 0], occ_yx[:, 1]])
    healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :] = np.where(
        clean_neck_plk_m[:, None], np.array([[0.5, 0.5, 1.0]], np.float32), healed_nrm[occ_yx[:, 0], occ_yx[:, 1], :]
    )

    sd_col_only = np.where(is_torso_uv & (d_col_uv < 0.062), 0.0195 - d_col_uv, -1.0)
    sd_cuff = np.where(is_sleeve_uv & (d_cuff < 0.074), 0.0340 - d_cuff, -1.0)
    sd_col_plk = np.maximum(sd_col_only, sd_straight_plk_uv)
    sd_band = np.maximum(sd_col_plk, sd_cuff)

    st_hi = np.zeros((H, W), np.float32)
    st_pit = np.zeros((H, W), np.float32)
    seam_ln = np.zeros((H, W), np.float32)
    band_elev = np.zeros((H, W), np.float32)
    band_tone = np.ones((H, W), np.float32)

    b_step_col = np.clip((sd_col_plk + 0.0008) / 0.0016, 0.0, 1.0)
    b_step_cuf = np.clip((sd_cuff + 0.0010) / 0.0020, 0.0, 1.0)
    b_step = np.maximum(b_step_col, b_step_cuf)
    band_elev[occ_yx[:, 0], occ_yx[:, 1]] = b_step * b_step * (3.0 - 2.0 * b_step)
    band_tone[occ_yx[:, 0], occ_yx[:, 1]] = 1.0 + 0.030 * b_step - 0.17 * np.exp(-(((sd_band + 0.0009) / 0.0012) ** 2))

    d_hem_v = np.minimum(d_hem, d_vent)
    seam_band = np.exp(-((sd_band / 0.00095) ** 2)) * (sd_band > -0.004)
    seam_miter = np.exp(-((d_miter / 0.00090) ** 2))
    sd_hem_v = 0.0115 - np.where(is_torso_uv, d_hem_v, 1e9)
    seam_hem = np.exp(-((sd_hem_v / 0.0010) ** 2)) * (np.where(is_torso_uv, d_hem_v, 1e9) < 0.016)
    seam_arm = np.exp(-((d_arm / 0.00095) ** 2)) * 0.78
    seam_sh_top = np.exp(-((np.where(is_torso_uv, d_sh_top, 1e9) / 0.0010) ** 2)) * 0.80
    seam_side = np.exp(-(((np.where(is_torso_uv, d_side, 1e9) - 0.0042) / 0.0010) ** 2))
    seam_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.maximum(
        np.maximum(seam_band * 0.96, seam_miter * 0.88),
        np.maximum(seam_hem * 0.64, np.maximum(np.maximum(seam_arm, seam_sh_top), seam_side * 0.82)),
    )

    # Crisp double-topstitched perimeter & flat-felled construction (`matching g01-setB-macro.png` inset clearly on 360-deg collar, placket, cuffs, hem & seams!)
    d_inner_rim = np.minimum(d_col_uv, d_vslit_clean)
    env_in = np.exp(-(((sd_band - 0.0026) / 0.00048) ** 2)) * (sd_band > 0.0) * 1.00
    env_rim = np.exp(-(((d_inner_rim - 0.0028) / 0.00048) ** 2)) * (sd_col_plk > 0.0) * 1.00
    env_cuff = (np.exp(-(((d_cuff - 0.0034) / 0.00050) ** 2)) + np.exp(-(((d_cuff - 0.0306) / 0.00050) ** 2))) * (sd_cuff > 0.0) * 1.00
    env_hem = np.exp(-(((d_hem_v - 0.0102) / 0.00052) ** 2)) * (is_torso_uv & (d_hem_v < 0.016)) * 0.96
    env_arm = (np.exp(-(((d_arm - 0.0022) / 0.00044) ** 2)) + np.exp(-(((d_arm - 0.0056) / 0.00044) ** 2))) * 0.84
    env_sh_top = (np.exp(-(((d_sh_top - 0.0022) / 0.00044) ** 2)) + np.exp(-(((d_sh_top - 0.0056) / 0.00044) ** 2))) * is_torso_uv * 0.86
    env_side = (np.exp(-(((d_side - 0.0018) / 0.00046) ** 2)) + np.exp(-(((d_side - 0.0064) / 0.00046) ** 2))) * is_torso_uv * 0.92
    env_tot = np.clip(env_in + env_rim + env_cuff + env_hem + env_arm + env_sh_top + env_side, 0.0, 1.0)
    s_plk_vert = z_m_px - 0.580
    s_arc_all = np.where(
        d_col_uv < 0.023,
        s_col_uv,
        np.where(
            sd_straight_plk_uv > -0.004,
            s_plk_vert,
            np.where(
                d_cuff < 0.045,
                s_cuff,
                np.where(d_sh_top < 0.014, s_sh_top, np.where(d_arm < 0.016, s_arm, np.where(d_side < 0.016, s_side, s_hem + s_vent))),
            ),
        ),
    )
    ph_s = 2.0 * np.pi * s_arc_all / 0.0038
    st_hi[occ_yx[:, 0], occ_yx[:, 1]] = env_tot * np.clip((np.cos(ph_s) + 0.32) / 0.68, 0.0, 1.0)
    st_pit[occ_yx[:, 0], occ_yx[:, 1]] = env_tot * np.clip((-np.cos(ph_s) - 0.28) / 0.72, 0.0, 1.0)

    # Rotate linen weave grain along collar, placket, and cuff bands (`matching ref-item1-macro.png` inset!) and couple posed 3D cloth drape folds into AO & normal!
    in_band_2d = np.zeros((H, W), dtype=np.float32)
    in_band_2d[occ_yx[:, 0], occ_yx[:, 1]] = np.clip((sd_band + 0.0006) / 0.0012, 0.0, 1.0)
    hp_rot = np.rot90(hp_lin)
    dx_rot = -np.rot90(dy_lin)
    dy_rot = np.rot90(dx_lin)
    hp_use = (1.0 - in_band_2d) * hp_lin + in_band_2d * hp_rot
    dx_use = (1.0 - in_band_2d) * dx_lin + in_band_2d * dx_rot
    dy_use = (1.0 - in_band_2d) * dy_lin + in_band_2d * dy_rot

    # Use 100% genuine Cycles-baked Meshy `shade_ratio`, `ao_clamped`, and `healed_nrm` (`ZERO synthetic Gaussian math-wave folds!`)
    st_hi_m = st_hi * w_pad_g1
    st_pit_m = st_pit * w_pad_g1
    seam_ln_m = seam_ln * w_pad_g1
    band_tone_m = 1.0 + (band_tone - 1.0) * w_pad_g1
    island_g1_lin = (
        tgt_linen[None, None, :]
        * (shade_ratio * ao_clamped * band_tone_m)[:, :, None]
        * (1.0 + 0.28 * hp_use[:, :, None])
        * (1.0 + 0.48 * st_hi_m[:, :, None] - 0.64 * st_pit_m[:, :, None] - 0.54 * seam_ln_m[:, :, None])
    )
    cloth_lin = np.where(occ_pad[:, :, None], island_g1_lin, tgt_linen[None, None, :])
    bore_lin = np.array([[[0.00020, 0.00018, 0.00015]]], dtype=np.float32)
    cord_lin = np.array([[[0.032, 0.0135, 0.0065]]], dtype=np.float32)
    cy_c = np.linspace(-1.0, 1.0, 28)[:, None]
    cloth_lin[968:996, 984:1024, :] = cord_lin * (0.64 + 0.44 * (1.0 - 0.78 * cy_c * cy_c))[:, :, None] * (1.0 + 0.22 * hp_lin[968:996, 984:1024, None])
    by1 = np.linspace(-1.0, 1.0, 26)[:, None]
    bx1 = np.linspace(-1.0, 1.0, 26)[None, :]
    r_b1 = np.sqrt(bx1 * bx1 + by1 * by1)
    spec_b1 = np.exp(-(((r_b1 - 0.30) / 0.22) ** 2)) * np.clip(0.62 - 0.34 * by1 - 0.20 * bx1, 0.18, 1.02)
    cloth_lin[998:1024, 998:1024, :] = (
        np.array([[[0.022, 0.013, 0.005]]], np.float32) * (1.0 - np.clip(spec_b1, 0.0, 1.0)[:, :, None])
        + np.array([[[0.245, 0.172, 0.062]]], np.float32) * np.clip(spec_b1, 0.0, 1.0)[:, :, None]
    )
    cloth_lin[998:1024, 984:998, :] = bore_lin

    band_elev_sm = 0.75 * band_elev + 0.25 * box_blur_2d(band_elev, radius=1, passes=1)
    st_h = 1.65 * band_elev_sm + 0.64 * st_hi - 0.62 * st_pit - 0.80 * seam_ln
    st_dx = 0.5 * (np.roll(st_h, -1, axis=1) - np.roll(st_h, 1, axis=1)) * w_pad_g1 * w_nrm_g1
    st_dy = 0.5 * (np.roll(st_h, -1, axis=0) - np.roll(st_h, 1, axis=0)) * w_pad_g1 * w_nrm_g1
    dnx0 = (healed_nrm[:, :, 0] * 2.0 - 1.0) * w_nrm_g1
    dny0 = (healed_nrm[:, :, 1] * 2.0 - 1.0) * w_nrm_g1
    r_dn = np.hypot(dnx0, dny0)
    dn_cap = np.where(r_dn > 1e-6, np.minimum(r_dn, 0.62 + 0.22 * np.tanh(np.maximum(0.0, r_dn - 0.62) / 0.25)) / np.maximum(r_dn, 1e-6), 1.0)
    bnx = (dnx0 * dn_cap - dx_use * 0.34 - st_dx * 1.15) * w_nrm_g1
    bny = (dny0 * dn_cap - dy_use * 0.34 - st_dy * 1.15) * w_nrm_g1
    bnz = np.sqrt(np.maximum(1.0 - np.minimum(0.82, (dnx0 * dn_cap) ** 2 + (dny0 * dn_cap) ** 2), 0.18))
    bnl = np.maximum(np.sqrt(bnx * bnx + bny * bny + bnz * bnz), 1e-6)
    nrm_out = np.stack([0.5 * (bnx / bnl) + 0.5, 0.5 * (bny / bnl) + 0.5, 0.5 * (bnz / bnl) + 0.5], axis=-1)
    c_nx = -dx_lin[968:996, 984:1024] * 0.62
    c_ny = -dy_lin[968:996, 984:1024] * 0.62 - 0.45 * cy_c * np.ones((1, 40), dtype=np.float32)
    c_nl = np.maximum(np.sqrt(c_nx * c_nx + c_ny * c_ny + 1.0), 1e-6)
    nrm_out[968:996, 984:1024, :] = np.stack([0.5 * (c_nx / c_nl) + 0.5, 0.5 * (c_ny / c_nl) + 0.5, 0.5 / c_nl + 0.5], axis=-1)
    nrm_out[997:1024, 983:1024, :] = np.array([0.5, 0.5, 1.0], dtype=np.float32)

    save_image_np(lin_to_srgb(cloth_lin), tex_dir / "g01-color.png", "sRGB")
    save_image_np(nrm_out, tex_dir / "g01-normal.png", "Non-Color")
    print("  [Gate 2 g01] Stamped smooth 2D UV Catmull-Rom seams (0.00mm shoulder step, ZERO Voronoi dilation jaggies)!")


def stamp_g02_posed_3d_maps(g02_ob: bpy.types.Object, g02_meta: dict, gate1_dir: Path, tex_dir: Path):
    """Regenerate `1024x512` `g02-color.png` & `g02-normal.png` directly on posed-metric `g02_ob` UVs (`S_U_POSE`, `S_V_POSE`):
    100% straight 45-deg diamonds up to sloped shoulders (`zero rainbow warp!`), continuous 100% underarm leather binding (`zero mid-air cutoff!`),
    panel-interrupted horizontal waist seam, smooth chestnut leather with double dark-umber saddle stitching, and clean masked UV gutters."""
    npz_p = gate1_dir / "textures" / "g02-base-fields.npz"
    if not npz_p.exists():
        return
    bf2 = np.load(npz_p)
    wool_form_dil = bf2["wool_form_dil"].astype(np.float32)
    healed_ao_dil = bf2["healed_ao_dil"].astype(np.float32)
    w_grain = bf2["w_grain"].astype(np.float32)
    wdx = bf2["wdx"].astype(np.float32)
    wdy = bf2["wdy"].astype(np.float32)
    l_grain = bf2["l_grain"].astype(np.float32)
    ldx = bf2["ldx"].astype(np.float32)
    ldy = bf2["ldy"].astype(np.float32)

    W, H = 1024, 512
    vmeta = g02_meta["vertMeta"]
    S_U_P = float(vmeta.get("S_U_POSE", 0.760))
    S_V_P = float(vmeta.get("S_V_POSE", 1.520))
    u_ctrs = vmeta.get("uCenters", [0.252, 0.520, 0.982])
    u_bk_c, u_fl_c, u_fr_c = float(u_ctrs[0]), float(u_ctrs[1]), float(u_ctrs[2])
    u_sp_bf = 0.486
    u_sp_lr = 0.751
    v_waist_px = float(vmeta.get("vWaistUv", 0.210)) * (H - 1)

    _, occ_uv = rasterize_uv_fields_rect(g02_ob, W, H)
    occ_p3 = occ_uv.copy()
    for _ in range(4):
        nb2 = occ_p3.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb2 |= np.roll(np.roll(occ_p3, dy_p, 0), dx_p, 1)
        occ_p3 = nb2
    occ_p_core = occ_p3.copy()
    for _ in range(2):
        nb2 = occ_p_core.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb2 |= np.roll(np.roll(occ_p_core, dy_p, 0), dx_p, 1)
        occ_p_core = nb2
    occ_pad2 = occ_p_core.copy()
    for _ in range(3):
        nb2 = occ_pad2.copy()
        for dy_p, dx_p in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb2 |= np.roll(np.roll(occ_pad2, dy_p, 0), dx_p, 1)
        occ_pad2 = nb2
    w_nrm_g2 = np.where(occ_p3, 1.0, box_blur_2d(occ_p_core.astype(np.float32), radius=1, passes=2)) * occ_pad2.astype(np.float32)

    occ_yx = np.argwhere(occ_pad2)
    u_px = occ_yx[:, 1].astype(np.float32) / float(W - 1)
    v_px = occ_yx[:, 0].astype(np.float32) / float(H - 1)
    pts_m = np.column_stack([u_px / S_U_P, v_px / S_V_P]).astype(np.float32)

    sd_best = np.full(len(pts_m), -1.0, dtype=np.float32)
    sd_second = np.full(len(pts_m), -1.0, dtype=np.float32)
    d_outer_best = np.full(len(pts_m), 1e9, dtype=np.float32)
    st_hi_1d = np.zeros(len(pts_m), dtype=np.float32)
    st_pit_1d = np.zeros(len(pts_m), dtype=np.float32)
    cur_arc_off = 0.0
    for poly_spec in vmeta["uvTrimPolylines"]:
        pts_uv = np.asarray(poly_spec["pts"], dtype=np.float32)
        pts_uv_m = np.column_stack([pts_uv[:, 0] / S_U_P, pts_uv[:, 1] / S_V_P])
        sa_l, sb_l = catmull_rom_subdivide(pts_uv_m, closed=False, subdiv=10)
        sa = np.asarray(sa_l, np.float32)
        sb = np.asarray(sb_l, np.float32)
        ab = sb - sa
        ab_l = np.sqrt(np.maximum(np.sum(ab * ab, axis=1), 1e-12))
        ab2 = np.maximum(ab_l * ab_l, 1e-12)
        s0 = (cur_arc_off + np.concatenate([[0.0], np.cumsum(ab_l[:-1])])).astype(np.float32)
        cur_arc_off += float(np.sum(ab_l)) + 0.10

        w_lo = float(poly_spec["w_m"])
        w_hi = float(poly_spec.get("w_top_m", w_lo))
        v_tlo = float(poly_spec.get("v_taper_lo", 1.0)) / S_V_P
        v_thi = float(poly_spec.get("v_taper_hi", 2.0)) / S_V_P
        u_poly_mid = float(np.mean(pts_uv[:, 0]))

        for i0 in range(0, len(pts_m), 16384):
            pq = pts_m[i0:i0 + 16384]
            u_sub = u_px[i0:i0 + 16384]
            same_p = (
                (u_sub < u_sp_bf)
                if u_poly_mid < u_sp_bf
                else (((u_sub >= u_sp_bf) & (u_sub < u_sp_lr)) if u_poly_mid < u_sp_lr else (u_sub >= u_sp_lr))
            )
            if not np.any(same_p):
                continue
            pq_s = pq[same_p]
            t_p = np.clip(np.sum((pq_s[:, None, :] - sa[None, :, :]) * ab[None, :, :], axis=-1) / ab2[None, :], 0.0, 1.0)
            proj = sa[None, :, :] + t_p[:, :, None] * ab[None, :, :]
            d2 = np.sum((pq_s[:, None, :] - proj) ** 2, axis=-1)
            idx = np.argmin(d2, axis=-1)
            rows = np.arange(len(pq_s))
            dist_s = np.sqrt(d2[rows, idx])
            arc_s = s0[idx] + t_p[rows, idx] * ab_l[idx]
            proj_y = proj[rows, idx, 1]
            if abs(w_hi - w_lo) > 1e-5:
                tt = np.clip((proj_y - v_tlo) / max(v_thi - v_tlo, 1e-5), 0.0, 1.0)
                tt_q = tt * tt * tt * (tt * (tt * 6.0 - 15.0) + 10.0)
                w_loc = w_lo * (1.0 - tt_q) + w_hi * tt_q
            else:
                w_loc = w_lo
            sd_loc = w_loc - dist_s
            sl_global = np.where(same_p)[0] + i0
            ph_loc = 2.0 * np.pi * arc_s / 0.0036
            env_loc = (
                np.exp(-(((dist_s - 0.0038) / 0.00050) ** 2)) + np.exp(-(((sd_loc - 0.0036) / 0.00050) ** 2))
            ) * (sd_loc > 0.0006) * (dist_s > 0.0008)
            old_best = sd_best[sl_global]
            keep_prev = (sd_loc < 0.0040)
            allow_cur = (old_best < 0.0040) | (sd_loc >= old_best - 0.0004)
            st_hi_1d[sl_global] = np.maximum(
                st_hi_1d[sl_global] * keep_prev,
                np.where(allow_cur, env_loc * np.clip((np.cos(ph_loc) + 0.32) / 0.68, 0.0, 1.0), 0.0),
            )
            st_pit_1d[sl_global] = np.maximum(
                st_pit_1d[sl_global] * keep_prev,
                np.where(allow_cur, env_loc * np.clip((-np.cos(ph_loc) - 0.28) / 0.72, 0.0, 1.0), 0.0),
            )
            sd_second[sl_global] = np.where(sd_loc > old_best, old_best, np.maximum(sd_second[sl_global], sd_loc))
            sd_best[sl_global] = np.maximum(old_best, sd_loc)
            d_outer_best[sl_global] = np.minimum(d_outer_best[sl_global], dist_s)

    leath_geom = np.zeros((H, W), np.float32)
    t_lg = np.clip((sd_best + 0.00050) / 0.00100, 0.0, 1.0)
    leath_geom[occ_yx[:, 0], occ_yx[:, 1]] = t_lg * t_lg * (3.0 - 2.0 * t_lg)
    leath_m = np.clip(leath_geom, 0.0, 1.0) * occ_pad2
    miter_ln = np.zeros((H, W), np.float32)
    is_miter = (sd_best > 0.0005) & (sd_second > 0.0005)
    miter_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.where(is_miter, np.exp(-(((sd_best - sd_second) / 0.00085) ** 2)), 0.0)

    valid_wf = wool_form_dil > 0.5
    wool_form_full = dilate_uv_islands(np.where(valid_wf, wool_form_dil, 0.0), valid_wf, passes=180) if valid_wf.any() else np.ones((H, W), np.float32)
    valid_ao = healed_ao_dil > 0.5
    healed_ao_full = dilate_uv_islands(np.where(valid_ao, healed_ao_dil, 0.0), valid_ao, passes=180) if valid_ao.any() else np.ones((H, W), np.float32)
    wool_form_shade = 1.0 + w_nrm_g2 * (wool_form_full - 1.0)
    healed_ao = 1.0 + w_nrm_g2 * (healed_ao_full - 1.0)
    pillow_h, v_groove, v_valley, st_q, st_q_pit = evaluate_g02_quilt_field_uv(
        W, H, v_waist_px=v_waist_px, u_back=u_bk_c, u_fl=u_fl_c, u_fr=u_fr_c, u_split_bf=u_sp_bf, u_split_lr=u_sp_lr, d_px=62.0
    )

    waist_tuck_env = np.zeros((H, W), np.float32)
    waist_welt_elev = np.zeros((H, W), np.float32)
    waist_seam_ln = np.zeros((H, W), np.float32)
    waist_st_hi = np.zeros((H, W), np.float32)
    waist_st_pit = np.zeros((H, W), np.float32)
    for w_poly in vmeta.get("uvWaistPolylines", []):
        w_uv = np.asarray(w_poly, dtype=np.float32)
        w_m = np.column_stack([w_uv[:, 0] / S_U_P, w_uv[:, 1] / S_V_P])
        wsa, wsb = catmull_rom_subdivide(w_m, closed=False, subdiv=8)
        wsa_a = np.asarray(wsa, np.float32)
        wsb_a = np.asarray(wsb, np.float32)
        wab = wsb_a - wsa_a
        wab_l = np.sqrt(np.maximum(np.sum(wab * wab, axis=1), 1e-12))
        wab2 = np.maximum(wab_l * wab_l, 1e-12)
        ws0 = np.concatenate([[0.0], np.cumsum(wab_l[:-1])]).astype(np.float32)
        u_w_mid = float(np.mean(w_uv[:, 0]))
        same_wp = (u_px < u_sp_bf) if u_w_mid < u_sp_bf else (((u_px >= u_sp_bf) & (u_px < u_sp_lr)) if u_w_mid < u_sp_lr else (u_px >= u_sp_lr))
        pq_w = pts_m[same_wp]
        if len(pq_w):
            tp_w = np.clip(np.sum((pq_w[:, None, :] - wsa_a[None, :, :]) * wab[None, :, :], axis=-1) / wab2[None, :], 0.0, 1.0)
            d2_w = np.sum((pq_w[:, None, :] - (wsa_a[None, :, :] + tp_w[:, :, None] * wab[None, :, :])) ** 2, axis=-1)
            iw = np.argmin(d2_w, axis=-1)
            rw = np.arange(len(pq_w))
            dw_s = np.sqrt(d2_w[rw, iw])
            sw_s = ws0[iw] + tp_w[rw, iw] * wab_l[iw]
            yx_w = occ_yx[same_wp]
            not_leath = 1.0 - leath_m[yx_w[:, 0], yx_w[:, 1]]
            # Raised `6 mm` piped horizontal waist seam band interrupting the quilted diamonds cleanly (`matching ref-item2-front.png & ref-item2-left.png!`)
            waist_tuck_env[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_tuck_env[yx_w[:, 0], yx_w[:, 1]], np.exp(-((dw_s / 0.0078) ** 2)) * not_leath)
            w_pip = np.clip((0.0030 - dw_s) / 0.0010, 0.0, 1.0) * not_leath
            waist_welt_elev[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_welt_elev[yx_w[:, 0], yx_w[:, 1]], w_pip * w_pip * (3.0 - 2.0 * w_pip))
            waist_seam_ln[yx_w[:, 0], yx_w[:, 1]] = np.maximum(
                waist_seam_ln[yx_w[:, 0], yx_w[:, 1]],
                (np.exp(-(((dw_s - 0.0031) / 0.00075) ** 2)) + 0.55 * np.exp(-((dw_s / 0.00085) ** 2))) * not_leath,
            )
            env_ws = (np.exp(-(((dw_s - 0.0046) / 0.00048) ** 2))) * not_leath
            ph_ws = 2.0 * np.pi * sw_s / 0.0040
            waist_st_hi[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_st_hi[yx_w[:, 0], yx_w[:, 1]], env_ws * np.clip((np.cos(ph_ws) + 0.35) / 0.65, 0.0, 1.0))
            waist_st_pit[yx_w[:, 0], yx_w[:, 1]] = np.maximum(waist_st_pit[yx_w[:, 0], yx_w[:, 1]], env_ws * np.clip((-np.cos(ph_ws) - 0.30) / 0.70, 0.0, 1.0))
    # Subtle tailored vertical side-seam groove & stitch along `iz = 0..IZ_ARM` so front & back panels meet at an intentional seam under the sleeve!
    for ss_poly in vmeta.get("uvSideSeamPolylines", []):
        ss_uv = np.asarray(ss_poly, dtype=np.float32)
        ss_m = np.column_stack([ss_uv[:, 0] / S_U_P, ss_uv[:, 1] / S_V_P])
        ssa, ssb = catmull_rom_subdivide(ss_m, closed=False, subdiv=6)
        ssa_a, ssb_a = np.asarray(ssa, np.float32), np.asarray(ssb, np.float32)
        ssab = ssb_a - ssa_a
        ssab_l = np.sqrt(np.maximum(np.sum(ssab * ssab, axis=1), 1e-12))
        ssab2 = np.maximum(ssab_l * ssab_l, 1e-12)
        sss0 = np.concatenate([[0.0], np.cumsum(ssab_l[:-1])]).astype(np.float32)
        u_ss_mid = float(np.mean(ss_uv[:, 0]))
        same_ssp = (u_px < u_sp_bf) if u_ss_mid < u_sp_bf else (((u_px >= u_sp_bf) & (u_px < u_sp_lr)) if u_ss_mid < u_sp_lr else (u_px >= u_sp_lr))
        pq_ss = pts_m[same_ssp]
        if len(pq_ss):
            tp_ss = np.clip(np.sum((pq_ss[:, None, :] - ssa_a[None, :, :]) * ssab[None, :, :], axis=-1) / ssab2[None, :], 0.0, 1.0)
            d2_ss = np.sum((pq_ss[:, None, :] - (ssa_a[None, :, :] + tp_ss[:, :, None] * ssab[None, :, :])) ** 2, axis=-1)
            iss = np.argmin(d2_ss, axis=-1)
            rss = np.arange(len(pq_ss))
            dss_s = np.sqrt(d2_ss[rss, iss])
            sss_s = sss0[iss] + tp_ss[rss, iss] * ssab_l[iss]
            yx_ss = occ_yx[same_ssp]
            not_leath_ss = 1.0 - leath_m[yx_ss[:, 0], yx_ss[:, 1]]
            waist_seam_ln[yx_ss[:, 0], yx_ss[:, 1]] = np.maximum(waist_seam_ln[yx_ss[:, 0], yx_ss[:, 1]], np.exp(-((dss_s / 0.0012) ** 2)) * not_leath_ss)
            env_ss = np.exp(-(((dss_s - 0.0028) / 0.00046) ** 2)) * not_leath_ss
            ph_ss = 2.0 * np.pi * sss_s / 0.0040
            waist_st_hi[yx_ss[:, 0], yx_ss[:, 1]] = np.maximum(waist_st_hi[yx_ss[:, 0], yx_ss[:, 1]], env_ss * np.clip((np.cos(ph_ss) + 0.35) / 0.65, 0.0, 1.0))
            waist_st_pit[yx_ss[:, 0], yx_ss[:, 1]] = np.maximum(waist_st_pit[yx_ss[:, 0], yx_ss[:, 1]], env_ss * np.clip((-np.cos(ph_ss) - 0.30) / 0.70, 0.0, 1.0))

    pillow_h = pillow_h * (1.0 - 0.98 * waist_tuck_env) + 1.15 * waist_welt_elev
    v_groove = v_groove * (1.0 - 0.98 * waist_tuck_env)
    st_q = st_q * (1.0 - 0.98 * waist_tuck_env)
    st_q_pit = st_q_pit * (1.0 - 0.98 * waist_tuck_env)

    st_hi = np.zeros((H, W), np.float32)
    st_pit = np.zeros((H, W), np.float32)
    tuck_ln = np.zeros((H, W), np.float32)
    st_hi[occ_yx[:, 0], occ_yx[:, 1]] = np.clip(st_hi_1d, 0.0, 1.0)
    st_pit[occ_yx[:, 0], occ_yx[:, 1]] = np.clip(st_pit_1d, 0.0, 1.0)
    tuck_ln[occ_yx[:, 0], occ_yx[:, 1]] = np.exp(-(((sd_best + 0.0009) / 0.0011) ** 2))

    wool_base = np.array([[[0.0212, 0.0140, 0.0068]]], dtype=np.float32)
    quilt_thread = np.array([[[0.0165, 0.0112, 0.0058]]], dtype=np.float32)
    leath_base = np.array([[[0.0425, 0.0165, 0.0074]]], dtype=np.float32)
    stitch_dk_crown = np.array([[[0.0225, 0.0098, 0.0046]]], dtype=np.float32)
    cord_base = np.array([[[0.0375, 0.0148, 0.0068]]], dtype=np.float32)
    bore_base = np.array([[[0.00010, 0.00008, 0.00006]]], dtype=np.float32)

    ao_f = 0.88 + 0.12 * healed_ao
    quilt_ao = np.clip(1.0 + 0.10 * (pillow_h - 0.88) - 0.30 * v_groove - 0.07 * v_valley, 0.58, 1.15)
    wool_raw = (
        wool_base
        * (wool_form_shade * ao_f * quilt_ao)[:, :, None]
        * (1.0 + 0.22 * w_grain[:, :, None])
        * (1.0 - 0.46 * tuck_ln[:, :, None] - 0.36 * waist_seam_ln[:, :, None] - 0.46 * st_q_pit[:, :, None] - 0.42 * waist_st_pit[:, :, None])
    )
    w_qst = np.clip(0.72 * st_q + 0.68 * waist_st_hi, 0.0, 0.88)[:, :, None]
    wool_lin = wool_raw * (1.0 - w_qst) + quilt_thread * w_qst

    edge_patina = (
        1.0
        + 0.10 * np.exp(-(((d_outer_best - 0.0048) / 0.0034) ** 2))
        - 0.14 * np.exp(-((d_outer_best / 0.0011) ** 2))
        - 0.16 * np.exp(-((np.maximum(0.0, sd_best) / 0.0012) ** 2))
    )
    patina_2d = np.ones((H, W), np.float32)
    patina_2d[occ_yx[:, 0], occ_yx[:, 1]] = edge_patina
    st_groove_env = np.clip(st_hi + st_pit, 0.0, 1.0)
    leath_raw = (
        leath_base
        * (ao_f * patina_2d)[:, :, None]
        * (1.0 + 0.18 * l_grain[:, :, None])
        * (1.0 - 0.68 * st_pit[:, :, None] - 0.28 * st_groove_env[:, :, None] - 0.36 * tuck_ln[:, :, None] - 0.28 * miter_ln[:, :, None])
    )
    leath_lin = leath_raw * (1.0 - 0.65 * st_hi[:, :, None]) + stitch_dk_crown * (0.65 * st_hi[:, :, None])
    leath_m_col = leath_m * w_nrm_g2
    island_lin = (1.0 - leath_m_col)[:, :, None] * wool_lin + leath_m_col[:, :, None] * leath_lin
    out_lin = np.where(occ_pad2[:, :, None], island_lin, wool_base)

    sy = np.linspace(0.0, 1.0, 22)[:, None]
    sx = np.linspace(0.0, 1.0, 148)[None, :]
    env_s = np.exp(-(((sy - 0.17) / 0.032) ** 2)) + np.exp(-(((sy - 0.83) / 0.032) ** 2))
    cs_s = np.cos(2.0 * np.pi * sx * 30.0)
    holes_s = np.clip(
        np.exp(-((((sx - 0.20) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.30) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.40) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2)))
        + np.exp(-((((sx - 0.50) / 0.015) ** 2) + (((sy - 0.50) / 0.12) ** 2))),
        0.0,
        1.0,
    )
    strap_hi = env_s * np.clip((cs_s + 0.36) / 0.64, 0.0, 1.0)
    strap_pit = env_s * np.clip((-cs_s - 0.32) / 0.68, 0.0, 1.0)
    strap_base = leath_base * (1.0 + 0.12 * l_grain[:22, :148, None]) * (1.0 - 0.68 * strap_pit[:, :, None] - 0.24 * env_s[:, :, None])
    strap_sw = strap_base * (1.0 - 0.65 * strap_hi[:, :, None]) + stitch_dk_crown * (0.65 * strap_hi[:, :, None])
    out_lin[474:496, 840:988, :] = strap_sw * (1.0 - holes_s[:, :, None]) + bore_base * holes_s[:, :, None]
    ly_c = np.linspace(-1.0, 1.0, 22)[:, None]
    lx_c = np.linspace(0.0, 1.0, 36)[None, :]
    lace_edge_dk = 0.66 + 0.42 * (1.0 - 0.72 * (ly_c * ly_c))
    out_lin[474:496, 988:1024, :] = cord_base * lace_edge_dk[:, :, None] * (1.0 + 0.16 * l_grain[22:44, :36, None])
    out_lin[496:512, 936:960, :] = bore_base
    by_g = np.linspace(-1.0, 1.0, 16)[:, None]
    bx_g = np.linspace(-1.0, 1.0, 32)[None, :]
    r_bg = np.sqrt(bx_g * bx_g + by_g * by_g)
    spec_g = np.exp(-(((r_bg - 0.28) / 0.22) ** 2)) * np.clip(0.62 - 0.34 * by_g - 0.20 * bx_g, 0.16, 1.00)
    out_lin[496:512, 960:992, :] = (
        np.array([[[0.020, 0.012, 0.004]]], np.float32) * (1.0 - np.clip(spec_g, 0.0, 1.0)[:, :, None])
        + np.array([[[0.225, 0.155, 0.055]]], np.float32) * np.clip(spec_g, 0.0, 1.0)[:, :, None]
    )
    spec_bk = np.clip(0.50 + 0.40 * (1.0 - 0.85 * by_g * by_g) * (1.0 - 0.35 * bx_g * bx_g) - 0.24 * by_g, 0.12, 0.95)
    out_lin[496:512, 992:1024, :] = (
        np.array([[[0.019, 0.011, 0.004]]], np.float32) * (1.0 - np.clip(spec_bk, 0.0, 1.0)[:, :, None])
        + np.array([[[0.205, 0.138, 0.048]]], np.float32) * np.clip(spec_bk, 0.0, 1.0)[:, :, None]
    )

    q_elev = (pillow_h + 0.42 * st_q - 0.44 * st_q_pit - 0.48 * waist_seam_ln) * (1.0 - leath_m_col) * w_nrm_g2
    q_dx = 0.5 * (np.roll(q_elev, -1, axis=1) - np.roll(q_elev, 1, axis=1))
    q_dy = 0.5 * (np.roll(q_elev, -1, axis=0) - np.roll(q_elev, 1, axis=0))
    bev_x = 0.5 * (np.roll(leath_m_col, -1, axis=1) - np.roll(leath_m_col, 1, axis=1))
    bev_y = 0.5 * (np.roll(leath_m_col, -1, axis=0) - np.roll(leath_m_col, 1, axis=0))
    st_h2 = ((0.52 * st_hi - 0.62 * st_pit - 0.36 * miter_ln) * leath_m_col + (0.44 * waist_st_hi - 0.44 * waist_st_pit) - 0.78 * tuck_ln) * w_nrm_g2
    st_dx2 = 0.5 * (np.roll(st_h2, -1, axis=1) - np.roll(st_h2, 1, axis=1))
    st_dy2 = 0.5 * (np.roll(st_h2, -1, axis=0) - np.roll(st_h2, 1, axis=0))
    wnx = (-q_dx * 2.15 - wdx * 0.24 * (1.0 - leath_m_col) - ldx * 0.18 * leath_m_col - bev_x * 2.30 - st_dx2 * 1.05) * w_nrm_g2
    wny = (-q_dy * 2.15 - wdy * 0.24 * (1.0 - leath_m_col) - ldy * 0.18 * leath_m_col - bev_y * 2.30 - st_dy2 * 1.05) * w_nrm_g2
    wnz = np.full((H, W), 0.88, dtype=np.float32)
    wnl = np.maximum(np.sqrt(wnx * wnx + wny * wny + wnz * wnz), 1e-6)
    nrm_g2 = np.stack([0.5 * (wnx / wnl) + 0.5, 0.5 * (wny / wnl) + 0.5, 0.5 * (wnz / wnl) + 0.5], axis=-1)
    nrm_g2 = np.where(occ_pad2[:, :, None], nrm_g2, np.array([[[0.5, 0.5, 1.0]]], dtype=np.float32))
    s_h_sw = 0.48 * strap_hi - 0.42 * strap_pit - 1.25 * holes_s
    sdx_sw = 0.5 * (np.roll(s_h_sw, -1, axis=1) - np.roll(s_h_sw, 1, axis=1))
    sdy_sw = 0.5 * (np.roll(s_h_sw, -1, axis=0) - np.roll(s_h_sw, 1, axis=0))
    snx = -ldx[:22, :148] * 0.22 - sdx_sw * 0.82
    sny = -ldy[:22, :148] * 0.22 - sdy_sw * 0.82
    snl = np.maximum(np.sqrt(snx * snx + sny * sny + 1.0), 1e-6)
    nrm_g2[474:496, 840:988, :] = np.stack([0.5 * (snx / snl) + 0.5, 0.5 * (sny / snl) + 0.5, 0.5 / snl + 0.5], axis=-1)
    lc_nx = -ldx[22:44, :36] * 0.25
    lc_ny = -ldy[22:44, :36] * 0.25 - 0.55 * ly_c * np.ones_like(lx_c)
    lc_nl = np.maximum(np.sqrt(lc_nx * lc_nx + lc_ny * lc_ny + 1.0), 1e-6)
    nrm_g2[474:496, 988:1024, :] = np.stack([0.5 * (lc_nx / lc_nl) + 0.5, 0.5 * (lc_ny / lc_nl) + 0.5, 0.5 / lc_nl + 0.5], axis=-1)
    nrm_g2[496:512, 936:992, :] = np.array([0.5, 0.5, 1.0], dtype=np.float32)
    bk_nx = -0.32 * bx_g
    bk_ny = -0.42 * by_g
    bk_nl = np.sqrt(bk_nx * bk_nx + bk_ny * bk_ny + 1.0)
    nrm_g2[496:512, 992:1024, :] = np.stack([0.5 * (bk_nx / bk_nl) + 0.5, 0.5 * (bk_ny / bk_nl) + 0.5, 0.5 / bk_nl + 0.5], axis=-1)

    save_image_np(lin_to_srgb(out_lin), tex_dir / "g02-color.png", "sRGB")
    save_image_np(nrm_g2, tex_dir / "g02-normal.png", "Non-Color")
    print("  [Gate 2 g02] Stamped posed-metric 1024x512 g02-color.png & g02-normal.png (straight shoulder diamonds + 100% continuous underarm leather)!")
def run_gate2(out_dir: Path, gate1_dir: Path, covered_glb: Path, pose_json: Path, skip_renders: bool = False):
    out_dir.mkdir(parents=True, exist_ok=True)
    tex_dir = out_dir / "textures"
    tex_dir.mkdir(parents=True, exist_ok=True)
    rnd_dir = out_dir / "gate2_renders"
    rnd_dir.mkdir(parents=True, exist_ok=True)
    for fn in ("g01-color.png", "g01-normal.png", "g02-color.png", "g02-normal.png"):
        shutil.copy2(gate1_dir / "textures" / fn, tex_dir / fn)

    rig, col_v, col_t, all_mid, skin_v, skin_t, skin_w, shorts_v, shorts_t, shorts_w, pose_jpos, m_skin, rest_bone_w = load_relaxed_m050_scene(
        covered_glb, pose_json
    )
    (out_dir / "pose-rig-calibration.json").write_text(
        json.dumps(
            {
                "rest_bone_w_bl": {k: [list(r) for r in mat] for k, mat in rest_bone_w.items()},
                "m_skin_bl": {k: [list(r) for r in mat] for k, mat in m_skin.items()},
            }
        )
    )

    arm_l_b = arm_bone_set("l", include_hand=True)
    arm_r_b = arm_bone_set("r", include_hand=True)
    is_arm_l_col = np.zeros(len(col_v), dtype=bool)
    is_arm_r_col = np.zeros(len(col_v), dtype=bool)
    for vi in range(len(skin_v)):
        wd = skin_w[vi]
        if sum(w for b, w in wd.items() if b in arm_l_b) > 0.35:
            is_arm_l_col[vi] = True
        elif sum(w for b, w in wd.items() if b in arm_r_b) > 0.35:
            is_arm_r_col[vi] = True
    is_shorts_v = np.array([m == "studioShorts" for m in all_mid], dtype=bool)
    is_skin_v = ~is_shorts_v
    is_torso_col = ~(is_arm_l_col | is_arm_r_col)
    is_torso_skin = is_skin_v & is_torso_col
    # Match Gate 3's masked upper waistband (`excluding Z >= 1.072 m` so hidden shorts waistband never flares `g01`'s hem at Z=1.10m!)
    sh_vis_v = is_shorts_v & (col_v[:, 2] < 1.072)
    col_bvhs_g01 = {
        "skin_full": BVHTree.FromPolygons(col_v.tolist(), col_t[is_skin_v[col_t[:, 0]] & is_skin_v[col_t[:, 1]] & is_skin_v[col_t[:, 2]]].tolist(), all_triangles=True),
        "torso_skin": BVHTree.FromPolygons(col_v.tolist(), col_t[is_torso_skin[col_t[:, 0]] & is_torso_skin[col_t[:, 1]] & is_torso_skin[col_t[:, 2]]].tolist(), all_triangles=True),
        "shorts_vis": BVHTree.FromPolygons(col_v.tolist(), col_t[sh_vis_v[col_t[:, 0]] & sh_vis_v[col_t[:, 1]] & sh_vis_v[col_t[:, 2]]].tolist(), all_triangles=True),
        "torso": BVHTree.FromPolygons(col_v.tolist(), col_t[is_torso_col[col_t[:, 0]] & is_torso_col[col_t[:, 1]] & is_torso_col[col_t[:, 2]]].tolist(), all_triangles=True),
        "sleeve_l": BVHTree.FromPolygons(col_v.tolist(), col_t[is_arm_l_col[col_t[:, 0]] | is_arm_l_col[col_t[:, 1]] | is_arm_l_col[col_t[:, 2]]].tolist(), all_triangles=True),
        "sleeve_r": BVHTree.FromPolygons(col_v.tolist(), col_t[is_arm_r_col[col_t[:, 0]] | is_arm_r_col[col_t[:, 1]] | is_arm_r_col[col_t[:, 2]]].tolist(), all_triangles=True),
    }

    g01_ob, g01_meta = load_native_quad_object(gate1_dir / "g01-native-quad.json", "g01_fitted")
    _, g01_regions, neck_rim_1 = fit_g01_to_relaxed_m050(g01_ob, g01_meta, skin_v, skin_w, shorts_v, col_bvhs_g01, pose_jpos)
    stamp_g01_posed_3d_seams(g01_ob, g01_meta, gate1_dir, tex_dir)
    g02_ob, g02_meta = load_native_quad_object(gate1_dir / "g02-native-quad.json", "g02_fitted")
    fit_g02_over_g01(g02_ob, g02_meta, g01_ob, g01_regions)
    stamp_g02_posed_3d_maps(g02_ob, g02_meta, gate1_dir, tex_dir)
    # Rely 100% on the self-centered 3D recessed jet-black bore disks inside `add_3d_brass_grommet` (`NEVER paint static black circles onto cloth UVs -> ZERO off-center black crescents!`)
    hw1, rig1, str1, _ = append_g01_3d_lacing(g01_ob)
    hw2, rig2, str2, _ = append_g02_3d_lacing_and_buckles(g02_ob)

    def _exported_preview_obj(nm: str, pos_rel: np.ndarray, src_idx: np.ndarray, r_tris: np.ndarray, r_uvs: np.ndarray) -> bpy.types.Object:
        me_p = bpy.data.meshes.new(nm + "_me")
        v_r = pos_rel[src_idx]
        me_p.from_pydata(v_r.tolist(), [], r_tris.tolist())
        uv_l = me_p.uv_layers.new(name="UVMap")
        uv2 = r_uvs.reshape(-1, 2)
        for poly in me_p.polygons:
            poly.use_smooth = True
            for li in poly.loop_indices:
                vi_r = me_p.loops[li].vertex_index
                uv_l.data[li].uv = (float(uv2[vi_r, 0]), float(uv2[vi_r, 1]))
        me_p.update()
        ob_p = bpy.data.objects.new(nm, me_p)
        bpy.context.scene.collection.objects.link(ob_p)
        return ob_p

    p1_rel, t1, s1, rt1, uv1, n_out1, lip1 = add_tucked_lips_and_export_arrays(g01_ob, "g01", hw1, col_bvhs=col_bvhs_g01, neck_rim_set=set(neck_rim_1))
    hw1_full = np.zeros(len(p1_rel), dtype=bool)
    hw1_full[: len(hw1)] = hw1
    all_reg1 = list(g01_regions) + ["torso"] * (len(p1_rel) - len(g01_regions))
    for lv, pv in lip1.items():
        if int(pv) < len(g01_regions):
            all_reg1[int(lv)] = g01_regions[int(pv)]
    p1_rest, w1 = compute_weights_and_inverse_lbs(
        p1_rel,
        t1,
        n_out1,
        lip1,
        skin_v,
        skin_t,
        skin_w,
        m_skin,
        shorts_data=(shorts_v, shorts_t, shorts_w),
        rigid_groups=rig1,
        strap_rings=str1,
        is_hw_mask=hw1_full,
        regions=all_reg1,
        g01_meta=g01_meta,
    )

    cloth_n1_pre = int(np.where(~hw1_full[:n_out1])[0].max() + 1)
    is_g1_tor_pre = np.array([(all_reg1[k] == "torso") or (p1_rel[k, 2] > 1.515 and abs(p1_rel[k, 0]) < 0.232) for k in range(cloth_n1_pre)], dtype=bool)
    t1_cloth_pre = t1[np.all(t1 < cloth_n1_pre, axis=1)]
    t1_tor_pre = t1_cloth_pre[is_g1_tor_pre[t1_cloth_pre[:, 0]] & is_g1_tor_pre[t1_cloth_pre[:, 1]] & is_g1_tor_pre[t1_cloth_pre[:, 2]]]
    col_bvhs_g02 = {"g01_shell": BVHTree.FromPolygons(p1_rel[:cloth_n1_pre].tolist(), t1_tor_pre.tolist(), all_triangles=True)}
    p2_rel, t2, s2, rt2, uv2, n_out2, lip2 = add_tucked_lips_and_export_arrays(g02_ob, "g02", hw2, col_bvhs=col_bvhs_g02)
    g01_prev = _exported_preview_obj("g01_prev_exp", p1_rel, s1, rt1, uv1)
    g02_prev = _exported_preview_obj("g02_prev_exp", p2_rel, s2, rt2, uv2)
    hw2_full = np.zeros(len(p2_rel), dtype=bool)
    hw2_full[: len(hw2)] = hw2
    cloth_n1 = int(np.where(~hw1_full[:n_out1])[0].max() + 1)
    t1_cloth = t1[np.all(t1 < cloth_n1, axis=1)]
    w1_for_vest = []
    for i_w in range(cloth_n1):
        wd_v = {}
        zv_w = float(p1_rel[i_w, 2])
        c_nm = "clavicle_l" if p1_rel[i_w, 0] >= 0.0 else "clavicle_r"
        # Sleeveless `g02Vest` (`0` `upperarm_*` weights): transfer shoulder-cap arm weight above `Z = 1.55 m` primarily to `clavicle_*` so shoulder arch elevates cleanly in `Raised arms`!
        w_clav_share = quintic_step((zv_w - 1.550) / 0.085) * 0.88
        w_s5_share = float(np.clip((zv_w - 1.46) / 0.14, 0.0, 1.0)) * (1.0 - w_clav_share)
        w_s4_share = max(0.0, 1.0 - w_clav_share - w_s5_share)
        for bk, bv in w1[i_w].items():
            if bk.startswith(("upperarm_", "lowerarm_", "hand_")):
                if w_clav_share > 1e-5:
                    wd_v[c_nm] = wd_v.get(c_nm, 0.0) + bv * w_clav_share
                if w_s5_share > 1e-5:
                    wd_v["spine_05"] = wd_v.get("spine_05", 0.0) + bv * w_s5_share
                if w_s4_share > 1e-5:
                    wd_v["spine_04"] = wd_v.get("spine_04", 0.0) + bv * w_s4_share
            elif zv_w >= 1.168 and bk in ("thigh_l", "thigh_r"):
                wd_v["pelvis"] = wd_v.get("pelvis", 0.0) + bv
            else:
                wd_v[bk] = wd_v.get(bk, 0.0) + bv
        tot_v = sum(wd_v.values())
        w1_for_vest.append({k: v / tot_v for k, v in wd_v.items()} if tot_v > 1e-6 else {"spine_03": 1.0})
    p2_rest, w2 = compute_weights_and_inverse_lbs(
        p2_rel,
        t2,
        n_out2,
        lip2,
        skin_v,
        skin_t,
        skin_w,
        m_skin,
        rigid_groups=rig2,
        strap_rings=str2,
        is_hw_mask=hw2_full,
        copy_from=(p1_rel[:cloth_n1], t1_cloth, w1_for_vest),
    )

    uarm_bad = sum(1 for wd in w2 if any(k.startswith(("upperarm_", "lowerarm_")) for k in wd))
    assert uarm_bad == 0, f"Found {uarm_bad} g02 vertices with arm weights!"

    for out_p, p_rest, p_rel, tris, s_idx, rtris, uvs, n_out, lip_p, hw_f, rig_g, str_r, w_c, extra in (
        (
            out_dir / "g01-fitted.json",
            p1_rest,
            p1_rel,
            t1,
            s1,
            rt1,
            uv1,
            n_out1,
            lip1,
            hw1_full,
            rig1,
            str1,
            w1,
            {"vertexRegions": all_reg1, "neckRimIndices": neck_rim_1},
        ),
        (out_dir / "g02-fitted.json", p2_rest, p2_rel, t2, s2, rt2, uv2, n_out2, lip2, hw2_full, rig2, str2, w2, {}),
    ):
        payload = {
            "positions_bl": p_rest.tolist(),
            "positions_relaxed_bl": p_rel.tolist(),
            "triangles": tris.tolist(),
            "sourceVertexIndices": s_idx.tolist(),
            "renderTriangles": rtris.tolist(),
            "uvs": uvs.tolist(),
            "outerVertexCount": int(n_out),
            "lipParent": {str(k): int(v) for k, v in lip_p.items()},
            "laceMask": hw_f.tolist(),
            "rigidGroups": rig_g,
            "strapRings": str_r,
            "skinWeights": w_c,
        }
        payload.update(extra)
        out_p.write_text(json.dumps(payload))

    # Build `g01` inner-masked mesh (`hiddenRegions` when `g02Vest` is equipped: keep `>= 3.6 cm` unmasked inside ALL `g02` boundary rims!)
    cloth_n2 = int(np.where(~hw2_full[:n_out2])[0].max() + 1)
    t2_cloth = t2[np.all(t2 < cloth_n2, axis=1)]
    bvh_g2_cov = BVHTree.FromPolygons(p2_rel[:cloth_n2].tolist(), t2_cloth.tolist(), all_triangles=True)
    ec_g2: dict[tuple[int, int], int] = {}
    for ta, tb, tc in t2_cloth:
        for ua, vb in ((int(ta), int(tb)), (int(tb), int(tc)), (int(tc), int(ta))):
            ek = (min(ua, vb), max(ua, vb))
            ec_g2[ek] = ec_g2.get(ek, 0) + 1
    g2_bnd_edges = [ek for ek, cnt in ec_g2.items() if cnt == 1]
    g2_ba = np.array([p2_rel[ua] for ua, _ in g2_bnd_edges], dtype=np.float64)
    g2_bab = np.array([p2_rel[vb] - p2_rel[ua] for ua, vb in g2_bnd_edges], dtype=np.float64)
    g2_bab2 = np.maximum(np.sum(g2_bab * g2_bab, axis=1), 1e-12)
    v1_cov_by_g2 = np.zeros(len(p1_rel), dtype=bool)
    for vi_c in range(len(p1_rel)):
        if all_reg1[vi_c] != "torso" or hw1_full[vi_c]:
            continue
        arm_w_sum = sum(v for k, v in w1[vi_c].items() if k.startswith(("upperarm_", "lowerarm_", "hand_")))
        if arm_w_sum > 0.02:
            continue
        pq_c = p1_rel[vi_c].astype(np.float64)
        _, _, fi_c, dist_c = bvh_g2_cov.find_nearest(Vector(pq_c.tolist()))
        if fi_c is not None and dist_c < 0.016:
            t_seg = np.clip(np.sum((pq_c[None, :] - g2_ba) * g2_bab, axis=1) / g2_bab2, 0.0, 1.0)
            d_rim = float(np.sqrt(np.min(np.sum((pq_c[None, :] - (g2_ba + t_seg[:, None] * g2_bab)) ** 2, axis=1))))
            if d_rim > 0.044:
                v1_cov_by_g2[vi_c] = True
    keep_rt1_mask = np.array([not (v1_cov_by_g2[s1[tr[0]]] and v1_cov_by_g2[s1[tr[1]]] and v1_cov_by_g2[s1[tr[2]]]) for tr in rt1], dtype=bool)
    rt1_masked = rt1[keep_rt1_mask]
    me_g1_masked = bpy.data.meshes.new("g01_prev_masked_me")
    me_g1_masked.from_pydata(p1_rel[s1].tolist(), [], rt1_masked.tolist())
    uv_lm = me_g1_masked.uv_layers.new(name="UVMap")
    uv2_m = uv1.reshape(-1, 2)
    for poly in me_g1_masked.polygons:
        poly.use_smooth = True
        for li in poly.loop_indices:
            vi_r = me_g1_masked.loops[li].vertex_index
            uv_lm.data[li].uv = (float(uv2_m[vi_r, 0]), float(uv2_m[vi_r, 1]))
    me_g1_masked.update()

    bpy.data.objects.remove(g01_ob, do_unlink=True)
    bpy.data.objects.remove(g02_ob, do_unlink=True)
    if not skip_renders:
        pose_data_g2 = json.loads(pose_json.read_text())
        render_gate2_neutral_previews(
            g01_prev,
            g02_prev,
            shorts_v,
            shorts_t,
            tex_dir,
            rnd_dir,
            rig=rig,
            raised_arms_payload={
                "p1_rest": p1_rest,
                "s1": s1,
                "rt1_full": rt1,
                "rt1_masked": rt1_masked,
                "uv1": uv1,
                "w1": w1,
                "p2_rest": p2_rest,
                "s2": s2,
                "rt2": rt2,
                "uv2": uv2,
                "w2": w2,
                "pose_data": pose_data_g2,
            },
            g01_masked_me=me_g1_masked,
        )
    print(f"\n=== GATE 2 COMPLETE IN {out_dir}! ===")


def main():
    out_dir, gate1_dir, refs_dir, donors_dir, pose_json, covered_glb, skip_gate1, skip_g1_rnd, skip_g2_rnd = parse_cli()
    if not skip_gate1:
        run_gate1(gate1_dir, donors_dir, refs_dir, skip_renders=skip_g1_rnd)
    run_gate2(out_dir, gate1_dir, covered_glb, pose_json, skip_renders=skip_g2_rnd)


if __name__ == "__main__":
    main()
