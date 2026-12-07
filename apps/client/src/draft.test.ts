import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { clearDraft, composerDraftKey, emptyDraft, readDraft, saveDraft } from './draft';
import { adoptPrivateStateOwner, clearPrivateState, privateStateAccess } from './private-state';

beforeEach(() => {
  clearPrivateState();
  adoptPrivateStateOwner('test-owner');
});
afterEach(() => vi.unstubAllGlobals());

describe('local composer draft', () => {
  it('restores exact text in its selected mode, then removes a cleared draft', () => {
    const memory = privateStateAccess();
    const key = composerDraftKey('private-owner', 'act', null);
    const draft = { text: '  Could we make a sling?\n', revision: 'edit-1' };
    saveDraft(key, draft, memory);
    expect(readDraft(key, memory)).toEqual(draft);
    saveDraft(key, { text: '', revision: 'edit-2' }, memory);
    expect(readDraft(key, memory)).toEqual(emptyDraft());
    expect(memory.read(key!, null)).toBeNull();
  });

  it('keeps recipients, private owners and action drafts separate without choosing a person', () => {
    const memory = privateStateAccess();
    const key = composerDraftKey('owner-a', 'speak', 'person-a');
    const draft = {
      text: 'What do you think?',
      revision: 'edit-1',
      item: { itemId: 'permitted-item', name: 'Copper cup' },
    };
    saveDraft(key, draft, memory);
    expect(readDraft(key, memory)).toEqual(draft);
    for (const other of [
      composerDraftKey('owner-a', 'speak', 'person-b'),
      composerDraftKey('owner-b', 'speak', 'person-a'),
      composerDraftKey('owner-a', 'act', 'person-a'),
      composerDraftKey('owner-a', 'speak', null),
      composerDraftKey(null, 'speak', 'person-a'),
    ])
      expect(readDraft(other, memory)).toEqual(emptyDraft());
    saveDraft(null, draft, memory);
    expect(readDraft(key, memory)).toEqual(draft);
  });

  it('clears private composer drafts for every recipient and owner on access replacement', () => {
    const memory = privateStateAccess();
    const firstKey = composerDraftKey('owner-a', 'speak', 'person-a')!;
    const secondKey = composerDraftKey('owner-b', 'act', null)!;
    saveDraft(firstKey, { text: 'First private draft', revision: 'edit-1' }, memory);
    saveDraft(secondKey, { text: 'Second private draft', revision: 'edit-2' }, memory);
    memory.write('unrelated-state', 'preserved');
    clearDraft();
    expect(readDraft(firstKey, memory)).toEqual(emptyDraft());
    expect(readDraft(secondKey, memory)).toEqual(emptyDraft());
    expect(memory.read('unrelated-state', '')).toBe('preserved');
  });

  it.each([
    '{broken',
    '{"text":"Missing revision"}',
    '{"text":"Wrong item","revision":"edit-1","item":{}}',
  ])('never adopts an obsolete persistent draft record: %s', (saved) => {
    const getItem = vi.fn(() => saved);
    vi.stubGlobal('sessionStorage', { getItem });
    const memory = privateStateAccess();
    const key = composerDraftKey('owner-a', 'speak', 'person-a')!;
    const otherKey = composerDraftKey('owner-a', 'speak', 'person-b')!;
    saveDraft(otherKey, { text: 'Another person', revision: 'edit-1' }, memory);
    expect(readDraft(key, memory)).toEqual(emptyDraft());
    expect(readDraft(otherKey, memory).text).toBe('Another person');
    expect(getItem).not.toHaveBeenCalled();
  });

  it('does not block editing when browser privacy policy rejects storage access', () => {
    const getItem = vi.fn(() => {
      throw new Error('Storage is unavailable');
    });
    vi.stubGlobal('sessionStorage', { getItem });
    const memory = privateStateAccess();
    expect(readDraft('scoped-draft', memory)).toEqual(emptyDraft());
    expect(() =>
      saveDraft('scoped-draft', { text: 'Keep writing', revision: 'edit-1' }, memory),
    ).not.toThrow();
    expect(() => clearDraft()).not.toThrow();
    expect(getItem).not.toHaveBeenCalled();
  });

  it('keeps the newest in-memory edit when persistent storage quota is exhausted', () => {
    const setItem = vi.fn(() => {
      throw new Error('Quota exceeded');
    });
    vi.stubGlobal('sessionStorage', { setItem });
    const memory = privateStateAccess();
    saveDraft('scoped-draft', { text: 'Existing draft', revision: 'edit-1' }, memory);
    const next = { text: 'A new draft', revision: 'edit-2' };
    expect(() => saveDraft('scoped-draft', next, memory)).not.toThrow();
    expect(readDraft('scoped-draft', memory)).toEqual(next);
    expect(setItem).not.toHaveBeenCalled();
  });
});
