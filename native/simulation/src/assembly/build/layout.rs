//! The authored outline and one-bay choice resolve to ordinary assembly
//! membership, joint, and gate records. Preview and completion share this path.
use super::*;
use crate::assembly::{
    BoundaryJoint, BoundaryPart, BoundaryRole, Gate, GatePosition, GateSection, JointKind, Panel,
    Section, ShelterJoint, ShelterPart, ShelterRole,
    family::{Arrangement, BoundaryRules, ShelterRules},
};

impl Blueprint {
    pub(super) fn roof(
        selection: Roof,
        icon: String,
        family: &InstalledFamily,
        items: &IndexMap<String, ItemDefinitionRead>,
    ) -> Result<Self, InstallError> {
        let FamilyRules::Shelter(rules) = &family.rules else {
            return Err(InstallError::DefinitionPin);
        };
        let arrangement = roof_arrangement(rules, &selection)?;
        let material = |pin: &DefinitionPin| {
            exact_item(items, pin)
                .and_then(|item| {
                    item.assembly_material
                        .as_ref()
                        .filter(|role| role.family_id == family.pin.id)
                })
                .ok_or(InstallError::DefinitionPin)
        };
        if arrangement.row_heights[0] != arrangement.row_heights[1]
            || material(&selection.post)?.post_height != Some(arrangement.row_heights[0])
            || !rules.cover_profiles.iter().any(|cover| {
                Some(&cover.pin)
                    == material(&selection.covering)
                        .ok()
                        .and_then(|material| material.cover_profile.as_ref())
            })
            || material(&selection.binding)?.role != "binding"
            || rules.limits.parts < 9
        {
            return Err(InstallError::DefinitionBody);
        }
        let mut blueprint = Self {
            pin: family.pin.clone(),
            name: arrangement.name.clone(),
            action_label: rules
                .presentation
                .plan_labels
                .get("build")
                .ok_or(InstallError::DefinitionBody)?
                .as_str().into(),
            description: arrangement.description.clone(),
            help: rules.presentation.help.as_deref().unwrap_or_default().into(),
            icon,
            work_seconds: 4. * seconds(&rules.seconds, "post")? + seconds(&rules.seconds, "cover")?,
            inputs: Vec::new(),
            tools: Vec::new(),
            selection: Selection::Roof(selection),
        };
        blueprint.install_inputs(family, items)?;
        Ok(blueprint)
    }

    pub(super) fn boundary(
        selection: Boundary,
        name: JsText,
        description: JsText,
        icon: String,
        family: &InstalledFamily,
        items: &IndexMap<String, ItemDefinitionRead>,
    ) -> Result<Self, InstallError> {
        let FamilyRules::Boundary(rules) = &family.rules else {
            return Err(InstallError::DefinitionPin);
        };
        let outline = &selection.outline;
        let count = outline.len();
        if count < 4
            || count > rules.limits.sections
            || rules.limits.gates == 0
            || selection.gate_start >= count
            || !valid_outline(outline, selection.gate_start)
            || rules
                .post_tools
                .iter()
                .any(|pin| exact_item(items, pin).is_none())
        {
            return Err(InstallError::DefinitionBody);
        }
        let mut blueprint = Self {
            pin: family.pin.clone(),
            name,
            action_label: selection.action_label.clone(),
            description,
            help: rules.presentation.help.as_deref().unwrap_or_default().into(),
            icon,
            work_seconds: count as f64 * seconds(&rules.seconds, "post")?
                + (count - 1) as f64 * seconds(&rules.seconds, "boundary-panel")?
                + seconds(&rules.seconds, "boundary-gate")?,
            inputs: Vec::new(),
            tools: rules.post_tools.clone(),
            selection: Selection::Boundary(selection),
        };
        blueprint.install_inputs(family, items)?;
        if blueprint
            .inputs
            .iter()
            .map(|(_, count)| *count)
            .sum::<u64>()
            > rules.limits.parts as u64
        {
            return Err(InstallError::DefinitionBody);
        }
        Ok(blueprint)
    }

