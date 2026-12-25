/**
 * What trees, loose rock and wild plants of the bundled world are, take, give and
 * grow into. The one authored source of these numbers and words.
 *
 * - The native engine (native/simulation/src/scenery.rs) knows only `kinds`: objects of
 *   the public map that take work, may fall, leave supplies and may turn into another
 *   kind. It never compares a kind's name with a word, so a new species or a mineral is
 *   a new row here and no code.
 * - Sizes, times and amounts are listed for players and designers in
 *   docs/worlds/base/natural-resources.md. Change both together.
 * - Rows are produced for each species and size, so a number is written once.
 * docs/projects/destructible-environment-tech-design.md#world-rules
 */
import type { NameForm } from '@open-legend/language';

const DAY = 86_400;
const HOUR = 3600;

export interface SceneryProduct {
  /** The item people gather from this supply. */
  item: string;
  name: string;
  nameForm: NameForm;
  appearance: string;
  quantity: number;
  workSeconds: number;
  /** The supply rots away after this long. Null keeps it until it is used up. */
  keepSeconds: number | null;
}
export interface SceneryFall {
  /** From the last cut until the object starts to move, so people can leave. */
  warningSeconds: number;
  fallSeconds: number;
  trunkWidth: number;
  trunkHarm: number;
  crownHarm: number;
  /** Continues the sentence of whoever makes the last cut. */
  cracks: string;
  /** Shown to a player who stands where it will land. */
  warns: string;
  lands: string;
  /** What a hurt person's history calls it. */
  harm: string;
  anywayLabel: string;
  anywayDescription: string;
}
export interface SceneryWork {
  label: string;
  title: string;
  description: string;
  /** Both follow a name or “I” in the record of events, so they are in the past tense. */
  starts: string;
  done: string;
  /** Shown to someone who arrives after the work was finished by another. */
  finished: string;
  seconds: number;
  /** Item to speed. One is the stated time. */
  tools: Record<string, number>;
  bareHands: number | null;
  needs: string;
  /** Half the thickness that people stand clear of, and where the tool meets it. */
  radius: number;
  height: number;
  products: SceneryProduct[];
  becomes: string;
  falls: SceneryFall | null;
}
export interface SceneryKind {
  name: string;
  look: { appearance: string; height: number; width: number } | null;
  work: SceneryWork | null;
  grows: { into: string; seconds: number; spreadSeconds: number } | null;
}

const AXES = { flint_axe: 1, stone_axe: 0.5 };
/** The same cutting stone or knife that does small jobs. Speeds follow from the profile's times. */
const small = (speed: number) => ({ stone_tool: speed, knife: speed });
const NEEDS_AXE = 'You need an axe.';
const NEEDS_CUTTER = 'You need an axe, a knife or a cutting stone.';
const KEEP = 60 * DAY;

const SIZES = {
  young: {
    name: 'young',
    height: 4.5,
    seconds: 360,
    tools: { ...AXES, ...small(0.4) },
    needs: NEEDS_CUTTER,
    radius: 0.07,
    poles: 2,
    coniferPoles: 2,
    wood: 2,
    stump: { seconds: 180, wood: 1, width: 0.24 },
    falls: { fallSeconds: 60, trunkHarm: 10, crownHarm: 5 },
  },
  grown: {
    name: 'grown',
    height: 9,
    seconds: 1500,
    tools: AXES,
    needs: NEEDS_AXE,
    radius: 0.15,
    poles: 8,
    coniferPoles: 10,
    wood: 4,
    stump: { seconds: 600, wood: 2, width: 0.45 },
    falls: { fallSeconds: 120, trunkHarm: 40, crownHarm: 10 },
  },
  old: {
    name: 'old',
    height: 14,
    seconds: 4500,
    tools: AXES,
    needs: NEEDS_AXE,
    radius: 0.3,
    poles: 24,
    coniferPoles: 24,
    wood: 8,
    stump: { seconds: 1800, wood: 4, width: 0.8 },
    falls: { fallSeconds: 180, trunkHarm: 80, crownHarm: 20 },
  },
} as const;
type Size = keyof typeof SIZES;

