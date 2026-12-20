//! One admitted decision keeps its original evidence, deadline and job ID
//! from preparation through settlement. Transport and database waits do not
//! occupy a simulation turn.

use crate::{
    authority::{Authority, AuthorizedScope},
    boot::CurrentServer,
    decision_dispatch::{
        CallAuthority, CallFailure, DecisionDispatch, DirectStageCapture, PreparedCall,
        decode_provider_bound, macrofold_generation_text, openai_generation_text,
    },
    decision_render::{BoundSchema, OfferedAction, RenderError, provider},
    live_save::LiveSaves,
    provider_transport::{
        PreparedProviderRequest, ProviderDestination,
        deployment::{Deployment, OutputPolicy, Preparation},
        macrofold::{BillingBinding, BillingMode},
    },
    store::{AdmittedJob, AttemptRequest, InferenceClass},
    world::DelayedDecisionClock,
};
use openlegend_simulation::{
    encoding::sha256_hex,
    experience::PersonalSourceRef,
    host::{ByteBudget, ByteReservation, CapacityError},
    records::SqlCell,
    runtime::{RuntimeError, RuntimeNpcOperations, RuntimeNpcStageWitness},
};
use serde_json::Value;
use std::{future::Future, sync::Arc};
use tokio::{sync::watch, time::Instant};

pub(super) mod escalation;
pub(super) mod prepare;
mod query;

pub(super) struct Models {
    pub(super) judgment: Model,
    pub(super) fast: Option<Model>,
    pub(super) complex: Option<Model>,
    pub(super) fast_deployment: Option<Model>,
    pub(super) complex_deployment: Option<Model>,
    pub(super) ceiling_micro_usd: u64,
    pub(super) background_ceiling: u64,
    pub(super) embedding: Option<Arc<super::semantic_index::EmbeddingModel>>,
    pub(super) escalation: Option<escalation::ConfiguredEscalation>,
}

impl Models {
    fn allowance(&self, work: &Work) -> u64 {
        if work.permit.is_some() { self.ceiling_micro_usd } else { self.background_ceiling }
    }

    pub(super) fn responses(&self, level: i32) -> impl Iterator<Item = &Model> {
        let (deployment, catalog) = match level {
            2 => (&self.fast_deployment, &self.fast),
            3 | 4 => (&self.complex_deployment, &self.complex),
            _ => (&None, &None),
        };
        deployment.iter().chain(catalog.iter())
    }

    pub(super) fn response_model(
        &self,
        level: i32,
        experiment: Option<&crate::lab::decisions::settings::Settings>,
        allowance: u64,
    ) -> Option<&Model> {
        let selection = experiment.and_then(|s| {
            if level == 2 {
                s.fast_model.as_deref()
            } else {
                s.complex_model.as_deref()
            }
        });
        self.responses(level)
            .find(|model| selection.is_none_or(|name| name == model.requested))
            // Do not offer a route that can never clear this job's ceiling.
            // The ledger still checks actual exposure at each dispatch.
            .filter(|model| allowance > 0 && model.amount_micro_usd <= allowance)
    }
}

#[derive(Clone)]
pub(super) struct Model {
    pub(super) destination: ProviderDestination,
    pub(super) requested: String,
    pub(super) macrofold: Option<provider::MacrofoldCatalog>,
    pub(super) deployment: Option<ConfiguredDeployment>,
    pub(super) direct_prices: Option<Arc<crate::provider_transport::openai::DirectPrices>>,
    pub(super) amount_micro_usd: u64,
    pub(super) output_tokens: usize,
    pub(super) effort: Option<&'static str>,
}

#[derive(Clone)]
pub(super) struct ConfiguredDeployment {
    pub(super) owner: Arc<Deployment>,
    pub(super) output: Option<OutputPolicy>,
}

impl Model {
    fn with_response_limits(
        &self,
        experiment: Option<&crate::lab::decisions::settings::Settings>,
    ) -> std::borrow::Cow<'_, Self> {
        let Some(limit) = experiment.and_then(|settings| settings.output_tokens) else {
            return std::borrow::Cow::Borrowed(self);
        };
        let mut selected = self.clone();
        // A deployment may have a stricter operator ceiling. Its description
        // also checks the serving revision's capabilities during preparation.
        selected.output_tokens = if self.deployment.is_some() {
            limit.min(self.output_tokens)
        } else {
            limit
        };
        std::borrow::Cow::Owned(selected)
    }

    pub(super) fn use_deployment(
        &mut self,
        deployment: ConfiguredDeployment,
        output_limit: Option<usize>,
    ) {
        self.requested = format!(
            "deployment:{}",
            deployment.owner.selection.model_binding.deployment_id
        );
        self.output_tokens = self
            .output_tokens
            .min(output_limit.unwrap_or(self.output_tokens));
        self.macrofold = None;
        self.direct_prices = None;
        self.effort = None;
        self.deployment = Some(deployment);
    }

    pub(super) fn billing(&self) -> Option<BillingBinding> {
        if let Some(deployment) = &self.deployment {
            Some(BillingBinding {
                mode: BillingMode::Byok,
                deployment: Some(deployment.owner.selection.pin()),
            })
        } else {
            self.macrofold.as_ref().map(|catalog| BillingBinding {
                mode: catalog.billing,
                deployment: None,
            })
        }
    }

    /// Prepare deployed judgments through the bounded same-origin description
    /// read. The normal dispatch still reserves spending and checks source at POST.
    pub(super) async fn judgment_request(
        &self,
        dispatch: &DecisionDispatch,
        budget: &ByteBudget,
        stopped: &watch::Receiver<bool>,
        deadline: Instant,
        id: &str,
        judgment: provider::Judgment<'_>,
    ) -> Result<PreparedProviderRequest, CallFailure> {
        if let Some(target) = &self.deployment {
            let operation = self.preparation(dispatch, budget, stopped, deadline);
            let output = target
                .owner
                .judgment(&operation, self.output_tokens)
                .await?;
            return Ok(provider::deployment_judgment_request(
                &self.destination,
                &target.owner,
                deadline,
                judgment,
                output,
                id,
                budget,
            )?);
        }
        let allowance = self.amount_micro_usd.to_string();
        Ok(provider::judgment_request(
            &self.destination,
            &self.requested,
            self.route(&allowance, deadline),
            judgment,
            self.output_tokens,
            id,
            budget,
        )?)
    }

    fn preparation<'a>(
        &'a self,
        dispatch: &'a DecisionDispatch,
        budget: &'a ByteBudget,
        stopped: &'a watch::Receiver<bool>,
        deadline: Instant,
    ) -> Preparation<'a> {
        Preparation {
            destination: &self.destination,
            network: dispatch.network(),
            budget,
            stopped,
            deadline,
        }
    }

    pub(super) fn route<'a>(
        &'a self,
        allowance: &'a str,
        deadline: Instant,
    ) -> Option<provider::MacrofoldRoute<'a>> {
        let catalog = self.macrofold.as_ref()?;
        let remaining = deadline.saturating_duration_since(Instant::now());
        let seconds = remaining
            .as_secs()
            .saturating_add(u64::from(remaining.subsec_nanos() > 0));
        Some(catalog.route(&self.requested, allowance, seconds))
    }
}

