//! Complete provider requests and validation of their bounded typed answers.
//! The dispatch owner reserves and settles against the real transport receipt.

use super::{BoundSchema, RenderError};
use crate::{
    network::NetworkError,
    provider_transport::{
        PreparedProviderRequest, ProviderDestination, ProviderRoute, REQUEST_BYTES,
        deployment::{Deployment, OutputMode},
        macrofold::BillingMode,
        openai::DirectPrices,
    },
};
use openlegend_simulation::{
    host::{ByteBudget, ByteReservation},
    records::SqlCell,
    text::JsText,
};
use serde::Serialize;
use serde_json::Value;
use std::{collections::BTreeMap, sync::Arc};
use tokio::time::Instant;

#[derive(Serialize)]
#[serde(untagged)]
pub(crate) enum JudgmentState<'a> {
    Prompt(&'a str),
    ExactPrompt(&'a JsText),
    Structured(&'a Value),
}

#[derive(Serialize)]
pub(crate) struct Judgment<'a> {
    pub state: JudgmentState<'a>,
    pub questions: &'a Value,
}

#[derive(Clone)]
pub(crate) struct MacrofoldCatalog {
    pub(crate) billing: BillingMode,
    pub(crate) connection: Option<String>,
    pub(crate) output_mode: OutputMode,
}

impl MacrofoldCatalog {
    pub(crate) fn route<'a>(
        &'a self,
        model: &'a str,
        allowance: &'a str,
        timeout_seconds: u64,
    ) -> MacrofoldRoute<'a> {
        MacrofoldRoute {
            workspace_id: None,
            binding: MacrofoldBinding::Catalog {
                provider: "openrouter",
                model,
                billing_mode: self.billing.as_str(),
                provider_connection_id: self.connection.as_deref(),
                output_mode: self.output_mode,
            },
            max_cost_micro_usd: allowance,
            timeout_seconds,
        }
    }
}

#[derive(Clone, Copy, Serialize)]
#[serde(untagged)]
pub(crate) enum MacrofoldBinding<'a> {
    Catalog {
        provider: &'static str,
        model: &'a str,
        billing_mode: &'static str,
        #[serde(skip_serializing_if = "Option::is_none")]
        provider_connection_id: Option<&'a str>,
        #[serde(skip)]
        output_mode: OutputMode,
    },
    Deployment {
        deployment_id: uuid::Uuid,
        #[serde(skip_serializing_if = "Option::is_none")]
        deployment_revision_id: Option<uuid::Uuid>,
    },
}

#[derive(Clone, Copy)]
pub(crate) struct MacrofoldRoute<'a> {
    pub workspace_id: Option<uuid::Uuid>,
    pub binding: MacrofoldBinding<'a>,
    pub max_cost_micro_usd: &'a str,
    pub timeout_seconds: u64,
}

#[derive(Serialize)]
struct MacrofoldBody<'a, T> {
    #[serde(skip_serializing_if = "Option::is_none")]
    stream: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    workspace_id: Option<uuid::Uuid>,
    model_binding: MacrofoldBinding<'a>,
    input: T,
    limits: MacrofoldLimits<'a>,
}

#[derive(Serialize)]
struct MacrofoldLimits<'a> {
    max_cost_micro_usd: &'a str,
    max_output_tokens: usize,
    timeout_seconds: u64,
}

impl<'a> MacrofoldRoute<'a> {
    fn body<T>(&self, input: T, output_tokens: usize, stream: bool) -> MacrofoldBody<'a, T> {
        MacrofoldBody {
            stream: if matches!(self.binding, MacrofoldBinding::Deployment { .. }) {
                Some(stream)
            } else {
                stream.then_some(true)
            },
            workspace_id: self.workspace_id,
            model_binding: self.binding,
            input,
            limits: MacrofoldLimits {
                max_cost_micro_usd: self.max_cost_micro_usd,
                max_output_tokens: output_tokens,
                timeout_seconds: self.timeout_seconds,
            },
        }
    }
}

fn deployment_route<'a>(
    owner: &Deployment,
    allowance: &'a str,
    deadline: Instant,
) -> MacrofoldRoute<'a> {
    let target = owner.selection;
    let remaining = deadline.saturating_duration_since(Instant::now());
    MacrofoldRoute {
        workspace_id: Some(target.workspace_id),
        binding: MacrofoldBinding::Deployment {
            deployment_id: target.model_binding.deployment_id,
            deployment_revision_id: target.model_binding.deployment_revision_id,
        },
        max_cost_micro_usd: allowance,
        timeout_seconds: (remaining.as_secs() + u64::from(remaining.subsec_nanos() != 0)).min(240),
    }
}

