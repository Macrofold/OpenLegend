//! Immutable authored records used by permitted formatting and dependency
//! checks. Retaining an unused definition never enables its action family.
//! Dynamic state cannot enter this finite owner or be changed through it.

use super::inventory::{ItemDefinitionFields, ItemDefinitionRead, PackingLoad};
use super::rows::{take_collection, take_one_row, validate_map_row};
use super::{CanonicalInput, InstallError, RowImport, WorldChildren};
use crate::host::retained_size::{HeapBytes, heap_record, map_storage};
use crate::records::{InstalledRow, RecordSchema};
use indexmap::IndexMap;
use serde::Deserialize;
use serde_json::Value;
use serde_json::value::RawValue;
use std::mem::size_of;
mod foraging;
mod residency;

pub(crate) enum RetainedOne {
    Null,
    Record(InstalledRow),
}
impl RetainedOne {
    pub(crate) fn payload(&self) -> &str {
        match self {
            Self::Null => "null",
            Self::Record(row) => &row.payload,
        }
    }
}
pub(crate) struct RetainedMap {
    rows: IndexMap<String, InstalledRow>,
    next_ordinal: u64,
}
impl RetainedMap {
    pub(crate) fn len(&self) -> usize {
        self.rows.len()
    }
    pub(crate) fn entries(&self) -> impl Iterator<Item = (&str, &str)> {
        self.rows
            .iter()
            .map(|(key, row)| (key.as_str(), row.payload.as_str()))
    }
    pub(crate) fn get(&self, key: &str) -> Option<&str> {
        self.rows.get(key).map(|row| row.payload.as_str())
    }
    pub(crate) fn id_at(&self, index: usize) -> Option<&str> {
        self.rows.get_index(index).map(|(key, _)| key.as_str())
    }
    pub(crate) fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }
}

// Both structs are deliberately finite. A new WorldState field needs a named
// semantic or read-only owner; it cannot silently enter a generic world bag.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct RetainedDefinitionInputs {
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub knowledge_policy: Option<CanonicalInput>,
    pub item_handling: CanonicalInput,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub gathering_policy: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub work_batch_policy: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub social_offer_policy: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub hearth_definitions: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub assembly_families: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub construction_profile: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub contents_exposure_profiles: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub daily_rain_definitions: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub participation_policy: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub native_strikes: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub native_foraging_profiles: Option<CanonicalInput>,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub supply_opportunities: Option<CanonicalInput>,
    pub food_preparations: CanonicalInput,
    pub cast_definitions: CanonicalInput,
    pub invention_policy: CanonicalInput,
    #[serde(deserialize_with = "crate::values::deserialize_nullable")]
    pub story_policy: Option<CanonicalInput>,
    pub item_definitions: CanonicalInput,
    pub recipes: CanonicalInput,
    pub flight_routes: CanonicalInput,
    pub places: CanonicalInput,
}
pub(crate) struct RetainedDefinitions {
    _storage: Option<crate::host::ResidentReservation>,
    pub knowledge_policy: Option<RetainedOne>,
    pub knowledge_limits: Option<crate::knowledge::KnowledgePolicy>,
    pub item_handling: RetainedOne,
    pub item_handling_pin: crate::values::DefinitionPin,
    pub item_handling_read: ItemHandlingReadPolicy,
    pub gathering_policy: Option<RetainedOne>,
    pub bare_hand_gathering: Option<u64>,
    pub work_batch_policy: Option<RetainedOne>,
    pub social_offer_policy: Option<RetainedOne>,
    pub social_offer_read: Option<SocialOfferReadPolicy>,
    pub hearth_definitions: Option<RetainedMap>,
    pub hearths: IndexMap<String, crate::hearth::InstalledHearth>,
    pub assembly_families: Option<RetainedMap>,
    pub structures: IndexMap<String, crate::assembly::family::InstalledFamily>,
    pub construction_profile: Option<RetainedOne>,
    pub camp_blueprints: Option<crate::assembly::build::CampBlueprints>,
    pub contents_exposure_profiles: Option<RetainedMap>,
    pub daily_rain_definitions: Option<RetainedMap>,
    pub daily_rain: Option<crate::weather::DailyRain>,
    pub participation_policy: Option<RetainedOne>,
    pub participation_read: Option<ParticipationReadPolicy>,
    pub native_strikes: Option<RetainedMap>,
    pub native_strike_read: IndexMap<String, crate::worlds::base_decision_offers::NativeStrikeRead>,
    pub native_foraging_profiles: Option<RetainedMap>,
    pub foraging: crate::worlds::base_foraging::InstalledForaging,
    pub supply_opportunities: Option<RetainedMap>,
    pub food_preparations: RetainedMap,
    pub preparations: IndexMap<String, crate::food_preparation::InstalledPreparation>,
    pub cast_definitions: RetainedMap,
    pub casts: IndexMap<String, crate::casts::InstalledCast>,
    pub invention_policy: RetainedOne,
    pub story_policy: Option<RetainedOne>,
    pub item_definitions: RetainedMap,
    pub items: IndexMap<String, ItemDefinitionRead>,
    pub recipes: RetainedMap,
    pub manufacture: IndexMap<String, crate::manufacturing::InstalledMethod>,
    pub flight_routes: RetainedMap,
    pub flight_corridors: crate::flight::Corridors,
    pub places: RetainedMap,
    pub places_read: crate::reception::InstalledPlaces,
}

