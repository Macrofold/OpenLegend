//! The one owner of changes to workable map objects, and of supplies that refill or go.
//!
//! - An object settles once: by the last blow if it stays up, or by its landing.
//! - Every change joins the ordinary mutation journal, so a refused step leaves the
//!   object, its supplies and their clocks as they were.
//! docs/projects/destructible-environment-tech-design.md#the-result
use super::*;
use crate::{
    scenery::{self, SceneryChange, SceneryFall, SceneryProduct, Strip},
    state::{Entity, EntitySpatial, Resource, SurfacePoint},
    supply_clock::SupplyClock,
};

/// How far above or below the foot a supply may lie before it goes to the foot instead.
const LEVEL_METRES: f64 = 0.5;
/// Room for a pile of branches or stones beside a trunk or another pile.
const PILE_METRES: f64 = 0.5;

impl CoreMutation<'_> {
    pub(crate) fn set_scenery(&mut self, change: SceneryChange) -> Result<(), ExecutionError> {
        self.journal.physical.reserve(change.id.len() + size_of::<Undo>())?;
        let inverse = self.state.physical.scenery.set(change, &self.journal.budget)?;
        self.journal.physical.undo.push(Undo::Scenery(inverse));
        Ok(())
    }
    pub(crate) fn set_supply_clock(&mut self, clock: SupplyClock) -> Result<(), ExecutionError> {
        self.journal.physical.reserve(clock.id.len() + size_of::<Undo>())?;
        let inverse = self.state.physical.supply_clocks.set(clock, &self.journal.budget)?;
        self.journal.physical.undo.push(Undo::SupplyClock(inverse));
        Ok(())
    }
    fn end_supply_clock(&mut self, id: &str) -> Result<(), ExecutionError> {
        self.journal.physical.reserve(id.len() + size_of::<Undo>())?;
        if let Some(inverse) = self.state.physical.supply_clocks.remove(id) {
            self.journal.physical.undo.push(Undo::SupplyClock(inverse));
        }
        Ok(())
    }

    /// Add work to an object, short of finishing it. Everyone who works on it adds to
    /// the same amount.
    pub(crate) fn credit_scenery(&mut self, id: &str, seconds: f64) -> Result<(), ExecutionError> {
        let installed = self.state.installed.clone();
        let object = scenery::object(&installed, &self.state.physical, id)
            .ok_or(ExecutionError::Invariant)?;
        let needed = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?.seconds;
        let mut next = object.row();
        next.work += seconds;
        if next.fall.is_some() || !seconds.is_finite() || seconds < 0.0 || next.work >= needed {
            return Err(ExecutionError::Invariant);
        }
        if seconds == 0.0 {
            return Ok(());
        }
        self.set_scenery(next)
    }

    /// The last cut is made. Nothing is hurt or left behind until it lands.
    pub(crate) fn start_scenery_fall(
        &mut self,
        id: &str,
        by: &str,
        from: Point,
    ) -> Result<(), ExecutionError> {
        let installed = self.state.installed.clone();
        let object = scenery::object(&installed, &self.state.physical, id)
            .ok_or(ExecutionError::Invariant)?;
        let work = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let falls = work.falls.as_ref().ok_or(ExecutionError::Invariant)?;
        let mut next = object.row();
        next.work = work.seconds;
        let starts_at = self.state.physical.header.sim_time + falls.warning_seconds;
        let lands_at = starts_at + falls.fall_seconds;
        next.next_at = Some(lands_at);
        next.fall = Some(SceneryFall { by: by.into(), from, starts_at, lands_at });
        self.set_scenery(next)
    }

    /// The work is over: the object turns into its next kind and leaves its supplies.
    pub(crate) fn settle_scenery(&mut self, id: &str) -> Result<(), ExecutionError> {
        let installed = self.state.installed.clone();
        self.break_walls(&scenery::walls_under(&installed, &self.state.physical, id)?)?;
        let object = scenery::object(&installed, &self.state.physical, id)
            .ok_or(ExecutionError::Invariant)?;
        let work = object.kind.work.as_ref().ok_or(ExecutionError::Invariant)?;
        let strip = object.fallen(work);
        if let Some(foot) = object.foot(&installed) {
            for (index, product) in work.products.iter().enumerate() {
                let share = index as f64 / work.products.len() as f64;
                let site = (index > 0)
                    .then(|| self.clear_site_beside(strip.as_ref(), share, work.radius + PILE_METRES, &foot))
                    .flatten()
                    .unwrap_or_else(|| foot.clone());
                self.leave_supply(product, site, strip.as_ref().map_or(0.0, Strip::heading))?;
            }
        }
        self.turn_scenery(id, &work.becomes)
    }
    /// A later supply lies beside the first, because a trunk or a pile would hide it. Along a
    /// fall it lies as far out as the ground is open, and nearer the foot otherwise.
    fn clear_site_beside(
        &self,
        strip: Option<&Strip>,
        share: f64,
        aside: f64,
        foot: &SurfacePoint,
    ) -> Option<SurfacePoint> {
        let sides = [aside, -aside];
        let mut spots = Vec::new();
        if let Some(strip) = strip {
            spots.extend([share, share / 2.0, 0.0].iter()
                .flat_map(|share| sides.map(|aside| strip.beside(*share, aside))));
        } else {
            spots.extend(sides.map(|aside| (foot.x + aside, foot.z)));
            spots.extend(sides.map(|aside| (foot.x, foot.z + aside)));
        }
        spots.into_iter().find_map(|(x, z)| self.clear_site(x, z, foot))
    }

    /// Open ground at about the foot's height.
    fn clear_site(&self, x: f64, z: f64, foot: &SurfacePoint) -> Option<SurfacePoint> {
        let installed = &self.state.installed;
        let site = scenery::ground_at(installed, Point { x, y: foot.y, z })?;
        let body = &installed.retained.item_handling_read.object_body;
        let area = [x - body.radius, z - body.radius, x + body.radius, z + body.radius];
        let open = (site.y - foot.y).abs() <= LEVEL_METRES
            && installed.geometry.supports_saved_foot(&site, &installed.spatial)
            && !installed.geometry.spatial.blockers.iter()
                .chain(self.state.physical.structures.iter().flat_map(|scene| scene.intersecting(area)))
                .any(|piece| {
                    piece.bounds.min.x < area[2] && piece.bounds.max.x > area[0]
                        && piece.bounds.min.z < area[3] && piece.bounds.max.z > area[1]
                });
        open.then_some(site)
    }

    /// Growing is the same change without supplies. When a solid scenery barrier appears
    /// or clears, publish the next immutable structure cut in the same step so movement,
    /// sight, sound and routing open or close atomically.
    pub(crate) fn turn_scenery(&mut self, id: &str, into: &str) -> Result<(), ExecutionError> {
        let installed = self.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let object = scenery::object(&installed, &self.state.physical, id)
            .ok_or(ExecutionError::Invariant)?;
        let (_, kind) = rules.kind(into).ok_or(ExecutionError::Invariant)?;
        let solid_changed = object.kind.solid.is_some() || kind.solid.is_some();
        let now = self.state.physical.header.sim_time;
        let next_at = kind.grows.as_ref().map(|growth| now + object.growth_seconds(growth));
        self.set_scenery(SceneryChange {
            id: id.into(),
            kind: into.into(),
            original: false,
            work: 0.0,
            next_at,
            fall: None,
        })?;
        if solid_changed {
            self.publish_scenery_barriers()?;
        }
        Ok(())
    }

    fn publish_scenery_barriers(&mut self) -> Result<(), ExecutionError> {
        let installed = &self.state.installed;
        let physical = &mut self.state.physical;
        let budget = &self.journal.budget;
        let problem = |problem| match problem {
            crate::install::InstallError::Capacity => ExecutionError::Capacity,
            _ => ExecutionError::Invariant,
        };
        let barriers = scenery::SceneryBarriers::prepare(
            &installed.geometry.spatial,
            scenery::rules(installed),
            &physical.scenery,
            installed.spatial.epsilon,
            budget,
        )
        .map_err(problem)?;
        let next = crate::assembly::scene::StructureScene::with_barriers(
            installed.geometry.spatial.revision,
            physical.structures.as_deref(),
            barriers,
            budget,
        )
        .map_err(problem)?;
        self.journal.physical.reserve(size_of::<Undo>())?;
        let before = physical.structures.replace(next);
        physical.entities.forget_route_quotes();
        self.journal.physical.undo.push(Undo::StructureScene(before));
        Ok(())
    }

    pub(super) fn leave_supply(
        &mut self,
        product: &SceneryProduct,
        site: SurfacePoint,
        heading: f64,
    ) -> Result<(), ExecutionError> {
        let body = &self.state.installed.retained.item_handling_read.object_body;
        let _prepared = self.journal.budget.reserve(
            size_of::<Entity>() + body.id.len() + product.name.len() + product.item.len()
                + product.appearance.len() + site.surface_id.len() + 256,
        )?;
        let body = body.clone();
        let physical = &mut self.state.physical;
        let id = physical.identity
            .allocate_entity("supply", |id| physical.entities.get(id).is_some())?
            .id;
        let next_at = product.keep_seconds.map(|keep| physical.header.sim_time + keep);
        self.physical().insert_entity(Entity {
            id: id.clone(),
            name: product.name.as_str().into(),
            description: None,
            name_form: Some(product.name_form.clone()),
            indefinite_article: None,
            kind: "resource".into(),
            spatial: EntitySpatial {
                body,
                heading,
                inactive_body: None,
                soft_footprint: None,
                local_pose: None,
                local_avoidance_ready_at: None,
                flight: None,
                fall_velocity: None,
            },
            placement: Some(Placement::World {
                position: site.point(),
                support_surface_id: Some(site.surface_id),
                revision: 0,
                motion_continuity_revision: None,
            }),
            actor: None,
            item: None,
            container: None,
            animal: None,
            remains: None,
            resource: Some(Resource {
                cast: None,
                revision: Some(0),
                definition_id: product.item.clone(),
                quantity: product.quantity,
                work_seconds: product.work_seconds,
            }),
            replenisher: None,
            attributes: None,
            heat: None,
            inventory_revision: None,
            declared_owner: None,
            retirement: None,
            sensory_progress: None,
            icon: None,
            status_effects: None,
            mechanism_fields: None,
            appearance: Some(product.appearance.as_str().into()),
            threat: None,
            assembly: None,
            hearth: None,
            practice_target: None,
        }, true)?;
        self.set_supply_clock(SupplyClock { id, next_at, capacity: None })
    }

    /// Take an admitted amount and start whatever that supply waits for next: its next
    /// piece, or its own removal. `false` means that the supply changed in between.
    pub(crate) fn take_from_supply(
        &mut self,
        id: &str,
        revision: u64,
        amount: u64,
    ) -> Result<bool, ExecutionError> {
        if !self.physical().debit_resource(id, revision, amount)? {
            return Ok(false);
        }
        let physical = &self.state.physical;
        let now = physical.header.sim_time;
        let stock = physical.entities.get(id).and_then(|entity| entity.resource.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let clock = match physical.supply_clocks.get(id) {
            Some(clock) if clock.capacity.is_none() && stock.quantity == 0 => {
                Some(SupplyClock { next_at: Some(now), ..clock.clone() })
            }
            Some(_) => None,
            None => scenery::rules(&self.state.installed)
                .and_then(|rules| rules.refills.get(&stock.definition_id))
                .map(|seconds| SupplyClock {
                    id: id.into(),
                    next_at: Some(now + seconds),
                    capacity: Some(stock.quantity + amount),
                }),
        };
        if let Some(clock) = clock {
            self.set_supply_clock(clock)?;
        }
        Ok(true)
    }

    /// One due supply gains a piece, or goes if it was temporary.
    pub(crate) fn advance_supply(&mut self, id: &str) -> Result<(), ExecutionError> {
        let installed = self.state.installed.clone();
        let rules = scenery::rules(&installed).ok_or(ExecutionError::Invariant)?;
        let physical = &self.state.physical;
        let now = physical.header.sim_time;
        let clock = physical.supply_clocks.get(id).ok_or(ExecutionError::Invariant)?.clone();
        let Some(capacity) = clock.capacity else {
            // A saved gathering action must name a real supply, so wait until the last
            // gatherer notices that it is empty.
            let in_use = physical.entities.ordered_ids()
                .filter_map(|other| physical.entities.get(other)?.actor.as_ref()?.action.as_ref())
                .any(|action| action.target_id.as_deref() == Some(id));
            if in_use {
                return self.set_supply_clock(SupplyClock {
                    next_at: Some(now + rules.slice_seconds),
                    ..clock
                });
            }
            self.end_supply_clock(id)?;
            return self.physical().remove_physical_root(id);
        };
        let stock = physical.entities.get(id).and_then(|entity| entity.resource.as_ref())
            .ok_or(ExecutionError::Invariant)?;
        let next = stock.quantity + 1;
        let seconds = rules.refills.get(&stock.definition_id).ok_or(ExecutionError::Invariant)?;
        self.physical().credit_resource(id, 1)?;
        if next < capacity {
            self.set_supply_clock(SupplyClock { next_at: Some(now + seconds), ..clock })
        } else {
            self.end_supply_clock(id)
        }
    }
}
