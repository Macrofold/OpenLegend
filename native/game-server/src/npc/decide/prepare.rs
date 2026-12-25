use super::{Work, ensure_running};
use crate::{
    boot::CurrentServer,
    decision_dispatch::CallFailure,
    decision_render::{
        BoundAttention, BoundSchema, ObservationReference, OfferedAction, PreparedPrompt, ResponseReferences,
        fit_observation_references,
    },
    world::WorldError,
};
use openlegend_simulation::{
    attention::AttentionRelationFamily,
    capture::{
        NpcActionOrdinal, NpcAliasOrdinal, NpcBindingPurpose as ProjectionPurpose,
        NpcCatalogueSource, NpcEntityAlias, NpcEntityOrdinal, NpcPersonalEvidence,
    },
    encoding::{json_record, json_record_len, sha256_hex},
    experience::{LiteralReference, PersonalSourceKind},
    host::{ByteBudget, ByteReservation, CapacityError},
    narration::{NameArticle, name_phrase, native_text},
    reception::{
        AttributeDisplay, AttributeKnowledge, ExperienceModality, KnowledgeDocument,
        KnowledgeOrigin, ObserverSubject, TriggerKind,
    },
    records::SqlCell,
    runtime::{
        NpcActivityFacts, RuntimeError, RuntimeNpcBindingInput, RuntimeNpcConsumer,
        RuntimeNpcFeelings, RuntimeNpcGuardThreat, RuntimeNpcObservedBody,
        RuntimeNpcPersonalSource as PersonalSource, RuntimeNpcPersonalSources as PersonalSources,
        RuntimeNpcRead, RuntimeNpcRememberedMove, RuntimeNpcResponseTicket, RuntimeNpcSelf, RuntimeNpcSelfPrompt,
        RuntimeNpcRelationNotice, ScheduleGoalReview,
    },
    state::Goal,
    text::JsText,
    values::AttributeValue,
};
use serde::Serialize;
use serde_json::{Value, json};
use std::{
    borrow::Cow,
    collections::{HashMap, hash_map::Entry},
    fmt::Write as _,
    sync::Arc,
};

mod appraisal;
mod coarse_sight;
mod identity;
mod recall;
pub(in crate::npc) mod reflection;
mod thought;
pub(super) type ReceivedFrame = Arc<openlegend_simulation::runtime::RuntimeNpcDecisionFrame>;
pub(super) use recall::{Collected, RecallReview, collect};

pub(super) struct Prepared {
    pub(super) through: u64,
    pub(super) addressed: bool,
    pub(super) speech_trigger: bool,
    pub(super) route: PreparedPrompt,
    pub(super) generation_remaining: usize,
    pub(super) review_walks: bool,
    pub(super) context: Projection,
    pub(super) ticket: Arc<RuntimeNpcResponseTicket>,
    pub(super) frame: ReceivedFrame,
    _projection: ByteReservation,
}

impl Prepared {
    pub(super) fn append_route_context(&mut self) -> Result<(), CallFailure> {
        if let Some(sight) = self.context.coarse_sight_rows()? {
            self.route.append_coarse_sight(sight, None).map_err(super::generation_failure)?;
        }
        self.route.append_blocked_methods(self.ticket.decision_read(), None)
            .map_err(super::generation_failure)
    }

    /// Take one optional native snapshot for generation. A read-only follow-up
    /// keeps it with the accepted read and can use the same destination handles.
    pub(super) async fn prepare_remembered_places(
        &self,
        game: &CurrentServer,
    ) -> Result<(), CallFailure> {
        if self.ticket.remembered_moves_prepared()
            || !game
                .cognition
                .can_offer_remembered_places(self.context.speaks, self.context.expressions)
        {
            return Ok(());
        }
        let ticket = Arc::clone(&self.ticket);
        match game
            .world
            .capture(move |session| session.prepare_npc_remembered_places(&ticket))
            .await
        {
            Ok(()) => Ok(()),
            // An undisclosed optional catalogue leaves the normal reply available.
            Err(error) if error.is_admission_refusal() => Ok(()),
            Err(error) => Err(binding_failure(error).at("remembered-place-preparation")),
        }
    }

    /// Reuse the existing funded place catalogue as optional learned walks.
    /// Ordinary immediate actions keep their place in the choice budget.
    pub(super) async fn offer_remembered_walks(
        &mut self,
        game: &CurrentServer,
    ) -> Result<bool, CallFailure> {
        let Some(transition) = self.ticket.remembered_walk_mode() else {
            return Ok(false);
        };
        let work = if transition == "replace" {
            " Give up my blocked step and walk there instead."
        } else {
            " Queue without interrupting current work."
        };
        self.prepare_remembered_places(game).await?;
        let mut places = self.ticket.remembered_move_choices();
        let maximum = places.len();
        if maximum == 0 {
            return Ok(false);
        }
        let bytes = places.try_fold(0usize, |bytes, choice| {
            // The temporary rows and final offer list briefly coexist.
            bytes
                .checked_add(2 * std::mem::size_of::<NativeOffer>() + choice.id.len() + 512)?
                .checked_add(choice.request.storage_bytes().checked_mul(12)?)
        }).ok_or_else(|| capacity(CapacityError))?;
        let Ok(mut custody) = game.host.budget().reserve(bytes) else {
            return Ok(false);
        };
        let mut walks = Vec::new();
        if walks.try_reserve_exact(maximum).is_err() {
            return Ok(false);
        }
        walks.extend(
            self.ticket.remembered_walk_choices().map(|(choice, distance)| {
                let mut caption = format!("{} Straight-line distance about {distance:.1} m.", prompt_text(choice.request));
                if let Some(seconds) = choice.walking_seconds {
                    let basis = if choice.walking_route { "on my current route" } else { "as a rough straight-line estimate" };
                    write!(caption, " About {seconds} game seconds {basis}, before delays.")
                        .expect("writing to String is infallible");
                }
                caption.push_str(work);
                NativeOffer {
                    id: choice.id.into(),
                    caption,
                    no_intervention: false,
                    transition,
                    remembered_walk: true,
                }
            }),
        );
        if !self.route
            .append_remembered_action_hint(
                walks.iter().map(|offer| offer.caption.as_str()),
            )
            .map_err(super::generation_failure)?
        {
            return Ok(false);
        }
        let offers = &mut self.context.offers;
        let previous_capacity = offers.capacity();
        offers.try_reserve_exact(walks.len()).map_err(|_| capacity(CapacityError))?;
        let bytes = walks.iter().try_fold(
            (offers.capacity() - previous_capacity) * std::mem::size_of::<NativeOffer>(),
            |bytes, offer| bytes.checked_add(offer.id.capacity())?.checked_add(offer.caption.capacity()),
        ).ok_or_else(|| capacity(CapacityError))?;
        offers.extend(walks);
        custody.resize(bytes).map_err(capacity)?;
        self._projection.merge(custody).map_err(capacity)?;
        Ok(true)
    }
}

pub(super) struct Projection {
    travel: Option<(String, Option<openlegend_simulation::state::RouteAdvice>)>,
    lab_fields: Option<Arc<crate::lab::fields::Context>>,
    pub(super) fields: Value,
    pub(super) offers: Vec<NativeOffer>,
    reference_key: String,
    refs: Vec<String>,
    thought_references: Vec<Value>,
    physical: Vec<String>,
    activity_attempt: Option<String>,
    knowledge: Vec<String>,
    names: Vec<String>,
    attention: Vec<String>,
    observation_references: Vec<ObservationReference>,
    coarse_sight: Option<coarse_sight::CoarseSight>,
    appraisal_schema: Option<Value>,
    trade_baskets: Option<Value>,
    speaks: bool,
    expressions: bool,
    pub(super) preview_player: Option<String>,
}

pub(super) struct NativeOffer {
    pub(super) id: String,
    pub(super) caption: String,
    pub(super) no_intervention: bool,
    pub(super) transition: &'static str,
    pub(super) remembered_walk: bool,
}

impl Projection {
    pub(super) fn coarse_sight_rows(&self) -> Result<Option<&Value>, CallFailure> {
        match &self.coarse_sight {
            Some(sight) => sight.fitting(&self.fields["receivedSituation"]),
            None => Ok(None),
        }
    }

    pub(super) fn reference_scope(&self) -> &str {
        &self.reference_key
    }

    pub(super) fn has_personal_review(&self) -> bool {
        let agency = &self.fields["agency"];
        agency.get("reviewingGoals").is_some() || agency.get("reviewingThoughts").is_some()
    }