pub(crate) fn deployment_judgment_request(
    destination: &ProviderDestination,
    owner: &Arc<Deployment>,
    deadline: Instant,
    input: Judgment<'_>,
    output_tokens: usize,
    request_id: &str,
    budget: &ByteBudget,
) -> Result<PreparedProviderRequest, NetworkError> {
    // A no-fee deployment still uses the ordinary durable admission path.
    judgment_request(
        destination,
        "",
        Some(deployment_route(owner, "0", deadline)),
        input,
        output_tokens,
        request_id,
        budget,
    )
    .map(|request| request.for_deployment(owner))
}

pub(crate) fn judgment_request(
    destination: &ProviderDestination,
    model: &str,
    macrofold: Option<MacrofoldRoute<'_>>,
    judgment: Judgment<'_>,
    max_output_tokens: usize,
    request_id: &str,
    budget: &ByteBudget,
) -> Result<PreparedProviderRequest, NetworkError> {
    let questions = judgment
        .questions
        .as_object()
        .ok_or(NetworkError::Transfer)?;
    if questions.is_empty() {
        return Err(NetworkError::Transfer);
    }
    if destination.route() == crate::provider_transport::ProviderRoute::WorkerJudge {
        return destination.worker_request(request_id, &judgment, budget);
    }
    if let Some(route) = macrofold {
        let output = max_output_tokens.min(1024.max(questions.len().saturating_mul(64)));
        destination.inference(
            &route.body(judgment, output, false),
            Some(request_id),
            budget,
        )
    } else {
        #[derive(Serialize)]
        struct Direct<'a> {
            model: &'a str,
            #[serde(flatten)]
            input: Judgment<'a>,
        }
        destination.inference(
            &Direct {
                model,
                input: judgment,
            },
            None,
            budget,
        )
    }
}

pub(crate) struct Generation<'a> {
    pub schema_name: &'a str,
    pub schema: &'a Value,
    pub instructions: &'a str,
    pub prompt: &'a str,
    pub effort: Option<&'a str>,
    pub max_output_tokens: usize,
    pub stream: bool,
    /// The checked schema size when direct Responses needs JSON mode for optional operations.
    pub direct_json_schema_bytes: Option<usize>,
}

/// Count the fully bound NPC response schema against the CG08 schema limit.
pub(crate) fn npc_schema_bytes(schema: &Value) -> Result<usize, RenderError> {
    let bytes = openlegend_simulation::encoding::json_record_len(schema)
        .map_err(|_| RenderError::Contract)?;
    if bytes > 65_536 {
        return Err(RenderError::ContextLimit);
    }
    Ok(bytes)
}

#[derive(Serialize)]
struct Reasoning<'a> {
    effort: &'a str,
}

#[derive(Serialize)]
struct JsonSchema<'a> {
    name: &'a str,
    strict: bool,
    schema: &'a Value,
}

pub(crate) fn generation_request(
    destination: &ProviderDestination,
    model: &str,
    macrofold: Option<MacrofoldRoute<'_>>,
    direct_prices: Option<&Arc<DirectPrices>>,
    generation: Generation<'_>,
    request_id: &str,
    budget: &ByteBudget,
) -> Result<PreparedProviderRequest, NetworkError> {
    if destination.route() == crate::provider_transport::ProviderRoute::WorkerGenerate {
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Input<'a> {
            model: &'a str,
            task: &'a str,
            instructions: &'a str,
            context: &'a str,
            schema: &'a Value,
            schema_name: &'a str,
            max_output_tokens: usize,
            #[serde(skip_serializing_if = "Option::is_none")]
            reasoning_effort: Option<&'a str>,
        }
        return destination.worker_request(
            request_id,
            &Input {
                model,
                task: generation.schema_name,
                instructions: generation.instructions,
                context: generation.prompt,
                schema: generation.schema,
                schema_name: generation.schema_name,
                max_output_tokens: generation.max_output_tokens,
                reasoning_effort: generation.effort,
            },
            budget,
        );
    }
    let prices = if destination.route() == ProviderRoute::OpenAi {
        Some(direct_prices.filter(|prices| prices.model == model).ok_or(NetworkError::Destination)?)
    } else {
        None
    };
    let request = render_generation(
        destination,
        model,
        macrofold,
        None,
        generation,
        request_id,
        budget,
    )?;
    if let Some(prices) = prices {
        return Ok(request.for_openai(prices));
    }
    Ok(request)
}

