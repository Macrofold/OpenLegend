//! Only generated speech can carry acting directions. Preserve the exact
//! UTF-16 units of the words, including any isolated surrogates in JSON.
use openlegend_simulation::{
    encoding::is_js_whitespace,
    speech::GENERATED_SPEECH_UTF16_LIMIT,
    text::{CodeUnits, JsText, TextRef},
};

const OPEN: u16 = b'[' as u16;
const CLOSE: u16 = b']' as u16;

pub(super) fn has_brackets(line: TextRef<'_>) -> bool {
    match line {
        TextRef::Unicode(s) => s.contains(['[', ']']),
        TextRef::Text(JsText::Unicode(s)) => s.contains(['[', ']']),
        TextRef::Text(JsText::Utf16 { units, .. }) => {
            units.iter().any(|&u| matches!(u, OPEN | CLOSE))
        }
    }
}

/// Return a replacement only for tagged lines. Empty speech takes the
/// existing invalid-speech path without rejecting unrelated operations.
pub(super) fn spoken_words(line: TextRef<'_>) -> Option<JsText> {
    if !has_brackets(line) {
        return None;
    }
    let units = match line {
        TextRef::Unicode(s) => CodeUnits::Unicode(s.encode_utf16()),
        TextRef::Text(s) => s.units(),
    };
    let space = |u: u16| char::from_u32(u.into()).is_some_and(is_js_whitespace);
    let mut words = Vec::new();
    let mut in_cue = false;
    let mut has_emotion = false;
    let mut skip_padding = false;
    for (i, unit) in units.enumerate() {
        // The schema counts Unicode scalars. Enforce the raw UTF-16
        // allowance even when removing cues would bring it under the cap.
        if i >= GENERATED_SPEECH_UTF16_LIMIT {
            return Some("".into());
        }
        match unit {
            OPEN if !in_cue => {
                in_cue = true;
                has_emotion = false;
            }
            CLOSE if in_cue && has_emotion => {
                in_cue = false;
                skip_padding = words.last().is_none_or(|&u| space(u));
            }
            OPEN | CLOSE => return Some("".into()),
            _ if in_cue => has_emotion |= !space(unit),
            9 | 32 if skip_padding => {} // tab or space after a separated cue
            _ => {
                skip_padding = false;
                words.push(unit);
            }
        }
    }
    Some(if in_cue {
        "".into()
    } else {
        JsText::from_units(words)
    })
}