impl RetainedDefinitions {
    pub(crate) fn packing_load_for(&self, pin: &crate::values::DefinitionPin) -> Option<u64> {
        self.items.get(&pin.id)?.packing_load
            .or_else(|| self.item_handling_read.packing_load(pin))
    }
}

/// Derived once from the immutable handling policy. Discovery and physical
/// item transitions use the same installed fields.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ItemHandlingReadPolicy {
    default_portable: bool,
    generated_packing_load: Option<u64>,
    enabled: bool,
    actor_body_profiles: Vec<String>,
    pub reach: f64,
    pub pickup_seconds: f64,
    pub pickup_label: String,
    pub pickup_all_label: String,
    pub pickup_all_description: String,
    pub pickup_narration: String,
    pub drop: ItemDropPolicy,
    pub object_body: crate::state::BodyProfile,
    #[serde(default)]
    packing_loads: Vec<PackingLoad>,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ItemDropPolicy {
    pub pile_name: crate::text::JsText,
    pub same_pile_distance: f64,
    pub label: String,
    pub narration: String,
    pub success: String,
    pub unavailable: String,
    pub quantity: String,
    pub needed: String,
    pub support: String,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct SocialOfferReadPolicy {
    pub id: String,
    pub version: u64,
    implementation: SocialOfferImplementation,
    pub pending_seconds: f64,
    pub incoming: u64,
    pub outgoing: u64,
    pub one_pending_per_pair: bool,
    pub messages: SocialOfferReadMessages,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "kebab-case")]
enum SocialOfferImplementation {
    BoundedLocalOffers,
}

#[derive(Debug, Deserialize)]
pub(crate) struct SocialOfferReadMessages {
    pub incoming: crate::text::JsText,
    pub outgoing: crate::text::JsText,
    pub pair: crate::text::JsText,
}
impl SocialOfferReadPolicy {
    /// The two bundled profiles select the same offer family and wording.
    pub(crate) fn copy(&self) -> &'static crate::worlds::base_handover::GiftCopy {
        match self.implementation {
            SocialOfferImplementation::BoundedLocalOffers => &crate::worlds::base_handover::GIFT_COPY,
        }
    }

    pub(crate) fn labels(&self) -> &'static serde_json::value::RawValue {
        match self.implementation {
            SocialOfferImplementation::BoundedLocalOffers => *crate::worlds::base_handover::GIFT_LABELS,
        }
    }

    fn valid(&self) -> bool {
        self.pending_seconds.is_finite()
            && self.pending_seconds > 0.0
            && [self.incoming, self.outgoing]
                .iter()
                .all(|n| *n > 0 && *n <= crate::identity::MAX_SAFE_INTEGER)
            && [
                &self.messages.incoming,
                &self.messages.outgoing,
                &self.messages.pair,
            ]
            .iter()
            .all(|text| !text.trim_is_empty() && text.units_len() <= 1000)
    }
}
impl ItemHandlingReadPolicy {
    pub(super) fn packing_load(&self, pin: &crate::values::DefinitionPin) -> Option<u64> {
        self.packing_loads
            .iter()
            .find(|entry| &entry.definition == pin)
            .map(|entry| entry.load)
    }

    pub(crate) fn can_handle(&self, profile: &str) -> bool {
        self.enabled && self.actor_body_profiles.iter().any(|id| id == profile)
    }
}

/// Only the selected recovery location is needed by body admission and player
/// controls. Keep its immutable authored source beside this shared read header;
/// do not parse the complete policy again for every actor or publication.
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ParticipationReadPolicy {
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option"
    )]
    pub exit_exposure_seconds: Option<f64>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option"
    )]
    pub safe_return_anchor: Option<crate::state::SurfacePoint>,
}

