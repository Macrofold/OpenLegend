//! Fresh selected evidence authorizes exactly the first transport poll.

use super::{HostedWorld, NpcDisclosure, NpcDisclosureTurn, WorldError};
use openlegend_simulation::runtime::{
    NativeWorldSession, RuntimeActivityLearning, RuntimeConsolidationTicket, RuntimeError,
    RuntimeMaintenancePublication, RuntimeMaintenanceRead, RuntimeMemoryIndex, RuntimeMethodIndex, RuntimeNpcConsumer,
    RuntimeNpcRead, RuntimeReflectionTicket,
};
use openlegend_world_host::pool::HostError;
use std::sync::{TryLockError, atomic::Ordering};

impl NpcDisclosureTurn<'_> {
    pub(crate) fn disclose_reflection(
        self,
        ticket: &RuntimeReflectionTicket,
        workspace_revision: Option<u64>,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            ticket.actor_id(),
            ["reflection-source-changed", "reflection-lease-closed"],
            |world| match workspace_revision {
                Some(revision) => world.reflection_workspace_publication(ticket, revision),
                None => world.reflection_publication(ticket),
            },
            start,
        )
    }

    pub(crate) fn disclose_activity_learning(
        self,
        read: &RuntimeActivityLearning,
        admission: &RuntimeMaintenanceRead,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            read.actor_id()?,
            [
                "activity-learning-source-changed",
                "activity-learning-lease-closed",
            ],
            |world| world.activity_learning_publication(read, admission),
            start,
        )
    }

    pub(crate) fn disclose_consolidation(
        self,
        ticket: &RuntimeConsolidationTicket,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            ticket.actor_id(),
            ["consolidation-source-changed", "consolidation-lease-closed"],
            |world| world.consolidation_publication(ticket),
            start,
        )
    }

    pub(crate) fn disclose_memory_index(
        self,
        read: &RuntimeMemoryIndex,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            read.actor_id(),
            ["memory-index-source-changed", "memory-index-lease-closed"],
            |world| world.memory_index_publication(read),
            start,
        )
    }

    pub(crate) fn disclose_method_index(
        self,
        read: &RuntimeMethodIndex,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            read.actor_id(),
            ["method-index-source-changed", "method-index-lease-closed"],
            |world| world.method_index_publication(read),
            start,
        )
    }

    pub(crate) fn disclose_memory_query(
        self,
        read: &RuntimeNpcRead,
        consumer: RuntimeNpcConsumer,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        self.world.disclose_personal(
            read.decision_origin().actor_id,
            ["memory-query-source-changed", "memory-query-lease-closed"],
            |world| world.npc_memory_query_publication(read, consumer),
            start,
        )
    }
}

impl HostedWorld {
    /// Wait without a world turn or SQL transaction for a pending edit to
    /// commit or roll back. This is only a wakeup, never a publication grant.
    pub(crate) async fn wait_for_source_edit(&self, actor: &str) -> Result<(), WorldError> {
        loop {
            // Subscribe before checking so a finishing edit cannot be missed.
            let finished = self.source_edit_finished.notified();
            if !self.pending_source_edits.lock().map_err(|_| HostError::Poisoned)?.contains(actor) {
                return Ok(());
            }
            finished.await;
        }
    }

    /// The accepted native changes invalidate the batch's exact sources
    /// independently of the session lock. SQL publication cannot wait for a
    /// world turn or interpret ordinary concurrent movement as withdrawal.
    pub(crate) fn method_index_current(&self, read: &RuntimeMethodIndex) -> bool {
        !self.closing.load(Ordering::Acquire)
            && read.sources_current()
            && self.pending_source_edits.lock().is_ok_and(|pending| !pending.contains(read.actor_id()))
    }

    /// Recheck the optional query cache while its transaction can still roll
    /// back. This only tries the native read and never waits for a world turn.
    pub(crate) fn memory_query_current(
        &self,
        read: &RuntimeNpcRead,
        consumer: RuntimeNpcConsumer,
    ) -> bool {
        matches!(
            self.disclose_personal(
                read.decision_origin().actor_id,
                ["memory-query-source-changed", "memory-query-lease-closed"],
                |world| world.npc_memory_query_publication(read, consumer),
                || (),
            ),
            Ok(Ok(()))
        )
    }

    fn disclose_personal(
        &self,
        actor: &str,
        [changed, closed]: [&'static str; 2],
        publication: impl FnOnce(
            &NativeWorldSession,
        ) -> Result<Option<RuntimeMaintenancePublication>, RuntimeError>,
        start: impl FnOnce(),
    ) -> Result<Result<(), NpcDisclosure>, WorldError> {
        let world = self;
        if world.closing.load(Ordering::Acquire) {
            return Err(HostError::Closed.into());
        }
        let pending = world
            .pending_source_edits
            .lock()
            .map_err(|_| HostError::Poisoned)?;
        if pending.contains(actor) {
            return Ok(Err(NpcDisclosure::Refused("source-edit-pending")));
        }
        let session = match world.session.try_lock() {
            Ok(session) => session,
            Err(TryLockError::WouldBlock) => return Ok(Err(NpcDisclosure::Busy)),
            Err(TryLockError::Poisoned(_)) => return Err(HostError::Poisoned.into()),
        };
        let Some(lease) = publication(&session)? else {
            return Ok(Err(NpcDisclosure::Refused(changed)));
        };
        if !lease.is_current() {
            return Ok(Err(NpcDisclosure::Refused(closed)));
        }
        start();
        drop(lease);
        Ok(Ok(()))
    }
}
