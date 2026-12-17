// The CLI is an ordinary Lab controller. The Rust server owns grants, contacts,
// presence, current checkpoint, provider admission, budgets and world effects.
import { randomUUID } from 'node:crypto';
import { setTimeout as delay } from 'node:timers/promises';
import { createNetworkOwner, requestText, subscribeEvents } from '@open-legend/network';

const lab = '/api/cognition-lab';

export async function openLab(address, wallSeconds = Infinity) {
  const origin = new URL(address);
  const local = ['127.0.0.1', 'localhost', '[::1]'].includes(origin.hostname);
  if (
    origin.href !== origin.origin + '/' ||
    (origin.protocol !== 'https:' && !(local && origin.protocol === 'http:'))
  )
    throw new Error('Choose a Lab origin using HTTPS or loopback HTTP.');
  const owner = createNetworkOwner({ role: 'cognition-lab-campaign', capacity: 4 });
  const tab = randomUUID();
  let cookie = process.env.OPEN_LEGEND_LAB_SESSION;
  const headers = () => ({
    ...(cookie && { Cookie: 'ol_session=' + cookie }),
    Origin: origin.origin,
    'X-OL-Client': tab,
  });
  // Requests have separate network leases. Elapsed time between them (including
  // disk writes and polling) still consumes the same episode allowance.
  const wall = Date.now();
  const start = performance.now();
  const now = () => Math.max(Date.now(), wall + (performance.now() - start));
  let episodeEnd = Infinity;
  function remainingMs(deadline = episodeEnd) {
    const left = Math.floor(deadline - now());
    if (left <= 0) throw new Error('The declared episode deadline elapsed.');
    return left;
  }
  const fetch = (path, init, deadline) => {
    const timeoutMs = Math.min(30000, remainingMs(deadline));
    return owner.run({ timeoutMs }, (op) =>
      requestText(op, {
        url: new URL(path, origin),
        init: { ...init, redirect: 'manual' },
        diagnostics: 'omit',
        bodyPolicy: { kind: 'complete-projection', owner: 'browser-api' },
      }),
    );
  };
  if (!cookie && local) {
    const response = await fetch('/auth/login?returnTo=/cognition', { headers: headers() });
    cookie = response.headers
      .getSetCookie()
      .find((v) => v.startsWith('ol_session='))
      ?.split(';')[0]
      .slice('ol_session='.length);
  }
  if (!cookie || !/^[a-zA-Z0-9._~-]+$/.test(cookie))
    throw new Error('Supply this host’s signed-in ol_session value in OPEN_LEGEND_LAB_SESSION.');

  episodeEnd = now() + wallSeconds * 1000;
  let view,
    stream,
    streamOpen,
    heartbeat,
    presenceError,
    restored,
    sequence = 0;
  async function request(path, body, deadline) {
    if (presenceError && !streamOpen.signal.aborted) throw presenceError;
    const result = await fetch(
      lab + path,
      {
        headers: {
          ...headers(),
          ...(view?.access && {
            'X-OL-Scope': view.access.scope,
            'X-OL-Generation': view.historyEpoch.split(':')[0],
          }),
          ...(body !== undefined && { 'Content-Type': 'application/json' }),
        },
        ...(body !== undefined && { method: 'POST', body: JSON.stringify(body) }),
      },
      deadline,
    );
    let value;
    try {
      value = JSON.parse(result.text || '{}');
    } catch {
      throw Object.assign(new Error('The Lab returned an unreadable signed response.'), {
        status: result.status,
      });
    }
    if (result.status < 200 || result.status >= 300 || value.ok === false)
      throw Object.assign(
        new Error(`Lab ${path} returned ${result.status}: ${value.code ?? 'unavailable'}`),
        { code: value.code, status: result.status },
      );
    remainingMs(deadline);
    return value;
  }
  async function state(deadline) {
    const next = await request('/api/state', undefined, deadline);
    if (!next.access?.scope || !next.historyEpoch || !next.checkpoint?.canLoad)
      throw new Error('This episode requires an authorized Lab world with checkpoint access.');
    if (
      restored &&
      (next.checkpoint.timeline !== restored.timeline ||
        next.checkpoint.recoveryScope !== restored.recoveryScope)
    )
      throw new Error('The Lab world or the operator’s access changed during this episode.');
    view = next;
    return view;
  }
  async function waitFor(probe, deadline) {
    for (;;) {
      remainingMs(deadline);
      if (presenceError) throw presenceError;
      const result = await probe();
      const left = remainingMs(deadline);
      if (result) return result;
      await delay(Math.min(250, left));
    }
  }
  async function restore(checkpoint, loadId, deadline = episodeEnd) {
    deadline = Math.min(episodeEnd, deadline);
    const { timeline, recoveryScope } = (await state(deadline)).checkpoint;
    const load = { id: checkpoint, requestId: loadId, keepCurrentModels: false };
    try {
      await request('/api/saves/load', load, deadline);
    } catch (error) {
      // A definite refusal ends the episode. Ambiguous transport failure and
      // pending admission both require observation of the same operation.
      if (error.code === 'deferred' || (error.status >= 400 && error.status < 500)) throw error;
    }
    await waitFor(async () => {
      let receipt;
      try {
        const view = await state(deadline);
        if (view.checkpoint.recoveryScope !== recoveryScope)
          throw new Error('Lab checkpoint access changed during restore.');
        receipt = await request(
          '/api/saves/receipt',
          {
            operation: 'load',
            requestId: loadId,
            saveId: checkpoint,
            timeline,
            keepCurrentModels: false,
          },
          deadline,
        );
        if (receipt.scope !== view.access.scope) return false;
      } catch (error) {
        if (
          error.status >= 500 ||
          error.code === 'loading' ||
          error.code === 'stale-scope' ||
          error.kind ||
          (error.status >= 200 && error.status < 300)
        )
          return false;
        throw error;
      }
      if (receipt.status !== 'resolved') return false;
      if (receipt.result?.ok === false) throw new Error('The Lab refused the checkpoint restore.');
      return receipt.result?.ok === true && receipt.result.code === 'loaded';
    }, deadline);

    // Pin exactly the signed view used for the Library check. A later state()
    // may replace contacts and control, but never this campaign’s timeline.
    await state(deadline);
    if (
      view.checkpoint.recoveryScope !== recoveryScope ||
      !view.checkpoint.timeline ||
      (await request('/runs', undefined, deadline)).currentLoadId !== loadId
    )
      throw new Error('The confirmed restore is no longer the current Lab world.');
    restored = view.checkpoint;
    await request(
      '/api/embodiment',
      {
        id: randomUUID(),
        operation: 'acquire',
        expectedGeneration: view.access.controlGeneration,
      },
      deadline,
    );
    await state(deadline);
    if (!view.access.controlling) throw new Error('Another operator controls the Lab.');
    const connected = Promise.withResolvers();
    const connectTimeoutMs = Math.min(10000, remainingMs(deadline));
    const heartbeatTimeoutMs = 45000;
    streamOpen = new AbortController();
    stream = subscribeEvents(
      owner,
      {
        mode: 'subscription',
        url: new URL(lab + '/api/events', origin),
        init: { headers: headers(), redirect: 'error' },
        signal: streamOpen.signal,
        connectTimeoutMs,
        heartbeatTimeoutMs,
        framePolicy: { kind: 'complete-projection', owner: 'game-events' },
      },
      () => connected.resolve(),
    );
    function streamEnded(error) {
      if (!streamOpen.signal.aborted) presenceError = error;
      connected.resolve();
    }
    void stream.done.then(
      (result) => streamEnded(new Error('The signed Lab event stream ended: ' + result.reason)),
      streamEnded,
    );
    // Stream liveness renews with each frame. Waiting for the first one and
    // establishing presence must still fit inside the original restore.
    const timeoutMs = Math.min(connectTimeoutMs + heartbeatTimeoutMs, remainingMs(deadline));
    await owner.run({ timeoutMs }, () => connected.promise);
    async function pulse(until) {
      await request('/api/presence', { clientId: tab, visible: true, sequence: ++sequence }, until);
    }
    await pulse(deadline);
    // Issue a new heartbeat only after the previous one settles.
    async function tick() {
      try {
        await pulse();
        if (!streamOpen.signal.aborted) heartbeat = setTimeout(tick, 5000);
      } catch (error) {
        presenceError = error;
      }
    }
    heartbeat = setTimeout(tick, 5000);
  }
  async function close() {
    clearTimeout(heartbeat);
    streamOpen?.abort();
    stream?.close();
    try {
      // Acquisition may have committed even if its reply or the next state
      // was lost. Only the same tab on the pinned restore can clean it up.
      if (!restored) return;
      const cleanup = now() + 30000;
      await state(cleanup);
      if (!view.access.controlling) return;
      try {
        await request('/decisions/control', { action: 'hold' }, cleanup);
      } finally {
        await request(
          '/api/embodiment',
          {
            id: randomUUID(),
            operation: 'release',
            expectedGeneration: view.access.controlGeneration,
          },
          cleanup,
        );
      }
    } finally {
      owner.stop('shutdown');
    }
  }
  return { request, state, restore, close, waitFor, remainingSeconds: () => remainingMs() / 1000 };
}
