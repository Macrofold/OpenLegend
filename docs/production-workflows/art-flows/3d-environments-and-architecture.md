# 3D environments, foliage, rocks, and modular architecture

This page is a **Level-3 subject branch** under [3D models (Level 2)](3d-models.md) and the [universal art workflow (Level 1)](README.md). Load it **only** when creating or reviewing trees, bushes, ground cover, rocks/cliffs, terrain scatter, or modular buildings and architectural kits—and **read `§1` plus only `§2` (natural foliage & rocks) _or_ `§3` (modular architecture)** matching what you are building (see the [reading guide](reading-guide.md)). Do **not** load human-body, creature, weapon, or wardrobe guides for environment work.

---

## 1. Shared principles for all 3D world and architectural assets

1. **Real human metric scale and sloped-ground rooting (`Z <= 0` skirt extension).**
   - Place the asset's nominal ground-contact ring at **`Z = 0`** beside a `1.75 m` reference human (`doorway clear height ≥ 2.10–2.30 m`, `step rise 17–19 cm`, `railing/sill heights 0.90–1.05 m`), **and extend tree root flares, boulder bases, foundation plinths, and wall skirts `15–40 cm` below `Z = 0`** with closed textured faces so instances placed on uneven or sloped terrain never expose floating undersides.
2. **Multi-scale read: silhouette first, tiling Master Materials + Detail Normals up close.**
   - At `20–100 m` world distance, assets read by **macro silhouette, negative-space sky gaps, roof/wall plane breaks, and value grouping**—never noisy micro-detail that shimmers into moiré.
   - At `0.5–3 m` player proximity, world-aligned or UV-scaled **UE 5.9 Substrate / Master Material** layers (`RGB` vertex/mask blends for moss, dampness, soot, edge wear, and tiling `Detail Normals`) supply crisp bark, stone, timber, and plaster resolution without bloating unique `4K` textures per wall module.
3. **Lumen global-illumination, shadow hygiene, and current live-client fallback.**
   - Every architectural wall, roof, boulder, and tree trunk needs **watertight closed manifold volume and real wall thickness (`≥ 15–30 cm` on masonry/timber walls)** so UE5 Lumen Surface Cache and Virtual Shadow Maps (`VSM`) build clean interior/exterior bounce without light leaking along floor/ceiling corners.
   - `apps/unreal/Config/DefaultEngine.ini` currently keeps Nanite (`r.Nanite.ProjectEnabled=False`), Lumen, Substrate, and VSM disabled in the live economical client profile; keep conventional LODs and economical materials working cleanly alongside Nanite/Lumen readiness until live-client adoption is qualified under [Unreal art workflow](../unreal/art.md).

---

## 2. Trees, bushes, ground foliage, and rocks

Read this section when building trees, shrubs, grass/fern clumps, crops, boulders, cliffs, or natural scatter.

### Build route selection

