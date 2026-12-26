/** The numbers a player chooses by when deciding what to make.
 *
 * - They are read from the finished item and from the trees and rocks a tool works on, so
 *   they can't disagree with what the item does. Nothing here is saved with a method.
 * - The crafting list puts facts with the same label side by side, for the same piece in
 *   another metal and for what the player wears now. So one kind of thing always has the
 *   same labels and units, and a value is one plain number wherever it can be.
 */
import type { RecipeFact } from '../../invention-families.js';
import type { ItemDefinition } from '../../types.js';
import { BASE_AXE_SPEEDS, BASE_ROCK_BREAKER_SPEEDS } from './natural-resources.js';

/** In the order a sentence names them. */
const BODY_PARTS: ReadonlyArray<readonly [name: string, regions: readonly string[]]> = [
  ['head', ['head']],
  ['neck', ['neck']],
  ['chest', ['upper-torso']],
  ['belly', ['lower-torso']],
  ['hips', ['pelvis']],
  ['arms', ['left-upper-arm', 'right-upper-arm', 'left-forearm', 'right-forearm']],
  ['hands', ['left-hand', 'right-hand']],
  ['legs', ['left-thigh', 'right-thigh', 'left-lower-leg', 'right-lower-leg']],
  ['feet', ['left-foot', 'right-foot']],
];
function coveredParts(covers: readonly string[]): string {
  const names = BODY_PARTS.filter(([, regions]) =>
    regions.some((region) => covers.includes(region)),
  ).map(([name]) => name);
  const text =
    names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names.at(-1)}` : (names[0] ?? '');
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function baseItemFacts(item: ItemDefinition): RecipeFact[] {
  const facts: RecipeFact[] = [];
  const add = (id: string, label: string, value: number | string | undefined, unit = '') => {
    if (value === undefined) return;
    const text = typeof value === 'number' ? String(Math.round(value * 100) / 100) : value;
    facts.push({ id, label, value: text, unit });
  };
  const speed = (speeds: Readonly<Record<string, number>>) =>
    Object.hasOwn(speeds, item.id) ? speeds[item.id] : undefined;
  add('cutting-speed', 'Tree cutting speed', speed(BASE_AXE_SPEEDS));
  add('mining-speed', 'Rock breaking speed', speed(BASE_ROCK_BREAKER_SPEEDS));
  const weapon = item.melee ?? item.rangedWeapon;
  if (weapon) {
    add('damage', 'Damage', weapon.damage);
    add('chance', 'Chance to hit', weapon.accuracy * 100, '%');
    add('reach', 'Reach', weapon.range, 'm');
  }
  if (item.melee) {
    const { windupSeconds, recoverySeconds } = item.melee;
    add('blow-time', 'Time for each blow', windupSeconds + recoverySeconds, 'game seconds');
  }
  add('shoots', 'Shoots', item.rangedWeapon?.ammunitionKind);
  if (item.ammunition) add('damage-bonus', 'Added damage', item.ammunition.damageBonus);
  if (item.armor) {
    add('stops', 'Damage stopped', item.armor.stops);
    add('covers', 'Protects', coveredParts(item.armor.covers));
  }
  if (item.contactDefense) {
    add('guard', 'Guarded damage stopped', item.contactDefense.reduction * 100, '%');
    add('guard-width', 'Guard width', item.contactDefense.coverageDegrees, 'degrees');
  }
  if (item.container) add('capacity', 'Holds', item.container.capacity);
  return facts;
}
