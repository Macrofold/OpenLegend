import assert from 'node:assert/strict';
import { z } from 'zod';
import { statistics } from './rust-profile/report-qualification.js';
import { visibilityModes, visibilitySeconds } from './witness-sustained-client-contract.js';

// Read only the sustained report fields used below. Verify the compact frame
// rows in place instead of copying every peer position into a second report.
const value = z.number();
const cpu = z.object({ cpuTicks: value });
const activity = z.object({
  placementAdvanced: z.array(z.string()),
  behaviorChanged: z.array(z.string()),
});
const frame = z.custom<[number, number, number, number, number, ...number[]]>(
  (row) => Array.isArray(row) && row.length >= 5 && row.every(Number.isFinite),
);
const report = z.object({
  start: value,
  end: value,
  configuration: z.object({
    visibilityMode: z.enum(visibilityModes),
    seconds: z.literal(visibilitySeconds),
    warmupSeconds: z.literal(5),
    movementMs: z.literal(1000),
    talkAt: z.array(value).length(0),
    fixtureAllowanceUsd: z.literal(0),
    baseGameSecondsPerRealSecond: value.positive(),
    expectedMeasuredMoves: value,
  }),
  coverage: z.object({ allMeasuredMovesAccepted: z.boolean(), allMeasuredMovesSent: z.boolean() }),
  progress: z.object({
    streamObservedFraction: value,
    fractionBounds: z.object({ lower: value.nullable(), upper: value.nullable() }).nullable(),
  }),
  resources: z.object({
    ticksPerSecond: value.positive(),
    samples: z
      .array(
        z.object({
          scheduledAt: value,
          at: value,
          application: cpu,
          browser: cpu,
          postgres: z.object({ cpuMicroseconds: value }),
        }),
      )
      .min(2),
  }),
  activity: z.object({ players: activity, animals: activity, npcs: activity }),
  players: z
    .array(
      z.object({
        measuredPatchFrames: value,
        stream: z.object({ receivedBytes: value }),
        samples: z.array(frame).min(1),
        commands: z.array(
          z.object({
            at: value,
            measured: z.boolean(),
            ok: z.boolean(),
            acknowledgedBeforeCutoff: z.boolean(),
            before: z.object({ x: value }),
            target: z.object({ x: value }),
            commandResponseMs: value.optional(),
            firstStreamMovementAt: value.optional(),
          }),
        ),
      }),
    )
    .min(1),
});

type Report = z.infer<typeof report>;

// Peers have no action IDs. For each directed pair, compare only the first
// changed position at or beyond the sender's matched game time, before takeover.
function observePeers(
  { players, end, configuration }: Report,
  exact: number[],
  directional: number[],
) {
  const mode = configuration.visibilityMode;
  const width = mode === '4' || mode === '24' ? Number(mode) : 0;
  const senders = players.map(({ samples, commands }) => {
    if (!width || players.length === 1) return [];
    const frames = new Map(samples.map((row) => [row[0], row]));
    return commands.flatMap((move, i) => {
      if (!move.measured || !move.ok || move.firstStreamMovementAt === undefined) return [];
      const sample = frames.get(move.firstStreamMovementAt);
      assert(sample, 'Missing position for a reported movement');
      const [, time, x, z] = sample;
      return [
        {
          at: move.at,
          until: commands[i + 1]?.at ?? end,
          time,
          x,
          z,
          direction: Math.sign(move.target.x - move.before.x),
        },
      ];
    });
  });
  let moved = 0;
  for (const [viewer, player] of players.entries()) {
    const group = Math.floor(viewer / (width + 1));
    const seen = new Map<
      number,
      { index: number; x: number; z: number; next: number; moved: boolean }
    >();
    for (const [index, row] of player.samples.entries()) {
      const [at, time, , , count] = row;
      assert(
        row.length === 5 + 3 * width && (mode === 'normal' || count === width),
        'Incorrect peer count',
      );
      for (let i = 5; i < row.length; i += 3) {
        const slot = row[i]! - 1,
          x = row[i + 1]!,
          z = row[i + 2]!;
        const prior = seen.get(slot);
        assert(
          Number.isInteger(slot) &&
            slot !== viewer &&
            Math.floor(slot / (width + 1)) === group &&
            prior?.index !== index,
          'Unexpected or duplicate peer',
        );
        if (!prior) {
          seen.set(slot, { index, x, z, next: 0, moved: false });
          continue;
        }
        prior.index = index;
        if (prior.x === x && prior.z === z) continue;
        prior.x = x;
        prior.z = z;
        if (!prior.moved) moved++;
        prior.moved = true;
        const moves = senders[slot];
        if (!moves) continue; // Solo uses existing NPCs and animals.
        while (at >= (moves[prior.next]?.until ?? Infinity)) prior.next++;
        const move = moves[prior.next];
        if (!move || at < move.at || time < move.time) continue;
        prior.next++;
        const same = Math.abs(x - move.x) < 1e-6 && Math.abs(z - move.z) < 1e-6;
        if (same) exact.push(at - move.at);
        if (same || move.direction * (x - move.x) > 1e-6) directional.push(at - move.at);
      }
    }
  }
  return {
    links: width * players.length,
    moved,
    opportunities: width * senders.reduce((n, moves) => n + moves.length, 0),
  };
}

