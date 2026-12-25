/** The authored sky of one world. The native simulation reads this installed record and
 * derives everything else from the world seed and game time: native/simulation/src/climate.rs.
 * Offline preparation never samples it, so no weather arithmetic belongs here.
 * docs/projects/weather-tech-design.md#authored-climate */
import { hasRecordFields, isSafeRecordId } from './records.js';

/** Conditions at one local hour. Omitted shares are zero. */
export interface ClimateKeyframe {
  hour: number;
  temperature: number;
  wind: number;
  cloud?: number;
  precipitation?: number;
  gust?: number;
  fog?: number;
  storm?: number;
}
const SHARES = ['cloud', 'precipitation', 'gust', 'fog', 'storm'] as const;
/** What a label may test. Rain and snow are precipitation split by temperature. */
export const CLIMATE_LABEL_CHANNELS = ['rain', 'snow', 'wind', 'storm', 'fog', 'cloud'] as const;

export interface ClimateDefinition {
  id: string;
  version: number;
  implementation: 'shuffled-days';
  wind: { fromDegrees: number; spreadDegrees: number };
  variation: { hours: number; strength: number };
  opening: string[];
  cycle: string[][];
  days: Record<string, ClimateKeyframe[]>;
  snowfall: { allSnowBelow: number; allRainAbove: number };
  ground: {
    soakMinutes: number;
    dryHours: number;
    snowCentimetresPerHour: number;
    maximumSnowCentimetres: number;
    meltCentimetresPerDegreeHour: number;
    rainMeltCentimetresPerHour: number;
  };
  lightning: {
    periodSeconds: number;
    chance: number;
    distantMetres: { nearest: number; farthest: number };
    strikesFrom: number;
    strikeShare: number;
    targets: { minimumMetres: number; appearances: string[] };
    warningSeconds: number;
    scorchHours: number;
    strike: {
      reachMetres: number;
      safeUnderRoof: number;
      harm: number;
      leavesHealth: number;
      struck: string;
      warning: string;
      hurt: string;
    };
  };
  body: {
    wetness: string;
    warmth: string;
    soakMinutes: number;
    snowWetting: number;
    dryMinutes: number;
    fireDryMinutes: number;
    windChillPerMetrePerSecond: number;
    windChillMetresPerSecond: number;
    coverStopsWind: number;
    soakedFeelsColder: number;
    fireFullMetres: number;
    fireReachMetres: number;
    fireFeelsWarmer: number;
    comfortableFrom: number;
    emptyBelow: number;
    coolMinutes: number;
    warmMinutes: number;
  };
  fires: { rain: number; snow: number };
  hearing: {
    rainDbSpl: number;
    windDbSpl: number;
    windMetresPerSecond: number;
    coverQuietsDb: number;
  };
  sight: { fog: number; snow: number; rain: number };
  labels: Array<{
    text: string;
    atLeast: Partial<Record<(typeof CLIMATE_LABEL_CHANNELS)[number], number>>;
  }>;
}

/** Authoring-time shape and reference check with a message naming the bad row. The native
 * installer owns the numeric ranges its arithmetic depends on, so they are not repeated here. */
