//! Common provider terminal and independently accounted decoded body.

use super::{CallFailure, ModelUsage, ProviderObservation};
use crate::provider_transport::{
    FundedReply, HttpEvidence,
    deployment::{DeploymentAttribution, DeploymentRevision},
    macrofold::{self, BillingBinding, BillingMode},
    openai,
    valid_reference,
};
use openlegend_simulation::{
    encoding::json_tree_allocation_bound,
    host::{ByteBudget, ByteReservation},
};
use serde_json::Value;

/// A complete Run can settle its price even when its chat reply cannot be
/// applied. Only an ordinary stop supplies text to the caller's own decoder.
pub(crate) fn macrofold_generation_text(value: &Value) -> Result<&str, CallFailure> {
    let Some([choice]) = value["choices"].as_array().map(Vec::as_slice) else {
        return Err(CallFailure::Invalid);
    };
    let message = choice["message"].as_object().ok_or(CallFailure::Invalid)?;
    if message
        .get("refusal")
        .is_some_and(|value| !value.is_null() && value.as_str() != Some(""))
    {
        return Err(CallFailure::Invalid);
    }
    match choice["finish_reason"].as_str() {
        Some("stop") => message
            .get("content")
            .and_then(Value::as_str)
            .ok_or(CallFailure::Invalid),
        Some("length") => Err(CallFailure::ProviderOutputLimit),
        _ => Err(CallFailure::Invalid),
    }
}

/// Assemble funded text from a completed Responses envelope. Unsupported or
/// partial content cannot contribute even a fragment to the local validator.
pub(crate) fn openai_generation_text(
    value: &Value,
    budget: &ByteBudget,
) -> Result<DirectText, CallFailure> {
    let output = value["output"].as_array().ok_or(CallFailure::Invalid)?;
    let mut bytes = 0usize;
    for item in output {
        match item["type"].as_str() {
            Some("reasoning") => continue,
            Some("message") => {}
            _ => return Err(CallFailure::Invalid),
        }
        if item
            .get("status")
            .is_some_and(|status| status != "completed")
            || item.get("role").is_some_and(|role| role != "assistant")
        {
            return Err(CallFailure::Invalid);
        }
        for part in item["content"].as_array().ok_or(CallFailure::Invalid)? {
            let text = match part["type"].as_str() {
                Some("refusal") => return Err(CallFailure::Refused(None)),
                Some("output_text") => part["text"].as_str().ok_or(CallFailure::Invalid)?,
                _ => return Err(CallFailure::Invalid),
            };
            bytes = bytes
                .checked_add(text.len())
                .filter(|bytes| *bytes <= 40_000)
                .ok_or(CallFailure::Invalid)?;
        }
    }
    if bytes == 0 {
        return Err(CallFailure::Invalid);
    }
    let custody = budget
        .reserve(bytes)
        .map_err(|_| CallFailure::DecisionCapacity)?;
    let mut text = String::with_capacity(bytes);
    for item in output.iter().filter(|item| item["type"] == "message") {
        for part in item["content"].as_array().expect("validated message content") {
            text.push_str(part["text"].as_str().expect("validated output text"));
        }
    }
    Ok(DirectText {
        text,
        _custody: custody,
    })
}

pub(crate) struct DirectText {
    pub(crate) text: String,
    _custody: ByteReservation,
}

/// Decode the common provider envelope and retain charge evidence independently
/// of the consumer's prepared answer, including a rejected answer.
pub(crate) fn decode_provider<T, F>(
    billing: Option<BillingMode>,
    budget: ByteBudget,
    use_output: F,
) -> impl FnOnce(FundedReply, &HttpEvidence) -> ProviderObservation<T>
where
    F: FnOnce(&Value) -> Result<T, CallFailure>,
{
    decode_provider_bound(
        billing.map(|mode| BillingBinding {
            mode,
            deployment: None,
        }),
        false,
        budget,
        use_output,
    )
}

