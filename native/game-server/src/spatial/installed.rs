//! Keep one derived scene beside the checked opening map. A restore may reuse
//! a revision number, so comparisons use the actual immutable structure cut.
use super::{
    FundedAnswers, NavigationBuild, SpatialError, SpatialProvider,
    navigation::{budget_exceeded, unavailable},
    recast::Recast,
};
use openlegend_simulation::{
    SceneryBarriers,
    assembly::{RoutingObservations, scene::StructureScene},
    hearth::wall::Walls,
    geometry::{
        GeometryQueries, NavigationAnswer, OwnedGeometry, RoutingScope, SightRay, SpatialBlocker,
    },
    host::ByteBudget,
    state::{BodyProfile, NavigationRequest},
};
use std::sync::{
    Arc, Mutex, TryLockError, Weak,
    atomic::{AtomicBool, Ordering},
};

#[derive(Clone)]
enum PlanningGeometry<'a> {
    Physical(&'a Arc<StructureScene>),
    Observed(&'a Arc<RoutingObservations>),
}

enum RetainedGeometry {
    Physical(Weak<StructureScene>),
    Observed(Arc<RoutingObservations>),
}

impl PlanningGeometry<'_> {
    fn blockers(&self) -> Box<dyn Iterator<Item = &SpatialBlocker> + '_> {
        match self {
            Self::Physical(scene) => Box::new(scene.blockers()),
            Self::Observed(scene) => Box::new(scene.blockers()),
        }
    }

    fn retain(&self) -> RetainedGeometry {
        match self {
            Self::Physical(scene) => RetainedGeometry::Physical(Arc::downgrade(scene)),
            Self::Observed(scene) => RetainedGeometry::Observed((*scene).clone()),
        }
    }

    fn same_as(&self, retained: &RetainedGeometry) -> bool {
        match (self, retained) {
            (Self::Physical(a), RetainedGeometry::Physical(b)) => Arc::as_ptr(a) == b.as_ptr(),
            (Self::Observed(a), RetainedGeometry::Observed(b)) => *a == b,
            _ => false,
        }
    }
}

struct DerivedMesh {
    geometry: RetainedGeometry,
    profile: (f64, f64, f64),
    recast: Recast,
}

/// What one person's routes count on: the buildings that they know, every low wall, and
/// public solid scenery barriers (such as clearable falls). Walls and scenery are public map
/// state, so including them reveals no private structure.
struct PersonalView {
    known: Option<Arc<RoutingObservations>>,
    walls: Option<Arc<Walls>>,
    barriers: Option<Arc<SceneryBarriers>>,
}

impl PersonalView {
    fn matches(
        &self,
        known: Option<&Arc<RoutingObservations>>,
        walls: Option<&Arc<Walls>>,
        barriers: Option<&Arc<SceneryBarriers>>,
    ) -> bool {
        fn same_arc<T>(old: &Option<Arc<T>>, new: Option<&Arc<T>>) -> bool {
            match (old, new) {
                (Some(a), Some(b)) => Arc::ptr_eq(a, b),
                (None, None) => true,
                _ => false,
            }
        }
        self.known.as_ref() == known
            && same_arc(&self.walls, walls)
            && same_arc(&self.barriers, barriers)
    }
}

pub struct InstalledSpatial {
    map: Arc<OwnedGeometry>,
    base: Arc<SpatialProvider>,
    latest: Mutex<Option<(Weak<StructureScene>, Arc<SpatialProvider>)>>,
    observed: Mutex<Option<(PersonalView, Arc<SpatialProvider>)>>,
    derived: Mutex<Option<DerivedMesh>>,
    renewal: AtomicBool,
}

impl InstalledSpatial {
    pub(crate) fn new(map: Arc<OwnedGeometry>, base: SpatialProvider) -> Self {
        Self {
            map,
            base: Arc::new(base),
            latest: Mutex::new(None),
            observed: Mutex::new(None),
            derived: Mutex::new(None),
            renewal: AtomicBool::new(false),
        }
    }

    /// Reuse the exact matching scene. A changed cut builds one admitted
    /// collision index and surface projection, shared by subsequent reads.
    /// Callers can retain the result only until their own bound query finishes.
    pub(crate) fn current(
        &self,
        structures: Option<&Arc<StructureScene>>,
        budget: &ByteBudget,
    ) -> Result<Arc<SpatialProvider>, SpatialError> {
        let Some(cut) = structures else {
            return Ok(self.base.clone());
        };
        let mut cache = self.latest.lock().map_err(|_| SpatialError::InvalidMap)?;
        if let Some((previous, geometry)) = cache.as_ref()
            && std::ptr::eq(previous.as_ptr(), Arc::as_ptr(cut))
        {
            return Ok(geometry.clone());
        }
        // Release the old scene before reserving a new one. An outstanding
        // query still owns its copy until it finishes.
        cache.take();
        let travel = cut.walls().map_or(&self.base.travel, |walls| walls.travel()).clone();
        let mut scene =
            SpatialProvider::with_structures(&self.map, Some(cut), Some(travel), budget)?;
        scene.navigation = self.base.navigation.clone();
        let scene = Arc::new(scene);
        *cache = Some((Arc::downgrade(cut), scene.clone()));
        self.renewal.store(true, Ordering::Release);
        Ok(scene)
    }

