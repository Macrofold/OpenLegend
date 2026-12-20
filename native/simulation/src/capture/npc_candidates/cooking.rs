//! Prepare ordinary cooking from visible heat and the actor's own stock.
//! The existing command preview and execution own reach, holds and effects.
use super::*;
use crate::text::JsText;
use indexmap::IndexMap;

struct RecipeChoice {
    recipe: usize,
    ingredients: IndexMap<String, String>,
}

pub(super) struct CookingChoices {
    recipes: Vec<RecipeChoice>,
    _storage: ByteReservation,
}

impl CookingChoices {
    pub(super) fn prepare(
        state: &crate::simulation::SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let choices = crate::food_preparation::choices(state, actor, None, budget)?;
        let definitions = &state.installed.retained.preparations;
        let mut count = 0usize;
        let bytes = choices
            .rows
            .iter()
            .filter_map(|choice| choice.inputs.as_ref())
            .try_fold(0usize, |total, inputs| {
                count += 1;
                total
                    .checked_add(size_of::<RecipeChoice>())?
                    .checked_add(inputs.heap_bytes()?)
            })
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let mut recipes = Vec::with_capacity(count);
        for choice in choices.rows {
            if let Some(ingredients) = choice.inputs {
                recipes.push(RecipeChoice {
                    recipe: definitions
                        .get_index_of(&choice.recipe.pin.id)
                        .ok_or(ExecutionError::Invariant)?,
                    ingredients,
                });
            }
        }
        Ok(Self {
            recipes,
            _storage: storage,
        })
    }
}

/// Index the first successful ordinary preview by installed recipe ordinal.
pub(super) struct SuccessfulCook {
    pub offer: usize,
    pub approaching: bool,
}

pub(super) struct SuccessfulCooks {
    choices: IndexMap<usize, SuccessfulCook>,
    _storage: ByteReservation,
}

impl SuccessfulCooks {
    pub(super) fn get(&self, recipe: usize) -> Option<&SuccessfulCook> {
        self.choices.get(&recipe)
    }
}

