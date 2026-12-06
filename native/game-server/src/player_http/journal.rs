//! A private view of the character's operational aims. The account and actor
//! binding is checked again at disclosure, under the existing private read.
use super::*;
use crate::world::PlayerDisclosure;
use openlegend_simulation::{
    encoding::json_record_digest,
    runtime::{JournalEntry, JournalFilter},
    state::Goal,
};

fn changed() -> Response {
    refusal(
        StatusCode::CONFLICT,
        "history-changed",
        "Your journal changed. Open it again to see the latest entries.",
    )
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct JournalRequest {
    actor_id: String,
    after: Option<String>,
    goal_after: Option<String>,
    query: Option<String>,
    from: Option<f64>,
    before: Option<f64>,
    #[serde(default)]
    include_hidden: bool,
    preview_goal: Option<openlegend_simulation::runtime::GoalChange>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Cursor<Revision> {
    binding: String,
    position: usize,
    revision: Revision,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct JournalPage<'a> {
    ok: bool,
    goals: Vec<JournalGoal<'a>>,
    entries: Vec<JournalNote<'a>>,
    next: Option<String>,
    goal_next: Option<String>,
    scan_limited: bool,
}

#[derive(Serialize)]
struct ImpactReply<'a> {
    ok: bool,
    impact: openlegend_simulation::runtime::GoalImpact<'a>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct JournalNote<'a> {
    id: &'a str,
    revision: u64,
    text: &'a openlegend_simulation::text::JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    remind_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    repeat_seconds: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    encounter_reminder: Option<EncounterReminder>,
    link_slots: Vec<usize>,
    hidden: bool,
}

#[derive(Serialize)]
struct EncounterReminder {
    repeat: bool,
}

impl<'a> JournalNote<'a> {
    fn from(
        entry: &'a JournalEntry,
        visible: &dyn Fn(&openlegend_simulation::experience::PersonalSourceRef) -> bool,
    ) -> Self {
        Self {
            id: &entry.id,
            revision: entry.revision,
            text: &entry.text,
            remind_at: entry.remind_at,
            repeat_seconds: entry.repeat_seconds,
            encounter_reminder: entry
                .encounter_reminder()
                .map(|repeat| EncounterReminder { repeat }),
            link_slots: entry
                .links
                .iter()
                .enumerate()
                .filter_map(|(index, source)| visible(source).then_some(index))
                .collect(),
            hidden: entry.hidden,
        }
    }
}

/// The player's own intention is readable. Internal source bindings remain
/// with the actor memory owner.
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct JournalGoal<'a> {
    id: &'a str,
    revision: u64,
    objective: &'a openlegend_simulation::text::JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    details: Option<&'a openlegend_simulation::state::GoalDetails>,
    status: &'a str,
    parent_id: Option<&'a str>,
    author: &'a str,
    source_id: &'a str,
    completion: Option<&'a str>,
    #[serde(skip_serializing_if = "Option::is_none")]
    review_at: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    review_every_seconds: Option<f64>,
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    review_while_paused: bool,
}
impl<'a> From<&'a Goal> for JournalGoal<'a> {
    fn from(goal: &'a Goal) -> Self {
        Self {
            id: &goal.id,
            revision: goal.revision,
            objective: &goal.objective,
            details: goal.details.as_ref(),
            status: &goal.status,
            parent_id: goal.parent_id.as_deref(),
            author: &goal.author,
            source_id: &goal.source_id,
            completion: goal.completion.as_deref(),
            review_at: goal.review_at,
            review_every_seconds: goal.review_every_seconds,
            review_while_paused: goal.review_while_paused,
        }
    }
}