interface Species {
  id: string;
  /** The public scenery look that belongs to this species. */
  appearance: string;
  name: string;
  /** Crown width for each metre of height. */
  spread: number;
  sprouts: boolean;
  /** Share of the usual growing time. */
  pace: number;
}
const SPECIES: readonly Species[] = [
  {
    id: 'conifer',
    appearance: 'tree-conifer',
    name: 'conifer',
    spread: 0.52,
    sprouts: false,
    pace: 1,
  },
  { id: 'birch', appearance: 'tree-birch', name: 'birch', spread: 0.8, sprouts: true, pace: 0.75 },
  {
    id: 'broadleaf',
    appearance: 'tree-broadleaf',
    name: 'broadleaf tree',
    spread: 0.8,
    sprouts: true,
    pace: 1,
  },
  {
    id: 'bank-broadleaf',
    appearance: 'bank-broadleaf',
    name: 'broadleaf tree',
    spread: 0.85,
    sprouts: true,
    pace: 1,
  },
];

const amount = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;
const article = (name: string) => (/^[aeiou]/.test(name) ? `an ${name}` : `a ${name}`);
const capital = (text: string) => text[0]!.toUpperCase() + text.slice(1);
const woodSupply = (name: string, quantity: number): SceneryProduct => ({
  item: 'wood',
  name,
  nameForm: 'plural',
  appearance: 'felled-branches',
  quantity,
  workSeconds: 42,
  keepSeconds: KEEP,
});

