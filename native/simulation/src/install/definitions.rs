//! One-time composition of immutable installed meanings. It pairs the complete
//! authored manifest with current SQL before any runtime can become authority;
//! there is no policy callback into a TypeScript world during execution.

pub(crate) mod interaction;
pub use interaction::ExperimentGuide;
pub(crate) use interaction::{ExpressionDefinition,ExpressionTarget};
use super::*;
use crate::host::ResidentReservation;
use crate::host::retained_size::{HeapBytes, fresh_json_bytes, heap_sum, map_storage};
use crate::native_response::{NativeResponseProfile, profile_key, profile_key_len};
use crate::reception::{AcousticPolicy, SenseDefinition};
use crate::status::{
    AttributeDefinition, CompiledStatusWorkMap, InstalledStatusPolicy, StatusCapabilities,
};
use crate::values::{
    DefinitionPin, deserialize_nullable, deserialize_present_option, deserialize_safe_integer,
};
use crate::work::InstalledWorkPolicy;
use serde_json::Value;
use std::mem::{align_of, size_of};

/// A binding selects at most one definition per detector family. Many bodies
/// can use the same validated default binding, so check it once at install.
pub(super) fn validate_sense_binding(
    binding: &[String],
    senses: &IndexMap<String, VerifiedDefinition<SenseDefinition>>,
    missing: InstallError,
) -> Result<(), InstallError> {
    for (index, id) in binding.iter().enumerate() {
        let definition = senses.get(id).ok_or_else(|| missing.clone())?;
        let implementation = std::mem::discriminant(definition.value());
        // Every earlier entry was already validated. A duplicate ends the
        // scan before the binding can exceed the finite detector families.
        if binding[..index]
            .iter()
            .filter_map(|prior| senses.get(prior))
            .any(|prior| std::mem::discriminant(prior.value()) == implementation)
        {
            return Err(InstallError::DefinitionCollision);
        }
    }
    Ok(())
}

#[derive(Debug, PartialEq, Deserialize)]
enum ManifestInterface {
    #[serde(rename = "world-modules-v1")]
    WorldModules,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Manifest {
    #[serde(default, deserialize_with = "deserialize_present_option")]
    appraisals: Option<Value>,
    #[serde(default)] experiment_guides:Vec<ExperimentGuide>,
    #[serde(default)] expressions:Vec<ExpressionDefinition>,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    revision: u64,
    interface: ManifestInterface,
    #[serde(deserialize_with = "deserialize_nullable")]
    body_policy: Option<crate::body::BodyPolicy>,
    #[serde(deserialize_with = "deserialize_nullable")]
    body_policy_pin: Option<DefinitionPin>,
    definitions: Vec<AttributeDefinition>,
    pins: Vec<DefinitionPin>,
    senses: Vec<SenseDefinition>,
    default_senses: Vec<String>,
    sense_pins: Vec<DefinitionPin>,
    acoustics: AcousticPolicy,
    acoustics_pin: DefinitionPin,
    #[serde(deserialize_with = "deserialize_nullable")]
    ranged_policy: Option<crate::projectile::RangedPolicy>,
    #[serde(deserialize_with = "deserialize_nullable")]
    ranged_policy_pin: Option<DefinitionPin>,
    #[serde(default)]
    combat_fits: Vec<combat_fits::CombatFitReference>,
    activity_hosts: Vec<DefinitionPin>,
    reusable_commands: Vec<String>,
    recipe_families: Vec<DefinitionPin>,
}

/// Authored meanings stay immutable in the installed world. The row retains
/// canonical storage while current consumers use validated rules.
pub(crate) struct AuthoredManifest {
    pub row: crate::records::InstalledRow,
    pub revision: u64,
    pub appraisals: Option<Arc<Value>>,
    pub experiment_guides:Vec<ExperimentGuide>,
    pub expressions:Vec<ExpressionDefinition>,
    pub ranged_policy: Option<crate::projectile::RangedPolicy>,
    pub ranged_policy_pin: Option<DefinitionPin>,
    combat_fits: combat_fits::CombatFits,
    pub activity_hosts: Vec<DefinitionPin>,
    pub reusable_commands: Vec<String>,
    pub recipe_families: Vec<DefinitionPin>,
    _storage: ResidentReservation,
}

impl AuthoredManifest {
    pub(crate) fn fit_for(&self, body_profile: &str) -> Option<&crate::combat_pose::ValidatedFit> {
        self.combat_fits.fit_for(body_profile)
    }

