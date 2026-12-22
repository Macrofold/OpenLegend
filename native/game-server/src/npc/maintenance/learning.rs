//! Learning evaluates recorded activity from one resident's own acquisition.
//! The exact guarded batch owns both the before-send attempt and any result.

use super::super::{Director, USEFUL_LIFETIME};
use crate::{
    decision_dispatch::{CallFailure, PreparedCall, ProviderDisclosure, decode_provider_bound},
    decision_render::provider::{self, Judgment, JudgmentState},
    store::{AttemptRequest, InferenceClass, StoreError},
    world::{ApplicationStart, NpcDisclosure, NpcDisclosureTurn, SourceEditKind, WorldError},
};
use openlegend_simulation::{
    activity::LearningJudgment,
    encoding::hex_bytes,
    host::ByteReservation,
    runtime::{RuntimeActivityLearning, RuntimeDirectOutput, RuntimeError, RuntimeMaintenanceRead},
    text::JsText,
};
use openlegend_world_host::pool::HostError;
use serde::Deserialize;
use serde_json::{Map, Value, json};
use std::{
    mem::size_of,
    sync::{Arc, OnceLock},
};
use tokio::{
    sync::{OwnedMutexGuard, watch},
    time::Instant,
};

#[derive(Deserialize)]
struct PromptCopy {
    syntax: String,
    question: String,
    criteria: Value,
}

struct JudgmentQuestions {
    values: Value,
    _custody: ByteReservation,
}

struct LearningDisclosure {
    director: Arc<Director>,
    read: Arc<RuntimeActivityLearning>,
    admission: Arc<RuntimeMaintenanceRead>,
    stopped: watch::Receiver<bool>,
    deadline: Instant,
}

impl ProviderDisclosure for Arc<LearningDisclosure> {
    async fn grant_for_send(&self) -> Result<Option<OwnedMutexGuard<()>>, CallFailure> {
        self.record_attempt()
            .await
            .map_err(CallFailure::World)?;
        Ok(None)
    }

    fn start(
        &self,
        turn: NpcDisclosureTurn<'_>,
        stopped: &watch::Receiver<bool>,
        start: &mut dyn FnMut(),
    ) -> Result<(), CallFailure> {
        if *stopped.borrow() {
            return Err(CallFailure::Cancelled);
        }
        match turn
            .disclose_activity_learning(&self.read, &self.admission, start)
            .map_err(CallFailure::World)?
        {
            Ok(()) => Ok(()),
            Err(NpcDisclosure::Busy) => {
                Err(CallFailure::Stale("activity-learning-publication-busy"))
            }
            Err(NpcDisclosure::Refused(reason)) => Err(CallFailure::Stale(reason)),
        }
    }
}

impl LearningDisclosure {
    /// The exact source-attempt marker has to be durable before provider POST.
    /// A durable spending reservation alone cannot prevent another assessment.
    async fn record_attempt(&self) -> Result<(), WorldError> {
        self.publish(Vec::new(), true).await
    }

