//! Prepare disposable tiled Detour meshes with the same pinned raster pipeline
//! as the opening release. See docs/projects/navigation-around-built-structures-tech-design.md.

use super::{Compiled, NavigationMesh, Recast, Runtime, SUCCESS, SpatialError};
use openlegend_simulation::{
    geometry::SpatialBlocker,
    host::{ByteBudget, ByteReservation, ResidentReservation},
    state::{BodyProfile, Bounds, Point},
};
use serde::Deserialize;
use std::sync::Arc;
use wasmi::WasmParams;

mod columns;
use crate::spatial::index::{Entry, Node};
pub(in crate::spatial) use columns::{Columns, Product};

const MAX_TILES: i32 = 1 << 14;
const MAX_CHUNKS_PER_TILE: i32 = 512;
const WALKABLE_AREA: i32 = 63;
const CONTOUR_WALL_EDGES: i32 = 1;
const DETOUR_OWNS_TILE: i32 = 1;

// These are the exact fields handed to the pinned opening-map generator. No
// current runtime definition or request can tune the raster on its own.
#[derive(Clone, Copy, Deserialize)]
#[serde(deny_unknown_fields, rename_all = "camelCase")]
pub(in crate::spatial) struct BuildRecipe {
    cs: f64,
    ch: f64,
    skin: f64,
    tile_size: i32,
    minimum_raster_climb: i32,
    min_region_area: i32,
    merge_region_area: i32,
    max_edge_len: i32,
    max_simplification_error: f32,
    max_verts_per_poly: i32,
    detail_sample_dist: f32,
    detail_sample_max_error: f32,
    chunky_tri_mesh_tris_per_chunk: i32,
    build_bv_tree: bool,
}

