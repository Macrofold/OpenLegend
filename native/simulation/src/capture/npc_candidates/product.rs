//! Owned finite offer products; command custody remains native.
use super::*;

#[derive(Clone, Copy, serde::Deserialize)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum NpcOfferCoverage {
    Suggestions,
    CompletePhysical,
}

pub(crate) struct PreparedNpcRecall {
    pub(crate) selection: NpcObservationSelection,
    pub(super) work_context: NpcWorkContext,
    pub(super) _storage: ByteReservation,
}

/// A recall read retains presentation and its observation selection. Only a
/// full catalogue can bind executable choices.
pub(crate) enum PreparedNpcRead {
    Recall(PreparedNpcRecall),
    Offers(PreparedNpcCandidates),
}

impl PreparedNpcRead {
    pub(crate) fn work_context(&self) -> &NpcWorkContext {
        match self {
            Self::Recall(read) => &read.work_context,
            Self::Offers(read) => &read.work_context,
        }
    }

    pub(crate) fn take_learned_work_sources(
        &mut self,
    ) -> [Option<crate::activity::LearnedSequenceSource>; 2] {
        match self {
            Self::Recall(read) => read.work_context.take_learned_sources(),
            Self::Offers(read) => read.take_learned_work_sources(),
        }
    }

    pub(crate) fn selection(&self) -> &NpcObservationSelection {
        match self {
            Self::Recall(read) => &read.selection,
            Self::Offers(read) => read.selection(),
        }
    }
}

/// All ordinals address native-owned records from this same capture. They are
/// formatting inputs, not permission maps that Node can replace on application.
#[derive(Clone, Serialize)]
#[serde(
    tag = "kind",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase"
)]
pub enum NpcOfferMeaning {
    Inspection,
    PublicAppeal,
    Learned {
        choice: std::sync::Arc<crate::activity::LearnedSequenceChoice>,
    },
    Continuation {
        action_type: Option<String>,
        plan_pending: bool,
    },
    Stop,
    Follow {
        body: usize,
    },
    Status {
        body: Option<usize>,
        definition: usize,
        active: bool,
    },
    Approach {
        body: usize,
        distance: f64,
        reach: f64,
        /// It burns and this NPC is cold.
        warms: bool,
    },
    /// Stand under the roof this structure carries.
    Shelter {
        body: usize,
        distance: f64,
    },
    Fish {
        body: usize,
    },
    Pickup {
        body: usize,
    },
    Cook {
        body: usize,
    },
    Eat {
        possession: usize,
    },
    FireCare {
        body: usize,
    },
    Handover {
        body: Option<usize>,
    },
    StructuralImpact,
    Probe {
        probe: usize,
    },
    Evade {
        choice: std::sync::Arc<NpcEvasionChoice>,
    },
    EquippedStrike {
        body: usize,
        weapon: usize,
    },
    Ranged {
        body: usize,
        #[serde(skip)]
        tool: usize,
    },
    Guard {
        body: Option<usize>,
        tool: std::sync::Arc<NpcGuardTool>,
    },
    Strike {
        body: usize,
        definition: usize,
        hunting: bool,
    },
}
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct PreparedNpcOffer {
    #[serde(skip_serializing_if = "Option::is_none")]
    pub description: Option<crate::text::JsText>,
    pub id: String,
    pub meaning: NpcOfferMeaning,
    // A host deciding how to describe this offer needs only its presence.
    // Selection binds the original command in the held Rust catalogue.
    #[serde(rename = "hasCommand", serialize_with = "serialize_command_presence")]
    pub command: PreparedNpcInstruction,
    pub transition: WorkTransitionMode,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub temporary: Option<Outcome>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub next_at: Option<f64>,
    #[serde(skip)]
    pub(super) _storage: ByteReservation,
}

impl PreparedNpcOffer {
    pub(crate) fn structural_impact(
        id: String, description: crate::text::JsText, command: NativeCommand, storage: ByteReservation,
    ) -> Self {
        Self {
            description: Some(description), id, meaning: NpcOfferMeaning::StructuralImpact,
            command: PreparedNpcInstruction::Command(command), transition: WorkTransitionMode::Replace,
            temporary: None, next_at: None, _storage: storage,
        }
    }
}

pub(crate) enum PreparedNpcInstruction {
    Continue,
    Command(NativeCommand),
    Handover(crate::handover::NpcHandover),
    Learned(std::sync::Arc<crate::activity::LearnedSequenceChoice>),
}

impl PreparedNpcInstruction {
    pub(crate) fn command(&self) -> Option<&NativeCommand> {
        match self {
            Self::Command(command) => Some(command),
            Self::Continue | Self::Handover(_) | Self::Learned(_) => None,
        }
    }

    pub(crate) fn handover(&self) -> Option<&crate::handover::NpcHandover> {
        match self {
            Self::Handover(choice) => Some(choice),
            Self::Continue | Self::Command(_) | Self::Learned(_) => None,
        }
    }

    pub(crate) fn learned(&self) -> Option<&std::sync::Arc<crate::activity::LearnedSequenceChoice>> {
        match self {
            Self::Learned(choice) => Some(choice),
            _ => None,
        }
    }

    pub(crate) fn has_command(&self) -> bool {
        !matches!(self, Self::Continue)
    }
}

fn serialize_command_presence<S>(
    command: &PreparedNpcInstruction,
    serializer: S,
) -> Result<S::Ok, S::Error>
where
    S: serde::Serializer,
{
    serializer.serialize_bool(command.has_command())
}