struct Reader<'a> {
    import: &'a mut RowImport,
    children: &'a mut WorldChildren,
    schema: &'a RecordSchema,
    budget: &'a crate::host::ByteBudget,
    preparation: crate::host::ByteReservation,
}
impl Reader<'_> {
    fn json_preparation(&self, source: &str) -> Result<crate::host::ByteReservation, InstallError> {
        super::reserve_typed_parse::<Value>(
            source,
            size_of::<Value>(),
            Some(size_of::<(usize, String, Value)>()),
            self.budget,
        )
    }
    fn presence(
        &mut self,
        field: &str,
        input: Option<&CanonicalInput>,
    ) -> Result<bool, InstallError> {
        let presence = self.children.take(field)?;
        if presence == Some(false) || (presence == Some(true)) != input.is_some() {
            return Err(InstallError::ParentPresence);
        }
        Ok(input.is_some())
    }
    fn plain(&self, table: &str, row: &InstalledRow) -> Result<(), InstallError> {
        let layout = self
            .schema
            .layout(table)
            .map_err(|_| InstallError::CurrentFormat)?;
        if !layout.children.is_empty() || !layout.columns.is_empty() || !row.extra.is_empty() {
            return Err(InstallError::CurrentFormat);
        }
        Ok(())
    }
    fn one(
        &mut self,
        field: &str,
        table: &str,
        input: Option<CanonicalInput>,
    ) -> Result<Option<RetainedOne>, InstallError> {
        // Gathering explicitly supports null in the current model. It is a
        // present null policy with no child SQL row, not an omitted policy.
        if field == "gatheringPolicy"
            && input
                .as_ref()
                .is_some_and(|input| input.canonical == "null")
        {
            let input = input.ok_or(InstallError::DefinitionBody)?;
            input.verify_json(&Value::Null)?;
            if self.children.take(field)? != Some(false) {
                return Err(InstallError::ParentPresence);
            }
            take_one_row(self.import, table, "[\"world\"]", field, false)?;
            return Ok(Some(RetainedOne::Null));
        }
        let present = self.presence(field, input.as_ref())?;
        let value = take_one_row(self.import, table, "[\"world\"]", field, present)?;
        match (value, input) {
            (Some(row), Some(input)) => {
                self.plain(table, &row)?;
                let mut _parsing = self.json_preparation(&row.payload)?;
                let value =
                    serde_json::from_str(&row.payload).map_err(|_| InstallError::CurrentFormat)?;
                _parsing = super::typed_parse::finish_json_parse(_parsing, &row.payload, &value)?;
                let _verification = self.json_preparation(&input.canonical)?;
                input.verify_json(&value)?;
                Ok(Some(RetainedOne::Record(row)))
            }
            (None, None) => Ok(None),
            _ => Err(InstallError::ParentPresence),
        }
    }
    fn map(
        &mut self,
        field: &str,
        table: &str,
        input: Option<CanonicalInput>,
    ) -> Result<Option<RetainedMap>, InstallError> {
        self.verified_map(field, table, input)
            .map(|verified| verified.map(|(rows, _)| rows))
    }
    fn verified_map(
        &mut self,
        field: &str,
        table: &str,
        input: Option<CanonicalInput>,
    ) -> Result<Option<(RetainedMap, CanonicalInput)>, InstallError> {
        let Some((rows, input)) = self.map_rows(field, table, input)? else {
            return Ok(None);
        };
        // Raw row transport does not fund this temporary semantic JSON tree.
        // Keep only completed row decodes through the independent pin check.
        let mut decoding = self
            .budget
            .reserve(
                map_storage::<String, Value>(
                    rows.len().checked_mul(2).ok_or(InstallError::Capacity)?,
                )
                .and_then(|bytes| {
                    rows.entries()
                        .try_fold(bytes, |bytes, (id, _)| bytes.checked_add(id.len()))
                })
                .ok_or(InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        let mut assembled = serde_json::Map::new();
        for row in rows.rows.values() {
            let parsing = self.json_preparation(&row.payload)?;
            let value =
                serde_json::from_str(&row.payload).map_err(|_| InstallError::CurrentFormat)?;
            decoding
                .merge(super::typed_parse::finish_json_parse(
                    parsing,
                    &row.payload,
                    &value,
                )?)
                .map_err(|_| InstallError::Capacity)?;
            assembled.insert(row.slot.clone(), value);
        }
        let _verification = self.json_preparation(&input.canonical)?;
        input.verify_json(&Value::Object(assembled))?;
        Ok(Some((rows, input)))
    }
    // Placement and completeness have one owner, independent of each family's
    // typed content validation. In particular, Place text must not pass through
    // serde_json::Value before the existing JsText decoder sees its UTF16 units.
    fn map_rows(
        &mut self,
        field: &str,
        table: &str,
        input: Option<CanonicalInput>,
    ) -> Result<Option<(RetainedMap, CanonicalInput)>, InstallError> {
        let present = self.presence(field, input.as_ref())?;
        let collection = take_collection(self.import, table, "[\"world\"]", present, true)?;
        let Some(input) = input else { return Ok(None) };
        let count = collection.rows.len();
        let backing = map_storage::<String, InstalledRow>(
            count.checked_mul(2).ok_or(InstallError::Capacity)?,
        )
        .and_then(|bytes| {
            collection
                .rows
                .iter()
                .try_fold(bytes, |bytes, row| bytes.checked_add(row.slot.len()))
        })
        .ok_or(InstallError::Capacity)?;
        self.preparation
            .resize(
                self.preparation
                    .bytes()
                    .checked_add(backing)
                    .ok_or(InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        let mut rows = IndexMap::new();
        rows.try_reserve(count)
            .map_err(|_| InstallError::Capacity)?;
        for row in collection.rows {
            validate_map_row(
                &row,
                "[\"world\"]",
                field,
                &row.slot,
                collection.coverage.next_ordinal,
            )?;
            self.plain(table, &row)?;
            if rows.contains_key(&row.slot) {
                return Err(InstallError::DuplicateRow);
            }
            rows.insert(row.slot.clone(), row);
        }
        Ok(Some((
            RetainedMap {
                rows,
                next_ordinal: collection.coverage.next_ordinal,
            },
            input,
        )))
    }
}

pub(crate) fn install_retained(
    import: &mut RowImport,
    children: &mut WorldChildren,
    input: RetainedDefinitionInputs,
    schema: &RecordSchema,
    activity: &crate::activity::ActivityLimits,
    profile: (&str, u64),
    family_pins: &[crate::values::DefinitionPin],
    attributes: &dyn crate::status::AttributeDefinitions,
    maximum_extent: f64,
    clock_offset: f64,
    finite_rain: Option<&crate::weather::FiniteRainInput>,
    budget: &crate::host::ByteBudget,
) -> Result<(RetainedDefinitions, Option<crate::weather::FiniteRain>), InstallError> {
    let mut r = Reader {
        import,
        children,
        schema,
        budget,
        preparation: budget.reserve(0).map_err(|_| InstallError::Capacity)?,
    };
    let knowledge_policy = r.one(
        "knowledgePolicy",
        "config_knowledge",
        input.knowledge_policy,
    )?;
    let handling_pin = crate::manufacturing::item_handling_pin(&input.item_handling.canonical)?;
    let item_handling = r
        .one(
            "itemHandling",
            "config_item_handling",
            Some(input.item_handling),
        )?
        .ok_or(InstallError::ParentPresence)?;
    // These derived copies outlive Reader::one's comparison trees. Transfer
    // their preparation only after the final resident owner is admitted.
    let _item_handling_preparation = super::reserve_typed_parse::<ItemHandlingReadPolicy>(
        item_handling.payload(),
        size_of::<String>(),
        None,
        budget,
    )?;
    let item_handling_read: ItemHandlingReadPolicy =
        serde_json::from_str(item_handling.payload()).map_err(|_| InstallError::CurrentFormat)?;
    let drop = &item_handling_read.drop;
    if !(0.0..=3600.0).contains(&item_handling_read.pickup_seconds)
        || !(drop.same_pile_distance > 0.0 && drop.same_pile_distance <= item_handling_read.reach)
        || drop.pile_name.trim_is_empty()
        || [&item_handling_read.pickup_label, &item_handling_read.pickup_all_label,
            &item_handling_read.pickup_all_description, &item_handling_read.pickup_narration]
            .into_iter().any(|text| text.trim().is_empty())
        || [&drop.label, &drop.narration, &drop.success, &drop.unavailable,
            &drop.quantity, &drop.needed, &drop.support]
            .into_iter().any(|text| text.trim().is_empty())
    {
        return Err(InstallError::CurrentFormat);
    }
    let participation_policy = r.one(
        "participationPolicy",
        "config_participation",
        input.participation_policy,
    )?;
    let _participation_preparation = participation_policy
        .as_ref()
        .map(|policy| {
            super::reserve_typed_parse::<Option<ParticipationReadPolicy>>(
                policy.payload(),
                size_of::<usize>(),
                None,
                budget,
            )
        })
        .transpose()?;
    let participation_read = participation_policy
        .as_ref()
        .map(|policy| serde_json::from_str(policy.payload()))
        .transpose()
        .map_err(|_| InstallError::CurrentFormat)?
        .flatten();
    let knowledge_limits = knowledge_policy
        .as_ref()
        .map(|policy| {
            serde_json::from_str::<Option<crate::knowledge::KnowledgePolicy>>(policy.payload())
        })
        .transpose()
        .map_err(|_| InstallError::CurrentFormat)?
        .flatten();
    let native_strikes = r.map(
        "nativeStrikes",
        "config_native_strikes",
        input.native_strikes,
    )?;
    let count = native_strikes.as_ref().map_or(0, RetainedMap::len);
    let typed_bound = native_strikes
        .as_ref()
        .into_iter()
        .flat_map(RetainedMap::entries)
        .try_fold(
            crate::host::retained_size::map_storage::<
                String,
                crate::worlds::base_decision_offers::NativeStrikeRead,
            >(count)
            .ok_or(InstallError::Capacity)?,
            |n, (key, body)| {
                n.checked_add(
                    crate::experience::encoded_body_bound(body)
                        .map_err(|_| InstallError::Capacity)?,
                )
                .and_then(|n| n.checked_add(key.len()))
                .ok_or(InstallError::Capacity)
            },
        )?;
    let _typed_preparation = budget
        .reserve(typed_bound)
        .map_err(|_| InstallError::Capacity)?;
    let mut native_strike_read = IndexMap::with_capacity(count);
    for (key, body) in native_strikes
        .as_ref()
        .into_iter()
        .flat_map(RetainedMap::entries)
    {
        let read: crate::worlds::base_decision_offers::NativeStrikeRead =
            serde_json::from_str(body).map_err(|_| InstallError::CurrentFormat)?;
        if !read.valid(key) {
            return Err(InstallError::CurrentFormat);
        }
        native_strike_read.insert(key.to_owned(), read);
    }
    let social_offer_policy = r.one(
        "socialOfferPolicy",
        "config_social_offers",
        input.social_offer_policy,
    )?;
    let _social_offer_preparation = social_offer_policy
        .as_ref()
        .map(|policy| {
            super::reserve_typed_parse::<Option<SocialOfferReadPolicy>>(
                policy.payload(),
                size_of::<String>(),
                None,
                budget,
            )
        })
        .transpose()?;
    let social_offer_read = social_offer_policy
        .as_ref()
        .map(|policy| {
            serde_json::from_str::<Option<SocialOfferReadPolicy>>(policy.payload())
                .map_err(|_| InstallError::CurrentFormat)
        })
        .transpose()?
        .flatten();
    if social_offer_read
        .as_ref()
        .is_some_and(|policy| !policy.valid())
    {
        return Err(InstallError::CurrentFormat);
    }
    let invention_policy = r
        .one(
            "inventionPolicy",
            "config_invention",
            Some(input.invention_policy),
        )?
        .ok_or(InstallError::ParentPresence)?;
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase")]
    struct InventionRead {
        agent_locked: bool,
    }
    let invention: InventionRead = serde_json::from_str(invention_policy.payload())
        .map_err(|_| InstallError::CurrentFormat)?;
    if !invention.agent_locked {
        return Err(InstallError::UnsupportedFamily("autonomous-invention"));
    }
    let (places, places_input) = r
        .map_rows("places", "definition_places", Some(input.places))?
        .ok_or(InstallError::ParentPresence)?;
    let places_read = crate::reception::InstalledPlaces::install(&places, &places_input, budget)?;
    let (native_foraging_profiles, foraging_input) = match r.verified_map(
        "nativeForagingProfiles",
        "config_native_foraging_profiles",
        input.native_foraging_profiles,
    )? {
        Some((rows, canonical)) => (Some(rows), Some(canonical)),
        None => (None, None),
    };
    let (item_definitions, item_input) = r
        .verified_map(
            "itemDefinitions",
            "definition_items",
            Some(input.item_definitions),
        )?
        .ok_or(InstallError::ParentPresence)?;
    let (foraging, _foraging_preparation) =
        foraging::prepare(foraging_input.as_ref(), &item_input, budget)?;
    let assembly = r.verified_map(
        "assemblyFamilies",
        "config_assembly_families",
        input.assembly_families,
    )?;
    let assembly_canonical = assembly
        .as_ref()
        .map(|(rows, input)| canonical_entries(rows, input, budget))
        .transpose()?;
    let (structures, _construction_families_preparation, finite_rain) =
        if let Some((_, canonical)) = &assembly_canonical {
            let (families, preparation) =
                crate::assembly::family::prepare(canonical, budget)?;
            let cue = finite_rain
                .map(|cue| cue.verify(canonical, budget))
                .transpose()?;
            (families, preparation, cue)
        } else {
            if finite_rain.is_some() {
                return Err(InstallError::DefinitionBody);
            }
            (
                IndexMap::new(),
                budget.reserve(0).map_err(|_| InstallError::Capacity)?,
                None,
            )
        };
    let contents_exposure_input = r.verified_map(
        "contentsExposureProfiles",
        "config_contents_exposure_profiles",
        input.contents_exposure_profiles,
    )?;
    let exposure = contents_exposure_input.as_ref()
        .map(|(rows, input)| canonical_entries(rows, input, budget)).transpose()?;
    let (mut items, _item_preparation) = prepare_items(
        &item_definitions,
        &item_input,
        assembly.as_ref().map(|(rows, _)| rows),
        exposure.as_ref().map(|(_, canonical)| canonical),
        attributes,
        maximum_extent,
        budget,
    )?;
    for structure in structures.values() {
        if let crate::assembly::family::FamilyRules::Boundary(rules) = &structure.rules {
            rules.validate_damage(&items, attributes, maximum_extent)?;
        }
    }
    std::mem::drop(exposure);
    let contents_exposure_profiles = contents_exposure_input.map(|(rows, _)| rows);
    let hearths_input = r.verified_map(
        "hearthDefinitions", "config_hearth_definitions", input.hearth_definitions,
    )?;
    let (_hearth_preparation, hearths) = match hearths_input.as_ref() {
        Some((loaded, exact)) => prepare_hearths(loaded, exact, &items, maximum_extent, budget)?,
        None => (budget.reserve(0).map_err(|_| InstallError::Capacity)?, IndexMap::new()),
    };
    let hearth_definitions = hearths_input.map(|(loaded, _)| loaded);
    let (food_preparations, preparation_input) = r
        .verified_map("foodPreparations", "config_food_preparations", Some(input.food_preparations))?
        .ok_or(InstallError::ParentPresence)?;
    let (preparations, _preparation_storage) =
        prepare_food(&food_preparations, &preparation_input, &items, activity, budget)?;
    let gathering_policy = r.one(
        "gatheringPolicy",
        "config_gathering",
        input.gathering_policy,
    )?;
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct GatheringRead {
        #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
        bare_hand_quantity: u64,
    }
    let bare_hand_gathering = match gathering_policy.as_ref().map(RetainedOne::payload) {
        None | Some("null") => None,
        Some(policy) => {
            let policy: GatheringRead =
                serde_json::from_str(policy).map_err(|_| InstallError::DefinitionBody)?;
            if policy.bare_hand_quantity == 0 {
                return Err(InstallError::DefinitionBody);
            }
            Some(policy.bare_hand_quantity)
        }
    };
    let (cast_definitions, cast_input) = r
        .verified_map("castDefinitions", "config_cast_definitions", Some(input.cast_definitions))?
        .ok_or(InstallError::ParentPresence)?;
    let (_cast_canonical_storage, cast_canonical) =
        canonical_entries(&cast_definitions, &cast_input, budget)?;
    let mut cast_preparation = budget
        .reserve(map_storage::<String, crate::casts::InstalledCast>(cast_definitions.len())
            .ok_or(InstallError::Capacity)?)
        .map_err(|_| InstallError::Capacity)?;
    let mut casts = IndexMap::with_capacity(cast_definitions.len());
    for (id, body) in cast_definitions.entries() {
        let storage = super::reserve_typed_parse::<crate::casts::Definition>(body, id.len(), None, budget)?;
        let definition: crate::casts::Definition =
            serde_json::from_str(body).map_err(|_| InstallError::DefinitionBody)?;
        cast_preparation.merge(storage).map_err(|_| InstallError::Capacity)?;
        let canonical = cast_canonical.get(id).ok_or(InstallError::DefinitionBody)?;
        casts.insert(id.to_owned(), definition.install(id, canonical.get())?);
    }
    let flight_routes = r
        .map(
            "flightRoutes",
            "sim_flight_routes",
            Some(input.flight_routes),
        )?
        .ok_or(InstallError::ParentPresence)?;
    let mut flight_preparation = budget
        .reserve(
            map_storage::<String, crate::flight::Corridor>(flight_routes.len())
                .ok_or(InstallError::Capacity)?,
        )
        .map_err(|_| InstallError::Capacity)?;
    let mut flight_corridors = IndexMap::with_capacity(flight_routes.len());
    for (id, body) in flight_routes.entries() {
        let storage =
            super::reserve_typed_parse::<crate::flight::Corridor>(body, id.len(), None, budget)?;
        flight_preparation
            .merge(storage)
            .map_err(|_| InstallError::Capacity)?;
        let route = crate::flight::install_corridor(body, budget)?;
        flight_corridors.insert(id.to_owned(), route);
    }
    let (recipes, recipe_input) = r
        .verified_map("recipes", "definition_recipes", Some(input.recipes))?
        .ok_or(InstallError::ParentPresence)?;
    let (_recipe_canonical_storage, recipe_canonical) =
        canonical_entries(&recipes, &recipe_input, budget)?;
    let mut method_storage = budget.reserve(
        map_storage::<String, crate::manufacturing::InstalledMethod>(recipes.len())
            .ok_or(InstallError::Capacity)?,
    ).map_err(|_| InstallError::Capacity)?;
    let mut manufacture = IndexMap::new();
    for (id, body) in recipes.entries() {
        let mut prepared = super::reserve_typed_parse::<crate::manufacturing::Definition<'_>>(
            body,
            size_of::<crate::manufacturing::Input>()
                .max(size_of::<crate::manufacturing::Output>()).max(128),
            Some(size_of::<(&str, &RawValue)>()),
            budget,
        )?;
        let decoded: crate::manufacturing::Definition<'_> =
            serde_json::from_str(body).map_err(|_| InstallError::DefinitionBody)?;
        let canonical = recipe_canonical.get(id).ok_or(InstallError::DefinitionBody)?.get();
        if let Some(method) = decoded.install(
            id,
            canonical,
            profile,
            family_pins,
            &handling_pin,
            &items,
            &item_definitions,
            assembly_canonical.as_ref().map(|(_, rows)| rows),
            budget,
            (
                item_handling_read.default_portable,
                item_handling_read.generated_packing_load,
            ),
        )? {
            prepared
                .resize(
                    id.len()
                        .checked_add(method.heap_bytes().ok_or(InstallError::Capacity)?)
                        .ok_or(InstallError::Capacity)?,
                )
                .map_err(|_| InstallError::Capacity)?;
            method_storage
                .merge(prepared)
                .map_err(|_| InstallError::Capacity)?;
            // A method at a kind of piece that nobody can build could never run.
            if method.station.as_deref()
                .is_some_and(|kind| crate::hearth::station(&hearths, kind).is_none())
            {
                return Err(InstallError::DefinitionBody);
            }
            manufacture.insert(id.to_owned(), method);
        }
    }
    std::mem::drop(assembly_canonical);
    let assembly_families = assembly.map(|(rows, _)| rows);
    // Resolve the exact display pin once for each installed physical record.
    // An unavailable method leaves its ordinary physical item intact.
    for index in 0..items.len() {
        let (_, item) = items.get_index(index).ok_or(InstallError::DefinitionBody)?;
        let Some(record) = &item.recipe_record else { continue };
        let id = &record.method.id;
        let (Some(body), Some(canonical)) = (recipes.get(id), recipe_canonical.get(id)) else {
            continue;
        };
        let _workspace = super::reserve_typed_parse::<crate::manufacturing::Definition<'_>>(
            body, 128, Some(size_of::<(&str, &RawValue)>()), budget,
        )?;
        let definition: crate::manufacturing::Definition<'_> =
            serde_json::from_str(body).map_err(|_| InstallError::DefinitionBody)?;
        let available = definition.supports_record(
            &record.method, canonical.get(), family_pins, &handling_pin, &items,
        )?;
        items.get_index_mut(index).and_then(|(_, item)| item.recipe_record.as_mut())
            .ok_or(InstallError::DefinitionBody)?.available = available;
    }
    let construction_profile = r.one(
        "constructionProfile",
        "config_construction_profile",
        input.construction_profile,
    )?;
    let camp_blueprints = crate::assembly::build::CampBlueprints::install(
        construction_profile.as_ref().map(RetainedOne::payload), &structures, &items, budget,
    )?;
    let (daily_rain_definitions, daily_rain) = {
        let rows = r.verified_map(
            "dailyRainDefinitions", "config_daily_rain_definitions", input.daily_rain_definitions,
        )?;
        let canonical = rows.as_ref().map(|(rows, input)| canonical_entries(rows, input, budget))
            .transpose()?;
        let selected = crate::weather::install_daily(
            construction_profile.as_ref().map(RetainedOne::payload),
            canonical.as_ref().map(|(_, canonical)| canonical), clock_offset, budget,
        )?;
        (rows.map(|(rows, _)| rows), selected)
    };
    let mut installed = RetainedDefinitions {
        _storage: None,
        knowledge_policy,
        knowledge_limits,
        item_handling,
        item_handling_pin: handling_pin,
        item_handling_read,
        gathering_policy,
        bare_hand_gathering,
        work_batch_policy: r.one(
            "workBatchPolicy",
            "config_work_batches",
            input.work_batch_policy,
        )?,
        social_offer_policy,
        social_offer_read,
        hearth_definitions,
        hearths,
        assembly_families,
        structures,
        construction_profile,
        camp_blueprints,
        contents_exposure_profiles,
        daily_rain_definitions,
        daily_rain,
        participation_policy,
        participation_read,
        native_strikes,
        native_strike_read,
        native_foraging_profiles,
        foraging,
        supply_opportunities: r.map(
            "supplyOpportunities",
            "config_supply_opportunities",
            input.supply_opportunities,
        )?,
        food_preparations,
        preparations,
        cast_definitions,
        casts,
        invention_policy,
        story_policy: r.one("storyPolicy", "config_story", input.story_policy)?,
        item_definitions,
        items,
        recipes,
        manufacture,
        flight_routes,
        flight_corridors,
        places,
        places_read,
    };
    installed._storage = Some(
        budget
            .reserve_record(installed.heap_bytes().ok_or(InstallError::Capacity)?)
            .map_err(|_| InstallError::Capacity)?,
    );
    installed.places_read.finish_install();
    Ok((installed, finite_rain))
}

/// Read each exact installed definition once, alongside its canonical pin.
fn prepare_hearths(
    definitions: &RetainedMap,
    input: &CanonicalInput,
    items: &IndexMap<String, ItemDefinitionRead>,
    maximum_extent: f64,
    budget: &crate::host::ByteBudget,
) -> Result<(crate::host::ByteReservation, IndexMap<String, crate::hearth::InstalledHearth>), InstallError> {
    let (_canonical_storage, canonical) = canonical_entries(definitions, input, budget)?;
    let mut storage = budget.reserve(
        map_storage::<String, crate::hearth::InstalledHearth>(definitions.len())
            .ok_or(InstallError::Capacity)?,
    ).map_err(|_| InstallError::Capacity)?;
    let mut hearths = IndexMap::with_capacity(definitions.len());
    for (id, body) in definitions.entries() {
        let parsed = super::reserve_typed_parse::<crate::hearth::Definition>(body, 0, None, budget)?;
        let definition: crate::hearth::Definition = serde_json::from_str(body)
            .map_err(|_| InstallError::DefinitionBody)?;
        storage.merge(parsed).map_err(|_| InstallError::Capacity)?;
        let exact = canonical.get(id).ok_or(InstallError::DefinitionBody)?;
        hearths.insert(id.to_owned(), definition.install(id, exact.get(), items, maximum_extent)?);
    }
    Ok((storage, hearths))
}

/// Compile the facts used by custody and visible stock from the already
/// verified release. Each nested canonical record has the exact Source pin.
fn canonical_entries<'a>(
    definitions: &RetainedMap,
    input: &'a CanonicalInput,
    budget: &crate::host::ByteBudget,
) -> Result<(crate::host::ByteReservation, IndexMap<String, &'a RawValue>), InstallError> {
    let storage = budget.reserve(input.canonical.len().checked_add(
        map_storage::<String, &RawValue>(definitions.len().checked_mul(2)
            .ok_or(InstallError::Capacity)?).ok_or(InstallError::Capacity)?
    ).ok_or(InstallError::Capacity)?).map_err(|_| InstallError::Capacity)?;
    let canonical = serde_json::from_str(&input.canonical).map_err(|_| InstallError::DefinitionBody)?;
    Ok((storage, canonical))
}

