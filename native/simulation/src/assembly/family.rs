//! A single immutable read of each selected material family's canonical rules.
//! Different releases can install different shapes, parts, times and text.
use super::{BoundaryRole, geometry::BoundaryGeometry};
use crate::host::retained_size::{HeapBytes, heap_record, heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::install::InstallError;
use crate::values::{DefinitionPin, deserialize_safe_integer};
use indexmap::IndexMap;
use serde::Deserialize;
use serde_json::value::RawValue;
use std::mem::size_of;

pub(crate) const GATE_BINDINGS: usize = 6;

pub(crate) struct InstalledFamily {
    pub pin: DefinitionPin,
    pub rules: FamilyRules,
}
heap_record!(InstalledFamily { pin, rules });

pub(crate) enum FamilyRules {
    Boundary(Box<BoundaryRules>),
    Building(Box<super::building::BuildingRules>),
    Shelter(Box<ShelterRules>),
}
impl FamilyRules {
    /// Only families that are built in place, part by part, have this.
    pub(crate) fn making_room(&self) -> Option<MakingRoom> {
        match self {
            Self::Boundary(rules) => Some(rules.making_room),
            Self::Building(rules) => Some(rules.making_room),
            Self::Shelter(_) => None,
        }
    }
}
impl HeapBytes for FamilyRules {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Boundary(rules) => rules.heap_bytes(),
            Self::Building(rules) => rules.heap_bytes(),
            Self::Shelter(rules) => rules.heap_bytes(),
        }
    }
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryRules {
    pub name: String,
    pub description: String,
    pub geometry: BoundaryGeometry,
    pub materials: BoundarySurfaces,
    pub roles: BoundaryMaterials,
    pub post_tools: Vec<DefinitionPin>,
    pub integrity: IndexMap<String, DefinitionPin>,
    pub repair: BoundaryRepair,
    pub damage: Option<BoundaryDamage>,
    pub salvage: Salvage,
    pub limits: BoundaryLimits,
    pub joints: BoundaryJoints,
    pub presentation: Presentation,
    pub work_points: WorkPoints,
    pub making_room: MakingRoom,
    pub labels: IndexMap<String, String>,
    pub seconds: IndexMap<String, f64>,
}
heap_record!(BoundaryRules {
    name,
    description,
    materials,
    roles,
    post_tools,
    integrity,
    repair,
    damage,
    salvage,
    joints,
    presentation,
    labels,
    seconds
});
impl BoundaryRules {
    pub(crate) fn integrity_for(&self, role: BoundaryRole) -> Option<&DefinitionPin> {
        let key = Self::structural_role(role)?;
        self.integrity.get(key)
    }