pub(crate) fn deployment_generation_request(
    destination: &ProviderDestination,
    owner: &Arc<Deployment>,
    allowance: &str,
    deadline: Instant,
    mode: OutputMode,
    generation: Generation<'_>,
    request_id: &str,
    budget: &ByteBudget,
) -> Result<PreparedProviderRequest, NetworkError> {
    render_generation(
        destination,
        "",
        Some(deployment_route(owner, allowance, deadline)),
        Some(mode),
        generation,
        request_id,
        budget,
    )
    .map(|request| request.for_deployment(owner))
}

fn render_generation(
    destination: &ProviderDestination,
    model: &str,
    macrofold: Option<MacrofoldRoute<'_>>,
    deployment_mode: Option<OutputMode>,
    generation: Generation<'_>,
    request_id: &str,
    budget: &ByteBudget,
) -> Result<PreparedProviderRequest, NetworkError> {
    #[derive(Serialize)]
    struct Message<'a> {
        role: &'static str,
        content: &'a str,
    }
    // Responses checks for JSON instructions in the input messages. A
    // top-level instructions string alone fails that check for json_object.
    // Keep the schema in the trusted message and the game evidence separate.
    fn messages<'a>(role: &'static str, instructions: &'a str, prompt: &'a str) -> [Message<'a>; 2] {
        [Message { role, content: instructions }, Message { role: "user", content: prompt }]
    }

    let schema = JsonSchema {
        name: generation.schema_name,
        strict: true,
        schema: generation.schema,
    };
    let reasoning = generation.effort.map(|effort| Reasoning { effort });
    if let Some(route) = macrofold {
        let (catalog, mode) = match route.binding {
            MacrofoldBinding::Catalog { output_mode, .. } => (true, output_mode),
            MacrofoldBinding::Deployment { .. } => {
                (false, deployment_mode.ok_or(NetworkError::Transfer)?)
            }
        };
        #[derive(Serialize)]
        struct ResponseFormat<'a> {
            #[serde(rename = "type")]
            kind: &'static str,
            #[serde(skip_serializing_if = "Option::is_none")]
            json_schema: Option<JsonSchema<'a>>,
        }
        #[derive(Serialize)]
        struct Provider {
            require_parameters: bool,
        }
        #[derive(Serialize)]
        struct Input<'a> {
            messages: [Message<'a>; 2],
            max_tokens: usize,
            #[serde(skip_serializing_if = "Option::is_none")]
            response_format: Option<ResponseFormat<'a>>,
            #[serde(skip_serializing_if = "Option::is_none")]
            provider: Option<Provider>,
            #[serde(skip_serializing_if = "Option::is_none")]
            reasoning: Option<Reasoning<'a>>,
        }
        let guided = matches!(mode, OutputMode::JsonObject | OutputMode::PromptedJson);
        let instructions = if guided {
            let bytes = openlegend_simulation::encoding::json_record_len(generation.schema)
                .map_err(|_| NetworkError::Transfer)?;
            Some(schema_instructions(&generation, bytes, budget)?)
        } else {
            None
        };
        let response_format = match mode {
            OutputMode::PromptedJson => None,
            OutputMode::JsonObject => Some(ResponseFormat {
                kind: "json_object",
                json_schema: None,
            }),
            OutputMode::JsonSchema => Some(ResponseFormat {
                kind: "json_schema",
                json_schema: Some(schema),
            }),
        };
        let input = Input {
            messages: messages(
                "system",
                instructions.as_ref().map_or(generation.instructions, |(message, _)| message),
                generation.prompt,
            ),
            max_tokens: generation.max_output_tokens,
            response_format,
            provider: catalog.then_some(Provider {
                require_parameters: true,
            }),
            reasoning: catalog.then_some(reasoning).flatten(),
        };
        destination.inference(
            &route.body(input, generation.max_output_tokens, generation.stream),
            Some(request_id),
            budget,
        )
    } else {
        #[derive(Serialize)]
        struct Format<'a> {
            #[serde(rename = "type")]
            kind: &'static str,
            #[serde(flatten)]
            schema: Option<JsonSchema<'a>>,
        }
        #[derive(Serialize)]
        struct Text<'a> {
            format: Format<'a>,
        }
        #[derive(Serialize)]
        struct Direct<'a> {
            model: &'a str,
            input: [Message<'a>; 2],
            store: bool,
            service_tier: &'static str,
            max_output_tokens: usize,
            text: Text<'a>,
            #[serde(skip_serializing_if = "Option::is_none")]
            reasoning: Option<Reasoning<'a>>,
        }
        if destination.route() != ProviderRoute::OpenAi {
            return Err(NetworkError::Destination);
        }
        let instructions = generation.direct_json_schema_bytes
            .map(|bytes| schema_instructions(&generation, bytes, budget))
            .transpose()?;
        let format = if instructions.is_some() {
            Format { kind: "json_object", schema: None }
        } else {
            Format { kind: "json_schema", schema: Some(schema) }
        };
        destination.inference(
            &Direct {
                model,
                input: messages(
                    "developer",
                    instructions.as_ref().map_or(generation.instructions, |(message, _)| message),
                    generation.prompt,
                ),
                store: false,
                service_tier: "default",
                max_output_tokens: generation.max_output_tokens,
                text: Text { format },
                reasoning,
            },
            Some(request_id),
            budget,
        )
    }
}

