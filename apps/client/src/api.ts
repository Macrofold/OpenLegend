import { adoptPrivateStateOwner, clearPrivateState } from './private-state';
import { runtimeApiPath } from './network-policies';
import { inCognitionLab } from './lab-location';
import { browserRequest, type BrowserReply } from './browser-network';
import { pruneAccessRequests } from './retained-request';
import type { AssetRevisionReference } from '@open-legend/assets';
import type {
  ApiResult,
  GamePatch,
  GameView,
  OperationsView,
  RecoveryIdentity,
  WorldCreationHostStatus,
  WorldAgentWorkResult,
  WorldCreationOperationView,
} from '@open-legend/protocol';

import { clearDraft, composerDraftScope } from './draft';
import {
  announceLogout,
  nextPresenceSequence,
  toolClientId,
  toolIdentityReady,
} from './tool-session';

async function prepareToolHeaders(): Promise<Record<string, string>> {
  await toolIdentityReady;
  return { 'X-OL-Client': toolClientId() };
}

let worldGeneration = '';
let viewScope = '';
let privateDraftNamespace = '';
let pendingStreamRecoveryOwner: string | undefined;
let pendingMemoryOwner: string | undefined;
let pendingComposerOwner: string | null = null;
let accessGeneration = 0;
let currentContacts = new Set<string>();
export class AccessError extends Error {}
/** An earlier private read lost its authority when the view changed. */
export class AccessScopeChangedError extends AccessError {}
/** A missing session is a normal entry state, distinct from a refused world grant. */
export class SignInRequiredError extends AccessError {}
/** Local drafts use a native namespace independent of this tab's connection.
 * Requests still use the complete viewScope and access-generation fence below.
 */
export function privateDraftScope(): string {
  if (!privateDraftNamespace)
    throw new Error('Refresh your access before opening private saved work.');
  return privateDraftNamespace;
}
/** The signed-in account's grant has no character here; it uses World operations instead. */
export class CharacterlessError extends AccessError {}
/** An empty target and a committed world awaiting runtime adoption are recoverable host states. */
export class WorldCreationHostError extends Error {
  constructor(readonly host: WorldCreationHostStatus) {
    super(host.message);
  }
}
/** A restore is still replacing the world; entry must wait for a fresh view. */
export class WorldLoadingError extends Error {}
export class LabUnavailableError extends Error {}
export function clearAccess(options?: {
  preservePendingCommands?: boolean;
  preserveLabComposer?: boolean;
  preserveRecoveryFor?: RecoveryIdentity;
}): void {
  pruneAccessRequests(!!options?.preservePendingCommands, options?.preserveRecoveryFor);
  if (!options?.preservePendingCommands) pendingMemoryOwner = undefined;
  pendingStreamRecoveryOwner = undefined;
  pendingComposerOwner = null;
  accessGeneration++;
  worldGeneration = '';
  viewScope = '';
  currentContacts.clear();
  privateDraftNamespace = '';
  const preservePrivate =
    options?.preservePendingCommands || (inCognitionLab && options?.preserveLabComposer);
  if (!preservePrivate) clearPrivateState();
}

/** A command receipt can outlive its stream, but belongs to the same private owner and timeline. */
export function commandRecoveryOwner(view: GameView): string | undefined {
  if (!view.access?.commandRecoveryScope) return undefined;
  return JSON.stringify([
    view.access.commandRecoveryScope,
    view.worldId,
    view.access.actorId,
    view.player.id,
    view.saveTimeline,
  ]);
}

/** Drop old read authority and hold permitted drafts and receipts until a fresh view proves ownership. */
export function invalidateStreamAccess(view: GameView): void {
  const owner = commandRecoveryOwner(view);
  const composer = inCognitionLab ? composerDraftScope(view) : null;
  clearAccess({
    preservePendingCommands: !!owner,
    preserveLabComposer: !!composer,
    preserveRecoveryFor: view.checkpoint,
  });
  pendingStreamRecoveryOwner = owner;
  pendingComposerOwner = composer;
}

