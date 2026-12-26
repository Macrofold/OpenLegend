//! Character routing reads one immutable column at a time. The release owns
//! the grid and opening triangles. Only nearby remembered additions and walls
//! contribute to this column's key: patches end where the price of walking changes.
//! A different account never swaps geometry under a reader.
use super::*;
use crate::spatial::{
    NavigationBuild, SpatialProvider, overlaps,
    tiles::{self, Patch},
};
use std::{
    collections::BTreeMap,
    sync::{
        Mutex, MutexGuard, TryLockError,
        atomic::{AtomicUsize, Ordering},
    },
    time::Duration,
};

#[derive(Default)]
pub(super) struct Products {
    cache: Mutex<Cache>,
    cold: Mutex<()>,
    /// Searches someone is waiting on that need the cold builder now.
    waiting: AtomicUsize,
}

impl Products {
    /// Take the one cold builder. Background work leaves at once when it is
    /// taken. A player's order waits its turn: every build or removal starts a
    /// warmup, and refusing the next order for that would end their row of work.
    /// Background holders see the wait between columns and give the builder back.
    /// Another player's search keeps it until that search ends or runs out of
    /// time, so two such searches can hold both compute workers for that long.
    fn builder(
        &self,
        build: NavigationBuild<'_>,
        cancelled: &mut impl FnMut() -> bool,
    ) -> Result<MutexGuard<'_, ()>, SpatialError> {
        struct Wait<'a>(&'a AtomicUsize);
        impl Drop for Wait<'_> {
            fn drop(&mut self) {
                self.0.fetch_sub(1, Ordering::AcqRel);
            }
        }
        let mut wait = None;
        loop {
            match self.cold.try_lock() {
                Ok(guard) => return Ok(guard),
                Err(TryLockError::Poisoned(_)) => return Err(SpatialError::NavigationUnavailable),
                Err(TryLockError::WouldBlock) => {}
            }
            if !matches!(build, NavigationBuild::OnDemand) || cancelled() {
                return Err(SpatialError::NavigationBusy);
            }
            wait.get_or_insert_with(|| {
                self.waiting.fetch_add(1, Ordering::AcqRel);
                Wait(&self.waiting)
            });
            std::thread::sleep(Duration::from_millis(1));
        }
    }

    fn is_wanted(&self) -> bool {
        self.waiting.load(Ordering::Acquire) > 0
    }
}

pub(in crate::spatial) struct Product {
    pub(in crate::spatial) patches: Vec<Patch>,
    vertices: Vec<u8>,
    indices: Vec<u8>,
    slowed: Vec<[i64; 2]>,
    bytes: usize,
    _storage: ResidentReservation,
}

type Slot = ([u64; 3], [i32; 2]);

/// Look up only the versions of this profile and column. Recency affects
/// eviction alone, never route order or which geometry a reader receives.
#[derive(Default)]
struct Cache {
    versions: BTreeMap<(Slot, u64), Arc<Product>>,
    recency: BTreeMap<u64, Slot>,
    clock: u64,
    bytes: usize,
}

impl Cache {
    fn get(
        &mut self,
        slot: Slot,
        overlay: &TriangleOverlay,
        slowed: &[[i64; 2]],
    ) -> Option<Arc<Product>> {
        let (&(_, stamp), _) = self
            .versions
            .range((slot, 0)..=(slot, u64::MAX))
            .find(|(_, p)| {
                p.vertices == overlay.vertices && p.indices == overlay.indices && p.slowed == slowed
            })?;
        let product = self.remove(slot, stamp);
        self.insert(slot, product.clone());
        Some(product)
    }

    fn insert(&mut self, slot: Slot, product: Arc<Product>) {
        self.clock += 1;
        self.bytes += product.bytes;
        self.recency.insert(self.clock, slot);
        self.versions.insert((slot, self.clock), product);
    }

    fn remove(&mut self, slot: Slot, stamp: u64) -> Arc<Product> {
        self.recency.remove(&stamp);
        let product = self.versions.remove(&(slot, stamp)).expect("cached column");
        self.bytes -= product.bytes;
        product
    }

