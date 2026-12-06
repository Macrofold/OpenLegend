//! Read the actual attention owner using the same candidate computation as
//! selection. Presentation never acknowledges those candidates or renews them.

use super::*;
use crate::encoding::json_record_len;
use crate::host::{ByteBudget, ByteReservation};
use serde::Serialize;

/// These exact same presentations feed the read's JSON and its opaque response
/// ticket. Formatting never reconstructs an acknowledgment from an encoded row.
pub(crate) struct CapturedAttentionPresentations {
    pub(crate) entries: Vec<AttentionPresentation>,
    // Only selected body observations need this private join with the offered
    // scene. It is not part of the acknowledgment or bridge representation.
    pub(crate) body_sources: Vec<(usize, String, String)>,
    _storage: ByteReservation,
}
pub(crate) struct CapturedAttentionRead {
    pub(crate) bridge: Option<AttentionBridgeRead>,
    pub(crate) has_unpresented_description: bool,
    pub(crate) cue_inputs_token: String,
    pub(crate) semantic_causes: CapturedSemanticCauses,
    _storage: ByteReservation,
}
#[derive(Clone, Copy)]
pub(crate) enum AttentionReadProduct {
    Cues,
    Schedule,
    Bridge,
}
pub(crate) struct AttentionBridgeRead {
    pub(crate) json: String,
    pub(crate) presentations: CapturedAttentionPresentations,
    _storage: ByteReservation,
}
/// Native-origin scheduling causes retain their actual source roster. Model
/// output and copied JSON cannot create one for a response acknowledgment.
pub(crate) struct CapturedSemanticCauses {
    values: Vec<crate::response::ResponseSemanticCause>,
    relations: Vec<CapturedRelationNotice>,
    _storage: ByteReservation,
}

/// What the exact latch established at entry. Track identities are only for
/// joining with already permitted bodies in the eventual decision cut.
pub(crate) struct CapturedRelationNotice {
    pub family: AttentionRelationFamily,
    pub at: f64,
    pub anchor_track: Option<String>,
    pub other_body_track: Option<String>,
}
impl HeapBytes for CapturedRelationNotice {
    fn heap_bytes(&self) -> Option<usize> {
        heap_sum([
            self.anchor_track.heap_bytes()?,
            self.other_body_track.heap_bytes()?,
        ])
    }
}

impl CapturedSemanticCauses {
    pub(crate) fn values(&self) -> &[crate::response::ResponseSemanticCause] {
        &self.values
    }

    pub(crate) fn relation(&self, ordinal: usize) -> Option<&CapturedRelationNotice> {
        self.relations.get(ordinal)
    }

    pub(crate) fn copy_all(
        &self,
        budget: &ByteBudget,
    ) -> Result<
        (Vec<crate::response::ResponseSemanticCause>, ByteReservation),
        crate::execution::ExecutionError,
    > {
        let bytes = self.values.iter().try_fold(
            self.values
                .len()
                .checked_mul(size_of::<crate::response::ResponseSemanticCause>())
                .ok_or(crate::execution::ExecutionError::Capacity)?,
            |n, value| {
                n.checked_add(value.key.len())
                    .and_then(|n| n.checked_add(value.qualitative_revision.len()))
                    .ok_or(crate::execution::ExecutionError::Capacity)
            },
        )?;
        let storage = budget.reserve(bytes)?;
        Ok((self.values.clone(), storage))
    }
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Cue<'a> {
    id: String,
    anchor_key: &'a str,
    source_id: &'a str,
    description_revision: &'a str,
    #[serde(skip_serializing_if = "Option::is_none")]
    subject: Option<&'a ObserverSubject>,
    family: AttentionRelationFamily,
    generation: u64,
    proof: &'a [ObservationFactKey],
    at: f64,
    #[serde(skip)]
    anchor_track: Option<&'a str>,
    #[serde(skip)]
    other_body_track: Option<&'a str>,
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Product<'a> {
    entries: &'a [AttentionEntry],
    candidates: &'a IndexMap<String, AttentionCandidate>,
    presentations: &'a [AttentionPresentation],
    cues: &'a [Cue<'a>],
}

fn active_cue(latch: &AttentionRelationLatch) -> Option<(&[ObservationFactKey], f64)> {
    if !latch.active {
        return None;
    }
    latch.entry_proof.as_deref().zip(latch.entered_at)
}

