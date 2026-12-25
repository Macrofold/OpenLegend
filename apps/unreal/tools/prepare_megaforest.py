"""Bake selected Fab Megaplants for the private Unreal Development cook.

Run with Python 3.11, OpenUSD (pxr), NumPy, SciPy, Pillow and fast-simplification.
The USD supplies geometry and placement. Its preview materials only supply flat
colors, so Tevy's CC0 maps supply the bark and color/normal detail on leaf cards.
"""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import shutil
import tempfile

import fast_simplification
import numpy as np
from PIL import Image, ImageDraw
from pxr import Usd, UsdGeom
from scipy import ndimage
from scipy.sparse import csr_matrix, csgraph
from scipy.spatial import cKDTree

from prepare_scenery import write_shape


TREES = {
    "oak-a": ("Tree_English_Oak_Forest_01_C.usd", "european-beech"),
    "oak-b": ("Tree_English_Oak_Forest_01_A.usd", "european-beech"),
    "birch-a": ("Tree_Silver_Birch_01_A.usd", "silver-birch"),
    "birch-b": ("Tree_Silver_Birch_01_C.usd", "silver-birch"),
    "beech-a": ("Tree_European_Beech_01_A.USD", "european-beech"),
    "beech-b": ("Tree_European_Beech_01_B.USD", "european-beech"),
    "alder-a": ("Tree_Black_Alder_01_A.usd", "grey-alder"),
    "alder-b": ("Tree_Black_Alder_01_B.usd", "grey-alder"),
    "willow-a": ("Tree_Goat_Willow_01_A.USD", "aspen"),
    "willow-b": ("Tree_Goat_Willow_01_B.USD", "aspen"),
    "maple-a": ("Tree_Norway_Maple_01_A.usd", "sugar-maple"),
    "maple-b": ("Tree_Norway_Maple_01_B.usd", "sugar-maple"),
}
TRUNK_TRIANGLES = 16000
BRANCH_TRIANGLES = 31000
LEAF_TRIANGLES = 68000
# The new flat prototypes mix blades with short fragments such as petioles.
# Their authored units differ, especially the maple before its placement scale.
LEAF_SPANS = {"alder": (.018, .45), "willow": (.013, .45), "maple": (.08, 2.)}
DEFAULT_LEAF_SPAN = (.002, .45)


@dataclass
class Mesh:
    positions: np.ndarray
    triangles: np.ndarray
    uv: np.ndarray
    normals: np.ndarray

    def transformed(self, matrix):
        """Carry local positions and normals to tree space before combining instances."""
        linear = matrix[:3, :3]
        triangles = self.triangles if np.linalg.det(linear) >= 0 else self.triangles[:, ::-1]
        return Mesh(self.positions @ linear + matrix[3, :3], triangles, self.uv,
                    normalized(self.normals @ np.linalg.inv(linear).T))


@dataclass
class Leaf:
    center: np.ndarray
    across: np.ndarray
    along: np.ndarray
    normal: np.ndarray
    size: np.ndarray
    silhouette: np.ndarray

    def transformed(self, matrix):
        linear = matrix[:3, :3]
        frame = np.array([self.across, self.along]) @ linear
        lengths = np.linalg.norm(frame, axis=1)
        across, along = frame / lengths[:, None]
        return Leaf(self.center @ linear + matrix[3, :3], across, along,
                    normalized(np.cross(across, along)), self.size * lengths, self.silhouette)


def normalized(vectors):
    return vectors / np.maximum(np.linalg.norm(vectors, axis=-1, keepdims=True), 1e-20)


