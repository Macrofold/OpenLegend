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
 * - What a metal tool can do comes from its metal (config/first-playable/metalwork.yaml).
 *   A tool that isn't in an object's list can't work it, which is how an ore rock asks for
 *   a harder pick. Ores and clay: docs/worlds/base/resources-and-crafting.md.
 * docs/projects/destructible-environment-tech-design.md#world-rules
 */
import type { NameForm } from '@open-legend/language';
import metalGear from './config/metal-gear.generated.json' with { type: 'json' };
import type { MetalGear } from './metalwork.js';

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
  /** Whether its trunk is heavy enough to scatter a low wall. */
  breaksWalls: boolean;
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
export interface ScenerySolid {
  halfX: number;
  halfZ: number;
  height: number;
  movement: boolean;
  sight: boolean;
  acousticTransmission: number;
  material: string;
}
export interface SceneryKind {
  name: string;
  look: { appearance: string; height: number; width: number } | null;
  work: SceneryWork | null;
  grows: { into: string; seconds: number; spreadSeconds: number } | null;
  solid?: ScenerySolid | null;
}

/** The metal tools of one shape, each at its metal's speed unless one is given for all. */
const metalTools = (shape: string, speed?: number): Record<string, number> =>
  Object.fromEntries(
    (metalGear as MetalGear[]).flatMap((gear): [string, number][] => {
      const own = speed ?? gear.toolSpeed;
      return gear.shape === shape && own !== null ? [[gear.item, own]] : [];
    }),
  );
/** Speeds are compared with a flint axe on wood and with a stone maul on rock. */
const AXES = metalTools('axe');
export const BASE_AXE_SPEEDS = { flint_axe: 1, stone_axe: 0.5, ...AXES };
const PICKS = metalTools('pick');
/** What breaks any loose rock that isn't too hard. */
export const BASE_ROCK_BREAKER_SPEEDS = { stone_maul: 1, ...metalTools('hammer', 1), ...PICKS };
/** The same cutting stone or knife that does small jobs. Speeds follow from the profile's times. */
const small = (speed: number) => ({
  stone_tool: speed,
  knife: speed,
  ...metalTools('knife', speed),
});
const NEEDS_AXE = 'You need an axe.';
const NEEDS_CUTTER = 'You need an axe, a knife or a cutting stone.';
const KEEP = 60 * DAY;

