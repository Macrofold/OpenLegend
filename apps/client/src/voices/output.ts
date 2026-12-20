import { streamVoice } from '../browser-network';

export interface Claim {
  quote: string;
  part: number;
  headers: Record<string, string>;
}
export interface Reading {
  text: string;
  language: string;
  variant: number;
  direction: string;
  partial: boolean;
  bytes: { used: number };
}
type OutputState = 'waiting' | 'playing' | 'finished' | 'failed';

// Experiment VO-L02 / VO-L11. Device speech has a single queue shared by the
// document. Never hand it a backlog, or trust the browser's remote default.
export class AuditionOutput {
  audio?: AudioContext;
  device?: VoiceRun;
  volume = 0.7;
  private voices: SpeechSynthesisVoice[] = [];
  private refresh = () => {
    this.voices = window.speechSynthesis
      .getVoices()
      .filter((v) => v.localService)
      .sort((a, b) => a.voiceURI.localeCompare(b.voiceURI));
  };
  unlock() {
    if (!this.volume || !window.AudioContext) return;
    try {
      const context = (this.audio ??= new AudioContext());
      if (context.state === 'suspended') void context.resume().catch(() => {});
    } catch {
      /* The device route remains independent of Web Audio. */
    }
  }
  attach() {
    if (window.speechSynthesis) {
      this.refresh();
      window.speechSynthesis.addEventListener('voiceschanged', this.refresh);
    }
    return () => {
      window.speechSynthesis?.removeEventListener('voiceschanged', this.refresh);
      void this.audio?.close().catch(() => {});
      this.audio = undefined;
    };
  }
  voice(reading: Reading) {
    const language = (reading.language || document.documentElement.lang || navigator.language)
      .split('-')[0]
      ?.toLowerCase();
    const candidates = this.voices.filter(
      (v) => v.lang.toLowerCase().split(/[-_]/)[0] === language,
    );
    return candidates[reading.variant % candidates.length];
  }
}

/** Incrementally consumes validated VO-L11 records. The parser owns at most
 * one block regardless of the transport's choice of HTTP chunk boundaries. */
class Records {
  private header = new Uint8Array(5);
  private offset = 0;
  private length = 0;
  private data = new Uint8Array(16 * 1024);
  ended = false;
  push(bytes: Uint8Array, samples: (data: Uint8Array) => void): 'failed' | 'revoked' | undefined {
    let at = 0;
    while (at < bytes.length) {
      if (this.offset < 5) {
        const count = Math.min(5 - this.offset, bytes.length - at);
        this.header.set(bytes.subarray(at, at + count), this.offset);
        this.offset += count;
        at += count;
        if (this.offset < 5) break;
        this.length = new DataView(this.header.buffer).getUint32(1);
        const kind = this.header[0];
        if (kind !== 1) {
          this.offset = 0;
          if (this.length !== 0) return 'failed';
          if (kind === 4) return 'revoked';
          if (kind !== 2 || this.ended) return 'failed';
          this.ended = true;
          continue;
        }
        if (this.ended || !this.length || this.length % 2 || this.length > this.data.length)
          return 'failed';
      }
      const count = Math.min(5 + this.length - this.offset, bytes.length - at);
      this.data.set(bytes.subarray(at, at + count), this.offset - 5);
      this.offset += count;
      at += count;
      if (this.offset === 5 + this.length) {
        samples(this.data.subarray(0, this.length));
        this.offset = 0;
      }
    }
    return undefined;
  }
}

interface Block {
  source: AudioBufferSourceNode;
  start: number;
  end: number;
  level: number;
}

/** One attempt at one permitted part. Only poll() advances the observed
 * playback cursor. The owner releases streams, samples and device speech via stop(). */