impl BuildRecipe {
    fn validate(self) -> Result<Self, SpatialError> {
        if !(0.01..=1.).contains(&self.cs)
            || !(0.01..=1.).contains(&self.ch)
            || !(0. ..=0.1).contains(&self.skin)
            || !(16..=128).contains(&self.tile_size)
            || !(0..=32).contains(&self.minimum_raster_climb)
            || !(0..=128).contains(&self.min_region_area)
            || !(0..=128).contains(&self.merge_region_area)
            || !(0..=256).contains(&self.max_edge_len)
            || !(0. ..=5.).contains(&self.max_simplification_error)
            || !(3..=6).contains(&self.max_verts_per_poly)
            || !(0. ..=64.).contains(&self.detail_sample_dist)
            || !(0. ..=4.).contains(&self.detail_sample_max_error)
            || !(16..=256).contains(&self.chunky_tri_mesh_tris_per_chunk)
        {
            return Err(SpatialError::InvalidMap);
        }
        Ok(self)
    }
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(in crate::spatial) struct BuildGrid {
    first: [i32; 2],
    end: [i32; 2],
    floor: f32,
}

pub(in crate::spatial) struct NavigationGenerator {
    grid: BuildGrid,
    compiled: Arc<Compiled>,
    data: Vec<u8>,
    vertices: usize,
    index: Node,
    products: columns::Products,
    min: [f32; 3],
    max: [f32; 3],
    recipe: BuildRecipe,
    _storage: ResidentReservation,
}

impl Recast {
    pub(in crate::spatial) fn install_generator(
        &mut self,
        data: Vec<u8>,
        vertices: usize,
        triangles: usize,
        recipe: BuildRecipe,
        grid: BuildGrid,
        budget: &ByteBudget,
    ) -> Result<(), SpatialError> {
        let vertex_bytes = word_bytes(vertices)?;
        let triangle_bytes = word_bytes(triangles)?;
        if vertices == 0
            || triangles == 0
            || data.len()
                != vertex_bytes
                    .checked_add(triangle_bytes)
                    .ok_or(SpatialError::Capacity)?
        {
            return Err(SpatialError::InvalidMap);
        }
        let (positions, indices) = data.split_at(vertex_bytes);
        let mut min = [f32::INFINITY; 3];
        let mut max = [f32::NEG_INFINITY; 3];
        // The release generator computes its bounds over referenced vertices.
        for word in indices.chunks_exact(4) {
            let index = u32::from_le_bytes(word.try_into().expect("word")) as usize;
            if index >= vertices {
                return Err(SpatialError::InvalidMap);
            }
            for axis in 0..3 {
                let at = index * 12 + axis * 4;
                let value = f32::from_le_bytes(positions[at..at + 4].try_into().expect("word"));
                if !value.is_finite() {
                    return Err(SpatialError::InvalidMap);
                }
                min[axis] = min[axis].min(value);
                max[axis] = max[axis].max(value);
            }
        }
        let recipe = recipe.validate()?;
        let width = recipe.cs * f64::from(recipe.tile_size);
        if grid.floor != min[1]
            || (max[1] - grid.floor) / recipe.ch as f32 > 8191.
            || [0, 2].into_iter().enumerate().any(|(i, axis)| {
                grid.first[i] != (f64::from(min[axis]).min(0.) / width).floor() as i32
                    || grid.end[i] != (f64::from(max[axis]).max(0.) / width).ceil() as i32
            })
        {
            return Err(SpatialError::InvalidMap);
        }
        // Derive the contributor index from the exact admitted release. Its
        // stable IDs are triangle ordinals, independent of tree traversal.
        let index_bytes = triangles
            .checked_mul(2 * (size_of::<Node>() + size_of::<Entry>()))
            .ok_or(SpatialError::Capacity)?;
        let storage = budget.resident().reserve(
            data.capacity()
                .checked_add(index_bytes)
                .ok_or(SpatialError::Capacity)?,
        )?;
        let _scratch = budget.reserve(index_bytes)?;
        let index = Node::build(
            indices
                .chunks_exact(12)
                .enumerate()
                .map(|(id, tri)| {
                    let bounds = crate::spatial::extent(tri.chunks_exact(4).map(|index| {
                        let at = u32::from_le_bytes(index.try_into().expect("index")) as usize * 12;
                        let coord = |i: usize| {
                            f32::from_le_bytes(
                                positions[at + i..at + i + 4]
                                    .try_into()
                                    .expect("coordinate"),
                            ) as f64
                        };
                        Point {
                            x: coord(0),
                            y: coord(4),
                            z: coord(8),
                        }
                    }));
                    Entry { id, bounds }
                })
                .collect(),
        )
        .ok_or(SpatialError::InvalidMap)?;
        self.generator = Some(Arc::new(NavigationGenerator {
            compiled: Arc::clone(&self.runtime._module),
            _storage: storage,
            index,
            products: columns::Products::default(),
            recipe,
            grid,
            data,
            vertices,
            min,
            max,
        }));
        Ok(())
    }
}

impl NavigationGenerator {
    /// Bake one numerical travel profile from the public release and the
    /// caller's canonical, permitted blockers. Keep this synchronous work
    /// on the detached compute pool. Closing the returned query store
    /// releases its whole linear-memory allocation.
    pub(in crate::spatial) fn build<'a>(
        &self,
        body: &BodyProfile,
        blockers: impl IntoIterator<Item = &'a SpatialBlocker>,
        budget: &ByteBudget,
        build_limit: usize,
        mut cancelled: impl FnMut() -> bool,
    ) -> Result<Recast, SpatialError> {
        let mut overlay = TriangleOverlay::new(self, budget, build_limit)?;
        for blocker in blockers {
            if cancelled() {
                return Err(SpatialError::NavigationUnavailable);
            }
            overlay.append(blocker)?;
        }
        let config = RasterConfig::new(self, &overlay, body)?;
        // Subtract only simultaneous allocations owned by this request.
        // A competing job's temporary hold is handled by budget admission.
        let scratch = build_limit - overlay.scratch.bytes();
        let mut store = Runtime::instantiate(self.compiled.clone(), budget, Some(scratch))?;
        let mesh = config.build(&mut store, self, &overlay, &mut cancelled)?;
        // Export first, then dispose of the build heap. Guest malloc/free on
        // its own cannot reclaim Wasm's retained linear-memory high-water.
        let exporter = store.pointer("tt", ())?;
        let export = store.pointer("ut", (exporter, mesh, 0_i32))?;
        let len: i32 = store.call("qt", export)?;
        let len = usize::try_from(len)
            .ok()
            .filter(|size| *size != 0)
            .ok_or(SpatialError::NavigationUnavailable)?;
        if len > scratch {
            return Err(SpatialError::NavigationUnavailable);
        }
        let _output = budget.reserve(len)?;
        let ptr = store.pointer("ot", export)?;
        let bytes = store.read(ptr, len)?.to_vec();
        drop(store);
        drop(overlay);
        if cancelled() {
            return Err(SpatialError::NavigationUnavailable);
        }
        let query = Runtime::instantiate(self.compiled.clone(), budget, Some(build_limit - len))?;
        Recast::load(
            query,
            &[NavigationMesh {
                body,
                bytes: &bytes,
            }],
        )
    }
}