    pub(crate) fn renewal_pending(&self) -> bool {
        self.renewal.load(Ordering::Acquire)
    }

    /// Cache maintenance is disposable. Never keep the game waiting on
    /// stale work or bind a historical route to the warmed physical view.
    pub(crate) fn renew(
        &self,
        budget: &ByteBudget,
        cancelled: impl Fn() -> bool,
    ) -> Result<(), SpatialError> {
        if !self.renewal.swap(false, Ordering::AcqRel) {
            return Ok(());
        }
        let provider = self
            .latest
            .lock()
            .map_err(|_| SpatialError::InvalidMap)?
            .as_ref()
            .and_then(|(cut, provider)| cut.upgrade().map(|_| provider.clone()));
        let Some(provider) = provider else {
            return Ok(());
        };
        let generator = self
            .base
            .with_recast(|r| r.generator().ok_or(SpatialError::NavigationUnavailable))?;
        let result = generator.warm(&provider, budget, || self.renewal_pending() || cancelled());
        if cancelled()
            || matches!(
                result,
                Err(SpatialError::NavigationBusy | SpatialError::Capacity)
            )
        {
            self.renewal.store(true, Ordering::Release);
        }
        result
    }

    /// Context menus may query the installed scene but must never start a
    /// cold route build while holding the world for a read.
    pub(crate) fn compute_cached(
        &self,
        structures: Option<&Arc<StructureScene>>,
        queries: &GeometryQueries,
        budget: &ByteBudget,
    ) -> Result<FundedAnswers, SpatialError> {
        self.compute(structures, queries, &queries.routing, budget, NavigationBuild::Cached, || false)
    }

    /// The physical scene answers actual sweeps, sight acquisition and
    /// footprint safety. Only the hypothetical planning questions use the
    /// observer's supplied evidence.
    pub(crate) fn compute(
        &self,
        structures: Option<&Arc<StructureScene>>,
        queries: &GeometryQueries,
        routing: &RoutingScope,
        budget: &ByteBudget,
        build: NavigationBuild<'_>,
        mut cancelled: impl FnMut() -> bool,
    ) -> Result<FundedAnswers, SpatialError> {
        // A personal route must not need a fresh copy of physical geometry
        // just to stamp its originating revision. Mixed batches still do.
        let route_only =
            matches!(routing, RoutingScope::Character(_)) && queries.only_route_queries();
        let physical = if route_only {
            self.base.clone()
        } else {
            self.current(structures, budget)?
        };
        let revision = structures.map_or(self.base.revision, |s| s.revision());
        let planning_fields = !queries.routes.is_empty()
            || !queries.navigation.is_empty()
            || !queries.standing.is_empty()
            || !queries.standing_columns.is_empty()
            || !queries.placement_stances.is_empty()
            || !queries.movement_rays.is_empty()
            || queries.planning_sight_from.is_some()
            || (queries.planning_walking && !queries.walking.is_empty())
            || (queries.planning_support && !queries.support.is_empty())
            || (queries.planning_surface_lines && !queries.surface_lines.is_empty());
        let (planning, overlay) = match routing {
            RoutingScope::Unavailable if queries.navigation.is_empty() => {
                return Err(SpatialError::NavigationUnavailable);
            }
            RoutingScope::Unavailable => (self.base.clone(), None),
            RoutingScope::Physical => {
                (physical.clone(), structures.map(PlanningGeometry::Physical))
            }
            RoutingScope::Character(_) if !planning_fields => (physical.clone(), None),
            RoutingScope::Character(known) => (
                self.personal(
                    known.as_ref(),
                    structures.and_then(|cut| cut.walls()),
                    structures.and_then(|cut| cut.barriers()),
                    budget,
                )?,
                known.as_ref().map(PlanningGeometry::Observed),
            ),
        };
        physical.compute_routed(
            queries,
            &planning,
            revision,
            budget,
            |request, build_limit| {
                if matches!(routing, RoutingScope::Unavailable) {
                    return Ok(planning.checked_answer(request, unavailable(), None));
                }
                self.navigate(
                    &planning,
                    overlay.as_ref(),
                    request,
                    &queries.navigation_reach,
                    budget,
                    build_limit,
                    build,
                    &mut cancelled,
                )
            },
        )
    }

