//! Actual owner-private condition episodes over projected current attributes.
//! The caller completes every real occurrence before the next definition runs.
use crate::events::{
    AudienceSelection, CompletedOccurrence, EmissionText, EventEmissionIntent, EventScope,
};
use crate::execution::{CoreMutation, ExecutionError, StagedOccurrence};
use crate::host::retained_size::{HeapBytes, heap_sum, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::reception::EventScalar;
use crate::state::{ConditionEpisode, Entity};
use crate::status::{AttributeSchema, ConditionBand, read_attribute};
use crate::values::AttributeValue;
use indexmap::IndexMap;
use std::mem::size_of;

pub(crate) fn band_severity(bands: &[ConditionBand], value: f64) -> u64 {
    bands
        .iter()
        .filter(|band| {
            if band.inclusive == Some(true) {
                value <= band.below
            } else {
                value < band.below
            }
        })
        .count() as u64
}
pub(crate) fn can_notice_internal_change(
    installed: &crate::simulation::InstalledWorld,
    entity: &Entity,
) -> Result<bool, ExecutionError> {
    let Some(actor) = &entity.actor else {
        return Ok(false);
    };
    Ok(actor.alive
        && !actor.incapacitated
        && actor
            .capabilities
            .as_ref()
            .is_none_or(|capabilities| capabilities.cognition)
        && !installed
            .capabilities
            .capability_blocked(Some(entity), "actions")?)
}
pub(crate) fn next_condition_review(entity: &Entity) -> f64 {
    let Some(actor) = entity
        .actor
        .as_ref()
        .filter(|actor| actor.alive && !actor.incapacitated)
    else {
        return f64::INFINITY;
    };
    actor
        .conditions
        .iter()
        .flat_map(|conditions| conditions.values())
        .filter(|condition| !condition.pending)
        .filter_map(|condition| condition.next_review_at)
        .fold(f64::INFINITY, f64::min)
}
#[derive(Clone, Copy)]
enum ConditionSource {
    Attribute(usize),
    Nourishment,
}

#[derive(Clone, Copy)]
enum Bands<'a> {
    Below(&'a [ConditionBand], &'a str, f64),
    Deficit(&'a [crate::body::DeficitTier]),
}

type Attributes =
    IndexMap<String, crate::install::VerifiedDefinition<crate::status::AttributeDefinition>>;
type NourishmentRule<'a> = (&'a crate::body::NourishmentProfile, u64);

fn nourishment_rule<'a>(
    policy: Option<&'a crate::body::BodyPolicy>,
    entity: &Entity,
) -> Option<NourishmentRule<'a>> {
    let policy = policy?;
    Some((policy.nourishment(entity)?.0, policy.version))
}

struct ConditionRule<'a> {
    id: &'a str,
    version: u64,
    name: &'a str,
    unit: &'a str,
    max: f64,
    bands: Bands<'a>,
    critical: Option<u64>,
    review_seconds: Option<f64>,
}

impl<'a> ConditionRule<'a> {
    fn read(
        attributes: &'a Attributes,
        nourishment: Option<NourishmentRule<'a>>,
        source: ConditionSource,
    ) -> Option<Self> {
        match source {
            ConditionSource::Attribute(index) => {
                let definition = attributes.get_index(index)?.1.value();
                let AttributeSchema::Number { unit, max, .. } = &definition.schema else {
                    return None;
                };
                if let Some((profile, version)) =
                    nourishment.filter(|(profile, _)| profile.food_attribute_id == definition.id)
                {
                    let acute = &profile.acute_condition;
                    return Some(Self {
                        id: &definition.id,
                        version,
                        name: &definition.name,
                        unit,
                        max: *max,
                        bands: Bands::Below(&acute.bands, &acute.clear_text, acute.recovery_margin),
                        critical: None,
                        review_seconds: None,
                    });
                }
                let policy = definition.condition.as_ref()?;
                Some(Self {
                    id: &definition.id,
                    version: definition.version,
                    name: &definition.name,
                    unit,
                    max: *max,
                    bands: Bands::Below(&policy.bands, &policy.clear_text, policy.recovery_margin),
                    critical: Some(policy.critical_severity),
                    review_seconds: Some(policy.review_seconds),
                })
            }
            ConditionSource::Nourishment => {
                let (profile, version) = nourishment?;
                let critical = profile
                    .deficit_tiers
                    .iter()
                    .position(|tier| tier.id == profile.injury.first_tier);
                Some(Self {
                    id: &profile.metabolic_status_id,
                    version,
                    name: &profile.deficit_condition_label,
                    unit: "",
                    max: 0.0,
                    bands: Bands::Deficit(&profile.deficit_tiers),
                    critical: critical.map(|index| index as u64),
                    review_seconds: None,
                })
            }
        }
    }

