import { AuditionOutput, VoiceRun } from './output';

export interface PreviewLine {
  voice: string;
  language: string;
  text: string;
  direction: string;
  speaker: string;
  partial: boolean;
}
export interface PlaybackStatus {
  source?: string;
  previewPending?: boolean;
  previewIndex?: number;
}
export const volumes = { Off: 0, Quiet: 0.35, Normal: 0.7, Loud: 1 };

/** One creator, one scene, one active line. Stop also withdraws pending
 * autoplay without suggesting an admitted purchase was cancelled or refunded. */
export class AuditionPlayback {
  private output = new AuditionOutput();
  private wave?: HTMLElement;
  private intent?: object;
  private frame?: number;
  private run?: VoiceRun;
  constructor(
    private headers: Record<string, string>,
    private publish: (value: PlaybackStatus) => void,
    private revoke: () => void,
  ) {}
  attach() {
    const detach = this.output.attach();
    const hidden = () => {
      if (document.hidden) this.stop();
    };
    document.addEventListener('visibilitychange', hidden);
    window.addEventListener('blur', this.stop);
    return () => {
      document.removeEventListener('visibilitychange', hidden);
      window.removeEventListener('blur', this.stop);
      this.stop();
      detach();
    };
  }
  setVolume(value: keyof typeof volumes) {
    this.output.volume = volumes[value];
    if (!this.output.volume) this.stop();
  }
  setPreviewWave = (node: HTMLElement | null) => {
    this.wave = node ?? undefined;
  };
  private release() {
    if (this.frame !== undefined) cancelAnimationFrame(this.frame);
    this.frame = undefined;
    this.run?.stop();
    this.run = undefined;
    if (this.wave) this.wave.hidden = true;
    this.intent = undefined;
  }
  stop = () => {
    this.release();
    this.publish({});
  };
  queuePreview(lines: PreviewLine[], quote: string) {
    this.release();
    this.output.unlock();
    const intent = {};
    this.intent = intent;
    this.publish({ previewPending: true });
    return () => {
      if (this.intent === intent) this.preview(lines, quote);
    };
  }
  preview(lines: PreviewLine[], quote?: string, only?: number) {
    this.stop();
    if (!this.output.volume || document.hidden || !document.hasFocus()) return;
    if (quote) this.output.unlock();
    const cast = [...new Set(lines.map((line) => line.speaker))];
    const bytes = { used: 0 };
    let part = only ?? 0;
    let fallback = false;
    let source: string | undefined;
    const update = (now: number) => {
      const line = lines[part];
      if (!line) return;
      if (!this.run) {
        const claim =
          quote && !fallback && this.output.audio?.state === 'running'
            ? { quote, part, headers: this.headers }
            : undefined;
        this.run = new VoiceRun(
          this.output,
          { ...line, bytes, variant: cast.indexOf(line.speaker) },
          claim,
          () => {
            this.stop();
            this.revoke();
          },
        );
        source = undefined;
        this.publish({ previewIndex: part });
      }
      const run = this.run;
      run.poll(now);
      const playing = run.state === 'playing';
      if (this.wave) {
        if (this.wave.hidden === playing) this.wave.hidden = !playing;
        const route = run.claim ? 'stream' : 'device';
        if (playing && this.wave.dataset.route !== route) this.wave.dataset.route = route;
        if (playing && run.claim)
          this.wave.style.setProperty('--voice-power', run.level.toFixed(2));
      }
      if (run.heard && !source) {
        source = run.claim ? 'ElevenLabs' : quote ? 'Device fallback' : 'Device voice';
        this.publish({ previewIndex: part, source });
      }
      if (run.state === 'failed' || run.state === 'finished') {
        // Never repeat words the listener may already have heard. An outage
        // on one line cannot change the next line's source.
        fallback = !!run.claim && run.state === 'failed' && !run.possiblyHeard();
        this.release();
        if (!fallback) {
          if (run.state === 'failed') {
            this.publish({ source: 'Voice unavailable for line ' + (part + 1) });
            return;
          }
          if (only !== undefined || ++part >= lines.length) {
            this.publish({ source });
            return;
          }
        }
      }
      this.frame = requestAnimationFrame(update);
    };
    this.frame = requestAnimationFrame(update);
  }
}