export function acceptAccess(view: GameView): void {
  const nextPendingOwner = commandRecoveryOwner(view);
  const nextDraftOwner = composerDraftScope(view);
  const pendingOwnerChanged = !!pendingMemoryOwner && pendingMemoryOwner !== nextPendingOwner;
  const recovery = view.checkpoint;
  if (pendingComposerOwner && pendingComposerOwner !== nextDraftOwner) clearDraft();
  pendingComposerOwner = null;
  if (pendingStreamRecoveryOwner) {
    if (pendingStreamRecoveryOwner !== nextPendingOwner)
      clearAccess({
        preserveRecoveryFor: recovery,
        preserveLabComposer: inCognitionLab && !!nextDraftOwner,
      });
    pendingStreamRecoveryOwner = undefined;
  }
  pendingMemoryOwner = nextPendingOwner;
  currentContacts = new Set(
    view.entities.flatMap((entity) => [
      entity.id,
      ...(entity.assembly?.parts.map((part) => part.id) ?? []),
    ]),
  );
  const draftOwnerChanged = adoptPrivateStateOwner(nextDraftOwner);
  const keepCommands = !pendingOwnerChanged && !draftOwnerChanged;
  const generation = view.historyEpoch?.split(':')[0] ?? '';
  const scope = view.access?.scope ?? '';
  if (generation === worldGeneration && scope === viewScope) {
    if (!keepCommands) pruneAccessRequests(false, recovery);
    return;
  }
  accessGeneration++;
  worldGeneration = generation;
  viewScope = scope;
  privateDraftNamespace = view.access?.privateDraftScope ?? '';
  pruneAccessRequests(keepCommands, recovery);
}
export function eventsUrl(view: GameView): string {
  return `/api/events?client=${toolClientId()}&scope=${view.access?.scope ?? ''}&revision=${view.revision}`;
}
export function worldAgentProgressUrl(worldId: string, sessionId: string): string {
  const query = new URLSearchParams({
    worldId,
    sessionId,
    client: toolClientId(),
    scope: viewScope,
  });
  return `/api/world-agent/session/progress?${query}`;
}
/** These controls use the plan's original identity. Recovery never dispatches Start. */
export function worldCreationOperation(
  operation: 'start' | 'recover' | 'cancel',
  worldId: string,
  sessionId: string,
  planId: string,
  signal?: AbortSignal,
): Promise<WorldAgentWorkResult<WorldCreationOperationView>> {
  const send = operation === 'recover' ? postPrivateRead : post;
  return send(`/api/world-agent/creation/${operation}`, { worldId, sessionId, planId }, signal);
}

export function setWorldPaused(paused: boolean): Promise<ApiResult> {
  return post('/api/control', { paused });
}

function requireCreatedWorld(response: BrowserReply): void {
  if (response.status !== 503) return;
  const body = (response.body ?? {}) as { code?: string; data?: WorldCreationHostStatus };
  if (
    body.code === 'creation-host' &&
    body.data &&
    (body.data.status === 'awaiting-creation' ||
      body.data.status === 'host-unavailable' ||
      body.data.status === 'ready')
  )
    throw new WorldCreationHostError(body.data);
}

