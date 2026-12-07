import { useCallback, useMemo, useSyncExternalStore, type SetStateAction } from 'react';

const values = new Map<string, unknown>();
const listeners = new Map<string, Set<() => void>>();
let generation = 0;
let privateOwner: string | null = null;

/** Private unsent edits and reading state live only in this page. Capture one access
 * at the owning component/operation boundary; clearing access makes late writes inert.
 * Keys retain the feature's account/world/actor/timeline identity. Reconnect keeps
 * the same generation; sign-out or actual private-owner loss clears it.
 * docs/projects/gameplay-io-isolation-tech-design.md#player-views-and-local-snapshots */
export function privateStateAccess() {
  const owner = generation;
  const isCurrent = () => privateOwner !== null && owner === generation;
  return {
    isCurrent,
    read<T>(key: string, fallback: T): T {
      if (!isCurrent()) return fallback;
      return values.has(key) ? (values.get(key) as T) : fallback;
    },
    write<T>(key: string, value: T): void {
      if (!isCurrent() || values.get(key) === value) return;
      values.set(key, value);
      for (const listener of listeners.get(key) ?? []) listener();
    },
    remove(key: string): void {
      if (!isCurrent() || !values.delete(key)) return;
      for (const listener of listeners.get(key) ?? []) listener();
    },
    removeMatching(matches: (key: string) => boolean): void {
      if (!isCurrent()) return;
      for (const key of values.keys())
        if (matches(key)) {
          values.delete(key);
          for (const listener of listeners.get(key) ?? []) listener();
        }
    },
  };
}
export type PrivateStateAccess = ReturnType<typeof privateStateAccess>;

/** Revokes captured writers before releasing private values. No persistent storage is read. */
export function clearPrivateState(): void {
  privateOwner = null;
  generation++;
  values.clear();
  for (const callbacks of listeners.values()) for (const listener of callbacks) listener();
}

/** Called only after the native view proves the private owner/timeline. Returns
 * whether ownership changed so existing feature stores can retire their handles. */
export function adoptPrivateStateOwner(owner: string | null): boolean {
  if (owner === privateOwner) return false;
  clearPrivateState();
  privateOwner = owner;
  return true;
}

export function usePrivateState<T>(key: string, fallback: T) {
  const access = useMemo(privateStateAccess, [key]);
  const initial = useMemo(() => fallback, [key]);
  const subscribe = useCallback(
    (listener: () => void) => {
      let callbacks = listeners.get(key);
      if (!callbacks) listeners.set(key, (callbacks = new Set()));
      callbacks.add(listener);
      return () => {
        callbacks.delete(listener);
        if (!callbacks.size) listeners.delete(key);
      };
    },
    [key],
  );
  const value = useSyncExternalStore(subscribe, () => access.read(key, initial));
  const update = useCallback(
    (next: SetStateAction<T>) => {
      const previous = access.read(key, initial);
      access.write(key, typeof next === 'function' ? (next as (value: T) => T)(previous) : next);
    },
    [access, key],
  );
  return [value, update] as const;
}
