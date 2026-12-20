//! Resolve ordinary generation settings before request preparation and spending.

use super::*;
use crate::provider_transport::openai::model_identifier;

pub(super) struct Catalog {
    pub(super) destination: ProviderDestination,
    pub(super) billing: BillingMode,
    pub(super) connection: Option<String>,
}

impl Catalog {
    pub(super) fn new(destination: ProviderDestination) -> Result<Self, Error> {
        let billing = match setting("MACROFOLD_BILLING_MODE", "byok")?.as_str() {
            "byok" => BillingMode::Byok,
            "managed" => BillingMode::Managed,
            _ => return Err("MACROFOLD_BILLING_MODE must be byok or managed".into()),
        };
        Ok(Self {
            destination,
            billing,
            connection: optional("MACROFOLD_PROVIDER_CONNECTION_ID")?,
        })
    }

    pub(super) fn amount(&self) -> Result<u64, Error> {
        micro_usd(number("MACROFOLD_RUN_MAX_USD", 0.25, 0.000001, 10.0)?)
    }

    pub(super) fn model(
        &self,
        requested: String,
        amount_micro_usd: u64,
        output_tokens: usize,
        effort: Option<&'static str>,
        connection: Option<String>,
        targets: Option<&ModelTargets>,
    ) -> Model {
        let default = if matches!(requested.as_str(), "openai/gpt-5-mini" | "meta/muse-spark-1.3-contributor") {
            OutputMode::PromptedJson
        } else {
            OutputMode::JsonSchema
        };
        let output_mode = catalog_output_mode(targets, &requested, default);
        Model {
            destination: self.destination.clone(),
            requested,
            direct_prices: None,
            amount_micro_usd,
            output_tokens,
            effort,
            macrofold: Some(MacrofoldCatalog { billing: self.billing, connection, output_mode }),
            deployment: None,
        }
    }
}

pub(super) enum Purpose {
    FastReply,
    ComplexReply,
    Summary(usize),
    Expression(usize),
    Narration,
}

impl Purpose {
    pub(super) fn name(&self) -> &'static str {
        match self {
            Self::FastReply => "fastReply",
            Self::ComplexReply => "complexReply",
            Self::Summary(_) => "summary",
            Self::Expression(_) => "expression",
            Self::Narration => "narration",
        }
    }

    fn model_settings(&self) -> (&'static str, &'static str, &'static str) {
        match self {
            Self::FastReply | Self::Narration => (
                "COGNITION_MINI_MODEL", "gpt-6-luna", "MACROFOLD_MINI_MODEL",
            ),
            Self::ComplexReply => (
                "COGNITION_COMPLEX_MODEL", "gpt-6.1-terra", "MACROFOLD_COMPLEX_MODEL",
            ),
            Self::Summary(_) | Self::Expression(_) => (
                "COGNITION_SUMMARY_MODEL", "gpt-6-luna", "MACROFOLD_SUMMARY_MODEL",
            ),
        }
    }

    fn bounds(&self) -> (usize, usize, usize, f64) {
        match self {
            Self::FastReply => (500_000, 1024, crate::npc::LAB_GENERATION_TOKENS, 0.25),
            Self::ComplexReply => (500_000, 4096, crate::npc::LAB_GENERATION_TOKENS, 0.25),
            Self::Summary(output) => (500_000, *output, *output, 0.25),
            Self::Expression(output) => (8192, *output, *output, 0.25),
            Self::Narration => (26_000, 1800, 1800, 0.0),
        }
    }
}

pub(super) struct Generation<'a> {
    pub(super) catalog: Option<&'a Catalog>,
    pub(super) targets: Option<&'a ModelTargets>,
    pub(super) direct: Option<(&'a DirectCatalogue, &'a str)>,
    pub(super) ceiling: u64,
}

