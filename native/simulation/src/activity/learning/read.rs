//! Existing acquired signatures use current immutable meaning and surviving
//! private supports. Knowing a template never grants its future object roles.
use super::*;
use crate::execution::ExecutionError;
use crate::host::retained_size::map_storage;
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::simulation::SimulationState;
use crate::work::{WorkMeters, WorkUnit};
use std::{mem::size_of, sync::Arc};

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RuntimeInspectedSkill {
    pub name: crate::text::JsText,
    pub source: String,
    pub learned_at: f64,
}

pub(crate) fn inspected_activities(
    state: &SimulationState,
    actor: &str,
    budget: &ByteBudget,
) -> Result<(Vec<RuntimeInspectedSkill>, ByteReservation), ExecutionError> {
    let count = state
        .activity
        .library
        .acquisitions
        .get(actor)
        .map_or(0, IndexMap::len);
    let mut storage = budget.reserve(count * size_of::<RuntimeInspectedSkill>())?;
    let mut skills = Vec::with_capacity(count);
    visit_current(state, actor, budget, |method, acquisition| {
        let name = method
            .body()
            .get("name")
            .and_then(SqlCell::as_text)
            .ok_or(ExecutionError::Invariant)?;
        storage.resize(storage.bytes() + name.storage_bytes() * 4 + 128)?;
        let mut name = name.clone();
        name.push_str(
            if method.body().get("executable").and_then(SqlCell::as_bool) == Some(true) {
                " (tentative)"
            } else {
                " (incomplete; cannot execute)"
            },
        );
        let learned_at = acquisition
            .body()
            .get("at")
            .and_then(SqlCell::as_f64)
            .ok_or(ExecutionError::Invariant)?;
        skills.push(RuntimeInspectedSkill {
            name,
            source: "My own connected actions".into(),
            learned_at,
        });
        Ok(())
    })?;
    Ok((skills, storage))
}

pub(in crate::activity) fn visit_current<'a>(
    state: &'a SimulationState,
    actor: &str,
    budget: &ByteBudget,
    mut visit: impl FnMut(
        &'a models::LearningMethod,
        &'a models::LearningAcquisition,
    ) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    visit_current_metered(state, actor, None, budget, |method, acquisition, _| {
        visit(method, acquisition)
    })
}

/// Visit only this actor's acquired definitions under one native meter. The
/// manifest projection and exact comparison (including mismatches) are reused
/// throughout this synchronous read. The callback may charge further work to
/// the same meter; nothing in the comparison cache survives the read. With a
/// selection, resolve just those method IDs in their original library order.
pub(super) fn visit_current_metered<'a>(
    state: &'a SimulationState,
    actor: &str,
    selected: Option<&[super::meaning::LearnedMethodRef]>,
    budget: &ByteBudget,
    mut visit: impl FnMut(
        &'a models::LearningMethod,
        &'a models::LearningAcquisition,
        &mut WorkMeters,
    ) -> Result<(), ExecutionError>,
) -> Result<(), ExecutionError> {
    let Some(owner) = state
        .activity
        .library
        .acquisitions
        .get(actor)
        .filter(|owner| !owner.is_empty())
    else {
        return Ok(());
    };
    let _order = selected
        .map(|references| budget.reserve(references.len() * size_of::<usize>()))
        .transpose()?;
    let ordinals = selected.map(|references| {
        let mut ordinals = Vec::with_capacity(references.len());
        for reference in references {
            if let Some(ordinal) = owner.get_index_of(&reference.method) {
                ordinals.push(ordinal);
            }
        }
        ordinals.sort_unstable();
        ordinals.dedup();
        ordinals
    });
    if ordinals.as_ref().is_some_and(Vec::is_empty) {
        return Ok(());
    }
    let group = state.installed.work_policy.policy().group;
    let _scratch = budget.reserve(WorkMeters::heap_bound(group)?)?;
    let mut meter = WorkMeters::new(group)?;
    let token = meter.begin(group)?;
    meter.charge(&[(
        WorkUnit::InputBytes,
        state.installed.manifest.row.payload.len() as u64,
    )])?;
    let mut manifest = ManifestComparison::new(state, actor, budget)?;
    let mut visit_one = |acquisition: &'a models::LearningAcquisition| {
        meter.charge(&[
            (WorkUnit::Candidates, 1),
            (WorkUnit::InputBytes, acquisition.admitted_bytes() as u64),
        ])?;
        if !has_support(acquisition) {
            return Ok(());
        }
        let method = method_for_acquisition(state, acquisition)?;
        meter.charge(&[
            (WorkUnit::Tests, 1),
            (WorkUnit::InputBytes, method.admitted_bytes() as u64),
        ])?;
        if manifest.matches(state, method, budget)? {
            visit(method, acquisition, &mut meter)?;
        }
        Ok::<_, ExecutionError>(())
    };
    if let Some(ordinals) = ordinals {
        for ordinal in ordinals {
            let (_, acquisition) = owner.get_index(ordinal).ok_or(ExecutionError::Invariant)?;
            visit_one(acquisition.as_ref())?;
        }
    } else {
        for acquisition in owner.values() {
            visit_one(acquisition.as_ref())?;
        }
    }
    meter.finish(token)?;
    Ok(())
}

