//! Scoped Build reads. Colliders shown in review come from the selected
//! blueprint's real frame and never disclose the identity of an obstacle.
use super::*;
use crate::assembly::build::RuntimeAssemblyPlan;
use crate::geometry::SightRay;
use crate::state::{Bounds, SurfacePoint};
use crate::text::JsText;
use crate::values::DefinitionPin;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeAssemblyCatalogue<'a> {
    revision: u64,
    authorized: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    suggested: Option<SurfacePoint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    reason: Option<&'a str>,
    choices: Vec<Choice<'a>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Choice<'a> {
    definition: &'a DefinitionPin,
    name: &'a JsText,
    action_label: &'a JsText,
    description: &'a JsText,
    help: &'a JsText,
    icon: &'a str,
    work_seconds: f64,
    inputs: Vec<Input<'a>>,
    tools: Vec<&'a JsText>,
    authorized: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    reason: Option<&'a str>,
}

#[derive(Serialize)]
struct Input<'a> {
    name: &'a JsText,
    quantity: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    available: Option<u64>,
}

#[derive(Clone, Serialize)]
pub struct RuntimeAssemblyShape {
    pub id: String,
    role: &'static str,
    geometry: &'static str,
    #[serde(flatten)]
    bounds: Bounds,
}

impl RuntimeAssemblyShape {
    /// Variable storage a caller takes on if it copies this scoped read.
    pub fn heap_bytes(&self) -> usize {
        self.id.capacity()
    }
}

