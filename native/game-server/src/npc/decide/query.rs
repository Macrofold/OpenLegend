//! The first response can request a read-only continuation. A question must
//! never share a provider result with effects or an invention.
use super::{CallFailure, provider};
use openlegend_simulation::{
    attention::SceneAttentionPolicy,
    host::{ByteBudget, ByteReservation},
    records::SqlCell,
    runtime::{
        RuntimeNpcBindingRequest, RuntimeNpcRead, RuntimeNpcSeparation,
        RuntimeNpcSeparationEvidence,
    },
};
use serde::Serialize;
use serde::ser::SerializeSeq;
use std::mem::size_of;

mod bodies;
mod boundaries;
mod history;
mod regions;
mod trade;
mod impact;
pub(super) use impact::prepare_impact;
use bodies::{BodyPage, BodyQueryRead};
pub(super) use history::HistoryReads;
pub(super) use regions::Regions;

pub(super) enum Draft {
    Decision(SqlCell, ByteReservation),
    Questions(Vec<SqlCell>, ByteReservation),
}

impl Draft {
    pub(super) fn read(parsed: provider::GenerationOutput) -> Result<Self, CallFailure> {
        let (value, custody) = parsed.into_parts();
        let SqlCell::Object(mut response) = value else {
            return Err(CallFailure::Invalid);
        };
        match response.shift_remove("queries") {
            None | Some(SqlCell::Null) => {}
            Some(SqlCell::Array(questions)) if questions.is_empty() => {}
            Some(SqlCell::Array(questions))
                if response
                    .get("operations")
                    .and_then(SqlCell::as_array)
                    .is_some_and(|operations| operations.is_empty())
                    && response.get("invention").is_none_or(SqlCell::is_null) =>
            {
                return Ok(Self::Questions(questions, custody));
            }
            _ => return Err(CallFailure::Invalid),
        }
        Ok(Self::Decision(SqlCell::Object(response), custody))
    }
}

#[derive(Serialize)]
pub(super) struct Answers<'a> {
    results: Vec<Answer<'a>>,
    coverage: &'static str,
    visited: u64,
    #[serde(skip)]
    _custody: ByteReservation,
}

#[derive(Serialize)]
struct Answer<'a> {
    query: &'a SqlCell,
    result: QueryResult<'a>,
}

#[derive(Serialize)]
#[serde(untagged)]
enum QueryResult<'a> {
    Separation(Separation),
    Bodies(BodyPage<'a>),
    Boundaries(boundaries::Boundaries),
    History(history::HistoryPage),
    HistoricalSpatial(history::spatial::Page),
    TradeBasket(trade::TradeBasket),
    StructuralImpact(impact::ImpactOptions),
}

#[derive(Serialize)]
struct Separation {
    #[serde(flatten)]
    measurement: PresentedSeparation,
    #[serde(skip_serializing_if = "Vec::is_empty", serialize_with = "citations")]
    support: Vec<(usize, String)>,
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "kebab-case")]
enum PresentedSeparation {
    Unavailable,
    Complete {
        at: super::prepare::PresentedTime,
        lower: f64,
        upper: f64,
        #[serde(rename = "decreaseLower", skip_serializing_if = "Option::is_none")]
        decrease: Option<f64>,
    },
}

fn citations<S: serde::Serializer>(support: &[(usize, String)], out: S) -> Result<S::Ok, S::Error> {
    let mut seq = out.serialize_seq(Some(support.len()))?;
    for (_, alias) in support {
        seq.serialize_element(alias)?;
    }
    seq.end()
}

impl Separation {
    fn prepare(evidence: RuntimeNpcSeparationEvidence, reference_scope: &str, original: &RuntimeNpcRead) -> Self {
        let measurement = match evidence.measurement {
            RuntimeNpcSeparation::Unavailable => PresentedSeparation::Unavailable,
            RuntimeNpcSeparation::Complete { at, lower, upper, decrease } => PresentedSeparation::Complete {
                at: super::prepare::presented_time(original, at),
                lower,
                upper,
                decrease,
            },
        };
        Self {
            measurement,
            support: support(evidence.supporting_facets, reference_scope),
        }
    }

    fn bind(&self, binding: &mut RuntimeNpcBindingRequest) -> Result<(), CallFailure> {
        bind_support(&self.support, binding)
    }
}

fn bind_support(
    support: &[(usize, String)],
    binding: &mut RuntimeNpcBindingRequest,
) -> Result<(), CallFailure> {
    for (ordinal, alias) in support {
        binding
            .bind_query_facet(alias, *ordinal)
            .map_err(super::prepare::packet_failure)?;
    }
    Ok(())
}

fn support<const N: usize>(facets: [Option<usize>; N], scope: &str) -> Vec<(usize, String)> {
    let count = facets.iter().flatten().count();
    let mut result = Vec::with_capacity(count);
    for ordinal in facets.into_iter().flatten() {
        if !result.iter().any(|(previous, _)| *previous == ordinal) {
            result.push((
                ordinal,
                super::prepare::alias(scope, "scene-evidence", ordinal),
            ));
        }
    }
    result
}

