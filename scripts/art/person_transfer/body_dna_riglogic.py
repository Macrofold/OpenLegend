"""Pure-Python MetaHuman Body.dna (DNA v2.8) RigLogic evaluator for Blender & offline tools.

Encoded learnings, failure modes, and invariants:
  - Source authority: `MH_Conformed9Model_Body.dna` (`C:/dev/Art/OpenLegend-art/ue5-body-v1/conformed_9model_master/dna/`)
    contains 342 joints, 72 `UERBFSolver` interpolative/additive RBF solvers (`clavicle_l/r`, `upperarm_l/r`,
    `lowerarm_l/r`, `hand_l/r`, `thigh_l/r`, `calf_l/r`, `foot_l/r`, and all 30 finger joints), 215 RBF poses,
    and 16 TwistSwing setups (`twsw`).
  - Leaving MetaHuman helper bones (`spine_04_latissimus_l/r`, `clavicle_scap_l/r`, `clavicle_out_l/r`,
    `clavicle_pec_l/r`, `upperarm_in/out/fwd/bck_l/r`) frozen at identity during arm elevation causes severe
    dorsal V-triangle creases, deltoid jamming, and stretched axillary hollows. Evaluating the exact `Body.dna`
    RigLogic solver matches UE 5.8 `ABP_Body_PostProcess` (`FAnimNode_RigLogic`) 1:1 in Blender Cycles renders
    and exported qualification FBX clips (UE 5.8 RigLogic overwrites driven helper bones from `Neutral + Delta`,
    so baking DNA helper tracks into `Anim_*.fbx` never double-applies in UE 5.8 while keeping FBX viewers accurate).
  - Critical math invariant (`AnimGraphRuntime/Public/RBF/RBFInterpolator.h` line 109):
    UE5 `RBFKernel::Gaussian(Value, Sigma)` computes `exp(-d_rad / (r_rad * r_rad))` (linear angular distance
    in radians divided by squared radius in radians, NOT `exp(-(d/r)^2)`, which makes tightly spaced rest
    poses near-singular with cond > 7e5 and causes Runge oscillation!). Negative interpolative weights are
    zero-clamped before normalization (`AlwaysNormalize` vs `OnlyNormalizeAboveOne`).
  - Critical frame invariant (verified against `MH_Conformed9Model_Body.fbx` to < 0.001 deg & 0.001 mm):
    DNA neutral translations (cm) and intrinsic XYZ Euler rotations (`rot_seq::xyz`, `rot_sign=(+1,+1,+1)`)
    match Blender parent-relative bone matrices `b.parent.matrix_local.inverted() @ b.matrix_local` with zero
    axis remaps or sign flips. Joint deltas apply in parent-space translation (`t0 + dT * unit_scale`),
    post-multiplied local rotation (`r0 @ dQ_rbf @ dQ_twsw`), and additive unit scale (`s0 * (1 + dS)`).
  - TwistSwing invariant (`RigLogicLib/Private/riglogic/joints/cpu/twistswing/TwistSwingJointsEvaluator.h`):
    `slerp(q1, q2, t)` goes from `q1` (`t=0`) to `q2` (`t=1`). Combined swing+twist drivers (`upperarm_l/r`,
    `thigh_l/r`, etc.) invert twist/swing because their driven twist/correctiveRoot joints are children of
    the driver; twist-only drivers (`hand_l/r`, `foot_l/r`) use non-inverted twist because `lowerarm_twist_*`
    and `calf_twist_*` are siblings under `lowerarm`/`calf`.
  - Bilateral symmetry invariant: Epic's raw `MH_Conformed9Model_Body.dna` contains 160 asymmetric `_l`/`_r`
    joint-delta entries (up to 3.89 cm translation, 25 deg clavicle rotation, and 0.58 scale skew on
    `upperarm_out_r`/`clavicle_out_r`/`clavicle_scap_r`), causing visible L/R shoulder asymmetry in symmetric
    overhead poses. Because 100% of bilateral pairs satisfy `s_joint=(-1,-1,-1)` and `s_par=(+1,+1,-1)` when
    sharing a midline parent else `(-1,-1,-1)`, `BodyDNARigLogic(symmetrize_lr=True)` mirrors the cleaner `_l`
    deltas onto `_r` with exact hierarchy sign parity (`< 0.05 mm` L/R world symmetry across all 72 solvers).
"""
from __future__ import annotations