export async function getState(signal?: AbortSignal): Promise<GameView> {
  const response = await browserRequest(
    '/api/state',
    {
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
      headers: { 'X-OL-Client': toolClientId() },
    },
    undefined,
    prepareToolHeaders,
  );
  if (response.status === 409) {
    const body = response.body;
    if (body && typeof body === 'object' && 'code' in body && body.code === 'loading')
      throw new WorldLoadingError('A saved world is loading. Please wait.');
  }
  if (response.status === 403) {
    const body = (response.body ?? {}) as { code?: string; message?: string };
    if (body.code === 'characterless')
      throw new CharacterlessError(body.message ?? 'Open World operations.');
  }
  if (response.status === 401) throw new SignInRequiredError('Sign in to enter your world.');
  if (response.status === 403)
    throw new AccessError('This account does not currently have access to this world.');
  if (
    inCognitionLab &&
    response.status === 503 &&
    typeof response.body === 'object' &&
    response.body !== null &&
    'code' in response.body &&
    response.body.code === 'lab-unavailable'
  )
    throw new LabUnavailableError(
      'The Lab world is unavailable. Check its database and data directory, or prepare a fresh Lab.',
    );
  requireCreatedWorld(response);
  if (!response.ok) throw new Error(`The world could not be loaded (${response.status}).`);
  if (!response.body) throw new Error('The world could not be read. Refresh to reconnect.');
  const view = response.body as GameView;
  return view;
}
/** Capture the authority of this page's intent. A late release must never use
 * the newer authority accepted after a Resume in another tab. */
export async function changeToolControl(
  view: GameView,
  operation: 'acquire' | 'replace' | 'release',
): Promise<ApiResult> {
  if (!view.access) throw new Error('Refresh your character before resuming.');
  const body = {
    id: crypto.randomUUID(),
    expectedGeneration: view.access.controlGeneration,
    operation,
  };
  const response = await browserRequest(
    '/api/embodiment',
    {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: operation === 'release',
      headers: {
        'Content-Type': 'application/json',
        'X-OL-Client': toolClientId(),
        'X-OL-Scope': view.access.scope,
        'X-OL-Generation': view.historyEpoch?.split(':')[0] ?? '',
      },
      body: JSON.stringify(body),
    },
    body,
    prepareToolHeaders,
  );
  const result = response.body as ApiResult | undefined;
  if (!result)
    throw new Error('The character control change is unconfirmed. Refresh before continuing.');
  if (!result.ok) throw new Error(result.message || 'Your character could not resume here.');
  return result;
}
/** Operator/spectator console state. It opens no event stream and never counts as presence. */
export async function getOperations(
  signal?: AbortSignal,
  projection?: 'authoring',
): Promise<OperationsView> {
  const generation = accessGeneration;
  const response = await browserRequest(
    projection ? '/api/operations?view=authoring' : '/api/operations',
    {
      signal,
      credentials: 'same-origin',
      cache: 'no-store',
      headers: { 'X-OL-Client': toolClientId() },
    },
    undefined,
    prepareToolHeaders,
  );
  const result = (response.body ?? {}) as Partial<OperationsView> & {
    message?: string;
  };
  if (generation !== accessGeneration)
    throw new AccessScopeChangedError('Your access or world changed. Refresh World operations.');
  if (response.status === 401) throw new SignInRequiredError('Sign in to continue.');
  if (response.status === 403)
    throw new AccessError(result.message ?? 'This account has no access to this world.');
  requireCreatedWorld(response);
  if (!response.ok || !result.ok)
    throw new Error(result.message ?? 'World operations could not be loaded. Try again.');
  signal?.throwIfAborted();
  const view = result as OperationsView;
  // Lab's signed game stream owns access adoption. A result read may not
  // switch authority behind the controls that are still on screen.
  if (projection) return view;
  if (
    !view.scope ||
    (view.capabilities.includes('save') &&
      (!view.recovery?.recoveryScope || !view.recovery.timeline))
  )
    throw new Error('World operations did not return the current access details.');
  if (inCognitionLab) return view;
  pruneAccessRequests(true, view.recovery);
  adoptPrivateStateOwner(
    view.recovery ? JSON.stringify([view.recovery.recoveryScope, view.recovery.timeline]) : null,
  );
  // Mutations carry this audience; a changed scope or world generation invalidates in-flight work.
  if (view.generation !== worldGeneration || view.scope !== viewScope) {
    accessGeneration++;
    worldGeneration = view.generation;
    viewScope = view.scope;
  }
  return view;
}
/** A remembered or inspected role is not a live body; only contact tokens expire here. */
export const currentContactAvailable = (reference: string): boolean =>
  !/^(contact|part)-[a-f0-9]{64}$/.test(reference) || currentContacts.has(reference);

