//! Actor-owned remembered points with their exact evidence for action admission.
use super::*;
use crate::experience::{KnownPlaceCapsule, PlaceProvenance, personal_fact_alias};
use crate::host::retained_size::{HeapBytes, heap_record};
use crate::simulation::SimulationState;
use crate::state::{ActorState, Entity, Placement, RememberedPlace, SurfacePoint};
use crate::text::JsText;
use std::mem::size_of;
use std::sync::LazyLock;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Wording {
    remembered_request: JsText,
    reported_request: JsText,
    known_request: JsText,
}

static WORDING: LazyLock<Wording> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../../../packages/domain/src/typed-movement-format.json"
    ))
    .expect("the shared typed movement wording is a build input")
});

struct PlaceEvidence {
    capsule: KnownPlaceCapsule,
    alias: String,
}
heap_record!(PlaceEvidence { capsule, alias });

struct PlaceChoice {
    id: String,
    place: RememberedPlace,
    evidence: Option<PlaceEvidence>,
    request: JsText,
    walk: Option<WalkEstimate>,
}
heap_record!(PlaceChoice { id, place, evidence, request });

struct WalkEstimate {
    distance: f64,
    at_destination: bool,
    seconds: Option<f64>,
    route: bool,
}

impl PlaceChoice {
    fn projected(&self) -> RuntimeNpcRememberedMove<'_> {
        RuntimeNpcRememberedMove {
            id: &self.id,
            request: &self.request,
            walking_seconds: self
                .walk
                .as_ref()
                .and_then(|estimate| estimate.seconds)
                .map(|s| s.ceil() as u64),
            walking_route: self.walk.as_ref().is_some_and(|estimate| estimate.route),
        }
    }
}

enum Source<'a> {
    Sight(&'a RememberedPlace),
    Acquired(&'a KnownPlaceCapsule, &'a SurfacePoint),
}

impl<'a> Source<'a> {
    fn label(&self) -> &'a JsText {
        match self {
            Self::Sight(place) => &place.label,
            Self::Acquired(capsule, _) => &capsule.label,
        }
    }

    fn learned_at(&self) -> f64 {
        match self {
            Self::Sight(place) => place.at,
            Self::Acquired(capsule, _) => capsule.acquired_at,
        }
    }

    fn bound(&self) -> Option<usize> {
        match self {
            Self::Sight(place) => place.heap_bytes(),
            Self::Acquired(capsule, point) => capsule.heap_bytes()?
                .checked_add(capsule.label.storage_bytes())?
                .checked_add(capsule.place_id.len())?
                .checked_add(capsule.source_event_id.heap_bytes()?)?
                .checked_add(point.heap_bytes()?)?
                .checked_add(capsule.source.id.len().checked_mul(3)? + 96),
        }
    }

    fn wording(&self) -> &'static JsText {
        match self {
            Self::Sight(_) => &WORDING.remembered_request,
            Self::Acquired(capsule, _) if capsule.provenance == PlaceProvenance::Testimony => {
                &WORDING.reported_request
            }
            Self::Acquired(..) => &WORDING.known_request,
        }
    }

    fn prepare(self) -> Result<(RememberedPlace, Option<PlaceEvidence>), RuntimeError> {
        match self {
            Self::Sight(place) => Ok((place.clone(), None)),
            Self::Acquired(capsule, point) => {
                let place = RememberedPlace {
                    subject_id: capsule.place_id.clone(), label: capsule.label.clone(),
                    episode: capsule.source_event_id.clone(), point: point.clone(), at: capsule.observed_at,
                };
                let alias = personal_fact_alias(&capsule.source.id, capsule.facet_ordinal)
                    .map_err(failure)?;
                Ok((place, Some(PlaceEvidence { capsule: capsule.clone(), alias })))
            }
        }
    }
}

pub(crate) struct RememberedPlaces {
    choices: Vec<PlaceChoice>,
    _custody: ByteReservation,
}

