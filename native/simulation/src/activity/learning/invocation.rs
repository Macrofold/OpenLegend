//! Select executable shapes from the verified learned library. The common
//! plan owner dispatches ordinary primitives and stores their own outcomes.
use super::meal::{Consumption, Meal, Preparation};
use super::models::{LearningAcquisition, LearningMethod};
use crate::execution::ExecutionError;
use crate::host::{ByteBudget, ByteReservation, retained_size::HeapBytes};
use crate::records::SqlCell;
use crate::simulation::SimulationState;
use crate::text::JsText;
use crate::work::{WorkMeters, WorkUnit};
use serde::Deserialize;
use std::sync::{Arc, LazyLock};

#[derive(Deserialize)]
pub(crate) struct LearnedOutcomeCopy<'a> {
    pub code: &'a str,
    pub message: &'a str,
}
impl LearnedOutcomeCopy<'_> {
    pub fn outcome(&self, ok: bool) -> crate::commands::Outcome {
        crate::commands::Outcome {
            ok,
            code: self.code.into(),
            message: self.message.into(),
            spent: None,
            outputs: None,
            recipe_id: None,
            item_id: None,
            entity_id: None,
            goal_id: None,
            plan_id: None,
            action_id: None,
        }
    }
}
#[derive(Deserialize)]
pub(crate) struct LearnedActivityCopy<'a> {
    pub label: &'a str,
    pub(super) tentative: &'a str,
    #[serde(borrow)]
    pub unknown: LearnedOutcomeCopy<'a>,
    #[serde(borrow)]
    pub busy: LearnedOutcomeCopy<'a>,
    #[serde(borrow)]
    pub withdrawn: LearnedOutcomeCopy<'a>,
    #[serde(borrow)]
    pub queued: LearnedOutcomeCopy<'a>,
}
pub(crate) static LEARNED_ACTIVITY_COPY: LazyLock<LearnedActivityCopy<'static>> =
    LazyLock::new(|| {
        #[derive(Deserialize)]
        struct Copy<'a> {
            #[serde(borrow)]
            invocation: LearnedActivityCopy<'a>,
        }
        serde_json::from_str::<Copy>(include_str!(
            "../../../../../packages/domain/src/activity-learning-copy.json"
        ))
        .expect("repository-owned learned activity choice wording")
        .invocation
    });

pub(crate) struct LearnedSequence<'a> {
    method: &'a LearningMethod,
    acquisition: Option<&'a LearningAcquisition>,
    bindings: &'a SqlCell,
    children: &'a [SqlCell],
    meal: Option<Meal<'a>>,
}

pub(crate) struct LearnedSpeechLeaf<'a> {
    pub key: &'a JsText,
    pub purpose: &'a JsText,
    pub text: &'a JsText,
}

pub(crate) enum LearnedLeaf<'a> {
    Speech(LearnedSpeechLeaf<'a>),
    Prepare(Preparation<'a>),
    Consume(Consumption<'a>),
}

impl<'a> LearnedLeaf<'a> {
    pub fn from_step(
        node: &'a SqlCell,
        bindings: &'a SqlCell,
        world: &'a crate::simulation::InstalledWorld,
    ) -> Option<Self> {
        match node.get("command")?.as_str()? {
            "say" => Some(Self::Speech(speech_leaf(node, bindings)?)),
            "cook" => Some(Self::Prepare(Preparation::new(node, world)?)),
            "eat" => Some(Self::Consume(Consumption::new(node)?)),
            _ => None,
        }
    }

    pub fn key(&self) -> &'a JsText {
        match self {
            Self::Speech(step) => step.key,
            Self::Prepare(step) => step.key,
            Self::Consume(step) => step.key,
        }
    }

    pub fn purpose(&self) -> &'a JsText {
        match self {
            Self::Speech(step) => step.purpose,
            Self::Prepare(step) => step.purpose,
            Self::Consume(step) => step.purpose,
        }
    }

    pub fn matches(
        &self,
        bindings: &SqlCell,
        outputs: &SqlCell,
        command: &crate::commands::NativeCommand,
    ) -> bool {
        command.is_learned_leaf()
            && command.envelope().purpose.as_ref() == Some(self.purpose())
            && match self {
                Self::Speech(step) => {
                    command.learned_speech_fields() == Some((step.purpose, step.text))
                }
                Self::Prepare(step) => step.matches(bindings, command),
                Self::Consume(step) => step.matches(outputs, command),
            }
    }
}