fn word_bytes(records: usize) -> Result<usize, SpatialError> {
    records.checked_mul(12).ok_or(SpatialError::Capacity)
}

struct TriangleOverlay {
    vertices: Vec<u8>,
    indices: Vec<u8>,
    base_vertices: usize,
    ymin: f32,
    ymax: f32,
    scratch: ByteReservation,
    limit: usize,
}

impl TriangleOverlay {
    fn new(
        source: &NavigationGenerator,
        budget: &ByteBudget,
        limit: usize,
    ) -> Result<Self, SpatialError> {
        Ok(Self {
            limit,
            vertices: Vec::new(),
            indices: Vec::new(),
            base_vertices: source.vertices,
            ymin: source.min[1],
            ymax: source.max[1],
            scratch: budget.reserve(0)?,
        })
    }

    fn append(&mut self, blocker: &SpatialBlocker) -> Result<(), SpatialError> {
        if !blocker.movement {
            return Ok(());
        }
        if let Some(panel) = &blocker.panel {
            let prism = panel.prism().ok_or(SpatialError::InvalidMap)?;
            self.panel(prism.vertices)?;
        } else if let Some(boxes) = &blocker.boxes {
            for bounds in boxes {
                self.bounded_box(bounds)?;
            }
        } else {
            self.bounded_box(&blocker.bounds)?;
        }
        Ok(())
    }

    fn panel(&mut self, vertices: [Point; 8]) -> Result<(), SpatialError> {
        // Same face winding as the public finite panel triangle source.
        let triangles = [
            [0, 2, 1],
            [0, 3, 2],
            [4, 6, 5],
            [4, 7, 6],
            [0, 4, 5],
            [0, 5, 1],
            [1, 5, 6],
            [1, 6, 2],
            [2, 6, 7],
            [2, 7, 3],
            [3, 7, 4],
            [3, 4, 0],
        ];
        self.piece(vertices, triangles)
    }

    fn bounded_box(&mut self, bounds: &Bounds) -> Result<(), SpatialError> {
        let Bounds { min, max } = bounds;
        let point = |x, y, z| Point { x, y, z };
        let vertices = [
            point(min.x, max.y, min.z),
            point(min.x, max.y, max.z),
            point(max.x, max.y, max.z),
            point(max.x, max.y, min.z),
            point(min.x, min.y, min.z),
            point(min.x, min.y, max.z),
            point(max.x, min.y, max.z),
            point(max.x, min.y, min.z),
        ];
        let triangles = [
            [3, 2, 1],
            [3, 1, 0],
            [7, 6, 5],
            [7, 5, 4],
            [4, 5, 1],
            [4, 1, 0],
            [3, 2, 6],
            [3, 6, 7],
            [0, 3, 7],
            [0, 7, 4],
            [5, 6, 2],
            [5, 2, 1],
        ];
        self.piece(vertices, triangles)
    }