type ToolAccessChange = 'signed-out' | 'stale-scope';
const toolAccessListeners = new Set<(change: ToolAccessChange) => void>();

/** A scoped response can withdraw authoring access before the next visible poll. */
export function onToolAccessChanged(listener: (change: ToolAccessChange) => void): () => void {
  toolAccessListeners.add(listener);
  return () => toolAccessListeners.delete(listener);
}

function reportToolAccessChange(response: BrowserReply, generation: number): void {
  if (generation !== accessGeneration) return;
  const body = response.body as { code?: unknown } | null | undefined;
  const change =
    response.status === 401
      ? 'signed-out'
      : response.status === 403 && body?.code === 'stale-scope'
        ? 'stale-scope'
        : undefined;
  if (change) for (const listener of toolAccessListeners) listener(change);
}

/** Private readers distinguish lost permission from an unavailable refresh, including
 * when the server's error body is unreadable. Only the former revokes retained data. */
function requirePrivateReadAccess(generation: number, response: BrowserReply): void {
  if (generation !== accessGeneration)
    throw new AccessScopeChangedError('Your access or world changed. Refresh before continuing.');
  if (response.status === 401) throw new SignInRequiredError('Sign in to continue.');
  if (response.status !== 403) return;
  const error = response.body as { code?: unknown; message?: unknown } | null | undefined;
  const message = typeof error?.message === 'string' ? error.message : undefined;
  if (error?.code === 'stale-scope')
    throw new AccessScopeChangedError(message ?? 'Your access changed. Refresh before continuing.');
  throw new AccessError(message ?? 'This account has no access to this information.');
}

