import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react';
import type {
  CommandInput,
  GameView,
  GoalEdit,
  GoalImpactReply,
  JournalEdit,
  JournalGoal,
  JournalPlansPage,
} from '@open-legend/protocol';
import { AccessError, AccessScopeChangedError, postPrivateRead } from '../api';
import type { CommandDispatcher } from '../command-request';
import { Button, Tag } from '../design-system/components';
import { LoadingIndicator } from '../design-system/loading';
import { SearchInput } from '../design-system/search-input';
import {
  useJournalDrafts,
  type JournalNoteDraft as NoteDraft,
  type JournalTimingDraft as TimingDraft,
  type PlanDraft as Draft,
} from '../draft';
import { EventTime, useSimulationClock } from './event-time';
import type { JournalMemoryLink } from './memory-history';
import { useInventoryCommand } from './use-inventory-command';

const detailLabels = {
  reason: 'Reason',
  conditions: 'Conditions',
  progress: 'Progress',
  importance: 'Importance (0–10)',
} as const;
type GoalDetailField = keyof typeof detailLabels;
type DetailDraft = Draft['details'];
const detailFields = Object.keys(detailLabels) as GoalDetailField[];
type GoalImpact = GoalImpactReply['impact'];
const status = { active: 'Active', paused: 'Paused', completed: 'Done', abandoned: 'Abandoned' };
const ended = (goal: JournalGoal) => goal.status === 'completed' || goal.status === 'abandoned';
// A page only proves revisions of entries it includes. Save checks the exact draft revision.
function draftTargetChanged(
  target: { revision: number } | undefined,
  listed: { revision: number } | undefined,
) {
  return target !== undefined && listed !== undefined && target.revision !== listed.revision;
}
const impactState = {
  'will-stop': 'will stop',
  'will-wait': 'will wait',
  'will-continue': 'will continue',
  'already-running': 'is already running',
};

function timing(draft: TimingDraft | undefined) {
  const first = draft?.minutes?.trim() ? Number(draft.minutes) * 60 : undefined;
  const every = draft?.repeats?.trim() ? Number(draft.repeats) * 60 : null;
  const valid =
    (first === undefined || (Number.isFinite(first) && first > 0)) &&
    (every === null || (first !== undefined && Number.isFinite(every) && every > 0));
  return { first, every, valid };
}

function noteReminder(
  draft: NoteDraft,
): Pick<JournalEdit, 'remindAfterSeconds' | 'repeatSeconds' | 'observeEncounter'> {
  if (draft.reminder === 'encounter' && draft.subjectId)
    return { observeEncounter: { subjectId: draft.subjectId, repeat: !!draft.repeatEncounter } };
  if (draft.reminder === 'timed') {
    const { first, every } = timing(draft);
    if (first !== undefined) return { remindAfterSeconds: first, repeatSeconds: every };
  }
  return {};
}

function detailEdit(draft: DetailDraft | undefined): GoalEdit['details'] {
  if (!draft) return undefined;
  const change: NonNullable<GoalEdit['details']> = {};
  for (const field of detailFields) {
    const text = draft[field]?.trim();
    if (text === undefined) continue;
    if (field === 'importance') change.importance = text === '' ? null : Number(text);
    else change[field] = text === '' ? null : text;
  }
  return change;
}

function TimingFields({
  draft,
  label,
  change,
}: {
  draft: TimingDraft;
  label: string;
  change(edit: TimingDraft): void;
}) {
  return (
    <>
      <label>
        {label} (game minutes)
        <input
          inputMode="decimal"
          value={draft.minutes ?? ''}
          onChange={(event) => change({ minutes: event.target.value })}
        />
      </label>
      <label>
        Repeat every (game minutes, optional)
        <input
          inputMode="decimal"
          value={draft.repeats ?? ''}
          onChange={(event) => change({ repeats: event.target.value })}
        />
      </label>
    </>
  );
}

/** The existing Journal owns scope and placement. Goals come from the native
 * personal agency writer, and the normal command owner's receipt guards retries. */