    async fn publish(
        &self,
        judgments: Vec<LearningJudgment>,
        dispatched: bool,
    ) -> Result<(), WorldError> {
        let check = |stop: &watch::Receiver<bool>, deadline| {
            if *stop.borrow() || Instant::now() >= deadline {
                return Err(WorldError::Host(HostError::Cancelled));
            }
            Ok(())
        };
        check(&self.stopped, self.deadline)?;
        let game = &self.director.game;
        let saves = &self.director.saves;
        let read = self.read.clone();
        let admission = self.admission.clone();
        let provider = game.clone();
        let stage = saves.clone();
        let publish = saves.clone();
        let stopped = self.stopped.clone();
        let before = stopped.clone();
        let deadline = self.deadline;
        let judgment_storage = game
            .host
            .budget()
            .reserve(judgments.capacity() * size_of::<LearningJudgment>())
            .map_err(RuntimeError::from)?;
        let probe = std::env::var("OL_LEARNING_PROBE").ok();
        let prior = openlegend_simulation::runtime::AE_MANIFEST_COUNT.load(std::sync::atomic::Ordering::Relaxed);
        let start = std::time::Instant::now();
        let accepted = {
            let _resolution = game.world.begin_source_edit(self.read.actor_id()?, SourceEditKind::Maintenance)?;
            let _ordinary = saves.enter_ordinary().await;
            saves.check_admission(Instant::now())?;
            game.world.execute_and_publish(
                #[cfg(feature = "profile-campaign")]
                openlegend_simulation::profile::sites::TURN_NPC,
                move |world| {
                    check(&before, deadline)?;
                    let _judgment_storage = judgment_storage;
                    Ok(ApplicationStart::Candidate(world.begin_activity_learning_direct(
                        &read, judgments, dispatched, &admission,
                    )?))
                },
                move |question| {
                    let provider = provider.clone();
                    async move { provider.answer_operation(question).await }
                },
                move |output, _| {
                    let RuntimeDirectOutput::Prepared(product) = output else {
                        return Err(RuntimeError::application_refused(StoreError::InvalidRecord));
                    };
                    if !product.outcome().ok {
                        return Err(RuntimeError::application_refused(StoreError::StaleCut));
                    }
                    stage.stage(&product, None)
                },
                move |fence, key, _| {
                    check(&stopped, deadline)?;
                    Ok(fence.settle(key, true)?)
                },
                move |accepted| publish.accept(accepted),
            ).await?.ok_or(StoreError::StaleCut)?
        };
        if probe.as_deref() == Some(self.read.actor_id()?) {
            let delta = openlegend_simulation::runtime::AE_MANIFEST_COUNT.load(std::sync::atomic::Ordering::Relaxed) - prior;
            eprintln!("AE_PUBLISH {}", json!([start.elapsed().as_nanos() as u64, delta, dispatched]));
        }
        // The maintenance task keeps its existing owner through settlement.
        // Only the fixed-cut waiter remains while storage catches up.
        let cut = accepted.through_cut();
        if dispatched {
            saves.cover_evidence(cut, deadline).await
        } else {
            saves.settle_maintenance_cut(cut).await
        }
    }
}

