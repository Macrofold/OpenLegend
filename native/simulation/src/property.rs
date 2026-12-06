//! A disclosed declaration can change what a character reviews. It never
//! supplies title or changes a physical possession, gate or access check.
use crate::state::{Entity, OwnershipDisclosure};
use std::sync::LazyLock;

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct Copy {
    known_claim: String,
    known_storage_claim: String,
    review_claim: String,
}

static COPY: LazyLock<Copy> = LazyLock::new(|| {
    serde_json::from_str(include_str!(
        "../../../packages/domain/src/worlds/base/item-move-copy.json"
    ))
    .expect("authored item move language")
});

pub fn known_claim() -> &'static str {
    &COPY.known_claim
}

pub fn known_storage_claim() -> &'static str {
    &COPY.known_storage_claim
}

pub(crate) fn review_claim() -> &'static str {
    &COPY.review_claim
}

/// The caller already has read/effect access to the actual lot. This returns
/// only the revision of a visible third-party declaration, without a holder
/// ID. Owning or moving the lot does not make the declaration authoritative.
pub(crate) fn disclosed_claim(
    entity: &Entity,
    actor: &str,
    custodian: bool,
) -> Option<u64> {
    let claim = entity.declared_owner.as_ref()?;
    (claim.holder_id.as_deref().is_some_and(|holder| holder != actor)
        && (claim.disclosure == OwnershipDisclosure::Public || custodian))
        .then_some(claim.revision)
}
