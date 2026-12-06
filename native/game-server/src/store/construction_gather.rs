//! Construction grants remain operational authority. Read them only for a
//! tracked material choice, and publish a completed origin on the physical
//! candidate's protected transaction.

use super::read::admitted_query;
use super::{PrefixProjection, Store, StoreError, StoreResult, ordinal, sql_ordinal};
use openlegend_simulation::assembly::gate::AssetGrant;
use openlegend_simulation::construction_gather::{
    CompletedAssembly, CompletedExposure, CompletedHearth, ConstructionEffect, ConstructionScope, GatheredMaterial, MaterialGrant,
    MaterialGrants, RetiredExposure, StructuralExposurePolicy, material_origin_limit, structural_exposure_id,
};
use openlegend_simulation::encoding::{json_record, sha256_hex};
use openlegend_simulation::host::ByteReservation;
use openlegend_simulation::records::{SaveRows, SqlCell};
use serde::Serialize;
use std::mem::size_of;
use std::sync::Arc;
use tokio_postgres::Transaction;

const SELECT: &str = "SELECT id,revision,payload FROM auth_construction_grants \
    WHERE world_id=$1 AND ($2::text IS NULL OR payload::jsonb->>'actorId'=$2) \
    ORDER BY id";
const LOCK: &str = "SELECT id,revision,payload FROM auth_construction_grants \
    WHERE world_id=$1 AND payload::jsonb->>'actorId'=ANY($2) ORDER BY id FOR UPDATE";

pub(super) fn policy_key(world: &str) -> String {
    format!("integration:construction-scope:{world}")
}

pub(super) fn exposure_key(world: &str) -> String {
    format!("integration:structural-exposure:{world}")
}

async fn exposure_in(
    tx: &Transaction<'_>, store: &Store, world: &str, lock: bool,
) -> StoreResult<Option<StructuralExposurePolicy>> {
    let key = exposure_key(world);
    let sql = if lock { "SELECT value FROM meta WHERE key=$1 FOR SHARE" }
        else { "SELECT value FROM meta WHERE key=$1" };
    let (_wire, rows) = admitted_query(tx, sql, &[&key], &store.budget).await?;
    let [row] = rows.as_slice() else { return Err(StoreError::InvalidRecord); };
    let payload: &str = row.try_get(0)?;
    let bytes = SqlCell::json_decode_bound(payload).ok_or(StoreError::InvalidRecord)?;
    let _decode = store.budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
    let policy: Option<StructuralExposurePolicy> = serde_json::from_str(payload).map_err(|_| StoreError::InvalidRecord)?;
    if policy.as_ref().is_some_and(|policy| !policy.valid()) { return Err(StoreError::InvalidRecord); }
    Ok(policy)
}

async fn scope_in(tx: &Transaction<'_>, world: &str) -> StoreResult<ConstructionScope> {
    let row = tx.query_opt("SELECT value FROM meta WHERE key=$1", &[&policy_key(world)]).await?;
    let body: String = row.ok_or(StoreError::InvalidRecord)?.try_get(0)?;
    serde_json::from_str(&body).map_err(|_| StoreError::InvalidRecord)
}

impl Store {
    /// Cache the approved ordinary selection without reading character
    /// grants or the existing asset registry during each gameplay choice.
    pub(crate) async fn opening_construction(
        self: &Arc<Self>, world: &str,
    ) -> StoreResult<(ConstructionScope, Option<Arc<MaterialGrants>>)> {
        let store = Arc::clone(self);
        let world = world.to_owned();
        self.read_operational(move |tx| Box::pin(async move {
            let scope = scope_in(tx, &world).await?;
            if scope != ConstructionScope::Ordinary { return Ok((scope, None)); }
            let exposure = exposure_in(tx, &store, &world, false).await?;
            let bytes = exposure.as_ref().map_or(Some(0), StructuralExposurePolicy::storage_bytes)
                .and_then(|bytes| bytes.checked_add(size_of::<MaterialGrants>() + 2 * size_of::<usize>()))
                .ok_or(StoreError::Capacity)?;
            let funding = store.budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
            let materials = MaterialGrants::from_funded(scope, exposure, Vec::new(), None, funding)
                .map_err(|_| StoreError::Capacity)?;
            Ok((scope, Some(Arc::new(materials))))
        })).await
    }

