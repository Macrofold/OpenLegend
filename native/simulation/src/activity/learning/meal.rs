//! A preparation pins its installed recipe; consuming a product resolves the
//! actual earlier receipt rather than selecting an older compatible lot.
use super::practical::{
    ItemArgument, OutputReference, invoke, literal, no_outputs, role, selected,
};
use crate::commands::{ActivityOutput, NativeCommand};
use crate::execution::ExecutionError;
use crate::food_preparation::InstalledPreparation;
use crate::host::retained_size::map_storage;
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::simulation::InstalledWorld;
use crate::text::JsText;
use indexmap::IndexMap;

pub(crate) struct Preparation<'a> {
    pub key: &'a JsText,
    pub purpose: &'a JsText,
    pub recipe: &'a InstalledPreparation,
    arguments: &'a IndexMap<String, SqlCell>,
    pub heat_role: &'a str,
}

pub(crate) struct Consumption<'a> {
    pub key: &'a JsText,
    pub purpose: &'a JsText,
    pub output: OutputReference<'a>,
}

/// Read the exact preparation arguments even when the installed recipe has
/// changed. Historical definitions retain their original pin and input ports.
pub(super) fn preparation_fields(
    node: &SqlCell,
) -> Option<(&IndexMap<String, SqlCell>, &str, &str, u64, &str)> {
    invoke(node, "cook")?;
    let args = node.get("args")?.as_object()?;
    let heat = role(args.get("heatId")?)?;
    let id = literal(args.get("preparationId")?)?.as_str()?;
    let version = literal(args.get("preparationVersion")?)?.as_u64()?;
    let digest = literal(args.get("preparationDigest")?)?.as_str()?;
    if !crate::values::is_safe_record_id(id)
        || version == 0
        || digest.is_empty()
        || args.len() <= 4
        || args.iter().any(|(field, value)| {
            ![
                "heatId",
                "preparationId",
                "preparationVersion",
                "preparationDigest",
            ]
            .contains(&field.as_str())
                && (field
                    .strip_prefix("input:")
                    .is_none_or(|role| !crate::food_preparation::valid_role(role))
                    || ItemArgument::new(value).is_none())
        })
    {
        return None;
    }
    Some((args, heat, id, version, digest))
}

impl<'a> Preparation<'a> {
    pub fn new(node: &'a SqlCell, world: &'a InstalledWorld) -> Option<Self> {
        let (key, purpose) = invoke(node, "cook")?;
        let (arguments, heat_role, id, version, digest) = preparation_fields(node)?;
        let recipe = world.retained.preparations.get(id)?;
        if recipe.pin.version != version
            || recipe.pin.digest != digest
            || arguments.len() != 4 + recipe.definition.inputs.len()
            || recipe
                .definition
                .inputs
                .iter()
                .any(|ingredient| field_item(arguments, &ingredient.role).is_none())
        {
            return None;
        }
        Some(Self {
            key,
            purpose,
            recipe,
            arguments,
            heat_role,
        })
    }

    pub fn ingredient(&self, ingredient: &str) -> Option<ItemArgument<'a>> {
        field_item(self.arguments, ingredient)
    }

    pub fn ingredient_role(&self, ingredient: &str) -> Option<&'a str> {
        match self.ingredient(ingredient)? {
            ItemArgument::Role(role) => Some(role),
            ItemArgument::Output(_) => None,
        }
    }

    pub fn matches(&self, bindings: &SqlCell, outputs: &SqlCell, command: &NativeCommand) -> bool {
        let NativeCommand::Cook {
            heat_id,
            definition,
            inputs,
            ..
        } = command
        else {
            return false;
        };
        *definition == self.recipe.pin
            && selected(bindings, self.heat_role) == Some(heat_id.as_str())
            && self.recipe.matches_inputs(inputs)
            && inputs.iter().all(|(ingredient, lot)| {
                self.ingredient(ingredient)
                    .and_then(|item| item.resolve(bindings, outputs))
                    == Some(lot.as_str())
            })
    }

    pub fn bind(
        &self,
        id: &str,
        actor: &str,
        bindings: &SqlCell,
        outputs: &SqlCell,
        budget: &ByteBudget,
    ) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
        let heat = selected(bindings, self.heat_role).ok_or(ExecutionError::UnsupportedFamily)?;
        let count = self.recipe.definition.inputs.len();
        // Fund only this recipe's selected inputs. Earlier receipts can
        // cover many unrelated steps in the learned sequence.
        let mut bytes = map_storage::<String, String>(count).ok_or(ExecutionError::Capacity)?;
        let lot_for = |role: &str| {
            self.ingredient(role)
                .and_then(|item| item.resolve(bindings, outputs))
                .ok_or(ExecutionError::InvalidCheckpoint)
        };
        for ingredient in &self.recipe.definition.inputs {
            let lot = lot_for(&ingredient.role)?;
            bytes = bytes
                .checked_add(ingredient.role.len() + lot.len())
                .ok_or(ExecutionError::Capacity)?;
        }
        let _workspace = budget.reserve(bytes)?;
        let mut inputs = IndexMap::with_capacity(count);
        for ingredient in &self.recipe.definition.inputs {
            let lot = lot_for(&ingredient.role)?;
            inputs.insert(ingredient.role.clone(), lot.to_owned());
        }
        NativeCommand::learned_preparation(
            id,
            actor,
            self.purpose,
            heat,
            &self.recipe.pin,
            inputs,
            budget,
        )
    }
}

pub(super) fn field_item<'a>(
    arguments: &'a IndexMap<String, SqlCell>,
    ingredient: &str,
) -> Option<ItemArgument<'a>> {
    arguments.iter().find_map(|(field, value)| {
        (field.strip_prefix("input:")? == ingredient).then_some(())?;
        ItemArgument::new(value)
    })
}

impl<'a> Consumption<'a> {
    pub fn new(node: &'a SqlCell) -> Option<Self> {
        let (key, purpose) = invoke(node, "eat")?;
        if !no_outputs(node) {
            return None;
        }
        let args = node.get("args")?.as_object()?;
        if args.len() != 1 {
            return None;
        }
        let output = OutputReference::new(args.get("itemId")?)?;
        Some(Self {
            key,
            purpose,
            output,
        })
    }

    pub fn requirement(&self) -> (&'a str, u64) {
        (self.output.port, self.output.quantity)
    }

    pub fn product<'b>(&self, outputs: &'b SqlCell) -> Option<&'b str> {
        self.output.product(outputs)
    }

    pub fn matches(&self, outputs: &SqlCell, command: &NativeCommand) -> bool {
        matches!(command, NativeCommand::Eat { item_id, .. }
            if self.product(outputs) == Some(item_id.as_str()))
    }
}

/// Preserve the actual item identity chosen by the ordinary inventory owner.
/// The caller funds this row as part of the plan's atomic result write.
pub(crate) fn produced(output: &ActivityOutput) -> SqlCell {
    super::normalize::object([
        ("port", super::normalize::string(output.port.as_str())),
        ("itemId", super::normalize::string(output.item_id.as_str())),
        (
            "definitionId",
            super::normalize::string(output.definition_id.as_str()),
        ),
        ("quantity", SqlCell::Number(output.quantity.into())),
    ])
}
