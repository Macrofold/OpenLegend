//! Both ordinary action menus read the actor's practice and sole current lesson
//! through the same read lease and the same visible target.
use super::*;
use crate::commands::CoachingOperation as Op;
use crate::text::{JsText, TextRef, substitute_fields, substituted_fields_bound};
pub struct RuntimeCoachingOffer<'a> {
    pub operation: Op,
    pub attribute: &'a str,
    pub episode: Option<&'a str>,
    pub attempt: Option<&'a str>,
    pub label: JsText,
    pub description: JsText,
    pub evidence: Option<JsText>,
    pub paused: bool,
    _storage: ByteReservation,
}
pub(super) fn visit(
    state: &crate::simulation::SimulationState,
    source: &crate::state::Entity,
    target: &crate::state::Entity,
    name: &JsText,
    budget: &ByteBudget,
    mut emit: impl FnMut(RuntimeCoachingOffer<'_>) -> Result<(), RuntimeError>,
) -> Result<(), RuntimeError> {
    let Some(actor) = source
        .actor
        .as_ref()
        .filter(|_| source.id != target.id && target.actor.is_some())
    else {
        return Ok(());
    };
    let Some(skills) = actor.practice.as_ref() else {
        return Ok(());
    };
    let lesson = actor
        .coaching_episode_id
        .as_ref()
        .and_then(|k| state.physical.coaching.records.get(k));
    if lesson.is_some_and(|e| e.settlement.is_some() || e.partner(&source.id) != Some(&target.id)) {
        return Ok(());
    }
    for attribute in skills.keys() {
        let Some(def) = state
            .installed
            .attributes
            .get(attribute)
            .filter(|d| lesson.is_none_or(|e| e.pin == *d.pin()))
        else {
            continue;
        };
        let Some(profile) = def.value().practice.as_ref() else {
            continue;
        };
        let Some(coaching) = profile.coaching.as_ref() else { continue; };
        // An active participant can still end a lesson. A new request uses the
        // same installed body and communication requirements as the command.
        if lesson.is_none() && !state.coaching_choice_available(source, target, coaching).map_err(failure)? {
            continue;
        }
        let p = &coaching.presentation;
        let _fields = budget.reserve(
            def.value()
                .name
                .len()
                .checked_mul(3)
                .and_then(|n| n.checked_add(64))
                .ok_or(CapacityError)?,
        )?;
        let seconds = coaching.feedback_seconds.to_string();
        let skill = def.value().name.to_lowercase();
        let fields = [
            ("target", TextRef::from(name)),
            ("skill", TextRef::from(skill.as_str())),
            ("scope", TextRef::from(profile.scope.as_str())),
            ("feedbackSeconds", TextRef::from(seconds.as_str())),
            ("guidance", TextRef::from(profile.guidance.as_str())),
        ];
        let mut offer =
            |operation: Op, attempt, detail: Option<(usize, &str)>, label: &str, description: &str| -> Result<(), RuntimeError> {
                let number = detail.map(|(number, _)| number.to_string());
                let evidence = detail.zip(number.as_deref()).map(|((_, detail), number)| [
                    ("number", TextRef::from(number)),
                    ("description", TextRef::from(detail)),
                ]);
                let bytes = substituted_fields_bound(label, &fields)
                    .and_then(|n| n.checked_add(substituted_fields_bound(description, &fields)?))
                    .and_then(|n| n.checked_add(evidence.as_ref().map_or(Some(0), |evidence| {
                        substituted_fields_bound(&profile.presentation.evidence_item, evidence)
                    })?)).ok_or(CapacityError)?;
                let storage = budget.reserve(bytes)?;
                emit(RuntimeCoachingOffer {
                    operation,
                    attribute,
                    episode: lesson.map(|e| e.id.as_str()),
                    attempt,
                    label: substitute_fields(label, &fields),
                    description: substitute_fields(description, &fields),
                    evidence: evidence.as_ref().map(|fields| substitute_fields(&profile.presentation.evidence_item, fields)),
                    paused: state.physical.header.paused && !operation.ends(),
                    _storage: storage,
                })
            };
        if lesson.is_some() {
            offer(Op::Withdraw, None, None, &p.withdraw_label, &p.withdraw_description)?;
            continue;
        }
        for (index, release) in crate::execution::own_releases(state, source, attribute) {
            offer(Op::Receive, Some(&release.event_id), Some((index + 1, &profile.presentation.evidence_fallback)),
                &p.receive_label, &p.feedback_description)?;
        }
        if skills.get(attribute).is_some_and(|progress| progress.rank(profile) == 1) {
            for (index, proof) in crate::execution::witnessed_practice(state, &source.id)
                .filter(|proof| proof.matches(target, attribute))
                .take(usize::try_from(profile.independent_releases).map_err(|_| CapacityError)?)
                .enumerate()
            {
                offer(Op::Give, Some(proof.release_id), Some((index + 1, &p.observed_event)),
                    &p.give_label, &p.feedback_description)?;
            }
        }
    }
    Ok(())
}
impl RuntimeContactMenu<'_> {
    pub fn visit_coaching(
        &self,
        budget: &ByteBudget,
        emit: impl FnMut(RuntimeCoachingOffer<'_>) -> Result<(), RuntimeError>,
    ) -> Result<(), RuntimeError> {
        visit(
            self.state,
            self.source,
            self.target,
            self.name,
            budget,
            emit,
        )
    }
}

impl NativeWorldSession {
    /// Read only the bound actor's own active lesson, even when the other person
    /// has left view. The command uses the returned ID internally and consumes its reservation.
    pub fn coaching_remedy_target(
        &self,
        account: &str,
        actor: &str,
        episode: &str,
        attribute: &str,
    ) -> Result<Option<(String, u64, ByteReservation)>, RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_read(account, actor)
            .map_err(failure)?;
        let world = &simulation.state.physical;
        let lesson = world
            .entities
            .get(actor)
            .and_then(|e| e.actor.as_ref()?.coaching_episode_id.as_ref())
            .filter(|id| id.as_str() == episode)
            .and_then(|id| world.coaching.records.get(id))
            .filter(|l| l.pin.id == attribute && l.settlement.is_none());
        let Some(partner) = lesson
            .and_then(|l| l.partner(actor))
            .and_then(|id| world.entities.get(id))
        else {
            return Ok(None);
        };
        let Some(life) = partner.physical_life() else {
            return Ok(None);
        };
        let storage = self.budget.reserve(partner.id.len())?;
        Ok(Some((partner.id.clone(), life, storage)))
    }
}