    /// Copy approved structural authority in the same pinned read as a Lab
    /// snapshot. Builder grants and separate gate use remain in the source.
    pub(crate) async fn lab_structural_exposure(
        &self, tx: &Transaction<'_>, world: &str,
    ) -> StoreResult<(Option<StructuralExposurePolicy>, Option<StructuralAssetCopy>)> {
        let Some(policy) = exposure_in(tx, self, world, false).await? else { return Ok((None, None)); };
        let (_wire, rows) = admitted_query(tx,
            "SELECT id,revision,payload FROM auth_camp_asset_grants
             WHERE world_id=$1 AND payload::jsonb->>'kind'='structural-impact' ORDER BY id",
            &[&world], &self.budget).await?;
        let mut custody = self.budget.reserve(rows.len().checked_mul(size_of::<AssetGrant>())
            .ok_or(StoreError::Capacity)?).map_err(|_| StoreError::Capacity)?;
        let mut grants = Vec::with_capacity(rows.len());
        for row in rows {
            let (grant, funding) = decode_asset(self, world, &row)?;
            custody.merge(funding).map_err(|_| StoreError::Capacity)?;
            grants.push(grant);
        }
        Ok((Some(policy), Some(StructuralAssetCopy { grants, _custody: custody })))
    }

    pub(crate) async fn install_lab_structural_assets(
        &self, tx: &Transaction<'_>, world: &str, copy: &StructuralAssetCopy,
    ) -> StoreResult<()> {
        for grant in &copy.grants {
            if !grant.is_current(world, &grant.id, grant.revision) { return Err(StoreError::InvalidRecord); }
            write_asset(self, tx, world, grant, 0).await?;
        }
        Ok(())
    }

    pub(crate) async fn construction_materials(
        self: &Arc<Self>,
        world: &str,
        actor: Option<&str>,
    ) -> StoreResult<Arc<MaterialGrants>> {
        let store = self.clone();
        let workspace = self
            .budget
            .reserve((world.len() + actor.map_or(0, str::len)) + 128)
            .map_err(|_| StoreError::Capacity)?;
        let world = world.to_owned();
        let actor = actor.map(str::to_owned);
        self.read_operational(move |tx| {
            Box::pin(async move {
                let _arguments = workspace;
                store
                    .construction_materials_in(tx, &world, actor.as_deref())
                    .await
            })
        })
        .await
    }

    /// A single gate may only consult grants for its exact installed root.
    /// Current work and publication bind the returned grant revision again.
    pub(crate) async fn gate_authority(
        self: &Arc<Self>, world: &str, assembly: &str,
    ) -> StoreResult<Arc<MaterialGrants>> {
        let store = self.clone();
        let workspace = self.budget.reserve(world.len() + assembly.len() + 128)
            .map_err(|_| StoreError::Capacity)?;
        let world = world.to_owned();
        let assembly = assembly.to_owned();
        self.read_operational(move |tx| Box::pin(async move {
            let _arguments = workspace;
            store.read_construction(tx, &world, None, Some(&assembly)).await
        })).await
    }

    /// Stopped-world recovery already holds the real installation transaction.
    /// Read its current grants from there, independently of the checkpoint.
    pub(crate) async fn construction_materials_in(
        &self,
        tx: &Transaction<'_>,
        world: &str,
        actor: Option<&str>,
    ) -> StoreResult<Arc<MaterialGrants>> {
        self.read_construction(tx, world, actor, None).await
    }

