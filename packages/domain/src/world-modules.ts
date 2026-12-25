import { isRepositoryAssetPath } from '@open-legend/assets';
import { validateAppearanceState } from './appearance-state.js';
import { validateExpressions, type ExpressionDefinition } from './expression-definitions.js';
import { invalidateAttentionPreparation } from './attention.js';
import { currentFacetGet, currentFacetGrant, receivedTrackKey } from './perception-current.js';
import { validateMapMarkers, validateMapArtwork } from './cartography.js';
import { validateItemArt, validatePortraitArt } from './presentation-art.js';
import { validateAttackExecutions } from './combat-execution.js';
import { validLethalPermission } from './combat-consent.js';
import {
  validateSensoryProgress,
  validateSensoryContinuation,
  requestSightWork,
} from './perception-timing.js';
import { validatePersonalSocialEvidence } from './personal-social.js';
import { validateSupplyOpportunities } from './supply-opportunities.js';
import { validateNativeFeeding } from './native-feeding.js';
import { validateStrikeMotion } from './strikes.js';
import { validateNativeForagingProfiles } from './native-foraging.js';
import { validateSocialOfferPolicy } from './social-offer-policy.js';
import { validateSocialOffers } from './social-offers.js';
import { validateCraftCatalogue } from './craft-catalogue.js';
import { validExperienceSummary } from './experience-sources.js';
import {
  validateObservationContribution,
  validatePerceptionEvidenceState,
} from './perception-evidence.js';
import { validateExperienceManifest, validPersonalSourceRef } from './experience-manifest.js';
import {
  validateRememberedImpression,
  impressionFits,
  validateExperienceRetention,
  validatePersonalReceiptLocator,
} from './remembered-impressions.js';
import { validateTemporalEvidenceState } from './temporal-validation.js';
import { validateAttentionState } from './attention.js';
import { receivedAttentionSource } from './perception-current.js';
import { validateNativeResponse } from './native-response.js';
import { entityGet, entityValues } from './entity-collection.js';
import { validateEntityCollection } from './entity-collection.js';
import { validateOrderedRecord } from './ordered-record.js';
import { validateEventEvidence } from './speech.js';
import {
  competenceValue,
  initializePractice,
  setStartingPractice,
  validatePractice,
  validatePracticeProfile,
} from './practical-competence.js';
import { validateCoaching } from './coaching.js';
import { validateAssemblies } from './assembly-validation.js';
import {
  validateHearthDefinitions,
  validatePlacedHearth,
  validateHearthAction,
} from './hearths.js';
import { validNarrationTemplate, formatDisplayNumber } from '@open-legend/language';
import {
  narrationTemplate,
  renderNarration,
  subjectNarration,
  presentVerb,
  validateNarration,
  validateNativeText,
} from './narration.js';
import { validName } from '@open-legend/language';
import { validatePlaces } from './places.js';
import { validateFamilyTree } from './worlds/base/family.js';
import { validateAppraisalPolicy, validateAppraisals, type AppraisalPolicy } from './appraisals.js';
import { BASE_APPRAISAL_POLICY } from './worlds/base/appraisals.js';
import { recordSemanticChange } from './dependencies.js';
import { validateNativeWork } from './native-work.js';
import { validateWorkState } from './work-budget.js';
import { validateParticipation } from './participation.js';
import { current, isDraft, original, freeze } from 'immer';
import { validateObserverIdentities } from './worlds/base/knowledge.js';
import { validateKnowledge, validObserverSubject } from './knowledge.js';
import { MIND_LIMITS } from './mind.js';
import { DEFAULT_ATTRIBUTES } from './worlds/base/attributes.js';
export { DEFAULT_ATTRIBUTES } from './worlds/base/attributes.js';
import { validateStatusEffects } from './status-effect-validation.js';
import {
  attributeMeaning,
  nourishmentTier,
  resolveNourishment,
  validateNourishmentState,
} from './nourishment.js';
import { activeStatusEffects } from './status-capabilities.js';
import { strikeDefinition, validMelee, validateNativeStrikes } from './strikes.js';
import {
  conditionText,
  conditionSeverity,
  reconcileConditions,
  canNoticeInternalChange,
  validateConditionPolicy,
  validateConditionEpisodes,
  type ConditionPolicy,
} from './conditions.js';
import { DEFAULT_ACOUSTICS, validateAcoustics, type AcousticPolicy } from './acoustics.js';
import { validateSpatialWorld } from './spatial-state.js';
import { validateInventionAttribution } from './invention-attribution.js';
import { validateItemHandling } from './item-handling.js';
import {
  validateGatheringTools,
  validateGatheringPolicy,
  validateGatheringBinding,
} from './gathering.js';
import { validateInventionPolicy } from './invention-policy.js';
import { validateWorkBatchPolicy } from './work-batches.js';
import { validateFoodPreparations } from './food-preparation.js';
import { validateFiniteCasts } from './finite-casts.js';
import { validateActionExperience } from './action-experience.js';
import { validateActivityHostPins, validateInstalledActivityRequests } from './activity-hosts.js';
import {
  nativeCommandSupported,
  activityHostForCommand,
  trustedActivityHost,
} from './activity-hosts.js';
import { isDefinitionPin, sameDefinitionPin } from './state-owners.js';
import { isFuel } from './worlds/base/fire.js';
import { validateAgency } from './agency.js';
import { assertReservedStock, validateResourceReservations } from './resource-claims.js';
import { DEFAULT_SENSES, SENSE_IMPLEMENTATIONS, type SenseDefinition } from './perception.js';
import { bodyPolicy, validateBodyPolicy, type BodyPolicy } from './body-policy.js';
import { validateCombatEncounters } from './combat-encounters.js';
import { validateNativeResponseProfiles } from './native-response.js';
import { validateReincarnation } from './reincarnation.js';
import { validateTerritorialThreats } from './territorial-threat.js';
import { validateCognitionPolicy } from './cognition-policy.js';
import { validateSemanticContinuation } from './semantic-opportunities.js';
import {
  selectedTemporalPolicy,
  selectedAttentionPolicy,
  selectedAttributeAffectsObservation,
} from './world-composition.js';
import { trustedRecipeImplementations } from './world-composition.js';
import { validateRangedPolicy, validateRangedActions, type RangedPolicy } from './ranged-policy.js';
import { validateInstalledRecipes, type RecipeFamilyDescriptor } from './invention-families.js';
import { trustedReusableActivityCommand } from './native-command-contracts.js';
import type {
  ActorComponent,
  Command,
  Entity,
  ItemDefinition,
  WorldState,
  WorldEvent,
} from './types.js';
import {
  currentAttributeState,
  materializeNativeAttribute,
  materializeNativeValues,
  validateNativeValueWindow,
} from './native-values.js';
import { canonicalJson, contentLabel, emit } from './events.js';
import {
  hasRecordFields,
  isSafeRecordId,
  isImmutableData,
  immutableDataSnapshot,
} from './records.js';
import { validateEquipment } from './equipment.js';
import { validateContactDefense } from './contact-defense.js';
import { validateEvasion } from './evasion.js';
import { validateRanged } from './ranged.js';
import { TIME_EPSILON } from './simulation-time.js';
import { BASE_TIME_POLICY } from './worlds/base/time.js';
import { validateSocialPolicy } from './social-policy.js';
import { readOnlyDraftView } from './draft.js';

export type AttributeValue = number | string;
/** Consequences of advanceReservoirs and kernel's native replenish action. These
 * describe the supported host, not a promise that a world supplies a charging source. */
export const RESERVOIR_CONSUMER_GUIDE = {
  drain: 'Drain continues during replenishment; work does not suspend it.',
  replenish:
    'Replenishment transfers from a nearby compatible finite supply, bounded by its stock, recipient capacity and remaining work time. Defining or attaching the reservoir creates no supply.',
  netChange:
    'Transferred amount is not net gain. Away from bounds and other effects, net rate is replenishPerSecond minus drainPerSecond; equal rates maintain the value while consuming supply.',
} as const;
export interface AttributeState {
  value: AttributeValue;
  revision: number;
  concernActive?: boolean;
}
export type AttributeCriticalPredicate =
  | {
      compare: {
        operator: 'lessThan' | 'lessThanOrEqual';
        value: number;
        unit?: 'fractionOfRange';
        rounding: 'none' | 'nearest-integer';
      };
    }
  | { concernActive: true };
export interface AttributeDefinition {
  nativeHealth?: {
    units: 'points' | 'proportional';
    precision: 'whole-points' | 'continuous';
  };
  practice?: import('./practical-competence.js').PracticeProfile;
  meaning?: string;
  condition?: ConditionPolicy;
  id: string;
  version: number;
  implementation:
    | 'native-health-v1'
    | 'number-v1'
    | 'reservoir-v1'
    | 'category-v1'
    | 'finite-practice-v1';
  name: string;
  disclosure: 'public' | 'owner';
  presentation: { icon: string; color: string };
  schema:
    | { kind: 'number'; min: number; max: number; initial: number; unit: string }
    | { kind: 'category'; choices: string[]; initial: string };
  concern?: {
    below: number;
    unit?: 'fractionOfRange';
    text: string;
    mode: 'instant' | 'latched';
    notify: boolean;
    reconsider: boolean;
    recoveryMargin?: number;
  };
  critical?: AttributeCriticalPredicate;
  editorCritical?: AttributeCriticalPredicate;
  reservoir?: {
    drainPerSecond: number;
    replenishPerSecond: number;
    workSeconds: number;
    actionLabel: string;
  };
}
export interface DefinitionPin {
  id: string;
  version: number;
  digest: string;
}
/** Selected-world reference material for human experiments; never execution authority. */
export interface WorldExperimentGuide {
  id: string;
  name: string;
  description: string;
  setup: string;
  changedFactor: string;
  observe: string;
  prerequisites: string[];
}
/** Exact external combat geometry selected by the world for a body profile.
 * The release owns the sampled payload. The world record retains only its pin. */
export interface CombatFitReference {
  bodyProfile: string;
  /** Match a body using this selected rig without fitting other appearances. */
  appearance?: string;
  assetPath: string;
  sha256: string;
  guard?: FittedGuardBinding;
  worn?: FittedWearBinding;
  strikeAim?: FittedStrikeAim;
}

/** Three authored root yaws reuse one equipped strike's damaging clip. */
export interface FittedStrikeAim {
  definitionId: string;
  yawOffsetsDegrees: [left: number, center: 0, right: number];
  minHeightMetres: number;
  maxHeightMetres: number;
}

/** Exact shield definition and world-authored response for its fitted face. */
export interface FittedGuardBinding {
  item: DefinitionPin;
  material: { glanceBelowCosine: number };
}

/** An exact worn item adds a selected outer contact surface to this fit. */
export interface FittedWearBinding {
  item: DefinitionPin;
  shape: {
    key: string;
    region: string;
    joint: number;
    offset: { x: number; y: number; z: number };
    radius: number;
    layer: number;
  };
  material: { resistancePerMetre: number; glanceBelowCosine: number };
}

