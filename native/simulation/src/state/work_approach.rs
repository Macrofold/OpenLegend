//! The route provider chooses among supported feet. The action owns what work
//! each foot reaches, and binds that work only after a complete route.
use super::*;
use crate::{
    assembly::gate::Side,
    execution::ExecutionError,
    geometry::RoutePlan,
    host::{ByteBudget, ByteReservation, retained_size::HeapBytes},
};

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum WorkContact {
    Gate(Side),
    Point(Point),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct WorkCandidate {
    pub(crate) stance: SurfacePoint,
    pub(crate) contact: WorkContact,
}

impl HeapBytes for WorkCandidate {
    fn heap_bytes(&self) -> Option<usize> {
        self.stance.heap_bytes()
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct WorkApproach {
    pub(crate) choices: Vec<WorkCandidate>,
    pub(crate) incomplete: bool,
    // The grasp line also depends on the actor's current pose.
    #[serde(skip)]
    pub(crate) grip_height: Option<f64>,
}

impl PartialEq for WorkApproach {
    fn eq(&self, other: &Self) -> bool {
        self.choices == other.choices && self.incomplete == other.incomplete
    }
}

impl HeapBytes for WorkApproach {
    fn heap_bytes(&self) -> Option<usize> {
        self.choices.heap_bytes()
    }
}

impl WorkApproach {
    // The current families generate at most sixteen contacts (four edges of
    // four pieces). Two ordinary pages bound an entire interaction search.
    pub(crate) const MAX_CHOICES: usize = NavigationRequest::MAX_CHOICES;

    fn set_destinations(&self, request: &mut NavigationRequest) -> Result<(), ExecutionError> {
        if !(1..=Self::MAX_CHOICES).contains(&self.choices.len()) {
            return Err(ExecutionError::Invariant);
        }
        let (first, remaining) = self
            .choices
            .split_at(self.choices.len().min(NavigationRequest::MAX_DESTINATIONS));
        let feet = |page: &[WorkCandidate]| page.iter().map(|item| item.stance.clone()).collect();
        request.destinations = feet(first);
        request.remaining = feet(remaining);
        request.incomplete = self.incomplete;
        Ok(())
    }

    pub(crate) fn bind(
        choices: Vec<WorkCandidate>,
        request: &mut NavigationRequest,
    ) -> Result<Self, ExecutionError> {
        let approach = Self {
            choices,
            incomplete: false,
            grip_height: None,
        };
        approach.set_destinations(request)?;
        Ok(approach)
    }

    pub(crate) fn matched(
        &self,
        request: &NavigationRequest,
        index: usize,
        path: &[SurfacePoint],
    ) -> Option<&WorkCandidate> {
        let candidate = self.choices.get(index)?;
        (request.goal(index)? == &candidate.stance
            && path.last().unwrap_or(&request.from) == &candidate.stance)
            .then_some(candidate)
    }

    pub(super) fn valid_saved(&self, navigation: &NavigationPending) -> bool {
        (1..=Self::MAX_CHOICES).contains(&self.choices.len())
            && navigation.request.outside_bounds.is_none()
            && self
                .choices
                .iter()
                .enumerate()
                .all(|(index, choice)| !self.choices[..index].iter().any(|prior| prior == choice))
            && self
                .choices
                .iter()
                .map(|c| &c.stance)
                .eq(navigation.request.goals())
    }
}

pub(crate) enum WorkRoute {
    Reached(WorkCandidate, Vec<SurfacePoint>),
    Choosing {
        approach: WorkApproach,
        request: NavigationRequest,
        _funding: ByteReservation,
    },
    Unavailable,
    NoRoute,
}

impl WorkRoute {
    pub(crate) fn unavailable(
        state: &crate::simulation::SimulationState,
    ) -> crate::commands::Outcome {
        let mut result = state
            .installed
            .ordinary_actions
            .value()
            .budget_exceeded
            .outcome(false);
        result.code = crate::commands::NAVIGATION_TECHNICAL.into();
        result
    }
}

/// The caller chooses the task. Compare all interchangeable contacts for it
/// together, including direct incumbents when a detour is still unresolved.
pub(crate) fn choose_work_route(
    alternatives: impl IntoIterator<Item = (WorkCandidate, RoutePlan)>,
    budget: &ByteBudget,
) -> Result<WorkRoute, ExecutionError> {
    let mut reached = None;
    let mut deferred = Vec::<WorkCandidate>::new();
    let mut first = None;
    let mut unavailable = false;
    let mut custody = budget.reserve(0)?;
    for (candidate, route) in alternatives {
        if deferred.iter().any(|known| known == &candidate) {
            continue;
        }
        if deferred.len() == WorkApproach::MAX_CHOICES {
            unavailable = true;
            continue;
        }
        match route {
            RoutePlan::Reached { path, travel, .. } => {
                if path.last().is_some_and(|foot| foot != &candidate.stance) {
                    return Err(ExecutionError::Invariant);
                }
                if reached
                    .as_ref()
                    .is_none_or(|(_, _, earlier)| travel.cmp_time(earlier).is_lt())
                {
                    reached = Some((deferred.len(), path, travel));
                }
            }
            RoutePlan::Pending { request, .. } => {
                if request.destinations.as_slice() != std::slice::from_ref(&candidate.stance)
                    || first.as_ref().is_some_and(|prior: &NavigationRequest| {
                        prior.from != request.from
                            || prior.body != request.body
                            || prior.avoid_exposure != request.avoid_exposure
                            || prior.routing != request.routing
                            || prior.wait != request.wait
                            || prior.geometry_revision != request.geometry_revision
                    })
                {
                    return Err(ExecutionError::Invariant);
                }
                if first.is_none() {
                    custody.resize(
                        custody
                            .bytes()
                            .checked_add(request.heap_bytes().ok_or(ExecutionError::Capacity)?)
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    first = Some(request);
                }
            }
            RoutePlan::BudgetExceeded { .. } => {
                unavailable = true;
                continue;
            }
            _ => continue,
        }
        let additional = std::mem::size_of::<WorkCandidate>()
            .checked_add(candidate.heap_bytes().ok_or(ExecutionError::Capacity)?)
            .ok_or(ExecutionError::Capacity)?;
        custody.resize(
            custody
                .bytes()
                .checked_add(additional)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        deferred
            .try_reserve_exact(1)
            .map_err(|_| ExecutionError::Capacity)?;
        deferred.push(candidate);
    }
    if first.is_none()
        && let Some((index, path, _)) = reached
    {
        return Ok(WorkRoute::Reached(deferred.swap_remove(index), path));
    }
    if let Some(mut request) = first {
        let approach = WorkApproach {
            choices: deferred,
            incomplete: unavailable,
            grip_height: None,
        };
        // A page duplicates only its bounded search feet.
        let page_bytes = approach
            .choices
            .iter()
            .try_fold(0usize, |bytes, candidate| {
                bytes
                    .checked_add(std::mem::size_of::<SurfacePoint>())?
                    .checked_add(candidate.stance.heap_bytes()?)
            })
            .ok_or(ExecutionError::Capacity)?;
        custody.resize(
            custody
                .bytes()
                .checked_add(page_bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        approach.set_destinations(&mut request)?;
        return Ok(WorkRoute::Choosing {
            approach,
            request,
            _funding: custody,
        });
    }
    Ok(if unavailable {
        WorkRoute::Unavailable
    } else {
        WorkRoute::NoRoute
    })
}

impl Action {
    /// These actions bind a physical contact to the chosen standing point.
    /// The candidate list is discarded as soon as the stance is selected.
    pub(crate) fn uses_work_stance(&self) -> bool {
        self.edits_structure() || self.is_working_scenery()
    }

    /// These hold the one permitted edit of a structure until they end.
    pub(crate) fn edits_structure(&self) -> bool {
        self.is_operating_gate() || self.is_constructing() || self.is_structural_impact()
    }

    pub(super) fn has_work_stance(&self) -> bool {
        self.destination.is_some() || self.work_approach.is_some()
    }

    pub(super) fn valid_approach_shape(&self) -> bool {
        match &self.work_approach {
            Some(choices) => {
                self.destination.is_none()
                    && self.stage == "approaching"
                    && self.path.is_empty()
                    && self.ground_wait.is_none()
                    && self.total_seconds == self.remaining_seconds
                    && self
                        .navigation
                        .as_ref()
                        .is_some_and(|navigation| choices.valid_saved(navigation))
            }
            None => self.destination.is_some(),
        }
    }

    pub(crate) fn valid_work_point(&self, point: Option<Point>, surface: &str) -> bool {
        let finite = |point: Point| [point.x, point.y, point.z].into_iter().all(f64::is_finite);
        match (&self.work_approach, point, &self.destination) {
            (Some(approach), None, None) => approach.choices.iter().all(|choice| {
                choice.stance.surface_id == surface
                    && finite(choice.stance.point())
                    && matches!(choice.contact, WorkContact::Point(point) if finite(point))
            }),
            (None, Some(point), Some(destination)) => {
                destination.surface_id == surface && finite(point)
            }
            _ => false,
        }
    }

    /// Change only the stance and contact of unstarted work. The invocation
    /// and its holds survive both a new choice and the eventual selection.
    pub(crate) fn copy_approaching_work(&self, selected: Option<&WorkCandidate>) -> Option<Action> {
        if self.stage != "approaching"
            || self.total_seconds != self.remaining_seconds
            || !self.valid_approach_shape()
        {
            return None;
        }
        let stance = selected.map(|candidate| candidate.stance.clone());
        let contact = selected.map(|candidate| candidate.contact);
        let id = self.id.clone();
        let mut action = if self.is_operating_gate() {
            let mut work = self.gate_work.as_deref()?.clone();
            work.side = match contact {
                Some(WorkContact::Gate(side))
                    if work.intent.sides().any(|allowed| allowed == side) =>
                {
                    Some(side)
                }
                None => None,
                _ => return None,
            };
            Self::operate_gate(id, stance, work, self.total_seconds)
        } else if self.is_constructing() {
            let mut work = self.assembly_phase.as_deref()?.clone();
            work.point = match contact {
                Some(WorkContact::Point(point)) => Some(point),
                None => None,
                _ => return None,
            };
            Self::construct(id, stance, work, self.total_seconds)
        } else if self.is_structural_impact() {
            let mut work = self.boundary_impact.as_deref()?.clone();
            work.point = match contact {
                Some(WorkContact::Point(point)) => Some(point),
                None => None,
                _ => return None,
            };
            Self::impact_boundary(id, stance, work, self.total_seconds)
        } else if self.is_working_scenery() {
            let mut work = self.scenery_work.as_deref()?.clone();
            work.point = match contact {
                Some(WorkContact::Point(point)) => Some(point),
                None => None,
                _ => return None,
            };
            Self::work_scenery(id, stance, work, self.total_seconds)
        } else {
            return None;
        };
        action.replans = self.replans;
        action.avoid_exposure = self.avoid_exposure;
        action.route_concern = self.route_concern;
        action.route_choice = self.route_choice;
        action.route_revision = self.route_revision;
        Some(action)
    }

    pub(crate) fn choose_work_approach(
        &mut self,
        choices: WorkApproach,
        request: NavigationRequest,
    ) {
        self.stage = "approaching".into();
        self.work_approach = Some(Box::new(choices));
        self.navigation = Some(NavigationPending {
            request,
            failure: None,
        });
    }

    /// Each possible foot retains its own grasp line. Deferred preparation
    /// rechecks it under the same permitted scene as the route.
    pub(crate) fn work_approach_reach(
        &self,
        state: &crate::simulation::SimulationState,
        actor: &Entity,
    ) -> Result<Vec<Option<crate::geometry::SightRay>>, ExecutionError> {
        let Some(approach) = &self.work_approach else {
            return Ok(Vec::new());
        };
        let page = &approach.choices;
        let mut reach = state.installed.movement.interaction_radius();
        let gate = if let Some(work) = self.gate_work.as_deref() {
            match work.intent.read(state) {
                Some(gate)
                    if crate::assembly::observed_gate_geometry(
                        state,
                        &actor.id,
                        &gate,
                        &work.intent,
                    )? =>
                {
                    Some(gate)
                }
                _ => return Ok(vec![None; page.len()]),
            }
        } else {
            None
        };
        if let Some(work) = self.assembly_phase.as_deref() {
            let crate::assembly::construction::BoundaryPlan::Grounded {
                root_id,
                expected_revision,
                ..
            } = &work.plan;
            if let (Some(root), Some(revision)) = (root_id, expected_revision)
                && crate::assembly::observed_boundary(state, &actor.id, root, *revision)?.is_none()
            {
                return Ok(vec![None; page.len()]);
            }
        }
        if let Some(work) = self.boundary_impact.as_deref() {
            let Some(target) = crate::assembly::impact::Target::read(
                state,
                &work.intent.assembly_id,
                &work.intent.item_id,
            ) else {
                return Ok(vec![None; page.len()]);
            };
            let Some(profile) = target.profile(&work.tool) else {
                return Ok(vec![None; page.len()]);
            };
            if !target.observed(state, &actor.id)? {
                return Ok(vec![None; page.len()]);
            }
            reach = profile.reach;
        }
        let radius = actor.travel_body_profile().radius;
        Ok(page
            .iter()
            .map(|candidate| {
                let contact = match candidate.contact {
                    WorkContact::Gate(side) => {
                        let (contact, stance) = gate.as_ref()?.stance(side, radius);
                        (stance == candidate.stance).then_some(contact)?
                    }
                    WorkContact::Point(point) => point,
                };
                crate::commands::gate_handle_ray(actor, candidate.stance.point(), contact, reach)
            })
            .collect())
    }
}
