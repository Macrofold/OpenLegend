//! Saved writing belongs to an account and character. No cognition reader
//! receives these records. The ordinary gameplay commit owns each edit.
use crate::execution::{CoreMutation, ExecutionError};
use crate::experience::{ActorPrivacy, PersonalSourceRef};
use crate::host::retained_size::{HeapBytes, heap_sum, tree_node_bound};
use crate::host::{ByteBudget, ByteReservation, ResidentReservation};
use crate::install::InstallError;
use crate::knowledge::{CompletedKnowledgeEdit, journal_outcome};
use crate::plans::{GoalCueBinding, ObservedGoalCue, ObservedGoalCueInput};
use crate::records::{
    RecordEncodingError, RecordLedger, RecordSchema, RowEncoder, encode_marked_owners,
    encode_sparse_map_changes,
};
use crate::text::JsText;
use crate::values::{deserialize_present_option, is_safe_record_id};
use indexmap::IndexMap;
use serde::{Deserialize, Serialize, Serializer};
use sha2::{Digest, Sha256};
use std::{collections::BTreeSet, mem::size_of};

pub(crate) const FIELD: &str = "playerJournal";
pub(crate) const OWNERS: &str = "player_journal_owners";
pub(crate) const ENTRIES: &str = "player_journal_entries";
pub(crate) const ACCESS_FIELD: &str = "playerJournalAccess";
pub(crate) const ACCESS: &str = "player_journal_access";

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct JournalEdit {
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub entry_id: Option<String>,
    #[serde(
        default,
        deserialize_with = "crate::values::deserialize_present_safe_integer",
        skip_serializing_if = "Option::is_none"
    )]
    pub expected_revision: Option<u64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub text: Option<JsText>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub remind_after_seconds: Option<Option<f64>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub repeat_seconds: Option<Option<f64>>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub occurrence: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub occurrence_key: Option<String>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub observe_encounter: Option<Option<EncounterReminderEdit>>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub remove: Option<bool>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub remove_link: Option<usize>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub hidden: Option<bool>,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct EncounterReminderEdit {
    pub subject_id: String,
    pub repeat: bool,
}

impl JournalEdit {
    pub(crate) fn bytes(&self) -> usize {
        self.entry_id.as_ref().map_or(0, String::len)
            + self
                .text
                .as_ref()
                .map_or(0, |text| text.units_len().saturating_mul(4))
            + self.occurrence_key.as_ref().map_or(0, String::len)
            + self
                .observe_encounter
                .as_ref()
                .and_then(Option::as_ref)
                .map_or(0, |choice| choice.subject_id.len())
    }
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct JournalEntry {
    pub id: String,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    pub revision: u64,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    changed_order: u64,
    pub text: JsText,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub remind_at: Option<f64>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    pub repeat_seconds: Option<f64>,
    #[serde(default, deserialize_with = "deserialize_present_option", skip_serializing_if = "Option::is_none")]
    pending_timed: Option<PendingTimed>,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    encounter: Option<EncounterReminder>,
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub links: Vec<PersonalSourceRef>,
    #[serde(default, skip_serializing_if = "std::ops::Not::not")]
    pub hidden: bool,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct PendingTimed {
    first_due: f64,
    occurrence: f64,
    #[serde(deserialize_with = "crate::values::deserialize_safe_integer")]
    missed: u64,
}

fn timed_due(
    first: Option<f64>,
    every: Option<f64>,
    carried: Option<PendingTimed>,
    now: f64,
) -> (Option<PendingTimed>, Option<f64>) {
    let Some(first) = first else { return (carried, None) };
    let (due, next) = crate::time::review_occurrence(first, every, now);
    let Some(occurrence) = due else { return (carried, next) };
    let missed = every.map_or(0, |interval| ((occurrence - first) / interval).round() as u64);
    let pending = PendingTimed {
        first_due: carried.map_or(first, |previous| previous.first_due),
        occurrence,
        missed: missed.saturating_add(carried.map_or(0, |previous| previous.missed.saturating_add(1)))
            .min(crate::identity::MAX_SAFE_INTEGER),
    };
    (Some(pending), next)
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct EncounterReminder {
    cue: ObservedGoalCue,
    #[serde(
        default,
        deserialize_with = "deserialize_present_option",
        skip_serializing_if = "Option::is_none"
    )]
    dismissed: Option<String>,
}
impl EncounterReminder {
    fn pending(&self) -> Option<(&str, f64)> {
        self.cue
            .latest()
            .filter(|(key, _)| self.dismissed.as_deref() != Some(*key))
    }
    fn valid(&self) -> bool {
        matches!(self.cue.binding, GoalCueBinding::Encounter { .. })
            && self
                .cue
                .valid_saved(f64::MAX, crate::identity::MAX_SAFE_INTEGER)
            && self
                .dismissed
                .as_ref()
                .is_none_or(|key| self.cue.repeats() && is_safe_record_id(key))
    }
}
impl HeapBytes for EncounterReminder {
    fn heap_bytes(&self) -> Option<usize> {
        self.cue
            .heap_bytes()?
            .checked_add(self.dismissed.heap_bytes()?)
    }
}

impl JournalEntry {
    pub fn encounter_reminder(&self) -> Option<bool> {
        self.encounter.as_ref().map(|entry| entry.cue.repeats())
    }

    fn occurrence_key(&self, occurrence: &str) -> Option<String> {
        crate::encoding::json_record_digest(&(&self.id, occurrence)).ok()
    }