    /// This optional proof covers the entire direct addressed reply request.
    /// The rendered prompt and the strict/guided schema use the same aliases.
    /// The host calls this only for `generate`, after choosing its actual offers.
    pub(super) fn direct_stage_witness(
        &self,
        ticket: &RuntimeNpcResponseTicket,
        offered: &[OfferedAction<'_>],
        budget: &ByteBudget,
    ) -> Option<(
        openlegend_simulation::runtime::RuntimeNpcStageWitness,
        ByteReservation,
    )> {
        // A future projection field must prove its owner before saved capture
        // can include it. Other provider and normal gameplay paths stay open.
        const FIELDS: &[&str] = &[
            "identity",
            "aboutMe",
            "body",
            "feelings",
            "capabilities",
            "stimulus",
            "triggerFacts",
            "conversation",
            "agency",
            "currentSupport",
            "publicSurfaces",
            "now",
            "simTime",
            "recall",
            "experience",
            "surroundings",
            "receivedSituation",
            "activityRequests",
            "possessions",
            "notepad",
            "knowledge",
            "references",
            "situationQueries",
            "appraisals",
            "naming",
        ];
        if !offered.is_empty()
            || self.route_choice().is_some()
            || self.fields["triggerFacts"]["observerRelationship"] != "addressed_speech"
            || self
                .fields
                .as_object()?
                .keys()
                .any(|key| !FIELDS.contains(&key.as_str()))
        {
            return None;
        }
        let has_items = |value: &Value| value.as_array().is_some_and(|items| !items.is_empty());
        let agency = &self.fields["agency"];
        // The activity menu only names authored options, own hands/supplies
        // and the same permitted bodies. Ongoing work can contain other
        // evidence. An authored starting goal is part of the opening.
        if !agency["plan"].is_null() || !agency["paused"].is_null()
            || has_items(&agency["attempts"])
            || agency["goals"].as_array()?.iter().any(|goal| {
                goal["author"] != "creator" || goal["sourceId"] != "creation"
                    || goal["revision"].as_u64() != Some(0)
            })
            // The listening service's appraisal content serial cannot validate
            // saved interpreted records after a restart. New appraisal choices
            // based on the admitted personal evidence carry no such records.
            || !self.fields["feelings"].as_str()?.is_empty()
            || has_items(&self.fields["appraisals"]["feelings"])
        {
            return None;
        }
        ticket.stage_witness(budget).ok().flatten()
    }

    fn route_choice(&self) -> Option<(&str, &openlegend_simulation::state::RouteAdvice)> {
        let (label, advice) = self.travel.as_ref()?;
        Some((label, advice.as_ref()?))
    }

    pub(super) fn render_response(
        &self,
        game: &CurrentServer,
        offered: &[OfferedAction<'_>],
        include_actions: bool,
        expansion: Option<&super::query::Answers<'_>>,
        read: &RuntimeNpcRead,
        sight_prompt_limit: Option<usize>,
    ) -> Result<(PreparedPrompt, BoundSchema), CallFailure> {
        let budget = game.host.budget();
        let aliases = offered
            .iter()
            .map(|offer| offer.id)
            .chain(
                expansion
                    .into_iter()
                    .flat_map(super::query::Answers::detail_actions),
            )
            .map(str::to_owned)
            .collect::<Vec<_>>();
        let fields = self.fields.as_object().ok_or(CallFailure::Invalid)?;
        let queries = fields
            .get("situationQueries")
            .and_then(Value::as_bool)
            .unwrap_or(false);
        let mut prompt = game
            .cognition
            .generation_prompt(fields, offered, include_actions, queries, budget)
            .map_err(super::generation_failure)
            .map_err(|error| error.at("generation-prompt"))?;
        // A pending comparison and its response form are one required unit.
        // Account for it before optional references, estimates and trade menus.
        let route_choice = self.route_choice();
        if let Some((label, choice)) = route_choice {
            prompt
                .append_crossing(label, choice)
                .map_err(super::generation_failure)?;
        }
        if let Some(fields) = &self.lab_fields {
            prompt
                .append_lab_fields(fields)
                .map_err(super::generation_failure)?;
        }
        prompt
            .append_observation_references(&self.observation_references)
            .map_err(super::generation_failure)?;
        let trade_baskets = if queries && include_actions {
            self.trade_baskets
                .as_ref()
                .map(|menu| prompt.append_trade_baskets(menu))
                .transpose()
                .map_err(super::generation_failure)?
                .unwrap_or(false)
        } else {
            false
        };
        let extended = expansion
            .filter(|answers| answers.added_references().next().is_some())
            .map(|answers| answers.extend_references([&self.refs, &self.physical, &self.attention], budget))
            .transpose()?;
        let [entity, physical, attention] = extended.as_ref().map_or(
            [self.refs.as_slice(), self.physical.as_slice(), self.attention.as_slice()],
            |(groups, _)| groups.each_ref().map(Vec::as_slice),
        );
        let history = expansion
            .map(|answers| answers.retainable_history(budget))
            .transpose()?
            .flatten();
        let retention = history
            .as_ref()
            .map_or(&[][..], |(aliases, _)| aliases.as_slice());
        if let Some(answers) = expansion {
            prompt
                .append_received_evidence(answers)
                .map_err(super::generation_failure)?;
        }
        let remembered = read.remembered_move_choices();
        let place_count = remembered.len();
        let _place_rows = if place_count == 0 {
            None
        } else {
            Some(
                budget
                    .reserve(
                        place_count
                            .checked_mul(
                                std::mem::size_of::<RuntimeNpcRememberedMove<'_>>()
                                    + std::mem::size_of::<&str>(),
                            )
                            .ok_or_else(|| capacity(CapacityError))?,
                    )
                    .map_err(capacity)?,
            )
        };
        let places: Vec<_> = remembered.collect();
        let remembered_places = if prompt
            .append_remembered_places(&places)
            .map_err(super::generation_failure)?
        {
            places.iter().map(|choice| choice.id).collect()
        } else {
            Vec::new()
        };
        let thought = prompt
            .append_thought_references(&self.thought_references)
            .map_err(super::generation_failure)?;
        let mut trip_instruction = false;
        if !remembered_places.is_empty() {
            if let Some((label, _)) = &self.travel {
                trip_instruction = prompt
                    .append_trip_instruction(label)
                    .map_err(super::generation_failure)?;
            }
            prompt.append_remembered_walking_times(&places).map_err(super::generation_failure)?;
        }
        let goals = self.fields["agency"]["goals"]
            .as_array()
            .map(|rows| {
                rows.iter()
                    .filter_map(|goal| goal["id"].as_str().map(str::to_owned))
                    .collect()
            })
            .unwrap_or_else(Vec::new);
        let conditions = self.fields["agency"]["conditionCues"]
            .as_array()
            .map(|rows| {
                rows.iter()
                    .filter_map(|row| row["id"].as_str().map(str::to_owned))
                    .collect()
            })
            .unwrap_or_else(Vec::new);

        let visits = self.fields["agency"]["visitCues"]
            .as_array()
            .map(|rows| {
                rows.iter()
                    .filter_map(|row| row["id"].as_str().map(str::to_owned))
                    .collect()
            })
            .unwrap_or_else(Vec::new);
        let activity_families: Vec<_> = self.fields["agency"]["activityResultCues"]
            .as_array()
            .into_iter()
            .flatten()
            .filter_map(|family| family.as_str().map(str::to_owned))
            .collect();

        let schema = game
            .cognition
            .response_schema(
                self.speaks,
                self.expressions,
                queries,
                &ResponseReferences {
                    entity,
                    action: &aliases,
                    knowledge: &self.knowledge,
                    identity: &self.names,
                    thought: &thought,
                    physical,
                    attention,
                    retention,
                    goal: &goals,
                    condition: &conditions,
                    visit: &visits,
                    activity_attempt: self.activity_attempt.as_slice(),
                    activity_family: &activity_families,
                    trade_baskets,
                    appraisal: self.appraisal_schema.as_ref(),
                    remembered_places: &remembered_places,
                    trip_instruction,
                    route_choice: route_choice.map(|(_, c)| c.choice.alternative.is_some()),
                },
                budget,
            )
            .map_err(super::generation_failure)
            .map_err(|error| error.at("generation-schema"))?;
        if let Some(sight) = self.coarse_sight_rows()? {
            prompt.append_coarse_sight(sight, sight_prompt_limit).map_err(super::generation_failure)?;
        }
        prompt.append_blocked_methods(read, sight_prompt_limit)
            .map_err(super::generation_failure)?;
        Ok((prompt, schema))
    }
}

/// Own the large native preparation future once. The timeout/select wrappers
/// only move its pointer; a debug worker otherwise exhausts its normal stack
/// while entering the activity and trade offer capture. Release its exact
/// heap reservation at completion or cancellation.
pub(super) fn finish<'a>(
    game: &'a Arc<CurrentServer>,
    work: &'a Work,
    collected: Collected,
) -> Result<impl std::future::Future<Output = Result<Prepared, CallFailure>> + 'a, CallFailure> {
    super::fund_pending(
        game.host.budget(),
        finish_prepared(game, work, collected, None),
    )
    .map_err(capacity)
}

struct Reconsideration<'a> {
    remaining: &'a [String],
    decision_id: &'a str,
}

pub(super) async fn reconsider_choice(
    game: &Arc<CurrentServer>,
    work: &Work,
    previous: Prepared,
    rated_context: Arc<BoundAttention>,
    alias: (String, ByteReservation),
    refusal: &str,
    decision_id: &str,
) -> Result<Prepared, CallFailure> {
    let Prepared { ticket, frame, .. } = previous;
    let ticket = Arc::try_unwrap(ticket).map_err(|_| CallFailure::Invalid)?;
    let refusal_copy = game
        .host
        .budget()
        .reserve(refusal.len())
        .map_err(capacity)?;
    let refusal = refusal.to_owned();
    let recovered = game
        .world
        .capture(move |session| {
            let (alias, _alias_custody) = alias;
            let _refusal_custody = refusal_copy;
            session.reopen_refused_npc_choice(ticket, &alias, &refusal, |offered| {
                rated_context.questions.get(offered).is_some()
            })
        })
        .await
        .map_err(binding_failure)?;
    let openlegend_simulation::runtime::NpcChoiceRecovery {
        original,
        request,
        remaining,
        learned_starts,
        _custody,
    } = *recovered;
    let mut collected = Collected::from_refused_choice(original, &request, work, frame, game.host.budget())?;
    collected.learned_starts = learned_starts;
    drop(request);
    finish_prepared(
        game,
        work,
        collected,
        Some(Reconsideration {
            remaining: &remaining,
            decision_id,
        }),
    )
    .await
}