pub(super) struct Work {
    pub(super) lab_fields: Option<Arc<crate::lab::fields::Context>>,
    pub(super) hold_time: Option<crate::lab::decisions::HoldTime>,
    pub(super) settings: Option<Arc<crate::lab::decisions::settings::Settings>>,
    pub(super) job: Arc<AdmittedJob>,
    pub(super) actor: String,
    pub(super) source: Vec<PersonalSourceRef>,
    pub(super) accepted_cut: u64,
    pub(super) permit: Option<(Arc<Authority>, Arc<AuthorizedScope>)>,
    pub(super) cancellation: watch::Receiver<bool>,
    pub(super) deadline: Instant,
    pub(super) automatic: Option<AutomaticTrigger>,
}

pub(super) struct AutomaticTrigger {
    pub(super) route_choice: bool,
    pub(super) read: Arc<openlegend_simulation::runtime::RuntimeNpcTrigger>,
    pub(super) evidence: Option<String>,
    pub(super) causes: Vec<usize>,
    pub(super) goal_reviews: Vec<openlegend_simulation::runtime::ScheduleGoalReview>,
    pub(super) discovery: Option<Arc<super::discovery::DiscoveryDispatch>>,
}

impl Work {
    pub(super) fn reviewing_personal_sources(&self, include_thoughts: bool) -> Vec<&str> {
        let mut goals = Vec::new();
        if let Some(trigger) = &self.automatic {
            for review in &trigger.goal_reviews {
                if (include_thoughts || !review.thought) && !goals.contains(&review.id.as_str()) {
                    goals.push(review.id.as_str());
                }
            }
        }
        goals
    }

    fn stimulus_event(&self)->Option<&str>{
        self.job.job.request.composer.as_ref().and_then(|c|c.event_id.as_deref()).or(self.job.job.player_speech_event_id.as_deref())
    }

    fn personal_review_only(&self) -> bool {
        self.automatic
            .as_ref()
            .is_some_and(|trigger| {
                self.source.is_empty()
                    && self.stimulus_event().is_none()
                    && !trigger.route_choice && trigger.evidence.is_none()
                    && trigger.causes.is_empty()
                    && !trigger.goal_reviews.is_empty()
            })
    }

    fn deadline(&self) -> Instant {
        self.deadline
            + self
                .hold_time
                .as_ref()
                .map(|credit| credit.duration())
                .unwrap_or_default()
    }

    fn discovery(&self) -> Option<Arc<super::discovery::DiscoveryDispatch>> {
        self.automatic.as_ref().and_then(|automatic| automatic.discovery.clone())
    }
}

/// Store the decision future once on the funded heap. Its large stages would
/// otherwise be carried inline by the director and signed speech handler.
pub(super) fn start<'a>(
    game: &'a Arc<CurrentServer>,
    saves: &'a Arc<LiveSaves>,
    dispatch: &'a Arc<DecisionDispatch>,
    models: &'a Models,
    work: Work,
    reflection: &'a mut Option<prepare::reflection::Recommendation>,
) -> Result<impl Future<Output = Result<(), CallFailure>> + 'a, CallFailure> {
    fund_pending(
        game.host.budget(),
        run(game, saves, dispatch, models, work, reflection),
    )
    .map_err(|error| prepare::packet_failure(error.into()))
}

/// Reserve the future's inline storage, then pin it on the heap so callers
/// move only its pointer. The reservation follows the future through completion
/// or cancellation. Data the future allocates still needs its own reservation.
fn fund_pending<F: Future>(
    budget: &ByteBudget,
    operation: F,
) -> Result<impl Future<Output = F::Output> + use<F>, CapacityError> {
    let custody = budget.reserve(std::mem::size_of_val(&operation))?;
    let owned = (Box::pin(operation), custody);
    Ok(async move {
        // Keep the charge until after the box drops, including before first poll.
        let mut owned = owned;
        owned.0.as_mut().await
    })
}

