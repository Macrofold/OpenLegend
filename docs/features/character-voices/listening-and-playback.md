# Listening and playback

Part of [Character voices](README.md). A person can listen to a conversation while doing something else. Text remains immediate. Neither a slow voice nor a fast reader changes the moment someone spoke.

## Which speech is live

Play fresh intelligible speech for the player controlling the listener, including self. An observer, host, previous controller or history reader gains no playback rights from that role. Use only the active playing view. A second game session cannot buy or play another copy.

On joining, reconnecting, returning from the background, restoring or changing control, keep existing permitted text but skip its audio, including later additions to an utterance already open. Begin with the next new utterance. Redraws and repeated deliveries never repeat words.

The first accepted words fix the audience, attribution and clarity for the whole utterance. Walking away, closing a door or losing the ability to reply afterwards does not change it. A late arrival can hear the next utterance. Current access still governs playback. A world with physical, timed speech supplies a hearing result for each emitted portion.

## Complete and growing lines

[Show each permitted addition](speech-display.md) immediately. Perform a complete line naturally as a whole. For speech arriving in parts, start with the first settled sentence in this listener's words. Include closing punctuation. An abbreviation, decimal point, hidden gap, pause in delivery or ambiguous ending alone cannot establish a sentence boundary. If uncertain, wait for more text or closure.

- Read only newly accepted words, once and in order. Keep the voice and phrasing continuous. Never read an acting instruction, label, interruption notice or repeated prefix.
- Wait through an initial gap for readable words. Hidden text must not influence timing, emphasis or waves.
- Continue in the same turn when more sentences are ready, unless a waiting foreground turn has priority at the next sentence break. Between passages, release the space and clear the waves when sound stops. Later additions take their place when ready.
- On completion or interruption, perform the accepted remainder once, even an unfinished thought. Never complete it. A spoken correction is a separate turn.

**Example.** “Wait” appears and grows into “Wait here. I’ll” and then “Wait here. I’ll check.” The first complete sentence can play before the second one is finished. The second plays once. If the speaker instead stops after “I’ll”, that is where the performance stops. Another copy of the finished text changes nothing. A listener who received only “Wait […] check” never hears “here” or “I’ll”.

## Take turns without losing the room

A turn is ready when this listener receives a settled sentence or the remaining words at closure. Take ready turns in order within their priority, breaking ties by original event order.

