import type { GameView, WalkRef } from '@open-legend/protocol';
import type { SurfacePoint, WorldPoint } from '@open-legend/spatial';

export const movementIntervalMs = 1000;
export const movementOffsetMs = (index: number) => 150 + index * 29;
export const visibilityModes = ['normal', 'off', '0', '4', '24'] as const;
export type VisibilityMode = (typeof visibilityModes)[number];
export const visibilitySeconds = 12;

export interface SustainedPlayer {
  actorId: string;
  accountId: string;
  cookie: string;
  clientId: string;
  destinations: readonly SurfacePoint[];
}

export interface SustainedClientSettings {
  root: string;
  driverDirectory: string;
  base: string;
  players: SustainedPlayer[];
  visibilityMode?: VisibilityMode;
  combat?: SustainedCombat;
}

export interface SustainedCombat {
  appearance: string;
  position: WorldPoint;
  point: WorldPoint;
  offsetsMs: readonly number[];
}

export interface SustainedStart {
  go: true;
  began: number;
  start: number;
  end: number;
}

export interface SustainedAttempt {
  slot: number;
  scheduledAt: number;
  at: number;
  completedAt: number;
  sent: boolean;
  status?: number;
  ok: boolean;
  code?: string;
  error?: string;
}

export interface SustainedMove extends SustainedAttempt {
  walk?: WalkRef;
  actionId?: string;
  before: WorldPoint;
  beforeActionId?: string;
  target: SurfacePoint;
  firstStreamWalkMs?: number;
  firstStreamRouteMs?: number;
  firstStreamMovementAt?: number;
  firstStreamMovementMatchedBy?: 'action-id' | 'destination';
}

export interface SustainedShot {
  scheduledAt: number;
  aim?: SustainedAttempt & { commandId: string; actionId?: string };
  aimView?: {
    lastReceiptAt?: number;
    aimSeenAt?: number;
    readySeenAt?: number;
    aimLostAt?: number;
  };
  release?: SustainedAttempt & { commandId: string };
  problem?: string;
}

export interface ScheduleObservation {
  kind: 'presence' | 'movement';
  slot: number;
  scheduledAt: number;
  at: number;
  disposition: 'offered' | 'failed' | 'late-skipped' | 'stopped-skipped';
}

export interface SustainedStreamClose {
  reason: 'disconnect' | 'failure';
  receivedAtMs: number;
  incompleteFrame: boolean;
  error?: string;
}

export interface SustainedStreamStats {
  statusCode?: number;
  receivedBytes: number;
  frames: number;
  resetFrames: number;
  patchFrames: number;
  commentFrames: number;
  observedActions: number;
}

export interface SustainedPlayerResult {
  actorId: string;
  commands: SustainedMove[];
  shots?: SustainedShot[];
  presence: SustainedAttempt[];
  lateness: ScheduleObservation[];
  streamObservedPositionChange: boolean;
  measuredPatchFrames: number;
  /** Visibility only. Receipt ms, game seconds, own x/z, entity count, then peer slot/x/z triples. */
  samples?: number[][];
  stream: SustainedStreamStats & { close: SustainedStreamClose };
}

export interface SustainedClockReceipt
  extends Pick<GameView['clock'], 'paused' | 'pauseReason' | 'speed' | 'preparingNavigation'> {
  at: number;
  gameSeconds: number;
}

export interface SustainedClockSample {
  boundary: number;
  receipt?: SustainedClockReceipt;
}

export interface SustainedClientResult {
  pockets: SustainedPlayerResult[];
  clock: SustainedClockSample[];
  firstPause?: SustainedClockReceipt;
}

export type SustainedHostMessage =
  | SustainedClientSettings
  | SustainedStart
  | { stop: true }
  | { observationsFinished: true };

export type SustainedClientMessage =
  | { booted: true }
  | { ready: true; commandEpochs: string[] }
  | { clockStarted: { receivedAt: number; gameSeconds: number } }
  | { streamFailure: { pocket: number; error?: string; streamClose: SustainedStreamClose } }
  | { offeredEnd: { offeredAtUnixMs: number; observedAtUnixMs: number } }
  | { result: SustainedClientResult };