    async fn read_construction(
        &self, tx: &Transaction<'_>, world: &str, actor: Option<&str>, assembly: Option<&str>,
    ) -> StoreResult<Arc<MaterialGrants>> {
        let scope = scope_in(tx, world).await?;
        let exposure = exposure_in(tx, self, world, false).await?;
        let (grants, mut custody) = if scope == ConstructionScope::Ordinary || assembly.is_some() {
            (Vec::new(), self.budget.reserve(size_of::<MaterialGrants>() + 2 * size_of::<usize>())
                .map_err(|_| StoreError::Capacity)?)
        } else {
            let (_wire, rows) = admitted_query(tx, SELECT, &[&world, &actor], &self.budget).await?;
            decode(self, world, &rows)?
        };
        let assets = if actor.is_none() {
            let mut assets = Vec::new();
            let kind = (scope == ConstructionScope::Ordinary).then_some("structural-impact");
            let (_wire, rows) = admitted_query(tx,
                "SELECT id,revision,payload FROM auth_camp_asset_grants
                 WHERE world_id=$1 AND ($2::text IS NULL OR payload::jsonb->>'assemblyId'=$2)
                   AND ($3::text IS NULL OR payload::jsonb->>'kind'=$3) ORDER BY id",
                &[&world, &assembly, &kind], &self.budget).await?;
            for row in rows {
                let (grant, funding) = decode_asset(self, world, &row)?;
                custody.merge(funding).map_err(|_| StoreError::Capacity)?;
                assets.try_reserve_exact(1).map_err(|_| StoreError::Capacity)?;
                assets.push(grant);
            }
            Some(assets)
        } else {
            None
        };
        let scope_bytes = exposure.as_ref().map_or(Some(0), StructuralExposurePolicy::storage_bytes)
            .and_then(|bytes| bytes.checked_add(custody.bytes())).ok_or(StoreError::Capacity)?;
        custody.resize(scope_bytes).map_err(|_| StoreError::Capacity)?;
        Ok(Arc::new(MaterialGrants::from_funded(scope, exposure, grants, assets, custody)
            .map_err(|_| StoreError::Capacity)?))
    }
}

fn decode(
    store: &Store,
    world: &str,
    rows: &[tokio_postgres::Row],
) -> StoreResult<(Vec<MaterialGrant>, ByteReservation)> {
    let mut bytes = rows
        .len()
        .checked_mul(size_of::<MaterialGrant>())
        .and_then(|bytes| bytes.checked_add(size_of::<MaterialGrants>() + 2 * size_of::<usize>()))
        .ok_or(StoreError::Capacity)?;
    for row in rows {
        let payload: &str = row.try_get(2)?;
        bytes = bytes
            .checked_add(SqlCell::json_decode_bound(payload).ok_or(StoreError::InvalidRecord)?)
            .ok_or(StoreError::Capacity)?;
    }
    let custody = store
        .budget
        .reserve(bytes)
        .map_err(|_| StoreError::Capacity)?;
    let mut grants = Vec::new();
    grants
        .try_reserve_exact(rows.len())
        .map_err(|_| StoreError::Capacity)?;
    for row in rows {
        let id: &str = row.try_get(0)?;
        let revision = ordinal(row.try_get(1)?)?;
        let grant: MaterialGrant =
            serde_json::from_str(row.try_get(2)?).map_err(|_| StoreError::InvalidRecord)?;
        if !grant.is_valid(world, id, revision) {
            return Err(StoreError::InvalidRecord);
        }
        grants.push(grant);
    }
    Ok((grants, custody))
}

fn decode_asset(
    store: &Store, world: &str, row: &tokio_postgres::Row,
) -> StoreResult<(AssetGrant, ByteReservation)> {
    let id: &str = row.try_get(0)?;
    let revision = ordinal(row.try_get(1)?)?;
    let payload: &str = row.try_get(2)?;
    let bytes = SqlCell::json_decode_bound(payload).ok_or(StoreError::InvalidRecord)?
        .checked_add(size_of::<AssetGrant>()).ok_or(StoreError::Capacity)?;
    let custody = store.budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
    let grant: AssetGrant = serde_json::from_str(payload).map_err(|_| StoreError::InvalidRecord)?;
    if !grant.is_current(world, id, revision) {
        return Err(StoreError::InvalidRecord);
    }
    Ok((grant, custody))
}

async fn write_asset(
    store: &Store, tx: &Transaction<'_>, world: &str, grant: &AssetGrant, previous: u64,
) -> StoreResult<()> {
    let bytes = openlegend_simulation::encoding::json_record_len(grant)
        .map_err(|_| StoreError::InvalidRecord)?;
    let _payload_custody = store.budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
    let payload = json_record(grant).map_err(|_| StoreError::InvalidRecord)?;
    let revision = sql_ordinal(grant.revision)?;
    let changed = if previous == 0 {
        tx.execute(
            "INSERT INTO auth_camp_asset_grants(world_id,id,revision,payload)
             VALUES($1,$2,$3,$4) ON CONFLICT DO NOTHING",
            &[&world, &grant.id, &revision, &payload],
        ).await?
    } else {
        tx.execute(
            "UPDATE auth_camp_asset_grants SET revision=$4, payload=$5
             WHERE world_id=$1 AND id=$2 AND revision=$3",
            &[&world, &grant.id, &sql_ordinal(previous)?, &revision, &payload],
        ).await?
    };
    if changed == 1 { Ok(()) } else { Err(StoreError::StaleCut) }
}


