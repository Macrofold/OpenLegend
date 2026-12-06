//! Only the selected actor's existing canonical memories enter a private
//! browser response. Indexed search chooses references and grants no access.

use super::*;
use crate::{
    player_references::JournalSourceClaim,
    store::recall::browse::{MemoryPage, MemoryPosition, MemorySearch},
    world::PlayerDisclosure,
};
use openlegend_simulation::{
    encoding::{js_trim, json_record, json_tree_allocation_bound, sha256_hex},
    experience::{PersonalSourceKind, PersonalSourceRef},
    narration::{NativeText, native_text},
    reception::{EventScalar, Intelligibility, SpeechPerception},
    text::JsText,
    values::is_safe_record_id,
};

mod recent;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RequestPage {
    actor_id: String,
    cursor: Option<String>,
    query: Option<String>,
    #[serde(default)]
    thoughts: bool,
    #[serde(default)]
    recent: bool,
    #[serde(default)]
    speech_only: bool,
    journal_link: Option<JournalLink>,
    conversation_source: Option<String>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct JournalLink {
    id: String,
    revision: u64,
    index: usize,
}

enum MemoryDetail {
    Linked(JournalLink),
    Conversation(JournalSourceClaim<String, PersonalSourceRef>),
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct ResponsePage<'a> {
    ok: bool,
    world_id: &'a str,
    generation: &'a str,
    entries: Vec<Recollection<'a>>,
    next: Option<String>,
    scan_limited: bool,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Recollection<'a> {
    id: &'a str,
    source_kind: PersonalSourceKind,
    fidelity: &'static str,
    time: f64,
    text: JsText,
    #[serde(skip_serializing_if = "Option::is_none")]
    journal_source: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    speech: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    selected: Option<bool>,
    #[serde(skip_serializing_if = "Option::is_none")]
    spoken_clock_reading: Option<f64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    spoken_clock_through: Option<f64>,
}

pub(super) async fn recollections(State(state): State<PlayerRoutes>, request: Request) -> Response {
    let Ok(_slot) = state.capacity.try_acquire() else {
        return busy();
    };
    let (parts, body) = request.into_parts();
    let selected = match scope(&state.authority, &parts.headers, None).await {
        Ok(selected) => Arc::new(selected),
        Err(error) => return access_failure(error),
    };
    let (request, _custody): (RequestPage, _) =
        match json(&parts.headers, body, state.game.host.budget()).await {
            Ok(value) => value,
            Err(error) => return error,
        };
    if !is_safe_record_id(&request.actor_id)
        || request
            .cursor
            .as_ref()
            .is_some_and(|value| value.encode_utf16().count() > 2048)
    {
        return changed();
    }
    let creator_route = parts.uri.path() == "/api/god/memories";
    if !creator_route && request.actor_id != selected.scope.actor_id {
        return access_failure(AccessError::Forbidden);
    }
    if request.journal_link.is_some() || request.conversation_source.is_some() {
        if creator_route
            || request.recent
            || request.thoughts
            || request.speech_only
            || request.cursor.is_some()
            || request.query.is_some()
        {
            return request_error();
        }
        let detail = match (request.journal_link, request.conversation_source.as_deref()) {
            (Some(link), None)
                if is_safe_record_id(&link.id)
                    && link.revision <= openlegend_simulation::identity::MAX_SAFE_INTEGER =>
            {
                MemoryDetail::Linked(link)
            }
            (None, Some(token)) => match state.references.open_journal_source(token) {
                Some(claim) => MemoryDetail::Conversation(claim),
                None => return changed(),
            },
            _ => return request_error(),
        };
        let detail = Arc::new(detail);
        for _ in 0..2 {
            match source_page(&state, &selected, &request.actor_id, detail.clone()).await {
                Ok(PlayerDisclosure::Published(bytes)) => {
                    return json_response(StatusCode::OK, bytes);
                }
                Ok(PlayerDisclosure::Busy | PlayerDisclosure::Changed)
                | Err(WorldError::Storage(StoreError::StaleCut)) => (),
                Ok(PlayerDisclosure::Unchanged) | Err(WorldError::ProjectionChanged) => break,
                Err(error) => return failed(error),
            }
        }
        return changed();
    }

    if request.speech_only && (request.recent || request.thoughts) {
        return request_error();
    }
    if request.recent {
        return recent::page(&state, &selected, &request, creator_route).await;
    }
    for _ in 0..2 {
        let search = match terms(&state, request.query.as_deref(), 200) {
            Ok(value) => value,
            Err(error) => return error,
        };
        match publish(&state, &selected, &request, search).await {
            Ok(PlayerDisclosure::Published(bytes)) => return json_response(StatusCode::OK, bytes),
            Ok(PlayerDisclosure::Busy | PlayerDisclosure::Changed)
            | Err(WorldError::Storage(StoreError::StaleCut)) => (),
            Ok(PlayerDisclosure::Unchanged) | Err(WorldError::ProjectionChanged) => break,
            Err(error) => return failed(error),
        }
    }
    changed()
}

async fn source_page(
    state: &PlayerRoutes,
    scope: &Arc<AuthorizedScope>,
    actor: &str,
    detail: Arc<MemoryDetail>,
) -> Result<PlayerDisclosure, WorldError> {
    let world = &state.game.world;
    let budget = state.game.host.budget();
    let key = scope.scope.key().map_err(|_| StoreError::InvalidRecord)?;
    let capture = detail.clone();
    let (selected, cut, reference) = world
        .capture_recollections_with(
            state.authority.clone(),
            scope.clone(),
            actor.to_owned(),
            move |session, permit| match capture.as_ref() {
                MemoryDetail::Linked(link) => session
                    .with_player_journal_source(
                        &permit.account_id,
                        &permit.actor_id,
                        &link.id,
                        link.revision,
                        link.index,
                        Clone::clone,
                    )?
                    .ok_or(WorldError::ProjectionChanged),
                MemoryDetail::Conversation(claim) => Ok(claim.source.clone()),
            },
        )
        .await?;
    let life = selected.physical_life();
    let conversation = matches!(detail.as_ref(), MemoryDetail::Conversation(_));
    let page = match detail.as_ref() {
        MemoryDetail::Conversation(claim) => {
            if claim.scope != key
                || claim.generation != cut.generation
                || claim.life != life
                || claim.privacy_revision != cut.privacy_revision
                || !reference.validate()
            {
                return Err(WorldError::ProjectionChanged);
            }
            state
                .game
                .store
                .browse_remembered_turns(cut.clone(), reference.clone())
                .await?
        }
        MemoryDetail::Linked(_) => MemoryPage {
            references: vec![reference.clone()],
            next: None,
            scan_limited: false,
            custody: budget
                .reserve(512 + reference.id.len() + reference.revision.len())
                .map_err(|_| StoreError::Capacity)?,
        },
    };
    let _proofs = budget
        .reserve(
            512 + page
                .references
                .iter()
                .map(|proof| {
                    std::mem::size_of::<PersonalSourceRef>() + proof.id.len() + proof.revision.len()
                })
                .sum::<usize>(),
        )
        .map_err(|_| StoreError::Capacity)?;
    let proofs = page.references.clone();
    let selected = world
        .admit_recollections(state.game.clone(), selected, page)
        .await?;
    world
        .disclose_personal_sources(
            &state.authority,
            &selected,
            &proofs,
            |session, permit| match detail.as_ref() {
                MemoryDetail::Linked(link) => Ok(session.with_player_journal_source(
                    &permit.account_id,
                    &permit.actor_id,
                    &link.id,
                    link.revision,
                    link.index,
                    |current| current == &reference,
                )? == Some(true)),
                MemoryDetail::Conversation(_) => Ok(true),
            },
            |budget| {
                selected.sources().with_personal_sources(|sources| {
                    let mut text_custody =
                        budget.reserve(2048).map_err(|_| StoreError::Capacity)?;
                    let mut entries = Vec::with_capacity(proofs.len());
                    for (_, source, payload) in sources {
                        let position = proofs
                            .iter()
                            .position(|value| value == source)
                            .ok_or(WorldError::ProjectionChanged)?;
                        text_custody
                            .resize(
                                text_custody.bytes()
                                    + json_tree_allocation_bound(payload)
                                        .ok_or(StoreError::Capacity)?
                                    + 2048,
                            )
                            .map_err(|_| StoreError::Capacity)?;
                        let mut memory = entry(source, payload, true)?;
                        memory.selected = conversation.then_some(source == &reference);
                        memory.journal_source =
                            state.references.seal_journal_source(&JournalSourceClaim {
                                scope: &key,
                                generation: &cut.generation,
                                life,
                                privacy_revision: cut.privacy_revision,
                                source,
                            });
                        entries.push((position, memory));
                    }
                    if entries.len() != proofs.len() {
                        return Err(WorldError::ProjectionChanged);
                    }
                    entries.sort_unstable_by_key(|(position, _)| *position);
                    wire::encode(
                        &ResponsePage {
                            ok: true,
                            world_id: &cut.world,
                            generation: &cut.generation,
                            entries: entries.into_iter().map(|(_, memory)| memory).collect(),
                            next: None,
                            scan_limited: false,
                        },
                        b"",
                        b"",
                        budget,
                    )
                    .map_err(WorldError::Wire)
                })?
            },
        )
        .await
}

async fn publish(
    state: &PlayerRoutes,
    scope: &Arc<AuthorizedScope>,
    request: &RequestPage,
    search: Option<MemorySearch>,
) -> Result<PlayerDisclosure, WorldError> {
    let world = &state.game.world;
    let budget = state.game.host.budget();
    let _request = budget.reserve(4096).map_err(|_| StoreError::Capacity)?;
    let (selected, cut) = world
        .capture_recollections(
            state.authority.clone(),
            scope.clone(),
            request.actor_id.clone(),
        )
        .await?;
    let key = scope
        .scope
        .key()
        .map_err(|_| WorldError::ProjectionChanged)?;
    let fence = sha256_hex(
        json_record(&(
            &key,
            &cut.generation,
            &cut.actor,
            cut.privacy_revision,
            search.as_ref().map_or(&[][..], |query| &query.words),
            request.thoughts,
            request.speech_only,
        ))
        .map_err(|_| StoreError::InvalidRecord)?
        .as_bytes(),
    );
    let before = request
        .cursor
        .as_deref()
        .map(|cursor| {
            let (expected, raw) = cursor
                .split_once('.')
                .ok_or(WorldError::ProjectionChanged)?;
            if expected != fence {
                return Err(WorldError::ProjectionChanged);
            }
            let position: MemoryPosition =
                serde_json::from_str(raw).map_err(|_| WorldError::ProjectionChanged)?;
            if !position.at.is_finite() || !is_safe_record_id(&position.id) {
                return Err(WorldError::ProjectionChanged);
            }
            Ok(position)
        })
        .transpose()?;
    let mut page = state
        .game
        .store
        .browse_recollections(
            cut.clone(),
            before,
            search,
            request.thoughts,
            request.speech_only,
        )
        .await?;
    let next = page.next.take();
    let life = selected.physical_life();
    let scan_limited = page.scan_limited;
    let expected = page.references.len();
    let selected = world
        .admit_recollections(state.game.clone(), selected, page)
        .await?;
    world
        .disclose_private_history(&state.authority, &selected, |budget| {
            selected.sources().with_personal_sources(|sources| {
                let mut text_custody = budget.reserve(4096).map_err(|_| StoreError::Capacity)?;
                let mut entries = Vec::with_capacity(expected);
                for (_, source, payload) in sources {
                    let bytes = json_tree_allocation_bound(payload).ok_or(StoreError::Capacity)?;
                    text_custody
                        .resize(text_custody.bytes() + bytes)
                        .map_err(|_| StoreError::Capacity)?;
                    let mut memory = entry(source, payload, false)?;
                    if cut.actor == scope.scope.actor_id && scope.scope.embodied() {
                        text_custody
                            .resize(text_custody.bytes() + 2048)
                            .map_err(|_| StoreError::Capacity)?;
                        memory.journal_source =
                            state.references.seal_journal_source(&JournalSourceClaim {
                                scope: &key,
                                generation: &cut.generation,
                                life,
                                privacy_revision: cut.privacy_revision,
                                source,
                            });
                    }
                    entries.push(memory);
                }
                if entries.len() != expected {
                    return Err(StoreError::StaleCut.into());
                }
                entries.reverse();
                let next = next
                    .as_ref()
                    .map(|position| json_record(position).map(|body| format!("{fence}.{body}")))
                    .transpose()
                    .map_err(|_| StoreError::InvalidRecord)?;
                wire::encode(
                    &ResponsePage {
                        ok: true,
                        world_id: &cut.world,
                        generation: &cut.generation,
                        entries,
                        next,
                        scan_limited,
                    },
                    b"",
                    b"",
                    budget,
                )
                .map_err(WorldError::Wire)
            })?
        })
        .await
}

fn entry<'a>(
    source: &'a PersonalSourceRef,
    payload: &str,
    detail: bool,
) -> Result<Recollection<'a>, StoreError> {
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase")]
    struct EventData {
        spoken_clock_reading: Option<EventScalar>,
        spoken_clock_through: Option<EventScalar>,
    }
    impl EventData {
        fn clock_reading(self) -> Option<(f64, Option<f64>)> {
            let EventScalar::Number(from) = self.spoken_clock_reading? else {
                return None;
            };
            if !from.is_finite() {
                return None;
            }
            let through = match self.spoken_clock_through {
                Some(EventScalar::Number(through)) if through.is_finite() && through > from => {
                    Some(through)
                }
                _ => None,
            };
            Some((from, through))
        }
    }
    #[derive(Deserialize)]
    struct ReceivedSpeech {
        perception: SpeechPerception,
        intelligibility: Intelligibility,
    }
    #[derive(Deserialize)]
    #[serde(rename_all = "camelCase")]
    struct Awareness {
        at: f64,
        modality: String,
        text: NativeText,
        speech: Option<ReceivedSpeech>,
        event_data: Option<EventData>,
    }
    #[derive(Deserialize)]
    struct Memory {
        at: f64,
        kind: String,
        source: String,
        summary: JsText,
    }
    #[derive(Deserialize)]
    struct Summary {
        to: f64,
        text: JsText,
    }
    let invalid = |_| StoreError::InvalidRecord;
    let (time, fidelity, mut text, summary, speech, clock_reading) = match source.kind {
        PersonalSourceKind::Awareness => {
            let value: Awareness = serde_json::from_str(payload).map_err(invalid)?;
            let speech = value
                .speech
                .is_some_and(|speech| speech.intelligibility.has_received_words(speech.perception));
            let reading = if detail && speech {
                value.event_data.and_then(EventData::clock_reading)
            } else {
                None
            };
            (
                value.at,
                "exact",
                JsText::from(format!("[{}] ", value.modality)),
                native_text(&value.text),
                speech,
                reading,
            )
        }
        PersonalSourceKind::Memory => {
            let value: Memory = serde_json::from_str(payload).map_err(invalid)?;
            let impression = value.kind == "impression";
            (
                value.at,
                if impression { "impression" } else { "exact" },
                JsText::from(format!(
                    "[{}{}] ",
                    if impression {
                        "remembered impression; "
                    } else {
                        ""
                    },
                    value.source
                )),
                value.summary,
                false,
                None,
            )
        }
        PersonalSourceKind::Summary => {
            let value: Summary = serde_json::from_str(payload).map_err(invalid)?;
            (
                value.to,
                "exact",
                JsText::from("[inferred] Summary of remembered experience: "),
                value.text,
                false,
                None,
            )
        }
    };
    if !time.is_finite() {
        return Err(StoreError::InvalidRecord);
    }
    text.push_text(&summary);
    Ok(Recollection {
        id: &source.id,
        source_kind: source.kind,
        fidelity,
        time,
        text,
        journal_source: None,
        speech: speech.then_some(true),
        selected: None,
        spoken_clock_reading: clock_reading.map(|(from, _)| from),
        spoken_clock_through: clock_reading.and_then(|(_, through)| through),
    })
}

