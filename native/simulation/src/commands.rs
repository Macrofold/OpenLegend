//! Closed native inputs for the selected compiled command families. The public
//! protocol and binder retain their existing owner; unsupported input does not
//! acquire a generic JSON execution path or silently lose optional parameters.

use crate::state::RecordedSurfacePoint;
use crate::values::{
    DefinitionPin, deserialize_present_option, deserialize_present_safe_integer,
    deserialize_safe_integer, is_safe_record_id,
};
use indexmap::IndexMap;
use serde::{Deserialize, Deserializer, Serialize, Serializer};
mod encoding;
pub(crate) mod guard_input;
mod encounter_input;
use encoding::CommandEncoding;
pub(crate) mod ranged_input;
pub(crate) use ranged_input::RangedIntent;

pub(crate) mod invocation;
mod preparation;
pub(crate) use invocation::{
    BoundInvocation, InvocationCursor, InvocationStep, SelectedInvocation, movement_destination,
};
pub(crate) use preparation::{
    CommandChoiceAnswer, CommandChoiceCursor, CommandChoiceStep, InvocationLimits,
    PreparedCommandChoice,
};
pub use preparation::WorkTransitionMode;
mod operation;
pub(crate) use operation::*;
mod exposure;
mod finalization;
pub(crate) use finalization::*;
mod native_contact;
mod native_movement;
pub(crate) use native_contact::begin_native_contact;
pub(crate) use native_contact::begin_native_hunt_contact;
pub(crate) use native_movement::{
    begin_native_feed, begin_native_foraging_move, begin_native_hunt_move, begin_native_movement, begin_native_stop,
    begin_territorial_move,
};
pub(crate) mod player;
mod coaching;
pub use coaching::CoachingOperation;
pub(crate) use coaching::LessonSelection;
pub use player::{OwnedArrangement, OwnedMove, OwnedStockSelection, RuntimeGuardFacing};
mod state;
pub(crate) use state::*;
mod display;
pub(crate) use display::*;
mod run;
pub(crate) use run::*;