    fn piece(&mut self, vertices: [Point; 8], indices: [[u32; 3]; 12]) -> Result<(), SpatialError> {
        let start = self
            .base_vertices
            .checked_add(self.vertices.len() / 12)
            .and_then(|count| u32::try_from(count).ok())
            .ok_or(SpatialError::NavigationUnavailable)?;
        let desired = |buf: &Vec<u8>, extra| {
            let required = buf
                .len()
                .checked_add(extra)
                .ok_or(SpatialError::NavigationUnavailable)?;
            Ok::<_, SpatialError>(if required > buf.capacity() {
                required.max(buf.capacity().saturating_mul(2))
            } else {
                buf.capacity()
            })
        };
        let new_vertices = desired(&self.vertices, 8 * 12)?;
        let new_indices = desired(&self.indices, 12 * 12)?;
        let required = new_vertices
            .checked_add(new_indices)
            .filter(|&bytes| bytes <= self.limit)
            .ok_or(SpatialError::NavigationUnavailable)?;
        self.scratch.resize(required)?;
        self.vertices
            .try_reserve_exact(new_vertices - self.vertices.len())
            .map_err(|_| SpatialError::Capacity)?;
        self.indices
            .try_reserve_exact(new_indices - self.indices.len())
            .map_err(|_| SpatialError::Capacity)?;
        let allocated = self.vertices.capacity() + self.indices.capacity();
        if allocated > self.limit {
            return Err(SpatialError::NavigationUnavailable);
        }
        self.scratch.resize(allocated)?;
        for p in vertices {
            let [x, y, z] = [p.x as f32, p.y as f32, p.z as f32];
            if ![x, y, z].into_iter().all(f32::is_finite) {
                return Err(SpatialError::InvalidMap);
            }
            self.ymin = self.ymin.min(y);
            self.ymax = self.ymax.max(y);
            for value in [x, y, z] {
                self.vertices.extend_from_slice(&value.to_le_bytes());
            }
        }
        for index in indices.into_iter().flatten() {
            let value = start
                .checked_add(index)
                .ok_or(SpatialError::NavigationUnavailable)?;
            self.indices.extend_from_slice(&value.to_le_bytes());
        }
        Ok(())
    }
}

struct RasterConfig {
    recipe: BuildRecipe,
    min: [f32; 3],
    ymax: f32,
    width: i32,
    depth: i32,
    radius: i32,
    height: i32,
    slope_angle: f32,
    climb: i32,
}

impl RasterConfig {
    fn new(
        source: &NavigationGenerator,
        overlay: &TriangleOverlay,
        body: &BodyProfile,
    ) -> Result<Self, SpatialError> {
        let recipe = source.recipe;
        // Match rcCalcGridSize's float arithmetic. The JS stage then rounds
        // the number of tiles up, and tiles have the same border on all sides.
        let tile_count = |axis: usize| {
            let cells = ((source.max[axis] - source.min[axis]) / recipe.cs as f32 + 0.5) as i32;
            cells
                .checked_add(recipe.tile_size - 1)
                .map(|n| n / recipe.tile_size)
        };
        let width = tile_count(0).ok_or(SpatialError::NavigationUnavailable)?;
        let depth = tile_count(2).ok_or(SpatialError::NavigationUnavailable)?;
        let radius = ((body.radius + recipe.skin) / recipe.cs).ceil() as i32;
        let height = ((body.height + 2. * recipe.skin) / recipe.ch).ceil() as i32;
        let climb = recipe
            .minimum_raster_climb
            .max((body.max_slope * recipe.cs / recipe.ch).ceil() as i32);
        // RC_SPAN_MAX_HEIGHT is 8191. Refuse to clip new elevated pieces.
        if width < 1
            || depth < 1
            || width.checked_mul(depth).is_none_or(|n| n > MAX_TILES)
            || !(0..=128).contains(&radius)
            || !(1..=255).contains(&height)
            || !(0..=255).contains(&climb)
            || (overlay.ymax - overlay.ymin) / recipe.ch as f32 > 8191.
        {
            return Err(SpatialError::NavigationUnavailable);
        }
        let mut min = source.min;
        min[1] = overlay.ymin;
        Ok(Self {
            recipe,
            min,
            ymax: overlay.ymax,
            width,
            depth,
            radius,
            height,
            climb,
            slope_angle: (body.max_slope.atan() * 180. / std::f64::consts::PI) as f32,
        })
    }

