use super::{DecisionPolicy, OfferedAction, RenderError};
use openlegend_simulation::{
    encoding::{json_record_len, write_json_record},
    host::{ByteBudget, ByteReservation},
    runtime::RuntimeNpcRememberedMove,
};
use serde_json::{Map, Value};
use std::{
    io::{self, Write},
    ops::Range,
};

const SECTION_BREAK: &str = "\n\n";
const ACTION_BULLET: &str = "- ";
const ACTION_SEPARATOR: &str = ": ";
const OBSERVATION_GUIDE: &str = "## Observation references\nUse reference in observe.subjects for the labeled body. Its bodyReference matches Received situation.\n";

#[derive(serde::Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct ObservationReference {
    #[serde(skip)]
    pub(crate) ordinal: usize,
    pub(crate) reference: String,
    pub(crate) body_reference: String,
    pub(crate) label: String,
}

/// Fit the selector section once before the native ticket is bound. Account
/// for its bytes when the caller budgets optional actions and scene detail.
pub(crate) fn fit_observation_references(
    references: &mut Vec<ObservationReference>,
    bytes: usize,
) -> usize {
    let frame = SECTION_BREAK.len() + OBSERVATION_GUIDE.len() + 2;
    let Some(mut remaining) = bytes.checked_sub(frame) else {
        references.clear();
        return 0;
    };
    let mut kept = false;
    references.retain(|reference| {
        let Ok(size) = json_record_len(reference) else {
            return false;
        };
        let Some(after) = remaining.checked_sub(size.saturating_add(usize::from(kept))) else {
            return false;
        };
        remaining = after;
        kept = true;
        true
    });
    if kept { bytes - remaining } else { 0 }
}

impl DecisionPolicy {
    /// Fit the optional shortlist without rendering the required context again.
    /// Return the bytes still available for optional scene hints.
    pub(crate) fn fit_prompt_actions(
        &self,
        actions: &mut Vec<OfferedAction<'_>>,
        bytes: usize,
    ) -> Result<Option<usize>, RenderError> {
        let fixed = SECTION_BREAK.len()
            + self.text("actions")?.len()
            + self.text("unlistedActions")?.len();
        let Some(mut remaining) = bytes.checked_sub(fixed) else {
            actions.clear();
            return Ok(None);
        };
        let mut kept = 0;
        actions.retain(|action| {
            let line = ACTION_BULLET.len()
                + action.id.len()
                + ACTION_SEPARATOR.len()
                + action.description.len()
                + usize::from(kept != 0);
            let Some(after) = remaining.checked_sub(line) else {
                return false;
            };
            remaining = after;
            kept += 1;
            true
        });
        if actions.is_empty() {
            return Ok(remaining.checked_sub(self.text("noActions")?.len()));
        }
        Ok(Some(remaining))
    }
}

/// The encoded prompt owns its buffer independently of the retained read and
/// provider body. No entire prompt or section JSON is built just to size it.
pub(crate) struct PreparedPrompt {
    bytes: Vec<u8>,
    custody: ByteReservation,
    limit: usize,
    sections: usize,
    response_format: Range<usize>,
    error: Option<RenderError>,
}

impl PreparedPrompt {
    fn new(limit: usize, budget: &ByteBudget) -> Result<Self, RenderError> {
        Ok(Self {
            bytes: Vec::new(),
            custody: budget.reserve(0).map_err(|_| RenderError::Capacity)?,
            limit,
            sections: 0,
            response_format: 0..0,
            error: None,
        })
    }

    pub(crate) fn as_str(&self) -> &str {
        std::str::from_utf8(&self.bytes).expect("decision formatting emits UTF-8")
    }

    pub(crate) fn remaining(&self) -> usize {
        self.limit - self.bytes.len()
    }

    /// Trim the writing instructions after the full prompt has already set
    /// recall, reference, and scene budgets. The same buffer stays reserved.
    pub(crate) fn omit_response_format(&mut self) {
        drop(self.bytes.drain(std::mem::take(&mut self.response_format)));
    }

    pub(crate) fn append_observation_references(
        &mut self,
        references: &[ObservationReference],
    ) -> Result<(), RenderError> {
        if !references.is_empty() {
            self.section()?;
            self.text(OBSERVATION_GUIDE)?;
            write_json_record(references, &mut *self).map_err(|_| self.failure())?;
        }
        Ok(())
    }

