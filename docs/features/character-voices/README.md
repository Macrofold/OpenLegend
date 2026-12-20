# Character voices throughout the audible world

| Status      | Current progress                                                                                                                            | Last updated |
| ----------- | ------------------------------------------------------------------------------------------------------------------------------------------- | ------------ |
| In progress | Private local games can voice NPC and player lines through ElevenLabs with device fallback. Shared play and cast qualification remain open. | 2026-12-17   |

You ask about a light on the far bank while walking. Your own question appears above your head and you hear your character ask it. A scout answers in a familiar voice. When she lowers it to a whisper you hear her breath catch. Across the path two people carry on their own conversation. You can keep moving, listen, read the words above each speaker, or look back in **Journal → Events**. Turn voices off and the words still appear in the same places.

This specification owns automatic character speech within [voice and calls](../../projects/voice-and-calls-feature-spec.md). See [HE07](../../maintainers/hearing-and-speech.md#he07--optional-speech-media-and-selected-hearing-extensions) for delivery and listening evidence.

## Reading guide

| Question                                                                           | Owner                                                   |
| ---------------------------------------------------------------------------------- | ------------------------------------------------------- |
| Who speaks, and what should they sound like across scenes, moods and worlds?       | [Casting and performance](casting-and-performance.md)   |
| Where do the words and sound waves appear, and what can I control?                 | [Speech above the speaker](speech-display.md)           |
| Which words play, in what order, and what if a voice is late or fails?             | [Listening and playback](listening-and-playback.md)     |
| Who may send words to ElevenLabs, pay for them, hear them and keep them?           | [Permission and costs](permission-and-costs.md)         |
| How do we hear a preview, judge acting and tell whether the feature works in play? | [Auditions and acceptance](auditions-and-acceptance.md) |

## The promise

Voice every intelligible line the player hears, including their own, a stranger's first words and conversations between NPCs. **ElevenLabs performs the actual words** chosen by the player, character or author. Characters can say things nobody anticipated or recorded. Playback is automatic. Even a newly created character with no individually assigned voice can speak.

| Situation                                                                                   | What the player gets                                                                                                                                                                                                            |
| ------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Someone speaks, addresses a person or speaks during another action                          | Show the accepted words immediately above the associated visible speaker or in a safe alternative position. Keep one entry in Events as the line grows. Include a topic introduction if spoken. Leave the address label silent. |
| Audio is available                                                                          | Play each permitted passage once. Show a small circle with sound waves to the right of its text while it plays. Voices start at Normal.                                                                                         |
| ElevenLabs is unavailable or fails                                                          | Automatically use an eligible device voice. The words remain visible even with all sound off or unavailable.                                                                                                                    |
| An aside, warning or retelling reaches only some listeners                                  | Each gets their own words, gaps, delivery, language, identity and direction. A recognized speaker can be unnamed. Detection without words gets a description without a reading. A fresh retelling is a new turn.                |
| Only NPCs hear the exchange                                                                 | They perceive and respond as usual. No player audio is purchased.                                                                                                                                                               |
| A thought, gesture, draft, prediction, written message, action description or history entry | No automatic voice. Reading a note aloud in the world creates a new spoken event.                                                                                                                                               |

Each world determines what counts as speech and who hears it. Listening never changes world time, safety, action availability, knowledge, promises or reactions. It grants no private channel, reply, translation or extra hearing. Dictation, raw voice, private calls, deliberate history readings, speaking animation and physical speech duration have separate scope.

## Decisions and outstanding work

| Question                                       | Status                                        | Requirement                                                                                                                                                                                    |
| ---------------------------------------------- | --------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Which cast and model?                          | ElevenLabs selected. Audition open, HE07.7    | Compare Eleven v4 Turbo for live play with Eleven v4 for acting quality. Approve voices, languages and pronunciations by listening and rights review. No automatic upgrade or double purchase. |
| What does Starter cover?                       | Service qualification open, HE07.8            | Verify actual access, rates, data use and retention before sending material. Stay local for unverified uses.                                                                                   |
| What workload can we support safely?           | Designed, measurement open, HE07.6 and HE07.8 | Qualify access, spending, recovery, erasure and delivery limits. Keep text and local speech beyond qualified online capacity.                                                                  |
| Can players follow and enjoy the conversation? | In-game and participant checks open, HE07.9   | Check acting, timing, legibility and the indicator in play before wider release.                                                                                                               |

## Maintained records

- **Implementation and qualification** — [HE07](../../maintainers/hearing-and-speech.md#he07--optional-speech-media-and-selected-hearing-extensions). See [Hearing and speech](../../hearing-and-speech.md#live-desktop-voices) for delivered playback.
- **Limits and constraints** — [Caption and voice limits](../../limits/hearing-and-speech.md#hr04--caption-density-and-lifetime), [AI spending](../../limits/ai-execution.md#local-game-session-allowance).
- **Connected behavior** — [Speaking and being overheard](../../projects/speech-and-social-perception-feature-spec.md), [shared NPC speech](../../projects/npc-speech-streaming-feature-spec.md), [attention and scenes](../../projects/attention-and-scenes-feature-spec.md), [noticing and remembering](../noticing-and-remembering/README.md), [plans and intentions](../goals-and-intentions/README.md), [Unreal play and perception](../unreal-player/play-and-perception.md), [bundled world](../../worlds/base/voice-and-calls.md).
- **Related designs and evidence** — [Character voices](../../projects/character-voices-tech-design.md), [perception](../../projects/perspective-perception-tech-design.md), [growing speech](../../projects/npc-speech-streaming-tech-design.md), [voice comparison and cost research](../../research/audio/archive/2026/2026-12-16-character-voices.md), [audio production](../../production-workflows/audio-and-feedback.md).
