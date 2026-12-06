//! One actual consent choice. Geometry precedes inventory, and only the named
//! recipient can move the offered lot. The same operation prepares previews.
use super::*;
use crate::{
    execution::gift::{GiftMessenger, describe_gift_lots, gift_narration, gift_terms, stage_gift_notice, stage_shown_goods},
    handover::{
        GiftDescriptions, GiftLot, GiftOffer, GiftOperation, GiftPresentation, ProposalWindow,
        gift_participant, handover_contact, prepare_shown_lot, prepare_trade_lot, trade_lot_current,
        trade_offer_current, trade_offer_receivable,
    },
    worlds::base_handover::GIFT_COPY as copy,
};

impl NativeCommand {
    /// Prepare an exact immediate Handover from a held NPC choice. The
    /// resulting command still goes through the ordinary consent writer.
    pub(crate) fn npc_handover(
        actor: &str,
        id: String,
        choice: &crate::handover::NpcHandover,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        if choice.unproven_counter().is_some() {
            return Err(ExecutionError::Invariant);
        }
        Self::npc_handover_command(actor, id, choice, false, budget)
    }

    /// Check what the proposer can give before the server reads the other
    /// side's disclosure. This synthetic offer is used only as a preview.
    pub(crate) fn npc_counter_stock_preview(
        actor: &str,
        id: String,
        choice: &crate::handover::NpcHandover,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        Self::npc_handover_command(actor, id, choice, true, budget)
    }

    fn npc_handover_command(
        actor: &str,
        id: String,
        choice: &crate::handover::NpcHandover,
        give_only: bool,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        use crate::handover::NpcHandover;
        let target = choice.target();
        let prior_bytes = match choice {
            NpcHandover::Counter { terms, .. } => terms
                .offered
                .iter()
                .chain(&terms.requested)
                .try_fold(terms.source.id.len(), |bytes, lot| {
                    bytes.checked_add(
                        size_of::<crate::handover::GiftSelection>() + lot.item_id.len(),
                    )
                })
                .ok_or(ExecutionError::Capacity)?,
            NpcHandover::Exchange { evidence, .. } => evidence
                .only_lot()
                .ok_or(ExecutionError::Invariant)?
                .item_id
                .len(),
            _ => 0,
        };
        let _scratch = budget.reserve(
            [
                id.len(),
                actor.len(),
                target.len(),
                choice.heap_bytes().ok_or(ExecutionError::Capacity)?,
                prior_bytes,
            ]
            .into_iter()
            .try_fold(1024usize, |n, len| n.checked_add(len.checked_mul(12)?))
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let gift = match choice {
            NpcHandover::Reply { source, operation } => crate::handover::GiftIntent {
                handover_operation: *operation,
                offered_items: None,
                requested_items: None,
                offer_id: Some(source.id.clone()),
                expected_offer_revision: Some(source.revision),
            },
            NpcHandover::Show { lot, .. } => crate::handover::GiftIntent {
                handover_operation: GiftOperation::Show,
                offered_items: Some(vec![lot.selection()]),
                requested_items: None,
                offer_id: None,
                expected_offer_revision: None,
            },
            NpcHandover::Offer { lot, .. } => crate::handover::GiftIntent {
                handover_operation: GiftOperation::Offer,
                offered_items: Some(vec![lot.selection()]),
                requested_items: Some(Vec::new()),
                offer_id: None,
                expected_offer_revision: None,
            },
            NpcHandover::Exchange { evidence, lot } => crate::handover::GiftIntent {
                handover_operation: GiftOperation::Offer,
                offered_items: Some(vec![lot.selection()]),
                requested_items: Some(vec![
                    evidence.only_lot().ok_or(ExecutionError::Invariant)?.selection(),
                ]),
                offer_id: None,
                expected_offer_revision: None,
            },
            NpcHandover::Basket { offered, requested, .. } => crate::handover::GiftIntent {
                handover_operation: GiftOperation::Offer,
                offered_items: Some(offered.iter().map(GiftLot::selection).collect()),
                requested_items: Some(requested.clone()),
                offer_id: None,
                expected_offer_revision: None,
            },
            NpcHandover::Counter { terms, lot, .. } => {
                let mut offered = Vec::with_capacity(terms.offered.len() + 1);
                offered.extend(terms.offered.iter().cloned());
                offered.push(lot.selection());
                if give_only {
                    crate::handover::GiftIntent {
                        handover_operation: GiftOperation::Offer,
                        offered_items: Some(offered),
                        requested_items: Some(Vec::new()),
                        offer_id: None,
                        expected_offer_revision: None,
                    }
                } else {
                    crate::handover::GiftIntent {
                        handover_operation: GiftOperation::Counter,
                        offered_items: Some(offered),
                        requested_items: Some(terms.requested.clone()),
                        offer_id: Some(terms.source.id.clone()),
                        expected_offer_revision: Some(terms.source.revision),
                    }
                }
            }
        };
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Input<'a> {
            id: &'a str,
            actor_id: &'a str,
            #[serde(rename = "type")]
            kind: &'static str,
            target_id: &'a str,
            #[serde(flatten)]
            gift: &'a crate::handover::GiftIntent,
        }
        let encoding = CommandEncoding::from_ordered(
            &Input {
                id: &id,
                actor_id: actor,
                kind: "handover",
                target_id: target,
                gift: &gift,
            },
            5 + usize::from(gift.offered_items.is_some())
                + usize::from(gift.requested_items.is_some())
                + usize::from(gift.offer_id.is_some()) * 2,
        )
        .map_err(|_| ExecutionError::Invariant)?;
        Ok(Self::Handover {
            envelope: CommandHeaders {
                id,
                actor_id: actor.to_owned(),
                human_initiated: None,
                purpose: None,
                chosen_purpose: None,
            }.envelope(encoding),
            target_id: target.to_owned(),
            gift,
        })
    }
}

