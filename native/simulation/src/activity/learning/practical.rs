//! Typed arguments for the finite practical learned frontier. Bindings select
//! current objects; an output reference resolves only a genuine earlier receipt.
use crate::commands::NativeCommand;
use crate::execution::ExecutionError;
use crate::fire_care::FireOperation;
use crate::food_preparation::InstalledPreparation;
use crate::gathering::GatheringMode;
use crate::host::{ByteBudget, ByteReservation};
use crate::records::SqlCell;
use crate::text::JsText;
use indexmap::IndexMap;

pub(super) fn invoke<'a>(node: &'a SqlCell, command: &str) -> Option<(&'a JsText, &'a JsText)> {
    if node.get("kind")?.as_str()? != "invoke"
        || node.get("command")?.as_str()? != command
        || node.get("requirements").is_some_and(|requirements| {
            requirements
                .as_array()
                .is_none_or(|items| !items.is_empty())
        })
    {
        return None;
    }
    Some((node.get("key")?.as_text()?, node.get("name")?.as_text()?))
}

pub(super) fn role(argument: &SqlCell) -> Option<&str> {
    (argument.object_len()? == 1).then_some(())?;
    argument.get("role")?.as_str()
}

pub(super) fn literal(argument: &SqlCell) -> Option<&SqlCell> {
    (argument.object_len()? == 1).then_some(())?;
    argument.get("literal")
}

pub(super) fn selected<'a>(bindings: &'a SqlCell, role: &str) -> Option<&'a str> {
    bindings
        .get(role)?
        .as_str()
        .filter(|id| crate::values::is_safe_record_id(id))
}

#[derive(Clone, Copy)]
pub(crate) enum ItemArgument<'a> {
    Role(&'a str),
    Output(OutputReference<'a>),
}

#[derive(Clone, Copy)]
pub(crate) struct OutputReference<'a> {
    pub step: &'a str,
    pub port: &'a str,
    pub quantity: u64,
}

impl<'a> OutputReference<'a> {
    pub(super) fn new(arg: &'a SqlCell) -> Option<Self> {
        if arg.object_len()? != 3 {
            return None;
        }
        let quantity = arg.get("quantity")?.as_u64()?;
        (quantity > 0).then_some(())?;
        Some(Self {
            step: arg.get("output")?.as_str()?,
            port: arg.get("port")?.as_str()?,
            quantity,
        })
    }

    /// Both supported output producers use the material definition as port.
    /// Reject absent, ambiguous or insufficient receipts, even if stock exists.
    pub fn product<'b>(&self, outputs: &'b SqlCell) -> Option<&'b str> {
        let mut matches = outputs.get(self.step)?.as_array()?.iter().filter(|output| {
            output.get("port").and_then(SqlCell::as_str) == Some(self.port)
                && output.get("definitionId").and_then(SqlCell::as_str) == Some(self.port)
                && output
                    .get("quantity")
                    .and_then(SqlCell::as_u64)
                    .is_some_and(|quantity| quantity >= self.quantity)
        });
        let output = matches.next()?;
        if matches.next().is_some() {
            return None;
        }
        output
            .get("itemId")?
            .as_str()
            .filter(|id| crate::values::is_safe_record_id(id))
    }
}

impl<'a> ItemArgument<'a> {
    pub(super) fn new(arg: &'a SqlCell) -> Option<Self> {
        role(arg)
            .map(Self::Role)
            .or_else(|| OutputReference::new(arg).map(Self::Output))
    }

    pub fn resolve<'b>(&self, bindings: &'b SqlCell, outputs: &'b SqlCell) -> Option<&'b str> {
        match self {
            Self::Role(role) => selected(bindings, role),
            Self::Output(reference) => reference.product(outputs),
        }
    }
}