    fn build(
        &self,
        rt: &mut Runtime,
        source: &NavigationGenerator,
        overlay: &TriangleOverlay,
        cancelled: &mut impl FnMut() -> bool,
    ) -> Result<i32, SpatialError> {
        let nav = rt.pointer("Qi", ())?; // NavMesh
        let params = rt.pointer("Qd", ())?; // dtNavMeshParams
        for (axis, value) in self.min.into_iter().enumerate() {
            rt.call::<_, ()>("Sd", (params, axis as i32, value))?;
        }
        let tile_size = (self.recipe.tile_size as f64 * self.recipe.cs) as f32;
        rt.call::<_, ()>("Ud", (params, tile_size))?;
        rt.call::<_, ()>("Wd", (params, tile_size))?;
        let max_tiles = ((self.width * self.depth) as u32).next_power_of_two();
        rt.call::<_, ()>("Yd", (params, max_tiles as i32))?;
        rt.call::<_, ()>("_d", (params, (1 << 22) / max_tiles as i32))?;
        ensure(rt, "Ti", (nav, params))?;
        rt.call::<_, ()>("$d", params)?;

        let (positions, indices) = source.data.split_at(word_bytes(source.vertices)?);
        let input = BuildInput::upload(
            rt,
            positions,
            indices,
            &overlay.vertices,
            &overlay.indices,
            self.recipe.chunky_tri_mesh_tris_per_chunk,
        )?;
        let tile = TileBuilder::new(rt, nav, self.recipe)?;
        for z in 0..self.depth {
            for x in 0..self.width {
                if cancelled() {
                    return Err(SpatialError::NavigationUnavailable);
                }
                tile.build(rt, &input, self, x, z, None)?;
            }
        }
        Ok(nav)
    }
}

fn ensure(rt: &mut Runtime, function: &str, args: impl WasmParams) -> Result<(), SpatialError> {
    let success: i32 = rt.call(function, args)?;
    if success != 0 {
        Ok(())
    } else if rt.store.data().denied {
        Err(SpatialError::Capacity)
    } else {
        Err(SpatialError::NavigationUnavailable)
    }
}

struct BuildInput {
    positions: i32,
    indices: i32,
    index_words: i32,
    chunks: i32,
    chunk_access: i32,
}

impl BuildInput {
    fn upload(
        rt: &mut Runtime,
        base_positions: &[u8],
        base_indices: &[u8],
        vertices: &[u8],
        triangles: &[u8],
        triangles_per_chunk: i32,
    ) -> Result<Self, SpatialError> {
        let positions = Self::array(rt, ["Ps", "Qs", "Vs"], base_positions, vertices)?;
        let indices = Self::array(rt, ["Nr", "Or", "Tr"], base_indices, triangles)?;
        let triangle_count = (base_indices.len() / 12)
            .checked_add(triangles.len() / 12)
            .and_then(|n| i32::try_from(n).ok())
            .ok_or(SpatialError::NavigationUnavailable)?;
        let chunks = rt.pointer("_q", ())?;
        let chunk_access = rt.pointer("kr", ())?;
        ensure(
            rt,
            "lr",
            (
                chunk_access,
                positions,
                indices,
                triangle_count,
                triangles_per_chunk,
                chunks,
            ),
        )?;
        let index_words = triangle_count
            .checked_mul(3)
            .ok_or(SpatialError::NavigationUnavailable)?;
        Ok(Self {
            positions,
            indices,
            index_words,
            chunks,
            chunk_access,
        })
    }