async fn run(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    dispatch: &Arc<DecisionDispatch>,
    models: &Models,
    mut work: Work,
    reflection: &mut Option<prepare::reflection::Recommendation>,
) -> Result<(), CallFailure> {
    openlegend_simulation::profile_body!(
        NPC,
        {
            if let Some(control)=&dispatch.lab {
                work.lab_fields=Some(crate::lab::fields::Context::select(game,control,&work.actor,work.permit.as_ref()).await?);
            }
            // The original route judgment is already part of this decision.
            // A later handoff cannot acquire a new clock after a pause.
            let offered_fallback = work.permit.is_none()
                && work
                    .automatic
                    .as_ref()
                    .is_some_and(|trigger| trigger.discovery.is_none());
            let conversation_fallback = work.job.job.kind == "chat"
                && work.permit.is_some()
                && work.automatic.is_none();
            let configured_fallback = models
                .escalation
                .as_ref()
                .filter(|_| offered_fallback || conversation_fallback)
                .map(|route| (route, game.world.delayed_decision_clock()));
            let mut stop = work.cancellation.clone();
            let mut collected = tokio::select! {
                biased;
                _ = stopped(&mut stop) => return Err(CallFailure::Cancelled),
                prepared = tokio::time::timeout_at(work.deadline(),prepare::collect(game, dispatch, models.embedding.as_deref(), &work, dispatch.stage_captures().is_some())) => {
                    prepared.map_err(|_| CallFailure::Stale("decision-deadline"))?.map_err(|error| error.at("preparation"))?
                }
            };
            ensure_running(&work)?;
            let review = tokio::select! {
                biased;
                _ = stopped(&mut stop) => return Err(CallFailure::Cancelled),
                review = tokio::time::timeout_at(work.deadline(), collected.review(game, &work, dispatch, models.embedding.as_deref())) => {
                    review.map_err(|_| CallFailure::Stale("decision-deadline"))?.map_err(|error| error.at("recall-preparation"))?
                }
            };
            if let Some(review) = review {
                let answered = match recall_attention(game, dispatch, &work, models, &review).await
                {
                    Ok(answered) => Some(answered),
                    Err(error) => match error.cause().1 {
                        CallFailure::Cancelled
                        | CallFailure::CompletionUnconfirmed
                        | CallFailure::Authority(_)
                        | CallFailure::Commit(_)
                        | CallFailure::World(_) => return Err(error),
                        CallFailure::Stale(reason)
                            if !matches!(
                                *reason,
                                "native-response-prepared-witness" | "world-publication-busy"
                            ) =>
                        {
                            return Err(error);
                        }
                        _ => None,
                    },
                };
                // Optional relevance failure cannot erase required context. Keep the
                // original read and freshly bind only the evidence the decision uses.
                // The next eligibility/authority checks still refuse stale or cancelled work.
                ensure_running(&work)?;
                collected.accept_review(review.ticket, game, |index| {
                    answered.as_ref()?.predicate(&format!("c{index}"))
                })?;
            }
            let mut prepared = tokio::select! {
                biased;
                _ = stopped(&mut stop) => return Err(CallFailure::Cancelled),
                prepared = tokio::time::timeout_at(work.deadline(),prepare::finish(game, &work, collected)?) => {
                    prepared.map_err(|_| CallFailure::Stale("decision-deadline"))?.map_err(|error| error.at("preparation"))?
                }
            };
            let route_remembered_walks = if prepared.review_walks {
                prepared.offer_remembered_walks(game).await?
            } else {
                false
            };
            prepared.append_route_coarse_sight()?;
            if prepared.addressed && prepared.speech_trigger {
                prepared.route.omit_response_format();
            }
            ensure_running(&work)?;
            let budget = game.host.budget();
            let route_questions = game
                .cognition
                .route_questions(prepared.addressed, prepared.speech_trigger)
                .map_err(|error| generation_failure(error).at("route"))?;
            let allowance = models.allowance(&work);
            let mut offered_generation = [None, None, None];
            for (slot, (level, key)) in offered_generation
                .iter_mut()
                .zip(route_questions.generation_levels())
            {
                *slot = models
                    .response_model(level, work.settings.as_deref(), allowance)
                    .map(|model| (level, key, model));
            }
            let questions = route_questions
                .bind(
                    |key| {
                        offered_generation.iter().flatten().any(|(_, offered, _)| key == *offered)
                    },
                    budget,
                )
                .map_err(|error| generation_failure(error).at("route"))?;
            let source = prepared.ticket.clone();
            let decision = &models.judgment;
            let operation = ":attempt:0:route";
            let id = format!("{}{operation}", work.job.job.id);
            let input = provider::Judgment {
                state: provider::JudgmentState::Prompt(prepared.route.as_str()),
                questions: questions.as_value(),
            };
            let request = decision
                .judgment_request(
                    dispatch,
                    budget,
                    &work.cancellation,
                    work.deadline(),
                    &id,
                    input,
                )
                .await
                .map_err(|error| error.at("route"))?;
            let parse_budget = budget.clone();
            let route_capture = dispatch
                .lab
                .as_ref()
                .filter(|_|work.job.job.request.composer.is_none())
                .and_then(|_| work.permit.as_ref())
                .zip(dispatch.stage_captures())
                .and_then(|((_, owner), captures)| {
                    let proof = prepared
                        .context
                        .direct_stage_witness(&source, &[], budget)?;
                    captures.prepare(proof, &request, &id, owner.scope.grant_revision, work.lab_fields.clone().filter(|f|f.history.is_some()), budget)
                });
            let observed = dispatch
                .submit(
                    side(
                        &work,
                        decision,
                        allowance,
                        id,
                        request,
                        InferenceClass::Jev,
                        "route",
                        1,
                        prepared.route.as_str(),
                        prepared.through,
                    )?,
                    CallAuthority {
                        lab_fields: work.lab_fields.clone(),
                        hold_time: work.hold_time.clone(),
                        source,
                        speaker: work.permit.clone(),
                        discovery: work.discovery(),
                        stage_capture: route_capture,
                        remembered_places: route_remembered_walks,
                    },
                    work.cancellation.clone(),
                    decode_provider_bound(
                        decision.billing(),
                        true,
                        parse_budget.clone(),
                        move |parsed| {
                            provider::decode_judgment(parsed, questions.as_value(), &parse_budget)
                                .map_err(generation_failure)
                        },
                    ),
                )
                .await
                .map_err(|error| error.at("route"))?;
            ensure_running(&work)?;
            if observed.choice("reflection") == Some("yes")
                && let Some(source) = work.source.first()
            {
                *reflection = prepare::reflection::Recommendation::from_decision(
                    &prepared.ticket, source, budget,
                );
            }
            let route = observed.choice("route").ok_or(CallFailure::Invalid.at("route"))?;
            #[cfg(feature = "profile-campaign")]
            crate::profile::reaction::mark("route", || {
                let level = route.strip_prefix("level")
                    .and_then(|level| level.parse().ok())
                    .unwrap_or(0);
                [
                    ("job", crate::profile::reaction::opaque(&work.job.job.id)),
                    ("level", level),
                ]
            });
            // A sole timed goal can rate a practical next step without buying generation
            // when the winning score is low. See docs/technical/goals-and-intentions/cognition.md.
            let rating_without_escalation = route == "level1"
                && observed.probability("route", "level1").is_some_and(|score| score < 0.5)
                && route_remembered_walks
                && !prepared.speech_trigger
                && work.personal_review_only()
                && work.automatic.as_ref().is_some_and(|trigger| {
                    matches!(trigger.goal_reviews.as_slice(), [review] if !review.thought && review.key.is_none())
                })
                && observed.strictly_prefers("route", "level1");
            if route == "native" {
                return finish_unchanged(game, saves, work, prepared.ticket, Unchanged::Native).await;
            }
            let choose = route == "level1";
            // The higher route is the first reply-generation attempt for the
            // original conversation. A completed ordinary generation never
            // returns here to buy another answer.
            if !choose
                && conversation_fallback
                && prepared.addressed
                && let Some((fallback, clock)) = configured_fallback.as_ref().filter(|(fallback, _)| {
                    fallback.permits(escalation::Reason::SemanticEscalation)
                })
            {
                #[cfg(feature = "profile-campaign")]
                trace_escalation(&work, escalation::Reason::SemanticEscalation);
                return escalation::respond(
                    game,
                    saves,
                    dispatch,
                    fallback,
                    work,
                    prepared,
                    clock.clone(),
                )
                .await
                .map_err(|error| error.at("decision-escalation"));
            }
            let include_actions = choose
                || !prepared.speech_trigger
                || observed.choice("possibleAction") != Some("no")
                || observed.probability("possibleAction", "no").unwrap_or(0.0) < 0.8;
            let mut selected = Vec::new();
            if include_actions {
                let fallback = configured_fallback.filter(|_| {
                    offered_fallback && choose && !rating_without_escalation
                        && escalation::has_action(&prepared)
                });
                let configured = fallback.as_ref().map(|(route, _)| *route);
                let accepted = action_attention(
                    game,
                    dispatch,
                    &work,
                    &prepared,
                    decision,
                    allowance,
                    choose,
                    rating_without_escalation,
                    configured,
                )
                .await;
                let reconsider = match accepted {
                    Ok(Some(ActionAttention::Rated(rated, rated_context))) => {
                        let mut best = None;
                        let threshold = if choose {
                            game.cognition.choice_threshold
                        } else {
                            0.5
                        };
                        for offer in &prepared.context.offers {
                            if let Some(value) = rated
                                .predicate(&offer.id)
                                .filter(|value| *value >= threshold)
                            {
                                selected.push(offer);
                                if best.is_none_or(|(_, rating)| value > rating) {
                                    best = Some((offer, value));
                                }
                            }
                        }
                        if choose && let Some((offer, _)) = best {
                            let picked = (!offer.no_intervention).then_some(offer);
                            if let Some(((route, clock), picked)) = fallback
                                .as_ref()
                                .filter(|(route, _)| {
                                    route.permits(escalation::Reason::NativeRejection)
                                })
                                .zip(picked)
                                .filter(|(_, offer)| !offer.remembered_walk)
                            {
                                let Some(refused) = apply_choice(
                                    game,
                                    saves,
                                    &work,
                                    prepared.ticket.clone(),
                                    picked,
                                    true,
                                    None,
                                )
                                .await?
                                else {
                                    return Ok(());
                                };
                                let eligible = Instant::now();
                                let selected =
                                    budget.reserve(picked.id.len()).map_err(response_capacity)?;
                                let alias = (picked.id.clone(), selected);
                                #[cfg(feature = "profile-campaign")]
                                trace_escalation(&work, escalation::Reason::NativeRejection);
                                return escalation::reconsider_rejected(
                                    game,
                                    saves,
                                    dispatch,
                                    route,
                                    work,
                                    prepared,
                                    rated_context,
                                    alias,
                                    refused,
                                    eligible,
                                    clock.clone(),
                                )
                                .await
                                .map_err(|error| error.at("decision-escalation"));
                            }
                            if let Some(choice) = picked {
                                return apply_choice(
                                    game,
                                    saves,
                                    &work,
                                    prepared.ticket,
                                    choice,
                                    false,
                                    None,
                                )
                                .await
                                .map(|_| ());
                            }
                            return finish_unchanged(
                                game,
                                saves,
                                work,
                                prepared.ticket,
                                Unchanged::Continue,
                            )
                            .await;
                        }
                        fallback.as_ref().and_then(|(route, clock)| {
                            let reason = escalation::reason(&prepared, &rated, &rated_context)?;
                            route
                                .permits(reason)
                                .then_some((*route, clock, rated_context, reason))
                        })
                    }
                    Ok(Some(ActionAttention::Recovery(reason, context))) => fallback
                        .as_ref()
                        .filter(|(route, _)| route.permits(reason))
                        .map(|(route, clock)| (*route, clock, context, reason)),
                    Ok(None) => None,
                    // A settled optional judgment can have unusable ratings. Keep
                    // the permitted offers and let the generation dispatch recheck
                    // the same decision. A local reservation failure stops here, before
                    // buying a generation the server may be unable to handle. A level-one
                    // rating is the decision itself.
                    Err(error) if !choose && matches!(error.cause().1, CallFailure::Invalid) => {
                        ensure_running(&work)?;
                        selected.extend(&prepared.context.offers);
                        None
                    }
                    Err(error) => return Err(error.at("action-attention")),
                };
                if let Some((route, clock, context, reason)) = reconsider {
                    #[cfg(feature = "profile-campaign")]
                    trace_escalation(&work, reason);
                    return escalation::run(
                        game,
                        saves,
                        dispatch,
                        route,
                        work,
                        prepared,
                        context,
                        reason,
                        None,
                        clock.clone(),
                    )
                    .await
                    .map_err(|error| error.at("decision-escalation"));
                }
            }
            let mut generation = offered_generation.into_iter().flatten();
            let (level, _, model) = if choose {
                let mut best = None;
                if !rating_without_escalation {
                    for offer @ (_, key, _) in generation {
                        let score = observed.probability("route", key)
                            .ok_or(CallFailure::Invalid.at("route"))?;
                        if best.as_ref().is_none_or(|(prior, _)| score > *prior) {
                            best = Some((score, offer));
                        }
                    }
                }
                let Some((_, offer)) = best else {
                    return finish_unchanged(
                        game,
                        saves,
                        work,
                        prepared.ticket,
                        Unchanged::NoSelection,
                    )
                    .await;
                };
                offer
            } else {
                generation.find(|(_, key, _)| *key == route)
                    .ok_or(CallFailure::Invalid.at("route"))?
            };
            let model = model.with_response_limits(work.settings.as_deref());
            // The route already rendered required context with query support
            // and without these optional additions. Reuse its exact byte count.
            let mut offered = selected
                .into_iter()
                .filter(|offer| !offer.remembered_walk)
                .map(|offer| OfferedAction {
                    id: &offer.id,
                    description: &offer.caption,
                })
                .collect::<Vec<_>>();
            let mut scene_bytes = prepared.generation_remaining;
            let query_bytes = game.cognition.query_instruction_bytes();
            let query_origin = prepared.ticket.received_query_origin()
                .filter(|_| query_bytes <= scene_bytes);
            let questions_offered = query_origin.is_some();
            if questions_offered {
                scene_bytes -= query_bytes;
            }
            let include_actions = if include_actions {
                match game
                    .cognition
                    .fit_prompt_actions(&mut offered, scene_bytes)
                    .map_err(generation_failure)
                    .map_err(|error| error.at("generation-prompt"))?
                {
                    Some(remaining) => {
                        scene_bytes = remaining;
                        true
                    }
                    None => false,
                }
            } else {
                false
            };
            prepared.context.fields["situationQueries"] = questions_offered.into();
            let regions = query_origin
                .map(|(original, limits)| {
                    // The opaque region aliases have the same lifetime as this
                    // decision's original evidence, not the later live scene.
                    query::Regions::offer(
                        original,
                        limits,
                        prepared.context.reference_scope(),
                        &prepared.frame,
                        &prepared.context.fields["receivedSituation"],
                        scene_bytes,
                        budget,
                    )
                })
                .transpose()
                .map_err(|error| error.at("generation-preparation"))?
                .flatten();
            if let Some(regions) = &regions {
                regions
                    .present(&mut prepared.context.fields["receivedSituation"])
                    .map_err(|error| error.at("generation-preparation"))?;
            }
            ensure_running(&work)?;
            prepared.prepare_remembered_places(game).await?;
            let (response, schema) = prepared
                .context
                .render_response(
                    game,
                    &offered,
                    include_actions,
                    None,
                    prepared.ticket.remembered_move_choices(),
                    None,
                )
                .map_err(|error| error.at("generation-preparation"))?;
            let reply_player = if prepared.addressed {
                prepared.context.preview_player.as_ref()
            } else {
                None
            };
            let stage_proof = if schema.discloses_remembered_places() || schema.discloses_trade_baskets()
                || work.job.job.request.composer.is_some() {
                None
            } else {
                prepared.context.direct_stage_witness(&prepared.ticket, &offered, budget)
            };
            let (parsed, mut captured_stage) = generate(
                game,
                dispatch,
                &work,
                &model,
                allowance,
                "generate",
                level,
                GenerationView {
                    ticket: &prepared.ticket,
                    prompt: &response,
                    reply_player,
                    through: prepared.through,
                    queries: questions_offered,
                    stage_proof,
                },
                schema,
            )
            .await?;
            drop(response);
            ensure_running(&work)?;
            let (value, custody, ticket) = match query::Draft::read(parsed)? {
                query::Draft::Decision(value, custody) => (value, custody, prepared.ticket),
                query::Draft::Questions(questions, held) => {
                    drop(captured_stage.take());
                    let prior = Arc::try_unwrap(prepared.ticket)
                        .map_err(|_| CallFailure::Stale("native-response-ticket-retained"))?;
                    let (original, mut current, mut binding, policy) = game
                        .world
                        .reopen_npc_for_queries(prior, work.permit.clone())
                        .await
                        .map_err(prepare::binding_failure)?;
                    let (original, historical) = if query::HistoryReads::requested(&questions) {
                        // The originating read already funds its own backing.
                        // Keep this optional storage future off ordinary NPC
                        // worker stacks, including while the accepted read moves.
                        let read = query::HistoryReads::prepare(
                            &game.world, Box::new(original), &current, &binding, &questions, budget,
                        );
                        let _storage = budget.reserve(std::mem::size_of_val(&read)).map_err(response_capacity)?;
                        let mut cancelled = work.cancellation.clone();
                        let (selected, history) = tokio::select! {
                            biased;
                            _ = stopped(&mut cancelled) =>
                                return Err(CallFailure::Cancelled.at("situation-history")),
                            _ = tokio::time::sleep_until(work.deadline()) =>
                                return Err(CallFailure::Stale("decision-deadline").at("situation-history")),
                            prepared = Box::pin(read) => prepared?,
                        };
                        (*selected, history)
                    } else {
                        (original, query::HistoryReads::empty(budget)?)
                    };
                    let impact = if include_actions && questions.iter().any(|question|
                        question.get("kind").and_then(SqlCell::as_str) == Some("structural-impact"))
                    {
                        let read = query::prepare_impact(game, &questions, &binding, &original, &current, &policy);
                        let _storage = budget.reserve(std::mem::size_of_val(&read)).map_err(response_capacity)?;
                        let mut cancelled = work.cancellation.clone();
                        tokio::select! {
                            biased;
                            _ = stopped(&mut cancelled) =>
                                return Err(CallFailure::Cancelled.at("situation-structural-impact")),
                            _ = tokio::time::sleep_until(work.deadline()) =>
                                return Err(CallFailure::Stale("decision-deadline").at("situation-structural-impact")),
                            prepared = Box::pin(read) => prepared?,
                        }
                    } else { None };
                    prepared.context.fields["situationQueries"] = false.into();
                    let (response, schema) = {
                        let answers = query::answer(
                            &questions,
                            &binding,
                            &original,
                            &current,
                            &policy,
                            budget,
                            prepared.context.reference_scope(),
                            &prepared.frame,
                            regions.as_ref(),
                            &historical,
                            impact,
                        )?;
                        let (response, schema) = prepared
                            .context
                            .render_response(
                                game,
                                &offered,
                                include_actions,
                                Some(&answers),
                                current.remembered_move_choices(),
                                None,
                            )
                            .map_err(|error| error.at("situation-query-preparation"))?;
                        answers.bind(&mut binding, &mut current)?;
                        (response, schema)
                    };
                    drop(questions);
                    drop(held);
                    ensure_running(&work)?;
                    let origin = work.automatic.as_ref().map(|trigger| trigger.read.clone());
                    let ticket = game.world
                        .bind_npc(original, current, binding, origin)
                        .await
                        .map_err(prepare::binding_failure)?;
                    let (parsed, _) = generate(
                        game,
                        dispatch,
                        &work,
                        &model,
                        allowance,
                        "generate-query-answer",
                        level,
                        GenerationView {
                            ticket: &ticket,
                            prompt: &response,
                            reply_player,
                            through: prepared.through,
                            queries: false,
                            stage_proof: None,
                        },
                        schema,
                    )
                    .await?;
                    match query::Draft::read(parsed)? {
                        query::Draft::Decision(value, custody) => (value, custody, ticket),
                        query::Draft::Questions(..) => {
                            return Err(CallFailure::Invalid.at("generate-query-answer"));
                        }
                    }
                }
            };
            ensure_running(&work)?;
            let payload = effects(value, custody, &prepared.frame, &saves.voices, &work.job.job.id)
                .map_err(|error| error.at("response-validation"))?;
            let deadline = work.deadline();
            super::apply::apply(
                saves,
                game,
                &work.job,
                ticket,
                payload,
                work.permit,
                work.cancellation,
                deadline,
                dispatch.previews().get(&work.job.job.id),
                None,
                dispatch.stage_captures().zip(captured_stage),
            )
            .await
            .map(|_| ())
            .map_err(|error| error.at("response-application"))
        },
        CallFailure::profile_outcome
    )
}

