//! Participant links and the episode change together under the physical
//! candidate journal. Save capture emits only the touched episode and actors.
use super::*;
use crate::host::retained_size::map_storage;
use crate::install::CoachingEpisode;
mod evidence;
pub(crate) use evidence::{observed_practice, own_practice, own_releases, witnessed_practice};

impl PhysicalMutation<'_> {
    pub(crate) fn coaching_participant(
        &mut self,
        id: &str,
        episode: Option<&str>,
    ) -> Result<(), ExecutionError> {
        let entity = self
            .state
            .entities
            .handle(id)
            .ok_or(ExecutionError::MissingActor)?;
        let actor = self
            .state
            .entities
            .resolve(entity)
            .and_then(|e| e.actor.as_ref())
            .ok_or(ExecutionError::MissingActor)?;
        if actor.coaching_episode_id.as_deref() == episode {
            return Ok(());
        }
        let key = UndoKey::CoachingParticipant(entity.slot, entity.generation);
        self.journal.reserve(
            actor
                .coaching_episode_id
                .heap_bytes()
                .ok_or(ExecutionError::Capacity)?
                + episode.map_or(0, str::len)
                + id.len(),
        )?;
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::CoachingParticipant {
                    entity,
                    before: actor.coaching_episode_id.clone(),
                },
            )?;
        }
        self.state
            .entities
            .resolve_mut(entity)
            .and_then(|e| e.actor.as_mut())
            .ok_or(ExecutionError::Invariant)?
            .coaching_episode_id = episode.map(str::to_owned);
        self.journal.change(PhysicalChange::Attribute {
            entity_id: id.to_owned(),
            outward_change: false,
        })
    }
    pub(crate) fn end_coaching(&mut self, id: &str) -> Result<(), ExecutionError> {
        let Some(episode) = self.state.coaching.records.get(id) else {
            return Ok(());
        };
        if !episode.actions.is_empty() {
            let mut closing = episode.clone();
            closing.settlement = Some(crate::install::CoachingSettlement::Interrupted);
            return self.put_coaching(id, Some(closing));
        }
        let ids = [episode.learner_id.clone(), episode.coach_id.clone()];
        for who in ids {
            if self.state.entities.get(&who).and_then(|entity| entity.actor.as_ref())
                .and_then(|actor| actor.coaching_episode_id.as_deref()) == Some(id)
            {
                self.coaching_participant(&who, None)?;
            }
        }
        self.release_work(id)?;
        self.put_coaching(id, None)
    }
    pub(crate) fn finish_coaching_member(
        &mut self,
        actor: &str,
        action: &str,
    ) -> Result<(), ExecutionError> {
        let Some(id) = self
            .state
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref()?.coaching_episode_id.as_ref())
        else {
            return Ok(());
        };
        let Some(l) = self.state.coaching.records.get(id).filter(|l| {
            l.settlement.is_some() && l.actions.get(actor).is_some_and(|a| a == action)
        }) else {
            return Ok(());
        };
        let key = l.id.clone();
        let mut updated = l.clone();
        updated.actions.shift_remove(actor);
        self.put_coaching(&key, Some(updated))?;
        if self
            .state
            .coaching
            .records
            .get(&key)
            .is_some_and(|e| e.actions.is_empty())
        {
            self.end_coaching(&key)?;
        }
        Ok(())
    }
    pub(crate) fn put_coaching(
        &mut self,
        id: &str,
        episode: Option<CoachingEpisode>,
    ) -> Result<(), ExecutionError> {
        let owner = &mut self.state.coaching;
        let entry = owner.records.get_full(id);
        let old = crate::install::CoachingState::row_bytes(id, entry.map(|(_, _, v)| v))
            .ok_or(ExecutionError::Capacity)?;
        let new = crate::install::CoachingState::row_bytes(id, episode.as_ref())
            .ok_or(ExecutionError::Capacity)?;
        let bytes = owner
            .payload_bytes
            .checked_sub(old)
            .and_then(|n| n.checked_add(new))
            .ok_or(ExecutionError::Capacity)?;
        let grows =
            episode.is_some() && entry.is_none() && owner.records.len() == owner.records.capacity();
        let expected = if grows {
            owner
                .records
                .len()
                .checked_add(1)
                .and_then(|v| v.checked_mul(2))
                .and_then(|v| v.checked_add(3))
                .ok_or(ExecutionError::Capacity)?
        } else {
            owner.records.capacity()
        };
        let bound = map_storage::<String, CoachingEpisode>(expected)
            .and_then(|n| n.checked_add(bytes))
            .ok_or(ExecutionError::Capacity)?;
        self.journal.reserve(
            old.checked_add(id.len().checked_mul(3).ok_or(ExecutionError::Capacity)?)
                .and_then(|n| n.checked_add(bound.saturating_sub(owner.backing.bytes())))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let key = UndoKey::CoachingEpisode(id.to_owned());
        if self.journal.first(&key)? {
            self.journal.retain(
                key,
                Undo::CoachingEpisode {
                    id: id.to_owned(),
                    before: entry.map(|(i, _, e)| (i, e.clone())),
                    present: owner.present,
                },
            )?;
        }
        if let Some(value) = episode {
            if grows {
                owner
                    .records
                    .try_reserve(1)
                    .map_err(|_| ExecutionError::Capacity)?;
            }
            owner.records.insert(id.into(), value);
        } else {
            owner.records.shift_remove(id);
        }
        // Make the undo journal see the actual row even if backing allocation fails.
        owner.payload_bytes = bytes;
        owner.settle(
            bytes,
            owner.records.capacity(),
            &self.journal.budget,
            &mut self.journal.reservation,
            false,
        )?;
        owner.present = !owner.records.is_empty();
        Ok(())
    }
}