    fn evict_idle(&mut self) -> bool {
        let Some((&stamp, &slot)) = self
            .recency
            .iter()
            .find(|&(&stamp, &slot)| Arc::strong_count(&self.versions[&(slot, stamp)]) == 1)
        else {
            return false;
        };
        self.remove(slot, stamp);
        true
    }
}

struct Scratch<'a> {
    runtime: Runtime,
    tile: TileBuilder,
    _builder: MutexGuard<'a, ()>,
}

pub(in crate::spatial) struct Columns<'a> {
    source: &'a NavigationGenerator,
    config: RasterConfig,
    profile: super::super::BodyKey,
    budget: &'a ByteBudget,
    limit: usize,
    scratch: Option<Scratch<'a>>,
    build: NavigationBuild<'a>,
}

impl NavigationGenerator {
    /// Reconsider only previously requested profiles and columns on an
    /// idle worker. The same local key recognizes unchanged contributors,
    /// including a removal that restores an earlier version. A superseding
    /// edit or urgent ticket preempts the batch between columns.
    pub(in crate::spatial) fn warm(
        &self,
        provider: &SpatialProvider,
        budget: &ByteBudget,
        mut cancelled: impl FnMut() -> bool,
    ) -> Result<(), SpatialError> {
        let cache = self
            .products
            .cache
            .lock()
            .map_err(|_| SpatialError::NavigationUnavailable)?;
        let _funding = budget.reserve(cache.versions.len() * size_of::<Slot>())?;
        let mut work = cache
            .versions
            .keys()
            .map(|(slot, _)| *slot)
            .collect::<Vec<_>>();
        drop(cache);
        work.dedup();
        // The caller's own signal stops the batch, so this one is never raised.
        let interrupt = tokio_util::sync::CancellationToken::new();
        for group in work.chunk_by(|a, b| a.0 == b.0) {
            let [radius, height, max_slope] = group[0].0.map(f64::from_bits);
            let body = BodyProfile {
                id: String::new(),
                radius,
                height,
                max_slope,
                eye_height: 0.,
                ear_height: 0.,
                interaction_height: 0.,
            };
            let mut columns =
                self.columns(&body, budget, budget.limit(), NavigationBuild::Background(&interrupt))?;
            for &(_, column) in group {
                if cancelled() {
                    return Ok(());
                }
                columns.get(provider, column, &mut cancelled)?;
            }
        }
        Ok(())
    }

    pub(in crate::spatial) fn columns<'a>(
        &'a self,
        body: &BodyProfile,
        budget: &'a ByteBudget,
        limit: usize,
        build: NavigationBuild<'a>,
    ) -> Result<Columns<'a>, SpatialError> {
        let mut config =
            RasterConfig::new(self, &TriangleOverlay::new(self, budget, limit)?, body)?;
        // Reserve all available vertical span above the lowest opening floor.
        // Edits in another column cannot move the quantization origin.
        config.ymax = config.min[1] + config.recipe.ch as f32 * 8191.;
        // Plot coordinates start at the map origin. Include negative margins
        // from authored scenery without shifting any interior boundary.
        let size = config.recipe.cs * config.recipe.tile_size as f64;
        for (i, axis) in [0, 2].into_iter().enumerate() {
            config.min[axis] = (f64::from(self.grid.first[i]) * size) as f32;
        }
        config.width = self.grid.end[0]
            .checked_sub(self.grid.first[0])
            .ok_or(SpatialError::InvalidMap)?;
        config.depth = self.grid.end[1]
            .checked_sub(self.grid.first[1])
            .ok_or(SpatialError::InvalidMap)?;
        if config
            .width
            .checked_mul(config.depth)
            .is_none_or(|n| !(1..=MAX_TILES).contains(&n))
        {
            return Err(SpatialError::NavigationUnavailable);
        }
        Ok(Columns {
            source: self,
            config,
            budget,
            limit,
            profile: body.into(),
            scratch: None,
            build,
        })
    }
}