/// A later, separately funded answer uses the same generation and provider
/// envelope owners as the first draft. The caller supplies the exact ticket.
struct GenerationView<'a> {
    ticket: &'a Arc<openlegend_simulation::runtime::RuntimeNpcResponseTicket>,
    prompt: &'a crate::decision_render::PreparedPrompt,
    reply_player: Option<&'a String>,
    through: u64,
    queries: bool,
    stage_proof: Option<(RuntimeNpcStageWitness, ByteReservation)>,
}

async fn generate(
    game: &CurrentServer,
    dispatch: &Arc<DecisionDispatch>,
    work: &Work,
    model: &Model,
    ceiling: u64,
    stage: &'static str,
    level: i32,
    view: GenerationView<'_>,
    schema: BoundSchema,
) -> Result<(provider::GenerationOutput, Option<Arc<DirectStageCapture>>), CallFailure> {
    let budget = game.host.budget();
    let schema = Arc::new(schema);
    let allowance = model.amount_micro_usd.to_string();
    let id = format!("{}:attempt:0:{stage}", work.job.job.id);
    let instructions_bytes = if view.queries {
        game.cognition
            .response_instructions
            .len()
            .saturating_add(game.cognition.query_instruction_bytes())
    } else {
        0
    };
    let _instructions_custody = budget
        .reserve(instructions_bytes)
        .map_err(response_capacity)
        .map_err(|error| error.at("generation-instructions"))?;
    let instructions = if view.queries {
        std::borrow::Cow::Owned(format!(
            "{} {}",
            game.cognition.response_instructions, game.cognition.query_instructions
        ))
    } else {
        std::borrow::Cow::Borrowed(game.cognition.response_instructions.as_str())
    };
    let capabilities = if let Some(target) = &model.deployment {
        let operation = model.preparation(dispatch, budget, &work.cancellation, work.deadline());
        Some(
            target
                .owner
                .generation(
                    &operation,
                    target.output.expect("configured response output policy"),
                    schema.value(),
                    model.output_tokens,
                )
                .await
                .map_err(|error| error.at(stage))?,
        )
    } else {
        None
    };
    let stream_available = capabilities.map_or(model.macrofold.is_some(), |mode| mode.streaming);
    let preview = if stream_available && view.reply_player.is_some() {
        work.permit
            .as_ref()
            .zip(view.reply_player)
            .and_then(|((authority, scope), player)| {
                super::preview::PreviewAttempt::new(
                    authority.clone(),
                    scope.clone(),
                    work.job.clone(),
                    work.cancellation.clone(),
                    schema.clone(),
                    player,
                    budget,
                )
            })
    } else {
        None
    };
    let generation = provider::Generation {
        schema_name: "npc_response",
        schema: schema.value(),
        instructions: &instructions,
        prompt: view.prompt.as_str(),
        effort: model.effort,
        max_output_tokens: capabilities.map_or(model.output_tokens, |mode| mode.output_tokens),
        stream: preview.is_some(),
        direct_json_schema_bytes: model.direct_prices.as_ref()
            .map(|_| provider::npc_schema_bytes(schema.value()))
            .transpose()
            .map_err(generation_failure)?,
    };
    let request = if let Some((target, capabilities)) = model.deployment.as_ref().zip(capabilities)
    {
        provider::deployment_generation_request(
            &model.destination,
            &target.owner,
            &allowance,
            work.deadline(),
            capabilities.mode,
            generation,
            &id,
            budget,
        )?
    } else {
        provider::generation_request(
            &model.destination,
            &model.requested,
            model.route(&allowance, work.deadline()),
            model.direct_prices.as_ref(),
            generation,
            &id,
            budget,
        )?
    };
    let capture = view
        .stage_proof
        .zip(dispatch.stage_captures())
        .zip(work.permit.as_ref())
        .and_then(|((proof, captures), (_, owner))| {
            captures.prepare(proof, &request, &id, owner.scope.grant_revision, work.lab_fields.clone().filter(|f|f.history.is_some()), budget)
        });
    let shared_generation = model.destination.route() == crate::provider_transport::ProviderRoute::WorkerGenerate;
    let macrofold = model.billing();
    let parse_budget = budget.clone();
    let remembered_places = schema.discloses_remembered_places();
    let mut call = side(
        work,
        model,
        ceiling,
        id,
        request,
        InferenceClass::OpenAi,
        stage,
        level,
        view.prompt.as_str(),
        view.through,
    )?;
    call.preview = preview;
    dispatch
        .submit_with_capture(
            call,
            CallAuthority {
                lab_fields: work.lab_fields.clone(),
                hold_time: work.hold_time.clone(),
                source: view.ticket.clone(),
                speaker: work.permit.clone(),
                discovery: work.discovery(),
                stage_capture: capture,
                remembered_places,
            },
            work.cancellation.clone(),
            decode_provider_bound(macrofold, false, parse_budget.clone(), move |value| {
                if shared_generation {
                    let bytes=openlegend_simulation::encoding::json_record_len(value).map_err(|_|CallFailure::Invalid)?;
                    if bytes>40_000 { return Err(CallFailure::Invalid); }
                    let _custody=parse_budget.reserve(bytes).map_err(|_|CallFailure::DecisionCapacity)?;
                    let text=serde_json::to_string(value).map_err(|_|CallFailure::Invalid)?;
                    provider::generation_output(&text,&schema,&parse_budget).map_err(generation_failure)
                } else if macrofold.is_some() {
                    let text = macrofold_generation_text(value)?;
                    provider::generation_output(text, &schema, &parse_budget)
                        .map_err(generation_failure)
                } else {
                    direct_output(value, &schema, &parse_budget)
                }
            }),
        )
        .await
        .map_err(|error| error.at(stage))
}

