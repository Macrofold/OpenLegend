//! Record-only authored cognition through configured models and shared typed
//! rendering/decoding. The Lab owns immutable input, admission and dispatch.
use super::{
    Director,
    decide::{Model, Models, billing_name, generation_failure, generation_value},
    settings::DirectPrice,
};
use crate::{
    decision_dispatch::{CallFailure, ProviderObservation, decode_provider_bound},
    decision_render::{
        AuthoredContext, AuthoredLayout, BoundAttention, BoundSchema, OfferedAction, provider,
    },
    provider_transport::{
        FundedReply, HttpEvidence, PreparedProviderRequest, ProviderRoute,
        deployment::{OutputMode, OutputPolicy},
        macrofold::BillingBinding,
    },
    store::InferenceClass,
};
use openlegend_simulation::{
    encoding::sha256_hex,
    host::{ByteBudget, ByteReservation},
};
use serde::{Deserialize, Serialize};
use serde_json::{Value, json};
use std::sync::Arc;
use tokio::{sync::watch, time::Instant};

#[derive(Clone, Copy, Default, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub(crate) enum AuthoredRoute {
    Native,
    Level1,
    #[default]
    Level2,
    Level3,
    Level4,
    Auto,
}

#[derive(Clone, Copy, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub(crate) enum AuthoredStage {
    Route,
    Selection,
    Level2,
    Level3,
    Level4,
}
impl AuthoredStage {
    const ROUTABLE: [Self; 4] = [Self::Selection, Self::Level2, Self::Level3, Self::Level4];

    fn route_name(self) -> &'static str {
        match self {
            Self::Selection => "level1",
            _ => self.as_str(),
        }
    }

    pub(crate) fn as_str(self) -> &'static str {
        match self {
            Self::Route => "route",
            Self::Selection => "selection",
            Self::Level2 => "level2",
            Self::Level3 => "level3",
            Self::Level4 => "level4",
        }
    }
    pub(crate) fn level(self) -> Option<i32> {
        match self {
            Self::Route => None,
            Self::Selection => Some(1),
            Self::Level2 => Some(2),
            Self::Level3 => Some(3),
            Self::Level4 => Some(4),
        }
    }
    fn judgment(self) -> bool {
        matches!(self, Self::Route | Self::Selection)
    }
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub(crate) enum AuthoredEffort {
    Low,
    Medium,
    High,
}
impl AuthoredEffort {
    fn rank(value: Option<&str>) -> Option<usize> {
        [Self::Low, Self::Medium, Self::High]
            .into_iter()
            .position(|level| Some(level.as_str()) == value)
    }

    fn as_str(self) -> &'static str {
        match self {
            Self::Low => "low",
            Self::Medium => "medium",
            Self::High => "high",
        }
    }
}
#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum AuthoredFormat {
    JsonSchema,
    JsonObject,
    PromptedJson,
}
impl AuthoredFormat {
    fn mode(self) -> OutputMode {
        match self {
            Self::JsonSchema => OutputMode::JsonSchema,
            Self::JsonObject => OutputMode::JsonObject,
            Self::PromptedJson => OutputMode::PromptedJson,
        }
    }
    fn policy(self) -> OutputPolicy {
        match self {
            Self::JsonSchema => OutputPolicy::JsonSchema,
            Self::JsonObject => OutputPolicy::JsonObject,
            Self::PromptedJson => OutputPolicy::PromptedJson,
        }
    }
}
#[derive(Clone, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AuthoredModelConfig {
    pub(crate) model: Option<String>,
    pub(crate) output_tokens: Option<usize>,
    pub(crate) effort: Option<AuthoredEffort>,
    pub(crate) format: Option<AuthoredFormat>,
}

impl AuthoredModelConfig {
    fn is_explicit(&self) -> bool {
        self.model.is_some()
            || self.output_tokens.is_some()
            || self.effort.is_some()
            || self.format.is_some()
    }
}

#[derive(Clone, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AuthoredPromptConfig {
    #[serde(default)]
    pub(crate) layout: AuthoredLayout,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub(crate) instructions_variant: Option<String>,
}
#[derive(Clone, Default, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AuthoredDecisionConfig {
    #[serde(default)]
    pub(crate) route: AuthoredRoute,
    #[serde(default)]
    pub(crate) router: AuthoredModelConfig,
    #[serde(default)]
    pub(crate) selector: AuthoredModelConfig,
    #[serde(default)]
    pub(crate) level2: AuthoredModelConfig,
    #[serde(default)]
    pub(crate) level3: AuthoredModelConfig,
    #[serde(default)]
    pub(crate) level4: AuthoredModelConfig,
    #[serde(default)]
    pub(crate) prompt: AuthoredPromptConfig,
}
impl AuthoredDecisionConfig {
    fn model(&self, stage: AuthoredStage) -> &AuthoredModelConfig {
        match stage {
            AuthoredStage::Route => &self.router,
            AuthoredStage::Selection => &self.selector,
            AuthoredStage::Level2 => &self.level2,
            AuthoredStage::Level3 => &self.level3,
            AuthoredStage::Level4 => &self.level4,
        }
    }
}

