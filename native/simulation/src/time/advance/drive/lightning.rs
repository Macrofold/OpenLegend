//! Weather that happens at one moment of a slice: a lightning strike, the start of a
//! strike's warning, and a change in how far everyone sees.
//!
//! A moment belongs to the slice that holds it after its start and up to its end. The clock
//! and everything done here are one candidate, so a strike happens exactly once. A save made
//! at its very moment already contains it, and the next slice starts after it. An abandoned
//! candidate undoes both together. Nothing about a strike is ever saved as pending.
//!
//! The struck tree is map scenery, not an entity that a witness could be shown. Witnesses are
//! therefore the people with a clear view of a point on it, named in the event.
//!
//! A moment costs one search for nearby bodies, one question about sight and one roof
//! measurement for each body in reach. A slice without one costs a single deadline read.
use super::*;
use crate::body::{BodyAnswer, BodyStep, HealthChangeCursor};
use crate::climate::{Climate, FlashPlace, StrikeRules};
use crate::conditions::can_notice_internal_change;
use crate::events::{
    AudienceSelection, CompletedOccurrence, EmissionText, EventEmissionIntent, EventScope,
};
use crate::execution::{PendingStatusEnd, StatusEnd};
use crate::reception::{SenseDefinition, point_sight_ray, sight_share};
use crate::simulation::SimulationState;
use crate::state::{Entity, Point};
use crate::work::WorkMeters;

const STRUCK: &str = "lightning-struck";
const WARNING: &str = "lightning-warning";
const HURT: &str = "lightning-hurt";
/// The reason worlds name for a status that any injury ends.
const INJURY: &str = "injury";

/// One moment of a flash that reaches the world.
struct Moment {
    at: f64,
    /// Where the struck tree meets the ground, and its height.
    foot: Point,
    height: f64,
    strikes: bool,
}

enum Stage {
    /// Take up the next moment.
    Next,
    /// Learn who had a clear view of the struck tree.
    Watched {
        views: GeometryQueries,
        watchers: Vec<String>,
    },
    /// Warn the next person in reach.
    Warn,
    /// Find the next body to be hurt.
    Harm,
    /// End what an injury ends, sleep above all, so a sleeper learns what happened to them.
    Rouse {
        id: String,
        loss: f64,
        statuses: std::vec::IntoIter<String>,
        pending: Option<PendingStatusEnd>,
    },
    /// This body has been seen to be thrown back; now take the health.
    Hurt {
        id: String,
        loss: f64,
    },
    Wound(HealthChangeCursor),
}

pub(in super::super) struct Lightning {
    moments: std::vec::IntoIter<Moment>,
    foot: Point,
    /// Bodies around the foot that are still to be warned or hurt.
    near: std::vec::IntoIter<EntityHandle>,
    stage: Stage,
    reservation: ByteReservation,
}

enum LightningStep {
    Geometry,
    Event(StagedOccurrence),
    Done,
}

impl AdvanceCursor {
    /// Settle what the weather did during this slice, once bodies and projectiles have settled
    /// and before anyone looks around. `None` when there is nothing left to wait for.
    pub(super) fn settle_weather(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: Option<AdvanceAnswer>,
        budget: &ByteBudget,
    ) -> Result<Option<Progress>, AdvanceError> {
        let geometry = match answer {
            Some(AdvanceAnswer::Geometry(value)) => Some(value),
            None => None,
            _ => return Err(invalid().into()),
        };
        let (from, now) = (self.slice_from, core.state.physical.header.sim_time);
        if self.lightning.is_none() {
            if core.state.weather_deadline(from) > now {
                self.phase = Phase::SenseEnd;
                return Ok(None);
            }
            if let Some(lightning) = Lightning::due(core, from, now, budget)? {
                // Rates still owed change health, so they come first. This phase then restarts.
                if self.pending_flush(core, Phase::Weather, budget)? {
                    return Ok(None);
                }
                self.lightning = Some(lightning);
            }
        }
        let binding = self.binding(core)?;
        if let Some(lightning) = &mut self.lightning {
            let told = self.weather_event.take();
            match lightning.step(core, binding, geometry, told, budget)? {
                LightningStep::Geometry => return Ok(Some(Progress::Geometry)),
                LightningStep::Event(staged) => {
                    core.sync_sensory_changes()?;
                    self.stage_event(core, staged, EventDestination::Weather, budget)?;
                    return Ok(Some(Progress::Event));
                }
                LightningStep::Done => {
                    self.lightning = None;
                    core.sync_sensory_changes()?;
                }
            }
        }
        // How far eyes reach follows the same grid as the other effects of weather.
        let installed = &core.state.installed;
        if sight_share(installed, from) != sight_share(installed, now) {
            core.journal
                .sensory
                .look_again(&mut core.state.reception, now)?;
        }
        self.phase = Phase::SenseEnd;
        Ok(None)
    }
}

