//! Trusted operator settings select provider credentials and spending routes.
//! The authored world provides decision wording and allowed effects separately.

mod generation;
use generation::{Catalog, Generation, Purpose};
pub(super) use generation::DirectCatalogue;

use super::decide::{
    ConfiguredDeployment, Model, Models,
    escalation::{ConfiguredEscalation, DecisionFunds},
};
use crate::decision_render::{DecisionPolicy, provider::MacrofoldCatalog};
use crate::narrator::NarratorModel;
use crate::provider_transport::{
    ProviderDestination, ProviderRoute,
    deployment::{Deployment, DeploymentSelection, ModelBinding, OutputMode, OutputPolicy, present_uuid},
    macrofold::BillingMode,
    openai::{DirectPrices, Prices},
};
use openlegend_simulation::values::deserialize_present_safe_integer;
use serde::Deserialize;
use std::{collections::{BTreeMap, BTreeSet}, sync::Arc, time::Duration};
use uuid::Uuid;

type Error = Box<dyn std::error::Error + Send + Sync>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct ModelTargets {
    #[serde(deserialize_with = "deserialize_present_safe_integer")]
    schema_version: Option<u64>,
    #[serde(default, deserialize_with = "present_uuid")]
    workspace_id: Option<Uuid>,
    #[serde(default)]
    purposes: Purposes,
    #[serde(default)]
    catalog_structured_output: BTreeMap<String, OutputMode>,
}

#[derive(Default, Deserialize)]
#[serde(deny_unknown_fields)]
struct Purposes {
    #[serde(default, deserialize_with = "supplied")]
    judgment: Option<JudgmentTarget>,
    #[serde(default, deserialize_with = "supplied")]
    npc_response_fast: Option<GenerationTarget>,
    #[serde(default, deserialize_with = "supplied")]
    npc_response_complex: Option<GenerationTarget>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct JudgmentTarget {
    model_binding: ModelBinding,
    #[serde(default, deserialize_with = "output_limit")]
    max_output_tokens: Option<usize>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct GenerationTarget {
    model_binding: ModelBinding,
    #[serde(default, deserialize_with = "output_limit")]
    max_output_tokens: Option<usize>,
    #[serde(default)]
    structured_output: OutputPolicy,
}

fn supplied<'de, D: serde::Deserializer<'de>, T: Deserialize<'de>>(
    de: D,
) -> Result<Option<T>, D::Error> {
    T::deserialize(de).map(Some)
}

fn output_limit<'de, D: serde::Deserializer<'de>>(de: D) -> Result<Option<usize>, D::Error> {
    let value = deserialize_present_safe_integer(de)?
        .and_then(|value| usize::try_from(value).ok())
        .filter(|value| *value > 0)
        .ok_or_else(|| serde::de::Error::custom("max_output_tokens must be a positive safe integer"))?;
    Ok(Some(value))
}

impl ModelTargets {
    fn from_env() -> Result<Option<Self>, Error> {
        // Explicitly supplied empty JSON is an invalid configuration too.
        let raw = match std::env::var("OPENLEGEND_MODEL_TARGETS_JSON") {
            Ok(raw) => raw,
            Err(std::env::VarError::NotPresent) => return Ok(None),
            Err(error) => return Err(error.into()),
        };
        let settings: Self = serde_json::from_str(&raw).map_err(|error| {
            // A malformed operator value cannot appear in a startup log.
            format!(
                "Invalid OPENLEGEND_MODEL_TARGETS_JSON at line {}, column {}",
                error.line(),
                error.column()
            )
        })?;
        let purposes = &settings.purposes;
        let has_deployments = purposes.judgment.is_some()
            || purposes.npc_response_fast.is_some()
            || purposes.npc_response_complex.is_some();
        if settings.schema_version != Some(1)
            || (!has_deployments && settings.catalog_structured_output.is_empty())
        {
            return Err("OPENLEGEND_MODEL_TARGETS_JSON requires schema_version 1 and a deployment purpose or catalog format".into());
        }
        if has_deployments && settings.workspace_id.is_none() {
            return Err("OPENLEGEND_MODEL_TARGETS_JSON deployment purposes require workspace_id".into());
        }
        if settings.catalog_structured_output.keys().any(|model| {
            model.len() > 128 || !model.contains('/') || !model.bytes().all(|part| {
                part.is_ascii_alphanumeric() || b"_./:-".contains(&part)
            })
        }) {
            return Err("Catalog output format requires exact namespaced Macrofold model IDs".into());
        }
        Ok(Some(settings))
    }