impl<'a> LearnedSequence<'a> {
    pub(super) fn from_current(
        method: &'a LearningMethod,
        acquisition: &'a LearningAcquisition,
        world: &'a crate::simulation::InstalledWorld,
    ) -> Option<Self> {
        let mut sequence = Self::from_bindings(method, acquisition.body().get("bindings")?, world)?;
        sequence.acquisition = Some(acquisition);
        Some(sequence)
    }

    fn from_bindings(
        method: &'a LearningMethod,
        bindings: &'a SqlCell,
        world: &'a crate::simulation::InstalledWorld,
    ) -> Option<Self> {
        let body = method.body();
        if !body.get("executable")?.as_bool()? {
            return None;
        }
        let roles = body.get("roles")?.as_object()?;
        let root = body.get("root")?;
        let children = root.get("children")?.as_array()?;
        if bindings.object_len()? != roles.len() {
            return None;
        }
        let speech = roles.values().all(|role| {
            role.get("kind").and_then(SqlCell::as_str) == Some("text")
                && role
                    .get("commandFields")
                    .and_then(SqlCell::as_array)
                    .is_some_and(|fields| fields.len() == 1 && fields[0].as_str() == Some("text"))
        }) && children
            .iter()
            .all(|step| speech_leaf(step, bindings).is_some());
        let meal = if speech {
            None
        } else {
            Some(Meal::from_steps(children, world)?)
        };
        let view = Self {
            method,
            acquisition: None,
            bindings,
            children,
            meal,
        };
        view.permits_bindings(bindings).then_some(view)
    }

    pub fn id(&self) -> &str {
        self.method.id()
    }

    pub fn name(&self) -> &JsText {
        self.method
            .body()
            .get("name")
            .and_then(SqlCell::as_text)
            .expect("installed learned method name")
    }

    pub fn bindings(&self) -> &SqlCell {
        self.bindings
    }

    pub fn children(&self) -> &[SqlCell] {
        self.children
    }

