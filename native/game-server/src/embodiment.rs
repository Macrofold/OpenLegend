//! Character control is an operational receipt with a native participation
//! transition. They use one protected prefix and one PostgreSQL transaction.

use crate::{
    authority::{
        AccessError, Authority, AuthorizedScope, Capability, ControlChange, ControlOperation,
        ControlRequest, DepartureControl, PendingExit, now_ms,
    },
    boot::CurrentServer,
    live_save::{LiveSaves, ProtectedGameplaySave},
    presence::{ControlPresence, Presence},
    store::{CommitError, OrdinaryProjection, PrefixProjection, StoreError, StoreResult},
    world::{ProtectedCommit, WorldError},
};
use openlegend_simulation::{
    commands::Outcome,
    host::ByteReservation,
    records::SaveRows,
    runtime::{
        NativeWorldSession, RuntimeDirectOutput, RuntimeError, RuntimeParticipation,
        RuntimeRestoredPlayer,
    },
    text::JsText,
};
use std::{sync::Arc, time::Duration};
use tokio_postgres::Transaction;
use uuid::Uuid;

struct PreparedControl {
    outcome: Outcome,
    save: Option<ProtectedGameplaySave>,
    _custody: ByteReservation,
}

struct ControlProjection<'a> {
    gameplay: OrdinaryProjection<'a>,
    operation: &'a HostParticipation,
}

impl PrefixProjection for ControlProjection<'_> {
    async fn before_records(
        &self,
        transaction: &Transaction<'_>,
        rows: &SaveRows,
        revision: u64,
    ) -> StoreResult<()> {
        self.gameplay
            .before_records(transaction, rows, revision)
            .await
    }

    async fn after_records(
        &self,
        transaction: &Transaction<'_>,
        rows: &SaveRows,
        revision: u64,
    ) -> StoreResult<()> {
        self.gameplay
            .after_records(transaction, rows, revision)
            .await?;
        self.operation.write(transaction).await
    }
}

pub(crate) enum EmbodimentChange {
    Replayed,
    Returned,
    Released,
    Refused {
        message: JsText,
        _custody: ByteReservation,
    },
}

pub(crate) async fn change(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    authority: &Arc<Authority>,
    authorized: &AuthorizedScope,
    request: ControlRequest,
    presence: &Arc<Presence>,
    grace: Duration,
) -> Result<EmbodimentChange, WorldError> {
    if authority.control_replayed(authorized, &request).await? {
        return Ok(EmbodimentChange::Replayed);
    }
    let barrier = saves.enter_protected().await?;
    if let Err(error) = authority.current_view(authorized, |_, _| ()) {
        // A duplicate may have committed between the read and acquiring
        // exclusive intake. Recheck only that race, outside the barrier.
        drop(barrier);
        if matches!(error, AccessError::Changed)
            && authority.control_replayed(authorized, &request).await?
        {
            return Ok(EmbodimentChange::Replayed);
        }
        return Err(error.into());
    }
    let scope = &authorized.scope;
    let exit = (request.operation == ControlOperation::Release).then(|| Exit::new(grace));
    let operation = match &exit {
        Some(exit) => RuntimeParticipation::BeginExit(exit.id.clone()),
        None => RuntimeParticipation::Return,
    };
    let release = exit.is_some();
    let (control, reserved_presence) = presence.fence_control(authorized, request)?;
    // The Lab tab controls the experiment. Its assigned person's physical
    // presence is an independent authoring choice and is saved in the world.
    if authority.is_lab() {
        let guard = authorized
            .lab_permit()
            .cloned()
            .ok_or(AccessError::Forbidden)?;
        let control = game
            .store
            .operational(move |tx| {
                Box::pin(async move {
                    guard.check().map_err(|_| StoreError::StaleCut)?;
                    control.write(tx).await?;
                    guard.check().map_err(|_| StoreError::StaleCut)?;
                    Ok(control)
                })
            })
            .await
            .map_err(WorldError::Commit)?;
        reserved_presence.confirmed(control)?;
        saves.signal_view();
        return Ok(if release {
            EmbodimentChange::Released
        } else {
            EmbodimentChange::Returned
        });
    }
    let host = HostParticipation::Browser {
        control,
        presence: reserved_presence,
        exit,
        owner: presence.clone(),
    };
    let candidate = apply(
        game,
        saves,
        scope.account_id.clone(),
        scope.actor_id.clone(),
        operation,
        host,
    )
    .await?;
    if !candidate.outcome.ok {
        return Ok(EmbodimentChange::Refused {
            message: candidate.outcome.message,
            _custody: candidate._custody,
        });
    }
    Ok(if release {
        EmbodimentChange::Released
    } else {
        EmbodimentChange::Returned
    })
}