    pub(crate) fn structural_role(role: BoundaryRole) -> Option<&'static str> {
        Some(match role {
            BoundaryRole::Post | BoundaryRole::GatePost => "post",
            BoundaryRole::Panel | BoundaryRole::AccessPanel => "panel",
            BoundaryRole::Gate => "gate",
            BoundaryRole::FirstRail | BoundaryRole::SecondRail => "rail",
            BoundaryRole::Binding => return None,
        })
    }

    /// Admit only material operations the existing state and custody owners
    /// can settle. Unsupported damage data fails before the world opens.
    pub(crate) fn validate_damage(
        &self, items: &IndexMap<String, crate::install::ItemDefinitionRead>,
        attributes: &dyn crate::status::AttributeDefinitions, maximum_extent: f64,
    ) -> Result<(), InstallError> {
        if !self.making_room.valid(maximum_extent) {
            return Err(InstallError::DefinitionBody);
        }
        let Some(damage) = &self.damage else { return Ok(()); };
        let valid_positive = |value: f64| value.is_finite() && value > 0.0;
        if damage.label.trim().is_empty() || damage.past_tense.trim().is_empty()
            || damage.tools.is_empty()
            || damage.tools.iter().enumerate().any(|(index, tool)| {
                !items.get(&tool.definition.id).is_some_and(|item| item.pin == tool.definition)
                    || damage.tools[..index].iter().any(|prior| prior.definition.id == tool.definition.id)
                    || !valid_positive(tool.impact) || !valid_positive(tool.seconds)
                    || !valid_positive(tool.reach) || tool.reach > maximum_extent
                    || !tool.recovery_seconds.is_finite() || tool.recovery_seconds < 0.0
            })
            || self.presentation.condition.as_ref().is_some_and(|labels| {
                !valid_positive(labels.nearly_broken_fraction) || labels.nearly_broken_fraction >= 1.0
                    || [&labels.intact, &labels.damaged, &labels.nearly_broken].into_iter()
                        .any(|label| label.trim().is_empty())
            })
        {
            return Err(InstallError::DefinitionBody);
        }
        let footprint = &self.salvage.footprint;
        if [footprint.width, footprint.length, footprint.height].into_iter()
            .any(|size| !valid_positive(size) || size > maximum_extent)
        {
            return Err(InstallError::DefinitionBody);
        }
        for role in [BoundaryRole::Post, BoundaryRole::Panel, BoundaryRole::Gate, BoundaryRole::FirstRail] {
            let key = Self::structural_role(role).ok_or(InstallError::DefinitionBody)?;
            let pin = self.integrity_for(role).ok_or(InstallError::DefinitionBody)?;
            let definition = attributes.get(&pin.id).filter(|definition| definition.version == pin.version)
                .ok_or(InstallError::DefinitionBody)?;
            if definition.implementation != "number-v1" || definition.reservoir.is_some()
                || !matches!(definition.schema, crate::status::AttributeSchema::Number { min, .. } if min == 0.0)
                || definition.concern.as_ref().is_some_and(|concern| concern.mode == "latched" && concern.notify)
            {
                return Err(InstallError::DefinitionBody);
            }
            let outputs = self.salvage.outputs.get(key).ok_or(InstallError::DefinitionBody)?;
            let count = outputs.iter().try_fold(0usize, |count, output| {
                usize::try_from(output.quantity).ok().and_then(|quantity| count.checked_add(quantity))
            }).ok_or(InstallError::DefinitionBody)?;
            if count > self.limits.parts || outputs.iter().any(|output| {
                output.quantity == 0 || !crate::values::is_safe_record_id(&output.port)
                    || !items.get(&output.definition.id).is_some_and(|item| {
                        item.pin == output.definition && item.tracks_material_origins && item.portable && !item.is_container()
                    })
            }) {
                return Err(InstallError::DefinitionBody);
            }
        }
        Ok(())
    }

    pub(crate) fn role_for(&self, pin: &DefinitionPin) -> Option<BoundaryRole> {
        [
            BoundaryRole::Post,
            BoundaryRole::GatePost,
            BoundaryRole::Panel,
            BoundaryRole::AccessPanel,
            BoundaryRole::Gate,
            BoundaryRole::FirstRail,
            BoundaryRole::Binding,
        ]
        .into_iter()
        .find(|&role| self.roles.for_role(role) == pin)
    }
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryRepair {
    pub roles: Vec<String>,
    pub input: DefinitionPin,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub quantity: u64,
    pub amount: f64,
    pub tool_definitions: Vec<DefinitionPin>,
}
heap_record!(BoundaryRepair {
    roles,
    input,
    tool_definitions
});
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryDamage {
    #[serde(rename = "implementation")]
    _implementation: DamageImplementation,
    pub label: String,
    pub past_tense: String,
    pub exposure_text: Option<String>,
    pub tools: Vec<BoundaryImpactTool>,
}
heap_record!(BoundaryDamage {
    label,
    past_tense,
    exposure_text,
    tools
});
#[derive(Deserialize)]
#[serde(rename_all = "kebab-case")]
enum DamageImplementation { HeldToolImpact }

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryImpactTool {
    pub definition: DefinitionPin,
    pub impact: f64,
    pub seconds: f64,
    pub reach: f64,
    pub recovery_seconds: f64,
}
heap_record!(BoundaryImpactTool { definition });
#[derive(Deserialize)]
pub(crate) struct BoundarySurfaces {
    pub post: String,
    pub binding: String,
    pub panel: String,
}
heap_record!(BoundarySurfaces {
    post,
    binding,
    panel
});
#[derive(Deserialize)]
pub(crate) struct Salvage {
    pub footprint: SalvageFootprint,
    pub outputs: IndexMap<String, Vec<SalvageOutput>>,
}
heap_record!(Salvage { outputs });
#[derive(Deserialize)]
pub(crate) struct SalvageFootprint {
    pub width: f64,
    pub length: f64,
    pub height: f64,
}
#[derive(Deserialize)]
pub(crate) struct SalvageOutput {
    pub port: String,
    pub definition: DefinitionPin,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub quantity: u64,
}
heap_record!(SalvageOutput { port, definition });

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryMaterials {
    post: DefinitionPin,
    gate_post: DefinitionPin,
    panel: DefinitionPin,
    parking_panel: DefinitionPin,
    gate: DefinitionPin,
    rail: DefinitionPin,
    binding: DefinitionPin,
}
impl BoundaryMaterials {
    pub(crate) fn for_role(&self, role: BoundaryRole) -> &DefinitionPin {
        match role {
            BoundaryRole::Post => &self.post,
            BoundaryRole::GatePost => &self.gate_post,
            BoundaryRole::Panel => &self.panel,
            BoundaryRole::AccessPanel => &self.parking_panel,
            BoundaryRole::Gate => &self.gate,
            BoundaryRole::FirstRail | BoundaryRole::SecondRail => &self.rail,
            BoundaryRole::Binding => &self.binding,
        }
    }
}
heap_record!(BoundaryMaterials {
    post,
    gate_post,
    panel,
    parking_panel,
    gate,
    rail,
    binding
});
#[derive(Deserialize)]
pub(crate) struct BoundaryLimits {
    pub parts: usize,
    pub sections: usize,
    pub gates: usize,
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BoundaryJoints {
    pub panel_ties: Vec<PanelTie>,
}
heap_record!(BoundaryJoints { panel_ties });
#[derive(Deserialize)]
pub(crate) struct PanelTie {
    pub end: u8,
    pub height: f64,
}
heap_record!(PanelTie {});
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Presentation {
    pub binding_size: f64,
    pub post_color: String,
    pub cover_color: String,
    pub help: Option<String>,
    pub condition: Option<ConditionPresentation>,
    #[serde(default)]
    pub plan_labels: IndexMap<String, String>,
}
heap_record!(Presentation {
    post_color,
    cover_color,
    help,
    condition,
    plan_labels
});
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ConditionPresentation {
    pub nearly_broken_fraction: f64,
    pub intact: String,
    pub damaged: String,
    pub nearly_broken: String,
}
heap_record!(ConditionPresentation { intact, damaged, nearly_broken });
/// How far someone walks to clear the space a builder needs, and how long the
/// step waits for whoever is still there once the part is ready to go in.
#[derive(Clone, Copy, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct MakingRoom {
    pub distance: f64,
    pub wait_seconds: f64,
}
impl MakingRoom {
    /// A waiting step looks again this many times before it gives up. Each look
    /// re-prepares the step, so this trades that work against a late start.
    const LOOKS: f64 = 50.0;

