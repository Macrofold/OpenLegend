import { entityGet, entityValues } from './entity-collection.js';
import { emit, emitObservedOccurrence, outcome } from './events.js';
import { nextId } from './data.js';
import { canSpeak, supportsManualWork } from './living.js';
import { activelyParticipates } from './participation-state.js';
import { capabilityBlocked } from './status-capabilities.js';
import { seesEntity, visionQuery } from './perception.js';
import { canReachEntity } from './spatial.js';
import { worldSupport } from './spatial-state.js';
import { definitionPin } from './world-modules.js';
import { sameDefinitionPin } from './state-owners.js';
import { isSafeRecordId } from './records.js';
import { finishPlanAction } from './agency.js';
import { occurrenceFor } from './action-experience.js';
import { person, subjectNarration } from './narration.js';
import { admitWork, requireAllocation, releaseWork, chargeWork } from './work-budget.js';
import {
  competenceValue,
  creditCoaching,
  practiceDefinition,
  validReleaseSupport,
  coachingText,
  type PracticeCoaching,
  type ReleaseSupport,
} from './practical-competence.js';
import type { AttributeDefinition, DefinitionPin } from './world-modules.js';
import type { ProjectileFlight } from './ranged.js';
import type { Action, Command, Entity, Outcome, WorldEvent, WorldState } from './types.js';

export interface CoachingEpisode {
  id: string;
  learnerId: string;
  coachId: string;
  pin: DefinitionPin;
  initiatorId: string;
  learnerLife: number;
  coachLife: number;
  observed: ReleaseSupport;
  observationEventId?: string;
  settlement?: 'completed' | 'interrupted';
  actions: Record<string, string>;
  startedAt?: number;
}
type CoachingCommand = Extract<Command, { type: 'coaching' }>;
/** Ending consent admits no new physical work; the current participant/episode is
 * still checked by coachingProblem before any effect. */
export function endsCoachingConsent(command: Command): boolean {
  return command.type === 'coaching' && command.operation === 'withdraw';
}
const allocation = { live: 1, retainedBytes: 2048, subscriptions: 2 };
const available = (
  world: WorldState,
  entity: Entity | undefined,
  profile: PracticeCoaching,
): entity is Entity =>
  !!entity?.actor?.alive &&
  !entity.actor.incapacitated &&
  !entity.retirement &&
  activelyParticipates(entity) &&
  (!profile.eligibility.manualWork || supportsManualWork(entity)) &&
  (profile.eligibility.communication !== 'spoken' || canSpeak(entity)) &&
  worldSupport(entity) !== null &&
  !capabilityBlocked(world, entity, 'actions') &&
  !capabilityBlocked(world, entity, 'speech');
export function coachingFor(world: WorldState, actorId: string): CoachingEpisode | undefined {
  const id = entityGet(world.entities, actorId)?.actor?.coachingEpisodeId;
  const episode = id ? world.coachingEpisodes?.[id] : undefined;
  return episode && [episode.learnerId, episode.coachId].includes(actorId) ? episode : undefined;
}
/** Saved allocation must belong to the same real episode and installed law. */
export function ownsCoachingWork(
  world: WorldState,
  id: string,
  actorId: string,
  pin: DefinitionPin,
  moduleId: string,
): boolean {
  const episode = world.coachingEpisodes?.[id];
  return (
    !!episode &&
    episode.id === id &&
    episode.initiatorId === actorId &&
    episode.pin.id === moduleId &&
    sameDefinitionPin(episode.pin, pin)
  );
}
function parties(
  world: WorldState,
  episode: CoachingEpisode,
): [Entity | undefined, Entity | undefined] {
  return [entityGet(world.entities, episode.learnerId), entityGet(world.entities, episode.coachId)];
}
const life = (person: Entity) => person.actor?.physicalLife ?? 0;
const revoked = (world: WorldState, actor: string, id: string) =>
  world.experience?.forgotten[actor]?.includes(id) ||
  !!world.experience?.corrections?.[actor]?.[id];