    fn bind_deployments(
        &self,
        destination: &ProviderDestination,
        ceiling: u64,
    ) -> (Option<Model>, Option<Model>, Option<Model>) {
        let Some(workspace_id) = self.workspace_id else {
            return (None, None, None);
        };
        let mut deployments = Vec::<Arc<Deployment>>::new();
        let mut bind = |model_binding, output, output_limit, output_tokens| {
            let owner = match deployments
                .iter()
                .find(|entry| entry.selection.model_binding == model_binding)
            {
                Some(entry) => entry.clone(),
                None => {
                    let entry = Deployment::new(DeploymentSelection {
                        workspace_id,
                        model_binding,
                    });
                    deployments.push(entry.clone());
                    entry
                }
            };
            let mut model = Model {
                destination: destination.clone(),
                requested: String::new(),
                direct_prices: None,
                macrofold: None,
                deployment: None,
                // Request fees for operator-selected deployments are zero.
                // The backing service owns its separate hosting budget.
                amount_micro_usd: 0,
                output_tokens,
                effort: None,
            };
            model.use_deployment(ConfiguredDeployment { owner, output }, output_limit);
            (model.amount_micro_usd <= ceiling).then_some(model)
        };
        let judgment = self.purposes.judgment.as_ref().and_then(|target| {
            bind(target.model_binding, None, target.max_output_tokens, 16_384)
        });
        let mut response = |target: Option<&GenerationTarget>, tokens| {
            let target = target?;
            bind(
                target.model_binding,
                Some(target.structured_output),
                target.max_output_tokens,
                tokens,
            )
        };
        (
            judgment,
            response(self.purposes.npc_response_fast.as_ref(), 1024),
            response(self.purposes.npc_response_complex.as_ref(), 4096),
        )
    }

