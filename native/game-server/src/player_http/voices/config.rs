//! Trusted deployment approvals. A grant is for a particular rendering and
//! purpose. No field in a player's request can supply commercial authority.
use super::*;
use base64::{Engine, engine::general_purpose::URL_SAFE_NO_PAD};
use sha2::{Digest, Sha256};
use std::{
    collections::{BTreeMap, HashSet},
    path::PathBuf,
};

pub(super) const TURBO: &str = "eleven_v4_turbo";
const FULL: &str = "eleven_v4";

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Approval {
    allocation: String,
    period: String,
    rate: String,
    ceiling_micro_usd: u64,
    units: u64,
    rows: u32,
    verified_at_ms: i64,
    expires_at_ms: i64,
    service_connections: usize,
    request_bytes: usize,
    training_excluded: bool,
    terms_approved: bool,
    notice: String,
    live_accounts: HashSet<String>,
    #[serde(default)]
    automatic_npc_speech: bool,
    #[serde(default)]
    automatic_player_speech: bool,
    audition_accounts: HashSet<String>,
    bindings: Vec<Binding>,
    clearances: Vec<Clearance>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Binding {
    id: String,
    label: String,
    revision: String,
    performer: String,
    language: String,
    model: String,
    #[serde(default)]
    dictionary: Option<Dictionary>,
    roles: Vec<u16>,
    audition: bool,
    directions: BTreeMap<String, String>,
    units_per_character: u64,
    minimum_units: u64,
    micro_usd_per_unit: u64,
}

impl Binding {
    fn tag(&self, direction: &str) -> Option<&str> {
        let tag = self.directions.get(direction)?;
        (direction == "normal" || !tag.is_empty()).then_some(tag)
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Dictionary {
    pronunciation_dictionary_id: String,
    version_id: String,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Clearance {
    revision: String,
    purpose: Purpose,
    direction: String,
    rendered: String,
}

#[derive(Clone, Copy, Deserialize, Eq, Hash, PartialEq)]
#[serde(rename_all = "lowercase")]
pub(super) enum Purpose {
    Player,
    Reply,
    Independent,
    Audition,
}

pub(super) struct Config {
    pub budget: VoiceBudget,
    pub key: axum::http::HeaderValue,
    pub tls: Arc<rustls::ClientConfig>,
    pub terms: String,
    pub sockets: Arc<Semaphore>,
    pub active: AtomicBool,
    file: PathBuf,
    digest: [u8; 32],
    policy: Approval,
    roles: HashMap<u16, usize>,
    allowed: HashMap<(String, Purpose, String), HashSet<String>>,
}

pub(super) struct Plan {
    pub purchase: VoicePurchase,
    pub seed: u32,
    pub registration: String,
    pub input: String,
    pub _bytes: OwnedSemaphorePermit,
}

impl Config {
    pub fn load((reply_margin, launch_ceiling): (u64, u64), single_player: bool) -> Option<Self> {
        let file = PathBuf::from(std::env::var_os("OPEN_LEGEND_VOICES_FILE")?);
        let bytes = std::fs::read(&file).ok()?;
        let digest = Sha256::digest(&bytes).into();
        let mut policy: Approval = serde_json::from_slice(&bytes).ok()?;
        let mut key =
            axum::http::HeaderValue::from_str(&std::env::var("ELEVENLABS_API_KEY").ok()?).ok()?;
        key.set_sensitive(true);
        if key.is_empty()
            || (policy.automatic_player_speech && !policy.automatic_npc_speech)
            || (policy.automatic_npc_speech && (!single_player || policy.live_accounts.len() != 1))
            || !policy.training_excluded
            || !policy.terms_approved
            || policy.notice.trim().is_empty()
            || policy.service_connections == 0
            || policy.verified_at_ms > now_ms()
            || policy.expires_at_ms <= now_ms()
            || policy.rows == 0
            || policy.request_bytes == 0
            || [&policy.rate, &policy.period, &policy.allocation]
                .iter()
                .any(|s| s.trim().is_empty())
        {
            return None;
        }
        let mut roles = HashMap::new();
        let mut ids = HashSet::new();
        let mut revisions = HashSet::new();
        for (index, b) in policy.bindings.iter().enumerate() {
            if !matches!(b.model.as_str(), TURBO | FULL)
                || b.performer.is_empty()
                || b.id.is_empty()
                || b.language.is_empty()
                || b.revision.is_empty()
                || !revisions.insert(&b.revision)
                || !ids.insert((&b.id, &b.model, &b.language))
                || b.units_per_character == 0
                || b.micro_usd_per_unit == 0
            {
                return None;
            }
            for role in &b.roles {
                if b.model != TURBO || roles.insert(*role, index).is_some() {
                    return None;
                }
            }
        }
        let mut allowed = HashMap::new();
        for row in policy.clearances.drain(..) {
            if !revisions.contains(&row.revision) {
                return None;
            }
            allowed
                .entry((row.revision, row.purpose, row.direction))
                .or_insert_with(HashSet::new)
                .insert(row.rendered);
        }
        let budget = VoiceBudget {
            allocation: policy.allocation.clone(),
            period: policy.period.clone(),
            rate: policy.rate.clone(),
            rows: policy.rows,
            ceiling: policy.ceiling_micro_usd,
            units: policy.units,
            verified_at_ms: policy.verified_at_ms,
            reply_margin,
            launch_ceiling,
        };
        Some(Self {
            key,
            tls: eleven::tls()?,
            budget,
            roles,
            file,
            digest,
            allowed,
            terms: URL_SAFE_NO_PAD.encode(Sha256::digest(policy.notice.as_bytes())),
            sockets: Arc::new(Semaphore::new(policy.service_connections.min(3))),
            active: AtomicBool::new(true),
            policy,
        })
    }

    pub fn valid(&self) -> bool {
        self.active.load(Ordering::Acquire) && now_ms() < self.policy.expires_at_ms
    }

    pub async fn unchanged(&self) -> bool {
        self.valid()
            && tokio::fs::read(&self.file)
                .await
                .is_ok_and(|bytes| <[u8; 32]>::from(Sha256::digest(bytes)) == self.digest)
    }

    pub fn notice(&self) -> &str {
        &self.policy.notice
    }
    pub fn automatic_owner(&self) -> Option<&str> {
        if !self.policy.automatic_npc_speech {
            return None;
        }
        self.policy.live_accounts.iter().next().map(String::as_str)
    }
    // Fixed categories only. Keep private launch diagnostics free of words,
    // client-supplied identifiers, credentials and raw provider errors.
    pub fn unavailable(&self, reason: &'static str) {
        if self.automatic_owner().is_some() {
            eprintln!("Online speech unavailable: {reason}");
        }
    }
    pub fn live(&self, account: &str) -> bool {
        self.valid() && !self.roles.is_empty() && self.policy.live_accounts.contains(account)
    }
    /// Role zero goes through the same exact lookup for an approved neutral
    /// reading. Never infer a missing binding from another listener's role.
    pub fn live_binding(&self, role: u16) -> Option<usize> {
        self.roles.get(&role).copied()
    }
    pub fn creator(&self, account: &str) -> bool {
        self.valid() && self.policy.audition_accounts.contains(account)
    }
    pub fn catalogue(&self) -> serde_json::Value {
        // Keep approved combinations intact. Never expose the provider ID,
        // tag text, pronunciation data or the list of cleared quotations.
        let voices: Vec<_> = self.policy.bindings.iter().filter(|b| b.audition)
            .map(|b| {
                let directions: Vec<_> = b.directions.keys().filter(|d| b.tag(d).is_some()).collect();
                json!({"id":b.id,"label":b.label,"model":b.model,"language":b.language,"directions":directions})
            })
            .collect();
        json!({"voices":voices,"notice":self.notice()})
    }
    pub fn live_plan(
        &self,
        host: &Host,
        binding: usize,
        purpose: Purpose,
        text: &str,
        direction: &str,
        performance: Option<&Performance>,
    ) -> Option<Plan> {
        let b = self.policy.bindings.get(binding)?;
        self.render(host, b, purpose, text, direction, performance)
    }
    pub fn audition(
        &self,
        host: &Host,
        model: &str,
        voice: &str,
        language: &str,
        text: &str,
        direction: &str,
    ) -> Option<Plan> {
        let b =
            self.policy.bindings.iter().find(|b| {
                b.audition && b.id == voice && b.model == model && b.language == language
            })?;
        self.render(host, b, Purpose::Audition, text, direction, None)
    }
    fn render(
        &self,
        host: &Host,
        b: &Binding,
        purpose: Purpose,
        text: &str,
        direction: &str,
        performance: Option<&Performance>,
    ) -> Option<Plan> {
        if text.trim().is_empty() || text.contains(['[', ']']) {
            return None;
        }
        // Only a complete, clear NPC reading can supply its acting cues.
        // A player or audition request cannot submit a script here.
        let text = performance.map_or(text, |p| p.script.as_str());
        if text.contains(['<', '>']) || text.chars().any(char::is_control) {
            return None;
        }
        let tag = b.tag(direction)?;
        let limit = self.policy.request_bytes.min(16384);
        if text.len() + tag.len() > limit {
            return None;
        }
        let bytes = host.fund(1024 + limit * 2)?;
        let rendered = if tag.is_empty() {
            text.to_owned()
        } else {
            format!("{tag} {text}")
        };
        // Private hosting and saved permissions are separate. Player sources
        // carry the author's send grant, rechecked through the last audio block.
        let automatic = match purpose {
            Purpose::Player => self.policy.automatic_player_speech,
            Purpose::Independent | Purpose::Reply => self.policy.automatic_npc_speech,
            Purpose::Audition => false,
        };
        if !automatic
            && !self
                .allowed
                .get(&(b.revision.clone(), purpose, direction.to_owned()))
                .is_some_and(|lines| lines.contains(&rendered))
        {
            return None;
        }

        let mut start = json!({"voices":[b.performer]});
        if let Some(dict) = &b.dictionary {
            start["pronunciation_dictionary_locators"] = json!([dict]);
        }
        let registration = start.to_string();
        let input = json!({"inputs":[{"voice_id":b.performer,"text":rendered}]}).to_string();
        if registration.len() + input.len() + 21 > limit {
            return None;
        }
        let units = (rendered.encode_utf16().count() as u64)
            .checked_mul(b.units_per_character)?
            .max(b.minimum_units);
        let maximum = units.checked_mul(b.micro_usd_per_unit)?;
        let purchase = VoicePurchase {
            id: nonce(),
            model: b.model.clone(),
            binding: b.revision.clone(),
            audition: purpose == Purpose::Audition,
            maximum,
            units,
        };
        Some(Plan {
            purchase,
            // The service accepts nonzero 32-bit seeds. Keep the performer's
            // sampling consistent across lines without sending character IDs.
            seed: u32::from_be_bytes(Sha256::digest(&b.performer)[..4].try_into().unwrap()).max(1),
            registration,
            input,
            _bytes: bytes,
        })
    }
}