const releaseEvidenceCurrent = (
  world: WorldState,
  actor: string,
  eventId: string,
  occurrenceId: string,
) => !revoked(world, actor, eventId) && !revoked(world, actor, occurrenceId);

function episodeValid(world: WorldState, episode: CoachingEpisode): boolean {
  const [learner, coach] = parties(world, episode);
  const definition = practiceDefinition(world, episode.pin.id);
  if (
    !definition?.practice?.coaching ||
    !sameDefinitionPin(definitionPin(definition), episode.pin) ||
    !learner?.actor?.alive ||
    !coach?.actor?.alive ||
    !activelyParticipates(learner) ||
    !activelyParticipates(coach) ||
    life(learner) !== episode.learnerLife ||
    life(coach) !== episode.coachLife
  )
    return false;
  const profile = definition.practice!.coaching!;
  const together = episode.startedAt !== undefined;
  for (const participant of [learner, coach]) {
    if (!together && participant.id !== episode.initiatorId) continue;
    if (
      !available(world, participant, profile) ||
      !releaseEvidenceCurrent(
        world,
        participant.id,
        episode.observed.eventId,
        episode.observed.occurrenceId,
      )
    )
      return false;
    if (
      participant.id === coach.id &&
      (competenceValue(coach.actor!, definition) !== 1 ||
        !episode.observationEventId ||
        revoked(world, coach.id, episode.observationEventId))
    )
      return false;
  }
  return (
    !together ||
    (seesEntity(world, learner, coach) &&
      seesEntity(world, coach, learner) &&
      canReachEntity(world, learner, coach, profile.communicationRange))
  );
}

