//! Admission checks only the supplied response grammar. World permissions,
//! current references and each operation's ordinary refusal remain with their
//! semantic owners. Keep the exact JSON cell for the one canonical digest;
//! optional-null fields and property order are not rebuilt from typed defaults.
use super::*;
use crate::records::SqlCell;
use crate::text::JsText;

const FIELDS: [&str; 10] = [
    "talk", "act", "think", "goal", "plan", "note", "name", "appraise", "observe", "remember",
];

pub(crate) struct ActorResponse {
    pub(super) value: SqlCell,
    pub(super) _reservation: ByteReservation,
}
#[derive(Debug)]
pub(crate) enum ResponseEnvelopeError {
    Malformed,
    Capacity,
}
impl From<crate::host::CapacityError> for ResponseEnvelopeError {
    fn from(_: crate::host::CapacityError) -> Self {
        Self::Capacity
    }
}
impl ResponseEnvelopeError {
    pub(crate) fn is_capacity(&self) -> bool {
        matches!(self, Self::Capacity)
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(crate) enum ResponseKind {
    Talk,
    Act,
    Think,
    Goal,
    Plan,
    Note,
    Name,
    Appraise,
    Observe,
    Remember,
}
pub(crate) struct ResponseOperation<'a> {
    pub local_id: &'a str,
    pub requires_accepted: &'a [SqlCell],
    pub kind: ResponseKind,
    pub data: &'a SqlCell,
}

fn text(value: &SqlCell) -> bool {
    value.as_text().is_some()
}
fn nullable_text(value: &SqlCell) -> bool {
    value.is_null() || text(value)
}

/// An offered cue reference can cease to be available. The goal writer
/// checks that reference against the actual captured opportunities.
pub fn well_formed_goal_cue(cue: &SqlCell) -> bool {
    let field = match cue.get("kind").and_then(SqlCell::as_str) {
        Some("next-encounter") => "subjectId",
        Some("condition-change") => "conditionId",
        Some("next-visit") => "placeId",
        Some("activity-result") if cue.get("attemptId").is_some() => "attemptId",
        Some("activity-result") => "activityId",
        _ => return false,
    };
    exact(cue, &["kind", field, "repeat"], &[])
        && cue.get(field).is_some_and(safe_id)
        && cue.get("repeat").and_then(SqlCell::as_bool).is_some()
}
fn strings(value: &SqlCell) -> Option<&[SqlCell]> {
    value.as_array().filter(|values| values.iter().all(text))
}
fn exact(value: &SqlCell, keys: &[&str], optional: &[&str]) -> bool {
    value.as_object().is_some_and(|object| {
        keys.iter().all(|key| object.contains_key(*key))
            && object
                .keys()
                .all(|key| keys.contains(&key.as_str()) || optional.contains(&key.as_str()))
    })
}
fn field<'a>(value: &'a SqlCell, key: &str) -> Option<&'a SqlCell> {
    value.get(key)
}
fn all_fields(value: &SqlCell, keys: &[&str], valid: fn(&SqlCell) -> bool) -> bool {
    keys.iter().all(|key| field(value, key).is_some_and(valid))
}
fn safe_integer(value: &SqlCell) -> bool {
    value.as_f64().is_some_and(|n| {
        n.is_finite() && n.fract() == 0.0 && n.abs() <= crate::identity::MAX_SAFE_INTEGER as f64
    })
}
fn count(value: &SqlCell) -> bool {
    safe_integer(value) && value.as_f64().is_some_and(|n| n >= 0.0)
}
fn one_of(value: &SqlCell, choices: &[&str]) -> bool {
    value.as_str().is_some_and(|s| choices.contains(&s))
}
fn nullable(value: Option<&SqlCell>, valid: impl FnOnce(&SqlCell) -> bool) -> bool {
    value.is_none_or(|value| value.is_null() || valid(value))
}

