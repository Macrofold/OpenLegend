//! The only NPC structural offer is made in a deliberately selected detail
//! query. Carry the actor's exact current body proof through the targeted read.
use super::*;
use crate::{
    capture::npc_candidates::PreparedNpcOffer,
    construction_gather::MaterialGrants,
    geometry::{GeometryAnswers, GeometryQueries},
    host::retained_size::HeapBytes,
    reception::CurrentBodyReadScope,
    runtime::RuntimeImpactOffer,
    worlds::{InstalledEvidenceMeaning, base_observed::{BoundaryPart, ObservedAssembly}},
};

pub struct RuntimeNpcImpactRead {
    actor: String,
    life: u64,
    generation: u64,
    root: String,
    lease: String,
    revision: u64,
    parts: Vec<BoundaryPart>,
    _custody: ByteReservation,
}

impl RuntimeNpcImpactRead {
    /// The server uses only this root for its targeted operational grant read.
    pub fn assembly_id(&self) -> &str { &self.root }
}

pub struct RuntimeNpcImpactDraft {
    pub(super) offer: PreparedNpcOffer,
}

impl RuntimeNpcImpactDraft {
    pub fn action_id(&self) -> &str { &self.offer.id }
    pub fn description(&self) -> Option<&crate::text::JsText> { self.offer.description.as_ref() }
}

impl RuntimeNpcBindingRequest {
    pub fn select_npc_impact(
        &self, original: &RuntimeNpcRead, current: &RuntimeNpcRead, anchor: &str, budget: &ByteBudget,
    ) -> Result<Option<RuntimeNpcImpactRead>, RuntimeError> {
        let Some(body) = self.received_anchor(original, current, anchor)
            .and_then(|at| original.read.perception.bodies.get(at))
        else { return Ok(None); };
        let Some(observed) = crate::capture::npc_thoughts::observed_body(&original.read.perception, body)
        else { return Ok(None); };
        let Some(ObservedAssembly::GroundedBoundary { revision, parts, .. }) = &observed.assembly
        else { return Ok(None); };
        if !current.read.perception.bodies.iter().any(|candidate|
            candidate.source_id == body.source_id && candidate.lease_id == body.lease_id)
        {
            return Ok(None);
        }
        let actor = &current.read.perception.actor_id;
        let bytes = parts.heap_bytes().and_then(|bytes| bytes.checked_add(
            size_of::<RuntimeNpcImpactRead>() + actor.len() + body.source_id.len() + body.lease_id.len()
        )).ok_or(CapacityError)?;
        Ok(Some(RuntimeNpcImpactRead {
            _custody: budget.reserve(bytes)?,
            actor: actor.clone(),
            life: current.read.perception.evidence.cut().observer.physical_life,
            generation: current.host_generation,
            root: body.source_id.clone(),
            lease: body.lease_id.clone(),
            revision: *revision,
            parts: parts.clone(),
        }))
    }
}

impl NativeWorldSession {
    pub fn prepare_npc_impact_detail(
        &self, read: &RuntimeNpcImpactRead, maximum: usize, materials: Arc<MaterialGrants>,
        compute: impl FnOnce(&GeometryQueries) -> Result<(GeometryAnswers, ByteReservation), RuntimeError>,
    ) -> Result<(Vec<RuntimeNpcImpactDraft>, ByteReservation), RuntimeError> {
        let mut custody = self.budget.reserve(0)?;
        let mut drafts = Vec::new();
        if maximum == 0 || !self.work_is_current(read.generation) {
            return Ok((drafts, custody));
        }
        let simulation = self.session.accepted().map_err(failure)?;
        let state = &simulation.state;
        if state.physical.header.paused
            || !state.physical.entities.get(&read.actor).is_some_and(|actor|
                actor.physical_life() == Some(read.life)
                    && actor.actor.as_ref().is_some_and(|actor| actor.controller == "npc"))
        {
            return Ok((drafts, custody));
        }
        let scope = CurrentBodyReadScope::prepare(
            &state.reception, &state.physical.entities, &state.installed, &state.experience,
            &InstalledEvidenceMeaning, &read.actor,
        ).map_err(failure)?;
        if !scope.map(|scope| scope.native_body(&read.root)).transpose().map_err(failure)?
            .flatten().is_some_and(|body| body.field.id == read.lease)
        {
            return Ok((drafts, custody));
        }
        self.visit_impact_offers(
            state, &read.actor, &read.root, read.revision, &read.parts, materials, compute, |offer| {
                custody.resize(custody.bytes().checked_add(2 * size_of::<RuntimeNpcImpactDraft>())
                    .ok_or(CapacityError)?)?;
                drafts.try_reserve(1).map_err(|_| CapacityError)?;
                drafts.push(prepare_draft(&read.actor, drafts.len(), offer, &self.budget)?);
                Ok(drafts.len() < maximum)
            },
        )?;
        Ok((drafts, custody))
    }
}

fn prepare_draft(
    actor: &str, index: usize, offer: RuntimeImpactOffer<'_>, budget: &ByteBudget,
) -> Result<RuntimeNpcImpactDraft, RuntimeError> {
    let bytes = offer.intent.heap_bytes().ok_or(CapacityError)? + offer.grant.heap_bytes().ok_or(CapacityError)?
        + actor.len() + offer.part.storage_bytes() + offer.tool.storage_bytes() + offer.label.len()
        + offer.condition.map_or(0, str::len) + 1536;
    let storage = budget.reserve(bytes.checked_mul(8).ok_or(CapacityError)?)?;
    let id = format!("structural-impact-{index}");
    let raw = crate::encoding::json_record(&serde_json::json!({
        "type": "impact-boundary", "id": id, "actorId": actor,
        "boundaryImpact": offer.intent, "grant": offer.grant,
    })).map_err(failure)?;
    let command = crate::commands::impact_input(&raw).map_err(failure)?;
    let mut description: crate::text::JsText = offer.label.into();
    description.push_str(" · ");
    description.push_text(offer.part);
    description.push_str(" · ");
    description.push_text(offer.tool);
    if let Some(condition) = offer.condition {
        description.push_str(" · ");
        description.push_str(condition);
    }
    Ok(RuntimeNpcImpactDraft {
        offer: PreparedNpcOffer::structural_impact(id, description, command, storage),
    })
}