interface PersonalPracticeChoice {
  observed: ReleaseSupport;
  observationEventId?: string;
}
function ownPractice(
  world: WorldState,
  learner: Entity,
  attribute: string,
  selected?: string,
): ReleaseSupport | undefined {
  const releases = learner.actor?.practice?.[attribute]?.releases ?? [];
  for (let index = releases.length - 1; index >= 0; index--) {
    const support = releases[index]!;
    if (
      (selected === undefined || selected === support.eventId) &&
      releaseEvidenceCurrent(world, learner.id, support.eventId, support.occurrenceId)
    )
      return support;
  }
}
export function witnessedPractice(
  world: WorldState,
  coach: Entity,
  learner: Entity,
  attribute: string,
  selected?: string,
): PersonalPracticeChoice | undefined {
  const evidence = world.experience?.awareness[coach.id] ?? [];
  for (let index = evidence.length - 1; index >= 0; index--) {
    const entry = evidence[index]!;
    const data = entry.eventData;
    if (
      entry.eventType !== 'coaching-observed' ||
      !data ||
      data['practiceLearnerId'] !== learner.id ||
      data['practiceLearnerLife'] !== life(learner) ||
      data['practiceAttributeId'] !== attribute ||
      revoked(world, coach.id, entry.eventId)
    )
      continue;
    const release = data['observedShotEventId'];
    const occurrenceId = data['observedShotOccurrenceId'];
    if (
      typeof release === 'string' &&
      typeof occurrenceId === 'string' &&
      (selected === undefined || release === selected) &&
      releaseEvidenceCurrent(world, coach.id, release, occurrenceId)
    ) {
      return { observed: { eventId: release, occurrenceId }, observationEventId: entry.eventId };
    }
  }
}
function feedbackParts(world: WorldState, actor: Entity, command: CoachingCommand) {
  if (command.operation === 'withdraw' || !command.practiceAttemptId) return;
  const other = entityGet(world.entities, command.targetId);
  if (!other) return;
  const learner = command.operation === 'give' ? other : actor;
  const coach = command.operation === 'give' ? actor : other;
  const part: PersonalPracticeChoice | undefined =
    command.operation === 'give'
      ? witnessedPractice(world, coach, learner, command.attributeId, command.practiceAttemptId)
      : (() => {
          const observed = ownPractice(
            world,
            learner,
            command.attributeId,
            command.practiceAttemptId,
          );
          return observed && { observed };
        })();
  if (!part) return;
  const prior = coachingFor(world, other.id);
  const matching =
    prior &&
    prior.settlement === undefined &&
    prior.startedAt === undefined &&
    prior.initiatorId === other.id &&
    prior.learnerId === learner.id &&
    prior.coachId === coach.id &&
    prior.learnerLife === life(learner) &&
    prior.coachLife === life(coach) &&
    prior.pin.id === command.attributeId &&
    prior.observed.eventId === part.observed.eventId &&
    prior.observed.occurrenceId === part.observed.occurrenceId &&
    episodeValid(world, prior)
      ? prior
      : undefined;
  return { part, matching, learner, coach };
}
export function coachingProblem(
  world: WorldState,
  actor: Entity,
  command: CoachingCommand,
): Outcome | null {
  const definition = practiceDefinition(world, command.attributeId);
  const profile = definition?.practice?.coaching;
  const reject = () =>
    outcome(
      false,
      'coaching-unavailable',
      profile?.presentation.unavailable ?? 'This selected activity is unavailable.',
    );
  const other = entityGet(world.entities, command.targetId);
  const episode = coachingFor(world, actor.id);
  if (command.operation === 'withdraw') {
    return episode &&
      episode.id === command.episodeId &&
      episode.pin.id === command.attributeId &&
      actor.id !== command.targetId &&
      [episode.learnerId, episode.coachId].includes(command.targetId)
      ? null
      : reject();
  }
  if (
    !definition?.practice?.coaching ||
    !profile ||
    !available(world, actor, profile) ||
    !available(world, other, profile) ||
    actor.id === other.id ||
    !seesEntity(world, actor, other) ||
    !seesEntity(world, other, actor) ||
    !canReachEntity(world, actor, other, profile.communicationRange) ||
    actor.actor!.action ||
    episode ||
    (command.operation === 'give' && competenceValue(actor.actor!, definition) !== 1)
  )
    return reject();
  const selection = feedbackParts(world, actor, command);
  if (!selection)
    return outcome(false, 'observation-required', profile.presentation.observationRequired);
  if (!selection.matching) requireAllocation(world, actor.id, definition.id, allocation);
  return null;
}
export function coachingChoiceOutcome(definition: AttributeDefinition): Outcome {
  return outcome(true, 'coaching-ended', definition.practice!.coaching!.presentation.endResult);
}
export function applyCoaching(
  world: WorldState,
  actor: Entity,
  command: CoachingCommand,
  events: WorldEvent[],
): Outcome {
  const problem = coachingProblem(world, actor, command);
  if (problem) return problem;
  if (command.operation !== 'withdraw') throw new Error('Feedback starts through ordinary work.');
  const definition = practiceDefinition(world, command.attributeId)!;
  closeCoaching(world, coachingFor(world, actor.id)!, events, 'withdrawn', actor);
  return coachingChoiceOutcome(definition);
}
export function registerFeedback(
  world: WorldState,
  actor: Entity,
  action: Action,
  command: CoachingCommand,
): void {
  const selection = feedbackParts(world, actor, command);
  if (!selection) throw new Error('Feedback choice changed before admission.');
  const definition = practiceDefinition(world, command.attributeId)!;
  const { part, matching, learner, coach } = selection;
  const episode: CoachingEpisode = matching ?? {
    id: nextId(world, 'coaching'),
    initiatorId: actor.id,
    learnerId: learner.id,
    learnerLife: life(learner),
    coachId: coach.id,
    coachLife: life(coach),
    pin: definitionPin(definition),
    observed: part.observed,
    actions: {},
  };
  if (!matching) {
    admitWork(world, {
      id: episode.id,
      actorId: actor.id,
      moduleId: definition.id,
      definitionPin: episode.pin,
      limit: { tests: 32, effects: 8 },
      allocation,
    });
    (world.coachingEpisodes ??= {})[episode.id] = episode;
  }
  if (part.observationEventId) episode.observationEventId = part.observationEventId;
  action.coachingEpisodeId = episode.id;
  actor.actor!.coachingEpisodeId = episode.id;
  episode.actions[actor.id] = action.id;
  if (matching) episode.startedAt = world.simTime;
}