export interface WorldModuleManifest {
  expressions?: ExpressionDefinition[];
  experimentGuides?: WorldExperimentGuide[];
  appraisals?: AppraisalPolicy;
  revision: number;
  interface: 'world-modules-v1';
  bodyPolicy: BodyPolicy | null;
  bodyPolicyPin: DefinitionPin | null;
  definitions: AttributeDefinition[];
  pins: DefinitionPin[];
  senses: SenseDefinition[];
  defaultSenses: string[];
  sensePins: DefinitionPin[];
  acoustics: AcousticPolicy;
  acousticsPin: DefinitionPin;
  rangedPolicy: RangedPolicy | null;
  rangedPolicyPin: DefinitionPin | null;
  combatFits?: CombatFitReference[];
  activityHosts: DefinitionPin[];
  reusableCommands: Command['type'][];
  recipeFamilies: DefinitionPin[];
}
export interface AttributeView {
  bodyHealth?: boolean;
  /** Sparse numeric state reports explicit effects; continuous accounting stays quiet. */
  changeFeedback?: 'effects';
  meaning?: string;
  condition?: string;
  id: string;
  version: number;
  name: string;
  display: 'meter' | 'category';
  presentation: { icon: string; color: string };
  value: AttributeValue | null;
  status: 'known' | 'unknown';
  min?: number;
  max?: number;
  unit?: string;
  concern?: string;
  critical?: boolean;
  editorCritical?: boolean;
  editorCriticalComparison?: Extract<AttributeCriticalPredicate, { compare: unknown }>['compare'];
  revision: number;
}

// Reviewed service bindings, not dynamically imported functions. Definitions cannot
// grant new effects: archive/07-technical-architecture/world-module-runtime.md#2-two-catalogs-with-different-authority.
export const HOST_IMPLEMENTATIONS = Object.freeze({
  'finite-practice-v1': {
    interface: 'attribute-number-v1',
    owner: 'practice',
    execution: 'native',
    storage: 'practice',
  },
  'native-health-v1': {
    interface: 'attribute-number-v1',
    owner: 'body',
    execution: 'native',
    storage: 'health',
  },
  'number-v1': {
    interface: 'attribute-number-v1',
    owner: 'number',
    execution: 'passive',
    storage: 'attributes',
  },
  'reservoir-v1': {
    interface: 'attribute-number-v1',
    owner: 'reservoir',
    execution: 'native',
    storage: 'attributes',
  },
  'category-v1': {
    interface: 'attribute-category-v1',
    owner: 'category',
    execution: 'passive',
    storage: 'attributes',
  },
} as const);
const definitionPins = new WeakMap<object, Readonly<DefinitionPin>>();
export function definitionPin<T extends { id: string; version: number }>(
  definition: T,
): Readonly<DefinitionPin> {
  // Unchanged draft definitions resolve to their frozen original, so native state
  // reads share its exact pin. Changed drafts produce a fresh, uncached snapshot.
  const snapshot = isDraft(definition) ? current(definition) : definition;
  const cached = definitionPins.get(snapshot);
  if (cached) return cached;
  // Shared derived identity is read-only; callers replace or copy pins when authoring.
  const pin = Object.freeze({
    id: snapshot.id,
    version: snapshot.version,
    digest: contentLabel(canonicalJson(snapshot)),
  });
  if (isImmutableData(snapshot)) definitionPins.set(snapshot, pin);
  return pin;
}

/** Learned activities retain the exact current authored meaning without storing
 * every definition twice in their bounded record and signature. Resolve actual
 * data too: a mutable authoring draft cannot hide edits behind unchanged saved pins.
 */
export function activityManifest(world: WorldState): string {
  // Publication revision does not change a method's meaning. Actual definitions
  // and executable host pins remain exact.
  // docs/action-experience.md#learning-and-shared-definitions
  // The parallel pin fields duplicate these resolved definitions. Each method
  // stores this key both directly and inside its exact structural signature.
  const {
    revision: _revision,
    pins: _pins,
    sensePins: _sensePins,
    bodyPolicyPin: _bodyPin,
    acousticsPin: _acousticsPin,
    rangedPolicyPin: _rangedPin,
    ...manifest
  } = world.moduleManifest;
  return canonicalJson({
    ...manifest,
    definitions: manifest.definitions.map(definitionPin),
    senses: manifest.senses.map(definitionPin),
    bodyPolicy: manifest.bodyPolicy && definitionPin(manifest.bodyPolicy),
    acoustics: definitionPin(manifest.acoustics),
    rangedPolicy: manifest.rangedPolicy && definitionPin(manifest.rangedPolicy),
    appraisals: manifest.appraisals && {
      ...manifest.appraisals,
      definitions: manifest.appraisals.definitions.map(definitionPin),
    },
  });
}
export function createModuleManifest(
  definitions: AttributeDefinition[],
  senses: SenseDefinition[],
  bodyPolicy: BodyPolicy | null,
  recipeFamilies: readonly DefinitionPin[],
  activityHosts: readonly DefinitionPin[] = [],
  rangedPolicy: RangedPolicy | null = null,
  experimentGuides: readonly WorldExperimentGuide[] = [],
  expressions: readonly ExpressionDefinition[] = [],
  combatFits: readonly CombatFitReference[] = [],
  reusableCommands: readonly Command['type'][] = [],
): WorldModuleManifest {
  const manifest: WorldModuleManifest = {
    expressions: structuredClone([...expressions]),
    experimentGuides: structuredClone([...experimentGuides]),
    appraisals: structuredClone(BASE_APPRAISAL_POLICY),
    revision: 1,
    interface: 'world-modules-v1',
    bodyPolicy: bodyPolicy && structuredClone(bodyPolicy),
    bodyPolicyPin: bodyPolicy && definitionPin(bodyPolicy),
    definitions: structuredClone(definitions),
    pins: definitions.map(definitionPin),
    senses: structuredClone(senses),
    defaultSenses: senses.map((s) => s.id),
    sensePins: senses.map(definitionPin),
    acoustics: structuredClone(DEFAULT_ACOUSTICS),
    acousticsPin: definitionPin(DEFAULT_ACOUSTICS),
    recipeFamilies: recipeFamilies.map((pin) => ({ ...pin })),
    reusableCommands: [...reusableCommands],
    activityHosts: activityHosts.map((pin) => ({ ...pin })),
    rangedPolicy: rangedPolicy && structuredClone(rangedPolicy),
    rangedPolicyPin: rangedPolicy && definitionPin(rangedPolicy),
    ...(combatFits.length ? { combatFits: combatFits.map((fit) => structuredClone(fit)) } : {}),
  };
  validateModuleManifest(manifest);
  return manifest;
}

// Trusted definitions are immutable host content. Keep their pins once, while checking
// every live manifest pin; caching mutable world manifests could admit changed meaning.
let trustedRecipeFamilies:
  | Map<string, { family: RecipeFamilyDescriptor; pin: DefinitionPin }>
  | undefined;
function recipeImplementations() {
  return (trustedRecipeFamilies ??= new Map(
    trustedRecipeImplementations().map((family) => {
      freeze(family.definition, true);
      return [
        family.definition.id,
        { family, pin: Object.freeze(definitionPin(family.definition)) },
      ] as const;
    }),
  ));
}
function exactRecipeFamily(pin: DefinitionPin): RecipeFamilyDescriptor | undefined {
  const trusted = recipeImplementations().get(pin.id);
  return trusted &&
    Object.keys(pin).length === 3 &&
    pin.id === trusted.pin.id &&
    pin.version === trusted.pin.version &&
    pin.digest === trusted.pin.digest
    ? trusted.family
    : undefined;
}
/** Resolve only exact trusted capabilities selected by this world's existing manifest. */
export function recipeFamily(world: WorldState, id: string): RecipeFamilyDescriptor | undefined {
  if (!Array.isArray(world.moduleManifest.recipeFamilies)) return undefined;
  const pin = world.moduleManifest.recipeFamilies.find((pin) => pin.id === id);
  if (!pin) return undefined;
  return exactRecipeFamily(pin);
}
export function installedRecipeFamilies(world: WorldState): RecipeFamilyDescriptor[] {
  return world.moduleManifest.recipeFamilies.map((pin) => {
    const family = exactRecipeFamily(pin);
    if (!family) throw new Error('Missing exact recipe family dependency.');
    return family;
  });
}
const namespace = /^[a-z][a-z0-9-]{0,39}:[a-z][a-z0-9-]{0,59}$/;
function object(value: unknown, keys: string[]): asserts value is Record<string, unknown> {
  if (
    !value ||
    typeof value !== 'object' ||
    Array.isArray(value) ||
    Object.keys(value).some((k) => !keys.includes(k))
  )
    throw new Error('Invalid module fields.');
}
function boundedText(value: unknown, max: number): boolean {
  return typeof value === 'string' && value.trim().length > 0 && value.length <= max;
}
function finite(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}
function validateFittedWear(worn: unknown): void {
  object(worn, ['item', 'shape', 'material']);
  const { item, shape, material } = worn;
  object(shape, ['key', 'region', 'joint', 'offset', 'radius', 'layer']);
  object(shape.offset, ['x', 'y', 'z']);
  object(material, ['resistancePerMetre', 'glanceBelowCosine']);
  const { key, region, joint, offset, radius, layer } = shape;
  const { resistancePerMetre, glanceBelowCosine } = material;
  if (
    !isDefinitionPin(item) ||
    typeof key !== 'string' ||
    !isSafeRecordId(key) ||
    typeof region !== 'string' ||
    !isSafeRecordId(region) ||
    typeof joint !== 'number' ||
    !Number.isSafeInteger(joint) ||
    joint < 0 ||
    ![offset.x, offset.y, offset.z].every(finite) ||
    !finite(radius) ||
    radius <= 0 ||
    typeof layer !== 'number' ||
    !Number.isInteger(layer) ||
    layer < 0 ||
    layer > 0xffffffff ||
    !finite(resistancePerMetre) ||
    resistancePerMetre <= 0 ||
    !finite(glanceBelowCosine) ||
    glanceBelowCosine < 0 ||
    glanceBelowCosine > 1
  )
    throw new Error('Invalid fitted worn attachment.');
}

function validateFittedStrikeAim(aim: unknown): void {
  object(aim, ['definitionId', 'yawOffsetsDegrees', 'minHeightMetres', 'maxHeightMetres']);
  const { definitionId, yawOffsetsDegrees, minHeightMetres, maxHeightMetres } = aim;
  if (!Array.isArray(yawOffsetsDegrees) || yawOffsetsDegrees.length !== 3)
    throw new Error('Invalid fitted strike aim.');
  const [left, center, right] = yawOffsetsDegrees;
  if (
    typeof definitionId !== 'string' ||
    !isSafeRecordId(definitionId) ||
    !finite(left) ||
    left < -90 ||
    left >= 0 ||
    center !== 0 ||
    !finite(right) ||
    right <= 0 ||
    right > 90 ||
    !finite(minHeightMetres) ||
    minHeightMetres < 0 ||
    !finite(maxHeightMetres) ||
    maxHeightMetres <= minHeightMetres
  )
    throw new Error('Invalid fitted strike aim.');
}
/** Each observer still has one active detector per implementation. Several
 * authored definitions can use the same detector with different settings. */
function validSenseBinding(
  bindings: readonly string[],
  senses: ReadonlyMap<string, SenseDefinition['implementation']>,
): boolean {
  const implementations = new Set<SenseDefinition['implementation']>();
  for (const id of bindings) {
    const implementation = senses.get(id);
    if (!implementation || implementations.has(implementation)) return false;
    implementations.add(implementation);
  }
  return true;
}