/// Encode the actual bound schema once into the trusted instructions. Its
/// bytes and the original message share the existing request byte allowance.
fn schema_instructions(
    generation: &Generation<'_>,
    schema_bytes: usize,
    budget: &ByteBudget,
) -> Result<(String, ByteReservation), NetworkError> {
    use openlegend_simulation::encoding::write_json_record;
    const GUIDANCE: &str =
        "\n\nReturn only JSON matching this schema. Do not use Markdown fences or tools.\n";
    let total = generation.instructions.len().saturating_add(GUIDANCE.len()).saturating_add(schema_bytes);
    if total.saturating_add(generation.prompt.len()) > REQUEST_BYTES {
        return Err(NetworkError::Capacity);
    }
    let custody = budget.reserve(total).map_err(|_| NetworkError::Capacity)?;
    let mut message = Vec::new();
    message.try_reserve_exact(total).map_err(|_| NetworkError::Capacity)?;
    message.extend_from_slice(generation.instructions.as_bytes());
    message.extend_from_slice(GUIDANCE.as_bytes());
    write_json_record(generation.schema, &mut message).map_err(|_| NetworkError::Transfer)?;
    Ok((String::from_utf8(message).map_err(|_| NetworkError::Transfer)?, custody))
}

pub(crate) struct JudgmentAnswer {
    values: BTreeMap<String, Answer>,
    _custody: ByteReservation,
}

enum Answer {
    Choice {
        selected: String,
        probabilities: BTreeMap<String, f64>,
    },
    Predicate(f64),
    Score(f64),
}

impl JudgmentAnswer {
    pub(crate) fn choice(&self, id: &str) -> Option<&str> {
        match self.values.get(id)? {
            Answer::Choice { selected, .. } => Some(selected),
            _ => None,
        }
    }
    pub(crate) fn probability(&self, id: &str, choice: &str) -> Option<f64> {
        match self.values.get(id)? {
            Answer::Choice { probabilities, .. } => probabilities.get(choice).copied(),
            _ => None,
        }
    }

    pub(crate) fn strictly_prefers(&self, id: &str, choice: &str) -> bool {
        let Some(Answer::Choice { probabilities, .. }) = self.values.get(id) else {
            return false;
        };
        probabilities.get(choice).is_some_and(|score| {
            probabilities
                .iter()
                .all(|(alternative, other)| alternative == choice || other < score)
        })
    }
    pub(crate) fn predicate(&self, id: &str) -> Option<f64> {
        match self.values.get(id)? {
            Answer::Predicate(value) => Some(*value),
            _ => None,
        }
    }
    pub(crate) fn score(&self, id: &str) -> Option<f64> {
        match self.values.get(id)? {
            Answer::Score(value) => Some(*value),
            _ => None,
        }
    }
}

/// Select the highest offered finite score, with the first offered choice
/// winning ties. Provider arithmetic does not have to sum to one.
pub(crate) fn decode_judgment(
    data: &Value,
    questions: &Value,
    budget: &ByteBudget,
) -> Result<JudgmentAnswer, RenderError> {
    decode_answers(data, questions, budget, false)
}