pub(super) async fn run(
    director: Arc<Director>,
    actor: String,
    stopped: watch::Receiver<bool>,
) -> Result<(), CallFailure> {
    let game = &director.game;
    let target = actor.clone();
    let admission = game
        .world
        .capture(move |world| world.read_maintenance_direct(target))
        .await
        .map_err(CallFailure::World)?;
    // Temporary paired experiment. Only the scheduled owner publishes.
    if std::env::var("OL_LEARNING_PROBE").as_deref() == Ok(actor.as_str()) {
        let mut samples = Vec::new();
        let count = || openlegend_simulation::runtime::AE_MANIFEST_COUNT.load(std::sync::atomic::Ordering::Relaxed);
        for _ in 0..35 {
            let prior = count();
            let start = std::time::Instant::now();
            let sample = game.world.capture_activity_learning(game.clone(), actor.clone())
                .await.map_err(CallFailure::World)?;
            let elapsed = start.elapsed().as_nanos() as u64;
            let packet = sample.packet(game.host.budget()).map_err(|e| CallFailure::World(WorldError::Simulation(e)))?;
            let value: Value = serde_json::from_slice(packet.bytes()).unwrap();
            samples.push(json!([elapsed, count()-prior, value["visited"], value["candidates"].as_array().unwrap().len(),
                openlegend_simulation::encoding::content_label(std::str::from_utf8(packet.bytes()).unwrap())]));
        }
        eprintln!("AE_CAPTURE {}", json!(samples));
    }
    let read = game
        .world
        .capture_activity_learning(game.clone(), actor.clone())
        .await
        .map_err(CallFailure::World)?;
    let ticket_error = |error| CallFailure::World(WorldError::Simulation(error));
    if read.capacity_blocked().map_err(ticket_error)? {
        return Ok(());
    }
    let evidence_cut = read.accepted_cut().map_err(ticket_error)?;
    let read = Arc::new(read);
    let known_source = read.clone();
    let (known, _known_storage) = game
        .world
        .capture(move |world| world.activity_learning_known(&known_source))
        .await
        .map_err(CallFailure::World)?;
    let deadline = Instant::now() + USEFUL_LIFETIME;
    let publication = Arc::new(LearningDisclosure {
        director: director.clone(),
        read: read.clone(),
        admission: Arc::new(admission),
        stopped: stopped.clone(),
        deadline,
    });
    let budget = game.host.budget();
    let _judgments = budget
        .reserve(known.len() * size_of::<LearningJudgment>())
        .map_err(|_| CallFailure::Admission)?;
    let mut judgments = known
        .iter()
        .map(|known| {
            if *known {
                LearningJudgment::Retain
            } else {
                LearningJudgment::Uncertain
            }
        })
        .collect::<Vec<_>>();
    if known.iter().any(|known| !known) {
        let Some(models) = &director.models else {
            return Ok(());
        };
        let model = &models.routes.judgment;
        let ceiling = models.background_ceiling();
        if ceiling < model.amount_micro_usd {
            return Ok(());
        }
        static COPY: OnceLock<PromptCopy> = OnceLock::new();
        let copy = COPY.get_or_init(|| {
            serde_json::from_str(include_str!(
                "../../../../../packages/domain/src/activity-learning-copy.json"
            ))
            .expect("checked activity learning copy")
        });
        let mut offers = read.offered().map_err(ticket_error)?;
        let bytes = offers
            .try_fold(1024usize, |bytes, (_, description)| {
                bytes
                    .checked_add(2048)?
                    .checked_add(description.storage_bytes().checked_mul(8)?)
            })
            .ok_or(CallFailure::Admission)?;
        let custody = budget.reserve(bytes).map_err(|_| CallFailure::Admission)?;
        let mut state: Vec<_> = copy.syntax.encode_utf16().collect();
        let mut questions = Map::new();
        for (index, (_, description)) in read.offered().map_err(ticket_error)?.enumerate() {
            state.extend(format!("\nMethod {}: ", index + 1).encode_utf16());
            state.extend(description.units());
            if !known[index] {
                questions.insert(
                    format!("learn{index}"),
                    json!({
                        "type": "choice",
                        "instructions": copy.question.replace("{number}", &(index + 1).to_string()),
                        "criteria": copy.criteria,
                    }),
                );
            }
        }
        let listed = Arc::new(JudgmentQuestions {
            values: Value::Object(questions),
            _custody: custody,
        });
        let job = format!("activity-learning:{}", uuid::Uuid::new_v4());
        let state = JsText::from_units(state);
        let request_id = format!("{job}:activity-learning");
        let request = model
            .judgment_request(
                &director.dispatch,
                budget,
                &stopped,
                deadline,
                &request_id,
                Judgment {
                    state: JudgmentState::ExactPrompt(&state),
                    questions: &listed.values,
                },
            )
            .await?;
        let context_digest = hex_bytes(&request.digest);
        drop(state);
        let parser = budget.clone();
        let billing = model.billing();
        let result = director
            .dispatch
            .submit(
                PreparedCall {
                    request,
                    allowance: AttemptRequest {
                        id: request_id,
                        actor,
                        job,
                        provider: InferenceClass::Jev,
                        category: "judgment",
                        stage: "activity-learning",
                        level: None,
                        background: true,
                        amount: model.amount_micro_usd,
                        ceiling,
                    },
                    requested_model: model.requested.clone(),
                    context_digest,
                    macrofold_billing_mode: billing.map(|binding| binding.mode.as_str()),
                    deadline,
                    evidence_cut,
                    preview: None,
                },
                publication.clone(),
                stopped,
                decode_provider_bound(billing, true, budget.clone(), move |result| {
                    provider::decode_optional_attention(result, &listed.values, &parser)
                        .map_err(|_| CallFailure::Invalid)
                }),
            )
            .await?;
        for (index, judgment) in judgments
            .iter_mut()
            .enumerate()
            .filter(|(index, _)| !known[*index])
        {
            *judgment = match result.choice(&format!("learn{index}")) {
                Some("retain") => LearningJudgment::Retain,
                Some("decline") => LearningJudgment::Decline,
                _ => LearningJudgment::Uncertain,
            };
        }
    }
    publication
        .publish(judgments, false)
        .await
        .map_err(CallFailure::World)
}