    fn array(
        rt: &mut Runtime,
        [construct, resize, pointer]: [&str; 3],
        base: &[u8],
        overlay: &[u8],
    ) -> Result<i32, SpatialError> {
        let len = base
            .len()
            .checked_add(overlay.len())
            .ok_or(SpatialError::NavigationUnavailable)?;
        // Guest array resize multiplies its signed word count by four.
        if len > i32::MAX as usize {
            return Err(SpatialError::NavigationUnavailable);
        }
        let words = i32::try_from(len / 4).map_err(|_| SpatialError::NavigationUnavailable)?;
        let array = rt.pointer(construct, ())?;
        rt.call::<_, ()>(resize, (array, words))?;
        let at = rt.pointer(pointer, array)? as usize;
        rt.memory
            .write(&mut rt.store, at, base)
            .map_err(|_| SpatialError::InvalidQuery)?;
        rt.memory
            .write(&mut rt.store, at + base.len(), overlay)
            .map_err(|_| SpatialError::InvalidQuery)?;
        Ok(array)
    }
}

struct TileBuilder {
    nav: i32,
    recast: i32,
    context: i32,
    min: i32,
    max: i32,
    areas: i32,
    chunk_ids: i32,
    tile_ref: i32,
    detour: i32,
}

impl TileBuilder {
    fn new(rt: &mut Runtime, nav: i32, recipe: BuildRecipe) -> Result<Self, SpatialError> {
        let recast = rt.pointer("Jo", ())?;
        let context = rt.pointer("s", ())?; // Plain rcContext requires no JS callbacks.
        rt.call::<_, ()>("t", (context, 0_i32))?;
        rt.call::<_, ()>("w", (context, 0_i32))?;
        let tile = TileBuilder {
            nav,
            recast,
            context,
            min: rt.pointer("k", 12_i32)?,
            max: rt.pointer("k", 12_i32)?,
            areas: rt.pointer("ns", ())?,
            chunk_ids: rt.pointer("Nr", ())?,
            tile_ref: rt.pointer("xr", ())?,
            detour: rt.pointer("$p", ())?,
        };
        rt.call::<_, ()>("Or", (tile.chunk_ids, MAX_CHUNKS_PER_TILE))?;
        rt.call::<_, ()>("os", (tile.areas, recipe.chunky_tri_mesh_tris_per_chunk))?;

        Ok(tile)
    }