fn timing_shape(timing: &SqlCell) -> bool {
    let delay = |value: &SqlCell| value.as_f64().is_some_and(|n| n.is_finite() && n >= 0.0);
    exact(timing, &[], &["source", "afterSeconds", "leadSeconds", "destination"])
        && nullable(timing.get("source"), text)
        && nullable(timing.get("afterSeconds"), delay)
        && nullable(timing.get("leadSeconds"), delay)
        && nullable(timing.get("destination"), text)
        && (timing.get("source").is_some_and(|v| !v.is_null())
            != timing.get("afterSeconds").is_some_and(|v| !v.is_null()))
}
fn watch(value: &SqlCell) -> bool {
    exact(value, &["subjectId", "placeLabel", "trigger"], &["until"])
        && all_fields(value, &["subjectId", "placeLabel"], text)
        && value
            .get("placeLabel")
            .and_then(SqlCell::as_text)
            .is_some_and(|label| !label.trim_is_empty() && label.units_len() <= 160)
        && nullable(value.get("until"), |n| {
            n.as_f64().is_some_and(|n| n.is_finite() && n > 0.0)
        })
        && value.get("trigger").is_some_and(|trigger| {
            match trigger.get("kind").and_then(SqlCell::as_str) {
                Some("sighting") => exact(trigger, &["kind"], &[]),
                Some("presence") => {
                    exact(trigger, &["kind", "initial"], &[])
                        && trigger.get("initial").is_some_and(|initial| {
                            one_of(initial, &["report-current", "changes-only"])
                        })
                }
                _ => false,
            }
        })
}
fn safe_id(value: &SqlCell) -> bool {
    value.as_str().is_some_and(is_safe_record_id)
}
fn local_id(id: &str) -> bool {
    let mut bytes = id.bytes();
    id.len() <= 24
        && bytes.next().is_some_and(|b| b.is_ascii_lowercase())
        && bytes.all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'_')
        && is_safe_record_id(id)
}
fn slots(value: &SqlCell) -> bool {
    if !exact(
        value,
        &[
            "itemId",
            "instrumentId",
            "recipientId",
            "quantity",
            "quantityMode",
            "until",
            "method",
        ],
        &[],
    ) {
        return false;
    }
    let get = |key| field(value, key).expect("Exact intent slot field");
    ["itemId", "instrumentId", "recipientId"]
        .iter()
        .all(|key| nullable(Some(get(key)), safe_id))
        && if get("quantity").is_null() {
            get("quantityMode").is_null()
        } else {
            get("quantity")
                .as_u64()
                .is_some_and(|n| (1..=999).contains(&n))
                && one_of(get("quantityMode"), &["exact", "held"])
        }
        && nullable(Some(get("until")), |value| {
            value
                .as_text()
                .is_some_and(|s| !s.is_empty() && s.units_len() <= 24)
        })
        && nullable(Some(get("method")), |value| {
            value
                .as_text()
                .is_some_and(|s| !s.trim_is_empty() && s.units_len() <= 200)
        })
}
fn valid_payload(operation: &ResponseOperation<'_>) -> bool {
    let data = operation.data;
    let get = |key| field(data, key);
    match operation.kind {
        ResponseKind::Talk => {
            exact(
                data,
                &["text", "addresseeEntityId", "volume"],
                &["selfIntroduction", "addresseeRole", "directions"],
            ) && get("text").is_some_and(text)
                && get("addresseeEntityId").is_some_and(nullable_text)
                && get("volume").is_some_and(|v| one_of(v, &["whisper", "normal", "shout"]))
                && nullable(get("selfIntroduction"), text)
                && nullable(get("directions"), |direction| {
                    exact(direction, &["rememberedPlaceId", "passage"], &[])
                        && all_fields(direction, &["rememberedPlaceId", "passage"], text)
                })
                && get("addresseeRole").is_none_or(|v| {
                    !get("addresseeEntityId")
                        .expect("Exact talk field")
                        .is_null()
                        && one_of(v, &["body", "remembered"])
                })
        }
        ResponseKind::Think => {
            let delay = |field| get(field).and_then(SqlCell::as_f64)
                .filter(|seconds| seconds.is_finite() && *seconds >= 1.);
            exact(data, &["text", "aboutEntityIds"], &["references", "reviewAfterSeconds", "reviewEverySeconds", "observedCue", "timing", "skipReview"])
                && get("text").is_some_and(text)
                && get("aboutEntityIds").and_then(strings).is_some()
                && ["reviewAfterSeconds", "reviewEverySeconds"].into_iter()
                    .all(|field| nullable(get(field), |_| delay(field).is_some()))
                && (delay("reviewEverySeconds").is_none() || delay("reviewAfterSeconds").is_some()
                    || get("timing").is_some_and(|value| !value.is_null()))
                && nullable(get("observedCue"), well_formed_goal_cue)
                && nullable(get("timing"), timing_shape)
                && nullable(get("skipReview"), |value| value.as_bool().is_some())
                && get("references").is_none_or(|references| {
                    references.as_array().is_some_and(|references| {
                        references.iter().all(|reference| {
                            exact(reference, &["subjectId", "passage", "occurrence"], &[])
                                && all_fields(reference, &["subjectId", "passage"], text)
                                && nullable(reference.get("occurrence"), |value| {
                                    count(value) && value.as_f64().is_some_and(|n| n > 0.0)
                                })
                        })
                    })
                })
        }
        ResponseKind::Act => {
            if get("kind").and_then(SqlCell::as_str) == Some("route") {
                return exact(data, &["kind", "decision", "reviewAfterSeconds"], &[])
                    && match get("decision").and_then(SqlCell::as_str) {
                        Some("wait") => get("reviewAfterSeconds")
                            .and_then(SqlCell::as_f64)
                            .is_some_and(|s| s.is_finite() && s > 0.),
                        Some("quickest" | "avoid" | "decline") => {
                            get("reviewAfterSeconds").is_some_and(SqlCell::is_null)
                        }
                        _ => false,
                    };
            }
            exact(
                data,
                &[
                    "kind",
                    "actionId",
                    "verb",
                    "targetEntityId",
                    "description",
                    "mode",
                ],
                &[
                    "invocation",
                    "slots",
                    "rememberedPlaceId",
                    "routePreference",
                ],
            ) && get("kind")
                .is_some_and(|v| one_of(v, &["known", "expression", "proposal", "invoke"]))
                && get("mode").is_some_and(|v| one_of(v, &["enqueue", "replace", "interrupt"]))
                && all_fields(
                    data,
                    &["actionId", "verb", "targetEntityId", "description"],
                    nullable_text,
                )
                && nullable(get("slots"), slots)
                && nullable(get("rememberedPlaceId"), safe_id)
                && get("routePreference").is_none_or(|v| {
                    one_of(v, &["compare", "avoid"])
                        && get("rememberedPlaceId").is_some_and(safe_id)
                })
        }
        ResponseKind::Goal => {
            exact(
                data,
                &[
                    "operation",
                    "goalId",
                    "expectedRevision",
                    "objective",
                ],
                &["parentId", "reviewAfterSeconds", "reviewEverySeconds", "basis", "observedCue", "details", "timing", "skipReview", "fromThought"],
            ) && get("operation").is_some_and(|v| {
                one_of(
                    v,
                    &["create", "revise", "pause", "resume", "complete", "abandon"],
                )
            }) && all_fields(data, &["goalId", "objective"], nullable_text)
                && get("parentId").is_none_or(nullable_text)
                && get("expectedRevision").is_some_and(|v| v.is_null() || count(v))
                && nullable(get("basis"), text)
                && nullable(get("fromThought"), text)
                && nullable(get("details"), |details| {
                    exact(details, &[], &["importance", "reason", "conditions", "progress"])
                        && nullable(details.get("importance"), |value| {
                            value.as_f64().is_some_and(|number| (0.0..=10.0).contains(&number))
                        })
                        && ["reason", "conditions", "progress"].iter().all(|field| nullable(details.get(field), text))
                })


                && nullable(get("observedCue"), well_formed_goal_cue)
                && nullable(get("timing"), timing_shape)
                && nullable(get("skipReview"), |value| value.as_bool().is_some())
                && ["reviewAfterSeconds", "reviewEverySeconds"].iter().all(|field| {
                    nullable(get(field), |v| v.as_f64().is_some_and(|n| n.is_finite() && n > 0.0))
                })
        }
        ResponseKind::Plan => {
            exact(
                data,
                &["mode", "expectedRevision", "goalId", "steps"],
                &["watch"],
            ) && nullable(get("watch"), watch)
                && get("mode")
                    .is_some_and(|v| one_of(v, &["enqueue", "replace", "interrupt", "cancel"]))
                && get("expectedRevision").is_some_and(count)
                && get("goalId").is_some_and(nullable_text)
                && get("steps")
                    .and_then(SqlCell::as_array)
                    .is_some_and(|steps| {
                        steps.len() <= 8
                            && steps.iter().enumerate().all(|(index, step)| {
                                exact(step, &["actionId", "itemFromStep", "useItemAs"], &["reasons"])
                                    && nullable(step.get("reasons"), |reasons| {
                                        exact(reasons, &["goalIds", "independent"], &[])
                                            && reasons.get("goalIds").and_then(strings).is_some()
                                            && reasons.get("independent").and_then(SqlCell::as_bool).is_some()
                                    })
                                    && if let Some(action) =
                                        step.get("actionId").filter(|v| !v.is_null())
                                    {
                                        text(action)
                                            && step
                                                .get("itemFromStep")
                                                .is_some_and(SqlCell::is_null)
                                            && step.get("useItemAs").is_some_and(SqlCell::is_null)
                                    } else {
                                        step.get("itemFromStep")
                                            .and_then(SqlCell::as_u64)
                                            .is_some_and(|from| from < index as u64)
                                            && step
                                                .get("useItemAs")
                                                .is_some_and(|v| one_of(v, &["equip", "eat"]))
                                    }
                            })
                    })
        }
        ResponseKind::Note => {
            exact(data, &["subjectId", "expectedRevision", "text"], &[])
                && get("subjectId").is_some_and(nullable_text)
                && get("text").is_some_and(text)
                && get("expectedRevision").is_some_and(safe_integer)
        }
        ResponseKind::Name => {
            exact(data, &["subjectId", "expectedRevision", "givenName"], &[])
                && all_fields(data, &["subjectId", "givenName"], text)
                && get("expectedRevision").is_some_and(safe_integer)
        }
        // The source envelope deliberately leaves AppraisalChange semantics to
        // changeAppraisal, so a bad change is one refused component, not a lost
        // independent talk/goal operation elsewhere in the response.
        ResponseKind::Appraise => true,
        ResponseKind::Observe => {
            exact(data, &["subjects"], &[])
                && get("subjects").and_then(strings).is_some_and(|values| {
                    values.len() <= 32
                        && values
                            .iter()
                            .enumerate()
                            .all(|(at, value)| !values[..at].contains(value))
                })
        }
        ResponseKind::Remember => {
            exact(data, &["sources", "text"], &[])
                && get("sources")
                    .and_then(strings)
                    .is_some_and(|values| !values.is_empty() && values.len() <= 8)
                && get("text")
                    .and_then(SqlCell::as_text)
                    .is_some_and(|value| !value.trim_is_empty() && value.units_len() <= 1200)
        }
    }
}
fn operation(value: &SqlCell) -> Option<ResponseOperation<'_>> {
    if value.as_object()?.len() != 3 {
        return None;
    }
    let local_id = value.get("localId")?.as_str()?;
    let requires_accepted = value.get("requiresAccepted")?.as_array()?;
    let (index, data) = FIELDS
        .iter()
        .enumerate()
        .find_map(|(i, key)| value.get(key).filter(|v| v.is_object()).map(|v| (i, v)))?;
    let kind = [
        ResponseKind::Talk,
        ResponseKind::Act,
        ResponseKind::Think,
        ResponseKind::Goal,
        ResponseKind::Plan,
        ResponseKind::Note,
        ResponseKind::Name,
        ResponseKind::Appraise,
        ResponseKind::Observe,
        ResponseKind::Remember,
    ][index];
    Some(ResponseOperation {
        local_id,
        requires_accepted,
        kind,
        data,
    })
}
impl ActorResponse {
    pub(crate) fn retained_bytes(value: &SqlCell) -> Option<usize> {
        value.heap_bytes()?.checked_add(size_of::<Self>())
    }

