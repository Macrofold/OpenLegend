/** Bundled normal-time conversion and integration fidelity, never universal world law.
 * docs/worlds/base/time.md */
export const BASE_TIME_POLICY = {
  normalGameSecondsPerSecond: 60,
  idleHorizonSeconds: 60,
  maxAdvanceSeconds: 86400,
  perceptionTravelMetres: 4,
} as const;

/** Immutable selected forecast data; current reads reuse this one object. */
export const BASE_SIMULATION_TIME_RULES = {
  idleHorizonSeconds: BASE_TIME_POLICY.idleHorizonSeconds,
  perceptionTravelMetres: BASE_TIME_POLICY.perceptionTravelMetres,
  maxAdvanceSeconds: BASE_TIME_POLICY.maxAdvanceSeconds,
  invalidDurationMessage: 'Supply zero to one game day and a bounded positive interval count.',
  personalClock: { resolutionSeconds: 60, species: ['human'] },
  spokenClock: {
    relativeDays: { yesterday: -1, today: 0, tomorrow: 1 },
    connectors: ['at'],
    relativeDelay: {
      prefix: 'in',
      counts: {
        a: 1,
        an: 1,
        one: 1,
        two: 2,
        three: 3,
        four: 4,
        five: 5,
        six: 6,
        seven: 7,
        eight: 8,
        nine: 9,
        ten: 10,
        eleven: 11,
        twelve: 12,
      },
      units: { second: 1, seconds: 1, minute: 60, minutes: 60, hour: 3600, hours: 3600 },
      continuations: ['and', 'or', 'after', 'before', 'from'],
      nowSuffix: ['from', 'now'],
    },
  },
} as const;
