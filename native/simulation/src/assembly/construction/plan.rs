use super::*;

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "implementation", deny_unknown_fields)]
pub enum BoundaryPlan {
    #[serde(rename = "grounded-panel-boundary", rename_all = "camelCase")]
    Grounded {
        family_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        family_version: u64,
        family_digest: String,
        #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
        root_id: Option<String>,
        #[serde(default, deserialize_with = "crate::values::deserialize_present_safe_integer", skip_serializing_if = "Option::is_none")]
        expected_revision: Option<u64>,
        site: SurfacePoint,
        orientation: u8,
        steps: Vec<BoundaryStep>,
    },
    /// Fit the next part of a drawn building. A new site brings its plan. An
    /// existing one is named by contact and keeps the plan it saved.
    #[serde(rename = "framed-building", rename_all = "camelCase")]
    Building {
        family_id: String,
        #[serde(deserialize_with = "deserialize_safe_integer")]
        family_version: u64,
        family_digest: String,
        #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
        root_id: Option<String>,
        #[serde(default, deserialize_with = "crate::values::deserialize_present_safe_integer", skip_serializing_if = "Option::is_none")]
        expected_revision: Option<u64>,
        site: SurfacePoint,
        #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
        plan: Option<building::DrawnPlan>,
        /// Which step to do. Without one, the owner picks the next ready step.
        #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
        step: Option<String>,
    },
}