#[derive(Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct PurposeBinding {
    pub definition: DefinitionPin,
    pub id: String,
    pub description: crate::text::JsText,
    #[serde(serialize_with = "crate::encoding::serialize_js_map")]
    pub roles: IndexMap<String, String>,
    pub source_ids: Vec<String>,
}
impl Clone for PurposeBinding {
    fn clone(&self) -> Self {
        // IndexMap::clone can grow dense backing beyond the admitted
        // source HeapBytes. Keep every command and activity copy within it.
        let mut roles = IndexMap::with_capacity(self.roles.capacity());
        roles.extend(
            self.roles
                .iter()
                .map(|(role, id)| (role.clone(), id.clone())),
        );
        Self {
            definition: self.definition.clone(),
            id: self.id.clone(),
            description: self.description.clone(),
            roles,
            source_ids: self.source_ids.clone(),
        }
    }
}
impl PurposeBinding {
    fn valid(&self) -> bool {
        self.definition.is_valid()
            && is_safe_record_id(&self.id)
            && !self.description.trim_is_empty()
            && self.description.units_len() <= 500
            && self.roles.len() <= 8
            && self
                .roles
                .iter()
                .all(|(role, id)| is_safe_record_id(role) && is_safe_record_id(id))
            && self.source_ids.len() <= 48
            && self.source_ids.iter().all(|id| is_safe_record_id(id))
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CommandEnvelope {
    #[serde(skip)]
    encoding: CommandEncoding,
    pub id: String,
    pub actor_id: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub human_initiated: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub purpose: Option<crate::text::JsText>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub chosen_purpose: Option<PurposeBinding>,
}

impl CommandEnvelope {
    /// Bind a selected Rust offer with the same ordered representation used by
    /// saved plans and exact retries. Its caller admits the retained estimate
    /// before encoding and constructing the concrete typed command.
    pub(crate) fn offered(
        id: &str,
        actor_id: &str,
        purpose: Option<&str>,
        input: &impl Serialize,
        fields: usize,
    ) -> Result<Self, serde_json::Error> {
        let headers = CommandHeaders {
            id: id.into(),
            actor_id: actor_id.into(),
            purpose: purpose.map(crate::text::JsText::from),
            human_initiated: None,
            chosen_purpose: None,
        };
        if !headers.valid() {
            return Err(serde::ser::Error::custom("Invalid selected offer identity."));
        }
        Ok(headers.envelope(CommandEncoding::from_ordered(input, fields)?))
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct CommandHeaders {
    id: String,
    actor_id: String,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    human_initiated: Option<bool>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    purpose: Option<crate::text::JsText>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    chosen_purpose: Option<PurposeBinding>,
}
impl CommandHeaders {
    fn valid(&self) -> bool {
        is_safe_record_id(&self.id)
            && is_safe_record_id(&self.actor_id)
            && !self.human_initiated.is_some_and(|value| !value)
            && self
                .chosen_purpose
                .as_ref()
                .is_none_or(PurposeBinding::valid)
    }
    fn envelope(self, encoding: CommandEncoding) -> CommandEnvelope {
        CommandEnvelope {
            encoding,
            id: self.id,
            actor_id: self.actor_id,
            human_initiated: self.human_initiated,
            purpose: self.purpose,
            chosen_purpose: self.chosen_purpose,
        }
    }
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum StatusOperation {
    Activate,
    Deactivate,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum SpeechTargetRole {
    Body,
    Remembered,
}

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) enum RoutePreference {
    Compare,
    Avoid,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub(crate) enum MoveGoal {
    #[serde(rename = "destination")]
    Point(RecordedSurfacePoint),
    #[serde(rename = "approach")]
    Approach(Box<crate::state::ApproachGoal>),
}

#[derive(Clone, Debug, PartialEq)]
pub(crate) enum NativeCommand {
    EncounterPreference {
        envelope: CommandEnvelope,
        operation: crate::combat_encounters::EncounterOperation,
        binding: Box<crate::capture::EncounterPreference>,
    },
    Handover {
        envelope: CommandEnvelope,
        target_id: String,
        gift: crate::handover::GiftIntent,
    },
    Move {
        envelope: CommandEnvelope,
        goal: MoveGoal,
        preference: Option<RoutePreference>,
    },
    Monitor {
        envelope: CommandEnvelope,
        category: String,
    },
    Evade {
        envelope: CommandEnvelope,
        destination: RecordedSurfacePoint,
    },
    Feed {
        envelope: CommandEnvelope,
        target_id: String,
        item_id: Option<String>,
    },
    Harvest{envelope:CommandEnvelope,target_id:String},
    Gather {
        envelope: CommandEnvelope,
        target_id: String,
        tool: crate::gathering::ToolChoice,
    },
    Fish {
        envelope: CommandEnvelope,
        target_id: String,
        item_id: String,
    },
    Craft {
        envelope: CommandEnvelope,
        recipe_id: String,
        tools: Option<crate::manufacturing::ToolSelection>,
    },
    Cook {
        envelope: CommandEnvelope,
        heat_id: String,
        definition: crate::values::DefinitionPin,
        inputs: indexmap::IndexMap<String, String>,
    },
    PlaceHearth {
        envelope: CommandEnvelope,
        definition: crate::values::DefinitionPin,
        site: crate::state::SurfacePoint,
        review_digest: Option<String>,
    },
    PlaceAssembly {
        envelope: CommandEnvelope,
        plan: crate::assembly::build::RuntimeAssemblyPlan,
    },
    OperateGate {
        envelope: CommandEnvelope,
        intent: crate::assembly::gate::GateIntent,
    },
    ImpactBoundary {
        envelope: CommandEnvelope,
        intent: crate::assembly::impact::ImpactIntent,
        grant: Option<crate::construction_gather::MaterialGrantFence>,
    },
    Construction {
        envelope: CommandEnvelope,
        plan: Box<crate::assembly::construction::BoundaryPlan>,
    },
    TendFire {
        envelope: CommandEnvelope,
        target_id: String,
        operation: crate::fire_care::FireOperation,
        item_id: Option<String>,
    },
    TreatScar { envelope: CommandEnvelope, target_id: String, scar_id: String },
    TreatInjury { envelope: CommandEnvelope, method: String, injury_id: String, injury_revision: u64 },
    Pickup {
        envelope: CommandEnvelope,
        target_id: String,
        item_id: Option<String>,
        quantity: Option<u64>,
        expected_claim_revision: Option<u64>,
    },
    Drop {
        envelope: CommandEnvelope,
        item_id: String,
        quantity: u64,
        group: Option<OwnedStockSelection>,
    },
    Eat { envelope: CommandEnvelope, item_id: String },
    TransferStock { envelope: CommandEnvelope, request: crate::stock_transfer::StockRequest },
    TransferItem {
        envelope: CommandEnvelope,
        selection: OwnedMove<String>,
        group: Option<OwnedStockSelection>,
    },
    Equipment {
        envelope: CommandEnvelope,
        item_id: String,
        request: crate::execution::EquipmentRequest,
    },
    Say {
        envelope: CommandEnvelope,
        text: crate::text::JsText,
        target_id: Option<String>,
        target_role: Option<SpeechTargetRole>,
        self_introduction: Option<crate::text::JsText>,
        directions: Option<Box<crate::speech::SpokenDirections>>,
        public_appeal: Option<String>,
        volume: Option<String>,
    },
    StatusEffect {
        envelope: CommandEnvelope,
        target_id: String,
        definition_id: String,
        operation: StatusOperation,
        facing_heading: Option<f64>,
        resting_place_id: Option<String>,
        resting_bay: Option<u64>,
    },
    Respawn { envelope: CommandEnvelope },
    ConfirmFinalBlow {
        envelope: CommandEnvelope,
        permission: Box<crate::contact::StrikePermission>,
    },
    Cancel {
        envelope: CommandEnvelope,
        expected_action_id: Option<String>,
        dismiss_review: bool,
    },
    WithdrawAttempt {
        envelope: CommandEnvelope,
        attempt_id: String,
    },
    Follow {
        envelope: CommandEnvelope,
        target_id: String,
        target_life: Option<u64>,
        distance: Option<f64>,
        parameters: crate::movement::follow::FollowParameters,
    },
    Strike {
        envelope: CommandEnvelope,
        target_id: String,
        target_life: Option<u64>,
        definition_id: String,
        weapon_item_id: Option<String>,
        auto_equip: Option<bool>,
        aim_point: Option<crate::state::Point>,
    },
    ReleaseStrike {
        envelope: CommandEnvelope,
        expected_action_id: String,
    },
    Ranged {
        envelope: CommandEnvelope,
        intent: ranged_input::RangedIntent,
    },
    Guard {
        envelope: CommandEnvelope,
        item_id: String,
        facing: guard_input::GuardFacing,
        auto_equip: bool,
    },
    Coaching { envelope:CommandEnvelope, selection:LessonSelection },
    PracticeShot {
        envelope: CommandEnvelope,
        target_id: String,
        weapon_item_id: Option<String>,
        ammo_item_id: Option<String>,
    },
    LearnRecord {
        envelope: CommandEnvelope,
        record: RecipeRecordSelection,
    },
    Teach {
        envelope: CommandEnvelope,
        target_id: String,
        target_life: u64,
        recipe_id: String,
    },
    InspectInventory {
        envelope: CommandEnvelope,
        selected: Option<InspectedItem>,
        world: Option<InspectedStorage>,
    },
    Express {envelope:CommandEnvelope,verb:String,target:Option<String>},
    DescriptiveAct {
        envelope: CommandEnvelope,
        predicate: crate::text::JsText,
        target: Option<String>,
    },
    InspectActivities {
        envelope: CommandEnvelope,
        history_after: i64,
        method_after: u64,
    },
}

macro_rules! optional {
    ($($field:ident:$ty:ty),+ $(,)?)=>{
        #[derive(Deserialize)]
        #[serde(rename_all="camelCase",deny_unknown_fields)]
        struct CommandInput {
            #[serde(rename="type")]kind:String,id:String,actor_id:String,
            $(#[serde(default,deserialize_with="deserialize_present_option")]$field:Option<$ty>,)+
            #[serde(default,deserialize_with="deserialize_present_safe_integer")]resting_bay:Option<u64>,
            #[serde(default,deserialize_with="deserialize_present_safe_integer")]target_life:Option<u64>,
            #[serde(default,deserialize_with="deserialize_present_safe_integer")]expected_claim_revision:Option<u64>,
        }
    }
}
optional!(human_initiated:bool,purpose:crate::text::JsText,chosen_purpose:PurposeBinding,destination:RecordedSurfacePoint,route_preference:RoutePreference,approach:Box<crate::state::ApproachGoal>,text:crate::text::JsText,target_id:String,target_role:SpeechTargetRole,self_introduction:crate::text::JsText,directions:crate::speech::SpokenDirections,public_appeal:String,volume:String,definition_id:String,operation:StatusOperation,facing_heading:f64,resting_place_id:String,expected_action_id:String,distance:f64,weapon_item_id:String,ammo_item_id:String,auto_equip:bool,aim_point:crate::state::Point,after:i64,method_after:u64,attempt_id:String,item_id:String,gathering_mode:crate::gathering::GatheringMode,expected_revision:u64,placement_revision:u64,quantity:u64,heat_id:String,preparation_id:String,preparation_version:u64,preparation_digest:String,inputs:indexmap::IndexMap<String,String>,recipe_id:String,tools:crate::manufacturing::ToolSelection);

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct RecipeRecordSelection {
    pub item_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub expected_revision: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub placement_revision: u64,
    pub record_pin: crate::values::DefinitionPin,
}
impl RecipeRecordSelection {
    pub fn valid(&self) -> bool {
        is_safe_record_id(&self.item_id) && self.record_pin.is_valid()
            && self.expected_revision <= crate::identity::MAX_SAFE_INTEGER
            && self.placement_revision <= crate::identity::MAX_SAFE_INTEGER
    }
}

fn record_learning_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        #[serde(flatten)]
        record: RecipeRecordSelection,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !input.record.valid() {
        return Err(serde::de::Error::custom("Invalid recipe record binding."));
    }
    Ok(NativeCommand::LearnRecord {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        record: input.record,
    })
}

fn teaching_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        target_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        target_life: u64,
        recipe_id: String,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid()
        || !is_safe_record_id(&input.target_id)
        || !is_safe_record_id(&input.recipe_id)
    {
        return Err(serde::de::Error::custom("Invalid teaching selection."));
    }
    Ok(NativeCommand::Teach {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        target_id: input.target_id,
        target_life: input.target_life,
        recipe_id: input.recipe_id,
    })
}

#[derive(Clone, Debug, PartialEq)]
pub struct InspectedItem {
    pub(crate) item_id: String,
    pub(crate) container_id: String,
    pub(crate) expected_revision: u64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct InspectedStorage {
    pub(crate) root: String,
    pub(crate) after: Option<String>,
    pub(crate) expected_scope: Option<crate::text::JsText>,
    pub(crate) expected_revision: Option<u64>,
}

impl InspectedStorage {
    fn validated(
        root: String,
        after: Option<String>,
        expected_scope: Option<crate::text::JsText>,
        expected_revision: Option<u64>,
    ) -> Result<Self, serde_json::Error> {
        let continuation = match (after.as_deref(), expected_scope.as_ref()) {
            (None, None) => false,
            (Some(after), Some(scope)) if is_safe_record_id(after) && scope.units_len() == 64 => true,
            _ => return Err(serde::de::Error::custom("Invalid inspection continuation.")),
        };
        if !is_safe_record_id(&root)
            || expected_revision.is_some() != continuation
            || expected_revision.is_some_and(|revision| revision > crate::identity::MAX_SAFE_INTEGER)
        {
            return Err(serde::de::Error::custom("Invalid inventory inspection."));
        }
        Ok(Self {
            root,
            after,
            expected_scope,
            expected_revision,
        })
    }
}

fn inventory_inspection_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        item_id: Option<String>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        container_id: Option<String>,
        #[serde(default, deserialize_with = "deserialize_present_safe_integer")]
        expected_revision: Option<u64>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        after: Option<String>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        expected_scope: Option<crate::text::JsText>,
    }
    let input: Input = serde_json::from_str(raw)?;
    let (selected, world) = match (
        input.item_id,
        input.container_id,
        input.expected_revision,
        input.after,
        input.expected_scope,
    ) {
        (None, None, None, None, None) => (None, None),
        (Some(item_id), Some(container_id), Some(expected_revision), None, None)
            if is_safe_record_id(&item_id) && is_safe_record_id(&container_id) =>
        {
            (
                Some(InspectedItem { item_id, container_id, expected_revision }),
                None,
            )
        }
        (None, Some(root), revision, after, scope) => {
            (
                None,
                Some(InspectedStorage::validated(root, after, scope, revision)?),
            )
        }
        _ => return Err(serde::de::Error::custom("Invalid inventory inspection.")),
    };
    if !input.headers.valid() {
        return Err(serde::de::Error::custom("Invalid selected native command binding."));
    }
    Ok(NativeCommand::InspectInventory {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        selected,
        world,
    })
}

fn follow_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        target_id: String,
        #[serde(default, deserialize_with = "deserialize_present_safe_integer")]
        target_life: Option<u64>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        distance: Option<f64>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        relation: Option<crate::movement::follow::FollowRelation>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        on_lost: Option<crate::movement::follow::FollowLoss>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        until: Option<f64>,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        complete: Option<bool>,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.target_id)
        || input.complete == Some(false)
    {
        return Err(serde::de::Error::custom("Invalid selected follow binding."));
    }
    Ok(NativeCommand::Follow {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        target_id: input.target_id,
        target_life: input.target_life,
        distance: input.distance,
        parameters: crate::movement::follow::FollowParameters {
            relation: input.relation,
            on_lost: input.on_lost,
            until: input.until,
            complete: input.complete,
        },
    })
}

fn fire_care_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        target_id: String,
        operation: crate::fire_care::FireOperation,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        item_id: Option<String>,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.target_id)
        || !input.operation.admits_item(input.item_id.as_deref())
    {
        return Err(serde::de::Error::custom("Invalid fire-care binding."));
    }
    Ok(NativeCommand::TendFire {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        target_id: input.target_id,
        operation: input.operation,
        item_id: input.item_id,
    })
}

