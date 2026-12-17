//! Bound one-time movement and the disposable search for a usable foot.
//! See docs/projects/walk-to-interact-tech-design.md sections 2–4.
use super::*;
use crate::execution::ExecutionError;
use crate::geometry::{RoutingScope, SightRay};
use crate::host::{ByteBudget, retained_size::HeapBytes};
use crate::simulation::SimulationState;

/// A frozen observation. No target handle survives to drive a pursuit.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApproachGoal {
    pub position: Point,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub support_surface_id: Option<String>,
    pub goal: Point,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub occupied: Option<Bounds>,
    pub storage: bool,
}

/// The contact and reach needed by both pages of a flexible approach.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ApproachInput {
    pub target_position: Point,
    pub target_support: Option<SurfacePoint>,
    pub goal: Point,
    pub source_interaction_height: f64,
    pub reach: f64,
    pub movement_line: bool,
    pub occupied: Option<Bounds>,
}

impl HeapBytes for ApproachGoal {
    fn heap_bytes(&self) -> Option<usize> {
        self.support_surface_id.heap_bytes()
    }
}
impl HeapBytes for ApproachInput {
    fn heap_bytes(&self) -> Option<usize> {
        self.target_support.heap_bytes()
    }
}

fn finite(p: Point) -> bool {
    p.x.is_finite() && p.y.is_finite() && p.z.is_finite()
}

fn valid_bounds(bounds: &Bounds) -> bool {
    finite(bounds.min)
        && finite(bounds.max)
        && bounds.min.x <= bounds.max.x
        && bounds.min.y <= bounds.max.y
        && bounds.min.z <= bounds.max.z
}

impl ApproachGoal {
    pub fn valid(&self) -> bool {
        finite(self.position)
            && finite(self.goal)
            && self.goal.x == self.position.x
            && self.goal.z == self.position.z
            && self
                .support_surface_id
                .as_ref()
                .is_none_or(|id| !id.is_empty())
            && self.occupied.as_ref().is_none_or(valid_bounds)
            && (!self.storage || self.occupied.is_none() && self.support_surface_id.is_some())
    }

    pub(crate) fn storage(root: &Entity, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        let (position, surface) = root
            .world_support()
            .ok_or(ExecutionError::InvalidPosition)?;
        let mut goal = position;
        goal.y += crate::status::effective_body_profile(root, budget)?.interaction_height;
        Ok(Self {
            position,
            support_surface_id: Some(surface.to_owned()),
            goal,
            occupied: None,
            storage: true,
        })
    }

    pub(crate) fn reach(&self, state: &SimulationState) -> f64 {
        if self.storage {
            state.installed.retained.item_handling_read.reach
        } else {
            state.installed.movement.interaction_radius()
        }
    }

    pub(crate) fn ray(
        &self,
        state: &SimulationState,
        actor: &Entity,
        budget: &ByteBudget,
    ) -> Result<Option<SightRay>, ExecutionError> {
        let (mut from, _) = actor
            .world_support()
            .ok_or(ExecutionError::InvalidPosition)?;
        from.y += crate::status::effective_body_profile(actor, budget)?.interaction_height;
        Ok(
            (crate::spatial::distance(from, self.goal) <= self.reach(state)).then_some(SightRay {
                from,
                to: self.goal,
            }),
        )
    }
}

impl ApproachInput {
    fn valid(&self) -> bool {
        self.reach.is_finite()
            && self.reach > 0.
            && self.source_interaction_height.is_finite()
            && finite(self.goal)
            && finite(self.target_position)
            && self
                .target_support
                .as_ref()
                .is_none_or(|p| !p.surface_id.is_empty() && p.point() == self.target_position)
            && self.occupied.as_ref().is_none_or(valid_bounds)
    }
}