async fn finish_prepared(
    game: &Arc<CurrentServer>,
    work: &Work,
    mut collected: Collected,
    reconsideration: Option<Reconsideration<'_>>,
) -> Result<Prepared, CallFailure> {
    ensure_running(work)?;
    let budget = game.host.budget();
    let mut rows = std::mem::take(&mut collected.required);
    let mut required_count = rows.len();
    rows.extend(collected.approved.iter().map(|&(row, _)| row));
    let (guard_dependency, guard_threat) = collected
        .sources
        .as_ref()
        .map(|sources| sources.guard_threat(&rows, budget))
        .transpose()
        .map_err(capacity)?
        .flatten()
        .unzip();
    let stage_capture = reconsideration.is_none()
        && collected
            .original
            .as_ref()
            .is_some_and(RuntimeNpcRead::stage_capture_enabled);
    let original = Arc::new(collected.original.take().ok_or(CallFailure::Invalid)?);
    let initiating = Arc::new(std::mem::take(&mut collected.initiating));
    let event_sources = collected.sources.as_ref().filter(|_| !initiating.is_empty())
        .map(|sources| (Arc::clone(&original), sources.ordinal(), Arc::clone(&initiating)));
    let mut current = capture_offers(
        game,
        work,
        consumer(work).as_str(),
        collected.learned_starts.take(),
        guard_threat,
        event_sources,
        stage_capture,
        "current-offers",
    )
    .await?;
    if !current.learned_offer_coverage_complete() {
        eprintln!("NPC learned method start coverage incomplete");
    }
    collected.original = Some(Arc::try_unwrap(original).map_err(|_| CallFailure::Invalid)?);
    collected.initiating = Arc::try_unwrap(initiating).map_err(|_| CallFailure::Invalid)?;
    if let Some(dependency) = guard_dependency
        && let Some(index) = (required_count..rows.len()).find(|&index| rows[index] == dependency)
        && current.offers_recent_guard()
    {
        // The offered Guard still needs the personally observed attack
        // on which its admission depends, even under recall pressure.
        rows[required_count..=index].rotate_right(1);
        required_count += 1;
        collected.approved.retain(|&(row, _)| row != dependency);
    }
    let through = collected.through.max(current.accepted_cut());
    // The projection has separate custody from the captured evidence it renders.
    let reserve_projection = |read: &RuntimeNpcRead| {
        let mut projection =
            collected.projection_custody(read, ProjectionPurpose::Decision, budget)?;
        // These exact role links are part of the required initiating evidence.
        // They add a structured role and one existing request-local handle each.
        projection
            .resize(
                read.event_participant_count().checked_mul(512)
                    .and_then(|bytes| bytes.checked_add(projection.bytes()))
                    .ok_or_else(|| capacity(CapacityError))?,
            )
            .map_err(capacity)?;
        if let Some(trigger) = &work.automatic && !trigger.causes.is_empty() {
            // One relation can add two existing aliases, a clock range, and
            // fixed prose to the prompt. Fund those values before formatting.
            projection
                .resize(
                    trigger.causes.len().checked_mul(2048)
                        .and_then(|bytes| bytes.checked_add(projection.bytes()))
                        .ok_or_else(|| capacity(CapacityError))?,
                )
                .map_err(capacity)?;
        }
        Ok::<_, CallFailure>(projection)
    };
    let mut projection = match reserve_projection(&current) {
        Err(error) if matches!(error.cause().1,
            CallFailure::World(WorldError::Simulation(inner)) if inner.is_capacity()
        ) => {
            if !current.discard_unissued_learned_offers().map_err(packet_failure)? {
                return Err(error);
            }
            eprintln!("NPC learned method start coverage incomplete at projection capacity");
            reserve_projection(&current)?
        }
        result => result?,
    };
    let projection_bytes = projection.bytes();
    let clock = PersonalClock {
        read: &current,
        day: game.view_policy().world.day_label.as_deref(),
    };
    let (mut binding, mut context, addressed, speech_trigger, route) = fit_decision_recall(
        &mut rows,
        required_count,
        &collected.approved,
        |row| {
            let source = collected
                .sources
                .as_ref()
                .and_then(|data| data.personal().get(row))
                .ok_or(CallFailure::Invalid)?;
            let (description, _) = personal_description(source)?;
            let experience = describe_experience(clock, source, &description)?;
            // Count the rendered occurrence and its readable line. Shared
            // references are accounted for when the full prompt is rendered.
            let cost = json_record_len(&experience)
                .map_err(invalid)?
                .saturating_add(description.len());
            let identity = json_record(&source.reference).map_err(invalid)?;
            Ok((cost, sha256_hex(identity.as_bytes()), identity))
        },
        |rows| {
            ensure_running(work)?;
            projection.resize(projection_bytes).map_err(capacity)?;
            let (binding, context, addressed, speech_trigger) = project(
                game,
                work,
                &current,
                &collected.attention.ordinals,
                collected.sources.as_ref(),
                rows,
                &collected.initiating,
                ProjectionPurpose::Decision,
                Some((
                    collected.original.as_ref().ok_or(CallFailure::Invalid)?,
                    &mut projection,
                )),
                reconsideration.as_ref().map(|input| input.remaining),
            )?;
            if reconsideration.is_some()
                && !context.offers.iter().any(|option| !option.no_intervention)
            {
                return Err(CallFailure::Stale("native-choice-no-safe-alternative"));
            }
            let mut route = game
                .cognition
                .prompt(
                    context.fields.as_object().ok_or(CallFailure::Invalid)?,
                    &[],
                    false,
                    budget,
                )
                .map_err(super::generation_failure)
                .map_err(|error| error.at("routing-prompt"))?;
            // The router must see the same dilemma as the decision writer.
            // Its remaining bytes also set the optional recall and action budgets.
            if let Some((label, choice)) = context.route_choice() {
                route.append_crossing(label, choice).map_err(super::generation_failure)?;
            }
            if let Some(fields) = &work.lab_fields {
                route.append_lab_fields(fields).map_err(super::generation_failure)?;
            }
            let remaining = route.remaining();
            Ok(((binding, context, addressed, speech_trigger, route), remaining))
        },
    )?;
    let review_walks = work.automatic.is_some() && !addressed
        && work.discovery().is_none() && context.has_personal_review();
    if let Some(trigger) = &work.automatic {
        let only_reason = work.personal_review_only();
        if !trigger.goal_reviews.is_empty() {
            current.bind_goal_reviews(&trigger.goal_reviews, only_reason).map_err(packet_failure)?;
        }
    }
    if let Some(input) = reconsideration {
        projection
            .resize(
                projection
                    .bytes()
                    .checked_add(input.decision_id.len())
                    .ok_or_else(|| capacity(CapacityError))?,
            )
            .map_err(capacity)?;
        binding.decision_id = input.decision_id.into();
    }
    drop(collected.sources.take());
    drop(collected.attention);
    ensure_running(work)?;
    let observation_bytes =
        fit_observation_references(&mut context.observation_references, route.remaining());
    for choice in &context.observation_references {
        context.attention.push(choice.reference.clone());
        binding.attention.push(NpcAliasOrdinal {
            alias: choice.reference.clone(),
            ordinal: choice.ordinal,
        });
    }
    let request = binding.fund(&mut projection).map_err(packet_failure)?;
    let origin = work.automatic.as_ref().map(|trigger| trigger.read.clone());
    let ticket = game
        .world
        .bind_npc(
            collected.original.take().ok_or(CallFailure::Invalid)?,
            current,
            request,
            origin,
        )
        .await
        .map_err(binding_failure)?;
    let sight_read = ticket.decision_read();
    let sight_clock = PersonalClock {
        read: sight_read,
        day: game.view_policy().world.day_label.as_deref(),
    };
    context.coarse_sight = coarse_sight::CoarseSight::prepare(sight_read, sight_clock, budget)?;
    Ok(Prepared {
        through,
        addressed,
        speech_trigger,
        // The route-only walk hint must not reduce the separate generation fit.
        generation_remaining: route.remaining() - observation_bytes,
        review_walks,
        route,
        context,
        ticket,
        frame: collected.frame,
        _projection: projection,
    })
}

/// Search a bounded prefix of the attended rows only when the full prompt
/// overflows. Each trial uses the same captured inputs, and only the final
/// projection can bind evidence to the decision.
fn fit_decision_recall<T>(
    rows: &mut [usize],
    required_count: usize,
    approved: &[(usize, f64)],
    mut source_bounds: impl FnMut(usize) -> Result<(usize, String, String), CallFailure>,
    mut render: impl FnMut(&[usize]) -> Result<(T, usize), CallFailure>,
) -> Result<T, CallFailure> {
    let exceeds_context = |error: &CallFailure| matches!(error.cause().1, CallFailure::ContextLimit);
    match render(rows) {
        Err(error) if !approved.is_empty() && exceeds_context(&error) => {}
        result => return result.map(|(projection, _)| projection),
    }
    let (required, mut remaining) = render(&rows[..required_count])?;
    let mut ranked = approved
        .iter()
        .map(|&(row, score)| {
            let (cost, digest, identity) = source_bounds(row)?;
            Ok((row, score, cost, digest, identity))
        })
        .collect::<Result<Vec<_>, CallFailure>>()?;
    ranked.sort_unstable_by(
        |(_, left_score, _, left_digest, left_identity), (_, right_score, _, right_digest, right_identity)| {
            right_score
                .total_cmp(left_score)
                .then_with(|| left_digest.cmp(right_digest))
                .then_with(|| left_identity.cmp(right_identity))
        },
    );
    let mut selected = 0;
    // Admit whole rows provisionally and keep looking if one costs too
    // much. Only the complete projection can account for shared references.
    for (row, _, cost, _, _) in ranked {
        if let Some(after) = remaining.checked_sub(cost) {
            rows[required_count + selected] = row;
            selected += 1;
            remaining = after;
        }
    }
    if selected == 0 {
        return Ok(required);
    }
    // Release each projection before rendering another under the same
    // reservation. The trial's aliases and bindings never outlive it.
    drop(required);
    if selected < approved.len() {
        match render(&rows[..required_count + selected]) {
            Err(error) if exceeds_context(&error) => {}
            result => return result.map(|(projection, _)| projection),
        }
    }
    let (mut low, mut high) = (0, selected);
    while high - low > 1 {
        let middle = low + (high - low) / 2;
        match render(&rows[..required_count + middle]) {
            Ok(_) => low = middle,
            Err(error) if exceeds_context(&error) => high = middle,
            Err(error) => return Err(error),
        }
    }
    render(&rows[..required_count + low]).map(|(projection, _)| projection)
}

pub(super) fn binding_failure(error: WorldError) -> CallFailure {
    if let WorldError::Simulation(inner) = &error
        && let Some(reason) = inner.stale_reason()
    {
        return CallFailure::Stale(reason).at("response-binding");
    }
    CallFailure::World(error).at("response-binding")
}

fn consumer(work: &Work) -> RuntimeNpcConsumer {
    if work
        .job
        .job
        .request
        .composer
        .as_ref()
        .map_or(work.permit.is_some(), |c| c.addressed)
    {
        RuntimeNpcConsumer::Chat
    } else {
        RuntimeNpcConsumer::Thought
    }
}

async fn capture_offers(
    game: &Arc<CurrentServer>,
    work: &Work,
    consumer: &'static str,
    learned_starts: Option<openlegend_simulation::runtime::RuntimeNpcLearnedStarts>,
    guard_threat: Option<RuntimeNpcGuardThreat>,
    event_sources: Option<(Arc<RuntimeNpcRead>, usize, Arc<Vec<usize>>)>,
    stage_capture: bool,
    stage: &'static str,
) -> Result<RuntimeNpcRead, CallFailure> {
    game.world
        .capture_npc_offers(
            game.clone(),
            &work.actor,
            consumer,
            learned_starts,
            guard_threat,
            event_sources,
            stage_capture,
            &work.reviewing_personal_sources(true),
        )
        .await
        .map_err(|error| CallFailure::World(error).at(stage))
}

/// Keep the original accepted perception and personal source lineage. This
/// path binds its executable choices and response prototypes from a later cut.
async fn capture_origin(
    game: &Arc<CurrentServer>,
    work: &Work,
    consumer: &'static str,
    stage_capture: bool,
) -> Result<RuntimeNpcRead, CallFailure> {
    game.world
        .capture_npc_read(&work.actor, consumer, stage_capture, true)
        .await
        .map_err(|error| CallFailure::World(error).at("original-read"))
}