    fn operating_settings(
        &self,
        values: &mut std::collections::BTreeMap<String, serde_json::Value>,
    ) {
        use serde_json::json;
        fn caption(
            binding: ModelBinding,
            output: Option<usize>,
            policy: Option<OutputPolicy>,
        ) -> String {
            let revision = binding.deployment_revision_id.map_or_else(
                || "current serving revision".to_owned(),
                |revision| format!("revision {revision}"),
            );
            let allowance = output.map_or_else(
                || "current output allowance".to_owned(),
                |output| format!("at most {output} output tokens"),
            );
            let mode = policy.map_or("native decisions", OutputPolicy::caption);
            format!(
                "Deployment {}; {revision}; {allowance}; {mode}",
                binding.deployment_id
            )
        }
        for (name, projection) in [
            (
                "macrofoldJudgmentDeployment",
                self.purposes
                    .judgment
                    .as_ref()
                    .map(|target| caption(target.model_binding, target.max_output_tokens, None)),
            ),
            (
                "macrofoldFastDeployment",
                self.purposes.npc_response_fast.as_ref().map(|target| {
                    caption(
                        target.model_binding,
                        target.max_output_tokens,
                        Some(target.structured_output),
                    )
                }),
            ),
            (
                "macrofoldComplexDeployment",
                self.purposes.npc_response_complex.as_ref().map(|target| {
                    caption(
                        target.model_binding,
                        target.max_output_tokens,
                        Some(target.structured_output),
                    )
                }),
            ),
        ] {
            values.insert(
                name.to_owned(),
                json!(
                    projection
                        .as_deref()
                        .unwrap_or("Use existing provider settings")
                ),
            );
        }
        if let Some(workspace_id) = self.workspace_id {
            values.insert("macrofoldDeploymentWorkspace".to_owned(), json!(workspace_id));
        }
        if !self.catalog_structured_output.is_empty() {
            values.insert("macrofoldCatalogStructuredOutput".to_owned(), json!(self.catalog_structured_output));
        }
    }
}

fn catalog_output_mode(
    targets: Option<&ModelTargets>,
    model: &str,
    default: OutputMode,
) -> OutputMode {
    targets
        .and_then(|targets| targets.catalog_structured_output.get(model).copied())
        .unwrap_or(default)
}

pub(super) struct ConfiguredModels {
    pub(super) routes: Models,
    interactive: u64,
    non_reply: u64,
    jev_only: bool,
}

#[derive(Default)]
pub(super) struct Services {
    pub(super) embedding: Option<super::semantic_index::EmbeddingModel>,
    pub(super) summary: Option<SummaryModel>,
    pub(super) expression: Option<SummaryModel>,
    pub(super) narrator: Option<NarratorModel>,
    pub(super) reflection: Option<ReflectionModel>,
    pub(super) unavailable: BTreeMap<&'static str, String>,
    targets: Option<ModelTargets>,
}

impl super::Director {
    /// Only the currently configured credential for the original route can observe an old Run.
    pub(crate) fn usage_transport(
        &self,
        deployment: bool,
    ) -> Option<(&ProviderDestination, &crate::network::NetworkOwner)> {
        let selected = if deployment {
            &self.deployment_observer
        } else {
            &self.catalog_observer
        };
        Some((selected.as_ref()?, self.dispatch.network()))
    }
}

pub(super) struct Configuration {
    pub(super) capacity: usize,
    pub(super) models: Option<ConfiguredModels>,
    pub(super) services: Services,
    pub(super) catalog_observer: Option<ProviderDestination>,
    pub(super) deployment_observer: Option<ProviderDestination>,
}

fn embedding_model(
    ceiling: u64,
    interactive: u64,
    catalogue: &DirectCatalogue,
) -> Result<Option<super::semantic_index::EmbeddingModel>, Error> {
    let Some(key) = optional("OPENAI_EMBEDDING_API_KEY")?.or(optional("OPENAI_API_KEY")?) else {
        return Ok(None);
    };
    let endpoint = optional("OPENAI_EMBEDDING_ENDPOINT")?;
    let model = setting("EMBEDDING_MODEL", "text-embedding-3-small")?;
    let dimensions = number("EMBEDDING_DIMENSIONS", 512.0, 64.0, 3072.0)?;
    if dimensions.fract() != 0. || model.is_empty() || model.len() > 128 {
        return Err("Invalid personal-memory embedding model configuration".into());
    }
    let amount = embedding_allowance()?;
    let rate = catalogue.prices(&model);
    let (input_usd_per_million, reported_aliases) = rate.map_or_else(
        || (
            (model == "text-embedding-3-small").then_some(0.02),
            Vec::<String>::new().into(),
        ),
        |rate| (Some(rate.prices.input_usd_per_million), rate.reported_aliases.clone().into()),
    );
    Ok(Some(super::semantic_index::EmbeddingModel {
        destination: ProviderDestination::new(ProviderRoute::Embedding, endpoint.as_deref(), &key)?,
        input_usd_per_million,
        reported_aliases,
        model,
        dimensions: dimensions as usize,
        amount,
        ceiling,
        background_ceiling: ceiling.saturating_sub(interactive),
        timeout: ai_timeout()?,
    }))
}

fn ai_timeout() -> Result<Duration, Error> {
    Ok(Duration::from_secs_f64(number(
        "AI_TIMEOUT_SECONDS",
        35.0,
        5.0,
        120.0,
    )?))
}

impl ConfiguredModels {
    pub(super) fn background_ceiling(&self) -> u64 {
        self.routes.background_ceiling
    }

    pub(super) fn non_reply_allowance(&self) -> Option<(u64, u64)> {
        self.interactive_allowance().or_else(|| {
            (!self.jev_only && self.non_reply > 0 && self.non_reply <= self.routes.ceiling_micro_usd)
                .then_some((self.non_reply, self.routes.ceiling_micro_usd))
        })
    }