export class VoiceRun {
  state: OutputState = 'waiting';
  heard = false;
  level = 0;
  private progress = performance.now();
  private controller = new AbortController();
  private speech?: SpeechSynthesisUtterance;
  private gain?: GainNode;
  private blocks: Block[] = [];
  private lastEnd = 0;
  private cursor = -1;
  private endedAt?: number;
  private readonly factor: number;
  constructor(
    private output: AuditionOutput,
    private reading: Reading,
    readonly claim: Claim | undefined,
    onRevoked: () => void,
  ) {
    this.factor =
      (reading.direction === 'whisper' ? 0.48 : reading.direction === 'shout' ? 1.25 : 1) *
      (reading.partial ? 0.72 : 1);
    if (claim) this.online(claim, onRevoked);
  }
  private device() {
    if (this.output.device) return;
    const voice = this.output.voice(this.reading);
    if (!voice || !window.SpeechSynthesisUtterance || /^\s*<speak[ >]/i.test(this.reading.text)) {
      this.state = 'failed';
      return;
    }
    const speech = new SpeechSynthesisUtterance(this.reading.text);
    this.speech = speech;
    this.output.device = this;
    speech.voice = voice;
    speech.lang = voice.lang;
    speech.pitch =
      (this.reading.variant % 2 ? 0.95 : 1.05) * (this.reading.direction === 'shout' ? 1.04 : 1);
    speech.rate = this.reading.direction === 'whisper' ? 0.95 : 1;
    speech.volume = Math.min(1, this.output.volume * this.factor);
    speech.onstart =
      speech.onboundary =
      speech.onresume =
        () => {
          if (this.controller.signal.aborted) return;
          this.progress = performance.now();
          this.heard = true;
          this.state = 'playing';
        };
    speech.onpause = () => {
      this.state = 'waiting';
    };
    speech.onend = () => {
      this.state = this.heard ? 'finished' : 'failed';
    };
    speech.onerror = () => {
      this.state = 'failed';
    };
    try {
      window.speechSynthesis.speak(speech);
    } catch {
      this.state = 'failed';
    }
  }
  private online(claim: Claim, onRevoked: () => void) {
    const context = this.output.audio;
    if (!context) {
      this.state = 'failed';
      return;
    }
    this.gain = context.createGain();
    this.gain.gain.value = this.factor * this.output.volume;
    this.gain.connect(context.destination);
    const records = new Records();
    const { signal } = this.controller;
    const fail = (state: 'failed' | 'revoked' = 'failed') => {
      if (signal.aborted) return;
      this.heard = this.possiblyHeard();
      // Withdrawal cannot wait for a renderer frame. Invalidate callbacks and
      // disconnect any scheduled samples before the scheduler considers recovery.
      this.stop();
      if (state === 'revoked') onRevoked();
      else this.state = 'failed';
    };
    void streamVoice(claim.headers, { quote: claim.quote, part: claim.part }, signal, {
      headers: ({ status }) => {
        if (status !== 200) fail([401, 403, 409].includes(status) ? 'revoked' : 'failed');
      },
      chunk: (bytes) => {
        if (!signal.aborted) {
          const result = records.push(bytes, (data) => this.schedule(context, data));
          if (result) fail(result);
          if (records.ended) this.endedAt ??= performance.now();
        }
        return { kind: 'continue' };
      },
      // The client closes after consuming its final sample. An earlier
      // disconnect cannot promise access while the device is draining.
      end: () => fail(),
    }).catch(() => fail());
  }
  private schedule(context: AudioContext, data: Uint8Array) {
    this.reading.bytes.used += data.length;
    if (this.reading.bytes.used > 16 * 1024 * 1024 || this.lastEnd - context.currentTime > 0.5)
      throw new Error('Voice buffer full');
    const buffer = context.createBuffer(1, data.length / 2, 24_000);
    const output = buffer.getChannelData(0);
    const samples = new DataView(data.buffer, data.byteOffset, data.byteLength);
    let power = 0;
    for (let i = 0; i < output.length; i++) {
      const sample = samples.getInt16(i * 2, true) / 32768;
      output[i] = sample;
      power += sample * sample;
    }
    const source = context.createBufferSource();
    source.buffer = buffer;
    if (!this.gain) throw new Error('Voice output closed');
    source.connect(this.gain);
    const start = Math.max(context.currentTime, this.lastEnd);
    this.lastEnd = start + buffer.duration;
    this.blocks.push({
      source,
      start,
      end: this.lastEnd,
      level: Math.min(1, 5 * Math.sqrt(power / output.length)),
    });
    source.start(start);
  }
  poll(now: number) {
    if (this.state === 'finished' || this.state === 'failed') return;
    if (this.claim) {
      const context = this.output.audio;
      if (!context || !this.gain) return;
      this.gain.gain.value = this.factor * this.output.volume;
      const cursor =
        context.getOutputTimestamp?.().contextTime ??
        context.currentTime - context.baseLatency - (context.outputLatency || 0);
      while (this.blocks[0] && this.blocks[0].end <= cursor) {
        this.heard = true;
        const completed = this.blocks[0];
        this.blocks.shift();
        completed.source.disconnect();
        // A short block can play entirely between two UI frames. Credit
        // its consumed samples without renewing for the silence since then.
        this.progress = Math.max(this.progress, now - (cursor - completed.end) * 1000);
      }
      const block = this.blocks[0];
      if (block && cursor > block.start && context.state === 'running' && cursor > this.cursor) {
        this.heard = true;
        this.state = 'playing';
        this.progress = now;
        this.level += (block.level - this.level) * 0.35;
      } else if (!block || cursor <= block.start || context.state !== 'running') {
        this.state = 'waiting';
      }
      this.cursor = cursor;
      if (this.endedAt !== undefined && !block) this.state = this.heard ? 'finished' : 'failed';
      else if (now - (this.endedAt ?? this.progress) >= 2000) this.state = 'failed';
    } else {
      if (!this.speech) this.device();
      if (this.speech) this.speech.volume = Math.min(1, this.factor * this.output.volume);
      if (now - this.progress >= 10_000) this.state = 'failed';
    }
  }
  /** Rendering can precede a UI frame. At equality a newly scheduled buffer
   * has not advanced at all, including when the device never starts. */
  possiblyHeard() {
    return (
      this.heard ||
      (!!this.blocks[0] && this.blocks[0].start < (this.output.audio?.currentTime ?? 0))
    );
  }
  stop() {
    if (this.controller.signal.aborted) return;
    this.controller.abort();
    if (this.state === 'playing') this.state = 'waiting';
    if (this.output.device === this) {
      this.output.device = undefined;
      if (this.speech) {
        this.speech.onstart =
          this.speech.onboundary =
          this.speech.onend =
          this.speech.onerror =
          this.speech.onpause =
          this.speech.onresume =
            null;
      }
      if (this.state !== 'finished') window.speechSynthesis.cancel();
    }
    for (const { source } of this.blocks) {
      source.stop();
      source.disconnect();
    }
    this.blocks.length = 0;
    this.gain?.disconnect();
  }
}
