use std::sync::LazyLock;

use crate::text::{JsText, TextRef, substitute_fields};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub(crate) struct Copy {
    pub name: String,
    pub menu_yield_name: String,
    pub menu_time_name: String,
    pub menu_time_seconds: String,
    pub menu_time_minutes: String,
    pub choice: String,
    pub started: String,
    pub gathered_event: String,
    pub gathered: String,
    pub depleted: String,
    pub unavailable: String,
    pub completed: String,
    pub out_of_reach: String,
    pub approach_name: String,
    pub approach: String,
    pub work_name: String,
    pub same_named_tool_suffix: String,
    pub work: String,
}

static WORDS: LazyLock<Copy> = LazyLock::new(|| {
    serde_json::from_str(include_str!("../gathering-copy.json"))
        .expect("the bundled gathering wording is a build input")
});

pub(crate) fn copy() -> &'static Copy {
    &WORDS
}

pub(crate) fn gathered(units: u64, material: &JsText) -> JsText {
    let template = WORDS.gathered.replace("{quantity}", &units.to_string());
    let (before, after) = template
        .split_once("{material}")
        .expect("authored material slot");
    JsText::concat(&[&before.into(), &material.lowercase(), &after.into()])
}

pub(crate) fn tool_name(name: &JsText, ordinal: u64, count: u64) -> JsText {
    if count < 2 {
        return name.clone();
    }
    let suffix = WORDS
        .same_named_tool_suffix
        .replace("{ordinal}", &ordinal.to_string());
    JsText::concat(&[name, &suffix.into()])
}

/// Say how long hands-on work lasts, for menus and residents' choices alike.
pub(crate) fn work_time(work_seconds: f64) -> String {
    let (duration, unit) = if work_seconds < 60. {
        (work_seconds, &WORDS.menu_time_seconds)
    } else {
        (work_seconds / 60.0, &WORDS.menu_time_minutes)
    };
    let text = crate::worlds::activity_display::tenth(duration);
    unit.replace("{time}", text.strip_suffix(".0").unwrap_or(&text))
}

/// A resident's gathering choice. Each material's own label names what it is.
pub(crate) fn choice(
    label: Option<&JsText>,
    source: &JsText,
    units: u64,
    available: u64,
    work_seconds: f64,
) -> JsText {
    substitute_fields(
        &WORDS.choice,
        &[
            ("label", label.map_or(TextRef::Unicode(&WORDS.name), TextRef::Text)),
            ("source", TextRef::Text(source)),
            ("quantity", TextRef::Unicode(&units.to_string())),
            ("available", TextRef::Unicode(&available.to_string())),
            ("time", TextRef::Unicode(&work_time(work_seconds))),
        ],
    )
}

pub fn catalogue_facts(
    work_seconds: f64,
    yield_units: u64,
    material: &JsText,
    target: &JsText,
) -> [(&'static str, JsText); 3] {
    let amount = format!("{yield_units} ");
    [
        ("Target", target.clone()),
        (
            &WORDS.menu_yield_name,
            JsText::concat(&[&amount.into(), material]),
        ),
        time_fact(work_seconds),
    ]
}

/// The one line in which menus state how long outdoor work takes.
pub fn time_fact(work_seconds: f64) -> (&'static str, JsText) {
    (&WORDS.menu_time_name, work_time(work_seconds).into())
}