    fn build(
        &self,
        rt: &mut Runtime,
        input: &BuildInput,
        cfg: &RasterConfig,
        x: i32,
        z: i32,
        collect: Option<&mut Vec<Vec<Point>>>,
    ) -> Result<(), SpatialError> {
        let r = cfg.recipe;
        let cs = r.cs as f32;
        let ch = r.ch as f32;
        let border = cfg.radius + 3;
        let width = r.tile_size + 2 * border;
        // The JS generator reads the f32 recipe fields into JS numbers
        // before computing its tile bounds, then passes f32 back to Wasm.
        let reach = |axis: usize, i: i32, shift: i32| {
            (f64::from(cfg.min[axis]) + f64::from(i * r.tile_size + shift) * f64::from(cs)) as f32
        };
        let xmin = reach(0, x, -border);
        let xmax = reach(0, x + 1, border);
        let zmin = reach(2, z, -border);
        let zmax = reach(2, z + 1, border);
        let put = |rt: &mut Runtime, at: i32, values: [f32; 3]| {
            let mut bytes = [0; 12];
            for (value, word) in values.into_iter().zip(bytes.chunks_exact_mut(4)) {
                word.copy_from_slice(&value.to_le_bytes());
            }
            rt.memory
                .write(&mut rt.store, at as usize, &bytes)
                .map_err(|_| SpatialError::InvalidQuery)
        };
        // Chunk query expects X,Z; heightfield creation expects X,Y,Z.
        put(rt, self.min, [xmin, zmin, 0.])?;
        put(rt, self.max, [xmax, zmax, 0.])?;
        let chunks: i32 = rt.call(
            "mr",
            (
                input.chunk_access,
                input.chunks,
                self.min,
                self.max,
                self.chunk_ids,
                MAX_CHUNKS_PER_TILE,
            ),
        )?;
        if chunks == 0 {
            return Ok(());
        }
        // A saturated contributor list is ambiguous. Never install that tile
        // as if it proved absence of a wall or a route.
        if !(1..MAX_CHUNKS_PER_TILE).contains(&chunks) {
            return Err(SpatialError::NavigationUnavailable);
        }
        put(rt, self.min, [xmin, cfg.min[1], zmin])?;
        put(rt, self.max, [xmax, cfg.ymax, zmax])?;
        let recast = self.recast;
        let ctx = self.context;
        let height = rt.pointer("rp", recast)?;
        ensure(
            rt,
            "Mo",
            (
                recast, ctx, height, width, width, self.min, self.max, cs, ch,
            ),
        )?;
        let area_bytes = rt.pointer("ts", self.areas)? as usize;
        for index in 0..chunks {
            let id: i32 = rt.call("Rr", (self.chunk_ids, index))?;
            let node = rt.pointer("$q", (input.chunks, id))?;
            let count: i32 = rt.call("Xq", node)?;
            if !(1..=r.chunky_tri_mesh_tris_per_chunk).contains(&count) {
                return Err(SpatialError::InvalidQuery);
            }
            let tris = rt.pointer("nr", (input.chunk_access, input.chunks, id))?;
            // Recast sets walkable flags but leaves other bytes untouched.
            // The array is reused, so zero the active prefix for each chunk.
            rt.memory
                .write(&mut rt.store, area_bytes, &[0; 256][..count as usize])
                .map_err(|_| SpatialError::InvalidQuery)?;
            rt.call::<_, ()>(
                "No",
                (
                    recast,
                    ctx,
                    cfg.slope_angle,
                    input.positions,
                    input.index_words,
                    tris,
                    count,
                    self.areas,
                ),
            )?;
            ensure(
                rt,
                "Po",
                (
                    recast,
                    ctx,
                    input.positions,
                    input.index_words,
                    tris,
                    self.areas,
                    count,
                    height,
                    cfg.climb,
                ),
            )?;
            rt.call::<_, ()>("_r", tris)?;
        }
        rt.call::<_, ()>("Qo", (recast, ctx, cfg.climb, height))?;
        rt.call::<_, ()>("Ro", (recast, ctx, cfg.height, cfg.climb, height))?;
        rt.call::<_, ()>("So", (recast, ctx, cfg.height, height))?;
        let compact = rt.pointer("tp", recast)?;
        ensure(
            rt,
            "Uo",
            (recast, ctx, cfg.height, cfg.climb, height, compact),
        )?;
        rt.call::<_, ()>("sp", (recast, height))?;
        ensure(rt, "Vo", (recast, ctx, cfg.radius, compact))?;
        ensure(rt, "_o", (recast, ctx, compact))?;
        ensure(
            rt,
            "$o",
            (
                recast,
                ctx,
                compact,
                border,
                r.min_region_area * r.min_region_area,
                r.merge_region_area * r.merge_region_area,
            ),
        )?;
        let contours = rt.pointer("xp", recast)?;
        ensure(
            rt,
            "ip",
            (
                recast,
                ctx,
                compact,
                r.max_simplification_error,
                r.max_edge_len,
                contours,
                CONTOUR_WALL_EDGES,
            ),
        )?;
        let polys = rt.pointer("zp", recast)?;
        ensure(
            rt,
            "jp",
            (recast, ctx, contours, r.max_verts_per_poly, polys),
        )?;
        let n: i32 = rt.call("zh", polys)?;
        if n < 0 {
            return Err(SpatialError::InvalidQuery);
        }
        if let Some(out) = collect {
            columns::extract(rt, cfg, x, z, polys, n, out)?;
        } else if n > 0 {
            let detail = rt.pointer("Bp", recast)?;
            let sample = if r.detail_sample_dist < 0.9 {
                0.
            } else {
                cs * r.detail_sample_dist
            };
            ensure(
                rt,
                "lp",
                (
                    recast,
                    ctx,
                    polys,
                    compact,
                    sample,
                    ch * r.detail_sample_max_error,
                    detail,
                ),
            )?;
            self.attach(rt, cfg, polys, detail, n, x, z)?;
            rt.call::<_, ()>("Cp", (recast, detail))?;
        }
        rt.call::<_, ()>("Ap", (recast, polys))?;
        rt.call::<_, ()>("yp", (recast, contours))?;
        rt.call::<_, ()>("up", (recast, compact))?;
        Ok(())
    }

