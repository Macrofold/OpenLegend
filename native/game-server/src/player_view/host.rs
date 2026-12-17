//! Join operational application facts and the selected accepted read. This
//! adapter cannot manufacture a grant or a missing gameplay product.

use super::*;
use crate::{
    authority::{Authority, AuthorizedScope, RequestScope},
    player_command::PlayerCommands,
    player_references::PlayerReferences,
    presence::Presence,
};
use openlegend_simulation::encoding::{json_record, sha256_hex};
use std::sync::LazyLock;

// A cold install starts new display counters even when the saved timeline is
// unchanged. A browser cannot reuse a page from the earlier server process.
static PLACE_VIEW_EPOCH: LazyLock<uuid::Uuid> = LazyLock::new(uuid::Uuid::new_v4);

pub(crate) struct ViewHostInput {
    pub(super) audience: Arc<AuthorizedScope>,
    access: PlayerAccess,
    checkpoint: Option<CheckpointContext>,
    pub(super) command_epoch: String,
    pub(super) command_stream: Option<String>,
    pub(super) maintenance_revision: u64,
    maintenance: Option<Arc<crate::operator_maintenance::Window>>,
    pub(crate) paused_stop: Option<PausedStop>,
    telemetry: Arc<ViewTelemetry>,
    custody: ByteReservation,
}

/// Receipt identity survives a replacement, but never a changed audience or grant.
pub(crate) fn recovery_identity(scope: &RequestScope) -> Result<RecoveryIdentity, ViewError> {
    let mut fields = serde_json::to_value(scope.recovery_fields()).map_err(ViewError::Encoding)?;
    let fields = fields.as_object_mut().ok_or(ViewError::Changed)?;
    fields.shift_remove("timelineId");
    Ok(RecoveryIdentity {
        recovery_scope: sha256_hex(json_record(fields).map_err(ViewError::Encoding)?.as_bytes()),
        timeline: scope.timeline_id.clone(),
    })
}

/// Read the live operation owners before projection. The application must
/// check the same grant and operational revision again at disclosure.
pub(crate) async fn capture_host(
    authority: &Authority,
    audience: Arc<AuthorizedScope>,
    commands: &PlayerCommands,
    presence: &Presence,
    telemetry: Arc<ViewTelemetry>,
    god_mode: bool,
    can_restart: bool,
    budget: &ByteBudget,
) -> Result<ViewHostInput, ViewError> {
    let scope = &audience.scope;
    if !scope.embodied() {
        return Err(ViewError::Changed);
    }
    let capacity = 8192_usize
        .checked_add(
            16 * (scope.account_id.len()
                + scope.actor_id.len()
                + scope.session_id.len()
                + scope.world_id.len()
                + scope.timeline_id.len()),
        )
        .ok_or(ViewError::Capacity)?;
    let custody = budget.reserve(capacity).map_err(|_| ViewError::Capacity)?;
    let access = authority
        .view_access(&audience)
        .map_err(|problem| ViewError::World(problem.into()))?;
    let key = scope.key().map_err(ViewError::Encoding)?;
    let private_draft_scope = sha256_hex(
        json_record(&scope.recovery_fields())
            .map_err(ViewError::Encoding)?
            .as_bytes(),
    );
    let can_load = audience.lab_permit().is_some();
    let checkpoint = if access.can_save && (can_load || can_restart) {
        Some(CheckpointContext {
            scope: key.clone(),
            recovery: recovery_identity(scope)?,
            can_load,
            can_restart: can_restart && !can_load,
        })
    } else {
        None
    };
    let controlled_elsewhere = !access.controlling
        && presence
            .controller_present(&scope.actor_id)
            .map_err(|problem| ViewError::World(problem.into()))?;
    let (command_epoch, maintenance_revision, maintenance) = commands.view_epoch().await;
    Ok(ViewHostInput {
        access: PlayerAccess {
            scope: key,
            private_draft_scope: private_draft_scope.clone(),
            command_recovery_scope: private_draft_scope,
            account_id: scope.account_id.clone(),
            actor_id: scope.actor_id.clone(),
            control_generation: scope.control_generation,
            controlling: access.controlling,
            controlled_elsewhere,
            can_manage_saves: access.can_save,
            can_retry_npc_replies: access.can_retry_npc_replies,
            can_pause_world: access.can_pause_world,
            time_speeds: (god_mode && access.can_create)
                .then(crate::control_format::speeds)
                .transpose()
                .map_err(ViewError::World)?,
            can_operate: access.can_operate,
            can_inspect_mind: (god_mode && access.can_inspect).then_some(true),
            can_inspect_intelligence: (god_mode && access.can_inspect).then_some(true),
            can_inspect_world: (god_mode && access.can_inspect).then_some(true),
            can_show_all_events: (god_mode && access.can_inspect).then_some(true),
            can_edit_person_memory: (god_mode && access.can_create).then_some(true),
            mode: if access.local {
                AuthenticationMode::Local
            } else {
                AuthenticationMode::Oidc
            },
        },
        checkpoint,
        command_epoch,
        command_stream: None,
        maintenance_revision,
        maintenance,
        paused_stop: None,
        telemetry,
        custody,
        audience,
    })
}

