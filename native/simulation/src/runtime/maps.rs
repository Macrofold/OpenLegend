//! Private geography reads are tied to the controlled life at one accepted
//! cut. Returning a page or inspecting a point has no gameplay side effects.
use super::*;
use crate::{
    geography::{Account, MapPolicy, PlotKey, PlotMention, reports},
    geometry::{GeometryMap, travel::Footing},
    simulation::SimulationState,
    speech::{SpeechWord, SpokenDirections},
    state::{Bounds, SurfacePoint},
    text::JsText,
};

#[derive(Serialize, Deserialize, Clone)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct MapWindow {
    pub level: Option<String>,
    pub focus: Option<PlotKey>,
    pub bounds: [f64; 4],
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct MapPlot {
    pub key: PlotKey,
    pub bounds: [f64; 4],
    pub visible: bool,
    pub source: &'static str,
    pub observed: Option<f64>,
    pub point: Option<SurfacePoint>,
    pub footing: Option<Footing>,
    pub obstacles: Vec<Bounds>,
    #[serde(skip)]
    pub stamp: String,
}

fn stamp(
    state: &SimulationState,
    actor: &str,
    life: u64,
    key: &PlotKey,
    account: Option<&Account>,
) -> Result<String, RuntimeError> {
    let privacy = state
        .experience
        .actor(actor)
        .map_or(0, |h| h.privacy.revision());
    // Independent corroboration leaves the displayed observation untouched.
    // Corrections invalidate the reference through the privacy revision.
    let evidence = account.map(|a| (&a.layout, &a.origin, a.observed, a.order, a.direct));
    crate::encoding::json_record_digest(&(&state.generation, privacy, life, key, evidence))
        .map_err(failure)
}

fn support(
    state: &SimulationState,
    map: &GeometryMap,
    key: &PlotKey,
    x: f64,
    z: f64,
) -> Option<SurfacePoint> {
    let policy = map.spatial.map_navigation.as_ref()?;
    let [left, near, right, far] = policy.extent(map, key);
    if !(left..=right).contains(&x)
        || !(near..=far).contains(&z)
        || policy.key(map, &key.level, x, z) != *key
    {
        return None;
    }
    map.spatial
        .surfaces
        .iter()
        .filter(|s| {
            s.level_id == key.level && s.min_x <= x && x <= s.max_x && s.min_z <= z && z <= s.max_z
        })
        .find_map(|s| {
            let (id, y) = crate::commands::invocation::installed_coordinate(
                &state.installed,
                x,
                z,
                Some(&s.id),
            )
            .ok()?;
            let foot = SurfacePoint {
                surface_id: id.into(),
                x,
                y,
                z,
            };
            map.supports_saved_foot(&foot, &state.installed.spatial)
                .then_some(foot)
        })
}

fn standing_level(state: &SimulationState, actor: &str) -> Option<String> {
    let p = state.physical.entities.get(actor)?.supported_position()?;
    state
        .installed
        .geometry
        .spatial
        .surfaces
        .iter()
        .find(|s| s.id == p.surface_id)
        .map(|s| s.level_id.clone())
}

impl NativeWorldSession {
    /// Share the same authorized life across reading, choosing and describing
    /// a plot. The first life has no stored counter and is indexed as zero.
    fn map_reader(
        &self,
        account: &str,
        actor: &str,
    ) -> Result<(&SimulationState, u64), RuntimeError> {
        self.require_active()?;
        let simulation = self.session.accepted().map_err(failure)?;
        simulation
            .require_player_read(account, actor)
            .map_err(failure)?;
        let state = &simulation.state;
        let life = state
            .physical
            .entities
            .get(actor)
            .and_then(|entity| entity.physical_life())
            .ok_or_else(|| failure("missing map reader"))?;
        Ok((state, life))
    }

