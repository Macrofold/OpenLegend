import type {
  WorldAgentQuestion,
  WorldAgentQuestionAnswer,
  WorldAgentReply,
  WorldAgentTurnView,
} from '@open-legend/protocol';
import { useEffect, useRef, useState } from 'react';
import {
  Checkbox,
  CheckboxGroup,
  Label,
  Radio,
  RadioGroup,
  TextArea,
  TextField,
} from 'react-aria-components';
import { Button } from '../design-system/components';
import { AccessError, post, postPrivateRead, privateDraftScope } from '../api';
import { pendingRequest, rememberPendingRequest, forgetPendingRequest } from '../pending-requests';
import { useAutomaticReconciliation } from './use-automatic-reconciliation';
import { privateStateAccess } from '../private-state';
import { authoringKey } from './world-agent-identity';

type Answers = WorldAgentQuestionAnswer['answers'];
type Pending = {
  answerId: string;
  answers: Answers;
  supersedes?: string;
  continueIfReady: boolean;
};
function readPending(key: string): Pending | null {
  return pendingRequest<Pending>(key) ?? null;
}
function writePending(key: string, value: Pending, clear = false) {
  if (clear) forgetPendingRequest(key, value);
  else rememberPendingRequest(key, value);
}
const message = (error: unknown) =>
  error instanceof Error ? error.message : 'The answer could not be confirmed.';

/** The local draft never grants authority. Stable request identity survives a lost reply;
 * reconnect only reads status and never sends an answer or starts generation. */