fn scar_treatment_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        target_id: String,
        scar_id: String,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.target_id)
        || !is_safe_record_id(&input.scar_id)
    {
        return Err(serde::de::Error::custom("Invalid scar treatment binding."));
    }
    Ok(NativeCommand::TreatScar {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        target_id: input.target_id,
        scar_id: input.scar_id,
    })
}

/// A monitor binds only a category offered by the installed observation rules.
pub(crate) fn monitor_category<'a>(
    world: &'a crate::simulation::InstalledWorld,
    id: &str,
) -> Option<&'a crate::worlds::base_observation::VisualMonitorCategory> {
    world.observation_rules.value().monitor.as_ref()?.categories.get(id)
}

fn injury_treatment_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        method: String,
        injury_id: String,
        #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
        injury_revision: u64,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.injury_id)
        || !is_safe_record_id(&input.method) || input.injury_revision == 0
    {
        return Err(serde::de::Error::custom("Invalid injury treatment binding."));
    }
    Ok(NativeCommand::TreatInjury {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        method: input.method,
        injury_id: input.injury_id,
        injury_revision: input.injury_revision,
    })
}

fn monitor_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        category: String,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.category) {
        return Err(serde::de::Error::custom("Invalid monitor category binding."));
    }
    Ok(NativeCommand::Monitor {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        category: input.category,
    })
}

fn gate_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        gate: crate::assembly::gate::GateIntent,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !input.gate.valid() {
        return Err(serde::de::Error::custom("Invalid exact gate binding."));
    }
    Ok(NativeCommand::OperateGate {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        intent: input.gate,
    })
}

