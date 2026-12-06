//! One persistent injury per qualifying physical contact. World definitions
//! supply region names, recovery and effects. Presentation only reads them.
use crate::execution::{CoreMutation, ExecutionError};
use crate::host::ByteBudget;
use crate::host::retained_size::heap_record;
use crate::state::{Entity, Point};
use crate::values::{DefinitionPin, deserialize_safe_integer, is_safe_record_id};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize};

pub(crate) type RegionalPolicy = IndexMap<String, RegionRule>;

#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum ImpactForm { Blunt, Cutting, Penetrating }

#[derive(Clone, Copy, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum InjuryStage { Recovering, Fresh, Stable, Dressed, Resolved }

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct CareMethod {
    pub id: String,
    pub label: String,
    pub complete: String,
    pub seconds: f64,
}
heap_record!(CareMethod { id, label, complete });

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct CarePolicy {
    pub body_profiles: Vec<String>,
    pub material: String,
    pub missing_material: String,
    pub unavailable: String,
    pub interrupted: String,
    pub bleeding_label: String,
    pub pulse_seconds: f64,
    pub maximum_pulse: f64,
    pub maximum_movement_penalty: f64,
    pub maximum_exertion_penalty: f64,
    pub dressed_penalty_fraction: f64,
    pub clot_seconds: [f64; 3],
    pub stable_seconds: [f64; 3],
    pub dressed_seconds: [f64; 3],
    pub pulse: [f64; 3],
    pub severity_thresholds: [f64; 3],
    pub wound_chances: [f64; 3],
    pub pressure: CareMethod,
    pub dressing: CareMethod,
}
heap_record!(CarePolicy { body_profiles, material, missing_material, unavailable, interrupted, bleeding_label, pressure, dressing });

impl CarePolicy {
    pub(crate) fn valid(&self) -> bool {
        self.body_profiles.iter().all(|profile| is_safe_record_id(profile)) && !self.body_profiles.is_empty()
            && is_safe_record_id(&self.material) && !self.missing_material.is_empty() && !self.bleeding_label.is_empty()
            && !self.unavailable.is_empty() && !self.interrupted.is_empty()
            && self.pressure.id != self.dressing.id
            && [&self.pressure, &self.dressing].into_iter().all(|method| is_safe_record_id(&method.id)
                && !method.label.is_empty() && !method.complete.is_empty() && method.seconds.is_finite() && method.seconds > 0.0)
            && [self.pulse_seconds, self.maximum_pulse].into_iter().chain(self.stable_seconds)
                .chain(self.dressed_seconds).chain(self.pulse).all(|v| v.is_finite() && v > 0.0)
            && [self.maximum_movement_penalty, self.maximum_exertion_penalty].into_iter().all(|v| (0.0..1.0).contains(&v))
            && (0.0..=1.0).contains(&self.dressed_penalty_fraction)
            && self.clot_seconds.into_iter().all(|v| v.is_finite() && v >= 0.0)
            && self.severity_thresholds.windows(2).all(|v| v[0] < v[1])
            && self.severity_thresholds.into_iter().chain(self.wound_chances).all(|v| (0.0..=1.0).contains(&v))
    }

    fn severity(&self, fraction: f64) -> Option<usize> {
        self.severity_thresholds.iter().rposition(|limit| fraction >= *limit)
    }