impl NativeWorldSession {
    /// The two compact cards and a single currently visible suggestion.
    /// Inventory is walked at most once and stops at the normal stock limit.
    pub fn with_assembly_catalogue<T>(
        &self,
        account: &str,
        actor: &str,
        grants: &crate::construction_gather::MaterialGrants,
        sight: impl FnOnce(&SightRay) -> Result<bool, RuntimeError>,
        publish: impl FnOnce(RuntimeAssemblyCatalogue<'_>) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let state = &simulation.state;
        let revision = state.accepted_cut;
        let Some(camp) = state.installed.retained.camp_blueprints.as_ref().filter(|_| !grants.ordinary()) else {
            return publish(RuntimeAssemblyCatalogue {
                revision,
                authorized: false,
                suggested: None,
                reason: None,
                choices: Vec::new(),
            });
        };
        let person = state
            .physical
            .entities
            .get(actor)
            .ok_or_else(|| failure("Missing builder"))?;
        let suggested = match crate::hearth::site::sight_to_site(
            &state.installed,
            person,
            &camp.suggested,
            state.physical.header.sim_time,
            &self.budget,
        )
        .map_err(failure)?
        {
            Some(ray) if sight(&ray)? => Some(camp.suggested.clone()),
            _ => person.supported_position(),
        };
        let blueprints = [&camp.roof, &camp.boundary];
        let permissions = blueprints.map(|blueprint| {
            let mut eligible = grants.assembly_work(
                actor,
                state.physical.header.sim_time,
                blueprint.operations(),
                blueprint.gate_family(),
            );
            let first = eligible.next();
            // Stock qualified by different grants cannot be combined into
            // one plan. With multiple possible sites, leave counts to review.
            (first.is_some(), first.filter(|_| eligible.next().is_none()))
        });
        let requirements = blueprints
            .iter()
            .map(|blueprint| blueprint.inputs.len())
            .sum::<usize>();
        let tools = blueprints
            .iter()
            .map(|blueprint| blueprint.tools.len())
            .sum::<usize>();
        let _custody = self.budget.reserve(
            2 * size_of::<Choice<'_>>()
                + requirements * (size_of::<Input<'_>>() + size_of::<u64>())
                + tools * size_of::<&JsText>()
                + suggested.as_ref().map_or(0, |site| site.surface_id.len()),
        )?;
        let mut available = blueprints.map(|choice| vec![0u64; choice.inputs.len()]);
        let mut examined = 0;
        let limit = crate::stock_transfer::limits().examined;
        if permissions.iter().any(|(_, grant)| grant.is_some()) {
            state
                .inventory
                .visit_owned_until(&state.physical.entities, actor, actor, &mut |item, _| {
                    examined += 1;
                    if examined > limit {
                        return Ok(true);
                    }
                    let Some((lot, origins)) = item
                        .item
                        .as_ref()
                        .filter(|_| crate::assembly::build::usable_part(item, actor))
                        .and_then(|lot| {
                            lot.material_origin_ids
                                .as_ref()
                                .map(|origins| (lot, origins))
                        })
                    else {
                        return Ok(false);
                    };
                    let quantity = lot
                        .quantity
                        .saturating_sub(state.physical.holds.quantity(&item.id));
                    if quantity == 0 {
                        return Ok(false);
                    }
                    let contributions =
                        lot.material_contribution_ids.as_deref().unwrap_or_default();
                    for ((blueprint, (_, grant)), totals) in
                        blueprints.into_iter().zip(permissions).zip(&mut available)
                    {
                        if let Some(grant) = grant
                            && let Some(index) = blueprint
                                .inputs
                                .iter()
                                .position(|(pin, _)| *pin == lot.definition_pin)
                            && grant.permits_origins(origins, contributions)
                        {
                            totals[index] = totals[index].saturating_add(quantity);
                        }
                    }
                    Ok(false)
                })
                .map_err(failure)?;
        }
        let authorized = permissions.iter().any(|(allowed, _)| *allowed);
        let missing_grant = camp.messages.missing_grant.message.as_str();
        let choices = blueprints
            .into_iter()
            .zip(&available)
            .zip(permissions)
            .map(|((blueprint, count), (authorized, count_grant))| {
                let inputs = blueprint
                    .inputs
                    .iter()
                    .zip(count)
                    .map(|((pin, quantity), available)| {
                        let name = &state.installed.retained.items[&pin.id].named.name;
                        Input {
                            name,
                            quantity: *quantity,
                            available: (count_grant.is_some() && examined <= limit)
                                .then_some(*available),
                        }
                    })
                    .collect();
                let tools = blueprint
                    .tools
                    .iter()
                    .map(|pin| &state.installed.retained.items[&pin.id].named.name)
                    .collect();
                Choice {
                    definition: &blueprint.pin,
                    name: &blueprint.name,
                    action_label: &blueprint.action_label,
                    description: &blueprint.description,
                    help: &blueprint.help,
                    icon: &blueprint.icon,
                    work_seconds: blueprint.work_seconds,
                    inputs,
                    tools,
                    authorized,
                    reason: (!authorized).then_some(missing_grant),
                }
            })
            .collect();
        publish(RuntimeAssemblyCatalogue {
            revision,
            authorized,
            suggested,
            choices,
            reason: (!authorized).then_some(missing_grant),
        })
    }

    /// Prepare only the requested geometry. The ordinary preview command
    /// separately checks current sight, support, reach, occupancy and inputs.
    pub fn with_assembly_preview_shapes<T>(
        &self,
        account: &str,
        actor: &str,
        plan: &RuntimeAssemblyPlan,
        publish: impl FnOnce(&[RuntimeAssemblyShape]) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let definitions = &simulation.state.installed.retained;
        let Some(blueprint) = definitions
            .camp_blueprints
            .as_ref()
            .and_then(|camp| camp.get(&plan.definition))
        else {
            return publish(&[]);
        };
        let _custody = self.budget.reserve(blueprint.preparation_bytes()?)?;
        let layout = blueprint.preview(definitions).map_err(failure)?;
        let solids = layout.solids(plan, definitions).map_err(failure)?;
        let mut output = Vec::new();
        for solid in solids {
            let role = if solid.panel.is_some() {
                "cover"
            } else {
                "part"
            };
            match solid.boxes {
                Some(boxes) => {
                    output.extend(boxes.into_iter().enumerate().map(|(index, bounds)| {
                        RuntimeAssemblyShape {
                            id: format!("{}-{index}", solid.id),
                            role,
                            geometry: "box",
                            bounds,
                        }
                    }))
                }
                None => output.push(RuntimeAssemblyShape {
                    id: solid.id,
                    role,
                    geometry: "box",
                    bounds: solid.bounds,
                }),
            }
        }
        publish(&output)
    }
}