// Validate supported definitions and their dependencies, not a small collection-count quota.
// docs/architecture.md#content-counts-and-request-limits
export function validateModuleManifest(manifest: WorldModuleManifest): void {
  object(manifest, [
    'expressions',
    'experimentGuides',
    'revision',
    'interface',
    'bodyPolicy',
    'bodyPolicyPin',
    'definitions',
    'pins',
    'senses',
    'defaultSenses',
    'sensePins',
    'appraisals',
    'acoustics',
    'acousticsPin',
    'activityHosts',
    'reusableCommands',
    'recipeFamilies',
    'rangedPolicy',
    'rangedPolicyPin',
    'combatFits',
  ]);
  if (manifest.combatFits !== undefined) {
    if (!Array.isArray(manifest.combatFits)) throw new Error('Invalid world combat fit selection.');
    const selected = new Set<string>();
    for (const fit of manifest.combatFits) {
      object(fit, [
        'bodyProfile',
        'appearance',
        'assetPath',
        'sha256',
        'guard',
        'worn',
        'strikeAim',
      ]);
      if (
        typeof fit.bodyProfile !== 'string' ||
        fit.bodyProfile.length === 0 ||
        selected.has(fit.bodyProfile) ||
        (fit.appearance !== undefined && (typeof fit.appearance !== 'string' || !fit.appearance)) ||
        !isRepositoryAssetPath(fit.assetPath) ||
        typeof fit.sha256 !== 'string' ||
        !/^[0-9a-f]{64}$/.test(fit.sha256)
      )
        throw new Error('Invalid world combat fit reference.');
      if (fit.guard !== undefined) {
        object(fit.guard, ['item', 'material']);
        object(fit.guard.material, ['glanceBelowCosine']);
        const angle = fit.guard.material.glanceBelowCosine;
        if (!isDefinitionPin(fit.guard.item) || !Number.isFinite(angle) || angle < 0 || angle > 1)
          throw new Error('Invalid fitted guard attachment.');
      }
      if (fit.worn !== undefined) validateFittedWear(fit.worn);
      if (fit.strikeAim !== undefined) validateFittedStrikeAim(fit.strikeAim);
      selected.add(fit.bodyProfile);
    }
  }
  if (manifest.expressions !== undefined) validateExpressions(manifest.expressions);
  if (manifest.experimentGuides !== undefined) {
    if (!Array.isArray(manifest.experimentGuides))
      throw new Error('Invalid experiment reference material.');
    const ids = new Set<string>();
    for (const guide of manifest.experimentGuides) {
      object(guide, [
        'id',
        'name',
        'description',
        'setup',
        'changedFactor',
        'observe',
        'prerequisites',
      ]);
      if (
        !boundedText(guide.id, 120) ||
        ids.has(guide.id) ||
        ![guide.name, guide.description, guide.setup, guide.changedFactor, guide.observe].every(
          (value) => boundedText(value, 4000),
        ) ||
        !Array.isArray(guide.prerequisites) ||
        !guide.prerequisites.every((value) => boundedText(value, 1000))
      )
        throw new Error('Invalid experiment reference material.');
      ids.add(guide.id);
    }
  }
  validateAppraisalPolicy(manifest.appraisals);
  validateActivityHostPins(manifest.activityHosts);
  const commands = manifest.reusableCommands;
  if (
    !Array.isArray(commands) ||
    new Set(commands).size !== commands.length ||
    !commands.every(
      (command) => typeof command === 'string' && trustedReusableActivityCommand(command),
    )
  )
    throw new Error('Invalid selection of reusable operations.');
  validateRangedPolicy(manifest.rangedPolicy);
  if (
    manifest.rangedPolicy === null
      ? manifest.rangedPolicyPin !== null
      : !isDefinitionPin(manifest.rangedPolicyPin) ||
        !sameDefinitionPin(manifest.rangedPolicyPin, definitionPin(manifest.rangedPolicy))
  )
    throw new Error('Missing exact ranged policy dependency.');
  if (
    manifest.interface !== 'world-modules-v1' ||
    !Number.isSafeInteger(manifest.revision) ||
    manifest.revision < 1 ||
    !Array.isArray(manifest.definitions) ||
    !Array.isArray(manifest.pins) ||
    manifest.pins.length !== manifest.definitions.length
  )
    throw new Error('Unsupported world module manifest.');
  if (!Array.isArray(manifest.recipeFamilies))
    throw new Error('Recipe family manifest is missing.');
  const familyIds = new Set<string>();
  for (const pin of manifest.recipeFamilies) {
    object(pin, ['id', 'version', 'digest']);
    if (!namespace.test(pin.id) || familyIds.has(pin.id) || !exactRecipeFamily(pin))
      throw new Error('Missing, duplicate or incompatible exact recipe family dependency.');
    familyIds.add(pin.id);
  }
  if (
    !Array.isArray(manifest.senses) ||
    !Array.isArray(manifest.sensePins) ||
    manifest.sensePins.length !== manifest.senses.length ||
    !Array.isArray(manifest.defaultSenses)
  )
    throw new Error('Invalid sense bindings.');
  validateAcoustics(manifest.acoustics);
  if (canonicalJson(manifest.acousticsPin) !== canonicalJson(definitionPin(manifest.acoustics)))
    throw new Error('Missing exact acoustic policy dependency.');
  const senseImplementations = new Map<string, SenseDefinition['implementation']>();
  for (const sense of manifest.senses) {
    object(
      sense,
      sense.implementation === 'hearing-db-v1'
        ? ['id', 'version', 'implementation', 'hearingFloorDbSpl']
        : sense.implementation === 'vision-geometry-v1'
          ? [
              'id',
              'version',
              'implementation',
              'radius',
              'sampleSeconds',
              'detailSampleSeconds',
              'fieldOfViewRadians',
              'routineTiming',
            ]
          : ['id', 'version', 'implementation', 'radius', 'awarenessTiming', 'sampleSeconds'],
    );
    if (
      !namespace.test(sense.id) ||
      senseImplementations.has(sense.id) ||
      sense.version !== 1 ||
      !SENSE_IMPLEMENTATIONS.includes(sense.implementation) ||
      (sense.implementation === 'vision-geometry-v1' &&
        (!['boundary', 'cadence'].includes(sense.routineTiming) ||
          (sense.routineTiming === 'cadence' && sense.sampleSeconds === undefined))) ||
      (sense.implementation === 'body-contact-v1' &&
        (!['crossing', 'sampled'].includes(sense.awarenessTiming) ||
          (sense.awarenessTiming === 'sampled' &&
            (sense.sampleSeconds === undefined ||
              !finite(sense.sampleSeconds) ||
              sense.sampleSeconds <= 0)))) ||
      (sense.implementation === 'vision-geometry-v1' &&
        sense.sampleSeconds !== undefined &&
        (!finite(sense.sampleSeconds) || sense.sampleSeconds <= 0)) ||
      (sense.implementation === 'vision-geometry-v1' &&
        sense.detailSampleSeconds !== undefined &&
        (!finite(sense.detailSampleSeconds) ||
          sense.detailSampleSeconds <= 0 ||
          sense.sampleSeconds === undefined ||
          sense.detailSampleSeconds > sense.sampleSeconds)) ||
      (sense.implementation === 'vision-geometry-v1' &&
        sense.fieldOfViewRadians !== undefined &&
        (!finite(sense.fieldOfViewRadians) ||
          sense.fieldOfViewRadians <= 0 ||
          sense.fieldOfViewRadians > 2 * Math.PI)) ||
      (sense.implementation === 'hearing-db-v1'
        ? !finite(sense.hearingFloorDbSpl) ||
          sense.hearingFloorDbSpl < -120 ||
          sense.hearingFloorDbSpl > 200
        : !finite(sense.radius) ||
          (sense.implementation === 'body-contact-v1'
            ? sense.radius !== 0
            : sense.radius <= 0 || sense.radius > 32))
    )
      throw new Error('Unsupported sense definition.');
    senseImplementations.set(sense.id, sense.implementation);
    const pin = manifest.sensePins.find((p) => p.id === sense.id);
    if (canonicalJson(pin) !== canonicalJson(definitionPin(sense)))
      throw new Error('Missing exact sense dependency.');
  }
  if (!validSenseBinding(manifest.defaultSenses, senseImplementations))
    throw new Error('Invalid default sense bindings.');
  const ids = new Set<string>(),
    owners = new Set<string>();
  for (const d of manifest.definitions) {
    object(d, [
      'id',
      'version',
      'implementation',
      'name',
      'disclosure',
      'presentation',
      'schema',
      'concern',
      'reservoir',
      'meaning',
      'condition',
      'critical',
      'editorCritical',
      'practice',
      'nativeHealth',
    ]);
    if (
      !namespace.test(d.id) ||
      ids.has(d.id) ||
      !Number.isSafeInteger(d.version) ||
      d.version < 1 ||
      !Object.hasOwn(HOST_IMPLEMENTATIONS, d.implementation) ||
      !boundedText(d.name, 64) ||
      !['public', 'owner'].includes(d.disclosure)
    )
      throw new Error('Invalid attribute identity or host implementation.');
    object(d.presentation, ['icon', 'color']);
    if (d.implementation === 'native-health-v1') {
      if (!d.nativeHealth) throw new Error('Native health requires explicit units and precision.');
      object(d.nativeHealth, ['units', 'precision']);
      if (
        !['points', 'proportional'].includes(d.nativeHealth.units) ||
        !['whole-points', 'continuous'].includes(d.nativeHealth.precision)
      )
        throw new Error('Invalid native health representation.');
    } else if (d.nativeHealth) throw new Error('Native health metadata requires its body owner.');
    if (
      ![d.presentation.icon, d.presentation.color].every(
        (symbol) => typeof symbol === 'string' && /^[a-z][a-z0-9.-]{0,63}$/.test(symbol),
      )
    )
      throw new Error('Invalid attribute presentation symbols.');
    ids.add(d.id);
    const host = HOST_IMPLEMENTATIONS[d.implementation];
    const owner =
      host.storage === 'attributes' || host.storage === 'practice' ? d.id : host.storage;
    if (d.implementation === 'finite-practice-v1') {
      validatePracticeProfile(d);
      const familyOwner = `practice:${d.practice!.family.id}`;
      if (owners.has(familyOwner))
        throw new Error('Duplicate accuracy contribution for one mechanism.');
      owners.add(familyOwner);
      if (
        !manifest.recipeFamilies.some(
          (pin) => canonicalJson(pin) === canonicalJson(d.practice!.family),
        )
      )
        throw new Error('Competence requires its exact installed mechanism.');
    } else if (d.practice) throw new Error('Practice requires its supported state owner.');
    if (owners.has(owner)) throw new Error('Duplicate attribute state owner.');
    owners.add(owner);
    object(
      d.schema,
      d.implementation === 'category-v1'
        ? ['kind', 'choices', 'initial']
        : ['kind', 'min', 'max', 'initial', 'unit'],
    );
    if (d.schema.kind === 'number') {
      const s = d.schema;
      if (
        d.implementation === 'category-v1' ||
        ![s.min, s.max, s.initial].every(finite) ||
        s.min >= s.max ||
        Math.abs(s.min) > 1e9 ||
        Math.abs(s.max) > 1e9 ||
        s.initial < s.min ||
        s.initial > s.max ||
        typeof s.unit !== 'string' ||
        s.unit.length > 24
      )
        throw new Error('Invalid attribute range or units.');
    } else if (
      d.schema.kind !== 'category' ||
      d.implementation !== 'category-v1' ||
      !Array.isArray(d.schema.choices) ||
      d.schema.choices.length < 1 ||
      d.schema.choices.some((c) => !boundedText(c, 64)) ||
      new Set(d.schema.choices).size !== d.schema.choices.length ||
      !d.schema.choices.includes(d.schema.initial)
    )
      throw new Error('Invalid categorical attribute.');
    validateConditionPolicy(d);
    if (d.concern) {
      object(d.concern, [
        'below',
        'unit',
        'text',
        'mode',
        'notify',
        'reconsider',
        'recoveryMargin',
      ]);
      if (
        d.schema.kind !== 'number' ||
        !finite(d.concern.below) ||
        (d.concern.unit === 'fractionOfRange'
          ? d.concern.below < 0 || d.concern.below > 1 || d.concern.mode !== 'instant'
          : d.concern.unit !== undefined ||
            d.concern.below < d.schema.min ||
            d.concern.below > d.schema.max) ||
        !boundedText(d.concern.text, 160) ||
        !validNarrationTemplate(d.concern.text, ['subject']) ||
        !['instant', 'latched'].includes(d.concern.mode) ||
        typeof d.concern.notify !== 'boolean' ||
        typeof d.concern.reconsider !== 'boolean' ||
        (d.concern.mode === 'latched'
          ? !finite(d.concern.recoveryMargin) || d.concern.recoveryMargin < 0
          : d.concern.recoveryMargin !== undefined)
      )
        throw new Error('Invalid concern projection.');
    }
    if (d.reservoir) {
      object(d.reservoir, ['drainPerSecond', 'replenishPerSecond', 'workSeconds', 'actionLabel']);
      if (
        d.implementation !== 'reservoir-v1' ||
        d.schema.kind !== 'number' ||
        !finite(d.reservoir.drainPerSecond) ||
        d.reservoir.drainPerSecond < 0 ||
        d.reservoir.drainPerSecond > 100 ||
        !finite(d.reservoir.replenishPerSecond) ||
        d.reservoir.replenishPerSecond <= 0 ||
        d.reservoir.replenishPerSecond > 100 ||
        !finite(d.reservoir.workSeconds) ||
        d.reservoir.workSeconds <= 0 ||
        d.reservoir.workSeconds > 3600 ||
        !boundedText(d.reservoir.actionLabel, 64)
      )
        throw new Error('Invalid reservoir work limits.');
    }
    for (const predicate of [d.critical, d.editorCritical]) {
      if (!predicate) continue;
      object(predicate, ['compare', 'concernActive']);
      if ('concernActive' in predicate) {
        if (Object.keys(predicate).length !== 1 || predicate.concernActive !== true || !d.concern)
          throw new Error('Invalid concern decoration.');
      } else {
        object(predicate.compare, ['operator', 'value', 'rounding', 'unit']);
        const c = predicate.compare;
        if (
          Object.keys(predicate).length !== 1 ||
          d.schema.kind !== 'number' ||
          !finite(c.value) ||
          (c.unit === 'fractionOfRange'
            ? c.value < 0 || c.value > 1
            : c.unit !== undefined || c.value < d.schema.min || c.value > d.schema.max) ||
          !['lessThan', 'lessThanOrEqual'].includes(c.operator) ||
          !['none', 'nearest-integer'].includes(c.rounding)
        )
          throw new Error('Invalid numeric decoration.');
      }
    }
    const pin = manifest.pins.find((p) => p.id === d.id);
    if (!pin || canonicalJson(pin) !== canonicalJson(definitionPin(d)))
      throw new Error('Missing or changed exact definition pin.');
  }
  validateBodyPolicy(manifest.bodyPolicy, manifest.definitions);
  if (
    canonicalJson(manifest.bodyPolicyPin) !==
    canonicalJson(manifest.bodyPolicy ? definitionPin(manifest.bodyPolicy) : null)
  )
    throw new Error('Missing exact body policy dependency.');
}
/** Installed definitions are read-only during native progression. Read them without
 * creating a draft for every definition, while retaining edits in an authoring draft.
 * docs/performance.md#simulation-cpu-and-growing-history */
