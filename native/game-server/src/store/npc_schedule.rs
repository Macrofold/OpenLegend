//! The ordinary NPC cursor uses the current Source integration key and job
//! index. One PostgreSQL transaction records an admitted job and consumes its
//! exact predecessor. A restart never resubmits an already recorded attempt.

use super::{
    AdmittedJob, CommitError, Store, StoreError, StoreResult, durable_head, read::admitted_query, sql_ordinal,
};
use openlegend_simulation::{
    encoding::{json_record, json_tree_allocation_bound},
    experience::PersonalSourceRef,
    host::ByteReservation,
    runtime::{MAX_SCHEDULE_GOAL_REVIEWS, ScheduleGoalReview, ScheduleReviewMarks},
};
use serde::{Deserialize, Serialize};
use std::{borrow::Cow, collections::{BTreeMap, BTreeSet}, sync::Arc};
#[cfg(feature = "profile-campaign")]
use crate::profile::reaction;

#[cfg(feature = "profile-campaign")]
struct SqlWork(u64);

#[cfg(feature = "profile-campaign")]
impl SqlWork {
    fn entered(operation: u64) -> Self {
        reaction::mark("npc_sql_work_entry", || [("sql", operation)]);
        Self(operation)
    }
}

#[cfg(feature = "profile-campaign")]
impl Drop for SqlWork {
    fn drop(&mut self) {
        reaction::mark("npc_sql_work_exit", || [("sql", self.0)]);
    }
}

#[derive(Default, Clone, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ThoughtCursor {
    pub(crate) fingerprint: Option<String>,
    pub(crate) semantic_revision: Option<String>,
    pub(crate) at: i64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) watermark: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) attempted_opportunity: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) attempted_job_id: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) attempted_route: Option<(String, Option<u64>, u64)>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) review_key: Option<String>,
    #[serde(skip)]
    pub(crate) reviewed_goals: HandledGoalReviews,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) skipped_opportunity: Option<String>,
}

#[derive(Default, Clone, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct HandledGoalReviews {
    pub(crate) timed: BTreeMap<String, f64>,
    pub(crate) observed: BTreeMap<String, String>,
    #[serde(default)]
    pub(crate) unsubmitted: ScheduleReviewMarks,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) last_unsubmitted: Option<ReviewContext>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) pending: Option<PendingReviews>,
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct PendingReviews {
    pub(crate) job_id: String,
    pub(crate) occurrences: Vec<ScheduleGoalReview>,
    pub(crate) context: ReviewContext,
}

#[derive(Clone, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ReviewContext {
    pub(crate) fingerprint: String,
    pub(crate) evidence_through: u64,
}

impl HandledGoalReviews {
    fn empty(&self) -> bool {
        self.timed.is_empty() && self.observed.is_empty()
            && self.unsubmitted.timed.is_empty() && self.unsubmitted.observed.is_empty()
            && self.pending.is_none()
    }

    fn valid(&self) -> bool {
        use openlegend_simulation::{identity::MAX_SAFE_INTEGER, values::is_safe_record_id};
        let context_is_valid = |context: &ReviewContext| {
            is_safe_record_id(&context.fingerprint) && context.evidence_through <= MAX_SAFE_INTEGER
        };
        self.timed.iter().chain(&self.unsubmitted.timed).all(|(id, at)| is_safe_record_id(id) && at.is_finite())
            && self.observed.iter().chain(&self.unsubmitted.observed).all(|(id, key)| is_safe_record_id(id) && is_safe_record_id(key))
            && self.last_unsubmitted.as_ref().is_none_or(context_is_valid)
            && self.pending.as_ref().is_none_or(|pending| {
                is_safe_record_id(&pending.job_id)
                    && !pending.occurrences.is_empty()
                    && pending.occurrences.len() <= MAX_SCHEDULE_GOAL_REVIEWS
                    && pending.occurrences.iter().all(|review| {
                        is_safe_record_id(&review.id) && review.at.is_finite()
                            && review.key.as_deref().is_none_or(is_safe_record_id)
                    })
                    && context_is_valid(&pending.context)
            })
    }