    pub(crate) fn method(&self, id: &str) -> Option<(&CareMethod, bool)> {
        if id == self.pressure.id { Some((&self.pressure, false)) }
        else if id == self.dressing.id { Some((&self.dressing, true)) }
        else { None }
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct RegionRule {
    pub name: String,
    pub description: String,
    pub minimum_harm: f64,
    pub recovery_seconds: f64,
    pub movement_factor: f64,
    pub exertion_factor: f64,
    /// The authored equipment port or natural strike dependency that uses this region.
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub exertion_port: Option<String>,
    pub depth_resistance: f64,
    pub surface_harm_factor: f64,
}
heap_record!(RegionRule { name, description, exertion_port });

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
            && self.exertion_port.as_deref().is_none_or(|port| {
                is_safe_record_id(port) && port != "assembly"
            })
            && (0.0..=1.0).contains(&self.surface_harm_factor)
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Injury {
    pub id: String,
    pub cause: String,
    pub region: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub life: u64,
    pub point: Point,
    pub harm: f64,
    /// Distance traveled inside the first continuous contacted body, in world metres.
    pub depth: f64,
    pub at: f64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub stage: InjuryStage,
    pub severity: Option<u8>,
    pub deadline: Option<f64>,
}
heap_record!(Injury { id, cause, region });

impl Injury {
    pub(crate) fn valid(&self, profile: &RegionalPolicy, now: f64) -> bool {
        is_safe_record_id(&self.cause)
            && is_safe_record_id(&self.id)
            && profile
                .get(&self.region)
                .is_some_and(|rule| self.harm >= rule.minimum_harm)
            && [
                self.point.x,
                self.point.y,
                self.point.z,
                self.harm,
                self.depth,
            ]
            .into_iter()
            .all(f64::is_finite)
            && self.depth >= 0.0
            && (0.0..=now).contains(&self.at)
            && self.revision > 0
            && self.severity.is_none_or(|severity| severity < 3)
            && self.deadline.is_none_or(|deadline| deadline.is_finite() && deadline > self.at)
            && match self.stage {
                InjuryStage::Fresh => self.severity.is_some() && self.depth > 0.0,
                InjuryStage::Stable | InjuryStage::Dressed => self.severity.is_some() && self.deadline.is_some(),
                InjuryStage::Recovering => self.severity.is_none() && self.deadline.is_some(),
                InjuryStage::Resolved => self.deadline.is_none(),
            }
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Injuries {
    pub active: Vec<Injury>,
    pub pulse_at: Option<f64>,
    pub suspended_at: Option<f64>,
}
heap_record!(Injuries { active });

impl Injuries {
    pub(crate) fn set_participation(&mut self, now: f64, inactive: bool) {
        if inactive {
            self.suspended_at = Some(now);
        } else if let Some(since) = self.suspended_at.take() {
            let absent = now - since;
            for deadline in self.active.iter_mut().filter_map(|wound| wound.deadline.as_mut()).chain(self.pulse_at.as_mut()) {
                *deadline += absent;
            }
        }
    }
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Treatment {
    pub method: String,
    pub injury: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub revision: u64,
    pub from_fresh: bool,
    pub policy: DefinitionPin,
    pub stock: Option<Stock>,
}
heap_record!(Treatment { method, injury, policy, stock });

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Stock { pub item: String, pub definition: DefinitionPin }
heap_record!(Stock { item, definition });

pub(crate) struct RegionalImpact<'a> {
    pub region: &'a str,
    pub point: Point,
    pub harm: f64,
    pub penetration: Option<Penetration>,
    pub form: ImpactForm,
}

pub(crate) struct Penetration {
    pub depth: f64,
    pub entry_diameter: f64,
}

pub(crate) fn policy(body: Option<&crate::body::BodyPolicy>) -> Option<&RegionalPolicy> {
    body?.combat.as_ref()?.regional_injuries.as_ref()
}

pub(crate) fn care(body: Option<&crate::body::BodyPolicy>) -> Option<&CarePolicy> {
    body?.combat.as_ref()?.regional_care.as_ref()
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
    // Keep harm within the admitted maximum used by lethal review, even
    // when the actual interior path continues beyond the entry surface.
    let (harm, depth) = impact.penetration.map_or((impact.harm, 0.0), |path| {
        let reached = (path.depth / path.entry_diameter).min(1.0);
        let factor = rule.surface_harm_factor + (1.0 - rule.surface_harm_factor) * reached;
        (impact.harm * factor, path.depth)
    });
    if harm < rule.minimum_harm {
        return Ok(harm);
    }
    let at = core.state.physical.header.sim_time;
    let actor = core
        .state
        .physical
        .entities
        .get(target_id)
        .ok_or(ExecutionError::MissingActor)?;
    let life = actor.physical_life().ok_or(ExecutionError::MissingActor)?;
    if active(actor, at).any(|wound| wound.cause == cause_id) { return Ok(harm); }
    let care = care(core.state.installed.body_policy.as_ref().map(|p| p.value()));
    let profile = actor.ordinary_body_profile().id.as_str();
    let selected = care.filter(|rule| impact.form == ImpactForm::Penetrating && depth > 0.0
        && rule.body_profiles.iter().any(|candidate| candidate == profile));
    let recovery = rule.recovery_seconds;
    let (severity, stage, deadline, pulse_at) = if let Some(policy) = selected {
        let max = actor.actor.as_ref().and_then(|actor| actor.body.as_ref()).ok_or(ExecutionError::MissingActor)?.max_health;
        let Some(severity) = policy.severity(harm / max) else { return Ok(harm) };
        let clot = policy.clot_seconds[severity];
        let pulse = policy.pulse_seconds;
        let chance = policy.wound_chances[severity];
        if chance < 1.0 && core.physical().draw() >= chance { return Ok(harm); }
        (Some(severity as u8), InjuryStage::Fresh, (clot > 0.0).then_some(at + clot), Some(at + pulse))
    } else {
        (None, InjuryStage::Recovering, Some(at + recovery), None)
    };
    let _scratch = budget.reserve(cause_id.len() + impact.region.len() + 32)?;
    let id = core.physical().allocate("wound")?.id;
    core.physical().record_regional_injury(
        target_id,
        Injury {
            id,
            cause: cause_id.into(),
            region: impact.region.into(),
            life,
            point: impact.point,
            harm,
            depth,
            at,
            revision: 1,
            stage,
            severity,
            deadline,
        },
        pulse_at,
    )?;
    Ok(harm)
}

pub(crate) fn active(entity: &Entity, _at: f64) -> impl Iterator<Item = &Injury> {
    let live = entity.actor.as_ref().filter(|actor| actor.alive);
    let life = entity.physical_life();
    live.and_then(|actor| actor.injuries.as_ref()).map(|book| &book.active)
        .into_iter()
        .flatten()
        .filter(move |entry| Some(entry.life) == life)
}

pub(crate) fn next_deadline(entity: &Entity) -> Option<f64> {
    let wounds = entity.actor.as_ref()?.injuries.as_ref()?;
    if wounds.suspended_at.is_some() { return None; }
    wounds.active.iter().filter_map(|wound| wound.deadline).chain(wounds.pulse_at).min_by(f64::total_cmp)
}

pub(crate) fn take_pulse(
    core: &mut CoreMutation<'_>, id: &str, budget: &ByteBudget,
) -> Result<Option<crate::body::HealthChangeCursor>, ExecutionError> {
    let now = core.state.physical.header.sim_time;
    let installed = core.state.installed.clone();
    let Some(rule) = care(installed.body_policy.as_ref().map(|policy| policy.value())) else { return Ok(None) };
    let Some(actor) = core.state.physical.entities.get(id).and_then(|entity| entity.actor.as_ref()) else { return Ok(None) };
    let Some(book) = actor.injuries.as_ref().filter(|book| actor.alive && book.suspended_at.is_none()) else { return Ok(None) };
    let Some(due) = book.pulse_at.filter(|at| *at <= now + installed.time_epsilon) else { return Ok(None) };
    let amount = book.active.iter().filter(|entry| entry.stage == InjuryStage::Fresh)
        .filter_map(|entry| entry.severity).map(|severity| rule.pulse[severity as usize])
        .fold(0.0_f64, |total, next| (total + next).min(rule.maximum_pulse));
    let mut next = core.physical().copy_regional_injuries(id)?.ok_or(ExecutionError::Invariant)?;
    next.pulse_at = Some((due + rule.pulse_seconds).max((now + installed.time_epsilon).next_up()));
    core.physical().replace_regional_injuries(id, Some(next))?;
    Ok(Some(crate::body::HealthChangeCursor::new(core, id, -amount, "regional-wound", Some(&rule.bleeding_label), None, budget)?))
}

pub(crate) fn advance_wounds(core: &mut CoreMutation<'_>, id: &str) -> Result<(), ExecutionError> {
    let installed = core.state.installed.clone();
    let now = core.state.physical.header.sim_time;
    let Some(actor) = core.state.physical.entities.get(id).and_then(|entity| entity.actor.as_ref()) else { return Ok(()) };
    let Some(book) = actor.injuries.as_ref() else { return Ok(()) };
    if !actor.alive || actor.pending_death.is_some() { return core.physical().replace_regional_injuries(id, None); }
    if book.suspended_at.is_some() || !book.active.iter().any(|wound| wound.deadline.is_some_and(|at| at <= now + installed.time_epsilon)) {
        return Ok(());
    }
    let rule = care(installed.body_policy.as_ref().map(|policy| policy.value()));
    let mut next = core.physical().copy_regional_injuries(id)?.ok_or(ExecutionError::Invariant)?;
    for wound in &mut next.active {
        let Some(deadline) = wound.deadline.filter(|at| *at <= now + installed.time_epsilon) else { continue };
        if wound.stage == InjuryStage::Fresh {
            let rule = rule.ok_or(ExecutionError::Invariant)?;
            let severity = wound.severity.ok_or(ExecutionError::Invariant)? as usize;
            wound.stage = InjuryStage::Stable;
            wound.deadline = Some(deadline + rule.stable_seconds[severity]);
            wound.bump_revision()?;
        } else {
            wound.stage = InjuryStage::Resolved;
        }
    }
    next.active.retain(|wound| wound.stage != InjuryStage::Resolved);
    next.reconcile_pulse();
    core.physical().replace_regional_injuries(id, (!next.active.is_empty()).then_some(next))
}

impl Injuries {
    fn reconcile_pulse(&mut self) {
        if !self.active.iter().any(|wound| wound.stage == InjuryStage::Fresh) { self.pulse_at = None; }
    }
}

impl Injury {
    fn bump_revision(&mut self) -> Result<(), ExecutionError> {
        self.revision = self.revision.checked_add(1).filter(|value| *value <= crate::identity::MAX_SAFE_INTEGER)
            .ok_or(ExecutionError::Identity)?;
        Ok(())
    }

    pub(crate) fn can_treat(&self, rules: &CarePolicy, dressing: bool, at: f64, seconds: f64) -> bool {
        let Some(severity) = self.severity.map(usize::from) else { return false };
        let end = at + seconds;
        match (self.stage, dressing) {
            (InjuryStage::Fresh, false) => self.deadline.is_none_or(|clot| end < clot),
            (InjuryStage::Fresh, true) => self.deadline.is_none_or(|clot| end + rules.dressed_seconds[severity] < clot + rules.stable_seconds[severity]),
            (InjuryStage::Stable, true) => self.deadline.is_some_and(|deadline| end + rules.dressed_seconds[severity] < deadline),
            _ => false,
        }
    }
}

pub(crate) fn select_stock(state: &crate::simulation::SimulationState, actor: &str, rule: &CarePolicy) -> Result<Option<Stock>, ExecutionError> {
    let mut result = None;
    state.inventory.visit_owned_until(&state.physical.entities, actor, actor, &mut |entity, _| {
        let Some(lot) = treatment_material(state, entity, &rule.material) else { return Ok(false) };
        result = Some(Stock { item: entity.id.clone(), definition: lot.definition_pin.clone() });
        Ok(true)
    })?;
    Ok(result)
}

/// Evaluate a lot reached by the owner's inventory traversal. Both the view
/// and command use this check after that traversal has enforced bag access.
pub(crate) fn treatment_material<'a>(state: &crate::simulation::SimulationState, entity: &'a Entity,
    material: &str,
) -> Option<&'a crate::state::ItemLot> {
    entity.item.as_ref().filter(|lot| lot.definition_pin.id == material
        && crate::execution::can_debit_lot(state, entity, 1))
}

pub(crate) fn apply_treatment(core: &mut CoreMutation<'_>, id: &str, binding: &Treatment) -> Result<(), ExecutionError> {
    let installed = core.state.installed.clone();
    let now = core.state.physical.header.sim_time;
    let rule = care(installed.body_policy.as_ref().map(|policy| policy.value())).ok_or(ExecutionError::Invariant)?;
    let (_, dressing) = rule.method(&binding.method).ok_or(ExecutionError::Invariant)?;
    let mut next = core.physical().copy_regional_injuries(id)?.ok_or(ExecutionError::Invariant)?;
    let wound = next.active.iter_mut().find(|wound| wound.id == binding.injury).ok_or(ExecutionError::Invariant)?;
    let severity = wound.severity.ok_or(ExecutionError::Invariant)? as usize;
    wound.stage = if dressing { InjuryStage::Dressed } else { InjuryStage::Stable };
    wound.deadline = Some(now + if dressing { rule.dressed_seconds[severity] } else { rule.stable_seconds[severity] });
    wound.bump_revision()?;
    next.reconcile_pulse();
    core.physical().replace_regional_injuries(id, Some(next))
}

pub(crate) fn treatment_wound<'a>(entity: &'a Entity, binding: &Treatment) -> Option<&'a Injury> {
    active(entity, 0.0).find(|wound| wound.id == binding.injury && (
        wound.revision == binding.revision || binding.from_fresh && binding.stock.is_some()
            && wound.stage == InjuryStage::Stable && binding.revision.checked_add(1) == Some(wound.revision)
    ))
}

