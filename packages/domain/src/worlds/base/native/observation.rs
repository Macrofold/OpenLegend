//! The selected world's outward vocabulary, supplied from its one authored
//! descriptor. Physical state selects a marker; no private plan is projected.
use crate::install::DefinitionIdentity;
use crate::state::Entity;
use crate::text::JsText;
use crate::values::{deserialize_safe_integer, is_safe_record_id};
use crate::worlds::base_ordinary_actions::ActionMessage;
use indexmap::IndexMap;
use serde::{Deserialize, Deserializer, Serialize};

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ConditionNoticeRules {
    pub event_type: String,
    pub recovery_importance: f64,
    pub importance: f64,
    pub critical_urgency: f64,
    pub urgency: f64,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct BodyNoticeRules {
    pub unavailable_code: String,
    pub unavailable_text: String,
    pub incapacitated_event: String,
    pub death_event: String,
    pub player_death_event: String,
    pub rotting_event: String,
    pub removed_event: String,
    pub health_event: String,
    pub damaged_verb: String,
    pub recovered_verb: String,
    pub damage_name: String,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct OutwardActivityRules {
    pub actions: Vec<String>,
    pub preparing_phase: String,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SightingNotice {
    pub importance: f64,
    pub urgency: f64,
    pub semantic_trigger: bool,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SightingRules {
    pub event_type: String,
    pub wording: SightingWording,
    pub routine: SightingNotice,
    pub changed_being: SightingNotice,
    pub episode_grace_seconds: f64,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SightingWording {
    pub departed: String,
    pub detail: String,
    pub routine: String,
    pub detail_prefix: String,
    pub ending: String,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct VisualMonitorRules {
    pub categories: IndexMap<String, VisualMonitorCategory>,
    pub activity_label: JsText,
    pub category_detail: String,
    pub started: ActionMessage,
    pub matched: ActionMessage,
    pub expired: ActionMessage,
    pub unavailable: ActionMessage,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct VisualMonitorCategory {
    pub label: JsText,
    pub kind: String,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub subtype: Option<String>,
}
impl VisualMonitorCategory {
    /// Compare only the received body category, independent of identity or wording.
    /// A category without a subtype selects the entire kind.
    pub(crate) fn matches(&self, kind: &str, subtype: Option<&str>) -> bool {
        self.kind == kind
            && self
                .subtype
                .as_deref()
                .is_none_or(|expected| subtype == Some(expected))
    }
}

fn decode_monitor<'de, D>(deserializer: D) -> Result<Option<VisualMonitorRules>, D::Error>
where
    D: Deserializer<'de>,
{
    let rules = VisualMonitorRules::deserialize(deserializer)?;
    let outcomes = [
        &rules.started,
        &rules.matched,
        &rules.expired,
        &rules.unavailable,
    ];
    if rules.categories.is_empty()
        || rules.activity_label.trim_is_empty()
        || crate::encoding::js_trim(&rules.category_detail).is_empty()
        || !rules.categories.iter().all(|(key, category)| {
            is_safe_record_id(key)
                && is_safe_record_id(&category.kind)
                && category.subtype.as_deref().is_none_or(is_safe_record_id)
                && !category.label.trim_is_empty()
        })
        || !outcomes.iter().all(|outcome| {
            is_safe_record_id(&outcome.code)
                && !crate::encoding::js_trim(&outcome.message).is_empty()
        })
    {
        return Err(serde::de::Error::custom("Invalid visual monitor policy"));
    }
    Ok(Some(rules))
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct OutwardMarkers {
    pub incapacitated: String,
    pub alive: String,
    pub dead: String,
    pub burning: String,
    pub unlit: String,
    pub material_present: String,
    pub depleted: String,
    pub harvested: String,
    pub unharvested: String,
}
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ObservationRules {
    pub id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    pub pile_kind: String,
    pub outward_activity: OutwardActivityRules,
    pub sighting: SightingRules,
    #[serde(
        default,
        deserialize_with = "decode_monitor",
        skip_serializing_if = "Option::is_none"
    )]
    pub monitor: Option<VisualMonitorRules>,
    pub outward: OutwardMarkers,
    pub conditions: ConditionNoticeRules,
    pub body: BodyNoticeRules,
}
impl DefinitionIdentity for ObservationRules {
    fn definition_id(&self) -> &str {
        &self.id
    }
    fn definition_version(&self) -> u64 {
        self.version
    }
}
impl ObservationRules {
    pub(crate) fn outward_states<'a>(&'a self, entity: &Entity) -> [&'a str; 4] {
        let words = &self.outward;
        [
            entity.actor.as_ref().map_or("", |actor| {
                if !actor.alive {
                    &words.dead
                } else if actor.incapacitated {
                    &words.incapacitated
                } else {
                    &words.alive
                }
            }),
            entity.heat.as_ref().map_or("", |heat| {
                if heat.lit {
                    &words.burning
                } else {
                    &words.unlit
                }
            }),
            entity.resource.as_ref().map_or("", |resource| {
                if resource.quantity > 0 {
                    &words.material_present
                } else {
                    &words.depleted
                }
            }),
            entity.remains.as_ref().map_or("", |remains| {
                if remains.harvested {
                    &words.harvested
                } else {
                    &words.unharvested
                }
            }),
        ]
    }
}

impl ObservationRules {
    /// Physical animation uses the present body's public heading. It exposes
    /// the active phase, progress and currently held weapon name without an
    /// item identity, a target or its position. The caller owns the returned
    /// reservation with the animation until it encodes or retains it.
    pub(crate) fn observed_action_animation(
        &self,
        entity: &Entity,
        state: &crate::simulation::SimulationState,
        budget: &crate::host::ByteBudget,
    ) -> Result<
        Option<(crate::worlds::base_observed::ObservedActionAnimation, crate::host::ByteReservation)>,
        crate::status::ProjectionError,
    > {
        use crate::contact::{ContactKind, ContactRead, StrikePhase};
        use crate::status::ProjectionError;
        use crate::worlds::base_observed::{
            AnimationKind, AnimationPhase, HorizontalDirection, ObservedActionAnimation,
        };
        let Some(action) = entity
            .actor
            .as_ref()
            .and_then(|actor| actor.action.as_ref())
            .filter(|action| action.kind == "strike" && action.stage == "working")
        else {
            return Ok(None);
        };
        let (kind, tool) = if action.weapon_item_id.is_some() {
            let Some(ContactKind::Equipped { definition, .. }) = ContactRead::action(
                &state.installed, &state.physical.entities, entity, action,
            ).map(|read| read.kind) else {
                // While interruption settles, an unavailable weapon cannot
                // be disclosed from a stale action alone.
                return Ok(None);
            };
            (AnimationKind::Melee, Some(&definition.named.name))
        } else {
            let definition = action.definition_id.as_ref()
                .and_then(|id| state.installed.retained.native_strike_read.get(id))
                .filter(|definition| Some(definition.version) == action.definition_version)
                .ok_or(ProjectionError::UnsupportedFamily)?;
            let kind = match definition.animation.as_str() {
                "punch" => AnimationKind::Punch,
                "melee" => AnimationKind::Melee,
                _ => return Err(ProjectionError::UnsupportedFamily),
            };
            (kind, None)
        };
        let phase = match action.strike_phase {
            Some(StrikePhase::Windup) => AnimationPhase::Windup,
            Some(StrikePhase::Active) => AnimationPhase::Active,
            Some(StrikePhase::Recovery) => AnimationPhase::Recovery,
            None => return Err(ProjectionError::UnsupportedFamily),
        };
        let bytes = action.id.len().checked_add(tool.map_or(0, crate::text::JsText::storage_bytes))
            .ok_or(ProjectionError::Capacity)?;
        let storage = budget.reserve(bytes).map_err(|_| ProjectionError::Capacity)?;
        Ok(Some((ObservedActionAnimation {
            id: action.id.clone(),
            kind,
            phase,
            tool: tool.cloned(),
            progress: crate::state::action_phase_progress(
                action.total_seconds,
                action.remaining_seconds,
            ),
            direction: HorizontalDirection {
                x: entity.spatial.heading.sin(),
                z: entity.spatial.heading.cos(),
            },
        }, storage)))
    }
}

impl ObservationRules {
    /// The work that anyone watching can see under way: on a tree, a rock or clay, at
    /// supplies that are used up, or at a workshop piece. Walking there is not work yet.
    /// The caller owns the returned reservation until it encodes or retains the row.
    pub(crate) fn observed_work(
        &self,
        entity: &Entity,
        state: &crate::simulation::SimulationState,
        budget: &crate::host::ByteBudget,
    ) -> Result<
        Option<(crate::worlds::base_observed::ObservedWork, crate::host::ByteReservation)>,
        crate::execution::ExecutionError,
    > {
        use crate::execution::ExecutionError;
        let Some(action) = entity.actor.as_ref().and_then(|actor| actor.action.as_ref())
            .filter(|action| action.stage == "working")
        else {
            return Ok(None);
        };
        let (scenery, contact, tool) = if let Some(binding) = action.scenery_work.as_deref() {
            let work = crate::scenery::rules(&state.installed)
                .and_then(|rules| rules.kind(&binding.kind))
                .and_then(|(_, kind)| kind.work.as_ref())
                .ok_or(ExecutionError::Invariant)?;
            let tool = crate::scenery::best_tool(state, &entity.id, work)?.and_then(|(_, id)| id);
            (Some(binding.target.as_str()), None, tool)
        } else if let Some(gathering) = action.gathering.as_ref() {
            // A bush that grows its berries again is picked, not worked.
            let Some(target) = action.target_id.as_deref().filter(|id| {
                state.physical.entities.get(id).is_some_and(|source| {
                    source.replenisher.is_none()
                        && source.resource.as_ref().is_some_and(|stock| stock.cast.is_none())
                })
            }) else {
                return Ok(None);
            };
            (None, Some(target), gathering.tool.as_ref().map(|tool| tool.id.as_str()))
        } else if let Some(method) =
            crate::manufacturing::current(&state.installed.retained, action)
            && let Some(kind) = method.station.as_deref()
            && let Some(piece) = crate::hearth::nearest_station(state, entity, kind)
        {
            let tool = action.manufacture_tools.as_deref().and_then(<[_]>::first);
            (None, Some(piece.id.as_str()), tool.map(|tool| tool.definition.id.as_str()))
        } else {
            return Ok(None);
        };
        let bytes = [Some(action.id.as_str()), scenery, contact, tool].into_iter().flatten()
            .map(str::len).sum();
        let storage = budget.reserve(bytes)?;
        let owned = |id: Option<&str>| id.map(str::to_owned);
        Ok(Some((crate::worlds::base_observed::ObservedWork {
            id: action.id.clone(),
            scenery: owned(scenery),
            contact: owned(contact),
            tool: owned(tool),
        }, storage)))
    }

    pub(crate) fn outward_body_activity(
        &self,
        entity: &Entity,
    ) -> Result<Option<String>, crate::received::ReceivedError> {
        let Some(action) = entity
            .actor
            .as_ref()
            .and_then(|actor| actor.action.as_ref())
        else {
            return Ok(None);
        };
        if !self.outward_activity.actions.contains(&action.kind) {
            return Ok(None);
        }
        let phase = match action.strike_phase {
            Some(crate::contact::StrikePhase::Windup) => "windup",
            Some(crate::contact::StrikePhase::Active) => "active",
            Some(crate::contact::StrikePhase::Recovery) => "recovery",
            None => self.outward_activity.preparing_phase.as_str(),
        };
        crate::encoding::json_record(&[
            action.id.as_str(),
            action.kind.as_str(),
            action.stage.as_str(),
            phase,
        ])
        .map(Some)
        .map_err(|_| crate::received::ReceivedError("Current outward action cannot be encoded."))
    }
    pub(crate) fn changed_outward_notice(
        &self,
        before: &crate::reception::ObservedBody,
        after: &crate::reception::ObservedBody,
    ) -> Option<crate::text::JsText> {
        if before.kind == after.kind
            && before.appearance == after.appearance
            && before.activity == after.activity
            && before.outward == after.outward
            && (!after.outward[0].is_empty()
                || before.label.as_ref().map(|name| &name.name)
                    == after.label.as_ref().map(|name| &name.name))
        {
            return None;
        }
        let label = after.outward[0]
            .is_empty()
            .then(|| {
                after
                    .label
                    .as_ref()
                    .map(|name| crate::text::TextRef::Text(&name.name))
            })
            .flatten();
        let mut text = crate::text::JsText::default();
        for piece in label
            .into_iter()
            .chain([
                crate::text::TextRef::Unicode(&after.kind),
                crate::text::TextRef::Text(&after.appearance),
            ])
            .chain(
                after
                    .outward
                    .iter()
                    .map(|value| crate::text::TextRef::Unicode(value)),
            )
        {
            if piece.is_empty() {
                continue;
            }
            if !text.is_empty() {
                text.push_str(", ");
            }
            piece.append_to(&mut text);
        }
        Some(text)
    }
}

#[path = "policy_residency/observation.rs"]
mod policy_residency;