    fn timed_start(&self) -> Option<f64> {
        self.pending_timed.map(|pending| pending.first_due).or(self.remind_at)
    }

    fn empty(&self) -> bool {
        self.text.trim_is_empty() && self.timed_start().is_none() && self.encounter.is_none() && self.links.is_empty()
    }

    fn valid(&self, now: f64) -> bool {
        is_safe_record_id(&self.id)
            && self.text.units_len() <= 2000
            && self.remind_at.is_none_or(|at| at.is_finite() && at >= 0.0)
            && self.repeat_seconds.is_none_or(|every| {
                self.remind_at.is_some_and(|first| {
                    every.is_finite()
                        && every > 0.0
                        && (first + every).is_finite()
                        && first + every > first
                })
            })
            && self.encounter.as_ref().is_none_or(|cue| {
                self.timed_start().is_none() && self.repeat_seconds.is_none() && cue.valid()
            })
            && self.pending_timed.is_none_or(|pending| {
                (0.0..=pending.occurrence).contains(&pending.first_due)
                    && (0.0..=now).contains(&pending.occurrence)
                    && self.remind_at.is_none_or(|at| at > pending.occurrence)
            })
            && self.links.iter().enumerate().all(|(index, source)| {
                source.validate() && self.links[..index].iter().all(|earlier| earlier != source)
            })
    }
    fn bytes(&self) -> Option<usize> {
        // Each row funds its own map backing and live reminder index entries.
        let timed = usize::from(self.timed_start().is_some());
        let eligible = self.encounter.as_ref();
        let armed = usize::from(eligible.is_some_and(|cue| cue.cue.armed()));
        let matched = usize::from(eligible.is_some_and(|cue| cue.pending().is_some()));
        let ordered = timed + matched;
        heap_sum([
            4 * size_of::<Stored>(),
            (2 + ordered + armed).checked_mul(self.id.len())?,
            self.text.units_len().checked_mul(4)?,
            self.links.heap_bytes()?,
            self.encounter.heap_bytes()?,
            ordered.checked_mul(tree_node_bound::<(u64, String), ()>()?)?,
            armed.checked_mul(tree_node_bound::<String, ()>()?)?,
        ])
    }
}

struct Stored {
    entry: JournalEntry,
    _storage: ResidentReservation,
}
impl Serialize for Stored {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.entry.serialize(serializer)
    }
}
type Entries = IndexMap<String, Stored>;
#[derive(Default)]
struct Owner {
    entries: Entries,
    index: OwnerIndex,
}
#[derive(Default)]
struct OwnerIndex {
    revision: String,
    digest: [u8; 32],
    reminders: BTreeSet<(u64, String)>,
    encounters: BTreeSet<String>,
    encountered: BTreeSet<(u64, String)>,
}
type Owners = IndexMap<String, Owner>;

impl OwnerIndex {
    /// A note owns its reminder index and one contribution to this pagination
    /// stamp. Editing one note never re-encodes or copies its siblings.
    fn reflect(&mut self, entry: &JournalEntry, insert: bool) {
        let mut digest = Sha256::new();
        digest.update(entry.revision.to_be_bytes());
        digest.update(entry.changed_order.to_be_bytes());
        digest.update(entry.id.as_bytes());
        for (dest, part) in self.digest.iter_mut().zip(digest.finalize()) {
            *dest ^= part;
        }
        if let Some(at) = entry.timed_start() {
            let key = (if at == 0.0 { 0 } else { at.to_bits() }, entry.id.clone());
            if insert {
                self.reminders.insert(key);
            } else {
                self.reminders.remove(&key);
            }
        }
        if let Some(encounter) = &entry.encounter {
            if encounter.cue.armed() {
                if insert {
                    self.encounters.insert(entry.id.clone());
                } else {
                    self.encounters.remove(&entry.id);
                }
            }
            if let Some((_, at)) = encounter.pending() {
                let key = (if at == 0.0 { 0 } else { at.to_bits() }, entry.id.clone());
                if insert {
                    self.encountered.insert(key);
                } else {
                    self.encountered.remove(&key);
                }
            }
        }
        self.revision = crate::encoding::hex_bytes(&self.digest);
    }
}

impl Owner {
    fn insert(&mut self, id: String, row: Stored, index: usize) {
        self.index.reflect(&row.entry, true);
        self.entries.shift_insert(index, id, row);
    }

    fn remove(&mut self, id: &str) -> Option<(usize, Stored)> {
        let (position, _, prior) = self.entries.shift_remove_full(id)?;
        self.index.reflect(&prior.entry, false);
        Some((position, prior))
    }

    fn replace(&mut self, id: &str, next: Stored) -> Result<(usize, Stored), ExecutionError> {
        let (position, _, prior) = self
            .entries
            .get_full_mut(id)
            .ok_or(ExecutionError::Invariant)?;
        self.index.reflect(&prior.entry, false);
        self.index.reflect(&next.entry, true);
        Ok((position, std::mem::replace(prior, next)))
    }