impl NavigationRequest {
    pub(crate) fn valid_pages(&self, work: bool) -> bool {
        if !work && self.approach.is_none() {
            return self.remaining.is_empty() && !self.incomplete;
        }
        self.outside_bounds.is_none()
            && if work {
                self.approach.is_none()
            } else {
                self.approach.as_deref().is_some_and(ApproachInput::valid)
            }
            && (1..=Self::MAX_DESTINATIONS).contains(&self.destinations.len())
            && self.remaining.len() <= Self::MAX_DESTINATIONS
            && (self.remaining.is_empty() || self.destinations.len() == Self::MAX_DESTINATIONS)
            && self
                .destinations
                .iter()
                .chain(&self.remaining)
                .enumerate()
                .all(|(i, p)| {
                    finite(p.point())
                        && !p.surface_id.is_empty()
                        && (work || !self
                            .destinations
                            .iter()
                            .chain(&self.remaining)
                            .take(i)
                            .any(|prev| prev == p))
                })
    }
}

/// Stationary jobs may lose sight on a detour. Keep their admitted location
/// and veto a replacement privately, even if it returned to the same point.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ApproachSite {
    position: Point,
    support: Option<String>,
    revision: u64,
    life: Option<u64>,
}
impl HeapBytes for ApproachSite {
    fn heap_bytes(&self) -> Option<usize> {
        self.support.heap_bytes()
    }
}

impl Action {
    fn stationary_job(&self) -> bool {
        self.uses_target_approach_path()
            && (!self.is_projectile_action() || self.is_practice_shot())
    }