pub(crate) struct StructuralAssetCopy {
    grants: Vec<AssetGrant>,
    _custody: ByteReservation,
}

pub(crate) struct MaterialGatherProjection<'a, P> {
    pub(crate) store: &'a Store,
    pub(crate) gameplay: P,
    pub(crate) acquisitions: &'a [Arc<ConstructionEffect>],
}

impl<P: PrefixProjection> PrefixProjection for MaterialGatherProjection<'_, P> {
    async fn before_records(
        &self,
        tx: &Transaction<'_>,
        rows: &SaveRows,
        revision: u64,
    ) -> StoreResult<()> {
        if !self.acquisitions.is_empty() {
            self.apply_material_grants(tx, &rows.world_id).await?;
        }
        self.gameplay.before_records(tx, rows, revision).await
    }

    async fn after_records(
        &self,
        tx: &Transaction<'_>,
        rows: &SaveRows,
        revision: u64,
    ) -> StoreResult<()> {
        self.gameplay.after_records(tx, rows, revision).await
    }
}

impl<P> MaterialGatherProjection<'_, P> {
    async fn lock_gate_grant(
        &self, tx: &Transaction<'_>, world: &str, id: &str, revision: u64,
    ) -> StoreResult<()> {
        let (_wire, rows) = admitted_query(tx,
            "SELECT id,revision,payload FROM auth_camp_asset_grants WHERE world_id=$1 AND id=$2 FOR SHARE",
            &[&world, &id], &self.store.budget).await?;
        let [row] = rows.as_slice() else { return Err(StoreError::StaleCut); };
        let grant = decode_asset(self.store, world, row)?;
        if grant.0.revision != revision || !grant.0.active() {
            return Err(StoreError::StaleCut);
        }
        Ok(())
    }

    async fn apply_asset_effect(
        &self, tx: &Transaction<'_>, world: &str, effect: &ConstructionEffect,
        policy: Option<&StructuralExposurePolicy>,
    ) -> StoreResult<()> {
        match effect {
            ConstructionEffect::Gate(fact) =>
                self.lock_gate_grant(tx, world, &fact.grant.id, fact.grant.revision).await,
            ConstructionEffect::Expose(fact) => self.publish_exposure(tx, world, fact, policy).await,
            ConstructionEffect::RetireExposure(fact) => self.retire_exposure(tx, world, fact).await,
            _ => Err(StoreError::InvalidRecord),
        }
    }

    async fn locked_asset(
        &self, tx: &Transaction<'_>, world: &str, id: &str,
    ) -> StoreResult<Option<(AssetGrant, ByteReservation)>> {
        let (_wire, rows) = admitted_query(tx,
            "SELECT id,revision,payload FROM auth_camp_asset_grants WHERE world_id=$1 AND id=$2 FOR UPDATE",
            &[&world, &id], &self.store.budget).await?;
        rows.first().map(|row| decode_asset(self.store, world, row)).transpose()
    }

    async fn publish_exposure(
        &self, tx: &Transaction<'_>, world: &str, fact: &CompletedExposure,
        policy: Option<&StructuralExposurePolicy>,
    ) -> StoreResult<()> {
        if !policy.is_some_and(|policy| *policy == fact.policy && policy.covers(&fact.footprint)) {
            return Err(StoreError::StaleCut);
        }
        let id = structural_exposure_id(&fact.asset.item_id);
        let current = self.locked_asset(tx, world, &id).await?;
        let previous = current.as_ref().map(|(grant, _)| grant);
        if previous.is_some_and(|grant| grant.same_publication(fact)) {
            return Ok(());
        }
        let bytes = AssetGrant::publication_bytes(world, &id, fact).ok_or(StoreError::Capacity)?;
        let _grant_custody = self.store.budget.reserve(bytes).map_err(|_| StoreError::Capacity)?;
        let revision = previous.map_or(0, |grant| grant.revision);
        let next_revision = revision.checked_add(1).ok_or(StoreError::InvalidRecord)?;
        let grant = AssetGrant::published_structural(world, next_revision, fact, previous)
            .filter(|grant| grant.is_current(world, &id, next_revision)).ok_or(StoreError::StaleCut)?;
        write_asset(self.store, tx, world, &grant, revision).await
    }

    async fn retire_exposure(
        &self, tx: &Transaction<'_>, world: &str, fact: &RetiredExposure,
    ) -> StoreResult<()> {
        let id = structural_exposure_id(&fact.item_id);
        let Some((mut grant, _custody)) = self.locked_asset(tx, world, &id).await? else {
            return Ok(());
        };
        let previous = grant.revision;
        if !grant.retire_exposed_asset(&fact.root_id, &fact.item_id) {
            return Err(StoreError::StaleCut);
        }
        write_asset(self.store, tx, world, &grant, previous).await
    }

    async fn apply_material_grants(&self, tx: &Transaction<'_>, world: &str) -> StoreResult<()> {
        let exposure = if self.acquisitions.iter().any(|effect|
            matches!(effect.as_ref(), ConstructionEffect::Expose(_)))
        {
            exposure_in(tx, self.store, world, true).await?
        } else { None };
        if !self.acquisitions.iter().any(|effect|
            matches!(effect.as_ref(), ConstructionEffect::Gather(_) | ConstructionEffect::Hearth(_) | ConstructionEffect::Assembly(_)))
        {
            for effect in self.acquisitions {
                self.apply_asset_effect(tx, world, effect, exposure.as_ref()).await?;
            }
            return Ok(());
        }
        let mut work = self
            .store
            .budget
            .reserve(world.len() + 256 + self.acquisitions.len() * (2 * size_of::<&str>() + 64))
            .map_err(|_| StoreError::Capacity)?;
        let timeline_key = format!("integration:world-timeline:{world}");
        let (_timeline_rows, timeline) = admitted_query(
            tx,
            "SELECT value FROM meta WHERE key=$1",
            &[&timeline_key],
            &self.store.budget,
        )
        .await?;
        let [timeline] = timeline.as_slice() else {
            return Err(StoreError::StaleCut);
        };
        let text: &str = timeline.try_get(0)?;
        work.resize(
            work.bytes()
                .checked_add(text.len())
                .ok_or(StoreError::Capacity)?,
        )
        .map_err(|_| StoreError::Capacity)?;
        let timeline: String = serde_json::from_str(text).map_err(|_| StoreError::InvalidRecord)?;
        if timeline.is_empty() {
            return Err(StoreError::InvalidRecord);
        }
        let mut actors: Vec<&str> = self
            .acquisitions
            .iter()
            .filter(|effect| matches!(effect.as_ref(), ConstructionEffect::Gather(_) | ConstructionEffect::Hearth(_) | ConstructionEffect::Assembly(_)))
            .map(|effect| effect.actor_id())
            .collect();
        actors.sort_unstable();
        actors.dedup();
        let (_wire, rows) =
            admitted_query(tx, LOCK, &[&world, &actors], &self.store.budget).await?;
        let (mut grants, mut custody) = decode(self.store, world, &rows)?;
        // Earlier acquisitions in this prefix affect the fences of later
        // completions. PostgreSQL reads and locks exactly this actor set.
        for effect in self.acquisitions {
            let fact = match effect.as_ref() {
                ConstructionEffect::Gather(fact) => fact,
                ConstructionEffect::Hearth(fact) => {
                    self.record_hearth(tx, world, &timeline, fact, &grants).await?;
                    continue;
                }
                ConstructionEffect::Assembly(fact) => {
                    self.record_assembly(tx, world, &timeline, fact, &grants).await?;
                    continue;
                }
                asset => {
                    self.apply_asset_effect(tx, world, asset, exposure.as_ref()).await?;
                    continue;
                }
            };
            let mut selected = grants
                .iter_mut()
                .filter(|grant| grant.matches(&fact.actor_id, &fact.source_id, &fact.definition));
            for fence in &fact.grants {
                let grant = selected.next().ok_or(StoreError::StaleCut)?;
                if fence.id != grant.id
                    || fence.revision != grant.revision
                    || grant.material_ids.len() >= material_origin_limit()
                {
                    return Err(StoreError::StaleCut);
                }
                if grant.material_ids.contains(&fact.item_id) {
                    continue;
                }
                let current = sql_ordinal(grant.revision)?;
                let revision = grant
                    .revision
                    .checked_add(1)
                    .ok_or(StoreError::InvalidRecord)?;
                let next = sql_ordinal(revision)?;
                let extra = fact
                    .item_id
                    .len()
                    .checked_add(size_of::<String>())
                    .and_then(|add| add.checked_add(custody.bytes()))
                    .ok_or(StoreError::Capacity)?;
                custody.resize(extra).map_err(|_| StoreError::Capacity)?;
                grant
                    .material_ids
                    .try_reserve_exact(1)
                    .map_err(|_| StoreError::Capacity)?;
                let fingerprint = fingerprint(self.store, &grant.id, fact)?;
                let added = tx
                    .execute(
                        "INSERT INTO auth_construction_effect_receipts\
                    (world_id,timeline_id,permission_id,effect_kind,action_id,fingerprint) \
                    VALUES($1,$2,$3,'material',$4,$5) ON CONFLICT DO NOTHING",
                        &[&world, &timeline, &grant.id, &fact.action_id, &fingerprint],
                    )
                    .await?;
                if added != 1 {
                    return Err(StoreError::StaleCut);
                }
                let updated = tx
                    .execute(
                        "UPDATE auth_construction_grants SET revision=$4, \
                    payload=jsonb_set(jsonb_set(payload::jsonb,'{revision}',to_jsonb($4::bigint)), \
                    '{materialIds}',(payload::jsonb->'materialIds') || to_jsonb($5::text))::text \
                    WHERE world_id=$1 AND id=$2 AND revision=$3",
                        &[&world, &grant.id, &current, &next, &fact.item_id],
                    )
                    .await?;
                if updated != 1 {
                    return Err(StoreError::StaleCut);
                }
                grant.material_ids.push(fact.item_id.clone());
                grant.revision = revision;
            }
            if selected.next().is_some() {
                return Err(StoreError::StaleCut);
            }
        }
        Ok(())
    }
}