export function attributeDefinitions(world: {
  moduleManifest: Pick<WorldModuleManifest, 'definitions'>;
}): AttributeDefinition[] {
  const manifest = readOnlyDraftView(world).moduleManifest;
  return (isDraft(manifest) ? current(manifest) : manifest).definitions;
}
const attributeIndexes = new WeakMap<object, ReadonlyMap<string, AttributeDefinition>>();
export function attributeDefinition(
  world: { moduleManifest: Pick<WorldModuleManifest, 'definitions'> },
  id: string,
): AttributeDefinition | undefined {
  const definitions = attributeDefinitions(world);
  if (!isImmutableData(definitions)) return definitions.find((d) => d.id === id);
  let index = attributeIndexes.get(definitions);
  if (!index) {
    const entries = new Map<string, AttributeDefinition>();
    for (const definition of definitions)
      if (!entries.has(definition.id)) entries.set(definition.id, definition);
    attributeIndexes.set(definitions, (index = entries));
  }
  return index.get(id);
}
/** One synchronous forecast's installed-rule facts. Never retain dynamic actor values. */
export interface AttributeForecastPreparation {
  numeric: readonly AttributeDefinition[];
  native: readonly { definition: AttributeDefinition; thresholds: readonly number[] }[];
  byId: ReadonlyMap<string, AttributeDefinition>;
  healthIds: ReadonlySet<string>;
}
const attributeForecasts = new WeakMap<object, AttributeForecastPreparation>();
export function prepareAttributeForecast(world: WorldState): AttributeForecastPreparation {
  const latest = attributeDefinitions(world);
  const manifest = readOnlyDraftView(world).moduleManifest;
  // Preserve the existing authoring distinction: clock bounds inspect original installed
  // rules, while predicate metadata and health classification inspect the latest rules.
  const installed = isDraft(manifest) ? original(manifest)!.definitions : manifest.definitions;
  const reusable = latest === installed && isImmutableData(latest),
    previous = reusable ? attributeForecasts.get(latest) : undefined;
  if (previous) return previous;
  const numeric: AttributeDefinition[] = [];
  const native: Array<{ definition: AttributeDefinition; thresholds: number[] }> = [];
  const byId = new Map<string, AttributeDefinition>();
  const healthIds = new Set<string>();
  for (const definition of latest) {
    if (!byId.has(definition.id)) byId.set(definition.id, definition);
    if (definition.implementation === 'native-health-v1') healthIds.add(definition.id);
  }
  for (const definition of installed) {
    if (definition.schema.kind !== 'number') continue;
    numeric.push(definition);
    if (!definition.reservoir && !definition.condition) continue;
    const maximum = definition.schema.max;
    const thresholds =
      definition.condition?.bands.flatMap((band) => [
        band.below,
        Math.min(maximum, band.below + definition.condition!.recoveryMargin),
      ]) ?? [];
    native.push({ definition, thresholds });
  }
  const prepared = { numeric, native, byId, healthIds };
  if (reusable) attributeForecasts.set(latest, prepared);
  return prepared;
}
export function readAttribute(
  world: WorldState,
  entity: Entity,
  definition: AttributeDefinition,
): AttributeValue | undefined {
  // Pure rule/projection reads must see current writes without drafting every sparse
  // value merely to inspect it. Mutations continue through their owning setters.
  const actor = entity.actor && readOnlyDraftView(entity.actor);
  if (!actor) return undefined;
  const storage = HOST_IMPLEMENTATIONS[definition.implementation].storage;
  if (storage === 'attributes') {
    return currentAttributeState(world, entity, definition.id)?.value;
  }
  if (storage === 'practice') return competenceValue(actor, definition);
  const body = actor.body && readOnlyDraftView(actor.body);
  // Body health remains raw authoritative points; definition units are only a projection.
  if (
    storage === 'health' &&
    definition.schema.kind === 'number' &&
    body &&
    Number.isFinite(body.maxHealth) &&
    body.maxHealth > 0
  ) {
    if (definition.nativeHealth?.units === 'points') return actor.health;
    const range = definition.schema.max - definition.schema.min;
    // Keep equal-unit reads exact, and avoid introducing rounding at proportional thresholds.
    return (
      definition.schema.min +
      (range === body.maxHealth ? actor.health : (actor.health / body.maxHealth) * range)
    );
  }
  return undefined;
}
/** Health points and selected bodily Energy read the body's actual capacity. */
export function attributeRange(
  actor: ActorComponent | undefined,
  definition: AttributeDefinition,
  world?: WorldState,
) {
  if (definition.schema.kind !== 'number') throw new Error('Attribute has no numeric range.');
  if (definition.nativeHealth?.units === 'points' && actor?.body)
    return { min: 0, max: actor.body.maxHealth };
  const { min, max } = definition.schema;
  const profile = resolveNourishment(world?.moduleManifest.bodyPolicy?.nourishmentProfiles, actor);
  const tier =
    profile?.energyAttributeId === definition.id && actor?.nourishment
      ? nourishmentTier(profile, actor.nourishment.deficitSeconds)
      : undefined;
  return { min, max: tier ? max * tier.energyFactor : max };
}
export function rawHealthValue(
  actor: ActorComponent,
  definition: AttributeDefinition,
  value: number,
) {
  const range = attributeRange(actor, definition);
  return (value - range.min) * (actor.body!.maxHealth / (range.max - range.min));
}
export function attributeThreshold(
  actor: ActorComponent | undefined,
  definition: AttributeDefinition,
  value: number,
  unit?: 'fractionOfRange',
  world?: WorldState,
) {
  if (!unit) return value;
  const range = attributeRange(actor, definition, world);
  return range.min + value * (range.max - range.min);
}
export function applicableAttributes(world: WorldState, entity: Entity): AttributeDefinition[] {
  return world.moduleManifest.definitions.filter(
    (d) => readAttribute(world, entity, d) !== undefined,
  );
}
export function validateAttributeValue(
  d: AttributeDefinition,
  value: unknown,
  actor?: ActorComponent,
  world?: WorldState,
): asserts value is AttributeValue {
  const range = d.schema.kind === 'number' ? attributeRange(actor, d, world) : undefined;
  if (
    d.schema.kind === 'number'
      ? !finite(value) ||
        value < range!.min ||
        value > range!.max ||
        (d.nativeHealth?.units === 'points' &&
          d.nativeHealth.precision === 'whole-points' &&
          !Number.isSafeInteger(value))
      : typeof value !== 'string' || !d.schema.choices.includes(value)
  )
    throw new Error(`Invalid value for ${d.id}.`);
}
// Sole sparse-state writer. Semantic commands authorize the cause before reaching
// this owner: archive/07-technical-architecture/world-module-runtime.md#4-typed-state-and-attributes.
export function setAttribute(
  world: WorldState,
  entity: Entity,
  d: AttributeDefinition,
  value: AttributeValue,
  events: WorldEvent[],
  conditionTiming: 'now' | 'transition' = 'now',
  feedback?: { silent?: boolean; cause?: string },
): boolean {
  validateAttributeValue(d, value, entity.actor, world);
  const storage = HOST_IMPLEMENTATIONS[d.implementation].storage;
  if (storage === 'practice') return setStartingPractice(world, entity, d, value);
  if (storage !== 'attributes')
    throw new Error('Native state must use its owning body/need operation.');
  materializeNativeAttribute(world, entity.id, d.id);
  const prior = (entity.actor?.attributes ?? entity.attributes)?.[d.id];
  if (!prior) throw new Error('Attribute is not applicable to this entity.');
  if (prior.value === value) return false;
  if (
    world.resourceReservations &&
    d.reservoir &&
    d.schema.kind === 'number' &&
    typeof value === 'number'
  )
    assertReservedStock(
      world,
      { kind: 'attribute', entityId: entity.id, definition: definitionPin(d) },
      value,
      d.schema.min,
    );
  if (!Number.isSafeInteger(prior.revision + 1)) throw new Error('Attribute revision exhausted.');
  const wasConcerned =
    prior.concernActive ??
    (d.concern && typeof prior.value === 'number' ? prior.value < d.concern.below : false);
  const before = prior.value;
  prior.value = value;
  prior.revision++;
  recordSemanticChange(world, {
    kind: 'state',
    entityId: entity.id,
    field: 'attribute',
    // Private meter arithmetic has the same sensory meaning whether applied
    // eagerly here or retained by the native numeric owner. Any resulting body
    // or condition transition records its own outward change.
    outwardChange: d.disclosure === 'public',
  });
  // A private receiver parameter can change its own next interpretation without
  // presenting that value to anyone else or sensing during the attribute write.
  if (selectedAttributeAffectsObservation(world, entity, d.id)) {
    invalidateAttentionPreparation(world, entity.id);
    requestSightWork(world, entity.id, 'detail');
  }
  // Notice actual one-off outcomes, never infer their cause from later meter readings.
  // Passive rate/transfer callers opt out, avoiding per-interval history and UI noise.
  if (
    !feedback?.silent &&
    entity.actor &&
    d.schema.kind === 'number' &&
    typeof before === 'number' &&
    typeof value === 'number' &&
    (d.disclosure === 'public' || canNoticeInternalChange(world, entity))
  ) {
    const profile =
      d.disclosure === 'owner'
        ? resolveNourishment(world.moduleManifest.bodyPolicy?.nourishmentProfiles, entity.actor)
        : undefined;
    const meaning = attributeMeaning(d, profile);
    emit(
      world,
      events,
      'attribute-changed',
      {
        parts: [
          ...narrationTemplate('{subject.subject}', { subject: entity }).parts,
          ` ${d.name} changed from ${formatDisplayNumber(before)}${d.schema.unit} to ${formatDisplayNumber(value)}${d.schema.unit}.`,
        ],
      },
      entity,
      undefined,
      {
        attributeId: d.id,
        definitionVersion: d.version,
        attributeName: d.name,
        ...(meaning ? { attributeMeaning: meaning } : {}),
        attributeRevision: prior.revision,
        before,
        after: value,
        unit: d.schema.unit,
        cause: feedback?.cause ?? 'attribute change',
      },
      d.disclosure === 'owner' ? 'private' : 'external',
    );
  }
  if (d.concern?.mode === 'latched' && d.schema.kind === 'number' && typeof value === 'number') {
    // A small dead band prevents drain/transfer in one step from creating repeated novelty.
    const recovery = Math.min(d.schema.max, d.concern.below + d.concern.recoveryMargin!);
    const concerned = wasConcerned ? value < recovery : value < d.concern.below;
    prior.concernActive = concerned;
    // The latch is physical state; only a character able to notice gains a private record.
    // A sleeping character's current concern still reaches its next context via projection.
    if (d.concern.notify && concerned !== wasConcerned && canNoticeInternalChange(world, entity))
      emit(
        world,
        events,
        'attribute-concern',
        {
          parts: [
            ...narrationTemplate(concerned ? d.concern.text : `${d.name} is no longer low.`, {
              subject: entity,
            }).parts,
            ` ${d.name}: ${formatDisplayNumber(value)}${d.schema.unit}.`,
          ],
        },
        entity,
        undefined,
        {
          attributeId: d.id,
          definitionVersion: d.version,
          attributeRevision: prior.revision,
          value,
          unit: d.schema.unit,
          semanticTrigger: true,
          importance: 6,
          urgency: concerned ? 4 : 1,
        },
        'private',
      );
  }
  if (conditionTiming === 'now') reconcileConditions(world, entity, events);
  return true;
}
export function initializeAttributes(
  actor: ActorComponent,
  definitions: AttributeDefinition[],
  initialValues: Record<string, AttributeValue> = {},
): void {
  for (const d of definitions) {
    if (d.implementation === 'finite-practice-v1') {
      initializePractice(actor, d, initialValues[d.id] ?? d.schema.initial);
      continue;
    }
    if (HOST_IMPLEMENTATIONS[d.implementation].storage !== 'attributes')
      throw new Error('Cannot initialize a second native state owner.');
    if (actor.attributes?.[d.id]) throw new Error('Attribute already initialized.');
    const value = Object.hasOwn(initialValues, d.id) ? initialValues[d.id]! : d.schema.initial;
    validateAttributeValue(d, value);
    (actor.attributes ??= {})[d.id] = {
      value,
      revision: 0,
      ...(d.concern?.mode === 'latched' && typeof value === 'number'
        ? { concernActive: value < d.concern.below }
        : {}),
    };
  }
}
export function attributeConcernActive(
  entity: Entity,
  d: AttributeDefinition,
  value: unknown,
  world: WorldState,
): boolean {
  if (!d.concern || typeof value !== 'number') return false;
  return d.concern.mode === 'latched'
    ? !!(entity.actor?.attributes ?? entity.attributes)?.[d.id]?.concernActive
    : value < attributeThreshold(entity.actor, d, d.concern.below, d.concern.unit, world);
}
function attributeCritical(
  entity: Entity,
  d: AttributeDefinition,
  value: unknown,
  predicate: AttributeCriticalPredicate | undefined,
  world: WorldState,
): boolean {
  if (!predicate) return false;
  if ('concernActive' in predicate) return attributeConcernActive(entity, d, value, world);
  if (typeof value !== 'number') return false;
  const c = predicate.compare,
    compared = c.rounding === 'nearest-integer' ? Math.round(value) : value;
  const threshold = attributeThreshold(entity.actor, d, c.value, c.unit, world);
  return c.operator === 'lessThan' ? compared < threshold : compared <= threshold;
}
interface AttributeProjectionInput {
  definition: AttributeDefinition;
  value: AttributeValue;
  range?: { min: number; max: number };
  revision: number;
  critical: boolean | undefined;
  editorCritical: boolean | undefined;
}
function attributeProjectionInput(
  world: WorldState,
  entity: Entity,
  definition: AttributeDefinition,
  value: AttributeValue,
): AttributeProjectionInput {
  const actor = readOnlyDraftView(entity.actor!);
  return {
    definition,
    value,
    ...(definition.schema.kind === 'number'
      ? { range: attributeRange(actor, definition, world) }
      : {}),
    revision:
      actor.practice?.[definition.id]?.revision ??
      currentAttributeState(world, entity, definition.id)?.revision ??
      actor.body?.revision ??
      0,
    critical: attributeCritical(entity, definition, value, definition.critical, world),
    editorCritical: attributeCritical(entity, definition, value, definition.editorCritical, world),
  };
}
function projectAttributeInput(input: AttributeProjectionInput): AttributeView {
  const { definition: d, value, range, revision, critical, editorCritical } = input;
  return {
    id: d.id,
    version: d.version,
    name: d.name,
    display: d.schema.kind === 'number' ? 'meter' : 'category',
    presentation: d.presentation,
    ...((HOST_IMPLEMENTATIONS[d.implementation].storage === 'attributes' ||
      d.implementation === 'native-health-v1') &&
    d.schema.kind === 'number'
      ? { changeFeedback: 'effects' as const }
      : {}),
    ...(d.implementation === 'native-health-v1' ? { bodyHealth: true } : {}),
    value,
    status: 'known',
    critical,
    editorCritical,
    revision,
    ...(d.schema.kind === 'number'
      ? { min: range!.min, max: range!.max, unit: d.schema.unit }
      : {}),
  };
}
const publicProjectionDefinitions = new WeakMap<object, readonly AttributeDefinition[]>();
function projectionDefinitions(world: WorldState, audience: 'owner' | 'public') {
  const definitions = attributeDefinitions(world);
  if (audience === 'owner') return definitions;
  const immutable = isImmutableData(definitions);
  let result = immutable ? publicProjectionDefinitions.get(definitions) : undefined;
  if (!result) {
    result = definitions.filter((definition) => definition.disclosure === 'public');
    if (immutable) publicProjectionDefinitions.set(definitions, result);
  }
  return result;
}
export interface PublicAttributeProjection {
  readonly key: string;
  readonly inputs: readonly Readonly<AttributeProjectionInput>[];
}
/** A source phase captures numeric/category inputs without constructing presentation
 * rows. Its later detailed receivers share these finite values, never a live world
 * or draft definition that an earlier receiver could have changed. */
