//! Recall captures only the actor's own executable learned meanings. Exact
//! support remains bound to the captured native source. A method's meaning
//! needs no current inventory or other physical state.
use super::invocation::{
    LEARNED_ACTIVITY_COPY, LearnedLeaf, LearnedSequence, LearnedSequenceSource,
};
use super::practical::ItemArgument;
use crate::execution::ExecutionError;
use crate::fire_care::FireOperation;
use crate::gathering::GatheringMode;
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::simulation::SimulationState;
use crate::text::JsText;
use crate::work::{WorkError, WorkMeters, WorkUnit};
use serde::{Deserialize, Serialize};
use std::{mem::size_of, sync::Arc};

/// Add the current selected roles to the shared learned meaning. Names of
/// world objects come from this actor's permitted read, and carried lots are
/// looked up exactly. A future output is never treated as current stock.
pub(super) fn describe_selected_sequence(
    state: &SimulationState,
    actor: &str,
    sequence: &LearnedSequence<'_>,
    bindings: &SqlCell,
    heat: Option<&JsText>,
    approaching: bool,
    budget: &ByteBudget,
) -> Result<(JsText, ByteReservation), ExecutionError> {
    let group = state.installed.work_policy.policy().group;
    let _meter = budget.reserve(WorkMeters::heap_bound(group)?)?;
    let mut meter = WorkMeters::new(group)?;
    let token = meter.begin(group)?;
    let mut words = MeaningWriter::new(&mut meter, budget)?;
    let names = crate::worlds::InstalledPersonalNameReader::prepare(
        &state.physical,
        &state.reception,
        &state.installed,
        &state.experience,
        actor,
    )
    .map_err(ExecutionError::Received)?;
    if let Some(heat) = heat {
        words.literal(" Selected heat source: ")?;
        words.text(heat)?;
        words.literal(".")?;
    }

    for (index, node) in sequence.children().iter().enumerate() {
        let leaf = sequence
            .leaf(node, bindings, &state.installed)
            .ok_or(ExecutionError::Invariant)?;
        match leaf {
            LearnedLeaf::Gather(gather) => {
                let id = bindings
                    .get(gather.source_role)
                    .and_then(SqlCell::as_str)
                    .ok_or(ExecutionError::Invariant)?;
                let name = names
                    .capture_observer_name(id, budget)
                    .map_err(ExecutionError::Received)?;
                words.literal(" Selected source: ")?;
                words.text(&name.name().name)?;
                words.literal(".")?;
                if index == 0 && approaching {
                    words.literal(" Move closer to this source before gathering.")?;
                }
                if let Some(role) = gather.tool_role {
                    words.selected_lot(state, actor, bindings, role, 1, "Selected tool")?;
                }
            }
            LearnedLeaf::Fire(fire) => {
                if index == 0 && approaching {
                    words.literal(" Move closer to the heat source before starting.")?;
                }
                if let Some(ItemArgument::Role(role)) = fire.item {
                    words.selected_lot(state, actor, bindings, role, 1, "Selected fuel")?;
                }
            }
            LearnedLeaf::Prepare(cook) => {
                if index == 0 && approaching {
                    words.literal(" Move closer to the heat source before starting.")?;
                }
                for input in &cook.recipe.definition.inputs {
                    if let Some(ItemArgument::Role(role)) = cook.ingredient(&input.role) {
                        words.selected_lot(
                            state,
                            actor,
                            bindings,
                            role,
                            input.quantity,
                            "Selected ingredient",
                        )?;
                    }
                }
            }
            LearnedLeaf::Consume(_) => {}
        }
    }
    words.literal(" Later requirements are checked when each step begins.")?;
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
    /// A shared read failed. A complete read can intentionally omit individual
    /// methods whose descriptions exceed the display limit.
    pub incomplete: bool,
    pub display_omitted: usize,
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
            | ExecutionError::Activity(crate::activity::ActivityError::Capacity)
            | ExecutionError::Work(
                WorkError::Contract(_) | WorkError::Capacity | WorkError::Unavailable(_),
            ),
        ) => Ok(LearnedMethodCollection {
            candidates: Vec::new(),
            incomplete: true,
            display_omitted: 0,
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
    let mut display_omitted = 0;
    super::read::visit_current_metered(
        state,
        actor,
        selected,
        budget,
        |method, acquired, meter| {
            let Some(sequence) = LearnedSequence::from_current(method, acquired, &state.installed)
            else {
                return Ok(());
            };
            let Some((description, mut storage)) = describe(
                &sequence,
                state,
                LEARNED_ACTIVITY_COPY.label,
                true,
                meter,
                budget,
            )?
            else {
                display_omitted += 1;
                return Ok(());
            };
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
            // same method. A new support proof gets a distinct index attempt,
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
        },
    )?;
    Ok(LearnedMethodCollection {
        candidates,
        incomplete: false,
        display_omitted,
        _storage: storage,
    })
}

/// Render the same admitted finite method for inspection, recall and before
/// adding physical bindings to an offer. The physical requirements are
/// deferred here. Current role selection is described separately.
pub(in crate::activity) fn render_method(
    sequence: &LearnedSequence<'_>,
    state: &SimulationState,
    title: &str,
    budget: &ByteBudget,
) -> Result<Option<JsText>, ExecutionError> {
    let group = state.installed.work_policy.policy().group;
    let _workspace = budget.reserve(WorkMeters::heap_bound(group)?)?;
    let mut meter = WorkMeters::new(group)?;
    let token = meter.begin(group)?;
    let rendered = describe(sequence, state, title, false, &mut meter, budget)?;
    meter.finish(token)?;
    Ok(rendered.map(|(text, _storage)| text))
}

fn describe(
    sequence: &LearnedSequence<'_>,
    state: &SimulationState,
    title: &str,
    tentative: bool,
    meter: &mut WorkMeters,
    budget: &ByteBudget,
) -> Result<Option<(JsText, ByteReservation)>, ExecutionError> {
    let mut text = MeaningWriter::new(meter, budget)?;
    text.literal(title)?;
    text.literal(". ")?;
    text.text(sequence.name())?;
    text.literal(" [")?;
    let mut prior_heat = None;
    for (index, node) in sequence.children().iter().enumerate() {
        if index > 0 {
            text.literal("; ")?;
        }
        let leaf = sequence
            .leaf(node, sequence.bindings(), &state.installed)
            .ok_or(ExecutionError::Invariant)?;
        text.text(leaf.purpose())?;
        match leaf {
            LearnedLeaf::Gather(gather) => {
                text.literal(" (requires a compatible source")?;
                match gather.mode {
                    GatheringMode::AvailableTools => {
                        text.literal(", using available tools or bare hands")?
                    }
                    GatheringMode::BareHands => text.literal(", using bare hands")?,
                    GatheringMode::CarriedTool | GatheringMode::EquippedTool => {
                        text.literal(", using ")?;
                        if gather.mode == GatheringMode::EquippedTool {
                            text.literal("an equipped ")?;
                        }
                        let role = gather.tool_role.ok_or(ExecutionError::Invariant)?;
                        let definition = sequence
                            .roles()
                            .get(role)
                            .and_then(|role| role.get("definitionId"))
                            .and_then(SqlCell::as_str)
                            .ok_or(ExecutionError::Invariant)?;
                        text.item_name(state, definition)?;
                    }
                }
                text.literal(". Previously gathered ")?;
                for (index, output) in node
                    .get("outputs")
                    .and_then(SqlCell::as_array)
                    .ok_or(ExecutionError::Invariant)?
                    .iter()
                    .enumerate()
                {
                    if index > 0 {
                        text.literal(", ")?;
                    }
                    let id = output
                        .get("definitionId")
                        .and_then(SqlCell::as_str)
                        .ok_or(ExecutionError::Invariant)?;
                    let quantity = output
                        .get("quantity")
                        .and_then(SqlCell::as_u64)
                        .ok_or(ExecutionError::Invariant)?;
                    text.item(state, id, quantity)?;
                }
                text.literal(". Actual yield may vary)")?;
            }
            LearnedLeaf::Fire(fire) => {
                let rule = state
                    .installed
                    .fire_care
                    .as_ref()
                    .ok_or(ExecutionError::Invariant)?
                    .value();
                text.literal(" (")?;
                text.literal(&rule.words(fire.operation).description)?;
                match fire.operation {
                    FireOperation::Light => {
                        text.literal(" Requires a fueled, unlit heat source.")?
                    }
                    FireOperation::Fuel => {
                        text.literal(" Requires a compatible heat source with room for fuel.")?
                    }
                    FireOperation::Extinguish => return Err(ExecutionError::Invariant),
                }
                if let Some(argument) = fire.item {
                    text.literal(" Fuel: ")?;
                    match argument {
                        ItemArgument::Role(role) => {
                            let definition = sequence
                                .roles()
                                .get(role)
                                .and_then(|role| role.get("definitionId"))
                                .and_then(SqlCell::as_str)
                                .ok_or(ExecutionError::Invariant)?;
                            text.item(state, definition, 1)?;
                            text.literal(" from compatible carried supplies.")?;
                        }
                        ItemArgument::Output(output) => {
                            text.item(state, output.port, output.quantity)?;
                            text.output_dependency(sequence, output.step)?;
                            text.literal(".")?;
                        }
                    }
                }
                text.same_heat_source(&mut prior_heat, fire.heat_role, index)?;
                text.literal(" ")?;
                text.literal(
                    &rule
                        .menu
                        .duration
                        .replace("{seconds}", &rule.work_seconds(fire.operation).to_string()),
                )?;
                text.literal(")")?;
            }
            LearnedLeaf::Prepare(cook) => {
                let recipe = &cook.recipe.definition;
                text.literal(" (")?;
                if cook.purpose != &recipe.name {
                    text.text(&recipe.name)?;
                    text.literal(". ")?;
                }
                text.literal("Requires ")?;
                for (index, input) in recipe.inputs.iter().enumerate() {
                    if index > 0 {
                        text.literal(", ")?;
                    }
                    text.item(state, &input.definition_id, input.quantity)?;
                    match cook
                        .ingredient(&input.role)
                        .ok_or(ExecutionError::Invariant)?
                    {
                        ItemArgument::Role(_) => {
                            text.literal(" from compatible carried supplies")?
                        }
                        ItemArgument::Output(output) => {
                            text.output_dependency(sequence, output.step)?
                        }
                    }
                }
                text.literal(". ")?;
                text.preparation_cost(recipe.work_seconds)?;
                text.literal(".")?;
                text.same_heat_source(&mut prior_heat, cook.heat_role, index)?;
                text.literal(" If successful, produces ")?;
                for (index, output) in recipe.outputs.iter().enumerate() {
                    if index > 0 {
                        text.literal(", ")?;
                    }
                    text.item(state, &output.definition_id, output.quantity)?;
                }
                text.literal(")")?;
            }
            LearnedLeaf::Consume(eat) => {
                let (product, quantity) = eat.requirement();
                text.literal(" (requires ")?;
                text.item(state, product, quantity)?;
                text.output_dependency(sequence, eat.output.step)?;
                text.literal(")")?;
            }
        }
    }
    text.literal("]")?;
    if tentative {
        text.literal(LEARNED_ACTIVITY_COPY.tentative)?;
    }
    let result = text.finish()?;
    Ok((result.0.utf8_len() <= state.activity.display.display_bytes).then_some(result))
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

    fn item_name(&mut self, state: &SimulationState, id: &str) -> Result<(), ExecutionError> {
        let item = state
            .installed
            .retained
            .items
            .get(id)
            .ok_or(ExecutionError::Invariant)?;
        self.text(&item.named.name)
    }

    fn item(
        &mut self,
        state: &SimulationState,
        id: &str,
        quantity: u64,
    ) -> Result<(), ExecutionError> {
        self.literal(&quantity.to_string())?;
        self.literal(" × ")?;
        self.item_name(state, id)
    }

    fn same_heat_source<'b>(
        &mut self,
        prior_heat: &mut Option<(&'b str, usize)>,
        role: &'b str,
        step: usize,
    ) -> Result<(), ExecutionError> {
        if let Some((prior_role, prior_step)) = *prior_heat {
            if prior_role == role {
                self.literal(" Use the same heat source as step ")?;
                self.literal(&(prior_step + 1).to_string())?;
                self.literal(".")?;
            }
        }
        *prior_heat = Some((role, step));
        Ok(())
    }

    fn output_dependency(
        &mut self,
        sequence: &LearnedSequence<'_>,
        step: &str,
    ) -> Result<(), ExecutionError> {
        let index = sequence
            .children()
            .iter()
            .position(|node| node.get("key").and_then(SqlCell::as_str) == Some(step))
            .ok_or(ExecutionError::Invariant)?;
        self.literal(" actually produced by step ")?;
        self.literal(&(index + 1).to_string())
    }

    fn selected_lot(
        &mut self,
        state: &SimulationState,
        actor: &str,
        bindings: &SqlCell,
        role: &str,
        quantity: u64,
        label: &str,
    ) -> Result<(), ExecutionError> {
        self.literal(" ")?;
        if let Some(lot) = bindings.get(role).and_then(SqlCell::as_str) {
            if let Some(item) =
                crate::install::owned_by(&state.physical, &state.installed.retained, actor, lot)?
            {
                self.literal(label)?;
                self.literal(": ")?;
                self.literal(&quantity.to_string())?;
                self.literal(" × ")?;
                self.text(&item.named.name)?;
                self.literal(" (")?;
                self.literal(&item.available_quantity.to_string())?;
                self.literal(" currently available in selected stack).")?;
                return Ok(());
            }
        }
        self.literal(label)?;
        self.literal(" must be available when needed.")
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