// Same fields and canonical ASCII key order as Source's material effect
// receipt. The one actual origin is always the carried lot's own identity.
fn fingerprint(store: &Store, permission_id: &str, fact: &GatheredMaterial) -> StoreResult<String> {
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Pin<'a> {
        digest: &'a str,
        id: &'a str,
        version: u64,
    }
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Output<'a> {
        definition: Pin<'a>,
        item_id: &'a str,
        origin_ids: [&'a str; 1],
        port: &'a str,
        quantity: u64,
    }
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Acquisition<'a> {
        action_id: &'a str,
        actor_id: &'a str,
        at: f64,
        operation: &'static str,
        outputs: [Output<'a>; 1],
        physical_life: u64,
        source_id: &'a str,
    }
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Effect<'a> {
        acquisition: Acquisition<'a>,
        kind: &'static str,
        permission_id: &'a str,
    }
    let _encoded = store
        .budget
        .reserve(
            1024 + 8
                * (fact.action_id.len()
                    + fact.actor_id.len()
                    + fact.source_id.len()
                    + fact.definition.id.len()
                    + fact.definition.digest.len()
                    + fact.item_id.len()
                    + permission_id.len()),
        )
        .map_err(|_| StoreError::Capacity)?;
    let payload = json_record(&Effect {
        acquisition: Acquisition {
            action_id: &fact.action_id,
            actor_id: &fact.actor_id,
            at: fact.at,
            operation: "gather",
            outputs: [Output {
                definition: Pin {
                    digest: &fact.definition.digest,
                    id: &fact.definition.id,
                    version: fact.definition.version,
                },
                item_id: &fact.item_id,
                origin_ids: [&fact.item_id],
                port: &fact.definition.id,
                quantity: fact.quantity,
            }],
            physical_life: fact.physical_life,
            source_id: &fact.source_id,
        },
        kind: "material",
        permission_id,
    })
    .map_err(|_| StoreError::InvalidRecord)?;
    Ok(sha256_hex(payload.as_bytes()))
}