    pub(crate) fn valid(self, maximum_extent: f64) -> bool {
        [self.distance, self.wait_seconds].into_iter().all(|value| value.is_finite() && value > 0.)
            && self.distance <= maximum_extent
    }

    pub(crate) fn look_seconds(self) -> f64 {
        self.wait_seconds / Self::LOOKS
    }
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct WorkPoints {
    pub clearance: f64,
    pub post_height: f64,
    pub panel_height: f64,
    pub runner_height: f64,
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ShelterRules {
    pub condition_attribute: String,
    pub usable_condition: String,
    #[serde(deserialize_with = "cover_profiles")]
    pub cover_profiles: Vec<CoverProfile>,
    pub materials: ShelterSurfaces,
    pub presentation: Presentation,
    pub bay: Bay,
    pub arrangements: Vec<Arrangement>,
    pub limits: ShelterLimits,
    #[serde(default)]
    pub seconds: IndexMap<String, f64>,
}
heap_record!(ShelterRules {
    arrangements,
    condition_attribute,
    usable_condition,
    materials,
    cover_profiles,
    presentation,
    seconds
});
#[derive(Deserialize)]
pub(crate) struct ShelterSurfaces {
    pub post: String,
    pub cover: String,
}
heap_record!(ShelterSurfaces { post, cover });
#[derive(Deserialize)]
pub(crate) struct Sheet {
    pub width: f64,
    pub length: f64,
    pub thickness: f64,
    pub transmission: f64,
}
pub(crate) struct CoverProfile {
    pub pin: DefinitionPin,
    pub sheet: Sheet,
}
heap_record!(CoverProfile { pin });
fn cover_profiles<'de, D: serde::Deserializer<'de>>(
    deserializer: D,
) -> Result<Vec<CoverProfile>, D::Error> {
    #[derive(Deserialize)]
    struct Source {
        id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        version: u64,
        #[serde(flatten)]
        sheet: Sheet,
    }
    let entries = Vec::<&RawValue>::deserialize(deserializer)?;
    entries
        .into_iter()
        .map(|raw| {
            let source = raw.get();
            let value: Source = serde_json::from_str(source).map_err(serde::de::Error::custom)?;
            Ok(CoverProfile {
                pin: DefinitionPin {
                    id: value.id,
                    version: value.version,
                    digest: crate::encoding::content_label(source),
                },
                sheet: value.sheet,
            })
        })
        .collect()
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Bay {
    pub width: f64,
    pub length: f64,
    pub post_section: f64,
}
#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Arrangement {
    pub id: String,
    #[serde(default)]
    pub name: crate::text::JsText,
    #[serde(default)]
    pub description: crate::text::JsText,
    pub maximum_bays: usize,
    pub row_heights: [f64; 2],
}
heap_record!(Arrangement { id, name, description });
#[derive(Deserialize)]
pub(crate) struct ShelterLimits {
    pub sockets: usize,
    pub parts: usize,
}

/// Pin the exact source bytes during the same bounded decode that installs the
/// geometry and operation rules. A later edit never reparses an authored family.
pub(crate) fn prepare(
    canonical: &IndexMap<String, &RawValue>,
    budget: &ByteBudget,
) -> Result<(IndexMap<String, InstalledFamily>, ByteReservation), InstallError> {
    #[derive(Deserialize)]
    struct Identity<'a> {
        #[serde(borrow)]
        id: std::borrow::Cow<'a, str>,
        #[serde(borrow)]
        implementation: std::borrow::Cow<'a, str>,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        version: u64,
    }
    let count = canonical
        .len()
        .checked_mul(2)
        .ok_or(InstallError::Capacity)?;
    let map_bytes = map_storage::<String, InstalledFamily>(count).ok_or(InstallError::Capacity)?;
    let mut storage = budget
        .reserve(map_bytes)
        .map_err(|_| InstallError::Capacity)?;
    let mut installed = IndexMap::new();
    installed
        .try_reserve(canonical.len())
        .map_err(|_| InstallError::Capacity)?;
    for (key, value) in canonical {
        let source = value.get();
        let _parse = crate::install::reserve_typed_parse::<InstalledFamily>(
            source,
            size_of::<Arrangement>(),
            Some(size_of::<(String, String)>()),
            budget,
        )?;
        let identity: Identity<'_> =
            serde_json::from_str(source).map_err(|_| InstallError::DefinitionBody)?;
        let pin = DefinitionPin {
            id: identity.id.into_owned(),
            version: identity.version,
            digest: crate::encoding::content_label(source),
        };
        if pin.id != *key || !pin.is_valid() {
            return Err(InstallError::DefinitionPin);
        }
        let rules = match identity.implementation.as_ref() {
            "grounded-panel-boundary" => {
                let rules: Box<BoundaryRules> =
                    serde_json::from_str(source).map_err(|_| InstallError::DefinitionBody)?;
                if rules
                    .repair
                    .roles
                    .iter()
                    .any(|role| !rules.integrity.contains_key(role))
                {
                    return Err(InstallError::DefinitionBody);
                }
                FamilyRules::Boundary(rules)
            }
            "framed-building" => FamilyRules::Building(
                serde_json::from_str(source).map_err(|_| InstallError::DefinitionBody)?,
            ),
            "four-corner-flexible-bays" => FamilyRules::Shelter(
                serde_json::from_str(source).map_err(|_| InstallError::DefinitionBody)?,
            ),
            _ => return Err(InstallError::UnsupportedFamily("construction structure")),
        };
        let family = InstalledFamily { pin, rules };
        storage
            .resize(
                heap_sum([
                    storage.bytes(),
                    key.len(),
                    family.heap_bytes().ok_or(InstallError::Capacity)?,
                ])
                .ok_or(InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        installed.insert(key.clone(), family);
    }
    Ok((installed, storage))
}
