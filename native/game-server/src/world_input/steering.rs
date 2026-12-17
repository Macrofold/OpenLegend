//! Device samples locate a direction change on the host clock. Only a credited
//! host interval can give that direction time in the simulation.
use super::*;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct SteeringTiming {
    anchor_sequence: u64,
    sent_us: u64,
    edges: Vec<Edge>,
    cancel: bool,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct Edge {
    sequence: u64,
    at_us: u64,
    direction: Direction,
}

#[derive(Clone, Copy)]
pub(super) struct Anchor {
    intent: u64,
    sequence: u64,
    device_us: u64,
    host: Instant,
}

impl Anchor {
    fn host_at(self, device_us: u64) -> Option<Instant> {
        let offset = Duration::from_micros(device_us.abs_diff(self.device_us));
        if device_us >= self.device_us {
            self.host.checked_add(offset)
        } else {
            self.host.checked_sub(offset)
        }
    }
}

pub(super) struct SteeringHistory {
    cutoff: Instant,
    pub(super) fenced: bool,
    anchor: Option<Anchor>,
    recent: VecDeque<Edge>,
}

impl SteeringHistory {
    pub(super) fn new(valid_since: Instant) -> Self {
        Self {
            cutoff: valid_since,
            fenced: false,
            anchor: None,
            recent: VecDeque::with_capacity(MAX_CLOSED_STEERING),
        }
    }

    pub(super) fn reset(&mut self, since: Instant) {
        self.cutoff = since;
        self.fenced = false;
        self.end();
    }

    pub(super) fn end(&mut self) {
        self.anchor = None;
        self.recent.clear();
    }

    pub(super) fn intent(&self) -> Option<u64> {
        self.recent
            .back()
            .and(self.anchor.map(|anchor| anchor.intent))
    }
}

struct ClockSegment {
    from: Instant,
    to: Instant,
    frontier: f64,
    ratio: f64,
}

impl ClockSegment {
    fn at(&self, host: Instant) -> f64 {
        self.frontier + host.saturating_duration_since(self.from).as_secs_f64() * self.ratio
    }
}

/// A late edge may straddle a rate change inside the lease. Adjacent offers
/// at the same rate share one segment. Older cuts outside the lease are final.
#[derive(Default)]
pub(super) struct SteeringClock {
    segments: VecDeque<ClockSegment>,
}

impl SteeringClock {
    pub(super) const STORAGE_BYTES: usize =
        MAX_CLOSED_STEERING * std::mem::size_of::<ClockSegment>();

    pub(super) fn record(&mut self, from: Instant, to: Instant, frontier: f64, ratio: f64) {
        if to <= from {
            return;
        }
        while self
            .segments
            .front()
            .is_some_and(|cut| to.duration_since(cut.to) > EXPIRES)
        {
            self.segments.pop_front();
        }
        if let Some(last) = self.segments.back_mut()
            && last.to == from
            && last.ratio == ratio
            && (last.at(from) - frontier).abs() <= 8.0 * f64::EPSILON * frontier.abs().max(1.0)
        {
            last.to = to;
            return;
        }
        if self.segments.len() == MAX_CLOSED_STEERING {
            // A storm of speed changes reduces the available lookback.
            self.segments.pop_front();
        }
        self.segments.push_back(ClockSegment {
            from,
            to,
            frontier,
            ratio,
        });
    }

    fn through(&self) -> Option<Instant> {
        self.segments.back().map(|cut| cut.to)
    }

    fn at(&self, host: Instant) -> Option<f64> {
        self.segments
            .iter()
            .find(|cut| host <= cut.to)
            .map(|cut| cut.at(host))
    }
}

impl Window {
    /// Only movement actually available inside the proposed simulation interval
    /// needs a native input record and an authority check at commit.
    pub(super) fn overlaps(&self, from: f64, to: f64) -> bool {
        self.ends.min(to) > self.starts.max(from)
    }

    fn open(
        host: Instant,
        floor: f64,
        expires: Instant,
        direction: &Direction,
        clock: &SteeringClock,
    ) -> Self {
        // The input is directional. Accept a unit vector at the precision of
        // either client, then use a unit-length vector throughout simulation.
        let length = direction.x.hypot(direction.z);
        let mut window = Self {
            // A turn, a new press, and a new control scope each start a fresh
            // window. Renewing the current edge simply extends its lifetime.
            wait: None,
            host_start: host,
            host_stop: None,
            starts: floor,
            ends: floor,
            expires,
            direction: Direction {
                x: direction.x / length,
                z: direction.z / length,
            },
            renewal: 0,
            game_seconds: 0.0,
        };
        for cut in &clock.segments {
            window.credit(cut.from, cut.to, cut.frontier, cut.ratio);
        }
        window
    }

    pub(super) fn credit(&mut self, from: Instant, to: Instant, frontier: f64, ratio: f64) {
        let start = self.host_start.max(from);
        let end = self
            .host_stop
            .unwrap_or(self.expires)
            .min(self.expires)
            .min(to);
        if end <= start {
            return;
        }
        if self.ends <= self.starts {
            self.starts = self
                .starts
                .max(frontier + (start - from).as_secs_f64() * ratio);
        }
        self.ends = self.ends.max(frontier + (end - from).as_secs_f64() * ratio);
    }

    fn close(&mut self, host: Instant, clock: &SteeringClock) {
        let stop = self
            .host_stop
            .unwrap_or(self.expires)
            .min(host)
            .min(self.expires);
        self.host_stop = Some(stop);
        if let Some(end) = clock.at(stop) {
            self.ends = self.ends.min(end).max(self.starts);
        }
    }

    pub(super) fn settled(&self, through: Option<Instant>, accepted_at: f64) -> bool {
        self.host_stop.is_some_and(|stop| {
            stop <= self.host_start
                || (through.is_some_and(|at| stop <= at) && self.ends <= accepted_at)
        })
    }
}

pub(super) enum SteeringAdmission {
    Duplicate,
    Stale,
    Fence,
    Expired,
}

pub(super) struct SteeringPlan<'a> {
    fresh: &'a [Edge],
    anchor: Anchor,
}

