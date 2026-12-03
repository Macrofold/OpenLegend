"""Static anti-procedural and anti-cutoff guardrail for OpenLegend garment scripts.

Prevents regressions back to monolithic hand-coded garment shape math, world-meter
coordinate cutoffs (`abs(x) < 0.198`, `z > 1.42`), chained `apply_passNN.py` patch
scripts, or `exec(...replace(...))` monkey-patching.

Usage:
  python3 scripts/art/check-garment-scripts.py scripts/art/garment-fit.py [more.py ...]
  python3 scripts/art/check-garment-scripts.py --max-lines 800 path/to/script.py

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
WORLD_COORD_CUTOFF_RE = re.compile(
    r'\b(?:abs\(\s*(?:[xyz]|v\.co\.[xyz]|co\.[xyz]|pos\[[012]\])\s*\)|(?:v\.co|co)\.[xyz])\s*(?:<=|>=|<|>)\s*0?\.\d{2,4}\b'
)
POLAR_WAVE_RE = re.compile(
    r'\b(?:math\.|np\.)?(?:sin|cos)\(\s*\d+(?:\.\d+)?\s*\*\s*(?:phi|theta|ang|angle)\b'
)
PROCEDURAL_TEX_RE = re.compile(
    r'\b(?:np\.sin|np\.cos|rng\.normal)\s*\('
)
WEIGHT_ZERO_HACK_RE = re.compile(
    r'(?:upperarm|lowerarm|arm_w|arm_weight)[^\n]{0,40}=\s*0(?:\.0+)?\b', re.IGNORECASE
)
ALLOW_PREFIX = '# guardrail:allow'


def _has_allow_comment(line: str, rule: str) -> bool:
    idx = line.find(ALLOW_PREFIX)
    if idx < 0:
        return False
    tail = line[idx + len(ALLOW_PREFIX) :]
    return rule in tail or 'all' in tail


def inspect_file(path: Path, max_lines: int) -> list[dict]:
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
            'detail': f'Script has {len(lines)} lines (limit {max_lines}); keep garment fitters generic and modifier-driven.',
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

    cutoff_hits = []
    for lineno, line in enumerate(lines, start=1):
        stripped = line.lstrip()
        if stripped.startswith('#'):
            continue
        if WORLD_COORD_CUTOFF_RE.search(line) and not _has_allow_comment(line, 'no-world-coord-cutoff'):
            cutoff_hits.append((lineno, stripped[:100]))
        if POLAR_WAVE_RE.search(line) and not _has_allow_comment(line, 'no-procedural-wave'):
            findings.append({
                'file': str(path),
                'line': lineno,
                'rule': 'no-procedural-wave',
                'detail': f'Procedural polar wave geometry detected: {stripped[:100]}',
            })
        if PROCEDURAL_TEX_RE.search(line) and not _has_allow_comment(line, 'no-procedural-texture-noise'):
            findings.append({
                'file': str(path),
                'line': lineno,
                'rule': 'no-procedural-texture-noise',
                'detail': f'Procedural numpy wave/noise texture synthesis is forbidden; use approved macro swatches or 4K donor bakes: {stripped[:100]}',
            })
        if WEIGHT_ZERO_HACK_RE.search(line) and not _has_allow_comment(line, 'no-weight-zero-hack'):
            findings.append({
                'file': str(path),
                'line': lineno,
                'rule': 'no-weight-zero-hack',
                'detail': f'Manual bone-weight zeroing detected; use topology vertex groups / DATA_TRANSFER: {stripped[:100]}',
            })

    # Flag repeated world-meter coordinate cutoffs (>= 2 in one file indicates brittle geometry slicing).
    if len(cutoff_hits) >= 2:
        for lineno, snippet in cutoff_hits:
            findings.append({
                'file': str(path),
                'line': lineno,
                'rule': 'no-world-coord-cutoff',
                'detail': f'Hardcoded world-meter coordinate cutoff detected: {snippet}',
            })
    return findings


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description='Static anti-procedural/anti-cutoff check for garment scripts.')
    parser.add_argument('--max-lines', type=int, default=800, help='Maximum allowed lines per garment fitter script (0 disables).')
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