pub(crate) fn decode_provider_bound<T, F>(
    billing: Option<BillingBinding>,
    native: bool,
    budget: ByteBudget,
    use_output: F,
) -> impl FnOnce(FundedReply, &HttpEvidence) -> ProviderObservation<T>
where
    F: FnOnce(&Value) -> Result<T, CallFailure>,
{
    move |body, http| {
        let mut observation = ProviderObservation {
            value: Err(CallFailure::Invalid),
            provider_request_id: http.trace_id.clone(),
            macrofold_run: None,
            model: None,
            usage: None,
            charged_microusd: None,
            completion_uncertain: true,
            proof: Default::default(),
            unsupported_deployment: false,
        };
        if let Some(binding) = body.worker.as_ref() {
            let parsed = match FundedJson::read_bytes(&body.bytes, &budget) {
                Ok(parsed) => parsed,
                Err(error) => {
                    observation.value = Err(error);
                    return observation;
                }
            };
            let envelope = &parsed.value;
            let receipt = &envelope["receipt"];
            if !binding.matches(receipt) {
                return observation;
            }
            let Some(sent) = receipt["dispatched"].as_bool() else {
                return observation;
            };
            observation.proof.shared_dispatched = Some(sent);
            observation.completion_uncertain =
                receipt["completionUncertain"].as_bool().unwrap_or(false)
                    || envelope["outcome"] == "uncertain";
            observation.charged_microusd = receipt["estimatedCostUsd"]
                .as_f64()
                .filter(|n| n.is_finite() && *n >= 0.0 && *n <= 9007199254.0)
                .map(|n| (n * 1e6).ceil() as u64);
            observation.usage = receipt["usage"]["inputTokens"]
                .as_u64()
                .zip(receipt["usage"]["outputTokens"].as_u64())
                .map(|(input_tokens, output_tokens)| ModelUsage {
                    input_tokens,
                    output_tokens,
                    ..ModelUsage::default()
                });
            observation.provider_request_id = receipt["providerRequestId"]
                .as_str()
                .filter(|s| s.len() <= 256)
                .map(str::to_owned);
            observation.model = receipt["model"]
                .as_str()
                .filter(|s| s.len() <= 240)
                .map(str::to_owned);
            if envelope["outcome"] == "value" && sent && !observation.completion_uncertain {
                observation.value = use_output(&envelope["value"]);
            } else if !sent {
                observation.value = Err(CallFailure::Admission);
            }
            return observation;
        }
        if let Some(binding) = billing {
            let result = if let Some(observed) = &body.observed {
                observation.provider_request_id = Some(observed.run.id.clone());
                observation.macrofold_run = observed.run.inference_id;
                macrofold::observed_terminal(
                    &observed.run.id,
                    &observed.status,
                    &body.bytes,
                    binding,
                )
                .ok()
                .flatten()
            } else {
                macrofold::MacrofoldAdmission::read(&body.bytes)
                    .ok()
                    .and_then(|admission| {
                        observation.provider_request_id = Some(admission.run_id.to_owned());
                        observation.macrofold_run = admission.inference_id();
                        admission.terminal(binding).ok().flatten()
                    })
            };
            if let Some(result) = result {
                observation.model = result.model_revision.map(str::to_owned);
                observation.usage = result.usage.map(|usage| ModelUsage {
                    input_tokens: usage.input_tokens,
                    output_tokens: usage.output_tokens,
                    cached_input_tokens: usage.cached_input_tokens,
                    cache_write_input_tokens: usage.cache_write_input_tokens,
                    reasoning_tokens: usage.reasoning_output_tokens,
                });
                observation.charged_microusd = result.estimated_micro_usd;
                observation.completion_uncertain = result.completion_uncertain;
                observation.unsupported_deployment = result.reason
                    == Some("unsupported_model_capability")
                    && !result.completion_uncertain;
                if binding.deployment.is_some() {
                    observation.proof.macrofold_deployment =
                        result
                            .deployment
                            .map(
                                |(deployment_id, deployment_revision_id)| DeploymentRevision {
                                    deployment_id,
                                    deployment_revision_id,
                                },
                            );
                    observation.proof.macrofold_cost_attribution = result
                        .deployment
                        .filter(|_| result.fixed_fee_attribution)
                        .map(|(deployment_id, _)| DeploymentAttribution::new(deployment_id));
                }
                if let Some(output) = result.output {
                    // The terminal Run already established what can be settled.
                    // A local decode refusal only affects use of the answer.
                    match FundedJson::read(output.get(), &budget) {
                        Ok(parsed) => {
                            capture_native_facts(&mut observation, &parsed.value, native);
                            if observation.proof.native_truncated != Some(true) {
                                observation.value = use_output(&parsed.value);
                            }
                        }
                        Err(error) => observation.value = Err(error),
                    }
                } else if let Some(refusal) = result.provider_refusal {
                    observation.value = Err(CallFailure::Refused(refusal.http_status));
                }
            }
        } else {
            if body.direct_prices.is_some() {
                observation.proof.responses_outcome = Some(openai::Outcome::Unknown);
            }
            let parsed = match FundedJson::read_bytes(&body.bytes, &budget) {
                Ok(parsed) => parsed,
                Err(error) => {
                    observation.value = Err(error);
                    return observation;
                }
            };
            if let Some(binding) = body.direct_prices.as_deref() {
                observe_openai(&mut observation, &parsed.value, binding, use_output);
                return observation;
            }
            observation.model = parsed.value["model"].as_str().map(str::to_owned);
            observation.provider_request_id = parsed.value["id"]
                .as_str()
                .map(str::to_owned)
                .or(observation.provider_request_id);
            observation.usage = parsed.value["usage"]["input_tokens"]
                .as_u64()
                .zip(parsed.value["usage"]["output_tokens"].as_u64())
                .map(|(input_tokens, output_tokens)| ModelUsage {
                    input_tokens,
                    output_tokens,
                    ..ModelUsage::default()
                });
            observation.completion_uncertain = false;
            capture_native_facts(&mut observation, &parsed.value, native);
            if observation.proof.native_truncated != Some(true) {
                observation.value = use_output(&parsed.value);
            }
        }
        observation
    }
}