pub(crate) struct PreparedNpcCandidates {
    pub(crate) learned_coverage_complete: bool,
    pub(crate) blocked_learned: Vec<super::PreparedLearnedContext>,
    pub(super) offers: Vec<PreparedNpcOffer>,
    // Unexposed until the shared Trade read admits the original disclosure.
    pub(super) pending_trade_counters: Vec<(usize, PreparedNpcOffer)>,
    pub(crate) trade: Option<super::gifts::basket::NpcTradeCatalogue>,
    pub(super) selection: NpcObservationSelection,
    pub work: ResponseWorkIdentity,
    pub(super) work_context: NpcWorkContext,
    pub(super) sight_checked: bool,
    pub(super) visible_body_ordinals: Vec<usize>,
    pub(super) activity: NpcActivityRead,
    pub(super) _work_storage: ByteReservation,
    pub(super) _storage: ByteReservation,
}
impl PreparedNpcCandidates {
    /// The caller has not issued any selection aliases yet. Release the
    /// optional learned suffix without changing the ordinary catalogue.
    pub(crate) fn discard_unissued_learned_offers(&mut self) -> Result<bool, ExecutionError> {
        let Some(first) = learned_offer_boundary(&self.offers) else {
            return Ok(false);
        };
        // The catalogue funded these returned descriptions in _storage;
        // each choice's source and binding custody drops with the offer.
        let released = self.offers[first..].iter().try_fold(0usize, |bytes, offer| {
            bytes.checked_add(offer.description.heap_bytes()?)
        }).ok_or(ExecutionError::Capacity)?;
        self._storage.resize(
            self._storage.bytes().checked_sub(released).ok_or(ExecutionError::Invariant)?
        )?;
        self.offers.truncate(first);
        self.learned_coverage_complete = false;
        Ok(true)
    }

    pub(crate) fn take_learned_work_sources(
        &mut self,
    ) -> [Option<crate::activity::LearnedSequenceSource>; 2] {
        self.work_context.take_learned_sources()
    }

    pub(crate) fn learned_sources(
        &self,
    ) -> impl Iterator<Item = &crate::activity::LearnedSequenceSource> {
        self.offers
            .iter()
            .filter_map(|offer| offer.command.learned().map(|choice| &choice.source))
            .chain(self.work_context.learned_sources())
    }
    pub(crate) fn offers(&self) -> &[PreparedNpcOffer] {
        &self.offers
    }

    pub(crate) fn append_detail_offer(&mut self, offer: PreparedNpcOffer) -> Result<usize, ExecutionError> {
        if self.offers.len() == self.offers.capacity() {
            let extra = self.offers.capacity().max(1);
            let bytes = extra.checked_mul(size_of::<PreparedNpcOffer>()).ok_or(ExecutionError::Capacity)?;
            self._storage.resize(self._storage.bytes().checked_add(bytes).ok_or(ExecutionError::Capacity)?)?;
            self.offers.try_reserve_exact(extra).map_err(|_| ExecutionError::Capacity)?;
        }
        let index = self.offers.len();
        self.offers.push(offer);
        Ok(index)
    }
    pub(crate) fn selection(&self) -> &NpcObservationSelection {
        &self.selection
    }

    pub(crate) fn body_sight(&self, ordinal: usize) -> Option<bool> {
        // Candidate preparation preserves the original body ordinal order.
        (self.sight_checked && self.selection.contains_body(ordinal))
            .then(|| self.visible_body_ordinals.binary_search(&ordinal).is_ok())
    }

    pub(crate) fn activity_facts(&self) -> NpcActivityFacts<'_> {
        self.activity.facts()
    }
    pub(crate) fn write_json(
        &self,
        budget: &ByteBudget,
    ) -> Result<(String, ByteReservation), ExecutionError> {
        #[derive(Serialize)]
        #[serde(rename_all = "camelCase")]
        struct Product<'a> {
            offers: &'a [PreparedNpcOffer],
            body_ordinals: &'a [usize],
            work: &'a ResponseWorkIdentity,
            work_context: &'a NpcWorkContext,
            visible_body_ordinals: &'a [usize],
            activity: &'a NpcActivityRead,
        }
        let value = Product {
            offers: &self.offers,
            body_ordinals: self.selection.body_ordinals(),
            work: &self.work,
            work_context: &self.work_context,
            visible_body_ordinals: &self.visible_body_ordinals,
            activity: &self.activity,
        };
        let length =
            crate::encoding::json_record_len(&value).map_err(|_| ExecutionError::Invariant)?;
        let mut guard = budget.reserve(
            length
                .checked_mul(2)
                .map(|n| n.max(8))
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let json = crate::encoding::json_record(&value).map_err(|_| ExecutionError::Invariant)?;
        guard.resize(json.capacity())?;
        Ok((json, guard))
    }
}

/// Learned choices are appended only after ordinary preparation. A suffix
/// omission cannot remove any other action if that ordering ever changes.
pub(super) fn learned_offer_boundary(offers: &[PreparedNpcOffer]) -> Option<usize> {
    let first = offers.iter().position(|offer| offer.command.learned().is_some())?;
    offers[first..].iter().all(|offer| offer.command.learned().is_some()).then_some(first)
}
pub(crate) enum NpcCandidateAnswer {
    Descriptions(NpcDescriptionsAnswer),
    Geometry(GeometryAnswers),
    Display(CompletedActivityDisplay),
}
pub(crate) enum NpcCandidateStep<'a> {
    Descriptions(&'a std::sync::Arc<NpcDescriptionsRequest>),
    Geometry(&'a GeometryQueries),
    Display(&'a mut ActivityDisplayCursor),
    Complete(PreparedNpcRead),
}
