import type { ExperiencePrivacy, WorldState } from '@open-legend/domain';

/** One current-format operational privacy owner, outside gameplay rewind. */
export const privacyLedgerKey = (worldId: string) => `privacy-ledger:${worldId}`;
export const worldPrivacy = (world: WorldState): ExperiencePrivacy => ({
  forgotten: world.experience?.forgotten ?? {},
  corrections: world.experience?.corrections ?? {},
});
