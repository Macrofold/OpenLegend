//! Sizes, times, materials and words come from the selected world. This file
//! only names them and refuses values that could not make a building.
use super::*;
use crate::install::InstallError;
use crate::worlds::InstalledActionMessage;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct BuildingRules {
    pub name: String,
    pub description: String,
    pub sizes: Sizes,
    /// What each kind of part is made from.
    pub roles: IndexMap<BuildingRole, DefinitionPin>,
    /// The physical surface of timber, walls and roofs.
    pub surfaces: Surfaces,
    pub seconds: IndexMap<StepKind, f64>,
    pub labels: IndexMap<StepKind, String>,
    pub work: WorkReach,
    pub making_room: crate::assembly::family::MakingRoom,
    pub limits: Limits,
    /// What to say when a part of each kind has no material.
    pub missing: IndexMap<BuildingRole, InstalledActionMessage>,
    /// One sentence for each reason a plan or step is refused.
    pub messages: IndexMap<String, InstalledActionMessage>,
}
heap_record!(BuildingRules { name, description, roles, surfaces, seconds, labels, missing, messages });

#[derive(Deserialize)]
pub(crate) struct Surfaces {
    pub timber: String,
    pub wall: String,
    pub roof: String,
}
heap_record!(Surfaces { timber, wall, roof });

/// Meters throughout.
#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Sizes {
    pub bay: BaySize,
    pub height: Range,
    /// The widest space a roof frame can cross.
    pub span: f64,
    pub longest_wall: f64,
    pub post: f64,
    pub beam: f64,
    pub panel: f64,
    pub door: DoorSize,
    pub window: WindowSize,
    pub roof: RoofSize,
}
#[derive(Clone, Copy, Deserialize, Serialize)]
pub(crate) struct BaySize {
    pub target: f64,
    pub minimum: f64,
    pub maximum: f64,
}
#[derive(Clone, Copy, Deserialize, Serialize)]
pub(crate) struct Range {
    pub usual: f64,
    pub minimum: f64,
    pub maximum: f64,
}
#[derive(Clone, Copy, Deserialize, Serialize)]
pub(crate) struct DoorSize {
    pub width: f64,
    pub minimum: f64,
    pub height: f64,
}
#[derive(Clone, Copy, Deserialize, Serialize)]
pub(crate) struct WindowSize {
    pub width: f64,
    pub bottom: f64,
    pub top: f64,
}
#[derive(Clone, Copy, Deserialize, Serialize)]
pub(crate) struct RoofSize {
    /// Meters up for each meter across.
    pub slope: f64,
    pub overhang: f64,
    pub thickness: f64,
    /// The share of rain a finished roof lets through.
    pub transmission: f64,
}
#[derive(Clone, Copy, Deserialize)]
pub(crate) struct WorkReach {
    pub clearance: f64,
    pub height: f64,
    /// How far away a new building may be started.
    pub view: f64,
}
#[derive(Clone, Copy, Deserialize)]
pub(crate) struct Limits {
    pub parts: usize,
    pub walls: usize,
    pub roofs: usize,
}

impl BuildingRules {
    pub(crate) fn message(&self, code: &str) -> Option<&InstalledActionMessage> {
        self.messages.get(code)
    }

    pub(crate) fn uses(&self, material: &DefinitionPin) -> bool {
        self.roles.values().any(|pin| pin == material)
    }

    pub(crate) fn validate(
        &self,
        items: &IndexMap<String, crate::install::ItemDefinitionRead>,
        maximum_extent: f64,
    ) -> Result<(), InstallError> {
        let s = &self.sizes;
        let size = |value: f64| value.is_finite() && value > 0. && value <= maximum_extent;
        let sizes = [
            s.bay.target, s.bay.minimum, s.bay.maximum, s.height.usual, s.height.minimum,
            s.height.maximum, s.span, s.longest_wall, s.post, s.beam, s.panel, s.door.width,
            s.door.minimum, s.door.height, s.window.width, s.window.bottom, s.window.top,
            s.roof.slope, s.roof.overhang, s.roof.thickness, self.work.clearance, self.work.height, self.work.view,
        ];
        let ordered = s.bay.minimum <= s.bay.target && s.bay.target <= s.bay.maximum
            && s.bay.minimum > s.post && s.height.minimum <= s.height.usual
            && s.height.usual <= s.height.maximum && s.door.minimum <= s.door.width
            && s.window.bottom < s.window.top && s.height.minimum > s.beam;
        let stocked = BuildingRole::ALL.iter().all(|role| {
            self.roles.get(role).is_some_and(|pin| {
                items.get(&pin.id).is_some_and(|item| item.pin == *pin && item.portable && !item.is_container())
            }) && self.missing.contains_key(role)
        });
        let worked = StepKind::ALL.iter().all(|kind| {
            self.seconds.get(kind).is_some_and(|value| value.is_finite() && *value >= 0.)
                && self.labels.get(kind).is_some_and(|label| !label.trim().is_empty())
        });
        let spoken = PlanProblem::CODES.iter().chain(&prepare::REFUSALS).all(|code| {
            self.messages.get(*code).is_some_and(|message| !message.message.trim().is_empty())
        });
        let sheds = (0. ..=1.).contains(&s.roof.transmission);
        if sheds && sizes.into_iter().all(size) && ordered && stocked && worked && spoken
            && self.limits.parts > 0 && self.limits.walls > 0 && self.making_room.valid(maximum_extent)
        {
            Ok(())
        } else {
            Err(InstallError::DefinitionBody)
        }
    }
}
