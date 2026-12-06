use super::*;

/// Publish at most one body fact from the episodes first seen in this cut.
/// The onset owns the original broad body sample even when detail was refined
/// later in the same cut. An old roster entry or a restored gap has no onset here.
pub(super) fn publish(
    core: &mut CoreMutation<'_>,
    observer: &ObserverLife,
    eligible: &IndexSet<String>,
    onsets: &[usize],
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    if onsets.is_empty() {
        return Ok(());
    }
    let actor = &observer.actor_id;
    let Some((predicate, started, deadline)) =
        crate::plans::visual_monitor::active(core.state, actor)?
    else {
        return Ok(());
    };
    let Some(scope) = CurrentBodyReadScope::prepare(
        &core.state.reception,
        &core.state.physical.entities,
        &core.state.installed,
        &core.state.experience,
        &crate::worlds::InstalledEvidenceMeaning,
        actor,
    )?
    else {
        return Ok(());
    };
    for &index in onsets {
        let id = eligible.get_index(index).ok_or_else(invalid)?;
        let Some(onset) = scope.observed(id, "detected")? else {
            continue;
        };
        let original = onset.original_source;
        let Some(ReceivedValueFragment::Header(header)) = scope.value(&original.header_ref) else {
            return Err(invalid());
        };
        let header = &header.header;
        if header.observer != *observer
            || header.modality != Modality::Sight
            || header.channel.as_ref() != Some(&onset.grant.channel)
            || !matches!(&original.origin, ObservationOrigin::Exposure { detector_id, source: None, .. }
                if detector_id == &header.detector.id)
        {
            continue;
        }
        let Some((position, member)) = original.facets.iter().enumerate().find(|(_, facet)| {
            facet.value.kind == "body"
                && facet.role.unwrap_or(FacetRole::Direct) == FacetRole::Direct
        }) else {
            continue;
        };
        let acquired = member.acquired_at.unwrap_or(header.acquired_at);
        if !(started < acquired && acquired < deadline) {
            continue;
        }
        let Some(ReceivedValueFragment::Body(body)) = scope.value(&member.value.reference) else {
            return Err(invalid());
        };
        if !predicate.matches(&body.body.kind, body.body.subtype.as_deref()) {
            continue;
        }
        let Some(body) = scope.native_body(id)? else {
            continue;
        };
        if body.grant.exposure != onset.grant.exposure {
            continue;
        }
        let ordinal = member.ordinal.unwrap_or(position as u64);
        let _storage = budget.reserve(
            heap_sum([
                size_of::<ObservationFactKey>(),
                actor.len(),
                original
                    .id
                    .len()
                    .checked_mul(7)
                    .ok_or(ExecutionError::Capacity)?,
                64,
            ])
            .ok_or(ExecutionError::Capacity)?,
        )?;
        if let Some(account) = core.state.experience.actor(actor) {
            let privacy = &account.privacy;
            if privacy.revoked(id)
                || privacy.revoked(&body.field.id)
                || privacy.revoked(&original.id)
                || privacy.revoked(&crate::experience::personal_fact_alias(
                    &original.id,
                    ordinal,
                )?)
            {
                continue;
            }
        }
        let source = ObservationFactKey {
            source: EvidenceSource {
                family: EvidenceFamily::NativeExposure,
                id: original.id.clone(),
                revision: SourceRevision::Number(original.revision),
                observer: observer.clone(),
            },
            ordinal,
        };
        return crate::plans::visual_monitor::matched(core, actor, source, acquired);
    }
    Ok(())
}