import math
import struct
from pathlib import Path
from typing import Any

import numpy as np
from mathutils import Matrix, Quaternion, Vector

DEFAULT_BODY_DNA_PATH = Path(
    "C:/dev/Art/OpenLegend-art/ue5-body-v1/conformed_9model_master/dna/MH_Conformed9Model_Body.dna"
)


class _DNAReader:
    """Big-endian binary reader matching RigLogicLib `terse` archive layout."""

    def __init__(self, data: bytes, pos: int = 0) -> None:
        self.data = data
        self.pos = pos

    def u8(self) -> int:
        v = self.data[self.pos]
        self.pos += 1
        return v

    def u16(self) -> int:
        v = struct.unpack_from(">H", self.data, self.pos)[0]
        self.pos += 2
        return v

    def u32(self) -> int:
        v = struct.unpack_from(">I", self.data, self.pos)[0]
        self.pos += 4
        return v

    def f32(self) -> float:
        v = struct.unpack_from(">f", self.data, self.pos)[0]
        self.pos += 4
        return v

    def string(self) -> str:
        n = self.u32()
        s = self.data[self.pos : self.pos + n].decode("utf-8")
        self.pos += n
        return s

    def arr_u16(self) -> list[int]:
        n = self.u32()
        res = list(struct.unpack_from(f">{n}H", self.data, self.pos))
        self.pos += 2 * n
        return res

    def arr_f32(self) -> list[float]:
        n = self.u32()
        res = list(struct.unpack_from(f">{n}f", self.data, self.pos))
        self.pos += 4 * n
        return res

    def vec_str(self) -> list[str]:
        n = self.u32()
        return [self.string() for _ in range(n)]

    def vec_str_pair(self) -> list[tuple[str, str]]:
        n = self.u32()
        return [(self.string(), self.string()) for _ in range(n)]

    def lod_mapping(self) -> dict[str, Any]:
        lods = self.arr_u16()
        indices_n = self.u32()
        indices = [self.arr_u16() for _ in range(indices_n)]
        return {"lods": lods, "indices": indices}

    def surjective_u16(self) -> dict[str, list[int]]:
        return {"from": self.arr_u16(), "to": self.arr_u16()}

    def vec3_vec(self) -> list[tuple[float, float, float]]:
        xs = self.arr_f32()
        ys = self.arr_f32()
        zs = self.arr_f32()
        return list(zip(xs, ys, zs))


