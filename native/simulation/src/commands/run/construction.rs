//! Preview and acceptance use one exact placement and approach. Work begins
//! only after passing the same geometry and material owner used at completion.
use super::*;
use crate::assembly::building::prepare::place_refusal;
use crate::assembly::construction::{BoundaryPlan, BoundaryWork, copy, prepare};
use crate::geometry::{PlacementStance, StandingQuery};
use crate::state::{WorkCandidate, WorkContact, WorkRoute, choose_work_route};
use crate::text::JsText;

pub(super) struct PendingBoundary {
    points: Vec<PlacementStance>,
    work: BoundaryWork,
    seconds: f64,
    /// Every post stands within the building's own patch of ground.
    grounded: bool,
    lacking: Option<Outcome>,
    _storage: ByteReservation,
}

impl CommandCursor {
    pub(super) fn prepare_boundary(
        &mut self, core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::Construction { envelope, plan } = &self.command
        else { return Err(ExecutionError::Invariant); };
        if core.journal.material_gather.scope()? != crate::construction_gather::ConstructionScope::Ordinary {
            self.refuse(&copy().allocation);
            return Ok(false);
        }
        if let (Some(root), Some(revision)) = (plan.root(), plan.expected_revision())
            && crate::assembly::observed_boundary(core.state, &envelope.actor_id, root, revision)?.is_none()
        {
            self.refuse(&copy().unavailable);
            return Ok(false);
        }
        let boundary = match prepare::prepare(core.state, &envelope.actor_id, plan, None, &self.budget)? {
            Ok(boundary) => boundary,
            Err(message) => {
                let outcome = message.outcome(false);
                self.refuse_outcome(outcome);
                return Ok(false);
            }
        };
        let mut chosen = plan.clone();
        // Work keeps the step it started with, even if another becomes nearer.
        if let (BoundaryPlan::Building { step, .. }, prepare::PreparedEdit::Building(fitting)) = (chosen.as_mut(), &boundary.edit) {
            *step = Some(fitting.step.clone());
        }
        let actor = core.state.physical.entities.get(&envelope.actor_id).ok_or(ExecutionError::MissingActor)?;
        let from = actor.supported_position().ok_or(ExecutionError::InvalidPosition)?;
        let body = actor.travel_body_profile().into_owned();
        let centre = boundary.work_points.first().ok_or(ExecutionError::Invariant)?.point;
        // A builder may start from inside the wall they are about to raise. The
        // work itself checks for people again, once they have stepped away.
        let raised = match boundary.edit {
            prepare::PreparedEdit::Camp(_) => boundary.fitted_pieces,
            prepare::PreparedEdit::Building(_) => 0,
        };
        let ground = core.state.installed.geometry.spatial.surfaces.iter().find(|patch| patch.id == plan.site().surface_id);
        let grounded = boundary.supports.iter().all(|post| ground.is_some_and(|patch| {
            (patch.min_x..=patch.max_x).contains(&post.point.x) && (patch.min_z..=patch.max_z).contains(&post.point.z)
        }));
        let mut question = GeometryQueries::new(self.binding);
        if let BoundaryPlan::Grounded { root_id: None, site, .. } = plan.as_ref() {
            let mut lookup = site.clone();
            lookup.x = centre.x;
            lookup.z = centre.z;
            let Some(visible) = crate::hearth::site::sight_to_site(
                &core.state.installed, actor, &lookup, &self.budget,
            )? else { self.refuse(&copy().obstructed); return Ok(false); };
            question.sight.push(visible);
        }
        question.physical_standing_prefix = boundary.supports.len();
        question.standing.extend(boundary.supports);
        question.solid_spaces.push(boundary.solid);
        question.routing = self.planning_scope(core)?;
        let reach = core.state.installed.movement.interaction_radius();
        let mut points = Vec::new();
        for candidate in boundary.work_points {
            let Some(ray) = crate::commands::gate_handle_ray(actor, candidate.stance.point(), candidate.point, reach)
            else { continue; };
            question.standing.push(StandingQuery { point: candidate.stance.clone(), body: body.clone() });
            question.movement_rays.push(ray);
            question.routes.push(RouteQuery::Surface { from: from.clone(), to: candidate.stance.clone(), body: body.clone() });
            points.push(candidate);
        }
        let pending = PendingBoundary {
            points,
            work: BoundaryWork { plan: *chosen, physical_life: actor.physical_life().unwrap_or_default(),
                point: None, lowered_source: boundary.lowered_source.map(str::to_owned), materials: boundary.materials },
            seconds: boundary.seconds,
            grounded,
            lacking: boundary.lacking.map(|message| message.outcome(false)),
            _storage: boundary._funding,
        };
        if raised > 0 && !crate::movement::clear_construction_space(
            core, centre, &question.solid_spaces[0].pieces[..raised], &self.budget,
        )? {
            self.refuse(&copy().obstructed);
            return Ok(false);
        }
        self.reserve(question.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        question.binding.serial = core.journal.next_provider_serial()?;
        self.binding = question.binding;
        self.queries = Some(question);
        self.boundary = Some(pending);
        self.phase = Phase::BoundaryGeometry;
        Ok(true)
    }

    pub(super) fn boundary_geometry(
        &mut self, core: &mut CoreMutation<'_>, answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let PendingBoundary { points, mut work, seconds, grounded, lacking, mut _storage } =
            self.boundary.take().ok_or(ExecutionError::Invariant)?;
        let contacts = points.len();
        let supports = answer.standing.len().checked_sub(contacts).ok_or(ExecutionError::Invariant)?;
        let blocked = answer.sight.contains(&false) || answer.solid_spaces != [true];
        if blocked || answer.standing[..supports].contains(&false) {
            // Posts are part of the checked space, so clear posts that still fail stand on uneven
            // ground. Past the edge of the patch, the next slope also counts as something solid.
            let code = if blocked && grounded { "in-the-way" } else { "not-level" };
            self.refuse(place_refusal(core.state, &work.plan, code));
            return self.drive(core, None);
        }
        let eligible = points.into_iter().zip(answer.routes)
            .zip(answer.standing.into_iter().skip(supports)).zip(answer.movement_rays)
            .filter_map(|(((candidate, route), clear), obstruction)| {
                (clear && obstruction.is_none()).then_some((
                    WorkCandidate { stance: candidate.stance, contact: WorkContact::Point(candidate.point) },
                    route,
                ))
            });
        let route = choose_work_route(eligible, &self.budget)?;
        if let Some(lacking) = lacking && !matches!(route, WorkRoute::NoRoute) {
            self.refuse_outcome(lacking);
            return self.drive(core, None);
        }
        let id = self.command.envelope().id.clone();
        let action = match route {
            WorkRoute::Reached(WorkCandidate { stance, contact: WorkContact::Point(point) }, path) => {
                work.point = Some(point);
                let mut action = Action::construct(id, Some(stance), work, seconds);
                action.path = path;
                action
            }
            WorkRoute::Choosing { mut approach, request, _funding } => {
                let actor = core.state.physical.entities.get(self.actor_id())
                    .ok_or(ExecutionError::MissingActor)?;
                approach.grip_height = Some(actor.body_profile().interaction_height);
                let mut action = Action::construct(id, None, work, seconds);
                action.choose_work_approach(approach, request);
                _storage.merge(_funding)?;
                action
            }
            WorkRoute::NoRoute => {
                self.refuse(place_refusal(core.state, &work.plan, "out-of-reach"));
                return self.drive(core, None);
            }
            WorkRoute::Unavailable => {
                self.refuse_outcome(WorkRoute::unavailable(core.state));
                return self.drive(core, None);
            }
            WorkRoute::Reached(..) => return Err(ExecutionError::Invariant),
        };
        _storage.resize(action.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.action = Some(action);
        self.action_storage = Some(_storage);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    pub(super) fn prepare_boundary_view(&mut self, core: &CoreMutation<'_>) -> Result<(), ExecutionError> {
        let NativeCommand::Construction { plan, .. } = &self.command else { return Err(ExecutionError::Invariant); };
        let (family, _, _) = plan.family();
        let family = core.state.installed.retained.structures.get(family).ok_or(ExecutionError::Invariant)?;
        let label = match (plan.as_ref(), &family.rules) {
            (BoundaryPlan::Grounded { steps, .. }, crate::assembly::family::FamilyRules::Boundary(rules)) =>
                steps.first().and_then(|step| rules.labels.get(step.operation())),
            (BoundaryPlan::Building { .. }, crate::assembly::family::FamilyRules::Building(rules)) => Some(&rules.name),
            _ => None,
        }.ok_or(ExecutionError::Invariant)?;
        self.view_reservation = Some(self.budget.reserve(label.len())?);
        self.view = Some(ActivityView {
            name: JsText::from(label.as_str()), actor: None, tool: None, target: None,
            facts: Vec::new(), children: None, result: None,
        });
        Ok(())
    }
}
