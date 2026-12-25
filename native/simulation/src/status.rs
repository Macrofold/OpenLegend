//! Installed attribute/status arithmetic. These are the existing trusted family
//! operators and authored data, never generated executable code or world tuning.

use crate::state::{Entity, UnconvertedField};
use crate::values::{
    ArithmeticAttributeMeaning, ArithmeticMeaning, ArithmeticRateChoice, AttributeValue,
    DefinitionPin, NativeValueDemand, NativeValueWindow, ValueError, deserialize_present_option,
    deserialize_safe_integer,
};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};
mod decode;
mod residency;
pub(crate) use residency::InstalledStatusPolicy;
mod integration;
pub(crate) use integration::{
    BodyPeriodicChange, BodyRate, BodyRates, StatusIntegrationCursor, StatusIntegrationStep,
};
mod rates;
pub(crate) use rates::*;
mod forecast;
pub(crate) use forecast::{
    AttributeRates, StatusDeadline, attribute_boundary, current_status_deadline, status_deadline,
    until_threshold,
};
mod projection;
pub(crate) use projection::*;
mod roster;
pub(crate) use roster::{StatusRoster, StatusRosters};

mod work;
pub(crate) use work::{
    CompiledStatusWork, CompiledStatusWorkMap, StatusInstallationWork, compile_status_installation,
    compile_status_work,
};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttributePresentation {
    pub icon: String,
    pub color: String,
    /// `false`: this quality's statuses speak for it, so the compact HUD shows no bar.
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub hud: Option<bool>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct NativeHealth {
    pub units: String,
    pub precision: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "lowercase", deny_unknown_fields)]