    fn resolve_pending(&mut self, may_have_reached_route: bool) -> bool {
        let Some(pending) = self.pending.take() else {
            return false;
        };
        let (timed, observed, prior_timed, prior_observed) = if may_have_reached_route {
            (&mut self.timed, &mut self.observed, &mut self.unsubmitted.timed, &mut self.unsubmitted.observed)
        } else {
            (&mut self.unsubmitted.timed, &mut self.unsubmitted.observed, &mut self.timed, &mut self.observed)
        };
        for review in pending.occurrences {
            if let Some(occurrence) = review.key {
                if !may_have_reached_route && prior_observed.get(&review.id) == Some(&occurrence) {
                    continue;
                }
                prior_observed.remove(&review.id);
                observed.insert(review.id, occurrence);
            } else {
                let handled = if may_have_reached_route {
                    timed.get(&review.id)
                } else {
                    prior_timed.get(&review.id)
                };
                if ScheduleGoalReview::timed_handled(review.at, review.thought, handled.copied()) {
                    continue;
                }
                // An unsubmitted occurrence must leave earlier handled times intact.
                if may_have_reached_route {
                    prior_timed.remove(&review.id);
                }
                timed.insert(review.id, review.at);
            }
        }
        if !may_have_reached_route {
            self.last_unsubmitted = Some(pending.context);
        }
        true
    }
}



pub(crate) struct ThoughtRead {
    pub(crate) cursor: ThoughtCursor,
    pub(crate) speech: BTreeSet<String>,
    pub(crate) reconciled_reviews: bool,
    expected: Option<String>,
    physical_life: i64,
    _custody: ByteReservation,
}

fn key(world: &str, actor: &str) -> String {
    format!("integration:semantic-schedule:{world}:{actor}")
}

impl Store {
    /// A durable intent without a reply is an uncertain paid attempt. Only
    /// a definitely unsubmitted reservation can be made available again.
    pub(crate) async fn discovery_spent(&self, job: String) -> StoreResult<bool> {
        self.read_operational(move |tx| Box::pin(async move {
            let row = tx.query_one("SELECT coalesce(bool_or(CASE WHEN a.receipt IS NULL THEN l.dispatch_intent ELSE coalesce((a.receipt::jsonb->>'transportStarted')::bool,false) OR coalesce((a.receipt::jsonb->>'dispatched')::bool,false) OR coalesce((a.receipt::jsonb->>'completionUncertain')::bool,false) END),false) FROM cognition_attempt_links l JOIN attempts a ON a.id=l.attempt_id WHERE l.root_job_id=$1", &[&job]).await?;
            Ok(row.try_get(0)?)
        })).await
    }

