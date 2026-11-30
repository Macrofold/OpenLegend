import { expressionProblem, commitExpression } from './expressions.js';
import { prepareNativeValueHolds, heldStatusRates, type NativeValueHold, type NativeValueHoldContext } from './native-value-holds.js';
import itemMoveCopy from './worlds/base/item-move-copy.json' with { type: 'json' };
import equipmentCopy from './worlds/base/equipment-copy.json' with { type: 'json' };
import recordCopy from './recipe-record-copy.json' with { type: 'json' };
import activityLearningCopy from './activity-learning-copy.json' with { type: 'json' };
import inspectionCopy from './inventory-inspection-copy.json' with { type: 'json' };
import { selectedOccurrenceRules } from './world-composition.js';
import { selectedMovementRules, selectedTimeRules } from './world-composition.js';
import { beginPerceptionMeasurements } from './perception-timing.js';
import { beginAttentionPreparation } from './attention.js';
import { materializeNativeEntity } from './native-values.js';
import { currentContactGet } from './perception-current.js';
import {
  selectedCommitmentLimit,
  selectedOutwardBodyNotice,
  selectedSpeechAction,
  selectedOrdinaryActionRules,
  selectedFeedingTerms,
} from './world-composition.js';
import { effectiveBodyProfile } from './spatial-state.js';
import type { NativeMechanicsDiscard } from './diagnostic-counters.js';
import { referencedReceivedValues, type ReceivedValueState } from './received-values.js';
import { settleDetectionSupport } from './perception-support.js';
import {
  beginPerceptionPhase,
  endCurrentEvidence,
  recentExposureEpisode,
  reconcileVisualEvidence,
  currentBodyValue,
  currentObservedBodyIds,
  nextPerceptionWorkAt,
  perceptionMeasurementWork,
  selectVisualAttention,
  finishVisualReception,
  beginCurrentReception,
  continuePerceptionWork,
  reconcileAttendedTemporalEvidence,
} from './perception-evidence.js';
import { beginSemanticWork } from './semantic-opportunities.js';
import { BASE_SKILLED_TEXT } from './worlds/base/skilled-execution.js';
import gatheringCopy from './worlds/base/gathering-copy.json' with { type: 'json' };
import {
  localPoseBoundary,
  localPoseBlocksWork,
  restoreLocalPose,
  settleLocalPoses,
} from './local-avoidance.js';
import {
  attackExecutionEvidence,
  bindAttackExecution,
  attackExecutionCurrent,
  attackExecutionFactor,
  attackExecutionScore,
  attackSubject,
} from './combat-execution.js';
import { evaluateTimedRelease, type AdmittedWorldInput } from './execution-input.js';
import { moveAlongPath, orderedMovementTracks } from './action-movement.js';
import { canSteer, playerInputBoundary, preparePlayerSteering } from './player-steering.js';
import {
  routineObservationDue,
  takeRoutineObservation,
  initializeSightContinuation,
  completeSightWork,
  sightScopeDue,
  type RoutineObservation,
} from './perception-timing.js';
import { currentDetailedAttention } from './attention.js';
import { beginNativeChangeFeed, takeNativeChanges } from './native-change-feed.js';
import {
  pendingNavigationEntityIds,
  navigationMembershipChanged,
  nativeEntityGroups,
} from './entity-index.js';
import { NativeStatusPreparation } from './native-status-preparation.js';
import type { TemporalEvidenceState, TemporalPage } from './temporal-evidence.js';
import { temporalPageSelectionSource } from './temporal-frames.js';
import { foragingProfile } from './native-foraging.js';
import {
  nativeForagingDue,
  nativeForagingIntention,
  noteNativeForagingAdmission,
  noteNativeForagingFailure,
} from './worlds/base/foraging.js';
import {
  prepareNativeFeeding,
  nativeFeedingProblem,
  completeNativeFeeding,
} from './native-feeding.js';
import { cooperationTermsLabel } from './cooperation.js';
import {
  isCompactCommand,
  prepareCompact,
  reconcileCompacts,
  endCeasefiresForChosenHarm,
  knownCeasefireConsequence,
  compactTermsLabel,
} from './social-compacts.js';
import {
  cooperationWorkProblem,
  bindCooperationWork,
  recordCooperationPlacement,
  cooperationConstructionGrant,
} from './outings.js';
import { endsConstructionConsent } from './construction-contributions.js';
import { pendingBoundaryExitPreparation } from './boundary-assemblies.js';
import {
  prepareBoundaryImpact,
  boundaryImpactProblem,
  reserveBoundaryImpact,
  completeBoundaryImpact,
  boundaryImpactRecovery,
} from './boundary-impacts.js';
import type { BoundaryExitPreparations } from './boundary-exits.js';
import { nativeOperationFields } from './native-command-contracts.js';
import {
  prepareGateAction,
  gateWorkProblem,
  gateUseUnchanged,
  claimGateWork,
  releaseGateWork,
} from './gate-operations.js';
import { commitGateUse } from './assemblies.js';
import type { CampAssetPermission } from './camp-asset-permissions.js';
import { resolveConsumptionStock } from './consumption-stock.js';
import {
  prepareHearthAction,
  reserveHearthMaterials,
  hearthWorkProblem,
  completeHearth,
} from './hearths.js';
import { canAddressSpeech } from './speech.js';
import { tracksMaterialOrigins } from './material-inventory.js';
import {
  CONSTRUCTION_PERMISSION_LIMITS,
  nextContributionDeadline,
  expireConstructionContributions,
  constructionPermissionBatch,
  applyConstructionPermissionEffect,
  recordMaterialAcquisition,
  recordAssemblyPermissionEffect,
  absorbConstructionPermissionBatch,
  finishConstructionPermissionBatch,
  gatherMaterialPermission,
  currentGatherMaterialPermission,
  prepareConstructionPermissions,
  type ConstructionPermissionBatch,
  type ConstructionPermissionPreparation,
} from './construction-permissions.js';
import { expireSensoryAwareness } from './experience.js';
import {
  nativeRefugePreparationReady,
  type NativeRefugePreparations,
} from './native-response-navigation.js';
import { nativeResponseProfile, type NativeLocomotion } from './native-response.js';
import type { NativeRefugeRoute } from './native-response-refuge.js';
import { navigationResultProblem } from './navigation-result.js';
import { AnimalWorkQueue, type AnimalWorkPreparation } from './animal-work-queue.js';
import { entityGet, entityOwn } from './entity-collection.js';
import {
  prospectiveWork,
  validResponsePurpose,
  type ProspectiveWork,
  type WorkTransitionMode,
} from './action-capabilities.js';
import {
  selectOffense,
  reconcileCombatSight,
  expireCombatEncounters,
  retainCombatRecovery,
  encounterPreferenceProblem,
  changeEncounterPreference,
  reconcileOwnOffenseCommitments,
} from './combat-encounters.js';
import { orderedRecordOwn, orderedRecordSet } from './ordered-record.js';
import { inventoryGroupReason, moveInventoryGroup, dropInventoryGroup } from './inventory-group.js';
import {
  baseRangedTargetPoint,
  BASE_EVASION_TEXT,
  BASE_RANGED_TEXT,
} from './worlds/base/ranged-counterplay.js';
import { prepareEvasion } from './evasion.js';
import { recordSemanticChange, captureStateChanges, stateChangesSince } from './dependencies.js';
import { statusWorkFits } from './native-work.js';
import {
  bindAim,
  holdAim,
  aimProblem,
  pointShotProblem,
  pointShotSubjects,
  captureAimMotion,
  retargetAim,
  observeAimMotion,
  releaseShot,
  captureProjectileBodies,
  advanceProjectiles,
  settleProjectiles,
  projectileBoundary,
} from './ranged.js';
import { evaluateAssemblyRest, reconcileConstructionAuthority } from './assembly-use.js';
import {
  captureMaterialExposure,
  integrateMaterialExposure,
  weatherBoundary,
} from './material-exposure.js';
import {
  evaluateAssemblyPhase,
  materialAuthorized,
  assemblyStances,
  flexibleAssemblyFamily,
  reserveAssemblyPhase,
  commitAssemblyPhase,
  assemblyWorkBoundary,
  assemblyPermission,
  assemblyPhaseSeconds,
} from './assemblies.js';
import type { ConstructionPermission } from './assembly-types.js';
import {
  equipmentEquipOutcome,
  BASE_EQUIPMENT_COPY,
  BASE_GUARD_TEXT,
} from './worlds/base/shield-defense.js';
import { atomicObjects } from './item-handling.js';
import { equippedItem, equipmentConflicts, equipmentProblem, isEquipped } from './equipment.js';
import {
  commitContactImpact,
  currentGuardProfile,
  recoverGuard,
  combatRecoveryDeadline,
} from './contact-defense.js';
import {
  competenceValue,
  toolPracticeDefinition,
  practiceDefinition,
  handlingAccuracy,
  creditRelease,
  practiceLaneProblem,
} from './practical-competence.js';
import {
  applyCoaching,
  coachingProblem,
  coachingChoiceOutcome,
  endsCoachingConsent,
  coachingFor,
  registerFeedback,
  observeCoachedRelease,
  completeFeedback,
  feedbackWaiting,
  reconcileActorCoaching,
  reconcileCoaching,
} from './coaching.js';
import { hasOtherTargetUser } from './entity-index.js';
import {
  preparationDefinition,
  preparationForBinding,
  preparationPin,
  cookingClaims,
} from './food-preparation.js';
import preparationCopy from './food-preparation-messages.json' with { type: 'json' };
import activityResultCopy from './activity-result-copy.json' with { type: 'json' };
import {
  castDefinition,
  castGeometryProblem,
  castBindingProblem,
  castSourcePin,
} from './finite-casts.js';
import { subjectNarration, person, presentVerb, nativeText } from './narration.js';
import { prepareRecipeLearning, readRecipeRecord } from './recipe-records.js';
import { learnRecipe } from './knowledge.js';
import { namePhrase } from '@open-legend/language';
import {
  ACTIVITY_LIMITS,
  beginActivity,
  prepareActivity,
  endActivity,
  bindActivityAction,
  occurrenceFor,
  activityRecordingContext,
  activityCompletionProblem,
  type ActivityOutput,
} from './action-experience.js';
import {
  craftStartedText,
  nativeActivityView,
  selectedRoutineMovement,
} from './world-composition.js';
import {
  validateInstalledRecipe,
  recipeVisibleDependencies,
  recipeMechanicalPin,
} from './invention-families.js';
import {
  rangedPolicy,
  rangedTargetAllowed,
  rangedAccuracy,
  rangedApproachRange,
  shotPreparationSeconds,
} from './ranged-policy.js';
import {
  executeHandover,
  prepareItemOffer,
  contributionWithdrawalProblem,
  itemOfferReplyProblem,
  offerRecipientProblem,
  reconcileItemOffers,
} from './handover.js';
import {
  BASE_FIRE_CARE,
  completeFireCare,
  fireCareProblem,
  fireCareStartText,
  fireStockGuard,
  bindFireFuel,
  isFireCareCommand,
} from './worlds/base/fire.js';
import { isRecordedActivityCommand, recordActivityEffect } from './action-experience.js';
import {
  startLearnedActivity,
  startRequestedActivity,
  reconcileActivityControl,
  requestedActivityProblem,
  firstRequestedActivityCommand,
  firstRemainingActivityCommand,
  admitActivityAttempt,
  activeActivityControl,
} from './activity-execution.js';
import { transferStock, prepareStockTransfer } from './stock-transfer.js';
import {
  activityCommandSupported,
  nativeCommandSupported,
  installedActionMeaning,
} from './activity-hosts.js';
import { isSpeechVolume } from './acoustics.js';
import { isSpeechTargetRole } from './speech.js';
import { SIGHTING_POLICY } from './worlds/base/senses.js';
import {
  prepareExposure,
  perceptionEpisodeId,
  snapshotEncounters,
  type EncounterBaseline,
} from './encounter-cache.js';
import {
  createCrossingCache,
  forgetCrossings,
  motionTravelBounds,
  motionReach,
  nativeMotionInterval,
  reconcileCrossings,
  sensoryCrossingBound,
} from './motion-boundaries.js';
import { stateChangeRevision } from './dependencies.js';
import {
  canAccessContainer,
  accessiblePossession,
  possessionItems,
  inventoryWorkReason,
} from './object-access.js';
import { advanceAppraisals } from './appraisals.js';
import {
  WorkBudgetError,
  meteredIterator,
  WORK_LIMITS,
  withWorkMeter,
  chargeWork,
  inWorkGroup,
} from './work-budget.js';
import { worldRootEntities } from './entity-index.js';
import {
  itemFor,
  equipLot,
  unequipLot,
  moveLot,
  splitLot,
  mergeLots,
  custodian,
  itemContainerCapacity,
} from './objects.js';
import { worldPosition, worldSupport, worldPlacement } from './spatial-state.js';
import { activelyParticipates } from './participation-state.js';
import { finishSimulatedExits } from './participation.js';
import {
  territorialIntention,
  updateTerritorialPlace,
  territorialReviewDue,
  renewQuietTerritorialReview,
  nextTerritorialReview,
  territorialRefusal,
  admitTerritorialDetour,
  territorialDetourAvailable,
  noteTerritorialInjury,
} from './territorial-threat.js';
import {
  attackPermissionProblem,
  attackReviewProblem,
  lethalPermission,
  type LethalPermission,
} from './combat-consent.js';
import {
  respawnPlayer,
  reincarnationPolicy,
  scarTreatmentProblem,
  completeScarTreatment,
  scarFactor,
} from './reincarnation.js';
import { advanceRemains } from './remains.js';
import {
  nativeResponseDecision,
  nativeResponseDue,
  admitNativeFlightChoices,
  reconcileNativeExposure,
  observeNativeAttackPreparation,
  nativeWanderRoute,
  recordAnimalClockWrite,
  expireNativeAcousticPatterns,
  advanceAnimalWanderClock,
  animalWanderNeedsCountdown,
  animalWanderRemaining,
  reconcileAnimalWander,
} from './native-response-controller.js';
import { prepareNativeDangerSources } from './native-response-danger.js';
import { actionTargetsCurrent } from './action-targets.js';
import { observerDescription, observerName } from './worlds/base/knowledge.js';
import { setBodyHealth } from './body-state.js';
import {
  prepareManufacture,
  prepareManufactureStock,
  reserveManufactureTools,
  manufactureToolProblem,
  manufactureOutputLots,
} from './manufacture.js';
import {
  ResourceReservationError,
  applyResourceGroup,
  availableItemQuantity,
  itemHasReservations,
  reconcileResourceReservations,
  releaseInvocationResources,
  heldInvocationResources,
  availableResource,
  itemDefinitionPin,
  readResource,
  resourcesAfterEnding,
  resourceGroupProblem,
  type ResourceAvailability,
  type ResourceOperation,
} from './resource-claims.js';
import { sameDefinitionPin } from './state-owners.js';
import { BASE_ACTION_DEFAULTS } from './worlds/base/action-defaults.js';
import {
  BASE_FAMILY_FACTS,
  nativeMovementSpeed,
} from './worlds/base/actions.js';
import { nativeInterval, refineNativeInterval } from './temporal-boundaries.js';
import { TIME_EPSILON, normalSpeedSeconds } from './simulation-time.js';
import { BASE_TIME_POLICY } from './worlds/base/time.js';
import {
  advanceCommitments,
  unresolvedCommitmentCount,
  retainsCommitmentSchedule,
} from './commitments.js';
import {
  canHandleItems,
  portableItems,
  pickUpItems,
  dropItems,
  dropItemReason,
  itemsForOwner,
} from './item-handling.js';
import {
  strikeDefinition,
  supportsStrike,
  strikeLocomotion,
  actionHasMotion,
  movingStrikeInReach,
  movingStrikeStance,
} from './strikes.js';
import { inspectPossessions, recordInspectedItems } from './inventory-inspection.js';
import { exposedPlaces, placeLandmarkIndex } from './places.js';
import { reconcileConditions } from './conditions.js';
import { gatheringYield, gatheringBindingProblem } from './gathering.js';
import { FOLLOW_RULES, followState, updateFollowPath, followUnavailable } from './follow.js';
import { FOLLOW_OUTCOMES } from './worlds/base/navigation.js';
import { updateContactEpisodes } from './contact-acquisition.js';
import { confirmActionRevision, activityCommandSyntax } from './agency.js';
import { current, isDraft } from 'immer';
import {
  distance3D,
  finitePoint,
  interpolate,
  MOVEMENT,
  SPATIAL_LIMITS,
  surfaceById,
  prepareSightBatch,
  prepareWalkingBatch,
  type WalkingSegment,
  completeGeometryBatch,
  type GeometryBatch,
  type SightRay,
  type RoutePlan,
  type NavigationRequest,
  type NavigationResult,
  type SurfacePoint,
} from '@open-legend/spatial';
import {
  bodyProfile,
  setSpatialPosition,
  spatialMap,
  supportedPosition,
  releaseGroundedFlight,
} from './spatial-state.js';
import { advanceFlight, landingDue, LandingOccupancy } from './flight.js';
import {
  withdrawAttempt,
  replaceGoals,
  seedAgency,
  cancelPlan,
  discardSuspended,
  suspendCurrentWork,
  finishPlanAction,
  readyPlanStep,
  recordPlanDispatch,
  isActivityCommand,
  resolvePlanCommand,
  suspendedWorkProblem,
  resumeWorkByChoice,
} from './agency.js';
import {
  bodyPolicy,
  bodyNarration,
  applicableConsumption,
  canRecoverAtCamp,
} from './body-policy.js';
import { readState, stateAddress, writeState } from './state-owners.js';
import {
  attributeDefinition,
  definitionPin,
  readAttribute,
  rawHealthValue,
  advanceReservoirs,
} from './world-modules.js';
import { spatialCandidates, nearbyEntities } from './spatial.js';
import {
  canSpeak,
  hasMemory,
  supportsManualWork,
  reconcileBody,
  recordHealthChange,
  commitBodyEffects,
} from './living.js';
import {
  draftWorld,
  finishWorld,
  finishTransitionWorld,
  freezeWorld,
  cloneValue,
  readOnlyDraftView,
  entityChangesSince,
  beginCommandBatch,
  finishCommandWorld,
  isPrivateCommandWorld,
  hasOwnedCommandBatch,
} from './draft.js';
import { countDomainWork, domainCountersEnabled } from './diagnostic-counters.js';
import { experiences } from './experience.js';
import {
  reconcileStatusEffects,
  statusRulesAreSubjectLocal,
  prepareStatusRates,
  prepareStatusIntegration,
  integrateStatusRates,
  applyBodyRate,
  crossStatusReferences,
  mayAdvanceStatusEffects,
  activateStatusEffect,
  canActivateStatusEffect,
  statusEffectChoiceOutcome,
  deactivateStatusEffect,
  interruptStatusEffects,
  statusInterruptionRequired,
  capabilityBlocked,
  activeContributionId,
} from './status-effects.js';
import { isRecallableExperience } from './mind.js';
import { addItem, sourceItemId, nextId, nextRandom } from './data.js';
import {
  appendMemory,
  canonicalJson,
  emit,
  encounterEmitter,
  acquireExposure,
  reconcileTransition,
  finish,
  finishInDraft,
  outcome,
} from './events.js';
import { getOwn, isSafeRecordId, isImmutableData } from './records.js';
import {
  hearsEntity,
  seesEntity,
  entityVisionQuery,
  visionRadius,
  visionQuery,
  sensesFor,
  contactViews,
  directProbe,
  sightPreparationQuery,
  routineSensePolicy,
} from './perception.js';
import {
  distance,
  interactionAnchor,
  findPath,
  hasLineOfSight,
  hasLineOfEffect,
  canReachEntity,
  findApproachPath,
  sameSurfacePoint,
  isWalkable,
} from './spatial.js';
import type {
  ActorComponent,
  Action,
  ActorObservation,
  Command,
  Entity,
  ItemInstance,
  MemoryRecord,
  Outcome,
  Position,
  Transition,
  WorldEvent,
  WorldState,
} from './types.js';
import {
  prepareOuting,
  executeOuting,
  reconcileOutings,
  endsOutingConsent,
  combatHelpProblem,
} from './outings.js';

export const SIMULATION_RULES = {
  version: 3,
  maxAdvanceSeconds: BASE_TIME_POLICY.maxAdvanceSeconds,
  ...BASE_ACTION_DEFAULTS,
} as const;

const recentKnownRecipes = new WeakMap<WorldState['knowledge'][string], readonly string[]>();
/** One immutable metadata ordering, shared by context selection and hard baselines. */
export function recentLearnedRecipeIds(
  world: WorldState,
  actorId: string,
  maximum: number,
): readonly string[] {
  const records = world.knowledge[actorId];
  if (!records) return [];
  let ids = Object.isFrozen(records) ? recentKnownRecipes.get(records) : undefined;
  if (!ids) {
    ids = [...records]
      .sort((a, b) => b.learnedAt - a.learnedAt || a.recipeId.localeCompare(b.recipeId))
      .map((record) => record.recipeId);
    if (Object.isFrozen(records)) recentKnownRecipes.set(records, ids);
  }
  return ids.slice(0, maximum);
}
export function inventoryFor(world: WorldState, actorId: string): ItemInstance[] {
  return [...possessionItems(world, actorId)];
}
const quantitySnapshots = new WeakMap<WorldState, Map<string, Map<string, number>>>();
/** Count only this actor's accessible possessions, once per immutable snapshot.
 * Mutable work must see each debit, transfer and access change immediately.
 * docs/performance.md#shared-entity-queries-and-cognition-work */
export function quantityOf(world: WorldState, actorId: string, definitionId: string): number {
  if (!Object.isFrozen(world)) {
    let total = 0;
    for (const item of possessionItems(world, actorId))
      if (item.definitionId === definitionId) total += item.quantity;
    return total;
  }
  let actors = quantitySnapshots.get(world);
  if (!actors) quantitySnapshots.set(world, (actors = new Map()));
  let totals = actors.get(actorId);
  if (!totals) {
    totals = new Map();
    for (const item of possessionItems(world, actorId))
      totals.set(item.definitionId, (totals.get(item.definitionId) ?? 0) + item.quantity);
    actors.set(actorId, totals);
  }
  return totals.get(definitionId) ?? 0;
}
function itemClaims(
  world: WorldState,
  actorId: string,
  definitionId: string,
  quantity: number,
  availability?: ResourceAvailability,
): ResourceOperation[] | null {
  let remaining = quantity;
  const operations: ResourceOperation[] = [];
  const definition = world.itemDefinitions[definitionId];
  if (!definition || !Number.isSafeInteger(quantity) || quantity <= 0) return null;
  const pin = itemDefinitionPin(definition);
  for (const item of inventoryFor(world, actorId)
    .filter((item) => item.definitionId === definitionId)
    .sort((a, b) => a.id.localeCompare(b.id))) {
    const source = { kind: 'item', itemId: item.id, definition: pin } as const;
    const amount = Math.min(remaining, availableResource(world, source, availability) ?? 0);
    if (amount <= 0) continue;
    operations.push({ source, sourceRevision: item.revision ?? 0, amount });
    remaining -= amount;
    if (remaining === 0) break;
  }
  return remaining === 0 ? operations : null;
}
function takeItem(
  world: WorldState,
  actorId: string,
  itemId: string,
  cause?: string,
): ItemInstance | null {
  const item = itemFor(world, itemId);
  if (!item || !accessiblePossession(world, actorId, item.id) || item.quantity < 1) return null;
  const taken = { ...item, quantity: 1 };
  const definition = world.itemDefinitions[item.definitionId];
  if (
    !definition ||
    applyResourceGroup(
      world,
      {
        invocationId:
          cause ?? entityGet(world.entities, actorId)?.actor?.action?.id ?? `native:${actorId}`,
        fulfillment: 'all-or-nothing',
        operations: [
          {
            source: { kind: 'item', itemId, definition: itemDefinitionPin(definition) },
            sourceRevision: item.revision ?? 0,
            amount: 1,
          },
        ],
      },
      [],
    ).status !== 'applied'
  )
    return null;
  return taken;
}
function validId(value: unknown): value is string {
  return isSafeRecordId(value);
}
function validPosition(value: unknown): value is SurfacePoint {
  return finitePoint(value) && isSafeRecordId((value as SurfacePoint).surfaceId);
}
function visible(world: WorldState, actor: Entity, target: Entity): boolean {
  return seesEntity(world, actor, target);
}
function canCut(world: WorldState, actorId: string): boolean {
  return inventoryFor(world, actorId).some((item) =>
    world.itemDefinitions[item.definitionId]?.properties.includes('point'),
  );
}
export function ammoFor(
  world: WorldState,
  actorId: string,
  kind: string,
  requested?: string,
  availability?: ResourceAvailability,
): ItemInstance | undefined {
  return inventoryFor(world, actorId).find(
    (item) =>
      (!requested || item.id === requested) &&
      availableItemQuantity(world, item.id, undefined, availability) > 0 &&
      world.itemDefinitions[item.definitionId]?.ammunition?.kind === kind,
  );
}
function actionReach(world: WorldState, action: Action): number {
  if (action.type === 'fish')
    return (
      castDefinition(world, entityGet(world.entities, action.targetId ?? ''))?.stanceTolerance ?? 0
    );
  if (action.type === 'pickup' || action.type === 'feed') return world.itemHandling.reach;
  if (action.type === 'treat-scar') return reincarnationPolicy(world)?.treatment?.reach ?? 0;
  if (action.type === 'strike') {
    const definition = strikeDefinition(action.definitionId, world, action.weaponItemId);
    return (
      (action.attackExecution
        ? definition?.range
        : action.strikeMotion
          ? definition?.preparationMotion?.standOffRange
          : definition?.preparationMotion?.startRange) ??
      definition?.approachRange ??
      definition?.range ??
      0
    );
  }
  if (!['hunt', 'practice-shot', 'aim', 'shoot-once'].includes(action.type))
    return SIMULATION_RULES.interactionRadius;
  const range =
    world.itemDefinitions[itemFor(world, action.weaponItemId ?? '')?.definitionId ?? '']
      ?.rangedWeapon?.range ?? 0;
  // The selected profile owns its approach allowance. Completion rechecks actual range.
  return rangedApproachRange(world, range);
}
/** These activities travel to an explicitly chosen stance rather than a target's
 * current body. Keep endpoint selection and route completion on the same rule. */
function approachesChosenDestination(action: Action): boolean {
  switch (action.type) {
    case 'move':
    case 'assemble':
    case 'operate-gate':
    case 'impact-boundary':
    case 'place-hearth':
    case 'fish':
      return true;
    default:
      return false;
  }
}
function targetPosition(world: WorldState, action: Action): Position | undefined {
  if (action.ranged?.aimPoint) return action.ranged.aimPoint;
  return approachesChosenDestination(action)
    ? action.destination
    : worldPosition(actionTarget(world, action));
}
function actionTarget(world: WorldState, action: Action): Entity | undefined {
  return entityGet(
    world.entities,
    (action.ranged ? action.ranged.aimTarget?.id : (action.targetId ?? action.heatId)) ?? '',
  );
}
function actionInReach(
  world: WorldState,
  actor: Entity,
  action: Action,
  origin = worldPosition(actor),
): boolean {
  // A route in progress ends at its last point, not wherever a slice happens to stop inside
  // the tolerance, so arrival does not depend on how elapsed time was divided.
  if (approachesChosenDestination(action))
    return (
      !!action.destination &&
      !action.path.length &&
      worldSupport(actor) === action.destination.surfaceId &&
      distance(origin, action.destination) <=
        (action.type === 'fish' ? actionReach(world, action) : MOVEMENT.arrivalTolerance)
    );
  if (action.ranged?.aimPoint) return true;
  const target = actionTarget(world, action);
  if (
    target &&
    action.type === 'strike' &&
    strikeDefinition(action.definitionId, world, action.weaponItemId)?.preparationMotion
  )
    return movingStrikeInReach(world, actor, target, actionReach(world, action), origin);
  if (target && action.ranged)
    return (
      distance(interactionAnchor(world, actor, origin), baseRangedTargetPoint(world, target)) <=
        (action.attackExecution
          ? world.itemDefinitions[itemFor(world, action.weaponItemId!)!.definitionId]!.rangedWeapon!
              .range
          : actionReach(world, action)) &&
      (action.type !== 'practice-shot' ||
        hasLineOfSight(
          world,
          interactionAnchor(world, actor, origin),
          baseRangedTargetPoint(world, target),
        ))
    );
  return !!target && canReachEntity(world, actor, target, actionReach(world, action), origin);
}
function approachPath(world: WorldState, actor: Entity, action: Action): RoutePlan | null {
  if (!supportedPosition(actor)) return null;
  const destination = targetPosition(world, action);
  if (!destination) return null;
  if (action.strikeMotion) {
    const target = actionTarget(world, action),
      definition = strikeDefinition(action.definitionId, world, action.weaponItemId),
      stance =
        target &&
        definition?.preparationMotion &&
        movingStrikeStance(world, actor, target, definition.preparationMotion.standOffRange);
    return stance
      ? findPath(
          world,
          worldPosition(actor),
          stance,
          worldSupport(actor)!,
          stance.surfaceId,
          bodyProfile(actor),
        )
      : null;
  }
  if (visionRadius(world, actor) === 0) {
    const path = directProbe(
      world,
      worldPosition(actor),
      destination,
      worldSupport(actor)!,
      approachesChosenDestination(action)
        ? action.destination!.surfaceId
        : (worldSupport(actionTarget(world, action)) ?? undefined),
      bodyProfile(actor),
    );
    return path ? { status: 'reached', path, length: 0, expanded: 0 } : null;
  }
  return approachesChosenDestination(action)
    ? findPath(
        world,
        worldPosition(actor),
        action.destination!,
        worldSupport(actor)!,
        action.destination!.surfaceId,
        bodyProfile(actor),
      )
    : actionTarget(world, action)
      ? findApproachPath(
          world,
          actor,
          actionTarget(world, action)!,
          actionReach(world, action),
          actor.actor?.controller === 'native' && !!actor.animal,
          action.ranged ? baseRangedTargetPoint(world, actionTarget(world, action)!) : undefined,
        )
      : null;
}
interface ApproachEffects {
  territorialDetour?: true;
  navigationWait?: 'entity' | 'world';
}
interface PreparedNativeOperation {
  action: Action;
  approachEffects: ApproachEffects;
}
/** Prepare a disposable action without spending an episode allowance or publishing
 * navigation membership. Preview, execution and motion shadows share this route owner. */
function prepareApproach(
  world: WorldState,
  actor: Entity,
  action: Action,
  suppliedRoute?: SurfacePoint[],
): ApproachEffects | Outcome {
  const ordinaryRules = selectedOrdinaryActionRules(world);
  if (!targetPosition(world, action))
    return outcome(false, 'missing-target', 'That target no longer exists.');
  if (suppliedRoute) {
    const from = supportedPosition(actor);
    if (!from || !action.destination)
      return outcome(false, 'unsupported', 'Native movement requires actual support.');
    const problem = navigationResultProblem(
      spatialMap(world),
      {
        from,
        destinations: [action.destination],
        body: bodyProfile(actor),
        geometryRevision: spatialMap(world).spatial.revision,
      },
      { status: 'reached', path: suppliedRoute, length: 0 },
      bodyProfile(actor),
    );
    if (problem) return outcome(false, 'invalid-native-route', problem);
    const inReach = actionInReach(world, actor, action);
    action.path = suppliedRoute.map((point) => ({ ...point }));
    if (!inReach) action.stage = 'approaching';
    delete action.navigation;
    const native = actor.actor?.controller === 'native' && actor.animal;
    const wait =
      native &&
      nativeResponseProfile(world, native.episode?.profilePin ?? native.profile)?.candidates
        .navigationWait;
    return inReach ? {} : { navigationWait: wait || 'world' };
  }
  if (actionInReach(world, actor, action)) return {};
  const path = approachPath(world, actor, action);
  if (!path)
    return outcome(false, ordinaryRules.unreachable.code, ordinaryRules.unreachable.message);
  if (path.status !== 'reached' && path.status !== 'pending')
    return outcome(false, path.status, ordinaryRules.noRoute.message);
  if (path.status === 'pending' && !territorialDetourAvailable(actor))
    return outcome(
      false,
      'route-allowance',
      'The animal has exhausted this pursuit route allowance.',
    );
  action.stage = 'approaching';
  action.path = path.path;
  const native = actor.actor?.controller === 'native' && actor.animal;
  const wait =
    native &&
    nativeResponseProfile(world, native.episode?.profilePin ?? native.profile)?.candidates
      .navigationWait;
  action.navigation =
    path.status === 'pending'
      ? { request: { ...path.request, ...(wait ? { wait } : {}) } }
      : undefined;
  return {
    ...(path.status === 'pending' ? { territorialDetour: true as const } : {}),
    navigationWait: wait || 'world',
  };
}
function commitApproachEffects(world: WorldState, actor: Entity, effects: ApproachEffects): void {
  if (effects.territorialDetour && !admitTerritorialDetour(actor))
    throw new Error('Prepared territorial allowance changed before admission.');
  if (effects.navigationWait) navigationMembershipChanged(world, actor.id, effects.navigationWait);
}
function approach(world: WorldState, actor: Entity, action: Action): Outcome | null {
  const effects = prepareApproach(world, actor, action);
  if ('ok' in effects) return effects;
  commitApproachEffects(world, actor, effects);
  return null;
}
/** World-blocking navigation is a technical barrier; entity waits keep only their requester
 * stationary. Stale requests do not
 * block time: the next native step reconciles them. Never include another actor's destination
 * in the public barrier indicator. docs/architecture.md#navigation-preparation
 */
type NativeConstruction = ConstructionPermissionBatch & {
  nativeValueHolds?: NativeValueHoldContext;
  boundaryExits?: BoundaryExitPreparations;
};

function pendingNavigation(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: Pick<NativeConstruction, 'permissions' | 'campAssets' | 'boundaryExits'>,
  worldOnly = true,
): boolean {
  const candidates = pendingNavigationEntityIds(world, worldOnly);
  if (!candidates.size) return false;
  const actors = actorIds
    ? actorIds.filter((id) => candidates.has(id)).map((id) => entityGet(world.entities, id)!)
    : [...candidates]
        .map((id) => entityGet(world.entities, id))
        .filter((entity): entity is Entity => !!entity);
  return actors.some((entity) => {
    if (entity.actor?.action?.assemblyExitPending) {
      if (!construction) return true;
      const checked = pendingBoundaryExitPreparation(
        world,
        entity.id,
        construction.permissions,
        construction.campAssets,
        construction.boundaryExits,
      );
      if (checked?.outcome.code === 'construction-exit-pending') return true;
    }
    if (
      (entity?.animal?.episode?.proposal || entity?.animal?.foraging?.proposal) &&
      (!worldOnly ||
        (entity.animal.episode?.proposal ?? entity.animal.foraging?.proposal)?.wait !== 'entity') &&
      !nativeRefugePreparationReady(world, entity, prepared)
    )
      return true;
    const request = entity.actor?.action?.navigation;
    if (
      !entity.actor?.alive ||
      !activelyParticipates(entity) ||
      entity.actor.incapacitated ||
      !request ||
      (worldOnly && request.request.wait === 'entity') ||
      request.failure
    )
      return false;
    if (
      entity.actor.action?.nativeLocomotion?.mode === 'escape' &&
      entity.animal?.episode &&
      entity.animal.episode.reviewAt <= world.simTime &&
      !entity.animal.episode.proposal
    )
      return false;
    // Lost follow authority must reach native cancellation without waiting for an obsolete route.
    if (
      entity.actor.action?.type === 'follow' &&
      followUnavailable(world, entity, entity.actor.action)
    )
      return false;
    const body = bodyProfile(entity);
    return (
      request.request.geometryRevision === spatialMap(world).spatial.revision &&
      request.request.from.surfaceId === worldSupport(entity) &&
      distance(worldPosition(entity), request.request.from) < 1e-7 &&
      body.radius === request.request.body.radius &&
      body.height === request.request.body.height &&
      body.maxSlope === request.request.body.maxSlope
    );
  });
}

/** Pending work of either scope, used by the existing worker coordinator. */
export function navigationPending(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: Pick<NativeConstruction, 'permissions' | 'campAssets' | 'boundaryExits'>,
): boolean {
  return pendingNavigation(world, actorIds, prepared, construction, false);
}
/** Only requests explicitly selecting entity waits may let the clock continue. */
export function navigationBlocked(
  world: WorldState,
  actorIds?: readonly string[],
  prepared?: NativeRefugePreparations,
  construction?: Pick<NativeConstruction, 'permissions' | 'campAssets' | 'boundaryExits'>,
): boolean {
  return pendingNavigation(world, actorIds, prepared, construction);
}

/** Route results are untrusted derived data. Only a matching current action may accept them;
 * preparation may finish while paused, but this transition never moves or consumes anything.
 * archive/07-technical-architecture/spatial-world-runtime.md#navigation-preparation
 */
export function completeNavigation(
  original: WorldState,
  actorId: string,
  actionId: string,
  request: NavigationRequest,
  result: NavigationResult,
): Transition {
  return completeNavigationResult(original, actorId, actionId, request, result, false);
}

export interface NavigationCompletion {
  actorId: string;
  actionId: string;
  request: NavigationRequest;
  result: NavigationResult;
}

/** Preserve each answer's checks and reconciliation in order, without repeatedly
 * finalizing earlier answers. Nothing advances between these derived completions.
 * docs/performance.md#navigation-failure-and-shutdown
 */
export function completeNavigationBatch(
  original: WorldState,
  answers: readonly NavigationCompletion[],
): WorldState {
  if (!answers.length) return original;
  const world = draftWorld(original, {
    materializeNativeEntities: [...new Set(answers.map((answer) => answer.actorId))],
  });
  let accepted = false;
  for (const answer of answers) {
    const transition = completeNavigationResult(
      world,
      answer.actorId,
      answer.actionId,
      answer.request,
      answer.result,
      true,
    );
    accepted ||= transition.outcome.ok;
  }
  return accepted ? finishTransitionWorld(world) : original;
}

function completeNavigationResult(
  original: WorldState,
  actorId: string,
  actionId: string,
  request: NavigationRequest,
  result: NavigationResult,
  batched: boolean,
): Transition {
  const source = entityGet(readOnlyDraftView(readOnlyDraftView(original).entities), actorId),
    action = source?.actor?.action;
  const stale = (): Transition => ({
    world: original,
    events: [],
    outcome: outcome(false, 'stale-route', 'The route request is no longer current.'),
  });
  if (
    !source?.actor?.alive ||
    !activelyParticipates(source) ||
    source.actor.incapacitated ||
    !action ||
    action.id !== actionId ||
    !action.navigation ||
    canonicalJson(action.navigation.request) !== canonicalJson(request) ||
    request.geometryRevision !== spatialMap(original).spatial.revision ||
    worldSupport(source) !== request.from.surfaceId ||
    distance(worldPosition(source), request.from) > 1e-7
  )
    return stale();
  const profile = bodyProfile(source);
  if (
    profile.radius !== request.body.radius ||
    profile.height !== request.body.height ||
    profile.maxSlope !== request.body.maxSlope
  )
    return stale();
  const failure = navigationResultProblem(spatialMap(original), request, result, profile);
  const world =
      batched && isDraft(original)
        ? original
        : draftWorld(original, { materializeNativeEntities: [actorId] }),
    current = entityGet(world.entities, actorId)!.actor!.action!;
  if (failure) current.navigation!.failure = failure;
  else {
    current.path = result.path.map((p) => ({ ...p }));
    delete current.navigation;
  }
  return (batched ? finishInDraft : finish)(
    world,
    [],
    outcome(true, failure ? 'route-blocked' : 'route-ready', failure ?? 'Route ready.'),
  );
}

function materialRequirements(
  world: WorldState,
  action: Action,
): { definitionId: string; quantity: number }[] {
  if (action.type === 'craft') {
    const totals = new Map<string, number>();
    for (const input of world.recipes[action.recipeId ?? '']?.inputs ?? [])
      totals.set(input.definitionId, (totals.get(input.definitionId) ?? 0) + input.quantity);
    return [...totals].map(([definitionId, quantity]) => ({ definitionId, quantity }));
  }
  if (action.type === 'cook' && action.foodPreparation)
    return (
      preparationForBinding(world, action.foodPreparation)?.inputs.map(
        ({ definitionId, quantity }) => ({ definitionId, quantity }),
      ) ?? []
    );
  return [];
}
function workMaterials(
  world: WorldState,
  actor: Entity,
  action: Action,
  availability?: ResourceAvailability,
): ResourceOperation[] | Outcome {
  if (action.type === 'craft') {
    const recipe = getOwn(world.recipes, action.recipeId);
    if (!recipe) return outcome(false, 'stale-recipe', 'The selected method is unavailable.');
    const selected = Object.fromEntries(
      (action.manufactureTools ?? []).map((tool) => [tool.role, tool.itemId]),
    );
    const prepared = prepareManufacture(
      world,
      actor.id,
      recipe,
      selected,
      prepareManufactureStock(world, actor.id, availability),
    );
    return 'ok' in prepared ? prepared : prepared.claims;
  }
  if (action.type === 'fish') {
    const target = entityGet(world.entities, action.targetId ?? '');
    const problem =
      castBindingProblem(world, actor, target, action.itemId!, action.fishing) ??
      (target && castGeometryProblem(world, actor, target, action.stage === 'working'));
    if (problem) return outcome(false, 'cast-unavailable', problem);
    if (!target?.resource || target.resource.quantity <= 0)
      return outcome(
        false,
        'depleted',
        castDefinition(world, target)?.exhaustedText ?? 'No supply remains.',
      );
  }
  if (action.type === 'cook') {
    const definition =
      action.foodPreparation && preparationForBinding(world, action.foodPreparation);
    if (!definition)
      return outcome(
        false,
        'stale-preparation',
        'The selected preparation or ingredient/output definition changed.',
      );
    const claims = cookingClaims(
      world,
      actor.id,
      definition,
      action.foodPreparation!.inputs,
      availability,
    );
    if (!claims) return outcome(false, 'missing-material', preparationCopy.ingredientsMissing);
    if (!entityGet(world.entities, action.heatId ?? '')?.heat?.lit)
      return outcome(false, 'no-heat', 'The selected preparation requires a lit heat source.');
    return claims;
  }
  const claims: ResourceOperation[] = [];
  for (const input of materialRequirements(world, action)) {
    const selected = itemClaims(world, actor.id, input.definitionId, input.quantity, availability);
    if (!selected)
      return outcome(
        false,
        'missing-material',
        `Need ${input.quantity} ${world.itemDefinitions[input.definitionId]?.name ?? input.definitionId}.`,
      );
    claims.push(...selected);
  }
  if (action.type === 'tend-fire') {
    const problem = fireCareProblem(
      world,
      actor,
      entityGet(world.entities, action.targetId ?? ''),
      action.fireOperation!,
      action.itemId,
      action.fireGuard,
      action.id,
    );
    if (problem) return outcome(false, problem.code, problem.message);
  }
  return claims;
}
function productionRecordProblem(
  world: WorldState,
  actor: Entity,
  action: Action,
  claims: readonly ResourceOperation[] = [],
  entry = occurrenceFor(world, actor.id, action.id),
): Outcome | null {
  const definition =
    action.type === 'craft'
      ? world.recipes[action.recipeId!]
      : action.foodPreparation && preparationForBinding(world, action.foodPreparation);
  if (!entry || !definition) return null;
  // This reserves receipt size, not an item or future outcome. The source owner
  // uses the same current stacking choice; a new native ID cannot exceed this length.
  // Recheck on completion because another action can change the actor's output lots.
  const results =
    action.type === 'craft'
      ? manufactureOutputLots(world, world.recipes[action.recipeId!]!)
      : preparationForBinding(world, action.foodPreparation!)!.outputs.map((output) => ({
          ...output,
          port: output.definitionId,
        }));
  const outputs = results.map(({ port, definitionId, quantity }) => ({
    port,
    definitionId,
    quantity,
    itemId:
      sourceItemId(world, actor.id, definitionId, quantity) ?? `item-${Number.MAX_SAFE_INTEGER}`,
  }));
  return activityCompletionProblem(
    world,
    entry,
    {
      ...outcome(
        true,
        'completed',
        action.type === 'craft'
          ? `${world.recipes[action.recipeId!]!.name} completed.`
          : `${definition.name} completed.`,
      ),
      outputs,
      ...(outputs.length === 1 ? { itemId: outputs[0]!.itemId } : {}),
    },
    claims.flatMap((claim) =>
      claim.source.kind === 'item' ? [{ itemId: claim.source.itemId, quantity: claim.amount }] : [],
    ),
  );
}
function startWork(
  world: WorldState,
  actor: Entity,
  action: Action,
  events: WorldEvent[],
  constructionPermissions: readonly ConstructionPermission[] = [],
  campAssets: readonly CampAssetPermission[] = [],
): Outcome | null {
  if (action.boundaryImpact) {
    const problem = boundaryImpactProblem(world, actor.id, action, campAssets, true);
    if (problem) return problem;
    action.stage = 'working';
    action.path = [];
    return null;
  }
  if (action.gateWork) {
    const problem = gateWorkProblem(world, actor.id, action, campAssets, true);
    if (problem) return problem;
    if (gateUseUnchanged(world, action.gateWork.intent)) action.remainingSeconds = 0;
    action.stage = 'working';
    action.path = [];
    return null;
  }
  if (action.hearthWork) {
    const problem = hearthWorkProblem(world, actor.id, action, constructionPermissions);
    if (problem) return problem;
    action.stage = 'working';
    action.path = [];
    return null;
  }
  if (action.assemblyPhase) {
    const grant = constructionPermissions.find((p) => p.id === action.constructionGrant?.id);
    if (!grant || grant.revoked || grant.revision !== action.constructionGrant?.revision)
      return outcome(
        false,
        'construction-permission',
        'Construction permission changed. Completed parts remain; choose the remaining work again.',
      );
    const checked = evaluateAssemblyPhase(
      world,
      actor.id,
      action.assemblyPhase,
      constructionPermissions,
      action.id,
    );
    if (!checked.ok) return checked;
    action.stage = 'working';
    action.path = [];
    return null;
  }
  const requirements = materialRequirements(world, action);
  const selected = workMaterials(world, actor, action);
  if ('ok' in selected) return selected;
  const claims = selected;
  const outputDefinitions =
    action.type === 'craft'
      ? world.recipes[action.recipeId!]!.outputs.map((output) => output.definition.id)
      : [];
  const origins = outputDefinitions.some((id) => tracksMaterialOrigins(world.itemDefinitions[id]!))
    ? [
        ...new Set(
          claims.flatMap((claim) =>
            claim.source.kind === 'item'
              ? (entityGet(world.entities, claim.source.itemId)?.item?.materialOriginIds ?? [
                  claim.source.itemId,
                ])
              : [],
          ),
        ),
      ]
    : undefined;
  const contributionIds = new Set<string>();
  if (origins)
    for (const claim of claims) {
      if (claim.source.kind !== 'item') continue;
      for (const id of entityGet(world.entities, claim.source.itemId)?.item
        ?.materialContributionIds ?? []) {
        chargeWork({ candidates: 1 });
        if (contributionIds.has(id)) continue;
        if (contributionIds.size >= CONSTRUCTION_PERMISSION_LIMITS.materialOrigins)
          return outcome(
            false,
            'contribution-provenance-limit',
            'Choose a smaller material batch with fewer accepted contributions.',
          );
        chargeWork({ outputBytes: id.length * 3 + 4 });
        contributionIds.add(id);
      }
    }
  // Combining a permitted portion with an unpermitted sibling must not certify
  // the whole output. The complete consumed stock must fit each retained use.
  const contributionPermissions = contributionIds.size
    ? prepareConstructionPermissions(world.id, constructionPermissions)
    : undefined;
  for (const id of contributionIds) {
    const entry = contributionPermissions?.byId.get(id),
      permission = entry && constructionPermissions[entry.index];
    if (
      claims.some(
        (claim) =>
          claim.source.kind === 'item' &&
          (permission
            ? !materialAuthorized(world, claim.source.itemId, permission)
            : !entityGet(
                world.entities,
                claim.source.itemId,
              )?.item?.materialContributionIds?.includes(id)),
      )
    )
      contributionIds.delete(id);
  }
  if (action.type === 'cook' || action.type === 'craft') {
    const problem = productionRecordProblem(world, actor, action, claims);
    if (problem) return problem;
  }
  if (action.type === 'craft') {
    reserveManufactureTools(world, actor.id, action);
  }
  if (
    claims.length &&
    applyResourceGroup(
      world,
      { invocationId: action.id, fulfillment: 'all-or-nothing', operations: claims },
      [],
    ).status !== 'applied'
  )
    return outcome(false, 'missing-material', 'The required materials are no longer available.');
  const experience = occurrenceFor(world, actor.id, action.id);
  if (experience?.view.children?.[0])
    experience.view.children[0].result = activityResultCopy.reachedWorkingDistance;
  if (experience && ['strike', 'hunt', 'practice-shot'].includes(action.type))
    (experience.view.children ??= []).push({
      name: ['hunt', 'practice-shot'].includes(action.type) ? 'Shoot once' : 'Attack once',
      facts: [],
    });
  if (origins?.length) action.materialOriginIds = origins;
  if (contributionIds.size) action.materialContributionIds = [...contributionIds].sort();
  action.consumed = requirements;
  action.stage = 'working';
  action.path = [];
  if (action.type === 'strike') {
    const definition = strikeDefinition(action.definitionId, world, action.weaponItemId),
      locomotion = definition && strikeLocomotion(world, definition),
      target = entityGet(world.entities, action.targetId ?? '');
    if (definition?.preparationMotion && locomotion && target)
      action.strikeMotion = {
        locomotion,
        releaseAt: world.simTime + definition.workSeconds,
        observed: { point: { ...supportedPosition(target)! }, at: world.simTime },
      };
  }
  if (action.type === 'feed') updateTerritorialPlace(world, actor);
  if (actor.threat && action.type === 'strike')
    emit(world, events, 'attack-preparation', actor.threat.policy.windupText, actor);
  return null;
}

/** Shared admission for player intentions and native reservoir response. */
function prepareReplenishment(
  world: WorldState,
  actor: Entity,
  attributeId: string,
  targetId: string,
): Action | Outcome {
  const definition = attributeDefinition(world, attributeId);
  const target = entityOwn(world.entities, targetId);
  const value = definition && readAttribute(world, actor, definition);
  if (!definition?.reservoir || definition.schema.kind !== 'number' || typeof value !== 'number')
    return outcome(false, 'not-applicable', 'That reservoir is not installed on this actor.');
  if (
    !target?.replenisher ||
    target.replenisher.attributeId !== definition.id ||
    target.replenisher.remaining <= 0
  )
    return outcome(false, 'depleted', 'No compatible replenishment supply remains.');
  if (!visible(world, actor, target))
    return outcome(false, 'not-visible', 'The source is not perceived.');
  if (value >= definition.schema.max)
    return outcome(false, 'full', 'The reservoir is already full.');
  const action: Action = {
    id: 'replenishment-admission',
    type: 'replenish',
    stage: 'working',
    path: [],
    remainingSeconds: definition.reservoir.workSeconds,
    totalSeconds: definition.reservoir.workSeconds,
    consumed: [],
  };
  action.targetId = target.id;
  action.attributeId = definition.id;
  action.definitionVersion = definition.version;
  action.resourceDefinition = definitionPin(definition);
  return action;
}

/** Read-only lifecycle, body and perception admission shared by execution and queued choices. */
function nativeActorProblem(world: WorldState, command: Command): Outcome | null {
  const ordinaryRules = selectedOrdinaryActionRules(world);
  const reject = (code: string, message: string) => outcome(false, code, message);
  const source = entityOwn(world.entities, command.actorId);
  if (!source?.actor)
    return reject(ordinaryRules.unknownActor.code, ordinaryRules.unknownActor.message);
  if (command.type === 'encounter-preference') {
    if (!['speak', 'stop'].includes(command.operation) || !command.binding)
      return reject('invalid-command', 'Choose an exact encounter preference.');
    return encounterPreferenceProblem(world, command.actorId, command.binding);
  }
  // Withdrawing consent needs no physical action, including while paused or unable to move.
  if (
    endsOutingConsent(command) ||
    endsCoachingConsent(command) ||
    endsConstructionConsent(command)
  )
    return null;
  if (command.cooperation) {
    const problem = cooperationWorkProblem(world, command.actorId, command.cooperation, command);
    if (problem) return problem;
  }
  if (command.combatHelpId) {
    const problem = combatHelpProblem(
      world,
      command.actorId,
      command.combatHelpId,
      ['strike', 'aim', 'shoot-once', 'hunt', 'follow'].includes(command.type) &&
        'targetId' in command
        ? command.targetId
        : undefined,
    );
    if (problem) return problem;
  }
  if (command.type === 'respawn') {
    if (world.paused) return reject('paused', 'Resume the world before continuing.');
    return source.actor.pendingDeath
      ? null
      : reject(
          'respawn-unavailable',
          reincarnationPolicy(world)?.continueUnavailableText ??
            'There is no lost life to continue.',
        );
  }
  if (!activelyParticipates(source))
    return reject(ordinaryRules.inactive.code, ordinaryRules.inactive.message);
  const releaseSelf =
    command.type === 'status-effect' &&
    command.operation === 'deactivate' &&
    command.targetId === source.id;
  if (
    capabilityBlocked(world, source, 'actions') &&
    !releaseSelf &&
    !['cancel', 'recover'].includes(command.type)
  )
    return reject(ordinaryRules.actionsRestricted.code, ordinaryRules.actionsRestricted.message);
  if (
    localPoseBlocksWork(world, source) &&
    isActivityCommand(command, activityCommandSyntax(world)) &&
    !['move', 'follow', 'evade', 'say'].includes(command.type)
  )
    return reject('posture-held', BASE_SKILLED_TEXT.postureHeld);
  if (command.type === 'say' && capabilityBlocked(world, source, 'speech'))
    return reject(ordinaryRules.speechRestricted.code, ordinaryRules.speechRestricted.message);
  if (
    (command.type === 'move' || command.type === 'evade') &&
    capabilityBlocked(world, source, 'locomotion')
  )
    return reject(ordinaryRules.movementRestricted.code, ordinaryRules.movementRestricted.message);
  if (world.paused && command.type !== 'cancel' && command.type !== 'inspect-inventory')
    return reject(ordinaryRules.paused.code, ordinaryRules.paused.message);
  if ((!source.actor.alive || source.actor.incapacitated) && command.type !== 'recover')
    return reject(ordinaryRules.notAlive.code, ordinaryRules.notAlive.message);
  if (
    ([
      'gather',
      'fish',
      'craft',
      'assemble',
      'operate-gate',
      'impact-boundary',
      'place-hearth',
      'equip',
      'hunt',
      'aim',
      'shoot-once',
      'practice-shot',
      'coaching',
      'harvest',
      'cook',
      'strike',
      'guard',
    ].includes(command.type) ||
      command.type === 'tend-fire' ||
      command.type === 'treat-scar') &&
    !supportsManualWork(source) &&
    !(
      command.type === 'strike' &&
      source.actor.naturalStrikeIds?.includes(command.definitionId) &&
      strikeDefinition(command.definitionId, world)?.requiredBodyPlan === source.actor.body?.plan
    )
  )
    return reject(
      selectedOccurrenceRules(world).response.offers.availability.manualWork.code,
      selectedOccurrenceRules(world).response.offers.availability.manualWork.message,
    );
  if (worldSupport(source) === null && !['say', 'teach', 'goal', 'cancel'].includes(command.type))
    return reject(
      ordinaryRules.unsupportedAirborne.code,
      ordinaryRules.unsupportedAirborne.message,
    );
  // Scope comes before live resource/lifecycle diagnostics, including deferred plan dispatch.
  // docs/architecture.md#actor-agency-foundation
  const scopedTargetId =
    command.type === 'cook'
      ? command.heatId
      : ([
            'gather',
            'feed',
            'fish',
            'harvest',
            'hunt',
            'aim',
            'shoot-once',
            'practice-shot',
            'replenish',
            'strike',
            'pickup',
            'follow',
            'guard',
          ].includes(command.type) ||
            (command.type === 'coaching' && !['decline', 'withdraw'].includes(command.operation)) ||
            command.type === 'tend-fire' ||
            command.type === 'treat-scar') &&
          'targetId' in command
        ? command.targetId
        : undefined;
  if (scopedTargetId) {
    const target = entityOwn(world.entities, scopedTargetId);
    if (!target || !visible(world, source, target))
      return reject(
        selectedOccurrenceRules(world).response.offers.availability.unperceived.code,
        selectedOccurrenceRules(world).response.offers.availability.unperceived.message,
      );
  }
  if (
    isRecordedActivityCommand(command, activityCommandSyntax(world)) &&
    hasMemory(source) &&
    world.actionExperience.admitted >= ACTIVITY_LIMITS.retainedRecords
  )
    return reject(ordinaryRules.experienceCapacity.code, ordinaryRules.experienceCapacity.message);
  return null;
}

/** Current first-step feasibility. It reads authority and resources, and builds only a
 * temporary route/action description; no effects, randomness, receipts or drafts run here.
 * Later typed plan outputs remain future requirements. docs/projects/parallel-batch-01-playable-week-tech-design.md#admission-before-execution
 */
export function nativeOperationAvailable(
  world: WorldState,
  command: Command,
  constructionPermissions: readonly ConstructionPermission[] = [],
  campAssets: readonly CampAssetPermission[] = [],
): Outcome {
  return operationAfterWork(
    world,
    command,
    constructionPermissions,
    undefined,
    undefined,
    campAssets,
  );
}
/** Both a supplied immediate choice and execution keep the same held aim. */
function releaseShotProblem(
  world: WorldState,
  actor: Entity,
  command: Extract<Command, { type: 'release-shot' }>,
): Outcome | null {
  const held = actor.actor!.action;
  if (
    held?.type !== 'aim' ||
    held.id !== command.aimId ||
    (!held.ranged?.ready && !held.attackExecution)
  )
    return outcome(false, 'aim-changed', BASE_RANGED_TEXT.aimChanged);
  if (
    command.recoveredRelease &&
    command.releaseInput?.kind !== 'ordinary' &&
    command.releaseInput !== undefined
  )
    return outcome(false, 'invalid-release', BASE_SKILLED_TEXT.recoveredRelease);
  const proposed = releaseCandidate(held, command);
  if (
    proposed.attackExecution &&
    !evaluateTimedRelease(
      proposed.attackExecution.profile,
      proposed.attackExecution.input ?? { kind: 'ordinary' },
    )
  )
    return outcome(false, 'invalid-release', BASE_SKILLED_TEXT.invalidRelease);
  return aimProblem(world, actor, proposed, true);
}
function releaseCandidate(
  held: Action,
  command: Extract<Command, { type: 'release-shot' | 'release-strike' }>,
): Action {
  return {
    ...held,
    ...(held.ranged
      ? {
          ranged:
            command.type === 'release-shot'
              ? retargetAim(held.ranged, command)
              : { ...held.ranged },
        }
      : {}),
    ...(held.attackExecution
      ? {
          attackExecution: {
            ...held.attackExecution,
            input: command.releaseInput ?? { kind: 'ordinary' },
          },
        }
      : {}),
    lethalPermission: command.lethalPermission,
    requiresLethalReview: command.humanInitiated ?? held.requiresLethalReview,
  };
}
function releaseStrikeProblem(
  world: WorldState,
  actor: Entity,
  command: Extract<Command, { type: 'release-strike' }>,
  skipReview = false,
): Outcome | null {
  const held = actor.actor!.action;
  if (combatRecoveryDeadline(world, actor) > world.simTime)
    return outcome(false, 'combat-recovery', BASE_GUARD_TEXT.recovery);
  if (
    held?.type !== 'strike' ||
    held.id !== command.expectedActionId ||
    held.strikePhase !== 'windup' ||
    !held.attackExecution ||
    !attackExecutionCurrent(world, held)
  )
    return outcome(false, 'strike-changed', BASE_SKILLED_TEXT.strikeChanged);
  if (
    command.recoveredRelease &&
    command.releaseInput?.kind !== 'ordinary' &&
    command.releaseInput !== undefined
  )
    return outcome(false, 'invalid-release', BASE_SKILLED_TEXT.recoveredRelease);
  const candidate = releaseCandidate(held, command);
  if (
    !evaluateTimedRelease(
      candidate.attackExecution!.profile,
      candidate.attackExecution!.input ?? { kind: 'ordinary' },
    )
  )
    return outcome(false, 'invalid-release', BASE_SKILLED_TEXT.invalidRelease);
  const target = entityGet(world.entities, held.targetId ?? '');
  return (
    attackPermissionProblem(world, actor, target, candidate) ??
    (target
      ? skipReview
        ? null
        : attackReviewProblem(world, actor, target, candidate)
      : outcome(false, 'target-unavailable', BASE_SKILLED_TEXT.targetUnavailable))
  );
}

function operationAfterWork(
  world: WorldState,
  command: Command,
  constructionPermissions: readonly ConstructionPermission[],
  work?: ProspectiveWork,
  preparation?: NativeChoicePreparation,
  campAssets: readonly CampAssetPermission[] = [],
): Outcome {
  const nested = inWorkGroup();
  try {
    const result = withWorkMeter(WORK_LIMITS.group, () => {
      chargeWork({ inputBytes: (JSON.stringify(command)?.length ?? 0) * 3 });
      if (command.chosenPurpose !== undefined && !validResponsePurpose(command.chosenPurpose))
        return outcome(false, 'invalid-purpose', 'The selected purpose binding is malformed.');
      if (command.type === 'release-shot' || command.type === 'release-strike') {
        const problem = nativeActorProblem(world, command);
        if (problem) return problem;
        if (!nativeCommandSupported(world, command.type))
          return outcome(
            false,
            'unsupported-capability',
            'This world does not install that action.',
          );
        if (work && work.mode !== 'continue')
          return outcome(
            false,
            'work-transition',
            'Releasing this aim preserves its existing preparation.',
          );
        const releaseProblem =
          command.type === 'release-shot'
            ? releaseShotProblem(world, entityGet(world.entities, command.actorId)!, command)
            : releaseStrikeProblem(world, entityGet(world.entities, command.actorId)!, command);
        if (releaseProblem) return releaseProblem;
        const capture = prepareActivity(
          world,
          command,
          command.id,
          startingActivityView(world, command),
        );
        return 'ok' in capture
          ? capture
          : outcome(true, 'available', BASE_RANGED_TEXT.releaseAvailable);
      }
      if (command.type === 'resume-work') {
        const problem =
          nativeActorProblem(world, command) ??
          suspendedWorkProblem(world, command.actorId, command.planId, command.expectedRevision);
        if (problem) return problem;
        const plan = entityGet(world.entities, command.actorId)!.actor!.agency.suspended!;
        const first = firstRemainingActivityCommand(world, command.actorId, plan);
        if (first && 'ok' in first) return first;
        if (!first)
          return outcome(
            true,
            'available',
            'The remaining paused work can resume at its existing boundary.',
          );
        const ending = prospectiveWork(world, command.actorId, 'replace');
        return 'ok' in ending
          ? ending
          : operationAfterWork(
              world,
              first,
              constructionPermissions,
              ending,
              preparation,
              campAssets,
            );
      }
      if (command.type === 'compose') {
        const actorProblem = nativeActorProblem(world, command);
        if (actorProblem) return actorProblem;
        if (work && work.mode !== command.mode)
          return outcome(
            false,
            'work-transition',
            'The chosen activity and its handling of current work must agree.',
          );
        const problem = requestedActivityProblem(world, command.actorId, command);
        if (problem) return problem;
        const first = firstRequestedActivityCommand(world, command);
        return first === null
          ? outcome(
              true,
              'available',
              'The selected bounded wait can begin; future work is checked when needed.',
            )
          : 'ok' in first
            ? first
            : operationAfterWork(
                world,
                first,
                constructionPermissions,
                work,
                preparation,
                campAssets,
              );
      }
      const cache =
        preparation?.world === world &&
        preparation.permissions === constructionPermissions &&
        command.type !== 'operate-gate' &&
        command.type !== 'impact-boundary' &&
        command.type !== 'assemble' &&
        Object.isFrozen(world)
          ? preparation.operations
          : undefined;
      let key: string | undefined;
      if (cache) {
        const { purpose: _label, chosenPurpose: _meaning, ...physical } = command;
        key = canonicalJson([physical, work?.mode, work?.releasedInvocations]);
      }
      let prepared = key ? cache?.get(key) : undefined;
      if (!prepared) {
        if (preparation?.world === world) preparation.physicalPreparations++;
        prepared = prepareNativeOperation(world, command, {
          constructionPermissions,
          campAssetPermissions: campAssets,
          work,
          choicePreparation: preparation,
        });
        if (key) cache!.set(key, prepared);
      } else if (!('ok' in prepared))
        prepared = { ...prepared, action: { ...prepared.action, id: command.id } };
      if (work?.mode === 'continue' && !('ok' in prepared))
        return outcome(
          false,
          'work-transition',
          'Starting this activity requires choosing how to replace or pause the current work.',
        );
      if (
        work &&
        !('ok' in prepared && !prepared.ok) &&
        isRecordedActivityCommand(command, activityCommandSyntax(world))
      ) {
        const capture = prepareActivity(
          world,
          command,
          command.id,
          startingActivityView(world, command, 'ok' in prepared ? undefined : prepared.action),
        );
        if ('ok' in capture) return capture;
        if (!('ok' in prepared) && prepared.action.type === 'craft') {
          const problem = productionRecordProblem(
            world,
            entityGet(world.entities, command.actorId)!,
            prepared.action,
            [],
            capture.record,
          );
          if (problem) return problem;
        }
      }
      return 'ok' in prepared
        ? prepared
        : outcome(
            true,
            'available',
            'Current prerequisites are available; execution rechecks them.',
          );
    });
    const consequence = result.ok
      ? knownCeasefireConsequence(
          world,
          command.actorId,
          command.type,
          'targetId' in command ? command.targetId : undefined,
        )
      : undefined;
    return consequence ? { ...result, message: result.message + ' ' + consequence } : result;
  } catch (error) {
    if (!(error instanceof WorkBudgetError || error instanceof ResourceReservationError) || nested)
      throw error;
    return outcome(false, error.code, error.message);
  }
}

export interface PreparedNativeChoice {
  invocation: Command | null;
  work: ProspectiveWork;
  outcome: Outcome;
  /** A temporary mechanical refusal can be reconsidered at this game time. */
  nextAt?: number;
}
/** Only a synchronous read of one immutable world and one exact permission view
 * may share physical prerequisites. Record/meaning admission still runs per option. */
export interface NativeChoicePreparation {
  world: WorldState;
  permissions: readonly ConstructionPermission[];
  operations: Map<string, PreparedNativeOperation | Outcome>;
  physicalPreparations: number;
  materialPermissions?: ConstructionPermissionPreparation;
}

/** Complete next-step preflight after the selected handling of current work. No
 * cancellation, IDs, reservations, randomness or disposable gameplay transition.
 * docs/action-capabilities.md#prepared-choices-and-prospective-work-transitions */
export function prepareNativeChoice(
  world: WorldState,
  actorId: string,
  invocation: Command | null,
  mode: WorkTransitionMode,
  constructionPermissions: readonly ConstructionPermission[] = [],
  preparation?: NativeChoicePreparation,
  campAssets: readonly CampAssetPermission[] = [],
): PreparedNativeChoice | Outcome {
  const work = prospectiveWork(world, actorId, mode);
  if ('ok' in work) return work;
  const result = !work.outcome.ok
    ? work.outcome
    : invocation
      ? invocation.actorId !== actorId
        ? outcome(false, 'actor-unavailable', 'Choose work for this actor.')
        : operationAfterWork(
            world,
            invocation,
            constructionPermissions,
            work,
            preparation,
            campAssets,
          )
      : mode === 'continue'
        ? outcome(true, 'continued', 'Existing behavior continues.')
        : outcome(
            false,
            'work-transition',
            'Choose the exact action to begin after changing current work.',
          );
  const nextAt =
    result.code === 'combat-recovery'
      ? work.recovery.combatUntil
      : result.code === 'evasion-recovery'
        ? work.recovery.evadeUntil
        : undefined;
  return {
    invocation,
    work,
    outcome: result,
    ...(nextAt !== undefined && nextAt > world.simTime ? { nextAt } : {}),
  };
}
/** Resolve the same exact tools/ammunition as admission, without granting consent or
 * spending. The server binds its opaque, authenticated review to this single command. */
export function lethalAttackOffer(
  world: WorldState,
  command: Command,
): { command: Command; permission: LethalPermission } | null {
  const actor = entityGet(world.entities, command.actorId);
  if (!actor) return null;
  let attack: Action;
  let exact = command;
  if (command.type === 'release-shot' || command.type === 'release-strike') {
    const held = actor.actor?.action;
    const id = command.type === 'release-shot' ? command.aimId : command.expectedActionId;
    if (!held || held.id !== id || (!held.attackExecution && !held.ranged?.ready)) return null;
    attack = releaseCandidate(held, command);
    const issue =
      command.type === 'release-shot'
        ? aimProblem(world, actor, attack, true, true)
        : releaseStrikeProblem(world, actor, command, true);
    if (issue) return null;
  } else {
    if (!['strike', 'hunt', 'shoot-once', 'aim'].includes(command.type)) return null;
    const prepared = prepareNativeOperation(world, command, { skipLethalReview: true });
    if ('ok' in prepared) return null;
    attack = prepared.action;
    if (command.type === 'strike') exact = { ...command, weaponItemId: attack.weaponItemId };
    else if (command.type === 'hunt' || command.type === 'shoot-once' || command.type === 'aim')
      exact = { ...command, weaponItemId: attack.weaponItemId, ammoItemId: attack.ammoItemId };
  }
  const subjects = attack.ranged
    ? pointShotSubjects(world, actor, attack)
    : [entityGet(world.entities, attack.targetId ?? '')].filter(
        (value): value is Entity => !!value?.actor?.alive,
      );
  const permissions = subjects
    .map((target) => lethalPermission(world, actor, target, attack))
    .filter((value): value is LethalPermission => !!value);
  if (!permissions.length) return null;
  const [permission, ...additionalTargets] = permissions;
  return {
    command: exact,
    permission: { ...permission!, ...(additionalTargets.length ? { additionalTargets } : {}) },
  };
}
function prepareNativeOperation(
  world: WorldState,
  command: Command,
  options: {
    executing?: boolean;
    skipLethalReview?: true;
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
    work?: ProspectiveWork;
    choicePreparation?: NativeChoicePreparation;
    suppliedRoute?: SurfacePoint[];
  } = {},
): PreparedNativeOperation | Outcome {
  const ordinaryRules = selectedOrdinaryActionRules(world);
  const grant = cooperationConstructionGrant(world, command);
  if (grant)
    options = {
      ...options,
      constructionPermissions: (options.constructionPermissions ?? []).filter(
        (p) => p.id === grant.id && p.revision === grant.revision,
      ),
    };
  const reject = (code: string, message: string) => outcome(false, code, message);
  if (!isActivityCommand(command, activityCommandSyntax(world)) && command.type !== 'learn-record')
    return reject('invalid-plan', 'Only supported native physical work can be queued.');
  if (!nativeCommandSupported(world, command.type))
    return reject(
      ordinaryRules.unsupportedCapability.code,
      ordinaryRules.unsupportedCapability.message,
    );
  const problem = nativeActorProblem(world, command);
  if (problem) return problem;
  const consumption = resolveConsumptionStock(
    world,
    command,
    options.work && resourcesAfterEnding(world, options.work.releasedInvocations),
  );
  if ('ok' in consumption) return consumption;
  command = consumption;
  const actor = entityGet(world.entities, command.actorId)!;
  const source = actor;
  const component = actor.actor!;
  const replacing = options.work?.releasedInvocations.includes(component.action?.id ?? '') ?? false;
  const availability =
    options.work && resourcesAfterEnding(world, options.work.releasedInvocations);
  let action: Action | undefined;
  let approachEffects: ApproachEffects = {};
  let preparedMaterials: ResourceOperation[] | undefined;
  const temporary = (type: Action['type'], seconds: number): Action => ({
    id: command.id,
    type,
    stage: 'working',
    path: [],
    remainingSeconds: seconds,
    totalSeconds: seconds,
    consumed: [],
  });
  switch (command.type) {
    case 'coaching': {
      const problem = coachingProblem(world, actor, command);
      if (problem) return problem;
      if (command.operation === 'feedback') {
        const definition = practiceDefinition(world, command.attributeId)!;
        action = temporary('coaching', definition.practice!.coaching!.feedbackSeconds);
        action.targetId = command.targetId;
        action.coachingEpisodeId = command.episodeId;
        action.competencePin = definitionPin(definition);
      }
      break;
    }
    case 'place-hearth': {
      const prepared = prepareHearthAction(
        world,
        actor.id,
        command.id,
        {
          id: command.definitionId,
          version: command.definitionVersion,
          digest: command.definitionDigest,
        },
        command.destination,
        options.constructionPermissions ?? [],
        availability,
      );
      if ('ok' in prepared) return prepared;
      action = prepared;
      break;
    }
    case 'impact-boundary': {
      if (combatRecoveryDeadline(world, actor) > world.simTime)
        return reject('combat-recovery', BASE_GUARD_TEXT.recovery);
      const prepared = prepareBoundaryImpact(
        world,
        actor.id,
        command.id,
        nativeOperationFields(command),
        options.campAssetPermissions ?? [],
        options.work,
      );
      if ('ok' in prepared) return prepared;
      action = prepared;
      break;
    }
    case 'operate-gate': {
      const { id, actorId } = command;
      const intent = nativeOperationFields(command);
      const prepared = prepareGateAction(
        world,
        actorId,
        id,
        intent,
        options.campAssetPermissions ?? [],
        options.work,
      );
      if ('ok' in prepared) return prepared;
      action = prepared;
      break;
    }
    case 'assemble': {
      const { id, actorId } = command;
      const phase = nativeOperationFields(command);
      const checked = evaluateAssemblyPhase(
        world,
        actorId,
        phase,
        options.constructionPermissions ?? [],
        undefined,
        {
          work: options.work,
          resources: availability,
          boundaryExits: options.boundaryExits,
          campAssets: options.campAssetPermissions,
        },
      );
      if (!checked.ok && checked.code !== 'construction-exit-pending') return checked;
      action = temporary('assemble', assemblyPhaseSeconds(world, phase));
      if (!checked.ok) {
        action.assemblyExitPending = 'admission';
        approachEffects.navigationWait = 'world';
      }
      action.assemblyPhase = phase;
      action.assemblyCorner = 0;
      const grant = assemblyPermission(
        world,
        actorId,
        phase,
        options.constructionPermissions ?? [],
      )!;
      action.constructionGrant = { id: grant.id, revision: grant.revision };
      action.destination = assemblyStances(world, phase, actorId)[0]!;
      break;
    }
    case 'express': {
      const problem = expressionProblem(world, actor.id, command.verb, command.targetId);
      if (problem) return problem;
      break;
    }
    case 'say': {
      const speechAction = selectedSpeechAction(world);
      if (!canSpeak(actor))
        return reject(speechAction.noSpeech.code, speechAction.noSpeech.message);
      if (!isSpeechVolume(command.volume ?? 'normal'))
        return reject(speechAction.invalidVolume.code, speechAction.invalidVolume.message);
      if (
        command.targetRole !== undefined &&
        (!command.targetId || !isSpeechTargetRole(command.targetRole))
      )
        return reject(speechAction.invalidRole.code, speechAction.invalidRole.message);
      const recipient = command.targetId;
      if (recipient && !entityOwn(world.entities, recipient))
        return reject(speechAction.missingRecipient.code, speechAction.missingRecipient.message);
      const target = command.targetId ? entityOwn(world.entities, command.targetId) : undefined;
      if (command.targetId && !target?.actor)
        return reject(
          speechAction.nonPersonRecipient.code,
          speechAction.nonPersonRecipient.message,
        );
      break;
    }
    case 'pickup': {
      const target = entityOwn(world.entities, command.targetId);
      if (!canHandleItems(world, source) || !(target?.kind === 'item-pile' || target?.remains))
        return reject('unavailable', 'Choose a visible pile and an actor able to handle items.');
      const stack = command.itemId
        ? portableItems(world, target.id).find((item) => item.id === command.itemId)
        : undefined;
      if (
        !portableItems(world, target.id).some(
          (item) => !command.itemId || item.id === command.itemId,
        )
      )
        return reject('empty', 'No matching portable items remain.');
      if (command.quantity !== undefined) {
        if (
          !stack ||
          !Number.isSafeInteger(command.quantity) ||
          command.quantity < 1 ||
          command.quantity > stack.quantity
        )
          return reject('unavailable', `Only ${stack?.quantity ?? 0} are in that stack.`);
        if (
          command.quantity < stack.quantity &&
          (entityGet(world.entities, stack.id)?.container || stack.individuality === 'individual')
        )
          return reject('indivisible', 'That item cannot be divided; pick up the whole of it.');
      }
      if (
        capabilityBlocked(world, source, 'locomotion') &&
        !canReachEntity(world, source, target, world.itemHandling.reach)
      )
        return reject('capability-restricted', 'Movement is required to reach this pile.');

      action = temporary('pickup', world.itemHandling.pickupSeconds);
      action.targetId = command.targetId;
      action.itemId = command.itemId;
      if (command.quantity !== undefined) action.quantity = command.quantity;
      break;
    }
    case 'follow': {
      const desiredDistance = command.distance ?? FOLLOW_RULES.defaultDistance;
      if (
        command.targetId === actor.id ||
        !Number.isFinite(desiredDistance) ||
        desiredDistance <= 0 ||
        (!command.complete && desiredDistance < FOLLOW_RULES.minimumDistance) ||
        desiredDistance > FOLLOW_RULES.maximumDistance
      )
        return reject(
          selectedOccurrenceRules(world).response.offers.availability.invalidFollow.code,
          selectedOccurrenceRules(world).response.offers.availability.invalidFollow.message,
        );
      if (command.until !== undefined && command.until <= world.simTime)
        return reject(FOLLOW_OUTCOMES.expired.code, FOLLOW_OUTCOMES.expired.message);
      if (command.complete && (command.until === undefined || command.relation || command.onLost))
        return reject(FOLLOW_OUTCOMES.finiteRequired.code, FOLLOW_OUTCOMES.finiteRequired.message);
      action = temporary('follow', 0);
      action.targetId = command.targetId;
      action.targetLife = entityGet(world.entities, command.targetId)!.actor?.physicalLife ?? 0;
      action.follow = followState(world, actor, command, desiredDistance);
      const error = updateFollowPath(world, actor, action, false);
      if (error)
        return reject(
          selectedOccurrenceRules(world).response.offers.availability.followUnavailableCode,
          error,
        );
      break;
    }
    case 'evade': {
      const prepared = prepareEvasion(world, actor, command.id, command.destination);
      if ('ok' in prepared) return prepared;
      action = prepared;
      break;
    }
    case 'move': {
      if (
        visionRadius(world, actor) === 0 &&
        (!validPosition(command.destination) ||
          distance(worldPosition(actor), command.destination) >
            selectedMovementRules(world).directProbeMaxDistance)
      )
        return reject(
          ordinaryRules.unsupportedNavigation.code,
          ordinaryRules.unsupportedNavigation.message,
        );
      if (
        !validPosition(command.destination) ||
        !isWalkable(world, command.destination, command.destination.surfaceId, bodyProfile(actor))
      )
        return reject(ordinaryRules.blocked.code, ordinaryRules.blocked.message);
      action = temporary('move', 0);
      action.destination = { ...command.destination };
      break;
    }
    case 'strike': {
      const definition = strikeDefinition(command.definitionId, world, command.weaponItemId);
      const target = entityOwn(world.entities, command.targetId);
      if (!definition)
        return reject(
          selectedOccurrenceRules(world).response.offers.availability.unknownStrike.code,
          selectedOccurrenceRules(world).response.offers.availability.unknownStrike.message,
        );
      if (!supportsStrike(actor, definition, world))
        return reject(
          selectedOccurrenceRules(world).response.offers.availability.unsupportedStrike.code,
          selectedOccurrenceRules(world).response.offers.availability.unsupportedStrike.message,
        );
      if (combatRecoveryDeadline(world, actor) > world.simTime)
        return reject('combat-recovery', BASE_GUARD_TEXT.recovery);
      if (
        command.weaponItemId &&
        ((!equippedItem(world, actor.id, 'melee', command.weaponItemId) && !command.autoEquip) ||
          !accessiblePossession(world, actor.id, command.weaponItemId))
      )
        return reject('weapon-unavailable', equipmentCopy.attackUnavailable);
      if (command.weaponItemId && command.autoEquip) {
        const problem = equipmentProblem(
          world,
          actor.id,
          command.weaponItemId,
          'melee',
          availability,
        );
        if (problem) return reject('weapon-unavailable', problem);
      }
      const permission = attackPermissionProblem(world, actor, target, {
        requiresLethalReview: command.humanInitiated,
      });
      if (permission) return permission;
      if (!target?.actor) return reject('invalid-target', 'Choose another living actor.');
      if (definition.preparationMotion && (!supportedPosition(actor) || !supportedPosition(target)))
        return reject('unsupported', 'A moving contact preparation requires supported bodies.');
      if (
        !command.manualExecution &&
        (definition.preparationMotion
          ? !movingStrikeInReach(world, actor, target, definition.preparationMotion.startRange)
          : !definition.autoMoveToRange && !canReachEntity(world, actor, target, definition.range))
      )
        return reject(
          selectedOccurrenceRules(world).response.offers.availability.strikeRange.code,
          selectedOccurrenceRules(world).response.offers.availability.strikeRange.message,
        );
      action = temporary('strike', definition.workSeconds);
      action.definitionId = definition.id;
      action.definitionVersion = definition.version;
      action.targetId = target.id;
      action.targetLife = target.actor.physicalLife ?? 0;
      action.weaponItemId = command.weaponItemId;
      action.lethalPermission = command.lethalPermission;
      action.requiresLethalReview = command.humanInitiated;
      if (command.manualExecution) {
        action.attackExecution = bindAttackExecution(world, action);
        if (!action.attackExecution)
          return reject('execution-unavailable', BASE_SKILLED_TEXT.noHeldRelease);
      }
      const review = options.skipLethalReview
        ? null
        : attackReviewProblem(world, actor, target, action);
      if (review) return review;
      if (command.weaponItemId || definition.recoverySeconds !== undefined)
        action.strikePhase = 'windup';
      break;
    }
    case 'guard': {
      if (combatRecoveryDeadline(world, actor) > world.simTime)
        return reject('combat-recovery', BASE_GUARD_TEXT.recovery);
      if (!replacing && component.action?.type === 'guard')
        return reject('guard-active', BASE_GUARD_TEXT.active);
      const shield = command.autoEquip
        ? itemFor(world, command.itemId)
        : equippedItem(world, actor.id, 'guard', command.itemId);
      const definition = shield && world.itemDefinitions[shield.definitionId];
      const profile = definition?.contactDefense;
      if (!profile || !accessiblePossession(world, actor.id, command.itemId))
        return reject('shield-unavailable', BASE_GUARD_TEXT.unavailable);
      if (command.autoEquip) {
        const problem = equipmentProblem(world, actor.id, command.itemId, 'guard', availability);
        if (problem) return reject('shield-unavailable', problem);
      }
      const target = command.targetId ? entityGet(world.entities, command.targetId) : undefined;
      const position = target && worldPosition(target);
      const origin = worldPosition(actor);
      if (
        target &&
        (target.id === actor.id ||
          !visible(world, actor, target) ||
          Math.hypot(position!.x - origin.x, position!.z - origin.z) <= 1e-8)
      )
        return reject('guard-facing', BASE_GUARD_TEXT.distinctDirection);
      const facing = position
        ? Math.atan2(position.x - origin.x, position.z - origin.z)
        : command.facing;
      if (facing === undefined || !Number.isFinite(facing))
        return reject('guard-facing', BASE_GUARD_TEXT.facing);
      action = temporary('guard', profile.preparationSeconds);
      action.itemId = command.itemId;
      action.guard = {
        phase: 'preparing',
        profile: definitionPin(definition),
        physicalLife: component.physicalLife ?? 0,
        facing,
        readyAt: world.simTime + profile.preparationSeconds,
        expiresAt: world.simTime + profile.preparationSeconds + profile.readySeconds,
      };
      break;
    }
    case 'treat-scar': {
      const problem = scarTreatmentProblem(world, actor, command.scarId, command.targetId);
      if (problem) return reject('treatment-unavailable', problem);
      action = temporary('treat-scar', reincarnationPolicy(world)!.treatment!.workSeconds);
      action.targetId = command.targetId;
      action.scarId = command.scarId;
      break;
    }
    case 'feed': {
      const food = prepareNativeFeeding(world, actor, command.targetId, command.itemId);
      if (!food)
        return reject('food-unavailable', 'This body cannot consume the selected exposed food.');
      action = temporary('feed', food.seconds);
      action.targetId = command.targetId;
      action.feeding = food.binding;
      break;
    }
    case 'gather': {
      const target = entityOwn(world.entities, command.targetId);
      if (
        target?.resource &&
        world.itemDefinitions[target.resource.definitionId]?.portable === false
      )
        return reject(
          'not-collectible',
          'This source can only be used in place by a suitable body.',
        );
      if (target?.resource?.cast)
        return reject('requires-cast', 'This source requires its supported one-cast action.');
      if (!target?.resource || target.resource.quantity < 1)
        return reject('depleted', 'There is nothing left to gather here.');
      if (!visible(world, actor, target))
        return reject('not-visible', 'Move close enough to see that resource.');
      if (command.itemId) {
        const tool = itemFor(world, command.itemId);
        if (
          (command.gatheringMode !== 'carried-tool' &&
            !equippedItem(world, actor.id, 'gather', command.itemId)) ||
          !accessiblePossession(world, actor.id, command.itemId) ||
          !tool ||
          world.itemDefinitions[tool.definitionId]?.gatheringTool?.resourceId !==
            target.resource.definitionId
        )
          return reject(
            'tool-unavailable',
            command.gatheringMode === 'carried-tool'
              ? 'Carry that exact compatible gathering tool first.'
              : 'Equip that exact compatible gathering tool first.',
          );
      }
      action = temporary('gather', target.resource.workSeconds);
      action.targetId = target.id;
      action.itemId = command.itemId;
      const definition = world.itemDefinitions[target.resource.definitionId]!;
      action.gathering = {
        mode: command.gatheringMode ?? (command.itemId ? 'equipped-tool' : 'available-tools'),
        source: itemDefinitionPin(definition),
        ...(command.itemId
          ? {
              tool: itemDefinitionPin(
                world.itemDefinitions[itemFor(world, command.itemId)!.definitionId]!,
              ),
            }
          : {}),
      };
      if (tracksMaterialOrigins(definition)) {
        const permissions = options.constructionPermissions ?? [],
          prepared = options.choicePreparation;
        const index =
          prepared?.world === world && prepared.permissions === permissions
            ? (prepared.materialPermissions ??= prepareConstructionPermissions(
                world.id,
                permissions,
              ))
            : undefined;
        const binding = gatherMaterialPermission(
          world.id,
          permissions,
          actor.id,
          target.id,
          itemDefinitionPin(definition),
          index,
        );
        if (binding && 'ok' in binding) return binding;
        if (binding) action.materialPermission = binding;
      }
      break;
    }
    case 'craft': {
      const recipe = getOwn(world.recipes, command.recipeId);
      if (!recipe) return reject('unknown-recipe', 'That technique has not been admitted.');
      if (!world.knowledge[actor.id]?.some((record) => record.recipeId === recipe.id))
        return reject('not-learned', 'This actor has not learned that technique.');
      try {
        validateInstalledRecipe(world, recipe);
      } catch {
        return reject(
          'stale-recipe',
          'This technique has changed or missing material prerequisites.',
        );
      }
      action = temporary('craft', recipe.workSeconds);
      action.recipeId = recipe.id;
      action.recipePin = recipeMechanicalPin(recipe);
      const manufacture = prepareManufacture(
        world,
        actor.id,
        recipe,
        command.tools,
        prepareManufactureStock(world, actor.id, availability),
      );
      if ('ok' in manufacture) return manufacture;
      action.manufactureTools = manufacture.tools;
      preparedMaterials = manufacture.claims;
      break;
    }
    case 'equip': {
      const item = itemFor(world, command.itemId);
      if (
        !item ||
        !accessiblePossession(world, actor.id, item.id) ||
        !world.itemDefinitions[item.definitionId]?.equipment
      )
        return reject('not-equippable', BASE_EQUIPMENT_COPY.unavailable);
      if (itemHasReservations(world, item.id, availability) || (!replacing && component.action))
        return reject('not-equippable', 'Choose a free tool in this inventory.');
      const problem = equipmentProblem(world, actor.id, item.id, undefined, availability);
      if (problem) return reject('not-equippable', problem);
      break;
    }
    case 'practice-shot':
    case 'aim':
    case 'shoot-once':
    case 'hunt': {
      if (combatRecoveryDeadline(world, actor) > world.simTime)
        return reject('combat-recovery', BASE_GUARD_TEXT.recovery);
      const point =
        command.type === 'aim' || command.type === 'shoot-once' ? command.aimPoint : undefined;
      const selected = entityOwn(world.entities, command.targetId ?? '');
      const target =
        point && selected && !rangedTargetAllowed(world, selected) ? undefined : selected;
      const practice = command.type === 'practice-shot';
      if (
        (!point && !target) ||
        (target &&
          (target.id === actor.id ||
            (practice ? !target.practiceTarget : !rangedTargetAllowed(world, target))))
      )
        return reject(
          'invalid-target',
          practice
            ? 'Choose a supported inert practice target.'
            : rangedPolicy(world)!.invalidTargetText,
        );
      if (target && !visible(world, actor, target))
        return reject('not-visible', 'The target is out of sight.');
      const weaponItemId =
        command.weaponItemId ?? equippedItem(world, actor.id, 'ranged')?.id ?? '';
      const autoEquip = 'autoEquip' in command && command.autoEquip;
      const item = itemFor(world, weaponItemId);
      const rangedWeapon = item && world.itemDefinitions[item.definitionId]?.rangedWeapon;
      if (
        !item ||
        !accessiblePossession(world, actor.id, item.id) ||
        !rangedWeapon ||
        (!equippedItem(world, actor.id, 'ranged', item.id) && !autoEquip)
      )
        return reject('no-weapon', 'Equip a suitable ranged tool first.');
      if (autoEquip) {
        const problem = equipmentProblem(world, actor.id, item.id, 'ranged', availability);
        if (problem) return reject('weapon-unavailable', problem);
      }
      if (
        command.type === 'aim' &&
        command.manualExecution &&
        target &&
        !point &&
        distance3D(interactionAnchor(world, actor), baseRangedTargetPoint(world, target)) >
          rangedWeapon.range
      )
        return reject('out-of-range', BASE_SKILLED_TEXT.outOfRange);
      if (point) {
        const problem = pointShotProblem(
          world,
          actor,
          point,
          rangedWeapon.range,
          'aimPointSubject' in command ? command.aimPointSubject : undefined,
        );
        if (problem) return problem;
      }
      const ammo = ammoFor(
        world,
        actor.id,
        rangedWeapon.ammunitionKind,
        command.ammoItemId,
        availability,
      );
      if (!ammo)
        return reject(
          'no-ammunition',
          `Need compatible ${rangedWeapon.ammunitionKind} ammunition.`,
        );
      const competence = toolPracticeDefinition(world, world.itemDefinitions[item.definitionId]!);
      if (competence && competenceValue(component, competence) === undefined)
        return reject(
          'competence-unavailable',
          'This character’s handling is unavailable. The world creator must restore it before this shot.',
        );
      if (practice) {
        if (!competence || target!.practiceTarget!.attributeId !== competence.id)
          return reject(
            'unsupported-tool',
            'This practice target requires its supported tool mechanism.',
          );
        if (hasOtherTargetUser(world, actor.id, 'practice-shot', target!.id))
          return reject(
            'target-in-use',
            'Another person is using this practice target. Choose a shot after they finish.',
          );
        if (
          distance3D(interactionAnchor(world, actor), baseRangedTargetPoint(world, target!)) <=
            rangedApproachRange(world, rangedWeapon.range) &&
          hasLineOfSight(
            world,
            interactionAnchor(world, actor),
            baseRangedTargetPoint(world, target!),
          )
        ) {
          const safety = practiceLaneProblem(
            world,
            actor,
            target!,
            rangedWeapon.range,
            competence.practice!,
          );
          if (safety) return safety;
        }
      }
      action = temporary(command.type, shotPreparationSeconds(world, competence?.practice));
      if (competence) action.competencePin = definitionPin(competence);
      action.targetId = target?.id;
      action.weaponItemId = item.id;
      action.ammoItemId = ammo.id;
      if (command.type !== 'practice-shot') {
        action.rangedPolicyPin = world.moduleManifest.rangedPolicyPin!;
        if (target?.actor) action.targetLife = target.actor.physicalLife ?? 0;
        action.lethalPermission = command.lethalPermission;
        action.requiresLethalReview = command.humanInitiated;
        const permission = target ? attackPermissionProblem(world, actor, target, action) : null;
        if (permission) return permission;
      }
      action.ranged = bindAim(world, actor, action, command.type === 'aim');
      if (point)
        action.ranged = retargetAim(action.ranged, {
          aimPoint: point,
          aimPointSubject: 'aimPointSubject' in command ? command.aimPointSubject : undefined,
        });
      if ('aimPointSubject' in command && command.aimPointSubject)
        action.ranged.aimPointSubject = { ...command.aimPointSubject };
      if (command.type === 'aim' && command.manualExecution) {
        action.attackExecution = bindAttackExecution(world, action);
        if (!action.attackExecution)
          return reject('execution-unavailable', BASE_SKILLED_TEXT.noHeldRelease);
      }
      const review = options.skipLethalReview
        ? null
        : practice || (command.type === 'aim' && !command.manualExecution)
          ? null
          : point
            ? aimProblem(world, actor, action, true)
            : target
              ? attackReviewProblem(world, actor, target, action)
              : null;
      if (review) return review;
      break;
    }
    case 'harvest': {
      const target = entityOwn(world.entities, command.targetId);
      if (
        !target?.remains ||
        target.remains.phase !== 'fresh' ||
        target.remains.harvested ||
        !target.remains.yields.length
      )
        return reject('not-harvestable', 'There are no unharvested remains there.');
      if (!visible(world, actor, target))
        return reject('not-visible', 'Move within sight of the remains.');
      if (!canCut(world, actor.id))
        return reject('missing-tool', 'A cutting point is needed to prepare the remains.');
      action = temporary('harvest', SIMULATION_RULES.harvestSeconds);
      action.targetId = target.id;
      break;
    }
    case 'cook': {
      const definition = preparationDefinition(world, command);
      const heat = entityOwn(world.entities, command.heatId);
      if (!definition) return reject('stale-preparation', preparationCopy.stale);
      if (!heat?.heat?.lit || !visible(world, actor, heat))
        return reject('no-heat', preparationCopy.heatNeeded);
      action = temporary('cook', definition.workSeconds);
      action.heatId = heat.id;
      action.foodPreparation = {
        definition: preparationPin(world, definition)!,
        inputs: { ...command.inputs },
        items: [
          ...new Set(
            [...definition.inputs, ...definition.outputs].map((input) => input.definitionId),
          ),
        ].map((id) => itemDefinitionPin(world.itemDefinitions[id]!)),
      };
      break;
    }
    case 'fish': {
      const target = entityOwn(world.entities, command.targetId);
      const definition = castDefinition(world, target);
      const problem =
        castBindingProblem(world, actor, target, command.itemId) ??
        (target && castGeometryProblem(world, actor, target, false));
      if (problem || !definition || !target?.resource?.cast)
        return reject('cast-unavailable', problem ?? 'Choose a compatible authored source.');
      if (target.resource.quantity <= 0) return reject('depleted', definition.exhaustedText);
      action = temporary('fish', definition.workSeconds);
      action.targetId = target.id;
      action.itemId = command.itemId;
      action.destination = { ...target.resource.cast.stance };
      action.fishing = {
        definition: definitionPin(definition),
        source: castSourcePin(target),
        tool: itemDefinitionPin(
          world.itemDefinitions[itemFor(world, command.itemId)!.definitionId]!,
        ),
        output: itemDefinitionPin(world.itemDefinitions[target.resource.definitionId]!),
      };
      break;
    }
    case 'eat': {
      const consumption = applicableConsumption(world, actor);
      if (!consumption)
        return reject('not-applicable', 'This body has no applicable consumption service.');
      const item = itemFor(world, command.itemId!);
      if (!item || !accessiblePossession(world, actor.id, item.id))
        return reject('not-edible', consumption.unavailableText);
      const definition = world.itemDefinitions[item.definitionId];
      const refusal = consumption.refusals.find((r) => r.itemType === item.definitionId);
      if (refusal) return reject('not-edible', refusal.reason);
      if (!definition || !Number.isFinite(definition.nutrition) || !(definition.nutrition! > 0))
        return reject('not-edible', consumption.unavailableText);
      const meter = attributeDefinition(world, consumption.attributeId)!;
      const address = stateAddress(actor.id, meter),
        before = readState(world, address, 'owner');
      if (
        before.status !== 'known' ||
        typeof before.value !== 'number' ||
        meter.schema.kind !== 'number'
      )
        return reject('not-applicable', consumption.unavailableText);
      if (availableItemQuantity(world, item.id) < 1)
        return reject('unavailable', consumption.unavailableText);
      break;
    }
    case 'transfer-stock': {
      if (!activityCommandSupported(world, command.type))
        return reject('unsupported-command', 'The chosen stock-transfer support is unavailable.');
      const prepared = prepareStockTransfer(world, actor.id, command, command.id);
      if (prepared.status !== 'ready') return reject(prepared.status, prepared.message);
      break;
    }
    case 'drop': {
      if (command.sources) {
        const problem = inventoryGroupReason(world, actor, command.sources, command.quantity);
        if (problem) return reject('cannot-drop', problem);
        for (const source of command.sources) {
          const reason = dropItemReason(world, actor, source.itemId, source.quantity);
          if (reason) return reject('cannot-drop', reason);
        }
        break;
      }
      const reason = dropItemReason(world, actor, command.itemId, command.quantity);
      if (reason) return reject('cannot-drop', reason);
      break;
    }
    case 'replenish': {
      const prepared = prepareReplenishment(world, actor, command.attributeId, command.targetId);
      if ('ok' in prepared) return prepared;
      action = prepared;
      break;
    }
    case 'tend-fire': {
      if (!isFireCareCommand(command))
        return reject('invalid-command', 'Choose to light, fuel or put out a campfire.');
      const fire = entityOwn(world.entities, command.targetId);
      const guard = fireStockGuard(command);
      const fuel = guard ? bindFireFuel(world, actor.id, guard, command.itemId) : undefined;
      const problem = fireCareProblem(
        world,
        actor,
        fire,
        command.operation,
        fuel?.id ?? command.itemId,
        guard,
      );
      if (problem?.code === 'no-longer-needed') {
        return { ...outcome(true, problem.code, problem.message), spent: 0 };
      }
      if (problem) return reject(problem.code, problem.message);
      action = temporary('tend-fire', BASE_FIRE_CARE[command.operation].workSeconds);
      action.targetId = fire!.id;
      action.fireOperation = command.operation;
      if (guard) action.fireGuard = guard;
      if (fuel?.id ?? command.itemId) action.itemId = fuel?.id ?? command.itemId;
      break;
    }
    case 'learn-record': {
      const read = prepareRecipeLearning(world, command);
      if (!('recipe' in read)) return read;
      break;
    }
    case 'inspect-inventory': {
      try {
        inspectPossessions(
          world,
          actor.id,
          command.after,
          command.expectedRevision,
          command.containerId,
          command.expectedScope,
          command.itemId,
        );
      } catch (error) {
        return reject(
          'inspection-unavailable',
          error instanceof Error ? error.message : 'Inspection unavailable.',
        );
      }
      break;
    }
    case 'status-effect': {
      const target = entityOwn(world.entities, command.targetId);
      const definition = world.statusEffectPolicy.definitions.find(
        (d) => d.id === command.definitionId,
      );
      if (
        !target ||
        !definition?.actions ||
        !['activate', 'deactivate'].includes(command.operation)
      )
        return reject(ordinaryRules.invalidEffect.code, ordinaryRules.invalidEffect.message);
      if (
        command.facingHeading !== undefined &&
        (!Number.isFinite(command.facingHeading) ||
          definition.presentation?.pose !== 'horizontal' ||
          command.operation !== 'activate')
      )
        return reject(ordinaryRules.invalidFacing.code, ordinaryRules.invalidFacing.message);
      if (command.restingPlaceId !== undefined || command.restingBay !== undefined) {
        if (
          !command.restingPlaceId ||
          command.restingBay === undefined ||
          command.operation !== 'activate' ||
          definition.presentation?.pose !== 'horizontal' ||
          target.id !== actor.id
        )
          return reject(
            ordinaryRules.invalidRestingPlace.code,
            ordinaryRules.invalidRestingPlace.message,
          );
        const fit = evaluateAssemblyRest(
          world,
          target.id,
          command.restingPlaceId,
          command.restingBay,
          true,
        );
        if ('ok' in fit) return reject(fit.code, fit.message);
        if (command.facingHeading !== fit.facingHeading)
          return reject('invalid-pose', 'The resting posture must fit the selected bay.');
      }

      if (
        target.id !== actor.id &&
        (!definition.actions.allowOther ||
          (command.operation === 'activate' && !definition.actions.activateOther) ||
          !visible(world, actor, target) ||
          !canReachEntity(world, actor, target, SIMULATION_RULES.interactionRadius))
      )
        return reject(ordinaryRules.outOfReach.code, ordinaryRules.outOfReach.message);
      if (
        command.operation === 'activate' &&
        !canActivateStatusEffect(
          world,
          { subject: target, source: actor, actionTarget: target },
          definition,
        )
      )
        return reject(ordinaryRules.notApplicable.code, ordinaryRules.notApplicable.message);
      if (
        command.operation === 'deactivate' &&
        !(definition.contribution
          ? activeContributionId(target, definition.id, actor.id)
          : target.statusEffects?.[definition.id]?.active)
      )
        return reject(ordinaryRules.notActive.code, ordinaryRules.notActive.message);
      break;
    }
    default:
      return reject('unsupported', 'This command is not supported.');
  }
  if (action) {
    if (command.cooperation) action.cooperation = cloneValue(command.cooperation);
    if (command.combatHelpId) action.combatHelpId = command.combatHelpId;
    if (
      action.type !== 'follow' &&
      !(action.type === 'strike' && action.attackExecution) &&
      ![
        'craft',
        'guard',
        'coaching',
        'evade',
        'place-hearth',
        'operate-gate',
        'impact-boundary',
      ].includes(action.type)
    ) {
      const prepared = prepareApproach(world, actor, action, options.suppliedRoute);
      if ('ok' in prepared) return prepared;
      approachEffects = { ...approachEffects, ...prepared };
    }
    const materials = preparedMaterials ?? workMaterials(world, actor, action, availability);
    if ('ok' in materials) return materials;
    if (
      materials.length &&
      resourceGroupProblem(
        world,
        { invocationId: action.id, fulfillment: 'all-or-nothing', operations: materials },
        availability,
      )
    )
      return reject('missing-material', 'The required materials are no longer available.');
    if (
      component.action?.type === 'status-effect' &&
      !world.statusEffectPolicy.definitions
        .find((d) => d.id === component.action?.definitionId)
        ?.interruptOn.includes('new-action')
    )
      return reject(ordinaryRules.cannotInterrupt.code, ordinaryRules.cannotInterrupt.message);
  }
  return (
    (action ? { action, approachEffects } : undefined) ??
    outcome(true, 'available', 'Current prerequisites are available; execution rechecks them.')
  );
}

/** The ground controller supplies its one selected route. Ordinary movement
 * admission owns installation; ground escape adds no second selection or draw.
 * docs/projects/bookkeeping-simplification-tech-design.md#actual-route-selection-and-randomness */
function nativeMovementTransition(
  original: WorldState,
  actorId: string,
  route: NativeRefugeRoute,
  mode: 'travel' | 'escape',
  sealCompleted: boolean,
): Transition {
  const animal = entityGet(original.entities, actorId)!,
    state = animal.animal!,
    episode = state.episode;
  const pin = mode === 'escape' ? episode!.profilePin : state.profile;
  const profile = nativeResponseProfile(original, pin);
  if (!profile)
    return {
      world: original,
      events: [],
      outcome: outcome(
        false,
        'missing-native-profile',
        'The native movement profile is unavailable.',
      ),
    };
  const binding: NativeLocomotion = {
    profile: { ...pin },
    locomotion: mode === 'escape' ? episode!.locomotion : state.locomotion,
    mode,
    ...(mode === 'escape'
      ? { episodeId: episode!.id, generation: episode!.proposalGeneration }
      : {}),
  };
  const command: Command = {
    id: `native-move-${original.nextId}`,
    actorId,
    type: 'move',
    destination: { ...route.candidate.point },
  };
  const movementOptions = {
    nativeController: true as const,
    nativeMovement: { binding, path: route.path },
  };
  const transition = withWorkMeter(WORK_LIMITS.group, () => {
    chargeWork({ inputBytes: (JSON.stringify(command)?.length ?? 0) * 3 });
    return executeCommandNative(original, command, movementOptions, false);
  });
  if (!transition.outcome.ok) return { ...transition, world: original, events: [] };
  const inDraft = transition.world === original;
  const world = inDraft ? transition.world : draftWorld(transition.world),
    current = entityGet(world.entities, actorId)!,
    action = current.actor!.action!;
  if (mode === 'escape') {
    const active = current.animal!.episode!;
    active.refuge = {
      ...(active.acousticCue
        ? { acousticDirection: cloneValue(active.acousticCue.sound.direction) }
        : {}),
      point: { ...route.candidate.point },
      selectedAt: world.simTime,
      generation: active.proposalGeneration,
    };
    active.movement = { kind: 'action', id: action.id };
    active.mode = 'escaping';
    active.reviewAt = world.simTime + profile.reviewSeconds;
    delete active.proposal;
    delete active.blocked;
    delete active.clearSince;
  }
  reconcileAnimalWander(world, current);
  recordAnimalClockWrite(world, actorId);
  recordSemanticChange(world, { kind: 'state', entityId: actorId, field: 'behavior' });
  const result = (inDraft ? finishInDraft : finishCommandTransition)(
    world,
    transition.events,
    transition.outcome,
  );
  // The next animal must not finalize every earlier walk again. Only an immutable
  // input grants ownership of these completed branches; mutable builders keep theirs.
  // docs/save-and-load.md#continuation-and-identity
  if (sealCompleted && !inDraft && !isPrivateCommandWorld(result.world))
    freezeWorld(result.world, { completedTransition: true });
  return result;
}

/** Commands keep their semantic boundary and isolated rollback even when their
 * owning native batch can defer immutable publication until its final return. */
function finishCommandTransition(
  world: WorldState,
  events: WorldEvent[],
  result: Outcome,
): Transition {
  const completed = finishInDraft(world, events, result);
  return { ...completed, world: finishCommandWorld(world) };
}

/** The initially shared case has no normal refusal after the first write and
 * no effectful ending of old work. All ordinary consequence owners still run. */
function qualifiedNativeMovement(world: WorldState, actor: Entity, command: Command): boolean {
  if (
    !hasOwnedCommandBatch(world) ||
    command.type !== 'move' ||
    command.cooperation ||
    command.combatHelpId ||
    actor.actor?.agency.plan ||
    combatRecoveryDeadline(world, actor) > world.simTime ||
    statusInterruptionRequired(world, actor, 'new-action')
  )
    return false;
  const previous = actor.actor?.action;
  if (!previous) return true;
  return (
    previous.type === 'move' &&
    previous.stage === 'approaching' &&
    !!previous.nativeLocomotion &&
    !previous.cooperation &&
    !previous.combatHelpId &&
    !previous.guard &&
    !occurrenceFor(world, actor.id, previous.id) &&
    heldInvocationResources(world, previous.id).next().done === true
  );
}

/** Accepted commands are idempotent by id+body. Rejections cause no physical effects. */
export function executeCommand(
  original: WorldState,
  command: Command,
  options: {
    preview?: boolean;
    nativeController?: true;
    nativeMovement?: { binding: NativeLocomotion; path?: SurfacePoint[] };
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
    tradeDisclosures?: import('./handover.js').TradeDisclosureContext;
  } = {},
): Transition {
  const nested = inWorkGroup();
  try {
    return withWorkMeter(WORK_LIMITS.group, () => {
      chargeWork({ inputBytes: (JSON.stringify(command)?.length ?? 0) * 3 });
      return executeCommandNative(original, command, options, !nested);
    });
  } catch (error) {
    if (!(error instanceof WorkBudgetError || error instanceof ResourceReservationError) || nested)
      throw error;
    return { world: original, events: [], outcome: outcome(false, error.code, error.message) };
  }
}

function executeCommandNative(
  original: WorldState,
  command: Command,
  options: {
    preview?: boolean;
    nativeController?: true;
    nativeMovement?: { binding: NativeLocomotion; path?: SurfacePoint[] };
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
    tradeDisclosures?: import('./handover.js').TradeDisclosureContext;
  },
  standalone: boolean,
): Transition {
  const ordinaryRules = selectedOrdinaryActionRules(original);
  const reject = (code: string, message: string): Transition => ({
    world: original,
    events: [],
    outcome: outcome(false, code, message),
  });
  if (
    !command ||
    !validId(command.id) ||
    !validId(command.actorId) ||
    (command.purpose !== undefined &&
      (typeof command.purpose !== 'string' ||
        !command.purpose.trim() ||
        command.purpose.length > 120))
  )
    return reject(ordinaryRules.invalidCommand.code, ordinaryRules.invalidCommand.message);
  const digest = canonicalJson(command);
  const receipt = options.nativeController
    ? undefined
    : orderedRecordOwn(original.commandReceipts, command.id);
  if (receipt)
    return receipt.digest === digest
      ? { world: original, events: [], outcome: { ...receipt.outcome, code: 'duplicate' } }
      : reject(ordinaryRules.idempotencyConflict.code, ordinaryRules.idempotencyConflict.message);
  if (!nativeCommandSupported(original, command.type))
    return reject(
      ordinaryRules.unsupportedCapability.code,
      ordinaryRules.unsupportedCapability.message,
    );
  if (command.type === 'eat' && command.sourceId) {
    if (!isActivityCommand(command, activityCommandSyntax(original)))
      return reject('invalid-command', 'Choose an exact item or a supported selected stock scope.');
    const actorProblem = nativeActorProblem(original, command);
    if (actorProblem) return { world: original, events: [], outcome: actorProblem };
  }
  const consumption = resolveConsumptionStock(original, command);
  if ('ok' in consumption) {
    if (!consumption.ok || options.preview)
      return { world: original, events: [], outcome: consumption };
    const world = draftWorld(original, { retainNativeValues: true });
    if (!options.nativeController)
      orderedRecordSet(world.commandReceipts, command.id, { digest, outcome: consumption });
    return finishCommandTransition(world, [], consumption);
  }
  command = consumption;
  const activity = isActivityCommand(command, activityCommandSyntax(original));
  const prepared =
    activity || command.type === 'learn-record'
      ? prepareNativeOperation(original, command, {
          constructionPermissions: options.constructionPermissions,
          campAssetPermissions: options.campAssetPermissions,
          boundaryExits: options.boundaryExits,
          suppliedRoute: options.nativeMovement?.path,
        })
      : nativeActorProblem(original, command);
  if (prepared && 'ok' in prepared && !prepared.ok)
    return { world: original, events: [], outcome: prepared };
  let action = prepared && !('ok' in prepared) ? prepared.action : undefined;
  let approachEffects = prepared && !('ok' in prepared) ? prepared.approachEffects : undefined;
  if (command.type === 'operate-gate' && prepared && 'ok' in prepared && prepared.ok) {
    if (options.preview) return { world: original, events: [], outcome: prepared };
    const recorded = draftWorld(original, { retainNativeValues: true });
    orderedRecordSet(recorded.commandReceipts, command.id, { digest, outcome: prepared });
    return finishCommandTransition(recorded, [], prepared);
  }
  if (options.nativeMovement) {
    const actor = entityGet(original.entities, command.actorId)!;
    const binding = options.nativeMovement.binding,
      state = actor.animal;
    const pin = binding.mode === 'escape' ? state?.episode?.profilePin : state?.profile;
    const locomotion = binding.mode === 'escape' ? state?.episode?.locomotion : state?.locomotion;
    if (
      !options.nativeController ||
      actor.actor?.controller !== 'native' ||
      !state ||
      !action ||
      action.type !== 'move' ||
      !action.destination ||
      canonicalJson(pin) !== canonicalJson(binding.profile) ||
      (locomotion !== binding.locomotion &&
        !(
          binding.mode === 'travel' &&
          foragingProfile(original, actor)?.hunt?.locomotionId === binding.locomotion &&
          state.foraging?.work?.kind === 'hunt'
        )) ||
      (binding.mode === 'escape' &&
        (binding.episodeId !== state.episode?.id ||
          binding.generation !== state.episode?.proposalGeneration))
    )
      return reject(
        ordinaryRules.staleNativeMovement.code,
        ordinaryRules.staleNativeMovement.message,
      );
    const from = supportedPosition(actor);
    if (!from) return reject('unsupported', 'Native movement requires actual support.');
    action.nativeLocomotion = { ...binding, profile: { ...binding.profile } };
  }
  const source = entityOwn(original.entities, command.actorId)!;
  if (
    options.nativeController &&
    (source.actor?.controller !== 'native' || (!source.threat && !source.animal))
  )
    return reject(
      ordinaryRules.unsupportedController.code,
      ordinaryRules.unsupportedController.message,
    );
  if (options.nativeController && source.animal && action?.navigation) {
    const wait = nativeResponseProfile(
      original,
      source.animal.episode?.profilePin ?? source.animal.profile,
    )?.candidates.navigationWait;
    if (wait) action.navigation.request = { ...action.navigation.request, wait };
  }
  let result = outcome(true, ordinaryRules.accepted.code, ordinaryRules.accepted.message);
  const statusDefinition =
    options.preview && command.type === 'status-effect'
      ? original.statusEffectPolicy.definitions.find((d) => d.id === command.definitionId)
      : undefined;
  // These choices share complete record admission without discarded episode/evidence
  // mutations. Status activation also proves ongoing-work capacity at its owner; if
  // interruption might be needed to free capacity, retain exact disposable execution.
  // Nested callers still execute below to charge their existing work allowance.
  let choiceOutcome: Outcome | undefined;
  const equipmentPreview =
    options.preview &&
    standalone &&
    !options.nativeController &&
    activity &&
    command.type === 'equip';
  if (options.preview && standalone && !options.nativeController && activity) {
    if (command.type === 'coaching' && command.operation !== 'feedback')
      choiceOutcome = coachingChoiceOutcome(
        practiceDefinition(original, command.attributeId)!,
        command.operation,
      );
    else if (
      command.type === 'status-effect' &&
      statusDefinition &&
      (command.operation === 'deactivate' ||
        statusWorkFits(original, entityGet(original.entities, command.targetId)!, statusDefinition))
    )
      choiceOutcome = statusEffectChoiceOutcome(original, statusDefinition, command.operation);
  }
  if (choiceOutcome || equipmentPreview) {
    const source = entityGet(original.entities, command.actorId)!;
    if (isRecordedActivityCommand(command, activityCommandSyntax(original))) {
      const plan = source.actor!.agency.plan;
      const record = prepareActivity(
        original,
        command,
        command.id,
        startingActivityView(original, command),
        plan?.steps.some((step) => step.id === command.id) ? plan.id : undefined,
      );
      if ('ok' in record) return { world: original, events: [], outcome: record };
    }
    if (choiceOutcome)
      return {
        world: original,
        events: [],
        outcome: choiceOutcome,
      };
  }
  // These scheduled families have no material admission after prepareNativeOperation.
  // Replenishment checks its source/meter/reach here; following prepares its route without
  // recording a sighting. Their remaining setup adds effects, not starting refusals.
  // Standalone previews reuse those exact current checks
  // before allocating IDs, recording experience or interrupting work in a throwaway draft.
  // A native move's exact controller, route and action were completely checked above;
  // its preview needs no discarded mutation even inside the native loop. Other nested
  // callers retain disposable execution and their interruption-event work charges.
  // Other families retain later checks or remain unqualified.
  // Cooking's startWork still admits the atomic ingredient group, including quantity,
  // reservation and work limits. Keep that disposable transaction until its remaining
  // refusal checks have a shared read-only preflight; AC11/PF05 track that optimization.
  // docs/action-capabilities.md#action-availability-and-temporary-execution
  if (
    options.preview &&
    (standalone || !!options.nativeMovement) &&
    action &&
    [
      'assemble',
      'operate-gate',
      'impact-boundary',
      'place-hearth',
      'move',
      'evade',
      'strike',
      'gather',
      'hunt',
      'aim',
      'shoot-once',
      'practice-shot',
      'coaching',
      'harvest',
      'pickup',
      'replenish',
      'follow',
      'guard',
      'fish',
    ].includes(action.type)
  )
    return {
      world: original,
      events: [],
      outcome: result,
    };
  if (options.preview && standalone && command.type === 'learn-record')
    return { world: original, events: [], outcome: result };
  if (options.preview && command.type === 'handover') {
    if (command.operation === 'withdraw-use') {
      const problem = contributionWithdrawalProblem(
        original,
        source,
        command,
        options.constructionPermissions ?? [],
      );
      if (problem) return { world: original, events: [], outcome: problem };
    } else if ('offered' in command) {
      const offer = prepareItemOffer(
        original,
        source,
        command,
        options.constructionPermissions,
        options.tradeDisclosures,
      );
      if ('ok' in offer) return { world: original, events: [], outcome: offer };
    } else {
      const problem = itemOfferReplyProblem(
        original,
        source,
        command,
        options.constructionPermissions,
      );
      if (problem) return { world: original, events: [], outcome: problem };
    }
    // The same read-only owners guard execution. Simulating transfers and witness
    // notices here multiplies menu preparation by nearby people without adding a
    // prerequisite. The actual command still rechecks and commits its effects.
    // docs/action-capabilities.md#action-availability-and-temporary-execution
    return {
      world: original,
      events: [],
      outcome: outcome(true, 'available', 'The selected operation is available.'),
    };
  }
  if (command.type === 'outing') {
    const check = isCompactCommand(command)
      ? prepareCompact(original, command)
      : prepareOuting(original, command, options);
    if ('ok' in check) return { world: original, events: [], outcome: check };
    // Both real admissions repeat these checks; the preview never creates consent.
    if (options.preview)
      return {
        world: original,
        events: [],
        outcome: outcome(
          true,
          'available',
          'trip' in check && check.trip.kind === 'cooperate'
            ? cooperationTermsLabel(original, check.trip.terms) +
                '. ' +
                original.socialOfferPolicy!.cooperation!.description
            : 'compact' in check
              ? compactTermsLabel(original, check.compact.terms)
              : 'The selected invitation choice is available.',
        ),
      };
  }
  const inDraft =
    !standalone &&
    !options.preview &&
    !!options.nativeMovement &&
    !!options.nativeController &&
    action?.type === 'move' &&
    action.stage === 'approaching' &&
    qualifiedNativeMovement(original, source, command);

  // Uncoupled numeric continuations belong to each character. Starting this
  // command settles its actor only; target setters/effect/work owners settle
  // their own exact episodes. Generic builder drafts keep the complete barrier.
  const world = inDraft
    ? original
    : draftWorld(original, { materializeNativeEntities: [command.actorId] });
  if (inDraft) materializeNativeEntity(world, command.actorId);
  const actor = entityGet(world.entities, command.actorId)!;
  const component = actor.actor!;
  const events: WorldEvent[] = [];
  const constructionBatch: NativeConstruction = constructionPermissionBatch(
    world.id,
    options.constructionPermissions ?? [],
    options.campAssetPermissions ?? [],
  );
  constructionBatch.boundaryExits = options.boundaryExits;
  constructionBatch.nativeValueHolds = prepareNativeValueHolds(world, options.nativeValueHolds);
  if (component.action?.guard && world.simTime >= component.action.guard.expiresAt)
    recoverGuard(world, actor, component.action.guard.expiresAt);
  // A drop preview still checks the structural transfer, but never installs its action
  // record. Capacity admission above remains identical; other families retain bookkeeping.
  // docs/projects/parallel-batch-03-personal-game-tech-design.md#algorithm-boundary
  const experience =
    !options.nativeController &&
    !equipmentPreview &&
    !(options.preview && command.type === 'drop') &&
    isRecordedActivityCommand(command, activityCommandSyntax(world))
      ? beginActivity(
          world,
          command,
          command.id,
          startingActivityView(original, command, action),
          component.agency.plan?.steps.some((step) => step.id === command.id)
            ? component.agency.plan.id
            : undefined,
        )
      : undefined;
  if (experience && 'ok' in experience) return { world: original, events: [], outcome: experience };
  if (
    activity &&
    !['move', 'follow', 'evade', 'say'].includes(command.type) &&
    restoreLocalPose(world, actor, events)
  ) {
    // Restoring matter can intercept an already committed flight at this instant.
    // Re-admit against that actual body before installing work; ordinary command
    // refusal still rolls this transaction back rather than publishing partial effects.
    settleProjectiles(world, events);
    const current = prepareNativeOperation(world, command, {
      constructionPermissions: options.constructionPermissions,
      campAssetPermissions: options.campAssetPermissions,
      boundaryExits: options.boundaryExits,
    });
    if (current && 'ok' in current && !current.ok)
      return { world: original, events: [], outcome: current };
    action = current && !('ok' in current) ? current.action : undefined;
    approachEffects = current && !('ok' in current) ? current.approachEffects : undefined;
  }
  if (action) {
    action.id = nextId(world, 'action');
    if (approachEffects) commitApproachEffects(world, actor, approachEffects);
    if (action.ranged) action.ranged.reservationId = `${action.id}:projectile`;
    if (experience) bindActivityAction(world, experience, action.id);
    // Immediate cooking is checked with its exact material links by startWork
    // below. Approaching work must also fit before any travel is committed.
    if (action.type === 'cook' && action.stage === 'approaching') {
      const problem = productionRecordProblem(world, actor, action);
      if (problem) return { world: original, events: [], outcome: problem };
    }
  }
  if (action?.type === 'follow') updateFollowPath(world, actor, action);
  if (experience && command.type === 'release-shot') {
    const preparedAim = occurrenceFor(world, actor.id, command.aimId);
    if (preparedAim) experience.connections.push({ from: preparedAim.id, relation: 'support' });
  }
  if (
    experience &&
    (command.type === 'strike' || command.type === 'hunt') &&
    command.weaponItemId
  ) {
    const prior = [...(world.actionExperience.occurrences[actor.id] ?? [])]
      .reverse()
      .find(
        (entry) =>
          entry.command.type === 'equip' &&
          entry.command.itemId === command.weaponItemId &&
          entry.status === 'completed',
      );
    if (prior) experience.connections.push({ from: prior.id, relation: 'support' });
  }
  if (experience && command.type === 'harvest')
    experience.connections.push(
      ...(world.actionExperience.changes[command.targetId] ?? [])
        .filter((link) => link.actorId === actor.id)
        .slice(-1)
        .map((link) => ({
          from: link.occurrenceId,
          relation: 'material' as const,
          port: 'remains',
        })),
    );
  if (!action)
    switch (command.type) {
      case 'release-shot':
      case 'release-strike': {
        const problem =
          command.type === 'release-shot'
            ? releaseShotProblem(world, actor, command)
            : releaseStrikeProblem(world, actor, command);
        if (problem) return { world: original, events: [], outcome: problem };
        if (options.preview)
          return {
            world: original,
            events: [],
            outcome: outcome(true, 'available', BASE_RANGED_TEXT.releaseAvailable),
          };
        const held = component.action!,
          candidate = releaseCandidate(held, command);
        const beforeSubject = attackSubject(held),
          afterSubject = attackSubject(candidate);
        if (beforeSubject?.id !== afterSubject?.id || beforeSubject?.life !== afterSubject?.life) {
          delete held.attackObservers;
          delete candidate.attackObservers;
        }
        const ready = held.ranged?.ready ?? held.attackExecution?.ready;
        if (held.attackExecution && !ready) {
          const pending = {
            input: command.releaseInput ?? { kind: 'ordinary' as const },
            ...(candidate.ranged?.aimTarget
              ? { aimTarget: { ...candidate.ranged.aimTarget } }
              : {}),
            ...(candidate.ranged?.aimPoint
              ? {
                  aimPoint: { ...candidate.ranged.aimPoint },
                  ...(candidate.ranged.aimPointSubject
                    ? { aimPointSubject: { ...candidate.ranged.aimPointSubject } }
                    : {}),
                }
              : {}),
            ...(command.lethalPermission ? { lethalPermission: command.lethalPermission } : {}),
            ...(command.humanInitiated !== undefined
              ? { requiresLethalReview: command.humanInitiated }
              : {}),
          };
          if (
            held.attackExecution.pendingRelease &&
            !command.recoveredRelease &&
            canonicalJson(held.attackExecution.pendingRelease) !== canonicalJson(pending)
          )
            return reject('release-already-requested', BASE_SKILLED_TEXT.releaseAlreadyRequested);
          held.attackExecution.pendingRelease = pending;
          if (candidate.ranged) held.ranged = candidate.ranged;
          selectOffense(world, actor, held, command);
          result = outcome(true, 'release-requested', BASE_SKILLED_TEXT.releaseRequested);
          break;
        }
        Object.assign(held, candidate);
        if (held.attackExecution) delete held.attackExecution.pendingRelease;
        selectOffense(world, actor, held, command);
        if (command.type === 'release-shot') {
          held.ranged!.manual = false;
          completeAction(world, actor, held, events, constructionBatch);
        } else {
          held.attackExecution!.ready = false;
          advanceAction(world, actor, 0, events, constructionBatch);
        }
        result = outcome(true, 'released', BASE_RANGED_TEXT.releaseCompleted);
        break;
      }
      case 'coaching':
        result = applyCoaching(world, actor, command, events);
        if (!result.ok) return { world: original, events: [], outcome: result };
        break;
      case 'activity':
        if (command.interrupt && !command.resume) {
          const refused = suspendCurrentWork(world, actor.id);
          if (refused) return { world: original, events: [], outcome: refused };
        }
        result = startLearnedActivity(
          world,
          actor.id,
          command.id,
          command.methodId,
          command.bindings,
          command.resume,
          options,
          command.humanInitiated,
          command.combatHelpId,
        );
        if (!result.ok) return { world: original, events: [], outcome: result };
        break;
      case 'compose':
        result = startRequestedActivity(world, actor.id, command.id, command, options);
        if (!result.ok) return { world: original, events: [], outcome: result };
        {
          const current = entityGet(world.entities, actor.id)!;
          if (current.actor!.combatReadyAt !== undefined)
            retainCombatRecovery(world, current, 'combat', current.actor!.combatReadyAt);
          if (current.actor!.evasionReadyAt !== undefined)
            retainCombatRecovery(world, current, 'evasion', current.actor!.evasionReadyAt);
        }
        break;
      case 'transfer-item':
      case 'split-item':
      case 'merge-item': {
        if (command.sources) {
          if (command.type !== 'transfer-item')
            return reject('unsupported-command', 'Grouped quantities support moving or dropping.');
          try {
            const moved = moveInventoryGroup(
              world,
              actor,
              command.sources,
              command.quantity,
              command.targetId,
              command.targetRevision,
              command.id,
            );
            result = {
              ...outcome(true, 'items-arranged', itemMoveCopy.success),
              itemId: moved[0],
            };
            emit(
              world,
              events,
              'items-arranged',
              subjectNarration(actor, itemMoveCopy.narration),
              actor,
              undefined,
              undefined,
              'private',
            );
          } catch (error) {
            if (error instanceof WorkBudgetError) throw error;
            return reject(
              'item-unavailable',
              error instanceof Error ? error.message : 'Item transfer unavailable.',
            );
          }
          break;
        }
        // Scope checks precede all hidden-item/capacity diagnostics. Fictional ownership
        // grants neither physical access nor another human's private contents.
        // Merge-target discovery mirrors these checks in object-access mergeTargetAvailable.
        const item = itemFor(world, command.itemId),
          destination = entityOwn(world.entities, command.targetId);
        if (!canHandleItems(world, actor) || !item || !destination)
          return reject('unavailable', itemMoveCopy.unavailable);
        try {
          // Another person's carried inventory changes hands only through their acceptance.
          // Scope checks run first, so the refusal cannot probe hidden items or people.
          // docs/worlds/base/items.md#shared-containers-and-active-work
          if (
            destination.actor &&
            destination.id !== actor.id &&
            canAccessContainer(world, actor.id, item.ownerId) &&
            !offerRecipientProblem(world, actor, destination)
          )
            return reject(
              'needs-acceptance',
              'Offer it to that person instead; it moves only if they accept.',
            );
          if (
            !canAccessContainer(world, actor.id, item.ownerId) ||
            !canAccessContainer(
              world,
              actor.id,
              command.type === 'merge-item'
                ? (itemFor(world, destination.id)?.ownerId ?? '')
                : destination.id,
            )
          )
            return reject('unavailable', 'Choose an accessible possession and destination.');
          const blocked =
            inventoryWorkReason(world, actor.id, item.id) ??
            (command.type === 'merge-item'
              ? inventoryWorkReason(world, actor.id, destination.id)
              : null);
          if (blocked) return reject('in-use', blocked);
          const targetRevision =
            command.type === 'merge-item'
              ? destination.item?.revision
              : (destination.inventoryRevision ?? 0);
          if (
            item.revision !== command.expectedRevision ||
            item.placementRevision !== command.placementRevision ||
            // Moving a bag retains the contents the player reviewed.
            (command.expectedContentsRevision !== undefined &&
              (entityGet(world.entities, item.id)!.inventoryRevision ?? 0) !==
                command.expectedContentsRevision) ||
            targetRevision !== command.targetRevision
          )
            return reject('stale', itemMoveCopy.stale);
          if (world.itemDefinitions[item.definitionId]?.portable !== true)
            return reject('not-portable', itemMoveCopy.notPortable);
          if (command.type === 'split-item' && destination.id !== item.ownerId)
            return reject('stale', itemMoveCopy.splitParent);
          if (command.type === 'merge-item' && command.quantity !== item.quantity)
            return reject('stale', itemMoveCopy.mergeQuantity);
          const resultId =
            command.type === 'split-item'
              ? splitLot(world, item.id, command.quantity, command.id)
              : command.type === 'merge-item'
                ? mergeLots(world, item.id, destination.id, command.id)
                : moveLot(
                    world,
                    item.id,
                    destination.id,
                    command.quantity,
                    command.id,
                    !command.cooperation,
                  );
          result = { ...outcome(true, 'items-arranged', itemMoveCopy.success), itemId: resultId };
          emit(
            world,
            events,
            'items-arranged',
            subjectNarration(actor, itemMoveCopy.narration),
            actor,
            undefined,
            undefined,
            'private',
          );
        } catch (error) {
          if (error instanceof WorkBudgetError) throw error;
          return reject(
            'item-unavailable',
            error instanceof Error ? error.message : 'Item transfer unavailable.',
          );
        }
        break;
      }
      case 'unequip': {
        const equipped = itemFor(world, command.itemId);
        if (
          !equipped ||
          !isEquipped(world, actor.id, equipped.id) ||
          equipped.revision !== command.expectedRevision ||
          equipped.placementRevision !== command.placementRevision
        )
          return reject('stale', BASE_EQUIPMENT_COPY.stale);
        try {
          unequipLot(world, actor.id, command.itemId);
        } catch (error) {
          if (error instanceof WorkBudgetError) throw error;
          return reject(
            'item-unavailable',
            error instanceof Error ? error.message : 'Equipment unavailable.',
          );
        }
        result = outcome(true, 'unequipped', BASE_EQUIPMENT_COPY.released);
        break;
      }
      case 'transfer-stock': {
        if (!activityCommandSupported(world, command.type))
          return reject('unsupported-command', 'The chosen stock-transfer support is unavailable.');
        const moved = transferStock(world, actor.id, command, command.id);
        if (moved.status !== 'moved') return reject(moved.status, moved.message);
        const record = occurrenceFor(world, actor.id, command.id);
        if (record) record.stockResolution = moved.admitted;
        result = {
          ...outcome(
            true,
            'transferred',
            `Moved ${command.quantity} ${world.itemDefinitions[command.definitionId]!.name}; the chosen personal minimum was respected.`,
          ),
          outputs: moved.outputs.map(({ itemId, definitionId, quantity }) => ({
            port: definitionId,
            itemId,
            definitionId,
            quantity,
          })),
        };
        emit(
          world,
          events,
          'items-transferred',
          subjectNarration(actor, `moved selected supplies.`),
          actor,
          command.destinationId,
        );
        break;
      }
      case 'drop': {
        const reason = command.sources
          ? dropInventoryGroup(world, actor, command.sources, command.quantity, events)
          : dropItems(
              world,
              actor,
              command.itemId,
              command.quantity,
              events,
              !!command.cooperation,
            );
        if (reason) return reject('cannot-drop', reason);
        result = outcome(true, 'dropped', world.itemHandling.drop.success);
        break;
      }
      case 'inspect-activities': {
        const inspection = activityLearningCopy.inspection;
        if (
          !Number.isSafeInteger(command.after) ||
          command.after < -1 ||
          (command.methodAfter !== undefined &&
            (!Number.isSafeInteger(command.methodAfter) ||
              command.methodAfter < 0 ||
              command.methodAfter > ACTIVITY_LIMITS.acquisitions))
        )
          return reject('invalid-page', inspection.badPage);
        const event = emit(
          world,
          events,
          inspection.event,
          subjectNarration(actor, [
            inspection.chosen,
            person(actor, 'possessive'),
            inspection.details,
          ]),
          actor,
          undefined,
          { semanticTrigger: true, importance: 6 },
          'private',
        );
        const cursor = (world.actionExperience.learning[actor.id] ??= {
          after: null,
          pending: [],
          assessed: [],
        });
        cursor.inspection = {
          eventId: event.id,
          after: command.after,
          methodAfter: command.methodAfter ?? 0,
        };
        result = outcome(true, 'history-requested', inspection.accepted);
        break;
      }
      case 'inspect-inventory': {
        try {
          const { page, ...cursor } = inspectPossessions(
            world,
            actor.id,
            command.after,
            command.expectedRevision,
            command.containerId,
            command.expectedScope,
            command.itemId,
          );
          const item = command.itemId ? itemFor(world, command.itemId) : undefined;
          const recipeRecord = item && world.itemDefinitions[item.definitionId]?.recipeRecord;
          const previousId = component.inventoryInspection?.containerId;
          const previous = previousId ? entityGet(world.entities, previousId) : undefined;
          // Owned details can add evidence without replacing a world storage
          // page. Its original access and revision checks still apply.
          const keepWorldPage =
            previous?.placement?.mode === 'world' &&
            (!previous.actor || previous.remains) &&
            item &&
            !recipeRecord &&
            custodian(world, item.id) === actor.id;
          if (!keepWorldPage) component.inventoryInspection = cursor;
          cursor.evidenceIds.push(
            ...recordInspectedItems(world, events, actor.id, { ...cursor, page }),
          );
          if (item && recipeRecord) {
            const read = readRecipeRecord(world, actor.id, item.id);
            if ('recipe' in read) {
              emit(
                world,
                events,
                'recipe-record-inspected',
                `I read ${read.definition.name}: ${read.recipe.name}. ${read.recipe.description} Makes ${read.recipe.outputs.map((output) => `${output.quantity} ${world.itemDefinitions[output.definition.id]!.name}`).join(', ')}. Requires ${read.recipe.inputs.map((input) => `${input.quantity} ${world.itemDefinitions[input.definitionId]!.name} (${input.role})`).join(', ')} and ${read.recipe.workSeconds} game seconds of manufacture. ${read.recipe.facts.map((fact) => `${fact.label}: ${fact.value}${fact.unit ? ` ${fact.unit}` : ''}`).join('; ')}. Reading grants no knowledge or item; I can explicitly learn this exact method.`,
                actor,
                undefined,
                {
                  itemId: read.item.id,
                  recipeId: read.recipe.id,
                  methodVersion: read.definition.recipeRecord!.method.version,
                  methodDigest: read.definition.recipeRecord!.method.digest,
                  recordRevision: read.item.revision!,
                  placementRevision: read.item.placementRevision!,
                },
                'private',
              );
            }
          }
          // This cursor owns the details in the event even when another
          // inventory page remains open. Packing is from the admitted parent.
          const parent = cursor.containerId
            ? entityGet(world.entities, cursor.containerId)
            : undefined;
          const load = parent?.container?.load;
          const capacity = parent && itemContainerCapacity(world, parent);
          const packing =
            load !== undefined && capacity !== undefined
              ? ` Packing space: ${load} of ${capacity} units used; ${capacity - load} units free.`
              : '';
          const inspectionEvent = emit(
            world,
            events,
            'inventory-inspected',
            subjectNarration(actor, [
              presentVerb(actor, 'inspect'),
              ' ',
              ...(command.containerId
                ? ['the accessible contents of ', person(command.containerId, 'object', 'definite')]
                : [person(actor, 'possessive'), ' accessible possessions']),
              `:${packing} ${page.join(' ')}${cursor.more ? ' More items remain; the next page can be inspected explicitly.' : ' This is the last page.'}`,
            ]),
            actor,
            undefined,
            { semanticTrigger: true, importance: 6 },
            'private',
          );
          cursor.evidenceIds.push(inspectionEvent.id);
          result = outcome(true, 'inventory-inspected', inspectionCopy.inspected);
        } catch (error) {
          return reject(
            'inspection-unavailable',
            error instanceof Error ? error.message : 'Inspection unavailable.',
          );
        }
        break;
      }
      case 'equip': {
        const item = itemFor(world, command.itemId);
        if (!item) return reject('not-equippable', BASE_EQUIPMENT_COPY.unavailable);
        let equippedId: string;
        const stowed = equipmentConflicts(world, actor.id, item.id);
        try {
          equippedId = atomicObjects(world, (candidate) =>
            equipLot(candidate, actor.id, item.id, command.id),
          );
        } catch (error) {
          if (error instanceof WorkBudgetError) throw error;
          return reject(
            'not-equippable',
            error instanceof Error ? error.message : 'Equipment unavailable.',
          );
        }
        const description = equipmentEquipOutcome(
          world,
          equippedId,
          stowed.map((i) => i.id),
        );
        result = {
          ok: true,
          code: 'equipped',
          message: description.message,
          itemId: equippedId,
        };
        // The isolated physical transaction still checks nested custody, splitting,
        // revisions and attachments. Its successful preview needs no discarded
        // event or witness evidence. Nested callers retain their existing charges.
        // docs/action-capabilities.md#action-availability-and-temporary-execution
        if (equipmentPreview) return { world: original, events: [], outcome: result };
        emit(world, events, 'equipped', subjectNarration(actor, description.narration), actor);
        break;
      }
      case 'outing': {
        result = executeOuting(world, command, events, options);
        if (!result.ok) return reject(result.code, result.message);
        break;
      }
      case 'handover': {
        const done = executeHandover(
          world,
          actor,
          command,
          events,
          constructionBatch,
          options.tradeDisclosures,
        );
        if (!done.ok) return reject(done.code, done.message);
        result = done;
        break;
      }
      case 'eat': {
        const consumption = applicableConsumption(world, actor);
        if (!consumption)
          return reject('not-applicable', 'This body has no applicable consumption service.');
        const item = itemFor(world, command.itemId!);
        if (!item || !accessiblePossession(world, actor.id, item.id))
          return reject('not-edible', consumption.unavailableText);
        const definition = world.itemDefinitions[item.definitionId];
        const refusal = consumption.refusals.find((r) => r.itemType === item.definitionId);
        if (refusal) return reject('not-edible', refusal.reason);
        if (!definition || !Number.isFinite(definition.nutrition) || !(definition.nutrition! > 0))
          return reject('not-edible', consumption.unavailableText);
        const meter = attributeDefinition(world, consumption.attributeId)!;
        const address = stateAddress(actor.id, meter),
          before = readState(world, address, 'owner');
        if (
          before.status !== 'known' ||
          typeof before.value !== 'number' ||
          meter.schema.kind !== 'number'
        )
          return reject('not-applicable', consumption.unavailableText);
        if (!takeItem(world, actor.id, item.id, command.id))
          return reject('unavailable', consumption.unavailableText);
        const after = Math.min(meter.schema.max, before.value + definition.nutrition!);
        const written = writeState(
          world,
          address,
          before.revision,
          { kind: 'replace', value: after },
          events,
          'consumption',
          'transition',
          'effect', undefined, constructionBatch.nativeValueHolds,
        );
        if (written.status !== 'applied' && written.status !== 'unchanged')
          return reject('not-applicable', consumption.unavailableText);
        recordActivityEffect(world, command.id, {
          subjectId: actor.id,
          property: meter.id,
          unit: meter.schema.unit,
          before: before.value,
          after: written.value,
        });
        emit(
          world,
          events,
          'ate',
          bodyNarration(consumption.narration, actor, definition),
          actor,
          undefined,
          { definitionId: definition.id },
        );
        result = outcome(true, 'ate', consumption.successText);
        break;
      }
      case 'status-effect': {
        const target = entityOwn(world.entities, command.targetId);
        const definition = world.statusEffectPolicy.definitions.find(
          (d) => d.id === command.definitionId,
        );
        if (
          !target ||
          !definition?.actions ||
          !['activate', 'deactivate'].includes(command.operation)
        )
          return reject(ordinaryRules.invalidEffect.code, ordinaryRules.invalidEffect.message);
        if (
          command.facingHeading !== undefined &&
          (!Number.isFinite(command.facingHeading) ||
            definition.presentation?.pose !== 'horizontal' ||
            command.operation !== 'activate')
        )
          return reject(ordinaryRules.invalidFacing.code, ordinaryRules.invalidFacing.message);
        if (command.restingPlaceId !== undefined || command.restingBay !== undefined) {
          if (
            !command.restingPlaceId ||
            command.restingBay === undefined ||
            command.operation !== 'activate' ||
            definition.presentation?.pose !== 'horizontal' ||
            target.id !== actor.id
          )
            return reject(
              ordinaryRules.invalidRestingPlace.code,
              ordinaryRules.invalidRestingPlace.message,
            );
          const fit = evaluateAssemblyRest(
            world,
            target.id,
            command.restingPlaceId,
            command.restingBay,
            true,
          );
          if ('ok' in fit) return reject(fit.code, fit.message);
          if (command.facingHeading !== fit.facingHeading)
            return reject('invalid-pose', 'The resting posture must fit the selected bay.');
        }

        if (
          target.id !== actor.id &&
          (!definition.actions.allowOther ||
            (command.operation === 'activate' && !definition.actions.activateOther) ||
            !visible(world, actor, target) ||
            !canReachEntity(world, actor, target, SIMULATION_RULES.interactionRadius))
        )
          return reject(ordinaryRules.outOfReach.code, ordinaryRules.outOfReach.message);
        const effectActive = () =>
          !!(definition.contribution
            ? activeContributionId(target, definition.id, actor.id)
            : target.statusEffects?.[definition.id]?.active);
        const wasActive = effectActive();
        if (command.operation === 'activate') {
          if (
            !activateStatusEffect(
              world,
              definition,
              { subject: target, source: actor, actionTarget: target },
              events,
              'voluntary',
            )
          )
            return reject(ordinaryRules.notApplicable.code, ordinaryRules.notApplicable.message);
          if (command.facingHeading !== undefined) {
            target.spatial.heading = command.facingHeading;
            recordSemanticChange(world, {
              kind: 'spatial',
              entityId: target.id,
              before: worldPosition(target),
              after: worldPosition(target),
            });
          }
        } else {
          if (
            !(definition.contribution
              ? activeContributionId(target, definition.id, actor.id)
              : target.statusEffects?.[definition.id]?.active)
          )
            return reject(ordinaryRules.notActive.code, ordinaryRules.notActive.message);
          deactivateStatusEffect(world, target, definition, events, 'voluntary', actor.id);
        }
        result = statusEffectChoiceOutcome(world, definition, command.operation);
        recordActivityEffect(world, command.id, {
          subjectId: target.id,
          property: definition.label,
          before: wasActive,
          after: effectActive(),
        });
        break;
      }
      case 'confirm-attempt': {
        const alternative = component.agency.attempts.find(
          (attempt) => attempt.id === command.attemptId,
        )?.alternative;
        const first = alternative?.commands[0];
        if (first && alternative && alternative.mode !== 'enqueue') {
          // Disposable native admission, just like menu preview: no effects or RNG are published.
          const preview = executeCommand(
            original,
            { ...first, actorId: actor.id, id: `${command.id}:preview` },
            { ...options, preview: true },
          );
          if (!preview.outcome.ok) return reject(preview.outcome.code, preview.outcome.message);
        }
        result = confirmActionRevision(world, actor.id, command.attemptId, command.id, options);
        // A refused acceptance leaves no partially installed plan behind.
        if (!result.ok) return { world: original, events: [], outcome: result };
        break;
      }
      case 'withdraw-attempt': {
        result = withdrawAttempt(component, command.attemptId);
        break;
      }
      case 'tend-fire': {
        // Only an admitted observation skip reaches here; timed work uses the prepared action.
        if (!prepared || !('ok' in prepared) || prepared.code !== 'no-longer-needed')
          return reject('unsupported', 'This command is not supported.');
        result = { ...prepared, spent: 0 };
        break;
      }
      case 'resume-work': {
        const available = nativeOperationAvailable(
          world,
          command,
          options.constructionPermissions,
          options.campAssetPermissions,
        );
        if (!available.ok) return reject(available.code, available.message);
        resumeWorkByChoice(world, actor.id);
        result = outcome(
          true,
          'resumed',
          'Returned to the exact paused work. The stopped step restarts; committed effects and original limits remain.',
        );
        break;
      }
      case 'cancel': {
        if (
          command.expectedActionId !== undefined &&
          component.action?.id !== command.expectedActionId
        )
          return reject(ordinaryRules.staleAction.code, ordinaryRules.staleAction.message);
        interruptStatusEffects(world, actor, events, 'voluntary');
        if (component.action?.type === 'status-effect')
          return reject(ordinaryRules.cannotCancel.code, ordinaryRules.cannotCancel.message);
        if (component.action) {
          endActivity(
            world,
            actor.id,
            component.action.id,
            outcome(
              false,
              ordinaryRules.cancelledByChoice.code,
              ordinaryRules.cancelledByChoice.message,
            ),
          );
          releaseInvocationResources(world, component.action.id);
        }
        cancelPlan(world, component);
        discardSuspended(world, component, actor.id);
        component.action = null;
        component.planGeneration++;
        result = outcome(true, ordinaryRules.stopped.code, ordinaryRules.stopped.message);
        break;
      }
      case 'encounter-preference': {
        result = changeEncounterPreference(world, actor.id, command.binding, command.operation);
        if (!result.ok) return reject(result.code, result.message);
        break;
      }
      case 'respawn': {
        result = respawnPlayer(world, actor, events);
        if (!result.ok) return reject(result.code, result.message);
        break;
      }
      case 'recover': {
        if (!canRecoverAtCamp(world, actor))
          return reject(
            'cannot-recover',
            bodyPolicy(world)?.recovery?.refusalText ??
              'This body has no available recovery service.',
          );
        const healthBeforeRecovery = component.health;
        const recovery = world.participationPolicy?.safeReturnAnchor;
        if (!recovery || !isWalkable(world, recovery, recovery.surfaceId, bodyProfile(actor)))
          return reject('return-unavailable', 'The configured recovery location is unavailable.');
        setSpatialPosition(world, actor, recovery, recovery.surfaceId);
        delete actor.spatial.flight;
        delete actor.spatial.fallVelocity;
        for (const floor of bodyPolicy(world)!.recovery!.floors) {
          const definition = attributeDefinition(world, floor.attributeId)!;
          const prior = readAttribute(world, actor, definition);
          if (typeof prior !== 'number' || definition.schema.kind !== 'number')
            return reject('cannot-recover', bodyPolicy(world)!.recovery!.refusalText);
          const value = Math.max(prior, floor.value);
          if (definition.implementation === 'native-health-v1')
            setBodyHealth(world, component, rawHealthValue(component, definition, value));
          else {
            const read = readState(world, stateAddress(actor.id, definition), 'owner');
            if (read.status !== 'known')
              return reject('cannot-recover', bodyPolicy(world)!.recovery!.refusalText);
            const written = writeState(
              world,
              stateAddress(actor.id, definition),
              read.revision,
              { kind: 'replace', value },
              events,
              'recovery',
              'now', 'effect', undefined, constructionBatch.nativeValueHolds,
            );
            if (written.status !== 'applied' && written.status !== 'unchanged')
              return reject('cannot-recover', bodyPolicy(world)!.recovery!.refusalText);
          }
        }
        component.incapacitated = false;
        component.alive = true;
        interruptStatusEffects(world, actor, events, 'recovery');
        if (component.action) releaseInvocationResources(world, component.action.id);
        component.action = null;
        component.planGeneration++;
        reconcileBody(world, actor, events, 'camp-recovery');
        recordHealthChange(world, actor, healthBeforeRecovery, 'camp-recovery', events);
        emit(
          world,
          events,
          'recovered',
          bodyNarration(bodyPolicy(world)!.recovery!.narration, actor),
          actor,
        );
        result = outcome(true, 'recovered', bodyPolicy(world)!.recovery!.successText);
        break;
      }
      case 'express': {
        result = commitExpression(world, events, actor.id, command.verb, command.targetId);
        break;
      }
      case 'say': {
        const speechAction = selectedSpeechAction(world);
        if (!canSpeak(actor))
          return reject(speechAction.noSpeech.code, speechAction.noSpeech.message);
        if (
          typeof command.text !== 'string' ||
          command.text.trim().length < 1 ||
          command.text.length > speechAction.maximumCharacters
        )
          return reject(speechAction.invalidSpeech.code, speechAction.invalidSpeech.message);
        const volume = command.volume ?? 'normal';
        if (!isSpeechVolume(volume))
          return reject(speechAction.invalidVolume.code, speechAction.invalidVolume.message);
        if (
          command.targetRole !== undefined &&
          (!command.targetId || !isSpeechTargetRole(command.targetRole))
        )
          return reject(speechAction.invalidRole.code, speechAction.invalidRole.message);
        const target = command.targetId ? entityOwn(world.entities, command.targetId) : undefined;
        const addresseeId = command.targetId;
        if (addresseeId && !entityOwn(world.entities, addresseeId))
          return reject(speechAction.missingRecipient.code, speechAction.missingRecipient.message);
        if (command.targetId && !target?.actor)
          return reject(
            speechAction.nonPersonRecipient.code,
            speechAction.nonPersonRecipient.message,
          );
        // Intention is not delivery: a quiet utterance can miss its target and still be overheard.
        // docs/hearing-and-speech.md#4-speech-volume-and-admission
        emit(
          world,
          events,
          speechAction.eventType,
          { parts: [person(actor), ': ', command.text.trim()] },
          actor,
          command.targetId,
          {
            text: command.text.trim(),
            ...(command.targetId ? { targetRole: command.targetRole ?? 'body' } : {}),
            ...(command.selfIntroduction ? { selfIntroduction: command.selfIntroduction } : {}),
            utteranceId: command.id,
            volume,
            acousticPolicyId: world.moduleManifest.acoustics.id,
            acousticPolicyVersion: world.moduleManifest.acoustics.version,
            sourceLevelDbSplAt1m: world.moduleManifest.acoustics.sourceLevelDbSplAt1m[volume],
          },
        );
        result = outcome(true, speechAction.success.code, speechAction.success.message);
        break;
      }
      case 'goal': {
        if (typeof command.text !== 'string' || !command.text.trim() || command.text.length > 350)
          return reject('invalid-goal', 'Goal must contain 1–350 characters.');
        result = replaceGoals(
          component,
          [command.text.trim()],
          command.id,
          component.controller === 'player' ? 'player' : 'god',
        );
        if (!result.ok) return reject(result.code, result.message);
        break;
      }
      case 'learn-record': {
        const read = prepareRecipeLearning(world, command);
        if (!('recipe' in read)) return reject(read.code, read.message);
        const learned = learnRecipe(world, actor.id, read.recipe.id, 'record', command.id);
        if (learned === 'capacity') return reject('knowledge-capacity', recordCopy.capacity);
        emit(
          world,
          events,
          'method-learned',
          learned === 'acquired'
            ? `I learned the exact method for ${read.recipe.name} from ${read.definition.name}. No item was made.`
            : `I checked ${read.definition.name}; I already know the exact method for ${read.recipe.name}.`,
          actor,
          undefined,
          {
            recipeId: read.recipe.id,
            itemId: read.item.id,
            methodVersion: read.definition.recipeRecord!.method.version,
            methodDigest: read.definition.recipeRecord!.method.digest,
            recordRevision: read.item.revision!,
            placementRevision: read.item.placementRevision!,
            learned,
          },
          'private',
        );
        result = {
          ...outcome(
            true,
            learned,
            learned === 'acquired'
              ? `${read.recipe.name} learned. Gather its ingredients and choose Craft to make it.`
              : `${read.recipe.name} is already known. No knowledge or items were duplicated.`,
          ),
          recipeId: read.recipe.id,
        };
        break;
      }
      case 'teach': {
        const teaching = ordinaryRules.teaching;
        if (!canSpeak(actor)) return reject(teaching.noSpeech.code, teaching.noSpeech.message);
        const target = entityOwn(world.entities, command.targetId);
        const recipe = getOwn(world.recipes, command.recipeId);
        if (
          !target?.actor?.alive ||
          !hasMemory(target) ||
          target.actor.incapacitated ||
          !hearsEntity(world, target, actor)
        )
          return reject(teaching.notHeard.code, teaching.notHeard.message);
        if (!recipe || !world.knowledge[actor.id]?.some((record) => record.recipeId === recipe.id))
          return reject(teaching.notLearned.code, teaching.notLearned.message);
        if (learnRecipe(world, target.id, recipe.id, 'taught', command.id) === 'capacity')
          return reject(teaching.capacity.code, teaching.capacity.message);
        emit(
          world,
          events,
          teaching.event,
          subjectNarration(actor, [
            teaching.verb,
            person(target, actor.id === target.id ? 'reflexive' : 'object'),
            `${teaching.methodClause}${recipe.name}.`,
          ]),
          actor,
          target.id,
          { recipeId: recipe.id, targetReference: true },
        );
        result = outcome(true, teaching.completed.code, teaching.completed.message);
        break;
      }
      default:
        return reject('unsupported', 'This command is not supported.');
    }
  if (action) {
    const toolId =
      command.type === 'guard'
        ? command.itemId
        : command.type === 'strike' ||
            command.type === 'hunt' ||
            command.type === 'aim' ||
            command.type === 'shoot-once'
          ? command.weaponItemId
          : undefined;
    if (
      toolId &&
      'autoEquip' in command &&
      command.autoEquip &&
      !isEquipped(world, actor.id, toolId)
    ) {
      const conflicts = equipmentConflicts(world, actor.id, toolId);
      const equippedId = atomicObjects(world, (candidate) => {
        // The chosen physical action replaces current work in this same transaction. Pure
        // admission already checked real reservations on the selected/conflicting items.
        entityGet(candidate.entities, actor.id)!.actor!.action = null;
        return equipLot(candidate, actor.id, toolId, command.id);
      });
      if (command.type === 'guard') action.itemId = equippedId;
      else action.weaponItemId = equippedId;
      const description = equipmentEquipOutcome(
        world,
        equippedId,
        conflicts.map((i) => i.id),
      );
      result.message = description.message;
      emit(
        world,
        events,
        'equipped',
        subjectNarration(actor, description.narration),
        actor,
        undefined,
        {
          actionId: action.id,
          itemId: equippedId,
        },
      );
    }
    if (
      action.stage === 'working' &&
      action.type !== 'follow' &&
      action.type !== 'craft' &&
      !action.assemblyPhase &&
      !action.hearthWork &&
      !action.gateWork &&
      !action.boundaryImpact
    ) {
      const error = startWork(
        world,
        actor,
        action,
        events,
        options.constructionPermissions,
        options.campAssetPermissions,
      );
      if (error) return { world: original, events: [], outcome: error };
    }
    interruptStatusEffects(world, actor, events, 'new-action');
    if (component.action?.type === 'status-effect')
      return reject(ordinaryRules.cannotInterrupt.code, ordinaryRules.cannotInterrupt.message);
    // Scheduled-work previews stop after identical admission, before action-start events/receipts.
    // docs/architecture.md#bundled-world-and-item-custody
    // Craft previews must also prove exact tool holds and completion-record capacity
    // in this discarded draft, before any real material debit can be admitted.
    if (options.preview && action.type !== 'craft')
      return { world: original, events: [], outcome: result };
    if (component.action && component.action.id !== action.id) {
      releaseInvocationResources(world, component.action.id);
      endActivity(
        world,
        actor.id,
        component.action.id,
        outcome(
          false,
          ordinaryRules.cancelledReplaced.code,
          ordinaryRules.cancelledReplaced.message,
        ),
      );
    }
    component.action = action;
    if (command.cooperation)
      bindCooperationWork(world, actor.id, command.cooperation, action.id, command.id);
    if (action.boundaryImpact) reserveBoundaryImpact(world, actor.id, action);
    if (action.gateWork) claimGateWork(world, actor.id, action);
    if (action.assemblyPhase)
      reserveAssemblyPhase(world, actor.id, action.assemblyPhase, action.id);
    if (action.hearthWork) reserveHearthMaterials(world, actor.id, action);
    if (action.stage === 'approaching') releaseGroundedFlight(actor, true);
    selectOffense(world, actor, action, command);
    if (action.evasion) {
      component.evasionReadyAt = action.evasion.repeatAt;
      retainCombatRecovery(world, actor, 'evasion', component.evasionReadyAt);
    }
    if (action.ranged) {
      const problem = holdAim(world, actor, action);
      if (problem) return { world: original, events: [], outcome: problem };
    }
    if (
      (action.assemblyPhase ||
        action.hearthWork ||
        action.gateWork ||
        action.boundaryImpact ||
        action.type === 'craft') &&
      action.stage === 'working'
    ) {
      const error = startWork(
        world,
        actor,
        action,
        events,
        options.constructionPermissions,
        options.campAssetPermissions,
      );
      if (error) return { world: original, events: [], outcome: error };
    }
    if (options.preview) return { world: original, events: [], outcome: result };
    if (action.guard) actor.spatial.heading = action.guard.facing;
    if (action.type === 'coaching') registerFeedback(world, actor, action);
    result = { ...result, actionId: action.id };
    if (experience && action.stage === 'approaching')
      experience.view.children = [
        {
          name: ordinaryRules.approachName,
          facts: experience.view.facts.filter((fact) =>
            ordinaryRules.approachFacts.some((name) => name === fact.name),
          ),
        },
      ];
    component.planGeneration++;
    if (
      !action.nativeLocomotion &&
      !selectedRoutineMovement(
        world,
        actor.id,
        experience && activityRecordingContext(experience),
        'departure',
      )
    )
      emit(
        world,
        events,
        ordinaryRules.actionStartedEvent,
        action.gateWork || action.boundaryImpact
          ? subjectNarration(
              actor,
              action.stage === 'approaching' ? 'started moving.' : 'started working.',
            )
          : (action.type === 'move' ||
                action.type === 'assemble' ||
                action.type === 'operate-gate' ||
                action.type === 'impact-boundary' ||
                action.type === 'place-hearth') &&
              action.destination
            ? subjectNarration(
                actor,
                ordinaryRules.movementDeparture
                  .replaceAll('{x}', String(action.destination.x))
                  .replaceAll('{z}', String(action.destination.z)),
              )
            : action.type === 'tend-fire'
              ? subjectNarration(
                  actor,
                  `${fireCareStartText(action.fireOperation!, entityGet(world.entities, action.targetId!) ?? 'fire')}.`,
                )
              : action.type === 'feed'
                ? subjectNarration(actor, selectedFeedingTerms(world).started)
                : action.type === 'gather'
                  ? subjectNarration(actor, gatheringCopy.started)
                  : subjectNarration(
                      actor,
                      action.type === 'cook'
                        ? preparationCopy.started
                        : action.type === 'follow'
                          ? FOLLOW_OUTCOMES.started
                          : action.evasion
                            ? BASE_EVASION_TEXT.started
                            : action.type === 'craft'
                              ? craftStartedText(world, world.recipes[action.recipeId!]!.name)
                              : `started ${action.type === 'practice-shot' || action.type === 'coaching' ? `the activity “${nativeActivityView(world, command).name}”` : action.type}.`,
                    ),
        actor,
        action.targetId,
        { actionType: action.type },
      );
  }
  if (options.preview) return { world: original, events: [], outcome: result };
  if (
    result.ok &&
    component.action &&
    !options.nativeController &&
    component.action.id !== entityGet(original.entities, actor.id)?.actor?.action?.id
  )
    beginSemanticWork(world, actor.id, component.action.id);
  if (result.ok) endCeasefiresForChosenHarm(world, command, events);
  if (!action && experience) endActivity(world, actor.id, command.id, result);
  recordCooperationPlacement(world, command, result);
  if (!options.nativeController)
    orderedRecordSet(world.commandReceipts, command.id, { digest, outcome: result });
  reconcileConditions(world, actor, events);
  // A queued child is marked running by its plan owner after this command returns.
  // Direct changes and consent replies can reconcile now without mistaking that gap for departure.
  if (!action || !component.agency.plan?.steps.some((step) => step.id === command.id))
    reconcileOutings(world, events, { changedOnly: true });
  reconcileCompacts(world, events);
  reconcileOwnOffenseCommitments(world, actor);
  if (options.nativeMovement && result.ok)
    countDomainWork(inDraft ? 'nativeMovementDraftReuses' : 'nativeMovementIsolated');
  const committed = (inDraft ? finishInDraft : finishCommandTransition)(world, events, result);
  return finishConstructionPermissionBatch(committed, constructionBatch);
}

function startingActivityView(world: WorldState, command: Command, action?: Action) {
  const ordinaryRules = selectedOrdinaryActionRules(world);
  const view = nativeActivityView(world, command);
  if (action?.stage === 'approaching' && !action.evasion)
    view.children = [
      {
        name: ordinaryRules.approachName,
        facts: view.facts.filter((fact) =>
          ordinaryRules.approachFacts.some((name) => name === fact.name),
        ),
      },
    ];
  return view;
}
function failAction(world: WorldState, actor: Entity, events: WorldEvent[], reason: string): void {
  // Selected stock guards contain private supply/minimum facts. Witnesses can
  // observe the stop, while only the actor receives its detailed reason.
  // docs/worlds/base/camp-routines.md#plain-descriptions
  const privateReason =
    !!actor.actor!.action?.fireGuard ||
    !!actor.actor!.action?.gateWork ||
    !!actor.actor!.action?.boundaryImpact;
  if (actor.actor!.action?.gateWork) releaseGateWork(world, actor.id, actor.actor!.action);
  if (actor.actor!.action)
    finishPlanAction(
      world,
      actor.id,
      actor.actor!.action!.id,
      outcome(false, 'action-failed', reason),
    );
  if (actor.actor!.action) noteNativeForagingFailure(world, actor, actor.actor!.action.id);
  actor.actor!.action = null;
  if (privateReason) {
    emit(world, events, 'action-stopped', subjectNarration(actor, `stopped the action.`), actor);
    emit(
      world,
      events,
      'action-stopped-detail',
      subjectNarration(actor, `stopped: ${reason}`),
      actor,
      undefined,
      undefined,
      'private',
    );
  } else
    emit(
      world,
      events,
      selectedOrdinaryActionRules(world).actionStoppedEvent,
      subjectNarration(actor, `${selectedOrdinaryActionRules(world).actionStoppedPrefix}${reason}`),
      actor,
    );
}
function completeAction(
  world: WorldState,
  actor: Entity,
  action: Action,
  events: WorldEvent[],
  constructionBatch: NativeConstruction,
  playerInputs?: readonly AdmittedWorldInput[],
): void {
  const constructionPermissions = constructionBatch.permissions;
  const component = actor.actor!;
  let outputItemId: string | undefined;
  let completion: string | undefined;
  const outputs: ActivityOutput[] = [];
  const produce = (definitionId: string, quantity: number, port = definitionId): string => {
    const itemId = addItem(world, actor.id, definitionId, quantity);
    if (
      tracksMaterialOrigins(world.itemDefinitions[definitionId]!) &&
      action.materialOriginIds?.length
    )
      entityGet(world.entities, itemId)!.item!.materialOriginIds = [...action.materialOriginIds];
    if (
      tracksMaterialOrigins(world.itemDefinitions[definitionId]!) &&
      action.materialContributionIds?.length
    )
      entityGet(world.entities, itemId)!.item!.materialContributionIds = [
        ...action.materialContributionIds,
      ];
    outputs.push({ port, itemId, definitionId, quantity });
    return itemId;
  };
  switch (action.type) {
    case 'impact-boundary': {
      const recovery = boundaryImpactRecovery(world, action),
        result = completeBoundaryImpact(
          world,
          actor.id,
          action,
          constructionBatch.campAssets,
          events,
        );
      if (!result.ok) {
        failAction(world, actor, events, result.message);
        return;
      }
      if (recovery > 0) {
        actor.actor!.combatReadyAt = world.simTime + recovery;
        retainCombatRecovery(world, actor, 'combat', actor.actor!.combatReadyAt);
      }
      completion = result.message;
      break;
    }
    case 'place-hearth': {
      const completed = completeHearth(world, actor.id, action, constructionPermissions, events);
      if (!completed.outcome.ok) {
        failAction(world, actor, events, completed.outcome.message);
        return;
      }
      applyConstructionPermissionEffect(constructionBatch, completed.effect!);
      finishPlanAction(world, actor.id, action.id, completed.outcome);
      component.action = null;
      return;
    }
    case 'operate-gate': {
      const result = commitGateUse(world, actor.id, action, constructionBatch.campAssets, events);
      if (!result.ok) {
        failAction(world, actor, events, result.message);
        return;
      }
      finishPlanAction(world, actor.id, action.id, result);
      component.action = null;
      return;
    }
    case 'assemble': {
      const result = commitAssemblyPhase(
        world,
        actor.id,
        action.assemblyPhase!,
        action.id,
        constructionPermissions,
        events,
        constructionBatch.campAssets,
        constructionBatch.boundaryExits,
      );
      if (result.code === 'construction-exit-pending') {
        action.assemblyExitPending = 'commit';
        navigationMembershipChanged(world, actor.id);
        return;
      }
      if (!result.ok) {
        failAction(world, actor, events, result.message);
        return;
      }
      if (result.gatePublication)
        applyConstructionPermissionEffect(constructionBatch, {
          kind: 'gate-published',
          permissionId: action.constructionGrant!.id,
          permissionRevision: action.constructionGrant!.revision,
          actorId: actor.id,
          actionId: action.id,
          publication: result.gatePublication,
        });
      if (result.structuralPublications?.length)
        applyConstructionPermissionEffect(constructionBatch, {
          kind: 'structure-exposed',
          permissionId: action.constructionGrant!.id,
          permissionRevision: action.constructionGrant!.revision,
          actorId: actor.id,
          actionId: action.id,
          publications: result.structuralPublications,
        });
      if (result.assemblyChange) {
        const change = result.assemblyChange;
        recordAssemblyPermissionEffect(constructionBatch, {
          kind: change.created ? 'assembly-created' : 'assembly-retired',
          permissionId: change.permissionId,
          permissionRevision: change.permissionRevision,
          actorId: actor.id,
          actionId: action.id,
          assemblyId: change.id,
        });
      }
      completion = result.message;
      break;
    }
    case 'treat-scar': {
      const result = completeScarTreatment(world, actor, action.scarId!, action.targetId!, events);
      if (!result.ok) {
        failAction(world, actor, events, result.message);
        return;
      }
      completion = result.message;
      break;
    }
    case 'pickup': {
      const target = entityGet(world.entities, action.targetId ?? '');
      if (!target || !visible(world, actor, target) || !actionInReach(world, actor, action)) {
        failAction(world, actor, events, 'the pile is no longer visible or within reach.');
        return;
      }
      const moved = pickUpItems(world, actor, target.id, action.itemId, events, action.quantity);
      if (typeof moved === 'string') {
        failAction(world, actor, events, moved);
        return;
      }
      // One selected stack is a typed output a later step may bind (equip, eat, drop).
      if (moved.length === 1) {
        const [lot] = moved;
        outputItemId = lot!.itemId;
        outputs.push({ port: lot!.definitionId, ...lot! });
      }
      break;
    }
    case 'move':
      if (!action.destination || !actionInReach(world, actor, action)) {
        failAction(
          world,
          actor,
          events,
          selectedOrdinaryActionRules(world).movementDestinationNotReached,
        );
        return;
      }
      const movementRecord = occurrenceFor(world, actor.id, action.id);
      const receivedOutcome = movementRecord && {
        ...activityRecordingContext(movementRecord),
        status: 'completed' as const,
        outcome: { ok: true, code: 'completed' },
      };
      if (
        !action.nativeLocomotion &&
        !selectedRoutineMovement(world, actor.id, receivedOutcome, 'arrival')
      )
        emit(
          world,
          events,
          selectedOrdinaryActionRules(world).movementArrivalEvent,
          subjectNarration(
            actor,
            selectedOrdinaryActionRules(world)
              .movementArrival.replace('{x}', String(worldPosition(actor).x))
              .replace('{z}', String(worldPosition(actor).z)),
          ),
          actor,
        );
      completion = selectedOrdinaryActionRules(world).movementCompleted.message;
      break;
    case 'replenish':
      emit(
        world,
        events,
        'replenished',
        subjectNarration(actor, `finished replenishing.`),
        actor,
        action.targetId,
        {
          attributeId: action.attributeId!,
          definitionVersion: action.definitionVersion!,
          transferred: action.transferred ?? 0,
        },
      );
      break;
    case 'gather': {
      const target = entityGet(world.entities, action.targetId ?? '');
      if (!target?.resource || target.resource.quantity <= 0) {
        failAction(world, actor, events, gatheringCopy.depleted);
        return;
      }
      // Direct tool targeting binds one equipped lot; ordinary gathering uses carried tools.
      // Neither path multiplies finite supply.
      // docs/architecture.md#shared-invention-workflow
      const toolYield = gatheringYield(
        world,
        (action.gathering!.mode === 'bare-hands'
          ? []
          : action.itemId
            ? [itemFor(world, action.itemId)!]
            : inventoryFor(world, actor.id)
        ).map((item) => world.itemDefinitions[item.definitionId]),
        target.resource.definitionId,
      );
      const source = {
        kind: 'gathering',
        entityId: target.id,
        definition: itemDefinitionPin(world.itemDefinitions[target.resource.definitionId]!),
      } as const;
      if (
        action.materialPermission ||
        tracksMaterialOrigins(world.itemDefinitions[target.resource.definitionId]!)
      ) {
        const permission = currentGatherMaterialPermission(
          constructionBatch,
          actor.id,
          target.id,
          source.definition,
          action.materialPermission,
        );
        if (permission) {
          failAction(world, actor, events, permission.message);
          return;
        }
      }
      const quantity = Math.min(availableResource(world, source) ?? 0, toolYield);
      if (
        quantity <= 0 ||
        applyResourceGroup(
          world,
          {
            invocationId: action.id,
            fulfillment: 'all-or-nothing',
            operations: [
              {
                source,
                sourceRevision: target.resource.revision ?? 0,
                amount: quantity,
              },
            ],
          },
          events,
        ).status !== 'applied'
      ) {
        failAction(world, actor, events, gatheringCopy.unavailable);
        return;
      }
      outputItemId = produce(target.resource.definitionId, quantity);
      emit(
        world,
        events,
        gatheringCopy.gatheredEvent,
        subjectNarration(
          actor,
          gatheringCopy.gathered
            .replace('{quantity}', String(quantity))
            .replace('{material}', () =>
              world.itemDefinitions[target.resource!.definitionId]!.name.toLowerCase(),
            ),
        ),
        actor,
        target.id,
        { definitionId: target.resource.definitionId, quantity },
      );
      break;
    }
    case 'craft': {
      const recipe = world.recipes[action.recipeId!];
      if (!recipe) {
        failAction(world, actor, events, 'the pinned recipe is missing.');
        return;
      }
      try {
        validateInstalledRecipe(world, recipe);
        if (!action.recipePin || !sameDefinitionPin(action.recipePin, recipeMechanicalPin(recipe)))
          throw new Error('The manufacturing technique changed during work.');
        const toolProblem = manufactureToolProblem(world, actor.id, action, recipe);
        if (toolProblem) throw new Error(toolProblem);
      } catch {
        failAction(
          world,
          actor,
          events,
          'the technique has changed or missing material prerequisites.',
        );
        return;
      }
      const recordProblem = productionRecordProblem(world, actor, action);
      if (recordProblem) {
        failAction(world, actor, events, recordProblem.message);
        return;
      }
      for (const output of manufactureOutputLots(world, recipe))
        produce(output.definitionId, output.quantity, output.port);
      if (outputs.length === 1) outputItemId = outputs[0]!.itemId;
      completion = `${recipe.name} completed.`;
      emit(
        world,
        events,
        'crafted',
        subjectNarration(
          actor,
          `made ${recipe.outputs.map((output) => `${output.quantity} ${world.itemDefinitions[output.definition.id]!.name}`).join(', ')}.`,
        ),
        actor,
        undefined,
        { recipeId: recipe.id },
      );
      break;
    }
    case 'strike': {
      if (action.strikePhase === 'recovery') break; // Impact already committed; recovery completes the attempt.
      const definition = strikeDefinition(action.definitionId, world, action.weaponItemId);
      const target = entityGet(world.entities, action.targetId ?? '');
      // Admission is not a hit: recheck the pinned definition and live physical target.
      // docs/targeted-actions.md#targeted-strikes
      if (
        !definition ||
        definition.version !== action.definitionVersion ||
        !target?.actor?.alive ||
        !!attackPermissionProblem(world, actor, target, action) ||
        target.id === actor.id ||
        !canReachEntity(world, actor, target, definition.range)
      ) {
        failAction(
          world,
          actor,
          events,
          'the strike target or definition is no longer valid/in range.',
        );
        return;
      }
      const review = attackReviewProblem(world, actor, target, action);
      if (review) {
        failAction(world, actor, events, review.message);
        return;
      }
      const contact = commitContactImpact(
        world,
        actor,
        target,
        definition.damage * scarFactor(world, actor, 'outgoingInjuryFactor'),
        action.id,
        events,
      );
      const damage = contact.damage;
      if (target.animal && target.actor.alive) {
        if (target.threat) noteTerritorialInjury(world, target, actor, damage, events);
      }
      emit(
        world,
        events,
        'struck',
        subjectNarration(actor, [
          `${definition.pastTense} `,
          person(target, actor.id === target.id ? 'reflexive' : 'object'),
          '. The contact blow connected.',
        ]),
        actor,
        target.id,
        {
          definitionId: definition.id,
          damage,
          contactInjury: true,
          ...bodyPolicy(world)?.combat?.impactAttention,
          preventedInjury: contact.preventedInjury,
          rawInjury: contact.rawInjury,
          healthBefore: contact.healthBefore,
          healthAfter: contact.healthAfter,
          actionId: action.id,
          targetReference: true,
        },
      );
      break;
    }
    case 'coaching':
      completeFeedback(world, actor, action, events);
      return;
    case 'practice-shot':
    case 'aim':
    case 'shoot-once':
    case 'hunt': {
      const released = releaseShot(world, actor, action, events);
      if (!released.ok) {
        failAction(world, actor, events, released.message);
        return;
      }
      completion = released.message;
      break;
    }
    case 'feed': {
      const problem = completeNativeFeeding(world, actor, action, events, constructionBatch.nativeValueHolds);
      if (problem) {
        failAction(world, actor, events, problem);
        return;
      }
      completion = selectedFeedingTerms(world).completed;
      break;
    }
    case 'harvest': {
      const target = entityGet(world.entities, action.targetId ?? '');
      if (
        !target?.remains ||
        target.remains.phase !== 'fresh' ||
        target.remains.harvested ||
        !target.remains.yields.length ||
        !canCut(world, actor.id)
      ) {
        failAction(
          world,
          actor,
          events,
          'the remains were already harvested or the cutting tool is missing.',
        );
        return;
      }
      for (const yieldItem of target.remains.yields)
        produce(yieldItem.definitionId, yieldItem.quantity);
      target.remains.harvested = true;
      emit(
        world,
        events,
        'harvested',
        subjectNarration(actor, `harvested meat and bone from the remains.`),
        actor,
        target.id,
      );
      break;
    }
    case 'cook': {
      const definition =
        action.foodPreparation && preparationForBinding(world, action.foodPreparation);
      if (!definition || !entityGet(world.entities, action.heatId ?? '')?.heat?.lit) {
        failAction(
          world,
          actor,
          events,
          definition
            ? 'the fire went out before cooking finished.'
            : 'the selected preparation changed before cooking finished.',
        );
        return;
      }
      const recordProblem = productionRecordProblem(world, actor, action);
      if (recordProblem) {
        failAction(world, actor, events, recordProblem.message);
        return;
      }
      for (const output of definition.outputs) produce(output.definitionId, output.quantity);
      if (outputs.length === 1) outputItemId = outputs[0]!.itemId;
      completion = `${definition.name}${preparationCopy.completedSuffix}`;
      emit(
        world,
        events,
        'cooked',
        subjectNarration(actor, definition.completedText),
        actor,
        action.heatId,
        {
          actionId: action.id,
          preparationId: definition.id,
          quantity: outputs.reduce((sum, output) => sum + output.quantity, 0),
        },
      );
      break;
    }
    case 'fish': {
      const target = entityGet(world.entities, action.targetId ?? '');
      const definition = castDefinition(world, target);
      const problem =
        castBindingProblem(world, actor, target, action.itemId!, action.fishing) ??
        (target && castGeometryProblem(world, actor, target, true));
      if (problem || !definition || !target?.resource || target.resource.quantity <= 0) {
        failAction(
          world,
          actor,
          events,
          problem ?? definition?.exhaustedText ?? 'the source is no longer available.',
        );
        return;
      }
      const source = {
        kind: 'gathering',
        entityId: target.id,
        definition: action.fishing!.output,
      } as const;
      if ((availableResource(world, source) ?? 0) < 1) {
        failAction(world, actor, events, definition.exhaustedText);
        return;
      }
      const caught = nextRandom(world) < definition.chance;
      if (caught) {
        const result = applyResourceGroup(
          world,
          {
            invocationId: action.id,
            fulfillment: 'all-or-nothing',
            operations: [{ source, sourceRevision: target.resource.revision ?? 0, amount: 1 }],
          },
          events,
        );
        if (result.status !== 'applied')
          throw new Error('A lawful finite cast lost its synchronous stock commit.');
        outputItemId = produce(target.resource.definitionId, 1);
      }
      completion = caught ? definition.caughtText : definition.emptyText;
      emit(world, events, 'cast-completed', subjectNarration(actor, completion), actor, target.id, {
        actionId: action.id,
        caught,
        quantity: caught ? 1 : 0,
        definitionId: target.resource.definitionId,
      });
      finishPlanAction(world, actor.id, action.id, {
        ...outcome(true, caught ? 'caught' : 'empty', completion),
        ...(outputItemId ? { itemId: outputItemId } : {}),
        outputs,
      });
      component.action = null;
      return;
    }
    case 'tend-fire': {
      const done = completeFireCare(
        world,
        actor,
        entityGet(world.entities, action.targetId ?? ''),
        action.fireOperation!,
        action.id,
        events,
        action.itemId,
        action.fireGuard,
      );
      if (!done.ok) {
        failAction(world, actor, events, done.message);
        return;
      }
      finishPlanAction(world, actor.id, action.id, done);
      component.action = null;
      return;
    }
  }
  // Snapshot origins before later work in this unpublished interval can consume
  // the output. These private facts grant no rights or additional personal memory.
  if (action.type === 'gather' || action.type === 'craft') {
    const materialOutputs = outputs.flatMap((output) => {
      const lot = entityGet(world.entities, output.itemId)?.item;
      if (!lot?.materialOriginIds?.length) return [];
      chargeWork({
        candidates: lot.materialOriginIds.length,
        outputBytes: 256 + (output.port.length + lot.definitionPin.id.length) * 3,
      });
      for (const origin of lot.materialOriginIds)
        chargeWork({ outputBytes: origin.length * 3 + 4 });
      return [
        {
          port: output.port,
          itemId: output.itemId,
          definition: { ...lot.definitionPin },
          quantity: output.quantity,
          originIds: [...lot.materialOriginIds],
        },
      ];
    });
    if (materialOutputs.length)
      recordMaterialAcquisition(constructionBatch, {
        actionId: action.id,
        actorId: actor.id,
        physicalLife: actor.actor!.physicalLife ?? 0,
        at: world.simTime,
        operation: action.type,
        ...(action.type === 'gather' ? { sourceId: action.targetId! } : {}),
        outputs: materialOutputs,
      });
  }
  finishPlanAction(world, actor.id, action.id, {
    ...outcome(
      true,
      action.strikeOutcome ?? 'completed',
      action.strikeOutcome
        ? `The ${['hunt', 'practice-shot'].includes(action.type) ? 'shot' : 'strike'} ${action.strikeOutcome === 'hit' ? 'hit' : 'missed'}; this one attempt has ended.`
        : (completion ?? `${action.type} completed.`),
    ),
    ...(outputItemId ? { itemId: outputItemId } : {}),
    ...(outputs.length ? { outputs } : {}),
  });
  component.action = null;
}

/** Resolve supported motion in the same order as the native placement pass.
 * A shortened collision interval is forecast again: an earlier mover's endpoint
 * at the shorter time can change where its follower is stopped. */
function intervalMovementTracks(
  world: WorldState,
  seconds: number,
  steering: ReturnType<typeof preparePlayerSteering>,
  steeringSeconds: number,
  actionIds: readonly string[],
): Map<string, import('./flight.js').MotionTrack[]> {
  if (
    !steering.size &&
    !actionIds.some((id) => actionHasMotion(entityGet(world.entities, id)?.actor?.action))
  )
    return new Map();
  return orderedMovementTracks(world, seconds, (shadow, move) => {
    for (const [id, prepared] of steering) {
      const actor = entityGet(shadow.entities, id);
      if (actor && canSteer(shadow, actor))
        move(id, prepared.path, prepared.distance * (seconds / steeringSeconds), true);
    }
    for (const id of actionIds) {
      if (steering.has(id)) continue;
      const actor = entityGet(shadow.entities, id),
        action = actor?.actor?.action;
      if (actor) move(id, [], 0, false);
      if (
        !actor?.actor?.alive ||
        actor.actor.incapacitated ||
        !action ||
        !actionHasMotion(action) ||
        capabilityBlocked(world, entityGet(world.entities, id), 'locomotion')
      )
        continue;
      if (action.evasion) {
        // Chosen evasion has its own saved speed and occupied-body path. Ordinary
        // approach reach/replanning does not describe this committed short motion.
        move(
          id,
          action.path,
          action.evasion.speed * Math.min(seconds, action.remainingSeconds),
          true,
        );
      } else if (action.strikeMotion) {
        const target = entityGet(shadow.entities, action.targetId ?? '');
        if (!action.navigation && target?.actor?.alive && seesEntity(shadow, actor, target))
          move(
            id,
            action.path,
            nativeMovementSpeed(shadow, actor) * Math.min(seconds, action.remainingSeconds),
            true,
          );
      } else if (action.type === 'follow') {
        const wasApproaching = action.stage === 'approaching';
        if (action.follow?.until !== undefined && world.simTime + seconds >= action.follow.until)
          continue;
        if (
          !updateFollowPath(shadow, actor, action) &&
          wasApproaching &&
          action.stage === 'approaching' &&
          !action.navigation
        )
          move(id, action.path, nativeMovementSpeed(shadow, actor) * seconds, false);
      } else if (
        action.stage === 'approaching' &&
        !action.navigation &&
        !actionInReach(shadow, actor, action)
      ) {
        const last = action.path.at(-1),
          target = actionTarget(shadow, action);
        const useful =
          last &&
          (approachesChosenDestination(action)
            ? last.surfaceId === action.destination!.surfaceId &&
              distance(last, action.destination!) <=
                (action.type === 'fish' ? actionReach(shadow, action) : MOVEMENT.arrivalTolerance)
            : action.ranged
              ? actionInReach(shadow, actor, action, last)
              : target && canReachEntity(shadow, actor, target, actionReach(shadow, action), last));
        if (
          !useful &&
          ((action.replans ?? 0) >= MOVEMENT.maxReplans ||
            approach(shadow, actor, action) ||
            action.navigation)
        )
          continue;
        move(
          id,
          action.path,
          nativeMovementSpeed(shadow, actor) * seconds,
          !!action.nativeLocomotion || (actor.actor.controller === 'native' && !!actor.animal),
        );
      }
    }
  });
}
function advanceStrikeMotion(
  world: WorldState,
  actor: Entity,
  seconds: number,
  events: WorldEvent[],
): void {
  const action = actor.actor?.action,
    motion = action?.strikeMotion;
  if (!action || !motion) return;
  const target = entityGet(world.entities, action.targetId ?? '');
  if (
    !target?.actor?.alive ||
    (target.actor.physicalLife ?? 0) !== action.targetLife ||
    !seesEntity(world, actor, target) ||
    capabilityBlocked(world, actor, 'locomotion')
  ) {
    failAction(world, actor, events, 'the perceived target or movement is no longer available.');
    return;
  }
  if (seconds === 0) {
    const point = supportedPosition(target);
    if (!point) {
      failAction(world, actor, events, 'the target has no supported contact position.');
      return;
    }
    motion.observed = { point: { ...point }, at: world.simTime };
    if (actionInReach(world, actor, action)) {
      action.path = [];
      delete action.navigation;
      return;
    }
    const last = action.path.at(-1);
    if (
      last &&
      movingStrikeInReach(world, actor, target, actionReach(world, action), last) &&
      moveAlongPath(world, actor, action.path, 0, true)
    )
      return;
    const route = approachPath(world, actor, action);
    if (!route || (route.status !== 'reached' && route.status !== 'pending')) {
      action.path = [];
      delete action.navigation;
      return;
    }
    action.path = route.path;
    navigationMembershipChanged(world, actor.id);
    action.navigation = route.status === 'pending' ? { request: route.request } : undefined;
  } else if (
    !action.navigation &&
    !moveAlongPath(
      world,
      actor,
      action.path,
      nativeMovementSpeed(world, actor) * Math.min(seconds, action.remainingSeconds),
      true,
    )
  )
    action.path = [];
}
/** Accepted input is saved, but only the host's current finite window can arm it. */
function admitPendingRelease(
  world: WorldState,
  actor: Entity,
  action: Action,
  inputs?: readonly AdmittedWorldInput[],
): boolean {
  const execution = action.attackExecution,
    pending = execution?.pendingRelease;
  if (!pending) return false;
  const permission = inputs?.find((input) => input.actorId === actor.id)?.release;
  if (
    !permission ||
    permission.actionId !== action.id ||
    permission.endsAt <= permission.startsAt ||
    world.simTime < permission.startsAt ||
    world.simTime > permission.endsAt
  )
    return false;
  execution.input = pending.input;
  action.lethalPermission = pending.lethalPermission;
  action.requiresLethalReview = pending.requiresLethalReview ?? action.requiresLethalReview;
  if (action.ranged) {
    action.ranged = retargetAim(action.ranged, pending);
    action.ranged.manual = false;
  }
  delete execution.pendingRelease;
  execution.ready = false;
  return true;
}
function advanceAction(
  world: WorldState,
  actor: Entity,
  seconds: number,
  events: WorldEvent[],
  constructionBatch: NativeConstruction,
  playerInputs?: readonly AdmittedWorldInput[],
): void {
  const constructionPermissions = constructionBatch.permissions;
  const action = actor.actor!.action;
  if (!action) return;
  if (action.assemblyExitPending) {
    const check = pendingBoundaryExitPreparation(
      world,
      actor.id,
      constructionBatch.permissions,
      constructionBatch.campAssets,
      constructionBatch.boundaryExits,
    );
    if (check?.outcome.code === 'construction-exit-pending') return;
    if (check && !check.outcome.ok) {
      failAction(world, actor, events, check.outcome.message);
      return;
    }
    delete action.assemblyExitPending;
  }

  countDomainWork('nativeActionCalls');
  if (!nativeCommandSupported(world, action.type)) {
    failAction(world, actor, events, 'this world no longer supports the action.');
    return;
  }
  if (action.combatHelpId) {
    const problem = combatHelpProblem(
      world,
      actor.id,
      action.combatHelpId,
      ['strike', 'aim', 'shoot-once', 'hunt', 'follow'].includes(action.type)
        ? action.targetId
        : undefined,
    );
    if (problem) {
      failAction(world, actor, events, problem.message);
      return;
    }
  }
  if (action.ranged) {
    const problem = aimProblem(world, actor, action);
    if (problem) {
      failAction(world, actor, events, problem.message);
      return;
    }
    if (
      action.ranged.ready &&
      action.ranged.manual &&
      !admitPendingRelease(world, actor, action, playerInputs)
    )
      return;
  }
  if (action.evasion) {
    const e = action.evasion;
    if (
      e.sourceLife !== (actor.actor!.physicalLife ?? 0) ||
      capabilityBlocked(world, actor, 'locomotion') ||
      capabilityBlocked(world, actor, 'actions')
    ) {
      failAction(world, actor, events, BASE_EVASION_TEXT.interrupted);
      return;
    }
    if (!moveAlongPath(world, actor, action.path, e.speed * seconds, true)) {
      failAction(world, actor, events, BASE_EVASION_TEXT.obstructed);
      return;
    }
    action.remainingSeconds = Math.max(0, e.endsAt - world.simTime);
    if (action.remainingSeconds <= TIME_EPSILON) {
      emit(
        world,
        events,
        'evasion-ended',
        subjectNarration(actor, BASE_EVASION_TEXT.finished),
        actor,
        undefined,
        { actionId: action.id, semanticTrigger: true },
      );
      finishPlanAction(
        world,
        actor.id,
        action.id,
        outcome(true, 'completed', BASE_EVASION_TEXT.completed),
      );
      actor.actor!.action = null;
    }
    return;
  }
  if (action.type === 'guard') {
    const profile = currentGuardProfile(world, actor);
    if (!profile || capabilityBlocked(world, actor, 'actions')) {
      failAction(world, actor, events, BASE_GUARD_TEXT.interrupted);
      return;
    }
    const guard = action.guard!;
    if (guard.phase !== 'recovery' && world.simTime >= guard.expiresAt)
      recoverGuard(world, actor, guard.expiresAt);
    else if (guard.phase === 'preparing' && world.simTime >= guard.readyAt) guard.phase = 'ready';
    const deadline =
      guard.phase === 'preparing'
        ? guard.readyAt
        : guard.phase === 'ready'
          ? guard.expiresAt
          : guard.recoveryUntil!;
    action.remainingSeconds = Math.max(0, deadline - world.simTime);
    action.totalSeconds =
      guard.phase === 'preparing'
        ? profile.preparationSeconds
        : guard.phase === 'ready'
          ? profile.readySeconds
          : profile.recoverySeconds;
    if (guard.phase === 'recovery' && action.remainingSeconds === 0)
      completeAction(world, actor, action, events, constructionBatch);
    return;
  }
  if (action.strikePhase === 'recovery') {
    action.remainingSeconds = Math.max(
      0,
      (actor.actor!.combatReadyAt ?? world.simTime) - world.simTime,
    );
    if (action.remainingSeconds === 0)
      completeAction(world, actor, action, events, constructionBatch);
    return;
  }
  if (
    action.type !== 'follow' &&
    !action.ranged &&
    action.targetLife !== undefined &&
    (entityGet(world.entities, action.targetId ?? '')?.actor?.physicalLife ?? 0) !==
      action.targetLife
  ) {
    failAction(world, actor, events, 'the targeted physical life has ended.');
    return;
  }
  if (action.type === 'strike') {
    const permission = attackPermissionProblem(
      world,
      actor,
      entityGet(world.entities, action.targetId ?? ''),
      action,
    );
    if (permission) {
      failAction(world, actor, events, permission.message);
      return;
    }
  }
  // Follow judges its target only through perception and its loss policy; an unseen
  // target's participation must not leak through a different stop reason.
  if (
    action.targetId &&
    action.type !== 'follow' &&
    !action.ranged &&
    !activelyParticipates(entityGet(world.entities, action.targetId))
  ) {
    failAction(world, actor, events, 'the target is no longer participating.');
    return;
  }
  // A changed body/policy must cancel pending pickup, not strand work or grant a transfer.
  // docs/worlds/base/items.md#pickup-and-drop
  if (
    action.type === 'pickup' &&
    (!canHandleItems(world, actor) ||
      !supportedPosition(actor) ||
      capabilityBlocked(world, actor, 'actions') ||
      (action.stage === 'approaching' && capabilityBlocked(world, actor, 'locomotion')))
  ) {
    failAction(world, actor, events, 'item handling or required movement is no longer available.');
    return;
  }
  if (
    action.type === 'strike' &&
    (strikeDefinition(action.definitionId, world, action.weaponItemId)?.version !==
      action.definitionVersion ||
      !supportsStrike(
        actor,
        strikeDefinition(action.definitionId, world, action.weaponItemId)!,
        world,
      ))
  ) {
    failAction(world, actor, events, 'the strike definition is unavailable or changed.');
    return;
  }
  if (
    action.type === 'strike' &&
    ((action.weaponItemId &&
      (!equippedItem(world, actor.id, 'melee', action.weaponItemId) ||
        !accessiblePossession(world, actor.id, action.weaponItemId))) ||
      capabilityBlocked(world, actor, 'actions') ||
      !entityGet(world.entities, action.targetId!)?.actor?.alive ||
      !visible(world, actor, entityGet(world.entities, action.targetId!)!))
  ) {
    failAction(world, actor, events, selectedOrdinaryActionRules(world).naturalContact.unavailable);
    return;
  }
  if (action.type === 'feed' && action.stage === 'working') {
    const problem = nativeFeedingProblem(world, actor, action);
    if (problem) {
      failAction(world, actor, events, problem);
      return;
    }
  }
  if (action.type === 'gather') {
    const problem = gatheringBindingProblem(world, actor, action);
    if (problem) {
      failAction(world, actor, events, problem);
      return;
    }
  }
  if (action.type === 'follow') {
    if (action.follow?.until !== undefined && world.simTime >= action.follow.until) {
      finishPlanAction(
        world,
        actor.id,
        action.id,
        outcome(true, FOLLOW_OUTCOMES.limit.code, FOLLOW_OUTCOMES.limit.message),
      );
      actor.actor!.action = null;
      return;
    }
    if (
      capabilityBlocked(world, actor, 'actions') ||
      capabilityBlocked(world, actor, 'locomotion')
    ) {
      failAction(world, actor, events, FOLLOW_OUTCOMES.restricted);
      return;
    }
    const wasApproaching = action.stage === 'approaching';
    const error = updateFollowPath(world, actor, action);
    if (error) {
      failAction(world, actor, events, error);
      return;
    }
    if (
      wasApproaching &&
      action.stage === 'approaching' &&
      !action.navigation &&
      !moveAlongPath(world, actor, action.path, nativeMovementSpeed(world, actor) * seconds)
    )
      failAction(world, actor, events, FOLLOW_OUTCOMES.blocked);
    if (actor.actor!.action && action.follow?.complete) {
      const target = entityGet(world.entities, action.targetId!);
      if (
        target &&
        !followUnavailable(world, actor, action) &&
        canReachEntity(world, actor, target, action.follow.distance)
      ) {
        finishPlanAction(
          world,
          actor.id,
          action.id,
          outcome(
            true,
            FOLLOW_OUTCOMES.arrived.code,
            FOLLOW_OUTCOMES.arrived.message.replace('{distance}', String(action.follow.distance)),
          ),
        );
        actor.actor!.action = null;
      }
    }
    return; // Ordinary relational following continues to hold; finite proximity ends.
  }
  if (action.stage === 'approaching') {
    if (action.navigation?.failure) {
      failAction(world, actor, events, action.navigation.failure);
      return;
    }
    if (action.navigation) {
      const requested = action.navigation.request;
      const profile = bodyProfile(actor);
      if (
        requested.geometryRevision === spatialMap(world).spatial.revision &&
        requested.body.radius === profile.radius &&
        requested.body.height === profile.height &&
        requested.body.maxSlope === profile.maxSlope &&
        requested.from.surfaceId === worldSupport(actor) &&
        distance(requested.from, worldPosition(actor)) < 1e-7
      )
        return;
      delete action.navigation;
    }
    const destination = targetPosition(world, action);
    if (!destination) {
      failAction(
        world,
        actor,
        events,
        selectedOrdinaryActionRules(world).movementMissingDestination,
      );
      return;
    }
    if (
      ['hunt', 'strike'].includes(action.type) &&
      !entityGet(world.entities, action.targetId ?? '')?.actor?.alive
    ) {
      failAction(world, actor, events, 'the target is no longer alive.');
      return;
    }
    if (seconds === 0 && !moveAlongPath(world, actor, action.path, 0)) action.path = [];
    if (!actionInReach(world, actor, action)) {
      const last = action.path.at(-1);
      const endpointUseful =
        last &&
        (approachesChosenDestination(action)
          ? last.surfaceId === action.destination!.surfaceId &&
            distance(last, action.destination!) <=
              (action.type === 'fish' ? actionReach(world, action) : MOVEMENT.arrivalTolerance)
          : action.ranged
            ? actionInReach(world, actor, action, last)
            : canReachEntity(
                world,
                actor,
                actionTarget(world, action)!,
                actionReach(world, action),
                last,
              ));
      if (!endpointUseful) {
        if ((action.replans ?? 0) >= MOVEMENT.maxReplans) {
          failAction(
            world,
            actor,
            events,
            selectedOrdinaryActionRules(world).movementChangingRoute,
          );
          return;
        }
        action.replans = (action.replans ?? 0) + 1;
        const error = approach(world, actor, action);
        if (error) {
          failAction(world, actor, events, error.message);
          return;
        }
        if (action.navigation) return;
      }
      if (
        !moveAlongPath(
          world,
          actor,
          action.path,
          nativeMovementSpeed(world, actor) * seconds,
          !!action.nativeLocomotion || (actor.actor!.controller === 'native' && !!actor.animal),
        )
      ) {
        action.path = [];
        if ((action.replans ?? 0) >= MOVEMENT.maxReplans)
          failAction(world, actor, events, selectedOrdinaryActionRules(world).movementBlockedRoute);
      }
      return;
    }
    if (action.type === 'move') {
      completeAction(world, actor, action, events, constructionBatch);
      return;
    }
    const error = startWork(
      world,
      actor,
      action,
      events,
      constructionPermissions,
      constructionBatch.campAssets,
    );
    if (error) {
      // This supported observation skip ends the admitted fuel attempt without
      // spending. Other failures still stop the selected activity.
      if (action.fireGuard?.onlyWhenLow && error.code === 'no-longer-needed') {
        finishPlanAction(world, actor.id, action.id, { ...error, ok: true, spent: 0 });
        actor.actor!.action = null;
        return;
      }
      failAction(world, actor, events, error.message);
      return;
    }
    // A moving target may enter reach during this phase. Work begins at that
    // endpoint, never retroactively over the preceding approach interval.
    seconds = 0;
  }
  if (
    ['gather', 'harvest', 'cook', 'fish', 'pickup', 'tend-fire', 'treat-scar'].includes(
      action.type,
    ) &&
    !actionInReach(world, actor, action)
  ) {
    failAction(
      world,
      actor,
      events,
      action.type === 'pickup' && !entityGet(world.entities, action.targetId ?? '')
        ? 'the pile is no longer available.'
        : action.type === 'cook'
          ? preparationCopy.outOfReach
          : 'the target moved out of reach.',
    );
    return;
  }
  if (action.boundaryImpact) {
    const problem = boundaryImpactProblem(
      world,
      actor.id,
      action,
      constructionBatch.campAssets,
      action.stage === 'working',
    );
    if (problem) {
      failAction(world, actor, events, problem.message);
      return;
    }
  }
  if (action.gateWork) {
    const problem = gateWorkProblem(world, actor.id, action, constructionBatch.campAssets);
    if (problem) {
      failAction(world, actor, events, problem.message);
      return;
    }
  }
  if (action.assemblyPhase) {
    const grant = constructionPermissions.find((p) => p.id === action.constructionGrant?.id);
    if (!grant || grant.revoked || grant.revision !== action.constructionGrant?.revision) {
      failAction(world, actor, events, 'construction permission changed. Completed parts remain.');
      return;
    }
    const checked = evaluateAssemblyPhase(
      world,
      actor.id,
      action.assemblyPhase,
      constructionPermissions,
      action.id,
    );
    if (!checked.ok || !actionInReach(world, actor, action)) {
      failAction(
        world,
        actor,
        events,
        checked.ok ? 'the working corner is no longer within reach.' : checked.message,
      );
      return;
    }
  }
  if (
    action.type === 'cook' &&
    (!action.foodPreparation ||
      !preparationForBinding(world, action.foodPreparation) ||
      !entityGet(world.entities, action.heatId ?? '')?.heat?.lit)
  ) {
    failAction(world, actor, events, preparationCopy.interrupted);
    return;
  }
  if (action.type === 'replenish') {
    const definition = attributeDefinition(world, action.attributeId ?? '');
    const target = entityGet(world.entities, action.targetId ?? '');
    const value = definition && readAttribute(world, actor, definition);
    if (
      !definition?.reservoir ||
      definition.version !== action.definitionVersion ||
      !action.resourceDefinition ||
      !sameDefinitionPin(definitionPin(definition), action.resourceDefinition) ||
      definition.schema.kind !== 'number' ||
      typeof value !== 'number' ||
      !target?.replenisher ||
      target.replenisher.attributeId !== definition.id ||
      distance(worldPosition(actor), worldPosition(target)) > SIMULATION_RULES.interactionRadius ||
      target.replenisher.remaining <= 0 ||
      !hasLineOfEffect(world, actor, target)
    ) {
      failAction(
        world,
        actor,
        events,
        'the replenishment binding or supply is no longer available.',
      );
      return;
    }
    const pin = definitionPin(definition);
    const source = { kind: 'replenisher', entityId: target.id, definition: pin } as const;
    const destination = { kind: 'attribute', entityId: actor.id, definition: pin } as const;
    const stock = readResource(world, source)!;
    const recipient = readResource(world, destination)!;
    if (value >= definition.schema.max) {
      action.remainingSeconds = 0;
      completeAction(world, actor, action, events, constructionBatch);
      return;
    }
    // The pre-step action pass advances no time. Resource transfers require a
    // positive amount; attempting one here would incorrectly stop valid work.
    if (seconds === 0) return;
    const transfer = applyResourceGroup(
      world,
      {
        invocationId: action.id,
        fulfillment: 'bounded-partial',
        operations: [
          {
            source,
            sourceRevision: stock.revision,
            destination,
            destinationRevision: recipient.revision,
            amount:
              definition.reservoir.replenishPerSecond * Math.min(seconds, action.remainingSeconds),
          },
        ],
      },
      events,
      'silent',
    );
    if (transfer.status !== 'applied') {
      failAction(world, actor, events, 'the replenishment supply is no longer available.');
      return;
    }
    const amount = transfer.amounts[0]!;
    action.transferred = (action.transferred ?? 0) + amount;
    if (value + amount === definition.schema.max || target.replenisher.remaining === 0)
      action.remainingSeconds = 0;
  }
  if (action.type === 'coaching') {
    reconcileActorCoaching(world, actor.id, events);
    if (actor.actor!.action !== action || feedbackWaiting(world, actor, action)) return;
  }
  if (action.type === 'status-effect') return; // Effect conditions own completion; docs/status-effects.md#transitions.
  if (action.strikeMotion && seconds === 0) advanceStrikeMotion(world, actor, 0, events);
  if (actor.actor!.action !== action) return;
  action.remainingSeconds = action.strikeMotion
    ? Math.max(0, action.strikeMotion.releaseAt - world.simTime)
    : Math.max(0, action.remainingSeconds - seconds);
  // The simulation already treats sub-epsilon time as settled. Do not leave work at
  // 100% awaiting a later tick solely because sliced subtraction retained residue.
  if (action.remainingSeconds <= TIME_EPSILON) action.remainingSeconds = 0;
  if (action.ranged?.manual && action.remainingSeconds === 0) {
    action.ranged.ready = true;
    action.ranged.readyAt ??= world.simTime;
    if (action.attackExecution) action.attackExecution.ready = true;
    if (admitPendingRelease(world, actor, action, playerInputs)) {
      completeAction(world, actor, action, events, constructionBatch);
      return;
    }
    emit(
      world,
      events,
      'aim-ready',
      subjectNarration(actor, BASE_RANGED_TEXT.prepared),
      actor,
      undefined,
      { actionId: action.id },
      'private',
    );
    return;
  }
  if (
    action.remainingSeconds === 0 &&
    action.type === 'strike' &&
    action.strikePhase === 'windup'
  ) {
    if (action.attackExecution && !action.attackExecution.input) {
      action.attackExecution.ready = true;
      if (!admitPendingRelease(world, actor, action, playerInputs)) return;
    }
    const definition = strikeDefinition(action.definitionId, world, action.weaponItemId)!;
    const target = entityGet(world.entities, action.targetId!)!;
    const permission = attackPermissionProblem(world, actor, target, action);
    if (permission) {
      failAction(world, actor, events, permission.message);
      return;
    }
    const review = attackReviewProblem(world, actor, target, action);
    if (review) {
      failAction(world, actor, events, review.message);
      return;
    }
    const inRange =
      target.actor!.alive &&
      (definition.preparationMotion
        ? movingStrikeInReach(world, actor, target, definition.range)
        : canReachEntity(world, actor, target, definition.range));
    const score = attackExecutionScore(action);
    const occurrence = occurrenceFor(world, actor.id, action.id);
    if (occurrence && action.attackExecution)
      occurrence.attackExecution = attackExecutionEvidence(action, world.simTime);
    const accuracy = Math.min(
      1,
      (definition.accuracy ?? 1) * attackExecutionFactor(action.attackExecution, score, 'contact'),
    );
    const hit = inRange && (accuracy === 1 || nextRandom(world) < accuracy);
    const contact = hit
      ? commitContactImpact(
          world,
          actor,
          target,
          definition.damage *
            scarFactor(world, actor, 'outgoingInjuryFactor') *
            attackExecutionFactor(action.attackExecution, score, 'injury'),
          action.id,
          events,
        )
      : undefined;
    const damage = contact?.damage ?? 0;
    if (target.animal && target.actor!.alive) {
      if (target.threat) noteTerritorialInjury(world, target, actor, damage, events);
    }
    action.strikeOutcome = hit ? 'hit' : 'miss';
    delete action.strikeMotion;
    action.path = [];
    delete action.navigation;
    action.strikePhase = 'recovery';
    action.totalSeconds = definition.recoverySeconds!;
    action.remainingSeconds = definition.recoverySeconds!;
    actor.actor!.combatReadyAt = Math.max(
      actor.actor!.combatReadyAt ?? 0,
      world.simTime + definition.recoverySeconds!,
    );
    retainCombatRecovery(world, actor, 'combat', actor.actor!.combatReadyAt);
    // The shared event owner records the world outcome and the actor's own awareness.
    // A completed miss is evidence for another choice, never an automatic retry.
    const contactText = selectedOrdinaryActionRules(world).naturalContact;
    emit(
      world,
      events,
      'struck',
      subjectNarration(actor, [
        `${hit ? definition.pastTense : contactText.missed} `,
        person(target, actor.id === target.id ? 'reflexive' : 'object'),
        `.${hit ? ` ${contactText.connected}` : inRange ? '' : ` ${contactText.outOfRange}`}`,
      ]),
      actor,
      target.id,
      {
        definitionId: definition.id,
        ...(action.weaponItemId ? { weaponItemId: action.weaponItemId } : {}),
        actionId: action.id,
        hit,
        damage,
        ...(hit ? bodyPolicy(world)?.combat?.impactAttention : {}),
        ...(contact
          ? {
              contactInjury: true,
              preventedInjury: contact.preventedInjury,
              rawInjury: contact.rawInjury,
              healthBefore: contact.healthBefore,
              healthAfter: contact.healthAfter,
            }
          : {}),
        reason: hit ? 'hit' : inRange ? 'accuracy' : 'out-of-range',
        targetReference: true,
        semanticTrigger: true,
      },
    );
    return;
  }
  if (
    action.assemblyPhase &&
    action.remainingSeconds > 0 &&
    assemblyWorkBoundary(action) <= TIME_EPSILON
  ) {
    action.assemblyCorner = (action.assemblyCorner ?? 0) + 1;
    action.destination = assemblyStances(world, action.assemblyPhase, actor.id)[
      action.assemblyCorner
    ];
    if (!action.destination) {
      failAction(
        world,
        actor,
        events,
        'The next exterior binding face is unavailable. Completed parts remain.',
      );
      return;
    }
    action.path = [];
    delete action.navigation;
    action.replans = 0;
    const error = approach(world, actor, action);
    if (error) failAction(world, actor, events, error.message);
    return;
  }
  if (action.remainingSeconds === 0)
    completeAction(world, actor, action, events, constructionBatch);
}
/** An installed reservoir can opt into its existing native replenishment controller. */

function nativeReservoirResponse(world: WorldState, actor: Entity): void {
  const component = actor.actor!;
  if (component.controller !== 'npc' || component.action || !component.attributes) return;
  for (const id of Object.keys(component.attributes ?? {})) {
    const definition = attributeDefinition(world, id)!;
    if (!definition.reservoir || !definition.concern) continue;
    const value = readAttribute(world, actor, definition);
    if (typeof value !== 'number' || value >= definition.concern.below) continue;
    const sources = nearbyEntities(world, worldPosition(actor), visionRadius(world, actor))
      .filter(
        (target) =>
          target.replenisher?.attributeId === id &&
          target.replenisher.remaining > 0 &&
          visible(world, actor, target),
      )
      .sort(
        (a, b) =>
          distance(worldPosition(actor), worldPosition(a)) -
            distance(worldPosition(actor), worldPosition(b)) || a.id.localeCompare(b.id),
      );
    for (const target of sources) {
      const action = prepareReplenishment(world, actor, id, target.id);
      if ('ok' in action) continue;
      action.id = nextId(world, 'action');
      if (approach(world, actor, action)) continue;
      component.action = action;
      component.planGeneration++;
      return;
    }
  }
}

/** This finite native step changes entity state, not participant components/membership.
 * Compile IDs outside the draft so inert scenery is not proxied/sorted every interval. A nested
 * command can install a new world; refresh there before the next native phase. Future native
 * spawning/component mutations must also refresh this roster, never retain revoked draft entities.
 * docs/performance.md#simulation-cpu-and-growing-history
 */
function nativeParticipants(world: WorldState) {
  return nativeEntityGroups(world);
}

/** Current decision eligibility, shared by global preparation and local invalidation. */
function nativeActorReactive(world: WorldState, id: string): boolean {
  const entity = entityGet(world.entities, id),
    actor = entity?.actor;
  return !!(
    actor &&
    (entity.threat ||
      actor.action?.type === 'follow' ||
      actor.action?.strikeMotion ||
      actor.agency.plan ||
      (actor.controller === 'npc' &&
        Object.keys(actor.attributes ?? {}).some((attributeId) => {
          const definition = attributeDefinition(world, attributeId)!;
          if (!definition.reservoir || !definition.concern) return false;
          const value = readAttribute(world, entity, definition);
          return typeof value === 'number' && value < definition.concern.below;
        })))
  );
}

/** Ordinary running plans do not inspect private work progress. Continuing activity
 * controls do, so they retain detailed progress; an inconsistent frontier also falls back. */
function coarsePlanAllowsWork(entity: Entity): boolean {
  const actor = entity.actor!,
    plan = actor.agency.plan;
  if (!plan) return true;
  if (plan.status !== 'active' || activeActivityControl(plan)) return false;
  const running = plan.steps.filter((step) => step.status === 'running');
  return running.length === 1 && running[0]!.actionId === actor.action?.id;
}

/** The first trusted coarse family omits only repeated stationary-work checks. Bodies,
 * sensing and actual completion remain detailed. No camera or remembered knowledge grants
 * eligibility. The existing motion envelope includes every possible move this interval. */
function coarseWorkCandidates(
  world: WorldState,
  actorIds: readonly string[],
  ambientIds: readonly string[],
  seconds: number,
): ReadonlyMap<string, string> {
  const selected = new Map<string, string>();
  if (Object.keys(world.projectiles ?? {}).length) return selected;
  const candidates = actorIds.filter((id) => {
    const entity = entityGet(world.entities, id),
      actor = entity?.actor,
      action = actor?.action;
    return (
      !!entity &&
      actor?.controller === 'npc' &&
      actor.alive &&
      !actor.incapacitated &&
      coarsePlanAllowsWork(entity) &&
      !entity.threat &&
      entity.placement?.mode === 'world' &&
      !!supportedPosition(entity) &&
      !entity.spatial.flight &&
      entity.spatial.fallVelocity === undefined &&
      action?.type === 'craft' &&
      action.stage === 'working' &&
      !action.assemblyPhase &&
      action.consumed.length > 0 &&
      installedActionMeaning(world, action.type)?.coarseWork === 'consumed-stationary-craft' &&
      !capabilityBlocked(world, entity, 'locomotion') &&
      !capabilityBlocked(world, entity, 'actions')
    );
  });
  if (!candidates.length) return selected;
  const envelopes = ambientIds.flatMap((id) => {
    const entity = entityGet(world.entities, id)!;
    if (!entity.actor?.alive || !activelyParticipates(entity)) return [];
    const senses = sensesFor(world, entity);
    const radius = Math.max(0, ...senses.map((sense) => ('radius' in sense ? sense.radius : 0)));
    return [{ entity, radius, reach: motionReach(world, entity, seconds) }];
  });
  for (const id of candidates) {
    const actor = entityGet(world.entities, id)!;
    const site = worldPosition(actor),
      body = bodyProfile(actor);
    const isolated = envelopes.every(({ entity, radius, reach }) => {
      if (entity.id === id) return true;
      countDomainWork('nativeCoarseEnvelopesTested');
      const action = entity.actor!.action;
      if (action?.ranged || action?.targetId === id || !Number.isFinite(radius + reach))
        return false;
      const other = bodyProfile(entity);
      return (
        distance3D(site, worldPosition(entity)) >
        radius + reach + body.height + other.height + body.radius + other.radius
      );
    });
    if (isolated) selected.set(id, actor.actor!.action!.id);
  }
  return selected;
}

type NativeMechanics = {
  remainingSeconds: number;
  interval: ReturnType<typeof nativeInterval>;
  status: ReturnType<typeof prepareStatusRates>;
  statusIntegration: ReturnType<typeof prepareStatusIntegration>;
  travelFor: (id: string) => number;
  reactiveActors: string[];
  /** Ordered possible actions, including responders which may act before re-prediction. */
  actionCandidates: string[];
  /** Lit at prediction; an event which changes this membership ends that prediction. */
  burningCandidates: string[];
  /** Exact action identities certified outside every participant's reachable sight. */
  coarseWork: ReadonlyMap<string, string>;
  /** Quiet wandering is handled by its due queue; retain every other possible mover. */
  ambientMovingCandidates?: string[];
  motionIds: string[];
  /** Captured rates may wait for a boundary: no serial clamps, per-slice damage or transfer. */
  deferRates: boolean;
  /** Entities other participants' statuses depend on; their changes re-predict globally. */
  referenced: ReadonlySet<string>;
  /** A stored absolute deadline ends this interval; the clock lands on it exactly. */
  endsAt?: number;
};
/** Apply the interval's captured rates over `rateSeconds` in the existing operator order;
 * work in progress advances by its own slice. Deferred rate time is applied here before any
 * magnitude reader, prediction or publication (docs/simulation-time.md#native-interval-contract). */
function* integrateEndpoint(
  world: WorldState,
  participants: ReturnType<typeof nativeParticipants>,
  mechanics: NativeMechanics,
  rateSeconds: number,
  events: WorldEvent[],
  constructionBatch: NativeConstruction,
  work?: {
    seconds: number;
    working: ReadonlyMap<string, string>;
    /** Fires lit when this slice began; postponed time uses the unchanged current state. */
    burning: ReadonlySet<string>;
    deferProgress: (id: string, action: Action, seconds: number) => boolean;
    playerInputs?: readonly AdmittedWorldInput[];
  },
): Generator<void> {
  const { interval } = mechanics;
  let cooperativeWork = 0;
  if (rateSeconds) {
    countDomainWork('nativeRateMaterializations');
    countDomainWork('nativeRateParticipants', participants.actors.length);
  }
  const bodyRates = rateSeconds
    ? integrateStatusRates(
        world,
        mechanics.status,
        rateSeconds,
        events,
        interval.drains,
        true,
        mechanics.statusIntegration,
        true,
      )
    : [];
  const bodyRatesByTarget = new Map(bodyRates.map((rate) => [rate.targetId, rate]));
  const exitDue =
    !!work &&
    Object.values(world.exitExposures ?? {}).some((at) => at - world.simTime <= TIME_EPSILON);
  const progressWork = (id: string) => {
    const actor = entityGet(world.entities, id),
      component = actor?.actor;
    if (!actor || !component?.alive || component.incapacitated || !activelyParticipates(actor))
      return;
    if (work && component.action && work.working.get(id) === component.action.id) {
      if (work.deferProgress(id, component.action, work.seconds)) return;
      const following = component.action?.type === 'follow';
      const stage = component.action?.stage;
      advanceAction(
        world,
        actor,
        following ? 0 : work.seconds,
        events,
        constructionBatch,
        work.playerInputs,
      );
      if (following && component.action?.stage !== stage) mechanics.remainingSeconds = 0;
    }
  };
  // Drains folded into a status net flow were applied there (PF13.12).
  const folded = (id: string, kind: 'reservoir') =>
    interval.drains.some((drain) => drain.targetId === id && drain.kind === kind);
  for (const id of rateSeconds ? participants.actors : (work?.working.keys() ?? [])) {
    if ((++cooperativeWork & 15) === 0) yield;
    const actor = entityGet(world.entities, id),
      component = actor?.actor;
    if (!actor || !component?.alive || component.incapacitated || !activelyParticipates(actor))
      continue;
    if (rateSeconds) {
      const bodyRate = bodyRatesByTarget.get(id);
      if (bodyRate) applyBodyRate(world, bodyRate, events);
      reconcileConditions(world, actor, events);
      if (!component.alive || component.incapacitated) continue;
      if (!folded(id, 'reservoir')) advanceReservoirs(world, actor, rateSeconds, events);
    }
    if (!exitDue) progressWork(id);
  }
  if (exitDue) {
    // Continuous exposure through the elapsed interval commits first. Protection then
    // precedes every discrete attack at this instant, independent of actor ID ordering.
    finishSimulatedExits(world, events);
    for (const id of participants.actors) progressWork(id);
  }
  if (!rateSeconds) return;
  for (const id of work?.burning ?? mechanics.burningCandidates) {
    const entity = entityGet(world.entities, id);
    // Fires burn for the state they had when the slice began: one lit by work finishing at
    // the endpoint gained no burn, and one put out at the endpoint burned throughout.
    if (entity?.heat && (work !== undefined || entity.heat.lit)) {
      entity.heat.fuelSeconds = Math.max(0, entity.heat.fuelSeconds - rateSeconds);
      if (entity.heat.fuelSeconds === 0 && entity.heat.lit) {
        entity.heat.lit = false;
        const burnOut = selectedOccurrenceRules(world).fireOut;
        emit(world, events, burnOut.eventType, burnOut.message, entity);
      }
    }
    if ((++cooperativeWork & 31) === 0) yield;
  }
}
const nativeContinuations = new WeakMap<
  WorldState,
  {
    valueHoldIdentity?: readonly NativeValueHold[];
    mechanics?: NativeMechanics;
    participants?: ReturnType<typeof nativeParticipants>;
    /** Selected operations are always rechecked before reuse; these are not truth certificates. */
    statusIntegration?: ReturnType<typeof prepareStatusIntegration>;
    retainedStatus?: NativeStatusPreparation;
    /** Flyers whose takeoff/landing awaits local re-prediction at the next start boundary. */
    localChanges?: ReadonlySet<string>;
    wander?: AnimalWorkPreparation;
    /** Starts before the last check, conservatively including later native writes. */
    outingBaseline?: WeakRef<WorldState>;
    offerBaseline?: WeakRef<WorldState>;
    /** Start of the last complete status check, including its own and later writes. */
    statusBaseline?: WeakRef<WorldState>;
  }
>();

type HistoryProjection = Partial<
  Pick<WorldState, 'events' | 'archivedEventCount' | 'memories' | 'receivedValues'>
> &
  Partial<Pick<NonNullable<WorldState['experience']>, 'awareness' | 'summaries' | 'temporal'>> &
  Partial<Pick<WorldState['actionExperience'], 'occurrences'>>;
const historyProjectionRoots = new Set([
  'events',
  'archivedEventCount',
  'memories',
  'experience',
  'actionExperience',
  'receivedValues',
]);
const historyProjectionFields = new Set([
  'events',
  'archivedEventCount',
  'memories',
  'awareness',
  'summaries',
  'temporal',
  'occurrences',
  'receivedValues',
]);
/** Removal preserves both record identity and order; protected active records cannot
 * move to cold storage. Only changed arrays are visited. */
function retainsHistory<T>(
  before: readonly T[],
  after: readonly T[],
  required?: (entry: T) => boolean,
): boolean {
  if (before === after) return true;
  let position = 0;
  for (const entry of before) {
    if (entry === after[position]) position++;
    else if (required?.(entry)) return false;
  }
  return position === after.length;
}
function retainsHistoryMap<T>(
  before: Record<string, T[]>,
  after: Record<string, T[]>,
  required?: (entry: T) => boolean,
): boolean {
  if (before === after) return true;
  return [...new Set([...Object.keys(before), ...Object.keys(after)])].every((id) =>
    retainsHistory(before[id] ?? [], after[id] ?? [], required),
  );
}
/** Residency can remove exact retained records, never edit their meaning or the
 * live capture/append owner. Unknown fields conservatively invalidate reuse. */
function sameResidencyFields(before: object, after: object, except: readonly string[]): boolean {
  if (before === after) return true;
  const keys = Object.keys(before),
    next = Object.keys(after);
  return (
    keys.length === next.length &&
    keys.every(
      (key, index) =>
        key === next[index] &&
        (except.includes(key) || Reflect.get(before, key) === Reflect.get(after, key)),
    )
  );
}
function retainsTemporalHistory(
  before: TemporalEvidenceState | undefined,
  after: TemporalEvidenceState,
  savedPages?: ReadonlyMap<string, readonly TemporalPage[]>,
): boolean {
  if (before === after) return true;
  if (!before || !sameResidencyFields(before, after, ['actors'])) return false;
  const actors = Object.keys(before.actors),
    nextActors = Object.keys(after.actors);
  if (actors.length !== nextActors.length || actors.some((id, index) => id !== nextActors[index]))
    return false;
  for (const id of actors) {
    const prior = before.actors[id]!,
      retained = after.actors[id]!;
    if (!sameResidencyFields(prior, retained, ['pages'])) return false;
    if (prior.pages === retained.pages) continue;
    const originals = new Set(prior.pages),
      committed = new Set(savedPages?.get(id) ?? []);
    for (const page of retained.pages) {
      if (originals.has(page) || committed.has(page)) continue;
      const source = temporalPageSelectionSource(page);
      // The native selection owner certifies this exact immutable subset.
      // Committed additions come only from the successful save's bounded tail.
      if (
        !source ||
        !originals.has(source) ||
        page.actorId !== source.actorId ||
        page.physicalLife !== source.physicalLife ||
        page.epoch !== source.epoch
      )
        return false;
    }
  }
  return true;
}
/** Only already committed whole blocks can leave residency. A live append block,
 * surviving payload or native/capture reference cannot change under this proof. */
function retainsReceivedValueHistory(
  world: WorldState,
  after: ReceivedValueState,
  temporal: TemporalEvidenceState | undefined,
): boolean {
  const before = world.receivedValues;
  if (before === after) return true;
  if (
    !before ||
    [...new Set([...Object.keys(before), ...Object.keys(after)])].some(
      (key) =>
        key !== 'sources' &&
        key !== 'retirement' &&
        Reflect.get(before, key) !== Reflect.get(after, key),
    )
  )
    return false;
  // Retirement metadata changes no received value or mechanical input. In the
  // common bookkeeping path, do not walk every personal owner to prove that the
  // exact same immutable source map still contains its references.
  if (before.sources === after.sources) return true;
  if (
    !retainsHistory(Object.keys(before.sources), Object.keys(after.sources)) ||
    Object.entries(after.sources).some(([id, block]) => before.sources[id] !== block)
  )
    return false;
  const scope =
    temporal === world.experience?.temporal
      ? world
      : { ...world, experience: { ...world.experience!, temporal } };
  for (const id of referencedReceivedValues(scope)) {
    const block = after.sources[id];
    if (!block) return false;
    if (!block.value) return false;
  }
  return true;
}
/** A completed received-value bookkeeping edit preserves physical preparation.
 * This is narrower than a history projection: every other world root, including
 * personal evidence and capture owners, must retain its exact identity. A raw
 * builder, edited interval or replaced value always takes ordinary preparation.
 * docs/save-and-load.md#continuation-and-identity */
export function preserveReceivedValuePreparation(
  before: WorldState,
  after: WorldState,
): WorldState {
  countDomainWork('nativeReceivedPreparationCalls');
  if (before === after) {
    countDomainWork('nativeReceivedPreparationUnchanged');
    return after;
  }
  if (!Object.isFrozen(before) || !Object.isFrozen(after)) {
    countDomainWork('nativeReceivedPreparationMutable');
    return after;
  }
  const continuation = nativeContinuations.get(before);
  if (!continuation) {
    countDomainWork('nativeReceivedPreparationMissing');
    return after;
  }
  let changed = false;
  for (const key of new Set([...Object.keys(before), ...Object.keys(after)]))
    if (
      key !== 'receivedValues' &&
      key !== 'nativeInterval' &&
      Reflect.get(before, key) !== Reflect.get(after, key)
    ) {
      changed = true;
      if (!domainCountersEnabled()) break;
      countDomainWork(`nativeReceivedPreparationRoot:${key as keyof WorldState}`);
    }
  if (changed) {
    countDomainWork('nativeReceivedPreparationRootsChanged');
    return after;
  }
  const previousInterval = before.nativeInterval,
    nextInterval = after.nativeInterval;
  if (
    previousInterval !== nextInterval &&
    (!previousInterval || !nextInterval || !sameResidencyFields(previousInterval, nextInterval, []))
  ) {
    countDomainWork('nativeReceivedPreparationIntervalChanged');
    return after;
  }
  if (
    !after.receivedValues ||
    !retainsReceivedValueHistory(before, after.receivedValues, after.experience?.temporal)
  ) {
    countDomainWork('nativeReceivedPreparationSourceRejected');
    return after;
  }
  nativeContinuations.set(after, continuation);
  countDomainWork('nativeReceivedPreparationPreserved');
  return after;
}
/** Relocate already committed history without settling unrelated physical calculations.
 * Record edits use ordinary mutation/materialization; only proven ordered removal
 * preserves prediction. Other experience/action fields never pass through this API.
 * Recovery never reconstructs this process-local proof.
 * docs/projects/performance-overhaul/saved-native-calculations.md */
export function projectWorldHistory(
  world: WorldState,
  projection: HistoryProjection,
  options: {
    preview?: boolean;
    temporalSavedPages?: ReadonlyMap<string, readonly TemporalPage[]>;
  } = {},
): WorldState {
  const keys = Object.keys(projection);
  if (keys.some((key) => !historyProjectionFields.has(key)))
    throw new Error('History residency cannot change mechanical world fields.');
  if ((projection.awareness || projection.summaries || projection.temporal) && !world.experience)
    throw new Error('History residency requires existing character experience.');
  if (
    keys.every((key) => {
      const owner =
        key === 'awareness' || key === 'summaries' || key === 'temporal'
          ? world.experience
          : key === 'occurrences'
            ? world.actionExperience
            : world;
      return owner && Reflect.get(owner, key) === Reflect.get(projection, key);
    })
  )
    return world;
  const pure =
    (!projection.events || retainsHistory(world.events, projection.events)) &&
    (projection.archivedEventCount ?? world.archivedEventCount ?? 0) ===
      (world.archivedEventCount ?? 0) +
        world.events.length -
        (projection.events ?? world.events).length &&
    (!projection.memories ||
      (retainsHistoryMap(world.memories, projection.memories) &&
        retainsCommitmentSchedule(world.memories, projection.memories))) &&
    (!projection.awareness ||
      retainsHistoryMap(world.experience!.awareness, projection.awareness)) &&
    (!projection.summaries ||
      retainsHistoryMap(world.experience!.summaries, projection.summaries)) &&
    (!projection.temporal ||
      retainsTemporalHistory(
        world.experience?.temporal,
        projection.temporal,
        options.temporalSavedPages,
      )) &&
    (!projection.receivedValues ||
      retainsReceivedValueHistory(
        world,
        projection.receivedValues,
        projection.temporal ?? world.experience?.temporal,
      )) &&
    (!projection.occurrences ||
      retainsHistoryMap(
        world.actionExperience.occurrences,
        projection.occurrences,
        (entry) => entry.status === 'running',
      ));
  const draft = draftWorld(world, { retainNativeValues: pure });
  const { awareness, summaries, temporal, occurrences, ...roots } = projection;
  Object.assign(draft, roots);
  if (occurrences) draft.actionExperience = { ...draft.actionExperience, occurrences };
  if (awareness || summaries || temporal)
    draft.experience = {
      ...draft.experience!,
      ...(awareness ? { awareness } : {}),
      ...(summaries ? { summaries } : {}),
      ...(temporal ? { temporal } : {}),
    };
  // finishWorld clears interval progress after ordinary semantic edits. Residency is
  // explicitly pure, so publish a separately owned, identical remainder instead.
  if (pure && world.nativeInterval) draft.nativeInterval = { ...world.nativeInterval };
  // Retention previews can be discarded before the actual save projection. They
  // must not claim the live world's exclusively owned derived preparation.
  const result = options.preview ? finishWorld(draft) : finishTransitionWorld(draft);
  const continuation = pure && Object.isFrozen(world) ? nativeContinuations.get(world) : undefined;
  if (
    continuation &&
    [...new Set([...Object.keys(world), ...Object.keys(result)])].every(
      (key) =>
        historyProjectionRoots.has(key) ||
        key === 'nativeInterval' ||
        Reflect.get(world, key) === Reflect.get(result, key),
    )
  )
    nativeContinuations.set(result, continuation);
  return options.preview && Object.isFrozen(world) ? freezeWorld(result) : result;
}

/** Advance a bounded prefix at meaningful/fidelity boundaries.
 * docs/simulation-time.md#native-interval-contract */
export function advanceWorld(
  original: WorldState,
  elapsedSimSeconds: number,
  options: {
    playerInputs?: readonly AdmittedWorldInput[];
    maxIntervals?: number;
    nativeRefuges?: NativeRefugePreparations;
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
  } = {},
): Transition {
  const steps = advanceWorldSlices(original, elapsedSimSeconds, options);
  let result = steps.next();
  while (!result.done) result = steps.next();
  return result.value;
}
/** Yields private progress only. At a coherent boundary the caller can request publication
 * by resuming with true. Preparation boundaries need not end uncontended zero-time work.
 * The domain reads no wall clock and never exposes a partial draft. */
export function* advanceWorldSlices(
  original: WorldState,
  elapsedSimSeconds: number,
  options: {
    playerInputs?: readonly AdmittedWorldInput[];
    maxIntervals?: number;
    nativeRefuges?: NativeRefugePreparations;
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
  } = {},
): Generator<NativeAdvanceYield, Transition, boolean | undefined> {
  const nested = inWorkGroup();
  try {
    return yield* meteredIterator(
      WORK_LIMITS.group,
      advanceWorldNative(original, elapsedSimSeconds, options),
    );
  } catch (error) {
    if (!(error instanceof WorkBudgetError || error instanceof ResourceReservationError) || nested)
      throw error;
    return {
      world: original,
      events: [],
      outcome: outcome(false, error.code, error.message),
    };
  }
}

export type NativeAdvanceYield = void | 'boundary' | 'preparation' | GeometryBatch;
function* advanceWorldNative(
  original: WorldState,
  elapsedSimSeconds: number,
  options: {
    playerInputs?: readonly AdmittedWorldInput[];
    maxIntervals?: number;
    nativeRefuges?: NativeRefugePreparations;
    constructionPermissions?: readonly ConstructionPermission[];
    nativeValueHolds?: readonly NativeValueHold[];
    campAssetPermissions?: readonly CampAssetPermission[];
    boundaryExits?: BoundaryExitPreparations;
  } = {},
): Generator<NativeAdvanceYield, Transition, boolean | undefined> {
  let cooperativeWork = 0;
  const wanderEligibilityConsumer = {};
  const maxIntervals = options.maxIntervals ?? 4096;
  if (
    !Number.isFinite(elapsedSimSeconds) ||
    elapsedSimSeconds < 0 ||
    elapsedSimSeconds > selectedTimeRules(original).maxAdvanceSeconds ||
    !Number.isSafeInteger(maxIntervals) ||
    maxIntervals < 1 ||
    maxIntervals > 4096
  )
    return {
      world: original,
      events: [],
      outcome: outcome(
        false,
        'invalid-duration',
        selectedTimeRules(original).invalidDurationMessage,
      ),
    };
  if (
    original.paused ||
    elapsedSimSeconds === 0 ||
    navigationBlocked(original, undefined, options.nativeRefuges, {
      permissions: options.constructionPermissions ?? [],
      campAssets: options.campAssetPermissions ?? [],
      boundaryExits: options.boundaryExits,
    })
  )
    return {
      world: original,
      events: [],
      outcome: outcome(
        true,
        original.paused
          ? 'paused'
          : navigationBlocked(original, undefined, options.nativeRefuges, {
                permissions: options.constructionPermissions ?? [],
                campAssets: options.campAssetPermissions ?? [],
                boundaryExits: options.boundaryExits,
              })
            ? 'navigation-pending'
            : 'unchanged',
        'No game time advanced.',
      ),
    };
  // Only the exact immutable native successor can reuse this prediction. Commands,
  // edits and recovery create another identity and rebuild; forks copy the countdown.
  const cached = Object.isFrozen(original) ? nativeContinuations.get(original) : undefined;
  const continuation = cached?.valueHoldIdentity === options.nativeValueHolds ? cached : undefined;
  if (continuation?.mechanics) countDomainWork('nativeContinuationsReused');
  let outingBaseline = continuation?.outingBaseline?.deref();
  let offerBaseline = continuation?.offerBaseline?.deref();
  let statusBaseline = continuation?.statusBaseline?.deref();
  let participants = continuation?.participants ?? nativeParticipants(original);
  const wanderQueue = new AnimalWorkQueue(continuation?.wander);
  const mechanicalRevision = (world: WorldState) =>
    stateChangeRevision(world, 'contribution') +
    stateChangeRevision(world, 'body') +
    stateChangeRevision(world, 'behavior') +
    stateChangeRevision(world, 'participation') +
    stateChangeRevision(world, 'attribute') +
    world.moduleManifest.revision;
  // Command checkpoints stay private to this native batch. Other completed
  // results retain ordinary publication and editable-builder behavior.
  const completedNativeWorld = (next: WorldState) =>
    isPrivateCommandWorld(next)
      ? next
      : Object.isFrozen(original)
        ? freezeWorld(next, { completedTransition: true })
        : next;
  let releasePerceptionPreparation: (() => void) | undefined;
  const workingNativeWorld = (next: WorldState) => {
    releasePerceptionPreparation?.();
    const working = draftWorld(next, { retainNativeValues: true });
    const releaseContacts = beginPerceptionMeasurements(working);
    const releaseAttention = beginAttentionPreparation(working);
    releasePerceptionPreparation = () => {
      releaseAttention();
      releaseContacts();
    };
    beginNativeChangeFeed(working);
    beginCommandBatch(working);
    return working;
  };
  let world = workingNativeWorld(original);
  try {
    expireSensoryAwareness(world);
    wanderQueue.beginNative(world);
    let before = snapshotEncounters(original);
    const events: WorldEvent[] = [];
    const constructionBatch: NativeConstruction = constructionPermissionBatch(
      world.id,
      options.constructionPermissions ?? [],
      options.campAssetPermissions ?? [],
    );
    constructionBatch.boundaryExits = options.boundaryExits;
    constructionBatch.nativeValueHolds = prepareNativeValueHolds(world, options.nativeValueHolds);
    const requestedEnd = original.simTime + elapsedSimSeconds;
    let remaining = elapsedSimSeconds,
      intervals = 0,
      motionSlices = 0,
      slicesSinceBoundary = 0;
    let mechanics: NativeMechanics | undefined = continuation?.mechanics
      ? { ...continuation.mechanics }
      : undefined;
    // Each branch owns its map. Entries contain only existing immutable definitions and
    // primitive selected operations, and their predicates/bindings are rechecked below.
    let statusIntegration = continuation?.statusIntegration;
    const retainedStatus = new NativeStatusPreparation(continuation?.retainedStatus);
    const reconcileStatuses = (ids: readonly string[]) => {
      const changed =
        statusBaseline?.simTime === world.simTime && statusRulesAreSubjectLocal(world)
          ? entityChangesSince(world, statusBaseline, [
              'statusEffectPolicy',
              'moduleManifest',
              'pendingNativeIntegration',
              'map',
              'assemblyGeometryRevision',
            ])
          : undefined;
      let checked = 0;
      for (const id of ids)
        if (!changed || changed.has(id)) {
          retainedStatus.reconcile(world, entityGet(world.entities, id)!, events);
          checked++;
        }
      countDomainWork('nativeStatusReconciliationsAvoided', ids.length - checked);
      // Keep the input snapshot, not a mutable draft or a post-check assertion.
      // Its exact write lineage conservatively includes changes made by this check.
      statusBaseline = original;
    };
    const prepareParticipantStatus = (id: string) =>
      heldStatusRates(retainedStatus.rates(world, entityGet(world.entities, id)!), constructionBatch.nativeValueHolds);
    const prepareIntegration = (
      status: ReturnType<typeof prepareStatusRates>,
      drains: NativeMechanics['interval']['drains'],
    ) => {
      const manifest = readOnlyDraftView(world.moduleManifest),
        policy = readOnlyDraftView(world.statusEffectPolicy),
        prior = statusIntegration;
      // This owner derives grouping only from ordered selected operations, drains and
      // installed definitions. Current predicate truth was checked above, including
      // foreign bindings; health, serial clamps and periodic accounting remain unchanged.
      if (
        prior &&
        isImmutableData(manifest) &&
        isImmutableData(policy) &&
        prior.manifest === manifest &&
        prior.policy === policy &&
        prior.active.length === status.length &&
        prior.active.every((entry, index) => entry === status[index]) &&
        prior.drains.length === drains.length &&
        prior.drains.every((entry, index) => {
          const other = drains[index]!;
          return (
            entry.targetId === other.targetId &&
            entry.attribute === other.attribute &&
            entry.rate === other.rate &&
            entry.kind === other.kind
          );
        })
      ) {
        countDomainWork('nativeStatusIntegrationReuses');
        // The integration owner fences its exact current drain array. The scalar
        // comparison above certifies the grouped data; rebind only its owned header.
        return (statusIntegration = prior.drains === drains ? prior : { ...prior, drains });
      }
      return (statusIntegration = prepareStatusIntegration(world, status, drains));
    };
    let crossings = createCrossingCache();
    // Native-call-owned elapsed work is never published or saved separately. Flush before
    // effects, invalidation and publication; only this existing action owner mutates progress.
    // docs/verification/performance/overhaul-simulation-implementation.md#coarse-stationary-crafting-trial--october17-2026-1245-edt
    const coarseElapsed = new Map<string, { actionId: string; seconds: number }>();
    const materializeCoarse = () => {
      for (const [id, pending] of coarseElapsed) {
        const action = entityGet(world.entities, id)?.actor?.action;
        if (action?.id === pending.actionId)
          action.remainingSeconds = Math.max(0, action.remainingSeconds - pending.seconds);
      }
      coarseElapsed.clear();
    };
    const discardMechanics = (reason: NativeMechanicsDiscard) => {
      if (mechanics) countDomainWork(`nativeMechanicsDiscard:${reason}`);
      materializeCoarse();
      mechanics = undefined;
      // Future crossing runs keep this interval's time origin. A new prediction
      // must derive fresh runs, just as cold restoration does, without rounding
      // later crossings against an earlier interval's origin.
      crossings = createCrossingCache();
      delete world.nativeInterval;
    };
    // Regional rate integration (PF13.11): a slice that only moves bodies leaves unrelated
    // entities' captured linear rates pending. The shared prediction already stops at every
    // threshold, so no transition can fall due before the pending time is applied at the next
    // boundary, command, prediction or publication, always at the current clock.
    let pendingSeconds = 0,
      pendingMechanics: NativeMechanics | undefined;
    const materialize = function* (): Generator<void> {
      materializeCoarse();
      if (!pendingSeconds) return;
      const seconds = pendingSeconds;
      pendingSeconds = 0;
      yield* integrateEndpoint(
        world,
        participants,
        pendingMechanics!,
        seconds,
        events,
        constructionBatch,
      );
    };
    // Isolated action/body/status changes refresh only their subjects. Incoming foreign
    // dependencies, current responders, resource transfers and unknown writes stay global.
    // No local refresh may lengthen the original shared physical deadline.
    let localChanges: Set<string> | undefined = continuation?.localChanges
      ? new Set(continuation.localChanges)
      : undefined;
    const localize = (ids: readonly string[]) => {
      const current = mechanics;
      if (!current || !ids.length) return;
      if (
        current.interval.serialClamps ||
        current.interval.requiresImmediateIntegration ||
        current.interval.drains.length ||
        participants.actors.some(
          (id) => entityGet(world.entities, id)?.actor?.action?.type === 'replenish',
        ) ||
        ids.some((id) => current.referenced.has(id))
      ) {
        countDomainWork('nativeLocalFallbackCoupled');
        discardMechanics('coupled');
      } else if (
        ids.some((id) => current.reactiveActors.includes(id) || nativeActorReactive(world, id))
      ) {
        countDomainWork('nativeLocalFallbackReactive');
        discardMechanics('reactive');
      } else for (const id of ids) (localChanges ??= new Set()).add(id);
    };
    const localizeState = (cursor: ReturnType<typeof captureStateChanges>, manifest: number) => {
      if (!mechanics) return;
      const changes = stateChangesSince(world, cursor);
      if (!changes || !changes.length || world.moduleManifest.revision !== manifest) {
        countDomainWork('nativeLocalFallbackUnknown');
        discardMechanics('unknown');
        return;
      }
      if (changes.some((change) => !participants.ambient.includes(change.entityId))) {
        // An inventory object or other unhandled owner can affect collision, stock,
        // equipment or another actor without having a native status participant.
        countDomainWork('nativeLocalFallbackUnknown');
        discardMechanics('unknown');
        return;
      }
      if (
        changes.some(
          (change) => !['body', 'behavior', 'attribute', 'contribution'].includes(change.field),
        )
      ) {
        countDomainWork(
          changes.some((change) => change.field === 'participation')
            ? 'nativeLocalFallbackMembership'
            : 'nativeLocalFallbackUnknown',
        );
        discardMechanics('membership');
        return;
      }
      if (changes.some((change) => change.field === 'body')) {
        const next = nativeParticipants(world);
        if (
          Object.keys(participants).some((key) => {
            const field = key as keyof typeof participants,
              before = participants[field],
              after = next[field];
            return (
              before.length !== after.length || before.some((id, index) => id !== after[index])
            );
          })
        ) {
          countDomainWork('nativeLocalFallbackMembership');
          discardMechanics('membership');
          return;
        }
      }
      for (const change of changes)
        countDomainWork(
          change.field === 'body'
            ? 'nativeLocalBodyChanges'
            : change.field === 'contribution'
              ? 'nativeLocalStatusChanges'
              : change.field === 'attribute'
                ? 'nativeLocalAttributeChanges'
                : 'nativeLocalActivityChanges',
        );
      localize([...new Set(changes.map((change) => change.entityId))]);
    };
    const observationPreparation = () => {
      let revision = mechanicalRevision(world),
        eventCount = events.length;
      return {
        beforeMeasurement: function* (): Generator<void> {
          const physical = revision - stateChangeRevision(world, 'attribute');
          yield* materialize();
          // Applying the already captured rates may advance ordinary attributes
          // inside this same physical forecast. Real body/behavior effects or
          // occurrences still end its authority before observations continue.
          if (
            mechanicalRevision(world) - stateChangeRevision(world, 'attribute') !== physical ||
            events.length !== eventCount
          )
            discardMechanics('observation-materialization');
          revision = mechanicalRevision(world);
          eventCount = events.length;
        },
        complete: () => {
          if (mechanicalRevision(world) !== revision || events.length !== eventCount)
            discardMechanics('observation-effects');
        },
      };
    };
    native: while (
      remaining > 0 &&
      intervals < maxIntervals &&
      motionSlices < 4096 &&
      !navigationBlocked(world, participants.actors, options.nativeRefuges, constructionBatch)
    ) {
      if (nextContributionDeadline(constructionBatch) <= world.simTime) {
        yield* materialize();
        if (expireConstructionContributions(world, constructionBatch)) {
          reconcileConstructionAuthority(world, constructionBatch.permissions);
          discardMechanics('contribution');
          participants = nativeParticipants(world);
        }
      }
      settleDetectionSupport(world);
      // A tiny retained remainder is a forecast, not authority to advance the clock.
      // Recompute from current state; only a real predicate may require a micro-interval.
      if (mechanics && mechanics.remainingSeconds <= TIME_EPSILON) discardMechanics('expired');
      if (!mechanics) {
        // Rebuilding prediction does not change already-earned ordinary meter operations.
        // Current getters read them; actual writers and changed bindings settle their own.
        yield* materialize();
      }
      // Observers able to perceive before this start boundary's reconciliation and commands.
      // A change retires or resumes evidence at this instant, not at the slice end (PF13.16).
      let perceiving: string | undefined;
      const perceivers = () =>
        participants.actors
          .filter((id) => {
            const e = entityGet(world.entities, id);
            return (
              !!e?.actor?.alive &&
              hasMemory(e) &&
              activelyParticipates(e) &&
              !capabilityBlocked(world, e, 'perception')
            );
          })
          .join('\0');
      if (!mechanics) perceiving = perceivers();
      const beforeState = mechanicalRevision(world);
      const startChanges = captureStateChanges(world),
        startManifest = world.moduleManifest.revision;
      let statusIds = participants.statuses;
      if (!mechanics) {
        if (finishSimulatedExits(world, events)) participants = nativeParticipants(world);
        reconcileResourceReservations(world);
        if (advanceRemains(world, participants.remains, events))
          participants = nativeParticipants(world);
        reconcileItemOffers(world, events, { baseline: offerBaseline });
        offerBaseline = original;
        reconcileOutings(world, events, { baseline: outingBaseline });
        outingBaseline = original;
        reconcileCompacts(world, events);
        advanceAppraisals(world, events);
        reconcileStatuses(statusIds);
        advanceCommitments(world, []);
      }
      const beforeDecisions = world.nextId;
      for (const actorId of mechanics?.reactiveActors ?? participants.actors) {
        if ((++cooperativeWork & 31) === 0) yield;
        let actor = entityGet(world.entities, actorId);
        if (!actor?.actor) continue;
        let component = actor.actor;
        reconcileActivityControl(world, actorId, component.agency.plan);
        if (!component.alive || component.incapacitated) continue;
        reconcileConditions(world, actor, events);
        if (!capabilityBlocked(world, actor, 'actions')) nativeReservoirResponse(world, actor);
        if (
          actor.threat &&
          territorialReviewDue(world, actor) &&
          !renewQuietTerritorialReview(world, actor)
        ) {
          countDomainWork('nativeTerritorialReviewFallbacks');
          yield* materialize();
          const intent = territorialIntention(world, actor, events);
          if (intent) {
            const transition = executeCommand(world, intent, {
              nativeController: true,
              constructionPermissions: constructionBatch.permissions,
              nativeValueHolds: options.nativeValueHolds,
              campAssetPermissions: constructionBatch.campAssets,
              boundaryExits: constructionBatch.boundaryExits,
            });
            const successor = completedNativeWorld(transition.world);
            participants = nativeParticipants(successor);
            world = workingNativeWorld(successor);
            events.push(...transition.events);
            absorbConstructionPermissionBatch(constructionBatch, transition);
            actor = entityGet(world.entities, actorId)!;
            component = actor.actor!;
            if (!transition.outcome.ok) territorialRefusal(world, actor, events);
          }
          discardMechanics('territorial');
        }
        const step = readyPlanStep(world, actorId);
        if (step && admitActivityAttempt(world, actorId, component.agency.plan!, step)) {
          yield* materialize();
          perceiving ??= perceivers();
          const stepId = step.id;
          const command = resolvePlanCommand(component.agency.plan!, step);
          const transition: Transition = command
            ? actionTargetsCurrent(world, actorId, [command], step.targetEpisodes)
              ? executeCommand(world, command, {
                  constructionPermissions: constructionBatch.permissions,
                  nativeValueHolds: options.nativeValueHolds,
                  campAssetPermissions: constructionBatch.campAssets,
                  boundaryExits: constructionBatch.boundaryExits,
                })
              : {
                  world,
                  events: [],
                  outcome: outcome(
                    false,
                    selectedOrdinaryActionRules(world).plan.staleEncounter.code,
                    selectedOrdinaryActionRules(world).plan.staleEncounter.message,
                  ),
                }
            : {
                world,
                events: [],
                outcome: outcome(
                  false,
                  selectedOrdinaryActionRules(world).plan.missingOutput.code,
                  selectedOrdinaryActionRules(world).plan.missingOutput.message,
                ),
              };
          const successor = completedNativeWorld(transition.world);
          participants = nativeParticipants(successor);
          world = workingNativeWorld(successor);
          discardMechanics('command');
          events.push(...transition.events);
          absorbConstructionPermissionBatch(constructionBatch, transition);
          actor = entityGet(world.entities, actorId)!;
          component = actor.actor!;
          recordPlanDispatch(world, actorId, stepId, transition.outcome);
        }

        const priorFollowStage =
          component.action?.type === 'follow' ? component.action.stage : undefined;
        const priorFollowPath =
          component.action?.type === 'follow' ? component.action.path : undefined;
        const priorStage = component.action?.stage;
        if (
          !capabilityBlocked(world, actor, 'locomotion') ||
          component.action?.type === 'status-effect' ||
          component.action?.type === 'pickup' ||
          component.action?.type === 'follow'
        )
          if (component.action && mechanics?.coarseWork.get(actorId) === component.action.id)
            countDomainWork('nativeCoarseActionCallsAvoided');
          else advanceAction(world, actor, 0, events, constructionBatch, options.playerInputs);
        if (
          priorFollowStage &&
          (component.action?.stage !== priorFollowStage ||
            component.action.path !== priorFollowPath)
        )
          discardMechanics('follow');
        // Work begun here starts silently; the next prediction must bound its completion.
        if (priorStage === 'approaching' && component.action?.stage === 'working') {
          observeNativeAttackPreparation(world, actor, events);
          countDomainWork('nativeLocalActivityChanges');
          localize([actorId]);
        }
      }
      if (world.nextId !== beforeDecisions) {
        // Allocation alone supplies no affected-participant proof. Keep the deadline
        // fallback, while unchanged selected rate calculations can still be reused.
        countDomainWork('nativeLocalFallbackAllocation');
        discardMechanics('allocation');
      }
      let occupancy: LandingOccupancy | undefined;
      const landingOccupancy = () => (occupancy ??= new LandingOccupancy(world));
      const trackOccupancy = (e: Entity) => occupancy?.update(e);
      // Flight events read one occurrence-time pose for every receiver, after movement.
      const occurrences: Array<Parameters<typeof emit>> = [];
      const deferFlight = (...args: Parameters<typeof emit>): void => {
        const source = args[4];
        if (source?.placement?.mode === 'world')
          args[4] = {
            ...source,
            placement: { ...source.placement, position: { ...source.placement.position } },
          };
        occurrences.push(args);
      };
      const flushFlight = () => {
        const sources = occurrences.map((occurrence) => occurrence[4]?.id ?? '');
        occurrences.sort((a, b) => (a[4]?.id ?? '').localeCompare(b[4]?.id ?? ''));
        for (const occurrence of occurrences) emit(...occurrence);
        occurrences.length = 0;
        return sources;
      };
      const beforeStartEvents = events.length;
      let blockedAnimalClocks: string[] | undefined;
      for (const id of participants.ambientMovers) {
        if ((++cooperativeWork & 31) === 0) yield;
        const entity = entityGet(world.entities, id);
        if (!entity) continue;
        if (capabilityBlocked(world, entity, 'locomotion')) {
          if (entity.animal) (blockedAnimalClocks ??= []).push(id);
          continue;
        }
        advanceFlight(world, entity, 0, events, landingOccupancy, deferFlight);
        reconcileAnimalWander(world, entity);
        trackOccupancy(entity);
      }
      const takeoffs = flushFlight();
      const afterFlight = events.length;
      // Grounding predicates may change even without changing an active status episode.
      if (afterFlight - beforeStartEvents !== takeoffs.length) discardMechanics('flight');
      else {
        if (mechanicalRevision(world) !== beforeState) localizeState(startChanges, startManifest);
        localize(takeoffs);
      }
      // Nested commands can replace entities or status attributes. Reuse the speech branch's
      // conservative roster helper; never retain revoked draft references across that boundary.
      statusIds = participants.statuses;
      // A retained prediction certifies that no status condition changed since its endpoint
      // reconciliation: thresholds bound it and every other change above discards it.
      const animalEligibilityMechanics = mechanics && !localChanges ? mechanics : undefined;
      const statusState = mechanicalRevision(world),
        statusChanges = captureStateChanges(world),
        statusManifest = world.moduleManifest.revision,
        statusAllocation = world.nextId;
      if (!mechanics || localChanges) {
        yield* materialize();
        if (!mechanics) reconcileStatuses(statusIds);
        else
          for (const id of statusIds)
            if (localChanges!.has(id))
              retainedStatus.reconcile(world, entityGet(world.entities, id)!, events);
      }
      if (events.length !== afterFlight || world.nextId !== statusAllocation)
        discardMechanics('status');
      else if (mechanicalRevision(world) !== statusState)
        localizeState(statusChanges, statusManifest);
      wanderQueue.synchronize(world, participants.animals);
      const animalDecisions = wanderQueue
        .choiceIds(world, options.nativeRefuges)
        .filter((id) => {
          const animal = entityGet(readOnlyDraftView(world.entities), id)!;
          return animal.animal?.episode
            ? nativeResponseDue(world, animal, options.nativeRefuges)
            : nativeForagingDue(world, animal);
        })
        .sort(
          (a, b) =>
            (entityGet(world.entities, a)?.animal?.episode?.reviewAt ?? Infinity) -
              (entityGet(world.entities, b)?.animal?.episode?.reviewAt ?? Infinity) ||
            a.localeCompare(b),
        );
      const pendingAnimalDecisions = new Set(animalDecisions);
      for (const id of animalDecisions) {
        pendingAnimalDecisions.delete(id);
        if ((++cooperativeWork & 31) === 0) yield;
        const animal = entityGet(world.entities, id)!;
        if (!animal.animal?.episode) {
          if (!nativeForagingDue(world, animal)) continue;
          const reviewChanges = captureStateChanges(world),
            reviewManifest = world.moduleManifest.revision,
            reviewAllocation = world.nextId,
            reviewEvents = events.length,
            reviewPhysical = mechanicalRevision(world) - stateChangeRevision(world, 'attribute');
          yield* materialize();
          // Settlement can kill or replace the actor. Read the actual current owner
          // before invoking policy; ordinary numerical settlement alone keeps rates.
          const current = entityGet(world.entities, id);
          const settledState = mechanicalRevision(world);
          const intention =
            current && nativeForagingDue(world, current)
              ? nativeForagingIntention(world, current, options.nativeRefuges)
              : undefined;
          const classifyReview = () => {
            if (
              events.length !== reviewEvents ||
              world.nextId !== reviewAllocation ||
              world.moduleManifest.revision !== reviewManifest
            )
              discardMechanics('foraging-review');
            else if (
              mechanicalRevision(world) !== settledState ||
              mechanicalRevision(world) - stateChangeRevision(world, 'attribute') !== reviewPhysical
            )
              localizeState(reviewChanges, reviewManifest);
          };
          classifyReview();
          if (intention === 'pending') {
            if (entityGet(world.entities, id)?.animal?.foraging?.proposal?.wait !== 'entity') break;
            continue;
          }
          if (intention) {
            const commandChanges = captureStateChanges(world),
              commandManifest = world.moduleManifest.revision,
              commandState = mechanicalRevision(world),
              commandEvents = events.length;
            const transition = executeCommand(world, intention.command, {
              nativeController: true,
              ...(intention.movement ? { nativeMovement: intention.movement } : {}),
            });
            const isolated = transition.world !== world;
            if (isolated) world = workingNativeWorld(completedNativeWorld(transition.world));
            events.push(...transition.events);
            noteNativeForagingAdmission(
              world,
              entityGet(world.entities, id)!,
              intention,
              transition.outcome,
            );
            participants = nativeParticipants(world);
            // A native attack can alarm an animal already considered at this same
            // boundary. Give its existing escape owner a turn before any time passes.
            if (intention.command.type === 'strike') {
              const target = entityGet(world.entities, intention.command.targetId);
              if (
                target?.animal?.episode &&
                target.animal.episode.reviewAt <= world.simTime &&
                !pendingAnimalDecisions.has(target.id)
              ) {
                animalDecisions.push(target.id);
                pendingAnimalDecisions.add(target.id);
              }
            }
            if (
              isolated ||
              events.length !== commandEvents ||
              world.moduleManifest.revision !== commandManifest
            )
              discardMechanics('foraging-command');
            else if (mechanicalRevision(world) !== commandState)
              localizeState(commandChanges, commandManifest);
          }
          continue;
        }
        const decisionState = mechanicalRevision(world),
          decisionChanges = captureStateChanges(world),
          decisionManifest = world.moduleManifest.revision,
          decisionEvents = events.length,
          decisionAllocation = world.nextId;
        const decision = nativeResponseDecision(world, animal, events, options.nativeRefuges);
        // Waiting for another route can already stop the old movement. Reconcile
        // that change for every outcome, before pending/none can skip admission.
        if (events.length !== decisionEvents || world.nextId !== decisionAllocation)
          discardMechanics('response');
        else if (mechanicalRevision(world) !== decisionState)
          localizeState(decisionChanges, decisionManifest);
        if (decision.status === 'pending') {
          if (entityGet(world.entities, id)?.animal?.episode?.proposal?.wait !== 'entity') break;
          continue;
        }
        if (decision.status === 'flight-choices') {
          yield* materialize();
          admitNativeFlightChoices(
            world,
            entityGet(world.entities, id)!,
            decision.preparation,
            events,
          );
          participants = nativeParticipants(world);
          discardMechanics('response-flight');
        }
        if (decision.status === 'route' || decision.status === 'stop') {
          yield* materialize();
          const changesBeforeMove = captureStateChanges(world),
            manifestBeforeMove = world.moduleManifest.revision;
          const transition =
            decision.status === 'route'
              ? nativeMovementTransition(
                  world,
                  id,
                  decision.route,
                  'escape',
                  Object.isFrozen(original),
                )
              : executeCommand(
                  world,
                  { id: `native-stop-${world.nextId}`, actorId: id, type: 'cancel' },
                  { nativeController: true },
                );
          const inDraft = transition.world === world;
          if (!inDraft) {
            world = workingNativeWorld(completedNativeWorld(transition.world));
            participants = nativeParticipants(world);
          }
          events.push(...transition.events);
          absorbConstructionPermissionBatch(constructionBatch, transition);
          if (!transition.outcome.ok) {
            const current = entityGet(world.entities, id)!,
              episode = current.animal?.episode;
            const profile = episode && nativeResponseProfile(world, episode.profilePin);
            if (episode && profile) {
              episode.mode = 'blocked';
              episode.reviewAt = world.simTime + profile.blockedReviewSeconds;
              episode.blocked = { reason: transition.outcome.code, basis: 'movement-admission' };
              delete episode.proposal;
              recordAnimalClockWrite(world, id);
            }
          }
          if (inDraft && transition.outcome.ok)
            localizeState(changesBeforeMove, manifestBeforeMove);
          else discardMechanics('response-move');
        }
      }
      // Due restoration and genuine immediate contacts share this current boundary.
      // Neither requires a synthetic positive clock tick.
      const poseChanged = settleLocalPoses(world, participants.projectileBodies, events);
      const projectileChanged = settleProjectiles(world, events);
      if (poseChanged || projectileChanged) {
        discardMechanics('projectile');
        participants = nativeParticipants(world);
      }
      if (
        (perceiving !== undefined && perceivers() !== perceiving) ||
        participants.actors.some((id) => {
          const due = nextPerceptionWorkAt(world, id);
          return due !== undefined && due <= world.simTime;
        })
      ) {
        const preparation = observationPreparation();
        const observedActors = yield* updateEncounters(
          world,
          before,
          events,
          participants.actors,
          false,
          preparation.beforeMeasurement,
        );
        reconcileOutings(world, events, {
          companyObserved: true,
          observedActors,
          baseline: outingBaseline,
        });
        outingBaseline = original;
        reconcileCompacts(world, events);
        preparation.complete();
        before = snapshotEncounters(world);
      }
      if (navigationBlocked(world, participants.actors, options.nativeRefuges, constructionBatch))
        break;
      const intervalState = mechanicalRevision(world);
      if (mechanics && localChanges) {
        countDomainWork('nativeLocalForecasts');
        // Changed bodies/capabilities/actions can alter reachable sensing envelopes.
        // Rebuild that global physical bound; only unrelated rule calculations are local.
        const travelFor = motionTravelBounds(
          world,
          selectedTimeRules(world).idleHorizonSeconds,
          participants.actors,
          participants.ambient,
        );
        const refined = refineNativeInterval(
          world,
          localChanges,
          participants,
          mechanics.status,
          travelFor,
          prepareParticipantStatus,
        );
        const privateWalkers =
          refined &&
          new Set([
            ...[...mechanics.interval.privateWalkers].filter((id) => !localChanges!.has(id)),
            ...refined.privateWalkers,
          ]);
        mechanics = refined && {
          ...mechanics,
          interval: { ...mechanics.interval, privateWalkers: privateWalkers! },
          motionIds: [
            ...new Set([
              ...participants.ambientMovers,
              ...privateWalkers!,
              ...participants.actors.filter(
                (id) => entityGet(world.entities, id)?.actor?.action?.strikeMotion,
              ),
            ]),
          ].sort((a, b) => a.localeCompare(b)),
          actionCandidates: participants.actors.filter(
            (id) =>
              mechanics!.reactiveActors.includes(id) ||
              !!entityGet(world.entities, id)?.actor?.action,
          ),
          coarseWork: coarseWorkCandidates(
            world,
            participants.actors,
            participants.ambient,
            Math.min(refined.seconds, mechanics.remainingSeconds),
          ),
          travelFor,
          status: refined.status,
          statusIntegration: prepareIntegration(refined.status, mechanics.interval.drains),
          ...(refined.seconds < mechanics.remainingSeconds
            ? { remainingSeconds: refined.seconds, endsAt: refined.endsAt }
            : {}),
        };
        if (mechanics)
          for (const id of mechanics.interval.privateWalkers) {
            const action = entityGet(world.entities, id)!.actor!.action!;
            const travel = mechanics.travelFor(id);
            action.motionSampleRemainingMetres = Math.min(
              action.motionSampleRemainingMetres ?? travel,
              travel,
            );
          }
        forgetCrossings(crossings, localChanges);
      }
      localChanges = undefined;
      if (!mechanics) {
        countDomainWork('nativeForecasts');
        yield* materialize();
        // Keep supported earned arithmetic through prediction; unsupported effects and
        // changed cohorts still settle through the existing numeric/work mutation owners.
        reconcileCrossings(world, participants.actors, participants.ambient, crossings);
        const status = statusIds.flatMap(prepareParticipantStatus);
        const travelFor = motionTravelBounds(
          world,
          selectedTimeRules(world).idleHorizonSeconds,
          participants.actors,
          participants.ambient,
        );
        const interval = nativeInterval(
          world,
          selectedTimeRules(world).idleHorizonSeconds,
          participants.actors,
          participants.ambient,
          statusIds,
          status,
          travelFor,
          (id, rates) => retainedStatus.deadline(world, entityGet(world.entities, id)!, rates),
          participants.remains,
        );
        // Only already-urgent native responders and plans can reconsider between known
        // thresholds. Others keep integrating values without repeating decision work.
        const actionCandidates: string[] = [];
        const reactiveActors = participants.actors.filter((id) => {
          countDomainWork('nativeActionCandidatesPrepared');
          const actor = entityGet(world.entities, id)?.actor;
          const reactive = nativeActorReactive(world, id);
          // New commands and automatic action activation invalidate this forecast. Keep
          // responders too; this ID list never authorizes action execution.
          // docs/projects/performance-overhaul/simulation.md#pf1712--active-participants-and-absolute-deadlines
          if (actor?.action || reactive) actionCandidates.push(id);
          return reactive;
        });
        const burningCandidates = participants.heatSources.filter((id) => {
          countDomainWork('nativeFireCandidatesPrepared');
          return entityGet(world.entities, id)?.heat?.lit;
        });
        // Restore sampling progress, not stale rates. A newly derived earlier bound wins;
        // only the retained remainder can carry its own exact ending clock value.
        // docs/simulation-time.md#native-interval-contract
        const savedInterval = world.nativeInterval;
        const retainEnd = savedInterval && savedInterval.remainingSeconds < interval.seconds;
        mechanics = {
          remainingSeconds: Math.min(interval.seconds, savedInterval?.remainingSeconds ?? Infinity),
          endsAt: retainEnd ? savedInterval.endsAt : interval.endsAt,
          interval,
          status,
          statusIntegration: prepareIntegration(status, interval.drains),
          travelFor,
          reactiveActors,
          actionCandidates,
          burningCandidates,
          coarseWork: coarseWorkCandidates(
            world,
            participants.actors,
            participants.ambient,
            interval.seconds,
          ),
          motionIds: [
            ...new Set([
              ...participants.ambientMovers,
              ...interval.privateWalkers,
              ...participants.actors.filter(
                (id) => entityGet(world.entities, id)?.actor?.action?.strikeMotion,
              ),
            ]),
          ].sort((a, b) => a.localeCompare(b)),
          deferRates:
            !interval.serialClamps &&
            !interval.requiresImmediateIntegration &&
            participants.actors.every(
              (id) => entityGet(world.entities, id)?.actor?.action?.type !== 'replenish',
            ),
          referenced: crossStatusReferences(world, statusIds, status),
        };
        for (const id of interval.privateWalkers) {
          const action = entityGet(world.entities, id)!.actor!.action!;
          const travel = travelFor(id);
          action.motionSampleRemainingMetres = savedInterval
            ? Math.min(action.motionSampleRemainingMetres ?? travel, travel)
            : travel;
        }
        delete world.nativeInterval;
      }
      // Review/admission may renew a private clock earlier than the retained
      // physical forecast. Consume that existing dirty feed before choosing a slice.
      wanderQueue.synchronize(world, participants.animals);
      const { travelFor } = mechanics;
      const privateReviewAt = Math.min(
        nextTerritorialReview(world, participants.territorial),
        wanderQueue.nextChoiceAt(world.simTime),
      );
      const inputSeconds = playerInputBoundary(
        world,
        options.playerInputs ?? [],
        nativeMotionInterval(
          world,
          Math.min(remaining, mechanics.remainingSeconds, privateReviewAt - world.simTime),
          mechanics.motionIds,
          travelFor,
          mechanics.interval.privateWalkers,
        ),
        travelFor,
      );
      const steering = preparePlayerSteering(world, options.playerInputs ?? [], inputSeconds);
      const projectileIds = Object.keys(world.projectiles ?? {}),
        movementActionIds = mechanics.actionCandidates;
      let motionSeconds = -1,
        executedMotion = new Map<string, import('./flight.js').MotionTrack[]>();
      // All physical observers share the same sequential placement forecast. A
      // shorter interval can leave an earlier blocker closer to its follower, so
      // only a genuinely changed duration needs another disposable preparation.
      // docs/projects/action-execution-and-skill-expression-tech-design.md#work-model-and-reuse
      const movementAt = (span: number) => {
        if (span !== motionSeconds) {
          motionSeconds = span;
          executedMotion =
            steering.size || projectileIds.length
              ? intervalMovementTracks(world, span, steering, inputSeconds, movementActionIds)
              : new Map();
        }
        return executedMotion;
      };
      let sensory = sensoryCrossingBound(
        world,
        inputSeconds,
        participants.actors,
        participants.ambient,
        crossings,
        movementAt(inputSeconds),
      );
      let seconds = sensory.seconds;
      let sensedSeconds = inputSeconds;
      for (const id of mechanics.actionCandidates) {
        const action = entityGet(world.entities, id)?.actor?.action;
        if (action?.stage === 'working' && action.assemblyPhase)
          seconds = Math.min(seconds, Math.max(TIME_EPSILON, assemblyWorkBoundary(action)));
      }
      const contributionAt = nextContributionDeadline(constructionBatch);
      seconds = localPoseBoundary(
        world,
        participants.projectileBodies,
        Math.min(weatherBoundary(world, seconds), contributionAt - world.simTime),
      );
      const projectileBodies = projectileIds.length
        ? captureProjectileBodies(world, participants.projectileBodies)
        : undefined;
      if (projectileBodies || steering.size) {
        let includePassages = true;
        for (;;) {
          const motion = movementAt(seconds),
            sensoryBound =
              seconds === sensedSeconds
                ? seconds
                : (sensory = sensoryCrossingBound(
                    world,
                    seconds,
                    participants.actors,
                    participants.ambient,
                    crossings,
                    motion,
                  )).seconds,
            projectileBound = projectileBodies
              ? projectileBoundary(
                  world,
                  projectileBodies,
                  projectileIds,
                  seconds,
                  motion,
                  includePassages,
                )
              : seconds,
            bound = Math.min(sensoryBound, projectileBound);
          sensedSeconds = seconds;
          includePassages = false;
          if (bound >= seconds) break;
          if (projectileBound < seconds) countDomainWork('projectileForecastRefinements');
          const refinement = seconds - bound;
          seconds = bound;
          // Repeated roots can differ below one representable world-clock step.
          // Current-time spatial settlement already encloses this numerical residue.
          if (
            seconds === 0 ||
            refinement <= 16 * Number.EPSILON * Math.max(1, world.simTime, seconds)
          )
            break;
        }
      }
      const aimMotion = captureAimMotion(
        world,
        mechanics.actionCandidates,
        seconds,
        movementAt(seconds),
      );
      const materialExposure = captureMaterialExposure(world);
      // Fixed contributions become ineffective at the endpoint. Their release grants only
      // future movement, never movement over the interval they restricted.
      // docs/simulation-time.md#native-interval-contract
      const movementRestricted = new Set(
        statusIds.filter((id) =>
          capabilityBlocked(world, entityGet(world.entities, id), 'locomotion'),
        ),
      );
      const working = new Map<string, string>(),
        approaching: string[] = [];
      for (const id of mechanics.actionCandidates) {
        countDomainWork('nativeSliceActorsVisited');
        const entity = entityGet(world.entities, id),
          action = entity?.actor?.action;
        if (!entity?.actor?.alive || entity.actor.incapacitated || !action) continue;
        const restricted = movementRestricted.has(id);
        if (
          action.stage === 'working' &&
          (!restricted || action.type === 'status-effect' || action.type === 'pickup')
        )
          working.set(id, action.id);
        // Following may switch from holding to walking without a meter changing.
        // Read its current action rather than caching that cheap fact behind notifications.
        if (actionHasMotion(action) && !restricted) approaching.push(id);
      }
      // Fires burn for the state they had when this slice began: one lit by work finishing
      // at the endpoint gained no burn, and one put out at the endpoint burned throughout.
      const burning = new Set(
        mechanics.burningCandidates.filter((id) => entityGet(world.entities, id)?.heat?.lit),
      );
      // advanceAnimal(0) already reconciled unblocked animals during this exact start
      // phase. Reuse only its unchanged forecast; any intervening status reconciliation,
      // command or new prediction needs the complete current eligibility pass.
      const wanderingClocks =
        mechanics === animalEligibilityMechanics ? blockedAnimalClocks : participants.animals;
      if (wanderingClocks)
        for (const id of wanderingClocks)
          reconcileAnimalWander(world, entityGet(world.entities, id)!);
      wanderQueue.synchronize(world, participants.animals);
      // Reaching the interval's stored deadline lands on it exactly (PF13.16).
      const landing = mechanics.endsAt !== undefined && seconds >= mechanics.remainingSeconds;
      const reviewLanding = seconds >= privateReviewAt - world.simTime;
      let endpoint = landing
        ? mechanics.endsAt
        : reviewLanding
          ? privateReviewAt
          : seconds === contributionAt - world.simTime
            ? contributionAt
            : sensory.endsAt !== undefined && seconds === sensory.endsAt - world.simTime
              ? sensory.endsAt
              : undefined;
      // Finish the caller's requested cut exactly. Repeated duration subtraction
      // must not drift the world clock past its requested endpoint by an ulp.
      if (seconds >= remaining && (endpoint === undefined || endpoint >= requestedEnd))
        endpoint = requestedEnd;
      if (endpoint !== undefined) seconds = endpoint - world.simTime;
      if (animalWanderNeedsCountdown(world))
        for (const id of participants.animals)
          advanceAnimalWanderClock(entityGet(world.entities, id)!, seconds);
      world.simTime = endpoint ?? world.simTime + seconds;
      expireSensoryAwareness(world);
      for (const id of wanderQueue.acousticDueIds(world)) {
        const animal = entityGet(world.entities, id);
        if (animal) expireNativeAcousticPatterns(world, animal);
      }
      // The absolute requested cut is the clock authority. Repeated subtraction can
      // leave a positive residue after the world already reached that exact cut,
      // causing zero-clock slices to repeat contact/sensing work until admission fails.
      remaining = Math.max(0, requestedEnd - world.simTime);
      settleDetectionSupport(world);
      mechanics.remainingSeconds = landing ? 0 : Math.max(0, mechanics.remainingSeconds - seconds);
      motionSlices++;
      countDomainWork('nativeMotionSlices');
      slicesSinceBoundary++;
      const beforeMovementEffects = events.length;
      const sliceChanges = captureStateChanges(world),
        sliceManifest = world.moduleManifest.revision;
      let quietNativeMove = false;
      // Independent static segment proofs can share the existing bounded geometry
      // executor. Current action, body, geometry, territory and occupied bodies are
      // still checked by the movement owner when each actor actually moves.
      let walkingQueries: WalkingSegment[] = [];
      const prepareWalking = function* (): Generator<void | GeometryBatch> {
        if (walkingQueries.length < 32) {
          walkingQueries = [];
          return;
        }
        const batch = prepareWalkingBatch(spatialMap(world), walkingQueries);
        walkingQueries = [];
        if (batch) {
          yield batch;
          completeGeometryBatch(batch);
        }
      };
      for (const id of approaching) {
        const entity = entityGet(readOnlyDraftView(world.entities), id),
          action = entity?.actor?.action;
        if (!entity || action?.type !== 'move' || action.navigation || movementRestricted.has(id))
          continue;
        const start = supportedPosition(entity);
        if (!start) continue;
        let from: SurfacePoint = start,
          budget = nativeMovementSpeed(world, entity) * seconds;
        for (const stored of action.path) {
          const point = readOnlyDraftView(stored),
            span = distance(from, point);
          if (budget <= 0 && span > SPATIAL_LIMITS.epsilon) break;
          const to: SurfacePoint =
            span <= budget || span <= SPATIAL_LIMITS.epsilon
              ? point
              : { ...interpolate(from, point, budget / span), surfaceId: from.surfaceId };
          walkingQueries.push({ from, to, body: bodyProfile(entity) });
          if (walkingQueries.length === 128) yield* prepareWalking();
          budget -= span;
          from = to;
          if (budget < 0) break;
        }
      }
      yield* prepareWalking();
      // Move before endpoint effects: a shot/death at the end cannot cause earlier fleeing.
      for (const [id, prepared] of steering) {
        const actor = entityGet(world.entities, id);
        if (actor && canSteer(world, actor) && !movementRestricted.has(id))
          moveAlongPath(
            world,
            actor,
            prepared.path,
            prepared.distance * (seconds / inputSeconds),
            true,
          );
      }
      for (const id of approaching) {
        if ((++cooperativeWork & 31) === 0) yield;
        const actor = entityGet(world.entities, id);
        if (
          actor?.actor?.alive &&
          !actor.actor.incapacitated &&
          actionHasMotion(actor.actor.action) &&
          !movementRestricted.has(id)
        ) {
          const action = actor.actor.action!;
          const from = mechanics.interval.privateWalkers.has(id)
            ? { ...worldPosition(actor) }
            : undefined;
          if (action.strikeMotion) advanceStrikeMotion(world, actor, seconds, events);
          else
            advanceAction(world, actor, seconds, events, constructionBatch, options.playerInputs);
          if (from && actor.actor.action?.id === action.id) {
            const limit = travelFor(id);
            const left =
              Math.min(action.motionSampleRemainingMetres ?? limit, limit) -
              distance3D(from, worldPosition(actor));
            action.motionSampleRemainingMetres =
              left > 8 * Number.EPSILON * Math.max(1, limit) ? left : limit;
          }
        }
      }
      let movementEffects = events.length !== beforeMovementEffects;
      // Non-emitting, bounded 0.4 m wander impulses retain their local timer remainder.
      // Order due RNG draws by deadline then identity, independently of callback chunk size.
      // Whole-second timers often fall due together; compare them at TIME_EPSILON resolution so
      // the floating-point residue of how elapsed time was sliced cannot reorder their draws.
      const wanderers = wanderQueue.due(world, seconds).filter((id) => {
        const e = entityGet(world.entities, id);
        return (
          e?.animal &&
          !e.threat &&
          e.actor?.alive &&
          !e.actor.incapacitated &&
          !e.actor.action &&
          !e.spatial.flight &&
          e.spatial.fallVelocity === undefined &&
          !e.animal.episode &&
          !e.animal.foraging &&
          !movementRestricted.has(id) &&
          animalWanderRemaining(world, e)! <= TIME_EPSILON
        );
      });
      const wandered = new Set(wanderers);
      for (const id of wanderers) {
        if ((++cooperativeWork & 31) === 0) yield;
        const route = nativeWanderRoute(world, entityGet(world.entities, id)!);
        if (!route) continue;
        yield* materialize();
        const transition = nativeMovementTransition(
          world,
          id,
          route,
          'travel',
          Object.isFrozen(original),
        );
        if (transition.world !== world) {
          world = workingNativeWorld(completedNativeWorld(transition.world));
          participants = nativeParticipants(world);
          movementEffects = true;
        } else quietNativeMove = true;
        events.push(...transition.events);
        absorbConstructionPermissionBatch(constructionBatch, transition);
      }
      occupancy = undefined;
      // Wandering already used the due queue, and a quiet grounded animal has no flight
      // or fleeing time to integrate. Keep all movers after an occurrence during approach:
      // its effects may change an animal which was quiet when the forecast was captured.
      const ambientMovingCandidates = movementEffects
        ? participants.ambientMovers
        : (mechanics.ambientMovingCandidates ?? participants.ambientMovers);
      // Capture during the already required first landing pass. A separate scan at
      // every forecast would make a busy animal cohort pay more selection work.
      const preparedMovers: string[] | undefined = mechanics.ambientMovingCandidates
        ? undefined
        : [];
      const landings = new Set(
        ambientMovingCandidates.filter((id) => {
          const entity = entityGet(world.entities, id)!;
          if (preparedMovers) {
            countDomainWork('nativeAmbientCandidatesPrepared');
            if (
              entity.spatial.flight ||
              entity.spatial.fallVelocity !== undefined ||
              entity.animal?.episode ||
              entity.actor?.action
            )
              preparedMovers.push(id);
          }
          return landingDue(world, entity, seconds);
        }),
      );
      if (preparedMovers) mechanics.ambientMovingCandidates = preparedMovers;
      const movementOrder = [
        ...ambientMovingCandidates.filter((id) => !landings.has(id)),
        ...landings,
      ];
      for (const id of movementOrder) {
        countDomainWork('nativeAmbientMoversVisited');
        if ((++cooperativeWork & 31) === 0) yield;
        const entity = entityGet(world.entities, id);
        if (!entity) continue;
        if (!movementRestricted.has(id)) {
          advanceFlight(world, entity, seconds, events, landingOccupancy, deferFlight);
          reconcileAnimalWander(world, entity);
        }
        trackOccupancy(entity);
      }
      yield* integrateMaterialExposure(world, materialExposure, seconds, events);
      const flightSources = flushFlight();
      const movedWithOccurrences = flightSources.length > 0;
      observeAimMotion(world, aimMotion);
      const beforeEffects = events.length;
      // Work that ends or changes phase in this slice has effects (a hit, a meal, a completion);
      // pending rates must reach every entity before them. Status-effect work such as sleep is
      // open-ended: its conditions end it at a predicted boundary. A remainder the loop would
      // discard as floating-point residue is the interval's end, not a reason to defer.
      const contributionDue = contributionAt <= world.simTime;
      const workEnds =
        contributionDue ||
        [...working].some(([id, actionId]) => {
          const action = entityGet(world.entities, id)?.actor?.action;
          return (
            action?.id === actionId &&
            action.type !== 'follow' &&
            action.type !== 'status-effect' &&
            (action.assemblyPhase
              ? assemblyWorkBoundary(action)
              : action.remainingSeconds - (coarseElapsed.get(id)?.seconds ?? 0)) <=
              seconds + TIME_EPSILON
          );
        });
      const deferred =
        mechanics.deferRates &&
        mechanics.remainingSeconds > TIME_EPSILON &&
        !workEnds &&
        !movementEffects &&
        !movedWithOccurrences &&
        !projectileIds.length &&
        mechanicalRevision(world) === intervalState;
      // Time deferred from earlier slices is applied for everyone before this endpoint's work, so
      // a death or other effect there cannot erase it. (This slice keeps main's per-actor order.)
      if (!deferred) yield* materialize();
      else pendingSeconds += seconds;
      pendingMechanics = mechanics;
      for (const id of participants.plannedActors)
        reconcileActivityControl(
          world,
          id,
          entityGet(world.entities, id)?.actor?.agency.plan,
          seconds,
        );
      if (contributionDue && expireConstructionContributions(world, constructionBatch))
        reconcileConstructionAuthority(world, constructionBatch.permissions);
      yield* integrateEndpoint(
        world,
        participants,
        mechanics,
        deferred ? 0 : seconds,
        events,
        constructionBatch,
        {
          seconds,
          working,
          burning,
          playerInputs: options.playerInputs,
          deferProgress: (id, action, elapsed) => {
            const actor = entityGet(world.entities, id)!;
            if (
              mechanics?.coarseWork.get(id) !== action.id ||
              capabilityBlocked(world, actor, 'actions') ||
              capabilityBlocked(world, actor, 'locomotion') ||
              workEnds
            ) {
              materializeCoarse();
              return false;
            }
            const previous = coarseElapsed.get(id);
            coarseElapsed.set(id, {
              actionId: action.id,
              seconds: (previous?.seconds ?? 0) + elapsed,
            });
            countDomainWork('nativeCoarseActionCallsAvoided');
            return true;
          },
        },
      );
      settleLocalPoses(world, participants.projectileBodies, events);
      advanceProjectiles(world, projectileBodies ?? new Map(), projectileIds, seconds, events);
      if (
        events
          .slice(beforeEffects)
          .some((event) => ['death', 'player-death', 'departed'].includes(event.type))
      )
        participants = nativeParticipants(world);
      if (!deferred)
        for (const id of statusIds) {
          const entity = entityGet(world.entities, id);
          if (entity) retainedStatus.reconcile(world, entity, events);
        }
      // Arrival starts new work now; only work already active at the start receives elapsed time.
      // That work starts silently, so the next prediction must bound its completion (PF13.16).
      let startedWork = false;
      for (const id of mechanics.actionCandidates) {
        const actor = entityGet(world.entities, id);
        if (
          actor?.actor?.alive &&
          !actor.actor.incapacitated &&
          actor.actor.action?.stage === 'approaching' &&
          !capabilityBlocked(world, actor, 'locomotion')
        ) {
          advanceAction(world, actor, 0, events, constructionBatch, options.playerInputs);
          // advanceAction mutates the action; read its stage afresh.
          const stage: string | undefined = entityGet(world.entities, id)?.actor?.action?.stage;
          if (stage === 'working') observeNativeAttackPreparation(world, actor, events);
          startedWork ||= stage === 'working';
        }
      }
      const eligibilityChanges = takeNativeChanges(world, wanderEligibilityConsumer);
      // A time-only restriction expiry still revisits all eligibility at its exact
      // boundary. Between deadlines only actual changed animals need reconciliation.
      for (const id of mechanics.remainingSeconds > TIME_EPSILON && eligibilityChanges
        ? eligibilityChanges
        : participants.animals) {
        const entity = entityGet(world.entities, id);
        if (entity?.animal) reconcileAnimalWander(world, entity);
      }
      wanderQueue.synchronize(world, participants.animals);
      reconcileResourceReservations(world);
      reconcileItemOffers(world, events);
      advanceAppraisals(world, events);
      if (advanceRemains(world, participants.remains, events))
        participants = nativeParticipants(world);
      const sharedBoundary =
        mechanics.remainingSeconds === 0 ||
        movementEffects ||
        events.length !== beforeEffects ||
        mechanicalRevision(world) !== intervalState;
      if (sharedBoundary) {
        countDomainWork('nativeSharedBoundaries');
        if (mechanics.remainingSeconds === 0)
          for (const cause of mechanics.interval.endingCauses) {
            countDomainWork(
              cause.kind === 'participant'
                ? 'nativeParticipantDeadlineCauses'
                : 'nativeSharedDeadlineCauses',
            );
            countDomainWork(`nativeDeadline:${cause.reason}`);
          }
        if (domainCountersEnabled())
          countDomainWork(
            mechanics.remainingSeconds === 0
              ? 'nativeBoundaryDeadline'
              : movementEffects
                ? 'nativeBoundaryMovementEffects'
                : events.length !== beforeEffects
                  ? 'nativeBoundaryEvents'
                  : 'nativeBoundaryState',
          );
      }
      const completedInterval = sharedBoundary || slicesSinceBoundary === 32;
      if (completedInterval) {
        intervals++;
        slicesSinceBoundary = 0;
      }
      if (sharedBoundary || startedWork || workEnds) {
        // A quiet native walk changes local action timing, not every participant's
        // rates. The existing dependency classifier still falls back for coupled,
        // foreign, reactive or unknown writes; occurrences retain global handling.
        if (
          quietNativeMove &&
          !movementEffects &&
          events.length === beforeEffects &&
          !startedWork &&
          !workEnds &&
          mechanics.remainingSeconds > TIME_EPSILON
        )
          localizeState(sliceChanges, sliceManifest);
        else discardMechanics('endpoint');
      } else {
        if (mechanics.interval.privateWalkers.size) countDomainWork('nativeWalkingForecastReuses');
        localize(flightSources);
      }
      const preparation = observationPreparation();
      const observedActors = yield* updateEncounters(
        world,
        before,
        events,
        participants.actors,
        false,
        preparation.beforeMeasurement,
      );
      reconcileOutings(world, events, {
        companyObserved: true,
        observedActors,
        baseline: outingBaseline,
      });
      outingBaseline = original;
      reconcileCompacts(world, events);
      advanceCommitments(world, events);
      // Control-only waits must observe endpoint changes even when this advance
      // ends exactly at the deadline. Queue future work without granting it time.
      for (const id of participants.plannedActors) {
        const plan = entityGet(world.entities, id)?.actor?.agency.plan;
        reconcileActivityControl(world, id, plan);
        if (plan?.status === 'active' && plan.activity?.pending.at(-1)?.node.kind === 'wait') {
          const revision = plan.revision;
          readyPlanStep(world, id);
          if (plan.revision !== revision) discardMechanics('activity');
        }
      }
      preparation.complete();
      if (remaining > 0 && intervals < maxIntervals && motionSlices < 4096) {
        if (yield 'boundary') break;
        if (completedInterval && world.coachingEpisodes) {
          // A private interval must still end interrupted requests/observation before
          // another interval. Feedback actions already check their own episode.
          yield* materialize();
          const teachingState = mechanicalRevision(world);
          const teachingEvents = events.length;
          reconcileCoaching(world, events);
          advanceCommitments(world, events);
          if (mechanicalRevision(world) !== teachingState || events.length !== teachingEvents)
            discardMechanics('teaching');
        }
        before = snapshotEncounters(world);
      }
    }
    // Motion-rate time is integrated at publication. Certified exact numeric operations
    // may remain in their bounded immutable window; all current readers use that owner.
    // A pending local re-prediction cannot move later interval ends.
    yield* materialize();
    if (mechanics && mechanics.remainingSeconds > TIME_EPSILON)
      world.nativeInterval = {
        remainingSeconds: mechanics.remainingSeconds,
        ...(mechanics.endsAt === undefined ? {} : { endsAt: mechanics.endsAt }),
      };
    else delete world.nativeInterval;
    countDomainWork('nativePublications');
    const publicationState = mechanicalRevision(world);
    const publicationEvents = events.length;
    const result = finish(
      world,
      events,
      outcome(
        true,
        navigationBlocked(world, participants.actors, options.nativeRefuges, constructionBatch)
          ? 'navigation-pending'
          : remaining > 0
            ? 'advance-budget'
            : 'advanced',
        `Advanced ${world.simTime - original.simTime} simulation seconds in ${intervals + (slicesSinceBoundary ? 1 : 0)} intervals (${motionSlices} motion slices).`,
      ),
      () => {
        if (mechanicalRevision(world) !== publicationState || events.length !== publicationEvents) {
          countDomainWork('nativePublicationPreparationInvalidations');
          discardMechanics('publication');
        }
      },
    );
    if (Object.isFrozen(original)) {
      retainedStatus.retainParticipants(participants.statuses);
      // Continuation metadata belongs only to this completed immutable successor,
      // never a mutable result that could be edited before a later freeze.
      freezeWorld(result.world, { completedTransition: true });
      nativeContinuations.set(result.world, {
        valueHoldIdentity: options.nativeValueHolds,
        outingBaseline: outingBaseline ? new WeakRef(outingBaseline) : undefined,
        offerBaseline: offerBaseline ? new WeakRef(offerBaseline) : undefined,
        statusBaseline: statusBaseline ? new WeakRef(statusBaseline) : undefined,
        // A semantic endpoint cannot retain roster/deadline authority. Its reusable
        // operation objects still require the same full current checks on the next call.
        ...(mechanics
          ? { mechanics, participants, localChanges, wander: wanderQueue.snapshot() }
          : {}),
        statusIntegration,
        retainedStatus,
      });
    }
    return finishConstructionPermissionBatch(result, constructionBatch);
  } finally {
    releasePerceptionPreparation?.();
  }
}

const episodeMembership = new WeakMap<object, { people: string[]; objects: string[] }>();
/** Loss retires exactly the active bindings; the empty mapping keeps its existing meaning. */
function retirePerceptionEpisodes(world: WorldState, actorId: string): void {
  const ids = Object.keys(world.perceptionEpisodes?.[actorId] ?? {});
  if (!ids.length) return;
  const episodes = world.perceptionEpisodes![actorId]!;
  for (const id of ids) delete episodes[id];
  countDomainWork('episodeBindingsDeleted', ids.length);
}
/** A source-only change cannot justify remeasuring unrelated selected subjects.
 * The exposure owner widens unknown/observer/occluder input changes to all targets. */
function requestedDetailSubjects(
  world: WorldState,
  observerId: string,
  timing: RoutineObservation,
  changed: ReadonlySet<string> | undefined,
): Set<string> {
  const requested = new Set<string>();
  const state = world.perceptionEvidence?.[observerId];
  for (const entry of currentDetailedAttention(world, observerId)) {
    const contact = state && currentContactGet(state, entry.sourceId);
    if (
      timing.immediate ||
      timing.subjects?.has(entry.sourceId) ||
      entry.startedAt === world.simTime ||
      changed === undefined ||
      changed.has(entry.sourceId) ||
      !contact?.sight?.detail
    )
      requested.add(entry.sourceId);
  }
  return requested;
}
/** Positions stay fixed through broad → selection → detail and existing worker yields. */
function* updateEncounters(
  world: WorldState,
  original: EncounterBaseline,
  events: WorldEvent[],
  actorIds: readonly string[],
  initialize = false,
  beforeMeasurement?: () => Generator<void>,
): Generator<void | GeometryBatch, ReadonlySet<string>> {
  initializeSightContinuation(world);
  // Held attention consumes only its received facts. A real physical sample
  // first applies earned rates through their existing owner, without discarding
  // the unrelated mechanical forecast merely because a sense is due.
  if (
    beforeMeasurement &&
    actorIds.some((id) => {
      const observer = entityGet(readOnlyDraftView(world.entities), id);
      return (
        !!observer && routineObservationDue(world, observer, perceptionMeasurementWork(world, id))
      );
    })
  )
    yield* beforeMeasurement();
  const encounter = encounterEmitter(world, events);
  const placesChanged =
    original.places !== (isDraft(world.places) ? current(world.places) : world.places);
  let placeIndex: ReturnType<typeof placeLandmarkIndex> | undefined;
  // Loss of sensory/memory participation cannot retain a recognition grant.
  for (const id of actorIds) {
    const observer = entityGet(world.entities, id);
    beginPerceptionPhase(world, id);
    if (
      observer?.actor?.alive &&
      activelyParticipates(observer) &&
      visionRadius(world, observer) <= 0
    ) {
      endCurrentEvidence(
        world,
        id,
        'sight',
        normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
      );
      retirePerceptionEpisodes(world, id);
    }
    if (
      observer?.actor?.encounters &&
      (observer.actor.encounters.life !== (observer.actor.physicalLife ?? 0) ||
        !observer.actor.alive ||
        !activelyParticipates(observer) ||
        (observer.actor.encounters.nextAt !== undefined &&
          observer.actor.encounters.nextAt <= world.simTime))
    )
      expireCombatEncounters(world, observer);
    if (observer?.actor?.alive && hasMemory(observer) && activelyParticipates(observer)) continue;
    if (
      !observer?.actor?.alive ||
      !activelyParticipates(observer) ||
      (!hasMemory(observer) &&
        !(observer.actor.controller === 'native' && observer.animal?.episode))
    )
      endCurrentEvidence(world, id);
    if (world.visiblePeople?.[id]?.length) world.visiblePeople[id] = [];
    if (world.visibleObjects?.[id]?.length) world.visibleObjects[id] = [];
    if (Object.keys(world.visiblePlaces?.[id] ?? {}).length) world.visiblePlaces![id] = {};
    // Animals keep only actually seen acoustic-source continuity through their
    // native sight owner. Human-only view cleanup cannot re-arm repeat sounds.
    if (
      !observer?.actor?.alive ||
      !activelyParticipates(observer) ||
      observer.actor.controller !== 'native' ||
      !observer.animal
    )
      retirePerceptionEpisodes(world, id);
    if (observer?.actor && Object.keys(observer.actor.contacts ?? {}).length)
      observer.actor.contacts = {};
  }
  const routine = new Map<string, RoutineObservation>();
  const completedSight = new Map<string, 'broad' | 'detail'>();
  const sightRevision = world.sensory!.revision;
  let observationDue = false;
  for (const id of actorIds) {
    const observer = entityGet(world.entities, id);
    if (!observer) continue;
    const scheduled = sightScopeDue(world, observer);
    const routineTiming = takeRoutineObservation(
      world,
      observer,
      perceptionMeasurementWork(world, id),
    );
    // A fresh-world authoring cut requests its actual current sensory sample.
    // Ordinary advancement alone follows the selected recurring clock.
    const timing = initialize
      ? {
          ...routineTiming,
          sight: true,
          contact: true,
          sampledSight: true,
          sampledContact: true,
          detail: false,
          immediate: true,
        }
      : routineTiming;
    if (timing.geometry) countDomainWork('sightGeometryOpportunities');
    if (timing.subjects?.size) countDomainWork('sightRecognitionOpportunities');
    if (timing.sight)
      countDomainWork(timing.detail ? 'sightDetailOpportunities' : 'sightBroadOpportunities');
    if (!timing.sight) continuePerceptionWork(world, id);
    if (!timing.sight && !timing.contact) continue;
    routine.set(id, timing);
    if (timing.sight && !initialize && scheduled) {
      const policy = routineSensePolicy(world, observer).sight;
      if (policy?.mode === 'cadence' && (!timing.detail || !completedSight.has(policy.key)))
        completedSight.set(policy.key, scheduled);
    }
    observationDue ||= timing.sight || timing.contact;
  }
  if (!observationDue) return new Set();
  const frame = yield* prepareExposure(
    world,
    original,
    (entity) => motionReach(world, entity, 1),
    world.sensory,
    {
      ids: new Set(routine.keys()),
      capture: (id, affected) => {
        const timing = routine.get(id);
        if (!timing || (!timing.sight && !timing.contact)) return false;
        if (affected || timing.immediate || timing.detail || timing.sampledContact || placesChanged)
          return true;
        const observer = entityGet(readOnlyDraftView(world.entities), id)!;
        const encounterAt = observer.actor?.encounters?.nextAt;
        return (
          (encounterAt !== undefined && encounterAt <= world.simTime) ||
          (!!observer.animal?.episode && observer.animal.episode.reviewAt <= world.simTime) ||
          Object.values(observer.actor?.contacts ?? {}).some(
            (contact) => contact.detail === 'moving',
          )
        );
      },
    },
  );
  let exposureCompleted = false;
  try {
    for (const [id, timing] of routine)
      if (
        !initialize &&
        timing.sampledSight &&
        !timing.immediate &&
        !timing.subjects?.size &&
        !frame.affected.has(id)
      ) {
        timing.sight = false;
        // A clean physical scope skips sensing, not already-due interpretation
        // of held facts such as priority expiry or relation continuation.
        continuePerceptionWork(world, id);
      }
    const { maximumBodyHeight, maximumBodyRadius } = frame;
    const nativeSources = prepareNativeDangerSources(world, frame.sourceIds);
    const peoplePrepared = new Map<string, ReturnType<typeof frame.nearby>>();
    const detailedSubjects = new Map<string, Set<string>>();
    const nativePrepared = new Map<string, ReturnType<typeof frame.nearby>>();
    const rays: Generator<SightRay | undefined>[] = [];
    for (const actor of frame.observers) {
      const timing = routine.get(actor.id);
      if (!timing?.sight) continue;
      const radius = visionRadius(world, actor.entity);
      if (
        !radius ||
        (!timing.sampledSight &&
          !frame.affected.has(actor.id) &&
          !(actor.entity.animal?.episode && actor.entity.animal.episode.reviewAt <= world.simTime))
      )
        continue;
      let candidates: ReturnType<typeof frame.nearby>;
      if (timing.detail) {
        selectVisualAttention(world, actor.id);
        const selected = requestedDetailSubjects(
          world,
          actor.id,
          timing,
          frame.changedDetailTargets(actor.id),
        );
        detailedSubjects.set(actor.id, selected);
        countDomainWork('sightDetailTargetsRequested', selected.size);
        candidates = frame.selectedContacts(actor.position, radius + 2, selected);
        peoplePrepared.set(actor.id, candidates);
      } else if (actor.nativeResponse) {
        if (!actor.entity.animal?.episode) continue;
        const selected = nativeSources(actor.entity);
        candidates = selected
          ? frame.selectedContacts(actor.position, radius, selected)
          : frame.nearby(actor.position, radius, 'contact');
        nativePrepared.set(actor.id, candidates);
      } else {
        const changed = frame.changedPeople(actor.id);
        if (changed?.size === 0) continue;
        candidates = changed
          ? frame.selectedPeople(actor.position, radius + 2, changed)
          : frame.nearbySight(actor.id, actor.position, radius + 2);
        peoplePrepared.set(actor.id, candidates);
      }
      rays.push(
        (function* () {
          const prepareRay = sightPreparationQuery(world, actor.entity);
          for (const source of candidates) {
            if (
              source.id === actor.id ||
              source.assemblyId ||
              !source.alive ||
              (source.position.x - actor.position.x) ** 2 +
                (source.position.y - actor.position.y) ** 2 +
                (source.position.z - actor.position.z) ** 2 >
                radius ** 2
            ) {
              yield;
              continue;
            }
            yield prepareRay(source);
          }
        })(),
      );
    }
    // Round-robin preparation gives each observer bounded work before another turn.
    // All required answers complete before canonical evidence application; no delayed
    // world tick, dropped recipient or partial draft is exposed at these checkpoints.
    let requests: SightRay[] = [];
    const prepare = function* (): Generator<void | GeometryBatch> {
      const batch = prepareSightBatch(spatialMap(world), requests);
      requests = [];
      if (batch) {
        yield batch;
        completeGeometryBatch(batch);
      } else yield;
    };
    let visited = 0;
    while (rays.length) {
      for (let index = 0; index < rays.length; ) {
        let finished = false;
        for (let count = 0; count < 8; count++) {
          const next = rays[index]!.next();
          if (next.done) {
            finished = true;
            break;
          }
          if (next.value) requests.push(next.value);
          if (requests.length === 128) yield* prepare();
          // Cached/rejected candidates still consume preparation time. They must
          // not prevent an I/O checkpoint merely because they need no worker ray.
          if (++visited === 128) {
            visited = 0;
            yield;
          }
        }
        if (finished) rays.splice(index, 1);
        else index++;
      }
    }
    if (requests.length) yield* prepare();
    // A blocked observer still reconciles the loss of its visual episodes. Skipping the
    // observer here would let waking reuse an episode from before perception was lost.
    for (const actor of frame.observers) {
      const timing = routine.get(actor.id);
      if (!timing || (!timing.sight && !timing.contact)) continue;
      yield;
      const radius = visionRadius(world, actor.entity);
      if (actor.nativeResponse) {
        const episode = actor.entity.animal?.episode;
        const due = episode && episode.reviewAt <= world.simTime;
        if (timing.sight && (timing.sampledSight || frame.affected.has(actor.id) || due)) {
          if (!episode) {
            // Quiet native bodies only maintain already acquired acoustic sources.
            // No danger, human attention or full-body history consumer runs here.
            reconcileNativeExposure(world, entityGet(world.entities, actor.id)!);
            continue;
          }
          let candidates = nativePrepared.get(actor.id);
          if (!candidates) {
            const selected = nativeSources(actor.entity);
            candidates = selected
              ? frame.selectedContacts(actor.position, radius, selected)
              : frame.nearby(actor.position, radius, 'contact');
          }
          const subjects = candidates.flatMap(
            (source) => entityGet(world.entities, source.id) ?? [],
          );
          const detector = sensesFor(world, actor.entity).find(
            (sense) => sense.implementation === 'vision-geometry-v1',
          );
          if (detector) {
            const sees = visionQuery(world, actor.entity);
            reconcileVisualEvidence(
              world,
              entityGet(world.entities, actor.id)!,
              subjects.filter(
                (subject) =>
                  subject.id !== actor.id &&
                  sees({
                    id: subject.id,
                    position: worldPosition(subject),
                    height: effectiveBodyProfile(world, subject).height,
                  }),
              ),
              detector,
              normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
              frame.sourceToken,
              frame.publicAttributes,
            );
          }
          reconcileNativeExposure(world, entityGet(world.entities, actor.id)!, subjects);
        }
        continue;
      }
      const sees = visionQuery(world, actor.entity);
      const touch = sensesFor(world, actor.entity).find(
        (s) => s.implementation === 'body-contact-v1',
      );
      const touchRadius =
        Math.max(actor.radius + maximumBodyRadius, actor.height, maximumBodyHeight) +
        SPATIAL_LIMITS.epsilon;
      const contacts = Object.values(actor.entity.actor!.contacts ?? {});
      const movingContacts = contacts.some((contact) => contact.detail === 'moving');
      const blocked = capabilityBlocked(world, actor.entity, 'perception');
      const encounterDue = actor.entity.actor?.encounters?.nextAt;
      if (
        !frame.affected.has(actor.id) &&
        !(timing.sampledSight && timing.sight) &&
        !(timing.sampledContact && timing.contact) &&
        !movingContacts &&
        !placesChanged &&
        !(encounterDue !== undefined && encounterDue <= world.simTime)
      ) {
        countDomainWork('observersSkipped');
        continue;
      }
      countDomainWork('observersExamined');
      // Captured entities are read-only phase views; contact writes belong to the live draft.
      if (timing.contact && (touch || contacts.length))
        yield* updateContactEpisodes(
          world,
          original.positions,
          entityGet(world.entities, actor.id)!,
          events,
          () => frame.nearby(actor.position, touchRadius, 'contact'),
        );
      if (!timing.sight) continue;
      if (radius === 0 || blocked) {
        endCurrentEvidence(
          world,
          actor.id,
          'sight',
          normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
        );
        if (world.visiblePeople?.[actor.id]?.length) world.visiblePeople[actor.id] = [];
        if (world.visibleObjects?.[actor.id]?.length) world.visibleObjects[actor.id] = [];
        if (Object.keys(world.visiblePlaces?.[actor.id] ?? {}).length)
          world.visiblePlaces![actor.id] = {};
        retirePerceptionEpisodes(world, actor.id);
        reconcileCombatSight(world, entityGet(world.entities, actor.id)!, [], events);
        continue;
      }
      if (timing.detail) {
        const selected =
          detailedSubjects.get(actor.id) ??
          requestedDetailSubjects(world, actor.id, timing, frame.changedDetailTargets(actor.id));
        const measured = [...selected].flatMap((id) => {
          const source = entityGet(readOnlyDraftView(world.entities), id);
          return source &&
            source.placement?.mode === 'world' &&
            sees({
              id,
              position: worldPosition(source),
              height: effectiveBodyProfile(world, source).height,
            })
            ? [readOnlyDraftView(source)]
            : [];
        });
        const visible = new Set(measured.map((source) => source.id));
        const lost = [...selected].filter((id) => !visible.has(id));
        if (lost.length) {
          const removed = new Set(lost);
          if (world.visiblePeople?.[actor.id])
            world.visiblePeople[actor.id] = world.visiblePeople[actor.id]!.filter(
              (id) => !removed.has(id),
            );
          if (world.visibleObjects?.[actor.id])
            world.visibleObjects[actor.id] = world.visibleObjects[actor.id]!.filter(
              (id) => !removed.has(id),
            );
          const episodes = world.perceptionEpisodes?.[actor.id];
          if (episodes) for (const id of lost) delete episodes[id];
        }
        const detector = sensesFor(world, actor.entity).find(
          (sense) => sense.implementation === 'vision-geometry-v1',
        );
        const receiving = detector ? beginCurrentReception(world, actor.id) : undefined;
        try {
          if (detector)
            reconcileVisualEvidence(
              world,
              entityGet(world.entities, actor.id)!,
              measured,
              detector,
              normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
              frame.sourceToken,
              frame.publicAttributes,
              selected,
              frame.sourceDetailsToken,
              undefined,
              {
                phase: 'detail',
                deferCompletion: true,
                sourcePresentation: frame.sourcePresentation,
              },
            );
          finishVisualReception(world, actor.id);
          receiving?.finish();
        } finally {
          receiving?.abort();
        }
        reconcileCombatSight(
          world,
          entityGet(world.entities, actor.id)!,
          world.visiblePeople?.[actor.id] ?? [],
          events,
        );
        continue;
      }
      const previous = original.visiblePeople?.[actor.id] ?? [];
      // A due sample refreshes received evidence below; it does not invalidate an
      // exact unchanged physical relation. Unknown dependencies still return undefined.
      const changedPeople = frame.changedPeople(actor.id);
      let seen: string[];
      if (changedPeople?.size === 0) {
        countDomainWork('sensoryPairReuseObservers');
        seen = previous;
      } else if (changedPeople) {
        countDomainWork('sensoryPairReuseObservers');
        const retained = previous.filter((id) => !changedPeople.has(id));
        const candidates =
          peoplePrepared.get(actor.id) ??
          frame.selectedPeople(actor.position, radius + 2, changedPeople);
        countDomainWork('sensoryPairsRetested', candidates.length);
        seen = frame.orderPeople([
          ...retained,
          ...candidates.filter((e) => e.id !== actor.id && e.alive && sees(e)).map((e) => e.id),
        ]);
      } else {
        const candidates =
          peoplePrepared.get(actor.id) ?? frame.nearbySight(actor.id, actor.position, radius + 2);
        countDomainWork('sensoryPairsRetested', candidates.length);
        seen = candidates.filter((e) => e.id !== actor.id && e.alive && sees(e)).map((e) => e.id);
      }
      let objectIds =
        !frame.objectsChanged(actor.id) && original.visibleObjects?.[actor.id]
          ? original.visibleObjects[actor.id]!
          : frame
              .nearby(actor.position, radius, 'objects')
              .filter(sees)
              .map((e) => e.id);
      const previousObjects = original.visibleObjects?.[actor.id];
      const samePeople =
        seen.length === previous.length && seen.every((id, i) => id === previous[i]);
      const sameObjects =
        !!previousObjects &&
        (objectIds === previousObjects ||
          (objectIds.length === previousObjects.length &&
            objectIds.every((id, i) => id === previousObjects[i])));
      if (samePeople) seen = previous;
      if (sameObjects) objectIds = previousObjects!;
      placeIndex ??= placeLandmarkIndex(world.places);
      const places = exposedPlaces(world, actor.entity, objectIds, placeIndex);
      const previousPlaces = original.visiblePlaces?.[actor.id] ?? {};
      if (
        places.some((place) => previousPlaces[place.id] !== place.revision) ||
        places.length !== Object.keys(previousPlaces).length
      ) {
        const exposure: Record<string, number> = ((world.visiblePlaces ??= {})[actor.id] = {});
        for (const place of places) {
          exposure[place.id] = place.revision;
          if (previousPlaces[place.id] === place.revision) continue;
          acquireExposure(
            world,
            events,
            actor.entity,
            place.landmarkId,
            {
              kind: 'place',
              id: place.id,
              revision: place.revision,
              label: place.label,
              description: place.description,
              point: { ...place.point },
              locationLabel:
                surfaceById(spatialMap(world), place.point.surfaceId)?.name ?? 'Observed support',
              landmarkId: place.landmarkId,
              ...(place.mechanismFields ? { mechanismFields: place.mechanismFields } : {}),
            },
            place.exposure.importance,
          );
          yield;
        }
      }
      // Persistent exposure episodes do not imply identity recognition across a disappearance;
      // a return within the linger window is the same episode. docs/knowledge.md#subject-binding
      const lingering = (id: string) => recentExposureEpisode(world, actor.id, id);
      const priorEpisodes = original.perceptionEpisodes?.[actor.id] ?? {};
      const certified = Object.isFrozen(priorEpisodes)
        ? episodeMembership.get(priorEpisodes)
        : undefined;
      if (certified?.people !== seen || certified.objects !== objectIds) {
        const exposed = [...seen, ...objectIds];
        const membership = new Set(exposed);
        const removed = Object.keys(priorEpisodes).filter((id) => !membership.has(id));
        const added = exposed.filter((id) => !priorEpisodes[id]);
        if (removed.length || added.length) {
          // Compare immutable membership before obtaining the draft. Continuing bindings are
          // neither reconstructed nor reassigned. New identities retain exposed-array order.
          // docs/projects/parallel-batch-01-playable-week/simulation-performance.md#2-update-sighting-identity-mappings-by-difference--6-hours
          const episodes = ((world.perceptionEpisodes ??= {})[actor.id] ??= {});
          for (const id of removed) delete episodes[id];
          for (const id of added) {
            episodes[id] = priorEpisodes[id] ?? lingering(id) ?? perceptionEpisodeId(world, id);
          }
          countDomainWork('episodeBindingsAssigned', added.length);
          countDomainWork('episodeBindingsInserted', added.length);
          countDomainWork('episodeBindingsDeleted', removed.length);
        } else if (Object.isFrozen(priorEpisodes))
          episodeMembership.set(priorEpisodes, { people: seen, objects: objectIds });
      }
      const personallyChangedFeatures = new Map<string, string>();
      const vision = sensesFor(world, actor.entity).find(
        (sense) => sense.implementation === 'vision-geometry-v1',
      );
      const receiving = vision ? beginCurrentReception(world, actor.id) : undefined;
      try {
        if (vision)
          reconcileVisualEvidence(
            world,
            entityGet(world.entities, actor.id)!,
            [...seen, ...objectIds].flatMap((id) => {
              const source = entityGet(readOnlyDraftView(world.entities), id);
              return source ? [readOnlyDraftView(source)] : [];
            }),
            vision,
            normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
            frame.sourceToken,
            frame.publicAttributes,
            undefined,
            frame.sourceDetailsToken,
            (id, before, after) => {
              const detail = selectedOutwardBodyNotice(world, before, after);
              if (detail) personallyChangedFeatures.set(id, detail);
            },
            { phase: 'broad', deferCompletion: true, sourcePresentation: frame.sourcePresentation },
          );
        if (vision) {
          const selected = requestedDetailSubjects(
            world,
            actor.id,
            timing,
            frame.changedDetailTargets(actor.id),
          );
          countDomainWork('sightDetailTargetsRequested', selected.size);
          const candidates = frame.selectedContacts(actor.position, radius + 2, selected);
          const prepareRay = sightPreparationQuery(world, actor.entity);
          for (const source of candidates) {
            const ray = prepareRay(source);
            if (ray) requests.push(ray);
            if (requests.length === 128) yield* prepare();
          }
          if (requests.length) yield* prepare();
          const measured = candidates
            .filter((source) => sees(source))
            .flatMap((source) => {
              const entity = entityGet(readOnlyDraftView(world.entities), source.id);
              return entity ? [readOnlyDraftView(entity)] : [];
            });
          reconcileVisualEvidence(
            world,
            entityGet(world.entities, actor.id)!,
            measured,
            vision,
            normalSpeedSeconds(world, SIGHTING_POLICY.episodeGraceSeconds),
            frame.sourceToken,
            frame.publicAttributes,
            selected,
            frame.sourceDetailsToken,
            undefined,
            {
              phase: 'detail',
              deferCompletion: true,
              sourcePresentation: frame.sourcePresentation,
            },
          );
          finishVisualReception(world, actor.id);
        }
        receiving?.finish();
      } finally {
        receiving?.abort();
      }
      for (const id of seen) {
        const detail = personallyChangedFeatures.get(id);
        if (detail) {
          countDomainWork('exposureDetails');
          encounter(actor.entity, id, SIGHTING_POLICY.changedBeing, detail);
        }
      }
      if (!original.visiblePeople?.[actor.id] || !samePeople)
        (world.visiblePeople ??= {})[actor.id] = seen;
      reconcileCombatSight(world, entityGet(world.entities, actor.id)!, seen, events);
      if (!sameObjects) {
        (world.visibleObjects ??= {})[actor.id] = objectIds;
      }
      for (const id of objectIds) {
        const detail = personallyChangedFeatures.get(id);
        if (detail) {
          countDomainWork('exposureDetails');
          encounter(actor.entity, id, SIGHTING_POLICY.routine, detail);
        }
      }
      encounter.flush();
    }
    encounter.flush();
    for (const observer of frame.observers) {
      const timing = routine.get(observer.id)!;
      frame.completeObserver(observer.id, timing.sight && !timing.detail);
    }
    completeSightWork(world, completedSight, actorIds, sightRevision);
    exposureCompleted = true;
    return new Set([...routine].filter(([, timing]) => timing.sight).map(([id]) => id));
  } finally {
    if (!exposureCompleted) frame.abandon();
  }
}

/** Establish actual sight/contact for fresh worlds or an actually returned observer. Otherwise
 * an equip-then-target plan binds a null episode and becomes stale on the first tick.
 * The world/lifecycle mutation owns this phase; no clock advance or recognition is fabricated. */
export function initializePerception(
  world: WorldState,
  events: WorldEvent[],
  observerIds: readonly string[] = nativeParticipants(world).actors,
): void {
  for (const _ of updateEncounters(world, snapshotEncounters(world), events, observerIds, true)) {
    // Startup consumes the finite initial roster; ordinary ticks use bounded slices.
  }
}

/** Private records are returned only for the supplied actor; bind this ID to authorization in the application. */
export function queryMemories(
  world: WorldState,
  actorId: string,
  options: { text?: string; entityId?: string; limit?: number } = {},
): MemoryRecord[] {
  const words = (options.text ?? '').toLowerCase().split(/\W+/).filter(Boolean);
  return cloneValue(
    (world.experience
      ? experiences(world, actorId)
      : (getOwn(world.memories, actorId) ?? []).filter(isRecallableExperience)
    )
      .filter((memory) => !options.entityId || memory.entityIds.includes(options.entityId))
      .map((memory) => ({
        memory,
        score:
          memory.importance +
          words.reduce(
            (sum, word) => sum + (memory.summary.toLowerCase().includes(word) ? 5 : 0),
            0,
          ) +
          (memory.kind === 'commitment' && !memory.resolved ? 20 : 0),
      }))
      .sort((a, b) => b.score - a.score || b.memory.at - a.memory.at)
      .slice(0, Math.min(300, Math.max(1, options.limit ?? 30)))
      .map((result) => result.memory),
  );
}
export function observeActor(
  world: WorldState,
  actorId: string,
  options: {
    includeMemories?: boolean;
    visibleEntityIds?: ReadonlySet<string>;
    inventoryIds?: ReadonlySet<string>;
    recipeIds?: ReadonlySet<string>;
  } = {},
): ActorObservation | null {
  const actor = entityOwn(world.entities, actorId);
  if (!actor?.actor) return null;
  const inventory = options.inventoryIds
    ? [...options.inventoryIds].flatMap((id) => {
        const item = itemFor(world, id);
        return item && accessiblePossession(world, actorId, id) ? [item] : [];
      })
    : inventoryFor(world, actorId);
  const knownRecipes = (world.knowledge[actorId] ?? [])
    .filter((record) => !options.recipeIds || options.recipeIds.has(record.recipeId))
    .map((record) => world.recipes[record.recipeId])
    .filter((recipe) => !!recipe)
    .map((recipe) => ({
      ...recipe,
      dependencyReferences: recipeVisibleDependencies(world, recipe),
    }));
  const knownRecipeIds = new Set(knownRecipes.map((recipe) => recipe.id));
  const definitionIds = new Set(inventory.map((item) => item.definitionId));
  // This is a private native menu/admission read. Eligible bodies and their
  // transforms come only from already acquired current evidence; downstream model
  // and player projections consume facets rather than these authority records.
  const visibleEntities = currentObservedBodyIds(world, actorId).flatMap((subjectId) => {
    if (
      subjectId === actorId ||
      (options.visibleEntityIds && !options.visibleEntityIds.has(subjectId))
    )
      return [];
    const received = currentBodyValue(world, actorId, subjectId);
    const entity = entityGet(world.entities, subjectId);
    if (!received || !entity) return [];
    // Shape the permitted view before its one final deep copy. Cloning a private plan or
    // long future route just to erase it wastes work proportional to invisible state.
    // docs/architecture.md#dependencies-and-authority
    const copy: Entity = {
      ...entity,
      ...observerName(world, actorId, entity.id),
      spatial: { ...entity.spatial, heading: received.value.body.heading },
      placement: worldPlacement(received.value.body.position, received.value.body.supportSurfaceId),
      appearance: received.value.body.appearance,
      ...(entity.actor
        ? {
            actor: {
              ...entity.actor,
              action: entity.actor.action
                ? {
                    id: entity.actor.action.id,
                    type: entity.actor.action.type,
                    stage: entity.actor.action.stage,
                    strikePhase: entity.actor.action.strikePhase,
                    remainingSeconds: entity.actor.action.remainingSeconds,
                    totalSeconds: entity.actor.action.totalSeconds,
                    path: [],
                    consumed: [],
                  }
                : null,
            },
          }
        : {}),
    };
    // A visible body is evidence of its current activity, not access to its future route.
    delete copy.spatial.flight;
    delete copy.statusEffects;
    delete copy.attributes;
    delete copy.mechanismFields;
    delete copy.declaredOwner;
    // Seeing a bag does not disclose its private contents or packing load.
    delete copy.container;
    delete copy.inventoryRevision;
    if (copy.actor?.action) {
      delete copy.actor.action.destination;
      delete copy.actor.action.navigation;
      delete copy.actor.action.follow;
    }
    if (copy.actor) {
      // Sparse state is owner-private; explicit permitted projections carry public values.
      delete copy.actor.encounters;
      delete copy.actor.attributes;
      delete copy.actor.contacts;
      delete copy.actor.conditions;
      delete copy.actor.inventoryInspection;
      delete copy.actor.combatReadyAt;
      copy.actor.agency = seedAgency();
      delete copy.actor.initialGoals;
      delete copy.actor.personality;
      delete copy.actor.backstory;
      delete copy.actor.participation;
      copy.actor.planGeneration = 0;
    }
    if (copy.resource) definitionIds.add(copy.resource.definitionId);
    return [copy];
  });
  const pileIds = new Set(visibleEntities.filter((e) => e.kind === 'item-pile').map((e) => e.id));
  const groundItems = [...pileIds].flatMap((id) => itemsForOwner(world, id));
  for (const item of groundItems) definitionIds.add(item.definitionId);
  for (const recipe of knownRecipes) {
    for (const output of recipe.outputs) definitionIds.add(output.definition.id);
    for (const input of recipe.inputs) definitionIds.add(input.definitionId);
  }
  const self = { ...actor, actor: { ...actor.actor } };
  delete self.actor.contacts;
  return cloneValue({
    worldId: world.id,
    at: world.simTime,
    gatheringPolicy: world.gatheringPolicy,
    actor: self,
    contacts: contactViews(actor),
    visibleEntities,
    groundItems,
    inventory,
    itemDefinitions: [...definitionIds].flatMap((id) => {
      const definition = world.itemDefinitions[id];
      if (!definition) return [];
      const disclosed = definition.recipeRecord
        ? (({ recipeRecord: _record, ...facts }) => facts)(definition)
        : definition;
      if (!definition.recipeId || knownRecipeIds.has(definition.recipeId)) return [disclosed];
      const { recipeId, ...visible } = disclosed;
      return [visible];
    }),
    knownRecipes,
    // SQL-backed cognition supplies recall separately; physical observation must
    // not prepare that entire history only for its caller to discard it.
    memories: options.includeMemories === false ? [] : queryMemories(world, actorId),
    recentEvents: world.experience
      ? (world.experience.awareness[actorId] ?? []).slice(-24).map((aware) => ({
          id: aware.eventId,
          sequence: aware.sequence,
          at: aware.at,
          type: aware.eventType ?? aware.modality,
          text: nativeText(aware.text),
          audience: [actorId],
          ...(aware.sourceId ? { actorId: aware.sourceId } : {}),
          ...(aware.targetId ? { targetId: aware.targetId } : {}),
          // Actor context is prose-first. Structured event fields stay authoritative in
          // world state; only the event's authored context text crosses this boundary.
          ...(aware.content !== undefined
            ? { data: { text: nativeText(aware.speech ? aware.text : aware.content) } }
            : {}),
        }))
      : [],
  });
}

/** Application-validated appraisal is separate from committed observations and cannot alter physical state. */
export function remember(
  original: WorldState,
  actorId: string,
  proposal: Omit<MemoryRecord, 'id' | 'actorId' | 'at'>,
): Transition {
  if (!entityOwn(original.entities, actorId)?.actor?.alive || original.paused)
    return {
      world: original,
      events: [],
      outcome: outcome(false, 'unavailable', 'A live, unpaused actor is required.'),
    };
  if (
    !proposal ||
    typeof proposal.summary !== 'string' ||
    proposal.summary.length > 700 ||
    !Array.isArray(proposal.entityIds) ||
    !['episode', 'belief', 'commitment', 'reflection'].includes(proposal.kind) ||
    !['observed', 'heard', 'inferred'].includes(proposal.source) ||
    !Number.isFinite(proposal.importance)
  )
    return {
      world: original,
      events: [],
      outcome: outcome(false, 'invalid-memory', 'Memory does not match the bounded schema.'),
    };
  if (
    proposal.kind === 'commitment' &&
    !proposal.resolved &&
    unresolvedCommitmentCount(original, actorId) >= selectedCommitmentLimit(original)
  )
    return {
      world: original,
      events: [],
      outcome: outcome(
        false,
        'commitment-capacity',
        'Resolve an existing commitment before adding another.',
      ),
    };
  if (
    proposal.source !== 'inferred' &&
    (!proposal.eventId ||
      !original.events.some(
        (event) => event.id === proposal.eventId && event.audience.includes(actorId),
      ))
  )
    return {
      world: original,
      events: [],
      outcome: outcome(
        false,
        'missing-evidence',
        'Observed or heard memories need an event this actor actually perceived.',
      ),
    };
  const world = draftWorld(original);
  appendMemory(world, actorId, proposal);
  return finish(world, [], outcome(true, 'remembered', 'Private memory recorded.'));
}

export { canRecoverAtCamp } from './body-policy.js';
