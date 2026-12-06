//! Resolve an opening's exact selected fit assets once during installation.
//! The canonical world manifest retains the pins, while decoded geometry
//! lives in a single immutable owner shared by its participating bodies.

use super::{DefinitionAllocation, InstallError, reserve_typed_parse};
use crate::combat_pose::{CombatFit, FitError, FitSphere, ValidatedFit};
use crate::contact::guard::FittedGuardBinding;
use crate::contact::material::{FittedWear, WearMaterial};
use crate::contact::FittedStrikeAim;
use crate::host::retained_size::{HeapBytes, map_storage};
use crate::host::{ByteBudget, ResidentReservation};
use indexmap::IndexMap;
use serde::Deserialize;
use std::mem::size_of;

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct CombatFitReference {
    body_profile: String,
    #[serde(default)]
    appearance: Option<String>,
    asset_path: String,
    sha256: String,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option")]
    guard: Option<FittedGuardBinding>,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option")]
    worn: Option<WearReference>,
    #[serde(default, deserialize_with = "crate::values::deserialize_present_option")]
    strike_aim: Option<FittedStrikeAim>,
}

#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct WearReference {
    item: crate::values::DefinitionPin,
    shape: FitSphere,
    material: WearMaterial,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct CombatFitInput {
    sha256: String,
    /// Exact UTF-8 bytes prepared by the asset owner, outside the saved rows.
    source: String,
}

struct InstalledFit {
    sha256: String,
    appearance: Option<String>,
    value: ValidatedFit,
    guard: Option<FittedGuardBinding>,
    worn: Option<FittedWear>,
    strike_aim: Option<FittedStrikeAim>,
    _storage: ResidentReservation,
}

pub(super) struct CombatFits {
    by_body: IndexMap<String, InstalledFit>,
    maximum_reach_ratio: f64,
    longest_duck: f64,
    has_strikes: bool,
    has_worn: bool,
    _storage: ResidentReservation,
}

