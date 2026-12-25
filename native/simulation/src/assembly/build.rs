//! The selected opening offers one complete layout per installed family.
//! A layout describes real attachments and uses the same solids as its result.
mod layout;
mod materials;
mod site;

use super::{
    Assembly,
    family::{FamilyRules, InstalledFamily},
    geometry::Axes,
};
use crate::geometry::SpatialBlocker;
use crate::host::ByteBudget;
use crate::host::retained_size::{HeapBytes, heap_record};
use crate::install::{InstallError, ItemDefinitionRead, RetainedDefinitions};
use crate::state::{Point, SurfacePoint};
use crate::text::JsText;
use crate::values::{DefinitionPin, is_safe_record_id};
use crate::worlds::InstalledActionMessage;
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
use std::mem::size_of;

pub(crate) use materials::{Selected, current_problem, select, usable_part, valid_saved};
pub(crate) use site::{Check, intersects};

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RuntimeAssemblyPlan {
    pub definition: DefinitionPin,
    pub site: SurfacePoint,
    pub orientation: u8,
}
heap_record!(RuntimeAssemblyPlan { definition, site });

impl RuntimeAssemblyPlan {
    pub fn valid(&self) -> bool {
        self.definition.is_valid()
            && self.orientation < 4
            && is_safe_record_id(&self.site.surface_id)
            && [self.site.x, self.site.y, self.site.z]
                .into_iter()
                .all(f64::is_finite)
    }

    pub(crate) fn heading(&self) -> f64 {
        f64::from(self.orientation) * std::f64::consts::FRAC_PI_2
    }
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Work {
    pub(crate) plan: RuntimeAssemblyPlan,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub(crate) physical_life: u64,
    pub(crate) source: SurfacePoint,
    pub(crate) bounds: crate::construction_gather::ConstructionSite,
    pub(crate) lots: Vec<materials::Lot>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub(crate) tool: Option<String>,
}
heap_record!(Work {
    plan,
    source,
    bounds,
    lots,
    tool
});

pub(crate) struct CampBlueprints {
    pub(crate) suggested: SurfacePoint,
    pub(crate) messages: Copy,
    pub(crate) roof: Blueprint,
    pub(crate) boundary: Blueprint,
}
heap_record!(CampBlueprints {
    suggested,
    messages,
    roof,
    boundary
});

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Copy {
    pub(crate) unavailable: InstalledActionMessage,
    pub(crate) not_visible: InstalledActionMessage,
    pub(crate) unsupported: InstalledActionMessage,
    pub(crate) blocked: InstalledActionMessage,
    pub(crate) occupied: InstalledActionMessage,
    pub(crate) out_of_reach: InstalledActionMessage,
    pub(crate) missing_grant: InstalledActionMessage,
    pub(crate) materials: InstalledActionMessage,
    pub(crate) changed: InstalledActionMessage,
    pub(crate) finished: InstalledActionMessage,
}
heap_record!(Copy {
    unavailable,
    not_visible,
    unsupported,
    blocked,
    occupied,
    out_of_reach,
    missing_grant,
    materials,
    changed,
    finished
});

pub(crate) struct Blueprint {
    pub(crate) pin: DefinitionPin,
    pub(crate) name: JsText,
    pub(crate) action_label: JsText,
    pub(crate) description: JsText,
    pub(crate) help: JsText,
    pub(crate) icon: String,
    pub(crate) work_seconds: f64,
    pub(crate) inputs: Vec<(DefinitionPin, u64)>,
    pub(crate) tools: Vec<DefinitionPin>,
    selection: Selection,
}
heap_record!(Blueprint {
    pin,
    name,
    action_label,
    description,
    help,
    icon,
    inputs,
    tools,
    selection
});

enum Selection {
    Roof(Roof),
    Boundary(Boundary),
}
impl HeapBytes for Selection {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Roof(value) => value.heap_bytes(),
            Self::Boundary(value) => value.heap_bytes(),
        }
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Roof {
    arrangement_id: String,
    post: DefinitionPin,
    covering: DefinitionPin,
    binding: DefinitionPin,
}
heap_record!(Roof {
    arrangement_id,
    post,
    covering,
    binding
});

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Boundary {
    action_label: JsText,
    outline: Vec<[i16; 2]>,
    gate_start: usize,
}
heap_record!(Boundary {
    action_label,
    outline
});

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Draft {
    id: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    version: u64,
    name: JsText,
    description: JsText,
    icon: String,
    messages: Copy,
    roof: Roof,
    boundary: Boundary,
}

impl CampBlueprints {
    /// Parse the opening's optional selection once, after exact installed
    /// items and families are available. Both layouts use family dimensions.
    pub(crate) fn install(
        profile: Option<&str>,
        structures: &IndexMap<String, InstalledFamily>,
        items: &IndexMap<String, ItemDefinitionRead>,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, InstallError> {
        let Some(profile) = profile else {
            return Ok(None);
        };
        #[derive(Deserialize)]
        #[serde(rename_all = "camelCase")]
        struct Profile<'a> {
            #[serde(borrow)]
            camp_draft: Option<&'a serde_json::value::RawValue>,
            family: DefinitionPin,
            boundary: Option<DefinitionPin>,
            suggested: SurfacePoint,
        }
        let _scratch = budget
            .reserve(
                profile.len().checked_mul(5).ok_or(InstallError::Capacity)?
                    + size_of::<Draft>()
                    + size_of::<Profile<'_>>(),
            )
            .map_err(|_| InstallError::Capacity)?;
        let Some(profile): Option<Profile<'_>> =
            serde_json::from_str(profile).map_err(|_| InstallError::DefinitionBody)?
        else {
            return Ok(None);
        };
        let Some(raw) = profile.camp_draft else {
            return Ok(None);
        };
        let draft: Draft =
            serde_json::from_str(raw.get()).map_err(|_| InstallError::DefinitionBody)?;
        if !is_safe_record_id(&draft.id)
            || draft.version == 0
            || !is_safe_record_id(&draft.icon)
            || !is_safe_record_id(&profile.suggested.surface_id)
        {
            return Err(InstallError::DefinitionBody);
        }
        let roof_family = structures
            .get(&profile.family.id)
            .filter(|installed| installed.pin == profile.family)
            .ok_or(InstallError::DefinitionPin)?;
        let boundary_pin = profile.boundary.ok_or(InstallError::DefinitionPin)?;
        let boundary_family = structures
            .get(&boundary_pin.id)
            .filter(|installed| installed.pin == boundary_pin)
            .ok_or(InstallError::DefinitionPin)?;
        let roof = Blueprint::roof(draft.roof, draft.icon.clone(), roof_family, items)?;
        let boundary = Blueprint::boundary(
            draft.boundary,
            draft.name,
            draft.description,
            draft.icon,
            boundary_family,
            items,
        )?;
        Ok(Some(Self {
            suggested: profile.suggested,
            messages: draft.messages,
            roof,
            boundary,
        }))
    }