/// A receipt names the producing step. The live item ledger proves that
/// its contribution is still present, including after a transfer or split.
/// A replenished or mixed stack cannot satisfy an exact output reference.
impl crate::activity::ActivityState {
    pub(crate) fn learned_output_missing(
        &self,
        actor: &str,
        plan: &crate::plans::ActorPlan,
        queued: bool,
    ) -> bool {
        let Some(execution) = plan.activity.as_ref() else {
            return false;
        };
        let Some(id) = execution.method_id.as_deref() else {
            return false;
        };
        let Some(nodes) = self
            .library
            .methods
            .get(id)
            .and_then(|method| method.body().get("root")?.get("children")?.as_array())
        else {
            return false;
        }; // The normal acquisition check handles withdrawal.
        let position = (execution.serial as usize).saturating_sub(usize::from(queued));
        let Some(args) = nodes
            .get(position)
            .and_then(|node| node.get("args")?.as_object())
        else {
            return false;
        };
        args.values()
            .filter_map(OutputReference::new)
            .any(|reference| {
                let Some(item) = reference.product(&execution.outputs) else {
                    return true;
                };
                let Some([source]) = self.items.get(item).map(Vec::as_slice) else {
                    return true;
                };
                let producer =
                    crate::plans::ActivityExecution::step_serial(&plan.id, &source.occurrence_id)
                        .and_then(|serial| {
                            nodes.get(usize::try_from(serial).ok()?.checked_sub(1)?)
                        });
                source.actor_id != actor
                    || source.port != reference.port
                    || source.ambiguous == Some(true)
                    || source.quantity < reference.quantity as f64
                    || producer.and_then(|node| node.get("key")?.as_str()) != Some(reference.step)
            })
    }
}

pub(crate) struct Gathering<'a> {
    pub key: &'a JsText,
    pub purpose: &'a JsText,
    pub source_role: &'a str,
    pub mode: GatheringMode,
    pub tool_role: Option<&'a str>,
}

impl<'a> Gathering<'a> {
    pub(super) fn new(node: &'a SqlCell) -> Option<Self> {
        let (key, purpose) = invoke(node, "gather")?;
        let args = node.get("args")?.as_object()?;
        let source_role = role(args.get("targetId")?)?;
        let tool_role = match args.get("itemId") {
            Some(item) => Some(role(item)?),
            None => None,
        };
        let mode = match args.get("gatheringMode") {
            Some(mode) => match literal(mode)?.as_str()? {
                "available-tools" => GatheringMode::AvailableTools,
                "bare-hands" => GatheringMode::BareHands,
                "carried-tool" => GatheringMode::CarriedTool,
                "equipped-tool" => GatheringMode::EquippedTool,
                _ => return None,
            },
            None if tool_role.is_some() => GatheringMode::EquippedTool,
            None => GatheringMode::AvailableTools,
        };
        if args.len()
            != 1 + usize::from(tool_role.is_some())
                + usize::from(args.contains_key("gatheringMode"))
            || tool_role.is_some()
                != matches!(
                    mode,
                    GatheringMode::CarriedTool | GatheringMode::EquippedTool
                )
        {
            return None;
        }
        Some(Self {
            key,
            purpose,
            source_role,
            mode,
            tool_role,
        })
    }

    pub(super) fn matches(&self, bindings: &SqlCell, command: &NativeCommand) -> bool {
        matches!(command, NativeCommand::Gather { target_id, tool, .. }
            if selected(bindings, self.source_role) == Some(target_id.as_str())
                && tool.mode == self.mode
                && self.tool_role.and_then(|role| selected(bindings, role)) == tool.item_id.as_deref())
    }

    pub(super) fn bind(
        &self,
        id: &str,
        actor: &str,
        bindings: &SqlCell,
        budget: &ByteBudget,
    ) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
        let target =
            selected(bindings, self.source_role).ok_or(ExecutionError::UnsupportedFamily)?;
        let tool = match self.tool_role {
            Some(role) => Some(selected(bindings, role).ok_or(ExecutionError::UnsupportedFamily)?),
            None => None,
        };
        NativeCommand::learned_gather(id, actor, self.purpose, target, self.mode, tool, budget)
    }
}

pub(crate) struct Fire<'a> {
    pub key: &'a JsText,
    pub purpose: &'a JsText,
    pub heat_role: &'a str,
    pub operation: FireOperation,
    pub item: Option<ItemArgument<'a>>,
}