pub(super) enum GiftNotice {
    Offer {
        offer: GiftOffer,
        kind: &'static str,
        verb: &'static str,
        observers: Vec<String>,
        descriptions: GiftDescriptions,
        settlement: Option<Vec<String>>,
    },
    Show {
        presentation: GiftPresentation,
        observers: Vec<String>,
    },
}

impl CommandCursor {
    fn gift_refusal(&mut self, code: &str, message: &str) -> Result<(), ExecutionError> {
        self.reserve(code.len() + message.len() * 2 + 64)?;
        self.outcome = Some(outcome(false, code, message));
        self.phase = Phase::Done;
        Ok(())
    }

    pub(super) fn start_gift(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::Handover {
            envelope, target_id, gift,
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        if core.state.installed.retained.social_offer_read.is_none() || target_id == self.actor_id()
        {
            self.gift_refusal("not-visible", copy.choose_person)?;
            return Ok(false);
        }
        let op = gift.handover_operation;
        if !matches!(op, GiftOperation::Offer | GiftOperation::Show) {
            let (id, revision) = gift.offer_id.as_deref()
                .zip(gift.expected_offer_revision)
                .ok_or(ExecutionError::Invariant)?;
            let received = crate::handover::ReceivedGifts::from_player(
                core.state, self.actor_id(), &self.budget,
            )?;
            let known = received.find(id, revision).filter(|known| {
                let offer = &known.offer;
                match op {
                    GiftOperation::Counter => offer.party(self.actor_id()) && offer.party(target_id),
                    GiftOperation::Withdraw => offer.offerer_id == self.actor_id() && offer.recipient_id == *target_id,
                    GiftOperation::Accept | GiftOperation::Decline =>
                        offer.recipient_id == self.actor_id() && offer.offerer_id == *target_id,
                    _ => false,
                }
            });
            if known.is_none() {
                let recovery = op == GiftOperation::Withdraw
                    && envelope.human_initiated == Some(true)
                    && core.state.physical.gifts.issued(
                        self.actor_id(), id, revision, core.state.physical.header.sim_time,
                    ).is_some_and(|issuance| issuance.target == *target_id);
                if recovery {
                    self.phase = Phase::GiftApply;
                } else {
                    self.gift_refusal("no-offer", copy.unavailable)?;
                }
                return Ok(false);
            }
            // The remembered authorization also resolves an attempted own
            // ending when the other person's current consent is unavailable.
            if op.ends() && core.state.physical.entities.get(target_id).is_none() {
                self.phase = Phase::GiftApply;
                return Ok(false);
            }
        }
        let entities = &core.state.physical.entities;
        let owner = entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let Some(target) = entities.get(target_id) else {
            self.gift_refusal("not-visible", copy.choose_person)?;
            return Ok(false);
        };
        if op == GiftOperation::Show && !handover_contact(target) {
            self.gift_refusal("not-visible", copy.choose_person)?;
            return Ok(false);
        }
        let ready = gift_participant(core.state, owner)?
            && (op == GiftOperation::Show || gift_participant(core.state, target)?);
        if !ready {
            if let GiftOperation::Withdraw | GiftOperation::Decline = gift.handover_operation {
                self.phase = Phase::GiftApply;
            } else {
                self.gift_refusal("unavailable", copy.cannot_take)?;
            }
            return Ok(false);
        }
        self.gift_sight(core, false)?;
        Ok(true)
    }

    fn gift_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
        reverse: bool,
    ) -> Result<(), ExecutionError> {
        let NativeCommand::Handover { target_id, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let (observer, other) = if reverse {
            (target_id.as_str(), self.actor_id())
        } else {
            (self.actor_id(), target_id.as_str())
        };
        let mut binding = self.binding;
        binding.serial = core.journal.next_provider_serial()?;
        let sight = crate::reception::SightBatch::prepare(
            &core.state.physical,
            &core.state.installed,
            observer,
            &[other],
            binding,
            &self.budget,
        )
        .map_err(|_| ExecutionError::Invariant)?;
        self.binding = binding;
        self.sight = Some(sight);
        self.phase = if reverse {
            Phase::GiftSightBack
        } else {
            Phase::GiftSight
        };
        Ok(())
    }

    pub(super) fn accept_gift_sight(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        let NativeCommand::Handover {
            envelope,
            target_id,
            gift,
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let reverse = matches!(self.phase, Phase::GiftSightBack);
        let other = if reverse {
            &envelope.actor_id
        } else {
            target_id.as_str()
        };
        let sight = self
            .sight
            .take()
            .ok_or(ExecutionError::Invariant)?
            .finish(answer)
            .map_err(|_| ExecutionError::Invariant)?;
        let op = gift.handover_operation;
        let seen = sight.seen(other) == Some(true);
        if reverse && op == GiftOperation::Show {
            self.gift_counterpart_notice = seen;
            self.phase = Phase::GiftApply;
            return self.drive(core, None);
        }
        if !seen {
            match op {
                GiftOperation::Show | GiftOperation::Offer | GiftOperation::Counter => {
                    self.gift_refusal("not-visible", copy.choose_person)?
                }
                GiftOperation::Accept => self.gift_refusal("not-visible", copy.mutual_sight)?,
                GiftOperation::Decline | GiftOperation::Withdraw => self.phase = Phase::GiftApply,
            }
            return self.drive(core, None);
        }
        if !reverse && !op.proposes() && op != GiftOperation::Show {
            self.gift_sight(core, true)?;
            return Ok(Progress::Geometry);
        }
        if matches!(op, GiftOperation::Decline | GiftOperation::Withdraw) {
            self.gift_hearing(core, false)?;
            return Ok(Progress::Geometry);
        }
        let entities = &core.state.physical.entities;
        let owner = entities
            .get(self.actor_id())
            .ok_or(ExecutionError::MissingActor)?;
        let target = entities
            .get(target_id)
            .ok_or(ExecutionError::MissingEntity)?;
        let reach = core.state.installed.retained.item_handling_read.reach;
        let Some(ray) = crate::geometry::interaction_reach(owner, target, reach, &self.budget)?
        else {
            return self.accept_gift_reach(core, false);
        };
        self.reserve(size_of::<crate::geometry::SightRay>())?;
        self.question(core, Phase::GiftReach)?.sight.push(ray);
        Ok(Progress::Geometry)
    }

    pub(super) fn accept_gift_reach(
        &mut self,
        core: &mut CoreMutation<'_>,
        reached: bool,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let NativeCommand::Handover { gift, .. } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        if !reached {
            self.gift_refusal(
                "out-of-reach",
                if gift.handover_operation == GiftOperation::Accept {
                    copy.accept_reach
                } else {
                    copy.offer_reach
                },
            )?;
        } else if gift.handover_operation == GiftOperation::Show {
            self.gift_sight(core, true)?;
            return Ok(Progress::Geometry);
        } else if gift.handover_operation == GiftOperation::Accept && !self.options.preview
            && self.preparation_mode.is_none()
        {
            self.gift_hearing(core, false)?;
            return Ok(Progress::Geometry);
        } else {
            self.phase = Phase::GiftApply;
        }
        self.drive(core, None)
    }

    fn gift_hearing(
        &mut self,
        core: &mut CoreMutation<'_>,
        reverse: bool,
    ) -> Result<(), ExecutionError> {
        use crate::reception::{AcousticEmission, SoundBatch, sound_origin};
        use crate::worlds::base_observed::SpeechVolume;
        let NativeCommand::Handover {
            envelope,
            target_id,
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let (speaker_id, observer) = if reverse {
            (target_id, &envelope.actor_id)
        } else {
            (&envelope.actor_id, target_id)
        };
        let state = &core.state;
        let speaker = state
            .physical
            .entities
            .get(speaker_id)
            .ok_or(ExecutionError::MissingActor)?;
        let origin = sound_origin(speaker).ok_or(ExecutionError::InvalidPosition)?;
        let _emission = self.budget.reserve(speaker_id.len())?;
        let emission = AcousticEmission {
            origin,
            emitter_id: Some(speaker_id.clone()),
            source_level_db_spl_at1m: state
                .installed
                .acoustics
                .value()
                .source_level(SpeechVolume::Normal),
        };
        self.binding.serial = core.journal.next_provider_serial()?;
        self.selected_sound = Some(
            SoundBatch::prepare(
                &state.physical,
                &state.installed,
                &emission,
                &[observer],
                self.binding,
                &self.budget,
            )
            .map_err(ExecutionError::Sensor)?,
        );
        self.phase = if reverse {
            Phase::GiftHearingBack
        } else {
            Phase::GiftHearing
        };
        Ok(())
    }

    pub(super) fn accept_gift_hearing(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        use crate::worlds::InstalledHearingDetail;
        let NativeCommand::Handover {
            envelope,
            target_id,
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let reverse = matches!(self.phase, Phase::GiftHearingBack);
        let observer = if reverse {
            &envelope.actor_id
        } else {
            target_id
        };
        let result = self
            .selected_sound
            .take()
            .ok_or(ExecutionError::Invariant)?
            .finish(answer, &core.state.installed.acoustics)
            .map_err(ExecutionError::Sensor)?;
        let clear = result
            .exposure(observer)
            .is_some_and(|exposure| exposure.detail == InstalledHearingDetail::Clear);
        if clear && !reverse {
            self.gift_hearing(core, true)?;
            return Ok(Progress::Geometry);
        }
        self.gift_counterpart_notice = clear;
        self.phase = Phase::GiftApply;
        self.drive(core, None)
    }

    pub(super) fn apply_gift(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        let NativeCommand::Handover {
            envelope,
            target_id,
            gift,
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let owner = envelope.actor_id.as_str();
        let state = &core.state;
        let policy = state
            .installed
            .retained
            .social_offer_read
            .as_ref()
            .ok_or(ExecutionError::UnsupportedFamily)?;
        let at = state.physical.header.sim_time;
        let pending = &state.physical.gifts;
        let op = gift.handover_operation;
        let preview = self.options.preview || self.preparation_mode.is_some();
        if op == GiftOperation::Show {
            return self.apply_show(core, preview);
        }
        let prior_id = gift.offer_id.as_deref().zip(gift.expected_offer_revision);
        let remembered = if prior_id.is_some() && (preview || op == GiftOperation::Withdraw) {
            Some(crate::handover::ReceivedGifts::from_player(state, owner, &self.budget)?)
        } else {
            None
        };
        if op == GiftOperation::Withdraw && envelope.human_initiated == Some(true)
            && let Some((id, revision)) = prior_id
            && remembered.as_ref().is_some_and(|read| !read.contains_revision(id, revision))
        {
            let possible = pending.issued(owner, id, revision, at)
                .is_some_and(|issuance| issuance.target == *target_id);
            if !possible {
                self.gift_refusal("no-offer", copy.unavailable)?;
                return Ok(None);
            }
            let active = pending.get(id).is_some_and(|offer| {
                offer.revision == revision && offer.offerer_id == owner
                    && offer.recipient_id == *target_id && !offer.lapsed
            });
            if !preview {
                if active {
                    core.finish_gift(id)?;
                }
                core.end_gift_issuance(id)?;
            }
            self.outcome = Some(outcome(true, "offer-own-ending", copy.own_ending_receipt));
            self.phase = Phase::Done;
            return Ok(None);
        }
        let prior = prior_id.and_then(|(id, revision)| {
            if preview {
                remembered.as_ref()?.find(id, revision).map(|known| &known.offer)
            } else {
                pending.get(id).filter(|row| row.revision == revision && !row.lapsed)
            }
        });
        if prior.is_none() && prior_id.is_some() {
            return self.finish_remembered_gift(core, preview, op.ends());
        }
        let _selection = self.budget.reserve(
            gift.retained_text_bytes()
                .checked_mul(6)
                .and_then(|bytes| bytes.checked_add(4096))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let offer = if op.proposes() {
            let offered = gift
                .offered_items
                .as_deref()
                .ok_or(ExecutionError::Invariant)?;
            let requested = gift
                .requested_items
                .as_deref()
                .ok_or(ExecutionError::Invariant)?;
            let mut own = Vec::with_capacity(offered.len());
            for selected in offered {
                let lot = match prepare_trade_lot(state, owner, selected) {
                    Ok(lot) => lot,
                    Err((code, message)) => {
                        self.gift_refusal(code, message)?;
                        return Ok(None);
                    }
                };
                own.push(lot);
            }
            let mut wanted = Vec::with_capacity(requested.len());
            let proof = self
                .options
                .trade_evidence
                .as_ref()
                .filter(|proof| proof.current(state, owner, target_id));
            let previous = prior.filter(|offer| offer.offerer_id == *target_id)
                .map(|offer| offer.offered.as_slice());
            let current = if preview {
                None
            } else {
                proof.map(|read| read.current_disclosures(state, requested, &self.budget))
                    .transpose()?.flatten()
            };
            for (position, selected) in requested.iter().enumerate() {
                let matches = |lot: &&GiftLot| selected.matches_disclosure(lot);
                let disclosed = if preview {
                    proof.and_then(|read| read.lot(&selected.item_id))
                } else {
                    current.as_ref().and_then(|read| read.lot(position, &selected.item_id))
                };
                let disclosed = disclosed
                    .filter(matches)
                    .or_else(|| previous?.iter().find(matches));
                let Some(disclosed) = disclosed else {
                    self.gift_refusal("offer-lapsed", copy.reciprocal_unavailable)?;
                    return Ok(None);
                };
                let mut next = disclosed.clone();
                next.quantity = selected.quantity;
                if !preview && !trade_lot_current(state, target_id, &next, true) {
                    self.gift_refusal("offer-lapsed", copy.reciprocal_unavailable)?;
                    return Ok(None);
                }
                wanted.push(next);
            }
            let lots = own.iter().chain(&wanted);
            let entities = &state.physical.entities;
            for (position, lot) in lots.clone().enumerate() {
                let twice = lots
                    .clone()
                    .take(position)
                    .any(|other| other.item_id == lot.item_id);
                // In a preview only the sender's own inventory ancestry is
                // known. The exact command checks the complete arrangement.
                let mut parent = (!preview || position < own.len())
                    .then(|| entities.get(&lot.item_id))
                    .flatten()
                    .and_then(crate::install::inventory_parent);
                let mut overlaps = false;
                while let Some(id) = parent {
                    if lots.clone().any(|other| other.item_id == id) {
                        overlaps = true;
                        break;
                    }
                    parent = entities.get(id).and_then(crate::install::inventory_parent);
                }
                if twice || overlaps {
                    self.gift_refusal("duplicate-item", copy.duplicate_item)?;
                    return Ok(None);
                }
            }
            if !preview && let Some((code, message)) =
                ProposalWindow::new(state, owner, prior, policy).recipient_problem(target_id, policy)
            {
                let mut refusal = outcome(false, code, "");
                refusal.message = message.clone();
                self.outcome = Some(refusal);
                self.phase = Phase::Done;
                return Ok(None);
            }
            let expires_at = at + policy.pending_seconds;
            if !expires_at.is_finite() {
                return Err(ExecutionError::Invariant);
            }
            let revision = prior
                .map_or(Some(1), |old| old.revision.checked_add(1))
                .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
                .ok_or(ExecutionError::Identity)?;
            GiftOffer {
                id: prior.map_or_else(String::new, |old| old.id.clone()),
                revision,
                offerer_id: owner.into(),
                recipient_id: target_id.clone(),
                offered: own,
                requested: wanted,
                created_at: at,
                expires_at,
                lapsed: false,
            }
        } else {
            let row = prior.ok_or(ExecutionError::Invariant)?;
            let exact = !row.requested.is_empty();
            let owner_cannot_pay = row.requested.iter().any(|lot| {
                !trade_lot_current(state, owner, lot, true)
            });
            if op == GiftOperation::Accept
                && (owner_cannot_pay || (!preview
                    && !(trade_offer_current(state, row) && trade_offer_receivable(state, row))))
            {
                self.gift_refusal(
                    "offer-lapsed",
                    if exact {
                        copy.reciprocal_unavailable
                    } else {
                        copy.gift_unavailable
                    },
                )?;
                return Ok(None);
            }
            row.clone()
        };
        if preview {
            self.outcome = Some(outcome(true, "available", copy.no_transfer));
            self.phase = Phase::Done;
            return Ok(None);
        }
        let descriptions = GiftDescriptions {
            offered: describe_gift_lots(state, &offer.offered, &mut self._reservation)?,
            requested: describe_gift_lots(state, &offer.requested, &mut self._reservation)?,
        };
        let mut offer = offer;
        let (kind, verb, code, message) = match op {
            GiftOperation::Show => return Err(ExecutionError::Invariant),
            GiftOperation::Offer => ("item-offered", "offered", "offered", copy.proposed),
            GiftOperation::Counter => ("item-offered", "revised", "offered", copy.proposed),
            GiftOperation::Accept => (
                "offer-accepted",
                "accepted",
                "accepted-offer",
                if offer.requested.is_empty() {
                    copy.accepted
                } else {
                    copy.reciprocal_accepted
                },
            ),
            GiftOperation::Decline => ("offer-declined", "declined", "declined", copy.declined),
            GiftOperation::Withdraw => ("offer-withdrawn", "withdrew", "withdrawn", copy.withdrawn),
        };
        let mut accepted = outcome(true, code, message);
        if op.proposes() || op == GiftOperation::Accept {
            let template = message.replace(
                "{minutes}",
                &ryu_js::Buffer::new().format(policy.pending_seconds / 60.0),
            );
            accepted.message = gift_terms(&template, &offer, &descriptions)?;
        }

        let target = target_id.clone();
        let owner = owner.to_owned();
        let mut settlement = None;
        if op == GiftOperation::Offer {
            offer.id = core.physical().allocate("offer")?.id;
            core.add_gift(offer.clone())?;
            core.record_gift_issuance(&offer)?;
        } else if op == GiftOperation::Counter {
            core.replace_gift(offer.clone())?;
            core.record_gift_issuance(&offer)?;
        } else {
            if op == GiftOperation::Accept {
                // The existing command checkpoint funds the move records until
                // both private events and the receipt have been staged.
                let move_bytes = offer.lots().count().checked_mul(
                    size_of::<String>() + 6 * crate::values::MAX_RECORD_ID_UNITS,
                ).ok_or(ExecutionError::Capacity)?;
                self.reserve(move_bytes)?;
                let Some(moved) = core.transfer_handover_lots(&offer)? else {
                    self.gift_refusal(
                        "offer-lapsed",
                        if offer.requested.is_empty() {
                            copy.gift_unavailable
                        } else {
                            copy.reciprocal_unavailable
                        },
                    )?;
                    return Ok(None);
                };
                accepted.item_id = moved.first().cloned();
                settlement = Some(moved);
            }
            core.finish_gift(&offer.id)?;
        }
        let counterpart_holds = op.ends() && self.gift_counterpart_notice
            && crate::handover::ReceivedGifts::from_player(core.state, &target, &self.budget)?
                .contains_revision(&offer.id, offer.revision);
        if op == GiftOperation::Withdraw || op == GiftOperation::Accept || counterpart_holds {
            core.end_gift_issuance(&offer.id)?;
        }
        let observers = if op.proposes() || op == GiftOperation::Accept || counterpart_holds {
            vec![target.clone(), owner.clone()]
        } else {
            vec![owner.clone()]
        };
        self.gift_notice = Some(GiftNotice::Offer {
            offer,
            kind,
            verb,
            observers,
            descriptions,
            settlement,
        });
        self.outcome = Some(accepted);
        let event = core.stage_event(EventEmissionIntent {
            event_type: kind.into(),
            text: EmissionText::Narration(gift_narration(
                &owner,
                copy.witness_exchange.replace("{verb}", verb).into(),
            )),
            audience: AudienceSelection::Physical,
            source_id: Some(owner),
            target_id: Some(target),
            data: None,
            scope: EventScope::External,
            origin: None,
            exposure: None,
        })?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::GiftPrivate;
        Ok(Some(event))
    }

    fn apply_show(
        &mut self,
        core: &mut CoreMutation<'_>,
        preview: bool,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        let NativeCommand::Handover { envelope, target_id, gift } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let selections = gift.offered_items.as_deref().ok_or(ExecutionError::Invariant)?;
        let _selection = self.budget.reserve(
            gift.retained_text_bytes().checked_mul(6)
                .and_then(|bytes| bytes.checked_add(4096))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut offered = Vec::with_capacity(selections.len());
        for selection in selections {
            match prepare_shown_lot(core.state, &envelope.actor_id, selection) {
                Ok(lot) => offered.push(lot),
                Err((code, message)) => {
                    self.gift_refusal(code, message)?;
                    return Ok(None);
                }
            }
        }
        if preview {
            self.outcome = Some(outcome(true, "available", copy.no_transfer));
            self.phase = Phase::Done;
            return Ok(None);
        }
        let source = envelope.actor_id.clone();
        let target = target_id.clone();
        let at = core.state.physical.header.sim_time;
        let event = core.stage_event(EventEmissionIntent {
            event_type: "item-shown".into(),
            text: EmissionText::Narration(gift_narration(&source, copy.show_witness.into())),
            audience: AudienceSelection::Physical,
            source_id: Some(source.clone()),
            target_id: Some(target.clone()),
            data: None,
            scope: EventScope::External,
            origin: None,
            exposure: None,
        })?;
        self.reserve(event.id.len() + _selection.bytes())?;
        let mut observers = vec![source.clone()];
        if self.gift_counterpart_notice {
            observers.push(target.clone());
        }
        self.gift_notice = Some(GiftNotice::Show {
            presentation: GiftPresentation {
                id: event.id.clone(),
                offerer_id: source,
                recipient_id: target,
                offered,
                created_at: at,
            },
            observers,
        });
        self.outcome = Some(outcome(true, "items-shown", copy.shown));
        self.event = Some(event.id.clone());
        self.after_event = Phase::GiftPrivate;
        Ok(Some(event))
    }

    /// Record an actor's own ending or knowledge that an attempted revision
    /// is unusable. Neither outcome describes the counterpart's conduct.
    fn finish_remembered_gift(
        &mut self,
        core: &mut CoreMutation<'_>,
        preview: bool,
        ends: bool,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        self.reserve(copy.own_ending_receipt.len() * 2 + 128)?;
        let NativeCommand::Handover {
            envelope, target_id, gift, ..
        } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        let owner = &envelope.actor_id;
        let received = crate::handover::ReceivedGifts::from_player(core.state, owner, &self.budget)?;
        let remembered = gift.offer_id.as_deref().zip(gift.expected_offer_revision)
            .and_then(|(id, revision)| received.find(id, revision))
            .filter(|known| {
                let offer = &known.offer;
                match gift.handover_operation {
                    GiftOperation::Withdraw => offer.offerer_id == *owner && offer.recipient_id == *target_id,
                    GiftOperation::Decline | GiftOperation::Accept =>
                        offer.recipient_id == *owner && offer.offerer_id == *target_id,
                    GiftOperation::Counter => offer.party(owner) && offer.party(target_id),
                    _ => false,
                }
            });
        let Some(remembered) = remembered else {
            self.gift_refusal("no-offer", copy.unavailable)?;
            return Ok(None);
        };
        let (kind, code, message, messenger) = if ends {
            ("offer-own-ending", "offer-own-ending", copy.own_ending_receipt,
                GiftMessenger::OwnEnding { target: target_id })
        } else {
            ("offer-unavailable", "no-offer", copy.unavailable,
                GiftMessenger::Unavailable { target: target_id })
        };
        self.outcome = Some(outcome(ends, code, message));
        if preview {
            self.phase = Phase::Done;
            return Ok(None);
        }
        if gift.handover_operation == GiftOperation::Withdraw
            && core.state.physical.gifts.issued(owner, &remembered.offer.id,
                remembered.offer.revision, core.state.physical.header.sim_time).is_some()
        {
            core.end_gift_issuance(&remembered.offer.id)?;
        }
        let event = stage_gift_notice(
            core,
            &remembered.offer,
            &remembered.descriptions,
            owner,
            kind,
            messenger,
        )?;
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::Tail;
        self.refusal_evidence = !ends;
        Ok(Some(event))
    }

    pub(super) fn gift_private_event(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        let NativeCommand::Handover {
            envelope,
            target_id,
            ..
        } = &self.command
        else {
            return Err(ExecutionError::Invariant);
        };
        let notice = self.gift_notice.as_mut().ok_or(ExecutionError::Invariant)?;
        let observers = match notice {
            GiftNotice::Offer { observers, .. } | GiftNotice::Show { observers, .. } => observers,
        };
        let Some(observer) = observers.pop() else {
            self.gift_notice = None;
            self.phase = Phase::Tail;
            return Ok(None);
        };
        let event = match notice {
            GiftNotice::Offer { offer, descriptions, kind, verb, settlement, .. } => stage_gift_notice(
                core, offer, descriptions, &observer, *kind, GiftMessenger::Person {
                    source: &envelope.actor_id, target: target_id, verb: *verb,
                    settlement: settlement.as_deref().map(|moved| (&envelope.id[..], moved)),
                },
            )?,
            GiftNotice::Show { presentation, .. } =>
                stage_shown_goods(core, presentation, &observer, &mut self._reservation)?,
        };
        self.reserve(event.id.len())?;
        self.event = Some(event.id.clone());
        self.after_event = Phase::GiftPrivate;
        Ok(Some(event))
    }
}