async fn stopped(watch: &mut watch::Receiver<bool>) {
    while !*watch.borrow() && watch.changed().await.is_ok() {}
}

#[cfg(feature = "profile-campaign")]
fn trace_escalation(work: &Work, reason: escalation::Reason) {
    crate::profile::reaction::mark("decision-escalation", || {
        [
            ("job", crate::profile::reaction::opaque(&work.job.job.id)),
            ("reason", reason as u64),
        ]
    });
}

enum Unchanged {
    Native,
    Continue,
    NoSelection,
}

/// Preserve the reason for doing nothing without inventing a world event.
async fn finish_unchanged(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    work: Work,
    ticket: Arc<openlegend_simulation::runtime::RuntimeNpcResponseTicket>,
    reason: Unchanged,
) -> Result<(), CallFailure> {
    let (stage, condition, message) = match reason {
        Unchanged::Native => (
            "route",
            "native",
            "The character chose to continue without a new response.",
        ),
        Unchanged::Continue => (
            "action-attention",
            "continued",
            "The character chose to continue their current behavior.",
        ),
        Unchanged::NoSelection => (
            "action-attention",
            "no-selection",
            "No action was selected.",
        ),
    };
    ensure_running(&work)?;
    let (dispatched, received) = game
        .store
        .conversation_transfers(&work.job.job.id)
        .await
        .map_err(|error| CallFailure::World(error.into()))?;
    let terminal = work
        .job
        .advance(
            crate::player_events::SpeechReplyStatus::Completed,
            message.into(),
            Some(crate::store::TerminalOutcome {
                stage: stage.into(),
                condition: condition.into(),
                dispatched,
                received,
                applied: false,
            }),
            game.host.budget(),
        )
        .map_err(|error| CallFailure::World(error.into()))?;
    drop(ticket);
    game.store
        .put_conversation_job(terminal)
        .await
        .map_err(CallFailure::Commit)?;
    saves.signal_view();
    Ok(())
}

