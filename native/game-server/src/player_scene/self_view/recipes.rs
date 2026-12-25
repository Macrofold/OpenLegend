//! Recipe rows ship with the installed presentation and stay the same while it
//! is active. What someone carries and which workshops they can reach travel
//! once beside the rows, so a changed pile never resends a recipe.
use super::SceneError;
use indexmap::IndexMap;
use openlegend_simulation::{capture::CraftStock, host::ByteReservation};
use serde::{Deserialize, Deserializer, Serialize, Serializer, ser::SerializeMap};
use serde_json::value::RawValue;
use std::{mem::size_of, sync::Arc};

/// What reading a written record leaves out: it grants no known method.
const KNOWN_ONLY: [&str; 3] = ["id", "origin", "provenance"];

pub(in crate::player_scene) struct RecipeRow {
    known: Box<RawValue>,
    record: Box<RawValue>,
}

impl<'de> Deserialize<'de> for RecipeRow {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        use serde::de::Error;
        let known = Box::<RawValue>::deserialize(deserializer)?;
        let mut fields: IndexMap<&str, &RawValue> =
            serde_json::from_str(known.get()).map_err(D::Error::custom)?;
        for name in KNOWN_ONLY {
            fields
                .shift_remove(name)
                .ok_or_else(|| D::Error::missing_field(name))?;
        }
        let record = serde_json::value::to_raw_value(&fields).map_err(D::Error::custom)?;
        Ok(Self { known, record })
    }
}

/// One method this person knows.
pub struct Recipe(pub(in crate::player_scene) Arc<RecipeRow>);

impl PartialEq for Recipe {
    fn eq(&self, other: &Self) -> bool {
        Arc::ptr_eq(&self.0, &other.0)
    }
}

impl Serialize for Recipe {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.0.known.serialize(serializer)
    }
}

/// The same row as a written record describes it.
pub(in crate::player_scene) struct InspectedRecipe(pub Arc<RecipeRow>);

impl Serialize for InspectedRecipe {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.0.record.serialize(serializer)
    }
}

/// What the crafting list checks its rows against.
#[derive(PartialEq)]
pub struct Supplies {
    carried: IndexMap<String, CraftStock>,
    pub stations: Vec<String>,
}

impl Supplies {
    pub(super) fn prepare(
        carried: &IndexMap<&str, CraftStock>,
        stations: &[&str],
        custody: &mut ByteReservation,
    ) -> Result<Self, SceneError> {
        let ids = carried.keys().chain(stations).map(|id| id.len()).sum::<usize>();
        let bytes = openlegend_simulation::host::map_storage::<String, CraftStock>(carried.len())
            .and_then(|bytes| bytes.checked_add(stations.len().checked_mul(size_of::<String>())?))
            .and_then(|bytes| bytes.checked_add(ids))
            .and_then(|bytes| bytes.checked_add(custody.bytes()))
            .ok_or(SceneError::Capacity)?;
        custody.resize(bytes)?;
        Ok(Self {
            carried: carried
                .iter()
                .map(|(id, stock)| ((*id).to_owned(), *stock))
                .collect(),
            stations: stations.iter().map(|kind| (*kind).to_owned()).collect(),
        })
    }

    /// Loose things, which can be spent as material or used as a tool.
    pub fn loose(&self) -> impl Serialize + '_ {
        Counts(&self.carried, |stock| stock.loose)
    }

    /// Worn or held things, which can only be used as a tool.
    pub fn worn(&self) -> impl Serialize + '_ {
        Counts(&self.carried, |stock| stock.worn)
    }
}

struct Counts<'a>(&'a IndexMap<String, CraftStock>, fn(&CraftStock) -> u64);

impl Serialize for Counts<'_> {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let mut map = serializer.serialize_map(None)?;
        for (id, stock) in self.0 {
            let quantity = self.1(stock);
            if quantity > 0 {
                map.serialize_entry(id, &quantity)?;
            }
        }
        map.end()
    }
}
