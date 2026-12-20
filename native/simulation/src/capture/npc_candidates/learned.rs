//! Check only the externally ranked positive acquisitions or the original
//! remaining held choices. Their private evidence never supplies physical stock.
use super::*;
use crate::activity::{LearnedMethodCandidate, LearnedSequenceChoice};
use crate::records::SqlCell;
use crate::work::{WorkError, WorkUnit};
use std::sync::Arc;

pub(super) fn limited(error: &ExecutionError) -> bool {
    matches!(
        error,
        ExecutionError::Capacity
            | ExecutionError::Activity(crate::activity::ActivityError::Capacity)
            | ExecutionError::Work(
                WorkError::Contract(_) | WorkError::Capacity | WorkError::Unavailable(_)
            )
    )
}

pub(super) enum PendingLearned {
    Ranked {
        candidate: Arc<LearnedMethodCandidate>,
        rebound: Option<(SqlCell, ByteReservation)>,
        heat_body: Option<usize>,
    },
    Held(Arc<LearnedSequenceChoice>),
}

impl NpcCandidateCursor {
    /// Advance one ranked acquisition. Physical failures skip it; the caller
    /// keeps visiting positives until four choices have actually passed.
    pub(super) fn begin_learned(
        &mut self,
        core: &mut CoreMutation<'_>,
        index: usize,
        preparation_id: &str,
    ) -> Result<bool, ExecutionError> {
        let (candidate, held) = match self.learned_starts.as_ref() {
            Some(RuntimeNpcLearnedStarts::Ranked(ranked, _)) => {
                let Some(candidate) = ranked.get(index) else {
                    return Ok(false);
                };
                (Some(candidate.clone()), None)
            }
            Some(RuntimeNpcLearnedStarts::Held(held, _)) => {
                let Some(choice) = held.get(index) else {
                    return Ok(false);
                };
                (None, Some(choice.clone()))
            }
            None => return Ok(false),
        };
        let source = match (&candidate, &held) {
            (Some(candidate), None) => &candidate.source,
            (None, Some(choice)) => &choice.source,
            _ => return Err(ExecutionError::Invariant),
        };
        if self.learned_manifest.is_none() {
            self.learned_meter = Some(
                core.journal
                    .meters
                    .begin(core.state.installed.work_policy.policy().group)?,
            );
            core.journal.meters.charge(&[(
                WorkUnit::InputBytes,
                core.state.installed.manifest.row.payload.len() as u64,
            )])?;
            self.learned_manifest = Some(crate::activity::LearnedManifestRead::new(
                core.state,
                &self.actor,
                &self.budget,
            )?);
        }
        let read = self
            .learned_manifest
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let Some(method) =
            source.current_in_read(core.state, read, &mut core.journal.meters, &self.budget)?
        else {
            // The full read's authority check also covers all disclosed
            // sources, including invalidated ones omitted from the offers.
            self.learned_coverage_complete = false;
            return Ok(true);
        };
        let mut prior_cook = None;
        let mut rebound = None;
        let mut heat_body = None;
        if held.is_none()
            && let Some(meal) = method.meal()
        {
            let recipe = core
                .state
                .installed
                .retained
                .preparations
                .get_index_of(&meal.cook.recipe.pin.id)
                .ok_or(ExecutionError::Invariant)?;
            let Some(success) = self
                .successful_cooks
                .as_ref()
                .and_then(|cooks| cooks.get(recipe))
            else {
                return Ok(true);
            };
            let offer = self
                .offers
                .get(success.offer)
                .ok_or(ExecutionError::Invariant)?;
            let NpcOfferMeaning::Cook { body } = offer.meaning else {
                return Err(ExecutionError::Invariant);
            };
            heat_body = Some(body);
            let Some(
                command @ NativeCommand::Cook {
                    heat_id,
                    definition,
                    inputs,
                    ..
                },
            ) = offer.command.command()
            else {
                return Err(ExecutionError::Invariant);
            };
            if *definition != meal.cook.recipe.pin {
                return Err(ExecutionError::Invariant);
            }
            let Some(bindings) = meal.cook.bind_roles(heat_id, inputs, &self.budget)? else {
                // Distinct ordinary lots can fail a repeated learned role.
                // The ordinary search did not prove that other assignments fail.
                self.learned_coverage_complete = false;
                return Ok(true);
            };
            prior_cook = Some((command, success.approaching));
            rebound = Some(bindings);
        }
        let bindings = held
            .as_ref()
            .and_then(|choice| choice.selected.as_ref())
            .or_else(|| rebound.as_ref().map(|(bindings, _)| bindings))
            .unwrap_or_else(|| method.bindings());
        if !method.permits_bindings(bindings) {
            return Err(ExecutionError::Invariant);
        }
        let binding = GeometryBinding::new(
            self.candidate,
            core.state.geometry_revision(),
            core.journal.next_provider_serial()?,
        );
        let (id, _storage) = self.id(&[preparation_id, ":learned-first"])?;
        let mut child = crate::plans::prepare_learned_first_choice(
            &method,
            bindings,
            &self.actor,
            &id,
            binding,
            prior_cook,
            &self.budget,
        )?;
        child.use_routing(self.preview_routing.clone());
        self.child = Some(child);
        self.pending_learned = Some(match (candidate, held) {
            (Some(candidate), None) => PendingLearned::Ranked {
                candidate,
                rebound,
                heat_body,
            },
            (None, Some(choice)) => PendingLearned::Held(choice),
            _ => return Err(ExecutionError::Invariant),
        });
        Ok(true)
    }

