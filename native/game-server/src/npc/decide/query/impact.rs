//! Operational grants are read only for one explicitly requested, received
//! structure. The normal situation catalogue never asks for asset authority.
use super::*;
use crate::boot::CurrentServer;
use openlegend_simulation::{
    encoding::json_record_len,
    runtime::{RuntimeError, RuntimeNpcImpactDraft},
};
use serde::ser::SerializeStruct;

#[derive(Default)]
pub(in crate::npc::decide) struct ImpactOptions {
    drafts: Vec<RuntimeNpcImpactDraft>,
    _custody: Option<ByteReservation>,
}

impl ImpactOptions {
    pub(super) fn actions(&self) -> impl Iterator<Item = &str> {
        self.drafts.iter().map(RuntimeNpcImpactDraft::action_id)
    }

    pub(super) fn bind(
        self, binding: &mut RuntimeNpcBindingRequest, current: &mut RuntimeNpcRead,
    ) -> Result<(), CallFailure> {
        for draft in self.drafts {
            binding.bind_npc_impact(current, draft).map_err(super::super::prepare::packet_failure)?;
        }
        Ok(())
    }

    pub(super) fn limit(&mut self, remaining: &mut u64) {
        self.drafts.truncate((*remaining).try_into().unwrap_or(usize::MAX));
        *remaining = remaining.saturating_sub(self.drafts.len() as u64);
    }

    pub(super) fn trim(&mut self, mut excess: usize) -> Result<usize, CallFailure> {
        while excess != 0 {
            let Some(draft) = self.drafts.pop() else { break; };
            let bytes = json_record_len(&Offer(&draft)).map_err(|_| CallFailure::Invalid)?;
            excess = excess.saturating_sub(bytes + usize::from(!self.drafts.is_empty()));
        }
        Ok(excess)
    }
}

struct Offer<'a>(&'a RuntimeNpcImpactDraft);

impl Serialize for Offer<'_> {
    fn serialize<S: serde::Serializer>(&self, out: S) -> Result<S::Ok, S::Error> {
        let mut value = out.serialize_struct("Option", 3)?;
        value.serialize_field("actionId", self.0.action_id())?;
        value.serialize_field("description", &self.0.description())?;
        value.serialize_field("mode", "replace")?;
        value.end()
    }
}

struct Choices<'a>(&'a [RuntimeNpcImpactDraft]);

impl Serialize for Choices<'_> {
    fn serialize<S: serde::Serializer>(&self, out: S) -> Result<S::Ok, S::Error> {
        let mut values = out.serialize_seq(Some(self.0.len()))?;
        for draft in self.0 {
            values.serialize_element(&Offer(draft))?;
        }
        values.end()
    }
}

impl Serialize for ImpactOptions {
    fn serialize<S: serde::Serializer>(&self, out: S) -> Result<S::Ok, S::Error> {
        let mut value = out.serialize_struct("StructuralImpact", 2)?;
        value.serialize_field("status", if self.drafts.is_empty() { "unavailable" } else { "ready" })?;
        value.serialize_field("choices", &Choices(&self.drafts))?;
        value.end()
    }
}

pub(in crate::npc::decide) async fn prepare_impact(
    game: &std::sync::Arc<CurrentServer>, questions: &[SqlCell],
    binding: &RuntimeNpcBindingRequest, original: &RuntimeNpcRead, current: &RuntimeNpcRead,
    policy: &SceneAttentionPolicy,
) -> Result<Option<(usize, ImpactOptions)>, CallFailure> {
    let Some((index, query)) = questions.iter().enumerate().find(|(_, query)|
        query.get("kind").and_then(SqlCell::as_str) == Some("structural-impact"))
    else { return Ok(None); };
    let anchor = query.get("target").and_then(SqlCell::as_str).ok_or(CallFailure::Invalid)?;
    let Some(read) = binding.select_npc_impact(original, current, anchor, game.host.budget())
        .map_err(super::super::prepare::packet_failure)?
    else { return Ok(None); };
    let materials = game.store.gate_authority(game.world_id(), read.assembly_id()).await
        .map_err(|error| CallFailure::World(error.into()))?;
    let maximum = usize::try_from(policy.query_visits).map_err(|_| CallFailure::Invalid)?;
    let host = game.clone();
    let (drafts, custody) = game.world.capture(move |session| {
        let budget = host.host.budget();
        let structures = session.structure_scene()?;
        let spatial = host.spatial.current(structures.as_ref(), budget)
            .map_err(RuntimeError::application_refused)?;
        Ok(session.prepare_npc_impact_detail(&read, maximum, materials,
            |queries| spatial.compute(queries, budget).map(|answer| answer.into_parts())
                .map_err(RuntimeError::application_refused))?)
    }).await.map_err(CallFailure::World)?;
    Ok(Some((index, ImpactOptions { drafts, _custody: Some(custody) })))
}