impl<'a> Columns<'a> {
    pub(in crate::spatial) fn address(&self, p: Point) -> [i32; 2] {
        let cfg = &self.config;
        let width = cfg.recipe.cs * cfg.recipe.tile_size as f64;
        let tile = |axis: usize, value: f64, n: i32| {
            (((value - cfg.min[axis] as f64) / width).floor() as i32).clamp(0, n - 1)
        };
        [tile(0, p.x, cfg.width), tile(2, p.z, cfg.depth)]
    }

    /// Lower bound on travel through this column, without building it.
    /// On each axis a path must cover the endpoint difference, plus a
    /// round trip to the nearer edge if both ends lie on the same side.
    /// Expand by the portal overlap tolerance and ignore height changes.
    pub(in crate::spatial) fn distance_via(&self, [x, z]: [i32; 2], a: Point, b: Point) -> f64 {
        let cfg = &self.config;
        let width = cfg.recipe.cs * cfg.recipe.tile_size as f64;
        let span = |axis: usize, tile: i32, u: f64, v: f64| {
            let start = cfg.min[axis] as f64 + width * tile as f64;
            let margin = crate::spatial::walking::SUPPORT;
            let extra = (start - margin - u.max(v)).max(u.min(v) - (start + width + margin));
            (u - v).abs() + 2. * extra.max(0.)
        };
        crate::spatial::length(Point {
            x: span(0, x, a.x, b.x),
            y: 0.,
            z: span(2, z, a.z, b.z),
        })
    }

    pub(in crate::spatial) fn neighbors(
        &self,
        [x, z]: [i32; 2],
        bounds: &Bounds,
    ) -> impl Iterator<Item = [i32; 2]> + use<> {
        let cfg = &self.config;
        let width = cfg.recipe.cs * cfg.recipe.tile_size as f64;
        let x0 = cfg.min[0] as f64 + width * x as f64;
        let z0 = cfg.min[2] as f64 + width * z as f64;
        let eps = crate::spatial::EPS;
        [
            Some([x, z]),
            (x > 0 && bounds.min.x <= x0 + eps).then_some([x - 1, z]),
            (z > 0 && bounds.min.z <= z0 + eps).then_some([x, z - 1]),
            (x + 1 < cfg.width && bounds.max.x >= x0 + width - eps).then_some([x + 1, z]),
            (z + 1 < cfg.depth && bounds.max.z >= z0 + width - eps).then_some([x, z + 1]),
        ]
        .into_iter()
        .flatten()
    }

