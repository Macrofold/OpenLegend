import type { BuildingPartRole, FramedBuildingFamily } from '../../building-types.js';
import { BUILDING_PART_ROLES } from '../../building-types.js';
import type { WorldState } from '../../types.js';
import { definitionPin } from '../../world-modules.js';

/** Construction YAML owns content; only exact installed definitions enter a game. */
export interface BaseBuildingConfiguration {
  family: Omit<FramedBuildingFamily, 'roles'> & { roles: Record<BuildingPartRole, string> };
}

export function installBaseBuilding(world: WorldState, source: BaseBuildingConfiguration): void {
  const { roles, ...core } = source.family;
  const material = (role: BuildingPartRole) => {
    const definition = world.itemDefinitions[roles[role]];
    if (!definition) throw new Error('An authored building part needs an installed item.');
    return [role, definitionPin(definition)] as const;
  };
  world.assemblyFamilies![core.id] = {
    ...structuredClone(core),
    roles: Object.fromEntries(
      BUILDING_PART_ROLES.map(material),
    ) as FramedBuildingFamily['roles'],
  };
}