impl Generation<'_> {
    pub(super) fn resolve(
        &self,
        purpose: Purpose,
        unavailable: &mut BTreeMap<&'static str, String>,
    ) -> Result<Option<Model>, Error> {
        let (direct, default, catalog_setting) = purpose.model_settings();
        let (input_tokens, output_tokens, reserve_output, minimum) = purpose.bounds();
        let missing = |unavailable: &mut BTreeMap<&'static str, String>, reason| {
            unavailable.insert(purpose.name(), reason);
            Ok(None)
        };
        let from_catalog = optional(catalog_setting)?.filter(|name| !name.starts_with("openai/"));
        let model = if let Some(requested) = from_catalog {
            if !requested.contains('/') || !model_identifier(&requested) {
                return Err(format!("{catalog_setting} requires an exact namespaced Macrofold model ID.").into());
            }
            let Some(catalog) = self.catalog else {
                return missing(unavailable, format!("Set MACROFOLD_API_KEY for {catalog_setting}."));
            };
            catalog.model(
                requested,
                catalog.amount()?,
                output_tokens,
                Some("low"),
                catalog.connection.clone(),
                self.targets,
            )
        } else {
            let Some((catalogue, key)) = self.direct else {
                return missing(unavailable, "Set OPENAI_API_KEY for direct generation.".to_owned());
            };
            let requested = setting(direct, default)?;
            if !model_identifier(&requested) {
                return Err(format!("{direct} requires an exact OpenAI model ID.").into());
            }
            let Some(rate) = catalogue.prices(&requested) else {
                return missing(unavailable, format!("Add exact prices for {requested} to OPENAI_MODEL_PRICES_JSON."));
            };
            let Some(reserve) = rate.reserve(input_tokens, reserve_output) else {
                return missing(unavailable, "The configured prices exceed the supported spending range.".to_owned());
            };
            Model {
                destination: direct_destination(key)?,
                requested,
                direct_prices: Some(rate.clone()),
                macrofold: None,
                deployment: None,
                amount_micro_usd: reserve.max(generation_floor(minimum)?),
                output_tokens,
                effort: Some("low"),
            }
        };
        if model.amount_micro_usd > self.ceiling {
            return missing(unavailable, "Increase AI_BUDGET_USD to cover one request at the configured prices.".to_owned());
        }
        Ok(Some(model))
    }
}

fn direct_destination(key: &str) -> Result<ProviderDestination, Error> {
    #[cfg(feature = "profile-campaign")]
    if let Some(endpoint) = optional("OPEN_LEGEND_PROFILE_OPENAI_RESPONSES_URL")? {
        crate::provider_transport::openai_fixture_url(&endpoint, key)?;
        return Ok(ProviderDestination::new(ProviderRoute::OpenAi, Some(&endpoint), key)?);
    }
    Ok(ProviderDestination::new(ProviderRoute::OpenAi, None, key)?)
}

pub(in crate::npc) struct DirectCatalogue {
    models: BTreeMap<String, Arc<DirectPrices>>,
}

impl DirectCatalogue {
    pub(super) fn new(raw: Option<&str>) -> Result<Self, Error> {
        let default_model = setting("OPENAI_MODEL", "gpt-5.6-luna")?;
        if !model_identifier(&default_model) {
            return Err("OPENAI_MODEL requires an exact model ID.".into());
        }
        // One catalogue for Rust and operator tools. Explicit catalogues
        // replace built-ins. See docs/ai-providers.md#direct-openai-defaults.
        let mut supplied: Vec<DirectPrices> = serde_json::from_str(raw.unwrap_or(
            include_str!("../../provider_transport/openai-prices.json"),
        )).map_err(|_| "OPENAI_MODEL_PRICES_JSON must contain valid exact model price records.")?;
        let defaults = configured_default_prices(&default_model)?;
        if raw.is_none() && defaults.is_some() {
            supplied.retain(|entry| entry.model != default_model);
        }
        let mut models = BTreeMap::new();
        let mut identities = BTreeSet::new();
        for entry in supplied {
            if !model_identifier(&entry.model)
                || !entry.prices.valid()
                || !identities.insert(entry.model.clone())
                || entry.reported_aliases.iter().any(|alias| {
                    !model_identifier(alias) || !identities.insert(alias.clone())
                })
            {
                return Err("OPENAI_MODEL_PRICES_JSON has invalid rates, model IDs or alias ownership.".into());
            }
            if entry.model == default_model && defaults.as_ref().is_some_and(|rates| *rates != entry.prices) {
                return Err("The default model catalogue prices conflict with its LLM price settings.".into());
            }
            models.insert(entry.model.clone(), Arc::new(entry));
        }
        if let Some(prices) = defaults
            && !models.contains_key(&default_model)
        {
            if identities.contains(&default_model) {
                return Err("OPENAI_MODEL_PRICES_JSON assigns the default model ID as an alias.".into());
            }
            models.insert(default_model.clone(), Arc::new(DirectPrices {
                model: default_model.clone(),
                prices,
                reported_aliases: Vec::new(),
            }));
        }
        Ok(Self { models })
    }

    pub(in crate::npc) fn prices(&self, model: &str) -> Option<&Arc<DirectPrices>> {
        self.models.get(model)
    }
}
