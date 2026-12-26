//! Typed, read-only inputs for the application projection of one permitted
//! player cut. Raw source IDs here are for scoped reference construction,
//! never wire IDs. The owning read remains required for final disclosure.

use super::{
    CapturedActorPerception, ContextActionWitness, OwnActorProduct, OwnPlayerView,
    OwnReferenceAttribution,
};
use crate::{
    execution::ExecutionError,
    host::retained_size::HeapBytes,
    reception::{AttributeView, CapturedCurrentFacet, ObserverSubject, SensoryFacet},
    state::{ActorAgency, BodyProfile, CharacterTrait, LivingBody, Named, Participation, Point, SurfacePoint},
    text::{JsText, TextRef},
    worlds::base_observed::{ObservedActionAnimation, StatusEffectProjection},
};
use serde::Serialize;
use std::sync::Arc;

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerIdentityFacts<'a> {
    pub id: &'a str,
    pub name: &'a JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub name_form: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub indefinite_article: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub appearance: Option<&'a JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub species: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub traits: Option<&'a [CharacterTrait]>,
}

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerActionFacts<'a> {
    pub id: &'a str,
    #[serde(rename = "type")]
    pub kind: &'a str,
    pub stage: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub target_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub definition_id: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub attribute_id: Option<&'a str>,
    pub total_seconds: f64,
    pub remaining_seconds: f64,
    pub preparing_navigation: bool,
    #[serde(skip)]
    pub(crate) route_decision: Option<(u64, crate::state::RouteAdvice)>,
    #[serde(skip)]
    pub waiting_for_feedback: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub ranged_ready: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub guard_label: Option<&'a str>,
    #[serde(skip)]
    pub fall_strip: Option<crate::FallStripView>,
    #[serde(skip)]
    pub execution: Option<crate::attack_execution::AttackExecutionView<'a>>,
    #[serde(skip)]
    pub spread: Option<crate::AimSpread>,
}

/// Self-only facts loaned inside the accepted-read lane. Detached application
/// products must reserve the bytes they retain. No NPC mind fields are exposed.
/// The equipped item and first compatible available lot in this capture.
#[derive(Clone, Copy)]
pub struct PlayerRangedSource<'a> {
    pub weapon: &'a str,
    pub ammunition: Option<&'a str>,
    pub label: &'a JsText,
    pub point_fire: bool,
    pub free_aim_range: Option<f64>,
    pub target_rule: &'static str,
    pub profile: Option<&'a crate::attack_execution::TimedReleaseProfile>,
    pub spread: Option<crate::AimSpread>,
}

#[derive(Clone, Copy)]
pub struct PlayerMeleeSource<'a> {
    pub item: &'a str,
    pub definition: &'a str,
    pub label: &'a JsText,
    pub point_strike: bool,
    pub profile: Option<&'a crate::attack_execution::TimedReleaseProfile>,
}

pub struct PlayerWalkFacts<'a> {
    pub action_id: &'a str,
    pub speed: f64,
    pub path: &'a [SurfacePoint],
    pub anchored: bool,
    pub hold: Option<&'static str>,
    pub revision: u64,
    pub seconds: Option<f64>,
    pub exposure_seconds: Option<f64>,
    pub exposure_label: Option<&'a str>,
    pub can_compare: bool,
    pub required: bool,
    pub avoid: bool,
    pub uncertain: bool,
}

