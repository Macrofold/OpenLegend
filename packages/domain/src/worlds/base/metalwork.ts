/** Metal gear is one table of metals and shapes, not a hundred rows that have to agree.
 *
 * `config/first-playable/metalwork.yaml` holds the metals, the shapes and which metal makes
 * which shape. This module turns each pair into the same rows that `resources.yaml` and
 * `recipes.yaml` use, and the generator joins them before the ordinary compilers check
 * everything. It runs only while the generated files are made, so it must not import the
 * initializer or a generated bundle.
 *
 * - A shape names a number for each metal that makes it. A missing or unused one is refused,
 *   so adding a metal can't leave a sword without damage.
 * - A shape whose bars would melt down to nothing has no melting method.
 * docs/projects/resources-and-crafting-tech-design.md#gear-from-one-table */
import { namePhrase } from '@open-legend/language';
import { hasRecordFields } from '../../records.js';
import type { CraftCataloguePolicy } from '../../craft-catalogue.js';
import arms from './config/armament-manufacture.json' with { type: 'json' };

interface Input {
  role: string;
  item: string;
  quantity: number;
}
interface Working {
  station: string;
  inputs: Input[];
  tools: Array<{ role: string; quantity: number; allowedItems: string[] }>;
}
interface Metal {
  id: string;
  name: string;
  description: string;
  bar: string;
  working: string;
  toolSpeed: number | null;
  armorStops: number | null;
  shield: { reduction: number; coverageDegrees: number } | null;
  pace: number;
  weight: number;
  makes: string[];
}
type ByMetal = Record<string, number>;
interface Shape {
  id: string;
  name: string;
  /** The name of several, where the method makes more than one. */
  listName?: string;
  plural?: true;
  description: string;
  category: string;
  icon: string;
  bars: number;
  inputs: Input[];
  makes?: number;
  workSeconds: number;
  packingLoad: number;
  properties: string[];
  /** Does a job on the map, where trees and rocks look up its metal's speed. */
  tool?: true;
  ports?: string[];
  melee?: Record<'windupSeconds' | 'recoverySeconds', number> & Record<string, number>;
  damage?: ByMetal;
  armor?: { covers: string[]; share: number };
  shield?: true;
  arrowDamage?: ByMetal;
}
interface Metalwork {
  working: Record<string, Working>;
  melting: Omit<Working, 'tools'> & { workSeconds: number; category: string; description: string };
  metals: Metal[];
  shapes: Shape[];
}
/** What the trees and rocks need to know about a finished tool. A metal without a speed makes
 * no axe or pick, only knives, whose small jobs take one time in every metal. */
export interface MetalGear {
  item: string;
  shape: string;
  toolSpeed: number | null;
}
export interface MetalworkRows {
  items: unknown[];
  methods: unknown[];
  rules: CraftCataloguePolicy['rules'];
  gear: MetalGear[];
  /** Each shape's items, in the order of the metals. */
  byShape: Map<string, string[]>;
}
/** Spells out `metal:axe` in an authored list as the axe of every metal that makes one, or a row
 * whose `definition` is `metal:axe` as one row for each. A new metal then joins every job that
 * its tools can do. */
export function everyMetal(value: unknown, byShape: MetalworkRows['byShape']): unknown {
  const items = (name: unknown) => {
    if (typeof name !== 'string' || !name.startsWith('metal:')) return null;
    const found = byShape.get(name.slice('metal:'.length));
    if (!found) throw new Error(`No metal makes this shape: ${name}.`);
    return found;
  };
  if (Array.isArray(value))
    return value.flatMap((entry: unknown): unknown[] => {
      const row = entry as { definition?: unknown } | null;
      return (
        items(entry) ??
        items(row?.definition)?.map((definition) => ({ ...row, definition })) ?? [
          everyMetal(entry, byShape),
        ]
      );
    });
  if (!value || typeof value !== 'object') return value;
  return Object.fromEntries(
    Object.entries(value).map(([key, entry]) => [key, everyMetal(entry, byShape)]),
  );
}

const METAL_FIELDS = [
  'id',
  'name',
  'description',
  'bar',
  'working',
  'toolSpeed',
  'armorStops',
  'shield',
  'pace',
  'weight',
  'makes',
];
const SHAPE_FIELDS = [
  'id',
  'name',
  'description',
  'category',
  'icon',
  'bars',
  'inputs',
  'workSeconds',
  'packingLoad',
  'properties',
];
const SHAPE_USES = [
  'listName',
  'plural',
  'tool',
  'makes',
  'ports',
  'melee',
  'damage',
  'armor',
  'shield',
  'arrowDamage',
];