export function capturePublicAttributeProjection(
  world: WorldState,
  entity: Entity,
): PublicAttributeProjection {
  const inputs: AttributeProjectionInput[] = [];
  if (entity.actor)
    for (const definition of projectionDefinitions(world, 'public')) {
      const value = readAttribute(world, entity, definition);
      if (value === undefined) continue;
      const input = attributeProjectionInput(world, entity, definition, value);
      input.definition = immutableDataSnapshot(definition, readOnlyDraftView);
      if (input.range) Object.freeze(input.range);
      inputs.push(Object.freeze(input));
    }
  // Every captured dynamic input participates, including future projection
  // fields; static wording/presentation uses its existing exact definition pin.
  const key = JSON.stringify(
    inputs.map(({ definition, ...state }) => [definitionPin(definition), state]),
  );
  return Object.freeze({ key, inputs: Object.freeze(inputs) });
}
export function projectPublicAttributeProjection(
  projection: PublicAttributeProjection,
): AttributeView[] {
  return projection.inputs.map(projectAttributeInput);
}
export function projectAttributes(
  world: WorldState,
  entity: Entity,
  audience: 'owner' | 'public',
  attributeIds?: readonly string[],
): AttributeView[] {
  if (!entity.actor) return [];
  const result: AttributeView[] = [];
  const nourishment = resolveNourishment(
    world.moduleManifest.bodyPolicy?.nourishmentProfiles,
    entity.actor,
  );
  // Disclosure precedes value preparation, and each selected value is read once.
  for (const d of projectionDefinitions(world, audience)) {
    if (attributeIds && !attributeIds.includes(d.id)) continue;
    const value = readAttribute(world, entity, d);
    if (value === undefined) continue;
    const nourishedFood = nourishment?.foodAttributeId === d.id;
    const meaning = attributeMeaning(d, nourishment);
    const tier =
      nourishment?.energyAttributeId === d.id && entity.actor.nourishment
        ? nourishmentTier(nourishment, entity.actor.nourishment.deficitSeconds)
        : undefined;
    result.push({
      ...projectAttributeInput(attributeProjectionInput(world, entity, d, value)),
      ...(audience === 'owner' && d.editorCritical && 'compare' in d.editorCritical
        ? {
            editorCriticalComparison: {
              operator: d.editorCritical.compare.operator,
              rounding: d.editorCritical.compare.rounding,
              value: attributeThreshold(
                entity.actor,
                d,
                d.editorCritical.compare.value,
                d.editorCritical.compare.unit,
                world,
              ),
            },
          }
        : {}),
      ...(audience === 'owner' && meaning ? { meaning } : {}),
      ...(audience === 'owner' && (d.condition || nourishedFood)
        ? { condition: conditionText(world, entity, d, value) }
        : audience === 'owner' && tier && tier.energyFactor < 1
          ? {
              condition: renderNarration(
                world,
                narrationTemplate(tier.description, { subject: entity }),
                entity.id,
              ),
            }
          : {}),
      ...(audience === 'owner' && attributeConcernActive(entity, d, value, world)
        ? {
            concern: renderNarration(
              world,
              narrationTemplate(d.concern!.text, { subject: entity }),
              entity.id,
            ),
          }
        : {}),
    });
  }
  return result;
}
export function bodyContext(
  world: WorldState,
  entity: Entity,
  options: { exactNumbers?: boolean } = {},
): string {
  const actor = entity.actor!;
  return formatBodyContext(
    projectAttributes(world, entity, 'owner'),
    activeStatusEffects(world, entity)
      .filter((definition) => definition.actions)
      .map((definition) =>
        renderNarration(
          world,
          subjectNarration(entity, [
            presentVerb(entity, 'be'),
            ` ${definition.label.toLowerCase()}.`,
          ]),
          entity.id,
        ),
      ),
    actor.action?.type,
    (v) => {
      const definition = attributeDefinition(world, v.id)!;
      const value = v.value;
      if (typeof value !== 'number' || options.exactNumbers) return String(value);
      const formatted = formatDisplayNumber(value);
      const rounded = Number(formatted);
      // Approximate prose must not disguise a nonzero value or a different
      // native condition. Stored values and execution always remain exact.
      // docs/technical/situation-aware-cognition-context.md#186-faithful-presentation-across-routes
      const boundaries = [v.min, v.max].filter((n): n is number => n !== undefined);
      const changesMeaning =
        Math.sign(value) !== Math.sign(rounded) ||
        boundaries.some((bound) => Math.sign(value - bound) !== Math.sign(rounded - bound)) ||
        (definition.condition &&
          conditionSeverity(definition.condition, value) !==
            conditionSeverity(definition.condition, rounded)) ||
        attributeConcernActive(entity, definition, value, world) !==
          attributeConcernActive(entity, definition, rounded, world) ||
        attributeCritical(entity, definition, value, definition.critical, world) !==
          attributeCritical(entity, definition, rounded, definition.critical, world);
      return changesMeaning || rounded === value ? String(value) : `approximately ${formatted}`;
    },
  );
}