pub struct PlayerSelfFacts<'a> {
    pub world_id: &'a str,
    pub actor_id: &'a str,
    pub generation: &'a str,
    pub accepted_cut: u64,
    pub at: f64,
    pub sequence: u64,
    pub identity: PlayerIdentityFacts<'a>,
    pub observer_name: TextRef<'a>,
    pub observer_name_form: Option<&'a str>,
    pub observer_indefinite_article: Option<&'a str>,
    pub reference_attribution: PlayerSelfAttribution<'a>,
    pub physical_life: Option<u64>,
    pub alive: bool,
    pub incapacitated: bool,
    pub position: Point,
    pub heading: f64,
    pub support_surface_id: Option<&'a str>,
    pub body_profile: &'a BodyProfile,
    pub attributes: &'a [AttributeView],
    pub status_effects: &'a [StatusEffectProjection],
    pub action_status_labels: &'a [&'a str],
    pub action: Option<PlayerActionFacts<'a>>,
    pub speech: bool,
    pub speech_blocked: bool,
    pub actions_blocked: bool,
    pub can_steer: bool,
    pub seed: u64,
    pub module_revision: u64,
    pub spatial_revision: u64,
    pub body: Option<&'a LivingBody>,
    pub inventory_revision: u64,
    pub inventory: &'a [crate::install::OwnedItem<'a>],
    pub held_stock: &'a [(&'a str, f64)],
    pub craft_stock: &'a indexmap::IndexMap<&'a str, super::CraftStock>,
    pub stations: &'a [&'a str],
    pub equipped: &'a [crate::install::OwnedItem<'a>],
    pub equipped_target: Option<crate::install::OwnedItem<'a>>,
    pub ranged_source: Option<PlayerRangedSource<'a>>,
    pub melee_source: Option<PlayerMeleeSource<'a>>,
    pub knowledge_revision: u64,
    pub agency: &'a ActorAgency,
    pub goals_stamp: u64,
    pub practice: Option<&'a indexmap::IndexMap<String, crate::state::PracticeProgress>>,
    pub participation: Option<&'a Participation>,
    pub pending_death: Option<&'a crate::body::PendingDeath>,
    pub scars: Option<&'a indexmap::IndexMap<String, f64>>,
    pub remains_phase: Option<&'a str>,
    pub evasion_ready_at: Option<f64>,
    pub combat_ready_at: Option<f64>,
    pub attack_mode_notice: Option<&'a crate::state::AttackModeNotice>,
    pub natural_strike_ids: Option<&'a [String]>,
    pub action_animation: Option<&'a ObservedActionAnimation>,
    pub work: Option<&'a crate::worlds::base_observed::ObservedWork>,
    pub combat_animation: Option<crate::runtime::CombatAnimationCue<&'a str>>,
    pub worn_appearance: Option<&'a str>,
    pub senses_enabled: bool,
    pub perception_blocked: bool,
    pub vision_radius: f64,
    pub vision_angle: f64,
    pub hearing_floor: Option<f64>,
    pub known_recipes: &'a [String],
    own: &'a OwnPlayerView<'a>,
    route_quote: Option<&'a std::sync::OnceLock<(f64, f64)>>,
    movement: (&'a crate::simulation::InstalledWorld, &'a crate::state::Entity),
    travel: &'a crate::geometry::travel::TravelGrid,
}

pub enum PlayerSelfAttribution<'a> {
    Received(&'a str),
    Sequence(u64),
}

pub struct PlayerMapMarker<'a> {
    pub marker: &'a crate::reception::MapMarker,
    pub note: Option<&'a JsText>,
    pub note_revision: u64,
}

pub struct PlayerCommunicationSubject<'a> {
    pub id: &'a str,
    pub label: Option<&'a JsText>,
    pub description: Option<&'a Named>,
}

pub struct PlayerDeathFacts<'a> {
    pub at: f64,
    pub corpse_id: &'a str,
    retained: &'a [crate::body::DeathPossessions],
    left: &'a [crate::body::DeathPossessions],
}

impl<'a> PlayerDeathFacts<'a> {
    pub fn retained(&self) -> impl ExactSizeIterator<Item = (&'a JsText, u64)> {
        self.retained
            .iter()
            .map(|entry| (&entry.name, entry.quantity))
    }
    pub fn left(&self) -> impl ExactSizeIterator<Item = (&'a JsText, u64)> {
        self.left
            .iter()
            .map(|entry| (&entry.name, entry.quantity))
    }
}

