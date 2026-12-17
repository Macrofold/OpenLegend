//! Utterance-local disclosure. Only the private hearing record contains the
//! note. An ordinary mention never doubles as precise directions.
use super::*;
use crate::{
    simulation::SimulationState,
    speech::{SpeechWord, SpokenDirections},
    text::JsText,
};
use std::ops::Range;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MapReport {
    pub key: PlotKey,
    pub observed: Option<f64>,
    pub outcome: Learning,
    pub label: Option<JsText>,
}
heap_record!(PlotKey { level });
heap_record!(MapReport { key, label });

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlotMention {
    pub start: usize,
    pub end: usize,
    pub key: PlotKey,
    pub observed: Option<f64>,
    #[serde(skip)]
    layout: String,
    #[serde(skip)]
    origin: String,
    #[serde(skip)]
    order: u64,
}
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Clarification {
    pub start: usize,
    pub end: usize,
    pub key: PlotKey,
    #[serde(default)]
    pub pointed: bool,
}
heap_record!(Clarification { key });
#[derive(Serialize)]
pub struct LocationOptions {
    pub start: usize,
    pub end: usize,
    pub keys: Vec<PlotKey>,
}

pub(crate) struct Mentions {
    pub(crate) options: Vec<LocationOptions>,
    pub(crate) items: Vec<PlotMention>,
    _funding: ByteReservation,
}

impl MapPolicy {
    fn surface_key(&self, map: &GeometryMap, p: &SurfacePoint) -> Option<PlotKey> {
        let s = map.spatial.surfaces.iter().find(|s| s.id == p.surface_id)?;
        Some(self.key(map, &s.level_id, p.x, p.z))
    }
}

pub(crate) fn terms(text: &str) -> impl Iterator<Item = String> + '_ {
    text.split(|c: char| !c.is_alphanumeric())
        .filter(|s| !s.is_empty())
        .map(str::to_lowercase)
}

type Vocabulary = BTreeMap<String, Vec<(Vec<String>, PlotKey)>>;

fn insert(index: &mut Vocabulary, phrase: &str, key: PlotKey) {
    let words: Vec<_> = terms(phrase).collect();
    if let Some(first) = words.first() {
        index.entry(first.clone()).or_default().push((words, key));
    }
}