fn prepare_food(
    definitions: &RetainedMap,
    input: &CanonicalInput,
    items: &IndexMap<String, ItemDefinitionRead>,
    limits: &crate::activity::ActivityLimits,
    budget: &crate::host::ByteBudget,
) -> Result<
    (
        IndexMap<String, crate::food_preparation::InstalledPreparation>,
        crate::host::ByteReservation,
    ),
    InstallError,
> {
    use crate::food_preparation::{Definition, InstalledPreparation};
    let (_canonical_storage, canonical) = canonical_entries(definitions, input, budget)?;
    let mut storage = budget.reserve(
        map_storage::<String, InstalledPreparation>(definitions.len())
            .ok_or(InstallError::Capacity)?,
    ).map_err(|_| InstallError::Capacity)?;
    let mut preparations = IndexMap::new();
    preparations.try_reserve(definitions.len()).map_err(|_| InstallError::Capacity)?;
    for (id, body) in definitions.entries() {
        let array_entry = size_of::<crate::food_preparation::Ingredient>()
            .max(size_of::<crate::state::Yield>());
        let mut prepared = super::reserve_typed_parse::<Definition>(body, array_entry, None, budget)?;
        let definition: Definition =
            serde_json::from_str(body).map_err(|_| InstallError::DefinitionBody)?;
        let exact = canonical.get(id).ok_or(InstallError::DefinitionBody)?.get();
        let value = definition.install(id, exact, items, limits, budget)?;
        prepared.resize(
            id.len().checked_add(value.heap_bytes().ok_or(InstallError::Capacity)?)
                .ok_or(InstallError::Capacity)?
        ).map_err(|_| InstallError::Capacity)?;
        storage.merge(prepared).map_err(|_| InstallError::Capacity)?;
        preparations.insert(id.to_owned(), value);
    }
    Ok((preparations, storage))
}