    /// The number a notice prints: whole on a scale of 100 or more, as the bars show it.
    /// docs/limits/ui-ux.md#uxl13
    fn shown(&self, value: f64) -> f64 {
        let steps = if self.max >= 100.0 { 1.0 } else { 100.0 };
        // Adding zero turns -0 into 0.
        (value * steps).round() / steps + 0.0
    }

    fn template(&self, severity: u64) -> Option<&'a str> {
        match self.bands {
            Bands::Below(_, clear, _) if severity == 0 => Some(clear),
            Bands::Below(bands, ..) => Some(&bands.get(severity as usize - 1)?.text),
            Bands::Deficit(tiers) => Some(&tiers.get(severity as usize)?.description),
        }
    }

    fn severity(&self, value: f64) -> u64 {
        match self.bands {
            Bands::Below(bands, ..) => band_severity(bands, value),
            Bands::Deficit(tiers) => tiers
                .partition_point(|tier| tier.minimum_deficit_seconds <= value)
                .saturating_sub(1) as u64,
        }
    }

    fn value(
        &self,
        attributes: &Attributes,
        entity: &Entity,
        window: Option<&crate::values::NativeValueWindow>,
    ) -> Result<Option<f64>, ExecutionError> {
        if matches!(self.bands, Bands::Deficit(_)) {
            return Ok(entity
                .actor
                .as_ref()
                .and_then(|actor| actor.nourishment.as_ref())
                .map(|n| n.deficit_seconds));
        }
        let definition = attributes
            .get(self.id)
            .ok_or(ExecutionError::Invariant)?
            .value();
        Ok(match read_attribute(entity, definition, window)? {
            Some(AttributeValue::Number(value)) => Some(value),
            _ => None,
        })
    }

    fn for_id(
        attributes: &'a Attributes,
        nourishment: Option<NourishmentRule<'a>>,
        id: &str,
    ) -> Option<Self> {
        let source = attributes
            .get_index_of(id)
            .map_or(ConditionSource::Nourishment, ConditionSource::Attribute);
        Self::read(attributes, nourishment, source).filter(|rule| rule.id == id)
    }
}

pub(crate) fn condition_rule_version(
    world: &crate::simulation::InstalledWorld,
    entity: &Entity,
    id: &str,
) -> Option<u64> {
    ConditionRule::for_id(
        &world.attributes,
        nourishment_rule(world.body_policy.as_ref().map(|policy| policy.value()), entity),
        id,
    )
    .map(|rule| rule.version)
}

/// A private memory may ground a reminder without turning a remembered sensation
/// into a statement about the actor's current body. Only its label is presented.
pub(crate) struct RememberedCondition {
    pub(crate) cue: crate::reception::ConditionCue,
    pub(crate) origin: crate::plans::ConditionCueOrigin,
    pub(crate) sequence: u64,
    _storage: ByteReservation,
}

impl RememberedCondition {
    pub(crate) fn still_installed(&self, state: &crate::simulation::SimulationState, actor: &str) -> bool {
        state.physical.entities.get(actor)
            .and_then(|entity| condition_rule_version(&state.installed, entity, &self.cue.id))
            == Some(self.origin.version)
    }
}

pub(crate) fn remembered_condition(
    world: &crate::simulation::InstalledWorld, nourishment_profile: Option<usize>,
    id: &str, version: f64, header: &crate::experience::PersonalSourceHeader,
    through: Option<&crate::experience::PersonalSourceRef>, budget: &ByteBudget,
) -> Result<Option<std::sync::Arc<RememberedCondition>>, ExecutionError> {
    let nourishment = world.body_policy.as_ref().and_then(|policy| {
        let policy = policy.value();
        Some((policy.nourishment_profiles.get(nourishment_profile?)?, policy.version))
    });
    let Some(rule) = ConditionRule::for_id(&world.attributes, nourishment, id) else { return Ok(None); };
    if version != rule.version as f64 { return Ok(None); }
    let Some(sequence) = header.sequence else { return Ok(None); };
    let storage = budget.reserve(heap_sum([
        size_of::<RememberedCondition>() + 2 * size_of::<usize>(),
        id.len(), rule.name.len(), header.reference.heap_bytes().ok_or(ExecutionError::Capacity)?,
        through.map_or(Some(0), HeapBytes::heap_bytes).ok_or(ExecutionError::Capacity)?,
    ]).ok_or(ExecutionError::Capacity)?)?;
    Ok(Some(std::sync::Arc::new(RememberedCondition {
        cue: crate::reception::ConditionCue { id: id.to_owned(), name: rule.name.to_owned() },
        origin: crate::plans::ConditionCueOrigin {
            version: rule.version, source: header.reference.clone(), through: through.cloned(),
        },
        sequence, _storage: storage,
    })))
}