/// Match only the speaker's granted place evidence and installed relative
/// language. The word offsets are the same UTF-16 offsets used by hearing.
pub(crate) fn resolve(
    state: &SimulationState,
    actor: &str,
    text: &JsText,
    spans: &[SpeechWord],
    directions: Option<&SpokenDirections>,
    choices: &[Clarification],
    budget: &ByteBudget,
) -> Result<Mentions, ExecutionError> {
    let mut result = Mentions {
        options: Vec::new(),
        items: Vec::new(),
        _funding: budget.reserve(0)?,
    };
    let map = &state.installed.geometry;
    let Some(policy) = map.spatial.map_navigation.as_ref() else {
        return Ok(result);
    };
    let Some(body) = state.physical.entities.get(actor) else {
        return Ok(result);
    };
    let Some(life) = body.physical_life() else {
        return Ok(result);
    };
    let places = state.experience.known_places(actor).ok();
    let mut scratch = budget.reserve(4096 + text.storage_bytes() * 16 + spans.len() * 256)?;
    let mut index = Vocabulary::new();
    if let Some(standing) = body
        .supported_position()
        .and_then(|p| policy.surface_key(map, &p))
    {
        for phrase in &policy.here_phrases {
            insert(&mut index, phrase, standing.clone());
        }
    }
    let words: Vec<_> = spans
        .iter()
        .map(|w| {
            let value = text.slice(w.start as usize..w.end as usize);
            value.as_unicode().unwrap_or_default().to_lowercase()
        })
        .collect();
    if let Some(places) = places {
        for initial in words.iter().collect::<BTreeSet<_>>() {
            for place in places.starting_with(initial) {
                if let Some(label) = place.label.as_unicode()
                    && let Some(key) = place
                        .exact_surface_point()
                        .and_then(|p| policy.surface_key(map, p))
                {
                    scratch.resize(scratch.bytes() + 512 + label.len() * 32)?;
                    insert(&mut index, label, key);
                }
            }
        }
    }
    let precise =
        directions.and_then(|d| Some((d.start, d.end, policy.surface_key(map, &d.point)?)));
    let mut matches = BTreeSet::new();
    // The player can deliberately point out a place with words outside
    // the vocabulary. This cannot override a recognized location or smuggle
    // a non-public level into the listener's account.
    if choices.windows(2).any(|p| p[0].end > p[1].start) {
        return Err(ExecutionError::InvalidPosition);
    }
    let mut selected = choices.iter().filter(|c| !c.pointed).peekable();
    let mut pointed = choices.iter().filter(|c| c.pointed).peekable();
    let mut i = 0;
    while i < words.len() {
        let start = spans[i].start as usize;
        if let Some(explicit) = pointed.next_if(|c| c.start == start) {
            if !policy.covers(map, &explicit.key)
                || explicit.end <= start
                || spans
                    .binary_search_by_key(&explicit.end, |w| w.end as usize)
                    .is_err()
                || precise
                    .as_ref()
                    .is_some_and(|(a, b, _)| start < *b && *a < explicit.end)
            {
                return Err(ExecutionError::InvalidPosition);
            }
            matches.insert((start, explicit.end, explicit.key.clone()));
        }
        let Some(choices) = index.get(&words[i]) else {
            i += 1;
            continue;
        };
        let hits = || {
            choices
                .iter()
                .filter(|(phrase, _)| words[i..].starts_with(phrase))
        };
        let Some(n) = hits().map(|(p, _)| p.len()).max() else {
            i += 1;
            continue;
        };
        let end = spans[i + n - 1].end as usize;
        if matches.last().is_some_and(|(_, until, _)| *until > start) {
            return Err(ExecutionError::InvalidPosition);
        }
        let options: BTreeSet<_> = hits()
            .filter_map(|(phrase, key)| (phrase.len() == n).then_some(key))
            .collect();
        let resolved = if options.len() == 1 {
            options.first().copied()
        } else {
            let pointed = precise.as_ref().and_then(|(from, to, key)| {
                (*from <= start && end <= *to && options.contains(key)).then_some(key)
            });
            if pointed.is_none() {
                result.options.push(LocationOptions {
                    start,
                    end,
                    keys: options.iter().map(|k| (*k).clone()).collect(),
                });
            }
            if let Some(chosen) = selected.next_if(|c| c.start == start && c.end == end) {
                if pointed.is_some() || !options.contains(&chosen.key) {
                    return Err(ExecutionError::InvalidPosition);
                }
                Some(&chosen.key)
            } else {
                pointed
            }
        };
        if let Some(key) = resolved {
            matches.insert((start, end, key.clone()));
        }
        i += n;
    }
    if selected.next().is_some() || pointed.next().is_some() {
        return Err(ExecutionError::InvalidPosition);
    }
    if let Some(d) = precise {
        matches.insert(d);
    }
    result._funding.resize(
        matches.len() * (size_of::<PlotMention>() + 512)
            + result
                .options
                .iter()
                .map(|row| size_of::<LocationOptions>() + row.keys.capacity() * 128)
                .sum::<usize>(),
    )?;
    result
        .items
        .try_reserve_exact(matches.len())
        .map_err(|_| ExecutionError::Capacity)?;
    for (start, end, key) in matches {
        let selected = state.reception.geography.account(actor, life, &key);
        let (layout, origin, observed, order) = match selected {
            Some(a) => (a.layout.clone(), a.origin.clone(), a.observed, a.order),
            None => (
                identity(&Entry::Layout {
                    key: key.clone(),
                    opening: state.reception.geography.opening.clone(),
                    shapes: vec![],
                })?,
                digest(&(&state.reception.geography.opening, &key))?,
                None,
                0,
            ),
        };
        result.items.push(PlotMention {
            start,
            end,
            key,
            layout,
            origin,
            observed,
            order,
        });
    }
    Ok(result)
}