impl CombatFits {
    pub(super) fn new(
        references: Vec<CombatFitReference>,
        inputs: Vec<CombatFitInput>,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError> {
        if references.len() != inputs.len() {
            return Err(InstallError::DefinitionPin);
        }
        let bytes =
            map_storage::<String, InstalledFit>(references.len()).ok_or(InstallError::Capacity)?;
        let table = budget.reserve(bytes).map_err(|_| InstallError::Capacity)?;
        let mut by_body = IndexMap::new();
        let mut maximum_reach_ratio = 1.0_f64;
        let mut longest_duck = 0.0_f64;
        let mut has_strikes = false;
        let mut has_worn = false;
        by_body
            .try_reserve(references.len())
            .map_err(|_| InstallError::Capacity)?;
        for (mut reference, input) in references.into_iter().zip(inputs) {
            if reference.body_profile.is_empty()
                || reference.asset_path.is_empty()
                || reference.appearance.as_ref().is_some_and(String::is_empty)
                || by_body.contains_key(&reference.body_profile)
                || reference.sha256 != input.sha256
                || reference.sha256 != crate::encoding::sha256_hex(input.source.as_bytes())
            {
                return Err(InstallError::DefinitionPin);
            }
            let mut funding = reserve_typed_parse::<CombatFit>(
                &input.source,
                CombatFit::array_item_bytes(),
                CombatFit::map_entry_bytes(),
                budget,
            )?;
            let mut raw: CombatFit = serde_json::from_str(&input.source)
                .map_err(|_| InstallError::DefinitionFamily("combat fit"))?;
            let mut worn_surface = None;
            let worn = if let Some(WearReference { item, shape, material }) = reference.worn.take() {
                if !item.is_valid() || shape.guard || !material.valid() {
                    return Err(InstallError::DefinitionFamily("fitted wearable attachment"));
                }
                let bytes = size_of::<FitSphere>()
                    .checked_add(shape.heap_bytes().ok_or(InstallError::Capacity)?)
                    .ok_or(InstallError::Capacity)?;
                funding.resize(funding.bytes().checked_add(bytes).ok_or(InstallError::Capacity)?)
                    .map_err(|_| InstallError::Capacity)?;
                raw.spheres.try_reserve_exact(1).map_err(|_| InstallError::Capacity)?;
                worn_surface = Some(raw.spheres.len());
                raw.spheres.push(shape);
                Some(FittedWear { item, material })
            } else {
                None
            };
            let validation = budget
                .reserve(ValidatedFit::validation_bytes(&raw).ok_or(InstallError::Capacity)?)
                .map_err(|_| InstallError::Capacity)?;
            let value = ValidatedFit::with_worn_surface(raw, worn_surface).map_err(|error| match error {
                FitError::Capacity => InstallError::Capacity,
                _ => InstallError::DefinitionFamily("combat fit"),
            })?;
            if reference.strike_aim.as_ref().is_some_and(|aim| {
                !aim.valid() || value.strike(&aim.definition_id).is_none_or(|(_, strike)| {
                    strike.equipment.is_none() || strike.approach_range.is_none()
                })
            }) {
                return Err(InstallError::DefinitionFamily("fitted strike aim"));
            }
            let ratio = value.reach() / value.reference_height();
            if !ratio.is_finite() {
                return Err(InstallError::DefinitionFamily("combat fit scale"));
            }
            if reference.guard.as_ref().is_some_and(|guard| {
                !guard.item.is_valid() || !guard.material.valid() || !value.shapes().iter().any(|shape| shape.guard)
            }) {
                return Err(InstallError::DefinitionFamily("fitted guard attachment"));
            }
            maximum_reach_ratio = maximum_reach_ratio.max(ratio);
            longest_duck = longest_duck.max(value.duck_seconds().unwrap_or(0.0));
            has_strikes |= value.has_strikes();
            has_worn |= worn.is_some();
            drop(validation);
            let bytes = value
                .heap_bytes()
                .and_then(|bytes| bytes.checked_add(reference.body_profile.capacity()))
                .and_then(|bytes| bytes.checked_add(reference.appearance.heap_bytes()?))
                .and_then(|bytes| bytes.checked_add(reference.guard.heap_bytes()?))
                .and_then(|bytes| bytes.checked_add(worn.heap_bytes()?))
                .and_then(|bytes| bytes.checked_add(reference.strike_aim.heap_bytes()?))
                .and_then(|bytes| bytes.checked_add(input.sha256.capacity()))
                .ok_or(InstallError::Capacity)?;
            if funding.bytes() < bytes {
                funding.resize(bytes).map_err(|_| InstallError::Capacity)?;
            }
            let storage = budget
                .adopt_record(
                    funding
                        .split_off(bytes)
                        .map_err(|_| InstallError::Capacity)?,
                )
                .map_err(|_| InstallError::Capacity)?;
            by_body.insert(
                reference.body_profile,
                InstalledFit {
                    value,
                    sha256: input.sha256,
                    appearance: reference.appearance,
                    guard: reference.guard,
                    worn,
                    strike_aim: reference.strike_aim,
                    _storage: storage,
                },
            );
        }
        Ok(Self {
            by_body,
            maximum_reach_ratio,
            longest_duck,
            has_strikes,
            has_worn,
            _storage: budget
                .adopt_record(table)
                .map_err(|_| InstallError::Capacity)?,
        })
    }

    pub(super) fn fit_for(&self, body_profile: &str) -> Option<&ValidatedFit> {
        self.by_body.get(body_profile).map(|entry| &entry.value)
    }

    pub(super) fn is_empty(&self) -> bool {
        self.by_body.is_empty()
    }

    pub(super) fn fit_for_body(
        &self,
        body_profile: &str,
        appearance: Option<&str>,
    ) -> Option<&ValidatedFit> {
        self.matching_fit(body_profile, appearance).map(|entry| &entry.value)
    }

    pub(super) fn guard_for_body(&self, body_profile: &str, appearance: Option<&str>) -> Option<&FittedGuardBinding> {
        self.matching_fit(body_profile, appearance)?.guard.as_ref()
    }

    pub(super) fn worn_for_body(&self, body_profile: &str, appearance: Option<&str>) -> Option<&FittedWear> {
        self.matching_fit(body_profile, appearance)?.worn.as_ref()
    }

    pub(super) fn has_worn(&self) -> bool {
        self.has_worn
    }

    pub(super) fn strike_aim_for_body(&self, body_profile: &str, appearance: Option<&str>, strike: &str) -> Option<&FittedStrikeAim> {
        self.matching_fit(body_profile, appearance)?.strike_aim.as_ref()
            .filter(|aim| aim.definition_id == strike)
    }

    fn matching_fit(&self, body_profile: &str, appearance: Option<&str>) -> Option<&InstalledFit> {
        let entry = self.by_body.get(body_profile)?;
        if entry
            .appearance
            .as_deref()
            .is_some_and(|selected| Some(selected) != appearance)
        {
            return None;
        }
        Some(entry)
    }

    pub(super) fn validate_equipment(&self, items: &IndexMap<String, super::ItemDefinitionRead>) -> Result<(), InstallError> {
        for aim in self.by_body.values().filter_map(|entry| entry.strike_aim.as_ref()) {
            if !items.get(&aim.definition_id).is_some_and(|definition| {
                definition.melee_profile().is_some() && definition.execution.is_none()
            }) {
                return Err(InstallError::DefinitionPin);
            }
        }
        for binding in self.by_body.values().filter_map(|entry| entry.worn.as_ref()) {
            if !items.get(&binding.item.id).is_some_and(|definition| {
                definition.pin == binding.item && definition.equipment_ports().is_some()
            }) {
                return Err(InstallError::DefinitionPin);
            }
        }
        for binding in self.by_body.values().filter_map(|entry| entry.guard.as_ref()) {
            if !items.get(&binding.item.id).is_some_and(|definition| {
                definition.pin == binding.item && definition.can_guard() && definition.contact_defense.is_some()
            }) {
                return Err(InstallError::DefinitionPin);
            }
        }
        for (item, approach) in self.by_body.values().flat_map(|entry| entry.value.equipped_strikes()) {
            if !items.get(item).and_then(|definition| definition.melee_profile())
                .is_some_and(|profile| approach.is_none_or(|distance| distance <= profile.range))
            {
                return Err(InstallError::DefinitionPin);
            }
        }
        Ok(())
    }

    pub(super) fn fit_digest(&self, body_profile: &str) -> Option<&str> {
        self.by_body
            .get(body_profile)
            .map(|entry| entry.sha256.as_str())
    }

    pub(super) fn maximum_reach_ratio(&self) -> f64 {
        self.maximum_reach_ratio
    }

    pub(super) fn longest_duck(&self) -> f64 {
        self.longest_duck
    }

    pub(super) fn has_strikes(&self) -> bool {
        self.has_strikes
    }
}
