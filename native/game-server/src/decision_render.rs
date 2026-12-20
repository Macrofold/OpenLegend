//! Render the installed decision contract from one actor's already-permitted
//! preparation. The caller retains its native evidence and response ticket.
//! This code neither discovers facts nor confers permission to use a handle.

use openlegend_simulation::{
    host::{ByteBudget, ByteReservation},
    values::DefinitionPin,
};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use std::collections::HashMap;

mod attention;
mod choices;
mod prompt;
pub(crate) mod provider;
mod scheduling;
mod schema;

pub(crate) use attention::{BoundAttention, RecallBatch};
pub(crate) use prompt::{ObservationReference, PreparedPrompt, fit_observation_references};
pub(crate) use scheduling::SchedulingPolicy;
pub(crate) use schema::{BoundSchema, ResponseReferences, tree_bytes};

#[derive(Debug)]
pub(crate) enum RenderError {
    Capacity,
    ContextLimit,
    Field(&'static str),
    Contract,
    InvalidResponse,
}

impl std::fmt::Display for RenderError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            Self::Capacity => formatter.write_str("Decision preparation capacity is occupied"),
            Self::ContextLimit => {
                formatter.write_str("The complete decision context exceeds its limit")
            }
            Self::Field(field) => {
                write!(formatter, "The permitted decision context has no {field}")
            }
            Self::Contract => formatter.write_str("The installed decision contract is unavailable"),
            Self::InvalidResponse => {
                formatter.write_str("The response does not match its offered contract")
            }
        }
    }
}

impl std::error::Error for RenderError {}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct DecisionPolicy {
    pub(crate) instructions_version: String,
    pub(crate) response_instructions: String,
    pub(crate) appraisal_policies: Vec<AppraisalPolicy>,
    pub(crate) appraisal_source_limit: usize,
    pub(crate) reflection: ReflectionPolicy,
    pub(crate) query_instructions: String,
    context_bytes: usize,
    text: HashMap<String, String>,
    named_times: Vec<String>,
    output_families: Vec<String>,
    pub(crate) navigation: String,
    pub(crate) activity_coverage: String,
    pub(crate) requests: Value,
    pub(crate) knowledge_instructions: String,
    pub(crate) expression_guidance: [String; 2],
    questions: Vec<QuestionSet>,
    action_attention: [AttentionTemplate; 2],
    recall_attention: AttentionTemplate,
    recall_threshold: f64,
    pub(crate) recent_recall: usize,
    pub(crate) choice_threshold: f64,
    judgment_characters: [usize; 2],
    references: HashMap<String, String>,
    schemas: Vec<SchemaVariant>,
    choices: Value,
    pub(crate) scheduling: SchedulingPolicy,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct AppraisalPolicy {
    pub(crate) ordinal: usize,
    pub(crate) pin: DefinitionPin,
    pub(crate) label: String,
    pub(crate) value: AppraisalScale,
    pub(crate) lifetime: String,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "kebab-case", deny_unknown_fields)]
pub(crate) enum AppraisalScale {
    Qualitative,
    Scaled { min: f64, max: f64 },
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct ReflectionPolicy {
    pub(crate) instructions: String,
    pub(crate) workspace_guidance: String,
    pub(crate) default_model: String,
    pub(crate) model_parameters: Value,
    pub(crate) day_seconds: f64,
    pub(crate) minimum_interval_seconds: f64,
    pub(crate) stimulus: String,
    pub(crate) permissions: Value,
    schema: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct QuestionSet {
    addressed: bool,
    speech: bool,
    generation: bool,
    questions: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct SchemaVariant {
    speech: bool,
    expressions: bool,
    schema: Value,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct AttentionTemplate {
    policy: String,
    question: Value,
}

pub(crate) struct OfferedAction<'a> {
    pub(crate) id: &'a str,
    pub(crate) description: &'a str,
}

pub(crate) struct RouteQuestions<'a> {
    template: &'a Value,
    criteria: &'a Map<String, Value>,
}

pub(crate) struct BoundRouteQuestions {
    value: Value,
    _custody: ByteReservation,
}

impl BoundRouteQuestions {
    pub(crate) fn as_value(&self) -> &Value {
        &self.value
    }
}

impl RouteQuestions<'_> {
    pub(crate) fn generation_levels(&self) -> impl Iterator<Item = (i32, &'static str)> + '_ {
        self.criteria.keys().filter_map(|key| match key.as_str() {
            "level2" => Some((2, "level2")),
            "level3" => Some((3, "level3")),
            "level4" => Some((4, "level4")),
            _ => None,
        })
    }

    /// Clone and fund the installed questions with only the usable generation
    /// criteria. Reuse this exact value for request serialization and decoding.
    pub(crate) fn bind(
        self,
        offers: impl Fn(&str) -> bool,
        budget: &ByteBudget,
    ) -> Result<BoundRouteQuestions, RenderError> {
        let custody = budget
            .reserve(tree_bytes(self.template))
            .map_err(|_| RenderError::Capacity)?;
        let mut value = self.template.clone();
        value
            .pointer_mut("/route/criteria")
            .and_then(Value::as_object_mut)
            .expect("checked route criteria")
            .retain(|key, _| matches!(key.as_str(), "native" | "level1") || offers(key));
        Ok(BoundRouteQuestions {
            value,
            _custody: custody,
        })
    }
}

impl DecisionPolicy {
    /// Borrow the installed routing template with its authored maximum level.
    pub(crate) fn route_questions(
        &self,
        addressed: bool,
        speech: bool,
    ) -> Result<RouteQuestions<'_>, RenderError> {
        let template = self
            .questions
            .iter()
            .find(|set| set.addressed == addressed && set.speech == speech && set.generation)
            .map(|set| &set.questions)
            .ok_or(RenderError::Contract)?;
        let criteria = template
            .pointer("/route/criteria")
            .and_then(Value::as_object)
            .ok_or(RenderError::Contract)?;
        Ok(RouteQuestions { template, criteria })
    }

    /// Borrow the same release schema used by ordinary reply validation.
    pub(crate) fn appraisal_template(&self) -> Option<&Value> {
        self.schemas
            .first()?
            .schema
            .pointer("/properties/operations/items/anyOf")?
            .as_array()?
            .iter()
            .filter_map(|operation| operation.pointer("/properties/appraise"))
            .find(|field| field.get("anyOf").is_some())
    }

    pub(crate) fn prompt(
        &self,
        fields: &Map<String, Value>,
        actions: &[OfferedAction<'_>],
        include_actions: bool,
        budget: &ByteBudget,
    ) -> Result<PreparedPrompt, RenderError> {
        prompt::render(self, fields, actions, include_actions, prompt::Task::Route, budget)
    }

    /// The same fixed bytes held for query-enabled provider instructions also
    /// reduce the room available to this shape of generation prompt.
    pub(crate) fn query_instruction_bytes(&self) -> usize {
        self.query_instructions.len().saturating_add(1)
    }

    pub(crate) fn generation_prompt(
        &self,
        fields: &Map<String, Value>,
        actions: &[OfferedAction<'_>],
        include_actions: bool,
        queries: bool,
        budget: &ByteBudget,
    ) -> Result<PreparedPrompt, RenderError> {
        prompt::render(self, fields, actions, include_actions, prompt::Task::Respond { queries }, budget)
    }

    fn text(&self, fragment: &str) -> Result<&str, RenderError> {
        self.text
            .get(fragment)
            .map(String::as_str)
            .ok_or(RenderError::Contract)
    }
}
