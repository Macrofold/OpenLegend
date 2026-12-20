# Speech above the speaker

Part of [Character voices](README.md). **Speech text is always on.** “Caption” in related documents means the words shown in the scene above the speaker's head, or the same text in a safe position when the speaker cannot be shown. A player never has to enable subtitles, play audio, click a character or open a conversation window to see speech.

## One line in the world

Show accepted text immediately in normal upright lettering. Quote only heard words. For partial speech, mark the quotation as incomplete in the world's wording and show a gap per continuous omission. Without words, show only the permitted description. Keep speaker, delivery and address cues separate. For “Wait here” addressed to you, only “Wait here” is voiced.

### The sound indicator

Place a **small circle with three vertical wave strokes** to the right of the quotation’s final visible line. Show it from the first audible output on this device until playback ends, for ElevenLabs and device voices alike.

- Keep the circle steady through natural breaths. Vary the height of the inner strokes gently with the voice. Clear it on a stall, stop, mute or loss of access. Restore it only when the voice resumes. Never show it for pending audio, a microphone, a screen reader or history.
- Give each playing utterance its own mark. Move it with the text. If temporarily obscured, hide both together. Never attach it to another line or leave it at the speaker's last known position.
- Follow [Gildmoss](../../../apps/client/src/design-system/gildmoss/README.md#icons). Keep the existing Speak glyph. Make the playback mark silver-toned, about one text line high, with strong contrast against light and dark scenes. Reserve space outside punctuation and bidirectional text so words never jump. On narrow layouts wrap the mark just below at the right edge.
- The thin **reading ring** counts down reading time alone. When both are visible, put the ring below the words clear of the waves. Omit it when no reading interval is running.
- With reduced motion, use three static strokes of unequal height. Scale with text. Avoid flashing, glow and colour-only meaning. Expose “Voice playing” on the speech entry without announcing every pulse or repeating the words. The mark has no click, hover or focus action.

## Where the words go

Use the first applicable placement. Reconsider on camera or speaker movement, occlusion, zoom, text growth, window resize or changes in what the player may see. Keep lettering upright and screen-sized.

1. **Overhead.** Centre the text just above the visible, associated head, including the player's own character when visible. Use the world's equivalent visible speaking point for an unusual body. A name is unnecessary. Keep faces and essential interaction targets legible. Adjust upward or sideways to avoid collisions without making the wrong speaker appear responsible.
2. **Directional.** If a head is off screen or cannot fit, use an on-screen reading position with an arrow toward the permitted source when its location is known. Otherwise use only a reliable received direction, clearly marked approximate. A coarse bearing has eight horizontal sectors. Discard the old arrow after the listener moves more than half a metre from the hearing position. Do not invent a direction for an ambiguous, primarily vertical or stale sound. Indicate above or below only when known.
3. **Neutral.** Use a readable position clear of controls when neither an overhead position nor a permitted direction is available. A name can remain known without a location. Never point at a guessed body or attach to a memory, reflection, hidden character or the nearest visible person. A first-person view without a visible head still shows the player's words.
4. **Deferred.** If no safe space remains even after trying the available placements, retain the entry for the next available space. Apply the bounds below. An audio indicator can only appear with its text. Never reveal a protected position to solve a layout problem.

If a speaker disappears mid-line, move the **same** text and current indicator to the next permitted placement. If a known associated speaker becomes visible again, a still-current line can return overhead. Seeing a stranger later cannot retroactively associate an earlier unknown voice. Loss of access to a fact removes it immediately from sight, sound and accessible text. Disabling ElevenLabs alone leaves the words and local playback available.

## Reading time and busy scenes

**Journal → Events** holds the entire permitted account from first acceptance, growing in place. Keep the live speech entry and reading position as text arrives. Follow the [shared caption limits](../../limits/hearing-and-speech.md#hr04--caption-density-and-lifetime) for the exact reading calculation, overflow and missed-speech counts.

- **Space.** Up to eight active entries and 24 waiting. Allow three total per associated speaker with only one active, in spoken order. Never group by hidden identities. Among eligible waiting entries, prefer self and directly addressed lines, then original order. Fill available positions before applying overflow, even when many lines arrive together. Preserve active readings. At capacity discard the oldest waiting incidental entry that frees the required space. Only a priority line may otherwise replace the oldest eligible waiting entry. If nothing can give way, omit the new live entry.
- **Reading.** Keep up to 480 graphemes together, preferring word boundaries. A 220-character reply normally appears in full. If a new page or a growing reply no longer fits anywhere, try a shorter page before deferring it. Keep at least the words already being read. Preserve spelling, gaps and continuation cues. Allow four to thirty seconds per page before the reader's multiplier. Freeze time while hidden or paused. For additions, time only unread text without repeating the same piece's initial allowance. An open line holds without a countdown between additions.
- **Playback.** The waves identify the whole utterance. Never advance or reset reading time to follow individual words. If reading finishes first, hold the last piece without a countdown until its fresh pending or playing voice finishes, is stopped or expires. If this hold alone blocks a ready foreground turn, a fully read line awaiting sound can lend its position. Keep its place in the voice queue and its deadline. Show it again before it starts if still eligible. Never count an already read line as missed. If sound ends first, remove only the waves.
- **Missed speech.** Discard waiting or continuously obscured entries after 60 unpaused presentation seconds. For missed utterances from others, show the persistent notice linking to Events filtered to speech. Opening Events or dismissing clears it without replay. A failed voice or a text append never counts as another missed line.

No camera jump, lost draft, focus change or interruption of movement accompanies speech.

## Listening controls

In **Settings & help → Appearance & reading → Character voices** offer [online choices](permission-and-costs.md#who-can-enable-what) and **Voice volume** with **Off**, **Quiet**, **Normal** (default) and **Loud**. Remember volume on the device. Changes apply immediately, independently of music, effects, screen readers and the character's speaking volume. Keep **Stop playback** accessible from live speech controls. Both controls work by keyboard during overlap. See [stops and pauses](listening-and-playback.md#stops-pauses-and-access).

Players can adjust reading speed, pause reading, temporarily suspend the display or silence character audio. Speech text has no persistent Off setting. Announce permitted words, gaps and cues once in readable passages to screen readers. Opening history preserves position and never starts a second reading.

## Maintained records

- **Implementation** — [HE05 and HE07](../../maintainers/hearing-and-speech.md), including live layout, icon production and accessible listening.
- **Limits and constraints** — [HR04 and HR05](../../limits/hearing-and-speech.md#hr04--caption-density-and-lifetime).
- **Related behavior** — [Listening and playback](listening-and-playback.md), [Unreal perception](../unreal-player/play-and-perception.md), [speech and Events](../../ui-ux/chat-and-invention.md), [interface production](../../production-workflows/scenes-and-interfaces.md#art-directed-working-interfaces).