    pub(crate) fn has_combat_fits(&self) -> bool {
        !self.combat_fits.is_empty()
    }

    pub(crate) fn fit_digest(&self, body_profile: &str) -> Option<&str> {
        self.combat_fits.fit_digest(body_profile)
    }

    pub(crate) fn fit_for_body(&self, body: &crate::state::Entity) -> Option<&crate::combat_pose::ValidatedFit> {
        self.combat_fits.fit_for_body(
            &body.ordinary_body_profile().id,
            body.appearance.as_ref().and_then(crate::text::JsText::as_unicode),
        )
    }

    pub(crate) fn fitted_guard_for_body(&self, body: &crate::state::Entity) -> Option<&crate::contact::guard::FittedGuardBinding> {
        self.combat_fits.guard_for_body(
            &body.ordinary_body_profile().id,
            body.appearance.as_ref().and_then(crate::text::JsText::as_unicode),
        )
    }

    pub(crate) fn fitted_worn_for_body(&self, body: &crate::state::Entity) -> Option<&crate::contact::material::FittedWear> {
        self.combat_fits.worn_for_body(
            &body.ordinary_body_profile().id,
            body.appearance.as_ref().and_then(crate::text::JsText::as_unicode),
        )
    }

    pub(crate) fn has_fitted_worn_items(&self) -> bool {
        self.combat_fits.has_worn()
    }

    pub(crate) fn fitted_strike_aim(&self, body: &crate::state::Entity, strike: &str) -> Option<&crate::contact::FittedStrikeAim> {
        self.combat_fits.strike_aim_for_body(
            &body.ordinary_body_profile().id,
            body.appearance.as_ref().and_then(crate::text::JsText::as_unicode),
            strike,
        )
    }

    pub(super) fn validate_fitted_equipment(&self, items: &IndexMap<String, ItemDefinitionRead>) -> Result<(), InstallError> {
        self.combat_fits.validate_equipment(items)
    }

    pub(crate) fn maximum_fit_reach(&self, coarse_maximum: f64) -> f64 {
        coarse_maximum * self.combat_fits.maximum_reach_ratio()
    }

    pub(crate) fn longest_duck(&self) -> f64 {
        if self.ranged_policy.as_ref().and_then(|policy| policy.local_avoidance.as_ref()).is_some() {
            self.combat_fits.longest_duck()
        } else {
            0.0
        }
    }

