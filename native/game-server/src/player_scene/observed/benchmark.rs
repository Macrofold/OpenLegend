//! Pose-only contacts for the managed visibility benchmark. Keep the real
//! serializer and stream patches, with no usable identity or action handles.
use super::*;
use openlegend_simulation::runtime::benchmark_visibility::Frame;

pub(super) fn contacts(
    frame: &Frame,
    at: f64,
    policy: &ObservedPolicy,
    budget: &ByteBudget,
) -> Result<PreparedContacts, SceneError> {
    // At most 24 slots. Cover each pose and its short synthetic labels.
    let custody = budget.reserve(frame.poses.len() * (size_of::<ObservedEntity>() + 512))?;
    let mut entities = Vec::with_capacity(frame.poses.len());
    for peer in &frame.poses {
        entities.push(ObservedEntity {
            id: format!("contact-bench-{}", peer.slot),
            body_reference: format!("diagnostic-only-{}", peer.slot),
            context_action_revision: "diagnostic-only".into(),
            display: Named {
                name: format!("Peer {}", peer.slot).into(),
                name_form: None,
                indefinite_article: None,
            },
            identity: None,
            attention_preference: None,
            observation: ObservedAt {
                kind: "current",
                modality: "sight",
                measurement_at: None,
                acquired_at: None,
                confirmed_through: None,
            },
            kind: policy
                .body_kinds
                .get(peer.kind)
                .unwrap_or(&policy.fallback_body_kind)
                .clone(),
            subtype: peer.kind.to_owned(),
            body_plan: None,
            icon: None,
            art: None,
            storage: None,
            portrait: None,
            status_effects: Vec::new(),
            attributes: None,
            health: None,
            observed_moving: peer.moving,
            witnessed_motion: None,
            combat_pose: None,
            position: peer.position,
            position_measured_at: None,
            support_surface_id: None,
            heading: peer.heading,
            assembly: None,
            appearance: "peer".into(),
            worn_appearance: None,
            radius: peer.radius,
            body_size: BodySize {
                width: peer.radius * 2.0,
                height: peer.height,
            },
            action_animation: None,
            work_animation: None,
            crossing_pace: None,
            status: String::new(),
            description: None,
            quantity: None,
            heat: None,
            body_state: None,
            contents: None,
            observed_carried: None,
            can_talk: None,
            talk_requires_ai: None,
            talk_unavailable_reason: None,
            communication_reference: None,
            trade: None,
        });
    }
    Ok(PreparedContacts {
        entities,
        current_place_label: None,
        sight_confirmed_through: (!frame.poses.is_empty()).then_some(at),
        motion: Vec::new(),
        custody,
    })
}
