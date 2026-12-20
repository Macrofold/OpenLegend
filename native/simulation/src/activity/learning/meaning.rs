//! Recall captures only the actor's own executable learned meanings. Exact
//! support and private words remain bound to the captured native source.
use super::invocation::{
    LEARNED_ACTIVITY_COPY, LearnedSequence, LearnedSequenceSource, speech_leaf,
};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::simulation::SimulationState;
use crate::text::JsText;
use crate::work::{WorkError, WorkMeters, WorkUnit};
use serde::{Deserialize, Serialize};
use std::{mem::size_of, sync::Arc};

/// Describe only an already admitted meal start's exact selected roles. The
/// caller supplies the observer's permitted heat label from the ordinary
/// cooking offer. Ingredient lookups check the actor's accessible inventory by
/// exact item ID and never rescan stock or select alternative lots.
pub(super) fn describe_selected_meal(
    state: &SimulationState,
    actor: &str,
    meal: &super::meal::Meal<'_>,
    bindings: &SqlCell,
    (heat, approaching): (&JsText, bool),
    budget: &ByteBudget,
) -> Result<(JsText, ByteReservation), ExecutionError> {
    let group = state.installed.work_policy.policy().group;
    let _meter = budget.reserve(WorkMeters::heap_bound(group)?)?;
    let mut meter = WorkMeters::new(group)?;
    let token = meter.begin(group)?;
    let mut words = MeaningWriter::new(&mut meter, budget)?;
    words.literal(" Selected heat: ")?;
    words.text(heat)?;
    if approaching {
        words.literal(" (move closer first)")?;
    }
    words.literal(". Selected ingredients: ")?;
    let recipe = &meal.cook.recipe.definition;
    for (index, ingredient) in recipe.inputs.iter().enumerate() {
        if index > 0 {
            words.literal(", ")?;
        }
        let role = meal
            .cook
            .ingredient_role(&ingredient.role)
            .ok_or(ExecutionError::Invariant)?;
        let lot = bindings
            .get(role)
            .and_then(SqlCell::as_str)
            .ok_or(ExecutionError::Invariant)?;
        let selected =
            crate::install::owned_by(&state.physical, &state.installed.retained, actor, lot)?
                .filter(|item| item.definition_id == ingredient.definition_id)
                .ok_or(ExecutionError::Invariant)?;
        if recipe.inputs.len() > 1 {
            words.literal(&ingredient.role)?;
            words.literal(": ")?;
        }
        words.literal(&ingredient.quantity.to_string())?;
        words.literal(" × ")?;
        words.text(&selected.named.name)?;
        words.literal(" (from carried stack of ")?;
        words.literal(&selected.quantity.to_string())?;
        words.literal(")")?;
    }
    words.literal(". ")?;
    words.preparation_cost(recipe.work_seconds)?;
    words.literal(".")?;
    let result = words.finish()?;
    meter.finish(token)?;
    Ok(result)
}

/// One actor's acquired method ID and exact model-visible meaning revision.
/// The actor, world, timeline and embedding model belong to the index scope.
/// The revision identifies text and grants no knowledge or execution authority.
#[derive(Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct LearnedMethodRef {
    pub method: String,
    pub revision: String,
}

pub struct LearnedMethodCandidate {
    pub reference: LearnedMethodRef,
    pub description: JsText,
    pub(crate) source: LearnedSequenceSource,
    _storage: ByteReservation,
}

pub struct LearnedMethodCollection {
    pub candidates: Vec<Arc<LearnedMethodCandidate>>,
    pub incomplete: bool,
    _storage: ByteReservation,
}