function checked(value: unknown): Metalwork {
  if (
    !hasRecordFields(value, ['working', 'melting', 'metals', 'shapes']) ||
    !Array.isArray(value.metals) ||
    !Array.isArray(value.shapes) ||
    !value.metals.every((metal) => hasRecordFields(metal, METAL_FIELDS)) ||
    !value.shapes.every((shape) => hasRecordFields(shape, SHAPE_FIELDS, SHAPE_USES))
  )
    throw new Error('Invalid authored metalwork table.');
  const table = value as unknown as Metalwork;
  for (const metal of table.metals)
    for (const id of metal.makes)
      if (!table.shapes.some((shape) => shape.id === id))
        throw new Error(`${metal.name} makes an unknown shape: ${id}.`);
  for (const shape of table.shapes)
    for (const numbers of [shape.damage, shape.arrowDamage]) {
      const makers = table.metals.filter((metal) => metal.makes.includes(shape.id));
      if (
        numbers &&
        (Object.keys(numbers).length !== makers.length ||
          makers.some((metal) => !Object.hasOwn(numbers, metal.id)))
      )
        throw new Error(`${shape.name} needs one damage for each metal that makes it.`);
    }
  return table;
}
function selected<T>(value: T | null | undefined, metal: Metal, shape: Shape): T {
  if (value === null || value === undefined)
    throw new Error(`${metal.name} can't make this shape: ${shape.name}.`);
  return value;
}
const slug = (id: string) => id.replaceAll('_', '-');

function item(metal: Metal, shape: Shape, id: string) {
  const { melee, damage, armor, arrowDamage } = shape;
  return {
    id,
    revision: 1,
    version: 1,
    name: `${metal.name} ${shape.name.toLowerCase()}`,
    ...(shape.plural ? { nameForm: 'plural' } : {}),
    description: `${shape.description} ${metal.description}`,
    icon: shape.icon,
    portable: true,
    packingLoad: Math.max(1, Math.round(shape.packingLoad * metal.weight)),
    properties: shape.properties,
    ...(shape.ports
      ? {
          equipment: {
            ports: shape.ports,
            uses: [...(melee ? ['melee'] : []), ...(shape.shield ? ['guard'] : [])],
          },
        }
      : {}),
    ...(melee
      ? {
          melee: {
            ...melee,
            damage: damage?.[metal.id],
            windupSeconds: melee.windupSeconds * metal.pace,
            recoverySeconds: melee.recoverySeconds * metal.pace,
          },
        }
      : {}),
    ...(armor ? { armor: { ...armor, stops: selected(metal.armorStops, metal, shape) } } : {}),
    ...(shape.shield
      ? { contactDefense: { ...selected(metal.shield, metal, shape), ...arms.guard } }
      : {}),
    // Without the last field an arrow counts as a blunt shot.
    ...(arrowDamage
      ? { ammunition: { kind: 'arrow', damageBonus: arrowDamage[metal.id], penetrationPerHarm: 1 } }
      : {}),
  };
}

/** Pure: the same table always gives the same rows, metal by metal within each shape. */
export function expandMetalwork(value: unknown): MetalworkRows {
  const { working, melting, metals, shapes } = checked(value);
  const byShape: MetalworkRows['byShape'] = new Map(
    shapes.map((shape) => [
      shape.id,
      metals
        .filter((metal) => metal.makes.includes(shape.id))
        .map((metal) => `${metal.id}_${shape.id}`),
    ]),
  );
  const rows: MetalworkRows = { items: [], methods: [], rules: [], gear: [], byShape };
  const method = (id: string, category: string, row: object) => {
    rows.methods.push({
      id,
      revision: 1,
      kind: 'fixed-transform',
      implementation: 'finite-material-transform',
      learning: 'authored-player',
      ...row,
    });
    rows.rules.push({ categoryId: category, kind: 'transform', id });
  };
  for (const shape of shapes)
    for (const [order, metal] of metals.entries()) {
      if (!metal.makes.includes(shape.id)) continue;
      const id = `${metal.id}_${shape.id}`;
      const product = item(metal, shape, id);
      const how = selected(working[metal.working], metal, shape);
      const made = shape.listName ?? shape.name;
      rows.items.push(product);
      if (shape.tool) rows.gear.push({ item: id, shape: shape.id, toolSpeed: metal.toolSpeed });
      method(`base:make-${slug(id)}`, shape.category, {
        label: `Make ${namePhrase(
          shape.listName
            ? { name: `${metal.name} ${made.toLowerCase()}`, nameForm: 'plural' }
            : (product as { name: string; nameForm?: 'plural' }),
          'indefinite',
        )}`,
        description: product.description,
        workSeconds: shape.workSeconds,
        inputs: [
          { role: 'bars', item: metal.bar, quantity: shape.bars },
          ...shape.inputs,
          ...how.inputs,
        ],
        retainedTools: everyMetal(how.tools, byShape),
        outputs: [{ port: slug(shape.id), item: id, quantity: shape.makes ?? 1 }],
        station: how.station,
        variant: {
          shape: shape.id,
          shapeName: made,
          material: metal.id,
          materialName: metal.name,
          order,
        },
      });
      // An arrow is a part of one bar, and a knife is a single one.
      const returned = Math.floor(shape.bars / 2 / (shape.makes ?? 1));
      if (returned > 0)
        method(`base:melt-${slug(id)}`, melting.category, {
          label: `Melt ${namePhrase(product as { name: string; nameForm?: 'plural' }, 'indefinite')}`,
          description: melting.description,
          workSeconds: melting.workSeconds,
          inputs: [{ role: 'gear', item: id, quantity: 1 }, ...melting.inputs],
          retainedTools: [],
          outputs: [{ port: 'bars', item: metal.bar, quantity: returned }],
          station: melting.station,
        });
    }
  return rows;
}