    /// Cold columns share one bounded guest heap for this search. Releasing
    /// the last search-local pin leaves only evictable, immutable Rust data.
    pub(in crate::spatial) fn get(
        &mut self,
        provider: &SpatialProvider,
        column: [i32; 2],
        cancelled: &mut impl FnMut() -> bool,
    ) -> Result<Arc<Product>, SpatialError> {
        let [x, z] = column;
        let cfg = &self.config;
        let r = cfg.recipe;
        let corner = |x: i32, z: i32, shift: i32, y: f64| Point {
            x: cfg.min[0] as f64 + (x * r.tile_size + shift) as f64 * r.cs,
            y,
            z: cfg.min[2] as f64 + (z * r.tile_size + shift) as f64 * r.cs,
        };
        let border = cfg.radius + 3;
        let bounds = Bounds {
            min: corner(x, z, -border, f64::NEG_INFINITY),
            max: corner(x + 1, z + 1, border, f64::INFINITY),
        };
        // Geometric contributors include adjacent levels and the complete
        // border. The exact ordered overlay buffers are the local version.
        let mut overlay = TriangleOverlay::new(self.source, self.budget, self.limit)?;
        overlay.base_vertices = 0;
        let region = |b: &Bounds| overlaps(b, &bounds, r.cs);
        if let Some((index, shapes, constructed)) = provider.scene.construction() {
            let (ids, _input) = local_ids(index, &region, self.budget, |id| {
                constructed.contains(&id) && shapes[id].solid.is_some()
            })?;
            for id in ids {
                let shape = &shapes[id];
                if shape.panel {
                    overlay.panel(shape.vertices)?;
                } else {
                    overlay.bounded_box(&shape.bounds)?;
                }
            }
        }
        if overlay.ymax > cfg.ymax {
            return Err(SpatialError::NavigationUnavailable);
        }
        let slowed = provider.travel.slowed_within([
            bounds.min.x, bounds.min.z, bounds.max.x, bounds.max.z,
        ]);
        let products = &self.source.products;
        let slot = (self.profile.0, column);
        let lookup = || {
            products
                .cache
                .lock()
                .map_err(|_| SpatialError::NavigationUnavailable)
                .map(|mut cache| cache.get(slot, &overlay, &slowed))
        };
        if let Some(product) = lookup()? {
            return Ok(product);
        }
        if matches!(self.build, NavigationBuild::Cached) || cancelled() {
            return Err(SpatialError::NavigationUnavailable);
        }
        // A scratch heap here means this search already built and cached a
        // column. Let a warm search finish, but yield before another miss.
        // Busy leaves the action pending, even with a direct path in hand.
        if self.scratch.is_some()
            && let NavigationBuild::Background(interrupt) = self.build
            && (interrupt.is_cancelled() || products.is_wanted())
        {
            return Err(SpatialError::NavigationBusy);
        }
        if self.scratch.is_none() {
            let guard = products.builder(self.build, cancelled)?;
            if let Some(product) = lookup()? {
                return Ok(product);
            }
            let mut runtime =
                Runtime::instantiate(self.source.compiled.clone(), self.budget, Some(self.limit))?;
            let tile = TileBuilder::new(&mut runtime, 0, r)?;
            self.scratch = Some(Scratch {
                runtime,
                tile,
                _builder: guard,
            });
        }
        let Scratch { runtime, tile, .. } = self.scratch.as_mut().expect("column builder");
        let (ids, _ids) = local_ids(&self.source.index, &region, self.budget, |_| true)?;
        let count = ids.len();
        let local = count.checked_mul(48).ok_or(SpatialError::Capacity)?;
        let available = self
            .limit
            .checked_sub(local + _ids.bytes() + overlay.scratch.bytes())
            .ok_or(SpatialError::NavigationUnavailable)?;
        let _input = self.budget.reserve(local)?;
        let (points, triangles) = self.source.data.split_at(word_bytes(self.source.vertices)?);
        let mut vertices = Vec::with_capacity(count * 36);
        let mut indices = Vec::with_capacity(count * 12);
        // Overlay indices are local. Upload its vertices first, then just
        // the selected opening triangles, retaining their original winding.
        for id in ids {
            for index in triangles[id * 12..id * 12 + 12].chunks_exact(4) {
                let pos = u32::from_le_bytes(index.try_into().expect("index")) as usize * 12;
                indices.extend_from_slice(
                    &(((overlay.vertices.len() + vertices.len()) / 12) as u32).to_le_bytes(),
                );
                vertices.extend_from_slice(&points[pos..pos + 12]);
            }
        }
        let mut polygons = Vec::new();
        if !indices.is_empty() || !overlay.indices.is_empty() {
            runtime.store.data_mut().max_bytes = Some(available);
            let input = BuildInput::upload(
                runtime,
                &overlay.vertices,
                &overlay.indices,
                &vertices,
                &indices,
                r.chunky_tri_mesh_tris_per_chunk,
            )?;
            tile.build(runtime, &input, cfg, x, z, Some(&mut polygons))?;
            for (function, ptr) in [
                ("jr", input.chunks),
                ("or", input.chunk_access),
                ("at", input.positions),
                ("_r", input.indices),
            ] {
                runtime.call::<_, ()>(function, ptr)?;
            }
        }
        if cancelled() {
            return Err(SpatialError::NavigationUnavailable);
        }
        let patches =
            tiles::subdivide(provider, polygons, r.ch * 2. + r.cs, self.budget, available)?;
        // Include both cache indexes and their node slack.
        let bytes = size_of::<Product>()
            + 2 * (size_of::<((Slot, u64), Arc<Product>)>() + size_of::<(u64, Slot)>())
            + overlay.scratch.bytes()
            + slowed.capacity() * size_of::<[i64; 2]>()
            + patches.capacity() * size_of::<Patch>()
            + patches.iter().map(Patch::storage).sum::<usize>();
        let mut cache = products
            .cache
            .lock()
            .map_err(|_| SpatialError::NavigationUnavailable)?;
        let remaining = self
            .limit
            .checked_sub(bytes)
            .ok_or(SpatialError::NavigationUnavailable)?;
        while cache.bytes > remaining {
            if !cache.evict_idle() {
                return Err(SpatialError::NavigationUnavailable);
            }
        }
        let storage = loop {
            match self.budget.resident().reserve(bytes) {
                Ok(hold) => break hold,
                Err(_) if cache.evict_idle() => continue,
                Err(_) => return Err(SpatialError::Capacity),
            }
        };
        let product = Arc::new(Product {
            patches,
            vertices: overlay.vertices,
            indices: overlay.indices,
            slowed,
            bytes,
            _storage: storage,
        });
        cache.insert(slot, product.clone());
        Ok(product)
    }
}