const SIZES = {
  young: {
    name: 'young',
    height: 4.5,
    seconds: 360,
    tools: { ...BASE_AXE_SPEEDS, ...small(0.4) },
    needs: NEEDS_CUTTER,
    poles: 2,
    coniferPoles: 2,
    wood: 2,
    stump: { seconds: 180, wood: 1, width: 0.24 },
    falls: { fallSeconds: 60, trunkHarm: 10, crownHarm: 5, breaksWalls: false },
  },
  grown: {
    name: 'grown',
    height: 9,
    seconds: 1500,
    tools: BASE_AXE_SPEEDS,
    needs: NEEDS_AXE,
    poles: 8,
    coniferPoles: 10,
    wood: 4,
    stump: { seconds: 600, wood: 2, width: 0.45 },
    falls: { fallSeconds: 120, trunkHarm: 40, crownHarm: 10, breaksWalls: true },
  },
  old: {
    name: 'old',
    height: 14,
    seconds: 4500,
    tools: BASE_AXE_SPEEDS,
    needs: NEEDS_AXE,
    poles: 24,
    coniferPoles: 24,
    wood: 8,
    stump: { seconds: 1800, wood: 4, width: 0.8 },
    falls: { fallSeconds: 180, trunkHarm: 80, crownHarm: 20, breaksWalls: true },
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
  /** Times as thick as a conifer of the same size. A cutter stands clear of this trunk. */
  girth: number;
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
    girth: 1,
    sprouts: false,
    pace: 1,
  },
  {
    id: 'birch',
    appearance: 'tree-birch',
    name: 'birch',
    spread: 0.8,
    girth: 2.4,
    sprouts: true,
    pace: 0.75,
  },
  {
    id: 'broadleaf',
    appearance: 'tree-broadleaf',
    name: 'broadleaf tree',
    spread: 0.8,
    girth: 2.4,
    sprouts: true,
    pace: 1,
  },
  {
    id: 'bank-broadleaf',
    appearance: 'bank-broadleaf',
    name: 'broadleaf tree',
    spread: 0.85,
    girth: 2.4,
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
          tools: { ...BASE_AXE_SPEEDS, ...small(0.5) },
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
      stump = id(`${key}-stump`),
      stumpWidth = Math.round(size.stump.width * species.girth * 100) / 100;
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
            radius: stumpWidth / 2,
            height: 0.8,
            products: [
              {
                item: 'straight_pole',
                name: `Felled ${species.name}`,
                nameForm: 'count',
                appearance: `felled-trunk-${species.id}`,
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
          look: { appearance: `stump-${species.id}`, height: 0.35, width: stumpWidth },
          work: {
            label: 'Dig out the stump',
            title: `Dig out ${article(species.name)} stump`,
            description: `Gives ${size.stump.wood} wood and leaves open ground.`,
            starts: `started digging out ${article(species.name)} stump.`,
            done: `dug out ${article(species.name)} stump.`,
            finished: 'That stump is already gone.',
            seconds: size.stump.seconds,
            tools: BASE_AXE_SPEEDS,
            bareHands: null,
            needs: NEEDS_AXE,
            radius: stumpWidth / 2,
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
const brokenStone = (quantity: number): SceneryProduct => ({
  item: 'stone',
  name: 'Broken stone',
  nameForm: 'plural',
  appearance: 'broken-stone',
  quantity,
  workSeconds: 24,
  keepSeconds: null,
});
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
        description: `Gives ${rock.stone} stone. A maul is faster than a small stone, and a pick is faster still.`,
        starts: `started breaking up ${article(rock.name)}.`,
        done: `broke up ${article(rock.name)}.`,
        finished: 'That rock is already broken.',
        seconds: rock.maul,
        tools: { ...BASE_ROCK_BREAKER_SPEEDS, stone: rock.maul / rock.hammer },
        bareHands: null,
        needs: 'You need a maul, a pick, a hammer or a small stone.',
        radius: rock.radius,
        height: 0.2,
        products: [brokenStone(rock.stone)],
        becomes: CLEARED,
        falls: null,
      },
      grows: null,
    },
  ]),
];