    fn attach(
        &self,
        rt: &mut Runtime,
        cfg: &RasterConfig,
        polys: i32,
        detail: i32,
        n: i32,
        x: i32,
        z: i32,
    ) -> Result<(), SpatialError> {
        for polygon in 0..n {
            let area: i32 = rt.call("vh", (polys, polygon))?;
            if area == WALKABLE_AREA {
                rt.call::<_, ()>("wh", (polys, polygon, 0_i32))?;
            }
            if area == 0 || area == WALKABLE_AREA {
                rt.call::<_, ()>("uh", (polys, polygon, 1_i32))?;
            }
        }
        let params = rt.pointer("Rc", ())?;
        rt.call::<_, ()>("aq", (self.detour, params, polys))?;
        rt.call::<_, ()>("bq", (self.detour, params, detail))?;
        let cs = cfg.recipe.cs as f32;
        let ch = cfg.recipe.ch as f32;
        rt.call::<_, ()>("Cd", (params, cfg.height as f32 * ch))?;
        rt.call::<_, ()>("Ed", (params, cfg.radius as f32 * cs))?;
        rt.call::<_, ()>("Gd", (params, cfg.climb as f32 * ch))?;
        rt.call::<_, ()>("Id", (params, cs))?;
        rt.call::<_, ()>("Kd", (params, ch))?;
        rt.call::<_, ()>("Md", (params, i32::from(cfg.recipe.build_bv_tree)))?;
        rt.call::<_, ()>("sd", (params, x))?;
        rt.call::<_, ()>("ud", (params, z))?;
        let result = rt.pointer("dq", (self.detour, params))?;
        ensure(rt, "Wp", result)?;
        let data = rt.pointer("Yp", result)?;
        let status: i32 = rt.call(
            "Ui",
            (self.nav, data, DETOUR_OWNS_TILE, 0_i32, self.tile_ref),
        )?;
        let reference: i32 = rt.call("yr", self.tile_ref)?;
        if status & SUCCESS == 0 || reference == 0 {
            return Err(SpatialError::NavigationUnavailable);
        }
        // Ownership of bytes passed to the navmesh. The wrapper borrows
        // that storage after the successful add, so do not free its bytes.
        rt.call::<_, ()>("zs", (data, 1_i32))?;
        rt.call::<_, ()>("As", data)?;
        rt.call::<_, ()>("_p", result)?;
        rt.call::<_, ()>("Nd", params)?;
        Ok(())
    }
}