/** Private reads carry this tab's audience and discard responses from a prior scope. */
export async function getScoped<T>(path: string, signal?: AbortSignal): Promise<T> {
  const scope = viewScope;
  const generation = accessGeneration;
  const contactReferences = decodeURIComponent(path).match(/(?:contact|part)-[a-f0-9]{64}/g) ?? [];
  const response = await browserRequest(
    path,
    {
      credentials: 'same-origin',
      cache: 'no-store',
      signal,
      headers: { 'X-OL-Client': toolClientId(), 'X-OL-Scope': scope },
    },
    undefined,
    prepareToolHeaders,
  );
  reportToolAccessChange(response, generation);
  requirePrivateReadAccess(generation, response);
  if (!response.ok)
    throw new Error(`The requested information is unavailable (${response.status}).`);
  if (response.body === undefined) throw new Error('The requested information could not be read.');
  if (contactReferences.some((reference) => !currentContacts.has(reference)))
    throw new Error('That observed target is no longer available.');
  return response.body as T;
}
function applyFields<T extends object>(
  current: T,
  fields?: Partial<T>,
  remove?: Array<keyof T>,
): T {
  if (!fields && !remove?.length) return current;
  const next = { ...current, ...fields };
  for (const key of remove ?? []) delete next[key];
  return next;
}
const requiredEntityFields = new Set([
  'id',
  'observation',
  'name',
  'kind',
  'subtype',
  'position',
  'supportSurfaceId',
  'heading',
  'appearance',
  'radius',
  'status',
]);
export function applyGamePatch(current: GameView, patch: GamePatch): GameView {
  if (
    patch.schemaVersion !== current.schemaVersion ||
    patch.scope !== current.access?.scope ||
    patch.baseRevision !== current.revision ||
    patch.revision <= current.revision
  )
    throw new Error('Game update revision mismatch.');
  let entities = current.entities;
  if (patch.entities) {
    const byId = new Map(current.entities.map((entity) => [entity.id, entity]));
    const touched = new Set<string>();
    const touch = (id: string) => {
      if (touched.has(id)) throw new Error('Conflicting game entity changes.');
      touched.add(id);
    };
    for (const id of patch.entities.remove) {
      touch(id);
      if (!byId.delete(id)) throw new Error('Missing removed game entity.');
    }
    for (const entity of patch.entities.add) {
      touch(entity.id);
      if (byId.has(entity.id)) throw new Error('Duplicate added game entity.');
      byId.set(entity.id, entity);
    }
    for (const change of patch.entities.update) {
      touch(change.id);
      const before = byId.get(change.id);
      if (!before || Object.hasOwn(change.set ?? {}, 'id'))
        throw new Error('Missing or renamed game entity.');
      for (const field of change.remove ?? [])
        if (requiredEntityFields.has(field) || Object.hasOwn(change.set ?? {}, field))
          throw new Error('Conflicting or required entity fields.');
      byId.set(change.id, applyFields<typeof before>(before, change.set, change.remove));
    }
    if (patch.entities.order) {
      const order = patch.entities.order;
      if (
        order.length !== byId.size ||
        new Set(order).size !== order.length ||
        order.some((id) => !byId.has(id))
      )
        throw new Error('Incomplete game entity order.');
      entities = order.map((id) => byId.get(id)!);
    } else entities = [...byId.values()];
  }
  let events = current.events;
  if (patch.events) {
    const byId = new Map(events.map((event) => [event.id, event]));
    const touched = new Set<string>();
    for (const id of patch.events.remove) {
      touched.add(id);
      if (!byId.delete(id)) throw new Error('Missing removed game event.');
    }
    for (const event of patch.events.upsert) {
      if (touched.has(event.id)) throw new Error('Conflicting game event changes.');
      touched.add(event.id);
      byId.set(event.id, event);
    }
    const order = patch.events.order;
    if (
      order &&
      (order.length !== byId.size ||
        new Set(order).size !== order.length ||
        order.some((id) => !byId.has(id)))
    )
      throw new Error('Invalid game event order.');
    events = order ? order.map((id) => byId.get(id)!) : [...byId.values()];
  }
  const next: GameView = {
    ...current,
    revision: patch.revision,
    evaluationCut: patch.evaluationCut,
    ...(patch.sightConfirmedThrough !== undefined
      ? { sightConfirmedThrough: patch.sightConfirmedThrough }
      : {}),
    ...(patch.communicationReferences
      ? { communicationReferences: patch.communicationReferences }
      : {}),
    ...(patch.scenery ? { scenery: patch.scenery } : {}),
    ...(patch.commandEpoch !== undefined ? { commandEpoch: patch.commandEpoch } : {}),
    ...(patch.commandStream !== undefined ? { commandStream: patch.commandStream } : {}),
    ...(patch.historyEpoch !== undefined ? { historyEpoch: patch.historyEpoch } : {}),
    ...(patch.worldEventsRevision !== undefined
      ? { worldEventsRevision: patch.worldEventsRevision }
      : {}),
    ...(patch.historyRevision !== undefined ? { historyRevision: patch.historyRevision } : {}),
    ...(Object.hasOwn(patch, 'narrator') ? { narrator: patch.narrator } : {}),
    ...(Object.hasOwn(patch, 'cartography') ? { cartography: patch.cartography } : {}),
    presentation: applyFields(current.presentation, patch.presentation),
    clock: applyFields(current.clock, patch.clock, patch.remove?.clock),
    player: applyFields(current.player, patch.player, patch.remove?.player),
    ...(patch.entities ? { entities } : {}),
    ...(patch.recipes ? { recipes: patch.recipes } : {}),
    ...(patch.craftStock ? { craftStock: patch.craftStock } : {}),
    ...(patch.wornStock ? { wornStock: patch.wornStock } : {}),
    ...(patch.stationsInReach ? { stationsInReach: patch.stationsInReach } : {}),
    ...(patch.events ? { events } : {}),
    ...(patch.conversation ? { conversation: patch.conversation } : {}),
    ai: applyFields(current.ai, patch.ai, patch.remove?.ai),
    ...(patch.milestones ? { milestones: patch.milestones } : {}),
    ...(patch.persistence ? { persistence: patch.persistence } : {}),
  };
  for (const key of patch.remove?.view ?? []) delete next[key];
  return next;
}
async function sendPost<T extends { ok: boolean; message?: string }>(
  path: string,
  body: unknown,
  signal?: AbortSignal,
  readGeneration?: number,
): Promise<{ response: { ok: boolean; status: number }; result: T }> {
  const generation = accessGeneration;
  const response = await browserRequest(
    path,
    {
      method: 'POST',
      signal,
      credentials: 'same-origin',
      headers: {
        'Content-Type': 'application/json',
        'X-OL-Generation': worldGeneration,
        'X-OL-Client': toolClientId(),
        'X-OL-Scope': viewScope,
      },
      body: JSON.stringify(body),
    },
    body,
    prepareToolHeaders,
  );
  reportToolAccessChange(response, generation);
  if (readGeneration !== undefined) requirePrivateReadAccess(readGeneration, response);
  if (response.body === undefined)
    throw new Error(`The server returned an unreadable response (${response.status}).`);
  const result = response.body as T;
  if (!response.ok && result?.ok)
    throw new Error('The server returned a conflicting status. The result is unconfirmed.');
  return { response, result };
}
export async function post<T extends { ok: boolean; message?: string } = ApiResult>(
  path: string,
  body: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const generation = accessGeneration;
  const { response, result } = await sendPost<T>(path, body, signal);
  if (generation !== accessGeneration)
    throw new Error('Your access or world changed. Reload before continuing.');
  if (!response.ok && !result.message)
    throw new Error(`The request was not accepted (${response.status}).`);
  return result;
}
/** A private read treats refused access and a changed read scope differently
 * from an interrupted refresh, so its owner can discard an already shown result. */
