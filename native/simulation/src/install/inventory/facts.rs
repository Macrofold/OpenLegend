//! Facts an item shows its owner, such as a weapon's damage and reach.
//!
//! The world authors each label, unit and scalar path beside the item
//! (`characteristics`). This module resolves those paths once at installation,
//! so a page read borrows finished rows and no weapon is named here.
//! See docs/worlds/base/weapons.md#what-each-weapon-is-for.

use super::ItemDefinitionFields;
use crate::{
    host::retained_size::{HeapBytes, heap_record},
    install::InstallError,
};
use serde::{Deserialize, Serialize};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct FactSource {
    key: String,
    label: String,
    path: FactPath,
    unit: Option<String>,
    scale: Option<f64>,
}

/// Only these existing scalars are readable. Authored text cannot reach state.
#[derive(Clone, Copy, Deserialize)]
enum FactPath {
    #[serde(rename = "packingLoad")]
    PackingLoad,
    #[serde(rename = "rangedWeapon.damage")]
    RangedDamage,
    #[serde(rename = "rangedWeapon.range")]
    RangedRange,
    #[serde(rename = "rangedWeapon.accuracy")]
    RangedAccuracy,
    #[serde(rename = "rangedWeapon.recoverySeconds")]
    RangedRecovery,
    #[serde(rename = "rangedWeapon.ammunitionKind")]
    RangedAmmunition,
    #[serde(rename = "melee.damage")]
    MeleeDamage,
    #[serde(rename = "melee.range")]
    MeleeRange,
    #[serde(rename = "melee.accuracy")]
    MeleeAccuracy,
    #[serde(rename = "melee.windupSeconds")]
    MeleePreparation,
    #[serde(rename = "melee.recoverySeconds")]
    MeleeRecovery,
    #[serde(rename = "ammunition.damageBonus")]
    AmmunitionBonus,
    #[serde(rename = "container.capacity")]
    ContainerCapacity,
    #[serde(rename = "container.maximumDepth")]
    ContainerDepth,
    #[serde(rename = "gatheringTool.quantity")]
    GatheringQuantity,
    #[serde(rename = "gatheringTool.resourceId")]
    GatheringResource,
}

#[derive(Serialize)]
#[serde(untagged)]
enum FactValue {
    Number(f64),
    Text(String),
}

impl HeapBytes for FactValue {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Number(_) => Some(0),
            Self::Text(value) => value.heap_bytes(),
        }
    }
}

/// One finished row, borrowed by the inventory page.
#[derive(Serialize)]
pub struct ItemFact {
    id: String,
    label: String,
    value: FactValue,
    #[serde(skip_serializing_if = "Option::is_none")]
    unit: Option<String>,
}
heap_record!(ItemFact { id, label, value, unit });

fn value(item: &ItemDefinitionFields, path: FactPath) -> Option<FactValue> {
    let melee = item.melee.as_ref();
    let ranged = item.ranged_weapon.as_ref();
    let container = item.container.as_ref();
    let gathering = item.gathering_tool.as_ref();
    let number = match path {
        FactPath::RangedAmmunition => {
            return ranged.map(|weapon| FactValue::Text(weapon.ammunition_kind.clone()));
        }
        FactPath::GatheringResource => {
            return gathering.map(|tool| FactValue::Text(tool.resource_id.clone()));
        }
        FactPath::PackingLoad => item.packing_load.map(|load| load as f64),
        FactPath::RangedDamage => ranged.map(|weapon| weapon.damage),
        FactPath::RangedRange => ranged.map(|weapon| weapon.range),
        FactPath::RangedAccuracy => ranged.map(|weapon| weapon.accuracy),
        FactPath::RangedRecovery => ranged.map(|weapon| weapon.recovery_seconds),
        FactPath::MeleeDamage => melee.map(|profile| profile.damage),
        FactPath::MeleeRange => melee.map(|profile| profile.range),
        FactPath::MeleeAccuracy => melee.map(|profile| profile.accuracy),
        FactPath::MeleePreparation => melee.map(|profile| profile.windup_seconds),
        FactPath::MeleeRecovery => melee.map(|profile| profile.recovery_seconds),
        FactPath::AmmunitionBonus => item.ammunition.as_ref().map(|ammo| ammo.damage_bonus),
        FactPath::ContainerCapacity => container.map(|bag| bag.capacity as f64),
        FactPath::ContainerDepth => container.map(|bag| bag.maximum_depth as f64),
        FactPath::GatheringQuantity => gathering.map(|tool| tool.quantity as f64),
    };
    number.map(FactValue::Number)
}

/// Take the authored rows. A row whose item lacks that scalar is an authoring
/// mistake and fails installation instead of showing an empty fact.
pub(super) fn resolve(item: &mut ItemDefinitionFields) -> Result<Vec<ItemFact>, InstallError> {
    std::mem::take(&mut item.characteristics)
        .into_iter()
        .map(|row| {
            let scale = row.scale.unwrap_or(1.0);
            let value = match value(item, row.path).ok_or(InstallError::DefinitionBody)? {
                // A chance of .55 must read 55, not 55.00000000000001.
                FactValue::Number(number) => {
                    FactValue::Number((number * scale * 1e6).round() / 1e6)
                }
                text => text,
            };
            if row.key.is_empty() || row.label.is_empty() || !(scale.is_finite() && scale > 0.0) {
                return Err(InstallError::DefinitionBody);
            }
            Ok(ItemFact {
                id: row.key,
                label: row.label,
                value,
                unit: row.unit,
            })
        })
        .collect()
}