    /// Read the chosen actor's durable cursor for selecting the native trigger.
    /// The detached result retains the exact predecessor for the joined write.
    pub(crate) async fn thought_read(
        &self,
        world: String,
        generation: String,
        actor: String,
        physical_life: Option<u64>,
    ) -> StoreResult<ThoughtRead> {
        let physical_life = sql_ordinal(physical_life.unwrap_or(0))?;
        let budget = self.budget.clone();
        #[cfg(feature = "profile-campaign")]
        let trace = reaction::operation_id();
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_read_queued", || [
            ("sql", trace),
            ("generation", reaction::opaque(generation.as_str())),
            ("actor", reaction::opaque(actor.as_str())),
            ("life", physical_life as u64),
        ]);
        let result = self.read_operational(move |tx| {
            Box::pin(async move {
                #[cfg(feature = "profile-campaign")]
                let _sql = SqlWork::entered(trace);
                let head = durable_head(tx).await?.ok_or(StoreError::StaleCut)?;
                if head.world_id != world || head.generation != generation {
                    return Err(StoreError::StaleCut);
                }
                let schedule = key(&world, &actor);
                // The actor's previous slot has ended. Inspect only that job's
                // main route, since optional recall can dispatch before the cue
                // reaches a decision. A crash after dispatch intent is uncertain.
                let (_transfer, rows) = admitted_query(
                    tx,
                    "SELECT (SELECT value FROM meta WHERE key=$1),
                            r.payload,
                            coalesce(CASE WHEN a.receipt IS NULL THEN l.dispatch_intent
                                ELSE coalesce((a.receipt::json->>'transportStarted')::bool, false)
                                  OR coalesce((a.receipt::json->>'dispatched')::bool, false)
                                  OR coalesce((a.receipt::json->>'completionUncertain')::bool, false)
                                END, false)
                       FROM (SELECT true) anchor
                       LEFT JOIN npc_goal_reviews r ON r.world_id=$2 AND r.actor_id=$3 AND r.physical_life=$4
                       LEFT JOIN cognition_attempt_links l
                         ON l.attempt_id=(r.payload::json#>>'{pending,jobId}') || ':attempt:0:route'
                        AND l.root_job_id=r.payload::json#>>'{pending,jobId}' AND l.stage='route'
                       LEFT JOIN attempts a ON a.id=l.attempt_id",
                    &[&schedule, &world, &actor, &physical_life],
                    &budget,
                )
                .await?;
                let row = rows.first().ok_or(StoreError::InvalidRecord)?;
                let raw: Option<&str> = row.try_get(0)?;
                let reviews: Option<&str> = row.try_get(1)?;
                let bytes = [raw, reviews].into_iter().flatten().try_fold(2048usize, |bytes, value| {
                    bytes.checked_add(json_tree_allocation_bound(value)?)?.checked_add(value.len())
                }).ok_or(StoreError::Capacity)?;
                let custody = budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
                let mut cursor: ThoughtCursor = raw
                    .map(|value| serde_json::from_str(value).map_err(|_| StoreError::InvalidRecord))
                    .transpose()?
                    .unwrap_or_default();
                if let Some(reviews) = reviews {
                    cursor.reviewed_goals = serde_json::from_str(reviews).map_err(|_| StoreError::InvalidRecord)?;
                    if !cursor.reviewed_goals.valid() {
                        return Err(StoreError::InvalidRecord);
                    }
                }
                let reconciled_reviews = cursor.reviewed_goals.resolve_pending(row.try_get(2)?);
                Ok(ThoughtRead {
                    cursor,
                    speech: BTreeSet::new(),
                    reconciled_reviews,
                    expected: raw.map(str::to_owned),
                    physical_life,
                    _custody: custody,
                })
            })
        })
        .await;
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_read_return", || [("sql", trace), ("ok", result.is_ok() as u64)]);
        result
    }

    /// Read job ownership only for speech selected by the native trigger.
    /// Check its predecessor and generation in the job snapshot. If either
    /// changed during capture, refuse and let a later wake rebuild the trigger.
    pub(crate) async fn thought_speech(
        &self,
        world: String,
        generation: String,
        actor: String,
        mut prior: ThoughtRead,
        event_ids: Vec<String>,
    ) -> StoreResult<ThoughtRead> {
        let lab = self.scenario_namespace.get().is_some();
        let budget = self.budget.clone();
        let bytes = event_ids
            .iter()
            .try_fold(prior._custody.bytes(), |sum, id| {
                sum.checked_add(256)?.checked_add(id.len())
            })
            .ok_or(StoreError::Capacity)?;
        prior
            ._custody
            .resize(bytes)
            .map_err(|_| StoreError::Capacity)?;
        #[cfg(feature = "profile-campaign")]
        let trace = reaction::operation_id();
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_speech_queued", || [
            ("sql", trace),
            ("generation", reaction::opaque(generation.as_str())),
            ("actor", reaction::opaque(actor.as_str())),
            ("life", prior.physical_life as u64),
            ("sources", event_ids.len() as u64),
        ]);
        let result = self.read_operational(move |tx| {
            Box::pin(async move {
                #[cfg(feature = "profile-campaign")]
                let _sql = SqlWork::entered(trace);
                let head = durable_head(tx).await?.ok_or(StoreError::StaleCut)?;
                if head.world_id != world || head.generation != generation {
                    return Err(StoreError::StaleCut);
                }
                let schedule = key(&world, &actor);
                let same: bool = tx
                    .query_one(
                        "SELECT (SELECT value FROM meta WHERE key=$1) IS NOT DISTINCT FROM $2",
                        &[&schedule, &prior.expected],
                    )
                    .await?
                    .try_get(0)?;
                if !same {
                    return Err(StoreError::StaleCut);
                }

                // The current job index owns the original speech regardless
                // of whether the provider ever ran or the reply later failed.
                // Do not parse player prose as PostgreSQL JSONB. Canonical
                // job bodies can contain independently encoded UTF-16 text.
                let encoded = event_ids
                    .iter()
                    .map(json_record)
                    .collect::<Result<Vec<_>, _>>()
                    .map_err(|_| StoreError::InvalidRecord)?;
                let (_job_transfer, rows) = admitted_query(
                    tx,
                    "SELECT DISTINCT ON (selection #>> '{playerSpeechEventId}') payload FROM jobs \
                     WHERE selection #>> '{kind}'='chat' AND selection #>> '{playerSpeechEventId}'=ANY($1) \
                     ORDER BY selection #>> '{playerSpeechEventId}',created_at DESC,id DESC",
                    &[&encoded],
                    &budget,
                )
                .await?;
                #[derive(Deserialize)]
                #[serde(rename_all="camelCase")]
                struct SpeechOwner<'a> {
                    #[serde(borrow)]
                    request: SpeechRecipient<'a>,
                    #[serde(borrow)]
                    player_speech_event_id: Cow<'a, str>,
                }
                #[derive(Deserialize)]
                #[serde(rename_all="camelCase")]
                struct SpeechRecipient<'a> {
                    #[serde(borrow)]
                    npc_id: Cow<'a, str>,
                }
                for row in rows {
                    let owner: SpeechOwner<'_> = serde_json::from_str(row.try_get(0)?)
                        .map_err(|_| StoreError::InvalidRecord)?;
                    if owner.request.npc_id == actor
                        && event_ids.iter().any(|id| id == owner.player_speech_event_id.as_ref())
                    {
                        prior.speech.insert(owner.player_speech_event_id.into_owned());
                    }
                }
                if lab {
                    // An operator-authored reply belongs to the actual NPC and event.
                    // The ordinary player speech path retains its original index.
                    let actor_key = json_record(&actor).map_err(|_| StoreError::InvalidRecord)?;
                    let (_transfer, rows) = admitted_query(tx,
                        "SELECT DISTINCT selection->>'authoredSpeechEvent' FROM jobs
                         WHERE selection ? 'authoredSpeechEvent' AND selection->>'npcId'=$1
                         AND selection->>'authoredSpeechEvent'=ANY($2)",
                        &[&actor_key, &event_ids], &budget).await?;
                    for row in rows { prior.speech.insert(row.try_get(0)?); }
                }
                Ok(prior)
            })
        })
        .await;
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_speech_return", || [("sql", trace), ("ok", result.is_ok() as u64)]);
        result
    }

    /// Publish the same native opportunity at most once. The previous
    /// durable cursor remains recoverable if either insertion fails.
    pub(crate) async fn accept_thought(
        self: &Arc<Self>,
        world: String,
        generation: String,
        actor: String,
        prior: ThoughtRead,
        cursor: ThoughtCursor,
        job: Option<Arc<AdmittedJob>>,
        reflection_cue: Option<PersonalSourceRef>,
    ) -> Result<(), CommitError> {
        let store = self.clone();
        #[cfg(feature = "profile-campaign")]
        let trace = reaction::operation_id();
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_register_queued", || [
            ("sql", trace),
            ("generation", reaction::opaque(generation.as_str())),
            ("actor", reaction::opaque(actor.as_str())),
            ("life", prior.physical_life as u64),
            ("job", job.as_ref().map_or(0, |job| reaction::opaque(job.job.id.as_str()))),
        ]);
        let result = self.operational(move |tx|Box::pin(async move {
            #[cfg(feature = "profile-campaign")]
            let _sql = SqlWork::entered(trace);
            let head=durable_head(tx).await?.ok_or(StoreError::StaleCut)?;
            if head.world_id!=world || head.generation!=generation {return Err(StoreError::StaleCut);}
            let key=key(&world,&actor);
            let prior_present=prior.expected.is_some();
            let match_previous=tx.query_opt("SELECT value = $2 FROM meta WHERE key=$1 FOR UPDATE",&[&key,&prior.expected]).await?;
            let same=match_previous.as_ref().map(|row|row.try_get::<_,Option<bool>>(0)).transpose()?.flatten();
            if (prior_present && same!=Some(true)) || (!prior_present && match_previous.is_some()) {return Err(StoreError::StaleCut);}
            let value=json_record(&cursor).map_err(|_|StoreError::InvalidRecord)?;
            tx.execute("INSERT INTO meta(key,value) VALUES($1,$2) ON CONFLICT(key) DO UPDATE SET value=excluded.value WHERE meta.value IS DISTINCT FROM excluded.value",&[&key,&value]).await?;
            // Keep only gameplay's handled occurrences in the rewindable cut. The job,
            // charge and speech cursor remain in their existing operational owners.
            if prior.reconciled_reviews || cursor.reviewed_goals != prior.cursor.reviewed_goals {
                if cursor.reviewed_goals.empty() {
                    tx.execute("DELETE FROM npc_goal_reviews WHERE world_id=$1 AND actor_id=$2", &[&world, &actor]).await?;
                } else {
                    let reviews=json_record(&cursor.reviewed_goals).map_err(|_|StoreError::InvalidRecord)?;
                    tx.execute(
                        "INSERT INTO npc_goal_reviews(world_id,actor_id,physical_life,payload) VALUES($1,$2,$3,$4)
                         ON CONFLICT(world_id,actor_id) DO UPDATE SET physical_life=excluded.physical_life,payload=excluded.payload",
                        &[&world,&actor,&prior.physical_life,&reviews],
                    ).await?;
                }
            }


            if let Some(job)=job.as_ref() {
                if job.job.request.npc_id!=actor || job.job.kind!="thought" || cursor.attempted_job_id.as_deref()!=Some(job.job.id.as_str()) {return Err(StoreError::InvalidRecord);}
                store.write_conversation_job(tx,job).await?;
            }
            if let Some(cue) = reflection_cue {
                super::reflection::queue_cue(tx, &world, &generation, &actor, cue).await?;
            }
            Ok(())
        })).await;
        #[cfg(feature = "profile-campaign")]
        reaction::mark("thought_register_return", || [
            ("sql", trace),
            ("outcome", match &result {
                Ok(_) => 1,
                Err(CommitError::RolledBack(_)) => 2,
                Err(CommitError::Unknown(_)) => 3,
            }),
        ]);
        result
    }
}