impl Answers<'_> {
    /// Only results kept under the installed byte limit enter the final
    /// disclosure ticket. Each reference owns the original facet ordinal.
    pub(super) fn bind(self, binding: &mut RuntimeNpcBindingRequest, current: &mut RuntimeNpcRead) -> Result<(), CallFailure> {
        for answer in self.results {
            match answer.result {
                QueryResult::Separation(result) => result.bind(binding)?,
                QueryResult::Bodies(result) => result.bind(binding)?,
                QueryResult::Boundaries(result) => result.bind(binding)?,
                QueryResult::History(result) => result.bind(binding)?,
                QueryResult::HistoricalSpatial(result) => result.bind(binding)?,
                QueryResult::TradeBasket(result) => {
                    if let Some(draft) = result.draft {
                        binding.bind_trade_basket(current, draft).map_err(super::prepare::packet_failure)?;
                    }
                }
                QueryResult::StructuralImpact(result) => result.bind(binding, current)?,
            }
        }
        Ok(())
    }

    pub(super) fn detail_actions(&self) -> impl Iterator<Item = &str> {
        self.results.iter().flat_map(|answer| {
            let trade = match &answer.result {
                QueryResult::TradeBasket(result) => result.draft.as_ref().map(|draft| draft.action_id()),
                _ => None,
            };
            let impact = match &answer.result {
                QueryResult::StructuralImpact(result) => Some(result.actions()),
                _ => None,
            };
            trade.into_iter().chain(impact.into_iter().flatten())
        })
    }

    pub(super) fn added_references(&self) -> impl Iterator<Item = &str> {
        self.results
            .iter()
            .filter_map(|answer| match &answer.result {
                QueryResult::Bodies(result) => Some(result.added_references()),
                _ => None,
            })
            .flatten()
    }

    /// Offer only fully disclosed history rows that survived the answer byte
    /// limit. A spatial citation holds its exact proof for freshness but does
    /// not let the model choose undelivered receipt values for retention.
    pub(super) fn retainable_history(
        &self,
        budget: &ByteBudget,
    ) -> Result<Option<(Vec<String>, ByteReservation)>, CallFailure> {
        let mut sources = self
            .results
            .iter()
            .filter_map(|answer| match &answer.result {
                QueryResult::History(result) => Some(result.retention_sources()),
                _ => None,
            })
            .flatten();
        let Some(first) = sources.next() else {
            return Ok(None);
        };
        let mut aliases = Vec::<String>::new();
        let mut custody = budget.reserve(0).map_err(super::response_capacity)?;
        for source in std::iter::once(first).chain(sources) {
            if aliases.iter().any(|prior| prior == source) {
                continue;
            }
            custody
                .resize(
                    custody
                        .bytes()
                        .checked_add(size_of::<String>() + source.len())
                        .ok_or_else(capacity)?,
                )
                .map_err(super::response_capacity)?;
            aliases.try_reserve_exact(1).map_err(|_| capacity())?;
            aliases.push(source.to_owned());
        }
        Ok(Some((aliases, custody)))
    }

    pub(super) fn extend_references(
        &self,
        groups: [&[String]; 3],
        budget: &ByteBudget,
    ) -> Result<([Vec<String>; 3], ByteReservation), CallFailure> {
        let copy_bytes = |sum: usize, value: &str| {
            sum.checked_add(size_of::<String>())?.checked_add(value.len())
        };
        let add = self.added_references().count();
        let added_bytes = self.added_references().try_fold(0, copy_bytes)
            .and_then(|bytes| bytes.checked_mul(groups.len())).ok_or_else(capacity)?;
        let bytes = groups.iter().flat_map(|group| group.iter())
            .try_fold(added_bytes, |sum, value| copy_bytes(sum, value)).ok_or_else(capacity)?;
        let custody = budget.reserve(bytes).map_err(super::response_capacity)?;
        let extend = |original: &[String]| -> Result<Vec<String>, CallFailure> {
            let mut result = Vec::new();
            result
                .try_reserve_exact(original.len().checked_add(add).ok_or_else(capacity)?)
                .map_err(|_| capacity())?;
            result.extend(original.iter().cloned());
            for alias in self.added_references() {
                if !result.iter().any(|reference| reference == alias) {
                    result.push(alias.to_owned());
                }
            }
            Ok(result)
        };
        let [entities, physical, attention] = groups;
        Ok(([extend(entities)?, extend(physical)?, extend(attention)?], custody))
    }
}

