//! The selected world's actual forecast fidelity and advance allowance. Saved
//! normal-play speed remains in its existing independent content owner.
use crate::install::{CanonicalInput, InstallError};
use serde::{Deserialize, Serialize};
use std::sync::Arc;
#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TimeRules {
    idle_horizon_seconds: f64,
    perception_travel_metres: f64,
    max_advance_seconds: f64,
    invalid_duration_message: crate::text::JsText,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    spoken_clock: Option<SpokenClock>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    personal_clock: Option<PersonalClock>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PersonalClock {
    resolution_seconds: f64,
    species: Vec<String>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SpokenClock {
    relative_days: indexmap::IndexMap<String, i8>,
    connectors: Vec<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    relative_delay: Option<SpokenDelay>,
}

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SpokenDelay {
    prefix: String,
    counts: indexmap::IndexMap<String, u32>,
    units: indexmap::IndexMap<String, f64>,
    continuations: Vec<String>,
    now_suffix: [String; 2],
}

impl SpokenDelay {
    fn reading(&self, prefix: &str, count: &str, unit: &str, at: f64) -> Option<f64> {
        if !prefix.eq_ignore_ascii_case(&self.prefix) {
            return None;
        }
        let seconds = self
            .units
            .iter()
            .find_map(|(name, seconds)| unit.eq_ignore_ascii_case(name).then_some(*seconds))?;
        let count = self
            .counts
            .iter()
            .find_map(|(word, value)| count.eq_ignore_ascii_case(word).then_some(*value))
            .or_else(|| {
                count
                    .bytes()
                    .all(|byte| byte.is_ascii_digit())
                    .then(|| count.parse::<u32>().ok())
                    .flatten()
            })?;
        let reading = at + f64::from(count) * seconds;
        (reading > at && reading <= crate::identity::MAX_SAFE_INTEGER as f64).then_some(reading)
    }
}

pub(crate) struct InstalledTimeRules {
    value: TimeRules,
    canonical: Arc<str>,
    sha256: String,
    _storage: crate::host::ResidentReservation,
}
impl InstalledTimeRules {
    pub(crate) fn install(
        input: CanonicalInput,
        budget: &crate::host::ByteBudget,
    ) -> Result<Self, InstallError> {
        let mut workspace = crate::install::reserve_typed_parse::<TimeRules>(
            &input.canonical,
            std::mem::size_of::<String>(),
            None,
            budget,
        )?;
        let value: TimeRules =
            serde_json::from_str(&input.canonical).map_err(|_| InstallError::DefinitionBody)?;
        input.verify(&value)?;
        if ![
            value.idle_horizon_seconds,
            value.perception_travel_metres,
            value.max_advance_seconds,
        ]
        .into_iter()
        .all(|value| value.is_finite() && value > 0.0)
            || value.spoken_clock.as_ref().is_some_and(|clock| {
                let word =
                    |text: &String| !text.trim().is_empty() && !text.contains(char::is_whitespace);
                (clock.relative_days.is_empty() && clock.relative_delay.is_none())
                    || !clock
                        .relative_days
                        .keys()
                        .chain(&clock.connectors)
                        .all(word)
                    || clock.relative_delay.as_ref().is_some_and(|delay| {
                        !word(&delay.prefix)
                            || delay.units.is_empty()
                            || !delay
                                .counts
                                .keys()
                                .chain(delay.units.keys())
                                .chain(&delay.continuations)
                                .chain(&delay.now_suffix)
                                .all(word)
                            || delay.counts.values().any(|count| *count == 0)
                            || delay
                                .units
                                .values()
                                .any(|seconds| !seconds.is_finite() || *seconds <= 0.0)
                    })
            })
            || value.personal_clock.as_ref().is_some_and(|clock| {
                !clock.resolution_seconds.is_finite() || clock.resolution_seconds < 0.0
                    || clock.species.is_empty()
                    || !clock.species.iter().all(|species| crate::values::is_safe_record_id(species))
            })
        {
            return Err(InstallError::DefinitionBody);
        }
        let bytes = crate::host::retained_size::heap_sum([
            input.canonical.len(),
            input.sha256.capacity(),
            2 * std::mem::size_of::<usize>(),
            crate::host::retained_size::HeapBytes::heap_bytes(&value.invalid_duration_message)
                .ok_or(InstallError::Capacity)?,
            value.personal_clock.as_ref().map_or(Some(0), |clock| {
                crate::host::retained_size::HeapBytes::heap_bytes(&clock.species)
            }).ok_or(InstallError::Capacity)?,
            value
                .spoken_clock
                .as_ref()
                .map_or(Some(0), |clock| {
                    use crate::host::retained_size::HeapBytes;
                    let bytes = clock
                        .relative_days
                        .heap_bytes()?
                        .checked_add(clock.connectors.heap_bytes()?)?;
                    clock.relative_delay.as_ref().map_or(Some(bytes), |delay| {
                        bytes
                            .checked_add(delay.prefix.heap_bytes()?)?
                            .checked_add(delay.counts.heap_bytes()?)?
                            .checked_add(delay.units.heap_bytes()?)?
                            .checked_add(delay.continuations.heap_bytes()?)?
                            .checked_add(delay.now_suffix[0].heap_bytes()?)?
                            .checked_add(delay.now_suffix[1].heap_bytes()?)
                    })
                })
                .ok_or(InstallError::Capacity)?,
        ])
        .ok_or(InstallError::Capacity)?;
        let storage = workspace
            .split_off(bytes)
            .map_err(|_| InstallError::Capacity)?;
        let storage = budget
            .adopt_record(storage)
            .map_err(|_| InstallError::Capacity)?;
        Ok(Self {
            value,
            canonical: Arc::from(input.canonical),
            sha256: input.sha256,
            _storage: storage,
        })
    }
    pub(crate) fn idle_horizon_seconds(&self) -> f64 {
        self.value.idle_horizon_seconds
    }
    pub(crate) fn perception_travel_metres(&self) -> f64 {
        self.value.perception_travel_metres
    }
    pub(crate) fn maximum_advance_seconds(&self) -> f64 {
        self.value.max_advance_seconds
    }
    pub(crate) fn invalid_duration_message(&self) -> &crate::text::JsText {
        &self.value.invalid_duration_message
    }
    pub(crate) fn personal_clock_seconds(&self, entity: &crate::state::Entity) -> Option<f64> {
        let actor = entity.actor.as_ref()?;
        let clock = self.value.personal_clock.as_ref()?;
        let species = actor.species.as_deref()?;
        (actor.alive && !actor.incapacitated && entity.actively_participates()
            && clock.species.iter().any(|allowed| allowed == species))
            .then_some(clock.resolution_seconds)
    }
    pub(crate) fn personal_clock_bounds(
        at: f64, resolution_seconds: f64, offset_hours: f64,
    ) -> (f64, f64) {
        if resolution_seconds == 0.0 {
            return (at, at);
        }
        let offset = offset_hours * 3600.0;
        let from = ((at + offset) / resolution_seconds).floor() * resolution_seconds - offset;
        (from, from + resolution_seconds)
    }
    /// Resolve one unambiguous reading from complete heard clock phrases.
    /// It stays conditional on the speaker using their utterance as the
    /// anchor. This is evidence of wording, independent of assent or plans.
    pub(crate) fn spoken_clock_reading(
        &self,
        speech: &crate::reception::PerceivedSpeech,
        at: f64,
        offset: f64,
        named_times: &indexmap::IndexMap<String, f64>,
    ) -> Option<(f64, bool)> {
        fn first(word: &str) -> &str {
            word.trim_start_matches(['(', '"', '“', '‘'])
        }
        fn last(word: &str) -> &str {
            word.trim_end_matches(['.', ',', '?', '!', ':', ';', ')', '"', '”', '’'])
        }
        let clock = self.value.spoken_clock.as_ref()?;
        let day = |word: &str| {
            clock
                .relative_days
                .iter()
                .find_map(|(name, value)| word.eq_ignore_ascii_case(name).then_some(*value))
        };
        let hour = |word: &str| {
            named_times
                .iter()
                .find_map(|(name, value)| word.eq_ignore_ascii_case(name).then_some(*value))
        };
        let mut reading = None;
        let mut segments = speech.segments.iter().peekable();
        while let Some(segment) = segments.next() {
            let crate::reception::SpeechSegment::Heard { text } = segment else {
                continue;
            };
            let Some(text) = text.as_unicode() else {
                continue;
            };
            let followed_by_gap = matches!(
                segments.peek(),
                Some(crate::reception::SpeechSegment::Unintelligible)
            );
            let mut before = "";
            let mut prior = "";
            let mut words = text.split_whitespace().peekable();
            while let Some(current) = words.next() {
                let ending = last(current);
                let parsed = day(first(prior))
                    .zip(hour(ending))
                    .or_else(|| {
                        hour(first(prior))
                            .zip(day(ending))
                            .map(|(hour, day)| (day, hour))
                    })
                    .or_else(|| {
                        clock
                            .connectors
                            .iter()
                            .any(|name| prior.eq_ignore_ascii_case(name))
                            .then(|| day(first(before)).zip(hour(ending)))
                            .flatten()
                    });
                let candidate = if let Some((days, hour)) = parsed {
                    Some((crate::time::local_clock::relative_day_reading(
                        at, offset, days, hour,
                    )?, false))
                } else {
                    let relative = clock.relative_delay.as_ref().and_then(|delay| {
                        delay
                            .reading(first(before), prior, ending, at)
                            .map(|at| (delay, at))
                    });
                    if let Some((delay, candidate)) = relative {
                        if ending == current {
                            let mut following = words.clone();
                            match following.next() {
                                None if followed_by_gap => return None,
                                Some(next)
                                    if delay
                                        .continuations
                                        .iter()
                                        .any(|word| last(next).eq_ignore_ascii_case(word)) =>
                                {
                                    if !next.eq_ignore_ascii_case(&delay.now_suffix[0])
                                        || !following.next().is_some_and(|word| {
                                            last(word).eq_ignore_ascii_case(&delay.now_suffix[1])
                                        })
                                    {
                                        return None;
                                    }
                                }
                                _ => {}
                            }
                        }
                        Some((candidate, true))
                    } else {
                        None
                    }
                };
                if let Some(candidate) = candidate {
                    if reading.is_some_and(|prior| prior != candidate) {
                        return None;
                    }
                    reading = Some(candidate);
                }
                before = prior;
                prior = current;
            }
        }
        reading
    }

    pub(crate) fn canonical(&self) -> &str {
        &self.canonical
    }
    pub(crate) fn sha256(&self) -> &str {
        &self.sha256
    }
}