pub(super) fn has_support(acquisition: &models::LearningAcquisition) -> bool {
    acquisition.live_supports().next().is_some()
}

fn method_for_acquisition<'a>(
    state: &'a SimulationState,
    acquisition: &models::LearningAcquisition,
) -> Result<&'a models::LearningMethod, ExecutionError> {
    acquisition
        .body()
        .get("methodId")
        .and_then(SqlCell::as_str)
        .and_then(|id| state.activity.library.methods.get(id))
        .map(std::sync::Arc::as_ref)
        .ok_or(ExecutionError::Invariant)
}

/// Resolve one personal method from the caller’s current accepted cut. This
/// does one owner/id lookup and compares the installed manifest and any role
/// pins. It does not inspect another acquisition or prepare a history page.
/// The caller borrows the result for this cut, and may hold it across a wait
/// only with independent custody and a fresh result before use.
pub(in crate::activity) fn current_acquisition<'a>(
    state: &'a SimulationState,
    actor: &str,
    id: &str,
    budget: &ByteBudget,
) -> Result<Option<(&'a models::LearningMethod, &'a models::LearningAcquisition)>, ExecutionError> {
    let Some((method, acquisition)) = supported_acquisition(state, actor, id)? else {
        return Ok(None);
    };
    let (manifest, _manifest) = super::format::manifest_shape(state, budget)?;
    Ok(
        (matches_manifest(method, &manifest, budget)? && matches_roles(state, method, budget)?)
            .then_some((method, acquisition)),
    )
}

/// Borrow a specific acquisition with surviving support. Callers must still
/// check current installation, with the shared comparison below for a batch.
pub(super) fn supported_acquisition<'a>(
    state: &'a SimulationState,
    actor: &str,
    id: &str,
) -> Result<Option<(&'a models::LearningMethod, &'a models::LearningAcquisition)>, ExecutionError> {
    let Some(acquisition) = state
        .activity
        .library
        .acquisitions
        .get(actor)
        .and_then(|owner| owner.get(id))
        .filter(|acquisition| has_support(acquisition))
    else {
        return Ok(None);
    };
    let method = method_for_acquisition(state, acquisition)?;
    Ok(Some((method, acquisition.as_ref())))
}

/// One installed shape and transient exact-string comparison results for a
/// single actor-scoped read, including mismatches. Owned keys allow reuse
/// across the private candidate's slices; every lookup checks the same
/// installed world and independently resolves current support and role pins.
pub(crate) struct ManifestComparison {
    installed: Arc<crate::simulation::InstalledWorld>,
    actor: String,
    manifest: SqlCell,
    comparisons: IndexMap<String, bool>,
    _manifest: ByteReservation,
    _comparisons: ByteReservation,
}

