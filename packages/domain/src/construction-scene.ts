import { validateMaterialContributionPolicy } from './construction-contributions.js';
import { orderedRecordGet, orderedRecordSet } from './ordered-record.js';
import { hasRecordFields, isSafeRecordId } from './records.js';
import { finitePoint, resolveSupport } from '@open-legend/spatial';
import { draftWorld } from './draft.js';
import { definitionPin } from './world-modules.js';
import { sameDefinitionPin, isDefinitionPin } from './state-owners.js';
import { emit, finish, outcome, canonicalJson } from './events.js';
import type { Transition, WorldState } from './types.js';
import { activityHostForCommand } from './activity-hosts.js';
import { validateDailyRain } from './rain.js';
import { spatialMap } from './spatial-state.js';
import { CONSTRUCTION_CAMP_MESSAGES, type ConstructionCampDraft } from './assembly-types.js';
import { assemblyCoverProfile } from './assembly-cover.js';
import { boundaryPostSlot } from './boundary-phase.js';

/** Both authored item references and their installed pins use the same layout shape. */
export function isConstructionCampDraft<Material>(
  value: unknown,
  material: (value: unknown) => value is Material,
): value is ConstructionCampDraft<Material> {
  const text = (value: unknown) => typeof value === 'string' && value.trim().length > 0;
  return (
    hasRecordFields(value, [
      'id',
      'version',
      'name',
      'description',
      'icon',
      'messages',
      'roof',
      'boundary',
    ]) &&
    isSafeRecordId(value.id) &&
    typeof value.version === 'number' &&
    Number.isSafeInteger(value.version) &&
    value.version > 0 &&
    text(value.name) &&
    text(value.description) &&
    isSafeRecordId(value.icon) &&
    hasRecordFields(value.messages, CONSTRUCTION_CAMP_MESSAGES) &&
    Object.values(value.messages).every(
      (message) =>
        hasRecordFields(message, ['code', 'message']) &&
        isSafeRecordId(message.code) &&
        text(message.message),
    ) &&
    hasRecordFields(value.roof, ['arrangementId', 'post', 'covering', 'binding']) &&
    isSafeRecordId(value.roof.arrangementId) &&
    material(value.roof.post) &&
    material(value.roof.covering) &&
    material(value.roof.binding) &&
    hasRecordFields(value.boundary, ['actionLabel', 'outline', 'gateStart']) &&
    text(value.boundary.actionLabel) &&
    Array.isArray(value.boundary.outline) &&
    value.boundary.outline.every(
      (slot: unknown) =>
        Array.isArray(slot) && slot.length === 2 && slot.every(Number.isSafeInteger),
    ) &&
    typeof value.boundary.gateStart === 'number' &&
    Number.isSafeInteger(value.boundary.gateStart) &&
    value.boundary.gateStart >= 0 &&
    value.boundary.gateStart < value.boundary.outline.length
  );
}

export function constructionProfile(world: WorldState) {
  const profile = world.constructionProfile;
  if (!profile) return undefined;
  if (!activityHostForCommand(world, 'assemble')) return undefined;
  if (!isDefinitionPin(profile.family))
    throw new Error('The construction selection needs an exact family definition.');
  const family = world.assemblyFamilies?.[profile.family.id];
  if (
    !family ||
    family.implementation !== 'four-corner-flexible-bays' ||
    !sameDefinitionPin(profile.family, definitionPin(family))
  )
    throw new Error('The selected construction family is missing or changed.');
  return { profile, family };
}
export function boundaryConstructionProfile(world: WorldState) {
  const profile = world.constructionProfile;
  if (!profile || profile.boundary === undefined || !activityHostForCommand(world, 'assemble'))
    return;
  if (!isDefinitionPin(profile.boundary))
    throw new Error('The selected boundary needs an exact family definition.');
  const family = world.assemblyFamilies?.[profile.boundary.id];
  if (
    !family ||
    family.implementation !== 'grounded-panel-boundary' ||
    !sameDefinitionPin(profile.boundary, definitionPin(family))
  )
    throw new Error('The selected boundary family is missing or changed.');
  return { profile, family };
}
export function constructionShowerText(text: string, seconds: number): string {
  return text.replaceAll('{minutes}', String(seconds / 60));
}

