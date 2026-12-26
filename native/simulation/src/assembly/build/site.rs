//! Spatial questions for this finite layout. Static support and occlusion use
//! the installed scene. Live occupancy comes from its nearby native bodies.
use super::*;
use crate::construction_gather::ConstructionSite;
use crate::execution::{CoreMutation, ExecutionError};
use crate::geometry::{
    AssemblySite, GeometryAnswers, GeometryQueries, PlacementClearance, SightRay,
};
use crate::host::ByteReservation;
use crate::state::{Bounds, Entity};
use crate::worlds::InstalledActionMessage;

pub(crate) struct Check {
    footprint: Bounds,
    site: AssemblySite,
    line: SightRay,
    sight: Option<SightRay>,
    pub(crate) custody: ByteReservation,
}

impl Check {
    /// Generate the exact piece boxes once for site checks. This slice admits
    /// a closed enclosure only when the inside is empty, so it cannot trap a
    /// body that cannot operate the gate. Independent canopy space stays usable.
    pub(crate) fn prepare(
        core: &mut CoreMutation<'_>,
        actor_id: &str,
        blueprint: &Blueprint,
        plan: &RuntimeAssemblyPlan,
        need_sight: bool,
        budget: &ByteBudget,
    ) -> Result<Result<Self, &'static str>, ExecutionError> {
        let world = &core.state.installed;
        let definitions = &world.retained;
        let physical = &core.state.physical;
        let actor = physical
            .entities
            .get(actor_id)
            .ok_or(ExecutionError::MissingActor)?;
        let Some(source) = actor.supported_position() else {
            return Ok(Err("unsupported"));
        };
        let sight = if need_sight {
            let Some(ray) = crate::hearth::site::sight_to_site(world, actor, &plan.site, budget)?
            else {
                return Ok(Err("not-visible"));
            };
            Some(ray)
        } else {
            None
        };
        let mut custody = budget.reserve(blueprint.preparation_bytes()?)?;
        let layout = blueprint
            .preview(definitions)
            .map_err(|_| ExecutionError::Invariant)?;
        let solids = layout
            .solids(plan, definitions)
            .map_err(|_| ExecutionError::Invariant)?;
        let swept = layout
            .gate_sweep(plan, definitions)
            .map_err(|_| ExecutionError::Invariant)?;
        let mut pieces = Vec::new();
        for solid in solids {
            match solid.boxes {
                Some(boxes) => pieces.extend(boxes),
                None => pieces.push(solid.bounds),
            }
        }
        let footprint = footprint(&pieces, plan.site.y).ok_or(ExecutionError::Invariant)?;
        if source.surface_id != plan.site.surface_id
            || (source.y - plan.site.y).abs() > world.spatial.epsilon
        {
            return Ok(Err("out-of-reach"));
        }
        let mut from = source.point();
        from.y += crate::status::effective_body_profile(actor, budget)?.interaction_height;
        let nearest = pieces
            .iter()
            .map(|piece| Point {
                x: from.x.clamp(piece.min.x, piece.max.x),
                y: from.y.clamp(piece.min.y, piece.max.y),
                z: from.z.clamp(piece.min.z, piece.max.z),
            })
            .min_by(|left, right| {
                crate::spatial::distance(from, *left)
                    .total_cmp(&crate::spatial::distance(from, *right))
            })
            .ok_or(ExecutionError::Invariant)?;
        if crate::spatial::distance(from, nearest) > definitions.item_handling_read.reach {
            return Ok(Err("out-of-reach"));
        }
        // Directly testing an interaction line to a planned solid needs no
        // special self-occlusion filter. It is absent from the accepted scene.
        let line = SightRay { from, to: nearest };
        // Parking clearance is part of a usable gate's site, not a visible
        // piece of the closed preview. Whole-footprint bounds stay exact.
        if let Some(swept) = swept {
            pieces.extend(swept);
        }
        let index = &physical.bodies;
        let center = plan.site.point();
        let extent = (footprint.min.x - center.x)
            .abs()
            .max((footprint.max.x - center.x).abs())
            .hypot(
                (footprint.min.z - center.z)
                    .abs()
                    .max((footprint.max.z - center.z).abs()),
            );
        let envelope = extent + index.maximum_extent();
        let (count, _) = index.candidate_capacity(center, envelope);
        custody.resize(
            custody
                .bytes()
                .checked_add(
                    count
                        .checked_mul(6 * size_of::<(&str, crate::state::EntityHandle)>())
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let candidates = index.candidates_metered(center, envelope, &mut core.journal.meters)?;
        let closed_enclosure = blueprint.gate_family().is_some();
        let mut occupied = crate::scenery::standing(world, physical)
            .any(|tree| pieces.iter().any(|piece| intersects(piece, &tree)));
        for (_, handle) in candidates {
            let body = physical
                .entities
                .resolve(handle)
                .ok_or(ExecutionError::Invariant)?;
            if body.assembly.is_some() {
                continue;
            }
            let volume = crate::movement::body_space(body, &world.status_policy)
                .map_err(|_| ExecutionError::UnsupportedFamily)?;
            if pieces.iter().any(|piece| intersects(piece, &volume))
                || closed_enclosure && living_inside(body, center, &footprint)
            {
                // Physical occupancy is authoritative even where the builder
                // cannot see the cause. The public result is generic.
                occupied = true;
                break;
            }
        }
        let site = AssemblySite {
            site: plan.site.clone(),
            footprint: footprint.clone(),
            pieces,
            occupied,
        };
        Ok(Ok(Self {
            footprint,
            site,
            line,
            sight,
            custody,
        }))
    }

    pub(crate) fn bounds(&self) -> ConstructionSite {
        ConstructionSite {
            surface_id: self.site.site.surface_id.clone(),
            min_x: self.footprint.min.x,
            max_x: self.footprint.max.x,
            min_z: self.footprint.min.z,
            max_z: self.footprint.max.z,
        }
    }

    pub(crate) fn write(self, queries: &mut GeometryQueries) -> ByteReservation {
        queries.sight.extend(self.sight);
        queries.sight.push(self.line);
        queries.assembly_sites.push(self.site);
        self.custody
    }

    pub(crate) fn problem<'a>(
        messages: &'a Copy,
        answer: &GeometryAnswers,
    ) -> Result<Option<&'a InstalledActionMessage>, ExecutionError> {
        let [clearance] = answer.assembly_sites.as_slice() else {
            return Err(ExecutionError::Invariant);
        };
        let visible = answer
            .sight
            .first()
            .copied()
            .ok_or(ExecutionError::Invariant)?;
        let reachable = answer
            .sight
            .last()
            .copied()
            .ok_or(ExecutionError::Invariant)?;
        let reviewing = answer.sight.len() > 1;
        Ok(if reviewing && !visible {
            Some(&messages.not_visible)
        } else if !reachable {
            Some(&messages.out_of_reach)
        } else {
            match clearance {
                PlacementClearance::Clear => None,
                PlacementClearance::Unsupported => Some(&messages.unsupported),
                PlacementClearance::Blocked | PlacementClearance::Occupied => Some(if reviewing {
                    &messages.occupied
                } else {
                    &messages.blocked
                }),
            }
        })
    }
}