    fn due(
        &self,
        now: f64,
        life: u64,
        privacy: Option<&ActorPrivacy>,
    ) -> (Option<&JournalEntry>, bool) {
        let due_time = |(time, _): &&(u64, String)| f64::from_bits(*time) <= now;
        let mut timed = self.index.reminders.iter().take_while(due_time);
        let mut seen = self.index.encountered.iter().take_while(due_time);
        let eligible = |(_, id): &&(u64, String)| {
            self.entries[id]
                .entry
                .encounter
                .as_ref()
                .is_some_and(|cue| cue.cue.eligible_match(life, privacy))
        };
        let first_time = timed.next();
        let first_seen = seen.find(eligible);
        let head = first_time
            .into_iter()
            .chain(first_seen)
            .min()
            .map(|(_, id)| &self.entries[id].entry);
        // One confirmed additional entry is enough. A run of revoked
        // encounters does not require another full scan just for this label.
        let more = match (first_time, first_seen) {
            (Some(_), Some(_)) => true,
            (Some(_), None) => timed.next().is_some(),
            (None, Some(_)) => seen.take(8).any(|entry| eligible(&entry)),
            (None, None) => false,
        };
        (head, more)
    }
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct JournalSuspension {
    suspended_at: f64,
}

struct StoredSuspension {
    suspension: JournalSuspension,
    _storage: ResidentReservation,
}
impl Serialize for StoredSuspension {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        self.suspension.serialize(serializer)
    }
}

#[derive(Default)]
pub(crate) struct Journal(Option<Owners>, Option<IndexMap<String, StoredSuspension>>);

fn owner_key(account: &str, actor: &str) -> Result<String, ExecutionError> {
    crate::encoding::json_record_digest(&(account, actor)).map_err(|_| ExecutionError::Invariant)
}

#[derive(Serialize, PartialEq, Clone)]
#[serde(rename_all = "camelCase")]
pub struct JournalReminder {
    pub id: String,
    pub revision: u64,
    pub occurrence: f64,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub occurrence_key: Option<String>,
    pub missed: u64,
    #[serde(skip_serializing_if = "std::ops::Not::not")]
    pub other_due: bool,
}

impl JournalEntry {
    pub(crate) fn reminder(&self, now: f64, other_due: bool) -> Option<JournalReminder> {
        if let Some((key, at)) = self.encounter.as_ref().and_then(EncounterReminder::pending) {
            return Some(JournalReminder {
                id: self.id.clone(),
                revision: self.revision,
                occurrence: at,
                occurrence_key: Some(self.occurrence_key(key)?),
                missed: 0,
                other_due,
            });
        }
        let pending = timed_due(self.remind_at, self.repeat_seconds, self.pending_timed, now).0?;
        Some(JournalReminder {
            id: self.id.clone(),
            revision: self.revision,
            occurrence: pending.occurrence,
            occurrence_key: None,
            missed: pending.missed,
            other_due,
        })
    }
}

pub struct JournalFilter<'a> {
    /// Already normalized selection terms. Search matches a literal substring.
    pub query: &'a str,
    pub from: Option<f64>,
    pub before: Option<f64>,
    pub include_hidden: bool,
}

impl JournalFilter<'_> {
    pub(crate) fn matches(&self, text: &JsText, scheduled: Option<f64>) -> bool {
        if (self.from.is_some() || self.before.is_some())
            && !scheduled.is_some_and(|time| {
                self.from.is_none_or(|from| time >= from)
                    && self.before.is_none_or(|before| time < before)
            })
        {
            return false;
        }
        if self.query.is_empty() {
            return true;
        }
        if let Some(value) = text.as_unicode() {
            value.to_lowercase().contains(self.query)
        } else {
            String::from_utf16_lossy(&text.units().collect::<Vec<_>>())
                .to_lowercase()
                .contains(self.query)
        }
    }
}

const JOURNAL_PAGE_ROWS: usize = 20;
const JOURNAL_SCAN_ROWS: usize = 128;

pub struct JournalSlice<'a, T> {
    rows: [Option<&'a T>; JOURNAL_PAGE_ROWS],
    pub next: Option<usize>,
    pub scan_limited: bool,
}

impl<'a, T> JournalSlice<'a, T> {
    pub fn rows(&self) -> impl Iterator<Item = &'a T> + '_ {
        self.rows.iter().map_while(|row| *row)
    }
}

/// Browse one bound insertion-order stream. Consume examined positions even
/// when no rows on this page match and leave unread positions for the next page.
pub(crate) fn journal_slice<'a, T>(
    end: usize,
    row: impl Fn(usize) -> &'a T,
    matches: impl Fn(&T) -> bool,
) -> JournalSlice<'a, T> {
    let mut page = JournalSlice {
        rows: [None; JOURNAL_PAGE_ROWS],
        next: None,
        scan_limited: false,
    };
    let start = end.saturating_sub(JOURNAL_SCAN_ROWS);
    let mut found = 0;
    let mut next = end;
    for at in (start..end).rev() {
        next = at;
        let entry = row(at);
        if !matches(entry) {
            continue;
        }
        page.rows[found] = Some(entry);
        found += 1;
        if found == JOURNAL_PAGE_ROWS {
            break;
        }
    }
    page.next = (next > 0).then_some(next);
    page.scan_limited = page.next.is_some() && found < JOURNAL_PAGE_ROWS;
    page
}

impl Journal {
    pub(crate) fn is_some(&self) -> bool {
        self.0.is_some()
    }

    pub(crate) fn access_is_some(&self) -> bool {
        self.1.is_some()
    }