/** Measurements and already rendered owner statuses form one finite context.
 * This formatter cannot read private state from any other physical body. */
export function formatBodyContext(
  attributes: readonly ReturnType<typeof projectAttributes>[number][],
  actionStatuses: readonly string[],
  activityType: string | undefined,
  formatMeasurement: (value: AttributeView) => string = (value) => String(value.value),
): string {
  return [
    // Qualitative concerns supplement measurements; they must not replace them.
    // docs/memory-architecture.md#3-one-compact-model-facing-context
    ...attributes.flatMap((v) => {
      const name = v.name;
      const display = formatMeasurement(v);
      const measurement =
        v.status === 'unknown'
          ? `${name}: unknown.`
          : v.display === 'meter'
            ? `${name}: ${display}${v.unit ? ` ${v.unit}` : ''} (range ${v.min}–${v.max}${v.unit ? ` ${v.unit}` : ''}).`
            : `${name}: ${display}.`;
      return [measurement, v.condition, v.concern, v.meaning].filter(Boolean);
    }),
    ...actionStatuses,
    `Current activity: ${activityType ?? 'idle'}.`,
  ].join(' ');
}
export function advanceReservoirs(
  world: WorldState,
  entity: Entity,
  seconds: number,
  events: WorldEvent[],
): void {
  const actor = entity.actor!;
  if (!actor.attributes) return;
  for (const [id, state] of Object.entries(actor.attributes)) {
    const d = attributeDefinition(world, id)!;
    if (d.reservoir && d.schema.kind === 'number')
      setAttribute(
        world,
        entity,
        d,
        Math.max(d.schema.min, (state.value as number) - d.reservoir.drainPerSecond * seconds),
        events,
        'now',
        { silent: true },
      );
  }
}
/** Authored presentation is immutable content, independently checked before a
 * native installation. Saved map markers retain their separate live owner. */
export function validateWorldPresentation(
  world: Pick<WorldState, 'presentation' | 'statusEffectPolicy'>,
): void {
  if (
    world.presentation !== undefined &&
    (!hasRecordFields(
      world.presentation,
      ['worldName', 'locationName', 'timeLabel'],
      ['crafting', 'introduction', 'daylight', 'mapArt', 'portraits', 'itemArt', 'calendar'],
    ) ||
      [
        world.presentation.worldName,
        world.presentation.locationName,
        world.presentation.timeLabel,
      ].some((value) => typeof value !== 'string' || !value.trim()))
  )
    throw new Error('Invalid world presentation.');
  if (
    world.presentation?.introduction !== undefined &&
    (typeof world.presentation.introduction !== 'string' ||
      !world.presentation.introduction.trim() ||
      world.presentation.introduction.length > 4000)
  )
    throw new Error('Invalid world introduction.');
  const calendar = world.presentation?.calendar;
  if (
    calendar !== undefined &&
    (!hasRecordFields(calendar, ['dayLabel'], ['historyTemplate']) ||
      typeof calendar.dayLabel !== 'string' ||
      !calendar.dayLabel.trim() ||
      (calendar.historyTemplate !== undefined &&
        (typeof calendar.historyTemplate !== 'string' ||
          !calendar.historyTemplate.trim() ||
          calendar.historyTemplate.length > 4000 ||
          /[{}]/.test(
            calendar.historyTemplate.replaceAll('{startDay}', '').replaceAll('{elapsedDays}', ''),
          ))))
  )
    throw new Error('Invalid authored clock wording.');
  validateMapArtwork(world);
  validatePortraitArt(world);
  validateItemArt(world);
  const daylight = world.presentation?.daylight;
  if (
    daylight !== undefined &&
    (!hasRecordFields(daylight, ['startTime', 'endTime', 'noonElevationDegrees']) ||
      !Object.hasOwn(world.statusEffectPolicy.namedTimes, daylight.startTime) ||
      !Object.hasOwn(world.statusEffectPolicy.namedTimes, daylight.endTime) ||
      world.statusEffectPolicy.namedTimes[daylight.startTime] ===
        world.statusEffectPolicy.namedTimes[daylight.endTime] ||
      typeof daylight.noonElevationDegrees !== 'number' ||
      !Number.isFinite(daylight.noonElevationDegrees) ||
      daylight.noonElevationDegrees <= 0 ||
      daylight.noonElevationDegrees > 90)
  )
    throw new Error('Invalid authored daylight presentation.');
  if (world.presentation?.crafting !== undefined)
    validateCraftCatalogue(world.presentation.crafting);
}

/** Worn protection for body regions that a blow can land on in this world.
 * docs/features/resources-and-crafting/armor.md */
function validArmor(world: WorldState, { armor, equipment }: ItemDefinition): boolean {
  const combat = world.moduleManifest.bodyPolicy?.combat;
  const regions = combat?.regionalInjuries ?? {};
  return (
    !!equipment &&
    !!combat?.armor &&
    hasRecordFields(armor, ['covers', 'stops', 'share']) &&
    Array.isArray(armor.covers) &&
    armor.covers.length > 0 &&
    new Set(armor.covers).size === armor.covers.length &&
    armor.covers.every((region) => typeof region === 'string' && Object.hasOwn(regions, region)) &&
    typeof armor.stops === 'number' &&
    Number.isFinite(armor.stops) &&
    armor.stops > 0 &&
    typeof armor.share === 'number' &&
    armor.share > 0 &&
    armor.share <= 1
  );
}