/// An unanswered optional relevance question supplies no selected evidence.
/// Responses still must match the offered rubric for every answer provided.
pub(crate) fn decode_optional_attention(
    data: &Value,
    questions: &Value,
    budget: &ByteBudget,
) -> Result<JudgmentAnswer, RenderError> {
    decode_answers(data, questions, budget, true)
}

fn decode_answers(
    data: &Value,
    questions: &Value,
    budget: &ByteBudget,
    allow_missing: bool,
) -> Result<JudgmentAnswer, RenderError> {
    let invalid = RenderError::InvalidResponse;
    let questions = questions.as_object().ok_or(RenderError::Contract)?;
    let answers = data["answers"]
        .as_object()
        .ok_or(RenderError::InvalidResponse)?;
    if data["truncated"].as_bool() == Some(true) {
        return Err(RenderError::InvalidResponse);
    }
    let bytes = questions
        .iter()
        .try_fold(256usize, |total, (id, question)| {
            let keys = question["criteria"]
                .as_object()
                .map_or(Some(0), |criteria| {
                    criteria.keys().try_fold(0usize, |total, key| {
                        total
                            .checked_add(128)?
                            .checked_add(key.len().checked_mul(2)?)
                    })
                })?;
            total
                .checked_add(256)?
                .checked_add(id.len())?
                .checked_add(keys)
        })
        .ok_or(RenderError::Capacity)?;
    let custody = budget.reserve(bytes).map_err(|_| RenderError::Capacity)?;
    let mut values = BTreeMap::new();
    for (id, question) in questions {
        let Some(answer) = answers.get(id) else {
            if allow_missing {
                continue;
            }
            return Err(invalid);
        };
        if answer["type"] != question["type"] {
            return Err(invalid);
        }
        if answer
            .get("confidence")
            .is_some_and(|value| finite(value).is_none())
        {
            return Err(RenderError::InvalidResponse);
        }
        let value = match question["type"].as_str() {
            Some("noul") => {
                Answer::Predicate(finite(&answer["noul"]).ok_or(RenderError::InvalidResponse)?)
            }
            Some("score") => {
                let labels = question["criteria"]
                    .as_array()
                    .ok_or(RenderError::Contract)?;
                for index in 0..labels.len() {
                    finite(&answer["probabilities"][index.to_string()])
                        .ok_or(RenderError::InvalidResponse)?;
                }
                Answer::Score(finite(&answer["score"]).ok_or(RenderError::InvalidResponse)?)
            }
            Some("choice") => {
                let offered = question["criteria"]
                    .as_object()
                    .ok_or(RenderError::Contract)?;
                let mut best = None;
                let mut probabilities = BTreeMap::new();
                for key in offered.keys() {
                    let probability = finite(&answer["probabilities"][key])
                        .ok_or(RenderError::InvalidResponse)?;
                    if best.is_none_or(|(_, prior)| probability > prior) {
                        best = Some((key, probability));
                    }
                    probabilities.insert(key.clone(), probability);
                }
                Answer::Choice {
                    selected: best.ok_or(RenderError::Contract)?.0.clone(),
                    probabilities,
                }
            }
            _ => return Err(RenderError::Contract),
        };
        values.insert(id.clone(), value);
    }
    Ok(JudgmentAnswer {
        values,
        _custody: custody,
    })
}

fn finite(value: &Value) -> Option<f64> {
    value.as_f64().filter(|value| value.is_finite())
}

pub(crate) struct GenerationOutput {
    value: SqlCell,
    custody: ByteReservation,
}

impl GenerationOutput {
    pub(crate) fn into_parts(self) -> (SqlCell, ByteReservation) {
        (self.value, self.custody)
    }
}

/// Decode one complete provider result. Raw provider bytes, shape workspace
/// and the returned graph each have independent admission.
pub(crate) fn generation_output(
    text: &str,
    schema: &BoundSchema,
    budget: &ByteBudget,
) -> Result<GenerationOutput, RenderError> {
    // Native response admission applies the same envelope cap before effects.
    if text.len() > 40_000 {
        return Err(RenderError::InvalidResponse);
    }
    let size = openlegend_simulation::runtime::RuntimeNpcOperations::generation_decode_bound(text)
        .ok_or(RenderError::InvalidResponse)?;
    let custody = budget.reserve(size).map_err(|_| RenderError::Capacity)?;
    let mut value = serde_json::from_str(text).map_err(|_| RenderError::InvalidResponse)?;
    schema.validate_generation(&mut value)?;
    Ok(GenerationOutput { value, custody })
}
