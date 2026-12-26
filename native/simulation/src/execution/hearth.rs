//! Completion uses the ordinary physical writer and custody debit. The
//! construction effect is staged before the new piece becomes accepted. It
//! faces the place its builder stood, so its working side is the open one.
//! A wall section has no working side. Whatever adds or removes one publishes the
//! next shared cut of all walls in the same step (`publish_walls`).
use super::*;
use crate::assembly::scene::StructureScene;
use crate::hearth::{Definition, PlacedHearth, WALL, wall::Walls};
use crate::install::InstallError;
use crate::state::{BodyProfile, Entity, EntitySpatial, Heat, SurfacePoint};

impl CoreMutation<'_> {
    pub(crate) fn place_cold_hearth(
        &mut self,
        actor_id: &str,
        definition: &Definition,
    ) -> Result<String, ExecutionError> {
        let state = &mut self.state.physical;
        let budget = self.journal.physical.budget.clone();
        let id = state
            .identity
            .allocate_entity(
                if definition.holds_fire() { "hearth" } else { definition.entity_kind() },
                |id| state.entities.get(id).is_some(),
            )?
            .id;
        let action = state
            .entities
            .get(actor_id)
            .and_then(|entity| entity.actor.as_ref())
            .and_then(|actor| actor.action.as_ref())
            .ok_or(ExecutionError::MissingActor)?;
        let work = action
            .hearth_work
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let _guard = budget.reserve(
            1024 + 2 * id.len()
                + actor_id.len()
                + action.id.len()
                + work.definition.id.len()
                + work.definition.digest.len()
                + work.site.surface_id.len()
                + definition.name.storage_bytes()
                + definition.description.storage_bytes()
                + definition.appearance.as_deref().map_or(0, str::len),
        )?;
        self.journal.material_gather.record_hearth(
            actor_id,
            state.header.sim_time,
            action,
            &id,
            definition,
            &budget,
        )?;
        let placed = PlacedHearth {
            definition: work.definition.clone(),
            actor_id: actor_id.to_owned(),
            physical_life: work.physical_life,
            action_id: action.id.clone(),
        };
        let SurfacePoint {
            x,
            y,
            z,
            surface_id,
        } = work.site.clone();
        let toward = action.destination.as_ref().ok_or(ExecutionError::Invariant)?;
        let heading = if definition.station.is_none() {
            0.0
        } else {
            (toward.x - x).atan2(toward.z - z)
        };
        let height = definition.height_metres;
        // A wall is worked on and seen from above. Its shape blocks its own middle.
        let middle = if definition.wall.is_some() { height } else { height * 0.5 };
        let entity = Entity {
            id: id.clone(),
            name: definition.name.clone(),
            description: Some(definition.description.clone()),
            kind: definition.entity_kind().into(),
            name_form: None,
            indefinite_article: None,
            spatial: EntitySpatial {
                body: BodyProfile {
                    id: work.definition.id.clone(),
                    radius: definition.radius_metres,
                    height,
                    eye_height: height * 0.5,
                    ear_height: height * 0.5,
                    interaction_height: middle,
                    max_slope: 0.0,
                },
                heading,
                inactive_body: None,
                soft_footprint: None,
                local_pose: None,
                local_avoidance_ready_at: None,
                flight: None,
                fall_velocity: None,
            },
            placement: Some(Placement::World {
                position: Point { x, y, z },
                support_surface_id: Some(surface_id),
                revision: 0,
                motion_continuity_revision: None,
            }),
            heat: definition.holds_fire().then_some(Heat {
                established_by: None,
                lit: false,
                fuel_seconds: 0.0,
            }),
            hearth: Some(placed),
            item: None,
            actor: None,
            animal: None,
            remains: None,
            resource: None,
            replenisher: None,
            attributes: None,
            container: None,
            inventory_revision: None,
            declared_owner: None,
            retirement: None,
            sensory_progress: None,
            icon: None,
            status_effects: None,
            mechanism_fields: None,
            appearance: definition.appearance.as_deref().map(Into::into),
            threat: None,
            assembly: None,
            practice_target: None,
        };
        self.physical().insert_entity(entity, true)?;
        if definition.wall.is_some() {
            self.publish_walls(&[])?;
        }
        Ok(id)
    }

    /// Bring sight, shots and walking up to date with the sections that stand now.
    /// `leaving` names those that the caller removes in this same step.
    fn publish_walls(&mut self, leaving: &[String]) -> Result<(), ExecutionError> {
        let installed = &self.state.installed;
        let physical = &mut self.state.physical;
        let budget = &self.journal.budget;
        let problem = |problem| match problem {
            InstallError::Capacity => ExecutionError::Capacity,
            _ => ExecutionError::Invariant,
        };
        let walls = Walls::prepare(
            &physical.entities, &installed.retained, &installed.geometry.travel, leaving, budget,
        ).map_err(problem)?;
        let next = StructureScene::with_walls(
            installed.geometry.spatial.revision, physical.structures.as_deref(), walls, budget,
        ).map_err(problem)?;
        self.journal.physical.reserve(size_of::<Undo>())?;
        let before = physical.structures.replace(next);
        physical.entities.forget_route_quotes();
        self.journal.physical.undo.push(Undo::StructureScene(before));
        Ok(())
    }

    /// Sections that something heavy came down on. Part of each is left as loose material.
    pub(super) fn break_walls(&mut self, ids: &[String]) -> Result<(), ExecutionError> {
        if ids.is_empty() {
            return Ok(());
        }
        self.publish_walls(ids)?;
        let installed = self.state.installed.clone();
        for id in ids {
            let section = self.state.physical.entities.get(id).ok_or(ExecutionError::Invariant)?;
            let site = section.supported_position().ok_or(ExecutionError::InvalidPosition)?;
            let rules = section.hearth.as_ref()
                .and_then(|placed| installed.retained.hearths.get(&placed.definition.id))
                .and_then(|row| row.definition.wall.as_ref())
                .ok_or(ExecutionError::Invariant)?;
            self.physical().remove_physical_root(id)?;
            self.leave_supply(&rules.broken, site, 0.0)?;
        }
        Ok(())
    }

    /// The caller has returned its materials and shown the work's end.
    pub(crate) fn remove_taken_down_piece(&mut self, id: &str) -> Result<(), ExecutionError> {
        if self.state.physical.entities.get(id).is_some_and(|piece| piece.kind == WALL) {
            self.publish_walls(&[id.to_owned()])?;
        }
        self.physical().remove_physical_root(id)
    }
}