pub(super) fn terms(
    state: &PlayerRoutes,
    query: Option<&str>,
    maximum: usize,
) -> Result<Option<MemorySearch>, Response> {
    let Some(query) = query else {
        return Ok(None);
    };
    if query.encode_utf16().count() > maximum {
        return Err(refusal(
            StatusCode::BAD_REQUEST,
            "history-search",
            &format!("Search with at most {maximum} characters."),
        ));
    }
    let query = js_trim(query);
    if query.is_empty() {
        return Ok(None);
    }
    let language = state.game.language().ok_or_else(busy)?.clone();
    let budget = state.game.host.budget();
    let custody = budget.reserve(2048 + query.len() * 4).map_err(|_| busy())?;
    let mut words = Vec::new();
    let mut excessive = false;
    language
        .search_words(&JsText::from(query), budget, |word| {
            if word.chars().count() > 64 {
                excessive = true;
            } else if words.len() <= 8 && !words.iter().any(|stored| stored == word) {
                words.push(word.to_owned());
            }
        })
        .map_err(|error| failed(WorldError::Language(error)))?;
    if excessive || words.len() > 8 {
        return Err(refusal(
            StatusCode::BAD_REQUEST,
            "history-search",
            "Search with up to 8 words of at most 64 characters each.",
        ));
    }
    if words.is_empty() {
        return Err(refusal(
            StatusCode::BAD_REQUEST,
            "history-search",
            "Search needs at least one letter or number.",
        ));
    }
    Ok(Some(MemorySearch {
        words,
        language,
        _custody: custody,
    }))
}

fn changed() -> Response {
    refusal(
        StatusCode::CONFLICT,
        "history-changed",
        "Memories changed. Browse or search again.",
    )
}