    pub fn meal(&self) -> Option<&Meal<'a>> {
        self.meal.as_ref()
    }

    pub fn first_speech(&self) -> Option<LearnedSpeechLeaf<'a>> {
        speech_leaf(self.children.first()?, self.bindings)
    }

    /// The plan keeps its actual current role bindings even after Cook has
    /// consumed the ingredients. The acquisition independently owns support.
    pub fn permits_bindings(&self, bindings: &SqlCell) -> bool {
        if self.meal.is_none() {
            return bindings == self.bindings;
        }
        let Some(roles) = self.bindings.as_object() else {
            return false;
        };
        bindings.object_len() == Some(roles.len())
            && roles.keys().all(|key| {
                bindings
                    .get(key)
                    .and_then(SqlCell::as_str)
                    .is_some_and(crate::values::is_safe_record_id)
            })
    }

    /// Resolve the exact remembered words of this already admitted method leaf.
    /// The plan must check that the requested leaf is part of the method's
    /// outstanding work before using that borrowed text to prepare a command.
    pub fn leaf<'b>(
        &'b self,
        node: &'b SqlCell,
        bindings: &'b SqlCell,
        world: &'b crate::simulation::InstalledWorld,
    ) -> Option<LearnedLeaf<'b>> {
        LearnedLeaf::from_step(node, bindings, world)
    }

    fn acquisition_revision(&self) -> Result<String, ExecutionError> {
        let acquisition = self.acquisition.ok_or(ExecutionError::Invariant)?;
        // Stream the immutable definition and acquired meaning without copying
        // the body. Independent supports can be added without rewriting meaning.
        crate::encoding::json_record_digest(&(
            self.method.body(),
            self.bindings,
            acquisition.body().get("at"),
        ))
        .map_err(|_| ExecutionError::Invariant)
    }

    fn live_supports(&self) -> Result<impl Iterator<Item = &'a SqlCell>, ExecutionError> {
        Ok(self
            .acquisition
            .ok_or(ExecutionError::Invariant)?
            .live_supports())
    }

    /// Hold the actor's exact acquisition revision for a native reader whose
    /// permitted text can survive a provider await. Current permission and
    /// installation are still rechecked at every later disclosure/use.
    pub(crate) fn hold_source(
        &self,
        budget: &ByteBudget,
    ) -> Result<LearnedSequenceSource, ExecutionError> {
        let actor = self
            .acquisition
            .and_then(|acquisition| acquisition.body().get("actorId"))
            .and_then(SqlCell::as_str)
            .ok_or(ExecutionError::Invariant)?;
        let bytes = self
            .id()
            .len()
            .checked_add(actor.len())
            .and_then(|n| n.checked_add(128))
            .ok_or(ExecutionError::Capacity)?;
        let storage = budget.reserve(bytes)?;
        let support = self
            .live_supports()?
            .next()
            .ok_or(ExecutionError::Invariant)?;
        Ok(LearnedSequenceSource {
            method: self.id().to_owned(),
            actor: actor.to_owned(),
            revision: self.acquisition_revision()?,
            support: crate::encoding::json_record_digest(support)
                .map_err(|_| ExecutionError::Invariant)?,
            _storage: storage,
        })
    }

    /// An individual method whose required display cannot fit is omitted.
    /// The caller may continue with later positive candidates. Shared storage
    /// and work exhaustion still return errors for the enclosing read.
    pub fn retain_choice(
        &self,
        state: &SimulationState,
        rebound: Option<(SqlCell, ByteReservation)>,
        heat: Option<(&JsText, bool)>,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<LearnedSequenceChoice>>, ExecutionError> {
        let source = self.hold_source(budget)?;
        self.retain_choice_with_source(state, source, rebound, heat, budget)
    }

    /// After the held meal's exact first command passes current admission,
    /// rebuild its display without changing its acquired support or selected
    /// heat and ingredient IDs.
    pub(crate) fn refresh_meal_choice(
        &self,
        state: &SimulationState,
        held: &LearnedSequenceChoice,
        heat: (&JsText, bool),
        budget: &ByteBudget,
    ) -> Result<Option<Arc<LearnedSequenceChoice>>, ExecutionError> {
        let bindings = held.selected.as_ref().ok_or(ExecutionError::Invariant)?;
        let custody = budget.reserve(bindings.heap_bytes().ok_or(ExecutionError::Capacity)?)?;
        let source = LearnedSequenceSource {
            _storage: budget.reserve(held.source._storage.bytes())?,
            method: held.source.method.clone(),
            actor: held.source.actor.clone(),
            revision: held.source.revision.clone(),
            support: held.source.support.clone(),
        };
        self.retain_choice_with_source(
            state,
            source,
            Some((bindings.clone_within_heap_bound(), custody)),
            Some(heat),
            budget,
        )
    }

    fn retain_choice_with_source(
        &self,
        state: &SimulationState,
        source: LearnedSequenceSource,
        rebound: Option<(SqlCell, ByteReservation)>,
        heat: Option<(&JsText, bool)>,
        budget: &ByteBudget,
    ) -> Result<Option<Arc<LearnedSequenceChoice>>, ExecutionError> {
        let headers =
            std::mem::size_of::<LearnedSequenceChoice>() + 2 * std::mem::size_of::<usize>();
        let bytes = state
            .activity
            .display
            .display_bytes
            .checked_mul(16)
            .and_then(|n| n.checked_add(LEARNED_ACTIVITY_COPY.tentative.len() * 4 + headers))
            .ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(bytes)?;
        let mut description = match crate::activity::inspection::render_method(
            self.method.body(),
            rebound
                .as_ref()
                .map_or(self.bindings, |(bindings, _)| bindings),
            state,
            LEARNED_ACTIVITY_COPY.label,
            budget,
        ) {
            Ok(description) => description,
            Err(ExecutionError::Activity(crate::activity::ActivityError::Capacity)) => {
                return Ok(None);
            }
            Err(error) => return Err(error),
        };
        description.push_str(LEARNED_ACTIVITY_COPY.tentative);
        let description_bytes = description.utf8_len();
        if description_bytes > state.activity.display.display_bytes {
            return Ok(None);
        }
        if let (Some(meal), Some((bindings, _))) = (self.meal(), rebound.as_ref()) {
            let (details, _details_storage) = match super::meaning::describe_selected_meal(
                state,
                &source.actor,
                meal,
                bindings,
                heat.ok_or(ExecutionError::Invariant)?,
                budget,
            ) {
                Ok(details) => details,
                // The selected meal renderer has its own work meter. A
                // per-method contract limit does not exhaust this catalogue.
                Err(ExecutionError::Work(crate::work::WorkError::Contract(_))) => {
                    return Ok(None);
                }
                Err(error) => return Err(error),
            };
            if description_bytes
                .checked_add(details.utf8_len())
                .is_none_or(|bytes| bytes > state.activity.display.display_bytes)
            {
                return Ok(None);
            }
            storage.resize(
                description
                    .storage_bytes()
                    .checked_add(details.storage_bytes())
                    .and_then(|n| n.checked_mul(4))
                    .and_then(|n| n.checked_add(headers))
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            description.push_text(&details);
        }
        storage.resize(
            description
                .storage_bytes()
                .checked_add(headers)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let selected = if let Some((bindings, custody)) = rebound {
            storage.merge(custody)?;
            Some(bindings)
        } else {
            None
        };
        Ok(Some(Arc::new(LearnedSequenceChoice {
            source,
            selected,
            description,
            _storage: storage,
        })))
    }
}

pub(crate) struct LearnedSequenceSource {
    method: String,
    actor: String,
    revision: String,
    pub(super) support: String,
    _storage: ByteReservation,
}
impl LearnedSequenceSource {
    pub fn id(&self) -> &str {
        &self.method
    }

    /// Resolve against the actor's current accepted learned row. Independent
    /// support can warrant a fresh decision, but the particular support bound
    /// to the held read and its exact meaning must remain current.
    pub fn current<'a>(
        &self,
        state: &'a SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Option<LearnedSequence<'a>>, ExecutionError> {
        if actor != self.actor {
            return Ok(None);
        }
        let Some(sequence) = current_learned_sequence(state, actor, &self.method, budget)? else {
            return Ok(None);
        };
        Ok(self.matches_bound(&sequence, budget)?.then_some(sequence))
    }

    /// Recheck the exact personal acquisition and role pins using the installed
    /// manifest comparison already prepared for this actor's private read.
    pub(crate) fn current_in_read<'a>(
        &self,
        state: &'a SimulationState,
        read: &mut super::read::ManifestComparison,
        meter: &mut WorkMeters,
        budget: &ByteBudget,
    ) -> Result<Option<LearnedSequence<'a>>, ExecutionError> {
        meter.charge(&[(WorkUnit::Candidates, 1)])?;
        if self.actor != read.actor() {
            return Ok(None);
        }
        let Some((method, acquired)) =
            super::read::supported_acquisition(state, read.actor(), self.id())?
        else {
            return Ok(None);
        };
        meter.charge(&[
            (WorkUnit::Tests, 1),
            (
                WorkUnit::InputBytes,
                method
                    .admitted_bytes()
                    .checked_add(acquired.admitted_bytes())
                    .ok_or(ExecutionError::Capacity)? as u64,
            ),
        ])?;
        if !read.matches(state, method, budget)? {
            return Ok(None);
        }
        let Some(sequence) = LearnedSequence::from_current(method, acquired, &state.installed)
        else {
            return Ok(None);
        };
        Ok(self.matches_bound(&sequence, budget)?.then_some(sequence))
    }

    fn matches_bound(
        &self,
        sequence: &LearnedSequence<'_>,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        let _scratch = budget.reserve(64)?;
        if sequence.acquisition_revision()? != self.revision {
            return Ok(false);
        }
        for support in sequence.live_supports()? {
            let revision = crate::encoding::json_record_digest(support)
                .map_err(|_| ExecutionError::Invariant)?;
            if revision == self.support {
                return Ok(true);
            }
        }
        Ok(false)
    }
}