    fn install_inputs(
        &mut self,
        family: &InstalledFamily,
        items: &IndexMap<String, ItemDefinitionRead>,
    ) -> Result<(), InstallError> {
        let layout = self.layout(family, "assembly-layout-preview", |index| {
            Ok(format!("part-{index}"))
        })?;
        for part in layout.parts {
            if exact_item(items, &part.pin).is_none() {
                return Err(InstallError::DefinitionPin);
            }
            if let Some((_, quantity)) = self.inputs.iter_mut().find(|(pin, _)| *pin == part.pin) {
                *quantity += 1;
            } else {
                self.inputs.push((part.pin, 1));
            }
        }
        Ok(())
    }

    /// Generate the exact canonical parts using caller-provided identities in
    /// the same order. The preview uses local identifiers; the physical writer
    /// passes the unique adopted material IDs in their original selection order.
    pub(crate) fn layout(
        &self,
        family: &InstalledFamily,
        request: &str,
        identities: impl FnMut(usize) -> Result<String, InstallError>,
    ) -> Result<Layout, InstallError> {
        if family.pin != self.pin {
            return Err(InstallError::DefinitionPin);
        }
        let mut parts = Parts {
            items: Vec::new(),
            identities,
        };
        let body = match (&self.selection, &family.rules) {
            (Selection::Roof(selection), FamilyRules::Shelter(rules)) => {
                roof(selection, rules, &self.pin, request, &mut parts)?
            }
            (Selection::Boundary(selection), FamilyRules::Boundary(rules)) => {
                boundary(selection, rules, &self.pin, request, &mut parts)?
            }
            _ => return Err(InstallError::DefinitionPin),
        };
        Ok(Layout {
            body,
            parts: parts.items,
        })
    }
}

fn exact_item<'a>(
    items: &'a IndexMap<String, ItemDefinitionRead>,
    pin: &DefinitionPin,
) -> Option<&'a ItemDefinitionRead> {
    items.get(&pin.id).filter(|item| &item.pin == pin)
}

fn seconds(times: &IndexMap<String, f64>, key: &str) -> Result<f64, InstallError> {
    times
        .get(key)
        .copied()
        .filter(|seconds| seconds.is_finite() && *seconds > 0.)
        .ok_or(InstallError::DefinitionBody)
}

fn roof_arrangement<'a>(
    rules: &'a ShelterRules,
    selection: &Roof,
) -> Result<&'a Arrangement, InstallError> {
    rules
        .arrangements
        .iter()
        .find(|entry| entry.id == selection.arrangement_id)
        .ok_or(InstallError::DefinitionPin)
}

fn valid_outline(outline: &[[i16; 2]], gate: usize) -> bool {
    let len = outline.len();
    let step = |index: usize| {
        let [x, z] = outline[index % len].map(i32::from);
        let [nx, nz] = outline[(index + 1) % len].map(i32::from);
        [nx - x, nz - z]
    };
    let mut area: i64 = 0;
    let [mut min_x, mut min_z] = outline[0].map(i64::from);
    let (mut max_x, mut max_z) = (min_x, min_z);
    for (index, point) in outline.iter().enumerate() {
        if outline[..index].contains(point)
            || step(index).iter().map(|value| value.abs()).sum::<i32>() != 1
        {
            return false;
        }
        let [x, z] = point.map(i64::from);
        let [nx, nz] = outline[(index + 1) % len].map(i64::from);
        min_x = min_x.min(x);
        max_x = max_x.max(x);
        min_z = min_z.min(z);
        max_z = max_z.max(z);
        area += x * nz - nx * z;
    }
    // The whole-layout placement check uses a rectangular interior. Only
    // admit outlines whose enclosed area fills that rectangle.
    area > 0 && area == 2 * (max_x - min_x) * (max_z - min_z) && step(gate) == step(gate + 1)
}

struct Parts<F> {
    items: Vec<Part>,
    identities: F,
}

