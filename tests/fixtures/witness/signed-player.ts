import assert from 'node:assert/strict';
import { createNetworkOwner, requestText, type HttpRequest } from '@open-legend/network';
import type {
  ApiResult,
  ChatRequest,
  GameView,
  SpeechMapPreview,
  SpeechVolume,
  SurfacePoint,
  WorldInputResult,
} from '@open-legend/protocol';
import {
  createDestinationInput,
  requireAcceptedWalk,
} from '../../../scripts/player-movement-input.js';

type SignedView = GameView & {
  access: NonNullable<GameView['access']>;
  historyEpoch: string;
};

function hasSignedScope(view: GameView): view is SignedView {
  return typeof view.access?.scope === 'string' && typeof view.historyEpoch === 'string';
}

/** One signed fixture tab owns its requests and retires them before the scenario drops its database. */
export function createWitnessPlayer(base: string, clientId: string, initialCookie?: string) {
  const network = createNetworkOwner({ role: 'witness-fixture-player', capacity: 2 });
  let cookie = initialCookie;
  let view: SignedView | undefined;
  const destinationInput = createDestinationInput();

  const request = (path: string, init: NonNullable<HttpRequest['init']>, timeoutMs: number) =>
    network.run({ timeoutMs }, async (operation) =>
      requestText(operation, {
        url: base + path,
        init: { ...init, redirect: 'manual' },
        bodyPolicy: { kind: 'complete-projection', owner: 'browser-api' },
      }),
    );

  async function login() {
    const response = await request('/auth/login', {}, 5000);
    assert.equal(response.status, 303);
    cookie = response.headers.get('set-cookie')?.split(';')[0];
    assert(cookie, 'Local login returned no session cookie.');
    return cookie;
  }

  function get(path: string) {
    assert(cookie, 'Read the game through a signed session.');
    return request(path, { headers: { Cookie: cookie, 'X-OL-Client': clientId } }, 5000);
  }

  async function state() {
    const response = await get('/api/state');
    const result: GameView | { code: string } = JSON.parse(response.text);
    if ('code' in result && ['busy', 'loading', 'stale-scope'].includes(result.code))
      return undefined;
    assert.equal(response.status, 200, response.text.slice(0, 900));
    assert(!('code' in result) && hasSignedScope(result), 'The game did not return a signed view.');
    return (view = result);
  }

  async function post<T extends { ok: boolean } = ApiResult>(
    path: string,
    body: object,
  ): Promise<T> {
    assert(cookie && view, 'Read a signed view before sending a command.');
    const response = await request(
      path,
      {
        method: 'POST',
        headers: {
          Cookie: cookie,
          Origin: base,
          'X-OL-Client': clientId,
          'X-OL-Scope': view.access.scope,
          'X-OL-Generation': view.historyEpoch.split(':')[0] ?? '',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify(body),
      },
      15000,
    );
    const result: T = JSON.parse(response.text);
    assert.equal(typeof result.ok, 'boolean', 'Expected a game response.');
    return result;
  }

  // Ask the signed server which map areas the exact words would disclose.
  // These scenarios never intend to give directions.
  async function speechProof(text: string, volume: SpeechVolume, targetId?: string) {
    const preview = await post<SpeechMapPreview>('/api/navigation/speech-preview', {
      text,
      volume,
      targetId,
      reply: targetId !== undefined,
    });
    assert(preview.ok && preview.proof && !preview.mentions.length, 'Expected plain speech.');
    return preview.proof;
  }

  return {
    login,
    get,
    state,
    post,
    speechProof,
    async chat(request: Omit<ChatRequest, 'mapProof' | 'mapChoices'>) {
      const mapProof = await speechProof(request.text, request.volume, request.npcId);
      return post('/api/chat', { ...request, mapProof });
    },
    async move(position: SurfacePoint) {
      const request = destinationInput(view?.player.inputScope, position);
      const result = await post<WorldInputResult>('/api/input', request);
      requireAcceptedWalk(request, result);
      // Reports need the walk and its native action, never the controller's other lane tokens.
      return {
        ok: result.ok,
        code: result.code,
        movementAccepted: result.movementAccepted,
        inputEpoch: request.inputEpoch,
        movementIntent: request.movementIntent,
        actionId: result.inputScope.walk?.actionId,
      };
    },
    async close() {
      const { unresolved } = await network.shutdown({ timeoutMs: 5000 });
      assert.equal(unresolved, 0, 'Signed player requests were still in flight after shutdown.');
    },
  };
}