impl ManifestComparison {
    pub(crate) fn new(
        state: &SimulationState,
        actor: &str,
        budget: &ByteBudget,
    ) -> Result<Self, ExecutionError> {
        let count = state
            .activity
            .library
            .acquisitions
            .get(actor)
            .map_or(0, IndexMap::len);
        let comparisons = budget.reserve(
            map_storage::<String, bool>(count)
                .and_then(|bytes| bytes.checked_add(actor.len()))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let (manifest, storage) = super::format::manifest_shape(state, budget)?;
        Ok(Self {
            installed: Arc::clone(&state.installed),
            actor: actor.to_owned(),
            manifest,
            comparisons: IndexMap::with_capacity(count),
            _manifest: storage,
            _comparisons: comparisons,
        })
    }

    pub(super) fn actor(&self) -> &str {
        &self.actor
    }

    pub(super) fn matches(
        &mut self,
        state: &SimulationState,
        method: &models::LearningMethod,
        budget: &ByteBudget,
    ) -> Result<bool, ExecutionError> {
        if !Arc::ptr_eq(&self.installed, &state.installed) {
            return Err(ExecutionError::InvalidCheckpoint);
        }
        let matches = if let Some(&matches) = self.comparisons.get(method.manifest()) {
            matches
        } else {
            let matches = matches_manifest(method, &self.manifest, budget)?;
            self._comparisons.resize(
                self._comparisons
                    .bytes()
                    .checked_add(method.manifest().len())
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            self.comparisons
                .insert(method.manifest().to_owned(), matches);
            matches
        };
        Ok(matches && matches_roles(state, method, budget)?)
    }
}

/// On restore, check the saved declaration even for a dormant method. A
/// changed install may leave history, but cannot make a new operation valid.
pub(crate) fn validate_installed_methods(
    state: &SimulationState,
    budget: &ByteBudget,
) -> Result<(), crate::install::InstallError> {
    use crate::install::InstallError;
    let methods = &state.activity.library.methods;
    if methods.is_empty() {
        return Ok(());
    }
    let (current, _storage) =
        super::format::manifest_shape(state, budget).map_err(|_| InstallError::CurrentFormat)?;
    for method in methods.values() {
        let raw = method.manifest();
        let _decode = budget
            .reserve(
                crate::experience::encoded_body_bound(raw).map_err(|_| InstallError::Capacity)?,
            )
            .map_err(|_| InstallError::Capacity)?;
        let saved: SqlCell = serde_json::from_str(raw).map_err(|_| InstallError::CurrentFormat)?;
        let selected = saved
            .get("reusableCommands")
            .and_then(SqlCell::as_array)
            .ok_or(InstallError::CurrentFormat)?;
        let children = method
            .body()
            .get("root")
            .and_then(|root| root.get("children"))
            .and_then(SqlCell::as_array)
            .ok_or(InstallError::CurrentFormat)?;
        if children.iter().any(|node| {
            node.get("command")
                .and_then(SqlCell::as_str)
                .is_none_or(|command| !selected.iter().any(|item| item.as_str() == Some(command)))
        }) || (saved == current
            && super::practical::preparations_current(
                children,
                &state.installed.retained.preparations,
            )
            && !super::practical::validate_practical_shape(
                method.body(),
                Some(&state.installed.retained.preparations),
            ))
        {
            return Err(InstallError::CurrentFormat);
        }
    }
    Ok(())
}

fn matches_manifest(
    method: &models::LearningMethod,
    manifest: &SqlCell,
    budget: &ByteBudget,
) -> Result<bool, ExecutionError> {
    let _decode = budget.reserve(
        crate::experience::encoded_body_bound(method.manifest())
            .map_err(|_| ExecutionError::Capacity)?,
    )?;
    let expected: SqlCell =
        serde_json::from_str(method.manifest()).map_err(|_| ExecutionError::Invariant)?;
    Ok(&expected == manifest)
}

fn matches_roles(
    state: &SimulationState,
    method: &models::LearningMethod,
    budget: &ByteBudget,
) -> Result<bool, ExecutionError> {
    let roles = method
        .body()
        .get("roles")
        .and_then(SqlCell::as_object)
        .ok_or(ExecutionError::Invariant)?;
    for role in roles.values() {
        if let Some(host) = role.get("targetHost") {
            let _decode = budget.reserve(
                crate::encoding::json_record_len(host)
                    .map_err(|_| ExecutionError::Invariant)?
                    .checked_mul(4)
                    .ok_or(ExecutionError::Capacity)?,
            )?;
            let pin: crate::values::DefinitionPin = serde_json::from_str(
                &crate::encoding::json_record(host).map_err(|_| ExecutionError::Invariant)?,
            )
            .map_err(|_| ExecutionError::Invariant)?;
            if !state.installed.manifest.activity_hosts.contains(&pin) {
                return Ok(false);
            }
        }
        let mut pins = [None, None];
        if let Some(id) = role.get("definitionId").and_then(SqlCell::as_str) {
            pins[0] = Some((
                id,
                role.get("definitionVersion"),
                role.get("definitionDigest"),
            ));
        }
        if let Some(pin) = role.get("gatheredDefinition") {
            if let Some(id) = pin.get("id").and_then(SqlCell::as_str) {
                pins[1] = Some((id, pin.get("version"), pin.get("digest")));
            }
        }
        for (id, version, digest) in pins.into_iter().flatten() {
            // Item JSON has no digest field. The installer computes the
            // canonical pin once for claims, recipes and learned item roles.
            let Some(item) = state.installed.retained.items.get(id) else {
                return Ok(false);
            };
            if version.and_then(SqlCell::as_u64) != Some(item.pin.version)
                || digest.and_then(SqlCell::as_str) != Some(item.pin.digest.as_str())
            {
                return Ok(false);
            }
        }
    }
    Ok(true)
}