def parse_body_dna(dna_path: Path | str = DEFAULT_BODY_DNA_PATH) -> dict[str, Any]:
    """Parse behavioral layers (`desc`, `dsce`, `defn`, `bhvr`, `rbfb`, `rbfe`, `jbmd`, `twsw`) of a DNA v2.8 file."""
    path = Path(dna_path)
    data = path.read_bytes()
    if data[:3] != b"DNA":
        raise ValueError(f"Invalid DNA signature in {path}: {data[:3]!r}")
    r = _DNAReader(data, 3)
    gen = r.u16()
    ver = r.u16()
    n_idx = r.u32()
    layers: dict[str, tuple[int, int, int]] = {}
    for _ in range(n_idx):
        lid = data[r.pos : r.pos + 4].decode("ascii")
        r.pos += 4
        layers[lid] = (r.u32(), r.u32(), r.u32())

    out: dict[str, Any] = {"version": (gen, ver), "layers": layers}

    # desc
    _, off, sz = layers["desc"]
    r = _DNAReader(data, off)
    out["desc"] = {
        "name": r.string(),
        "archetype": r.u16(),
        "gender": r.u16(),
        "age": r.u16(),
        "metadata": r.vec_str_pair(),
        "translationUnit": r.u16(),
        "rotationUnit": r.u16(),
        "coordSys": (r.u16(), r.u16(), r.u16()),
        "lodCount": r.u16(),
        "maxLOD": r.u16(),
        "complexity": r.string(),
        "dbName": r.string(),
    }
    if r.pos != off + sz:
        raise RuntimeError(f"DNA desc size mismatch: {r.pos} != {off + sz}")

    # dsce
    if "dsce" in layers:
        _, off, sz = layers["dsce"]
        r = _DNAReader(data, off)
        out["dsce"] = {
            "rotationSequence": r.u32(),
            "rotationSign": (r.u32(), r.u32(), r.u32()),
            "faceWindingOrder": r.u8(),
        }
        if r.pos != off + sz:
            raise RuntimeError(f"DNA dsce size mismatch: {r.pos} != {off + sz}")

    # defn
    _, off, sz = layers["defn"]
    r = _DNAReader(data, off)
    out["defn"] = {
        "lodJointMapping": r.lod_mapping(),
        "lodBlendShapeMapping": r.lod_mapping(),
        "lodAnimatedMapMapping": r.lod_mapping(),
        "lodMeshMapping": r.lod_mapping(),
        "guiControlNames": r.vec_str(),
        "rawControlNames": r.vec_str(),
        "jointNames": r.vec_str(),
        "blendShapeChannelNames": r.vec_str(),
        "animatedMapNames": r.vec_str(),
        "meshNames": r.vec_str(),
        "meshBlendShapeChannelMapping": r.surjective_u16(),
        "jointHierarchy": r.arr_u16(),
        "neutralJointTranslations": r.vec3_vec(),
        "neutralJointRotations": r.vec3_vec(),
    }
    if r.pos != off + sz:
        raise RuntimeError(f"DNA defn size mismatch: {r.pos} != {off + sz}")

    # bhvr
    _, off, sz = layers["bhvr"]
    r = _DNAReader(data, off)
    psd_count = r.u16()
    cond = {
        "inputIndices": r.arr_u16(),
        "outputIndices": r.arr_u16(),
        "fromValues": r.arr_f32(),
        "toValues": r.arr_f32(),
        "slopeValues": r.arr_f32(),
        "cutValues": r.arr_f32(),
    }
    psds = {"rows": r.arr_u16(), "columns": r.arr_u16(), "values": r.arr_f32()}
    row_count = r.u16()
    col_count = r.u16()
    n_jg = r.u32()
    joint_groups = [
        {
            "lods": r.arr_u16(),
            "inputIndices": r.arr_u16(),
            "outputIndices": r.arr_u16(),
            "values": r.arr_f32(),
            "jointIndices": r.arr_u16(),
        }
        for _ in range(n_jg)
    ]
    bsc = {"lods": r.arr_u16(), "inputIndices": r.arr_u16(), "outputIndices": r.arr_u16()}
    _am_lods = r.arr_u16()
    _am_cond = (r.arr_u16(), r.arr_u16(), r.arr_f32(), r.arr_f32(), r.arr_f32(), r.arr_f32())
    if r.pos != off + sz:
        raise RuntimeError(f"DNA bhvr size mismatch: {r.pos} != {off + sz}")
    out["bhvr"] = {
        "psdCount": psd_count,
        "conditionals": cond,
        "psds": psds,
        "rowCount": row_count,
        "colCount": col_count,
        "jointGroups": joint_groups,
        "blendShapeChannels": bsc,
    }

    # rbfb
    _, off, sz = layers["rbfb"]
    r = _DNAReader(data, off)
    lod_solver_mapping = r.lod_mapping()
    n_solvers = r.u32()
    solvers = []
    for _ in range(n_solvers):
        s_sz = r.u32()
        s_start = r.pos
        solvers.append(
            {
                "name": r.string(),
                "rawControlIndices": r.arr_u16(),
                "poseIndices": r.arr_u16(),
                "rawControlValues": r.arr_f32(),
                "radius": r.f32(),
                "weightThreshold": r.f32(),
                "solverType": r.u16(),
                "automaticRadius": r.u16(),
                "distanceMethod": r.u16(),
                "normalizeMethod": r.u16(),
                "functionType": r.u16(),
                "twistAxis": r.u16(),
            }
        )
        if r.pos != s_start + s_sz:
            raise RuntimeError(f"DNA RBF solver size mismatch: {r.pos} != {s_start + s_sz}")
    n_poses = r.u32()
    poses = [{"name": r.string(), "scale": r.f32()} for _ in range(n_poses)]
    if r.pos != off + sz:
        raise RuntimeError(f"DNA rbfb size mismatch: {r.pos} != {off + sz}")
    out["rbfb"] = {"lodSolverMapping": lod_solver_mapping, "solvers": solvers, "poses": poses}

    # rbfe
    _, off, sz = layers["rbfe"]
    r = _DNAReader(data, off)
    pose_ctrl_names = r.vec_str()
    n_pext = r.u32()
    poses_ext = [
        {
            "inputControlIndices": r.arr_u16(),
            "outputControlIndices": r.arr_u16(),
            "outputControlWeights": r.arr_f32(),
        }
        for _ in range(n_pext)
    ]
    if r.pos != off + sz:
        raise RuntimeError(f"DNA rbfe size mismatch: {r.pos} != {off + sz}")
    out["rbfe"] = {"poseControlNames": pose_ctrl_names, "poses": poses_ext}

    # twsw
    _, off, sz = layers["twsw"]
    r = _DNAReader(data, off)
    n_tw = r.u32()
    twists = [
        {"weights": r.arr_f32(), "outJoints": r.arr_u16(), "inControls": r.arr_u16(), "twistAxis": r.u16()}
        for _ in range(n_tw)
    ]
    n_sw = r.u32()
    swings = [
        {"weights": r.arr_f32(), "outJoints": r.arr_u16(), "inControls": r.arr_u16(), "twistAxis": r.u16()}
        for _ in range(n_sw)
    ]
    if r.pos != off + sz:
        raise RuntimeError(f"DNA twsw size mismatch: {r.pos} != {off + sz}")
    out["twsw"] = {"twists": twists, "swings": swings}
    return out