fn project(
    game: &CurrentServer,
    work: &Work,
    read: &RuntimeNpcRead,
    original_attention: &[usize],
    selected: Option<&PersonalSources>,
    rows: &[usize],
    initiating: &[usize],
    purpose: ProjectionPurpose,
    mut original_read: Option<(&RuntimeNpcRead, &mut ByteReservation)>,
    remaining_offers: Option<&[String]>,
) -> Result<(RuntimeNpcBindingInput, Projection, bool, bool), CallFailure> {
    let consumer = consumer(work);
    let decision = matches!(purpose, ProjectionPurpose::Decision);
    let self_facts = read.current_self().map_err(packet_failure)?;
    let own = self_facts.prompt().ok_or(CallFailure::Invalid)?;
    let origin = read.decision_origin();
    let clock = PersonalClock { read, day: game.view_policy().world.day_label.as_deref() };
    let own_name = name_phrase(&own.observer_name, NameArticle::None, false);
    let own_name = prompt_text(&own_name);
    let reference_key = uuid::Uuid::new_v4().simple().to_string();
    let self_reference = alias(&reference_key, "myself", 0);
    let mut refs = vec![self_reference.clone()];
    let mut canonical = HashMap::from([(work.actor.as_str(), self_reference.clone())]);
    let mut physical = Vec::new();
    let mut entities = vec![NpcEntityAlias {
        alias: self_reference.clone(),
        source: NpcEntityOrdinal::Myself,
    }];
    let mut descriptions = Vec::new();
    if decision {
        descriptions.push(format!("Myself: {own_name} (ID:{self_reference})"));
    }
    let mut surroundings = Vec::new();
    if decision && let Some(weather) = &own.weather {
        surroundings.push(game.cognition.weather_line(weather).map_err(CallFailure::World)?);
    }
    let mut scene = Vec::new();
    let mut observation_references = Vec::new();
    let mut relations = if decision {
        work.automatic
            .as_ref()
            .into_iter()
            .flat_map(|trigger| {
                trigger.causes.iter().filter_map(|&ordinal| {
                    trigger
                        .read
                        .observed_relation(ordinal, read)
                        .map(|notice| DecisionRelation::new(ordinal, notice, &self_reference))
                })
            })
            .collect::<Vec<_>>()
    } else {
        Vec::new()
    };
    let attention_bodies: HashMap<_, _> = original_read
        .as_ref()
        .map(|(original, _)| original.decision_origin())
        .into_iter()
        .flat_map(|origin| {
            original_attention.iter().filter_map(move |&ordinal| {
                origin.attention_body(ordinal).map(|body| (body, ordinal))
            })
        })
        .collect();
    let selected_bodies = read.selected_body_ordinals().map_err(packet_failure)?;
    for &ordinal in selected_bodies {
        let body = read.presented_body(ordinal).ok_or(CallFailure::Invalid)?;
        let key = alias(&reference_key, "body", ordinal);
        canonical.insert(body.source_id, key.clone());
        refs.push(key.clone());
        entities.push(NpcEntityAlias {
            alias: key.clone(),
            source: NpcEntityOrdinal::Body { ordinal },
        });
        if decision {
            for relation in &mut relations {
                if relation.notice.matches_anchor(&body) {
                    relation.anchor = Some(key.clone());
                }
                if relation.notice.matches_other_body(&body) {
                    relation.other_body = Some(key.clone());
                }
            }
            let name = name_phrase(body.name, NameArticle::Definite, false);
            let name = prompt_text(&name);
            physical.push(key.clone());
            descriptions.push(format!("{name} (ID:{key})"));
            if let Some(&attention_ordinal) = attention_bodies.get(&(body.source_id, body.lease_id)) {
                observation_references.push(ObservationReference {
                    ordinal: attention_ordinal,
                    reference: alias(&reference_key, "attention", attention_ordinal),
                    body_reference: key.clone(),
                    label: name.to_string(),
                });
            }
            let observed = body.observed.ok_or(CallFailure::Invalid)?;
            let (line, body) = received_body(clock, self_facts, observed, &name, &key, read.body_sight(ordinal));
            surroundings.push(line);
            scene.push(body);
        }
    }
    let mut possessions = Vec::new();
    if decision {
        for (ordinal, item) in read
            .activity_facts()
            .map_err(packet_failure)?
            .possessions
            .iter()
            .enumerate()
        {
            let key = alias(&reference_key, "possession", ordinal);
            canonical.insert(&item.id, key.clone());
            refs.push(key.clone());
            physical.push(key.clone());
            entities.push(NpcEntityAlias {
                alias: key.clone(),
                source: NpcEntityOrdinal::Possession { ordinal },
            });
            possessions.push(json!({"entityId":key,"name":prompt_text(&item.name.name),"quantity":item.lot.quantity,"available":item.lot.available,"equipped":item.lot.equipped}));
        }
    }
    let mut thought =
        thought::Offers::new(original_read.as_mut().map(|(_, custody)| &mut **custody));
    let mut source_entries = Vec::with_capacity(rows.len());
    if let Some(selected) = selected {
        for &row in rows {
            let source = selected.personal().get(row).ok_or(CallFailure::Invalid)?;
            source_entries.push((row, source));
        }
    }
    source_entries.sort_by(|(_, a), (_, b)| {
        personal_time(a)
            .total_cmp(&personal_time(b))
            .then_with(|| a.value.sequence.cmp(&b.value.sequence))
    });
    let target_event = work.stimulus_event().or_else(|| {
        work.automatic
            .as_ref()
            .and_then(|trigger| trigger.evidence.as_deref())
    });
    let trigger_index = target_event.and_then(|event| {
        source_entries.iter().position(|(_, row)| {
            row.reference.id == event || row.value.event_id.as_deref() == Some(event)
        })
    });
    let trigger = trigger_index.map(|index| source_entries[index].1);
    if target_event.is_some() && trigger.is_none() {
        return Err(CallFailure::Stale("decision-heard-source"));
    }
    let initiating_sources = || {
        initiating.iter().filter_map(|&row| selected?.personal().get(row))
    };
    let addressed = if work.automatic.is_some() {
        initiating_sources().any(PersonalSource::is_addressed_speech)
    } else {
        trigger.is_some_and(PersonalSource::is_addressed_speech)
    };
    let speech_trigger = decision
        && work
            .automatic
            .as_ref()
            .is_none_or(|trigger| !trigger.route_choice && trigger.causes.is_empty() && trigger.goal_reviews.is_empty())
        && speech_only(initiating_sources(), read);
    if consumer == RuntimeNpcConsumer::Chat && !addressed {
        return Err(CallFailure::Stale("decision-heard-addressing"));
    }
    let now = origin.at;
    let decision_time = decision.then_some(now);
    let display_time = |seconds| clock.display(seconds);
    let mut experience = Vec::new();
    let mut conversation = Vec::new();
    let mut recall = Vec::new();
    let mut rendered_trigger = None;
    let mut historical_subjects = HashMap::<&ObserverSubject, String>::new();
    let mut historical_reference_count = 0;
    let mut heard_sources = None;
    if decision && let Some(index) = trigger_index {
        let (ordinal, trigger) = source_entries[index];
        thought.personal(
            clock, read,
            &reference_key,
            selected.ok_or(CallFailure::Invalid)?.ordinal(),
            ordinal,
            trigger,
        );
    }
    for (index, &(ordinal, entry)) in source_entries.iter().enumerate() {
        let value = &entry.value;
        let (display, at) = personal_description(entry)?;
        let event_time = display_time(at);
        let mut fact = experience_fact(entry, &display, at, &event_time, decision_time, clock);
        let inventory = selected.ok_or(CallFailure::Invalid)?.ordinal();
        if decision {
            let participants: Vec<_> = read.event_participants(inventory, ordinal)
                .map(|(role, body)| {
                    let reference = body.map_or_else(
                        || self_reference.clone(),
                        |body| alias(&reference_key, "body", body),
                    );
                    json!({"role":role,"reference":reference})
                }).collect();
            if !participants.is_empty() {
                fact["currentParticipants"] = Value::Array(participants);
            }
        }
        if let Some(references) = &value.literal_references {
            let literal = match entry.reference.kind {
                PersonalSourceKind::Memory => value.summary.as_ref(),
                _ => match &value.text {
                    Some(openlegend_simulation::narration::NativeText::Literal(text)) => Some(text),
                    _ => None,
                },
            }
            .ok_or(CallFailure::Invalid)?;
            let mut bindings = Vec::with_capacity(references.bindings.len());
            let mut account_aliases = vec![None; references.references.len()];
            let mut issue = || {
                let id = alias(&reference_key, "past-reference", historical_reference_count);
                historical_reference_count += 1;
                id
            };
            for binding in &references.bindings {
                let reference = references
                    .references
                    .get(binding.reference)
                    .ok_or(CallFailure::Invalid)?;
                // Proof for withdrawal does not give the NPC another claim
                // to cite. The quote-bearing form below displays its words.
                if matches!(reference, LiteralReference::Source { quote: None, .. }) {
                    continue;
                }
                let (id, first) = match reference {
                    LiteralReference::Subject {
                        subject: ObserverSubject::Entity { entity_id },
                    } if entity_id == &work.actor => (self_reference.as_str(), false),
                    LiteralReference::Subject { subject } => {
                        // Established person identity can tie separate accounts
                        // together without granting a current action target.
                        match historical_subjects.entry(subject) {
                            Entry::Occupied(entry) => (entry.into_mut().as_str(), false),
                            Entry::Vacant(entry) => (entry.insert(issue()).as_str(), true),
                        }
                    }
                    _ => {
                        // The same place or interval in two accounts can have
                        // separate proof and withdrawal dependencies.
                        let slot = &mut account_aliases[binding.reference];
                        let first = slot.is_none();
                        (slot.get_or_insert_with(&mut issue).as_str(), first)
                    }
                };
                let range = binding.range;
                let rendered = thought::display(
                    id,
                    reference,
                    &literal.slice(range.start..range.end),
                    range.start,
                );
                if decision && first {
                    let attribution = match reference {
                        LiteralReference::Source {
                            source,
                            quote: Some(_),
                        } => heard_sources
                            .get_or_insert_with(|| thought.heard_sources(clock, &source_entries))
                            .get(source)
                            .copied(),
                        _ => None,
                    };
                    thought.inherited(
                        id,
                        inventory,
                        ordinal,
                        binding.reference,
                        &rendered,
                        attribution,
                    );
                }
                bindings.push(rendered);
            }
            if !bindings.is_empty() {
                fact["personalReferences"] = Value::Array(bindings);
            }
        }
        let line = format!("{display} ({event_time})");
        if value.event_type.as_deref() == Some("speech") {
            conversation.push(line);
        } else {
            recall.push(line);
        }
        experience.push(fact);
        if Some(index) == trigger_index {
            rendered_trigger = Some((entry, display, at, event_time));
        }
        if decision && Some(index) != trigger_index {
            thought.personal(clock, read, &reference_key, inventory, ordinal, entry);
        }
    }
    if decision {
        thought.next_day(clock, read, &reference_key, now, None);
        for &ordinal in selected_bodies {
            thought.body(read, &reference_key, ordinal);
        }
    }
    let (stimulus, mut trigger_facts) = if let Some((trigger, display, at, event_time)) =
        rendered_trigger
    {
        let speech = trigger.is_speech(read);
        let heading = if trigger.is_addressed_speech() {
            "Addressed speech (to me)"
        } else if speech {
            "Nearby speech"
        } else if trigger.is_activity_result() {
            "Work result"
        } else {
            "World change"
        };
        let mut trigger_experience = experience_fact(trigger, &display, at, &event_time, decision_time, clock);
        if let Some(participants) = experience[trigger_index.ok_or(CallFailure::Invalid)?]
            .get("currentParticipants")
        {
            trigger_experience["currentParticipants"] = participants.clone();
        }
        let mut facts = json!({
            "observerRelationship": trigger_experience["observerRelationship"],
            "experience": trigger_experience,
            "eventTime": event_time,
            "ageGameSeconds": clock.elapsed(at, now),
        });
        if speech {
            let value = &trigger.value;
            let received_speech = value.speech.as_ref();
            let speaker = received_speech.and_then(|speech| speech.speaker.as_ref());
            let addressee = received_speech.and_then(|speech| speech.addressee.as_ref());
            facts["speaker"] = json!(speaker
                .map(|name| prompt_text(&name.name_at_time))
                .unwrap_or(Cow::Borrowed("Unknown speaker")));
            facts["addressing"] = json!(received_speech.and_then(|speech| speech.addressing));
            facts["intendedRecipient"] = json!(addressee
                .map(|name| prompt_text(&name.name_at_time))
                .unwrap_or(Cow::Borrowed("Unknown; no recipient identity perceived")));
            let current_body = value
                .source_body
                .as_ref()
                .and_then(|source| read.current_source_body_ordinal(source));
            let sight = current_body.and_then(|ordinal| read.body_sight(ordinal));
            facts["sourceCurrentlyVisible"] = json!(sight);
            if decision && sight == Some(true)
                && let Some(ordinal) = current_body.filter(|ordinal| selected_bodies.contains(ordinal))
            {
                facts["speakerBodyReference"] = json!(alias(&reference_key, "body", ordinal));
            }
        }
        (format!("{heading}: {display} ({event_time})"), facts)
    } else {
        (
            if work.automatic.is_some() {
                prompt_text(&work.job.job.request.text).into_owned()
            } else {
                "Situation change: Current perceived activity.".to_owned()
            },
            json!({}),
        )
    };
    if !relations.is_empty() {
        trigger_facts["observedRelations"] =
            Value::Array(relations.iter().map(|relation| relation.fact(clock)).collect());
    }
    let mut actions = Vec::new();
    let mut offers = Vec::new();
    let identity = identity(own, &own_name, &self_reference);
    let body = body_text(own)?;
    let occasions = work
        .automatic
        .as_ref()
        .map_or(&[][..], |trigger| trigger.goal_reviews.as_slice());
    let reviews: Vec<Value> = own.goals.iter().filter_map(|goal| {
        let matched = goal_review_occasions(occasions, goal);
        review_fact(clock, matched, || json!({"id":goal.id, "objective":prompt_text(&goal.objective)}))
    }).collect();
    let thoughts: Vec<Value> = own.thought_reviews.iter().filter_map(|thought| {
        let matched = occasions.iter().filter(|review| thought.matches_review(review));
        review_fact(clock, matched, || {
            let mut fact = json!({"id":thought.id, "text":prompt_text(&thought.summary), "recordedAt":clock.value(thought.recorded_at)});
            if let Some(timing) = thought.intended_time {
                fact["intendedTime"] = clock.intended(timing);
            }
            fact
        })
    }).collect();
    if reviews.is_empty() && thoughts.is_empty()
        && target_event.is_none()
        && work
            .automatic
            .as_ref()
            .is_some_and(|trigger| !trigger.route_choice && !trigger.goal_reviews.is_empty() && trigger.causes.is_empty())
    {
        return Err(CallFailure::Stale("personal-intention-changed"));
    }
    let mut work_facts = agency(clock, own, read, selected.filter(|_| decision),
        source_entries.iter().map(|(ordinal, _)| *ordinal), game.host.budget())?;
    if !reviews.is_empty() {
        work_facts["reviewingGoals"] = Value::Array(reviews);
    }
    if !thoughts.is_empty() {
        work_facts["reviewingThoughts"] = Value::Array(thoughts);
    }

    let notepad = own
        .notepad
        .as_ref()
        .map(|document| {
            prompt_record(document, &document.text, |text| KnowledgeDocument {
                text,
                ..document.clone()
            })
        })
        .transpose()?;
    let mut knowledge = Vec::new();
    let mut knowledge_aliases = Vec::new();
    let mut knowledge_text = Vec::new();
    for note in read.required_notes() {
        let id = alias(&reference_key, "notepad", note.ordinal);
        let provenance = match note.origin {
            KnowledgeOrigin::AuthoredStarting => "authored starting understanding",
            KnowledgeOrigin::ActorEdit => "actor-edited understanding",
        };
        let mut caption = format!("Notepad {id} about {}", prompt_text(note.label));
        if let Some(reference) = note
            .recognized_entity
            .and_then(|entity| canonical.get(entity))
        {
            // The current body already has its own permission and alias.
            // An existing note's edit token never issues physical authority.
            write!(caption, " (ID:{reference})").map_err(invalid)?;
        }
        write!(
            caption,
            "; revision {}; {provenance}. {}/{} characters.\n{}",
            note.revision,
            note.text.character_count(),
            note.maximum,
            prompt_text(note.text),
        )
        .map_err(invalid)?;
        knowledge_text.push(caption);
        if decision {
            knowledge_aliases.push(id.clone());
        }
        knowledge.push(NpcAliasOrdinal {
            alias: id,
            ordinal: note.ordinal,
        });
    }
    let (thought_references, thought_selectors) = thought.into_parts();
    let (appraisal, naming) = if let Some((original, custody)) = original_read.as_mut() {
        let appraisal = appraisal::prepare(
            &game.cognition,
            appraisal::Input {
                current: read,
                original,
                sources: selected,
                rows: &source_entries,
                trigger: trigger_index,
                canonical: &canonical,
                refs: &refs,
                key: &reference_key,
            },
            &mut experience,
            custody,
        )?;
        let naming = identity::prepare(
            read,
            original,
            &canonical,
            selected.map(|selection| (selection.ordinal(), source_entries.as_slice())),
            &reference_key,
            custody,
        )?;
        (appraisal, naming)
    } else {
        (None, identity::Naming::default())
    };
    let (mut fields, speaks, expressions, preview_player, activity_attempt) = if decision {
        let mut activity_families = Vec::new();
        for (ordinal, offer) in read.decision_offers().map_err(packet_failure)?.enumerate() {
            if remaining_offers
                .is_some_and(|remaining| !remaining.iter().any(|id| id == offer.native_id))
            {
                continue;
            }
            let id = format!("a{ordinal}");
            let caption = prompt_text(offer.description.ok_or(CallFailure::Invalid)?);
            actions.push(NpcActionOrdinal {
                alias: id.clone(),
                ordinal,
                source: NpcCatalogueSource::Current,
            });
            if let Some(family) = offer.activity_family
                && !activity_families.contains(&family)
            {
                activity_families.push(family);
            }
            offers.push(NativeOffer {
                id,
                caption: caption.into_owned(),
                no_intervention: offer.no_intervention,
                transition: offer.transition,
                remembered_walk: false,
            });
        }
        let speaks = own.speech;
        let expressions = own.expressions;
        let preview_player = work
            .permit
            .as_ref()
            .and_then(|(_, scope)| canonical.get(scope.scope.actor_id.as_str()).cloned());
        if !activity_families.is_empty() {
            work_facts["activityResultCues"] = json!(activity_families);
        }
        let fields = json!({
            "identity":identity,"aboutMe":about_me(game, own)?,"body":body,"feelings":feelings(read.feelings().map_err(packet_failure)?)?,
            "capabilities":{"speech":speaks,"expressions":expressions},
            "stimulus":stimulus,"triggerFacts":trigger_facts,"conversation":conversation,
            "agency":work_facts,"currentSupport":self_facts.support,"publicSurfaces":[],
            "now":display_time(now),"simTime":clock.value(now),"recall":recall,"experience":experience,
            "surroundings":surroundings,"receivedSituation":{"measuredAt":clock.value(now),"bodies":scene},
            "activityRequests":activity_requests(
                game, read.activity_facts().map_err(packet_failure)?, &canonical,
            )?,
            "possessions":possessions,"notepad":null,
            "knowledge":knowledge_text,"references":descriptions,"situationQueries":true,
        });
        let activity_attempt = own.action.as_ref().and(own.own_action.as_ref()).cloned();
        (fields, speaks, expressions, preview_player, activity_attempt)
    } else {
        let review = work_facts["reviewingGoals"]
            .as_array()
            .filter(|goals| !goals.is_empty());
        let goal = review
            .or_else(|| work_facts["goals"].as_array())
            .map(|goals| {
                goals
                    .iter()
                    .filter(|goal| review.is_some() || goal["status"] == "active")
                    .filter_map(|goal| goal["objective"].as_str())
                    .collect::<Vec<_>>()
                    .join("\n")
            })
            .unwrap_or_default();
        let mut fields = json!({
            "stimulus":stimulus,"goal":goal,
            "includedContext":{
                "identity":identity,"notepad":null,
                "triggerFacts":trigger_facts,"now":display_time(now),"body":body,
                "agency":work_facts,"conversation":conversation,"recall":recall,
                "experience":experience,
            },
        });
        if work_facts.get("reviewingGoals").is_some() || work_facts.get("reviewingThoughts").is_some() {
            fields["includedContext"]["simTime"] = clock.value(now);
        }
        if !knowledge_text.is_empty() {
            fields["includedContext"]["knowledge"] = json!(knowledge_text);
        }
        (fields, false, false, None, None)
    };
    if let Some(notepad) = notepad {
        if decision {
            fields["notepad"] = notepad;
        } else {
            fields["includedContext"]["notepad"] = notepad;
        }
    }
    let (appraisal_schema, appraisals) = match appraisal {
        Some(offering) => {
            fields["appraisals"] = offering.context;
            (Some(offering.schema), Some(offering.selection))
        }
        None => (None, None),
    };
    if !naming.description.is_empty() {
        fields["naming"] = Value::Array(naming.description);
    }
    project_markers(&mut fields, &canonical, &refs);
    let trade_baskets = if decision && remaining_offers.is_none() {
        original_read
            .as_mut()
            .map(|(_, custody)| trade_basket_menu(read, &canonical, custody))
            .transpose()?
            .flatten()
    } else {
        None
    };
    let evidence = if decision {
        personal_evidence(selected, rows.iter().copied())?
    } else {
        Vec::new()
    };
    let binding = RuntimeNpcBindingInput {
        decision_id: work.job.job.id.clone(),
        consumer,
        purpose,
        actions,
        semantic_causes: relations.iter().map(|relation| relation.ordinal).collect(),
        evidence,
        thought_references: thought_selectors,
        entities,
        identities: naming.bindings,
        knowledge,
        attention: Vec::new(),
        presented: original_attention.to_vec(),
        appraisals,
    };
    Ok((
        binding,
        Projection {
            travel: own
                .exposure_label
                .as_ref()
                .filter(|_| consumer == RuntimeNpcConsumer::Thought)
                .map(|label| (label.clone(), own.route_decision.map(|(_, choice)| choice))),
            lab_fields: work.lab_fields.clone(),
            fields,
            offers,
            reference_key,
            refs,
            thought_references,
            physical,
            activity_attempt,
            knowledge: knowledge_aliases,
            names: naming.aliases,
            attention: Vec::new(),
            observation_references,
            coarse_sight: None,
            appraisal_schema,
            trade_baskets,
            speaks,
            expressions,
            preview_player,
        },
        addressed,
        speech_trigger,
    ))
}

