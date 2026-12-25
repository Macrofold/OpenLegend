import { recipeMechanicalPin } from '../../invention-families.js';
import type { RecipeDefinition, WorldState } from '../../types.js';

/** A physical note that teaches one installed method through Learn this method.
 * Making the item definition places nothing and grants no knowledge.
 * docs/worlds/base/rewarding-expeditions.md#rewards-worth-using */
export function installMethodRecord(
  world: WorldState,
  record: { id: string; name: string; description: string },
  recipe: RecipeDefinition,
): string {
  world.itemDefinitions[record.id] = {
    ...record,
    version: 1,
    portable: true,
    packingLoad: 1,
    properties: [],
    recipeRecord: { method: recipeMechanicalPin(recipe), disclosure: 'method' },
    mechanismFields: { story_importance: { story_importance: 8 } },
  };
  return record.id;
}
