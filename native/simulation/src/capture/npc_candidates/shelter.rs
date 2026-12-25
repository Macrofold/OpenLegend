//! Offer standing under a nearby roof the NPC can see. The roof decides: rain must miss
//! its whole body at the spot. Getting there is the ordinary walk to a point, so a spot
//! it cannot reach is dropped like any other failed preview.
use super::*;
use crate::capture::npc_thoughts::seen_body;
use crate::capture::npc_weather::RuntimeNpcWeather;
use crate::geometry::rain::{Cover, Rectangle};
use crate::simulation::SimulationState;
use crate::state::{Bounds, Entity};

/// Different roofs tried in one decision, so shelter never crowds out other choices.
/// docs/limits/weather.md#wl11
const MAX_SHELTERS: usize = 2;
/// Spots tried under one roof: near end, middle and far end of a canopy.
const SPOTS_PER_ROOF: usize = 3;

/// Free covered spots still to try, each with the roof's body, nearest roof and spot first.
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

/// What someone caught in the weather looks around for: the nearest roofs in sight with
/// room under them and, once cold, the nearest lit fire. The bodies join what the NPC is
/// attending to. Attention follows what moves or is new, so without this a soaked person
/// could stand in view of a roof and never be offered it, or be sent under a full one.
pub(super) fn relief_in_sight(
    state: &SimulationState,
    read: &AcceptedActorRead,
    receiver: &Entity,
    weather: &RuntimeNpcWeather,
    budget: &ByteBudget,
) -> Result<(Vec<usize>, ShelterChoices), ExecutionError> {
    let origin = receiver
        .world_position()
        .ok_or(ExecutionError::InvalidPosition)?;
    let away = |x: f64, z: f64| (x - origin.x).hypot(z - origin.z);
    let extent = receiver.actual_extent();
    // A walk may stop this far short, and its body must be covered there too.
    let radius = extent.radius + state.installed.movement_settings.arrival_tolerance;

    let bodies = &read.perception.bodies;
    let _seen = budget.reserve(
        bodies.len() * (size_of::<(f64, usize, &[Cover], &str)>() + size_of::<Bounds>()),
    )?;
    let mut roofs = Vec::new();
    let mut occupied = Vec::new();
    let mut fire: Option<(f64, usize)> = None;
    for (index, binding) in bodies.iter().enumerate() {
        let Some(body) = seen_body(&read.perception, binding) else {
            continue;
        };
        let place = body.position;
        let metres = away(place.x, place.z);
        let seen = state
            .physical
            .entities
            .get(&binding.source_id)
            .ok_or(ExecutionError::MissingEntity)?;
        if binding.source_id == receiver.id || seen.world_position() != Some(place) {
            continue;
        }
        let covers = state
            .physical
            .structures
            .as_deref()
            .map_or(&[][..], |scene| scene.covers_of(&binding.source_id));
        if !covers.is_empty() {
            if let Some((_, floor)) = seen.world_support() {
                roofs.push((metres, index, covers, floor));
            }
        } else if let Some(lit) = body.heat_lit {
            // People stand beside a fire, never on it.
            occupied.push(Bounds {
                min: place,
                max: Point {
                    y: place.y + body.height,
                    ..place
                },
            });
            if lit && weather.cold && fire.is_none_or(|(nearest, _)| metres < nearest) {
                fire = Some((metres, index));
            }
        } else if let Some(person) =
            crate::movement::observed_occupancy(seen, &state.installed.status_policy)
                .map_err(crate::movement::execution_error)?
        {
            occupied.push(person);
        }
    }
    roofs.sort_by(|a, b| a.0.total_cmp(&b.0));

    let mut storage = budget.reserve(0)?;
    let mut found = Vec::new();
    let mut attended = Vec::new();
    for (_, index, covers, floor) in roofs {
        let _spots = budget.reserve(covers.len() * size_of::<[(f64, f64); 3]>())?;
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
            let taken = occupied.iter().any(|other| {
                x + radius > other.min.x
                    && x - radius < other.max.x
                    && z + radius > other.min.z
                    && z - radius < other.max.z
                    && y + extent.height > other.min.y
                    && y < other.max.y
            });
            if taken || !state.whole_roof_over(Point { x, y, z }, radius, budget)? {
                continue;
            }
            // Doubled because the growing list is briefly held twice.
            storage
                .resize(storage.bytes() + 2 * size_of::<(usize, SurfacePoint)>() + surface.len())?;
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
        if kept > 0 {
            attended.push(index);
        }
        if attended.len() == MAX_SHELTERS {
            break;
        }
    }
    attended.extend(fire.map(|(_, index)| index));
    Ok((
        attended,
        ShelterChoices {
            spots: found.into_iter(),
            _storage: storage,
        },
    ))
}

impl NpcCandidateCursor {
    /// Preview the next spot. False once none is left.
    pub(super) fn offer_shelter(
        &mut self,
        core: &mut CoreMutation<'_>,
    ) -> Result<bool, ExecutionError> {
        let Some(choices) = self.shelters.as_mut() else {
            return Ok(false);
        };
        let next = choices.spots.find_map(|(body, spot)| {
            let mut offered = self.offers.iter().filter_map(sheltered_body);
            let target = self.targets.iter().find(|target| target.body == body)?;
            (target.visible && !offered.any(|other| other == body)).then_some((target, spot))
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
}
