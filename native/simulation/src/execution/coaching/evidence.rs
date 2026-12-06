//! Feedback choices read only the chooser's own recorded practice or acquired
//! result. They carry the common release identity and a separate observer receipt.
use crate::experience::{ActorPrivacy, PersonalSourceKind};
use crate::simulation::SimulationState;
use crate::state::{Entity, ReleaseSupport};
use serde::Deserialize;

pub(super) fn release_evidence_current(
    privacy: &ActorPrivacy,
    release_id: &str,
    occurrence_id: &str,
) -> bool {
    !privacy.revoked(release_id) && !privacy.revoked(occurrence_id)
}

pub(crate) fn own_releases<'a>(
    state: &'a SimulationState,
    learner: &'a Entity,
    attribute: &str,
) -> impl Iterator<Item = (usize, &'a ReleaseSupport)> + use<'a> {
    let history = state.experience.actor(&learner.id);
    let progress = learner.actor.as_ref().and_then(|actor| actor.practice.as_ref())
        .and_then(|practice| practice.get(attribute));
    progress.into_iter().flat_map(|progress| progress.releases.iter().enumerate().rev())
        .filter(move |(_, release)| history.is_some_and(|history| {
            release_evidence_current(&history.privacy, &release.event_id, &release.occurrence_id)
        }))
}

pub(crate) fn own_practice<'a>(
    state: &'a SimulationState,
    learner: &'a Entity,
    attribute: &str,
    selected: Option<&str>,
) -> Option<&'a ReleaseSupport> {
    own_releases(state, learner, attribute).find_map(|(_, release)| {
        selected.is_none_or(|id| id == release.event_id).then_some(release)
    })
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Details<'a> {
    observed_shot_event_id: &'a str,
    observed_shot_occurrence_id: &'a str,
    practice_attribute_id: &'a str,
    practice_learner_id: &'a str,
    practice_learner_life: f64,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Receipt<'a> {
    #[serde(borrow)]
    event_data: Details<'a>,
}

pub(crate) struct WitnessedPractice<'a> {
    pub release_id: &'a str,
    pub occurrence_id: &'a str,
    pub result_id: &'a str,
    pub learner_id: &'a str,
    pub learner_life: f64,
    pub attribute_id: &'a str,
}

impl WitnessedPractice<'_> {
    pub(crate) fn matches(&self, learner: &Entity, attribute: &str) -> bool {
        self.attribute_id == attribute && self.learner_id == learner.id
            && learner.physical_life().is_some_and(|life| self.learner_life == life as f64)
    }
}

/// Iterate this actor's actual, unrevised result receipts newest first.
pub(crate) fn witnessed_practice<'a>(
    state: &'a SimulationState, coach: &str,
) -> impl Iterator<Item = WitnessedPractice<'a>> + use<'a> {
    state.experience.actor(coach).into_iter().flat_map(|history| {
        history.collection(PersonalSourceKind::Awareness).ok().into_iter()
            .flat_map(|owner| owner.records().rev())
            .filter_map(move |record| {
                let header = record.header();
                if header.event_type.as_deref() != Some("coaching-observed")
                    || history.privacy.revoked(&header.reference.id)
                {
                    return None;
                }
                let receipt: Receipt<'_> = serde_json::from_str(record.payload()).ok()?;
                let result = receipt.event_data;
                if !release_evidence_current(
                    &history.privacy,
                    result.observed_shot_event_id,
                    result.observed_shot_occurrence_id,
                ) {
                    return None;
                }
                Some(WitnessedPractice {
                    release_id: result.observed_shot_event_id,
                    occurrence_id: result.observed_shot_occurrence_id,
                    result_id: &header.reference.id,
                    learner_id: result.practice_learner_id,
                    learner_life: result.practice_learner_life,
                    attribute_id: result.practice_attribute_id,
                })
            })
    })
}

/// Read only this coach's exact result and the matching learner life.
pub(crate) fn observed_practice<'a>(
    state: &'a SimulationState,
    coach: &str,
    learner: &Entity,
    attribute: &str,
    selected: Option<&str>,
) -> Option<WitnessedPractice<'a>> {
    witnessed_practice(state, coach).find(|result| {
        result.matches(learner, attribute) && selected.is_none_or(|id| id == result.release_id)
    })
}
