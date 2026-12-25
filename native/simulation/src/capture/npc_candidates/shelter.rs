//! Offer standing under a nearby roof the NPC can see. The roof decides: rain must miss
//! its whole body at the spot. Getting there is the ordinary walk to a point, so a spot
//! it cannot reach is dropped like any other failed preview.
use super::*;
use crate::geometry::rain::Rectangle;
use crate::simulation::SimulationState;
use crate::state::Bounds;

/// Different roofs tried in one decision, so shelter never crowds out other choices.
/// docs/limits/weather.md#wl11
const MAX_SHELTERS: usize = 2;
/// Spots tried under one roof: near end, middle and far end of a canopy.
const SPOTS_PER_ROOF: usize = 3;

/// Spots still to try with the target they belong to, nearest roof and spot first.
pub(super) struct ShelterChoices {
    spots: std::vec::IntoIter<(usize, SurfacePoint)>,
    _storage: ByteReservation,
}

fn sheltered_body(offer: &PreparedNpcOffer) -> Option<usize> {
    match offer.meaning {
        NpcOfferMeaning::Shelter { body, .. } => Some(body),
        _ => None,
    }
}

/// Posts stand at corners, so people spread along the longer middle line.
fn standing_spots(roof: Rectangle) -> [(f64, f64); 3] {
    let (width, depth) = (roof.max_x - roof.min_x, roof.max_z - roof.min_z);
    let (x, z) = (roof.min_x + width / 2.0, roof.min_z + depth / 2.0);
    let (dx, dz) = if width > depth {
        (width / 4.0, 0.0)
    } else {
        (0.0, depth / 4.0)
    };
    [(x - dx, z - dz), (x, z), (x + dx, z + dz)]
}

impl NpcCandidateCursor {
    /// Preview the next spot. False once none is left.
    pub(super) fn offer_shelter(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        if !self
            .weather
            .as_ref()
            .is_some_and(|weather| weather.wants_shelter())
        {
            return Ok(false);
        }
        if self.shelters.is_none() {
            self.shelters = Some(self.find_shelter(core.state)?);
        }
        let choices = self.shelters.as_mut().ok_or(ExecutionError::Invariant)?;
        let next = choices.spots.find(|(target, _)| {
            let body = self.targets[*target].body;
            !self
                .offers
                .iter()
                .filter_map(sheltered_body)
                .any(|offered| offered == body)
        });
        let Some((target, spot)) = next else {
            return Ok(false);
        };
        let origin = core
            .state
            .physical
            .entities
            .get(&self.actor)
            .and_then(|entity| entity.world_position())
            .ok_or(ExecutionError::InvalidPosition)?;
        let (command, guard) = crate::commands::invocation::movement_destination(
            &self.actor,
            &core
                .state
                .installed
                .actor_response_limits
                .choice_preparation_id,
            &spot,
            &self.budget,
        )?;
        let target = &self.targets[target];
        let meaning = NpcOfferMeaning::Shelter {
            body: target.body,
            distance: crate::spatial::distance(origin, spot.point()),
        };
        let id = self.id(&["shelter:", &target.id])?;
        self.start(
            core,
            id,
            meaning,
            command,
            guard,
            WorkTransitionMode::Replace,
        )?;
        Ok(true)
    }

    fn find_shelter(&self, state: &SimulationState) -> Result<ShelterChoices, ExecutionError> {
        let entity = |id: &str| {
            state
                .physical
                .entities
                .get(id)
                .ok_or(ExecutionError::MissingEntity)
        };
        let actor = entity(&self.actor)?;
        let origin = actor
            .world_position()
            .ok_or(ExecutionError::InvalidPosition)?;
        let away = |x: f64, z: f64| (x - origin.x).hypot(z - origin.z);
        let extent = actor.actual_extent();
        // A walk may stop this far short, and its body must be covered there too.
        let radius = extent.radius + state.installed.movement_settings.arrival_tolerance;

        let mut storage = self
            .budget
            .reserve(self.targets.len() * (size_of::<(usize, &str)>() + size_of::<Bounds>()))?;
        let mut roofs = Vec::new();
        let mut people = Vec::new();
        for (index, target) in self.targets.iter().enumerate() {
            if !target.visible || !target.current_pose {
                continue;
            }
            let seen = entity(&target.id)?;
            let occupied =
                crate::movement::observed_occupancy(seen, &state.installed.status_policy)
                    .map_err(crate::movement::execution_error)?;
            if let Some(occupied) = occupied {
                people.push(occupied);
            } else if let Some((_, floor)) = seen.world_support() {
                roofs.push((index, floor));
            }
        }
        roofs.sort_by(|(a, _), (b, _)| {
            let metres = |index: usize| {
                let place = self.targets[index].observed;
                away(place.x, place.z)
            };
            metres(*a).total_cmp(&metres(*b))
        });

        let mut found = Vec::new();
        let mut open_roofs = 0;
        for (index, floor) in roofs {
            let covers = state
                .physical
                .structures
                .as_deref()
                .map_or(&[][..], |scene| scene.covers_of(&self.targets[index].id));
            let _spots = self
                .budget
                .reserve(covers.len() * size_of::<[(f64, f64); 3]>())?;
            let mut spots: Vec<_> = covers
                .iter()
                .flat_map(|cover| standing_spots(cover.footprint().rectangle))
                .collect();
            spots.sort_by(|a, b| away(a.0, a.1).total_cmp(&away(b.0, b.1)));
            let mut kept = 0;
            for (x, z) in spots {
                let Ok((surface, y)) = crate::commands::invocation::installed_coordinate(
                    &state.installed,
                    x,
                    z,
                    Some(floor),
                ) else {
                    continue;
                };
                let taken = people.iter().any(|other| {
                    x + radius > other.min.x
                        && x - radius < other.max.x
                        && z + radius > other.min.z
                        && z - radius < other.max.z
                        && y + extent.height > other.min.y
                        && y < other.max.y
                });
                if taken || !state.whole_roof_over(Point { x, y, z }, radius, &self.budget)? {
                    continue;
                }
                // Doubled because the growing list is briefly held twice.
                storage.resize(
                    storage.bytes() + 2 * size_of::<(usize, SurfacePoint)>() + surface.len(),
                )?;
                found.push((
                    index,
                    SurfacePoint {
                        x,
                        y,
                        z,
                        surface_id: surface.to_owned(),
                    },
                ));
                kept += 1;
                if kept == SPOTS_PER_ROOF {
                    break;
                }
            }
            // A roof with no free place under it does not count.
            open_roofs += usize::from(kept > 0);
            if open_roofs == MAX_SHELTERS {
                break;
            }
        }
        Ok(ShelterChoices {
            spots: found.into_iter(),
            _storage: storage,
        })
    }
}