export interface PracticeWatch {
  release: ReleaseSupport;
  attribute: DefinitionPin;
  witnesses: { actorId: string; life: number }[];
}

export function capturePracticeWatch(
  world: WorldState,
  learner: Entity,
  target: Entity,
  event: WorldEvent,
  release: ReleaseSupport,
  attribute: DefinitionPin,
): PracticeWatch | undefined {
  const witnesses = event.audience.flatMap((id) => {
    if (id === learner.id) return [];
    const observer = entityGet(world.entities, id);
    if (
      !observer?.actor ||
      !seesEntity(world, observer, learner) ||
      !seesEntity(world, observer, target) ||
      !world.experience?.awareness[id]?.some(
        (entry) => entry.eventId === event.id && entry.modality === 'observed',
      )
    )
      return [];
    return [{ actorId: id, life: life(observer) }];
  });
  return witnesses.length ? { release, attribute, witnesses } : undefined;
}

export function recordPracticeObservation(
  world: WorldState,
  flight: ProjectileFlight,
  learner: Entity,
  target: Entity,
  result: string,
  events: WorldEvent[],
): void {
  const watch = flight.practiceWatch;
  const definition = watch && practiceDefinition(world, watch.attribute.id);
  if (
    !watch ||
    !definition?.practice?.coaching ||
    !sameDefinitionPin(definitionPin(definition), watch.attribute)
  )
    return;
  const witnesses = watch.witnesses.flatMap((witness) => {
    chargeWork({ tests: 1 });
    const observer = entityGet(world.entities, witness.actorId);
    return observer?.actor &&
      life(observer) === witness.life &&
      activelyParticipates(observer) &&
      !revoked(world, observer.id, watch.release.eventId) &&
      seesEntity(world, observer, target) &&
      visionQuery(world, observer)({ id: flight.id, position: flight.position, height: 0 })
      ? [observer.id]
      : [];
  });
  if (witnesses.length)
    emitObservedOccurrence(
      world,
      events,
      'coaching-observed',
      definition.practice!.coaching!.presentation.observedEvent,
      witnesses,
      learner,
      undefined,
      {
        observedShotEventId: watch.release.eventId,
        observedShotOccurrenceId: watch.release.occurrenceId,
        practiceLearnerId: learner.id,
        practiceLearnerLife: life(learner),
        practiceAttributeId: definition.id,
        practiceResult: result,
      },
      flight.position,
      'private',
    );
}