export function validateClimate(value: unknown): asserts value is ClimateDefinition {
  const refuse = (problem: string): never => {
    throw new Error(`Invalid authored climate: ${problem}.`);
  };
  const numbers = (path: string, group: unknown, keys: readonly string[]) => {
    if (
      !hasRecordFields(group, keys) ||
      !Object.values(group).every((entry) => typeof entry === 'number' && Number.isFinite(entry))
    )
      refuse(`${path} needs exactly ${keys.join(', ')} as numbers`);
  };
  const text = (path: string, entry: unknown) => {
    if (typeof entry !== 'string' || !entry.trim() || entry.length > 500)
      refuse(`${path} needs readable text`);
  };
  if (
    !hasRecordFields(value, [
      'id',
      'version',
      'implementation',
      'wind',
      'variation',
      'opening',
      'cycle',
      'days',
      'snowfall',
      'ground',
      'lightning',
      'body',
      'fires',
      'hearing',
      'sight',
      'labels',
    ]) ||
    !isSafeRecordId(value.id) ||
    !Number.isSafeInteger(value.version) ||
    value.implementation !== 'shuffled-days'
  )
    return refuse('unknown or missing top-level fields');
  numbers('wind', value.wind, ['fromDegrees', 'spreadDegrees']);
  numbers('variation', value.variation, ['hours', 'strength']);
  numbers('snowfall', value.snowfall, ['allSnowBelow', 'allRainAbove']);
  numbers('ground', value.ground, [
    'soakMinutes',
    'dryHours',
    'snowCentimetresPerHour',
    'maximumSnowCentimetres',
    'meltCentimetresPerDegreeHour',
    'rainMeltCentimetresPerHour',
  ]);
  numbers('fires', value.fires, ['rain', 'snow']);
  numbers('hearing', value.hearing, [
    'rainDbSpl',
    'windDbSpl',
    'windMetresPerSecond',
    'coverQuietsDb',
  ]);
  numbers('sight', value.sight, ['fog', 'snow', 'rain']);
  const days = value.days;
  if (!days || typeof days !== 'object' || !Object.keys(days).length)
    return refuse('days needs at least one day');
  for (const [name, frames] of Object.entries(days)) {
    if (!isSafeRecordId(name) || !Array.isArray(frames) || !frames.length)
      return refuse(`day ${name} needs at least one hour`);
    let before = -Infinity;
    for (const frame of frames) {
      if (
        !hasRecordFields(frame, ['hour', 'temperature', 'wind'], SHARES) ||
        !Object.values(frame).every((entry) => typeof entry === 'number') ||
        Number(frame.hour) <= before
      )
        return refuse(`day ${name} needs rising hours with known conditions`);
      before = Number(frame.hour);
    }
  }
  if (!Array.isArray(value.opening) || !Array.isArray(value.cycle) || !value.cycle.length)
    return refuse('opening and cycle need lists of days');
  for (const name of [...value.opening, ...value.cycle.flat()])
    if (typeof name !== 'string' || !Object.hasOwn(days, name))
      refuse(`there is no day called ${String(name)}`);
  const lightning = value.lightning;
  if (
    !hasRecordFields(lightning, [
      'periodSeconds',
      'chance',
      'distantMetres',
      'strikesFrom',
      'strikeShare',
      'targets',
      'warningSeconds',
      'scorchHours',
      'strike',
    ]) ||
    !hasRecordFields(lightning.targets, ['minimumMetres', 'appearances']) ||
    !Array.isArray(lightning.targets.appearances) ||
    !lightning.targets.appearances.every((entry) => typeof entry === 'string') ||
    !hasRecordFields(lightning.strike, [
      'reachMetres',
      'safeUnderRoof',
      'harm',
      'leavesHealth',
      'struck',
      'warning',
      'hurt',
    ])
  )
    return refuse('lightning is incomplete');
  numbers('lightning.distantMetres', lightning.distantMetres, ['nearest', 'farthest']);
  for (const key of ['struck', 'warning', 'hurt'])
    text(`lightning.strike.${key}`, lightning.strike[key]);
  const body = value.body;
  if (
    !hasRecordFields(body, ['wetness', 'warmth'], Object.keys((body ?? {}) as object)) ||
    !isSafeRecordId(body.wetness) ||
    !isSafeRecordId(body.warmth)
  )
    return refuse('body needs its wetness and warmth attributes');
  const { wetness: _wetness, warmth: _warmth, ...rates } = body;
  numbers('body', rates, [
    'soakMinutes',
    'snowWetting',
    'dryMinutes',
    'fireDryMinutes',
    'windChillPerMetrePerSecond',
    'windChillMetresPerSecond',
    'coverStopsWind',
    'soakedFeelsColder',
    'fireFullMetres',
    'fireReachMetres',
    'fireFeelsWarmer',
    'comfortableFrom',
    'emptyBelow',
    'coolMinutes',
    'warmMinutes',
  ]);
  if (!Array.isArray(value.labels) || !value.labels.length)
    return refuse('labels needs at least one row');
  for (const label of value.labels) {
    if (
      !hasRecordFields(label, ['text', 'atLeast']) ||
      !hasRecordFields(label.atLeast, [], CLIMATE_LABEL_CHANNELS)
    )
      return refuse('a label tests an unknown condition');
    text('labels', label.text);
  }
  const last = value.labels.at(-1) as ClimateDefinition['labels'][number];
  if (Object.keys(last.atLeast).length) refuse('the last label must match any weather');
}