impl SteeringPlan<'_> {
    pub(super) fn last_press(&self) -> Option<u64> {
        self.fresh
            .iter()
            .rev()
            .find(|edge| !neutral(&edge.direction))
            .map(|edge| edge.sequence)
    }

    pub(super) fn closing_release(&self) -> bool {
        self.fresh.len() == 1 && neutral(&self.fresh[0].direction)
    }

    fn cutoff(&self, received: Instant) -> Instant {
        self.anchor
            .host_at(self.fresh[0].at_us)
            .expect("validated sample")
            .min(received)
    }
}

impl SteeringUpdate {
    /// Check the envelope once, before a packet can expire or supersede any
    /// live input. Ordering against a changing cursor is checked separately.
    pub(super) fn valid(&self) -> bool {
        let timing = &self.timing;
        if !(1..=MAX_SAFE_INTEGER).contains(&self.movement_sequence)
            || !(1..=self.movement_sequence).contains(&timing.anchor_sequence)
            || timing.sent_us > MAX_SAFE_INTEGER
        {
            return false;
        }
        if timing.cancel {
            return timing.edges.is_empty() && neutral(&self.direction);
        }
        timing.edges.last().is_some_and(|edge| {
            edge.sequence == self.movement_sequence
                && same_direction(&self.direction, &edge.direction)
        }) && timing.edges.iter().all(|edge| {
            (timing.anchor_sequence..=self.movement_sequence).contains(&edge.sequence)
                && edge.at_us <= timing.sent_us
                && valid_direction(&edge.direction)
        }) && timing
            .edges
            .windows(2)
            .all(|pair| pair[0].sequence < pair[1].sequence && pair[0].at_us <= pair[1].at_us)
    }

    pub(super) fn cancel(&self) -> bool {
        self.timing.cancel
    }
}