fn observe_openai<T>(
    observation: &mut ProviderObservation<T>,
    value: &Value,
    binding: &openai::DirectPrices,
    use_output: impl FnOnce(&Value) -> Result<T, CallFailure>,
) {
    let model = value["model"]
        .as_str()
        .filter(|model| openai::model_identifier(model));
    observation.model = model.map(str::to_owned);
    // Prefer the HTTP request ID for provider tracing, with the response ID as fallback.
    if observation.provider_request_id.is_none() {
        observation.provider_request_id = value["id"]
            .as_str()
            .filter(|id| valid_reference(id, 256))
            .map(str::to_owned);
    }
    let terminal = match value["status"].as_str() {
        Some("completed") if value["error"].is_null() && value["incomplete_details"].is_null() => {
            Ok(())
        }
        Some("incomplete") if value["incomplete_details"]["reason"] == "max_output_tokens" => {
            Err(CallFailure::ProviderOutputLimit)
        }
        Some("incomplete") => Err(CallFailure::ProviderIncomplete),
        Some("failed") => Err(CallFailure::ProviderFailed),
        Some("cancelled") => Err(CallFailure::Cancelled),
        _ => Err(CallFailure::CompletionUnconfirmed),
    };
    observation.completion_uncertain = matches!(terminal, Err(CallFailure::CompletionUnconfirmed));
    if let Some(usage) = openai::Usage::read(&value["usage"]) {
        if !observation.completion_uncertain {
            observation.charged_microusd = usage.amount(binding, model);
        }
        observation.usage = Some(usage.tokens);
    }
    observation.value = terminal.and_then(|()| use_output(value));
    observation.proof.responses_outcome = Some(match &observation.value {
        Err(CallFailure::ProviderOutputLimit | CallFailure::ProviderIncomplete) => {
            openai::Outcome::Incomplete
        }
        Err(CallFailure::ProviderFailed) => openai::Outcome::Failed,
        Err(CallFailure::Cancelled) => openai::Outcome::Cancelled,
        Err(CallFailure::Refused(_)) => openai::Outcome::Refused,
        Err(CallFailure::Invalid) => openai::Outcome::Invalid,
        Err(CallFailure::CompletionUnconfirmed) => openai::Outcome::Unknown,
        _ => openai::Outcome::Completed,
    });
}

fn capture_native_facts<T>(observation: &mut ProviderObservation<T>, output: &Value, native: bool) {
    if native {
        observation.proof.native_latency_ms = output["latency_ms"]
            .as_f64()
            .filter(|latency| latency.is_finite() && *latency >= 0.);
        observation.proof.native_truncated = output["truncated"].as_bool();
    }
}