    pub(crate) fn install(
        roots: Option<IndexMap<String, IndexMap<String, JournalEntry>>>,
        suspensions: Option<IndexMap<String, JournalSuspension>>,
        now: f64,
        budget: &ByteBudget,
    ) -> Result<Self, InstallError> {
        let present = roots.is_some();
        let mut owners = IndexMap::new();
        for (owner, entries) in roots.into_iter().flatten() {
            if owner.len() != 64
                || !owner.bytes().all(|byte| byte.is_ascii_hexdigit())
                || entries.is_empty()
            {
                return Err(InstallError::CurrentFormat);
            }
            let mut entries = entries;
            entries.sort_unstable_by(|_, a, _, b| a.changed_order.cmp(&b.changed_order));
            let mut owner_notes = Owner::default();
            let mut last_order = None;
            for (id, entry) in entries {
                if id != entry.id || !entry.valid(now) || last_order == Some(entry.changed_order) {
                    return Err(InstallError::CurrentFormat);
                }
                let reservation = budget
                    .reserve_record(entry.bytes().ok_or(InstallError::Capacity)?)
                    .map_err(|_| InstallError::Capacity)?;
                last_order = Some(entry.changed_order);
                owner_notes.insert(
                    id,
                    Stored {
                        entry,
                        _storage: reservation,
                    },
                    owner_notes.entries.len(),
                );
            }
            owners.insert(owner, owner_notes);
        }
        let access = suspensions.map(|rows| {
            rows.into_iter().map(|(id, suspension)| {
                if !owners.contains_key(&id) || !(0.0..=now).contains(&suspension.suspended_at) {
                    return Err(InstallError::CurrentFormat);
                }
                let stored = store_suspension(&id, suspension, budget).map_err(|_| InstallError::Capacity)?;
                Ok((id, stored))
            }).collect::<Result<IndexMap<_, _>, _>>()
        }).transpose()?;
        Ok(Self(present.then_some(owners), access))
    }

    pub(crate) fn view(
        &self,
        account: &str,
        actor: &str,
        at: f64,
        life: u64,
        privacy: Option<&ActorPrivacy>,
    ) -> Result<Option<(&str, Option<&JournalEntry>, bool)>, ExecutionError> {
        let Some(root) = &self.0 else { return Ok(None) };
        let key = owner_key(account, actor)?;
        let Some(owner) = root.get(&key) else {
            return Ok(None);
        };
        let (entry, more) = if self.suspension(&key).is_some() { (None, false) } else { owner.due(at, life, privacy) };
        Ok(Some((&owner.index.revision, entry, more)))
    }

    pub(crate) fn source(
        &self,
        account: &str,
        actor: &str,
        id: &str,
        revision: u64,
        index: usize,
    ) -> Result<Option<&PersonalSourceRef>, ExecutionError> {
        let key = owner_key(account, actor)?;
        Ok(self
            .0
            .as_ref()
            .and_then(|owners| owners.get(&key))
            .and_then(|owner| owner.entries.get(id))
            .filter(|stored| stored.entry.revision == revision)
            .and_then(|stored| stored.entry.links.get(index)))
    }

    /// Existing insertion order allows direct continuation without copying
    /// other owners or seeking through their entries.
    pub(crate) fn with_page<'a, T>(
        &'a self,
        account: &str,
        actor: &str,
        after: Option<(usize, &str)>,
        filter: &JournalFilter<'_>,
        consume: impl FnOnce(JournalSlice<'a, JournalEntry>, &'a str) -> T,
    ) -> Result<Option<T>, ExecutionError> {
        let owner = owner_key(account, actor)?;
        let Some(owner) = self.0.as_ref().and_then(|owners| owners.get(&owner)) else {
            return Ok(after.is_none().then(|| {
                consume(
                    JournalSlice {
                        rows: [None; JOURNAL_PAGE_ROWS],
                        next: None,
                        scan_limited: false,
                    },
                    "",
                )
            }));
        };
        let entries = &owner.entries;
        let end = match after {
            Some((end, revision)) if revision == owner.index.revision && end <= entries.len() => {
                end
            }
            Some(_) => return Ok(None),
            None => entries.len(),
        };
        let page = journal_slice(
            end,
            |index| &entries[index].entry,
            |entry| {
                (filter.include_hidden || !entry.hidden)
                    && filter.matches(&entry.text, entry.remind_at)
            },
        );
        Ok(Some(consume(page, &owner.index.revision)))
    }

    fn suspension(&self, key: &str) -> Option<f64> {
        self.1.as_ref()?.get(key).map(|row| row.suspension.suspended_at)
    }
}

fn store_suspension(
    key: &str,
    suspension: JournalSuspension,
    budget: &ByteBudget,
) -> Result<StoredSuspension, ExecutionError> {
    let storage = budget.reserve_record(4 * (size_of::<StoredSuspension>() + key.len()))?;
    Ok(StoredSuspension { suspension, _storage: storage })
}

struct EditUndo {
    owner: String,
    id: String,
    root_present: bool,
    owner_present: bool,
    preserve_position: bool,
    prior: Option<(usize, Stored)>,
    _storage: ByteReservation,
}

struct AccessUndo {
    owner: String,
    root_present: bool,
    prior: Option<StoredSuspension>,
    _storage: ByteReservation,
}

enum JournalChange {
    Entry(EditUndo),
    Access(AccessUndo),
}

#[derive(Default)]
pub(crate) struct JournalUndo(Vec<JournalChange>);
impl JournalUndo {
    pub(crate) fn checkpoint(&self) -> usize {
        self.0.len()
    }

