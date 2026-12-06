use super::*;
mod review;
use crate::{
    events::{AudienceSelection, EmissionText, EventEmissionIntent, EventScope},
    handover::{GiftDescription, GiftDescriptions, GiftLot, GiftOffer, GiftPresentation},
    narration::{Narration, NarrationPart, PersonRole},
    reception::EventScalar,
    text::JsText,
    worlds::base_handover::GIFT_COPY,
};

impl CoreMutation<'_> {
    /// Joined consent mutations use the same inverse as custody and events.
    pub(crate) fn add_gift(&mut self, offer: GiftOffer) -> Result<(), ExecutionError> {
        self.journal
            .physical
            .reserve(offer.id.len() + size_of::<Undo>())?;
        let inverse = self.state.physical.gifts.add(offer, &self.journal.budget)?;
        self.journal.physical.undo.push(Undo::Gift(inverse));
        Ok(())
    }

    pub(crate) fn replace_gift(&mut self, offer: GiftOffer) -> Result<(), ExecutionError> {
        self.journal
            .physical
            .reserve(offer.id.len() + size_of::<Undo>())?;
        let inverse = self
            .state
            .physical
            .gifts
            .replace(offer, &self.journal.budget)?;
        self.journal.physical.undo.push(Undo::Gift(inverse));
        Ok(())
    }

    pub(crate) fn record_gift_issuance(&mut self, offer: &GiftOffer) -> Result<(), ExecutionError> {
        self.journal.physical.reserve(size_of::<Undo>() + offer.id.len())?;
        self.journal.physical.undo.push(Undo::Gift(
            self.state.physical.gifts.record_issuance(offer, &self.journal.budget)?
        ));
        Ok(())
    }

    pub(crate) fn end_gift_issuance(&mut self, id: &str) -> Result<(), ExecutionError> {
        self.journal.physical.reserve(size_of::<Undo>() + id.len())?;
        if let Some(inverse) = self.state.physical.gifts.forget_issuance(id) {
            self.journal.physical.undo.push(Undo::Gift(inverse));
        }
        Ok(())
    }

    pub(crate) fn expire_gift_issuances(&mut self) -> Result<(), ExecutionError> {
        let at = self.state.physical.header.sim_time;
        while let Some(id) = self.state.physical.gifts.due_issuance(at) {
            let _copy = self.journal.budget.reserve(id.len())?;
            let id = id.to_owned();
            self.end_gift_issuance(&id)?;
        }
        Ok(())
    }

    /// Both sets of already validated carried lots move in one undo
    /// checkpoint. A reciprocal exchange cannot merge away a promised lot
    /// before the other side has moved it.
    pub(crate) fn transfer_handover_lots(
        &mut self,
        offer: &GiftOffer,
    ) -> Result<Option<Vec<String>>, ExecutionError> {
        let scope = self.journal.checkpoint(self.state)?;
        let result = (|| {
            let merge = offer.offered.len() == 1 && offer.requested.is_empty();
            let mut received = Vec::with_capacity(offer.offered.len() + offer.requested.len());
            for (giver, receiver, lots) in [
                (&offer.offerer_id, &offer.recipient_id, &offer.offered),
                (&offer.recipient_id, &offer.offerer_id, &offer.requested),
            ] {
                for lot in lots {
                    let Some(moved) = self.transfer_trade_lot(
                        giver,
                        receiver,
                        &lot.item_id,
                        lot.quantity,
                        merge,
                    )?
                    else {
                        return Ok(None);
                    };
                    received.push(moved);
                }
            }
            Ok(Some(received))
        })();
        if matches!(&result, Ok(Some(_))) {
            self.journal.keep(self.state, scope)?;
        } else {
            self.journal.rollback_to(self.state, scope)?;
        }
        result
    }

    pub(crate) fn finish_gift(&mut self, id: &str) -> Result<(), ExecutionError> {
        self.journal
            .physical
            .reserve(id.len() + size_of::<Undo>())?;
        let inverse = self.state.physical.gifts.finish(id)?;
        self.journal.physical.undo.push(Undo::Gift(inverse));
        Ok(())
    }
}