def surfaces(mesh):
    """Read polygon corner indices for the Tileable wood and TwoSided leaf subsets."""
    counts = np.asarray(mesh.GetFaceVertexCountsAttr().Get())
    starts = np.r_[0, np.cumsum(counts[:-1])]
    corners = np.asarray(mesh.GetFaceVertexIndicesAttr().Get())
    positions = np.asarray(mesh.GetPointsAttr().Get())
    if not np.isin(counts, [3, 4]).all():
        raise ValueError(f"Expected triangles and quads in {mesh.GetPath()}")
    left = mesh.GetOrientationAttr().Get() == "leftHanded"
    parts = {}
    for subset in UsdGeom.Subset.GetAllGeomSubsets(mesh):
        faces = np.asarray(subset.GetIndicesAttr().Get())
        quad_starts = starts[faces][counts[faces] == 4]
        triangles = np.vstack((starts[faces, None] + [0, 1, 2], quad_starts[:, None] + [0, 2, 3]))
        parts[subset.GetPrim().GetName()] = triangles[:, ::-1] if left else triangles
    return positions, corners, parts


def weld_twig(points, indices, step):
    """Join coincident authored seams before decimation and discard duplicate faces."""
    _, inverse = np.unique(np.round(points / step).astype(np.int64), axis=0, return_inverse=True)
    centers = np.column_stack([np.bincount(inverse, weights=axis) for axis in points.T])
    centers /= np.bincount(inverse)[:, None]
    triangles = inverse[indices]
    a, b, c = triangles.T
    triangles = triangles[(a != b) & (b != c) & (c != a)]
    _, unique = np.unique(np.sort(triangles, axis=1), axis=0, return_index=True)
    return centers, triangles[unique]


def wood(usd_mesh, positions, corners, triangle_corners, limit):
    """Simplify indexed wood before expansion and transfer UVs from its original faces."""
    triangles = corners[triangle_corners]
    used, inverse = np.unique(triangles, return_inverse=True)
    source = np.ascontiguousarray(positions[used], dtype=np.float64)
    indexed = inverse.reshape(-1, 3)
    if len(indexed) > limit and limit < 512:
        # The triangulated prototypes contain coincident seams. On the first
        # pass weld them without changing visible geometry. Wider welding is
        # reserved for twig joins that would keep the bake beyond budget.
        diameter = np.ptp(source, axis=0).max()
        for step in (1e-6, .001, .004, .011, .020):
            points, reduced = weld_twig(source, indexed, step * diameter)
            if len(reduced) > limit:
                points, reduced = fast_simplification.simplify(points, reduced, target_count=limit, agg=10.)
            if len(reduced) <= limit * 1.06:
                break
        indexed = reduced
    elif len(indexed) > limit:
        points, indexed = fast_simplification.simplify(source, indexed, target_count=limit)
    else:
        points = source

    new = points[indexed]
    weighted_face_normals = np.cross(new[:, 1] - new[:, 0], new[:, 2] - new[:, 0])
    usable = np.linalg.norm(weighted_face_normals, axis=1) > 1e-12
    indexed = indexed[usable]
    weighted_face_normals = weighted_face_normals[usable]
    if len(indexed) > limit * 1.06:
        keep = np.argsort(np.linalg.norm(weighted_face_normals, axis=1))[-limit:]
        indexed, weighted_face_normals = indexed[keep], weighted_face_normals[keep]
    if not len(indexed):
        raise ValueError(f"Wood simplification collapsed {usd_mesh.GetPath()}")

    # Fetch the nearest original surface samples in one bounded batch. A face's
    # corners keep their UV chart across the seam and around small branch forks.
    uv = np.asarray(UsdGeom.PrimvarsAPI(usd_mesh).GetPrimvar("st").ComputeFlattened())
    original = positions[triangles]
    new = points[indexed]
    nearest = cKDTree(original.mean(axis=1)).query(new.mean(axis=1))[1]
    old = original[nearest]
    base = old[:, :1, :]
    b, c = old[:, 1, :] - old[:, 0, :], old[:, 2, :] - old[:, 0, :]
    direction = new - base
    bb = (b * b).sum(axis=1)
    bc = (b * c).sum(axis=1)
    cc = (c * c).sum(axis=1)
    db = np.einsum("fvc,fc->fv", direction, b)
    dc = np.einsum("fvc,fc->fv", direction, c)
    determinant = np.maximum(bb * cc - bc * bc, 1e-24)[:, None]
    wb = np.clip((db * cc[:, None] - dc * bc[:, None]) / determinant, -.45, 1.45)
    wc = np.clip((dc * bb[:, None] - db * bc[:, None]) / determinant, -.45, 1.45)
    samples = uv[triangle_corners[nearest]]
    mapped = (samples[:, :1] + wb[:, :, None] * (samples[:, 1:2] - samples[:, :1])
              + wc[:, :, None] * (samples[:, 2:3] - samples[:, :1]))
    mapped[:, :, 1] = 1 - mapped[:, :, 1]

    smooth = np.zeros_like(points)
    np.add.at(smooth, indexed, weighted_face_normals[:, None, :])
    fallback = np.zeros_like(smooth)
    fallback[indexed.ravel()] = np.repeat(weighted_face_normals, 3, axis=0)
    use_face = np.linalg.norm(smooth, axis=1) <= 1e-10
    smooth[use_face] = fallback[use_face]
    # Deduplicate the common case of continuous UVs while preserving bark seams.
    wedge = np.column_stack((indexed.ravel(), np.round(mapped.reshape(-1, 2), 5)))
    wedges, remapped = np.unique(wedge, axis=0, return_inverse=True)
    point_ids = wedges[:, 0].astype(np.int32)
    return Mesh(points[point_ids], remapped.reshape(-1, 3), wedges[:, 1:], normalized(smooth[point_ids]))