impl<P> MaterialGatherProjection<'_, P> {
    /// Install the gate's operational permission with the exact same physical
    /// cut and effect receipt. A conflicting item identity or revoked grant
    /// aborts the unpublished candidate with no detached gate permission.
    async fn record_assembly(&self, tx: &Transaction<'_>, world: &str, timeline: &str,
        fact: &CompletedAssembly, grants: &[MaterialGrant]) -> StoreResult<()> {
        let grant = grants.iter().find(|grant| fact.permitted(grant)).ok_or(StoreError::StaleCut)?;
        let receipt_bytes = openlegend_simulation::encoding::json_record_len(fact)
            .map_err(|_| StoreError::InvalidRecord)?;
        let receipt_storage = self.store.budget.reserve(receipt_bytes + 128)
            .map_err(|_| StoreError::Capacity)?;
        let receipt = json_record(fact).map_err(|_| StoreError::InvalidRecord)?;
        let fingerprint = sha256_hex(receipt.as_bytes());
        drop(receipt);
        drop(receipt_storage);
        let added = tx.execute(
            "INSERT INTO auth_construction_effect_receipts \
            (world_id,timeline_id,permission_id,effect_kind,action_id,fingerprint) \
            VALUES($1,$2,$3,'assembly-created',$4,$5) ON CONFLICT DO NOTHING",
            &[&world, &timeline, &fact.grant.id, &fact.action_id, &fingerprint],
        ).await?;
        if added != 1 { return Err(StoreError::StaleCut); }
        if let [gate] = fact.gates.as_slice() {
            let id = format!("gate-use:{}", gate.item_id);
            let asset = fact.gate_use(grant, id.clone()).ok_or(StoreError::StaleCut)?;
            let revision = sql_ordinal(asset.revision)?;
            if !asset.is_current(world, &id, asset.revision) { return Err(StoreError::InvalidRecord); }
            let bytes = openlegend_simulation::encoding::json_record_len(&asset)
                .map_err(|_| StoreError::InvalidRecord)?;
            let _asset_storage = self.store.budget.reserve(bytes + 128)
                .map_err(|_| StoreError::Capacity)?;
            let payload = json_record(&asset).map_err(|_| StoreError::InvalidRecord)?;
            let added = tx.execute(
                "INSERT INTO auth_camp_asset_grants(world_id,id,revision,payload) \
                VALUES($1,$2,$3,$4) ON CONFLICT DO NOTHING",
                &[&world, &id, &revision, &payload],
            ).await?;
            if added != 1 { return Err(StoreError::StaleCut); }
        } else if !fact.gates.is_empty() {
            return Err(StoreError::InvalidRecord);
        }
        Ok(())
    }

    async fn record_hearth(&self, tx: &Transaction<'_>, world: &str, timeline: &str,
        fact: &CompletedHearth, grants: &[MaterialGrant]) -> StoreResult<()> {
        if !grants.iter().any(|grant| fact.permitted(grant)) { return Err(StoreError::StaleCut); }
        let fingerprint = hearth_fingerprint(self.store, fact)?;
        let added = tx.execute(
            "INSERT INTO auth_construction_effect_receipts \
            (world_id,timeline_id,permission_id,effect_kind,action_id,fingerprint) \
            VALUES($1,$2,$3,'hearth-created',$4,$5) ON CONFLICT DO NOTHING",
            &[&world, &timeline, &fact.grant.id, &fact.action_id, &fingerprint],
        ).await?;
        if added != 1 { return Err(StoreError::StaleCut); }
        Ok(())
    }
}

