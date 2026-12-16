"""Static technical-bug guardrail for OpenLegend garment and armor scripts.

Catches deterministic pipeline bugs that break Unreal Engine 5 assets or repository
hygiene regardless of visual design:
  - Chained throwaway `apply_passNN.py` / `patch_passNN.py` monkey-patch scripts
    instead of editing the owning stage module (`no-patch-chain`).
  - Dynamic `exec()` / `eval()` monkey-patching (`no-exec-patch`).
  - Blender `uv.smart_project()` confetti unwrapping (`no-smart-uv-project`).
  - Cycles `bake(type='DIFFUSE')`, which bakes metallic surfaces pitch-black and
    bakes scene lighting into BaseColor instead of direct-socket `EMIT` (`no-diffuse-bake`).
  - Mesh FBX exports missing `use_tspace=True`, which drops `MikkTSpace` tangents needed
    by UE5 `BC5` normal maps (`require-tspace-fbx`).

Design invariants & why arbitrary proxy bans are intentionally omitted:
  - Do NOT enforce arbitrary script line-count caps (e.g. `800` lines): line-count caps
    incentivize splitting procedural math across dozens of convoluted helper files rather
    than transferring shapes and textures cleanly from 3D donors.
  - Do NOT ban variable names or standard 3D trigonometry (`np.cos`, `upperarm = 0.0`)
    via brittle regexes: clearing unwanted `upperarm` weight bleed off a ribcage/cuirass
    panel (`0.000` torso arm-bleed) and rotating 3D bone/camera frames are legitimate
    operations, whereas genuine procedural geometry/texture invention must be prevented
    by donor-backed workflow discipline and cold `1:1` visual inspection against `Set A`.

Usage:
  python3 scripts/art/check-garment-scripts.py scripts/art/garment-fit.py [more.py ...]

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
    if max_lines > 0 and len(lines) > max_lines:
        findings.append({
            'file': str(path),
            'line': len(lines),
            'rule': 'max-lines',
            'detail': f'Script has {len(lines)} lines (explicit --max-lines {max_lines}).',
        })

    # AST checks: forbid exec/eval, Smart UV Project, DIFFUSE baking, and mesh FBX exports missing use_tspace=True.
    try:
        tree = ast.parse(text, filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            lineno = getattr(node, 'lineno', 1)
            line_txt = lines[lineno - 1] if 1 <= lineno <= len(lines) else ''
            if isinstance(node.func, ast.Name) and node.func.id in ('exec', 'eval'):
                if not _has_allow_comment(line_txt, 'no-exec-patch'):
                    findings.append({
                        'file': str(path), 'line': lineno, 'rule': 'no-exec-patch',
                        'detail': f'Dynamic {node.func.id}() call is forbidden in art authoring scripts.',
                    })
            elif isinstance(node.func, ast.Attribute):
                attr = node.func.attr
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