/** Tools from one pool at least as fast/hard as `softest`, scaled relative to it. */
function toolsFrom(pool: Record<string, number>, softest: string): Record<string, number> {
  const slowest = pool[softest];
  if (!slowest) throw new Error(`No such tool: ${softest}.`);
  return Object.fromEntries(
    Object.entries(pool)
      .filter(([, speed]) => speed >= slowest)
      .map(([item, speed]) => [item, speed / slowest]),
  );
}
const picksFrom = (softest: string) => toolsFrom(PICKS, softest);
const axesFrom = (softest: string) => toolsFrom(AXES, softest);
const NEEDS_MAUL = 'You need a stone maul, or a metal hammer or pick.';
/** How large the map draws every ore rock, limestone outcrop, slate ledge, clay bank and mine mouth. */
export const ORE_ROCK = { height: 0.8, width: 1.1 };
export const LIMESTONE_ROCK = { height: 0.95, width: 1.5 };
export const SLATE_ROCK = { height: 0.85, width: 1.45 };
export const NIGHT_GLASS_ROCK = { height: 0.9, width: 1.35 };
export const BLACK_OAK_SIZE = { height: 0.72, width: 1.85 };
export const AMBER_BED_SIZE = { height: 0.38, width: 1.25 };
export const PEARL_BED_SIZE = { height: 0.34, width: 1.3 };
export const SHED_ANTLER_SIZE = { height: 0.48, width: 1.15 };
export const CLAY_BANK_SIZE = { height: 0.45, width: 1.6 };
export const MINE_MOUTH = { height: 1.7, width: 2.2 };
export const MINE_MOUTH_APPEARANCE = 'mine.rubble';
export const GALLERY_FALL = { height: 2.5, width: 3.8 };
export const GALLERY_FALL_APPEARANCE = 'mine.gallery-fall';
const CLAY_BANK_HOLDS = 12;
interface Ore {
  id: string;
  /** The public scenery look that belongs to this rock. */
  appearance: string;
  name: string;
  item: string;
  ore: string;
  nameForm: NameForm;
  quantity: number;
  stone: number;
  seconds: number;
  tools: Record<string, number>;
  needs: string;
  radius?: number;
}
const IRON_AND_UP = { tools: picksFrom('iron_pick'), needs: 'You need an iron pick or better.' };
const STEEL_AND_UP = { tools: picksFrom('steel_pick'), needs: 'You need a steel pick or better.' };
const ORES: readonly Ore[] = [
  {
    id: 'copper-rock',
    appearance: 'ore.copper',
    name: 'copper rock',
    item: 'copper_ore',
    ore: 'copper ore',
    nameForm: 'mass',
    quantity: 4,
    stone: 2,
    seconds: 600,
    tools: BASE_ROCK_BREAKER_SPEEDS,
    needs: NEEDS_MAUL,
  },
  {
    id: 'tin-rock',
    appearance: 'ore.tin',
    name: 'tin rock',
    item: 'tin_ore',
    ore: 'tin ore',
    nameForm: 'mass',
    quantity: 4,
    stone: 2,
    seconds: 600,
    tools: BASE_ROCK_BREAKER_SPEEDS,
    needs: NEEDS_MAUL,
  },
  {
    id: 'iron-rock',
    appearance: 'ore.iron',
    name: 'iron rock',
    item: 'iron_ore',
    ore: 'iron ore',
    nameForm: 'mass',
    quantity: 4,
    stone: 2,
    seconds: 600,
    tools: picksFrom('bronze_pick'),
    needs: 'You need a bronze pick or better.',
  },
  {
    id: 'silver-rock',
    appearance: 'ore.silver',
    name: 'silver rock',
    item: 'silver_ore',
    ore: 'silver ore',
    nameForm: 'mass',
    quantity: 3,
    stone: 2,
    seconds: 600,
    ...IRON_AND_UP,
  },
  {
    id: 'gold-rock',
    appearance: 'ore.gold',
    name: 'gold rock',
    item: 'gold_ore',
    ore: 'gold ore',
    nameForm: 'mass',
    quantity: 3,
    stone: 2,
    seconds: 600,
    ...IRON_AND_UP,
  },
  {
    id: 'crystal-rock',
    appearance: 'ore.crystal',
    name: 'crystal rock',
    item: 'crystal',
    ore: 'crystals',
    nameForm: 'plural',
    quantity: 2,
    stone: 2,
    seconds: 600,
    ...IRON_AND_UP,
  },
  {
    id: 'fallen-star',
    appearance: 'ore.star',
    name: 'fallen star',
    item: 'star_iron',
    ore: 'star iron',
    nameForm: 'mass',
    quantity: 2,
    stone: 0,
    seconds: 720,
    ...STEEL_AND_UP,
  },
  {
    id: 'mountain-copper-rock',
    appearance: 'ore.mountain-copper',
    name: 'mountain copper rock',
    item: 'mountain_copper_ore',
    ore: 'mountain copper ore',
    nameForm: 'mass',
    quantity: 3,
    stone: 2,
    seconds: 720,
    ...STEEL_AND_UP,
  },
  {
    id: 'limestone-outcrop',
    appearance: 'stone.limestone',
    name: 'limestone outcrop',
    item: 'limestone',
    ore: 'limestone',
    nameForm: 'mass',
    quantity: 6,
    stone: 2,
    seconds: 480,
    tools: BASE_ROCK_BREAKER_SPEEDS,
    needs: NEEDS_MAUL,
    radius: LIMESTONE_ROCK.width / 2,
  },
  {
    id: 'slate-ledge',
    appearance: 'stone.slate',
    name: 'slate ledge',
    item: 'slate',
    ore: 'slate',
    nameForm: 'mass',
    quantity: 6,
    stone: 2,
    seconds: 600,
    tools: picksFrom('bronze_pick'),
    needs: 'You need a bronze pick or better.',
    radius: SLATE_ROCK.width / 2,
  },
  {
    id: 'night-glass-flow',
    appearance: 'stone.night-glass',
    name: 'night glass flow',
    item: 'night_glass',
    ore: 'night glass',
    nameForm: 'mass',
    quantity: 4,
    stone: 2,
    seconds: 720,
    ...STEEL_AND_UP,
    radius: NIGHT_GLASS_ROCK.width / 2,
  },
];
const oreKinds = (): [string, SceneryKind][] =>
  ORES.map((rock) => [
    rock.id,
    {
      name: rock.name,
      look: null,
      work: {
        label: 'Break up',
        title: `Break up ${article(rock.name)}`,
        description: `Gives ${rock.quantity} ${rock.ore}${rock.stone ? ` and ${rock.stone} stone` : ''}.`,
        starts: `started breaking up ${article(rock.name)}.`,
        done: `broke up ${article(rock.name)}.`,
        finished: 'That rock is already broken.',
        seconds: rock.seconds,
        tools: rock.tools,
        bareHands: null,
        needs: rock.needs,
        radius: rock.radius ?? ORE_ROCK.width / 2,
        height: 0.3,
        products: [
          {
            item: rock.item,
            name: capital(rock.ore),
            nameForm: rock.nameForm,
            appearance: 'broken-stone',
            quantity: rock.quantity,
            workSeconds: 24,
            keepSeconds: null,
          },
          ...(rock.stone ? [brokenStone(rock.stone)] : []),
        ],
        becomes: CLEARED,
        falls: null,
      },
      grows: null,
    },
  ]);