def leaf_surfaces(positions, triangles, span=DEFAULT_LEAF_SPAN):
    """Fit one oriented rectangle to each connected Fab leaf in prototype space."""
    edges = np.vstack((triangles[:, :2], triangles[:, [0, 2]]))
    adjacency = csr_matrix((np.ones(len(edges)), edges.T), shape=(len(positions), len(positions)))
    labels = csgraph.connected_components(adjacency, directed=False)[1][triangles[:, 0]]
    order = np.argsort(labels, kind="stable")
    groups = np.split(triangles[order], np.flatnonzero(np.diff(labels[order])) + 1)
    leaves = []
    for faces in groups:
        points, index = np.unique(faces, return_inverse=True)
        if len(points) < 5:
            continue
        xyz = positions[points]
        centroid = xyz.mean(axis=0)
        _, _, (along, across, _) = np.linalg.svd(xyz - centroid, full_matrices=False)
        frame = np.array([across, along]).T
        flat = (xyz - centroid) @ frame
        # Put the broader part of the blade at the same end in all atlas cells.
        middle = (flat[:, 1].min() + flat[:, 1].max()) * .5
        if np.ptp(flat[flat[:, 1] < middle, 0]) < np.ptp(flat[flat[:, 1] >= middle, 0]):
            frame[:, 1] *= -1
            flat[:, 1] *= -1
        lo, hi = flat.min(axis=0), flat.max(axis=0)
        size = hi - lo
        if min(size) < span[0] or max(size) > span[1] or size[0] / size[1] < .12:
            continue
        center = centroid + (lo + hi) @ frame.T * .5
        silhouette = ((flat - lo) / size)[index.reshape(-1, 3)]
        leaves.append(Leaf(center, frame[:, 0], frame[:, 1], np.cross(frame[:, 0], frame[:, 1]), size,
                           silhouette))
    return leaves


