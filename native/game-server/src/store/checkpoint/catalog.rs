//! File ordering and retention use the same immutable metadata as the
//! stopped recovery reader. A failed capture never enters rotation.

use super::{
    CheckpointFormat, FILE_BUFFER, METADATA, Metadata, MetadataKind, capture::CaptureError, file,
};
use crate::store::{Store, StoreError};
use openlegend_simulation::encoding::hex_bytes;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::cmp::Ordering;
use std::fs::{self, File};
use std::io::{self, BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::sync::Arc;

const PAGE: usize = 100;
// A page may keep the bounded manifests until it has selected and returned
// its summaries. Another manifest can be decoding at the same time.
pub(super) const LIST_WORKSPACE: usize = (2 * (PAGE + 2) + 8) * METADATA;

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(crate) struct CheckpointCursor {
    id: String,
    created_at: String,
    #[serde(skip_serializing_if = "Option::is_none")]
    sequence: Option<u64>,
}

impl CheckpointCursor {
    pub(crate) fn valid(&self) -> bool {
        valid_id(&self.id)
            && chrono::DateTime::parse_from_rfc3339(&self.created_at).is_ok()
            && self
                .sequence
                .is_none_or(|value| value <= crate::store::MAX_SAFE_INTEGER)
    }

    fn of(point: &Metadata) -> Self {
        Self {
            id: point.id.clone(),
            created_at: point.created_at.clone(),
            sequence: point.sequence,
        }
    }
}

pub(crate) fn valid_id(id: &str) -> bool {
    id == super::pre_load::ID || (id.len() == 36 && uuid::Uuid::parse_str(id).is_ok())
}

#[derive(Clone, Serialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct CheckpointSummary {
    #[serde(skip)]
    pub(crate) origin: Option<crate::lab::Proof>,
    #[serde(flatten)]
    position: CheckpointCursor,
    #[serde(skip_serializing_if = "Option::is_none")]
    revision: Option<u64>,
    label: String,
    sim_time: f64,
    kind: MetadataKind,
    compatible: bool,
}

#[derive(Default)]
pub(super) struct Catalog {
    pub(super) saves: Vec<CheckpointSummary>,
    pub(super) next: Option<CheckpointCursor>,
    pub(super) unavailable: usize,
    pub(super) bytes: u64,
}

pub(super) fn list(
    root: &Path,
    world: &str,
    before: Option<&CheckpointCursor>,
    contract: &CheckpointFormat,
    protected: Option<&str>,
    namespace: Option<uuid::Uuid>,
    source: Option<&crate::lab::Proof>,
) -> Result<Catalog, CaptureError> {
    let mut result = Catalog::default();
    let entries = match fs::read_dir(root) {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(result),
        Err(error) => return Err(error.into()),
    };
    let mut points = Vec::with_capacity(PAGE + 2);
    let mut found_protected = false;
    for entry in entries {
        let entry = entry?;
        if !entry.file_type()?.is_dir() {
            continue;
        }
        let name = entry.file_name();
        let Some(id) = name.to_str() else { continue };
        let directory = entry.path();
        result.bytes = ["metadata.json", "world.jsonl"]
            .iter()
            .filter_map(|name| fs::symlink_metadata(directory.join(name)).ok())
            .filter(|entry| entry.is_file())
            .fold(result.bytes, |total, entry| {
                total.saturating_add(entry.len())
            });
        if id.len() != 36 || uuid::Uuid::parse_str(id).is_err() {
            continue;
        }
        let Ok(mut point) = read_manifest(&directory) else {
            result.unavailable += 1;
            continue;
        };
        if point.world_id != world
            || point.lab_namespace != namespace
            || (point.kind == Some(MetadataKind::Recovery) && protected != Some(id))
        {
            continue;
        }
        if protected == Some(id) && point.kind != Some(MetadataKind::Recovery) {
            // Count the missing predecessor once, after the scan.
            continue;
        }
        if point.kind != Some(MetadataKind::Recovery) && !named_point(&point, namespace)
            || !point.valid(id, world, contract)
            || !has_body(&directory, &point, contract)
        {
            result.unavailable += 1;
            continue;
        }
        if point.kind == Some(MetadataKind::Recovery) {
            found_protected = true;
            point.id = super::pre_load::ID.to_owned();
        }
        // Page only readable points. The cursor itself contains an ID and time.
        if namespace.is_some() && point.origin.is_some() && point.origin.as_ref() != source {
            continue;
        }
        if before.is_some_and(|cursor| {
            !compare(&point, &cursor.id, &cursor.created_at, cursor.sequence).is_gt()
        }) {
            continue;
        }
        points.push(point);
        if points.len() > PAGE + 1 {
            points.sort_unstable_by(compare_points);
            points.pop();
        }
    }
    points.sort_unstable_by(compare_points);
    if points.len() > PAGE {
        points.pop();
        result.next = points.last().map(CheckpointCursor::of);
    }
    result.unavailable += usize::from(protected.is_some() && !found_protected);
    result.saves = points.into_iter().map(CheckpointSummary::from).collect();
    Ok(result)
}

