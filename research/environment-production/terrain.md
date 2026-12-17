# From New Zealand elevation data to a fictional watershed

**Start with one catchment, keep a coarser view of its neighbors, then move the rivers and ridges deliberately.** An elevation raster already gives the computer numerical ground heights. Converting it to a picture and asking a model to infer the ground again discards that advantage. Let an agent prepare crops, compare profiles, propose edits on a map and report failures. Use terrain tools to calculate the result.

The following is an **offline authoring experiment**. Unreal Landscape is useful for inspecting a reference in a separate project. The [Open Legend art workflow](../../docs/production-workflows/unreal/art.md) and [playable landscape](../../docs/features/unreal-player/landscapes-and-building.md) govern how actual ground reaches the player. Importing a heightmap into an Unreal level does not update Rust world data. A bridge between the two needs a separate design and verification.

## Which data to use

| Goal                                                    | Input                                                                                                                             | Important qualification                                                                                                                                                                                                                                                                                                                      |
| ------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Explore an island outline and broad regional relief     | [NZ 8 m DEM, 2012](https://data.linz.govt.nz/layer/51768-nz-8m-digital-elevation-model-2012/) or a reduced overview of newer data | The older grid interpolates 20 m contours. LINZ warns against terrain analysis with it. Keep it to visual planning.                                                                                                                                                                                                                          |
| Extract a valley shape, river terrace or glacial basin  | [National LiDAR 1 m DEM, layer 121859](https://data.linz.govt.nz/layer/121859-new-zealand-lidar-1m-dem/)                          | Bare ground in NZTM2000, EPSG:2193, with vertical datum NZVD2016. [Coverage](https://www.linz.govt.nz/products-services/data/types-linz-data/elevation-data/lidar-data-coverage) is incomplete. Check [survey footprints](https://data.linz.govt.nz/layer/121943-new-zealand-lidar-1m-dem-survey-index/) and acquisition dates across joins. |
| Inspect built-up areas or canopy                        | A corresponding surface model (DSM), point cloud or licensed orthophoto                                                           | Use as interpretation and removal guides. A canopy-height surface used as ground creates artificial hills. Aerial imagery can contain modern structures, shadows and separate license terms.                                                                                                                                                 |
| Build a gorge wall, natural arch, mine or undercut bank | Cross sections, oblique photographs and 3D meshes                                                                                 | A height field stores one value per horizontal position. It cannot encode a roof and playable floor at the same position. Represent both surfaces and the openings explicitly.                                                                                                                                                               |

Use [LINZ access options](https://www.linz.govt.nz/products-services/data/types-linz-data/elevation-data/access-elevation-data) to export GeoTIFFs for the study area with extra surrounding ground. Keep a record of layer, publication date, survey, tile names and checksums. The S3 and Data Service snapshots can differ. For the national layer, preserve the credit from its record.

> Sourced from the LINZ Data Service and licensed by Toitū Te Whenua Land Information New Zealand, for re-use under CC BY 4.0

Link the source, [license](https://creativecommons.org/licenses/by/4.0/) and a description of changes such as cropping, resampling and fictional reshaping. Check the [actual licensor for regional layers](https://www.linz.govt.nz/products-services/data/licensing-and-using-data/attributing-elevation-or-aerial-imagery-data). Retain provenance through derivatives.

## Worked example near Wānaka

The example is centered at E 1,296,000 N 5,044,000, approximately 169.16335° E, 44.69290° S, near Mount Iron. The commands use **national layer 121859**. The [local survey record](https://data.linz.govt.nz/layer/113095-otago-wanaka-lidar-1m-dem-2022-2023/) gives context only. If you choose that regional export (113095) instead, use its own attribution with Queenstown-Lakes District Council as licensor. Keep inputs from the two products distinct. Treat this as a candidate crop. Confirm full coverage, water and actual heights before using the conversion below.

### 1. Make one metric master

Use a fresh working directory and a shell that expands `dem-*.tif`. Give that prefix only to matching national DEM inputs. Inspect each with `gdalinfo`. Check one elevation band, numeric metres, projection, vertical datum, no-data value or mask and coordinates. Normalize inconsistent sources first. Reprojecting XY alone will not reconcile differing height datums.

```sh
gdalbuildvrt -vrtnodata -9999 source.vrt dem-*.tif
gdalwarp -t_srs EPSG:2193 -te 1293983 5041983 1298017 5046017 -tr 2 2 -r average -ovr NONE -ot Float32 -dstnodata -9999 source.vrt master.tif
gdalinfo -stats master.tif
```

`-te` specifies outer pixel edges in metres, ordered west, south, east, north. The 4,034 m extent gives 2,017 samples at 2 m spacing. The first and last centers span **4,032 m**. North-west center is (1293984, 5046016), south-east (1298016, 5041984). The north-up master has a negative Y pixel step. An odd number of samples places one precisely at the selected center.

Inspect the source coverage mask as well as the result. An average can use the valid part of an incomplete neighborhood. Count invalid, infinite and missing samples explicitly, since a rounded percentage can hide holes. Keep water and missing coverage separate. Prefer a complete neighboring crop for the first pass. Where repairs are necessary, retain a repair mask and review the resulting contour lines. Never encode no-data as a low water level.

[GDAL virtual mosaics](https://gdal.org/en/stable/programs/gdalbuildvrt.html) · [Warp extents and resampling](https://gdal.org/en/stable/programs/gdalwarp.html) · [Inspection](https://gdal.org/en/stable/programs/gdalinfo.html)

### 2. Encode the inspection copy once

Keep the float master. **Only for valid heights from 0 through 2047.96875 m**, encode this 16-bit grayscale PNG. Zero elevation is a deliberate lower bound for this example. Use another common range for below-sea-level terrain or higher peaks.

```sh
gdal_translate -of PNG -ot UInt16 -scale 0 2047.96875 0 65535 -a_nodata none master.tif wanaka.png
```

The scale gives 32 integer steps per metre. In the separate Unreal project, open Landscape Mode → Manage → Import from File. Choose the PNG. Set X and Y scale to **200** cm, Z scale to **400**, 63 quads per section, 2 × 2 sections per component and 16 × 16 components. Confirm 2,017 × 2,017 vertices before importing. Set the Landscape actor’s Z location to **+102400 cm** to restore absolute elevations. Keep the horizontal origin local and store its map transform separately.

- Unreal’s neutral code is 32768. One raw step in local height is 1/128. For code `q`, reconstructed height in metres is `(actorZcm + (q - 32768) × scaleZ / 128) / 100`. Check 0 → 0 m, 16000 → 500 m, 32768 → 1024 m and 65535 → 2047.96875 m.
- For a different inclusive range `[L,H]` in metres, let `d = (H - L) / 65535`. Encode `round((h - L) / d)`. Set `scaleZ = 12800 × d` and `actorZcm = 100 × (L + 32768 × d)`. Reserve headroom for sculpting when choosing the range.
- Mark three asymmetric control points including a known high and low. A useful local convention is X east, Y south, Z up. Check the actual import and correct a flipped Y axis once, consistently for height, paths, masks and cameras. Check the center height and a profile across the valley. Quantization precision says nothing about survey accuracy.

[GDAL conversion](https://gdal.org/en/stable/programs/gdal_translate.html) · [PNG driver](https://gdal.org/en/stable/drivers/raster/png.html) · [Epic’s dimensions and heights](https://dev.epicgames.com/documentation/unreal-engine/landscape-technical-guide-in-unreal-engine) · [Import and tiled options](https://dev.epicgames.com/documentation/unreal-engine/importing-and-exporting-landscape-heightmaps-in-unreal-engine)

### 3. Prove a join before adding more land

For an **offline seam check**, split the same encoded master into four 1,009 × 1,009 tiles. Each advances 1,008 samples, so both neighbors contain the shared boundary vertex. Use the same height transform everywhere. This POSIX shell example numbers rows from the north.

```sh
for y in 0 1; do
  for x in 0 1; do
    gdal_translate -of PNG -srcwin "$((1008*x))" "$((1008*y))" 1009 1009 wanaka.png "wanaka_x${x}_y${y}.png"
  done
done
```

Compare the decoded elevation samples along each shared edge and at the center corner. To reassemble, discard the first column of the east tiles and the first row of the south tiles, including both on the southeast tile. The result must equal the 2,017² source sample for sample.

**Use the single `wanaka.png` for this Unreal import.** [Legacy World Composition](https://dev.epicgames.com/documentation/unreal-engine/world-composition-user-guide?application_version=4.27) expects shared edges. Epic’s [UE5 tiled image example](https://issues.unrealengine.com/issue/UE-241268) multiplies tile count by file resolution. A reader that packs this way sees 2,018 samples and duplicates the join. That issue concerned a since-resolved weightmap regression, so verify the installed importer’s reported dimensions and sample positions before using a multi-file set. If it concatenates, split without overlap on a compatible extent or use a single raster with World Partition. Keep weightmaps on the identical grid. Reject a silent resize or crop. For example, compare a separate 505² crop with 25 non-overlapping 101² files in a 5 × 5 layout. Start each window at `(101 × column, 101 × row)` from index zero. A concatenating reader should report 505², or 4 × 4 components with 126 quads each.

Follow a stream and a road across a join in both directions. Also inspect normals, materials and vegetation, which can disagree even with exact heights.

**Evidence, 16 December 2026.** With GDAL 3.10.3, two synthetic adjoining 1 m rasters spanning 100–856 m in eighth-metre increments produced a 2,017² UInt16 image. The decoded master matched the resampled test values exactly and all four pairwise tile seams matched. This exercises mosaic, resampling, encoding and splitting on representable values. No real Wānaka pixels or Unreal import were tested here.

## Use AI directly on the terrain

For an actual rough-3D-to-detailed-3D experiment, [Houdini 22’s Neural Terrain Generate](https://www.sidefx.com/docs/houdini/nodes/sop/neuralterraingenerate.html) takes a height field and an optional mask. It runs a learned transformation on elevation values. This is a closer match to the job than feeding a satellite screenshot into an object generator.

1. Feed the same real or hand-sculpted terrain to three branches. Keep one untouched. Try conventional erosion on another. On the third, use Neural Terrain Generate and its **Download Models** option in an approved tool environment. Check model terms and record the exact model used.
2. For the learned branch select **Metamorphic** for strongly peaked ranges above flatter valleys, **Igneous** for rolling forms with exposed rock, or **Sedimentary** for stepped canyon shapes. These names describe visual presets. They do not classify the actual bedrock. Set the height range under Input Min and Input Max. Inspect the clip mask.
3. Protect river outlets, established passes, the settlement bench, road landings and tile joins. Verify mask polarity on a small patch. Compare the change grid against the original heights. For a strict lock, blend only the difference into the original with zero weight inside protected ground and a gradual transition outside.
4. Regenerate drainage and slope maps. Compare a transverse profile, the route grade and identical low-sun renders. Reject new dams, ridges across roads and repeated features. Record how long corrections take relative to the conventional branch. Keep only the useful parts.

For explicit drawn ridges and branching streams, [Interactive Authoring of Terrain using Diffusion Models](https://arches-team.github.io/Interactive-Authoring-of-Terrain-using-Diffusion-Models/) demonstrates combining feature sketches with a selected terrain style. This research example is a separate technique. The Houdini node above accepts a height field and mask.

## Turn the sample into a world of its own

1. **Preserve a relationship.** Extract a high ridge feeding a hanging valley, a steep outflow, a fan and an older settlement terrace. Keep the source as a comparison layer. Redraw the coast and drainage divides. Recombine at ridges, passes and broad plains where elevations and slopes can be reconciled.
2. **Reshape before detailing.** Remove road cuts, dams, modern development and survey steps. Check the area in hillshade from opposite directions. Shortening XY distances tenfold and heights twofold makes slopes five times steeper. Shorten uneventful travel selectively, then measure grades. Leave steps, carts, doors, bridge widths and fields at credible human scale.
3. **Resolve water beyond the crop.** Decide which basins drain to sea, which contain lakes with spillways and which are deliberately enclosed or underground. Route flow across a sufficiently large connected domain. Inspect uphill reaches and artificial pits. Establish channel beds, banks, water surfaces, shallows and flood terraces independently. LiDAR over water is insufficient evidence for depth.
4. **Refine locally.** Use surrounding samples beyond each tile edge for filters, erosion and normals. Crop away this extra border after processing. Size it for the farthest local influence. A local border alone cannot recover a missing upstream watershed. [Houdini HeightField Erode](https://www.sidefx.com/docs/houdini/nodes/sop/heightfield_erode.html) can output sediment, debris, flow and flow direction alongside height. Use them to guide exposed rock, scree and alluvium. Check that the final river still meets its downstream neighbor.
5. **Hand off explicit layers.** Deliver local origin and units, revision, elevation, bed and water profiles, cliffs, cavities, access corridors, biome inputs, exclusions and overrides. Recompute derived masks after changing ground. Retain a plain overhead and approach render for the next agent.

> Compare the two valley revisions using their actual grids and road polylines. List displaced outlets, reversed reaches, grade changes, missing coverage and mismatched boundary samples by coordinate. Render the former and proposed crossing from the same camera. Suggest the smallest terrain edit that restores access while keeping the skyline. Leave the source master untouched.

A hypothetical 400 × 300 km rectangle at one sample per square metre already contains about 120 billion samples, or **480 GB** for one uncompressed float layer. Start regional composition on a much coarser grid. For example, 4,033 vertices at 16 m spacing cover 64.512 km per side. Refine reachable ground by catchment and assemble it using the [continent workflow](continent.md). The storage illustration is independent of any proposed runtime grid or map size.