fn hearth_fingerprint(store: &Store, fact: &CompletedHearth) -> StoreResult<String> {
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Site<'a> { max_x: f64, max_z: f64, min_x: f64, min_z: f64, surface_id: &'a str }
    #[derive(Serialize)]
    struct Pin<'a> { digest: &'a str, id: &'a str, version: u64 }
    #[derive(Serialize)]
    #[serde(rename_all = "camelCase")]
    struct Effect<'a> {
        action_id: &'a str, actor_id: &'a str, definition: Pin<'a>, hearth_id: &'a str,
        kind: &'static str, origin_ids: &'a [String], permission_id: &'a str,
        permission_revision: u64, physical_life: u64, site: Site<'a>,
    }
    let effect = Effect {
        action_id: &fact.action_id, actor_id: &fact.actor_id,
        definition: Pin { digest: &fact.definition.digest, id: &fact.definition.id, version: fact.definition.version },
        hearth_id: &fact.hearth_id, kind: "hearth-created", origin_ids: &fact.origin_ids,
        permission_id: &fact.grant.id, permission_revision: fact.grant.revision, physical_life: fact.physical_life,
        site: Site { max_x: fact.site.max_x, max_z: fact.site.max_z, min_x: fact.site.min_x,
            min_z: fact.site.min_z, surface_id: &fact.site.surface_id },
    };
    let bytes = openlegend_simulation::encoding::json_record_len(&effect).map_err(|_| StoreError::InvalidRecord)?;
    let _custody = store.budget.reserve(bytes + 128).map_err(|_| StoreError::Capacity)?;
    let text = json_record(&effect).map_err(|_| StoreError::InvalidRecord)?;
    Ok(sha256_hex(text.as_bytes()))
}
