//! Order someone to work on a tree, a stump or a rock: check it, choose where to stand
//! and start walking. For a tree, where the feller stands decides where it falls, so
//! sides that would drop it on a building are left out here.
//! docs/projects/destructible-environment-tech-design.md#the-command
use super::*;
use crate::geometry::PlacementStance;
use crate::scenery::{self, Binding, Manner, SceneryObject};
use crate::state::{WorkCandidate, WorkContact, WorkRoute, choose_work_route};

impl CommandCursor {
    /// The object with its work, or the sentence that says why there is none.
    fn scenery_target<'w>(
        &self,
        core: &'w CoreMutation<'_>,
        installed: &'w crate::simulation::InstalledWorld,
    ) -> Result<Result<(SceneryObject<'w, 'w>, Manner), Outcome>, ExecutionError> {
        let NativeCommand::WorkScenery { target_id, manner, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let Some(rules) = scenery::rules(installed) else {
            let ordinary = installed.ordinary_actions.value();
            return Ok(Err(ordinary.not_applicable.outcome(false)));
        };
        let Some(object) = scenery::object(installed, &core.state.physical, target_id) else {
            return Ok(Err(rules.refusals.unavailable.outcome(false)));
        };
        Ok(if object.falling() {
            Err(rules.refusals.falling.outcome(false))
        } else if object.kind.work.is_none() {
            Err(rules.refusals.unavailable.outcome(false))
        } else {
            Ok((object, *manner))
        })
    }

    pub(super) fn prepare_scenery(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let installed = core.state.installed.clone();
        let (object, manner) = match self.scenery_target(core, &installed)? {
            Ok(target) => target,
            Err(refusal) => {
                self.refuse_outcome(refusal);
                return Ok(false);
            }
        };
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let work = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let actor = core.state.physical.entities.get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let Some(from) = actor.supported_position().filter(|_| {
            installed.retained.item_handling_read.can_handle(&actor.ordinary_body_profile().id)
        }) else {
            self.refuse(&installed.ordinary_actions.value().not_applicable);
            return Ok(false);
        };
        if scenery::speed(core.state, self.actor_id(), work, manner)?.is_none() {
            self.refuse_outcome(outcome(false, &rules.refusals.needs_tool_code, &work.needs));
            return Ok(false);
        }
        let stances = scenery::work_points(core.state, actor, &Binding {
            target: object.original.id.clone(),
            kind: object.kind_id.into(),
            point: None,
            manner,
        })?;
        if stances.is_empty() {
            self.refuse(match manner {
                Manner::Swing => &rules.refusals.far,
                Manner::Steady if work.falls.is_some() => &rules.refusals.building,
                _ => &rules.refusals.unreachable,
            });
            return Ok(false);
        }
        let body = actor.travel_body_profile();
        let storage = self.budget.reserve(stances.len().checked_mul(
            size_of::<PlacementStance>() + size_of::<StandingQuery>() + size_of::<RouteQuery>()
                + size_of::<crate::geometry::SightRay>() + 3 * from.surface_id.len() + 256
                + 2 * body.id.len(),
        ).ok_or(ExecutionError::Capacity)?)?;
        let reach = installed.movement.interaction_radius();
        let mut query = GeometryQueries::new(self.binding);
        for stance in &stances {
            query.standing.push(StandingQuery {
                point: stance.stance.clone(),
                body: body.as_ref().clone(),
            });
            query.movement_rays.push(
                super::gate::handle_ray(actor, stance.stance.point(), stance.point, reach)
                    .ok_or(ExecutionError::Invariant)?,
            );
        }
        query.routing = self.planning_scope(core)?;
        query.binding.serial = core.journal.next_provider_serial()?;
        self.binding = query.binding;
        self.queries = Some(query);
        self.work_stances = Some((stances, storage));
        self.phase = Phase::SceneryStances;
        Ok(true)
    }

    pub(super) fn scenery_stances(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let routing = self.queries.take().ok_or(ExecutionError::Invariant)?.routing;
        let (stances, storage) = self.work_stances.take().ok_or(ExecutionError::Invariant)?;
        let actor = core.state.physical.entities.get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let from = actor.supported_position().ok_or(ExecutionError::Invariant)?;
        let body = actor.travel_body_profile().into_owned();
        let stances: Vec<_> = stances.into_iter()
            .zip(answer.standing)
            .zip(answer.movement_rays)
            .filter(|((_, stands), blocked)| *stands && blocked.is_none())
            .map(|((stance, _), _)| stance)
            .collect();
        if stances.is_empty() {
            return self.refuse_unreachable(core);
        }
        let mut query = GeometryQueries::new(self.binding);
        query.routing = routing;
        query.routes.extend(stances.iter().map(|stance| RouteQuery::Surface {
            from: from.clone(),
            to: stance.stance.clone(),
            body: body.clone(),
        }));
        query.binding.serial = core.journal.next_provider_serial()?;
        self.binding = query.binding;
        self.queries = Some(query);
        self.work_stances = Some((stances, storage));
        self.phase = Phase::SceneryRoute;
        Ok(Progress::Geometry)
    }

    pub(super) fn scenery_route(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let (stances, _storage) = self.work_stances.take().ok_or(ExecutionError::Invariant)?;
        let eligible = stances.into_iter().zip(answer.routes).map(|(stance, route)| {
            (WorkCandidate { stance: stance.stance, contact: WorkContact::Point(stance.point) }, route)
        });
        let (stance, point, path, choosing) = match choose_work_route(eligible, &self.budget)? {
            WorkRoute::Reached(WorkCandidate { stance, contact: WorkContact::Point(point) }, path) => {
                (Some(stance), Some(point), path, None)
            }
            WorkRoute::Choosing { approach, request, _funding } => {
                (None, None, Vec::new(), Some((approach, request, _funding)))
            }
            WorkRoute::NoRoute => return self.refuse_unreachable(core),
            WorkRoute::Unavailable => {
                self.refuse_outcome(WorkRoute::unavailable(core.state));
                return self.drive(core, None);
            }
            WorkRoute::Reached(..) => return Err(ExecutionError::Invariant),
        };
        let installed = core.state.installed.clone();
        let (object, manner) = self.scenery_target(core, &installed)?
            .map_err(|_| ExecutionError::Invariant)?;
        let work = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let actor = core.state.physical.entities.get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let speed = scenery::speed(core.state, &actor.id, work, manner)?
            .ok_or(ExecutionError::Invariant)?;
        let mut seconds = object.seconds_left(work, speed);
        if manner == Manner::Swing {
            let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
            seconds = seconds.min(rules.swing_seconds);
        }
        let mut action = Action::work_scenery(
            self.command.envelope().id.clone(),
            stance,
            Binding {
                target: object.original.id.clone(),
                kind: object.kind_id.into(),
                point,
                manner,
            },
            seconds,
        );
        let mut storage = self.budget.reserve(0)?;
        if let Some((mut approach, request, funding)) = choosing {
            approach.grip_height = Some(actor.body_profile().interaction_height);
            action.choose_work_approach(approach, request);
            storage.merge(funding)?;
        } else {
            action.path = path;
        }
        storage.resize(action.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.action_storage = Some(storage);
        self.action = Some(action);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    fn refuse_unreachable(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        self.refuse(&rules.refusals.unreachable);
        self.drive(core, None)
    }

    pub(super) fn prepare_scenery_view(
        &mut self,
        core: &CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        let installed = core.state.installed.clone();
        let name: crate::text::JsText = match self.scenery_target(core, &installed)? {
            Ok((object, _)) => {
                object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?.title.as_str().into()
            }
            Err(refusal) => refusal.message,
        };
        self.view_reservation = Some(self.budget.reserve(name.storage_bytes())?);
        self.view = Some(ActivityView {
            name,
            actor: None,
            tool: None,
            target: None,
            facts: Vec::new(),
            children: None,
            result: None,
        });
        Ok(())
    }

    pub(super) fn scenery_started(
        &mut self,
        core: &mut CoreMutation<'_>,
        actor: &str,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let (object, _) = self.scenery_target(core, &installed)?
            .map_err(|_| ExecutionError::Invariant)?;
        let work = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let starts: crate::text::JsText = work.starts.as_str().into();
        // Record non-falling supply sites (rock, clay, ore, mine layers) so the
        // worker can walk back or share directions later via RememberedPlaces.
        if work.falls.is_none() && !work.products.is_empty() {
            let point = core
                .state
                .physical
                .entities
                .get(actor)
                .and_then(|entity| entity.actor.as_ref())
                .and_then(|state| state.action.as_ref())
                .and_then(|action| action.destination.as_ref().map(|d| d.physical().clone()))
                .or_else(|| object.foot(&installed));
            if let Some(point) = point {
                let target = object.original.id.clone();
                let label: crate::text::JsText = object.kind.name.as_str().into();
                let label = label.slice(0..label.units_len().min(120));
                let _custody = self.budget.reserve(
                    crate::host::retained_size::heap_sum([
                        target.len(),
                        point.surface_id.len(),
                        label.storage_bytes(),
                        120 * 16,
                    ])
                    .ok_or(ExecutionError::Capacity)?,
                )?;
                core.physical().remember_scenery_sighting(
                    actor,
                    &target,
                    point,
                    label,
                    installed.agency_limits.places,
                )?;
            }
        }
        self.work_started(core, actor, "work-scenery", starts)
    }
}
