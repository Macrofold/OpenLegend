//! A complete author-supplied personal view. It has no native source or effect
//! authority, and contains no reviewer metadata. The Lab owns its immutable run.
use super::{DecisionPolicy, RenderError};
use serde::{Deserialize, Serialize};
use std::collections::{HashMap, HashSet};

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AuthoredReference {
    pub(crate) id: String,
    pub(crate) description: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct AuthoredContext {
    pub(crate) identity: String,
    pub(crate) about_me: String,
    pub(crate) body: String,
    pub(crate) trigger: String,
    #[serde(default)]
    pub(crate) observations: Vec<String>,
    #[serde(default)]
    pub(crate) reports: Vec<String>,
    #[serde(default)]
    pub(crate) memories: Vec<String>,
    #[serde(default)]
    pub(crate) beliefs: Vec<String>,
    #[serde(default)]
    pub(crate) intentions: Vec<String>,
    #[serde(default)]
    pub(crate) offers: Vec<AuthoredReference>,
    #[serde(default)]
    pub(crate) addressees: Vec<AuthoredReference>,
    #[serde(default)]
    pub(crate) goals: Vec<AuthoredReference>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct AuthoredPolicy {
    pub(super) instructions: String,
    pub(super) variants: HashMap<String, String>,
    pub(super) schema: serde_json::Value,
    pub(super) questions: serde_json::Value,
}

impl AuthoredContext {
    /// Check the complete bounded packet once before binding/rendering. Source
    /// sentences remain literal; this never infers observations or permissions.
    pub(crate) fn validate(&self, policy: &DecisionPolicy) -> Result<(), RenderError> {
        let bytes = openlegend_simulation::encoding::json_record_len(self)
            .map_err(|_| RenderError::Contract)?;
        if bytes > policy.context_bytes {
            return Err(RenderError::ContextLimit);
        }
        for (name, value) in [
            ("identity", &self.identity),
            ("aboutMe", &self.about_me),
            ("body", &self.body),
            ("trigger", &self.trigger),
        ] {
            if value.trim().is_empty() {
                return Err(RenderError::Field(name));
            }
        }
        for (references, maximum, reserve_local_alias) in [
            (&self.offers, 120, false),
            (&self.addressees, 120, false),
            (&self.goals, 180, true),
        ] {
            let mut ids = HashSet::new();
            for reference in references {
                // These bounds match the shared operation-reference fields.
                // A leading '$' in a goal reference names a same-response creation.
                if reference.id.is_empty()
                    || reference.id.len() > maximum
                    || (reserve_local_alias && reference.id.starts_with('$'))
                    || reference.description.trim().is_empty()
                    || !ids.insert(&reference.id)
                {
                    return Err(RenderError::Contract);
                }
            }
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Default, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "kebab-case")]
pub(crate) enum AuthoredLayout {
    #[default]
    PersonalFirst,
    TriggerFirst,
    HistoryFirst,
}
