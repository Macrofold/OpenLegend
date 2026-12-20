//! Learning retains a method from the actor's actual connected attempts.
//! Method templates carry no current object, resource, or execution permission.
use super::*;
mod syntax;
pub(crate) use syntax::{InstalledLearningLanguage, LearningLanguage};

mod candidate;
mod cursor;
mod discovery;
mod format;
mod history;
mod invocation;
mod meal;
mod meaning;
pub use meaning::{LearnedMethodCandidate, LearnedMethodCollection, LearnedMethodRef};
pub(crate) use meaning::capture_learned_methods;
mod library;
pub use invocation::LearnedSequenceChoice;
pub(crate) use invocation::{
    LEARNED_ACTIVITY_COPY, LearnedLeaf, LearnedSequence, LearnedSpeechLeaf, LearnedSequenceSource, current_learned_sequence,
    stored_learned_sequence, learned_sources_current,
};
pub(crate) use meal::produced as activity_product_cell;
mod models;
mod normalize;
mod publication;
mod read;
mod retention;
pub(crate) use cursor::{
    LearningPreparationAnswer, LearningPreparationCursor, LearningPreparationStep,
    PreparedActivityLearning,
};
pub(crate) use format::{LearningFormatAnswer, LearningFormatRequest};
pub(crate) use history::LearningHistoryAnswer;
pub use history::LearningHistoryRequest;
pub(super) use library::{LearningLibrary, install_library};
pub use publication::LearningJudgment;
pub(crate) use publication::{
    CompletedActivityLearning, LearningPublicationAnswer, LearningPublicationCursor,
    LearningPublicationRequest, LearningPublicationStep,
};
pub use read::RuntimeInspectedSkill;
pub(super) use read::visit_current;
pub(crate) use read::{inspected_activities, ManifestComparison};

pub(super) use models::{LearningAcquisition, LearningMethod};