/// Verify held sources by exact actor/acquisition lookup. One installed
/// manifest comparison cache is shared across the batch; no library scan or
/// physical binding validation is needed to fence a learned disclosure.
pub(crate) fn learned_sources_current<'a>(
    state: &SimulationState,
    actor: &str,
    sources: impl Iterator<Item = &'a LearnedSequenceSource>,
    budget: &ByteBudget,
) -> Result<bool, ExecutionError> {
    let mut sources = sources.peekable();
    if sources.peek().is_none() {
        return Ok(true);
    }
    let group = state.installed.work_policy.policy().group;
    let _scratch = budget.reserve(WorkMeters::heap_bound(group)?)?;
    let mut meter = WorkMeters::new(group)?;
    let token = meter.begin(group)?;
    meter.charge(&[(
        WorkUnit::InputBytes,
        state.installed.manifest.row.payload.len() as u64,
    )])?;
    let mut manifest = super::read::ManifestComparison::new(state, actor, budget)?;
    let mut current = true;
    for source in sources {
        if source
            .current_in_read(state, &mut manifest, &mut meter, budget)?
            .is_none()
        {
            current = false;
            break;
        }
    }
    meter.finish(token)?;
    Ok(current)
}

#[derive(serde::Serialize)]
pub struct LearnedSequenceChoice {
    #[serde(skip)]
    pub(crate) source: LearnedSequenceSource,
    #[serde(skip)]
    pub(crate) selected: Option<SqlCell>,
    pub description: JsText,
    #[serde(skip)]
    _storage: ByteReservation,
}

