//! A part's collision comes only from its frame. Upright parts are boxes, with
//! a doorway or window left open. A roof section is one sloped sheet.
use super::*;
use crate::geometry::{FinitePanel, SpatialBlocker};
use crate::state::Bounds;

/// Boxes a part fills. A gable stops at its mean height, because collision has
/// no use for a triangle this high above anyone's head.
pub(crate) fn pieces(role: BuildingRole, frame: &PartFrame) -> Vec<Bounds> {
    let span = |from: f64, to: f64, bottom: f64, top: f64| {
        let half = frame.depth / 2.;
        let at = frame.at;
        let (x, z) = match frame.along {
            Along::X => ((at.x + from, at.x + to), (at.z - half, at.z + half)),
            Along::Z => ((at.x - half, at.x + half), (at.z + from, at.z + to)),
        };
        Bounds {
            min: Point { x: x.0, y: at.y + bottom, z: z.0 },
            max: Point { x: x.1, y: at.y + top, z: z.1 },
        }
    };
    let half = frame.length / 2.;
    if role == BuildingRole::RoofSection {
        return vec![roof_panel(frame).0];
    }
    let height = if role == BuildingRole::Gable { frame.height + frame.rise[1] } else { frame.height };
    let Some([width, bottom, top]) = frame.opening else {
        return vec![span(-half, half, 0., height)];
    };
    let edge = width / 2.;
    let mut out = vec![span(-half, -edge, 0., height), span(edge, half, 0., height)];
    if bottom > 0. {
        out.push(span(-edge, edge, 0., bottom));
    }
    if top < height {
        out.push(span(-edge, edge, top, height));
    }
    // A door as wide as its bay leaves nothing beside it.
    out.retain(|piece| piece.max.x - piece.min.x > 1e-6 && piece.max.z - piece.min.z > 1e-6);
    out
}

/// The sheet's outer face and the box around it. The first two corners follow
/// the slope and the last runs along the ridge, which is the order the rain
/// and remembered-ground owners expect.
pub(crate) fn roof_panel(frame: &PartFrame) -> (Bounds, FinitePanel) {
    let (run, half) = (frame.depth / 2., frame.length / 2.);
    let climb = frame.rise[2] - frame.rise[0];
    let slant = frame.depth.hypot(climb);
    // The part sits on its underside. Its outer face is one thickness out.
    let lift = frame.height * slant / frame.depth;
    let corner = |across: f64, along: f64, rise: f64| {
        let (x, z) = match frame.along { Along::X => (along, across), Along::Z => (across, along) };
        Point { x: frame.at.x + x, y: frame.at.y + rise + lift, z: frame.at.z + z }
    };
    // Turning from the slope to the ridge must point the face upward.
    let side = if frame.along == Along::X { half } else { -half };
    let corners = [
        corner(-run, -side, frame.rise[0]), corner(run, -side, frame.rise[2]),
        corner(run, side, frame.rise[2]), corner(-run, side, frame.rise[0]),
    ];
    let inward = (frame.height * climb / slant, -frame.height * frame.depth / slant);
    let (dx, dz) = match frame.along { Along::X => (0., inward.0), Along::Z => (inward.0, 0.) };
    let mut bounds = Bounds { min: corners[0], max: corners[0] };
    for p in corners {
        for p in [p, Point { x: p.x + dx, y: p.y + inward.1, z: p.z + dz }] {
            bounds.min = Point { x: bounds.min.x.min(p.x), y: bounds.min.y.min(p.y), z: bounds.min.z.min(p.z) };
            bounds.max = Point { x: bounds.max.x.max(p.x), y: bounds.max.y.max(p.y), z: bounds.max.z.max(p.z) };
        }
    }
    (bounds, FinitePanel { corners, thickness: frame.height })
}

pub(crate) fn solid(role: BuildingRole, frame: &PartFrame, id: &str, rules: &BuildingRules) -> SpatialBlocker {
    let roof = role == BuildingRole::RoofSection;
    let (bounds, panel, boxes) = if roof {
        let (bounds, panel) = roof_panel(frame);
        (bounds, Some(panel), None)
    } else {
        let pieces = pieces(role, frame);
        let bounds = pieces.iter().skip(1).fold(pieces[0].clone(), |mut all, b| {
            all.min = Point { x: all.min.x.min(b.min.x), y: all.min.y.min(b.min.y), z: all.min.z.min(b.min.z) };
            all.max = Point { x: all.max.x.max(b.max.x), y: all.max.y.max(b.max.y), z: all.max.z.max(b.max.z) };
            all
        });
        (bounds, None, (pieces.len() > 1).then_some(pieces))
    };
    let material = match role {
        BuildingRole::Post | BuildingRole::Beam | BuildingRole::RoofFrame => &rules.surfaces.timber,
        BuildingRole::RoofSection => &rules.surfaces.roof,
        _ => &rules.surfaces.wall,
    };
    SpatialBlocker {
        id: id.to_owned(), bounds, panel, boxes, non_walkable: Some(true), movement: true, sight: !roof,
        acoustic_transmission: 1., material: material.clone(),
    }
}