struct FundedJson {
    value: Value,
    _custody: ByteReservation,
}

pub(crate) fn decode_embeddings(
    body: FundedReply,
    http: &HttpEvidence,
    count: usize,
    dimensions: usize,
    input_price: Option<(&str, &[String], f64)>,
    budget: &ByteBudget,
) -> ProviderObservation<crate::store::recall::semantic::Embeddings> {
    use crate::store::recall::semantic::Embeddings;
    use std::mem::size_of;

    let mut observed = ProviderObservation {
        value: Err(CallFailure::Invalid),
        provider_request_id: http.trace_id.clone(),
        macrofold_run: None,
        model: None,
        usage: None,
        charged_microusd: None,
        completion_uncertain: true,
        proof: Default::default(),
        unsupported_deployment: false,
    };
    let Ok(parsed) = FundedJson::read_bytes(&body.bytes, budget) else {
        return observed;
    };
    let value = &parsed.value;
    observed.model = value["model"]
        .as_str()
        .filter(|model| {
            model.len() <= 128
                && model
                    .bytes()
                    .all(|byte| byte.is_ascii_alphanumeric() || b"-._/:".contains(&byte))
        })
        .map(str::to_owned);
    let tokens = value["usage"]["prompt_tokens"].as_u64();
    if let Some(input_tokens) =
        tokens.filter(|tokens| *tokens <= openlegend_simulation::identity::MAX_SAFE_INTEGER)
    {
        observed.usage = Some(ModelUsage {
            input_tokens,
            output_tokens: 0,
            ..ModelUsage::default()
        });
        observed.charged_microusd = input_price
            .filter(|(priced, aliases, _)| {
                value["model"].as_str().is_none_or(|reported| {
                    reported == *priced || aliases.iter().any(|alias| alias == reported)
                })
            })
            .map(|(_, _, price)| (price * input_tokens as f64).ceil())
            .filter(|amount| *amount <= openlegend_simulation::identity::MAX_SAFE_INTEGER as f64)
            .map(|amount| amount as u64);
    }
    observed.completion_uncertain = observed.charged_microusd.is_none();
    observed.value = (|| {
        let rows = value["data"]
            .as_array()
            .filter(|rows| rows.len() == count)
            .ok_or(CallFailure::Invalid)?;
        let bytes = count
            .checked_mul(size_of::<Vec<f64>>() + dimensions * size_of::<f64>())
            .ok_or(CallFailure::Invalid)?;
        let custody = budget.reserve(bytes).map_err(|_| CallFailure::Invalid)?;
        let mut vectors = vec![Vec::new(); count];
        for row in rows {
            let index = row["index"]
                .as_u64()
                .and_then(|at| usize::try_from(at).ok())
                .filter(|at| *at < count)
                .ok_or(CallFailure::Invalid)?;
            if !vectors[index].is_empty() {
                return Err(CallFailure::Invalid);
            }
            let values = row["embedding"]
                .as_array()
                .filter(|values| values.len() == dimensions)
                .ok_or(CallFailure::Invalid)?;
            let mut vector = Vec::with_capacity(values.len());
            let mut nonzero = false;
            for value in values {
                let value = value
                    .as_f64()
                    .filter(|value| (*value as f32).is_finite())
                    .ok_or(CallFailure::Invalid)?;
                nonzero |= value as f32 != 0.;
                vector.push(value);
            }
            if !nonzero {
                return Err(CallFailure::Invalid);
            }
            vectors[index] = vector;
        }
        Ok(Embeddings {
            values: vectors,
            _custody: custody,
        })
    })();
    observed
}

impl FundedJson {
    fn read_bytes(bytes: &[u8], budget: &ByteBudget) -> Result<Self, CallFailure> {
        let text = std::str::from_utf8(bytes).map_err(|_| CallFailure::Invalid)?;
        Self::read(text, budget)
    }

    fn read(text: &str, budget: &ByteBudget) -> Result<Self, CallFailure> {
        let bound = json_tree_allocation_bound(text).ok_or(CallFailure::Invalid)?;
        let custody = budget.reserve(bound).map_err(|_| CallFailure::DecisionCapacity)?;
        Ok(Self {
            value: serde_json::from_str(text).map_err(|_| CallFailure::Invalid)?,
            _custody: custody,
        })
    }
}