pub(crate) fn speech_leaf<'a>(
    node: &'a SqlCell,
    bindings: &'a SqlCell,
) -> Option<LearnedSpeechLeaf<'a>> {
    if node.get("kind")?.as_str()? != "invoke"
        || node.get("command")?.as_str()? != "say"
        || node.get("requirements").is_some_and(|requirements| {
            requirements
                .as_array()
                .is_none_or(|value| !value.is_empty())
        })
        || node
            .get("outputs")
            .is_some_and(|outputs| outputs.as_array().is_none_or(|value| !value.is_empty()))
    {
        return None;
    }
    let args = node.get("args")?.as_object()?;
    if args.len() != 1 {
        return None;
    }
    let role = args.get("text")?;
    if role.object_len()? != 1 {
        return None;
    }
    let text = bindings.get_text(role.get("role")?.as_text()?)?.as_text()?;
    Some(LearnedSpeechLeaf {
        key: node.get("key")?.as_text()?,
        purpose: node.get("name")?.as_text()?,
        text,
    })
}

pub(crate) fn current_learned_sequence<'a>(
    state: &'a SimulationState,
    actor: &str,
    id: &str,
    budget: &ByteBudget,
) -> Result<Option<LearnedSequence<'a>>, ExecutionError> {
    Ok(
        super::read::current_acquisition(state, actor, id, budget)?.and_then(
            |(method, acquisition)| {
                LearnedSequence::from_current(method, acquisition, &state.installed)
            },
        ),
    )
}

/// Cold validation uses the immutable method definition even after its last
/// supporting memory was withdrawn. Settlement then applies the normal
/// current-acquisition check before executing any outstanding step.
pub(crate) fn stored_learned_sequence<'a>(
    state: &'a SimulationState,
    id: &str,
    bindings: &'a SqlCell,
) -> Option<LearnedSequence<'a>> {
    LearnedSequence::from_bindings(
        state.activity.library.methods.get(id)?,
        bindings,
        &state.installed,
    )
}
