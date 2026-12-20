import { AccessError, getOperations, SignInRequiredError } from '../api';
import { browserRequest } from '../browser-network';
import { toolClientId } from '../tool-session';

export interface Choice {
  id: string;
  label: string;
  model: string;
  language: string;
  directions: string[];
}
interface Catalogue {
  voices: Choice[];
  notice: string;
}
export interface AuditionAccess {
  catalogueKey: string;
  scope: string;
  generation: string;
  headers: Record<string, string>;
  catalogue: Catalogue;
  signedIn: boolean;
}

async function request<T>(
  headers: Record<string, string>,
  path: '/api/voice/audition' | `/api/voice/audition/${'quote' | 'purchase' | 'close' | 'review'}`,
  signal?: AbortSignal,
  body?: unknown,
): Promise<T | undefined> {
  const response = await browserRequest(
    path,
    {
      method: body ? 'POST' : 'GET',
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      headers,
      signal,
      body: body ? JSON.stringify(body) : undefined,
    },
    body,
  );
  signal?.throwIfAborted();
  if (response.status === 401) throw new SignInRequiredError('Sign in to continue.');
  if (response.status === 403) throw new AccessError('Your access to voice auditions has changed.');
  if (response.status === 204) return;
  if (!response.ok || !response.body) throw new Error('The voice request could not be confirmed.');
  return response.body as T;
}

/** Bootstrap with the authoring grant, then poll only the scoped catalogue.
 * Its GET rechecks Create and online entitlement, which can expire separately.
 * Keep the original headers with a take, even during teardown. */
export async function auditionAccess(
  signal: AbortSignal,
  current?: AuditionAccess,
): Promise<AuditionAccess> {
  const { headers, scope, generation, signedIn } = current ?? (await authoringAccess(signal));
  const catalogue = await request<Catalogue>(headers, '/api/voice/audition', signal);
  if (!catalogue) throw new AccessError('Voice audition access changed.');
  const catalogueKey = JSON.stringify(catalogue);
  return current?.catalogueKey === catalogueKey
    ? current
    : { catalogueKey, scope, generation, headers, catalogue, signedIn };
}

async function authoringAccess(signal: AbortSignal) {
  const access = await getOperations(signal, 'authoring');
  if (!access.capabilities.includes('create'))
    throw new AccessError('Voice auditions require Create access.');
  const { scope, generation } = access;
  const headers = {
    'X-OL-Client': toolClientId(),
    'X-OL-Scope': scope,
    'X-OL-Generation': generation,
    'Content-Type': 'application/json',
  };
  return { scope, generation, headers, signedIn: access.mode === 'oidc' };
}

export function postVoice<T>(
  access: AuditionAccess,
  action: 'quote' | 'purchase' | 'close' | 'review',
  body: unknown,
  signal?: AbortSignal,
) {
  return request<T>(access.headers, `/api/voice/audition/${action}`, signal, body);
}