impl Lightning {
    /// Every strike and every start of a warning with `from < at <= to`, in order.
    fn due(
        core: &CoreMutation<'_>,
        from: f64,
        to: f64,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, ExecutionError> {
        let Some(climate) = core.state.climate() else {
            return Ok(None);
        };
        let warning = climate.lightning.warning_seconds;
        let mut moments = Vec::new();
        for flash in climate.strikes(from, to + warning, &core.state.installed.geometry) {
            let FlashPlace::Strike { position, height } = flash.place else {
                continue;
            };
            for (at, strikes) in [(flash.at - warning, false), (flash.at, true)] {
                if from < at && at <= to {
                    moments.push(Moment {
                        at,
                        foot: position,
                        height,
                        strikes,
                    });
                }
            }
        }
        moments.sort_by(|a, b| a.at.total_cmp(&b.at));
        let Some(first) = moments.first() else {
            return Ok(None);
        };
        Ok(Some(Self {
            foot: first.foot,
            near: Vec::new().into_iter(),
            stage: Stage::Next,
            reservation: budget
                .reserve(size_of::<Self>() + moments.capacity() * size_of::<Moment>())?,
            moments: moments.into_iter(),
        }))
    }

    pub(in super::super) fn question(&self) -> Option<&GeometryQueries> {
        match &self.stage {
            Stage::Watched { views, .. } => Some(views),
            _ => None,
        }
    }

    /// `told` is the finished account of the last event this returned.
    fn step(
        &mut self,
        core: &mut CoreMutation<'_>,
        binding: GeometryBinding,
        mut geometry: Option<GeometryAnswers>,
        told: Option<CompletedOccurrence>,
        budget: &ByteBudget,
    ) -> Result<LightningStep, AdvanceError> {
        let installed = core.state.installed.clone();
        let climate = installed.retained.climate.as_ref().ok_or_else(invalid)?;
        let strike = &climate.lightning.strike;
        let mut told = told.map(BodyAnswer::Occurrence);
        loop {
            match std::mem::replace(&mut self.stage, Stage::Next) {
                Stage::Next => {
                    let Some(moment) = self.moments.next() else {
                        return Ok(LightningStep::Done);
                    };
                    self.foot = moment.foot;
                    self.gather(core, strike.reach_metres)?;
                    if !moment.strikes {
                        self.stage = Stage::Warn;
                        continue;
                    }
                    self.stage = self.watch(core, &moment, binding)?;
                    if self.question().is_some() {
                        return Ok(LightningStep::Geometry);
                    }
                }
                Stage::Watched {
                    views,
                    mut watchers,
                } => {
                    let answer = geometry.take().ok_or_else(invalid)?;
                    views.validate_answers(&answer).map_err(|_| invalid())?;
                    let mut clear = answer.sight.iter();
                    watchers.retain(|_| clear.next() == Some(&true));
                    self.stage = Stage::Harm;
                    if watchers.is_empty() {
                        continue;
                    }
                    let _text = budget.reserve(strike.struck.len() + STRUCK.len())?;
                    let staged = core.stage_event(EventEmissionIntent {
                        event_type: STRUCK.into(),
                        text: EmissionText::Literal(strike.struck.as_str().into()),
                        audience: AudienceSelection::Explicit(watchers),
                        source_id: None,
                        target_id: None,
                        data: None,
                        scope: EventScope::External,
                        origin: Some(self.foot),
                        exposure: None,
                    })?;
                    return Ok(LightningStep::Event(staged));
                }
                Stage::Warn => {
                    let Some(handle) = self.near.next() else {
                        continue;
                    };
                    self.stage = Stage::Warn;
                    if let Some(staged) = self.warn(core, climate, handle, budget)? {
                        return Ok(LightningStep::Event(staged));
                    }
                }
                Stage::Harm => {
                    let Some(handle) = self.near.next() else {
                        continue;
                    };
                    self.stage = Stage::Harm;
                    let Some((id, loss)) = self.loss(core, climate, handle, budget)? else {
                        continue;
                    };
                    self.stage = Stage::Rouse {
                        statuses: core.interrupt_status_ids(&id, INJURY)?.into_iter(),
                        id,
                        loss,
                        pending: None,
                    };
                }
                Stage::Rouse {
                    id,
                    loss,
                    mut statuses,
                    pending,
                } => {
                    let ended = if let Some(pending) = pending {
                        let prepared = prepare_activity_result(core, pending.personal(), budget)?;
                        let acquired = acquire_activity_result(core, prepared, &installed.schema)?;
                        Some(pending.resume(core, &acquired)?)
                    } else if let Some(status) = statuses.next() {
                        Some(core.deactivate_status(&id, &status, INJURY)?)
                    } else {
                        None
                    };
                    if let Some(ended) = ended {
                        let (pending, event) = match ended {
                            StatusEnd::Unchanged | StatusEnd::Complete => (None, None),
                            StatusEnd::Personal(pending) => (Some(pending), None),
                            StatusEnd::Occurrence(event) => (None, Some(event)),
                        };
                        self.stage = Stage::Rouse {
                            id,
                            loss,
                            statuses,
                            pending,
                        };
                        if let Some(event) = event {
                            return Ok(LightningStep::Event(event));
                        }
                        continue;
                    }
                    let body = core.state.physical.entities.get(&id).ok_or_else(invalid)?;
                    let _text = budget.reserve(
                        crate::body::narration_bound(&strike.hurt, body)
                            .and_then(|bytes| bytes.checked_add(HURT.len() + 2 * id.len()))
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    let text = crate::body::narration(&strike.hurt, body);
                    let staged = core.stage_event(EventEmissionIntent {
                        event_type: HURT.into(),
                        text: EmissionText::Narration(text),
                        audience: AudienceSelection::Physical,
                        source_id: Some(id.clone()),
                        target_id: None,
                        data: None,
                        scope: EventScope::External,
                        origin: None,
                        exposure: None,
                    })?;
                    self.stage = Stage::Hurt { id, loss };
                    return Ok(LightningStep::Event(staged));
                }
                Stage::Hurt { id, loss } => {
                    told = None;
                    self.stage = Stage::Wound(HealthChangeCursor::new(
                        core, &id, -loss, HURT, None, None, budget,
                    )?);
                }
                Stage::Wound(mut wound) => {
                    let staged = match wound.step(core, told.take())? {
                        BodyStep::Occurrence(staged) => Some(staged),
                        BodyStep::Personal(pending) => {
                            let prepared = prepare_activity_result(core, pending, budget)?;
                            told = Some(BodyAnswer::Personal(acquire_activity_result(
                                core,
                                prepared,
                                &installed.schema,
                            )?));
                            None
                        }
                        BodyStep::Complete => {
                            self.stage = Stage::Harm;
                            continue;
                        }
                    };
                    self.stage = Stage::Wound(wound);
                    if let Some(staged) = staged {
                        return Ok(LightningStep::Event(staged));
                    }
                }
            }
        }
    }

    /// Find the living bodies around the foot, before anything here can move or change them.
    fn gather(&mut self, core: &mut CoreMutation<'_>, reach: f64) -> Result<(), ExecutionError> {
        let physical = &core.state.physical;
        let (count, _) = physical.bodies.candidate_capacity(self.foot, reach);
        let rows = count
            .checked_mul(2 * size_of::<(&str, EntityHandle)>() + size_of::<EntityHandle>())
            .and_then(|bytes| bytes.checked_add(self.reservation.bytes()))
            .ok_or(ExecutionError::Capacity)?;
        self.reservation.resize(rows)?;
        self.near = physical
            .bodies
            .candidates_metered(self.foot, reach, &mut core.journal.meters)?
            .into_iter()
            .map(|(_, handle)| handle)
            .collect::<Vec<_>>()
            .into_iter();
        Ok(())
    }

    /// Ask one question for everyone who could remember seeing the strike. The point is half
    /// way up the tree: over low walls, yet in view for someone standing beside it in fog.
    fn watch(
        &mut self,
        core: &mut CoreMutation<'_>,
        moment: &Moment,
        binding: GeometryBinding,
    ) -> Result<Stage, ExecutionError> {
        let installed = &core.state.installed;
        let physical = &core.state.physical;
        let at = Point {
            y: moment.foot.y + 0.5 * moment.height,
            ..moment.foot
        };
        let farthest = installed
            .senses
            .values()
            .filter_map(|sense| match sense.value() {
                SenseDefinition::VisionGeometry { radius, .. } => Some(*radius),
                _ => None,
            })
            .fold(0.0_f64, f64::max);
        let (count, names) = physical.bodies.candidate_capacity(at, farthest);
        let rows = count
            .checked_mul(
                2 * size_of::<(&str, EntityHandle)>()
                    + 2 * size_of::<crate::geometry::SightRay>()
                    + 2 * size_of::<String>(),
            )
            .and_then(|bytes| bytes.checked_add(names))
            .and_then(|bytes| bytes.checked_add(self.reservation.bytes()))
            .ok_or(ExecutionError::Capacity)?;
        self.reservation.resize(rows)?;
        let mut views = GeometryQueries::new(binding);
        let mut watchers = Vec::new();
        for (id, handle) in
            physical
                .bodies
                .candidates_metered(at, farthest, &mut core.journal.meters)?
        {
            let Some(person) = physical.entities.resolve(handle).filter(|person| {
                person.has_memory() && person.actor.as_ref().is_some_and(|actor| actor.alive)
            }) else {
                continue;
            };
            if let Some(ray) = point_sight_ray(installed, person, at, physical.header.sim_time)
                .map_err(crate::native_controller::sensor_error)?
            {
                views.sight.push(ray);
                watchers.push(id.to_owned());
            }
        }
        Ok(if watchers.is_empty() {
            Stage::Harm
        } else {
            Stage::Watched { views, watchers }
        })
    }

    /// Level metres from the foot, for a body on or near its ground.
    fn metres_to(&self, body: &Entity, reach: f64) -> Option<f64> {
        let place = body.world_position()?;
        let metres = (place.x - self.foot.x).hypot(place.z - self.foot.z);
        (metres < reach && (place.y - self.foot.y).abs() <= reach).then_some(metres)
    }

    /// Tell one person that they stand where lightning is about to strike. It is their own
    /// feeling, so nobody else learns of it and it gives an NPC a reason to choose to move.
    fn warn(
        &self,
        core: &mut CoreMutation<'_>,
        climate: &Climate,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<Option<StagedOccurrence>, ExecutionError> {
        let strike = &climate.lightning.strike;
        let Some(person) = core.state.physical.entities.resolve(handle) else {
            return Ok(None);
        };
        let Some(place) = person.world_position() else {
            return Ok(None);
        };
        // Someone asleep or unconscious cannot act on it, and an animal cannot be told.
        // Someone the roof protects is safest where they are.
        if !person.actively_participates()
            || !person.has_memory()
            || self.metres_to(person, strike.reach_metres).is_none()
            || !can_notice_internal_change(&core.state.installed, person)?
            || safe_under_roof(
                core.state,
                strike,
                person,
                place,
                budget,
                &mut core.journal.meters,
            )?
        {
            return Ok(None);
        }
        let _text = budget.reserve(
            crate::status::own_template_bound(&strike.warning, person)
                .map_err(ExecutionError::from)?
                .checked_add(WARNING.len() + 2 * person.id.len())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let id = person.id.clone();
        let text = crate::status::own_text(&strike.warning, person);
        core.stage_event(EventEmissionIntent {
            event_type: WARNING.into(),
            text: EmissionText::Literal(text),
            audience: AudienceSelection::Explicit(vec![id.clone()]),
            source_id: Some(id),
            target_id: None,
            data: None,
            scope: EventScope::Private,
            origin: None,
            exposure: None,
        })
        .map(Some)
    }

    /// The health one body loses, if any. A person or animal always keeps the authored share.
    fn loss(
        &self,
        core: &mut CoreMutation<'_>,
        climate: &Climate,
        handle: EntityHandle,
        budget: &ByteBudget,
    ) -> Result<Option<(String, f64)>, ExecutionError> {
        let strike = &climate.lightning.strike;
        let Some(entity) = core
            .state
            .physical
            .entities
            .resolve(handle)
            .filter(|entity| entity.actively_participates())
        else {
            return Ok(None);
        };
        let (Some(actor), Some(metres), Some(place)) = (
            entity.actor.as_ref().filter(|actor| actor.alive),
            self.metres_to(entity, strike.reach_metres),
            entity.world_position(),
        ) else {
            return Ok(None);
        };
        let Some(body) = actor.body.as_ref() else {
            return Ok(None);
        };
        // Whole points: a world that rounds health can then never round below the share kept.
        let loss = (climate.strike_harm(metres) * body.max_health)
            .min(actor.health - strike.leaves_health * body.max_health)
            .floor();
        if loss < 1.0 {
            return Ok(None);
        }
        let safe = safe_under_roof(
            core.state,
            strike,
            entity,
            place,
            budget,
            &mut core.journal.meters,
        )?;
        Ok((!safe).then(|| (entity.id.clone(), loss)))
    }
}

fn safe_under_roof(
    state: &SimulationState,
    strike: &StrikeRules,
    body: &Entity,
    place: Point,
    budget: &ByteBudget,
    meters: &mut WorkMeters,
) -> Result<bool, ExecutionError> {
    let radius = body.ordinary_body_profile().radius;
    Ok(state.roof_over(place, radius, budget, Some(meters))? >= strike.safe_under_roof)
}