function treeKinds(species: Species): [string, SceneryKind][] {
  const id = (stage: string) => `${species.id}-${stage}`;
  const look = (height: number) => ({
    appearance: species.appearance,
    height,
    width: Math.round(height * species.spread * 100) / 100,
  });
  const bare = id('ground');
  const rows: [string, SceneryKind][] = [
    [
      bare,
      {
        name: 'open ground',
        look: null,
        work: {
          label: 'Plant a tree',
          title: `Plant ${article(species.name)}`,
          description: `Plants ${article(species.name)} seedling where a tree stood.`,
          starts: `started planting ${article(species.name)}.`,
          done: `planted ${article(species.name)}.`,
          finished: 'Something already grows there.',
          seconds: 120,
          tools: {},
          bareHands: 1,
          needs: '',
          radius: 0.2,
          height: 0.1,
          products: [],
          becomes: id('seedling'),
          falls: null,
        },
        grows: { into: id('seedling'), seconds: 20 * DAY, spreadSeconds: 20 * DAY },
      },
    ],
    [
      id('seedling'),
      {
        name: `${species.name} seedling`,
        look: look(0.6),
        work: {
          label: 'Pull up',
          title: `Pull up ${article(species.name)} seedling`,
          description: 'Leaves open ground.',
          starts: `started pulling up ${article(species.name)} seedling.`,
          done: `pulled up ${article(species.name)} seedling.`,
          finished: 'That seedling is already gone.',
          seconds: 30,
          tools: {},
          bareHands: 1,
          needs: '',
          radius: 0.05,
          height: 0.2,
          products: [],
          becomes: bare,
          falls: null,
        },
        grows: { into: id('sapling'), seconds: 10 * DAY * species.pace, spreadSeconds: 0 },
      },
    ],
    [
      id('sapling'),
      {
        name: `${species.name} sapling`,
        look: look(2),
        work: {
          label: 'Cut down',
          title: `Cut down ${article(species.name)} sapling`,
          description: 'Gives 1 wood.',
          starts: `started cutting down ${article(species.name)} sapling.`,
          done: `cut down ${article(species.name)} sapling.`,
          finished: 'That tree is already down.',
          seconds: 60,
          tools: { ...AXES, ...small(0.5) },
          bareHands: null,
          needs: NEEDS_CUTTER,
          radius: 0.05,
          height: 0.4,
          products: [woodSupply(`Cut ${species.name} sapling`, 1)],
          becomes: bare,
          falls: null,
        },
        grows: { into: id('young'), seconds: 20 * DAY * species.pace, spreadSeconds: 0 },
      },
    ],
  ];
  for (const [key, size] of Object.entries(SIZES) as [Size, (typeof SIZES)[Size]][]) {
    const name = `${size.name} ${species.name}`,
      poles = species.sprouts ? size.poles : size.coniferPoles,
      stump = id(`${key}-stump`);
    rows.push(
      [
        id(key),
        {
          name,
          look: look(size.height),
          work: {
            label: 'Cut down',
            title: `Cut down ${article(name)}`,
            description: `Gives ${amount(poles, 'straight pole', 'straight poles')} and ${size.wood} wood. It falls away from whoever makes the last cut.`,
            starts: `started cutting down ${article(name)}.`,
            done: `felled ${article(name)}.`,
            finished: 'That tree is already down.',
            seconds: size.seconds,
            tools: { ...size.tools },
            bareHands: null,
            needs: size.needs,
            radius: size.radius,
            height: 0.8,
            products: [
              {
                item: 'straight_pole',
                name: `Felled ${species.name}`,
                nameForm: 'count',
                appearance: 'felled-trunk',
                quantity: poles,
                workSeconds: 60,
                keepSeconds: KEEP,
              },
              woodSupply(`${capital(species.name)} branches`, size.wood),
            ],
            becomes: stump,
            falls: {
              warningSeconds: 120,
              trunkWidth: 1,
              ...size.falls,
              cracks: 'It cracked and started to fall.',
              warns: `${capital(article(name))} is falling toward you.`,
              lands: `${capital(article(name))} crashed to the ground.`,
              harm: 'a falling tree',
              anywayLabel: 'Cut down anyway',
              anywayDescription:
                'Uses the nearest side, even if the tree falls on a building. The building takes no damage.',
            },
          },
          grows:
            key === 'young'
              ? { into: id('grown'), seconds: 60 * DAY * species.pace, spreadSeconds: 0 }
              : null,
        },
      ],
      [
        stump,
        {
          name: `${species.name} stump`,
          look: { appearance: `stump-${species.id}`, height: 0.35, width: size.stump.width },
          work: {
            label: 'Dig out the stump',
            title: `Dig out ${article(species.name)} stump`,
            description: `Gives ${size.stump.wood} wood and leaves open ground.`,
            starts: `started digging out ${article(species.name)} stump.`,
            done: `dug out ${article(species.name)} stump.`,
            finished: 'That stump is already gone.',
            seconds: size.stump.seconds,
            tools: AXES,
            bareHands: null,
            needs: NEEDS_AXE,
            radius: size.stump.width / 2,
            height: 0.2,
            products: [woodSupply(`${capital(species.name)} stump wood`, size.stump.wood)],
            becomes: bare,
            falls: null,
          },
          grows: species.sprouts
            ? { into: id('sapling'), seconds: 7 * DAY, spreadSeconds: 0 }
            : { into: bare, seconds: 60 * DAY, spreadSeconds: 0 },
        },
      ],
    );
  }
  return rows;
}