impl<'a> Fire<'a> {
    pub(super) fn new(node: &'a SqlCell) -> Option<Self> {
        let (key, purpose) = invoke(node, "tend-fire")?;
        let args = node.get("args")?.as_object()?;
        let heat_role = role(args.get("targetId")?)?;
        let operation = match literal(args.get("operation")?)?.as_str()? {
            "fuel" => FireOperation::Fuel,
            "light" => FireOperation::Light,
            _ => return None,
        };
        let item = match args.get("itemId") {
            Some(item) if operation == FireOperation::Fuel => Some(ItemArgument::new(item)?),
            Some(_) => return None,
            None => None,
        };
        if args.len() != 2 + usize::from(item.is_some()) || !no_outputs(node) {
            return None;
        }
        Some(Self {
            key,
            purpose,
            heat_role,
            operation,
            item,
        })
    }

    pub(super) fn matches(
        &self,
        bindings: &SqlCell,
        outputs: &SqlCell,
        command: &NativeCommand,
    ) -> bool {
        matches!(command, NativeCommand::TendFire { target_id, operation, item_id, .. }
        if selected(bindings, self.heat_role) == Some(target_id.as_str())
            && self.operation == *operation
            && match self.item {
                Some(item) => item.resolve(bindings, outputs).is_some_and(|id| Some(id) == item_id.as_deref()),
                None => item_id.is_none(),
            })
    }

    pub(super) fn bind(
        &self,
        id: &str,
        actor: &str,
        bindings: &SqlCell,
        outputs: &SqlCell,
        budget: &ByteBudget,
    ) -> Result<(NativeCommand, ByteReservation), ExecutionError> {
        let heat = selected(bindings, self.heat_role).ok_or(ExecutionError::UnsupportedFamily)?;
        let item = match self.item {
            Some(item) => Some(
                item.resolve(bindings, outputs)
                    .ok_or(ExecutionError::InvalidCheckpoint)?,
            ),
            None => None,
        };
        NativeCommand::learned_fire(id, actor, self.purpose, heat, self.operation, item, budget)
    }
}

pub(super) fn no_outputs(node: &SqlCell) -> bool {
    node.get("outputs")
        .is_none_or(|outputs| outputs.as_array().is_some_and(|items| items.is_empty()))
}

fn role_of<'a>(roles: &'a IndexMap<String, SqlCell>, role: &str) -> Option<&'a SqlCell> {
    let spec = roles.get(role)?;
    (spec.get("kind")?.as_str()? == "object").then_some(spec)
}

fn item_role<'a>(roles: &'a IndexMap<String, SqlCell>, role: &str) -> Option<&'a str> {
    let spec = role_of(roles, role)?;
    spec.get("definitionVersion")?.as_u64()?;
    spec.get("definitionDigest")?.as_str()?;
    spec.get("definitionId")?.as_str()
}

fn declared_product<'a>(prior: &'a [SqlCell], output: OutputReference<'_>) -> Option<&'a str> {
    let node = prior
        .iter()
        .find(|node| node.get("key").and_then(SqlCell::as_str) == Some(output.step))?;
    let mut products = node.get("outputs")?.as_array()?.iter().filter(|product| {
        product.get("port").and_then(SqlCell::as_str) == Some(output.port)
            && product
                .get("quantity")
                .and_then(SqlCell::as_u64)
                .is_some_and(|n| n >= output.quantity)
    });
    let definition = products.next()?.get("definitionId")?.as_str()?;
    products.next().is_none().then_some(definition)
}

fn item_definition<'a>(
    roles: &'a IndexMap<String, SqlCell>,
    prior: &'a [SqlCell],
    item: ItemArgument<'_>,
) -> Option<&'a str> {
    match item {
        ItemArgument::Role(role) => item_role(roles, role),
        ItemArgument::Output(output) => declared_product(prior, output),
    }
}

/// Shared admission for discovery, stored methods and the running frontier.
/// A change to an independently installed recipe makes a method dormant.
/// Its historical steps still describe the definition that was demonstrated.
pub(super) fn preparations_current(
    children: &[SqlCell],
    preparations: &IndexMap<String, InstalledPreparation>,
) -> bool {
    children.iter().all(|node| {
        if node.get("command").and_then(SqlCell::as_str) != Some("cook") {
            return true;
        }
        super::meal::preparation_fields(node).is_some_and(|(_, _, id, version, digest)| {
            preparations.get(id).is_some_and(|current| {
                current.pin.version == version && current.pin.digest == digest
            })
        })
    })
}