    /// This query selects only the requested life and extent. The caller
    /// seals the stamp with control/timeline authority before serialization.
    pub fn with_map_plots<T>(
        &self,
        account: &str,
        actor: &str,
        window: &MapWindow,
        after: Option<&PlotKey>,
        emit: impl FnOnce(&[MapPlot], Option<&PlotKey>, f64, &str) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        let (state, life) = self.map_reader(account, actor)?;
        let map = &state.installed.geometry;
        let policy: &MapPolicy = map
            .spatial
            .map_navigation
            .as_ref()
            .ok_or_else(|| failure("missing map policy"))?;
        let level = window
            .focus
            .as_ref()
            .map(|k| k.level.clone())
            .or_else(|| window.level.clone())
            .or_else(|| standing_level(state, actor))
            .ok_or_else(|| failure("missing level"))?;
        let [left, near, right, far] = window
            .focus
            .as_ref()
            .map_or(window.bounds, |k| policy.extent(map, k));
        let a = window
            .focus
            .clone()
            .unwrap_or_else(|| policy.key(map, &level, left, near));
        let b = window
            .focus
            .clone()
            .unwrap_or_else(|| policy.key(map, &level, right, far));
        let visible = crate::geography::visible(state, actor);
        let revision = crate::encoding::json_record_digest(&(
            &state.generation,
            life,
            state.experience.actor(actor).map(|h| h.privacy.revision()),
            &level,
            &visible,
            state.reception.geography.revision(actor, life),
        ))
        .map_err(failure)?;
        let mut items = Vec::new();
        let mut scratch = self.budget.reserve(0)?;
        let mut more = false;
        let first = after.map_or(a.x, |key| key.x.max(a.x));
        'outer: for x in first..=b.x {
            let start = after
                .filter(|k| k.x == x)
                .map_or(a.z, |key| key.z.saturating_add(1));
            for z in start..=b.z {
                let key = PlotKey {
                    level: level.clone(),
                    x,
                    z,
                };
                if after.is_some_and(|prior| &key <= prior) {
                    continue;
                }
                let bounds = policy.extent(map, &key);
                let [x0, z0, x1, z1] = bounds;
                if x1 < left || z1 < near || x0 > right || z0 > far || !policy.covers(map, &key) {
                    continue;
                }
                if items.len() == 32 {
                    more = true;
                    break 'outer;
                }
                let atlas = &state.reception.geography;
                let known = atlas.account(actor, life, &key);
                let shapes = known.map_or(&[][..], |a| atlas.shapes(&a.layout));
                let pieces = shapes.iter().flat_map(|s| {
                    s.boxes
                        .as_deref()
                        .unwrap_or(std::slice::from_ref(&s.bounds))
                });
                scratch.resize(
                    scratch.bytes() + 1024 + 2 * pieces.clone().count() * size_of::<Bounds>(),
                )?;
                let point = support(state, map, &key, (x0 + x1) * 0.5, (z0 + z1) * 0.5);
                items.push(MapPlot {
                    stamp: stamp(state, actor, life, &key, known)?,
                    visible: visible.contains(&key),
                    source: known.map_or("public", |a| if a.direct { "seen" } else { "reported" }),
                    observed: known.and_then(|a| a.observed),
                    footing: point
                        .as_ref()
                        .map(|p| map.travel.at(&p.surface_id, p.point())),
                    key,
                    bounds,
                    point,
                    obstacles: pieces.cloned().collect(),
                });
            }
        }
        let next = items.last().filter(|_| more).map(|item| &item.key);
        emit(&items, next, state.physical.header.sim_time, &revision)
    }

    pub fn resolve_map_plot(
        &self,
        account: &str,
        actor: &str,
        key: &PlotKey,
        expected: &str,
        x: f64,
        z: f64,
    ) -> Result<Option<SurfacePoint>, RuntimeError> {
        let (state, life) = self.map_reader(account, actor)?;
        let known = state.reception.geography.account(actor, life, key);
        if stamp(state, actor, life, key, known)? != expected {
            return Ok(None);
        }
        Ok(support(state, &state.installed.geometry, key, x, z))
    }

    pub fn with_map_preview<T>(
        &self,
        account: &str,
        actor: &str,
        text: &JsText,
        words: &[SpeechWord],
        directions: Option<&SpokenDirections>,
        choices: &[crate::geography::Clarification],
        read: impl FnOnce(
            &[PlotMention],
            &[crate::geography::LocationOptions],
            &str,
        ) -> Result<T, RuntimeError>,
    ) -> Result<T, RuntimeError> {
        let (state, life) = self.map_reader(account, actor)?;
        // Speech publication can hydrate missing personal evidence. An
        // unavailable vocabulary must never issue a proof of non-disclosure.
        if state.installed.geometry.spatial.map_navigation.is_some()
            && state.experience.actor(actor).is_some()
            && state.experience.known_places(actor).is_err()
        {
            return Err(failure("map vocabulary unavailable"));
        }
        let mentions =
            reports::resolve(state, actor, text, words, directions, choices, &self.budget)
                .map_err(failure)?;
        let privacy = state
            .experience
            .actor(actor)
            .map_or(0, |h| h.privacy.revision());
        let stamp = crate::encoding::json_record_digest(&(
            &state.generation,
            privacy,
            life,
            text,
            directions,
            choices,
            mentions.proof().map_err(failure)?,
        ))
        .map_err(failure)?;
        read(&mentions.items, &mentions.options, &stamp)
    }
}