pub(crate) struct PreparedAuthoredStage {
    pub(crate) request: PreparedProviderRequest,
    pub(crate) requested_model: String,
    pub(crate) context_digest: String,
    pub(crate) amount: u64,
    pub(crate) ceiling: u64,
    pub(crate) macrofold_billing_mode: Option<&'static str>,
    pub(crate) settings: Value,
    pub(crate) decoder: AuthoredStageDecoder,
    pub(crate) provider: InferenceClass,
    pub(crate) level: Option<i32>,
    pub(crate) stage: &'static str,
}
#[derive(Serialize)]
#[serde(tag = "kind", rename_all = "lowercase")]
pub(crate) enum AuthoredStageOutput {
    Route {
        route: AuthoredRoute,
    },
    Selection {
        outcome: &'static str,
        #[serde(rename = "actionId")]
        action_id: Option<String>,
        scores: Vec<AuthoredScore>,
        #[serde(skip)]
        _custody: ByteReservation,
    },
    Generation {
        response: provider::GenerationOutput,
    },
}
#[derive(Serialize)]
pub(crate) struct AuthoredScore {
    id: String,
    score: f64,
}

enum Decode {
    Route(Arc<BoundAttention>),
    Selection {
        attention: Arc<BoundAttention>,
        order: Vec<String>,
        noop: String,
        threshold: f64,
    },
    Generation {
        schema: Arc<BoundSchema>,
        shared: bool,
    },
}
pub(crate) struct AuthoredStageDecoder {
    billing: Option<BillingBinding>,
    decode: Decode,
    budget: ByteBudget,
    direct_price: Option<Arc<DirectPrice>>,
}
impl AuthoredStageDecoder {
    pub(crate) fn into_callback(
        self,
    ) -> impl FnOnce(FundedReply, &HttpEvidence) -> ProviderObservation<AuthoredStageOutput>
    + Send
    + 'static {
        let judgment = !matches!(&self.decode, Decode::Generation { .. });
        let budget = self.budget.clone();
        let output = move |value: &Value| match self.decode {
            Decode::Generation { schema, shared } => Ok(AuthoredStageOutput::Generation {
                response: generation_value(value, self.billing, shared, &schema, &self.budget)?,
            }),
            Decode::Route(attention) => {
                let answer =
                    provider::decode_judgment(value, &attention.questions, &self.budget)
                        .map_err(generation_failure)?;
                let route = match answer.choice("route") {
                    Some("native") => AuthoredRoute::Native,
                    Some("level1") => AuthoredRoute::Level1,
                    Some("level2") => AuthoredRoute::Level2,
                    Some("level3") => AuthoredRoute::Level3,
                    Some("level4") => AuthoredRoute::Level4,
                    _ => return Err(CallFailure::Invalid),
                };
                Ok(AuthoredStageOutput::Route { route })
            }
            Decode::Selection {
                attention,
                order,
                noop,
                threshold,
            } => {
                let answer =
                    provider::decode_judgment(value, &attention.questions, &self.budget)
                        .map_err(generation_failure)?;
                let bytes = order.iter().fold(256usize, |total, id| {
                    total.saturating_add(id.len().saturating_mul(2) + 128)
                });
                let custody = self
                    .budget
                    .reserve(bytes)
                    .map_err(|_| CallFailure::DecisionCapacity)?;
                let mut selected: Option<(String, f64)> = None;
                let mut scores = Vec::with_capacity(order.len());
                for id in order {
                    let score = answer.predicate(&id).ok_or(CallFailure::Invalid)?;
                    // Retain authored order on equal scores, and preserve a
                    // deliberate no-op separately from no eligible result.
                    if score >= threshold
                        && selected.as_ref().is_none_or(|(_, prior)| score > *prior)
                    {
                        selected = Some((id.clone(), score));
                    }
                    scores.push(AuthoredScore { id, score });
                }
                let (outcome, action_id) = match selected {
                    Some((id, _)) if id == noop => ("no-new-operation", None),
                    Some((id, _)) => ("selected", Some(id)),
                    None => ("abstained", None),
                };
                Ok(AuthoredStageOutput::Selection {
                    outcome,
                    action_id,
                    scores,
                    _custody: custody,
                })
            }
        };
        move |body, http| {
            let Some(price) = self.direct_price else {
                return decode_provider_bound(self.billing, judgment, budget, output)(body, http);
            };

            // Price the exact terminal response independently of proposal use.
            // The common decoder still owns bounded parsing and capture.
            let mut terminal = None;
            let mut charge = None;
            let mut observation = decode_provider_bound(self.billing, judgment, budget, |value| {
                let status = value["status"].as_str();
                terminal = Some(matches!(
                    status,
                    Some("completed" | "failed" | "incomplete" | "cancelled")
                ));
                let model_matches = price.matches_reported_model(value);
                if terminal == Some(true) && model_matches {
                    charge = price.prices.amount(&value["usage"]);
                }
                match status {
                    Some("completed") if model_matches => output(value),
                    Some("completed") => Err(CallFailure::Deployment("authored-provider-model-mismatch")),
                    Some("incomplete")
                        if value["incomplete_details"]["reason"] == "max_output_tokens" =>
                    {
                        Err(CallFailure::ProviderOutputLimit)
                    }
                    _ => Err(CallFailure::Invalid),
                }
            })(body, http);
            if let Some(known_terminal) = terminal {
                observation.completion_uncertain = !known_terminal;
                observation.charged_microusd = if known_terminal { charge } else { None };
            }
            observation
        }
    }
}

