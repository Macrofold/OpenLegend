//! Exact model pricing for a single direct OpenAI Responses binding.

use crate::store::ModelUsage;
use openlegend_simulation::identity::MAX_SAFE_INTEGER;
use openlegend_simulation::values::deserialize_present_option;
use serde::{Deserialize, Serialize};
use serde_json::Value;

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum Outcome {
    Completed,
    Incomplete,
    Failed,
    Cancelled,
    Refused,
    Invalid,
    Unknown,
}

pub(crate) fn model_identifier(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || b"-._/:".contains(&byte))
}

#[derive(Clone, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct DirectPrices {
    pub(crate) model: String,
    pub(crate) prices: Prices,
    #[serde(default)]
    pub(crate) reported_aliases: Vec<String>,
}

#[derive(Clone, Deserialize, PartialEq)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct Prices {
    pub(crate) input_usd_per_million: f64,
    pub(crate) output_usd_per_million: f64,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub(crate) cached_input_usd_per_million: Option<f64>,
    #[serde(default, deserialize_with = "deserialize_present_option")]
    pub(crate) cache_write_input_usd_per_million: Option<f64>,
}

impl Prices {
    fn input_rates(&self) -> impl Iterator<Item = f64> + '_ {
        [
            Some(self.input_usd_per_million),
            self.cached_input_usd_per_million,
            self.cache_write_input_usd_per_million,
        ]
        .into_iter()
        .flatten()
    }

    pub(crate) fn maximum_input_rate(&self) -> f64 {
        self.input_rates().fold(0.0, f64::max)
    }

    pub(crate) fn valid(&self) -> bool {
        self.input_rates()
            .chain([self.output_usd_per_million])
            .all(|rate| rate.is_finite() && rate >= 0.0)
    }
}

impl DirectPrices {
    // These models reprice the whole request past the standard context
    // boundary. Reserve against the input bound and settle on actual usage.
    fn charge(&self, tokens: u64, input: f64, output: u64) -> Option<u64> {
        let output = output as f64 * self.prices.output_usd_per_million;
        let extended = tokens > 272_000 && matches!(self.model.as_str(), "gpt-6-luna" | "gpt-6.1-terra");
        microusd(if extended { 2.0 * input + 1.5 * output } else { input + output })
    }

    pub(crate) fn reserve(&self, input_tokens: usize, output_tokens: usize) -> Option<u64> {
        self.charge(input_tokens as u64, input_tokens as f64 * self.prices.maximum_input_rate(), output_tokens as u64)
    }
}

pub(crate) struct Usage {
    pub(crate) tokens: ModelUsage,
}

impl Usage {
    pub(crate) fn read(value: &Value) -> Option<Self> {
        let count = |value: &Value| value.as_u64().filter(|count| *count <= MAX_SAFE_INTEGER);
        let input_tokens = count(&value["input_tokens"])?;
        let output_tokens = count(&value["output_tokens"])?;
        let detail = |group: &str, name: &str, maximum: u64| match value.get(group) {
            None => Some(None),
            Some(group) => match group.as_object()?.get(name) {
                None => Some(None),
                Some(value) => Some(Some(count(value).filter(|count| *count <= maximum)?)),
            },
        };
        let cached_input_tokens = detail("input_tokens_details", "cached_tokens", input_tokens)?;
        let cache_write = detail(
            "input_tokens_details",
            "cache_write_tokens",
            input_tokens - cached_input_tokens.unwrap_or(0),
        )?;
        let reasoning_tokens = detail("output_tokens_details", "reasoning_tokens", output_tokens)?;
        Some(Self {
            tokens: ModelUsage {
                input_tokens,
                output_tokens,
                cached_input_tokens,
                cache_write_input_tokens: cache_write,
                reasoning_tokens,
            },
        })
    }

    pub(crate) fn amount(&self, binding: &DirectPrices, reported: Option<&str>) -> Option<u64> {
        let reported = reported?;
        if reported != binding.model && !binding.reported_aliases.iter().any(|model| model == reported)
        {
            return None;
        }
        let prices = &binding.prices;
        let cached = self.tokens.cached_input_tokens.unwrap_or(0);
        let written = self.tokens.cache_write_input_tokens.unwrap_or(0);
        let ordinary = self.tokens.input_tokens - cached - written;
        let write_price = match prices.cache_write_input_usd_per_million {
            Some(price) => price,
            None if written == 0 => 0.0,
            None => return None,
        };
        binding.charge(
            self.tokens.input_tokens,
            ordinary as f64 * prices.input_usd_per_million
                + cached as f64
                    * prices
                        .cached_input_usd_per_million
                        .unwrap_or(prices.input_usd_per_million)
                + written as f64 * write_price,
            // The output count already includes all reasoning tokens.
            self.tokens.output_tokens,
        )
    }
}

fn microusd(amount: f64) -> Option<u64> {
    let rounded = amount.ceil();
    (0.0..=MAX_SAFE_INTEGER as f64)
        .contains(&rounded)
        .then_some(rounded as u64)
}