/// Reserve the selected display descriptions against the caller's retained
/// budget. Review and private trade events use the same item definition fields.
pub(crate) fn describe_gift_lots(
    state: &crate::simulation::SimulationState,
    lots: &[GiftLot],
    storage: &mut ByteReservation,
) -> Result<Vec<GiftDescription>, ExecutionError> {
    let bytes = lots.iter().try_fold(0usize, |bytes, lot| {
        let definition = state.installed.retained.items.get(&lot.definition_pin.id)?;
        bytes
            .checked_add(lot.item_id.capacity())?
            .checked_add(lot.definition_pin.id.capacity())?
            .checked_add(lot.definition_pin.digest.capacity())?
            .checked_add(definition.named.name.heap_bytes()?.checked_mul(4)?)?
            .checked_add(definition.description.heap_bytes()?.checked_mul(4)?)?
            .checked_add(definition.unit_value.heap_bytes()?)?
            .checked_add(384)
    }).ok_or(ExecutionError::Capacity)?;
    storage.resize(storage.bytes().checked_add(bytes).ok_or(ExecutionError::Capacity)?)?;
    lots.iter().map(|lot| {
        let definition = state.installed.retained.items.get(&lot.definition_pin.id)
            .filter(|definition| definition.pin == lot.definition_pin)
            .ok_or(ExecutionError::Invariant)?;
        Ok(GiftDescription {
            name: definition.named.name.clone(),
            description: definition.description.clone().unwrap_or_default(),
            unit_value: definition.unit_value.clone(),
        })
    }).collect()
}

pub(crate) fn stage_shown_goods(
    core: &mut CoreMutation<'_>,
    presentation: &GiftPresentation,
    receiver: &str,
    storage: &mut ByteReservation,
) -> Result<StagedOccurrence, ExecutionError> {
    #[derive(serde::Serialize)]
    struct Notice<'a> {
        family: &'static str,
        #[serde(flatten)]
        presentation: &'a GiftPresentation,
        descriptions: GiftDescriptions,
        status: &'static str,
    }
    let mut description_storage = core.journal.budget.reserve(0)?;
    let descriptions = GiftDescriptions {
        offered: describe_gift_lots(core.state, &presentation.offered, &mut description_storage)?,
        requested: Vec::new(),
    };
    let mut narration = JsText::from(GIFT_COPY.show_received);
    append_gift_lots(&mut narration, &presentation.offered, &descriptions.offered)?;
    narration.push_str(".");
    let body = Notice {
        family: "item-presentation",
        presentation,
        descriptions,
        // Stored evidence has no consent life or pending reply.
        status: "ended",
    };
    let bytes = crate::encoding::json_record_len(&body).map_err(|_| ExecutionError::Invariant)?;
    let bound = bytes.checked_mul(3)
        .and_then(|size| size.checked_add(1536))
        .ok_or(ExecutionError::Capacity)?;
    let _encoded = core.journal.budget.reserve(bound)?;
    let serialized = crate::encoding::json_record(&body).map_err(|_| ExecutionError::Invariant)?;
    let mut data = IndexMap::new();
    data.insert("personalAgreement".into(), EventScalar::Boolean(true));
    data.insert("agreement".into(), EventScalar::Text(serialized.into()));
    storage.resize(storage.bytes().checked_add(narration.storage_bytes())
        .ok_or(ExecutionError::Capacity)?)?;
    core.stage_event(EventEmissionIntent {
        event_type: "item-shown".into(),
        text: EmissionText::Narration(gift_narration(&presentation.offerer_id, narration)),
        audience: AudienceSelection::Explicit(vec![receiver.into()]),
        source_id: Some(presentation.offerer_id.clone()),
        target_id: Some(presentation.recipient_id.clone()),
        data: Some(data),
        scope: EventScope::Private,
        origin: None,
        exposure: None,
    })
}

pub(crate) fn gift_terms(
    template: &str,
    offer: &GiftOffer,
    descriptions: &GiftDescriptions,
) -> Result<JsText, ExecutionError> {
    let (before, after) = template
        .split_once("{terms}")
        .ok_or(ExecutionError::Invariant)?;
    let mut text = JsText::from(before);
    append_gift_exchange(&mut text, offer, descriptions)?;
    text.push_str(after);
    Ok(text)
}

pub(crate) fn append_gift_exchange(
    text: &mut JsText,
    offer: &GiftOffer,
    descriptions: &GiftDescriptions,
) -> Result<(), ExecutionError> {
    append_gift_lots(text, &offer.offered, &descriptions.offered)?;
    if !offer.requested.is_empty() {
        text.push_str(GIFT_COPY.reciprocal_separator);
        append_gift_lots(text, &offer.requested, &descriptions.requested)?;
    }
    Ok(())
}

pub(crate) fn append_gift_lots(
    text: &mut JsText,
    lots: &[GiftLot],
    descriptions: &[GiftDescription],
) -> Result<(), ExecutionError> {
    if lots.len() != descriptions.len() {
        return Err(ExecutionError::Invariant);
    }
    for (index, (lot, description)) in lots.iter().zip(descriptions).enumerate() {
        if index != 0 {
            text.push_str(", ");
        }
        text.push_str(&lot.quantity.to_string());
        text.push_str(" ");
        text.push_text(&description.name);
    }
    Ok(())
}

