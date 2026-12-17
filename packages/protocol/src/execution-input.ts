import type {
  TimedReleaseProfile,
  TimedReleaseInput,
  ExecutionAssessment,
} from '@open-legend/domain/execution-input';
import type { SurfacePoint } from '@open-legend/spatial';
export type {
  TimedReleaseProfile,
  TimedReleaseInput,
  ExecutionAssessment,
} from '@open-legend/domain/execution-input';
/** The original destination identity survives an epoch change while the same walk runs. */
export interface WalkRef {
  inputEpoch: string;
  movementIntent: number;
}
export interface KnownPlaceRef {
  id: string;
  sourceId: string;
  revision: string;
}
export interface StorageSelection {
  containerId: string;
  rootId: string;
  placementRevision: number;
  geometryRevision: number;
}
export interface WorldInputScope {
  /** Monotone within this server generation, including lane-token changes. */
  revision: number;
  inputEpoch: string;
  /** Highest claimed movement intent in this epoch, including refused replacements. */
  movementIntent: number;
  movementPending: boolean;
  walk?: WalkRef & { actionId: string };
  movementInputToken: string;
  attackInputToken: string;
  renewalIntervalMs: number;
  expiryMs: number;
}
export interface SteeringProfile {
  /** Multiply by the permitted supporting surface or terrain footing factor. */
  baseMetresPerGameSecond: number;
  maxMetresPerGameSecond: number;
  canSteer: boolean;
  /** Maximum walkable rise/run. */
  maxSlope: number;
  effectiveAt: number;
}
/** Time processed at the confirmed pose, including a blocked step. */
export interface SteeringProgress {
  /** Last admitted edge of this steering intent. Distance settles independently. */
  admittedSequence?: number;
  retiredThrough: number;
  /** Settled game-seconds for this movement token, including retired directions. */
  totalGameSeconds: number;
  active: { sequence: number; gameSeconds: number } | null;
}
export interface AttackInputIdentity {
  inputEpoch: string;
  attackInputToken: string;
  gestureSequence: number;
}
export interface AttackGestureIdentity extends AttackInputIdentity {
  beginCommandId: string;
}
export type AttackExecutionControl =
  | ({ operation: 'begin' } & AttackInputIdentity)
  | ({ operation: 'release'; input: TimedReleaseInput } & AttackGestureIdentity)
  | ({ operation: 'confirm-review' } & AttackInputIdentity)
  | ({ operation: 'cancel' } & AttackGestureIdentity);
/** Ordered changes of intent on the sender's monotonic clock. Only Rust grants travel. */
export interface SteeringEdge {
  sequence: number;
  atUs: number;
  direction: { x: number; z: number };
}
export const MAX_STEERING_EDGES = 32;
interface SteeringIdentity {
  movementIntent: number;
  movementInputToken: string;
  movementSequence: number;
}
interface PendingRelease extends Omit<AttackGestureIdentity, 'inputEpoch'> {
  actionId: string;
}
export type WalkDestination =
  | { position: SurfacePoint; knownPlace?: never; storageApproach?: never; knownPlot?: never }
  | { knownPlace: KnownPlaceRef; position?: never; storageApproach?: never; knownPlot?: never }
  | { storageApproach: StorageSelection; position?: never; knownPlace?: never; knownPlot?: never }
  | {
      knownPlot: { reference: string; x: number; z: number };
      position?: never;
      knownPlace?: never;
      storageApproach?: never;
    };
export type RouteComparisonRequest = WalkDestination | { actionId: string };
export interface RouteComparison {
  ok: true;
  incomplete: boolean;
  options: {
    choice: string;
    avoid: boolean;
    exitOnly: boolean;
    exitTarget?: SurfacePoint;
    metres: number;
    seconds: number;
    exposureMetres: number;
    exposureSeconds: number;
    exposureLabel: string | null;
    entries: number;
    crossings: [number, number][];
  }[];
}
export type WorldInputUpdate =
  | ({ kind: 'destination'; choice?: string } & WalkRef & WalkDestination)
  | ({ kind: 'stop'; targetWalk?: WalkRef } & WalkRef)
  | (SteeringIdentity & {
      kind: 'steer';
      inputEpoch: string;
      direction: SteeringEdge['direction'];
      timing: {
        anchorSequence: number;
        sentUs: number;
        edges: SteeringEdge[];
        /** Immediate control loss fences through movementSequence. It carries no edges. */
        cancel: boolean;
      };
    })
  | ({ kind: 'renew'; inputEpoch: string; renewalSequence: number } & (
      | { movement: SteeringIdentity; pendingRelease?: PendingRelease }
      | { movement?: never; pendingRelease: PendingRelease }
    ));
export interface WorldInputResult {
  ok: boolean;
  code: string;
  message: string;
  inputScope: WorldInputScope;
  movementAccepted?: boolean;
  releaseAccepted?: boolean;
}
export interface AttackExecutionView {
  profile: TimedReleaseProfile;
  ready: boolean;
  releaseRequested: boolean;
  assessment?: ExecutionAssessment;
}
export interface AttackModeNotice {
  noticeSequence: number;
  occurrenceId: string;
  occurredAt: number;
  kind: 'own-offensive-action-admitted' | 'personally-experienced-assault';
}