const ROCKS = [
  {
    id: 'field-stone',
    name: 'field stone',
    below: 0.3,
    hammer: 120,
    maul: 100,
    stone: 4,
    radius: 0.35,
  },
  {
    id: 'heavy-stone',
    name: 'heavy stone',
    below: 0.5,
    hammer: 600,
    maul: 300,
    stone: 10,
    radius: 0.55,
  },
  {
    id: 'boulder',
    name: 'boulder',
    below: 1.01,
    hammer: 3600,
    maul: 1200,
    stone: 30,
    radius: 0.95,
  },
] as const;
const CLEARED = 'cleared';
const rockKinds = (): [string, SceneryKind][] => [
  [CLEARED, { name: 'cleared ground', look: null, work: null, grows: null }],
  ...ROCKS.map((rock): [string, SceneryKind] => [
    rock.id,
    {
      name: rock.name,
      look: null,
      work: {
        label: 'Break up',
        title: `Break up ${article(rock.name)}`,
        description: `Gives ${rock.stone} stone. A maul is faster than a stone hammer.`,
        starts: `started breaking up ${article(rock.name)}.`,
        done: `broke up ${article(rock.name)}.`,
        finished: 'That rock is already broken.',
        seconds: rock.maul,
        tools: { stone_maul: 1, stone: rock.maul / rock.hammer },
        bareHands: null,
        needs: 'You need a stone to use as a hammer, or a maul.',
        radius: rock.radius,
        height: 0.2,
        products: [
          {
            item: 'stone',
            name: 'Broken stone',
            nameForm: 'plural',
            appearance: 'broken-stone',
            quantity: rock.stone,
            workSeconds: 24,
            keepSeconds: null,
          },
        ],
        becomes: CLEARED,
        falls: null,
      },
      grows: null,
    },
  ]),
];

const treeSizes = (species: Species) => [
  { below: 1, kind: `${species.id}-seedling` },
  { below: 3, kind: `${species.id}-sapling` },
  { below: 6, kind: `${species.id}-young` },
  { below: 12, kind: `${species.id}-grown` },
  { below: 1000, kind: `${species.id}-old` },
];

export const BASE_NATURAL_RESOURCES = {
  id: 'base:natural-resources',
  version: 1,
  /** The longest work credited in one step. Helpers can overshoot a finished object by
   * at most this. */
  sliceSeconds: 75,
  /** One swing of a player's own, as long as an axe's stroke and recovery, and how much
   * faster it works than steady cutting. */
  swingSeconds: 36,
  swingRate: 1.5,
  /** Growth that is blocked waits this long before it tries again. */
  waitSeconds: DAY,
  clearOfStructures: 2,
  clearOfBodies: 1,
  matches: {
    ...Object.fromEntries(SPECIES.map((species) => [species.appearance, treeSizes(species)])),
    'bank-boulder': [
      { below: 0.2, kind: null },
      ...ROCKS.map((rock) => ({ below: rock.below, kind: rock.id })),
    ],
  } as Record<string, { below: number; kind: string | null }[]>,
  kinds: Object.fromEntries([...SPECIES.flatMap(treeKinds), ...rockKinds()]) as Record<
    string,
    SceneryKind
  >,
  /** A picked supply of one of these gains one piece after each period, up to the
   * amount it had before anyone picked it. Everything else is finite. */
  refills: { berries: 6 * HOUR, raw_fiber: 6 * HOUR, raw_river_fish: 6 * HOUR } as Record<
    string,
    number
  >,
  events: {
    worked: 'natural-work-finished',
    cracked: 'tree-cracked',
    landed: 'tree-landed',
  },
  swung: { code: 'swing-landed', message: 'Your swing landed.' },
  /** How an NPC reads the choice to cut a tree. The title and the description are the
   * tree's own. */
  choice:
    '{title}, {distance} m away. {description} What it leaves still has to be gathered. It takes {time}.',
  category: 'Gather',
  refusals: {
    /** Carries the kind's own sentence. */
    needsToolCode: 'missing-tool',
    unavailable: { code: 'not-workable', message: 'There is nothing to do there.' },
    falling: { code: 'already-falling', message: 'That is already falling.' },
    unreachable: { code: 'no-route', message: 'You can’t get to it from here.' },
    far: { code: 'out-of-reach', message: 'Step closer to swing at it.' },
    building: {
      code: 'would-hit-building',
      message: 'Every way it can fall, it would hit a building.',
    },
    person: { code: 'person-in-the-way', message: 'Someone is where it will land.' },
  },
} as const;