impl<F: FnMut(usize) -> Result<String, InstallError>> Parts<F> {
    fn add(&mut self, pin: &DefinitionPin, local: Point) -> Result<String, InstallError> {
        let id = (self.identities)(self.items.len())?;
        self.items.push(Part {
            id: id.clone(),
            local,
            pin: pin.clone(),
        });
        Ok(id)
    }
}

fn roof(
    selection: &Roof,
    rules: &ShelterRules,
    family: &DefinitionPin,
    request: &str,
    items: &mut Parts<impl FnMut(usize) -> Result<String, InstallError>>,
) -> Result<Assembly, InstallError> {
    let arrangement = roof_arrangement(rules, selection)?;
    let mut parts = IndexMap::new();
    let mut joints = IndexMap::new();
    let mut add = |role, pin, slot: String, local| {
        let id = items.add(pin, local)?;
        parts.insert(
            id.clone(),
            ShelterPart {
                item_id: id.clone(),
                role,
                slot,
                bay: 0,
            },
        );
        Ok::<_, InstallError>(id)
    };
    let h = arrangement.row_heights;
    let cover_id = add(
        ShelterRole::Cover,
        &selection.covering,
        "cover:0".into(),
        Point {
            x: 0.,
            y: (h[0] + h[1]) / 2.,
            z: 0.,
        },
    )?;
    for (corner, (column, row)) in [(0, 0), (0, 1), (1, 1), (1, 0)].into_iter().enumerate() {
        let local = Point {
            x: (column as f64 - 0.5) * rules.bay.width,
            y: 0.,
            z: (row as f64 - 0.5) * rules.bay.length,
        };
        let post_id = add(
            ShelterRole::Post,
            &selection.post,
            format!("{column}:{row}"),
            local,
        )?;
        let id = format!("cover:0:corner:{corner}");
        let binding_id = add(
            ShelterRole::Binding,
            &selection.binding,
            id.clone(),
            Point { y: h[row], ..local },
        )?;
        joints.insert(
            id.clone(),
            ShelterJoint {
                id,
                cover_id: cover_id.clone(),
                post_id,
                binding_id,
                corner: corner as u8,
            },
        );
    }
    Ok(Assembly::Shelter {
        arrangement_id: selection.arrangement_id.clone(),
        family: family.clone(),
        request_id: request.into(),
        revision: 1,
        parts,
        joints,
        active_edit: None,
        retired: None,
    })
}

