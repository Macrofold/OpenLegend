//! Check only the externally ranked positive acquisitions or the original
//! remaining held choices. Their private evidence never supplies physical stock.
use super::*;
use crate::activity::{LearnedLeaf, LearnedMethodCandidate, LearnedSequenceChoice};
use crate::records::SqlCell;
use crate::work::{WorkError, WorkUnit};
use std::sync::Arc;

pub(super) const LEARNED_START_LIMIT: usize = 4;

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
        probe: Option<(NativeCommand, ByteReservation)>,
        retry_from: Option<usize>,
    },
    Held(Arc<LearnedSequenceChoice>),
}

/// A relevant known method with no admitted starting choice. Its candidate
/// already owns the permitted meaning and acquisition proof from attention.
/// An absent outcome carries known requirements only.
pub(crate) struct PreparedLearnedContext {
    pub candidate: Arc<LearnedMethodCandidate>,
    pub reason: Option<crate::text::JsText>,
    _storage: ByteReservation,
}

pub(super) struct FirstPreview {
    command: NativeCommand,
    approaching: bool,
    refusal: Option<Outcome>,
    _storage: ByteReservation,
}

fn same_first(left: &NativeCommand, right: &NativeCommand) -> bool {
    match (left, right) {
        (
            NativeCommand::Gather {
                target_id: target,
                tool,
                ..
            },
            NativeCommand::Gather {
                target_id: other,
                tool: previous,
                ..
            },
        ) => target == other && tool == previous,
        (
            NativeCommand::TendFire {
                target_id: target,
                operation,
                item_id,
                ..
            },
            NativeCommand::TendFire {
                target_id: other,
                operation: previous,
                item_id: item,
                ..
            },
        ) => target == other && operation == previous && item_id == item,
        _ => false,
    }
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
            self.learned_retry_from = 0;
            self.learned_refusal = None;
            return Ok(true);
        };
        let mut prior_offer = None;
        let mut prior_probe = None;
        let mut rebound = None;
        let mut heat_body = None;
        let mut probe = None;
        let mut retry_from = None;
        if let Some(candidate) = candidate.as_ref() {
            // Retry the next permitted source after an exact first Gather
            // refusal. Preparation of future roles never probes routes.
            loop {
                let Some(prepared) = self.practical_bindings(
                    core.state,
                    &mut core.journal.meters,
                    &method,
                    self.learned_retry_from,
                )?
                else {
                    self.record_blocked_learned(candidate.clone())?;
                    self.learned_retry_from = 0;
                    return Ok(true);
                };
                heat_body = prepared.heat_body;
                prior_offer = prepared.prior_first;
                if let Some(source) = prepared.first_source {
                    retry_from = Some(source + 1);
                    if prior_offer.is_some() {
                        rebound = Some(prepared.roles);
                        self.learned_retry_from = 0;
                        break;
                    }
                    let first = method
                        .first(&core.state.installed)
                        .ok_or(ExecutionError::Invariant)?;
                    let (command, storage) = first.bind(
                        preparation_id,
                        &self.actor,
                        &prepared.roles.0,
                        &SqlCell::Object(indexmap::IndexMap::new()),
                        &self.budget,
                    )?;
                    let mut cached = None;
                    for (ordinal, preview) in self.first_previews.iter().enumerate() {
                        core.journal.meters.charge(&[(WorkUnit::Tests, 1)])?;
                        if same_first(&preview.command, &command) {
                            cached = Some((ordinal, preview));
                            break;
                        }
                    }
                    if let Some((ordinal, preview)) = cached {
                        if let Some(refusal) = preview.refusal.as_ref() {
                            let custody = self
                                .budget
                                .reserve(refusal.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
                            self.learned_refusal = Some((refusal.clone(), custody));
                            self.learned_retry_from = source + 1;
                            continue;
                        }
                        prior_probe = Some(ordinal);
                    } else {
                        probe = Some((command, storage));
                    }
                }
                rebound = Some(prepared.roles);
                self.learned_retry_from = 0;
                break;
            }
        }
        let prior = if let Some(ordinal) = prior_probe {
            let preview = &self.first_previews[ordinal];
            Some((&preview.command, preview.approaching))
        } else if let Some((offer, approaching)) = prior_offer {
            Some((
                self.offers[offer]
                    .command
                    .command()
                    .ok_or(ExecutionError::Invariant)?,
                approaching,
            ))
        } else {
            None
        };
        let bindings = held
            .as_ref()
            .and_then(|choice| choice.selected.as_ref())
            .or_else(|| rebound.as_ref().map(|(bindings, _)| bindings))
            .ok_or(ExecutionError::Invariant)?;
        if !method.permits_bindings(bindings) {
            return Err(ExecutionError::Invariant);
        }
        if !method.leaf_pins_current(
            method.children().first().ok_or(ExecutionError::Invariant)?,
            bindings,
            core.state,
        ) {
            self.learned_refusal = None;
            self.learned_coverage_complete = false;
            return Ok(true);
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
            prior,
            &core.state.installed,
            &self.budget,
        )?;
        child.use_routing(self.preview_routing.clone());
        self.child = Some(child);
        self.pending_learned = Some(match (candidate, held) {
            (Some(candidate), None) => PendingLearned::Ranked {
                candidate,
                rebound,
                heat_body,
                probe,
                retry_from,
            },
            (None, Some(choice)) => PendingLearned::Held(choice),
            _ => return Err(ExecutionError::Invariant),
        });
        Ok(true)
    }

    pub(super) fn complete_learned(
        &mut self,
        core: &mut CoreMutation<'_>,
        mut pending: PendingLearned,
        outcome: Outcome,
        outcome_storage: ByteReservation,
        approaching: bool,
    ) -> Result<(), ExecutionError> {
        if let PendingLearned::Ranked {
            probe,
            retry_from,
            candidate,
            ..
        } = &mut pending
        {
            if let Some((command, mut custody)) = probe.take() {
                // A recording-capacity refusal does not supply a physical
                // blocker shared with a differently described learned method.
                if !matches!(
                    outcome.code.as_str(),
                    "experience-capacity" | crate::commands::NAVIGATION_TECHNICAL
                ) {
                    custody.resize(
                        custody
                            .bytes()
                            .checked_add(2 * size_of::<FirstPreview>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let refusal = if outcome.ok {
                        None
                    } else {
                        custody.resize(
                            custody
                                .bytes()
                                .checked_add(outcome.heap_bytes().ok_or(ExecutionError::Capacity)?)
                                .ok_or(ExecutionError::Capacity)?,
                        )?;
                        Some(outcome.clone())
                    };
                    self.first_previews
                        .try_reserve_exact(1)
                        .map_err(|_| ExecutionError::Capacity)?;
                    self.first_previews.push(FirstPreview {
                        command,
                        approaching,
                        refusal,
                        _storage: custody,
                    });
                }
            }
            if !outcome.ok {
                self.learned_refusal = Some((outcome, outcome_storage));
                if let Some(from) = retry_from.take() {
                    let Enumerate::Learned(index, count) = self.stage else {
                        return Err(ExecutionError::Invariant);
                    };
                    self.learned_retry_from = from;
                    self.stage = Enumerate::Learned(
                        index.checked_sub(1).ok_or(ExecutionError::Invariant)?,
                        count,
                    );
                } else {
                    self.record_blocked_learned(candidate.clone())?;
                }
                return Ok(());
            }
        } else if !outcome.ok {
            return Ok(());
        }
        self.learned_refusal = None;
        let source = match &pending {
            PendingLearned::Held(choice) => &choice.source,
            PendingLearned::Ranked { candidate, .. } => &candidate.source,
        };
        let read = self
            .learned_manifest
            .as_mut()
            .ok_or(ExecutionError::Invariant)?;
        let Some(method) =
            source.current_in_read(core.state, read, &mut core.journal.meters, &self.budget)?
        else {
            self.learned_coverage_complete = false;
            return Ok(());
        };
        let choice = match pending {
            PendingLearned::Held(choice) => {
                let bindings = choice.selected.as_ref().ok_or(ExecutionError::Invariant)?;
                let heat = method.children().iter().find_map(|node| {
                    match method.leaf(node, bindings, &core.state.installed) {
                        Some(LearnedLeaf::Fire(fire)) => {
                            bindings.get(fire.heat_role).and_then(SqlCell::as_str)
                        }
                        Some(LearnedLeaf::Prepare(cook)) => {
                            bindings.get(cook.heat_role).and_then(SqlCell::as_str)
                        }
                        _ => None,
                    }
                });
                let names = crate::worlds::InstalledPersonalNameReader::prepare(
                    &core.state.physical,
                    &core.state.reception,
                    &core.state.installed,
                    &core.state.experience,
                    &self.actor,
                )
                .map_err(ExecutionError::Received)?;
                let Ok(name) = heat
                    .map(|id| names.capture_observer_name(id, &self.budget))
                    .transpose()
                else {
                    self.learned_coverage_complete = false;
                    return Ok(());
                };
                let Some(choice) = method.refresh_choice(
                    core.state,
                    &choice,
                    name.as_ref().map(|name| &name.name().name),
                    approaching,
                    &self.budget,
                )?
                else {
                    self.learned_coverage_complete = false;
                    return Ok(());
                };
                choice
            }
            PendingLearned::Ranked {
                candidate,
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
                    &candidate,
                    rebound,
                    heat_label,
                    approaching,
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

    fn record_blocked_learned(
        &mut self,
        candidate: Arc<LearnedMethodCandidate>,
    ) -> Result<(), ExecutionError> {
        // This optional context is limited independently of successful starts.
        // No missing binding or absent preview can establish a refusal.
        let refusal = self.learned_refusal.take();
        if self.blocked_learned.len() == LEARNED_START_LIMIT {
            return Ok(());
        }
        let Ok(mut custody) = self.budget.reserve(2 * size_of::<PreparedLearnedContext>()) else {
            return Ok(());
        };
        let reason = if let Some((outcome, storage)) = refusal {
            if matches!(
                outcome.code.as_str(),
                "experience-capacity" | crate::commands::NAVIGATION_TECHNICAL
            ) {
                None
            } else {
                custody.merge(storage)?;
                Some(outcome.message)
            }
        } else {
            None
        };
        if self.blocked_learned.try_reserve_exact(1).is_err() {
            return Ok(());
        }
        self.blocked_learned.push(PreparedLearnedContext {
            candidate,
            reason,
            _storage: custody,
        });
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
        self.successful_fire = Vec::new();
        self.first_previews = Vec::new();
        self.learned_stock = None;
        self.learned_refusal = None;
        Ok(())
    }
}