export function feedbackWaiting(world: WorldState, actor: Entity, action: Action): boolean {
  const episode = coachingFor(world, actor.id);
  return action.type === 'coaching' && !!episode && episode.startedAt === undefined;
}
export function completeFeedback(
  world: WorldState,
  actor: Entity,
  action: Action,
  events: WorldEvent[],
): void {
  const episode = coachingFor(world, actor.id);
  if (
    !episode ||
    !episodeValid(world, episode) ||
    !episode.observationEventId ||
    episode.startedAt === undefined
  ) {
    if (episode) closeCoaching(world, episode, events, 'interrupted', actor);
    return;
  }
  const definition = practiceDefinition(world, episode.pin.id)!;
  if (world.simTime - episode.startedAt + 1e-7 < definition.practice!.coaching!.feedbackSeconds)
    return;
  const [learner, coach] = parties(world, episode);
  const learnerOccurrence = occurrenceFor(world, learner!.id, episode.actions[learner!.id]!);
  const coachOccurrence = occurrenceFor(world, coach!.id, episode.actions[coach!.id]!);
  if (
    !learnerOccurrence ||
    !coachOccurrence ||
    learnerOccurrence.revoked ||
    coachOccurrence.revoked
  ) {
    closeCoaching(world, episode, events, 'interrupted', actor);
    return;
  }
  const event = emit(
    world,
    events,
    'coaching-completed',
    subjectNarration(learner!, [
      'completed the chosen guided feedback with ',
      person(coach!.id, 'object'),
      '.',
    ]),
    learner,
    coach!.id,
    { semanticTrigger: true },
  );
  creditCoaching(
    world,
    learner!,
    definition,
    {
      eventId: event.id,
      observed: episode.observed,
      observationEventId: episode.observationEventId,
      coachId: coach!.id,
      learnerEvidenceId: learnerOccurrence.id,
      coachEvidenceId: coachOccurrence.id,
    },
    events,
  );
  const profile = definition.practice!.coaching!;
  for (const participant of [learner!, coach!]) {
    const own = participant.actor!.action;
    if (own?.coachingEpisodeId === episode.id) {
      const message =
        participant.id === episode.learnerId
          ? coachingText(profile, 'completeResult', {
              guidance: definition.practice!.guidance,
              remaining: Math.max(
                0,
                profile.coachedReleases -
                  participant.actor!.practice![definition.id]!.releases.length,
              ),
            })
          : profile.presentation.coachCompleteResult;
      const result = outcome(true, 'coaching-completed', message);
      finishPlanAction(world, participant.id, own.id, result);
      participant.actor!.action = null;
    }
  }
  releaseEpisode(world, episode);
}
function releaseEpisode(world: WorldState, episode: CoachingEpisode): void {
  for (const id of [episode.learnerId, episode.coachId]) {
    const actor = entityGet(world.entities, id)?.actor;
    if (actor?.coachingEpisodeId === episode.id) delete actor.coachingEpisodeId;
  }
  delete world.coachingEpisodes![episode.id];
  releaseWork(world, episode.id);
}
export function closeCoaching(
  world: WorldState,
  episode: CoachingEpisode,
  events: WorldEvent[],
  reason: string,
  source?: Entity,
): void {
  const profile = practiceDefinition(world, episode.pin.id)?.practice?.coaching;
  for (const id of [episode.learnerId, episode.coachId]) {
    const participant = entityGet(world.entities, id),
      action = participant?.actor?.action;
    if (action?.coachingEpisodeId === episode.id) {
      finishPlanAction(
        world,
        id,
        action.id,
        outcome(
          false,
          'cancelled',
          profile?.presentation.cancelResult ?? 'This activity ended without completion.',
        ),
      );
      participant!.actor!.action = null;
    }
  }
  const acting = source ?? entityGet(world.entities, episode.initiatorId);
  if (acting)
    emit(
      world,
      events,
      'coaching-ended',
      profile ? coachingText(profile, 'endedEvent', { reason }) : 'The selected activity ended.',
      acting,
      undefined,
      { episodeId: episode.id },
      'private',
    );
  releaseEpisode(world, episode);
}
export function reconcileCoaching(world: WorldState, events: WorldEvent[]): void {
  for (const episode of Object.values(world.coachingEpisodes ?? {})) {
    reconcileEpisode(world, episode, events);
  }
  // Prune once after the sweep, not after every ended episode: simultaneous
  // completions or interruptions must not repeatedly enumerate all other lessons.
  if (world.coachingEpisodes && !Object.keys(world.coachingEpisodes).length)
    delete world.coachingEpisodes;
}
/** Each feedback update checks only its own episode. The transition-end sweep still
 * closes affected requests/observation after edits, departure or evidence correction. */
