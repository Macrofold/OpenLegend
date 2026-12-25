//! The boundary workspace reads the selected world family, current observed
//! roots and the caller's carried stock. It never stages a change.

use super::*;
use crate::assembly::{
    Assembly, BoundaryRole,
    construction::{BoundaryPlan, catalogue_candidates, with_inspected_lowered},
    family::{BoundaryRules, FamilyRules, GATE_BINDINGS, InstalledFamily},
};
use crate::capture::PlayerObservedBody;
use crate::construction_gather::MaterialGrants;
use crate::execution::ExecutionError;
use crate::geometry::SightRay;
use crate::install::RetainedDefinitions;
use crate::reception::SensoryFacet;
use crate::state::{Bounds, Entity, Placement, SurfacePoint};
use crate::text::JsText;
use crate::values::DefinitionPin;
use crate::worlds::base_observed::ObservedAssembly;
use std::mem::size_of;

#[derive(Deserialize)]
struct Selection {
    boundary: Option<DefinitionPin>,
    suggested: SurfacePoint,
}

/// A selected profile identifies the one installed boundary used in this
/// workspace. The canonical selected pin must match the resolved family.
fn selected_family<'a>(
    installed: &'a RetainedDefinitions,
    budget: &ByteBudget,
) -> Result<Option<(&'a InstalledFamily, &'a BoundaryRules, SurfacePoint)>, RuntimeError> {
    let Some(record) = &installed.construction_profile else {
        return Ok(None);
    };
    let _parse =
        budget.reserve(512 + record.payload().len().checked_mul(2).ok_or(CapacityError)?)?;
    let Some(Selection {
        boundary: Some(pin),
        suggested,
    }) = serde_json::from_str::<Option<Selection>>(record.payload()).map_err(failure)?
    else {
        return Ok(None);
    };
    let selected = installed
        .structures
        .get(&pin.id)
        .filter(|family| family.pin == pin);
    match selected {
        Some(
            family @ InstalledFamily {
                rules: FamilyRules::Boundary(rules),
                ..
            },
        ) => Ok(Some((family, rules, suggested))),
        _ => Err(failure("Invalid selected boundary family")),
    }
}

pub(super) fn boundary_label<'a>(
    definitions: &'a RetainedDefinitions,
    budget: &ByteBudget,
) -> Result<Option<&'a str>, RuntimeError> {
    Ok(selected_family(definitions, budget)?.map(|(_, rules, _)| rules.name.as_str()))
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeBoundaryCatalogue<'a> {
    ok: bool,
    revision: u64,
    /// Absent in a world whose people do not draw buildings.
    #[serde(skip_serializing_if = "Option::is_none")]
    building: Option<BuildingChoices<'a>>,
    #[serde(skip_serializing_if = "Option::is_none")]
    suggested: Option<SurfacePoint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    boundary: Option<BoundaryChoices<'a>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct BoundaryChoices<'a> {
    definition: &'a DefinitionPin,
    name: &'a str,
    description: &'a str,
    help: &'a str,
    authorized: bool,
    post_label: &'a str,
    panel_label: &'a str,
    gate_label: &'a str,
    rail_name: &'a JsText,
    gate_seconds: f64,
    gate_binding_quantity: usize,
    edit_operations: Vec<BoundaryOperation<'a>>,
    post_seconds: f64,
    panel_seconds: f64,
    binding_name: &'a JsText,
    binding_quantity: usize,
    repair: RepairChoice<'a>,
    start_slot: &'static str,
    materials: Vec<BoundaryMaterial<'a>>,
    roots: Vec<BoundaryRoot>,
}

#[derive(Serialize)]
struct BoundaryOperation<'a> {
    operation: &'static str,
    label: &'a str,
    seconds: f64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct RepairChoice<'a> {
    input_name: &'a JsText,
    quantity: u64,
    amount: f64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct BoundaryMaterial<'a> {
    id: &'a str,
    name: &'a JsText,
    role: &'static str,
    quantity: u64,
    available_quantity: u64,
    available_after_replacing: u64,
    eligible: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    reason: Option<&'static str>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct BoundaryRoot {
    id: String,
    name: JsText,
    revision: u64,
    site: SurfacePoint,
    orientation: u8,
    post_slots: Vec<PostSlot>,
    panel_spans: Vec<PanelSpan>,
    gate_spans: Vec<GateSpan>,
    editable_parts: Vec<EditablePart>,
}

