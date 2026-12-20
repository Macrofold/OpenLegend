//! Real-time offers belong to the application. Native simulation owns time
//! advancement and its accepted result. A refused candidate consumes no debt.

use crate::{
    authority::{AccessError, Authority, AuthorizedScope, Capability, bootstrap::ConfiguredAccounts},
    boot::CurrentServer,
    command_epoch::RequestIdentity,
    live_save::{AcceptedSaveInput, LiveSaves, ProtectedGameplaySave},
    npc::schedule::ScheduleWake,
    operator_maintenance::{OperatorMaintenance, Snapshot, Window},
    presence::Presence,
    store::{
        CommitError, MetadataProjection, StoreError,
        construction_gather::MaterialGatherProjection,
    },
    world::{ApplicationStart, IO_YIELD, ProtectedCommit, WorldError},
    world_input::{ClockInputReset, InputSnapshot, TimedReviewUpdates, WorldInputs},
};
use openlegend_simulation::{
    construction_gather::{ConstructionEffect, MaterialGrants},
    host::ByteReservation,
    runtime::{NativeWorldSession, RuntimeClock, RuntimeDirectOutput, RuntimeError},
};
use openlegend_world_host::pool::HostError;
use std::{
    future::Future,
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::{
    sync::watch,
    time::{Instant, MissedTickBehavior},
};
use tokio_util::sync::CancellationToken;

const CADENCE: Duration = Duration::from_millis(50);
const TICK_SLICE: Duration = Duration::from_millis(32);
const SUSPENDED_GAP: Duration = Duration::from_secs(2);
const MAX_GAME_OFFER: f64 = 86400.0;

struct SpeedChange {
    value: f64,
    creator: Arc<AuthorizedScope>,
}

fn clock_change(
    previous: RuntimeClock,
    setting: Option<bool>,
    speed: Option<f64>,
    recovery: bool,
) -> Result<Option<RuntimeClock>, WorldError> {
    if previous.maintenance && !recovery && (setting.is_some() || speed.is_none()) {
        return Err(WorldError::OperatorMaintenance);
    }
    let manually_paused = setting.unwrap_or(previous.manually_paused);
    let paused = previous.maintenance || manually_paused;
    let speed = speed.unwrap_or(previous.speed);
    let changed = manually_paused != previous.manually_paused
        || paused != previous.paused
        || speed != previous.speed;
    Ok(changed.then_some(RuntimeClock {
        paused,
        manually_paused,
        speed,
        ..previous
    }))
}

struct Advance {
    seconds: f64,
    accepted_at: f64,
    navigation_pending: bool,
    deferred_routes: bool,
    save: Option<Arc<AcceptedSaveInput>>,
    timed_reviews: Option<TimedReviewUpdates>,
}

type OfferedInputs = (Arc<WorldInputs>, Arc<Mutex<Option<InputSnapshot>>>);

fn publish_accepted_inputs(
    offer: Option<&OfferedInputs>,
    previous_at: f64,
    accepted_at: f64,
    reviews: Option<&TimedReviewUpdates>,
) -> Result<(), WorldError> {
    if let Some((inputs, snapshot)) = offer {
        {
            let snapshot = snapshot.lock().map_err(|_| HostError::Poisoned)?;
            inputs.record_accepted(
                snapshot.as_ref().ok_or(HostError::Poisoned)?,
                previous_at,
                accepted_at,
            )?;
        }
        // A released attack review may retire the steering token for this interval.
        if let Some(reviews) = reviews {
            inputs.publish_timed_reviews(reviews);
        }
    }
    Ok(())
}

struct ProtectedAdvance {
    advance: Advance,
    save: Option<ProtectedGameplaySave>,
    acquisitions: Vec<Arc<ConstructionEffect>>,
    wake: Option<ScheduleWake>,
    _custody: ByteReservation,
}

fn begin_current_offer(
    session: &mut NativeWorldSession,
    clock: RuntimeClock,
    seconds: f64,
    inputs: Option<Arc<WorldInputs>>,
    capture: Option<Arc<Mutex<Option<InputSnapshot>>>>,
    materials: Option<Arc<MaterialGrants>>,
) -> Result<openlegend_simulation::host::CandidateKey, RuntimeError> {
    let current = session.clock()?;
    if current.paused || current.speed != clock.speed || current.at != clock.at {
        return Err(RuntimeError::application_busy("The accepted clock changed before the elapsed offer"));
    }
    match (inputs, capture) {
        (Some(inputs), Some(capture)) => {
            let mut held = capture.lock().map_err(|_| RuntimeError::application_refused(HostError::Poisoned))?;
            let mut snapshot = inputs.snapshot(session, current.at, current.at + seconds).map_err(|error| match error {
                AccessError::Busy | AccessError::Changed => RuntimeError::application_busy(error),
                error => RuntimeError::application_refused(error),
            })?;
            let values = snapshot.take();
            // No movement window is accepted with a rolled back offer.
            let key = session.begin_authoritative_advance(seconds, 4096, values, materials)?;
            *held = Some(snapshot);
            Ok(key)
        }
        _ => session.begin_authoritative_advance(seconds, 4096, Vec::new(), materials),
    }
}

/// Narrow the original movement offer when navigation, work limits or a
/// publication request cut it short. The accepted pose, progress and authority
/// checks then refer to the same interval. Release reviews keep their exact scope.
fn stage_advance_inputs(
    product: &openlegend_simulation::runtime::RuntimePreparedProducts<'_>,
    offered: std::ops::Range<f64>,
    inputs: Option<&WorldInputs>,
    snapshot: Option<&Mutex<Option<InputSnapshot>>>,
    budget: &openlegend_simulation::host::ByteBudget,
) -> Result<Option<TimedReviewUpdates>, RuntimeError> {
    let offers = product.timed_release_reviews();
    let through = product.progress().at;
    let mut waits = product.steering_wait_updates().peekable();
    if offers.is_empty() && waits.peek().is_none() && through >= offered.end && product.storage_arrivals().is_empty() {
        return Ok(None);
    }
    let Some((input, snapshot)) = inputs.zip(snapshot) else {
        return if offers.is_empty() && waits.peek().is_none() {
            Ok(None)
        } else {
            Err(RuntimeError::application_refused(
                "The native advance has no matching live input.",
            ))
        };
    };
    let mut snapshot = snapshot.lock().map_err(RuntimeError::application_refused)?;
    let snapshot = snapshot.as_mut().ok_or_else(|| {
        RuntimeError::application_refused("Native advance has no input snapshot.")
    })?;
    snapshot.stage_storage_arrivals(product.storage_arrivals(), budget)?;
    // Slots align with the original candidate until trimming removes windows
    // that it did not use. A later rejected publication drops these claims.
    for (slot, wait) in waits {
        snapshot.stage_steering_wait(slot, wait)?;
    }
    if through < offered.end {
        snapshot.trim_steering(offered.start, through);
    }
    if offers.is_empty() {
        return Ok(None);
    }
    input.stage_timed_reviews(snapshot, offers, budget).map(Some)
}

/// One monotonic host cursor for wall time and the still owed game time. The
/// clock loop and a rare speed change use it under the same save-intake gate.
struct ElapsedOffers {
    through: Instant,
    suspended: Duration,
    cutover: Instant,
    accepted_at: Option<f64>,
    debt: f64,
}

impl ElapsedOffers {
    fn new(start: Instant) -> Self {
        Self {
            through: start,
            suspended: Duration::ZERO,
            cutover: start,
            accepted_at: None,
            debt: 0.0,
        }
    }

    fn discard(&mut self, through: Instant) {
        self.through = through;
        self.accepted_at = None;
        openlegend_simulation::profile_count!(RELEASE_DEBT, (self.debt * 1_000_000.0) as u64);
        self.debt = 0.0;
    }

    fn reset(&mut self, at: Instant, suspended: Duration) {
        self.cutover = at;
        self.suspended = suspended;
        self.discard(at);
    }

    /// Credit only this interval and subtract the native progress that actually
    /// committed since the last sample. Refusal consumes no owed game time.
    fn admit(
        &mut self,
        through: Instant,
        suspended: Duration,
        accepted_at: f64,
        ratio: f64,
        next_ratio: Option<f64>,
        inputs: Option<&WorldInputs>,
    ) -> Result<(), WorldError> {
        let gap = suspended.saturating_sub(self.suspended);
        self.suspended = suspended;
        let advance = self.accepted_at.map_or(0.0, |previous| accepted_at - previous);
        let mut debt = (self.debt - advance).max(0.0);
        if !gap.is_zero() {
            if let Some(inputs) = inputs {
                inputs.exclude(ClockInputReset::Suspended)?;
            }
            openlegend_simulation::profile_count!(RELEASE_DEBT, (debt * 1_000_000.0) as u64);
            debt = 0.0;
        }
        let elapsed = through.saturating_duration_since(self.through).saturating_sub(gap);
        if let Some(inputs) = inputs {
            inputs.credit(through - elapsed, through, accepted_at + debt, ratio, next_ratio)?;
        }
        let offered = elapsed.as_secs_f64() * ratio;
        self.through = through;
        self.accepted_at = Some(accepted_at);
        self.debt = debt + offered;
        openlegend_simulation::profile_count!(OFFERED, (offered * 1_000_000.0) as u64);
        Ok(())
    }
}

pub struct GameClock {
    lab: std::sync::OnceLock<std::sync::Weak<crate::lab::decisions::DecisionControl>>,
    game: Arc<CurrentServer>,
    saves: Arc<LiveSaves>,
    base_ratio: f64,
    presence: Option<Arc<Presence>>,
    exit_grace: Duration,
    inputs: Option<Arc<WorldInputs>>,
    started: Instant,
    elapsed: Arc<Mutex<ElapsedOffers>>,
    suspension: watch::Sender<(Instant, Duration)>,
    maintenance: Arc<OperatorMaintenance>,
    identity: Arc<tokio::sync::Mutex<RequestIdentity>>,
}

impl GameClock {
    pub(crate) fn new(
        game: Arc<CurrentServer>,
        saves: Arc<LiveSaves>,
        base_ratio: f64,
        identity: Arc<tokio::sync::Mutex<RequestIdentity>>,
    ) -> Self {
        let started = Instant::now();
        Self {
            lab: Default::default(),
            game,
            saves,
            base_ratio,
            presence: None,
            exit_grace: Duration::ZERO,
            inputs: None,
            started,
            elapsed: Arc::new(Mutex::new(ElapsedOffers::new(started))),
            suspension: watch::channel((started, Duration::ZERO)).0,
            maintenance: Arc::new(OperatorMaintenance::default()),
            identity,
        }
    }

    pub(crate) fn set_lab_controls(&self, controls:std::sync::Weak<crate::lab::decisions::DecisionControl>) {
        let _=self.lab.set(controls);
    }

    pub(crate) fn game(&self) -> &CurrentServer {
        &self.game
    }
    pub(crate) fn maintenance(&self) -> &Arc<OperatorMaintenance> {
        &self.maintenance
    }
    pub(crate) fn uptime(&self) -> Duration {
        self.started.elapsed()
    }
    pub(crate) fn saving_failed(&self) -> bool {
        self.saves.has_failed()
    }
    pub(crate) fn fail_maintenance(&self, error: WorldError) {
        self.saves.latch_fault(error);
    }

    /// Idle-safe upkeep on the operator timer. Keep the identity lock and
    /// ordinary intake free during PostgreSQL work.
    pub(crate) async fn maintain_command_identity(
        &self,
        pruned_generation: &mut Option<u64>,
    ) -> Result<(), WorldError> {
        if !self.saves.optional_writer_ready() {
            return Ok(());
        }
        let world = self.game.world_id();
        let prior = self.identity.lock().await.clone();
        if prior.due()
            && let Some(next) = prior.clone().rotate_if_current(&self.game.store, world).await
                .map_err(WorldError::Commit)?
        {
            let _install = self.saves.enter_epoch_install().await;
            let mut identity = self.identity.lock().await;
            if *identity == prior {
                identity.epoch = next;
                self.saves.signal_view();
            }
        }
        let generation = self.identity.lock().await.epoch.generation;
        if *pruned_generation != Some(generation) && self.saves.optional_writer_ready() {
            let more = crate::command_epoch::prune(&self.game.store, world, generation).await
                .map_err(WorldError::Commit)?;
            if !more {
                *pruned_generation = Some(generation);
            }
        }
        Ok(())
    }

    pub(crate) async fn set_maintenance(
        &self,
        snapshot: Arc<Snapshot>,
        edit: Option<(Arc<Window>, Option<u64>)>,
        operator: Option<(Arc<Authority>, Arc<AuthorizedScope>)>,
    ) -> Result<(), WorldError> {
        let _protected = self.saves.enter_protected().await?;
        let previous = self.game.world.capture(NativeWorldSession::clock).await?;
        let transition = previous.maintenance != snapshot.active;
        let paused = if transition {
            snapshot.active || previous.manually_paused
        } else {
            previous.paused
        };
        let mut identity = if transition {
            Some((
                self.identity.clone().lock_owned().await,
                Arc::new(Mutex::new(None)),
            ))
        } else {
            None
        };
        let staged_epoch = identity.as_ref().map(|(_, epoch)| epoch.clone());
        let active = snapshot.active;
        let revision = snapshot.revision;
        let provider = self.game.clone();
        let store = self.game.store.clone();
        let budget = self.game.host.budget().clone();
        let persisted_operator = operator.as_ref().map(|(_, scope)| scope.clone());
        let elapsed = self.elapsed.clone();
        let suspension = self.suspension.clone();
        let inputs = self.inputs.clone();
        let saves = self.saves.clone();
        let maintenance = self.maintenance.clone();
        let world = self.game.world.clone();
        self.game
            .world
            .execute_protected_then(
                move |session| {
                    session.begin_operator_maintenance(
                        paused,
                        previous.speed,
                        previous.manually_paused,
                        active,
                        revision,
                    )
                },
                move |question| {
                    let game = provider.clone();
                    async move { game.answer_operation(question).await }
                },
                |value, _| {
                    let RuntimeDirectOutput::Prepared(value) = value else {
                        unreachable!("host control cannot preview")
                    };
                    value.metadata_control().map(MetadataProjection::new)
                },
                move || {
                    if let Some((authority, scope)) = operator {
                        authority.current(&scope, Capability::Create, false, |_, _| ())?;
                    }
                    Ok(())
                },
                move |metadata, prefix| -> ProtectedCommit<'_> {
                    Box::pin(async move {
                        store
                            .commit_prefix(
                                prefix.rows(),
                                &[],
                                &crate::store::operator_maintenance::MaintenanceProjection {
                                    metadata,
                                    edit,
                                    operator: persisted_operator,
                                    budget,
                                    staged_epoch,
                                },
                            )
                            .await
                    })
                },
                move |_| {
                    if let Some((identity, epoch)) = identity.as_mut() {
                        identity.epoch = epoch
                            .lock()
                            .map_err(|_| HostError::Poisoned)?
                            .take()
                            .ok_or(StoreError::StaleCut)?;
                        elapsed
                            .lock()
                            .map_err(|_| HostError::Poisoned)?
                            .reset(Instant::now(), suspension.borrow().1);
                        if let Some(inputs) = inputs {
                            inputs.exclude(ClockInputReset::NewEpoch)?;
                        }
                    }
                    // Publish before waking a worker that observes this clock.
                    world.publish_decision_clock(paused);
                    if identity.is_some() && !paused {
                        saves.resume_semantic_index();
                    }
                    maintenance.publish(snapshot);
                    saves.signal_view();
                    Ok(())
                },
            )
            .await?;
        Ok(())
    }

    /// A visibility transition has the same acknowledgement boundary as the
    /// saved clock change it requested. Ordinary heartbeat renewal has no
    /// reason to invoke this owner.
    pub(crate) async fn presence_changed(&self) -> Result<(), WorldError> {
        self.clock_with_presence().await.map(|_| ())
    }

    pub(crate) fn with_inputs(
        mut self,
        presence: Arc<Presence>,
        inputs: Arc<WorldInputs>,
        exit_grace: Duration,
    ) -> Self {
        self.presence = Some(presence);
        self.exit_grace = exit_grace;
        self.inputs = Some(inputs);
        self
    }

    async fn clock_with_presence(&self) -> Result<(RuntimeClock, bool), WorldError> {
        if let Some(presence) = &self.presence {
            // Due-presence SQL prepares outside gameplay intake. Its required transition still
            // precedes this offer; the independent sampler preserves elapsed debt while it waits.
            crate::embodiment::reconcile(&self.game, &self.saves, presence, self.exit_grace)
                .await?;
        }
        let current = self.game.world.capture(NativeWorldSession::clock).await?;
        if let Some(presence) = &self.presence
            && !current.manually_paused && !current.maintenance && presence.restored_due()?
        {
            crate::embodiment::reconcile_restored(
                &self.game, &self.saves, presence, self.exit_grace,
            ).await?;
        }
        if (current.maintenance || current.manually_paused) == current.paused {
            return Ok((current, false));
        }
        let _protected = self.saves.enter_protected().await?;
        let current = self.game.world.capture(NativeWorldSession::clock).await?;
        let paused = current.maintenance || current.manually_paused;
        if paused == current.paused {
            return Ok((current, false));
        }
        self.persist_control(current, RuntimeClock { paused, ..current }, true, None, || Ok(()))
            .await?;
        Ok((RuntimeClock { paused, ..current }, true))
    }

    pub(crate) async fn manual_control(
        &self,
        authority: Arc<Authority>,
        scope: Arc<AuthorizedScope>,
        setting: Option<bool>,
        speed: Option<f64>,
    ) -> Result<(), WorldError> {
        let change = speed.map(|value| SpeedChange { value, creator: scope.clone() });
        self.set_manual_control(setting, change, false, move || {
            if setting.is_some() {
                authority.current(&scope, Capability::ManageAccess, true, |_, _| ())?;
            } else {
                authority.current(&scope, Capability::Play, true, |_, _| ())?;
            }
            if speed.is_some() {
                authority.current(&scope, Capability::Create, true, |_, _| ())?;
            }
            Ok(())
        })
        .await
    }

    /// Pause an isolated scenario before publishing any clock or request owner.
    /// Ignore the checkpoint's former running state when beginning inspection.
    pub(crate) async fn hold_opened_lab(&self) -> Result<(), WorldError> {
        self.set_manual_control(Some(true), None, true, || Ok(())).await?;
        Ok(())
    }

    pub(crate) async fn resume_lab_run(
        &self,
        authority: Arc<Authority>,
        scope: Arc<AuthorizedScope>,
    ) -> Result<(), WorldError> {
        self.set_manual_control(Some(false), None, false, move || {
            if !authority.is_lab() {
                return Err(AccessError::Forbidden.into());
            }
            Ok(authority.current(&scope, Capability::Create, true, |_, _| ())?)
        }).await
    }

    /// World recovery uses the same durable pause and elapsed-time reset as
    /// the player's control, with the operator's save permission instead.
    pub(crate) async fn pause_for_recovery(
        &self,
        authority: Arc<Authority>,
        scope: Arc<AuthorizedScope>,
    ) -> Result<(), WorldError> {
        self.set_manual_control(Some(true), None, true, move || {
            Ok(authority.current(&scope, Capability::Save, false, |_, _| ())?)
        })
        .await?;
        Ok(())
    }

    async fn set_manual_control(
        &self,
        setting: Option<bool>,
        speed: Option<SpeedChange>,
        recovery: bool,
        validate: impl Fn() -> Result<(), WorldError> + Send + Sync + 'static,
    ) -> Result<(), WorldError> {
        validate()?;
        let validate = Arc::new(validate);
        let requested_speed = speed.as_ref().map(|change| change.value);
        // An unchanged ordinary control settles at this accepted native cut
        // without taking exclusive intake or asking the writer to flush.
        // Recovery callers keep the durable barrier even if already paused.
        if !recovery && !self.saves.has_failed() {
            let check = validate.clone();
            let unchanged = self.game.world.capture(move |session| {
                Ok(match clock_change(session.clock()?, setting, requested_speed, false) {
                    Ok(None) => check().map(|()| true),
                    _ => Ok(false),
                })
            }).await??;
            if unchanged {
                return Ok(());
            }
        }
        let _protected = self.saves.enter_protected().await?;
        let previous = self.game.world.capture(NativeWorldSession::clock).await?;
        if let Some(active) = clock_change(previous, setting, requested_speed, recovery)? {
            self.persist_control(
                previous,
                active,
                previous.paused || active.paused,
                speed.map(|change| change.creator),
                move || validate(),
            )
            .await?;
        } else {
            validate()?;
        }
        Ok(())
    }

    /// Only the ordinary-save barrier holder can settle a durable clock
    /// transition. The caller supplies the current authorization check.
    async fn persist_control(
        &self,
        previous: RuntimeClock,
        next: RuntimeClock,
        reset_elapsed: bool,
        creator: Option<Arc<AuthorizedScope>>,
        validate: impl FnOnce() -> Result<(), WorldError> + Send + 'static,
    ) -> Result<(), WorldError> {
        let provider = self.game.clone();
        let store = self.game.store.clone();
        let world = self.game.world.clone();
        let elapsed = self.elapsed.clone();
        let suspension = self.suspension.clone();
        let inputs = self.inputs.clone();
        let saves = self.saves.clone();
        let base_ratio = self.base_ratio;
        self.game
            .world
            .execute_protected_then(
                move |session| {
                    session.begin_control_direct(next.paused, next.speed, next.manually_paused)
                },
                move |question| {
                    let game = provider.clone();
                    async move { game.answer_operation(question).await }
                },
                move |value, _| {
                    let RuntimeDirectOutput::Prepared(value) = value else {
                        unreachable!("host control cannot preview")
                    };
                    value.metadata_control().map(|metadata| {
                        MetadataProjection::new(metadata).with_clock_creator(creator.clone())
                    })
                },
                validate,
                move |projection, prefix| -> ProtectedCommit<'_> {
                    Box::pin(
                        async move { store.commit_prefix(prefix.rows(), &[], projection).await },
                    )
                },
                move |_| {
                    let mut offers = elapsed.lock().map_err(|_| HostError::Poisoned)?;
                    let (_, suspended) = *suspension.borrow();
                    let at = Instant::now();
                    if reset_elapsed {
                        offers.reset(at, suspended);
                        if let Some(inputs) = inputs {
                            inputs.exclude(ClockInputReset::PauseChanged(next.paused))?;
                        }
                    } else if previous.speed != next.speed {
                        // The accepted change does not rescale earlier time or
                        // either held input. The new ratio starts at this cut.
                        offers.admit(
                            at,
                            suspended,
                            previous.at,
                            base_ratio * previous.speed,
                            Some(base_ratio * next.speed),
                            inputs.as_deref(),
                        )?;
                        offers.cutover = at;
                    }
                    world.publish_decision_clock(next.paused);
                    if reset_elapsed && !next.paused {
                        saves.resume_semantic_index();
                    }
                    Ok(())
                },
            )
            .await?;
        self.saves.signal_view();
        Ok(())
    }

    /// Reconcile the loaded hot state before accepting connections. When the
    /// operator configured new account access, save it with the body ownership
    /// before admission. Ordinary cold startup uses the background save queue.
    pub(crate) async fn initialize(
        &self,
        configured: Option<Arc<ConfiguredAccounts>>,
    ) -> Result<(), WorldError> {
        if let Some(presence) = &self.presence
            && !self.game.world.capture(NativeWorldSession::has_simulated_departure).await?
        {
            presence.enable_elapsed_exit()?;
        }
        let game = self.game.clone();
        let accept = self.saves.clone();
        let materials = if self.game.world.capture(NativeWorldSession::has_bound_material_gather).await? {
            Some(self.game.store.construction_materials(self.game.world_id(), None).await?)
        } else {
            None
        };
        let answer = move |question| {
            let game = game.clone();
            async move { game.answer_operation(question).await }
        };
        if let Some(accounts) = configured {
            let bindings = accounts.clone();
            let store = self.game.store.clone();
            let staging_store = store.clone();
            let language = self.game.language().cloned();
            self.game
                .world
                .execute_protected_then(
                    move |session| session.begin_configured_startup(materials, &bindings.owners),
                    answer,
                    move |output, budget| {
                        let RuntimeDirectOutput::Prepared(value) = output else {
                            unreachable!("startup cannot preview")
                        };
                        if !value.outcome().ok {
                            return Err(RuntimeError::application_refused(&value.outcome().code));
                        }
                        ProtectedGameplaySave::prepare(&value, &staging_store, budget)
                    },
                    || Ok(()),
                    move |save, prefix| -> ProtectedCommit<'_> {
                        Box::pin(async move {
                            let projection = accounts.projection(save, &store, language.as_deref());
                            let acknowledgement = store.commit_save(prefix, &[], &projection).await?;
                            save.record_commit(&projection.gameplay);
                            Ok(acknowledgement)
                        })
                    },
                    move |save| {
                        save.acknowledged(&accept);
                        Ok(())
                    },
                )
                .await?;
        } else {
            let prepare = self.saves.clone();
            self.game
                .world
                .execute_and_publish(
                    #[cfg(feature = "profile-campaign")]
                    openlegend_simulation::profile::sites::TURN_CLOCK,
                    move |session| Ok(ApplicationStart::Candidate(session.begin_startup_with_materials(materials)?)),
                    answer,
                    move |output, _| match output {
                        RuntimeDirectOutput::Prepared(product) if product.outcome().ok => {
                            prepare.stage(&product, None)
                        }
                        RuntimeDirectOutput::Prepared(product) => {
                            Err(RuntimeError::application_refused(&product.outcome().code))
                        }
                        RuntimeDirectOutput::Preview(_, _) => unreachable!("startup cannot preview"),
                    },
                    |fence, key, _| Ok(fence.settle(key, true)?),
                    move |save| accept.accept(save),
                )
                .await?;
        }
        if let Some(presence) = &self.presence {
            crate::embodiment::reconcile_startup(
                &self.game,
                &self.saves,
                presence,
                self.exit_grace,
            )
            .await?;
        }
        Ok(())
    }

    async fn advance(
        &self,
        clock: RuntimeClock,
        seconds: f64,
    ) -> Result<Option<Advance>, WorldError> {
        openlegend_simulation::profile_body!(
            CLOCK,
            {
                let game = self.game.clone();
                let prepare = self.saves.clone();
                let accept = self.saves.clone();
                let materials = self.game.ordinary_materials();
                let inputs = self.inputs.clone();
                let settlement = inputs
                    .as_ref()
                    .map(|_| Arc::new(Mutex::new(None::<InputSnapshot>)));
                let capture = settlement.clone();
                let recheck = inputs.clone();
                let review_inputs = inputs.clone();
                let review_snapshots = settlement.clone();
                let publication_inputs = recheck.clone().zip(settlement.clone());
                let advance = self.game.world.execute_and_publish(
                    #[cfg(feature = "profile-campaign")]
                    openlegend_simulation::profile::sites::TURN_CLOCK,
                    move |session| {
                        // Pause/speed can change while this caller waits for the turn.
                        let current = session.clock()?;
                        if current.paused || current.speed != clock.speed || current.at != clock.at
                        {
                            return Err(WorldError::ClockChanged);
                        }
                        let key = match (inputs, capture) {
                            (Some(inputs), Some(capture)) => {
                                let mut held = capture.lock().map_err(|_| HostError::Poisoned)?;
                                let mut snapshot = inputs.snapshot(session, current.at, current.at + seconds)?;
                                let values = snapshot.take();
                                // A refused begin drops the input proof before this world
                                // turn ends. A running candidate retains it until settlement.
                                let key = session.begin_authoritative_advance(seconds, 4096, values, materials)?;
                                *held = Some(snapshot);
                                key
                            }
                            _ => session.begin_authoritative_advance(seconds, 4096, Vec::new(), materials)?,
                        };
                        Ok(ApplicationStart::Candidate(key))
                    },
                    move |question| {
                        let game = game.clone();
                        async move { game.answer_operation(question).await }
                    },
                    move |output, budget| {
                        let RuntimeDirectOutput::Prepared(product) = output else {
                            unreachable!("advance cannot preview")
                        };
                        let result = product.outcome();
                        if !result.ok {
                            return Err(RuntimeError::application_refused(&result.code));
                        }
                        let accepted_at = product.progress().at;
                        let navigation_pending = result.code == "navigation-pending";
                        let deferred_routes = product.has_deferred_navigation();
                        let save = if product.is_read_only_navigation_wait() {
                            None
                        } else {
                            Some(prepare.stage_speech(
                                &product, None, None, crate::player_http::voices::Speaker::Activity,
                            )?)
                        };
                        Ok(Advance {
                            seconds: accepted_at - clock.at,
                            accepted_at,
                            navigation_pending,
                            deferred_routes,
                            save,
                            timed_reviews: stage_advance_inputs(
                                &product,
                                clock.at..clock.at + seconds,
                                review_inputs.as_deref(),
                                review_snapshots.as_deref(),
                                budget,
                            )?,
                        })
                    },
                    move |fence, key, staged| {
                        let active = staged.save.is_some();
                        match (recheck, settlement) {
                            (Some(inputs), Some(settlement)) if active => {
                                let held = settlement.lock().map_err(|_| HostError::Poisoned)?;
                                let snapshot = held.as_ref().expect("prepared input snapshot");
                                match inputs.accept_inputs(snapshot, || fence.settle(key, true)) {
                                    Ok(result) => Ok(result?),
                                    // The rejected offer owes time, but it did
                                    // not establish a world navigation wait.
                                    Err(AccessError::Changed) => Err(WorldError::ClockChanged),
                                    Err(error) => Err(error.into()),
                                }
                            }
                            _ => Ok(fence.settle(key, active)?),
                        }
                    },
                    move |staged| {
                        publish_accepted_inputs(
                            publication_inputs.as_ref(),
                            clock.at,
                            staged.accepted_at,
                            staged.timed_reviews.as_ref(),
                        )
                        .expect("accepted input publication owner");
                        accept.accept(staged.save.as_ref().expect("accepted clock has save input"))
                    },
                );
                let result = self.request_clock_publication(advance).await;
                #[cfg(feature = "profile-campaign")]
                if let Ok(Some(accepted)) = &result {
                    let mut observation = openlegend_simulation::profile_scope!(ACCEPTED);
                    if observation.is_observed() {
                        observation.work((accepted.seconds * 1_000_000.0) as u64);
                    }
                }
                result
            },
            WorldError::profile_outcome
        )
    }

    async fn request_clock_publication<T>(&self, advance: impl Future<Output = T>) -> T {
        tokio::pin!(advance);
        let mut publication = tokio::time::interval_at(Instant::now() + TICK_SLICE, IO_YIELD);
        publication.set_missed_tick_behavior(MissedTickBehavior::Skip);
        loop {
            tokio::select! {
                biased;
                result = &mut advance => return result,
                _ = publication.tick() => {
                    // The deadline can pass while another operation owns the turn.
                    // Keep requesting the next complete boundary until this offer settles.
                    // docs/limits/native-work.md#nw12
                    self.game.world.request_advance_publication();
                }
            }
        }
    }

    async fn advance_with_materials(
        &self,
        clock: RuntimeClock,
        seconds: f64,
    ) -> Result<Option<Advance>, WorldError> {
        // The ordinary candidate already rolled back before we wait here.
        // No earlier accepted time or input is lost when this attempt refuses.
        let material_revision = self.game.material_revision();
        let materials = self.game.store.construction_materials(self.game.world_id(), None).await?;
        let _protected = self.saves.enter_protected().await?;
        if self.game.material_revision() != material_revision {
            return Err(WorldError::ClockChanged);
        }
        let game = self.game.clone();
        let store = self.game.store.clone();
        let language = self.game.language().cloned();
        let staging_store = store.clone();
        let staging_saves = self.saves.clone();
        let accepted_saves = self.saves.clone();
        let material_authority = self.game.clone();
        let inputs = self.inputs.clone();
        let settlement = inputs.as_ref().map(|_| Arc::new(Mutex::new(None::<InputSnapshot>)));
        let capture = settlement.clone();
        let recheck = inputs.clone();
        let review_inputs = inputs.clone();
        let review_snapshots = settlement.clone();
        let publication_inputs = recheck.clone().zip(settlement.clone());
        let advance = self.game.world.execute_protected_then(
            move |session| begin_current_offer(session, clock, seconds, inputs, capture, Some(materials)),
            move |question| {
                let game = game.clone();
                async move { game.answer_operation(question).await }
            },
            move |output, budget| {
                let RuntimeDirectOutput::Prepared(product) = output else {
                    unreachable!("advance cannot preview")
                };
                let result = product.outcome();
                if !result.ok {
                    return Err(RuntimeError::application_refused(&result.code));
                }
                let bytes = product.material_acquisitions().len()
                    .checked_mul(std::mem::size_of::<Arc<ConstructionEffect>>())
                    .ok_or(openlegend_simulation::host::CapacityError)?;
                let custody = budget.reserve(bytes)?;
                let (save, wake, timed_reviews) = if product.protected_save().is_some() {
                    (
                        Some(ProtectedGameplaySave::prepare(&product, &staging_store, budget)?),
                        staging_saves.stage_schedule(&product)?,
                        stage_advance_inputs(
                            &product,
                            clock.at..clock.at + seconds,
                            review_inputs.as_deref(),
                            review_snapshots.as_deref(),
                            budget,
                        )?,
                    )
                } else {
                    (None, None, None)
                };
                Ok(ProtectedAdvance {
                    advance: Advance {
                        seconds: product.progress().at - clock.at,
                        accepted_at: product.progress().at,
                        navigation_pending: result.code == "navigation-pending",
                        deferred_routes: product.has_deferred_navigation(),
                        save: None,
                        timed_reviews,
                    },
                    save,
                    acquisitions: product.material_acquisitions().to_vec(),
                    wake,
                    _custody: custody,
                })
            },
            move || {
                if let (Some(inputs), Some(settlement)) = (recheck, settlement) {
                    let held = settlement.lock().map_err(|_| HostError::Poisoned)?;
                    let snapshot = held.as_ref().ok_or(HostError::Poisoned)?;
                    inputs.accept_inputs(snapshot, || ())?;
                }
                Ok(())
            },
            move |candidate, prefix| -> ProtectedCommit<'_> {
                Box::pin(async move {
                    let save = candidate.save.as_ref()
                        .ok_or(CommitError::RolledBack(StoreError::InvalidRecord))?;
                    let projection = MaterialGatherProjection {
                        store: &store,
                        gameplay: save.projection(&store, language.as_deref()),
                        acquisitions: &candidate.acquisitions,
                    };
                    let acknowledgement = store.commit_save(prefix, &[], &projection).await?;
                    save.record_commit(&projection.gameplay);
                    Ok(acknowledgement)
                })
            },
            move |candidate| {
                if !candidate.acquisitions.is_empty() {
                    material_authority.material_authority_changed();
                }
                publish_accepted_inputs(
                    publication_inputs.as_ref(),
                    clock.at,
                    candidate.advance.accepted_at,
                    candidate.advance.timed_reviews.as_ref(),
                )?;
                accepted_saves.accept_schedule(candidate.wake.as_ref());
                candidate.save.as_ref().ok_or(StoreError::InvalidRecord)?.acknowledged(&accepted_saves);
                Ok(())
            },
        );
        let result = self.request_clock_publication(advance).await;
        match result {
            Ok(Some(candidate)) => Ok(Some(candidate.advance)),
            Err(WorldError::Access(AccessError::Changed)
                | WorldError::Commit(CommitError::RolledBack(StoreError::StaleCut))) => {
                Err(WorldError::ClockChanged)
            }
            Ok(None) => Ok(None),
            Err(error) => Err(error),
        }
    }

    /// One loop offers time from a monotonic cursor and yields between
    /// catch-up publications. It must be joined before the save task drains.
    pub async fn run(&self, stop: watch::Receiver<bool>) -> Result<(), WorldError> {
        let started = Instant::now();
        let offered = self.suspension.clone();
        let sample = offered.subscribe();
        {
            let mut clock = self.elapsed.lock().map_err(|_| HostError::Poisoned)?;
            if clock.cutover <= started {
                clock.discard(started);
            }
        }
        // Sample suspension independently. An operation waiting for geometry
        // or the next accepted turn must not discard the elapsed time it owes.
        let mut sampler = tokio::task::JoinSet::new();
        sampler.spawn(async move {
            let mut next = tokio::time::interval_at(started + CADENCE, CADENCE);
            next.set_missed_tick_behavior(MissedTickBehavior::Skip);
            let mut previous = started;
            let mut suspended = Duration::ZERO;
            loop {
                next.tick().await;
                let now = Instant::now();
                let gap = now.saturating_duration_since(previous);
                previous = now;
                if gap > SUSPENDED_GAP {
                    suspended += gap;
                }
                if offered.send((now, suspended)).is_err() {
                    return;
                }
            }
        });
        let mut route = tokio::task::JoinSet::new();
        let result = self.run_offers(stop, sample, &mut route).await;
        // A deferred route holds the server while it awaits geometry. Join
        // its cancellation before the listener can release the world owner.
        route.shutdown().await;
        sampler.shutdown().await;
        result
    }

    fn route_ready(
        result: Result<Result<bool, WorldError>, tokio::task::JoinError>,
    ) -> Result<bool, WorldError> {
        match result.map_err(|_| HostError::WorkerFailed)? {
            Err(error) if error.is_admission_refusal() => Ok(false),
            other => other,
        }
    }

    async fn run_offers(
        &self,
        mut stop: watch::Receiver<bool>,
        mut sample: watch::Receiver<(Instant, Duration)>,
        route: &mut tokio::task::JoinSet<Result<bool, WorldError>>,
    ) -> Result<(), WorldError> {
        let mut more = false;
        let mut was_paused = true;
        let mut warming: Option<CancellationToken> = None;
        let mut background_route: Option<CancellationToken> = None;
        while !*stop.borrow() {
            if more {
                tokio::task::yield_now().await;
            } else {
                tokio::select! {
                    _ = stop.changed() => break,
                    _ = sample.changed() => (),
                    // Reuse the elapsed cursor as soon as a blocking answer
                    // arrives. Empty reads and refusals wait for the timer.
                    Some(result) = route.join_next(), if !route.is_empty() => {
                        background_route = None;
                        if !Self::route_ready(result)? {
                            continue;
                        }
                    }
                }
            }
            let (sampled_at, suspended) = *sample.borrow_and_update();
            let now = Instant::now();
            // A route or catch-up wake can beat the sampler after suspension.
            // Let it classify the gap before crediting time or held input.
            if now.saturating_duration_since(sampled_at) > SUSPENDED_GAP {
                more = false;
                continue;
            }
            let (clock, changed) = match self.clock_with_presence().await {
                Err(WorldError::Storage(StoreError::WriterUnavailable)
                    | WorldError::Access(AccessError::Busy | AccessError::Changed)
                    | WorldError::Commit(CommitError::RolledBack(StoreError::StaleCut | StoreError::Timeout | StoreError::Capacity))) => {
                    more = false;
                    continue;
                }
                Err(error) if error.is_admission_refusal() => {
                    more = false;
                    continue;
                }
                other => other?,
            };
            // Lab owns the limit of an explicitly controlled run.
            // A stopped interval never banks wall time for a later run.
            let remaining = if let Some(control)=self.lab.get().and_then(|weak|weak.upgrade()) {
                let bound=control.clock_offer(clock.at);
                if bound==Some(0.) {control.pause_finished_clock(self).await?;more=false;continue;}
                bound
            }else{None};
            let _ordinary = self.saves.enter_ordinary().await;
            let debt = {
                let mut offers = self.elapsed.lock().map_err(|_| HostError::Poisoned)?;
                // A protected clock commit may have passed this sample while it
                // waited for admission. Retry the existing wake without charging
                // that old cut against a newer rate or discarding its frontier.
                if offers.cutover > now {
                    more = true;
                    continue;
                }
                if clock.paused || changed {
                    offers.suspended = suspended;
                    offers.discard(now);
                    if clock.paused
                        && !was_paused
                        && let Some(inputs) = &self.inputs
                    {
                        inputs.exclude(ClockInputReset::PauseChanged(true))?;
                    }
                    was_paused = true;
                    more = false;
                    continue;
                }
                was_paused = false;
                offers.admit(
                    now,
                    suspended,
                    clock.at,
                    clock.speed * self.base_ratio,
                    None,
                    self.inputs.as_deref(),
                )?;
                offers.debt
            };
            more = false;
            if debt < 1e-6 {
                continue;
            }
            match self.saves.check_admission(now) {
                Err(WorldError::Storage(StoreError::WriterUnavailable)) => continue,
                other => other?,
            }
            let offer = debt.min(MAX_GAME_OFFER).min(remaining.unwrap_or(f64::MAX));
            let result = self.advance(clock, offer).await;
            drop(_ordinary);
            let result = match result {
                Err(WorldError::Simulation(error)) if error.construction_gather_needs_authority() => {
                    match self.advance_with_materials(clock, offer).await {
                        Err(WorldError::Storage(StoreError::Capacity)
                            | WorldError::Commit(CommitError::RolledBack(StoreError::Capacity))) => {
                            Err(HostError::Capacity.into())
                        }
                        result => result,
                    }
                }
                result => result,
            };
            let routes = match result {
                Err(WorldError::Simulation(error))
                    if let Some((controls, maximum)) = self.lab.get()
                        .and_then(|weak| weak.upgrade())
                        .zip(error.nourishment_hold_maximum()) =>
                {
                    controls.pause_for_value_conflict(self, maximum).await?;
                    more = false;
                    None
                }
                Ok(Some(advance)) => {
                    more = debt - advance.seconds >= 1e-6
                        && advance.seconds > 0.0 && !advance.navigation_pending;
                    (advance.deferred_routes || advance.navigation_pending)
                        .then_some(advance.navigation_pending)
                }
                Ok(None) => Some(true),
                Err(
                    WorldError::ClockChanged | WorldError::Storage(StoreError::WriterUnavailable),
                ) => None,
                Err(error) if error.is_admission_refusal() => None,
                Err(error) => return Err(error),
            };
            // A route may have finished during the advance. Reap it before
            // deciding whether the world wait needs to interrupt anything.
            if let Some(result) = route.try_join_next() {
                background_route = None;
                if Self::route_ready(result)? && routes == Some(true) {
                    // The timer may have checked the wait just before the
                    // answer arrived. Consume it before seeking another job.
                    more = true;
                    continue;
                }
            }
            if let Some(world_wait) = routes {
                if let Some(job) = warming.take() {
                    job.cancel();
                }
                // A world wait stops everyone's clock. Let an entity-only
                // search yield the builder between completed columns.
                if world_wait && let Some(job) = background_route.take() {
                    job.cancel();
                }
                if route.is_empty() {
                    let game = self.game.clone();
                    let background = (!world_wait).then(CancellationToken::new);
                    background_route = background.clone();
                    route.spawn(async move {
                        let ready = game.complete_route(background.clone()).await?;
                        if background.is_some_and(|signal| signal.is_cancelled()) {
                            // Re-read current authority after releasing the worker
                            // and cold builder, without waiting another clock tick.
                            return game.complete_route(None).await;
                        }
                        Ok(ready)
                    });
                }
            } else if route.is_empty() && self.game.spatial.renewal_pending() {
                let game = self.game.clone();
                let cancel = CancellationToken::new();
                warming = Some(cancel.clone());
                route.spawn(async move {
                    let _guard = cancel.clone().drop_guard();
                    let spatial = game.spatial.clone();
                    let budget = game.host.budget().clone();
                    // A failed warmup cannot decide gameplay. The actual
                    // ticket can always prepare matching columns on demand.
                    let _ = game
                        .host
                        .compute(move || spatial.renew(&budget, || cancel.is_cancelled()))
                        .await;
                    Ok(false)
                });
            }
        }
        Ok(())
    }
}
