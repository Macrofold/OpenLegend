"""Bake private Fab Baltic pines using OpenUSD and the shared Megaplants exporter.

Pass the Baltic Pine USD directory, decoded Tevy Scots pine glTF, a new external
output directory, and one or more variant names. Quixel provides the wood and
needle placement. Tevy provides the CC0 bark and masked Scots pine shoot maps.
"""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil

import numpy as np
from pxr import Usd

from prepare_megaforest import Mesh, combine, surfaces, wood, tree_parts
from prepare_scenery import write_shape


SOURCES = {"pine-a": "A", "pine-b": "B", "pine-c": "D"}
TRUNK_TRIANGLES = 24000
BRANCH_TRIANGLES = 31000
FOLIAGE_TRIANGLES = 68000


def needle_cards(points, maximum):
    """Fit crossed textured shoots to spatial clusters of original needles."""
    rng = np.random.default_rng(9240)
    # The exposed point sample preserves extremities while keeping the cluster
    # fit bounded by the prototype, independently of its placement count.
    if len(points) > 8000:
        ids = np.r_[rng.choice(len(points), 8000, replace=False),
                    points.argmin(axis=0), points.argmax(axis=0)]
        points = points[ids]
    low = points.min(axis=0)
    size = np.ptp(points, axis=0).max()
    fine, coarse = size / 30, size * 1.01
    for _ in range(9):
        cell_size = (fine + coarse) * .5
        grid = ((points - low) / cell_size).astype(np.int32)
        _, labels = np.unique(grid, axis=0, return_inverse=True)
        if labels.max() + 1 > maximum:
            fine = cell_size
        else:
            coarse = cell_size

    grid = ((points - low) / coarse).astype(np.int32)
    _, labels = np.unique(grid, axis=0, return_inverse=True)
    order = np.argsort(labels, kind="stable")
    groups = np.split(points[order], np.flatnonzero(np.diff(labels[order])) + 1)
    rectangle = np.array([[-.5, .5], [.5, .5], [.5, -.5], [-.5, -.5]])
    triangles = np.array([[0, 1, 2], [0, 2, 3]])
    positions, normals, uv = [], [], []
    for number, group in enumerate(groups):
        if len(group) < 4:
            continue
        center = group.mean(axis=0)
        local = group - center
        _, axes = np.linalg.eigh(local.T @ local)
        along, across = axes[:, 2], axes[:, 1]
        if along @ center < 0:
            along = -along
        # The cropped Tevy cells hold separate shoots with fine transparent
        # needles. Slightly wider cards cover the original needle clusters.
        length = max(np.ptp(local @ along) * 1.7, coarse * 1.05)
        width = max(np.ptp(local @ across) * 1.7, coarse * .9)
        for side, span in enumerate((across, np.cross(along, across))):
            positions.append(center + rectangle @ np.array([span * width, along * length]))
            normals.append(np.tile(np.cross(along, span), (4, 1)))
            # The Scots pine atlas has three rows and columns. Cells 2, 3
            # and 8 are individual open sprays with the stem at the bottom.
            slot = (2, 3, 8)[(number + side) % 3]
            uv.append((rectangle * [.96, -.96] + .5 + [slot % 3, slot // 3]) / 3)
    indices = (triangles[None] + np.arange(len(positions))[:, None, None] * 4).reshape(-1, 3)
    return Mesh(np.concatenate(positions), indices, np.concatenate(uv), np.concatenate(normals))


def copy_materials(source, target, name):
    """Reuse the decoded Scots pine atlas without resampling its masks or normals."""
    model = json.loads(source.read_text())
    leaf, = [paint for paint in model["materials"] if paint.get("alphaMode") == "MASK"]
    bark, = [paint for paint in model["materials"] if paint["name"] == "pine_bark"]
    materials, textures = {}, {}
    for key, paint, prefix in (("wood", bark, "Wood"), ("leaves", leaf, "Branch")):
        pbr = paint["pbrMetallicRoughness"]
        for role, info in ((prefix, pbr["baseColorTexture"]), (prefix + "Normal", paint["normalTexture"])):
            image = model["images"][model["textures"][info["index"]]["source"]]
            filename = f"{role}{name}.png"
            shutil.copyfile(source.parent / image["uri"], target / filename)
            textures[filename] = filename
        is_leaf = key == "leaves"
        materials[key] = {
            "role": "Foliage" if is_leaf else "Decorative", "canopyNormals": is_leaf,
            "baseColor": [1., 1., 1., 1.], "doubleSided": is_leaf,
            "alphaCutoff": .4 if is_leaf else None, "roughness": pbr["roughnessFactor"],
            "texture": f"{prefix}{name}.png", "normal": f"{prefix}Normal{name}.png",
        }
    return materials, textures


def prepare(source, textures, target, name):
    """Fit and simplify USD prototypes before applying the authored instancer transforms."""
    stage = Usd.Stage.Open(str(source))
    trunk, trunk_world, branches, placements = tree_parts(stage)
    points, corners, groups = surfaces(trunk)
    original = points @ trunk_world[:3, :3] + trunk_world[3, :3]
    ground = original[:, 1].min()
    root = original[original[:, 1] <= ground + .0001]
    pivot = (root.min(axis=0) + root.max(axis=0)) * .5
    bole = wood(trunk, points, corners, groups["Tileable_Alt1"], TRUNK_TRIANGLES).transformed(trunk_world)
    # Tevy's trunk atlas transitions from rough old bark below to smooth
    # young bark above. Quixel's original tileable V would repeat that band.
    trunk_height = original[:, 1].max() - ground
    bole.uv[:, 1] = .975 - .95 * np.clip((bole.positions[:, 1] - ground) / trunk_height, 0., 1.)
    wood_parts = [bole]

    wood_prototypes, leaf_prototypes = [], []
    branch_budget = BRANCH_TRIANGLES // len(placements)
    card_budget = FOLIAGE_TRIANGLES // (4 * len(placements))
    for mesh, prototype, _ in branches:
        points, corners, groups = surfaces(mesh)
        branch = wood(mesh, points, corners, groups["Tileable_Alt2"], branch_budget)
        wood_prototypes.append(branch.transformed(prototype))
        foliage = groups["TwoSided"]
        # The Fab dead-end shoots have almost no needles. Preserve their wood
        # rather than placing full green sprays at those weathered tips.
        leaves = None if len(foliage) < 1000 else needle_cards(points[np.unique(corners[foliage])], card_budget)
        leaf_prototypes.append(leaves.transformed(prototype) if leaves is not None else None)
    del points, corners, groups, foliage, branches, trunk, mesh, stage

    leaf_parts = []
    for index, matrix in placements:
        matrix[3, :3] -= pivot
        wood_parts.append(wood_prototypes[index].transformed(matrix))
        if (needles := leaf_prototypes[index]) is not None:
            leaf_parts.append(needles.transformed(matrix))
    wood_parts[0].positions -= pivot
    points = np.concatenate([part.positions for part in wood_parts + leaf_parts])
    width = np.ptp(points[:, (0, 2)], axis=0).max()
    height = points[:, 1].max()
    extent = np.array([width, height / 1.012, width])
    parts = [combine(wood_parts, "wood", extent), combine(leaf_parts, "leaves", extent)]

    target.mkdir(parents=True)
    mats, maps = copy_materials(textures, target, name)
    output = target / f"{name}.gltf"
    metadata = {"copyright": "Quixel, Fab Standard License. Tevy textures, CC0 1.0.",
                "extras": {"fabSourceSha256": sha256(source.read_bytes()).hexdigest(),
                           "tevyScotsPineSha256": sha256(textures.read_bytes()).hexdigest()}}
    write_shape(output, {"parts": parts, "metadata": metadata}, mats, maps, set())
    print(f"{name}: {sum(len(part['indices']) for part in parts) // 3:,} triangles; "
          f"{len(leaf_parts)} authored foliage placements; {width:.2f} m wide, {height:.2f} m tall", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("usd", type=Path)
    parser.add_argument("textures", type=Path, help="decoded Tevy Scots pine glTF")
    parser.add_argument("output", type=Path)
    parser.add_argument("variants", nargs="+", choices=tuple(SOURCES))
    args = parser.parse_args()
    output = args.output.resolve()
    if any((folder / ".git").exists() for folder in (output, *output.parents)):
        parser.error("output must be outside Git checkouts")
    for variant in args.variants:
        name = "".join(part.capitalize() for part in variant.split("-"))
        source = args.usd / f"Tree_Baltic_Pine_01_{SOURCES[variant]}.usd"
        prepare(source, args.textures, output / variant, name)