impl From<Metadata> for CheckpointSummary {
    fn from(point: Metadata) -> Self {
        Self {
            position: CheckpointCursor::of(&point),
            origin: point.origin,
            revision: point.revision,
            label: point.label,
            sim_time: point.sim_time,
            kind: point.kind.unwrap_or(MetadataKind::Manual),
            compatible: true,
        }
    }
}

fn compare_points(left: &Metadata, right: &Metadata) -> Ordering {
    compare(left, &right.id, &right.created_at, right.sequence)
}

fn compare(left: &Metadata, id: &str, at: &str, sequence: Option<u64>) -> Ordering {
    sequence
        .unwrap_or(0)
        .cmp(&left.sequence.unwrap_or(0))
        .then_with(|| at.cmp(left.created_at.as_str()))
        .then_with(|| id.cmp(left.id.as_str()))
}

fn named_point(point: &Metadata, namespace: Option<uuid::Uuid>) -> bool {
    point.lab_namespace == namespace
        && (point.kind == Some(MetadataKind::Manual)
            || (namespace.is_some() && point.kind == Some(MetadataKind::Scenario)))
}

pub(super) fn delete(
    root: &Path,
    world: &str,
    id: &str,
    namespace: Option<uuid::Uuid>,
    authorize: impl FnOnce() -> Result<(), crate::world::WorldError>,
) -> Result<(), CaptureError> {
    let directory = root.join(id);
    match fs::symlink_metadata(&directory) {
        Err(error) if error.kind() == io::ErrorKind::NotFound => {
            authorize()?;
            return Ok(());
        }
        Err(error) => return Err(error.into()),
        Ok(entry) if entry.is_dir() => {}
        Ok(_) => return Err(StoreError::InvalidRecord.into()),
    }
    let point = read_manifest(&directory)?;
    if point.id != id || point.world_id != world || !named_point(&point, namespace) {
        return Err(CaptureError::Conflict);
    }
    authorize()?;
    fs::remove_dir_all(&directory)?;
    File::open(root)?.sync_all()?;
    Ok(())
}

pub(super) fn highest_sequence(
    root: &Path,
    world: &str,
    contract: &CheckpointFormat,
) -> Result<u64, CaptureError> {
    let entries = match fs::read_dir(root) {
        Ok(entries) => entries,
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(0),
        Err(error) => return Err(error.into()),
    };
    let mut highest = 0;
    for entry in entries {
        if let Some(record) = metadata(entry?, world, contract) {
            highest = highest.max(record.sequence.unwrap_or(0));
        }
    }
    Ok(highest)
}

impl Store {
    pub(super) async fn rotate_checkpoints(
        self: &Arc<Self>,
        root: PathBuf,
        world: &str,
        retention: usize,
        kind: MetadataKind,
        protected: Option<String>,
    ) -> Result<(), CaptureError> {
        let storage = Arc::clone(self);
        let world_id = world.to_owned();
        let (deleted, operation) = tokio::task::spawn_blocking(move || {
            let _custody = storage
                .budget
                .reserve(FILE_BUFFER)
                .map_err(|_| StoreError::Capacity)?;
            rotate_files(
                &root,
                &world_id,
                retention,
                &storage.schema.checkpoint,
                kind,
                protected.as_deref(),
            )
        })
        .await
        .map_err(|_| CaptureError::Format)??;
        let mut cleanup = Ok(());
        for id in deleted {
            if let Err(error) = self.release_checkpoint_assets(world, &id, false).await {
                cleanup = Err(error.into());
            }
        }
        operation.and(cleanup)
    }
}

fn rotate_files(
    root: &Path,
    world: &str,
    retention: usize,
    contract: &CheckpointFormat,
    kind: MetadataKind,
    protected: Option<&str>,
) -> Result<(Vec<String>, Result<(), CaptureError>), CaptureError> {
    let mut points = Vec::new();
    for entry in fs::read_dir(root)? {
        if let Some(point) = metadata(entry?, world, contract)
            && point.kind == Some(kind)
        {
            points.push(point);
        }
    }
    points.sort_unstable_by(compare_points);
    let supported: Vec<usize> = points
        .iter()
        .enumerate()
        .filter(|(_, point)| digest_matches(root, point, contract, None).unwrap_or(false))
        .take(retention)
        .map(|(index, _)| index)
        .collect();
    if supported.len() < retention {
        return Ok((Vec::new(), Ok(())));
    }
    let mut deleted = Vec::new();
    let removed = (|| {
        for (index, point) in points.into_iter().enumerate() {
            if !supported.contains(&index) && protected != Some(&point.id) {
                fs::remove_dir_all(root.join(&point.id))?;
                deleted.push(point.id);
            }
        }
        Ok(())
    })();
    if !deleted.is_empty() {
        File::open(root)?.sync_all()?;
    }
    Ok((deleted, removed))
}

