"""Static technical-bug and procedural-trap guardrail for OpenLegend garment and armor scripts.

Catches deterministic pipeline bugs that break Unreal Engine 5 assets, destroy 3D donor
detail, or bypass repository hygiene:
  - Chained throwaway `apply_passNN.py` / `patch_passNN.py` monkey-patch scripts
    instead of editing the owning stage module (`no-patch-chain`).
  - Dynamic `exec()` / `eval()` monkey-patching (`no-exec-patch`).
  - Blender `uv.smart_project()` confetti unwrapping (`no-smart-uv-project`).
  - Cycles `bake(type='DIFFUSE')`, which bakes metallic surfaces pitch-black and
    bakes scene lighting into BaseColor instead of direct-socket `EMIT` (`no-diffuse-bake`).
  - Mesh FBX exports missing `use_tspace=True`, which drops `MikkTSpace` tangents needed
    by UE5 `BC5` normal maps (`require-tspace-fbx`).
  - Importing quarantined procedural/donor-mangling legacy scripts (`no-quarantined-import`).
  - Calling quarantined UV-rectification, swatch-painting, procedural hardware/cannon/lame,
    or hand-deletion shortcuts (`no-quarantined-call`).
  - Synthesizing fake procedural noise textures via RNG (`np.random.default_rng`,
    `random.uniform`, etc.) (`no-rng-texture-synthesis`).

Design invariants & why arbitrary proxy bans are intentionally omitted:
  - Do NOT enforce arbitrary script line-count caps (e.g. `800` lines): line-count caps
    incentivize splitting procedural math across dozens of convoluted helper files rather
    than transferring shapes and textures cleanly from 3D donors.
  - Do NOT ban variable names or standard 3D trigonometry (`np.cos`, `upperarm = 0.0`)
    via brittle regexes: clearing unwanted `upperarm` weight bleed off a ribcage/cuirass
    panel (`0.000` torso arm-bleed) and rotating 3D bone/camera frames are legitimate
    operations, whereas genuine procedural geometry/texture invention is blocked by
    quarantining legacy procedural builders, donor-backed Stage-1/Stage-2 separation, and
    cold `1:1` visual inspection against `Set A` and the aligned unmodified Raw 3D Donor.

Usage:
  python3 scripts/art/check-garment-scripts.py scripts/art/ue5_donor_transfer.py [more.py ...]

Exit code 0 when clean; exit code 2 when any violation is found.
"""
from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

PATCH_FILENAME_RE = re.compile(r'^(apply_pass|patch_pass|fix_pass)\d+\.py$', re.IGNORECASE)
ALLOW_PREFIX = '# guardrail:allow'
QUARANTINED_FILE_MARKER = '# guardrail:quarantined-legacy-module'

QUARANTINED_MODULES = frozenset({
    'garment_finish',
    'garment_hardware',
    'garment_panel',
    'garment_prep',
    'garment_quad',
    'garment_vest',
    'ue5_archer_cowl',
    'ue5_archer_kit',
    'ue5_archer_polish',
    'ue5_fullplate_kit',
    'ue5_fullplate_lower',
    'ue5_fullplate_polish',
    'ue5_plate_kit',
    'ue5_swatch_baker',
    'ue5_wardrobe_templates',
    'ue5_wayfarer_kit',
    'ue5_wayfarer_lower',
    'ue5_wayfarer_maps',
    'wardrobe_author',
    'wardrobe_build',
    'wardrobe_v4_author',
    'wardrobe_v4_build',
})

QUARANTINED_CALLS = frozenset({
    '_apply_closed_hand_clip_proxies',
    '_build_articulated_gothic_finger_lames',
    '_build_chainmail_skirt_pair',
    '_build_closed_inner_leather_glove',
    'add_g02_placket_modesty_tongue',
    'add_rigid_brass_buckle',
    'bake_clean_quad_2k_maps',
    'bake_pbr_set_from_swatch',
    'build_crisp_archer_bracer_buckles',
    'build_crisp_archer_brass_buckles',
    'build_rigid_gauntlets_30bone',
    'pack_rectified_treemap_uvs',
    'rebuild_forged_steel_arm_cannons',
})