export function WorldAgentQuestionCard({
  question,
  worldId,
  sessionId,
  canAnswer,
  canContinue,
  reason,
  connected,
  visible,
  onChanged,
  onObserved,
}: {
  question: WorldAgentQuestion;
  worldId: string;
  sessionId: string;
  canAnswer: boolean;
  canContinue: boolean;
  reason?: string;
  connected: boolean;
  visible: boolean;
  onChanged(): void;
  onObserved(turn: WorldAgentTurnView): void;
}) {
  // The server must authorize this session/question before rendering the card.
  // Connection IDs change on reload; using them here would lose unsent answers.
  const memory = privateStateAccess();
  const audience = privateDraftScope();
  const recordKey = (record: string) =>
    authoringKey(
      'question-record',
      worldId,
      audience,
      sessionId,
      question.turnId,
      question.digest,
      record,
    );
  const [answers, setAnswers] = useState<Answers>(() =>
    memory.read(recordKey('draft'), question.answer?.answers ?? []),
  );
  const [pending, setPending] = useState<Pending | null>(() => readPending(recordKey('pending')));
  const pendingRef = useRef(pending);
  pendingRef.current = pending;
  const [editingRequested, setEditing] = useState(!question.answer);
  const [editingAnswerId, setEditingAnswerId] = useState(question.answer?.id);
  // A winning answer from another tab is shown as accepted, never overwritten by our draft.
  const editing = editingRequested && editingAnswerId === question.answer?.id;
  const working = useRef(false);
  const alive = useRef(true);
  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  // A different accepted successor resolves a race. Keep our draft for an explicit
  // correction; only an unchanged predecessor leaves the send outcome uncertain.
  const needsConfirmation = (value: Pending, observed = question) =>
    value.answerId !== observed.answer?.id &&
    (!observed.answer || value.supersedes === observed.answer.id);
  const unconfirmed = pending && needsConfirmation(pending) ? pending : null;
  function rememberPending(value: Pending | null) {
    pendingRef.current = value;
    setPending(value);
  }
  function settleConfirmedAnswer() {
    const stored = readPending(recordKey('pending'));
    const original = pendingRef.current ?? stored;
    if (!original) return;
    if (needsConfirmation(original))
      throw new Error(
        'The original answer is still being confirmed. Your later draft remains here.',
      );
    writePending(recordKey('pending'), original, true);
    rememberPending(null);
  }
  const complete = question.questions.every((q) => {
    const value = answers.find((a) => a.questionId === q.id);
    return value?.kind === 'text' ? !!value.text.trim() : !!value?.optionIds.length;
  });
  function update(answer: Answers[number]) {
    const next = [...answers.filter((a) => a.questionId !== answer.questionId), answer];
    setAnswers(next);
    memory.write(recordKey('draft'), next);
  }
  async function act(work: () => Promise<void>) {
    if (working.current || !alive.current) return;
    working.current = true;
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await work();
    } catch (error) {
      if (alive.current) setError(message(error));
    } finally {
      working.current = false;
      if (alive.current) {
        setBusy(false);
        onChanged();
      }
    }
  }
  async function send(saved?: Pending) {
    await act(async () => {
      let dispatched = false;
      try {
        // Check before allocating an identity: optional draft persistence cannot
        // replace an unresolved answer that may already have continued paid work.
        const stored = readPending(recordKey('pending'));
        if (!saved && (pendingRef.current || stored)) {
          if (!pendingRef.current && stored) rememberPending(stored);
          throw new Error(
            'The original answer is still being confirmed. Your later draft remains here.',
          );
        }
        const value = saved ?? {
          answerId: crypto.randomUUID(),
          answers,
          continueIfReady: canContinue,
          ...(question.answer ? { supersedes: question.answer.id } : {}),
        };
        writePending(recordKey('pending'), value);
        rememberPending(value);
        dispatched = true;
        const reply = await post<WorldAgentReply>('/api/world-agent/session/question-answer', {
          worldId,
          sessionId,
          questionTurnId: question.turnId,
          digest: question.digest,
          ...value,
        });
        // Closing or changing access leaves the original answer retained for its
        // next authorized inspection; a late reply cannot reopen the old session.
        if (!alive.current) return;
        if (!reply.ok) {
          if (['authoring-request', 'invalid-input'].includes(reply.code)) {
            setNotice(reply.message);
            writePending(recordKey('pending'), value, true);
            rememberPending(null);
          }
          throw new Error(reply.message);
        }
        // Only this exact acknowledged answer releases the shared pending record.
        setNotice(reply.message);
        setEditing(false);
        writePending(recordKey('pending'), value, true);
        rememberPending(null);
      } catch (failure) {
        throw new Error(`${message(failure)}${dispatched ? '' : ' No answer request was sent.'}`);
      }
    });
  }
  async function resume() {
    await act(async () => {
      const reply = await post<WorldAgentReply>('/api/world-agent/session/question-continue', {
        worldId,
        sessionId,
        questionTurnId: question.turnId,
        answerId: question.answer?.id,
      });
      if (!reply.ok) throw new Error(reply.message);
    });
  }
  useEffect(() => {
    const original = pendingRef.current;
    if (original && !needsConfirmation(original)) {
      writePending(recordKey('pending'), original, true);
      rememberPending(null);
    }
  }, [question.answer?.id]);
  async function reconcileAnswer(signal: AbortSignal) {
    const original = pendingRef.current;
    if (!original || working.current || !connected) return;
    try {
      const result = await postPrivateRead<{
        ok: boolean;
        message?: string;
        data: WorldAgentTurnView | null;
      }>(
        '/api/world-agent/session/turn',
        {
          worldId,
          sessionId,
          requestId: question.turnId,
        },
        signal,
      );
      if (!alive.current || signal.aborted || pendingRef.current !== original) return;
      if (!result.ok) throw new Error(result.message ?? 'The answer is not confirmed yet.');
      const observed = result.data;
      if (!observed?.question || observed.question.digest !== question.digest) return;
      if (!needsConfirmation(original, observed.question)) {
        setEditing(false);
        setError('');
        onObserved(observed);
        writePending(recordKey('pending'), original, true);
        rememberPending(null);
        setNotice(
          observed.question.answer?.id === original.answerId
            ? 'Your answer was saved.'
            : 'The current saved answer is shown. Your later draft remains here.',
        );
        onChanged();
      }
    } catch (failure) {
      if (alive.current && !signal.aborted && pendingRef.current === original)
        setError(message(failure));
      if (failure instanceof AccessError) return false;
    }
  }
  useAutomaticReconciliation(
    pending ? JSON.stringify([recordKey('pending'), pending.answerId]) : undefined,
    visible && connected && !busy,
    busy,
    reconcileAnswer,
  );
  const editable = canAnswer && editing && !unconfirmed;
  return (
    <section className="ol-agent-question" aria-label="Question from the world agent">
      {question.questions.map((q) => {
        const value = answers.find((a) => a.questionId === q.id);
        const displayed = (question.answer?.answers ?? unconfirmed?.answers)?.find(
          (a) => a.questionId === q.id,
        );
        return (
          <div key={q.id} className="ol-agent-question-item">
            {q.header && <p className="ol-caption">{q.header}</p>}
            <p>{q.text}</p>
            {editable ? (
              <>
                {!!q.options.length && (
                  <p className="ol-caption" id={`${question.digest}-${q.id}-mode`}>
                    {q.multiple ? 'Choose one or more.' : 'Choose one.'}
                    {q.custom && ' Your own answer replaces the listed choices.'}
                  </p>
                )}
                {!!q.options.length &&
                  (q.multiple ? (
                    <CheckboxGroup
                      aria-label={q.text}
                      aria-describedby={`${question.digest}-${q.id}-mode`}
                      value={value?.kind === 'options' ? value.optionIds : []}
                      onChange={(optionIds) =>
                        update({ questionId: q.id, kind: 'options', optionIds })
                      }
                      isDisabled={busy || !connected}
                    >
                      {q.options.map((o) => (
                        <Checkbox key={o.id} value={o.id} className="ol-agent-question-option">
                          <span className="ol-agent-choice-mark" aria-hidden="true" />
                          <span>
                            <b>{o.label}</b>
                            {o.description && <span className="ol-caption">{o.description}</span>}
                          </span>
                        </Checkbox>
                      ))}
                    </CheckboxGroup>
                  ) : (
                    <RadioGroup
                      aria-label={q.text}
                      aria-describedby={`${question.digest}-${q.id}-mode`}
                      value={value?.kind === 'options' ? (value.optionIds[0] ?? '') : ''}
                      onChange={(id) =>
                        update({ questionId: q.id, kind: 'options', optionIds: [id] })
                      }
                      isDisabled={busy || !connected}
                    >
                      {q.options.map((o) => (
                        <Radio
                          key={o.id}
                          value={o.id}
                          className="ol-agent-question-option ol-agent-question-radio"
                        >
                          <span className="ol-agent-choice-mark" aria-hidden="true" />
                          <span>
                            <b>{o.label}</b>
                            {o.description && <span className="ol-caption">{o.description}</span>}
                          </span>
                        </Radio>
                      ))}
                    </RadioGroup>
                  ))}
                {q.custom && (
                  <TextField
                    className="ol-agent-custom-answer"
                    isDisabled={busy || !connected}
                    value={value?.kind === 'text' ? value.text : ''}
                    onChange={(text) => update({ questionId: q.id, kind: 'text', text })}
                  >
                    <Label>{q.options.length ? 'Or write your own answer' : 'Your answer'}</Label>
                    <TextArea maxLength={8000} rows={2} />
                  </TextField>
                )}
              </>
            ) : displayed ? (
              <p className="ol-agent-saved-answer">
                {displayed.kind === 'text'
                  ? displayed.text
                  : displayed.optionIds
                      .map((id) => {
                        const o = q.options.find((v) => v.id === id);
                        return o ? `${o.label}${o.description ? `: ${o.description}` : ''}` : '';
                      })
                      .join('\n')}
              </p>
            ) : (
              <p className="ol-caption">
                {question.state === 'open'
                  ? 'Awaiting your answer.'
                  : 'This question is no longer active.'}
              </p>
            )}
          </div>
        );
      })}
      {editable && (
        <Button
          variant="primary"
          busy={busy}
          disabled={!connected || !complete}
          onPress={() => void send()}
        >
          {canContinue ? 'Send answer and continue' : 'Save answer'}
        </Button>
      )}
      {question.answer && canAnswer && !editing && (
        <Button
          size="sm"
          variant="quiet"
          disabled={busy || !connected}
          onPress={() => {
            try {
              settleConfirmedAnswer();
              setAnswers(answers.length ? answers : question.answer!.answers);
              setEditingAnswerId(question.answer!.id);
              setEditing(true);
              setError('');
            } catch (failure) {
              setError(message(failure));
            }
          }}
        >
          Change my answer
        </Button>
      )}
      {question.answer && canAnswer && !editing && !question.answer.continuationId && (
        <Button busy={busy} disabled={!connected || !canContinue} onPress={() => void resume()}>
          Continue
        </Button>
      )}
      {pending && (
        <div role="status">
          <p>
            {unconfirmed
              ? 'Checking whether your answer was saved. Your choices are retained.'
              : 'The current saved answer is shown. Your later draft remains here.'}
          </p>
          {unconfirmed && (
            <Button disabled={busy || !connected} onPress={() => void send(unconfirmed)}>
              Resend the same answer
            </Button>
          )}
        </div>
      )}
      {reason && (
        <p className="ol-caption" role="status">
          {reason}
        </p>
      )}
      <p className="ol-caption">
        Your answer guides the design. You will review any proposed world change separately.
      </p>
      {error && <p role="alert">{error}</p>}
      {notice && <p role="status">{notice}</p>}
    </section>
  );
}
