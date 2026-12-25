//! Purpose-bound read for the current player and the selected installation.
//! It has no read of events, other characters' inventory or private grant data.
use super::*;
use crate::geometry::SightRay;
use crate::state::{Bounds, Point, SurfacePoint};
use crate::values::DefinitionPin;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeHearthCatalogue<'a> {
    revision: u64,
    authority_revision: &'a str,
    authorized: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    reason: Option<&'a crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    suggested: Option<SurfacePoint>,
    #[serde(skip_serializing_if = "Option::is_none")]
    label: Option<&'a crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    boundary_label: Option<&'a str>,
    choices: Vec<HearthChoice<'a>>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct HearthChoice<'a> {
    definition: &'a DefinitionPin,
    name: &'a crate::text::JsText,
    action_label: &'a crate::text::JsText,
    description: &'a crate::text::JsText,
    help: &'a crate::text::JsText,
    icon: &'a str,
    /// "hearth", "workshop" or "wall": how the Build menu lists and places it.
    kind: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    appearance: Option<&'a str>,
    inputs: Vec<HearthInput<'a>>,
    work_seconds: f64,
    height_metres: f64,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct HearthInput<'a> {
    /// Matches the player's own `craftStock`, so the menu can count what they carry.
    definition_id: &'a str,
    name: &'a crate::text::JsText,
    quantity: u64,
}

#[derive(Serialize)]
pub struct RuntimeHearthShape {
    id: &'static str,
    role: &'static str,
    geometry: &'static str,
    #[serde(flatten)]
    bounds: Bounds,
}

impl NativeWorldSession {
    /// Read the single selected project catalogue. Publication must remain
    /// under the caller's synchronous control and view fence.
    pub fn with_hearth_catalogue<T>(
        &self,
        account: &str,
        actor: &str,
        grants: &crate::construction_gather::MaterialGrants,
        sight: impl FnOnce(&SightRay) -> Result<bool, RuntimeError>,
        publish: impl FnOnce(RuntimeHearthCatalogue<'_>) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let state = &simulation.state;
        let installed = &state.installed;
        let actor_entity = state
            .physical
            .entities
            .get(actor)
            .ok_or_else(|| failure("Missing construction actor"))?;
        let host = installed.hearth_placement.as_ref().map(|p| &p.presentation);
        let definitions = &installed.retained.hearths;
        let _choices = self
            .budget
            .reserve(definitions.len() * size_of::<HearthChoice<'_>>()
                + definitions.values().map(|row| row.definition.inputs.len()).sum::<usize>()
                    * size_of::<HearthInput<'_>>())?;
        let mut choices = Vec::new();
        if let Some(host) = host {
            choices
                .try_reserve_exact(definitions.len())
                .map_err(|_| CapacityError)?;
            for definition in definitions.values() {
                let body = &definition.definition;
                let mut inputs = Vec::with_capacity(body.inputs.len());
                for input in &body.inputs {
                    let material = installed
                        .retained
                        .items
                        .get(&input.definition.id)
                        .ok_or_else(|| failure("Missing installed building material"))?;
                    inputs.push(HearthInput {
                        definition_id: &input.definition.id,
                        name: &material.named.name,
                        quantity: input.quantity,
                    });
                }
                choices.push(HearthChoice {
                    definition: &definition.pin,
                    name: &body.name,
                    action_label: &body.action_label,
                    description: &body.description,
                    help: &body.help,
                    icon: &host.icon,
                    kind: if body.holds_fire() { "hearth" } else { body.entity_kind() },
                    appearance: body.appearance.as_deref(),
                    inputs,
                    work_seconds: body.work_seconds,
                    height_metres: body.height_metres,
                });
            }
        }
        let authorization = state.physical.header.sim_time;
        let authorized = !choices.is_empty() && grants.hearth_available(actor, authorization);
        let selected_shape = if !choices.is_empty() {
            installed.retained.construction_profile.as_ref()
        } else {
            None
        };
        let _suggested = self
            .budget
            .reserve(selected_shape.map_or(0, |record| record.payload().len() * 2) + 512)?;
        #[derive(Deserialize)]
        struct Suggestion {
            suggested: SurfacePoint,
        }
        let suggested = selected_shape.and_then(|record| {
            serde_json::from_str::<Option<Suggestion>>(record.payload())
                .ok()
                .flatten()
        });
        let visible = if let Some(suggested) = &suggested {
            match crate::hearth::site::sight_to_site(
                installed,
                actor_entity,
                &suggested.suggested,
                &self.budget,
            )
            .map_err(failure)?
            {
                Some(ray) => sight(&ray)?,
                None => false,
            }
        } else {
            false
        };
        let suggested = if visible {
            suggested.map(|value| value.suggested)
        } else {
            actor_entity.supported_position()
        };
        let mut budget = self.budget.reserve(128)?;
        use sha2::{Digest, Sha256};
        let mut revision = Sha256::new();
        for (id, version, revoked) in grants.hearth_revision(actor) {
            budget.resize(budget.bytes() + id.len().checked_mul(6).ok_or(CapacityError)?)?;
            let record = crate::encoding::json_record(&(id, version, revoked)).map_err(failure)?;
            revision.update(record.as_bytes());
        }
        let revision = crate::encoding::hex_bytes(&revision.finalize());
        publish(RuntimeHearthCatalogue {
            revision: state.accepted_cut,
            authority_revision: &revision,
            authorized,
            reason: (!authorized && !choices.is_empty())
                .then(|| &crate::hearth::messages().missing_grant),
            suggested,
            label: host.map(|host| &host.label),
            boundary_label: crate::runtime::construction::boundary_label(&installed.retained, &self.budget)?,
            choices,
        })
    }

    pub fn with_hearth_preview_shape<T>(
        &self,
        account: &str,
        actor: &str,
        pin: &DefinitionPin,
        site: &SurfacePoint,
        publish: impl FnOnce(Option<RuntimeHearthShape>) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        let state = &self.session.accepted().map_err(failure)?.state;
        self.session
            .accepted()
            .map_err(failure)?
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let shape = state
            .installed
            .hearth_placement
            .as_ref()
            .and_then(|_| state.installed.retained.hearths.get(&pin.id))
            .filter(|meaning| &meaning.pin == pin)
            .map(|meaning| {
                let radius = meaning.definition.radius_metres;
                RuntimeHearthShape {
                    id: "hearth-placement-footprint",
                    role: "hearth",
                    geometry: "cylinder",
                    bounds: Bounds {
                        min: Point {
                            x: site.x - radius,
                            y: site.y,
                            z: site.z - radius,
                        },
                        max: Point {
                            x: site.x + radius,
                            y: site.y + meaning.definition.height_metres,
                            z: site.z + radius,
                        },
                    },
                }
            });
        publish(shape)
    }
}