/// Two local traversals admit the exact scratch before allocation. Restore
/// source order so tree layout and distant edits never change a tile's key.
fn local_ids(
    index: &Node,
    region: &impl Fn(&Bounds) -> bool,
    budget: &ByteBudget,
    include: impl Fn(usize) -> bool,
) -> Result<(Vec<usize>, ByteReservation), SpatialError> {
    let mut count = 0;
    index.visit(region, &mut |id| {
        count += usize::from(include(id));
        false
    });
    let storage = budget.reserve(count * size_of::<usize>())?;
    let mut ids = Vec::with_capacity(count);
    index.visit(region, &mut |id| {
        if include(id) {
            ids.push(id);
        }
        false
    });
    ids.sort_unstable();
    Ok((ids, storage))
}

/// Pinned rcPolyMesh accessors. Recast strips the border from its X,Z
/// coordinates. Combine integer cell ordinals before lifting either seam.
pub(super) fn extract(
    rt: &mut Runtime,
    cfg: &RasterConfig,
    x: i32,
    z: i32,
    mesh: i32,
    n: i32,
    out: &mut Vec<Vec<Point>>,
) -> Result<(), SpatialError> {
    if n == 0 {
        return Ok(());
    }
    let vertices: i32 = rt.call("xh", mesh)?;
    let stride: i32 = rt.call("Dh", mesh)?;
    let r = cfg.recipe;
    if !(3..=65535).contains(&vertices)
        || !(1..=65535).contains(&n)
        || stride != r.max_verts_per_poly
    {
        return Err(SpatialError::InvalidQuery);
    }
    for i in 0..n {
        let mut points = Vec::with_capacity(stride as usize);
        for j in 0..stride {
            let index: i32 = rt.call("ph", (mesh, i * stride * 2 + j))?;
            if index == 65535 {
                break;
            }
            if !(0..vertices).contains(&index) {
                return Err(SpatialError::InvalidQuery);
            }
            let mut coord = |axis: i32| rt.call::<_, i32>("nh", (mesh, index * 3 + axis));
            let vx = coord(0)?;
            let vy = coord(1)?;
            let vz = coord(2)?;
            if !(0..=r.tile_size).contains(&vx)
                || !(0..=r.tile_size).contains(&vz)
                || !(0..=8191).contains(&vy)
            {
                return Err(SpatialError::InvalidQuery);
            }
            points.push(Point {
                x: cfg.min[0] as f64 + (x * r.tile_size + vx) as f64 * r.cs,
                y: cfg.min[1] as f64 + vy as f64 * r.ch,
                z: cfg.min[2] as f64 + (z * r.tile_size + vz) as f64 * r.cs,
            });
        }
        if points.len() < 3 {
            return Err(SpatialError::InvalidQuery);
        }
        out.push(points);
    }
    Ok(())
}