impl NpcCandidateCursor {
    /// Keep only the first available exact Cook result for a pinned recipe.
    /// Offers and bindings already own their backing; this index borrows them
    /// by ordinal while preparing learned starts in the same read.
    pub(super) fn record_successful_cook(
        &mut self,
        core: &CoreMutation<'_>,
        offer: &PreparedNpcOffer,
        approaching: bool,
    ) -> Result<(), ExecutionError> {
        if !self.learned_coverage_complete
            || !matches!(self.learned_starts.as_ref(),
                Some(RuntimeNpcLearnedStarts::Ranked(methods, _)) if !methods.is_empty())
        {
            return Ok(());
        }
        let Some(NativeCommand::Cook { definition, .. }) = offer.command.command() else {
            return Ok(());
        };
        if !core.state.physical.entities.get(&self.actor)
            .and_then(|entity| entity.actor.as_ref()).is_some_and(crate::plans::learned_start_idle)
        {
            return Ok(());
        }
        let recipe = core.state.installed.retained.preparations
            .get_index_of(&definition.id).ok_or(ExecutionError::Invariant)?;
        if self.successful_cooks.is_none() {
            self.successful_cooks = Some(SuccessfulCooks {
                choices: IndexMap::new(),
                _storage: self.budget.reserve(0)?,
            });
        }
        let index = self.successful_cooks.as_mut().ok_or(ExecutionError::Invariant)?;
        if !index.choices.contains_key(&recipe) {
            let bytes = crate::host::retained_size::map_storage::<usize, SuccessfulCook>(
                index.choices.len() + 1,
            ).ok_or(ExecutionError::Capacity)?;
            index._storage.resize(bytes)?;
            index.choices.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
            index.choices.insert(recipe, SuccessfulCook {
                offer: self.offers.len(), approaching,
            });
        }
        Ok(())
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct CookCommand<'a> {
    actor_id: &'a str,
    id: &'a str,
    #[serde(rename = "type")]
    kind: &'static str,
    heat_id: &'a str,
    preparation_id: &'a str,
    preparation_version: u64,
    preparation_digest: &'a str,
    inputs: &'a IndexMap<String, String>,
}

impl NpcCandidateCursor {
    pub(super) fn offer_cooking(
        &mut self,
        core: &mut CoreMutation<'_>,
        from: usize,
        recipe_index: usize,
        preparation_id: &str,
    ) -> Result<(), ExecutionError> {
        let Some((index, target)) = self
            .targets
            .iter()
            .enumerate()
            .skip(from)
            .find(|(_, target)| target.visible && target.heat_lit == Some(true))
        else {
            self.cooking = None;
            self.stage = Enumerate::Strike(0, 0);
            return Ok(());
        };
        if self.cooking.is_none() {
            self.cooking = Some(CookingChoices::prepare(core.state, &self.actor, &self.budget)?);
        }
        let choices = self.cooking.as_ref().ok_or(ExecutionError::Invariant)?;
        if choices.recipes.is_empty() {
            self.cooking = None;
            self.stage = Enumerate::Strike(0, 0);
            return Ok(());
        }
        let Some(choice) = choices.recipes.get(recipe_index) else {
            self.stage = Enumerate::Cook(index + 1, 0);
            return Ok(());
        };
        let (_, recipe) = core
            .state
            .installed
            .retained
            .preparations
            .get_index(choice.recipe)
            .ok_or(ExecutionError::Invariant)?;
        self.stage = Enumerate::Cook(index, recipe_index + 1);
        let body = target.body;
        let input = CookCommand {
            actor_id: &self.actor,
            id: preparation_id,
            kind: "cook",
            heat_id: &target.id,
            preparation_id: &recipe.pin.id,
            preparation_version: recipe.pin.version,
            preparation_digest: &recipe.pin.digest,
            inputs: &choice.ingredients,
        };
        let map =
            crate::host::retained_size::map_storage::<String, String>(choice.ingredients.len())
                .ok_or(ExecutionError::Capacity)?;
        let (command, guard) =
            self.bind_offer(preparation_id, None, &input, 8, map, |envelope| {
                Ok(NativeCommand::Cook {
                    envelope,
                    heat_id: target.id.clone(),
                    definition: recipe.pin.clone(),
                    inputs: choice.ingredients.clone(),
                })
            })?;
        let _digest = self.budget.reserve(64)?;
        let digest = crate::encoding::sha256_hex(command.source_encoding().as_bytes());
        let id = self.id(&["cook-", &digest])?;
        self.start(
            core,
            id,
            NpcOfferMeaning::Cook { body },
            command,
            guard,
            WorkTransitionMode::Replace,
        )
    }

    pub(super) fn describe_cooking(
        &self,
        core: &CoreMutation<'_>,
        offer: &mut PreparedNpcOffer,
    ) -> Result<(), ExecutionError> {
        let NpcOfferMeaning::Cook { body } = offer.meaning else {
            return Ok(());
        };
        let Some(NativeCommand::Cook { definition, .. }) = offer.command.command() else {
            return Err(ExecutionError::Invariant);
        };
        let recipe = &core
            .state
            .installed
            .retained
            .preparations
            .get(&definition.id)
            .ok_or(ExecutionError::Invariant)?
            .definition;
        let heat = self
            .description_context
            .as_ref()
            .and_then(|context| context.observed_name(body))
            .ok_or(ExecutionError::Invariant)?;
        let mut custody = self.budget.reserve(super::casting::text_bound([
            &recipe.name,
            heat,
            &recipe.description,
        ])?)?;
        let description = JsText::concat(&[
            &recipe.name,
            &" at ".into(),
            heat,
            &". ".into(),
            &recipe.description,
        ]);
        custody.resize(description.storage_bytes())?;
        offer._storage.merge(custody)?;
        offer.description = Some(description);
        Ok(())
    }
}
