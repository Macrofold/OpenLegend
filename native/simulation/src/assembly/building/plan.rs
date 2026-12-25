//! What a person drew, in whole centimeters from the building site's origin.
//! Whole numbers keep a saved plan exact, so slots can be compared by name.
use super::*;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DrawnPlan {
    pub height: u32,
    pub walls: Vec<Wall>,
    pub roofs: Vec<Roof>,
}
heap_record!(DrawnPlan { walls, roofs });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Wall {
    pub a: [i32; 2],
    pub b: [i32; 2],
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub openings: Vec<Opening>,
}
heap_record!(Wall { openings });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Opening {
    /// Counts from the wall's `a` end.
    pub bay: u16,
    pub kind: OpeningKind,
}
heap_record!(Opening {});

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum OpeningKind {
    Door,
    Window,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Roof {
    pub min: [i32; 2],
    pub max: [i32; 2],
    pub ridge: Ridge,
}
heap_record!(Roof {});

/// The direction the top edge of a roof runs.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Ridge {
    X,
    Z,
}