fn selected_model(
    models: &Models,
    config: &AuthoredDecisionConfig,
    stage: AuthoredStage,
) -> Result<Model, CallFailure> {
    let selection = config.model(stage);
    let source = if stage.judgment() {
        selection
            .model
            .as_deref()
            .is_none_or(|name| name == models.judgment.requested)
            .then_some(&models.judgment)
    } else if let Some(name) = &selection.model {
        let level = stage.level().ok_or(CallFailure::Invalid)?;
        let alternate = if level == 2 { 3 } else { 2 };
        models
            .responses(level)
            .chain(models.responses(alternate))
            .find(|model| &model.requested == name)
    } else {
        models
            .responses(stage.level().ok_or(CallFailure::Invalid)?)
            .next()
    }
    .ok_or(CallFailure::Admission)?;
    if stage.judgment()
        && models.ceiling_micro_usd > 0
        && source.destination.is_inspection_only()
    {
        return Err(CallFailure::Deployment("authored-judgment-unavailable"));
    }
    let mut model = source.clone();
    if let Some(limit) = selection.output_tokens {
        if stage.judgment() && model.macrofold.is_none() && model.deployment.is_none() {
            return Err(CallFailure::Deployment(
                "authored-judgment-output-limit-unavailable",
            ));
        }
        let maximum = if stage.judgment() || model.deployment.is_some() {
            model.output_tokens
        } else {
            super::LAB_GENERATION_TOKENS
        };
        if limit == 0 || limit > maximum {
            return Err(CallFailure::Invalid);
        }
        model.output_tokens = limit;
    }
    // Judgment endpoints have no reasoning/format control. Never accept an
    // experimental variable that their request encoder would silently ignore.
    if stage.judgment() && (selection.effort.is_some() || selection.format.is_some()) {
        return Err(CallFailure::Deployment(
            "authored-judgment-control-unavailable",
        ));
    }
    if let Some(effort) = selection.effort {
        if model.deployment.is_some() || model.effort.is_none() {
            return Err(CallFailure::Deployment("authored-effort-unavailable"));
        }
        model.effort = Some(effort.as_str());
    } else if stage == AuthoredStage::Level4 && selection.model.is_none() {
        // Initial L4 is an isolated higher-effort candidate, not a claim of
        // higher quality. Unforwarded effort cannot manufacture a new tier.
        if model.deployment.is_some() || model.effort.is_none() {
            return Err(CallFailure::Deployment("authored-level4-unavailable"));
        }
        model.effort = Some("high");
    }
    if let Some(format) = selection.format {
        if let Some(deployment) = &mut model.deployment {
            deployment.output = Some(format.policy());
        } else if let Some(catalog) = &mut model.macrofold {
            catalog.output_mode = format.mode();
        } else if !matches!(format, AuthoredFormat::JsonSchema) {
            return Err(CallFailure::Deployment("authored-format-unavailable"));
        }
    }
    if stage == AuthoredStage::Level4 {
        let lower = selected_model(models, config, AuthoredStage::Level3)?;
        let higher_effort = AuthoredEffort::rank(model.effort)
            .zip(AuthoredEffort::rank(lower.effort))
            .is_some_and(|(higher, lower)| higher > lower);
        if model.requested == lower.requested && !higher_effort {
            return Err(CallFailure::Deployment("authored-level4-not-distinct"));
        }
    }
    Ok(model)
}