impl SimulationState {
    /// Starting feedback occupies the chooser's action lane. The partner can
    /// keep working until they make their own choice.
    pub(crate) fn coaching_choice_available(
        &self,
        chooser: &crate::state::Entity,
        partner: &crate::state::Entity,
        profile: &crate::status::PracticeCoaching,
    ) -> Result<bool, ExecutionError> {
        Ok(chooser.id != partner.id
            && chooser.actor.as_ref().is_some_and(|actor| {
                actor.action.is_none() && actor.coaching_episode_id.is_none()
            })
            && self.coaching_party_available(chooser, profile)?
            && self.coaching_party_available(partner, profile)?)
    }

    pub(crate) fn coaching_party_available(
        &self,
        entity: &crate::state::Entity,
        profile: &crate::status::PracticeCoaching,
    ) -> Result<bool, ExecutionError> {
        let installed = &self.installed;
        let Some(actor) = entity.actor.as_ref() else {
            return Ok(false);
        };
        Ok(actor.alive
            && !actor.incapacitated
            && entity.actively_participates()
            && entity.retirement.is_none()
            && entity.supported_position().is_some()
            && (!profile.eligibility.manual_work
                || actor.body.as_ref().is_some_and(|body| {
                    installed
                        .occurrence_rules
                        .value()
                        .response
                        .offers
                        .manual_work_body_plans
                        .contains(&body.plan)
                }))
            && (profile.eligibility.communication != "spoken"
                || crate::worlds::InstalledSpeechAction::allows_speaker(entity))
            && !installed
                .capabilities
                .capability_blocked(Some(entity), "actions")?
            && !installed
                .capabilities
                .capability_blocked(Some(entity), "speech")?)
    }
}