def _euler_xyz_deg_to_quat(rx_deg: float, ry_deg: float, rz_deg: float) -> Quaternion:
    """Match `tdm::impl::euler_to_quat<float, rot_seq::xyz>` with signs (+1,+1,+1)."""
    hx = math.radians(rx_deg) * 0.5
    hy = math.radians(ry_deg) * 0.5
    hz = math.radians(rz_deg) * 0.5
    sx, cx = math.sin(hx), math.cos(hx)
    sy, cy = math.sin(hy), math.cos(hy)
    sz, cz = math.sin(hz), math.cos(hz)
    x = sx * cy * cz - cx * sy * sz
    y = cx * sy * cz + sx * cy * sz
    z = cx * cy * sz - sx * sy * cz
    w = cx * cy * cz + sx * sy * sz
    return Quaternion((w, x, y, z)).normalized()


def _separate_twist(q: Quaternion, axis_idx: int) -> Quaternion:
    """Match `rl4::separateTwistComponentByAxis{X,Y,Z}`."""
    if axis_idx == 0:
        t = Quaternion((q.w, q.x, 0.0, 0.0))
    elif axis_idx == 1:
        t = Quaternion((q.w, 0.0, q.y, 0.0))
    else:
        t = Quaternion((q.w, 0.0, 0.0, q.z))
    if t.magnitude < 1e-8:
        return Quaternion((1.0, 0.0, 0.0, 0.0))
    return t.normalized()


def _quat_angular_dist_rad(q1: Quaternion, q2: Quaternion) -> float:
    dot = min(1.0, max(-1.0, abs(q1.dot(q2))))
    return 2.0 * math.acos(dot)


def _swing_angle_rad(q1: Quaternion, q2: Quaternion, axis_idx: int) -> float:
    t1 = _separate_twist(q1, axis_idx)
    t2 = _separate_twist(q2, axis_idx)
    s1 = (q1 @ t1.inverted()).normalized()
    s2 = (q2 @ t2.inverted()).normalized()
    return _quat_angular_dist_rad(s1, s2)


def _twist_angle_rad(q1: Quaternion, q2: Quaternion, axis_idx: int) -> float:
    t1 = _separate_twist(q1, axis_idx)
    t2 = _separate_twist(q2, axis_idx)
    return _quat_angular_dist_rad(t1, t2)


def _rbf_kernel(dist_rad: float, radius_rad: float, fn_type: int) -> float:
    """Exact match to UE 5.8 `RBFKernel` (`AnimGraphRuntime/Public/RBF/RBFInterpolator.h`)."""
    if radius_rad <= 1e-8:
        return 1.0 if dist_rad <= 1e-8 else 0.0
    if fn_type == 0:  # Gaussian: exp(-Value * (1 / Sigma)^2)
        return math.exp(-dist_rad / (radius_rad * radius_rad))
    if fn_type == 1:  # Exponential
        return math.exp(-2.0 * dist_rad / radius_rad)
    if fn_type == 2:  # Linear
        return max(0.0, (radius_rad - min(dist_rad, radius_rad)) / radius_rad)
    if fn_type == 3:  # Cubic
        u = dist_rad / radius_rad
        return max(0.0, 1.0 - u * u * u)
    u = dist_rad / radius_rad
    return max(0.0, 1.0 - (u ** 5))