def _has_allow_comment(line: str, rule: str) -> bool:
    idx = line.find(ALLOW_PREFIX)
    if idx < 0:
        return False
    tail = line[idx + len(ALLOW_PREFIX) :]
    return rule in tail or 'all' in tail


def inspect_file(path: Path, max_lines: int = 0) -> list[dict]:
    findings: list[dict] = []
    if PATCH_FILENAME_RE.match(path.name):
        findings.append({
            'file': str(path),
            'line': 1,
            'rule': 'no-patch-chain',
            'detail': f'Chained pass patch script name {path.name!r} is forbidden; edit the owning stage script directly.',
        })

    text = path.read_text(encoding='utf-8', errors='replace')
    lines = text.splitlines()
    is_quarantined_self = any(QUARANTINED_FILE_MARKER in ln for ln in lines[:25])
    if max_lines > 0 and len(lines) > max_lines:
        findings.append({
            'file': str(path),
            'line': len(lines),
            'rule': 'max-lines',
            'detail': f'Script has {len(lines)} lines (explicit --max-lines {max_lines}).',
        })

    if is_quarantined_self:
        try:
            ast.parse(text, filename=str(path))
        except SyntaxError as err:
            findings.append({
                'file': str(path),
                'line': err.lineno or 1,
                'rule': 'syntax-error',
                'detail': str(err),
            })
        return findings

    # AST checks: forbid exec/eval, Smart UV Project, DIFFUSE baking, missing use_tspace=True,
    # imports/calls into quarantined procedural legacy code, and RNG noise texture synthesis.
    try:
        tree = ast.parse(text, filename=str(path))
        for node in ast.walk(tree):
            lineno = getattr(node, 'lineno', 1)
            line_txt = lines[lineno - 1] if 1 <= lineno <= len(lines) else ''

            if isinstance(node, ast.Import):
                for alias in node.names:
                    mod = alias.name.split('.')[0]
                    if mod in QUARANTINED_MODULES and not _has_allow_comment(line_txt, 'no-quarantined-import'):
                        findings.append({
                            'file': str(path),
                            'line': lineno,
                            'rule': 'no-quarantined-import',
                            'detail': f'Import of quarantined procedural/legacy module {mod!r} is forbidden; use ue5_donor_transfer + ue5_donor_fit.',
                        })
                continue

            if isinstance(node, ast.ImportFrom) and node.module:
                mod = node.module.split('.')[0]
                if mod in QUARANTINED_MODULES and not _has_allow_comment(line_txt, 'no-quarantined-import'):
                    findings.append({
                        'file': str(path),
                        'line': lineno,
                        'rule': 'no-quarantined-import',
                        'detail': f'Import from quarantined procedural/legacy module {mod!r} is forbidden; use ue5_donor_transfer + ue5_donor_fit.',
                    })
                for alias in node.names:
                    if alias.name in QUARANTINED_CALLS and not _has_allow_comment(line_txt, 'no-quarantined-call'):
                        findings.append({
                            'file': str(path),
                            'line': lineno,
                            'rule': 'no-quarantined-call',
                            'detail': f'Importing quarantined procedural/UV-squashing function {alias.name!r} is forbidden.',
                        })
                continue

            if not isinstance(node, ast.Call):
                continue

            fn_name = None
            if isinstance(node.func, ast.Name):
                fn_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                fn_name = node.func.attr

            if fn_name in ('exec', 'eval') and isinstance(node.func, ast.Name):
                if not _has_allow_comment(line_txt, 'no-exec-patch'):
                    findings.append({
                        'file': str(path), 'line': lineno, 'rule': 'no-exec-patch',
                        'detail': f'Dynamic {fn_name}() call is forbidden in art authoring scripts.',
                    })
            elif fn_name in QUARANTINED_CALLS and not _has_allow_comment(line_txt, 'no-quarantined-call'):
                findings.append({
                    'file': str(path),
                    'line': lineno,
                    'rule': 'no-quarantined-call',
                    'detail': f'Calling quarantined procedural/UV-squashing helper {fn_name}() is forbidden.',
                })
            elif fn_name == 'default_rng' and not _has_allow_comment(line_txt, 'no-rng-texture-synthesis'):
                findings.append({
                    'file': str(path),
                    'line': lineno,
                    'rule': 'no-rng-texture-synthesis',
                    'detail': 'default_rng() procedural noise synthesis is forbidden; bake real textures from 4K 3D donors / Set B macros.',
                })
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
                if (
                    attr in ('uniform', 'normal', 'standard_normal', 'gauss', 'normalvariate', 'randint', 'integers')
                    and isinstance(node.func.value, (ast.Name, ast.Attribute))
                ):
                    owner = (
                        node.func.value.id
                        if isinstance(node.func.value, ast.Name)
                        else node.func.value.attr
                    )
                    if owner in ('random', 'rng') or owner.startswith('rng_'):
                        if not _has_allow_comment(line_txt, 'no-rng-texture-synthesis'):
                            findings.append({
                                'file': str(path),
                                'line': lineno,
                                'rule': 'no-rng-texture-synthesis',
                                'detail': f'{owner}.{attr}() procedural noise synthesis is forbidden; bake real textures from 4K 3D donors.',
                            })
                if attr == 'smart_project' and not _has_allow_comment(line_txt, 'no-smart-uv-project'):
                    findings.append({
                        'file': str(path), 'line': lineno, 'rule': 'no-smart-uv-project',
                        'detail': 'uv.smart_project() creates UV confetti; unwrap contiguous tailoring/hard-surface charts.',
                    })
                elif attr == 'bake' and not _has_allow_comment(line_txt, 'no-diffuse-bake'):
                    for kw in node.keywords:
                        if kw.arg == 'type' and isinstance(kw.value, ast.Constant) and kw.value.value == 'DIFFUSE':
                            findings.append({
                                'file': str(path), 'line': lineno, 'rule': 'no-diffuse-bake',
                                'detail': "Cycles bake(type='DIFFUSE') is forbidden; use direct-socket EMIT + MikkTSpace NORMAL + AO.",
                            })
                elif attr == 'fbx' and isinstance(node.func.value, ast.Attribute) and node.func.value.attr == 'export_scene':
                    if not _has_allow_comment(line_txt, 'require-tspace-fbx'):
                        kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg}
                        obj_t = kw_map.get('object_types')
                        arm_only = (
                            isinstance(obj_t, ast.Set)
                            and len(obj_t.elts) == 1
                            and isinstance(obj_t.elts[0], ast.Constant)
                            and obj_t.elts[0].value == 'ARMATURE'
                        )
                        ts = kw_map.get('use_tspace')
                        has_ts = isinstance(ts, ast.Constant) and ts.value is True
                        if not arm_only and not has_ts:
                            findings.append({
                                'file': str(path), 'line': lineno, 'rule': 'require-tspace-fbx',
                                'detail': 'Mesh FBX export for UE5 requires use_tspace=True for MikkTSpace tangents.',
                            })
    except SyntaxError as err:
        findings.append({
            'file': str(path),
            'line': err.lineno or 1,
            'rule': 'syntax-error',
            'detail': str(err),
        })

    return findings


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Static technical-bug check for garment and armor scripts.')
    parser.add_argument(
        '--max-lines',
        type=int,
        default=0,
        help='Optional explicit line cap (0 = disabled by default; arbitrary line caps are not enforced).',
    )
    parser.add_argument('paths', nargs='+', help='Python script files or directories to inspect.')
    args = parser.parse_args(argv)

    files: list[Path] = []
    for raw in args.paths:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(p.rglob('*.py')))
        elif p.is_file():
            files.append(p)
        else:
            print(json.dumps({'status': 'error', 'detail': f'Path not found: {raw}'}), file=sys.stderr)
            return 2

    all_findings: list[dict] = []
    for file_path in files:
        all_findings.extend(inspect_file(file_path, args.max_lines))

    report = {
        'status': 'fail' if all_findings else 'pass',
        'filesChecked': len(files),
        'findingCount': len(all_findings),
        'findings': all_findings,
    }
    print(json.dumps(report, indent=2))
    return 2 if all_findings else 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
