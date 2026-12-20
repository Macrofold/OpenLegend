import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from 'react';
import { AccessError, SignInRequiredError, logOut } from '../api';
import { Button } from '../design-system/components';
import { JadeGlass } from '../design-system/jade-glass';
import { LoadingIndicator } from '../design-system/loading';
import { onToolLogout } from '../tool-session';
import { auditionAccess, postVoice, type AuditionAccess, type Choice } from '../voices/access';
import { AuditionPlayback, volumes, type PlaybackStatus, type PreviewLine } from '../voices/turns';
import { VoiceWave } from '../voices/wave';
import './voice-audition.css';

interface Quote {
  quote: string;
  maximumMicroUsd: number;
  remainingMicroUsd: number;
  units: number;
}
const intentions = ['relief', 'anger', 'fear', 'suspicion'];
const directions = ['normal', 'whisper', 'shout', ...intentions];
const dollars = (micro: number) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    maximumFractionDigits: 6,
  }).format(micro / 1_000_000);
function script(choices: Choice[], preset: 'river' | 'intentions' | 'blank'): PreviewLine[] {
  const first = choices[0];
  const second = choices.find((v) => v.id !== first?.id && v.language === first?.language);
  const line = (speaker: string, text: string, direction = 'normal'): PreviewLine => {
    const choice = speaker === 'Scout' ? (second ?? first) : first;
    return {
      speaker,
      text,
      direction,
      voice: choice?.id ?? '',
      language: choice?.language ?? 'en',
      partial: false,
    };
  };
  if (preset === 'blank') return [line('', '')];
  if (preset === 'intentions')
    return intentions.map((direction) => line('Traveler', 'Where have you been?', direction));
  return [
    line('Traveler', 'How far is it to camp?'),
    line('Scout', 'See that lantern across the river?'),
    line('Traveler', 'I see three.', 'whisper'),
    line('Scout', 'There was only one when I left.', 'whisper'),
    line('Scout', 'Get down!', 'shout'),
  ];
}
export function VoiceAudition() {
  const [access, setAccess] = useState<AuditionAccess>();
  const [error, setError] = useState('');
  const [signedOut, setSignedOut] = useState(false);
  const active = useRef<AbortController | undefined>(undefined);
  const current = useRef<AuditionAccess | undefined>(undefined);

  const withdraw = useCallback(() => {
    current.current = undefined;
    setAccess(undefined);
  }, []);
  const revoke = useCallback(
    (reason?: AccessError) => {
      active.current?.abort();
      withdraw();
      setSignedOut(reason instanceof SignInRequiredError);
      setError(reason?.message ?? 'Voice audition access changed. Checking access again.');
    },
    [withdraw],
  );

  useEffect(() => {
    async function refresh() {
      if (document.hidden || active.current) return;
      const controller = new AbortController();
      active.current = controller;
      try {
        const next = await auditionAccess(controller.signal, current.current);
        controller.signal.throwIfAborted();
        current.current = next;
        setAccess(next);
        setSignedOut(false);
        setError('');
      } catch (failure) {
        if (controller.signal.aborted) return;
        if (failure instanceof AccessError) revoke(failure);
        else setError('Voice auditions could not connect. Reconnecting…');
      } finally {
        if (active.current === controller) active.current = undefined;
      }
    }
    void refresh();
    const interval = setInterval(refresh, 5000);
    document.addEventListener('visibilitychange', refresh);
    const unsubscribe = onToolLogout(() => revoke(new SignInRequiredError('Sign in to continue.')));
    return () => {
      active.current?.abort();
      clearInterval(interval);
      document.removeEventListener('visibilitychange', refresh);
      unsubscribe();
    };
  }, [revoke]);

  return (
    <div className="ol-root ol-operations ol-voice-audition" data-theme="gildmoss">
      <header className="ol-operations-head">
        <h1 className="ol-heading">Voice auditions</h1>
        <nav className="ol-operations-links" aria-label="Open Legend tools">
          <a href="/">Open Legend</a>
          <a href="/?view=operations">World operations</a>
          {access?.signedIn && (
            <Button
              variant="quiet"
              onPress={() =>
                void logOut().catch(() => setError('Sign-out could not be confirmed.'))
              }
            >
              Log out
            </Button>
          )}
        </nav>
      </header>
      <main className="ol-operations-workspace">
        {error && <p role="alert">{error}</p>}
        {access ? (
          <AuditionSession key={access.scope} access={access} connected={!error} revoke={revoke} />
        ) : signedOut ? (
          <a href="/auth/login?returnTo=%2F%3Fview%3Dvoice-audition">Sign in</a>
        ) : (
          !error && <LoadingIndicator active label="Checking voice audition access" />
        )}
      </main>
    </div>
  );
}