fn boundary(
    selection: &Boundary,
    rules: &BoundaryRules,
    family: &DefinitionPin,
    request: &str,
    items: &mut Parts<impl FnMut(usize) -> Result<String, InstallError>>,
) -> Result<Assembly, InstallError> {
    let count = selection.outline.len();
    let spacing = rules.geometry.section.spacing;
    let gate_at = selection.gate_start;
    let next = |index: usize| (index + 1) % count;
    let gate_posts = [gate_at, next(gate_at), next(next(gate_at))];
    let mut parts = IndexMap::new();
    let mut joints = IndexMap::new();
    let mut sections = IndexMap::new();
    let mut gates = IndexMap::new();
    let mut add = |role, slot: String, local| {
        let id = items.add(rules.roles.for_role(role), local)?;
        parts.insert(
            id.clone(),
            BoundaryPart {
                item_id: id.clone(),
                role,
                slot,
            },
        );
        Ok::<_, InstallError>(id)
    };
    let mut posts = Vec::new();
    for (index, [x, z]) in selection.outline.iter().copied().enumerate() {
        let local = Point {
            x: f64::from(x) * spacing,
            y: 0.,
            z: f64::from(z) * spacing,
        };
        let role = if gate_posts.contains(&index) {
            BoundaryRole::GatePost
        } else {
            BoundaryRole::Post
        };
        let id = add(role, format!("[{x},{z}]"), local)?;
        posts.push((id, local));
    }
    for (index, (from, from_point)) in posts.iter().enumerate() {
        let (to, to_point) = &posts[next(index)];
        let frame =
            Axes::section(*from_point, *to_point, spacing).ok_or(InstallError::DefinitionBody)?;
        let id = format!("section-{index}");
        let section = if index == gate_at {
            let position = GatePosition::Closed;
            let layout = rules
                .geometry
                .layout(frame, position, rules.presentation.binding_size);
            let leaf = add(BoundaryRole::Gate, format!("gate:{id}"), layout.leaf)?;
            let rail_ids = [
                add(
                    BoundaryRole::FirstRail,
                    joint_id("runner", &id, 0)?,
                    layout.rails[0],
                )?,
                add(
                    BoundaryRole::SecondRail,
                    joint_id("runner", &id, 1)?,
                    layout.rails[1],
                )?,
            ];
            let post_ids = gate_posts.map(|index| posts[index].0.clone());
            let mut bindings = Vec::new();
            for (at, point) in layout.ties.into_iter().chain(layout.hangers).enumerate() {
                let (kind, label, part, support) = if at < 4 {
                    (
                        JointKind::RunnerPost,
                        "runner-post",
                        &rail_ids[at / 2],
                        &post_ids[[0, 1, 1, 2][at]],
                    )
                } else {
                    (JointKind::LeafHanger, "leaf-hanger", &leaf, &rail_ids[0])
                };
                let joint = joint_id(label, &id, at)?;
                let binding_id = add(BoundaryRole::Binding, joint.clone(), point)?;
                joints.insert(
                    joint.clone(),
                    BoundaryJoint {
                        id: joint,
                        kind,
                        part_id: part.clone(),
                        support_id: support.clone(),
                        binding_id: binding_id.clone(),
                        index: at as u8,
                    },
                );
                bindings.push(binding_id);
            }
            gates.insert(
                leaf.clone(),
                Gate {
                    section_id: id.clone(),
                    post_ids,
                    rail_ids,
                    parking_section_id: format!("section-{}", next(index)),
                    binding_ids: bindings
                        .try_into()
                        .map_err(|_| InstallError::DefinitionBody)?,
                    position,
                    barred: false,
                    slide: family.clone(),
                },
            );
            Section::Gate(GateSection {
                id: id.clone(),
                from_post_id: from.clone(),
                to_post_id: to.clone(),
                gate_id: leaf,
            })
        } else {
            let parking = index == next(gate_at);
            let role = if parking {
                BoundaryRole::AccessPanel
            } else {
                BoundaryRole::Panel
            };
            let panel_id = add(
                role,
                format!("panel:{id}"),
                frame.point(spacing / 2., 0., 0.),
            )?;
            let mut binding_ids = Vec::new();
            for (at, tie) in rules.joints.panel_ties.iter().enumerate() {
                let support = &posts[if tie.end == 0 { index } else { next(index) }];
                let joint = joint_id("panel-end", &id, at)?;
                let binding_id = add(
                    BoundaryRole::Binding,
                    joint.clone(),
                    Point {
                        y: tie.height,
                        ..support.1
                    },
                )?;
                joints.insert(
                    joint.clone(),
                    BoundaryJoint {
                        id: joint,
                        kind: JointKind::PanelEnd,
                        part_id: panel_id.clone(),
                        support_id: support.0.clone(),
                        index: at as u8,
                        binding_id: binding_id.clone(),
                    },
                );
                binding_ids.push(binding_id);
            }
            let panel = Panel {
                id: id.clone(),
                from_post_id: from.clone(),
                to_post_id: to.clone(),
                panel_id,
                binding_ids,
            };
            if parking {
                Section::AccessPanel(panel)
            } else {
                Section::Panel(panel)
            }
        };
        sections.insert(id, section);
    }
    Ok(Assembly::Boundary {
        family: family.clone(),
        request_id: request.into(),
        revision: 1,
        next_section: count as u64,
        lowered_ids: Default::default(),
        parts,
        joints,
        sections,
        gates,
        active_edit: None,
        retired: None,
    })
}

fn joint_id(kind: &str, section: &str, index: usize) -> Result<String, InstallError> {
    serde_json::to_string(&(kind, section, index)).map_err(|_| InstallError::DefinitionBody)
}