    pub(super) fn interactive_allowance(&self) -> Option<(u64, u64)> {
        (!self.jev_only && self.interactive > 0 && self.interactive <= self.routes.ceiling_micro_usd)
            .then_some((self.interactive, self.routes.ceiling_micro_usd))
    }
}

fn embedding_allowance() -> Result<u64, Error> {
    micro_usd(number("EMBEDDING_CALL_RESERVE_USD", 0.01, 0.000001, 1.0)?)
}

fn interactive_allowance(judgment: u64, generation: u64) -> Result<u64, Error> {
    Ok(3 * judgment + 2 * generation + embedding_allowance()?)
}

fn generation_floor(minimum: f64) -> Result<u64, Error> {
    micro_usd(number("LLM_CALL_RESERVE_USD", 0.08, 0.000001, 10.0)?.max(minimum))
}

fn configured_default_prices(model: &str) -> Result<Option<Prices>, Error> {
    let names = [
        "LLM_INPUT_USD_PER_MILLION",
        "LLM_OUTPUT_USD_PER_MILLION",
        "LLM_CACHED_INPUT_USD_PER_MILLION",
        "LLM_CACHE_WRITE_USD_PER_MILLION",
    ];
    if model != "gpt-5.6-luna" && names.iter().any(|name| std::env::var_os(name).is_none_or(|value| value.is_empty())) {
        return Ok(None);
    }
    Ok(Some(Prices {
        input_usd_per_million: number(names[0], 0.2, 0.0, 1000.0)?,
        output_usd_per_million: number(names[1], 1.2, 0.0, 1000.0)?,
        cached_input_usd_per_million: Some(number(names[2], 0.02, 0.0, 1000.0)?),
        cache_write_input_usd_per_million: Some(number(names[3], 0.25, 0.0, 1000.0)?),
    }))
}

fn optional(name: &str) -> Result<Option<String>, std::env::VarError> {
    match std::env::var(name) {
        Ok(value) => Ok((!value.is_empty()).then_some(value)),
        Err(std::env::VarError::NotPresent) => Ok(None),
        Err(other) => Err(other),
    }
}

fn setting(name: &str, default: &str) -> Result<String, std::env::VarError> {
    Ok(optional(name)?.unwrap_or_else(|| default.to_owned()))
}

fn number(name: &str, default: f64, minimum: f64, maximum: f64) -> Result<f64, Error> {
    let value = optional(name)?
        .map(|value| value.parse::<f64>())
        .transpose()?
        .unwrap_or(default);
    if (minimum..=maximum).contains(&value) {
        Ok(value)
    } else {
        Err(format!("{name} is outside its configured range").into())
    }
}

fn micro_usd(value: f64) -> Result<u64, Error> {
    let amount = (value * 1_000_000.0).ceil();
    (0.0..=(openlegend_simulation::identity::MAX_SAFE_INTEGER as f64))
        .contains(&amount)
        .then_some(amount as u64)
        .ok_or_else(|| "Spending allowance cannot be represented".into())
}

/// A supervisor grant selects every callable model for its isolated Lab. Do not
/// read provider credentials or prepare auxiliary models outside the granted job.
pub(super) fn worker_models(
    grant: &Arc<crate::provider_transport::worker::Grant>,
    budget: f64,
) -> Result<(usize, Option<ConfiguredModels>), Error> {
    let maximum = setting("OPEN_LEGEND_NPC_AI_CONCURRENCY", "1000")?.parse::<usize>()?;
    if maximum == 0 || maximum > tokio::sync::Semaphore::MAX_PERMITS {
        return Err("Invalid worker Lab concurrency".into());
    }
    let model =
        |lane: &crate::provider_transport::worker::Lane, amount: u64| -> Result<Model, Error> {
            Ok(Model {
                destination: grant.destination(lane)?,
                requested: lane.model.clone(),
                macrofold: None,
                direct_prices: None,
                deployment: None,
                amount_micro_usd: amount,
                output_tokens: super::LAB_GENERATION_TOKENS,
                effort: None,
            })
        };
    let mut judges = grant.lanes.iter().filter(|lane| lane.kind == "judge");
    let judge = judges
        .next()
        .ok_or("The Lab worker grant requires a judgment lane")?;
    if judges.next().is_some() {
        return Err("Select one judgment lane per Lab episode".into());
    }
    let judgment_amount = judgment_allowance(false)?;
    let generation_amount = micro_usd(number("LLM_CALL_RESERVE_USD", 0.25, 0.000001, 10.)?)?;
    let mut generation = grant.lanes.iter().filter(|lane| lane.kind == "generate");
    let fast = generation
        .next()
        .map(|l| model(l, generation_amount))
        .transpose()?;
    let complex = generation
        .next()
        .map(|l| model(l, generation_amount))
        .transpose()?
        .or_else(|| fast.clone());
    if generation.next().is_some() {
        return Err("A Lab episode selects at most fast and complex generation lanes".into());
    }
    let jev_only = fast.is_none();
    Ok((
        maximum,
        Some(ConfiguredModels {
            non_reply: 0,
            interactive: if jev_only { 0 } else { interactive_allowance(judgment_amount, generation_amount)? },
            jev_only,
            routes: Models {
                judgment: model(judge, judgment_amount)?,
                fast,
                complex,
                fast_deployment: None,
                complex_deployment: None,
                ceiling_micro_usd: micro_usd(budget)?,
                background_ceiling: micro_usd(budget)?,
                embedding: None,
                escalation: None,
            },
        }),
    ))
}

pub(super) struct SummaryModel {
    pub model: Model,
    pub ceiling: u64,
    pub timeout: Duration,
}

pub(super) struct ReflectionModel {
    pub(super) destination: ProviderDestination,
    pub(super) model: String,
    pub(super) worker: String,
    pub(super) harness: String,
    pub(super) billing: BillingMode,
    pub(super) connection: Option<String>,
    pub(super) memory_mib: Option<u64>,
    pub(super) amount: u64,
    pub(super) ceiling: u64,
    pub(super) timeout: Duration,
}

fn judgment_allowance(macrofold: bool) -> Result<u64, Error> {
    let price = number("JEV_INPUT_USD_PER_MILLION", 0.042, 0.0, 1000.0)?;
    let minimum = number("JEV_CALL_RESERVE_USD", 0.005, 0.000001, 1.0)?;
    micro_usd(minimum.max((500_000.0 + if macrofold { 1024.0 } else { 0.0 }) * price / 1_000_000.0))
}


pub(super) fn from_env(
    budget_usd: f64,
    lab: bool,
    summary_tokens: usize,
    policy: &DecisionPolicy,
    reflection_default: Option<&str>,
) -> Result<Configuration, Error> {
    let capacity = setting("OPEN_LEGEND_NPC_AI_CONCURRENCY", "1000")?.parse::<usize>()?;
    if capacity == 0 || capacity > tokio::sync::Semaphore::MAX_PERMITS {
        return Err("OPEN_LEGEND_NPC_AI_CONCURRENCY is outside the host capacity range".into());
    }
    let ceiling = micro_usd(budget_usd)?;
    let jev_only = setting("AI_JEV_ONLY", "false")? == "true";
    let mut config = Configuration {
        capacity,
        models: None,
        services: Services::default(),
        catalog_observer: None,
        deployment_observer: None,
    };
    let missing = &mut config.services.unavailable;
    if ceiling == 0 || jev_only {
        let reason = if ceiling == 0 {
            "AI_BUDGET_USD is zero."
        } else {
            "AI_JEV_ONLY disables generation."
        };
        for purpose in ["fastReply", "complexReply", "expression", "summary", "narration"] {
            missing.insert(purpose, reason.to_owned());
        }
    }
    if ceiling == 0 {
        missing.insert("judgment", "AI_BUDGET_USD is zero.".to_owned());
        if lab {
            config.models = Some(ConfiguredModels {
                routes: Models {
                    judgment: direct_judgment(ProviderDestination::inspection_only_judgment())?,
                    fast: None,
                    complex: None,
                    fast_deployment: None,
                    complex_deployment: None,
                    ceiling_micro_usd: 0,
                    background_ceiling: 0,
                    embedding: None,
                    escalation: None,
                },
                interactive: 0,
                non_reply: 0,
                jev_only,
            });
        }
        return Ok(config);
    }

    // The installed maximum applies to all immediate routing templates.
    // An unreachable tier must not inflate the reserve for a playable reply.
    let complex_allowed = !jev_only && policy.route_questions(true, true)?
        .generation_levels().any(|(level, _)| level > 2);
    let targets = ModelTargets::from_env()?;
    let purposes = targets.as_ref().map(|targets| &targets.purposes);
    let deploy_judgment = purposes.is_some_and(|purposes| purposes.judgment.is_some());
    let deploy_fast = !jev_only && purposes.is_some_and(|purposes| purposes.npc_response_fast.is_some());
    let deploy_complex = complex_allowed && purposes.is_some_and(|purposes| purposes.npc_response_complex.is_some());
    let catalog_key = optional("MACROFOLD_API_KEY")?;
    let macrofold_base = setting("MACROFOLD_BASE_URL", "http://localhost:3210")?;
    let macrofold_destination = |key: &str| {
        ProviderDestination::new(ProviderRoute::Macrofold, Some(&macrofold_base), key)
    };
    let deployment_destination = if deploy_judgment || deploy_fast || deploy_complex {
        let credential = match std::env::var("MACROFOLD_MODEL_API_KEY") {
            Ok(key) => (!key.is_empty()).then_some(key),
            Err(std::env::VarError::NotPresent) => catalog_key.clone(),
            Err(error) => return Err(error.into()),
        };
        credential.as_deref().map(macrofold_destination).transpose()?
    } else {
        None
    };
    let (deployed_judgment, mut fast_deployment, mut complex_deployment) = targets.as_ref()
        .zip(deployment_destination.as_ref())
        .map_or((None, None, None), |(targets, destination)| targets.bind_deployments(destination, ceiling));
    if !deploy_fast {
        fast_deployment = None;
    }
    if !deploy_complex {
        complex_deployment = None;
    }
    config.deployment_observer = deployment_destination;

    let catalog = catalog_key.as_deref()
        .map(|key| Catalog::new(macrofold_destination(key)?))
        .transpose()?;
    config.catalog_observer = catalog.as_ref().map(|catalog| catalog.destination.clone());
    let judgment = if deploy_judgment {
        deployed_judgment
    } else if let Some(catalog) = &catalog {
        Some(catalog.model(
            setting("MACROFOLD_JEV_MODEL", "typesafe/jev-1.13")?,
            judgment_allowance(true)?,
            16_384,
            None,
            optional("MACROFOLD_JEV_CONNECTION_ID")?.or(catalog.connection.clone()),
            targets.as_ref(),
        ))
    } else {
        optional("TYPESAFE_API_KEY")?.or(optional("JEV_API_KEY")?)
            .map(|token| direct_judgment(ProviderDestination::new(ProviderRoute::Jev, None, &token)?))
            .transpose()?
    }.filter(|model| model.amount_micro_usd <= ceiling);
    if judgment.is_none() {
        let reason = if deploy_judgment {
            "Set MACROFOLD_MODEL_API_KEY or MACROFOLD_API_KEY for the selected judgment deployment."
        } else {
            "Configure a judgment credential and enough AI budget for one judgment."
        };
        missing.insert("judgment", reason.to_owned());
        if !jev_only {
            for purpose in ["fastReply", "complexReply"] {
                missing.insert(purpose, "NPC replies require judgment.".to_owned());
            }
        }
    }

    let mut fast = None;
    let mut complex = None;
    let mut interactive = 0;
    let mut non_reply = 0;
    let mut escalation = None;
    if !jev_only {
        let language = optional("OPENAI_API_KEY")?;
        let raw_prices = optional("OPENAI_MODEL_PRICES_JSON")?;
        let direct = DirectCatalogue::new(raw_prices.as_deref())?;
        let resolver = Generation {
            catalog: catalog.as_ref(),
            targets: targets.as_ref(),
            direct: language.as_deref().map(|key| (&direct, key)),
            ceiling,
        };
        if let Some(model) = &judgment {
            fast = reply_route(&resolver, Purpose::FastReply, deploy_fast, fast_deployment.is_some(), lab, missing)?;
            if complex_allowed {
                complex = reply_route(&resolver, Purpose::ComplexReply, deploy_complex, complex_deployment.is_some(), lab, missing)?;
            } else {
                missing.insert("complexReply", "The installed world offers only level 2 replies.".to_owned());
            }
            let largest = fast.iter().chain(&complex).chain(&fast_deployment).chain(&complex_deployment)
                .map(|model| model.amount_micro_usd)
                .max();

            let provider = if model.billing().is_some() { "macrofold" } else { "jev" };
            escalation = ConfiguredEscalation::configured(
                optional("DECISION_ESCALATION_JSON")?.as_deref(),
                &format!("{provider}/{}", model.requested),
                language.as_deref(),
                &direct,
                optional("OPENAI_DECISION_ENDPOINT")?.as_deref(),
                DecisionFunds {
                    minimum_micro_usd: generation_floor(0.25)?,
                    monthly_ceiling_micro_usd: ceiling,
                    complex_model: &setting("COGNITION_COMPLEX_MODEL", "gpt-6.1-terra")?,
                },
            )?;
            if let Some(amount) = largest {
                let higher = escalation.as_ref().map_or(0, |route| route.reply_reserve());
                interactive = interactive_allowance(model.amount_micro_usd, amount.max(higher))?;
            } else {
                non_reply = interactive_allowance(model.amount_micro_usd, 0)?;
            }
            // No protected exchange exists if its entire allowance cannot
            // fit. Keep autonomous judgment available in small worlds.
            if interactive > ceiling {
                interactive = 0;
                non_reply = interactive_allowance(model.amount_micro_usd, 0)?;
            }
            if let Some(route) = &mut escalation {
                route.protect_replies(interactive);
            }
        }
        let background = ceiling.saturating_sub(interactive);
        let timeout = ai_timeout()?;
        let autonomous = Generation { ceiling: background, ..resolver };
        config.services.summary = autonomous.resolve(Purpose::Summary(summary_tokens), missing)?
            .map(|model| SummaryModel { model, ceiling: background, timeout });
        config.services.expression = resolver.resolve(
            Purpose::Expression(super::player_expression::policy().max_output_tokens),
            missing,
        )?.map(|model| SummaryModel { model, ceiling, timeout });
        config.services.narrator = (!lab).then(|| autonomous.resolve(Purpose::Narration, missing))
            .transpose()?.flatten().map(|model| NarratorModel {
                destination: model.destination,
                requested: model.requested,
                direct_prices: model.direct_prices,
                ceiling: background,
                amount: model.amount_micro_usd,
                macrofold: model.macrofold,
                timeout,
            });
        config.services.embedding = embedding_model(ceiling, interactive, &direct)?;
        if let Some(default_model) = reflection_default {
            config.services.reflection = reflection_model(catalog.as_ref(), background, default_model)?;
        }
    }
    config.models = judgment.map(|judgment| ConfiguredModels {
        interactive,
        non_reply,
        jev_only,
        routes: Models {
            judgment,
            fast,
            complex,
            fast_deployment,
            complex_deployment,
            ceiling_micro_usd: ceiling,
            background_ceiling: ceiling.saturating_sub(interactive),
            embedding: None,
            escalation,
        },
    });
    config.services.targets = targets;
    Ok(config)
}

fn reply_route(
    resolver: &Generation<'_>,
    purpose: Purpose,
    deploy: bool,
    deployment_available: bool,
    lab: bool,
    missing: &mut BTreeMap<&'static str, String>,
) -> Result<Option<Model>, Error> {
    if !deploy {
        return resolver.resolve(purpose, missing);
    }
    if !deployment_available {
        missing.insert(purpose.name(), "Set MACROFOLD_MODEL_API_KEY or MACROFOLD_API_KEY for the selected reply deployment.".to_owned());
        return Ok(None);
    }
    // The Lab can explicitly compare a second enabled model. Ordinary play
    // offers only the selected deployment for this purpose.
    if lab {
        return resolver.resolve(purpose, &mut BTreeMap::new());
    }
    Ok(None)
}

fn direct_judgment(destination: ProviderDestination) -> Result<Model, Error> {
    let model = setting("JEV_MODEL", "jev-1.13.0")?;
    if model != "jev-1.13.0" && optional("JEV_INPUT_USD_PER_MILLION")?.is_none() {
        return Err("A custom JEV_MODEL requires an explicit JEV_INPUT_USD_PER_MILLION".into());
    }
    Ok(Model {
        destination,
        requested: model,
        direct_prices: None,
        macrofold: None,
        deployment: None,
        amount_micro_usd: judgment_allowance(false)?,
        output_tokens: 16_384,
        effort: None,
    })
}

fn reflection_model(
    catalog: Option<&Catalog>,
    ceiling: u64,
    default_model: &str,
) -> Result<Option<ReflectionModel>, Error> {
    let Some(catalog) = catalog else { return Ok(None) };
    let Some(worker) = optional("MACROFOLD_WORKER_ID")? else { return Ok(None) };
    let amount = catalog.amount()?;
    if ceiling < amount {
        return Ok(None);
    }
    let memory_mib = optional("MACROFOLD_RUN_MEMORY_MIB")?
        .map(|value| value.parse::<u64>())
        .transpose()?;
    if memory_mib.is_some_and(|size| !(128..=1_048_576).contains(&size)) {
        return Err("MACROFOLD_RUN_MEMORY_MIB is outside the supported range".into());
    }
    Ok(Some(ReflectionModel {
        destination: catalog.destination.clone(),
        model: setting("MACROFOLD_MODEL", default_model)?,
        worker,
        harness: setting("MACROFOLD_HARNESS", "opencode")?,
        billing: catalog.billing,
        connection: catalog.connection.clone(),
        memory_mib,
        amount,
        ceiling,
        timeout: Duration::from_secs_f64(number("MACROFOLD_TIMEOUT_SECONDS", 300., 5., 300.)?),
    }))
}

/// Report effective creation-target model settings through the same parsed
/// route and spending owners the live director uses. No transport starts.
pub(crate) fn creation_model_settings(
    budget_usd: f64,
    summary_tokens: usize,
    policy: &DecisionPolicy,
) -> Result<std::collections::BTreeMap<String, serde_json::Value>, Error> {
    use serde_json::json;
    let Configuration { capacity, models, services, .. } =
        from_env(budget_usd, false, summary_tokens, policy, None)?;
    let Services { summary, narrator, expression, embedding, unavailable, targets, .. } = services;
    let mut values = std::collections::BTreeMap::from([
        ("npcAiCapacity".to_owned(), json!(capacity)),
        (
            "jevOnly".to_owned(),
            json!(setting("AI_JEV_ONLY", "false")? == "true"),
        ),
        (
            "liveAiConfigured".to_owned(),
            json!(models.is_some() || summary.is_some() || narrator.is_some() || expression.is_some() || embedding.is_some()),
        ),
    ]);
    // Creation profiles accept only scalar settings, including with AI off.
    for (purpose, reason) in unavailable {
        values.insert(format!("{purpose}Unavailable"), json!(reason));
    }
    if let Some(targets) = targets {
        targets.operating_settings(&mut values);
    }
    if let Some(models) = &models {
        let model_names = [
            (
                "jevModel",
                "macrofoldJevModel",
                Some(&models.routes.judgment),
            ),
            (
                "miniModel",
                "macrofoldMiniModel",
                models.routes.responses(2).next(),
            ),
            (
                "complexModel",
                "macrofoldComplexModel",
                models.routes.responses(3).next(),
            ),
        ];
        for (direct, managed, model) in model_names {
            if let Some(model) = model {
                let name = if model.billing().is_some() {
                    managed
                } else {
                    direct
                };
                values.insert(name.to_owned(), json!(model.requested));
            }
        }
        values.insert(
            "interactiveReserveUsd".to_owned(),
            json!(models.interactive as f64 / 1_000_000.0),
        );
    }
    if let Some(summary) = summary {
        let name = if summary.model.macrofold.is_some() {
            "macrofoldSummaryModel"
        } else {
            "summaryModel"
        };
        values.insert(name.to_owned(), json!(summary.model.requested));
        values.insert(
            "summaryTimeoutSeconds".to_owned(),
            json!(summary.timeout.as_secs_f64()),
        );
    }
    if let Some(expression) = expression {
        values.insert("expressionModel".to_owned(), json!(expression.model.requested));
    }
    if let Some(narrator) = narrator {
        values.insert("journalModel".to_owned(), json!(narrator.requested));
        values.insert(
            "journalCallReserveUsd".to_owned(),
            json!(narrator.amount as f64 / 1_000_000.0),
        );
    }
    if let Some(embedding) = embedding {
        values.insert("embeddingModel".to_owned(), json!(embedding.model));
        values.insert(
            "embeddingDimensions".to_owned(),
            json!(embedding.dimensions),
        );
        values.insert(
            "embeddingCallReserveUsd".to_owned(),
            json!(embedding.amount as f64 / 1_000_000.0),
        );
    }
    Ok(values)
}