    pub(crate) fn get(&self, pin: &DefinitionPin) -> Option<&Blueprint> {
        [&self.roof, &self.boundary]
            .into_iter()
            .find(|choice| &choice.pin == pin)
    }
}

pub(crate) struct Part {
    pub(crate) id: String,
    pub(crate) local: Point,
    pub(crate) pin: DefinitionPin,
}
heap_record!(Part { id, pin });

pub(crate) struct Layout {
    pub(crate) body: Assembly,
    pub(crate) parts: Vec<Part>,
}

impl Layout {
    pub(crate) fn solids(
        &self,
        plan: &RuntimeAssemblyPlan,
        definitions: &RetainedDefinitions,
    ) -> Result<Vec<SpatialBlocker>, InstallError> {
        let pose =
            Axes::room(plan.site.point(), plan.heading()).ok_or(InstallError::CurrentFormat)?;
        let mut outputs = Vec::new();
        self.body.append_layout_solids(
            pose,
            definitions,
            |id| {
                self.parts
                    .iter()
                    .find(|part| part.id == id)
                    .map(|part| (part.local, &part.pin))
            },
            &mut outputs,
            &mut Vec::new(),
            |_, _, _| Ok(()),
        )?;
        Ok(outputs)
    }

    pub(crate) fn gate_sweep(
        &self,
        plan: &RuntimeAssemblyPlan,
        definitions: &RetainedDefinitions,
    ) -> Result<Option<[crate::state::Bounds; 3]>, InstallError> {
        let Assembly::Boundary { gates, .. } = &self.body else {
            return Ok(None);
        };
        let gate = gates.values().next().ok_or(InstallError::CurrentFormat)?;
        let family = definitions
            .structures
            .get(&plan.definition.id)
            .ok_or(InstallError::DefinitionPin)?;
        let FamilyRules::Boundary(rules) = &family.rules else {
            return Err(InstallError::DefinitionPin);
        };
        let pose =
            Axes::room(plan.site.point(), plan.heading()).ok_or(InstallError::CurrentFormat)?;
        let point = |id: &str| {
            self.parts
                .iter()
                .find(|part| part.id == id)
                .map(|part| part.local)
                .ok_or(InstallError::CurrentFormat)
        };
        let frame = Axes::section(
            point(&gate.post_ids[0])?,
            point(&gate.post_ids[1])?,
            rules.geometry.section.spacing,
        )
        .ok_or(InstallError::CurrentFormat)?
        .in_room(pose);
        use super::GatePosition::{Closed, Open};
        Ok(Some(rules.geometry.sweep(frame, Closed, Open)))
    }
}

impl Blueprint {
    pub(crate) fn preparation_bytes(&self) -> Result<usize, crate::host::CapacityError> {
        use crate::host::CapacityError;
        self.inputs
            .iter()
            .try_fold(2048usize, |sum, (pin, count)| {
                let part = pin.id.len().checked_add(pin.digest.len())?.checked_mul(4)?;
                sum.checked_add((part + 1536).checked_mul(usize::try_from(*count).ok()?)?)
            })
            .ok_or(CapacityError)
    }

    pub(crate) fn operations(&self) -> &'static [&'static str] {
        match self.selection {
            Selection::Roof(_) => &["post", "cover"],
            Selection::Boundary(_) => &["post", "boundary-panel", "boundary-gate"],
        }
    }

    pub(crate) fn gate_family(&self) -> Option<&DefinitionPin> {
        matches!(self.selection, Selection::Boundary(_)).then_some(&self.pin)
    }

    pub(crate) fn preview(
        &self,
        definitions: &RetainedDefinitions,
    ) -> Result<Layout, InstallError> {
        self.layout(
            definitions
                .structures
                .get(&self.pin.id)
                .ok_or(InstallError::DefinitionPin)?,
            "assembly-layout-preview",
            |index| Ok(format!("part-{index}")),
        )
    }
}