    fn personal(
        &self,
        known: Option<&Arc<RoutingObservations>>,
        walls: Option<&Arc<Walls>>,
        barriers: Option<&Arc<SceneryBarriers>>,
        budget: &ByteBudget,
    ) -> Result<Arc<SpatialProvider>, SpatialError> {
        if known.is_none() && walls.is_none() && barriers.is_none() {
            return Ok(self.base.clone());
        }
        let mut saved = self.observed.lock().map_err(|_| SpatialError::InvalidMap)?;
        if let Some((previous, scene)) = saved.as_ref()
            && previous.matches(known, walls, barriers)
        {
            return Ok(scene.clone());
        }
        saved.take();
        let scene = Arc::new(SpatialProvider::with_blockers(
            &self.map,
            self.base.revision,
            true,
            Some(&self.base),
            || {
                known.into_iter().flat_map(|known| known.blockers())
                    .chain(walls.into_iter().flat_map(|walls| walls.blockers()))
                    .chain(barriers.into_iter().flat_map(|barriers| barriers.blockers()))
            },
            walls.map(|walls| walls.travel().clone()),
            budget,
        )?);
        let view = PersonalView {
            known: known.cloned(),
            walls: walls.cloned(),
            barriers: barriers.cloned(),
        };
        *saved = Some((view, scene.clone()));
        Ok(scene)
    }

    fn navigate<F: FnMut() -> bool>(
        &self,
        planning: &SpatialProvider,
        overlay: Option<&PlanningGeometry<'_>>,
        request: &NavigationRequest,
        reach: &[Option<SightRay>],
        budget: &ByteBudget,
        build_limit: usize,
        build: NavigationBuild<'_>,
        cancelled: &mut F,
    ) -> Result<NavigationAnswer, SpatialError> {
        if request.outside_bounds.is_none() {
            return planning.weighted_navigation(
                &self.base,
                request,
                reach,
                budget,
                build_limit,
                build,
                cancelled,
            );
        }
        planning.outside_navigation(request, || {
            if cancelled() {
                return Ok(unavailable());
            }
            if let Some(overlay) = overlay {
                // An opening-only negative cannot decide a proposed physical edit.
                match self.with_derived(
                    overlay,
                    &request.body,
                    budget,
                    build_limit,
                    build,
                    cancelled,
                    |mesh| planning.navigate_outside(mesh, request, build_limit),
                ) {
                    Err(
                        SpatialError::NavigationUnavailable
                        | SpatialError::InvalidMap
                        | SpatialError::InvalidQuery,
                    ) => Ok(budget_exceeded()),
                    result => result,
                }
            } else {
                self.base
                    .with_recast(|recast| planning.navigate_outside(recast, request, build_limit))
            }
        })
    }

    /// The idle cached query owns one reclaimable Wasm heap. Serialize cold
    /// work, leaving opening-map queries and ordinary movement independent.
    fn with_derived<T>(
        &self,
        overlay: &PlanningGeometry<'_>,
        body: &BodyProfile,
        budget: &ByteBudget,
        build_limit: usize,
        build: NavigationBuild<'_>,
        cancelled: &mut impl FnMut() -> bool,
        query: impl FnOnce(&mut Recast) -> Result<T, SpatialError>,
    ) -> Result<T, SpatialError> {
        if matches!(build, NavigationBuild::Cached) {
            return Err(SpatialError::NavigationUnavailable);
        }
        let profile = (body.radius, body.height, body.max_slope);
        let mut saved = self.derived.try_lock().map_err(|error| match error {
            TryLockError::WouldBlock => SpatialError::NavigationBusy,
            TryLockError::Poisoned(_) => SpatialError::NavigationUnavailable,
        })?;
        if let Some(cached) = saved.as_mut()
            && cached.profile == profile
            && overlay.same_as(&cached.geometry)
        {
            let result = query(&mut cached.recast);
            if !cached.recast.is_usable()
                || matches!(
                    result,
                    Err(SpatialError::NavigationUnavailable | SpatialError::InvalidQuery)
                )
            {
                saved.take();
            }
            return result;
        }
        let generator = self.base.with_recast(|recast| {
            recast
                .generator()
                .ok_or(SpatialError::NavigationUnavailable)
        })?;
        saved.take();
        let mut recast =
            generator.build(body, overlay.blockers(), budget, build_limit, cancelled)?;
        let answer = query(&mut recast);
        if recast.is_usable()
            && !matches!(
                answer,
                Err(SpatialError::NavigationUnavailable | SpatialError::InvalidQuery)
            )
        {
            *saved = Some(DerivedMesh {
                geometry: overlay.retain(),
                profile,
                recast,
            });
        }
        answer
    }
}