export async function postPrivateRead<T extends { ok: boolean; message?: string; code?: string }>(
  path: string,
  body: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const { response, result } = await sendPost<T>(path, body, signal, accessGeneration);
  if (!response.ok && !result.message)
    throw new Error(`The request was not accepted (${response.status}).`);
  return result;
}

/** Read-only POSTs share contact-loss fencing with scoped GETs. Committed
 * write receipts have their own disclosure rules and do not use this helper. */
export async function postContactRead<T extends { ok: boolean; message?: string }>(
  path: string,
  body: unknown,
  references: readonly (string | undefined)[] = [],
  signal?: AbortSignal,
): Promise<T> {
  const selected = new Set(references);
  const collect = (value: unknown): void => {
    if (typeof value === 'string' && /^(contact|part)-[a-f0-9]{64}$/.test(value))
      selected.add(value);
    else if (Array.isArray(value)) value.forEach(collect);
    else if (value && typeof value === 'object') Object.values(value).forEach(collect);
  };
  collect(body);
  const result = await postPrivateRead<T>(path, body, signal);
  if (
    [...selected].some(
      (reference) => reference !== undefined && !currentContactAvailable(reference),
    )
  )
    throw new Error('That observed target is no longer available.');
  return result;
}

export interface AssetReleaseSelectionRequest {
  requestId: string;
  timeline: string;
  reference: AssetRevisionReference;
  expectedRevision: number;
}
export function selectInstalledArtwork(
  request: AssetReleaseSelectionRequest,
  operation: 'install' | 'selection-result',
  signal?: AbortSignal,
) {
  const { requestId, ...selection } = request;
  const send = operation === 'selection-result' ? postPrivateRead : post;
  return send<{
    ok: boolean;
    reference?: AssetRevisionReference;
    completedUnavailable?: boolean;
    retryable?: boolean;
    message?: string;
  }>('/api/assets/' + operation, { id: requestId, ...selection }, signal);
}
let presenceSending = false;
let latestPresence: { scope: string; visible: boolean } | undefined;
function flushPresence(): void {
  if (presenceSending || !latestPresence) return;
  const desired = latestPresence;
  latestPresence = undefined;
  presenceSending = true;
  // Allocate ordering at dispatch, rather than accumulating expired heartbeats.
  const body = {
    clientId: toolClientId(),
    visible: desired.visible,
    sequence: nextPresenceSequence(),
  };
  void browserRequest(
    '/api/presence',
    {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true,
      headers: {
        'Content-Type': 'application/json',
        'X-OL-Client': toolClientId(),
        'X-OL-Scope': desired.scope,
      },
      body: JSON.stringify(body),
    },
    body,
  )
    .catch(() => undefined)
    .finally(() => {
      presenceSending = false;
      flushPresence();
    });
}
/** Report foreground attention independently of the server's saved pause policy.
 * The open event stream proves connection even if background heartbeats stop.
 * Capture accepted control so cleanup cannot withdraw a successor's presence.
 * docs/world-presentation.md#camera-and-settings */