fn prepare_items(
    definitions: &RetainedMap,
    input: &CanonicalInput,
    assembly: Option<&RetainedMap>,
    exposure: Option<&IndexMap<String, &RawValue>>,
    attributes: &dyn crate::status::AttributeDefinitions,
    maximum_extent: f64,
    budget: &crate::host::ByteBudget,
) -> Result<
    (
        IndexMap<String, ItemDefinitionRead>,
        crate::host::ByteReservation,
    ),
    InstallError,
> {
    let (_canonical_storage, canonical) = canonical_entries(definitions, input, budget)?;
    let mut workspace = budget
        .reserve(
            map_storage::<String, ItemDefinitionRead>(definitions.len())
                .ok_or(InstallError::Capacity)?,
        )
        .map_err(|_| InstallError::Capacity)?;
    let mut items = IndexMap::new();
    let mut laws = crate::material_exposure::ExposureLaws::new(
        assembly.map_or(0, RetainedMap::len),
        assembly.into_iter().flat_map(|rows| rows.entries().map(|(key, _)| key)),
        maximum_extent,
        attributes,
        budget,
    )?;
    items
        .try_reserve(definitions.len())
        .map_err(|_| InstallError::Capacity)?;
    for (id, source) in definitions.entries() {
        let mut preparation = super::reserve_typed_parse::<ItemDefinitionFields>(
            source,
            size_of::<String>(),
            None,
            budget,
        )?;
        let value: ItemDefinitionFields =
            serde_json::from_str(source).map_err(|_| InstallError::DefinitionBody)?;
        let exact = canonical.get(id).ok_or(InstallError::DefinitionBody)?.get();
        let value = ItemDefinitionRead::from_verified(id, exact, value, assembly, exposure, &mut laws, budget)?;
        preparation
            .resize(
                id.len()
                    .checked_add(value.heap_bytes().ok_or(InstallError::Capacity)?)
                    .ok_or(InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        workspace
            .merge(preparation)
            .map_err(|_| InstallError::Capacity)?;
        items.insert(id.to_owned(), value);
    }
    Ok((items, workspace))
}