pub(crate) fn impact_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        boundary_impact: crate::assembly::impact::ImpactIntent,
        #[serde(default, deserialize_with = "crate::values::deserialize_present_option")]
        grant: Option<crate::construction_gather::MaterialGrantFence>,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !input.boundary_impact.valid()
        || input.grant.as_ref().is_some_and(|grant|
            !is_safe_record_id(&grant.id) || !(1..=crate::identity::MAX_SAFE_INTEGER).contains(&grant.revision))
    {
        return Err(serde::de::Error::custom("Invalid exact impact binding."));
    }
    Ok(NativeCommand::ImpactBoundary {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        intent: input.boundary_impact,
        grant: input.grant,
    })
}

fn construction_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        construction_plan: crate::assembly::construction::BoundaryPlan,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !input.construction_plan.valid() {
        return Err(serde::de::Error::custom("Invalid exact boundary work."));
    }
    Ok(NativeCommand::Construction {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        plan: Box::new(input.construction_plan),
    })
}

fn hearth_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        definition_id: String,
        #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
        definition_version: u64,
        definition_digest: String,
        destination: crate::state::SurfacePoint,
        #[serde(default, deserialize_with = "deserialize_present_option")]
        review_digest: Option<String>,
    }
    let input: Input = serde_json::from_str(raw)?;
    let definition = crate::values::DefinitionPin {
        id: input.definition_id,
        version: input.definition_version,
        digest: input.definition_digest,
    };
    if !input.headers.valid() || !crate::hearth::valid_plan(&definition, &input.destination)
        || input.review_digest.as_deref().is_some_and(|digest| !crate::hearth::valid_review(digest))
    {
        return Err(serde::de::Error::custom("Invalid hearth placement binding."));
    }
    Ok(NativeCommand::PlaceHearth {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        definition,
        site: input.destination,
        review_digest: input.review_digest,
    })
}

fn assembly_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)]
        headers: CommandHeaders,
        plan: crate::assembly::build::RuntimeAssemblyPlan,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !input.plan.valid() {
        return Err(serde::de::Error::custom("Invalid structure placement."));
    }
    Ok(NativeCommand::PlaceAssembly { envelope: input.headers.envelope(CommandEncoding::decode(raw)?), plan: input.plan })
}

fn gift_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase", deny_unknown_fields)]
    struct Input {
        #[serde(rename = "type")]
        _kind: String,
        #[serde(flatten)] headers: CommandHeaders,
        target_id: String,
        #[serde(flatten)] gift: crate::handover::GiftIntent,
    }
    let input: Input = serde_json::from_str(raw)?;
    if !input.headers.valid() || !is_safe_record_id(&input.target_id) || !input.gift.valid() {
        return Err(serde::de::Error::custom("Invalid handover binding."));
    }
    Ok(NativeCommand::Handover {
        envelope: input.headers.envelope(CommandEncoding::decode(raw)?),
        target_id: input.target_id,
        gift: input.gift,
    })
}

fn express_input(raw:&str)->Result<NativeCommand,serde_json::Error>{
    #[derive(Deserialize)]
    #[serde(rename_all="camelCase",deny_unknown_fields)]
    struct Input {
        #[serde(rename="type")] _kind:String,
        #[serde(flatten)] headers:CommandHeaders,
        verb:String,
        #[serde(default,deserialize_with="deserialize_present_option")] target_id:Option<String>,
    }
    let data:Input=serde_json::from_str(raw)?;
    if !data.headers.valid() || !is_safe_record_id(&data.verb) || data.target_id.as_deref().is_some_and(|id|!is_safe_record_id(id)){
        return Err(serde::de::Error::custom("Invalid expression selection."));
    }
    Ok(NativeCommand::Express{envelope:data.headers.envelope(CommandEncoding::decode(raw)?),verb:data.verb,target:data.target_id})
}

fn stock_input(raw: &str) -> Result<NativeCommand, serde_json::Error> {
    #[derive(Deserialize)]
    #[serde(rename_all="camelCase",deny_unknown_fields)]
    struct Input {
        #[serde(rename="type")] _kind:String,
        #[serde(flatten)] headers:CommandHeaders,
        source_id:String, destination_id:String, definition_id:String, definition_digest:String,
        #[serde(deserialize_with="deserialize_safe_integer")] definition_version:u64,
        #[serde(deserialize_with="deserialize_safe_integer")] quantity:u64,
        #[serde(deserialize_with="deserialize_safe_integer")] minimum_held:u64,
    }
    let i:Input=serde_json::from_str(raw)?;
    let pin=crate::values::DefinitionPin {id:i.definition_id, version:i.definition_version, digest:i.definition_digest};
    if !i.headers.valid() || !pin.is_valid() || !is_safe_record_id(&i.source_id)
        || !is_safe_record_id(&i.destination_id) || i.quantity==0 {
        return Err(serde::de::Error::custom("Invalid selected stock transfer."));
    }
    Ok(NativeCommand::TransferStock {
        envelope:i.headers.envelope(CommandEncoding::decode(raw)?),
        request:crate::stock_transfer::StockRequest {source:i.source_id,destination:i.destination_id,definition:pin,
            quantity:i.quantity,minimum_held:i.minimum_held},
    })
}

