//! Select eligible sources and conservative moving pairs once per cut.
use super::*;

fn movement(
    core: &CoreMutation<'_>,
    handle: EntityHandle,
    entity: &Entity,
    steering: &PreparedSteering,
    seconds: f64,
    input_seconds: f64,
) -> Result<Option<(f64, f64, bool)>, ExecutionError> {
    if entity.world_support().is_none()
        || entity.spatial.flight.is_some()
        || entity.spatial.fall_velocity.is_some()
    {
        return Ok(None);
    }
    if let Some(route) = steering.routes.get(&handle)
        && can_steer(core.state, entity)?
        && !route.path.is_empty()
    {
        let speed = route.distance / input_seconds;
        return Ok(Some((speed, speed * seconds, true)));
    }
    let Some(action) = entity
        .actor
        .as_ref()
        .filter(|a| a.alive && !a.incapacitated)
        .and_then(|a| a.action.as_ref())
    else {
        return Ok(None);
    };
    if !crate::time::actions::advances_ground(action)
        || action.navigation.is_some()
        || action.route_review_due()
        || action.path.is_empty()
        || core
            .state
            .installed
            .capabilities
            .capability_blocked(Some(entity), "locomotion")?
    {
        return Ok(None);
    }
    let now = core.state.physical.header.sim_time;
    let (speed, elapsed) = if let Some(evasion) = &action.evasion {
        if entity.physical_life() != Some(evasion.source_life)
            || core
                .state
                .installed
                .capabilities
                .capability_blocked(Some(entity), "actions")?
        {
            return Ok(None);
        }
        (evasion.speed, (evasion.ends_at - now).clamp(0., seconds))
    } else {
        if action.route_choice.is_none()
            && !action.has_contact_approach()
            && action.strike_motion.is_none()
            && action.follow.is_none()
            && !action.uses_target_approach_path()
            && action.destination.as_ref().is_none_or(|destination| {
                action.path.last().is_none_or(|point| {
                    point.surface_id != destination.surface_id
                        || distance(point.point(), destination.point())
                            > core.state.installed.movement_settings.arrival_tolerance
                })
            })
        {
            return Ok(None);
        }
        (
            core.state.installed.movement_speed_at(entity, now)?,
            action
                .strike_motion
                .as_ref()
                .map_or(seconds, |s| (s.release_at - now).clamp(0., seconds)),
        )
    };
    Ok(Some((speed, speed * elapsed, false)))
}