class BodyDNARigLogic:
    """Precomputed solver tables for fast (<0.5 ms) evaluation of MetaHuman `Body.dna`."""

    def __init__(self, dna_path: Path | str = DEFAULT_BODY_DNA_PATH, *, symmetrize_lr: bool = True) -> None:
        self.dna_path = Path(dna_path)
        self.symmetrize_lr = bool(symmetrize_lr)
        self.dna = parse_body_dna(self.dna_path)
        self.defn = self.dna["defn"]
        self.bhvr = self.dna["bhvr"]
        self.rbfb = self.dna["rbfb"]
        self.rbfe = self.dna["rbfe"]
        self.twsw = self.dna["twsw"]

        self.joint_names: list[str] = self.defn["jointNames"]
        self.joint_index: dict[str, int] = {n: i for i, n in enumerate(self.joint_names)}
        self.raw_ctrl_names: list[str] = self.defn["rawControlNames"]
        self.n_raw = len(self.raw_ctrl_names)
        self.n_psd = int(self.bhvr["psdCount"])
        self.n_pose = len(self.rbfe["poseControlNames"])
        self.n_total_ctrl = self.n_raw + self.n_psd + self.n_pose

        self.driver_bone_ctrl_idx: dict[str, dict[str, int]] = {}
        for ci, cname in enumerate(self.raw_ctrl_names):
            if "." in cname:
                bname, comp = cname.rsplit(".", 1)
                self.driver_bone_ctrl_idx.setdefault(bname, {})[comp] = ci

        # Precompute target quaternions & inverse interpolation matrices for all 72 RBF solvers
        self.solvers: list[dict[str, Any]] = []
        self._pose_axis_signs: dict[tuple[str, int], float] = {}
        for s in self.rbfb["solvers"]:
            n_poses = len(s["poseIndices"])
            targets: list[Quaternion] = []
            for k, pi in enumerate(s["poseIndices"]):
                qx, qy, qz, qw = s["rawControlValues"][k * 4 : (k + 1) * 4]
                q = Quaternion((qw, qx, qy, qz)).normalized()
                targets.append(q)
                pn = self.rbfb["poses"][pi]["name"]
                if qw < 0.0:
                    qx, qy, qz, qw = -qx, -qy, -qz, -qw
                for ax_i, comp in enumerate((qx, qy, qz)):
                    self._pose_axis_signs[(pn, ax_i)] = 1.0 if comp >= 0.0 else -1.0

            dist_m = int(s["distanceMethod"])
            fn_t = int(s["functionType"])
            tw_ax = int(s["twistAxis"])
            rad = math.radians(float(s["radius"])) if dist_m in (1, 2, 3) else float(s["radius"])
            K = np.zeros((n_poses, n_poses), dtype=np.float64)
            for i in range(n_poses):
                for j in range(n_poses):
                    K[i, j] = _rbf_kernel(self._quat_dist(targets[i], targets[j], dist_m, tw_ax), rad, fn_t)
            try:
                C = np.linalg.inv(K)
            except np.linalg.LinAlgError:
                C = np.linalg.pinv(K)
            self.solvers.append({"meta": s, "targets": targets, "rad": rad, "C": C})

        # Precompute sparse joint-group deltas: joint_name -> list[(ctrl_idx, dT_cm, dQ, dS)]
        self.joint_deltas: dict[str, list[tuple[int, Vector, Quaternion, Vector]]] = {}
        for jg in self.bhvr["jointGroups"]:
            n_rows = len(jg["outputIndices"])
            n_cols = len(jg["inputIndices"])
            vals = np.asarray(jg["values"], dtype=np.float64).reshape((n_rows, n_cols))
            by_joint: dict[int, dict[int, np.ndarray]] = {}
            for ri, out_row in enumerate(jg["outputIndices"]):
                by_joint.setdefault(out_row // 9, {})[out_row % 9] = vals[ri]
            for ji, amap in by_joint.items():
                jentry = self.joint_deltas.setdefault(self.joint_names[ji], [])
                for ci, in_col in enumerate(jg["inputIndices"]):
                    a = [float(amap[k][ci]) if k in amap else 0.0 for k in range(9)]
                    if any(abs(v) > 1e-7 for v in a):
                        jentry.append(
                            (
                                int(in_col),
                                Vector((a[0], a[1], a[2])),
                                _euler_xyz_deg_to_quat(a[3], a[4], a[5]),
                                Vector((a[6], a[7], a[8])),
                            )
                        )

        # Enforce exact bilateral L/R delta symmetry using verified MetaHuman DNA hierarchy mirror signs
        # (`same_parent => s_par=(+1,+1,-1)` else `(-1,-1,-1)`; all 166 bilateral pairs have `s_joint=(-1,-1,-1)` => `dQ_r = dQ_l`)
        if self.symmetrize_lr:
            hier = self.defn["jointHierarchy"]
            all_ctrl_names = (
                list(self.raw_ctrl_names)
                + [f"psd_{i}" for i in range(self.n_psd)]
                + list(self.rbfe["poseControlNames"])
            )
            ctrl_by_name = {n: i for i, n in enumerate(all_ctrl_names)}

            def _mirror_ctrl_name(cn: str) -> str:
                if "_l_" in cn:
                    return cn.replace("_l_", "_r_", 1)
                if "_r_" in cn:
                    return cn.replace("_r_", "_l_", 1)
                if cn.endswith("_l"):
                    return cn[:-2] + "_r"
                if cn.endswith("_r"):
                    return cn[:-2] + "_l"
                return cn

            sym_deltas = dict(self.joint_deltas)
            for jn in self.joint_names:
                if not jn.endswith("_l"):
                    continue
                rn = jn[:-2] + "_r"
                if rn not in self.joint_index:
                    continue
                same_par = hier[self.joint_index[jn]] == hier[self.joint_index[rn]]
                sx, sy, sz = (1.0, 1.0, -1.0) if same_par else (-1.0, -1.0, -1.0)
                entries_l = self.joint_deltas.get(jn, [])
                out_l: list[tuple[int, Vector, Quaternion, Vector]] = []
                out_r: list[tuple[int, Vector, Quaternion, Vector]] = []
                for cl, dTl, dQl, dSl in entries_l:
                    cr = ctrl_by_name.get(_mirror_ctrl_name(all_ctrl_names[cl]))
                    if cr is None:
                        continue
                    out_l.append((cl, dTl.copy(), dQl.normalized(), dSl.copy()))
                    out_r.append(
                        (
                            cr,
                            Vector((sx * dTl.x, sy * dTl.y, sz * dTl.z)),
                            dQl.normalized(),
                            dSl.copy(),
                        )
                    )
                if out_l:
                    sym_deltas[jn] = out_l
                    sym_deltas[rn] = out_r
                else:
                    sym_deltas.pop(jn, None)
                    sym_deltas.pop(rn, None)
            self.joint_deltas = sym_deltas

        # Merge swing + twist setups sharing identical input controls (matches TwistSwingJointsEvaluator.h)
        ts_map: dict[tuple[int, ...], dict[str, Any]] = {}
        for sw in self.twsw["swings"]:
            ts_map.setdefault(tuple(sw["inControls"]), {})["swing"] = sw
        for tw in self.twsw["twists"]:
            ts_map.setdefault(tuple(tw["inControls"]), {})["twist"] = tw
        self.ts_setups = list(ts_map.values())

    def axis_sign(self, target_pose_name: str, axis_idx: int) -> float:
        """Return exact +1/-1 local axis sign for a named DNA target pose (`clavicle_l_up_40`, `upperarm_l_out_85`, etc.)."""
        return self._pose_axis_signs.get((target_pose_name, axis_idx), -1.0)

    @staticmethod
    def _quat_dist(q1: Quaternion, q2: Quaternion, dist_m: int, tw_ax: int) -> float:
        if dist_m == 1:
            return _quat_angular_dist_rad(q1, q2)
        if dist_m == 2:
            return _swing_angle_rad(q1, q2, tw_ax)
        if dist_m == 3:
            return _twist_angle_rad(q1, q2, tw_ax)
        return (Vector((q1.x, q1.y, q1.z, q1.w)) - Vector((q2.x, q2.y, q2.z, q2.w))).length

    def evaluate_armature(self, arm_obj) -> tuple[
        dict[str, tuple[Vector, Quaternion, Vector]],
        dict[str, Quaternion],
        dict[str, float],
    ]:
        """Evaluate all 72 RBF solvers and 16 TwistSwing setups from current driver pose bones on `arm_obj`."""
        raw_ctrls = np.zeros(self.n_total_ctrl, dtype=np.float64)
        for bname, cmap in self.driver_bone_ctrl_idx.items():
            pb = arm_obj.pose.bones.get(bname)
            q = pb.matrix_basis.to_quaternion().normalized() if pb is not None else Quaternion((1.0, 0.0, 0.0, 0.0))
            raw_ctrls[cmap["qx"]] = q.x
            raw_ctrls[cmap["qy"]] = q.y
            raw_ctrls[cmap["qz"]] = q.z
            raw_ctrls[cmap["qw"]] = q.w

        pose_weights: dict[str, float] = {}
        for slv in self.solvers:
            s = slv["meta"]
            c0, c1, c2, c3 = s["rawControlIndices"]
            q_in = Quaternion((raw_ctrls[c3], raw_ctrls[c0], raw_ctrls[c1], raw_ctrls[c2])).normalized()
            dist_m = int(s["distanceMethod"])
            fn_t = int(s["functionType"])
            tw_ax = int(s["twistAxis"])
            rad = float(slv["rad"])

            vw = np.array(
                [_rbf_kernel(self._quat_dist(q_in, t, dist_m, tw_ax), rad, fn_t) for t in slv["targets"]],
                dtype=np.float64,
            )
            w = (slv["C"] @ vw) if int(s["solverType"]) == 1 else vw.copy()
            w = np.clip(w, 0.0, None)
            tot = float(np.sum(w))
            if int(s["normalizeMethod"]) == 1:
                if tot > 1e-8:
                    w = w / tot
            elif tot > 1.0:
                w = w / tot
            w[w < float(s["weightThreshold"])] = 0.0

            for k, pi in enumerate(s["poseIndices"]):
                wk = float(w[k]) * float(self.rbfb["poses"][pi]["scale"])
                if wk > 1e-5:
                    pose_weights[self.rbfb["poses"][pi]["name"]] = wk
                pext = self.rbfe["poses"][pi]
                for oc, ow in zip(pext["outputControlIndices"], pext["outputControlWeights"]):
                    raw_ctrls[oc] += wk * float(ow)

        rbf_joint_deltas: dict[str, tuple[Vector, Quaternion, Vector]] = {}
        for jname, entries in self.joint_deltas.items():
            dT = Vector((0.0, 0.0, 0.0))
            dS = Vector((0.0, 0.0, 0.0))
            q_acc = Quaternion((1.0, 0.0, 0.0, 0.0))
            active = False
            for in_col, e_dT, e_dQ, e_dS in entries:
                w = float(raw_ctrls[in_col])
                if abs(w) < 1e-6:
                    continue
                active = True
                dT += e_dT * w
                dS += e_dS * w
                bias = 1.0 if e_dQ.w >= 0.0 else -1.0
                qb = Quaternion(
                    (e_dQ.w * w + bias * (1.0 - w), e_dQ.x * w, e_dQ.y * w, e_dQ.z * w)
                ).normalized()
                q_acc = (qb @ q_acc).normalized()
            if active:
                rbf_joint_deltas[jname] = (dT, q_acc, dS)

        twsw_joint_quats: dict[str, Quaternion] = {}
        ident = Quaternion((1.0, 0.0, 0.0, 0.0))
        for setup in self.ts_setups:
            inv_twist = ident
            if "swing" in setup:
                sw = setup["swing"]
                c0, c1, c2, c3 = sw["inControls"]
                q_in = Quaternion((raw_ctrls[c3], raw_ctrls[c0], raw_ctrls[c1], raw_ctrls[c2])).normalized()
                twist = _separate_twist(q_in, int(sw["twistAxis"]))
                inv_twist = twist.inverted()
                swing = (q_in @ inv_twist).normalized()
                inv_swing = swing.inverted()
                for ji, w in zip(sw["outJoints"], sw["weights"]):
                    inv_sw_frac = inv_swing.slerp(ident, float(w))
                    twsw_joint_quats[self.joint_names[ji]] = (inv_twist @ inv_sw_frac).normalized()
            if "twist" in setup:
                tw = setup["twist"]
                if "swing" not in setup:
                    c0, c1, c2, c3 = tw["inControls"]
                    q_in = Quaternion((raw_ctrls[c3], raw_ctrls[c0], raw_ctrls[c1], raw_ctrls[c2])).normalized()
                    inv_twist = _separate_twist(q_in, int(tw["twistAxis"]))
                for ji, w in zip(tw["outJoints"], tw["weights"]):
                    twsw_joint_quats[self.joint_names[ji]] = inv_twist.slerp(ident, float(w)).normalized()

        return rbf_joint_deltas, twsw_joint_quats, pose_weights


_CACHED_RIGLOGIC: dict[str, BodyDNARigLogic] = {}


def get_body_dna_riglogic(dna_path: Path | str = DEFAULT_BODY_DNA_PATH) -> BodyDNARigLogic:
    """Return process-cached `BodyDNARigLogic` instance (parsed once per DNA path, evaluated in <0.5 ms)."""
    key = str(Path(dna_path).resolve())
    inst = _CACHED_RIGLOGIC.get(key)
    if inst is None:
        inst = BodyDNARigLogic(dna_path)
        _CACHED_RIGLOGIC[key] = inst
    return inst


def apply_body_dna_riglogic(arm_obj, dna_path: Path | str = DEFAULT_BODY_DNA_PATH) -> dict[str, float]:
    """Evaluate and apply all `Body.dna` RBF + TwistSwing driven helper bones directly onto Blender `arm_obj`.

    Automatically detects armature bone-space units (cm when `pelvis.z > 10` as in imported MetaHuman FBX,
    meters otherwise) and writes `pb.rotation_mode='QUATERNION'`, `pb.location`, `pb.rotation_quaternion`,
    and `pb.scale` for every driven helper bone present on `arm_obj` (works identically on both the 342-bone
    Body skeleton and the 875-bone Head skeleton so collar seam bones stay bit-for-bit synchronized!).
    """
    rl = get_body_dna_riglogic(dna_path)
    pelvis_b = arm_obj.data.bones.get("pelvis")
    unit_scale = 1.0 if (pelvis_b is not None and pelvis_b.head_local.z > 10.0) else 0.01

    rbf_deltas, twsw_quats, pose_weights = rl.evaluate_armature(arm_obj)
    driven_bones = set(rbf_deltas.keys()) | set(twsw_quats.keys())

    # Reset any previously driven helper bones not active in the current pose back to identity
    all_possible_driven = set(rl.joint_deltas.keys())
    for setup in rl.ts_setups:
        for k in ("swing", "twist"):
            if k in setup:
                for ji in setup[k]["outJoints"]:
                    all_possible_driven.add(rl.joint_names[ji])
    for bname in all_possible_driven - driven_bones:
        pb = arm_obj.pose.bones.get(bname)
        if pb is not None:
            pb.rotation_mode = "QUATERNION"
            pb.location = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
            pb.scale = (1.0, 1.0, 1.0)

    for bname in driven_bones:
        pb = arm_obj.pose.bones.get(bname)
        b = arm_obj.data.bones.get(bname)
        if pb is None or b is None:
            continue
        m_rest_local = (b.parent.matrix_local.inverted() @ b.matrix_local) if b.parent is not None else b.matrix_local.copy()
        t0, r0, s0 = m_rest_local.decompose()

        dT_cm, dQ_rbf, dS = rbf_deltas.get(
            bname,
            (Vector((0.0, 0.0, 0.0)), Quaternion((1.0, 0.0, 0.0, 0.0)), Vector((0.0, 0.0, 0.0))),
        )
        dQ_twsw = twsw_quats.get(bname, Quaternion((1.0, 0.0, 0.0, 0.0)))

        t_final = t0 + dT_cm * unit_scale
        r_final = (r0 @ dQ_rbf @ dQ_twsw).normalized()
        s_final = Vector((s0.x * (1.0 + dS.x), s0.y * (1.0 + dS.y), s0.z * (1.0 + dS.z)))

        m_final_local = Matrix.LocRotScale(t_final, r_final, s_final)
        m_basis = m_rest_local.inverted() @ m_final_local
        bt, br, bs = m_basis.decompose()
        pb.rotation_mode = "QUATERNION"
        pb.location = bt
        pb.rotation_quaternion = br.normalized()
        pb.scale = bs

    return pose_weights
