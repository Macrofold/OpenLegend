/** Shared authored gathering durations for the ordinary camp and created openings.
 * One time for each material: the named places in config/first-playable/resources.yaml
 * use the same ones, so change both together.
 * Quantities and placements remain properties of each selected resource patch.
 * docs/worlds/base/time.md#everyday-work-durations
 * docs/worlds/base/playable-openings.md#fresh-construction
 */
export const BASE_GATHERING_POLICY = { bareHandQuantity: 2 } as const;
export const BASE_RESOURCE_GATHERING_SECONDS = {
  raw_fiber: 36,
  wood: 42,
  stone: 24,
  berries: 30,
} as const;
