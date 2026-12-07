//! The ordered stream owns interest in one optional audience snapshot. Its
//! physical views do not wait for this worker or its PostgreSQL connection.
use super::{AuthorizedScope, Views, REQUEST_TIMEOUT};
use crate::{player_view::{PresentationPermission, ViewTelemetry}, store::NarrationBanner};
use std::{sync::Arc, time::Duration};
use tokio::sync::{broadcast, watch};

#[derive(Clone)]
struct Target {
    scope: Arc<AuthorizedScope>,
    history_epoch: String,
}

impl Target {
    fn matches(&self, scope: &AuthorizedScope, epoch: &str) -> bool {
        self.scope.scope == scope.scope && self.history_epoch == epoch
    }
}

pub(super) struct Prepared {
    target: Target,
    pub(super) telemetry: Arc<ViewTelemetry>,
    pub(super) narrator: Option<Arc<NarrationBanner>>,
    pub(super) artwork: Option<PresentationPermission>,
}

#[derive(Clone)]
pub(super) struct Feed {
    target: watch::Sender<Target>,
    ready: watch::Receiver<Option<Arc<Prepared>>>,
    pub(super) revision: watch::Receiver<u64>,
}

impl Feed {
    pub(super) fn start(views: Arc<Views>, scope: Arc<AuthorizedScope>, epoch: &str) -> Self {
        let (target, selected) = watch::channel(Target { scope, history_epoch: epoch.to_owned() });
        let (result, ready) = watch::channel(None);
        let (updated, revision) = watch::channel(0);
        tokio::spawn(run(views, selected, result, updated));
        Self { target, ready, revision }
    }

    pub(super) fn for_view(&self, scope: &Arc<AuthorizedScope>, epoch: &str) -> Option<Arc<Prepared>> {
        if !self.target.borrow().matches(scope, epoch) {
            self.target.send_replace(Target { scope: scope.clone(), history_epoch: epoch.to_owned() });
        }
        self.ready.borrow().as_ref()
            .filter(|prepared| prepared.target.matches(scope, epoch))
            .cloned()
    }
}

async fn run(
    views: Arc<Views>,
    mut selected: watch::Receiver<Target>,
    ready: watch::Sender<Option<Arc<Prepared>>>,
    updated: watch::Sender<u64>,
) {
    let mut stop = views.stop.clone();
    let mut changes = views.routes.game.store.presentation_changes();
    // The installed catalog is immutable for this listener. Retain a grant
    // only for the selected scope and compare the exact release per frame.
    let mut asset = None::<(Target, Option<PresentationPermission>)>;
    while !*stop.borrow() && selected.has_changed().is_ok() {
        let target = selected.borrow_and_update().clone();
        if asset.as_ref().is_some_and(|(prior, _)| {
            !prior.matches(&target.scope, &target.history_epoch)
        }) {
            asset = None;
        }
        let prepared = async {
            let _lane = views.optional_lane.lock().await;
            // SQL starts after these notices. Later commits stay eligible to
            // trigger one more scoped read, including after channel overflow.
            changes = changes.resubscribe();
            let game = &views.routes.game;
            let scope = &target.scope.scope;
            let result = game.store.player_view_input(scope.clone(), views.display).await;
            let mut failed = result.is_err();
            let (telemetry, narrator) = match result {
                Ok((telemetry, mut narrator)) => {
                    let narrator = narrator.take().and_then(|mut banner| {
                        let references = views.routes.references.scoped(scope).ok()?;
                        banner.project(&scope.actor_id, &references).ok()?;
                        Some(Arc::new(banner))
                    });
                    (Arc::new(telemetry), narrator)
                }
                Err(_) => (views.unavailable_telemetry.clone()?, None),
            };
            if asset.is_none() {
                let selected = match game.installed_assets() {
                    Some(installed) => {
                        let release = installed.release().clone();
                        match game.store.permit_presentation_release(scope.account_id.clone(), release.clone()).await {
                            Ok(Some(_)) => serde_json::value::to_raw_value(&release).ok().map(|raw| {
                                PresentationPermission { release, encoded: Arc::from(raw) }
                            }),
                            Ok(None) => None,
                            Err(_) => {
                                failed = true;
                                return Some((telemetry, narrator, None, failed));
                            }
                        }
                    }
                    None => None,
                };
                asset = Some((target.clone(), selected));
            }
            let artwork = asset.as_ref().and_then(|(_, artwork)| artwork.clone());
            Some((telemetry, narrator, artwork, failed))
        };
        let result = tokio::select! {
            biased;
            _ = stop.changed() => break,
            update = selected.changed() => {
                if update.is_err() { break; }
                continue;
            },
            result = tokio::time::timeout(REQUEST_TIMEOUT, prepared) => result.ok().flatten(),
        };
        let result = if views.routes.authority.current_view(&target.scope, |_, _| ()).is_ok() {
            result
        } else {
            asset = None;
            None
        };
        let (telemetry, narrator, artwork, failed) = match result {
            Some(value) => value,
            None => match views.unavailable_telemetry.clone() {
                Some(value) => (value, None, asset.as_ref().and_then(|(_, artwork)| artwork.clone()), true),
                None => break,
            },
        };
        let next = Arc::new(Prepared { target: target.clone(), telemetry, narrator, artwork });
        if ready.send_if_modified(|current| {
            if current.as_ref().is_some_and(|prior| {
                prior.target.matches(&next.target.scope, &next.target.history_epoch)
                    && prior.telemetry.ai == next.telemetry.ai
                    && prior.narrator == next.narrator
                    && prior.artwork.as_ref().map(|value| &value.release)
                        == next.artwork.as_ref().map(|value| &value.release)
            }) {
                false
            } else {
                *current = Some(next);
                true
            }
        }) {
            updated.send_modify(|revision| *revision += 1);
        }
        tokio::select! {
            biased;
            _ = stop.changed() => break,
            result = selected.changed() => if result.is_err() { break; },
            open = changed_for(&mut changes, &target.scope.scope.actor_id) => if !open { break; },
            _ = tokio::time::sleep(Duration::from_secs(5)), if failed => {},
        }
    }
}

async fn changed_for(changes: &mut broadcast::Receiver<Option<Arc<str>>>, actor: &str) -> bool {
    loop {
        match changes.recv().await {
            Ok(Some(changed)) if changed.as_ref() != actor => continue,
            Ok(_) | Err(broadcast::error::RecvError::Lagged(_)) => return true,
            Err(broadcast::error::RecvError::Closed) => return false,
        }
    }
}