- **Trees, shrubs, and herbaceous foliage:** Use dedicated botanical/branch procedural geometry (Blender Geometry Nodes / SpeedTree / Grove / curated botanical frond sheets) or hybrid Meshy sculpted trunks (`Part 1` of [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md#part-1--base-static-and-general-3d-donor-transfer-all-generated-3d-assets)) paired with clean alpha-tested twig-and-leaf cluster cards. **Never use raw image-to-3D solid blob meshes for leafy tree crowns** (generators fuse foliage into melted green broccoli/cloud balls without sky read-through or wind flexibility).
- **Rocks, boulders, and cliff modules:** Sculpted or Meshy `Part 1` closed-manifold forms work well when resurfaced with crisp stratified fracture planes and paired with triplanar/world-scale rock + moss Master Materials (`360°` rotatable so one boulder yields multiple distinct placements).

### Part-by-part cold visual review checklist (trees, foliage & rocks)

Inspect cold in bare clay and PBR across `Front`, `90°` `Side`, `Back`, `Top`, `Player Eye-Level (1.65 m looking up)`, and **in-scene grouped scatter (`3–7` rotated/scaled instances side-by-side in UE5)**:

1. **Root flare and ground transition (`trees & boulders`):**
   - Buttress roots flare organically out of the trunk base into the soil (`15–35 cm` sub-grade skirt below `Z = 0`), breaking the harsh cylinder-sticks-into-flat-floor look; moss/soil wetness transition blends smoothly near `Z = 0`.
2. **Trunk, bark silhouette, and primary/secondary bough scaffold:**
   - Natural upward taper (`diameter` stepping down proportionally at each fork so daughter branches never exceed parent girth), rhythmic lean/asymmetry (`0` rigid vertical telephone pole), and real 3D bark ridges/fissures breaking the trunk silhouette in bare clay.
   - Primary boughs and secondary limbs remain **visibly traceable inside the canopy** through shadowed interior pockets rather than vanishing abruptly into solid foliage spheres.
3. **Canopy silhouette, negative-space sky holes, and clump grouping:**
   - Distinct crown silhouette characteristic of the species, broken into **irregular tiered sub-crowns with real negative-space sky gaps** (`15–35%` interior sky read-through)—never an opaque green lollipop ball or uniform stacked Christmas-tree cones.
   - Frond/twig cards carry **whole branching twig sprays** (`15–40` leaves on real woody stems per atlas cluster, tight polygon cutout minimizing transparent overdraw—never square quads that are `70%` empty alpha).
   - Card angles vary across pitch/roll so **zero flat card-edge razor lines** pop when walking around or looking up under the tree.
4. **Edited foliage vertex normals and two-sided subsurface shading (critical against muddy dark crowns):**
   - Transfer/project **spherical or dome-outward bent vertex normals** across each canopy sub-clump (pointing outward/upward from each crown lobe center rather than perpendicular to individual flat cards) so cards shade as cohesive soft lit volumes instead of harsh dark criss-crossing planes.
   - Use **UE5 Substrate / `TwoSidedFoliage`** shading (`Opacity Mask` clip `~0.33`, **never translucent blend** on opaque leaves) with subtle warm yellow-green subsurface transmittance map (`0` baked specular highlights or dark cast shadows inside the leaf albedo atlas).
5. **Wind pivot & vertex-color / UV hierarchy (`UE 5.9` WPO):**
   - Encode clean trunk-stiffness → primary-branch → outer-twig phase/amplitude gradients (via vertex colors or UV2 pivot channels per project foliage Master Material) and verify gentle breeze + gust motion in UE5 (`0` roots sliding on the ground, `0` detached floating twig cards tearing away from boughs).
6. **Nanite vs. masked-foliage LOD & shadow discipline:**
   - Enable **Nanite** directly on opaque rocks, cliffs, fallen logs, and high-poly trunks; for alpha-masked leaf canopies, either use UE 5.9 Nanite Foliage assemblies / tight low-overdraw cutout geometry with `Preserve Area` enabled **or** clean conventional `LOD0–LOD3` + billboard/impostor distance transitions, profiling `Virtual Shadow Map` cost and overdraw across a `20+`-tree grove under both Lumen and the economical `DefaultEngine.ini` profile.

---

## 3. Modular buildings and architectural structures

Read this section when building walls, roofs, floors, foundations, stairs, doors/frames, windows, beams, fences, bridges, or interior architectural kits.

### Build route: metric grid modeling first

Hand-model structural geometry in Blender to **exact metric grid increments** (with sculpted/baked trim sheets, stone quoins, or carved beam accents where needed). Never run raw image-to-3D generation on whole buildings or snap-grid wall panels, which warps right angles, drifts jamb dimensions, and breaks modular tiling.

### Part-by-part cold visual review checklist (modular architecture)

1. **Exact metric snap grid, wall thickness, and corner pivots:**
   - Author modules to consistent grid widths/heights (for example, `2.0 m` / `4.0 m` horizontal spans, `3.0–3.5 m` story heights, `0.25–0.40 m` structural wall thickness) with **corner/base pivots placed directly on grid intersections at `Z = 0`**.
   - Assemble a closed `4`-wall + corner-post + roof + floor + stair test building in Blender and UE5: verify **`0.0 mm` daylight cracks**, zero overlapping Z-fighting faces at corners/T-junctions, and seamless horizontal mortar/plank alignment across adjacent wall variants.
2. **Gameplay doorway, stair, window, and ceiling clearances:**
   - Test with the `1.75 m` (`F100` heavy + armored width!) character capsule and gameplay camera: clear door openings (`≥ 1.10–1.30 m` wide × `≥ 2.20 m` tall), consistent walkable stair rise/run (`≤ 35–38°` slope with clean simple box/ramp collision), unobstructed interior camera framing, and real separated door/shutter leaves pivoted on physical hinge pins ([`§3` of Props & Objects](3d-props-and-objects.md#3-containers-furniture-and-hinged-or-articulated-mechanisms)).
3. **Structural load-bearing logic & silhouette breaking:**
   - Roof eaves overhang walls (`25–60 cm`) with visible rafters/fascia, stone foundations/plinths ground timber or plaster walls above splash level (`30–60 cm` + sub-grade skirt), timber posts/lintels visibly carry beams over openings, and ridge tiles/quoins/window sills protrude in real 3D geometry rather than flat wallpaper textures.
4. **Trim sheets, texel density, and vertex/mask weathering:**
   - Maintain uniform texel density (`5.12–10.24 px/cm`, i.e., `512–1024 px/m`) across every module in a kit using shared tiling Master Materials + shared architectural trim sheets, breaking repetition via subtle vertex/mask grunge (rising ground damp, under-eave shadow dirt, chimney soot) rather than baking unique giant textures per wall piece.
5. **Collision, Lumen Surface Cache, and Nanite setup:**
   - Enable **Nanite** on static architectural modules, ensure every wall/floor/roof chunk splits cleanly into simple convex/box **Lumen card-friendly** volumes (`0` huge hollow L-shaped single meshes that starve Lumen Surface Cache), and author clean `UCX_` simple collision hulls on stairs, thresholds, and railings so player locomotion never snags.