struct DecisionRelation<'a> {
    ordinal: usize,
    notice: RuntimeNpcRelationNotice<'a>,
    anchor: Option<String>,
    other_body: Option<String>,
}

impl<'a> DecisionRelation<'a> {
    fn new(ordinal: usize, notice: RuntimeNpcRelationNotice<'a>, self_reference: &str) -> Self {
        let anchor = notice.anchor_is_self().then(|| self_reference.to_owned());
        Self {
            ordinal,
            notice,
            anchor,
            other_body: None,
        }
    }

    fn fact(&self, clock: PersonalClock<'_>) -> Value {
        let family = self.notice.family();
        let description = match (family, self.notice.anchor_is_self()) {
            (AttentionRelationFamily::ClosingBody, true) => {
                "I noticed the distance between me and a nearby body decrease."
            }
            (AttentionRelationFamily::ClosingBody, false) => {
                "I noticed the distance between two bodies decrease."
            }
            (AttentionRelationFamily::ClosingDrop, true) => {
                "I noticed my distance to an observed drop decrease."
            }
            (AttentionRelationFamily::ClosingDrop, false) => {
                "I noticed a body's distance to an observed drop decrease."
            }
        };
        let mut fact = json!({
            "relation": family,
            "noticedAt": clock.value(self.notice.noticed_at()),
            "description": description,
        });
        // A relationship is evidence about what was noticed. Any named body
        // still comes from a current body already selected for this decision.
        if let Some(anchor) = &self.anchor {
            fact["anchor"] = json!(anchor);
        }
        if let Some(other_body) = &self.other_body {
            fact["otherBody"] = json!(other_body);
        }
        fact
    }
}