pub struct PlayerAttemptFacts<'a> {
    pub id: &'a str,
    pub description: &'a JsText,
    pub mode: &'static str,
    pub status: &'a str,
    pub reason: Option<&'a JsText>,
    pub category: Option<&'a str>,
    pub has_alternative: bool,
}

/// The finite own activity status held with this accepted player read.
pub struct PlayerActivity<'a> {
    pub name: &'a JsText,
    pub status: &'static str,
    pub reason: Option<&'a JsText>,
}

pub struct RegionalCondition<'a> {
    pub id: &'a str,
    pub revision: u64,
    pub region: &'a str,
    pub label: &'a str,
    pub explanation: &'a str,
    pub stage: &'static str,
    pub bleeding: bool,
    pub choices: [Option<RegionalTreatmentChoice<'a>>; 2],
}

pub struct RegionalTreatmentChoice<'a> {
    pub method: &'a str,
    pub label: &'a str,
    pub reason: Option<&'a str>,
}

impl<'a> PlayerSelfFacts<'a> {
    /// Regional harm is an own-body read. The status presentation can show
    /// recovery without disclosing any attacker's identity or wound geometry.
    pub fn regional_conditions(&self) -> impl Iterator<Item = RegionalCondition<'_>> {
        use crate::contact::regional::{self, InjuryStage};
        let (world, actor) = self.movement;
        let body = world.body_policy.as_ref().map(|policy| policy.value());
        let rules = regional::policy(body);
        let care = regional::care(body);
        regional::active(actor, self.at).filter_map(move |injury| {
            let rule = rules?.get(&injury.region)?;
            let bleeding = injury.stage == InjuryStage::Fresh;
            let stage = match injury.stage {
                InjuryStage::Recovering => "recovering", InjuryStage::Fresh => "fresh",
                InjuryStage::Stable => "stable", InjuryStage::Dressed => "dressed", InjuryStage::Resolved => return None,
            };
            let choices = care.map_or([None, None], |care| {
                let blocked = !actor.actively_participates() || actor.world_support().is_none()
                    || actor.spatial.local_pose.is_some() || self.actions_blocked || self.incapacitated;
                [(&care.pressure, false), (&care.dressing, true)].map(|(method, dressing)| {
                    if actor.actor.as_ref().and_then(|actor| actor.action.as_ref())
                        .and_then(|action| action.injury_treatment.as_ref()).is_some_and(|binding|
                            binding.injury == injury.id && binding.method == method.id) {
                        return None;
                    }
                    injury.can_treat(care, dressing, self.at, method.seconds).then_some(RegionalTreatmentChoice {
                        method: &method.id, label: &method.label,
                        reason: if blocked { Some(care.unavailable.as_str()) }
                        else if dressing && !self.own.treatment_stock { Some(care.missing_material.as_str()) }
                        else { None },
                    })
                })
            });
            let explanation = care.filter(|_| bleeding)
                .map_or(rule.description.as_str(), |care| care.bleeding_label.as_str());
            Some(RegionalCondition { id: &injury.id, revision: injury.revision, region: &injury.region,
                label: &rule.name, explanation, stage, bleeding, choices })
        })
    }

    /// Larger clearance envelope used by both steering and click-walking.
    /// It stays the same during a duck while the actual body contracts.
    pub fn movement_body_size(&self) -> (f64, f64) {
        let profile = self.movement.1.travel_body_profile();
        (profile.radius * 2.0, profile.height)
    }

    /// Effective speed for the grounded steering preview. The host may read
    /// this for its current controller without exposing the underlying rules.
    pub fn steering_speed(&self) -> Option<f64> {
        // Pace and permission differ. A click may be replaceable while its
        // active action still prevents regular steering.
        if (!self.can_steer && !self.action.is_some_and(|a| a.kind == "move"))
            || self.support_surface_id.is_none()
            || !self.alive
            || self.incapacitated
        {
            return None;
        }
        self.current_walk_speed()
    }

    fn current_walk_speed(&self) -> Option<f64> {
        let (world, actor) = self.movement;
        if !self.can_steer
            && world
                .capabilities
                .capability_blocked(Some(actor), "locomotion")
                .ok()?
        {
            return None;
        }
        world
            .movement_speed_at(actor, self.at)
            .ok()
            .filter(|speed| speed.is_finite() && *speed > 0.0)
    }

    pub fn travel_grid(&self) -> &crate::geometry::travel::TravelGrid {
        self.travel
    }

    /// Borrow the admitted ground leg, never a withheld decision or a fixed
    /// manoeuvre. The host binds replacement separately to an exact WalkRef.
    /// Price the fixed suffix once per remaining path. Reprice only the
    /// changing first segment and apply the current pace to both.
    pub fn walk_playback(&self) -> Option<PlayerWalkFacts<'_>> {
        let action = self.movement.1.actor.as_ref()?.action.as_ref()?;
        if !self.alive
            || self.incapacitated
            || self.support_surface_id.is_none()
            || !(action.stage == "approaching" && action.has_ground_motion()
                || action.has_contact_approach())
            || action.evasion.is_some()
            || action.strike_motion.is_some()
        {
            return None;
        }
        let (path, anchored) = action.walk_playback();
        let preparing = action.route_review_due() || action.navigation.is_some();
        let (path, hold) = if preparing {
            (&[][..], Some("preparing"))
        } else if action.ground_wait.is_some() {
            (path, Some("passage"))
        } else if action.route_choice.is_some() {
            (path, Some("choice"))
        } else {
            (path, path.is_empty().then_some("preparing"))
        };
        let speed = self.current_walk_speed()?;
        let grid = self.travel_grid();
        // During comparison even the stored first candidate is withheld.
        // Once certified, the prefix belongs to both quoted continuations.
        let mut quote = None;
        if !preparing && action.review_route.is_none() {
            if let Some((head, tail)) = action.path.split_first() {
                let quote_tail = || {
                    let rest = grid.path(head, tail);
                    (rest.seconds, rest.exposure_seconds)
                };
                let (mut seconds, mut exposure) = self
                    .route_quote
                    .map_or_else(quote_tail, |cache| *cache.get_or_init(quote_tail));
                let mut from = self.position;
                let surface = self.support_surface_id?;
                // A sidestep suspends the route. Price the actual detour and
                // expected return, never a shortcut across the obstruction.
                let mut add = |to: &SurfacePoint| {
                    let part = grid.segment(surface, from, to.point());
                    from = to.point();
                    seconds += part.seconds;
                    exposure += part.exposure_seconds;
                };
                if let Some(leg) = action
                    .ground_wait
                    .as_ref()
                    .and_then(|w| w.courtesy.as_ref())
                {
                    use crate::state::CourtesyPhase;
                    if matches!(leg.phase, CourtesyPhase::Outward) {
                        add(&leg.holding);
                    }
                    add(match &leg.phase {
                        CourtesyPhase::Returning { target } => target,
                        _ => leg.bypass_target.as_ref().unwrap_or(&leg.departure),
                    });
                }
                add(head);
                quote = Some((seconds / speed, exposure / speed));
            }
            if let Some(decision) = action.route_choice {
                let (seconds, exposure) = quote.unwrap_or_default();
                quote = Some((
                    seconds + decision.quickest.seconds,
                    exposure + decision.quickest.exposure_seconds,
                ));
            }
        }
        Some(PlayerWalkFacts {
            action_id: &action.id,
            speed,
            path,
            anchored,
            hold,
            revision: action.route_revision.unwrap_or_default(),
            seconds: quote.map(|q| q.0),
            exposure_seconds: quote.map(|q| q.1),
            exposure_label: self
                .movement
                .0
                .geometry
                .spatial
                .map_navigation
                .as_ref()
                .and_then(|m| m.exposure_label.as_deref()),
            can_compare: !self.actions_blocked
                && self.vision_radius > 0.
                && action.can_compare_routes(),
            required: action.route_choice.is_some() && !preparing && action.review_route.is_none(),
            avoid: action.avoid_exposure && action.route_choice.is_none(),
            uncertain: preparing
                || action.route_choice.is_some_and(|choice| choice.incomplete)
                || action.ground_wait.is_some()
                || action.follow.is_some(),
        })
    }

    pub fn death(&self) -> Option<PlayerDeathFacts<'a>> {
        self.pending_death.map(|death| PlayerDeathFacts {
            at: death.at,
            corpse_id: &death.corpse_id,
            retained: &death.retained,
            left: &death.left,
        })
    }
    pub fn action_attempts(&self) -> impl ExactSizeIterator<Item = PlayerAttemptFacts<'a>> + '_ {
        use crate::plans::PlanMode;
        self.agency.attempts.iter().map(|attempt| {
            let resolution = attempt.resolution.as_ref().map(|value| value.value());
            PlayerAttemptFacts {
                id: &attempt.id,
                description: &attempt.description,
                status: &attempt.status,
                mode: match attempt.mode {
                    PlanMode::Enqueue => "enqueue",
                    PlanMode::Replace => "replace",
                    PlanMode::Interrupt => "interrupt",
                },
                reason: resolution
                    .and_then(|value| value.get("reason"))
                    .and_then(crate::records::SqlCell::as_text),
                category: resolution
                    .and_then(|value| value.get("category"))
                    .and_then(crate::records::SqlCell::as_str),
                has_alternative: attempt.alternative.is_some(),
            }
        })
    }

    /// Bound the borrowed self backing that can be copied by one scoped
    /// application scene. Installed labels and rendered activity are charged
    /// by that scene's producer.
    pub fn projection_bytes(&self) -> Option<usize> {
        let names = self
            .identity
            .name
            .heap_bytes()?
            .checked_add(self.identity.appearance.map_or(0, JsText::storage_bytes))?;
        let mut bytes = 4096_usize
            .checked_add(names)?
            .checked_add(self.worn_appearance.map_or(0, str::len))?;
        if let Some(animation) = self.combat_animation {
            bytes = bytes.checked_add(animation.fit_sha256.len())?
                .checked_add(animation.clip.len())?
                .checked_add(animation.strike_attachment.map_or(0, str::len))?;
        }
        for injury in self.regional_conditions() {
            bytes = bytes.checked_add(256 + injury.id.len() + injury.region.len()
                + injury.label.len() + injury.explanation.len())?;
            for choice in injury.choices.into_iter().flatten() {
                bytes = bytes.checked_add(196 + injury.id.len() + choice.method.len() + choice.label.len()
                    + choice.reason.map_or(0, str::len))?;
            }
        }
        if let Some(source) = self.ranged_source {
            bytes = bytes
                .checked_add(source.label.storage_bytes())?
                .checked_add(source.weapon.len())?
                .checked_add(source.ammunition.map_or(0, str::len))?;
        }
        for attribute in self.attributes {
            bytes = bytes
                .checked_add(attribute.heap_bytes()?)?
                .checked_add(2 * std::mem::size_of::<AttributeView>())?;
        }
        for status in self.status_effects {
            bytes = bytes
                .checked_add(status.heap_bytes()?)?
                .checked_add(std::mem::size_of::<StatusEffectProjection>())?;
        }
        for item in self.identity.traits.into_iter().flatten() {
            bytes = bytes
                .checked_add(item.heap_bytes()?)?
                .checked_add(std::mem::size_of::<CharacterTrait>())?;
        }
        for marker in self.map_markers() {
            bytes = bytes
                .checked_add(256)?
                .checked_add(marker.marker.id.len())?
                .checked_add(marker.marker.icon.len())?
                .checked_add(marker.marker.label.storage_bytes())?
                .checked_add(marker.note.map_or(0, JsText::storage_bytes))?;
        }
        for subject in self.communication_subjects() {
            bytes = bytes
                .checked_add(256)?
                .checked_add(subject.id.len())?
                .checked_add(subject.label.map_or(0, JsText::storage_bytes))?
                .checked_add(subject.description.map_or(Some(0), HeapBytes::heap_bytes)?)?;
        }
        if let Some(death) = self.death() {
            bytes = bytes.checked_add(death.corpse_id.len())?;
            for (name, _) in death.retained().chain(death.left()) {
                bytes = bytes.checked_add(name.storage_bytes())?.checked_add(64)?;
            }
        }
        bytes
            .checked_add(self.agency.attempts.heap_bytes()?)?
            .checked_add(
                self.attack_mode_notice
                    .map_or(Some(0), HeapBytes::heap_bytes)?,
            )?
            .checked_add(self.scars.map_or(Some(0), HeapBytes::heap_bytes)?)?
            .checked_add(self.body.map_or(Some(0), HeapBytes::heap_bytes)?)
    }

    pub fn stop_reference(&self) -> Result<String, serde_json::Error> {
        crate::plans::stop_reference(self.actor_id, self.physical_life, self.action.map(|action| action.id), self.agency)
    }

    pub fn has_work(&self) -> bool {
        use crate::plans::PlanStatus;
        self.action.is_some()
            || self.agency.suspended_plan().is_some()
            || self
                .agency
                .plan
                .as_ref()
                .is_some_and(|plan| matches!(plan.status, PlanStatus::Active | PlanStatus::Blocked))
    }

    /// The own requested work admits one finite invocation. Expose only
    /// its current display name and outcome, never its private plan graph.
    pub fn activity(&self) -> Result<Option<PlayerActivity<'a>>, &'static str> {
        use crate::plans::PlanStatus;
        let Some((plan, activity)) = self.agency.plan.as_ref().and_then(|plan| {
            plan.activity.as_ref().map(|activity| (plan, activity))
        }) else {
            return Ok(None);
        };
        if activity.method_id.is_some() {
            // This decision is an autonomous NPC's work, and the current
            // player agency does not supply a personal method menu.
            return Ok(None);
        }
        if !activity.selected_sequence() {activity.single_invoke().map_err(|_| "an unconverted activity graph")?;}
        let name = &activity.request.as_ref().ok_or("a missing own activity request")?.name;
        let status = match plan.status {
            PlanStatus::Active => "active",
            PlanStatus::Blocked => "blocked",
            PlanStatus::Completed => "completed",
            PlanStatus::Cancelled => "cancelled",
        };
        let reason = activity.reason.as_ref().or_else(|| {
            if plan.status != PlanStatus::Blocked {
                return None;
            }
            plan.steps.iter().filter(|step| step.status == crate::plans::StepStatus::Blocked)
                .find_map(|step| step.outcome.as_ref().map(|outcome| &outcome.message))
        });
        Ok(Some(PlayerActivity { name, status, reason }))
    }

    pub fn communication_subjects(
        &self,
    ) -> impl ExactSizeIterator<Item = PlayerCommunicationSubject<'a>> + '_ {
        self.own.communication_subjects.iter().map(|subject| {
            let (id, label, description) = subject.projection();
            PlayerCommunicationSubject {
                id,
                label,
                description,
            }
        })
    }

    pub fn practice_records(
        &self,
    ) -> impl ExactSizeIterator<Item = (&'a str, &'a crate::activity::ActivityView)> + '_ {
        self.own
            .practice_records
            .iter()
            .map(|record| (record.key, record.view))
    }

    pub fn map_markers(&self) -> impl ExactSizeIterator<Item = PlayerMapMarker<'a>> + '_ {
        self.own.map_markers.iter().map(|marker| PlayerMapMarker {
            marker: marker.marker,
            note: marker.note,
            note_revision: marker.revision,
        })
    }
}

