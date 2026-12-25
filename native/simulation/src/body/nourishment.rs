//! Piecewise nourishment. The installed profile selects the reserve and its
//! costs. Status rates spend Food. This owner accounts for recovery and harm.
use crate::host::retained_size::heap_record;
use crate::simulation::InstalledWorld;
use crate::state::Entity;
use crate::status::{AttributeDefinition, ConditionBand};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct NourishmentState {
    pub profile_id: String,
    pub deficit_seconds: f64,
    pub injury_progress_seconds: f64,
}
heap_record!(NourishmentState { profile_id });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct NourishmentProfile {
    pub id: String,
    pub food_attribute_id: String,
    pub energy_attribute_id: String,
    pub metabolic_status_id: String,
    pub deficit_condition_label: String,
    pub ordinary_food_per_second: f64,
    pub recovery_food_per_second: f64,
    pub deficit_tiers: Vec<DeficitTier>,
    pub work_phases: Vec<String>,
    pub acute_condition: AcuteNourishmentCondition,
    pub food_meaning: String,
    pub injury: NourishmentInjury,
}
heap_record!(NourishmentProfile {
    id,
    food_attribute_id,
    energy_attribute_id,
    metabolic_status_id,
    deficit_condition_label,
    deficit_tiers,
    work_phases,
    acute_condition,
    food_meaning,
    injury
});

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct DeficitTier {
    pub id: String,
    pub minimum_deficit_seconds: f64,
    pub description: String,
    pub energy_factor: f64,
    pub work_factor: f64,
}
heap_record!(DeficitTier { id, description });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AcuteNourishmentCondition {
    pub bands: Vec<ConditionBand>,
    pub clear_text: String,
    pub recovery_margin: f64,
}
heap_record!(AcuteNourishmentCondition { bands, clear_text });

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct NourishmentInjury {
    pub first_tier: String,
    pub interval_seconds: f64,
    pub maximum_health_fraction: f64,
    pub cause: String,
    pub label: String,
    pub text: String,
}
heap_record!(NourishmentInjury {
    first_tier,
    cause,
    label,
    text
});

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum NourishmentPhase {
    Fed,
    Recovering,
    Unfed,
}
impl NourishmentPhase {
    pub(crate) fn at(food: f64, deficit: f64) -> Self {
        if food <= 0.0 {
            Self::Unfed
        } else if deficit > 0.0 {
            Self::Recovering
        } else {
            Self::Fed
        }
    }

    pub(crate) fn field(self) -> &'static str {
        match self {
            Self::Fed => "fed",
            Self::Recovering => "recovering",
            Self::Unfed => "unfed",
        }
    }
}

pub(crate) fn nourishment_profile<'world, 'actor>(
    world: &'world InstalledWorld,
    entity: &'actor Entity,
) -> Option<(&'world NourishmentProfile, &'actor NourishmentState)> {
    world.body_policy.as_ref()?.value().nourishment(entity)
}

/// Shared wording for a meter and its change events. Supply a personal profile
/// only when the result is for that actor.
pub(crate) fn attribute_meaning<'a>(
    attribute: &'a AttributeDefinition,
    profile: Option<&'a NourishmentProfile>,
) -> Option<&'a str> {
    profile
        .filter(|profile| profile.food_attribute_id == attribute.id)
        .map(|profile| profile.food_meaning.as_str())
        .or_else(|| attribute.meaning.as_deref().filter(|meaning| !meaning.is_empty()))
}

impl super::BodyPolicy {
    pub(crate) fn nourishment<'policy, 'actor>(
        &'policy self,
        entity: &'actor Entity,
    ) -> Option<(&'policy NourishmentProfile, &'actor NourishmentState)> {
        let state = entity.actor.as_ref()?.nourishment.as_ref()?;
        let profile = self
            .nourishment_profiles
            .iter()
            .find(|p| p.id == state.profile_id)?;
        Some((profile, state))
    }
}

impl NourishmentProfile {
    pub(crate) fn tier(&self, deficit: f64) -> &DeficitTier {
        self.tier_for_span(deficit, false)
    }