    pub(super) fn complete_learned(
        &mut self,
        core: &mut CoreMutation<'_>,
        pending: PendingLearned,
        allowed: bool,
        approaching: bool,
    ) -> Result<(), ExecutionError> {
        if !allowed {
            return Ok(());
        }
        let source = match &pending {
            PendingLearned::Held(choice) => &choice.source,
            PendingLearned::Ranked { candidate, .. } => &candidate.source,
        };
        let read = self
            .learned_manifest
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let Some(method) = source.current_in_read(
            core.state,
            read,
            &mut core.journal.meters,
            &self.budget,
        )?
        else {
            self.learned_coverage_complete = false;
            return Ok(());
        };
        let choice = match pending {
            PendingLearned::Held(choice) if choice.selected.is_none() => choice,
            PendingLearned::Held(choice) => {
                let bindings = choice.selected.as_ref().ok_or(ExecutionError::Invariant)?;
                let meal = method.meal().ok_or(ExecutionError::Invariant)?;
                let heat = bindings
                    .get(meal.cook.heat_role)
                    .and_then(SqlCell::as_str)
                    .ok_or(ExecutionError::Invariant)?;
                // The held Cook preview just rechecked this exact visible
                // heat. Resolve its current permitted label and stock details.
                let names = crate::worlds::InstalledPersonalNameReader::prepare(
                    &core.state.physical,
                    &core.state.reception,
                    &core.state.installed,
                    &core.state.experience,
                    &self.actor,
                ).map_err(ExecutionError::Received)?;
                let Ok(name) = names.capture_observer_name(heat, &self.budget) else {
                    self.learned_coverage_complete = false;
                    return Ok(());
                };
                let Some(choice) = method.refresh_meal_choice(
                    core.state,
                    &choice,
                    (&name.name().name, approaching),
                    &self.budget,
                )?
                else {
                    self.learned_coverage_complete = false;
                    return Ok(());
                };
                choice
            }
            PendingLearned::Ranked {
                rebound,
                heat_body,
                ..
            } => {
                let heat_label = heat_body
                    .map(|body| {
                        self.description_context
                            .as_ref()
                            .and_then(|ctx| ctx.observed_name(body))
                            .ok_or(ExecutionError::Invariant)
                    })
                    .transpose()?;
                let Some(choice) = method.retain_choice(
                    core.state,
                    rebound,
                    heat_label.map(|label| (label, approaching)),
                    &self.budget,
                )?
                else {
                    self.learned_coverage_complete = false;
                    return Ok(());
                };
                choice
            }
        };
        let (id, guard) = self.id(&["learned-", choice.source.id()])?;
        self.append(PreparedNpcOffer {
            description: None,
            id,
            meaning: NpcOfferMeaning::Learned {
                choice: choice.clone(),
            },
            command: PreparedNpcInstruction::Learned(choice),
            transition: WorkTransitionMode::Enqueue,
            temporary: None,
            next_at: None,
            _storage: guard,
        })?;
        let Enumerate::Learned(index, count) = self.stage else {
            return Err(ExecutionError::Invariant);
        };
        self.stage = Enumerate::Learned(index, count + 1);
        Ok(())
    }

    /// All learned choices are appended after the required ordinary baseline.
    /// If optional descriptions cannot fit, their ownership can be released
    /// without changing any ordinary command, proof or choice ordering.
    pub(super) fn discard_learned_offers(&mut self) -> Option<usize> {
        let first = super::product::learned_offer_boundary(&self.offers)?;
        self.offers.truncate(first);
        self.learned_coverage_complete = false;
        Some(first)
    }

    pub(super) fn finish_learned_offers(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        if let Some(meter) = self.learned_meter.take() {
            core.journal.meters.finish(meter)?;
        }
        self.stage = Enumerate::Done;
        self.learned_starts = None;
        self.learned_manifest = None;
        self.successful_cooks = None;
        Ok(())
    }
}