impl OwnActorProduct<'_> {
    pub(crate) fn player_facts(&self) -> Result<PlayerSelfFacts<'_>, ExecutionError> {
        let player = self.player.as_ref().ok_or(ExecutionError::Invariant)?;
        Ok(PlayerSelfFacts {
            world_id: self.world_id,
            actor_id: self.actor_id,
            generation: self.generation,
            accepted_cut: self.accepted_cut,
            at: self.at,
            sequence: self.sequence,
            identity: self.identity,
            observer_name: self.observer_name.name,
            observer_name_form: self.observer_name.name_form,
            observer_indefinite_article: self.observer_name.indefinite_article,
            reference_attribution: match self.reference_attribution {
                OwnReferenceAttribution::Received(id) => PlayerSelfAttribution::Received(id),
                OwnReferenceAttribution::Sequence(sequence) => {
                    PlayerSelfAttribution::Sequence(sequence)
                }
            },
            physical_life: self.physical_life,
            alive: self.alive,
            incapacitated: self.incapacitated,
            position: self.position,
            heading: self.heading,
            support_surface_id: self.support_surface_id,
            body_profile: self.body_profile,
            attributes: self.attributes,
            status_effects: self.status_effects,
            action_status_labels: self.action_status_labels,
            action: self.action,
            speech: self.speech,
            speech_blocked: self.speech_blocked,
            actions_blocked: self.actions_blocked,
            can_steer: player.can_steer,
            route_quote: self.route_quote,
            movement: self.movement,
            travel: self.travel,
            seed: player.seed,
            module_revision: player.module_revision,
            spatial_revision: player.spatial_revision,
            body: player.body,
            inventory_revision: player.inventory_revision,
            inventory: player.inventory,
            held_stock: player.held_stock,
            craft_stock: player.craft_stock,
            stations: player.stations,
            equipped: player.equipped,
            equipped_target: player.equipped_target,
            ranged_source: player.ranged_source,
            melee_source: player.melee_source,
            knowledge_revision: player.knowledge_revision,
            agency: player.agency,
            goals_stamp: player.goals_stamp,
            practice: player.practice,
            participation: player.participation,
            pending_death: player.pending_death,
            scars: player.scars,
            remains_phase: player.remains_phase,
            evasion_ready_at: player.evasion_ready_at,
            combat_ready_at: player.combat_ready_at,
            attack_mode_notice: player.attack_mode_notice,
            natural_strike_ids: player.natural_strike_ids,
            action_animation: player.action_animation.as_ref(),
            work: player.work.as_ref(),
            combat_animation: player.combat_animation,
            worn_appearance: player.worn_appearance,
            senses_enabled: player.senses.enabled,
            perception_blocked: player.senses.perception_blocked,
            vision_radius: player.senses.radius,
            vision_angle: player.senses.vision_angle,
            hearing_floor: player.senses.hearing_floor,
            known_recipes: player.known_recipes,
            own: player,
        })
    }
}

