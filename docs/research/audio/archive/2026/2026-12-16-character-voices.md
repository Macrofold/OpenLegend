# Character voices, the device demonstration and ElevenLabs costs

December 16, 2026. This is a dated comparison for [Character voices](../../../../features/character-voices/README.md). The product decision is to use ElevenLabs for expressive performances and retain automatic device speech for failures. The remaining question is which approved cast and model meet the acting standard at conversational speed and sustainable cost.

## What was heard

The original [Lanterns on the River](../../../../features/character-voices/auditions-and-acceptance.md#lanterns-on-the-river) demonstration was a scripted, approximately 8.88-second Mac speech sample, provided as a WAV and an interactive scene with individual line playback. It used the local Apple voices Catherine for the Traveler and Arthur for the Scout. The Traveler used choice 2 with pitch 0.95 and rate 0.96. The Scout used choice 3 at ordinary pitch and rate. These were audition settings, with delivery adjustments for the whispers and shout. The demo did not include live NPC generation or ElevenLabs audio.

[Desktop speech](../../../../hearing-and-speech.md#live-desktop-voices) turns fresh text into sound using an installed English voice on Mac or Windows. The operating system supplies the synthesizer. The game did not select a particular neural acting model. Its exact technology can vary by installed voice. The [bundled world's rough vocal distinctions](../../../../worlds/base/voice-and-calls.md#ordinary-words-before-richer-acoustics) and [playback adjustments](../../../../limits/hearing-and-speech.md#vo-l02--playback-queue-and-freshness) made different speakers and volumes possible without an external per-line fee. Pitch, speed and gain alone cannot direct a convincingly frightened or relieved performance. [HE07](../../../../maintainers/hearing-and-speech.md#he07--optional-speech-media-and-selected-hearing-extensions) separates software checks from listening evidence.

## Why audition two models

ElevenLabs offers AI speech generated for new dialogue, including controllable performance cues. A selected voice answers “who is speaking?” and a text-to-speech model performs the new line. Generation can vary between takes. [ElevenLabs' model comparison](https://elevenlabs.io/docs/overview/models/) positions Eleven v4 Turbo for responsive speech and Eleven v4 for expression. The advertised roughly 100 ms median for Turbo does not measure a player's wait from speaking to hearing a reply. Dialogue generation, acceptance, transport, turn order and actual sound output all matter.

[ElevenLabs' guidance on performance cues](https://elevenlabs.io/docs/help-center/product/core-capabilities/text-to-speech/how-do-audio-tags-work-with-eleven-v3-and-v4) supports trying varied delivery. It cannot guarantee that the direction works for a particular voice or never gets spoken literally. Compare the same words, speaker and volume, including emotional changes and a genuine whisper and shout. See [the audition and participant criteria](../../../../features/character-voices/auditions-and-acceptance.md).

## Starter and public prices

Starter was selected for initial exploration. This comparison uses public pages accessed December 16. No signed-in balance, entitlement, credit conversion, account setting or invoice was verified. A subscription is a recurring cost even if no game lines play.

| Public monthly plan | Standard price in USD | API table if entirely v4 Turbo | API table if entirely v4 | Creative plan credits |
| ------------------- | --------------------: | -----------------------------: | -----------------------: | --------------------: |
| Free                |                    $0 |              20,000 characters |        10,000 characters |                10,000 |
| Starter             |                    $6 |             150,000 characters |        75,000 characters |                30,000 |
| Creator             |                   $22 |             550,000 characters |       275,000 characters |               121,000 |

[ElevenCreative](https://elevenlabs.io/pricing) describes a shared credit balance across products. The [ElevenAPI table](https://elevenlabs.io/pricing/api) converts usage at plan-specific rates. **These columns are alternatives.** Using credits elsewhere leaves fewer for game speech. Free restricts Voice Library use through the API. Eligible introductory offers include $1 for Starter and $11 for Creator in the first month.

Check the account's model access, usage, remaining balance, voice terms, concurrency and overage settings before live use. No plan upgrade follows from these examples.

## Worked examples

The [published API list prices](https://elevenlabs.io/pricing/api) used here are **$0.04 per 1,000 characters for Eleven v4 Turbo** and **$0.08 for Eleven v4**. Multiply billable characters by the applicable rate and divide by 1,000. At an illustrative 1,000 characters per minute of continuous speech, ten generated minutes cost $0.40 or $0.80 and sixty cost $2.40 or $4.80. Actual pacing and billable characters vary.

- The five sample quotations have 22, 34, 12, 31 and 9 characters including spaces and punctuation within each line. At 108 bare characters the illustrative values are $0.00432 and $0.00864. The sample actually used local speech. These figures describe hypothetical new online readings.
- An audition using 5,000 billed characters on each model would have $0.20 plus $0.40 in list usage, or $0.60 total. It is possible to compare several voices for under a dollar in usage. Confirm credits and any other charges before purchasing takes.
- A 100-character reading costs $0.004 or $0.008 at those rates. Ten eligible listeners sharing that single performance still require one generation. Ten independently required readings of 100 characters each cost $0.04 or $0.08. Delivery still scales with listeners.

| Player-hours with ten independently generated speech minutes each | Generated characters | v4 Turbo |      v4 |
| ----------------------------------------------------------------: | -------------------: | -------: | ------: |
|                                                                 1 |               10,000 |    $0.40 |   $0.80 |
|                                                                10 |              100,000 |       $4 |      $8 |
|                                                               100 |            1,000,000 |      $40 |     $80 |
|                                                             1,000 |           10,000,000 |     $400 |    $800 |
|                                                            60,000 |          600,000,000 |  $24,000 | $48,000 |

The last row illustrates 1,000 players averaging two hours a day for 30 days. It illustrates how quickly costs can grow. It assumes no volume discounts and makes no forecast of demand or capacity. Using the illustrative API Starter column alone, ten generated minutes per hour would cover about 15 or 7.5 player-hours respectively before other use. Silence, local readings, reuse and skipping unattended scenes can reduce purchases. Distinct partial readings, extra takes, billed direction, minimums and interrupted or failed attempts can raise them.

These list values may already be covered by the subscription. Separate included use, subscription, actual overages, tax, voice design or licence fees, dialogue AI, storage and delivery. Compare an open-source, self-hosted option later if measured play warrants it. Include operating cost, delay, rights and acting quality in that comparison.

## Data and rights to verify

[Data use settings](https://elevenlabs.io/docs/help-center/legal/is-my-data-used-to-improve-eleven-labs-ai-models) distinguish opting out for future submissions from retroactive removal. [Zero retention](https://elevenlabs.io/docs/eleven-api/resources/zero-retention-mode) has separate eligibility and coverage. Never promise that Starter deletes all material immediately. Inspect the applicable [service terms](https://elevenlabs.io/terms-of-use), [European terms where applicable](https://elevenlabs.io/terms-of-use-eu), individual voice permissions and actual account settings for the intended use. Apply the game's [permission and cost requirements](../../../../features/character-voices/permission-and-costs.md) independently.

Earlier [audio research](../../../../../archive/02-research/engines-art-and-audio.md) and [hosting and scale research](../../../../../archive/02-research/hosting-and-scale.md) remain background on the wider microphone, streaming and proximity-voice questions.