#[derive(Serialize)]
struct PostSlot {
    slot: String,
    label: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct PanelSpan {
    from_slot: String,
    to_slot: String,
    label: String,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct GateSpan {
    from_slot: String,
    to_slot: String,
    third_slot: String,
    parking_section_id: String,
    label: String,
}

#[derive(Serialize)]
struct EditablePart {
    id: String,
    name: JsText,
    operation: &'static str,
    released: Vec<ReleasedMaterial>,
}

#[derive(Serialize)]
struct ReleasedMaterial {
    name: JsText,
    quantity: u64,
}

#[derive(Serialize)]
pub struct RuntimeBoundaryShape {
    pub id: String,
    pub role: BoundaryRole,
    #[serde(flatten)]
    pub bounds: Bounds,
}

pub struct RuntimeBoundaryPreview {
    pub shapes: Vec<RuntimeBoundaryShape>,
    _custody: ByteReservation,
}

/// What a client needs to draw a plan at real sizes. The server still decides
/// whether the plan can be built.
#[derive(Serialize)]
struct BuildingChoices<'a> {
    definition: &'a DefinitionPin,
    name: &'a str,
    description: &'a str,
    sizes: &'a crate::assembly::building::Sizes,
    view: f64,
}

/// A world that draws buildings installs one family of them.
fn building_choices(installed: &RetainedDefinitions) -> Option<BuildingChoices<'_>> {
    installed.structures.values().find_map(|family| match &family.rules {
        FamilyRules::Building(rules) => Some(BuildingChoices {
            definition: &family.pin,
            name: &rules.name,
            description: &rules.description,
            sizes: &rules.sizes,
            view: rules.work.view,
        }),
        _ => None,
    })
}

fn material_rows<'a>(
    state: &'a crate::simulation::SimulationState,
    actor: &'a Entity,
    rules: &BoundaryRules,
    budget: &ByteBudget,
    storage: &mut ByteReservation,
) -> Result<Vec<BoundaryMaterial<'a>>, RuntimeError> {
    let definitions = [
        ("post", BoundaryRole::Post),
        ("gate-post", BoundaryRole::GatePost),
        ("panel", BoundaryRole::Panel),
        ("access-panel", BoundaryRole::AccessPanel),
        ("gate", BoundaryRole::Gate),
        ("rail", BoundaryRole::FirstRail),
        ("binding", BoundaryRole::Binding),
    ];
    let mut materials = Vec::new();
    state
        .inventory
        .visit_owned_until(
            &state.physical.entities,
            &actor.id,
            &actor.id,
            &mut |entity, _| {
                let Some(lot) = entity
                    .item
                    .as_ref()
                    .filter(|lot| lot.assembly_claim.is_none())
                else {
                    return Ok(false);
                };
                if entity.retirement.is_some() {
                    return Ok(false);
                }
                let direct = entity.container.is_none()
                    && matches!(&entity.placement,
            Some(Placement::Contained { parent_entity_id, .. }) if parent_entity_id == &actor.id);
                let held = state.physical.holds.quantity(&entity.id);
                let mut add = |role: &'static str| -> Result<(), ExecutionError> {
                    let remaining = state
                        .physical
                        .holds
                        .quantity_after_replacement(&entity.id, actor, budget)?;
                    let available = lot.quantity.saturating_sub(remaining);
                    storage.resize(
                        storage
                            .bytes()
                            .checked_add(2 * size_of::<BoundaryMaterial>())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    materials
                        .try_reserve(1)
                        .map_err(|_| ExecutionError::Capacity)?;
                    materials.push(BoundaryMaterial {
                        id: &entity.id,
                        name: &entity.name,
                        role,
                        quantity: lot.quantity,
                        available_quantity: lot.quantity.saturating_sub(held),
                        available_after_replacing: available,
                        eligible: available != 0,
                        reason: crate::property::disclosed_claim(entity, &actor.id, true)
                            .map(|_| crate::property::known_claim()),
                    });
                    Ok(())
                };
                if direct {
                    for (role, pinned_role) in definitions {
                        if &lot.definition_pin == rules.roles.for_role(pinned_role) {
                            add(role)?;
                        }
                    }
                    if lot.definition_pin == rules.repair.input {
                        add("repair-input")?;
                    }
                }
                if rules.post_tools.contains(&lot.definition_pin) {
                    add("tool")?;
                }
                if rules.repair.tool_definitions.contains(&lot.definition_pin) {
                    add("repair-tool")?;
                }
                Ok(false)
            },
        )
        .map_err(failure)?;
    Ok(materials)
}