/// A Lab operator can enter or leave the scene without claiming or releasing
/// tab control. The normal native writer saves the character's actual phase.
pub(crate) async fn lab_participation(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    authority: &Arc<Authority>,
    authorized: &Arc<AuthorizedScope>,
    presence: &Arc<Presence>,
    grace: Duration,
    expected_revision: u64,
    present: bool,
) -> Result<Outcome, WorldError> {
    let _barrier = saves.enter_protected().await?;
    authority.current(authorized, Capability::Create, true, |_, _| ())?;
    let exit = (!present).then(|| Exit::new(grace));
    let operation = match &exit {
        Some(exit) => RuntimeParticipation::BeginExit(exit.id.clone()),
        None => RuntimeParticipation::Return,
    };
    let host = HostParticipation::Lab {
        authority: authority.clone(),
        scope: authorized.clone(),
        presence: presence.clone(),
        expected_revision,
        exit,
    };
    let staged = apply(
        game,
        saves,
        authorized.scope.account_id.clone(),
        authorized.scope.actor_id.clone(),
        operation,
        host,
    )
    .await?;
    authority.current(authorized, Capability::Create, true, |_, _| ())?;
    Ok(staged.outcome)
}

/// Reconcile one due lost controller before the next clock offer. Ordinary
/// heartbeat renewals and clocks with no due presence do not take this lane.
pub(crate) async fn reconcile(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    presence: &Arc<Presence>,
    grace: Duration,
) -> Result<(), WorldError> {
    if !presence.departure_due()? && presence.elapsed_exit_due_revision()?.is_none() {
        return Ok(());
    }
    let _reconciliation = presence.reconcile_guard().await;
    while presence.departure_due()? {
        // A busy fence leaves this departure due. The clock preserves elapsed
        // time and retries before advancing the actor.
        let Some(control) = presence.fence_departure()? else {
            break;
        };
        let scope = control.page().cloned().expect("due page departure");
        if !control.selected().await? {
            presence.departure_finished(&scope)?;
            continue;
        }
        // The exact controller is already fenced. This optional selection read held neither
        // gameplay intake nor a native turn; the protected write repeats its identity.
        let _barrier = saves.enter_protected().await?;
        let candidate = begin_absence(game, saves, presence, control, Exit::new(grace)).await?;
        if !candidate.outcome.ok {
            // Gameplay already denies an otherwise current loss, e.g. a
            // body that ceased participating before this transport closed.
            presence.departure_finished(&scope)?;
        }
    }
    while let Some(revision) = presence.elapsed_exit_due_revision()? {
        let next = presence.next_elapsed_exit().await?;
        let Some(pending) = next else {
            if presence.elapsed_exit_checked_after(revision, None)? { return Ok(()); }
            continue;
        };
        if pending.deadline > now_ms() {
            if presence.elapsed_exit_checked_after(revision, Some(pending.deadline))? { return Ok(()); }
            continue;
        }
        let _barrier = saves.enter_protected().await?;
        if presence.elapsed_exit_due_revision()? != Some(revision) {
            continue;
        }
        let (account, actor, attempt) = (pending.account.clone(), pending.actor.clone(), pending.id.clone());
        if !game.world.capture(move |world| world.exit_attempt_current(&account, &actor, &attempt)).await? {
            // Returning while the read was pending is expected. The next preflight reads the
            // protected writer's current phase; do not depart the replacement participant.
            continue;
        }
        let operation = RuntimeParticipation::Depart(pending.id.clone());
        let candidate = apply(
            game,
            saves,
            pending.account.clone(),
            pending.actor.clone(),
            operation,
            HostParticipation::Elapsed(pending),
        )
        .await?;
        if !candidate.outcome.ok {
            return Err(StoreError::InvalidRecord.into());
        }
    }
    Ok(())
}