export function startPresence(scope: string): () => void {
  let focused = document.hasFocus();
  const send = (visible: boolean, beacon = false): void => {
    if (beacon) {
      const body = { clientId: toolClientId(), visible, sequence: nextPresenceSequence() };
      const queued = navigator.sendBeacon(
        runtimeApiPath(`/api/presence?client=${toolClientId()}&scope=${scope}`),
        new Blob([JSON.stringify(body)], { type: 'application/json' }),
      );
      // Browser queue acceptance is not a server acknowledgement. Its newer
      // sequence also supersedes any older queued visible heartbeat locally.
      if (queued) {
        latestPresence = undefined;
        return;
      }
    }
    latestPresence = { scope, visible };
    flushPresence();
  };
  const active = (): boolean => document.visibilityState === 'visible' && focused;
  const visibility = (): void => {
    focused = document.hasFocus();
    send(active(), !active());
  };
  const focus = (): void => {
    focused = true;
    send(active());
  };
  const blur = (): void => {
    focused = false;
    send(false, true);
  };
  const pagehide = (): void => send(false, true);
  document.addEventListener('visibilitychange', visibility);
  window.addEventListener('pagehide', pagehide);
  window.addEventListener('pageshow', visibility);
  window.addEventListener('focus', focus);
  window.addEventListener('blur', blur);
  const interval = window.setInterval(() => send(active()), 5000);
  send(active());
  return () => {
    clearInterval(interval);
    document.removeEventListener('visibilitychange', visibility);
    window.removeEventListener('pagehide', pagehide);
    window.removeEventListener('pageshow', visibility);
    window.removeEventListener('focus', focus);
    window.removeEventListener('blur', blur);
    send(false, true);
  };
}

/** Logout needs no controlling lease: it must also work from a displaced tab. */
export async function logOut(): Promise<void> {
  try {
    const response = await browserRequest(
      '/api/session/logout',
      {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: '{}',
      },
      {},
      prepareToolHeaders,
    );
    const result = response.body as ApiResult | undefined;
    if (response.status !== 401 && (!response.ok || !result?.ok))
      throw new Error(
        result?.message || 'Logout is unconfirmed. Check your sign-in status before continuing.',
      );
  } catch (error) {
    // State entry can establish a local-development session, so only this
    // read-only authentication endpoint can reconcile a lost logout reply.
    const session = await browserRequest(
      '/api/session',
      {
        credentials: 'same-origin',
        cache: 'no-store',
        headers: { 'X-OL-Client': toolClientId() },
      },
      undefined,
      prepareToolHeaders,
    ).catch(() => undefined);
    if (session?.status !== 401) throw error;
  }
  clearAccess();
  announceLogout();
  window.location.reload();
}