impl Input {
    pub(super) fn can_cancel(&self, request: &SteeringUpdate) -> bool {
        request.movement_sequence > self.sequence
            && (if request.movement_intent > self.scope.movement_intent {
                request.timing.anchor_sequence > self.sequence
            } else {
                self.history.anchor.is_some_and(|anchor| {
                    anchor.intent == request.movement_intent
                        && anchor.sequence == request.timing.anchor_sequence
                })
            })
    }

    /// Check only the currently unconfirmed suffix. Concurrent copies can
    /// advance this cursor between claim and settlement, so neither a plan
    /// nor an eligibility decision crosses a world turn.
    pub(super) fn prepare_steering<'a>(
        &self,
        request: &'a SteeringUpdate,
        received: Instant,
    ) -> Result<SteeringPlan<'a>, SteeringAdmission> {
        use SteeringAdmission::*;
        let timing = &request.timing;
        if self.history.fenced || request.movement_input_token != self.scope.movement_input_token {
            return Err(Stale);
        }
        let starting = request.movement_intent > self.scope.movement_intent;
        let (anchor, cursor) = if starting {
            if timing.anchor_sequence <= self.sequence {
                return Err(Stale);
            }
            let last = timing.edges.last().ok_or(Stale)?;
            (
                Anchor {
                    intent: request.movement_intent,
                    sequence: timing.anchor_sequence,
                    device_us: last.at_us,
                    host: received,
                },
                timing.anchor_sequence - 1,
            )
        } else {
            let anchor = self
                .history
                .anchor
                .filter(|anchor| {
                    anchor.intent == request.movement_intent
                        && anchor.sequence == timing.anchor_sequence
                })
                .ok_or(Stale)?;
            (anchor, self.sequence)
        };
        let split = timing.edges.partition_point(|edge| edge.sequence <= cursor);
        let (copies, fresh) = timing.edges.split_at(split);
        let mut retained = false;
        for edge in copies {
            if let Some(old) = self
                .history
                .recent
                .front()
                .and_then(|first| edge.sequence.checked_sub(first.sequence))
                .and_then(|i| self.history.recent.get(i as usize))
            {
                if edge.at_us != old.at_us || !same_direction(&edge.direction, &old.direction) {
                    return Err(Stale);
                }
                retained = true;
            }
        }
        let Some(first) = fresh.first() else {
            return Err(if retained { Duplicate } else { Stale });
        };
        let plan = SteeringPlan { fresh, anchor };
        if (starting || self.history.intent().is_none()) && plan.last_press().is_none() {
            return Err(Stale);
        }
        if received + EXPIRES <= Instant::now() {
            return Err(Expired);
        }
        if timing.edges.len() > MAX_CLOSED_STEERING
            || first.sequence != cursor + 1
            || fresh
                .windows(2)
                .any(|pair| pair[1].sequence != pair[0].sequence + 1)
            || (!starting
                && self
                    .history
                    .recent
                    .back()
                    .is_some_and(|old| old.at_us > first.at_us))
        {
            return Err(Fence);
        }
        for edge in fresh {
            if timing.sent_us - edge.at_us > EXPIRES.as_micros() as u64 {
                return Err(Expired);
            }
            let Some(host) = anchor.host_at(edge.at_us) else {
                return Err(Stale);
            };
            if host > received + EXPIRES || received.saturating_duration_since(host) > EXPIRES {
                return Err(Expired);
            }
        }
        // A new gesture can clip an older scheduled turn entirely. Its remaining
        // windows still share the same slots with the new anchor.
        let first_host = anchor.host_at(first.at_us).expect("validated sample");
        let boundary = if starting {
            first_host.min(received)
        } else {
            first_host
        }
        .max(self.history.cutoff);
        let mut windows = self.closed_steering.len() + usize::from(self.steering.is_some());
        if windows + fresh.len() > MAX_CLOSED_STEERING {
            if starting {
                windows = self
                    .closed_steering
                    .iter()
                    .filter(|closed| closed.window.host_start < boundary)
                    .count();
                windows += usize::from(
                    self.steering
                        .as_ref()
                        .is_some_and(|w| w.host_start < boundary),
                );
            } else if self
                .steering
                .as_ref()
                .is_some_and(|w| w.host_start >= boundary)
            {
                windows -= 1;
            }
            // Equal timestamps in one batch are legal and consume no slot
            // between them. Likewise for edges clipped by an earlier click.
            for (index, edge) in fresh.iter().enumerate() {
                if neutral(&edge.direction) {
                    continue;
                }
                let start = anchor
                    .host_at(edge.at_us)
                    .expect("validated sample")
                    .max(boundary);
                if fresh.get(index + 1).is_none_or(|next| {
                    anchor.host_at(next.at_us).expect("validated sample") > start
                }) {
                    windows += 1;
                }
            }
            if windows > MAX_CLOSED_STEERING {
                return Err(Fence);
            }
        }
        Ok(plan)
    }

    /// One nondecreasing boundary for both sides of a mode switch. Do not
    /// shift later samples when a previous click clipped the first edge.
    pub(super) fn switch_steering(
        &mut self,
        host: Instant,
        clock: &SteeringClock,
        accepted_at: f64,
    ) {
        let cutoff = host.max(self.history.cutoff);
        self.history.cutoff = cutoff;
        self.history.end();
        self.closed_steering.retain_mut(|closed| {
            closed.window.close(cutoff, clock);
            !closed.window.settled(clock.through(), accepted_at)
        });
        self.close_direction(cutoff, clock, accepted_at);
        self.held_for_advance = None;
    }

    pub(super) fn start_steering(
        &mut self,
        plan: SteeringPlan<'_>,
        received: Instant,
        clock: &SteeringClock,
        accepted_at: f64,
    ) {
        self.switch_steering(plan.cutoff(received), clock, accepted_at);
        self.sequence = plan.anchor.sequence - 1;
        self.history.anchor = Some(plan.anchor);
    }

    fn close_direction(&mut self, host: Instant, clock: &SteeringClock, floor: f64) {
        if let Some(mut window) = self.steering.take() {
            window.close(host, clock);
            if !window.settled(clock.through(), floor) {
                self.closed_steering.push_back(ClosedWindow {
                    sequence: self.sequence,
                    window,
                });
            }
        }
    }

    /// The complete suffix fits in the controller's preallocated queues. This
    /// step must not fail after an exact native walk cancellation has committed.
    pub(super) fn install_steering(
        &mut self,
        plan: SteeringPlan<'_>,
        received: Instant,
        clock: &SteeringClock,
        floor: f64,
    ) {
        self.closed_steering
            .retain(|w| !w.window.settled(clock.through(), floor));
        for edge in plan.fresh {
            let host = plan
                .anchor
                .host_at(edge.at_us)
                .expect("validated sample")
                .max(self.history.cutoff);
            self.close_direction(host, clock, floor);
            if !neutral(&edge.direction) {
                self.steering = Some(Window::open(
                    host,
                    floor,
                    received + EXPIRES,
                    &edge.direction,
                    clock,
                ));
            }
            self.sequence = edge.sequence;
            if self.history.recent.len() == MAX_CLOSED_STEERING {
                self.history.recent.pop_front();
            }
            self.history.recent.push_back(Edge {
                sequence: edge.sequence,
                at_us: edge.at_us,
                direction: Direction {
                    x: edge.direction.x,
                    z: edge.direction.z,
                },
            });
        }
    }
}

fn neutral(direction: &Direction) -> bool {
    direction.x == 0. && direction.z == 0.
}

fn same_direction(lhs: &Direction, rhs: &Direction) -> bool {
    lhs.x == rhs.x && lhs.z == rhs.z
}

fn valid_direction(direction: &Direction) -> bool {
    let length = direction.x.hypot(direction.z);
    length == 0.0 || (length - 1.0).abs() <= 2.0 * f64::from(f32::EPSILON)
}