/// Cue reads only resolve the anchors their latches reference. Discovery and
/// presentations need every currently permitted candidate, including new ones.
fn attention_inputs<'a>(
    state: &'a crate::simulation::SimulationState,
    observer: &str,
    output: AttentionReadProduct,
    scratch: &mut CurrentJournal,
) -> Result<
    (
        Option<&'a AttentionState>,
        IndexMap<String, AttentionCandidate>,
    ),
    crate::execution::ExecutionError,
> {
    let attention = owner(&state.reception, observer).and_then(|owner| owner.attention.as_ref());
    let candidates = if let Some(attention) = attention {
        let mut anchors = Vec::new();
        let keys = if matches!(output, AttentionReadProduct::Cues) {
            let eligible = attention.latches.values().filter_map(|latch| {
                (latch.anchor_key != SELF_RELATION_KEY && active_cue(latch).is_some())
                    .then_some(latch.anchor_key.as_str())
            });
            let count = eligible.clone().count();
            if count == 0 {
                return Ok((Some(attention), IndexMap::new()));
            }
            scratch.reserve_growth(count.checked_mul(size_of::<&str>()).ok_or_else(capacity)?)?;
            anchors.try_reserve_exact(count).map_err(|_| capacity())?;
            anchors.extend(eligible);
            anchors.sort_unstable();
            anchors.dedup();
            Some(anchors.as_slice())
        } else {
            None
        };
        build_candidates(
            &state.physical,
            &state.reception,
            &state.installed,
            &state.experience,
            observer,
            attention,
            keys,
            scratch,
        )?
    } else {
        IndexMap::new()
    };
    Ok((attention, candidates))
}

pub(crate) fn capture_attention_presentations(
    state: &crate::simulation::SimulationState,
    observer: &str,
    budget: &ByteBudget,
) -> Result<CapturedAttentionPresentations, crate::execution::ExecutionError> {
    let mut scratch = CurrentJournal::new(budget)?;
    let (attention, candidates) =
        attention_inputs(state, observer, AttentionReadProduct::Bridge, &mut scratch)?;
    prepare_presentations(
        state,
        observer,
        attention,
        &candidates,
        true,
        budget,
        &mut scratch,
    )
}

fn prepare_presentations(
    state: &crate::simulation::SimulationState,
    observer: &str,
    attention: Option<&AttentionState>,
    candidates: &IndexMap<String, AttentionCandidate>,
    label_bodies: bool,
    budget: &ByteBudget,
    scratch: &mut CurrentJournal,
) -> Result<CapturedAttentionPresentations, crate::execution::ExecutionError> {
    let body_limit = attention.filter(|_| label_bodies).map_or(0, |attention| attention.entries.len());
    let presentation_bytes = candidates.iter().try_fold(
        heap_sum([
            candidates.len().checked_mul(size_of::<AttentionPresentation>()).ok_or_else(capacity)?,
            body_limit.checked_mul(size_of::<(usize, String, String)>()).ok_or_else(capacity)?,
        ]).ok_or_else(capacity)?,
        |n, (key, candidate)| {
            heap_sum([
                n,
                key.len(),
                candidate.description_revision.len(),
                candidate.change_revision.len(),
            ])
            .ok_or_else(capacity)
        },
    )?;
    let mut presentation_storage = budget.reserve(presentation_bytes)?;
    let mut presentations = Vec::new();
    let mut body_sources = Vec::new();
    presentations
        .try_reserve_exact(candidates.len())
        .map_err(|_| capacity())?;
    body_sources.try_reserve_exact(body_limit).map_err(|_| capacity())?;
    let scope = CurrentBodyReadScope::prepare(
        &state.reception,
        &state.physical.entities,
        &state.installed,
        &state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        observer,
    )?;
    for (key, candidate) in candidates {
        let scope = scope.as_ref().ok_or_else(invalid)?;
        let body = scope
            .attention_source(
                &candidate.annotation.source_id,
                &candidate.annotation.lease_id,
            )?
            .ok_or_else(invalid)?;
        // A scoped point can own its support ID. Fund that exact clone before
        // transferring it into the detached presentation alongside its strings.
        let point = current_point(
            scope,
            &candidate.annotation.source_id,
            CurrentFacetSelector {
                channel: Some(&body.grant.channel),
                ..Default::default()
            },
            scratch,
        )?;
        let selected = attention
            .is_some_and(|attention| attention.entries.iter().any(|entry| &entry.key == key));
        let body_source = (label_bodies && selected && body.field.value.kind == "body")
            .then_some((candidate.annotation.source_id.as_str(), body.field.id.as_str()));
        let (source_bytes, lease_bytes) = body_source.map_or((0, 0), |(source, lease)| (source.len(), lease.len()));
        presentation_storage.resize(
            presentation_storage
                .bytes()
                .checked_add(heap_sum([source_bytes, lease_bytes, point.heap_bytes().ok_or_else(capacity)?])
                    .ok_or_else(capacity)?)
                .ok_or_else(capacity)?,
        )?;
        if let Some((source, lease)) = body_source {
            body_sources.push((presentations.len(), source.to_owned(), lease.to_owned()));
        }
        presentations.push(AttentionPresentation {
            key: key.clone(),
            selected,
            description_revision: candidate.description_revision.clone(),
            change_revision: candidate.change_revision.clone(),
            // Source presentation selects the channel without narrowing the
            // exposure; an ambiguous current location therefore stays absent.
            point,
        });
    }
    Ok(CapturedAttentionPresentations {
        entries: presentations,
        body_sources,
        _storage: presentation_storage,
    })
}