/// Capture the supported personal library, or just the selected exact revisions
/// for an index dispatch, without inspecting past action rows or running physical
/// previews. Each Arc owns its private source proof and complete English text.
/// If the bounded native read cannot finish, leave the optional method set
/// empty and report incomplete coverage.
pub(crate) fn capture_learned_methods(
    state: &SimulationState,
    actor: &str,
    selected: Option<&[LearnedMethodRef]>,
    budget: &ByteBudget,
) -> Result<LearnedMethodCollection, ExecutionError> {
    match collect(state, actor, selected, budget) {
        Ok(collection) => Ok(collection),
        Err(
            ExecutionError::Capacity
            | ExecutionError::Work(
                WorkError::Contract(_) | WorkError::Capacity | WorkError::Unavailable(_),
            ),
        ) => Ok(LearnedMethodCollection {
            candidates: Vec::new(),
            incomplete: true,
            _storage: budget.reserve(0)?,
        }),
        Err(error) => Err(error),
    }
}

fn collect(
    state: &SimulationState,
    actor: &str,
    selected: Option<&[LearnedMethodRef]>,
    budget: &ByteBudget,
) -> Result<LearnedMethodCollection, ExecutionError> {
    let count = state
        .activity
        .library
        .acquisitions
        .get(actor)
        .map_or(0, |owner| owner.len());
    let count = selected.map_or(count, |references| count.min(references.len()));
    let storage = budget.reserve(
        count
            .checked_mul(size_of::<Arc<LearnedMethodCandidate>>())
            .ok_or(ExecutionError::Capacity)?,
    )?;
    let mut candidates = Vec::with_capacity(count);
    super::read::visit_current_metered(state, actor, selected, budget, |method, acquired, meter| {
        let Some(sequence) = LearnedSequence::from_current(method, acquired, &state.installed)
        else {
            return Ok(());
        };
        let (description, mut storage) = describe(&sequence, state, meter, budget)?;
        let bytes = description
            .storage_bytes()
            .checked_add(size_of::<LearnedMethodCandidate>() + 2 * size_of::<usize>())
            .and_then(|bytes| bytes.checked_add(sequence.id().len() + 64))
            .ok_or(ExecutionError::Capacity)?;
        // This reservation owns the public reference and description, while the
        // source separately funds the exact actor/support revision it retains.
        meter.charge(&[(
            WorkUnit::RetainedBytes,
            bytes as u64 + 128 + actor.len() as u64 + sequence.id().len() as u64,
        )])?;
        storage.resize(bytes)?;
        let source = sequence.hold_source(budget)?;
        // A withdrawn source cannot sponsor a later acquisition of the
        // same words. A new support proof gets a distinct index attempt,
        // while reinforcement of the current proof leaves the key stable.
        let revision = crate::encoding::json_record_digest(&(&description, &source.support))
            .map_err(|_| ExecutionError::Invariant)?;
        if selected.is_some_and(|references| {
            !references.iter().any(|reference| {
                reference.method == sequence.id() && reference.revision == revision
            })
        }) {
            return Ok(());
        }
        candidates.push(Arc::new(LearnedMethodCandidate {
            reference: LearnedMethodRef {
                method: sequence.id().to_owned(),
                revision,
            },
            description,
            source,
            _storage: storage,
        }));
        Ok(())
    })?;
    Ok(LearnedMethodCollection {
        candidates,
        incomplete: false,
        _storage: storage,
    })
}