const CLAY_BANK = 'clay-bank';
const DUG_CLAY = 'dug-clay';
const clayKinds = (): [string, SceneryKind][] => [
  [
    CLAY_BANK,
    {
      name: 'clay bank',
      // Needed because a bank that filled again is no longer the one the map drew.
      look: { appearance: 'clay.bank', ...CLAY_BANK_SIZE },
      work: {
        label: 'Dig clay',
        title: 'Dig out a clay bank',
        description: `Gives ${CLAY_BANK_HOLDS} clay. The bank fills again in five days.`,
        starts: 'started digging clay.',
        done: 'dug out a clay bank.',
        finished: 'That bank is already dug out.',
        seconds: 180,
        tools: {},
        bareHands: 1,
        needs: '',
        radius: CLAY_BANK_SIZE.width / 2,
        height: 0.2,
        products: [
          {
            item: 'clay',
            name: 'Dug clay',
            nameForm: 'mass',
            appearance: 'dug-clay',
            quantity: CLAY_BANK_HOLDS,
            workSeconds: 24,
            keepSeconds: null,
          },
        ],
        becomes: DUG_CLAY,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    DUG_CLAY,
    {
      name: 'dug-out clay bank, filling again',
      look: { appearance: 'clay.dug', height: 0.15, width: CLAY_BANK_SIZE.width },
      work: null,
      grows: { into: CLAY_BANK, seconds: 5 * DAY, spreadSeconds: 0 },
    },
  ],
];

const BOG_BLACK_OAK = 'bog-black-oak';
/** Ancient waterlogged bog oak hardened by centuries in peat: finite, needs an iron axe or better.
 * docs/worlds/base/resources-and-crafting.md#building-stone-and-other-resources */
const blackOakKinds = (): [string, SceneryKind][] => [
  [
    BOG_BLACK_OAK,
    {
      name: 'sunken black oak',
      look: null,
      work: {
        label: 'Cut black oak',
        title: 'Cut free a sunken black oak',
        description:
          'Gives 4 black oak. Waterlogged ancient timber hardened by centuries in dark peat.',
        starts: 'started cutting free a sunken black oak.',
        done: 'cut free a sunken black oak.',
        finished: 'That sunken oak is already cut.',
        seconds: 720,
        tools: axesFrom('iron_axe'),
        bareHands: null,
        needs: 'You need an iron axe or better.',
        radius: BLACK_OAK_SIZE.width / 2,
        height: 0.45,
        products: [
          {
            item: 'black_oak',
            name: 'Black oak',
            nameForm: 'mass',
            appearance: 'felled-branches',
            quantity: 4,
            workSeconds: 30,
            keepSeconds: null,
          },
        ],
        becomes: CLEARED,
        falls: null,
      },
      grows: null,
    },
  ],
];

const AMBER_BED = 'amber-bed';
const AMBER_DUG = 'amber-dug';
/** Resin-rich conifer gravel beds wash fresh amber back in on a 5–7 game-day growth clock,
 * using the same undisturbed growth rules as clay banks and stag rubs.
 * docs/worlds/base/resources-and-crafting.md#building-stone-and-other-resources */
const amberKinds = (): [string, SceneryKind][] => [
  [
    AMBER_BED,
    {
      name: 'amber gravel bed',
      look: { appearance: 'amber.bed', ...AMBER_BED_SIZE },
      work: {
        label: 'Search for amber',
        title: 'Search an amber gravel bed',
        description:
          'Gives 2 amber. More washes out of the conifer gravel in five to seven days if left undisturbed.',
        starts: 'started searching an amber gravel bed.',
        done: 'searched an amber gravel bed.',
        finished: 'That gravel bed has already been picked clean.',
        seconds: 45,
        tools: {},
        bareHands: 1,
        needs: '',
        radius: AMBER_BED_SIZE.width / 2,
        height: 0.2,
        products: [
          {
            item: 'amber',
            name: 'Amber',
            nameForm: 'mass',
            appearance: 'broken-stone',
            quantity: 2,
            workSeconds: 18,
            keepSeconds: null,
          },
        ],
        becomes: AMBER_DUG,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    AMBER_DUG,
    {
      name: 'searched gravel bed, more washes in',
      look: { appearance: 'amber.dug', height: 0.14, width: AMBER_BED_SIZE.width },
      work: null,
      grows: { into: AMBER_BED, seconds: 5 * DAY, spreadSeconds: 2 * DAY },
    },
  ],
];

const PEARL_BED = 'pearl-bed';
const PEARL_EMPTY = 'pearl-empty';
/** Cold riverbank freshwater mussel beds rest and yield fresh river pearls on a 6–8 game-day growth clock,
 * using the same undisturbed growth rules as clay banks, amber beds and stag rubs.
 * docs/worlds/base/resources-and-crafting.md#building-stone-and-other-resources */
const pearlKinds = (): [string, SceneryKind][] => [
  [
    PEARL_BED,
    {
      name: 'river mussel bed',
      look: { appearance: 'pearl.bed', ...PEARL_BED_SIZE },
      work: {
        label: 'Search for pearls',
        title: 'Search a river mussel bed',
        description:
          'Gives 1 river pearl. The mussel bed rests and yields again in six to eight days if left undisturbed.',
        starts: 'started searching a river mussel bed.',
        done: 'searched a river mussel bed.',
        finished: 'That mussel bed has already been picked over.',
        seconds: 60,
        tools: {},
        bareHands: 1,
        needs: '',
        radius: PEARL_BED_SIZE.width / 2,
        height: 0.2,
        products: [
          {
            item: 'river_pearl',
            name: 'River pearl',
            nameForm: 'count',
            appearance: 'broken-stone',
            quantity: 1,
            workSeconds: 18,
            keepSeconds: null,
          },
        ],
        becomes: PEARL_EMPTY,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    PEARL_EMPTY,
    {
      name: 'disturbed mussel bed, resting',
      look: { appearance: 'pearl.empty', height: 0.14, width: PEARL_BED_SIZE.width },
      work: null,
      grows: { into: PEARL_BED, seconds: 6 * DAY, spreadSeconds: 2 * DAY },
    },
  ],
];

const SHED_ANTLER = 'shed-great-antler';
const ANTLER_RUB = 'antler-rub';
/** Shed great antlers in outer stag woods return on a 7–10 game-day growth clock,
 * using the same undisturbed growth rules as trees and clay banks.
 * docs/worlds/base/resources-and-crafting.md#building-stone-and-other-resources */
const antlerKinds = (): [string, SceneryKind][] => [
  [
    SHED_ANTLER,
    {
      name: 'shed great antler',
      // Needed so a returned antler renders cleanly after growing back from antler-rub.
      look: { appearance: 'antler.shed', ...SHED_ANTLER_SIZE },
      work: {
        label: 'Pick up antler',
        title: 'Pick up a shed great antler',
        description:
          'Gives 1 great antler. Old stags shed here again in seven to ten days if left undisturbed.',
        starts: 'started picking up a shed great antler.',
        done: 'picked up a shed great antler.',
        finished: 'That antler is already gone.',
        seconds: 30,
        tools: {},
        bareHands: 1,
        needs: '',
        radius: SHED_ANTLER_SIZE.width / 2,
        height: 0.25,
        products: [
          {
            item: 'great_antler',
            name: 'Great antler',
            nameForm: 'count',
            appearance: 'shed-antler',
            quantity: 1,
            workSeconds: 12,
            keepSeconds: null,
          },
        ],
        becomes: ANTLER_RUB,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    ANTLER_RUB,
    {
      name: 'stag rub, bare for now',
      look: { appearance: 'antler.rub', height: 0.14, width: SHED_ANTLER_SIZE.width },
      work: null,
      grows: { into: SHED_ANTLER, seconds: 7 * DAY, spreadSeconds: 3 * DAY },
    },
  ],
];

const MINE_RUBBLE = 'mine-rubble';
const MINE_TIMBER = 'mine-timber';
const EREBITE_SEAM = 'erebite-seam';
const MINE_DEEP_FACE = 'mine-deep-face';
const MINE_WORKED_OUT = 'mine-worked-out';
const GALLERY_FALL_KIND = 'gallery-fall';

/** Four layers in one place, ending in a lasting worked-out landmark.
 * `mine-deep-face` names `{ erebite_pick: 1 }` directly instead of using `picksFrom`
 * so `erebite_pick` stays at steel speed (2.5) while still being the only pick hard
 * enough to bite the deepest face.
 * docs/worlds/base/resources-and-crafting.md#the-lost-mines */
const mineKinds = (): [string, SceneryKind][] => [
  [
    MINE_RUBBLE,
    {
      name: 'collapsed mine mouth',
      look: { appearance: MINE_MOUTH_APPEARANCE, ...MINE_MOUTH },
      work: {
        label: 'Clear rubble',
        title: 'Clear a collapsed mine mouth',
        description: 'Gives 8 stone. Squared stone posts show behind the fallen rock.',
        starts: 'started clearing a collapsed mine mouth.',
        done: 'cleared the rubble from a mine mouth.',
        finished: 'That rubble is already cleared.',
        seconds: 900,
        tools: BASE_ROCK_BREAKER_SPEEDS,
        bareHands: null,
        needs: NEEDS_MAUL,
        radius: MINE_MOUTH.width / 2,
        height: 0.6,
        products: [brokenStone(8)],
        becomes: MINE_TIMBER,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    MINE_TIMBER,
    {
      name: 'fallen mine timber',
      look: { appearance: 'mine.timber', ...MINE_MOUTH },
      work: {
        label: 'Clear timber',
        title: 'Clear fallen mine timber',
        description:
          'Gives 8 wood, 2 stone and 1 bronze bar. Old seasoned props and roof stone block the doorway.',
        starts: 'started clearing fallen mine timber.',
        done: 'cleared the fallen timber from a mine mouth.',
        finished: 'That timber is already cleared.',
        seconds: 900,
        ...IRON_AND_UP,
        bareHands: null,
        radius: MINE_MOUTH.width / 2,
        height: 0.6,
        products: [
          woodSupply('Old mine timbers', 8),
          brokenStone(2),
          {
            item: 'bronze_bar',
            name: 'Scrap bronze bar',
            nameForm: 'count',
            appearance: 'broken-stone',
            quantity: 1,
            workSeconds: 24,
            keepSeconds: null,
          },
        ],
        becomes: EREBITE_SEAM,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    EREBITE_SEAM,
    {
      name: 'erebite seam',
      look: { appearance: 'mine.seam', ...MINE_MOUTH },
      work: {
        label: 'Work seam',
        title: 'Work an erebite seam',
        description: 'Gives 2 erebite ore and 2 stone. Black rock with a deep violet shine.',
        starts: 'started working an erebite seam.',
        done: 'worked out an erebite seam.',
        finished: 'That seam is already worked out.',
        seconds: 1200,
        ...STEEL_AND_UP,
        bareHands: null,
        radius: MINE_MOUTH.width / 2,
        height: 0.6,
        products: [
          {
            item: 'erebite_ore',
            name: 'Erebite ore',
            nameForm: 'mass',
            appearance: 'broken-stone',
            quantity: 2,
            workSeconds: 24,
            keepSeconds: null,
          },
          brokenStone(2),
        ],
        becomes: MINE_DEEP_FACE,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    MINE_DEEP_FACE,
    {
      name: 'deep mine face',
      look: { appearance: 'mine.deep', ...MINE_MOUTH },
      work: {
        label: 'Work deep face',
        title: 'Work a deep mine face',
        description:
          'Gives 3 erebite ore, 2 gold ore and 1 crystal. Rock harder than any steel pick can bite.',
        starts: 'started working a deep mine face.',
        done: 'worked out a deep mine face.',
        finished: 'That deep face is already worked out.',
        seconds: 1200,
        tools: { erebite_pick: 1 },
        bareHands: null,
        needs: 'You need an erebite pick.',
        radius: MINE_MOUTH.width / 2,
        height: 0.6,
        products: [
          {
            item: 'erebite_ore',
            name: 'Erebite ore',
            nameForm: 'mass',
            appearance: 'broken-stone',
            quantity: 3,
            workSeconds: 24,
            keepSeconds: null,
          },
          {
            item: 'gold_ore',
            name: 'Gold ore',
            nameForm: 'mass',
            appearance: 'broken-stone',
            quantity: 2,
            workSeconds: 24,
            keepSeconds: null,
          },
          {
            item: 'crystal',
            name: 'Crystal',
            nameForm: 'count',
            appearance: 'broken-stone',
            quantity: 1,
            workSeconds: 24,
            keepSeconds: null,
          },
        ],
        becomes: MINE_WORKED_OUT,
        falls: null,
      },
      grows: null,
    },
  ],
  [
    MINE_WORKED_OUT,
    {
      name: 'worked-out mine mouth',
      look: { appearance: 'mine.worked-out', ...MINE_MOUTH },
      work: null,
      grows: null,
    },
  ],
  [
    GALLERY_FALL_KIND,
    {
      name: 'gallery rockfall',
      look: { appearance: GALLERY_FALL_APPEARANCE, ...GALLERY_FALL },
      work: {
        label: 'Clear rockfall',
        title: 'Clear the gallery rockfall',
        description: 'Gives 6 stone and opens the passage behind it.',
        starts: 'started clearing the gallery rockfall.',
        done: 'cleared the gallery rockfall.',
        finished: 'That rockfall is already cleared.',
        seconds: 480,
        tools: BASE_ROCK_BREAKER_SPEEDS,
        bareHands: null,
        needs: NEEDS_MAUL,
        // Keep the working contact point 0.30 m in front of solid.halfX (0.75 m) so a miner's
        // reach ray from the vestibule never hits the rockfall's own sight/movement barrier.
        radius: 1.05,
        height: 0.9,
        products: [brokenStone(6)],
        becomes: CLEARED,
        falls: null,
      },
      grows: null,
      solid: {
        halfX: 0.75,
        halfZ: 2.0,
        height: 2.6,
        movement: true,
        sight: true,
        acousticTransmission: 0.05,
        material: 'stone',
      },
    },
  ],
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
    ...Object.fromEntries(ORES.map((rock) => [rock.appearance, [{ below: 1000, kind: rock.id }]])),
    'clay.bank': [{ below: 1000, kind: CLAY_BANK }],
    'bog.black-oak': [{ below: 1000, kind: BOG_BLACK_OAK }],
    'amber.bed': [{ below: 1000, kind: AMBER_BED }],
    'pearl.bed': [{ below: 1000, kind: PEARL_BED }],
    'antler.shed': [{ below: 1000, kind: SHED_ANTLER }],
    [MINE_MOUTH_APPEARANCE]: [{ below: 1000, kind: MINE_RUBBLE }],
    [GALLERY_FALL_APPEARANCE]: [{ below: 1000, kind: GALLERY_FALL_KIND }],
  } as Record<string, { below: number; kind: string | null }[]>,
  kinds: Object.fromEntries([
    ...SPECIES.flatMap(treeKinds),
    ...rockKinds(),
    ...oreKinds(),
    ...clayKinds(),
    ...blackOakKinds(),
    ...amberKinds(),
    ...pearlKinds(),
    ...antlerKinds(),
    ...mineKinds(),
  ]) as Record<string, SceneryKind>,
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