export function reconcileActorCoaching(
  world: WorldState,
  actorId: string,
  events: WorldEvent[],
): void {
  const episode = coachingFor(world, actorId);
  if (episode) reconcileEpisode(world, episode, events);
}
function reconcileEpisode(world: WorldState, episode: CoachingEpisode, events: WorldEvent[]): void {
  chargeWork({ tests: 1 });
  if (
    !episodeValid(world, episode) ||
    Object.entries(episode.actions).some(
      ([id, action]) => entityGet(world.entities, id)?.actor?.action?.id !== action,
    )
  )
    closeCoaching(world, episode, events, 'interrupted');
}
export function validateCoaching(world: WorldState): void {
  for (const [id, episode] of Object.entries(world.coachingEpisodes ?? {})) {
    const definition = practiceDefinition(world, episode.pin.id);
    if (
      id !== episode.id ||
      ![episode.id, episode.learnerId, episode.coachId].every(isSafeRecordId) ||
      episode.learnerId === episode.coachId ||
      !definition?.practice?.coaching ||
      !sameDefinitionPin(definitionPin(definition), episode.pin) ||
      ![episode.learnerId, episode.coachId].includes(episode.initiatorId) ||
      ![episode.learnerLife, episode.coachLife].every(
        (life) => Number.isSafeInteger(life) && life >= 0,
      ) ||
      (episode.settlement !== undefined &&
        !['completed', 'interrupted'].includes(episode.settlement)) ||
      !world.workState?.invocations[episode.id] ||
      [episode.learnerId, episode.coachId].some(
        (id) =>
          (id === episode.initiatorId || episode.startedAt !== undefined) &&
          entityGet(world.entities, id)?.actor?.coachingEpisodeId !== episode.id,
      ) ||
      Object.entries(episode.actions).some(
        ([id, action]) =>
          ![episode.learnerId, episode.coachId].includes(id) ||
          entityGet(world.entities, id)?.actor?.action?.id !== action ||
          entityGet(world.entities, id)?.actor?.action?.coachingEpisodeId !== episode.id ||
          entityGet(world.entities, id)?.actor?.action?.type !== 'coaching' ||
          entityGet(world.entities, id)?.actor?.action?.stage !== 'working' ||
          entityGet(world.entities, id)?.actor?.action?.targetId !==
            (id === episode.learnerId ? episode.coachId : episode.learnerId) ||
          !entityGet(world.entities, id)?.actor?.action?.competencePin ||
          !sameDefinitionPin(
            entityGet(world.entities, id)!.actor!.action!.competencePin!,
            episode.pin,
          ),
      ) ||
      (episode.startedAt !== undefined &&
        (!Number.isFinite(episode.startedAt) ||
          episode.startedAt < 0 ||
          episode.startedAt > world.simTime ||
          (episode.settlement === undefined && Object.keys(episode.actions).length !== 2))) ||
      (Object.keys(episode.actions).length === 2 && episode.startedAt === undefined) ||
      !(episode.settlement || episode.actions[episode.initiatorId]) ||
      (episode.observationEventId !== undefined && !isSafeRecordId(episode.observationEventId)) ||
      (episode.startedAt !== undefined && !episode.observationEventId) ||
      !validReleaseSupport(
        world,
        episode.learnerId,
        definition.practice!.family,
        episode.observed,
      ) ||
      !Object.keys(episode.actions).length
    )
      throw new Error('Invalid current coaching episode.');
  }
  for (const entity of entityValues(world.entities)) {
    const episode = coachingFor(world, entity.id),
      action = entity.actor?.action;
    if (entity.actor?.coachingEpisodeId && !episode)
      throw new Error('Missing current coaching episode.');
    // Validate both directions: an orphan action would otherwise keep reaching
    // zero duration without a real episode able to complete or release its work.
    if (
      (action?.type === 'coaching' || action?.coachingEpisodeId) &&
      (!episode ||
        action.type !== 'coaching' ||
        action.coachingEpisodeId !== episode.id ||
        episode.actions[entity.id] !== action.id)
    )
      throw new Error('Invalid current coaching feedback action.');
  }
}