impl Mentions {
    /// Repeated mentions count once, at the first range the listener fully understood.
    fn heard<'a>(&'a self, ranges: &'a [Range<usize>]) -> impl Iterator<Item = &'a PlotMention> {
        let mut heard = BTreeSet::new();
        let mut runs = ranges.iter().peekable();
        self.items.iter().filter(move |&m| {
            while runs.peek().is_some_and(|r| r.end <= m.start) {
                runs.next();
            }
            runs.peek()
                .is_some_and(|r| r.start <= m.start && m.end <= r.end)
                && heard.insert(&m.key)
        })
    }

    pub(crate) fn proof(&self) -> Result<String, ExecutionError> {
        digest(
            &self
                .items
                .iter()
                .map(|m| (m, &m.layout, &m.origin, m.order))
                .collect::<Vec<_>>(),
        )
    }
}

fn landmark(state: &SimulationState, actor: &str, key: &PlotKey) -> Option<JsText> {
    let map = &state.installed.geometry;
    let policy = map.spatial.map_navigation.as_ref()?;
    let places = state.experience.known_places(actor).ok()?;
    let [x, z, right, far] = policy.extent(map, key);
    let mut nearest = None;
    let mut label = None;
    // Prefer a name inside the plot. Just outside its edge a familiar
    // landmark can still help, but a distant one gives misleading directions.
    for place in places.recent_destinations() {
        let Some(point) = place.exact_surface_point() else {
            continue;
        };
        let distance = (point.x - (x + right) * 0.5).hypot(point.z - (z + far) * 0.5);
        if distance > policy.plot_size {
            continue;
        }
        let Some(at) = policy.surface_key(map, point) else {
            continue;
        };
        if at.level != key.level {
            continue;
        }
        let rank = (at != *key, distance);
        if nearest.is_none_or(|prior| rank < prior) {
            nearest = Some(rank);
            label = Some(&place.label);
        } else if nearest == Some(rank) && label != Some(&place.label) {
            label = None;
        }
    }
    label.cloned()
}

pub(crate) fn receive(
    core: &mut CoreMutation<'_>,
    observer: &str,
    event: &str,
    own: bool,
    mentions: &Mentions,
    ranges: &[Range<usize>],
    budget: &ByteBudget,
) -> Result<Vec<MapReport>, ExecutionError> {
    let mut result = Vec::new();
    let Some(life) = core
        .state
        .physical
        .entities
        .get(observer)
        .and_then(|e| e.physical_life())
    else {
        return Ok(result);
    };
    for m in mentions.heard(ranges) {
        let outcome = if own {
            Learning::Shared
        } else {
            let atlas = &mut core.state.reception.geography;
            if atlas.get(&m.layout).is_none() {
                let opening = Entry::Layout {
                    key: m.key.clone(),
                    opening: atlas.opening.clone(),
                    shapes: vec![],
                };
                if identity(&opening)? != m.layout {
                    return Err(ExecutionError::Invariant);
                }
                core.journal.geography.put(atlas, opening, budget)?;
            }
            let candidate = Account {
                independent: Vec::new(),
                actor: observer.into(),
                life,
                key: m.key.clone(),
                layout: m.layout.clone(),
                origin: m.origin.clone(),
                observed: m.observed,
                order: m.order,
                direct: false,
                learned: core.state.physical.header.sim_time,
                source: event.into(),
            };
            let outcome = learn(core, candidate, budget)?;
            core.journal.geography.release(
                &mut core.state.reception.geography,
                m.layout.clone(),
                budget,
            )?;
            outcome
        };
        result.push(MapReport {
            key: m.key.clone(),
            observed: m.observed,
            outcome,
            label: landmark(core.state, observer, &m.key),
        });
    }
    Ok(result)
}