    pub(crate) fn tier_for_span(&self, deficit: f64, recovering: bool) -> &DeficitTier {
        // At an exact boundary the current tier is the higher one, but the
        // earned part of a recovery interval lies below it.
        let index = self.deficit_tiers.partition_point(|tier| {
            tier.minimum_deficit_seconds < deficit
                || (!recovering && tier.minimum_deficit_seconds == deficit)
        });
        &self.deficit_tiers[index.saturating_sub(1)]
    }

    pub(crate) fn injury_threshold(&self) -> Option<f64> {
        self.deficit_tiers
            .iter()
            .find(|tier| tier.id == self.injury.first_tier)
            .map(|tier| tier.minimum_deficit_seconds)
    }

    pub(crate) fn valid_balances(&self, state: &NourishmentState) -> bool {
        state.deficit_seconds.is_finite()
            && state.deficit_seconds >= 0.0
            && (0.0..self.injury.interval_seconds).contains(&state.injury_progress_seconds)
            && self.injury_threshold().is_some_and(|threshold| {
                state.injury_progress_seconds <= (state.deficit_seconds - threshold).max(0.0)
            })
    }

    pub(crate) fn next_boundary(&self, state: &NourishmentState, phase: NourishmentPhase) -> f64 {
        let deficit = state.deficit_seconds;
        match phase {
            NourishmentPhase::Fed => f64::INFINITY,
            NourishmentPhase::Recovering => {
                deficit - self.tier_for_span(deficit, true).minimum_deficit_seconds
            }
            NourishmentPhase::Unfed => {
                let next = self
                    .deficit_tiers
                    .partition_point(|tier| tier.minimum_deficit_seconds <= deficit);
                let tier = self
                    .deficit_tiers
                    .get(next)
                    .map_or(f64::INFINITY, |tier| tier.minimum_deficit_seconds - deficit);
                let injury = self
                    .injury_threshold()
                    .filter(|minimum| deficit >= *minimum)
                    .map_or(f64::INFINITY, |_| {
                        self.injury.interval_seconds - state.injury_progress_seconds
                    });
                tier.min(injury)
            }
        }
    }

    /// Pure settlement of one admitted span. Snap to authored boundaries when
    /// the clock landed within its normal precision. No health is written here.
    pub(crate) fn settle(
        &self,
        state: &NourishmentState,
        phase: NourishmentPhase,
        seconds: f64,
        epsilon: f64,
    ) -> (f64, f64, bool) {
        let old_deficit = state.deficit_seconds;
        let threshold = self
            .injury_threshold()
            .expect("validated nourishment injury tier");
        let mut progress = state.injury_progress_seconds;
        let mut deficit = match phase {
            NourishmentPhase::Fed => old_deficit,
            NourishmentPhase::Recovering => {
                progress = (progress - seconds).max(0.0);
                (old_deficit - seconds).max(0.0)
            }
            NourishmentPhase::Unfed => {
                if old_deficit >= threshold {
                    progress += seconds;
                }
                old_deficit + seconds
            }
        };
        for tier in &self.deficit_tiers {
            let bound = tier.minimum_deficit_seconds;
            if match phase {
                NourishmentPhase::Fed => false,
                NourishmentPhase::Recovering => bound < old_deficit,
                NourishmentPhase::Unfed => bound > old_deficit,
            } && (deficit - bound).abs() <= epsilon
            {
                deficit = bound;
                break;
            }
        }
        let hurt = phase == NourishmentPhase::Unfed
            && progress > 0.0
            && (progress >= self.injury.interval_seconds
                || self.injury.interval_seconds - progress <= epsilon);
        if hurt {
            progress = (progress - self.injury.interval_seconds).max(0.0);
        }
        (deficit, progress.min((deficit - threshold).max(0.0)), hurt)
    }
}

