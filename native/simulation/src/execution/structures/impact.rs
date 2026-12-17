//! Actual contact updates one material and its finite physical aftermath.
use super::*;
use crate::{
    assembly::{Section, family::FamilyRules, impact::{Failure, Target}},
    commands::ActivityOutput,
    host::ByteReservation,
    state::Point,
    values::AttributeValue,
};

pub(crate) struct ImpactCompletion {
    pub root: String,
    pub part: String,
    pub location: Point,
    pub label: String,
    pub clause: String,
    pub definition: String,
    pub before: f64,
    pub after: f64,
    pub outputs: Vec<ActivityOutput>,
    pub _funding: ByteReservation,
}

impl CoreMutation<'_> {
    /// The accepted contact has one exact tool hold, target fence and settled
    /// geometry answer. All custody, collapse and grant effects share rollback.
    pub(crate) fn finish_structural_impact(
        &mut self, actor_id: &str, action_id: &str, failure: Option<Failure>, budget: &ByteBudget,
    ) -> Result<ImpactCompletion, ExecutionError> {
        let action = self.state.physical.entities.get(actor_id).and_then(|actor| actor.actor.as_ref())
            .and_then(|actor| actor.action.as_ref()).filter(|action| action.id == action_id)
            .ok_or(ExecutionError::Invariant)?;
        let work = action.boundary_impact.as_deref().ok_or(ExecutionError::Invariant)?;
        let target = Target::read(self.state, &work.intent.assembly_id, &work.intent.item_id)
            .ok_or(ExecutionError::Invariant)?;
        let profile = target.profile(&work.tool).ok_or(ExecutionError::Invariant)?;
        let next = (target.value - profile.impact).max(0.0);
        if (next == 0.0) != failure.is_some() {
            return Err(ExecutionError::Invariant);
        }
        let installed = self.state.installed.clone();
        let definition = installed.attributes.get(&target.integrity.id).ok_or(ExecutionError::Invariant)?.value();
        let family_id = &target.component.family().id;
        let role_key = crate::assembly::family::BoundaryRules::structural_role(target.role)
            .ok_or(ExecutionError::Invariant)?;
        let FamilyRules::Boundary(rules) = &installed.retained.structures.get(family_id)
            .ok_or(ExecutionError::Invariant)?.rules else { return Err(ExecutionError::Invariant); };
        let salvage = rules.salvage.outputs.get(role_key).ok_or(ExecutionError::Invariant)?;
        let output_bytes = if failure.is_none() { 0 } else {
            salvage.iter().try_fold(0usize, |sum, output|
                usize::try_from(output.quantity).ok().and_then(|quantity| {
                    sum.checked_add(quantity.checked_mul(
                        2 * size_of::<ActivityOutput>() + output.port.len() + output.definition.id.len() + 128,
                    )?)
                })).ok_or(ExecutionError::Capacity)?
        };
        let mut result = ImpactCompletion {
            _funding: budget.reserve(output_bytes.checked_add(
                3 * (target.root.id.len() + target.item.id.len() + target.law.label.len()
                    + target.law.past_tense.len() + definition.id.len()) + 256,
            ).ok_or(ExecutionError::Capacity)?)?,
            root: target.root.id.clone(),
            part: target.item.id.clone(),
            location: work.point.ok_or(ExecutionError::Invariant)?,
            label: target.law.label.clone(),
            clause: target.law.past_tense.clone(),
            definition: definition.id.clone(),
            before: target.value,
            after: next,
            outputs: Vec::new(),
        };
        let _fence_budget = budget.reserve(work.grant.id.len())?;
        let grant = work.grant.clone();
        let recovery = profile.recovery_seconds;
        self.journal.material_gather.record_gate(actor_id, &grant, budget)?;
        if let Some(failure) = &failure {
            for fence in failure.lowered.values().flatten() {
                self.journal.material_gather.record_gate(actor_id, fence, budget)?;
            }
        }

        self.physical().apply_ordinary_rate(&result.part, definition, next, false)?;
        if !self.state.physical.entities.get(&result.part).and_then(|part| part.attributes.as_ref())
            .and_then(|attributes| attributes.get(&definition.id))
            .is_some_and(|attribute| matches!(attribute.value, AttributeValue::Number(value) if value == next))
        {
            return Err(ExecutionError::Invariant);
        }
        if let Some(failure) = failure {
            let root = self.state.physical.entities.handle(&result.root).ok_or(ExecutionError::Invariant)?;
            let geometry = self.state.physical.structures.clone();
            let pile = self.prepare_drop_pile(&failure.site)?;
            self.capture_boundary_topology(root, geometry.clone())?;
            self.journal.material_gather.record_structural_retirement(actor_id, &result.root, &result.part, budget)?;
            result.outputs = self.destroy_boundary_part(&result.root, &result.part, &pile, salvage)?;
            for (lowered, fence) in &failure.lowered {
                if fence.is_some() {
                    self.journal.material_gather.record_structural_retirement(actor_id, &result.root, lowered, budget)?;
                }
                self.lower_boundary_part(&result.root, lowered, &pile)?;
            }
            let Some(Assembly::Boundary { parts, sections, gates, joints, lowered_ids, revision, .. }) =
                self.state.physical.entities.resolve_mut(root).and_then(|entity| entity.assembly.as_deref_mut())
            else { return Err(ExecutionError::Invariant); };
            let removed = |id: &str| id == result.part || failure.lowered.contains_key(id);
            parts.retain(|id, _| !removed(id));
            sections.retain(|_, section| !removed(match section {
                Section::Panel(section) | Section::AccessPanel(section) => &section.panel_id,
                Section::Gate(section) => &section.gate_id,
            }));
            gates.retain(|id, _| !removed(id));
            joints.retain(|_, joint| !removed(&joint.part_id) && !removed(&joint.support_id) && !removed(&joint.binding_id));
            lowered_ids.extend(failure.lowered.into_keys());
            lowered_ids.extend(result.outputs.iter().map(|output| output.item_id.clone()));
            *revision = successor(*revision)?;
            self.publish_structure_geometry(root, geometry)?;
        }
        if recovery > 0.0 {
            let now = self.state.physical.header.sim_time;
            self.physical().retain_combat_recovery(actor_id, now + recovery)?;
            crate::combat_encounters::recovery::arm(self, actor_id, false)?;
        }
        Ok(result)
    }
}