#[derive(Clone, Debug, PartialEq, Deserialize, Serialize)]
#[serde(tag = "operation", rename_all = "kebab-case", rename_all_fields = "camelCase", deny_unknown_fields)]
pub enum BoundaryStep {
    Post { slot: String, item_id: String, tool_id: String },
    BoundaryPanel { from_slot: String, to_slot: String, item_id: String, binding_ids: Vec<String> },
    BoundaryGate {
        from_slot: String, to_slot: String, third_slot: String, parking_section_id: String,
        item_id: String, rail_ids: [String; 2], binding_ids: Vec<String>,
    },
    RemoveBoundaryPanel { item_id: String, #[serde(default, skip_serializing_if = "Option::is_none")] destination_id: Option<String> },
    RemoveBoundaryGate { item_id: String, #[serde(default, skip_serializing_if = "Option::is_none")] destination_id: Option<String> },
    ReclaimPost { item_id: String, #[serde(default, skip_serializing_if = "Option::is_none")] destination_id: Option<String> },
    ReclaimLowered { item_id: String, #[serde(default, skip_serializing_if = "Option::is_none")] destination_id: Option<String> },
    RepairBoundary { item_id: String, tool_id: String, input_ids: Vec<String> },
}

impl HeapBytes for BoundaryPlan {
    fn heap_bytes(&self) -> Option<usize> {
        let ([family_id, family_digest], root_id, site, work) = match self {
            Self::Grounded { family_id, family_digest, root_id, site, steps, .. } =>
                ([family_id, family_digest], root_id, site, steps.heap_bytes()?),
            Self::Building { family_id, family_digest, root_id, site, plan, step, .. } =>
                ([family_id, family_digest], root_id, site, heap_sum([plan.heap_bytes()?, step.heap_bytes()?])?),
        };
        heap_sum([family_id.heap_bytes()?, family_digest.heap_bytes()?, root_id.heap_bytes()?,
            site.heap_bytes()?, work])
    }
}
impl HeapBytes for BoundaryStep {
    fn heap_bytes(&self) -> Option<usize> {
        match self {
            Self::Post { slot, item_id, tool_id } => heap_sum([slot.heap_bytes()?, item_id.heap_bytes()?, tool_id.heap_bytes()?]),
            Self::BoundaryPanel { from_slot, to_slot, item_id, binding_ids } =>
                heap_sum([from_slot.heap_bytes()?, to_slot.heap_bytes()?, item_id.heap_bytes()?, binding_ids.heap_bytes()?]),
            Self::BoundaryGate { from_slot, to_slot, third_slot, parking_section_id, item_id, rail_ids, binding_ids } =>
                heap_sum([from_slot.heap_bytes()?, to_slot.heap_bytes()?, third_slot.heap_bytes()?,
                    parking_section_id.heap_bytes()?, item_id.heap_bytes()?, rail_ids.iter().try_fold(0_usize, |sum, id| sum.checked_add(id.heap_bytes()?))?, binding_ids.heap_bytes()?]),
            Self::RemoveBoundaryPanel { item_id, destination_id }
            | Self::RemoveBoundaryGate { item_id, destination_id }
            | Self::ReclaimPost { item_id, destination_id }
            | Self::ReclaimLowered { item_id, destination_id } => heap_sum([item_id.heap_bytes()?, destination_id.heap_bytes()?]),
            Self::RepairBoundary { item_id, tool_id, input_ids } =>
                heap_sum([item_id.heap_bytes()?, tool_id.heap_bytes()?, input_ids.heap_bytes()?]),
        }
    }
}

impl BoundaryPlan {
    pub fn valid(&self) -> bool {
        let (Self::Grounded { family_id, family_version, family_digest, root_id, expected_revision, site, .. }
            | Self::Building { family_id, family_version, family_digest, root_id, expected_revision, site, .. }) = self;
        if !is_safe_record_id(family_id) || !is_safe_record_id(family_digest)
            || *family_version == 0 || *family_version > crate::identity::MAX_SAFE_INTEGER
            || !is_safe_record_id(&site.surface_id)
            || ![site.x, site.y, site.z].into_iter().all(f64::is_finite)
            || root_id.is_some() != expected_revision.is_some()
            || root_id.as_deref().is_some_and(|root| !is_safe_record_id(root))
        {
            return false;
        }
        match self {
            Self::Grounded { orientation, steps, .. } => {
                let [step] = steps.as_slice() else { return false; };
                *orientation <= 3 && step.valid()
                    && (root_id.is_some() || matches!(step, BoundaryStep::Post { slot, .. } if slot == "[0,0]"))
            }
            Self::Building { plan, step, .. } => root_id.is_some() != plan.is_some()
                && step.as_ref().is_none_or(|step| is_safe_record_id(step)),
        }
    }

    pub fn root(&self) -> Option<&str> {
        let (Self::Grounded { root_id, .. } | Self::Building { root_id, .. }) = self;
        root_id.as_deref()
    }

    pub fn expected_revision(&self) -> Option<u64> {
        let (Self::Grounded { expected_revision, .. } | Self::Building { expected_revision, .. }) = self;
        *expected_revision
    }

    pub fn site(&self) -> &SurfacePoint {
        let (Self::Grounded { site, .. } | Self::Building { site, .. }) = self;
        site
    }

    pub fn set_root(&mut self, actual: String) {
        let (Self::Grounded { root_id, .. } | Self::Building { root_id, .. }) = self;
        *root_id = Some(actual);
    }

    pub fn is_reclaim_lowered(&self) -> bool {
        matches!(self, Self::Grounded { steps, .. } if matches!(steps.as_slice(), [BoundaryStep::ReclaimLowered { .. }]))
    }

    pub fn edit_item(&self) -> Option<&str> {
        let Self::Grounded { steps, .. } = self else { return None; };
        match steps.first()? {
            BoundaryStep::RemoveBoundaryPanel { item_id, .. }
            | BoundaryStep::RemoveBoundaryGate { item_id, .. }
            | BoundaryStep::ReclaimPost { item_id, .. }
            | BoundaryStep::ReclaimLowered { item_id, .. }
            | BoundaryStep::RepairBoundary { item_id, .. } => Some(item_id),
            _ => None,
        }
    }

    pub fn set_edit_item(&mut self, id: String) {
        let Self::Grounded { steps, .. } = self else { return; };
        match steps.first_mut() {
            Some(BoundaryStep::RemoveBoundaryPanel { item_id, .. }
                | BoundaryStep::RemoveBoundaryGate { item_id, .. }
                | BoundaryStep::ReclaimPost { item_id, .. }
                | BoundaryStep::ReclaimLowered { item_id, .. }
                | BoundaryStep::RepairBoundary { item_id, .. }) => *item_id = id,
            _ => {}
        }
    }

    pub fn family(&self) -> (&str, u64, &str) {
        let (Self::Grounded { family_id, family_version, family_digest, .. }
            | Self::Building { family_id, family_version, family_digest, .. }) = self;
        (family_id, *family_version, family_digest)
    }
}

impl BoundaryStep {
    pub fn operation(&self) -> &'static str {
        match self {
            Self::Post { .. } => "post",
            Self::BoundaryPanel { .. } => "boundary-panel",
            Self::BoundaryGate { .. } => "boundary-gate",
            Self::RemoveBoundaryPanel { .. } => "remove-boundary-panel",
            Self::RemoveBoundaryGate { .. } => "remove-boundary-gate",
            Self::ReclaimPost { .. } => "reclaim-post",
            Self::ReclaimLowered { .. } => "reclaim-lowered",
            Self::RepairBoundary { .. } => "repair-boundary",
        }
    }

    fn valid(&self) -> bool {
        let id = |value: &String| is_safe_record_id(value);
        match self {
            Self::Post { slot, item_id, tool_id } => grid(slot).is_some() && id(item_id) && id(tool_id) && item_id != tool_id,
            Self::BoundaryPanel { from_slot, to_slot, item_id, binding_ids } =>
                grid(from_slot).is_some() && grid(to_slot).is_some() && from_slot != to_slot
                    && id(item_id) && binding_ids.len() == 2 && binding_ids.iter().all(id),
            Self::BoundaryGate { from_slot, to_slot, third_slot, parking_section_id, item_id, rail_ids, binding_ids } =>
                [from_slot, to_slot, third_slot].into_iter().all(|slot| grid(slot).is_some())
                    && from_slot != to_slot && from_slot != third_slot && to_slot != third_slot
                    && id(parking_section_id) && id(item_id) && rail_ids.iter().all(id)
                    && binding_ids.len() == 6 && binding_ids.iter().all(id),
            Self::RemoveBoundaryPanel { item_id, destination_id }
            | Self::RemoveBoundaryGate { item_id, destination_id }
            | Self::ReclaimPost { item_id, destination_id }
            | Self::ReclaimLowered { item_id, destination_id } => id(item_id) && destination_id.as_ref().is_none_or(id),
            Self::RepairBoundary { item_id, tool_id, input_ids } =>
                id(item_id) && id(tool_id) && !input_ids.is_empty()
                    && input_ids.len() <= crate::construction_gather::material_origin_limit() && input_ids.iter().all(id),
        }
    }
}