fn metadata(entry: fs::DirEntry, world: &str, contract: &CheckpointFormat) -> Option<Metadata> {
    let name = entry.file_name();
    let id = name.to_str()?;
    read_metadata(&entry.path(), id, world, contract)
}

pub(super) fn read_metadata(
    directory: &Path,
    id: &str,
    world: &str,
    contract: &CheckpointFormat,
) -> Option<Metadata> {
    let metadata = valid_manifest(directory, id, world, contract).ok().flatten()?;
    has_body(directory, &metadata, contract).then_some(metadata)
}

/// Only an absent UUID directory permits Create to start a new capture.
/// An incomplete slot must stay intact even if its result cannot be confirmed.
fn valid_manifest(
    directory: &Path,
    id: &str,
    world: &str,
    contract: &CheckpointFormat,
) -> Result<Option<Metadata>, CaptureError> {
    if id.len() != 36 || uuid::Uuid::parse_str(id).is_err() {
        return Err(CaptureError::Damaged);
    }
    match fs::symlink_metadata(directory) {
        Err(error) if error.kind() == io::ErrorKind::NotFound => return Ok(None),
        Err(error) => return Err(error.into()),
        Ok(entry) if entry.is_dir() => (),
        Ok(_) => return Err(CaptureError::Damaged),
    }
    let point = read_manifest(directory)?;
    if !point.valid(id, world, contract) {
        return Err(CaptureError::Damaged);
    }
    Ok(Some(point))
}

fn read_manifest(directory: &Path) -> Result<Metadata, CaptureError> {
    super::read_json_member(&directory.join("metadata.json"), METADATA).map_err(Into::into)
}

fn has_body(directory: &Path, metadata: &Metadata, limit: &CheckpointFormat) -> bool {
    file(&directory.join("world.jsonl"), limit.bytes)
        .ok()
        .and_then(|payload| payload.metadata().ok())
        .is_some_and(|payload| payload.len() == metadata.bytes as u64)
}

pub(super) fn verify_repeated_manual(
    root: &Path,
    world: &str,
    id: &str,
    label: &str,
    expected: MetadataKind,
    store: &Store,
) -> Result<Option<Metadata>, CaptureError> {
    let contract = &store.schema.checkpoint;
    let directory = root.join(id);
    let Some(point) = valid_manifest(&directory, id, world, contract)? else {
        return Ok(None);
    };
    if point.kind != Some(expected) || point.label != label {
        return Err(CaptureError::Conflict);
    }
    if point.revision.is_none() || !digest_matches(root, &point, contract, Some(&store.budget))? {
        return Err(CaptureError::Damaged);
    }
    File::open(root)?.sync_all()?;
    Ok(Some(point))
}

fn digest_matches(
    root: &Path,
    metadata: &Metadata,
    contract: &CheckpointFormat,
    verify_header: Option<&super::ByteBudget>,
) -> Result<bool, CaptureError> {
    let input = file(&root.join(&metadata.id).join("world.jsonl"), contract.bytes)?;
    if input.metadata()?.len() != metadata.bytes as u64 {
        return Ok(false);
    }
    let mut reader = BufReader::with_capacity(FILE_BUFFER, input);
    let mut digest = Sha256::new();
    let mut length = 0;
    // An exact receipt discloses the revision and Lab origin. Bind both
    // to the hashed bytes in the same pass. Rotation only checks integrity.
    if let Some(budget) = verify_header {
        let size = contract.row_bytes.checked_add(1).ok_or(StoreError::Capacity)?;
        let _line = budget.reserve(size).map_err(|_| StoreError::Capacity)?;
        let mut scratch = Vec::with_capacity(size);
        let Some(text) = super::read_line(
            &mut reader, &mut scratch, contract.row_bytes, &mut digest, &mut length,
        )? else { return Ok(false) };
        let Some(bound) = super::SqlCell::json_decode_bound(text) else { return Ok(false) };
        let _decoded = budget.reserve(bound).map_err(|_| StoreError::Capacity)?;
        if !serde_json::from_str::<super::Header>(text).is_ok_and(|head| head.matches(metadata)) {
            return Ok(false);
        }
    }
    loop {
        let bytes = reader.fill_buf()?;
        let count = bytes.len();
        if count == 0 {
            break;
        }
        length += count;
        if length > metadata.bytes {
            return Ok(false);
        }
        digest.update(bytes);
        reader.consume(count);
    }
    Ok(length == metadata.bytes && hex_bytes(&digest.finalize()) == metadata.checksum)
}