    fn write(
        &mut self,
        journal: &mut Journal,
        owner: String,
        id: String,
        entry: Option<Stored>,
        preserve_position: bool,
        budget: &ByteBudget,
    ) -> Result<(), ExecutionError> {
        let root_present = journal.0.is_some();
        let owner_present = journal
            .0
            .as_ref()
            .is_some_and(|owners| owners.contains_key(&owner));
        if let Some(prior) = journal
            .0
            .as_ref()
            .and_then(|owners| owners.get(&owner))
            .and_then(|owner| owner.entries.get(&id))
        {
            budget.retain_record(&prior._storage)?;
        }
        let storage =
            budget.reserve(2 * size_of::<JournalChange>() + 2 * (owner.len() + id.len()) + 512)?;
        self.0
            .try_reserve(1)
            .map_err(|_| ExecutionError::Capacity)?;
        let owners = journal.0.get_or_insert_with(IndexMap::new);
        let record = owners.entry(owner.clone()).or_default();
        let prior = if preserve_position {
            Some(record.replace(&id, entry.ok_or(ExecutionError::Invariant)?)?)
        } else {
            let prior = record.remove(&id);
            if let Some(row) = entry {
                record.insert(id.clone(), row, record.entries.len());
            }
            prior
        };
        if record.entries.is_empty() {
            owners.shift_remove(&owner);
        }
        self.0.push(JournalChange::Entry(EditUndo {
            owner,
            id,
            root_present,
            owner_present,
            preserve_position,
            prior,
            _storage: storage,
        }));
        Ok(())
    }

    fn change_access(&mut self, journal: &mut Journal, owner: String, next: Option<StoredSuspension>,
        budget: &ByteBudget) -> Result<(), ExecutionError> {
        if let Some(prior) = journal.1.as_ref().and_then(|rows| rows.get(&owner)) {
            budget.retain_record(&prior._storage)?;
        }
        let root_present = journal.1.is_some();
        let storage = budget.reserve(2 * size_of::<JournalChange>() + 2 * owner.len() + 256)?;
        self.0.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
        let access = journal.1.get_or_insert_with(IndexMap::new);
        let prior = match next {
            Some(row) => access.insert(owner.clone(), row),
            None => access.swap_remove(&owner),
        };
        self.0.push(JournalChange::Access(AccessUndo { owner, root_present, prior, _storage: storage }));
        Ok(())
    }

    pub(crate) fn rollback(&mut self, journal: &mut Journal, before: usize) {
        while self.0.len() > before {
            let undo = match self.0.pop().expect("retained Journal inverse") {
                JournalChange::Entry(edit) => edit,
                JournalChange::Access(edit) => {
                    if edit.root_present {
                        let access = journal.1.as_mut().expect("retained Journal access root");
                        if let Some(prior) = edit.prior {
                            access.insert(edit.owner, prior);
                        } else {
                            access.swap_remove(&edit.owner);
                        }
                    } else {
                        journal.1 = None;
                    }
                    continue;
                }
            };
            if let Some(owners) = &mut journal.0 {
                if !undo.owner_present {
                    owners.shift_remove(&undo.owner);
                } else {
                    let owner = owners.entry(undo.owner).or_default();
                    if undo.preserve_position {
                        let (_, prior) = undo.prior.expect("in-place Journal inverse");
                        owner
                            .replace(&undo.id, prior)
                            .expect("in-place Journal owner");
                    } else {
                        owner.remove(&undo.id);
                        if let Some((ordinal, prior)) = undo.prior {
                            owner.insert(undo.id, prior, ordinal);
                        }
                    }
                }
            }
            if !undo.root_present {
                journal.0 = None;
            }
        }
    }

    pub(crate) fn encode(
        &self,
        state: &Journal,
        schema: &RecordSchema,
        ledger: &RecordLedger,
        output: &mut RowEncoder<'_>,
        budget: &ByteBudget,
    ) -> Result<(), RecordEncodingError> {
        if self.0.is_empty() {
            return Ok(());
        }
        let error = || RecordEncodingError("Private journal selection exceeds capacity.");
        let _selection = budget
            .reserve(self.0.len().checked_mul(512).ok_or_else(error)?)
            .map_err(|_| error())?;
        let mut marked = IndexMap::<&str, bool>::new();
        let mut selected = IndexMap::<&str, IndexMap<&str, Option<&Stored>>>::new();
        let mut access = IndexMap::new();
        for change in &self.0 {
            let undo = match change {
                JournalChange::Entry(edit) => edit,
                JournalChange::Access(edit) => {
                    access.entry(edit.owner.as_str()).or_insert(edit.prior.as_ref());
                    continue;
                }
            };
            marked.entry(&undo.owner).or_insert(undo.owner_present);
            selected
                .entry(&undo.owner)
                .or_default()
                .entry(&undo.id)
                .or_insert(undo.prior.as_ref().map(|(_, prior)| prior));
        }
        if !access.is_empty() {
            encode_sparse_map_changes(
                schema, ledger, ACCESS, &["world"], Some(ACCESS_FIELD), &access,
                state.1.as_ref(), true,
                |_| Ok((Vec::new(), budget.reserve(0).map_err(|_| error())?)),
                output, budget,
            )?;
        }
        encode_marked_owners(
            ledger,
            OWNERS,
            FIELD,
            &marked,
            state.0.as_ref(),
            true,
            false,
            output,
            budget,
        )?;
        for (owner, rows) in selected {
            encode_sparse_map_changes(
                schema,
                ledger,
                ENTRIES,
                &["world", FIELD, owner],
                None,
                &rows,
                state
                    .0
                    .as_ref()
                    .and_then(|owners| owners.get(owner))
                    .map(|owner| &owner.entries),
                true,
                |_| Ok((Vec::new(), budget.reserve(0).map_err(|_| error())?)),
                output,
                budget,
            )?;
        }
        Ok(())
    }
}