impl CoreMutation<'_> {
    /// Check only this real episode’s participant, installation, and evidence
    /// owners. Revocation and world transitions use the same current cut.
    pub(crate) fn coaching_is_current(&self, l: &CoachingEpisode) -> Result<bool, ExecutionError> {
        let state = &self.state;
        let Some(profile) = state.installed.attributes.get(&l.pin.id)
            .filter(|definition| definition.pin() == &l.pin)
            .and_then(|definition| definition.value().practice.as_ref())
        else { return Ok(false); };
        let Some(coaching) = profile.coaching.as_ref() else { return Ok(false); };
        let Some(learner) = state.physical.entities.get(&l.learner_id) else { return Ok(false); };
        let Some(coach) = state.physical.entities.get(&l.coach_id) else { return Ok(false); };
        let together = l.started_at.is_some();
        for participant in [learner, coach] {
            let id = participant.id.as_str();
            let Some(body) = participant.actor.as_ref() else {
                return Ok(false);
            };
            // Remains can stay present after this person can no longer join.
            if !body.alive
                || participant.physical_life() != l.life(id)
                || !participant.actively_participates()
            {
                return Ok(false);
            }
            if !together && l.initiator_id != id {
                continue;
            }
            if !state.coaching_party_available(participant, coaching)?
                || !l.actions.get(id).is_some_and(|action_id| {
                    body.action.as_ref().is_some_and(|action| {
                        action.id == *action_id && action.coaching_episode_id.as_ref() == Some(&l.id)
                    })
                })
                || state.experience.actor(id).is_none_or(|history| {
                    !evidence::release_evidence_current(
                        &history.privacy,
                        &l.observed.event_id,
                        &l.observed.occurrence_id,
                    ) || (id == l.coach_id
                        && l.observation_event_id.as_deref()
                            .is_none_or(|result| history.privacy.revoked(result)))
                })
            {
                return Ok(false);
            }
            if id == l.coach_id && !body.practice.as_ref().and_then(|p| p.get(&l.pin.id))
                .is_some_and(|progress| progress.rank(profile) == 1)
            {
                return Ok(false);
            }
            if together && !can_identify_seen_body(self, id, l.partner(id).ok_or(ExecutionError::Invariant)?)? {
                return Ok(false);
            }
        }
        if !together {
            return Ok(true);
        }
        Ok(crate::geometry::interaction_reach(
            learner, coach, coaching.communication_range, &self.journal.physical.budget,
        )?.is_some())
    }

    pub(crate) fn reconcile_coaching(&mut self) -> Result<(), ExecutionError> {
        let mut index = 0;
        while let Some((id, l)) = self.state.physical.coaching.records.get_index(index) {
            self.journal
                .meters
                .charge(&[(crate::work::WorkUnit::Tests, 1)])?;
            if l.settlement.is_none() && !self.coaching_is_current(l)? {
                let key = id.clone();
                self.physical().end_coaching(&key)?;
                if !self.state.physical.coaching.records.contains_key(&key) {
                    continue;
                }
            }
            let (_, l) = self
                .state
                .physical
                .coaching
                .records
                .get_index(index)
                .ok_or(ExecutionError::Invariant)?;
            if l.settlement.is_some() {
                let missing = l.actions.iter().find(|(who, action)| {
                    !self
                        .state
                        .physical
                        .entities
                        .get(who.as_str())
                        .and_then(|e| e.actor.as_ref()?.action.as_ref())
                        .is_some_and(|a| a.id == **action)
                });
                if let Some((who, action)) = missing {
                    let who = who.clone();
                    let action = action.clone();
                    self.physical().finish_coaching_member(&who, &action)?;
                    continue;
                }
            }
            index += 1;
        }
        self.physical().prune_empty_coaching()
    }
    /// Save the actual perceived release witnesses with the advancing shot.
    /// Only these witnesses are eligible for a deliberate result sight test.
    pub(crate) fn capture_practice_watch(
        &mut self,
        learner: &str,
        action: &str,
        target: &str,
        attribute: &str,
        occurrence: &str,
        event: &CompletedOccurrence,
    ) -> Result<(), ExecutionError> {
        use crate::projectile::{PracticeWatch, PracticeWitness};
        let original = self.state.occurrences.original(event.event_id())
            .map_err(|_| ExecutionError::Invariant)?;
        let projectile = original.event().data.as_ref().and_then(|d| d.get("projectileId"))
            .and_then(|value| match value {
                crate::reception::EventScalar::Text(text) => text.as_unicode(),
                _ => None,
            })
            .ok_or(ExecutionError::Invariant)?;
        let flight = &self.state.physical.projectiles.flights.get(projectile)
            .ok_or(ExecutionError::Invariant)?.flight;
        if flight.source_id != learner || flight.action_id != action
            || original.event().scope != Some(crate::events::EventScope::External)
            || original.event().actor_id.as_deref() != Some(learner)
        {
            return Err(ExecutionError::Invariant);
        }
        let pin = self.state.installed.attributes.get(attribute)
            .ok_or(ExecutionError::Invariant)?.pin();
        let budget = &self.journal.physical.budget;
        let mut custody = budget.reserve(
            projectile.len() + occurrence.len() + event.event_id().len()
                + pin.heap_bytes().ok_or(ExecutionError::Capacity)?
                + size_of::<PracticeWatch>(),
        )?;
        let mut witnesses = Vec::new();
        for id in original.event().audience.iter().filter(|id| id.as_str() != learner) {
            self.journal.meters.charge(&[(crate::work::WorkUnit::Tests, 1)])?;
            let Some(life) = self.state.physical.entities.get(id).and_then(|body| body.physical_life())
            else { continue; };
            let Some(history) = self.state.experience.actor(id) else { continue; };
            // The original physical audience owns actual sight of this
            // release. The later observed result owns the retained account.
            if !history.privacy.revoked(event.event_id())
                && can_identify_seen_body(self, id, learner)?
                && can_identify_seen_body(self, id, target)?
            {
                custody.resize(custody.bytes() + id.len() + size_of::<PracticeWitness>())?;
                witnesses.try_reserve_exact(1).map_err(|_| ExecutionError::Capacity)?;
                witnesses.push(PracticeWitness { actor_id: id.clone(), life });
            }
        }
        if witnesses.is_empty() { return Ok(()); }
        let id = projectile.to_owned();
        let watch = PracticeWatch {
            release: crate::state::ReleaseSupport {
                occurrence_id: occurrence.into(),
                event_id: event.event_id().into(),
            },
            attribute: pin.clone(),
            witnesses,
        };
        self.physical().set_practice_watch(&id, watch, custody)
    }

}

/// Practice uses the same sight grant as ordinary actor reference binding.
fn can_identify_seen_body(
    core: &CoreMutation<'_>,
    observer: &str,
    other: &str,
) -> Result<bool, ExecutionError> {
    let state = &core.state;
    let reader = crate::worlds::InstalledPersonalNameReader::prepare(
        &state.physical, &state.reception, &state.installed, &state.experience, observer,
    )?;
    Ok(reader.current_body_grant(other)?.is_some())
}