pub enum AttributeSchema {
    Number {
        min: f64,
        max: f64,
        initial: f64,
        unit: String,
    },
    Category {
        choices: Vec<String>,
        initial: String,
    },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConditionBand {
    pub below: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub inclusive: Option<bool>,
    pub text: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ConditionPolicy {
    pub bands: Vec<ConditionBand>,
    pub clear_text: String,
    pub recovery_margin: f64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub critical_severity: u64,
    pub review_seconds: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttributeConcern {
    pub below: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub unit: Option<String>,
    pub text: String,
    pub mode: String,
    pub notify: bool,
    pub reconsider: bool,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub recovery_margin: Option<f64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Reservoir {
    pub drain_per_second: f64,
    pub replenish_per_second: f64,
    pub work_seconds: f64,
    pub action_label: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttributeCriticalComparison {
    pub operator: String,
    pub value: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub unit: Option<String>,
    pub rounding: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(untagged, deny_unknown_fields)]
pub enum AttributeCriticalPredicate {
    Compare {
        compare: AttributeCriticalComparison,
    },
    Concern {
        #[serde(rename = "concernActive")]
        concern_active: bool,
    },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CoachingEligibility {
    pub communication: String,
    pub manual_work: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticePresentation {
    pub ranks: [String; 2],
    pub unavailable_rank: String,
    pub effect: String,
    pub progress: String,
    pub authored_starting: String,
    pub evidence_heading: String,
    pub evidence_item: String,
    pub evidence_fallback: String,
    pub lane_out_of_reach: String,
    pub lane_blocked: String,
    pub lane_unsafe: String,
    pub practice_description: String,
    pub practice_activity_label: String,
    pub selected_tool: String,
    pub missing_tool: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub target_chance: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CoachingPresentation {
    pub coaching_activity_label: String,
    pub receive_label: String,
    pub give_label: String,
    pub feedback_description: String,
    pub withdraw_label: String,
    pub withdraw_description: String,
    pub unavailable: String,
    pub observation_required: String,
    pub end_result: String,
    pub observed_event: String,
    pub complete_result: String,
    pub coach_complete_result: String,
    pub cancel_result: String,
    pub ended_event: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticeProfile {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub coaching: Option<PracticeCoaching>,
    pub presentation: PracticePresentation,
    pub family: DefinitionPin,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub independent_releases: u64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub miss_reduction: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub spread: Option<PracticeSpread>,
    pub windup_seconds: f64,
    pub lane_margin: f64,
    pub practice_label: String,
    pub scope: String,
    pub guidance: String,
    pub improved_text: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticeCoaching {
    pub eligibility: CoachingEligibility,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub coached_releases: u64,
    pub feedback_seconds: f64,
    pub communication_range: f64,
    pub label: String,
    pub presentation: CoachingPresentation,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PracticeSpread {
    pub quick_radius_degrees: [f64; 2],
    pub settled_radius_degrees: [f64; 2],
    pub settling_seconds: f64,
    pub excellent_factor: f64,
    pub poor_factor: f64,
}

impl PracticeSpread {
    pub(crate) fn valid(&self) -> bool {
        let [quick, practiced_quick] = self.quick_radius_degrees;
        let [settled, practiced_settled] = self.settled_radius_degrees;
        settled.is_finite()
            && practiced_settled > 0.0
            && practiced_settled < settled
            && settled < quick
            && practiced_settled < practiced_quick
            && practiced_quick < quick
            && self.maximum_degrees() < 90.0
            && self.settling_seconds.is_finite()
            && self.settling_seconds > 0.0
            && self.excellent_factor > 0.0
            && self.excellent_factor <= 1.0
            && self.poor_factor >= 1.0
    }

    /// Largest authored cone across ranks, settle time and timing outcomes.
    pub(crate) fn maximum_degrees(&self) -> f64 {
        self.quick_radius_degrees[0] * self.poor_factor
    }
}

impl PracticeProfile {
    pub(crate) fn valid(&self) -> bool {
        self.independent_releases > 0
            && self.windup_seconds.is_finite()
            && self.windup_seconds > 0.0
            && self.lane_margin.is_finite()
            && self.lane_margin > 0.0
            && self
                .miss_reduction
                .is_none_or(|reduction| (0.0..1.0).contains(&reduction))
            && self
                .spread
                .as_ref()
                .is_none_or(|spread| self.miss_reduction.is_none() && spread.valid())
            && self.coaching.as_ref().is_none_or(|coaching| {
                coaching.coached_releases > 0
                    && coaching.coached_releases <= self.independent_releases
                    && coaching.feedback_seconds.is_finite()
                    && coaching.feedback_seconds > 0.0
                    && coaching.communication_range.is_finite()
                    && coaching.communication_range > 0.0
                    && coaching.eligibility.communication == "spoken"
            })
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttributeDefinition {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub native_health: Option<NativeHealth>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub practice: Option<PracticeProfile>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub meaning: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub condition: Option<ConditionPolicy>,
    pub id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    pub implementation: String,
    pub name: String,
    pub disclosure: String,
    pub presentation: AttributePresentation,
    pub schema: AttributeSchema,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub concern: Option<AttributeConcern>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub critical: Option<AttributeCriticalPredicate>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub editor_critical: Option<AttributeCriticalPredicate>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub reservoir: Option<Reservoir>,
}

impl AttributeDefinition {
    pub(crate) fn coaching(&self) -> Option<&PracticeCoaching> {
        self.practice.as_ref()?.coaching.as_ref()
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum EntityReference {
    #[serde(rename = "$subject")]
    Subject,
    #[serde(rename = "$source")]
    Source,
    #[serde(rename = "$actionTarget")]
    ActionTarget,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum Comparison {
    Equal,
    NotEqual,
    LessThan,
    LessThanOrEqual,
    GreaterThanOrEqual,
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum StatusValue {
    Number(f64),
    Text(String),
    Boolean(bool),
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AttributeComparison {
    pub target: EntityReference,
    pub attribute: String,
    pub operator: Comparison,
    pub value: f64,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub unit: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct FieldComparison {
    pub target: EntityReference,
    pub name: String,
    pub operator: Comparison,
    pub value: StatusValue,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct DailyWindow {
    pub target: String,
    pub clock: String,
    pub start: f64,
    pub end: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct HasAttribute {
    pub target: EntityReference,
    pub attribute: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusActive {
    pub target: EntityReference,
    pub definition_id: String,
    pub value: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(untagged, deny_unknown_fields)]
pub enum StatusCondition {
    All {
        all: Vec<StatusCondition>,
    },
    Any {
        any: Vec<StatusCondition>,
    },
    Compare {
        compare: AttributeComparison,
    },
    Field {
        field: FieldComparison,
    },
    Daily {
        #[serde(rename = "dailyWindow")]
        daily_window: DailyWindow,
    },
    Has {
        #[serde(rename = "hasAttribute")]
        has_attribute: HasAttribute,
    },
    Active {
        #[serde(rename = "statusActive")]
        status_active: StatusActive,
    },
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChangeRate {
    pub target: EntityReference,
    pub attribute: String,
    pub amount: f64,
    pub per: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ChangeEvery {
    pub target: EntityReference,
    pub attribute: String,
    pub amount: f64,
    pub every_game_seconds: f64,
    pub unit: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RestrictCapabilities {
    pub target: String,
    pub capabilities: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
#[serde(untagged, deny_unknown_fields)]
pub enum StatusOperation {
    Rate {
        #[serde(rename = "changeRate")]
        change_rate: ChangeRate,
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        when: Option<StatusCondition>,
    },
    Every {
        #[serde(rename = "changeEvery")]
        change_every: ChangeEvery,
        #[serde(
            default,
            deserialize_with = "deserialize_present_option",
            skip_serializing_if = "Option::is_none"
        )]
        when: Option<StatusCondition>,
    },
    Restrict {
        #[serde(rename = "restrictCapabilities")]
        restrict_capabilities: RestrictCapabilities,
    },
}
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusParticle {
    pub text: String,
    pub anchor: String,
    pub motion: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusPresentation {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub pose: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub particle: Option<StatusParticle>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub icon: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusEmit {
    pub target: EntityReference,
    #[serde(rename = "type")]
    pub kind: String,
    pub narration: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusLifecycleEvent {
    pub emit: StatusEmit,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusActions {
    pub activate: String,
    pub deactivate: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub activate_icon: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub deactivate_icon: Option<String>,
    pub allow_other: bool,
    pub activate_other: bool,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusDefinition {
    pub id: String,
    #[serde(rename = "type")]
    pub kind: String,
    pub target: EntityReference,
    pub label: String,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub meaning: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub lifecycle_cause: Option<String>,
    pub enabled: bool,
    pub requires: StatusCondition,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub activation_condition: Option<StatusCondition>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub automatic_activation: Option<StatusCondition>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub automatic_deactivation: Option<StatusCondition>,
    pub reactivation_delay_seconds: f64,
    pub occupies_action: bool,
    pub interrupt_on: Vec<String>,
    pub while_active: Vec<StatusOperation>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub presentation: Option<StatusPresentation>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub on_activate: Option<StatusLifecycleEvent>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub on_deactivate: Option<StatusLifecycleEvent>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub actions: Option<StatusActions>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub contribution: Option<UnconvertedField>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct StatusEffectPolicy {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub clock_offset_hours: f64,
    pub named_times: IndexMap<String, f64>,
    pub definitions: Vec<StatusDefinition>,
}

/// Rebuildable membership compiled once from the immutable installed policy.
/// Activity is always read from the current canonical status instances.
pub struct StatusCapabilities {
    restrictions: IndexMap<String, Vec<String>>,
    _storage: crate::host::ResidentReservation,
}
impl StatusCapabilities {
    pub fn capability_blocked(
        &self,
        entity: Option<&Entity>,
        capability: &str,
    ) -> Result<bool, ValueError> {
        let Some(states) = entity.and_then(|e| e.status_effects.as_ref()) else {
            return Ok(false);
        };
        // The selected ordinary-status closure cannot interpret an independent
        // contribution's lifetime/source. Installation must refuse it until its
        // actual owner is ported, rather than silently granting perception.
        if states.values().any(|state| state.contribution.is_some()) {
            return Err(ValueError::InvalidMeaning);
        }
        Ok(self.restrictions.get(capability).is_some_and(|ids| {
            ids.iter()
                .any(|id| states.get(id).is_some_and(|state| state.active))
        }))
    }
}

/// Pure current attribute read through the exact installed storage family.
pub fn read_attribute(
    entity: &Entity,
    definition: &AttributeDefinition,
    window: Option<&NativeValueWindow>,
) -> Result<Option<AttributeValue>, ValueError> {
    let Some(actor) = &entity.actor else {
        return Ok(None);
    };
    match definition.implementation.as_str() {
        "number-v1" | "reservoir-v1" | "category-v1" => {
            let Some(anchor) = actor
                .attributes
                .as_ref()
                .and_then(|a| a.get(&definition.id))
            else {
                return Ok(None);
            };
            match window {
                Some(window) => Ok(Some(
                    window
                        .current_attribute(&entity.id, &definition.id, anchor)?
                        .value
                        .clone(),
                )),
                None => Ok(Some(anchor.value.clone())),
            }
        }
        "finite-practice-v1" => {
            let Some(progress) = actor
                .practice
                .as_ref()
                .and_then(|values| values.get(&definition.id))
            else {
                return Ok(None);
            };
            let Some(profile) = &definition.practice else {
                return Ok(None);
            };
            Ok(Some(AttributeValue::Number(progress.rank(profile) as f64)))
        }
        "native-health-v1" => {
            let (AttributeSchema::Number { min, max, .. }, Some(body)) =
                (&definition.schema, &actor.body)
            else {
                return Ok(None);
            };
            if !body.max_health.is_finite() || body.max_health <= 0.0 {
                return Ok(None);
            };
            if definition
                .native_health
                .as_ref()
                .is_some_and(|h| h.units == "points")
            {
                return Ok(Some(AttributeValue::Number(actor.health)));
            };
            let range = max - min;
            Ok(Some(AttributeValue::Number(
                min + if range == body.max_health {
                    actor.health
                } else {
                    actor.health / body.max_health * range
                },
            )))
        }
        _ => Err(ValueError::InvalidMeaning),
    }
}

pub fn attribute_range(
    entity: Option<&Entity>,
    definition: &AttributeDefinition,
) -> Option<(f64, f64)> {
    let AttributeSchema::Number { min, max, .. } = definition.schema else {
        return None;
    };
    if definition
        .native_health
        .as_ref()
        .is_some_and(|health| health.units == "points")
    {
        if let Some(body) = entity
            .and_then(|e| e.actor.as_ref())
            .and_then(|a| a.body.as_ref())
        {
            return Some((0.0, body.max_health));
        }
    }
    Some((min, max))
}

pub(crate) fn body_numeric_range(
    policy: Option<&crate::body::BodyPolicy>,
    entity: Option<&Entity>,
    definition: &AttributeDefinition,
) -> Option<(f64, f64)> {
    let (min, max) = attribute_range(entity, definition)?;
    let factor = policy.zip(entity).and_then(|(policy, body)| policy.nourishment(body))
        .filter(|(profile, _)| profile.energy_attribute_id == definition.id)
        .map_or(1.0, |(profile, state)| profile.tier(state.deficit_seconds).energy_factor);
    Some((min, max * factor))
}

/// Single predicate for retaining an arithmetic span without skipping a
/// condition transition. Use the same rule in the interval and save validator.
pub(crate) fn crosses_arithmetic_threshold(
    attribute: &AttributeDefinition,
    profile: Option<&crate::body::NourishmentProfile>,
    (min, max): (f64, f64),
    before: f64,
    after: f64,
) -> bool {
    let between = |value| before.min(after) <= value && before.max(after) >= value;
    if between(min) || between(max) {
        return true;
    }
    if let Some(concern) = &attribute.concern {
        let below = if concern.unit.as_deref() == Some("fractionOfRange") {
            min + concern.below * (max - min)
        } else {
            concern.below
        };
        if between(below) || between(max.min(below + concern.recovery_margin.unwrap_or(0.0))) {
            return true;
        }
    }
    let band_crossed = |band: &ConditionBand, margin| {
        between(band.below) || between(max.min(band.below + margin))
    };
    if let Some(profile) = profile.filter(|profile| profile.food_attribute_id == attribute.id) {
        let policy = &profile.acute_condition;
        return policy.bands.iter().any(|band| band_crossed(band, policy.recovery_margin));
    }
    attribute.condition.as_ref().is_some_and(|policy|
        policy.bands.iter().any(|band| band_crossed(band, policy.recovery_margin)))
}

impl StatusCondition {
    pub fn node_count(&self) -> u64 {
        1 + match self {
            Self::All { all } => all.iter().map(Self::node_count).sum(),
            Self::Any { any } => any.iter().map(Self::node_count).sum(),
            _ => 0,
        }
    }
    fn visit_references(&self, visit: &mut impl FnMut(EntityReference)) {
        match self {
            Self::All { all } => {
                for child in all {
                    child.visit_references(visit)
                }
            }
            Self::Any { any } => {
                for child in any {
                    child.visit_references(visit)
                }
            }
            Self::Compare { compare } => visit(compare.target),
            Self::Field { field } => visit(field.target),
            Self::Has { has_attribute } => visit(has_attribute.target),
            Self::Active { status_active } => visit(status_active.target),
            Self::Daily { .. } => {}
        }
    }
}
impl StatusOperation {
    pub fn condition(&self) -> Option<&StatusCondition> {
        match self {
            Self::Rate { when, .. } | Self::Every { when, .. } => when.as_ref(),
            Self::Restrict { .. } => None,
        }
    }
}

/// Charged admitted tests/effects retain their current native-work.ts meaning;
/// output/retention reservation remains with the existing work owner.
pub fn status_work(definition: &StatusDefinition) -> NativeValueDemand {
    let tests = 4
        + definition.requires.node_count()
        + definition
            .activation_condition
            .as_ref()
            .map_or(0, StatusCondition::node_count)
        + definition
            .automatic_activation
            .as_ref()
            .map_or(0, StatusCondition::node_count)
        + 2 * definition
            .automatic_deactivation
            .as_ref()
            .map_or(0, StatusCondition::node_count)
        + definition
            .while_active
            .iter()
            .map(|op| op.condition().map_or(0, StatusCondition::node_count) + 1)
            .sum::<u64>();
    NativeValueDemand {
        tests,
        effects: definition.while_active.len() as u64 + 2,
    }
}

/// Compile from actual installed definitions, never captured rates in a save.
/// Predicate truth is deliberately not replayed: it may have changed at the
/// endpoint after earning this interval.
pub fn compile_arithmetic_meaning(
    definition: &StatusDefinition,
    attributes: &dyn AttributeDefinitions,
) -> Result<ArithmeticMeaning, ValueError> {
    let mut meaning = ArithmeticMeaning {
        linear: true,
        source_self_required: false,
        action_target_self_required: false,
        targets_self: true,
        while_active_len: definition.while_active.len(),
        demand: status_work(definition),
        attributes: IndexMap::new(),
    };
    let mut reference = |target| match target {
        EntityReference::Source => meaning.source_self_required = true,
        EntityReference::ActionTarget => meaning.action_target_self_required = true,
        EntityReference::Subject => {}
    };
    for condition in std::iter::once(&definition.requires)
        .chain(definition.activation_condition.iter())
        .chain(definition.automatic_activation.iter())
        .chain(definition.automatic_deactivation.iter())
        .chain(
            definition
                .while_active
                .iter()
                .filter_map(StatusOperation::condition),
        )
    {
        condition.visit_references(&mut reference)
    }
    for operation in &definition.while_active {
        match operation {
            StatusOperation::Rate { change_rate, when } => {
                match change_rate.target {
                    EntityReference::Source => meaning.source_self_required = true,
                    EntityReference::ActionTarget => meaning.action_target_self_required = true,
                    EntityReference::Subject => {}
                }
                let installed = attributes
                    .get(&change_rate.attribute)
                    .ok_or(ValueError::InvalidMeaning)?;
                let AttributeSchema::Number { .. } = installed.schema else {
                    return Err(ValueError::InvalidMeaning);
                };
                let ordinary_numeric =
                    installed.implementation == "number-v1" && installed.reservoir.is_none();
                let captured = meaning
                    .attributes
                    .entry(change_rate.attribute.clone())
                    .or_insert_with(|| ArithmeticAttributeMeaning {
                        ordinary_numeric,
                        rates: Vec::new(),
                    });
                captured.rates.push(ArithmeticRateChoice {
                    rate: change_rate.amount,
                    optional: when.is_some(),
                });
            }
            StatusOperation::Restrict { .. } => {}
            StatusOperation::Every { .. } => meaning.linear = false,
        }
    }
    Ok(meaning)
}

/// One synchronous read of canonical current state. No mutable borrow, provider,
/// host clock or whole-world copy participates in predicate evaluation.
pub trait AttributeDefinitions {
    fn get(&self, id: &str) -> Option<&AttributeDefinition>;
}
impl AttributeDefinitions for IndexMap<String, AttributeDefinition> {
    fn get(&self, id: &str) -> Option<&AttributeDefinition> {
        IndexMap::get(self, id)
    }
}
impl AttributeDefinitions
    for IndexMap<String, crate::install::VerifiedDefinition<AttributeDefinition>>
{
    fn get(&self, id: &str) -> Option<&AttributeDefinition> {
        IndexMap::get(self, id).map(|definition| definition.value())
    }
}

pub struct StatusRead<'a> {
    pub entities: &'a crate::state::EntityStore,
    pub attributes: &'a dyn AttributeDefinitions,
    pub window: Option<&'a NativeValueWindow>,
    pub(crate) body_policy: Option<&'a crate::body::BodyPolicy>,
    pub(crate) holds: Option<&'a crate::runtime::NativeValueHolds>,
    pub policy: &'a StatusEffectPolicy,
    pub sim_time: f64,
}

#[derive(Clone, Copy, Debug)]
pub struct EffectBindings<'a> {
    pub subject: &'a str,
    pub source: &'a str,
    pub action_target: &'a str,
}

impl<'a> EffectBindings<'a> {
    pub fn for_status(subject: &'a str, status: Option<&'a crate::values::StatusInstance>) -> Self {
        match status {
            Some(status) => Self {
                subject,
                source: &status.source_id,
                action_target: &status.action_target_id,
            },
            None => Self {
                subject,
                source: subject,
                action_target: subject,
            },
        }
    }
    pub(crate) fn target(self, reference: EntityReference) -> &'a str {
        match reference {
            EntityReference::Subject => self.subject,
            EntityReference::Source => self.source,
            EntityReference::ActionTarget => self.action_target,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct ConditionEvaluation {
    pub matches: bool,
    /// Actual visited predicates, including short-circuit behavior. The native
    /// work owner retains admission/charging; this read invents no paid work.
    pub tests: u64,
}

fn compare_status(left: Option<&StatusValue>, operator: Comparison, right: &StatusValue) -> bool {
    let Some(left) = left else {
        return operator == Comparison::NotEqual;
    };
    match operator {
        Comparison::Equal => left == right,
        Comparison::NotEqual => left != right,
        Comparison::LessThan => {
            matches!((left,right),(StatusValue::Number(a),StatusValue::Number(b)) if a < b)
        }
        Comparison::LessThanOrEqual => {
            matches!((left,right),(StatusValue::Number(a),StatusValue::Number(b)) if a <= b)
        }
        Comparison::GreaterThanOrEqual => {
            matches!((left,right),(StatusValue::Number(a),StatusValue::Number(b)) if a >= b)
        }
    }
}

fn charge_status_test(
    meters: &mut crate::work::WorkMeters,
) -> Result<(), crate::execution::ExecutionError> {
    meters
        .charge(&[(crate::work::WorkUnit::Tests, 1)])
        .map_err(crate::execution::ExecutionError::Work)
}

struct AttributeComparisonRead {
    matches: bool,
    number: Option<f64>,
    threshold: f64,
    range: Option<(f64, f64)>,
}

impl<'a> StatusRead<'a> {
    pub(crate) fn nourishment(
        &self,
        entity: &'a Entity,
    ) -> Option<(&'a crate::body::NourishmentProfile, &'a crate::body::NourishmentState)> {
        self.body_policy?.nourishment(entity)
    }

    pub(crate) fn nourishment_phase(
        &self,
        entity: &'a Entity,
    ) -> Result<Option<crate::body::NourishmentPhase>, ValueError> {
        let Some((profile, state)) = self.nourishment(entity) else { return Ok(None) };
        let definition = self.attributes.get(&profile.food_attribute_id)
            .ok_or(ValueError::MissingAttribute)?;
        let held = self.holds.and_then(|holds| holds.value(entity, &definition.id, definition.version));
        let food = if let Some(value) = held {
            value
        } else if let Some(AttributeValue::Number(value)) =
            self.bound_attribute_value(entity, definition, &definition.id)?
        {
            value
        } else {
            return Err(ValueError::MissingAttribute);
        };
        Ok(Some(crate::body::NourishmentPhase::at(food, state.deficit_seconds)))
    }

    pub(crate) fn nourishment_recovering(&self, entity: &'a Entity) -> Result<bool, ValueError> {
        let Some((profile, _)) = self.nourishment(entity) else { return Ok(false) };
        Ok(entity.actively_participates()
            && entity.status_effects.as_ref().and_then(|statuses| statuses.get(&profile.metabolic_status_id))
                .is_some_and(|state| state.active)
            && self.nourishment_phase(entity)? == Some(crate::body::NourishmentPhase::Recovering))
    }

    pub(crate) fn condition_bands(
        &self,
        entity: &'a Entity,
        definition: &'a AttributeDefinition,
    ) -> Option<(&'a [ConditionBand], f64)> {
        if let Some((profile, _)) = self.nourishment(entity)
            && profile.food_attribute_id == definition.id
        {
            return Some((&profile.acute_condition.bands, profile.acute_condition.recovery_margin));
        }
        definition.condition.as_ref().map(|policy| (policy.bands.as_slice(), policy.recovery_margin))
    }

    pub(crate) fn range(
        &self,
        entity: Option<&'a Entity>,
        definition: &AttributeDefinition,
    ) -> Option<(f64, f64)> {
        body_numeric_range(self.body_policy, entity, definition)
    }

    /// Use the bound applying during elapsed work or recovery. At the exact
    /// inspection cut range() instead reports the body's current tier.
    pub(crate) fn span_range(
        &self,
        entity: &'a Entity,
        definition: &AttributeDefinition,
    ) -> Result<Option<(f64, f64)>, ValueError> {
        let Some((min, max)) = attribute_range(Some(entity), definition) else { return Ok(None) };
        let Some((profile, state)) = self.nourishment(entity)
            .filter(|(profile, _)| profile.energy_attribute_id == definition.id)
        else { return Ok(Some((min, max))) };
        let recovering = self.nourishment_recovering(entity)?;
        Ok(Some((min, max * profile.tier_for_span(state.deficit_seconds, recovering).energy_factor)))
    }

    /// Exact ordinary-status admission. Contributions remain another compiled
    /// family and cannot borrow this path's simpler self-owned state shape.
    pub fn can_activate(
        &self,
        bindings: EffectBindings<'_>,
        definition: &StatusDefinition,
    ) -> Result<bool, ValueError> {
        self.can_activate_with_charge(bindings, definition, &mut || Ok::<(), ValueError>(()))
    }
    pub(crate) fn can_activate_metered(
        &self,
        bindings: EffectBindings<'_>,
        definition: &StatusDefinition,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<bool, crate::execution::ExecutionError> {
        self.can_activate_with_charge(bindings, definition, &mut || charge_status_test(meters))
    }
    fn can_activate_with_charge<E: From<ValueError>>(
        &self,
        bindings: EffectBindings<'_>,
        definition: &StatusDefinition,
        charge: &mut impl FnMut() -> Result<(), E>,
    ) -> Result<bool, E> {
        if definition.contribution.is_some() {
            return Err(ValueError::InvalidMeaning.into());
        }
        let Some(subject) = self.entities.get(bindings.subject) else {
            return Ok(false);
        };
        if !subject.actively_participates() {
            return Ok(false);
        }
        if definition.occupies_action {
            if let Some(action) = subject.actor.as_ref().and_then(|a| a.action.as_ref()) {
                if action.kind == "status-effect"
                    && !self
                        .policy
                        .definitions
                        .iter()
                        .find(|d| Some(d.id.as_str()) == action.definition_id.as_deref())
                        .is_some_and(|d| d.interrupt_on.iter().any(|r| r == "new-action"))
                {
                    return Ok(false);
                }
            }
        }
        if !definition.enabled
            || subject
                .status_effects
                .as_ref()
                .and_then(|s| s.get(&definition.id))
                .is_some_and(|s| s.active)
            || (definition.occupies_action && subject.actor.is_none())
            || !self
                .evaluate_with_charge(bindings, &definition.requires, charge)?
                .matches
        {
            return Ok(false);
        }
        if let Some(condition) = &definition.activation_condition {
            if !self
                .evaluate_with_charge(bindings, condition, charge)?
                .matches
            {
                return Ok(false);
            }
        }
        for operation in &definition.while_active {
            let (target, attribute) = match operation {
                StatusOperation::Rate { change_rate, .. } => {
                    (change_rate.target, change_rate.attribute.as_str())
                }
                StatusOperation::Every { change_every, .. } => {
                    (change_every.target, change_every.attribute.as_str())
                }
                StatusOperation::Restrict { .. } => continue,
            };
            if !matches!(
                self.value(bindings.target(target), attribute)?,
                Some(AttributeValue::Number(_))
            ) {
                return Ok(false);
            }
        }
        Ok(true)
    }
    pub fn interruption_required(&self, entity_id: &str, reason: &str) -> Result<bool, ValueError> {
        let Some(entity) = self.entities.get(entity_id) else {
            return Ok(false);
        };
        if entity
            .status_effects
            .as_ref()
            .is_some_and(|s| s.values().any(|state| state.contribution.is_some()))
        {
            return Err(ValueError::InvalidMeaning);
        }
        Ok(self.policy.definitions.iter().any(|d| {
            (reason == "body-unavailable" || d.interrupt_on.iter().any(|r| r == reason))
                && entity
                    .status_effects
                    .as_ref()
                    .and_then(|s| s.get(&d.id))
                    .is_some_and(|state| state.active)
        }))
    }
    pub(crate) fn value(
        &self,
        entity_id: &str,
        attribute_id: &str,
    ) -> Result<Option<AttributeValue>, ValueError> {
        let (Some(entity), Some(definition)) = (
            self.entities.get(entity_id),
            self.attributes.get(attribute_id),
        ) else {
            return Ok(None);
        };
        self.bound_attribute_value(entity, definition, attribute_id)
    }

    fn bound_attribute_value(
        &self,
        entity: &Entity,
        definition: &AttributeDefinition,
        attribute_id: &str,
    ) -> Result<Option<AttributeValue>, ValueError> {
        if entity.actor.is_some() {
            read_attribute(entity, definition, self.window)
        } else {
            // The source's non-actor status reader consumes that object's own
            // sparse attribute, without inventing a body/native-health binding.
            Ok(entity
                .attributes
                .as_ref()
                .and_then(|a| a.get(attribute_id))
                .map(|a| a.value.clone()))
        }
    }

    fn field(&self, entity: &'a Entity, field: &str) -> Result<Option<StatusValue>, ValueError> {
        let actor = entity.actor.as_ref();
        Ok(match field {
            "controller" => actor.map(|actor| StatusValue::Text(actor.controller.clone())),
            "alive" => actor.map(|actor| StatusValue::Boolean(actor.alive)),
            "incapacitated" => actor.map(|actor| StatusValue::Boolean(actor.incapacitated)),
            "kind" => Some(StatusValue::Text(entity.kind.clone())),
            "grounded" => Some(StatusValue::Boolean(matches!(
                &entity.placement,
                Some(crate::state::Placement::World {
                    support_surface_id: Some(_),
                    ..
                })
            ))),
            "nativeResponseActive" => Some(StatusValue::Boolean(
                entity
                    .animal
                    .as_ref()
                    .is_some_and(|animal| animal.episode.is_some()),
            )),
            "activeWork" => Some(StatusValue::Boolean(
                actor.is_some_and(|actor| actor.action.is_some())
                    || !matches!(
                        &entity.placement,
                        Some(crate::state::Placement::World {
                            support_surface_id: Some(_),
                            ..
                        })
                    )
                    || entity
                        .animal
                        .as_ref()
                        .is_some_and(|animal| animal.episode.is_some()),
            )),
            "controllerProfileId" => Some(StatusValue::Text(
                entity
                    .animal
                    .as_ref()
                    .and_then(|animal| animal.foraging.as_deref())
                    .filter(|_| actor.is_some_and(|actor| actor.controller == "native"))
                    .map_or_else(String::new, |forage| forage.profile.id.clone()),
            )),
            "nourishmentProfileId" => Some(StatusValue::Text(
                actor.and_then(|actor| actor.nourishment.as_ref())
                    .map_or_else(String::new, |state| state.profile_id.clone()),
            )),
            "nourishmentPhase" => Some(StatusValue::Text(
                self.nourishment_phase(entity)?.map_or("", crate::body::NourishmentPhase::field).into(),
            )),
            "nativeForagingActive" => Some(StatusValue::Boolean(actor.is_some_and(|actor| {
                entity
                    .animal
                    .as_ref()
                    .and_then(|animal| animal.foraging.as_deref())
                    .is_some_and(|forage| forage.active(actor))
            }))),
            _ => return Err(ValueError::InvalidMeaning),
        })
    }

    /// Read one current attribute and evaluate the predicate. A forecaster
    /// also needs its bounds to determine whether its rate can cross the
    /// threshold. Use the same reading only within this immutable status read.
    fn compare_attribute(
        &self,
        target: &str,
        comparison: &AttributeComparison,
        forecast_bounds: bool,
    ) -> Result<AttributeComparisonRead, ValueError> {
        let attribute = self
            .entities
            .get(target)
            .zip(self.attributes.get(&comparison.attribute));
        let left = match attribute {
            Some((entity, definition)) => self
                .bound_attribute_value(entity, definition, &comparison.attribute)?
                .map(|value| match value {
                    AttributeValue::Number(number) => StatusValue::Number(number),
                    AttributeValue::Category(category) => StatusValue::Text(category),
                }),
            None => None,
        };
        let number = match left.as_ref() {
            Some(StatusValue::Number(value)) => Some(*value),
            _ => None,
        };
        let fractional = comparison.unit.as_deref() == Some("fractionOfRange");
        let range = if fractional || (forecast_bounds && number.is_some()) {
            attribute.and_then(|(entity, definition)| self.range(Some(entity), definition))
        } else {
            None
        };
        let threshold = match range {
            Some((min, max)) if fractional => min + comparison.value * (max - min),
            _ => comparison.value,
        };
        Ok(AttributeComparisonRead {
            matches: compare_status(
                left.as_ref(),
                comparison.operator,
                &StatusValue::Number(threshold),
            ),
            number,
            threshold,
            range,
        })
    }

    pub fn local_hour(&self) -> f64 {
        crate::time::local_clock::local_hour(self.sim_time, self.policy.clock_offset_hours)
    }

    /// The existing closed condition language, with the original left-to-right
    /// short circuit and missing-value behavior. This does not replay historical
    /// predicates to validate an already earned arithmetic interval.
    pub fn evaluate(
        &self,
        bindings: EffectBindings<'_>,
        condition: &StatusCondition,
    ) -> Result<ConditionEvaluation, ValueError> {
        self.evaluate_with_charge(bindings, condition, &mut || Ok::<(), ValueError>(()))
    }
    pub(crate) fn evaluate_metered(
        &self,
        bindings: EffectBindings<'_>,
        condition: &StatusCondition,
        meters: &mut crate::work::WorkMeters,
    ) -> Result<ConditionEvaluation, crate::execution::ExecutionError> {
        self.evaluate_with_charge(bindings, condition, &mut || charge_status_test(meters))
    }
    fn evaluate_with_charge<E: From<ValueError>>(
        &self,
        bindings: EffectBindings<'_>,
        condition: &StatusCondition,
        charge: &mut impl FnMut() -> Result<(), E>,
    ) -> Result<ConditionEvaluation, E> {
        charge()?;
        let mut tests = 1;
        let matches = match condition {
            StatusCondition::All { all } => {
                let mut matches = true;
                for child in all {
                    let result = self.evaluate_with_charge(bindings, child, charge)?;
                    tests += result.tests;
                    if !result.matches {
                        matches = false;
                        break;
                    }
                }
                matches
            }
            StatusCondition::Any { any } => {
                let mut matches = false;
                for child in any {
                    let result = self.evaluate_with_charge(bindings, child, charge)?;
                    tests += result.tests;
                    if result.matches {
                        matches = true;
                        break;
                    }
                }
                matches
            }
            StatusCondition::Compare { compare } => {
                self.compare_attribute(bindings.target(compare.target), compare, false)?
                    .matches
            }
            StatusCondition::Field { field } => {
                match self.entities.get(bindings.target(field.target)) {
                    Some(entity) => compare_status(
                        self.field(entity, &field.name)?.as_ref(),
                        field.operator,
                        &field.value,
                    ),
                    None => false,
                }
            }
            StatusCondition::Daily { daily_window } => {
                crate::time::local_clock::in_daily_window(
                    self.local_hour(), daily_window.start, daily_window.end,
                )
            }
            StatusCondition::Has { has_attribute } => self
                .value(
                    bindings.target(has_attribute.target),
                    &has_attribute.attribute,
                )?
                .is_some(),
            StatusCondition::Active { status_active } => {
                match self.entities.get(bindings.target(status_active.target)) {
                    None => false,
                    Some(entity) => {
                        let active = entity
                            .status_effects
                            .as_ref()
                            .and_then(|s| s.get(&status_active.definition_id));
                        if active.is_some_and(|status| status.contribution.is_some()) {
                            return Err(ValueError::InvalidMeaning.into());
                        }
                        active.is_some_and(|status| status.active) == status_active.value
                    }
                }
            }
        };
        Ok(ConditionEvaluation { matches, tests })
    }
}