fn trade_basket_menu(
    read: &RuntimeNpcRead,
    canonical: &HashMap<&str, String>,
    custody: &mut ByteReservation,
) -> Result<Option<Value>, CallFailure> {
    let counterparts = || {
        read.trade_basket_peers()
            .filter_map(move |peer| canonical.get(peer).map(|alias| (peer, alias)))
    };
    if counterparts().next().is_none() {
        return Ok(None);
    }
    let measure = |bytes: usize, line: openlegend_simulation::runtime::NpcTradeLine<'_>| {
        bytes.checked_add(192)?.checked_add(
            line.name
                .storage_bytes()
                .checked_add(line.description.storage_bytes())?
                .checked_mul(4)?,
        )
    };
    let bytes = read.trade_basket_give().try_fold(256, measure);
    let bytes = counterparts()
        .try_fold(
            bytes.ok_or_else(|| capacity(CapacityError))?,
            |bytes, (peer, alias)| {
                read.trade_basket_receive(peer)
                    .try_fold(bytes.checked_add(alias.len() + 192)?, measure)
            },
        )
        .ok_or_else(|| capacity(CapacityError))?;
    custody
        .resize(
            custody
                .bytes()
                .checked_add(bytes)
                .ok_or_else(|| capacity(CapacityError))?,
        )
        .map_err(capacity)?;
    let line = |(index, line): (usize, openlegend_simulation::runtime::NpcTradeLine<'_>)| {
        json!({
            "line": index,
            "name": prompt_text(line.name),
            "description": prompt_text(line.description),
            "maximum": line.max_quantity,
            "wholeOnly": line.whole,
        })
    };
    let give: Vec<_> = read.trade_basket_give().enumerate().map(line).collect();
    let partners: Vec<_> = counterparts()
        .map(|(peer, alias)| {
            let receive: Vec<_> = read
                .trade_basket_receive(peer)
                .enumerate()
                .map(line)
                .collect();
            json!({ "partner": alias, "receive": receive })
        })
        .collect();
    Ok(Some(json!({
        "give": give, "partners": partners,
        "maximumLines": openlegend_simulation::handover::trade_lot_limit(),
    })))
}

/// Only the exact causes of this decision determine the conversational
/// shortcut. Recalled context can contain unrelated physical events.
/// See docs/memory-architecture.md#every-semantic-decision-uses-an-event-or-intent-sentence.
fn speech_only<'a>(
    causes: impl Iterator<Item = &'a PersonalSource>,
    read: &RuntimeNpcRead,
) -> bool {
    let mut heard = false;
    for row in causes {
        let value = &row.value;
        if !row.is_speech(read) || value.speech.is_none() {
            return false;
        }
        heard |= row.is_heard_speech();
    }
    heard
}

fn personal_evidence(
    sources: Option<&PersonalSources>,
    rows: impl Iterator<Item = usize>,
) -> Result<Vec<NpcPersonalEvidence>, CallFailure> {
    rows.map(|ordinal| {
        Ok(NpcPersonalEvidence {
            inventory: sources.ok_or(CallFailure::Invalid)?.ordinal(),
            ordinal,
        })
    })
    .collect()
}

fn describe_experience(
    clock: PersonalClock<'_>,
    entry: &PersonalSource,
    description: &str,
) -> Result<Value, CallFailure> {
    let at = personal_time(entry);
    if !at.is_finite() {
        return Err(CallFailure::Invalid);
    }
    let event_time = clock.display(at);
    Ok(experience_fact(entry, description, at, &event_time, None, clock))
}

fn experience_fact(
    entry: &PersonalSource,
    description: &str,
    at: f64,
    event_time: &str,
    decision_time: Option<f64>,
    clock: PersonalClock<'_>,
) -> Value {
    let value = &entry.value;
    let mut fact = json!({"text":description,"at":clock.value(at),"eventType":value.event_type,
        "acquisition":value.modality,"observerRelationship":value.trigger_kind,"eventTime":event_time});
    if let Some(speech) = &value.speech
        && !speech.map_reports.is_empty()
    {
        // A personal disclosure records the speaker's knowledge at the time
        // of the utterance. A direction is not a live sighting of that place.
        fact["mapReports"] = Value::Array(
            speech
                .map_reports
                .iter()
                .map(|report| {
                    json!({
                        "area":report.label.as_ref().map(prompt_text),
                        "observed":report.observed.map(|t|clock.display(t)),
                        "outcome":report.outcome,
                    })
                })
                .collect(),
        );
    }
    if entry.is_activity_result() {
        fact["acquisition"] = json!(ExperienceModality::Internal);
        fact["observerRelationship"] = json!(TriggerKind::SelfEvent);
    }
    if let Some((from, through)) = value.spoken_clock_range() {
        fact["mentionedTimeIfRelativeToUtterance"] = clock_range(from, through);
        if let Some((earliest_now, latest_now)) = decision_time.and_then(|now| clock.bounds(now)) {
            fact["secondsUntilMentionedTime"] = clock_range(from - latest_now, through - earliest_now);
        }
    }
    fact
}

fn personal_time(entry: &PersonalSource) -> f64 {
    let at = if entry.reference.kind == PersonalSourceKind::Summary {
        entry.value.to
    } else {
        entry.value.at
    };
    at.unwrap_or(f64::NAN)
}

pub(super) fn alias(key: &str, kind: &str, index: usize) -> String {
    // The per-request key stays private even if a caller repeats its own
    // command ID. An unseen native body cannot be guessed from an ordinal.
    let digest = sha256_hex(format!("{key}:{kind}:{index}").as_bytes());
    digest[..24].to_owned()
}

fn invalid(_: impl std::fmt::Display) -> CallFailure {
    CallFailure::Invalid
}

fn capacity(error: CapacityError) -> CallFailure {
    packet_failure(error.into())
}

pub(super) fn packet_failure(error: RuntimeError) -> CallFailure {
    CallFailure::World(WorldError::Simulation(error)).at("context-preparation")
}

/// Prompts use UTF-8. Escape isolated UTF-16 units visibly, and distinguish
/// literal backslashes within that passage from these display escapes. The
/// original observation, evidence reference and authority stay in native.
pub(super) fn prompt_text(value: &JsText) -> Cow<'_, str> {
    if let Some(text) = value.as_unicode() {
        return Cow::Borrowed(text);
    }
    let mut rendered = String::new();
    for unit in char::decode_utf16(value.units()) {
        match unit {
            Ok('\\') => rendered.push_str("\\\\"),
            Ok(character) => rendered.push(character),
            Err(unit) => write!(rendered, "\\u{:04x}", unit.unpaired_surrogate())
                .expect("writing to String is infallible"),
        }
    }
    Cow::Owned(rendered)
}