async fn apply_choice(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    work: &Work,
    ticket: Arc<openlegend_simulation::runtime::RuntimeNpcResponseTicket>,
    choice: &prepare::NativeOffer,
    reconsider: bool,
    delayed_clock: Option<DelayedDecisionClock>,
) -> Result<Option<super::apply::RefusedChoice>, CallFailure> {
    let mode = if choice.transition == "continue" {
        "enqueue"
    } else {
        choice.transition
    };
    let budget = game.host.budget();
    let payload = if choice.remembered_walk {
        ticket.remembered_walk(&choice.id, budget)
    } else {
        RuntimeNpcOperations::known_action(&choice.id, mode, reconsider, budget)
    }
    .map_err(|error| CallFailure::World(error.into()).at("response-preparation"))?;
    super::apply::apply(
        saves,
        game,
        &work.job,
        ticket,
        (payload, Vec::new()),
        work.permit.clone(),
        work.cancellation.clone(),
        work.deadline(),
        None,
        delayed_clock,
        None,
    )
    .await
    .map_err(|error| error.at("response-application"))
}

async fn recall_attention(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    work: &Work,
    models: &Models,
    review: &prepare::RecallReview,
) -> Result<provider::JudgmentAnswer, CallFailure> {
    let budget = game.host.budget();
    let decision = &models.judgment;
    let id = format!("{}:attempt:0:attention:0", work.job.job.id);
    let attended = review.request.clone();
    let request = decision
        .judgment_request(
            dispatch,
            budget,
            &work.cancellation,
            work.deadline(),
            &id,
            provider::Judgment {
                state: provider::JudgmentState::Structured(&attended.state),
                questions: &attended.questions,
            },
        )
        .await?;
    let evidence_digest = openlegend_simulation::encoding::hex_bytes(&request.digest);
    let parser = budget.clone();
    dispatch
        .submit(
            side(
                work,
                decision,
                models.allowance(work),
                id,
                request,
                InferenceClass::Jev,
                "attention",
                1,
                &evidence_digest,
                review.through,
            )?,
            CallAuthority {
                lab_fields: work.lab_fields.clone(),
                hold_time: work.hold_time.clone(),
                source: review.ticket.clone(),
                speaker: work.permit.clone(),
                discovery: work.discovery(),
                stage_capture: None,
                remembered_places: false,
            },
            work.cancellation.clone(),
            decode_provider_bound(decision.billing(), true, budget.clone(), move |output| {
                provider::decode_optional_attention(output, &attended.questions, &parser)
                    .map_err(generation_failure)
            }),
        )
        .await
}