/// Apply one protected grant or binding change at the accepted game cut.
/// Resuming visits only this owner's due timers and armed encounters. Its
/// note edits and marker share the enclosing candidate's undo and save.
pub(crate) fn set_access(
    core: &mut CoreMutation<'_>,
    account: &str,
    actor: &str,
    can_play: bool,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let key = owner_key(account, actor)?;
    let journal = &core.state.reception.journal;
    let Some(owner) = journal.0.as_ref().and_then(|owners| owners.get(&key)) else {
        return Ok(());
    };
    let now = core.state.physical.header.sim_time;
    let suspended_at = journal.suspension(&key);
    if !can_play {
        if suspended_at.is_none() {
            let marker = store_suspension(&key, JournalSuspension { suspended_at: now }, budget)?;
            core.journal.player_journal.change_access(&mut core.state.reception.journal, key, Some(marker), budget)?;
        }
        return Ok(());
    }
    let Some(suspended_at) = suspended_at else { return Ok(()) };
    let life = core.state.physical.entities.get(actor).and_then(|person| person.physical_life()).unwrap_or(0);
    let mut selection = budget.reserve(0)?;
    let mut entries = Vec::new();
    for id in owner.index.reminders.iter().take_while(|(at, _)| f64::from_bits(*at) <= now)
        .map(|(_, id)| id).chain(&owner.index.encounters)
    {
        selection.resize(selection.bytes().checked_add(2 * size_of::<String>() + id.len())
            .ok_or(ExecutionError::Capacity)?)?;
        entries.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
        entries.push(id.clone());
    }
    for id in entries {
        let prior = &core.state.reception.journal.0.as_ref().ok_or(ExecutionError::Invariant)?[&key].entries[&id].entry;
        let new_schedule = prior.remind_at.and_then(|first| {
            let (latest, next) = crate::time::review_occurrence(first, prior.repeat_seconds, now);
            latest.filter(|at| *at > suspended_at).map(|_| next)
        });
        let observed = prior.encounter.as_ref().map(|entry| {
            crate::plans::encounter_match(core.state, actor, life, &entry.cue, None)
        }).transpose()?.flatten();
        if new_schedule.is_none() && observed.is_none() {
            continue;
        }
        let before = prior.bytes().ok_or(ExecutionError::Capacity)?;
        let extra = observed.map_or(Some(0), |matched| matched.bytes()).ok_or(ExecutionError::Capacity)?;
        let mut storage = budget.reserve(before.checked_add(extra).ok_or(ExecutionError::Capacity)?)?;
        let mut next = prior.clone();
        if let Some(next_at) = new_schedule {
            // Only the old eligible window can contribute misses. Leave the
            // next opportunity on the original cadence across the gap.
            next.pending_timed = timed_due(prior.remind_at, prior.repeat_seconds, prior.pending_timed, suspended_at).0;
            next.remind_at = next_at;
            if next.remind_at.is_none() {
                next.repeat_seconds = None;
            }
        }
        if let Some(matched) = observed {
            let Some(GoalCueBinding::Encounter { first_episode, .. }) = next.encounter.as_mut().map(|note| &mut note.cue.binding) else {
                return Err(ExecutionError::Invariant);
            };
            // Do not overwrite an earlier eligible occurrence or a dismissal.
            // An anonymous body can still become recognized after regrant.
            *first_episode = matched.key().to_owned();
        }
        let row = if next.empty() {
            None
        } else {
            storage.resize(next.bytes().ok_or(ExecutionError::Capacity)?)?;
            Some(Stored { entry: next, _storage: budget.adopt_record(storage)? })
        };
        let preserve = row.is_some();
        core.journal.player_journal.write(&mut core.state.reception.journal, key.clone(), id, row, preserve, budget)?;
    }
    core.journal.player_journal.change_access(&mut core.state.reception.journal, key, None, budget)
}