/// When ordinary time resumes, reconcile saved bodies once against current
/// controllers. The accepted writer owns each departure.
pub(crate) async fn reconcile_restored(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    presence: &Arc<Presence>,
    grace: Duration,
) -> Result<(), WorldError> {
    if !presence.restored_due()? {
        return Ok(());
    }
    let _reconciliation = presence.reconcile_guard().await;
    let _barrier = saves.enter_protected().await?;
    if !presence.restored_due()?
        || {
            let clock = game
            .world
            .capture(NativeWorldSession::clock)
            .await?;
            clock.manually_paused || clock.maintenance
        }
    {
        return Ok(());
    }
    let restored = game
        .world
        .capture(|session| session.restored_players(false))
        .await?;
    for player in restored.players {
        let Some(control) = presence.fence_unattended(player.actor, player.account)? else {
            continue;
        };
        let exit = Exit::restore(control.previous_attempt().await?, grace);
        let candidate = begin_absence(game, saves, presence, control, exit).await?;
        if !candidate.outcome.ok {
            return Err(StoreError::InvalidRecord.into());
        }
    }
    presence.restored_checked()?;
    Ok(())
}

/// Restore historical actor phases against today's operational authority
/// before opening a listener. Matching attempts keep both saved deadlines.
/// Unattended active players without an exit can still reconnect normally.
pub(crate) async fn reconcile_startup(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    presence: &Arc<Presence>,
    grace: Duration,
) -> Result<(), WorldError> {
    let restored = game
        .world
        .capture(|session| session.restored_players(true))
        .await?;
    if restored.players.is_empty() {
        return Ok(());
    }
    let (restored, current) = presence.restored_exit_attempts(restored).await?;
    if presence.is_lab() {
        if restored.players.iter().all(|player|player.exit_attempt.is_none()) && current.attempts.iter().all(Option::is_none) { return Ok(()); }
        // Native phases are part of the selected scenario. Recover their
        // original deadlines without reviving an exit from another timeline.
        let world = game
            .world
            .capture(|session| Ok(session.accepted_progress()?.world_id.to_owned()))
            .await?;
        game.store.operational(move |tx| Box::pin(async move {
            for (player, prior) in restored.players.iter().zip(&current.attempts) {
                if let Some(id) = &player.exit_attempt {
                    let prior = prior.as_ref().filter(|(saved, _)| saved == id).map(|(_, at)| *at);
                    let deadline: i64 = tx.query_opt("SELECT deadline FROM cognition_lab.departures WHERE world_id=$1 AND actor_id=$2 AND id=$3", &[&world,&player.actor,id]).await?
                        .map(|r|r.try_get(0)).transpose()?.or(prior).unwrap_or_else(|| Exit::new(grace).deadline);
                    tx.execute("INSERT INTO cognition_lab.departures(world_id,actor_id,id,deadline) VALUES($1,$2,$3,$4) ON CONFLICT DO NOTHING",
                        &[&world,&player.actor,id,&deadline]).await?;
                    crate::authority::apply_exit(tx,&world,&player.actor,Some((id,deadline))).await?;
                } else if prior.is_some() {
                    crate::authority::apply_exit(tx,&world,&player.actor,None).await?;
                }
            }
            Ok(())
        })).await.map_err(WorldError::Commit)?;
        return Ok(());
    }
    let mismatch = |saved: &RuntimeRestoredPlayer, current: &Option<(String, i64)>| {
        saved.exit_attempt.as_deref() != current.as_ref().map(|(id, _)| id.as_str())
    };
    if !restored
        .players
        .iter()
        .zip(&current.attempts)
        .any(|(saved, current)| mismatch(saved, current))
    {
        return Ok(());
    }
    // The startup publisher has not admitted any listener or clock callers.
    // Drain paused-startup writes now, only when a new protected change needs them.
    let _protected = saves.enter_protected().await?;
    for (player, prior) in restored.players.into_iter().zip(current.attempts) {
        if !mismatch(&player, &prior) {
            continue;
        }
        let control = presence
            .fence_unattended(player.actor, player.account)?
            .ok_or(StoreError::StaleCut)?;
        let exit = Exit::restore(prior, grace);
        let candidate = begin_absence(game, saves, presence, control, exit).await?;
        if !candidate.outcome.ok {
            return Err(StoreError::InvalidRecord.into());
        }
    }
    Ok(())
}