enum ActionAttention {
    Rated(
        provider::JudgmentAnswer,
        Arc<crate::decision_render::BoundAttention>,
    ),
    Recovery(
        escalation::Reason,
        Arc<crate::decision_render::BoundAttention>,
    ),
}

async fn action_attention(
    game: &Arc<CurrentServer>,
    dispatch: &Arc<DecisionDispatch>,
    work: &Work,
    prepared: &prepare::Prepared,
    decision: &Model,
    ceiling: u64,
    choose: bool,
    require_review_choices: bool,
    fallback: Option<&escalation::ConfiguredEscalation>,
) -> Result<Option<ActionAttention>, CallFailure> {
    let budget = game.host.budget();
    let id = format!("{}:attempt:0:action-attention", work.job.job.id);
    let offers = prepared
        .context
        .offers
        .iter()
        .filter(|offer| choose || !offer.remembered_walk)
        .map(|offer| OfferedAction {
            id: &offer.id,
            description: &offer.caption,
        })
        .collect::<Vec<_>>();
    let attention = Arc::new(
        game.cognition
            .action_attention(&prepared.context.fields, &offers, choose, prepared.context.coarse_sight_rows()?, budget)
            .map_err(generation_failure)?,
    );
    let remembered_places = choose && prepared.context.offers.iter().any(|offer| {
        offer.remembered_walk && attention.questions.get(&offer.id).is_some()
    });
    if require_review_choices
        && (!remembered_places || !prepared.context.offers.iter().any(|offer| {
            offer.no_intervention && attention.questions.get(&offer.id).is_some()
        }))
    {
        return Ok(None);
    }
    if attention
        .questions
        .as_object()
        .is_some_and(serde_json::Map::is_empty)
    {
        return Ok(None);
    }
    let judgment = provider::Judgment {
        state: provider::JudgmentState::Structured(&attention.state),
        questions: &attention.questions,
    };
    let request = decision
        .judgment_request(
            dispatch,
            budget,
            &work.cancellation,
            work.deadline(),
            &id,
            judgment,
        )
        .await?;
    let parser = budget.clone();
    let retain_invalid =
        fallback.is_some_and(|route| route.permits(escalation::Reason::InvalidOutput));
    let unavailable_context = fallback
        .filter(|route| route.permits(escalation::Reason::RouteUnavailable))
        .map(|_| Arc::clone(&attention));
    let assessed = dispatch
        .submit(
            side(
                work,
                decision,
                ceiling,
                id,
                request,
                InferenceClass::Jev,
                "action-attention",
                1,
                prepared.route.as_str(),
                prepared.through,
            )?,
            CallAuthority {
                lab_fields: work.lab_fields.clone(),
                hold_time: work.hold_time.clone(),
                source: prepared.ticket.clone(),
                speaker: work.permit.clone(),
                discovery: work.discovery(),
                stage_capture: None,
                remembered_places,
            },
            work.cancellation.clone(),
            decode_provider_bound(decision.billing(), true, budget.clone(), move |output| {
                match provider::decode_judgment(output, &attention.questions, &parser) {
                    Ok(rated) => Ok(Some(ActionAttention::Rated(rated, attention))),
                    // Only a received judgment envelope can report a bad offered answer.
                    // The spending owner still checks that the earlier execution ended.
                    Err(RenderError::InvalidResponse) if retain_invalid => Ok(Some(
                        ActionAttention::Recovery(escalation::Reason::InvalidOutput, attention),
                    )),
                    Err(error) => Err(generation_failure(error)),
                }
            }),
        )
        .await;
    match (assessed, unavailable_context) {
        (Err(error), Some(context))
            if matches!(error.cause().1, CallFailure::ProviderInputLimit) =>
        {
            Ok(Some(ActionAttention::Recovery(
                escalation::Reason::RouteUnavailable,
                context,
            )))
        }
        (outcome, _) => outcome,
    }
}

