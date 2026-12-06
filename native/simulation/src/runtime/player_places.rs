//! Private notes for the place IDs admitted by the history reader.
use super::*;
use crate::reception::KnowledgeSubject;
use crate::text::TextRef;
use std::mem::size_of;

#[derive(Serialize)]
pub struct RuntimePlaceNote<'a> {
    pub text: TextRef<'a>,
    pub revision: u64,
}
impl NativeWorldSession {
    /// Borrow one optional note per admitted place while publishing the
    /// history read. Looking up a note grants no authority over the place.
    pub fn with_player_place_notes<'a, T>(
        &self,
        account: &str,
        actor: &str,
        places: impl ExactSizeIterator<Item = &'a str>,
        consume: impl FnOnce(&[RuntimePlaceNote<'_>]) -> T,
    ) -> Result<T, RuntimeError> {
        self.require_active()?;
        // The stand-alone caller borrows these notes while its already-
        // admitted history disclosure lease moves the fence to Publishing.
        let simulation = self.session.publication_read().map_err(failure)?;
        simulation
            .require_player_owner(account, actor)
            .map_err(failure)?;
        let state = &simulation.state;
        let count = places.len();
        let _selection = self
            .budget
            .reserve(
                count
                    .checked_mul(size_of::<RuntimePlaceNote<'_>>())
                    .ok_or_else(|| failure("capacity"))?,
            )
            .map_err(failure)?;
        let mut notes = Vec::new();
        notes.try_reserve_exact(count).map_err(failure)?;
        for place_id in places {
            if !crate::values::is_safe_record_id(place_id) {
                return Err(failure("invalid selected place"));
            }
            let note = state
                .reception
                .actor_knowledge
                .get(
                    actor,
                    Some(&KnowledgeSubject::Place {
                        place_id: place_id.to_owned(),
                    }),
                )
                .map_err(failure)?;
            notes.push(RuntimePlaceNote {
                text: note.map_or(TextRef::Unicode(""), |note| (&note.text).into()),
                revision: note.map_or(0, |note| note.revision),
            });
        }
        Ok(consume(&notes))
    }
}
