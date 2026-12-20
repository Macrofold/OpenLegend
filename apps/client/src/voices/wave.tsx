import type { Ref } from 'react';

/** A fixed slot outside the quotation keeps punctuation steady on start and stop. */
export function VoiceWave({ ref }: { ref: Ref<HTMLSpanElement> }) {
  return (
    <span className="ol-voice-slot">
      <span className="ol-voice-wave" role="img" aria-label="Voice playing" hidden ref={ref}>
        <i />
        <i />
        <i />
      </span>
    </span>
  );
}