impl Copy {
    pub(crate) fn site_refusal(&self, key: &str) -> &InstalledActionMessage {
        match key {
            "not-visible" => &self.not_visible,
            "unsupported" => &self.unsupported,
            "out-of-reach" => &self.out_of_reach,
            _ => &self.changed,
        }
    }
}

fn footprint(pieces: &[Bounds], height: f64) -> Option<Bounds> {
    let first = pieces.first()?;
    let initial = Bounds {
        min: Point {
            y: height,
            ..first.min
        },
        max: Point {
            y: height,
            ..first.max
        },
    };
    Some(pieces.iter().skip(1).fold(initial, |mut extent, next| {
        extent.min.x = extent.min.x.min(next.min.x);
        extent.min.z = extent.min.z.min(next.min.z);
        extent.max.x = extent.max.x.max(next.max.x);
        extent.max.z = extent.max.z.max(next.max.z);
        extent
    }))
}

pub(crate) fn intersects(a: &Bounds, b: &Bounds) -> bool {
    a.min.x < b.max.x
        && a.max.x > b.min.x
        && a.min.y < b.max.y
        && a.max.y > b.min.y
        && a.min.z < b.max.z
        && a.max.z > b.min.z
}

fn living_inside(body: &Entity, ground: Point, bounds: &Bounds) -> bool {
    body.actor.as_ref().is_some_and(|actor| actor.alive)
        && body.world_position().is_some_and(|point| {
            point.x > bounds.min.x
                && point.x < bounds.max.x
                && point.z > bounds.min.z
                && point.z < bounds.max.z
                && (point.y - ground.y).abs() < body.ordinary_body_profile().height
        })
}