/// Embed an existing record's prompt-safe prose without changing the schema
/// or the exact text retained by the native capture.
fn prompt_record<T: Serialize>(
    record: &T,
    text: &JsText,
    render: impl FnOnce(JsText) -> T,
) -> Result<Value, CallFailure> {
    match prompt_text(text) {
        Cow::Borrowed(_) => serde_json::to_value(record),
        Cow::Owned(display) => serde_json::to_value(render(display.into())),
    }
    .map_err(invalid)
}

fn personal_description(entry: &PersonalSource) -> Result<(String, f64), CallFailure> {
    let value = &entry.value;
    let date = personal_time(entry);
    if !date.is_finite() {
        return Err(CallFailure::Invalid);
    }
    let description = match entry.reference.kind {
        PersonalSourceKind::Awareness => {
            let source = value
                .content
                .as_ref()
                .or(value.text.as_ref())
                .ok_or(CallFailure::Invalid)?;
            prompt_text(&native_text(source)).into_owned()
        }
        PersonalSourceKind::Memory => {
            prompt_text(value.summary.as_ref().ok_or(CallFailure::Invalid)?).into_owned()
        }
        PersonalSourceKind::Summary => format!(
            "Summary of remembered experience: {}",
            prompt_text(&native_text(
                value.text.as_ref().ok_or(CallFailure::Invalid)?
            ))
        ),
    };
    Ok((description, date))
}

fn identity(identity: &RuntimeNpcSelfPrompt, label: &str, token: &str) -> String {
    let species = identity.species.as_deref().unwrap_or("unknown");
    let mut formatted = format!("I am {label} (ID:{token}). Species: {species}.");
    if !identity.traits.is_empty() {
        formatted.push_str(" My traits: ");
        for (index, entry) in identity.traits.iter().enumerate() {
            if index > 0 {
                formatted.push_str("; ");
            }
            formatted.push_str(&prompt_text(&entry.name));
            formatted.push_str(": ");
            formatted.push_str(&prompt_text(&entry.description));
        }
        formatted.push('.');
    }
    formatted
}

fn about_me(game: &CurrentServer, own: &RuntimeNpcSelfPrompt) -> Result<String, CallFailure> {
    let documents = &own.documents;
    let titles = documents
        .iter()
        .map(|doc| JsText::from(format!("{}.md", doc.id)))
        .collect::<Vec<_>>();
    let order = if titles.len() > 1 {
        game.language()
            .ok_or(CallFailure::Invalid)?
            .collate(&titles)
            .map_err(invalid)?
            .0
    } else {
        (0..titles.len() as u32).collect()
    };
    let mut result = String::new();
    for (index, ordinal) in order.into_iter().enumerate() {
        let doc = documents
            .get(ordinal as usize)
            .ok_or(CallFailure::Invalid)?;
        if index > 0 {
            result.push_str("\n\n");
        }
        result.push_str("# ");
        result.push_str(&doc.id);
        result.push_str(".md\n");
        result.push_str(&prompt_text(&doc.text));
    }
    Ok(result)
}

fn body_text(own: &RuntimeNpcSelfPrompt) -> Result<String, CallFailure> {
    let mut parts = Vec::new();
    for attribute in &own.attributes {
        let name = &attribute.name;
        let measurement = match attribute.status {
            AttributeKnowledge::Unknown => format!("{name}: unknown."),
            AttributeKnowledge::Known => {
                let value = match attribute.value.as_ref() {
                    Some(AttributeValue::Category(category)) => Cow::Borrowed(category.as_str()),
                    Some(AttributeValue::Number(number)) => {
                        Cow::Owned(json_record(&number).map_err(invalid)?)
                    }
                    None => Cow::Borrowed("null"),
                };
                match attribute.display {
                    AttributeDisplay::Meter => {
                        let unit = attribute
                            .unit
                            .as_ref()
                            .map(|unit| format!(" {unit}"))
                            .unwrap_or_default();
                        let min = json_record(&attribute.min).map_err(invalid)?;
                        let max = json_record(&attribute.max).map_err(invalid)?;
                        format!("{name}: {value}{unit} (range {min}–{max}{unit}).")
                    }
                    AttributeDisplay::Category => format!("{name}: {value}."),
                }
            }
        };
        parts.push(measurement);
        if let Some(condition) = attribute.concern.as_ref() {
            parts.push(prompt_text(condition).into_owned());
        }
        if let Some(meaning) = &attribute.meaning {
            parts.push(meaning.clone());
        }
    }
    for status in &own.action_status_labels {
        parts.push(format!("I am {}.", status.to_lowercase()));
    }
    if let Some((kind, attempt)) = own.action.as_deref().zip(own.own_action.as_deref()) {
        parts.push(format!("Current activity: {kind} (attemptId {attempt})."));
    } else {
        parts.push("Current activity: idle.".into());
    }
    Ok(parts.join(" "))
}

fn goal_review_occasions<'a>(
    occasions: &'a [ScheduleGoalReview],
    goal: &'a Goal,
) -> impl Iterator<Item = &'a ScheduleGoalReview> {
    occasions.iter().filter(|review| review.matches_goal(goal))
}

fn selected_reviews<'a>(work: &'a Work, goals: &'a [Goal]) -> impl Iterator<Item = &'a Goal> {
    let occasions = work
        .automatic
        .as_ref()
        .map_or(&[][..], |trigger| trigger.goal_reviews.as_slice());
    goals.iter().filter(|goal| goal_review_occasions(occasions, goal).next().is_some())
}

/// An owner can match both its timer and an observed occasion. Include the
/// two distinct times without repeating its text or exposing an internal key.
fn review_fact<'a>(
    clock: PersonalClock<'_>,
    mut matched: impl Iterator<Item = &'a ScheduleGoalReview>,
    content: impl FnOnce() -> Value,
) -> Option<Value> {
    let first = matched.next()?;
    let mut value = content();
    for occurrence in std::iter::once(first).chain(matched) {
        let field = if occurrence.key.is_some() { "noticedAt" } else { "reviewDueAt" };
        value[field] = clock.value(occurrence.at);
    }
    Some(value)
}

fn agency(
    clock: PersonalClock<'_>, own: &RuntimeNpcSelfPrompt, read: &RuntimeNpcRead,
    history: Option<&PersonalSources>, displayed: impl Iterator<Item = usize>, budget: &ByteBudget,
) -> Result<Value, CallFailure> {
    let remaining =
        |paused| {
            Ok::<_, CallFailure>(read.remaining_plan(paused).map_err(packet_failure)?.map(
                |views| {
                    let mut summary = String::new();
                    for (index, activity) in views.iter().enumerate() {
                        if index != 0 {
                            summary.push_str("; ");
                        }
                        summary.push_str(&prompt_text(&activity.name));
                    }
                    summary
                },
            ))
        };
    let now = read.decision_origin().at;
    let earliest_now = clock.bounds(now).map(|(from, _)| from);
    let goals = own
        .goals
        .iter()
        .map(|goal| {
            let mut value = json!({
                "id": goal.id, "revision": goal.revision, "status": goal.status,
                "objective": prompt_text(&goal.objective), "author": goal.author,
                "sourceId": goal.source_id, "completion": goal.completion, "parentId": goal.parent_id,
            });
            if let Some(at) = goal.first_review_at() {
                value["reviewAt"] = clock.value(at);
            }
            if let Some(timing) = goal.intended_time() {
                let bounds = clock.intended_bounds(timing);
                value["intendedTime"] =
                    bounds.map_or(Value::Null, |(from, through)| clock_range(from, through));
                // Compare only the displayed time ranges. A recurring review
                // can retain the original time as its scheduling anchor.
                if goal.status == "active"
                    && goal.review_every_seconds.is_none()
                    && bounds
                        .zip(earliest_now)
                        .is_some_and(|((_, through), earliest_now)| through < earliest_now)
                {
                    value["intendedTimePassed"] = Value::Bool(true);
                }
            }
            if let Some(cadence) = goal.review_every_seconds {
                value["reviewEverySeconds"] = json!(cadence);
            }
            if let Some(at) = goal.deferred_review_at().filter(|at| *at > now) {
                value["deferredReviewAt"] = clock.value(at);
            }
            if let Some(details) = goal.details.as_ref() {
                value["details"] = json!({
                    "importance": details.importance,
                    "reason": details.reason.as_ref().map(prompt_text),
                    "conditions": details.conditions.as_ref().map(prompt_text),
                    "progress": details.progress.as_ref().map(prompt_text),
                });
            }

            value
        })
        .collect::<Vec<_>>();
    let mut condition_cues: Vec<_> = own
        .attributes
        .iter()
        .filter_map(|attribute| attribute.condition_cue.as_ref())
        .collect();
    if let Some(history) = history {
        for ordinal in displayed {
            if let Some(cue) = history.remembered_condition(ordinal, read, &condition_cues, budget).map_err(packet_failure)? {
                condition_cues.push(cue);
            }
        }
    }
    let visit_cues: Vec<_> = own
        .visit_cues
        .iter()
        .map(|place| json!({"id": place.id, "label": prompt_text(&place.label)}))
        .collect();
    let mut facts = json!({"goals":goals,"plan":remaining(false)?,"paused":remaining(true)?,
        "planRevision":own.plan_revision,"attempts":pending_intentions(own)?,
        "conditionCues":condition_cues,"visitCues":visit_cues});
    if let Some(other_work) = own.blocked_plan_has_other_work {
        facts["blockedPlanHasOtherWork"] = json!(other_work);
    }
    Ok(facts)
}

/// Apply the permitted display conversion only to the outbound provider
/// fields. The captured intention still holds its exact text and binding.
fn pending_intentions(own: &RuntimeNpcSelfPrompt) -> Result<Vec<Value>, CallFailure> {
    own.intentions()
        .map(|intent| {
            let mut value = serde_json::Map::from_iter([
                ("id".into(), json!(intent.id)),
                ("description".into(), json!(prompt_text(intent.description))),
                ("normalized".into(), json!(prompt_text(intent.normalized))),
                ("targetEntityId".into(), json!(intent.target_entity_id)),
            ]);
            if let Some(slots) = intent.slots {
                value.insert("slots".into(), intention_prompt_value(slots)?);
            }
            value.insert("mode".into(), json!(intent.mode));
            value.insert("manifestRevision".into(), json!(intent.manifest_revision));
            value.insert("status".into(), json!(intent.status));
            if let Some(resolution) = intent.resolution {
                value.insert("resolution".into(), intention_prompt_value(resolution)?);
            }
            Ok(Value::Object(value))
        })
        .collect()
}