/// Preparation does not solve arbitrary status predicates. It proves the two
/// declared flows and accepts independent writers only when their constraints
/// explicitly exclude this profile on the writer's actual target.
pub(crate) fn validate_nourishment_installation(
    policy: &super::BodyPolicy,
    attributes: &impl crate::status::AttributeDefinitions,
    statuses: &crate::status::StatusEffectPolicy,
    native_health: bool,
) -> bool {
    use crate::status::{AttributeSchema, EntityReference, StatusOperation};
    use crate::values::is_safe_record_id;

    for (index, profile) in policy.nourishment_profiles.iter().enumerate() {
        if !native_health
            || !is_safe_record_id(&profile.id)
            || profile.food_attribute_id == profile.energy_attribute_id
            || attributes.get(&profile.metabolic_status_id).is_some()
            || policy.nourishment_profiles[..index].iter().any(|previous| {
                previous.id == profile.id
                    || previous.metabolic_status_id == profile.metabolic_status_id
            })
        {
            return false;
        }
        let ordinary_attribute = |id: &str| {
            attributes.get(id).filter(|definition| {
                definition.implementation == "number-v1"
                    && definition.reservoir.is_none()
                    && definition.native_health.is_none()
                    && definition.practice.is_none()
                    && !definition
                        .concern
                        .as_ref()
                        .is_some_and(|c| c.mode == "latched" && c.notify)
            })
        };
        let Some(food) = ordinary_attribute(&profile.food_attribute_id) else {
            return false;
        };
        let Some(energy) = ordinary_attribute(&profile.energy_attribute_id) else {
            return false;
        };
        let AttributeSchema::Number {
            min: 0.0,
            max: food_max,
            ..
        } = food.schema
        else {
            return false;
        };
        let AttributeSchema::Number {
            min: energy_min,
            max: energy_max,
            ..
        } = energy.schema
        else {
            return false;
        };
        let positive = |x: f64| x.is_finite() && x > 0.0;
        let factor = |x: f64| positive(x) && x <= 1.0;
        if !positive(food_max)
            || !positive(energy_max)
            || !positive(profile.ordinary_food_per_second)
            || !positive(profile.recovery_food_per_second)
            || !positive(profile.injury.interval_seconds)
            || !factor(profile.injury.maximum_health_fraction)
            || !is_safe_record_id(&profile.injury.cause)
            || profile.injury.label.trim().is_empty()
            || profile.injury.text.trim().is_empty()
            || profile.food_meaning.trim().is_empty()
            || crate::encoding::js_trim(&profile.deficit_condition_label).is_empty()
            || profile.deficit_condition_label.encode_utf16().count() > 512
            || profile.injury_threshold().is_none()
            || profile
                .deficit_tiers
                .first()
                .is_none_or(|tier| tier.minimum_deficit_seconds != 0.0)
            || profile
                .work_phases
                .iter()
                .any(|phase| !matches!(phase.as_str(), "gather" | "harvest" | "work-scenery"))
            || !profile.acute_condition.recovery_margin.is_finite()
            || profile.acute_condition.recovery_margin < 0.0
            || profile.acute_condition.clear_text.trim().is_empty()
        {
            return false;
        }
        for (index, tier) in profile.deficit_tiers.iter().enumerate() {
            if !is_safe_record_id(&tier.id)
                || tier.description.trim().is_empty()
                || !tier.minimum_deficit_seconds.is_finite()
                || !factor(tier.work_factor)
                || !factor(tier.energy_factor)
                || energy_max * tier.energy_factor <= energy_min
                || profile.deficit_tiers[..index]
                    .iter()
                    .any(|previous| previous.id == tier.id)
                || index > 0
                    && profile.deficit_tiers[index - 1].minimum_deficit_seconds
                        >= tier.minimum_deficit_seconds
            {
                return false;
            }
        }
        for (index, band) in profile.acute_condition.bands.iter().enumerate() {
            if !(0.0..=food_max).contains(&band.below)
                || band.text.trim().is_empty()
                || index > 0 && profile.acute_condition.bands[index - 1].below <= band.below
            {
                return false;
            }
        }
        let mut found = false;
        for status in &statuses.definitions {
            if status.id == profile.metabolic_status_id {
                found = true;
                let rates = [
                    ("fed", profile.ordinary_food_per_second),
                    ("recovering", profile.recovery_food_per_second),
                ];
                if !status.enabled || status.target != EntityReference::Subject
                    || status.occupies_action || status.automatic_activation.is_none()
                    || !requires_profile(&status.requires, &profile.id)
                    || status.while_active.len() != rates.len()
                    || !rates.iter().all(|(phase, amount)| status.while_active.iter().any(|operation|
                        matches!(operation, StatusOperation::Rate{change_rate, when: Some(when)}
                            if change_rate.target == EntityReference::Subject
                                && change_rate.attribute == profile.food_attribute_id
                                && change_rate.amount == -*amount && change_rate.per == "gameSecond"
                                && field_equals(when, EntityReference::Subject, "nourishmentPhase", phase))))
                {
                    return false;
                }
                continue;
            }
            for operation in &status.while_active {
                if let StatusOperation::Rate { change_rate, when } = operation
                    && change_rate.attribute == profile.food_attribute_id
                    && !excludes_profile(&status.requires, change_rate.target, &profile.id)
                    && !when
                        .as_ref()
                        .is_some_and(|rule| excludes_profile(rule, change_rate.target, &profile.id))
                {
                    return false;
                }
            }
        }
        if !found {
            return false;
        }
    }
    true
}