pub(crate) fn edit(
    core: &mut CoreMutation<'_>,
    account: &str,
    actor: &str,
    request: &str,
    input: &JournalEdit,
    source: Option<&PersonalSourceRef>,
    budget: &ByteBudget,
) -> Result<CompletedKnowledgeEdit, ExecutionError> {
    let fail = |message: &str| journal_outcome(false, "invalid-journal", message, budget);
    let owner = owner_key(account, actor)?;
    let id = match &input.entry_id {
        Some(id) if is_safe_record_id(id) => id.clone(),
        None if input.expected_revision.is_none() => {
            let key = crate::encoding::json_record_digest(&(&owner, request))
                .map_err(|_| ExecutionError::Invariant)?;
            format!("note:{key}")
        }
        _ => return fail("Choose a current Journal note."),
    };
    let journal = &core.state.reception.journal;
    if journal.suspension(&owner).is_some() {
        return fail("Journal access is unavailable.");
    }
    let rows = journal
        .0
        .as_ref()
        .and_then(|owners| owners.get(&owner))
        .map(|owner| &owner.entries);
    let prior = rows.and_then(|rows| rows.get_full(&id));
    if prior.map(|(_, _, value)| value.entry.revision) != input.expected_revision
        || prior.is_some() != input.entry_id.is_some()
    {
        return fail("This note has changed. Read it again before editing.");
    }
    let remove = input.remove == Some(true);
    let mut entry = None;
    if remove {
        if prior.is_none()
            || input.text.is_some()
            || input.remind_after_seconds.is_some()
            || source.is_some()
            || input.remove_link.is_some()
            || input.hidden.is_some()
            || input.repeat_seconds.is_some()
            || input.occurrence.is_some()
            || input.occurrence_key.is_some()
            || input.observe_encounter.is_some()
        {
            return fail("Choose an existing note to remove.");
        }
    } else {
        let now = core.state.physical.header.sim_time;
        let previous = prior.map(|(_, _, value)| &value.entry);
        let mut remind_at = match input.remind_after_seconds {
            None => prior.and_then(|(_, _, value)| value.entry.remind_at),
            Some(None) => None,
            Some(Some(seconds))
                if seconds > 0.0 && (now + seconds).is_finite() && now + seconds > now =>
            {
                Some(now + seconds)
            }
            Some(Some(_)) => return fail("Choose a time in the future."),
        };
        let mut repeat_seconds = match input.repeat_seconds {
            Some(Some(every))
                if input.remind_after_seconds.flatten().is_some()
                    && every.is_finite()
                    && every > 0.0
                    && remind_at.is_some_and(|first| {
                        (first + every).is_finite() && first + every > first
                    }) =>
            {
                Some(every)
            }
            Some(Some(_)) => {
                return fail("Choose a first reminder and a useful interval between repeats.");
            }
            Some(None) => None,
            None => previous.and_then(|entry| entry.repeat_seconds),
        };
        let previous_cue = previous.and_then(|entry| entry.encounter.as_ref());
        let mut pending_timed = previous.and_then(|entry| entry.pending_timed).filter(|_| {
            input.remind_after_seconds.is_none() && input.repeat_seconds.is_none()
                && !matches!(&input.observe_encounter, Some(Some(_)))
        });
        let mut cue_storage = budget.reserve(
            previous_cue
                .map_or(Some(0), HeapBytes::heap_bytes)
                .ok_or(ExecutionError::Capacity)?,
        )?;
        let mut encounter = match &input.observe_encounter {
            Some(Some(selection)) => {
                if input.remind_after_seconds.flatten().is_some()
                    || input.repeat_seconds.flatten().is_some()
                    || !is_safe_record_id(&selection.subject_id)
                {
                    return fail("Choose an encounter or a scheduled time for this note.");
                }
                let subject_storage = budget.reserve(selection.subject_id.len())?;
                let request = ObservedGoalCueInput::NextEncounter {
                    subject_id: selection.subject_id.clone(),
                    repeat: selection.repeat,
                };
                let Some(cue) =
                    crate::plans::arm_goal_cue(core.state, actor, &request, None, &mut cue_storage)?
                else {
                    return fail("Choose a person you recognize here.");
                };
                drop(subject_storage);
                remind_at = None;
                repeat_seconds = None;
                Some(EncounterReminder {
                    cue,
                    dismissed: None,
                })
            }
            Some(None) => None,
            None if input.remind_after_seconds.flatten().is_some() => None,
            None => previous_cue.cloned(),
        };
        if input.occurrence.is_some() || input.occurrence_key.is_some() {
            if input.remind_after_seconds.is_some()
                || input.repeat_seconds.is_some()
                || input.text.is_some()
                || input.hidden.is_some()
                || input.remove_link.is_some()
                || source.is_some()
                || input.observe_encounter.is_some()
            {
                return fail("Dismiss the displayed reminder on its own.");
            }
            let stale = "This reminder has changed. Read it again before dismissing it.";
            if let Some(pending) = encounter.as_mut() {
                let Some((key, at)) = pending.pending() else {
                    return fail(stale);
                };
                let life = core
                    .state
                    .physical
                    .entities
                    .get(actor)
                    .and_then(|person| person.physical_life())
                    .unwrap_or(0);
                let privacy = core
                    .state
                    .experience
                    .actor(actor)
                    .map(|history| &history.privacy);
                if !pending.cue.eligible_match(life, privacy)
                    || input.occurrence_key.is_none()
                    || input.occurrence != Some(at)
                    || previous.and_then(|note| note.occurrence_key(key)).as_ref()
                        != input.occurrence_key.as_ref()
                {
                    return fail(stale);
                }
                if pending.cue.repeats() {
                    cue_storage.resize(
                        cue_storage
                            .bytes()
                            .checked_add(key.len())
                            .ok_or(ExecutionError::Capacity)?,
                    )?;
                    pending.dismissed = Some(key.to_owned());
                } else {
                    encounter = None;
                }
            } else {
                let (Some(occurrence), None) = (input.occurrence, input.occurrence_key.as_ref())
                else {
                    return fail(stale);
                };
                let (due, next) = timed_due(remind_at, repeat_seconds, pending_timed, now);
                if !due.is_some_and(|pending| pending.occurrence == occurrence) {
                    return fail(stale);
                }
                remind_at = next;
                pending_timed = None;
            }
        }
        if remind_at.is_none() {
            repeat_seconds = None;
        }
        let text = input
            .text
            .as_ref()
            .or_else(|| previous.map(|entry| &entry.text));
        if text.is_some_and(|text| text.units_len() > 2000) {
            return fail("This note is too long.");
        }
        let prior_links = previous.map_or(&[][..], |note| note.links.as_slice());
        if input
            .remove_link
            .is_some_and(|index| index >= prior_links.len())
        {
            return fail("Choose a link from this note.");
        }
        if source.is_some_and(|source| !source.validate()) {
            return fail("The selected memory is unavailable.");
        }
        let capacity = prior_links
            .iter()
            .chain(source)
            .try_fold(size_of::<PersonalSourceRef>(), |bytes, reference| {
                bytes
                    .checked_add(size_of::<PersonalSourceRef>())?
                    .checked_add(reference.heap_bytes()?)
            })
            .ok_or(ExecutionError::Capacity)?;
        let _links = budget.reserve(capacity)?;
        let mut links = prior_links.to_vec();
        if let Some(index) = input.remove_link {
            links.remove(index);
        }
        if let Some(source) = source.filter(|source| !links.contains(source)) {
            links.push(source.clone());
        }
        let hidden = input
            .hidden
            .unwrap_or_else(|| previous.is_some_and(|note| note.hidden));
        if text.is_none_or(JsText::trim_is_empty)
            && remind_at.is_none()
            && pending_timed.is_none()
            && encounter.is_none()
            && links.is_empty()
        {
            if prior.is_none() {
                return fail("Add writing, a memory, or a reminder.");
            }
        } else {
            let revision = match input.expected_revision {
                Some(prior) if prior < crate::identity::MAX_SAFE_INTEGER => prior + 1,
                Some(_) => return fail("This note cannot accept more edits."),
                None => 0,
            };
            let changed_order = match rows.and_then(IndexMap::last) {
                Some((_, row)) if row.entry.changed_order < crate::identity::MAX_SAFE_INTEGER => {
                    row.entry.changed_order + 1
                }
                Some(_) => return fail("The Journal cannot accept more edits."),
                None => 0,
            };
            let row = JournalEntry {
                id: id.clone(),
                revision,
                changed_order,
                text: text.cloned().unwrap_or_default(),
                remind_at,
                repeat_seconds,
                pending_timed,
                encounter,
                links,
                hidden,
            };
            let storage = budget.reserve_record(row.bytes().ok_or(ExecutionError::Capacity)?)?;
            entry = Some(Stored {
                entry: row,
                _storage: storage,
            });
        }
    }
    let revision = entry.as_ref().map(|row| row.entry.revision);
    core.journal.player_journal.write(
        &mut core.state.reception.journal,
        owner,
        id.clone(),
        entry,
        false,
        budget,
    )?;
    journal_outcome(true, "journal-updated", "Journal updated.", budget)?
        .with_plans_change(crate::knowledge::PlansChangeReceipt::Note { id, revision })
}