/// Resolve the automatic menu using installed local settings only. Refuse an
/// invalid explicit comparison before the router can consume an attempt.
fn authored_route_names(
    models: &Models,
    config: &AuthoredDecisionConfig,
) -> Result<Vec<&'static str>, CallFailure> {
    let mut names = vec!["native"];
    for stage in AuthoredStage::ROUTABLE {
        match selected_model(models, config, stage) {
            Ok(_) => names.push(stage.route_name()),
            Err(error) if config.model(stage).is_explicit() => return Err(error),
            Err(_) => {}
        }
    }
    Ok(names)
}

impl Director {
    pub(crate) fn validate_authored_context(
        &self,
        context: &AuthoredContext,
    ) -> Result<(), CallFailure> {
        context.validate(&self.game.cognition).map_err(generation_failure)
    }

    /// Prepare one bounded stage from the complete frozen personal view. This
    /// does no world read, discovery, provider inference or effect admission.
    /// A configured deployment may refresh its bounded capability description
    /// through the shared owner, under this same deadline and cancellation.
    /// The caller owns capture and funded dispatch; no retries are introduced.
    pub(crate) async fn prepare_authored_stage(
        &self,
        context: &AuthoredContext,
        config: &AuthoredDecisionConfig,
        stage: AuthoredStage,
        attempt_id: &str,
        deadline: Instant,
        stopped: &watch::Receiver<bool>,
    ) -> Result<PreparedAuthoredStage, CallFailure> {
        if deadline <= Instant::now() || *stopped.borrow() {
            return Err(CallFailure::Cancelled);
        }
        let configured = self.authored_models().ok_or(CallFailure::Admission)?;
        let models = &configured.routes;
        let model = selected_model(models, config, stage)?;
        let direct_price = if model.destination.route() == ProviderRoute::OpenAi {
            let rate = configured.authored_direct_prices.get(&model.requested);
            if models.ceiling_micro_usd > 0 && rate.is_none() {
                return Err(CallFailure::Deployment("authored-direct-price-unavailable"));
            }
            rate.cloned()
        } else {
            None
        };
        let routes = (stage == AuthoredStage::Route)
            .then(|| authored_route_names(models, config))
            .transpose()?;
        let policy = &self.game.cognition;
        let instruction_variant = config.prompt.instructions_variant.as_deref();
        let instructions = policy
            .authored_instructions(instruction_variant)
            .ok_or(CallFailure::Deployment("authored-instructions-unavailable"))?;
        let stage_instructions = if stage.judgment() {
            policy
                .authored_instructions(None)
                .ok_or(CallFailure::Invalid)?
        } else {
            instructions
        };
        let budget = self.game.host.budget();
        let schema = if stage.judgment() {
            None
        } else {
            Some(Arc::new(
                policy
                    .authored_schema(context, budget)
                    .map_err(generation_failure)?,
            ))
        };
        let prompt = policy
            .authored_prompt(
                context,
                schema.as_deref(),
                config.prompt.layout,
                stage_instructions,
                stage != AuthoredStage::Selection,
                budget,
            )
            .map_err(generation_failure)?;
        let mut settings = json!({
            "stage": stage, "model": model.requested, "outputTokens": model.output_tokens,
            "requestedReasoningEffort": model.effort, "effectiveReasoningEffort": null,
            "effortEvidence": "not-reported", "prompt": { "layout": config.prompt.layout },
            "requestedFormat": config.model(stage).format,
            "instructionsVersion": policy.instructions_version,
        });
        if !stage.judgment() {
            if let Some(id) = instruction_variant {
                settings["prompt"]["instructionsVariant"] = id.into();
            }
        }
        let (request, decode, digest) = if stage.judgment() {
            let (attention, order, noop) = if let Some(routes) = routes {
                (
                    policy
                        .authored_route(prompt.as_str(), &routes, budget)
                        .map_err(generation_failure)?,
                    Vec::new(),
                    String::new(),
                )
            } else {
                let mut noop = "no_new_operation".to_owned();
                while context.offers.iter().any(|offer| offer.id == noop) {
                    noop.push('_');
                }
                let mut actions = context
                    .offers
                    .iter()
                    .map(|offer| OfferedAction {
                        id: &offer.id,
                        description: &offer.description,
                    })
                    .collect::<Vec<_>>();
                actions.push(OfferedAction { id: &noop, description: "Add no physical request; preserve the supplied situation without claiming progress or an outcome." });
                let _fields_custody = budget
                    .reserve(prompt.as_str().len().saturating_add(256))
                    .map_err(|_| CallFailure::DecisionCapacity)?;
                let fields = json!({"personalContext": prompt.as_str()});
                let attention = policy
                    .action_attention(&fields, &actions, true, None, budget)
                    .map_err(generation_failure)?;
                if attention.questions.as_object().is_none_or(|questions| {
                    questions.len() != actions.len()
                        || actions
                            .iter()
                            .any(|action| !questions.contains_key(action.id))
                }) {
                    return Err(CallFailure::ContextLimit);
                }
                let order = actions.iter().map(|action| action.id.to_owned()).collect();
                settings["noOperationId"] = noop.clone().into();
                settings["choiceThreshold"] = policy.choice_threshold.into();
                (attention, order, noop)
            };
            let attention = Arc::new(attention);
            let prepared = model
                .prepare_judgment_request(
                    &self.dispatch,
                    budget,
                    stopped,
                    deadline,
                    attempt_id,
                    provider::Judgment {
                        state: provider::JudgmentState::Structured(&attention.state),
                        questions: &attention.questions,
                    },
                )
                .await?;
            settings["preparedOutputTokens"] = prepared.output_tokens.into();
            let request = prepared.request;
            let digest = openlegend_simulation::encoding::hex_bytes(&request.digest);
            let decode = if stage == AuthoredStage::Route {
                Decode::Route(attention)
            } else {
                Decode::Selection {
                    attention,
                    order,
                    noop,
                    threshold: policy.choice_threshold,
                }
            };
            (request, decode, digest)
        } else {
            let schema = schema.ok_or(CallFailure::Invalid)?;
            let capabilities = if let Some(target) = &model.deployment {
                let operation = model.preparation(&self.dispatch, budget, stopped, deadline);
                Some(
                    target
                        .owner
                        .generation(
                            &operation,
                            target.output.ok_or(CallFailure::Invalid)?,
                            schema.value(),
                            model.output_tokens,
                        )
                        .await?,
                )
            } else {
                None
            };
            let output_tokens = capabilities.map_or(model.output_tokens, |mode| mode.output_tokens);
            settings["preparedOutputTokens"] = output_tokens.into();
            settings["preparedFormat"] = match capabilities
                .map(|mode| mode.mode)
                .or_else(|| model.macrofold.as_ref().map(|catalog| catalog.output_mode))
            {
                Some(mode) => serde_json::to_value(mode).map_err(|_| CallFailure::Invalid)?,
                None => Value::String("json_schema".into()),
            };
            let generation = provider::Generation {
                schema_name: "npc_response",
                schema: schema.value(),
                instructions: stage_instructions,
                prompt: prompt.as_str(),
                effort: model.effort,
                max_output_tokens: output_tokens,
                stream: false,
            };
            let allowance = model.amount_micro_usd.to_string();
            let request =
                if let Some((target, capabilities)) = model.deployment.as_ref().zip(capabilities) {
                    provider::deployment_generation_request(
                        &model.destination,
                        &target.owner,
                        &allowance,
                        deadline,
                        capabilities.mode,
                        generation,
                        attempt_id,
                        budget,
                    )?
                } else {
                    provider::generation_request(
                        &model.destination,
                        &model.requested,
                        model.route(&allowance, deadline),
                        generation,
                        attempt_id,
                        budget,
                    )?
                };
            let digest = sha256_hex(prompt.as_str().as_bytes());
            (
                request,
                Decode::Generation {
                    schema,
                    shared: model.destination.route() == ProviderRoute::WorkerGenerate,
                },
                digest,
            )
        };
        let amount = match &direct_price {
            Some(rate) => rate
                .prices
                .reserve(500_000, model.output_tokens)
                .ok_or(CallFailure::Admission)?
                .max(model.amount_micro_usd),
            None => model.amount_micro_usd,
        };
        Ok(PreparedAuthoredStage {
            request,
            requested_model: model.requested.clone(),
            context_digest: digest,
            amount,
            ceiling: models.ceiling_micro_usd,
            macrofold_billing_mode: model.billing().map(|binding| billing_name(binding.mode)),
            settings,
            decoder: AuthoredStageDecoder {
                billing: model.billing(),
                decode,
                budget: budget.clone(),
                direct_price,
            },
            provider: if stage.judgment() {
                InferenceClass::Jev
            } else {
                InferenceClass::OpenAi
            },
            level: stage.level(),
            stage: stage.as_str(),
        })
    }
}
