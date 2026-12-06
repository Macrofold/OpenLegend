//! The installed injury calculation is shared by attack review and impact.
use crate::body::{ScarEffect, scar_factor};
use crate::execution::ExecutionError;
use crate::install::ItemDefinitionRead;
use crate::simulation::InstalledWorld;
use crate::state::Entity;

/// The shooter's current strength for a weapon preview or a committed release.
pub(crate) fn projectile_outgoing(
    installed: &InstalledWorld,
    source: &Entity,
    at: f64,
    tool: &ItemDefinitionRead,
) -> f64 {
    outgoing_scar(installed, source)
        * super::regional::exertion(installed, source, at, tool.equipment_ports().unwrap_or_default())
}

pub(super) fn outgoing_scar(installed: &InstalledWorld, source: &Entity) -> f64 {
    scar_factor(
        installed.body_policy.as_ref().map(|policy| policy.value()),
        source,
        ScarEffect::OutgoingInjury,
    )
}

/// Individual factors also bind a reviewed commitment. Two changes that happen
/// to cancel arithmetically do not preserve consent to the original attack.
#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct ContactInjury {
    pub outgoing: f64,
    pub susceptibility: f64,
    pub incoming: f64,
}

impl ContactInjury {
    pub(crate) fn read(
        installed: &InstalledWorld,
        source: &Entity,
        target: &Entity,
    ) -> Result<Self, ExecutionError> {
        let body = target
            .actor
            .as_ref()
            .and_then(|actor| actor.body.as_ref())
            .ok_or(ExecutionError::MissingBody)?;
        let policy = installed.body_policy.as_ref().map(|policy| policy.value());
        Ok(Self {
            outgoing: outgoing_scar(installed, source),
            susceptibility: body.susceptibility.injury,
            incoming: scar_factor(policy, target, ScarEffect::IncomingInjury),
        })
    }

    pub(crate) fn maximum(self, damage: f64) -> f64 {
        damage * self.outgoing * self.susceptibility * self.incoming
    }

    /// Pre-guard melee damage with the attacker's current regional wound effects.
    pub(crate) fn at_impact(
        self,
        strike: super::ContactRead<'_>,
        timed_factor: f64,
        installed: &InstalledWorld,
        source: &Entity,
        at: f64,
    ) -> f64 {
        self.maximum(strike.wound_adjusted_damage(installed, source, at) * timed_factor)
    }
}