export function Plans({
  view,
  visible,
  connected,
  command,
  findConversation,
  memorySource,
  clearMemorySource,
  readLinkedMemory,
  reminderRequest = 0,
}: {
  view: GameView;
  visible: boolean;
  connected: boolean;
  command: CommandDispatcher;
  findConversation: () => void;
  memorySource?: string;
  clearMemorySource: () => void;
  readLinkedMemory: (link: JournalMemoryLink) => void;
  reminderRequest?: number;
}) {
  const id = useId();
  const { player, access } = view;
  const readable = visible && connected && access?.actorId === player.id;
  const historyEpoch = view.historyEpoch;
  const [loadedPage, setPage] = useState<
    JournalPlansPage & {
      revision: string;
      search: string;
      scope?: string;
      historyEpoch: GameView['historyEpoch'];
    }
  >();
  const [error, setError] = useState('');
  const [searchText, setSearchText] = useState('');
  const [searchDay, setSearchDay] = useState('');
  const [filter, setFilter] = useState<{
    query?: string;
    from?: number;
    before?: number;
    includeHidden?: boolean;
  }>({});
  const search = JSON.stringify(filter);
  const filtered = !!filter.query || filter.from !== undefined;
  useEffect(() => {
    if (!reminderRequest) return;
    setSearchText('');
    setSearchDay('');
    setFilter({ includeHidden: true });
    setMore(undefined);
  }, [reminderRequest]);
  const page =
    loadedPage?.search === search &&
    loadedPage.scope === access?.scope &&
    loadedPage.historyEpoch === historyEpoch
      ? loadedPage
      : undefined;
  const [refresh, setRefresh] = useState(0);
  const { draft, setDraft, noteDraft, setNoteDraft, refuseDraftAccess, withdrawDraftRead } =
    useJournalDrafts(view);
  const [more, setMore] = useState<{ key: string; after: string }>();
  const [moreGoals, setMoreGoals] = useState<{ key: string; after: string }>();
  const revision = JSON.stringify([
    historyEpoch,
    player.goalsRevision,
    player.journalRevision,
    refresh,
    search,
  ]);
  const after = more?.key === revision ? more.after : undefined;
  const goalAfter = moreGoals?.key === revision ? moreGoals.after : undefined;
  const cut = JSON.stringify([revision, after, goalAfter]);
  const previewOwner = JSON.stringify([readable, access?.scope, access?.controlGeneration, cut]);
  const owner = useRef(previewOwner);
  owner.current = previewOwner;
  const previewRead = useRef<AbortController | undefined>(undefined);
  const [previewing, setPreviewing] = useState('');
  const [preview, setPreview] = useState<{
    key: string;
    edit: GoalEdit;
    label: string;
    objective: string;
    impact: GoalImpact;
  }>();
  const forgetPage = useCallback(
    (cause: 'history' | 'scope' | 'denied') => {
      setPage(undefined);
      setPreview(undefined);
      previewRead.current?.abort();
      if (cause === 'denied') refuseDraftAccess();
      else withdrawDraftRead(cause === 'scope');
    },
    [refuseDraftAccess, withdrawDraftRead],
  );
  useEffect(() => {
    setPreview(undefined);
    setPreviewing('');
    return () => previewRead.current?.abort();
  }, [previewOwner]);
  const goals = page?.goals ?? [];
  const sharedTimes = useMemo(() => {
    const counts = new Map<number, number>();
    const add = (at: number | undefined) => {
      if (at !== undefined) counts.set(at, (counts.get(at) ?? 0) + 1);
    };
    page?.goals.forEach((goal) => {
      if (goal.status === 'active' || goal.reviewWhilePaused) add(goal.reviewAt);
    });
    page?.entries.forEach((note) => add(note.remindAt));
    return counts;
  }, [page]);
  const sharesTime = (at: number | undefined) => at !== undefined && (sharedTimes.get(at) ?? 0) > 1;
  useEffect(() => {
    if (!readable || page?.revision === cut) return;
    const controller = new AbortController();
    setError('');
    void postPrivateRead<JournalPlansPage | { ok: false; message?: string; code?: string }>(
      '/api/journal',
      {
        actorId: player.id,
        ...filter,
        ...(after ? { after } : {}),
        ...(goalAfter ? { goalAfter } : {}),
      },
      controller.signal,
    )
      .then((result) => {
        if (controller.signal.aborted) return;
        if (!result.ok) {
          if (result.code === 'history-changed') forgetPage('history');
          throw new Error(result.message ?? 'Could not read your plans.');
        }
        setPage({ ...result, revision: cut, search, scope: access?.scope, historyEpoch });
      })
      .catch((failure: unknown) => {
        if (controller.signal.aborted) return;
        if (failure instanceof AccessError)
          forgetPage(failure instanceof AccessScopeChangedError ? 'scope' : 'denied');
        setError(failure instanceof Error ? failure.message : 'Could not read your plans.');
      });
    return () => controller.abort();
  }, [
    readable,
    player.id,
    access?.scope,
    cut,
    after,
    goalAfter,
    page?.revision,
    filter,
    search,
    historyEpoch,
    forgetPage,
  ]);
  useEffect(() => {
    if (!readable || !draft?.needsCurrentGoal || page?.revision !== cut) return;
    const target = draft.target;
    if (
      target &&
      page.goals.some((goal) => goal.id === target.id && goal.revision === target.revision)
    )
      setDraft((current) => (current === draft ? { ...draft, needsCurrentGoal: false } : current));
  }, [readable, draft, page, cut, setDraft]);
  const operation = useInventoryCommand({
    task: 'plans',
    worldId: view.worldId,
    actorId: player.id,
    timeline: view.saveTimeline,
    scope: access?.scope ?? '',
    recoveryScope: access?.commandRecoveryScope,
    epoch: view.commandEpoch,
    connected: connected && !!access?.controlling,
    command,
    onResolved(result, request) {
      const sent = request.command as CommandInput | null;
      const saved = sent?.goal;
      const note = sent?.journal;
      if (!result.ok) {
        // After reconnect, the retained original can be the only copy of the
        // writing. Keep it in the editor even if its outcome remains unknown.
        if (typeof saved?.objective === 'string') {
          const {
            objective,
            goalId,
            expectedRevision,
            parentId,
            reviewAfterSeconds,
            reviewEverySeconds,
          } = saved;
          setDraft(
            (value) =>
              value ?? {
                objective,
                objectiveEdited: true,
                parentId: parentId === null ? null : undefined,
                needsCurrentGoal: !!goalId,
                minutes: reviewAfterSeconds ? String(reviewAfterSeconds / 60) : '',
                repeats: reviewEverySeconds ? String(reviewEverySeconds / 60) : '',
                clearReview: reviewAfterSeconds === null,
                details: saved.details
                  ? Object.fromEntries(
                      Object.entries(saved.details).map(([key, value]) => [
                        key,
                        value === null ? '' : String(value),
                      ]),
                    )
                  : undefined,
                target:
                  goalId && expectedRevision !== null
                    ? { id: goalId, revision: expectedRevision }
                    : undefined,
              },
          );
        }
        if (typeof note?.text === 'string') {
          const {
            text,
            remindAfterSeconds,
            repeatSeconds,
            observeEncounter,
            entryId,
            expectedRevision,
          } = note;
          setNoteDraft(
            (value) =>
              value ?? {
                text,
                textEdited: true,
                minutes: remindAfterSeconds ? String(remindAfterSeconds / 60) : '',
                repeats: repeatSeconds ? String(repeatSeconds / 60) : '',
                reminder: observeEncounter ? 'encounter' : remindAfterSeconds ? 'timed' : 'keep',
                repeatEncounter: observeEncounter?.repeat,
                target:
                  entryId && expectedRevision !== undefined
                    ? { id: entryId, revision: expectedRevision }
                    : undefined,
              },
          );
        }
        return;
      }
      if (sent?.journalSource && sent.journalSource === memorySource) clearMemorySource();
      setDraft((value) => {
        if (!value || !saved) return value;
        const date = timing(value);
        return (value.objective?.trim() ?? saved.objective) === saved.objective &&
          (value.target?.id ?? null) === saved.goalId &&
          (value.target?.revision ?? null) === saved.expectedRevision &&
          value.parentId === saved.parentId &&
          (value.clearReview ? null : date.first) === saved.reviewAfterSeconds &&
          date.every === (saved.reviewEverySeconds ?? null) &&
          JSON.stringify(detailEdit(value.details)) === JSON.stringify(saved.details)
          ? undefined
          : value;
      });
      if (note && note.text !== undefined)
        setNoteDraft((value) => {
          if (!value) return value;
          const reminder = noteReminder(value);
          const sentMode = note.observeEncounter
            ? 'encounter'
            : note.remindAfterSeconds != null
              ? 'timed'
              : 'keep';
          return (value.text?.trim() ?? note.text) === note.text &&
            value.target?.id === note.entryId &&
            value.target?.revision === note.expectedRevision &&
            (value.reminder ?? 'keep') === sentMode &&
            reminder.remindAfterSeconds === note.remindAfterSeconds &&
            reminder.repeatSeconds === note.repeatSeconds &&
            reminder.observeEncounter?.subjectId === note.observeEncounter?.subjectId &&
            reminder.observeEncounter?.repeat === note.observeEncounter?.repeat
            ? undefined
            : value;
        });
      setRefresh((value) => value + 1);
    },
  });
  const current = readable && page?.revision === cut && !error;
  const canEdit =
    current && !!access?.controlling && !operation.pending && previewing !== previewOwner;
  const pending = operation.pending;
  const review = preview?.key === previewOwner ? preview : undefined;
  const submission = pending?.request?.command as CommandInput | undefined;
  const submittedGoal = submission?.goal;
  const showSubmittedGoal =
    current &&
    submittedGoal?.objective &&
    (!submittedGoal.goalId ||
      goals.some(
        (goal) =>
          goal.id === submittedGoal.goalId && goal.revision === submittedGoal.expectedRevision,
      ));
  const latest = draft?.target && goals.find((goal) => goal.id === draft.target?.id);
  const reviewTiming = timing(draft);
  const detailChanges = detailEdit(draft?.needsCurrentGoal ? undefined : draft?.details);
  const importance = detailChanges?.importance;
  const validImportance =
    importance == null || (Number.isFinite(importance) && importance >= 0 && importance <= 10);
  const stale = draftTargetChanged(draft?.target, latest);
  const planTarget = (!stale && latest) || draft?.target;
  const objective = draft?.needsCurrentGoal
    ? ''
    : (draft?.objective ?? (!stale ? latest?.objective : undefined) ?? '');
  const selectedParentId =
    (draft?.parentId === undefined ? planTarget?.parentId : draft.parentId) ?? '';
  const parentChoices = draft
    ? goals.filter((goal) => !ended(goal) && goal.id !== draft.target?.id)
    : [];
  function open(goal?: JournalGoal) {
    setDraft({ target: goal, objective: goal?.objective ?? '' });
  }
  function sendEdit(edit: GoalEdit, label: string, impact?: GoalImpact) {
    void operation.dispatch({
      id: 'plans-' + label,
      label,
      enabled: true,
      command: {
        type: 'goal',
        goal: edit,
        ...(impact ? { expectedGoalImpact: impact.reference } : {}),
      },
    });
  }
  function edit(goal: JournalGoal, operationKind: GoalEdit['operation'], label: string) {
    if (!canEdit) return;
    const change: GoalEdit = {
      operation: operationKind,
      goalId: goal.id,
      expectedRevision: goal.revision,
      objective: null,
    };
    setPreview(undefined);
    if (operationKind === 'resume') {
      sendEdit(change, label);
      return;
    }
    previewRead.current?.abort();
    const read = new AbortController();
    previewRead.current = read;
    setPreviewing(previewOwner);
    operation.setMessage('');
    void postPrivateRead<
      { ok: true; impact: GoalImpact } | { ok: false; message?: string; code?: string }
    >('/api/journal', { actorId: player.id, previewGoal: change }, read.signal)
      .then((result) => {
        if (read.signal.aborted || owner.current !== previewOwner) return;
        if (!result.ok) {
          if (result.code === 'history-changed') forgetPage('history');
          throw new Error(result.message ?? 'Could not check what this plan will affect.');
        }
        if (result.impact.steps.length === 0) sendEdit(change, label, result.impact);
        else
          setPreview({
            key: previewOwner,
            edit: change,
            label,
            objective: goal.objective,
            impact: result.impact,
          });
      })
      .catch((failure: unknown) => {
        if (read.signal.aborted || owner.current !== previewOwner) return;
        if (failure instanceof AccessError)
          forgetPage(failure instanceof AccessScopeChangedError ? 'scope' : 'denied');
        operation.setMessage(
          failure instanceof Error
            ? failure.message
            : 'Could not check what this plan will affect.',
        );
      })
      .finally(() => {
        if (previewRead.current === read) setPreviewing('');
      });
  }
  function save() {
    if (!draft || !canEdit || stale || !objective.trim() || !reviewTiming.valid || !validImportance)
      return;
    const label = draft.target ? 'Save changes' : 'Add plan';
    void operation.dispatch({
      id: 'plans-edit',
      label,
      enabled: true,
      command: {
        type: 'goal',
        goal: {
          operation: draft.target ? 'revise' : 'create',
          goalId: draft.target?.id ?? null,
          expectedRevision: draft.target?.revision ?? null,
          objective: objective.trim(),
          ...(draft.parentId === undefined ? {} : { parentId: draft.parentId }),
          ...(draft.clearReview
            ? { reviewAfterSeconds: null, reviewEverySeconds: null }
            : reviewTiming.first !== undefined
              ? { reviewAfterSeconds: reviewTiming.first, reviewEverySeconds: reviewTiming.every }
              : {}),
          ...(detailChanges ? { details: detailChanges } : {}),
        },
        ...(memorySource ? { journalSource: memorySource } : {}),
      },
    });
  }
  function saveNote(edit: JournalEdit, label: string, source?: string) {
    if (!canEdit) return;
    void operation.dispatch({
      id: 'journal-note-' + label,
      label,
      enabled: true,
      command: { type: 'journal', journal: edit, ...(source ? { journalSource: source } : {}) },
    });
  }
  const { first: noteDelay, valid: validDelay } = timing(noteDraft);
  const selectingEncounter = noteDraft?.reminder === 'encounter';
  const selectingTime = noteDraft?.reminder === 'timed';
  const encounterPeople = useMemo(
    () =>
      selectingEncounter && readable
        ? view.entities.filter(
            (entity) => entity.kind === 'actor' && entity.observation.kind === 'current',
          )
        : [],
    [selectingEncounter, readable, view.entities],
  );
  const canSaveReminder = selectingEncounter
    ? encounterPeople.some((person) => person.id === noteDraft?.subjectId)
    : !selectingTime || (noteDelay !== undefined && validDelay);
  const newerNote =
    noteDraft?.target && page?.entries.find((entry) => entry.id === noteDraft.target?.id);
  const staleNote = draftTargetChanged(noteDraft?.target, newerNote);
  const noteTarget = (!staleNote && newerNote) || noteDraft?.target;
  const noteText =
    noteDraft?.text ?? (noteDraft?.target ? (!staleNote ? newerNote?.text : undefined) : '');
  const keepsReminder = noteTarget?.remindAt !== undefined || !!noteTarget?.encounterReminder;
  const renderGoal = (goal: JournalGoal) => (
    <article className="ol-plan-card" key={goal.id}>
      <p>
        <strong>{goal.objective}</strong> <Tag>{status[goal.status]}</Tag>
      </p>
      {goal.reviewAt !== undefined && (
        <p className="ol-caption">
          {goal.status === 'paused' && !goal.reviewWhilePaused ? 'Paused review' : 'Review'}{' '}
          <EventTime time={goal.reviewAt} />
          {goal.reviewEverySeconds !== undefined &&
            ` · Repeats every ${goal.reviewEverySeconds / 60} game minutes`}
          {(goal.status === 'active' || goal.reviewWhilePaused) &&
            sharesTime(goal.reviewAt) &&
            ' · Shares this time with another entry on this page'}
        </p>
      )}
      {goal.parentId && (
        <p className="ol-caption">
          Part of {goals.find((parent) => parent.id === goal.parentId)?.objective ?? 'another plan'}
        </p>
      )}
      {goal.details && detailFields.some((field) => goal.details?.[field] != null) && (
        <details>
          <summary>Details</summary>
          <dl>
            {detailFields.flatMap((field) => {
              const value = goal.details?.[field];
              return value == null
                ? []
                : [
                    <dt key={`${field}-label`}>{detailLabels[field]}</dt>,
                    <dd key={field}>{value}</dd>,
                  ];
            })}
          </dl>
        </details>
      )}
      <div className="ol-actions">
        {!ended(goal) && (
          <Button
            size="sm"
            variant="quiet"
            disabled={!canEdit || !!draft}
            onPress={() => open(goal)}
          >
            Edit
          </Button>
        )}
        {goal.status === 'active' ? (
          <Button
            size="sm"
            variant="quiet"
            disabled={!canEdit}
            onPress={() => edit(goal, 'pause', 'Pause')}
          >
            Pause
          </Button>
        ) : (
          <Button
            size="sm"
            variant="quiet"
            disabled={!canEdit}
            onPress={() => edit(goal, 'resume', ended(goal) ? 'Reopen' : 'Resume')}
          >
            {ended(goal) ? 'Reopen' : 'Resume'}
          </Button>
        )}
        {!ended(goal) && (
          <>
            <Button
              size="sm"
              variant="quiet"
              disabled={!canEdit}
              onPress={() => edit(goal, 'complete', 'Mark done')}
            >
              Mark done
            </Button>
            <Button
              size="sm"
              variant="quiet"
              disabled={!canEdit}
              onPress={() => edit(goal, 'abandon', 'Abandon')}
            >
              Abandon
            </Button>
          </>
        )}
      </div>
    </article>
  );
  return (
    <section aria-label="Your plans" className="ol-plans">
      <h3 className="ol-heading">Your plans</h3>
      <div className="ol-actions">
        <Button variant="primary" disabled={!canEdit || !!draft} onPress={() => open()}>
          New plan
        </Button>
        <Button variant="quiet" onPress={findConversation}>
          Find a conversation
        </Button>
        <Button
          variant="quiet"
          disabled={!readable}
          onPress={() => setRefresh((value) => value + 1)}
        >
          Refresh
        </Button>
      </div>
      <LoadingIndicator
        active={!!readable && page?.revision !== cut && !error}
        label="Reading plans and notes"
      />
      <form
        className="ol-memory-search"
        aria-label="Search plans and private notes"
        onSubmit={(event) => {
          event.preventDefault();
          const day = Number(searchDay);
          const midnight = (day - 1) * 86400 - view.clock.offsetHours * 3600;
          if (
            searchDay.trim() &&
            (!Number.isSafeInteger(day) || day < 1 || midnight + 86400 <= 0)
          ) {
            setError('Choose a valid scheduled day.');
            return;
          }
          const query = searchText.trim();
          const next = {
            ...(query ? { query } : {}),
            ...(searchDay.trim() ? { from: Math.max(0, midnight), before: midnight + 86400 } : {}),
            ...(filter.includeHidden ? { includeHidden: true } : {}),
          };
          if (JSON.stringify(next) !== search) setFilter(next);
          else setRefresh((value) => value + 1);
        }}
      >
        <SearchInput
          aria-label="Search plans and private notes"
          value={searchText}
          maxLength={128}
          onChange={(event) => setSearchText(event.target.value)}
          placeholder="Search plans and notes…"
        />
        <label>
          Scheduled {view.clock.dayLabel?.toLowerCase() ?? 'day'}
          <input
            type="number"
            min="1"
            value={searchDay}
            onChange={(event) => setSearchDay(event.target.value)}
          />
        </label>
        <Button type="submit" disabled={!readable}>
          Search
        </Button>
        {filtered && (
          <Button
            variant="quiet"
            onPress={() => {
              setSearchText('');
              setSearchDay('');
              setFilter({});
            }}
          >
            Clear filters
          </Button>
        )}
        <label>
          <input
            type="checkbox"
            checked={!!filter.includeHidden}
            onChange={(event) => {
              const { includeHidden: _, ...currentFilter } = filter;
              setFilter(
                event.target.checked ? { ...currentFilter, includeHidden: true } : currentFilter,
              );
            }}
          />
          Show hidden notes
        </label>
      </form>
      {error && <p role="status">{error}</p>}
      {memorySource && (
        <section className="ol-plan-card" aria-label="Selected memory">
          <p>Save the selected memory here or attach it when saving a plan or note.</p>
          <div className="ol-actions">
            <Button
              variant="primary"
              disabled={!canEdit}
              onPress={() => saveNote({}, 'Save linked memory', memorySource)}
            >
              Save linked memory
            </Button>
            <Button variant="quiet" disabled={!!pending} onPress={clearMemorySource}>
              Clear selected memory
            </Button>
          </div>
        </section>
      )}
      {draft?.needsCurrentGoal && (
        <section className="ol-plan-card" aria-label="Edit plan">
          <p role="status">
            {latest
              ? 'This plan changed while you were editing.'
              : 'Find this plan in the Journal to continue editing.'}
          </p>
          <div className="ol-actions">
            {latest && !ended(latest) && (
              <Button
                variant="quiet"
                disabled={!canEdit}
                onPress={() =>
                  setDraft({
                    ...draft,
                    target: latest,
                    objective: latest.objective,
                    objectiveEdited: false,
                    needsCurrentGoal: false,
                    details: undefined,
                  })
                }
              >
                Keep timing edits for the current version
              </Button>
            )}
            <Button variant="quiet" disabled={!!pending} onPress={() => setDraft(undefined)}>
              Cancel edits
            </Button>
          </div>
        </section>
      )}
      {draft && !draft.needsCurrentGoal && (
        <section className="ol-plan-card" aria-label={draft.target ? 'Edit plan' : 'New plan'}>
          <label htmlFor={id + '-objective'}>What do you want to do?</label>
          <textarea
            id={id + '-objective'}
            maxLength={500}
            value={objective}
            onChange={(event) =>
              setDraft({ ...draft, objective: event.target.value, objectiveEdited: true })
            }
          />
          <TimingFields
            draft={draft}
            label="Reconsider in"
            change={(change) => setDraft({ ...draft, ...change, clearReview: false })}
          />
          {(planTarget?.reviewAt !== undefined || draft.clearReview) && (
            <label>
              <input
                type="checkbox"
                checked={!!draft.clearReview}
                onChange={(event) => {
                  const clearReview = event.target.checked;
                  setDraft({
                    ...draft,
                    ...(clearReview ? { minutes: '', repeats: '' } : {}),
                    clearReview,
                  });
                }}
              />
              Remove scheduled review
            </label>
          )}
          {!reviewTiming.valid && (
            <p role="status">
              Use positive numbers and set the first review before adding repeats.
            </p>
          )}
          <details>
            <summary>Details</summary>
            {detailFields.map((field) => (
              <label key={field}>
                {detailLabels[field]}
                <input
                  inputMode={field === 'importance' ? 'decimal' : undefined}
                  value={draft.details?.[field] ?? planTarget?.details?.[field] ?? ''}
                  onChange={(event) =>
                    setDraft({
                      ...draft,
                      details: { ...draft.details, [field]: event.target.value },
                    })
                  }
                />
              </label>
            ))}
            {!validImportance && <p role="status">Choose an importance from 0 to 10.</p>}
          </details>
          {(!!goals.length || !!selectedParentId) && (
            <label>
              Part of a plan
              <select
                value={selectedParentId}
                onChange={(event) => setDraft({ ...draft, parentId: event.target.value || null })}
              >
                <option value="">None</option>
                {selectedParentId &&
                  !parentChoices.some((goal) => goal.id === selectedParentId) && (
                    <option value={selectedParentId}>
                      {draft.parentId === undefined
                        ? 'Current parent plan'
                        : 'Selected parent plan'}
                    </option>
                  )}
                {parentChoices.map((goal) => (
                  <option key={goal.id} value={goal.id}>
                    {goal.objective}
                  </option>
                ))}
              </select>
            </label>
          )}
          {stale && (
            <p role="status">
              The plan changed while you were editing.
              {latest && (
                <>
                  {' '}
                  It now says “{latest.objective}” ({status[latest.status]}).
                </>
              )}
            </p>
          )}
          <div className="ol-actions">
            <Button
              variant="primary"
              disabled={
                !canEdit || !!stale || !objective.trim() || !reviewTiming.valid || !validImportance
              }
              onPress={save}
            >
              {draft.target ? 'Save changes' : 'Add plan'}
            </Button>
            {stale && latest && !ended(latest) && (
              <Button
                variant="quiet"
                disabled={!canEdit}
                onPress={() => {
                  setDraft({
                    ...draft,
                    target: latest,
                    objective: draft.objectiveEdited ? draft.objective : latest.objective,
                  });
                }}
              >
                Keep edits for the current version
              </Button>
            )}
            <Button variant="quiet" disabled={!!pending} onPress={() => setDraft(undefined)}>
              Cancel edits
            </Button>
          </div>
        </section>
      )}
      {operation.message && <p role="status">{operation.message}</p>}
      {previewing === previewOwner && <p role="status">Checking what this plan will affect…</p>}
      {review && (
        <section aria-label="Review plan change" className="ol-plan-card">
          <p>
            <strong>{review.objective}</strong>
          </p>
          <ul>
            {review.impact.steps.map((step) => (
              <li key={step.id}>
                {step.suspended ? 'Interrupted step' : 'Step'} {step.position}{' '}
                {impactState[step.state]}.
              </li>
            ))}
          </ul>
          <div className="ol-actions">
            <Button
              variant="primary"
              disabled={!canEdit}
              onPress={() => {
                setPreview(undefined);
                sendEdit(review.edit, review.label, review.impact);
              }}
            >
              Confirm {review.label.toLowerCase()}
            </Button>
            <Button variant="quiet" onPress={() => setPreview(undefined)}>
              Keep current plan
            </Button>
          </div>
        </section>
      )}
      {pending && (
        <div>
          {!draft && showSubmittedGoal && <p>{submittedGoal.objective}</p>}
          {current && !noteDraft && submission?.journal?.text && <p>{submission.journal.text}</p>}
          <Button
            variant="quiet"
            disabled={!connected || pending.status !== 'unknown'}
            onPress={operation.check}
          >
            {pending.accepted ? 'Check save' : 'Check original result'}
          </Button>
        </div>
      )}
      {page?.scanLimited && (
        <p role="status">Only part of your Journal was searched. Open an older page to continue.</p>
      )}
      {page && goals.length === 0 && (
        <p>{filtered ? 'No plans match on this page.' : 'You have no saved plans.'}</p>
      )}
      {goals.filter((goal) => !ended(goal)).map(renderGoal)}
      {goals.some(ended) && (
        <details>
          <summary>Past plans</summary>
          {goals.filter(ended).map(renderGoal)}
        </details>
      )}
      <div className="ol-actions">
        {goalAfter && (
          <Button variant="quiet" disabled={!readable} onPress={() => setMoreGoals(undefined)}>
            Recent plans
          </Button>
        )}
        {page?.goalNext && (
          <Button
            variant="quiet"
            disabled={!current}
            onPress={() => setMoreGoals({ key: revision, after: page.goalNext! })}
          >
            {filtered ? 'Search older plans' : 'Older plans'}
          </Button>
        )}
      </div>
      <section aria-label="Private Journal notes" className="ol-plans">
        <h4>Private notes and reminders</h4>
        <p className="ol-caption">
          Only you can read these. They don’t change what your character knows.
        </p>
        {!noteDraft && (
          <div>
            <Button
              variant="quiet"
              disabled={!canEdit}
              onPress={() => setNoteDraft({ text: '', minutes: '' })}
            >
              Write a note
            </Button>
          </div>
        )}
        {noteDraft && (
          <section
            className="ol-plan-card"
            aria-label={noteDraft.target ? 'Edit private note' : 'New private note'}
          >
            <label htmlFor={id + '-note'}>Private note</label>
            <textarea
              id={id + '-note'}
              value={noteText ?? ''}
              maxLength={2000}
              onChange={(event) =>
                setNoteDraft({ ...noteDraft, text: event.target.value, textEdited: true })
              }
            />
            <label>
              Reminder
              <select
                value={noteDraft.reminder ?? 'keep'}
                onChange={(event) =>
                  setNoteDraft({
                    ...noteDraft,
                    reminder: event.target.value as NoteDraft['reminder'],
                  })
                }
              >
                <option value="keep">
                  {keepsReminder ? 'Keep current reminder' : 'No reminder'}
                </option>
                <option value="timed">After some time</option>
                <option value="encounter">Next recognized encounter</option>
              </select>
            </label>
            {selectingTime && (
              <TimingFields
                draft={noteDraft}
                label="Remind me in"
                change={(change) => setNoteDraft({ ...noteDraft, ...change })}
              />
            )}
            {selectingTime && !validDelay && (
              <p role="status">
                Use positive numbers and set the first reminder before adding repeats.
              </p>
            )}
            {selectingEncounter && (
              <>
                <label>
                  Person in view
                  <select
                    value={canSaveReminder ? noteDraft.subjectId : ''}
                    onChange={(event) =>
                      setNoteDraft({ ...noteDraft, subjectId: event.target.value })
                    }
                  >
                    <option value="">Choose a person</option>
                    {encounterPeople.map((person) => (
                      <option value={person.id} key={person.id}>
                        {person.name}
                      </option>
                    ))}
                  </select>
                </label>
                {!encounterPeople.length && (
                  <p role="status">Bring someone into view to set this reminder.</p>
                )}
                <label>
                  <input
                    type="checkbox"
                    checked={!!noteDraft.repeatEncounter}
                    onChange={(event) =>
                      setNoteDraft({ ...noteDraft, repeatEncounter: event.target.checked })
                    }
                  />
                  Repeat on later encounters
                </label>
              </>
            )}
            {staleNote && (
              <p role="status">
                This note changed while you were editing.
                {newerNote && <> It now says “{newerNote.text}”</>}
              </p>
            )}
            <div className="ol-actions">
              <Button
                variant="primary"
                disabled={
                  !canEdit ||
                  staleNote ||
                  noteText === undefined ||
                  (!noteText.trim() &&
                    !selectingTime &&
                    !selectingEncounter &&
                    !keepsReminder &&
                    !memorySource) ||
                  !canSaveReminder
                }
                onPress={() => {
                  if (staleNote || !canSaveReminder || noteText === undefined) return;
                  saveNote(
                    {
                      ...(noteDraft.target
                        ? {
                            entryId: noteDraft.target.id,
                            expectedRevision: noteDraft.target.revision,
                          }
                        : {}),
                      text: noteText.trim(),
                      ...noteReminder(noteDraft),
                    },
                    'Save note',
                    memorySource,
                  );
                }}
              >
                Save note
              </Button>
              {staleNote && newerNote && (
                <Button
                  variant="quiet"
                  disabled={!canEdit}
                  onPress={() => {
                    setNoteDraft({
                      ...noteDraft,
                      target: newerNote,
                      text: noteDraft.textEdited ? noteDraft.text : newerNote.text,
                    });
                  }}
                >
                  Keep edits for the current version
                </Button>
              )}
              <Button variant="quiet" disabled={!!pending} onPress={() => setNoteDraft(undefined)}>
                Cancel edits
              </Button>
            </div>
          </section>
        )}
        {page?.entries.length === 0 && (
          <p>
            {filtered ? 'No private notes match on this page.' : 'No private notes on this page.'}
          </p>
        )}
        {page?.entries.map((entry) => {
          const reminder = player.journalReminder;
          const due =
            reminder?.id === entry.id && reminder.revision === entry.revision
              ? reminder
              : undefined;
          return (
            <article className="ol-plan-card" key={entry.id}>
              {entry.text && <p>{entry.text}</p>}
              {entry.hidden && <Tag>Hidden</Tag>}
              {entry.encounterReminder && (
                <p className="ol-caption">
                  {due
                    ? 'Encounter reminder due'
                    : entry.encounterReminder.repeat
                      ? 'Reminds you at recognized encounters'
                      : 'Reminds you at the next recognized encounter'}
                </p>
              )}
              {entry.remindAt !== undefined && <ReminderTime at={entry.remindAt} />}
              {sharesTime(entry.remindAt) && (
                <p className="ol-caption">Shares this time with another entry on this page</p>
              )}
              {entry.repeatSeconds !== undefined && (
                <p className="ol-caption">Repeats every {entry.repeatSeconds / 60} game minutes</p>
              )}
              {!!due?.missed && <p className="ol-caption">Earlier reminders missed {due.missed}</p>}
              {due?.otherDue && <p className="ol-caption">Other notes also have reminders due.</p>}
              {entry.linkSlots.map((slot, index) => (
                <div className="ol-actions" key={slot}>
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!current}
                    onPress={() =>
                      readLinkedMemory({ id: entry.id, revision: entry.revision, index: slot })
                    }
                  >
                    {entry.linkSlots.length === 1
                      ? 'Read linked memory'
                      : `Read linked memory ${index + 1}`}
                  </Button>
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!canEdit}
                    onPress={() =>
                      saveNote(
                        { entryId: entry.id, expectedRevision: entry.revision, removeLink: slot },
                        'Remove memory link',
                      )
                    }
                  >
                    {entry.linkSlots.length === 1 ? 'Remove link' : `Remove link ${index + 1}`}
                  </Button>
                </div>
              ))}
              <div className="ol-actions">
                {memorySource && !noteDraft && (
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!canEdit}
                    onPress={() =>
                      saveNote(
                        { entryId: entry.id, expectedRevision: entry.revision },
                        'Link selected memory',
                        memorySource,
                      )
                    }
                  >
                    Link selected memory
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="quiet"
                  disabled={!canEdit || !!noteDraft}
                  onPress={() => setNoteDraft({ target: entry, text: entry.text, minutes: '' })}
                >
                  Edit note
                </Button>
                {due && (
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!canEdit}
                    onPress={() =>
                      saveNote(
                        {
                          entryId: due.id,
                          expectedRevision: due.revision,
                          occurrence: due.occurrence,
                          ...(due.occurrenceKey ? { occurrenceKey: due.occurrenceKey } : {}),
                        },
                        'Dismiss reminder',
                      )
                    }
                  >
                    Dismiss reminder
                  </Button>
                )}
                {(entry.remindAt !== undefined || entry.encounterReminder) && (
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!canEdit}
                    onPress={() =>
                      saveNote(
                        {
                          entryId: entry.id,
                          expectedRevision: entry.revision,
                          ...(entry.encounterReminder
                            ? { observeEncounter: null }
                            : { remindAfterSeconds: null }),
                        },
                        'Remove reminder',
                      )
                    }
                  >
                    {entry.repeatSeconds !== undefined || entry.encounterReminder?.repeat
                      ? 'Stop reminders'
                      : 'Remove reminder'}
                  </Button>
                )}
                <Button
                  size="sm"
                  variant="quiet"
                  disabled={!canEdit}
                  onPress={() =>
                    saveNote(
                      {
                        entryId: entry.id,
                        expectedRevision: entry.revision,
                        hidden: !entry.hidden,
                      },
                      entry.hidden ? 'Show note' : 'Hide note',
                    )
                  }
                >
                  {entry.hidden ? 'Show note' : 'Hide note'}
                </Button>
                <details>
                  <summary>Delete note</summary>
                  <Button
                    size="sm"
                    variant="quiet"
                    disabled={!canEdit}
                    onPress={() =>
                      saveNote(
                        { entryId: entry.id, expectedRevision: entry.revision, remove: true },
                        'Delete note',
                      )
                    }
                  >
                    Delete this note
                  </Button>
                </details>
              </div>
            </article>
          );
        })}
        <div className="ol-actions">
          {after && (
            <Button variant="quiet" disabled={!readable} onPress={() => setMore(undefined)}>
              Recent notes
            </Button>
          )}
          {page?.next && (
            <Button
              variant="quiet"
              disabled={!current}
              onPress={() => setMore({ key: revision, after: page.next! })}
            >
              {filtered ? 'Search older notes' : 'Older notes'}
            </Button>
          )}
        </div>
      </section>
    </section>
  );
}

function ReminderTime({ at }: { at: number }) {
  const due = useSimulationClock().seconds >= at;
  return (
    <p className="ol-caption">
      {due ? 'Reminder due' : 'Reminder'} <EventTime time={at} />
    </p>
  );
}