async fn begin_absence(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    presence: &Arc<Presence>,
    control: DepartureControl,
    exit: Exit,
) -> Result<PreparedControl, WorldError> {
    let operation = if control.page().is_some() {
        RuntimeParticipation::BeginExit(exit.id.clone())
    } else {
        RuntimeParticipation::ReconcileExit(exit.id.clone())
    };
    let account = control.account().to_owned();
    let actor = control.actor().to_owned();
    let host = HostParticipation::Loss {
        control,
        presence: presence.clone(),
        exit,
    };
    apply(game, saves, account, actor, operation, host).await
}

struct Exit {
    id: String,
    deadline: i64,
    previous: bool,
}

impl Exit {
    fn new(grace: Duration) -> Self {
        Self {
            id: Uuid::new_v4().to_string(),
            deadline: now_ms().saturating_add(grace.as_millis().try_into().unwrap_or(i64::MAX)),
            previous: false,
        }
    }

    fn restore(prior: Option<(String, i64)>, grace: Duration) -> Self {
        match prior {
            Some((id, deadline)) => Self {
                id,
                deadline,
                previous: true,
            },
            None => Self::new(grace),
        }
    }

    fn fields(&self) -> (&str, i64) {
        (self.id.as_str(), self.deadline)
    }
}

enum HostParticipation {
    Browser {
        control: ControlChange,
        presence: ControlPresence,
        exit: Option<Exit>,
        owner: Arc<Presence>,
    },
    Loss {
        control: DepartureControl,
        presence: Arc<Presence>,
        exit: Exit,
    },
    Lab {
        authority: Arc<Authority>,
        scope: Arc<AuthorizedScope>,
        presence: Arc<Presence>,
        expected_revision: u64,
        exit: Option<Exit>,
    },
    Elapsed(PendingExit),
}

impl HostParticipation {
    async fn write(&self, tx: &Transaction<'_>) -> StoreResult<()> {
        match self {
            Self::Browser { control, exit, .. } => {
                control.write(tx).await?;
                control
                    .write_exit(tx, exit.as_ref().map(Exit::fields))
                    .await
            }
            Self::Loss { control, exit, .. } => {
                control.write(tx, exit.fields(), exit.previous).await
            }
            Self::Lab {
                authority,
                scope,
                exit,
                ..
            } => {
                authority
                    .current(scope, Capability::Create, true, |_, _| ())
                    .map_err(|_| StoreError::StaleCut)?;
                crate::authority::assert_saved_grant(tx, &scope.scope, "create").await?;
                let fields = &scope.scope;
                if let Some(exit) = exit {
                    tx.execute("INSERT INTO cognition_lab.departures(world_id,actor_id,id,deadline) VALUES($1,$2,$3,$4)",
                        &[&fields.world_id,&fields.actor_id,&exit.id,&exit.deadline]).await?;
                }
                crate::authority::apply_exit(
                    tx,
                    &fields.world_id,
                    &fields.actor_id,
                    exit.as_ref().map(Exit::fields),
                )
                .await?;
                authority
                    .current(scope, Capability::Create, true, |_, _| ())
                    .map_err(|_| StoreError::StaleCut)
            }
            Self::Elapsed(attempt) => attempt.validate(tx).await,
        }
    }