    pub(crate) fn approach_target<'a>(&self, state: &'a SimulationState) -> Option<&'a Entity> {
        let id = if self.is_cooking() {
            &self.heat_id
        } else {
            &self.target_id
        };
        state.physical.entities.get(id.as_deref()?)
    }

    pub(crate) fn bind_site(
        &mut self,
        state: &SimulationState,
        storage: &mut crate::host::ByteReservation,
    ) -> Result<(), ExecutionError> {
        if !self.stationary_job() || self.approach_site.is_some() {
            return Ok(());
        }
        let target = self
            .approach_target(state)
            .ok_or(ExecutionError::MissingEntity)?;
        let Some(Placement::World {
            position,
            support_surface_id,
            revision,
            ..
        }) = &target.placement
        else {
            return Err(ExecutionError::InvalidPosition);
        };
        storage.resize(
            storage.bytes()
                + size_of::<ApproachSite>()
                + support_surface_id.as_ref().map_or(0, String::len),
        )?;
        self.approach_site = Some(Box::new(ApproachSite {
            position: *position,
            support: support_surface_id.clone(),
            revision: *revision,
            life: target.physical_life(),
        }));
        Ok(())
    }

    pub(crate) fn site_matches(&self, target: &Entity) -> bool {
        self.approach_site.as_ref().is_some_and(|site| {
            matches!(&target.placement, Some(Placement::World {position, support_surface_id, revision, ..})
                if *position == site.position && *support_surface_id == site.support
                    && *revision == site.revision && target.physical_life() == site.life)
        })
    }

    pub(crate) fn approach_move(id: String, goal: Box<ApproachGoal>) -> Self {
        let mut action = Self::native_action(id, "move", "approaching");
        action.approach = Some(goal);
        action
    }

    pub(crate) fn is_storage_approach(&self) -> bool {
        self.approach.as_ref().is_some_and(|goal| goal.storage)
    }

    /// Rebuild permitted observations only when consuming a result or
    /// continuing a live contact. Detached dispatch supplies its own view.
    pub(crate) fn recheck_route(
        &self,
        state: &SimulationState,
        actor: &Entity,
        request: &NavigationRequest,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        if request.refresh || !crate::time::action_route_origin_current(actor, request, budget)? {
            return Ok(false);
        }
        let routing =
            crate::geometry::GeometryQueries::character_routing(state, &actor.id, budget)?;
        self.page_current(state, actor, request, &routing, budget)
    }

    /// Reuse the permitted view prepared for dispatch. A private placement
    /// check may invalidate work, but never supplies a new destination.
    pub(crate) fn page_current(
        &self,
        state: &SimulationState,
        actor: &Entity,
        request: &NavigationRequest,
        routing: &RoutingScope,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        if request.refresh
            || request.routing.as_ref() != Some(routing)
            || request.avoid_exposure != self.avoid_exposure
        {
            return Ok(false);
        }
        if self.is_following() && !self.follow_navigation_current(state, actor, request, budget)? {
            return Ok(false);
        }
        if self.work_approach.is_none() && request.approach.is_none() {
            return Ok(true);
        }
        let height = crate::status::effective_body_profile(actor, budget)?.interaction_height;
        if let Some(work) = &self.work_approach {
            return Ok(work.grip_height == Some(height));
        }
        let input = request.approach.as_ref().ok_or(ExecutionError::Invariant)?;
        if input.source_interaction_height != height {
            return Ok(false);
        }
        if let Some(goal) = &self.approach {
            return Ok(input.goal == goal.goal && input.reach == goal.reach(state));
        }
        if self.is_following() {
            return Ok(true);
        }
        let Some(target) = self.approach_target(state) else {
            return Ok(false);
        };
        if self.stationary_job() && !self.site_matches(target)
            || self
                .target_life
                .is_some_and(|life| target.physical_life().unwrap_or(0) != life)
            || target.world_position() != Some(input.target_position)
            || target.world_support().map(|(_, id)| id)
                != input.target_support.as_ref().map(|p| p.surface_id.as_str())
        {
            return Ok(false);
        }
        let mut goal = input.target_position;
        if self.is_projectile_action() {
            return Ok(crate::projectile::target_point(target) == Some(input.goal));
        }
        goal.y += crate::status::effective_body_profile(target, budget)?.interaction_height;
        Ok(goal == input.goal)
    }

    pub(crate) fn valid_saved_approach(&self) -> bool {
        let request = self.navigation.as_ref().map(|nav| &nav.request);
        if request.is_some_and(|r| {
            !r.valid_pages(self.work_approach.is_some())
                || r.approach.is_some()
                    && (self.stage != "approaching"
                        || !self.path.is_empty()
                        || self.destination.is_some())
        }) {
            return false;
        }
        if self.stationary_job() != self.approach_site.is_some()
            || self.approach_site.as_ref().is_some_and(|site| {
                !finite(site.position)
                    || site.revision > crate::identity::MAX_SAFE_INTEGER
                    || site
                        .life
                        .is_some_and(|life| life > crate::identity::MAX_SAFE_INTEGER)
                    || site.support.as_ref().is_some_and(String::is_empty)
                    || request.is_some_and(|r| {
                        r.approach.as_ref().is_none_or(|input| {
                            input.target_position != site.position
                                || input.target_support.as_ref().map(|p| &p.surface_id)
                                    != site.support.as_ref()
                        })
                    })
            })
        {
            return false;
        }
        let Some(goal) = self.approach.as_deref() else {
            return request.is_none_or(|r| {
                r.approach.is_none()
                    || self.uses_target_approach_path()
                    || self.is_following()
                    || self.is_natural_contact()
            });
        };
        self.kind == "move"
            && self.native_locomotion.is_none()
            && goal.valid()
            && self.stage == "approaching"
            && self.target_id.is_none()
            && match request {
                Some(request) => request.approach.as_ref().is_some_and(|input| {
                    input.goal == goal.goal
                        && input.target_position == goal.position
                        && input.target_support.as_ref().map(|p| &p.surface_id)
                            == goal.support_surface_id.as_ref()
                        && input.occupied == goal.occupied
                        && !input.movement_line
                }),
                None => self
                    .destination
                    .as_ref()
                    .is_some_and(|to| self.path.last().is_none_or(|last| to.physical() == last)),
            }
    }
}