impl ViewHostInput {
    pub(super) fn controlling(&self) -> bool {
        self.access.controlling
    }
    pub(super) fn assemble(
        self,
        revision: u64,
        save_failed: bool,
        read: &RuntimePlayerRead,
        policy: &PlayerViewPolicy,
        references: &PlayerReferences<'_>,
    ) -> Result<ViewHostFacts, ViewError> {
        let input = read.view_source().map_err(runtime)?;
        let control = read.control_facts().map_err(runtime)?;
        let history_revision = format!("{}:{}", control.generation, input.history_order);
        let epoch = format!("{}:{}", control.generation, input.privacy_revision);
        let events_revision = format!("{history_revision}:{}", input.privacy_revision);
        let memory_revision =
            json_record(&(&epoch, input.memory_cut)).map_err(ViewError::Encoding)?;
        let disclosure = references
            .personal_source(&(
                "inventory-disclosure",
                input.inventory_inspection.as_ref(),
                input.privacy_revision,
                &epoch,
            ))
            .map_err(ViewError::Encoding)?;
        let milestones = policy
            .world
            .milestones
            .iter()
            .map(|milestone| Milestone {
                id: milestone.id.clone(),
                label: milestone.label.clone(),
                done: input.milestone_done(&milestone.id),
            })
            .collect();
        let telemetry = self.telemetry;
        let presentation_release_revision = self
            .access
            .can_manage_saves
            .then_some(input.presentation_release_revision.unwrap_or(0));
        let facts = ViewHostFacts {
            revision,
            access: self.access,
            checkpoint: self.checkpoint,
            command_epoch: self.command_epoch,
            command_stream: self.command_stream,
            base_ratio: policy.base_ratio(),
            persistence: if save_failed {
                PersistenceView {
                    status: PersistenceStatus::Error,
                    message: "Saving must recover before playing.".into(),
                }
            } else {
                PersistenceView {
                    status: PersistenceStatus::Saved,
                    message: "Progress saved automatically.".into(),
                }
            },
            inventory: InventoryReadRevision {
                bindings: input.inventory_revision,
                details: input.inventory_detail_revision,
                disclosure,
            },
            history: HistoryViewFacts {
                events_revision,
                revision: history_revision,
                epoch,
                memory_revision,
                plots_revision: input.plots_revision.to_string(),
                places_revision: format!(
                    "{}:{}:{}:{}",
                    *PLACE_VIEW_EPOCH,
                    control.generation,
                    input.places_revision,
                    input.place_note_revision,
                ),
                narrator: None,
            },
            paused_stop: self.paused_stop,
            weather: read.perception().map_err(runtime)?.weather.cloned(),
            maintenance: self.maintenance,
            presentation_release: None,
            presentation_release_revision,
            milestones,
            telemetry,
            custody: self.custody,
        };
        Ok(facts)
    }
}
