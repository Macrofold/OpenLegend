//! Project actions for a boundary in the player's current observations.
use super::*;
use std::sync::Arc;
use openlegend_simulation::{
    assembly::{gate::GateIntent, impact::ImpactIntent},
    construction_gather::MaterialGrants,
    geometry::{GeometryAnswers, GeometryQueries},
    host::ByteReservation,
    reception::SensoryFacet,
    worlds::base_observed::{BoundaryRole, ObservedAssembly},
};

#[derive(Serialize, Deserialize)]
pub(crate) struct Selection {
    pub scope: String,
    pub contact: String,
    pub intent: GateIntent,
}

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct ImpactSelection {
    pub scope: String,
    pub contact: String,
    pub revision: u64,
    pub intent: ImpactIntent,
}

pub(super) enum StructureMenu {
    Ready(Bytes),
    NeedImpactAuthority(String, ByteReservation),
}

pub(super) fn render(
    session: &NativeWorldSession,
    scope: &crate::authority::RequestScope,
    issuer: &crate::player_references::ReferenceIssuer,
    selected: &str,
    controlling: bool,
    materials: Option<Arc<MaterialGrants>>,
    compute: impl FnOnce(&GeometryQueries) -> Result<(GeometryAnswers, ByteReservation), RuntimeError>,
    budget: &ByteBudget,
) -> Result<Option<StructureMenu>, RuntimeError> {
    let references = issuer
        .scoped(scope)
        .map_err(RuntimeError::application_refused)?;
    let mut response = None;
    let mut compute = Some(compute);
    session.with_player_contacts(&scope.account_id, &scope.actor_id, |body| {
        let Some(SensoryFacet::Body { body: detail }) = body.body_facet().map(|facet| &facet.value)
        else {
            return false;
        };
        let Some(ObservedAssembly::GroundedBoundary {
            revision, parts, family_id, ..
        }) = &detail.assembly
        else {
            return false;
        };
        let contact = references.contact(
            body.source_id,
            body.physical_life.unwrap_or(0),
            body.lease_id,
        );
        match contact {
            Ok(contact) if contact != selected => false,
            Ok(_) => {
                response = Some((|| {
                    if materials.is_none() && session.has_impact_choices(family_id)? {
                        let custody = budget.reserve(body.source_id.len())?;
                        return Ok(StructureMenu::NeedImpactAuthority(body.source_id.into(), custody));
                    }
                    choices(session, scope, issuer, selected, body.source_id, *revision, parts,
                        controlling, materials.clone(),
                        compute.take().ok_or_else(|| RuntimeError::application_refused("Boundary menu is no longer current."))?,
                        budget,
                    ).map(StructureMenu::Ready)
                })());
                true
            }
            Err(error) => {
                response = Some(Err(RuntimeError::application_refused(error)));
                true
            }
        }
    })?;
    response.transpose()
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Command {
    #[serde(rename = "type")]
    kind: &'static str,
    gate_choice: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct ImpactCommand {
    #[serde(rename = "type")]
    kind: &'static str,
    impact_choice: String,
}

fn choices(
    session: &NativeWorldSession,
    scope: &crate::authority::RequestScope,
    issuer: &crate::player_references::ReferenceIssuer,
    selected: &str,
    root: &str,
    revision: u64,
    parts: &[openlegend_simulation::worlds::base_observed::BoundaryPart],
    controlling: bool,
    materials: Option<Arc<MaterialGrants>>,
    compute: impl FnOnce(&GeometryQueries) -> Result<(GeometryAnswers, ByteReservation), RuntimeError>,
    budget: &ByteBudget,
) -> Result<Bytes, RuntimeError> {
    const CATEGORY: &str = "Construction";
    let key = scope.key().map_err(RuntimeError::application_refused)?;
    let reason = preparation::action_blocker(controlling, session.clock()?.paused);
    let gates = parts.iter().filter(|part| part.role == BoundaryRole::Gate).count();
    let count = gates.checked_mul(3).ok_or(CapacityError)?;
    let bytes = count
        .checked_mul(3 * crate::player_references::PRIVATE_CURSOR_BYTES)
        .ok_or(CapacityError)?;
    let mut batch = resources::Batch::prepare(CATEGORY, count, bytes, budget)?;
    session.with_gate_offers(
        &scope.account_id,
        &scope.actor_id,
        root,
        revision,
        |offer| {
            let selection = Selection {
                scope: key.clone(),
                contact: selected.to_owned(),
                intent: offer.intent,
            };
            let token = issuer
                .seal_gate_choice(&selection)
                .ok_or_else(|| RuntimeError::application_refused("gate reference unavailable"))?;
            let id = format!("gate-{revision}-{}", batch.choices.len());
            let label = JsText::from(offer.label);
            batch.choices.push(resources::Choice {
                id,
                label: label.clone(),
                description: label.clone(),
                category: CATEGORY.into(),
                keywords: [label, CATEGORY.into()],
                target_id: selected.into(),
                item_id: None,
                pickup_limit: None,
                enabled: reason.is_none(),
                reason: reason.map(JsText::from),
                facts: None,
                intent: resources::Intent::Gate {
                    command: Command {
                        kind: "operate-gate",
                        gate_choice: token,
                    },
                },
            });
            Ok(())
        },
    )?;
    if let Some(materials) = materials {
        session.with_impact_offers(&scope.account_id, &scope.actor_id, root, revision, parts, materials, compute,
            |offer| {
                let id = format!("impact-{revision}-{}", batch.choices.len());
                let selection = ImpactSelection {
                    scope: key.clone(), contact: selected.to_owned(), revision, intent: offer.intent,
                };
                let text_bytes = offer.label.len() + offer.part.storage_bytes() + offer.tool.storage_bytes()
                    + offer.condition.map_or(0, str::len) + offer.exposure.map_or(0, str::len);
                batch.reserve_extra(3 * crate::player_references::PRIVATE_CURSOR_BYTES + 4 * text_bytes)?;
                let token = issuer.seal_impact_choice(&selection)
                    .ok_or_else(|| RuntimeError::application_refused("Structural impact reference unavailable."))?;
                let label = JsText::from(format!("{} · {} · {}", offer.label,
                    offer.part.as_unicode().unwrap_or(""), offer.tool.as_unicode().unwrap_or("")));
                let description = offer.exposure.map(JsText::from).unwrap_or_else(|| label.clone());
                batch.choices.push(resources::Choice {
                    id, label: label.clone(), description, category: CATEGORY.into(),
                    keywords: [label, CATEGORY.into()], target_id: selected.into(),
                    item_id: None, pickup_limit: None, enabled: reason.is_none(),
                    reason: reason.map(JsText::from),
                    facts: offer.condition.map(|condition| [("condition", JsText::from(condition))]),
                    intent: resources::Intent::Impact {
                        command: ImpactCommand { kind: "impact-boundary", impact_choice: token },
                    },
                });
                Ok(())
            },
        )?;
    }
    batch.render(session.accepted_progress()?.sequence, budget)
}

pub(crate) fn current_impact(
    session: &NativeWorldSession, scope: &RequestScope, issuer: &crate::player_references::ReferenceIssuer,
    selection: &ImpactSelection,
) -> Result<bool, RuntimeError> {
    let references = issuer.scoped(scope).map_err(RuntimeError::application_refused)?;
    let mut found = false;
    let mut error = None;
    session.with_player_contacts(&scope.account_id, &scope.actor_id, |body| {
        if body.source_id != selection.intent.assembly_id { return false; }
        match references.contact(body.source_id, body.physical_life.unwrap_or(0), body.lease_id) {
            Ok(token) if token == selection.contact => {
                let Some(SensoryFacet::Body { body: detail }) = body.body_facet().map(|facet| &facet.value)
                else { return true; };
                found = matches!(&detail.assembly, Some(ObservedAssembly::GroundedBoundary { revision, parts, .. })
                    if *revision == selection.revision && parts.iter().any(|part| part.id == selection.intent.item_id));
                true
            }
            Ok(_) => false,
            Err(problem) => {
                error = Some(problem);
                true
            }
        }
    })?;
    if let Some(problem) = error { return Err(RuntimeError::application_refused(problem)); }
    Ok(found)
}
