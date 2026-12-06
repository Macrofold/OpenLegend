//! Build review and start share the same checked site and selected lots.
//! Neither preview nor starting the work installs any physical objects.
use super::*;
use crate::assembly::build::{self, Blueprint, CampBlueprints, Check, Selected};
use crate::construction_gather::ConstructionSite;

pub(super) struct PreparedAssembly {
    bounds: ConstructionSite,
    _geometry: ByteReservation,
}

fn selected<'a>(
    world: &'a crate::simulation::InstalledWorld,
    command: &NativeCommand,
) -> Option<(&'a CampBlueprints, &'a Blueprint)> {
    let NativeCommand::PlaceAssembly { plan, .. } = command else {
        return None;
    };
    let camp = world.retained.camp_blueprints.as_ref()?;
    Some((camp, camp.get(&plan.definition)?))
}

impl CommandCursor {
    pub(super) fn prepare_assembly(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let NativeCommand::PlaceAssembly { envelope, plan } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        if envelope.human_initiated != Some(true) {
            return Err(ExecutionError::UnsupportedFamily);
        }
        let installed = core.state.installed.clone();
        let Some((camp, blueprint)) = selected(&installed, &self.command) else {
            self.refuse(&installed.ordinary_actions.value().not_applicable);
            return Ok(false);
        };
        let builder = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        if !installed
            .retained
            .item_handling_read
            .can_handle(&builder.ordinary_body_profile().id)
        {
            self.refuse(&camp.messages.unavailable);
            return Ok(false);
        }
        let check = match Check::prepare(
            core,
            &envelope.actor_id,
            blueprint,
            plan,
            true,
            &self.budget,
        )? {
            Ok(check) => check,
            Err(cause) => {
                self.refuse(camp.messages.site_refusal(cause));
                return Ok(false);
            }
        };
        let bounds = check.bounds();
        let question = self.question(core, Phase::AssemblyGeometry)?;
        self.assembly = Some(PreparedAssembly {
            bounds,
            _geometry: check.write(question),
        });
        Ok(true)
    }

    pub(super) fn assembly_geometry(
        &mut self,
        core: &mut CoreMutation<'_>,
        answer: GeometryAnswers,
    ) -> Result<Progress, ExecutionError> {
        self.queries = None;
        let prepared = self.assembly.take().ok_or(ExecutionError::Invariant)?;
        let installed = core.state.installed.clone();
        let (camp, blueprint) =
            selected(&installed, &self.command).ok_or(ExecutionError::Invariant)?;
        let NativeCommand::PlaceAssembly { envelope, plan } = &self.command else {
            return Err(ExecutionError::Invariant);
        };
        if let Some(problem) = Check::problem(&camp.messages, &answer)? {
            // A refused site shares no clearance result with a player who
            // has no complete grant. The clear path checks the same grant
            // during material selection, without an extra pass.
            let authority = &core.journal.material_gather;
            let mut permitted = false;
            for grant in authority.hearth_grants() {
                core.journal.meters.charge(&[(WorkUnit::Candidates, 1)])?;
                if grant.permits_assembly(
                    &envelope.actor_id,
                    core.state.physical.header.sim_time,
                    &prepared.bounds,
                    blueprint.operations(),
                    blueprint.gate_family(),
                ) {
                    permitted = true;
                    break;
                }
            }
            self.refuse(if permitted {
                problem
            } else {
                &camp.messages.missing_grant
            });
            return self.drive(core, None);
        }
        let chosen = build::select(
            core,
            &envelope.actor_id,
            blueprint,
            &prepared.bounds,
            &self.budget,
        )?;
        let (lots, tool, grant, mut custody) = match chosen {
            Selected::Ready {
                lots,
                tool,
                grant,
                custody,
            } => (lots, tool, grant, custody),
            Selected::Grant => {
                self.refuse(&camp.messages.missing_grant);
                return self.drive(core, None);
            }
            Selected::Materials => {
                self.refuse(&camp.messages.materials);
                return self.drive(core, None);
            }
        };
        let builder = core
            .state
            .physical
            .entities
            .get(&envelope.actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let source = builder
            .supported_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        custody.resize(
            custody.bytes()
                + plan.heap_bytes().ok_or(ExecutionError::Capacity)?
                + source.surface_id.len()
                + prepared.bounds.surface_id.len()
                + envelope.id.len()
                + 384,
        )?;
        let work = build::Work {
            plan: plan.clone(),
            bounds: prepared.bounds,
            source,
            physical_life: builder
                .physical_life()
                .ok_or(ExecutionError::MissingActor)?,
            lots,
            tool,
        };
        self.action = Some(Action::place_assembly(
            envelope.id.clone(),
            work,
            grant,
            blueprint.work_seconds,
        ));
        self.action_storage = Some(custody);
        self.phase = Phase::Prepared;
        self.drive(core, None)
    }

    pub(super) fn prepare_assembly_view(
        &mut self,
        core: &CoreMutation<'_>,
    ) -> Result<(), ExecutionError> {
        let (_, blueprint) =
            selected(&core.state.installed, &self.command).ok_or(ExecutionError::Invariant)?;
        let custody = self
            .budget
            .reserve(size_of::<ActivityView>() + blueprint.action_label.storage_bytes())?;
        self.view = Some(ActivityView {
            name: blueprint.action_label.clone(),
            actor: None,
            tool: None,
            target: None,
            facts: Vec::new(),
            children: None,
            result: None,
        });
        self.view_reservation = Some(custody);
        Ok(())
    }

    pub(super) fn assembly_ready(
        &self,
        core: &CoreMutation<'_>,
    ) -> Result<Outcome, ExecutionError> {
        let (_, blueprint) =
            selected(&core.state.installed, &self.command).ok_or(ExecutionError::Invariant)?;
        let mut result = core
            .state
            .installed
            .ordinary_actions
            .value()
            .movement_completed
            .outcome(true);
        result.code = "construction-ready".into();
        result.message = blueprint.action_label.clone();
        Ok(result)
    }
}