pub struct PlayerPerception<'a> {
    read: &'a CapturedActorPerception,
    pub world_id: &'a str,
    pub actor_id: &'a str,
    pub at: f64,
    pub sight_confirmed_through: Option<f64>,
    pub current_place_label: Option<&'a JsText>,
    pub trade_terms: &'static str,
    pub weather: Option<&'a crate::weather::LocalWeather>,
}

/// An observed subject and the original permitted facets supporting its
/// pose, description and public details, in the capture's existing order.
pub struct PlayerObservedBody<'a> {
    pub source_id: &'a str,
    pub physical_life: Option<u64>,
    pub lease_id: &'a str,
    pub episode: Option<&'a str>,
    pub subject: Option<&'a ObserverSubject>,
    pub name: &'a Named,
    pub known_name: Option<&'a JsText>,
    pub nickname: Option<&'a JsText>,
    pub name_revision: Option<u64>,
    pub actor: bool,
    pub talk_requires_ai: bool,
    pub ground_playback_target: bool,
    pub context: &'a ContextActionWitness,
    pub attention_preference: Option<bool>,
    pub communication_id: Option<&'a str>,
    pub trade_contact: bool,
    pub gift_heads: &'a [crate::handover::GiftHead],
    current: &'a [Arc<CapturedCurrentFacet>],
    witnessed_motion: Option<&'a Arc<super::WitnessedContactMotion>>,
}