pub(super) async fn read(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let selected = match scope(&state.authority, &parts.headers, None).await {
        Ok(selected) => selected,
        Err(error) => return access_failure(error),
    };
    let (input, _body): (JournalRequest, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(error) => return error,
        };
    if input.actor_id != selected.scope.actor_id {
        return access_failure(AccessError::Forbidden);
    }
    if input.query.as_ref().is_some_and(|query| query.len() > 512)
        || input
            .from
            .into_iter()
            .chain(input.before)
            .any(|time| !time.is_finite() || time < 0.)
        || input
            .from
            .zip(input.before)
            .is_some_and(|(from, before)| from >= before)
    {
        return request_error();
    }
    if input.preview_goal.as_ref().is_some_and(|change| {
        !change.requires_impact()
            || input.after.is_some()
            || input.goal_after.is_some()
            || input.query.is_some()
            || input.from.is_some()
            || input.before.is_some()
            || input.include_hidden
    }) {
        return request_error();
    }
    let query = input.query.as_deref().unwrap_or("").trim().to_lowercase();
    let filter = JournalFilter {
        query: &query,
        from: input.from,
        before: input.before,
        include_hidden: input.include_hidden,
    };
    let Ok(binding) = json_record_digest(&(
        &selected.scope,
        &query,
        input.from,
        input.before,
        input.include_hidden,
    )) else {
        return busy();
    };
    let after = input
        .after
        .as_deref()
        .map(|token| {
            state
                .references
                .open_journal_cursor::<Cursor<String>>(token)
                .filter(|cursor| cursor.binding == binding)
                .ok_or(WorldError::ProjectionChanged)
        })
        .transpose();
    let goal_after = input
        .goal_after
        .as_deref()
        .map(|token| {
            state
                .references
                .open_journal_cursor::<Cursor<u64>>(token)
                .filter(|cursor| cursor.binding == binding)
                .ok_or(WorldError::ProjectionChanged)
        })
        .transpose();
    let (Ok(after), Ok(goal_after)) = (after, goal_after) else {
        return changed();
    };

    match state
        .game
        .world
        .disclose_private_notes(
            &state.authority,
            &selected,
            &input.actor_id,
            |session, budget, controlling| {
                if let Some(change) = input.preview_goal.as_ref() {
                    if !controlling {
                        return Err(AccessError::Forbidden.into());
                    }
                    return session
                        .with_player_goal_impact(
                            &selected.scope.account_id,
                            &input.actor_id,
                            change,
                            |impact| {
                                wire::encode(&ImpactReply { ok: true, impact }, b"", b"", budget)
                                    .map_err(WorldError::Wire)
                            },
                        )?
                        .ok_or(WorldError::ProjectionChanged)?;
                }
                session
                    .with_player_journal(
                        &selected.scope.account_id,
                        &input.actor_id,
                        after
                            .as_ref()
                            .map(|cursor| (cursor.position, cursor.revision.as_str())),
                        goal_after
                            .as_ref()
                            .map(|cursor| (cursor.position, cursor.revision)),
                        &filter,
                        |goals, goals_revision, entries, notes_revision, pinned, visible| {
                            let notes = || pinned.into_iter().chain(entries.rows());
                            let _rows = budget
                                .reserve(
                                    goals.rows().count() * std::mem::size_of::<JournalGoal>()
                                        + notes()
                                            .map(|entry| {
                                                std::mem::size_of::<JournalNote>()
                                                    + entry.links.len()
                                                        * 2
                                                        * std::mem::size_of::<usize>()
                                            })
                                            .sum::<usize>()
                                        + 2048
                                            * (usize::from(goals.next.is_some())
                                                + usize::from(entries.next.is_some())),
                                )
                                .map_err(|_| StoreError::Capacity)?;
                            let next = entries
                                .next
                                .map(|position| {
                                    state
                                        .references
                                        .seal_journal_cursor(&Cursor {
                                            binding: binding.clone(),
                                            position,
                                            revision: notes_revision,
                                        })
                                        .ok_or(StoreError::Capacity)
                                })
                                .transpose()?;
                            let goal_next = goals
                                .next
                                .map(|position| {
                                    state
                                        .references
                                        .seal_journal_cursor(&Cursor {
                                            binding: binding.clone(),
                                            position,
                                            revision: goals_revision,
                                        })
                                        .ok_or(StoreError::Capacity)
                                })
                                .transpose()?;
                            let scan_limited = entries.scan_limited || goals.scan_limited;
                            wire::encode(
                                &JournalPage {
                                    ok: true,
                                    goals: goals.rows().map(JournalGoal::from).collect(),
                                    entries: notes()
                                        .map(|entry| JournalNote::from(entry, visible))
                                        .collect(),
                                    next,
                                    goal_next,
                                    scan_limited,
                                },
                                b"",
                                b"",
                                budget,
                            )
                            .map_err(WorldError::Wire)
                        },
                    )?
                    .ok_or(WorldError::ProjectionChanged)?
            },
        )
        .await
    {
        Ok(PlayerDisclosure::Published(bytes)) => json_response(StatusCode::OK, bytes),
        Ok(_) | Err(WorldError::ProjectionChanged) => changed(),
        Err(error) => failed(error),
    }
}