/// The usual structural validator checks references, fields, bounds and pins;
/// this additionally proves that every leaf and connection can be executed.
/// Stale historical definitions can be checked without resolving old recipes.
pub(super) fn validate_practical_shape(
    body: &SqlCell,
    preparations: Option<&IndexMap<String, InstalledPreparation>>,
) -> bool {
    fn valid(
        body: &SqlCell,
        preparations: Option<&IndexMap<String, InstalledPreparation>>,
    ) -> Option<()> {
        let root = body.get("root")?;
        let roles = body.get("roles")?.as_object()?;
        let children = root.get("children")?.as_array()?;
        if root.get("kind")?.as_str()? != "sequence"
            || children.len() < 2
            || roles
                .values()
                .any(|role| role.get("kind").and_then(SqlCell::as_str) != Some("object"))
        {
            return None;
        }
        for (index, node) in children.iter().enumerate() {
            let prior = &children[..index];
            match node.get("command")?.as_str()? {
                "gather" => {
                    let step = Gathering::new(node)?;
                    let spec = role_of(roles, step.source_role)?;
                    let material = spec.get("gatheredDefinition")?.get("id")?.as_str()?;
                    if let Some(tool) = step.tool_role {
                        item_role(roles, tool)?;
                    }
                    let [product] = node.get("outputs")?.as_array()? else {
                        return None;
                    };
                    if product.get("definitionId")?.as_str()? != material
                        || product.get("port")?.as_str()? != material
                        || product.get("quantity")?.as_u64()? == 0
                    {
                        return None;
                    }
                }
                "tend-fire" => {
                    let step = Fire::new(node)?;
                    role_of(roles, step.heat_role)?;
                    if let Some(item) = step.item {
                        item_definition(roles, prior, item)?;
                        if matches!(item, ItemArgument::Output(output) if output.quantity != 1) {
                            return None;
                        }
                    }
                }
                "cook" => {
                    let (args, heat, recipe_id, version, digest) =
                        super::meal::preparation_fields(node)?;
                    role_of(roles, heat)?;
                    for (field, value) in args {
                        if field.starts_with("input:") {
                            item_definition(roles, prior, ItemArgument::new(value)?)?;
                        }
                    }
                    let products = node.get("outputs")?.as_array()?;
                    if products.is_empty()
                        || products
                            .iter()
                            .any(|product| product.get("port") != product.get("definitionId"))
                    {
                        return None;
                    }
                    if let Some(preparations) = preparations {
                        let recipe = preparations.get(recipe_id)?;
                        if recipe.pin.version != version
                            || recipe.pin.digest != digest
                            || args.len() != 4 + recipe.definition.inputs.len()
                            || products.len() != recipe.definition.outputs.len()
                        {
                            return None;
                        }
                        for ingredient in &recipe.definition.inputs {
                            let item = super::meal::field_item(args, &ingredient.role)?;
                            if item_definition(roles, prior, item)? != ingredient.definition_id
                                || matches!(item, ItemArgument::Output(output) if output.quantity != ingredient.quantity)
                            {
                                return None;
                            }
                        }
                        for (product, yielded) in products.iter().zip(&recipe.definition.outputs) {
                            if product.get("definitionId")?.as_str()? != yielded.definition_id
                                || product.get("quantity")?.as_u64()? != yielded.quantity
                            {
                                return None;
                            }
                        }
                    }
                }
                "eat" => {
                    let step = super::meal::Consumption::new(node)?;
                    let source = prior.iter().find(|node| {
                        node.get("key").and_then(SqlCell::as_str) == Some(step.output.step)
                    })?;
                    if source.get("command")?.as_str()? != "cook" || step.output.quantity != 1 {
                        return None;
                    }
                    declared_product(prior, step.output)?;
                }
                _ => return None,
            }
        }
        Some(())
    }
    valid(body, preparations).is_some()
}