    fn confirmed(self) -> Result<(), AccessError> {
        match self {
            Self::Browser {
                control,
                presence,
                exit,
                owner,
            } => {
                presence.confirmed(control)?;
                if let Some(exit) = exit {
                    owner.installed_exit(exit.deadline)?;
                }
            }
            Self::Loss {
                control,
                presence,
                exit,
            } => {
                if let Some(scope) = control.page() {
                    presence.departure_finished(scope)?;
                }
                presence.installed_exit(exit.deadline)?;
            }
            Self::Lab { presence, exit, .. } => {
                if let Some(exit) = exit {
                    presence.installed_exit(exit.deadline)?;
                }
            }
            Self::Elapsed(_) => {}
        }
        Ok(())
    }
}

async fn apply(
    game: &Arc<CurrentServer>,
    saves: &Arc<LiveSaves>,
    account: String,
    actor: String,
    operation: RuntimeParticipation,
    host: HostParticipation,
) -> Result<PreparedControl, WorldError> {
    let expected = match &host {
        HostParticipation::Lab {
            expected_revision, ..
        } => Some(*expected_revision),
        _ => None,
    };
    let host = Arc::new(host);
    let write = host.clone();
    let provider = game.clone();
    let language = game.language().cloned();
    let store = game.store.clone();
    let candidate_store = store.clone();
    let settled_saves = saves.clone();
    game.world
        .execute_protected_then(
            move |world| world.begin_participation_direct(&account, actor, operation, expected),
            move |question| {
                let provider = provider.clone();
                async move { provider.answer_operation(question).await }
            },
            move |output, budget| {
                let RuntimeDirectOutput::Prepared(product) = output else {
                    unreachable!("participation does not preview")
                };
                let outcome = product.outcome();
                let save = outcome
                    .ok
                    .then(|| ProtectedGameplaySave::prepare(&product, &candidate_store, budget))
                    .transpose()?;
                let bytes = openlegend_simulation::encoding::json_record_len(outcome)
                    .map_err(RuntimeError::application_refused)?
                    .checked_mul(3)
                    .and_then(|size| size.checked_add(std::mem::size_of::<PreparedControl>()))
                    .ok_or_else(|| RuntimeError::application_refused(StoreError::Capacity))?;
                Ok(PreparedControl {
                    outcome: outcome.clone(),
                    save,
                    _custody: budget.reserve(bytes)?,
                })
            },
            || Ok(()),
            move |candidate, prefix| -> ProtectedCommit<'_> {
                Box::pin(async move {
                    let save = candidate.save.as_ref().ok_or(CommitError::RolledBack(
                        StoreError::DerivedProjectionRequired,
                    ))?;
                    let projection = ControlProjection {
                        gameplay: save.projection(&store, language.as_deref()),
                        operation: &write,
                    };
                    let acknowledgement = store.commit_save(prefix, &[], &projection).await?;
                    save.record_commit(&projection.gameplay);
                    Ok(acknowledgement)
                })
            },
            move |candidate| {
                Arc::try_unwrap(host)
                    .map_err(|_| AccessError::Availability)?
                    .confirmed()?;
                candidate
                    .save
                    .as_ref()
                    .ok_or(StoreError::InvalidRecord)?
                    .acknowledged(&settled_saves);
                Ok(())
            },
        )
        .await?
        .ok_or(AccessError::Changed.into())
}
