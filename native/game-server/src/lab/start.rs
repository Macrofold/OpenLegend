//! Materialize a new source as a named native scenario. The ordinary checkpoint
//! confirmation, pre-load save, receipt and runtime replacement perform the load.
use super::{
    LabError, LabOperator, LabRuntime,
    prepare::{self, Source},
    scenario::Snapshot,
};
use crate::{
    authority::{Capability, assert_saved_grant},
    creation::bundle::Bundle,
    store::{StoreError, checkpoint::exchange::private_stage},
};
use std::path::{Path, PathBuf};
use uuid::Uuid;

pub(super) async fn prepare(
    lab: &LabRuntime,
    op: &LabOperator,
    id: Uuid,
    source: Source,
) -> Result<LabOperator, LabError> {
    let (_files, root) = lab.checkpoints.hold_files().await;
    let id = id.to_string();
    let target = root.join(&id);
    let world = op.scope.scope.world_id.clone();
    if tokio::fs::try_exists(&target).await? {
        let (db, dir, key, selected) = (
            lab.game.store.clone(),
            target.clone(),
            id.clone(),
            world.clone(),
        );
        let known = tokio::task::spawn_blocking(move || {
            db.transfer_scenario_files(&dir, None, &selected, &key)
        })
        .await??;
        if Some(known.snapshot.namespace) != lab.game.store.scenario_namespace()
            || !known.snapshot.source_start
            || (source == Source::Game) != known.snapshot.origin.is_some()
        {
            return Err(StoreError::StaleCut.into());
        }
        let approved = op.for_source(known.snapshot.origin.as_ref()).await?;
        tokio::fs::File::open(root).await?.sync_all().await?;
        lab.game
            .store
            .complete_checkpoint_assets(&world, &id)
            .await?;
        return Ok(approved);
    }
    let root_copy = root.to_owned();
    let stage = tokio::task::spawn_blocking(move || private_stage(&root_copy)).await??;
    let result = materialize(lab, op, root, &stage, &target, &id, source).await;
    let _ = tokio::fs::remove_dir_all(stage).await;
    result
}

async fn materialize(
    lab: &LabRuntime,
    op: &LabOperator,
    root: &Path,
    stage: &Path,
    target: &Path,
    id: &str,
    source: Source,
) -> Result<LabOperator, LabError> {
    let host = lab.setup.0.upgrade().ok_or(StoreError::Cancelled)?;
    let startup = &lab.setup.1;
    let (input, installation, origin, label) = match source {
        Source::Opening => {
            let checksum = std::env::var("OPEN_LEGEND_LAB_OPENING_SHA256")?;
            let store = lab.game.store.clone();
            let path = host.release.join("opening.json");
            let bundle = tokio::task::spawn_blocking(move || Bundle::open(&store, path, &checksum))
                .await??;
            if bundle.account() != op.scope.scope.account_id
                || bundle.actor() != op.scope.scope.actor_id
            {
                return Err(StoreError::Cancelled.into());
            }
            (
                bundle.checkpoint_directory(),
                bundle.prepare(&lab.game.store).await?,
                None,
                "Reviewed opening",
            )
        }
        Source::Game => {
            for capability in [Capability::Play, Capability::Inspect, Capability::Save] {
                op.host
                    .host
                    .current(&op.host.scope, capability, false, |_, _| ())?;
            }
            let host_scope = op.host.scope.scope.clone();
            if host_scope.actor_id != op.scope.scope.actor_id
                || host_scope.account_id != op.scope.scope.account_id
            {
                return Err(StoreError::Cancelled.into());
            }
            let raw = Uuid::new_v4().to_string();
            let (installation, proof) =
                prepare::read_snapshot(&host, startup, stage.to_owned(), raw.clone(), host_scope)
                    .await?;
            (
                stage.join(raw),
                installation,
                Some(proof),
                "Paused game snapshot",
            )
        }
    };
    let world = op.scope.scope.world_id.clone();
    if installation.head.world_id != world {
        return Err("The selected source belongs to a different native world".into());
    }
    let approved = op.for_source(origin.as_ref()).await?;
    let grants = (source == Source::Opening).then_some(installation.construction_grants);
    startup
        .validate_first_opening(
            &host.release,
            installation.opening,
            op.scope.scope.account_id.clone(),
            op.scope.scope.actor_id.clone(),
            grants,
        )
        .await?;
    drop(installation.history);
    let namespace = lab
        .game
        .store
        .scenario_namespace()
        .ok_or(StoreError::InvalidRecord)?;
    let scope = op.scope.scope.clone();
    let snapshot = lab
        .game
        .store
        .operational(move |tx| {
            Box::pin(async move {
                assert_saved_grant(tx, &scope, "save").await?;
                Snapshot::starting(tx, namespace, origin).await
            })
        })
        .await?;
    let sequence = lab
        .game
        .store
        .claim_scenario_start(root.to_owned(), world.clone(), id)
        .await?;
    let staged = stage.to_path_buf();
    let writer = lab.game.store.clone();
    let selected = world.clone();
    let key = id.to_owned();
    let result = async {
        let generated = tokio::task::spawn_blocking(move || {
            let child = private_stage(&staged)?;
            writer
                .write_scenario_start(&input, &child, snapshot, &selected, &key, label, sequence)?;
            Ok::<PathBuf, StoreError>(child)
        })
        .await??;
        approved.publish_scenario(generated, target, None).await?;
        lab.game
            .store
            .complete_checkpoint_assets(&world, id)
            .await?;
        Ok::<_, LabError>(approved)
    }
    .await;
    if result.is_err() && !tokio::fs::try_exists(target).await? {
        let _ = lab
            .game
            .store
            .release_checkpoint_assets(&world, id, true)
            .await;
    }
    result
}