impl<'a> PlayerObservedBody<'a> {
    /// The most recent exact position continuously seen by this observer.
    /// A playable sequence and a held pose carry the same disclosure scope.
    pub fn witnessed_motion(&self) -> Option<Arc<super::WitnessedContactMotion>> {
        self.witnessed_motion.cloned()
    }

    /// A retained endpoint counts even when there is no travel to play.
    pub(crate) fn has_witnessed_motion(&self) -> bool {
        self.witnessed_motion.is_some()
    }

    /// Upper bound for the independently retained public body and selected
    /// facet values. One accepted name may also appear in a trade summary;
    /// opaque references and fixed wire carriers use their own small bound.
    pub fn projection_bytes(&self) -> Option<usize> {
        let header = 1024_usize
            .checked_add(self.name.heap_bytes()?.checked_mul(2)?)?
            .checked_add(self.known_name.map_or(0, JsText::storage_bytes))?
            .checked_add(self.nickname.map_or(0, JsText::storage_bytes))?;
        let header = self.gift_heads.iter().try_fold(header, |bytes, gift| {
            bytes.checked_add(std::mem::size_of::<crate::handover::GiftHead>())?
                .checked_add(gift.id.len())
        })?;
        self.facets().try_fold(header, |bytes, facet| {
            bytes.checked_add(facet.value.heap_bytes()?.checked_mul(2)?)
        })
    }