/// Prepare current causes and their exact scheduling witness. The scheduler
/// needs only a discovery flag. The actual bridge projects and encodes the view.
pub(crate) fn capture_attention_read(
    state: &crate::simulation::SimulationState,
    observer: &str,
    budget: &ByteBudget,
    output: AttentionReadProduct,
) -> Result<CapturedAttentionRead, crate::execution::ExecutionError> {
    let mut scratch = CurrentJournal::new(budget)?;
    let (attention, candidates) = attention_inputs(state, observer, output, &mut scratch)?;
    let latches = attention.map_or(0, |state| state.latches.len());
    scratch.reserve_growth(
        latches
            .checked_mul(size_of::<Cue<'_>>())
            .ok_or_else(capacity)?,
    )?;
    let mut cues = Vec::new();
    cues.try_reserve_exact(latches).map_err(|_| capacity())?;
    let life = owner(&state.reception, observer).map_or(0, |owner| owner.life);
    scratch.reserve_growth(64)?;
    let self_revision = self_relation_revision(life)?;
    if let Some(attention) = attention {
        let mut ordered: Vec<_> = Vec::new();
        scratch.reserve_growth(
            latches
                .checked_mul(size_of::<(&String, &AttentionRelationLatch)>())
                .ok_or_else(capacity)?,
        )?;
        ordered.try_reserve_exact(latches).map_err(|_| capacity())?;
        ordered.extend(attention.latches.iter());
        ordered.sort_by(|(a, _), (b, _)| crate::encoding::js_property_cmp(a, b));
        for (key, latch) in ordered {
            let Some((proof, at)) = active_cue(latch) else {
                continue;
            };
            let (source_id, description_revision, subject, anchor_track) =
                if latch.anchor_key == SELF_RELATION_KEY {
                    (observer, self_revision.as_str(), None, None)
                } else if let Some(candidate) = candidates.get(&latch.anchor_key) {
                    (
                        candidate.annotation.source_id.as_str(),
                        candidate.description_revision.as_str(),
                        candidate.subject.as_ref(),
                        Some(candidate.annotation.exposure.track.as_str()),
                    )
                } else {
                    continue;
                };
            scratch.reserve_growth(
                key.len()
                    .checked_mul(6)
                    .and_then(|n| n.checked_add(64))
                    .ok_or_else(capacity)?,
            )?;
            cues.push(Cue {
                id: json_record(&(key, latch.generation)).map_err(|_| invalid())?,
                anchor_key: &latch.anchor_key,
                source_id,
                description_revision,
                subject,
                family: latch.family,
                generation: latch.generation,
                proof,
                at,
                anchor_track,
                other_body_track: (latch.family == AttentionRelationFamily::ClosingBody)
                    .then_some(latch.witness_id.as_deref())
                    .flatten(),
            });
        }
    }
    struct CueInputs<'a>(&'a [Cue<'a>]);
    impl serde::Serialize for CueInputs<'_> {
        fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
            use serde::ser::SerializeSeq;
            let mut out = s.serialize_seq(Some(self.0.len()))?;
            for cue in self.0 {
                out.serialize_element(&(&cue.id, cue.description_revision))?;
            }
            out.end()
        }
    }
    let cue_length = json_record_len(&CueInputs(&cues)).map_err(|_| invalid())?;
    scratch.reserve_growth(cue_length.checked_mul(2).ok_or_else(capacity)?)?;
    let cue_json = json_record(&CueInputs(&cues)).map_err(|_| invalid())?;
    let storage = budget.reserve(64).map_err(|_| capacity())?;
    let cue_inputs_token = crate::encoding::sha256_hex(cue_json.as_bytes());
    drop(cue_json);
    let actor = state
        .physical
        .entities
        .get(observer)
        .and_then(|entity| entity.actor.as_ref())
        .ok_or(crate::execution::ExecutionError::MissingActor)?;
    let purpose_bytes = actor
        .agency
        .plan
        .as_ref()
        .map_or(0, |plan| plan.id.len())
        .max(actor.action.as_ref().map_or(0, |action| action.id.len()))
        .checked_mul(6)
        .and_then(|n| n.checked_add(64))
        .ok_or_else(capacity)?;
    let _purpose = budget.reserve(purpose_bytes).map_err(|_| capacity())?;
    let purpose = crate::execution::occupied_purpose(actor)?;
    let schedule = matches!(output, AttentionReadProduct::Schedule);
    let cause_bytes = cues.iter().try_fold(
        cues.len()
            .checked_mul(size_of::<crate::response::ResponseSemanticCause>())
            .ok_or_else(capacity)?,
        |n, cue| {
            heap_sum([
                n,
                cue.anchor_key.len().checked_mul(12).ok_or_else(capacity)?,
                128,
                cue.description_revision.len(),
                if schedule {
                    heap_sum([
                        size_of::<CapturedRelationNotice>(),
                        cue.anchor_track.map_or(0, str::len),
                        cue.other_body_track.map_or(0, str::len),
                    ])
                    .ok_or_else(capacity)?
                } else {
                    0
                },
            ])
            .ok_or_else(capacity)
        },
    )?;
    let mut cause_storage = budget.reserve(cause_bytes).map_err(|_| capacity())?;
    let mut causes = Vec::with_capacity(cues.len());
    let mut relations = Vec::with_capacity(if schedule { cues.len() } else { 0 });
    let severity = state.installed.attention.value().urgent_cue;
    for cue in &cues {
        let key = json_record(&(cue.anchor_key, cue.family)).map_err(|_| invalid())?;
        let resolved = actor.agency.semantic.as_ref().is_some_and(|state| {
            state.resolved.get(&key).is_some_and(|resolved| {
                resolved.interval == state.interval
                    && resolved.purpose == purpose
                    && resolved.qualitative_revision == cue.description_revision
                    && resolved.severity >= severity
            })
        });
        if !resolved {
            if schedule {
                // The relation sidecar has the same ordinals as the opaque
                // acknowledgment, but never travels in its serialized key.
                relations.push(CapturedRelationNotice {
                    family: cue.family,
                    at: cue.at,
                    anchor_track: cue.anchor_track.map(str::to_owned),
                    other_body_track: cue.other_body_track.map(str::to_owned),
                });
            }
            causes.push(crate::response::ResponseSemanticCause {
                key,
                qualitative_revision: cue.description_revision.to_owned(),
                severity,
                generation: cue.generation,
            });
        }
    }
    let retained_bytes = heap_sum([
        causes.heap_bytes().ok_or_else(capacity)?,
        relations.heap_bytes().ok_or_else(capacity)?,
    ])
    .ok_or_else(capacity)?;
    cause_storage.resize(retained_bytes).map_err(|_| capacity())?;
    let has_unpresented_description = schedule
        && candidates.values().any(|candidate| {
            candidate.annotation.presented_description.as_deref()
                != Some(candidate.description_revision.as_str())
        });
    let bridge = if matches!(output, AttentionReadProduct::Bridge) {
        let presentations =
            prepare_presentations(state, observer, attention, &candidates, false, budget, &mut scratch)?;
        let product = Product {
            entries: attention.map_or(&[], |attention| attention.entries.as_slice()),
            candidates: &candidates,
            presentations: &presentations.entries,
            cues: &cues,
        };
        let length = json_record_len(&product).map_err(|_| invalid())?;
        let mut packet = budget.reserve(length.checked_mul(2).ok_or_else(capacity)?)?;
        let json = json_record(&product).map_err(|_| invalid())?;
        packet.resize(json.capacity())?;
        Some(AttentionBridgeRead {
            json,
            presentations,
            _storage: packet,
        })
    } else {
        None
    };
    Ok(CapturedAttentionRead {
        bridge,
        has_unpresented_description,
        cue_inputs_token,
        semantic_causes: CapturedSemanticCauses {
            values: causes,
            relations,
            _storage: cause_storage,
        },
        _storage: storage,
    })
}
