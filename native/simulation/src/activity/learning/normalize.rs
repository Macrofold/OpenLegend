//! Structural learning is derived from real scoped attempts. Template roles
//! preserve their first-use order; personal bindings never enter the signature.
use super::history::LearningHistory;
use super::*;
use crate::execution::ExecutionError;
use crate::host::retained_size::{HeapBytes, map_storage};
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::text::JsText;
use std::mem::size_of;

pub(super) fn object<const N: usize>(fields: [(&str, SqlCell); N]) -> SqlCell {
    SqlCell::Object(fields.into_iter().map(|(k, v)| (k.to_owned(), v)).collect())
}
pub(super) fn string(value: impl Into<JsText>) -> SqlCell {
    SqlCell::Text(value.into())
}
pub(super) fn strings<'a>(values: impl IntoIterator<Item = &'a str>) -> SqlCell {
    SqlCell::Array(values.into_iter().map(|s| string(s)).collect())
}
fn number(n: usize) -> SqlCell {
    SqlCell::Number(n.into())
}
pub(super) fn current_preparation<'a>(
    preparations: &'a IndexMap<String, crate::food_preparation::InstalledPreparation>,
    definition: &crate::values::DefinitionPin,
) -> Option<&'a crate::food_preparation::InstalledPreparation> {
    preparations
        .get(&definition.id)
        .filter(|recipe| recipe.pin == *definition)
}