    pub fn facets(&self) -> impl ExactSizeIterator<Item = &'a CapturedCurrentFacet> + '_ {
        self.current.iter().map(Arc::as_ref)
    }

    pub fn body_facet(&self) -> Option<&'a CapturedCurrentFacet> {
        self.facets()
            .find(|facet| matches!(facet.value, SensoryFacet::Body { .. }))
    }
}

impl<'a> PlayerPerception<'a> {
    pub(crate) fn new(read: &'a CapturedActorPerception) -> Result<Self, ExecutionError> {
        let player = read.player.as_ref().ok_or(ExecutionError::Invariant)?;
        Ok(Self {
            read,
            world_id: &read.world_id,
            actor_id: &read.actor_id,
            at: read.at,
            sight_confirmed_through: read.sight_confirmed_through,
            current_place_label: player.current_place_label.as_ref(),
            trade_terms: player.trade_terms,
            weather: player.weather.as_ref(),
        })
    }

    /// A missing slot indicates invalid capture structure, so a consumer must
    /// refuse its projection rather than removing that subject from the view.
    pub fn bodies(&self) -> impl ExactSizeIterator<Item = Option<PlayerObservedBody<'a>>> + '_ {
        self.read.bodies.iter().map(|value| {
            let player = value.player.as_ref()?;
            let end = value.first.checked_add(value.count)?;
            let current = self.read.evidence.cut().current.get(value.first..end)?;
            Some(PlayerObservedBody {
                source_id: &value.source_id,
                physical_life: value.physical_life,
                lease_id: &value.lease_id,
                episode: value.episode.as_deref(),
                subject: value.subject.as_ref(),
                name: value.name.name(),
                known_name: value
                    .identity
                    .as_ref()
                    .and_then(|name| name.known_name.as_ref()),
                nickname: value
                    .identity
                    .as_ref()
                    .and_then(|name| name.nickname.as_ref()),
                name_revision: value.identity.as_ref().map(|name| name.revision),
                actor: value.actor,
                talk_requires_ai: value.talk_requires_ai,
                ground_playback_target: value.ground_playback_target,
                context: &player.context,
                attention_preference: player.attention_preference,
                communication_id: player.communication_id.as_deref(),
                trade_contact: player.trade_contact,
                gift_heads: &player.gift_heads,
                current,
                witnessed_motion: value.witnessed_motion.as_ref(),
            })
        })
    }
}