impl RememberedPlaces {
    pub(super) fn capture(
        state: &SimulationState,
        actor_id: &str,
        entity: &Entity,
        actor: &ActorState,
        serial: u64,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<Self>>, RuntimeError> {
        let sightings = actor.agency.places.as_deref().unwrap_or_default();
        let maximum = usize::try_from(state.installed.agency_limits.places)
            .map_err(|_| CapacityError)?;
        let known = state.experience.known_places(actor_id).ok();
        let mut selected = Vec::new();
        let _choices = budget.reserve((sightings.len() + maximum)
            .checked_mul(size_of::<Source<'_>>()).ok_or(CapacityError)?)?;
        selected.try_reserve_exact(sightings.len() + maximum).map_err(|_| CapacityError)?;
        selected.extend(sightings.iter().map(Source::Sight));
        if let Some(known) = known {
            selected.extend(known.recent_destinations().take(maximum).filter_map(|capsule| {
                if !Self::capsule_permitted(state, actor_id, capsule) {
                    return None;
                }
                Some(Source::Acquired(capsule, capsule.exact_surface_point()?))
            }));
        }
        if selected.is_empty() || maximum == 0 {
            return Ok(None);
        }
        selected.sort_by(|left, right| right.learned_at().total_cmp(&left.learned_at()));
        selected.truncate(maximum);
        let bound = selected.iter().try_fold(
            size_of::<Self>() + 2 * size_of::<usize>(),
            |bytes, source| {
                // Both exact UTF-16 and its quoted JSON may coexist during composition.
                let text = source.label().storage_bytes().checked_add(
                    source.wording().storage_bytes() + 1,
                )?.checked_mul(20)?.checked_add(64)?;
                bytes.checked_add(size_of::<PlaceChoice>() + 40)?
                    .checked_add(source.bound()?)?.checked_add(text)
            },
        ).ok_or(CapacityError)?;
        let mut custody = budget.reserve(bound)?;
        let mut choices = Vec::new();
        choices.try_reserve_exact(selected.len()).map_err(|_| CapacityError)?;
        // Only the active destination can use a committed route. Every other
        // estimate stays a cheap straight line, without route preparation.
        let trip = crate::plans::review_timing::trip(state, entity);
        let origin = match entity.placement.as_ref() {
            Some(Placement::World { position, support_surface_id, .. }) => {
                Some((*position, support_surface_id.as_deref()))
            }
            _ => None,
        };
        let speed = if !actor.incapacitated && origin.is_some_and(|(_, support)| support.is_some()) {
            state.installed.ordinary_walking_speed(entity)
        } else {
            None
        };
        let tolerance = state.installed.movement_settings.arrival_tolerance;
        let stop = JsText::from(".");
        for (ordinal, source) in selected.into_iter().enumerate() {
            let prefix = source.wording();
            let (place, evidence) = source.prepare()?;
            if evidence.as_ref().is_some_and(|basis| Self::alias_revoked(state, actor_id, basis)) {
                continue;
            }
            let walk = origin.map(|(position, support)| {
                let distance = crate::spatial::distance(position, place.point.point());
                let at_destination = distance <= tolerance
                    && support == Some(place.point.surface_id.as_str());
                let route = trip.filter(|(goal,_)| **goal == place.point);
                let seconds = if let Some((_,seconds)) = route { seconds } else {
                    speed.filter(|_| distance > tolerance || at_destination)
                        .map(|speed| if at_destination { 0. } else { distance/speed })
                }.filter(|seconds| *seconds <= crate::identity::MAX_SAFE_INTEGER as f64);
                WalkEstimate { distance, at_destination, seconds, route:route.is_some() }
            });
            choices.push(PlaceChoice {
                id: format!("place-{serial}-{ordinal}"),
                request: JsText::concat(&[prefix, &place.label, &stop]),
                place,
                evidence,
                walk,
            });
        }
        if choices.is_empty() {
            return Ok(None);
        }
        custody.resize(
            choices.heap_bytes()
                .and_then(|bytes| bytes.checked_add(size_of::<Self>() + 2 * size_of::<usize>()))
                .ok_or(CapacityError)?,
        )?;
        Ok(Some(Arc::new(Self { choices, _custody: custody })))
    }

    fn capsule_permitted(state: &SimulationState, actor_id: &str, capsule: &KnownPlaceCapsule) -> bool {
        !state.experience.actor(actor_id).is_some_and(|history| {
            history.privacy.revoked(&capsule.source.id)
                || capsule.source_event_id.as_ref().is_some_and(|id| history.privacy.revoked(id))
                || capsule.personal_source.as_ref().is_some_and(|source| history.privacy.revoked(&source.id))
        })
    }

    fn evidence_current(state: &SimulationState, actor_id: &str, evidence: &PlaceEvidence) -> bool {
        let capsule = &evidence.capsule;
        Self::capsule_permitted(state, actor_id, capsule)
            && !Self::alias_revoked(state, actor_id, evidence)
            && state
                .experience
                .known_places(actor_id)
                .is_ok_and(|known| known.contains_destination(capsule))
    }

    fn alias_revoked(state: &SimulationState, actor_id: &str, evidence: &PlaceEvidence) -> bool {
        state.experience.actor(actor_id).is_some_and(|history| history.privacy.revoked(&evidence.alias))
    }

    /// A paid choice carries permitted remembered wording. The effect owner
    /// separately checks the selected point and actual support before moving.
    pub(super) fn labels_current(&self, state: &SimulationState, actor_id: &str, actor: &ActorState) -> bool {
        self.choices.iter().all(|choice| match &choice.evidence {
            Some(evidence) => Self::evidence_current(state, actor_id, evidence),
            None => actor.agency.places.as_ref().is_some_and(|places| places.iter().any(|place| {
                place.subject_id == choice.place.subject_id
                    && place.episode == choice.place.episode
                    && place.label == choice.place.label
            })),
        })
    }

    fn choice(&self, id: &str, request: &JsText) -> Option<&PlaceChoice> {
        self.choices.iter().find(|choice| choice.id == id && &choice.request == request)
    }

    pub(crate) fn get(&self, id: &str, request: &JsText) -> Option<&RememberedPlace> {
        Some(&self.choice(id, request)?.place)
    }

    pub(crate) fn get_current(
        &self, state: &SimulationState, actor_id: &str, id: &str, request: &JsText,
    ) -> Option<&RememberedPlace> {
        self.current_place(state, actor_id, self.choice(id, request)?)
    }

    pub(crate) fn about_current(
        &self, state: &SimulationState, actor_id: &str, id: &str,
    ) -> Option<&RememberedPlace> {
        self.current_place(state, actor_id, self.choices.iter().find(|choice| choice.id == id)?)
    }

    pub(crate) fn walking_lead(
        &self, state: &SimulationState, actor: &str, id: &str,
    ) -> Option<crate::plans::review_timing::WalkLead> {
        let choice = self.choices.iter().find(|choice| choice.id == id)?;
        self.current_place(state, actor, choice)?;
        let seconds =
            match crate::plans::review_timing::trip(state, state.physical.entities.get(actor)?) {
                Some((goal, seconds)) if goal == &choice.place.point => seconds?,
                _ => choice.walk.as_ref()?.seconds?,
            };
        Some(crate::plans::review_timing::WalkLead::new(
            &choice.place.point,
            seconds,
        ))
    }

    fn current_place<'a>(
        &self, state: &SimulationState, actor_id: &str, choice: &'a PlaceChoice,
    ) -> Option<&'a RememberedPlace> {
        let current = match &choice.evidence {
            Some(evidence) => Self::evidence_current(state, actor_id, evidence),
            None => state.physical.entities.get(actor_id)
                .and_then(|entity| entity.actor.as_ref())
                .and_then(|actor| actor.agency.places.as_ref())
                .is_some_and(|seen| seen.contains(&choice.place)),
        };
        current.then_some(&choice.place)
    }

    pub(super) fn choices(read: Option<&Self>) -> impl ExactSizeIterator<Item = RuntimeNpcRememberedMove<'_>> {
        read.map_or(&[][..], |read| read.choices.as_slice())
            .iter()
            .map(PlaceChoice::projected)
    }

    /// A low-cost choice asks for one ordinary walk. Exclude only exact
    /// duplicates and the actor's current spot. This is a distance estimate,
    /// never a route search or a statement about unseen obstacles.
    pub(super) fn walks(read: Option<&Self>) -> impl Iterator<Item = (RuntimeNpcRememberedMove<'_>, f64)> {
        let choices = read.map_or(&[][..], |read| read.choices.as_slice());
        choices.iter().enumerate().filter_map(move |(index, choice)| {
            let walk = choice.walk.as_ref()?;
            if walk.at_destination || choices[..index].iter().any(|earlier| {
                    earlier.place.label == choice.place.label
                        && earlier.place.point == choice.place.point
                })
            {
                return None;
            }
            Some((choice.projected(), walk.distance))
        })
    }

    pub(super) fn request(&self, id: &str) -> Option<&JsText> {
        self.choices.iter().find(|choice| choice.id == id).map(|choice| &choice.request)
    }
}