    pub(crate) fn has_strikes(&self) -> bool {
        self.combat_fits.has_strikes()
    }
}

pub(crate) struct PhysicalMeanings {
    pub manifest: AuthoredManifest,
    pub attributes: IndexMap<String, VerifiedDefinition<AttributeDefinition>>,
    pub senses: IndexMap<String, VerifiedDefinition<SenseDefinition>>,
    pub default_senses: Vec<String>,
    pub acoustics: VerifiedDefinition<AcousticPolicy>,
    pub body_policy: Option<VerifiedDefinition<crate::body::BodyPolicy>>,
    pub response_profiles: IndexMap<String, VerifiedDefinition<NativeResponseProfile>>,
    pub status_policy: InstalledStatusPolicy,
    pub calendar: DefinitionPin,
    pub capabilities: StatusCapabilities,
    pub status_work: CompiledStatusWorkMap,
    pub population_work: crate::status::StatusInstallationWork,
    pub work_policy: Arc<InstalledWorkPolicy>,
    pub storage: ResidentReservation,
}

pub(crate) struct PhysicalDefinitionInputs {
    pub manifest: CanonicalInput,
    pub attributes: Vec<DefinitionInput>,
    pub senses: Vec<DefinitionInput>,
    pub acoustics: DefinitionInput,
    pub body_policy: Option<DefinitionInput>,
    pub response_profiles: Vec<DefinitionInput>,
    pub status_policy: CanonicalInput,
    pub work_policy: CanonicalInput,
    pub combat_fits: Vec<combat_fits::CombatFitInput>,
}

pub(crate) fn install_physical_meanings(
    import: &mut RowImport,
    manifest_present: bool,
    statuses_present: bool,
    profiles_present: bool,
    input: PhysicalDefinitionInputs,
    settings_work: crate::work::WorkPolicy,
    budget: &crate::host::ByteBudget,
) -> Result<PhysicalMeanings, InstallError> {
    let manifest_row = rows::take_one_row(
        import,
        "world_manifest",
        "[\"world\"]",
        "moduleManifest",
        manifest_present,
    )?
    .ok_or(InstallError::ParentPresence)?;
    if !manifest_row.extra.is_empty() {
        return Err(InstallError::CurrentFormat);
    }
    let json_layout = Some(size_of::<(usize, String, Value)>());
    let _json = reserve_typed_parse::<Value>(
        &manifest_row.payload,
        size_of::<Value>(),
        json_layout,
        budget,
    )?;
    let manifest_value: Value =
        serde_json::from_str(&manifest_row.payload).map_err(|_| InstallError::DefinitionBody)?;
    {
        let _canonical = reserve_typed_parse::<Value>(
            &input.manifest.canonical,
            size_of::<Value>(),
            json_layout,
            budget,
        )?;
        input.manifest.verify_json(&manifest_value)?;
    }
    // The manifest embeds complete attributes/body/sense definitions. Its
    // construction allowance follows these actual moved fields into their
    // immutable records; no field is decoded under the row-transport budget.
    let array_item = [
        size_of::<ExperimentGuide>(),
        size_of::<ExpressionDefinition>(),
        size_of::<AttributeDefinition>(),
        size_of::<SenseDefinition>(),
        size_of::<DefinitionPin>(),
        size_of::<combat_fits::CombatFitReference>(),
        <crate::body::BodyPolicy as DefinitionAllocation>::array_item_bytes(),
        size_of::<Value>(),
    ]
    .into_iter()
    .max()
    .ok_or(InstallError::Capacity)?;
    let mut construction = reserve_typed_parse::<Manifest>(
        &manifest_row.payload,
        array_item,
        Some(size_of::<(usize, String, Value)>().max(size_of::<(
            serde::__private229::de::Content<'static>,
            serde::__private229::de::Content<'static>,
        )>())),
        budget,
    )?;
    let manifest: Manifest =
        serde_json::from_value(manifest_value).map_err(|_| InstallError::DefinitionFamily("world manifest"))?;
    drop(_json);
    if !interaction::valid(&manifest.experiment_guides,&manifest.expressions) {return Err(InstallError::DefinitionFamily("world guides and expressions"));}
    if manifest.revision == 0
        || manifest.definitions.len() != input.attributes.len()
        || manifest.definitions.len() != manifest.pins.len()
        || manifest.senses.len() != input.senses.len()
        || manifest.senses.len() != manifest.sense_pins.len()
        || match (&manifest.ranged_policy, &manifest.ranged_policy_pin) {
            (None, None) => false,
            (Some(policy), Some(pin)) => !policy.valid(pin),
            _ => true,
        }
        || manifest.body_policy.is_some() != manifest.body_policy_pin.is_some()
    {
        return Err(InstallError::DefinitionBody);
    }
    let combat_fits = combat_fits::CombatFits::new(manifest.combat_fits, input.combat_fits, budget)?;
    let map_keys = input
        .attributes
        .iter()
        .chain(input.senses.iter())
        .try_fold(0usize, |bytes, input| bytes.checked_add(input.pin.id.len()))
        .ok_or(InstallError::Capacity)?;
    let profile_keys = input
        .response_profiles
        .iter()
        .try_fold(0usize, |bytes, input| {
            bytes.checked_add(profile_key_len(&input.pin).ok()?)
        })
        .ok_or(InstallError::Capacity)?;
    let metadata_bytes = heap_sum([
        size_of::<crate::simulation::InstalledWorld>()
            + 2 * size_of::<usize>()
            + align_of::<crate::simulation::InstalledWorld>()
            - 1,
        map_storage::<String, VerifiedDefinition<AttributeDefinition>>(manifest.definitions.len())
            .ok_or(InstallError::Capacity)?,
        map_storage::<String, VerifiedDefinition<SenseDefinition>>(manifest.senses.len())
            .ok_or(InstallError::Capacity)?,
        map_storage::<String, VerifiedDefinition<NativeResponseProfile>>(
            input.response_profiles.len(),
        )
        .ok_or(InstallError::Capacity)?,
        map_keys,
        profile_keys,
        manifest
            .default_senses
            .heap_bytes()
            .ok_or(InstallError::Capacity)?,
    ])
    .ok_or(InstallError::Capacity)?;
    let metadata = budget
        .reserve(metadata_bytes)
        .map_err(|_| InstallError::Capacity)?;
    let mut attributes = IndexMap::with_capacity(manifest.definitions.len());
    for ((definition, pin), input) in manifest
        .definitions
        .into_iter()
        .zip(manifest.pins)
        .zip(input.attributes)
    {
        if input.pin != pin {
            return Err(InstallError::DefinitionPin);
        }
        if let Some(profile) = &definition.practice
            && !profile.valid()
        {
            return Err(InstallError::DefinitionBody);
        }
        let definition = input.verify(definition, &mut construction, budget)?;
        if attributes
            .insert(definition.pin().id.clone(), definition)
            .is_some()
        {
            return Err(InstallError::DefinitionCollision);
        }
    }
    let mut senses = IndexMap::with_capacity(manifest.senses.len());
    for ((definition, pin), input) in manifest
        .senses
        .into_iter()
        .zip(manifest.sense_pins)
        .zip(input.senses)
    {
        if input.pin != pin {
            return Err(InstallError::DefinitionPin);
        }
        let definition = input.verify(definition, &mut construction, budget)?;
        if senses
            .insert(definition.pin().id.clone(), definition)
            .is_some()
        {
            return Err(InstallError::DefinitionCollision);
        }
    }
    validate_sense_binding(&manifest.default_senses, &senses, InstallError::DefinitionPin)?;
    if input.acoustics.pin != manifest.acoustics_pin {
        return Err(InstallError::DefinitionPin);
    }
    let acoustics = input
        .acoustics
        .verify(manifest.acoustics, &mut construction, budget)?;
    let body_policy = match (
        manifest.body_policy,
        manifest.body_policy_pin,
        input.body_policy,
    ) {
        (None, None, None) => None,
        (Some(value), Some(pin), Some(input)) if input.pin == pin => {
            if value.evasion.as_ref().is_some_and(|profile| !profile.valid())
                || value.lethal_attack_review.as_ref().is_some_and(|review| !review.valid())
                || crate::contact::regional::care(Some(&value)).is_some_and(|care| {
                    crate::contact::regional::policy(Some(&value)).is_none() || !care.valid()
                })
                || crate::contact::regional::policy(Some(&value)).is_some_and(|regions| {
                    regions.is_empty() || regions.iter().any(|(key, rule)| {
                        !crate::values::is_safe_record_id(key) || !rule.valid()
                    })
                })
            {
                return Err(InstallError::DefinitionBody);
            }
            Some(input.verify(value, &mut construction, budget)?)
        }
        _ => return Err(InstallError::DefinitionPin),
    };
    let profiles = rows::take_collection(
        import,
        "config_native_response_profiles",
        "[\"world\"]",
        profiles_present,
        true,
    )?;
    if profiles.rows.len() != input.response_profiles.len() {
        return Err(InstallError::DefinitionBody);
    }
    let _profile_inputs = budget
        .reserve(
            map_storage::<String, DefinitionInput>(input.response_profiles.len())
                .and_then(|n| n.checked_add(profile_keys))
                .ok_or(InstallError::Capacity)?,
        )
        .map_err(|_| InstallError::Capacity)?;
    let mut profile_inputs = IndexMap::with_capacity(input.response_profiles.len());
    for input in input.response_profiles {
        let key = profile_key(&input.pin).map_err(|_| InstallError::DefinitionPin)?;
        if profile_inputs.insert(key, input).is_some() {
            return Err(InstallError::DefinitionCollision);
        }
    }
    let mut response_profiles = IndexMap::with_capacity(profiles.rows.len());
    for row in profiles.rows {
        rows::validate_map_row(
            &row,
            "[\"world\"]",
            "nativeResponseProfiles",
            &row.slot,
            profiles.coverage.next_ordinal,
        )?;
        if !row.extra.is_empty() {
            return Err(InstallError::CurrentFormat);
        }
        let mut profile_construction = reserve_typed_parse::<NativeResponseProfile>(
            &row.payload,
            NativeResponseProfile::array_item_bytes(),
            NativeResponseProfile::map_entry_bytes(),
            budget,
        )?;
        let value: NativeResponseProfile =
            serde_json::from_str(&row.payload).map_err(|_| InstallError::DefinitionBody)?;
        let input = profile_inputs
            .shift_remove(&row.slot)
            .ok_or(InstallError::DefinitionPin)?;
        if response_profiles
            .insert(
                row.slot,
                input.verify(value, &mut profile_construction, budget)?,
            )
            .is_some()
        {
            return Err(InstallError::DefinitionCollision);
        }
    }
    if !profile_inputs.is_empty() {
        return Err(InstallError::DefinitionBody);
    }
    let status_row = rows::take_one_row(
        import,
        "config_status_effects",
        "[\"world\"]",
        "statusEffectPolicy",
        statuses_present,
    )?
    .ok_or(InstallError::ParentPresence)?;
    if !status_row.extra.is_empty() {
        return Err(InstallError::CurrentFormat);
    }
    let status_policy =
        InstalledStatusPolicy::parse_verified(&status_row.payload, &input.status_policy, budget)?;
    if let Some(body) = &body_policy
        && !crate::body::validate_nourishment_installation(
            body.value(), &attributes, &status_policy,
            attributes.values().filter(|def| def.value().implementation == "native-health-v1").count() == 1,
        )
    {
        return Err(InstallError::DefinitionBody);
    }
    let calendar = crate::time::local_clock::fixed_day_pin(status_policy.clock_offset_hours);
    // Work invocation identity uses Source canonicalJson(definition), while
    // the stored policy preserves its authored property order. JSON key order
    // changes the pin even when all current values and byte counts agree.
    let status_work =
        crate::status::compile_status_work(&status_policy, &input.status_policy.canonical, budget)?;
    let population_work = crate::status::compile_status_installation(
        &manifest_row.payload,
        &status_policy,
        &status_work,
        body_policy.as_ref().map(VerifiedDefinition::value),
        budget,
    )?;
    let capabilities = StatusCapabilities::compile(&status_policy, budget)?;
    let work_policy = Arc::new(
        InstalledWorkPolicy::verify(
            input.work_policy.canonical,
            input.work_policy.sha256,
            settings_work,
            budget,
        )
        .map_err(|_| InstallError::DefinitionBody)?,
    );
    let manifest_bytes = heap_sum([
        manifest_row.heap_bytes().ok_or(InstallError::Capacity)?,
        manifest.expressions.heap_bytes().ok_or(InstallError::Capacity)?,
        manifest.experiment_guides.heap_bytes().ok_or(InstallError::Capacity)?,
        manifest
            .ranged_policy_pin
            .heap_bytes()
            .ok_or(InstallError::Capacity)?,
        manifest.reusable_commands.heap_bytes().ok_or(InstallError::Capacity)?,
        manifest
            .activity_hosts
            .heap_bytes()
            .ok_or(InstallError::Capacity)?,
        manifest
            .recipe_families
            .heap_bytes()
            .ok_or(InstallError::Capacity)?,
        manifest
            .appraisals
            .as_ref()
            .map_or(Some(0), |value| {
                fresh_json_bytes(value)?.checked_add(size_of::<Value>() + 2 * size_of::<usize>())
            })
            .ok_or(InstallError::Capacity)?,
        manifest
            .ranged_policy
            .heap_bytes()
            .ok_or(InstallError::Capacity)?,
    ])
    .ok_or(InstallError::Capacity)?;
    let manifest_storage = construction
        .split_off(manifest_bytes)
        .map_err(|_| InstallError::Capacity)?;
    let manifest_storage = budget
        .adopt_record(manifest_storage)
        .map_err(|_| InstallError::Capacity)?;
    Ok(PhysicalMeanings {
        storage: budget
            .adopt_record(metadata)
            .map_err(|_| InstallError::Capacity)?,
        manifest: AuthoredManifest {
            _storage: manifest_storage,
            row: manifest_row,
            revision: manifest.revision,
            appraisals: manifest.appraisals.map(Arc::new),
            experiment_guides:manifest.experiment_guides, expressions:manifest.expressions,
            ranged_policy: manifest.ranged_policy,
            ranged_policy_pin: manifest.ranged_policy_pin,
            combat_fits,
            activity_hosts: manifest.activity_hosts,
            reusable_commands: manifest.reusable_commands,
            recipe_families: manifest.recipe_families,
        },
        attributes,
        senses,
        default_senses: manifest.default_senses,
        acoustics,
        body_policy,
        response_profiles,
        status_policy,
        calendar,
        capabilities,
        status_work,
        population_work,
        work_policy,
    })
}