export function validateWorldModules(world: WorldState): void {
  validateSensoryContinuation(world);
  if (world.socialOfferPolicy !== undefined) validateSocialOfferPolicy(world.socialOfferPolicy);
  if (Object.hasOwn(world, 'conversations'))
    throw new Error(
      'Current worlds contain personal speech evidence, not ordinary social membership records.',
    );
  if (world.pendingNativeIntegration !== undefined) {
    // Validate the existing anchors before any pending operation is read, then the
    // exact continuation and its current view. Neither validation installs a twin
    // world or changes the candidate that the save owner actually persists.
    const anchors = { ...world };
    delete anchors.pendingNativeIntegration;
    validateWorldModules(anchors);
    validateNativeValueWindow(world);
    validateWorldModules(materializeNativeValues(world));
    return;
  }
  validateEntityCollection(world.entities);
  validateOrderedRecord(
    world.commandReceipts,
    (entry) =>
      hasRecordFields(entry, ['digest', 'outcome']) &&
      typeof entry.digest === 'string' &&
      !!entry.outcome &&
      typeof entry.outcome === 'object' &&
      Object.hasOwn(entry.outcome, 'ok') &&
      typeof (entry.outcome as { ok: unknown }).ok === 'boolean' &&
      Object.hasOwn(entry.outcome, 'code') &&
      typeof (entry.outcome as { code: unknown }).code === 'string' &&
      Object.hasOwn(entry.outcome, 'message') &&
      typeof (entry.outcome as { message: unknown }).message === 'string',
  );
  validateWorldPresentation(world);
  validateMapMarkers(world);
  const originalObservations = new Map<string, string>();
  const validatePersonalOriginals = (
    evidence: {
      actorId: string;
      observation?: import('./perception-evidence.js').ObservationContribution;
      observations?: import('./perception-evidence.js').ObservationContribution[];
    },
    actorId: string,
  ) => {
    if (evidence.actorId !== actorId) throw new Error('Foreign personal evidence owner.');
    for (const observation of [
      ...(evidence.observation ? [evidence.observation] : []),
      ...(evidence.observations ?? []),
    ]) {
      validateObservationContribution(observation, originalObservations);
      if (observation.observer.actorId !== actorId || observation.acquiredAt > world.simTime)
        throw new Error('Foreign or future personal observation.');
    }
  };
  for (const [actorId, entries] of Object.entries(world.experience?.awareness ?? {}))
    for (const entry of entries) {
      validateEventEvidence(entry);
      validatePersonalOriginals(entry, actorId);
      if (entry.retention) validateExperienceRetention(entry.retention, actorId);
      if (entry.sourceReceipt) validatePersonalReceiptLocator(entry.sourceReceipt, actorId);
    }
  if (
    !world.timePolicy ||
    !Number.isFinite(world.timePolicy.normalGameSecondsPerSecond) ||
    world.timePolicy.normalGameSecondsPerSecond <= 0
  )
    throw new Error('Invalid selected normal-time rate.');
  validatePerceptionEvidenceState(world, originalObservations);
  validateTemporalEvidenceState(world, world.experience?.temporal);
  for (const [actorId, revision] of Object.entries(world.experience?.privacyRevisions ?? {}))
    if (!isSafeRecordId(actorId) || !Number.isSafeInteger(revision) || revision < 0)
      throw new Error('Invalid personal evidence revision.');
  for (const entity of entityValues(world.entities))
    if (
      entity.actor?.attentionCapacity !== undefined &&
      (!Number.isSafeInteger(entity.actor.attentionCapacity) ||
        entity.actor.attentionCapacity < 1 ||
        entity.actor.attentionCapacity > selectedAttentionPolicy(world).maximumCapacity)
    )
      throw new Error('Invalid actor attention capacity.');
  for (const owner of Object.values(world.perceptionEvidence ?? {}))
    if (owner.attention !== undefined) {
      validateAttentionState(owner.attention, selectedAttentionPolicy(world), owner.observer!);
      for (const annotation of Object.values(owner.attention.annotations)) {
        const body = receivedAttentionSource(owner, annotation.sourceId, annotation.leaseId);
        if (
          !body ||
          body.field.id !== annotation.leaseId ||
          annotation.exposure.track !==
            receivedTrackKey(
              currentFacetGrant(owner, body).exposure,
              currentFacetGrant(owner, body).channel,
            )
        )
          throw new Error('Attention annotation has no matching received source.');
      }
    }
  for (const [actorId, entries] of Object.entries(world.memories))
    for (const memory of entries) {
      if (memory.retention) validateExperienceRetention(memory.retention, actorId);
      if (memory.sourceReceipt) validatePersonalReceiptLocator(memory.sourceReceipt, actorId);
      if (memory.actorId !== actorId) throw new Error('Foreign personal memory owner.');
      if (
        !['episode', 'belief', 'reflection', 'impression'].includes(memory.kind) ||
        (memory.kind === 'impression') !== (memory.impression !== undefined)
      )
        throw new Error('Invalid personal memory kind.');
      if (memory.impression) {
        validateRememberedImpression(memory.impression, actorId, world.simTime);
        if (!impressionFits(memory, selectedTemporalPolicy(world).impression))
          throw new Error('Remembered impression exceeds installed limits.');
        if (memory.evidence || memory.observation || memory.observations || memory.manifest)
          throw new Error('A remembered impression cannot masquerade as exact evidence.');
      }
      if (memory.evidence) {
        validateEventEvidence(memory.evidence);
        validatePersonalOriginals(memory.evidence, actorId);
      }
      for (const observation of [
        ...(memory.observation ? [memory.observation] : []),
        ...(memory.observations ?? []),
      ]) {
        validateObservationContribution(observation, originalObservations);
        if (observation.observer.actorId !== actorId || observation.acquiredAt > world.simTime)
          throw new Error('Foreign or future personal observation.');
      }
      if (memory.manifest) {
        validateExperienceManifest(memory.manifest, originalObservations);
        if (
          memory.manifest.observations.some(
            (observation) =>
              observation.observer.actorId !== actorId || observation.acquiredAt > world.simTime,
          )
        )
          throw new Error('Foreign or future remembered observation.');
      }
    }
  for (const [actorId, entries] of Object.entries(world.experience?.summaries ?? {}))
    for (const summary of entries) {
      if (summary.retention) validateExperienceRetention(summary.retention, actorId);
      if (
        !Array.isArray(summary.sources) ||
        summary.sources.some((source) => !validPersonalSourceRef(source))
      )
        throw new Error('Invalid exact summary sources.');
      validateExperienceManifest(summary.manifest, originalObservations);
      if (
        summary.manifest.observations.some(
          (observation) =>
            observation.observer.actorId !== actorId || observation.acquiredAt > world.simTime,
        )
      )
        throw new Error('Foreign or future summary observation.');
    }
  validateSocialPolicy(world);
  validateCombatEncounters(world);
  for (const event of world.events) {
    validateNativeText(event.text);
    if (event.narration !== undefined) validateNarration(event.narration);
  }
  const interval = world.nativeInterval;
  if (
    interval !== undefined &&
    (!hasRecordFields(interval, ['remainingSeconds'], ['endsAt']) ||
      !Number.isFinite(interval.remainingSeconds) ||
      interval.remainingSeconds <= TIME_EPSILON ||
      interval.remainingSeconds > BASE_TIME_POLICY.idleHorizonSeconds ||
      (interval.endsAt !== undefined &&
        (!Number.isFinite(interval.endsAt) ||
          Math.abs(interval.endsAt - world.simTime - interval.remainingSeconds) > TIME_EPSILON)))
  )
    throw new Error('Invalid saved native interval progress.');
  validateWorkState(world);
  validateAppraisals(world);
  validateFamilyTree(world);
  validateResourceReservations(world);
  validateParticipation(world);
  validateKnowledge(world);
  for (const [actorId, mind] of Object.entries(world.minds ?? {})) {
    if (
      !entityGet(world.entities, actorId)?.actor ||
      !mind ||
      !Array.isArray(mind.documents) ||
      !Array.isArray(mind.records) ||
      mind.documents.length > MIND_LIMITS.documents ||
      mind.records.length > MIND_LIMITS.records
    )
      throw new Error('Invalid saved personal mind owner.');
    const documents = new Set(mind.documents.map((document) => document.id));
    for (const record of mind.records)
      if (
        !record ||
        !isSafeRecordId(record.id) ||
        !Number.isSafeInteger(record.revision) ||
        record.revision < 0 ||
        !documents.has(record.documentId) ||
        (record.subjectId !== null && !validObserverSubject(record.subjectId))
      )
        throw new Error('Invalid saved personal interpretation subject.');
  }
  validateObserverIdentities(world);
  // Disposable development saves use current-state validation, not per-feature version gates.
  // docs/save-and-load.md#active-development-policy
  if (!world.moduleManifest) throw new Error('World module manifest is missing.');
  validateStatusEffects(world);
  validateNativeWork(world);
  validateAssemblies(world);
  validateHearthDefinitions(world);
  validateSpatialWorld(world);
  validatePlaces(world);
  validateInventionPolicy(world.inventionPolicy);
  validateInventionAttribution(world);
  validateInstalledRecipes(world);
  validateGatheringTools(world);
  validateGatheringPolicy(world.gatheringPolicy);
  if (world.workBatchPolicy !== undefined) validateWorkBatchPolicy(world.workBatchPolicy);
  validateInstalledActivityRequests(world);
  validateEquipment(world);
  validateContactDefense(world);
  validateRanged(world);
  validateAttackExecutions(world);
  validateEvasion(world);
  validateFoodPreparations(world);
  validateFiniteCasts(world);
  for (const definition of Object.values(world.itemDefinitions)) {
    if (definition.tracksMaterialOrigins !== undefined && definition.tracksMaterialOrigins !== true)
      throw new Error('Invalid material-origin capability.');
    if (
      definition.stockShape !== undefined &&
      (!hasRecordFields(definition.stockShape, ['usableLengthMeters']) ||
        typeof definition.stockShape.usableLengthMeters !== 'number' ||
        !Number.isFinite(definition.stockShape.usableLengthMeters) ||
        definition.stockShape.usableLengthMeters <= 0)
    )
      throw new Error('Invalid finite material stock dimensions.');
    if (
      (definition.icon !== undefined && typeof definition.icon !== 'string') ||
      (definition.gatherLabel !== undefined && typeof definition.gatherLabel !== 'string')
    )
      throw new Error('Invalid item presentation.');
    if (!validName(definition)) throw new Error('Invalid canonical item name or name grammar.');
    if (definition.melee && !validMelee(definition.melee))
      throw new Error('Invalid melee definition.');
    if (definition.armor !== undefined && !validArmor(world, definition))
      throw new Error('Invalid armor definition.');
    if (
      definition.recipeRecord &&
      (definition.recipeRecord.disclosure !== 'method' ||
        !isDefinitionPin(definition.recipeRecord.method))
    )
      throw new Error('Invalid recipe-record capability.');
    if (
      definition.inscription !== undefined &&
      (typeof definition.inscription !== 'string' ||
        !definition.inscription.trim() ||
        definition.inscription.length > 600)
    )
      throw new Error('Invalid item inscription.');
  }
  validateItemHandling(world);
  for (const recipe of Object.values(world.recipes)) {
    if (recipe.provenance.source === 'authored-world') continue;
    const authority = recipe.provenance?.authority;
    if (
      !authority ||
      !['player', 'agent'].includes(authority.origin) ||
      !Number.isSafeInteger(authority.policyRevision) ||
      authority.policyRevision < 1 ||
      authority.policyRevision > world.inventionPolicy.revision
    )
      throw new Error('Missing or invalid saved invention origin.');
  }
  validateAgency(world);
  for (const entity of entityValues(world.entities))
    if (entity.actor?.agency.semantic !== undefined)
      validateSemanticContinuation(entity.actor.agency.semantic);
  validateSocialOffers(world);
  validateActionExperience(world);
  validatePractice(world);
  validateCoaching(world);
  validateModuleManifest(world.moduleManifest);
  validateBodyPolicy(
    world.moduleManifest.bodyPolicy,
    world.moduleManifest.definitions,
    new Set(world.statusEffectPolicy.definitions.map((d) => d.id)),
    world.itemDefinitions,
    world.statusEffectPolicy.definitions,
  );
  validateCognitionPolicy(world, world.cognitionPolicy);
  validateNativeResponseProfiles(world);
  validateNativeForagingProfiles(world);
  validateSupplyOpportunities(world);
  validatePersonalSocialEvidence(world);
  validateReincarnation(world);
  validateAppearanceState(world);
  validateRangedActions(world);
  validateNativeStrikes(world);
  validateTerritorialThreats(world);
  const healthDefinition = world.moduleManifest.definitions.find(
    (definition) => definition.implementation === 'native-health-v1',
  );
  const senseImplementations = new Map(
    world.moduleManifest.senses.map((sense) => [sense.id, sense.implementation] as const),
  );
  for (const e of entityValues(world.entities)) {
    validateSensoryProgress(world, e);
    validateGatheringBinding(world, e);
    if (
      e.heat &&
      (!hasRecordFields(e.heat, ['fuelSeconds', 'lit'], ['establishedBy']) ||
        !Number.isFinite(e.heat.fuelSeconds) ||
        e.heat.fuelSeconds < 0 ||
        typeof e.heat.lit !== 'boolean' ||
        (Object.hasOwn(e.heat, 'establishedBy') &&
          (e.heat.fuelSeconds <= 0 ||
            !hasRecordFields(e.heat.establishedBy, ['actorId', 'occurrenceId']) ||
            !isSafeRecordId(e.heat.establishedBy.actorId) ||
            !isSafeRecordId(e.heat.establishedBy.occurrenceId))))
    )
      throw new Error('Invalid saved heat condition.');
    if (e.actor)
      validateNourishmentState(world.moduleManifest.bodyPolicy?.nourishmentProfiles, e.actor);
    if (
      e.actor?.capabilities &&
      (!hasRecordFields(e.actor.capabilities, [
        'cognition',
        'memory',
        'innerWorld',
        'speech',
        'language',
      ]) ||
        Object.values(e.actor.capabilities).some((value) => typeof value !== 'boolean'))
    )
      throw new Error('Invalid actor capabilities.');
    if (e.icon !== undefined && typeof e.icon !== 'string')
      throw new Error('Invalid entity presentation.');
    if (!validName(e)) throw new Error('Invalid canonical entity name or name grammar.');
    if (
      e.actor &&
      (['fullness', 'energy', 'fullnessRevision', 'energyRevision', 'knownTradeLots'].some((key) =>
        Object.hasOwn(e.actor!, key),
      ) ||
        (e.actor.capabilities && Object.hasOwn(e.actor.capabilities, 'needs')))
    )
      throw new Error('Unsupported actor storage fields.');
    validatePlacedHearth(world, e);
    validateHearthAction(world, e);
    if (
      e.resource &&
      (!Number.isSafeInteger(e.resource.quantity) ||
        e.resource.quantity < 0 ||
        (e.resource.revision !== undefined &&
          (!Number.isSafeInteger(e.resource.revision) || e.resource.revision < 0)))
    )
      throw new Error('Invalid gathering stock or revision.');
    if (e.actor)
      for (const definition of world.moduleManifest.definitions) {
        const value = readAttribute(world, e, definition);
        if (value !== undefined) validateAttributeValue(definition, value, e.actor, world);
      }
    if (e.actor?.body && (!Number.isFinite(e.actor.body.maxHealth) || e.actor.body.maxHealth <= 0))
      throw new Error('Invalid body maximum.');
    if (
      e.actor?.body &&
      (!hasRecordFields(e.actor.body.conditions, ['wetness', 'burning']) ||
        Object.values(e.actor.body.conditions).some(
          (value) => !Number.isFinite(value) || value < 0 || value > 100,
        ))
    )
      throw new Error('Invalid body conditions.');
    if (
      e.actor?.body &&
      healthDefinition?.nativeHealth?.precision === 'whole-points' &&
      (!Number.isSafeInteger(e.actor.health) || !Number.isSafeInteger(e.actor.body.maxHealth))
    )
      throw new Error('Whole-point bodies require integer health and capacity.');
    if (
      e.actor?.body &&
      (!Number.isFinite(e.actor.health) ||
        e.actor.health < 0 ||
        e.actor.health > e.actor.body.maxHealth)
    )
      throw new Error('Invalid authoritative body health.');
    if (e.actor?.body && !world.moduleManifest.bodyPolicy)
      throw new Error('Living bodies require an installed body policy.');
    validateNativeResponse(world, e);
    if (e.actor?.body && !e.actor.alive && !e.remains && !e.actor.pendingDeath)
      throw new Error('Dead bodies require saved remains.');
    if (e.remains) {
      const remains = e.remains;
      if (
        !e.actor?.body ||
        e.actor.alive ||
        (remains.sourceId !== e.id &&
          !(
            e.kind === world.moduleManifest.bodyPolicy?.reincarnation?.corpseKind &&
            entityGet(world.entities, remains.sourceId)?.actor?.controller === 'player' &&
            entityGet(world.entities, remains.sourceId)?.kind !==
              world.moduleManifest.bodyPolicy?.reincarnation?.corpseKind &&
            !entityGet(world.entities, remains.sourceId)?.remains
          )) ||
        !Number.isFinite(remains.diedAt) ||
        remains.diedAt < 0 ||
        remains.diedAt > world.simTime ||
        !['fresh', 'rotting', 'removed'].includes(remains.phase) ||
        (remains.rotAt !== null &&
          (!Number.isFinite(remains.rotAt) || remains.rotAt <= remains.diedAt)) ||
        (remains.removeAt !== null &&
          (remains.rotAt === null ||
            !Number.isFinite(remains.removeAt) ||
            remains.removeAt <= remains.rotAt)) ||
        typeof remains.harvested !== 'boolean' ||
        !Array.isArray(remains.yields) ||
        remains.yields.some(
          (yielded) =>
            !world.itemDefinitions[yielded.definitionId] ||
            !Number.isSafeInteger(yielded.quantity) ||
            yielded.quantity < 1,
        ) ||
        (remains.phase !== 'fresh' && remains.yields.length)
      )
        throw new Error('Invalid saved remains lifecycle.');
    }
    if (e.actor?.senses && !validSenseBinding(e.actor.senses, senseImplementations))
      throw new Error('Invalid actor sense bindings.');
    validateConditionEpisodes(world, e);
    const inspection = e.actor?.inventoryInspection;
    if (
      inspection &&
      (!Number.isSafeInteger(inspection.revision) ||
        inspection.revision < 0 ||
        typeof inspection.scope !== 'string' ||
        inspection.scope.length > 16000 ||
        (inspection.containerId !== undefined &&
          (typeof inspection.containerId !== 'string' ||
            !inspection.containerId ||
            inspection.containerId.length > 120)) ||
        typeof inspection.after !== 'string' ||
        inspection.after.length > 120 ||
        typeof inspection.more !== 'boolean' ||
        !Array.isArray(inspection.itemIds) ||
        inspection.itemIds.length > 16 ||
        new Set(inspection.itemIds).size !== inspection.itemIds.length ||
        inspection.itemIds.some((id) => typeof id !== 'string' || !id || id.length > 120) ||
        !validName(inspection.containerName) ||
        !Array.isArray(inspection.itemNames) ||
        inspection.itemNames.length !== inspection.itemIds.length ||
        inspection.itemNames.some((name) => !validName(name)) ||
        !Array.isArray(inspection.evidenceIds) ||
        inspection.evidenceIds.length !== inspection.itemIds.length + 1 ||
        new Set(inspection.evidenceIds).size !== inspection.evidenceIds.length ||
        inspection.evidenceIds.some((id) => typeof id !== 'string' || !isSafeRecordId(id)))
    )
      throw new Error('Invalid saved inventory inspection.');
    if (
      e.actor?.combatReadyAt !== undefined &&
      (!finite(e.actor.combatReadyAt) || e.actor.combatReadyAt < 0)
    )
      throw new Error('Invalid attack recovery deadline.');
    for (const contact of Object.values(e.actor?.contacts ?? {})) {
      object(contact, ['id', 'senseId', 'detail', 'enteredAt', 'changedAt']);
      if (
        !boundedText(contact.id, 100) ||
        !world.moduleManifest.senses.some(
          (s) => s.id === contact.senseId && s.implementation === 'body-contact-v1',
        ) ||
        !['present', 'moving'].includes(contact.detail) ||
        !finite(contact.enteredAt) ||
        !finite(contact.changedAt)
      )
        throw new Error('Invalid saved contact episode.');
    }
    for (const [id, state] of Object.entries(e.actor?.attributes ?? {})) {
      const d = attributeDefinition(world, id);
      if (!d || HOST_IMPLEMENTATIONS[d.implementation].storage !== 'attributes')
        throw new Error('Missing attribute definition or duplicate native value.');
      object(state, ['value', 'revision', 'concernActive']);
      if (
        d.concern?.mode === 'latched'
          ? typeof state.concernActive !== 'boolean'
          : state.concernActive !== undefined
      )
        throw new Error('Invalid concern episode.');
      validateAttributeValue(d, state.value);
      if (!Number.isSafeInteger(state.revision) || state.revision < 0)
        throw new Error('Invalid attribute revision.');
    }
    if (e.replenisher) {
      object(e.replenisher, ['attributeId', 'remaining', 'revision']);
      if (
        !attributeDefinition(world, e.replenisher.attributeId)?.reservoir ||
        !finite(e.replenisher.remaining) ||
        e.replenisher.remaining < 0 ||
        e.replenisher.remaining > 1e9 ||
        (e.replenisher.revision !== undefined &&
          (!Number.isSafeInteger(e.replenisher.revision) || e.replenisher.revision < 0))
      )
        throw new Error('Invalid replenishment source.');
    }
    const fireAction = e.actor?.action;
    if (fireAction && !nativeCommandSupported(world, fireAction.type))
      throw new Error('Active work requires its installed action support.');
    if (fireAction?.fireGuard !== undefined) {
      const guard = fireAction.fireGuard;
      if (
        !guard ||
        Object.keys(guard).sort().join(',') !== 'definition,minimumHeld,onlyWhenLow' ||
        fireAction.type !== 'tend-fire' ||
        fireAction.fireOperation !== 'fuel' ||
        !isDefinitionPin(guard.definition) ||
        !Number.isSafeInteger(guard.minimumHeld) ||
        guard.minimumHeld < 0 ||
        typeof guard.onlyWhenLow !== 'boolean' ||
        !activityHostForCommand(world, 'tend-fire') ||
        !world.itemDefinitions[guard.definition.id] ||
        !isFuel(world.itemDefinitions[guard.definition.id]!) ||
        !sameDefinitionPin(
          guard.definition,
          definitionPin(world.itemDefinitions[guard.definition.id]!),
        ) ||
        !fireAction.itemId ||
        !entityGet(world.entities, fireAction.itemId)?.item ||
        !sameDefinitionPin(
          entityGet(world.entities, fireAction.itemId)!.item!.definitionPin,
          guard.definition,
        )
      )
        throw new Error('Invalid saved guarded fuel action.');
    }
    const activeAction = e.actor?.action;
    if (
      activeAction?.targetLife !== undefined &&
      // Follow's required participant binding is validated with its complete
      // continuation record by validateAgency above.
      activeAction.type !== 'follow' &&
      (!['strike', 'hunt', 'aim', 'shoot-once'].includes(activeAction.type) ||
        !Number.isSafeInteger(activeAction.targetLife) ||
        activeAction.targetLife < 0)
    )
      throw new Error('Invalid saved attack life.');
    if (activeAction?.lethalPermission) {
      const permission = activeAction.lethalPermission;
      if (
        !['strike', 'hunt', 'aim', 'shoot-once'].includes(activeAction.type) ||
        !validLethalPermission(permission) ||
        permission.actorId !== e.id ||
        permission.sourceLife !== (e.actor!.physicalLife ?? 0) ||
        (activeAction.targetId !== undefined && permission.targetId !== activeAction.targetId) ||
        (activeAction.targetLife !== undefined &&
          permission.targetLife !== activeAction.targetLife) ||
        typeof permission.attackDigest !== 'string' ||
        !permission.attackDigest
      )
        throw new Error('Invalid saved lethal permission.');
    }
    if (
      activeAction?.requiresLethalReview !== undefined &&
      (!['strike', 'hunt', 'aim', 'shoot-once'].includes(activeAction.type) ||
        typeof activeAction.requiresLethalReview !== 'boolean')
    )
      throw new Error('Invalid saved attack origin.');
    if (
      activeAction?.type === 'treat-scar' &&
      (!bodyPolicy(world)?.reincarnation?.scars.some((scar) => scar.id === activeAction.scarId) ||
        !activeAction.targetId)
    )
      throw new Error('Invalid saved scar treatment.');
    if (
      e.actor?.action?.type === 'strike' &&
      (!strikeDefinition(e.actor.action.definitionId, world, e.actor.action.weaponItemId) ||
        strikeDefinition(e.actor.action.definitionId, world, e.actor.action.weaponItemId)
          ?.version !== e.actor.action.definitionVersion)
    )
      throw new Error('Missing active strike definition.');
    if (
      e.actor?.action?.type === 'strike' &&
      e.actor.action.strikePhase &&
      (!['windup', 'active', 'recovery'].includes(e.actor.action.strikePhase ?? '') ||
        (e.actor.action.strikePhase !== 'recovery' && e.actor.action.strikeOutcome !== undefined) ||
        (e.actor.action.strikePhase === 'recovery' &&
          (!['hit', 'miss'].includes(e.actor.action.strikeOutcome ?? '') ||
            e.actor.combatReadyAt === undefined)))
    )
      throw new Error('Invalid saved melee phase.');
    if (
      activeAction?.strikeHeading !== undefined &&
      (activeAction.type !== 'strike' ||
        !activeAction.strikePhase ||
        !activeAction.weaponItemId ||
        e.actor?.controller !== 'player' ||
        !finite(activeAction.strikeHeading) ||
        activeAction.strikeHeading < -Math.PI ||
        activeAction.strikeHeading >= Math.PI)
    )
      throw new Error('Invalid saved strike aim.');
    validateStrikeMotion(world, e);
    validateNativeFeeding(world, e);
    if (
      e.actor?.action?.type === 'replenish' &&
      (!attributeDefinition(world, e.actor.action.attributeId ?? '')?.reservoir ||
        attributeDefinition(world, e.actor.action.attributeId ?? '')?.version !==
          e.actor.action.definitionVersion ||
        canonicalJson(e.actor.action.resourceDefinition) !==
          canonicalJson(
            definitionPin(attributeDefinition(world, e.actor.action.attributeId ?? '')!),
          ))
    )
      throw new Error('Missing active action definition.');
  }
}