function validateCampDraft(
  world: WorldState,
  selected: NonNullable<ReturnType<typeof constructionProfile>>,
  boundary: ReturnType<typeof boundaryConstructionProfile>,
  camp: ConstructionCampDraft,
): void {
  if (!boundary || !isConstructionCampDraft(camp, isDefinitionPin))
    throw new Error('The camp draft needs the selected boundary and exact material definitions.');
  const { family } = selected;
  const { arrangementId, ...materials } = camp.roof;
  const layout = family.arrangements.find((arrangement) => arrangement.id === arrangementId);
  if (!layout) throw new Error('The camp draft needs a supported roof arrangement.');
  for (const [part, pin] of Object.entries(materials)) {
    const item = world.itemDefinitions[pin.id];
    const rule = item?.assemblyMaterial;
    if (
      !item ||
      !sameDefinitionPin(pin, definitionPin(item)) ||
      rule?.familyId !== family.id ||
      rule.role !== (part === 'covering' ? 'cover' : part) ||
      (rule.role === 'post' && layout.rowHeights.some((height) => height !== rule.postHeight)) ||
      (rule.role === 'cover' && !assemblyCoverProfile(family, rule.coverProfile))
    )
      throw new Error('A camp draft material is unavailable for its selected role.');
  }
  const { outline, gateStart } = camp.boundary;
  const { sections } = boundary.family.limits;
  if (outline.length > sections) throw new Error('The camp draft has too many sections.');
  const step = (index: number) => {
    const [x, z] = outline[index % outline.length]!;
    const [nextX, nextZ] = outline[(index + 1) % outline.length]!;
    return [nextX - x, nextZ - z] as const;
  };
  const gate = step(gateStart);
  const parking = step(gateStart + 1);
  const area = outline.reduce((sum, [x, z], index) => {
    const [nextX, nextZ] = outline[(index + 1) % outline.length]!;
    return sum + x * nextZ - z * nextX;
  }, 0);
  if (
    area <= 0 ||
    new Set(outline.map(([x, z]) => boundaryPostSlot(x, z))).size !== outline.length ||
    outline.some(([x, z], index) => {
      const [dx, dz] = step(index);
      return Math.max(Math.abs(x), Math.abs(z)) > sections || Math.abs(dx) + Math.abs(dz) !== 1;
    }) ||
    gate[0] !== parking[0] ||
    gate[1] !== parking[1]
  )
    throw new Error(
      'The camp draft needs a closed boundary with a straight gate and parking pair.',
    );
}

/** Saved authored configuration must resolve before projection or any effects. */
export function validateConstructionProfile(world: WorldState): void {
  validateDailyRain(world);
  const selected = constructionProfile(world);
  if (world.constructionProfile && !selected)
    throw new Error('The selected construction profile needs an installed construction activity.');
  if (!selected) return;
  const boundary = boundaryConstructionProfile(world);
  const camp = selected.profile.campDraft;
  if (camp !== undefined) validateCampDraft(world, selected, boundary, camp);
  const { suggested, shower } = selected.profile;
  const placeIds = selected.profile.suggestionPlaceIds;
  if (
    placeIds !== undefined &&
    (!Array.isArray(placeIds) ||
      new Set(placeIds).size !== placeIds.length ||
      placeIds.some((id) => !isSafeRecordId(id) || !world.places[id]))
  )
    throw new Error('A suggested building place is unavailable.');
  if (selected.profile.materialContributions !== undefined)
    validateMaterialContributionPolicy(selected.profile.materialContributions);
  if (
    !finitePoint(suggested) ||
    typeof suggested.surfaceId !== 'string' ||
    !resolveSupport(spatialMap(world), suggested, suggested.surfaceId)
  )
    throw new Error('The suggested construction place has no supported surface.');
  if (
    shower &&
    (!shower.site ||
      ![
        shower.site.minX,
        shower.site.maxX,
        shower.site.minZ,
        shower.site.maxZ,
        shower.seconds,
        shower.intensity,
      ].every(Number.isFinite) ||
      shower.site.minX >= shower.site.maxX ||
      shower.site.minZ >= shower.site.maxZ ||
      shower.seconds <= 0 ||
      shower.intensity < 0 ||
      shower.intensity > 1 ||
      [
        shower.startText,
        shower.resultText,
        shower.actionLabel,
        shower.remainingText,
        shower.endedText,
      ].some((text) => typeof text !== 'string' || !text.trim() || text.length > 2000))
  )
    throw new Error('The selected construction shower is invalid.');
}

/** Reusable finite weather cue; its bounds, timing and meaning are authored inputs. */
export function beginConstructionShower(original: WorldState, id: string): Transition {
  const digest = canonicalJson({ type: 'construction-shower', id }),
    prior = orderedRecordGet(original.commandReceipts, id);
  if (prior)
    return {
      world: original,
      events: [],
      outcome:
        prior.digest === digest
          ? prior.outcome
          : outcome(false, 'idempotency-conflict', 'This request identity was already used.'),
    };
  const selected = constructionProfile(original);
  const cue = selected?.profile.shower;
  if (!selected || !cue)
    return {
      world: original,
      events: [],
      outcome: outcome(
        false,
        'scene-unavailable',
        'This authored comparison scene is unavailable.',
      ),
    };
  validateConstructionProfile(original);
  if (original.finiteRain && original.finiteRain.endsAt > original.simTime)
    return {
      world: original,
      events: [],
      outcome: outcome(false, 'rain-active', 'The finite shower is already running.'),
    };
  const world = draftWorld(original),
    events: Transition['events'] = [];
  world.finiteRain = {
    family: definitionPin(selected.family),
    ...cue.site,
    startsAt: world.simTime,
    endsAt: world.simTime + cue.seconds,
    intensity: cue.intensity,
  };
  emit(
    world,
    events,
    'weather-cue',
    constructionShowerText(cue.startText, cue.seconds),
    undefined,
    undefined,
    { endsAt: world.finiteRain.endsAt },
    'system',
  );
  const result = outcome(
    true,
    'shower-started',
    constructionShowerText(cue.resultText, cue.seconds),
  );
  orderedRecordSet(world.commandReceipts, id, { digest, outcome: result });
  return finish(world, events, result);
}