def material_images(source, output, name, profiles):
    """Paint rasterized Fab leaf silhouettes with the selected CC0 leaf maps."""
    model = json.loads(source.read_text())
    # The pinned sugar maple lists its summer foliage before its autumn alternate.
    leaf = next(mat for mat in model["materials"] if mat.get("alphaMode") == "MASK")
    bark = next(mat for mat in model["materials"] if mat.get("alphaMode", "OPAQUE") == "OPAQUE"
                and "baseColorFactor" not in mat["pbrMetallicRoughness"])

    def texture(info):
        return source.parent / model["images"][model["textures"][info["index"]]["source"]]["uri"]

    leaf_color = np.array(Image.open(texture(leaf["pbrMetallicRoughness"]["baseColorTexture"])).convert("RGBA"))
    with Image.open(texture(leaf["normalTexture"])) as normal_map:
        leaf_normal = np.array(normal_map.convert("RGB").resize(
            (leaf_color.shape[1], leaf_color.shape[0]), Image.Resampling.BICUBIC))
    labels, _ = ndimage.label(leaf_color[:, :, 3] >= 110)
    bounds = ndimage.find_objects(labels)
    sizes = np.bincount(labels.ravel())
    # Sugar maple's atlas has nine isolated full-size blades rather than
    # isolated pieces of the smaller foliage cards in the other textures.
    lower, upper = (60_000, 300_000) if source.stem == "sugar-maple" else (280, 3600)
    candidates = [i for i in np.argsort(sizes)[::-1] if lower <= sizes[i] <= upper]
    if not candidates:
        raise ValueError(f"No separated leaf details in {source}")

    cell = 256
    color = Image.new("RGBA", (cell * 4, cell * 2))
    normals = Image.new("RGB", color.size, (128, 128, 255))
    for slot, profile in enumerate(profiles):
        region = bounds[candidates[slot % len(candidates)] - 1]
        erase = labels[region] != candidates[slot % len(candidates)]
        indices = ndimage.distance_transform_edt(erase, return_distances=False, return_indices=True)
        rgb = Image.fromarray(leaf_color[region][tuple(indices)][:, :, :3]).resize((cell, cell), Image.Resampling.BICUBIC)
        detail = Image.fromarray(leaf_normal[region][tuple(indices)]).resize((cell, cell), Image.Resampling.BICUBIC)
        mask = Image.new("L", (cell * 2, cell * 2))
        drawing = ImageDraw.Draw(mask)
        for triangle in profile.silhouette:
            drawing.polygon([tuple(xy) for xy in (triangle * .90 + .05) * (cell * 2 - 1)], fill=255)
        # Mask already uses the projected Fab outline. Preserve its slight edge falloff.
        rgb.putalpha(mask.resize((cell, cell), Image.Resampling.LANCZOS))
        origin = (slot % 4 * cell, slot // 4 * cell)
        color.paste(rgb, origin)
        normals.paste(detail, origin)

    leaf_color_file = f"Branch{name}.png"
    leaf_normal_file = f"LeafNormal{name}.png"
    wood_color_file = f"Wood{name}.png"
    wood_normal_file = f"WoodNormal{name}.png"
    color.save(output / leaf_color_file)
    normals.save(output / leaf_normal_file)
    shutil.copyfile(texture(bark["pbrMetallicRoughness"]["baseColorTexture"]), output / wood_color_file)
    shutil.copyfile(texture(bark["normalTexture"]), output / wood_normal_file)
    return {
        "wood": {"role": "Decorative", "canopyNormals": False, "baseColor": [1, 1, 1, 1],
                 "roughness": bark["pbrMetallicRoughness"]["roughnessFactor"], "texture": wood_color_file,
                 "normal": wood_normal_file},
        "leaves": {"role": "Foliage", "canopyNormals": True, "baseColor": [1, 1, 1, 1],
                   "alphaCutoff": .4, "doubleSided": True, "texture": leaf_color_file,
                   "roughness": leaf["pbrMetallicRoughness"]["roughnessFactor"], "normal": leaf_normal_file},
    }


def cards(leaves, profiles, fraction, seed):
    """Select leaf cards deterministically for one placed branch and retain the local distribution."""
    rng = np.random.default_rng(seed)
    count = min(len(leaves), max(1, round(len(leaves) * fraction)))
    centers = np.array([leaf.center for leaf in leaves])
    edges = np.unique(np.r_[centers.argmin(axis=0), centers.argmax(axis=0)])
    interior = np.setdiff1d(np.arange(len(leaves)), edges)
    ids = np.r_[edges[:count], rng.choice(interior, size=max(count - len(edges), 0), replace=False)]
    chosen = [leaves[i] for i in ids]
    board = np.array([[-.5, -.5], [.5, -.5], [.5, .5], [-.5, .5]])
    frames = np.array([[leaf.across, leaf.along] for leaf in chosen])
    size = np.array([leaf.size for leaf in chosen]) * min(1.23, fraction ** -.23) / .9
    positions = centers[ids, None] + (board[None] * size[:, None]) @ frames
    normals = np.repeat([leaf.normal for leaf in chosen], 4, axis=0)
    slot = rng.integers(len(profiles), size=count)
    uv = (board + .5 + np.column_stack((slot % 4, slot // 4))[:, None]) / [4, 2]
    faces = np.array([[0, 1, 2], [0, 2, 3]]) + np.arange(count)[:, None, None] * 4
    return Mesh(positions.reshape(-1, 3), faces.reshape(-1, 3), uv.reshape(-1, 2), normals)


def combine(parts, material, scale):
    offsets = np.r_[0, np.cumsum([len(part.positions) for part in parts[:-1]])]
    positions = np.concatenate([part.positions for part in parts]) / scale
    positions[:, 1] -= .012
    triangles = np.concatenate([part.triangles + offset for part, offset in zip(parts, offsets)])
    uv = np.concatenate([part.uv for part in parts])
    normals = np.concatenate([part.normals for part in parts])
    if material == "wood":
        # At welded forks a smooth normal can point through the back of
        # a thin twig. Split only those corners, keeping the bark UV seam
        # and the triangle intact. Check both baked and natural proportions.
        a, b, c = positions.astype(np.float32)[triangles].transpose(1, 0, 2)
        faces = normalized(np.cross(b - a, c - a))
        natural = normalized(faces / scale)
        bad = np.einsum("fic,fc->fi", normals[triangles], natural) <= 0
        bad |= np.einsum("fic,fc->fi", normals[triangles] * scale, faces) <= 0
        rows, corners = np.nonzero(bad)
        original = triangles[rows, corners]
        triangles[rows, corners] = len(positions) + np.arange(len(rows))
        positions = np.vstack((positions, positions[original]))
        uv = np.vstack((uv, uv[original]))
        normals = np.vstack((normals, natural[rows]))
    normals = normalized(normals * scale)
    # Small coherent tint variation avoids identical light across the crown.
    tint = np.ones((len(positions), 4))
    if material == "leaves":
        tint[:, :3] *= (.94 + .06 * np.sin(3 * positions[:, 0] + 13 * positions[:, 1]
                                          + 7 * positions[:, 2]))[:, None]
    bend = np.maximum(positions[:, 1], 0) ** 1.4
    return {
        "material": material, "positions": positions.ravel().tolist(), "normals": normals.ravel().tolist(),
        "uvs": uv.ravel().tolist(), "colors": tint.ravel().tolist(),
        "indices": triangles.ravel().tolist(),
        "wind": bend.tolist(),
    }


def instance_placements(instancer, space):
    transforms = instancer.ComputeInstanceTransformsAtTime(Usd.TimeCode.Default(), Usd.TimeCode.Default(),
                                                            UsdGeom.PointInstancer.ExcludeProtoXform)
    proto_ids = np.asarray(instancer.GetProtoIndicesAttr().Get())
    if mask := instancer.ComputeMaskAtTime(Usd.TimeCode.Default()):
        proto_ids = proto_ids[np.asarray(mask, dtype=bool)]
    if len(transforms) != len(proto_ids):
        raise ValueError(f"Prototype count differs from transforms at {instancer.GetPath()}")
    return [(proto, np.array(matrix) @ space) for proto, matrix in zip(proto_ids, transforms, strict=True)]


def prototype_geometry(prims):
    """Collect meshes and instancers at this level, leaving instanced geometry to its own placement pass."""
    meshes, instancers = [], []
    for prim in prims:
        if prim.IsA(UsdGeom.PointInstancer):
            instancers.append(UsdGeom.PointInstancer(prim))
            prims.PruneChildren()
        elif prim.IsA(UsdGeom.Mesh):
            meshes.append(UsdGeom.Mesh(prim))
    return meshes, instancers


def tree_parts(stage):
    """Resolve the trunk, prototypes and visible placements once. Keep the stage open while using the meshes."""
    usd_file = stage.GetRootLayer().identifier
    if UsdGeom.GetStageUpAxis(stage) != "Y":
        raise ValueError(f"Expected a Y-up Megaplant in {usd_file}")
    (trunk,), (instancer,) = prototype_geometry(iter(Usd.PrimRange.Stage(stage)))
    cache = UsdGeom.XformCache()
    instancer_world = np.array(cache.GetLocalToWorldTransform(instancer.GetPrim()))
    trunk_world = np.array(cache.GetLocalToWorldTransform(trunk.GetPrim()))
    inverse = np.linalg.inv(instancer_world)
    branches = []
    for path in instancer.GetPrototypesRel().GetTargets():
        (mesh,), sprays = prototype_geometry(iter(Usd.PrimRange(stage.GetPrimAtPath(path))))
        branches.append((mesh, np.array(cache.GetLocalToWorldTransform(mesh.GetPrim())) @ inverse, sprays))
    placements = instance_placements(instancer, instancer_world)
    return trunk, trunk_world, branches, placements


def nested_leaves(stage, instancer, branch_mesh, branch_space):
    """Fit the original leaf sprays once per prototype, then place them in the parent branch."""
    cache = UsdGeom.XformCache()
    instancer_world = np.array(cache.GetLocalToWorldTransform(instancer.GetPrim()))
    to_branch = np.linalg.inv(np.array(cache.GetLocalToWorldTransform(branch_mesh.GetPrim()))) @ branch_space
    inverse = np.linalg.inv(instancer_world)
    prototypes = []
    for path in instancer.GetPrototypesRel().GetTargets():
        (mesh,), _ = prototype_geometry(iter(Usd.PrimRange(stage.GetPrimAtPath(path))))
        pos, corners, groups = surfaces(mesh)
        space = np.array(cache.GetLocalToWorldTransform(mesh.GetPrim())) @ inverse
        pos = pos @ space[:3, :3] + space[3, :3]
        # Bud prototypes are bare seasonal details. Turning one into a
        # textured leaf spray would add leaves where the source has none.
        prototypes.append([] if "Buds" in path.name else leaf_surfaces(pos, corners[groups["TwoSided"]]))
    return [leaf.transformed(matrix) for proto, matrix in instance_placements(instancer, instancer_world @ to_branch)
            for leaf in prototypes[proto]]


def prepare(usd_file, texture_source, output, name, leaf_span):
    stage = Usd.Stage.Open(str(usd_file))
    trunk, trunk_world, branches, placements = tree_parts(stage)
    pos, corners, groups = surfaces(trunk)
    wood_parts = [wood(trunk, pos, corners, groups["Tileable"], TRUNK_TRIANGLES).transformed(trunk_world)]
    wood_prototypes, leaf_prototypes = [], []
    # The dense alder and willow have thousands of mostly fine twig copies.
    # A smaller floor keeps their repeated wood near the same budget.
    branch_budget = max(12, BRANCH_TRIANGLES // len(placements))
    for mesh, prototype_space, sprays in branches:
        pos, corners, groups = surfaces(mesh)
        branch = wood(mesh, pos, corners, groups["Tileable"], branch_budget) if "Tileable" in groups else None
        wood_prototypes.append(branch.transformed(prototype_space) if branch else None)
        if "TwoSided" in groups:
            pos = pos @ prototype_space[:3, :3] + prototype_space[3, :3]
            leaves = leaf_surfaces(pos, corners[groups["TwoSided"]], leaf_span)
        else:
            leaves = []
        for instancer in sprays:
            leaves.extend(nested_leaves(stage, instancer, mesh, prototype_space))
        leaf_prototypes.append(leaves)

    total_leaves = sum(len(leaf_prototypes[i]) for i, _ in placements)
    if not total_leaves:
        raise ValueError(f"No canopy found in {usd_file}")
    fraction = min(1., LEAF_TRIANGLES / (2 * total_leaves))
    available = sorted((leaf for proto in leaf_prototypes for leaf in proto), key=lambda leaf: np.prod(leaf.size))
    if leaf_span == DEFAULT_LEAF_SPAN:
        middle = len(available) // 2
        profiles = available[middle - 4:middle + 4]
    else:
        # Use several blade sizes from the trimmed range. This avoids
        # painting the entire crown with one repeated median silhouette.
        profiles = [available[index] for index in np.linspace(
            len(available) * .2, len(available) * .8, 8).astype(int)]
    output.mkdir(parents=True)
    materials = material_images(texture_source, output, name, profiles)

    leaf_parts = []
    for index, (proto, placed) in enumerate(placements):
        if branch := wood_prototypes[proto]:
            wood_parts.append(branch.transformed(placed))
        if leaves := leaf_prototypes[proto]:
            leaf_parts.append(cards(leaves, profiles, fraction, index).transformed(placed))
    points = np.concatenate([part.positions for part in wood_parts + leaf_parts])
    width = max(np.ptp(points[:, 0]), np.ptp(points[:, 2]))
    scale = np.array([width, points[:, 1].max() / 1.012, width])
    parts = [combine(wood_parts, "wood", scale), combine(leaf_parts, "leaves", scale)]
    textures = {entry[key]: entry[key] for entry in materials.values() for key in ("texture", "normal")}
    metadata = {"copyright": "Quixel, Fab Standard License. Tevy textures, CC0 1.0."}
    write_shape(output / f"{name}.gltf", {"parts": parts, "metadata": metadata}, materials, textures, set())
    print(f"{name}: {sum(len(p['indices']) for p in parts) // 3:,} triangles, "
          f"{len(leaf_parts):,} foliage placements, original dimensions {width:.2f} x {points[:, 1].max():.2f} m",
          flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("usd", type=Path, help="directory holding the exact downloaded Megaplants USDs")
    parser.add_argument("textures", type=Path, help="directory holding the decoded Tevy texture source trees")
    parser.add_argument("output", type=Path, help="new external output directory")
    parser.add_argument("variants", nargs="+", choices=tuple(TREES))
    args = parser.parse_args()
    output = args.output.resolve()
    if any((folder / ".git").exists() for folder in (output, *output.parents)):
        parser.error("output must be outside Git checkouts")
    output.mkdir(parents=True, exist_ok=True)
    variants = args.variants
    if any((output / variant).exists() for variant in variants):
        parser.error("each selected tree requires a fresh output directory")
    for variant in variants:
        usd, textures = TREES[variant]
        name = "".join(word.capitalize() for word in variant.split("-"))
        leaf_span = LEAF_SPANS.get(variant.split("-")[0], DEFAULT_LEAF_SPAN)
        with tempfile.TemporaryDirectory(dir=output) as scratch:
            baked = Path(scratch) / variant
            prepare(args.usd / usd, args.textures / textures / f"{textures}.gltf", baked, name, leaf_span)
            baked.rename(output / variant)


if __name__ == "__main__":
    main()
