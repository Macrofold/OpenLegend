//! Saved continuation for an interruptible route that shares occupied ground.
//! Only the controlling walker sees its currently admitted leg.
use super::{Action, Entity, SurfacePoint};
use crate::geometry::passages::{MouthSide, PassageKey};
use crate::host::retained_size::{HeapBytes, heap_record};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct GroundWait {
    pub since: f64,
    pub conflict: GroundConflict,
    /// An accepted courtesy leg can itself reach a body before its goal.
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub leg_blocked: bool,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "crate::values::deserialize_present_option"
    )]
    pub courtesy: Option<Courtesy>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub(crate) enum GroundConflict {
    Leg { endpoint: SurfacePoint },
    Passage { key: PassageKey, side: MouthSide },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Courtesy {
    pub departure: SurfacePoint,
    pub holding: SurfacePoint,
    pub phase: CourtesyPhase,
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "crate::values::deserialize_present_option"
    )]
    pub counterpart: Option<RoutedWalker>,
    /// Forward rejoin point past a perceived stationary blocker on open ground.
    /// Mutually exclusive with `counterpart`; tried first once `holding` is reached.
    #[serde(
        default,
        skip_serializing_if = "Option::is_none",
        deserialize_with = "crate::values::deserialize_present_option"
    )]
    pub bypass_target: Option<SurfacePoint>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase", deny_unknown_fields)]
pub(crate) enum CourtesyPhase {
    Outward,
    Holding,
    Returning { target: SurfacePoint },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct RoutedWalker {
    pub entity_id: String,
    pub life: u64,
    pub action_id: String,
}

heap_record!(GroundWait { conflict, courtesy });
heap_record!(Courtesy {
    departure,
    holding,
    phase,
    counterpart,
    bypass_target
});
heap_record!(RoutedWalker {
    entity_id,
    action_id
});
impl HeapBytes for GroundConflict {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Leg { endpoint } => endpoint.heap_bytes(),
            Self::Passage { key, .. } => key.heap_bytes(),
        }
    }
}
impl HeapBytes for CourtesyPhase {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Returning { target } => target.heap_bytes(),
            _ => Some(0),
        }
    }
}

impl GroundWait {
    pub(crate) fn valid_for(
        &self,
        entity: &Entity,
        action: &Action,
        now: f64,
        map: &crate::geometry::GeometryMap,
        settings: &crate::install::SpatialSettings,
    ) -> bool {
        let valid_foot = |p: &SurfacePoint| map.supports_saved_foot(p, settings);
        action.can_wait_for_body(entity)
            && self.since.is_finite()
            && self.since >= 0.0
            && self.since <= now
            && match &self.conflict {
                GroundConflict::Leg { endpoint } => {
                    action.path.first() == Some(endpoint) && valid_foot(endpoint)
                }
                GroundConflict::Passage { key, .. } => key.valid(),
            }
            && (!self.leg_blocked || self.courtesy.is_some())
            && self.courtesy.as_ref().is_none_or(|leg| {
                valid_foot(&leg.departure)
                    && valid_foot(&leg.holding)
                    && leg.departure != leg.holding
                    && match &leg.phase {
                        CourtesyPhase::Returning { target } => valid_foot(target),
                        CourtesyPhase::Outward => {
                            leg.counterpart.is_some() || leg.bypass_target.is_some()
                        }
                        CourtesyPhase::Holding => true,
                    }
                    && leg.bypass_target.as_ref().is_none_or(|target| {
                        leg.counterpart.is_none()
                            && matches!(self.conflict, GroundConflict::Leg { .. })
                            && valid_foot(target)
                            && *target != leg.departure
                            && *target != leg.holding
                    })
                    && leg.counterpart.as_ref().is_none_or(|other| {
                        other.entity_id != entity.id
                            && crate::values::is_safe_record_id(&other.entity_id)
                            && crate::values::is_safe_record_id(&other.action_id)
                            && other.life <= crate::identity::MAX_SAFE_INTEGER
                    })
            })
    }
}

impl Action {
    pub(crate) fn can_wait_for_body(&self, entity: &Entity) -> bool {
        self.stage == "approaching"
            && self.has_ground_motion()
            && !self.path.is_empty()
            && self.navigation.is_none()
            && self.native_locomotion.is_none()
            && self.evasion.is_none()
            && self.strike_motion.is_none()
            && !entity
                .animal
                .as_ref()
                .and_then(|animal| animal.foraging.as_ref())
                .and_then(|foraging| foraging.work.as_ref())
                .is_some_and(|work| work.action_id == self.id)
            && !(self.kind == "move"
                && entity.threat.as_ref().is_some_and(|threat| {
                    threat.progress.mode != crate::native_controller::territorial::Mode::Idle
                }))
    }

    /// Finish a courtesy step before replacing the suspended route.
    pub(crate) fn route_review_due(&self) -> bool {
        self.review_route.is_some()
            && self.navigation.is_none()
            && self
                .ground_wait
                .as_ref()
                .is_none_or(|w| w.courtesy.is_none())
    }

    /// A parked foot has no arrival deadline. Other clocks and motion opportunities
    /// continue to reconsider it. Outbound and return legs have a real endpoint.
    pub(crate) fn ground_deadline_path(&self) -> &[SurfacePoint] {
        if self
            .ground_wait
            .as_ref()
            .is_some_and(|wait| wait.courtesy.is_none() || wait.leg_blocked)
        {
            &[]
        } else {
            self.ground_motion_path()
        }
    }

    pub(crate) fn ground_wait_since(&self) -> Option<f64> {
        self.ground_wait.as_ref().map(|wait| wait.since)
    }

    /// The solver retries an ordinary held route using its original next leg.
    /// The controller cannot preview that leg until Rust has admitted it.
    pub(crate) fn ground_motion_path(&self) -> &[SurfacePoint] {
        // During comparison the first candidate may be stored beside the
        // pending search. It has no authority until the shared leg is known.
        if self.navigation.is_some() || self.route_review_due() {
            return &[];
        }
        let Some(courtesy) = self
            .ground_wait
            .as_ref()
            .and_then(|wait| wait.courtesy.as_ref())
        else {
            return &self.path;
        };
        match &courtesy.phase {
            CourtesyPhase::Outward => std::slice::from_ref(&courtesy.holding),
            CourtesyPhase::Returning { target } => std::slice::from_ref(target),
            CourtesyPhase::Holding => &[],
        }
    }

    pub(crate) fn walk_playback(&self) -> (&[SurfacePoint], bool) {
        if self.route_review_due() {
            return (&[], false);
        }
        match self.ground_wait.as_deref() {
            None => (self.ground_motion_path(), false),
            Some(wait) if !wait.leg_blocked && wait.courtesy.is_some() => {
                let path = self.ground_motion_path();
                (path, !path.is_empty())
            }
            Some(_) => (&[], false),
        }
    }
}
