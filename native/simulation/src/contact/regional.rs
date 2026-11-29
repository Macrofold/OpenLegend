//! One persistent injury per qualifying physical contact. World definitions
//! supply region names, recovery and effects. Presentation only reads them.
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::ByteBudget;
use crate::host::retained_size::heap_record;
use crate::state::{Entity, Point};
use crate::values::{deserialize_safe_integer, is_safe_record_id};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};

pub(crate) type RegionalPolicy = IndexMap<String, RegionRule>;

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct RegionRule {
    pub name: String,
    pub description: String,
    pub minimum_harm: f64,
    pub recovery_seconds: f64,
    pub movement_factor: f64,
    pub exertion_factor: f64,
    pub depth_resistance: f64,
    pub surface_harm_factor: f64,
}
heap_record!(RegionRule { name, description });

impl RegionRule {
    pub(crate) fn valid(&self) -> bool {
        [&self.name, &self.description]
            .into_iter()
            .all(|text| !text.trim().is_empty())
            && [
                self.minimum_harm,
                self.recovery_seconds,
                self.depth_resistance,
            ]
            .into_iter()
            .all(|v| v.is_finite() && v > 0.0)
            && [self.movement_factor, self.exertion_factor]
                .into_iter()
                .all(|v| v > 0.0 && v <= 1.0)
            && (0.0..=1.0).contains(&self.surface_harm_factor)
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Injury {
    pub cause: String,
    pub region: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub life: u64,
    pub point: Point,
    pub harm: f64,
    /// Distance traveled inside the first contacted shape, in world metres.
    pub depth: f64,
    pub at: f64,
    pub recovers_at: f64,
}
heap_record!(Injury { cause, region });

impl Injury {
    pub(crate) fn valid(&self, profile: &RegionalPolicy, now: f64) -> bool {
        is_safe_record_id(&self.cause)
            && profile
                .get(&self.region)
                .is_some_and(|rule| self.harm >= rule.minimum_harm)
            && [
                self.point.x,
                self.point.y,
                self.point.z,
                self.harm,
                self.depth,
                self.recovers_at,
            ]
            .into_iter()
            .all(f64::is_finite)
            && self.depth >= 0.0
            && (0.0..=now).contains(&self.at)
            && self.recovers_at > self.at
    }
}

pub(crate) struct RegionalImpact<'a> {
    pub region: &'a str,
    pub point: Point,
    pub harm: f64,
    pub penetration: Option<Penetration>,
}

pub(crate) struct Penetration {
    pub frame: crate::combat_pose::SphereFrame,
    pub entry: Point,
    pub direction: Point,
    pub budget_per_harm: f64,
}

pub(crate) fn policy(body: Option<&crate::body::BodyPolicy>) -> Option<&RegionalPolicy> {
    body?.combat.as_ref()?.regional_injuries.as_ref()
}

/// Caller has selected one lawful point of harm. Preserve its life and local
/// contact before the existing health owner can begin death or reconciliation.
pub(crate) fn resolve(
    core: &mut CoreMutation<'_>,
    target_id: &str,
    cause_id: &str,
    impact: RegionalImpact<'_>,
    budget: &ByteBudget,
) -> Result<f64, ExecutionError> {
    let selected = policy(core.state.installed.body_policy.as_ref().map(|p| p.value()));
    let Some(rule) = selected.and_then(|regions| regions.get(impact.region)) else {
        return Ok(impact.harm);
    };
    // Only the pierced stretch of this fitted surface is modeled here. The
    // private depth can support richer layer and internal effects later.
    let (harm, depth) = impact.penetration.map_or((impact.harm, 0.0), |path| {
        let available = path.frame.interior_length(path.entry, path.direction);
        let depth = available.min(impact.harm * path.budget_per_harm / rule.depth_resistance);
        let reached = depth / (2.0 * path.frame.radius);
        let factor = rule.surface_harm_factor + (1.0 - rule.surface_harm_factor) * reached;
        (impact.harm * factor, depth)
    });
    if harm < rule.minimum_harm {
        return Ok(harm);
    }
    let at = core.state.physical.header.sim_time;
    let recovers_at = at + rule.recovery_seconds;
    let life = core
        .state
        .physical
        .entities
        .get(target_id)
        .and_then(Entity::physical_life)
        .ok_or(ExecutionError::MissingActor)?;
    let _scratch = budget.reserve(cause_id.len() + impact.region.len())?;
    core.physical().record_regional_injury(
        target_id,
        Injury {
            cause: cause_id.into(),
            region: impact.region.into(),
            life,
            point: impact.point,
            harm,
            depth,
            at,
            recovers_at,
        },
    )?;
    Ok(harm)
}

pub(crate) fn active(entity: &Entity, at: f64) -> impl Iterator<Item = &Injury> {
    let live = entity.actor.as_ref().filter(|actor| actor.alive);
    let life = entity.physical_life();
    live.and_then(|actor| actor.injuries.as_deref())
        .into_iter()
        .flatten()
        .filter(move |entry| Some(entry.life) == life && entry.recovers_at > at)
}

pub(crate) fn factor(
    policy: Option<&RegionalPolicy>,
    entity: &Entity,
    at: f64,
    value: impl Fn(&RegionRule) -> f64,
) -> f64 {
    let Some(policy) = policy else { return 1.0 };
    active(entity, at)
        .filter_map(|injury| policy.get(&injury.region))
        .map(value)
        .fold(1.0, f64::min)
}

pub(crate) fn exertion(
    installed: &crate::simulation::InstalledWorld,
    source: &Entity,
    at: f64,
) -> f64 {
    factor(
        policy(installed.body_policy.as_ref().map(|p| p.value())),
        source,
        at,
        |rule| rule.exertion_factor,
    )
}