    /// Show routing the same known walks that its low-cost choice can issue.
    /// Names remain the character's data. This offers no travel or authority.
    pub(crate) fn append_remembered_action_hint<'a>(
        &mut self,
        options: impl Iterator<Item = &'a str> + Clone,
    ) -> Result<bool, RenderError> {
        const GUIDE: &str = "Optional remembered walks available as exact actions for this review. A walk is a reasonable choice only if it serves a current reason. Distances are straight-line estimates.";
        if options.clone().next().is_none() {
            return Ok(false);
        }
        let bytes = options.clone().try_fold(GUIDE.len() + SECTION_BREAK.len(), |bytes, option| {
            let length = json_record_len(option).map_err(|_| RenderError::Contract)?;
            bytes.checked_add(length + 3).ok_or(RenderError::Capacity)
        })?;
        if bytes > self.remaining() {
            return Ok(false);
        }
        self.section()?;
        self.text(GUIDE)?;
        for option in options {
            self.text("\n- ")?;
            write_json_record(option, &mut *self).map_err(|_| self.failure())?;
        }
        Ok(true)
    }

    pub(crate) fn append_lab_fields(&mut self, fields: &crate::lab::fields::Context) -> Result<(),RenderError> {
        if fields.values.is_empty(){return Ok(());}
        self.section()?;
        self.text("Operator-authored experimental context for this recipient (model-only): ")?;
        write_json_record(&fields.values,&mut *self).map_err(|_| self.failure())
    }

    /// Append the selected read-only answer directly to the independently
    /// admitted provider prompt buffer.
    pub(crate) fn append_received_evidence(
        &mut self,
        evidence: &impl serde::Serialize,
    ) -> Result<(), RenderError> {
        self.section()?;
        self.text("Requested received evidence: ")?;
        write_json_record(evidence, &mut *self).map_err(|_| self.failure())
    }

    // Reserve whole optional observations only after the decisions, primary
    // evidence and all executable choices fit. Capacity leaves them out.
    fn reserve_optional(&mut self, bytes: usize, prompt_limit: Option<usize>) -> bool {
        let limit = self.limit.min(prompt_limit.unwrap_or(self.limit));
        if bytes > limit.saturating_sub(self.bytes.len()) {
            return false;
        }
        let end = self.bytes.len() + bytes;
        if end > self.bytes.capacity() {
            let previous = self.custody.bytes();
            if self.custody.resize(end).is_err() {
                return false;
            }
            if self.bytes.try_reserve_exact(bytes).is_err() {
                let _ = self.custody.resize(previous);
                return false;
            }
        }
        true
    }

    pub(crate) fn append_blocked_methods(
        &mut self,
        read: &openlegend_simulation::runtime::RuntimeNpcRead,
        prompt_limit: Option<usize>,
    ) -> Result<(), RenderError> {
        const GUIDE: &str = "Remembered work without an available start. ";
        const REASON: &str = " Reason for this attempt: ";
        for (description, reason) in read.blocked_methods() {
            let length = json_record_len(description).map_err(|_| RenderError::Contract)?;
            let explanation = reason.map(json_record_len).transpose()
                .map_err(|_| RenderError::Contract)?.map_or(0, |bytes| REASON.len() + bytes);
            if !self.reserve_optional(SECTION_BREAK.len() + GUIDE.len() + length + explanation, prompt_limit) {
                continue;
            }
            self.section()?;
            self.text(GUIDE)?;
            write_json_record(description, &mut *self).map_err(|_| self.failure())?;
            if let Some(reason) = reason {
                self.text(REASON)?;
                write_json_record(reason, &mut *self).map_err(|_| self.failure())?;
            }
        }
        Ok(())
    }

    /// Add a small optional visual sample only after the ordinary prompt fits.
    /// Reserve the entire addition before writing any of it.
    pub(crate) fn append_coarse_sight(
        &mut self,
        rows: &Value,
        prompt_limit: Option<usize>,
    ) -> Result<(), RenderError> {
        const TITLE: &str = "## Coarse sight\nSample of broad sightings.\n";
        let bytes = json_record_len(rows).map_err(|_| RenderError::Contract)?
            .saturating_add(TITLE.len() + SECTION_BREAK.len());
        if !self.reserve_optional(bytes, prompt_limit) {
            return Ok(());
        }
        self.section()?;
        self.text(TITLE)?;
        self.json(rows)
    }

    pub(crate) fn append_trade_baskets(&mut self, menu: &serde_json::Value) -> Result<bool, RenderError> {
        const GUIDE: &str = "Trade choices from your reachable possessions and goods revealed to you. To review a different two-sided offer, ask a trade-basket question using one listed partner and each selected line number and quantity on both sides, up to maximumLines in total. This only reviews terms. In the final decision choose the returned actionId to propose exactly those terms, or leave the proposal unsent. ";
        let bytes = openlegend_simulation::encoding::json_record_len(menu).map_err(|_| RenderError::Contract)?;
        if bytes.saturating_add(GUIDE.len() + 4) > self.remaining() {
            return Ok(false);
        }
        self.section()?;
        self.text(GUIDE)?;
        write_json_record(menu, &mut *self).map_err(|_| self.failure())?;
        Ok(true)
    }

    /// Append the actor's exact saved sighting labels and separate selectors.
    /// The chosen selector never grants a current body or exposes raw coordinates.
    pub(crate) fn append_remembered_places(
        &mut self,
        places: &[RuntimeNpcRememberedMove<'_>],
    ) -> Result<bool, RenderError> {
        if places.is_empty() {
            return Ok(false);
        }
        let bound = places.iter().try_fold(1024usize, |bytes, choice| {
            bytes.checked_add(choice.id.len() + 12)?.checked_add(choice.request.storage_bytes().checked_mul(6)?)
        }).ok_or(RenderError::Capacity)?;
        if bound > self.remaining() {
            return Ok(false);
        }
        self.section()?;
        self.text("Places you remember or were told about. To walk to one, use act.kind proposal, copy the matching sentence into description and its selector into rememberedPlaceId. Leave targetEntityId and slots null. Omit rememberedPlaceId from other actions. If you give directions to one of these places in your own words, use its selector in talk.directions.rememberedPlaceId and copy the exact words that identify the place into talk.directions.passage. Leave directions out of ordinary speech. Naming an identifiable place can still share your remembered layout of the surrounding area. Only deliberate directions give an exact point.
")?;
        for choice in places {
            self.text("- ")?;
            self.text(choice.id)?;
            self.text(": ")?;
            write_json_record(choice.request, &mut *self).map_err(|_| self.failure())?;
            self.text("
")?;
        }
        Ok(true)
    }

    /// Keep travel estimates optional after existing place and thought selectors.
    pub(crate) fn append_remembered_walking_times(
        &mut self,
        places: &[RuntimeNpcRememberedMove<'_>],
    ) -> Result<(), RenderError> {
        const GUIDE: &str = "Walking times in game seconds. Rough estimates use straight-line distance. Current routes include the terrain along the way. Delays can add time.";
        let estimates = places.iter().filter_map(|choice| {
            choice.walking_seconds.map(|seconds| {
                (
                    choice.id,
                    seconds,
                    if choice.walking_route {
                        "current route"
                    } else {
                        "rough estimate"
                    },
                )
            })
        });
        let fixed = GUIDE.len() + SECTION_BREAK.len();
        let bytes = estimates.clone().try_fold(fixed, |bytes, (id, seconds,label)| {
            let digits = seconds.checked_ilog10().unwrap_or(0) as usize + 1;
            bytes.checked_add(id.len() + digits + label.len() + "\n-  () about ".len())
        }).ok_or(RenderError::Capacity)?;
        if bytes == fixed || bytes > self.remaining() {
            return Ok(());
        }
        self.section()?;
        self.text(GUIDE)?;
        for (id, seconds, label) in estimates {
            write!(self, "\n- {id} ({label}) about {seconds}").map_err(|_| self.failure())?;
        }
        Ok(())
    }

    /// Only entries actually written to the request enter its response schema.
    /// Required evidence and instructions are already in the prompt.
    pub(crate) fn append_thought_references<'a>(
        &mut self,
        references: &'a [Value],
    ) -> Result<Vec<&'a str>, RenderError> {
        const GUIDE: &str = concat!(
            "## Thought references\n",
            "When a private thought refers to a person, object, place, category, time or quotation ",
            "identified by your evidence, cite each supported mention in think.references. ",
            "Use the supplied reference as subjectId and copy the exact words of the mention from think.text into passage. ",
            "Set occurrence to null if passage appears once, or to its position among repeated matches ",
            "counting from 1. Keep your own words and leave uncertain mentions unbound. ",
            "These references grant no physical targets. A quotation must copy exact received words ",
            "from one passage and cannot fill a gap. Interpret relative time using the moment ",
            "of the cited evidence, or this decision for your own plans. ",
            "A remembered interval keeps the original gameSeconds.\n",
        );
        let mut listed = Vec::new();
        let Some(mut remaining) = self.remaining().checked_sub(SECTION_BREAK.len() + GUIDE.len() + 2)
        else {
            return Ok(listed);
        };
        for entry in references {
            let length = json_record_len(entry).map_err(|_| RenderError::Contract)?;
            let Some(after) = remaining.checked_sub(length + usize::from(!listed.is_empty())) else {
                continue;
            };
            let id = entry["reference"].as_str().ok_or(RenderError::Contract)?;
            if listed.is_empty() {
                self.section()?;
                self.text(GUIDE)?;
                self.text("[")?;
            } else {
                self.text(",")?;
            }
            self.json(entry)?;
            listed.push(id);
            remaining = after;
        }
        if !listed.is_empty() {
            self.text("]")?;
        }
        Ok(listed)
    }

    pub(crate) fn append_trip_instruction(&mut self, label: &str) -> Result<bool, RenderError> {
        const BEFORE: &str =
            "For a remembered walk, omit routePreference for the quickest way. If ";
        const AFTER: &str = " matters on this trip, choose avoid to rule it out or compare to decide before crossing.\n";
        let term = Value::String(label.to_owned());
        let size = openlegend_simulation::encoding::json_record_len(&term)
            .map_err(|_| RenderError::Contract)?;
        if size.saturating_add(SECTION_BREAK.len() + BEFORE.len() + AFTER.len()) > self.remaining()
        {
            return Ok(false);
        }
        self.section()?;
        self.text(BEFORE)?;
        self.json(&term)?;
        self.text(AFTER)?;
        Ok(true)
    }

    pub(crate) fn append_crossing(
        &mut self,
        label: &str,
        advice: &openlegend_simulation::state::RouteAdvice,
    ) -> Result<(), RenderError> {
        self.section()?;
        let choice = &advice.choice;
        self.text("Your walk is waiting for a decision. Times are estimates in game seconds. ")?;
        if let Some((quickest, avoiding)) = advice.arrival {
            self.text("Estimated arrival for your next planned time at this destination ")?;
            self.json(&serde_json::json!({"quickest":quickest, "avoiding":avoiding}))?;
            self.text(" ")?;
        }
        self.json(&serde_json::json!({"crossing":label,"quickest":choice.quickest,"avoiding":choice.alternative,"comparisonIncomplete":choice.incomplete}))?;
        self.text(" Use act.kind route with decision quickest, avoid if offered, decline to abandon this walk, or wait with positive reviewAfterSeconds to reconsider. Other decisions leave reviewAfterSeconds null.\n")
    }

    fn text(&mut self, text: &str) -> Result<(), RenderError> {
        self.write_all(text.as_bytes()).map_err(|_| self.failure())
    }

    fn failure(&mut self) -> RenderError {
        self.error.take().unwrap_or(RenderError::Contract)
    }

    fn json(&mut self, value: &Value) -> Result<(), RenderError> {
        write_json_record(value, &mut *self).map_err(|_| self.failure())
    }

    fn section(&mut self) -> Result<(), RenderError> {
        if self.sections > 0 {
            self.text(SECTION_BREAK)?;
        }
        self.sections += 1;
        Ok(())
    }

    fn list(&mut self, value: &Value, empty: &str) -> Result<(), RenderError> {
        let Some(lines) = value.as_array().filter(|items| !items.is_empty()) else {
            return self.text(empty);
        };
        for (index, line) in lines.iter().enumerate() {
            if index > 0 {
                self.text("\n")?;
            }
            self.text("- ")?;
            let line = line.as_str().ok_or(RenderError::Contract)?;
            for (index, segment) in line.split('\n').enumerate() {
                if index > 0 {
                    self.text("\n  ")?;
                }
                self.text(segment)?;
            }
        }
        Ok(())
    }

    fn joined(&mut self, values: &[String], separator: &str) -> Result<(), RenderError> {
        for (index, value) in values.iter().enumerate() {
            if index > 0 {
                self.text(separator)?;
            }
            self.text(value)?;
        }
        Ok(())
    }

    fn refuse(&mut self, error: RenderError) -> io::Error {
        self.error = Some(error);
        io::Error::other("decision prompt capacity")
    }
}

impl Write for PreparedPrompt {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        let length = self
            .bytes
            .len()
            .checked_add(bytes.len())
            .filter(|length| *length <= self.limit)
            .ok_or_else(|| self.refuse(RenderError::ContextLimit))?;
        if length > self.bytes.capacity() {
            let capacity = length
                .max(self.bytes.capacity().saturating_mul(2).max(512))
                .min(self.limit);
            self.custody
                .resize(capacity)
                .map_err(|_| self.refuse(RenderError::Capacity))?;
            self.bytes
                .try_reserve_exact(capacity - self.bytes.len())
                .map_err(|_| self.refuse(RenderError::Capacity))?;
        }
        self.bytes.extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

pub(super) enum Task {
    Route,
    Respond { queries: bool },
}

pub(super) fn render(
    policy: &DecisionPolicy,
    fields: &Map<String, Value>,
    actions: &[OfferedAction<'_>],
    include_actions: bool,
    task: Task,
    budget: &ByteBudget,
) -> Result<PreparedPrompt, RenderError> {
    let field = |key| fields.get(key).unwrap_or(&Value::Null);
    let enabled = |key| field("capabilities").get(key).and_then(Value::as_bool);
    let delivery = if enabled("speech") == Some(false) {
        ""
    } else {
        policy.text("speechPerformance")?
    };
    // Routing sets the context budget for the eventual writer. Reserve
    // the instructions there without sending acting advice to the router.
    let additional_instructions = match task {
        Task::Route => delivery.len(),
        Task::Respond { queries: true } => policy.query_instruction_bytes(),
        Task::Respond { queries: false } => 0,
    };
    let limit = policy
        .context_bytes
        .checked_sub(policy.response_instructions.len())
        .and_then(|remaining| remaining.checked_sub(additional_instructions))
        .ok_or(RenderError::ContextLimit)?;
    let mut out = PreparedPrompt::new(limit, budget)?;
    let required = |key: &'static str| field(key).as_str().ok_or(RenderError::Field(key));
    let exists = |key| !field(key).is_null();
    let nonempty = |key| field(key).as_array().is_some_and(|items| !items.is_empty());
    let expressions = enabled("expressions") == Some(true);
    let query = field("situationQueries").as_bool() == Some(true);
    let empty = if query {
        r#"{"queries":null,"operations":[]}"#
    } else {
        r#"{"operations":[]}"#
    };
    let envelope = if query {
        r#"{"queries":null,"operations":["#
    } else {
        r#"{"operations":["#
    };
    let none = policy.text("none")?;
    macro_rules! text {
        ($fragment:expr) => {
            out.text(policy.text($fragment)?)?
        };
    }
    macro_rules! section {
        ($fragment:expr) => {{
            out.section()?;
            text!($fragment);
        }};
    }
    section!("me");
    out.text(required("identity")?)?;
    out.text("\n")?;
    out.text(required("aboutMe")?)?;
    out.text("\n")?;
    out.text(required("body")?)?;
    out.text(" ")?;
    out.text(field("feelings").as_str().unwrap_or_default())?;
    if let Some(concern) = field("carryingConcern")
        .as_str()
        .filter(|text| !text.is_empty())
    {
        out.text("\n")?;
        out.text(concern)?;
    }
    out.text("\n")?;
    out.text(&policy.expression_guidance[usize::from(expressions)])?;
    if enabled("speech") == Some(false) {
        text!("speechUnavailable");
    }
    out.text("\n")?;
    out.text(&policy.activity_coverage)?;
    section!("trigger");
    out.text(required("stimulus")?)?;
    section!("triggerFacts");
    out.json(field("triggerFacts"))?;
    if field("triggerFacts").get("speaker").is_some() {
        text!("triggerEvidence");
    }
    section!("task");
    if field("triggerFacts")["observerRelationship"] == "addressed_speech" {
        text!("addressedTask");
    }
    text!("taskChoices");
    section!("conversation");
    out.list(field("conversation"), none)?;
    text!("conversationPerspective");
    if nonempty("planOffers") {
        section!("planning");
        out.json(field("planOffers"))?;
        text!("planPrerequisites");
    }
    if nonempty("intentActions") {
        section!("intentControls");
        out.json(field("intentActions"))?;
        text!("intentPermission");
    }
    section!("work");
    emit_intentions(&mut out, policy, field("agency"))?;
    text!("workUncertainty");
    if nonempty("supplyOpportunities") {
        section!("supply");
        out.list(field("supplyOpportunities"), none)?;
    }
    section!("navigation");
    out.text(&policy.navigation)?;
    text!("relativeNavigation");
    out.text(field("currentSupport").as_str().unwrap_or("null"))?;
    text!("publicSupports");
    out.json(fields.get("publicSurfaces").unwrap_or(&EMPTY_ARRAY))?;
    section!("currentTime");
    out.text(required("now")?)?;
    text!("simulationSeconds");
    out.json(field("simTime"))?;
    out.text(")")?;
    if exists("activityRequests") {
        section!("activityRequests");
        out.json(field("activityRequests"))?;
        text!("activityPermissions");
    }
    if exists("inspectedContainer") {
        section!("inspectedContainer");
        out.json(field("inspectedContainer"))?;
        text!("containerCoverage");
    }
    section!("recall");
    out.list(field("recall"), none)?;
    if let Some(reconsideration) = field("reconsideration").as_str() {
        out.text("\n")?;
        out.text(reconsideration)?;
    }
    text!("structuredExperience");
    out.json(fields.get("experience").unwrap_or(&EMPTY_ARRAY))?;
    text!("experiencePermission");
    if exists("naming") {
        out.section()?;
        out.text("Permitted name edits: ")?;
        out.json(field("naming"))?;
    }
    if exists("appraisals") {
        out.section()?;
        out.text("Permitted appraisal operations and their exact evidence: ")?;
        out.json(field("appraisals"))?;
    }
    if exists("recentWorkResults") {
        section!("workResults");
        out.json(field("recentWorkResults"))?;
        text!("workResultsTime");
    }
    if exists("receivedSituation") {
        section!("receivedSituation");
        out.json(field("receivedSituation"))?;
        text!("situationPermission");
    }
    if nonempty("surroundings") || nonempty("contacts") || !exists("receivedSituation") {
        section!("nearby");
        if nonempty("surroundings") || !exists("receivedSituation") {
            out.list(field("surroundings"), none)?;
        }
        if nonempty("contacts") {
            text!("contactEvidence");
            out.list(field("contacts"), none)?;
        }
    }
    section!("inventory");
    if nonempty("possessions") {
        // Keep each issued possession reference with its quantity and equipment facts.
        out.json(field("possessions"))?;
    } else {
        out.text(none)?;
    }
    if exists("inventoryCoverage") {
        text!("partialInventory");
        out.json(field("inventoryCoverage"))?;
        text!("inventoryCoverage");
    }
    section!("notepad");
    if exists("notepad") {
        out.json(field("notepad"))?;
    } else {
        out.text("{}")?;
    }
    section!("knowledge");
    out.list(field("knowledge"), none)?;
    if include_actions {
        section!("actions");
        if actions.is_empty() {
            text!("noActions");
        }
        for (index, action) in actions.iter().enumerate() {
            if index > 0 {
                out.text("\n")?;
            }
            out.text(ACTION_BULLET)?;
            out.text(action.id)?;
            out.text(ACTION_SEPARATOR)?;
            out.text(action.description)?;
        }
        text!("unlistedActions");
    }
    let format_start = out.bytes.len();
    section!("responseFormat");
    if query {
        text!("queryMode");
    }
    text!("continueWith");
    out.text(empty)?;
    text!("operationFormat");
    text!(if expressions {
        "expressionKinds"
    } else {
        "plainKinds"
    });
    text!("knownAction");
    if expressions {
        text!("expressionArguments");
    }
    text!("proposalArguments");
    if policy.named_times.is_empty() {
        text!("unnamedTime");
    } else {
        text!("untilTime");
        out.joined(&policy.named_times, "|")?;
    }
    text!("actionGoalPlanRules");
    out.joined(&policy.output_families, ", ")?;
    text!("itemOutputRules");
    out.text(&policy.knowledge_instructions)?;
    text!("attentionExamples");
    out.text(empty)?;
    text!("speechExampleLabel");
    out.text(envelope)?;
    text!("speechExample");
    if matches!(task, Task::Respond { .. }) {
        out.text(delivery)?;
    }
    out.response_format = format_start..out.bytes.len();
    section!("references");
    out.list(field("references"), none)?;
    Ok(out)
}

static EMPTY_ARRAY: Value = Value::Array(Vec::new());

fn emit_intentions(
    out: &mut PreparedPrompt,
    policy: &DecisionPolicy,
    agency: &Value,
) -> Result<(), RenderError> {
    let mut has_review = false;
    for (field, heading, subject, reference_label) in [
        ("reviewingGoals", "goalReview", "objective", " | Goal reference "),
        ("reviewingThoughts", "thoughtReview", "text", " | Thought reference "),
    ] {
        for review in agency[field].as_array().into_iter().flatten() {
            has_review = true;
            out.text(policy.text(heading)?)?;
            out.text(review[subject].as_str().ok_or(RenderError::Contract)?)?;
            if review["id"].is_string() {
                out.text(reference_label)?;
                out.json(&review["id"])?;
            }
            for (key, label) in [
                ("recordedAt", "reviewRecordedAt"),
                ("intendedTime", "reviewIntendedTime"),
                ("reviewDueAt", "reviewDueAt"),
                ("noticedAt", "reviewNoticedAt"),
            ] {
                if let Some(at) = review.get(key).filter(|at| !at.is_null()) {
                    out.text(policy.text(label)?)?;
                    out.json(at)?;
                }
            }
            out.text("\n")?;
        }
    }
    if has_review {
        out.text(policy.text("reviewTimeGuidance")?)?;
    }
    let goals = agency["goals"]
        .as_array()
        .map(Vec::as_slice)
        .unwrap_or_default();
    for goal in goals {
        out.text(goal["status"].as_str().ok_or(RenderError::Contract)?)?;
        out.text(policy.text("goal")?)?;
        out.text(goal["objective"].as_str().ok_or(RenderError::Contract)?)?;
        if goal["intendedTimePassed"].as_bool() == Some(true) {
            out.text(policy.text("goalTargetPassed")?)?;
        }
        out.text("\n")?;
    }
    if let Some(other_work) = agency["blockedPlanHasOtherWork"].as_bool() {
        let description = if other_work {
            "blockedPlanWithOtherWork"
        } else {
            "blockedStep"
        };
        out.text(policy.text(description)?)?;
        if let Some(remaining) = agency["plan"].as_str().filter(|value| !value.is_empty()) {
            out.text("\n")?;
            out.text(remaining)?;
        }
    } else {
        out.text(agency["plan"].as_str().unwrap_or(policy.text("noPlan")?))?;
    }
    for field in ["paused", "outcomeCoverage"] {
        if let Some(value) = agency[field].as_str() {
            out.text("\n")?;
            out.text(value)?;
        }
    }
    out.text("\n")?;
    out.text(policy.text("planRevision")?)?;
    out.json(agency.get("planRevision").unwrap_or(&0.into()))?;
    out.text(".")?;
    if !goals.is_empty() {
        out.text("\n")?;
        out.text(policy.text("goalControls")?)?;
        for (index, goal) in goals.iter().enumerate() {
            if index > 0 {
                out.text(",")?;
            }
            out.text("{")?;
            for (index, selected) in ["id", "revision", "objective", "details", "intendedTime", "reviewAt", "reviewEverySeconds", "deferredReviewAt"]
                .into_iter()
                .filter(|key| goal.get(key).is_some())
                .enumerate()
            {
                if index > 0 {
                    out.text(",")?;
                }
                out.text("\"")?;
                out.text(selected)?;
                out.text("\":")?;
                out.json(&goal[selected])?;
            }
            out.text("}")?;
        }
        out.text("]")?;
    }
    for field in ["conditionCues", "visitCues", "activityResultCues"] {
        if agency[field].as_array().is_some_and(|cues| !cues.is_empty()) {
            out.text("\n")?;
            out.text(policy.text(field)?)?;
            out.json(&agency[field])?;
        }
    }

    if let Some(attempts) = agency["attempts"].as_array() {
        for attempt in attempts {
            out.text("\n")?;
            out.text(policy.text("unresolvedIntention")?)?;
            out.text(
                attempt["description"]
                    .as_str()
                    .ok_or(RenderError::Contract)?,
            )?;
        }
    }
    Ok(())
}