pub(crate) fn valid_saved_episode(
    attributes: &Attributes,
    body_policy: Option<&crate::body::BodyPolicy>,
    entity: &Entity,
    id: &str,
    episode: &ConditionEpisode,
) -> bool {
    let Some(rule) = ConditionRule::for_id(attributes, nourishment_rule(body_policy, entity), id) else {
        return false;
    };
    episode.version == rule.version
        && episode.revision > 0
        && rule.template(episode.severity).is_some()
        && rule.template(episode.notified).is_some()
        && matches!(rule.value(attributes, entity, None), Ok(Some(_)))
        && episode
            .next_review_at
            .is_none_or(|at| rule.review_seconds.is_some() && at.is_finite() && at >= 0.0)
}

#[derive(Clone, Copy)]
struct Notice {
    source: ConditionSource,
    value: f64,
    severity: u64,
    /// The level a recovery has come back to.
    recovered_to: u64,
    revision: u64,
    critical: bool,
    changed_policy: bool,
    due: bool,
    recovery: bool,
    notice: bool,
    changed: bool,
}
pub(crate) enum ConditionReconcileStep {
    Occurrence(StagedOccurrence),
    Complete,
}
pub(crate) struct ConditionReconcileCursor {
    actor: String,
    life: Option<u64>,
    definition: usize,
    cleanup: usize,
    pending: Option<Notice>,
    event: Option<String>,
    done: bool,
    budget: ByteBudget,
    _reservation: ByteReservation,
}
impl ConditionReconcileCursor {
    pub(crate) fn new(actor: &str, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        let reservation = budget.reserve(
            size_of::<Self>()
                .checked_add(actor.len())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Self {
            actor: actor.into(),
            life: None,
            definition: 0,
            cleanup: 0,
            pending: None,
            event: None,
            done: false,
            budget: budget.clone(),
            _reservation: reservation,
        })
    }
    fn reserve(&mut self, bytes: usize) -> Result<(), ExecutionError> {
        self._reservation.resize(
            self._reservation
                .bytes()
                .checked_add(bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(())
    }
    pub(crate) fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        completed: Option<CompletedOccurrence>,
    ) -> Result<ConditionReconcileStep, ExecutionError> {
        if let Some(completed) = completed {
            if self.event.as_deref() != Some(completed.event_id()) {
                return Err(ExecutionError::UnfinishedOccurrence);
            }
            self.event = None;
        } else if self.event.is_some() {
            return Err(ExecutionError::UnfinishedOccurrence);
        }
        let installed = core.state.installed.clone();
        let nourishment = core.state.physical.entities.get(&self.actor).and_then(|entity| {
            nourishment_rule(installed.body_policy.as_ref().map(|policy| policy.value()), entity)
        });
        loop {
            if self.done {
                return Ok(ConditionReconcileStep::Complete);
            }
            let entity = core
                .state
                .physical
                .entities
                .get(&self.actor)
                .ok_or(ExecutionError::MissingEntity)?;
            let Some(actor) = entity.actor.as_ref() else {
                self.done = true;
                continue;
            };
            if let Some(life) = self.life {
                if entity.physical_life() != Some(life) {
                    return Err(ExecutionError::Invariant);
                }
            } else {
                self.life = entity.physical_life();
            }
            if !entity.has_memory() || !entity.actively_participates() {
                self.done = true;
                continue;
            }
            if let Some(mut pending) = self.pending {
                let recovery = pending.recovery;
                if recovery || pending.notice {
                    if recovery {
                        pending.recovery = false;
                    } else {
                        pending.notice = false;
                    }
                    let rule = ConditionRule::read(&installed.attributes, nourishment, pending.source)
                        .ok_or(ExecutionError::Invariant)?;
                    let event = self.emit(core, &installed, &rule, pending, recovery)?;
                    if recovery || pending.changed {
                        crate::plans::receive_goal_signal(
                            core,
                            &self.actor,
                            crate::plans::GoalSignal::Condition(rule.id),
                            rule.version,
                            &event,
                            &self.budget,
                        )?;
                        pending.changed = false;
                    }
                    self.pending = Some(pending);
                    self.event = Some(event.id.clone());
                    return Ok(ConditionReconcileStep::Occurrence(event));
                }
                self.pending = None;
                continue;
            }
            if self.definition <= installed.attributes.len() {
                let source = if self.definition == installed.attributes.len() {
                    ConditionSource::Nourishment
                } else {
                    ConditionSource::Attribute(self.definition)
                };
                self.definition += 1;
                let Some(rule) =
                    ConditionRule::read(&installed.attributes, nourishment, source)
                else {
                    continue;
                };
                let Some(value) = rule.value(
                    &installed.attributes,
                    entity,
                    core.state.physical.pending_values.as_ref(),
                )?
                else {
                    continue;
                };
                let severity = rule.severity(value);
                let prior = actor
                    .conditions
                    .as_ref()
                    .and_then(|conditions| conditions.get(rule.id));
                let changed_policy = prior.is_none_or(|prior| prior.version != rule.version);
                let previous_notified = if changed_policy {
                    0
                } else {
                    prior.ok_or(ExecutionError::Invariant)?.notified
                };
                // A band counts as left once the value is a full margin above it. Recovery is
                // reported then and only then, so hovering at an edge says nothing.
                let mut notified = previous_notified;
                if let Bands::Below(bands, _, margin) = rule.bands {
                    while notified > severity
                        && value
                            >= bands
                                .get((notified - 1) as usize)
                                .ok_or(ExecutionError::Invariant)?
                                .below
                                + margin
                    {
                        notified -= 1;
                    }
                }
                let due = prior
                    .and_then(|prior| prior.next_review_at)
                    .is_some_and(|at| core.state.physical.header.sim_time >= at);
                let chronic = matches!(rule.bands, Bands::Deficit(_));
                let awaiting_recovery = chronic && severity < previous_notified;
                let pending = awaiting_recovery
                    || severity > 0
                        && (changed_policy
                            || prior.is_some_and(|prior| prior.pending)
                            || severity > notified
                            || due);
                let can_notice = can_notice_internal_change(&installed, entity)?;
                let notice = pending && !awaiting_recovery && can_notice;
                let recovery =
                    can_notice && (awaiting_recovery || !chronic && notified < previous_notified);
                let critical = rule.critical.is_some_and(|critical| severity >= critical);
                let next_review_at = rule.review_seconds.filter(|_| critical).map(|interval| {
                    if notice || changed_policy {
                        core.state.physical.header.sim_time + interval
                    } else {
                        prior
                            .and_then(|prior| prior.next_review_at)
                            .unwrap_or(core.state.physical.header.sim_time + interval)
                    }
                });
                let next_notified = if notice || chronic && recovery {
                    severity
                } else {
                    notified
                };
                let remains_pending = pending && !(notice || recovery && chronic);
                if prior.is_some_and(|prior| {
                    !changed_policy
                        && prior.severity == severity
                        && prior.notified == next_notified
                        && prior.pending == remains_pending
                        && prior.next_review_at == next_review_at
                }) {
                    continue;
                }
                let revision = prior
                    .map_or(0, |prior| prior.revision)
                    .checked_add(1)
                    .filter(|revision| *revision <= crate::identity::MAX_SAFE_INTEGER)
                    .ok_or(ExecutionError::Invariant)?;
                let changed =
                    changed_policy || prior.is_some_and(|prior| next_notified != prior.notified);
                core.physical().put_condition(
                    &self.actor,
                    rule.id,
                    Some(ConditionEpisode {
                        version: rule.version,
                        severity,
                        notified: next_notified,
                        revision,
                        pending: remains_pending,
                        next_review_at,
                    }),
                )?;
                self.pending = Some(Notice {
                    source,
                    value,
                    severity,
                    // Short of the next band's margin the value may already read as clear, but
                    // that band has not been left and its own recovery is still to come.
                    recovered_to: if chronic { severity } else { notified },
                    revision,
                    critical,
                    changed_policy,
                    due,
                    recovery,
                    notice,
                    changed,
                });
                continue;
            }
            let Some((id, _)) = actor
                .conditions
                .as_ref()
                .and_then(|conditions| conditions.get_index(self.cleanup))
            else {
                self.done = true;
                continue;
            };
            let keep = ConditionRule::for_id(&installed.attributes, nourishment, id)
                .map(|rule| {
                    rule.value(
                        &installed.attributes,
                        entity,
                        core.state.physical.pending_values.as_ref(),
                    )
                })
                .transpose()?
                .flatten()
                .is_some();
            if keep {
                self.cleanup += 1;
            } else {
                self.reserve(id.len())?;
                let id = id.clone();
                core.physical().put_condition(&self.actor, &id, None)?;
            }
        }
    }
    fn emit(
        &mut self,
        core: &mut CoreMutation<'_>,
        installed: &crate::simulation::InstalledWorld,
        rule: &ConditionRule<'_>,
        notice: Notice,
        recovery: bool,
    ) -> Result<StagedOccurrence, ExecutionError> {
        let rules = &installed.observation_rules.value().conditions;
        let entity = core
            .state
            .physical
            .entities
            .get(&self.actor)
            .ok_or(ExecutionError::MissingEntity)?;
        let level = if recovery {
            notice.recovered_to
        } else {
            notice.severity
        };
        let template = rule.template(level).ok_or(ExecutionError::Invariant)?;
        let numeric = if matches!(rule.bands, Bands::Deficit(_)) {
            0
        } else {
            crate::encoding::json_record_len(&rule.shown(notice.value))
                .map_err(|_| ExecutionError::Invariant)?
        };
        self.reserve(
            heap_sum([
                crate::status::own_template_bound(template, entity)
                    .map_err(ExecutionError::from)?,
                rule.name.len(),
                rule.unit.len(),
                numeric.checked_mul(4).ok_or(ExecutionError::Capacity)?,
                self.actor
                    .len()
                    .checked_mul(3)
                    .ok_or(ExecutionError::Capacity)?,
                rule.id.len(),
                rules.event_type.len(),
                map_storage::<String, EventScalar>(9).ok_or(ExecutionError::Capacity)?,
                256,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut text = crate::status::own_text(template, entity);
        if numeric > 0 {
            let value = crate::encoding::json_record(&rule.shown(notice.value))
                .map_err(|_| ExecutionError::Invariant)?;
            let suffix: crate::text::JsText =
                format!(" {}: {value}{}.", rule.name, rule.unit).into();
            text = crate::text::JsText::concat(&[&text, &suffix]);
        }
        let mut data = IndexMap::with_capacity(if recovery { 5 + usize::from(numeric > 0) } else { 9 });
        data.insert("attributeId".into(), EventScalar::Text(rule.id.into()));
        data.insert("definitionVersion".into(), EventScalar::Number(rule.version as f64));
        if !recovery {
            data.insert(
                "conditionRevision".into(),
                EventScalar::Number(notice.revision as f64),
            );
        }
        // The severity of the value itself, whatever the words say. Readers drop a notice once the
        // current severity is lower than this one.
        data.insert(
            "severity".into(),
            EventScalar::Number(notice.severity as f64),
        );
        if numeric > 0 {
            data.insert("value".into(), EventScalar::Number(notice.value));
        }
        if recovery {
            data.insert("change".into(), EventScalar::Text("recovery".into()));
            data.insert(
                "importance".into(),
                EventScalar::Number(rules.recovery_importance),
            );
        } else {
            data.insert("semanticTrigger".into(), EventScalar::Boolean(true));
            data.insert("importance".into(), EventScalar::Number(rules.importance));
            data.insert(
                "urgency".into(),
                EventScalar::Number(if notice.critical {
                    rules.critical_urgency
                } else {
                    rules.urgency
                }),
            );
            data.insert(
                "change".into(),
                EventScalar::Text(
                    (if notice.changed_policy {
                        "initial"
                    } else if notice.due {
                        "review"
                    } else {
                        "worsening"
                    })
                    .into(),
                ),
            );
        }
        core.stage_event(EventEmissionIntent {
            event_type: rules.event_type.clone(),
            text: EmissionText::Literal((text).into()),
            audience: AudienceSelection::Explicit(vec![self.actor.clone()]),
            source_id: Some(self.actor.clone()),
            target_id: None,
            data: Some(data),
            scope: EventScope::Private,
            origin: None,
            exposure: None,
        })
    }
}