fn intention_prompt_value(value: &SqlCell) -> Result<Value, CallFailure> {
    Ok(match value {
        SqlCell::Null => Value::Null,
        SqlCell::Bool(value) => Value::Bool(*value),
        SqlCell::Number(value) => Value::Number(value.clone()),
        SqlCell::Text(value) => Value::String(prompt_text(value).into_owned()),
        SqlCell::Array(items) => Value::Array(
            items
                .iter()
                .map(intention_prompt_value)
                .collect::<Result<_, _>>()?,
        ),
        SqlCell::Object(fields) => Value::Object(
            fields
                .iter()
                .map(|(key, value)| intention_prompt_value(value).map(|value| (key.clone(), value)))
                .collect::<Result<_, _>>()?,
        ),
        // Admitted pending intentions and their slots/resolution use closed
        // field names. A prose conversion must never change a member identity.
        SqlCell::ExactObject(_) => return Err(CallFailure::Invalid),
    })
}

#[derive(Serialize)]
pub(super) struct RelativeBody {
    right: f64,
    above: f64,
    forward: f64,
}

pub(super) fn relative_body(
    origin: openlegend_simulation::state::Point,
    heading: f64,
    point: openlegend_simulation::state::Point,
) -> RelativeBody {
    let x = point.x - origin.x;
    let z = point.z - origin.z;
    let (sin, cos) = heading.sin_cos();
    RelativeBody {
        right: -cos * x + sin * z,
        above: point.y - origin.y,
        forward: sin * x + cos * z,
    }
}

fn received_body(
    clock: PersonalClock<'_>,
    own: &RuntimeNpcSelf,
    facet: RuntimeNpcObservedBody<'_>,
    name: &str,
    alias: &str,
    sight: Option<bool>,
) -> (String, Value) {
    let body = facet.body;
    let relative = relative_body(own.position(), own.heading, body.position);
    let opening = if sight == Some(true) { "I can see" } else { "Last observed" };
    let mut line = format!("{opening} {name} (ID:{alias}).");
    if let Some(detail) = &body.description {
        line.push_str(" Observed description: ");
        line.push_str(&prompt_text(detail));
    }
    for detail in &body.outward {
        line.push(' ');
        line.push_str(detail);
    }
    (
        line,
        json!({"reference": alias, "label": name, "relative": relative, "currentlyVisible": sight,
            "valueMeasuredFrom":clock.value(facet.value_measured_from),"valueMeasuredThrough":clock.value(facet.value_measured_through),
            "valueAcquiredAt":clock.value(facet.value_acquired_at),"confirmedThrough":clock.value(facet.confirmed_through),
        }),
    )
}

fn activity_requests(
    game: &CurrentServer,
    read: NpcActivityFacts<'_>,
    canonical: &HashMap<&str, String>,
) -> Result<Value, CallFailure> {
    let mut permitted = Vec::with_capacity(read.choices.len());
    for choice in read.choices {
        let (key, reference) = match choice.kind {
            "entity" => {
                let Some(alias) = canonical.get(choice.id.as_str()) else {
                    continue;
                };
                ("entityId", alias.as_str())
            }
            "definition" => ("definitionId", choice.id.as_str()),
            _ => return Err(CallFailure::Invalid),
        };
        let mut formatted = serde_json::Map::from_iter([
            ("label".into(), json!(prompt_text(&choice.label))),
            ("kind".into(), json!(choice.kind)),
            ("roles".into(), json!(choice.roles)),
            ("requestIds".into(), json!(choice.request_ids)),
        ]);
        if let Some(distance) = choice.distance {
            formatted.insert("distance".into(), json!(distance));
        }
        formatted.insert("accessible".into(), json!(choice.accessible));
        formatted.insert(key.to_owned(), json!(reference));
        permitted.push(Value::Object(formatted));
    }
    for (ordinal, value) in read.values.iter().enumerate() {
        let mut entry = json!({"label":prompt_text(&value.label),"kind":value.kind,"roles":[value.field],"requestIds":[value.request],"accessible":true});
        if let Some((field, parent)) = &value.parent {
            let presented = canonical
                .get(parent.as_str())
                .map(String::as_str)
                .unwrap_or(parent);
            entry["requires"] = json!({(field):presented});
        }
        match value.kind.as_str() {
            "place" => entry["entityId"] = json!(format!("known-place-{ordinal}")),
            "definition" => entry["definitionId"] = json!(&value.value),
            "choice" => entry["value"] = json!(&value.value),
            _ => return Err(CallFailure::Invalid),
        }
        permitted.push(entry);
    }
    let warnings: Vec<_> = read.warnings.iter().map(prompt_text).collect();
    let requests = &game.cognition.requests;
    Ok(json!({"requests":requests,"choices":permitted,"warnings":warnings}))
}

fn feelings(read: &RuntimeNpcFeelings) -> Result<String, CallFailure> {
    let mut summary = String::new();
    for feeling in &read.values {
        if !summary.is_empty() {
            summary.push(' ');
        }
        write!(summary, "I feel {}", feeling.feeling).map_err(invalid)?;
        if let Some(index) = feeling.concerning {
            let target = read.targets.get(index).ok_or(CallFailure::Invalid)?;
            summary.push_str(" concerning ");
            if target.myself {
                summary.push_str("myself");
            } else {
                let phrase = name_phrase(&target.name, NameArticle::Definite, false);
                summary.push_str(&prompt_text(&phrase));
            }
        }
        if let Some((value, min, max)) = feeling.intensity {
            let number = |value| serde_json::Number::from_f64(value).ok_or(CallFailure::Invalid);
            write!(
                summary,
                "; current intensity {} on the installed {}–{} scale",
                number(value)?,
                number(min)?,
                number(max)?
            )
            .map_err(invalid)?;
        }
        write!(summary, ". Source: {}; lifetime: ", feeling.coverage).map_err(invalid)?;
        if let Some(decay) = feeling.decay_per_hour {
            write!(
                summary,
                "decays by {decay} per game hour without a new interpretation"
            )
            .map_err(invalid)?;
        } else {
            summary.push_str(feeling.lifetime);
        }
        summary.push('.');
    }
    Ok(summary)
}

fn project_markers(value: &mut Value, canonical: &HashMap<&str, String>, issued: &[String]) {
    match value {
        Value::String(value) if value.contains("(ID:") => {
            let mut result = String::new();
            let mut rest = value.as_str();
            while let Some((prefix, tail)) = rest.split_once("(ID:") {
                let Some((id, next)) = tail.split_once(')') else {
                    break;
                };
                result.push_str(prefix);
                if id.is_empty() || id.contains('(') || id.chars().any(char::is_whitespace) {
                    result.push_str("(ID:");
                    result.push_str(id);
                    result.push(')');
                } else if let Some(reference) = canonical
                    .get(id)
                    .map(String::as_str)
                    .or_else(|| issued.iter().any(|reference| reference == id).then_some(id))
                {
                    result.push_str("(ID:");
                    result.push_str(reference);
                    result.push(')');
                } else {
                    result.push_str("(unrecognized identity)");
                }
                rest = next;
            }
            result.push_str(rest);
            *value = result;
        }
        Value::Object(fields) => {
            for (key, value) in fields {
                // These fields carry personal literal text, including quotation
                // and user-authored notes. Their routing handles are separate.
                if !matches!(
                    key.as_str(),
                    "experience"
                        | "recall"
                        | "conversation"
                        | "stimulus"
                        | "triggerFacts"
                        | "notepad"
                        | "knowledge"
                ) {
                    project_markers(value, canonical, issued);
                }
            }
        }
        Value::Array(items) => items
            .iter_mut()
            .for_each(|value| project_markers(value, canonical, issued)),
        _ => {}
    }
}

/// The server's exact admission and occurrence times stay in the ticket.
#[derive(Clone, Copy)]
struct PersonalClock<'a> {
    read: &'a RuntimeNpcRead,
    day: Option<&'a str>,
}

impl PersonalClock<'_> {
    fn bounds(self, at: f64) -> Option<(f64, f64)> {
        self.read.personal_time_range(at)
    }
    fn value(self, at: f64) -> Value {
        self.bounds(at).map_or(Value::Null, |(from, through)| clock_range(from, through))
    }
    fn intended_bounds(self, (at, through): (f64, Option<f64>)) -> Option<(f64, f64)> {
        through.map_or_else(|| self.bounds(at), |through| Some((at, through)))
    }
    fn intended(self, timing: (f64, Option<f64>)) -> Value {
        self.intended_bounds(timing)
            .map_or(Value::Null, |(from, through)| clock_range(from, through))
    }
    fn display(self, at: f64) -> String {
        let Some((from, through)) = self.bounds(at) else {
            return "No clock reading".into();
        };
        let offset = self.read.clock_offset_hours();
        let first = game_time(from, offset, self.day);
        if through - from <= 60.0 {
            return first;
        }
        format!("{} to {}", first, game_time(through, offset, self.day))
    }
    fn elapsed(self, from: f64, through: f64) -> Value {
        let Some(((start, latest_start), (end, latest_end))) = self.bounds(from).zip(self.bounds(through)) else {
            return Value::Null;
        };
        clock_range((end-latest_start).max(0.0), (latest_end-start).max(0.0))
    }
}

/// Display a captured reading without reassigning the precision of its
/// underlying receipt or the exact times used by native interpolation.
#[derive(Clone, Copy, serde::Serialize)]
#[serde(untagged)]
pub(super) enum PresentedTime {
    Exact(f64),
    Estimate { from: f64, through: f64 },
    Unavailable,
}

pub(super) fn presented_time(read: &RuntimeNpcRead, at: f64) -> PresentedTime {
    match read.personal_time_range(at) {
        Some((from, through)) if from == through => PresentedTime::Exact(from),
        Some((from, through)) => PresentedTime::Estimate { from, through },
        None => PresentedTime::Unavailable,
    }
}

pub(super) fn clock_range(from: f64, through: f64) -> Value {
    if from == through { json!(from) } else { json!({"from":from,"through":through}) }
}

pub(in crate::npc) fn game_time(at: f64, offset: f64, day: Option<&str>) -> String {
    let minutes = (at / 60.0 + offset * 60.0).floor() as i64;
    let clock = minutes.rem_euclid(24 * 60);
    let wall = format!("{:02}:{:02}", clock / 60, clock % 60);
    let day_number = minutes.div_euclid(24 * 60) + 1;
    day.map_or_else(
        || format!("{day_number}, {wall}"),
        |label| format!("{label} {day_number}, {wall}"),
    )
}