pub(super) fn answer<'a>(
    questions: &'a [SqlCell],
    binding: &RuntimeNpcBindingRequest,
    original: &'a RuntimeNpcRead,
    current: &RuntimeNpcRead,
    policy: &SceneAttentionPolicy,
    budget: &ByteBudget,
    reference_scope: &str,
    frame: &super::prepare::ReceivedFrame,
    regions: Option<&Regions>,
    historical: &HistoryReads,
    mut impact: Option<(usize, impact::ImpactOptions)>,
) -> Result<Answers<'a>, CallFailure> {
    if questions.len() as u64 > policy.maximum_queries {
        return Err(CallFailure::Invalid);
    }
    let bytes = questions
        .len()
        .checked_mul(size_of::<Answer<'_>>() + 6 * (size_of::<(usize, String)>() + 24) + 128)
        .ok_or_else(|| super::response_capacity(openlegend_simulation::host::CapacityError))?;
    let custody = budget.reserve(bytes).map_err(super::response_capacity)?;
    let mut answers = Answers {
        results: Vec::with_capacity(questions.len()),
        coverage: "requested-batch",
        visited: 0,
        _custody: custody,
    };
    let maximum = usize::try_from(policy.expansion_bytes).map_err(|_| CallFailure::Invalid)?;
    let mut remaining = policy.query_visits;
    let mut bodies = BodyQueryRead::new(
        original,
        current,
        binding,
        budget,
        reference_scope,
        frame,
        regions,
    );
    let encoded_size = |answers: &Answers<'_>| {
        openlegend_simulation::encoding::json_record_len(answers).map_err(|_| CallFailure::Invalid)
    };
    for (index, query) in questions.iter().enumerate() {
        let fields = query.as_object().ok_or(CallFailure::Invalid)?;
        let field = |id| {
            fields
                .get(id)
                .and_then(SqlCell::as_str)
                .ok_or(CallFailure::Invalid)
        };
        let result = match field("kind")? {
            "separation" => QueryResult::Separation(Separation::prepare(
                binding.received_separation(original, current, field("first")?, field("second")?),
                reference_scope,
                original,
            )),
            "near" => QueryResult::Bodies(
                bodies.near(
                    field("anchor")?,
                    fields
                        .get("radius")
                        .and_then(SqlCell::as_f64)
                        .ok_or(CallFailure::Invalid)?,
                    &mut remaining,
                )?,
            ),
            "expand" => QueryResult::Bodies(bodies.expand(field("region")?, &mut remaining)?),
            "history" => QueryResult::History(historical.answer(
                original,
                current,
                binding,
                query,
                budget,
                reference_scope,
                frame,
                maximum,
            )?),
            "historical-spatial" => QueryResult::HistoricalSpatial(historical.spatial(
                original,
                current,
                binding,
                query,
                &mut remaining,
                budget,
                reference_scope,
            )?),
            "boundaries" => QueryResult::Boundaries(boundaries::answer(
                binding.received_anchor(original, current, field("anchor")?),
                original,
                &mut remaining,
                budget,
                reference_scope,
                frame,
            )?),
            "structural-impact" => {
                let mut options = if impact.as_ref().is_some_and(|(selected, _)| *selected == index) {
                    impact.take().ok_or(CallFailure::Invalid)?.1
                } else { impact::ImpactOptions::default() };
                options.limit(&mut remaining);
                QueryResult::StructuralImpact(options)
            }
            "trade-basket" => QueryResult::TradeBasket(trade::answer(
                query, index, binding, original, current, &mut remaining, budget,
            )?),
            _ => return Err(CallFailure::Stale("situation-query-family-unavailable")),
        };
        answers.visited = policy.query_visits - remaining;
        answers.results.push(Answer { query, result });
        let mut excess = encoded_size(&answers)?.saturating_sub(maximum);
        if excess != 0 {
            excess = match answers.results.last_mut().map(|answer| &mut answer.result) {
                Some(QueryResult::Bodies(last)) => last.trim(excess)?,
                Some(QueryResult::Boundaries(last)) => last.trim(excess)?,
                Some(QueryResult::History(last)) => last.trim(excess),
                Some(QueryResult::HistoricalSpatial(last)) => last.trim(excess)?,
                Some(QueryResult::StructuralImpact(last)) => last.trim(excess)?,
                _ => excess,
            };
            if excess != 0 {
                answers.results.pop();
                answers.coverage = "partial";
                break;
            }
        }
    }
    if encoded_size(&answers)? > maximum {
        return Err(CallFailure::Invalid);
    }
    Ok(answers)
}

/// Fit only the disclosed rows. Dropping a row also drops its citations,
/// and frees its exact encoded length plus the preceding comma if present.
fn trim_rows<T: Serialize>(
    status: &mut &'static str,
    rows: &mut Vec<T>,
    mut excess: usize,
) -> Result<usize, CallFailure> {
    excess = excess.saturating_sub(status.len() - "partial".len());
    *status = "partial";
    while excess != 0 {
        let Some(row) = rows.pop() else {
            break;
        };
        let bytes = openlegend_simulation::encoding::json_record_len(&row)
            .map_err(|_| CallFailure::Invalid)?;
        excess = excess.saturating_sub(bytes + usize::from(!rows.is_empty()));
    }
    Ok(excess)
}

fn capacity() -> CallFailure {
    super::response_capacity(openlegend_simulation::host::CapacityError)
}
