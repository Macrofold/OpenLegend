# 3D props, weapons, tools, containers, and mechanisms

This page is a **Level-3 subject branch** under [3D models (Level 2)](3d-models.md) and the [universal art workflow (Level 1)](README.md). Load it **only** when creating or reviewing handheld equipment, weapons, tools, furniture, containers, doors/hinged mechanisms, or multi-state props—and **read `§1` plus only the specific section (`§2`, `§3`, or `§4`) matching the object you are building** (see the [reading guide](reading-guide.md)). Do **not** load human-body, creature, wardrobe, or foliage guides for prop work.

---

## 1. Shared principles for all 3D props and objects

1. **Functional truth drives every silhouette and join.** Every strap, rivet, pin, mortise, weld, tang, band, latch, and handle must have a real mechanical job and visibly connect the parts it holds together. Never leave floating decorative chunks or melted transitions where wood, forged iron, brass, leather, stone, and cloth meet.
2. **True physical wall thickness—never paper-thin single planes (`TwoSided = False` default).** Every rim, lip, blade Spine, scabbard mouth, bucket stave, crate slat, and door panel needs real 3D thickness (`≥ 3–8 mm` on portable items; real structural board/stone thickness on furniture) with clean inner and outer faces so Unreal's default single-sided culling and Lumen shadowing never expose backfaces or light leaks.
3. **Hard-surface bevel and UV-seam discipline.** Preserve crisp structural chamfers and stepped metal/wood joins in `LOD0` geometry (`Nanite`-enabled for static world props; clean low/mid-poly `LOD0` for socketed skeletal/held attachments), and mark **every hard bevel edge and material-slot border as a UV seam** so `BC5` tangent normals + tiling `Detail Normals` never display diagonal triangle shading gradients across flat faces.
4. **Separate moving parts with functional pivots.** Any component that swings, slides, detaches, draws from a sheath, or rotates in gameplay must be a separate mesh sub-object (or rigid bone) with its pivot placed on the **exact physical rotation axis, hinge pin, or grip center**—never the bounding-box center.

---

## 2. Weapons, tools, and handheld equipment

Read this section when building melee weapons, bows/crossbows, staffs, shields, lanterns, tools, instruments, or other socketed hand items.

### Build route: hybrid straight-axis geometry + sculpted organic detail

Image-to-3D generators (`Meshy`, `Tripo`) excel at sculpted guards, pommels, reliefs, antler/bone grips, and leather wraps, **but routinely banana-bend long straight shafts, twist blade planes, and asymmetrically melt bevels**. Never ship a warped generated blade or crooked polearm shaft:

- **Mathematically straight structural axes:** Construct or re-true long blades, spear/halberd hafts, axe handles, bow limbs/risers, gun barrels, and lantern frames along exact straight symmetry axes and true cross-sections in Blender.
- **Sculpted donor detail where it adds value:** Transfer or hybrid-assemble generated/sculpted guards, pommels, leather grip wraps, carved bolsters, knots, and surface relief (`Part 1` of [Meshy-to-UE5 transfer](meshy-to-ue5-transfer.md#part-1--base-static-and-general-3d-donor-transfer-all-generated-3d-assets)), welding or clean-seating each piece onto the true structural axis with zero air gaps.
- **When the generated part is smoother than its picture:** build it from the approved outlines and project the approved images onto it. Both paid [Lookout spear heads](../../../art-direction/studies/2026-12-24-lookout-spear/README.md#3d-models) had the right outline but no hammer marks or flake scars. Level the photographed light first, and repeat no one-off knot, stain or gap.
- **Look for open ends.** Where a round wrap or socket meets a flatter part, a slit can stay hidden from the front, side and back. Look down the axis for black gaps: the game does not draw inner walls, so players would see through them.

### Part-by-part cold visual review checklist (weapons & held tools)

Inspect **every component** cold in bare clay (raking light, normal maps disabled) and PBR across `Front`, `Side` (edge-on), `Back`, `Top/Down-Axis` (sighting straight down the blade or shaft!), and `1:1` grip/guard crops:

1. **Down-axis straightness (`Top` / `Bottom` sightline):** Sight straight down the longitudinal axis from tip to pommel/butt. Blade spine, cutting edges, fuller, crossguard plane, grip axis, and pommel must align on one true plane with **zero banana curve, propeller twist, or off-center lean**.
2. **Working head or blade (`tip`, `bevels`, `fuller`, `spine`, `ricasso`):**
   - Clean diamond, hexagonal, lenticular, or T-spine cross-section (never a swollen pillow tube or zero-thickness razor plane).
   - Distinct primary grind bevels meeting at a crisp central ridge or clean fuller groove, tapering evenly toward the point (`distal taper` in thickness as well as width).
   - Unsharpened `ricasso` / shoulder seating flush into the crossguard slot (`0` melted putty fillet between steel blade and brass/iron guard).
3. **Guard, bolster, ferrule, or tool collar:**
   - Crisp separation between blade/head and grip; symmetric quillons, knuckleguard, or tool eye wrapping cleanly _around_ the haft (`eye` of an axe/hammer visible on top or wedged cleanly, never intersected blindly).
4. **Grip, haft, or handle (`cross-section`, `wrap`, `ergonomics`):**
   - **Oval or octagonal ergonomic cross-section** (`~24–34 mm × 18–26 mm` on one-handed weapons/tools) so a human hand indexes edge orientation by feel—never an oversized `50 mm+` cylinder that forces fingers open.
   - Spiral leather/cord wrap, risers, or wood grain flowing continuously around the handle without `180°` UV-seam texture smear on the camera-facing side.
5. **Pommel, butt-cap, or counterweight:**
   - Visibly peened tang button, ferrule ring, or lanyard loop anchoring the handle end (`0` floating sphere).
6. **Scabbard, sheath, quiver, or detachable sub-parts (when included):**
   - Separate mesh object (`<subject>-scabbard`) with real mouth wall thickness and throat opening slightly wider than the blade/ricasso cross-section so the drawn blade slides in and out with **zero exterior wall poke-through**; suspension rings/chape/frog connected by real straps.
7. **Pivots, sockets, and hand-grip verification:**
   - Place the root origin (`0, 0, 0`) at the **exact primary palm grip center** along the handle axis, oriented uniformly (`+Z` up blade/head or project socket convention) with named secondary sockets (`GripSecondary`, `Muzzle`/`Tip`, `ScabbardMount`, `BeltHang`) where two-handed or stowed states apply.
   - **Mandatory in-hand check:** Parent/socket the exported asset onto the canonical character hand in `WeaponGrip30` (`1:1` close crop) and confirm thumb-over-index wrap, palm contact (`0` air gap, `0` handle piercing through fingers), and clean wrist clearance.
8. **Metal & wood Master Material calibration (`UE 5.9`):**
   - On `MM_Metal` / Substrate brushed metal, keep **`Anisotropy = 0.0` by default** unless UV islands are explicitly unwrapped parallel to the longitudinal blade/grind direction—unaligned tangent space + non-zero anisotropy produces dark diagonal facet bands across flat steel faces.

---

## 3. Containers, furniture, and hinged or articulated mechanisms

Read this section when building chests, crates, barrels, sacks, doors, gates, chests of drawers, levers, lanterns with bails, carts, or craft stations.

### Part-by-part cold visual review checklist (containers & mechanisms)

1. **Real hollow interiors (never solid blocks with painted dark lids):**
   - Any container, cupboard, chest, barrel, mug, cauldron, or doorway that can open or be viewed from above must have a **fully modeled interior cavity** with inner wall/floor boards, real rim wall thickness (`8–25 mm`), and non-black interior AO/albedo (`TwoSided = False` verified from open angles with zero missing inner polygons).
2. **Separated moving parts and exact physical hinge/slide pivots:**
   - Separate every moving element into its own named sub-object (`<subject>-base`, `<subject>-lid`, `<subject>-door_leaf_l`, `<subject>-latch`, `<subject>-handle_bail`, `<subject>-wheel_fl`) **before** UV unwrap and baking so occluded contact rims receive clean textures rather than fused black scars.
   - Place each moving part's local origin/pivot **coaxial with the physical iron hinge pin, axle center, or drawer runner**.
3. **Full-arc clearance rehearsal (`0° → max open`):**
   - Rotate every hinged lid (`0° → 105°`), door leaf (`0° → 110°`), bail handle, wheel, or lever through its full travel arc in Blender before export. Verify that hinge knuckles interlock cleanly without rear-lip self-intersection, iron straps remain seated on the lid curvature, and hasps/locks clear the strike plate.
4. **Structural joinery logic:**
   - Planks, staves, iron bands, corner brackets, nails/rivets, mortise joints, and rope bindings must follow real carpentry/smithing alignment (stave seams running full barrel height under raised iron hoops; table/chair legs meeting rails flush with square shoulders; flat floor contact across all legs at `Z = 0` with zero rocking or floating legs).

---

## 4. Simulation-recorded states and modular invention part kits

Read this section whenever the game world records visible state transitions on an object (`intact`, `damaged`, `broken`, `open`, `empty`, `full`, `lit`, `extinguished`, `depleted`) or assembles items from authored part families.

1. **Shared-origin multi-state authoring:**
   - Author all simulation states of one item inside **one master `.blend`** sharing the exact same root origin (`0, 0, 0`), orientation, ground plane (`Z = 0`), and material-slot conventions (`<subject>-intact`, `<subject>-damaged`, `<subject>-depleted`).
   - Export one clean asset per recorded state (`export/f01-<subject>-<state>.fbx` or `.glb`) so runtime state swaps never pop in position, yaw, or scale.
   - Make state changes immediately legible at gameplay camera distance through silhouette and material contrast (splintered stave gaps, collapsed roof rafters, glowing ember core vs. cold ash, full grain sack belly vs. slack folded cloth—never subtle normal-only scratches).
2. **Separable part-kit join discipline:**
   - When an item belongs to a modular assembly family (for example, interchangeable tool heads + hafts, or modular lantern/sign brackets), define explicit metric socket transforms and mating collar radii so every valid combination seats flush with **zero daylight gap and zero intersecting collar poke**.