pub(crate) fn valid_saved(state: &crate::simulation::PhysicalState, installed: &crate::simulation::InstalledWorld,
    entity: &Entity, action: &crate::state::Action,
) -> bool {
    let Some(binding) = action.injury_treatment.as_ref() else { return false };
    let Some(policy) = installed.body_policy.as_ref().filter(|policy| policy.pin() == &binding.policy) else { return false };
    let Some((method, dressing)) = care(Some(policy.value())).and_then(|care| care.method(&binding.method)) else { return false };
    entity.actively_participates() && entity.world_support().is_some()
        && treatment_wound(entity, binding).is_some()
        && action.path.is_empty() && action.navigation.is_none()
        && action.total_seconds == method.seconds && 0.0 < action.remaining_seconds && action.remaining_seconds <= action.total_seconds
        && dressing == binding.stock.is_some()
        && binding.stock.as_ref().is_none_or(|stock| state.holds.matches_item(
            &entity.id, &action.id, &crate::item_holds::ActionHoldKey::Treatment(0).id(&action.id), &stock.item, 1, &stock.definition,
        ))
}

pub(crate) fn factor(
    installed: &crate::simulation::InstalledWorld,
    entity: &Entity,
    at: f64,
    maximum_penalty: impl FnOnce(&CarePolicy) -> f64,
    value: impl Fn(&RegionRule) -> f64,
) -> f64 {
    let body = installed.body_policy.as_ref().map(|policy| policy.value());
    let Some(policy) = policy(body) else { return 1.0 };
    let effects = active(entity, at)
        .filter_map(|injury| policy.get(&injury.region).map(|rule| (injury.stage, value(rule))));
    let Some(care) = care(body) else {
        return effects.map(|(_, factor)| factor).fold(1.0, f64::min);
    };
    let cap = maximum_penalty(care);
    let mut penalty = 0.0;
    for (stage, factor) in effects {
        let remaining = if stage == InjuryStage::Dressed {
            let retained = care.dressed_penalty_fraction;
            (1.0 - retained) + retained * factor
        } else {
            factor
        };
        penalty += 1.0 - remaining;
        // Every remaining contribution is nonnegative. A capped channel
        // cannot change once this prefix reaches its installed bound.
        if penalty >= cap {
            return 1.0 - cap;
        }
    }
    1.0 - penalty
}

pub(crate) fn exertion(
    installed: &crate::simulation::InstalledWorld,
    source: &Entity,
    at: f64,
    ports: &[String],
) -> f64 {
    factor(
        installed,
        source,
        at,
        |rules| rules.maximum_exertion_penalty,
        |rule| {
            if rule.exertion_port.as_ref().is_none_or(|port| ports.contains(port)) {
                rule.exertion_factor
            } else {
                1.0
            }
        },
    )
}