function AuditionSession({
  access,
  connected,
  revoke,
}: {
  access: AuditionAccess;
  connected: boolean;
  revoke(reason?: AccessError): void;
}) {
  const { catalogue } = access;
  const [status, setStatus] = useState<PlaybackStatus>({});
  const [voices] = useState(() => new AuditionPlayback(access.headers, setStatus, revoke));
  const [volume, setVolume] = useState<keyof typeof volumes>('Normal');
  const muted = volume === 'Off' || !connected;
  useLayoutEffect(() => voices.attach(), [voices]);
  useLayoutEffect(() => voices.setVolume(connected ? volume : 'Off'), [voices, connected, volume]);
  const [model, setModel] = useState(catalogue.voices[0]?.model ?? '');
  const languageList = useId();
  // A voice can have different labels and deliveries for each model and
  // language. Keep the selection on a model change, even if it needs repair.
  const { models, choices, byLanguage } = useMemo(() => {
    const models = [...new Set(catalogue.voices.map((v) => v.model))];
    const choices = catalogue.voices.filter((v) => v.model === model);
    const byLanguage = new Map<string, Map<string, Choice>>();
    for (const choice of choices) {
      const cast = byLanguage.get(choice.language) ?? new Map<string, Choice>();
      cast.set(choice.id, choice);
      byLanguage.set(choice.language, cast);
    }
    return { models, choices, byLanguage };
  }, [catalogue, model]);
  const [lines, setLines] = useState(() => script(choices, 'river'));
  const [index, select] = useState(0);
  const [quote, setQuote] = useState<Quote>();
  const [purchased, setPurchased] = useState(false);
  const [busy, setBusy] = useState<'quote' | 'purchase' | 'review'>();
  const [message, setMessage] = useState('');
  const [drafts, setDrafts] = useState<Record<number, string>>({});
  const notes = drafts[index] ?? '';
  const [blind, setBlind] = useState(false);
  const pending = useRef<AbortController | undefined>(undefined);
  const current = useRef<string | undefined>(undefined);
  const expires = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const line = lines[index];
  const playing = status.previewIndex !== undefined ? lines[status.previewIndex] : undefined;
  const ready = lines.every(
    (item) => item.speaker.trim() && item.text.trim() && item.language.trim(),
  );
  const cast = line && byLanguage.get(line.language);
  const choiceFor = (item: PreviewLine) => byLanguage.get(item.language)?.get(item.voice);
  const unsupported = lines.findIndex(
    (item) => !choiceFor(item)?.directions.includes(item.direction),
  );

  function close() {
    pending.current?.abort();
    pending.current = undefined;
    clearTimeout(expires.current);
    voices.stop();
    const id = current.current;
    current.current = undefined;
    // Close is best effort. A missed request cannot extend the host's expiry.
    if (id) void postVoice(access, 'close', { quote: id }).catch(() => {});
  }
  useLayoutEffect(() => close, [voices]);
  const priorCatalogue = useRef(catalogue);
  useLayoutEffect(() => {
    if (priorCatalogue.current === catalogue) return;
    priorCatalogue.current = catalogue;
    // The creator still owns their words. Only the cast and take lost approval.
    reset();
    setModel(catalogue.voices[0]?.model ?? '');
    setLines((draft) => draft.map((item) => ({ ...item, voice: '' })));
    if (busy === 'purchase')
      setMessage(
        'Access changed before confirmation. Check the shared budget before buying again.',
      );
  }, [catalogue]);
  if (!line) throw new Error('No selected audition line.');
  function reset() {
    close();
    setQuote(undefined);
    setPurchased(false);
    setBusy(undefined);
    setMessage('');
    setDrafts({});
  }
  function replace(next: PreviewLine[], selected = 0) {
    reset();
    setLines(next);
    select(selected);
  }
  const edit = (change: Partial<PreviewLine>) => {
    // Recast all appearances of a role together, including the four intentions.
    replace(
      lines.map((item, i) =>
        i === index || (change.voice && item.speaker === line.speaker)
          ? { ...item, ...change }
          : item,
      ),
      index,
    );
  };
  async function request(action: 'quote' | 'purchase' | 'review', approved?: boolean) {
    if (pending.current || !connected) return;
    const controller = new AbortController();
    pending.current = controller;
    const { signal } = controller;
    setBusy(action);
    setMessage('');
    try {
      if (action === 'quote') {
        // The server expires the price and its recording together. Count the
        // request time conservatively, and never restart this window on purchase.
        const requestedAt = performance.now();
        const result = await postVoice<Quote>(
          access,
          'quote',
          {
            model,
            lines: lines.map(({ voice, text, language, direction }) => ({
              voice,
              text,
              language,
              direction,
            })),
          },
          signal,
        );
        if (signal.aborted) return;
        // A partial response cannot authorize a blind or mispriced purchase.
        if (
          result &&
          (typeof result.quote !== 'string' ||
            !result.quote ||
            ![result.units, result.maximumMicroUsd, result.remainingMicroUsd].every(
              (value) => Number.isSafeInteger(value) && value >= 0,
            ))
        )
          throw new Error('Incomplete voice price.');
        current.current = result?.quote;
        setQuote(result);
        if (result) {
          expires.current = setTimeout(
            () => {
              const unconfirmed = !!pending.current;
              reset();
              setMessage(
                unconfirmed
                  ? 'This audition expired before confirmation. Check the shared budget before buying again.'
                  : 'This audition has expired. Get a new price to continue.',
              );
            },
            600_000 - (performance.now() - requestedAt),
          );
        } else {
          setMessage(
            'A priced take is unavailable for these choices. You can rehearse on this device.',
          );
        }
      } else if (action === 'purchase' && quote) {
        const start = voices.queuePreview(lines, quote.quote);
        const result = await postVoice<{ ok: true }>(
          access,
          'purchase',
          { quote: quote.quote },
          signal,
        );
        if (signal.aborted) return;
        if (result?.ok === true) {
          setPurchased(true);
          start();
          setMessage('Take ready. Replay uses the same recording.');
        } else {
          reset();
          setMessage(
            'No take is available. Check the shared budget before requesting a new price.',
          );
        }
      } else if (quote) {
        const result = await postVoice<{ ok: true }>(
          access,
          'review',
          {
            quote: quote.quote,
            part: index,
            approved,
            notes,
          },
          signal,
        );
        if (!signal.aborted)
          setMessage(
            result?.ok === true
              ? 'Decision recorded. Live casting is unchanged.'
              : 'Decision unavailable.',
          );
      }
    } catch (error) {
      if (signal.aborted) return;
      if (error instanceof AccessError) {
        revoke(error);
        return;
      }
      if (action === 'purchase') reset();
      setMessage(
        action === 'purchase'
          ? 'Purchase unconfirmed. Check the shared budget before buying again.'
          : 'This request could not be confirmed. Check your access.',
      );
    } finally {
      if (pending.current === controller) {
        pending.current = undefined;
        setBusy(undefined);
      }
    }
  }

  return (
    <>
      <p>{catalogue.notice}</p>
      <div className="ol-operations-grid">
        <section className="ol-card ol-operations-card ol-operations-form">
          <JadeGlass identity="voice-audition:script" />
          <h2 className="ol-heading">Script and playback</h2>
          <p className="ol-caption">
            Use approved audition material. Include only the words the selected listener hears.
            Changing the script or performance ends the take. Ending a take clears unsaved notes.
            Device rehearsals use no online credit.
          </p>
          <div className="ol-operations-row">
            <Button disabled={!!busy} onPress={() => replace(script(choices, 'river'))}>
              Lanterns on the River
            </Button>
            <Button disabled={!!busy} onPress={() => replace(script(choices, 'intentions'))}>
              Four intentions
            </Button>
            <Button disabled={!!busy} onPress={() => replace(script(choices, 'blank'))}>
              New script
            </Button>
          </div>
          <label>
            <input
              type="checkbox"
              checked={blind}
              disabled={!!busy}
              onChange={(e) => setBlind(e.target.checked)}
            />{' '}
            Hide cast for listening
          </label>
          <ol>
            {lines.map((item, i) => (
              <li key={i} aria-current={i === index || undefined}>
                {!blind && (
                  <strong>
                    {item.speaker} · {item.direction}{' '}
                  </strong>
                )}
                <bdi>{item.text}</bdi>
              </li>
            ))}
          </ol>
          <div className="ol-voice-fields">
            <label>
              Selected line
              <select
                disabled={!!busy}
                value={index}
                onChange={(e) => {
                  select(Number(e.target.value));
                  setMessage('');
                }}
              >
                {lines.map((item, i) => (
                  <option key={i} value={i}>
                    {i + 1} {blind ? '' : item.speaker}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Voice volume
              <select
                value={volume}
                onChange={(e) => {
                  const value = Object.keys(volumes).find(
                    (key): key is keyof typeof volumes => key === e.target.value,
                  );
                  if (value) setVolume(value);
                }}
              >
                {Object.keys(volumes).map((label) => (
                  <option key={label}>{label}</option>
                ))}
              </select>
            </label>
          </div>
          <p role="status">
            {status.source}
            {playing && (
              <>
                {status.source && ' · '}
                <bdi>{playing.text}</bdi>
              </>
            )}{' '}
            <VoiceWave ref={voices.setPreviewWave} />
          </p>
          <div className="ol-operations-row">
            <Button disabled={!ready || muted} onPress={() => voices.preview(lines)}>
              Rehearse on device
            </Button>
            <Button
              disabled={!ready || muted}
              onPress={() => voices.preview(lines, undefined, index)}
            >
              Rehearse line
            </Button>
            <Button disabled={!playing && !status.previewPending} onPress={voices.stop}>
              Stop audition
            </Button>
          </div>
          {!ready && <p>Enter the speaker, words and language for each line.</p>}
          {volume === 'Off' && <p>Turn up the voice volume to listen or buy a take.</p>}
          {busy === 'purchase' && <p>Stopping playback does not cancel the purchase.</p>}
          {!quote &&
            !blind &&
            ready &&
            model &&
            (unsupported < 0 ? (
              <Button
                variant="primary"
                disabled={!connected}
                busy={busy === 'quote'}
                onPress={() => void request('quote')}
              >
                Get scene price
              </Button>
            ) : (
              <p role="status">
                Check the voice, language and delivery on line {unsupported + 1}. That combination
                is unavailable for online auditions with this model. You can still rehearse on this
                device.
              </p>
            ))}
          {quote && !purchased && !blind && (
            <>
              <p>
                {model} · {quote.units} units · At most {dollars(quote.maximumMicroUsd)}.{' '}
                {dollars(quote.remainingMicroUsd)} available. ElevenLabs can charge for lines
                already sent, even if you stop.
              </p>
              <ul>
                {lines.map((item, i) => (
                  <li key={i}>
                    {item.speaker} · {choiceFor(item)?.label} · {item.language} · {item.direction} ·{' '}
                    {item.partial ? 'Partial' : 'Clear'} · <bdi>{item.text}</bdi>
                  </li>
                ))}
              </ul>
              <Button
                variant="primary"
                busy={busy === 'purchase'}
                disabled={muted || quote.remainingMicroUsd < quote.maximumMicroUsd}
                onPress={() => void request('purchase')}
              >
                Buy one ElevenLabs take
              </Button>
            </>
          )}
          {purchased && quote && (
            <>
              <div className="ol-operations-row">
                <Button disabled={muted} onPress={() => voices.preview(lines, quote.quote)}>
                  Play take
                </Button>
                <Button disabled={muted} onPress={() => voices.preview(lines, quote.quote, index)}>
                  Play selected line
                </Button>
              </div>
              <label>
                Intended use, rights, acting and pronunciation for line {index + 1}
                <textarea
                  value={notes}
                  disabled={!!busy}
                  onChange={(e) => {
                    setMessage('');
                    setDrafts({ ...drafts, [index]: e.target.value });
                  }}
                />
              </label>
              <div className="ol-operations-row">
                <Button
                  disabled={!connected || !!busy || !notes.trim()}
                  onPress={() => void request('review', true)}
                >
                  Approve line
                </Button>
                <Button
                  disabled={!connected || !!busy || !notes.trim()}
                  onPress={() => void request('review', false)}
                >
                  Reject line
                </Button>
              </div>
            </>
          )}
          {quote && (
            <Button
              variant="quiet"
              disabled={busy === 'review'}
              onPress={() => {
                reset();
                if (busy === 'purchase')
                  setMessage(
                    'Take ended before confirmation. Check the shared budget before buying again.',
                  );
              }}
            >
              {purchased || busy === 'purchase' ? 'End take' : 'Discard price'}
            </Button>
          )}
          {message && <p role="status">{message}</p>}
        </section>
        {!blind && (
          <section className="ol-card ol-operations-card ol-operations-form">
            <JadeGlass identity="voice-audition:performance" />
            <h2 className="ol-heading">Performance</h2>
            <fieldset disabled={!!busy}>
              <legend>Line {index + 1}</legend>
              <label>
                Speaker
                <input value={line.speaker} onChange={(e) => edit({ speaker: e.target.value })} />
              </label>
              <label>
                Words heard
                <textarea value={line.text} onChange={(e) => edit({ text: e.target.value })} />
              </label>
              <div className="ol-voice-fields">
                <label>
                  Delivery
                  <select
                    value={line.direction}
                    onChange={(e) => edit({ direction: e.target.value })}
                  >
                    {directions.map((value) => (
                      <option key={value}>{value}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Listener hears
                  <select
                    value={line.partial ? 'part' : 'all'}
                    onChange={(e) => edit({ partial: e.target.value === 'part' })}
                  >
                    <option value="all">Clear speech</option>
                    <option value="part">Only these words, less clearly</option>
                  </select>
                </label>
              </div>
              {!!models.length && (
                <label>
                  ElevenLabs model for this scene
                  <select
                    value={model}
                    onChange={(e) => {
                      reset();
                      setModel(e.target.value);
                    }}
                  >
                    {models.map((id) => (
                      <option key={id}>{id}</option>
                    ))}
                  </select>
                </label>
              )}
              <label>
                Language code
                <input
                  list={languageList}
                  value={line.language}
                  onChange={(e) => edit({ language: e.target.value })}
                />
              </label>
              <datalist id={languageList}>
                {[...byLanguage.keys()].map((language) => (
                  <option key={language} value={language} />
                ))}
              </datalist>
              {!!choices.length && (
                <label>
                  Voice for this speaker
                  <select
                    disabled={!cast}
                    value={cast?.has(line.voice) ? line.voice : ''}
                    onChange={(e) => edit({ voice: e.target.value })}
                  >
                    {!cast?.has(line.voice) && (
                      <option disabled value="">
                        {cast ? 'Choose a voice' : 'No voice for this language'}
                      </option>
                    )}
                    {cast &&
                      [...cast.values()].map((choice) => (
                        <option key={choice.id} value={choice.id}>
                          {choice.label}
                        </option>
                      ))}
                  </select>
                </label>
              )}
              <div className="ol-operations-row">
                <Button
                  disabled={lines.length >= 16}
                  onPress={() => replace([...lines, { ...line, text: '' }], lines.length)}
                >
                  Add line
                </Button>
                <Button
                  disabled={lines.length <= 1}
                  onPress={() => replace(lines.filter((_, i) => i !== index))}
                >
                  Remove line
                </Button>
              </div>
            </fieldset>
          </section>
        )}
      </div>
    </>
  );
}