fn field_equals(
    rule: &crate::status::StatusCondition,
    reference: crate::status::EntityReference,
    name: &str,
    value: &str,
) -> bool {
    use crate::status::{Comparison, StatusCondition, StatusValue};
    matches!(rule, StatusCondition::Field { field }
        if field.name == name && field.target == reference && field.operator == Comparison::Equal
            && matches!(&field.value, StatusValue::Text(text) if text == value))
}

fn requires_profile(rule: &crate::status::StatusCondition, profile: &str) -> bool {
    use crate::status::{EntityReference::Subject, StatusCondition};
    match rule {
        StatusCondition::All { all } => all.iter().any(|rule| requires_profile(rule, profile)),
        StatusCondition::Any { any } => {
            !any.is_empty() && any.iter().all(|rule| requires_profile(rule, profile))
        }
        rule => field_equals(rule, Subject, "nourishmentProfileId", profile),
    }
}

fn excludes_profile(
    rule: &crate::status::StatusCondition,
    target: crate::status::EntityReference,
    profile: &str,
) -> bool {
    use crate::status::{Comparison, StatusCondition, StatusValue};
    match rule {
        StatusCondition::All { all } => all
            .iter()
            .any(|rule| excludes_profile(rule, target, profile)),
        StatusCondition::Any { any } => {
            !any.is_empty()
                && any
                    .iter()
                    .all(|rule| excludes_profile(rule, target, profile))
        }
        StatusCondition::Field { field }
            if field.name == "nourishmentProfileId" && field.target == target =>
        {
            match (&field.operator, &field.value) {
                (Comparison::Equal, StatusValue::Text(value)) => value != profile,
                (Comparison::NotEqual, StatusValue::Text(value)) => value == profile,
                _ => false,
            }
        }
        _ => false,
    }
}

pub(crate) fn valid_nourishment_binding(
    entity: &Entity,
    policy: Option<&super::BodyPolicy>,
    attributes: &impl crate::status::AttributeDefinitions,
) -> bool {
    use crate::status::AttributeSchema;
    use crate::values::AttributeValue;

    let Some(actor) = entity.actor.as_ref() else {
        return true;
    };
    if actor.nourishment.is_none() {
        return true;
    }
    let Some((profile, state)) = policy.and_then(|policy| policy.nourishment(entity)) else {
        return false;
    };
    let number = |id| match actor.attributes.as_ref()?.get(id)?.value {
        AttributeValue::Number(value) => Some(value),
        _ => None,
    };
    let Some(energy) = attributes.get(&profile.energy_attribute_id) else {
        return false;
    };
    let AttributeSchema::Number { max, .. } = energy.schema else {
        return false;
    };
    actor.body.is_some()
        && profile.valid_balances(state)
        && number(&profile.food_attribute_id).is_some()
        && number(&profile.energy_attribute_id)
            .is_some_and(|value| value <= max * profile.tier(state.deficit_seconds).energy_factor)
}