impl<'de> Deserialize<'de> for NativeCommand {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = Box::<serde_json::value::RawValue>::deserialize(deserializer)?;
        #[derive(Deserialize)]
        struct Tag {
            #[serde(rename = "type")]
            kind: String,
        }
        let tag: Tag = serde_json::from_str(raw.get()).map_err(serde::de::Error::custom)?;
        if tag.kind == "monitor" {
            return monitor_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "place-hearth" {
            return hearth_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "operate-gate" {
            return gate_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "impact-boundary" {
            return impact_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "place-assembly" {
            return assembly_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "follow" {
            return follow_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if matches!(tag.kind.as_str(), "aim" | "shoot-once" | "hunt" | "release-shot") {
            return ranged_input::decode(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "guard" {
            return guard_input::decode(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "encounter-preference" {
            return encounter_input::decode(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "coaching" { return coaching::decode(raw.get()).map_err(serde::de::Error::custom); }
        if tag.kind == "handover" {
            return gift_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "construction" {
            return construction_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "tend-fire" {
            return fire_care_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "treat-scar" {
            return scar_treatment_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "treat-injury" {
            return injury_treatment_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "learn-record" {
            return record_learning_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "teach" {
            return teaching_input(raw.get()).map_err(serde::de::Error::custom);
        }
        if tag.kind == "harvest" {
            #[derive(Deserialize)]
            #[serde(rename_all="camelCase",deny_unknown_fields)]
            struct Harvest{#[serde(rename="type")]_kind:String,#[serde(flatten)] headers:CommandHeaders,target_id:String}
            let input:Harvest=serde_json::from_str(raw.get()).map_err(serde::de::Error::custom)?;
            if !input.headers.valid() || !is_safe_record_id(&input.target_id){return Err(serde::de::Error::custom("Invalid harvest selection."));}
            return Ok(Self::Harvest{envelope:input.headers.envelope(CommandEncoding::decode(raw.get()).map_err(serde::de::Error::custom)?),target_id:input.target_id});
        }
        if tag.kind == "express" {return express_input(raw.get()).map_err(serde::de::Error::custom);}
        if tag.kind == "transfer-stock" {return stock_input(raw.get()).map_err(serde::de::Error::custom);}
        if tag.kind == "inspect-inventory" {
            return inventory_inspection_input(raw.get()).map_err(serde::de::Error::custom);
        }
        let input: CommandInput =
            serde_json::from_str(raw.get()).map_err(serde::de::Error::custom)?;
        use serde::de::Error;
        let headers = CommandHeaders {
            id: input.id,
            actor_id: input.actor_id,
            human_initiated: input.human_initiated,
            purpose: input.purpose,
            chosen_purpose: input.chosen_purpose,
        };
        if !headers.valid() {
            return Err(D::Error::custom("Invalid selected native command binding."));
        }
        // Personal action history keeps the selected point but drops the
        // human flag. Live contact admission still checks player authority.
        if (input.target_life.is_some() && (input.kind != "strike"
                || headers.human_initiated.is_some() || input.weapon_item_id.is_none()))
            || input.aim_point.is_some_and(|_| input.kind != "strike"
                || input.weapon_item_id.is_none() || input.auto_equip == Some(true)
                || input.target_life.is_some())
            || (input.kind != "gather" && input.gathering_mode.is_some())
            || input
                .public_appeal
                .as_deref()
                .is_some_and(|id| input.kind != "say" || !is_safe_record_id(id))
            || (!matches!(
                input.kind.as_str(),
                "gather" | "feed" | "fish" | "pickup" | "drop" | "eat" | "equip" | "unequip"
            ) && input.item_id.is_some())
            || (input.kind != "unequip"
                && (input.expected_revision.is_some() || input.placement_revision.is_some()))
            || input.quantity.is_some_and(|n| {
                !matches!(input.kind.as_str(), "pickup" | "drop")
                    || n == 0
                    || n > crate::identity::MAX_SAFE_INTEGER
            })
            || (input.kind != "practice-shot" && input.ammo_item_id.is_some())
            || (input.kind != "craft" && (input.recipe_id.is_some() || input.tools.is_some()))
            || input
                .tools
                .as_ref()
                .is_some_and(|tools| !crate::manufacturing::valid_tool_selection(tools))
            || (input.kind != "cook" && (input.heat_id.is_some() || input.preparation_id.is_some()
                || input.preparation_version.is_some() || input.preparation_digest.is_some() || input.inputs.is_some()))
        {
            return Err(D::Error::custom("Unexpected item selection."));
        }
        if input.route_preference.is_some() && (input.kind != "move" || input.destination.is_none())
        {
            return Err(D::Error::custom(
                "A route preference needs a walking destination.",
            ));
        }
        if input.kind != "move" && input.approach.is_some() {
            return Err(D::Error::custom("Only movement takes an approach goal."));
        }
        if input.kind != "say" && input.directions.is_some() {
            return Err(D::Error::custom("Only speech can carry directions."));
        }
        let discovery_fields = input.distance.is_some()
            || input.attempt_id.is_some()
            || input.weapon_item_id.is_some()
            || input.auto_equip.is_some()
            || input.after.is_some()
            || input.method_after.is_some();
        let extras_for_move = discovery_fields
            || input.text.is_some()
            || input.target_id.is_some()
            || input.target_role.is_some()
            || input.self_introduction.is_some()
            || input.volume.is_some()
            || input.definition_id.is_some()
            || input.operation.is_some()
            || input.facing_heading.is_some()
            || input.resting_place_id.is_some()
            || input.resting_bay.is_some()
            || input.expected_action_id.is_some();
        if input.kind != "pickup" && input.expected_claim_revision.is_some() {
            return Err(D::Error::custom("Property review can only bind selected pickup stock."));
        }
        let extras_for_say = discovery_fields
            || input.destination.is_some()
            || input.definition_id.is_some()
            || input.operation.is_some()
            || input.facing_heading.is_some()
            || input.resting_place_id.is_some()
            || input.resting_bay.is_some()
            || input.expected_action_id.is_some();
        let extras_for_status = discovery_fields
            || input.destination.is_some()
            || input.text.is_some()
            || input.target_role.is_some()
            || input.self_introduction.is_some()
            || input.volume.is_some()
            || input.expected_action_id.is_some();
        let extras_for_cancel = discovery_fields
            || input.destination.is_some()
            || input.text.is_some()
            || input.target_id.is_some()
            || input.target_role.is_some()
            || input.self_introduction.is_some()
            || input.volume.is_some()
            || input.definition_id.is_some()
            || input.operation.is_some()
            || input.facing_heading.is_some()
            || input.resting_place_id.is_some()
            || input.resting_bay.is_some();
        let discovery_extras = input.destination.is_some()
            || input.text.is_some()
            || input.target_role.is_some()
            || input.self_introduction.is_some()
            || input.volume.is_some()
            || input.operation.is_some()
            || input.facing_heading.is_some()
            || input.resting_place_id.is_some()
            || input.resting_bay.is_some()
            || input.expected_action_id.is_some();
        let envelope =
            headers.envelope(CommandEncoding::decode(raw.get()).map_err(D::Error::custom)?);
        match input.kind.as_str() {
            "withdraw-attempt"
                if !discovery_extras
                    && input.distance.is_none()
                    && input.weapon_item_id.is_none()
                    && input.auto_equip.is_none()
                    && input.after.is_none()
                    && input.method_after.is_none()
                    && input.target_id.is_none()
                    && input.definition_id.is_none() =>
            {
                Ok(Self::WithdrawAttempt {
                    envelope,
                    attempt_id: input
                        .attempt_id
                        .filter(|id| is_safe_record_id(id))
                        .ok_or_else(|| {
                            D::Error::custom(
                                "Intent withdrawal requires its actual pending identity.",
                            )
                        })?,
                })
            }
            "move" if !extras_for_move => Ok(Self::Move {
                envelope,
                preference: input.route_preference,
                goal: match (input.destination, input.approach) {
                    (Some(point), None) => MoveGoal::Point(point),
                    (None, Some(goal)) if goal.valid() => MoveGoal::Approach(goal),
                    _ => return Err(D::Error::custom("Movement requires one valid goal.")),
                },
            }),
            "evade" if !extras_for_move => Ok(Self::Evade {
                envelope,
                destination: input.destination.ok_or_else(|| {
                    D::Error::custom("Evasion requires its selected destination.")
                })?,
            }),
            "feed"
                if !extras_for_say
                    && input.text.is_none()
                    && input.target_role.is_none()
                    && input.self_introduction.is_none()
                    && input.volume.is_none()
                    && envelope.human_initiated.is_none()
                    && envelope.purpose.is_none()
                    && envelope.chosen_purpose.is_none()
                    && input.item_id.as_deref().is_none_or(is_safe_record_id) =>
            {
                Ok(Self::Feed {
                    envelope,
                    target_id: input
                        .target_id
                        .filter(|id| is_safe_record_id(id))
                        .ok_or_else(|| {
                            D::Error::custom("Feeding requires its selected source.")
                        })?,
                    item_id: input.item_id,
                })
            }
            "gather"
                if !extras_for_say
                    && input.text.is_none()
                    && input.target_role.is_none()
                    && input.self_introduction.is_none()
                    && input.volume.is_none() =>
            {
                let target_id = input.target_id.filter(|id| is_safe_record_id(id))
                    .ok_or_else(|| D::Error::custom("Gathering requires a selected source."))?;
                let tool = crate::gathering::ToolChoice::new(input.gathering_mode, input.item_id)
                    .ok_or_else(|| D::Error::custom("Invalid gathering tool selection."))?;
                Ok(Self::Gather { envelope, target_id, tool })
            }
            "fish"
                if !extras_for_say
                    && input.text.is_none()
                    && input.target_role.is_none()
                    && input.self_introduction.is_none()
                    && input.volume.is_none()
                    && input.gathering_mode.is_none() =>
            {
                Ok(Self::Fish {
                    envelope,
                    target_id: input.target_id.filter(|id| is_safe_record_id(id))
                        .ok_or_else(|| D::Error::custom("A cast requires a selected source."))?,
                    item_id: input.item_id.filter(|id| is_safe_record_id(id))
                        .ok_or_else(|| D::Error::custom("A cast requires a selected tool."))?,
                })
            }
            "craft"
                if !extras_for_say && input.target_id.is_none() && input.text.is_none()
                    && input.target_role.is_none() && input.self_introduction.is_none()
                    && input.volume.is_none() =>
            {
                let recipe_id = input.recipe_id.filter(|id| is_safe_record_id(id))
                    .ok_or_else(|| D::Error::custom("Manufacture requires its known method."))?;
                Ok(Self::Craft {
                    envelope,
                    recipe_id,
                    tools: input.tools,
                })
            }
            "cook"
                if !extras_for_say && input.target_id.is_none() && input.text.is_none()
                    && input.target_role.is_none() && input.self_introduction.is_none()
                    && input.volume.is_none() =>
            {
                let missing = || D::Error::custom("Cooking requires an exact recipe, heat source and ingredients.");
                let definition = crate::values::DefinitionPin {
                    id: input.preparation_id.ok_or_else(missing)?,
                    version: input.preparation_version.ok_or_else(missing)?,
                    digest: input.preparation_digest.ok_or_else(missing)?,
                };
                let heat_id = input.heat_id.filter(|id| is_safe_record_id(id)).ok_or_else(missing)?;
                let inputs = input.inputs.filter(crate::food_preparation::valid_inputs).ok_or_else(missing)?;
                if !definition.is_valid() {
                    return Err(missing());
                }
                Ok(Self::Cook { envelope, heat_id, definition, inputs })
            }
            "say" if !extras_for_say => Ok(Self::Say {
                envelope,
                text: input
                    .text
                    .ok_or_else(|| D::Error::custom("Speech requires its selected text."))?,
                target_id: input.target_id,
                target_role: input.target_role,
                self_introduction: input.self_introduction,
                directions: input.directions.map(Box::new),
                public_appeal: input.public_appeal,
                volume: input.volume,
            }),
            "status-effect" if !extras_for_status => Ok(Self::StatusEffect {
                envelope,
                target_id: input.target_id.ok_or_else(|| {
                    D::Error::custom("Status transition requires its selected target.")
                })?,
                definition_id: input.definition_id.ok_or_else(|| {
                    D::Error::custom("Status transition requires its selected definition.")
                })?,
                operation: input.operation.ok_or_else(|| {
                    D::Error::custom("Status transition requires its selected operation.")
                })?,
                facing_heading: input.facing_heading,
                resting_place_id: input.resting_place_id,
                resting_bay: input.resting_bay,
            }),
            "respawn" if !extras_for_cancel && input.expected_action_id.is_none() => Ok(Self::Respawn { envelope }),
            "cancel" if !extras_for_cancel => Ok(Self::Cancel {
                envelope,
                expected_action_id: input.expected_action_id,
                dismiss_review: false,
            }),
            "release-strike" if !extras_for_cancel => Ok(Self::ReleaseStrike {
                envelope,
                expected_action_id: input.expected_action_id.filter(|id| is_safe_record_id(id))
                    .ok_or_else(|| D::Error::custom("Release requires the exact prepared strike."))?,
            }),
            "strike"
                if !discovery_extras
                    && input.attempt_id.is_none()
                    && input.distance.is_none()
                    && input.after.is_none()
                    && input.method_after.is_none() =>
            {
                Ok(Self::Strike {
                    envelope,
                    target_id: input.target_id.ok_or_else(|| {
                        D::Error::custom("A strike requires its selected target.")
                    })?,
                    target_life: input.target_life,
                    definition_id: input.definition_id.ok_or_else(|| {
                        D::Error::custom("A strike requires its selected definition.")
                    })?,
                    weapon_item_id: input.weapon_item_id,
                    auto_equip: input.auto_equip,
                    aim_point: input.aim_point,
                })
            }
            "pickup" if input.destination.is_none()
                && input.expected_action_id.is_none()
                && input.definition_id.is_none()
                && input.distance.is_none()
                && input.text.is_none()
                && input.target_role.is_none()
                && input.self_introduction.is_none()
                && input.volume.is_none() =>
            {
                let invalid = || D::Error::custom("Pickup requires a pile and an exact item for a chosen quantity.");
                if input.item_id.as_deref().is_some_and(|id| !is_safe_record_id(id))
                    || input.quantity.is_some_and(|quantity| quantity == 0 || input.item_id.is_none())
                    || input.expected_claim_revision.is_some_and(|revision| revision == 0 || input.item_id.is_none())
                {
                    return Err(invalid());
                }
                Ok(Self::Pickup {
                    envelope,
                    target_id: input.target_id.filter(|id| is_safe_record_id(id)).ok_or_else(invalid)?,
                    item_id: input.item_id,
                    quantity: input.quantity,
                    expected_claim_revision: input.expected_claim_revision,
                })
            }
            "drop" if !extras_for_move && input.destination.is_none() => {
                let invalid = || D::Error::custom("Drop requires an exact item and quantity.");
                Ok(Self::Drop {
                    envelope,
                    group: None,
                    item_id: input.item_id.filter(|id| is_safe_record_id(id)).ok_or_else(invalid)?,
                    quantity: input.quantity.ok_or_else(invalid)?,
                })
            }
            "eat" if !extras_for_move && input.destination.is_none() => Ok(Self::Eat {
                envelope,
                item_id: input.item_id.filter(|id| is_safe_record_id(id))
                    .ok_or_else(|| D::Error::custom("Eating requires the selected carried item."))?,
            }),
            "equip" | "unequip" if !extras_for_move && input.destination.is_none() => {
                let invalid = || D::Error::custom("Invalid selected equipment binding.");
                let request = if input.kind == "equip" {
                    crate::execution::EquipmentRequest::Equip
                } else {
                    crate::execution::EquipmentRequest::Unequip {
                        item_revision: input.expected_revision.filter(|value| *value <= crate::identity::MAX_SAFE_INTEGER).ok_or_else(invalid)?,
                        placement_revision: input.placement_revision.filter(|value| *value <= crate::identity::MAX_SAFE_INTEGER).ok_or_else(invalid)?,
                    }
                };
                Ok(Self::Equipment {
                    envelope,
                    item_id: input.item_id.filter(|id| crate::values::is_safe_record_id(id)).ok_or_else(invalid)?,
                    request,
                })
            }
            "practice-shot"
                if !discovery_extras
                    && input.attempt_id.is_none()
                    && input.distance.is_none()
                    && input.after.is_none()
                    && input.method_after.is_none()
                    && input.definition_id.is_none()
                    && input.auto_equip.is_none()
                    && input.weapon_item_id.as_deref().is_none_or(is_safe_record_id)
                    && input.ammo_item_id.as_deref().is_none_or(is_safe_record_id) =>
            {
                Ok(Self::PracticeShot {
                    envelope,
                    target_id: input.target_id.filter(|id| is_safe_record_id(id)).ok_or_else(|| D::Error::custom("A practice shot requires its selected target."))?,
                    weapon_item_id: input.weapon_item_id,
                    ammo_item_id: input.ammo_item_id,
                })
            }
            "inspect-activities"
                if !discovery_extras
                    && input.attempt_id.is_none()
                    && input.target_id.is_none()
                    && input.definition_id.is_none()
                    && input.distance.is_none()
                    && input.weapon_item_id.is_none()
                    && input.auto_equip.is_none() =>
            {
                Ok(Self::InspectActivities {
                    envelope,
                    history_after: input.after.ok_or_else(|| {
                        D::Error::custom("Activity inspection requires its selected cursor.")
                    })?,
                    method_after: input.method_after.ok_or_else(|| {
                        D::Error::custom("Activity inspection requires its selected method cursor.")
                    })?,
                })
            }
            _ => Err(D::Error::custom(
                "This native command family or parameter is not installed.",
            )),
        }
    }
}
impl NativeCommand {
    /// Bound the replacement id and the optional safe integer life pin. The
    /// suspension caller adds this to the command's admitted edit workspace.
    pub(crate) fn restart_added_bytes(
        id_bytes: usize, follow_target_life: Option<u64>,
    ) -> Option<usize> {
        id_bytes.checked_add(if follow_target_life.is_some() {
            ",\"targetLife\":".len() + 16
        } else {
            0
        })
    }

    /// Pausing changes the id at its existing property position. A suspended
    /// Follow keeps its original target's physical life alongside its deadline.
    pub(crate) fn restart_id(
        &mut self, id: String, follow_target_life: Option<u64>,
    ) -> Result<(), serde_json::Error> {
        let encoding = self.envelope().encoding.edit(Some(&id), &[], follow_target_life)?;
        if let Some(life) = follow_target_life {
            let Self::Follow { target_life, .. } = self else {
                return Err(serde::ser::Error::custom("Only Follow restarts pin a physical life."));
            };
            *target_life = Some(life);
        }
        let envelope = self.envelope_mut();
        envelope.encoding = encoding;
        envelope.id = id;
        Ok(())
    }
    fn envelope_mut(&mut self) -> &mut CommandEnvelope {
        match self {
            Self::EncounterPreference { envelope, .. }
            | Self::Handover { envelope, .. }
            | Self::Move { envelope, .. }
            | Self::Monitor { envelope, .. }
            | Self::Evade { envelope, .. }
            | Self::Feed { envelope, .. }
            | Self::Harvest { envelope, .. }
            | Self::Gather { envelope, .. }
            | Self::Fish { envelope, .. }
            | Self::Pickup { envelope, .. }
            | Self::Drop { envelope, .. }
            | Self::TendFire { envelope, .. }
            | Self::TreatScar { envelope, .. } | Self::TreatInjury { envelope, .. }
            | Self::PlaceHearth { envelope, .. }
            | Self::Construction { envelope, .. }
            | Self::OperateGate { envelope, .. }
            | Self::ImpactBoundary { envelope, .. }
            | Self::PlaceAssembly { envelope, .. }
            | Self::Cook { envelope, .. }
            | Self::Craft { envelope, .. }
            | Self::Eat { envelope, .. }
            | Self::TransferStock { envelope, .. }
            | Self::TransferItem { envelope, .. }
            | Self::Equipment { envelope, .. }
            | Self::Say { envelope, .. }
            | Self::Express { envelope, .. }
            | Self::DescriptiveAct { envelope, .. }
            | Self::StatusEffect { envelope, .. }
            | Self::Respawn { envelope }
            | Self::ConfirmFinalBlow { envelope, .. }
            | Self::Cancel { envelope, .. }
            | Self::WithdrawAttempt { envelope, .. }
            | Self::Follow { envelope, .. }
            | Self::Strike { envelope, .. }
            | Self::ReleaseStrike { envelope, .. }
            | Self::Guard { envelope, .. }
            | Self::Ranged { envelope, .. }
            | Self::Coaching {envelope,..}
            | Self::PracticeShot { envelope, .. }
            | Self::LearnRecord { envelope, .. }
            | Self::Teach { envelope, .. }
            | Self::InspectInventory { envelope, .. }
            | Self::InspectActivities { envelope, .. } => envelope,
        }
    }
    pub(crate) fn source_encoding(&self) -> &str {
        self.envelope().encoding.json.get()
    }
    pub(crate) fn source_edit_heap_bound(&self, extra: usize) -> Option<usize> {
        self.envelope().encoding.edit_heap_bound(extra)
    }
    pub(crate) fn envelope(&self) -> &CommandEnvelope {
        match self {
            Self::EncounterPreference { envelope, .. }
            | Self::Handover { envelope, .. }
            | Self::Move { envelope, .. }
            | Self::Monitor { envelope, .. }
            | Self::Evade { envelope, .. }
            | Self::Feed { envelope, .. }
            | Self::Harvest { envelope, .. }
            | Self::Gather { envelope, .. }
            | Self::Fish { envelope, .. }
            | Self::Pickup { envelope, .. }
            | Self::Drop { envelope, .. }
            | Self::TendFire { envelope, .. }
            | Self::TreatScar { envelope, .. } | Self::TreatInjury { envelope, .. }
            | Self::PlaceHearth { envelope, .. }
            | Self::Construction { envelope, .. }
            | Self::OperateGate { envelope, .. }
            | Self::ImpactBoundary { envelope, .. }
            | Self::PlaceAssembly { envelope, .. }
            | Self::Cook { envelope, .. }
            | Self::Craft { envelope, .. }
            | Self::Eat { envelope, .. }
            | Self::TransferStock { envelope, .. }
            | Self::TransferItem { envelope, .. }
            | Self::Equipment { envelope, .. }
            | Self::Say { envelope, .. }
            | Self::Express { envelope, .. }
            | Self::DescriptiveAct { envelope, .. }
            | Self::StatusEffect { envelope, .. }
            | Self::Respawn { envelope }
            | Self::ConfirmFinalBlow { envelope, .. }
            | Self::Cancel { envelope, .. }
            | Self::WithdrawAttempt { envelope, .. }
            | Self::Follow { envelope, .. }
            | Self::Strike { envelope, .. }
            | Self::ReleaseStrike { envelope, .. }
            | Self::Guard { envelope, .. }
            | Self::Ranged { envelope, .. }
            | Self::Coaching {envelope,..}
            | Self::PracticeShot { envelope, .. }
            | Self::LearnRecord { envelope, .. }
            | Self::Teach { envelope, .. }
            | Self::InspectInventory { envelope, .. }
            | Self::InspectActivities { envelope, .. } => envelope,
        }
    }
    pub(crate) fn kind(&self) -> &'static str {
        match self {
            Self::EncounterPreference { .. } => "encounter-preference",
            Self::Move { .. } => "move",
            Self::Monitor { .. } => "monitor",
            Self::Evade { .. } => "evade",
            Self::Handover { .. } => "handover",
            Self::Feed { .. } => "feed",
            Self::Harvest {..}=>"harvest",
            Self::Gather { .. } => "gather",
            Self::Fish { .. } => "fish",
            Self::Pickup { .. } => "pickup",
            Self::Drop { .. } => "drop",
            Self::TendFire { .. } => "tend-fire",
            Self::TreatScar { .. } => "treat-scar",
            Self::TreatInjury { .. } => "treat-injury",
            Self::PlaceHearth { .. } => "place-hearth",
            Self::Construction { .. } => "construction",
            Self::OperateGate { .. } => "operate-gate",
            Self::ImpactBoundary { .. } => "impact-boundary",
            Self::PlaceAssembly { .. } => "place-assembly",
            Self::Cook { .. } => "cook",
            Self::Craft { .. } => "craft",
            Self::Eat { .. } => "eat",
            Self::TransferStock { .. } => "transfer-stock",
            Self::TransferItem { selection, .. } => selection.arrangement.command_type(),
            Self::Equipment { request, .. } => match request {
                crate::execution::EquipmentRequest::Equip => "equip",
                crate::execution::EquipmentRequest::Unequip { .. } => "unequip",
            },
            Self::Say { .. } => "say",
            Self::Express {..} => "express",
            Self::DescriptiveAct { .. } => "descriptive-act",
            Self::StatusEffect { .. } => "status-effect",
            Self::Respawn { .. } => "respawn",
            Self::ConfirmFinalBlow { .. } => "confirm-final-blow",
            Self::Cancel { .. } => "cancel",
            Self::WithdrawAttempt { .. } => "withdraw-attempt",
            Self::Follow { .. } => "follow",
            Self::Strike { .. } => "strike",
            Self::ReleaseStrike { .. } => "release-strike",
            Self::Ranged { intent, .. } => intent.kind(),
            Self::Guard { .. } => "guard",
            Self::PracticeShot { .. } => "practice-shot",
            Self::LearnRecord { .. } => "learn-record",
            Self::Coaching {..} => "coaching",
            Self::Teach { .. } => "teach",
            Self::InspectInventory { .. } => "inspect-inventory",
            Self::InspectActivities { .. } => "inspect-activities",
        }
    }
    pub(crate) fn discovery_only(&self) -> bool {
        matches!(
            self,
            Self::Strike { .. }
        )
    }
    pub(crate) fn recorded(&self) -> Result<Self, serde_json::Error> {
        let mut value = self.clone();
        if self.envelope().human_initiated.is_some() {
            let encoding = self
                .envelope()
                .encoding
                .edit(None, &["humanInitiated"], None)?;
            let envelope = value.envelope_mut();
            envelope.encoding = encoding;
            envelope.human_initiated = None;
        }
        Ok(value)
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct ActivityOutput {
    pub port: String,
    pub item_id: String,
    pub definition_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub quantity: u64,
}
pub(crate) const NAVIGATION_TECHNICAL: &str = "navigation-technical";

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Outcome {
    #[serde(
        default,
        deserialize_with = "deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub spent: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub outputs: Option<Vec<ActivityOutput>>,
    pub ok: bool,
    pub code: String,
    pub message: crate::text::JsText,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub recipe_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub item_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub entity_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub goal_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub plan_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub action_id: Option<String>,
}

impl PartialEq for CommandEnvelope {
    fn eq(&self, other: &Self) -> bool {
        self.id == other.id
            && self.actor_id == other.actor_id
            && self.human_initiated == other.human_initiated
            && self.purpose == other.purpose
            && self.chosen_purpose == other.chosen_purpose
    }
}
impl Serialize for NativeCommand {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.envelope().encoding.json.serialize(serializer)
    }
}
impl crate::host::retained_size::HeapBytes for CommandEnvelope {
    fn heap_bytes(&self) -> Option<usize> {
        use crate::host::retained_size::{HeapBytes, heap_sum};
        heap_sum([
            self.id.heap_bytes()?,
            self.actor_id.heap_bytes()?,
            self.human_initiated.heap_bytes()?,
            self.purpose.heap_bytes()?,
            self.chosen_purpose.heap_bytes()?,
            self.encoding.heap_bytes(),
        ])
    }
}
