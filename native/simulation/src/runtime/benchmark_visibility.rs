//! Fixed visibility for the managed movement benchmark only. Each disposable
//! world runs in its own process. Neither this roster nor sampled poses enter
//! character knowledge, action authority or saves.

use super::{ByteBudget, ByteReservation, RuntimeError, failure};
use crate::simulation::Simulation;
use crate::state::{Entity, EntityHandle, Point};
use serde::Deserialize;
use std::sync::OnceLock;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Member {
    actor_id: String,
    account_id: Option<String>,
}

enum Mode {
    Normal,
    Off,
    Fixed(usize),
}

struct Fixture {
    mode: Mode,
    roster: [Member; 25],
}

static FIXTURE: OnceLock<Fixture> = OnceLock::new();

/// Bind the campaign's ordered actors once, before opening the listener.
/// A solo run uses non-player stand-ins for the other 24 slots.
pub fn install(mode: &str, roster: [Member; 25]) -> Result<(), &'static str> {
    let mode = match mode {
        "normal" => Mode::Normal,
        "off" => Mode::Off,
        "0" => Mode::Fixed(0),
        "4" => Mode::Fixed(4),
        "24" => Mode::Fixed(24),
        _ => return Err("Unknown benchmark visibility"),
    };
    let solo = roster[1].account_id.is_none();
    for (i, member) in roster.iter().enumerate() {
        if member.account_id.is_none() != (solo && i > 0)
            || roster[..i].iter().any(|prior| {
                prior.actor_id == member.actor_id
                    || (member.account_id.is_some() && prior.account_id == member.account_id)
            })
        {
            return Err("Invalid visibility benchmark roster");
        }
    }
    FIXTURE
        .set(Fixture { mode, roster })
        .map_err(|_| "Benchmark already configured")
}

pub(crate) fn suppressed() -> bool {
    FIXTURE
        .get()
        .is_some_and(|f| !matches!(f.mode, Mode::Normal))
}

impl Member {
    fn kind(&self, sim: &Simulation, body: &Entity) -> Option<&'static str> {
        if body.id != self.actor_id || !body.actively_participates() || !body.actor.as_ref()?.alive
        {
            return None;
        }
        match (body.kind.as_str(), &self.account_id) {
            ("player", Some(account)) if sim.require_player_owner(account, &body.id).is_ok() => {
                Some("player")
            }
            ("animal", None) => Some("animal"),
            ("npc", None) => Some("npc"),
            _ => None,
        }
    }
}

pub struct Pose {
    pub slot: usize,
    pub kind: &'static str,
    pub position: Point,
    pub heading: f64,
    pub radius: f64,
    pub height: f64,
    pub moving: bool,
    member: &'static Member,
    handle: EntityHandle,
    life: u64,
}

pub struct Frame {
    pub poses: Vec<Pose>,
    _custody: ByteReservation,
}

impl Frame {
    /// Read at most 24 exact fixture members from this accepted cut. The
    /// player read owns this frame and releases it after final disclosure.
    pub(super) fn capture(
        sim: &Simulation,
        actor: &str,
        account: &str,
        budget: &ByteBudget,
    ) -> Result<Option<Self>, RuntimeError> {
        let Some(fixture) = FIXTURE.get() else {
            return Ok(None);
        };
        let width = match fixture.mode {
            Mode::Normal => return Ok(None),
            Mode::Off => {
                return Ok(Some(Self {
                    poses: Vec::new(),
                    _custody: budget.reserve(0)?,
                }));
            }
            Mode::Fixed(width) => width,
        };
        let observer = fixture
            .roster
            .iter()
            .position(|m| m.actor_id == actor && m.account_id.as_deref() == Some(account))
            .ok_or_else(|| failure("Unexpected benchmark observer"))?;
        let first = observer / (width + 1) * (width + 1);
        let custody = budget.reserve(width * size_of::<Pose>())?;
        let mut poses = Vec::with_capacity(width);
        let entities = &sim.state.physical.entities;
        let unavailable = || failure("Missing or ineligible benchmark peer");
        for index in first..=first + width {
            if index == observer {
                continue;
            }
            let member = &fixture.roster[index];
            let handle = entities.handle(&member.actor_id).ok_or_else(unavailable)?;
            let body = entities.resolve(handle).ok_or_else(unavailable)?;
            let kind = member.kind(sim, body).ok_or_else(unavailable)?;
            let profile = body.body_profile();
            poses.push(Pose {
                slot: index + 1,
                kind,
                handle,
                member,
                life: body.physical_life().ok_or_else(unavailable)?,
                position: body.world_position().ok_or_else(unavailable)?,
                heading: body.spatial.heading,
                radius: profile.radius,
                height: profile.height,
                moving: body
                    .actor
                    .as_ref()
                    .and_then(|a| a.action.as_ref())
                    .is_some_and(|a| a.kind == "move"),
            });
        }
        Ok(Some(Self {
            poses,
            _custody: custody,
        }))
    }

    pub(super) fn current(&self, sim: &Simulation) -> bool {
        self.poses.iter().all(|pose| {
            sim.state
                .physical
                .entities
                .resolve(pose.handle)
                .is_some_and(|body| {
                    body.physical_life() == Some(pose.life)
                        && pose.member.kind(sim, body) == Some(pose.kind)
                })
        })
    }
}