impl NativeWorldSession {
    /// Reuse the actor's accepted inventory inspection to resolve a single
    /// lowered-part reference. The caller has already resolved the observed
    /// root through the account's current scoped contact.
    pub fn visit_inspected_boundary_lowered(
        &self,
        account: &str,
        actor: &str,
        root_id: &str,
        mut visit: impl FnMut(&str) -> bool,
    ) -> Result<(), RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation.require_player_owner(account, actor).map_err(failure)?;
        let _lease = self.session.fence().begin_publication().map_err(failure)?;
        let state = &simulation.state;
        let Some(root) = state.physical.entities.get(root_id) else { return Ok(()); };
        with_inspected_lowered(state, actor, root, &self.budget, |id, _| visit(id)).map_err(failure)
    }

    /// Publish one bounded snapshot of the actual boundary choices available
    /// to the controlled character. View references must remain opaque.
    pub fn with_boundary_catalogue<T>(
        &self,
        account: &str,
        actor: &str,
        grants: &MaterialGrants,
        site_visible: impl FnOnce(&SightRay) -> Result<bool, RuntimeError>,
        root_refs: impl Fn(&PlayerObservedBody<'_>) -> Result<(String, String), RuntimeError>,
        part_ref: impl Fn(&str, &str) -> Result<String, RuntimeError>,
        publish: impl FnOnce(RuntimeBoundaryCatalogue<'_>) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let _lease = self.session.fence().begin_publication().map_err(failure)?;
        let state = &simulation.state;
        let revision = state.accepted_cut;
        let installed = &state.installed.retained;
        let Some((family, rules, proposal)) = selected_family(installed, &self.budget)? else {
            return publish(RuntimeBoundaryCatalogue {
                ok: true,
                revision,
                building: building_choices(installed),
                suggested: None,
                boundary: None,
            });
        };
        let entity = state
            .physical
            .entities
            .get(actor)
            .ok_or_else(|| failure("Character unavailable"))?;
        let authorized = grants.ordinary()
            && entity.actively_participates()
            && installed
                .item_handling_read
                .can_handle(&entity.body_profile().id)
            && entity
                .actor
                .as_ref()
                .is_some_and(|body| body.alive && !body.incapacitated);
        let suggested = match crate::hearth::site::sight_to_site(
            &state.installed,
            entity,
            &proposal,
            &self.budget,
        )
        .map_err(failure)?
        {
            Some(ray) if site_visible(&ray)? => Some(proposal),
            _ => entity.supported_position(),
        };
        let mut storage = self.budget.reserve(4096)?;
        let mut roots = Vec::new();
        let mut refusal = None;
        if authorized {
            simulation
                .visit_accepted_player_contacts(account, actor, &self.budget, |body| {
                    match boundary_root(
                        state,
                        actor,
                        &body,
                        family,
                        rules,
                        &self.budget,
                        &mut storage,
                        &root_refs,
                        &part_ref,
                    ) {
                        Ok(Some(root)) => roots.push(root),
                        Ok(None) => (),
                        Err(error) => {
                            refusal = Some(error);
                            return true;
                        }
                    }
                    false
                })
                .map_err(failure)?;
        }
        if let Some(error) = refusal {
            return Err(error);
        }
        let materials = if authorized {
            material_rows(state, entity, rules, &self.budget, &mut storage)?
        } else {
            Vec::new()
        };
        let required = |operation| {
            rules
                .labels
                .get(operation)
                .map(String::as_str)
                .ok_or_else(|| failure("Missing boundary operation label"))
        };
        let seconds = |operation| {
            rules
                .seconds
                .get(operation)
                .copied()
                .ok_or_else(|| failure("Missing boundary operation duration"))
        };
        let item_name = |pin: &DefinitionPin| {
            installed
                .items
                .get(&pin.id)
                .filter(|item| &item.pin == pin)
                .map(|item| &item.named.name)
                .ok_or_else(|| failure("Missing boundary material definition"))
        };
        let edit_operations = [
            "remove-boundary-panel",
            "remove-boundary-gate",
            "reclaim-post",
            "reclaim-lowered",
            "repair-boundary",
        ]
        .into_iter()
        .map(|operation| {
            Ok::<_, RuntimeError>(BoundaryOperation {
                operation,
                label: required(operation)?,
                seconds: seconds(operation)?,
            })
        })
        .collect::<Result<Vec<_>, _>>()?;
        publish(RuntimeBoundaryCatalogue {
            ok: true,
            building: building_choices(installed),
            revision,
            suggested,
            boundary: Some(BoundaryChoices {
                definition: &family.pin,
                name: &rules.name,
                description: &rules.description,
                help: rules.presentation.help.as_deref().unwrap_or_default(),
                authorized,
                post_label: required("post")?,
                panel_label: required("boundary-panel")?,
                gate_label: required("boundary-gate")?,
                rail_name: item_name(rules.roles.for_role(BoundaryRole::FirstRail))?,
                gate_seconds: seconds("boundary-gate")?,
                gate_binding_quantity: GATE_BINDINGS,
                edit_operations,
                post_seconds: seconds("post")?,
                panel_seconds: seconds("boundary-panel")?,
                binding_name: item_name(rules.roles.for_role(BoundaryRole::Binding))?,
                binding_quantity: rules.joints.panel_ties.len(),
                repair: RepairChoice {
                    input_name: item_name(&rules.repair.input)?,
                    quantity: rules.repair.quantity,
                    amount: rules.repair.amount,
                },
                start_slot: "[0,0]",
                roots,
                materials,
            }),
        })
    }

    /// The parts, materials and problems of a drawn plan, for its author. The
    /// result is encoded while the accepted world it describes is still held.
    pub fn with_building_view<T>(
        &self,
        account: &str,
        actor: &str,
        plan: &BoundaryPlan,
        publish: impl FnOnce(&crate::assembly::building::prepare::BuildingView<'_>) -> Result<T, RuntimeError>,
    ) -> Result<Option<T>, RuntimeError> {
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        crate::assembly::building::prepare::view(&simulation.state, actor, plan, &self.budget)
            .map_err(failure)?
            .map(|view| publish(&view))
            .transpose()
    }

    pub fn with_boundary_preview_shapes<T>(
        &self,
        account: &str,
        actor: &str,
        plan: &BoundaryPlan,
        publish: impl FnOnce(RuntimeBoundaryPreview) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let candidates = crate::assembly::construction::preview_boxes(
            &simulation.state,
            actor,
            plan,
            &self.budget,
        )
        .map_err(failure)?;
        let _custody = self.budget.reserve(
            candidates
                .len()
                .checked_mul(size_of::<RuntimeBoundaryShape>() + 48)
                .ok_or(CapacityError)?,
        )?;
        let shapes = candidates
            .into_iter()
            .enumerate()
            .map(|(index, (_, role, bounds))| RuntimeBoundaryShape {
                id: format!("boundary-preview-{index}"),
                role,
                bounds,
            })
            .collect();
        publish(RuntimeBoundaryPreview { shapes, _custody })
    }
}

fn boundary_root(
    state: &crate::simulation::SimulationState,
    actor: &str,
    body: &PlayerObservedBody<'_>,
    family: &InstalledFamily,
    rules: &BoundaryRules,
    budget: &ByteBudget,
    storage: &mut ByteReservation,
    root_refs: &impl Fn(&PlayerObservedBody<'_>) -> Result<(String, String), RuntimeError>,
    part_ref: &impl Fn(&str, &str) -> Result<String, RuntimeError>,
) -> Result<Option<BoundaryRoot>, RuntimeError> {
    let Some(SensoryFacet::Body { body: observed }) = body.body_facet().map(|facet| &facet.value)
    else {
        return Ok(None);
    };
    let Some(ObservedAssembly::GroundedBoundary {
        revision,
        site,
        heading,
        parts: visible_parts,
        ..
    }) = &observed.assembly
    else {
        return Ok(None);
    };
    let Some(root) = state.physical.entities.get(body.source_id) else {
        return Ok(None);
    };
    let Some(Assembly::Boundary {
        family: pin,
        revision: current,
        parts,
        ..
    }) = root.assembly.as_deref()
    else {
        return Ok(None);
    };
    if current != revision
        || pin != &family.pin
        || !parts
            .keys()
            .all(|id| visible_parts.iter().any(|part| &part.id == id))
    {
        return Ok(None);
    }
    let Some(candidates) =
        catalogue_candidates(state, actor, root, rules, budget).map_err(failure)?
    else {
        return Ok(None);
    };
    // Bounds originate in one installed family's finite topology and one
    // visible root. Reserve the rendered names, tokens and collections once.
    let rows = candidates.post_slots.len()
        + candidates.panel_spans.len()
        + candidates.gate_spans.len()
        + candidates.edit_parts.len();
    let names = visible_parts
        .iter()
        .map(|part| part.name.storage_bytes())
        .sum::<usize>();
    storage.resize(
        storage
            .bytes()
            .checked_add(1024 + names * 3 + rows * 512)
            .ok_or(CapacityError)?,
    )?;
    let (id, body_ref) = root_refs(body)?;
    let post_slots = candidates
        .post_slots
        .into_iter()
        .map(|slot| PostSlot {
            label: slot.clone(),
            slot,
        })
        .collect();
    let panel_spans = candidates
        .panel_spans
        .into_iter()
        .map(|span| PanelSpan {
            label: format!("{} → {}", span.from_slot, span.to_slot),
            from_slot: span.from_slot,
            to_slot: span.to_slot,
        })
        .collect();
    let gate_spans = candidates
        .gate_spans
        .into_iter()
        .map(|span| GateSpan {
            label: format!(
                "{} → {} → {}",
                span.from_slot, span.to_slot, span.third_slot
            ),
            from_slot: span.from_slot,
            to_slot: span.to_slot,
            third_slot: span.third_slot,
            parking_section_id: span.parking_section_id,
        })
        .collect();
    let mut editable_parts = Vec::new();
    for edit in candidates.edit_parts {
        let Some(part) = visible_parts.iter().find(|part| part.id == edit.item_id) else {
            continue;
        };
        let mut released: Vec<ReleasedMaterial> = Vec::new();
        for released_id in edit.released {
            if let Some(part) = visible_parts.iter().find(|part| part.id == released_id) {
                if let Some(material) = released
                    .iter_mut()
                    .find(|material| material.name == part.name)
                {
                    material.quantity += 1;
                } else {
                    released.push(ReleasedMaterial {
                        name: part.name.clone(),
                        quantity: 1,
                    });
                }
            }
        }
        editable_parts.push(EditablePart {
            id: part_ref(&body_ref, &part.id)?,
            name: part.name.clone(),
            operation: edit.operation,
            released,
        });
    }
    let mut failure_response = None;
    with_inspected_lowered(state, actor, root, budget, |id, acquired| {
        let row = (|| {
            storage.resize(storage.bytes().checked_add(
                512 + acquired.name.storage_bytes() * 3,
            ).ok_or(CapacityError)?)?;
            Ok::<_, RuntimeError>(EditablePart {
                id: part_ref(&body_ref, id)?,
                name: acquired.name.clone(),
                operation: "reclaim-lowered",
                released: vec![ReleasedMaterial { name: acquired.name.clone(), quantity: 1 }],
            })
        })();
        match row {
            Ok(row) => { editable_parts.push(row); false }
            Err(error) => { failure_response = Some(error); true }
        }
    }).map_err(failure)?;
    if let Some(error) = failure_response { return Err(error); }

    let orientation = (heading / std::f64::consts::FRAC_PI_2)
        .round()
        .rem_euclid(4.) as u8;
    Ok(Some(BoundaryRoot {
        id,
        name: body.name.name.clone(),
        revision: *revision,
        site: site.clone(),
        orientation,
        post_slots,
        panel_spans,
        gate_spans,
        editable_parts,
    }))
}
