//! The gameplay path joins already authored clip knots. Restricting a sweep
//! to a shortened native interval still uses that same line.
use super::*;

struct ClipCell {
    times: [f64; 2],
    layers: [PoseLayer<'static>; 2],
}

impl CombatPoseClock {
    fn clip_cell(self, fit: &ValidatedFit, phase: f64) -> Option<ClipCell> {
        let clip = &fit.fit.clips[self.clip];
        if !phase.is_finite() || (!clip.looping && phase >= 1.0) {
            return None;
        }
        let origin = if clip.looping { phase.floor() } else { 0.0 };
        let part = phase - origin;
        let mut phase_bounds = [0.0_f64, 1.0_f64];
        for track in &clip.tracks {
            let index = track.keys.partition_point(|key| key.phase <= part);
            if let Some(lower) = index.checked_sub(1) {
                phase_bounds[0] = phase_bounds[0].max(track.keys[lower].phase);
            }
            if let Some(upper) = track.keys.get(index) {
                phase_bounds[1] = phase_bounds[1].min(upper.phase);
            }
        }
        let interval = phase_bounds.map(|bound| bound + origin);
        Some(ClipCell {
            times: interval.map(|bound| (bound - self.phase) / self.rate),
            layers: phase_bounds.map(|phase| PoseLayer { phase, ..self.layer(0.0) }),
        })
    }
}

impl ValidatedFit {
    /// A shared moving clip and monotonically advancing clock. Callers still
    /// split its shape path at the authored sample knots.
    pub(crate) fn continuous_move_span(
        &self,
        from: CombatPoseClock,
        until: CombatPoseClock,
    ) -> bool {
        self.motion_clips[1] == Some(from.clip)
            && from.clip == until.clip
            && from.rate == until.rate
            && from.rate > 0.0
            && from.phase.is_finite()
            && until.phase.is_finite()
            && from.phase < until.phase
    }
}

impl BodyFitScratch {
    /// Prepare the common instantaneous frame for current contact, release
    /// review and observer projection. The returned fraction chooses the
    /// admitted center on the visual fit chord inside the containing cell.
    pub(crate) fn sample<'a>(
        &'a mut self,
        fit: &'a ValidatedFit,
        height: f64,
        root: JointTransform,
        clock: Option<CombatPoseClock>,
        budget: &ByteBudget,
    ) -> Result<(PreparedBodyFit<'a>, f64), ExecutionError> {
        let layers: [PoseLayer<'static>; 2];
        let (from, to, fraction) = match clock {
            Some(clock) => {
                if let Some(cell) = clock.clip_cell(fit, clock.phase) {
                    layers = cell.layers;
                    let [from, until] = cell.times;
                    let fraction = if until > from {
                        (-from / (until - from)).clamp(0.0, 1.0)
                    } else {
                        0.0
                    };
                    (&layers[..1], &layers[1..], fraction)
                } else {
                    layers = [clock.layer(0.0); 2];
                    (&layers[..1], &layers[1..], 0.0)
                }
            }
            None => (&[][..], &[][..], 0.0),
        };
        let endpoint = |layers| PoseEndpoint { root, layers, transition: None };
        let fitted = self.prepare(fit, height, endpoint(from), endpoint(to), budget)?;
        Ok((fitted, fraction))
    }
}

/// The body's first admitted root-motion piece. Its heading is held over the
/// piece. An arrow has only the portion through `until` of this same linear
/// flight available to reach it.
pub(crate) struct BodySweep {
    pub roots: [Point; 2],
    pub flight: [Point; 2],
    pub heading: f64,
    pub height: f64,
    pub clock: Option<CombatPoseClock>,
    pub guard: bool,
    pub seconds: f64,
    pub starts: f64,
    pub until: f64,
}

impl BodySweep {
    pub(crate) fn first_contact(
        &self,
        fit: &ValidatedFit,
        scratch: &mut BodyFitScratch,
        budget: &ByteBudget,
        meters: &mut WorkMeters,
    ) -> Result<Option<f64>, ExecutionError> {
        self.contact(fit, scratch, budget, meters, None)
            .map(|hit| hit.map(|(at, _)| at))
    }

    pub(crate) fn striking_contact(
        &self,
        fit: &ValidatedFit,
        scratch: &mut BodyFitScratch,
        budget: &ByteBudget,
        meters: &mut WorkMeters,
        radius: f64,
    ) -> Result<Option<(f64, FittedContact)>, ExecutionError> {
        self.contact(fit, scratch, budget, meters, Some(radius))
    }

    fn contact(
        &self,
        fit: &ValidatedFit,
        scratch: &mut BodyFitScratch,
        budget: &ByteBudget,
        meters: &mut WorkMeters,
        strike_radius: Option<f64>,
    ) -> Result<Option<(f64, FittedContact)>, ExecutionError> {
        if self.seconds <= 0.0 {
            if strike_radius.is_some() { return Ok(None); }
            let root = JointTransform::heading(self.roots[0], self.heading);
            let (prepared, fraction) = scratch.sample(fit, self.height, root, self.clock, budget)?;
            return Ok(prepared.with_guard(self.guard).first_contact_at(fraction, self.flight, 0.0..=0.0, meters)?
                .map(|contact| (0.0, contact)));
        }
        if self.starts > self.until {
            return Ok(None);
        }
        let mut starts = self.starts;
        let mut phase = self.clock.map(|clock| clock.phase + starts * clock.rate);
        loop {
            let cell = self.clock.zip(phase).and_then(|(clock, phase)| clock.clip_cell(fit, phase));
            let layers: [PoseLayer<'static>; 2];
            let ([from, to], first, second) = if let Some(cell) = cell {
                layers = cell.layers;
                (cell.times, &layers[..1], &layers[1..])
            } else if let Some(clock) = self.clock {
                layers = [clock.layer(starts); 2];
                ([0.0, self.seconds], &layers[..1], &layers[1..])
            } else {
                ([0.0, self.seconds], &[][..], &[][..])
            };
            let ends = to.min(self.until);
            let duration = to - from;
            if duration <= 0.0 || ends < starts {
                return Err(ExecutionError::Invariant);
            }
            let fraction = |at: f64| ((at - from) / duration).clamp(0.0, 1.0);
            let root = |at, layers| PoseEndpoint {
                root: JointTransform::heading(
                    interpolate(self.roots[0], self.roots[1], at / self.seconds),
                    self.heading,
                ),
                layers,
                transition: None,
            };
            let fitted = scratch.prepare(fit, self.height, root(from, first), root(to, second), budget)?
                .with_guard(self.guard);
            let ray = [from, to].map(|at| interpolate(self.flight[0], self.flight[1], at / self.seconds));
            let interval = fraction(starts)..=fraction(ends);
            let contact = if let Some(radius) = strike_radius {
                fitted.first_striking_contact(ray, radius, interval, meters)?
            } else {
                fitted.first_contact(ray, 0.0, interval, meters)?
            };
            if let Some(contact) = contact {
                return Ok(Some((interpolate_time(from, to, contact.geometry.enter).clamp(starts, ends), contact)));
            }
            if ends == self.until {
                return Ok(None);
            }
            let Some(clock) = self.clock else { return Err(ExecutionError::Invariant); };
            // Advance from the authored phase computed at the exact interval
            // end. Avoid falling one representable value below that key.
            phase = Some((clock.phase + to * clock.rate).next_up());
            starts = ends;
        }
    }
}

fn interpolate_time(from: f64, to: f64, fraction: f64) -> f64 {
    from + (to - from) * fraction
}