    /// Check the current response grammar and byte bound directly on the
    /// already funded value. Keeping its fields in order preserves replay digests.
    pub(crate) fn admit(
        value: SqlCell,
        limits: &ResponseLimits,
        reservation: ByteReservation,
    ) -> Result<Self, ResponseEnvelopeError> {
        let Some(operations) = value.get("operations").and_then(SqlCell::as_array) else {
            return Err(ResponseEnvelopeError::Malformed);
        };
        let valid = exact(&value, &["operations"], &[])
            && operations.len() as u64 <= limits.operations
            && crate::encoding::json_record_len(&value)
                .map_err(|_| ResponseEnvelopeError::Malformed)? as u64
                <= limits.bytes
            && operations.iter().enumerate().all(|(at, raw)| {
                let Some(op) = operation(raw) else {
                    return false;
                };
                valid_payload(&op)
                    && local_id(op.local_id)
                    && !operations[..at].iter().any(|prior| {
                        prior.get("localId").and_then(SqlCell::as_str) == Some(op.local_id)
                    })
                    && op.requires_accepted.len() <= 16
                    && op.requires_accepted.iter().enumerate().all(|(index, id)| {
                        !op.requires_accepted[..index].contains(id)
                            && id.as_str().is_some_and(|id| {
                                operations[..at].iter().any(|prior| {
                                    prior.get("localId").and_then(SqlCell::as_str) == Some(id)
                                })
                            })
                    })
            });
        if !valid {
            return Err(ResponseEnvelopeError::Malformed);
        }
        Ok(Self {
            value,
            _reservation: reservation,
        })
    }
    pub(crate) fn value(&self) -> &SqlCell {
        &self.value
    }
    pub(crate) fn len(&self) -> usize {
        self.value
            .get("operations")
            .and_then(SqlCell::as_array)
            .expect("Admitted response operations")
            .len()
    }
    pub(crate) fn operation(&self, index: usize) -> Option<ResponseOperation<'_>> {
        operation(self.value.get("operations")?.as_array()?.get(index)?)
    }
}
impl<'a> ResponseOperation<'a> {
    pub(super) fn actor_relative_move(&self) -> bool {
        let invocation = self.data.get("invocation");
        self.kind == ResponseKind::Act
            && self.data.get("kind").and_then(SqlCell::as_str) == Some("invoke")
            && invocation
                .and_then(|v| v.get("family"))
                .and_then(SqlCell::as_str)
                == Some("move")
            && invocation
                .and_then(|v| v.get("frame"))
                .and_then(SqlCell::as_str)
                == Some("actor")
    }
    pub(crate) fn text(&self, key: &str) -> Option<&'a JsText> {
        self.data.get(key)?.as_text()
    }
}