pub(crate) fn gift_narration(actor: &str, suffix: JsText) -> Narration {
    Narration {
        parts: vec![
            NarrationPart::Participant {
                entity_id: actor.into(),
                role: PersonRole::Subject,
                article: None,
            },
            NarrationPart::Literal(" ".into()),
            NarrationPart::Literal(suffix),
        ],
    }
}

pub(crate) enum GiftMessenger<'a> {
    Person {
        source: &'a str,
        target: &'a str,
        verb: &'static str,
        settlement: Option<(&'a str, &'a [String])>,
    },
    Expiry,
    Lapse,
    OwnEnding { target: &'a str },
    Unavailable { target: &'a str },
}

pub(crate) fn stage_gift_notice(
    core: &mut CoreMutation<'_>,
    offer: &GiftOffer,
    descriptions: &GiftDescriptions,
    receiver: &str,
    kind: &'static str,
    messenger: GiftMessenger<'_>,
) -> Result<StagedOccurrence, ExecutionError> {
    let pending = kind == "item-offered";
    #[derive(serde::Serialize)]
    struct Notice<'a> {
        family: &'static str,
        #[serde(flatten)]
        offer: &'a GiftOffer,
        descriptions: &'a GiftDescriptions,
        status: &'static str,
        #[serde(skip_serializing_if = "Option::is_none")]
        cause: Option<&'a str>,
        #[serde(skip_serializing_if = "Option::is_none")]
        settlement: Option<crate::handover::GiftSettlementRef<'a>>,
    }
    let body = Notice {
        family: "item-offer",
        offer,
        descriptions,
        status: if pending { "pending" } else { "ended" },
        cause: (!pending).then_some(if matches!(&messenger, GiftMessenger::OwnEnding { .. }) {
            "own-ending"
        } else {
            kind
        }),
        settlement: match &messenger {
            GiftMessenger::Person { settlement: Some((operation, items)), .. } =>
                Some(crate::handover::GiftSettlementRef { operation, items }),
            _ => None,
        },
    };
    let bytes = crate::encoding::json_record_len(&body).map_err(|_| ExecutionError::Invariant)?;
    let _storage = core.journal.budget.reserve(
        bytes
            .checked_mul(3)
            .and_then(|size| size.checked_add(1536))
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let serialized = crate::encoding::json_record(&body).map_err(|_| ExecutionError::Invariant)?;
    let mut data = IndexMap::new();
    data.insert("offerId".into(), EventScalar::Text(offer.id.clone().into()));
    data.insert(
        "offerRevision".into(),
        EventScalar::Number(offer.revision as f64),
    );
    data.insert("personalAgreement".into(), EventScalar::Boolean(true));
    data.insert(
        "importance".into(),
        EventScalar::Number(
            core.state
                .installed
                .experience_settings
                .protected_importance,
        ),
    );
    data.insert("agreement".into(), EventScalar::Text(serialized.into()));
    let trigger = pending && receiver == offer.recipient_id;
    data.insert("semanticTrigger".into(), EventScalar::Boolean(trigger));
    data.insert(
        "urgency".into(),
        EventScalar::Number(if trigger { 4.0 } else { 0.0 }),
    );
    let (text, source_id, target_id) = match messenger {
        GiftMessenger::Person {
            source,
            target,
            verb,
            ..
        } => {
            let template = GIFT_COPY.participant_exchange.replace("{verb}", verb);
            let text = gift_terms(&template, offer, descriptions)?;
            (gift_narration(source, text), source, Some(target.into()))
        }
        GiftMessenger::OwnEnding { target } | GiftMessenger::Unavailable { target } => (
            Narration {
                parts: vec![NarrationPart::Literal(
                    (if kind == "offer-own-ending" { GIFT_COPY.own_ending } else { GIFT_COPY.unavailable }).into(),
                )],
            },
            receiver,
            Some(target.into()),
        ),
        GiftMessenger::Expiry | GiftMessenger::Lapse => {
            let copy = if matches!(messenger, GiftMessenger::Expiry) {
                GIFT_COPY.deadline
            } else {
                GIFT_COPY.lapsed
            };
            let template = format!("{copy} {{terms}}");
            (
                Narration {
                    parts: vec![NarrationPart::Literal(gift_terms(
                        &template,
                        offer,
                        descriptions,
                    )?)],
                },
                receiver,
                None,
            )
        }
    };
    core.stage_event(EventEmissionIntent {
        event_type: kind.into(),
        text: EmissionText::Narration(text),
        audience: AudienceSelection::Explicit(vec![receiver.into()]),
        source_id: Some(source_id.into()),
        target_id,
        data: Some(data),
        scope: EventScope::Private,
        origin: None,
        exposure: None,
    })
}