/// Only the controlling account's armed notes can match an actual received
/// visual encounter. Update the row without changing the player's text edit
/// revision or existing note order. The occurrence key fences dismissal.
pub(crate) fn receive_encounters(
    core: &mut CoreMutation<'_>,
    actor: &str,
    recognition: Option<crate::plans::EncounterRecognition<'_>>,
    budget: &ByteBudget,
) -> Result<(), ExecutionError> {
    let state = &*core.state;
    let Some(account) = state
        .administration
        .authorship
        .player_account_ids
        .get(actor)
    else {
        return Ok(());
    };
    let Some(person) = state
        .physical
        .entities
        .get(actor)
        .and_then(|entity| entity.actor.as_ref())
        .filter(|person| person.controller == "player")
    else {
        return Ok(());
    };
    let root = &state.reception.journal;
    if root.0.as_ref().is_none_or(IndexMap::is_empty) {
        return Ok(());
    }
    let key = owner_key(account, actor)?;
    if root.suspension(&key).is_some() {
        return Ok(());
    }
    let Some(owner) = root.0.as_ref().and_then(|owners| owners.get(&key)) else {
        return Ok(());
    };
    let life = person.physical_life.unwrap_or(0);
    let mut edits = Vec::<(String, Stored)>::new();
    let mut selection = budget.reserve(0)?;
    for id in &owner.index.encounters {
        let previous = &owner.entries[id].entry;
        let cue = previous
            .encounter
            .as_ref()
            .ok_or(ExecutionError::Invariant)?;
        let Some(matched) = crate::plans::encounter_match(state, actor, life, &cue.cue, recognition)? else {
            continue;
        };
        let bytes = previous
            .bytes()
            .and_then(|n| n.checked_add(matched.bytes()?))
            .ok_or(ExecutionError::Capacity)?;
        selection.resize(
            selection
                .bytes()
                .checked_add(2 * size_of::<(String, Stored)>() + id.len())
                .ok_or(ExecutionError::Capacity)?,
        )?;
        edits.try_reserve(1).map_err(|_| ExecutionError::Capacity)?;
        let mut storage = budget.reserve(bytes)?;
        let mut entry = previous.clone();
        let after = entry.encounter.as_mut().ok_or(ExecutionError::Invariant)?;
        after.cue.record(matched);
        after.dismissed = None;
        storage.resize(entry.bytes().ok_or(ExecutionError::Capacity)?)?;
        edits.push((
            id.clone(),
            Stored {
                entry,
                _storage: budget.adopt_record(storage)?,
            },
        ));
    }
    for (id, next) in edits {
        core.journal.player_journal.write(
            &mut core.state.reception.journal,
            key.clone(),
            id,
            Some(next),
            true,
            budget,
        )?;
    }
    Ok(())
}