/// Recheck the historical Cook dependency at a fresh learning boundary. The
/// prior command and results remain immutable even when this pin changes.
pub(super) fn current_preparation_for_learning(
    preparations: &IndexMap<String, crate::food_preparation::InstalledPreparation>,
    command: &crate::commands::NativeCommand,
) -> bool {
    match command {
        crate::commands::NativeCommand::Cook { definition, .. } => {
            current_preparation(preparations, definition).is_some()
        }
        _ => true,
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct NormalizedActivity {
    pub shape: SqlCell,
    pub occurrence_ids: Vec<String>,
    pub bindings: SqlCell,
    #[serde(skip)]
    pub storage: ByteReservation,
}
impl NormalizedActivity {
    pub fn name(&self) -> &JsText {
        self.shape
            .get("root")
            .and_then(|r| r.get("name"))
            .and_then(SqlCell::as_text)
            .expect("constructed name")
    }
}
pub(super) struct NormalizationRead<'a> {
    pub history: &'a LearningHistory,
    pub installed: &'a crate::simulation::InstalledWorld,
    pub language: &'a InstalledLearningLanguage,
    pub preparations: &'a IndexMap<String, crate::food_preparation::InstalledPreparation>,
    pub limits: &'a ActivityLimits,
    pub names: &'a [Option<JsText>],
    pub manifest: &'a str,
}
impl NormalizationRead<'_> {
    pub fn normalize(
        &self,
        selected: &[usize],
        incomplete: bool,
        budget: &ByteBudget,
    ) -> Result<Option<NormalizedActivity>, ExecutionError> {
        let limits = self.limits;
        if incomplete
            || selected.len() < 2
            || selected.len() as u64 + 1 > limits.nodes
            || limits.depth < 1
            || selected.len() as u64 + 1 > limits.expanded_work
        {
            return Ok(None);
        }
        for &at in selected {
            let row = &self.history.rows[at];
            let entry = &row.entry;
            if row.denied
                || entry.actor_id != self.history.actor
                || entry.revoked == Some(true)
                || !row.result_eligible
                || entry.no_learning_control == Some(true)
                || entry.status != ActivityStatus::Completed
                || entry.incomplete == Some(true)
                || !self.language.permits_replay(entry.command.kind())
                || self
                    .names
                    .get(at)
                    .and_then(Option::as_ref)
                    .is_none_or(|name| {
                        name.trim_is_empty() || name.units_len() as u64 > limits.text
                    })
            {
                return Ok(None);
            }
        }
        let bytes = selected
            .iter()
            .try_fold(
                self.manifest
                    .len()
                    .checked_mul(2)
                    .ok_or(ExecutionError::Capacity)?,
                |sum, &at| {
                    self.history.rows[at]
                        .entry
                        .live_heap_bytes()
                        .and_then(|n| n.checked_mul(5))
                        .and_then(|n| {
                            n.checked_add(
                                self.history.rows[at]
                                    .entry
                                    .command
                                    .source_edit_heap_bound(0)?,
                            )
                        })
                        .and_then(|n| n.checked_add(sum))
                        .ok_or(ExecutionError::Capacity)
                },
            )?
            .checked_add(
                map_storage::<String, SqlCell>(
                    selected
                        .len()
                        .checked_mul(8)
                        .ok_or(ExecutionError::Capacity)?,
                )
                .ok_or(ExecutionError::Capacity)?,
            )
            .and_then(|n| n.checked_add(selected.len().checked_mul(size_of::<SqlCell>() * 32)?))
            .ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(bytes)?;
        let mut roles: IndexMap<String, SqlCell> = IndexMap::new();
        let mut bindings = IndexMap::new();
        let mut identities: IndexMap<String, String> = IndexMap::new();
        let mut outputs = IndexMap::<&str, (usize, &str, &str)>::new();
        let mut children = Vec::with_capacity(selected.len());
        let mut occurrence_ids = Vec::with_capacity(selected.len());
        for (index, &at) in selected.iter().enumerate() {
            let entry = &self.history.rows[at].entry;
            let fields: SqlCell = serde_json::from_str(entry.command.source_encoding())
                .map_err(|_| ExecutionError::Invariant)?;
            let SqlCell::Object(mut fields) = fields else {
                return Err(ExecutionError::UnsupportedFamily);
            };
            let (cook_quantities, _cook_workspace) =
                if let crate::commands::NativeCommand::Cook {
                    definition, inputs, ..
                } = &entry.command
                {
                    let Some(recipe) = current_preparation(self.preparations, definition)
                        .filter(|recipe| recipe.matches_inputs(inputs))
                    else {
                        // Historical outcomes remain exact, but a changed recipe cannot
                        // supply the ingredient quantities for a new replayable method.
                        return Ok(None);
                    };
                    let Some(SqlCell::Object(source_inputs)) = fields.shift_remove("inputs") else {
                        return Err(ExecutionError::Invariant);
                    };
                    let field_count = fields
                        .len()
                        .checked_add(source_inputs.len())
                        .ok_or(ExecutionError::Capacity)?;
                    let role_names = source_inputs
                        .keys()
                        .try_fold(0_usize, |bytes, role| {
                            bytes.checked_add(role.len() + "input:".len())
                        })
                        .ok_or(ExecutionError::Capacity)?;
                    let workspace = budget.reserve(
                        map_storage::<String, SqlCell>(field_count)
                            .and_then(|bytes| bytes.checked_add(role_names))
                            .and_then(|bytes| {
                                bytes.checked_add(map_storage::<&str, u64>(source_inputs.len())?)
                            })
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    fields
                        .try_reserve(source_inputs.len())
                        .map_err(|_| ExecutionError::Capacity)?;
                    // Match Source's activityCommandFields order. The stored source
                    // command remains unchanged with its original exact lot IDs.
                    for (role, item) in source_inputs {
                        fields.insert(format!("input:{role}"), item);
                    }
                    let quantities = recipe
                        .definition
                        .inputs
                        .iter()
                        .map(|ingredient| (ingredient.role.as_str(), ingredient.quantity))
                        .collect::<IndexMap<_, _>>();
                    (Some(quantities), Some(workspace))
                } else {
                    (None, None)
                };
            let command = entry.command.kind();
            let syntax = &self.language.commands[command];
            let mut args = IndexMap::new();
            for (field, value) in &fields {
                if [
                    "id",
                    "actorId",
                    "type",
                    "purpose",
                    "chosenPurpose",
                    "humanInitiated",
                ]
                .contains(&field.as_str())
                {
                    continue;
                }
                let binding = syntax.binding(command, field);
                if let (Some(value), Some(rule)) = (
                    value.as_str(),
                    binding.filter(|b| b.kind == super::syntax::BindingKind::Object),
                ) {
                    if let Some(&(producer, source, port)) =
                        outputs.get(value).filter(|_| rule.output)
                    {
                        let quantity = match (
                            cook_quantities.as_ref(),
                            super::syntax::cook_input_role(field),
                        ) {
                            (Some(quantities), Some(role)) => {
                                *quantities.get(role).ok_or(ExecutionError::Invariant)?
                            }
                            _ => 1,
                        };
                        // Matching lot IDs alone cannot distinguish a real debit
                        // from older stock merged into the same stack.
                        if !entry.connections.iter().any(|link| {
                            link.from == source
                                && link.relation == ConnectionKind::Material
                                && link.port.as_deref() == Some(port)
                                && link
                                    .quantity
                                    .is_some_and(|actual| actual >= quantity as f64)
                        }) {
                            return Ok(None);
                        }
                        args.insert(
                            field.clone(),
                            object([
                                ("output", string(format!("step{producer}"))),
                                ("port", string(port)),
                                ("quantity", SqlCell::Number(quantity.into())),
                            ]),
                        );
                        continue;
                    }
                    let myself = rule.self_allowed && value == self.history.actor;
                    let identity = if myself {
                        format!("self:{value}")
                    } else {
                        value.to_owned()
                    };
                    let role = if let Some(role) = identities.get(&identity) {
                        role.clone()
                    } else {
                        let role = format!("object{}", identities.len() + 1);
                        let found = entry.objects.get(value);
                        if !myself && found.is_none() {
                            return Ok(None);
                        }
                        let mut spec = IndexMap::new();
                        spec.insert("commandFields".to_owned(), SqlCell::Array(Vec::new()));
                        spec.insert(
                            "kind".to_owned(),
                            string(if myself { "self" } else { "object" }),
                        );
                        if !myself {
                            let found = found.ok_or(ExecutionError::Invariant)?;
                            if let Some(id) = &found.definition_id {
                                spec.insert("definitionId".to_owned(), string(id.as_str()));
                                if let Some(version) = found.definition_version {
                                    spec.insert(
                                        "definitionVersion".to_owned(),
                                        SqlCell::Number(version.into()),
                                    );
                                }
                                if let Some(digest) = &found.definition_digest {
                                    spec.insert(
                                        "definitionDigest".to_owned(),
                                        string(digest.as_str()),
                                    );
                                }
                            } else {
                                spec.insert("entityKind".to_owned(), string(found.kind.as_str()));
                            }
                        }

                        roles.insert(role.clone(), SqlCell::Object(spec));
                        bindings.insert(role.clone(), string(value));
                        identities.insert(identity, role.clone());
                        role
                    };
                    let Some(SqlCell::Object(spec)) = roles.get_mut(&role) else {
                        return Err(ExecutionError::Invariant);
                    };
                    // Include the installed target constraint in the role signature,
                    // including when different commands use the same hearth.
                    let constraint = match (command, field.as_str()) {
                        ("gather", "targetId") => {
                            let Some(pin) = entry.gathered_definition.as_ref() else {
                                return Ok(None);
                            };
                            if self
                                .installed
                                .retained
                                .items
                                .get(&pin.id)
                                .is_none_or(|item| item.pin != *pin)
                            {
                                return Ok(None);
                            }
                            Some(("gatheredDefinition", pin))
                        }
                        ("tend-fire", "targetId") => {
                            let Some(rule) = self.installed.fire_care.as_ref() else {
                                return Ok(None);
                            };
                            Some(("targetHost", &rule.value().host))
                        }
                        _ => None,
                    };
                    if let Some((key, pin)) = constraint {
                        let value = object([
                            ("id", string(pin.id.as_str())),
                            ("version", SqlCell::Number(pin.version.into())),
                            ("digest", string(pin.digest.as_str())),
                        ]);
                        if spec.get(key).is_some_and(|prior| prior != &value) {
                            return Ok(None);
                        }
                        spec.insert(key.into(), value);
                    }
                    let fields = spec
                        .get_mut("commandFields")
                        .and_then(|v| {
                            if let SqlCell::Array(a) = v {
                                Some(a)
                            } else {
                                None
                            }
                        })
                        .ok_or(ExecutionError::Invariant)?;
                    if !fields.iter().any(|v| v.as_str() == Some(field)) {
                        fields.push(string(field.as_str()));
                    }
                    args.insert(field.clone(), object([("role", string(role.as_str()))]));
                } else if syntax.literals.contains(field)
                    && matches!(
                        value,
                        SqlCell::Text(_) | SqlCell::Number(_) | SqlCell::Bool(_)
                    )
                {
                    args.insert(field.clone(), object([("literal", value.clone())]));
                } else {
                    return Ok(None);
                }
            }
            let key = format!("step{}", index + 1);
            let mut child = IndexMap::new();
            child.insert("kind".to_owned(), string("invoke"));
            child.insert("key".to_owned(), string(key.as_str()));
            child.insert(
                "name".to_owned(),
                SqlCell::Text(
                    self.names[at]
                        .as_ref()
                        .ok_or(ExecutionError::Invariant)?
                        .clone(),
                ),
            );
            child.insert("command".to_owned(), string(entry.command.kind()));
            child.insert("args".to_owned(), SqlCell::Object(args));
            if !entry.outputs.is_empty() {
                let mut held = Vec::with_capacity(entry.outputs.len());
                for output in &entry.outputs {
                    held.push(object([
                        ("port", string(output.port.as_str())),
                        ("definitionId", string(output.definition_id.as_str())),
                        (
                            "quantity",
                            SqlCell::Number(serde_json::Number::from(output.quantity)),
                        ),
                    ]));
                    outputs.insert(&output.item_id, (index + 1, &entry.id, &output.port));
                }
                child.insert("outputs".to_owned(), SqlCell::Array(held));
            }
            children.push(SqlCell::Object(child));
            occurrence_ids.push(entry.id.clone());
        }
        let mut units = Vec::new();
        for (index, child) in children.iter().enumerate() {
            if index != 0 {
                units.extend(", then ".encode_utf16());
            }
            units.extend(
                child
                    .get("name")
                    .and_then(SqlCell::as_text)
                    .ok_or(ExecutionError::Invariant)?
                    .units(),
            );
        }
        units.truncate(usize::try_from(limits.text).map_err(|_| ExecutionError::Capacity)?);
        let name = JsText::from_units(units);
        let shape = object([
            (
                "root",
                object([
                    ("kind", string("sequence")),
                    ("name", SqlCell::Text(name)),
                    ("children", SqlCell::Array(children)),
                ]),
            ),
            ("roles", SqlCell::Object(roles)),
            ("manifest", string(self.manifest)),
            ("executable", SqlCell::Bool(true)),
        ]);
        // Only complete forms supported by the same parser used for replay
        // may consume an assessment slot or reinforce an acquisition.
        if !super::practical::validate_practical_shape(&shape, Some(self.preparations)) {
            return Ok(None);
        }
        let bindings = SqlCell::Object(bindings);
        storage.resize(
            shape
                .heap_bytes()
                .and_then(|n| n.checked_add(bindings.heap_bytes()?))
                .and_then(|n| n.checked_add(occurrence_ids.heap_bytes()?))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        Ok(Some(NormalizedActivity {
            shape,
            occurrence_ids,
            bindings,
            storage,
        }))
    }
}
