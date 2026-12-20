use super::*;
use crate::host::retained_size::{HeapBytes, heap_sum};
use crate::host::{ByteBudget, ResidentReservation};
use std::mem::size_of;

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub(super) enum BindingKind {
    Object,
    Place,
}
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct BindingField {
    pub kind: BindingKind,
    pub output: bool,
    #[serde(rename = "self")]
    pub self_allowed: bool,
}
#[derive(Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct CommandFields {
    pub required: Vec<String>,
    #[serde(default)]
    pub optional: Vec<String>,
    pub bindings: IndexMap<String, BindingField>,
    pub literals: Vec<String>,
    #[serde(skip)]
    enabled: bool,
}
/// The flattened activity field for one installed Cook ingredient role.
pub(super) fn cook_input_role(field: &str) -> Option<&str> {
    field
        .strip_prefix("input:")
        .filter(|role| crate::food_preparation::valid_role(role))
}

const COOK_INPUT: BindingField = BindingField {
    kind: BindingKind::Object,
    output: true,
    self_allowed: false,
};

impl CommandFields {
    pub(super) fn binding(&self, command: &str, field: &str) -> Option<&BindingField> {
        self.bindings.get(field).or_else(|| {
            (command == "cook" && cook_input_role(field).is_some()).then_some(&COOK_INPUT)
        })
    }
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct LearningLanguage {
    commands: IndexMap<String, CommandFields>,
    preparation: LearningPreparationLimits,
    failure_codes: Vec<String>,
}
#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct LearningPreparationLimits {
    pub page: usize,
    pub rows: usize,
    pub bytes: usize,
    pub link_passes: usize,
}
pub(crate) struct InstalledLearningLanguage {
    pub(super) commands: IndexMap<String, CommandFields>,
    pub(super) preparation: LearningPreparationLimits,
    pub(super) failure_codes: Vec<String>,
    _storage: ResidentReservation,
}
impl InstalledLearningLanguage {
    pub(crate) fn permits_replay(&self, command: &str) -> bool {
        self.commands
            .get(command)
            .is_some_and(|fields| fields.enabled)
    }
}
impl HeapBytes for BindingField {
    fn heap_bytes(&self) -> Option<usize> {
        Some(0)
    }
}
impl HeapBytes for CommandFields {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.required.heap_bytes()?,
            self.optional.heap_bytes()?,
            self.bindings.heap_bytes()?,
            self.literals.heap_bytes()?,
        ])
    }
}
impl HeapBytes for LearningLanguage {
    fn heap_bytes(&self) -> Option<usize> {
        self.commands
            .heap_bytes()?
            .checked_add(self.failure_codes.heap_bytes()?)
    }
}
impl LearningLanguage {
    pub(crate) fn install(
        mut self,
        selected: &[String],
        budget: &ByteBudget,
    ) -> Result<InstalledLearningLanguage, crate::install::InstallError> {
        let bytes = self
            .heap_bytes()
            .and_then(|n| {
                n.checked_add(size_of::<InstalledLearningLanguage>() + 2 * size_of::<usize>())
            })
            .ok_or(crate::install::InstallError::Capacity)?;
        let storage = budget
            .reserve_record(bytes)
            .map_err(|_| crate::install::InstallError::Capacity)?;
        // Requested composition, world selection and actual host support
        // are separate. Compile their intersection once for bounded reads.
        for (i, command) in selected.iter().enumerate() {
            let fields = self
                .commands
                .get_mut(command)
                .ok_or(crate::install::InstallError::CurrentFormat)?;
            if selected[..i].contains(command) {
                return Err(crate::install::InstallError::CurrentFormat);
            }
            fields.enabled = matches!(command.as_str(), "gather" | "tend-fire" | "cook" | "eat");
        }
        for (command, fields) in &self.commands {
            if !is_safe_record_id(command)
                || fields
                    .required
                    .iter()
                    .chain(&fields.optional)
                    .any(|field| !is_safe_record_id(field))
                || fields.bindings.keys().any(|field| {
                    !fields.required.contains(field) && !fields.optional.contains(field)
                })
            {
                return Err(crate::install::InstallError::CurrentFormat);
            }
        }
        Ok(InstalledLearningLanguage {
            commands: self.commands,
            preparation: self.preparation,
            failure_codes: self.failure_codes,
            _storage: storage,
        })
    }
}
