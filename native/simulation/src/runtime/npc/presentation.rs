//! Narrow loans from a detached, funded NPC read. The original native grants
//! and executable choices remain with the response ticket.

use super::{RuntimeError, RuntimeNpcRead, failure};
use crate::{
    attention::SceneAttentionPolicy,
    capture::PreparedNpcRead,
    experience::AwarenessSourceBody,
    reception::{ObservedBody, SensoryFacet},
    state::Named,
    text::JsText,
};

pub struct RuntimeNpcPresentedBody<'a> {
    pub source_id: &'a str,
    pub lease_id: &'a str,
    pub name: &'a Named,
    pub observed: Option<RuntimeNpcObservedBody<'a>>,
    pub(in crate::runtime) track: Option<&'a str>,
}

pub struct RuntimeNpcObservedBody<'a> {
    pub body: &'a ObservedBody,
    pub value_measured_from: f64,
    pub value_measured_through: f64,
    pub value_acquired_at: f64,
    pub confirmed_through: f64,
}

pub struct RuntimeNpcCoarseSighting<'a> {
    pub category: &'a JsText,
    pub outward: &'a [String; 4],
    pub acquired_at: f64,
    pub confirmed_through: f64,
}

pub struct RuntimeNpcThoughtObject<'a> {
    pub name: &'a Named,
    pub category: Option<&'a Named>,
}

impl RuntimeNpcRead {
    pub fn scene_attention_policy(&self) -> &SceneAttentionPolicy {
        &self.installed.attention.value().scene
    }

    /// Borrow descriptions from the same current sight cut as detailed bodies.
    /// This bounded pass adds no acquisition, identity, or executable target.
    pub fn coarse_sight(&self) -> impl Iterator<Item = RuntimeNpcCoarseSighting<'_>> {
        let selection = self.preparation.as_ref().map(|prepared| prepared.selection());
        let visits = usize::try_from(self.scene_attention_policy().node_visits).unwrap_or(usize::MAX);
        (0..self.read.perception.bodies.len().min(visits)).filter_map(move |ordinal| {
            if selection?.contains_body(ordinal) {
                return None;
            }
            let sight = self.presented_body(ordinal)?.observed?;
            Some(RuntimeNpcCoarseSighting {
                category: &sight.body.label.as_ref()?.name,
                outward: &sight.body.outward,
                acquired_at: sight.value_acquired_at,
                confirmed_through: sight.confirmed_through,
            })
        })
    }

    /// Read the body facet once for an already-selected object. Only its
    /// acquired visible subtype can supply an installed category.
    pub fn thought_object(&self, ordinal: usize) -> Option<RuntimeNpcThoughtObject<'_>> {
        if !self
            .preparation
            .as_ref()?
            .selection()
            .contains_body(ordinal)
        {
            return None;
        }
        let body = self.read.perception.bodies.get(ordinal)?;
        let observed = crate::capture::npc_thoughts::observed_body(&self.read.perception, body)?;
        Some(RuntimeNpcThoughtObject {
            name: body.name.name(),
            category: crate::capture::npc_thoughts::observed_category(&self.installed, observed)
                .map(|definition| &definition.named),
        })
    }

    pub fn thought_next_day(&self, at: f64) -> Option<(f64, f64)> {
        crate::time::local_clock::next_local_day(
            at,
            self.installed.status_policy.clock_offset_hours,
        )
    }

    /// The already selected body may supply an acquired interpretation
    /// subject independently of its current physical reference.
    pub fn has_interpretation_subject(&self, ordinal: usize) -> bool {
        self.reference_facts
            .bodies
            .get(ordinal)
            .and_then(|body| body.subject.as_ref())
            .is_some_and(|identity| identity.interpretation_identity())
    }

    pub fn selected_body_ordinals(&self) -> Result<&[usize], RuntimeError> {
        self.preparation
            .as_ref()
            .map(|prepared| prepared.selection().body_ordinals())
            .ok_or_else(|| failure("NPC body selection is unavailable"))
    }

    /// Only native role ordinals and positively sighted body ordinals leave
    /// the read. An absent body ordinal represents the observer's own role.
    pub fn event_participants(
        &self, inventory: usize, row: usize,
    ) -> impl Iterator<Item = (&'static str, Option<usize>)> + '_ {
        self.candidates()
            .and_then(|candidates| candidates.selection().events())
            .filter(move |links| links.inventory == inventory)
            .into_iter()
            .flat_map(|links| links.links.iter())
            .filter(move |link| link.row == row)
            .map(|link| (link.role, link.body))
    }

    pub fn event_participant_count(&self) -> usize {
        self.candidates()
            .and_then(|candidates| candidates.selection().events())
            .map_or(0, |links| links.links.len())
    }

    /// Read the same native body range and first body facet used by the
    /// bridge formatter. No field or backing survives the captured read.
    pub fn presented_body(&self, ordinal: usize) -> Option<RuntimeNpcPresentedBody<'_>> {
        let perception = &self.read.perception;
        let body = perception.bodies.get(ordinal)?;
        let end = body.first.checked_add(body.count)?;
        let fields = perception.evidence.cut().current.get(body.first..end)?;
        let body_facet = fields.iter().find_map(|facet| match &facet.value {
            SensoryFacet::Body { body } => Some((facet, body)),
            _ => None,
        });
        let observed = body_facet.map(|(facet, body)| RuntimeNpcObservedBody {
            body,
            value_measured_from: facet.value_measured_from,
            value_measured_through: facet.value_measured_through,
            value_acquired_at: facet.value_acquired_at,
            confirmed_through: facet.confirmed_through,
        });
        Some(RuntimeNpcPresentedBody {
            source_id: &body.source_id,
            lease_id: &body.lease_id,
            name: body.name.name(),
            observed,
            track: body_facet.map(|(facet, _)| facet.exposure.track.as_str()),
        })
    }

    /// Use the existing decision sight batch. Recall and untested bodies
    /// have no current-sight result, even when an earlier observation lasts.
    pub fn body_sight(&self, ordinal: usize) -> Option<bool> {
        let PreparedNpcRead::Offers(prepared) = self.preparation.as_ref()? else {
            return None;
        };
        let body = self.read.perception.bodies.get(ordinal)?;
        if body.source_id == self.read.perception.actor_id {
            return None;
        }
        prepared.body_sight(ordinal)
    }

    /// Find a recorded speaker's body ordinal using its acquired lease and
    /// life. The caller still checks which bodies the decision presents.
    pub fn current_source_body_ordinal(&self, source: &AwarenessSourceBody) -> Option<usize> {
        self.read.perception.bodies.iter().position(|body| {
            body.source_id == source.entity_id
                && Some(body.lease_id.as_str()) == source.lease_id.as_deref()
                && body.physical_life == Some(source.physical_life)
        })
    }
}