impl GroundPlan {
    pub(in crate::time) fn new(
        core: &mut CoreMutation<'_>,
        approaching: &[EntityHandle],
        steering: &PreparedSteering,
        seconds: f64,
        input_seconds: f64,
        binding: GeometryBinding,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let mut storage = budget.reserve(size_of::<Self>())?;
        let mut bodies = IndexMap::new();
        // Reuse the action roster and leases captured at the start. Shorter
        // projectile horizons do not revisit every stationary participant.
        let movers = steering.routes.keys().chain(
            approaching
                .iter()
                .filter(|h| !steering.routes.contains_key(*h)),
        );
        for &handle in movers {
            let Some(entity) = core.state.physical.entities.resolve(handle) else {
                continue;
            };
            if let Some((speed, distance, manual)) =
                movement(core, handle, entity, steering, seconds, input_seconds)?
            {
                let n = bodies.len() + 1;
                if n > bodies.capacity() {
                    let capacity = n.next_power_of_two();
                    let old = bodies.capacity();
                    let records = |n: usize| {
                        map_storage::<EntityHandle, Body>(n)?
                            .checked_add(map_storage::<EntityHandle, ()>(n)?)?
                            .checked_add(n.checked_mul(size_of::<usize>() * 3)?)
                    };
                    let additional = records(capacity)
                        .ok_or(ExecutionError::Capacity)?
                        .saturating_sub(records(old).ok_or(ExecutionError::Capacity)?);
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(additional)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    bodies.reserve(capacity - bodies.len());
                }
                let profile = entity.travel_body_profile();
                // Bound the complete proposed path at its fastest possible
                // pace, including body extents and roundoff at each waypoint.
                let route = steering.routes.get(&handle).filter(|_| manual);
                let action = entity
                    .actor
                    .as_ref()
                    .and_then(|a| a.action.as_ref())
                    .filter(|_| !manual);
                let points =
                    route.map_or_else(|| action.map_or(0, |a| a.path.len()), |r| r.path.len());
                let reach = distance * core.state.installed.geometry.travel.max_factor()
                    + (profile.height + profile.radius).max(profile.radius * 2.)
                    + (1. + points as f64) * core.state.installed.spatial.epsilon
                    + crate::geometry::ground_sweep::SKIN;
                let life = entity.physical_life().ok_or(ExecutionError::Invariant)?;
                let action_id = action.map(|a| a.id.clone());
                if let Some(id) = &action_id {
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(id.len())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                }
                let since = if manual {
                    route
                        .and_then(|r| r.wait.as_ref())
                        .and_then(|w| {
                            entity
                                .supported_position()
                                .and_then(|foot| w.ordinary_since(&foot))
                        })
                } else {
                    action.and_then(|a| a.ground_wait_since())
                };
                bodies.insert(
                    handle,
                    Body {
                        handle,
                        start: entity
                            .world_position()
                            .ok_or(ExecutionError::InvalidPosition)?,
                        reach,
                        speed,
                        distance,
                        manual,
                        life,
                        action_id,
                        since,
                        forecast_requested: false,
                        neighbours: Vec::new(),
                        occupied: None,
                        motion: None,
                        cut: seconds,
                        conflict: false,
                        conflict_at: seconds,
                        settled: false,
                    },
                );
            }
        }
        let moving = Arc::new(bodies.keys().copied().collect());
        let mut pairs = Vec::new();
        if bodies.len() > 1 {
            for i in 0..bodies.len() {
                let body = &bodies[i];

                let radius = 2. * body.reach;
                core.state.physical.bodies.visit_ground_neighbours(
                    body.start,
                    radius,
                    &mut core.journal.meters,
                    |h| {
                        let Some(j) = bodies.get_index_of(&h) else {
                            return Ok(());
                        };
                        let other = &bodies[j];
                        if i == j || body.reach < other.reach || body.reach == other.reach && i > j
                        {
                            return Ok(());
                        }
                        let range = body.reach + other.reach;
                        if (body.start.x - other.start.x).abs() > range
                            || (body.start.y - other.start.y).abs() > range
                            || (body.start.z - other.start.z).abs() > range
                        {
                            return Ok(());
                        }
                        if pairs.len() == pairs.capacity() {
                            let extra = pairs.capacity().max(4);
                            let bytes = extra
                                .checked_mul(2 * size_of::<(usize, usize)>() + 4 * size_of::<usize>())
                                .and_then(|n| n.checked_add(storage.bytes()))
                                .ok_or(ExecutionError::Capacity)?;
                            storage.resize(bytes)?;
                            pairs.try_reserve_exact(extra).map_err(|_| ExecutionError::Capacity)?;
                        }
                        pairs.push((i, j));
                        Ok::<_, ExecutionError>(())
                    },
                )?;
            }
        }
        for &(i, j) in &pairs {
            bodies[i].neighbours.push(j);
            bodies[j].neighbours.push(i);
        }
        for body in bodies.values_mut().filter(|b| !b.neighbours.is_empty()) {
            let entity = core
                .state
                .physical
                .entities
                .resolve(body.handle)
                .ok_or(ExecutionError::MissingEntity)?;
            body.occupied = Some(
                movement::OccupiedShape::of(entity, &core.state.installed.status_policy)
                    .map_err(movement::execution_error)?,
            );
        }
        let passage = passage::prepare(
            core,
            bodies
                .iter()
                .map(|(&h, b)| (h, b.speed, b.distance, b.manual)),
            steering,
            |h| bodies.get(&h).map(|b|(b.speed,b.distance,b.manual)),
            budget,
            binding,
        )?;
        Ok(Self {
            bodies,
            moving,
            passage,
            next: 0,
            current: None,
            pairs,
            order: Vec::new(),
            search: Search::Preferred,
            unmarked_checked: false,
            unmarked: Vec::new(),
            row: 0,
            neighbour: 0,
            pair: None,
            query: None,
            seconds,
            binding,
            _storage: storage,
        })
    }
}
