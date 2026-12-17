import { inCognitionLab } from './lab-location';

let identity: string = crypto.randomUUID();
let commandSequence = 0;
let presenceSequence = 0;
let leaving = false;

export const nextLabCommandId = (stream: string) => `${stream}.${++commandSequence}`;
export const nextPresenceSequence = () => (leaving ? presenceSequence : ++presenceSequence);

async function claimLabTab(id: string): Promise<boolean> {
  return new Promise((resolve) => {
    void navigator.locks
      .request(`open-legend:lab:${id}`, { ifAvailable: true }, (lock) => {
        resolve(!!lock);
        // Keep a duplicated tab from using this character's connection.
        if (lock) return new Promise<void>(() => {});
      })
      .catch(() => resolve(false));
  });
}

const handoffKey = 'open-legend:lab:connection';
type LabConnection = { id: string; command: number; presence: number };

/** Consume the previous document’s handoff once. A fresh navigation can
 * inherit a copy of another tab’s storage and must start its own connection. */
function takeReloadConnection(): LabConnection | undefined {
  try {
    const saved = sessionStorage.getItem(handoffKey);
    sessionStorage.removeItem(handoffKey);
    const navigation = performance.getEntriesByType('navigation')[0] as
      | PerformanceNavigationTiming
      | undefined;
    if (saved && navigation?.type === 'reload') {
      const previous = JSON.parse(saved);
      if (
        typeof previous?.id === 'string' &&
        /^[0-9a-f-]{36}$/.test(previous.id) &&
        Number.isSafeInteger(previous.command) &&
        previous.command >= 0 &&
        Number.isSafeInteger(previous.presence) &&
        previous.presence >= 0
      )
        return previous;
    }
  } catch {
    // An unavailable or incomplete handoff needs a new connection.
  }
  return undefined;
}

/** Carry the explicitly acquired lease and its counters through a normal Lab
 * reload. Only navigation touches storage. An interrupted handoff or copied
 * tab gets a fresh connection. No request bodies or drafts are stored. */
async function restoreLabIdentity() {
  if (!inCognitionLab || typeof navigator === 'undefined' || !navigator.locks) return;
  const previous = takeReloadConnection();
  if (previous && (await claimLabTab(previous.id))) {
    identity = previous.id;
    commandSequence = previous.command;
    presenceSequence = previous.presence;
  } else if (!(await claimLabTab(identity))) {
    return;
  }
  window.addEventListener('pagehide', (event) => {
    if (event.persisted) return; // The same document and its lock may resume.
    // Reserve the final hidden beacon, even when its listener runs after ours.
    leaving = true;
    const handoff: LabConnection = {
      id: identity,
      command: commandSequence,
      presence: ++presenceSequence,
    };
    try {
      sessionStorage.setItem(handoffKey, JSON.stringify(handoff));
    } catch {
      // The next document will need to acquire its own control.
    }
  });
}

export const toolIdentityReady = restoreLabIdentity();
export const toolClientId = () => identity;

// The signed workload imports the shared patch reader in Node. Open the
// document's sign-out channel only when a web tool actually uses it.
let channel: BroadcastChannel | undefined;
const signOutChannel = () => (channel ??= new BroadcastChannel('open-legend:sign-outs'));
export function announceLogout(): void {
  signOutChannel().postMessage('logout');
}
export function onToolLogout(listener: () => void): () => void {
  const signOuts = signOutChannel();
  const receive = ({ data }: MessageEvent) => {
    if (data === 'logout') listener();
  };
  signOuts.addEventListener('message', receive);
  return () => signOuts.removeEventListener('message', receive);
}
