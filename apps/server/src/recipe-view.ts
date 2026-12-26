import {
  craftCatalogueCategory,
  itemIllustration,
  manufactureInputQuantities,
  recipeFamily,
  selectedItemFacts,
  type RecipeDefinition,
  type WorldState,
} from '@open-legend/domain';
import type { RecipeDetailsView, RecipeView } from '@open-legend/protocol';

/** One complete public row. It holds no count, so the same row serves everyone who knows the
 * method and the client joins it with what its own person carries. */
export function authoredRecipeView(world: WorldState, recipe: RecipeDefinition): RecipeView {
  return {
    id: recipe.id,
    ...recipeDetailsView(world, recipe),
    origin: 'authored',
    provenance: 'Known authored method; learned through an admitted disclosure.',
  };
}

/** Exact method facts, without inventor identity, private history or dependency closure. */
export function recipeDetailsView(world: WorldState, recipe: RecipeDefinition): RecipeDetailsView {
  const family =
    recipe.source.kind === 'family'
      ? recipeFamily(world, recipe.source.candidate.family.id)
      : undefined;
  const { station, variant } =
    recipe.source.kind === 'fixed-transform'
      ? recipe.source.definition
      : { station: null, variant: undefined };
  const item = (definitionId: string) => world.itemDefinitions[definitionId]!;
  const facts = recipe.outputs.flatMap(({ definition }) =>
    selectedItemFacts(world, item(definition.id)),
  );
  return {
    name: recipe.name,
    category: craftCatalogueCategory(world, recipe),
    description: recipe.description,
    outputs: recipe.outputs.map(({ port, definition, quantity }) => {
      const { name, icon, equipment, description } = item(definition.id);
      return {
        definitionId: definition.id,
        port,
        quantity,
        name,
        icon,
        art: itemIllustration(world, definition.id),
        ...(equipment ? { equipmentPorts: [...equipment.ports] } : {}),
        description,
      };
    }),
    // What the finished item does comes first. Other methods keep their family's own facts.
    facts: facts.length ? facts : recipe.facts,
    limitations: family ? [family.definition.limitation] : [],
    family: family?.definition.name ?? 'Material transformation',
    ingredients: [...manufactureInputQuantities(recipe)].map(([definitionId, quantity]) => ({
      definitionId,
      name: item(definitionId).name,
      icon: item(definitionId).icon,
      art: itemIllustration(world, definitionId),
      quantity,
    })),
    retainedTools: recipe.retainedTools.map(({ role, quantity, allowedDefinitions }) => ({
      role,
      quantity,
      choices: allowedDefinitions.map(({ id }) => ({ definitionId: id, name: item(id).name })),
    })),
    ...(station === null ? {} : { station: stationView(world, station) }),
    ...(variant ? { variant } : {}),
    workSeconds: recipe.workSeconds,
  };
}

function stationView(world: WorldState, kind: string): NonNullable<RecipeDetailsView['station']> {
  const piece = Object.values(world.hearthDefinitions ?? {}).find(
    ({ station }) => station?.kind === kind,
  );
  if (!piece?.appearance) throw new Error('A method needs a piece that nobody can build here.');
  return { kind, name: piece.name, appearance: piece.appearance };
}