/** Pool one population and mode after play. CPU uses elapsed time between
 * actual samples. Stream bytes cover each entire connection including setup. */
export function summarizeVisibility(runs: readonly { label: string; result: unknown }[]) {
  const http: number[] = [],
    motion: number[] = [],
    exact: number[] = [],
    directional: number[] = [];
  let wall = 0,
    server = 0,
    postgres = 0,
    client = 0,
    gameSeconds = 0,
    intendedGameSeconds = 0;
  let scheduled = 0,
    sent = 0,
    accepted = 0,
    lateReplies = 0,
    bytes = 0,
    patches = 0;
  let links = 0,
    moved = 0,
    opportunities = 0;
  // A delayed stream can put either boundary behind the server. Pool the
  // existing Inspect bounds by offered game time. Never omit a missing cut.
  const boundedSeconds: Record<'lower' | 'upper', number | null> = { lower: 0, upper: 0 };
  const repeats = runs.map(({ label, result }) => {
    const run = report.parse(result);
    const { configuration, resources, progress, activity, players, coverage } = run;
    const first = resources.samples[0]!,
      last = resources.samples.at(-1)!;
    assert(
      first.scheduledAt === run.start && last.scheduledAt === run.end && last.at > first.at,
      label + ': missing CPU boundaries',
    );
    wall += (last.at - first.at) / 1000;
    server += (last.application.cpuTicks - first.application.cpuTicks) / resources.ticksPerSecond;
    client += (last.browser.cpuTicks - first.browser.cpuTicks) / resources.ticksPerSecond;
    postgres += (last.postgres.cpuMicroseconds - first.postgres.cpuMicroseconds) / 1e6;
    const intended = configuration.seconds * configuration.baseGameSecondsPerRealSecond;
    gameSeconds += progress.streamObservedFraction * intended;
    intendedGameSeconds += intended;
    for (const side of ['lower', 'upper'] as const) {
      const fraction = progress.fractionBounds?.[side];
      const total = boundedSeconds[side];
      boundedSeconds[side] =
        fraction == null || total === null ? null : total + fraction * intended;
    }
    scheduled += configuration.expectedMeasuredMoves;
    const httpStart = http.length,
      motionStart = motion.length;
    for (const player of players) {
      bytes += player.stream.receivedBytes;
      patches += player.measuredPatchFrames;
      for (const move of player.commands) {
        if (!move.measured) continue;
        sent++;
        if (move.commandResponseMs !== undefined) http.push(move.commandResponseMs);
        if (!move.ok) continue;
        accepted++;
        if (!move.acknowledgedBeforeCutoff) lateReplies++;
        if (move.firstStreamMovementAt !== undefined)
          motion.push(move.firstStreamMovementAt - move.at);
      }
    }
    const peers = observePeers(run, exact, directional);
    links += peers.links;
    moved += peers.moved;
    opportunities += peers.opportunities;
    return {
      label,
      players: players.length,
      mode: configuration.visibilityMode,
      fullWorkload:
        coverage.allMeasuredMovesSent &&
        coverage.allMeasuredMovesAccepted &&
        activity.players.placementAdvanced.length === players.length &&
        (players.length === 1 || peers.moved === peers.links),
      streamSpeedPercent: progress.streamObservedFraction * 100,
      httpP95Ms: statistics(http.slice(httpStart))?.p95,
      motionP95Ms: statistics(motion.slice(motionStart))?.p95,
      savedPlayersMoved: activity.players.placementAdvanced.length,
      savedNPCsMoved: activity.npcs.placementAdvanced.length,
      savedAnimalsActive: new Set([
        ...activity.animals.placementAdvanced,
        ...activity.animals.behaviorChanged,
      ]).size,
    };
  });
  assert(repeats.length);
  const { players, mode } = repeats[0]!;
  assert(
    repeats.every((r) => r.players === players && r.mode === mode),
    'Mixed visibility runs',
  );
  return {
    players,
    mode,
    fullWorkload: repeats.every((r) => r.fullWorkload),
    cpuPercent: {
      server: (100 * server) / wall,
      postgres: (100 * postgres) / wall,
      client: (100 * client) / wall,
    },
    streamSpeedPercent: (100 * gameSeconds) / intendedGameSeconds,
    serverSpeedBoundsPercent: {
      lower:
        boundedSeconds.lower === null ? null : (100 * boundedSeconds.lower) / intendedGameSeconds,
      upper:
        boundedSeconds.upper === null ? null : (100 * boundedSeconds.upper) / intendedGameSeconds,
    },
    gameSeconds,
    intendedGameSeconds,
    scheduled,
    sent,
    accepted,
    lateReplies,
    missingMotion: accepted - motion.length,
    httpMs: statistics(http),
    motionMs: statistics(motion),
    meanStreamMB: bytes / runs.length / 1e6,
    patchesPerPlayerSecond: patches / runs.length / players / visibilitySeconds,
    peers: {
      links,
      moved,
      opportunities,
      exactMs: statistics(exact),
      directionalMs: statistics(directional),
    },
    runs: repeats,
  };
}