/// Compose a compact English sequence from admitted learned facts. Unlike the
/// full method/offer renderer this reads no current item identity, possession,
/// reachability or heat state. The exact speech uses UTF-16 code units so even
/// a retained isolated surrogate survives this projection unchanged.
fn describe(
    sequence: &LearnedSequence<'_>,
    state: &SimulationState,
    meter: &mut WorkMeters,
    budget: &ByteBudget,
) -> Result<(JsText, ByteReservation), ExecutionError> {
    let mut text = MeaningWriter::new(meter, budget)?;
    text.text(sequence.name())?;
    text.literal(" [")?;
    if let Some(meal) = sequence.meal() {
        let recipe = &meal.cook.recipe.definition;
        text.text(meal.cook.purpose)?;
        if meal.cook.purpose != &recipe.name {
            text.literal(" (")?;
            text.text(&recipe.name)?;
            text.literal(")")?;
        }
        text.literal(". Requires ")?;
        for (index, input) in recipe.inputs.iter().enumerate() {
            if index > 0 {
                text.literal(", ")?;
            }
            text.item(state, &input.definition_id, input.quantity)?;
        }
        text.literal(". ")?;
        text.preparation_cost(recipe.work_seconds)?;
        text.literal(". If successful, produces ")?;
        for (index, output) in recipe.outputs.iter().enumerate() {
            if index > 0 {
                text.literal(", ")?;
            }
            text.item(state, &output.definition_id, output.quantity)?;
        }
        text.literal("; ")?;
        text.text(meal.eat.purpose)?;
        text.literal(" (requires ")?;
        let (product, quantity) = meal.eat.requirement();
        text.item(state, product, quantity)?;
        text.literal(" actually produced by the earlier step)")?;
    } else {
        for (index, node) in sequence.children().iter().enumerate() {
            if index > 0 {
                text.literal("; ")?;
            }
            let step = speech_leaf(node, sequence.bindings()).ok_or(ExecutionError::Invariant)?;
            text.text(step.purpose)?;
            text.literal(" (Words: “")?;
            text.text(step.text)?;
            text.literal("”)")?;
        }
    }
    text.literal("]")?;
    text.literal(LEARNED_ACTIVITY_COPY.tentative)?;
    text.finish()
}

struct MeaningWriter<'a> {
    units: Vec<u16>,
    storage: ByteReservation,
    meter: &'a mut WorkMeters,
}

impl<'a> MeaningWriter<'a> {
    fn new(meter: &'a mut WorkMeters, budget: &ByteBudget) -> Result<Self, ExecutionError> {
        Ok(Self {
            units: Vec::new(),
            storage: budget.reserve(256)?,
            meter,
        })
    }

    fn grow(&mut self, units: usize) -> Result<(), ExecutionError> {
        let needed = self
            .units
            .len()
            .checked_add(units)
            .ok_or(ExecutionError::Capacity)?;
        // Fund the retained vector, worst-case escaped exact UTF-16 encoding,
        // and temporary UTF-8 conversion before any text is allocated.
        self.meter
            .charge(&[(WorkUnit::OutputBytes, units as u64 * 6)])?;
        if needed > self.units.capacity() {
            let capacity = needed.max(self.units.capacity().saturating_mul(2));
            self.storage.resize(
                capacity
                    .checked_mul(12)
                    .and_then(|n| n.checked_add(256))
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            self.units
                .try_reserve_exact(capacity - self.units.len())
                .map_err(|_| ExecutionError::Capacity)?;
        }
        Ok(())
    }

    fn literal(&mut self, value: &str) -> Result<(), ExecutionError> {
        self.grow(value.encode_utf16().count())?;
        self.units.extend(value.encode_utf16());
        Ok(())
    }

    fn text(&mut self, value: &JsText) -> Result<(), ExecutionError> {
        self.meter
            .charge(&[(WorkUnit::InputBytes, value.storage_bytes() as u64)])?;
        self.grow(value.units_len())?;
        self.units.extend(value.units());
        Ok(())
    }

    fn item(
        &mut self,
        state: &SimulationState,
        id: &str,
        quantity: u64,
    ) -> Result<(), ExecutionError> {
        let item = state
            .installed
            .retained
            .items
            .get(id)
            .ok_or(ExecutionError::Invariant)?;
        self.literal(&quantity.to_string())?;
        self.literal(" × ")?;
        self.text(&item.named.name)
    }

    fn preparation_cost(&mut self, work_seconds: f64) -> Result<(), ExecutionError> {
        let copy = crate::food_preparation::messages();
        self.literal(copy.cost_prefix)?;
        self.literal(
            &crate::narration::display_number(work_seconds, false)
                .map_err(|_| ExecutionError::Invariant)?,
        )?;
        self.literal(copy.cost_suffix)
    }

    fn finish(self) -> Result<(JsText, ByteReservation), ExecutionError> {
        let description = JsText::from_units(self.units);
        let mut storage = self.storage;
        storage.resize(description.storage_bytes())?;
        Ok((description, storage))
    }
}