fn ensure_running(work: &Work) -> Result<(), CallFailure> {
    if work.lab_fields.as_ref().is_some_and(|fields| !fields.current()) {
        return Err(CallFailure::Stale("lab-context-replaced"));
    }
    if *work.cancellation.borrow() {
        return Err(CallFailure::Cancelled);
    }
    if Instant::now() >= work.deadline() {
        return Err(CallFailure::Stale("decision-deadline"));
    }
    Ok(())
}

fn side(
    work: &Work,
    model: &Model,
    ceiling: u64,
    id: String,
    request: crate::provider_transport::PreparedProviderRequest,
    provider: InferenceClass,
    stage: &'static str,
    level: i32,
    context: &str,
    evidence_cut: u64,
) -> Result<PreparedCall, CallFailure> {
    ensure_running(work)?;
    Ok(PreparedCall {
        request,
        allowance: AttemptRequest {
            id,
            actor: work.actor.clone(),
            job: work.job.job.id.clone(),
            provider,
            category: "level",
            stage,
            level: Some(level),
            background: work.permit.is_none(),
            amount: model.amount_micro_usd,
            ceiling,
        },
        requested_model: model.requested.clone(),
        context_digest: sha256_hex(context.as_bytes()),
        macrofold_billing_mode: model.billing().map(|binding| binding.mode.as_str()),
        deadline: work.deadline(),
        evidence_cut,
        preview: None,
    })
}

fn direct_output(
    value: &Value,
    schema: &BoundSchema,
    budget: &ByteBudget,
) -> Result<provider::GenerationOutput, CallFailure> {
    let text = openai_generation_text(value, budget)?;
    provider::generation_output(&text.text, schema, budget).map_err(generation_failure)
}

fn response_capacity(error: CapacityError) -> CallFailure {
    CallFailure::World(RuntimeError::from(error).into())
}

fn generation_failure(error: RenderError) -> CallFailure {
    match error {
        RenderError::Capacity => CallFailure::DecisionCapacity,
        RenderError::ContextLimit => CallFailure::ContextLimit,
        _ => CallFailure::Invalid,
    }
}

fn effects(
    value: SqlCell,
    mut custody: openlegend_simulation::host::ByteReservation,
    frame: &prepare::ReceivedFrame,
    voices: &crate::player_http::voices::Host,
    job: &str,
) -> Result<super::apply::Draft, CallFailure> {
    let SqlCell::Object(mut response) = value else {
        return Err(CallFailure::Invalid);
    };
    let Some(SqlCell::Array(operations)) = response.get_mut("operations") else {
        return Err(CallFailure::Invalid);
    };
    let mut performances = Vec::new();
    for operation in operations {
        let SqlCell::Object(fields) = operation else {
            return Err(CallFailure::Invalid);
        };
        if fields.get("appraise").is_some_and(SqlCell::is_null) {
            fields.shift_remove("appraise");
        }
        // The raw field has passed schema validation. Only the words
        // enter simulation, so all projections share one quotation.
        if let [Some(SqlCell::Object(talk)), Some(local)] =
            fields.get_disjoint_mut(["talk", "localId"])
        {
            // Do not persist a copied cue as a name claim. The listener
            // can learn only an introduction present in the spoken words.
            if let Some(name) = talk.get_mut("selfIntroduction")
                && name.as_text().is_some_and(|s| super::performance::has_brackets(s.into()))
            {
                *name = SqlCell::Null;
            }
            let text = talk.get_mut("text").ok_or(CallFailure::Invalid)?;
            let line = text.as_text().ok_or(CallFailure::Invalid)?;
            if let Some(words) = super::performance::spoken_words(line.into()) {
                if let (Some(local), Some(script), Some(plain)) =
                    (local.as_str(), line.as_unicode(), words.as_unicode())
                {
                    performances.extend(voices.performance(job, local, script, plain));
                }
                *text = words.into();
            }
        }
        let Some(SqlCell::Object(act)) = fields.get_mut("act") else {
            continue;
        };
        let Some(SqlCell::Object(arguments)) = act.get_mut("invocation") else {
            continue;
        };
        let Some(original) = arguments.get("frame") else {
            continue;
        };
        if original.as_str() != Some("received") {
            continue;
        }
        if arguments.get("family").and_then(SqlCell::as_str) != Some("move") {
            return Err(CallFailure::Invalid);
        }
        let right = arguments
            .get("x")
            .and_then(SqlCell::as_f64)
            .ok_or(CallFailure::Invalid)?;
        let forward = arguments
            .get("z")
            .and_then(SqlCell::as_f64)
            .ok_or(CallFailure::Invalid)?;
        let x = frame.x - frame.heading.cos() * right + frame.heading.sin() * forward;
        let z = frame.z + frame.heading.sin() * right + frame.heading.cos() * forward;
        let coordinate = |value| {
            serde_json::Number::from_f64(value)
                .map(SqlCell::Number)
                .ok_or(CallFailure::Invalid)
        };
        *arguments.get_mut("x").expect("received x was read") = coordinate(x)?;
        *arguments.get_mut("z").expect("received z was read") = coordinate(z)?;
        *arguments.get_mut("frame").expect("received frame was read") = "world".into();
        if let Some(value) = arguments
            .get_mut("surfaceId")
            .filter(|value| value.is_null())
            && let Some(surface) = &frame.support
        {
            custody
                .resize(
                    custody
                        .bytes()
                        .checked_add(surface.len())
                        .ok_or_else(|| response_capacity(CapacityError))?,
                )
                .map_err(response_capacity)?;
            *value = surface.as_str().into();
        }
        // The replacement for the longer "received" tag uses its existing
        // allowance. New coordinate values own no additional text backing.
    }
    let draft = RuntimeNpcOperations::new(SqlCell::Object(response), custody)
        .map_err(|error| CallFailure::World(error.into()))?;
    Ok((draft, performances))
}
