//! Prepare the same finite placement for preview and execution. Geometry and
//! grant evidence lead to one exact action; a preview publishes no hold.
use super::*;
use crate::activity::{ActivityDetail, ActivityFact, ActivityScalar};
use crate::geometry::{NavigationResult, PlacementClearance, PlacementStance};
use crate::hearth::{self as placement, MaterialSelection};
use crate::text::JsText;
use crate::state::{
    NavigationRequest, WorkApproach, WorkCandidate, WorkContact, WorkRoute,
    choose_work_route,
};

#[derive(Default)]
pub(super) struct PreparedHearth {
    geometry: Option<ByteReservation>,
    selection: Option<MaterialSelection>,
    stances: Vec<PlacementStance>,
    stance_storage: Option<ByteReservation>,
    pending: Option<(WorkApproach, NavigationRequest)>,
}

impl CommandCursor {
    pub(super) fn prepare_hearth(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::PlaceHearth {
            envelope,
            definition,
            site,
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let Some(definition) = installed
            .retained
            .hearths
            .get(&definition.id)
            .filter(|d| &d.pin == definition)
        else {
            self.refuse(&placement::messages().unavailable_definition);
            return Ok(false);
        };
        if !placement::wall::valid_site(&definition.definition, site) {
            self.refuse(&placement::messages().unavailable_definition);
            return Ok(false);
        }
        if !installed.geometry.travel.dry_leg(site, site) {
            self.refuse(&placement::messages().water);
            return Ok(false);
        }
        if definition.definition.wall.is_some()
            && core.state.physical.structures.as_ref()
                .and_then(|scene| scene.walls()).is_some_and(|walls| walls.full())
        {
            self.refuse(&placement::messages().too_much_wall);
            return Ok(false);
        }
        if installed.hearth_placement.is_none()
            || !installed
                .retained
                .item_handling_read
                .can_handle(&actor.ordinary_body_profile().id)
            || actor.supported_position().is_none()
        {
            self.refuse(&placement::messages().unavailable);
            return Ok(false);
        }
        // The last section of a wall hides the foot of the next one, but not its top.
        let mut seen = site.clone();
        if definition.definition.wall.is_some() {
            seen.y += definition.definition.height_metres;
        }
        let Some(sight) = placement::site::sight_to_site(&installed, actor, &seen, &self.budget)?
        else {
            self.refuse(&placement::messages().not_visible);
            return Ok(false);
        };
        let (volume, stances, custody) = placement::site::placement_geometry(
            core,
            &envelope.actor_id,
            &definition.definition,
            site,
            None,
            &self.budget,
        )?;
        let routing = self.planning_scope(core)?;
        let question = self.question(core, Phase::HearthGeometry)?;
        question.routing = routing;
        question.sight.push(sight);
        question.placement_volumes.push(volume);
        question.placement_stances.push(stances);
        self.hearth = Some(PreparedHearth {
            geometry: Some(custody),
            ..Default::default()
        });
        Ok(true)
    }

    pub(super) fn hearth_geometry(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let routing = self.queries.take().ok_or(ExecutionError::Invariant)?.routing;
        let mut prepared = self.hearth.take().ok_or(ExecutionError::Invariant)?;
        prepared.geometry = None;
        let messages = placement::messages();
        let visible = answer.sight.pop().ok_or(ExecutionError::Invariant)?;
        let clearance = answer
            .placement_volumes
            .pop()
            .ok_or(ExecutionError::Invariant)?;
        let problem = if !visible {
            Some(&messages.not_visible)
        } else {
            match clearance {
                PlacementClearance::Clear => None,
                PlacementClearance::Unsupported => Some(&messages.support),
                PlacementClearance::Blocked => Some(&messages.blocked),
                PlacementClearance::Occupied => Some(&messages.occupied),
            }
        };
        if let Some(problem) = problem {
            self.refuse(problem);
            return self.drive(core, None);
        }
        let NativeCommand::PlaceHearth {
            envelope,
            definition,
            site,
            review_digest,
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let meaning = installed
            .retained
            .hearths
            .get(&definition.id)
            .ok_or(ExecutionError::Invariant)?;
        let selection = placement::select_materials(
            core,
            &envelope.actor_id,
            &meaning.definition,
            site,
            &self.budget,
        )?;
        if let MaterialSelection::Ready { stones, .. } = &selection
            && stones.iter().any(|stone| stone.claim_revision.is_some())
        {
            let (review, storage) = placement::prepare_review(
                core.state, &envelope.actor_id, definition, site, stones, &self.budget,
            )?;
            if self.options.preview {
                self._reservation.merge(storage)?;
                self.hearth_review = Some(review);
            } else if review_digest.as_deref() != Some(review.digest.as_str()) {
                let message = crate::property::review_claim();
                self.reserve(message.len() + 32)?;
                self.outcome = Some(outcome(false, "review-property", message));
                self.phase = Phase::Done;
                return self.drive(core, None);
            }
        } else if review_digest.is_some() && !self.options.preview {
            // A reviewed command cannot silently substitute a different lot.
            self.refuse(&messages.changed_material);
            return self.drive(core, None);
        }
        match selection {
            MaterialSelection::Incomplete => self.refuse(&messages.scan_incomplete),
            MaterialSelection::Insufficient { input, found } => match core.journal.material_gather.scope()? {
                crate::construction_gather::ConstructionScope::Ordinary => {
                    let need = &meaning.definition.inputs[input];
                    let name = &installed.retained.items.get(&need.definition.id)
                        .ok_or(ExecutionError::Invariant)?.named.name;
                    let copy = &messages.missing_material;
                    self.reserve(64 + copy.code.len() + 2 * name.storage_bytes() + copy.message.len())?;
                    let mut refusal = copy.outcome(false);
                    refusal.message = crate::text::substitute_fields(
                        &copy.message,
                        &[
                            ("need", need.quantity.to_string().as_str().into()),
                            ("material", (&name.first_case(false)).into()),
                            ("have", found.to_string().as_str().into()),
                        ],
                    );
                    self.outcome = Some(refusal);
                    self.phase = Phase::Done;
                }
                crate::construction_gather::ConstructionScope::Restricted => {
                    self.refuse(&messages.permission)
                }
            },
            selection => {
                let mut stances = answer
                    .placement_stances
                    .pop()
                    .ok_or(ExecutionError::Invariant)?;
                // Nobody chooses to stand on a wall while there is ground beside it.
                let ground = core.state.travel();
                let open = |stance: &PlacementStance| {
                    let at = &stance.stance;
                    ground.slowed_within([at.x, at.z, at.x, at.z]).is_empty()
                };
                if stances.iter().any(open) {
                    stances.retain(open);
                }
                if stances.is_empty() {
                    self.refuse(&messages.stance);
                } else {
                    let actor = core
                        .state
                        .physical
                        .entities
                        .get(&envelope.actor_id)
                        .ok_or(ExecutionError::MissingActor)?;
                    let from = actor
                        .supported_position()
                        .ok_or(ExecutionError::InvalidPosition)?;
                    let profile = actor.travel_body_profile().into_owned();
                    let extra = stances.heap_bytes().ok_or(ExecutionError::Capacity)?
                        + stances.len()
                            * (size_of::<RouteQuery>() + from.surface_id.len() + profile.id.len())
                        + stances
                            .iter()
                            .map(|s| s.stance.surface_id.len())
                            .sum::<usize>();
                    let storage = self.budget.reserve(extra)?;
                    let query = self.question(core, Phase::HearthRoutes)?;
                    query.routing = routing;
                    query
                        .routes
                        .try_reserve_exact(stances.len())
                        .map_err(|_| ExecutionError::Capacity)?;
                    query
                        .routes
                        .extend(stances.iter().map(|stance| RouteQuery::Surface {
                            from: from.clone(),
                            to: stance.stance.clone(),
                            body: profile.clone(),
                        }));
                    prepared.selection = Some(selection);
                    prepared.stances = stances;
                    prepared.stance_storage = Some(storage);
                    self.hearth = Some(prepared);
                    return Ok(Progress::Geometry);
                }
            }
        }
        self.drive(core, None)
    }

    pub(super) fn hearth_routes(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let routing = self.queries.take().ok_or(ExecutionError::Invariant)?.routing;
        let mut prepared = self.hearth.take().ok_or(ExecutionError::Invariant)?;
        let eligible = std::mem::take(&mut prepared.stances).into_iter()
            .zip(answer.routes).map(|(candidate, route)| (
                WorkCandidate { stance: candidate.stance, contact: WorkContact::Point(candidate.point) },
                route,
            ));
        match choose_work_route(eligible, &self.budget)? {
            WorkRoute::Reached(WorkCandidate { stance, contact: WorkContact::Point(point) }, path) =>
                self.accept_hearth(core, prepared, PlacementStance { stance, point }, path),
            WorkRoute::Choosing { approach, request, _funding } => {
                if self.options.preview {
                    self.reserve(64)?;
                    let mut outcome = placement::messages().available.outcome(true);
                    outcome.code = "hearth-route-on-start".into();
                    self.outcome = Some(outcome);
                    self.phase = Phase::Prepared;
                    return self.drive(core, None);
                }
                prepared.stance_storage = Some(_funding);
                self.ask_hearth_route(core, prepared, approach, request, routing)
            }
            WorkRoute::NoRoute => {
                self.refuse(&placement::messages().stance);
                self.drive(core, None)
            }
            WorkRoute::Unavailable => self.hearth_route_unavailable(core),
            WorkRoute::Reached(..) => Err(ExecutionError::Invariant),
        }
    }

    fn ask_hearth_route(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut prepared: PreparedHearth,
        approach: WorkApproach,
        request: NavigationRequest,
        routing: crate::geometry::RoutingScope,
    ) -> Result<Progress, ExecutionError> {
        let actor_id = self.actor_id().to_owned();
        let budget = self.budget.clone();
        let storage = budget.reserve(
            size_of::<NavigationRequest>() + request.heap_bytes().ok_or(ExecutionError::Capacity)?,
        )?;
        // The fresh command reruns placement-stance checks before using a route.
        // Asking the mesh worker to check grip again would use a different ray
        // rule and could reject a stance that passed placement checks.
        let query = self.question(core, Phase::HearthNavigation)?;
        query.routing = routing;
        query.bind_deferred_origin(core.state, &actor_id, &budget)?;
        query.navigation.push(request.clone());
        prepared.geometry = Some(storage);
        prepared.pending = Some((approach, request));
        self.hearth = Some(prepared);
        Ok(Progress::Geometry)
    }

    pub(super) fn hearth_navigation(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let mut prepared = self.hearth.take().ok_or(ExecutionError::Invariant)?;
        prepared.geometry = None;
        let (approach, request) = prepared.pending.take().ok_or(ExecutionError::Invariant)?;
        let answer = answer.navigation.pop().ok_or(ExecutionError::Invariant)?;
        match answer.result {
            NavigationResult::Reached { path, .. } => {
                let selected = approach.matched(
                    &request, answer.candidate.ok_or(ExecutionError::Invariant)?, &path,
                ).ok_or(ExecutionError::Invariant)?;
                let WorkContact::Point(point) = selected.contact else {
                    return Err(ExecutionError::Invariant);
                };
                self.accept_hearth(core, prepared, PlacementStance { stance: selected.stance.clone(), point }, path)
            }
            NavigationResult::NoRoute { .. } | NavigationResult::InvalidEndpoint { .. }
                if !approach.incomplete =>
            {
                self.refuse(&placement::messages().stance);
                self.drive(core, None)
            }
            _ => self.hearth_route_unavailable(core),
        }
    }

    fn hearth_route_unavailable(
        &mut self, core: &mut CoreMutation<'_>,
    ) -> Result<Progress, ExecutionError> {
        self.refuse_outcome(WorkRoute::unavailable(core.state));
        self.drive(core, None)
    }

    fn accept_hearth(
        &mut self,
        core: &mut CoreMutation<'_>,
        prepared: PreparedHearth,
        stance: PlacementStance,
        path: Vec<SurfacePoint>,
    ) -> Result<Progress, ExecutionError> {
        let NativeCommand::PlaceHearth {
            envelope,
            definition,
            site,
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let Some(MaterialSelection::Ready {
            grant,
            stones,
            mut custody,
        }) = prepared.selection
        else {
            return Err(ExecutionError::Invariant);
        };
        let actor = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let installed = &core.state.installed;
        let meaning = installed
            .retained
            .hearths
            .get(&definition.id)
            .ok_or(ExecutionError::Invariant)?;
        custody.resize(
            custody.bytes()
                + definition.heap_bytes().ok_or(ExecutionError::Capacity)?
                + path.heap_bytes().ok_or(ExecutionError::Capacity)?
                + site.surface_id.len()
                + stance.stance.surface_id.len()
                + envelope.id.len()
                + 256,
        )?;
        let mut action = Action::place_hearth(
            envelope.id.clone(),
            stance.stance,
            placement::Binding {
                definition: definition.clone(),
                site: site.clone(),
                point: stance.point,
                physical_life: actor.physical_life().unwrap_or_default(),
                stones,
            },
            grant,
            meaning.definition.work_seconds,
        );
        action.path = path;
        self.action = Some(action);
        self.action_storage = Some(custody);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    pub(super) fn prepare_hearth_view(
        &mut self,
        core: &CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        let NativeCommand::PlaceHearth { definition, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let definition = &core
            .state
            .installed
            .retained
            .hearths
            .get(&definition.id)
            .ok_or(ExecutionError::Invariant)?
            .definition;
        let items = &core.state.installed.retained.items;
        let mut materials: JsText = "".into();
        let _materials = self.budget.reserve(definition.inputs.iter().try_fold(0, |bytes, input| {
            Some(bytes + 32 + 4 * items.get(&input.definition.id)?.named.name.storage_bytes())
        }).ok_or(ExecutionError::Invariant)?)?;
        for input in &definition.inputs {
            if !materials.is_empty() {
                materials.push_str(", ");
            }
            materials.push_str(&format!("{} ", input.quantity));
            materials.push_text(&items.get(&input.definition.id).ok_or(ExecutionError::Invariant)?.named.name);
        }
        let copy = &placement::messages().activity;
        let mut custody = self.budget.reserve(
            1024 + definition.action_label.storage_bytes()
                + definition.help.storage_bytes()
                + 3 * materials.storage_bytes(),
        )?;
        let fact = |name: &JsText, text| ActivityFact {
            name: name.clone(),
            value: ActivityDetail::Scalar(ActivityScalar::String(text)),
            critical: true,
            sentence: None,
        };
        let work_time = JsText::from(ryu_js::Buffer::new().format_finite(definition.work_seconds));
        let view = ActivityView {
            name: definition.action_label.clone(),
            actor: None,
            tool: None,
            target: None,
            facts: vec![
                fact(
                    &copy.material_name,
                    JsText::concat(&[&materials, &copy.material_suffix]),
                ),
                fact(
                    &copy.work_name,
                    JsText::concat(&[&work_time, &copy.work_suffix]),
                ),
                fact(&copy.placement_name, definition.help.clone()),
            ],
            children: None,
            result: None,
        };
        custody.resize(view.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        self.view = Some(view);
        self.view_reservation = Some(custody);
        Ok(())
    }

    pub(super) fn hearth_started(
        &mut self,
        core: &mut CoreMutation<'_>,
        actor: &str,
    ) -> Result<Progress, ExecutionError> {
        let NativeCommand::PlaceHearth { definition, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let installed = core.state.installed.clone();
        let definition = &installed
            .retained
            .hearths
            .get(&definition.id)
            .ok_or(ExecutionError::Invariant)?
            .definition;
        let text = definition.activity_text.clone();
        self.work_started(core, actor, "place-hearth", text)
    }

    /// Say what someone begins, to everyone who can see it.
    pub(super) fn work_started(
        &mut self,
        core: &mut CoreMutation<'_>,
        actor: &str,
        action: &str,
        text: JsText,
    ) -> Result<Progress, ExecutionError> {
        let installed = core.state.installed.clone();
        let kind = &installed.ordinary_actions.value().action_started_event;
        let _temporary = self.budget.reserve(
            512 + 3 * actor.len() + kind.len() + 2 * text.storage_bytes(),
        )?;
        let event = core.stage_event(EventEmissionIntent {
            event_type: kind.clone(),
            text: EmissionText::Narration(Narration {
                parts: vec![
                    NarrationPart::Participant {
                        entity_id: actor.to_owned(),
                        role: PersonRole::Subject,
                        article: None,
                    },
                    NarrationPart::Literal(" ".into()),
                    NarrationPart::Literal(text),
                ],
            }),
            audience: AudienceSelection::Physical,
            source_id: Some(actor.to_owned()),
            target_id: None,
            data: Some(IndexMap::from([(
                "actionType".into(),
                crate::reception::EventScalar::Text(action.into()),
            )])),
            scope: EventScope::External,
            origin: None,
            exposure: None,
        })?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::AfterDeparture;
        Ok(Progress::Occurrence(event))
    }
}