- **One foreground voice.** Play each of the player's own lines or lines addressed to them without overlap. Let active turns finish. Once a foreground turn is waiting, start no unrelated incidental lines ahead of it.
- **Make direct speech easy to hear.** When the player hears someone speaking to them, lower all other game sounds together, including music, ambience, effects and interface sounds. Keep the speaker at the chosen voice level. Use the [same smooth fades](../../limits/hearing-and-speech.md#vo-l02--playback-queue-and-freshness) for online and device playback. A room announcement, the player’s own line, an audition or text alone never triggers this.
- **Up to three incidental voices.** Independent conversations can overlap. Skip past a blocked turn only for an independent eligible speaker. Never overlap two lines from the same associated speaker or consult hidden identities.
- **Precedence.** Keep each associated speaker's lines in order and a known answer behind its question, including an answer addressed to the room. Give a necessary earlier turn the later one's priority until it finishes or is skipped. For example, a scout’s aside still precedes her direct reply. Only the reply lowers the other sounds.
- **Text and sound.** Begin each turn with its speech entry visible. A long utterance can play at a different pace from its reading pieces. If a panel covers it mid-line, keep playing. When the entry returns, restore the mark only if that voice is still playing. Never attach it to another line.
- **Backlog.** Keep up to 24 utterances waiting in addition to active ones. Count a growing utterance once. At capacity drop the oldest waiting incidental turn. If all are foreground, only a new foreground turn can replace the oldest. Otherwise omit the incoming audio. Keep the text.
- **Freshness.** Allow ten real seconds from readiness to first sound, including preparation and waiting for placement. While a preceding voice plays, renew this window for the next waiting turn only. Lingering text alone does not renew it. The others continue to age. Never revive a dropped or expired utterance through an append or late result. An idle open utterance that finished its last passage normally gets a new window for the next one.

Restore the mix when speech stops, including gaps, stalls, cancellation or loss of access. Keep it lowered through natural breaths and brief pauses within continuous audio. A new direct line during recovery reverses the fade without multiplying it. Preserve changes to volume and mute throughout. Never adjust system sound or assistive speech.

Keep pitch and pace independent of simulation speed. Mix for comfortable, clear speech without clipping. Use the listener's volume, received projection and partial clarity. Pan only from an allowed event bearing at its original precision. Rotation can present the same bearing relative to the camera. Centre sound for missing or stale direction, including after more than half a metre of listener travel. Never track a hidden source, reveal distance or lose words because the camera zoomed out.

## When a voice fails

**Automatically switch to an installed device voice** for eligible words ElevenLabs cannot perform. Keep the language, permitted voice traits, gaps, direction, volume, mark and controls. Local voices may be less expressive. No prompt, other online service, paid retry or repeated question.

| Situation                                                                                        | Outcome                                                                                                                                                                                                    |
| ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Online use is disabled, unauthorized, unavailable, unfunded or unsupported                       | Use the device directly. Send nothing.                                                                                                                                                                     |
| The online reading fails, is refused, empty or unusable before sound                             | Read the eligible passage locally. Ignore late online results.                                                                                                                                             |
| A start or continuation stalls                                                                   | If two seconds or less remain when the turn can start, use the device immediately. Otherwise switch after two real seconds without playable sound. Exclude deliberate pauses and time awaiting new words.  |
| A take fails mid-line or is heard to add words, read directions or change identity               | Stop it. Resume locally from the first word certainly unplayed. Leave a cut word in text. If unsure, use the next certain passage or leave the remainder in text. Reject defective takes in qualification. |
| No compatible local voice or output, a local failure, or ten real seconds without local progress | End the reading, clear the mark and release the turn. Keep the words readable.                                                                                                                             |
| Speech itself is prohibited, access lost, playback stopped or the line expired                   | No fallback. A device may never bypass a restriction on the speech itself. Keep only authorized text.                                                                                                      |

For example, the Scout says “There was only one when I left.” If ElevenLabs cuts out after “only” and the next word is certain, the device says “one when I left.” The waves disappear during the gap. The complete quotation stays readable.

Switching never extends the start deadline. After sound starts, freshness no longer cuts off that passage. Access, cancellation and stall rules still apply. Stay local for the rest of that utterance, then try online again for new speech when available. Show the actual listening state in voice settings, including device fallback, online use, Off or unavailable. Do not disclose another person's choices or post errors over a speaker.

## Stops, pauses and access

- **Stop playback** discards current and waiting readings, including any later additions to those utterances. The next new utterance plays normally. **Off** does the same and keeps new lines silent until turned back on. Never pick up an utterance begun while muted.
- **Reading pause** holds the text alone. **Game pause** freezes reading and holds new starts while their real-time freshness still runs. Already spoken words may finish playing.
- **Closing Speak, inspecting or opening Events** leaves active playback intact. Ending a private channel that grants access stops its readings.
- **Leaving play** immediately clears sound, waiting turns and late results. This includes backgrounding, suspending the live display, losing output, disconnecting, signing out, switching character or world, restoring or losing control. Re-entry starts fresh.
- **Losing access** to words stops their audio and removes the affected text, including accessible descriptions. Losing only online permission triggers local fallback. Incapacity or death affects playback only if control or access changes. A new character never inherits old speech.

## Maintained records

- **Implementation** — [HE07](../../maintainers/hearing-and-speech.md#he07--optional-speech-media-and-selected-hearing-extensions) and [shared NPC speech](../../maintainers/npc-speech-streaming.md).
- **Limits and constraints** — [Playback and freshness](../../limits/hearing-and-speech.md#vo-l02--playback-queue-and-freshness).
- **Related behavior** — [Speech growth](../../projects/npc-speech-streaming-feature-spec.md), [display](speech-display.md), [casting](casting-and-performance.md), [permission and costs](permission-and-costs.md), [world time](../../simulation-time.md).
