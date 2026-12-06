//! Creator-only, actor-scoped continuity with exact durable experiences and
//! personal intentions. The synchronous response uses the native fence.
use super::*;
use crate::player_http::journal::JournalGoal;
use openlegend_simulation::{
    activity::RuntimeInspectedSkill,
    encoding::json_tree_allocation_bound,
    experience::{PersonalSourceKind, PersonalSourceRef},
    narration::{NativeText, native_text},
    runtime::RuntimeCreatorMind,
};

pub(super) async fn inspect(
    state: &PlayerRoutes,
    scope: &Arc<AuthorizedScope>,
    actor: &str,
    edit: Option<&EditOutcome>,
) -> Response {
    for _ in 0..2 {
        match read(state, scope, actor, edit).await {
            Ok(PlayerDisclosure::Published(bytes)) => return json_response(StatusCode::OK, bytes),
            Ok(PlayerDisclosure::Changed | PlayerDisclosure::Busy)
            | Err(WorldError::Storage(StoreError::StaleCut)) => (),
            Ok(_) | Err(WorldError::ProjectionChanged) => break,
            Err(error) => return failed(error),
        }
    }
    refusal(
        StatusCode::CONFLICT,
        "mind-changed",
        "Private mind changed. Refresh to continue.",
    )
}

async fn read(
    state: &PlayerRoutes,
    scope: &Arc<AuthorizedScope>,
    actor: &str,
    edit: Option<&EditOutcome>,
) -> Result<PlayerDisclosure, WorldError> {
    let language = state.game.language().ok_or(StoreError::InvalidRecord)?;
    let world = &state.game.world;
    let (history, cut) = world
        .capture_recollections(state.authority.clone(), scope.clone(), actor.to_owned())
        .await?;
    let product = state.game.store.inspect_mind_rows(cut).await?;
    let experience_count = product.memories.references.len();
    let history = world
        .admit_recollections(state.game.clone(), history, product.memories)
        .await?;
    let key = scope.scope.key().map_err(|_| StoreError::InvalidRecord)?;
    world
        .disclose_private_notes(&state.authority, scope, actor, |session, budget, _| {
            session
                .with_creator_mind(
                    history.sources(),
                    &key,
                    |text| {
                        language
                            .maintenance_words(&[text], budget)
                            .map(|words| words <= 20)
                            .map_err(RuntimeError::application_refused)
                    },
                    |mind| {
                        history.sources().with_personal_sources(|sources| {
                            encode(
                                mind,
                                &product.recipes,
                                experience_count,
                                sources,
                                language,
                                budget,
                                edit,
                            )
                        })?
                    },
                )?
                .ok_or(WorldError::ProjectionChanged)?
        })
        .await
}

#[derive(Serialize)]
struct Experience<'a> {
    id: &'a str,
    text: JsText,
    at: f64,
    kind: String,
    source: String,
}

struct Skills<'a>(&'a [RuntimeInspectedSkill], &'a [RuntimeInspectedSkill]);
impl Serialize for Skills<'_> {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.collect_seq(self.0.iter().chain(self.1))
    }
}

fn encode<'a>(
    mind: RuntimeCreatorMind<'a>,
    recipes: &[RuntimeInspectedSkill],
    experience_count: usize,
    sources: &mut dyn Iterator<Item = (usize, &'a PersonalSourceRef, &'a str)>,
    language: &LanguageProvider,
    budget: &ByteBudget,
    edit: Option<&EditOutcome>,
) -> Result<Bytes, WorldError> {
    let mut custody = budget
        .reserve(4096 + experience_count * 256 + mind.goals.len() * std::mem::size_of::<JournalGoal>())
        .map_err(|_| StoreError::Capacity)?;
    let mut experiences = Vec::with_capacity(experience_count);
    for (_, source, payload) in sources {
        let bound = json_tree_allocation_bound(payload).ok_or(StoreError::Capacity)?;
        custody
            .resize(custody.bytes() + bound)
            .map_err(|_| StoreError::Capacity)?;
        experiences.push(experience(source, payload)?);
    }
    if experiences.len() != experience_count {
        return Err(StoreError::StaleCut.into());
    }
    experiences.sort_by(|a, b| a.at.total_cmp(&b.at));
    let notes = mind.notes();
    let (accepted_text, _text) = accepted_text(&notes.files, Some(language), budget)?;
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Mind<'a> {
        #[serde(flatten)]
        native: &'a RuntimeCreatorMind<'a>,
        #[serde(skip_serializing_if = "Option::is_none")]
        accepted_text: Option<JsText>,
        experiences: Vec<Experience<'a>>,
        goals: Vec<JournalGoal<'a>>,
        skills: Skills<'a>,
        continuity: Continuity<'a>,
    }
    #[derive(Serialize)]
    struct Response<'a> {
        ok: bool,
        #[serde(skip_serializing_if = "Option::is_none")]
        code: Option<&'a str>,
        #[serde(skip_serializing_if = "Option::is_none")]
        message: Option<&'a JsText>,
        mind: Mind<'a>,
    }
    wire::encode(
        &Response {
            ok: true,
            code: edit.map(|outcome| outcome.code.as_str()),
            message: edit.map(|outcome| &outcome.message),
            mind: Mind {
                native: &mind,
                accepted_text,
                experiences,
                goals: mind.goals.iter().map(JournalGoal::from).collect(),
                skills: Skills(&mind.skills, recipes),
                continuity: Continuity {
                    cursor: continuation(notes)?,
                    appraisals: &notes.appraisals,
                },
            },
        },
        b"",
        b"",
        budget,
    )
    .map_err(WorldError::Wire)
}

fn experience<'a>(
    source: &'a PersonalSourceRef,
    payload: &str,
) -> Result<Experience<'a>, StoreError> {
    #[derive(Deserialize)]
    struct Heard {
        at: f64,
        modality: String,
        text: NativeText,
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
    let (at, kind, means, text) = match source.kind {
        PersonalSourceKind::Awareness => {
            let value: Heard = serde_json::from_str(payload).map_err(invalid)?;
            (
                value.at,
                "episode".into(),
                value.modality,
                native_text(&value.text),
            )
        }
        PersonalSourceKind::Memory => {
            let value: Memory = serde_json::from_str(payload).map_err(invalid)?;
            (
                value.at,
                value.kind,
                value.source,
                value.summary,
            )
        }
        PersonalSourceKind::Summary => {
            let value: Summary = serde_json::from_str(payload).map_err(invalid)?;
            let mut text = JsText::from("Summary of remembered experience: ");
            text.push_text(&value.text);
            (
                value.to,
                "reflection".into(),
                "inferred".into(),
                text,
            )
        }
    };
    Ok(Experience {
        id: &source.id,
        text,
        at,
        kind,
        source: means,
    })
}
